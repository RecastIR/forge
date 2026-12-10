# TOOL.0 · Repository tooling architecture

**Proposal for maintainer review, December 10, 2026.** Start with one optional, build-once consumer of the existing Go module. Keep A1's zlib PE inventory in the application slot. The most consequential migration cost is changing an observer's source identity and re-establishing its evidence. Changing the interpreter is a much smaller decision.

The investigation uses Forge main `67db398bc3939d45ea206eb7a12df852a5bb76f8`, tree `f77d63cf87a54e82169ea26ac6e167042c7b77b8`. The dedicated task worktree started clean. A neighboring checkout remained on `754a5ea`. GitHub records PR #99 merging at the investigation commit. Its successful CI run was attached to PR head `754a5ea`. Earlier failed attempts retain their own producer identities. [Integration closeout](../architecture-integration/int2/integration-readiness.md) · [CI.5 source record](../compilation-validation/ci5/README.md) · [Merged PR](https://github.com/RecastIR/forge/pull/99) · [Successful attempt 3](https://github.com/RecastIR/forge/actions/runs/48629001790/attempts/3)

| What maintainers need to decide | Recommendation |
| --- | --- |
| Where substantial new orchestration lives | Extend `github.com/RecastIR/forge/tools`. Keep focused executables, private command policy and the existing Make front door. Share mechanisms when two consumers have the same invariants. |
| Which component goes first | Build the existing `shared-scalar` executable once for developer offline replay. The exact retained corpus produced 500 accepted records and a blocked native disposition. Failure stderr exposes a concrete launcher compatibility difference. |
| Which authority carries the highest migration risk | Differential process retirement and evidence applicability. A source-level finding in the separate BUILD.1-V Go runner rules it out as a common process owner. Assign the finding to BUILD.1-V. |
| What can stay in Python | Conan recipes, the pinned Unicorn Python integration, independent semantic tests, historical producers, and small utilities with no demonstrated maintenance payoff. Evaluate orchestration embedded in tests individually. |
| What A1 needs | Use the existing builder and qualified boundaries to inventory the selected `adler32_z` PE. Assign tooling work only when a specific workload operation or required observation lacks an owner. |

## Reading the investigation

- [Inventory and caller map](ownership.md) explains the tooling census, ownership, duplicate mechanisms and the limits of static references. [Component records](components.json) give responsibility, entrypoints, consumers, dependencies, inputs/outputs, effects, platform, lifecycle, criticality, authoritative owner, disposition and evidence impact. Join the component ID to the [Git path inventory](paths.tsv) for language, exact members and blob identities.
- [Process ownership and equivalence](integrity.md) gives the platform contracts, observed migration hazards, evidence transitions, adverse controls and cutover procedure.
- [Proposed decisions, sequencing and TOOL.1](roadmap.md) records TOOL-D01–D12, build/provisioning choices, implementation costs and A1 coordination. Existing owner contracts govern until maintainers approve a specific proposal.
- [Validation and resources](validation.md) separates local measurements from historical producer evidence, records checks and limits, and explains the reproduced launcher difference.

TOOL.0 adds analytical documentation. The production interfaces, test inventories, Python and Go commands, runner allocations and observation registries are the baseline against which the proposal was checked. No native producer or replay authority is created by this package.
