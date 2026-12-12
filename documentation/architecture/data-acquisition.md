# Data acquisition: new digitization

## Scope and delivery

This document covers data acquisition as a whole, across milestones: workflows,
constraints, possible improvements and open design questions. It is not limited to the
first release, and not everything described here is a milestone-1 commitment.
[Milestone 1](milestone-1.md) defines the acquisition-oriented implementation scope
expected for that delivery. The component remains broader and can evolve afterward.

## Responsibility

Digitize physical collection material and register the resulting data in BFD9000.
Scanning staff use one collection workflow rather than Google Sheets and a proprietary,
multi-step scanning procedure. Curators and scanning staff can check and correct record
information within that workflow.

Importing an existing digital collection is a separate responsibility owned by
[data import](data-import.md). Accepting a scanner-produced file through Add Record is
still part of the acquisition workflow when it registers newly digitized material.

## Radiograph acquisition

BFD9010 is the scanner-control application on the scanning workstation. Its acquired
image enters BFD9000 through the operator's browser. BFD9020, the AI service, proposes
classification and supported orientation adjustments; the operator checks or corrects
the proposals through the post-scan screen.

New scans enter the [shared DICOM record workflow](record-storage.md) and are stored as
DICOM in `box.BFD9k`. They do not require a parallel TIFF/PNG preservation archive or
JSON sidecar. A possible maintenance tool exporting a legacy format is not a reason to
maintain duplicate formats now.

## 3D acquisition

Staff can upload STL/PLY model files **manually, one at a time through the normal Add
Record path**. This includes PLY output from the scanner's existing software. The
representation of both input formats in DICOM remains a technical check, not an optional
omission of models.

The current direction is a 3D-scanner driver inside BFD9010, not a separate BFD service.
Direct control is not required for the manual acquisition path to be usable. BFD9010
issue #13 concerns modular scanner support.

### Driver-backed scanning mockup

The [dental-study-model scanning mockup](../mockups/dental-model-scanning/README.md)
explores a driver-backed operator loop: choose a Box/Layer, prepare the prompted model,
scan asynchronously, return the cast to storage, then continue or finish and resume
later. It is an illustrative example to communicate the idea, **not an authoritative UI
specification or an implementation acceptance test**. Details may be incomplete, flawed
or unsuitable for the final workflow; the progress display and its mapping to backend
status, for example, may need revision. It is not a working driver integration. Manual
Add Record uploads remain sufficient for milestone 1.

## Corrections and review

The post-scan correction screen and the review inbox use the same record-correction
workflow. Unsupported or uncertain AI results go to manual review; RGWizard, a desktop
radiograph viewer with contrast-adjustment tools, is not that review tool.

[Shared rules](record-storage.md) distinguish eligibility for DICOM creation from a
record's review status. They also define source-pixel preservation and metadata
corrections.

## Outcome to evaluate in use

Acquisition should make scanning faster and reduce scanning errors while eliminating
repeated metadata entry and the old multi-step procedure. Quantitative speed and error
targets, and handling of a new acquisition that lacks the minimum information for
storage, still need explicit acceptance cases. This document does not invent a new
preservation location for such incomplete acquisitions.
