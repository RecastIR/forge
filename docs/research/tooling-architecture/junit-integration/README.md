# TOOL.2d.2r · Integrated Python authority

Start with the [authority matrix and current corpus](reconciliation.md), [validation results](reconciliation-results.json), [qualification proposal](qualification.md) and [revised gate handoff](reconciliation.md#revised-2g-handoff). On integrated A1.EXEC.1, Python owns admission from preflight through aggregate verification. The shared selection has 57 mandatory native names. Python requires all 89 configured tests. The earlier Go cutover is suspended. The candidate is unqualified.

[TOOL-D13 through TOOL-D18](decisions.md) document the original sequencing. [Shared selections](selection.md), [opt-in provisioning](provisioning.md), [consumption reassessment](boundary.md) and [F1 closure](boundary-validation.md) precede reconciliation. Read the following measurements and consumer inventory as historical evidence for the earlier Python boundary.

## Review summary

- A prebuilt Go gate saved 22.80 ms on the retained Dev report here. A fresh build cost 4.82 s. **Do not justify provisioning by a predicted CI speedup.** The accepted rationale is maintainability and ownership. Actual Darwin provisioning and installed cost remain unverified.
- The fastest measured host path reused one Python projection within one verified operation. Replacing each trial projection with a child raised a controlled record-and-compare cycle from 11.22 to 40.19 ms. Preserve independent rereads. Review producer delegation separately.
- A real failed Dev report passed both mandatory gates. That run supplied no successful Dev producer receipt. The [local control](test_probe.py) confirms Python admission rejects the retained report even though both missing lists are empty.
- A shell edit reaches **29 selected observations and 29 of 32 form digests** through whole-file review. The [proposal](transitions.json) names the possible successors. It cannot authorize them.
- **[TOOL.2d.2](decisions.md#implementation-roadmap)** has four independent reviews. Establish shared selection data before Go authority, review build-once provisioning, then review standalone gates and filters separately. Prefer one combined campaign and activation when evidence permits. No native allocation, successor activation, active cutover or retirement is authorized.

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

[A1.EXEC.1 #106](https://github.com/RecastIR/forge/pull/106) is now integrated at [8ad875f](https://github.com/RecastIR/forge/commit/8ad875fa00ec1c9030191f0a828325993e09a683). Earlier draft counts and predecessors are superseded. The [current proposal](transitions.json) records the original proposal hashes and the new source closures separately.

The [reviewed research](https://github.com/RecastIR/forge/tree/0b5643d1d2a078a91acd0b8614d20b6bd30e8a12/docs/research/tooling-architecture/junit-integration) preserves the original alternatives and measurements. The [accepted decisions](decisions.md) govern sequencing and scope, including temporary retention of in-process Python. Scoped reuse remains a separate investigation.
