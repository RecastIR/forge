# Architectural simplification

## Decision rule

INT2-D12's demand-driven expansion and simplification direction is
[explicitly accepted](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576), dated December 9, 2026 (EST).
The following assessments preserve every correctness and qualification obligation.
Acceptance defers unnecessary machinery; it does not select a general shared-memory
representation, continuation framework, loader, scheduler or new compatibility
profile. Those material consumer-specific mechanisms retain their own decision,
implementation and qualification gates. No implementation, historical contract,
evidence or validator is removed.

Both independent audits reach a useful distinction: source, proof, ownership,
access authority and observation are different facts, but each fact does not
require a separate registry, allocated object or state machine. Use an existing
owner, an immutable value and a scoped transfer until a real consumer requires
the obligation to escape. This preserves the
[component design guide](../../../design-guide.md#when-to-introduce-a-component)
and the [IO ownership distinctions](../../../guest-io-architecture.md#ownership).
The analytical sources are the immutable
[INT.1a architecture challenges](https://github.com/RecastIR/forge/blob/1933248ec72dbe4ebc17f22b78f7b52dbb31be6a/docs/research/architecture-integration/int1a/architecture-challenges.md)
and [INT.1b scalability assessment](https://github.com/RecastIR/forge/blob/2132dfffb85b8f19c5fbd5c8d060067eccb885ed/docs/research/architecture-integration/int1b/scalability-feasibility.md).

## Mechanism assessment

“Lost guarantee” below means a consequence to assess if the mechanism or its
underlying obligation were removed. Deferring unimplemented machinery loses no
current support guarantee; it can deliberately exclude a future profile.

| Mechanism and reconciliation | Actual obligation and current applicability | Simplest sufficient mechanism | Expansion trigger | Guarantees and cost of simplification | Recommendation |
| --- | --- | --- | --- | --- | --- |
| Generic provider registries — INT-R007/R020 | Resolve each required callable/data binding and coherent state domain. Current native services already bind through one catalogue; a frozen composition needs explicit selections. | A frozen, typed selection/binding table owned by the existing composition, with exact compatibility and state-domain checks. Stateless calls need no fabricated mutable provider object. | Several real independently selectable providers with discovery or version-resolution needs that a fixed table cannot express clearly. | Retain uniqueness, initialization, state ownership and exact provider identity. Removing those checks would permit incompatible overrides; deferring discovery loses only discovery. | **Simplify** the first consumer; **defer** a generic registry. |
| Provider packages and Blueprints — INT-R007/R020 | Preserve supply/build identity, compatibility, notices and repeatable selection. A package language is not needed to express two fixed images. | Checked build inputs and an explicit frozen image/provider plan using existing artifact metadata. | User-facing independently distributed provider combinations and a demonstrated need for portable selection documents. | Reproducibility and license/dependency inventory remain mandatory; a package system adds parsing, resolution and migration obligations. | **Defer** package/Blueprint machinery; **retain** supply provenance. |
| Persistent identity registries — INT-R001/R002/R022 | Distinguish bytes, interpretation, graph/proof context, realization, occurrence and publication. Persistence is not necessary for current one-shot compilation. | Owner-bound immutable values, existing snapshots and local indices; derive IDs where an existing boundary needs them. | A concrete durable consumer must distinguish identities across processes or stored artifacts. | Erasing distinctions loses invalidation and lifetime correctness. Avoiding a registry loses no such guarantee when values retain their required provenance. | **Simplify** representation; **retain** conceptual distinctions. |
| Universal continuation framework — INT-R005/R015 | A selected retry, SEH, callback or suspension consumer may need state reconstruction and abandoned-borrow cleanup. Current terminal execution uses ordinary returns. | Preserve native calls and existing activation/result authority; define only the first consumer's necessary state/effect and cleanup boundary. | Actual stack switching, nonlocal unwind, resumable execution or foreign-thread callback demands prove the ordinary call discipline insufficient. | No arbitrary resume claim is made. Merely storing a PC cannot preserve flags, partial effects or ownership; removing those obligations would be unsound. | **Defer** universal continuation; **retain** present terminal model and targeted future gates. |
| General asynchronous I/O engine — INT-R008 | An operation surviving the service scope needs original resource identity, memory authority, cancellation/settlement and delivery ownership. The first file profile can be scoped and synchronous. | Scoped grants, bounded staging, concrete native owner and a local outcome value; no allocated per-call registry record when nothing escapes. | A named API requires retained completion, interruptible waits or callback delivery. | First synchronous calls may block the carrier and promise eventual return only. Full sharing, original-binding access, partial effects and terminal settlement are still required. | **Defer** engine, queues and scheduler; **retain** operation distinctions. |
| Parallel compilation scheduling — INT-R016 | Bound simultaneous backend work and use resources efficiently. Production remains monolithic; correct unit decomposition is not yet implemented. | One correct serial unit path, owned summaries, explicit release and measured per-phase resource terms. | Real selected workloads demonstrate useful independent backend work within available memory and runner budgets. | Serial generation sacrifices throughput, not semantic closure. Parallel workers must not duplicate support/state or infer guest-thread permission. | **Defer** scheduling; **retain** resource accounting. |
| Persistent compilation cache — INT-R001/R002/R016 | Reuse completed products without stale proofs, configuration or startup data. No production cache currently needs migration. | Correct full rebuild; if a bounded persistent consumer is approved, exact-snapshot products with complete dependencies and explicit publication. | Measured cold build/rebuild costs justify persistence and interruption recovery. | Full rebuild costs time. Omitting provenance, negative dependencies, toolchain/provider or naming inputs would lose correctness. | **Defer** persistence; **retain** conservative dependency contract. |
| ThinLTO — INT-R016 | Recover selected cross-unit optimization benefits. It does not solve frontend convergence or the largest single unit. | Compatible serial native objects with one artifact ABI and owner for shared support. | Measured application performance/code-size loss from partitioning justifies link-time optimization and its memory cost. | Some inlining can be lost. Guest semantics, target validation and independent baseline/optimized comparisons must remain unchanged. | **Defer** until a qualified unit consumer and measured benefit. |
| General cross-snapshot artifact reuse — INT-R001/R002/R019 | Prove that changed source knowledge cannot invalidate a reused artifact. Equal instruction bytes are insufficient. | Regenerate on any unestablished snapshot/dependency change; retain positive and negative dependencies for later precision. | A reviewed complete compatibility relation covers changed roots, caller facts, omitted edges, transformations and semantic startup configuration. | Conservative misses cost work. Relaxed keys without proof can reuse an invalid semantic summary; no cost saving authorizes that. | **Defer** stronger reuse; **retain** exact-snapshot rule. |
| Broad guest/host extensibility — INT-R003 | Keep guest interpretation, platform/ABI, native target/ABI and deployment separate. Only Windows x64 to macOS ARM64 is authorized. | A small image-admitted guest value and current native target contract; reuse current decoder mapping and native ABI observation. | A second target is explicitly authorized and supplies its complete semantics and evidence. | Fewer targets is deliberate. Collapsing guest/native concepts would lose ABI and admission checks; eliminating speculative registries does not. | **Simplify** current handoffs; **defer** additional implementations. |
| General binary-transformation framework — INT-R019/R021 | A chosen precompile edit needs exact applicability, separately owned derived bytes, provenance and ordinary re-admission. | One finite consumer and immutable plan under existing PATCH/PE/REC/MEM/BUILD owners. | Several real edit kinds demonstrate shared machinery beyond the existing bounded plan. | No live executable mutation, generic script or source replacement claim. Removing provenance or re-admission would invalidate the AOT guarantee. | **Defer** framework and implementation until a consumer; **retain** accepted bounded identity/provenance contract; decide the actual edit consumer separately. |
| Additional qualification frameworks — INT-R009/R010/R011 | Aggregate historical integrity, observation result, current applicability and qualification without conflation. Existing validators own semantics. | Shared result vocabulary or a small adapter; documented restoration inventory derived from existing producer records; retain validators and historical store. | A real aggregate consumer cannot express its needs using owner outputs, demonstrated by conflicting cases. | Replacing validators risks losing owner-specific failure controls. A vocabulary alone cannot qualify a capability or accept missing producers. | **Simplify** reporting; **defer** universal validator or second store. |
| Qualification registry normalization/indexing — INT-R011 | Reduce repeated data and review cost while retaining immutable dependency scopes and historical contracts. Historical size is a measurement, not a bottleneck proof. | Current safe scopes plus measured fan-out; owner-specific build/fixture boundaries only after complete dependency review; derived indexes if justified. | Measured parse/hash/storage/review or requalification cost dominates and a narrower boundary detects every relevant semantic/build/observer change. | No dependency may be dropped merely because it changes often. An index is derived, cannot become a new success authority, and needs invalidation. | **Retain** current authorities; **defer** redesign pending measurements. |
| Broad graphics abstractions — INT-R017 | Bridge selected guest APIs, pointers, handles, callbacks, events, resources and presentation to a suitable native mechanism. Current production has no complete graphical consumer. | One workload/API/provider adapter with explicit thread affinity, effects, buffer lifetime and frame/state observations. | Multiple real providers or APIs expose a demonstrated shared abstraction that does not erase their distinct semantics. | Initial scope excludes unimplemented APIs. A graphics library alone does not provide window/event, callback, deployment or shutdown correctness. | **Defer** broad layer; **retain** selected-consumer ownership requirements. |
| General game-walkthrough infrastructure — INT-R018 | Detect scenario-dependent late corruption, resource drift and incorrect state transitions. No runnable game currently justifies a generic automation platform. | Versioned finite input scenarios, independent checkpoints, repeated lifecycle and a deliberate late-error observer control for the first runnable consumer. | A runnable application's meaningful state space requires reusable replay/checkpoint tooling. | Short scenarios establish only their exact coverage. Removing independent later observations loses late-failure detection; postponing a generic player does not. | **Defer** infrastructure; **retain** application observation principles. |

## Boundaries that must survive simplification

| Boundary | Why it remains | Small implementation allowed |
| --- | --- | --- |
| Source interpretation versus native realization | Shared source tails can have different incoming-state proofs; discovering roots can change meaning without changing bytes. | Source record plus context-qualified realization metadata; native cloning remains permitted. |
| Physical file, guest name and output publication | Same content can have a different default guest-visible executable name; publication must protect the original input independently. | A value in startup/support configuration and the existing physical publication record. |
| Guest outcome, cleanup result and environment integrity | Cleanup can fail after a guest success or fault. Losing either fact prevents correct diagnosis and future admission decisions. | Owned facts under the existing lifecycle owner; separate state machines and an in-place ABI extension are not implied. |
| Resource storage versus admission grant | A retained resource object does not authorize a new operation or resurrect a removed handle. | Scoped reservation/grant values and family-owned counters with explicit linearization. |
| Native backing versus access authority | Live bytes and pointers do not prove valid mapping, permissions, lifetime or participation in a shared discipline. | Existing MEM owner and short checked accesses; no second address map. |
| ABI declaration versus independent observation | Target C layout, emitted LLVM layout, selected archive members and deployment are distinct producers that can disagree. | One C declaration source plus derived checks; do not remove independent probes as apparent duplication. |
| Historical evidence versus current qualification | An intact old failed capture is valuable and must remain failed; source equality alone does not demonstrate a new execution. | Existing historical mechanism and owner results with explicit dimensions. |

## Cost and expansion evidence

Before expanding an implementation mechanism, record the actual consumer,
earliest unsupported handoff, existing owner, invariant and measurable cost.
Compiler measurements should separate recovery/global convergence, owned
summaries, shared support, per-unit LLVM, external tools and final link; unit
size cannot bound the other terms. Runtime measurements should separate guest
commitment, retained backing, resident memory, resource count and time to settle.
Qualification measurements should include transition fan-out, registry growth,
review effort and newly consumed runner time, not evaluator time alone.

Use the existing retained BUILD evidence as historical motivation, preserving
failed deep executions and compilation-only cells. No general large-application
capacity result follows. Exact evidence and limits remain in the
[qualification reconciliation](qualification-reconciliation.md) and immutable
audit records; INT.2 did not run another scalability experiment.

These accepted principles and scoped deferrals preserve compatibility costs. A fixed module set,
single guest chain, restricted native participation or small input profile can
exclude a desired application. The maintainer may choose a different bounded
consumer or authorize a justified mechanism. Such a choice must remain explicit;
complexity reduction cannot silently drop promised behavior or evidence.
