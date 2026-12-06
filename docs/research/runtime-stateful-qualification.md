# Comparative qualification of reusable stateful runtime components

**RTP.2b — bounded research, not production adoption.** Audited `main`:
[`fe170b53061a9e11847d7a3ac0a47d42e629b26b`](https://github.com/RecastIR/forge/commit/fe170b53061a9e11847d7a3ac0a47d42e629b26b),
December 5, 2026. This includes RTP.1 [PR #43](https://github.com/RecastIR/forge/pull/43),
RTP.1a [PR #45](https://github.com/RecastIR/forge/pull/45), and EXEC.2a. RTP.2a is
independent. No production source, service signature, reference expectation or
execution permission is changed.

## Decision and scope

**Defer production integration of the MinGW onexit-table family. Retain Forge's
existing legacy termination owner.** The candidate demonstrates meaningful reuse
of registration, growth and detached-batch policy, but its source repairs do not
supply a guest-memory bridge, admitted retained callback identity, allocation
domain, terminal-result propagation or provider lifecycle. A successful host
port cannot establish those boundaries.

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
| [Native reproducer](runtime-stateful-qualification/native-probe.py) | Pinned original/adapted native builds, fault injection, resources, reentry and mutation controls |
| [Reference reproducer](runtime-stateful-qualification/reference.py) | Independent child processes and module/producer/fixture identity; primary cases separated from characterization |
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
source-language validity: a function-type trap experiment detects the original
incompatible call and completes with the typed adaptation.

Seven isolated mutants test incorrect order, lost reentry registration, lost
registrations after failed growth, missing/duplicate release, wrong detached
owner and merged runtime domains. The ledger rejects duplicate/foreign release
before calling the real allocator. Separate metadata composition controls reject
all six task-required unsafe compositions; they are executed research validators,
not evidence of a production resolver.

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

| Criterion | A. Existing Forge legacy owner | B/E. Adapted native source with Forge mechanisms | C. Specialized guest PE | D. Forge-owned table component |
| --- | --- | --- | --- | --- |
| Exact Windows table fidelity | Different contract; no UCRT equivalence claim | Primary/reference comparison plus explicit characterization limits; not production-qualified | Same upstream policy; compiled machine behavior needs actual guest qualification | Could target the measured contract; no implementation or qualification here |
| ABI/storage | Existing legacy registration representation | Needs admitted opaque bridge or canonical guest-storage access; typed callback adapter | Retains Windows source layout but requires image-qualified table/data identity | Needs the same ABI decision and checked accesses |
| Allocation/state | Existing process-scoped legacy owner | One CRT domain for active and detached arrays; current names alone insufficient | Five dependency imports must resolve to one compatible domain | Forge retains all policy and release obligations |
| Lifecycle/reentry | Live stack; retained separately | Detached batches; source repairs preserve this policy | Detached compiled body; no automatic provider entry/TLS | Explicit policy must follow the selected profile |
| Fault/terminal effects | Bounded tagged outcomes already implemented | Missing stop-and-release terminal bridge; exceptions/nonlocal transfer deferred | Requires admitted cross-image callbacks and terminal lowering | Can use existing effect model, but is unimplemented for this API |
| Synchronization | Current managed execution; bounded existing mechanisms | Instance-qualified lock/allocator ordering required; no global conflation | Imported lock identity and implementation remain dependencies | Explicit CRT lock-domain mapping still required |
| Memory/source safety | Existing checked paths | Narrow C defects repaired for declared preconditions; guest borrow safety unqualified | Host C UB is not retroactively assigned to compiled bytes; machine accesses still require admission | Must independently establish arithmetic/lifetime correctness |
| Actual reuse | No upstream table policy | Registration, growth and detached-batch algorithm retained; significant bridge remains | Most table machine implementation retained | None of the stateful algorithm is delegated |
| Maintenance | Retain tested legacy code | Small patch plus adapters, qualification and update review | Build/provenance plus loader/import/callback qualification | Small algorithm, but complete lifecycle maintenance remains Forge's |
| Licensing | Existing Forge terms | Exact upstream/adaptation/header closure | Exact source plus incorporated import/compiler records and dependency implementations | Forge-authored code plus any actual copied material |
| Near-term disposition | **Retain for legacy contracts** | **Defer integration; keep source evidence** | **Defer behind existing foundations and RTP.4a** | **Comparison only; no new implementation task justified** |

Route E is the concrete composition of B, rather than a newly invented generic
provider architecture: upstream owns table policy; Forge supplies only the
specific admitted storage, allocation, locking and callback operations required
by this component. If those adapters must reimplement dispatch and ownership
policy extensively, the reuse benefit may disappear. No measured savings justify
choosing it over D today.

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
