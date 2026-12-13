"""Link existing Bolton encounters to the TIMEPOINT rows they were imported from.

Encounters created before encounters had identifiers carry no record of their
spreadsheet row, so ``import_subjects bolton`` refuses to update them. This command
attaches the row identifier (SYSTEM_IDENTIFIER_BOLTON_TIMEPOINT) where the match is
unambiguous and reports everything else. It changes nothing unless ``--apply`` is given.
"""

from __future__ import annotations

import csv
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, override

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from archive.constants import (
    SYSTEM_IDENTIFIER_BOLTON_SUBJECT,
    SYSTEM_IDENTIFIER_BOLTON_TIMEPOINT,
)
from archive.management.importers.bolton import BoltonImporter
from archive.models import Encounter, Subject

if TYPE_CHECKING:
    from datetime import date

    from django.core.management.base import CommandParser


@dataclass
class LinkReport:
    """Outcome counts, one per CSV row, plus encounters no row claimed."""

    linked: int = 0
    already_linked: int = 0
    no_subject: int = 0
    no_encounter_on_date: int = 0
    several_encounters_on_date: int = 0
    several_rows_on_date: int = 0
    encounter_linked_elsewhere: int = 0
    unclaimed_encounters: int = 0
    examples: dict[str, list[str]] = field(default_factory=lambda: defaultdict(list))

    def note(self, outcome: str, key: tuple[str, str, str]) -> None:
        """Count one row outcome and keep up to five example keys."""
        setattr(self, outcome, getattr(self, outcome) + 1)
        if len(self.examples[outcome]) < 5:  # noqa: PLR2004
            self.examples[outcome].append(
                BoltonImporter.timepoint_identifier_value(key)
            )


class Command(BaseCommand):
    """Attach TIMEPOINT row identifiers to matching existing Bolton encounters."""

    help = (
        "Link existing Bolton encounters to their TIMEPOINT spreadsheet rows by subject"
        " and date. Dry run unless --apply is given."
    )

    @override
    def add_arguments(self, parser: CommandParser) -> None:
        _ = parser.add_argument(
            "--timepoints-file", required=True, help="Bolton TIMEPOINT CSV to link from"
        )
        _ = parser.add_argument(
            "--apply",
            action="store_true",
            help="Write the identifiers. Without it, only report what would be linked.",
        )

    @override
    def handle(self, *args: object, **options: object) -> None:
        path = Path(str(options["timepoints_file"])).expanduser().resolve()
        if not path.is_file():
            raise CommandError(f"Timepoints CSV not found: {path}")
        rows = self._read_rows(path)
        apply = bool(options["apply"])
        with transaction.atomic():
            report = self._link(rows)
            if not apply:
                transaction.set_rollback(True)
        self._print(report, apply=apply)

    @staticmethod
    def _read_rows(path: Path) -> list[tuple[tuple[str, str, str], date]]:
        """Parse key and date of every row; any invalid row stops the command.

        Returns:
            (collection, subject, timepoint) keys with their dates, in file order.

        Raises:
            CommandError: on missing columns, invalid keys or dates, or duplicates.

        """
        rows: list[tuple[tuple[str, str, str], date]] = []
        with path.open(newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh, strict=True)
            fields = {
                (name or "").strip().lower(): name for name in reader.fieldnames or []
            }
            required = ("collectionid", "subjectid", "timepointnum", "timepointdate")
            missing = [name for name in required if name not in fields]
            if missing:
                raise CommandError(
                    f"Timepoints CSV missing columns: {', '.join(missing)}"
                )
            seen: set[tuple[str, str, str]] = set()
            for number, raw in enumerate(reader, start=2):
                try:
                    key, when = BoltonImporter.parse_timepoint_row(
                        raw[fields["collectionid"]],
                        raw[fields["subjectid"]],
                        raw[fields["timepointnum"]],
                        raw[fields["timepointdate"]],
                    )
                except CommandError as exc:
                    raise CommandError(f"{exc} (line {number})") from exc
                if key in seen:
                    raise CommandError(f"Duplicate timepoint key (line {number}).")
                seen.add(key)
                rows.append((key, when))
        return rows

    @staticmethod
    def _link(rows: list[tuple[tuple[str, str, str], date]]) -> LinkReport:
        report = LinkReport()
        imported = BoltonImporter.same_day_first(rows)
        claimed: set[int] = set()
        subjects: dict[str, Subject | None] = {}
        for key, when in rows:
            value = BoltonImporter.timepoint_identifier_value(key)
            if BoltonImporter.timepoint_encounters(value):
                report.note("already_linked", key)
                continue
            if key[1] not in subjects:
                found = list(
                    Subject.objects.filter(
                        identifiers__system=SYSTEM_IDENTIFIER_BOLTON_SUBJECT,
                        identifiers__value=key[1],
                    ).distinct()[:2]
                )
                subjects[key[1]] = found[0] if len(found) == 1 else None
            subject = subjects[key[1]]
            if subject is None:
                report.note("no_subject", key)
                continue
            if key not in imported:
                # A higher-numbered timepoint sharing its date with another one of
                # the same subject: the importer skips it too, pending review.
                report.note("several_rows_on_date", key)
                continue
            candidates = list(
                Encounter.objects.filter(subject=subject, actual_period_start=when)[:2]
            )
            if not candidates:
                report.note("no_encounter_on_date", key)
                continue
            if len(candidates) > 1:
                report.note("several_encounters_on_date", key)
                continue
            encounter = candidates[0]
            if encounter.identifiers.filter(
                system=SYSTEM_IDENTIFIER_BOLTON_TIMEPOINT
            ).exists():
                report.note("encounter_linked_elsewhere", key)
                continue
            BoltonImporter.attach_timepoint_identifier(encounter, value)
            claimed.add(encounter.pk)
            report.note("linked", key)
        bolton_subjects = Subject.objects.filter(
            identifiers__system=SYSTEM_IDENTIFIER_BOLTON_SUBJECT
        )
        report.unclaimed_encounters = (
            Encounter.objects.filter(subject__in=bolton_subjects)
            .exclude(identifiers__system=SYSTEM_IDENTIFIER_BOLTON_TIMEPOINT)
            .exclude(pk__in=claimed)
            .distinct()
            .count()
        )
        return report

    def _print(self, report: LinkReport, *, apply: bool) -> None:
        self.stdout.write("Applied." if apply else "Dry run: nothing was written.")
        labels = {
            "linked": "Linked" if apply else "Would link",
            "already_linked": "Already linked",
            "no_subject": "No unique Bolton subject",
            "no_encounter_on_date": "No encounter on that date",
            "several_encounters_on_date": "Several encounters on that date",
            "several_rows_on_date": "Skipped: same date as a lower timepoint (review list)",
            "encounter_linked_elsewhere": "Encounter already linked to another row",
        }
        for name, label in labels.items():
            count = getattr(report, name)
            examples = report.examples.get(name) or []
            suffix = (
                f"  e.g. {', '.join(examples)}" if examples and name != "linked" else ""
            )
            self.stdout.write(f"{label}: {count}{suffix}")
        self.stdout.write(
            "Bolton encounters still without a timepoint identifier:"
            f" {report.unclaimed_encounters}"
        )
