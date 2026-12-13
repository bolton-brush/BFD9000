# Deploy Checklist

- [ ] Decide what the next release version will be
- [ ] Create new release branch with `git flow release start vX.Y.Z`. Make sure the `v`
  prefix is there.
- [ ] Bump `bfd9000_web/VERSION` to that version (without the v prefix)
- [ ] Run all tests
- [ ] `make build-test-docker`
- [ ] `make run-test-docker`: open http://localhost:9000/bfd9000 and test the GUI, check
  that the version number is correct, etc.
- [ ] Update the `CHANGES.md` file with all changes between now and last release.
- [ ] `git flow release finish`
- [ ] Once you are back in develop, patch-bump with `-dev` suffix.
- [ ] Push the branches: `git push origin main develop`. The Test and Publish workflow
  tests each branch and publishes its image (`staging` for `main`, `develop` for
  `develop`).
- [ ] Wait until the Test and Publish run for `main` has finished successfully, then
  push the release tag: `git push origin vX.Y.Z`. The tag run reuses that test result
  instead of running the test suite again, then publishes the version image. If the tag
  is pushed while the `main` run is still in progress, the suite runs twice.
