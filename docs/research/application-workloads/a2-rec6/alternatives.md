# When an AOT call can follow a guest value

[Verdicts](README.md) · [Listings](evidence.md) · [Scalar controls](cells.md) · [Replay](replay.md)

## The obligation is a relation between states and destinations

Consider one call site in one loaded module. For every independently
reachable state, follow the guest up to the target observation.
A fault before that point must have the same prior effects and stop
at the same operation. For every successful observation require all
of the following.

1. **Source.** The read or register use, width, ordering, lifetime,
   address calculation and fault behavior are justified. A pointer
   loaded earlier is sampled then. A memory CALL reads at the CALL.
2. **Coverage.** Every legal live destination in that state has a
   stable code identity and a complete AOT path. Identity includes
   the image occurrence or binding, guest VA, instruction boundary
   and ISA mode. A numeric hit in a different module, version or mode
   cannot supply a body. Resolve imports under their own validated
   service contracts. Never cast a guest value to a native entry.
3. **Compatibility.** The state at transfer, including the architectural
   call effects, satisfies the selected version's requirements. Prove
   every argument bit, flag use, pointer extent or checked access,
   nonvolatile origin, stack and callback constraint. Reconsider any
   assumptions derived from a narrower set of callers. Preserve all
   outgoing paths, including nested calls.
4. **Exit.** Preserve the guest's effects and distinguish normal RET,
   terminal exit, fault and unsupported translation. Prove the actual
   continuation for every returning alternative. Close those obligations
   transitively before publication.

A sound **superset** suffices if every selectable state has compatible
code. It need not be the minimal set. Meeting over the whole product
of inputs and candidates is conservative. If a version is valid only
when a particular index selects it, either prove that correlation
independently, retain a general version, or refuse. Omitting a legal
entry that would break a proof invalidates coverage. An exact target
check is still useful for containment. A legal missing target remains
a translation gap even if the guard stops safely.

This uses the [partial-graph rule][partial] and [REC-08][rec08].
Existing bounded walks have their own fail-stop contracts. The question
here demands fidelity for every legal choice. Reporting an unsupported
execution honestly would still fall short of that guarantee.

## What the baseline can reuse

| Stage | Source behavior at the pinned base | Indexed gap |
|---|---|---|
| Recognition | [CFG][cfg] defers non-RIP memory calls. [Table recovery][tables] selects reverse, forward or persistent cursor. The [representation][record] owns its proof and deduplicated targets. | Release has a scale-eight index and two latches. [Reverse recovery][reverse] expects a count or sentinel header and a reverse cursor. Its adjacent `mov ecx, ebp` is no limit LEA. |
| Register producer | [Register recovery][register] tests a guarded chain, a [RIP load][rip], a continuation skip, cursor shape and a [direct LEA][lea]. | Debug loads from RDX+RAX. No NULL test, skip, cursor update, adjacent RIP producer or LEA into R9 establishes any of these forms. |
| Ownership and staging | [Slot validation][fields] checks the range, section, exact relocations and exclusions, charges duplicates, then sorts and deduplicates. [Admission][admit] checks executable immutability and unwind stability, stages each body and records caller dependencies. | Retain the ordered slot-to-entry relation separately if claiming a specialization by index. A sorted target set cannot reconstruct that mapping. |
| Discovery | [Return discovery][discover] resumes waiting callers. [Completed graph checks][loop] revisit protected arrivals. [Local rechecks][recheck] and [revocation][revocation] can discard earlier evidence. [Ordered resolution][ordered] can encounter a deferred error. | A provisional fallthrough can expose a diagnostic. It cannot justify a return. A staged or revalidated edge can still fail to enter the call map. |
| State | [Call flow][flow] intersects returning definitions and [propagates input definitions][inputs] to every target. [Address propagation][addresses] sends actual inputs to each, joins returned addresses, invalidates spills and [restarts already resumed callers][restart]. | A new edge may defeat a caller constant, stack proof or address assumption. A numeric [eight-value limit][address-limit] concerns data selection. It is no bound on control targets. |
| Access | [Image planning][image] selects the extent. [Group analysis][load-map] associates a register load with its site. [Effective-address checks][ea] guard that load. [Guest memory][memory] resolves accesses. | A range proof belongs at `b824` or `7e96`. Debug's argument loads can still fault after the pointer read. Re-reading the table at `b838` changes time, count and possibly destination. |
| Emission | [Live validation][lower] compares full guest VAs, then [one checked push][stack] precedes body selection. Save the union of modified nonvolatiles of returning targets. [Return handling][ret] propagates faults, verifies frame and saved values and applies common facts. | These are reuse candidates for a proved shape. Neither indexed site was emitted or tested by this study. |

For example, [call input collection][constant] refuses an independent
callback or a conflicting incoming constant. [The analysis][caps] has
an eight-retry limit and a separate 256-edge ancestry budget. Neither
turns a 32-bit definition into a known width of 21. [Address inputs][project]
project the callee stack from the caller by subtracting eight. They
transport argument facts in the caller's coordinates into the callee
and merge across invocations. A new call edge can therefore change
both the inputs and the uses of a body that was already reachable.
After a guest return the address pass drops saved spill facts.
That matters for Debug's counter even with a balanced RSP. An
unrestricted directory could also reach a [registration wrapper][origin]
for which the current proof explicitly rejects table origins.

The [existing tests][existing] expect a control fault for a
callback admitted at a different site. The [forward negatives][tests]
include earlier and late entries after a guard. These are inspected
test contracts for existing forms.

## Which checks change an outcome?

[Matched traces](events.tsv) hold the layout fixed at a synthetic RVA
`8000`. A–H are legal entries. X is legal and in the nine-entry
directory only. Y differs from A by `2^32` and is legal in the
synthetic guest but absent from both directories. The legal universe
is stipulated independently. Null and a data address are invalid in
this fixture. Two bases × two permissions × two forms × 19 cases
produce 152 rows. Another 512 ordered swap checks cover every selected
slot and peer, including identity swaps.

| Intervention | Memory CALL | Earlier MOV and register CALL |
|---|---|---|
| Writable swap A → B before the read | B | B |
| Same swap between MOV time and CALL time | B | A. The new B is visible to a future load. |
| Same intervening store on read-only storage | Store fault before slot read | One slot read, then store fault |
| Intervening argument fault | No slot access | Earlier slot read remains observable |
| Writable X or null installed before an argument fault | No slot access | Read once. The argument fault precedes validation of the sampled value. |
| Seventh byte of slot denied and frame also bad | Read fault, no push | Read fault at MOV, no push |
| Writable replacement by X before read | Site set misses, wider directory can run X | Same |
| Writable replacement by Y before read | Both miss. Low-half comparison would pick A. | Same |

The seventh-byte denial is a synthetic range check. It does not imply
that an aligned qword straddles x64 pages. A swap is one modeled
intervention between observations. No concurrent memory model or
atomic two-slot write is assumed.

An `uncovered` trace stops at the analytical gap, where the original
would call the named body. It is neither a proposed runtime outcome nor
a guest exception. `invalid-destination` classifies the value only.
The model makes no claim about x86 instruction-fetch faults, exception
delivery, or platform-visible stack effects of a bad destination. A
Forge control guard before the push cannot by itself prove those cases
faithful. A valid target with a failing stack check never enters its
body. Terminal and body-fault traces never resume. A bad RSP, saved
VA, protection mark or nonvolatile restoration also blocks resumption.

## Discovery order and the cost of rechecking

A safe analysis would seed reachability from independent origins and
derive requirements from each body, including descendants. It would
keep the unknown remainder visible. Add newly justified predecessors
and returns, intersect must-defined bits and flags, and union possible
addresses. Revisit affected callers even after a different target has
resumed them. Revoke a specialization or a table proof as soon as its
premise fails. Rebuild derived facts from the remaining evidence if
a revocation removes an edge. Never infer coverage from the very
edge that assumed it.

For example, assume a body optimized for width 21 drops the width-25
path. A caller supplying 25 still has every required register and the
right code address. A registry hit cannot safely select this version.
It needs a compatible general body or an independently justified
different version. Similarly, a late returning body with no EAX
definition must invalidate a continuation that reads EAX. A terminal
body contributes no such constraint. A late second region in RAX
invalidates selection of just the first region. A wider valid mapping
may still suffice. No return at all means no ordinary continuation.
A missing body is not evidence of non-return.

[Ten controlled families](orders.tsv) enumerate all `8!` orders each.
A separate final reduction over returning members checks the running
intersection and union. The fixed relation gives one final outcome per
family over 403,200 schedules, including all-terminal, late return,
lost EAX or ZF, widened address, specialization mismatch, predecessor
bypass and a new write. EAX, ZF and the single-region consumer are
synthetic demands. `Mask_mask` needs the EAX result. With no normal
return, the two true bits are vacuous and never used.

Freezing the first member gives the wrong result 5,040 times with
one terminal and seven returning bodies, and 35,280 times with one
returning and seven terminal bodies. A separate two-node cycle derives
nothing from itself without an independent seed. A [changed predecessor](challenges.cjs)
in the listing model redirects one repeated
switch case into the read. The candidate flags all stay the same,
yet the arrival check now rejects. Discovery of additional predecessors
must trigger validation even when no new instruction appears.

**Limit of this result.** Commutative reductions over supplied facts are
order-independent. This does not show that a compiler discovers exactly
those facts in every order. Recursive calls, late callbacks, lost
origins, changing returnability and exhausted budgets require a
settled graph and a deterministic refusal on unresolved work. A
bounded observer must never publish a prefix as a successful group.

## Compare the alternatives on the same site

Assume one distinct key per slot for the numbers below. Every candidate
that executes retains the original checked access, body effects and
guest return contract. The fully general lookup rows are deliberately
favorable on dispatch cost. They exclude the cost of making each
entry compatible.

| Approach | Correctness and fidelity | Construction, size and runtime | Transfer to other guests |
|---|---|---|---|
| Refuse with evidence | Sound when a premise is open. Preserves a useful partial graph, supplies no execution. | No new dispatcher or target bodies. Existing discovery cost remains. | Universal stopping condition. Diagnostics name the guest operation. |
| Prove one constant destination or guard only the initializer | Fails for eight distinct initial choices. A guard per initial slot also loses legal swaps on mutable data. | One proof and comparison for a scalar. Scanning for syntactic references can add work without closing aliases. | Equality is reusable. Recognizers, relocation materialization and call effects vary. |
| Prove a fixed **slot-to-entry** mapping on sealed storage | Conditional Release candidate. Preserve the checked read, compare its full value with the independently justified slot value, then branch by proved index. Invalid if an in-set swap is legal. | Eight ordered associations, eight body edges, one indexed selection and one equality on a successful path. Specializing cases may duplicate frame logic. No general registry required. | Reusable mapping. Prove the guest's extension, address arithmetic, load and control effects separately. |
| Dispatch on a site-specific live set | Supports arbitrary in-set swaps. Requires an independent closed value set even if slots are writable. A valid ninth target defeats the eight-way version. | Eight edges and two eight-case switches with existing lowering. A fused selector could share the selected ordinal but must preserve pre-frame validation. | The relation transfers. A register call must use its sampled value. |
| Shared AOT function directory with per-site compatibility | Handles a legal ninth entry if covered and compatible. Symbols, addresses found in code, unwind entries, signatures and profile hits are each insufficient for completeness. | Share directory bytes across sites. A permissive relation can require every site × entry pair. A narrow filter still needs proof of excluded edges. | Key by loaded identity, address and mode. Each ISA/ABI needs suitable adapters and return proofs. |
| General AOT block entries or every possible start | Can reduce dependence on function metadata within fixed code. Still needs all decodings, callable state, exception, return and code stability contracts. Misses outside the translated domain remain. | Extra decode and state materialization at joins. One 8-byte slot per `.text` byte alone would cost 752,960 / 855,616 bytes. No bound on generated body size follows. | x64 has variable starts. AArch64 has aligned words. Mixed-mode guests can have multiple decodings per address. |
| Interpreter, JIT, native guest pointer or trap on a legal miss | The first two violate AOT-only execution. A native cast loses guest identity and safety. A trap changes legal behavior. | A cheap miss test cannot supply code. Runtime translation introduces another execution engine with unmeasured costs. | No guest ISA removes these objections. |

**Where wider coverage really helps.** A fully general pretranslated
entry taking full architectural state could remove the need to prove
a narrow per-site destination set. It could also translate an out-of-array
read with ordinary guest memory semantics, without imposing an artificial
array fault. For instance, a legitimate read of the adjacent Micro QR
slot would require executing that body with its actual register effects.
Such a directory still needs a closed executable domain, all required
instruction starts, a correct calling context, guest fault handling and
a compatible continuation. It trades site analysis for more translations
and runtime state traffic. The application records establish none of
those completeness bounds. An alternative of tracking all **writes**
could bound the destinations of individual mutable fields with fewer
compiled entries. It has to follow partial updates, escapes, callbacks,
loader epochs and heap aliases. A new legal writer could invalidate many
sites. That proof transfers across ISAs only with their store widths,
ordering, addressing and permission rules.

**Scale.** [Counted schedules](costs.tsv) use `S` sites and `K` distinct
entries in the same set. There are `S × K` site-target edges. One full
recheck visits that many again. Rescanning every growing prefix costs
`S × K(K+1)/2` total visits. With eight entries this is 36 visits
(28 repeats) for one site, 72 (56 repeats) for two. Each build has
one eight-slot object and two listed uses. That means 16 slot uses,
16 possible edges and eight distinct target bodies if both are
included. This is a structural count. The second Release use has no
survey path. Replacing the input order by sorted unique keys also
loses positional evidence for repeated slots. Existing bounded walks
[charge slots before deduplication][walk-budget], up to 1,024 per
list and 4,096 per caller.

For illustration, a shared sorted array of two 64-bit words per
entry plus one compatibility bit per key per site takes 128 + 1 bytes
for eight entries and one site. At 250 / 321 recorded entries it takes
4,000 + 32 / 5,136 + 41 bytes. A 31-entry directory drawn from the
[recorded subset][subset] takes 496 + 4. This leaves out padding,
relocations, adapters and code. The real [two-switch lowering][lower]
has 16 case labels and eight per-target call blocks for eight entries,
with at most one selected body at execution. The artifact need not
contain a literal directory. The model's binary search uses at most
4, 8 or 9 probes for 8, 250 or 321 keys respectively. A probe is one
three-way key comparison in the model. LLVM may instead use direct
branches or jump tables. No native latency, code size, compile time,
peak memory, number of actual restarts or speed ranking was measured.

## Guest boundary

[CPU.0][cpu] separates guest identity and continuation semantics from
host packaging. For an illustrative AArch64 `LDR` then `BLR X16`,
fault and sample at the load. Consume X16 at the call, preserve the
architectural link in X30 and validate the actual return register
against the expected continuation on a normal return. A nested call
can require saving and restoring the link. The guest ABI governs
stack alignment, argument registers, preservation and spill validity.
Do not synthesize an x64 return push or home area. Mode, alignment,
authentication and branch-target rules must follow the selected guest
profile. The [committed comparison][isa] also illustrates ARM/Thumb
mode identity. There is no second guest implementation or measurement
here. Host ARM64 lowering supplies no evidence about an ARM64 guest.

Keep PE bytes and ownership with the parser, recovery and state proofs
with the compiler, checked guest effects in lowering and process
mappings and backing lifetimes with runtime core. A broader directory
would need explicit lifetime and invalidation rules for every loaded
occurrence. No new boundary or production interface is proposed for
adoption.

[constant]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/call_inputs.cpp#L109-L148
[caps]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/call_inputs.h#L19-L25
[project]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/group_analysis.cpp#L50-L94
[origin]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/recovery.cpp#L1235-L1256
[partial]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/block-oriented-code-recovery.md#L255-L289
[rec08]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/architecture-integration/int1b/capability-matrix.md#L623-L643
[cfg]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/cfg.cpp#L605-L621
[tables]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/bounded_table.cpp#L631-L668
[record]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/recovery.h#L77-L94
[reverse]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/bounded_table.cpp#L111-L156
[register]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/cfg.cpp#L416-L462
[rip]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/guarded_call.cpp#L43-L53
[lea]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/operands.cpp#L262-L284
[fields]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/bounded_table.cpp#L422-L509
[admit]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/recovery.cpp#L548-L604
[discover]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/recovery.cpp#L664-L717
[loop]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/bounded_table.cpp#L676-L735
[recheck]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/recovery.cpp#L1458-L1479
[revocation]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/recovery.cpp#L1041-L1073
[ordered]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/recovery.cpp#L1121-L1148
[flow]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/call_flow.cpp#L56-L74
[inputs]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/call_flow.cpp#L150-L211
[addresses]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/group_analysis.cpp#L780-L812
[restart]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/group_analysis.cpp#L115-L166
[address-limit]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/program-architecture.md#L456-L494
[image]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/image_memory.cpp#L578-L603
[load-map]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/group_analysis.cpp#L1115-L1140
[ea]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/lift.cpp#L295-L312
[memory]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/memory.cpp#L108-L171
[lower]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/lift.cpp#L748-L840
[stack]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/memory.cpp#L226-L265
[ret]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/lift.cpp#L841-L891
[existing]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/tests/integration/test_executable.py#L3050-L3099
[tests]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/tests/integration/test_executable.py#L1529-L1575
[walk-budget]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/program-architecture.md#L152-L160
[subset]: https://github.com/RecastIR/forge/blob/d08cbaaaf8612e62864a84b5d9fb4985a2457dd6/docs/research/application-workloads/a2-rec5-callers/README.md#L166-L203
[cpu]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/guest-cpu-architecture.md#L312-L324
[isa]: https://github.com/RecastIR/forge/blob/d08cbaaaf8612e62864a84b5d9fb4985a2457dd6/docs/research/application-workloads/a2-rec5/comparison.md#L424-L496
