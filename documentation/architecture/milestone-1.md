# Milestone 1 (phase 1): automated, faster and less error-prone scanning

## Outcome

**Curators and scanning staff use BFD9000 for collection management and new digitization
instead of Google Sheets and proprietary, multi-step scanning procedures. Scanning is
faster and less error-prone.**

This milestone serves producers of data: curators and scanning staff. Its scope is
[data import](data-import.md) and [data acquisition](data-acquisition.md), using the
[shared record and storage rules](record-storage.md).

## State at completion

- All Google Sheets collection data has been imported or updated. Sheet values win
  conflicts through the final import; after cutover, BFD9000 is authoritative and Sheets
  is no longer used for collection management.
- Existing radiographs and STL/PLY models are accounted for as converted records or
  linked review entries. Historical originals remain unchanged in `box.BBGSC`.
- Eligible records are DICOM objects in `box.BFD9k`, named by SOP Instance UID, not
  source files accompanied by JSON sidecars.
- Scanning staff can acquire new radiographs through the integrated workflow, check AI
  proposals, correct information and save DICOM without maintaining parallel legacy
  files or repeating the old multi-step procedure.
- Staff can add newly digitized 3D models manually, one at a time through Add Record,
  including PLY output from the scanner software. A BFD9010 3D-scanner driver is not
  needed to satisfy this path.
- Uncertain records are visible and actionable through the shared correction screen and
  review inbox. Search defaults exclude them with explicit inclusion available.
  Completion does not require an empty review queue or expanded AI coverage.

## Design deliverables

The [dental-study-model scanning mockup](../mockups/dental-model-scanning/README.md) is
a reviewable design for a possible BFD9010-driven 3D scanning loop. It covers Box/Layer
selection, preparation, progress with upcoming models, completion, exceptions and
resumption. It does not establish that the driver exists or make it an additional
completion requirement.

## Acceptance still to define

The desired gains in scanning speed and error reduction are agreed outcomes, but no
measured baseline or quantitative target has been selected. Define representative
operator acceptance cases and collect timing/error evidence before declaring those gains
achieved. DICOM object mappings and handling of incomplete new acquisitions also need
verification as identified in the component documents.

## Boundary

Access within this milestone is limited to curators and scanning staff, not researchers.
This milestone is limited to producer-facing collection management and digitization. Box
provides working storage; no separate imaging server is required to complete it.
