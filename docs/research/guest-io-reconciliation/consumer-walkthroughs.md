# IO.2a consumer walkthroughs

**Design validation, pending architectural acceptance.** These thirteen bounded
scenarios test ownership composition in the [canonical architecture](../../guest-io-architecture.md).
They are not native captures, translated execution results, race proofs or
completed production gates. The inspected production baseline is
`d506ded76d20c8575bbf78373a9eb147659e0770`.

Notation is illustrative, not a public ABI: `P` is an occurrence; `H`/`S` are
guest binding incarnations; `O` is an ordinary file open; `F` is a filesystem
object incarnation; `N` is a native capability owner; `A` is a pending
acquisition; `M` is an originally admitted memory operand; `Q` is a scoped or
future retained operation. Numeric guest values, fds and guest VAs cannot replace
these identities. Initial file/socket operands use verified whole-call stability
**A**. The notation `M` does not claim MEM already exposes a retained access ticket.

Source obligations remain in the [resource/operation dispositions](resource-operation-dispositions.md)
and [filesystem/network dispositions](filesystem-network-dispositions.md).
MEM, EXEC, CONC and RTP retain their authorities. All production IO-G gates cited
below are open; a coherent design walkthrough does not close one.

## IO-C01 — Existing standard-stream write and terminal cleanup

**Profile:** preserve captured stdout/stderr behavior. See the
[current standard-stream contract](../../runtime-architecture.md#standard-streams-and-process-exit)
and [managed composition](../../../runtime/src/managed_process.cpp). This is not
a migration to ordinary file bindings.

| Boundary | Concrete composition |
| --- | --- |
| Participants and identities | `LoadedProcess` owns Windows state; `StandardHandles` owns the legacy token and close-on-exec duplicate `N`. The embedder owns its original descriptor. Core Thread/invocation and MEM supply error/execution/memory authority. CRT streams, if present, borrow the same captured endpoint. |
| Admission and memory | Preserve current service order: reject nonzero OVERLAPPED before buffer access; check nonempty source and DWORD count, zero count, then resolve the handle. A writable zero-length output does not read the source. Preserve existing handle/error/signal rules, checked staging and 16-KiB chunks. New resource profiles do not rewrite this path. |
| Ownership and order | Registration immediately owns each duplicate, then transfers it into `StandardHandles`. Each write borrows that owner through native last use. Host descriptor redirection cannot rebind the guest. No ordinary-file cursor or sharing authority is silently attached. |
| Effects and publication | Output bytes may appear before final count/result. Native position/status can remain shared with host aliases. Preserve DWORD prefix count, BOOL and last-error policy; a guest fault does not erase emitted bytes. |
| Failure | Failed registration closes only acquired duplicates and remains retryable. Missing/read-only/wrong tokens retain current errors; partial writes preserve progress. A tagged fault skips CRT terminal stream finishing, but never native owner release. |
| Retirement | Eligible normal terminal flow finishes provider streams while endpoints remain owned, then releases captures before public completion. Fault flow releases captures without stream finishing. Ready-process close releases captures too. Host originals remain owned by the embedder. |
| Gates and outcome | **Coherent preservation path.** IO-G09 and existing regressions protect provider/stream order. A later ordinary-resource migration or FS-domain integration additionally requires FS-G15/IO-G08; no expansion is inferred here. |

## IO-C02 — OPEN_EXISTING, ReadFile and CloseHandle

**Profile:** mapped-drive ASCII path, admitted normal regular file, GENERIC_READ,
selected share mask and synchronous positive read ≤64 KiB.
[Filesystem](../../guest-io-architecture.md#filesystem) and
[memory authority](../../guest-io-architecture.md#memory-authority) apply.

| Boundary | Concrete composition |
| --- | --- |
| Participants and identities | Occurrence `P` owns HANDLE table/typed storage; its path context retains domain `D`. Request owns copied path. Acquired `N` identifies pinned object `F`; independent open `O` owns `N`, access/share claim and explicit cursor. Binding `H=(P,slot,incarnation)` references `O`. |
| Acquisition admission | Check invocation/profile/root policy; snapshot bounded path through MEM; reserve target slot/quota in `A`; resolve retained parent capabilities and honor name intents. Acquire without creation/truncation, own `N` immediately, inspect acquired type/identity, then check both sharing directions and imported-object exclusion under domain ordering. |
| Ownership transfer | `A` owns private capability/construction and pending claim. Commit installs live `H→O` before consuming pending authority. `O` retains domain plus object claim; domain records retain IDs/nonowning membership, not an owning reference to `O`. The live claim is backed by `N`, avoiding a cycle or unpinned identity. |
| Read admission/order | Resolve `H` once and establish read grant before dropping binding exclusion. Verify A for destination and DWORD count, bounds, disjoint outputs and live stack. Prepare bounded staging and qualified pre-effect output initialization. Take narrow per-open sequencing after releasing broad table/domain locks. |
| Native effects | Positioned read into staging yields actual bytes/error. Advance `O.cursor` by actual progress under the same sequencing; no native-position cache competes with it. EOF/short transfer exposes only valid staging bytes. |
| Publication | Copy valid prefix through MEM to original destination, then publish API-defined DWORD/result/error in its qualified order. Earlier cursor progress survives late output failure. Exact probe/count/fault ordering remains an API qualification, not an inference from this phase diagram. |
| Close/failure | Rejected acquisition disposes private `N/A` without publishing `H`. Consuming CloseHandle removes only `H`; semantic claims remain while live/pending/native-effect users need them. Remove final domain association before its last identity pin closes. Close `N` once and destroy storage after all users finish. |
| Gates and outcome | **Coherent, production-gated.** IO-G02–08/10 cover representation, publication/native disposal, MEM A, blocking, paths, sharing/cursor and stream overlap. FS-G13/14/15 and actual translated/native cases remain open. |

## IO-C03 — CREATE_NEW followed by failed guest-handle publication

**Profile:** subsequent creation milestone; writable mapped namespace, GENERIC_WRITE or
READ\|WRITE and exclusive native creation.

| Boundary | Concrete composition |
| --- | --- |
| Participants and identities | `P`, domain `D`, retained parent `R`, guest comparison name `K`, acquisition `A`, new native owner `N`, then identified object `F` and unpublished open `O`. Guest spelling is request storage, not object identity. |
| Admission | Validate profile/path/permission and reserve publication capacity before effects. Acquire logical parent-name intent `(R,K)` and unidentified-creation reservation under `D`. Participating opens honor the intent; opaque import publication honors the pre-identity exclusion. Release the registry mutex before native work. |
| Native effect/ownership | Exclusive creation commits a new name. `A` owns `N` immediately, before identity discovery. After acquired type/identity checks, atomically replace the unidentified reservation with `F`'s pending claim under the same domain ordering used by imports. |
| Publication loses | Inject target cutoff or late internal/output publication failure. No live handle is installed. `A` retains settlement authority but cannot reopen publication. Earlier capacity reservation removes routine late exhaustion, not every possible post-effect failure. |
| Settlement order | Record actual creation/identity; settle unfinished native acquisition; consume pending/name claims once; remove final identity association while its capability remains owned; dispose unpublished `N`; release slot/quota/storage. Cutoff cannot remove unidentified-creation exclusion while native creation can still complete. |
| Guest/external outcome | Deliver the defined failure/fault only if invocation publication remains legal. The created file can remain visible. Do not unlink by pathname as universal rollback: another object may occupy that name, and creation was observable. No invisible guest binding is fabricated for cleanup. |
| Gates and outcome | **Coherent with an explicit remaining prerequisite.** IO-G03/08/10, FS-G14 failure injection and FS-G15 creator/import ordering remain open production duties. The historical FS model did not qualify the latter protocol. |

## IO-C04 — Independent opens with conflicting sharing

**Profile:** two participating occurrences in one composition, including different
root mappings or hard-link names for the same object.

| Boundary | Concrete composition |
| --- | --- |
| Participants and identities | `P1/H1/O1/N1` and `P2/A2/N2` share domain `D`; acquired native identity converges on `F`. Paths are not identity. `O1` has independent cursor and original access/share categories. |
| Admission/authority | `P2` admits its own request/policy/MEM path snapshot, privately acquires nondestructive `N2`, then requires both new-access ⊆ existing-share and existing-access ⊆ new-share against applicable live/pending claims. Reduced-right duplicates do not weaken `O1`'s original categories. |
| Ordering | Under short domain exclusion, check conflicts and install a pending claim without a gap in which an incompatible opener can pass. Own acquired `N2` while broad locks are released; no global lock spans native open. |
| Conflict result | Reject guest publication with the qualified sharing outcome. Release only `A2/N2`; preserve `H1/O1` cursor, claim and native owner. No truncate/content write preceded the share verdict. |
| Effects/publication | Native acquisition can have ordinary access observations; the guarantee is no admitted create/truncate/write effect, not a sandbox transaction. Distinguish sharing conflict, native access denial and unsupported imported overlap in the result. |
| Retirement/actors | `O1` stays pinned until its claims settle; registry association retires before its last capability closes. Only participants in `D` obey this share protocol. A different host process or unrelated native process is outside Windows-wide enforcement. |
| Gates and outcome | **No ownership contradiction.** IO-G06–08/10 require bidirectional/alias/two-occurrence schedules and exact result ordering. FS-G04 remains deferred for broader actor scope. |

## IO-C05 — Same-open duplication, source close and retained cursor

**Profile:** later same-process, same-access ordinary duplication. The schedule
challenges IO-I15; it does not establish a native-defined concurrent close race.

| Boundary | Concrete composition |
| --- | --- |
| Participants and identities | `H1` references `O/F/N`. Duplication `A` reserves target `H2` and binds original `O` incarnation plus pending semantic publication authority. |
| Admission/ownership | Admit source duplication and target capacity before lookup exclusion ends. `A` is a pending family reference, not merely a storage pin. No native dup is required: both bindings share the original open/cursor/share claim/native owner. |
| Source close before publish | Remove `H1`'s live membership. `A` retains the semantics its valid pending grant may publish, preventing premature last-reference cleanup. A storage-only reference would not allow this. |
| Commit or abort | Recheck target admission; install live `H2→O` before consuming pending `A`. If cutoff wins, abort once; when no other references exist, now-due family cleanup proceeds. Target exhaustion before reservation causes no duplication effect. |
| Subsequent read | A read through `H2` admits `O` and uses its retained cursor; an independent open would have another cursor. Read copyback uses that call's original MEM operands. Duplication itself changes membership, not file contents or native position. |
| Retirement | Last live/pending membership plus native-effect duties determine semantic cleanup; `N` closes once. Moved/abandoned reservations settle quota and claims exactly once. |
| Gates and outcome | **Coherent, separate consumer.** IO-G03/07/10, IO-V13 and FS-G14 must qualify pending/source-last-close/cutoff/abort. Cross-process duplication, inheritance and reduced-right APIs are not automatically admitted. |

## IO-C06 — Native file progress followed by rejected guest copyback

**Profile:** positive read under whole-call A with a late MEM write-preparation
or exhaustion failure. Stable mappings do not imply infallible publication.

| Boundary | Concrete composition |
| --- | --- |
| Participants and identities | Scoped `Q` retains original `H/O/N`, cursor authority and staging. `Mdata` and DWORD `Mcount` are independent original operands in the live invocation. MEM owns checked access and write-realization preparation. |
| Admission | Resolve binding/grant once; verify A and disjoint output extents; preflight/prepare resources where MEM supports it. No component may assume all subsequent checked writes are infallible. |
| Native progress | Positioned read produces a valid staging prefix. Capture native count/error and advance the authoritative cursor by actual progress under per-open sequencing. Native position does not independently advance. |
| Rejected copyback | MEM rejects data or final-count access through its actual failure channel. Do not look up the numeric VA as a replacement, return fabricated success, repeat the native read or reset progress. Earlier completed outputs remain distinguishable from the failed later output. |
| Effects/ownership | Keep read observations and cursor progress. Analogous already committed write bytes are also irrevocable. `Q` releases staging/native-use grant after actual native and publication settlement; subsequent process fault teardown requires no guest callbacks. |
| Revocation variant | If embedding permits conflicting mapping/content mutation during this interval, A was not satisfied and admission is blocked. A future B consumer must authorize original identity plus actual access atomically under MEM ordering; post-hoc generation checking is insufficient. |
| Gates and outcome | **Coherent late-failure path.** IO-G04/07/10, FS-G13/14, exact count/fault order and real injected consumer checks remain open. No current original-binding ticket is asserted. |

## IO-C07 — WSAStartup, socket creation and closesocket

**Profile:** exact Winsock 2.2 occurrence foundation and owned IPv4 TCP socket;
no transport transfer, imports, duplication or positive linger.

| Boundary | Concrete composition |
| --- | --- |
| Participants and identities | `P` owns Winsock epoch `W`/startup count. RTP supplies provider identity; core Thread owns selected shared WSA/Win32 error storage. SOCKET table binds `S`; typed socket `R` owns native `N`. |
| Startup admission | Admit selected version and independently authorize WSADATA under MEM A. Reserve fallible state before accounting successful startup; WSAStartup failure returns its code directly, not generic SOCKET_ERROR handling. Exact output/accounting failure order remains qualified per API. |
| Socket acquisition | Require live initialized `W`, admitted AF_INET/SOCK_STREAM with 0 or TCP protocol, policy and quota. `A` reserves capacity; wrap native success immediately as `N`; construct minimal state and commit `S` under occurrence/epoch admission. |
| Guest/native mode | Keep Windows's guest blocking default even if native ownership uses nonblocking mode. Later transport operations require explicit FIONBIO. SOCKET is opaque guest identity, never native fd. |
| Error/publication | API-specific error policies use the existing selected Thread cell; WSA/Win32 domains are distinct despite physical aliasing. CRT/native errno remain separate. Failed publication disposes exactly the unpublished native owner. |
| Close and cleanup | Default admitted closesocket consumes `S` under socket rules and releases `N` after last use. Future positive-linger nonconsuming failures must leave binding live. Intermediate WSACleanup preserves live sockets; final cleanup retires that epoch. Reinitialization does not resurrect old identifiers; process cutoff remains permanent. |
| Gates and outcome | **No ownership contradiction.** IO-G02–04/09/10 and NET-V01/08/12 require real startup/WSADATA/exhaustion/close/epoch/error-cell tests. Native no-pending cleanup observations do not qualify retained work. |

## IO-C08 — Nonblocking TCP connect, select and SO_ERROR

**Profile:** explicit nonblocking TCP client, zero-time select and socket-owned
attempt state. [Connection/readiness](../../guest-io-architecture.md#connection-state-and-readiness)
owns the recommended protocol.

| Boundary | Concrete composition |
| --- | --- |
| Participants and identities | `S/R/N` belongs to live epoch. `C` is an attempt incarnation in `R`, not a heap async record. Connect owns copied IPv4 input; select snapshots original socket grants and independently admitted output sets. |
| Admission/native progress | Validate invocation/startup/mode/address/destination permission, snapshot input via MEM A, select an attempt transition and execute one native connect outside broad locks. Immediate success records connected; pending records `C` and qualified would-block. Local endpoint effects may precede guest return. |
| Escaping state boundary | Kernel connection progress and `R`'s attempt state may outlive the call. No call-owned buffer, native request context, worker or callback escapes. Therefore pending connect alone does not require IO.1b retained-operation infrastructure. |
| Select ownership/order | Decode bounded counted fd_sets, retain original grants and preserve timeval input. Initially each socket appears in one set, except pending `C` may be in distinct write/exception sets with mutually exclusive selected terminal classification. Within-set duplicates, output overlap and general simultaneous cross-set readiness remain gated. Build scoped native poll entries; never use guest token as native bit index. |
| Native observation | Serialize completion observation within `R`, capture readiness and native SO_ERROR consumption, and retain consumed/guest pending error in that same record. Zero SO_ERROR without completion evidence remains pending. Success enters write set; refusal enters exception set even if native backend reports writability. |
| Publication/failure | Publish ready subsets through original set operands. Guest SO_ERROR uses the qualified read/clear protocol; internal probes must not erase its error invisibly. A fault after native consumption records actual native and guest-consumption stages, never restarts connect or fabricates success. Exact guest-clear versus output-fault order is an API gate. |
| Retirement | Binding retirement stops new attempts. Release native owner after scoped borrowers leave. Kernel TCP state after legitimate close is not detached Forge ownership. |
| Gates and outcome | **Coherent, production-gated.** IO-G04/10/11 and NET-V03/06/12/14 cover classifier, consumption/re-observation, contextual errors and translated execution. General cardinality/reconnect are separate extensions. |

## IO-C09 — TCP send/receive, half-close and final retirement

**Profile:** connected guest-nonblocking TCP, positive request ≤64 KiB, flags zero,
SD_SEND and default close; no hidden wait to fill a request.

| Boundary | Concrete composition |
| --- | --- |
| Participants and authority | Each `Q` admits original `S/R/N` and connection/direction state. Validate positive signed length/flags/policy and MEM A. Send owns a complete bounded snapshot before effects; receive owns staging and original writable destination. Thread owns last-error publication. |
| Native execution | One nonblocking send returns actual prefix/would-block/error. One receive returns actual available prefix, would-block/error or positive-request EOF after graceful queued data drains. Prior readiness reserves no data or capacity. |
| Publication/effects | Winsock int return count is distinct from a DWORD memory count. Copy valid receive prefix through MEM and apply API error policy. A partial send is returned as partial. Sent or consumed data survives late publication fault; no replay. |
| Half-close | SD_SEND changes transmit direction with `S/N` still live. Receive can continue; peer FIN means EOF only after queued bytes drain. Do not retire the binding or invent two-direction shutdown. |
| Failure/close | Contextual transport errors remain attached to original connection. Final consuming closesocket stops new admission and settles family state, then disposes `N` after scoped native last use. No file cursor/share policy or arbitrary-import alias is attached. |
| Process/provider settlement | Final WSACleanup and process cutoff remain distinct owners. No guest continuation or native callback is required to release the socket. Retained kernel transport state after close is not a Forge native borrower. |
| Gates and outcome | **No ownership contradiction.** IO-G03–05/09–11 and NET-V01/06/08/12/14 require partial/EOF/half-close/fault/close qualification. Other shutdown directions, zero-length stream requests, OOB/PEEK/WAITALL and linger remain deferred. |

## IO-C10 — Native accept followed by failed socket publication

**Profile:** eventless nonblocking TCP server milestone with explicit local and
inbound-peer permission.

| Boundary | Concrete composition |
| --- | --- |
| Participants and identities | Listener `Sl/Rl/Nl` stays independent. `A` reserves accepted `Sa/Ra/Ca` and quota; new native owner `Na` is never the listener identity. Optional peer sockaddr and signed length are separate original MEM operands. |
| Admission | Check startup/listener/mode/policy/grant and capacity. Admit omitted peer-output pair or complete disjoint outputs with full initial-profile capacity; verify A before native accept. |
| Native effect/ownership | One native accept returns would-block/error or immediately owned `Na`. Observe peer identity, establish required nonblocking/selected option inheritance, and evaluate actual inbound peer policy. The peer can already observe an accepted connection. |
| Publication failure | Inject peer-policy rejection, epoch/process cutoff, inherited-state preparation failure or late output/binding failure. `A` retains cleanup ownership; no live guest socket is invented. Output writes follow the selected API order; a successful first output remains recorded if a later output fails. |
| Commit and cleanup | Commit `Sa→Ra` only with live original epoch/target authority. Otherwise close exactly unpublished `Na` after last native use and release reservation/state. Listener remains live unless a separate retirement owns it. Closing `Na` does not undo the accepted connection or earlier peer observations. |
| Notifications | No event/message registration is inherited in this initial profile. A later registered listener needs explicit accepted registration/context ownership rather than copying a native callback pointer. |
| Gates and outcome | **Coherent, server-gated.** IO-G03/04/10/12, NET-V02/09/10/12 require actual mode/options inheritance, publication/output order, peer-policy and cutoff fault-injection cases. |

## IO-C11 — UDP truncation and independent source-address output

**Profile:** later unconnected controlled-peer IPv4 UDP milestone. Admission also
requires NET-V14's selected ICMP/asynchronous-error policy.

| Boundary | Concrete composition |
| --- | --- |
| Participants and identities | `S/R/N`, scoped receive `Q`, original data `Md`, source-address `Ma` and signed length `Ml`. Each output is independently authorized; one native call does not collapse their MEM obligations. |
| Admission | Check startup/mode/UDP/profile/policy, bounds, exact output pair/capacity and disjoint ranges; establish A and owned staging. No stream cursor or TCP EOF policy applies. |
| Native effect | Consume one message with actual truncation metadata, such as recvmsg. Eight bytes into three means a valid prefix and discarded remainder; count equal to capacity alone proves nothing. A zero-byte message still has valid message/source semantics. |
| Guest publication | Apply qualified data/address/length order. Truncation exposes allowed prefix/source outputs but returns SOCKET_ERROR/WSAEMSGSIZE, not successful short-datagram count. Decode only actual source extent. |
| Late failure | If data copy succeeded but address/length publication fails, preserve earlier output and datagram consumption; do not put it back, repeat receive or write a replacement mapping. Pre-effect failure consumes nothing. |
| Prior-datagram errors | A later sendto/recvfrom may report an earlier datagram's ICMP outcome. Preserve actual operation progress, pending-error consumption/readiness and post-error usability. Do not convert it to TCP reset, fabricate current send success or replay the earlier send. |
| Retirement | Release `Q` staging/grants after native/publication settlement; close according to datagram socket ownership. No fictional queued remainder survives truncation. |
| Gates and outcome | **Explicitly gated, no unowned obligation.** IO-G04/10/13 and NET-V04/06/12/14 require exact zero/truncation/source/fault/queue/ICMP behavior. Connected filtering, overrides/reconnect, shutdown and broader errors remain deferred. |

## IO-C12 — Process retirement with live resource obligations

**Profile:** existing managed-primary execution plus bounded synchronous resources.
Internal EXEC sealing and public host-visible completion are distinct boundaries.

| Boundary | Concrete composition |
| --- | --- |
| Participants and identities | Composition owns `P`, Windows bindings/storage, Winsock epoch, filesystem-domain memberships and provider state. Scoped acquisitions/operations retain original native/resource dependencies. EXEC owns cutoff/invocation; MEM owns stack/mapping retirement. |
| Existing running restriction | External process close while Running still returns BUSY. A synchronous native file operation must finish/settle before its call unwinds; it is never detached. Socket connection/kernel state may outlive its call but owns no escaped Forge call context. |
| Guest cleanup/seal | Any allowed guest termination callbacks run only in their existing provider/EXEC phase while admission remains valid. After the internal terminal result, no guest callback, continuation or fresh service invocation is admitted. This scenario does not authorize guest cleanup after seal. |
| Pending acquisitions | Close new admission. An `A` committed before cutoff appears in retirement's binding inventory; an `A` losing to cutoff aborts while retaining enough native/domain state to settle. An unidentified-creation exclusion remains until native effects can no longer arrive. |
| Bindings/family semantics | Retire this occurrence's bindings, preserving other occurrences' domain claims. Stop fresh operations. File sharing lasts while pending/native-effect users need it. Socket cleanup follows its family policy; no universal shutdown/close rule is imposed. |
| Native/provider obligations | Drain scoped native users and separately admitted future carrier duties. Provider native finishing retains its declared endpoint dependencies even after guest binding admission ends; this is cleanup authority, not fresh guest access. Eligible CRT streams finish before captures release; tagged faults skip that finishing. Provider buffers/state settle before their native dependencies disappear. |
| Release/public result | Remove final object registry associations while native identity is pinned, release native owners once and destroy storage/remaining mappings in their owners' order. Publish existing EXITED/FAULTED result only after all required Forge-owned native duties settle. Retaining completed process storage does not retain its captures. |
| Failure/progress | Preserve native failures/consumption status; never repeat release or invoke guest code to make cleanup work. A future operation incompatible with this terminal boundary is gated until an explicit EXEC/RTP change, not detached to make return prompt. |
| Gates and outcome | **Coherent under current managed restriction.** IO-G03/05/08–10 and FS-G14/15/NET-V01/08 require actual exit/fault/registration and provider-order tests. Blocking cancellation or retained carriers additionally require IO-G14; not an initial synchronous dependency. |

## IO-C13 — Future retained operation completes after binding removal

**Profile: deferred.** A named retained read/receive consumer needs real MEM
original-binding access plus EXEC/CONC/carrier/native-drain qualification.
Whole-call A cannot extend across a completed invocation or expired stack.

| Boundary | Concrete composition |
| --- | --- |
| Participants and original identities | Independent owner holds `Q` incarnation, original `Rold/Nold`, native request/staging, admitted action, original MEM operands and carrier obligation. Old guest binding can disappear and its number can name `Rnew`; reuse does not change `Q` or grant authority over `Rnew`. |
| Submission | Reserve operation/buffer/carrier budgets before native submission. Establish specific resource grant, MEM B and carrier/EXEC publication rules. File operations retain any share claim needed while effects remain possible. No native context points into an expired host/guest stack. |
| Binding removal | Stops fresh lookup without automatically revoking `Q`'s native or MEM duties, suppressing every notification or granting another operation. Retained storage alone authorizes none of those decisions. |
| Completion/cancellation | Race through one native terminal claim. Cancellation request/acknowledgement is not completion. Preserve actual sent/written/consumed progress and outcome; native request/buffer ownership lasts through native last use. |
| Original publication | If original MEM and guest-publication authority remain valid, publish through original operand despite handle removal. If memory was revoked/reused, reject under MEM mutation ordering without writing replacement bytes. Same OVERLAPPED VA need not be the same operation incarnation. |
| Notification/EXEC | Delivery is independently owed, delivered, suppressed or retired by the selected carrier. Live process can admit eligible notification; cutoff forbids guest execution. Queued-message rules are not replaced with a universal stale-event suppression rule. |
| Registration versus logical record | Remove/drain native registration/handler before descriptor/context release. A detached queued logical event may retain original provenance after native removal, but is not a native borrower and cannot resolve a reused fd. |
| Final settlement | Release `Q` charges/retention only after native, cancellation, publication, notification and ownership duties settle. Native safety cleanup requires no guest execution, but still must finish before public terminal return under current guarantees. |
| Gates and outcome | **Extension identified; implementation blocked.** IO-G04/14, IO.1b retained gates, actual MEM B, EXEC/CONC cutoff/drain, family close/share and selected NET-V05/06/11/12 carrier gates remain required. No registry, async engine or concurrent guest support is introduced. |

## Composition outcome

These scenarios leave no unowned synchronous duty in the selected design. Late
publication failure retains external effects; storage survival restores neither
operation, memory nor execution authority. Remaining blockers are named consumer
qualifications: whole-call A, ordinary native disposal/publication, creation/import
ordering, socket error/readiness mediation, accepted-state publication, UDP errors
and the deferred retained-operation contracts. Architectural acceptance must not
mark those production gates complete.
