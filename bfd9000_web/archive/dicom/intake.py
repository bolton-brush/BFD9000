"""Persist provider observations without clinical creation or storage access.

This synthetic-only coordinator takes conservative database snapshots. Locking
the intake row is not a concurrency guarantee for contributing clinical rows;
there is no activated ingestion pipeline, regeneration worker or outbox here.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from typing import TYPE_CHECKING, cast

from django.core.exceptions import ValidationError
from django.db import transaction

from archive.constants import SYSTEM_MODALITY
from archive.models import (
    DigitalRecord,
    ImagingStudy,
    Series,
    SourceIntake,
    SourceIntakeEvent,
)

from .film import FilmMetadata, encode_film
from .orientation import source_orientation

if TYPE_CHECKING:
    from PIL import Image


@transaction.atomic
def register_source(  # noqa: PLR0913 - explicit provider identity
    *,
    source_system: str,
    source_root: str,
    source_file_id: str,
    source_version_id: str,
    original_filename: str,
    source_path: str,
) -> SourceIntake:
    """Upsert one content version and audit changed path/name observations.

    Returns:
        The durable entry; existing curator decisions remain unchanged.

    Raises:
        ValueError: A stable provider identity or provenance value is absent.

    """
    values = (
        source_system,
        source_root,
        source_file_id,
        source_version_id,
        original_filename,
        source_path,
    )
    if any(not value.strip() for value in values):
        raise ValueError("Source identity, version, name and path are required")
    entry, created = SourceIntake.objects.get_or_create(
        source_system=source_system,
        source_root=source_root,
        source_file_id=source_file_id,
        source_version_id=source_version_id,
        defaults={
            "original_filename": original_filename,
            "source_path": source_path,
            "review_reasons": ["unmatched"],
        },
    )
    entry = SourceIntake.objects.select_for_update().get(pk=entry.pk)
    changed = (
        entry.original_filename != original_filename or entry.source_path != source_path
    )
    if created or changed:
        entry.original_filename = original_filename
        entry.source_path = source_path
        entry.save(update_fields=["original_filename", "source_path", "updated_at"])
        _ = SourceIntakeEvent.objects.create(
            intake=entry,
            action="observed",
            snapshot={
                "original_filename": original_filename,
                "source_path": source_path,
            },
        )
    return entry


@transaction.atomic
def confirm_match(  # noqa: PLR0913 - explicit decision and audit inputs
    intake_id: int,
    *,
    digital_record_id: int,
    physical_record_id: int,
    profile: str,
    actor: str,
    reason: str,
) -> SourceIntake:
    """Record an explicit curator decision using existing database links.

    This API does not infer a match from a filename or clear proposals.
    Authentication and authorization remain the caller's responsibility.

    Returns:
        The matched entry, awaiting a fresh conversion eligibility check.

    Raises:
        ValueError: Actor, reason, profile or persisted links are invalid.
        DigitalRecord.DoesNotExist: The selected digital record does not exist.
        ValidationError: Existing physical and digital clinical links conflict.

    """  # noqa: DOC502 - exceptions from ORM and model validation propagate
    if not actor.strip() or len(actor) > 255 or not reason.strip():  # noqa: PLR2004
        raise ValueError("An actor and reason are required")
    entry = SourceIntake.objects.select_for_update().get(pk=intake_id)
    record = DigitalRecord.objects.get(pk=digital_record_id)
    if profile != "film-sc-v1" or record.physical_record_id != physical_record_id:
        raise ValueError(
            "A film profile and existing linked physical record are required"
        )
    record.clean()
    if entry.content_sha256 and (
        entry.digital_record_id != digital_record_id
        or entry.physical_record_id != physical_record_id
        or entry.profile != profile
    ):
        raise ValueError("An evaluated content binding cannot be reassigned")
    before = {
        "digital_record_id": entry.digital_record_id,
        "physical_record_id": entry.physical_record_id,
        "profile": entry.profile,
    }
    entry.digital_record = record
    entry.physical_record = record.physical_record
    entry.profile = profile
    entry.eligibility = "blocked"
    entry.needs_review = True
    entry.review_reasons = ["evaluation_required"]
    entry.save()
    after = {
        "digital_record_id": entry.digital_record_id,
        "physical_record_id": entry.physical_record_id,
        "profile": entry.profile,
    }
    _ = SourceIntakeEvent.objects.create(
        intake=entry,
        action="confirmed",
        actor=actor,
        reason=reason,
        snapshot={"before": before, "after": after},
    )
    return entry


def normalize_preview_ops(value: object) -> list[str]:
    """Normalize legacy rotation/flip entries without choosing combined-op order.

    Returns:
        Ordered operations accepted by the source-axis orientation adapter.

    Raises:
        ValueError: Entries are malformed, unknown or combine rotation and flip.

    """
    if not isinstance(value, list):
        raise ValueError("Preview transforms must be a list")
    result: list[str] = []
    rotations = {
        0: "",
        90: "rotate_right",
        -90: "rotate_left",
        180: "rotate_180",
        270: "rotate_left",
        -180: "rotate_180",
        -270: "rotate_right",
    }
    for item in cast("list[object]", value):
        if not isinstance(item, dict):
            raise ValueError("Malformed preview transform")
        fields = cast("dict[str, object]", item)
        if set(fields) != {"rotation", "flip"}:
            raise ValueError("Malformed preview transform")
        rotation, flip = fields["rotation"], fields["flip"]
        if (
            type(rotation) is not int
            or rotation not in rotations
            or type(flip) is not bool
        ):
            raise ValueError("Unsupported preview transform")
        if rotation and flip:
            raise ValueError(
                "Combined preview rotation/flip has ambiguous legacy order"
            )
        if rotations[rotation]:
            result.append(rotations[rotation])
        if flip:
            result.append("flip")
    return result


def _database_metadata(entry: SourceIntake) -> FilmMetadata:  # noqa: C901, PLR0912
    record = entry.digital_record
    physical = entry.physical_record
    if record is None or physical is None or entry.profile != "film-sc-v1":
        raise ValueError(
            "An existing physical/digital match and confirmed film profile are required"
        )
    if record.physical_record != physical:
        raise ValueError("Physical and digital matches disagree")
    record.clean()
    if (
        DigitalRecord.objects.filter(series_id=record.series_id)
        .exclude(record_type_id=record.record_type_id)
        .exists()
    ):
        raise ValueError("Series contains incompatible legacy record families")
    study = record.series.imaging_study
    encounter = study.encounter
    subject = encounter.subject
    if subject.collection != study.collection:
        raise ValueError("Subject and study collections disagree")
    identifiers = list(subject.identifiers.filter(use="official"))
    if len(identifiers) != 1:
        raise ValueError(
            "Exactly one confirmed official subject identifier is required"
        )
    if (
        record.series.modality is None
        or record.series.modality.code != "RG"
        or record.series.modality.system != SYSTEM_MODALITY
    ):
        raise ValueError(
            "Series must explicitly describe conventional film radiography"
        )
    known_date = bool(
        encounter.actual_period_start
        and encounter.actual_period_start_precision == "day"
        and not encounter.actual_period_start_uncertain
    )
    age = encounter.procedure_occurrence_age
    if not known_date and (age is None or age.total_seconds() < 0):
        raise ValueError("Known encounter date or nonnegative age is required")
    age_string = ""
    if (
        age is not None
        and age.seconds == 0
        and age.microseconds == 0
        and 0 <= age.days <= 999  # noqa: PLR2004 - DICOM AS has three digits
    ):
        age_string = f"{age.days:03d}D"
    uids = (
        study.study_instance_uid,
        record.series.series_instance_uid,
        record.sop_instance_uid,
    )
    if len(set(uids)) != len(uids):
        raise ValueError("Persisted DICOM UID collision requires review")
    if (
        ImagingStudy.objects.filter(study_instance_uid__in=uids)
        .exclude(pk=study.pk)
        .exists()
        or Series.objects.filter(series_instance_uid__in=uids)
        .exclude(pk=record.series.pk)
        .exists()
        or DigitalRecord.objects.filter(sop_instance_uid__in=uids)
        .exclude(pk=record.pk)
        .exists()
    ):
        raise ValueError("Persisted DICOM UID collision requires review")
    orientation = None
    transform_ops: object = record.image_transform_ops  # pyright: ignore[reportAny]
    ops = normalize_preview_ops(transform_ops)
    if record.patient_orientation:
        axes = record.patient_orientation.split("\\")
        if len(axes) != 2:  # noqa: PLR2004 - cardinal axis pair
            raise ValueError("Thumbnail orientation must contain two axes")
        orientation = source_orientation((axes[0], axes[1]), ops)
    identifier = identifiers[0]
    if not identifier.system.strip() or not study.collection.short_name.strip():
        raise ValueError(
            "Confirmed identifier system and collection issuer are required"
        )
    return FilmMetadata(
        patient_id=identifier.value,
        # Collection-scoped issuer mapping; the encoder checks DICOM LO length.
        issuer=identifier.system + "/" + study.collection.short_name,
        study_uid=study.study_instance_uid,
        series_uid=record.series.series_instance_uid,
        sop_uid=record.sop_instance_uid,
        patient_sex={"male": "M", "female": "F", "other": "O", "unknown": ""}[
            subject.gender
        ],
        study_date=encounter.actual_period_start.strftime("%Y%m%d")
        if known_date and encounter.actual_period_start
        else "",
        patient_age=age_string,
        source_orientation=orientation,
    )


@transaction.atomic
def encode_intake(intake_id: int, image: Image.Image) -> bytes | None:
    """Encode a confirmed database match, or retain durable blocked review.

    Returns:
        Part 10 bytes, or None when identity, profile or pixels need correction.
        No file, remote object or clinical row is created by this operation.

    """  # noqa: DOC501 - validation exceptions below are caught and persisted
    entry = SourceIntake.objects.select_for_update().get(pk=intake_id)
    reasons: list[str] = []
    result: bytes | None = None
    revision = ""
    snapshot: dict[str, object] = {}
    digest = ""
    try:  # noqa: PLW0717 - one fail-closed evaluation boundary
        pixels = image.tobytes()
        if image.mode == "I;16B":
            canonical = bytearray(len(pixels))
            canonical[0::2], canonical[1::2] = pixels[1::2], pixels[0::2]
            pixels = bytes(canonical)
        sample_type = "uint8" if image.mode == "L" else "uint16"
        digest = hashlib.sha256(
            sample_type.encode() + str(image.size).encode() + pixels
        ).hexdigest()
        metadata = _database_metadata(entry)
        if entry.content_sha256 and entry.content_sha256 != digest:
            raise ValueError("Changed samples need a new content identity")
        if (
            SourceIntake.objects.filter(digital_record_id=entry.digital_record_id)
            .exclude(content_sha256="")
            .exclude(content_sha256=digest)
            .exists()
        ):
            raise ValueError("Changed samples cannot reuse a persisted SOP identity")
        result = encode_film(image, metadata)
        record = entry.digital_record
        if record is None:
            raise ValueError("Existing digital match required")
        snapshot = {
            "profile": entry.profile,
            "metadata": asdict(metadata),
            "parents": {
                "subject_id": record.subject.pk,
                "encounter_id": record.encounter.pk,
                "study_id": record.series.imaging_study_id,
                "series_id": record.series_id,
                "digital_record_id": record.pk,
                "physical_record_id": entry.physical_record_id,
                "collection_id": record.subject.collection_id,
                "collection_short_name": (
                    record.series.imaging_study.collection.short_name
                ),
                "gender": record.subject.gender,
                "encounter_age": str(record.encounter.procedure_occurrence_age),
                "encounter_date": str(record.encounter.actual_period_start),
                "encounter_date_precision": (
                    record.encounter.actual_period_start_precision
                ),
                "encounter_date_uncertain": (
                    record.encounter.actual_period_start_uncertain
                ),
                "record_type_id": record.record_type_id,
                "modality_id": record.series.modality_id,
                "thumbnail_orientation": record.patient_orientation,
                "preview_ops": record.image_transform_ops,  # pyright: ignore[reportAny]
            },
        }
        revision = hashlib.sha256(
            json.dumps(snapshot, sort_keys=True).encode()
        ).hexdigest()
        if metadata.source_orientation is None:
            reasons.append("orientation_unknown")
        reasons.append("classification_unconfirmed")
    except (ValueError, KeyError, ValidationError, OSError, TypeError) as error:
        result = None
        reasons = [str(error)]
    eligibility = "eligible" if result is not None else "blocked"
    outcome = {
        "eligibility": eligibility,
        "review_reasons": reasons,
        "metadata_revision": revision,
        "content_sha256": digest if result is not None else "",
    }
    if (
        entry.eligibility != eligibility
        or entry.review_reasons != reasons  # pyright: ignore[reportAny]
        or entry.metadata_revision != revision
    ):
        before: dict[str, object] = entry.metadata_snapshot  # pyright: ignore[reportAny]
        entry.eligibility = eligibility
        entry.needs_review = True
        entry.review_reasons = reasons
        entry.metadata_revision = revision
        if result is not None:
            entry.content_sha256 = digest
            entry.metadata_snapshot = snapshot
        entry.save()
        _ = SourceIntakeEvent.objects.create(
            intake=entry,
            action="evaluated",
            actor="intake-evaluator",
            reason="Explicit database evaluation",
            snapshot={"before": before, "after": snapshot, "outcome": outcome},
        )
    return result
