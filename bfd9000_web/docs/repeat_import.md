# Repeat Bolton encounter imports

The Django `import_subjects bolton` command imports a local subject workbook and a
TIMEPOINT CSV, or reads both through the application's configured Box storage route.
It creates subjects and encounters and updates previously mapped encounter dates.
Run it from the repository root against an explicitly selected development database.
This guide does not authorize production execution.

Validation limitation: the documented `nix develop` entry point did not finish in
the implementation environment because it was still building unrelated STL tooling
when the caller deadline interrupted it. Tests passed using the repository-derived
development Python environment directly. Treat the commands below as operator
instructions requiring environment validation, not as completed execution evidence.

## Identity and overwrite behavior

An encounter mapping stores the logical dataset namespace (`--source-key`, default
`bolton`) and the three CSV values `collectionid`, `subjectid`, `timepointnum`.
Leading/trailing whitespace is stripped from those three CSV values, but the namespace
is retained exactly, including whitespace. Each component must be nonblank and at most
128 characters. Dates, file paths, content hashes and row positions are not identity.
Reuse the namespace for the same dataset after moving a
file or switching its storage location; never repurpose it for another dataset.
A natural row already registered under another namespace requires reconciliation.

The database enforces one mapping per source/natural key and one mapping per encounter.
Different timepoint numbers remain distinct even when their dates are identical.
Rerunning updates the original encounter's ordinary date fields and historical
procedure code, including overwriting application-side date corrections. The source
sets day precision and clears date uncertainty. Unmentioned encounters are not deleted.

## Prerequisites and stop conditions

Apply Django migrations, including the mapping-table migration and required coding
seeds, before importing. The subject workbook needs `Sheet1` and columns
`collectionid`, `subjectid`, `sex`, `ethnicitycode`, `birthdate`, `angleclass`, `brushid`.
The CSV needs `collectionid`, `subjectid`, `timepointnum`, `timepointdate`.
Use complete ISO dates, for example `1940-01-01`. Duplicate normalized nonblank column
headers, including unused columns, are rejected rather than choosing a value.

For the local commands below, select SQLite explicitly with
`DB_ENGINE=django.db.backends.sqlite3` on every invocation. It uses
`bfd9000_web/db/db.sqlite3` in this checkout, not a configurable `DB_NAME` path.
Before migrations or imports, confirm that target without querying database rows:

```sh
DB_ENGINE=django.db.backends.sqlite3 systemd-runner -- nix develop --command python bfd9000_web/manage.py shell --command 'from django.conf import settings; db = settings.DATABASES["default"]; print(db["ENGINE"], db["NAME"])'
```

Proceed only if the printed engine and absolute path identify the intended disposable
development database. Stop otherwise. Keep this output private if paths are sensitive.
For other databases, the existing application settings use `DB_ENGINE` and
`DB_NAME`, `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`; this guide does not authorize
or provide a production procedure. Settings resolve environment values before dotenv
and secret-file defaults. Do not copy production credentials into a development clone.

Missing or duplicate timepoint keys, invalid/missing dates, unknown subjects,
collection mismatches and inconsistent mappings stop the import with `CommandError`.
Workbook row validation failures also stop rather than skip rows. Subject, setup,
encounter and mapping writes belong to one database transaction and roll back together.

If a matching subject already has an unmapped encounter when a new mapping is needed,
the command refuses to guess which encounter belongs to the source row. Stop and obtain
an independently reviewed explicit reconciliation plan. This command supplies no legacy
adoption or reconciliation tool, and migration creates no mappings for existing data.
Do not delete historical encounters or change namespaces to bypass this stop condition.
An existing valid mapping can still be updated when unrelated unmapped encounters
exist; those encounters are left unchanged and are never adopted.

## Local files and dry-run

Replace the illustrative file paths below with authorized local files. Run from the
repository root using the managed development environment:

```sh
DB_ENGINE=django.db.backends.sqlite3 systemd-runner -- nix develop --command python bfd9000_web/manage.py import_subjects bolton --file /path/to/subjects.xlsx --timepoints-file /path/to/timepoints.csv --source-key bolton --dry-run
```

A successful dry-run prints a rollback message and retains no database row changes,
including setup collections, procedure codes or mappings. It still reads the inputs
and validates through the normal write path inside a transaction. Remove `--dry-run`
only after checking the selected database and reviewing the source and stop conditions.
A successful real run prints `Import complete`; rerunning retains the encounter IDs.
Dry-run is not a concurrency or production-cutover rehearsal.

Omitting `--file` retains the local `BoltonSubjects2.xlsx` default. Omitting the local
`--timepoints-file` retains the bundled CSV default. Prefer explicit paired files to
avoid unintentionally combining datasets. `--no-timepoints` imports subjects only and
does not open the CSV.

## Read-only Box inputs

Box paths are relative to the configured storage root, not URLs or local paths.
The command uses the existing `settings.GET_DJANGO_STORAGE()` adapter's Box route,
authentication and
application configuration; it introduces no separate credentials. In ordinary debug
configuration the Box route can be a local test backend, not real Box. Confirm the
application's existing storage configuration before interpreting a successful read
as a Box read. In [application settings](../BFD9000/settings.py), `DEBUG=True` with
`DEBUG_USE_BOX=False` selects a temporary local backend for the `box://` route;
`DEBUG_USE_BOX` other than the exact string `False` selects real Box in debug mode.
With `DEBUG=False`, the route always uses real Box. `BOX_FOLDER_ID` selects its root;
`BOX_DEVELOPER_TOKEN` or `BOX_JWT_CONFIG_FILE` supplies the existing authentication.
An authorized operator must verify these effective settings and the approved source
account/root privately before any real read. Do not enable real Box solely to test
these flags. The [storage overview](storage_layer/storage_layer.md) explains the layers,
not credential provisioning.

```sh
DB_ENGINE=django.db.backends.sqlite3 systemd-runner -- nix develop --command python bfd9000_web/manage.py import_subjects bolton --box-file imports/subjects.xlsx --box-timepoints-file imports/timepoints.csv --source-key bolton --dry-run
```

`--box-file` cannot accompany `--file`; `--box-timepoints-file` cannot accompany
`--timepoints-file`. Mixing local and Box input pairs is rejected. Selecting Box
requires an explicit `--box-timepoints-file` or `--no-timepoints`; there is no bundled
CSV fallback in Box mode. Inputs are streamed into a temporary directory retained for
the import and removed on success or error. The command opens and reads the backend;
it does not call backend writes, directory creation or existence checks. Source files
remain unchanged. A read failure stops before database import begins.

## Boundaries

This covers repeat Bolton TIMEPOINT encounter imports, not a complete repeat-import
system. Richardson and Lancaster semantics, physical-record flags/imports, DICOM,
source deletion, legacy reconciliation, concurrent import coordination and final
production cutover are outside this behavior. Box transport is tested with mocks;
real Box access and PostgreSQL runtime acceptance require separate authorization and
verification.

Existing subject-field update rules remain unchanged: missing ethnicity or skeletal
classification does not clear a stored value, and an existing collection is not moved.
This slice establishes authoritative encounter-date updates, not spreadsheet authority
for every subject field. Normal command errors avoid source row contents; do not share
debug tracebacks publicly because chained parser exceptions can contain source values.
