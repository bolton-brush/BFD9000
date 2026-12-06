"""Management command entrypoint for historical imports."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Literal, TypedDict, cast, final, override

from BFD9000.conf import settings
from django.core.management.base import BaseCommand, CommandError

from archive.constants import SYSTEM_IDENTIFIER_LANCASTER_SUBJECT
from archive.management.importers.bolton import BoltonImporter
from archive.management.importers.lancaster import LancasterImporter
from archive.management.importers.richardson import RichardsonImporter

if TYPE_CHECKING:
    from django.core.management import CommandParser


class _BoltonDict(TypedDict):
    source: Literal["bolton"]
    file: str
    dry_run: bool
    include_names: bool
    timepoints_file: str | None
    no_timepoints: bool
    source_key: str
    box_file: str | None
    box_timepoints_file: str | None


class _LancasterDict(TypedDict):
    source: Literal["lancaster"]
    file: str
    dry_run: bool
    include_names: bool
    identifier_prefix: str
    identifier_width: int
    identifier_system: str
    collection_short_name: str
    collection_full_name: str


class _RichardsonDict(TypedDict):
    source: Literal["richardson"]
    file: str
    dry_run: bool
    include_names: bool


_CommandDict = _BoltonDict | _LancasterDict | _RichardsonDict


@final
class Command(BaseCommand):
    """Dispatch imports by dataset source."""

    help = "Import historical subjects from supported datasets"

    @override
    def add_arguments(self, parser: CommandParser) -> None:
        subparsers = parser.add_subparsers(dest="source", required=True)

        bolton = subparsers.add_parser("bolton", help="Import Bolton subjects")
        _ = bolton.add_argument(
            "--source-key",
            default="bolton",
            help="Logical dataset namespace; reuse for repeat imports, never repurpose",
        )
        subjects_source = bolton.add_mutually_exclusive_group()
        _ = subjects_source.add_argument(
            "--box-file", help="Workbook path relative to configured Box root"
        )
        _ = subjects_source.add_argument(
            "--file",
            default=None,
            help="Path to BoltonSubjects2.xlsx",
        )
        _ = bolton.add_argument(
            "--dry-run",
            action="store_true",
            default=False,
            help="Parse and validate without writing to the database",
        )
        _ = bolton.add_argument(
            "--include-names",
            action="store_true",
            default=False,
            help="Populate first/last names when available",
        )
        timepoints_source = bolton.add_mutually_exclusive_group()
        _ = timepoints_source.add_argument(
            "--box-timepoints-file", help="CSV path relative to configured Box root"
        )
        _ = timepoints_source.add_argument(
            "--timepoints-file",
            default=None,
            help="Path to BoltonTimepoints2.csv "
            + "(defaults to bundled docs/collections_data)",
        )
        _ = bolton.add_argument(
            "--no-timepoints",
            action="store_true",
            default=False,
            help="Do not import timepoints (skip creating Encounters)",
        )

        lancaster = subparsers.add_parser("lancaster", help="Import Lancaster subjects")
        _ = lancaster.add_argument(
            "--file",
            default="LancasterDemographic.csv",
            help="Path to LancasterDemographic.csv",
        )
        _ = lancaster.add_argument(
            "--dry-run",
            action="store_true",
            default=False,
            help="Parse and validate without writing to the database",
        )
        _ = lancaster.add_argument(
            "--include-names",
            action="store_true",
            default=False,
            help="Populate first/last names when available",
        )
        _ = lancaster.add_argument(
            "--identifier-prefix",
            default="L",
            help="Prefix for formatted Lancaster identifiers",
        )
        _ = lancaster.add_argument(
            "--identifier-width",
            type=int,
            default=8,
            help="Zero-padding width for Lancaster identifiers",
        )
        _ = lancaster.add_argument(
            "--identifier-system",
            default=SYSTEM_IDENTIFIER_LANCASTER_SUBJECT,
            help="Identifier system URL for Lancaster subjects",
        )
        _ = lancaster.add_argument(
            "--collection-short-name",
            default="Lancaster",
            help="Collection short name for Lancaster dataset",
        )
        _ = lancaster.add_argument(
            "--collection-full-name",
            default="Lancaster",
            help="Collection full name for Lancaster dataset",
        )

        richardson = subparsers.add_parser(
            "richardson", help="Import Richardson subjects and physical records"
        )
        _ = richardson.add_argument(
            "--file",
            default=str(
                Path(__file__).resolve().parents[4]
                / "docs"
                / "collections_data"
                / "Richardson Collectionv3.xlsx"
            ),
            help="Path to 'Richardson Collectionv3.xlsx'",
        )
        _ = richardson.add_argument(
            "--dry-run",
            action="store_true",
            default=False,
            help="Parse and validate without writing to the database",
        )
        _ = richardson.add_argument(
            "--include-names",
            action="store_true",
            default=False,
            help="Populate first/last names when available (PHI — use with caution)",
        )

    @override
    def handle(self, *_args, **_options) -> None:  # pyright: ignore[reportUnknownParameterType, reportMissingParameterType]  # noqa: ANN002, ANN003
        options = cast("_CommandDict", _options)  # pyright: ignore[reportInvalidCast]
        if options["source"] == "bolton":
            self._select_bolton_source(options)
            return

        if options["source"] == "lancaster":
            importer = LancasterImporter(
                dry_run=options["dry_run"],
                include_names=options["include_names"],
                stdout=self.stdout,
                stderr=self.stderr,
                identifier_prefix=options["identifier_prefix"],
                identifier_width=options["identifier_width"],
                identifier_system=options["identifier_system"],
                collection_short_name=options["collection_short_name"],
                collection_full_name=options["collection_full_name"],
            )
            importer.run(Path(options["file"]).expanduser().resolve())
            return

        if options["source"] == "richardson":
            importer = RichardsonImporter(
                dry_run=options["dry_run"],
                include_names=options["include_names"],
                stdout=self.stdout,
                stderr=self.stderr,
            )
            importer.run(Path(options["file"]).expanduser().resolve())
            return

        raise CommandError(f"Unknown import source: {options['source']}")

    def _run_bolton(self, options: _BoltonDict) -> None:
        importer = BoltonImporter(
            dry_run=options["dry_run"],
            include_names=options["include_names"],
            stdout=self.stdout,
            stderr=self.stderr,
            timepoints_file=options.get("timepoints_file"),
            skip_timepoints=options.get("no_timepoints", False),
            source_key=options["source_key"],
        )
        importer.run(
            Path(options["file"] or "BoltonSubjects2.xlsx").expanduser().resolve()
        )

    def _select_bolton_source(self, options: _BoltonDict) -> None:
        if options["no_timepoints"] and (
            options.get("timepoints_file") or options.get("box_timepoints_file")
        ):
            raise CommandError("Explicit timepoints CSV contradicts --no-timepoints.")
        if not (options.get("box_file") or options.get("box_timepoints_file")):
            self._run_bolton(options)
            return
        if (
            not options.get("box_file")
            or options.get("file")
            or options.get("timepoints_file")
        ):
            raise CommandError("Box inputs cannot be mixed with local inputs.")
        if not options.get("box_timepoints_file") and not options["no_timepoints"]:
            raise CommandError("Box requires --box-timepoints-file or --no-timepoints.")
        with TemporaryDirectory(prefix="bolton-import-") as directory:
            options["file"] = self._materialize_box(
                options["box_file"], Path(directory) / "subjects.xlsx"
            )
            if options.get("box_timepoints_file"):
                options["timepoints_file"] = self._materialize_box(
                    options["box_timepoints_file"], Path(directory) / "timepoints.csv"
                )
            self._run_bolton(options)

    @staticmethod
    def _materialize_box(remote_path: str, destination: Path) -> str:
        try:
            with (
                settings.GET_DJANGO_STORAGE().open(
                    f"box://{remote_path}", "rb"
                ) as source,
                destination.open("wb") as target,
            ):
                for chunk in source.chunks():
                    _ = target.write(chunk)
        except Exception as exc:
            raise CommandError("Could not read configured Box import source.") from exc
        return str(destination)
