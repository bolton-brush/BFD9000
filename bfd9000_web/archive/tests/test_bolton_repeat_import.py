"""Synthetic end-to-end checks for repeat Bolton encounter imports."""
# pyright: reportUninitializedInstanceVariable=false

from __future__ import annotations

import csv
import io
import tempfile
from datetime import date
from pathlib import Path
from typing import override
from unittest.mock import patch
from zipfile import ZipFile

import openpyxl
from django.apps import apps
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase

from archive.management.importers.bolton import BoltonImporter
from archive.models import BoltonTimepointMapping, Encounter, Subject
from archive.storage.box import BoxStorageBackend
from archive.storage.django import DjangoStorageAdapter
from archive.storage.urihandler import URIStorageBackend


class BoltonRepeatImportTests(TestCase):  # noqa: PLR0904
    """Use migration-seeded codes and temporary, nameless source fixtures."""

    @override
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.workbook = Path(self.directory.name) / "subjects.xlsx"
        self.timepoints = Path(self.directory.name) / "timepoints.csv"
        workbook = openpyxl.Workbook()
        sheet = workbook.active
        assert sheet is not None  # noqa: S101
        sheet.title = "Sheet1"
        sheet.append(
            [
                "collectionid",
                "subjectid",
                "sex",
                "ethnicitycode",
                "birthdate",
                "angleclass",
                "brushid",
            ]
        )
        sheet.append(["SYNTHETIC", "TEST001", "F", "1", "1930-01-01", "Class I", ""])
        workbook.save(self.workbook)
        workbook.close()
        self.write_timepoints([("SYNTHETIC", "TEST001", "1", "1940-01-01")])

    def write_timepoints(self, rows: list[tuple[str, str, str, str]]) -> None:
        """Replace the synthetic CSV."""
        with self.timepoints.open("w", newline="", encoding="utf-8") as target:
            writer = csv.writer(target)
            writer.writerow(
                ["collectionid", "subjectid", "timepointnum", "timepointdate"]
            )
            writer.writerows(rows)

    def run_import(self, *, dry_run: bool = False) -> None:
        """Import the paired synthetic sources."""
        BoltonImporter(
            dry_run=dry_run,
            include_names=False,
            stdout=io.StringIO(),
            stderr=io.StringIO(),
            timepoints_file=str(self.timepoints),
        ).run(self.workbook)

    def test_corrected_date_updates_original_encounter(self) -> None:
        """A corrected date replaces fields without changing encounter identity."""
        self.run_import()
        original_pk = Encounter.objects.get().pk
        self.write_timepoints([("SYNTHETIC", "TEST001", "1", "1940-02-02")])
        self.run_import()
        self.assertEqual(
            list(Encounter.objects.values_list("pk", flat=True)), [original_pk]
        )
        encounter = Encounter.objects.get()
        self.assertEqual(encounter.actual_period_start, date(1940, 2, 2))
        self.assertEqual(encounter.actual_period_start_raw, "1940-02-02")

    @staticmethod
    def database_snapshot() -> dict[str, list[dict[str, object]]]:
        """Capture every installed model's persisted values.

        Returns:
            Rows by model label, ordered by primary key.

        """
        return {
            model._meta.label: list(model.objects.order_by("pk").values())
            for model in apps.get_models()
        }

    def test_duplicate_workbook_headers_fail_without_disclosing_names(self) -> None:
        """Normalized duplicate columns are ambiguous, including unused columns."""
        original = self.workbook.read_bytes()
        for name in ("subjectid", "PRIVATE-HEADER"):
            with self.subTest(header=name):
                self.workbook.write_bytes(original)
                workbook = openpyxl.load_workbook(self.workbook)
                sheet = workbook["Sheet1"]
                column = sheet.max_column + 1
                if name != "subjectid":
                    sheet.cell(1, column, name)
                    column += 1
                sheet.cell(1, column, f" {name.upper()} ")
                sheet.cell(2, column, "PRIVATE-VALUE")
                workbook.save(self.workbook)
                workbook.close()
                before = self.database_snapshot()
                with self.assertRaisesMessage(
                    CommandError, "Duplicate Bolton source headers."
                ) as raised:
                    self.run_import()
                self.assertEqual(
                    str(raised.exception), "Duplicate Bolton source headers."
                )
                self.assertEqual(self.database_snapshot(), before)

    def test_duplicate_csv_headers_roll_back_without_disclosing_names(self) -> None:
        """CSV duplicates abort subject writes instead of selecting one column."""
        for name in ("subjectid", "PRIVATE-HEADER"):
            with self.subTest(header=name):
                headers = ["collectionid", "subjectid", "timepointnum", "timepointdate"]
                values = ["SYNTHETIC", "TEST001", "1", "1940-01-01"]
                if name != "subjectid":
                    headers.append(name)
                    values.append("PRIVATE-VALUE")
                headers.append(f" {name.upper()} ")
                values.append("TEST001" if name == "subjectid" else "PRIVATE-VALUE")
                with self.timepoints.open("w", newline="", encoding="utf-8") as target:
                    writer = csv.writer(target)
                    writer.writerow(headers)
                    writer.writerow(values)
                before = self.database_snapshot()
                with self.assertRaisesMessage(
                    CommandError, "Duplicate Bolton source headers."
                ) as raised:
                    self.run_import()
                self.assertEqual(
                    str(raised.exception), "Duplicate Bolton source headers."
                )
                self.assertEqual(self.database_snapshot(), before)

    def test_duplicate_key_rolls_back_whole_import(self) -> None:
        """Different dates cannot disambiguate duplicated source identities."""
        before = self.database_snapshot()
        self.write_timepoints(
            [
                ("SYNTHETIC", "TEST001", "1", "1940-01-01"),
                ("SYNTHETIC", "TEST001", "1", "1940-02-02"),
            ]
        )
        with self.assertRaisesMessage(CommandError, "Duplicate timepoint key"):
            self.run_import()
        self.assertEqual(self.database_snapshot(), before)

    def test_blank_unused_headers_remain_accepted(self) -> None:
        """Only nonblank names participate in duplicate-header rejection."""
        workbook = openpyxl.load_workbook(self.workbook)
        sheet = workbook["Sheet1"]
        sheet.cell(1, 8, " ")
        sheet.cell(1, 9, " ")
        workbook.save(self.workbook)
        workbook.close()
        self.timepoints.write_text(
            "collectionid,subjectid,timepointnum,timepointdate, , \n"
            "SYNTHETIC,TEST001,1,1940-01-01,,\n",
            encoding="utf-8",
        )
        self.run_import()
        self.assertEqual(Encounter.objects.count(), 1)

    def test_namespace_whitespace_is_preserved(self) -> None:
        """Namespace validation does not normalize the caller's identity."""
        BoltonImporter(
            dry_run=False,
            include_names=False,
            stdout=io.StringIO(),
            stderr=io.StringIO(),
            timepoints_file=str(self.timepoints),
            source_key=" synthetic-v1 ",
        ).run(self.workbook)
        self.assertEqual(
            BoltonTimepointMapping.objects.get().source_key, " synthetic-v1 "
        )

    def test_missing_natural_key_rolls_back_whole_import(self) -> None:
        """Every component of the stable row identity is required."""
        for component in range(3):
            with self.subTest(component=component):
                before = self.database_snapshot()
                row = ["SYNTHETIC", "TEST001", "1", "1940-01-01"]
                row[component] = ""
                self.write_timepoints([tuple(row)])
                with self.assertRaisesMessage(CommandError, "Missing timepoint key"):
                    self.run_import()
                self.assertEqual(self.database_snapshot(), before)

    def test_legacy_encounters_require_explicit_reconciliation(self) -> None:
        """An unmapped historical encounter is never adopted by its date."""
        self.run_import()
        BoltonTimepointMapping.objects.all().delete()
        before = self.database_snapshot()
        with self.assertRaisesMessage(CommandError, "reconciliation required"):
            self.run_import()
        self.assertEqual(self.database_snapshot(), before)

    def test_source_subject_ambiguity_fails_closed(self) -> None:
        """Unknown subjects and mismatched collections cannot be silently skipped."""
        for collection, subject in [("OTHER", "TEST001"), ("SYNTHETIC", "UNKNOWN")]:
            with self.subTest(collection=collection, subject=subject):
                before = self.database_snapshot()
                self.write_timepoints([(collection, subject, "1", "1940-01-01")])
                with self.assertRaises(CommandError):
                    self.run_import()
                self.assertEqual(self.database_snapshot(), before)

    def test_timepoint_subject_without_collection_requires_reconciliation(self) -> None:
        """An existing CSV-only subject needs a collection before reconciliation."""
        self.run_import()
        Subject.objects.update(collection=None)
        workbook = openpyxl.load_workbook(self.workbook)
        sheet = workbook["Sheet1"]
        sheet.cell(2, 2, "TEST002")
        workbook.save(self.workbook)
        workbook.close()
        before = self.database_snapshot()
        with self.assertRaisesMessage(
            CommandError, "Timepoint subject/collection reconciliation required."
        ) as raised:
            self.run_import()
        self.assertEqual(
            str(raised.exception),
            "Timepoint subject/collection reconciliation required.",
        )
        self.assertEqual(self.database_snapshot(), before)

    def test_mapping_subject_mismatch_requires_reconciliation(self) -> None:
        """A corrupted binding cannot update another subject's encounter."""
        self.run_import()
        original = Encounter.objects.get().subject
        other = Subject.objects.create(
            gender="unknown",
            birth_date=date(1930, 1, 1),
            collection=original.collection,
        )
        Encounter.objects.update(subject=other)
        before = self.database_snapshot()
        with self.assertRaisesMessage(CommandError, "reconciliation required"):
            self.run_import()
        self.assertEqual(self.database_snapshot(), before)

    def test_logical_namespace_survives_local_path_change(self) -> None:
        """Explicit namespaces retain identity when local files move."""

        def run() -> None:
            call_command(
                "import_subjects",
                "bolton",
                "--file",
                str(self.workbook),
                "--timepoints-file",
                str(self.timepoints),
                "--source-key",
                "synthetic-v1",
                stdout=io.StringIO(),
                stderr=io.StringIO(),
            )

        run()
        original_pk = Encounter.objects.get().pk
        moved = self.timepoints.with_name("moved.csv")
        self.timepoints.rename(moved)
        self.timepoints = moved
        run()
        self.assertEqual(Encounter.objects.get().pk, original_pk)
        self.assertEqual(
            BoltonTimepointMapping.objects.get().source_key, "synthetic-v1"
        )

    def test_box_read_materialization_is_read_only_and_cleaned(self) -> None:
        """Configured Box reads use temporary files removed after import."""
        self.run_import()
        original_pk = Encounter.objects.get().pk
        self.write_timepoints([("SYNTHETIC", "TEST001", "1", "1940-02-02")])
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        contents = {
            Path("subjects.xlsx"): self.workbook.read_bytes(),
            Path("timepoints.csv"): self.timepoints.read_bytes(),
        }
        with (
            patch.object(
                BoxStorageBackend, "_raw_open", autospec=True, side_effect=[1, 2]
            ) as opened,
            patch.object(
                BoxStorageBackend, "_raw_close", autospec=True, return_value=True
            ) as closed,
            patch.object(
                BoxStorageBackend,
                "_raw_read_stream",
                autospec=True,
                side_effect=[
                    iter([contents[Path("subjects.xlsx")]]),
                    iter([contents[Path("timepoints.csv")]]),
                ],
            ),
            patch.object(BoxStorageBackend, "_raw_write_stream") as write,
            patch.object(BoxStorageBackend, "exists") as exists,
            patch.object(BoxStorageBackend, "mkdir") as mkdir,
            patch(
                "archive.management.commands.import_subjects.TemporaryDirectory",
                return_value=directory,
            ),
        ):
            backend = BoxStorageBackend(box_auth=None, box_folder_id="synthetic-root")
            with self.settings(
                GET_DJANGO_STORAGE=lambda: DjangoStorageAdapter(
                    URIStorageBackend({"box": backend})
                )
            ):
                call_command(
                    "import_subjects",
                    "bolton",
                    "--box-file",
                    "subjects.xlsx",
                    "--box-timepoints-file",
                    "timepoints.csv",
                    stdout=io.StringIO(),
                )
            self.assertEqual(opened.call_count, 2)
            self.assertEqual(opened.call_args_list[0].args[1], Path("subjects.xlsx"))
            self.assertEqual(opened.call_args_list[1].args[1], Path("timepoints.csv"))
            self.assertEqual(closed.call_count, 2)
            self.assertEqual(Encounter.objects.get().pk, original_pk)
            self.assertEqual(
                Encounter.objects.get().actual_period_start, date(1940, 2, 2)
            )
            self.assertFalse(Path(directory.name).exists())
            write.assert_not_called()
            exists.assert_not_called()
            mkdir.assert_not_called()

    def test_unchanged_reordered_same_date_rows_keep_ids(self) -> None:
        """Timepoint numbers distinguish identical dates, regardless of row order."""
        rows = [("SYNTHETIC", "TEST001", number, "1940-01-01") for number in ["1", "2"]]
        self.write_timepoints(rows)
        self.run_import()
        identities = dict(
            BoltonTimepointMapping.objects.values_list(
                "timepoint_number", "encounter_id"
            )
        )
        self.assertEqual(len(set(identities.values())), 2)
        self.run_import()
        self.write_timepoints(list(reversed(rows)))
        self.run_import()
        self.assertEqual(
            dict(
                BoltonTimepointMapping.objects.values_list(
                    "timepoint_number", "encounter_id"
                )
            ),
            identities,
        )

    def test_spreadsheet_overwrites_application_date(self) -> None:
        """Rerunning restores the authoritative source date and precision."""
        self.run_import()
        original = Encounter.objects.get().pk
        Encounter.objects.update(
            actual_period_start=date(1950, 1, 1),
            actual_period_start_raw="manual",
            actual_period_start_uncertain=True,
            actual_period_start_precision="year",
        )
        self.run_import()
        encounter = Encounter.objects.get()
        self.assertEqual(encounter.pk, original)
        self.assertEqual(encounter.actual_period_start, date(1940, 1, 1))
        self.assertEqual(encounter.actual_period_start_raw, "1940-01-01")
        self.assertEqual(encounter.actual_period_start_precision, "day")
        self.assertFalse(encounter.actual_period_start_uncertain)

    def test_dry_run_changes_no_tables(self) -> None:
        """Dry-run rolls back setup, subjects, identifiers, encounters and bindings."""
        before = self.database_snapshot()
        self.run_import(dry_run=True)
        self.assertEqual(self.database_snapshot(), before)
        self.run_import()
        self.write_timepoints([("SYNTHETIC", "TEST001", "1", "1940-02-02")])
        before = self.database_snapshot()
        self.run_import(dry_run=True)
        self.assertEqual(self.database_snapshot(), before)

    def test_no_timepoints_ignores_missing_csv(self) -> None:
        """The established subject-only mode does not open a timepoints source."""
        self.timepoints.unlink()
        call_command(
            "import_subjects",
            "bolton",
            "--file",
            str(self.workbook),
            "--no-timepoints",
            stdout=io.StringIO(),
        )
        self.assertFalse(Encounter.objects.exists())
        self.assertFalse(BoltonTimepointMapping.objects.exists())

    def test_box_requires_explicit_timepoint_choice(self) -> None:
        """Remote selection must not silently import the bundled CSV."""
        with self.assertRaisesMessage(
            CommandError, "--box-timepoints-file or --no-timepoints"
        ):
            call_command("import_subjects", "bolton", "--box-file", "subjects.xlsx")

    def test_box_read_failure_cleans_temporary_files(self) -> None:
        """A failed read closes its handle and writes no database rows."""
        before = self.database_snapshot()
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        with (
            patch.object(BoxStorageBackend, "_raw_open", return_value=1),
            patch.object(BoxStorageBackend, "_raw_close", return_value=True) as closed,
            patch.object(
                BoxStorageBackend,
                "_raw_read_stream",
                side_effect=OSError("synthetic failure"),
            ),
            patch(
                "archive.management.commands.import_subjects.TemporaryDirectory",
                return_value=temporary,
            ) as directory,
        ):
            backend = BoxStorageBackend(box_auth=None, box_folder_id="synthetic-root")
            with (
                self.settings(
                    GET_DJANGO_STORAGE=lambda: DjangoStorageAdapter(
                        URIStorageBackend({"box": backend})
                    )
                ),
                self.assertRaisesMessage(CommandError, "Could not read"),
            ):
                call_command(
                    "import_subjects",
                    "bolton",
                    "--box-file",
                    "subjects.xlsx",
                    "--no-timepoints",
                )
            closed.assert_called_once()
            directory.assert_called_once()
            self.assertFalse(Path(temporary.name).exists())
        self.assertEqual(self.database_snapshot(), before)

    def test_invalid_subject_row_aborts_timepoint_import(self) -> None:
        """Workbook validation failures cannot commit a partial import."""
        workbook = openpyxl.load_workbook(self.workbook)
        workbook["Sheet1"].append(
            ["SYNTHETIC", "TEST002", "F", "1", "invalid", "Class I", ""]
        )
        workbook.save(self.workbook)
        workbook.close()
        before = self.database_snapshot()
        with self.assertRaises(CommandError):
            self.run_import()
        self.assertEqual(self.database_snapshot(), before)

    def test_changed_namespace_requires_reconciliation(self) -> None:
        """A different namespace cannot duplicate an already-bound natural row."""
        self.run_import()
        before = self.database_snapshot()
        with self.assertRaisesMessage(CommandError, "reconciliation required"):
            BoltonImporter(
                dry_run=False,
                include_names=False,
                stdout=io.StringIO(),
                stderr=io.StringIO(),
                timepoints_file=str(self.timepoints),
                source_key="other",
            ).run(self.workbook)
        self.assertEqual(self.database_snapshot(), before)

    def test_invalid_namespace_is_command_error(self) -> None:
        """Blank and overlong namespaces fail before any setup writes."""
        for namespace in ["", " ", "x" * 129]:
            with self.subTest(length=len(namespace)):
                before = self.database_snapshot()
                with self.assertRaisesMessage(CommandError, "source-key"):
                    BoltonImporter(
                        dry_run=False,
                        include_names=False,
                        stdout=io.StringIO(),
                        stderr=io.StringIO(),
                        timepoints_file=str(self.timepoints),
                        source_key=namespace,
                    ).run(self.workbook)
                self.assertEqual(self.database_snapshot(), before)

    def test_overlong_natural_key_fails_before_reconciliation(self) -> None:
        """All natural-key components have the same portable length limit."""
        for component in range(3):
            with self.subTest(component=component):
                row = ["SYNTHETIC", "TEST001", "1", "1940-01-01"]
                row[component] = "x" * 129
                self.write_timepoints([tuple(row)])
                before = self.database_snapshot()
                with self.assertRaisesMessage(CommandError, "128 characters"):
                    self.run_import()
                self.assertEqual(self.database_snapshot(), before)

    def test_duplicate_subject_identifier_requires_reconciliation(self) -> None:
        """Neither workbook nor timepoint lookup may choose among subjects."""
        self.run_import()
        original = Encounter.objects.get().subject
        other = Subject.objects.create(
            gender="unknown",
            birth_date=original.birth_date,
            collection=original.collection,
        )
        other.identifiers.set(original.identifiers.all())
        before = self.database_snapshot()
        with self.assertRaisesMessage(CommandError, "Ambiguous Bolton subject"):
            self.run_import()
        self.assertEqual(self.database_snapshot(), before)

    def test_explicit_csv_conflicts_with_no_timepoints_before_read(self) -> None:
        """Contradictory timepoint options fail before opening inputs."""
        for flag in ["--timepoints-file", "--box-timepoints-file"]:
            with (
                self.subTest(flag=flag),
                patch.object(BoxStorageBackend, "_raw_open") as opened,
            ):
                with self.assertRaisesMessage(CommandError, "contradicts"):
                    call_command(
                        "import_subjects",
                        "bolton",
                        "--box-file",
                        "subjects.xlsx",
                        flag,
                        "timepoints.csv",
                        "--no-timepoints",
                    )
                opened.assert_not_called()

    def test_unreadable_workbook_is_safe_command_error(self) -> None:
        """Malformed workbook bytes produce a safe operator error."""
        self.workbook.write_bytes(b"private-source-marker not an XLSX archive")
        before = self.database_snapshot()
        with self.assertRaisesMessage(
            CommandError, "Could not read Bolton import source"
        ) as error:
            self.run_import()
        self.assertNotIn("private-source-marker", str(error.exception))
        self.assertEqual(self.database_snapshot(), before)

    def test_malformed_worksheet_is_safe_command_error(self) -> None:
        """Lazy worksheet parsing failures roll back without exposing source text."""
        with ZipFile(self.workbook) as source:
            entries = {name: source.read(name) for name in source.namelist()}
        worksheet = entries["xl/worksheets/sheet1.xml"]
        entries["xl/worksheets/sheet1.xml"] = worksheet.replace(
            b"</sheetData>", b"<private-source-marker></sheetData>"
        )
        with ZipFile(self.workbook, "w") as target:
            for name, content in entries.items():
                target.writestr(name, content)
        before = self.database_snapshot()
        with self.assertRaisesMessage(
            CommandError, "Could not read Bolton import source"
        ):
            self.run_import()
        self.assertEqual(self.database_snapshot(), before)

    def test_integrity_failure_rolls_back_with_safe_command_error(self) -> None:
        """A conflicting database write aborts the import without exposing values."""
        before = self.database_snapshot()
        with (
            patch.object(
                BoltonTimepointMapping.objects,
                "create",
                side_effect=IntegrityError("private-source-marker"),
            ),
            self.assertRaisesMessage(
                CommandError, "Bolton import database conflict"
            ) as error,
        ):
            self.run_import()
        self.assertNotIn("private-source-marker", str(error.exception))
        self.assertEqual(self.database_snapshot(), before)

    def test_database_rejects_duplicate_mapping_identities(self) -> None:
        """Database constraints reject duplicate keys and encounter bindings."""
        self.run_import()
        mapping = BoltonTimepointMapping.objects.get()
        for duplicate_key in [True, False]:
            with self.subTest(duplicate_key=duplicate_key):
                before = self.database_snapshot()
                with self.assertRaises(IntegrityError), transaction.atomic():
                    encounter = Encounter.objects.create(
                        subject=mapping.encounter.subject,
                        procedure_code=mapping.encounter.procedure_code,
                    )
                    _ = BoltonTimepointMapping.objects.create(
                        source_key=mapping.source_key,
                        collection_id=mapping.collection_id,
                        subject_identifier=mapping.subject_identifier,
                        timepoint_number=mapping.timepoint_number
                        if duplicate_key
                        else "other",
                        encounter=encounter if duplicate_key else mapping.encounter,
                    )
                self.assertEqual(self.database_snapshot(), before)

    def test_multiple_namespace_bindings_require_reconciliation(self) -> None:
        """Conflicting durable bindings cannot silently select an encounter."""
        self.run_import()
        mapping = BoltonTimepointMapping.objects.get()
        other = Encounter.objects.create(
            subject=mapping.encounter.subject,
            procedure_code=mapping.encounter.procedure_code,
        )
        _ = BoltonTimepointMapping.objects.create(
            source_key="other",
            collection_id=mapping.collection_id,
            subject_identifier=mapping.subject_identifier,
            timepoint_number=mapping.timepoint_number,
            encounter=other,
        )
        before = self.database_snapshot()
        with self.assertRaisesMessage(CommandError, "reconciliation required"):
            self.run_import()
        self.assertEqual(self.database_snapshot(), before)

    def test_mixed_local_box_inputs_fail_before_read(self) -> None:
        """Explicit local and Box source conflicts never open remote sources."""
        cases = [
            [
                "--file",
                str(self.workbook),
                "--box-file",
                "subjects.xlsx",
                "--no-timepoints",
            ],
            ["--box-file", "subjects.xlsx", "--timepoints-file", str(self.timepoints)],
            ["--file", str(self.workbook), "--box-timepoints-file", "timepoints.csv"],
            [
                "--box-file",
                "subjects.xlsx",
                "--box-timepoints-file",
                "timepoints.csv",
                "--timepoints-file",
                str(self.timepoints),
            ],
        ]
        for arguments in cases:
            with (
                self.subTest(arguments=arguments),
                patch.object(BoxStorageBackend, "_raw_open") as opened,
            ):
                before = self.database_snapshot()
                with self.assertRaises(CommandError):
                    call_command("import_subjects", "bolton", *arguments)
                opened.assert_not_called()
                self.assertEqual(self.database_snapshot(), before)

    def test_invalid_source_rows_are_sanitized_and_rolled_back(self) -> None:
        """Invalid source rows expose no content and leave no partial writes."""
        marker = "private-source-marker"
        workbook_bytes = self.workbook.read_bytes()
        for case in [
            "missing-value",
            "invalid-birth-date",
            "invalid-utf8",
            "broken-csv",
            "extra-csv-cell",
        ]:
            with self.subTest(case=case):
                self.workbook.write_bytes(workbook_bytes)
                self.write_timepoints([("SYNTHETIC", "TEST001", "1", "1940-01-01")])
                if case in {"missing-value", "invalid-birth-date"}:
                    workbook = openpyxl.load_workbook(self.workbook)
                    workbook["Sheet1"].append(
                        [
                            "SYNTHETIC",
                            marker,
                            "F",
                            "1",
                            "" if case == "missing-value" else marker,
                            "Class I",
                            "",
                        ]
                    )
                    workbook.save(self.workbook)
                    workbook.close()
                elif case == "invalid-utf8":
                    self.timepoints.write_bytes(b"\xff" + marker.encode())
                elif case == "broken-csv":
                    with self.timepoints.open("a") as target:
                        _ = target.write('"' + marker)
                else:
                    with self.timepoints.open("a") as target:
                        _ = target.write(
                            "SYNTHETIC,TEST001,2,1940-01-01," + marker + "\n"
                        )
                before = self.database_snapshot()
                with self.assertRaises(CommandError) as error:
                    self.run_import()
                self.assertNotIn(marker, str(error.exception))
                self.assertEqual(self.database_snapshot(), before)

    def test_invalid_date_rolls_back_earlier_timepoints(self) -> None:
        """Invalid and absent dates abort subjects, setup and earlier encounters."""
        for token in ["not-a-date", ""]:
            with self.subTest(token=token):
                before = self.database_snapshot()
                self.write_timepoints(
                    [
                        ("SYNTHETIC", "TEST001", "1", "1940-01-01"),
                        ("SYNTHETIC", "TEST001", "2", token),
                    ]
                )
                with self.assertRaises(CommandError):
                    self.run_import()
                self.assertEqual(self.database_snapshot(), before)
