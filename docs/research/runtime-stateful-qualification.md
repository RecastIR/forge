# Comparative qualification of reusable stateful runtime components

Follow-up: [RTP.3 — runtime provider architecture](../runtime-provider-architecture.md)
is the canonical specification that consumes these findings. The decision and
observations below remain revision-specific and are not amended by it.

**RTP.2b — bounded research, not production adoption.** Audited `main`:
[`fe170b53061a9e11847d7a3ac0a47d42e629b26b`](https://github.com/RecastIR/forge/commit/fe170b53061a9e11847d7a3ac0a47d42e629b26b),
December 5, 2026. This includes RTP.1 [PR #43](https://github.com/RecastIR/forge/pull/43),
RTP.1a [PR #45](https://github.com/RecastIR/forge/pull/45), and EXEC.2a. RTP.2a is
independent. No production source, service signature, reference expectation or
execution permission is changed.

## Decision and scope

**Reject the candidate as an unrestricted substitute for the observed UCRT
reentry profile; defer production integration even for the narrower documented
table lifecycle. Retain Forge's existing legacy termination owner.** All eight
primary cases agree, but Windows executes registrations made during dispatch in
the current drain, while MinGW and Wine defer them. Two same-table nested cases
fault in the measured Windows runtime and return normally in MinGW and Wine.
These are characterization differences, not newly asserted public API guarantees.

The candidate delegates meaningful registration, growth and detached-batch
policy. Its three source repairs do not supply a guest-memory bridge, admitted
retained callback identity, allocation domain, terminal-result propagation or
provider lifecycle. Forge can retain authoritative memory and execution control
in a coherent composition in principle; this experiment identifies its minimum
obligations but does not qualify such an integration. A successful host port
cannot establish those boundaries.

The selected comparison is the **Windows x64 UCRT table contract**, comprising
`_initialize_onexit_table`, `_register_onexit_function` and
`_execute_onexit_table`, requested through `ucrtbase.dll` and
`api-ms-win-crt-runtime-l1-1-0.dll`. The reference verifies the actual containing
module of each resolved function. MinGW's imports from `msvcrt.dll` supply its
allocator/locking dependencies; they do not make this a legacy MSVCRT table API.
Legacy `_onexit`, `atexit`, `_cexit` and `exit` remain different contracts.

This investigation does not select an entire CRT, grant distribution approval,
introduce a provider framework or authorize packaging a rejected/unqualified
candidate in RTP.2c. The narrow source adaptation is research material. A later
adoption proposal must identify a real consumer, its compatibility profile and
its complete state/allocator/callback closure.

## Evidence and authority

The source pins, original header/import closure and notices remain authoritative
in [RTP.1a provenance](runtime-component-sourcing/provenance-stateful.json).
The [original stateful evidence](runtime-component-sourcing/stateful-evidence.json)
retains the nine RTP.1 and five additional lifecycle scenario groups, v12/v13
update rehearsal, original PE identity and historical sanitizer limitations.
They are not relabeled as fresh Windows or Forge results.

| Record | Responsibility |
| --- | --- |
| [Current source and ownership](runtime-stateful-qualification/ownership.md) | Existing Forge authorities, complete ownership closure, transitions, terminal effects and MEM/EXEC/CONC dependencies |
| [Contract and references](runtime-stateful-qualification/reference-contract.md) | Exact selected runtime/API, documented preconditions, actual loaded module and independent Windows/Wine evidence |
| [Source safety](runtime-stateful-qualification/source-safety.md) | Three concerns, minimal adaptation, arithmetic preconditions and compiler evidence |
| [Callback identities and effects](runtime-stateful-qualification/callback-contract.md) | Exact host function/signature maps, runtime domains, continuation markers and resource obligations |
| [Native reproducer](runtime-stateful-qualification/native-probe.py) | Pinned original/adapted native builds, fault injection, resources, reentry and mutation controls |
| [Reference reproducer](runtime-stateful-qualification/reference.py) | Independent child processes and module/producer/fixture identity; primary cases separated from characterization |
| [Differential comparison](runtime-stateful-qualification/reference-comparison.json) | Exact Windows/Wine comparison and a declared projection against the verbatim native corpus |
| [PE/admission reproducer](runtime-stateful-qualification/pe-probe.py) | Original provider rebuild, a separately identified shim build, PE facts and actual admitted Forge attempts |
| [Reproduction and receipts](runtime-stateful-qualification/README.md) | Commands, environments, stage status, immutable hosted run references and clean replay |

**Observed** identifies an executed experiment; **source-supported** identifies
the inspected revision; **documented** identifies the upstream API; **inference**
is engineering interpretation; **proposed** is a future contract. Every platform
and stage has its own status. Hosted ordinary CI is reported separately from
these opt-in probes.

## Selected contract and representation

Microsoft's table documentation describes internal CRT infrastructure, with
success `0` and negative failure values. Initialization precedes registration or
execution; registration appends a callback; execution clears the table. After
execution, callers must initialize it again before reuse. The data members are
opaque and may change. The primary corpus follows those explicit lifecycle
preconditions; reentry, repeated execution without initialization and terminal
callbacks are separately labeled implementation characterization.
[Microsoft table contract](https://learn.microsoft.com/en-us/cpp/c-runtime-library/execute-onexit-table-initialize-onexit-table-register-onexit-function)

The fixture uses the producer SDK's actual `_onexit_table_t`, records its size
and alignment, and never interprets its fields. It passes exactly typed
`int (__cdecl *)(void)` callbacks returning nonzero integers, recording all
registration/execution results and callback traces. A Windows x64 machine ABI
does not justify calling the same source function through an incompatible C
type in a native ARM64 port.

**Opacity does not eliminate guest storage.** Original compiled callers allocate
storage according to their producer ABI and may take its address. The pinned
MinGW `crtdll.c` consumer uses the APIs without inspecting the individual fields;
this is a bounded positive example, not proof about every original startup
object or other caller. Matching three pointer fields in two headers is not a
storage equivalence proof. A native-private representation
is possible only after establishing that every relevant caller uses an admitted
API bridge and does not depend on raw storage. The bridge must preserve identity,
initialization, error and retirement semantics without a second mutable mirror.
Otherwise canonical guest storage and checked accesses remain authoritative.

The reference inventory distinguishes system MSVCRT, available versioned MSVC
DLLs and UCRT, including absent exports and unavailable installed versions. It
does not infer implementation identity from an import library or header. A
resolved API-set call is identified by its actual function-owning module, export
RVA, module version and SHA-256. The complete reference records carry the OS,
producer, SDK, source, fixture and observation identities.

## Independent reference and native results

The Windows capture used **Windows Server 2022 Datacenter, build 20348.5870**.
Both request routes resolved the three selected functions to
`C:\Windows\System32\ucrtbase.dll`, file version `6.2.20348.5756`, SHA-256
`d06d0a421398fb663c6c49586e09774143460fdb1dce489aa9844846b9398555`.
The fixture verifies each actual containing module and resolved RVA against its
export table. MSVC 19.44.35230, SDK/UCRT headers 10.0.26100.0, `/MT`, `/Od` and
`/O2` identify the producer; dynamic resolution identifies the implementation
under test independently of that static fixture CRT. The [Windows
receipt](runtime-stateful-qualification/windows-reference.json) retains runtime
file version, exact export RVAs, opaque-storage size/alignment and every result.

The separate [Wine receipt](runtime-stateful-qualification/wine-reference.json)
uses the existing pinned Debian reference image and Wine 8.0. Both request routes
resolve to Wine's `ucrtbase.dll`, SHA-256
`bc4fa8aa2bdc0d970355e410c418b4122cc878d231cab379f7bce6da1657e585`.
Wine's reported Windows/file versions do not identify a Microsoft implementation.
No expectation was changed to make these independently measured results agree.

These Windows/Wine calls execute their actual selected UCRT implementations.
They do not execute the experimental MinGW provider DLL. The native corpus
executes the pinned MinGW body through a host-owned adapter; the separate PE
probe qualifies compilation, inspection and existing Forge admission only.
The candidate DLL's Windows/Wine execution is not claimed by these receipts.

Each backend ran **56 fresh children**: two optimization levels × two request
routes × eight primary and six characterization cases. All 32 primary child
runs completed successfully on each backend. Each backend's O0/O2 comparison
agreed, including the Windows faults; an abnormal characterization is retained
as an abnormal outcome, not counted as a conformance pass.

A second clean hosted capture reproduces all 56 child records per backend,
including raw stdout hashes, runtime identities and optimized/baseline fixture
hashes. Windows environment metadata is unchanged. Wine's hosted kernel and
rebuilt container image ID differ; its package, compiler, fixture and runtime
bytes remain the same. These differences are preserved in the separate
[Windows](runtime-stateful-qualification/windows-reference-replay.json) and
[Wine](runtime-stateful-qualification/wine-reference-replay.json) replay records.

| Case or group | Windows UCRT observation | Wine and original/adapted MinGW observation | Meaning |
| --- | --- | --- | --- |
| Eight primary cases | Empty, single, reverse order, duplicates, growth, independent tables, shared callers and explicit reinitialization complete | Same callback/phase/API-result observations | Finite documented-lifecycle agreement; not whole-runtime equivalence |
| Register during dispatch | `4,3,1`, then phase boundary | `4,1`, phase boundary, then `3` in the later execution | Current-drain versus detached-batch policy differs |
| Nested execute, same table | `6,1,7`, then `0xC0000005`; no completion | `6,7,1`, then phase and completion | Characterization mismatch; do not advertise unsupported reentry as safe Windows usage |
| Register then nested execute | `8,3,1,9`, then `0xC0000005`; no completion | `8,3,9,1`, then phase and completion | Characterization mismatch with a new active registration |
| Cross-table registration; nested other table | Normal completion and matching order/phases | Same | Table identity matters; another table is a distinct lifecycle |
| Terminal callback | Process exits with the intended status 37; later callbacks do not run | Wine observes the same process exit; native matched corpus excludes this case | Does not establish Forge native-frame or detached-storage cleanup |

The numeric traces contain callback events. `7`, `9` and `11` are continuation
markers within the respective nested callback, not additional registered
functions. The [callback map](runtime-stateful-qualification/callback-contract.md)
records actual identities, signatures, domains and effects.

The [matched native experiment](runtime-stateful-qualification/native-reference-results.json)
extracts the C case body verbatim from the reference fixture; four native builds
(original/adapted × O0/O2) run its thirteen returning cases. Against each native
variant, Windows matches **32/32 primary and 8/20 nonterminal characterization**
child projections; Wine matches **32/32 and 20/20**. The projection excludes only
Windows `errno`/last-error slots from result events, and excludes the process-exit
case entirely. It retains order, phases, API return values, exit status and
completion. The independent full Windows/Wine comparison retains error slots and
stderr as well. [Comparison rules and results](runtime-stateful-qualification/reference-contract.md)

The broader [native source corpus](runtime-stateful-qualification/source-safety.md)
adds deterministic initial/growth failure, moving reallocation, reentry failure,
ownership, retirement and terminal-signal tests that were **not injected into the
Windows runtime**. Each Linux compiler ran twelve normal source/configuration
builds with eighteen observation records. Clean replays reproduce the ordinary
observations and artifact hashes. GCC ASan/UBSan passes with leak detection
disabled; its leak-enabled attempts fail with an unresolved fatal LSan diagnostic.
The packaged Clang lacks Linux ASan runtime archives. Its separate function-type
trap detects the original invocation and passes the adapted source. Allocation
ledgers ending at zero do not change these sanitizer classifications.

The completed [Darwin capture](runtime-stateful-qualification/darwin-capture.json)
ran on **macOS 26.7.2 ARM64, build 25G332**, using Apple Clang 21.0.0 and an
explicit Xcode 26.6 SDK sysroot. Two clean directories each completed the twelve
ordinary builds, two finite growth-guard cases and seven lifecycle/resource
mutants. The [native receipt](runtime-stateful-qualification/native-darwin.json)
records equal producer inputs, ordinary observations and provider object hashes
across replay. **Native executable hashes differ**; the cause is unproven, and
this is not a bit-reproducible Darwin packaging result.

Darwin ASan/UBSan completes all eighteen observations for both original and
adapted source with leak detection disabled. Both leak-enabled attempts abort
before the corpus with an explicit unsupported-platform diagnostic. Apple Clang
accepts the function-type sanitizer flags but **does not detect the original
invalid invocation**; that negative control retains `expectation_met: false`.
The adapted invocation completes. This detector limitation does not overturn
the C source analysis or the independent Linux Clang trap result.

The separately identified [Darwin PE/Forge probe](runtime-stateful-qualification/pe-darwin.json)
builds and inspects a 2,560-byte LLVM/research-shim DLL with the same three-export,
five-import, two-unwind-entry shape. Each actual export lift fails with
**`ENTRY_DLL`**, exit status 1, and no IR publication. Native linkage and guest
execution remain unrun after that admission barrier. The [context receipt](runtime-stateful-qualification/darwin-context.json)
records the actual CI merge checkout separately from the producing PR head,
along with the Forge executable and LLVM archive hashes. Host-source success
and rejected guest-provider admission remain separate evidence stages.

## Ownership closure and lifecycle

The smallest substitution unit is the entire table family **plus a consistent
allocation, lock, callback and retirement contract**. Three independently bound
functions are insufficient. The detailed [ownership and transition
tables](runtime-stateful-qualification/ownership.md) assign one authority to
every mutable object and outstanding release obligation.

| Authority | Responsibility retained or delegated |
| --- | --- |
| Core address space | Backing, mapping validity, permissions and guest-memory lifetime remain Forge core responsibilities. No provider-private address map is introduced. |
| Windows platform | Guest thread identity, synchronization semantics and platform errors remain compatibility/platform responsibilities. |
| CRT runtime occurrence | Allocator policy, allocation-domain identity, runtime-specific errors and lock namespace must belong to the correct runtime occurrence. |
| Table component | Initialization, append/growth, ordered registrations, active storage and detached-batch policy may be delegated together. |
| Execution owner | Callable admission, ABI marshalling, current invocation and tagged normal/fault/terminal outcomes remain Forge responsibilities. |
| Runtime retirement | Stop new use, wait for admitted users/drains, release owned storage and invalidate handles without opportunistic guest calls. There is no upstream retirement API in this family. |

The lifecycle is a product of **active table state** and **zero or more executing
detached batches**. A single `executing` bit cannot describe callback-created
registrations or nested execution. MinGW detaches the old buffer under its lock,
clears the active fields, releases the lock, invokes the old callbacks in reverse
order, and releases that buffer. Reentry can allocate another active buffer while
the old batch remains live. A nested drain can create another independent release
obligation. This is implementation behavior, not a general extension of the
documented UCRT preconditions.

Failed first allocation leaves the table empty. Failed growth preserves its
original allocation, registration count and order. The instrumentation forces
successful reallocations to move so pointer repair is exercised. Independent
tables may intentionally share a compatible allocator; independent runtime
occurrences retain separate ownership and test error slots. Multiple callers
may legitimately share one table through the same authority. Neither independence
nor sharing follows from implementation-code identity alone.

Reinitializing over a live allocated table can discard its owner in the selected
MinGW source. The positive teardown experiment uses explicit test-owner release;
it is not a newly discovered safe upstream reset/retirement operation. A callback
must not retain a scoped guest-memory borrow, silently free a detached batch or
replace the table's domain while an outer drain still owns it.

### Terminal outcomes and synchronization

Returning cleanup is not complete process termination. `_execute_onexit_table`
does not itself perform every `exit`/`_cexit` action, flush streams or implement
Windows `ExitProcess`. Historical [legacy termination
references](../../tests/differential/fixtures/startup/termination/README.md)
remain context; they are not the modern table oracle.

Current Forge callbacks return tagged outcomes through ordinary native frames.
The unmodified/adapted MinGW loop has no result channel for those tags: a callback
bridge that returns after signaling termination allows the loop to continue.
The host experiment deliberately demonstrates this with a returning terminal
signal and a remaining callback. It neither throws across C frames nor executes
a nonlocal guest transfer. A future bridge must stop dispatch, preserve the
terminal outcome and retire the detached buffer exactly once. This is a concrete
integration requirement; the three source-safety repairs do not solve it.

The candidate's source labels lock value `8` as `_EXIT_LOCK1`. This is its local
name, not a universal Windows or Wine lock identity. Pinned Wine assigns different
names/numbers in its own lock namespace and uses a separate critical section for
the UCRT table. Host instrumentation verifies sequential acquisition/release and
callbacks outside the candidate's lock, but does not qualify actual Windows
lock recursion, allocator lock interactions or contention. Independent runtime
occurrences must not be merged by one global host mutex.

Concurrent guest registration/execution, retirement during another guest thread's
callback, exception unwinding, `longjmp` and abandoned native frames remain
unqualified. Existing managed-execution and publication restrictions stay intact.

## Source adaptation and experimental comparison

The [minimal patch](runtime-stateful-qualification/adaptation.patch) preserves
the original source's identity and notices, records its purpose and date, and
applies to both RTP.1a source pins. It makes only these semantic changes:

1. **Reverse traversal:** test for the beginning before decrementing, avoiding a
   pointer before the first element while preserving reverse dispatch order.
2. **Callback invocation:** convert the stored function pointer back to the exact
   registered `_onexit_t` before calling it. This qualifies truly `int(void)`
   source callbacks; it does not legalize arbitrary `void(void)` or guest VA casts.
3. **Growth:** size elements using their actual function-pointer type and reject
   doubling beyond the representable byte count or pointer-difference bound before
   calling realloc. Existing state is preserved on rejection.

The arithmetic guard assumes a valid, component-owned array with ordered fields;
subtracting arbitrary corrupted or foreign pointers before checking the result
would already be invalid. A guest bridge needs representation/ownership admission
before this native source can run. No integer narrowing occurs in the selected
MinGW `size_t` growth calculation. Guest LLP64/host LP64 coincidences are not
treated as universal ABI equivalence.

The native experiment compares original and adapted source at O0/O2/O3, v12/v13,
with deterministic allocation instrumentation. Small actual allocations with
lowered test-only numeric limits exercise the real overflow-rejection branch;
no enormous or fabricated pointer allocation is attempted. Original and adapted
normal observations agree on the finite corpus. That agreement is distinct from
source-language validity: the Linux Clang function-type trap detects the original
incompatible call and completes with the typed adaptation; Apple Clang's missed
negative control is retained separately.

Seven isolated mutants test incorrect order, lost reentry ownership, lost
registrations after failed growth, missing/duplicate release, wrong detached
owner and merged runtime domains. The ledger rejects duplicate/foreign release
before calling the real allocator. Separate metadata composition controls reject
all six task-required unsafe compositions; they are executed research validators,
not evidence of a production resolver.

Independent review identified a narrower sensitivity gap: the first reentry
mutant loses an allocation as well as registrations, so its detection alone does
not establish detection of leak-free registration loss. An additional matched
corpus mutant frees and discards the new active batch. It returns normally with
two allocations, two releases and zero live allocations/held locks, but loses
callback `3`. The exact semantic comparison detects the missing callback and
completion count. Clean replay reproduces that negative result without changing
the frozen broad source harness or reference fixtures.

The pinned PE rebuild reproduces RTP.1a's SHA-256
`a6d8685f57fb9cca36462e6ec0e36949be600decd9469aba0c7e7fbc9b975599`,
2,560 bytes, three exports, five imports and two unwind entries. It has no TLS or
automatic entry. The retained imports remain `_lock`, `_unlock`, `calloc`,
`realloc`, `free`. Only `calloc` and `free` have current catalogue bindings;
their availability does not establish allocator compatibility. The Darwin
admission probe uses a separately identified LLVM/research-shim PE rebuild and
attempts existing Forge paths without changing DLL admission.

## Comparative decision matrix

The matrix is an engineering assessment grounded in the separately recorded
observations. It is not a numerical maintenance or performance ranking.

| Criterion | A. Existing Forge legacy owner | B. Adapted native component | C. Specialized guest PE | D. Forge-owned table component | E. Hybrid table policy and Forge mechanisms |
| --- | --- | --- | --- | --- | --- |
| Windows semantic fidelity | Legacy contract retained; no UCRT claim | Primary corpus agrees; three UCRT reentry cases differ | Same source policy; no actual guest execution qualification | Could target selected profile; unimplemented | Same policy differences until deliberately changed; unimplemented |
| ABI fidelity | Existing retained-registration representation | Host-owned tables measured; guest/private bridge unqualified | Windows x64 layout retained; image/data identity still required | Exact storage/signature contract still needed | Canonical guest state or explicitly admitted opaque bridge required |
| Allocation ownership | Current process-scoped legacy policy | Native domain complete in harness; no guest allocator admission | Five imports need compatible allocator/lock closure | All allocation policy remains Forge's | CRT policy can delegate to domain-qualified core-backed mechanisms |
| State ownership | One legacy registry | Native active table and detached owners measured | Guest table and batches require authoritative mappings | Forge owns all table/batch state | Upstream policy mutates one authoritative state; no mutable mirror |
| Lifecycle fidelity | Live-stack cleanup, separate contract | Detached batches; no upstream retirement API | Same compiled policy, plus loader lifecycle | Must implement and qualify chosen profile | Explicit release/retirement bridge remains necessary |
| Reentry | Existing bounded legacy dispatch | Native reentry measured; broad Windows match rejected | Guest transitions unqualified | Can follow measured profile; no implementation | Actual tagged guest transition absent; host model only |
| Fault and terminal effects | Existing bounded tagged outcomes | Returning terminal signal wrongly permits later callbacks | Cross-image effects and callback lowering absent | Could use current effect model; unimplemented | Needs stop-and-release handling; no exception/nonlocal shortcut |
| Synchronization | Current managed chain and distinct platform locks | Sequential domain instrumentation; real lock identity unqualified | Imported CRT lock is a dependency, not a platform alias | CRT lock-domain decision remains | Instance-qualified lock service and allocator ordering required |
| Guest memory safety | Existing checked paths | No unchanged source call may receive raw guest pointers | Machine accesses need admitted instrumentation | Checked storage access still required | Existing memory authority retained; callback-spanning borrows prohibited |
| Source safety | Existing production implementation unchanged | Three narrow C concerns repaired under valid-table/type preconditions | Compiled bytes need machine qualification; fresh native C rules are separate | New implementation would need its own proof | Repairs remain, plus all mechanism adapters require review |
| Actual upstream reuse | None for this table API | Append/growth/detach/reverse dispatch retained in host harness | Most table machine implementation retained | None | Could retain table policy while supplying memory/allocation/lock/callback mechanisms |
| Maintainability | Existing tested legacy code | Small patch plus nontrivial ABI/effect bridge | Toolchain/provenance plus loader/import/root qualification | Small algorithm but all policy maintenance retained | Mechanism hooks may approach a rewrite; no measured savings |
| Licensing | Existing Forge terms | Exact upstream, shims, headers and adaptation closure | Incorporated source/import/compiler closure and runtime rights | Forge-authored code plus any copied material | Upstream plus adapter closure; no rights inferred from linkage |
| Near-term feasibility | **Retain for legacy contracts** | **Defer integration; reject unrestricted observed UCRT profile** | **Defer behind foundations and RTP.4a** | **Comparison only; no implementation authorized** | **Architecturally plausible, not integration-qualified** |

B measures a bounded native source port using host-owned state and callbacks.
E separately asks whether the algorithm can consume Forge's admitted storage,
allocation, locking and execution mechanisms. Its minimum needs are five concrete
operations: validate/update authoritative table storage; domain-qualified
allocate/grow/free; enter/leave the selected CRT lock; invoke an admitted callback
and return its execution effect; retire active/detached owners after quiescence.
These requirements are derived from the component, not a generic provider API.

A native-private bridge under B is possible only for a proven API-only caller
closure. E can instead retain canonical guest storage, but adapting direct C
field/array access and dispatch would add work beyond the three safety repairs.
Neither route has an actual native-to-guest execution experiment. If those
adapters must reproduce dispatch and ownership policy extensively, the reuse
benefit may disappear; no measured savings justify choosing E over D today.

## Maintainability and licensing

The existing [provenance record](runtime-component-sourcing/provenance-stateful.json)
already identifies the implementation's public-domain notice, relevant MinGW
headers/import templates under their individual or ZPL-2.1 terms, and LLVM
headers under Apache-2.0 with LLVM exception. The complete closure is not labeled
public domain. The pinned import archive contains import records, not Microsoft's
runtime implementation or its redistribution permission. Its build-from-source
reproducibility gap remains unchanged.

The native probe uses original declaration shims and host test infrastructure;
the PE probe either verifies the previously inventoried header/archive digests or
records its distinct original-shim/generated-import route. The patch introduces
`stdint.h` limits; native experiments supply an identified original limits shim.
A future actual MinGW-header build of the adapted body must add that header's
real transitive closure to its distribution inventory. Windows reference SDK and
static CRT products are only experimental producers; no reference binary, SDK
file, proprietary DLL or implementation bytes are committed or uploaded as a
research deliverable.

The patch applies without fuzz to both v12/v13 sources, extending the existing
update rehearsal only for the new modification. This does not qualify a full
v13 CRT/header/toolchain combination. Future refreshes must recheck callback
types, capacity policy, lock namespace, lifecycle and provider consumer code,
not just whether the patch applies.

Production cost includes source refresh, all adapters, exact build/provenance,
independent Windows/Wine comparisons, fault/terminal tests and distribution
review. Potentially removed ownership is limited to the upstream table algorithm.
Core memory, callable identity, process/platform semantics and compatibility
qualification remain Forge responsibilities. Broader runtime feasibility and
numerical maintenance savings are not inferred.

## Requirements for RTP.3 and the established sequence

The experiment demonstrates these specific requirements:

| Requirement | Evidence and existing authority to preserve |
| --- | --- |
| Runtime occurrence is separate from code/provider identity | Independent domains use identical code; shared callers may use one authoritative table. Preserve `LoadedProcess` and occurrence ownership rather than duplicating process state. |
| Coherent component selection | Initialization/registration/execution must agree on allocator, representation and lifecycle. Existing `ServiceBinding` remains the signature authority. |
| Allocation-domain identity | Realloc/free cannot cross incompatible domains. Core remains the owner of backing/mapping validity; CRT owns policy. |
| Guest-visible versus native-private state | A concrete ABI/caller analysis decides whether opacity permits a bridge. No independent mutable guest/native mirrors. |
| Initialization/retirement | Active and detached owners coexist; retirement requires quiescence and explicit release obligations. No implicit guest callbacks during destruction. |
| Callback signature and effects | Exact source-call type and admitted guest callable identity are distinct. Normal, fault and terminal results need explicit handling. |
| Capability and composition validation | Explicit unavailable providers fail visibly; no silent fallback. Modeled rejection rules remain proposals until a real resolver exists. |
| Separate evidence/provenance/rights | Contract/profile, CRT family/occurrence, implementation, exact artifact, behavioral qualification and distribution status are independent facts. |

Qualified open-source implementations remain the default sourcing route.
RTP.3 must also permit an explicitly supplied alternative to declare the same
contract, occurrence, artifact and capability facts. Explicit selection must
report an unavailable required capability without silently choosing another
provider. Behavioral qualification and distribution permission remain separate
from technical admission and from the user's implementation preference.

The UCRT post-execution initialization rule, exact producer table storage and
MinGW detached policy are component/profile-specific. Ownership identity,
single memory authority and explicit effects generalize. Cross-thread retirement,
exception/nonlocal continuation and broad provider loading remain unverified
future requirements, not implemented architectural features.

The [dependency audit](runtime-stateful-qualification/ownership.md) preserves
**MEM.1b → MEM.2a → MEM.2b → MEM.3 → MEM.4**. MEM.2a owns allocation/backing;
MEM.2b owns unified access/scoped borrows; MEM.3/4 own managed stack capabilities.
Existing EXEC supplies bounded invocation/tagged results; the detached-batch
terminal consumer is newly demonstrated, while general unwinding remains future.
CONC thread/lock identity and retirement remain future work. Multi-image binding,
roots and loader lifecycle remain RTP.4a. No observation reorders those tasks.

### Smallest justified follow-ups

- **RTP.3:** consume the concrete ownership/effect requirements and RTP.2a's
  independent findings; specify the smallest boundary without a second catalogue,
  registry, Blueprint schema or generic lifecycle dispatcher. Recommended:
  **GPT-6.2 Astra, high reasoning**.
- **RTP.2c:** package only a separately accepted candidate. This report supplies
  no production-qualified stateful artifact and does not require packaging this
  deferred component. Recommended when eligible: **GPT-6.2 Sol, high reasoning**.
- **MEM/EXEC:** carry allocation-domain/borrow boundaries and detached resource
  obligations into already planned work; do not add whole CRT or exception work.
- **RTP.4a:** after its existing prerequisites, qualify one actual provider image,
  stable callable/data identities, dependency domains and ordered loader lifetime.
  Recommended: **GPT-6.2 Astra, high reasoning**.
- **RTP.4b:** preserve/compare an original appropriately supplied runtime only
  after the exact loader/callback/platform capabilities and rights are established.
- A later native-table integration proposal is justified only by a concrete
  consumer and a bounded, reviewed terminal/storage bridge. This task does not
  manufacture that implementation work to turn deferral into adoption.

Every follow-up must commit, push and open a focused PR, return the exact head
and validation evidence, and leave the PR unmerged.

## Memory and Resource Safety

All native harness tables, buffers and function pointers are host-owned. No
guest VA is dereferenced or converted into a native callable. Allocation ledgers
identify one domain, preserve original allocations on failed growth, force moves
on successful growth, track simultaneous active/detached batches and check release
before reaching the real allocator. Named callbacks borrow the active test
context; the counters do not replace a successful leak-enabled sanitizer run.

The retirement fixture exercises release of outstanding **active registrations**
without invoking callbacks. Retirement while a detached batch is outstanding is
an analyzed, blocked lifecycle case; no executed teardown experiment qualifies
it. Empty active storage cannot prove that every detached owner has finished.

Lock instrumentation checks ownership at allocation, registration, detach,
invocation and release. It is sequential test instrumentation, not Windows lock
implementation or Forge concurrency qualification. Domain switching in a host
callback is explicit and restored before the outer owner releases its batch.

Windows/Wine reference children own their SDK tables and hold loaded modules
live through calls. They record opaque-storage size/alignment, function-owning
module identity and typed callbacks; they neither inspect opaque fields nor
inject allocation failures into Microsoft's runtime. A terminal `ExitProcess`
characterization observes process exit and skipped later callbacks, not native
resource cleanup inside Forge.

Production mapping owners, invocation state, registration records, existing
termination behavior and all gates remain unchanged. Unsupported guest callbacks,
borrowed pointers across reentry, terminal cleanup bridges, multi-image lifetime,
concurrent users and actual exception/nonlocal transfers remain unqualified.
Exact instrumented components and sanitizer attempts are retained in the receipts.

## Verification and publication

The [reproduction record](runtime-stateful-qualification/README.md) records clean
replays, per-platform observations, source/artifact identities, negative controls,
local prerequisite limits and hosted receipts. Ordinary hosted CI remains a
separate production regression check and does not automatically repeat the new
opt-in research coverage. Publication identity and final-head check status are
recorded in the PR and completion report.
