# Operations guidance

- [Release checklist](release-checklist.md) is the existing release procedure, moved
  from the repository root. Read its branch/tag/publish sequencing before use.
- [Container troubleshooting](container-troubleshooting.md) covers the existing media
  volume ownership procedure; it changes a named volume and is not an automatic setup
  step for this documentation reorganization.
- [Django application README](../../bfd9000_web/README.md) contains local run/compose
  instructions. Commands still use the current application paths.

Moving these notes does not deploy an instance, reset a database or validate the current
production configuration. Source restructuring and any reset require the separate
cleanup work and explicit execution scope.
