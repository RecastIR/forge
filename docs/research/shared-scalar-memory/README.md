# Shared-scalar LLVM representation qualification

**CONC.2a — experimental architectural qualification, December 8, 2026.**

**CONC.2a.1 correction:** the original start-barrier experiment did not establish
adequate competing-write coverage. The revised observation contract below
requires recorded writer progress during reader batches and both complementary
patterns in qualifying batches. Historical v1 observations remain preserved;
they do not satisfy the v2 contract.

**Recommendation: retain one authoritative MEM backing and investigate a
coordinated, event-preserving atomic access discipline.** The conservative
direct candidate is `load/store atomic volatile ... seq_cst` for naturally aligned,
same-width 8/16/32/64-bit scalar populations. The recommendation is **CONDITIONAL**.
Native macOS ARM64 qualification remains **BLOCKED** until a complete applicable
native capture is reviewed. No production representation or execution admission
changes in this task.

The [semantic analysis](semantics.md) is the canonical explanation of the
memory-model argument, candidate comparison, admitted profile, litmus outcomes
and exclusions. This report records the Forge integration, experimental design,
observations and decision. The [capture tool](../../../tools/shared-scalar/README.md)
defines reproduction and evidence validation. See the [evidence record](evidence/README.md)
for the exact retained capture, validation results and unexecuted work.

## 1. Baseline and current implementation

This investigation started from main at
[`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`](https://github.com/RecastIR/forge/commit/9860bc2bac5a7536ffa863abd8b00b4685ccf24b),
after IO.2a. Its conceptual inputs are
[CONC.1](../concurrent-guest-execution-research.md),
[EXEC.1](../guest-execution-state-research.md) and
[the current MEM contract](../../guest-memory-architecture.md).
CONC.1's detailed concurrency protocols remain proposals; this work does not
convert them into accepted production behavior.

The correction starts from reviewed PR #87 head
`e23a4022a970f33e6359f0d4269a5929565a9be5`, integrated with main at
`bcf919aa1ada8b0bf2d7a351b4733ba2110ad061`. The current-source audit in this section
is
historical to the original baseline; integrating other tracks does not expand
the scalar experiment's admission or production execution scope.

The repository provisions LLVM **23.1.5**. The exact upstream documentation and
Clang atomic lowering were inspected at commit
`392dfff97d29b59d77e5cac6d4b6ef2585fe7117`; immutable source links and blob identities
appear in the [source ledger](semantics.md#1-sources-and-version-boundary).
This matters particularly for mixed-width wording: current LLVM development
documentation must not be substituted for the selected release.

| Inspected owner/source | Current behavior | Assumption that cannot survive unrestricted sharing |
| --- | --- | --- |
| [Managed occurrence](../../../runtime/src/managed_process.cpp), `forge_rt_process_run` / close | RUNNING pins an occurrence; competing run/close is rejected; no lifecycle/address-space mutex spans generated execution. | One managed synchronous execution chain is not a guest-thread scheduler or a general shared-memory protocol. |
| [Core execution](../../../runtime/src/core/process.cpp), `checkManagedInvocation` | Execution identity, primary guest token and the native thread's active invocation must agree. | Native-thread identity cannot substitute for future guest execution admission. |
| [Scalar lowering](../../../compiler/src/lift/memory.cpp), `load`, `store`, `modify` | Ordinary LLVM loads/stores with `Align(1)`; unlocked modification is a separate load and store. | Ordinary racy IR does not preserve the machine-defined observations required by guest sharing. |
| Same source, `atomicExchange` | Existing aligned 64-bit exchange/CMPXCHG uses SC LLVM operations after guest/native alignment checks. | Those forms alone do not establish compatibility with ordinary generated accesses or runtime copies. This task neither expands nor requalifies them. |
| [Checked runtime access](../../../runtime/src/core/guest_memory.cpp), `accessGuest` / `transfer` | Instance-protected validation, realization and `memcpy` transfers; stack-owner restrictions. | A helper's mutex cannot serialize a generated access that does not take it. A byte copy is not automatically compatible with simultaneous scalar atomics. |
| Same source, `forge_rt_resolve_process_scalar` | Resolves through current views/page state, checks the active invocation, and returns a short native borrow after releasing the lock. Write realization is published before the eventual store. | Validity at resolution is not retained authority across concurrent revocation; backing lifetime and guest access permission are different obligations. |
| [MEM address-space contract](../../guest-memory-architecture.md#memory-model) | One address space, backing identities, canonical host byte views, per-view permissions and backing-relative write realization. | Distinct borrowed-external backing IDs do not prove disjoint native bytes. Population classification must cover actual aliases. |
| [Stack lowering](../../../compiler/src/lift/memory.cpp), `stackLocation` and return markers | Byte marks and protected-return metadata accompany ordinary accesses under the synchronous owner model. | Making guest data atomic alone would leave shared metadata and instruction effects unqualified. |
| [Image representation](../../../compiler/src/lift/image_memory.cpp) | Image storage and resolution project one occurrence's backing; some globals have only `Align(1)`. | Physical allocation coincidence does not prove a general natural-alignment, privacy or typed-object-lifetime contract. |
| [Native output](../../../compiler/src/output/executable.cpp) and [module target](../../../compiler/src/lift/lift.cpp) | `default<O2>` with verification, `llc -O0/-O2`, PIC objects and `arm64-apple-macosx11.0.0`; native executable linking through the selected Apple toolchain. | Cross-target code generation supplies lowering evidence, not native execution evidence. |

These are source observations at the baseline. They identify future prerequisites,
not demonstrated defects under today's supported managed restrictions.

## 2. Component and evidence design

**Responsibility:** isolate the guest-memory representation question from
production MEM/EXEC/CPU behavior. The C++/IR fixtures are research inputs, and
the Go command owns capture and validation.

**Why this is separate:** production access already has supported single-chain
semantics. Replacing it would combine representation research, lifetime changes
and guest-thread enablement before their respective evidence exists.

**Data flow:** versioned source snapshots and the pinned toolchain produce
optimized IR, target objects, disassembly and a native research executable.
Its raw observations and exact command receipts enter a validator with a fixed
expected matrix. Source/tool/artifact identities and platform applicability are
checked separately from architecture review.

**Ownership:** each native fixture owns real scalar objects and immutable fixture
access descriptions. Worker-local views borrow those objects until joined.
There is one value per location; neither path copies it into an authoritative
mirror. The checked shim deliberately does not impersonate production
`forge_rt_resolve_process_scalar`, an execution lease or a mutable MEM map.

**Failure behavior:** failed compilation, nonzero execution, timeout, incomplete
observations, missing artifacts, incompatible tool versions and altered sources
cannot yield accepted evidence. Evidence acceptance is not an architectural
`QUALIFIED` assertion. Native applicability is reported independently.

The Go implementation reuses the existing research file-hash helper. Its stricter
typed observation parser is local because the older general harness permits
not-run records and does not establish this experiment's complete matrix.

## 3. Experimental coverage

### Optimization and target lowering

[optimization.ll](fixtures/optimization.ll) supplies seven representation
families across nine scenarios: ordinary, non-atomic volatile, unordered atomic,
monotonic atomic, acquire/release, SC, and volatile SC. The scenarios cover
repeated loads, repeated stores, store/load forwarding, polling, LICM, opaque
helper calls, reconstructed aliases, cross-location ordering, and access after
an authority check.

Additional fixtures compare exposed/inlined and non-inlined volatile-atomic
helpers, independently supplied aliases, and revalidation after a helper call.
No unjustified `noalias`, `dereferenceable`, `invariant.load` or
`syncscope("singlethread")` assertion appears in these inputs.

Both unoptimized and `default<O2>` pipelines are captured, with `llc -O0/-O2`.
The same source is lowered for the production ARM64 Mach-O target and the
capture's native target. Optimized IR and object disassembly are retained.
The ordinary/volatile race candidates are **optimization-only negative controls**;
they are never executed as intentional C++ data races.

[atomic-access.ll](fixtures/atomic-access.ll) supplies the native direct functions
at all four widths and three orders. Every access is atomic and volatile.
A uniform 64-bit value argument/result avoids inventing platform ABI extension
attributes for narrow integers; truncation/zero extension happens inside IR.

### Runtime/direct interoperability and concurrency

[helpers.cpp](fixtures/helpers.cpp) performs checked fixture accesses through
Clang's volatile `__atomic_load_n` / `__atomic_store_n` builtins. This is an
explicit **pinned compiler-extension experiment** over live unsigned integer
objects, not a claim that arbitrary guest bytes can be cast to C++ atomic objects.
Generated helper IR is retained and inspected as part of the evidence.

[native.cpp](fixtures/native.cpp) exercises all four writer/reader combinations:
checked/checked, direct/direct, checked/direct and direct/checked. It covers:

- Sequential transfers and storage identity at each width/order.
- Concurrent complementary scalar patterns to detect torn or invalid values.
- Bounded repeated observation and producer/consumer publication.
- Message passing, store buffering and load buffering with model-specific
  forbidden-outcome checks.
- Negative fixture authority and representation admission conditions.

Litmus rendezvous occurs outside each tested operation pair. Weak-order litmus
payloads use atomic accesses; the separate ordinary-payload publication test
uses a valid release/acquire or SC synchronization relation. The fixture never
uses a relaxed ordinary-payload race to manufacture a weak-memory example.

Barriers/latches constrain test phases, while an external timeout bounds the
whole executable. A finite successful observation does not establish scheduler
fairness, a latency guarantee or complete x64 memory-order correctness.
Nonappearance of a permitted weak outcome is recorded without promoting it to
an architectural prohibition.

### CONC.2a.1 active observation contract

The original atomicity case initialized the scalar to A, released two workers
from a barrier, and accepted A or B for every reader load. It could pass with
only the initial value: **7 of 48 O0 cases and 28 of 48 O2 cases** in the retained
Linux v1 capture observed only A. These records do not prove a lack of overlap,
but do not establish adequate competing-write coverage either. The source,
bundle and readable observations remain unchanged as superseded evidence.

The replacement uses a separate control plane of standard C++ atomics. After
both workers enter the active phase, the writer repeatedly performs **32
complementary pairs** without a rendezvous between tested scalar accesses. It
publishes one
monotonically increasing progress epoch after each completed burst. The reader
brackets **1,024 tested loads** with progress snapshots and retains the two
snapshots and all A/B/invalid counts for every batch, including unqualified
batches. The writer yields after each group of 64 bursts and alternates B/A and
A/B pair order between those groups. The reader yields after 256, 512 and 768
loads inside its batch. These coarse scheduler hints allow progress inside a
reader interval on a host with one execution slot and avoid always presenting A
at writer yield boundaries. Neither worker waits for a pattern or acknowledges
the other's tested access. A scheduler hint adds no peer synchronization or
guarantee of fairness. Control operations are sequentially consistent; tested
accesses retain
the selected width, ordering and checked/direct path.

A reader batch qualifies only when its ending epoch is at least two beyond its
starting epoch. One advance could merely publish a burst whose writes preceded
the opening snapshot. Two advances establish an entire intervening writer burst
inside the reader's observation interval. The validator derives this condition
from the retained snapshots, verifies their monotonicity and operation totals,
and independently sums qualifying observations. It requires both A and B in
qualifying batches and at least the requested observation count. It never
counts initialization, final inspection or a synchronized demonstration as
concurrent coverage.

The burst and batch sizes amortize control overhead; they are not statistical
confidence thresholds. The two-epoch rule has a structural ordering reason.
Both patterns are a necessary coverage condition, not an indivisibility proof.
This establishes interleaved participation during a bounded active interval;
it cannot establish simultaneous execution of particular native instructions,
continuous contention for every load, scheduler fairness or atomicity of every
possible execution. The separate control plane adds ordering around batches,
so this atomicity fixture makes no weak-order litmus claim. The MP/SB/LB fixtures
retain their own operation-pair contracts.

The writer continues until the reader requests termination or a bound is
reached. Each case has a two-second monotonic deadline, a maximum of 1,000,000
writer bursts and 4,096 reader batches, plus the capture's external process
timeout. Slower O0 execution, unequal speeds and temporary starvation can
produce incomplete evidence. There is one attempt, with no automatic retry or
reset that could discard earlier observations. An initial v2 capture exposed
the need for these scheduling opportunities: one O2 case exhausted its reader
budget with unchanged progress inside every batch and only A observed. That
complete failed capture is retained separately. The subsequent capture uses the
corrected source; it is not an automatic retry of the failed experiment.
Partial worker construction is
cancelled behind the construction gate and joined before borrowed owners unwind.

| Recorded evidence | Independent acceptance requirement |
| --- | --- |
| Operation completion | Complete writer bursts and reader batches; scalar counts agree with their recorded sizes. |
| Concurrent participation | Both workers entered the active phase and qualifying reader batches contain the required writer progress. |
| Observation coverage | At least the requested qualifying loads, with both A and B observed in qualifying batches. |
| Semantic violation | No invalid scalar value anywhere, including an unqualified batch; helper failures cannot be hidden by coverage success. |
| Incomplete experiment | Deadline, work-budget or construction failure, missing participation, or insufficient coverage prevents acceptance. |

Observation records and capture metadata both have explicit **v2** schemas.
The v2 validator rejects v1 data, even if an old producer reported `passed`.
Empirical acceptance remains separate from native applicability and the
conditional architectural recommendation.

Admission controls also become individual load/store records. They exercise
unsupported widths, misaligned addresses for widths above one byte, null
addresses, permissions, extent, identity and unsupported ordering. Rejected
loads must preserve their output sentinel; rejected stores must preserve the
complete inspected storage. Misaligned test addresses are formed as byte
pointers and passed only to the guard: the fixture performs no misaligned
typed dereference. These are checks of the research shim, not production MEM
authority or general guest-byte lifetime qualification.

## 4. Observations and their limits

The retained evidence record is authoritative for the exact run identity and
counts. The following observations were established using LLVM 23.1.5:

| Probe | Observed O2 result | Architectural interpretation |
| --- | --- | --- |
| Repeated ordinary and unordered loads, XOR of the two values | Folded to zero with no loads. | These inputs cannot represent two required independently observable guest reads. |
| Repeated ordinary and unordered stores | The overwritten first store disappears. | Indivisibility does not supply event preservation. |
| Ordinary and unordered bounded polling | Reduced to one initial read; the polling loop disappears. | The input contract permits a snapshot where the guest needs repeated observations. |
| Ordinary and unordered loop-invariant reads | Hoisted/combined into a single load and arithmetic. | An optimization observed in a private-memory contract becomes invalid for the intended guest-event contract. |
| Monotonic, acquire/release and nonvolatile SC repeated operations | The sampled O2 pipeline retained the operations. | This is not a contractual guarantee; the pinned atomic guide permits some nonvolatile atomic store elimination. |
| Volatile SC repeated operations and polling | Accesses remain distinct; polling loads remain within the iteration control flow. | This supports the conservative event-preserving candidate within its stated profile. |
| Inlined versus non-inlined volatile SC helper | Two inline loads remain; the opaque comparison retains two calls. | Event semantics survive the sampled body exposure; a function name alone supplies no protection. |
| Aliases, validation and revalidation | Potential aliases remain coherent in the IR; access branches and helper/check ordering remain visible. | Useful compiler evidence, without claiming a production revocation or proof-invalidation protocol. |

The ARM64 object review checks operation width, address, control-flow position
and call/check boundaries alongside instruction ordering. Relaxed scalar accesses
lower to ordinary width-correct loads/stores; acquire and release/SC variants
use corresponding ordered instructions in the sampled backend. Identical native
mnemonics for two IR variants do not make their optimizer contracts equivalent.

The [semantic analysis](semantics.md#7-ordering-litmus-contract) defines permitted
observations separately for the guest, LLVM and ordinary ARM64. In particular,
x64 permits the ordinary store-buffering weak result, while the all-SC
candidate conservatively excludes it. Scalar atomicity alone does not close
the message-passing or load-buffering ordering obligations.

**No general guest-byte backing integration, mixed-width overlap, concurrent
mapping change, vector operation, locked instruction or guest fence is
qualified by these observations.** Native Linux results and ARM64 objects cannot
substitute for execution on macOS ARM64.

## 5. Recommended architectural decisions

All decisions below are proposed for review.

| ID | Recommendation | Condition / consequence |
| --- | --- | --- |
| CONC-S1 | Keep MEM's single authoritative backing and canonical CPU byte view. | Treat atomicity as a coordinated access discipline, without an atomic shadow array. |
| CONC-S2 | Admit only naturally aligned 8/16/32/64-bit, homogeneous, same-range scalar populations in the first direct experiment. | All aliases/actors participate; actual backing alignment and typed-fixture lifetime are established. General guest byte lifetime remains unresolved. |
| CONC-S3 | Use volatile SC LLVM loads/stores as the conservative direct-event candidate. | Default cross-thread scope and truthful alignment; inspect both checked and direct lowering. Weaker orderings and removal of volatile require separate proofs. |
| CONC-S4 | Checked helpers and direct operations may share the candidate when every access uses compatible atomics on the same bytes. | A mutex around only the helper, or a concurrent ordinary `memcpy`, is not an interoperable fallback. |
| CONC-S5 | Retain fully coordinated mediation as CONC.1's semantic reference. | For the bounded all-SC population, the total event order is a conservative refinement. Arbitrary overlap or fallback needs a common protocol or an exclusive episode covering every participant. |
| CONC-S6 | Keep ordinary accesses for proved private or properly synchronized scopes. | Privacy has a duration and all-alias/observer obligations. Volatile alone is rejected for general shared concurrency. |
| CONC-S7 | Keep x64 ordering policy separate from scalar representation. | No blanket acquire/release-to-TSO mapping; fences, locked operations, cross-location composition and feature advertisement remain CPU/CONC work. |
| CONC-S8 | Atomic operations never grant execution or memory authority. | MEM/EXEC retain their owners; direct access needs valid authority through the event, with lifetime retained independently. |
| CONC-S9 | Require compatible runtime/frontend implementation evidence. | The Clang extension result is bounded by compiler, object lifetime, alignment and lock freedom; it is not an ISO C++ portability theorem. |
| CONC-S10 | Gate adoption on native evidence and architectural acceptance. | No candidate becomes QUALIFIED automatically from a validator exit code or a stress test. |

The complete candidate table, including **REJECTED**, **CONDITIONAL** and
**BLOCKED** distinctions, is in [semantics.md](semantics.md#3-candidate-comparison).
No candidate receives a general production **QUALIFIED** label in this task.

### Ownership and extension boundaries

| Track | Obligation retained by that track |
| --- | --- |
| MEM | Address spaces, views, protection, canonical backing, object ownership/retirement and valid access borrows. |
| EXEC | Guest execution admission, transitions, architectural effects and the scope of continuing authority. |
| CPU | Instruction width, fault/partial-effect behavior, unlocked versus locked RMW and guest ordering requests; instruction qualification remains mandatory. |
| CONC | All-participant access discipline, interoperability, event ordering, admission transitions and eventual shared-memory coordination. |
| ARCH | Select guest-specific ordering/width/alignment policy without encoding x64 assumptions into backing ownership. |
| HOST | Establish the particular compiler ABI, native atomic implementation and platform mechanisms; every additional host needs its own applicability evidence. |

An unlocked RMW remains two data events under one instruction authority. A
locked RMW requires an indivisible event and its additional ordering. A data
atomic cannot silently replace the former or justify the latter's instruction
semantics.

## 6. CONC.2b scope and prerequisites

Recommended next task: **CONC.2b — qualify canonical byte storage and
access-population interoperability.**

First complete the missing native CONC.2a capture/review. Then decide explicitly
how runtime access to arbitrary guest-owned bytes is legal under the selected
compiler and lifetime contract; retain the typed-object fixture as bounded
evidence, not the answer for general guest storage.

CONC.2b should define one canonical-byte population and an enforceable transition
between coordinated mediation and direct atomics. Study overlapping widths,
aliases, fallback operations and exclusion of direct competitors without a
second backing copy. Establish the per-event authority relationship with MEM
and EXEC, including an access paused between validation and use. Do not yet
implement guest thread creation, synchronization APIs, general locked lowering
or production authority revocation.

The prerequisites are a reviewed scalar admission profile, exact toolchain/native
evidence, the canonical MEM identity/borrow contracts and EXEC's architectural
effect boundary. Remaining x64 ordering obligations require their own CPU/CONC
qualification before expanding the profile.

## 7. Memory and Resource Safety

Scalar owners are stack-resident fixture objects. Worker access descriptions and
LLVM pointers borrow those objects; the workers join before owners are inspected
normally or destroyed. Each worker owns its diagnostic state, so reporting does
not introduce an incidental data race. Initialization precedes publication.

Thread construction is staged behind a gate so failure to create the second
worker cannot strand the first inside a two-worker phase barrier. Fixture loops
are bounded and the capture command bounds process execution. Timeout or partial
records remain failures. The checked shim rejects invalid permissions, ranges,
identity, width and alignment before issuing an access.

These checks concern research ownership and compiler interoperability. They do
not exercise production guest mappings, native VM reclamation, guest stack
metadata or asynchronous I/O. Sanitizer coverage, if run, is supplementary and
must identify which C++/IR objects were instrumented; it cannot certify the
memory model.

Production source, public ABI, guest feature admission and managed execution
restrictions are unchanged. The focused hosted capture shares the existing
macOS presets allocation and adds no fourth ordinary macOS job.
