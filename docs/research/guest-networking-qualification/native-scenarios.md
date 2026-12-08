# NET.1 native specimen and semantic predicates

The original [native.cpp](native.cpp) is a standalone C++17 program. It links
Winsock on Windows and the native socket APIs on Darwin/Linux; it does not link
Forge or execute translated code. Only ledger-registered, successfully validated
Windows x64 and Darwin ARM64 captures can satisfy native qualification. Linux is
portability evidence. A build, an unregistered development run, or a logical
model cannot substitute for those native captures.

## Execution and observation format

The executable takes no arguments and emits a fixed inventory of JSONL rows,
flushing each completed scenario. Each row has exactly `schema`, `scenario`,
`platform`, and `values`. Schema 1 uses integers, Booleans, strings, and integer
arrays; the validator rejects numeric/Boolean coercion, unknown fields,
duplicates, omitted fields, reordered scenarios, and incompatible ABI profiles.

Every `*_return`/`*_error` pair captures the immediate native return and native
thread error after the producer cleared that error before the API call. The raw
error is retained even on success; it is not assumed to be meaningful guest error
state. Winsock startup returns its error directly. Socket identifiers are
canonical decimal strings so pointer-width `SOCKET` values are not truncated to
signed integers. Native descriptor values are observations, not resource IDs.

No public network service or DNS resolver is involved. Every endpoint binds to
IPv4 loopback with port zero, and `getsockname` supplies the assigned port. A
bound non-listening socket retains the refusal-test endpoint throughout the
connection attempt. Single-socket `select` calls provide bounded readiness
barriers. A readiness barrier never substitutes for checking the following
native return or `SO_ERROR`. The producer does not sleep to assert correctness.

Readiness barriers have a 5,000 ms watchdog. Backpressure submission is bounded
by five seconds, 256 send calls and 16 MiB of requested bytes; actual committed
bytes are the sum of positive native returns. Drain has a bounded observation
inventory. The capture driver supplies a process watchdog independently. These
bounds are failure limits, not throughput measurements or timing predicates.

| Windows row | Darwin/Linux row | Actual experiment and independent acceptance |
| --- | --- | --- |
| `NET-ABI` | `NET-ABI` | `sizeof` and `offsetof` for native socket, addresses, `fd_set`, `timeval`, `linger`, lengths, and Windows `WSABUF`/`WSAOVERLAPPED`. Exact native ABI profile is required; no guest/native reinterpretation follows from matching one structure. |
| `NET-W01` | None | Pre-startup socket failure; two successful 2.2 startups; one cleanup leaves a socket usable; final cleanup retires it; after reinitialization the stale socket is invalid. A bounded atomic handshake observes parent/child WSA error isolation without joining between the parent's set/read. Both WSA/Win32 setter directions expose the selected implementation's last-error aliasing. This does not authorize sharing semantic error policy between all service families. |
| `NET-W02` | `NET-H01` | Distinct listener/client/accepted native identities, loopback address and local/peer port relationships. Listener `TCP_NODELAY=1` and nonblocking mode precede acceptance. Windows probes inherited nonblocking behavior with an empty receive and a separately installed 200 ms receive timeout; `WSAEWOULDBLOCK` is required. Darwin/Linux observe native `F_GETFL`. |
| `NET-W03` | `NET-H03a` | Send five known bytes, receive with an initial two-byte maximum, retain every receive count and complete payload, submit a zero-length send, perform write shutdown, and observe EOF plus a zero-length receive at EOF. Positive counts must sum to exactly the sent payload; TCP segmentation may vary. No claim is made about every zero-length receive state. |
| `NET-W04` | `NET-H02` | Empty nonblocking accept fails; nonblocking connect may complete immediately or return the platform's pending error; successful completion requires write readiness, zero `SO_ERROR`, and the original listener's peer port. A separate retained bound nonlistener produces refusal; its pending/immediate-failure result, readiness sets, `SO_ERROR`, and failed `getpeername` remain distinct observations. Writability alone is never accepted as success. |
| `NET-W05` | `NET-H03` | A one-byte send makes the socket readable; an intervening receive consumes that byte; a second receive returns would-block and leaves its destination unchanged; a zero-timeout readiness check is empty. This sequential experiment establishes consumption, not concurrent synchronization. |
| `NET-W06` | `NET-H04` | A zero-length UDP datagram returns zero and publishes its source address; an eight-byte datagram received into three bytes preserves prefix `ABC`. Windows must report `WSAEMSGSIZE`; the selected POSIX profile reports three. A following empty receive proves the remainder was discarded. Peeking `PQ` and then consuming it proves the next datagram and message boundary remain intact. |
| `NET-W07` | `NET-H05` | Windows uses same-process `WSADuplicateSocketW`/`WSASocketW`; POSIX uses `dup`. After the original native reference closes, the duplicate still sends one byte. Write shutdown produces peer EOF while reverse traffic remains usable. The duplicate is then explicitly closed. No ordinary `DuplicateHandle` assumption is made. |
| None | `NET-H06` | Retain the original endpoint through `dup`, close its original descriptor, and deliberately reuse that integer for an unconnected replacement using acquisition/`dup2` as necessary. Replacement `getpeername` fails while retained-original transfer reaches the original peer. This proves why an integer lookup cannot replace retained identity; it does not model a production readiness registration. |
| `NET-W08` | `NET-H07` | Native `socket` admits AF_INET stream/TCP and datagram/UDP with explicit and zero protocols. Stream/UDP mismatch is rejected. Observe socket type, TCP_NODELAY, reuse, keepalive, broadcast, buffer-size adjustment, disabled linger representation and receive timeout round-trip. Conflicting ordinary binds fail. Two SO_REUSEADDR binds characterize the host result. Windows additionally probes zero-flag `WSASocketW` and exclusive-address-use against a competing reuse bind. |
| `NET-W08b` | `NET-H08` | Nonblocking stream sends with small send/receive buffers reach would-block. Every native send return/error and every peer receive count is retained. Counts, sums, partial-progress flag and observed peer payload must agree. A short send is accepted if observed; its occurrence is not required on every run. No interrupted blocking-send or cancellation behavior is inferred. |
| `NET-W09` | None | An empty connected overlapped receive must be pending with an unsignaled event. `CancelIoEx` targets its exact `WSAOVERLAPPED`; the event becomes terminal; `WSAGetOverlappedResult` reports operation-aborted; the buffer remains unchanged. Failed-query byte-count and flag storage retain explicit sentinel/raw/validity observations and do not establish a transfer count. A subsequent synchronous transfer proves cancellation did not close the socket. Pending writes, IOCP/APCs, cancellation races, close-driven cancellation, and completion after guest cutoff remain separately gated. |

## Native differences and characterization fields

The acceptance logic in [tool/native_semantics.go](tool/native_semantics.go)
does not force POSIX observations to resemble Winsock. For example, Winsock
nonblocking connect starts with `WSAEWOULDBLOCK`, Darwin with `EINPROGRESS`;
failed connection readiness can occupy different sets; and truncated UDP has
different return/error conventions while preserving the copied prefix.

Darwin accepted-descriptor nonblocking inheritance is backed by the inspected
XNU `accept_nocancel` source, which copies the listening file flags to the new
file and sets `SS_NBIO` for `FNONBLOCK`; the selected Darwin predicate requires
inheritance. Linux `accept` is a separate profile and must not inherit it. The
source identity and documentation limits are in the [upstream inventory](upstream-sources.md).

Host accepted `TCP_NODELAY` is an explicit characterization value (zero or one),
not a platform-wide promised inheritance rule. Native SO_REUSEADDR double-bind
success versus address-in-use is also a bounded characterization alternative;
the actual retained observation is needed before choosing a compatibility policy.
`linger_value_raw` retains the native `l_linger` payload with linger disabled;
this default-value probe does not establish units for enabled Darwin linger or
equate `SO_LINGER` with `SO_LINGER_SEC`. Truncated-datagram sender storage is
reset before `recvfrom`, so a previous sender cannot masquerade as fresh output.
The validator does not prove an arbitrary coordinated substitution between
legitimate characterization alternatives was executed. Producer/source/receipt
binding and independent review remain necessary.

Ephemeral ports, native identities, successful stream segmentation, actual
buffer sizes, positive send totals, and observed partial writes can vary while
preserving their relationships. The timeout field may decrease on POSIX;
Winsock must leave its `timeval` unchanged. Numeric identities or measured
timings from one runner are not acceptance constants.

## Ownership and failure behavior

Each acquired native socket immediately enters a move-only `Socket` owner.
Move transfers the one close obligation. Explicit close exchanges the stored
identity for an invalid sentinel before calling the native API and does not
retry an error against a possibly reused number. This specimen uses ordinary
close configurations; it does **not** establish a production policy for
nonconsuming Winsock linger-close errors. Destructor errors make the process
fail, even if all scenario rows were emitted. Temporary listeners, accepted
connections, UDP endpoints and failed connection sockets remain owned on every
exception path. `NET-W01` deliberately uses the final Winsock cleanup as the
owner of its test socket's retirement and verifies the stale identifier after
reinitialization.

The pending receive owns its buffer, `WSABUF`, `WSAOVERLAPPED`, event, and socket
until independently observed terminal completion. If an assertion or watchdog
fails while native ownership might still be pending, `ExitProcess(2)` terminates
the specimen without unwinding that storage; the OS performs process teardown.
Normal completion releases the event only after the terminal result, then
proves subsequent socket usability. This is fixture failure containment, not
Forge's public process-retirement design.

Overlapped submission passes a null `lpNumberOfBytesRecvd` to `WSARecv`. The
subsequent result query initializes byte-count and flag outputs to distinct
nonzero sentinels and retains their raw values, validity, and unchanged flags.
`WSAGetOverlappedResult` returning false does not establish valid byte/flag
outputs. The validator therefore rejects a claim that those failed-query
outputs are valid and checks the characterization against the raw storage, but
does not infer zero transferred bytes from untouched output storage.

Failed native execution retains the exact ordered prefix of completed rows.
Each present row still receives the full semantic predicates. An incomplete
JSON row is an explicitly unsupported historical observation contract and is
rejected. A valid prefix, including an empty prefix, is not a successful native
profile: the receipt must separately identify the exact failed command/stage,
exit or timeout, and diagnostics. Compiler failure cannot be relabeled as a
native semantic observation. A failure after the full inventory (for example,
cleanup) remains failure.

## Controls and scope limits

Native controls cover live-identity aliasing, reused-descriptor reassociation,
readiness treated as a reservation, lost/invented progress, truncation payload,
incorrect stream EOF, failed connect treated as success, missing shutdown EOF,
zero datagram treated as terminal EOF, Boolean/integer substitution, incompatible
ABI, payload corruption with preserved counters, premature successful
overlapped completion, and invalid failed-query outputs promoted into valid
byte-count/flag observations. Positive controls change ports/identities coherently and
change valid stream segmentation. Their intended semantic rejection reasons are
retained by the qualification driver. Receipt/provenance and full-envelope
controls are separate layers.

This is a bounded reference campaign, not exhaustive Winsock conformance. It
does not qualify IPv6, DNS, raw/multicast/OOB traffic, imported sockets, connected
UDP filtering/ICMP behavior, positive-linger nonblocking close failure, reset
races, socket timeout expiration semantics, native signal interruption,
WSAPoll, kqueue/Dispatch event removal, shared duplicate notification routing,
overlapped writes, IOCP/APCs, or general concurrent guest execution. Those named
obligations remain in the architecture report's verification ledger.

ASan/UBSan profiles instrument and exercise this standalone translation unit.
They do not instrument Winsock, Darwin libraries/kernel, peers outside this
process, or production Forge. Local Linux sanitizer execution is portability
evidence only. No throughput, zero-overhead, race-freedom or universal transport
closure claim follows from these observations.
