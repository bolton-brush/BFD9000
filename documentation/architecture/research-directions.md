# Research access and public website: ideas and open decisions

## Where the discussion stands

[Phase 1](dicom-migration-plan.md#phase-1-end-state) has an agreed producer-facing
boundary: curators and scanning staff manage collection metadata, radiographs and 3D
models in BFD9000, with eligible records stored as DICOM in Box. Researcher access is
outside that phase.

**There is not yet a sufficiently clear research objective to define the downstream data
pipeline.** The ideas below are worth retaining, not an approved architecture,
implementation backlog or ordered set of later phases. In particular, RGWizard
integration, a PACS/DICOMweb service and a public website are not phase-1 completion
requirements.

A project objective is to popularize DICOM by having researchers work with DICOM objects
and their storage model. Researcher image downloads must therefore remain DICOM-only:
bulk DICOM files and DICOMweb are possible delivery paths, not a parallel TIFF/PNG/JPEG
research-export service.

## Human-visible image sets and presentation

### Idea

Allow a researcher to obtain a selected set of radiographs in a form optimized for human
viewing, potentially with a more consistent balance across images. This is a
presentation use case; it should not be assumed to define the appropriate input for
model training, quantitative measurement or every future study.

Trevor's equalization algorithm from the scanner-comparison paper is a candidate instead
of RGWizard's processing. The working hypothesis is that it may normalize the images
more effectively before equalization, producing more similarly balanced results. **That
advantage has not been verified.** The paper's exact citation, algorithm revision and
implementation still need to be identified before comparison.

### Constraints already agreed

- Preserve the original image pixels. Use DICOM presentation states where supported, or
  another suitable non-destructive DICOM representation.
- Researcher image downloads remain DICOM-only. A human-visible rendition is not a
  reason to introduce PNG/JPEG export.
- If a selected presentation uses a separate DICOM object, deliver it with the
  referenced image and preserve its references.
- RGWizard is not the curator review tool, and integrating its full toolset is not an
  agreed phase-1 requirement.

### What remains uncertain

- Which research task needs a human-visible image set, and what “best visible” means for
  that task. Similar brightness alone does not establish diagnostic or measurement
  quality.
- Whether Trevor's method improves normalization and visible consistency compared with
  RGWizard's method on representative scans.
- Which operations can be represented faithfully without changing source pixels. An
  arbitrary normalization/equalization algorithm is not automatically supported by a
  DICOM presentation state; any unsupported operation needs evaluation, not an assumed
  exception to source preservation.
- Whether BFD9000 should reproduce selected processing capabilities, integrate RGWizard
  more broadly, or provide no such workflow until a research use case exists.

A useful next investigation, once the use case is chosen, is a representative-image
comparison of both methods, recording input precision, transformations and the resulting
presentation. No algorithm is selected by this note.

## Box-hosted delivery of selected DICOM datasets

### Idea

BFD9000 could assemble a selected dataset by copying the relevant DICOM objects and any
required presentation objects to another Box folder, then grant an approved Box user
access to that folder. The researcher could retrieve the files repeatedly from Box
rather than depend on BFD9000's availability, compute resources and bandwidth for every
download.

The researcher might also direct an AI assistant or another automated client to the
shared folder. **That is an intended possibility, not a finding that any particular LLM
integration is supported, authorized or safe.** Box folder permissions control access to
the folder; they do not establish how an external AI provider retains, trains on or
redistributes data obtained from it.

### What remains uncertain

- The first concrete research use case and its cohort-selection requirements.
- Who requests and approves access, for which people, purposes and duration, and under
  which agreements or charges, if any.
- Whether researchers use Box collaborations, another authentication mechanism, or both;
  which automated clients work under the intended permissions.
- Whether a delivered dataset is a frozen snapshot or receives later metadata and
  presentation corrections. Dataset identity, provenance and correction notices need a
  rule if researchers can repeatedly download copies.
- Expiry, revocation, storage cost and Box transfer limits. Revoking folder access
  cannot recall copies already downloaded.
- Which external AI services are permitted and under what data-handling conditions. No
  blanket permission to upload collection data to an LLM provider is established.
- Whether bulk DICOM folders satisfy the research need or a PACS/DICOMweb service is
  also justified. Neither is assigned a later phase number yet.

The potential benefit is delivery offload, not automatic elimination of all BFD9000
work: cohort selection, dataset assembly and access administration would still need an
owner. No performance, security or cost benefit has been measured.

## Public Bolton Brush Growth Study Center website

### Idea

Provide a public landing website explaining the Center, the scope of its holdings, what
data might be obtainable, representative samples and how to inquire about or request
access. This would help prospective researchers understand the collection before they
need a collection-management account.

The website could link to BFD9000, integrate with it, or be implemented as part of it.
**No ownership, hosting arrangement or application boundary has been selected.** A
public information site does not imply public access to the working archive or
producer-only management functions.

### What remains uncertain

- Intended visitors and the information needed to decide whether the collection fits
  their research.
- The collection inventory, descriptions and samples suitable for public release.
  Publication of any record or thumbnail requires an explicit release decision.
- Whether the first site is informational with an inquiry route, or needs searchable
  holdings and an access-request workflow.
- Who maintains public content, approves samples and owns hosting and design.
- Whether a separate public site or a public area of BFD9000 best fits those needs.

## Resume here

The next planning discussion should start with **one concrete researcher task**, not
with a PACS product or a requirement to integrate RGWizard. Establish what records the
researcher needs, what analysis or viewing they intend, and who may authorize it. Then
evaluate presentation, delivery and public discovery against that task.

Keep the following distinctions explicit:

| Agreed constraint                                                                           | Idea or unresolved choice                                                                          |
| ------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------- |
| DICOM adoption is a purpose; researcher image downloads are DICOM-only.                     | Bulk Box folders, DICOMweb, or both.                                                               |
| Original image pixels are preserved; use non-destructive DICOM presentation where possible. | Trevor's algorithm versus RGWizard, and whether either is appropriate for the first research task. |
| Phase 1 serves curators and scanning staff.                                                 | Researcher selection, applications, approval and distribution.                                     |
| Phase 1 keeps the working DICOM archive in Box.                                             | A future PACS, its software/storage and whether Box ever becomes backup-only.                      |
| The ideas and their uncertainty are preserved here.                                         | A public website's scope, ownership and relationship to BFD9000.                                   |

These open decisions do not block the agreed phase-1 collection-management end state.
