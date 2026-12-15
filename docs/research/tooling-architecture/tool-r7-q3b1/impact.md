# Q3b.1 source and contract impact

This compares base `482f269d84f4a676a0ca1b2a531c671f6e13fdec` with the [measured revision](https://github.com/RecastIR/forge/commit/ee9d89036ab510ec8feef4126ee03a48e2023c45).

- **Evidence:** [full map hashes, path changes, old and new file hashes, forms and inherited failures](evidence/impact.json).
- **Method:** [provenance](provenance.md).
- **Superseded comparison:** [Q3b impact](../tool-r7-q3b/impact.md). Each prospective identity is paired with its superseded value under `superseded_prospective`.
- **Amendment:** the F6 test change edits `cteststage/retirement_test.go`. Relative to the replaced run at `d57e976`, the selection counts below are unchanged. The reviewed, application, guard, ordinary applicability and prospective common hashes change again, as do all 29 prospective identities. The BUILD, worker, runner, launcher and bootstrap hashes do not.

## Selections

| Selection | Before → after | Added | Removed | Edited in place | Same as Q3b |
| --- | ---: | ---: | ---: | ---: | --- |
| BUILD snapshot | 30 → 34 | 10 | 6 | 7 | Membership yes, bytes no |
| BUILD runner, each ARM64 OS | 14 → 15 | 3 | 2 | 3 | Membership yes, bytes no |
| Launcher stage | 14 → 14 | 0 | 0 | 2 | Yes |
| Bootstrap | 8 → 8 | 0 | 0 | 1 | Yes |
| Worker, each Darwin/Linux × arm64/amd64 | 54 → 58 | 4 | 0 | 2 | Membership yes, bytes no |
| Reviewed | 1,949 → 1,956 | 13 | 6 | 13 | No: adds `boundary_test.go`, edits the native workflow |
| Application | 1,828 → 1,835 | 13 | 6 | 13 | No: same two paths |
| Guard including directories | 2,095 → 2,104 | 15 | 6 | 13 | No: same two paths |
| Ordinary applicability | 1,046 → 1,053 | 13 | 6 | 13 | No: same two paths |
| Prospective common | 346 → 353 | 13 | 6 | 12 | No: adds `boundary_test.go` |

Fourteen of the 28 selection hashes change, counting the worker alias. Thirteen of them match the selections Q3b already changed. The launcher and bootstrap hashes equal Q3b's. The module and vendor inputs, pilot, historical lists, other research runners and unrelated native selectors stay fixed.

Only `.github/workflows/compilation-units-native.yml` changes under `.github`. The ordinary applicability, application, guard and reviewed selections already contained it, and it is edited in place in each. It is not part of the BUILD snapshot, a worker or runner selection, or the prospective common map.

## Workflows

- **Main CI.** Neither main CI path list (24 and 30 selectors) intersects the implementation or the workflow change.
- **Native workflow (F2).** The [native compilation-unit workflow](../../../../.github/workflows/compilation-units-native.yml) now matches shared-only changes under `tools/internal/reservedwait/**`. It tests and vets that package in steps with their own capture files and exit propagation.
- **Unchanged settings.** Triggers, the research branch restriction, manual dispatch, read-only permissions, runner, toolchain pin and timeout are unchanged.
- **Not run.** No workflow was dispatched or run. Hosted use still requires its own authorization.

## Contracts

- No changed path, including the workflow, intersects the declared inputs of any of the **459 direct observation contracts**. The active direct source hashes and reviewed rows match.
- All **29 active prospective identities** change through the common projection. The catalogue contains 36 links to 29 distinct form IDs, and seven forms have two links each. Every Q3b.1 prospective identity differs from its superseded Q3b value. No observation is newly accepted and no successor is activated.
- The superseded Q3b identities were never activated. They need no withdrawal beyond this record.

## Unchanged obligations

- Preserve [Disposition D and the qualification debt](../tool-r7-q3/integration.md#contract-and-dependency-impact).
- Nine coverage failures and four qualification-evidence failures remain on record. Those suites were outside this run.
- A1.2 still encounters a changed native-test action before its expected incomplete Release diagnostic.
- Keep BUILD1-NATIVE-1 through 7 and BUILD1-INTEGRATION-1 through 2 open.
- The failed Release stage and native application F2 remain open. That F2 is distinct from this review's F2.
- The strict Windows x64 → native macOS ARM64 AOT product contract is unchanged.
