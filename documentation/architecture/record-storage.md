# Shared record and storage rules

These rules describe the planned archive contract used by import, acquisition and
consumption. They are not a claim that the implementation is complete.

## Records and DICOM objects

A collection groups study participants. A subject is one participant; an encounter is
one visit at a recorded age; a record represents a digital radiograph or model. BFD9000
also tracks physical holdings. Its database retains application-specific information
such as review status and source provenance.

A DICOM object contains a standardized representation and metadata. Its SOP Class
identifies the object type; its SOP Instance UID uniquely identifies an instance. Store
eligible objects in `box.BFD9k`, the Box account managed by BFD9000, with filenames
`<SOPInstanceUID>.dcm`. Use actual DICOM objects, not JSON sidecars awaiting conversion.
Box is the working storage service, not merely a backup destination.

The project's minimum information for conversion includes a sufficiently certain subject
identifier, encounter date/age information, and appropriate modality/SOP Class. This is
a project acceptance rule, not a statement that every DICOM object requires known values
for all those attributes. Preserve known date/age precision; never invent a date or
identity to satisfy a validator.

Classification, rotation, orientation or anatomy can remain under review after DICOM
creation when the selected object's conformance requirements allow it. Attribute
requirements must be checked for that SOP Class; do not assume all such attributes are
optional. Exact DICOM mappings, including STL and PLY model representations and coverage
in dicom4ortho, the Python DICOM-generation library under consideration, remain
technical investigations.

## Review and search

- Separate eligibility for DICOM creation from completeness of review.
- Mark unresolved records `needs review`, retaining proposals and reasons for doubt.
- All searches exclude `needs review` by default, with an explicit option to include
  them. Included or opened records show their review status.
- Unidentified records remain reachable through the review inbox even if subject
  browsing cannot place them.
- A review flag is not an absolute prohibition on authorized retrieval. Authorization
  and default search visibility are different rules.

## Corrections and presentation

Metadata-repair background jobs can update DICOM attributes when mappings or record
information improve. The implementation must distinguish changes that require new object
identity or version handling and preserve references to related objects; it must not
assume every correction can overwrite the same instance indiscriminately.

Preserve original image pixels. Use DICOM presentation states, separate objects holding
supported display adjustments, or another suitable non-destructive DICOM representation
where applicable. When reproducing a presentation requires companion objects, preserve
their references and deliver them with the image.

Researcher image downloads are DICOM-only. Internal browser rendering is not a non-DICOM
research export. These constraints do not choose a contrast algorithm or require full
integration of a particular viewer.

## Application state and preservation

Historical originals remain unchanged in `box.BBGSC`; new radiograph acquisitions are
stored directly as DICOM without a parallel legacy-file archive. Source filenames and
references remain in BFD9000 independently of UID filenames.

DICOM metadata does not replace the application database or its backup. Review state,
source links and access administration remain application responsibilities.
