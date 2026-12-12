# TOOL.2d.1 · Go tooling integration and qualification transition

**Proposed for independent review.** Python remains the only active native-oracle and producer-admission authority. This package runs portable experiments. It changes no production entry point, workflow, association, baseline, mandatory dependency or test selection.

## Review summary

- A prebuilt Go gate saved 22.80 ms on the retained Dev report here. A fresh build cost 4.82 s. **Do not justify provisioning by a predicted CI speedup.** Choose it only if the maintenance and ownership benefit warrants the job cost.
- The fastest measured host path reused one Python projection within one verified operation. Replacing each trial projection with a child raised a controlled record-and-compare cycle from 11.22 to 40.19 ms. Preserve independent rereads. Review producer delegation separately.
- A real failed Dev report passed both mandatory gates. That run supplied no successful Dev producer receipt. The [local control](test_probe.py) confirms Python admission rejects the retained report even though both missing lists are empty.
- A shell edit reaches **29 selected observations and 29 of 32 form digests** through whole-file review. The [proposal](transitions.json) names the possible successors. It cannot authorize them.
- **TOOL.2d.2 is ready for a design decision.** Implementation requires owner disposition, renewed applicability and an accepted provisioning cost. Activation requires separate baseline review and fresh authorized evidence. No hosted capacity is requested here.

## Review map

| Question | Evidence and recommendation |
| --- | --- |
| Who consumes each result? | [57 entry points and responsibilities](consumers.tsv) · [Call graph, producer admission and aggregate](ownership.md) |
| Who defines selections and installs the tool? | [Ownership alternatives, developer and CI provisioning](integration.md) |
| Where can the standalone boundary move? | [Gates, filters and input applicability](integration.md#standalone-boundary) · [Diagnostic compatibility](diagnostics.md) |
| What is repeat work worth? | [Caller measurements and alternatives](measurements.md) · [Report identities, samples and outcomes](callers.json) · [Build samples](builds.json) |
| What needs requalification? | [Scope and future allocations](qualification.md) · [Computed applicability](applicability.json) · [Machine-readable proposal](transitions.json) |
| Who must decide and how would we recover? | [TOOL-D13–D18, roadmap, rollback and retirement](decisions.md) |
| How can a reviewer repeat it? | [Validation, provenance and limitations](validation.md) |

## Baseline and parallel work

The clean worktree started from [integrated main 9c55afbb](https://github.com/RecastIR/forge/commit/9c55afbbfa141a3baaf2ffefcc9307586b54c081), tree `aee26cc1e365742864d92c7e6062aa06e591ba01`. The [strategy #101](https://github.com/RecastIR/forge/pull/101) and [accepted TOOL-D01–D12](../roadmap.md) require explicit source review, bounded shadowing, exact tooling and separate producer ownership. [TOOL.1 #103](https://github.com/RecastIR/forge/pull/103) establishes opt-in builds. [TOOL.2a #105](https://github.com/RecastIR/forge/pull/105) freezes Python. [TOOL.2b #108](https://github.com/RecastIR/forge/pull/108) establishes typed facts and [D01–D03](../junit-reader/xml-compatibility.md#maintainer-decisions). [TOOL.2c #110](https://github.com/RecastIR/forge/pull/110) adds [read-only lift Alternative B and integer-only completion](../junit-policy/contract.md), with [D04 accepted](../junit-policy/inventory-failures.md#maintainer-decision) at `949fe24eb07a82e5da01dc2e31c998524a550eb3`. Its [handoff](../junit-policy/cutover.md) and failure disposition match PR head `2694d417cb802bbc5b3743f0b85f101742cb9d68`. Those approvals apply to the candidate.

[A1.EXEC.1 #106](https://github.com/RecastIR/forge/pull/106) remained a separate draft at `835eae329f08230dd4b0be84eddd1c801a6db610`. Its associations select 29 **different** identities among 401 objects, with 96 source paths. Its Python policy prepends `workspace_observations` and `workspace_reference`. Treat its 56-name selection, producer receipts and failed attempts separately. An integration invalidates this proposal even if the selected count stays 29. Re-run selection provenance, registration reconciliation, closure and replay before proposing any new hash. Never regenerate old expectations or import another producer's success.

Facts and local measurements are revision-specific. Proposed designs, cost estimates and untested requirements are labeled separately. All six decisions remain open.
