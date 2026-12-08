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
`platform`, and `values`. Schemas 1 and 2 use integers, Booleans, strings, and
integer arrays; the validator rejects numeric/Boolean coercion, unknown fields,
duplicates, omitted fields, reordered scenarios, and incompatible ABI profiles.
Schema 2 names the retained nonlistener observations without presuming failure
and adds the Darwin-only retained-port refusal case. The registered producer's
source binds the permitted schema; changing a historical row's schema cannot
substitute the new scenario inventory for the original one.

Every `*_return`/`*_error` pair captures the immediate native return and native
thread error after the producer cleared that error before the API call. The raw
error is retained even on success; it is not assumed to be meaningful guest error
state. Winsock startup returns its error directly. Socket identifiers are
canonical decimal strings so pointer-width `SOCKET` values are not truncated to
signed integers. Native descriptor values are observations, not resource IDs.
Their representation is profile-specific: Darwin and Linux descriptors must
fit a nonnegative signed 32-bit integer; Windows SOCKET preserves its unsigned
64-bit representation and excludes INVALID_SOCKET. A coordinated oversized
descriptor control preserves distinct identities while exceeding the POSIX
width, and is rejected. Its historical-envelope counterpart updates raw stdout
and normalized observations and recomputes the receipt digest; rejection must
reach the native descriptor-width predicate. A separate Windows variability control preserves the
wider SOCKET representation; it is synthetic validator input, not evidence
that the native provider allocated those particular values.

Windows TCP_NODELAY and SO_KEEPALIVE queries additionally retain the API
level/option, four-byte offered extent, actual returned extent, raw four-byte
storage, native return/error, and separately decoded semantic value. Only these
named Windows Boolean options admit a one- or four-byte result; ordinary integer
queries still require four bytes. Decoding reads only the returned extent, with
`memcpy` for a native integer, and does not assume anything about bytes beyond
it. Unexpected results report all these fields in the failure diagnostic.
This corrects the first Windows producer's four-byte-only assumption without
weakening the Boolean default, inheritance or enabled-value predicates.
The [pinned Wine test matrix](upstream-sources.md) informed the experiment;
the qualified Windows capture below now records its actual returned widths.

No public network service or DNS resolver is involved. All traffic stays on
IPv4 loopback. Initial endpoint reservations bind with port zero; `getsockname`
supplies the assigned ports used by connection and competing-bind probes. A
bound non-listening socket retains its endpoint throughout the connection
attempt; Darwin can leave this attempt pending. The additional Darwin refusal
case retains an established accepted connection's local port after its listener
closes and verifies ordinary bind exclusion before probing a new connection.
Single-socket `select` calls provide bounded readiness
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
| `NET-W04` | `NET-H02` | Empty nonblocking accept fails; nonblocking connect may complete immediately or return the platform's pending error; successful completion requires write readiness, zero `SO_ERROR`, and the original listener's peer port. A separate retained bound nonlistener characterizes refusal or, on Darwin, an attempt still pending at the bounded observation. Initiation, readiness sets, `SO_ERROR`, and failed `getpeername` independently support the schema-2 observation tag. Zero `SO_ERROR` without readiness or a peer does not establish success. |
| None | `NET-H02b` (Darwin, schema 2) | Keep an established accepted socket and its original control peer; close only the listener. Verify an ordinary competing bind still reports EADDRINUSE, then attempt a fresh nonblocking connection to that retained local port. Require actual native refusal, write readiness, the terminal socket error and no peer. A control transfer proves the established connection remains usable. No unowned-port window or timing retry is used; an unexpected result fails qualification. |
| `NET-W05` | `NET-H03` | A one-byte send makes the socket readable; an intervening receive consumes that byte; a second receive returns would-block and leaves its destination unchanged; a zero-timeout readiness check is empty. This sequential experiment establishes consumption, not concurrent synchronization. |
| `NET-W06` | `NET-H04` | A zero-length UDP datagram returns zero and reports its sender port and address length; an eight-byte datagram received into three bytes preserves prefix `ABC`. Windows must report `WSAEMSGSIZE`; the selected POSIX profile reports three. A following empty receive proves the remainder was discarded. Peeking `PQ` and then consuming it proves the next datagram and message boundary remain intact. |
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

Host accepted `TCP_NODELAY` retains the raw native Boolean representation: zero
or one on Linux, zero or four on the selected Darwin profile. The inspected XNU
getter returns `t_flags & TF_NODELAY`, and `TF_NODELAY` is `0x00004`; four means
enabled. The set/readback probe therefore requires raw four on Darwin, while
the accepted-option observation remains a characterization of inheritance.
These raw values are not guest BOOL marshalling rules. Native SO_REUSEADDR double-bind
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

The retained `select` count cannot exceed the observed ready-set memberships.
Together with zero/nonzero consistency this requires exactly one for the
selected one-membership observations and zero for empty sets. The fixture does
not qualify the separate question of counting the same socket simultaneously
ready in multiple sets, or repeated socket entries inside a guest `fd_set`.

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

### Retained first Windows execution failure

The [first Windows receipt](evidence/windows-f4cfc24-failed/receipt.json),
`windows-release-f4cfc249ea77-run48085463811-attempt1`, records producer
`f4cfc249ea77f25c4431c8571d36a0ea489fad23`. Its build succeeded, then execution
exited with code 2 without timing out. The emitted `NET-ABI` and `NET-W01` rows
are a semantically validated completed prefix, not a successful Windows profile.

That prefix establishes the selected x64 SDK layouts and the specific W01
startup/error/cleanup observations. Two 2.2 startup requests succeeded, and the
recorded first-call version fields both contained 2.2. The intermediate cleanup
left the socket usable. The final cleanup succeeded,
a close without startup reported WSANOTINITIALISED, and reinitialization did
not revive the retired socket. The WSA/Win32 setters were visible through the
other API while the parent and child threads retained independent values.
This case had no pending socket operation at final cleanup, so it does not
observe cancellation or notification suppression during cleanup.

The following endpoint scenario failed before emitting `NET-W02`, with only
`integer getsockopt (native_error=0)` retained as its diagnostic. The original
helper did not record the option, native return, returned length or raw value.
Consequently this receipt does not establish which option failed its predicate
or the actual Boolean result width. The pinned Wine tests identify a concrete
four-byte-only observer assumption to correct; the revised fixture records
the missing fields so a new capture can characterize the selected Windows
provider. That correction does not relabel the original failed outcome or
qualify any unexecuted scenario.

### Retained first Darwin semantic failure

The [first Darwin release receipt](evidence/darwin-release-f4cfc24-failed/receipt.json),
`darwin-release-f4cfc249ea77-run48085463513-attempt1`, records the same original
producer. Compilation and native execution succeeded, and all ten schema-1
rows were emitted. Qualification failed at `NET-H01` because the original
predicate admitted only zero or one for accepted TCP_NODELAY; the raw result
was four. `NET-H07` independently recorded four after enabling TCP_NODELAY.
The pinned XNU getter establishes why this is a native Boolean representation
difference, not an invalid socket option value.

`NET-H02` also exposed an invalid refusal assumption: the retained bound
nonlistener's connect returned EINPROGRESS, select returned no readiness at its
bounded observation, SO_ERROR was zero, and getpeername reported ENOTCONN.
This establishes an attempt still pending at that observation, not refusal and
not successful connection. Pinned XNU source drops input for the existing
CLOSED TCP control block; holding the bound socket does not force a refusal.
Schema 2 retains this experiment with neutral field names and separately
attempts `NET-H02b` for actual asynchronous refusal.

Historical validation preserves the original failed outcome and exact rejection,
while applying the reviewed characterization predicates to every recorded row.
Neither the new predicates nor the proposed additional experiment convert the
original receipt into a successful native profile.

### Retained second Darwin semantic failure

The [second Darwin release receipt](evidence/darwin-release-1bb869a-failed/receipt.json),
`darwin-release-1bb869aef76e-run48092052839-attempt1`, records producer
`1bb869aef76ee64ef7f4260243d65ec5bba1a964`. Native execution returned zero and
emitted all eleven schema-2 rows. The original validator rejected `NET-H02b`
because it required getpeername to report ENOTCONN (57), while the actual
post-refusal result was `-1/EINVAL (22)`. The receipt remains a semantic failure.

The other H02b observations establish the targeted behavior independently:
the accepted connection retained its original listener port, closing the
listener succeeded, the competing ordinary bind reported EADDRINUSE (48), and
the fresh connection began with EINPROGRESS (36). Select returned one write
membership without exception readiness; SO_ERROR reported ECONNREFUSED (61).
The original control connection still transferred `A`. The failed peer query
is not the sole evidence of refusal. `NET-H02` separately retained the pending
nonlistener result: no readiness, SO_ERROR zero and getpeername ENOTCONN (57).
Independent per-row replay found no other predicate mismatch in the capture.

The [pinned XNU sources](upstream-sources.md) explain the phase distinction.
getpeername checks whether both directions are closed before its ordinary
unconnected-state check, returning EINVAL for the former and ENOTCONN for the
latter. TCP refusal records ECONNREFUSED and enters transport disconnection;
consuming SO_ERROR does not reopen the directions. The revised selected H02b
predicate admits a failed query with EINVAL or ENOTCONN only alongside the
independent retained-port, readiness, ECONNREFUSED and control-transfer proof.
H02's pending case retains its strict ENOTCONN predicate. The native specimen
and its observations are unchanged.

XNU has deferred TCP-close paths, so the interval between recorded refusal and
settlement of closed-direction flags can expose either peer-query phase. The
retained receipt observed EINVAL (22); the ENOTCONN (57) alternative is
source-backed characterization, not an additional native observation. A positive
control varies only that error while preserving all independent refusal facts;
a negative control substitutes unrelated EBADF (9). This admits the named
phase variability without treating every error as compatible. Native descriptor
ownership survives these transport-state changes until its owner closes it.

Historical validation must retain the exact original rejection and failed
outcome, validate all eleven rows under the reviewed characterization, and
independently reproduce the old expected-ENOTCONN predicate. A subsequent
successful capture is required for the current complete Darwin profile gate;
the historical correction does not turn this failed receipt into a pass.
Changing that historical receipt's peer error to 57 still invalidates its
recorded failure, because the original rejecting predicate would then pass,
even though 57 is an admitted alternative for a new current-profile observation.

### Qualified Windows schema-2 observations

The [Windows schema-2 receipt](evidence/windows-1bb869a/receipt.json),
`windows-release-1bb869aef76e-run48092052698-attempt1`, records producer
`1bb869aef76ee64ef7f4260243d65ec5bba1a964`, successful execution and semantic
qualification of all eleven rows. The following are observations of that
selected native Windows x64 profile. They do not establish translated Forge
behavior or qualify a different Winsock provider.

| Case | Retained native result | Architectural implication and limit |
| --- | --- | --- |
| W01 initialization and errors | Both startup calls returned zero; the first recorded version/highest fields were `0x0202`. Nonfinal cleanup left SO_TYPE usable; final cleanup followed by reinitialization left the old socket invalid. WSA and Win32 setters affected the other API's read while parent and child values remained independent. | Occurrence startup accounting, thread-facing error policy and socket retirement have distinct scopes. This cleanup case contained no pending operation. |
| W02 accepted state | Accepted TCP_NODELAY was one. The query offered four bytes, returned one, and retained storage `01a5a5a5`. An empty receive on the accepted socket returned `-1/WSAEWOULDBLOCK (10035)` after its listener had been made nonblocking. Local/peer ports matched their original listener/client relationships. | Selected mode/option inheritance is observed. The three bytes outside the returned extent are not a returned integer payload; notification inheritance is untested. |
| W03 stream progress and EOF | Send returned five; receives returned `[2,3]` with payload `abcde`. Write shutdown succeeded, the next positive-length receive returned zero, and a subsequent zero-length receive at EOF also returned zero. Zero-length send returned zero. | Preserve stream progress and distinguish EOF using the operation/state contract. This does not settle zero-length receive behavior in other states or demonstrate a short native send. |
| W04 connection completion | Both connect initiations returned `-1/10035`. Success produced write-only readiness, SO_ERROR zero and the expected peer. The retained nonlistener produced exception-only readiness, SO_ERROR `10061` and getpeername `-1/10057`. | Pending initiation, successful establishment and refusal require separate observations. The Windows failure mask differs from ordinary native write/error readiness. Recorded timevals were unchanged; they are not elapsed-time measurements. |
| W05 readiness invalidation | After reading the one available `R`, the next receive returned `-1/10035` and left its destination unchanged; zero-time select returned zero with empty sets. | Readiness is consumed by intervening work and cannot reserve a successful subsequent receive. The schedule is sequential, not a synchronization test. |
| W06 datagrams | A zero-length datagram returned zero with the correct sender port and source length 16. Receiving `ABCDEFGH` into three bytes returned `-1/WSAEMSGSIZE (10040)` while publishing `ABC` and the sender port. The remainder was absent; `PQ` could then be peeked and consumed intact. | Failure can coexist with committed receive effects. A zero UDP result is a message, not stream EOF. Connected UDP, UDP shutdown and general datagram submission failures remain outside this case. |
| W07 duplicate and shutdown | Same-process WSADuplicateSocketW/WSASocketW succeeded. Closing the original returned zero; its duplicate still sent `D`. SD_SEND caused peer EOF while reverse `B` transfer remained usable; closing the duplicate returned zero. | Reference removal, transport half-close and connection lifetime differ. This does not qualify cross-process duplication, shared event registrations, positive-linger close failure or the wire effects of the final close. |
| W08 options and binds | TCP_NODELAY default/enabled and SO_KEEPALIVE default queries returned one byte from four offered, with `00a5a5a5` or `01a5a5a5` raw storage. Ordinary conflicting bind returned `10048`; two SO_REUSEADDR binds succeeded; exclusive use rejected a competing reuse bind with `10013`. Stream/UDP mismatch returned `10043`. | Decode the returned extent and preserve operation-specific errors. The bind observations describe the controlled loopback actors; they do not promise host-wide isolation or general wildcard/address-reuse equivalence. |
| W08b backpressure | Thirty-four 65,536-byte sends succeeded before `-1/10035`; total reported progress and subsequent peer receive total were both 2,228,224 bytes. Every received byte matched; no short send was observed. Both socket buffer queries reported 4,096. | Buffer option values do not supply a hard upper bound on aggregate reported send progress. Preserve actual positive counts; this case makes no throughput or Windows short-send claim. |
| W09 cancellation | Empty WSARecv returned `WSA_IO_PENDING (997)` with an unsignaled event. Targeted CancelIoEx succeeded; the event signaled; WSAGetOverlappedResult returned false with `995`. The byte-count storage changed to zero, while flag storage retained its sentinel. Both outputs remained marked invalid; the receive buffer was unchanged and a later `C` transfer succeeded. | Terminal cancellation, output validity and continued socket usability are separate facts. A written zero in an invalid output is not an established transfer count. Pending writes, cancellation races and close/process-driven cancellation remain gated. |

The creation observations distinguish APIs and flags. `socket` admitted the
four tested IPv4 combinations: stream with protocol zero or TCP, and datagram
with protocol zero or UDP. WSASocketW with zero flags was tested with explicit
TCP and UDP; ordinary fixtures used WSA_FLAG_OVERLAPPED with explicit transport
protocols. This is not native qualification of every Cartesian combination of
API, zero/explicit protocol and creation flags.

The raw three-byte `a5` suffixes above happened to remain unchanged in this
capture. The predicates do not require that suffix for a one-byte result: those
bytes lie outside the returned extent. Conversely, W09's changed byte-count
storage is retained as a raw effect even though the failed result does not
authorize interpreting it as a valid count.

After this capture, the selected Windows refusal predicate was strengthened
to require exception readiness without write readiness. A focused corruption
control changes the recorded write flag to true. The original receipt already
has the required exception-only result; stronger historical revalidation does
not change its producer, native bytes or outcome and requires no native recapture.
This mask rule applies to the controlled failed-connect case, not every socket
state or a socket with independently pending out-of-band data.

Historical identity validation was also strengthened after producer
`4c8fdb42c71f4bb07a7f857620c34bd5ce498108` was published: canonical decimal text
alone is insufficient when a Darwin/Linux native descriptor exceeds INT32_MAX.
The recorded identities already satisfy their native profile's bounds. This
validator-only check changes neither the native producer nor retained receipt
bytes and does not require native recapture.

### Qualified Darwin release and ASan/UBSan schema-2 observations

The third producer's [release receipt](evidence/darwin-release-4c8fdb4/receipt.json)
and [sanitizer receipt](evidence/darwin-asan-4c8fdb4/receipt.json) each record
successful qualification of all eleven schema-2 rows at producer
`4c8fdb42c71f4bb07a7f857620c34bd5ce498108`. In both captures, build and execution
returned zero, neither timed out, and both stderr streams were empty.

| Profile | Exact capture identity | Job / artifact | Registered receipt SHA-256 |
| --- | --- | --- | --- |
| Darwin release | `darwin-release-4c8fdb42c71f-run48100355342-attempt1` | `147599706632` / `16189637355` | `eb831a289d688ae1a04797d6420d639a1c7a8256f6a3e854a8bc051710a1d338` |
| Darwin ASan/UBSan | `darwin-asan-4c8fdb42c71f-run48100355342-attempt1` | `147599706644` / `16189211837` | `cbe030efbb6d0c7c962c4809ad90880f78532ab06aeb72d4fa4a432f43c7d457` |

The [hosted provenance](hosted-provenance.json) binds each capture to its
separate job and artifact in run `48100355342`, attempt 1. Each original ZIP
receipt member is byte-identical to its retained receipt. The capture and
upload steps succeeded while the surrounding CI jobs were still running.
Their success does not assert that ordinary Forge CTest or the final
regression gate passed.

Both hosts reported macOS 26.7.2, build 25G332, on ARM64, with Xcode 26.6 build
17F113, Apple clang 21.0.0 and macOS SDK 26.5 build 25F70. Both builds use the
explicit SDK path. Release uses `-O2` without sanitizer instrumentation. The
sanitizer build uses `-O1 -g -fsanitize=address,undefined`,
`-fno-sanitize-recover=all` and `-fno-omit-frame-pointer`; its execution uses
`ASAN_OPTIONS=detect_leaks=0:halt_on_error=1` and
`UBSAN_OPTIONS=halt_on_error=1:print_stacktrace=1`. This qualifies the selected
standalone instrumented specimen and executed paths; leak detection is
disabled, and kernel, system-library, race and production Forge correctness
remain outside the instrumentation contract.

Both captures recorded the following results. Their UDP sender ports differed
while each source-port relationship remained valid; equality between runs is
not a qualification requirement.

| Case | Retained native result | Architectural implication and limit |
| --- | --- | --- |
| ABI and H01 accepted state | Native descriptors were four bytes, pointers eight, and `sockaddr_in.sin_family` was at offset one. Accepted local/peer ports matched the retained listener/client relationships. Accepted TCP_NODELAY was raw four and the accepted descriptor was nonblocking. | Guest Windows layouts and native Darwin layouts require conversion. The selected accepted-state inheritance is observed; guest ABI marshalling and notification inheritance are untested. |
| H03a stream progress and EOF | Send returned five; receives returned `[2,3]` with `abcde`. Zero-length send returned zero. Write shutdown succeeded and the next positive-length receive returned zero; zero-length receive at that EOF also returned zero. | Preserve reported stream progress and directional EOF. This does not settle zero-length receive behavior in other states or the wire effects of final close. |
| H02 success and pending attempt | Successful connection began with `-1/EINPROGRESS (36)`, then write-only readiness, SO_ERROR zero and the expected peer. The retained bound nonlistener also began with EINPROGRESS, but its bounded select returned zero with empty sets; SO_ERROR remained zero and getpeername returned `-1/ENOTCONN (57)`. | An initial pending result and SO_ERROR zero do not establish successful connection. The nonlistener attempt remained pending at this observation; no later timeout or refusal was observed. |
| H02b controlled refusal | After listener closure, the established anchor retained its local port and a competing bind failed with EADDRINUSE (48). A fresh connection began with EINPROGRESS, then write-only readiness and SO_ERROR `ECONNREFUSED (61)`. getpeername returned `-1/EINVAL (22)`; the original control connection still transferred `A`. | Writability also accompanies connection failure. Retained-port, error and control-transfer observations jointly establish the refusal while the anchor connection survives. Only peer error 22 was observed here; the admitted 57 alternative remains source-backed phase variability, not a second native observation. |
| H03 readiness invalidation | Read readiness preceded receipt of `R`. The next nonblocking receive returned `-1/EWOULDBLOCK (35)` with its destination unchanged; zero-time select returned zero. | Readiness is an observation that intervening consumption can invalidate. This sequential schedule does not qualify concurrent synchronization. |
| H04 datagrams | The zero-length datagram returned zero with the expected sender port and source length 16. The eight-byte datagram received into three bytes returned three with prefix `ABC` and the sender port; its remainder was absent. The following `PQ` could be peeked and then consumed intact. | Darwin's truncation return differs from Winsock's WSAEMSGSIZE result while both cases consume the datagram. Zero-length messages remain distinct from stream EOF. Connected UDP and UDP shutdown remain gated. |
| H05 and H06 retention and reuse | Closing the original descriptor left its duplicate able to send `D`; write shutdown produced peer EOF while reverse `B` transfer still worked. In the reuse case an unconnected replacement occupied the original descriptor number, while the retained duplicate still sent `I` to the original peer. | Descriptor-number reuse, retained connection identity and transport half-close are distinct. These observations do not authorize late lookup, imported-socket sharing or a universal close policy. |
| H07 options and binds | Enabling TCP_NODELAY read back raw four. Both ordinary conflicting bind and the tested double SO_REUSEADDR bind returned EADDRINUSE (48); stream/UDP protocol mismatch returned 41. The receive-timeout payload read back zero seconds and 200,000 microseconds; linger was disabled. | Native Boolean representation, bind policy and option payloads need operation-specific adaptation. The timeout probe observes configuration, not expiration; disabled linger does not qualify enabled linger units or close behavior. |
| H08 short progress and backpressure | A 65,536-byte request returned 4,096; the next send returned `-1/35`. The peer received exactly 4,096 matching bytes. Buffer queries reported send 4,096 and receive 265,408. | A positive short send commits that amount of progress despite a larger request; the later would-block result must not erase or replay it. Buffer settings do not provide a universal transfer bound or throughput measurement. |

The native source remains SHA-256
`83b2a9878a9bdb046f3c204c28872545dae00887db22b43be8d353459dd5b986`, identical to
the second producer's specimen. Both new successful captures use the corrected
characterization predicates without rewriting the earlier failed Darwin receipts.
They establish the selected `darwin-release` and `darwin-asan` native profiles.
The final exact-head ordinary CI and hosted regression gate remain independent
obligations; neither capture substitutes for those repository checks.

## Controls and scope limits

Native controls cover live-identity aliasing, reused-descriptor reassociation,
readiness treated as a reservation, lost/invented progress, truncation payload,
incorrect stream EOF, failed connect treated as success, missing shutdown EOF,
zero datagram treated as terminal EOF, Boolean/integer substitution, incompatible
ABI, payload corruption with preserved counters, premature successful
overlapped completion, and invalid failed-query outputs promoted into valid
byte-count/flag observations. Additional controls reject an invented readiness
count, an unadmitted Windows Boolean result width, and raw/decoded option
disagreement. Native identity controls also reject values outside the selected
descriptor representation while preserving Windows SOCKET width. The selected Windows refusal control rejects invented write
readiness alongside its failure exception. Positive controls change ports and
identities coherently and change valid stream segmentation. Their intended semantic rejection reasons are
retained by the qualification driver. Receipt/provenance and full-envelope
controls are separate layers.
Schema-2 controls also reject a connection-state tag unsupported by its native
observations. The Darwin retained-port controls reject lost bind exclusion,
invented connection success, reassociation of the retained anchor, and a cleared
enabled-option flag. They also reject an unrelated post-refusal peer-query
error while accepting the source-backed EINVAL/ENOTCONN phase variation only
with the complete independent refusal proof intact.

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
