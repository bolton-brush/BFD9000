# Data consumption: search, reports, exports and research

## Scope and delivery

This document covers data consumption as a whole, across milestones: search, reporting,
exports, sharing, research and public discovery, including ideas and unresolved choices.
It is all-encompassing in scope, not a finalized specification or a commitment to ship
every idea together. [Milestone 2](milestone-2.md) defines the mostly
consumption-oriented implementation scope expected for that delivery; its concrete
acceptance cases still need definition. The component is not bounded by M2.

## Responsibility and known constraints

Make collection data usable for reporting, exports for the
[AAOF Legacy Collection](https://www.aaoflegacycollection.org/), sharing and clinical
research. AAOF identifies the American Association of Orthodontists Foundation; its
Legacy Collection is an intended export destination. The precise reports, export
specification and first clinical-research task have not yet been selected.

DICOM adoption is a project purpose. Researchers should work with DICOM objects and
their data model; **researcher image downloads are DICOM-only**. Bulk DICOM delivery and
DICOMweb, the HTTP interface for DICOM storage/search/retrieval, are possible
interfaces. There is no agreed release sequence between them.

Use the [shared record and storage rules](record-storage.md) for review filtering,
source-pixel preservation, metadata corrections and related presentation objects.
Default exclusion of `needs review` is a search rule, not an absolute prohibition on
authorized retrieval. Internal browser rendering is not a non-DICOM research export.

## Search, reports and AAOF exports

Search must support selection of subjects, encounters and records relevant to the
consumer's task. The first useful filters, report contents and output examples need
concrete user cases. Do not prescribe an analysis pipeline before the objective is
known.

AAOF export is part of the consumption scope, but no file schema, transport, update
schedule or handling of associated images has been selected. Reconcile recipient
requirements with the agreed DICOM-only researcher-image policy rather than silently
assuming either a format exemption or an already compatible interface.

## Human-visible image sets

### Idea

A consumer could obtain a selected set of radiographs in a form optimized for human
viewing, potentially with a more consistent balance across images. That presentation
need does not establish suitable inputs for model training or quantitative analysis.

Trevor's equalization algorithm from the scanner-comparison paper is a candidate instead
of RGWizard's processing. RGWizard is a desktop radiograph viewer with batch
contrast-adjustment tools. The hypothesis is that Trevor's method may normalize the
images more effectively before equalization, producing more similarly balanced results.
**This advantage has not been verified.** Identify the paper's exact citation, algorithm
revision and implementation before comparing methods.

### Open questions

- Which consumer task needs the presentation, and what does “best visible” mean for that
  task? Similar brightness alone does not establish diagnostic or measurement quality.
- Does Trevor's method improve normalization and visible consistency compared with
  RGWizard on representative scans?
- Can the transformations be represented faithfully while preserving source pixels?
  Arbitrary equalization is not automatically supported by a DICOM presentation state.
  An unsupported operation needs evaluation, not an assumed source-preservation
  exception.
- Should BFD9000 reproduce selected processing capabilities, integrate RGWizard more
  broadly, or provide no such workflow until a use case exists?

A representative-image comparison should record input precision, transformations and
resulting presentation once a task is chosen. No algorithm or full-viewer integration is
selected. Any required DICOM presentation objects must accompany their referenced images
when delivered.

## Box-hosted delivery and sharing

### Idea

BFD9000 could assemble selected DICOM objects and required presentation objects in
another Box folder, then grant an approved Box user access. Researchers could download
repeatedly from Box rather than depend on BFD9000's availability, compute resources and
bandwidth for every transfer.

A researcher might direct an AI assistant or another automated client to that shared
folder. **No particular LLM integration has been verified as supported, authorized or
safe.** Box folder permissions do not determine an external provider's retention,
training or redistribution of data.

### Open questions

- Who requests and approves access, for which users, purposes and duration, and under
  which agreements or charges, if any?
- Which selection rules define the dataset, and do users receive a frozen snapshot or
  subsequent metadata/presentation corrections? Define dataset identity, provenance and
  correction notices for repeat downloads.
- Which Box collaboration/authentication mechanism and automated clients work under the
  intended permissions?
- What are the expiry, revocation, storage-cost and transfer-limit implications?
  Revocation cannot recall copies already downloaded.
- Which external AI services are permitted, under what data-handling conditions? There
  is no blanket permission to upload collection data to an LLM provider.
- Does bulk Box delivery satisfy the task, or is DICOMweb also needed?

The intended benefit is delivery offload, not elimination of dataset-selection, assembly
or access-administration work. No performance, security or cost benefit has been
measured.

## Public Center website and discovery

### Idea

Provide a public Bolton Brush Growth Study Center website describing the Center,
holdings, obtainable data, representative samples and an inquiry or access-request
route. Prospective researchers could understand the collection without needing a
collection-management account.

The website could link to BFD9000, integrate with it or be part of it. No hosting,
content ownership or application boundary is selected. An information website does not
imply public access to the working archive or producer-only management functions.

### Open questions

- Who are the visitors, and what helps them judge whether the collection fits their
  work?
- Which descriptions, inventory information and samples are suitable for publication?
  Publishing records or thumbnails requires an explicit release decision.
- Is an informational site with an inquiry route sufficient, or are searchable holdings
  and access requests needed?
- Who maintains content, approves samples and owns hosting and design?
- Is a separate website or a public area of BFD9000 the better fit?

## Archive-serving options

A PACS is an imaging archive/server. Whether one is needed for the selected consumption
workflows is unresolved. Existing DICOM objects could be ingested, but compatibility,
indexing, transfer verification and authorization would still need implementation and
testing.

Retain these alternatives for evaluation, without selecting one:

| Alternative                            | Responsibility split                                                         |
| -------------------------------------- | ---------------------------------------------------------------------------- |
| BFD9030 as a full DICOM server         | A proposed Rust component implements storage, DICOMweb and access controls.  |
| Orthanc with BFD9030 in front          | Orthanc supplies the DICOM archive; BFD9030 supplies an access layer.        |
| Orthanc with access control in BFD9000 | Orthanc supplies the archive; BFD9000 owns integration and access decisions. |

Orthanc is an existing DICOM server product. Check current plugin capabilities and any
deployed configuration before adopting a new access model. Local paid storage, replacing
Box, or making Box backup-only are not selected requirements.

## Resume design from a consumer task

Choose concrete search, report, AAOF-export or clinical-research cases. Establish the
records and outputs needed, intended analysis/viewing and who may authorize access.
Evaluate presentation, delivery and public discovery against those cases rather than
starting with a PACS product or mandatory RGWizard integration.

BFD9000 issues #44 (DICOM storage), #99 (remote-file caching), #101 (component
ownership) and #109 (RGWizard functionality) provide related context. Their current
descriptions do not by themselves establish the requirements or architecture here.
