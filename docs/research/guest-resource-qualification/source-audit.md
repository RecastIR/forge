# IO.1a current-source ownership and lifecycle audit

## Baseline and evidence status

**Audited revision:** [`9f19919e39b1c236339aaa8182a42477f34cd2a6`](https://github.com/RecastIR/forge/commit/9f19919e39b1c236339aaa8182a42477f34cd2a6), the `main` revision fetched for IO.1a on December 7, 2026. It contains MEM.2a.1 and MEM.2a.2. This is a fresh source audit, even though the task's preliminary audit names the same revision. Repository-relative source links below describe this baseline; subsequent source changes require an applicability check.

**Current** means directly inspected implementation. **Accepted target** means a contract already adopted by its owning architecture document. **Proposed** means an IO.1a research recommendation awaiting review. **Deferred** means no current implementation is claimed. Existing test cases below were inspected, not executed as part of this audit; the qualification report separately records runs and environments.

Scope includes every runtime file requested by IO.1a, their lifecycle callers, the service catalogue, applicable test sources, and the design, program, runtime, MEM, EXEC, CONC, RTP and ARCH documents. Production behavior, public APIs and accepted contracts are unchanged by this audit.

## 1. Current owners and borrowers

| Responsibility | Current authoritative owner | Borrowers and lifetime | Source evidence |
| --- | --- | --- | --- |
| Public managed-process state | `forge_rt_process`: lifecycle mutex, state and `unique_ptr<LoadedProcess>` | A run borrows the occurrence while the process is `RUNNING`; close rejects that state. The caller must still obey native handle lifetime obligations. | [Managed composition][S1] |
| Loaded process occurrence | One stable `LoadedProcess`, containing `WindowsProcessState` and `ProcessImage` | Core borrows the Windows state and execution view only after all initialization succeeds. Moving the `unique_ptr` does not move their storage. | [Managed composition][S1], [instance][S2] |
| Process/thread/invocation identity | Core instance, thread table, token issuer and invocation routing | Native thread-local routing identifies the current invocation; it does not own a thread or process. The managed primary token is checked at service admission. | [Core lifecycle][S3], [registration][S4], [process execution][S5] |
| Standard slots and guest values | `WindowsProcessState::standardHandles`, an optional three-slot `StandardHandles` | Console services, CRT stream services, fatal CRT output and startup metadata consume values or scoped borrows. No general handle table exists. | [Standard slots][S6], [capture][S7], [Windows state][S8] |
| Captured native fd | One move-only `darwin::Descriptor` per available standard slot | `get()` lends the integer; write functions borrow the descriptor. A duplicate survives the embedding host's subsequent redirection or closure of its original descriptor. | [Descriptor contract][S9], [native I/O][S10] |
| Win32 handle-result semantics | Console adapters | `GetStdHandle` selects a slot; `WriteFile` validates its supported buffer/handle mode and translates native errors. | [Console services][S11] |
| CRT stream identity and buffers | One occurrence's `CrtStandardStreams`: three legacy `FILE` records, stdin bytes, optional output buffers and mapping descriptors | CRT borrows standard slots for physical output; core address-space records borrow CRT-owned storage. There is no second native fd owner in `FILE`. | [Stream representation][S12], [stream services][S13] |
| Guest allocations, backings and views | One `AddressSpace` in the core instance | Records borrow descriptors, bytes, claim words and active stack/thread records. Accessors return views invalidated by mutation. | [Address space][S14], [instance][S2] |
| Critical-section state | Windows state map keyed by guest storage address | Each record holds guest-thread owner and recursion depth. Services validate guest storage and manipulate the map under the instance lock. | [Critical sections][S15], [Windows state][S8] |
| Native waiting | Darwin's yield, sleep and indefinite-wait functions | Only synchronous caller suspension is implemented; no waitable guest object or retained operation is created. | [Win32 services][S16], [native waits][S17] |
| Guest/native service signatures | Shared `ServiceBinding` catalogue | Compiler lowering, process resource selection and typed service-buffer adapters consume the same definitions. | [Catalogue][S18], [checked buffers][S19] |

The dependency direction is already useful: managed composition owns and connects core and Windows state; compatibility code consumes core services and native mechanisms; Darwin does not interpret a guest handle, CRT occurrence or Windows access mask. Core stores only a forward-declared pointer to Windows state. [Design guide][D1], [runtime ownership matrix][D2]

### Standard-stream capture is owned duplication, not borrowing

`Descriptor::capture(source, owner)` calls `fcntl(source, F_DUPFD_CLOEXEC, 3)`, retries `EINTR`, immediately places the duplicate in a local RAII owner, then inspects it with `fstat` and `F_GETFL`. Success moves it into `owner`; failure preserves the caller's existing `owner` and destroys any newly acquired duplicate. The embedding host keeps its original fd in either case. A moved-from `Descriptor` carries `-1` and does not close the transferred fd. [S9], [S10]

Capture maps `EBADF` to unavailable, resource exhaustion to a separate classification, and other native failures to host configuration failure. A low `RLIMIT_NOFILE` can make `F_DUPFD_CLOEXEC` return `EINVAL`; the wrapper classifies the documented minimum-fd/soft-limit case as resource exhaustion. `StandardHandles` destroys captured slots in stdin/stdout/stderr order, including partial initialization. [S7], [S10]

The duplicate is a distinct close obligation, not isolated underlying state. The implementation deliberately inspects, rather than changes, `F_GETNOSIGPIPE`, and leaves host signal dispositions alone. Output through the duplicate necessarily affects the underlying stream and file position. This existing ownership boundary does not promise that independent owners can mutate shared status flags without coordinating. [S10]

### Reusable native mechanism and current specialization

The move-only close owner, immediate ownership after duplication, structured acquisition status and error preservation are reusable foundations. `StreamKind`, write chunking, signal-policy checks, `writeSome` and the pipe-capacity inspection are current synchronous-output responsibilities. The constructor is private and capture is the only public acquisition path; opening, accepting, receiving or adopting a newly created resource is not implemented. Non-fd resources need their own native owners rather than being encoded as dummy descriptors. [S9], [S10]

Destruction calls `close` once when the fd is nonnegative and discards its result. That is the current nonthrowing safety cleanup, not a guest-visible `CloseHandle`, `closesocket`, flush or durability contract. A future API that exposes a close/flush failure needs an explicit finish operation and an API-specific consumed/not-consumed outcome; this audit does not select a retry rule. [S10], [C++ ownership guide][D3]

## 2. Guest handles and identity domains

**Current encoding.** Every successfully captured slot requests `issueToken()`, then issues `(1ULL << 63) | generation`. Generation zero and values at or above `(1ULL << 63) - 1` fail before wrap or emission of `UINT64_MAX`. `issueToken` is a host-global monotonically advancing atomic issuer, also used for threads, invocations and occurrence-style identities; it never recycles a token and returns zero at exhaustion. The guest handles therefore happen to be globally distinct at this implementation, while lookup authority is still the current process's three slots. A shared issuer does not make its consumers the same identity domain. [S3], [S7]

**Current lookup.** `GetStdHandle` recognizes the DWORD selectors -10, -11 and -12. An unavailable stream returns zero; an invalid selector returns `UINT64_MAX` and Windows error 6. `WriteFile` searches the current process's array for the full 64-bit value, rejects zero or an absent match, and denies stdin or a nonwritable captured fd. It does not use the value as a native pointer or native fd. Foreign-process values fail because they are absent from this occurrence's array. [S11]

There are no entry generation/slot fields, handle attributes, granted-access mask, pseudo-handle resolver, duplicate/inherit/close operation, native-to-guest resource import API, SOCKET table or general CRT integer-fd table. Native `accessMode()` only describes the captured fd's open mode; it is not a Windows granted-access mask. The service catalogue admits the existing console operations, not these missing operations. [S6], [S8], [S9], [S18]

The following distinctions are required when interpreting existing state:

| Domain | Present representation and limitation |
| --- | --- |
| Managed process occurrence | Stable owned aggregate and instance; not a Windows process HANDLE or PID. |
| Guest thread/invocation | Separate core tokens and thread records; an invocation is temporary execution admission, not thread lifetime. |
| Guest standard handle | Opaque integer associated with a slot and one descriptor; no independent general object identity yet. |
| Native fd | Borrowed integer from the native owner; numerical reuse does not preserve owner or stream identity. |
| Underlying native open state | Implicit in the native kernel's descriptor relationship, not explicitly modeled by Forge. Two different descriptors can refer to shared open state. |
| Filesystem object | No runtime filesystem-object identity or open/share registry exists. |
| Allocation/backing | `AllocationId` and `BackingId` are separately issued within one address space. Neither is a handle or filesystem identity. |
| CRT stream | Guest address of a legacy `FILE` entry in one occurrence's mapping; its `file` field is 0/1/2 or -2, not a direct native fd authority. |
| Pending operation | No representation; all current output and wait adapters are synchronous. |

MEM.2a.2 expressly permits distinct backing records to borrow overlapping native byte ranges. Distinct `BackingId` values are therefore not a general non-alias proof. Published `View` records identify ranges over a backing; the address space remains authoritative for their accessibility and retirement. [S14], [MEM architecture][D4]

**ARCH implication (Proposed handoff).** Preserve the present x64 encoding during existing-consumer migration. Do not truncate its bit-63 tag into a future x86 handle or shrink internal identities to guest pointer width. Guest ABI encoding, internal identity and host representation require separate responsibilities before a second guest is admitted. Exact future encoding and guest-visible reuse remain unresolved; current never-reuse is an implementation property, not an investigated Windows-wide semantic requirement. [ARCH.1][D8]

## 3. Publication, rollback and retirement

### Registration transaction

The current order in `LoadedProcess::initialize` is significant:

1. Prepare the process image, private backing and core primary thread, and publish the image's address-space records.
2. Inspect executable/subsystem facts and recovered service imports to select required Windows and CRT state.
3. Prepare startup strings when requested and capture standard handles only for identified consumers.
4. Initialize parameters/CRT data and their mappings; initialize CRT standard streams when their consumers require them.
5. Reserve imported-function identity addresses and validate/stage IAT writes; reserve capacity for later primary-stack publication.
6. Install the two core borrows, then move the completed candidate into the public process and change `CREATED` to `READY`.

The process mutex protects lifecycle publication. A failure destroys the local candidate and leaves the public process `CREATED`, allowing retry. `LoadedProcess::~LoadedProcess` calls `image.retire()` while all occurrence-owned descriptors, bytes and claim words are still alive. Retirement removes the address-space records, clears threads and drops the Windows/execution borrows before member destruction releases the storage. This is an existing composition pattern worth reusing for resource acquisition/publication. [S1], [S5], [S8], [S14]

Capture is import-driven. Merely binding a function's IAT address does not acquire that service's resources. Metadata-driven capture for richer startup inputs is explicitly deferred in the runtime architecture; IO.1a must not silently expand the launcher contract. [S1], [D2]

### Running and terminal paths

| Path | Current behavior | Implication for resource research |
| --- | --- | --- |
| Accepted run | Under lifecycle mutex, select the owned occurrence and set `RUNNING`; release the mutex before entering guest code. | The occurrence pin survives release of the mutex. |
| Invocation entry | Under instance mutex, validate managed/host mode and guest token; atomically publish image/stack admission, then install invocation state and native routing. | A failed admission activates no invocation and publishes no partial stack. |
| Nested callback | Borrow the current managed invocation; swap/restore callback-routing TLS and execute without the instance lock. | A retained callback registration is not permission to enter guest code later. |
| Normal return / `ExitProcess` | Retire invocation/active stack, then finish supported CRT standard output, then reset standard handles. | Buffered CRT output and native descriptor retirement are distinct cleanup phases. |
| Guest fault / unsupported / native runtime failure | Retire the admitted invocation through the outer path and reset standard handles; skip normal CRT stream finishing. | Mandatory native cleanup does not require normal guest cleanup. Earlier committed output remains committed. |
| CRT finish failure | Convert outcome to `RUNTIME_FAILURE`, then still reset standard handles. | Safety retirement must not disappear when optional finish fails. |
| Terminal publication | Set `EXITED` or `FAULTED` and copy the result only after standard descriptors are released. | The host can observe pipe EOF while retaining a live process handle for diagnostics. |
| Explicit host close | Refuse `RUNNING` with `BUSY`; otherwise retire/destroy the loaded occurrence and set `CLOSED`. Repeated close succeeds. | Close is not asynchronous cancellation or operation draining. |
| Public destroy | Close first, delete the public process only after successful close. | Native host use/destroy races still require host quiescence. |

Source: [managed lifecycle][S1], [core invocation][S4], [execution and terminal result][S5], [callback routing][S2], [CRT finish][S13]. The result and occurrence's backing may survive a run until close. Neither survival grants permission to rerun a terminal process, access a retired mapping or resume a faulted invocation. [EXEC.1][D5], [EXEC.2a][D6]

## 4. Why present borrows are safe, and their exact limits

The restriction is **one active managed execution chain per process occurrence**, not one managed process across the host. Independent occurrences can run concurrently with distinct writable backing; the native thread-local invocation token routes each chain. The lower-level host runtime has different admission rules and caller obligations. It is not constrained by a universal one-token-per-instance execution lock. [S1]–[S5], [CONC audit][D7]

Console and CRT output borrow descriptor/Windows state beyond the instance-lock scope. Their current safety argument is the live managed invocation, `RUNNING` occurrence pin, no supported guest close/replacement operation, no concurrent guest thread within that occurrence, and synchronous completion before the outer run retires descriptors. CRT source comments explicitly state this dependency. Neither the process mutex nor the instance mutex spans native output. [S11], [S13]

`GuestBuffer` is an adapter-scoped borrow of `ServiceInvocation`, including its fault slot. Every transfer calls checked core access with the captured invocation token; the typed extent describes a permitted adapter operation, not a durable memory lease. Output copies guest bytes into owned local staging storage before native writes. It is invalid to save a `GuestBuffer` for asynchronous completion merely because a resource object remains live. [S11], [S13], [S19]

`Sleep` checks the current thread/invocation, then waits with no instance lock or borrowed thread record. This is a useful lock boundary, not a wait-object architecture. A resource table mutex would similarly protect lookup/publication metadata only; introducing close, asynchronous users or concurrent guest execution requires an additional proof that the resolved resource survives use, and separate synchronization for mutable object state. These are **Proposed** resource handoffs, not currently implemented retained-reference machinery. [S16], [S17], [D5], [D7]

The source demonstrates no safe same-process race between handle close and use because there is no guest close API to race. It also does not qualify file-position concurrency, cancellation, handle replacement, shared cross-process resources or asynchronous completion. A new API cannot rely on today's absence of these operations after adding them.

### Counterexample to a universal handle abstraction

Critical sections are guest-address-keyed state, not handle-table entries. Initialization preflights the guest output, checks limits and inserts the state before committing guest writes. Enter supports recursion by the recorded guest-thread owner; another owner produces `CRITICAL_SECTION_CONTENTION`. Delete refuses an owned record. This is deliberately not a native blocking mutex, kernel mutex object, general waitable object or abandonment implementation. The tests model a foreign owner without admitting a second managed thread and separately run isolated occurrences concurrently. A common resource contract must not erase these distinctions. [S8], [S15], [critical-section tests][T4]

## 5. Integration boundaries to preserve

| Owning architecture | Source/accepted contract | IO.1a consequence and remaining dependency |
| --- | --- | --- |
| MEM | One `AddressSpace` owns allocation/backing/view records. MEM.2a.1/2 are current; page-state/accounting/failure-sweep work remains planned. Storage owner and current access authority differ. | A mapping object may retain a storage relationship but must not create a second VA/permission registry. File-backed sharing, external operation pins and surviving views need their own MEM consumer; no speculative MEM.2a expansion is required. [S14], [D4] |
| EXEC | Current managed completion is terminal; prior effects survive later failure. Synchronous callbacks borrow the existing invocation. EXEC.1's broader materialization/context proposals are not current APIs. | Resource retention must not retain implicit callback admission or resurrect a terminal thread. IO.1b needs a separately admitted completion path and explicit buffer identity. [D5], [D6] |
| CONC | Current instance locks protect registries/copies, not all generated execution. Accepted MEM authority/lifetime requirements persist; detailed leases, event protocol and scheduler mechanisms remain proposals. | Establish resource metadata ownership and a retain-before-unlock contract when a concrete consumer needs it. No global resource lock, concurrent guest thread or wait engine follows merely from this report. [D7] |
| RTP | A1–A11 are accepted direction; the provider decision register also contains proposals. Current Windows state contains one native legacy-MSVCRT occurrence, its errno, buffers and cleanup state. | Keep Win32/native resource lifetime separate from provider descriptors/`FILE` state. Split CRT occurrence storage only for a second occurrence; implement conversion/transfer APIs against a selected runtime profile. Never copy UCRT results into the legacy-MSVCRT contract without qualification. [S8], [S12], [S13], [D9] |
| ARCH | Wide internal identity does not determine guest pointer/handle field width or host representation. Explicit guest-profile identity is needed before admitting another architecture. | Keep current public ABI and standard handles unchanged. Delay an x86 encoding decision until that consumer; avoid exposing the current bit-63 encoding as a universal handle format. [S18], [D8] |
| Design/runtime | Core owns execution/memory; compatibility owns guest semantics; host backend owns native mechanisms; composition owns teardown order. | New handle lookup belongs with platform compatibility, not a Windows-aware Darwin backend or a second execution/memory owner. [D1], [D2] |

## 6. Inspected regression evidence and limitations

The named test functions are source evidence. Their presence does not certify that they passed in this investigation or on a particular OS. `runtime_contract` contains the principal resource tests; `runtime_process_admission` and `runtime_sleep_adapter` are separate CTest targets. [Test registration][T0]

| Source / checks | What the assertions actually cover | Limits |
| --- | --- | --- |
| [Native write tests][T1]: `checkDescriptorOwnership`, `checkWrites`, `checkPartialCount` | Duplicate ownership and move, invalid capture preserving an existing owner, close-on-exec, original host fd surviving owner destruction, interrupted/partial/error writes and accurate committed-prefix count. | Not general fd adoption, guest duplication, asynchronous retention or file sharing. |
| [Native write tests][T1]: `checkPipeInspectionBudget` (`__APPLE__`) | Kqueue exhaustion before large nonblocking output, error classification, retry and descriptor cleanup. | Darwin-only branch; a Linux pass cannot qualify it. |
| [Console process tests][T2]: `checkRedirection`, `checkHandles` | Registration-time capture remains connected to its original target after host redirection; process handles differ; foreign/numeric fd values fail; unavailable stdin and invalid selector behavior; host stdout remains usable. | Does not establish Windows HANDLE encoding/reuse or general handle types. |
| [Console process tests][T2]: `checkCaptureCleanup`, five `completions` | Descriptor retirement on close, returned, process-exit, execution-fault, unsupported and runtime-failure outcomes; pipe EOF before public process destruction. | The invalid-backing variant is an early image-preparation failure at this baseline; see the coverage correction below. |
| [Console process tests][T2]: `checkRegistrationRetry`, `checkCaptureExhaustion`, `checkNoDescriptorBudget` | Malformed CRT environment and later IAT failure release captures; process remains retryable; partial fd capture rolls back; resource-free artifacts do not consume the fd budget. | Not exhaustive allocation-failure injection at every future handle-manager publication step. |
| [Console process tests][T2]: `checkNativeCaptureFailure` (`__APPLE__`) | A duplicated native semaphore descriptor that fails inspection is released; registration classification and retry. | Darwin-only fixture and narrowly chosen resource; not a universal non-fd API. |
| [Console process tests][T2]: `checkPipePolicy`, `checkClosedSocket`, `checkFileSizePolicy` | Preserve host signal dispositions/flags; broken-output/error paths and socket `MSG_NOSIGNAL` behavior. | Capturing a host socket as stdout is not Winsock implementation or `closesocket` qualification. |
| [Console process tests][T2]: `checkStreamIdentity`, `checkStreamWriteRetries`, `checkStreamTermination` | Legacy `FILE` identity, output retry/short-transfer behavior and terminal stream finishing. | No general CRT fd conversions, `_dup`, `_close`, `fdopen` or `fclose` support. |
| [Process tests][T3]: `checkRegistration`, `checkIsolation`, `checkExitProcess`, `checkTerminationRegistry`, `checkFaultCleanup` | Lifecycle transitions, independent process isolation, callback/terminal propagation, error outcomes, close and no rerun. | Not same-process concurrent guest threads or asynchronous process cancellation. |
| [Critical-section tests][T4] | Recursion, ownership, invalid guest storage, limits, callback restrictions, foreign native-thread refusal, isolated occurrences and cleanup. | Modeled foreign ownership is not a blocking contention test. |
| [Address-space tests][T5] | Distinct allocation/backing identity, removal/reuse, idempotence, classified ownership, alias views, alignment, exhaustion and managed storage relationships. | Does not implement file-backed shared storage or pending-operation access after unmap. |
| [Allocation/admission tests][T6]: `checkStreamAllocation`, `failCriticalSectionAllocation`, `checkAdmission` | Injected allocation failure leaves no CRT buffer records/output prefix or critical-section state/guest writes; later retry succeeds. Managed primary-stack publication uses reserved capacity with allocation disabled. | These are existing specific consumers, not an exhaustive future resource-manager failure sweep. |

**Coverage correction.** `checkCaptureCleanup(true)` comments that invalid image backing is rejected "after capture". The current initializer calls `image.prepare()` before capturing descriptors, and that backing index fails there. Do not use that variant as evidence of late descriptor rollback. The actual late-failure coverage is `checkRegistrationRetry`: malformed CRT environment fails after capture, and overlapping IAT slots fail after capture and mapping setup. This audit records the mismatch without changing an unrelated test. [S1], [T2]

## 7. Audit conclusion

Current code already provides a sound structural starting point under its admitted synchronous execution model: stable occurrence ownership, staged registration, owned native duplicates, checked guest buffers, explicit cleanup before terminal publication and a single memory authority. This is a source-based ownership argument supported by the named test assertions, not a fresh native qualification result.

The missing common resource contracts are narrow and identifiable: separate handle entry/object/native ownership, handle-specific authority, type-correct operation/closure, retained users when lookup can outlive table membership, and shutdown admission/draining when operations can outlive a call. Existing standard handles can be the first consumer. Critical sections and CRT `FILE` objects show why sharing lifetime rules does not justify one universal representation. The main IO.1a decision ledger owns recommendations and adoption status; this audit adds no independent accepted architecture.

[S1]: ../../../runtime/src/managed_process.cpp
[S2]: ../../../runtime/src/core/instance.h
[S3]: ../../../runtime/src/core/runtime.cpp
[S4]: ../../../runtime/src/core/registration.cpp
[S5]: ../../../runtime/src/core/process.cpp
[S6]: ../../../runtime/src/compat/win32/standard_handles.h
[S7]: ../../../runtime/src/compat/win32/standard_handles.cpp
[S8]: ../../../runtime/src/compat/process_state.h
[S9]: ../../../runtime/src/platform/darwin/io.h
[S10]: ../../../runtime/src/platform/darwin/io.cpp
[S11]: ../../../runtime/src/compat/win32/console.cpp
[S12]: ../../../runtime/src/compat/crt/standard_streams.h
[S13]: ../../../runtime/src/compat/crt/standard_streams.cpp
[S14]: ../../../runtime/src/core/address_space.h
[S15]: ../../../runtime/src/compat/win32/critical_section.cpp
[S16]: ../../../runtime/src/compat/win32/services.cpp
[S17]: ../../../runtime/src/platform/darwin/wait.cpp
[S18]: ../../../runtime/include/forge/service_signature.h
[S19]: ../../../runtime/include/forge/service_memory.h
[D1]: ../../design-guide.md
[D2]: ../../runtime-architecture.md
[D3]: ../../cpp-style.md#ownership-and-borrowed-storage
[D4]: ../../guest-memory-architecture.md
[D5]: ../guest-execution-state-research.md
[D6]: ../managed-fault-effect-qualification.md
[D7]: ../concurrent-guest-execution-research.md
[D8]: ../guest-architecture-extensibility.md
[D9]: ../../runtime-provider-architecture.md
[T0]: ../../../tests/CMakeLists.txt
[T1]: ../../../tests/unit/runtime_write.cpp
[T2]: ../../../tests/unit/runtime_console_process.cpp
[T3]: ../../../tests/unit/runtime_process.cpp
[T4]: ../../../tests/unit/runtime_critical_section.cpp
[T5]: ../../../tests/unit/runtime_address_space.cpp
[T6]: ../../../tests/unit/runtime_process_admission.cpp
