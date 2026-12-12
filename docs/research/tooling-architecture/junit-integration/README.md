# TOOL.2d.1 · Go tooling integration and qualification transition

**[TOOL-D13 through TOOL-D18 accepted with a sequencing amendment](decisions.md)** at [`0b5643d1d2a078a91acd0b8614d20b6bd30e8a12`](https://github.com/RecastIR/forge/commit/0b5643d1d2a078a91acd0b8614d20b6bd30e8a12). Integrated main retains its qualified Python authority. The combined draft changes candidate shell gates and job-local provisioning. Python still owns producer admission and Release filtering. No association, protected baseline or test selection changes.

The combined candidate adds [shared selections](selection.md), [provisioning](provisioning.md), [consumption reassessment](boundary.md) and [standalone gates, validation and 2f handoff](gates.md). See the [2b.1 measurements, controls and F1 closure](boundary-validation.md).

**Integration hold.** [A1.EXEC.1 changed the authority boundary](gates.md#integrated-main-changed-during-review) after the initial refresh. Review the pinned implementation separately. Reconcile process admission and current qualification identities before 2f.

## Review summary

- A prebuilt Go gate saved 22.80 ms on the retained Dev report here. A fresh build cost 4.82 s. **Do not justify provisioning by a predicted CI speedup.** The accepted rationale is maintainability and ownership. Actual Darwin provisioning and installed cost remain unverified.
- The fastest measured host path reused one Python projection within one verified operation. Replacing each trial projection with a child raised a controlled record-and-compare cycle from 11.22 to 40.19 ms. Preserve independent rereads. Review producer delegation separately.
- A real failed Dev report passed both mandatory gates. That run supplied no successful Dev producer receipt. The [local control](test_probe.py) confirms Python admission rejects the retained report even though both missing lists are empty.
- A shell edit reaches **29 selected observations and 29 of 32 form digests** through whole-file review. The [proposal](transitions.json) names the possible successors. It cannot authorize them.
- **[TOOL.2d.2](decisions.md#implementation-roadmap)** has four independent reviews. Establish shared selection data before Go authority, review build-once provisioning, then review standalone gates and filters separately. Prefer one combined campaign and activation when evidence permits. No native allocation, successor activation, active cutover or retirement is authorized.

## Review map

| Question | Evidence and recommendation |
| --- | --- |
| Who consumes each result? | [Current candidate callers](gates.md#active-caller-inventory) · [57 historical entry points](consumers.tsv) · [Call graph, producer admission and aggregate](ownership.md) |
| Who defines selections and installs the tool? | [Ownership alternatives, developer and CI provisioning](integration.md) |
| Where can the standalone boundary move? | [Gates, filters and input applicability](integration.md#standalone-boundary) · [Diagnostic compatibility](diagnostics.md) |
| What is repeat work worth? | [Caller measurements and alternatives](measurements.md) · [Report identities, samples and outcomes](callers.json) · [Build samples](builds.json) |
| What needs requalification? | [Scope and future allocations](qualification.md) · [Computed applicability](applicability.json) · [Machine-readable proposal](transitions.json) |
| Who must decide and how would we recover? | [TOOL-D13–D18, roadmap, rollback and retirement](decisions.md) |
| How can a reviewer repeat it? | [Validation, provenance and limitations](validation.md) |

## Baseline and parallel work

The clean worktree started from [integrated main 9c55afbb](https://github.com/RecastIR/forge/commit/9c55afbbfa141a3baaf2ffefcc9307586b54c081), tree `aee26cc1e365742864d92c7e6062aa06e591ba01`. The [strategy #101](https://github.com/RecastIR/forge/pull/101) and [accepted TOOL-D01–D12](../roadmap.md) require explicit source review, bounded shadowing, exact tooling and separate producer ownership. [TOOL.1 #103](https://github.com/RecastIR/forge/pull/103) establishes opt-in builds. [TOOL.2a #105](https://github.com/RecastIR/forge/pull/105) freezes Python. [TOOL.2b #108](https://github.com/RecastIR/forge/pull/108) establishes typed facts and [D01–D03](../junit-reader/xml-compatibility.md#maintainer-decisions). [TOOL.2c #110](https://github.com/RecastIR/forge/pull/110) adds [read-only lift Alternative B and integer-only completion](../junit-policy/contract.md), with [D04 accepted](../junit-policy/inventory-failures.md#maintainer-decision) at `949fe24eb07a82e5da01dc2e31c998524a550eb3`. Its [handoff](../junit-policy/cutover.md) and failure disposition match PR head `2694d417cb802bbc5b3743f0b85f101742cb9d68`. Those approvals apply to the candidate.

[A1.EXEC.1 #106](https://github.com/RecastIR/forge/pull/106) remained a separate draft at `835eae329f08230dd4b0be84eddd1c801a6db610`. Its associations select 29 **different** identities among 401 objects, with 96 source paths. Its Python policy prepends `workspace_observations` and `workspace_reference`. Treat its 56-name selection, producer receipts and failed attempts separately. An integration invalidates this proposal even if the selected count stays 29. Re-run selection provenance, registration reconciliation, closure and replay before proposing any new hash. Never regenerate old expectations or import another producer's success.

At the decision update, main still matched `9c55afbb`. The separate draft had advanced to [`29a43b9d`](https://github.com/RecastIR/forge/commit/29a43b9dc725f53790ee6f8264e833ec95d016d3) with 430 retained objects and 134 paths for 29 selected contracts. It also changes configured inventory, stream processing and producer checks. These changes remain outside the [combined proposal](transitions.json). Reassess the full reader and admission contracts if they integrate.

The [reviewed research](https://github.com/RecastIR/forge/tree/0b5643d1d2a078a91acd0b8614d20b6bd30e8a12/docs/research/tooling-architecture/junit-integration) preserves the original alternatives and measurements. The [accepted decisions](decisions.md) govern sequencing and scope, including temporary retention of in-process Python. Scoped reuse remains a separate investigation.
