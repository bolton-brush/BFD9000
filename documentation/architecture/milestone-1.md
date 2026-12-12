# Milestone 1 (phase 1): automated, faster and less error-prone scanning

## Outcome

**Curators and scanning staff use BFD9000 for collection management and new digitization
instead of Google Sheets and proprietary, multi-step scanning procedures. Scanning is
faster and less error-prone.**

This milestone serves producers of data: curators and scanning staff. Its scope is
[data import](data-import.md) and [data acquisition](data-acquisition.md), using the
[shared record and storage rules](record-storage.md).

M1 defines the implementation expected for this delivery and is **mostly
acquisition-oriented**, including the initial collection import. The component documents
cover their areas across all milestones; this milestone does not require every
acquisition capability or exploratory idea described there. The state below defines its
delivery boundary.

## Operator workflow goal

For driver-backed 3D scanning, reduce the current tens-of-steps procedure to two
repeated operator actions after selecting the Box/Layer once:

1. **Prepare:** place the model requested by BFD9000 in the scanner, close the door and
   click Scan.
1. **Return:** remove the model when safe, put it back in its original Box/Layer and
   confirm return to continue or finish.

BFD9000, not the operator, chooses the next model from the selected Box/Layer by
tracking what has not yet been scanned. Scanning and saving happen automatically between
the two operator actions; they are not additional numbered operator steps. Pausing
preserves the location and outstanding task so resumption does not require re-entering
the box or manually choosing the next model.

This is the intended simplified driver-backed workflow, not a claim that the 3D driver
exists. The manual Add Record path below remains available.

## 2D scanning direction

For radiographs, explore selecting an entire file, then having BFD9000 prompt the
operator for what is still missing. This is a proposed file-level acquisition workflow,
not an already implemented queue. What “file” means here, its selection, ordering and
missing-record checks still need detailed design.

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
a non-authoritative example illustrating a possible BFD9010-driven 3D scanning loop. It
covers Box/Layer selection, preparation, progress with upcoming models, completion,
exceptions and resumption. It does not establish that the driver exists or make it an
additional completion requirement. The mockup may contain issues: its progress
presentation, timing and backend-status mapping, for example, are not a settled design.
Implement the agreed workflow outcomes, not pixel-for-pixel conformity to the example.

## Acceptance still to define

The two-action 3D loop above is the workflow-simplification target; it does not yet
establish a measured speed or error-rate improvement. Evaluate the design with
representative operators. DICOM object mappings and handling of incomplete new
acquisitions also need verification as identified in the component documents.

## Boundary

Access within this milestone is limited to curators and scanning staff, not researchers.
This milestone is limited to producer-facing collection management and digitization. Box
provides working storage; no separate imaging server is required to complete it.
