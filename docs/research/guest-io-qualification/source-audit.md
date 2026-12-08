# IO.1b current implementation audit

**Audited revision:** `2f27727a35f56a1d9977e38c3af7a4a58bffe594`.
[PR #61](https://github.com/RecastIR/forge/pull/61) was merged into this `main`
revision on December 7, 2026. IO.1a/IO.1a.1 is therefore an available research
input. Its decisions remain proposals under its own status declaration.
All statements below describe inspected code at this revision; future behavior
belongs to the [architecture report](../guest-io-execution-architecture.md).
The adjacent [source inventory](source-audit.json) records Git blob identities
and SHA-256 digests. Existing test assertions are source evidence, not an
execution claim; actual check results are in the qualification README.

## 1. End-to-end guest output path

### ABI and invocation

The shared `ServiceBinding` for `WriteFile` declares a Windows handle, an input
guest address bounded by the byte count, a DWORD count, a four-byte output
address and an opaque `OVERLAPPED` address. It requires a process and changes
last error on failure. The compiler's service-call lowering loads register and
stack arguments using the binding's widths, calls the native adapter and checks
the runtime outcome before exposing the guest return. Callback-capable bindings
also propagate an already published terminal result before handling that return.
The fifth Windows x64 argument remains a guest address; no
native `OVERLAPPED *` is manufactured. [F01], [F02]

`forge_rt_write_file` constructs a stack-owned `ServiceInvocation` containing
the instance, thread, invocation token and a borrowed fault output. The adapter
resolves the current invocation and requires process-owned Windows standard
handles. A nonzero `overlapped` is rejected with `ERROR_NOT_SUPPORTED`; no
production operation is admitted or retained. Neither `ReadFile`, IOCP, APCs,
events nor a general filesystem/socket API is present in the service catalogue.
`GuestBuffer` itself borrows that stack-owned invocation. Saving it in an
asynchronous job would retain neither the invocation nor the fault slot. [F01],
[F03], [F04]

### Validation, resolution and access

For the supported synchronous call, the adapter validates a nonempty input,
requires the output-count pointer, and initializes that complete DWORD through
a checked store **before** looking up the handle. It searches the three
process-owned standard slots, rejects a missing handle, rejects stdin and a
nonwritable captured descriptor, then transfers output. This ordering is current
behavior and a parity constraint for migration; it is not asserted to be the
general validation order of every Windows file API. [F03]

`GuestBuffer` enforces declared extents and overflow-safe guest-address
arithmetic. Core `accessGuest` validates the thread/invocation and managed
native-carrier routing, preflights the full span and performs its checked copy
under the instance mutex. The copy uses the authoritative address-space
allocation/view records and their permissions and stack marks. That mutex
protects a checked copy through its actual byte access; an earlier standalone
validation is not a persistent access grant. The adapter does not expose a
guest pointer to the host write. [F04], [F05]

### Native execution and side effects

`transferOutput` first checks the process's host-signal policy, then copies
guest bytes into a 16 KiB local array in bounded chunks. Pipe chunks are limited
to `PIPE_BUF`. Each checked copy ends before the native write, so the instance
mutex does not span blocking output. Native execution is synchronous on the
calling host thread and can block. The buffer array and descriptor borrow stay
alive until the call returns. There is no operation queue, cancellation token,
dedicated I/O worker or blocked guest-thread state. [F03], [F06]

Darwin `Descriptor::write` uses `writeAll`: positive returns commit a prefix;
zero becomes `EIO`; `EINTR` retries the remaining span; other failures capture
`errno` immediately. Socket output uses `send(..., MSG_NOSIGNAL)` in this
captured-standard-output profile. A duplicate shares file status and offset
with the original open-file description. `outputSignalsSafe` inspects signal
policy and relevant descriptor/process conditions; it does not change the
embedding host's signal dispositions to make output work. [F06]

When transfer returns runtime status `FORGE_RT_OK`, the Win32 adapter publishes
any nonzero transferred count and then returns success or its mapped Windows
failure. If transfer instead reports a checked-memory/runtime failure, the
ordinary count-publication branch is skipped; the earlier zero initialization
is not replaced with partial progress. A failure of the final count store also
remains a runtime/guest-fault outcome, distinct from a Windows API error. None
of those later failures can retract bytes already accepted by the host.
The current managed profile excludes guest mapping mutation by another guest
thread during this synchronous call; it does not promise general transactional
output or future concurrent publication. [F03], [F05], [F07]

## 2. Native owners and teardown

Managed registration inspects the recovered service requirements and constructs
`WindowsProcessState::standardHandles` when needed. `StandardHandles::capture`
duplicates available host descriptors with `F_DUPFD_CLOEXEC`, classifies them
and publishes opaque guest values from a nonrecycling token source plus bit 63.
Unavailable host streams remain unavailable; partial capture is released by
the staged owner's destructor. `Descriptor` is move-only and closes its owned
duplicate. The embedding host retains its original descriptor. This is the
three-slot implementation already audited by IO.1a, not a general handle table
or a qualified general-purpose Windows encoding. [F06], [F07], [F08]

`forge_rt_process_run` changes READY to RUNNING while holding the managed
process mutex, then releases it before guest entry. RUNNING pins the loaded
occurrence semantically: concurrent run/close/destroy are rejected. It does not
serialize every process in the host. `ProcessImage::run` enters the managed
invocation, calls the artifact, retires the invocation, and supplies its tagged
result. For returned/ExitProcess outcomes the outer wrapper drains admitted
CRT streams. Fault paths skip that normal stream drain. Captured descriptors
are released on every terminal path **before** the public EXITED/FAULTED state
and result are delivered to the embedding host. A retained process handle may
therefore observe pipe EOF already. [F07], [F09], [F14]

The internal terminal execution result and the later public process result are
different boundaries. `publishTerminalResult` and `checkPendingExecution`
enforce that no later guest callback or continuation is admitted after the
internal terminal result. Host cleanup may continue without guest execution.
General detached operations would require an explicit change to retirement
coordination; keeping a shared pointer to the process is not that change. [F09],
[F10], [F15]

## 3. Other admitted guest paths

| Path | Invocation, resource and memory | Execution, result and cleanup | Pending-operation assumption |
| --- | --- | --- | --- |
| `GetStdHandle`, startup-info handle fields | Current invocation/process selection; returns existing opaque slot values | No transfer, duplication or retained operation | Return value is not a native owner or permission for an unadmitted family. [F01], [F03], [F08] |
| `fwrite`, `puts`, `vfprintf` and stream flush | `admitOutput` validates pending execution under the instance lock, then borrows process streams/handles; input strings/arrays use checked service reads | Provider-owned FILE state, CRLF conversion and staging; regular-file/pipe subset; native counts translated into CRT item counts, stream flags, errno and Windows last error | Buffers/formatter state and borrowed Windows state are synchronous. Provider acceptance into a buffer is distinct from native transfer. [F11] |
| CRT buffer drain at termination | Process-owned stream buffers and borrowed captured handles | `finish` uses native output after invocation retirement only for the current declared cleanup path; attempted output is not replayed after a partial failure | No arbitrary guest memory or callback may be accessed at this stage; native drain can block. [F07], [F11] |
| `_amsg_exit`/fatal diagnostic | Validated process/provider state, native constant message, borrowed stderr | Writes supported diagnostics, preserves committed prefixes, then supplies the terminal outcome; failure to emit a message does not undo fatal action | No heap-backed deferred message or later callback; descriptor must stay owned during the call. [F12] |
| `Sleep` | Validates live thread/current managed invocation through last-error access | Releases the instance lock and record borrow before `sched_yield`, `nanosleep` or indefinite `pause`; EINTR handling is local to the native mechanism | The live native continuation is the current blocking context. No cancelable guest wait, scheduler or general thread retirement exists. [F10], [F13] |
| Critical sections | Guest-address-keyed Windows state; owner/depth and checked object access | Current bounded noncontended behavior; not an event/HANDLE dispatcher | General contention, pending waits and abandonment are not implemented; CONC owns their future synchronization. [F16] |
| Memory/protection/heap and runtime callback services | Core owns mappings, backing/view records, access and execution; compatibility/provider owns semantics | Checked copies and admitted synchronous callbacks; mappings retire before their owners release storage | Native pointer retention, arbitrary callbacks and same-process concurrent guest access are outside the admitted profile. [F05], [F09], [F15] |

Compiler input-file reads and output publication also own native descriptors,
but are host toolchain work, not guest I/O execution. Their owners are not
silently promoted into runtime I/O infrastructure. [Component boundaries](../../design-guide.md)

## 4. Assumptions that fail when a call can remain pending

| Current justification | What a pending operation must instead establish |
| --- | --- |
| Adapter stack frame holds the invocation, fault record, scratch buffer and output-result pointer | Own native-private operation/result/staging state; never retain pointers to those frame locals |
| RUNNING pins the owner throughout a synchronous call | Retain the original resource independently and bind operation admission before lookup exclusion ends; process completion needs an explicit retirement contract |
| The single guest chain cannot free/remap memory during its own call | A MEM-issued retention/access protocol or isolated staging plus incarnation-checked publication; backing retention alone grants no future guest access |
| The current invocation/native TLS identifies the active guest | Record logical process/thread identity and route future publication/delivery through EXEC; a worker thread must not install a stale TLS token |
| A result is returned directly to the still-live caller | Native terminal state, guest result publication, notification creation/delivery and retirement become separate obligations |
| `errno` can be consumed on the calling native thread immediately | Capture the outcome on the thread that ran the native operation; transport structured counts/errors, never read another worker's later errno |
| Three stable standard slots suffice for resolution | Handle reuse and resource retirement require entry/resource incarnation plus an admitted operation reference; a late integer lookup is unsafe |
| Stream state has one executing guest chain | Provider state and guest buffer publication need explicit CONC synchronization and memory-event ordering; a resource registry lock is insufficient |
| Destructor follows the last supported call | Cancellation acknowledgement may precede native quiescence; resource/buffer release waits for native access to finish, and notification ownership is settled separately |
| Public terminal state follows descriptor retirement | Deferred native work cannot silently change this observable boundary; the new family must reconcile it with EXEC/RTP and the embedding contract |

These are architectural obligations, not newly demonstrated defects in the
currently admitted synchronous profile. Lower-level embedding calls retain
their documented host obligation to stop admission and drain borrowers before
destroying instances or host-lent backing. [F14]

## 5. Existing verification anchors

| Inspected tests | Relevant coverage | Remaining limit |
| --- | --- | --- |
| `runtime_write.cpp`, `runtime_console_process.cpp` | Invalid pointers/handles, partial writes/errors, signal policy, process-isolated capture, terminal descriptor retirement | No production pending operation |
| `runtime_console_process.cpp`, `runtime_process_admission.cpp` | Provider buffering/error/fatal-output behavior, allocation failure and committed output | No provider worker or detached callback |
| `runtime_process.cpp`, `runtime_process_admission.cpp` | Run/close admission, invocation identity, terminal propagation and callback restriction | No general guest concurrency or APC |
| `runtime_memory.cpp`, `runtime_address_space.cpp` | Checked-copy lifetime, mapping/view identity and retirement | No long-lived external I/O retention API |
| `runtime_sleep_adapter.cpp` | Blocking outside instance lock and current invocation rules | No cancelable guest-thread scheduler |
| `test_service_abi.py`, executable differential suites | Lowered argument/result behavior and whole-program output | New reference fixtures here execute native APIs independently of Forge |

[F01]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/include/forge/service_signature.h
[F02]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/compiler/src/lift/lift.cpp
[F03]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/src/compat/win32/console.cpp
[F04]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/include/forge/service_memory.h
[F05]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/src/core/guest_memory.cpp
[F06]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/src/platform/darwin/io.cpp
[F07]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/src/managed_process.cpp
[F08]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/src/compat/win32/standard_handles.cpp
[F09]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/src/core/process.cpp
[F10]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/src/compat/win32/services.cpp
[F11]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/src/compat/crt/standard_streams.cpp
[F12]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/src/compat/crt/fatal.cpp
[F13]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/src/platform/darwin/wait.cpp
[F14]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/docs/runtime-architecture.md
[F15]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/docs/runtime-provider-architecture.md
[F16]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/runtime/src/compat/win32/critical_section.cpp
