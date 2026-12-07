# Guest resource identity, ownership and lifecycle

## Status and recommendation

**IO.1a, corrected by IO.1a.1 — research recommendations for maintainer review.** No decision in this
report is accepted merely because this document exists or is merged. The work
changes no production runtime, compiler, public ABI or admitted Windows API.

**Recommend a composed architecture:** a process-owned table for the ordinary
Windows handle families that a concrete consumer needs, typed resource state,
explicit access authority, and existing native RAII owners. Keep CRT descriptors,
FILE objects, Winsock-specific operations, guest-address-based critical sections,
memory backing and execution identities in their respective domains. Share a
lifetime mechanism where justified; guest platforms and resource families keep
their own semantic admission and cleanup rules. This Windows table is not a
mandatory resource model for another guest. Do not build a universal object
hierarchy or compatibility server. Windows x64 on macOS ARM64 remains the only
implementation target.

Forge can extend its standard-stream infrastructure in this direction. Its useful
foundation is the existing separation of process ownership, Windows semantics,
checked guest memory and native descriptor ownership. The three owning standard
slots are **not yet** a general handle table, and their bit-63 representation is
not a qualified general Windows handle encoding.

Three distinctions drive the recommendation:

1. A guest handle identifies a table entry in an API and process context. The
   entry refers to an object and carries its own granted rights and attributes.
   An independent open of the same file is normally a different open object.
2. Removing a handle, settling an admitted pending acquisition, performing
   last-handle cleanup and destroying retained storage are different events.
   Retention prevents premature reclamation; it neither admits publication nor
   promises that a closed or retiring object remains operational.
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

**IO.1a.1 starting revision:**
[`ef6d7d05827c402c8f3d281df5b24575ee06d2f6`](https://github.com/RecastIR/forge/commit/ef6d7d05827c402c8f3d281df5b24575ee06d2f6),
the head of [PR #61](https://github.com/RecastIR/forge/pull/61) when this correction
began. The original implementation audit remains bound to `9f19919e...`; the
correction does not silently move those conclusions to a newer implementation.
Historical capture revisions and receipt bytes remain unchanged. IO.1a.1 adds
semantic checks of the recorded fixture contracts and a separately scoped
lifecycle model, not new native API observations or new Forge behavior.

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
| [Experiments](guest-resource-qualification/README.md) | Historical IO-R01–IO-R15 and independent IO-L01–IO-L08, reproducers, retained observations and their limits |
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

IO.1a.1 additionally checks scenario-specific semantics against the exact
historical fixture bytes. Coordinated raw/normalized mutations with recomputed
digests must fail the semantic predicates; allowed characterization variation
must remain valid. The [semantic audit](guest-resource-qualification/README.md#scenario-specific-semantic-audit)
states which recorded fields can establish a property and which aggregate
assertions lack independently logged native values. The
[independent lifecycle model](guest-resource-qualification/README.md#independent-io1a1-lifecycle-model)
has its own inventory and capture scope. It does not strengthen the original
native concurrency evidence by inference.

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
| Guest-visible handle | Windows-owned API value interpreted in process and family context; another guest defines its own reference domain | Keep current ABI behavior until a separately reviewed encoding transition |
| Handle-table entry | One live Windows binding, granted rights and attributes; not the required shape of every guest's reference | Internal entry incarnation if lookups can outlive mutation; not necessarily guest-visible |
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

Within Windows compatibility, use one process-owned ordinary handle namespace for admitted resources that
participate in the same Windows operations. Each entry refers to a typed
resource and records granted rights and handle attributes. Lookup is supplied
with the caller process, API family, expected type and required operation.
The resource is never recovered by casting the guest value to a host pointer/fd.
The ownership assessment in [section 11](#111-provisional-ownership-across-guests)
keeps this namespace out of any mandatory shared resource core.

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

### 4.3 Authority is guest-specific and has separate layers

| Layer | Question and owner |
| --- | --- |
| Guest platform authority | May this guest reference authorize this operation? Windows uses granted access and attributes where specified; a Linux guest would use its descriptor/open state and operation-specific rules, not a translated Windows access mask. |
| Forge host access policy | May this guest obtain/use this host resource at all? Platform mediation applies the embedding policy. |
| Native OS permission | Will the host operation succeed under the host credential and native capability? The host OS decides. |
| Isolation | Can arbitrary translated/native code escape these boundaries? A separate trust and isolation design must answer. |

For the proposed Windows table, requested access is not automatically granted access. Store the admitted grant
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

Creation stages the object and entry privately, with explicit authority for its
initial publication. Unpublished construction is not an already retired object
that can be reopened merely by holding storage. The publication boundary must
make ownership transfer and semantic admission unambiguous under failure. A service with guest output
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

That retained result authorizes only the admitted operation. An operation which
may create a new handle needs a separate acquisition/publication admission under
the lifecycle rule below; an ordinary retained read or a storage reference does
not implicitly supply it.

### 5.3 Duplication creates a new entry

The original retain-then-publish sketch was insufficient. Consider a duplicate
that resolves a live source and retains its object; another participant removes
the last handle and performs semantic cleanup; the duplicate then publishes
from its retained pointer. The allocation is still valid, but the new entry has
silently resurrected ordinary access to a retired resource. A refcount or a
generation check on the old allocation does not repair that semantic error.

**Proposed invariant (IO-I15):** ordinary publication must have valid acquisition
authority for the selected resource incarnation and target context at its commit
boundary. Publication and semantic retirement must agree on one ordering. If
retirement wins, later ordinary publication is rejected. If an earlier admitted
acquisition may still publish, the resource-specific protocol must preserve the
necessary semantic state until that acquisition commits or aborts. A retained
storage reference alone can never reopen admission. An API that legitimately
reopens or reacquires a resource needs its own explicit contract; it is not a
back door through ordinary duplication.

#### Distinct ownership and admission obligations

| Obligation | What it establishes | What it does not establish |
| --- | --- | --- |
| Storage retention | The selected allocation and required native owner cannot be reclaimed while this user needs them | Live handles, ordinary usability, or permission to publish |
| Admitted operation authority | One operation may perform its specified actions with the resolved identity and grant, subject to its cancellation/retirement rules | General permission to start other operations or create handles |
| Live handle ownership | A published entry owns one guest reference and its platform-defined authority | Exclusive native ownership or the absence of other references |
| Pending acquisition/publication | An admitted but unsettled attempt may acquire a handle under the chosen protocol | A guest-visible handle, a general resource right, or indefinite exclusion of retirement |
| Semantic cleanup | Resource-specific actions at the defined retirement boundary, including any cancellation or release of semantic obligations | Immediate reclamation of storage still used by admitted operations |
| Final native destruction | The authoritative owner discharges its remaining native release obligation after all necessary users finish | A replacement for timely semantic cleanup or observable close/flush reporting |

One candidate composition uses a one-shot reservation. Under a synchronized
source/lifecycle admission, it binds source incarnation, requested target/grant,
and the right to attempt publication. It retains the storage it needs. Successful
publication installs live ownership before consuming the reservation; failure or
abandonment consumes it without installing an entry. A terminal target gate can
still reject publication. No path leaves an unowned reservation or invents an
entry to dispose of it.

~~~mermaid
flowchart TD
    A["Validate source identity and duplication authority"] --> B["Admit acquisition against resource retirement"]
    B --> C["Retain required storage and pending authority"]
    C --> D{"Target gate and publication permit commit?"}
    D -->|Yes| E["Install live target ownership and settle admission"]
    D -->|No| F["Abort admission and release unpublished ownership"]
    E --> G["Reevaluate cleanup eligibility"]
    F --> G
    G --> H["Release temporary storage retention"]
~~~

This is an ownership/admission diagram, not the native Windows call order.
Source removal can occur while a reservation is pending. In this candidate,
zero live handles does not trigger semantic cleanup while a valid reservation
still protects a possible publication. Once the last reservation aborts with
no live handles, cleanup becomes eligible exactly once. Once publication
succeeds, the target entry carries ordinary ownership and its later close can
make cleanup eligible. Temporary storage retention may survive either event,
but grants no further publication authority.

#### Mechanisms to evaluate at the first consumer

| Approach | How it composes publication and retirement | Cost or qualification needed |
| --- | --- | --- |
| Serialize duplication and consuming close | Validate, authorize and publish within a boundary that cannot interleave with the relevant cleanup transition | Simple for a bounded table; cross-process lock order and allocation/output effects can expand the scope. Do not hold registry locks across native blocking work or callbacks. |
| Pending publication reservation | An admitted acquisition prevents incompatible semantic cleanup until it commits or aborts; target/process admission is still checked at commit | Explicit settlement, failure and abandonment obligations; multiple reservations and process termination need progress rules. It is not just another storage reference. |
| Conditional publication | Retain storage while staging, then atomically test lifecycle/target conditions and install the entry; retirement can win and cause failure | A check followed by an unprotected insert is insufficient. Error mapping and any API-required source closure remain separate. |
| Resource-specific admission | A family supplies its legitimate acquire/cleanup protocol and any allowed reopen transition | Needed where semantic state differs; cannot bypass the common prohibition on unauthorized publication or duplicate native ownership. |

No production mutex, reservation representation, refcount layout or universal
cleanup state machine is selected. The independent model qualifies one bounded
reservation example and the storage-only counterexample. It does not compare
these alternatives' performance or prove any native Windows race outcome.

#### Windows effects and qualification limits

| Case | Documented boundary | Consequence for the proposed Forge contract |
| --- | --- | --- |
| Ordinary successful DuplicateHandle | The target refers to the same object; the source and target process contexts and type-specific rights matter | Admit a target reference to the resolved object, not a fresh lookup of the possibly reused source number |
| DUPLICATE_CLOSE_SOURCE | Source closure occurs even when an error is returned | Track source consumption separately from success and pending-target ownership; do not restore the source merely because target publication failed |
| Failed target creation or output publication | An error is not a universal all-or-nothing promise; the cited API does not specify every allocation/probe/write failure order | Dispose only ownership that is genuinely unpublished and no longer required; qualify effect order/error mapping before implementing each path |
| NULL lpTargetHandle | The documented compatibility behavior can create a target entry without returning its value, retaining resources until target termination | Distinguish an installed but undisclosed handle from an unpublished allocation. This intentional API effect must not be mislabeled a rollback leak |
| Cross-process duplication | The value belongs to the target process; process-handle authority and communication of that value are separate requirements | Source admission, target admission, shared-object retirement and lock order need an explicit protocol; source-process exit alone is not object retirement |
| Concurrent source CloseHandle, reuse or termination | The consulted contracts do not define a complete interleaving/result matrix for these races | The no-resurrection rule is a proposed Forge safety guarantee. No claim is made that Windows must choose a particular winner or error |

[DuplicateHandle contract](https://learn.microsoft.com/en-us/windows/win32/api/handleapi/nf-handleapi-duplicatehandle)
and [ZwDuplicateObject context](https://learn.microsoft.com/en-us/windows-hardware/drivers/ddi/ntifs/nf-ntifs-zwduplicateobject)
are separate API descriptions; their optional-output behavior must not be
silently combined into one contract. The retained IO-R14 failed-duplication
observation does **not** use DUPLICATE_CLOSE_SOURCE, and no retained native test
qualifies that flag or concurrent source closure. Those remain IO-V03/IO-V09/IO-V12
consumer gates. The model's source removal is a scheduled model transition,
not a native CloseHandle concurrency experiment.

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
    B --> C{"Family cleanup condition satisfied?"}
    C -->|Pending acquisition can still publish| D["Settle or exclude publication under lifecycle protocol"]
    D --> C
    C -->|Yes| E["Claim cleanup once and close ordinary admission"]
    C -->|Other live handles| F["Preserve their admitted access"]
    E --> G["Run resource-specific cleanup outside registry lock"]
    G --> H["Release this entry's storage reference"]
    F --> H
    H --> I{"Any required users or storage owners remain?"}
    I -->|Yes| J["Retain required state without new authority"]
    I -->|No| K["Finalize native owner and reclaim object"]
~~~

The type defines close semantics, protection attributes, cleanup and errors.
The pending-acquisition branch describes logical ordering, not a loop that waits
under the table lock. A reservation may defer cleanup, or a different protocol
may invalidate the pending publication before cleanup proceeds. Either way,
cleanup eligibility and the ordinary-publication gate must change coherently.
For the bounded reservation model, eligibility is zero live handles **and** zero
pending acquisitions after initial creation. The claim is monotonic for that
ordinary lifecycle; cleanup cannot be claimed a second time by another close or
abort. That model predicate is not a universal Windows or cross-guest rule.

Do not treat storage reference count as the only retirement signal. Cleanup
may finish while storage remains retained, and observable cleanup errors belong
to the family's explicit finishing contract; a destructor does not retry or
silently reopen the lifecycle.
Windows driver contracts explicitly distinguish last-handle cleanup from
last-reference close for file objects; pending users can require state to remain
after cleanup. This motivates the distinction without imposing file-object
cleanup semantics on events, sockets or another guest platform.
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
| Lookup versus close/reuse | Bind entry incarnation, retained storage and admitted operation authority in one synchronized lookup; detach prevents later lookup admission |
| Duplicate versus source removal | Bind acquisition authority while the selected source is valid; removal cannot silently turn that authority into either a new lookup or an unlimited right to publish |
| Publication versus semantic cleanup | The final publication decision and cleanup claim share an ordering: settle protected acquisitions first or invalidate their publication before retirement; a storage pin is insufficient |
| Publication versus process termination | Recheck or preserve explicitly admitted target publication under the process cutoff; abort outstanding reservations when required, without reviving the process or leaking ownership |
| Native operation versus native destruction | Operation retains exactly the native/resource owner it uses until completion/quiescence |
| Mutating shared resource state | Resource-specific lock/protocol; e.g. offset, queue, signal or shutdown state |
| Blocking operations | No table/core registry lock spans a blocking native call; retain required ownership separately |
| Guest callback | Drop internal locks and obsolete memory borrows; enter through execution admission and revalidate afterward |
| Cross-process shared object | Resource lifecycle is not owned by either table alone; source and target admission, both table locks, resource state and termination need a declared lock order or staged protocol |
| Final reclamation | No remaining native user/operation may access released storage; release/deallocation occurs outside table locks where necessary |

The current instance mutex is not proof of safe concurrent services. It protects
specific metadata; standard output intentionally borrows resources while native
I/O executes outside that lock. Do not introduce a host-global resource lock.

Before concurrent guest execution, CONC must qualify lock ordering, per-thread
state, resource wait/progress semantics and interactions with memory authority.
An internal refcount can make reclamation safe without making guest shared
memory or resource operations semantically correct. IO-R15 is a bounded model
of one retention/identity hazard, not that broader qualification. The separate
IO.1a.1 lifecycle model schedules a small set of duplication/closure histories;
it does not qualify arbitrary schedules, several guest threads, lock fairness,
cross-process transfer or a production progress bound. Before admitting such a
consumer, show that reservations cannot wait for cleanup that they themselves
exclude, and that termination can settle them without holding locks needed by
their completion path.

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
| Pending acquisition reservation, if selected | One bounded attempt can reach its publication decision under the resource-specific lifecycle protocol | An ordinary operation grant, irrevocable target admission, or a handle after abort/retirement |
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
    C --> D["Settle pending publications and detach process entries"]
    D --> E["Request type cleanup and drain admitted native users"]
    E --> F["Establish mandatory native safety boundary"]
    F --> G["Publish public process completion"]
    G --> H["Reclaim unreferenced storage; shared owners may remain"]
~~~

No guest callback is required to make an fd, buffer or native object safe to
release. If a native operation cannot stop synchronously, its owner and buffers
must remain held and isolated from invalid guest delivery until it actually
finishes. A failure to drain cannot be hidden as successful destruction.
The bounds, diagnostics and terminal-publication policy are an IO.1b obligation.
An admitted duplication cannot be left pending forever to avoid last-handle
cleanup. Process retirement either preserves its explicitly admitted commit or
rejects it and discharges its reservation, following the consumer's effect
contract. A source-close effect already required by an API is not reversed by
this target-side rejection.

Closing ordinary admission does not itself revoke a separately admitted
guest-cleanup phase. Such guest cleanup must finish before its internal terminal
execution result is sealed; host-only finishing can follow that sealing.

| Exit/failure | Mandatory obligation | Guest/runtime cleanup |
| --- | --- | --- |
| Registration or partial acquisition failure | Settle pending acquisition exactly once and release newly owned unpublished resources; restore only reversible internal publication | Never call arbitrary guest code to make rollback safe |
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
| Lifetime correctness | Repeated acquisition/retirement protocols | Central Windows lookup/reference boundary, still requiring semantic admission | Rich handle/object distinctions, large implementation surface | Shared ownership mechanisms where useful; explicit guest/type acquisition and cleanup |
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

The comparison above is about Windows compatibility. It does not select a
universal reference table, Windows access-mask representation, object manager
or last-handle cleanup hook for every possible guest.

### 11.1 Provisional ownership across guests

This is an allocation of architectural responsibility, **not** a prescribed
module/interface hierarchy. A row marked candidate is not evidence of a working
second guest or a reason to extract a shared library now. Existing core, MEM,
EXEC, CONC and RTP owners remain authoritative. [Runtime boundaries](../runtime-architecture.md#runtime-component-boundaries)
· [ARCH boundaries](guest-architecture-extensibility.md#3-existing-architectural-boundaries)

| Responsibility | Provisional owner and boundary | Demonstrated mechanism versus reuse candidate |
| --- | --- | --- |
| Stable internal identity and ownership diagnostics | Shared Forge mechanisms, with each domain's owner deciding identity scope | Current occurrence/tokens and MEM identities demonstrate independent domains; no common resource-ID registry is required |
| Storage ownership, scoped borrowing and rollback | Concrete owners and shared implementation utilities where needed; no shared semantic close policy | Existing native Descriptor RAII and staged registration are demonstrated; a reusable acquisition reservation is a model candidate |
| Ordinary HANDLE namespace, pseudo-handles, granted masks and handle attributes | Windows guest platform | Proposed Windows table; not mandatory shared infrastructure |
| Guest FD namespace, lowest-free allocation, atomic descriptor replacement and close-on-exec | Hypothetical Linux guest platform | New Linux-specific semantics; a compact table algorithm might be reusable only if it preserves these rules |
| Guest values, structure layouts, widths, calling conventions and result/error transport | Guest ABI adapters, fed by guest-platform semantic decisions | Current Windows x64 service catalogue is authoritative; generated x86 or Linux adapters are future candidates |
| Operation authorization and duplication rights | Guest platform/resource family, with Forge embedding policy checked separately | Windows grants are one concrete model; no universal ACCESS_MASK or host-fd-mode authority |
| Shared open state, positions, endpoint state and semantic cleanup | Typed guest resource/family owner | Sharing an owner is a candidate mechanism; Windows file cleanup and Linux open-description lifetime are different contracts |
| Acquisition/publication versus retirement | Resource owner plus source/target guest context admission; composition supplies ordering | IO-I15 is a proposed safety requirement; the independent reservation model demonstrates one composition, not a common production state machine |
| Native fd, socket, mapping or Mach right acquisition/destruction | Host platform concrete owner | Current Darwin Descriptor ownership is demonstrated; host capabilities need not become Windows-specific wrappers |
| Host credential, path/network mediation and resource limits | Native host and Forge embedding policy, translated by guest platform at the service edge | Current standard-resource import is bounded; new filesystem/network policy is consumer work |
| Guest address-space publication, backing/view identity and checked access | Existing MEM owner | Established; resource owners can retain approved backing but cannot create another memory authority |
| Execution, thread identity, callbacks and terminal admission | Existing EXEC/core owner, with guest-visible process/thread semantics in the guest platform | Established managed execution boundary; retaining a resource/process grants no continuation admission |
| Concurrent mutation, wait progress, memory ordering and quiescence | Existing CONC qualification, with resource-local protocols | Proposed enablement gates remain; resource refcounts do not implement general guest concurrency |
| Pending I/O, buffers, cancellation and terminal operation ownership | First IO.1b consumer coordinated with MEM/EXEC/CONC | Future mechanisms; completion notification policy and structures stay guest/platform-specific |
| FILE buffers, runtime-local descriptors where the runtime defines them, errno, allocator and runtime locks | Runtime-provider occurrence under RTP; transfer to platform owners is explicit | Current legacy CRT state domain and native transfer references; a Linux libc FILE can use the guest platform's FD without inventing a separate per-occurrence FD namespace |
| Inheritance, process cloning/replacement and named-object security | Guest platform plus EXEC/process composition | Windows inheritance is not Linux fork/exec; both are new named consumers rather than shared-table prerequisites |

The central reusable claim is separation of identity, storage lifetime and
admission. It does not imply that every resource needs a handle count, a
last-handle callback, a dynamically typed object, or a universal registry.

### 11.2 Bounded Linux x86-64 on macOS ARM64 stress test

This hypothetical guest changes the platform contract while retaining the host.
The classifications below are architectural inferences from documented
contracts. The retained Linux POSIX fixtures test host APIs only; they do not
implement or qualify a Linux guest on Darwin. No additional native reference
campaign is required for this thought experiment.

| Area | Windows contrast | Hypothetical Linux consequence | Assessment of the recommendation |
| --- | --- | --- | --- |
| Guest reference | Ordinary HANDLE plus specialized SOCKET, CRT and other families | A file descriptor is a small nonnegative process-table index; sockets also participate in ordinary FD operations | **Local specialization:** keep reference allocation/interpretation in Linux. A mandatory Windows handle codec or family hierarchy would be unnecessary |
| Duplication | DuplicateHandle names source/target process and requested authority; CLOSE_SOURCE has its own destructive effect | dup selects the lowest free FD. dup2 atomically replaces a specified destination; invalid oldfd preserves it. dup2 with equal valid FDs succeeds unchanged, while dup3 rejects equal FDs and can set CLOEXEC | **New platform mechanism:** destination replacement and its failure rules cannot be implemented as an arbitrary new-handle allocation plus an independent close |
| Shared open state | Duplicates share a Windows file-open object's position; independent opens preserve separate open/share obligations | Duplicates share an open-file description and its offset/status flags; descriptor flags remain local | **Naturally accommodated identity split**, with **local semantic state**. File-open object and open-file description are useful contrasts, not interchangeable specifications |
| Access authority | Per-handle grants, attributes and type-dependent duplication authorization | Open access mode/status, per-descriptor flags, credentials and operation-specific checks; dup does not supply a general desired-access mask | **Local specialization:** retain admitted operation authority without encoding every guest's rights as Windows masks |
| Closure and in-flight use | Type-defined close/cleanup; consuming-close status must be distinguished from fallible attempts such as socket linger | Linux can release an FD before reporting a later close error; retry can close its replacement. A blocked syscall may finish through a retained open-file description after descriptor close | **Naturally accommodated lifetime split**, with **new platform error/effect policy**. Do not impose a Windows file cleanup event or infer Darwin close behavior from Linux |
| Asynchronous I/O | OVERLAPPED storage, event/APC routes and IOCP have Windows-specific ownership and delivery rules | POSIX AIO has aiocb/buffer lifetime; poll/epoll report readiness; io_uring uses submission/completion rings with operation-specific terminal rules | **New platform mechanisms:** common retention and terminal reclamation may help, but a universal OVERLAPPED/IOCP completion object would impose Windows concepts |
| Inheritance | Handle attributes and process-creation rules select inherited references | fork copies descriptors referring to the same open-file descriptions; successful exec closes CLOEXEC descriptors. Creation-time CLOEXEC matters for races | **New platform/process mechanisms:** preserve per-reference flags and shared ownership, but do not treat fork/exec as a Windows inheritance adapter |

Sources: [Linux dup/dup2/dup3](https://man7.org/linux/man-pages/man2/dup.2.html),
[open and access modes](https://man7.org/linux/man-pages/man2/open.2.html),
[Linux close](https://man7.org/linux/man-pages/man2/close.2.html),
[POSIX AIO](https://man7.org/linux/man-pages/man7/aio.7.html),
[epoll](https://man7.org/linux/man-pages/man7/epoll.7.html),
[io_uring](https://man7.org/linux/man-pages/man7/io_uring.7.html),
[fork](https://man7.org/linux/man-pages/man2/fork.2.html), and
[execve](https://man7.org/linux/man-pages/man2/execve.2.html). The upstream inventory
records the Windows contrasts and exact applicability boundaries.

Two cases sharpen the async boundary without designing a Linux subsystem.
An epoll registration depends on both descriptor number and open-file-description
identity; closing one duplicate need not end notifications while another keeps
that description alive. An operation's lifetime therefore cannot be keyed only
by a reusable integer. io_uring can suppress a success CQE or produce multiple
CQEs for a multishot request. A shared **exactly-once terminal retirement**
obligation is a candidate; **one notification per operation** is not a universal
contract. IO.1b's Windows completion rules remain Windows-owned.

macOS offers host mechanisms, not a Linux kernel ABI. Any future adaptation of
Linux readiness, process semantics or rings would require its own fidelity and
memory-ordering work. Selecting a host fd or queue is not proof of equivalent
guest semantics. None of this adds prerequisites to Windows synchronous files.

### 11.3 Windows x86-32 as a guest-ABI variation

This narrower stress test keeps the Windows platform but changes representation.
The proposed resource ownership and semantic-admission distinctions need not
change; the existing bit-63 guest encoding and x64 service adapters would.

| Boundary | Required local change | What can remain independent |
| --- | --- | --- |
| HANDLE and pointer-sized values | An admitted 32-bit representation, exact pseudo/sentinel handling and documented interoperation conversions; never blindly truncate today's bit-63 token | Wide internal object/entry identities and native pointers |
| Pointer-bearing structures and buffers | x86 layouts for guest HANDLE outputs, OVERLAPPED, FILE and other admitted structures; checked guest memory extents and conversions | MEM's one allocation/backing/view authority and the native resource owner |
| Calls, results and callbacks | x86 calling convention, argument/result extension, stack cleanup and callback admission adapters; preferably generated from an authoritative ABI description when justified | Platform duplication/close semantics and EXEC's lifecycle ownership |
| Providers and native host | Match the guest ABI and occurrence contract; an x64 PE provider is not an x86 provider merely because exports match | Darwin ARM64 native ownership and provider selection principles |

[Windows interprocess-width contract](https://learn.microsoft.com/en-us/windows/win32/winprog64/interprocess-communication)
and [ARCH service/ABI assessment](guest-architecture-extensibility.md#7-runtime-provider-and-host-backend-findings)
justify these boundaries. This is accommodation by local ABI specialization,
with new execution/translation qualification only when that guest is requested.
It is not evidence of x86 support, a selected general handle encoding, or a
requirement to implement another guest now.

### 11.4 Specialization and potential costs

Use static composition when a concrete build/artifact already knows the guest
platform and resource family. Typed resource state, direct native RAII owners,
ordinary functions and compile-time specialization can preserve that knowledge.
Generated guest ABI adapters can translate widths/layouts while one semantic
implementation owns the resource. A single-owner standard stream need not pay
for sharing, a reservation or virtual dispatch before its consumer needs them.

These are implementation opportunities, not measured zero-overhead claims.
Shared references can add atomic traffic and storage; reservations add state
and settlement branches; separate tables add entries/lookup; static variants
can increase code size and qualification combinations. Generated adapters can
drift from the semantic contract unless they use the authoritative catalogue.
Measure the first real consumer before choosing compact counters, intrusive
ownership, indirection or cache optimizations. No dynamic dispatch, generic
resource hierarchy, plugin interface or universal resource registry is required.

### 11.5 Lifetime mechanisms considered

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
| IO-D01 | Keep process, guest-reference entry, object, native, filesystem, backing, runtime and operation identities distinct; internal identity never depends on Windows encoding | Duplicated versus independently opened file; existing token/BackingId domains; IO-R01/02/06 and Linux stress test | Before first implementation. Risk: over-modeling; use existing owners and introduce IDs only for a consumer. **High** |
| IO-D02 | Decode guest ABI values separately from wide internal identities; retain current opaque subset until reviewed transition | Current bit-63 code, ARCH.1 and documented Windows low-32 interoperability; reject embedding indispensable identity only in high bits | General handle/conversion consumer must qualify encoding, sentinels/reuse. **High boundary; encoding deferred** |
| IO-D03 | Use a minimal process-owned ordinary handle table in Windows compatibility; compose specialized families without making it mandatory shared infrastructure | A–D comparison, platform/core separation, socket/CRT and Linux FD counterexamples | First ordinary Windows close/dup consumer. Risk: universal table/base-class creep. **High** |
| IO-D04 | Keep operation authority guest/platform/type-owned; Windows entries store granted access/attributes and use type-specific duplication authorization | DuplicateHandle; IO-R04/05; Linux descriptor/open authority differs and native fd mode cannot encode Windows rights | Synchronous file/network admission. Risk: amplification or forcing every guest into access masks. **High** |
| IO-D05 | Distinguish storage, live guest references, pending acquisition, semantic cleanup and final destruction; family policy defines the cleanup condition and settles publication coherently | File-object cleanup/close contract; IO-R03/07/10; independent lifecycle model and its negative control | Before independent close/duplication. Risk: delayed cleanup or unauthorized semantic resurrection. No universal cleanup callback. **High boundary; mechanism proposed** |
| IO-D06 | Scoped borrows require proved stability; escaping lookup binds retained identity plus admitted operation authority, with separate acquisition authority if it may publish | Current RUNNING pin; IO-R15; lifecycle model | Retained operations/concurrent close. Risk: recycled lookup or mistaking storage retention for lifecycle admission. **High boundary; representation deferred** |
| IO-D07 | Reuse concrete native owners independently of guest platform; add owners only for demonstrated host mechanisms | Current Descriptor move/capture/destruction; Darwin dup shares offset/flags; IO-R08/09 | New acquire methods define failure and transfer. Risk: shared host-state mutation or unnecessary Windows coupling. **High** |
| IO-D08 | Stage acquisition/publication with valid lifecycle and target admission; settle pending ownership exactly once on success/failure without reviving retired state or reversing API-required effects | Current RAII rollback; DUPLICATE_CLOSE_SOURCE and undisclosed-target distinctions; IO-R14 and lifecycle model | First creation/duplication: publication failure/effect ledger, including target retirement. Risk: false transaction guarantee or leaked reservation. **High** |
| IO-D09 | Order source lookup/removal, target admission/publication and cleanup eligibility; distinguish those gates from resource-state locks and storage reclamation | CONC/EXEC contracts; IO-R15 and lifecycle model; serialization/reservation/conditional alternatives | First racing consumer, including close/duplication: no registry lock across blocking work/callbacks, explicit cross-process order. **High boundary; no production synchronization selected** |
| IO-D10 | Provider occurrence owns its coherent runtime state; guest platform owns its reference semantics and native mediation | RTP; Windows CRT fd/HANDLE transfers in IO-R11; Linux libc FILE need not imply a separate descriptor namespace | First CRT descriptor integration. Risk: competing close ownership or forcing Windows CRT structure onto other runtimes. **High** |
| IO-D11 | Mapping resource can retain backing, but AddressSpace remains sole allocation/backing/view/access authority | Landed MEM.2a.2 and mapping lifetime contract; IO-R07 | File-backed-memory consumer; no change to active MEM sequence. **High** |
| IO-D12 | Resource/process/thread retention grants neither execution admission nor guest-memory authority | Established MEM/EXEC/RTP boundaries; source retirement | IO.1b completion and CONC. Risk: completion into obsolete guest state. **High** |
| IO-D13 | Preserve current terminal retirement; later stop-admission/settle-publication/drain/reclaim phases need explicit guarantees | Current native retirement before public process completion; IO-R12 and target-cutoff model | IO.1b defines bounded drain/failure policy; first dup consumer settles pending acquisitions. Risk: indefinite retention or premature cleanup. **High boundary; asynchronous timing deferred** |
| IO-D14 | Migrate Windows standard streams only when justified by the consumer; preserve behavior and separate standard selection from handle ownership | Current three slots and Windows standard-slot contracts | IO.2a regression parity. Risk: implicit ownership on SetStdHandle/GetStdHandle or a mandatory multi-guest standard-handle model. **High** |
| IO-D15 | Keep reuse/allocation rules owned by the admitted guest/API profile; internal incarnations protect retained references without prescribing guest values | IO-R06/15; Windows reuse characterization versus Linux lowest-free/dup2 semantics | General reference allocation. Risk: stronger stale-value rejection changes compatibility. **High boundary; allocator deferred** |
| IO-D16 | Reuse qualified architecture ideas and static specialization opportunities; no imported object manager, dynamic hierarchy or universal registry is required | Upstream inventory and bounded guest stress tests; code-size/refcount/lookup costs remain unmeasured | Later reuse requires consumer, file-level rights review and qualification. **High for present scope** |

## 13. Minimum invariants for review

These are proposed safety/compatibility requirements. Where they refine the
task's candidate wording, the qualification is intentional.

| ID | Invariant | Qualification |
| --- | --- | --- |
| IO-I01 | Guest resource values do not expose native pointers or fd numbers as their meaning | Numeric coincidence is possible; independence is semantic, not necessarily disjoint numeric ranges |
| IO-I02 | An entry and its referenced resource are distinct | Process/family context is part of interpretation |
| IO-I03 | Consuming close removes one guest reference independently of storage destruction; any one-shot semantic retirement cleanup is claimed once at the family's boundary | That boundary accounts for admitted pending acquisition as required by IO-I15, not just a storage refcount; no universal cleanup hook is required |
| IO-I04 | Every native release obligation has one authoritative owner or explicit shared ownership contract | Borrowed host resources are never accidentally adopted |
| IO-I05 | A resolved operation or admitted acquisition stays bound to the original resource/entry incarnation, never a replacement integer's object | It may fail when conditions change; identity retention does not promise continued usability or permanent stale-value rejection |
| IO-I06 | Storage retention, admitted operation authority and authority to acquire/publish a new guest reference are distinct | Guest platform/API/type supplies the applicable grant; retaining an operation never silently grants duplication |
| IO-I07 | Resource retention grants no guest-memory access or guest-execution admission | Backing and process/thread storage retention are also insufficient |
| IO-I08 | Every admitted pending acquisition commits or aborts exactly once; failure releases its newly owned unpublished resources and temporary retention when their obligations finish | Preserve installed-but-undisclosed entries when the API requires them, committed effects and destructive transfer such as DUPLICATE_CLOSE_SOURCE |
| IO-I09 | Mandatory native safety cleanup requires no guest execution | Guest/CRT cleanup is a separately admitted effectful phase |
| IO-I10 | Shared state has one authoritative owner/domain | Multiple indexing structures must derive from it, not close independently |
| IO-I11 | Forge preserves the host's ownership and admitted shared-state contract | dup protects descriptor close ownership, not offsets/status independence |
| IO-I12 | Guest ABI width does not prescribe internal identity width | ABI-specific decoding, sentinels and extension are still mandatory |
| IO-I13 | Resource-specific cleanup, waits, shutdown and error behavior remain explicit | A universal destructor/close function is insufficient |
| IO-I14 | Before lookup escapes mutation exclusion, retained identity and the needed operation/acquisition admission are bound to the validated entry incarnation | Publication additionally obeys IO-I15; a generation recheck after access cannot undo a wrong-object write |
| IO-I15 | Ordinary publication and semantic retirement have one coherent ordering; retained storage cannot authorize publication after retirement | A valid pending acquisition preserves the needed semantic state until commit/abort, or publication is conditionally rejected. Explicit reacquisition/reopen semantics require their own contract |

## 14. Risk register and unresolved obligations

| ID / priority | Risk | Evidence / mitigation | Owner and closure condition |
| --- | --- | --- | --- |
| IO-K01 / high | Bit-63 encoding leaks into general Windows conversions | Current code versus low-32 interoperability; IO-D02 | First general handle slice: exact x64 profile and narrowing/extension fixtures before new API admission |
| IO-K02 / high | Storage retention delays cleanup indefinitely, or permits publication after premature semantic cleanup | Documented cleanup/final-close distinction; storage-only lifecycle negative control | First close/dup implementation: IO-I15 plus exact-once pending acquisition settlement; IO.1b adds operation retirement |
| IO-K03 / high | Raw fd/handle integer is reused during retained use | IO-R06/15 and source borrow assumptions | CONC/IO.1b: acquire retained identity under lookup synchronization; deterministic reuse test |
| IO-K04 / high | A duplicate changes host-owned offset/status or is double-closed | Native duplication and CRT transfer contracts | Host import/file consumer: explicit sharing/transfer profile; IO-R08/09/11 |
| IO-K05 / high | Completion accesses a retired guest mapping or terminal process | Established MEM/EXEC/RTP authority separation | IO.1b: completion admission, buffer policy, process close/fault tests |
| IO-K06 / high | Rollback erases committed I/O or violates destructive-close semantics | DUPLICATE_CLOSE_SOURCE; current effect-preservation contract | Each API implementation: failure-point/effect ledger, not generic transaction rollback |
| IO-K07 / medium | Independent file opens are collapsed by path/native equality | IO-R01/02 and backing/file identity distinction | FS.1: filesystem/open/share identity and delete/rename qualification |
| IO-K08 / medium | Provider-local descriptor identities are confused across occurrences, or platform references have competing close owners | RTP and Windows CRT contracts; Linux libc instead uses the guest platform's FD namespace | RTP descriptor consumer: exact runtime occurrence, actual descriptor owner and coherent state-domain tests |
| IO-K09 / high | Broad lock spans native wait/callback, or pending acquisition prevents the retirement it waits for | Current unlocked output, CONC/EXEC logical gates and bounded model limitations | First racing consumer and IO.1b/CONC: source/target/resource lock order, reservation progress and deterministic tests |
| IO-K10 / medium | Resource exhaustion leaks one endpoint or unpublished entry | Existing partial capture cleanup and IO-R14 | First creation implementation: allocation/publication fault injection and native-count checks |
| IO-K11 / medium | Windows table, grants, cleanup or completion structures become mandatory for every guest | Alternatives and Linux/x86-32 stress tests | Keep guest-platform/ABI/provider/host boundaries and named consumers; no universal hierarchy, scheduler or compatibility server |
| IO-K12 / medium | Reference/model success is misreported as Forge API support | Separate receipts and current-source audit | Every publication: preserve provenance, platform labels and unverified ledger |
| IO-K13 / high | Mutually consistent raw/normalized/digested facts contradict the fixture while qualifying as success | IO.1a.1 semantic mutation controls and complete historical-inventory audit | Validator: bind semantic predicates to recorded fixture/profile, require exact types/relations, preserve valid characterization variation and state missing observability |

### Verification and unresolved-question ledger

| ID | Obligation / uncertainty | Earliest gate and owner |
| --- | --- | --- |
| IO-V01 | Native Windows and Darwin observations must identify exact OS/toolchain/profile and source; inspect experiment record for each IO-R row's actual status | Before claiming that native behavior was experimentally qualified; IO.1a evidence |
| IO-V02 | General x64 handle encoding, pseudo-handles, truncation/sign extension, reuse/exhaustion and process scope | Before general handle/interop API admission; handle implementation + ARCH |
| IO-V03 | Windows close/duplicate failure effects, including protect-from-close, DUPLICATE_CLOSE_SOURCE, failed target creation/output and installed-but-undisclosed targets | Before those flags/paths are implemented; exact API consumer, not inferred from the model |
| IO-V04 | Native close-error ownership, cancellation failures and bounded drain/terminal-publication policy | Before asynchronous operations or fallible close reporting; IO.1b |
| IO-V05 | File share/delete/reopen behavior, filesystem identity and Windows access mapping | Before synchronous filesystem support; FS.1 |
| IO-V06 | Winsock provider duplication, shutdown, overlapped cancellation/completion and permitted concurrency | Before those networking operations; NET.1 + IO.1b |
| IO-V07 | UCRT/legacy runtime profiles, fd/FILE transfer failure semantics, two-runtime isolation | Before general CRT descriptor integration; RTP consumer |
| IO-V08 | Mapping/section/backing alias relationships and mapped-file deletion/cache effects | File-backed memory consumer; FS.1 + MEM |
| IO-V09 | Same-process concurrent lookup/close, guest waits, mutex abandonment and cross-process object ownership | Before concurrent guest execution / each named shared-object consumer; CONC |
| IO-V10 | Reference representation and allocation/lookup overhead under representative loads | Before performance-driven compact/refcount/RCU changes; implementation measurements |
| IO-V11 | Host-import policies for borrowed/duplicated/transferred resources and shared flags/offsets | Before a new import mode or filesystem/network policy; embedding consumer |
| IO-V12 | Inheritance/named-object namespace security and cross-process authorization/lock order | First named interprocess consumer; not a prerequisite for synchronous local files |
| IO-V13 | Implemented acquisition/retirement composition: source removal during pending publication, target cutoff, failure/abandonment, exactly-once cleanup/destruction and no retained leak | Before first independent close/duplication consumer, including synchronous files if duplication is admitted. The bounded model qualifies an example, not this production obligation |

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
| **IO.2a: standard-resource ownership slice** | Existing captured standard streams, only if migration is justified; review IO-D01/03/05/07/14 | Introduce only the internal object/entry distinction that the migration demonstrates. Retain capture, signal policy, guest values, output effects, errors, process ABI and cleanup order. | Existing console/write/CRT/process tests and partial acquisition/late-registration rollback pass. One authoritative owner per native duplicate. No new guest API, general allocator or provider registry; no reservation machinery before a consumer needs it. |
| **IO.2b: ordinary Windows lookup and closure contract** | Concrete ordinary handle consumer; IO-V02/03 and applicable IO-V13 gates | Minimal Windows typed lookup, rights/attribute validation and entry retirement; preserve previous opaque operations. Separate non-owning standard selection from entries before admitting SetStdHandle/CloseHandle. | Wrong process/type/sentinel/rights, duplicate/protected close, reuse, failed publication and terminal cleanup. If acquisition can overlap closure, settle it coherently before cleanup; no new encoding, x86 or interprocess implementation without separate review. |
| **FS implementation after FS.1** | One bounded synchronous regular-file profile; accepted IO.2b boundaries | Independent opens, duplicated references if admitted, position and share rules; reuse native owner. This second family tests whether common machinery earns its cost. | Windows differential open/read/write/seek/close/effect/rollback cases, host ownership and IO-V13 when duplication overlaps closure. No async engine, global namespace or file-backed memory prerequisite. |
| **IO operation retention after IO.1b** | First blocking/retained operation that exceeds a short borrow; reviewed memory and execution boundary | Operation identity, admitted authority, resource/buffer ownership, cancel/drain/completion states | Deterministic closure/reuse/terminal tests; one terminal settlement and the selected Windows notification contract, with no obsolete guest delivery. General concurrency remains gated by CONC. |
| **Family expansion** | Event, pipe, socket, mapping or other named real consumer | Add only the family-specific state/semantics and its established common contracts | Each family supplies a compatibility matrix and negative/retirement fixtures. Interprocess sharing, named namespaces, IOCP and sandboxing remain separate gates. |

The first slice should be skipped or combined with the next small consumer if it
would merely rename three members without establishing a useful boundary.
Conversely, it must not build a general manager just to justify itself.
Standard-stream parity is the acceptance criterion, not a target count of types.

## 16. Actionable research handoffs

| Owner / requirement | Required before |
| --- | --- |
| **First resource implementation:** accept identity/ownership/acquisition/cleanup distinctions; preserve process scope, host capture and rollback; keep type/family validation explicit | IO.2a only if justified; IO.2b for ordinary Windows lookup/closure, without a multi-guest implementation prerequisite |
| **IO.1b:** operation identity, retained resource plus admitted authority, buffer ownership, cancellation versus actual completion, Windows completion routes, terminal operation retirement and bounded process drain | Pending/asynchronous I/O; blocking operations need their specific subset earlier. Remains independently actionable alongside FS.1 |
| **FS.1:** filesystem/open/handle/backing identity, Windows sharing/deletion, position, access and native ownership; when duplication is admitted, define its cleanup/publication effect boundary | Synchronous filesystem support; IO-V13 is a local consumer gate, not a dependency on a complete async implementation |
| **NET.1:** exact Winsock profile, socket/provider identity, close versus shutdown, duplicate transport state, native socket acquisition and host network policy | Synchronous networking; pending completion subset before asynchronous networking |
| **MEM:** preserve sole allocation/backing/view authority and existing retention-versus-access rule; review staging/retained-buffer contract only with an external I/O consumer | Asynchronous buffer use; file-backed memory is a separate named consumer |
| **EXEC:** preserve RUNNING/terminal boundary; define whether a completion can run, where guest state is valid and how faults/committed effects propagate | Asynchronous completion or new blocking/callback transition |
| **CONC:** synchronized identity/authority/acquisition admission, publication versus cleanup, shared state, wait progress, thread ownership, source/target lock order and retirement quiescence | Concurrent guest execution and each newly racing resource consumer; no global lock or scheduler added now |
| **RTP:** coherent FILE/lock/errno state and provider-local descriptors where that runtime defines them; exact transfer/borrow contracts and platform-mediated close | First CRT descriptor consumer; not required for current bounded standard streams |
| **ARCH:** separate guest encoding from internal width; qualify exact x64 conversions now when admitted, identify guest profile before another architecture | General handle conversions; second guest ABI only at that named consumer |
| **CPU.0:** independent CPU architecture investigation; exchange findings about guest ABI, memory-event authority, execution context and native ownership where relevant | No dependency on completion of IO.1b or FS.1, and no additional guest implementation implied |
| **Interprocess/named objects:** inheritance, source/target process authorization, object namespace and shared-owner retirement | First interprocess/named-object consumer |

IO.1b should use a small pending read/write and one waitable object to challenge
the contract. It should explicitly distinguish resource retention from native
operation completion and from guest-visible completion delivery. Its Windows
notification policy must not become a universal constraint on future guests.
FS.1 should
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
publication after semantic retirement, leaked pending acquisition, last-handle
cleanup versus destruction, host shared-state mutation and authority confusion.
The ordinary Windows table remains platform-owned; no MEM, EXEC, CONC or RTP
authority is replaced. Actual fixture instrumentation and exercised components are recorded
with the experiments; a sanitizer pass applies only to those compiled/executed
components. Existing Forge tests are identified as inspected unless the final
CI record independently reports their execution.

Applicable check results and exact hosted revisions belong in the qualification
record and PR completion report. They do not change the adoption status of
IO-D01–IO-D16 or resolve the named future-consumer obligations.
