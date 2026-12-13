# Milestone 2 (phase 2): facilitate data consumption

## Outcome

**Users can find collection data and obtain useful reports and data for their work.**
This milestone concerns [data consumption](data-consumption.md): search, reports,
exports for the AAOF Legacy Collection, sharing and clinical research.

M2 defines the implementation expected for this delivery and is **mostly
consumption-oriented**. The component document covers consumption across all milestones,
including ideas beyond this delivery; it is not itself the M2 checklist. The outcomes
below identify this milestone's expected scope, while the concrete workflows and
acceptance cases remain to be selected. M2 does not require every consumption idea to be
implemented or prevent work in other components when needed to support those outcomes.

## Intended usable state

- Users can search for the subjects, visits and records relevant to their task and
  understand the results, including review status when explicitly included.
- Reports turn collection data into useful information for defined consumer tasks.
- AAOF exports have an agreed recipient workflow and output specification.
- Authorized users can obtain or share the selected data through a defined delivery
  workflow. Researcher image downloads remain DICOM-only.

These are capability outcomes, not a complete acceptance specification. The first
concrete workflows, users, report contents, AAOF requirements and access rules still
need definition. No particular research analysis pipeline is implied.

## Design and acceptance decisions

Use concrete consumer tasks to select a minimal usable set of search, report and export
cases. Establish who can request and approve access, what data they receive, and what
counts as a successful delivery. Follow the component document's open questions for
presentation, Box-based sharing and public discovery without assuming that every
exploratory idea must ship.

Neither full RGWizard integration nor a PACS/DICOMweb deployment is a predetermined
implementation requirement. Public website scope is also undecided. A DICOM folder
shared through Box is a candidate delivery mechanism, not an approved access model or
evidence that external AI services can safely receive collection data.

Completion requires the selected consumption workflows to work in production; this
document does not assert that the unresolved workflow specifications are already
settled.
