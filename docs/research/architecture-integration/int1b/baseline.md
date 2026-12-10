# Investigation baseline and methodology

## Fixed source and authority

This is a dated, independent audit of **`9f292d082051d93e8e5ef4d34335fce8ecc363fc`** in RecastIR/forge, conducted on 9 December 2026. The dedicated branch starts at that commit; it does not incorporate later production work. The baseline commit is the MEM.G10 merge, following the CPU.3f, REC.1a, MEM.2b.1, CONC.2a, CPU.3e, EXEC.2b.2 and HOST.1 integrations. A merged investigation is evidence of recorded work, not proof of adoption, implementation or native qualification.

The production target throughout is **Windows x64 guest code translated ahead of time to native macOS ARM64**. Other guest widths, architectures and native hosts are inspected only for composition and extension contracts. Native Linux execution, Wine observations, Windows reference execution and cross-generated Mach-O objects keep their distinct roles.

All repository links in this directory refer to the pinned source unless an explicit historical or external revision accompanies them. Code line anchors and document headings identify the inspected location. These reports are a snapshot for maintainer review and INT.2 reconciliation. They do not replace the canonical contracts, production admission logic or qualification registries.

The investigation followed [AGENTS.md](../../../../AGENTS.md) and the boundaries in [docs/design-guide.md](../../../design-guide.md). INT.1a conclusions were not consulted. Internal review partitions covered binary/recovery/CPU and memory/execution/runtime independently; BUILD/HOST/PATCH, cross-track feasibility and consolidation were reviewed separately. No additional project tasks or issues were opened.

## Reproducible inventory

`git ls-tree -r -l` at the pinned commit contains **2,953 files, 206 Markdown documents and 127,266,468 bytes**. This is source and retained-evidence volume, not a capability score. The directory counts below are disjoint prefixes; other root files account for the remaining files and bytes.

| Prefix | Files | Bytes | Investigated responsibility |
|---|---:|---:|---|
| `compiler/` | 74 | 824,707 | Container facts, recovery, admitted semantics, LLVM emission, target validation and publication |
| `runtime/` | 70 | 499,868 | Guest memory, execution, services, native backing and startup |
| `cli/` | 19 | 74,367 | User entry selection, orchestration, diagnostics and publication inputs |
| `tests/` | 552 | 8,208,394 | Unit, integration, differential, registry and observation machinery |
| `tools/` | 60 | 521,085 | Quality, process supervision, build and measurement tooling |
| `docs/` | 2,133 | 116,831,531 | Canonical contracts, models, reports, raw captures, bundles and ledgers |
| `.github/` | 16 | 154,943 | Required gates, native/reference producers and runner policy |

Reproduce the inventory with `git ls-tree -r -l 9f292d082051d93e8e5ef4d34335fce8ecc363fc`; count Markdown paths separately from the total file count. Archive member counts are not included as tracked-file counts.

## Source inventory by responsibility

| Responsibility | Canonical sources and decisions | Production and qualification entry points | Retained investigations sampled |
|---|---|---|---|
| Pipeline, recovery and guest program identity | [docs/program-architecture.md](../../../program-architecture.md), [docs/lifting.md](../../../lifting.md), [docs/inspection.md](../../../inspection.md) | `compiler/src/pe`, `compiler/src/analysis`, `compiler/src/lift`; recovery unit/integration suites | [docs/research/block-oriented-code-recovery.md](../../block-oriented-code-recovery.md), [docs/research/block-recovery/rec1a.md](../../block-recovery/rec1a.md) |
| Guest architecture and composition | [docs/guest-architecture.md](../../../guest-architecture.md) | Platform/profile selection and runtime descriptor validation | [docs/research/guest-architecture-extensibility.md](../../guest-architecture-extensibility.md), [docs/research/guest-composition-decisions.md](../../guest-composition-decisions.md), [docs/research/guest-composition-current-walkthroughs.md](../../guest-composition-current-walkthroughs.md) |
| CPU semantics and certification | [docs/instruction-qualification.md](../../../instruction-qualification.md), [docs/instruction-qualification-implementation.md](../../../instruction-qualification-implementation.md) | `compiler/src/lift`; [tests/differential/qualification.py](../../../../tests/differential/qualification.py), [tests/differential/qualification-associations.json](../../../../tests/differential/qualification-associations.json), [tests/differential/qualification-baseline.json](../../../../tests/differential/qualification-baseline.json) | CPU.0–CPU.3f.1, including [docs/research/guest-instruction-qualification/README.md](../../guest-instruction-qualification/README.md), [docs/research/cpu3f-scalability/correction/README.md](../../cpu3f-scalability/correction/README.md) |
| Memory and executable stability | [docs/guest-memory-architecture.md](../../../guest-memory-architecture.md), [docs/runtime-architecture.md](../../../runtime-architecture.md) | `runtime/src/core`, `runtime/src/platform/darwin`, checked-memory lowering and executable admission | [docs/research/backing-storage-native-qualification.json](../../backing-storage-native-qualification.json), [docs/research/mem-g10-executable-coherence.md](../../mem-g10-executable-coherence.md), [docs/research/region-cache-measurements.md](../../region-cache-measurements.md) |
| Activation, faults and concurrency | Runtime and program contracts | Execution context, process outcome, invocation and retirement tests | [docs/research/guest-execution-state-research.md](../../guest-execution-state-research.md), [docs/research/managed-fault-retirement-qualification.md](../../managed-fault-retirement-qualification.md), [docs/research/concurrent-guest-execution-research.md](../../concurrent-guest-execution-research.md), [docs/research/shared-scalar-memory/README.md](../../shared-scalar-memory/README.md) |
| Runtime provider reuse | [docs/runtime-provider-architecture.md](../../../runtime-provider-architecture.md), [docs/crt-provider-feasibility.md](../../../crt-provider-feasibility.md), [docs/licensing.md](../../../licensing.md) | [runtime/include/forge/service_signature.h](../../../../runtime/include/forge/service_signature.h), compatibility implementations | Bootstrap, sourcing, leaf and stateful reports; [docs/research/multi-image-reference-qualification.md](../../multi-image-reference-qualification.md) |
| Resources, I/O, filesystem and networking | [docs/guest-io-architecture.md](../../../guest-io-architecture.md) and its recorded adoption boundaries | Current standard handles/streams and native service catalogue | [docs/research/guest-resource-architecture.md](../../guest-resource-architecture.md), [docs/research/guest-io-execution-architecture.md](../../guest-io-execution-architecture.md), [docs/research/guest-filesystem-architecture.md](../../guest-filesystem-architecture.md), [docs/research/guest-networking-architecture.md](../../guest-networking-architecture.md), IO.2a reconciliation |
| BUILD | [docs/program-architecture.md#compiler-interfaces-and-publication](../../../program-architecture.md#compiler-interfaces-and-publication), [docs/building.md](../../../building.md) | `compiler/src/output`, `cli/src/commands/lift_execution.cpp` | BUILD.0/0b/0c/0c.1, BUILD.1/1a/1a.1, [docs/research/compilation-unit-decisions.md](../../compilation-unit-decisions.md), [docs/research/compilation-resource-model.md](../../compilation-resource-model.md) |
| HOST | [docs/host-architecture.md](../../../host-architecture.md) | [compiler/targets/darwin-arm64.json](../../../../compiler/targets/darwin-arm64.json), native ABI/object/archive validation | [docs/research/host-platform-portability.md](../../host-platform-portability.md), [docs/research/host-portability/host1a-validation.md](../../host-portability/host1a-validation.md) |
| PATCH | [docs/binary-transformation.md](../../../binary-transformation.md) | No production PATCH transformation stage | [docs/research/binary-modification-contracts.md](../../binary-modification-contracts.md), [docs/research/binary-modification/patch1/validation-patch1a.md](../../binary-modification/patch1/validation-patch1a.md) |
| CI and observation reliability | [docs/testing.md](../../../testing.md), [tests/differential/README.md](../../../../tests/differential/README.md), [.github/workflows/ci.yml](../../../../.github/workflows/ci.yml) | Required `regression-gate`, independent producer receipts, process ownership | [docs/research/ci-performance-audit.md](../../ci-performance-audit.md), [docs/research/reference-process-reliability.md](../../reference-process-reliability.md), [docs/research/compilation-validation-reliability.md](../../compilation-validation-reliability.md) |
| Comparative investigations | Canonical sources retain authority | No alternate production backend imported by this audit | [docs/research/daisy-comparative-investigation.md](../../daisy-comparative-investigation.md), [docs/research/pcrecomp-comparative-investigation.md](../../pcrecomp-comparative-investigation.md), [docs/research/rosetta-lessons.md](../../rosetta-lessons.md), early lifting and semantic-coverage reports |

This inventory includes both supported and rejected profiles: immutable admitted code, checked bounded memory, managed primary-thread execution, bounded service/callback/CPU forms, and the explicitly unsupported dynamic-code, general module, broad Windows API and guest exception profiles. The [matrix](capability-matrix.md) records the profile on each row rather than assuming directory presence means support.

## Provisional CI.4c, outside the baseline

PR [#79](https://github.com/RecastIR/forge/pull/79) was inspected at exactly **`2412343fa01da3f052721af02fcefd1df05ff212`**. Its `docs/research/entry-lifecycle-semantics.md`, fixture/observer definitions, `entry-lifecycle/runs.json` and `findings.json` were read through that Git object. No commit from it was incorporated.

At that revision the run ledger contains **no runs**, **zero used runner minutes**, and the findings fixture map is empty. C02–C04 remain provisional Windows/Wine reference questions. They cannot establish a production mismatch. In particular, the baseline explicitly returns full RAX for a selected root-function result, while `ExitProcess` takes DWORD status and Darwin startup converts process outcomes separately. The relationship between a raw PE-entry return and complete Windows process termination still needs a profile-specific observation; see INT-B-F014. The independent audit does not promote the PR's width hypothesis to an established defect.

## Investigation method

1. Read canonical ownership, admission and adoption statements before interpreting research conclusions.
2. Follow significant claims into production call paths, registry definitions and workflow consumers. Record absence using bounded searches and known extension points, not an assertion that every byte of the repository was understood.
3. Inspect representative raw evidence in depth: source-bound CPU contracts and four campaign reports; all sixty retained Linux BUILD.1a cells; the failed native BUILD.1a paired report; IO historical ledgers; EXEC retirement replay applicability; CONC source and trace accounting.
4. Check whether the evidence environment, observer, producer, negative controls and historical source identities actually support the asserted conclusion. Use existing validators when inexpensive; retain a blocked or failed applicability result without relabelling it as a semantic failure.
5. Consult primary external specifications where repository evidence alone cannot establish an LLVM, Windows, Darwin or provider assumption. Record exact versions or dated mutable documentation in the [assumptions report](llvm-native-assumptions.md) and [application report](application-readiness.md).
6. Separate demonstrated deficiencies, conditional risks and unresolved questions. Prioritize by an explicit application consumer rather than by the number of missing features.

No native production-target program was run by this audit. The bounded CPU campaign preparation controls used test-only compiler-stage substitutions and real Linux scalar reference execution. These are local harness checks, not production qualification. Historical archive inspection and Python replay did not become new native producer evidence. Fresh Windows/macOS measurements remain outside the authorized scope.

## Current CI and known defects

The baseline push workflow [48412475259](https://github.com/RecastIR/forge/actions/runs/48412475259) was observed in progress during investigation. Its three macOS jobs had not all completed at the initial observation point. A follow-up at **17:27:41 EST on 9 December 2026** found all three macOS job summaries successful while the workflow was still running its Windows executable reference stage. Those current native artifacts were not downloaded or replayed by this audit; job summaries alone do not discharge every retained observation contract or replace the final required gate. Artifacts were not retroactively inserted into this snapshot.

Open issue [#93](https://github.com/RecastIR/forge/issues/93) describes the BUILD profiler retirement failure, but the baseline already includes subsequent retirement and FIFO corrections documented in [docs/research/compilation-validation-reliability.md](../../compilation-validation-reliability.md). Issue-open status is not evidence that the original implementation defect remains. Native verification of the corrected revision is a distinct outstanding obligation.

The [coverage report](coverage.md) records exact local commands, outcomes, resource costs, sampling limits and toolchain omissions. No percentage of architectural completion is assigned.
