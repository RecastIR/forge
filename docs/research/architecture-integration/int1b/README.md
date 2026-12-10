# INT.1b — Architectural completeness, feasibility and qualification audit

**Baseline:** `9f292d082051d93e8e5ef4d34335fce8ecc363fc`

**Production target:** Windows x64 → native macOS ARM64 AOT

**Status:** independent analytical audit for draft-PR review and INT.2 reconciliation; leave unmerged

**Scope:** 132 capability records, 37 significant invariant inspections, 20 classified findings

## Executive assessment

Forge's existing architecture is a credible foundation for **selected immutable Windows x64 binaries with a closed, explicitly supported runtime profile**. It is not yet a demonstrated route to general Windows application or commercial-game compatibility. The largest near-term obstacles are complete application execution contracts—stack/VM behavior, recovery closure, runtime/module composition, concurrency, exceptions and operating-system services—alongside applicable native qualification. They cannot be reduced to an instruction-support percentage.

Several architectural choices remain valuable: guest identity separate from native storage; explicit ownership and retirement; checked memory; distinct guest and native ABI; unsupported-profile rejection; immutable compiled content; and evidence-derived qualification. The audit does not recommend weakening these boundaries. It recommends selecting a real bounded application sooner so that implementation and research are driven by an actual dependency set.

The findings register contains **0 Critical, 12 High, 7 Medium and 1 Low** findings. High severity includes major missing capabilities and explicitly conditional feasibility risks for the stated application class. It does not mean every item is a bug in the current admitted profile. No new demonstrated false-pass defect was found in the sampled corrected qualification machinery, and no claim of exhaustive absence of defects is made.

## The distance between intention and evidence

| Layer | What the pinned repository supports | Remaining distance |
|---|---|---|
| Long-term objective | AOT translation of Windows binaries into native macOS programs, with inspectable and reproducible stages | No named general application/game profile is established by the evidence inspected here |
| Architectural permission | Strong bounded ownership/admission contracts; proposed broader recovery, provider, I/O and compilation-unit mechanisms | Several contracts remain proposed, deferred or incomplete; graphics/event integration and guest exceptions need further consumer-specific design |
| Production implementation | Selected integer/flag/stack/image behaviors, managed execution, bounded legacy CRT/Win32 services, native Darwin output and checked publication | General FP/SIMD/x87, guest threads, SEH, guest DLL loading, ordinary file/socket/GUI services, VM commitment/guard growth and partial compilation are absent or incomplete |
| Actual supported profile | Immutable admitted code, bounded root/recovery forms, managed primary-thread execution, fixed 4 KiB guest stack and explicit resource limits | Ordinary compiler/runtime output can exceed these limits before an application reaches its main behavior |
| Independent demonstration | Selected reference/differential cases, model/native mechanism probes, source-bound historical captures and rejection controls | Evidence covers explicit forms and scenarios; metadata/source freshness does not provide missing executions |
| Production-target qualification | Meaningful historical native ARM64 observations for bounded mechanisms; current gates can qualify selected claims | Integrated current-source obligations remain open in the retained reports; Linux execution and cross-generated Mach-O objects cannot substitute |

The [matrix](capability-matrix.md) retains architecture, implementation, qualification and relevance as independent fields for every row, with sources, exclusions, prerequisites and next action.

## Most consequential findings

- **Memory and execution are immediate ordinary-C constraints.** The current stack is 4 KiB; reserved-page commit/decommit and growable/probed stacks are missing. A historical native BUILD capture compiled all 40 cases, but eight deep executions failed at the checked guest-stack boundary and eight other cases were compilation-only. See [F004](findings.md#int-b-f004) and [F010](findings.md#int-b-f010).
- **Recovery and provider composition are independent blockers.** Shared tails across inferred function owners, general indirect closure and cross-image calls remain restricted. A completed provider reference experiment does not implement the first two-image translated artifact. See [F002](findings.md#int-b-f002) and [F007](findings.md#int-b-f007).
- **Threads, exceptions and UI callbacks need composed contracts.** Aligned scalar CONC research does not establish all shared memory, thread lifecycle or reclamation; parsed unwind metadata is not SEH; synchronous CRT callbacks are not a window/audio event system. See [F005](findings.md#int-b-f005), [F006](findings.md#int-b-f006) and [F009](findings.md#int-b-f009).
- **Qualification is strong in structure but bounded in scope.** The baseline has 26 registered forms—6 instruction, 8 sequence and 12 observation forms—139 obligations, 207 retained contracts and 18 active contracts. These counts do not measure ISA coverage. Current structural validation passed; selected historical native applicability remains separate. See [F001](findings.md#int-b-f001) and [F017](findings.md#int-b-f017).
- **Conservative evidence scopes have a measurable maintenance cost.** Two qualification JSON files total 2,493,249 bytes; 207 retained contracts repeat 6,685 source-digest entries across 68 paths. Whole-generator/build-file changes can require unrelated observations to be renewed. Current rejection is correct; narrowing needs a reviewed dependency argument. See [F011](findings.md#int-b-f011).
- **The immutable-content premise limits eligible applications.** Keep runtime mutation/JIT/self-modifying profiles excluded. If a priority application's observed requirements contradict this premise, make a strategic decision before expanding admission. This is a conditional risk, not a current admission defect. See [F020](findings.md#int-b-f020).

The audit challenges two tempting but unsupported shortcuts: assuming that a reusable external library supplies a complete Windows provider, and assuming that LLVM/module splitting automatically solves recovery, runtime compatibility or memory budgets. The [feasibility report](scalability-feasibility.md) gives bounded alternatives and decision measurements. The [provider assessment](application-readiness.md#provider-reuse-options) checks current SDL, DXVK and MoltenVK sources and their platform/ownership/licensing constraints without crediting them as existing Forge support.

## Earliest realistic application opportunity

A reproducible **fixed-buffer checksum/compression or text-processing Windows x64 workload** is a useful near-term consumer. Freeze its binary, compiler/build options and independent Windows observations; inventory its actual recovery/instruction/import/stack/TLS closure. A selected reduced build must be named honestly. Single-threaded code can still require static PE TLS and loader callbacks.

After that consumer is admitted and qualified, add one demanded cluster—stack growth, a CRT family, a file operation, a frozen provider image or a callback. A full SQLite/curl build, a GUI framework or a game is not a free next step. The [ten-level application ladder](application-readiness.md) records concrete blockers, candidates, unknowns, observations and operational limits.

## Recommended INT.2 priorities

1. Reconcile independent audit findings and source applicability. Keep historical observations, current contracts and fresh native acceptance separate. Resolve the selected-root/PE-process status question without narrowing the public ABI from an unrun hypothesis.
2. Use existing native gates to close the bounded production profile already intended for acceptance. Preserve CPU-D9, immutable-content admission and current single-thread restrictions.
3. Select one small real consumer and let its dependency inventory order memory, recovery, CRT/provider and I/O work. This gives meaningful application feedback before every theoretical feature is implemented.
4. Measure global frontend cost, application runtime resources and contract-renewal churn. Defer speculative hosts, broad graphics stacks, persistent caches and optional transformations until a consumer or measurement justifies them.

These are proposed dispositions, not new active tasks. INT.1a emerging conclusions were not used. All audit changes are confined to this directory; canonical documents, registries, code and workflows are unchanged.

## Deliverables

| Document | Purpose |
|---|---|
| [baseline.md](baseline.md) | Exact source/revision inventory, independence, method and provisional PR79 scope |
| [capability-taxonomy.md](capability-taxonomy.md) | Complete 132-row lifecycle hierarchy and discovered obligations |
| [capability-matrix.md](capability-matrix.md) | Independent maturity dimensions and per-capability evidence/dependencies/actions |
| [qualification-audit.md](qualification-audit.md) | 37 invariant records and representative raw-evidence inspection |
| [qualification-scalability.md](qualification-scalability.md) | Source scope, metadata growth, independent campaigns and runner sustainability |
| [llvm-native-assumptions.md](llvm-native-assumptions.md) | 18 significant LLVM/native assumptions with pinned primary sources |
| [scalability-feasibility.md](scalability-feasibility.md) | Measured compilation frontier, runtime unknowns and alternatives |
| [application-readiness.md](application-readiness.md) | Ten application classes, actual candidate requirements and provider suitability |
| [missing-research.md](missing-research.md) | Deferred, unrecognized, optional and potentially decision-invalidating mechanisms |
| [findings.md](findings.md) | Stable findings, severity, evidence, owners and required validation |
| [findings.json](findings.json) | Machine-readable equivalent of the 20-finding register |
| [coverage.md](coverage.md) | Exact checks, resource use, omissions, limitations and publication scope |

## Validation and limits

Bounded local validation included structural CPU accounting, 14 campaign preparation controls, 60-cell historical BUILD replay with 28 validator controls, complete retained IO resource/operation receipt validation, independent CONC digest/atomicity recomputation, and a correctly rejected stale EXEC replay. Required `make format-check` and `make lint` were attempted but could not run their tools because CMake/provisioned lint tooling is absent. See [coverage](coverage.md) for exact outcomes and costs.

No dedicated hosted workflow, rerun, new native ARM64 execution, broad campaign or resource-intensive scaling experiment was initiated. Local GNU/Linux reference executions inside the preparation-control tests remain supplemental harness checks. Native runner cost from any ordinary publication CI is separate from the analytical audit and cannot retroactively qualify its historical samples.
