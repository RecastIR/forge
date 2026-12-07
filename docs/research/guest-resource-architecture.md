# Guest resource identity, ownership and lifecycle

## Status and recommendation

**IO.1a — research recommendations for maintainer review.** No decision in this
report is accepted merely because this document exists or is merged. The work
changes no production runtime, compiler, public ABI or admitted Windows API.

**Recommend a composed architecture:** a process-owned table for the ordinary
Windows handle families that a concrete consumer needs, typed resource state,
explicit access authority, and existing native RAII owners. Keep CRT descriptors,
FILE objects, Winsock-specific operations, guest-address-based critical sections,
memory backing and execution identities in their respective domains. Share a
lifetime contract where justified; do not build a universal object hierarchy or
compatibility server.

Forge can extend its standard-stream infrastructure in this direction. Its useful
foundation is the existing separation of process ownership, Windows semantics,
checked guest memory and native descriptor ownership. The three owning standard
slots are **not yet** a general handle table, and their bit-63 representation is
not a qualified general Windows handle encoding.

Three distinctions drive the recommendation:

1. A guest handle identifies a table entry in an API and process context. The
   entry refers to an object and carries its own granted rights and attributes.
   An independent open of the same file is normally a different open object.
2. Removing a handle, performing last-handle cleanup and destroying a retained
   object are different events. Retention prevents premature reclamation; it
   does not promise that a closed or retiring object remains operational.
3. Keeping an object, process record or memory backing alive grants neither
   guest-memory access nor admission to execute guest code.

The Windows and native contracts supporting those distinctions are recorded in
the [upstream inventory](guest-resource-qualification/upstream-sources.md).
The [source audit](guest-resource-qualification/source-audit.md) and
[qualification record](guest-resource-qualification/README.md) provide the
implementation and experimental evidence separately.

## 1. Baseline and evidence boundaries

**Audited baseline:** [9f19919e39b1c236339aaa8182a42477f34cd2a6](https://github.com/RecastIR/forge/commit/9f19919e39b1c236339aaa8182a42477f34cd2a6),
the current main fetched on December 7, 2026 (America/New_York). It includes
MEM.2a.1 and MEM.2a.2. The preliminary audit named the same revision; this
investigation independently inspected the current files rather than treating
that earlier audit as proof.

| Label | Meaning |
| --- | --- |
| **Current** | Inspected implementation at the exact baseline. A test being present does not mean this investigation executed it. |
| **Established input** | A contract already owned by the memory, runtime or provider documentation; its adoption status remains that document's. |
| **Documented** | A cited Windows, Darwin or upstream contract. It is not a Forge implementation result. |
| **Observed** | A retained experiment with source identities, environment, commands and outcomes. Its scope is limited to that specimen. |
| **Proposed** | An IO.1a recommendation requiring maintainer review. |
| **Deferred / unverified** | A named consumer, contract or native observation remains outstanding. |

The memory architecture is authoritative for the landed MEM.2a stages. Older
status summaries in RTP, EXEC, CONC and ARCH reports describe their own earlier
baselines. This report neither downgrades landed memory work nor adopts those
reports' proposed synchronization or provider mechanisms.

Supporting material has one responsibility each:

| Record | Responsibility |
| --- | --- |
| [Source audit](guest-resource-qualification/source-audit.md) | Current owners, borrowers, registration, termination, tests and integration boundaries |
| [Upstream sources](guest-resource-qualification/upstream-sources.md) | External contracts, pinned implementation inventory and reuse/licensing assessment |
| [Experiments](guest-resource-qualification/README.md) | IO-R01–IO-R15, reproducers, retained observations and their limits |
| This report | Proposed model, decision ledger, invariants, risks, roadmap and downstream handoffs |

Historical evidence integrity, source applicability and current qualification
remain separate, following [the repository evidence model](evidence-revisions.md).
No Linux result is native Darwin evidence. No host reference or model prototype
proves that a new guest API executes through Forge.

The retained native-reference corpus passed on Windows x64 and Darwin ARM64,
including normal and ASan/UBSan Darwin profiles, at producer revision
`80fda348d65009ccc80e17779408183e2ecdd51e`. Windows recorded thirteen API
observations and three model checks; each Darwin profile recorded eleven native
observations and the same three model checks. Exact environments, raw receipts,
failed attempts and historical/applicability validation are in the
[qualification record](guest-resource-qualification/README.md#recorded-results).
Those bounded results support the proposed distinctions without adopting them
or resolving the later consumer obligations.

## 2. What the current implementation establishes

The detailed file-by-file audit is [here](guest-resource-qualification/source-audit.md).
The important consequences are:

| Current mechanism | What can be reused | Boundary that must remain explicit |
| --- | --- | --- |
| Managed occurrence owns WindowsProcessState and its StandardHandles | Process composition and staged registration | A process may own many resources without putting Windows state in core |
| StandardHandles captures three native descriptors | Current selection, classification and rollback behavior | Its three slots combine selection, guest handle and resource ownership; general close/duplication will require separating them |
| Descriptor is move-only and closes its own duplicate | Native RAII and failure handling | Its capture/classification/output methods are standard-stream-specific; not every resource is a descriptor |
| issueToken supplies non-recycled internal tokens; standard handles tag bit 63 | Exhaustion without wrapping and rejection of foreign process values in the current subset | Global issuance is not cross-process access authority and is not a Windows ABI encoding specification |
| WriteFile and CRT output borrow the captured descriptor | Narrow synchronous operation boundaries and checked buffers | A borrow has no retained reference; it relies on the current managed invocation/lifecycle contract |
| RUNNING excludes run/close of that managed occurrence | Existing destruction exclusion during execution | It is **per managed process**, not a host-global serialization rule; independent managed processes can run concurrently |
| Terminal run paths retire captured descriptors before publishing public process completion | Mandatory native cleanup order | Core may already hold an internal terminal execution result; guest cleanup is outcome-specific and asynchronous drain is not implemented |
| CRT streams keep provider-specific buffering and guest FILE state | Existing state ownership and dependency direction | Their references to standard platform output are not general UCRT descriptor interoperability |
| Critical sections are keyed by guest address and track owner/depth | Existing resource-specific state | They are not HANDLE objects; contention and general waits remain unsupported |
| AddressSpace owns allocation, backing and view records | The existing memory authority | A file/mapping resource must not create another address map or equate a BackingId with a file identity |

The current owner chain prevents an ordinary synchronous service from observing
its own StandardHandles destruction while that occurrence is RUNNING.
This is a source-level justification for the supported profile, not a proof of
general concurrent lookup/close, foreign-thread callbacks or retained native I/O.
The lower-level embedding APIs retain their separately documented caller
obligations. [Runtime ownership](../runtime-architecture.md#resource-ownership-and-borrowing)

## 3. Identity model

**Proposed:** identify a thing in the domain that owns it. Introduce an explicit
stored ID only when a current consumer needs stable comparison, diagnostics or
lookup; an owning object/reference can be its internal identity initially.

| Domain | Authoritative owner and meaning | Representation needed now or at first consumer |
| --- | --- | --- |
| Guest process occurrence | Execution/composition; one instantiation, not a host PID | Reuse current occurrence identity |
| Guest thread | Execution core; logical guest thread independent of native carrier | Reuse current token; general thread support is deferred |
| Guest-visible handle | Windows API value interpreted in process and family context | Keep current ABI behavior until a separately reviewed encoding transition |
| Handle-table entry | One live binding, granted rights and attributes | Internal entry incarnation if lookups can outlive mutation; not necessarily guest-visible |
| Resource object | Shared file-open, event, pipe endpoint, socket state, etc. | A stable owner/reference; wide non-recycled ID only where observable internally |
| Native resource | Owned fd, mapping, Mach right or other native capability | The matching native RAII owner; an integer alone is never a retained reference |
| Filesystem object | File identity beneath paths and opens | FS.1 selects volume/file identity and scope; path or fd equality is insufficient |
| Memory backing | Core-owned backing incarnation and its native storage relationship | Reuse BackingId and the address-space owner; not a file-object ID |
| CRT/runtime descriptor | Descriptor index in one runtime occurrence and profile | Provider-owned table; the integer is not a Win32 handle |
| Pending operation | One admitted operation and completion ownership | IO.1b; not a reused handle, fd, buffer address or invocation token |

### Identity examples that the model must preserve

Two duplicated file handles have different entries and can have different
attributes/rights while referring to the same file-open object and position.
Two CreateFile opens of the same filesystem object can have separate positions
and separate open/share obligations. Two POSIX descriptors made by dup share an
open-file description, while two open calls need not. These are three different
identity relationships. [Windows duplication](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle)
· [Darwin duplication](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/dup.2.html)

A closed fd number can be reused by an unrelated file. A closed guest handle
value can later name a new object according to the selected Windows profile.
An in-flight operation that already resolved the old entry must not re-resolve
that integer and silently act on the replacement. Conversely, keeping an
internal incarnation does not promise that a stale guest integer is rejected
forever. IO-R06 distinguishes the observed reuse sequence from a universal
allocation rule.

Two resources can have equal numeric values in different guest processes or
API domains without being the same resource. A named event can be shared without
any native fd. A mapping/view can outlive an originating file handle. A thread's
execution can end while its observable thread object remains referenced.
No equality of pointers, descriptors, paths or numeric handles substitutes for
the owning domain's identity rule.

MEM.2a.2 can also record distinct BackingId values that borrow overlapping native
bytes. Neither ID inequality nor native address equality establishes a universal
alias or filesystem identity rule. [Memory backing contract](../guest-memory-architecture.md)

## 4. Handle representation, namespaces and authority

### 4.1 Preserve the present subset; qualify a general encoding separately

The current bit-63 tag distinguishes Forge's standard handles from small host
descriptor numbers and avoids NULL and INVALID_HANDLE_VALUE. Its issuance
counter is not a slot index, and its exhaustion behavior must not silently wrap.
This works within the currently admitted opaque use of standard handles.

It must not become the default general Windows encoding by inertia. Microsoft
documents interoperability between 32-bit and 64-bit applications using the
significant low 32 bits, with truncation/sign extension in the described cases;
DuplicateHandle also accounts for the target process width. That is a concrete
counterexample to encoding indispensable guest identity solely in bit 63.
[Interprocess communication](https://learn.microsoft.com/en-us/windows/win32/winprog64/interprocess-communication)

**Proposed boundary:** ordinary service adapters decode a guest ABI value and
validate its family/sentinel rules; internal objects and incarnations remain
independent of guest pointer width. Preserve wide identities internally. Before
admitting general conversion, duplication, inheritance or another guest ABI,
qualify supported narrowing/extension, pseudo-handles, invalid sentinels,
exhaustion and reuse. Do not select a slot/generation bit split or implement
32-bit support here. [ARCH.1](guest-architecture-extensibility.md)

### 4.2 Share ordinary handle infrastructure where semantics agree

Use one process-owned ordinary handle namespace for admitted resources that
participate in the same Windows operations. Each entry refers to a typed
resource and records granted rights and handle attributes. Lookup is supplied
with the caller process, API family, expected type and required operation.
The resource is never recovered by casting the guest value to a host pointer/fd.

Do not make families interchangeable. SOCKET, CRT fd, FILE pointer, HKEY,
window/GDI handles and ordinary kernel-object handles have overlapping but
different APIs. For example, a Winsock socket must use closesocket; duplication
uses its specified Winsock route rather than indiscriminate DuplicateHandle.
Some generic handle-attribute APIs can nevertheless accept sockets. Consequently
the architecture needs explicit family interoperability, not an assertion that
every family has a disjoint numeric range.
[CloseHandle](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-closehandle)
· [DuplicateHandle](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle)

Pseudo-handles are API-specific context-relative references, not permanent table
entries. Resolve their meaning before ordinary lookup and apply the operation's
rules. NULL and INVALID_HANDLE_VALUE are not interchangeable failure values.
Cross-process duplication names both source and target process authorities;
observing another process's integer does not grant access.

### 4.3 Authority has four separate layers

| Layer | Question and owner |
| --- | --- |
| Windows granted access | May this entry authorize this guest operation? The platform API/type contract decides. |
| Forge host access policy | May this guest obtain/use this host resource at all? Platform mediation applies the embedding policy. |
| Native OS permission | Will the host operation succeed under the host credential and native capability? The host OS decides. |
| Isolation | Can arbitrary translated/native code escape these boundaries? A separate trust and isolation design must answer. |

Requested access is not automatically granted access. Store the admitted grant
and attributes in the appropriate entry/authority record rather than deriving
them repeatedly from the native descriptor's access mode.

An admitted operation snapshots or carries the exact authority needed along with
its retained resource reference. Retaining an object alone does not authorize a
new operation. Duplicating a handle is an explicit, type-specific authorization
operation: reduced rights must remain reduced, but a universal rule that rights
can *never* increase would also misstate Windows. DuplicateHandle documents
type-dependent cases; a read-only file handle cannot be upgraded to read/write
by duplication. Inheritance likewise preserves a defined grant and attributes,
not an unrestricted owner capability. [DuplicateHandle contract](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle)

Resource limits belong to admission: per-process entry/object quotas, native
acquisition failure and retained-operation limits must have bounded failure
paths. The limits and error mapping are profile decisions, not a sandbox claim.

## 5. Creation, lookup, duplication and closure

The following diagrams are proposed ownership flows, not implemented interfaces.
Operations have API-specific effect boundaries: safe rollback of unpublished
owners does not imply that a completed file creation or write can be undone.

### 5.1 Acquire privately, then publish

~~~mermaid
flowchart TD
    A["Validate API, policy and capacity"] --> B["Acquire native or Forge-owned state"]
    B --> C["Establish RAII owner and typed object"]
    C --> D{"Publication admitted?"}
    D -->|Yes| E["Install entry with rights and attributes"]
    E --> F["Commit guest-visible result"]
    D -->|No| G["Release unpublished owners"]
    G --> H["Report failure and preserve committed effects"]
~~~

Creation stages the object and entry privately. The publication boundary must
make ownership transfer unambiguous under failure. A service with guest output
memory follows its specified probe/write ordering; a preflight must not be
invented if it changes documented Windows effects. If output publication fails,
release newly acquired unpublished ownership and preserve already committed
external effects according to that API. IO-R14 tests a bounded rollback model,
not every filesystem creation failure.

### 5.2 Lookup establishes a scoped result

In the current synchronous subset, a borrow is valid only while the managed
process owner and relevant object/entry cannot disappear or be reassociated.
Document that scope at the boundary. End a raw borrow before callbacks,
uncontrolled native code or a blocking transition that permits mutation.

With concurrent close or retained operations, lookup must atomically validate
the entry/type/grant and acquire the needed object reference **before** table
mutation can release it. Return the object identity plus admitted authority,
not a raw fd or an integer to resolve again later. Release the table lock before
blocking native work or guest callbacks. A resource-state lock or operation
protocol separately protects shared positions, signaling state and queues.

### 5.3 Duplication creates a new entry

~~~mermaid
flowchart TD
    A["Validate source entry and source process"] --> B["Retain object while source is stable"]
    B --> C["Authorize target process and requested rights"]
    C --> D{"Target publication succeeds?"}
    D -->|Yes| E["New entry references same object"]
    D -->|No| F["Release unpublished target ownership"]
    E --> G["Apply API-defined source-close effect"]
    F --> G
~~~

The final box is deliberately API-dependent. For ordinary duplication there is
no source-close effect. Windows DUPLICATE_CLOSE_SOURCE closes the source
regardless of the reported error status; a failure cannot be described as an
unconditional restoration of all original state. The exact point at which
validation and this flag's effect occur needs profile-specific qualification.
The diagram does not prescribe an unsupported transactional ordering.
[DuplicateHandle](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle)

Duplicating a guest handle need not duplicate its native fd. Two entries can
share one resource object whose native owner closes exactly once. A separate
native duplication is required only when a concrete ownership/interop contract
needs another independently closeable native capability.

### 5.4 Closing a handle is not final destruction

This flow begins only when the API commits a **consuming** close. A close
attempt that leaves its handle valid must not permanently detach the entry.
For example, closesocket can fail with WSAEWOULDBLOCK for nonblocking positive
linger while leaving the socket valid and initiating no disconnect. The
resource-specific protocol decides whether consumption occurs; the diagram does
not prescribe a universal detach-before-native-call implementation.
[closesocket failure rules](https://learn.microsoft.com/en-us/windows/win32/api/winsock/nf-winsock-closesocket)

~~~mermaid
flowchart TD
    A["Validate and commit consuming close"] --> B["Remove this entry from lookup"]
    B --> C{"Last guest handle to this object?"}
    C -->|Yes| D["Run resource-specific cleanup or cancellation"]
    C -->|No| E["Other handles retain ordinary access"]
    D --> F["Release this entry's object reference"]
    E --> F
    F --> G{"Any operations, views or other owners remain?"}
    G -->|Yes| H["Keep required state; no implied new authority"]
    G -->|No| I["Finalize native owner and reclaim object"]
~~~

The type defines close semantics, protection attributes, cleanup and errors.
Do not treat storage reference count as the only retirement signal.
Windows driver contracts explicitly distinguish last-handle cleanup from
last-reference close; pending users can require state to remain after cleanup.
[Cleanup versus close](https://learn.microsoft.com/en-us/windows-hardware/drivers/kernel/errors-in-handling-cleanup-and-close-operations)

Retained references prevent use-after-free; they do not make every close/use
race a supported guest behavior. Closing a handle while WaitForSingleObject is
pending is documented as undefined. Winsock imposes its own restrictions on
concurrent closesocket and other calls, and close can return before cancellation
completion. IO.1b must preserve completion/buffer obligations without inventing
Windows guarantees for those unsupported races.
[WaitForSingleObject](https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject)
· [closesocket](https://learn.microsoft.com/en-us/windows/win32/api/winsock/nf-winsock-closesocket)

## 6. Native ownership and resource-specific state

**Retain Descriptor as an existing concrete native owner.** Its move-only
ownership and scoped integer borrow are useful now. Its capture, stream
classification, signal checks and output methods need not become the interface
of a file, socket, event or Mach-right manager.

| Native acquisition | Ownership contract |
| --- | --- |
| Duplicate an embedding descriptor | Forge owns the duplicate; embedder retains the original. Shared offset/status flags remain shared. |
| Borrow an embedding descriptor | Host promises its lifetime and relevant shared state for a named scope. No asynchronous retention without a stronger contract. |
| Transfer a descriptor | Exactly one boundary relinquishes the former owner and installs the new owner. Failure timing must be explicit. |
| Open file / create pipe / create socket / accept connection | Establish the appropriate native owner immediately, including partial endpoint and publication failures. |
| Share a resource object | Share the typed resource's ownership/state; do not create multiple wrappers that each believe they exclusively own the same fd. |
| Acquire a non-fd resource | Use its own native owner, for example a mapping or Mach-right wrapper, when that consumer exists. |

dup/F_DUPFD_CLOEXEC gives a new descriptor entry, not independent file state.
Changing O_NONBLOCK, append state or an open-file-description-specific signal
flag through the duplicate can affect the embedder. Descriptor-local
close-on-exec is different. The current code inspects signal policy rather than
modifying it; preserve that ownership boundary. If an API needs independent
offsets or status, qualify a different native mechanism instead of assuming a
duplicate isolates state. A second open changes identity/share semantics and
is not automatically an equivalent replacement. [Darwin dup](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/dup.2.html)

Native close can fail. Destructors must remain non-throwing, but an API that
reports close/flush errors needs an explicit finishing operation at the correct
semantic boundary. Do not retry close blindly after an ambiguous error while
another thread can reuse its integer. Exact Darwin close-error and Windows
error-reporting policy is a named consumer obligation, not settled by this
research. No cleanup mechanism should close a different object's recycled fd.

## 7. Resource-family compatibility matrix

All rows describe proposed consumers, not new support. The upstream inventory
identifies the corresponding contracts and counterexamples.

| Family | Reference identifies / shared state | Per-handle or per-reference state | Lifetime and closure owner | Common contract and exception |
| --- | --- | --- | --- | --- |
| Standard streams | Current captured platform endpoint; output shares native open state | Standard-slot selection is separate from eventual handle grant | Current process owns captures; future ordinary entry owns its reference | Reuse capture/retirement. GetStdHandle/SetStdHandle selections must not become extra object owners. |
| Regular files | Open-file object, distinct from filesystem file identity; position/share obligations | Granted access, inherit/protect attributes | Typed file object owns native open capability | Common table fits. Independent opens must remain distinct; share/delete semantics need FS.1. |
| Pipes | Endpoint object plus shared pipe state | Entry rights/attributes; read vs write endpoint | Endpoint owner; last writer affects EOF | Duplicated writer keeps endpoint alive; a single bidirectional generic object is insufficient. |
| Sockets | Socket/provider identity, transport state and the selection registrations shared by duplicated sockets | Only attributes proved descriptor-local by the selected Winsock profile | Winsock policy plus native socket owner | Explicit socket close/dup routes; shutdown is not reference destruction. WSAAsyncSelect/WSAEventSelect state is shared across duplicates, and pending completion has separate lifetime. |
| Events | Signaled/manual-reset state shared by handles | Access and attributes | Platform synchronization subsystem; need not own an fd | Common typed handle/reference fits; wait algorithms belong to IO.1b/CONC. |
| Mutexes | Synchronization object plus owning guest thread and recursion | Handle grant, distinct from thread ownership | Object owner and execution lifecycle cooperate | Closing a handle does not release a mutex; thread termination can abandon it. |
| Semaphores | Shared count and maximum | Access/attributes | Synchronization subsystem | Shared waitable state; count is not a reference count. |
| Threads / processes | Observable execution object and lifecycle | Rights/attributes | Execution core owns identity/state; platform object observes it | Object retention is not permission to execute or keep a terminated thread running. |
| File mappings | Mapping/section object with size/protection and backing relationship | Mapping-handle access; each view has separate memory authority | Mapping subsystem retains backing; AddressSpace owns published views | Closing file/mapping handles need not revoke existing views; no second memory authority. |
| Completion ports | Queue and associated operation/resource relationships | Handle grant and dequeue participation | Future I/O queue owner | Completion references can form cycles; association/closing rules are specialized. |
| CRT streams | FILE buffer/mode/error state in one runtime occurrence, then descriptor/platform relationship | Stream-local state and descriptor mode/ownership | Runtime occurrence owns FILE/fd state; explicit transfer to/from platform | Coherent provider state domain; do not equate FILE, fd and HANDLE. |
| Critical sections | Guest-address-identified synchronization storage | No ordinary handle entry | Current Windows process address registry; guest thread ownership | Keep specialized; guest storage/reinitialization rules differ. |
| Guest allocations | Allocation/backing/view records and access metadata | Permissions and view mappings | AddressSpace | Never insert ordinary allocations into a Windows handle table merely to share lifetime code. |

Equal state fields do not establish a useful inheritance hierarchy. An event's
signal bit, a socket's shutdown state and a file's last-handle cleanup are not a
common universal close implementation.

## 8. CRT and runtime-provider interoperability

The current Forge implementation is a bounded legacy MSVCRT standard-stream
profile. UCRT experiments are a separately named reference profile; they do not
change that existing contract or prove cross-runtime compatibility.

| API/scenario | Required ownership interpretation |
| --- | --- |
| _get_osfhandle(fd) | Returns the descriptor's underlying platform handle as a borrow; does not grant another close obligation |
| _open_osfhandle(handle, flags) | On success, transfers the supplied handle's ownership into the CRT descriptor; caller must not close it independently |
| _dup(fd) | Creates a new CRT descriptor with its own close obligation and qualified shared underlying file state |
| _close(fd) | Closes the descriptor and its owned underlying OS handle under that runtime profile |
| _fdopen / fdopen | Select the exact runtime; creating a FILE associates it with the supplied descriptor. Do not assume a hidden duplicate. |
| fclose(FILE) | Disposes stream state and closes its associated descriptor/OS handle according to the profile; flushing effects/errors are distinct |
| Two FILE values wrapping one fd | Without an explicit duplicate or qualified borrowing convention, there are competing close obligations, not automatically two safe independent owners |
| Several modules using one CRT occurrence | Share that occurrence's descriptor table, locks, errno rules and stream ownership |
| Distinct CRT occurrences | Descriptor integers and FILE layouts/state are occurrence-local. Crossing them needs an explicit interoperable OS-handle transfer/duplication contract. |
| Closing through another API family | External closure can invalidate a CRT-owned handle; retention does not legitimize double close or a later recycled-value association |

The Microsoft CRT contracts and implementation comparisons are in the
[source inventory](guest-resource-qualification/upstream-sources.md).

An upstream CRT may own buffering, descriptor allocation, stream state and
runtime locks as a coherent domain. It must route platform-handle operations
through Forge's authoritative resource mediation. It cannot independently close
a native fd that another Forge owner believes it exclusively owns.

Provider cleanup that executes guest code must finish while guest cleanup is
admitted. Host-only stream finishing and native descriptor retirement can occur
after the invocation ends, as they do in the current managed run path. Platform
resources retained elsewhere can survive that runtime occurrence. Platform
retirement must not depend on successfully executing an upstream guest CRT
destructor. Preserve RTP's distinction between guest cleanup, host-only
finishing and mandatory native safety cleanup.
[RTP ownership and retirement](../runtime-provider-architecture.md#initialization-rollback-and-retirement)

## 9. Synchronization, memory and execution

### 9.1 Synchronize relationships, not everything with one lock

| Relationship | Required boundary before admitting races |
| --- | --- |
| Lookup versus close/reuse | Validate entry and acquire reference in the same synchronized lookup; detach prevents new admissions |
| Duplicate versus close | Pin the selected source identity before it can be removed; target publication and requested source-close effect follow API rules |
| Publication versus process termination | Process lifecycle admission decides whether a new entry may become visible |
| Native operation versus native destruction | Operation retains exactly the native/resource owner it uses until completion/quiescence |
| Mutating shared resource state | Resource-specific lock/protocol; e.g. offset, queue, signal or shutdown state |
| Blocking operations | No table/core registry lock spans a blocking native call; retain required ownership separately |
| Guest callback | Drop internal locks and obsolete memory borrows; enter through execution admission and revalidate afterward |
| Cross-process shared object | A stable object owner can outlive a single table; transfer authorization and lock ordering are a later explicit contract |
| Final reclamation | No remaining native user/operation may access released storage; release/deallocation occurs outside table locks where necessary |

The current instance mutex is not proof of safe concurrent services. It protects
specific metadata; standard output intentionally borrows resources while native
I/O executes outside that lock. Do not introduce a host-global resource lock.

Before concurrent guest execution, CONC must qualify lock ordering, per-thread
state, resource wait/progress semantics and interactions with memory authority.
An internal refcount can make reclamation safe without making guest shared
memory or resource operations semantically correct. IO-R15 is a bounded model
of one retention/identity hazard, not that broader qualification.

### 9.2 Preserve one memory authority

A platform file-mapping object may retain a backing owner and mapping policy.
Only AddressSpace publishes/removes allocations, backing/view relationships and
guest access metadata. A mapping handle is not an allocation; a file-open object
is not a BackingId; one mapping object may have several views and processes.
Do not infer backing aliasing from a common file path or native pointer.

After a view is removed or protected, retained storage does not authorize writes
through its obsolete guest VA. A pending operation must bind its original buffer
storage/identity and a completion policy. It must never re-resolve a reused guest
address and deliver into unrelated replacement storage. Whether I/O uses staged
copies, retained backing ranges, or another mechanism belongs to IO.1b and the
first memory consumer. Completion must re-enter the memory authority for any
guest-visible access that the selected contract requires.
[MEM contracts](../guest-memory-architecture.md#contracts-preserved-through-mem2-and-mem3)

**No new MEM milestone dependency is demonstrated.** Preserve the existing
separation of ownership, access authority, incarnation and mutation completion.
File-backed memory remains a named later consumer. A concrete shared-backing
interface change, if needed, requires a separate proposal supported by that
consumer; IO.1a does not add a retained-I/O API to core.

### 9.3 Retain the right thing

| Retention | What it can guarantee | What it cannot grant |
| --- | --- | --- |
| Typed resource reference | Required resource storage/native owner remains available for its admitted use | New rights, continued ordinary usability after cleanup, guest execution |
| Process occurrence reference | Composition/lifecycle storage remains addressable | Reopening admission after terminal publication |
| Guest thread record | Identity/status storage remains observable | A live execution context or scheduling permission |
| Backing reference | Old bytes stay allocated for a qualified external user | Access through a retired/reused guest mapping |
| Invocation/callback registration | Identity/provenance needed to attempt admission | Permission to resume after terminal result or with stale memory proofs |

Synchronous services and nested callbacks stay under the current managed
execution contract. Future completion delivery requires explicit process/thread
target, an admitted transition, memory publication and at-most-once terminal
operation state. None follows merely from keeping a C++ object alive.
[EXEC.1](guest-execution-state-research.md#6-host-services-and-nested-callbacks)
· [RTP termination](../runtime-provider-architecture.md#termination-responsibilities)

## 10. Process retirement and failures

### 10.1 Preserve today's terminal boundary

Current managed run paths retire captured standard descriptors before publishing
public process completion (the externally visible process state and outResult).
Core can already hold an internal terminal execution result, for example from
ExitProcess, while those descriptors remain live. Normal return/ExitProcess may
run the supported host-only CRT stream finish path after the invocation ends and
before descriptor retirement; fault/unsupported/native failure does not entitle
Forge to run arbitrary guest cleanup. Process close rejects a RUNNING occurrence
and later releases composition/core storage in the established ownership order.
[Source lifecycle audit](guest-resource-qualification/source-audit.md)

For future outstanding operations, preserve a stronger separation between
stopping admissions, resource-specific cleanup, safe drain and final storage
reclamation. The precise public API completion point is deferred to IO.1b/EXEC;
this proposal does not weaken today's terminal guarantee.

~~~mermaid
flowchart TD
    A["Terminal cause or host close request"] --> B["Close new ordinary execution and resource admission"]
    B --> C["Run only cleanup permitted by terminal cause"]
    C --> D["Detach process entries and request type-specific retirement"]
    D --> E["Cancel or drain admitted native users"]
    E --> F["Establish mandatory native safety boundary"]
    F --> G["Publish public process completion"]
    G --> H["Reclaim unreferenced storage; shared owners may remain"]
~~~

No guest callback is required to make an fd, buffer or native object safe to
release. If a native operation cannot stop synchronously, its owner and buffers
must remain held and isolated from invalid guest delivery until it actually
finishes. A failure to drain cannot be hidden as successful destruction.
The bounds, diagnostics and terminal-publication policy are an IO.1b obligation.

Closing ordinary admission does not itself revoke a separately admitted
guest-cleanup phase. Such guest cleanup must finish before its internal terminal
execution result is sealed; host-only finishing can follow that sealing.

| Exit/failure | Mandatory obligation | Guest/runtime cleanup |
| --- | --- | --- |
| Registration or partial acquisition failure | Release all newly owned unpublished resources; restore only reversible internal publication | Never call arbitrary guest code to make rollback safe |
| Normal return / explicit process exit | Stop new work and retire this process's entries/native obligations before the promised terminal boundary | Run only the supported, admitted CRT/guest termination contract |
| Guest fault / unsupported execution | Preserve committed effects; release native owners and prevent later guest delivery | No invented fallback guest destructors |
| Native runtime failure | Classify failure and preserve enough ownership to avoid unsafe release | Do not disguise failure as successful guest cleanup |
| Host-requested close while RUNNING | Preserve current rejection unless a separately reviewed cancellation contract changes it | No asynchronous close API introduced here |
| Guest thread termination | Coordinate owned mutex abandonment and future thread-scoped I/O without destroying unrelated process resources | Named thread implementation consumer |
| Shared resource after one process exits | Detach that process's entries; other authorized owners can retain the object | Do not kill shared state solely because its creator exits |
| Cleanup failure | Preserve safety and report observable errors at the API's specified boundary; final destructor remains non-throwing | Do not replay committed writes or double-close on retry |

## 11. Architectural alternatives

| Criterion | A: independent family registries | B: common typed handle table | C: general Windows object manager | D: composed minimum (recommended) |
| --- | --- | --- | --- | --- |
| Windows fidelity | Easy specialization; duplication/close rules can diverge | Good for ordinary handle operations; exceptions still needed | Broad shape resembles Windows, not automatic fidelity | Shared ordinary rules plus explicit family semantics |
| Lifetime correctness | Repeated acquisition/retirement protocols | Central lookup/reference boundary | Rich handle/object distinctions, large implementation surface | One common lifetime contract, concrete owners and type cleanup |
| Concurrency | Each registry invents cross-registry ordering | Table synchronization plus object locks | Comprehensive but costly to qualify | Small admission boundary; object-state synchronization remains local |
| Guest ABI extension | Encodings can drift per family | One codec can separate ABI from internal IDs | Large multi-ABI machinery may be premature | ABI decoding at platform edge; internal identity stays independent |
| RTP integration | Several ownership/transfer adapters | Clear platform capability transfer | Can overwhelm provider-specific state | CRT domains stay provider-owned; platform owner remains singular |
| Host isolation/failure | Each family repeats policy and rollback | Shared admission/limits help | More state and possible failure/cycle paths | Policy boundary plus native RAII; no sandbox claim |
| Performance/memory | Small for three slots; duplicated infrastructure grows | Entry/reference/type costs, potentially compact | Namespaces/type/security machinery without current consumers | Pay for entries/retention only when demonstrated; no claimed benchmark advantage |
| Testability | Simple local tests; cross-family identity hard | Common lookup/publication/close tests | Very broad semantic matrix | Common boundary tests plus family fixtures |
| Incremental adoption/reuse | Highest immediate reuse, later migration risk | Standard handles can be first consumer | Replaces too much too early | Preserve current capture/write and add only proven boundaries |
| Filesystem/network future | Risks incompatible sharing models | Files fit; sockets still need their own routes | Broad potential with unnecessary prerequisites | Ordinary file objects first; explicit socket and pending-op contracts later |

D includes the useful part of B. It is not a fifth parallel registry plus a common
registry over the same owners. The common table is authoritative for its admitted
entries; specialized subsystems are authoritative for their state or separate
API families. Registries that merely index existing objects must not become
independent native owners.

### Lifetime mechanisms considered

Exclusive RAII ownership already fits the current three captures and should
remain until sharing is needed. A shared reference is justified when independently
closable entries, operations or views must retain one object. Standard
shared_ptr is the repository's available default when that need exists; its
reference count does not encode handle count, last-handle cleanup or rights.
An intrusive count or compact registry-owned object can be evaluated later with
measured costs and equally explicit owners. Cycles require directed ownership
or weak back-references.

Tracing garbage collection adds nondeterministic native cleanup and no current
consumer. Generation tables can protect internal incarnation but do not solve
authority, native operation completion or guest reuse semantics by themselves.
Epoch/RCU reclamation depends on qualified readers and quiescence, and does not
replace asynchronous operation references. None is selected as production
machinery by this research.

## 12. Proposed architectural decision ledger

**All IO-D decisions below are proposed, not adopted.** Confidence concerns the
architectural recommendation, not unimplemented behavior. External evidence is
in the upstream inventory; current evidence is in the source audit; IO-R rows
identify the bounded qualification scenarios.

| ID | Recommendation and alternatives | Evidence / tradeoff | Dependency, risk and confidence |
| --- | --- | --- | --- |
| IO-D01 | Keep process, entry, object, native, filesystem, backing, runtime and operation identities distinct; avoid new IDs without a consumer | Duplicated versus independently opened file; existing token/BackingId domains; IO-R01/02/06 | Before first implementation. Risk: over-modeling; use existing owners. **High** |
| IO-D02 | Decode guest ABI values separately from wide internal identities; retain current opaque subset until reviewed transition | Current bit-63 code, ARCH.1 and documented Windows low-32 interoperability; reject embedding indispensable identity only in high bits | General handle/conversion consumer must qualify encoding, sentinels/reuse. **High boundary; encoding deferred** |
| IO-D03 | Use minimal process-owned ordinary handle table with typed objects; compose specialized families | A–D comparison, existing platform/core separation, socket/CRT counterexamples | First ordinary close/dup consumer. Risk: universal base-class creep. **High** |
| IO-D04 | Store granted access/attributes with entry or explicit family authority; type/profile-specific reauthorization for duplication | DuplicateHandle rights contract; IO-R04/05; native fd mode cannot encode Windows rights | Synchronous file/network admission. Risk: capability amplification. **High** |
| IO-D05 | Separate live handle references, semantic cleanup and final object/native destruction | Driver cleanup/close contract; mappings/operations/duplicate handles; IO-R03/07/10 | Before independent handle close. Risk: cleanup postponed until refcount zero. **High** |
| IO-D06 | Scoped borrows only under proved owner stability; acquire retained reference atomically with lookup when it may escape | Current RUNNING pin; fd reuse; IO-R15 model | Retained operations/concurrent close. Risk: re-resolving a recycled integer. **High boundary; exact representation deferred** |
| IO-D07 | Reuse native Descriptor owner and introduce concrete native owners only for new mechanisms | Current move/capture/destruction; Darwin dup shares offset/flags; IO-R08/09 | New acquire methods must define failure and transfer. Risk: shared host-state mutation. **High** |
| IO-D08 | Stage acquisition/publication and release unpublished ownership on failure while preserving API-defined irreversible effects | Current RAII rollback; DUPLICATE_CLOSE_SOURCE exception; IO-R14 | First general creation/duplication. Risk: false all-or-nothing guarantee. **High** |
| IO-D09 | Separate table synchronization from resource-state synchronization; no internal registry locks across blocking calls/callbacks | Current unlocked output; CONC/EXEC boundaries; IO-R15 | Before concurrency/asynchronous execution. Risk: deadlock, authority race. **High boundary; implementation unqualified** |
| IO-D10 | CRT owns its coherent FILE/fd domain; platform owns platform handles/native mediation | RTP state-domain rule and _get/_open_osfhandle, _dup/_close/_fdopen/fclose contracts; IO-R11 | First CRT descriptor integration. Risk: duplicated close ownership/cross-occurrence confusion. **High** |
| IO-D11 | Mapping resource can retain backing, but AddressSpace remains sole allocation/backing/view/access authority | Landed MEM.2a.2 and mapping lifetime contract; IO-R07 | File-backed-memory consumer; no change to active MEM sequence. **High** |
| IO-D12 | Resource/process/thread retention grants neither execution admission nor guest-memory authority | Established MEM/EXEC/RTP boundaries; source retirement | IO.1b completion and CONC. Risk: completion into obsolete guest state. **High** |
| IO-D13 | Preserve current terminal retirement; later stop-admission/drain/reclaim phases require explicit guarantees | Current standard-handle retirement before public process completion; IO-R12 | IO.1b defines bounded drain and failure policy. Risk: close blocks or reclaims too early. **High boundary; asynchronous timing deferred** |
| IO-D14 | Migrate standard streams through existing behavior before admitting a second family; separate selection from handle ownership | Current three slots and Windows standard-slot contracts | First resource slice and regression parity. Risk: implicit ownership on SetStdHandle/GetStdHandle. **High** |
| IO-D15 | Keep handle reuse policy compatible with the admitted API profile; internal incarnations protect retained references | Windows reuse is not a stable allocation schedule; IO-R06/15 | General handle allocation. Risk: assuming stronger stale-value rejection is always invisible. **High boundary; allocator deferred** |
| IO-D16 | Reuse architecture ideas; vendor no object-manager implementation in this task | Wine/ReactOS/XNU/Linux/QEMU inventory; footprint/dependency/license obligations | Any later code reuse needs file-level review and a qualified boundary. **High for present scope** |

## 13. Minimum invariants for review

These are proposed safety/compatibility requirements. Where they refine the
task's candidate wording, the qualification is intentional.

| ID | Invariant | Qualification |
| --- | --- | --- |
| IO-I01 | Guest resource values do not expose native pointers or fd numbers as their meaning | Numeric coincidence is possible; independence is semantic, not necessarily disjoint numeric ranges |
| IO-I02 | An entry and its referenced resource are distinct | Process/family context is part of interpretation |
| IO-I03 | Close can remove one handle without destroying the object | Last-handle cleanup still runs at its type-defined boundary |
| IO-I04 | Every native release obligation has one authoritative owner or explicit shared ownership contract | Borrowed host resources are never accidentally adopted |
| IO-I05 | A resolved in-flight reference cannot silently reassociate with a replacement integer's object | Does not promise permanent stale-guest-value rejection |
| IO-I06 | Ownership/retention does not itself grant operation authority | Duplication/pseudo-handle authority follows the exact API/type |
| IO-I07 | Resource retention grants no guest-memory access or guest-execution admission | Backing and process/thread storage retention are also insufficient |
| IO-I08 | Failed acquisition/publication leaves no leaked newly owned unpublished resource | Preserve committed external effects and API-required destructive transfer such as DUPLICATE_CLOSE_SOURCE |
| IO-I09 | Mandatory native safety cleanup requires no guest execution | Guest/CRT cleanup is a separately admitted effectful phase |
| IO-I10 | Shared state has one authoritative owner/domain | Multiple indexing structures must derive from it, not close independently |
| IO-I11 | Forge preserves the host's ownership and admitted shared-state contract | dup protects descriptor close ownership, not offsets/status independence |
| IO-I12 | Guest ABI width does not prescribe internal identity width | ABI-specific decoding, sentinels and extension are still mandatory |
| IO-I13 | Resource-specific cleanup, waits, shutdown and error behavior remain explicit | A universal destructor/close function is insufficient |
| IO-I14 | Before concurrent lookup can return, its reference and authority are bound to the validated entry incarnation | A generation recheck after native access cannot undo a wrong-object write |

## 14. Risk register and unresolved obligations

| ID / priority | Risk | Evidence / mitigation | Owner and closure condition |
| --- | --- | --- | --- |
| IO-K01 / high | Bit-63 encoding leaks into general Windows conversions | Current code versus low-32 interoperability; IO-D02 | First general handle slice: exact x64 profile and narrowing/extension fixtures before new API admission |
| IO-K02 / high | Last-handle cleanup delayed by generic shared_ptr ownership | Documented cleanup versus final close | IO.1b and first close implementation: separate live-handle/operation lifetimes |
| IO-K03 / high | Raw fd/handle integer is reused during retained use | IO-R06/15 and source borrow assumptions | CONC/IO.1b: acquire retained identity under lookup synchronization; deterministic reuse test |
| IO-K04 / high | A duplicate changes host-owned offset/status or is double-closed | Native duplication and CRT transfer contracts | Host import/file consumer: explicit sharing/transfer profile; IO-R08/09/11 |
| IO-K05 / high | Completion accesses a retired guest mapping or terminal process | Established MEM/EXEC/RTP authority separation | IO.1b: completion admission, buffer policy, process close/fault tests |
| IO-K06 / high | Rollback erases committed I/O or violates destructive-close semantics | DUPLICATE_CLOSE_SOURCE; current effect-preservation contract | Each API implementation: failure-point/effect ledger, not generic transaction rollback |
| IO-K07 / medium | Independent file opens are collapsed by path/native equality | IO-R01/02 and backing/file identity distinction | FS.1: filesystem/open/share identity and delete/rename qualification |
| IO-K08 / medium | CRT occurrences share descriptor integers or competing close owners | RTP and CRT contracts | RTP file-descriptor consumer: exact runtime occurrence and coherent state-domain tests |
| IO-K09 / high | Broad lock spans native wait/callback and deadlocks retirement | Current unlocked output and CONC boundaries | IO.1b/CONC: ordering/progress proof and bounded deterministic tests |
| IO-K10 / medium | Resource exhaustion leaks one endpoint or unpublished entry | Existing partial capture cleanup and IO-R14 | First creation implementation: allocation/publication fault injection and native-count checks |
| IO-K11 / medium | Speculative object manager adds untested namespaces/security semantics | Alternatives inventory | Keep named consumer gates; no universal hierarchy, scheduler or compatibility server |
| IO-K12 / medium | Reference/model success is misreported as Forge API support | Separate receipts and current-source audit | Every publication: preserve provenance, platform labels and unverified ledger |

### Verification and unresolved-question ledger

| ID | Obligation / uncertainty | Earliest gate and owner |
| --- | --- | --- |
| IO-V01 | Native Windows and Darwin observations must identify exact OS/toolchain/profile and source; inspect experiment record for each IO-R row's actual status | Before claiming that native behavior was experimentally qualified; IO.1a evidence |
| IO-V02 | General x64 handle encoding, pseudo-handles, truncation/sign extension, reuse/exhaustion and process scope | Before general handle/interop API admission; handle implementation + ARCH |
| IO-V03 | Windows close/duplicate failure effects, including protect-from-close and DUPLICATE_CLOSE_SOURCE, beyond the bounded cases | Before those flags/paths are implemented; exact API consumer |
| IO-V04 | Native close-error ownership, cancellation failures and bounded drain/terminal-publication policy | Before asynchronous operations or fallible close reporting; IO.1b |
| IO-V05 | File share/delete/reopen behavior, filesystem identity and Windows access mapping | Before synchronous filesystem support; FS.1 |
| IO-V06 | Winsock provider duplication, shutdown, overlapped cancellation/completion and permitted concurrency | Before those networking operations; NET.1 + IO.1b |
| IO-V07 | UCRT/legacy runtime profiles, fd/FILE transfer failure semantics, two-runtime isolation | Before general CRT descriptor integration; RTP consumer |
| IO-V08 | Mapping/section/backing alias relationships and mapped-file deletion/cache effects | File-backed memory consumer; FS.1 + MEM |
| IO-V09 | Same-process concurrent lookup/close, guest waits, mutex abandonment and cross-process object ownership | Before concurrent guest execution / each named shared-object consumer; CONC |
| IO-V10 | Reference representation and allocation/lookup overhead under representative loads | Before performance-driven compact/refcount/RCU changes; implementation measurements |
| IO-V11 | Host-import policies for borrowed/duplicated/transferred resources and shared flags/offsets | Before a new import mode or filesystem/network policy; embedding consumer |
| IO-V12 | Inheritance/named-object namespace security and cross-process authorization/lock order | First named interprocess consumer; not a prerequisite for synchronous local files |

Documented behavior can justify a proposed boundary when native observations are
unavailable, but cannot close an experiment as passed. Nondeterministic reuse
observations and undefined close-during-wait results never become compatibility
requirements. The experiment ledger is authoritative for what actually ran.

## 15. Incremental implementation and migration

These are proposed slices, not additions to the active MEM/EXEC/RTP milestones.
Do IO.1b next to establish pending-operation/retirement boundaries; FS.1 can use
this model for synchronous file design in parallel. Neither asynchronous I/O nor
a scheduler is a prerequisite for basic synchronous files.

| Slice | Concrete consumer / prerequisites | Scope and preserved behavior | Tests / acceptance / deferred work |
| --- | --- | --- | --- |
| **IO.2a: standard-resource ownership slice** | Existing captured standard streams; review IO-D01/03/05/07/14 | Introduce only the internal object/entry distinction that the migration demonstrates. Retain capture, signal policy, guest values, output effects, errors, process ABI and cleanup order. | Existing console/write/CRT/process tests and partial acquisition/late-registration rollback pass. One authoritative owner per native duplicate. No new guest API, general allocator or provider registry. |
| **IO.2b: ordinary lookup and closure contract** | A concrete ordinary handle consumer; IO-V02/03 profile decisions | Minimal typed lookup, rights/attribute validation and entry retirement; preserve all previously supported opaque operations. Separate non-owning standard selection from entries before admitting SetStdHandle/CloseHandle. | Wrong process/type/sentinel/rights, duplicate close, protected close, reuse, failed publication and terminal cleanup. Any guest encoding change is separately documented/reviewed. No 32-bit or interprocess implementation. |
| **FS implementation after FS.1** | One bounded synchronous regular-file profile; accepted IO.2b boundaries | Independent opens, duplicated references if admitted, position and share rules; reuse native owner. This second family tests whether common machinery earns its cost. | Windows differential open/read/write/seek/close/effect/rollback cases and host ownership checks. No async engine, global namespace or file-backed memory prerequisite. |
| **IO operation retention after IO.1b** | First blocking/retained operation that exceeds a short borrow; reviewed memory and execution boundary | Operation identity, admitted authority, resource/buffer ownership, cancel/drain/completion states | Deterministic closure/reuse/terminal tests; at-most-once completion and no obsolete guest delivery. General concurrency remains gated by CONC. |
| **Family expansion** | Event, pipe, socket, mapping or other named real consumer | Add only the family-specific state/semantics and its established common contracts | Each family supplies a compatibility matrix and negative/retirement fixtures. Interprocess sharing, named namespaces, IOCP and sandboxing remain separate gates. |

The first slice should be skipped or combined with the next small consumer if it
would merely rename three members without establishing a useful boundary.
Conversely, it must not build a general manager just to justify itself.
Standard-stream parity is the acceptance criterion, not a target count of types.

## 16. Actionable research handoffs

| Owner / requirement | Required before |
| --- | --- |
| **First resource implementation:** accept identity/ownership/last-handle distinctions; preserve process scope, host capture and rollback; keep type/family validation explicit | First resource implementation |
| **IO.1b:** operation identity, retained resource plus authority, buffer staging/retention, admission, cancel request versus actual completion, at-most-once delivery, waitable states, bounded retirement and terminal policy | Asynchronous I/O; blocking operations need their specific subset earlier |
| **FS.1:** distinguish filesystem object/open instance/handle/backing; define path mediation, Windows sharing/delete behavior, file position, requested/granted access and native ownership | Synchronous filesystem support |
| **NET.1:** exact Winsock profile, socket/provider identity, close versus shutdown, duplicate transport state, native socket acquisition and host network policy | Synchronous networking; pending completion subset before asynchronous networking |
| **MEM:** preserve sole allocation/backing/view authority and existing retention-versus-access rule; review staging/retained-buffer contract only with an external I/O consumer | Asynchronous buffer use; file-backed memory is a separate named consumer |
| **EXEC:** preserve RUNNING/terminal boundary; define whether a completion can run, where guest state is valid and how faults/committed effects propagate | Asynchronous completion or new blocking/callback transition |
| **CONC:** atomic lookup/reference acquisition, shared object state, wait progress, thread ownership/abandonment, lock order and retirement quiescence | Concurrent guest execution; no global lock or scheduler added now |
| **RTP:** coherent FILE/fd/lock/errno state per occurrence, exact transfer/borrow contracts and platform-mediated close | First CRT descriptor consumer; not required for current bounded standard streams |
| **ARCH:** separate guest encoding from internal width; qualify exact x64 conversions now when admitted, identify guest profile before another architecture | General handle conversions; second guest ABI only at that named consumer |
| **Interprocess/named objects:** inheritance, source/target process authorization, object namespace and shared-owner retirement | First interprocess/named-object consumer |

IO.1b should use a small pending read/write and one waitable object to challenge
the contract. It should explicitly distinguish resource retention from native
operation completion and from guest-visible completion delivery. FS.1 should
start with a synchronous open/read/write/seek/close profile and its share/delete
rules. NET.1 should choose a named Winsock subset and validate close/shutdown
and host policy before attempting IOCP.

## 17. Scope and Memory and Resource Safety

This research adds no production handle manager, native-resource wrapper,
filesystem/network service, kernel namespace, public API, scheduler, concurrent
guest execution, file-backed memory, sandbox or 32-bit support. Fixtures are
isolated reference/model programs and are not linked into Forge.

The audit traces the process-owned standard capture, borrowed console/CRT
descriptors, native RAII rollback, core memory records and terminal cleanup.
The proposals address wrong-object reuse, duplicated close ownership,
last-handle cleanup versus destruction, host shared-state mutation and authority
confusion. Actual fixture instrumentation and exercised components are recorded
with the experiments; a sanitizer pass applies only to those compiled/executed
components. Existing Forge tests are identified as inspected unless the final
CI record independently reports their execution.

Applicable check results and exact hosted revisions belong in the qualification
record and PR completion report. They do not change the adoption status of
IO-D01–IO-D16 or resolve the named future-consumer obligations.
