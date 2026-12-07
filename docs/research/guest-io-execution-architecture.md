# Guest I/O execution, retention, cancellation and completion

## Status and recommendation

**IO.1b — architectural research and experimental qualification. All IO.1b
decisions and invariants below are proposed pending maintainer acceptance.**
Merging the research does not adopt an asynchronous subsystem or admit a new
Windows API. Windows x64 on macOS ARM64 remains the only implementation target.

Recommend **operation-specific execution with explicit retained obligations**:
keep the existing small synchronous path, and require independently owned
operation state only when work, publication or notification outlives its caller.
Bind that state to the admitted resource incarnation, obtain buffer/access
authority from MEM, and admit every later guest action through EXEC. Cancellation
is a request; native terminal completion, guest-visible result publication,
notification and reclamation have distinct conditions. Several Darwin mechanisms
may serve different resource families without a universal scheduler or operation
interface.

**Synchronous filesystem research and implementation need not wait for an async
engine.** A bounded synchronous open/read/write/seek/close profile needs correct
resource resolution, scoped checked memory, blocking discipline, native errors,
partial-effect accounting and cleanup. It does not need IOCP, APCs, worker pools
or heap-allocated per-call operation records.

### Evidence and baseline

The audited baseline is
[`2f27727a35f56a1d9977e38c3af7a4a58bffe594`](https://github.com/RecastIR/forge/commit/2f27727a35f56a1d9977e38c3af7a4a58bffe594),
the latest `main` fetched when this task began. It contains merged
[IO.1a/IO.1a.1, PR #61](https://github.com/RecastIR/forge/pull/61). Its research is
an available input, while IO-D01–IO-D16 remain proposals under that report's own
status. Later independent MEM, CPU, FS and RTP work is not silently incorporated
into this audit.

| Evidence class | Meaning and authority |
| --- | --- |
| Current implementation | Source inspection at the audited revision; [complete audit and source identities](guest-io-qualification/source-audit.md) |
| Established input | Existing [MEM](../guest-memory-architecture.md), [EXEC](guest-execution-state-research.md), [CONC](concurrent-guest-execution-research.md) and [RTP](../runtime-provider-architecture.md) responsibilities; each retains its own adoption status |
| Documented/source-audited platform behavior | [Windows contracts](guest-io-qualification/windows-contracts.md), [Darwin mechanisms](guest-io-qualification/darwin-mechanisms.md) and their pinned inventories |
| Native observation | A retained platform-specific receipt passing integrity and scenario semantics in the [qualification record](guest-io-qualification/README.md) |
| Independent model | A bounded candidate protocol, not Windows behavior or production correctness; [model scope](guest-io-qualification/lifecycle-model.md) |
| Proposed / unresolved | Recommendations and named consumer gates in this report; no implied production support |

The evidence ledger distinguishes producer history, present source applicability
and actual platform qualification. Native results do not establish execution of
these APIs through Forge. A Linux model never substitutes for Windows x64 or
Darwin ARM64.

## 1. Current foundation and missing guarantees

The [implementation audit](guest-io-qualification/source-audit.md) traces ABI
adaptation, current-invocation admission, standard-handle lookup, checked guest
buffers, native output, errors, effects and terminal cleanup. The useful current
properties are:

- One managed RUNNING occurrence pins its Windows state until the synchronous
  run ends; the host lifecycle mutex is released before guest entry.
- `WriteFile` accepts only the captured standard-output subset and rejects a
  nonzero `OVERLAPPED`. Its 16 KiB staging array is local to the adapter; native
  writes can block after checked guest copying releases the instance mutex.
- Darwin owners close their own descriptor duplicates. Host originals and signal
  policy remain owned by the embedding host. Partial writes retain their effects.
- Checked copies preflight and transfer under core's instance mutex. The existing
  `GuestBuffer` borrows a synchronous invocation and its fault slot; it cannot be
  retained by a worker after the adapter returns.
- CRT streams own provider-specific buffers and state. Accepting bytes into a
  CRT buffer differs from transferring them to the native endpoint.
- Internal terminal result publication ends guest execution. Native stream drain
  and descriptor retirement precede the public process result. General detached
  operations, async guest publication, callbacks from arbitrary threads and
  cancellation do not exist.

These restrictions explain current safety; removing them hypothetically is not
a demonstrated defect in the supported implementation. A retained operation
would need independent resource, buffer, execution and notification ownership.
It cannot extend the lifetime of a stack reference by copying its pointer.

## 2. Identity and authority

### 2.1 One admitted operation is its own identity

**Proposed IO-ED01:** an operation that survives the initiating call has a stable,
process-qualified internal identity. It may initially be the identity of a
uniquely owned record; a numeric ID is needed only for lookup, routing, tracing
or reuse detection. If stored slots are reused, their incarnation changes without
wrapping into a live identity. A synchronous operation whose identity never
escapes can remain a scoped value and need not allocate or issue a global ID.

| Identity | Why it cannot substitute for operation identity |
| --- | --- |
| Guest handle value | May close or be reused; one handle can have several operations |
| Resource object | Many operations share it, with different admission and cancellation states |
| Native descriptor | Reusable integer; duplication shares underlying open-file state rather than creating operation identity |
| Data-buffer guest VA | Can be remapped; multiple operations can legitimately use distinct parts of one allocation |
| Guest `OVERLAPPED` address | API matching key, ABI value and caller-owned storage; not an independently retained native request |
| Initiating guest thread/invocation | Cancellation or APC routing scope; work can have a different terminal lifetime |
| Native worker/thread | Execution mechanism, potentially shared by many operations and unrelated to guest thread identity |

At admission bind the original resource/entry incarnation, operation kind and
access grant, guest process/thread identities relevant to policy, buffer and
metadata bindings, publication policy and native completion context. Install
retained native context **before** a submission mechanism can call back or
complete inline. A submit return and a completion callback must not both acquire
the same terminal-settlement obligation.

Guest API selectors stay guest-defined. `CancelIoEx(handle, overlapped)` may
look up the currently admitted operations matching those guest arguments, but
the native cancel token must thereafter name the selected operation, not a later
reuse of either integer/address. A delayed native event carries an internal
operation incarnation. An IOCP packet's guest `OVERLAPPED` address remains a
guest-visible scalar payload; delivering that value is not permission to
dereference the current mapping at that VA.

### 2.2 Ownership and authority matrix

| Concern | Owner/retention | Admission authority | End of obligation |
| --- | --- | --- | --- |
| Resource storage | Existing resource/native RAII owner, retained by an admitted operation where required | Guest family admits the specific operation under lookup/close ordering | Native users and family cleanup obligations end; no late integer lookup |
| Operation record | Submitting owner, then explicit pending/native/retirement owner | Process/resource admission plus selected API policy | Native access, publication disposition and owned notification obligations are all settled |
| Guest backing bytes | MEM's storage owner and its explicit external retention contract | MEM authorizes each guest read/write separately | Last permitted native use ends; backing can remain retained after a guest view disappears |
| Guest data/result/metadata binding | MEM identities and operation binding ticket; never a service-local address map | MEM validates current mapping/access/incarnation at an admitted publication point | Published, rejected or suppressed under the selected policy |
| Guest context/code storage | Existing EXEC/process/artifact owner retained as required | EXEC decides whether the continuation or callback may execute | Last admitted use ends; retention never bypasses terminal cutoff |
| Native request | Host-specific operation owner, including native buffer and cancellation state | Selected native mechanism's submission contract | Its actual terminal acknowledgement and final native callback return, not just cancel acknowledgement |
| Event signal/IOCP/APC obligation | Guest-platform queue/event/callback policy; can transfer to a smaller delivery record | Correct resource/thread/process route, ordering and live delivery admission | Delivered, coalesced, suppressed or abandoned as that guest policy permits |
| Provider integration | Runtime occurrence owns FILE/descriptor/buffering/error policy | RTP's coherent state domain and platform operation boundary | Provider/native cleanup can finish without a guest callback |

No new manager becomes authoritative for MEM ranges, EXEC state or resource
closure. An operation index is a derived route to an owned operation; it is not
a second owner of those domains.

## 3. Proposed lifecycle and settlement

### 3.1 A one-shot operation's execution path

This diagram describes the execution dimension of the initial Windows one-shot
consumer. It does not impose notification ordering or turn cancellation into a
terminal state.

```mermaid
flowchart TD
    Prep["Private preparation"] --> Admit["Resource and memory admission"]
    Prep --> Reject["Reject and settle private ownership"]
    Admit --> Reject
    Admit --> Submit["Native submission"]
    Submit --> Pending["Pending native work"]
    Submit --> Terminal["Native terminal outcome"]
    Submit --> NoWork["Proven rejection before native admission"]
    Pending --> Terminal
    NoWork --> Reject
    Terminal --> Settle["Settle native ownership once"]
```

Preparation allocates native context, quota reservations, required staging and
any terminal-path bookkeeping that cannot safely fail later. Admission binds
resource identity/authority and MEM-issued bindings while their mutation
exclusion is held. Submission can complete inline, become pending, reject
without native work, or fail after observable effects. Each API/host adapter must
classify these cases explicitly; `FALSE`, `-1`, or a single error category is
not a universal admission classifier.

Native terminal outcome records actual status, bytes/progress and irreversible
effects. Terminal native callbacks can still borrow a context while reporting
that outcome; the owner must wait for the mechanism's final access/return before
freeing it. Claiming the terminal outcome twice is rejected or recognized as a
duplicate event. Ignoring a duplicate must still release any ownership carried
by that event according to the host mechanism's contract.

### 3.2 Orthogonal dimensions

| Dimension | States/obligations | Required relation |
| --- | --- | --- |
| Execution | Preparing; admitted; submitted; pending; native terminal | Exactly one terminal outcome for one-shot execution, including completion inline |
| Cancellation | Not requested; requested; acknowledged/accepted or not matched/not cancelable | Can race any execution state; acknowledgement neither selects the final outcome nor releases memory |
| Guest publication | Not due; eligible; published; rejected/suppressed; carrier-deferred | Requires that carrier's result-availability rule and fresh MEM/EXEC admission; rejection cannot erase native effects |
| Notification | Zero or more route-specific obligations, each created/queued/delivered/coalesced/suppressed/abandoned | Cardinality, ordering, target and disposition belong to guest/API policy |
| Native ownership | Buffer/request/descriptor/context borrowers outstanding or quiescent | No release while native code or a kernel operation can still access them |
| Final retirement | Open obligations or fully settled | All owned obligations discharged or explicitly transferred; no cycle through guest delivery |

```mermaid
flowchart TD
    Terminal["Native terminal outcome"] --> Native["Native access quiescent"]
    Terminal --> Policy["Guest completion policy"]
    Policy --> Publish["Publish or reject result"]
    Policy --> Notify["Create route-specific obligations"]
    Notify --> Delivery["Deliver or settle notification"]
    Native --> Retire["Final operation retirement"]
    Publish --> Retire
    Delivery --> Retire
```

The diagram deliberately has no universal arrow between publication and
notification creation/delivery. An event-based one-shot profile may publish
before signaling; IOCP has separately documented status/dequeue behavior; an
APC can remain queued after native work is done. The independent model selects
one strict publication-before-notification order to test ownership. It does not
qualify every carrier's ordering. For a future multishot request, progress and
per-shot publication can occur before the subscription terminates; a single-shot
state machine cannot silently define that interface.

An operation can transfer a notification obligation to a compact carrier-owned
record and release heavy buffers earlier if its guest contract permits. That
record still needs an accountable owner and correct target identity. Suppressing
an obsolete callback is not permission to skip its native cleanup.

## 4. Windows semantics that constrain the design

The [Windows supplement](guest-io-qualification/windows-contracts.md) contains
the API-by-API assessment and a
[pinned Microsoft/Wine source inventory](guest-io-qualification/windows-sources.json).
Microsoft documentation is the public authority. Wine illustrates separable
mechanisms at its pinned revision; it is not a replacement Windows oracle.

### 4.1 Execution and result carriers

| Mode/route | Architectural requirement | Qualification boundary |
| --- | --- | --- |
| Synchronous immediate/nonblocking | Return the observed result without inventing pending work; a short transfer may be a valid terminal outcome | IO-O01 covers a seeded synchronous read/write; `PIPE_NOWAIT`, files and Winsock need their own profiles |
| Synchronous blocking | Preserve the native continuation, retain native operands, end short memory authority before blocking and reacquire before later guest access | Existing Forge writes and Sleep provide source examples; cancelable waits remain unimplemented |
| Overlapped immediate | Native work may already be terminal while notification ownership remains | IO-O08 distinguishes ordinary immediate IOCP delivery from skip-on-success suppression |
| Overlapped pending | `ERROR_IO_PENDING` admits retained work and requires later terminal settlement | Empty byte-mode named pipe plus pending queries establishes IO-O02's state |
| Proven pre-admission failure | Release private native state and retain required guest output/error effects | IO-O09 is only a denied write to a read-only endpoint |
| Partial effect then warning/error | Record actual progress; no generic rollback or no-notification inference | Message-mode `ERROR_MORE_DATA`, pending writes and file/device partial errors remain consumer gates |
| Event completion / result queries | Event signal is not result identity; incomplete/timeout/alertable interruption differs from completion | IO-O02/03/07 cover bounded event/result-field cases |
| Ex APIs / APC | Completion routine follows initiating guest thread and alertable-wait semantics; native callback thread is not a guest carrier | Documented/source-audited; native APC/thread-exit behavior remains unqualified |
| IOCP | Distinguish a failed completed operation with non-null pointer from a dequeue timeout with null pointer; keep payload/key/operation identity | IO-O06/08/09 qualify a bounded pipe profile, not queue fairness or general IOCP support |

There is **no single inferred instant for every guest result field**. The IOCP
overview relates status-block visibility to dequeue, with an exception for
synchronous error; event-oriented contracts describe completed result fields.
IO-O03/07 inspect `Internal`/`InternalHigh` only after event-only completion.
IO-O08 checks packet results. Production IOCP must separately qualify status
publication before/after dequeue rather than reuse the event ordering by
assumption. [Windows completion assessment](guest-io-qualification/windows-contracts.md#completion-is-a-set-of-obligations)

Notification modes also prevent a universal one-notification rule. Ordinary
immediate successful overlapped I/O normally still queues a port packet;
`FILE_SKIP_COMPLETION_PORT_ON_SUCCESS` suppresses it only when the request
returns immediate success. Pending completion still queues a packet with that
mode. The low bit on a valid `hEvent` suppresses that operation's port packet.
`FILE_SKIP_SET_EVENT_ON_HANDLE` concerns the implicit file event, not a supplied
event. Ex APIs use their completion routine and ignore `hEvent`. The selected
fixtures cover only the declared subset of these routes. [Notification matrix](guest-io-qualification/windows-contracts.md#notification-policy-matrix)

### 4.2 Cancellation and cleanup

| Request/trigger | Matching scope | What it does not establish |
| --- | --- | --- |
| `CancelIo` | Calling guest thread's matching operations on the handle | Cancellation of another guest thread's work or native-worker ownership |
| `CancelIoEx` | Calling process, selected handle, optionally matching `OVERLAPPED` | Terminal completion, successful transfer rollback or permission to free metadata |
| `CancelSynchronousIo` | Selected thread's synchronous I/O | Reliable targeting by a reusable native worker thread or prompt stop |
| Last resource closure | Guest family/API-specific cleanup boundary | A universal native close/cancel/drain rule |
| Initiating-thread exit | API/carrier-specific; documented IOCP distinction matters | Automatic destruction of every operation initiated by that thread |
| Process retirement | Guest admission cutoff plus explicitly owned native retirement | Permission to terminate the host process, free pending buffers or execute cleanup guest callbacks |

An acknowledged cancellation can lose to successful completion or another
failure. `ERROR_NOT_FOUND` does not mean a previously admitted operation's
resources can be reclaimed without observing its completion. Bulk cancellation
also races new admission unless their scope and ordering are coordinated.
IO-O04/05 exercise accepted, late and racing cancellation for the local pipe
profile; they do not qualify driver-wide guarantees. [Cancellation assessment](guest-io-qualification/windows-contracts.md#cancellation-and-retirement-scopes)

### 4.3 Bounded waitable family: events

Manual-reset events retain signal state until reset; auto-reset signals release
one waiter and are consumed rather than counted as a queue. Multiple references
name one event state. A wait timeout settles that wait attempt, not the related
I/O. A correct future wait must atomically decide between observing/consuming
signal state and becoming registered, avoiding lost wakeups; timeout and signal
race to one wait result under the event/wait owner's synchronization.
These internal protocol requirements do not select a general dispatcher.
[Event and wait contracts](guest-io-qualification/windows-contracts.md#events-and-waiting)

Wait admission retains the target identity, ends conflicting execution/memory
authority, and releases low-level locks before blocking. Wakeup checks EXEC
before returning to guest code. An event remaining alive is not permission to
resume its retired waiter. Closing the exact handle while a Windows wait is
pending is documented as undefined; this report imposes native safety and no
specific Windows winner. IO-O07 checks shared state and reset/consumption only,
not close-during-wait behavior, fairness or multi-wait dispatch.

## 5. Guest memory and retained buffers

### 5.1 Candidate comparison

MEM remains the only authority over allocations, backing, views, permissions,
stack metadata, mutation completion and reclamation. A production I/O retention
contract is not implemented by the current backing records, which still borrow
their owners' byte storage. An I/O component cannot create a second guest map or
extend current instruction-scoped borrows into pending-operation leases.
[MEM authority and backing](../guest-memory-architecture.md#identity-and-authority)
· [Current source audit](guest-io-qualification/source-audit.md)

| Candidate | Appropriate consumer | Safety/compatibility condition | Cost and limit |
| --- | --- | --- | --- |
| Scoped direct access | Bounded synchronous nonblocking native use with a MEM-approved contiguous span | Actual native access finishes inside the granted scope; no callback or mutation-capable re-entry; does not extend an instruction borrow across an arbitrary block | Can avoid copies; fragmented/marked/unaligned buffers need fallback; current general borrow API remains planned |
| Retained backing | Native use beyond the call where MEM has explicit lifetime ownership and external-access rules | Keeps old bytes alive; does not keep their guest mapping or permission valid. Retained aliases require the same content/event authority as other users | Retained bytes and bookkeeping remain charged; cannot infer lifetime from BackingId alone |
| Pinned guest mappings | A specific API genuinely requires mapping stability and MEM can defer/refuse conflicting mutations safely | Distinguish storage pin, guest mapping pin and OS physical-page pin. Recommit/revoke and forward progress must meet MEM contracts | Delays or rejects mutations, may hold large native pages and cause exhaustion; no universal pinning |
| Host-owned staging | Native work can proceed against isolated storage, with publication at an admitted guest boundary | Writes snapshot only the permitted source extent; reads copy back only actual transferred bytes to the original admitted incarnation. Metadata is separately checked | Copy/allocation costs and peak retained bytes; snapshot timing must match the selected valid guest contract |
| Deferred checked access | Native work needs no guest buffer until a later step, or completion publishes staged data | Revalidate identity **and** access, not only the numerical address; preserve operation binding and required effects | Extra checks; cannot recover already consumed external data or silently write a replacement mapping |
| Hybrid policy | Different resource/operation/size paths need different tradeoffs | One MEM authority and one explicit policy per path; fallback must preserve API behavior | More branches/testing; choose only where a consumer and measurements justify it |

**Proposed IO-ED04:** preserve current bounded copies for current output and use
MEM-qualified short borrows where a later synchronous consumer demonstrates
their safety. For the first genuinely retained consumer, compare bounded staging
with a concrete MEM retention grant. Stage where long native access would
otherwise violate revocation or lifetime guarantees; do not prescribe staging
for every operation. Filesystem support does not require making this future
retention decision universally.

### 5.2 Reads, writes and mutation

A native read modifies its destination; a native write consumes its source.
Staging separates native access from guest mapping lifetime, but source snapshot
and destination copyback are themselves guest memory events. They need the
same CPU/CONC ordering and access semantics as other guest-visible events.
Chunking can change when bytes are consumed or published, so its boundaries
require the chosen API's contract, not just a convenient host buffer size.

Valid Windows callers must keep their buffers and operation storage alive and
meet the documented restrictions while pending. A violating guest still cannot
cause host use-after-free. Native context, buffer capacity and addresses are
validated before submission and remain host-owned through the last native use.
Unsupported or invalid guest lifetime behavior may be rejected or terminate the
managed run under an explicit policy; it must not become host memory corruption.
[Windows buffer requirements](guest-io-qualification/windows-contracts.md#buffer-and-abi-consequences)

| Guest action while work remains pending | Required proposed treatment |
| --- | --- |
| Mutate a write source / read destination | Document the caller obligation and chosen snapshot/direct semantics; do not let host C++ data races become the guest memory model |
| Protect a range | A direct retained access cannot continue under revoked guest authority merely because bytes remain allocated. End that access, mediate it or reject/defer the mutation under a reviewed MEM contract |
| Unmap/release and remap at the same VA | An old completion retains original allocation/view/backing and operation-binding identities. It cannot re-resolve the integer into a new allocation |
| Reuse `OVERLAPPED` inside the same allocation | Mapping identity alone is insufficient. Bind active submissions to a separate operation incarnation; a new admitted binding invalidates old publication eligibility. Unannounced in-place object-lifetime replacement cannot be detected from VA/backing identity alone |
| Retire originating stack/thread | Current stack marks and invocation ownership do not admit later worker stores; use an explicitly qualified async publication path or reject that buffer profile |
| Retire process | Close publication/execution admission; native work can retain only explicitly owned isolated state, never an expired stack or borrowed occurrence pointer |
| Partial transfer then error | Preserve the external effect and exact valid prefix; copyback/publication failure cannot undo it or justify replaying the operation |

The in-place metadata case is a real boundary: this research does not propose
tracking every guest store as a C++ object-lifetime event. For valid callers,
documented lifetime rules plus operation binding identify the submission. For
invalid early reuse, the safety floor is isolated native metadata and no
publication through a superseded binding. Comprehensive detection of arbitrary
guest misuse is not claimed. Each API consumer must define which invalid cases
it rejects and qualify valid reuse after the appropriate completion boundary.

Current MEM's **revocation-before-success** and initial bounded-refusal policy
for recommit over still-borrowed backing remain intact. An operation cannot hold
mapping authority while waiting for a guest thread that needs to revoke that
same authority. Pinning may therefore require a new reviewed MEM capability;
storage retention is not an escape from that decision. [MEM mutation and reuse](../guest-memory-architecture.md#mutation-transaction-contract)
· [CONC authority/lifetime separation](concurrent-guest-execution-research.md#51-four-independent-obligations)

Alignment also stays explicit. A Windows unbuffered request's sector alignment,
the guest ABI layout, MEM's guaranteed native alignment, Darwin's host page size
and a native AIO buffer requirement are different facts. The current architecture
does not establish universal guest/native address congruence. A bounce buffer
may satisfy a native alignment requirement without changing guest accessibility;
its size/ownership must be charged and its copy semantics qualified.

### 5.3 Bounded retention and publication failure

Before admitting pending work, reserve limits for operation records, native
requests/descriptors, staging or retained backing bytes, and notification queue
entries. Charge live retention after cancellation and after guest cutoff until
actual release. Limit queues as well as workers. Keep arithmetic overflow-safe;
capacity exhaustion rejects new work with the selected API/runtime outcome and
does not mutate an already admitted operation.

If native effects complete but result publication is rejected, settle the native
outcome and retain required diagnostic/effect information. The platform policy
chooses the guest-visible disposition if guest execution is still possible;
otherwise retirement suppresses obsolete guest actions. Never report a successful
guest publication that did not occur, restart an already committed transfer, or
invent a Windows error for a host ownership failure. Output counts, data and
metadata may have different API-defined fault ordering; the model's paired
publication preflight is a candidate safety protocol, not a universal Windows
transaction rule.

## 6. Windows-to-Darwin execution assessment

The [Darwin supplement](guest-io-qualification/darwin-mechanisms.md) assesses all
seven candidate mechanisms, with pinned Apple source and documentation. The
following comparison identifies where mediation remains necessary.

| Windows requirement | Possible native mechanism | Additional Forge responsibility |
| --- | --- | --- |
| Synchronous file transfer | Direct blocking POSIX call | Scoped resource/buffer lifetime, native error capture, file position/partial effects, blocking transition |
| Guest nonblocking socket/pipe call | Native nonblocking descriptor | Guest error/short-transfer policy and preservation of shared descriptor flags |
| Retained stream transfer | Nonblocking retries plus kqueue/dispatch readiness | Stable operation/registration identity, actual transfer, fairness, cancellation of future retries and guest completion |
| Retained regular-file request | POSIX AIO, Dispatch I/O, or bounded worker | Qualify descriptor eligibility, cancel/drain behavior, buffering/offset/partial results and native-context lifetime |
| IOCP completion | Any qualified host execution strategy | Windows result/packet policy, key/operation payload, suppression, ordering, queue state and worker admission |
| APC completion | Any qualified host execution strategy | Guest thread routing, alertable-wait delivery, callback ABI/evidence, EXEC admission and retirement disposition |
| Event wait/signal | Specific native synchronization primitive | Guest manual/auto-reset state, atomic wait admission, timeout races, target identity and resumption checks |

`kqueue` readiness is neither a completed transfer nor a reservation of bytes.
IO-H02 deliberately drains a ready pipe before a later read; that read must
observe would-block. Dispatch-source cancellation does not interrupt its active
handler; IO-H04 keeps a handler behind a gate and observes cleanup only after
it is released. These are representative host mechanisms, not Windows semantics.

Pinned XNU source limits the examined POSIX AIO path to vnode-backed descriptors
and distinguishes queued cancellation from active work that cannot be cancelled
there; close can wait for outstanding work. Dispatch I/O has repeated handler
invocations and a final `done` indication, with best-effort stop. Neither fact
selects a universal backend. The archived Apple kqueue manual's unsupported-AIO
statement conflicts with the pinned XNU filter table; a native AIO consumer must
qualify the target SDK/kernel instead of treating that archive as current proof.
[Source conflict and limits](guest-io-qualification/darwin-mechanisms.md#source-qualification-and-conflicts)

Blocking occupies a host thread; readiness needs registration/retry bookkeeping;
dispatch introduces queue/data-object ownership; AIO introduces request/buffer
retention and limits; workers need both queue and byte budgets. These are cost
sources, not measured performance rankings. The fixtures make no throughput,
latency, scalability or zero-overhead claim.
