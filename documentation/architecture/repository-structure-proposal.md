# Proposal: repository structure and component ownership

**Status: proposal following a source audit and owner interview.** No source moves,
artifact transfers, deletions, database resets or history rewrites have been performed.
This document proposes an organization and transition, not implemented capabilities.

## Why change the structure

BFD9000 currently mixes a maintained Django application, historical conversion tools,
training-data utilities, research notebooks, model binaries and two documentation
hierarchies. Directory names do not reliably communicate maintenance status. The source
audit covered every tracked area at `15503c5`; this is not a runtime or clinical
validation of all code.

Keep one collection-management application. Import, acquisition and consumption are
functional areas, not separate services or Django apps solely because they appear as
headings in the product plan. M1 remains mostly acquisition-oriented, including initial
import; M2 remains mostly consumption-oriented. Component documents encompass broader
capabilities and open questions; milestone documents select delivery expectations. The
[scanning mockup](../mockups/dental-model-scanning/README.md) remains illustrative, not
an authoritative UI contract.

## Owner decisions and recommendations

### Decisions collected

- The owner reports no current users of the standalone legacy tools or PR21 code.
- Historical HDD/Google Drive consolidation into Box is complete. Useful history can
  remain in Git if an agent can discover the relevant records later.
- BFD9000 owns matching, review, persistence and storage coordination. Keep
  image-to-DICOM encoding independent of Django; its eventual reusable-library home is
  still subject to comparison, including `dcm4ceph` and `dicom4ortho`.
- AutoSplit's future splitting capability belongs to BFD9020. It should return the
  separated radiographs or sufficient separation information for BFD9000 to create and
  correctly associate/tag the DICOM objects. This is future work, not an existing API.
- Historical training-preparation work belongs in RGWizard. A model belonging only to
  that archival training material can be discarded. This does not authorize assuming
  that an ambiguously named checkpoint belongs to that category.
- Current staging and production databases are disposable. Reconfirm this before any
  reset; the statement is not authorization to reset an instance now, erase Box files,
  or rewrite Git history.

### Recommended import boundary

The owner expects possible additional collections in this instance and imports by other
institutions running their own instances. Maintain shared import machinery with
source-specific adapters rather than make the current Sheets layouts a standard. This is
the recommended design derived from those needs, not a standardized interchange format
already agreed or implemented.

Shared code owns validation, matching, source identity/provenance, repeated-run behavior
and review outcomes. Bolton, Lancaster, Richardson and future adapters translate their
particular inputs into it. Retiring routine Sheets use does not retire importing, nor
require continuing Sheets synchronization. Do not build a universal mapping GUI before
concrete additional sources justify it.

## Proposed BFD9000 layout

```text
BFD9000/
  README.md                 # Product map and contributor entry point
  AGENTS.md                 # Current development rules and specification links
  LICENSE
  CHANGES.md

  django/
    pyproject.toml          # One maintained application dependency definition
    uv.lock
    manage.py
    VERSION
    README.md               # Django development and local execution
    config/                 # Settings, root URLs, ASGI/WSGI
    bfd9000/                # One core Django app, replacing archive
      models.py             # Domain model; split only when useful, not by milestone
      migrations/
      admin.py
      permissions.py
      api/                  # HTTP endpoints, serializers and request validation
      ui/                   # HTML view handlers
      importing/            # Maintained source import/reconciliation
        adapters/           # Collection/source-specific parsers
      acquisition/          # Scan-session orchestration, not scanner drivers
      consumption/          # Selected reports, export and sharing workflows
      dicom/                # Django-independent encoding and explicit metadata inputs
      storage/              # Box/local/URI adapters
      management/commands/  # Thin operator entry points into application services
      templates/bfd9000/
      static/
      tests/
        fixtures/           # Minimal synthetic test inputs
    entrypoint.sh
    Caddyfile
    docker-compose.yml      # Local development stack, not production ownership
  documentation/
    README.md
    architecture/           # Components, milestones and this transition proposal
    specifications/
      use-cases.md
      data-model.md
      api/
      storage/
      permissions.md
    development/            # Shared contributor/testing guidance
    operations/             # Build/run/rollout guidance, not secret configurations
    history/                # Indexed origins and links to retired work
    mockups/                # Explicitly non-authoritative examples
  dev_tools/
    mock_bfd9010/            # Synthetic scanner service for local development
  nix/
  flake.nix
  flake.lock
  Makefile
  .github/
  .vscode/                  # Update active paths; no references to retired tools
```

The maintained Python environment remains the single `django/pyproject.toml` plus
lockfile. A separate library package or workspace becomes justified only when a real
independent consumer needs it.

The internal directories indicate responsibilities, not a mandate to create empty
packages. Implement them by moving existing responsibilities or adding real work. Keep
ORM ownership centralized. Split mixed API/UI handlers and storage coordination
incrementally with tests rather than move a large file and call the architecture fixed.
Pure encoders must not import Django, call Box or allocate application record identity.

## Disposition of existing areas

| Existing area                                                               | Proposed disposition                                                                                                                                                                                                                                                     |
| --------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `bfd9000_web/`                                                              | Move maintained workspace to `django/`; update all build, test, editor and execution paths.                                                                                                                                                                              |
| `bfd9000_web/BFD9000/`                                                      | Rename configuration package to `config/`.                                                                                                                                                                                                                               |
| `bfd9000_web/archive/`                                                      | Rename the core app to `bfd9000/`, including Django app identity in a separately verified schema transition. Do not create import/acquisition/consumption apps merely to mirror documents.                                                                               |
| `bfd9000_web/docs/` specifications                                          | Move into `documentation/specifications/`, preserving detailed contracts and repairing the disagreements with the architecture.                                                                                                                                          |
| `bfd9000_web/docs/api_implementation_notes.md`                              | Retain only verified current implementation notes with a clearly stated status; do not make stale discrepancy notes a second specification.                                                                                                                              |
| `bfd9000_web/docs/collections_data/`                                        | Remove collection-source inputs from the normal code/test package after providing private source-access instructions and synthetic fixtures. Public distribution/history policy requires a separate explicit decision; do not infer data rights from a software license. |
| Root `bfd9000_dicom/`                                                       | Remove obsolete standalone Pipfile environment after recording its history and PR21 source location; current tree contains no implementation there.                                                                                                                      |
| `bbc2dcm/` and PR21                                                         | Salvage useful mappings, extraction rules and regression cases into the chosen maintained encoder/intake design. Retire the unused tool only after this comparison and a discoverable history note. Do not merge PR21 wholesale as a recovery mechanism.                 |
| `bbc_merge/`                                                                | Replace the README-only placeholder with a history entry describing completed consolidation and pinned source-history references. No current script was found to relocate.                                                                                               |
| `bbc_clean/treerez/` and `documentation/treerez_logbook.ipynb`              | Transfer the historical training-preparation recipe and rationale to RGWizard as archival material, not a new supported RGWizard feature. Remove the BFD9000 copies only after verified destination readback.                                                            |
| `documentation/autosplit_logbook.ipynb` and its result illustrations        | Transfer to BFD9020 as splitting research, preserving unsuccessful approaches and limitations. Do not present candidate-line overlays or split/no-split classification as a working splitter.                                                                            |
| `documentation/models/`                                                     | Classify each artifact, then move relevant AutoSplit checkpoints to BFD9020's artifact convention. Discard only models established to belong to the owner-approved archival-training category; ambiguous files remain pending classification.                            |
| `documentation/images/` and TreeRez `scan.png`                              | Allocate with their owning experiment. Keep paths/notebook links coherent and review redistribution suitability before cross-repository publication; do not treat all images as mockup assets.                                                                           |
| Architecture, milestone and mockup files                                    | Keep product-facing; update relative asset links when moving the application's static files. Preserve the mockup's illustrative status.                                                                                                                                  |
| `PLANNING_TRIAGE.md`, `TODO.md`, `docker.md`, `DEPLOY.md`, root/web READMEs | Consolidate current guidance into the owning documents; index historically useful decisions. Reconcile actionable work with live issues before deleting dated plans.                                                                                                     |
| `dev_tools/`, `nix/`, flake/lock, Makefile, CI, `.envrc`, editor rules      | Retain their roles and update path consumers together. Keep production orchestration in its actual owning deployment repository; do not combine this cleanup with a hosting migration.                                                                                   |
| Root license, changelog, ignore files and agent instructions                | Retain and reconcile with the new layout. Correct stale links/rules based on the maintained contracts, not merely to match an arbitrary rename.                                                                                                                          |

## Cross-repository boundaries and artifact checks

### BFD9020: splitting research and future inference

The duplication audit found no complete AutoSplit replacement in BFD9010, BFD9020 or
RGWizard. Existing classifiers address type/orientation, not splitting. Transfer the
research with its status intact; preserve exact source commit and hashes.

The future response contract needs to preserve input identity, separated-output
association or crop/transform information, confidence/review needs and provenance.
BFD9000 remains responsible for DICOM instance relationships and archive persistence. No
automatic splitting or perfect segmentation is promised for M1.

BFD9020 currently stores ONNX payloads as ordinary Git blobs under `src/models/` with
JSON sidecars, rather than LFS pointers. Follow the owning repository's verified
artifact convention, but distinguish historical training checkpoints from runtime models
loaded by its inference service. Migration into the runtime model directory must not
activate an incompatible old checkpoint.

The `_03` ResNet34 filename has a direct export-path connection in AutoSplit; `_02` and
`Resnet18_fp16` are not sufficiently attributed by their names. Container-directory
inspection shows `_02` and `_03` include tensor payload entries; the small ResNet18
container has no separate `data/` entries. These metadata observations do not establish
model validity, completeness, equivalence or safe deserialization. Do not delete the
small file as corrupt or assume a shared architecture from a filename.

### RGWizard: historical training preparation

TreeRez generates reduced training images; its crop geometry only partially overlaps
RGWizard. The owner selects RGWizard as the archival home even though complete
functional duplication was not established. Keep that rationale explicit. Existing
RGWizard inference-model storage uses an LFS pointer; it does not determine the storage
policy for BFD9020 or justify moving these old checkpoints into active inference.

### DICOM: independent encoder, application-owned workflow

`dcm4ceph` supplies useful cephalogram pairing, view and fiducial concepts. Its
inspected code is Java, JPEG-focused, and has acknowledged profile/conformance
limitations plus source-observed spacing, magnification and fiducial-UID problems. It is
not a ready lossless 8/16-bit film replacement merely because it targets cephalograms.

`dicom4ortho`'s inspected radiograph module is not implemented. Legacy `bbc2dcm` and
PR21 also contain useful work and limitations. PR123's independent film encoder is a
candidate foundation for the current inputs, not a completed live ingestion pipeline.

Retain a Django-independent encoder module initially. Use reviewed concepts and tests
from the older tools; upstream genuinely general improvements to an appropriate library
when justified. Do not embed a Java subprocess, fork multiple encoders, or assign
conversion to BFD9030 by default to satisfy an old cleanup issue. Final upstream
ownership remains a technical choice requiring conformance and representative-input
validation, not another folder-name decision.

## Transition plan and verification gates

1. **Agree the target and reconcile issue101.** Remove its conflicting BFD9030
   conversion assumption and blanket BFD9020 training-archive assignment. Treat any
   all-ref history purge as separate maintenance, not a prerequisite for useful cleanup.
1. **Coordinate active work.** At the audit checkpoint PR123 adds film/intake
   foundations and PR124 adds repeat-import identity; neither is merged here. Decide
   whether to finish those bounded changes before path moves or rebase them onto a
   dedicated restructuring branch. Avoid competing model/migration changes by accident.
1. **Record and transfer historical work.** Capture artifact/source hashes and purpose;
   verify destination commits/files before deleting sources. Reconcile PR21 and legacy
   converters into a salvage checklist. No silent loss of tests, negative findings or
   model provenance. A history index must make retired work discoverable to agents.
1. **Consolidate documentation.** Establish the specification hierarchy, fix contracts
   that still assume mandatory PACS or omit review/import cases, and keep illustrative
   mockups separate from acceptance criteria. Fix links and distinguish current from
   proposed behavior.
1. **Move the application workspace and packages.** Update imports, template paths,
   URL/settings references, management commands, editor configuration, flake/uv paths,
   packaging, CI, local compose and documentation together. Test SQLite and PostgreSQL
   on isolated synthetic instances; verify fresh initialization, auth/permissions,
   storage and supported acquisition/import paths.
1. **Make an explicit schema transition.** Reconfirm disposable-instance status and
   obtain reset approval. Choose a coherent fresh migration baseline only after
   resolving PR123/124 and preserving their fields/invariants. Disposable databases do
   not make migration dependencies or permissions irrelevant. Do not rewrite migration
   files used by other installations without checking compatibility requirements.
1. **Remove retired top-level material.** Require verified history/destination records,
   retained useful tests, no active references and passing relevant gates. Verify
   synthetic fixtures replace any operational dependence on collection-source files.

The proposal is complete only when every old area has a destination or explicit
retirement record. An implementation is complete only after real tests/builds and
source/destination checks pass; this source audit does not stand in for those checks.
Database resets, cross-repository writes, closing PRs/issues, public-data removal from
Git history and production deployment remain separately scoped actions.

## Evidence and limits

The source assessment pinned BFD9000 `15503c5`, BFD9010 `4b851a2`, BFD9020 `ba4f71c`,
RGWizard `73c6890`, and dcm4ceph `d33a620`. It included complete tracked inventories,
AST comparison, source/history review and artifact hashes, not training, inference,
clinical-image inspection or deployed-runtime validation. Open PR heads were checked
again before drafting; their behavior remains separate from the current branch.

Key source references:

- [Legacy converter](https://github.com/bolton-brush/BFD9000/tree/15503c528bc8ae949602ba594301797b6c4a43bb/bbc2dcm)
  and [PR21](https://github.com/bolton-brush/BFD9000/pull/21).
- [PR123 film/intake](https://github.com/bolton-brush/BFD9000/pull/123) and
  [PR124 repeat imports](https://github.com/bolton-brush/BFD9000/pull/124).
- [BFD9020 model tree](https://github.com/bolton-brush/BFD9020/tree/ba4f71c583f365fbc90004e8fa95b1244777f196/src/models).
- [RGWizard source](https://github.com/bolton-brush/RGWizard/tree/73c68905db0a9cfa3fc40484e026b622b5a65482).
- [dcm4ceph](https://github.com/open-ortho/dcm4ceph/tree/d33a620867bd10635b8f5f7c2459ed784a529065).
- [Existing cleanup issue101](https://github.com/bolton-brush/BFD9000/issues/101), whose
  scope needs reconciliation rather than blind execution.
