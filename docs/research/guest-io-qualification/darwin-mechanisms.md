# Darwin execution mechanisms: IO.1b source assessment and bounded profile

Status: **proposed architectural assessment**. Native observations are established
only by the separately validated capture receipts. The standalone specimen does
not link Forge. Source inventory, exact revisions and Git blob identities are in
[`darwin-sources.json`](darwin-sources.json).

## Recommendation

Permit different concrete host strategies behind resource-family boundaries.
Begin synchronous files with scoped validated access and synchronous POSIX
operations. Readiness-driven sockets/pipes can later use nonblocking descriptors
and a progress mechanism; that mechanism must still perform and settle each
transfer. Do not make either path depend on a universal event loop or worker
pool. This is a recommendation, not a new production contract.

| Mechanism | Submission and terminal observation | Cancellation and ownership | Concurrency/cost and Windows mediation |
| --- | --- | --- | --- |
| Blocking POSIX `read`/`write` | Caller may block; return count/error establishes the individual native call outcome. Short counts and EOF remain distinct. | Keep descriptor and native buffer live across the call. Interruption behavior depends on syscall, descriptor and signal state; success of an unrelated close/cancel request is not completion. | Direct synchronous path avoids queues. A blocking call occupies a native thread. Adapt offsets, error values, partial effects and EXEC blocking transitions; do not hold process/resource registry locks. [D-DOC01/02/11] |
| Nonblocking descriptor | Immediate count/error or would-block. Returning `EAGAIN` does not itself create a pending native transfer. | A pending guest operation retains its identity, descriptors and policy while retries remain possible. Its cancellation may remove future retries; any committed bytes remain committed. | Scales parked transfers without one blocked thread each, but requires registration, fairness, retry/short-transfer policy and notification bookkeeping. Descriptor flags may be shared by `dup` references. [D-DOC01/02/03] |
| `kqueue` read/write filters | Readiness is an opportunity to attempt I/O, not completed bytes and not a reservation. Events can aggregate; another consumer may drain the data before a retry. | Removing a filter or closing its descriptor does not discharge a separately executing transfer. Retain stable registration/operation identity through returned-event processing; reject obsolete registration incarnations. | Kernel registrations and event batches add finite resources. Forge must supply Windows operation outcomes and IOCP/APC/event policies separately. The event buffer can outlive the registration that generated it. [D-DOC04; IO-H02] |
| Dispatch sources | Readiness triggers a callback on a queue. An event callback must perform the actual transfer. | `dispatch_source_cancel` prevents future handlers but does not interrupt the current handler. Close the descriptor in the cancellation handler, after the source relinquishes it. | Queue ownership and callback scheduling add retention and synchronization. Never use a native dispatch callback as permission to enter guest code. [D-SRC05, D-DOC08/12; IO-H04] |
| Dispatch I/O | Schedules stream/random-access transfers; one logical request can invoke its handler repeatedly, with a final `done` indication. Dispatch data objects have their own ownership. | `DISPATCH_IO_STOP` is best effort. Already transferred data and partial handler results remain possible. Descriptor control lasts until cleanup; callers cannot independently mutate controlled descriptor flags or close it. | Managed queues, data objects and policy reduce boilerplate but add allocation/retention and chunking. Aggregate native chunks according to Windows semantics; final operation completion and descriptor cleanup are separate. [D-SRC04, D-DOC09] |
| POSIX AIO | Enqueue success does not imply completion. Inspect `aio_error`; call `aio_return` once after terminal status. | `aiocb` and buffer remain valid and unmodified until completion. Cancellation may report not-cancelled; source shows active requests can keep close waiting. | Pinned XNU admits vnode-backed descriptors, rejecting other types with `ESPIPE`. It is a file-specific candidate, not a universal pipe/socket path. Native reference completion, cancel, limits and close-drain qualification remain open. [D-SRC01/02, D-DOC05/06/07] |
| Bounded native workers | Separate guest admission from queued/native execution. A worker reports native outcome; it does not own guest publication authority. | Work still queued may be removed. In-flight blocking work may need to finish. `pthread_cancel` requests cancellation of a thread, not of an individual guest operation with Windows guarantees. | A bounded pool bounds runnable workers, not pending buffers: queue/byte limits and backpressure are also required. A stuck backend can occupy capacity indefinitely; reserve progress/cleanup capacity and avoid waiting for a task on the same saturated pool. [D-DOC10; architectural inference] |

The table's cost statements describe sources of overhead, not measured
performance. These fixtures measure no throughput, latency or pool capacity.
Darwin may implement synchronous file reads directly and network transfers with
readiness while another family needs workers. Static composition of such concrete
paths is plausible; no universal dispatch cost or zero-overhead claim follows.

## Source qualification and conflicts

The pinned XNU `xnu-12377.1.9` source revision is
`f6217f891ac0bb64f3d375211650a4c1ff8ca1ea`. In `kern_aio.c`, request
validation checks for `DTYPE_VNODE`; cancellation removes queued requests and
uses `AIO_NOTCANCELED` for work already executing. `_aio_close` can wait for
active requests. These are implementation facts at that revision, not a claim
about all Darwin kernels or a bounded cancellation guarantee. Their implication
for Forge is to retain operation state independently of a guest cancel result and
to avoid placing potentially blocking native close under a global lock. [D-SRC01]

The archived Apple `kqueue(2)` page says `EVFILT_AIO` is unsupported. The pinned
XNU filter table instead registers `aio_filtops`. Therefore the historical
sentence must not be used to rule out current AIO completion notification.
Conversely, registration in source is not sufficient qualification for a chosen
SDK/kernel and notification profile. That consumer needs a native experiment.
The profile here uses `EVFILT_READ`, whose event is readiness. [D-SRC03, D-DOC04]

The pinned libdispatch revision is
`2361ffb78a76f7ee488cd052eb0bc5c767118bf9` (`libdispatch-1542.0.4`). Its public
headers establish repeated Dispatch I/O handler invocations, terminal `done`,
best-effort stopping and source cleanup ordering. They do not establish that
Windows completion notifications have the same cardinality. The archived
`dup(2)` return-value paragraph also conflicts with its description and native
descriptor-valued return; this investigation uses the duplicate identity and
`dup2` return from the experiment, not that historical paragraph. [D-SRC04/05,
D-DOC03]

## Native specimen profile: `darwin-pipe-dispatch-v1`

Compile the standalone file on native macOS ARM64:

```sh
clang++ -std=c++20 -Wall -Wextra -Werror -O2 -pthread \
  docs/research/guest-io-qualification/darwin.cpp -o /tmp/io1b-darwin
/tmp/io1b-darwin
```

Qualified capture must use the common driver to bind the committed producer,
compiler, SDK, OS, architecture, commands, binary digest, raw JSONL and normalized
observations. The command above is a development reproduction, not a historical
receipt. The source deliberately rejects Linux and non-ARM64 builds. Function
callbacks avoid a Blocks dependency. Ten-second semaphore/event deadlines detect
stalls; no assertion depends on sleeping for a presumed scheduling interval.

| ID | Controlled operation and acceptance | Applicability limitation |
| --- | --- | --- |
| IO-H01 | Empty nonblocking pipe returns `-1/EAGAIN`. Clear `O_NONBLOCK`, start reader, signal worker entry, write `A`, join and obtain exactly one `A`. | Worker-entry signaling is before the native read. It does not prove the worker had entered a kernel sleep before the write, or measure blocking duration. `errno` after successful read is retained but has no error meaning. |
| IO-H02 | Enqueue one `B`, receive one error-free `EVFILT_READ` reporting one byte, explicitly drain it, then a late nonblocking read returns `EAGAIN` and preserves its `Z` destination sentinel. | No simultaneous racing reader is needed. This ordered schedule proves readiness grants no reservation or completed transfer. It does not qualify every filter, EOF or registration-close race. |
| IO-H03 | Duplicate the reader before handing ownership to a gated worker. Close the original, write `C`, release worker, obtain one `C`, close the duplicate once and join. | The worker is scheduled but gated before its native read. This is descriptor retention across deferred execution, not proof of a native read already pending in the kernel. |
| IO-H04 | A readiness handler enters and waits on a semaphore. Cancel the source; observe cancel requested while handler unfinished, cleanup count zero and descriptor still open. Release handler; it reads `D`. Cancellation callback closes once; a serial-queue barrier confirms callback return. | Qualifies dispatch-source cancellation, not POSIX AIO, Dispatch I/O stop, blocking-syscall interruption or Windows cancellation. |
| IO-H05 | Duplicate the original reader; force its original integer to refer to a different pipe with `dup2`. Retained reader obtains `E`; reused integer obtains `F`; identities remain distinct. | Defined reassociation control; no stale pointer dereference and no undefined concurrent close race. A duplicate still shares native file-description flags/offsets with the original description. |
| IO-H06 | Request eight bytes from a pipe containing `GHI` with its writer closed; read three, then EOF, preserving the prefix. Separately commit/observe `J`, close its reader, and observe subsequent `write` fail with `EPIPE` while SIGPIPE is temporarily ignored and then restored. | The later failure is a different syscall. It does not claim that one POSIX syscall reports both a positive count and an error, or that Windows partial-error mapping is already qualified. |

The predicates in [`darwin_semantics.py`](darwin_semantics.py) check exact
scenario inventory, integer types, values, relationships, payloads, errno values
and event/callback counts. Seventeen coordinated/independent corruption controls
must fail; two legitimate characterization variations must pass. Descriptor
numbers are variable but their distinctness and `dup2` identity relations are
mandatory. Only success-path diagnostic `errno` is uninterpreted.

## Memory/resource safety and remaining gates

Each pipe endpoint has one concrete descriptor owner. `dup` creates a distinct
owned descriptor; transfer into the worker is explicit and the worker is joined
before its output buffers or synchronization objects retire. IO-H04 transfers
descriptor closure to the dispatch cancellation handler. A serial-queue barrier
ensures neither its callback context nor semaphores disappear while callbacks
remain active. Source cancellation is the action under test, not a mechanism used
to pretend arbitrary blocked native work has stopped.

ASan/UBSan profiles instrument only this fixture translation unit and its calls
into native APIs. They do not instrument Darwin's kernel or system libdispatch,
do not establish race freedom, and establish leak detection only if the capture
records an available enabled leak detector. Actual close returns, terminal
handshakes and descriptor ownership are the independent cleanup checks.

Open consumer gates: native POSIX AIO submit/cancel/drain and resource limits;
Dispatch I/O partial callbacks/stop/cleanup; socket shutdown, connect/accept and
backpressure; uninterruptible or slow regular-file operations; descriptor-limit
and retained-byte exhaustion; parallel readiness consumers; readiness-registration
replacement with already returned events; worker saturation and process
retirement. None is closed by the bounded six-scenario profile.

## Source keys

The machine-readable inventory gives immutable source URLs and exact file
identities for D-SRC01–D-SRC05, and retrieval-scoped documentation URLs for
D-DOC01–D-DOC12. The two source families are primary Apple material; no third-party
implementation was copied into the fixture. Documentation pages are mutable and
archives are historical; the audited source revisions and captured host profile
remain separate identities.
