"""Tests for linking existing Bolton encounters to their TIMEPOINT rows."""
# pyright: reportUninitializedInstanceVariable=false

from __future__ import annotations

import csv
import io
import tempfile
from datetime import date
from pathlib import Path
from typing import override

import openpyxl
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from archive.constants import (
    SYSTEM_IDENTIFIER_BOLTON_SUBJECT,
    SYSTEM_IDENTIFIER_BOLTON_TIMEPOINT,
)
from archive.management.importers.base import BaseImporter
from archive.management.importers.bolton import BoltonImporter
from archive.models import Encounter, Identifier, Subject


class LinkBoltonTimepointsTests(TestCase):
    """Encounters imported before identifiers existed, linked by subject and date."""

    @override
    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.csv = Path(self.directory.name) / "timepoints.csv"
        self.procedure = BaseImporter._get_or_create_procedure()  # pyright: ignore[reportPrivateUsage]
        self.subject = self.make_subject("B0001")

    def make_subject(self, bolton_id: str) -> Subject:
        """A subject with a Bolton subject identifier."""
        subject = Subject.objects.create(gender="female", birth_date=date(1925, 1, 1))
        identifier, _ = Identifier.objects.get_or_create(
            system=SYSTEM_IDENTIFIER_BOLTON_SUBJECT, value=bolton_id
        )
        subject.identifiers.add(identifier)
        return subject

    def encounter(self, subject: Subject, when: date) -> Encounter:
        """A legacy encounter without a timepoint identifier."""
        return Encounter.objects.create(
            subject=subject, actual_period_start=when, procedure_code=self.procedure
        )

    def write(self, rows: list[tuple[str, str, str, str]]) -> None:
        """Write the TIMEPOINT CSV."""
        with self.csv.open("w", newline="", encoding="utf-8") as target:
            writer = csv.writer(target)
            writer.writerow(
                ["collectionid", "subjectid", "timepointnum", "timepointdate"]
            )
            writer.writerows(rows)

    def link(self, *, apply: bool) -> str:
        """Run the command and return its report.

        Returns:
            The command's standard output.

        """
        out = io.StringIO()
        args = ["link_bolton_timepoints", "--timepoints-file", str(self.csv)]
        if apply:
            args.append("--apply")
        call_command(*args, stdout=out)
        return out.getvalue()

    @staticmethod
    def links() -> dict[str, int]:
        """TIMEPOINT identifier value -> encounter primary key.

        Returns:
            Every link in the database.

        """
        return dict(
            Encounter.objects.filter(
                identifiers__system=SYSTEM_IDENTIFIER_BOLTON_TIMEPOINT
            ).values_list("identifiers__value", "pk")
        )

    def test_dry_run_writes_nothing(self) -> None:
        """Without --apply, the report is printed and no identifier is written."""
        self.encounter(self.subject, date(1930, 2, 7))
        self.write([("CASEBolton", "B0001", "1", "1930-02-07 00:00:00")])
        out = self.link(apply=False)
        self.assertIn("Would link: 1", out)
        self.assertEqual(self.links(), {})
        self.assertFalse(
            Identifier.objects.filter(
                system=SYSTEM_IDENTIFIER_BOLTON_TIMEPOINT
            ).exists()
        )

    def test_unique_date_match_is_linked(self) -> None:
        """One row and one encounter on the same date are linked."""
        first = self.encounter(self.subject, date(1930, 2, 7))
        second = self.encounter(self.subject, date(1931, 4, 7))
        self.write(
            [
                ("CASEBolton", "B0001", "1", "1930-02-07 00:00:00"),
                ("CASEBolton", "B0001", "2", "1931-04-07 00:00:00"),
            ]
        )
        out = self.link(apply=True)
        self.assertIn("Linked: 2", out)
        self.assertEqual(
            self.links(),
            {"CASEBolton|B0001|1": first.pk, "CASEBolton|B0001|2": second.pk},
        )
        self.assertIn("still without a timepoint identifier: 0", out)

    def test_rerun_is_idempotent(self) -> None:
        """A second run finds the links and changes nothing."""
        self.encounter(self.subject, date(1930, 2, 7))
        self.write([("CASEBolton", "B0001", "1", "1930-02-07")])
        self.link(apply=True)
        before = self.links()
        out = self.link(apply=True)
        self.assertIn("Already linked: 1", out)
        self.assertEqual(self.links(), before)

    def test_same_day_timepoints_link_lowest_number(self) -> None:
        """The merged legacy encounter is linked to the lowest same-day timepoint."""
        merged = self.encounter(self.subject, date(1930, 2, 7))
        self.write(
            [
                ("CASEBolton", "B0001", "2", "1930-02-07"),
                ("CASEBolton", "B0001", "1", "1930-02-07"),
            ]
        )
        out = self.link(apply=True)
        self.assertEqual(self.links(), {"CASEBolton|B0001|1": merged.pk})
        self.assertIn(
            "Skipped: same date as a lower timepoint (review list): 1"
            "  e.g. CASEBolton|B0001|2",
            out,
        )
        self.assertIn("still without a timepoint identifier: 0", out)

    def test_two_encounters_on_the_row_date_are_not_guessed(self) -> None:
        """One row but two encounters on its date is reported, not linked."""
        self.encounter(self.subject, date(1930, 2, 7))
        self.encounter(self.subject, date(1930, 2, 7))
        self.write([("CASEBolton", "B0001", "1", "1930-02-07")])
        out = self.link(apply=True)
        self.assertIn("Several encounters on that date: 1", out)
        self.assertEqual(self.links(), {})

    def test_missing_subject_and_missing_encounter_are_reported(self) -> None:
        """Rows without a subject or encounter are counted with examples."""
        self.write(
            [
                ("CASEBolton", "B9999", "1", "1930-02-07"),
                ("CASEBolton", "B0001", "1", "1930-02-07"),
            ]
        )
        out = self.link(apply=True)
        self.assertIn("No unique Bolton subject: 1  e.g. CASEBolton|B9999|1", out)
        self.assertIn("No encounter on that date: 1  e.g. CASEBolton|B0001|1", out)

    def test_linked_legacy_encounter_is_updated_by_the_importer(self) -> None:
        """After linking, import_subjects updates the legacy encounter in place."""
        self.subject.delete()
        workbook = Path(self.directory.name) / "subjects.xlsx"
        book = openpyxl.Workbook()
        sheet = book.active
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
        sheet.append(["CASEBolton", "B0001", "F", "1", "1925-01-01", "Class I", ""])
        book.save(workbook)
        book.close()
        self.write([("CASEBolton", "B0001", "1", "1930-02-07")])
        BoltonImporter(
            dry_run=False,
            include_names=False,
            stdout=io.StringIO(),
            stderr=io.StringIO(),
            skip_timepoints=True,
        ).run(workbook)
        subject = Subject.objects.get()
        legacy = self.encounter(subject, date(1930, 2, 7))
        importer = BoltonImporter(
            dry_run=False,
            include_names=False,
            stdout=io.StringIO(),
            stderr=io.StringIO(),
            timepoints_file=str(self.csv),
        )
        with self.assertRaisesMessage(CommandError, "link_bolton_timepoints"):
            importer.run(workbook)
        self.link(apply=True)
        self.write([("CASEBolton", "B0001", "1", "1930-03-08")])
        importer.run(workbook)
        self.assertEqual(
            list(Encounter.objects.values_list("pk", flat=True)), [legacy.pk]
        )
        self.assertEqual(Encounter.objects.get().actual_period_start, date(1930, 3, 8))

    def test_invalid_rows_stop_before_writing(self) -> None:
        """A bad date or duplicate key stops the command with nothing written."""
        self.encounter(self.subject, date(1930, 2, 7))
        cases = {
            "Invalid timepoint date": [("CASEBolton", "B0001", "1", "07/02/1930")],
            "Duplicate timepoint key": [
                ("CASEBolton", "B0001", "1", "1930-02-07"),
                ("CASEBolton", "B0001", "1", "1930-02-07"),
            ],
        }
        for message, rows in cases.items():
            with self.subTest(message=message):
                self.write(rows)
                with self.assertRaisesMessage(CommandError, message):
                    self.link(apply=True)
                self.assertEqual(self.links(), {})
