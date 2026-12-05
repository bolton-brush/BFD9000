# Plan: DICOM-first collection management in Box

The Bolton Brush Growth Study Center holds longitudinal growth-study radiographs and 3D
study models at Case Western Reserve University (CWRU). This plan defines the agreed end
state of **phase 1: collection management for curators and scanning staff**. It
describes a target, not a claim that the capabilities are implemented.

DICOM adoption is itself a project objective. Researchers are intended to work with
DICOM objects and their data model, rather than receive a parallel TIFF/PNG/JPEG
research export. Producing DICOM files does not require choosing a DICOM server first:
phase 1 stores those files in Box, CWRU's cloud file-storage service.

**The research objectives and downstream data pipeline are not yet defined.** Later
phases are not committed delivery stages. The possible presentation, Box-based research
delivery and public website directions are recorded separately in
[Research access and public website: ideas and open decisions](research-directions.md).
RGWizard, a desktop radiograph viewer with batch contrast-adjustment tools, is a
possible source of presentation functionality. Its integration is exploratory, not a
phase-1 completion requirement.

## Components and terms

| Name                                   | Role in this plan                                                                                                                                                                                                  |
| -------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| BFD9000                                | The collection-management web application in this repository, with its database. Curators and scanning staff use it to manage subjects, encounters and digital records.                                            |
| Collection, subject, encounter, record | A collection groups study participants; a subject is one participant; an encounter is a visit at a recorded age; a record represents a digital radiograph or model. The application also tracks physical holdings. |
| BFD9010                                | The scanner-control application on a scanning workstation. A 3D-scanner driver is the current direction, but manual model uploads remain sufficient for phase 1.                                                   |
| BFD9020                                | The AI service proposing radiograph classification and, where supported, rotation/flip, with confidence scores. Unsupported or uncertain results go to manual review.                                              |
| dicom4ortho                            | The Python DICOM-generation library considered for the conversion inside BFD9000. Exact attribute and object-type coverage still needs verification.                                                               |
| DICOM object                           | A standardized imaging object containing the image or model representation and its metadata. The SOP Class defines its object type; the SOP Instance UID uniquely identifies an instance.                          |
| Presentation state                     | A separate DICOM object describing supported display adjustments while leaving the referenced image pixels unchanged. Support depends on the image and operation.                                                  |
| box.BBGSC                              | The Box account holding the historical source files. Those originals remain unchanged; after cutover, it is not the destination for new collection work.                                                           |
| box.BFD9k                              | The Box account managed by BFD9000, holding the working DICOM archive.                                                                                                                                             |
| Review inbox                           | The planned application view listing records that need an operator's attention. It uses the same correction screen as the post-scan workflow.                                                                      |
| PACS / DICOMweb                        | A PACS is an imaging archive/server; DICOMweb provides HTTP operations to store, search and retrieve DICOM objects. Neither is required for phase 1.                                                               |

## Phase 1 end state

**BFD9000 is the working collection-management system; Google Sheets is retired from
ongoing use; the working digital archive is DICOM in Box. Only producers of data have
access: curators and scanning staff, not researchers.**

### The existing collection is accounted for

- All Google Sheets collection data has been imported or updated in BFD9000. Until
  cutover, sheet values overwrite conflicting application values, including operator
  corrections. After the final update, BFD9000 is authoritative and Sheets is no longer
  used for collection management. There is no continuing two-way synchronization.
- The import covers existing radiographs and **both STL and PLY 3D model files**, not
  radiographs alone. Records are linked to their subjects and encounters when known.
- Each source file is accounted for by a converted record or an unresolved review entry.
  An empty review queue is **not** required to finish phase 1.
- Historical originals stay unchanged in box.BBGSC. BFD9000 retains the original
  filename and source reference independently of destination naming.

### The working archive is DICOM-first

- When the minimum information is sufficiently certain, BFD9000 stores an actual DICOM
  file in box.BFD9k, named `<SOPInstanceUID>.dcm`. There are no JSON metadata sidecars
  waiting for a later conversion phase.
- The project's minimum information includes the subject identifier, encounter date/age
  information, and an appropriate modality/SOP Class. This is the project's acceptance
  rule, not a claim that every DICOM object requires known values for all those fields.
  Preserve known age/date precision rather than inventing a date.
- Classification, orientation, rotation or anatomy may still need review after
  conversion, provided the chosen DICOM object's conformance requirements can be met
  without inventing values. Storage eligibility and review completeness are separate.
- If the minimum information is uncertain, the imported source remains as it is in
  box.BBGSC. BFD9000 keeps a review entry with its original filename and source
  reference; it does not manufacture a placeholder DICOM object.
- The exact DICOM representation for **each** model input format still needs technical
  verification. STL support does not establish PLY support; any necessary conversion
  must preserve model geometry and provenance. Supporting both inputs is agreed, not
  optional future scope.

### Staff can continue producing and correcting records

- New radiograph scans enter the DICOM workflow and are stored as DICOM in box.BFD9k,
  without a parallel TIFF/PNG preservation archive or sidecar. A possible future
  maintenance tool exporting a legacy format is not phase-1 scope or a reason to keep
  duplicate formats now.
- Staff can upload 3D models manually, **one at a time through the normal Add Record
  path**. This includes PLY output from the scanner's existing software.
- BFD9010 may gain a driver controlling the 3D scanner. That is the current direction,
  not a prerequisite for phase-1 completion and not a separate new BFD component.
- Operators can correct imported and newly acquired records through the shared post-scan
  correction screen. RGWizard is not the review tool.
- Metadata-repair background jobs can correct DICOM attributes when mappings or record
  information improve. The implementation must handle object identity, references and
  versioning correctly; this is not a promise that every correction can overwrite the
  same DICOM instance indiscriminately.

### Review status is explicit, not an access prohibition

- Low-confidence classifications and types BFD9020 cannot handle go to manual review.
  Improving AI coverage does not block the collection import.
- A record needing review remains visible as such when opened or explicitly included in
  a search. **All searches exclude `needs review` records by default**, with an explicit
  option to include them. Unidentified items remain reachable in the review inbox even
  when they cannot be placed in subject browsing.
- A DICOM object can exist while its record needs review. The review flag alone does not
  prohibit future authorized retrieval; phase 1 has no researcher access anyway.

### Presentation does not replace source pixels

When display adjustments are provided, use DICOM presentation states where supported, or
another suitable non-destructive DICOM representation. Preserve the original image
pixels. If reproducing a presentation requires companion DICOM objects, their image
references must remain valid.

This constrains presentation work; it does **not** require full RGWizard integration or
settle an equalization algorithm. Researcher image downloads, when introduced, will be
DICOM-only. Internal browser rendering is not a non-DICOM research export.

### Storage and access remain deliberately limited

- box.BFD9k remains the working DICOM storage service; box.BBGSC retains the historical
  originals. Box is not reduced to backup-only storage in phase 1.
- Curators and scanning staff can manage the collection. Researcher accounts, access
  applications, grants and dataset distribution are outside phase 1.
- No PACS choice, DICOMweb deployment, paid disk-storage migration or research-compute
  platform is a phase-1 prerequisite.
- DICOM files carry standardized object metadata, but they do not replace the
  application database or its backup: review state, source links and other
  BFD9000-specific information remain application responsibilities.

## Phase 1 system boundary

The diagram shows the target state, not the current deployment. The model-to-DICOM
mapping is a technical check still to complete, as described above.

```mermaid
flowchart LR
  SHEETS["Google Sheets<br/>final update, then retired"]
  SOURCES["box.BBGSC<br/>historical originals unchanged"]
  STAFF["Curators and scanning staff<br/>browse, acquire, upload, review"]
  SCAN["BFD9010<br/>radiograph scanner control"]
  APP["BFD9000 + database<br/>import, DICOM generation, review"]
  AI["BFD9020<br/>supported radiograph proposals"]
  BOX["box.BFD9k<br/>working DICOM objects"]
  REVIEW["Review entries<br/>including sources not yet convertible"]
  SHEETS -->|"authoritative until cutover"| APP
  SOURCES -->|"read sources; retain provenance"| APP
  STAFF -->|"normal scan and Add Record paths"| APP
  STAFF -->|"request scan"| SCAN
  SCAN -->|"acquired image via browser"| APP
  APP -->|"classification request"| AI
  AI -->|"proposals and confidence"| APP
  APP -->|"eligible objects; UID filenames"| BOX
  APP -->|"unresolved information"| REVIEW
  REVIEW -->|"shared correction screen"| STAFF
```

## Technical checks within the agreed boundary

These are implementation investigations, not reasons to reopen the project purpose or
commit later phases:

- **DICOM mapping:** check the relevant SOP Classes, attribute requirements, pixel
  representation and handling of unknown values, including STL and PLY inputs. Verify
  dicom4ortho's coverage and record any additional conversion needed.
- **Identity and correction:** distinguish metadata corrections from changes requiring
  new object identity; preserve links between images and presentation objects.
- **Import traceability:** choose stable source identifiers so repeated runs can update
  Sheets data and recognize previously handled files without duplicating records.
- **Source access:** verify the Box permissions required to read historical sources. The
  new import generates DICOM; it does not require a server-side copy of every unchanged
  source into box.BFD9k. Do not assume Editor access is needed.
- **Review confidence:** measure acceptance limits against an operator-checked sample
  and retain reasons for review. Do not treat confidence scores as established error
  rates or require unsupported model types to pass radiograph classification.

## Beyond phase 1: no fixed pipeline yet

The earlier sequence of sidecars, server deployment, backlog conversion and Box-only
backups is superseded. Conversion now belongs to phase 1; there is no separate later
TIFF/PNG-to-DICOM backlog phase. A future PACS could ingest the existing DICOM objects,
subject to compatibility, indexing, transfer verification and access controls.

The downstream research objectives must guide any further pipeline. In particular:

- Bulk DICOM delivery and DICOMweb are possible researcher interfaces, not an agreed
  release sequence.
- A shared Box folder containing selected DICOM objects might avoid routing repeated
  downloads through BFD9000. Its authorization and external-AI policy are unresolved.
- Human-visible presentation may use Trevor's scanner-comparison-paper algorithm rather
  than RGWizard's, but the suspected normalization advantage is unverified.
- A public Bolton Brush Growth Study Center website could describe the collection,
  available data and samples; its integration with BFD9000 is undecided.

The [research directions note](research-directions.md) preserves these ideas, their
uncertainties and the point at which to resume discussion. None is a phase-1 exit
condition.

### Server alternatives retained for future evaluation

Three earlier alternatives remain possible, without an endorsed choice:

| Alternative                            | Responsibility split                                                             |
| -------------------------------------- | -------------------------------------------------------------------------------- |
| BFD9030 as a full DICOM server         | A proposed Rust component implements storage, DICOMweb and access controls.      |
| Orthanc with BFD9030 in front          | Orthanc supplies the DICOM archive; BFD9030 supplies an access layer.            |
| Orthanc with access control in BFD9000 | Orthanc supplies the archive; BFD9000 owns the integration and access decisions. |

Orthanc is an existing DICOM server product. Its deployed configuration and current
plugin capabilities must be checked before using it for a new access model. Do not
assume that paying for local storage, replacing Box, building BFD9030, or exposing
DICOMweb is necessary until a research workflow justifies it.

## Related work

Issue references are pointers for scope reconciliation, not a claim that their existing
descriptions already match this plan. No new implementation issues are created by this
document.

- #16: extracting information from source filenames.
- #14 and #15: DICOM attribute handling, including secondary-capture information.
- #44: DICOM storage work; distinguish phase-1 DICOM files in Box from later serving.
- #92: AI classification/orientation problems; manual review remains the accepted
  fallback, not an AI-improvement dependency.
- #99: remote-file caching, relevant when accessing Box files repeatedly.
- #101: repository/component ownership; reconcile any conversion/server assumptions
  before implementation.
- #109: RGWizard functionality; no longer an obligatory parallel phase-1 workstream.
- BFD9010 #13: modular scanner support; a 3D driver does not block manual uploads.

## Historical whiteboard sketches

The original drawings explain where the discussion started, **not the current phase
boundaries**. Their later server/storage stages and RGWizard dependency are not
commitments in this revision. The separate `9011` scanner component shown there is
superseded by the BFD9010-driver direction.

- [Original Phase 0 and Phase 1 steps](images/whiteboard-phase0-and-step1.jpg)
- [Original Phases 1 to 4](images/whiteboard-phases1-to-4.jpg)
