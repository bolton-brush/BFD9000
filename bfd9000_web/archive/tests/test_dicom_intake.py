"""Synthetic database intake tests; no provider or storage access."""

from __future__ import annotations

from datetime import date, timedelta
from io import BytesIO

from PIL import Image
from pydicom import dcmread
from django.test import TestCase

from archive.dicom.intake import register_source, encode_intake
from archive.models import (
    Coding,
    Collection,
    DigitalRecord,
    Encounter,
    Identifier,
    ImagingStudy,
    PhysicalRecord,
    Series,
    SourceIntake,
    SourceIntakeEvent,
    Subject,
)


class SourceIntakeTests(TestCase):
    def test_used_intake_cannot_be_rematched(self) -> None:
        from archive.dicom.intake import confirm_match

        entry = self.matched()
        original = entry.digital_record
        self.assertIsNotNone(encode_intake(entry.pk, Image.new("L", (3, 2))))
        replacement = DigitalRecord.objects.create(
            series=original.series,
            physical_record=original.physical_record,
            record_type=original.record_type,
        )
        with self.assertRaises(ValueError):
            confirm_match(
                entry.pk,
                digital_record_id=replacement.pk,
                physical_record_id=original.physical_record_id,
                profile="film-sc-v1",
                actor="synthetic-curator",
                reason="rematch",
            )
        entry.refresh_from_db()
        self.assertEqual(entry.digital_record, original)

    def test_equivalent_endian_samples_retry_as_same_content(self) -> None:
        entry = self.matched()
        little = Image.frombytes("I;16L", (2, 1), b"\x01\x00\x00\x01")
        big = Image.frombytes("I;16B", (2, 1), b"\x00\x01\x01\x00")
        first = encode_intake(entry.pk, little)
        self.assertIsNotNone(first)
        self.assertEqual(encode_intake(entry.pk, big), first)

    def matched(self) -> SourceIntake:
        collection = Collection.objects.create(short_name="TEST", full_name="Synthetic")
        subject = Subject.objects.create(
            gender="unknown", birth_date=date(2000, 1, 1), collection=collection
        )
        subject.identifiers.add(
            Identifier.objects.create(system="urn:test", value="subject")
        )
        code = Coding.objects.create(system="urn:legacy", code="L")
        modality, _ = Coding.objects.get_or_create(
            system="http://dicom.nema.org/resources/ontology/DCM", code="RG"
        )
        encounter = Encounter.objects.create(
            subject=subject,
            procedure_code=code,
            procedure_occurrence_age=timedelta(days=80),
        )
        study = ImagingStudy.objects.create(encounter=encounter, collection=collection)
        series = Series.objects.create(imaging_study=study, modality=modality)
        physical = PhysicalRecord.objects.create(encounter=encounter, record_type=code)
        digital = DigitalRecord.objects.create(
            series=series, physical_record=physical, record_type=code
        )
        entry = register_source(
            source_system="test",
            source_root="root",
            source_file_id="file",
            source_version_id="1",
            original_filename="scan.tif",
            source_path="/scan.tif",
        )
        entry.physical_record, entry.digital_record, entry.profile = (
            physical,
            digital,
            "film-sc-v1",
        )
        entry.save()
        return entry

    def test_incompatible_link_is_durable_blocked_review(self) -> None:
        entry = self.matched()
        digital = entry.digital_record
        assert digital is not None
        digital.record_type = Coding.objects.create(system="urn:legacy", code="SM")
        digital.save()
        counts = (
            Subject.objects.count(),
            Encounter.objects.count(),
            ImagingStudy.objects.count(),
            Series.objects.count(),
            PhysicalRecord.objects.count(),
            DigitalRecord.objects.count(),
        )
        self.assertIsNone(encode_intake(entry.pk, Image.new("L", (3, 2))))
        entry.refresh_from_db()
        self.assertEqual(entry.eligibility, "blocked")
        self.assertTrue(entry.needs_review)
        self.assertTrue(entry.review_reasons)
        self.assertEqual(entry.events.last().action, "evaluated")
        self.assertEqual(
            counts,
            (
                Subject.objects.count(),
                Encounter.objects.count(),
                ImagingStudy.objects.count(),
                Series.objects.count(),
                PhysicalRecord.objects.count(),
                DigitalRecord.objects.count(),
            ),
        )

    def test_curator_confirmation_is_explicit_audited_and_survives_observation(
        self,
    ) -> None:
        from archive.dicom.intake import confirm_match

        entry = self.matched()
        digital, physical = entry.digital_record, entry.physical_record
        assert digital is not None and physical is not None
        entry.digital_record = None
        entry.physical_record = None
        entry.profile = ""
        entry.proposals = {"candidate": digital.pk, "confidence": 0.6}
        entry.save()
        with self.assertRaises(ValueError):
            confirm_match(
                entry.pk,
                digital_record_id=digital.pk,
                physical_record_id=physical.pk,
                profile="film-sc-v1",
                actor="",
                reason="checked",
            )
        confirmed = confirm_match(
            entry.pk,
            digital_record_id=digital.pk,
            physical_record_id=physical.pk,
            profile="film-sc-v1",
            actor="curator-test",
            reason="Verified existing links",
        )
        event = confirmed.events.get(action="confirmed")
        self.assertEqual(event.actor, "curator-test")
        self.assertEqual(event.reason, "Verified existing links")
        self.assertIsNone(event.snapshot["before"]["digital_record_id"])
        self.assertEqual(event.snapshot["after"]["digital_record_id"], digital.pk)
        seen = register_source(
            source_system="test",
            source_root="root",
            source_file_id="file",
            source_version_id="1",
            original_filename="renamed.tif",
            source_path="/moved/renamed.tif",
        )
        self.assertEqual(seen.digital_record, digital)
        self.assertEqual(seen.proposals, {"candidate": digital.pk, "confidence": 0.6})
        self.assertEqual(seen.profile, "film-sc-v1")
        self.assertIsNotNone(encode_intake(seen.pk, Image.new("L", (3, 2))))

    def test_parent_metadata_correction_has_revision_and_before_after_audit(
        self,
    ) -> None:
        entry = self.matched()
        image = Image.new("L", (3, 2))
        first = encode_intake(entry.pk, image)
        entry.refresh_from_db()
        revision = entry.metadata_revision
        digital = entry.digital_record
        assert digital is not None
        subject = digital.subject
        subject.gender = "female"
        subject.save()
        second = encode_intake(entry.pk, image)
        entry.refresh_from_db()
        self.assertNotEqual(first, second)
        self.assertNotEqual(revision, entry.metadata_revision)
        before = entry.events.last().snapshot["before"]
        after = entry.events.last().snapshot["after"]
        self.assertEqual(before["metadata"]["patient_sex"], "")
        self.assertEqual(after["metadata"]["patient_sex"], "F")
        self.assertEqual(after["parents"]["subject_id"], subject.pk)
        self.assertEqual(
            dcmread(BytesIO(first)).SOPInstanceUID,
            dcmread(BytesIO(second)).SOPInstanceUID,
        )
        self.assertEqual(
            dcmread(BytesIO(first)).PixelData, dcmread(BytesIO(second)).PixelData
        )
        count = entry.events.count()
        self.assertEqual(second, encode_intake(entry.pk, image))
        self.assertEqual(count, entry.events.count())

    def test_uid_collision_across_namespaces_is_blocked(self) -> None:
        entry = self.matched()
        digital = entry.digital_record
        assert digital is not None
        Series.objects.filter(pk=digital.series_id).update(
            series_instance_uid=digital.sop_instance_uid
        )
        self.assertIsNone(encode_intake(entry.pk, Image.new("L", (3, 2))))
        entry.refresh_from_db()
        self.assertEqual(entry.eligibility, "blocked")
        self.assertTrue(entry.events.filter(action="evaluated").exists())

    def test_wrong_modality_coding_system_is_blocked(self) -> None:
        entry = self.matched()
        digital = entry.digital_record
        assert digital is not None
        series = digital.series
        series.modality = Coding.objects.create(system="urn:not-dicom", code="RG")
        series.save()
        self.assertIsNone(encode_intake(entry.pk, Image.new("L", (3, 2))))
        entry.refresh_from_db()
        self.assertEqual(entry.eligibility, "blocked")

    def test_incompatible_series_record_family_is_blocked(self) -> None:
        entry = self.matched()
        digital = entry.digital_record
        assert digital is not None
        DigitalRecord.objects.create(
            series=digital.series,
            record_type=Coding.objects.create(system="urn:legacy", code="SM"),
        )
        self.assertIsNone(encode_intake(entry.pk, Image.new("L", (3, 2))))

    def test_unambiguous_preview_operations_recover_source_axes_without_pixel_changes(
        self,
    ) -> None:
        entry = self.matched()
        digital = entry.digital_record
        assert digital is not None
        image = Image.frombytes("L", (3, 2), bytes(range(6)))
        cases = [
            ([{"rotation": 90, "flip": False}], ["F", "L"]),
            ([{"rotation": -90, "flip": False}], ["H", "R"]),
            ([{"rotation": 180, "flip": False}], ["L", "H"]),
            ([{"rotation": 0, "flip": True}], ["L", "F"]),
            (
                [{"rotation": 90, "flip": False}, {"rotation": 0, "flip": True}],
                ["F", "R"],
            ),
        ]
        for ops, axes in cases:
            with self.subTest(ops=ops):
                digital.patient_orientation = r"R\F"
                digital.image_transform_ops = ops
                digital.save()
                encoded = encode_intake(entry.pk, image)
                self.assertIsNotNone(encoded)
                dataset = dcmread(BytesIO(encoded))
                self.assertEqual(list(dataset.PatientOrientation), axes)
                self.assertEqual(dataset.PixelData, image.tobytes())
                self.assertEqual((dataset.Columns, dataset.Rows), image.size)

    def test_unreadable_pixels_persist_blocked_review(self) -> None:
        entry = self.matched()
        image = Image.new("L", (3, 2))
        image.close()
        self.assertIsNone(encode_intake(entry.pk, image))
        entry.refresh_from_db()
        self.assertEqual(entry.eligibility, "blocked")
        self.assertTrue(entry.events.filter(action="evaluated").exists())

    def test_new_provider_version_cannot_reuse_sop_uid_for_changed_pixels(self) -> None:
        entry = self.matched()
        self.assertIsNotNone(encode_intake(entry.pk, Image.new("L", (3, 2), 1)))
        next_version = register_source(
            source_system="test",
            source_root="root",
            source_file_id="file",
            source_version_id="2",
            original_filename="scan.tif",
            source_path="/scan.tif",
        )
        (
            next_version.digital_record,
            next_version.physical_record,
            next_version.profile,
        ) = entry.digital_record, entry.physical_record, entry.profile
        next_version.save()
        self.assertNotEqual(entry.pk, next_version.pk)
        self.assertIsNone(encode_intake(next_version.pk, Image.new("L", (3, 2), 2)))
        next_version.refresh_from_db()
        self.assertEqual(next_version.eligibility, "blocked")

    def test_missing_and_malformed_database_facts_are_durable_blocks(self) -> None:
        entry = self.matched()
        digital = entry.digital_record
        physical = entry.physical_record
        assert digital is not None and physical is not None
        image = Image.new("L", (3, 2))

        def blocked() -> None:
            self.assertIsNone(encode_intake(entry.pk, image))
            entry.refresh_from_db()
            self.assertEqual(entry.eligibility, "blocked")
            self.assertTrue(entry.needs_review)
            self.assertTrue(entry.review_reasons)

        entry.digital_record = None
        entry.save()
        blocked()
        entry.digital_record = digital
        entry.profile = ""
        entry.save()
        blocked()
        entry.profile = "film-sc-v1"
        entry.save()
        encounter = digital.encounter
        encounter.procedure_occurrence_age = None
        encounter.save()
        blocked()
        encounter.procedure_occurrence_age = timedelta(days=80)
        encounter.save()
        identifier = digital.subject.identifiers.get(use="official")
        identifier.use = "old"
        identifier.save()
        blocked()
        identifier.use = "official"
        identifier.value = "bad\\identity"
        identifier.save()
        blocked()
        identifier.value = "subject"
        identifier.save()
        original_uid = digital.sop_instance_uid
        DigitalRecord.objects.filter(pk=digital.pk).update(sop_instance_uid="01.2")
        blocked()
        DigitalRecord.objects.filter(pk=digital.pk).update(
            sop_instance_uid=original_uid
        )
        duplicate = DigitalRecord.objects.create(
            series=digital.series, record_type=digital.record_type
        )
        DigitalRecord.objects.filter(pk=duplicate.pk).update(
            sop_instance_uid=original_uid
        )
        blocked()

    def test_unsupported_images_and_transforms_have_durable_review(self) -> None:
        entry = self.matched()
        digital = entry.digital_record
        assert digital is not None
        for mode in ("RGB", "RGBA", "P", "1", "I", "F"):
            with self.subTest(mode=mode):
                self.assertIsNone(encode_intake(entry.pk, Image.new(mode, (3, 2))))
                entry.refresh_from_db()
                self.assertEqual(entry.eligibility, "blocked")
                self.assertTrue(entry.review_reasons)
        for ops in (
            {},
            ["rotate_right"],
            [{"rotation": 90, "flip": True}],
            [{"rotation": 45, "flip": False}],
            [{"rotation": 0}],
            [{"rotation": False, "flip": False}],
            [{"rotation": 0, "flip": "yes"}],
        ):
            with self.subTest(ops=ops):
                digital.image_transform_ops = ops
                digital.save()
                self.assertIsNone(encode_intake(entry.pk, Image.new("L", (3, 2))))
        digital.image_transform_ops = []
        digital.patient_orientation = "LL"
        digital.save()
        self.assertIsNone(encode_intake(entry.pk, Image.new("L", (3, 2))))

    def test_changed_samples_on_same_intake_preserve_original_digest(self) -> None:
        entry = self.matched()
        first = encode_intake(entry.pk, Image.new("L", (3, 2), 1))
        self.assertIsNotNone(first)
        entry.refresh_from_db()
        digest = entry.content_sha256
        self.assertIsNone(encode_intake(entry.pk, Image.new("L", (3, 2), 2)))
        entry.refresh_from_db()
        self.assertEqual(entry.content_sha256, digest)
        self.assertEqual(entry.eligibility, "blocked")
        self.assertEqual(first, encode_intake(entry.pk, Image.new("L", (3, 2), 1)))

    def test_unrepresentable_parent_age_change_still_revises_provenance(self) -> None:
        entry = self.matched()
        digital = entry.digital_record
        assert digital is not None
        encounter = digital.encounter
        encounter.procedure_occurrence_age = timedelta(days=1000)
        encounter.save()
        first = encode_intake(entry.pk, Image.new("L", (3, 2)))
        entry.refresh_from_db()
        revision = entry.metadata_revision
        encounter.procedure_occurrence_age = timedelta(days=1001)
        encounter.save()
        self.assertEqual(first, encode_intake(entry.pk, Image.new("L", (3, 2))))
        entry.refresh_from_db()
        self.assertNotEqual(revision, entry.metadata_revision)

    def test_curator_rejects_unpersisted_or_conflicting_decision_without_event(
        self,
    ) -> None:
        from archive.dicom.intake import confirm_match
        from django.core.exceptions import ValidationError

        entry = self.matched()
        digital, physical = entry.digital_record, entry.physical_record
        assert digital is not None and physical is not None
        count = entry.events.count()
        for profile, physical_id, reason in (
            ("unknown", physical.pk, "checked"),
            ("film-sc-v1", physical.pk + 100, "checked"),
            ("film-sc-v1", physical.pk, ""),
        ):
            with self.assertRaises(ValueError):
                confirm_match(
                    entry.pk,
                    digital_record_id=digital.pk,
                    physical_record_id=physical_id,
                    profile=profile,
                    actor="curator",
                    reason=reason,
                )
        with self.assertRaises(DigitalRecord.DoesNotExist):
            confirm_match(
                entry.pk,
                digital_record_id=digital.pk + 100,
                physical_record_id=physical.pk,
                profile="film-sc-v1",
                actor="curator",
                reason="checked",
            )
        digital.record_type = Coding.objects.create(system="urn:legacy", code="SM")
        digital.save()
        with self.assertRaises(ValidationError):
            confirm_match(
                entry.pk,
                digital_record_id=digital.pk,
                physical_record_id=physical.pk,
                profile="film-sc-v1",
                actor="curator",
                reason="checked",
            )
        self.assertEqual(entry.events.count(), count)

    def test_pixel_decoder_oserror_is_durable_review(self) -> None:
        from unittest.mock import patch

        entry = self.matched()
        image = Image.new("L", (3, 2))
        with patch.object(
            image, "tobytes", side_effect=OSError("synthetic decoder failure")
        ):
            self.assertIsNone(encode_intake(entry.pk, image))
        entry.refresh_from_db()
        self.assertEqual(entry.eligibility, "blocked")
        self.assertIn("synthetic decoder failure", entry.review_reasons)

    def test_missing_identifier_issuer_is_blocked(self) -> None:
        entry = self.matched()
        digital = entry.digital_record
        assert digital is not None
        identifier = digital.subject.identifiers.get(use="official")
        identifier.system = ""
        identifier.save()
        self.assertIsNone(encode_intake(entry.pk, Image.new("L", (3, 2))))

    def test_confirmed_database_match_encodes_with_optional_review(self) -> None:
        collection = Collection.objects.create(
            short_name="SYNTH", full_name="Synthetic"
        )
        subject = Subject.objects.create(
            gender="unknown", birth_date=date(2000, 1, 1), collection=collection
        )
        identifier = Identifier.objects.create(
            system="https://example.test/subjects", value="synthetic-1"
        )
        subject.identifiers.add(identifier)
        code = Coding.objects.create(system="https://example.test/legacy", code="L")
        modality, _ = Coding.objects.get_or_create(
            system="http://dicom.nema.org/resources/ontology/DCM", code="RG"
        )
        encounter = Encounter.objects.create(
            subject=subject,
            procedure_code=code,
            procedure_occurrence_age=timedelta(days=80),
        )
        study = ImagingStudy.objects.create(encounter=encounter, collection=collection)
        series = Series.objects.create(imaging_study=study, modality=modality)
        physical = PhysicalRecord.objects.create(encounter=encounter, record_type=code)
        digital = DigitalRecord.objects.create(
            series=series, physical_record=physical, record_type=code
        )
        entry = register_source(
            source_system="synthetic",
            source_root="root",
            source_file_id="matched",
            source_version_id="1",
            original_filename="scan.tif",
            source_path="/scan.tif",
        )
        entry.physical_record = physical
        entry.digital_record = digital
        entry.profile = "film-sc-v1"
        entry.save()
        image = Image.new("L", (3, 2), 20)
        first = encode_intake(entry.pk, image)
        second = encode_intake(entry.pk, image)
        self.assertEqual(first, second)
        dataset = dcmread(BytesIO(first))
        self.assertEqual(dataset.PatientID, "synthetic-1")
        self.assertEqual(dataset.IssuerOfPatientID, identifier.system + "/SYNTH")
        self.assertEqual(dataset.PatientBirthDate, "")
        self.assertEqual(dataset.StudyDate, "")
        self.assertEqual(dataset.PatientAge, "080D")
        self.assertEqual(dataset.SOPInstanceUID, digital.sop_instance_uid)
        entry.refresh_from_db()
        self.assertEqual(entry.eligibility, "eligible")
        self.assertTrue(entry.needs_review)
        self.assertIn("orientation_unknown", entry.review_reasons)
        self.assertEqual(entry.events.filter(action="evaluated").count(), 1)

    def test_unmatched_retry_retains_one_review_entry_and_history(self) -> None:
        entry = register_source(
            source_system="synthetic",
            source_root="approved-test-root",
            source_file_id="file-1",
            source_version_id="version-1",
            original_filename="unmatched.tif",
            source_path="/one/unmatched.tif",
        )
        retried = register_source(
            source_system="synthetic",
            source_root="approved-test-root",
            source_file_id="file-1",
            source_version_id="version-1",
            original_filename="renamed.tif",
            source_path="/two/renamed.tif",
        )
        self.assertEqual(entry.pk, retried.pk)
        self.assertEqual(SourceIntake.objects.count(), 1)
        self.assertEqual(DigitalRecord.objects.count(), 0)
        self.assertTrue(retried.needs_review)
        self.assertEqual(retried.eligibility, "blocked")
        self.assertEqual(retried.source_path, "/two/renamed.tif")
        self.assertEqual(SourceIntakeEvent.objects.filter(intake=entry).count(), 2)
        self.assertEqual(
            SourceIntakeEvent.objects.first().snapshot["original_filename"],
            "unmatched.tif",
        )
