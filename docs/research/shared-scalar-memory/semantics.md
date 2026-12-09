# CONC.2a semantic admission and representation analysis

This document supplies the semantic argument for the isolated
[shared-scalar investigation](README.md). It proposes no production API and
does not enable another guest thread. **The proposed coordinated representation
is CONDITIONAL; native macOS ARM64 qualification is BLOCKED until the required
evidence exists.** Passing a finite experiment does not establish a memory model.

The baseline is Forge `9860bc2bac5a7536ffa863abd8b00b4685ccf24b`. The applicable
reference is [CONC.1](../concurrent-guest-execution-research.md), particularly its
event-preservation, homogeneous-access-population, and authority requirements.
[MEM](../../guest-memory-architecture.md) continues to own backing and mapping
state; [EXEC.1](../guest-execution-state-research.md) continues to own execution
admission and architectural effects.

## 1. Sources and version boundary

The repository pins LLVM **23.1.5**. Its upstream tag resolves to commit
`392dfff97d29b59d77e5cac6d4b6ef2585fe7117`; the actual documentation at that
commit was inspected, rather than substituting current development documentation.
The following source identifiers are used below.

| ID | Primary source and inspected scope |
| --- | --- |
| L1 | [LLVM 23.1.5 LangRef](https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md), blob `61d23eeee39cc49abd46bdacaed4cf8bc32bccf5`: allocated objects, pointer aliasing, volatile, concurrent memory model, atomic orderings, load/store and fence. |
| L2 | [LLVM 23.1.5 Atomic Instructions and Concurrency Guide](https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/Atomics.md), blob `2be51fbc20d4a35ae864a9e625c08495dafcd5c3`: frontend, optimizer, backend and atomic-libcall restrictions. |
| L3 | [Clang 23.1.5 atomic lowering](https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/clang/lib/CodeGen/CGAtomic.cpp), blob `61e13d492502076d9a2854050835249e434d4c2e`: `__atomic_load_n`/`__atomic_store_n` inline cases set LLVM atomic ordering/scope and preserve the expression's volatile property. |
| C1 | [C++20 working draft N4860](https://isocpp.org/files/papers/N4860.pdf), `[intro.races]`, `[atomics.order]`, `[atomics.ref.generic]`, `[atomics.ref.ops]`: source-language data races and `atomic_ref`. LLVM's pinned atomic guide identifies this version as its intended language model. |
| C2 | [GCC atomic builtin interface](https://gcc.gnu.org/onlinedocs/gcc/_005f_005fatomic-Builtins.html): GNU-compatible scalar operations, memory-order arguments and lock-free/fallback distinctions. This describes the interface; L3 and actual captured Clang output establish the selected implementation. |
| X1 | [Intel SDM Volume 3A, 253668-093US](https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf), September 2026, sections 11.1.1 and 11.2: aligned scalar atomicity and ordinary write-back memory ordering. |
| X2 | [Sewell et al., x86-TSO](https://www.cl.cam.ac.uk/~pes20/weakmemory/cacm.pdf), May 2010: bounded write-back-memory model and store-buffering example; its exclusions include mixed-size, misaligned and faulting accesses. |
| A1 | [Arm, Thread Synchronization Examples](https://learn.arm.com/learning-paths/servers-and-cloud-computing/memory_consistency/examples/): ordinary AArch64 message passing versus barriers and acquire/release. |
| A2 | [Arm, Sequential Consistency in Armv8](https://developer.arm.com/community/arm-community-blogs/b/tools-software-ides-blog/posts/armv8-sequential-consistency): `LDAR`/`STLR` ordering, including store-release followed by load-acquire. |
| A3 | [Arm, Memory Consistency Model](https://learn.arm.com/learning-paths/servers-and-cloud-computing/memory_consistency/arm_mem_model/): architectural model versus measured implementation, and formal/native litmus distinctions. |

**Version-sensitive finding:** L1 uses the earlier per-byte formulation of the
LLVM memory model. Current development documentation has different, more
explicit wording about partially overlapping atomic accesses. This report does
not import that newer wording into 23.1.5 or assert that L1 declares every
mixed-width atomic overlap undefined. The initial profile excludes those overlaps
because no adequate representation and composition proof has been established.

## 2. Six separate obligations

These are proposed admission obligations, not interchangeable benefits of an
`atomic` keyword.

| Obligation | Question the implementation must answer |
| --- | --- |
| Indivisibility | Can an admitted read combine parts of competing scalar writes? What is one event's exact byte range? |
| Compiler ordering and event preservation | Can optimization delete, combine, split, forward, hoist or move a required guest event across another event or check? |
| Hardware ordering | Does the emitted host sequence admit an outcome forbidden by the selected guest profile? |
| Visibility and progress | Which writes may a reader observe, and under which execution assumptions does it continue observing? |
| Guest architectural ordering | Which ordinary, locked and fence obligations does CPU lowering request independently of the host implementation? |
| Authority and lifetime | Is the access still authorized, and is the same backing incarnation alive throughout the access? |

A pointer can remain allocated while its guest permission is revoked. A
permission check can succeed while a later dereference races reclamation. An
indivisible access can have insufficient ordering. A compiler can preserve every
load yet the host scheduler can indefinitely delay its thread. Each failure needs
its own contract.

## 3. Candidate comparison

The classification is for **potentially concurrent, observable guest scalar
events** under the proposed profile. It does not reject ordinary loads for proven
private host or guest memory.

| Candidate | Semantic assessment | Classification and remaining condition |
| --- | --- | --- |
| Ordinary LLVM load/store | L1 permits indeterminate bytes for conflicting ordinary accesses; optimization need not preserve a shared-machine event history. C++ data races are undefined behavior under C1. | **REJECTED** as the general shared representation. **CONDITIONAL** for proven private accesses or accesses wholly ordered by a common synchronization protocol. |
| Non-atomic volatile | L1 preserves volatile event count/order relative to other volatile operations, but supplies no general inter-thread synchronization. | **REJECTED** as the shared representation. Useful only for a separately defined target contract; volatility alone cannot repair a C++ data race. |
| Atomic `unordered` | L2 permits reordering, dead-store elimination and loop-invariant motion. | **REJECTED** as the complete x64 event representation. **CONDITIONAL** as a primitive in a more restrictive protocol with separately proved observations and ordering. |
| Atomic `monotonic` | L1 supplies per-address modification ordering, without publication of unrelated memory. | **CONDITIONAL** for scalar atomicity/coherence experiments. Insufficient by itself for guest message passing or full event preservation. |
| Load `acquire` / store `release` | L1 allows synchronization when the acquire observes the release or its applicable release sequence. | **CONDITIONAL** for declared publication protocols. A pair of keywords does not establish a complete x64 mapping. |
| Nonvolatile atomic `seq_cst` | L1 supplies the SC ordering contract; L2 still permits elimination of an overwritten SC store. | **CONDITIONAL** for value/ordering experiments. A required event-elimination proof is absent. |
| Atomic **volatile** `seq_cst` | Combines L1's volatile event constraints with its atomic ordering contract. | **CONDITIONAL**, preferred conservative direct-event candidate for the admitted scalar population. Requires authority, runtime interoperability, native lowering and execution evidence. |
| Runtime-mediated operation with ordinary internals | A function call is not intrinsically atomic. A private helper lock does not synchronize a direct bypass. | **REJECTED** if concurrent bypasses remain. **CONDITIONAL** when every participant uses the same serialization protocol. |
| Runtime-mediated and direct operations with coordinated atomic internals | Both can address one backing object through a common access discipline. | **CONDITIONAL**, recommended direction. Exact source-language/compiler ABI, event and authority contracts remain prerequisites. |

No row is **QUALIFIED** merely because its IR verifies or a stress run sees no
counterexample. Actual compiler/backend/native status is recorded separately in
the investigation's evidence.

The distinction between LLVM `undef` and C++ undefined behavior matters: the
pinned LLVM guide explicitly distinguishes a racy load returning `undef` from
immediate undefined behavior of that load. Subsequent use can still be invalid.
Neither result implements an arbitrary guest race with machine-defined values.
Adding `freeze` does not recover the missing guest semantics. [L1, L2, C1]

## 4. Proposed scalar admission profile

The experimental profile uses Windows x64 ordinary cached memory as the guest
reference and macOS ARM64 as the required native host. Its reusable mechanism
is an access discipline over one backing allocation. Ordering policy belongs to
the guest contract, not the backing-storage class.

An admitted direct population must meet all of these proposed restrictions:

1. Every access has width 8, 16, 32 or 64 bits. Both guest and resolved host
   addresses meet the profile's natural alignment. The emitted `align` is
   truthful. Typed C++ fixture storage meets `alignof(T)` and the selected
   compiler's lock-free requirements. An alternative `atomic_ref<T>` path would
   also have to meet `required_alignment`, which can exceed `alignof(T)`.
2. Concurrently conflicting accesses refer to the same byte range and use the
   same width. Adjacent, nonoverlapping scalars are distinct objects. No alias
   reaches a partial object or changes the width during an admitted population's
   lifetime.
3. Every potentially concurrent access participates: translated code, helpers,
   runtime copies, callbacks and retained host operations. No ordinary access,
   `memcpy`, diagnostic dump or private-lock path bypasses the protocol.
4. The allocation and scalar object are initialized before publication, stay
   alive until all participants finish, and are not moved, unmapped or retyped.
   MEM authority is retained for each actual access; atomicity cannot grant it.
5. Direct accesses use the default cross-thread synchronization scope. No
   `syncscope("singlethread")`, unsupported target scope, false `noalias`,
   speculative dereferenceability or invariant-memory metadata is introduced.
6. Direct and checked paths share the exact same physical bytes and an admitted
   atomic implementation. A lock-based helper fallback cannot interoperate with
   native accesses that omit its lock. The fixture must establish lock freedom
   rather than infer it from type size alone.
7. The conservative guest-event candidate uses atomic volatile SC operations.
   Weaker and nonvolatile variants remain experiments with narrower claims.
   A future optimization must establish its event and ordering refinement before
   removing either constraint.
8. The profile excludes MMIO, special cache policies, non-temporal accesses,
   executable-memory mutation, concurrent mapping changes and unsupported
   composite instructions.

The widths correspond to the bounded aligned-scalar guest requirements in X1;
the rest are deliberately restrictive Forge proposals. They are not a promise
that arbitrary x64 binaries naturally satisfy them. Detecting or enforcing an
all-alias population restriction is a future admission problem.

### Canonical backing and the C++ boundary

The architectural recommendation retains MEM's one authoritative backing. It
does not introduce a second atomic array, mirrored copy or cached authoritative
value. Atomicity is a rule for accessing those bytes; it is not evidence that a
new backing-storage representation is necessary.

The native experiment uses actual live unsigned integer objects, with explicit
alignment and a stable address. Checked fixture operations use Clang's
GNU-compatible `__atomic_load_n`/`__atomic_store_n` builtins through volatile
pointers; external LLVM functions access the same address. This is an
**implementation experiment under the pinned Clang/LLVM ABI**, not a portable
ISO C++ proof. The inspected inline cases in L3 emit LLVM atomic operations and
preserve volatility. Qualification must inspect the actual C++ helper's lowering
as well as the handwritten IR, rule out incompatible lock fallbacks, and bind
the claim to the tested compiler/target. C2 is interface background, not a claim
that running a different compiler establishes Clang compatibility. [L2, L3, C2]

`atomic_ref<T>` was considered but is not used for this interoperation experiment.
C1 requires exclusive use of references while relevant `atomic_ref` instances
exist; it does not specify raw LLVM-function accesses as such references. A
replacement based on that standard facility would need its own complete
interop argument, even when the two alternatives happen to emit identical code.

Even successful typed-object experiments leave a separate question open: how
arbitrary guest byte allocations acquire, preserve and change the host-language
object lifetimes needed by runtime implementations. Casting a byte address to
`T*` or `atomic_ref<T>` does not answer that question. A whole-population
serialized byte protocol, a documented compiler extension, and a carefully
specified IR/runtime bridge remain alternatives for CONC.2b; none is silently
adopted here.

## 5. Checked/direct interoperability contract

For this table, **checked** means a research access with validation plus the
chosen atomic operation. It does not claim that Forge's current production
checked-copy implementation has already acquired this representation.

| Access sequence | Storage and representation requirement | Authority/ordering requirement | Invalidating condition |
| --- | --- | --- | --- |
| Checked then checked | One live scalar object; compatible atomic helper implementation. | Each access validates and retains its authority; use the operation's declared order. | Validation-only lock followed by unprotected ordinary access, or object retirement between validation and use. |
| Direct then direct | Same object or separately admitted nonoverlapping objects; no false alias promises. | Direct-access authority spans the actual events; guest ordering remains explicit. | Stale proof, changed mapping/incarnation, unsupported overlap or silent event elimination. |
| Checked then direct | Checked path returns/identifies the same canonical bytes used by the direct path. | Authority may be reused only within its documented scope; helper effects remain visible to optimization. | Copying into a private mirror, treating an integer guest address as `noalias`, or retaining a short borrow across an invalidation boundary. |
| Direct then checked | Direct modification reaches the same bytes observed by the helper. | Helper declaration truthfully exposes hidden guest-memory and synchronization effects. | Incorrect `memory(none)`, `readonly`/`nosync`, incompatible width, or stale resolution. |
| Concurrent checked and direct | One stable object, homogeneous width/alignment, compatible lock-free atomics. | Independent valid execution/access authority; complete guest ordering policy. | Any ordinary conflicting access, helper-private lock, storage movement, unsupported overlap or source-language object violation. |

Sequential non-atomic initialization before thread publication and inspection
after joining are distinct from an unsynchronized atomic/non-atomic mixture.
The first can be ordered and valid when object/reference lifetimes permit it;
the latter cannot be admitted. A fence added next to an otherwise racy ordinary
access is not a replacement for a complete synchronization relationship. [C1]

Independently computed guest addresses are allowed to alias. Both must resolve
through the same MEM backing identity, offset and incarnation. Guest address
inequality is insufficient to establish native storage inequality. The IR
experiment retains ordinary pointer provenance and omits unjustified alias
metadata; it does not manufacture an arbitrary native pointer from an unrelated
guest integer. This preserves the separation between address arithmetic and
access authority required by CONC.1 and MEM.

## 6. Optimization and observation obligations

The following are the review questions for the isolated fixtures; their answers
must be supported by actual optimized IR and native output.

| Fixture family | Required interpretation |
| --- | --- |
| Repeated loads / load forwarding | Two volatile atomic events must remain distinct. A merged ordinary/unordered observation is a useful negative control, not a successful shared representation. |
| Repeated stores / merging / elimination | Preserve both conservative guest events, including an overwritten first store. A backend emitting two stores today does not strengthen nonvolatile IR's contract. |
| LICM and polling | The observed value must be read in the required loop iterations. An initial snapshot hoisted out of the loop cannot implement an independently changing guest location. |
| Helper calls and inlining | The memory/synchronization effects must survive both opaque calls and exposed helper bodies. The function's name and `noinline` alone supply no concurrency contract. |
| Aliased addresses | Forwarding and reordering must respect aliases of the same allocation. No source-language type inference is imported from the original Windows program. |
| Validation / authority | A load/store cannot move to an execution path where it lacks authority. Retaining allocation lifetime is insufficient to justify a stale permission check. |
| Other guest operations | Atomic order and volatile order are reviewed separately. Neither replaces CPU's instruction-level effect and fault obligations. |

L2 permits useful transformations even for nonvolatile atomics; volatile is the
conservative event-count constraint. Do not use instruction-mnemonic matching as
the entire argument: review address, width, control-flow position, helper
effects, scope and ordering, and whether the final code can actually execute
the required observation.

L1's monotonic paragraph states eventual observation for repeatedly reading
threads. That is not a bounded scheduler guarantee or a millisecond deadline.
The fixture uses bounded work and an external timeout so a stalled process is
reported as a failed or incomplete experiment. It must not turn a timeout or
zero completed observations into a passing polling claim.

### Coverage is an independent obligation

CONC.2a.1 corrects a limitation in the first atomicity experiment: a common start
barrier plus successful thread completion could accept repeated reads of the
initial value without evidence of competing-write participation. The retained
v1 Linux records include such cases and are superseded for this obligation.
This does not contradict the accepted single-backing, coordinated-access,
volatile-SC recommendation; it narrows what the old experiment demonstrated.

The [revised active observation contract](README.md#conc2a1-active-observation-contract)
uses independently synchronized control epochs around batches of unsynchronized
conflicting atomic accesses. The validator derives qualifying batches from
recorded writer progress, checks completed-operation accounting, and requires
both complementary patterns inside those batches. It retains all invalid
observations, including those outside qualifying batches. The control mechanism
does not serialize each tested load against each store, and it is not a
replacement for the separate weak-order litmus fixtures.

Three conclusions remain distinct. Completed operations establish that code
executed. Qualifying observations establish the declared finite coverage.
A forbidden value falsifies the sampled semantic expectation. Missing coverage,
starvation, a deadline or construction failure makes an experiment incomplete;
it does not by itself demonstrate a memory-model violation. Conversely, positive
coverage cannot cancel a forbidden value. The v2 schema and validator enforce
these distinctions independently of the producer's status string.

Seeing both patterns and observing writer progress is necessary evidence of this
experiment's participation contract, not proof that each read overlapped a
write at the hardware level. Finite runs cannot prove indivisibility or exclude
every forbidden execution. Their role is to find counterexamples and establish
that the bounded scenarios were actually exercised under the recorded compiler,
host and scheduling conditions.

The negative scalar admission inventory independently checks guard behavior for
invalid widths, alignment and null addresses, as well as authority and ordering.
Rejected loads preserve output and rejected stores preserve storage. Safe byte
address formation does not begin a scalar lifetime or authorize dereferencing
misaligned storage. These tests concern the research shim; general guest-byte
lifetime, overlapping widths and population transitions remain CONC.2b work.

## 7. Ordering litmus contract

All locations begin at zero before the tested threads start. `W` is a scalar
store and `R` a scalar load. Results are read after completion. The payload as
well as the flag uses atomics in weak-order experiments; a non-atomic payload
with relaxed publication would introduce a C++ race rather than test the
intended weak outcome.

| Test | Thread 0, in order | Thread 1, in order | Discriminating observation |
| --- | --- | --- | --- |
| Message passing (MP) | `W(data, 1); W(flag, 1)` | `r0=R(flag); r1=R(data)` | `r0=1, r1=0` |
| Store buffering (SB) | `W(x, 1); r0=R(y)` | `W(y, 1); r1=R(x)` | `r0=0, r1=0` |
| Load buffering (LB) | `r0=R(x); W(y, 1)` | `r1=R(y); W(x, 1)` | `r0=1, r1=1` |

| Model/profile | MP observation | SB observation | LB observation |
| --- | --- | --- | --- |
| x64 ordinary write-back, aligned same-width scalar subset | Forbidden | Permitted | Forbidden |
| LLVM `unordered` or `monotonic` operations alone | Permitted | Permitted | Permitted |
| LLVM acquire loads and release stores | Forbidden when flag load reads the publishing store | Permitted | Forbidden |
| LLVM all-SC accesses to the tested locations | Forbidden | Forbidden | Forbidden |
| Ordinary AArch64 `LDR`/`STR`, no dependencies/barriers imposing additional order | Permitted | Permitted | Permitted |

The x64 row follows X1's load/load, store/store and load/store ordering and its
different-address store/load relaxation. X2 explains the bounded model. The
LLVM rows are derived from L1/C1, rather than observed outcome frequencies.
For release/acquire LB, reading both later stores creates a happens-before
cycle; for MP, observing the release establishes publication. SB can read both
initial values without either acquire observing the competing release.

The AArch64 row describes the architecture's unconstrained ordinary accesses,
not a prediction that a specific Mac must exhibit every weak outcome. A1
demonstrates ordinary MP; A2 describes the weak model and ordering operations;
A3 distinguishes permitted behavior from implementation observations. A final
sequence containing `LDAR` and `STLR` can be stronger than the corresponding
LLVM acquire/release source contract, including store-release/load-acquire
ordering. Inspect the generated sequence before classifying native results.

**Proposed interpretation:** an SC realization may conservatively exclude
x64-permitted SB behavior within CONC.1's bounded refinement policy. It still
must preserve required events, faults, per-thread behavior and admitted
progress. Conversely, absence of weak MP or LB results in a finite monotonic
run cannot promote monotonic accesses to a sound x64 ordering mapping.

Barriers used to start or finish a trial must stay outside its tested operation
pair. Adding a mutex or rendezvous between the two operations changes the
litmus and can conceal the exact behavior under investigation. Record allowed
outcome counts, including zero weak outcomes, separately from the model's
permitted set. Never require a probabilistic weak outcome to appear for success.

## 8. Explicit representation boundaries

| Category | Initial disposition | Required next argument |
| --- | --- | --- |
| Misaligned scalar | **Additional coordination or later research.** Excluded from this lock-free profile. | L1 permits truthful low alignment and may lower it through locks; that is not proof of guest atomicity or compatibility with a native bypass. Check guest and host guarantees separately. |
| Different widths / partial overlap | **Later research or uniform mediation.** | Complete byte-level observation, indivisibility, host object-lifetime and atomic implementation argument. Do not infer it from four independent same-width tests. |
| Cross-page / backing-segment access | **Additional coordination.** | Entire guest range authority, continuity, and instruction-specific partial fault effects. A single native pointer cannot bridge unrelated allocations. |
| Vector memory | **Distinct qualification.** | Selected guest feature/width guarantees, permitted tearing and host implementation. No blanket 128-bit conclusion follows from scalar tests. |
| Unlocked read-modify-write | **Separate component events plus instruction authority.** | Preserve the interleaving allowed between read and write; an `atomicrmw` is not its default semantic definition. |
| Locked operations / memory `XCHG` | **Distinct indivisible event and ordering qualification.** | All-participant compatibility, failure/fault behavior, ordering composition and backend retry/progress. |
| Guest barriers / fences | **Later instruction qualification.** | Map each admitted guest obligation to LLVM and native operations across all runtime and translated paths. An LLVM fence alone does not make ordinary races valid. |
| Mapping/protection changes | **Additional MEM/CONC protocol.** | Close admission, retain or revoke authority, drain users, and retire backing under the adopted ownership rules. Post-access checking cannot undo a store. |
| Raw host I/O, runtime `memcpy`, callbacks | **Coordinated access required.** | Staging or whole-population exclusion; direct host access must not bypass the guest-memory representation. |

These restrictions leave MEM's ownership, EXEC's state model, CPU's instruction
semantics and HOST's mechanisms intact. CONC owns the access-population and
coordination conditions. ARCH can reuse the same backing/access discipline
while choosing another guest ordering policy. Any later host must independently
establish atomic width, alignment, compiler ABI and lowering compatibility.

## 9. Recommended decision and CONC.2b prerequisites

Recommend retaining a **single canonical backing with a coordinated access
discipline**, and advancing the conservative atomic volatile SC scalar candidate
only within the explicit profile above. Keep mediated events as CONC.1's semantic
reference. Do not replace production accesses in this task.

Before production direct access or a larger shared-memory profile, CONC.2b must
resolve the following gates:

1. Complete native macOS ARM64 evidence for the exact pinned tools, helper ABI,
   optimized IR and emitted code. A cross-compiled object supplies lowering
   evidence only; Linux execution supplies host-specific supplemental evidence.
2. Specify how guest byte storage is accessed legally by runtime code, including
   object lifetime and changes of width. Accept or reject the pinned compiler
   extension explicitly; do not present the typed fixture as that solution.
3. Establish one all-alias admission/transition protocol for direct and mediated
   populations, including how a difficult overlapping operation excludes every
   direct competitor while preserving one authoritative backing.
4. Reconcile access authority, mutation, backing retention and execution effects
   with MEM and EXEC. Qualify movement across validation and retirement using
   controlled schedules, without granting new authority in the representation.
5. State the x64 ordering/refinement policy, qualify fences and locked operations
   separately, and require explicit justification before weakening SC or removing
   volatile event constraints. Extend ordering coverage to coherence and
   cross-location composition before making a general x64 claim.

The useful outcome of CONC.2a is a narrower, testable recommendation with clear
rejections. Unexecuted native qualification and unresolved general guest-storage
interop remain blockers, even if every available local experiment passes.
