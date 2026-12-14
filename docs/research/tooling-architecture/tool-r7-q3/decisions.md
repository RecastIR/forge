# Consolidated decision register

[Overview](README.md) · [Integration readiness](readiness.md) · [Estimates and crosswalk](migration.md)

**December 14, 2026.** The maintainer accepted the Q3 architectural
direction and Q3a corrections at [`d631527753f1c3b1f5802366b5d93568787e38d0`](https://github.com/RecastIR/forge/commit/d631527753f1c3b1f5802366b5d93568787e38d0).
That decision closes architectural research. The operational decision
below has its own evidence and scope. Neither grants permission to merge,
allocate, implement Q4a, activate successors or change production authority.

Pages in this directory were amended after that acceptance to bind the
operational clearance and to move the package table to the shared roadmap.
[Integration readiness](readiness.md#changes-after-architectural-acceptance)
lists every amendment and its source. The `d631527` acceptance does not
cover them. They need acceptance with the consolidated review.

## Q3a review findings

| Finding | Disposition | Accepted basis and residual limit |
| --- | --- | --- |
| F1 · Valid-prefix rollback | **CLOSED** | Accept the [independent commitment journal and interruption contract](history-integrity.md) within the cooperative restore model. Coordinated rollback of all trusted evidence remains undetectable. |
| F2 · Roadmap collision | **CLOSED** | Accept the work packages, dependencies and [identifier crosswalk](migration.md#historical-labels-only). The [roadmap](../roadmap.md) governs sequence and the [R7 matrix](../tool-r7/transition.md) governs responsibility. See the [joint preview](readiness.md) for both amendments. |
| F3 · Timing landmark | **CLOSED** | Accept [the corrected landmarks and attribution](launch-latency.md#observation-and-inference). Across 20 Sanitize deployments the median paired penalty was 401.912 ms. The cause remains unresolved. |

The [independent review and 2,496 model combinations](integration.md#q3a-correction)
are architectural evidence only. The reviewer identified two boundary
cases, visible commitment without directory-sync proof and loss of an
isolated prepare. C29 and C30 retain them. No filesystem durability,
platform lifecycle correctness, operational admission safety, performance
improvement or native qualification follows. Application findings keep
their own status. The application F1 correction and the F2 investigation
remain accepted. **Application finding F2 remains open.** It is unrelated
to the closed Q3a F2 above.

## Operational clearance

The [accepted #134 register at 116b412](https://github.com/RecastIR/forge/blob/116b412630bb2e2c623538c56f4952b28a230b15/docs/research/tooling-architecture/tool-r7-q3-0a-acceptance/README.md)
governs the inspected host. It records independent review of Phase B at
`470af32fd7b0b8f26d24bc11c8037c8493494d6a` and maintainer acceptance.

| Decision | Current disposition |
| --- | --- |
| Q3.0-H | **UNCONFIRMED.** The verified restart cannot reconstruct either original owner's missing waits, family retirement or releases. |
| Q3.0-R | **No additional recovery required.** Preserve the failed producers and their stopped records. |
| Q3.0-E | **ESTABLISHED** within the independently inspected scope, with CUST-01 retained. No continuous host-wide exclusivity claim. |
| Q3.0-A | **Operational clearance accepted.** Each heavy allocation requires separate authorization and fresh checks of owners, external work, reservations and physical separation. |

**CUST-01** covers only the missing original locations of six 36-byte
Q2-family retirement records. Their sealed copies matched original hashes.
All 1,337 protected copies, 1,331 permanent originals and both unresolved
markers verified. The review reconciled 22 matching permanent locations
and 40 absent temporary locations. The removal event remains unknown.
The custody check, final seal check and combined replay retain exit 1.
Marker-set equality remains false. Recovery C06 still refuses missing
originals. This exception changes no contract or synthetic expectation.
Local protected copies share the device failure domain.

Protect the full #132 allocation and earlier #129 Dev build, both markers,
all aliases and former owner scratch paths. Exclude them from execution,
input, output, scratch, cleanup and reuse. Future authorized work needs
fresh exclusive checkout, build, evidence, output and scratch bindings.
Refuse conflicts, substitutions, unknown claims or uncertain isolation.

## Remaining decisions

| Decision and responsible review | Default | Evidence needed to change state |
| --- | --- | --- |
| Consolidation · Maintainer | Keep both drafts unmerged. | Independent review of the exact [joint preview](readiness.md), including acceptance of the [listed post-acceptance amendments](readiness.md#changes-after-architectural-acceptance), then separate authorization for integration and verification against the landed foundation. |
| Q4a · TOOL and maintainer | The maintainer authorized the private synthetic implementation and offline validation only: one development slot, no heavy allocation and the installed Homebrew Go 1.27.4 distribution for private Q4a tests. The [draft in #136](../tool-r7-q4a/README.md) awaits review. No merge, sealed or platform qualification follows. | Accept the reviewed [implementation and evidence](../tool-r7-q4a/README.md) before any integration. Real enrollment, storage guarantees, host controls and extraordinary release require later owner review. |
| Q3b/Q3c · TOOL with BUILD review | Share the accepted reserved-wait mechanism with an external operation owner. TOOL owns the extracted mechanism. BUILD owns its policy adapter and reviews BUILD parity. | Approve the actual second consumer, snapshot changes, bounded terminal policy for each caller, pipe parity, private communication and driver-loss controls. No live experiments without a separate grant. |
| Q4b · Supported caller owners | Enroll only after Q4a and applicable Q3b/Q3c proof. | Review the entry inventory, physical claims, refusal of unsupported paths, lifecycle parity and platform guarantees before live use. |
| Q5a/Q5b · Test and qualification owners | Keep one reviewed semantic inventory and independent Python verification. | Approve missing occurrence definitions, dynamic applicability, raw artifact retention, transport ceilings, queue accounting, headroom rules and all negative twins. |
| Q6/Q7 · Performance and CI | Withhold any scheduling change. Start only with a separately priced comparison of equivalent fresh launches after safety proof. | Review paired design, independent launchers, confounders, per-block budgets, safety of the baseline, stopping conditions, companion and full-job thresholds. Require repeatability before performance claims. |
| Capacity policy · Maintainers | Keep workers, current engineering targets and hard limits. Defer demand that cannot fit. | Compare cost reduction, separately qualified host capacity and any policy revision against identical coverage, tails, safety and total cost. Preserve independent observations. |
| Q8 · Protected qualification review | Keep all failures and obligations in the [ledger](integration.md). | Recompute the exact producer delta, explain every inherited mismatch, review successors with historical associations intact and complete separately approved qualification. |
| TOOL.R8 · Production owners | Keep Python active. Retire by responsibility only. | Independent parity including failures, bounded resource behavior, verified consumers, rollback and explicit approval. Never transfer authority on aggregate agreement alone. |
| Application owners | Keep #129 and #133 frozen. Consider the earlier path only under the same requirements. | Independently qualified shared infrastructure, explicit thaw and allocations, exact parent acceptance and integration, then scoped successor evidence. |

## Unsupported inferences

An exclusive registry cannot detect every host process. A process group
does not cover arbitrary detachment. Host clearance cannot recover a
missing result. Signed or hashed records cannot show an omitted event
without an independent expected set. A changed host, observer or selected
tree cannot inherit another producer's qualification. The observed
first-use gap cannot identify a macOS service or justify a Go speedup.

Disposition D has three separate questions. **D-H** remains unresolved
for the historical A1.EXEC.1 retirement incident. **D-I** retains the
accepted bounded implementation assurance, including Q2a.1. **D-F**
continues to withhold qualification. The old diagnostic is spent. Neither
the new design nor the accepted Q3.0a clearance resolves those historical
unknowns.
