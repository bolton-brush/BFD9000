# Synthetic film DICOM intake

The archive's `dicom` Python package prepares digitized-film DICOM bytes from confirmed
database records. It is not connected to scans, uploads, downloads, searches or any
storage backend. No existing acquisition behavior changes. Independent DICOM object
validation remains pending; do not activate ingestion based on the decoding tests alone.

## Intake and review

A subject owns encounters; each encounter's ImagingStudy groups Series, and each Series
groups DigitalRecord instances. A PhysicalRecord represents the existing film at that
encounter. Compatible Series here means the confirmed RG modality and no mixture of
legacy record-type families. A UID is a DICOM unique identifier; Type 2 means an
attribute must exist but can be empty when unknown. Secondary Capture packages a
digitized image; DF identifies digitized film, RG its radiographic origin, and
MONOCHROME2 means larger unsigned sample values display brighter. Explicit VR records
each attribute's value representation in the output encoding.

The caller is responsible for binding the supplied image to the stated provider content
version. These internal functions do not fetch or verify provider bytes; the first
accepted sample digest becomes the local comparison baseline, not an independent
attestation of source identity. Review resolution and authenticated review screens are
later work, not an implied operation of this package.

`register_source(...)` records the source system, approved root, provider file ID and
provider content-version ID. Together these identify one intake entry. A moved or
renamed file updates its path/name observation, retaining earlier observations. A new
provider version gets a separate entry. Missing stable identity is rejected. Unmatched
entries persist without creating a subject, encounter or digital record. The ordinary
`SourceIntake` manager exposes them; a review UI and search filtering are not provided
here.

`confirm_match(...)` records an explicit actor and reason alongside before/after links
to an existing physical and digital record. The caller must enforce access control; this
internal Python function is not a public authenticated endpoint. Candidate proposals can
be retained in the intake's JSON field, separately from confirmed links. Registration
does not overwrite proposals or curator decisions. After a successful evaluation,
`confirm_match` refuses reassignment of the intake to another clinical record; identity
correction requires a separately reviewed reconciliation, not automatic rematching.
Events and snapshots are database audit records, not an immutable security log; direct
model updates are not an audited correction API.

`encode_intake(id, image)` checks the persisted match and film profile, collection,
subject identifier, encounter date or age, compatible Series, and UID collisions. DICOM
UIDs are the persisted study, series and instance identifiers. Invalid core metadata or
unsupported pixels produce `None` and a durable blocked review entry, not a placeholder
DICOM. Otherwise the function returns bytes and records an eligible evaluation. Unknown
orientation and unconfirmed classification still require review: eligibility does not
mean curator approval. An identical retry reuses UIDs and bytes without another
evaluation event. Changed samples cannot reuse an established content identity; metadata
corrections retain samples and UIDs while recording a new metadata snapshot and revision
digest.

The revision includes contributing parent metadata, not only the digital row. These
checks do not provide concurrent clinical-edit synchronization, a database change queue,
regeneration, upload reconciliation or production-wide UID uniqueness. Those require a
later transaction/worker and database collision-migration design.

The current schema stores legacy `L`/`SM` codings as PhysicalRecord/DigitalRecord
`record_type`. This implementation does not reinterpret those codes as SNOMED clinical
classification or move ownership to Series. Confirmed film origin also requires Series
modality `RG` in the DICOM modality coding system; a filename code alone cannot select
the profile.

## Encoding contract

`FilmMetadata` and `encode_film(image, metadata)` form the pure encoder interface. The
database adapter selects the sole official subject identifier and constructs a
collection-scoped issuer as `<identifier.system>/<collection.short_name>`. Both must fit
DICOM's 64-character long-string values. No internal primary key is used for PatientID.
Name and birth date remain empty even when unused demographics exist in the database.
Sex is mapped to M/F/O or empty. StudyDate is emitted only for a non-uncertain
day-precision encounter date. Exact whole-day age up to 999 days is encoded as `nnnD`;
richer ages remain in the database and optional PatientAge is omitted. No calendar date
is inferred from age.

The profile is Secondary Capture Image Storage `1.2.840.10008.5.1.4.1.1.7`, modality RG,
ConversionType DF. Output uses uncompressed explicit-VR little endian, unsigned
MONOCHROME2 samples. Supported Pillow modes are L and I;16/I;16L/I;16B. Samples,
dimensions and bit depth are unchanged; big-endian 16-bit input is byte-swapped without
changing sample values. Odd pixel payloads receive DICOM padding. Color, palette, alpha,
transparency, multiframe, floating point, signed and unsupported compression inputs are
rejected. The caller must retain original format/compression history: an already
stripped Pillow image cannot reveal earlier lossy processing. No lossless claim applies
to unknown source history.

Unknown required Type 2 attributes are present and empty; required nonempty identifiers
are validated rather than invented. Optional capture timestamps and film row/column
spacing can be supplied to the pure encoder. The database adapter currently omits them.
DPI does not supply calibrated patient spacing. No device, manufacturer, clinical name,
birth date, capture date or conversion date is invented. The encoder does not mint
clinical UIDs or write files.

PatientOrientation describes the unchanged source's rightward/downward pixel axes. The
orientation helper reverses ordered quarter-turn/mirror operations on a confirmed
thumbnail orientation, without transforming pixels. The database adapter accepts
unambiguous legacy rotation-only or flip-only entries. A combined rotation-plus-flip
entry is blocked: existing browser and server transformations disagree about its order.
Unknown or malformed operations are also blocked instead of guessing. Anatomical
projection codes such as LL/PA/HAND are not direction pairs.

## Local verification

Use the repository's managed development environment, described in
[AGENTS.md](../../AGENTS.md). From the repository root:

```sh
nix develop --command bash -c 'cd bfd9000_web && python manage.py test archive.tests.test_dicom_intake archive.tests.test_dicom_film'
```

The synthetic tests use isolated SQLite test databases and in-memory images. They cover
unmatched persistence, retries, curator audit, identity/age/date/profile eligibility,
metadata corrections, UID collisions, unchanged pixels and orientation. The normal
`python manage.py test archive.tests archive.tests.storage` discovery includes these
tests. PostgreSQL execution and concurrent-write guarantees have not been demonstrated.

DICOM decoding, file-meta checks and pixel equality are not an independent standards
validator. `dciodvfy` was unavailable on the execution host, and the attempted Nix
package `nixpkgs#dicom3tools` was unavailable. Complete independent object validation
before declaring this profile conformant or enabling ingestion. Normative references:
[SC module table](https://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_A.8.html),
[SC equipment](https://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_C.8.6.html),
[general image](https://dicom.nema.org/medical/dicom/current/output/chtml/part03/sect_C.7.6.html).

STL and PLY are not implemented. Their mandatory metadata and PLY preservation route
remain unresolved under [issue 122](https://github.com/bolton-brush/BFD9000/issues/122).
Historical source import still requires confirmed Box actor/root identity and
content-version access. Storage replacement/readback, new incomplete-acquisition
handling, all-search review exclusion, presentation states and correction propagation
remain later work; this package neither satisfies nor closes those requirements.
