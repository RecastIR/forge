# NET.1 socket semantics, ABI and native mechanisms

**Status: research inputs; all Forge recommendations are proposed pending IO.2a.**
Windows x64 → macOS ARM64 is the implementation target. The Linux and Windows
x86 cases below challenge component boundaries only. This document distinguishes
**documented** guest contracts, **inspected** implementation mechanisms, and
**proposed** Forge policy. Actual native observations and qualification status
belong to the capture ledger and qualification README; no source citation here
is a substitute for a native receipt.

The [source inventory](upstream-sources.md) records immutable upstream revisions,
file identities, documentation identities and reuse limitations. W identifiers
refer to Microsoft contracts, A to inspected ABI declarations, X/H to Apple,
and U/L to comparative implementations.

## 1. Winsock occurrence and error context

| State | Proposed owner | Contract and retirement boundary |
| --- | --- | --- |
| Successful startup count and selected Winsock profile | Windows networking state in the existing guest process occurrence | Each successful startup increments; intermediate cleanup decrements; only final cleanup performs Winsock teardown. Do not use a host-global Boolean. |
| Negotiated version result | The particular startup call plus occurrence's supported provider contract | Distinguish requested version, returned wVersion and wHighVersion; the initial exact 2.2 request is a bounded profile, not a promise of complete Winsock 2.2 implementation. |
| WSA error interface | Calling guest thread, interpreted by Windows compatibility | Read/write through WSAGetLastError/WSASetLastError; preserve explicit API error policy. Never use the host worker's errno as guest storage. |
| Socket pending error | Shared socket semantic state | SO_ERROR is socket-scoped and read-and-clear; separate from thread error and from an operation's recorded outcome. |
| Native error | Native call result/operation record | Capture immediately after the failing host call, before cleanup or another syscall can change errno. Retain independently of guest translation. |
| Provider identity | Existing RTP occurrence/provider ownership | Stable selected ordinary TCP/UDP provider profile. No provider catalogue, independently owned process object, or second cleanup authority. |
| Resolver allocation family | Selected guest networking provider, published through MEM | Guest ABI result graph and matching free API; no host pointer escapes. |

The startup/cleanup distinction is documented by [W01][W01] and [W02][W02].
WSAStartup reports its error directly; it must not be wrapped like an ordinary
SOCKET_ERROR API. Final WSACleanup affects sockets and work across the process's
threads, cancels pending calls, and suppresses the documented event/completion
routine notifications. Process retirement additionally closes EXEC admission and
settles the occurrence's other resources. An intermediate WSACleanup is neither
process exit nor permission to tear down another guest occurrence.

[W03][W03] distinguishes thread error from SO_ERROR and warns that successful
calls can clear error state. [W04][W04] supports explicit error writes without
requiring a successful startup. CRT errno, native errno, runtime faults and WSA
status remain distinct **domains**. This is not evidence for independent
physical WSA and Win32 last-error cells: inspected [Wine U01][U01] delegates
WSAGetLastError/WSASetLastError directly to GetLastError/SetLastError. Native
NET-W01 in the retained [first Windows receipt][first-windows-receipt] observes
both setter directions affecting the other API's value while parent/child
threads preserve independent values. That receipt failed during a later
scenario: its completed NET-ABI/NET-W01 prefix is the scope of this observation,
not a successful whole-profile capture. The registered [schema-2 Windows
release capture][windows-qualified-receipt] repeats those observations in its
qualified eleven-row inventory and confirms the tested startup/cleanup sequence;
§11 records the bounded findings. Shared underlying storage in that selected
Windows profile still needs different typed error policies and must never alias
CRT/native errno by accident. Broader provider/version applicability and
translated occurrence/thread behavior remain consumer qualification gates.

**Admission recommendation.** First implement exact MAKEWORD(2,2) startup,
balanced repeated startup/cleanup, initialized/uninitialized calls and
occurrence isolation. Lower-version negotiation, unsupported requested versions,
provider-dependent startup failures and all WSADATA descriptive fields need
explicit reference predicates before admitting those inputs. A rejected profile
must be diagnosed as unsupported; do not fabricate a successful startup that
silently drops the caller's requested contract.

## 2. Candidate API boundary

The candidate ordinary transport tuples are `(AF_INET, SOCK_STREAM, 0|IPPROTO_TCP)`
and `(AF_INET, SOCK_DGRAM, 0|IPPROTO_UDP)`. Qualified NET-W08 admits those four
socket combinations and rejects its selected stream/UDP mismatch in the
captured Windows profile; other protocols and families/types remain separate
negative cases. [Windows receipt][windows-qualified-receipt]
`socket` and `WSASocketW` differ:
the former defaults to overlapped capability, while the latter needs
WSA_FLAG_OVERLAPPED explicitly. The attribute may be preserved even when no
overlapped operation is admitted. An initial WSASocketW consumer can restrict
`lpProtocolInfo=NULL`, `g=0` and the one reviewed flag choice, avoiding provider
tokens, groups and inherited handles. [W05][W05], [W06][W06]

| API family | Exact first-consumer question | Publication/effect boundary |
| --- | --- | --- |
| socket, WSASocketW | Selected tuples and flags; SOCKET-sized result; INVALID_SOCKET failure | Native acquisition creates an owner before guest reference publication. Failed publication closes exactly that acquisition. |
| bind | IPv4 sockaddr, valid length, explicit allowed address and port; port zero allowed | Native local binding is an external effect. A registry cannot override host namespace conflicts. [W07][W07] |
| listen | TCP bound endpoint, nonnegative bounded backlog; no silent promise of exact queue depth | Listening is transport state; later removal of a guest entry is separate. [W08][W08] |
| accept | TCP listener; optionally omitted peer address or complete output pair | Independent accepted connection and native owner, followed by IO-I15 publication. Failed copyback cannot reverse the peer's connection. [W09][W09] |
| connect | TCP establishment or selected UDP default-peer association | May create local association even before success; pending TCP attempt survives the initiating call. [W10][W10] |
| send, recv | Flags zero; validated signed length; stream count/EOF versus datagram result | Native progress is recorded before guest publication; do not replay it. [W11][W11], [W12][W12] |
| sendto, recvfrom | UDP message and explicit address pair; flags zero | Preserve one-message boundary, truncation and sender publication. [W13][W13], [W14][W14] |
| shutdown | Qualified SD_SEND first; SD_RECEIVE/SD_BOTH require their distinct peer effects | Changes direction/transport state, does not remove SOCKET. [W15][W15] |
| closesocket | Default no-linger close first; positive and abortive linger separately gated | Classify consumption before removing the binding; final destruction can be later. [W16][W16] |
| getsockname, getpeername | Guest sockaddr output plus signed 32-bit value-result length | Snapshot endpoint data and independently authorize both outputs; unconnected-peer errors need their own predicate. [W40][W40], [W41][W41] |
| getsockopt, setsockopt | Only the option matrix below, with exact level/size/direction | Reading SO_ERROR changes semantic state; other reads are not interchangeable with it. [W26][W26], [W27][W27] |
| ioctlsocket | FIONBIO and a 32-bit unsigned value; FIONREAD is a separate optional consumer | Guest mode is not necessarily the native fd's O_NONBLOCK bit. [W25][W25] |
| select | At most 64 entries per guest set, reviewed duplicate policy, zero-time poll first; positive/indefinite waits separately gated | An ephemeral readiness observation returns translated guest values, never host fds. [W17][W17] |

The exact production slice may be smaller. In particular, a TCP client can
precede server accept, UDP, positive socket timeouts and every notification API.
No asynchronous engine or general concurrent guest execution is needed for that
client. Blocking admission still needs an EXEC-compatible progress/retirement
contract; “synchronous” does not make an indefinitely stalled host call safe.

## 3. TCP and UDP semantic state

### TCP

Track independent dimensions rather than one enum that destroys information:

| Dimension | Required distinctions |
| --- | --- |
| Local endpoint | Unbound; explicitly bound; implicitly allocated; endpoint remains observable |
| Connection role | Unconnected; listener; connecting; connected; failed attempt; terminal transport |
| Receive direction | Open; queued data plus peer FIN; drained EOF; local receive shutdown; reset/error |
| Send direction | Open; backpressured; local send shutdown; transport failure |
| Guest references | Live binding incarnations, admitted acquisition, detached bindings |
| Native obligations | Socket owner, in-flight native borrower, readiness registration and queued notification |

An accepted socket represents a new connection; the listener keeps its own
identity and role. Windows documents inheritance of listener properties,
including WSAAsyncSelect/WSAEventSelect selection. That requires deliberate
accepted-state initialization even if native accept happens to copy O_NONBLOCK.
A shared event object does not make the listener and accepted connection the
same socket or event record. Native accepted blocking mode and each selected
option need explicit observations. [W09][W09], [W19][W19], [H01][H01], [X02][X02]

Successful TCP connect permits transfer; failed nonblocking attempts can permit a
later connect on the same Windows socket. A broken established connection and a
shutdown socket have different reuse rules. The first consumer should gate
reconnect-after-failure, reconnect-after-shutdown and repeated pending connect
separately. If Darwin cannot reuse the existing native endpoint faithfully,
replacing the native backing is a reviewed socket-semantic transition requiring
settlement of all old borrowers and preservation of admitted options, rather
than a silent retry through the same fd number. [W10][W10], [W15][W15]

TCP transfer counts describe consumed/submitted application bytes, not remote
application delivery. Short sends and receives are valid; peer FIN produces EOF
only after earlier received data drains. A zero-length send can succeed with
zero progress; a zero-length receive request must not establish EOF. The Windows
recv contract lists zero or negative stream receive length as invalid, so a
broader zero-length compatibility case requires an explicit native reference
predicate. Initial flags exclude MSG_OOB, MSG_PEEK and MSG_WAITALL. [W11][W11],
[W12][W12]

### UDP

A connected UDP socket stores a default destination and restricts received
source endpoints; it does not acquire TCP connection/EOF semantics. Connectionless
sendto can bind an unbound endpoint implicitly. Windows permits a sendto
destination to override a connected socket's default for that one datagram;
changing the connected peer can discard queued data. Those are separate gates
if the first UDP slice only admits unconnected sendto/recvfrom. [W10][W10],
[W13][W13]

A zero-byte UDP result can be an actual empty message with a sender address.
An oversized received message copies the fitting prefix, returns
SOCKET_ERROR/WSAEMSGSIZE on the selected ordinary Winsock API, and discards the
rest for UDP. Darwin recvmsg can report a copied length plus MSG_TRUNC, allowing
the adapter to preserve the consumption while translating the guest result.
Do not return the copied count as Winsock success, retain a fictitious remaining
message, or retry the receive. Datagram send too large is a failure without a
partial successful message. [W14][W14], [W13][W13], [H03][H03]

UDP ICMP/asynchronous-error behavior needs qualification for **both unconnected
and connected sockets**. Microsoft's recvfrom contract associates UDP
WSAECONNRESET with an ICMP Port Unreachable caused by a previous send; it does
not require that the socket was connected. The sendto contract also documents
this prior-datagram error while describing sendto's ordinary connectionless
use. A failed later receive or send can therefore report an earlier datagram's
external outcome. It must not be treated as TCP stream reset, evidence that the
current datagram was sent, or permission to replay an earlier successful send.
[W13][W13], [W14][W14]

The proposed first UDP consumer is consequently a bounded controlled-peer
exchange, not a claim of general Windows/Darwin asynchronous-error fidelity.
Before broader admission, qualify which later API reports the error, socket
pending-error consumption/readiness, mode/provider differences and post-error
usability. An unexpected native result remains a diagnostic or compatibility
failure, never silently discarded or converted into success. Connected receive
filtering, destination overrides, disconnect/reconnect, broadcast and shutdown
remain additional gates. UDP receive-shutdown may continue accepting/queuing
datagrams at the transport layer while disallowing later guest receives.
[W14][W14], [W15][W15]

### Closure, sharing and duplication

Default close, abortive linger and positive linger are different contracts.
Notably, nonblocking closesocket with positive linger can fail
WSAEWOULDBLOCK **without consuming the handle or initiating disconnect**.
Conversely, a successful close does not establish that every pending overlapped
operation has reached terminal completion. The documented application contract
forbids concurrent closesocket with another active Winsock function call.
Internal Forge teardown must remain safe under cutoff races, without claiming
that an excluded guest race has a defined Windows outcome. [W16][W16]

WSADuplicateSocketW returns a target-process-specific protocol-info token for
one subsequent WSASocket use. It shares socket state rather than copying a
connection: options and event registrations are shared, each descriptor can be
closed, and the underlying socket remains until its last descriptor is closed.
Replacing event selection through one duplicate affects the others. Tokens,
provider identity, matching creation flags and target occurrence admission are
therefore essential. Ordinary HANDLE duplication/CloseHandle is not the
portable Winsock contract; cross-process duplication remains deferred.
[W22][W22]

Native dup is likewise not a cost-free lifetime pin. Keeping a duplicate alive
can delay peer-visible last-close effects; shutdown can affect the shared
transport while both descriptors remain valid. Prefer an owning socket retained
by admitted operations, with explicit semantic close/retirement, and qualify
the actual mechanism for the selected close contract. No retained storage
reference authorizes a new operation or new guest binding (IO-I14/IO-I15).

## 4. Nonblocking connect and readiness

For Winsock nonblocking TCP connect, WSAEWOULDBLOCK denotes admitted progress.
Readiness separates success in writefds from failure in exceptfds; SO_ERROR
provides the failure detail. Repeated connect during the attempt normally
reports WSAEALREADY; documented historical variations mean it is a poor
completion probe. Writability from a native backend must therefore be combined
with the **same admitted attempt's** state and error. [W10][W10], [W17][W17]

The ordinary nonblocking connect call has returned when it reports
WSAEWOULDBLOCK. Its continuing transport attempt can be represented by a
socket-owned attempt incarnation and completion/error state; that fact alone
does not require a separately allocated overlapped-operation record. Escaping
native borrowers, metadata, workers or notification obligations still require
the independently owned state appropriate to IO.1b.

Proposed connection reconciliation:

1. Admission binds socket incarnation, native owner and attempt identity.
2. Immediate native success records connected state. EINPROGRESS records a
   pending attempt, translated according to the guest operation/mode.
3. A native readiness event identifies a possibility to inspect progress.
   Read native SO_ERROR under the socket's completion policy and record its
   result before clearing can erase information.
4. Nonzero error records failure; zero error is used with completion evidence
   and pending-attempt state, not treated as an independent success oracle.
5. Guest select and subsequent SO_ERROR must see coherent Windows semantics.
   A backend probe cannot consume the guest-visible failure invisibly; retain
   the translated pending socket error until the qualified guest read clears it.

The proposal needs a real completion classifier. It must not turn
“SO_ERROR was zero before completion” into “connect succeeded,” or lose an error
because a diagnostic/progress path read SO_ERROR first. Failed-attempt
reusability and later operation errors are consumer gates.

### A bound nonlistener need not refuse a connection

Pinned [XNU X06][X06] distinguishes an absent protocol control block from an
existing bound socket whose TCP control block remains `TCPS_CLOSED`. The latter
is treated as embryonic and incoming traffic takes a plain-drop path; absence
instead reaches reset handling unless another applicable policy drops it.
Holding a bound nonlistener therefore reserves the address but does not establish
a portable prompt-refusal mechanism. This is distinct from the XNU `blackhole`
sysctl's separate handling, which excludes loopback in the inspected branch.

The [first Darwin release receipt][first-darwin-receipt] retains a raw NET-H02
observation of EINPROGRESS, an empty readiness result after the bounded wait,
SO_ERROR zero and getpeername/ENOTCONN. Its process executed all rows and exited
zero, but the capture failed semantic qualification on an earlier option-value
predicate. These are preserved raw observations from that failed capture, not
a claim that its rows or full profile were qualified. The coherent
interpretation of this tuple is **still pending at observation**, not connection
success, terminal refusal or proof of eventual timeout. The bounded wait limits
the experiment; it is not a requirement for native refusal timing.

A bounded Darwin asynchronous-refusal case is now qualified in the registered
release and ASan/UBSan profiles described in §12.
Do not close a reserved endpoint and race an unrelated actor to its now-free
port. The schema-2 NET-H02b specimen keeps an established accepted connection
and its peer alive while removing only its listener, verifies an ordinary
competing bind fails, and attempts a new connection to the held local port.
[X07][X07] supports this distinction between connection lookup and local bind
ownership. The [second Darwin release receipt][second-darwin-receipt] records
ordinary competing bind/EADDRINUSE (48), nonblocking connect/EINPROGRESS (36),
write readiness, SO_ERROR/ECONNREFUSED (61), and successful traffic on the
retained original connection. Its peer query returns EINVAL (22); the capture
remains failed at semantic qualification because its producer expected ENOTCONN
(57). This is an actual bounded refusal observation in a failed capture, not a
successful native-profile receipt. Connecting to port zero is not a substitute:
the inspected native path rejects it as EADDRNOTAVAIL before a deferred
transport refusal.

### Peer-query errors depend on connection state

Darwin getpeername/EINVAL after that refusal is explained by the inspected
state ordering. A SYN_SENT reset calls `tcp_drop(ECONNREFUSED)` [X06][X06];
`tcp_drop` stores the error and calls `tcp_close`, which on completed cleanup
calls `soisdisconnected` [X08][X08]. That function sets both receive/send-closed
flags [X09][X09]. The getpeername syscall checks those flags first and returns
EINVAL; only afterward does it test an otherwise unconnected socket and
return ENOTCONN [X02][X02]. The protocol peer-address helper is not needed to
explain this earlier rejection. SO_ERROR consumption clears the pending error
without restoring the connection/direction state [X10][X10]. Apple's manual
documents EINVAL for a shut-down socket and ENOTCONN for an unconnected one.
[H08][H08]

The pending NET-H02 predicate therefore still requires ENOTCONN (57). For
NET-H02b, the revised predicate first requires independent refusal evidence:
the retained endpoint/bind exclusion, the selected readiness result, native
ECONNREFUSED and preserved control connection. Only after those conditions are
established may a failed peer query report EINVAL (22) or ENOTCONN (57). The
source permits deferred close cleanup while native output remains in progress,
so forcing one cleanup phase would constrain native scheduling. The actual
retained H02b result is 22; the 57 alternative is source-supported and has not
been observed in that scenario. Other errors and a successful peer query remain
rejected. Neither allowed peer-query error independently proves refusal, and
neither may turn the pending H02 tuple into success or terminal failure.

This revised acceptance does not rewrite the second receipt's historical
failure: its original predicate required 57 and rejected the recorded 22.
Substituting 57 into that failed receipt would remove the recorded failure
condition and must fail historical validation, even though a later producer's
refusal predicate can admit both native cleanup phases. Never infer bad guest
arguments from EINVAL alone. Windows NET-W04 reports WSAENOTCONN after its
refused attempt, so translating every native EINVAL into WSAEINVAL would lose
this state-dependent compatibility boundary.
[Windows receipt][windows-qualified-receipt]

### select layout and result policy

Windows nfds is ignored; sets contain a count and SOCKET values rather than
native bit positions. Inputs must belong to one provider; output sets are ready
subsets and timeout is not modified. All three absent/empty sets yield WSAEINVAL.
Readfds covers data, listener accept availability, EOF and failure; exceptfds
has pending-connect failure and OOB meaning, not a generic native error mask.
[W17][W17]

Proposed initial checks: count 0–64, overflow-safe array extent, valid socket
incarnations, no unsupported provider mixture, nonnegative seconds and
microseconds below one million, and complete MEM access to every output set.
Reject duplicate entries within a set until the raw-layout reference is
qualified; FD_SET-produced well-formed sets are the initial consumer.
The same socket may be requested in different sets only with qualified return
cardinality. Keep null/empty-set and cross-set alias cases in the explicit
input contract. Finite native waits use an absolute monotonic deadline so host
EINTR retry does not extend the guest timeout.

Readiness is not a reservation: another read/accept/send can change the state
before the reported operation runs. That operation may legitimately return
WSAEWOULDBLOCK. Retain the original socket identities across the wait; do not
look up returned numeric values in a mutated guest table. Duplicated sockets
can observe shared transport while retaining distinct guest references.

### Notification APIs beyond the first profile

| Consumer | Required semantic ownership | Additional qualification gate |
| --- | --- | --- |
| WSAPoll | Guest POLLFD array, requested/returned flags, per-entry cardinality and errors | Native poll is not an ABI implementation. Windows 10 version 2004+ documents POLLHUP, POLLERR and POLLWRNORM together on failed TCP connect. [W18][W18] |
| WSAEventSelect | Shared socket registration, retained event object, mask, recorded event/error bits and rearm state | Forces nonblocking mode; removal does not automatically restore blocking. Event selection replacement and duplicate/accepted relationships need qualification. [W19][W19] |
| WSAEnumNetworkEvents | Atomic snapshot, clear and optional event reset under the socket registration policy | On failure the event and record must not be cleared; errors belong to event bits. [W20][W20] |
| WSAAsyncSelect | Socket registration plus target window/message policy; separately owned queued messages | Cancellation or close stops future posting but can leave already queued messages. Preserve original provenance; never reinterpret one through a replacement socket binding. [W21][W21] |

FD_READ/FD_ACCEPT rearming is associated with relevant operations, and FD_WRITE
is not simply “post every writable poll result.” A future native backend must
implement the selected rearming contract. No Windows message loop, universal
subscription object, event dispatcher or callback bridge follows from this
research. EXEC controls guest delivery and CONC controls synchronization.
Already queued notification ownership is separate from the retired registration
that created it; public process cutoff remains authoritative.

## 5. Darwin mechanism comparison

| Mechanism | Observation, consumption and errors | Ownership/closure/cancellation | Cost and compatibility boundary |
| --- | --- | --- | --- |
| Blocking socket call | Actual call result and progress; can wait indefinitely; errno captured before any cleanup | Native owner and buffers survive the call; closing another reference is not a general interrupt guarantee | Small synchronous path; require proven retirement/progress contract and no registry lock across blocking work |
| Native nonblocking calls | Actual short progress or EAGAIN; connect can leave EINPROGRESS | No worker is needed for one call; the connection and any retry obligation outlive it separately | Good first mechanism for bounded transfer and connect; guest blocking mode may be emulated above it |
| select | Snapshot of descriptor bitsets; EOF/error readiness still needs actual operation interpretation | Scoped wait borrows retained owners; translated descriptor numbers must fit native set bounds | O(max-fd/word) scanning and bitset conversion; guest 64-entry limit does not bound the largest host fd [H05][H05] |
| poll | Array entries and revents; error/hangup not equivalent to Winsock exceptfds | Scoped array and retained owners; no persistent registration to retire | O(entry-count) conversion/scanning avoids fd-bitset limit; finite millisecond wait needs precision policy [H06][H06] |
| kqueue | Filter-specific readiness, EOF and error; event aggregation is not one completion per operation | Queue and registration own identity tokens; removal does not recall an event already copied to userspace | Persistent registration amortizes scans but adds synchronization and retirement state; no Windows rearm/IOCP equivalence [H07][H07] |
| Dispatch sources | Coalesced source event and estimated data/readiness; callback must perform actual operation | Source cancellation is asynchronous; close the fd only after cancellation handler's required release boundary | Queue/callback retention and potential scheduling cost; source and callback ownership must survive EXEC cutoff without guest execution [X03][X03] |
| Operation-specific worker | Actual blocking operation outcome plus worker result delivery | Worker, native owner and buffers remain until actual completion; cancellation request is insufficient | Possible for a named unavoidably blocking consumer; per-operation worker/queue costs need measurement, not a default universal pool |

**Primary direction:** guest-owned Windows semantics over concrete Darwin sockets,
using a scoped native mechanism selected per operation. Native nonblocking
calls plus bounded waits are a credible path for guest blocking behavior when
direct blocking cannot meet retirement. A readiness wait and an operation
completion record may reuse IO.1b ownership machinery without becoming one
universal event loop. No throughput/scaling claim follows without measurement.

Darwin-specific hazards include SIGPIPE on writes, timeval rather than Windows
millisecond timeout payloads, native SO_ERROR consumption, and sockaddr's
length/family prefix. SO_NOSIGPIPE is an available socket-specific mechanism;
changing the embedding process's global signal disposition is not an implicit
network-service right. XNU headers distinguish SO_LINGER from SO_LINGER_SEC
under feature macros, so the selected SDK/API must establish units.
[H04][H04], [X01][X01]

## 6. Bounded socket-option assessment

Guest option identifiers below come from [A01][A01] and [A07][A07]. All
SOL_SOCKET rows use guest level `0xffff`; the guest int/BOOL/DWORD types are
four bytes even on x64. A type's width and the offered buffer capacity do not
establish a getsockopt result's returned byte extent. Validate input capacities
before native effects, then validate returned lengths and decode only the
published extent under the option's qualified contract.
“Candidate” is a proposed production slice, not a supported API claim.

| Guest option / command | Payload; get/set | Scope and proposed native mechanism | Candidate boundary / errors to qualify |
| --- | --- | --- | --- |
| FIONBIO `0x8004667e` (ioctl) | u32; set mode | Socket semantic mode; native fcntl/ioctl only under exclusive controlled ownership | Admit 0/nonzero after mode-transition tests; active event selection can prohibit restoring blocking |
| SO_TYPE `0x1008` | i32; get | Retained admitted tuple; native consistency check | Candidate; set is unsupported option |
| SO_ERROR `0x1007` | i32; get and clear | Shared socket pending error; mapped native error retained after backend progress inspection | Candidate for connect; no silent consumption by diagnostics |
| TCP_NODELAY, level IPPROTO_TCP=6, name 1 | BOOL/i32; get/set | TCP socket; native TCP_NODELAY | Candidate; TCP-only and accepted inheritance/readback must be qualified |
| SO_SNDBUF `0x1001`, SO_RCVBUF `0x1002` | i32; get/set | Socket transport buffers, native rounding/limits | Defaults and exact readback are host/provider dependent; do not promise requested size equals capacity |
| SO_SNDTIMEO `0x1005`, SO_RCVTIMEO `0x1006` | DWORD milliseconds; get/set | Blocking call policy; convert to native timeval or own deadline | Separate gate for zero, positive, overflow, expiry/partial progress and continuation; WSASocket overlapped attribute matters |
| SO_LINGER `0x0080` | two u16; get/set | TCP transport close policy; native int fields and verified seconds mechanism | Disabled/default first; abortive zero-time and positive linger separately qualified |
| SO_KEEPALIVE `0x0008` | BOOL; get/set | TCP transport | Boolean admission does not promise Windows timing/probe defaults; timing control deferred |
| SO_REUSEADDR `0x0004` | BOOL; get/set | Bind admission across participating actors plus native enforcement | Defer until wildcard/specific addresses, actor scope and post-close states are qualified |
| SO_EXCLUSIVEADDRUSE `~0x0004` = -5 | BOOL; get/set before bind | Windows compatibility plus host namespace policy | No direct native identically named contract; process-local bookkeeping cannot guarantee exclusion against unrelated host actors |
| SO_BROADCAST `0x0020` | BOOL; get/set | UDP transport permission plus embedding permission | Deferred broadcast consumer; disabled setting/readback can be characterized first |
| IPV6_V6ONLY, level IPPROTO_IPV6=41, name 27 | BOOL/u32; get/set | Future IPv6/dual-stack binding behavior | Deferred with IPv6 address/namespace qualification, never silently applied to IPv4 |

Public option types/access and timeout units come from [W26][W26],
[W27][W27] and [W34][W34]; WSASocket timeout attribute caveat is [W06][W06].
Wrong level, size, read/write direction, transport and state need distinct
reference cases. Unsupported options are not successful no-ops.

In particular, [Wine's pinned option-length tests][U04] expect one-byte
TCP_NODELAY/SO_KEEPALIVE query results even with a four/eight-byte offered
buffer. This is a reference-implementation observation, not a native Windows
receipt. The [native specimen](native-scenarios.md) therefore records offered
and returned extents, raw storage and the decoded Boolean separately for those
two options; it admits one or four returned bytes only in that named Windows
profile. Other integer options retain their own four-byte contract. The first
failed Windows capture did not record the offending option or returned extent,
so it cannot independently establish either Boolean width.

The [qualified schema-2 Windows receipt][windows-qualified-receipt] now observes
one returned byte from each four-byte offered TCP_NODELAY query (default,
enabled and accepted socket) and the default SO_KEEPALIVE query. The other
three bytes retain their `a5` sentinels in these observations. These exact
option/profile results independently support the distinction; they do not
retroactively identify the first producer's failing query or justify treating
every Winsock Boolean option as a one-byte output.

Darwin has a different Boolean-representation issue. Pinned [X04][X04] returns
`t_flags & TF_NODELAY`, and [X05][X05] defines that internal flag as `0x00004`.
Consequently an enabled native TCP_NODELAY can be the integer 4; a decoder that
accepts only 0 or 1 confuses semantic truth with raw representation. Preserve
the raw native integer and separately interpret its nonzero truth value under
the selected option contract. This does not justify a universal Boolean rule
for every guest option or copying a Darwin mask into a Windows result.
The first Darwin receipt's raw NET-H01 and NET-H07 rows contain 4 for inherited
and explicitly enabled TCP_NODELAY respectively. Its recorded semantic failure
must remain intact; source explanation is not a retrospective whole-profile
pass. The inspected XNU release is not asserted to be the exact hosted kernel
build. [First Darwin receipt][first-darwin-receipt]
The later qualified [Darwin release][darwin-release-qualified-receipt] and
[ASan/UBSan][darwin-asan-qualified-receipt] receipts independently record raw 4
for accepted and explicitly enabled TCP_NODELAY. These later successes do not
alter the earlier receipt's failed status.

Windows address reuse can allow a later socket to bind an already used address;
delivery can become indeterminate. Exclusive use interacts with wildcard versus
specific addresses, actor identity, dual-stack reservation and live accepted
connections after listener closure. Darwin reuse options have a different
contract. For the first loopback server, retain the default selected native
binding behavior under a clearly declared host-namespace profile and do not
claim general Windows bind exclusivity. A broker/isolated namespace is warranted
only for a named consumer needing stronger external-actor guarantees.
[W32][W32], [H04][H04]

## 7. Error translation ledger

This is an operation-aware policy assessment, not a context-free errno map.
All errors retain native code, operation, mode, transport and progress separately
from the guest result. Reference predicates select precedence when several
inputs are invalid.

| Origin | Candidate guest handling | Required distinction |
| --- | --- | --- |
| Uninitialized occurrence | WSANOTINITIALISED for APIs requiring startup | WSAGetLastError/WSASetLastError and startup's direct return differ |
| Invalid guest SOCKET | SOCKET_ERROR/WSAENOTSOCK or INVALID_SOCKET for acquisition-return APIs | Lookup validates occurrence and incarnation before native use; no host EBADF-based lookup |
| Wrong family/type/protocol/flags | API-specific WSAEAFNOSUPPORT, WSAESOCKTNOSUPPORT, WSAEPROTONOSUPPORT, WSAEINVAL or WSAEOPNOTSUPP | Unsupported Forge profile is independently diagnosed; do not fabricate OS failure equivalence |
| Invalid guest range, length or overlap | MEM/runtime path or qualified WSAEFAULT/WSAEINVAL API policy | No universal remapping of guest memory fault into errno; reject excluded overlap before effects |
| Closed admission or process/thread retirement | EXEC-controlled terminal result / rejected operation admission | Not WSAEWOULDBLOCK; no guest publication after cutoff |
| Nonblocking transfer/empty accept would wait | WSAEWOULDBLOCK | Actual no-progress result, not admitted asynchronous completion |
| Native connect EINPROGRESS / repeated pending EALREADY | Initial guest WSAEWOULDBLOCK / qualified repeat WSAEALREADY | Same operation context; EINPROGRESS is not WSAEINPROGRESS simply by name |
| Native getpeername after pending/refused TCP connect | Qualified Windows WSAENOTCONN policy for the selected unconnected/failed guest state | Darwin pending case requires ENOTCONN; independently proven refusal permits shutdown-state EINVAL or deferred-cleanup ENOTCONN. Only EINVAL is observed in retained H02b. Retain operation, validated arguments, attempt state and original SO_ERROR instead of global EINVAL-to-WSAEINVAL translation |
| Blocking receive timeout represented natively as EAGAIN | Qualified WSAETIMEDOUT | Same native number can mean ordinary would-block in nonblocking mode |
| Host EINTR | Retry only according to call progress, deadline and retirement policy | A host signal is not automatically a guest cancellation; never replay committed bytes |
| Connection refused/reset/abort; broken pipe | API/state-specific WSAECONNREFUSED, WSAECONNRESET, WSAECONNABORTED, WSAESHUTDOWN or WSAENOTCONN | TCP versus UDP and local shutdown versus remote failure affect interpretation |
| Prior UDP datagram's ICMP/asynchronous error | Qualified operation/provider-specific reporting, including documented WSAECONNRESET on recvfrom/sendto | Applies to unconnected and connected UDP; current call, earlier committed datagram, error consumption and post-error usability remain distinct |
| Datagram truncation | SOCKET_ERROR/WSAEMSGSIZE with the qualified copied-prefix effect | Native copied count can coexist with guest failure; message was consumed |
| Bind collision / host-access denial | Qualified WSAEADDRINUSE / WSAEACCES policy | Preserve native diagnostics and host-policy rejection as distinct causes |
| Resource exhaustion | API-specific WSAEMFILE / WSAENOBUFS / memory error | Guest quotas, host descriptor limits and buffer allocation failures are not identical |
| Pending overlapped admission | SOCKET_ERROR/WSA_IO_PENDING | Success of admission with future completion, not failure to initiate |
| Cancellation terminal outcome | WSA_OPERATION_ABORTED only when actual terminal result establishes it | Cancel request or ERROR_NOT_FOUND cannot manufacture terminal cancellation |

The underlying distinctions are documented across [W01–W04][W03],
[W10–W16][W10], [W23–W24][W23], and [W31][W31]. Darwin EINTR/EAGAIN details
remain native-profile predicates. A failed translation of an unrecognized
native result is a reported compatibility limitation, never guest success.

## 8. ABI and MEM contract

Sizes below are **derived from the inspected Windows declarations under the
ordinary LLP64/x86 ABI**; native SDK layout observations are required before
production marshalling. They are not host casts. [A01–A07][A01]

| Guest item | Windows x64 | Hypothetical Windows x86 | Native conversion obligation |
| --- | --- | --- | --- |
| SOCKET / INVALID_SOCKET | unsigned pointer-sized 8; all 64 bits one | unsigned 4; all 32 bits one | Internal identity and native signed fd are independent |
| sockaddr / sockaddr_in | 16 bytes; u16 family; port at 2, IPv4 address at 4 | Same | Darwin length/family prefix differs; convert fields explicitly |
| sockaddr_in6 | 28 bytes; family/port/flow/address/scope | Same ordinary layout | Family constants, scope policy and prefix translation; IPv6 deferred |
| fd_set, FD_SETSIZE=64 | count u32, array offset 8, 520 bytes | count u32, array offset 4, 260 bytes | Decode only authorized count/array extent; never native FD_SET on guest value |
| timeval | two signed 32-bit long fields; 8 bytes | Same | Checked duration conversion, no host-long reinterpretation |
| linger | u16 on/off and seconds; 4 bytes | Same | Native integer fields; qualified units |
| WSABUF | u32 len, pointer offset 8; 16 bytes | u32 len, pointer offset 4; 8 bytes | Snapshot descriptors, validate total extent/overflow and each guest buffer |
| WSAOVERLAPPED | ULONG_PTR fields at 0/8, union at 16, event at 24; 32 bytes | pointer-sized fields 0/4, union 8, event 16; 20 bytes | Operation identity is not this address; provider-reserved fields and event handle are guest values |
| WSADATA | 408 bytes; vendor pointer precedes strings | 400 bytes; vendor pointer follows strings | Member order differs, not merely pointer width |
| int length / optlen / address length | signed 32 bits | Same | Reject negative and overflow before conversion to size_t/socklen_t |
| DWORD transfer count / BOOL / ioctl u_long | 32 bits | Same | Width and direction remain explicit |
| Address/port protocol fields | fixed 32-/16-bit network byte order | Same | Endianness is a protocol conversion, not pointer/ABI-width adaptation |

The WSAOVERLAPPED documentation's displayed synopsis conflicts with its own
ULONG_PTR member descriptions; the actual OVERLAPPED declaration corroborates
the pointer-sized fields. [W35][W35], [A06][A06] The x86 table is a boundary
analysis; it is not a qualified additional guest target.

### Operand ordering

Apply IO.1b's whole-call-stability **or** MEM-authorized original-binding
contract to every later access, including a stack buffer while native work
blocks. Initial validation followed by a raw guest pointer retained across a
call is not sufficient when the embedding environment can revoke or replace it.

Proposed initial algorithm:

1. Under existing admission, decode scalar arguments and snapshot input
   descriptors/lengths. Check integer conversions, count limits and excluded
   overlaps before external effects.
2. Bind the original MEM identity for each deferred operand, or prove whole-call
   stability for that execution/embedding profile. A retained socket does not
   establish this proof.
3. Snapshot input addresses/options and staged send bytes while authorized.
   Receive into owned bounded native storage where direct stable access is not
   proved.
4. Record native return/error/progress before any guest publication.
5. Publish selected outputs through their original admitted bindings in a
   reviewed API-specific order; failure preserves native effects and settles
   every owner without replay.

| Operand family | Required bound identity and ordering |
| --- | --- |
| send/sendto | Source range plus destination structure; staged bytes preserve the admitted source contents, not permission for later guest reads |
| recv/recvfrom | Destination and independent from/fromlen outputs; copied payload and address result have explicit overlap/publication policy |
| accept | Address outputs and acquisition-publication reservation; guest socket result cannot outlive failed reservation settlement |
| getsockname/getpeername | Address buffer plus original input capacity and output length |
| getsockopt | Value buffer and length output; SO_ERROR consumption is committed semantic state even if later publication fails |
| select | Three input snapshots and output identities; timeout input is immutable; overlapping output sets initially excluded |
| scatter/gather | Descriptor-array snapshot plus individual buffer identities and total length; overlapping buffers need ordering or rejection |
| overlapped metadata | Original metadata binding, output fields and notification target, separately retained until their borrowers settle |
| WSADATA/resolver outputs | Correct ABI-specific structure and allocation family, plus the output pointer's original binding |

Sequentially publishing data then a count is not atomic publication. IO.2a must
select and qualify the permissible partial-publication contract or establish
whole-call guarantees strong enough to exclude the failure. In all cases,
writing into a replacement allocation at the same address is forbidden.
Successfully consumed network data cannot be unconsumed by discarding staging
storage, and a later output failure does not justify another receive.

## 9. Asynchronous boundaries within IO.1b

WSARecv/WSASend can complete immediately with return zero or admit work with
WSA_IO_PENDING; immediate completion can still schedule the requested completion
routine. Other initiation failures do not promise a later completion. A
provider captures WSABUF descriptors before return, allowing a stack-based
descriptor array; this does **not** permit premature reuse of underlying
buffers or WSAOVERLAPPED metadata. [W23][W23], [W24][W24]

| IO.1b dimension | Networking refinement |
| --- | --- |
| Native execution | Pending reads wait for data/EOF/error; pending writes may already have transferred a prefix or consumed source bytes |
| Cancellation | Request targets the admitted original operation; native success, cancellation or another terminal error may win |
| Guest publication | Original MEM bindings for received bytes, counts, flags, sender addresses and metadata |
| Notification | Event, completion-port packet or completion routine follows its carrier's immediate/pending/suppression policy |
| Native ownership | Socket owner, descriptor snapshots, buffers, worker/event context and any unpublished accepted socket survive native borrowers |
| Final retirement | After native and publication borrowers and notification ownership settle; no mandatory guest callback is required for native safety |

For pending **writes**, retain source content until the actual native contract
allows release, track submitted and unsent extents separately, and never resend a
prefix after cancellation. For pending **reads**, protect original destination
identity and preserve the fact that transport data was consumed even if
publication is rejected. Datagram completions also preserve one-message
boundaries and truncation status.

Ordinary closesocket performs documented pending-operation completion actions,
whereas final WSACleanup suppresses specified notifications. Completion routine
delivery needs the initiating thread's alertable execution policy; documented
thread-exit cancellation does not erase native ownership. IOCP association and
notification suppression, per-thread CancelIo versus process-scoped CancelIoEx,
and whether a socket remains usable after cancellation each require named
consumer qualification. [W02][W02], [W16][W16], [W23][W23], [W24][W24],
[W31][W31], [W33][W33]

The representative NET-W09 [specimen](native-scenarios.md) targets one pending
WSARecv with CancelIoEx, waits for its event, queries the terminal result and
checks subsequent socket usability. It retains failed-query output storage as
raw observations, without treating it as a valid transferred-byte count.
The [qualified schema-2 Windows receipt][windows-qualified-receipt] establishes
pending submission, targeted cancellation, terminal event/error and subsequent
socket usability for this one case. The failed result query sets its byte-count
storage to zero and leaves flag storage unchanged, while neither output is
valid; zero storage is not evidence of a successful zero-byte transfer. §11
records the exact outcome and its limits.
The scenario does not qualify retained sends, scatter/gather, IOCP/APC,
close-driven cancellation, cancellation races or arbitrary providers. Reuse
IO.1b's lifecycle; add socket state and API policy, not a second asynchronous
operation engine.

## 10. Resolution, host identity and future boundaries

getaddrinfo/GetAddrInfoW return allocated linked structures with address,
canonical-name and next pointers; freeaddrinfo/FreeAddrInfoW release the matching
allocation family. Resolver errors use their own API return contract.
Host resolution can use local configuration beyond DNS, and localhost can
return multiple address families. [W28][W28], [W29][W29], [W30][W30]

Proposed concrete path: add numeric-address parsing first, then a bounded
IPv4 localhost/controlled-resolver consumer. Snapshot validated ANSI or UTF-16
inputs, translate hints, obtain native results under embedding policy, convert
to MEM-published guest ABI nodes in provider-owned allocations, and release the
native result before returning. Retain occurrence-owned allocation provenance
for the matching free call; never return native addrinfo pointers or let a
guest-editable next chain become unrestricted host deallocation authority.
Prepare the complete result before publishing its guest head pointer.

Hostname lookup can block and native cancellation may be weak. It needs a
finite result/resource policy and EXEC/RTP retirement review before a worker
may outlive a call. Search domains, interface enumeration, local addresses and
canonical names expose host configuration; they are explicit embedding policy,
not evidence of a virtual guest machine. Asynchronous resolution is a later
IO.1b consumer. Legacy gethostbyname/gethostbyaddr storage, address enumeration,
Unicode/IDNA and resolver-list ordering remain separately qualified.

Legacy gethostbyname/gethostbyaddr reuse per-thread hostent storage which later
lookups overwrite; the caller must not free it. This is a different ownership
contract from allocated addrinfo chains. A guest gethostname implementation also
needs an explicit host-identity presentation policy. [W42][W42], [W43][W43]

Numeric parsing/formatting can be pure ABI/value conversion, with explicit
network-order outputs and bounded strings. It need not wait for DNS; failed
parse must retain its API-specific return distinction. [W38][W38]

| Deferred capability | Named admission condition |
| --- | --- |
| IPv6/dual stack | Qualified sockaddr_in6/scope handling, family constants, IPV6_V6ONLY default/mutation, wildcard port conflicts and mapped addresses |
| DNS and hostname identity | Resolver allocation/free, error domains, host configuration presentation, bounded blocking and occurrence retirement |
| UDP ICMP/asynchronous errors | Unconnected and connected cases; prior-send effect, later reporting API, pending-error/readiness consumption, provider/mode differences and post-error usability |
| Raw sockets | Explicit embedding privilege/policy, protocol/header contract and native security behavior |
| Multicast/broadcast | Interface selection, membership ownership, delivery/reuse rules and separate host permission |
| OOB/ancillary data | Protocol-specific readiness, flags, control-buffer layouts and truncation |
| Scatter/gather | Descriptor capture, total/count bounds, buffer overlap and per-buffer MEM access |
| Provider extensions | Named function/ABI/profile and stable selected provider identity; no generic function-pointer passthrough |
| Event/message notification | Registration rearm, duplicate/accept inheritance, retained target and queued-message policy |
| Overlapped/IOCP/APC | IO.1b lifecycle plus MEM buffers, EXEC delivery, CONC ordering and terminal cleanup |
| Registered I/O | Registration/buffer lifetime, queue ownership, cancellation and resource limits under a real consumer |
| Socket duplication/import | Explicit shared semantic state, mode/option/notification ownership and provider token contract |
| Remote filesystem | Named filesystem protocol/namespace consumer coordinated with FS.1; not a prerequisite for sockets |

### Two future guest stress cases

A Linux guest places sockets in its ordinary FD namespace. dup shares open
state, while per-descriptor flags and close semantics remain Linux policy.
epoll keys distinguish file/descriptor identity; io_uring multishot receive and
suppressed success CQEs reject a universal exactly-one-notification invariant.
Process clone/inheritance is a guest-platform contract, not a Darwin fd-copy
shortcut. Reuse native ownership, bounded buffers and IO.1b lifecycle
mechanisms; keep Windows SOCKET encoding, WSA initialization, WSA error state
and event objects out of those reusable components. [L01][L01], [L02][L02],
[FD sharing][L03], [CQE suppression][L04]

A Windows x86 guest can reuse transport and Windows semantic rules but needs
different SOCKET/pointer widths, fd_set stride, WSADATA order, WSABUF/
WSAOVERLAPPED layout and callback calling convention. Protocol widths do not
change. This supports ordinary static ABI conversion helpers and concrete
resource-family composition; it does not require speculative guest plugins,
mandatory virtual dispatch or one universal socket interface.

## 11. Retained Windows reference findings

The registered receipt
`windows-release-1bb869aef76e-run48092052698-attempt1`, producer
`1bb869aef76ee64ef7f4260243d65ec5bba1a964`, records a passed schema-2 inventory
of eleven rows on Windows x64. Its host identity is Windows NT 10.0.20348.0;
the recorded compiler is MSVC 19.44.35230 and instrumentation is none.
These are native reference observations for the bounded specimen, not
production Forge tests, a general Windows provider guarantee or evidence for
another native profile. Exact commands, SDK/environment, raw bytes and
normalized observations remain in the [receipt][windows-qualified-receipt]
and registered qualification records.

| Scenario | Observed result | Architectural limit |
| --- | --- | --- |
| NET-W01 startup/cleanup | Two 2.2 startups succeed; one cleanup leaves the socket usable. Final cleanup is followed by WSANOTINITIALISED on close; after startup again, that stale socket reports WSAENOTSOCK. | Establishes this balanced sequence and stale-value outcome; not arbitrary concurrent cleanup, pending-notification suppression or Forge occurrence isolation. |
| NET-W01 error scope | Win32 SetLastError(5) is read as 5 by WSAGetLastError; WSASetLastError(10035) is read as 10035 by GetLastError. Parent and child retain their separately set values across the handshake. | Confirms cross-API aliasing and native thread isolation in this profile; typed error policies and translated thread/occurrence ownership remain separate obligations. |
| NET-W02 accepted state | Accepted socket has its own native identity and correct peer/local endpoint relationships; its empty receive reports WSAEWOULDBLOCK after nonblocking listener acceptance. TCP_NODELAY is enabled on the accepted socket. | Event/message registration inheritance remains documented but untested by this eventless case. |
| NET-W03/05 stream and readiness | All five sent bytes are recovered through bounded prefix receives; write shutdown produces EOF. Consuming a readable byte makes the next receive return WSAEWOULDBLOCK and a zero-time select empty. Zero-length receive at already-established EOF returns zero. | Readiness reserves no data. The zero-length-at-EOF result does not settle zero-length receive in other connection states. |
| NET-W04 connection observation | Success reports write readiness and SO_ERROR zero with the expected peer. The held bound nonlistener attempt reports exception readiness, SO_ERROR WSAECONNREFUSED and getpeername/WSAENOTCONN. | This refusal mechanism is not portable to Darwin's bound-CLOSED endpoint; no writability-only success classifier is established. Duplicate-set cardinality remains gated. |
| NET-W06 UDP | Empty datagram receive returns zero. Eight bytes into a three-byte buffer retain `ABC` and report WSAEMSGSIZE; the remainder is discarded. Both receives record the expected sender port and returned address length 16. The next two-byte message remains intact. | The specimen does not record or validate the returned address family or IPv4 address bytes; full sockaddr payload publication remains unqualified. Copied prefix plus failure is a committed datagram effect; zero bytes are not EOF. ICMP/asynchronous errors for both unconnected and connected UDP, connected filtering and broader flag cases remain outside this controlled-peer result. |
| NET-W07 duplication/half-close | Same-process WSADuplicateSocketW/WSASocketW produces a distinct descriptor which sends after the original closes. Send shutdown produces peer EOF while reverse traffic remains usable. | No ordinary HANDLE equivalence, cross-process qualification or shared-notification guarantee follows. |
| NET-W08 options/binding | Ordinary duplicate bind reports WSAEADDRINUSE; the selected two-reuse bind succeeds; exclusive first bind rejects the competing reuse bind with WSAEACCES. Tested default TCP_NODELAY, keepalive, reuse and broadcast are disabled; receive timeout round-trips 200 ms. | These are bounded loopback actors/configurations. Timeout expiration, wildcard/dual-stack binds, unrelated-actor exclusion and enabled linger remain unqualified. Boolean returned extents are the named one-byte observations in §6. |
| NET-W09 retained read | WSARecv reports WSA_IO_PENDING with an initially unsignaled event. CancelIoEx succeeds; the event becomes signaled and WSAGetOverlappedResult returns false with operation-aborted (995). Its byte-count storage becomes 0 but is invalid; flags retain their sentinel and are invalid. The receive buffer stays unchanged and a subsequent ordinary transfer succeeds. | Cancellation request, terminal signal, result status, output validity and native ownership are separate. This case does not qualify cancellation races, pending sends, close-driven cancellation, IOCP/APCs or post-cutoff delivery. |

The earlier [Windows failure][first-windows-receipt] remains a failed producer
capture with its own completed prefix and unresolved offending-query detail.
The [Darwin semantic failure][first-darwin-receipt] likewise retains its recorded
stage and raw observations. Neither historical receipt is replaced by this
Windows success.

## 12. Retained Darwin reference findings

Both registered profiles from producer
`4c8fdb42c71f4bb07a7f857620c34bd5ce498108` pass the eleven-row schema-2
Darwin ARM64 inventory. Both record Darwin 25.6.0, macOS 26.7.2 build 25G332,
Apple clang 21.0.0 and SDK 26.5. They retain separate builds, executions and
receipt identities; one profile does not stand in for the other.

| Profile | Registered capture | Build and instrumentation |
| --- | --- | --- |
| Darwin release | [darwin-release-4c8fdb42c71f-run48100355342-attempt1][darwin-release-qualified-receipt] | `-O2`; no sanitizer instrumentation |
| Darwin ASan/UBSan | [darwin-asan-4c8fdb42c71f-run48100355342-attempt1][darwin-asan-qualified-receipt] | `-O1 -g -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer` |

Exact commands, environment and raw/normalized observations remain in the
respective receipts. The following bounded findings occur in both captures.

| Scenario | Qualified release and instrumented observations | Applicability limit |
| --- | --- | --- |
| NET-H01/07 accepted state and options | Accepted descriptor is nonblocking; inherited and explicitly enabled TCP_NODELAY are raw integer 4. Default TCP_NODELAY is zero. | Confirms the selected native Boolean/mode representation; no universal integer-Boolean encoding or full accepted-option matrix follows. |
| NET-H02 pending connection | Held bound nonlistener produces EINPROGRESS (36), no selected readiness after the bounded observation, SO_ERROR zero and getpeername/ENOTCONN (57). | The result remains pending at observation; neither success nor terminal refusal is inferred from zero error or the watchdog interval. |
| NET-H02b refused connection | Established endpoint remains held after listener close; competing bind reports EADDRINUSE (48). Fresh connect reports EINPROGRESS, write-only readiness and SO_ERROR/ECONNREFUSED (61); getpeername returns EINVAL (22). The original control connection still transfers its byte. | Both captures observe 22. The predicate's source-supported deferred-cleanup alternative 57 remains unobserved in H02b; refusal still requires its independent ownership, readiness and error evidence. |
| NET-H04 UDP | Empty datagram receives zero. Eight bytes into a three-byte destination return 3 without error and preserve `ABC`; the remainder is discarded and the next two-byte message remains intact. Sender ports and returned address lengths 16 are recorded. | Contrasts with the selected Windows WSAEMSGSIZE result. Returned address family/address bytes and a production recvmsg/MSG_TRUNC adaptation are not qualified by this recvfrom specimen. ICMP/asynchronous-error behavior remains gated. |
| NET-H08 backpressure | A 65,536-byte request reports 4,096 bytes of progress; the next send reports would-block (35). The peer receives the 4,096 committed bytes with matching payload. | Establishes actual short progress in these captures, not a fixed buffer size, required segmentation, throughput or timing claim. No interrupted blocking-send or pending-write cancellation contract follows. |

The complete passed inventories also include the ABI, stream/EOF, readiness
invalidation, shutdown/descriptor-retention and descriptor-reuse rows retained
in their receipts. Release is uninstrumented. The sanitizer profile instruments
the standalone native translation unit and executed paths only; it does not
qualify leaks, races, production Forge, system libraries, the kernel or
unexecuted branches. All earlier Darwin semantic failures retain their original
producers, raw observations and failed outcomes. Neither later successful
profile replaces or relabels them.

[first-windows-receipt]: evidence/windows-f4cfc24-failed/receipt.json
[windows-qualified-receipt]: evidence/windows-1bb869a/receipt.json
[darwin-asan-qualified-receipt]: evidence/darwin-asan-4c8fdb4/receipt.json
[darwin-release-qualified-receipt]: evidence/darwin-release-4c8fdb4/receipt.json
[first-darwin-receipt]: evidence/darwin-release-f4cfc24-failed/receipt.json
[second-darwin-receipt]: evidence/darwin-release-1bb869a-failed/receipt.json
[U04]: https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/dlls/ws2_32/tests/sock.c
[X04]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/netinet/tcp_usrreq.c
[X05]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/netinet/tcp_var.h
[X06]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/netinet/tcp_input.c
[X07]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/netinet/in_pcb.c
[X08]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/netinet/tcp_subr.c
[X09]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/uipc_socket2.c
[X10]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/uipc_socket.c
[H08]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/man/man2/getpeername.2
[W01]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsastartup.md
[W02]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsacleanup.md
[W03]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsagetlasterror.md
[W04]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsasetlasterror.md
[W05]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-socket.md
[W06]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsasocketw.md
[W07]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-bind.md
[W08]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-listen.md
[W09]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-accept.md
[W10]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-connect.md
[W11]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-send.md
[W12]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-recv.md
[W13]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-sendto.md
[W14]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-recvfrom.md
[W15]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-shutdown.md
[W16]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-closesocket.md
[W17]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-select.md
[W18]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsapoll.md
[W19]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsaeventselect.md
[W20]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsaenumnetworkevents.md
[W21]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsaasyncselect.md
[W22]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsaduplicatesocketw.md
[W23]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsasend.md
[W24]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-wsarecv.md
[W25]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-ioctlsocket.md
[W26]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-getsockopt.md
[W27]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-setsockopt.md
[W28]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/ws2tcpip/nf-ws2tcpip-getaddrinfo.md
[W29]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/ws2tcpip/nf-ws2tcpip-getaddrinfow.md
[W30]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/ws2tcpip/nf-ws2tcpip-freeaddrinfo.md
[W31]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/ioapiset/nf-ioapiset-cancelioex.md
[W32]: https://learn.microsoft.com/en-us/windows/win32/winsock/using-so-reuseaddr-and-so-exclusiveaddruse
[W33]: https://learn.microsoft.com/en-us/windows/win32/winsock/overlapped-i-o-and-event-objects-2
[W34]: https://learn.microsoft.com/en-us/windows/win32/winsock/sol-socket-socket-options
[W35]: https://learn.microsoft.com/en-us/windows/win32/api/winsock2/ns-winsock2-wsaoverlapped
[W38]: https://learn.microsoft.com/en-us/windows/win32/api/ws2tcpip/nf-ws2tcpip-inetptonw
[A01]: https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/include/winsock2.h
[A06]: https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/include/minwinbase.h
[A07]: https://github.com/mingw-w64/mingw-w64/blob/819a6ec2ea87c19814b287e21d65e0dc7f05abba/mingw-w64-headers/include/ws2ipdef.h
[U01]: https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/dlls/ws2_32/socket.c
[X01]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/sys/socket.h
[X02]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/uipc_syscalls.c
[X03]: https://github.com/apple-oss-distributions/libdispatch/blob/2361ffb78a76f7ee488cd052eb0bc5c767118bf9/dispatch/source.h
[L01]: https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/fs/eventpoll.c
[L02]: https://github.com/axboe/liburing/blob/80272cbeb42bcd0b39a75685a50b0009b77cd380/man/io_uring_prep_recv_multishot.3
[H01]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/accept.2.html
[H02]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/connect.2.html
[H03]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/recv.2.html
[H04]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/getsockopt.2.html
[H05]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/select.2.html
[H06]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/poll.2.html
[H07]: https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/kqueue.2.html
[W40]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-getsockname.md
[W41]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-getpeername.md
[W42]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-gethostbyname.md
[W43]: https://github.com/MicrosoftDocs/sdk-api/blob/656e9656bfaef34dd29cd7ee9e1146aec17e924c/sdk-api-src/content/winsock2/nf-winsock2-gethostname.md
[L03]: https://github.com/torvalds/linux/blob/adc218676eef25575469234709c2d87185ca223a/Documentation/filesystems/files.rst
[L04]: https://github.com/axboe/liburing/blob/80272cbeb42bcd0b39a75685a50b0009b77cd380/man/io_uring_sqe_set_flags.3

