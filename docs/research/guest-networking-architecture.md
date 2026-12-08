# Guest networking architecture

## Status and recommendation

**NET.1 — architectural research and isolated experimental qualification.**
Windows x64 → native macOS ARM64 remains the sole implementation target. Every
NET-D decision and NET-I invariant below is **proposed pending IO.2a**. This
report implements no Winsock API, changes no public ABI and replaces no MEM,
EXEC, CONC, RTP or resource authority.

Recommend **Windows-owned socket and transport semantics backed by concrete
Darwin socket mechanisms** (alternative B). Reuse IO.1a resource ownership and
IO.1b operation lifecycle, specialize Windows ABI conversion statically, and
give native descriptors explicit owners. A native socket is a capability used
by this design, not the guest SOCKET namespace or its complete semantic state.
Do not select a universal event loop, socket interface, provider catalogue,
worker pool or network isolation layer before a named consumer needs one.

The first useful consumer is a managed IPv4 TCP client/server or UDP exchange
using synchronous **nonblocking calls and bounded select observation**. This
requires neither IOCP nor concurrent guest execution. A blocking extension can
use concrete native nonblocking operations plus a synchronous wait loop, or
qualified direct blocking calls; its wait, cancellation, MEM and terminal-drain
obligations must be satisfied first. A synchronous API does not imply that a
native blocking call is the only implementation.

### Evidence and baseline

Production audit: **`20b0d8d984ec8a35e253c034d59194d252bf93bb`**.
[Pinned source audit](guest-networking-qualification/source-audit.md) and its
[47-file hash manifest](guest-networking-qualification/source-audit.json)
record the exact implementation and dependency identities. IO.1a/#61,
IO.1b/#64 and FS.1/#66 are merged ancestors of this baseline; their proposed
research decisions retain that status. In particular, IO.1b's strengthened
synchronous original-binding contract and IO-I14/15 govern the proposal.

The [qualification package](guest-networking-qualification/README.md) separates
native Windows, native Darwin, Linux portability and logical-model evidence.
The [original validation record](guest-networking-qualification/validation.md)
records the NET.1 native profiles, failures and producer applicability. The
[NET.1a validation record](guest-networking-qualification/net1a-validation.md)
records strengthened model qualification, evidence preservation and current CI.
The [semantic assessment](guest-networking-qualification/semantics.md) and
[upstream source inventory](guest-networking-qualification/upstream-sources.md)
identify documented contracts and reference implementations. Native fixtures
are not production Forge differential tests. A model is not a native networking
implementation or proof of concurrency correctness.

The [NET.1a corrections](guest-networking-qualification/net1a-review.md) add a
separately captured schema 3 lifecycle model, explicit execution-diagnostic
policy and qualified Go build inputs. Historical native discoveries, the
production audit, proposed NET-D/NET-I ledgers and consumer gates are unchanged.

| Label | Meaning |
| --- | --- |
| Source-observed | Read at the pinned Forge/upstream revision; no claim of execution |
| Documented | Named Microsoft, Apple or other primary contract, with applicability limits |
| Native-observed | An observation semantically validated at its recorded stage for the exact producer, host, compiler and instrumentation; a failed capture establishes only its validated completed prefix |
| Model-qualified | Independent logical transitions accepted by replay and corruption controls |
| Proposed | Design inference awaiting IO.2a; not adopted support |
| Gated | Explicit missing qualification or implementation; never filled by a different platform's result |

## 1. Existing implementation and authority

Forge recognizes `ws2_32.dll` during dependency classification but has **no
Winsock service binding**. The only current native socket path is socket-backed
captured standard-stream output: managed registration duplicates host standard
descriptors into `darwin::Descriptor`; guest `WriteFile` validates through the
service catalogue/MEM helpers, stages bounded chunks, and uses `send` for a
socket-kind stream. The output-specific Win32 error mapping and write-all loop
are not Winsock semantics. Socket creation, receive, connect, accept, addressing,
guest readiness and Winsock initialization are absent. [Source audit]

`WindowsProcessState` owns Windows occurrence state; `LoadedProcess` owns it
alongside `ProcessImage`. Core `Thread` owns guest last-error/invocation state.
`AddressSpace` owns allocations/backing/views and checked memory. The current
managed run releases captured descriptors before public EXITED/FAULTED and
returns BUSY from process close while RUNNING. Extending these owners is a later
consumer change, not justification for a separate networking process manager.
Build downloads, compiler dependency lookup and development-container network
settings do not establish guest networking support. [Source audit]

## 2. Socket identity and ownership

These distinctions do not demand one class per row. Concrete state may be
composed in one resource while its identities and obligations remain distinct.

| Identity | Owner, equality and validity | Dependencies and retirement |
| --- | --- | --- |
| Guest SOCKET binding | Windows process occurrence + namespace entry incarnation; the numeric pointer-sized value is interpreted only in that context. Equal integers across occurrences or generations do not identify the same binding. | References a socket resource with an admitted profile. Consuming close removes that entry once; a nonconsuming failure keeps it live. Do not reuse ordinary HANDLE pseudo-values/encoding or call CloseHandle implicitly. |
| Socket resource | Windows socket-family owner; stable internal incarnation independent of ABI width and native fd. | Holds transport/provider policy, connection/read/write state, guest blocking mode, guest-reference membership and applicable acquisition/operation obligations. Retained storage alone grants no new operation or publication. |
| Native descriptor | Concrete Darwin move-only owner; fd meaningful only while that owner's incarnation exists. | Owns exactly one native close obligation. Shared native open state is explicit. No delayed callback or cleanup looks up a reused integer. Forge-owned native borrowers/callbacks must finish before destruction; kernel TCP state may persist after a legitimate descriptor close. |
| Transport endpoint | Socket-family state backed by native kernel endpoint; identity is not just address/port tuple. | Local address may be implicit or ephemeral; UDP can change peer association. Retains protocol, family and native owner. Address equality never deduplicates endpoints. |
| Connection | TCP connected-stream incarnation, independent read and write directions; accepted connections are distinct from the listener. | Shared by admitted aliases when the platform contract requires it. Shutdown and peer EOF/reset can outlive one guest binding and precede resource destruction. No independent second copy of kernel TCP state is maintained. |
| Provider/runtime identity | RTP-selected Winsock provider identity plus guest process/runtime occurrence, not native host-global startup state. | A bounded built-in TCP/UDP provider needs no catalogue. All bindings in one select call must meet the selected provider contract. Provider cleanup cannot close another occurrence's sockets. |
| Operation | Scoped admitted call identity; IO.1b retained operation identity when independent native, buffer or completion obligations escape. A nonblocking connect attempt may instead have an incarnation in socket-owned connection state. | Retains original socket/native owner and any required staging, MEM bindings and terminal/publication state. Escaping operation retirement follows all six IO.1b dimensions, not return or cancellation alone; a pending connection alone does not mandate a heap operation object. |
| Notification registration | Windows event/message policy owns the registration incarnation and target; concrete backend owns native subscription context. | Registration replacement, disarming, queued delivery and callback return are distinct. A reused SOCKET cannot inherit an old event merely because its integer matches. |
| Process and guest thread | Existing core/EXEC authorities. Winsock startup is process-occurrence scoped; error publication follows the admitted guest thread. | Admission and notification stop at their respective cutoffs. Native safety cleanup requires no guest execution. A retained occurrence or thread record cannot authorize execution. |
| Resolver result | Provider/occurrence allocation owner, represented by MEM-owned guest allocations and explicit free contract. | Native resolver storage is separately freed after conversion. Guest result release and process retirement settle each allocation once. |

### 2.1 Acquisition, publication and reuse

**Proposed NET-D02:** socket creation, accept and duplication are acquisitions
under IO-I15. Reserve bounded bookkeeping and target admission before external
work when possible. Bind successful native ownership immediately, then commit
or abort guest-reference publication under the resource/target retirement
ordering. If an earlier admitted acquisition may still publish, preserve its
required socket/provider semantic state until commit or abort. If semantic
retirement wins, reject publication even while resource storage stays retained.
A successful accept can establish a remote connection even if guest
publication fails. Closing that unpublished accepted socket settles ownership;
it does not undo the accepted connection or peer observations.

For every new operation, resolve `(occurrence, SOCKET, binding incarnation)`,
verify socket type/state and provider/host policy, and acquire the required
grant before lookup exclusion ends (IO-I14). A storage pin is insufficient.
Already admitted operations retain their original identity after binding
removal but do not acquire authority for a fresh send, duplication or new
guest handle. Native fd reuse follows the same rule without exposing its
integer as guest identity.

```mermaid
flowchart TD
  A["Socket or accept admission"] --> B["Bounded acquisition reservation"]
  B --> C["Native endpoint acquired"]
  C --> D{"Publication still authorized?"}
  D -->|Yes| E["Guest binding published"]
  D -->|No| F["Unpublished owner settled"]
  E --> G["Admitted operations retain original identity"]
  G --> H["Binding retirement and transport policy"]
  H --> I["Native borrowers drain"]
  I --> J["Final native release"]
```

Duplication is explicitly Winsock-specific. `WSADuplicateSocket` produces
protocol information for a target process to consume using `WSASocket`; it is
not an unrestricted serialization of a socket, nor equivalent to ordinary
Windows HANDLE duplication. Shared state/notification rules must survive that
operation. Cross-process duplication, ordinary HANDLE interoperation and native
socket import remain outside the initial profile. Native `dup` only adds a
close obligation to shared native state; it can postpone observable final
transport close. [Winsock semantics]

## 3. Winsock initialization, provider and error scope

Recommend a bounded Winsock 2.2 profile. Each successful `WSAStartup` increments
the guest process occurrence's initialization obligation; matched
`WSACleanup` calls decrement it, and only final cleanup invokes the relevant
process-wide socket cleanup contract. Keep negotiated version/result structure
per call, startup accounting per process occurrence, provider identity with RTP,
and per-socket or per-operation state with those owners. Independent embedded
guest occurrences must not share a host-global Boolean or accidentally tear
each other down. A future second provider needs coherent process registration
semantics rather than separate unrelated counters. [Winsock semantics]

`WSAStartup` returns its failure code directly. `WSAGetLastError` and
`WSASetLastError` have thread-facing semantics; `SO_ERROR` is a socket error
observation with its own consumption rules. Native `errno` must be captured
immediately, before cleanup/logging, and retained with operation/profile context.
Do not translate a Forge fault, host-policy rejection or runtime retirement
into an invented successful socket operation. WSA, Win32, CRT and native error
**domains** remain distinct. Whether Windows WSA and Win32 APIs alias one
thread cell is a separate measured policy; separate domains alone do not prove
separate physical storage. The retained Windows NET-W01 observation shows
both setter directions affect the other API's returned value in the selected
Windows profile, while parent and child threads retain independent values.
That observation is part of the validated prefix of the first capture, which
later failed before emitting NET-W02; it does not establish the later scenarios.
[Winsock semantics]

The same [retained NET-W01 prefix](guest-networking-qualification/evidence/windows-f4cfc24-failed/receipt.json)
records two successful 2.2 startup requests, an intermediate cleanup that leaves
the socket usable, final cleanup followed by WSANOTINITIALISED on close, and
WSAENOTSOCK for the retired identifier after reinitialization. No pending
operation existed during that cleanup; cancellation and notification behavior
are not inferred from it.

Final WSACleanup and process retirement differ. Cleanup is a guest Winsock
operation that can leave the process executing and allow later reinitialization;
process retirement closes execution admission permanently. Documented final
cleanup cancels outstanding Winsock work and suppresses specified event/message
or completion-routine notifications. Ordinary socket close has different
completion obligations. Neither permits abandoning native buffers or callback
contexts before their native last use. Exact IOCP/cleanup interactions remain a
consumer gate; no generic suppress-all-close notification rule is adopted.
[Microsoft WSACleanup](https://learn.microsoft.com/en-us/windows/win32/api/winsock/nf-winsock-wsacleanup)

## 4. Proposed initial capability profile

**NET-P0 is a candidate for IO.2b, not implemented support.** Bounds below are
explicit design limits for review, not inferred OS limits or performance claims.

| Dimension | Proposed first admission | Later gate |
| --- | --- | --- |
| Execution | Current managed primary guest thread; synchronous calls, no callback re-entry | General concurrency remains CONC-owned |
| Winsock | Version request 2.2, bounded balanced startup count, one built-in ordinary TCP/UDP provider | Other negotiation requests/results require their exact Windows reference profile; never pretend Windows rejects them generally |
| Creation via `socket` | `AF_INET`; `(SOCK_STREAM, 0 or IPPROTO_TCP)` and `(SOCK_DGRAM, 0 or IPPROTO_UDP)` | The four tuples are observed in NET-W08; no raw/provider-specific forms |
| `WSASocketW` | `AF_INET`, explicit `(SOCK_STREAM, IPPROTO_TCP)` or `(SOCK_DGRAM, IPPROTO_UDP)`, null protocol-info, group 0, selected `WSA_FLAG_OVERLAPPED` creation for synchronous use | Its zero-protocol/flag cross-products need their own qualification. No protocol-info imports, multipoint flags or overlapped API admission. The separately tested flags-zero creation does not broaden this selected first consumer. |
| Blocking mode | Guest nonblocking sockets for first transport slice; `ioctlsocket(FIONBIO)` explicitly maintains guest mode | Blocking mode is a distinct reviewed extension; creation starts with Windows default mode, and use must be configured before an operation that would block |
| TCP calls | `connect`, `send`, `recv`, `shutdown(SD_SEND)`, `closesocket`, local/peer queries; positive transfer-request lengths and flags 0 | Zero-length requests need their state-specific contract; SD_RECEIVE/SD_BOTH, MSG_PEEK/OOB/WAITALL and broader close/timeout behavior need individual gates |
| Server | IPv4 loopback or policy-admitted local address; `bind`, `listen`, `accept`; native-assigned ephemeral port allowed | Wildcard/external listeners require explicit embedding permission and binding-semantics evidence |
| UDP | Unconnected `bind`, `sendto`/`recvfrom`; flags 0, qualified controlled-peer exchange | Connected UDP `connect`/`send`/`recv`, filtering, destination override and UDP shutdown are extensions. ICMP/asynchronous error reporting needs NET-V14 qualification for both unconnected and connected modes. |
| Readiness | Windows fd_set decoding, at most 64 entries per set, null or distinct buffers, poll with zero timeout first | Positive/indefinite waits need EXEC/MEM drain and timeout contracts; custom larger FD_SETSIZE remains a profile extension |
| Resource budgets | Candidate 1,024 live socket bindings per occurrence; at most 64 KiB stream staging per call and IPv4 UDP payload at most 65,507 bytes | These are configurable profile bounds, not fabricated native errors. Exact exhaustion translation requires qualification |
| Configuration | `SOL_SOCKET/SO_TYPE` get; `SO_ERROR` get-and-clear; `SO_RCVBUF` and `SO_SNDBUF` get/set for TCP and UDP; `SO_KEEPALIVE` get/set for TCP; `IPPROTO_TCP/TCP_NODELAY` get/set for TCP. Exact returned widths, defaults and mutation effects require the matrix qualification. | All other options, including positive linger, address reuse/exclusivity, broadcast, timeout policy and advanced keepalive, gated separately |
| Host namespace | Explicit opt-in direct native networking in the host namespace | No automatic separate network namespace for each occurrence |
| Imports/duplication | Not admitted | State, alias, notification, ownership and host-policy contract first |

An out-of-profile request must be distinguished from a Windows-valid request
that failed natively. Admission can reject the unqualified feature with Forge's
diagnostic/unsupported policy; it must not invent a Windows error or claim full
Winsock compatibility. No production error code or public ABI is prescribed by
this research. Socket creation's Windows blocking default must not silently
become a guest nonblocking default merely because the backend uses nonblocking
fds. The initial consumer sets FIONBIO before operations that may wait.

### 4.1 Explicit extension gates

| Capability | Admission condition |
| --- | --- |
| Blocking TCP/UDP and select waits | Operation-specific deadlines/interruption, MEM A/B contract, no broad registry/process lock across native wait, and terminal-drain qualification |
| IPv6/dual stack | Windows ABI conversion, scope IDs and mapped-address rules, qualified V6ONLY default/options, host-policy endpoint representation and native differential cases |
| DNS | Owned guest result graphs/free contract, resolver errors, deterministic localhost fixtures, blocking/retirement strategy |
| Raw sockets | Privilege and host policy, packet/ABI semantics and native capability evidence |
| Broadcast/multicast | Explicit destination/interface policy, option widths, membership ownership and packet-delivery qualification |
| OOB/ancillary data | API-specific readiness, message/control layout, truncation and transport behavior |
| Scatter/gather | Overflow-safe bounded vector decode, source/destination authority and output ordering for every element |
| Provider extensions | Named extension, provider identity/discovery, signature/callback ABI and exact implementation contract |
| WSAEventSelect/WSAAsyncSelect/WSAPoll | Registration and event/message consumers, rearming/error rules, aliasing/inheritance and native mechanism qualification |
| Overlapped/IOCP/APC | IO.1b operation lifecycle plus original MEM bindings, notification carrier, EXEC entry and native drain gates |
| Registered I/O | Registration/buffer authority, completion queue lifetime and resource budgets for a named consumer |
| Socket duplication/import | Explicit sharing/admission/closure policy; no inferred ownership from fd alone |
| Remote filesystem | Separate FS namespace/cache/security consumer; not a prerequisite for sockets or synchronous local files |

## 5. TCP and UDP semantic state

### 5.1 TCP is a product of states

Track only guest-observable compatibility state that cannot be reliably derived
from a native result. Connection phase (created/bound/listening/connecting/
connected/failed/terminal), receive direction (open/peer EOF/reset/local receive
shutdown), transmit direction (open/local shutdown/reset), live guest bindings,
admitted operations and native ownership evolve independently. A single linear
`open → connected → closed` enum cannot represent these dimensions.

```mermaid
flowchart TD
  R["Socket resource incarnation"] --> C["Connection phase"]
  R --> D["Read and write directions"]
  R --> B["Guest binding membership"]
  R --> O["Operation obligations"]
  C --> P["Native transport state"]
  D --> P
  B --> A["New operation admission"]
  O --> N["Native owner and callback lifetime"]
  P --> N
```

A listener's accepted socket gets an independent connection identity, endpoint
observations and guest publication obligation. Windows documents inheritance of
listener properties including event/message registrations. Darwin inheritance
must be observed and, where different, explicitly reconstructed; no raw
`accept` result automatically satisfies Windows policy. Initial eventless
listeners reduce this obligation but do not erase it. [Winsock semantics]

Nonblocking connect initiation can return pending; a later call may report
already in progress, connected or failure depending on phase. After failure do
not silently reset an arbitrary socket into a reusable virgin state. Admit
reconnect/disconnect operations only under a qualified Windows contract.

Positive send count means the API reported progress, not peer delivery or
application processing. TCP receive returns available prefix, EOF only when a
nonzero stream receive observes graceful closure with no remaining bytes, or a
qualified error/reset. Zero-length request results are their own cases, not
proof of connection EOF. A later output fault preserves all already sent or
consumed data. Never retry a successful partial transfer as if no effect occurred.

The following conceptual view separates directions within one connected TCP
incarnation. Keep only compatibility state needed by the selected API; native
kernel transport state remains with its native owner. Reset transitions are
documented requirements with separate native/translated qualification gates.

```mermaid
flowchart TD
  subgraph Read["Receive direction"]
    R0["Read open"] -->|"Peer FIN"| R1["Buffered bytes may remain"]
    R1 -->|"Remaining bytes consumed"| R2["EOF on positive-length receive"]
    R0 -->|"Connection reset"| R3["Read error"]
    R1 -->|"Connection reset"| R3
  end
  subgraph Write["Send direction"]
    W0["Write open"] -->|"Local SD_SEND"| W1["Local send shutdown"]
    W0 -->|"Connection reset"| W2["Write error"]
  end
```

A read-side FIN leaves the write side usable under the selected transport
contract. Removing a guest binding, draining operations and releasing the last
native reference follow the separate ownership protocol in §2 and §5.3.

### 5.2 UDP is message-oriented

An unbound send can bind an ephemeral endpoint; connected UDP records a peer
association rather than establishing a TCP-style stream. Preserve datagram
boundaries, source-address publication and zero-length messages. A zero-byte
datagram receive is a valid consumed message, not stream EOF. Windows oversized
UDP receive can publish a prefix, discard the remainder and return
WSAEMSGSIZE; native Darwin receive results need different interpretation.
Use a mechanism capable of detecting truncation (such as bounded `recvmsg`
metadata) rather than assuming `count == capacity` proves truncation.
[Winsock semantics]

For submission, a datagram success represents one whole admitted message;
failure/oversize must not become an invented successful short datagram. Record
the actual return/error and committed effect. Fragmentation, ICMP-derived
errors in both unconnected and connected UDP, source filtering after
connect/reconnect, broadcast and shutdown require individual tests. In
particular, Windows recvfrom/sendto can report an earlier datagram's ICMP error
on a later call. Controlled live-peer fixtures do not qualify that behavior;
NET-V14 must establish the reporting API, consumption/readiness and native
mediation before claiming the corresponding production error profile. Do not
discard an unexpected native result, fabricate success or replay the earlier
send. A TCP byte-stream helper is not reusable as the guest UDP transfer policy.

### 5.3 Transport closure and native retention

| Event | Guest binding | Transport and outstanding work | Final owner |
| --- | --- | --- | --- |
| `shutdown(SD_SEND)` | Remains live | Send direction changes; queued progress/peer EOF follow protocol; receive can remain usable | Retained |
| Peer half-close | Remains live | Read EOF after queued bytes; reverse direction may continue | Retained |
| Consuming `closesocket` | Retires one admitted binding | Applies selected linger/cancel/last-reference policy; notifications may remain owed | Released only after native last use |
| Positive-linger nonblocking close failure | May remain live | Documented WSAEWOULDBLOCK does not initiate disconnect or consume the socket | Retained; do not retry an already consumed native fd blindly |
| Native duplicate release | Guest effect depends on contract | Another descriptor can keep transport alive; shared shutdown affects aliases | One close obligation settled |
| Final WSACleanup | Retires Winsock occurrence's applicable sockets | Cancels specified work with documented suppression; no general process exit | Drains native safety obligations |
| Process retirement | Closes new operation/publication/notification admission | Settles pending acquisition, waits and transport policy without guest callbacks | No newly allowed post-terminal network activity |

Native descriptor duplication is therefore not a universal solution to
close-during-operation safety. Retain the original owner plus explicit native
borrower accounting; if the API requires an earlier transport effect, request
the qualified shutdown/cancel action separately. Do not add shutdown merely to
accelerate cleanup if Windows close would preserve another alias's connection.
Abortive reset and positive linger remain separate native/guest gates.

## 6. Readiness and connection completion

Windows `fd_set` is count plus SOCKET array, not a POSIX bitmap; `nfds` is
ignored, timeout is an input structure not modified on return, and provider
compatibility matters. Decode the admitted guest layout through MEM, validate
count/overflow/duplicates/invalid sockets and retain each original binding.
Translate into a bounded native poll representation without indexing FD_SET by
a guest SOCKET or assuming a native fd fits FD_SETSIZE. Define result order,
duplicates and overlapping input/output behavior from the selected Windows
profile before production admission. [Microsoft select]

Read readiness can mean accept-able connection, data, stream EOF or reset.
Write readiness is neither a reservation of send capacity nor proof that an
arbitrary large blocking write cannot wait. Intervening operations can consume
data/capacity; every subsequent transfer reports its actual result. A select
result must never authorize MEM writes or attach to a replacement socket.

For pending connect, maintain a compatibility completion observation:

The synchronous nonblocking `connect` invocation can return WSAEWOULDBLOCK
while the socket retains its connecting-attempt incarnation and error state.
This does not by itself require a separately allocated overlapped operation.
Independently retained IO.1b state becomes necessary when native borrowers,
guest metadata, completion delivery or a worker outlive the call. Connection
state must still remain tied to the original socket and admitted attempt.

1. Retain the admitted connecting socket and native owner.
2. Observe native readiness/error indications without assuming success from
   writability alone.
3. Read native `SO_ERROR` under an operation-specific protocol when needed;
   record whether this observation consumes native error state.
4. Preserve the Windows-visible pending/failure/success state and error until
   the selected guest observation consumes it. Do not lose a failure by
   internally reading and clearing native SO_ERROR before guest getsockopt.
5. Place successful connects in the Windows write set and failed connects in
   the Windows exception set according to the qualified contract; a native
   poll/select error mask is not automatically the Windows exceptfds result.

Exact duplicate-set cardinality, empty sets, invalid timevals, pending errors
and failure-state re-observation are explicit consumer tests. A readiness
notification does not complete an overlapped transfer. [Microsoft select]

The native experiments separate a bound nonlistener from a refused connection.
Darwin NET-H02 retains a bound nonlistener and observes a still-pending attempt:
no selected readiness, zero SO_ERROR and ENOTCONN from getpeername. NET-H02b
retains an established endpoint after closing its listener, verifies ordinary
bind exclusion, and observes writability with ECONNREFUSED while the original
connection remains usable. Its subsequent getpeername returns EINVAL. Windows
NET-W04 instead observes exception membership without write membership on
refusal and WSAENOTCONN from the peer query. These are operation-and-state
contracts; neither EINVAL nor SO_ERROR zero has a context-free interpretation.
The [retained native findings](guest-networking-qualification/native-scenarios.md)
preserve the original validator failures and their complete observations.

Pinned XNU source explains both EINVAL for closed directions and ENOTCONN
before that native close state settles. The H02b predicate admits those two
peer-query failures only after the independent refusal proof; the alternative
ENOTCONN is source-supported variability, not an additional claimed observation.
The pending H02 case retains its own distinct predicate. [Winsock semantics]

### 6.1 Concrete Darwin mechanisms

| Mechanism | Observation and consumption | Registration/close/cancellation | Cost and compatibility boundary |
| --- | --- | --- | --- |
| Blocking POSIX call | Actual transfer result; other actors may still affect progress | Call-scoped context must survive; cross-thread close is not a portable cancellation contract | Minimal ordinary call path, but indefinite blocking and retirement need qualification |
| Native nonblocking call | Progress, no progress or operation-specific pending/error | Same authoritative descriptor; no escaping worker required | Good bounded first profile; translate EAGAIN/EINPROGRESS by operation and phase |
| Native select | Snapshot in native sets; susceptible to intervening consumption | Call-scoped sets and wait; bounded descriptor representation | Windows layout, nfds, timeout and connect exception mapping require mediation; fd-number ceiling matters |
| poll | Per-entry readiness/hangup/error snapshot | Call-scoped vector; original owner retained during wait | O(n) conversion/scan; avoids bitmap fd-number indexing; does not solve Windows pending-error semantics |
| kqueue | Filter-specific readiness, EOF/error/data observations | Registration identifies retained owner/incarnation; EV_DELETE/close and already retrieved events differ | Persistent registration costs; EOF can coexist with buffered data; stale user context must not be reused |
| Dispatch sources | Coalesced readiness callback, not completed transfer | Cancel prevents future delivery but in-flight handler must return; close in the cancellation-safe phase | Queue/context cost; native cancellation handler is a lifetime boundary, not guest APC/IOCP delivery |
| Operation-specific worker | Actual blocking result returned through owned operation state | Worker, buffer and callback context survive until terminal; cancellation may not interrupt syscall | Bounded worker count alone does not bound queued buffers or ensure drain; use only for a named unsupported native mechanism |

Apple documents that a dispatch source's descriptor must not be closed before
its cancellation-safe handoff: reused integers can cause an old handler to use a
different resource. Kqueue can report EOF while data remains. These are concrete
ownership and interpretation obligations, not reasons to standardize on either
mechanism for all I/O. [Apple kqueue]
[Apple dispatch cancellation]

### 6.2 Notification boundaries

WSAEventSelect and WSAAsyncSelect create Windows socket notification state and
affect nonblocking mode. WSAEnumNetworkEvents reads/clears recorded events and
their per-event errors according to its API; rearming is event-specific.
Replacing registration, closing a binding, duplicating the socket and accepting
from a registered listener need independent rules. Registration identity binds
the original socket/provider, guest target, native context and revision, not
just an event handle or descriptor integer. EXEC alone authorizes guest callback
or message consumer execution; CONC owns synchronization and wait ordering.
In particular, WSAAsyncSelect permits already queued messages after cancellation
or close. Retiring a registration stops new posting; an already-owned queued
message follows its separate API delivery contract and keeps original
provenance. It must not be reinterpreted through a reused SOCKET. The isolated
model's stale-readiness rejection is not a universal Windows queued-message
suppression rule.
No Windows message loop, generic event dispatcher or universal subscription API
is introduced. WSAPoll remains a separately qualified Windows consumer.

## 7. Asynchronous networking composes with IO.1b

Overlapped WSASend/WSARecv and datagram variants require independently owned
state before native submission can complete. An immediate successful native
outcome may still owe completion notification. A pending write may already have
committed a prefix and needs retained source/staging policy; a pending receive
may consume data before publication and cannot be replayed after a MEM fault.
WSABUF descriptor capture and payload lifetime are separate. Events, completion
ports and completion routines impose different notification/cardinality/thread
obligations. The representative native experiment is bounded; it does not
qualify every cancellation carrier or pending write behavior. [Winsock semantics]

| Existing IO.1b dimension | Networking refinement |
| --- | --- |
| Native execution | TCP/UDP progress and one operation's terminal result; not a socket-wide `done` flag |
| Cancellation | Target socket/operation/thread scope defined by the selected Windows API; request/acknowledgement do not imply terminal |
| Guest publication | Original buffer, address/length/count and OVERLAPPED bindings through MEM, preserving consumed/sent effects |
| Notification | Event/IOCP/APC-specific obligations, retained registration identity and EXEC admission |
| Native ownership | Original descriptor, send/receive storage, native structures, callback contexts and worker last use |
| Final retirement | All obligations settled once; native safety cleanup requires no guest code |

Closing an initiating socket binding does not automatically revoke an admitted
operation's storage, suppress all completion messages or authorize a new
operation. Process cutoff does deny guest delivery. Cancellation racing success
must preserve the actual terminal result. Imported or duplicated native
descriptors cannot be closed as a universal cancel mechanism because doing so
changes endpoint/alias semantics. No networking-specific second async lifecycle
is proposed.

## 8. ABI adaptation and memory authority

The [ABI assessment](guest-networking-qualification/semantics.md) distinguishes
pointer width, Windows LLP64 widths, protocol fields and Darwin native layouts.
SOCKET/INVALID_SOCKET are unsigned pointer-sized guest values; internal IDs need
not narrow for a later x86 guest. Windows sockaddr begins with a 16-bit family;
Darwin has length/family bytes. Windows timeval uses 32-bit long fields on x64;
native timeval differs. Linger, fd_set, WSABUF, WSAOVERLAPPED, option values and
length pointers must be decoded field-by-field or via explicitly qualified
layouts. Network byte order applies to protocol fields, not every surrounding
ABI integer. Signed input lengths must be rejected before unsigned conversion.

Every deferred synchronous operand must meet **IO.1b §5.4**, with either:

- **A: verified whole-call stability** of the actual admitted mapping, backing,
  view, permissions, relevant content and stack/execution metadata over all
  native waits and output publication; or
- **B: MEM-authorized identity-bound access** to the original admitted binding,
  revalidated atomically with each actual access under MEM's mutation ordering.

One guest thread, RUNNING state, retained storage, current address validity or a
post-hoc generation check does not independently prove either contract. MEM
remains the only authority. A replacement allocation at the same VA is never a
receive destination for an earlier admitted operation.

| Operand | Admission and retained obligation | Effect/publication ordering |
| --- | --- | --- |
| Send source | Validate signed length/extent and current read authority; bounded snapshot policy or original binding for each later chunk | Snapshot timing is API-profile-specific; do not read unrequested extra data or replay reported progress |
| Receive destination | Original writable binding/extent; native staging owns consumed bytes until publication settles | After native consumption, copy back only under MEM A/B; failure preserves consumption and reports fault, never reruns receive |
| Endpoint input/output | Family-specific bounded conversion; output sockaddr and length are independent admitted bindings | Select exact truncation/fault/length-update ordering before external effects |
| Transfer count/status | API-sized scalars, each with its own current access authority | Zero initialization, data copy, final count/error and notification order must match selected API |
| fd_set/timeval | Bounded count and multiplication; snapshot socket identity inventory; each output set admitted separately | Native snapshots are translated to original output bindings; timeout input preserved under Windows contract |
| Socket options | Exact guest payload type/size; signed result length and returned size validated independently | SO_ERROR consumption and any guest copy fault must preserve actual native state transition |
| WSABUF vectors | Bounded element count, sum/offset overflow checks, descriptor snapshot and per-buffer authority | Pending source/destination retention is not satisfied by retaining just the vector |
| OVERLAPPED/stack operands | Bind original metadata and stack/frame incarnation; no retaining pointers into expired guest or host frames | Native completion, guest publication and notification may settle at different times |

Initially reject unsupported overlap among data, address, length, option and
readiness outputs **before external effects**. Input-output aliasing may require
snapshots with an explicit order; no blanket all-or-nothing rollback is assumed.
Where native accept has already occurred, failed publication closes the owned
accepted descriptor but cannot retract the peer connection. This mirrors FS.1
committed create/write effects while retaining socket-specific semantics.

## 9. Options and error translation

The [bounded option and error matrices](guest-networking-qualification/semantics.md)
are the detailed ledger; each option includes guest level/id/representation,
scope, native mechanism, access and qualification limits. These constraints are
architecturally decisive:

- Guest FIONBIO and notification-forced nonblocking state are compatibility
  policy; a native backend may always be nonblocking without exposing that fact.
- Windows millisecond timeout payloads differ from native timeval. Timeout
  failure/partial-progress semantics are not just unit conversion.
- SO_ERROR has consumption effects. Preserve internally observed connection
  failure until the appropriate guest observation, without a competing shadow
  that can diverge from the authoritative connection record.
- SO_REUSEADDR and SO_EXCLUSIVEADDRUSE cannot be mapped by spelling to Darwin
  reuse options. Wildcard/specific bind interactions, address families, timing
  and unrelated native actors limit any cooperative emulation.
- Linger's units/layout/defaults and consuming versus nonconsuming close errors
  are independently qualified. The initial slice excludes positive linger.
- Socket buffer sizes may be clamped or reported differently; exact observed
  native values are characterization, not hardcoded portable expectations.
- Keepalive enabled state is distinct from advanced timing/probe options;
  TCP_NODELAY belongs to TCP, broadcast to UDP and V6ONLY to a later IPv6 gate.

The qualified Windows specimen offers four bytes to its named Boolean queries
but observes a one-byte returned extent. Darwin exposes enabled TCP_NODELAY as
the native flag value four. Decode type, offered capacity, returned extent and
semantic value separately; copying a host integer wholesale cannot preserve
the selected Windows output contract. [Winsock semantics]

| Failure domain | Preserve | Guest-facing decision |
| --- | --- | --- |
| Invalid API input | Exact parameter/type/range/flag and validation order | Qualified WSA error for that API; no native effect first |
| Outside admitted profile | Named capability/combination and provider identity | Explicit unsupported/admission diagnostic; do not claim native Windows fails identically |
| Guest-memory fault | MEM fault, original binding, actual stage and committed progress | Existing Forge fault machinery; not POSIX errno or fabricated socket success |
| Resource admission rejection | Binding/occurrence/operation grant and cutoff identity | Socket invalidity versus EXEC retirement distinguished |
| Native transport failure | Original errno, native return/count, mode, protocol and phase | Operation-specific WSA translation; e.g. connect EINPROGRESS is not recv EAGAIN |
| Readiness/pending | Original resource and observed readiness/connection phase | Pending/connect/error observation contract, not generic failure |
| Host access policy | Policy actor/rule/endpoint and whether any effect occurred | Separate embedding refusal; qualified API reporting must be selected explicitly |
| Exhaustion | Which socket/buffer/registration/native quota failed | Preserve acquired ownership; qualified WSAENOBUFS/EMFILE mapping where applicable |
| Process/thread retirement | EXEC cutoff and outstanding native obligations | No new guest execution/publication; safety settlement independent of guest execution |

Successful calls do not universally clear WSA error. Capture errors before any
logging or destructor changes native errno, retain native diagnostics separately,
and never use the existing WriteFile mapping for sockets. EINTR retry is safe
only where the selected call has committed no unreported effect and retry does
not repeat guest policy/admission. Positive progress must not be discarded.

## 10. Host networking and embedding policy

**Proposed NET-D09:** require explicit embedding permission for a named network
profile and endpoint policy. Compatibility admission and host permission are
both required. Neither implies the other. The initial profile deliberately
shares the host network namespace: loopback is the host's loopback, ports
conflict with unrelated applications and other guest occurrences, ephemeral
ports are allocated by the host, native interface/address visibility is real,
and separate guest processes are not isolated virtual machines.

| Action/authority | Proposed ownership and scope |
| --- | --- |
| Create socket | Embedder grants family/type/protocol/profile and resource budgets; Windows service still requires live startup/process admission |
| Bind/listen | Policy permits local endpoints, wildcard/interface scope and incoming exposure; native host port namespace arbitrates conflicts |
| Connect/sendto | Policy evaluates actual numeric destination; DNS answer does not itself grant endpoint permission |
| Accept | Listener grant plus inbound peer admission; rejected accepted endpoints still create cleanup and potentially observable peer effects |
| DNS/interface enumeration | Separate host resolver/information policy, no assumption that socket permission allows every resolver/query operation |
| Logging/diagnostics | Embedder owns content/privacy policy; preserve native error and identities without making full payload logging mandatory |
| Retirement | Existing EXEC/RTP/occurrence owner stops admission and settles native owners; networking cannot extend public terminal contract on its own |

Direct host networking is the primary mechanism. A restricted endpoint profile
can be checked at explicit admission boundaries without claiming a sandbox.
Brokered networking is justified only by a named need for namespace isolation,
untrusted policy enforcement, remote actor coordination or incompatible native
semantics. No proxy or virtual interface is implemented.

### Imported native sockets

Initial admission: **exclude arbitrary imports**, including borrowed and
duplicated sockets. Transfer may later be admitted only with a verified profile
describing family/type/protocol, connected/bound/listening state, guest mode,
options, registration absence/ownership, other aliases, shutdown rights and
exact final-close responsibility. Borrow keeps the host owner alive; duplicate
adds a close owner but shares transport/status; transfer moves one close duty
but does not prove no aliases or reconstruct missing Windows semantics.
Unilateral FIONBIO, option changes or shutdown can affect another owner.
Cooperative attestations and native inspection have different confidence and
must be recorded. This follows FS.1's imported-file principle without imposing
file sharing/cursor rules on sockets.

## 11. Address resolution and network identity

Provide a concrete next consumer: bounded `getaddrinfo`/`GetAddrInfoW` for numeric
addresses and controlled localhost records, followed by explicitly permitted
host DNS. Guest hints and linked result nodes use Windows layouts and guest
pointers. Allocate the result graph through the selected provider/MEM owner,
copy canonical names/address bytes with checked extents, then release native
resolver storage. `freeaddrinfo`/wide variants must route to the matching owner;
do not return native linked structures, allocator pointers or native error codes.
[Winsock semantics]

Track result identity/lifetime per occurrence; explicit free and process
retirement settle it once. Legacy hostent APIs introduce thread/provider-owned
reuse lifetimes and are separately gated. Name formatting/parsing can often be
isolated deterministic conversion consumers; address enumeration exposes host
interfaces and needs policy. Host search domains, hosts files and IPv6 ordering
are characterization limits, not automatically Windows equivalence.

Resolver calls may block and resist cancellation. An eventual worker must retain
its context and produce owned results after guest admission closes without
publishing or calling guest code. No Forge-owned native work/context may outlive
public terminal return under a new exception until EXEC/RTP/embedding explicitly
review it. Kernel transport state continuing after legitimate descriptor
release is not an escaped Forge callback or ownership obligation.
Qualification uses localhost/controlled fixtures; public DNS and Internet
services are not gates.

## 12. Concurrency and retirement ordering

Microsoft's closesocket contract forbids calling it concurrently with another
active Winsock function on that socket. The safety relationships below cover
Forge's internal admission, process retirement, native completion and retained
ownership races; they do not assert Windows compatibility for undefined guest
close-versus-call races. A returned pending overlapped operation has different
closure obligations from a simultaneously executing Winsock call.

| Relationship | Required ordering / remaining owner |
| --- | --- |
| Lookup vs close/submission | Original resource and socket-operation admission acquired under binding exclusion before native access; close cannot retarget it |
| Accept/connect vs publication | Acquisition is owned before success handling; publish under live target/resource semantics or settle unpublished native owner |
| Completion vs cancellation | One terminal outcome arbitration; request does not release buffer or erase positive progress |
| Registration vs fd reuse | Backend removes/drains registration and callbacks under its concrete lifetime contract; retained event identity cannot resolve a new fd |
| Shutdown vs transfer | Transport-direction policy orders actual effects; descriptor retention does not defer or invent shutdown |
| MEM revocation vs copyback | Original-binding validation and actual access are one MEM-ordered operation, not check-then-store |
| EXEC cutoff vs notification | Entry admission belongs to EXEC; native callback completion can retire storage without guest execution |
| WSACleanup vs process retirement | Separate Winsock and process cutoffs with once-only native settlement; no reinitialization resurrects an old socket generation |

Retirement closes listeners, settles pending connections, disposes accepted but
unpublished sockets, cancels or drains admitted receives/writes, disarms native
registrations and suppresses disallowed delivery. Resolver allocations and
import obligations follow their explicit owners. A native operation resistant
to interruption cannot simply be detached to make EXITED/FAULTED prompt. Either
the admitted profile provides bounded progress/interruptibility, terminal return
waits for safety settlement under the existing contract, or that operation is
not admitted. A future asynchronous retirement exception needs the existing
architectural review; NET.1 does not grant it.

No broad socket/process/registry lock spans a blocking native call, callback or
wait. No mutation-blocking MEM or execution lease may be retained where it
prevents required progress. A reviewed whole-call stability contract,
identity-bound capability or already admitted synchronous invocation may cover
its legitimate access/lifetime under MEM/EXEC/CONC rules; retention alone is not
permission. A retained native owner is distinct from those authorities.
Independent guest occurrences already share host actors; general concurrent
execution inside one occurrence remains CONC's separate gate.

## 13. Multi-guest stress tests and component ownership

| Hypothetical consumer | Stress result |
| --- | --- |
| Linux x86-64 guest | Sockets share ordinary guest FD namespace; dup/close/descriptor flags and shared open state are Linux policy. Reuse ownership/incarnation/operation mechanisms, not Windows SOCKET tables, WSA startup/errors or notification objects. |
| Linux poll/epoll | Readiness masks, registration keys, one-shot/edge behavior and fd reuse require Linux semantics; native kqueue is a backend, not an epoll contract. |
| Linux io_uring | Submission/completion identities and buffer registrations can refine IO.1b; do not manufacture Windows OVERLAPPED or completion-port state. |
| Linux cloning/inheritance | New descriptor-table references and shared state require a process/FD inheritance consumer and CONC/EXEC changes; no design here grants fork support. |
| Windows x86-32 | SOCKET/pointers and fd_set/WSABUF/OVERLAPPED fields narrow; internal resource IDs/ownership/transport states remain width-independent. Callback ABI and signed result extension must specialize explicitly. |
| Two Windows occurrences | Same numeric SOCKET or local port does not mean same guest resource. Shared host namespace can still cause bind conflicts; provider startup/cleanup is occurrence-scoped. |

| Mechanism | Correct owner / specialization |
| --- | --- |
| Stable resource/acquisition owner | Reusable IO.1a composition; no new registry |
| Retained operation and terminal settlement | Reusable IO.1b mechanism when a concrete pending consumer exists |
| WSA startup, SOCKET namespace, errors, events | Windows compatibility / RTP-selected provider state |
| Layouts, pointers, callbacks, return bits | Guest ABI adaptation; direct compile-time specialization for current x64 |
| TCP half-close vs UDP message state | Transport-family policy within socket resource; no universal byte-stream model |
| fd ownership, poll/kqueue/dispatch/syscalls | Concrete Darwin mechanisms independent of Windows policies |
| Endpoint permission and budgets | Embedding policy with explicit actor scope |
| Memory, execution and synchronization | Existing MEM, EXEC and CONC authority, referenced rather than copied |

Static functions, typed values and concrete owner composition can avoid virtual
dispatch on the initial path. Extract shared mechanics only when two consumers
demonstrate the same ownership contract. No speculative guest plugins or
universal socket interface is recommended.

## 14. Architectural alternatives and costs

| Dimension | A: direct native adaptation | B: Windows semantics + native owners (recommended) | C: more extensive mediation |
| --- | --- | --- | --- |
| Compatibility/transport | Small subset works; default error/layout/close assumptions leak | Explicit pending-connect, UDP truncation, option and closure policy | Can address selected broader namespace/actor gaps |
| Ownership/memory | Easy to conflate fd and SOCKET or retain raw guest pointers | IO-I14/15 plus MEM binding and native owner | Same obligations plus broker/message buffers |
| Blocking/readiness | Minimal calls; Windows exceptfds and native SO_ERROR consumption diverge | Concrete selected syscall/wait strategies with bounded translation | Extra queue/wakeup/copy path; still no automatic compatibility |
| Cancellation/completion | Native close is an unsafe universal shortcut | Reuses IO.1b dimensions and carrier-specific rules | Can isolate resistant calls, but requires process/retirement contract |
| Host policy | Host access inherited implicitly unless guarded | Explicit endpoint/profile admission, honest shared namespace | Stronger policy/namespace only if actually implemented and qualified |
| Multi-guest reuse | Native interface becomes accidentally universal guest API | Common owners, guest-specific semantics and ABI | Potential broad reuse with larger protocol and correctness surface |
| Performance/synchronization | Lowest initial code; hidden retries/locks can still cost | Lookup, bounded copy/conversion and small state; scoped exclusion | More IPC/queue/worker allocation and synchronization |
| Before first consumer | Insufficient for truthful bounded Windows behavior without adding B's state | Smallest adequate composition for identified semantic gaps | Premature absent an isolation/broker consumer |

Reject A as the complete architecture; retain it for concrete native mechanism
functions. Defer C unless a named consumer needs behavior B cannot enforce in a
shared host namespace. In particular address exclusivity against unrelated
actors cannot be promised by an in-process cooperative table.

Potential costs: guest argument conversion, one or more staging copies,
resource lookup, descriptor retention, readiness-vector translation,
registration creation/drain, per-operation allocation, refcounts/locks,
workers and queues. Synchronous calls can use stack-owned operation metadata,
bounded reusable staging and direct native calls; persistent subscriptions or
heap operation objects are not mandatory for poll-style select. Retained
descriptor duplication can alter close semantics, so it is not a free fast
path. This research makes **no throughput, zero-overhead or scalability claim**;
benchmark only the first correct production consumer.

## 15. Proposed decision ledger

| ID | Proposed decision | IO.2a reconciliation / acceptance condition |
| --- | --- | --- |
| NET-D01 | Windows socket semantics with concrete Darwin owners, alternative B | Preserve current component directions; no new resource authority |
| NET-D02 | Socket/accept/dup publication uses IO-I14/15 grants and once-only acquisition settlement | Agree SOCKET representation, table composition and nonconsuming close ordering |
| NET-D03 | Winsock initialization and provider lifetime scoped to guest occurrence; thread-facing WSA policy explicit | RTP owner and WSA/Win32 error cell relationship must be qualified |
| NET-D04 | First consumer is IPv4 TCP/UDP with synchronous nonblocking calls, zero-time bounded select | Approve exact profile and unsupported-request policy; native evidence is prerequisite, not production proof |
| NET-D05 | Blocking calls may use concrete nonblocking native operations plus synchronous waits | EXEC/CONC/MEM wait and terminal-drain gate; no implicit worker pool |
| NET-D06 | Explicit connection completion/error observation; readiness is never success by itself | Native SO_ERROR consumption and Windows exceptfds mediation |
| NET-D07 | Separate TCP directions/connection, UDP messages, bindings, operations and native lifetime | Close/linger/dup and accepted inheritance gates |
| NET-D08 | All deferred operands meet IO.1b MEM A/B contract | MEM chooses representation; API overlap/output order qualified |
| NET-D09 | Explicit host endpoint/profile permission, shared host namespace | No isolation or unrelated-actor exclusivity claim |
| NET-D10 | Arbitrary native imports and cross-process duplication initially excluded | Explicit alias/semantic-state/notification/close agreement before extension |
| NET-D11 | Retained networking refines IO.1b, never a second lifecycle | Carrier-specific cancellation, immediate completion and notification gates |
| NET-D12 | Resolver results converted into provider-owned guest allocations | MEM/RTP free/lifetime/retirement and deterministic fixture qualification |
| NET-D13 | Reuse width-independent owners; specialize guest namespaces/options/errors/ABI | ARCH/CPU callback and memory ordering gates; no extra guest target |
| NET-D14 | Native safety settlement precedes public terminal return under current guarantees | Any exception requires EXEC/RTP/embedding review |
| NET-D15 | Historical evidence binds producer, workflow, inventory, stage and semantics | Missing native evidence remains blocked; native/model/production claims stay separate |

## 16. Proposed invariant ledger

NET-I entries are socket-specific refinements/references. They do not redeclare
MEM/EXEC/CONC invariants or create parallel authorities.

| ID | Socket-specific obligation | Existing composition |
| --- | --- | --- |
| NET-I01 | SOCKET binding and native descriptor identities include owner/incarnation, independent of numeric reuse | IO-I01/02/05/12; IO-EI01 |
| NET-I02 | Connection, directions, resource, binding and operation lifetimes are distinct | IO-I02/03/13; IO-EI06 |
| NET-I03 | New native socket use requires socket-specific operation and host-policy admission | IO-I06/14; IO-EI13 |
| NET-I04 | No late event/cancel/completion/cleanup re-resolves a reused SOCKET or fd | IO-I05/14; IO-EI01 |
| NET-I05 | Creation/accept/dup publishes once under IO-I15 or settles its owned unpublished acquisition | IO-I08/15; IO-EI02 |
| NET-I06 | Each native close/transfer obligation has one owner and settles exactly once after last native use | IO-I04/11; IO-EI06 |
| NET-I07 | Sent/consumed bytes and accepted connections remain committed across later faults/cancellation | IO-I08; IO-EI07 |
| NET-I08 | Readiness neither reserves data/capacity nor proves connect/transfer completion | IO-I13; IO-EI14 |
| NET-I09 | Shutdown changes transport directions separately from binding/native-reference retirement | IO-I03/11/13 |
| NET-I10 | Cancel request/acknowledgement never implies terminal native completion | IO-EI08 |
| NET-I11 | Every deferred socket output accesses its original admitted MEM binding | IO-I07; IO-EI03/04; MEM remains authority |
| NET-I12 | Socket completion callbacks/notifications enter guest code only through EXEC | IO-I07/09; IO-EI05/09 |
| NET-I13 | TCP prefixes/EOF and UDP message/zero-length/truncation semantics stay distinct | IO-I13; IO-EI07/14 |
| NET-I14 | Readiness/event registration and queued delivery carry original socket/registration identity and owned context | IO-I05/10; IO-EI06/09/15 |
| NET-I15 | Socket, acquisition, pending-buffer and readiness-record budgets are reserved and released explicitly | IO-EI10/11 |
| NET-I16 | Host policy and shared network actor scope are explicit and independent of guest API permission | IO-I10/11/13 |
| NET-I17 | Native safety cleanup succeeds without guest execution and preserves public terminal guarantees | IO-I09; IO-EI11/12; EXEC/RTP |
| NET-I18 | Windows socket sharing/closure/error rules do not become universal future-guest policy | IO-I12/13; ARCH |

## 17. Risks and unresolved verification

| Risk | Consequence | Named gate and owner |
| --- | --- | --- |
| NET-K01: stale socket/fd/registration | Wrong connection receives data or callback | NET-V01: IO.2a identity/admission; production forced reuse and close/submission tests |
| NET-K02: accept publication failure | Leaked socket or invented rollback | NET-V02: acquisition fault injection including retired target and external peer observation |
| NET-K03: SO_ERROR read clears failure | Guest sees false successful connect | NET-V03: repeated select/getsockopt/connect observations, native and translated |
| NET-K04: wrong UDP truncation/zero result | Lost message misreported as success or EOF | NET-V04: exact UDP prefix/error/source/remaining-queue tests |
| NET-K05: blocking or resolver work stalls retirement | Deadlock, unbounded retention, post-terminal use | NET-V05: EXEC/CONC bounded wait/drain and embedding policy |
| NET-K06: replacement VA publication | Cross-allocation corruption | NET-V06: MEM A/B proof, revoke/reuse and stacked/aliased outputs |
| NET-K07: native dup postpones close | Remote endpoint observes wrong lifetime | NET-V07: alias/linger/shutdown/close policy before duplication/import |
| NET-K08: startup/error/provider scope | Cross-occurrence cleanup or wrong error cell | NET-V08: multiple occurrences, matched/unmatched startup and WSA/Win32/error-preservation tests |
| NET-K09: host reuse/exclusivity mismatch | Bind hijack/conflict or false isolation promise | NET-V09: wildcard/specific/multi-actor matrix; restrict unsupported policy |
| NET-K10: accepted mode/notification inheritance | Surprise blocking or delivery to wrong target | NET-V10: listener/accept option and registration matrix |
| NET-K11: cancellation/read-write conflation | Premature buffer release or lost committed send | NET-V11: separate pending read/write carrier cases and exactly-once terminal arbitration |
| NET-K12: ABI width/layout mistakes | Out-of-bounds access, wrong address/timeout | NET-V12: native SDK size/offset assertions plus translated malformed/overlap/overflow tests |
| NET-K13: consistent forged evidence | False qualification despite altered producer/trace | NET-V13: ledger + audited contract + semantic corruption controls and source applicability |
| NET-K14: unsupported arbitrary error mapping | Plausible but false compatibility | NET-V14: operation/mode/state-specific error ledger, including ICMP/asynchronous errors on unconnected and connected UDP, and fail-closed profile admission |

Native fixture coverage closes only the bounded questions recorded in its
matrix. Gates involving production access authority, synchronization, translated
ABI, cancellation-resistant operations, imported resources, event/message
delivery, exhaustive options and multi-actor address policy remain open.

## 18. Cross-track handoffs and candidate sequence

| Track | Concrete input / decision required |
| --- | --- |
| IO.1a | SOCKET binding encoding separate from ordinary HANDLE policy; native owner; close failure consumption; IO-I15 accepted acquisition; no late lookup |
| IO.1b | Selected blocking/nonblocking native route; connect readiness/error mediation; six-dimension retained operation refinements; pending writes separate |
| FS.1 | Shared native ownership/import principles and actor-scope honesty; remote files remain separate; do not block synchronous local files on NET |
| MEM | Original send/receive/address/count/set/option/OVERLAPPED bindings; overlap order; stack lifetime; scoped staging and checked publication |
| EXEC | Wait admission, callback targets, terminal cutoff and native drain before public completion |
| CONC | Binding/close/submission, registration/reuse and completion/cancel ordering; no broad lock across waits |
| RTP | Process Winsock registration, provider identity, thread error policy and resolver allocator/free ownership |
| CPU | Windows call/result widths, callback ABI and guest memory ordering at synchronization boundaries |
| ARCH | Static x64 ABI conversion now; width-independent identities, guest-specific namespaces/policies later |
| IO.2a | NET-D01–15; initial nonblocking profile vs blocking extension; error-state alias, SO_ERROR mediation, import exclusion, host policy and retirement conflicts |
| IO.2b | Consumer slices below, each conditional on reconciled decisions and qualified translated tests |

The ordering deliberately brings nonblocking progress before indefinitely
blocking calls: it gives useful networking without presupposing a retirement
mechanism. These are **candidate slices**, not approved implementation tasks.

| Slice / consumer | APIs/profile and prerequisites | Safety and native differential obligation | Deferred |
| --- | --- | --- | --- |
| N1: occurrence foundation, tiny startup client | WSAStartup/WSACleanup, WSA error APIs, explicit profile/provider admission; NET-D03 and RTP ownership | Balance/count/isolation, negotiation output, thread error preservation/alias profile, final cleanup | General provider catalogue, legacy versions |
| N2: owned socket lifecycle | socket/selected WSASocketW, FIONBIO, selected options, closesocket; IO-I14/15 and policy grants | Acquisition/publication failures, fd/socket reuse, nonconsuming errors, exact-once cleanup | Dup/import, positive linger |
| N3: translated loopback TCP echo client | Nonblocking connect/send/recv, select poll, shutdown(SD_SEND) and endpoint queries; NET-D06/08 | Pending/success/refusal + SO_ERROR consumption, short progress/EOF, MEM original bindings, no replay | Other shutdown directions, indefinite waits, OOB, scatter/gather |
| N4: translated loopback TCP echo server | bind/listen/accept, accepted mode/options and reference publication; NET-D02/09 | Pending accept, endpoint relations, independent accepted connection, unpublished cleanup and retired target | Registration inheritance until event APIs; wildcard/external policy extensions |
| N5: translated UDP request/reply client | Bound/unbound unconnected ordinary datagrams, sendto/recvfrom; NET-I13 and the selected NET-V14 error profile | Zero messages, truncation, source publication, atomic submission and required asynchronous-error behavior | Connected filtering/destination override, broader ICMP/error policy, shutdown, broadcast/multicast, ancillary data |
| N6: synchronous blocking extension | Selected positive-time waits/timeout options and blocking transfer semantics; NET-V05/06, EXEC/CONC | Deadline/interruption/partial effect, host retirement, no broad registry/process lock across waits, reviewed MEM/EXEC lifetime capability, repeated native/translated tests | Universal worker pool or async engine |
| N7: resolver and IPv6 consumers | Owned address graphs/free and explicit host resolver policy; separately qualified IPv6 ABI/options | Controlled localhost, allocation failure/free/retirement, address scope/byte order/dual-stack policy | General DNS service, legacy resolver reuse, public Internet-dependent tests |
| N8: retained operation consumer | Named WSASend/Recv profile and notification carrier, IO.1b+MEM+EXEC+CONC gates | Immediate vs pending notification, read/write cancellation races, buffer last use, cutoff and native settlement | Full IOCP/APC ecosystem, registered I/O |

No slice can claim support solely from these native specimens. Each first
production API requires guest ABI lowering, real authority/ownership tests,
native reference and translated execution evidence for its admitted profile.

## 19. Memory and resource safety assessment

The source audit identifies existing descriptor owners and checked guest access;
it does not change them. Native fixtures own endpoints and bounded buffers using
scoped native ownership, retain operation metadata until native terminal
completion and use loopback/ephemeral ports. The lifecycle model uses valid
storage and explicit identities to challenge semantic errors without executing
undefined memory access. Independent replay and corruption controls are
evidence about that model only.

ASan/UBSan claims apply only to the standalone native translation unit and
executed instrumented paths recorded in the receipts. Kernels, system Winsock,
Forge runtime and unexecuted branches are not instrumented. Exact failed
captures, instrumentation limits and unresolved cleanup paths are retained in
the [validation record](guest-networking-qualification/validation.md).

[Source audit]: guest-networking-qualification/source-audit.md
[Winsock semantics]: guest-networking-qualification/semantics.md
[Microsoft select]: https://learn.microsoft.com/en-us/windows/win32/api/winsock2/nf-winsock2-select
[Apple kqueue]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/kqueue.2.html
[Apple dispatch cancellation]: https://developer.apple.com/documentation/dispatch/dispatchsourceprotocol/setcancelhandler(handler:)
