# INT.1a — Comprehensive architectural consistency and integration audit

**Investigated baseline:** `9f292d082051d93e8e5ef4d34335fce8ecc363fc`

**Date:** December 9, 2026

**Scope:** Windows x64 → native macOS ARM64 AOT recompilation

**Disposition:** Independent analytical snapshot for maintainer review and INT.2 reconciliation. No production behavior, canonical architecture, decision register, qualification registry or workflow is changed.

## Executive assessment

**Forge's inspected current profile composes at its principal ownership, memory and termination boundaries. Its future shared-memory and compilation-unit contracts still need foundational reconciliation.** The audit establishes no current production semantic or memory-safety defect. That is a bounded source-based conclusion, not a complete correctness proof or a claim that the planned profiles are ready.

The strongest current invariants are concrete: AddressSpace owns mutable memory authority; admitted executable content must remain immutable; a managed RUNNING occurrence supports one synchronous guest chain with scoped borrows; generated calls share one terminal result; provider finishing uses owned state and live endpoints; and native publication owns staging/link inputs and protects the source. These constraints explain why the current paths can compose. A second thread, retained native operation, resumable exception or independent unit cannot simply remove one of the constraints and inherit the same proof. See the [authority model](authority-matrix.md) and [18 walkthroughs](scenario-walkthroughs.md).

The most consequential unresolved relationships are **shared source instruction identity versus native-definition ownership** and **all-alias concurrent memory access, including arbitrary byte storage and runtime copies**. Both were already visible in owning research; this audit independently traces their consequences across consumers and does not relabel them as newly demonstrated runtime defects. Other material issues concern admitted guest configuration, execution versus cleanup results, provider cardinality, semantic startup naming and evidence interfaces/cost. [Detailed findings](findings.md) retain confidence, applicability, exact source anchors, counterexamples, alternatives and proposed owners.

**Practical large multi-image or commercial-game feasibility remains unestablished.** Correct unit partitioning would not itself bound global recovery/analysis, provide a guest loader/provider composition, implement broad Windows APIs, qualify shared threads/retained IO or demonstrate long-running behavioral correctness. Those are separate obligations with identifiable owners. The architecture has useful boundaries for pursuing them, but neither synthetic experiments nor comparator projects close them. [Quality and feasibility assessment](architecture-challenges.md).

## Findings

| Severity | Count |
| --- | ---: |
| Critical | 0 |
| High | 2 |
| Medium | 6 |
| Low | 2 |
| **Total** | **10** |

| Finding | Severity | Substance and applicable scope |
| --- | --- | --- |
| [INT-A-F001](findings.md#int-a-f001) | High | REC's image/context source identity and BUILD's body-qualified proposal need one explicit mapping to uniquely owned native realizations. Future shared recovery, units and reuse. |
| [INT-A-F002](findings.md#int-a-f002) | Medium | A native-only resolved target exposes a default guest tuple while recovery constructs its own fixed decoder. Current API provenance gap; the fixed x64 choices agree. ARCH.4 already specifies the intended handoff. |
| [INT-A-F003](findings.md#int-a-f003) | High | The homogeneous scalar candidate does not establish membership, transitions or object lifetime for every alias/access to arbitrary guest bytes. Future concurrent guest execution; today's single-chain profile is excluded. |
| [INT-A-F004](findings.md#int-a-f004) | Medium | A result replacement cannot jointly preserve the primary guest outcome, cleanup result, remaining integrity and future admission. Current diagnostic limitation and a future retained-work/resumption prerequisite. |
| [INT-A-F005](findings.md#int-a-f005) | Medium | One-provider-per-occurrence prose conflicts with the detailed permission to mix providers across disjoint semantic/state domains. Proposed provider composition. |
| [INT-A-F006](findings.md#int-a-f006) | Medium | Source basename becomes guest-visible executable identity, command line and startup data, but future artifact dependencies do not explicitly name that semantic selection. Future reuse ambiguity; medium confidence because broad initialization dependencies may be intended to cover it. |
| [INT-A-F007](findings.md#int-a-f007) | Medium | NET's validator reports missing history as a generic error and lacks the current-applicability interface used by shared history/IO/FS. Aggregation/classification mismatch, without a demonstrated false pass. |
| [INT-A-F008](findings.md#int-a-f008) | Medium | Broad whole-file observation dependencies couple unrelated tracks to reviewed contract transitions. Current maintenance/scalability concern; retain provenance protection while evaluating narrower owned scopes. |
| [INT-A-F009](findings.md#int-a-f009) | Low | RTP's provider-loop checklist says to stop while the result is pending; existing code correctly stops on a terminal kind. Documentation correction. |
| [INT-A-F010](findings.md#int-a-f010) | Low | RTP calls a snapshot digest a current representation, but the PE input owner has bytes and physical file identity, with no such content digest. Correct status independently of introducing any future digest consumer. |

The Markdown findings and [JSON register](findings.json) contain the same ten IDs. The register is an audit artifact, not a new production schema or architectural decision authority. Zero Critical findings means none was established by this investigation; it does not certify all future feasibility.

## Important reconciliations that are not findings

- **Executable stability is enforced in current source.** G10 includes shared runtime admission and compiler recovery restrictions. The PATCH table in question is explicitly historical; its following G10 update agrees with MEM. Fresh full applicable G10 qualification remains open. [S15](scenario-walkthroughs.md#s15--rejection-of-unsupported-executable-memory-mutation).
- **Guest execution may end before native provider finishing.** Owned finishing state and endpoints can remain live without renewing guest operand access. IO's proposed terminal sequence explicitly avoids a drain that waits on its own finishing dependency. [S02/S09](scenario-walkthroughs.md), [cycle analysis](dependency-analysis.md#terminal-drain-versus-provider-finishing-already-separated-in-the-proposal).
- **The proposed resource model already distinguishes the lifetimes that matter.** Storage retention, semantic references, operation grants, pending duplication, guest publication and native completion have different roles. Collapsing them into one reference count would lose guarantees. [S08–S10](scenario-walkthroughs.md).
- **Conservative reuse is deliberate.** BUILD requires exact semantic-snapshot agreement initially. There is no current production unit cache whose stale reuse has been demonstrated. Multi-image plan-role to live-occurrence mapping is a known deferred consumer, not a new single-image defect. [S12/S14/S18](scenario-walkthroughs.md).
- **ABI records and evidence are observations, not alternate owners.** Target-C layout, generated LLVM bindings, archive-member compatibility and retained producer records answer different questions. Simplification must preserve those checks. [Authority distinctions](authority-matrix.md), [challenges](architecture-challenges.md).

## Where complexity should be constrained

Keep the necessary identity and lifetime distinctions, but do not instantiate every concept as a registry, factory, persistent graph or generic service before it has a consumer. The review favors owned values and explicit handoffs, serial correct units before worker scheduling, a conservative exact-snapshot reuse rule before a general cache, scoped synchronous resource services before a generic async engine, and consumer-specific state publication before a universal dispatcher/context rewrite.

Shared source instructions can have separate context-qualified native realizations; forcing immediate native deduplication adds control/state complexity without an established need. Likewise, partitioning LLVM modules should remain separate from measuring global-analysis cost. F008 identifies a concrete existing maintenance pressure: 26 claims and 139 obligations coexist with 207 retained contracts, 18 active contracts and 2,493,249 bytes in two registries. Those counts motivate a reviewed scope-cost investigation; they do not measure runtime overhead or justify dropping history. Alternatives, migration effects and lost guarantees are detailed in [architecture challenges](architecture-challenges.md).

## Recommended INT.2 reconciliation priorities

These are decision inputs, not an authoritative implementation order:

1. **Resolve identity before persisting incompatible representations.** Reconcile F001's source/graph/proof/native-realization mapping; connect image admission to actual consumers under F002; explicitly bind semantic naming and provider selection under F005/F006.
2. **Keep shared execution behind its actual invariant gates.** Select and specify the all-alias population/storage contract in F003, and the primary-result/cleanup/integrity envelope in F004 before adding consumers that require them. Current single-chain work need not wait for unrelated future profiles.
3. **Unify evidence meaning while controlling cost.** Resolve F007's missing-history/applicability interface; evaluate F008's dependency scopes with adversarial observer/build changes while retaining historical producer contracts. Missing native qualification is not a terminology issue and remains with its existing owner.
4. **Correct the local contract/status inconsistencies independently.** F009/F010 do not require a new framework or macOS campaign. Treat known pending implementations and empirical gaps as such rather than manufacturing additional findings.
5. **Separate application feasibility from component progress.** Use explicit scenario closure and independently attributed input/graph/analysis/summary/support/backend/link costs. The dependency graph distinguishes correctness, implementation, qualification, conditional, ordering and future edges so unrelated tracks do not become universal blockers.

## Coverage and validation

The investigation covers **all 15 named tracks**, additional loader/TLS/exception/stack/service/publication/provisioning subsystems, **36 authority-bearing concepts**, **32 cross-track interactions**, **18 end-to-end scenarios**, and **35 classified dependency edges** with cycle analysis. Three within-INT.1a review slices and a separate findings review contributed; **no INT.1b emerging conclusions were consulted**. PR #79 was inspected only as provisional research at `ff5277f1cc469f559b7f219d5ae7ead22390a442`, outside the shared baseline. [Provenance](baseline.md).

The instruction-qualification structural check passed. FS's inexpensive historical check validated 24 records (20 recorded passes, 4 recorded failures) but reported **all 24 changed** at this baseline. Resource and IO history checks were **incomplete, exit 2**, because specific archived producer revisions were unavailable; current sources were not substituted. Report JSON, source references, links, counts, scenario coverage and publication scope receive bounded checks. Exact commands/results and omissions are in [coverage](coverage.md).

**No native build, guest run, new qualification campaign, dedicated workflow dispatch or hosted rerun was performed.** The documentation commit uses `[skip ci]` to avoid ordinary PR runner allocation; no workflow definition or required check is changed, and skipped checks are not reported as passing. The PR remains draft and unmerged. This audit creates no new native qualification.

## Document navigation

| Document | Purpose |
| --- | --- |
| [baseline.md](baseline.md) | Source inventory, authority/status, exact provenance, independence and #79 boundary. |
| [authority-matrix.md](authority-matrix.md) | Owners and all ten creation/access/lifetime/failure/retirement dimensions. |
| [interaction-matrix.md](interaction-matrix.md) | Cross-track inputs/outputs, assumptions, handoffs, invalidation and qualification. |
| [scenario-walkthroughs.md](scenario-walkthroughs.md) | All 18 concrete end-to-end scenarios and earliest stop points. |
| [dependency-analysis.md](dependency-analysis.md) | Edge kinds, graphs, cycles, broad prerequisites and independent work. |
| [architecture-challenges.md](architecture-challenges.md) | Complexity, credible alternatives, migration and practical feasibility. |
| [findings.md](findings.md) | Detailed findings with source anchors and proposed dispositions. |
| [findings.json](findings.json) | Machine-readable version of the findings register. |
| [coverage.md](coverage.md) | Investigation/check coverage, actual outcomes, resource use and explicit limitations. |
