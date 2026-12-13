# Collection components and delivery milestones

BFD9000 is the collection-management application for the Bolton Brush Growth Study
Center at Case Western Reserve University (CWRU). This documentation describes the
planned system, not a claim that the capabilities are already implemented.

## Components: what the system does

These are ongoing functional areas, not separate deployable services. They can evolve
independently and contribute to more than one milestone.

The component documents cover each area as a whole, across milestones: capabilities,
constraints, possible approaches and unresolved questions. They are all-encompassing in
scope, not a claim that every detail is settled or already implemented. Inclusion in a
component document does not commit a feature to a particular delivery.

| Component                               | Responsibility                                                                                                             |
| --------------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| [Data import](data-import.md)           | Bring already acquired and digitized material into BFD9000: spreadsheet/database data, radiographs and STL/PLY models.     |
| [Data acquisition](data-acquisition.md) | Digitize new material and register it through the scanning and Add Record workflows.                                       |
| [Data consumption](data-consumption.md) | Make the collection useful through search, reports, exports for the AAOF Legacy Collection, sharing and clinical research. |

[Shared record and storage rules](record-storage.md) define how import and acquisition
produce a consistent archive and how records are represented across the system.

## Milestones: what becomes usable

Milestones are delivery outcomes, not names for the components. Milestone 1 is also
called **phase 1** and milestone 2 **phase 2**; the terms refer to the same deliveries.
Their documents define which capabilities are expected to be implemented for that
delivery. **M1 is mostly acquisition-oriented**, including the initial data import; **M2
is mostly consumption-oriented**. These are delivery emphases, not exclusive ownership
of the corresponding components or promises to implement their entire scope.

1. **[Automated, faster and less error-prone scanning](milestone-1.md) (phase 1):**
   curators and scanning staff work in BFD9000 instead of Google Sheets and proprietary,
   multi-step scanning procedures. Phase 1 covers importing the existing collection and
   acquiring new scans. The approach is decided, and implementation is under way in #121
   and #122.
1. **[Facilitate data consumption](milestone-2.md) (phase 2):** users can find
   collection data and obtain useful reports and data. How the collection will be
   consumed is not yet clear: users, report contents, export formats and access rules
   still need definition before the work can be planned in detail.
1. **Subsequent milestones:** define them from evidence collected through real usage
   once milestones 1 and 2 are complete and in production. No additional feature
   sequence or server migration is committed here.

Each milestone document describes only its own outcome, scope and unresolved acceptance
questions. Component documents own the enduring behavior and open design questions,
rather than duplicating them in every milestone.

## Project purpose

DICOM adoption is itself an objective: researchers should use DICOM objects and their
data model to obtain and work with the images. Researcher image downloads are
DICOM-only. A choice of delivery interface does not change that objective.

## Repository organization

Product specifications are organized under
[documentation/specifications](../specifications/README.md); supporting development,
operations and history notes have their own indexes. This is the documentation layout,
not an application package rename.
[Issue #101](https://github.com/bolton-brush/BFD9000/issues/101) owns the separate
source/schema cleanup and research/artifact transfers. It excludes these documentation
moves; no application restructuring is implemented here.

## Historical sketches

The original whiteboards are historical context, not the current component structure or
milestone definitions. Their separate `9011` scanner component is superseded by the
direction of adding a 3D-scanner driver to BFD9010, the scanner-control application.

- [Original Phase 0 and Phase 1 steps](images/whiteboard-phase0-and-step1.jpg)
- [Original Phases 1 to 4](images/whiteboard-phases1-to-4.jpg)
