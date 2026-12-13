# Detailed specifications

These documents describe the detailed application contracts beneath the
[component architecture and milestones](../architecture/README.md). They include planned
behavior and historical assumptions, not a claim that every endpoint is implemented. A
document move does not resolve a specification conflict.

| Document                                        | Purpose                                                                    |
| ----------------------------------------------- | -------------------------------------------------------------------------- |
| [Use cases](use-cases.md)                       | Acquisition, browsing, maintenance and unfinished export/sharing workflows |
| [Data model](data-model.md)                     | Entity hierarchy, identifiers, storage locations and field ownership       |
| [API requirements](api/requirements.md)         | Frontend endpoints, payloads, validation and planned statuses              |
| [Permissions](permissions.md)                   | User, Curator and Superuser access policy                                  |
| [Image-type reference](image-types.md)          | Historical record-type identifiers and media                               |
| [Storage layer](storage/storage-layer.md)       | Storage abstraction and archival-deletion safeguards                       |
| [Legacy local layout](storage/local-storage.md) | Historical TIFF/file naming, not the new UID-named DICOM archive           |

[API implementation notes](api/implementation-notes.md) retain a historical discrepancy
record. They are not a second API specification or a verified inventory of current
behavior. [Test cleanup](../development/test-cleanup.md) is implementation guidance.

## Reconciliation status

The accepted collection direction is DICOM files in Box for M1, not a mandatory PACS.
Historical acquisition/PACS wording in the older use cases and API is marked as a prior
target. A future PACS service and consumer workflow remain separate choices.

Further detailed reconciliation is still needed: guided Box/Layer acquisition and
resume, source-intake/review eligibility, default review filtering, exact TIFF/STL/PLY
input contracts and collection import/cutover rules. These require explicit contracts
and tests, not guesses introduced during a path move. The model/API/implementation notes
also contain older differences that must be checked against source before use. No
code/API behavior is changed by this documentation reorganization.

## Active conversion work

PR #123 adds a film/intake contract at `bfd9000_web/docs/dicom-film-intake.md` on its
branch. When integrated, place it at `documentation/specifications/dicom-film-intake.md`
and update its relative links and PR description. Its Python source, migrations and
functionality need no rename for this documentation move.

PR #124 adds an operator guide at `bfd9000_web/docs/repeat_import.md`. When integrated,
place it at `documentation/operations/repeat-import.md`; update its settings/storage
links and PR description. Do not copy either feature branch's unmerged guide into this
PR simply to anticipate its destination.

Collection source files remain at `bfd9000_web/docs/collections_data/`; this is an
operational input location, not the specification directory. Source-data cleanup and
synthetic-fixture replacement belong to issue #101, not this documentation change.
