# Repeat Bolton encounter imports

`import_subjects bolton` imports the Bolton subject workbook and the TIMEPOINT CSV. It
can be run again with a corrected spreadsheet: each TIMEPOINT row updates the encounter
it created the first time instead of adding a new one, including when the row's date was
corrected. `link_bolton_timepoints` prepares a database whose encounters were imported
before this behaviour existed.

This covers the Bolton collection. Lancaster and Richardson imports don't have it yet.

## How an encounter is matched to its row

When the importer creates an encounter for a TIMEPOINT row, it gives the encounter an
identifier (see Encounter Identifiers in [the data model](data_model.md)):

| Field    | Value                                                                      |
| -------- | -------------------------------------------------------------------------- |
| `system` | `https://orthodontics.case.edu/fhir/identifier-system/bolton-timepoint`    |
| `value`  | `<collectionid>\|<subjectid>\|<timepointnum>`, e.g. `CASEBolton\|B0001\|1` |
| `use`    | `secondary`                                                                |

On the next import, the row finds its encounter through that identifier. Dates, file
paths and row order are not part of it, so a corrected date or a reordered file still
updates the same encounter.

The value must fit in 128 characters and its parts can't contain `|`. One identifier
belongs to one encounter; the importer checks this, because the database allows an
identifier to be attached to several records.

## Same-day timepoints

When a subject has several timepoints on the same date, only the **lowest timepoint
number** is imported. The others are skipped and listed in the import summary. In
`BoltonTimepoints2.csv` that is 66 cases (133 rows): within each, every column is
identical except the timepoint number, so they may be duplicates or real visits with a
wrong date.

They are reviewed in a list kept next to the spreadsheet, `BoltonTimepoints2.review.md`.
Once a case is decided and the spreadsheet corrected, the next import picks it up: a
timepoint that gets its own date becomes an encounter, and a removed duplicate is no
longer mentioned.

## What an import changes

- **Subjects:** created or updated from the workbook, as before.
- **Encounters:** the spreadsheet date replaces the encounter date, including a date
  corrected in the application: until the switch-over, the spreadsheet is the
  authoritative copy. The date is stored with day precision and not marked uncertain.
- Encounters that no row mentions are left unchanged; nothing is deleted.

The whole import is one database transaction. Any of these stops it and rolls everything
back, with an error that doesn't show row contents:

- a missing, duplicate or too-long timepoint key, or a key containing `|`;
- a missing or invalid date (use ISO dates, e.g. `1940-01-01`);
- an unknown subject, or a subject in a different collection;
- duplicate column headers, or an invalid workbook row;
- a row identifier found on two encounters, or on another subject's encounter;
- **a subject with an encounter that has no TIMEPOINT identifier**, when the row needs a
  new encounter. The importer can't tell whether that encounter belongs to the row, so
  it doesn't guess. Run `link_bolton_timepoints` first (below).

## Linking encounters imported earlier

Databases populated before encounters had identifiers, such as production, have Bolton
encounters with no TIMEPOINT identifier. `link_bolton_timepoints` attaches the
identifiers where the match is certain:

- a row is linked to an encounter of the same subject **on the same date**, if that is
  the only encounter on that date. For same-day timepoints, only the lowest number is
  linked, as in the import;
- everything else is reported and left alone: rows without a matching subject or
  encounter, several encounters on the date, the skipped same-day timepoints, and
  encounters already linked to another row.

It writes nothing unless `--apply` is given. Running it again finds the existing links
and changes nothing.

```sh
python bfd9000_web/manage.py link_bolton_timepoints --timepoints-file /path/to/BoltonTimepoints2.csv
python bfd9000_web/manage.py link_bolton_timepoints --timepoints-file /path/to/BoltonTimepoints2.csv --apply
```

The report lists counts per outcome with up to five example keys, and the number of
Bolton encounters still without a TIMEPOINT identifier. Those need a decision before the
first import: link them by hand in Django admin (Encounter → Identifiers), or delete
them if they are duplicates.

## Running an import

Back up the database first: the import overwrites encounter dates, and reverting the
code doesn't restore them. Then run a dry run, which goes through the whole import and
rolls it back:

```sh
python bfd9000_web/manage.py import_subjects bolton --file /path/to/subjects.xlsx --timepoints-file /path/to/timepoints.csv --dry-run
```

Check the summary, then run it again without `--dry-run`. A second run with the same
files reports no new encounters.

- `--file` defaults to `BoltonSubjects2.xlsx` in the current directory, and
  `--timepoints-file` to the bundled `docs/collections_data/BoltonTimepoints2.csv`. Name
  both files explicitly, so a workbook isn't combined with the wrong CSV.
- `--no-timepoints` imports subjects only and doesn't read a CSV.
- The workbook needs `Sheet1` with columns `collectionid`, `subjectid`, `sex`,
  `ethnicitycode`, `birthdate`, `angleclass`, `brushid`. The CSV needs `collectionid`,
  `subjectid`, `timepointnum`, `timepointdate`.

## Reading the files from Box

`--box-file` and `--box-timepoints-file` read the workbook and CSV through the
application's configured Box storage, with paths relative to its root folder
(`BOX_FOLDER_ID`):

```sh
python bfd9000_web/manage.py import_subjects bolton --box-file imports/subjects.xlsx --box-timepoints-file imports/timepoints.csv --dry-run
```

- Both files must come from the same place: Box and local options can't be mixed. With
  `--box-file`, give `--box-timepoints-file` or `--no-timepoints`; there's no bundled
  CSV default.
- The files are copied to a temporary directory for the import and deleted afterwards.
  Nothing is written to Box.
- In debug mode with `DEBUG_USE_BOX=False`, the `box://` storage is a local test folder,
  not Box. See [the storage layer](storage_layer/storage_layer.md).

## Not covered

- Lancaster and Richardson repeat imports, and physical-record imports (#80, #89).
- Subject fields keep their existing update rules: a missing ethnicity or skeletal
  classification in the workbook doesn't clear a stored value, and a subject isn't moved
  to another collection.
- Two imports running at the same time aren't coordinated; run one at a time.
- Error messages avoid row contents, but debug tracebacks can include them; don't share
  tracebacks publicly.
