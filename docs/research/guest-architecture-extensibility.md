# Guest architecture extensibility and 32-bit readiness

**Acceptance update, December 8, 2026:** the maintainer's ARCH.3 assignment,
section 3, explicitly directs recording acceptance of **D-A1–D-A8**. They are
accepted with their original scope, conditions, limitations and deferrals.
This is an acceptance overlay on the historical investigation below, not a
change to its source revision, experiments or support claims. It does not adopt
other tracks' proposals. [Acceptance record](guest-composition-decisions.md#architectural-acceptance-record)

## 1. Executive summary

**ARCH.1 conclusion: minor contract clarifications and bounded future changes; no fundamental architectural blocker found.** A hypothetical Windows x86 guest can retain Forge's process-owned address space, allocation and backing identities, sparse page state, access-resolution and lifetime contracts, execution lifecycle, runtime-provider direction, and native macOS ARM64 backend. This is an architectural assessment, not implemented or verified x86 compatibility.

Keep the accepted sequence **MEM.2a → MEM.2b → MEM.3 → MEM.4**. No production change or additional investigation is a prerequisite for MEM.2a. The useful preventive work is to preserve three distinctions as existing milestones acquire new responsibilities:

1. A **64-bit internal guest address** is a carrier, not a declaration of architectural address width, pointer-field size, or host-pointer identity.
2. **Instruction address arithmetic** follows the guest machine's width and extension rules. **Memory-management range arithmetic** validates a complete non-wrapping extent against the selected envelope and mappings.
3. **Common lifecycle and storage ownership** do not prescribe register sets, return-slot size, calling conventions, guest structure layouts, or service marshalling.

The existing [D-P1 boundary][M] is sufficient: enforcement parameters reach core as data; compatibility code owns Windows API semantics. Clarify its terminology before MEM.2b, and keep x64 stack geometry explicit during MEM.3. Explicit guest architecture and ABI identity become mandatory before admitting a second guest profile, not as an unused framework now. [Decisions](#9-architectural-decision-ledger)

## 2. Audited repository revision and scope

**Baseline:** [`6700d3dac500ba4aece0c6bed683693155948e29`](https://github.com/RecastIR/forge/commit/6700d3dac500ba4aece0c6bed683693155948e29), the latest `main` fetched for this investigation on December 6, 2026 (America/New_York). It includes MEM.1b.3 (#53), RTP.3 (#52), MEM.1b.1 (#44), MEM.1b.2 (#50), CONC.1 (#40), EXEC.1 (#41), and EXEC.2a (#42). Source references below are repository-relative and describe that baseline; they are not evidence about a later implementation.

**MEM.2a examined:** the four-stage implementation plan in [the memory architecture][M], at the same exact revision. No MEM.2a implementation is present in that tree. The fetched remote branches and the open-PR inventory contain no published MEM.2a implementation; a search for `MEM.2a` in PR titles returned none. The available open PR was #54 (the provider-pair reference fixture), not a memory implementation. Unpublished local work is outside this audit. The immediate handoff is: retain wide internal extents and identities; do not introduce a guest-pointer-sized backing representation or encode machine return geometry into the new memory records. No blocking finding was identified.

The audit inspected PE admission and metadata; artifact generation and validation; address facts and lowering; runtime registration, heap placement, checked access and page overlays; execution and stack metadata; service signatures; Win32/CRT storage and process/thread ownership. It also reviewed the accepted MEM.1b dispositions and the execution, concurrency and runtime-provider documents. [Repository evidence](#repository-evidence)

| Evidence label | Meaning in this report |
| --- | --- |
| **Current** | Found in source at the baseline. Existing tests are identified, but their presence is not a claim that this investigation ran them. |
| **Accepted target** | A target adopted by the memory architecture, or an explicitly accepted direction in the other architecture documents. It is not implemented merely because its document is merged. |
| **Recommendation** | Original ARCH.1 decision wording; D-A1–D-A8 now have the explicit acceptance recorded above. Other proposed mechanisms retain their owning status. |
| **Deferred / unresolved** | Needs a concrete second-guest consumer or named reference evidence. |

In particular, RTP.3's accepted directions A1–A11 and its separately labelled proposed decisions remain distinct. This report does not adopt RTP.3 proposals P1–P12, silently settle its open questions, or treat its older MEM status summary as newer than MEM.1b.3. [RTP status and decision register][R]

## 3. Existing architectural boundaries

| Boundary | What can remain common | What remains guest-specific |
| --- | --- | --- |
| Binary input → compiler | Checked file/RVA ranges, observed facts versus inferred facts, recovery ownership | PE32/PE32+ fields, COFF machine, decoding mode, relocation kinds, instruction and calling semantics |
| Guest policy → memory core | Process ownership; enforcement of validated extents, permissions and state transitions | Address envelope and exclusions; Windows rounding, errors, placement and stack policy |
| Memory core → host storage | Allocation/backing/view separation, canonical bytes, lifetime, rollback | Native acquisition/release mechanism and host limits; these do not inherit guest pointer width |
| Execution lifecycle → machine state | Admission, invocation identity, nested ownership, terminal propagation, cleanup | Register schema, SP/IP meaning, return geometry, saved-register origins and instruction effects |
| Service/provider contract → implementation | Selection evidence, state owner, allocation authority, checked access | Guest ABI, layouts, value conversions, calling convention and callback contract |

These boundaries already follow the [design guide][D], [program architecture][G], [runtime architecture][T], and [memory architecture][M]. The current frontend and public execution representation are deliberately x64-specific. Their existence does not require a generic frontend or a second memory manager. Existing function-level modes remain legacy modes under the memory migration; ARCH.1 does not broaden managed execution or migrate them.

## 4. Guest address representation and arithmetic findings

### Widths and domains

| Concept | Current / hypothetical meaning | Required distinction |
| --- | --- | --- |
| Internal guest-address carrier | `GuestAddress::value` and many descriptors use `uint64_t`. | May carry a zero-extended x86 address without becoming a host pointer. |
| Architectural address width | An x86 linear-address profile is narrower than the x64 profile. | Does not follow from `sizeof(GuestAddress)` or the native LLVM data layout. |
| Effective-address calculation width | Instruction mode and address-size override choose the arithmetic. | Can differ from both the guest pointer ABI and linear-address width. |
| Valid guest VA envelope | Policy-admitted addresses, exclusions and reservations. | Being representable is insufficient to be allocatable or accessible. |
| Guest pointer storage width | Four bytes for the proposed x86 ABI, eight for the current x64 ABI. | Applies to guest fields, IAT slots and callback tables, not native descriptor pointers. |
| Guest ABI integer width | Fixed-width integers and pointer-sized integers have separate rules. | A 32-bit guest still has 64-bit integer values; not every 64-bit service value narrows. |
| Memory-event width | The instruction or service determines the number of bytes accessed. | A 32-bit pointer does not limit every load, store or atomic operation to four bytes. |
| Host pointer width | Native ARM64 pointers address backing and runtime objects. | Their numeric values need not fit in the guest address width. |

**D-A1 recommendation:** retain a common unsigned 64-bit carrier. The current [`GuestRange::fromOffset`][S1] already checks offset addition and the last byte using subtraction, and represents a nonempty range as start plus size. It explicitly allows a last byte of `UINT64_MAX`, for which an exclusive endpoint is not representable. Preserve that existing contract. A complete 32-bit address extent and its exclusive endpoint both fit in 64 bits; the analogous complete 64-bit extent does not. No `1ULL << 64`, zero endpoint sentinel, or mandatory conversion to a narrower half-open representation is justified.

### Architectural arithmetic versus extent validation

**Instruction semantics belong in decoding, lowering and the corresponding proof transfer functions.** Intel specifies effective-address truncation and extension according to mode/address size. In normal 32-bit addressing, a 16-bit address-size override is possible; in 64-bit mode the override selects 32-bit addressing. A displacement's sign extension and a completed unsigned address's zero extension are different operations. Segment-base addition and segment checks are additional machine semantics, not memory allocator arithmetic. [Intel Vol. 1, §§3.3.7, 3.6, 3.7.5][P5]

**The memory core validates normalized extents.** For a nonempty request with base `a`, length `n`, inclusive policy maximum `U`, and minimum `L`, the arithmetic portion can require:

```text
n != 0
L <= a <= U
n - 1 <= U - a
```

Only after these checks may `a + (n - 1)` be formed. This is not a complete admission algorithm: exclusions, allocation boundaries, commitment, permissions, access effects and lifetime still apply. A half-open bound `E` is also usable where representable: after `a < E`, check `n <= E - a`. Do not require a global exclusive `2^64` endpoint. Zero-length service operations need their own existing contract; this formula does not redefine them.

Rounding must also be checked. Validate alignment/granularity and the addition needed to round up before adding it; validate the resulting rounded range, not only the original request. Validate size products before multiplication, backing offsets against backing size, and host `size_t`/native allocation limits before conversion. Windows API rounding and error selection remain in compatibility; core enforces the resulting range mechanically. [Current ranges, placement and adapters][S1] [S2] [S3] [P3]

**An address-size override does not change the process envelope.** In an x64 instruction using 32-bit address calculation, the starting effective address is truncated/zero-extended while the instruction remains in an x64 linear-address context. Do not derive a universal span limit of `2^32` from that instruction's calculation width. Conversely, allowing the start of a hypothetical x86 span does not authorize wrapping each subsequent byte to zero.

**Boundary behavior is not universally specified by modular address calculation.** Intel Vol. 3A §6.3 describes segment-limit checks and explicitly leaves exception behavior for a multi-byte access exceeding a full `FFFFFFFFh` segment limit implementation-specific. ARCH.1 therefore neither claims every such access faults nor prescribes bytewise wraparound. The common range operation must reject a span outside its admitted envelope without touching bytes. A future x86 profile must qualify the instruction's exact behavior and either represent its permitted events explicitly or reject that execution case as unsupported. A generic range rejection alone is not evidence of Windows fault equivalence. Segmentation and exception dispatch remain outside this task. [Intel Vol. 3A, §§6.3–6.3.1][P6]

### Required arithmetic examples

These are arithmetic and representation checks, not executed x86 programs. The full `2^32` bound below is a mathematical envelope for the example, not a promise that Windows maps every byte below it.

| Case | Result and implication |
| --- | --- |
| Exact final page | `a = 0xfffff000`, `n = 0x1000`: exclusive end is `0x100000000`, last byte `0xffffffff`. A 32-bit endpoint would become zero; the 64-bit range remains valid arithmetically. Actual admission still checks policy. |
| Full 32-bit extent | `a = 0`, `n = 0x100000000` is representable as a 64-bit start/length pair. A Windows policy may reject address zero or other holes. Capacity to describe the extent does not grant permission. |
| Modular calculation | With 32-bit address arithmetic, `0xfffffff0 + 0x30` yields `0x20`; the internal normalized unsigned address is `0x0000000000000020`. The memory request starts there, subject to segment and policy semantics. |
| Envelope overrun | With `E = 0x80000000`, `a = 0x7ffff000`, `n = 0x2000` fails `n <= E - a`. With `E = 0x100000000`, an access at `0xfffffffe` of four bytes fails too. Neither becomes a low-address span through truncation. |
| Zero extension | Guest pointer bits `0xf1234567` become internal address `0x00000000f1234567`, not `0xfffffffff1234567`. This says nothing about the conversion of a signed `intptr_t` or a pseudo-handle. |
| Four-byte serialization | A representable pointer `0x00000000f1234567` is stored in a little-endian x86 field as `67 45 23 f1`, exactly four bytes. A boundary adapter must reject an unrepresentable pointer before serialization; an instruction explicitly storing low bits follows its own semantics. |
| Wider native backing | Illustrative native address `0x0000001234567000` cannot be a 32-bit guest pointer. Guest VA `0x00200000` may still resolve to those bytes through a view. Only the guest VA is written into a guest pointer field. |
| Preserve current full-width range contract | `GuestRange::fromOffset({UINT64_MAX}, 0, 1)` is representable and valid as a generic range. ARCH.1 does not turn that into a promise of policy admission or require forming its exclusive endpoint. |

### Compiler facts and LLVM

The current [`AddressFact`][S4] tracks constants, stack/frame provenance, continuations and process-allocation offsets in the x64 lifter. Address decoding requires 64-bit base/index registers, lowering uses `i64` address arithmetic, and [prefix admission](../../compiler/src/lift/cfg.cpp) rejects the address-size override `0x67`. These are existing support boundaries. Facts' additions, multiplications, masks and spill reconstruction must agree with actual instruction lowering when another mode exists. Applying a mask only at final access while analysis uses an unbounded or different-width sum can select the wrong image bytes or retain invalid provenance. A wrapped or narrowed value does not retain an allocation/stack proof merely because it originated there. This is a future frontend specialization, not a reason to change core identity types now.

Forge emits native ARM64 IR while keeping guest values as integers and resolved backing as native pointers. Keep that separation. LLVM's target data layout describes native pointers, structure layout and GEP index arithmetic; substituting a 32-bit guest layout would mismatch the native ABI and code generator rather than select guest instruction semantics. For a future x86 operation, explicit `i32` arithmetic and appropriate extension to the common carrier are a possible lowering, not a prescribed new framework. `inttoptr` is not guest-memory resolution; `inbounds`, `nuw`, `nsw`, alias metadata and native alignment need independent justification. [Emission and memory lowering][S5] [LLVM reference][P7] [Memory LLVM contract][M]

### Guest address-space policy

Microsoft documents nominal user-address capacities of 2 GiB for ordinary 32-bit processes, up to 3 GiB on a 32-bit system with 4GT and large-address awareness, and 4 GiB for a large-address-aware 32-bit process on 64-bit Windows. These are configuration-dependent capacities, not a specification that every address is usable. `/LARGEADDRESSAWARE` is an executable characteristic, not a different instruction set. [Windows address limits][P2] [Virtual address space][P4]

**D-P1 is sufficient.** MEM.2b should have one authoritative enforcement definition for minimum/maximum address, prohibited ranges where needed, page size, allocation granularity and overflow-safe range admission. It need not instantiate a second policy or expose a configurable public interface. Future composition selects values from the admitted ISA/ABI, executable characteristics and supported Windows profile, with evidence for exact exclusions and rounding. Do not derive the envelope from host pointer width, the native OS's address limits or pointer-field size alone.

Current examples of policy that must remain specializable are `findGuestAllocation`'s `0x7fffffffffff` ceiling, Win32's `0x7ffffffeffff` user maximum, the `0x10000` low-address/placement conventions, and the fixed stack base `0x70000000`. Their different current roles do not justify replacing every occurrence with one constant. Imported-function identity placement is also policy; the eight-byte IAT field is a separate PE/ABI representation fact. Registration currently admits generic descriptor ranges; the placement helper is not a universal user-envelope validator. Preserve existing descriptor/function-level admission during MEM.2a. Resolve each operation's enforcement responsibility in MEM.2b rather than silently tightening today's ABI. [S2] [S3] [S6]

Image, heap, stack, import-identity and process/thread-data placement must eventually share the selected process envelope and collision authority. The loader preserves format-specific alignment and relocation constraints; Win32 owns the visible structures. A representable callable identity still needs an address-only reservation and proof of its target. PEB/TEB mappings and exact low/high exclusions require a concrete Windows profile; do not invent them from the nominal capacity table. [S2] [S7] [P1] [P3]

## 5. Common memory-core applicability

The accepted model contains no requirement that native and guest pointer widths match. The following contracts remain applicable to x86 as architectural deductions from their stated responsibilities, not tested second-guest implementations. [Memory model and preserved contracts][M]

| Contract | Applicability and boundary |
| --- | --- |
| Process ownership and allocation identity | One address space per managed occurrence remains valid. Stable allocation IDs name lifecycles, not pointers; narrowing them would add collisions without helping the guest ABI. |
| Backing identity and views | A backing ID names actual native storage; `(backing, offset, length)` relates it to guest ranges. An allocation can still have zero, one or several backings, and several views can alias one backing. |
| Canonical native view | One canonical native byte range per backing works above 4 GiB. Existing congruence limitations remain: common identity does not prove every alias has compatible alignment. |
| Sparse page state | Commitment and permissions stay runs within an allocation. Wide run bounds/lengths can describe the final 32-bit page. Page counts and metadata sizes need checked arithmetic, not a dense array indexed by pointer width. |
| Reserve, commit, protect and guard | Mechanisms enforce validated state transitions; Windows flag translation, rounding and visible outcomes stay outside generic storage management. Reserve/commit/protection work belongs to the accepted MEM targets; managed-stack guard/growth belongs to MEM.3. Generic guard delivery remains deferred. This is not already a complete VM implementation. |
| Mapping revisions, resolution and caches | Revision/backing incarnation checks describe authority and lifetime. A cache is scoped to its address space and the admitted profile; equal numeric addresses in different processes grant no shared authority. No new cache is required. |
| Scoped native borrows and retirement | Borrows expose native bytes with a checked extent and lifetime, independent of the guest's pointer size. Revocation completion and delayed backing retirement keep the same obligations. |
| Memory events and concurrency | Event width, ordering, atomicity and fault progress follow the instruction/profile. Common ownership and synchronization do not prove identical event semantics. Existing single-managed-execution restrictions remain. |
| Transactional mutation | Validate, stage resources, publish once, and roll back without identity/revision/claim changes on failure. Narrower guest values do not change that contract or permit host-size truncation. |

MEM.1b.1 measured access strategies; MEM.1b.2 measured backing alternatives. Their synthetic, single-managed-execution observations do not qualify x86. MEM.1b.3 accepted ordinary storage for fully committed allocations and anonymous private `mmap`/`munmap` for the first sparse private reservation in MEM.2b. Retained decommitted backing must still be explicitly zeroed before re-exposure. These are applicable designs, not newly rerun measurements. [Access measurements][B1] [Backing measurements][B2] [Reconciled decisions][M]

## 6. Artifact, execution and stack findings

### Architecture identity and versioning

**Current:** `ImageParser` rejects a COFF machine other than AMD64 and an optional header other than PE32+. `Module::machine` records the observed machine. `importSlotWidth` is eight; PE accessors use the PE32+ header. Current artifacts v1–v8 carry native tables and guest extents but no explicit guest ISA/ABI discriminator. Their trusted entry and descriptor must come from the same translation; compiler admission and the execution-view contract for the x64 guest make the supported profile unambiguous today. They are not self-describing multi-architecture containers. [S6] [S8]

PE format, machine, architectural mode, ABI, platform policy and native target are different facts. PE32 is not by itself proof of I386; PE32+ is not by itself proof of AMD64. The format determines widths of selected header and import fields, while the machine field selects the instruction architecture. RVA fields remain distinct from guest pointer fields. [PE/COFF][P1]

**D-A5 recommendation:** before the first non-x64 artifact is admitted, its contract must identify or unambiguously bind the guest machine/mode, guest ABI/layout, relevant policy selection and compiler/runtime compatibility. Validate this at composition and runtime admission, including every provider image. Keep the native target and C ABI version separate. Preserve the old versions' x64 interpretation and reject unsupported combinations; never reinterpret their eight-byte slots as four-byte slots.

MEM.3 already owns a future artifact change for stack geometry; RTP.3 proposes assigning multi-image representation work to RTP.4a. Those tasks should document their supported guest profile and avoid calling x64 layout fields universal. They need not allocate architecture fields or choose a new version for a hypothetical consumer. The exact metadata schema, compatibility matrix and migration tests are deferred to the first actual second-guest task. No artifact or public runtime ABI changes in ARCH.1.

### Execution-state ownership versus machine representation

**Current:** `forge_rt_execution` contains 16 64-bit registers and register-origin words, six flags, a direction flag, RCX/RDX entry values and native storage borrows. Compiler layout construction matches this native C representation. Returned results describe RAX. This is an x64 execution ABI, not a portable machine-state schema. Native thread/invocation tokens may remain 64-bit when a guest pointer is 32-bit. [S6] [S9]

Guest IP currently resides in decoded `Step::rva`, generated control flow and guest return VAs, not a persistent general RIP field. Flag slots need not contain a complete snapshot at an arbitrary or faulting point; complete FP/x87/SIMD state and a general resumption context are absent. Container width alone therefore cannot make this a complete x86 context. [EXEC.1 current-source audit][E1]

**Current constraints and accepted MEM minimums retained:** a fault report is not a resumption token; earlier committed effects survive a later fault; callbacks borrow the active invocation; terminal publication ends guest execution. EXEC.1 separately **recommends** selective materialization with one authoritative value at a supported observation point; that broader proposal is not adopted here. The ownership and cleanup reasoning is independent of register count. Future x86 register publication, fault attribution, return values and resumption must describe its own machine schema and effects. No complete context, unwind model or exception dispatcher is designed here. [EXEC.1][E1] [EXEC.2a][E2] [Preserved MEM contracts][M]

### Managed stacks

**Current:** the stack is fixed at `0x70000000` with 4096 bytes. `FORGE_RT_ENTRY_RSP` reserves 32 bytes of home space plus eight bytes for the return; the synthetic marker is `0x4652474552455401`. `GuestMemory` installs/verifies eight-byte returns, checks x64 call alignment, and tracks saved-byte provenance. Runtime `checkStack` also protects an eight-byte outer return. These assumptions are correct for the current execution profile, but they cross compiler/runtime boundaries and must not become immutable geometry in the new common stack owner. [S6] [S9] [S10]

**MEM.3 recommendation:** common stack management owns allocation/backing, stack identity/incarnation, commitment/growth state, bounds, metadata lifetime and alias-safe protected spans. The current machine/ABI layer supplies return-slot extent, initial/call SP rules, home space, alignment, preserved-register provenance and callback frame geometry. A later x86 implementation cannot truncate the existing marker and assume equivalent protection. Synthetic guest return bits and the internal continuation identity are different concepts.

Keep this a boundary in the implementation being built; it does not require a generic machine-state class or speculative configurable stack framework. The future x86 calling convention may require caller/callee cleanup and argument layouts different from Windows x64. Stack allocation lifecycle can still be shared. Guest stack size and native recursion limits remain distinct. [Managed-stack target][M] [Microsoft x86 conventions][P8] [Microsoft x64 convention][P9]

CONC's process/thread/invocation ownership, mutation quiescence and retirement obligations also remain common. Register/TLS publication and atomic/overlapping access behavior are architecture-specific qualification inputs. Stack bytes and protected-return/origin metadata must remain coordinated across aliases regardless of pointer width; a mapping revision alone does not establish this. [CONC.1][C]

## 7. Runtime-provider and host-backend findings

### Shared implementation versus guest ABI

The accepted runtime-provider direction preserves original runtime code where admitted, reuses components at coherent semantic/ownership boundaries, and keeps technical admission independent of origin. Its proposed selection model records contract, implementation and state ownership separately and resolves before execution. That structure can accommodate another guest ABI; it is not evidence that an existing provider already does. Keep the existing service catalogue as the native signature authority. [R]

**Current:** the catalogue is explicitly `forge::win64`; `Word`, `Address` and `Handle` have width 64, and admitted ordinary services use `WindowsX64`. Compiler argument locations use x64 registers/stack geometry. The catalogue's host call types are native C types carrying guest values, not evidence that those values are native pointers. [S11]

| Value or component | Future x86 consequence |
| --- | --- |
| Guest pointer and function-pointer fields | Decode/store four-byte guest representations with checked narrowing at service boundaries. Resolve guest addresses through core; a callback VA remains a guest identity, never a cast native function pointer. |
| `size_t`, `uintptr_t`, `intptr_t`, handles | Interpret width and signedness per ABI. Preserve fixed 64-bit integers. Checked guest size products precede host-size conversion. Opaque handles and pseudo-handles need their own value/sentinel rules, not a blanket pointer-zero-extension rule. [Windows types][P10] |
| Pointer-bearing structures | Current `StartupInfo64`, query structures, CRT stream layouts, argv/environment arrays and IAT cells use x64 layouts. Select ABI-specific serialization/adapters rather than native C structure layout. [S7] [S12] |
| Opaque Win32 values | `StandardHandles::capture` currently uses bit 63 in guest handle values. A future x86 adapter needs a representable opaque namespace and sentinel contract; truncating current handles is not compatible. Core identities need not narrow. [S12] |
| Calling convention and callback entry | Argument placement, result extension, stack cleanup, retained callback signature and continuation protection need ABI-specific adapters and evidence. The process/invocation owner and callback-registration lifecycle can remain common. [S9] [S11] |
| Runtime algorithms | Pure byte/scalar algorithms can be shared if their complete semantic contract is qualified. Pointer-bearing state machines need one authoritative representation/owner and guest-layout adapters. A Windows-compiled x64 component is not a guest x86 implementation; separately compiled guest code needs its own admission and qualification. [R] |

Native-backed process/thread state is not a complete Windows PEB/TEB. Current dynamic TLS has process slot-allocation state and 64-bit value storage for the managed primary guest thread only. Current partial NT_TIB storage exposes stack bounds and self fields; the frontend admits the restricted `MOV64` read at `GS:[0x30]` for a managed process. These values and guest structures need ABI interpretation, while thread identity and slot ownership remain common. General or x86 FS/GS access, TLS-directory startup, complete PEB/TEB layout and exception machinery remain deferred. [S7] [S13] [Operand admission](../../compiler/src/lift/operands.cpp)

**D-A7 recommendation:** a provider must match the required guest ABI, pointer/layout widths, calling convention, callback/effect contract and state domain, or have an explicitly qualified adapter. Native implementation ISA is a separate compatibility dimension. Equal export spelling or equal internal carrier types prove none of this. Maintain one owner for guest-visible mutable storage and allocation/free families; a second ABI must not create a competing native mirror or a parallel memory resolver. No new provider, component qualification or catalogue abstraction is warranted now.

### Native storage

Ordinary allocation and the accepted sparse reservation backend work with native pointers and host-sized extents. A view relates those bytes to a guest VA; it never requires native placement below 4 GiB or at the same numeric address. Canonical access, aliasing, alignment qualification, failure handling and retirement remain unchanged. Host address-space and resource exhaustion still matter, even for a representable guest range. [S1] [S2] [M] [B2]

A contiguous native arena covering the entire 32-bit address space could later support a base-plus-offset optimization. It is neither required nor selected here. It would still need envelope, permission, lifetime and memory-event checks, plus evidence for host reservation cost and failure behavior. It changes no guest pointer field into a native pointer. No arena benchmark or alternative backing implementation was performed.

## 8. Classified inventory of material assumptions

**Architecture-independent** means suitable across the two guest widths under the stated contract. **Isolated** means correctly confined to the current x64 implementation. **Specializable** means bounded work at an existing boundary is needed. **Fundamental constraint** would require substantial shared-subsystem redesign. No audited assumption is classified as a fundamental constraint. Confidence is about this source/contract assessment, not implementation readiness.

| ID / subsystem | Existing assumption and x86 consequence | Classification | Disposition and milestone | Evidence, confidence and outstanding requirement |
| --- | --- | --- | --- | --- |
| A01 / address carrier | Guest addresses use `uint64_t`; narrower unsigned addresses fit without changing ownership. | Architecture-independent | Retain; document only in MEM.2a. | [S1], [S6]; high. Future adapter tests must check extension. |
| A02 / range representation | Start/length with checked last byte; full 32-bit endpoint fits, full 64-bit endpoint may not. | Architecture-independent | Preserve existing contract; do not narrow runs/lengths in MEM.2a. | [S1]; high. Final-page and full-width regression cases when range code changes. |
| A03 / effective addresses | Current facts/lowering implement x64 operands and arithmetic. Reuse without width-aware transfer functions can make false proofs. | Isolated | Specialize together at first x86 frontend; document MEM.2b boundary. | [S4], [S5]; high. Baseline/O2 wrap, override, extension and provenance evidence later. |
| A04 / guest envelope | Core placement and Win32 limits differ; generic descriptor admission is not universal Windows validation. | Specializable | Consolidate named enforcement responsibilities in MEM.2b under D-P1; preserve MEM.2a admission. | [S2], [S3], [M]; high. Exact x86 exclusions/profile remain unresolved. |
| A05 / geometry and rounding | Guest page size is 4096; placement/granularity constants have different roles. | Specializable | Retain current values; checked rounding/envelope enforcement within MEM.2b. | [S3], [S6], [M], [P3]; high. No new policy interface before consumer. |
| A06 / allocation/backing identity | New IDs describe extents and actual storage, not guest pointers; cardinality is not 1:1. | Architecture-independent | Keep wide non-recycled identities and explicit views in MEM.2a. | [S2], [M]; high contract confidence; implementation/rollback qualification pending. |
| A07 / page state and transactions | Sparse runs, per-view permissions, backing realization, publication and rollback are accepted targets. | Architecture-independent | Implement under existing MEM.2a/2b gates. | [M], [B2]; high design confidence; production migration not run. |
| A08 / canonical storage | Native bytes can lie above 4 GiB; aliases and congruence are separate properties. | Architecture-independent | Keep native pointers and backing offsets distinct from guest fields; MEM.2a/2b. | [S2], [M], [B2]; high. Preserve current noncongruent descriptor behavior. |
| A09 / resolution, borrows and revocation | Address-space identity, revisions and lifetime authorize access independently of width. | Architecture-independent | Preserve in MEM.2b; caches and concurrency remain under their own gates. | [S10], [M], [C]; high contract confidence; future scope/reuse tests. |
| A10 / memory-event semantics | Access width, ordering, atomicity and fault progress are not supplied by mapping resolution. | Specializable | Preserve semantic boundary in MEM.2b/EXEC; qualify new instruction/profile events later. | [M], [C], [P5], [P6]; high. Full-limit x86 crossing behavior unresolved. |
| A11 / PE frontend | AMD64 and PE32+ admission, eight-byte import slots and x64 relocations/metadata. | Isolated | Keep current rejection; extend only in concrete x86 frontend work. | [S8], [P1]; high. PE32 parsing and malformed-pair tests deferred. |
| A12 / artifact compatibility | v1–v8 imply current x64 ABI and contain no guest-profile discriminator. | Specializable | Document scope in MEM.3/RTP representation work; explicit identity before second-guest admission. | [S6], [S8], [R]; high. Exact new schema/version deferred. |
| A13 / native LLVM target | Native layout is ARM64; guest arithmetic is integer IR. | Architecture-independent | Preserve separation; architecture-specific lowering stays in frontend. | [S5], [S9], [G], [P7]; high. No x86 optimized-code evidence. |
| A14 / execution record | Sixteen 64-bit registers, RAX results, RCX/RDX inputs and x64 origin marks. | Isolated | Keep current ABI; specialize machine-state publication at x86 consumer. | [S6], [S9], [E1]; high. New schema/admission tests deferred. |
| A15 / stack geometry | Eight-byte protected returns, x64 marker, shadow space and call alignment appear in compiler and core checks. | Specializable | Keep these out of common stack lifecycle as MEM.3 introduces dynamic geometry. | [S6], [S9], [S10], [M]; high. Future x86 return/callback tests required. |
| A16 / invocation and cleanup | Process/thread identity, nested admission, terminal outcome and ownership scopes. | Architecture-independent | Preserve EXEC/CONC invariants; no new execution modes. | [E1], [E2], [C], [T]; high. Resumption/nonlocal control remain deferred. |
| A17 / service catalogue | `win64` widths, argument locations and convention are specific; 64-bit scalar values are not all pointers. | Isolated | Add ABI-specific contracts/adapters only for x86 consumer, within existing authority. | [S11]; high. Signedness, stack cleanup and result tests deferred. |
| A18 / Windows and CRT layouts | x64 startup/query/stream/argv/IAT layouts and high-bit handles cannot be truncated generically. | Isolated | Retain compatibility ownership; specialize layouts/opaque values when needed. | [S7], [S12], [P10]; high. Exact x86 structure/sentinel references needed. |
| A19 / process/thread mappings | Native process/TLS state exists, but a complete guest PEB/TEB does not. | Specializable | Common owner remains; guest mappings, FS/GS and startup layout deferred. | [S7], [S13], [E1]; high current-source confidence. Concrete Windows profile required. |
| A20 / providers | Accepted direction and proposed composition separate guest contract, implementation and state ownership. | Specializable | Require ABI match/qualified adapter before new-ABI provider; no new framework in RTP now. | [R], [S11]; high boundary confidence; proposed machinery unimplemented. |
| A21 / host backend | Ordinary storage now; sparse private `mmap` planned; no guest/native numeric equality. | Architecture-independent | Keep D-P5–P7 and existing milestones; whole-space arena deferred. | [M], [B2]; high design confidence, no new backend measurements. |
| A22 / startup recovery | Current recovery relies on x64 instruction, unwind, stack and startup facts. | Isolated | MEM.4 qualifies its x64 consumer; x86 recovery/CRT startup is separate work. | [S8], [S9], [G], [M]; high. No x86 bootstrap compatibility claim. |

## 9. Architectural decision ledger

The D-A1–D-A8 recommendations below are accepted as recorded above. Their original
wording and deferred requirements are retained. They preserve subsystem
boundaries and do not rewrite D-P1–D-P7 or the execution/provider decisions.

| Decision | Existing accepted contract | ARCH.1 recommendation | Deferred or unresolved |
| --- | --- | --- | --- |
| **D-A1 — internal representation** | Guest VAs are separate from native pointers; current carrier is unsigned 64-bit. | **Yes**, retain it for x86/x64. Treat width, range endpoint, guest storage and host pointer as separate concepts. | Exact x86 ABI serialization entry points; no new address type required now. |
| **D-A2 — arithmetic** | Checked ranges and guest instruction semantics have different owners. | Enforce modular instruction semantics in frontend/lowering and matching proofs; enforce non-wrapping extents, rounding and policy bounds in core/adapters. | Exact full-limit crossing effects/faults and segment semantics need an admitted x86 profile and reference evidence. |
| **D-A3 — policy** | D-P1 accepts data-driven enforcement, immediate named constants, no speculative policy type. | **Sufficient**; clarify representability versus valid envelope before MEM.2b. Preserve current descriptor admission during ownership migration. | Exact Windows x86 profile, LAA/4GT exclusions and the first varying policy value. |
| **D-A4 — common core** | One process authority; separate allocations, backings/views, page state, revisions, borrows and transactions. | **Keep shared.** No architectural reason for separate x86/x64 memory managers was found. | Production qualification of accepted MEM work and eventual second-guest tests. |
| **D-A5 — identity** | Current admission is x64; versioned native descriptors have a trusted matching entry. | Make guest machine/ABI identity explicit or unambiguously bound before admitting a second profile. Keep host target and ABI-version identity separate. | Metadata schema/version at concrete consumer; MEM.3/RTP need only retain explicit x64 scope now. |
| **D-A6 — execution/stacks** | Lifecycle ownership, effect publication and managed-stack direction are accepted; physical record is x64. | Common lifecycle owns bounds/resources/metadata lifetime; machine semantics own register and call/return geometry. Apply the boundary in MEM.3. | Complete x86 context, conventions, return representation, unwinding and resumption. |
| **D-A7 — providers** | Accepted reuse direction keeps technical admission and coherent state ownership authoritative; catalogue owns native signatures. | **Compatible direction**, conditional on explicit guest ABI matching or a qualified adapter; source algorithm reuse does not establish guest binary compatibility. | Actual x86 provider builds, marshalling and qualification; RTP.3 proposals retain their status. |
| **D-A8 — immediate action** | MEM sequence, single managed execution, existing public ABI and backing choices stay. | **No implementation change required now.** Record the wording below and carry the checks into the milestone that first owns each responsibility. | Reassess only on a demonstrated constraint or concrete second guest. |

## 10. Impact assessment for current milestones

| Milestone | Assessment and recommendation | Urgency |
| --- | --- | --- |
| **MEM.2a** | Ownership, IDs, backing and sparse runs remain common. Preserve wide extents, last-byte range validity, allocation/backing cardinality and native-pointer separation. Do not narrow identity or borrow types to the guest ABI. Existing ABI/admission stays. | **Document only.** No new implementation prerequisite or blocker. |
| **MEM.2b** | Validate non-wrapping ranges, checked rounding/products, address envelope/exclusions and backing/host bounds at the proper boundary. All resolution routes consume the same authority; modular instruction arithmetic stays in the frontend. | **Required within existing milestone.** Clarify D-P1 before implementing its reserve/range responsibility. |
| **MEM.3** | Shared stack ownership and metadata lifecycle; explicit x64 return extent, SP rules, alignment and provenance in the current machine contract. Keep PE stack geometry distinct from pointer width. | **Required within existing milestone.** No x86 context or general framework required. |
| **MEM.4** | Preserve current x64 recovery, unwind and startup assumptions as that scope. Recovered stack balance does not qualify x86 startup. | **Document only** now; second-guest recovery **deferred**. |
| **EXEC** | Common ownership, fault/effect publication, callback scopes and terminal propagation remain valid; register schema and instruction-specific effects do not generalize automatically. | **Document only** now; new machine-state/resumption work **deferred**. |
| **CONC** | Ownership, authority, revocation and cleanup are independent of width; memory-event and stack-metadata protocols still require separate qualification. | **Document only.** No change to admission or concurrency sequence. |
| **RTP** | Preserve one signature authority and state owner; record current guest ABI scope when representation changes. Match guest ABI/layout/convention before another profile is admitted. | **Document only** in current work; ABI metadata/adapters **required with their concrete consumer**. |

**Required now:** no production changes. The present documents already establish the boundaries whose violation would create expensive rework. The findings identify where existing milestones must continue to enforce them; they do not add an ARCH implementation stage or delay MEM.2a.

## 11. Minimal immediate recommendations

These are the original proposed wording changes accompanying the now-accepted
D-A decisions. Applying them to an owning contract remains with its milestone;
this historical report does not silently edit MEM or adopt other tracks' proposals.

1. In the memory architecture's **Terminology / Guest VA** row, replace its definition with: “A guest virtual address carried internally as an unsigned 64-bit value. The admitted guest profile defines architectural address semantics and valid ranges; guest ABI pointer fields and native host pointers have their own widths.” Keep the existing distinction from RVAs.
2. After the **D-P1** explanation, add: “Internal representability does not establish guest address validity. The common core validates non-wrapping extents against its enforcement parameters; architectural effective-address arithmetic belongs to instruction semantics. Parameters are consolidated when their existing milestone first enforces them, without introducing a policy abstraction ahead of a concrete consumer.”
3. In the **MEM.3 target stack contract**, add: “Common stack ownership and metadata lifetime do not fix guest register width, protected-return extent or calling-convention geometry. The current x64 machine contract supplies those rules; other guest profiles require their own qualified rules before admission.”

No constant replacement, public ABI change, generalized policy type, frontend refactor or backend alternative follows automatically from approving these statements. A maintainer may adopt the wording with the responsible milestone rather than in this investigation PR.

## 12. Deferred research and implementation topics

Defer PE32 parsing and relocation/import layouts; x86 decoding/lifting and address-size overrides; calling conventions and variadic/aggregate rules; machine-state and callback adapters; x87/SIMD state; segmentation and FS/GS; WOW64 behavior; PEB/TEB and exception/unwind layouts; guest runtime-provider builds; exact Windows address-policy profiles; and any whole-space native arena. Each needs a concrete consumer and its own bounded qualification. No additional CRT component was evaluated here.

### Proposed future conformance matrix

This is a future acceptance input, not a test suite added or a claim of readiness. Reuse the existing model/trace and differential mechanisms when the responsible implementation exists.

| Boundary | Cases | Required observation / stage |
| --- | --- | --- |
| Generic ranges | Final x86 page; full 32-bit extent; `UINT64_MAX` last byte; zero length under each API; rounded overflow; prohibited hole | Correct representability and admission separated; no mutation on rejection. MEM.2a/2b range changes. |
| Instruction addresses | 32-bit wrap; negative displacement; x86 16-bit override; x64 32-bit override; span crossing a calculation-width boundary | Mode-specific reference result, effects and unsupported cases; matching facts and baseline/O2 lowering. Second-guest frontend. |
| Policy | Non-LAA, LAA/4GT and selected 64-bit-Windows hosting profile; placement collisions for every mapping kind | Observed profile-specific bounds/holes and consistent allocation/query/access behavior. Concrete x86 policy. |
| Guest serialization | High-bit pointer, four-byte pointer field with adjacent sentinels, pointer overflow, signed value, pseudo-handle, 64-bit scalar | Correct field width, extension, rejection and untouched neighboring bytes. ABI adapter. |
| Backing and aliases | Native address above 4 GiB; aliases with different permissions/phases; decommit/recommit; failed transaction and VA reuse | Same guest semantics independent of native placement, explicit zeroing and no stale authority. Existing MEM gates plus future profile. |
| Artifact/providers | Machine/format mismatch, ABI mismatch, old version, wrong callback convention and guest-width-incompatible provider | Deterministic admission rejection before guest effects; no fallback to a mismatching contract. Second-guest admission. |
| Stacks/execution | Return corruption, narrow return slot, saved origins, nested callback fault, terminal-result propagation, dynamic bounds | Correct protected extent, ownership/cleanup and committed-effect prefix at the supported observation points. MEM.3 then second guest. |
| Concurrent events | Width/alignment/overlap, atomics, stack bytes plus metadata, revocation with in-flight access | Qualified guest histories and lifetimes, not merely a serialized functional result. Future CONC gates. |

## 13. Evidence, limitations and references

The conclusion is based on source inspection, accepted contracts, arithmetic examples and primary references. No Windows x86 executable, new native backend, performance experiment or substantial harness was built. Existing test sources provide inspection anchors only. Hosted CI for this documentation PR checks repository regression behavior; it cannot establish x86 compatibility.

Exact x86 address exclusions, full-limit crossing outcomes, guest structures, provider ABI compatibility and resumable machine state remain unqualified. The nominal Windows address-space configurations inform policy separation without selecting WOW64 or emulating a Windows kernel. No unsupported mode is enabled.

### Documentation verification

- Local link/anchor and table checks passed for all three changed documents: 465 local targets/definitions. The scratch checker rejected planted missing-file, missing-anchor and undefined-reference controls.
- All 13 requested report sections, eight D-A decisions and 22 inventory entries were checked; the eight arithmetic/representation examples were checked independently with integer calculations.
- Independent reviews covered memory contracts, execution/artifact/provider boundaries, and primary-reference claims. Corrections included partial NT_TIB/GS support, primary-thread-only TLS, deferred generic guard delivery, and preserving EXEC/RTP proposal status.
- `git diff --check` and the staged text-only scope review passed. No production source, build, fixture, test or ABI file changed.
- `make format-check` was attempted locally and could not start because `cmake` is absent. `make lint` was attempted and stopped at the missing provisioned lint toolchain. Neither is reported as a local pass. Native CTest and sanitizers were not run locally in this unprovisioned Linux environment.
- The PR validation record reports hosted CI against the exact final head. Existing hosted native/reference checks are regression evidence for this documentation change, not x86 qualification.

### Memory and Resource Safety

The process/core remains the address-space owner. Backing owners retain native storage; views and scoped accesses borrow it; providers own their semantic state and use the same access authority. The report's findings preserve non-wrapping bounds, native-pointer separation, alias identity, transaction rollback and retirement after outstanding use. Stack metadata remains owned with the stack incarnation and must protect aliases. This documentation change acquires or transfers no production memory, changes no lifetime or permission, and adds no sanitizer workload; implementation and sanitizer evidence remain the named MEM/EXEC/CONC gates.

### Repository evidence

| Key | Audited source or contract and relevant symbols |
| --- | --- |
| S1 | [Guest range][S1]: `GuestAddress`, `GuestRange::fromOffset`, `contains`, `overlaps`. |
| S2 | [Registration][S2]: `validImage`, `publishImage`, `findGuestAllocation`; [instance records](../../runtime/src/core/instance.h): `Reservation`, `HeapBlock`; [heap](../../runtime/src/core/heap.cpp): allocation/retirement. |
| S3 | [Win32 VM constants][S3]; [VirtualProtect](../../runtime/src/compat/win32/virtual_protect.cpp) and [VirtualQuery](../../runtime/src/compat/win32/virtual_query.cpp): API validation and guest query layout. |
| S4 | [Address facts][S4] and [declarations](../../compiler/src/lift/address_fact.h): `AddressFact::addOffsets`, `plus`, `times`, `masked`, `StackSpills`. |
| S5 | [Memory lowering][S5], [operand model](../../compiler/src/lift/operands.cpp), [lifter](../../compiler/src/lift/lift.cpp), [image memory](../../compiler/src/lift/image_memory.cpp): address construction, native resolution, artifact emission and alignment checks. |
| S6 | [Process ABI][S6]: artifact versions 1–8, `forge_rt_execution`, stack constants, region/backing and import tables; [runtime ABI](../../runtime/include/forge/runtime.h): `forge_rt_stack`, image rows and tokens. |
| S7 | [Managed composition][S7], [process core](../../runtime/src/core/process.cpp), [process image](../../runtime/src/core/process_image.h), [Windows state](../../runtime/src/compat/process_state.h), [TIB mapping](../../runtime/src/compat/process_state.cpp), [process parameters](../../runtime/src/compat/win32/process_parameters.cpp): ownership, guest placement and pointer cells. |
| S8 | [PE parser][S8]: `ImageParser`, `ParsedImage` accessors; [image metadata](../../compiler/src/pe/image.h): `Module`, `importSlotWidth`; [artifact validation](../../runtime/src/core/process.cpp): `checkArtifact`; [entry admission](../../compiler/src/lift/executable.cpp). |
| S9 | [Execution context][S9], [return/callback lowering][S5], [call proofs](../../compiler/src/lift/call_flow.cpp): native context, register origins and frame geometry. |
| S10 | [Guest-memory access][S10]: `checkStack`, `preflight`, scalar resolution and checked copies; [runtime process tests](../../tests/unit/runtime_process.cpp), [memory tests](../../tests/unit/runtime_memory.cpp), [query tests](../../tests/unit/runtime_memory_query.cpp). |
| S11 | [Service catalogue][S11]: `win64::Value`, `width`, `Convention`, `ServiceBinding`; [service locations](../../compiler/src/lift/service_location.h), [typed buffers](../../runtime/include/forge/service_memory.h). |
| S12 | [Standard handles][S12], [startup information](../../runtime/src/compat/win32/startup_info.cpp), [CRT streams](../../runtime/src/compat/crt/standard_streams.h): width-specific opaque values and layouts. |
| S13 | [Dynamic TLS][S13] and [instance records](../../runtime/src/core/instance.h): process slot ownership and per-thread value storage. |
| Contracts | [Design guide][D], [program architecture][G], [runtime architecture][T], [guest memory architecture][M], [runtime providers][R], [EXEC.1][E1], [EXEC.2a][E2], [CONC.1][C]. |
| MEM.1b | [Region-cache measurements][B1], [backing-storage measurements][B2], and [MEM.1b.3 reconciliation][M]. Evidence applies only to the recorded revisions and experiments. |

### Primary references

Primary references were consulted on December 6, 2026. Microsoft pages are living documentation; Intel links pin revision 093 (September 2026). The LLVM reference describes IR contracts, not a new qualification of Forge's pinned LLVM 23.1.5.

| Key | Reference and use |
| --- | --- |
| P1 | [Microsoft PE/COFF][P1]: machine types, optional-header magic and widths, import address tables, relocations and large-address-aware characteristic. |
| P2 | [Microsoft memory/address-space limits][P2]: nominal x86 capacities by OS configuration and executable characteristic. |
| P3 | [Microsoft SYSTEM_INFO][P3]: minimum/maximum application address, page size and allocation granularity as distinct reported properties. |
| P4 | [Microsoft virtual address space][P4]: default split, 4GT and adjustable user partition. |
| P5 | [Intel SDM Vol. 1, order 253665-093US][P5], §§3.3.7, 3.6 and 3.7.5: address calculation, mode, override, truncation and extension. |
| P6 | [Intel SDM Vol. 3A, order 253668-093US][P6], §§6.3–6.3.1, printed pp. 6-4–6-5: limit checks and the full-limit implementation-specific case. |
| P7 | [LLVM Language Reference][P7], Data Layout, `getelementptr`, `inttoptr`, `zext`, `trunc`, `add`: native pointer/index layout and integer/poison obligations. |
| P8 | [Microsoft argument passing and naming conventions][P8]: x86 convention-dependent argument, return and cleanup rules. |
| P9 | [Microsoft x64 calling convention][P9]: register arguments, shadow space and alignment. |
| P10 | [Microsoft Windows data types][P10]: fixed-width versus pointer-sized signed/unsigned values and handles. |

[M]: ../guest-memory-architecture.md
[D]: ../design-guide.md
[G]: ../program-architecture.md
[T]: ../runtime-architecture.md
[R]: ../runtime-provider-architecture.md
[E1]: guest-execution-state-research.md
[E2]: managed-fault-effect-qualification.md
[C]: concurrent-guest-execution-research.md
[B1]: region-cache-measurements.md
[B2]: backing-storage-measurements.md
[S1]: ../../runtime/include/forge/guest_range.h
[S2]: ../../runtime/src/core/registration.cpp
[S3]: ../../runtime/src/compat/win32/virtual_memory.h
[S4]: ../../compiler/src/lift/address_fact.cpp
[S5]: ../../compiler/src/lift/memory.cpp
[S6]: ../../runtime/include/forge/process.h
[S7]: ../../runtime/src/managed_process.cpp
[S8]: ../../compiler/src/pe/pe.cpp
[S9]: ../../compiler/src/lift/execution_context.cpp
[S10]: ../../runtime/src/core/guest_memory.cpp
[S11]: ../../runtime/include/forge/service_signature.h
[S12]: ../../runtime/src/compat/win32/standard_handles.cpp
[S13]: ../../runtime/src/compat/win32/dynamic_tls.cpp
[P1]: https://learn.microsoft.com/en-us/windows/win32/debug/pe-format
[P2]: https://learn.microsoft.com/en-us/windows/win32/memory/memory-limits-for-windows-releases
[P3]: https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/ns-sysinfoapi-system_info
[P4]: https://learn.microsoft.com/en-us/windows/win32/memory/virtual-address-space
[P5]: https://cdrdv2-public.intel.com/929351/253665-093-sdm-vol-1.pdf
[P6]: https://cdrdv2-public.intel.com/929359/253668-093-sdm-vol-3a.pdf
[P7]: https://llvm.org/docs/LangRef.html
[P8]: https://learn.microsoft.com/en-us/cpp/cpp/argument-passing-and-naming-conventions?view=msvc-170
[P9]: https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention?view=msvc-170
[P10]: https://learn.microsoft.com/en-us/windows/win32/winprog/windows-data-types
