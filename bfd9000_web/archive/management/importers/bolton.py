"""Importer for the Bolton subject spreadsheet."""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, final

# Only the exception class is imported; XML parsing remains in openpyxl.
from xml.etree.ElementTree import ParseError  # noqa: S405

import openpyxl
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction

from archive.constants import (
    SYSTEM_IDENTIFIER_BOLTON_SUBJECT,
    SYSTEM_IDENTIFIER_BOLTON_TIMEPOINT,
    SYSTEM_IDENTIFIER_BRUSH,
)
from archive.management.importers.base import (
    BaseImporter,
    ImportStats,
    Stringable,
    Writeable,
)
from archive.models import Coding, Encounter, Identifier, Subject

if TYPE_CHECKING:
    from collections.abc import Iterable
    from datetime import date

_KEY_MAX_LENGTH = 128


@dataclass
class BoltonStats(ImportStats):
    """Import counters specific to the Bolton dataset."""

    skeletal_missing: int = 0
    encounters_created: int = 0
    encounters_skipped: int = 0
    same_day_skipped: list[str] = field(default_factory=list)


@final
class BoltonImporter(BaseImporter):
    """Import Bolton subjects and related identifiers/codings."""

    def __init__(
        self,
        *,
        dry_run: bool,
        include_names: bool,
        stdout: Writeable,
        stderr: Writeable,
        timepoints_file: str | None = None,
        skip_timepoints: bool = False,
    ) -> None:
        """Initializes the Bolton Data Importer"""
        super().__init__(
            dry_run=dry_run, include_names=include_names, stdout=stdout, stderr=stderr
        )
        self.timepoints_file: str | None = timepoints_file
        self.skip_timepoints = skip_timepoints

    def run(self, file_path: Path) -> None:
        """Execute the Bolton import from the provided workbook path.

        Raises:
            CommandError: If reading the excel file has any issues

        """
        if not file_path.exists():
            raise CommandError(f"File not found: {file_path}")

        try:
            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
        except Exception as exc:
            raise CommandError("Could not read Bolton import source.") from exc
        try:
            self._import_workbook(wb)
        except IntegrityError as exc:
            raise CommandError(
                "Bolton import database conflict; reconciliation required."
            ) from exc
        except (OSError, UnicodeError, csv.Error, ParseError) as exc:
            raise CommandError("Could not read Bolton import source.") from exc
        finally:
            wb.close()

    def _import_workbook(self, workbook: openpyxl.Workbook) -> None:
        if "Sheet1" not in workbook.sheetnames:
            raise CommandError("Expected Sheet1 in workbook")
        rows = workbook["Sheet1"].iter_rows(min_row=1, values_only=True)
        header = next(rows, None)
        if not header:
            raise CommandError("Missing header row")
        index = self._build_header_index(header)
        stats = BoltonStats()
        if self.dry_run:
            self.stdout.write("Dry run enabled: no database writes will occur.")
        with transaction.atomic():
            procedure_code = self._get_or_create_procedure()
            self._import_subject_rows(rows, index, stats)
            if not self.skip_timepoints:
                self._import_timepoints(self._timepoints_path(), stats, procedure_code)
            if self.dry_run:
                transaction.set_rollback(True)
                self.stdout.write("Dry run complete. Rolling back transaction.")
        self._print_summary(stats)

    def _import_subject_rows(
        self,
        rows: Iterable[tuple[object, ...]],
        index: dict[str, int],
        stats: BoltonStats,
    ) -> None:
        class_codes = self._build_class_codes()
        coding_cache = self._load_coding_cache()
        for row in rows:
            if row and any(cell is not None for cell in row):
                self._import_row(row, index, class_codes, coding_cache, stats)

    def _timepoints_path(self) -> Path:
        if self.timepoints_file:
            return Path(self.timepoints_file).expanduser().resolve()
        return (
            Path(__file__).resolve().parents[3]
            / "docs"
            / "collections_data"
            / "BoltonTimepoints2.csv"
        )

    @staticmethod
    def _build_header_index(header: tuple[object, ...]) -> dict[str, int]:
        normalized = [
            str(value).strip().lower() if value is not None else "" for value in header
        ]
        BoltonImporter._validate_unique_headers(normalized)
        required = [
            "collectionid",
            "subjectid",
            "sex",
            "ethnicitycode",
            "birthdate",
            "angleclass",
            "brushid",
        ]
        missing = [name for name in required if name not in normalized]
        if missing:
            raise CommandError(f"Missing required columns: {', '.join(missing)}")
        return {name: normalized.index(name) for name in required}

    @staticmethod
    def _validate_unique_headers(normalized: list[str]) -> None:
        nonblank = [name for name in normalized if name]
        if len(nonblank) != len(set(nonblank)):
            raise CommandError("Duplicate Bolton source headers.")

    @staticmethod
    def _load_coding_cache() -> dict[tuple[str, str], Coding]:
        skeletal_system = "http://snomed.info/sct"
        race_system = "urn:oid:2.16.840.1.113883.6.238"
        skeletal_codes = ["248292005", "248293000", "248294006"]
        race_codes = ["2106-3", "2054-5"]

        codings = Coding.objects.filter(
            system__in=[skeletal_system, race_system],
            code__in=skeletal_codes + race_codes,
        )
        cache = {(coding.system, coding.code): coding for coding in codings}

        missing: list[str] = []
        for code in skeletal_codes:
            if (skeletal_system, code) not in cache:
                missing.append(f"{skeletal_system}#{code}")
        for code in race_codes:
            if (race_system, code) not in cache:
                missing.append(f"{race_system}#{code}")

        if missing:
            raise CommandError(
                "Missing required Coding entries. Run migrations to seed codes. "
                + f"Missing: {', '.join(missing)}"
            )

        return cache

    def _import_row(
        self,
        row: tuple[object, ...],
        index: dict[str, int],
        class_codes: dict[str, str | None],
        coding_cache: dict[tuple[str, str], Coding],
        stats: BoltonStats,
    ) -> None:
        collection_id = self._cell_str(row[index["collectionid"]])
        subject_id = self._cell_str(row[index["subjectid"]])
        sex_value = self._cell_str(row[index["sex"]])
        ethnicity_value = row[index["ethnicitycode"]]
        birth_date = row[index["birthdate"]]
        angle_class = self._cell_str(row[index["angleclass"]])
        brush_id = self._cell_str(row[index["brushid"]])

        if not collection_id or not subject_id or not birth_date or not sex_value:
            raise CommandError("Bolton subject row has missing required values.")

        try:
            normalized_birth_date = self._normalize_date(birth_date)
        except CommandError as exc:
            raise CommandError("Invalid Bolton subject birth date.") from exc

        collection = self._get_or_create_collection(collection_id)

        ethnicity = self._resolve_race(ethnicity_value, coding_cache)
        skeletal = self._resolve_skeletal_pattern(
            angle_class, class_codes, coding_cache
        )
        if not skeletal:
            stats.skeletal_missing += 1

        subject = self._get_subject_by_identifier(subject_id)
        if subject is None:
            subject = Subject.objects.create(
                gender=self._map_gender(sex_value),
                birth_date=normalized_birth_date,
                collection=collection,
                ethnicity=ethnicity,
                skeletal_pattern=skeletal,
            )
            stats.subjects_created += 1
        else:
            incoming = Subject(
                gender=self._map_gender(sex_value),
                birth_date=normalized_birth_date,
                collection=collection,
                ethnicity=ethnicity,
                skeletal_pattern=skeletal,
            )
            self._update_subject(subject, incoming, stats)

        self._attach_identifier(
            subject,
            SYSTEM_IDENTIFIER_BOLTON_SUBJECT,
            subject_id,
            use="official",
            stats=stats,
        )
        if brush_id:
            self._attach_identifier(
                subject,
                SYSTEM_IDENTIFIER_BRUSH,
                brush_id,
                use="secondary",
                stats=stats,
            )

    @staticmethod
    def _update_subject(
        subject: Subject, incoming: Subject, stats: BoltonStats
    ) -> None:
        updated = False
        if subject.gender != incoming.gender:
            subject.gender = incoming.gender
            updated = True
        if subject.birth_date != incoming.birth_date:
            subject.birth_date = incoming.birth_date
            updated = True
        if subject.collection_id is None:
            subject.collection = incoming.collection
            updated = True
        if incoming.ethnicity and subject.ethnicity_id != incoming.ethnicity_id:
            subject.ethnicity = incoming.ethnicity
            updated = True
        if (
            incoming.skeletal_pattern
            and subject.skeletal_pattern_id != incoming.skeletal_pattern_id
        ):
            subject.skeletal_pattern = incoming.skeletal_pattern
            updated = True
        if updated:
            subject.save()
            stats.subjects_updated += 1

    @staticmethod
    def _get_subject_by_identifier(value: str) -> Subject | None:
        subjects = list(
            Subject.objects.filter(
                identifiers__system=SYSTEM_IDENTIFIER_BOLTON_SUBJECT,
                identifiers__value=value,
            ).distinct()[:2]
        )
        if len(subjects) > 1:
            raise CommandError("Ambiguous Bolton subject; reconciliation required.")
        return subjects[0] if subjects else None

    def _import_timepoints(
        self, csv_path: Path, stats: BoltonStats, procedure_code: Coding
    ) -> None:
        """Resolve Bolton CSV timepoints through durable encounter bindings.

        The CSV uses `subjectid` values that correspond to the Bolton identifier
        (system = SYSTEM_IDENTIFIER_BOLTON_SUBJECT). For each row we locate the
        Subject by that identifier and update its bound Encounter, or create one
        when no binding or unbound legacy encounter exists. The CSV date replaces
        `actual_period_start`; ambiguous legacy adoption is refused.

        Raises:
            CommandError: If there was an issue importing timepoints

        """
        if not csv_path.exists():
            raise CommandError(f"Timepoints CSV not found: {csv_path}")

        with csv_path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh, strict=True)
            required = ["collectionid", "subjectid", "timepointnum", "timepointdate"]
            # Normalize fieldnames to lowercase so row access is consistent (#7)
            raw_fieldnames = reader.fieldnames or []
            normalized_fieldnames = [h.strip().lower() for h in raw_fieldnames]
            self._validate_unique_headers(normalized_fieldnames)
            missing = [r for r in required if r not in normalized_fieldnames]
            if missing:
                raise CommandError(
                    f"Bolton timepoints CSV missing columns: {', '.join(missing)}"
                )
            # Build a mapping from normalized key -> original key for DictReader rows
            key_map = dict(zip(normalized_fieldnames, raw_fieldnames, strict=False))

            seen: set[tuple[str, str, str]] = set()
            parsed: list[tuple[tuple[str, str, str], Subject, date, str]] = []
            for raw_row in reader:
                self._validate_csv_row(raw_row)
                # Normalize row keys to lowercase (#7)
                row = {norm: raw_row[orig] for norm, orig in key_map.items()}
                key = (
                    self._cell_str(row.get("collectionid")),
                    self._cell_str(row.get("subjectid")),
                    self._cell_str(row.get("timepointnum")),
                )
                if not all(key):
                    raise CommandError("Missing timepoint key; import rolled back.")
                self._validate_key_length(key)
                if key in seen:
                    raise CommandError("Duplicate timepoint key; import rolled back.")
                seen.add(key)
                date_raw = row.get("timepointdate")
                if not date_raw:
                    raise CommandError("Missing timepoint date; import rolled back.")

                subject = self._get_subject_by_identifier(key[1])
                if (
                    subject is None
                    or subject.collection is None
                    or subject.collection.short_name != key[0]
                ):
                    raise CommandError(
                        "Timepoint subject/collection reconciliation required."
                    )

                try:
                    actual_date = self._normalize_date(date_raw)
                except CommandError as exc:
                    raise CommandError(
                        "Invalid timepoint date; import rolled back."
                    ) from exc
                parsed.append((key, subject, actual_date, self._cell_str(date_raw)))

        imported = self.same_day_first([(key, when) for key, _, when, _ in parsed])
        for key, subject, actual_date, date_raw in parsed:
            if key not in imported:
                stats.encounters_skipped += 1
                stats.same_day_skipped.append(self.timepoint_identifier_value(key))
                continue
            encounter, created = self._resolve_timepoint(key, subject, procedure_code)
            encounter.actual_period_start = actual_date
            encounter.actual_period_start_raw = date_raw
            encounter.actual_period_start_precision = "day"
            encounter.actual_period_start_uncertain = False
            encounter.procedure_code = procedure_code
            encounter.save()
            stats.encounters_created += int(created)

    @staticmethod
    def timepoint_order(number: str) -> tuple[int, int, str]:
        """Sort key for timepoint numbers: numeric order, non-numeric values last.

        Returns:
            A key that orders "2" before "10".

        """
        return (0, int(number), "") if number.isdigit() else (1, 0, number)

    @classmethod
    def same_day_first(
        cls, rows: list[tuple[tuple[str, str, str], date]]
    ) -> set[tuple[str, str, str]]:
        """Keys to import when a subject has several timepoints on one date.

        All timepoints of such a subject and date are identical apart from the
        timepoint number in the source data, so only the lowest number is imported;
        the others are reported for review instead of becoming separate encounters.

        Returns:
            Every key except the higher-numbered timepoints of same-day groups.

        """
        lowest: dict[tuple[str, str, date], tuple[str, str, str]] = {}
        for key, when in rows:
            group = (key[0], key[1], when)
            current = lowest.get(group)
            if current is None or cls.timepoint_order(key[2]) < cls.timepoint_order(
                current[2]
            ):
                lowest[group] = key
        return set(lowest.values())

    @staticmethod
    def _validate_csv_row(row: dict[str | None, str | list[str] | None]) -> None:
        if None in row or any(value is None for value in row.values()):
            raise CommandError("Malformed Bolton timepoints CSV row.")

    @classmethod
    def parse_timepoint_row(
        cls, collection: str, subject: str, number: str, when: str
    ) -> tuple[tuple[str, str, str], date]:
        """Validate one TIMEPOINT row's key and date as the importer does.

        Returns:
            The stripped (collection, subject, timepoint number) key and the date.

        Raises:
            CommandError: if a key part is missing, too long or contains '|', or the
                date is not a complete ISO date.

        """
        key = (cls._cell_str(collection), cls._cell_str(subject), cls._cell_str(number))
        if not all(key):
            raise CommandError("Missing timepoint key.")
        cls._validate_key_length(key)
        try:
            return key, cls._normalize_date(when)
        except CommandError as exc:
            raise CommandError("Invalid timepoint date.") from exc

    @staticmethod
    def timepoint_identifier_value(key: tuple[str, ...]) -> str:
        """Identifier value for a TIMEPOINT row: collection, subject and timepoint number.

        Returns:
            The value stored under SYSTEM_IDENTIFIER_BOLTON_TIMEPOINT.

        """
        return "|".join(key)

    @classmethod
    def _validate_key_length(cls, key: tuple[str, ...]) -> None:
        if any("|" in component for component in key):
            raise CommandError("Timepoint key contains '|'; import rolled back.")
        if len(cls.timepoint_identifier_value(key)) > _KEY_MAX_LENGTH:
            raise CommandError("Timepoint key exceeds 128 characters.")

    @staticmethod
    def timepoint_encounters(value: str) -> list[Encounter]:
        """Encounters that carry a TIMEPOINT identifier value (normally zero or one).

        Returns:
            Up to two encounters, enough to detect a value attached twice.

        """
        return list(
            Encounter.objects.filter(
                identifiers__system=SYSTEM_IDENTIFIER_BOLTON_TIMEPOINT,
                identifiers__value=value,
            ).distinct()[:2]
        )

    @staticmethod
    def attach_timepoint_identifier(encounter: Encounter, value: str) -> None:
        """Record which TIMEPOINT row an encounter belongs to."""
        identifier, _ = Identifier.objects.get_or_create(
            system=SYSTEM_IDENTIFIER_BOLTON_TIMEPOINT,
            value=value,
            defaults={"use": "secondary"},
        )
        encounter.identifiers.add(identifier)

    def _resolve_timepoint(
        self, key: tuple[str, ...], subject: Subject, procedure_code: Coding
    ) -> tuple[Encounter, bool]:
        value = self.timepoint_identifier_value(key)
        # An identifier can be attached to several rows of a many-to-many field, so
        # the "one row, one encounter" rule is checked here rather than by the
        # database.
        encounters = self.timepoint_encounters(value)
        if len(encounters) > 1:
            raise CommandError("Timepoint identifier reconciliation required.")
        if encounters:
            encounter = encounters[0]
            if encounter.subject_id != subject.pk:
                raise CommandError("Timepoint identifier reconciliation required.")
            return encounter, False
        if (
            Encounter.objects.filter(subject=subject)
            .exclude(identifiers__system=SYSTEM_IDENTIFIER_BOLTON_TIMEPOINT)
            .exists()
        ):
            raise CommandError(
                "Legacy encounter reconciliation required; run"
                " link_bolton_timepoints first."
            )
        encounter = Encounter.objects.create(
            subject=subject, procedure_code=procedure_code
        )
        self.attach_timepoint_identifier(encounter, value)
        return encounter, True

    def _resolve_race(
        self, value: Stringable, coding_cache: dict[tuple[str, str], Coding]
    ) -> Coding | None:
        race_map = {
            "1": "2106-3",
            "0": "2054-5",
        }
        normalized = self._cell_str(value)
        code = race_map.get(normalized)
        if not code:
            return None
        system = "urn:oid:2.16.840.1.113883.6.238"
        return coding_cache.get((system, code))

    def _print_summary(self, stats: BoltonStats) -> None:
        self.stdout.write("Import complete")
        self.stdout.write(f"Subjects created: {stats.subjects_created}")
        self.stdout.write(f"Subjects updated: {stats.subjects_updated}")
        self.stdout.write(f"Identifiers created: {stats.identifiers_created}")
        self.stdout.write(f"Identifiers attached: {stats.identifiers_attached}")
        self.stdout.write(f"Encounters created: {stats.encounters_created}")
        self.stdout.write(
            "Encounters skipped (same-day timepoints, see review list):"
            f" {stats.encounters_skipped}"
        )
        for value in stats.same_day_skipped[:5]:
            self.stdout.write(f"  e.g. {value}")
        self.stdout.write(f"Rows skipped: {stats.rows_skipped}")
        self.stdout.write(f"Skeletal patterns missing: {stats.skeletal_missing}")
