# Windows I/O contract investigation

This is supporting research for [IO.1b](../guest-io-execution-architecture.md),
not a production API contract or a claim that Forge implements the APIs below.
The [source inventory](windows-sources.json) pins 23 Microsoft documentation
files and three Wine implementation files, with their revisions, paths and
content identities. Microsoft documentation defines the public contracts;
Wine supplies comparative implementation evidence only. Native qualification
status belongs to the [qualification record](README.md).

## Execution, admission and effects

| Mode | Documented distinction | Proposed architectural consequence |
| --- | --- | --- |
| Synchronous handle | `ReadFile`/`WriteFile` return after that request completes. The caller may block; an asynchronous handle can also block in parts of submission. | A scoped operation record is sufficient if no native borrow or notification obligation survives the call. Blocking admission must still be coordinated with EXEC. [ReadFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-readfile), [WriteFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-writefile) |
| Synchronous nonblocking pipe | `PIPE_NOWAIT` changes empty-read/full-write behavior. Empty reads return `ERROR_NO_DATA`; a byte-pipe write can complete with a short transfer. | An immediate result with no pending execution is different from an overlapped pending request. Do not implement one by relabeling the other. [Pipe modes](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-type-read-and-wait-modes) |
| Overlapped, immediate | The initiating call can return a terminal result immediately. | Terminal execution can coexist with an outstanding notification obligation. |
| Overlapped, pending | `FALSE` plus `ERROR_IO_PENDING` is an admitted asynchronous operation, not a submission failure. | The record, native buffers and operation metadata must outlive the initiating call. [Pipe execution](https://learn.microsoft.com/en-us/windows/win32/ipc/synchronous-and-overlapped-input-and-output) |
| Rejection before admission | A known validation/access rejection need not create a pending operation. IO-O09 examines denied write access on the read-only server endpoint. | Roll back private preparation, while preserving required guest-visible output/error effects. The fixture does not classify every immediate failure. |
| Partial transfer or error after effects | A message-mode pipe read can consume part of a message and return `ERROR_MORE_DATA`. Nonblocking byte-pipe writes can be short. | Preserve committed effects and actual byte counts. A Boolean result alone cannot determine admission, rollback or notification obligations. Message-mode warning/IOCP combinations require a separate native profile. [Pipe modes](https://learn.microsoft.com/en-us/windows/win32/ipc/named-pipe-type-read-and-wait-modes) |

For FS.1, synchronous files need checked resource admission, scoped MEM access,
native error capture, accurate partial effects and terminal cleanup. They do
not require an APC dispatcher, IOCP implementation or universal pending-operation
registry. That is an architectural recommendation, not an inference that
blocking is harmless. NET.1 must independently qualify its socket-family
nonblocking, shutdown and cancellation rules.

## Completion is a set of obligations

The relevant events are native terminal outcome, guest result publication,
notification creation, notification delivery and final retirement. Some happen
within one call; others require separate actors. A proposed operation record
must preserve their distinctions without imposing one universal total order.

| Carrier | Public contract | Consequence for retained state |
| --- | --- | --- |
| Explicit event | A pending request resets its event and signals completion. Prefer a separate manual-reset event for each operation; an auto-reset event can be consumed by an intervening wait. | Event identity cannot replace operation identity. A signaled event does not itself carry the operation's result. [OVERLAPPED](https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ns-minwinbase-overlapped) |
| Result query | `GetOverlappedResult(..., FALSE)` reports `ERROR_IO_INCOMPLETE` while pending; `TRUE` may wait. | A query does not own the underlying operation. Failure to wait is not cancellation. [GetOverlappedResult](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-getoverlappedresult) |
| Timed/alertable result query | `GetOverlappedResultEx` distinguishes incomplete, timeout and alertable interruption (`WAIT_IO_COMPLETION`). Another APC can run during an alertable wait. | Timeout/interruption does not settle the I/O. Reentrant guest delivery needs EXEC admission separately from the caller's wait. [GetOverlappedResultEx](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-getoverlappedresultex) |
| IOCP | The port returns the completion key, `OVERLAPPED` identity and transferred count. A failed completed operation can dequeue a non-null operation pointer while `GetQueuedCompletionStatus` returns false; a timeout has a null pointer and undefined count/key outputs. | Do not use the dequeue Boolean as the presence of an operation. Preserve carrier-owned metadata until disposition. [GetQueuedCompletionStatus](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-getqueuedcompletionstatus) |
| `ReadFileEx` / `WriteFileEx` | Completion routines run on the initiating thread only when it enters an alertable wait. `hEvent` is ignored for these APIs. Successful submission can still have a warning; `WriteFileEx` forbids an IOCP-associated handle. | Native completion is distinct from callback execution. Callback state requires separate ownership and thread-incarnation/EXEC checks. [ReadFileEx](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-readfileex), [WriteFileEx](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-writefileex), [Alertable I/O](https://learn.microsoft.com/en-us/windows/win32/fileio/alertable-i-o) |

The [IOCP overview](https://learn.microsoft.com/en-us/windows/win32/fileio/i-o-completion-ports)
describes status-block visibility in relation to dequeue, with an exception for
synchronous errors; the event documentation describes completed result fields.
This investigation deliberately does not collapse those descriptions into a
single carrier-independent publication instant. IO-O03/07 inspect status fields
only after event completion. IO-O08 consumes IOCP packet fields, without claiming
to qualify pre-dequeue status-block visibility. A dedicated native investigation
must settle that boundary before production IOCP support. Queue insertion order
also does not establish guest callback execution order: the documented port
queue, waiter scheduling and concurrency cap are distinct mechanisms.

### Notification policy matrix

| Operation/setting | Notification obligation |
| --- | --- |
| Pending overlapped operation, ordinary IOCP association | Completion packet after terminal outcome; failure can be represented by a failed dequeue with a non-null operation pointer. |
| Immediate successful overlapped completion, ordinary association | A completion packet is ordinarily still generated. Native operation completion alone does not retire carrier state. |
| `FILE_SKIP_COMPLETION_PORT_ON_SUCCESS`, immediate success | The port packet is suppressed. |
| Same flag, request returned pending | The flag does not suppress the eventual pending-operation packet. |
| Low bit set on a valid `OVERLAPPED.hEvent` | Port notification is suppressed for that operation; the underlying event remains the event object. |
| `FILE_SKIP_SET_EVENT_ON_HANDLE` | Suppresses the file object's implicit event under the documented conditions, not an explicitly supplied event. |
| Proven submission rejection | No ordinary admitted-operation obligation is created; any API-specific output/error behavior still applies. Do not generalize the denied-write fixture to warnings, partial transfers or every native error. |

These distinctions come from
[notification modes](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-setfilecompletionnotificationmodes)
and [dequeue semantics](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-getqueuedcompletionstatus).
The five IO-O08 cases qualify the first five rows for the selected named-pipe
profile. The implicit-file-event mode is documented, not exercised here.

## Cancellation and retirement scopes

| Trigger | Scope and guarantee | Proposed Forge boundary |
| --- | --- | --- |
| `CancelIo` | Pending overlapped operations issued by the calling thread for the specified handle. Successful return acknowledges the request; canceled operations complete with `ERROR_OPERATION_ABORTED` and normal completion notifications. | Scope by guest initiating-thread incarnation plus resource identity, not the host worker thread. [CancelIo](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-cancelio) |
| `CancelIoEx` | Calling process, selected handle, optionally a specific `OVERLAPPED`; null selects all matching operations. No match gives `ERROR_NOT_FOUND`. It does not wait for completion. | Keep storage and operations live after an accepted request; settle from the actual terminal result. [CancelIoEx](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-cancelioex) |
| `CancelSynchronousIo` | Synchronous I/O of the selected thread. Cancellation can race normal completion or another failure, and the function does not wait for all I/O to finish. | Map the targeted guest operation explicitly; a reused worker thread is not the cancellation identity. [CancelSynchronousIo](https://learn.microsoft.com/en-us/windows/win32/api/ioapiset/nf-ioapiset-cancelsynchronousio) |
| Resource closure | `CloseHandle` removes that handle and performs retention checks; the creator/family defines pending-operation consequences. | Last-handle semantic cleanup, cancellation requests and final native destruction require separate transitions. IO-O06 qualifies only the last local named-pipe server handle. [CloseHandle](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-closehandle) |
| Initiating thread exit | `ExitThread` documents cancellation of pending I/O initiated by that thread that is not associated with an IOCP. | Avoid blanket cancellation or retention rules for every notification mode. Native thread-exit/IOCP/event combinations remain a gate. [ExitThread](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-exitthread) |
| Process termination | `TerminateProcess` requests cancellation and stops threads; native process exit awaits completion or cancellation of pending I/O. Terminating another process is asynchronous. | Forge's guest terminal boundary cannot be equated to termination of its embedding host. It needs independently retained native cleanup state and a bounded admission policy. [TerminateProcess](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-terminateprocess) |

[Microsoft's cancellation guidance](https://learn.microsoft.com/en-us/windows/win32/fileio/canceling-pending-i-o-operations)
warns that driver cancellation is not guaranteed, a broad cancel can race new
submissions, and synchronous cancellation can catch the wrong operation if a
thread is reused. Consequently, cancellation acknowledgement never proves
reclamation eligibility. Blocking termination on a worker that requires guest
callback execution to finish would create a retirement cycle. Native safety
cleanup must proceed without that callback; compatibility-visible notification
disposition is a separate policy decision.

## Events and waiting

Manual-reset state persists until reset and can release multiple waiters.
Auto-reset state is consumed when a waiter is released; it is not a count of
notifications and does not guarantee FIFO selection. Duplicated handles refer to
the same event state. IO-O07 observes manual state through two references and
consumption of an auto-reset signal. It does not infer a general scheduler or
fairness guarantee. [Event objects](https://learn.microsoft.com/en-us/windows/win32/sync/event-objects)

`WaitForSingleObject` requires `SYNCHRONIZE` access. A zero timeout probes state;
a timeout ends that wait, not the pending I/O. Closing the exact handle while
the wait is pending has explicitly undefined Windows behavior, so the fixture
does not exercise that race or require a specific compatibility result. Proposed
Forge wait admission should retain a safely identified wait target, avoid holding
registry locks while blocked and check EXEC authority before resuming. Those
are internal safety recommendations, not newly defined Windows behavior.
[WaitForSingleObject](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject)

## Buffer and ABI consequences

The documented read/write buffer and `OVERLAPPED` obligations last through
operation completion. They prohibit modification, reuse and deallocation while
pending. An application violating them still must not induce host use-after-free
in Forge. Preserve MEM backing retention independently of guest access and
memory-incarnation publication checks. Ordinary successful completion does not
grant permission to publish into a later mapping at the same numeric address.
[ReadFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-readfile),
[WriteFile](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-writefile)

Unbuffered I/O imposes device-sector alignment/transfer requirements; native
page alignment may be a convenient allocator property but is not the same
contract. Host staging, direct access and pinning must be selected by operation
and MEM capability, not a universal zero-copy promise.
[File buffering](https://learn.microsoft.com/en-us/windows/win32/fileio/file-buffering)

`OVERLAPPED` includes pointer-sized `Internal`, `InternalHigh`, pointer-union and
event fields alongside 32-bit offsets. The Windows x86-32 stress case therefore
needs explicit guest-layout decoding and callback calling-convention adaptation;
a host C structure is not its ABI. The execution/retention mechanism need not
encode either layout. [OVERLAPPED](https://learn.microsoft.com/en-us/windows/win32/api/minwinbase/ns-minwinbase-overlapped)

## Qualified comparative implementation

Wine is pinned at `42c95e676ec8d00245af5839d39ba330dc6576d0`. No Wine code is copied.
In [kernelbase/file.c](https://github.com/wine-mirror/wine/blob/42c95e676ec8d00245af5839d39ba330dc6576d0/dlls/kernelbase/file.c),
the cancellation entry points forward distinct file/thread selectors;
`ReadFile`/`WriteFile` adapt result state and decide whether to block; the Ex
variants use callback delivery. `GetOverlappedResult` uses an acquire read of
completion status and treats an intervening native wait as a visibility boundary.
This is useful comparative evidence that a status flag alone needs an ordering
contract. It is not evidence that Forge's guest memory has the same atomics or
that this implementation is fully Windows-compatible.

In [server/async.c](https://github.com/wine-mirror/wine/blob/42c95e676ec8d00245af5839d39ba330dc6576d0/server/async.c),
cancellation marking, terminal result processing, callback/IOCP policy, event
signaling and cancellation settlement are separate code paths. The code selects
operations by process, object, thread and status-block identity. Its completion
logic distinguishes native error severity from warning statuses; its thread-exit
logic also has IOCP/event-specific conditions. These findings challenge a single
linear lifecycle and a blanket Boolean-failure rule. Their exact ordering and
exceptions are implementation evidence only; untested Windows combinations remain
explicit qualification obligations.

In [server/named_pipe.c](https://github.com/wine-mirror/wine/blob/42c95e676ec8d00245af5839d39ba330dc6576d0/server/named_pipe.c),
`pipe_end_destroy` calls `pipe_end_disconnect` with `STATUS_PIPE_BROKEN`;
the disconnect path wakes the endpoint's read queue and applies the status to
its peer. This corroborates why a named-pipe closure result must not be assumed
to equal explicit cancellation. It does not establish a universal `CloseHandle`
status for other resource families or Windows versions.

## Bounded native profile and limitations

`windows.c` emits nine JSONL scenarios. Each integer is a captured return value,
error, wait result, byte count, transferred byte or comparison of returned native
identities. `byte=-1` in a canceled race is an explicit *not inspected* marker.
Last-error values following successful ordinary APIs are retained as raw values
but not assigned success semantics. Failed-result counts and no-packet count/key
outputs are likewise not interpreted. No fixture source prints a preconstructed
successful result in place of executing a native API.

| ID | Scenario and acceptance focus |
| --- | --- |
| IO-O01 | Seeded synchronous pipe: one byte actually written and read. |
| IO-O02 | Empty overlapped named pipe: pending return, nonsignaled event, incomplete queries and timed result wait; cancel and terminally drain before cleanup. |
| IO-O03 | Pending read released by one controlled write: matching byte/count/status after completion. |
| IO-O04 | Accepted cancellation followed by aborted completion; a subsequent targeted cancel observes no matching pending request. |
| IO-O05 | Event-gated writer races cancellation: successful or canceled terminal result accepted with consistent data and cancellation facts. No required winner or frequency. |
| IO-O06 | Last server handle closes with an outstanding read; matching failed IOCP packet reports `ERROR_BROKEN_PIPE` (109) in the selected native profile, and completion precedes buffer release. |
| IO-O07 | Shared manual-reset event, result-field visibility and separate auto-reset signal consumption. |
| IO-O08 | Five ordinary/suppressed, immediate/pending IOCP cases, matching operation/key/count and no extra queued packet at the final probe. |
| IO-O09 | Access-denied write submission on a read-only endpoint; bounded absence of a packet. |

An empty pipe is qualified by `ERROR_IO_PENDING`, the event probe and the result
queries; an immediate path is qualified by the actual return after a controlled
seed write. The writer race uses events and a joined native thread. No sleep
establishes a correctness condition. Five-second waits are watchdogs: expiry is
a failed/inconclusive profile, never successful completion. The 25-millisecond
no-packet waits are bounded observations corroborating documented suppression,
not proof that no packet can ever arrive. The source makes no scheduling or
latency-performance claim.

Every pending buffer/metadata pair remains in the caller's stack frame until its
terminal event or matching packet; the race's writer context remains valid until
join. Fatal precondition failures end the entire native fixture process rather
than returning through a frame still borrowed by I/O. There is no deliberate
invalid memory access, canceled-thread stack reuse or close-during-wait race.

The native profile does not qualify disk buffering/cache behavior, message-mode
partial errors, pending writes, socket-specific semantics, `CancelIo` versus
cross-thread `CancelIoEx` selection, `CancelSynchronousIo`, APC delivery,
thread/process termination, IOCP concurrency/fairness, implicit file-event
suppression, status-block visibility before IOCP dequeue, unbuffered alignment,
or hostile guest buffer changes. Their source-based assessment above remains
useful; production consumers must close the relevant native obligations.

`windows_semantics.py` checks exact scenario identities, field sets, integer
types and scenario-specific relationships. Its 32 corruption controls challenge
coordinated false observations; three legitimate cancellation variations verify
that the validator does not demand a race winner. Synthetic controls are not
native execution evidence. Capture/profile/producer integrity is independently
the responsibility of the common qualification runner.

### Correction of the initial closure hypothesis

The first native capture, produced at
`cd499a625a7c893a57c5d2d51e3e5991765d8aba` in
[run 47939681985](https://github.com/RecastIR/forge/actions/runs/47939681985),
compiled and executed all nine specimens on Windows Server 2022 build
20348.5870. Semantic validation **failed** because IO-O06 observed
`ERROR_BROKEN_PIPE` (109), whereas the initial predicate incorrectly required
`ERROR_OPERATION_ABORTED` (995). The explicit `CancelIoEx` specimens produced
995. The IO-O06 packet still carried the original operation identity, the
expected completion key and a terminal completion event.

This was an over-specific research assumption, not a fixture failure or evidence
that every error after closure is acceptable. The corrected predicate requires
109 for this named-pipe profile, retains the other identity/terminal checks and
adds a corruption control that rejects substituting explicit-cancellation status
995. The separate endpoint-destruction path in the pinned Wine source above
supports the interpretation; it does not replace the native observation.

The original receipt and its failed status remain unchanged. Applying the
corrected predicate to its recorded rows is a diagnostic of the assumption,
not a new native qualification or a retrospective successful capture. A new
committed producer and native recapture are required for a successful retained
profile. See the [qualification record](README.md) for that disposition.
