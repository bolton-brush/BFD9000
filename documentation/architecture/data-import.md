# Data import: already digitized material

## Responsibility

Bring existing collection data into BFD9000 without requiring staff to reacquire the
physical material. This includes database information with no image file attached, not
just copying images. Curators manage unresolved information through the normal
record-correction workflow.

## Inputs and resulting state

- **All Google Sheets collection data:** import new entries and update existing BFD9000
  data. During migration, sheet values overwrite conflicting application values,
  including operator corrections. After the final update and cutover, BFD9000 is
  authoritative and Sheets is no longer used for collection management. There is no
  continuing two-way synchronization.
- **Historical radiographs:** read the existing digitized files in `box.BBGSC`, the Box
  account holding the historical collection. Originals remain unchanged there.
- **3D study models:** include both STL and PLY source files. Their inclusion is agreed;
  the DICOM representation for each format still needs verification.
- **Provenance:** retain the original filename and a stable source reference in BFD9000,
  independently of the destination filename.

Every source file is accounted for by a converted record or an unresolved review entry.
Records link to subjects and encounters when those are known. Repeated import runs must
recognize previously handled files rather than create duplicates.

## Conversion and uncertainty

Apply the [shared record and storage rules](record-storage.md). With sufficiently
certain core information, produce DICOM directly in `box.BFD9k`, BFD9000's working Box
archive. Do not copy every original into that account with a JSON sidecar as an
intermediate representation.

If the minimum information is uncertain, leave the original as it is in `box.BBGSC` and
retain a review entry linked to its filename and source reference. Do not invent
identity or dates to manufacture a placeholder DICOM object. Lesser uncertainty can
remain on a record already stored as DICOM.

For supported radiographs, BFD9020, the AI classification service, proposes type and
rotation/flip with confidence information. Low-confidence results and unsupported types
go to manual review; improving AI coverage does not block import. A model file must not
be required to pass a radiograph classifier.

Review uses the same correction screen as the post-scan workflow. An empty review queue
is not a prerequisite for accounting for the existing collection.

## Technical questions

- Verify the relevant DICOM object types and coverage in dicom4ortho, the Python
  DICOM-generation library under consideration, for radiographs and each mesh format.
  Preserve geometry and provenance through any necessary mesh conversion; STL support
  does not establish PLY support.
- Choose stable source identifiers and matching rules for repeatable file and Sheets
  imports. Establish how updates are recognized without duplicating subjects, encounters
  or records.
- Verify the Box permission needed to read the historical sources. Generating new DICOM
  objects does not require server-side copying of unchanged originals or imply that
  source Editor access is needed.
- Measure AI acceptance limits against an operator-checked sample. Retain reasons for
  review; confidence scores alone are not established error rates.

## Related work

BFD9000 issues #16 (filename extraction), #14 and #15 (DICOM attributes), #44 (storage),
#92 (AI limitations) and #99 (remote-file caching) are context for this component. Their
descriptions need reconciliation with the agreed rules before being used as
implementation specifications.
