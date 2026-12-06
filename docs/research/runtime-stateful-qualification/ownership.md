# Stateful ownership and current Forge boundaries

Supporting [RTP.2b](../runtime-stateful-qualification.md). This is a source audit
and a proposed integration contract, not a runtime implementation. The audited
revision is `fe170b53061a9e11847d7a3ac0a47d42e629b26b`; inspected files and their
SHA-256 identities are recorded in [current-source-audit.json](current-source-audit.json).
That record references the authoritative RTP.1a component and provenance receipts
instead of reproducing their inventory.

## Current-source reconciliation

PR #43 (`11f12a049d34cc0cc1fdca556bdd47ca418baeb3`) and PR #45 (the audited
revision) add research, fixtures and evidence. They change no production runtime
or compiler files. PR #42 (`0f5c345`) qualifies existing managed fault/effect
behavior through tests; it implements no new callback, exception, memory or
provider mechanism. The [EXEC.2a report](../managed-fault-effect-qualification.md)
does not qualify nested callback terminal behavior as a new experiment.

The existing [catalogue audit](../runtime-provider-bootstrap/audit_catalogue.py)
still finds **43 bindings**, 22 for `kernel32.dll` and 21 for `msvcrt.dll`.
For the five imports of RTP.1a's selected component, `calloc` and `free` have
catalogue entries; `realloc`, `_lock` and `_unlock` do not. None of the three
onexit-table entry points has a binding. These are name/implementation facts,
not qualification of a shared allocator or CRT domain.

| Responsibility | Current authoritative representation | Reusable boundary and limitation |
| --- | --- | --- |
| Managed occurrence | `forge_rt_process` owns one stable `LoadedProcess`, containing `ProcessImage` and `WindowsProcessState`. | Stage registration then transfer its owner only after success. `READY -> RUNNING` pins one execution; run/close while running returns `BUSY`. This is a process occurrence, not a general collection of CRT occurrences. [Composition](../../../runtime/src/managed_process.cpp) |
| Address space and backing | `forge_rt_instance::reservations`, `HeapBlock`, `ProcessImage::backings`, stable descriptors and claim words. | Core owns publication, access and removal. A provider must not create a parallel guest-VA map. General allocation IDs/backing objects remain MEM.2a. [Core records](../../../runtime/src/core/instance.h), [heap](../../../runtime/src/core/heap.cpp) |
| Current CRT policy/state | `WindowsProcessState::termination`, `crtErrno`, `heapUsage`, optional CRT parameters/streams. | Keep legacy state authoritative. One current errno cell serves the supported primary thread. No independent CRT-instance ID, private UCRT state or allocation-domain selector exists. [State](../../../runtime/src/compat/process_state.h) |
| Current allocation policy | `forge_rt_msvcrt_calloc`, `malloc`, `free`; core `allocateHeapBlock`/`freeHeapBlock`. | CRT supplies a 64 MiB budget and 256-byte allocation charge, null/ENOMEM behavior and size policy. Core owns backing and its registration. `free` removes the reservation before destroying bytes. No `realloc` service exists. An equal import name does not establish the provider's required allocation policy. [Policy](../../../runtime/src/compat/crt/process_heap.cpp) |
| Signatures and bindings | `forge::win64::ServiceBinding` and the single `services` array. | Reuse guest ABI types, pointer extents, last-error behavior, process requirement and callback/control classifications. Extend this authority only for a concrete consumer; do not add a second catalogue. [Catalogue](../../../runtime/include/forge/service_signature.h) |
| Invocation/thread identity | `Thread`, nonrecycled tokens, `executingInvocation`, `callbackInvocation`. | Native TLS routes the current synchronous activation; it does not replace guest thread or CRT-instance identity. A callback borrows the current invocation and restores prior routing. [Records and dispatch](../../../runtime/src/core/instance.h), [admission](../../../runtime/src/core/registration.cpp) |
| Retained callable identity | Compiler `TerminationRegistration`, proved same-image target, registration instruction/wrapper origin, generated dispatcher; runtime stores `{site, target}` guest values. | Registration and dispatch match both origin and live VA. No guest VA becomes a callable native pointer. This proof is specific to existing `_onexit` sites; it does not admit arbitrary table callbacks or cross-image targets. [Recovery](../../../compiler/src/lift/recovery.cpp), [retained callback contract](../../program-architecture.md#retained-termination-callbacks) |
| Guest callback frames | `emitInitializerThunk`, checked return marker/home-area ceiling, saved nonvolatile expectations, tagged result. | Existing no-argument dispatch can ignore a guest result at the machine boundary, but this does not make incompatible native C function types safe. No arbitrary native-to-guest function-pointer bridge exists. [Thunk](../../../compiler/src/lift/execution_context.cpp) |
| Guest memory access | Checked `ServiceInvocation`/`GuestBuffer`, copied scalar reads, core validation/copies; instruction-scoped scalar resolution. | `_initterm` completes each checked slot read before dispatch. No qualified provider borrow spans a callback. General scoped borrows and unified access remain MEM.2b. [Buffers](../../../runtime/include/forge/service_memory.h), [initializer](../../../runtime/src/compat/crt/initterm.cpp), [resolver](../../../runtime/src/core/guest_memory.cpp) |
| Synchronization | Instance mapping mutex; process lifecycle mutex; per-process Win32 `CriticalSection` guest owner/depth records. | These have different purposes. Win32 critical sections support bounded same-owner recursion and reject contention; they do not implement the CRT `_lock(8)` domain. Neither process nor mapping mutex spans guest execution. [Win32 implementation](../../../runtime/src/compat/win32/critical_section.cpp) |
| Terminal outcome | `forge_rt_execution::result`, `publishTerminalResult`, generated propagation, `ProcessImage::run`. | Fault/exit stops the guest through ordinary native returns. No host longjmp, guest exception dispatch, native-frame abandonment or resumable context is qualified. [Core execution](../../../runtime/src/core/process.cpp), [EXEC](../guest-execution-state-research.md#7-cleanup-and-continuation-admission) |
| Retirement | `LoadedProcess` destruction first calls `ProcessImage::retire`; process close rejects `RUNNING`. | Clear reservations/thread records and drop borrows while storage still lives, then destroy owners. Destruction releases registrations without invoking guest code. Detached-batch integration would require its own retirement owner; it is absent today. [Retirement](../../../runtime/src/core/process.cpp) |

`validateEntry` rejects `module.dll` with `ENTRY_DLL`. PE inspection and a
three-export component build therefore do not establish provider execution.
Current import binding is catalogue binding for one recovered image, not a
general loader with exports, forwarders, attach/rollback/detach and cross-image
call roots. A single-image fixture, if admitted, would qualify only that compiled
body and its admitted call sites. [Entry gate](../../../compiler/src/lift/recovery.cpp),
[failure identity](../../../compiler/src/diagnostics.def),
[publication contract](../../design-guide.md#compiler-and-runtime)

## Smallest coherent substitution unit

**Derived finding:** the three entry points must be selected together with the
table's allocation, lock, callback and retirement contracts. Selection by symbol
alone cannot establish a coherent component. The component can own its table
algorithm without owning the process's guest address space.

| Responsibility | Authority in a possible integration | Obligation |
| --- | --- | --- |
| Table storage identity and lifetime | The caller's ABI storage within the existing guest address space; the table API owns valid mutation rules. | Preserve the guest allocation/incarnation and the selected ABI. A private native representation is allowed only after proving a bridge compatible with every admitted consumer; similar pointer fields are insufficient. |
| Initialization | Selected table component. | Establish empty state before use. Initialization is not a destructor and cannot discard an owned live array. |
| Registration and order | Selected table component. | Admit the callback identity first; append only after any required allocation succeeds. Preserve prior entries on failed growth. |
| Allocator policy | One explicit CRT/allocation domain. | `calloc`, `realloc`, `free` share ownership and error semantics. Core still owns guest backing/publication. Domain compatibility must be established, not inferred from a shared process or matching names. |
| Active array | Table's owning runtime occurrence, through one authoritative table. | One mutable registration state. A mirrored guest/native pointer triplet cannot independently own the same array. |
| Detached batch | The active execution frame or an explicitly retained drain owner within the same runtime occurrence. | Detach transfers the old array's release obligation. Reentrant registration creates a distinct active array; it never transfers or duplicates the detached owner. |
| Synchronization | Selected CRT instance's lock domain, implemented through admitted platform mechanisms. | Preserve lock identity/scope and required recursion semantics; record lock order relative to allocator/core locks. Do not reuse a global host mutex for unrelated CRT instances. |
| Guest callback invocation | Existing execution authority plus a specifically admitted target/signature/effect contract. | Carry guest VA, origin, runtime occurrence and current invocation; release memory borrows/low-level locks before dispatch. Validate pending execution afterwards. |
| Error state | The selected CRT instance and guest thread, with Win32 last error separately owned. | Host libc errno and native TLS are not automatically guest error state. Carry only documented or observed effects; test injection is not a Windows ENOMEM observation. |
| Terminal outcomes | Existing EXEC result owner; table adapter releases or transfers its own resources. | Preserve the first terminal result and stop later callbacks. Do not turn termination into a normal callback return and then continue the source loop. |
| Retirement | Runtime occurrence/lifecycle owner, coordinated with core. | Close admission, drain native owners, remove guest access before freeing bytes; do not run guest handlers merely because the host destroys an instance. |

The native hybrid route would still need bounded interfaces for (1) validating
and updating authoritative table storage; (2) domain-qualified allocate/grow/free
with rollback; (3) CRT lock enter/leave; (4) admitted callback delivery with a
tagged outcome; and (5) releasing active and detached arrays at retirement.
These are demonstrated requirements, **not proposed generic API declarations**.
Existing core, catalogue and callback representations should supply the common
authority. The upstream file supplies no general bridge for these interfaces.

## Candidate lifecycle model

This model describes the pinned MinGW implementation. It does not assert that
every transition is required by the Microsoft API or implemented identically by
the selected Windows binary. The primary documented lifecycle is
**initialize -> register zero or more callbacks -> execute -> initialize before
reuse**. Callback registration/reentry, null callbacks, repeated execute without
reinitializing and initialization during dispatch are implementation
characterization unless separately admitted by the selected compatibility
profile. [Prior source evidence](../runtime-component-sourcing/stateful.md)

The important state is a product: an **active table** (`uninitialized`, `empty`,
`registered`, or `post-execute`) and **zero or more nested detached batches**.
`empty` cannot imply that the runtime occurrence has no outstanding resources:
one or more batches may still be executing. Each batch owns an array and a
remaining reverse cursor. This is an explanatory model, not a new registry.

| Transition | Preconditions and state change | Resources and lock | Callback, failure and authority rule |
| --- | --- | --- | --- |
| First initialization | Valid caller-owned table storage, exclusive lifecycle access, no live array to discard. Set all fields null. | No allocation; source takes no lock. | Null table returns `-1` in source. For guest integration, validate writable ABI storage before mutation. |
| Empty-table registration | Initialized active table and admitted callback. Allocate 32 entries, set begin/cursor/end, append callback. | `calloc` under source CRT lock 8. Table takes ownership only of successful allocation. | Initial allocation failure unlocks and returns `-1`; no callback added. No Windows errno claim follows from host injection. |
| Registration with spare capacity | Valid existing state and matching allocation domain. Append; advance cursor. | Same CRT lock; no allocation. | Duplicates are separate registrations. Null is stored and later skipped by this source; that is characterization. |
| Growth | Cursor equals end; old array valid and owned. Compute admitted capacity, grow, then publish all fields and append. | Same CRT lock; allocator may move bytes. | Source publishes new fields only after successful realloc. Failure returns `-1`, preserves old allocation and entries, and unlocks. Overflow-safe capacity calculation belongs to the adaptation decision. |
| Execution preparation | Initialized, valid table. Capture begin/cursor and reset active fields. | CRT lock protects detachment and reset. Old active array becomes this batch's exclusive release obligation; unlock before any callback. | No guest callback or borrowed memory pointer may cross the locked preparation step. The source dereferences a null table; no null-execute guarantee is asserted. |
| Empty execution | Captured begin is null. | No batch allocation to release; lock already released. | Return `0`. Public preconditions still require reinitialization before reuse. |
| Execute one callback | Detached batch and valid remaining cursor; select newest slot. | Batch remains alive. No source CRT lock held. | Null slots skipped; nonnull callbacks invoked in reverse registration order. Guest adapter must establish a fresh admitted execution transition, not reinterpret the bits as a host function address. |
| Register during execution | Characterization: source active table is already empty or contains newer registrations. | Registration owns a new or existing active array while old batch remains live. | New entries are absent from the outer detached batch. Failure preserves that batch. This behavior is not a legacy live-stack replacement. |
| Nested execute of same table | Characterization: operate on currently active state, independently of ancestor batch. | Capture a new batch or return empty; each depth releases only its own captured array. | Inner callbacks precede the rest of the outer batch. No ancestor cursor is shared or reset. |
| Register/execute another table | Other table initialized and explicitly bound to the intended runtime domain. | Other table's active/detached resources are independent; the CRT lock/allocator may legitimately be shared only for a shared domain. | Cross-table registration does not make the tables the same runtime occurrence or transfer ownership. |
| Normal batch completion | Every applicable callback returned normally. | Free captured begin exactly once through its allocating domain; no source CRT lock is held at final free. | Return `0`; active reentrant registrations survive for their own later execution. No full process exit or stream flush is implied. |
| Reinitialize | First use or documented reuse after completion, with no live active array to discard. | No allocation/free and no lock in source. An ancestor detached batch, if present in a characterization case, retains its owner. | Initializing over live active registrations loses their pointer; treat it as rejected usage, not a leak-free reset API. Concurrent initialization is unqualified. |
| Terminal callback/fault | Integration-only transition: admitted callback produces an EXEC terminal result. | Adapter must release/transfer its detached owner and any temporary storage exactly once; active registrations remain with occurrence retirement. | Original source has no outcome check: a native bridge returning normally would let it continue. A checked effect-aware exit path is an adoption prerequisite. Simulated terminal outcomes do not qualify actual guest transfer. |
| Runtime retirement | No admitted execution/drain may still access the occurrence; current Forge close rejects running work. | Retire guest mappings/borrows before backing; release active/detached native-owned resources once. | This table family provides no discard/retire operation. Teardown must not call `_execute_onexit_table` merely to free an array if guest callbacks are no longer admissible. |

Exceptions, host signals, `longjmp`, abandoned native frames and asynchronous
teardown do not fit this qualified lifecycle. They remain blocked. A later
unwind contract would have to enumerate both detached owners and every crossed
lock/borrow/routing obligation. Current `noexcept` dispatch and ordinary returns
cannot be treated as an exception bridge. [EXEC transition/cleanup model](../guest-execution-state-research.md#7-cleanup-and-continuation-admission)

## Existing Forge baseline versus detached batches

`TerminationRegistry` contains `{site, target}` values in a bounded vector.
`cleanup` pops before dispatch, consumes newly appended entries from the live
stack, shares a 4,096-dispatch budget across nested cleanup, permits at most 16
active nonempty cleanup levels, and stops at a tagged terminal result. Its depth
and completion bookkeeping executes on ordinary native return; no mutex or
vector element borrow spans dispatch. Registration failure preserves prior
entries and sets legacy errno/last-error values. [Implementation](../../../runtime/src/compat/crt/termination.cpp)

Historical independent Windows and Wine references already demonstrate that
these lifecycle policies matter: for a legacy callback B registering C, Windows
produced `BCAAM` while pinned Wine produced `BAAMC`. For a nested cleanup followed
by B's later D output, their traces also differed. These observations are about
legacy `msvcrt.dll` cleanup, **not a modern table oracle**, and are retained at
their original [reference record](../../../tests/differential/fixtures/startup/termination/README.md).
RTP.2b must not adjust that baseline to match a table candidate.

## Synchronization and instance composition

The pinned file names numeric lock 8 `_EXIT_LOCK1`. Registration holds it across
allocation/growth/append; execution holds it only while reading/resetting the
active table. Callbacks and final batch free execute after unlock. Initialization
does not acquire it. The three-operation algorithm therefore does not itself
nested-acquire this lock during a callback; the external CRT's lock recursion,
thread identity and allocator lock ordering remain part of the dependency
contract. The source does not qualify an arbitrary mutex replacement. [Pinned source](https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-crt/misc/onexit_table.c)

The name is local to that MinGW file: pinned Wine 8's
[`mtdll.h`](https://github.com/wine-mirror/wine/blob/6677c044abb711f423fadfb61f2c9a37da6ff686/dlls/msvcrt/mtdll.h)
assigns numeric 8 to `_CONIO_LOCK` and 13 to `_EXIT_LOCK1`. Its
[`lock.c`](https://github.com/wine-mirror/wine/blob/6677c044abb711f423fadfb61f2c9a37da6ff686/dlls/msvcrt/lock.c)
uses a static lock table backed by recursive Windows critical sections, while
its UCRT table functions use a separate `MSVCRT_onexit_cs` in
[`exit.c`](https://github.com/wine-mirror/wine/blob/6677c044abb711f423fadfb61f2c9a37da6ff686/dlls/msvcrt/exit.c).
Consequently neither the local macro name nor the number establishes the same
lock identity across providers. The actual Windows `_lock(8)` domain and any
interaction with other CRT operations remain unqualified here. Recursive
critical-section behavior is source evidence about Wine, not a measured Windows
lock result or permission to merge independent runtime instances.

Two tables using the same provider code may legitimately share the **same** CRT
lock/allocator domain while maintaining independent callback sequences. That
differs from two runtime occurrences, whose table state, allocations, error
state, lifecycle and retirement must be independently attributable even if the
implementation bytes match. Same-instance callers must converge on one
authoritative table. Neither code identity nor a global host mutex proves the
required instance relationship.

Future concurrent registration, concurrent execute, contention and cross-thread
callback/retirement require the CONC guest-thread, authority and lifecycle
contracts. Source-level locking is not Forge concurrency qualification; host
multithreaded tests would remain provider characterization. The present
single-managed-execution restriction remains sufficient for this investigation.

## Proposed composition rejection rules

There is no production provider resolver in this revision. These rules are
research requirements; a test double can exercise them without executing unsafe
composition. A future validator must reject before mutation or guest entry:

| Proposed invalid composition | Reason and valid alternative |
| --- | --- |
| MinGW registration, Forge legacy drain | Different storage, callable evidence and reentry policy. Choose one complete table family for its selected contract; retain legacy cleanup separately. |
| Allocation in domain A, grow/free in incompatible B | Release authority and error policy disagree. Sharing requires an explicit proven common allocation domain or qualified transfer contract. |
| Two providers mutate one table | Competing authoritative owners and irreconcilable lifecycle. Multiple callers may share one selected provider/instance instead. |
| Callback VA without admitted callable identity | Address bits do not prove target, signature, origin, image lifetime or execution effects. Require the existing compiler/execution authority extended for this exact consumer. |
| Host pointer triplet copied into guest table | Width/layout similarity does not make host addresses valid guest values or preserve opaque ABI behavior. Require a qualified bridge or canonical guest storage. |
| Explicit provider requires unavailable capability | Silent fallback changes the chosen runtime/contract. Report the missing allocator, lock, callback, loader or storage capability with no substitution. |
| Instance retired with a live detached batch | Empty active table does not mean quiescent owner. Complete/defer retirement until the batch owner has released its obligation. |
| Callers claim distinct instances but alias one mutable table | Instance isolation is false. Either declare legitimate sharing or reject the inconsistent ownership claim. |

The original [metadata validator](composition-validator.py) executes the bounded
composition subset described below over structured fixtures. Retirement with a
live detached batch remains analyzed only. Its [receipt](composition-results.json)
contains every input, expected classification and observed classification.
Positive fixtures cover shared-instance callers, independent tables with a
compatible allocation domain, and independent runtime occurrences using the
same implementation. Negative fixtures cover the six mandatory cases above
plus reallocation-domain mismatch, a host-pointer mirror, error-state/storage
conflation and wrong-instance callback identity. Positive capability sets are
explicitly hypothetical; acceptance by this test double is not Forge admission.
The model permits no cross-domain ownership transfer and proves neither complete
ABI compatibility nor rejection by a production provider resolver.

```sh
python3 docs/research/runtime-stateful-qualification/composition-validator.py \
  --output build/tmp/rtp2b-composition-replay.json
cmp docs/research/runtime-stateful-qualification/composition-results.json \
  build/tmp/rtp2b-composition-replay.json
```

## Dependency classification for RTP.3

| Requirement | Status at audited main | Smallest implication and owner |
| --- | --- | --- |
| Current checked memory, core reservation ownership, managed run admission | **Already implemented**, bounded | Preserve these as authority; no competing map. |
| Allocation/backing identities, transactional state and budget | **Already planned: MEM.2a** | Attach CRT allocation policy to core-owned backing without making the table provider a VM owner. |
| Unified access and scoped borrows | **Already planned: MEM.2b** | Provider operations must acquire current access, end ordinary borrows before callbacks and validate again afterwards. No broadened source-pointer permission follows from scalar resolution. |
| Stack geometry, guard growth and native recursion budget | **Already planned: MEM.3** | Preserve callback frame protection; no need to require a large stack merely for host harnesses. |
| Stack-balanced recovery and original startup verification | **Already planned: MEM.4** | May admit more compiled startup/provider bodies; does not supply a loader or callback registration proof by itself. |
| Tagged normal/terminal callback outcomes | **Already implemented for bounded existing callbacks; newly demonstrated consumer** | Add exact table callback/effect admission only in separately reviewed work. The upstream loop needs terminal-aware release/control. EXEC owns transitions, table component owns its batch. |
| General nonlocal cleanup, exception dispatch and resumption | **Future capability** | Remain blocked; no requirement to implement them for a returning-only qualification profile. |
| CRT occurrence/allocation-domain identity and shared-instance relation | **Newly demonstrated requirement** | RTP.3 records coherent ownership distinct from implementation/artifact identity. Do not repurpose a process handle as a universal CRT-instance ID. |
| Host-private versus canonical guest table storage | **Newly demonstrated contract-specific requirement** | Qualify the exact caller ABI and direct-access closure before choosing a bridge. |
| `realloc`, selected CRT lock and allocator error semantics | **Future capability with a concrete consumer** | Missing catalogue names are only the first barrier. Coherent allocator/lock behavior needs explicit qualification; no general allocator is implemented here. |
| Guest-thread identity, contention and retirement protocol | **Already planned/future: CONC.3/4/5** | Preserve one managed chain now. Concurrency enablement follows MEM.4 and the named CONC gates. |
| Cross-image callable/data identity, loader initialization and teardown | **Future capability: RTP.4a after RTP.3/foundations** | Current DLL gate remains. Original-provider preservation is RTP.4b after required capabilities and rights. |
| Reproducible provider artifact | **Follow-up conditional on candidate acceptance: RTP.2c** | Package only an accepted profile; source fixes alone do not justify packaging a semantic mismatch. |
| Borrow optimization or cross-image specialization | **Optional optimization** | Only after semantic/ownership qualification; no bearing on current adoption decision. |

RTP.3 should preserve separate required guest contract, compatibility profile,
CRT family and occurrence, provider implementation, artifact/configuration,
behavioral evidence and distribution status. Table-family coherence,
allocation-domain identity, callback effects, teardown obligations and explicit
selection failure are demonstrated by this component. Exact table layout and
post-execute preconditions are CRT-contract-specific. General exception,
concurrency and multi-image designs remain unverified future requirements.
Nothing here changes the MEM.1b -> MEM.2a -> MEM.2b -> MEM.3 -> MEM.4 order.

## Memory and Resource Safety

This audit changes no executable production behavior. It traces core-owned
backing, compatibility-owned policy/state and execution-owned dispatch as
separate authorities. The candidate creates a distinct detached allocation
owner before callbacks, so active-table emptiness cannot authorize retirement.
Failed growth must leave the old owner/registrations intact. Borrowed guest
bytes and low-level locks must not survive a callback. A tagged terminal result
must stop iteration while discharging native release obligations; ordinary
host unwinding or a C cast is not a solution. Current teardown is quiescent and
releases mappings before bytes; it does not execute guest destructors. These
are source-supported findings and integration requirements, not sanitizer or
guest-provider execution results. Experimental coverage and its limitations
belong to the linked RTP.2b receipts.
