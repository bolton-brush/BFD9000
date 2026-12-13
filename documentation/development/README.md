# Development guidance

The maintained application's setup, commands and frontend workflow remain in the
[Django README](../../bfd9000_web/README.md). Repository-wide checks remain in the
[root README](../../README.md#code-cleanliness).

- [Test media cleanup](test-cleanup.md) describes the existing test-support approach.
  This is retained implementation guidance, not a new verification of every test.
- Product-level contracts belong in [specifications](../specifications/README.md), not
  beside source-data fixtures or Django source.

Current code paths still use `bfd9000_web`, `BFD9000` and `archive`. Issue #101 owns any
later source/package/app-label changes; do not apply its future paths to current
commands before that work is implemented.
