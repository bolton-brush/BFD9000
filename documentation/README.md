# Documentation and specification map

## Read by purpose

| Purpose                                                          | Home                                                                    |
| ---------------------------------------------------------------- | ----------------------------------------------------------------------- |
| Collection-wide goals, components and delivery scope             | [Architecture and milestones](architecture/README.md)                   |
| Detailed use cases, model, API, permission and storage contracts | [Specifications](specifications/README.md)                              |
| Application-specific development/run commands                    | [Django application README](../bfd9000_web/README.md)                   |
| Supporting test/development notes                                | [Development](development/README.md)                                    |
| Release and container operation guidance                         | [Operations](operations/README.md)                                      |
| Historical plans and experiments                                 | [History](history/README.md)                                            |
| Illustrative operator workflows                                  | [Dental-model scanning mockup](mockups/dental-model-scanning/README.md) |

Component documents cover their areas across milestones, including open questions.
Milestones select expected implementation: M1 is mostly acquisition-oriented and M2
mostly consumption-oriented. Neither implies delivery of every component idea. Detailed
specifications describe contracts, not proof that all endpoints are implemented; check
their status and the source. Conflicts and pending reconciliation are identified in the
specification index rather than silently resolved by moving files.

Mockups communicate ideas, not authoritative acceptance requirements. The scanning
example may contain design issues, including in its progress presentation.

## Current structure versus follow-up cleanup

Product specifications and supporting Markdown guidance live here. Application code,
Django app labels, database migrations, model binaries, legacy utilities and collection
source files have not been reorganized.
[Issue #101](https://github.com/bolton-brush/BFD9000/issues/101) tracks that separate
cleanup and excludes the documentation moves completed here.

## Historical research

The existing [AutoSplit logbook](autosplit_logbook.ipynb) and
[TreeRez logbook](treerez_logbook.ipynb), their figures and checkpoint files remain in
place pending verified transfer. AutoSplit is experimental split/no-split classification
and candidate-cut research, not a finished production splitter. Its future owner is
BFD9020. Historical training-preparation work belongs in RGWizard.

Source and model transfers are not documentation-layout changes: they need provenance,
artifact classification and destination verification under the cleanup work. The
[historical AutoSplit overview](history/autosplit-overview.md) is retained as context,
not current installation or performance guidance.
