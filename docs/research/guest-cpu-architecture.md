# Guest CPU architecture and multi-ISA extensibility (CPU.0)

## 1. Executive summary

**Forge has reusable ownership and publication boundaries, but its current compiler
and execution ABI are a Windows x64 implementation, not an already portable CPU
framework.** The source audit supports retaining the process-owned memory core,
execution lifecycle, provenance, explicit admission and LLVM publication approach.
Adding another ISA would require a new semantic frontend and changes to shared
contracts that currently expose x64 state, PE recovery facts and Windows calling
rules. This is a bounded architectural assessment; it neither demonstrates another
target nor establishes the cost of supporting one. [F-DESIGN] [F-LIFT-API]
[F-PROCESS] [F-MEM]

The immediate recommendation is to protect the boundaries of work already under
way. Keep machine arithmetic separate from memory-range validation; keep stack
resource ownership separate from machine return and calling geometry; keep
architectural state separate from compiler temporaries and native registers; and
require a guest capability promise to agree with admitted instructions and state.
These are responsibilities to preserve, not a request for a class, plugin interface
or virtual call at every boundary.

The source evidence does **not** justify a universal instruction representation,
general CPU plugin API, complete context format or additional host backend now.
Retain direct ISA-specific LLVM lowering as the existing implementation while
CPU.2/CPU.3 establish requirements that could justify shared semantic helpers or an
additional representation. The comparison in sections 5–6 evaluates those options;
it does not settle their future selection.

The largest qualifications are these:

- The current execution record carries x64 registers and flags. It is not a
  complete architectural snapshot or a resumption token. EXEC retains the sole
  authority for execution state and transitions. MEM.3 guard growth already needs
  bounded CPU.2/EXEC retry qualification; it does not require general instruction
  restart or execution resumption. [F-PROCESS] [F-EXEC] [F-EXEC2] [F-MEM]
- Common checked memory access still knows x64 outer-return and callback-frame
  geometry. Preserve its current safety checks, and separate the source of that
  geometry when MEM.3 implements dynamic stacks. [F-GUEST-MEMORY] [F-ARCH]
- Recovery is tied to PE evidence, x86 instruction forms and Windows ABI proofs.
  A second ISA and a second platform need different changes; REC.1 must preserve
  provenance and admission when it relaxes function-boundary assumptions.
  [F-LIFT-API] [F-RECOVERY] [F-PROGRAM]
- A common byte-address authority does not supply arbitrary CPU memory ordering,
  atomicity, endianness, instruction-fetch visibility or partial-fault semantics.
  CPU.4 has a current single-execution consumer: accepted MEM-Q11 crossing scalar
  loads in MEM.2b need applicable CPU.3/CPU.4 evidence. Crossing stores, RMW and
  atomics retain their restrictions. Broader observers remain MEM/CONC work; no
  second memory manager is proposed. [F-MEM-Q11] [F-MEM] [F-CONC]
- Existing instruction and executable tests provide useful infrastructure but
  not exhaustive architectural-state certification. Proposed CPU-D9 makes
  applicable CPU.3 qualification a prerequisite for each newly supported
  instruction form. Existing tests may satisfy that obligation when they observe
  the required semantics; a universal certification framework is not a prerequisite.
  [F-DESIGN] [F-NATIVE-TEST] [F-DIFF]

**Implementation target remains Windows x64 → macOS ARM64.** Continue the accepted
MEM sequence and bounded EXEC, RTP and IO work. CPU.1 is a gate on capability
advertisement, CPU.2 on new state/transition and bounded retry promises, CPU.3 on
new instruction admission, CPU.4 on expanded memory-event semantics, and CPU.5 on
an actual expansion decision. These CPU gates remain proposals for maintainer
acceptance; accepted MEM/EXEC obligations already apply. None is a global freeze.

## 2. Baseline, methodology and status

The audited `main` is
[`e8af5f58163481a0e310280f3bc47aab4fec3eea`](https://github.com/RecastIR/forge/commit/e8af5f58163481a0e310280f3bc47aab4fec3eea),
fetched December 7, 2026 (America/New_York). It contains COMP.1/COMP.1a, ARCH.1,
MEM.2a.1 and MEM.2a.2, EXEC.1/EXEC.2a, CONC.1 and the RTP.3 architecture and
RTP.4a.0 reference qualification. Relative links aid navigation; the reference
definitions and [source inventory](guest-cpu-architecture-sources.json) identify
the exact inspected versions.

**CPU.0a follow-up:** the correction starts from PR #62 at
`a567d21bdcd610a921e4fcf5ab17480eb1ca1616` and reconciles the MEM.3 retry,
MEM-Q11 crossing-load and CPU.3 admission requirements below. All added source
claims use the original audited revision and inventory identities. No newer
implementation baseline, upstream revision or execution evidence is substituted.

| Input | Status used by this audit |
| --- | --- |
| MEM | Allocation identity/ownership and explicit backing/views (.2a.1/.2) are implemented. Later page-state/transaction stages, sparse VM and dynamic stacks remain named targets. Source and the current MEM status take precedence over older reports' status summaries. [F-MEM] |
| EXEC | Existing managed invocation/terminal behavior is implemented. EXEC.2a accepted selected fault/effect, callback/cleanup and MEM requirements from EXEC.1. The larger selective-materialization and resumable-state proposals are not silently adopted. [F-EXEC] [F-EXEC2] |
| CONC | MEM incorporated bounded observer, revocation and memory-event requirements. CONC's broader mechanisms remain proposals; general concurrent execution of guest threads in one process is not enabled. [F-MEM] [F-CONC] |
| RTP | Preserve the accepted direction and the distinction between accepted inputs and proposed composition decisions. The provider-pair reference fixture is evidence about its recorded references, not executed Forge multi-image support. [F-RTP] [F-RTP-REF] |
| ARCH.1 | A historical Windows x86 readiness assessment and proposed clarifications. Re-audit relevant source at this baseline; do not repeat its earlier statement that MEM.2a is wholly unimplemented. [F-ARCH] |
| COMP.1a | Merged research, including proposed CPU-I1–I7 and bounded CPU.1. No CPU-query implementation or universal feature profile was adopted by merging it. [F-COMP] |
| IO.1a | Open draft PR #61, inspected at `80fda348d65009ccc80e17779408183e2ecdd51e`. Its resource model and decisions remain proposed. Its audited production baseline `9f19919e39b1c236339aaa8182a42477f34cd2a6` has identical `compiler`, `runtime`, `tests`, `cmake`, workflow and root CMake paths to this CPU.0 baseline. Identity equality is not requalification. [F-IO] |

This is a **source investigation**, not an execution experiment. It traces
declarations, owners, callers, lowering, admission and tests; distinguishes the
semantics of the supported profile from future requirements; compares selected
primary upstream sources; and applies eight architectural thought experiments.
There is no new translated application, benchmark, reference capture or second
guest implementation. File hashes identify inspected material, not proof that
every path in a file is correct. [F-EVIDENCE]

| Evidence label | Meaning |
| --- | --- |
| **Implemented** | Visible in source at the pinned Forge baseline. Test presence is not a fresh passing run. |
| **Accepted contract** | Explicitly adopted by the owning architecture document; implementation may remain pending. |
| **Proposed** | This report's recommendation, or an upstream research recommendation retaining its original status. |
| **Inferred reuse** | Reasoning from interfaces and responsibilities; not demonstrated by another target. |
| **Unresolved** | A named profile, measurement, experiment or reference is missing. |

Upstream comparison selects relevant mechanisms, not complete project audits or
correctness rankings. Daisy stays at
`886245e9339aed815387677f688b4e1a5dc1ec1a`; its COMP findings and historical
certification reports retain their original provenance and limitations. No upstream
implementation, generated output, tests or binaries are incorporated.

## 3. Dimensions and legitimate dependencies

“Multi-guest” here means a future portfolio of admitted guest configurations. It
does not require mixed ISAs inside one guest process, multiple simultaneous guest
threads, full-system emulation or console-device support. Separate process
occurrences retain separate execution and address-space authority; a future
mixed-ISA process would require an additional, explicit composition contract.

| Dimension | Current assumption | Boundary that must own a future variation |
| --- | --- | --- |
| Guest ISA and execution mode | x86-64 decoding and selected instruction forms | Decoder, semantics, address calculation, control effects and state schema |
| Guest platform | Windows user-process behavior | Loader policy, system services, TLS/context interpretation, errors and lifecycle |
| Guest ABI | The supported Windows x64 subset | Argument/result locations, preservation, stack geometry and guest data layout |
| Executable format | AMD64 PE32+ | Input metadata, relocations, import/export identity, entry and unwind evidence |
| Host ISA | ARM64 | Native instruction selection, context C layout, helper implementation and memory-event lowering |
| Host platform | macOS | Native ABI/toolchain, object/link format, packaging, descriptors, waits, faults and storage mechanisms |
| Extensions and enablement | No implemented optional-feature query contract | ISA requirements plus process/thread policy and admitted state obligations |
| Memory profile | Current x64 subset under the managed-memory contract | CPU events composed with platform address policy, shared authority and host realization |

These dimensions are not an unconstrained Cartesian product. An ABI chooses an
ISA/mode and data representation; platform loaders constrain executable formats;
extensions can require additional state and enablement; a native object and its
runtime archive must agree on host ABI and layout. PE32+ alone is not an ISA,
and a 64-bit address carrier does not define guest pointer width. Windows ARM64's
documented calling and platform rules are not the Windows x64 rules with renamed
registers. [F-ARCH] [F-CATALOGUE] [P-MS-ARM]

Likewise, selecting an LLVM output triple does not select a guest CPU model or
make existing ABI adapters, linker arguments, native observations and memory
semantics portable. [F-NATIVE-OUTPUT] [F-COMP]

## 4. Current CPU architecture inventory

### 4.1. Decoding, representations and admission

| Area | Implemented fact | Boundary and consequence |
| --- | --- | --- |
| Decoder | `RecoveredFunctionGroup::Decoder` registers X86, selects `x86_64-pc-windows-msvc`, and creates a `generic` MC subtarget with no feature string | Correct current restriction. A different decoder does not supply semantics, state, proofs or ABI rules. [F-RECOVERY] |
| Instruction representation | `Step` retains `MCInst`, opcode name, source bytes, RVA/next RVA and x86 proof annotations; helpers recognize specific x86 call, jump, STOSQ and CMPXCHG forms | Rightful ISA-local coupling. Shared consumers may use validated extents, provenance and effects without interpreting every MC operand. [F-CFG-H] |
| Length, prefixes and alignment | `decodeStep` checks full decoding within available bytes, combines LOCK only for the qualified form, and independently validates prefixes/NOP spellings | Variable-length x86 validity is not a common decoder contract. A fixed-length ISA supplies its own alignment/encoding checks; extent/overlap accounting is reusable. [F-CFG] |
| Register views | Sixteen GPR indices, aliases with widths/bit offsets, high-byte aliases, merged narrow writes and zero-extending 32-bit writes | The current view is x86-specific. Share bit primitives only after matching their contract, not x86 register numbering or alias rules. [F-OPERANDS] [F-LIFT-VALUES] |
| Addressing and immediates | Five MC operands encode base/scale/index/displacement/segment; scales and RIP-relative signed displacement are checked; integer constants use the selected width | ISA/mode owns scaling, extension and address calculation. PE RVA width and native pointer width do not select these rules. [F-OPERANDS] |
| Architecture/platform coupling | One admitted GS-relative MOV pattern supplies Windows NT_TIB.Self through `forge_rt_primary_teb` | A real seam before Linux x86 reuse: ISA address semantics and Windows environment selection are composed inline. Preserve the exact admitted pattern now. [F-GS] [F-OPERANDS] |
| Decode versus admission | Reserved `0F 1F /1–/7` spellings can decode as NOP but Forge rejects them | Retain independent semantic admission. Decoder recognition is not an instruction-support or feature-certification claim. [F-CFG] |

The model is more than an x86 subset expressed in neutral containers: register,
operand, flag and proof semantics inherently use x86 concepts. That is appropriate
within the frontend. A new ISA should supply its own meaning rather than encode
PowerPC condition banks or AArch64 register roles as x86 operands. LLVM `MCInst`
being usable by many targets does not make its target-dependent operand meanings
interchangeable. [F-CFG-H] [F-CALL-FLOW] [F-OPERANDS]

### 4.2. Instruction semantics, effects and LLVM lowering

The route is decoded instructions → typed x86 integer/operand descriptions and
proofs → LLVM IR. `Translator::lower` admits selected atomic, repeated-store,
direction-flag, stack, NOP, integer and register-producing operations; unhandled
forms reject. Direct lowering already contains semantic helpers. It does not mean
one unstructured opcode switch or the absence of an intermediate description.
[F-INTEGER-H] [F-INTEGER] [F-LIFT-DISPATCH]

| Concern | Source observation | Qualification implication |
| --- | --- | --- |
| Arithmetic/overflow | Audited ADD/SUB use ordinary integer operations without added no-wrap promises; carry/overflow/other flags are calculated separately; signed multiply uses `smul_with_overflow` | Useful wrapping-arithmetic mechanisms, not a proof every emitted operation is free of LLVM UB. [F-INTEGER] |
| Shifts and undefined flags | Values widen for shifts, x86 counts and the last-bit distance are masked; unavailable flags remain explicit in proof masks | Preserve ISA shift semantics separately from LLVM shift validity; do not equate an unavailable guest bit with LLVM poison. [F-INTEGER] [F-LIFT-VALUES] |
| Aliases and origins | Narrow writes merge; 32-bit writes zero-extend; value/origin information uses separate slots | CPU values, initialization proof and preserved-byte origin are different facts. [F-LIFT-VALUES] |
| Conditions/predication | Admitted register CMOV uses `select`; SETcc/Jcc consume proved flags | This does not qualify a conditional memory access, predicated side effect or suppressed fault in another ISA. [F-LIFT-DISPATCH] |
| Memory effects | Checks/resolution precede native accesses; ordinary operations and atomic forms take distinct paths | A non-atomic read/modify/write must not be promoted to a LOCK operation. Event semantics remain the CPU/MEM composition below. [F-LOWER-MEMORY] |
| Partial completion | REP STOSQ commits a qword and then progress before the next iteration | Correctness claims are instruction-specific; do not generalize to all repeated/vector operations or resumability. [F-LIFT-STACK-REP] [F-EXEC2] |
| Exceptions/traps | Managed failure is a tagged return; some legacy guards emit `llvm.trap`; unsupported instructions reject | Neither is a general guest exception dispatcher. [F-CHECKS] [F-LIFT-DISPATCH] |
| FP/vector/control state | No general lowering/state model is established for x87, XMM/YMM, FP environment or architectural control state | Intentional unsupported scope. A future operation must specify rounding, status, exceptions, lane effects and transition ownership. [F-PROCESS] [F-CATALOGUE] |

The translator rejects unproved flag consumers through `require` and unproved
register consumers through `readSaved`/`read`; compiler absence is not emitted as
an arbitrary successful architectural answer.
The context initializer also freezes poison for opaque incoming preserved values,
with origin/definedness checks controlling their permitted use. That narrow
implementation mechanism does not choose the behavior of an architecture-defined
“undefined” result. [F-LIFT-VALUES] [F-CONTEXT]

CPU.3 should audit divide faults/overflow, shifts, pointer/GEP validity,
`nsw`/`nuw`/`inbounds`/`noundef` promises, undef/poison/freeze, FP environment and
observable memory ordering for each new admitted form. LLVM verification checks
IR structural validity; a well-formed module can still implement the wrong guest
semantics. The LLVM comparison uses Forge's pinned 23.1.5 release, not changing
upstream documentation. [F-VERIFY] [P-LLVM-UB] [P-LLVM-LANGREF]

### 4.3. Architectural state and execution boundaries

| State or boundary | Current representation/owner | Architectural consequence |
| --- | --- | --- |
| Process lifetime | A managed occurrence owns Windows state and `ProcessImage`; that image owns execution context, core instance, stack/backing storage and current protection state | Keep one occurrence and one memory authority. CPU state does not require a separate process owner. [F-PROCESS-IMAGE] [F-MANAGED] |
| GPR/SP/flags | `forge_rt_execution` holds 16 64-bit registers, origin words, six flag slots, DF and RCX/RDX entry seeds; `ContextLayout` mirrors the C layout | A current x64 native boundary, not a universal CPU state schema. Bind/version before admitting another profile. [F-PROCESS] [F-CONTEXT] |
| Temporary values | LLVM values and selected `storeFlags` operations coexist with persistent slots; failure edges do not universally flush flags | A slot array is not continuously coherent architectural state. Materialization belongs at specified observation points. [F-CONTEXT] [F-CHECKS] [F-LIFT-FLAGS] |
| PC and continuation | No persistent RIP field; instruction RVAs, generated flow and validated guest return addresses carry control identity | A diagnostic site need not impose a running PC variable. Adding a PC field alone cannot establish resumption. [F-PROCESS] [F-CFG-H] [F-LOWER-MEMORY] |
| Call activation | Fixed stack bytes/marks are process-owned; generated activation checks hold expected RSP/return and preserved origins | Resource lifetime can remain shared; machine return geometry and ABI preservation are specialized. [F-PROCESS-IMAGE] [F-CONTEXT-H] |
| Thread/routing | Core thread tokens and invocation/parent records own logical identity; native `thread_local` routing supports synchronous callbacks borrowing the current invocation | A guest thread is not a host thread or a set of currently allocated native registers. [F-INSTANCE] [F-REGISTRATION] |
| Segment/TLS environment | Partial NT_TIB mapping and primary-thread dynamic TLS exist; GS lowering selects a checked Windows helper | Distinguish actual limited support from general segmentation/TLS. Platform layout is separate from ISA segment-address semantics. [F-GS] [F-TLS-STATE] [F-PARAMETERS] |
| FP/vector/control/enablement | Complete state and a guest feature-enable model are absent from the execution ABI | Missing support is a restriction. Host FP control/status cannot silently become guest architectural state when support is added. [F-PROCESS] [F-COMP] |

The managed run exclusion is **per process**. `forge_rt_process_run` holds that
process's admission lock, releases it while executing, and rejects run/close while
RUNNING. The existing isolation test keeps one process running on a native thread
while running another independently owned process. A separate short claim lock
protects backing publication; it is not a global guest scheduler. These are source
and test-assertion observations, not a fresh run here. They do not admit multiple
guest threads sharing an address space. [F-MANAGED] [F-PROCESS-TEST]
[F-ADDRESS-SPACE-IMPL]

Ordinary guest calls may clobber ABI-volatile state; an invisible implementation
transition may not discard state the guest instruction stream still needs. A
suspension/context-edit boundary needs an explicitly complete admitted context.
Memory-only quiescence may retain a live native continuation under EXEC's stated
constraints; exception dispatch, stack switching or abandoning native frames needs
additional state, effect-phase, cleanup and continuation rules. CPU.2 refines
those existing distinctions, not a second state machine. [F-EXEC] [F-MEM]

**Terminal fault behavior is not restart behavior.** REP progress survives a later
fault. PUSH and LEAVE can change the working RSP before a checked memory operation,
and stack metadata may change before the final byte store. Those observations
explain why an interrupted implementation point is not a restart snapshot; they
do not establish a defect under the current terminal-only contract. A retained
faulted process cannot simply rerun. MEM.2b's access-site diagnostics must retain
their existing owner and compatible ABI evolution. [F-LIFT-STACK-REP]
[F-LOWER-MEMORY] [F-CHECKS] [F-MANAGED] [F-EXEC2] [F-MEM]

#### MEM.3 guard-growth retry consumer

The accepted memory contract already requires an internal guard-growth retry to
qualify its own effect boundary and progress without replaying committed stores.
It does not make a terminal diagnostic into continuation authority. CPU.2 must
preserve the following distinctions when specifying this bounded consumer.
[F-MEM] [F-EXEC] [F-EXEC2]

| Operation | Required semantics and qualification boundary |
| --- | --- |
| Terminal fault | End execution with the promised diagnostic and effect observations. The current terminal result grants no retry or resumption authority. |
| Internal memory-event retry | Retry only the pending, uncommitted event after revalidation; preserve earlier committed effects and required progress. Sufficient values may remain in the same qualified live native activation. |
| Instruction restart | Re-enter an instruction from an explicitly qualified architectural state and instruction-specific progress/phase. Current working slots or a terminal fault record do not supply that guarantee. |
| Execution resumption | Continue from the state and continuation qualified for the selected boundary, with valid execution authority and cleanup obligations. A bounded internal retry does not establish arbitrary suspension, context editing or resumption. |

Source sequences identify what MEM.3 must qualify; they are not retry experiments.
The current terminal-only contract permits working state that is not an
architectural restart snapshot. EXEC.2a's retained terminal observations explicitly
exclude safe retry and general state capture. [F-EXEC] [F-EXEC2]

| Consumer/effect | Evidence at the audited revision | Qualification required before enabling the retry |
| --- | --- | --- |
| `PUSH` | Decrements working RSP before the checked store. [F-LIFT-STACK-REP] | Retain the pending address, operand and origins across growth; retry the store without subtracting from RSP again or repeating a completed effect. |
| `LEAVE` | Assigns RBP to working RSP before the saved-value load; increments RSP and restores RBP/origins after that load. [F-LIFT-STACK-REP] | Identify the pending load and prepared state; perform the saved-value, RSP and RBP/origin effects exactly once. Any actual instruction restart needs separately qualified pre-state/phase. |
| `REP STOSQ` and future repeated forms | Each checked qword store precedes the RDI/RCX progress update; zero count bypasses the memory event. [F-LIFT-STACK-REP] | Keep completed iterations and the pending event's destination/count, direction, source and origins as needed. Qualify progress publication and zero-count behavior; never replay the original count or infer support for another repeated form. |
| Stack bytes and safety metadata | Stack stores perform checked mark/origin updates before the final data store. The checked refusal edges on that path precede the mark writes. [F-LOWER-MEMORY] | Qualify a coherent boundary for bytes, origins, protected returns and architectural progress. An added transition between host operations needs explicit completion/rollback rules; source order is not evidence of an existing partial-metadata fault. |
| Guard growth and access authority | Accepted MEM.3 owns authoritative stack growth/bounds and safety state; mutation ends affected pointer/proof scopes. [F-MEM] [F-EXEC] | Preserve guest address, required values, instruction/phase and stack/target identity; end obsolete native pointers/proofs before growth, then re-resolve permissions, bounds and applicable safety checks. Retained storage or a reused VA alone grants no authority. Growth failure follows the selected terminal/unsupported contract. |

The retry record need contain only what this pending event and its continuation
require; constants, compiler proofs and live values can suffice within their
qualified lifetime. No complete register context or new public progress ABI is
required merely to retry an internal access. Baseline/O2 probes must establish
no duplicate register, byte, metadata or progress effects at the selected phases;
those probes remain outstanding. This gate applies before guard-growth retries
are enabled, without blocking unrelated MEM.3 ownership, geometry or metadata
work. [F-EXEC] [F-EXEC2] [F-MEM]

### 4.4. Control flow, code recovery and executable admission

Current analysis uses PE AMD64 runtime-function and unwind evidence, validates
stable source metadata and produces eligible function ranges. Root recovery
requires an exact eligible function start. Additional inferred leaves require a
source-evidenced target, valid non-overlapping bytes and restrictions on stack,
preserved registers and nested calls. The inferred-leaf policy is bounded evidence,
not a general proof that every byte interval is a source-language function.
[F-ANALYSIS-H] [F-ANALYSIS] [F-RECOVERY] [F-LEAF]

CFG discovery preserves decoded extents and validated edges for admitted direct
branches, calls, tails, register targets and bounded tables. It checks function
bounds and instruction interiors; unknown/far forms reject. Table entries retain
their ordering and duplicate edges. Lowering dispatches on actual **guest** target
addresses with an explicit failure default. Native function-pointer identity is
not substituted for guest code identity. Cyclic cross-function tail transfer is
currently rejected; admitted tails use the existing frame and native `musttail`.
[F-CFG] [F-CFG-H] [F-RECOVERY] [F-LIFT-TRANSFERS]

| Recovery mechanism | Ownership |
| --- | --- |
| Instruction boundaries, branch encoding, call/return machine effects | ISA/mode |
| Entry, sections, relocations, imports/exports | Executable format plus loader policy |
| AMD64 unwind-based extents and leaf admissibility | Format + ISA + ABI evidence policy |
| Stack alignment, home space and preservation proofs | Guest ABI |
| Services, initializers, callbacks and exception-handler meaning | Platform/provider + ABI + EXEC |
| Reachability, deterministic worklists, overlap indices, evidence retention, explicit unknown outcomes | Reusable algorithmic patterns; their current x86 effect objects still need specialization |
| Guest code identity, admitted continuations and mutation invalidation | Recovery/CPU + MEM/EXEC/RTP composition |

The nominally broad `LiftRequest`/`ExecutableReadiness` surface exposes
`WindowsX64I64Pair`, `PeEntry`, x86 branch proofs, PE TLS and `CSpecificHandler`.
The public register/flag effect structures are also concretely x86. This is a
future shared-boundary leak, not evidence that a 32-bit PE RVA truncates a 64-bit
guest VA. Isolate actual consumers before another format/platform is admitted;
renaming the existing types “generic” would not establish reuse. [F-LIFT-API]
[F-CALL-FLOW]

The current function-oriented model limits even same-ISA Linux input because its
trusted boundaries and call proofs come from Windows PE evidence. Other ISAs add
different control state and call/return effects. A function-oriented **native
output** could remain suitable; source function identity, recovered block identity
and LLVM function packaging should be assessed separately. Daisy supplies a
comparative block-recovery example, not a reason to weaken Forge admission.
[F-PROGRAM] [F-COMP]

REC.1 needs image/module plus guest-address/mode identity, source-backed block
entry, instruction-boundary validity, resolved/unresolved edge contracts, state
and continuation visibility, mutation invalidation, bounded budgets and independent
negative cases. It must preserve callback/exception admission and effects rather
than introduce arbitrary target execution to overcome a missing proof.

### 4.5. CPU memory semantics and the accepted memory architecture

| Concern | Current source/contract | CPU.0 consequence |
| --- | --- | --- |
| Address width/canonicality | `GuestAddress` is a 64-bit carrier; `GuestRange` checks non-wrapping extents, including a last byte at `UINT64_MAX`; x64 effective addresses use i64 arithmetic | ISA/mode owns truncation, extension, segments and canonicality. Platform owns its admitted user envelope; core owns non-wrapping extent validation. Representation alone proves none of the others. [F-RANGE] [F-GS] [F-ARCH] |
| Byte ownership/aliasing | Allocations, backings and views have explicit identities; distinct borrowed backing IDs may still describe overlapping native bytes | Keep common byte authority. Guest VA inequality or distinct backing IDs do not justify `noalias`. [F-ADDRESS-SPACE] [F-MEM] |
| Endianness | Scalar lowering uses target-layout integer loads/stores; typed service buffers explicitly require a little-endian host; IAT binding copies uint64 values; packed marks/fault-byte selection also depend on representation | Big-endian adaptation spans CPU value interpretation, ABI/loader serialization and execution metadata. Raw byte copies remain byte copies; a single `bswap` helper is insufficient. [F-LOWER-MEMORY] [F-SERVICE-MEMORY] [F-MANAGED] [F-CHECKS] |
| Alignment | Ordinary scalar loads/stores use alignment one; i64 atomic forms check native and guest alignment | Preserve host-legality checks unless the backing/view contract proves them redundant. Canonical backing does not establish universal congruence. [F-LOWER-MEMORY] [F-MEM] |
| Atomicity/ordering | Selected i64 XCHG/CMPXCHG lower to sequentially consistent atomics; ordinary accesses remain non-atomic; checked byte copies hold a lock while generated scalar resolution returns a pointer after unlocking | Authority resolution is not a complete memory-event contract. A runtime mutex does not coordinate every generated access. Qualify broadened observers with CONC.2a/CPU.4. [F-LOWER-MEMORY] [F-GUEST-MEMORY] [F-CONC] |
| Width and partial progress | Current scalar helpers admit at most eight bytes; an accessible scalar split across rows may report unsupported. Accepted MEM-Q11 changes crossing scalar loads through MEM.2b, while checked copies have a separate preflight/transfer contract | Preserve the accepted load expansion and qualify its exact event. Crossing stores/RMW/atomics and wider/vector forms do not inherit support from it. [F-GUEST-MEMORY] [F-MEM-Q11] [F-MEM] |
| Faults/exceptions | Current memory result gives address/access/reason; accepted MEM.2b attribution adds static site facts and dynamic refusal details | CPU supplies instruction/effect requirements; MEM/EXEC retain attribution and delivery ownership. A host fault is not automatically a guest fault. [F-PROCESS] [F-MEM] [F-EXEC2] |
| Instruction/data access and executable mutation | Admitted source bytes and compiled flow define execution; data permission does not implement guest instruction fetch; translated-code evidence is sealed under current rules | Cache visibility, code modification/invalidation and any future fetch semantics need a CPU/recovery/MEM contract. No JIT or cache-maintenance no-op policy is selected. [F-MEM] [F-PROGRAM] |
| Stack safety metadata | Common `checkStack` interprets an eight-byte outer return and Windows x64 callback-home geometry | Concrete architectural leakage to address within MEM.3 while preserving core ownership, alias safety and current checks. No per-byte polymorphism is required. [F-GUEST-MEMORY] [F-ARCH] |

The current interfaces are suitable for the admitted subset and its lifetime
discipline, but cannot be declared a universal CPU memory-event interface. CPU.4
must name required event widths, order, atomic/reservation behavior, fault
precedence/progress and instruction visibility for its chosen profile. The common
core can retain address/byte authority while a CPU-specialized path realizes those
events. Whether a proposed path is correct or fast requires experiments; neither
property follows from LLVM supporting the output ISA. [F-MEM] [F-CONC]

#### Accepted MEM-Q11 direction and bounded crossing-load qualification

[MEM-Q11][F-MEM-Q11] is an **accepted decision**, not a CPU.0 proposal to reopen.
The following target behavior remains distinct from the current single-segment
scalar resolver. MEM.2b owns the implementation and explicit boundary-test change.
[F-GUEST-MEMORY] [F-MEM]

| Access category | Accepted direction / qualification status |
| --- | --- |
| Fully accessible crossing scalar loads | Support through MEM.2b's checked general path; currently unsupported when the scalar cannot resolve in one segment. |
| Crossing scalar stores | Deferred pending instruction-specific evidence; existing restrictions remain. |
| Crossing RMW operations | Deferred pending instruction-specific effect/fault evidence; existing restrictions remain. |
| Crossing atomic operations | Deferred pending instruction-specific and applicable memory-event evidence; existing restrictions remain. |
| Wider/vector operations | Require their own applicable semantic and memory-event qualification; gathering scalar bytes does not establish their support. |

The accepted general-access, event, attribution and optimization contracts supply
the following bounded obligations for each MEM.2b crossing-load form. CPU.3 supplies
the applicable semantic evidence and CPU.4 the event requirements; neither track
needs to finish its entire research program first. [F-MEM] [F-EXEC]

| Obligation | Required evidence for the selected form/profile |
| --- | --- |
| Exact width and byte coverage | Cover exactly the architectural access extent, including boundaries between rows/backings and faulting extents; do not infer one native interval from adjacent guest ranges. |
| Guest address arithmetic | Preserve ISA/mode effective-address rules before normalized, non-wrapping extent validation. Native pointer arithmetic and the 64-bit carrier do not choose guest arithmetic. |
| Alignment | Preserve the selected instruction's guest alignment requirements and legal native access alignment; no universal host/guest congruence is assumed. |
| Fault attribution and precedence | Preserve instruction/access-site identity, requested width/intent, actual failure class and first failing byte with the applicable fault/refusal order. This does not promise general guest exception delivery. |
| Endianness and access extent | Assemble the x64 scalar in little-endian order. No convenient wider native load may read outside the architectural byte extent, even when surrounding backing is allocated. |
| Optimization | Qualify relevant baseline/O2 paths for defined values, register/flag effects, faults and order, partial effects and safety checks. Verify the crossing path actually executes. |
| Observers and authority | Preserve aliases, services/callbacks and all relevant observations under the admitted single-execution profile and valid proof/borrow scopes. Additional shared observers need separate CPU.4/CONC qualification. |

Composing several native reads is an implementation option, not proof of guest
instruction equivalence or atomicity. These bounded obligations implement the
accepted MEM-Q11 direction; they neither expand store/RMW/atomic support nor
require concurrent execution support before MEM.2b. [F-MEM] [F-CONC]

### 4.6. ABI, platform and runtime-provider integration

The current service bridge deliberately separates guest argument extraction from
native calls. `ServiceLocation` selects Windows register/stack positions;
`lowerService` extracts guest widths, adds explicit runtime/context outputs,
calls a fixed native C symbol and propagates the outcome. LLVM's host calling
convention and register allocation do not own the guest ABI. Retain this existing
boundary. [F-SERVICE-LOCATION] [F-LIFT-SERVICE]

The catalogue is explicitly `forge::win64`: `Word`, `Address` and `Handle` are
64-bit, and supported signatures/callbacks/variadic handling are bounded. Another
x86 ABI can potentially reuse arithmetic lowering, but must specialize argument
and result placement, preservation, stack alignment/home space/red zones, structure
layout, varargs, FP values and unwind/callback contracts. A catalogue type named
`Address` is not an architecture-independent serialization rule. [F-CATALOGUE]
[F-CALL-FLOW]

Windows service algorithms may be reusable across ISAs while their guest layout
adapters differ. Existing semantic startup state and the explicitly laid-out
`StartupInfo64` show that separation. Primary-thread TLS allocation state is
likewise different from the encoded TEB fields or guest pointer width. This is
inferred reuse, not a qualified second-ISA implementation. Linux syscalls and
thread/context behavior require their own platform contract; no general syscall,
guest trap-entry or unwinding mechanism was found in the inspected path.
[F-STARTUP-INFO] [F-PARAMETERS-H] [F-TLS-STATE] [F-GS] [F-LIFT-DISPATCH]

RTP already distinguishes the guest contract, provider implementation and mutable
state owner. Native services use the shared catalogue; guest exports derive their
ABI from admitted code. Reusing source algorithms does not qualify another guest
binary or its layout. Keep one owner for provider state/allocation families, and
do not infer compatibility from export spelling or native integer carriers.
[F-RTP] [F-ARCH]

Artifact versions 1–8 have a trusted matching entry and descriptor under the sole
x64 target; they are not self-describing multi-ISA containers. Before a second
guest profile is admitted, identify or unambiguously bind ISA/mode, guest ABI/layout,
platform policy and applicable capabilities, separately from host target and native
ABI compatibility. The concrete RTP/EXEC consumer owns any schema evolution; CPU.0
does not introduce unused version fields. [F-PROCESS] [F-RTP] [F-ARCH]

### 4.7. CPU identity, capabilities and additional modules

The current source search found no supported CPUID/XGETBV lowering, feature
policy, host-feature passthrough, or production catalogue entries for
`IsProcessorFeaturePresent`, `GetEnabledXStateFeatures`, `GetSystemInfo` and
`GetNativeSystemInfo`. Existing negative fixtures reject CPUID in recovered
leaves and initializer targets. The x86 decoder's `generic` setting and ARM64
native triple establish neither feature advertisement nor a guest identity
contract. This is an intentional supported-subset boundary; this audit establishes
no current false-advertisement defect. [F-CPU-NEGATIVE] [F-EXEC-CPU-NEGATIVE]
[F-CATALOGUE] [F-RECOVERY] [F-NATIVE-OUTPUT]

**Recommended ownership is composed, not a universal bitset.** ISA semantics own
feature/encoding requirements, state dependencies and architectural query
meaning. Guest platform policy owns its API views and permitted enablement
behavior. Artifact composition/admission binds their compatible requirements;
the existing process/thread owners hold whatever stable or mutable state the
chosen contract needs. Host detection may choose a native implementation while
preserving the guest promise. No concrete registry or profile object is selected.

CPU.1 retains all seven COMP.1a requirements:

| Invariant | CPU.0 architectural consequence |
| --- | --- |
| CPU-I1: guest semantics determine advertisement | Host instructions and decoder recognition are insufficient. |
| CPU-I2: reporting mechanisms agree in meaning | ISA queries and Windows APIs are adapters to the same admitted policy, with their own scopes and encodings. |
| CPU-I3: advertisement includes instruction/state obligations | Inventory encoding forms, faults, flags, FP/vector state and transition obligations before claiming a feature. |
| CPU-I4: architecture and runtime expectations have distinct provenance | Pin ISA definitions separately from a particular CRT's dispatch assumptions. |
| CPU-I5: module admission preserves cached dispatch promises | Bind composition before execution; a future incompatible late module must not silently weaken an established promise. |
| CPU-I6: unsupported behavior never becomes invented success | Retain admission rejection or a specifically qualified guest fault. |
| CPU-I7: masking never replaces admission | Unconditional or differently probed unsupported instructions still need rejection. |

These remain proposed requirements for CPU.1 adoption. A stable process view is
a candidate, not a newly accepted implementation. Supported facilities, enabled
facilities and the state visible at a particular thread/transition must remain
distinct. Intel's XSAVE enumeration and XGETBV selector/fault rules illustrate
why a query cannot simply return a host-derived constant. Windows system-identity
queries also have emulation-specific documented meanings. [F-COMP]
[P-INTEL-STATE] [P-INTEL-XGETBV] [P-MS-SYSTEM]

CPU.1 must choose whether its first promise covers one closed AOT artifact or a
larger reusable guest profile. The former can qualify bounded reachable uses;
it must not claim complete instruction-family support. Additional modules,
callbacks, dynamic loading and context APIs enlarge that obligation only when
admitted, with RTP/EXEC retaining their existing ownership.

### 4.8. Host architecture and native publication

`emitGroup` selects `arm64-apple-macosx11.0.0` and its LLVM data layout;
`ContextLayout` combines native pointers with fixed-width guest values. The
compiler links X86 disassembler components. These are concrete guest/host choices,
not an implemented configurable multi-target pipeline. [F-EMIT-TARGET]
[F-CONTEXT] [F-COMPILER-BUILD]

Native object emission invokes configured LLVM tools and validates ARM64 Mach-O
output. Native executable linking additionally gates on a macOS/aarch64 build,
uses `xcrun`, SDK/clang++ and `-arch arm64` with matching runtime/startup archives,
and validates a thin ARM64 Mach-O executable and macOS load commands. A native
x86-64 consumer must update those checks and archives as well
as the triple. Linux requires its own object/link/startup policy; other hosts also
need publication/filesystem and mechanism qualification. [F-NATIVE-OUTPUT]
[F-RUNTIME-BUILD]

Parts of the runtime use ordinary C++/POSIX mechanisms (`std::mutex`, native TLS,
atomic tokens and `Threads::Threads`); Darwin IO even has a non-Apple branch.
Those are reuse candidates, not evidence that a translated executable is portable.
Host-native context layout, calling signatures, atomic legality, storage lifetime,
signals and artifact publication still need target tests. Startup's native signal
policy is not guest exception dispatch. [F-INSTANCE] [F-TOKENS] [F-HOST-IO]
[F-HOST-WAIT] [F-STARTUP] [F-RUNTIME-BUILD]

LLVM supplies native instruction selection, object emission and register allocation
under valid IR/target contracts. Forge supplies the guest semantics, admissible
memory events, correct bridge/layout and native operating-system policy. A more
strongly ordered host does not recover guest-defined concurrent behavior lost to
LLVM non-atomic race semantics or permitted transformations. A racing LLVM load
can produce `undef` without being immediate UB itself; subsequent uses still
matter. [P-LLVM-LANGREF] [P-LLVM-ATOMICS] [F-MEM] [F-CONC]

## 5. Semantic representation alternatives

| Approach | Benefit supported by this audit | Cost and evidence required | Disposition |
| --- | --- | --- | --- |
| Direct ISA-specific LLVM lowering | Existing pipeline; concrete specialization; LLVM optimization and verification | Each ISA still owns register/effect/fault semantics and compatible proofs. Similar LLVM arithmetic does not imply identical guest behavior | Retain as the working baseline |
| Shared semantic helpers | Common bit construction, checked effects, provenance or graph mechanisms can be factored when contracts match | Current `IntegerSemantics` includes x86 flag/shift rules. Moving it to a neutral namespace would conceal coupling; demonstrate two matching consumers | Extract on demonstrated need |
| Additional semantic representation | Could serve multiple analyses, formal checks, instrumentation or declarative semantics | New semantic contract, lowering, provenance and effect model must be maintained and qualified. No CPU.0 experiment establishes a net benefit | Investigate in CPU.3/CPU.5 only with a concrete problem |
| Hybrid | Keep ISA-specific decode/state while sharing typed effects and selected helpers around LLVM | Prevent duplicated authoritative opcode semantics between effect summaries and emission; independent reference evidence remains necessary | Plausible incremental option, not selected architecture |

The threshold for another IR is evidence that current representations obstruct a
required consumer or produce substantial duplicated semantics that a bounded
prototype improves. The prototype must retain source identity, faults, partial
effects and observation rules and compare maintenance/translation/runtime costs.
Support for many ISAs in another project is not that evidence. [F-INTEGER-H]
[F-CALL-FLOW] [F-DESIGN]

## 6. Established architectures and applicability

### 6.1. Pinned baselines

| Project | Inspected revision or document identity | Evidence scope |
| --- | --- | --- |
| LLVM | `392dfff97d29b59d77e5cac6d4b6ef2585fe7117`, `llvmorg-23.1.5` | Code-generator, language-reference, concurrency and UB documentation, license; matches Forge's documented LLVM release family and pinned quality version |
| QEMU | `1774f2209b91274da1b83294a08ae1ab08995cd6` | TCG, helper/state, memory-operation and multithreading documentation; license |
| Valgrind / VEX | `3d58dd8a3837d567743adfa1bf355857bdf60960` from the official Sourceware Git repository | `libvex_ir.h`, `libvex.h`, `COPYING`; selected interfaces and explanatory comments |
| Remill | `66c488c9911fd9b368e4d0c9647d74239f8bba8b` | Architecture/intrinsic documents and license |
| FEX | `d5175328f1b4dc9120860084c9031c8498d6267a` | Frontend/IR documents, guest state, ARM64 JIT entry and ordered-memory emitters; license |
| Ghidra | `22a486da46cb5c5a5404e2264c3fbc6e0e36b76e` for notices; official SLEIGH manual updated 2023-10-31 and P-code reference updated 2026-01-16, accessed 2026-12-07 | Published language semantics and project provenance; no processor-description implementation audit |
| Daisy | `886245e9339aed815387677f688b4e1a5dc1ec1a` | Existing COMP.1/COMP.1a at Forge baseline `e8af5f58163481a0e310280f3bc47aab4fec3eea`; inherited source evidence, not a new Daisy run or a changed pin |

### 6.2. LLVM: reusable native generation does not define guest behavior

LLVM separates reusable code-generation algorithms from target descriptions;
`TargetMachine`, instruction/register descriptions and lowering rules select the
native target. `DataLayout` describes that target's pointer sizes, alignment,
structure layout and endianness. The host register allocator owns physical
register placement. These are compiler operations, not a requirement to dispatch
through an ISA interface in the generated program. [C-llvm-codegen]

The useful Forge boundary is therefore guest semantic construction followed by
LLVM native lowering. **Derived:** selecting a different LLVM target can reuse
native optimization/emission machinery, but cannot substitute for guest data
encoding, ABI adapters, fault behavior or host packaging. Preserve guest state
and addresses independently of the output module's layout.

LLVM's UB manual demonstrates that large shifts and overflow-marked arithmetic
can produce poison; branching on poison/undef can cause immediate UB. `freeze`
selects a stable arbitrary value, rather than recovering an architecture's
required result. **Derived:** a guest ISA specification must decide the operation
and defined-state mask before LLVM lowering; a new semantic IR would still owe
the same proof. [C-llvm-ub]

### 6.3. QEMU TCG: state, effects and specialization are separate contracts

TCG distinguishes host-sized pointer types from guest-address operations. Its
globals refer to architecture-specific `CPUArchState`; temporary values have
shorter lifetimes. Helpers conservatively synchronize and may change state or
raise exceptions unless their declared effects permit narrower treatment.
Guest-memory operations carry access properties, while memory barriers may be
stronger, but not weaker, than the requested guest ordering. [C-qemu-ops]

QEMU specializes translation blocks against selected CPU state, chains eligible
blocks, and retains information needed to reconstruct lazily materialized state
at exceptions. Its documented code invalidation depends on mappings and guest
code changes. These mechanisms demonstrate why state synchronization, code
identity and lookup validity need explicit contracts; they do not imply a
dispatcher call for every guest instruction. [C-qemu-tcg]

**Applicability:** borrow the questions for CPU.2, CPU.4 and REC.1: what state may
be assumed stable, which event forces synchronization, and which change makes
translated code unusable? Forge's AOT publication can resolve some choices
earlier. TCG's runtime generation, MMU and block patching machinery should not be
imported as an architectural requirement. The multithreaded document mixes
design history with current conditions; its stated frontend/backend memory-model
eligibility is useful, but its historical requirements are not fresh conformance
evidence. [C-qemu-mttcg]

### 6.4. VEX / Valgrind: a semantic IR serves concrete analysis consumers

VEX represents typed, single-entry/multiple-exit blocks with explicit register
state reads/writes, endian-tagged memory operations and instruction-origin
markers. Its state layout remains ISA-specific; indexed register regions can
represent structures such as a rotating register stack. Helper annotations
identify state and memory effects so transformations can invalidate dependent
facts. [C-vex-ir]

The public translation arguments separately describe guest ISA, host ISA,
capabilities and ABI information. `VexGuestLayout` exposes selected state
locations to instrumentation. Register-update policies distinguish block exits,
memory exception points and every instruction, explicitly trading precision for
work. A policy that restores registers at memory exceptions does not promise
precise state at every other exception. [C-vex-api]

**Applicability:** CPU.2 should define observable synchronization points before
choosing a state layout; CPU.3 should retain instruction provenance and defined
effects. VEX has a demonstrated consumer for its common representation:
instrumentation of translated code. Forge should establish an equally concrete
need before maintaining another IR and its verifier, optimizer and LLVM mapping.
VEX's instrumentation runtime and state-storage requirements are not a proposed
Forge execution model. [C-valgrind-tools]

### 6.5. Remill: architecture-specific semantics can feed LLVM directly

Remill's design uses C++ instruction semantics compiled into LLVM bitcode and an
architecture-specific `State` representation. Its documented uniform layouts
across revisions of an architecture permit compatible state exchange; this is
not one universal register schema for every ISA. Separate memory intrinsics
distinguish guest accesses from loads/stores to translator/runtime state.
Barriers and atomic regions remain explicit in the model. [C-remill-design]

Memory-access policy and some control-flow behavior are deliberately supplied by
the downstream consumer. The intrinsic layer therefore separates instruction
logic from the environment in which that logic runs. **Derived applicability:**
Forge can retain direct LLVM construction while factoring only demonstrated
shared arithmetic/effect helpers. Calls or intrinsics can disappear after
specialization when their definition and optimization conditions permit it;
their names alone do not establish zero cost. A Remill adoption would also need
an independently qualified mapping onto Forge's memory owner, outcome ABI,
continuations, state layout and supported LLVM version. This review does not
recommend or test that integration. [C-remill-intrinsics]

### 6.6. FEX: generated-code memory semantics require host-specific work

FEX documents an x86 decoding frontend feeding a dedicated SSA IR, with separate
operations for guest register context and guest memory. Its current source has
an ARM64 JIT, x86-specific state including GPRs, vector state, segments and MXCSR,
and execution-frame fault/continuation fields. The stored RIP explicitly need
not be current while generated code runs. [C-fex-front] [C-fex-ir]
[C-fex-state] [C-fex-frame] [C-fex-jit]

Its ordered load/store emitters select instruction forms using host capabilities
and retain different scalar/vector paths and backpatching provisions. This is
source evidence of concrete lowering mechanisms, not a fresh proof of their
correctness or a measured cost. [C-fex-memory] [C-fex-memory-store]

**Applicability:** CPU.4 must connect each guest operation to legal host lowering
and a fault/unaligned-access policy; naming an access "atomic" is insufficient.
CPU.2 needs a materialization contract for execution-frame observations. FEX's
dynamic translation and direct ARM64 emission explain different IR consumers
from Forge's LLVM AOT pipeline. Its older `CPUBackends.md` still calls the JIT
unimplemented; current code takes precedence. The memory-model note is useful
design commentary, but its broad summary of x86 atomicity is not adopted as an
ISA specification. [C-fex-old-backends] [C-fex-memory-doc]

### 6.7. Ghidra SLEIGH / P-code: useful effect vocabulary, separate qualification

SLEIGH describes instruction encodings, disassembly and translation to p-code.
P-code models processor-specific registers and memory using address spaces and
varnodes; space properties include width and endianness. Raw p-code retains
instruction origins and can drive execution, while analysis introduces other
operations and can change call/return operands. [C-ghidra-sleigh]
[C-ghidra-pcode]

**Applicability:** declarative specifications can centralize decoding, state
effects and diagnostic provenance. This suggests a bounded feasibility option
if future ISA implementation exposes repeated semantic descriptions. It does
not establish that any chosen processor specification completely implements
exceptions, concurrency, FP environments or platform services. Those are
qualification questions for the exact descriptions and consumer. A future
p-code-to-LLVM route would need its own mapping, effect preservation and state
comparison evidence. This inspection did not audit processor files or test
emulation fidelity; no Ghidra execution or integration is proposed by CPU.0.

### 6.8. Daisy: compare transfer units without inheriting admission policy

COMP.1's pinned evidence describes generated C block bodies, explicit guest
context, direct tail transfers and fallback address lookup. Registers and lazy
flags can remain local within blocks and are materialized at transfers. This
provides an AOT comparison for REC.1's recovery and continuation questions, but
does not establish that every block boundary requires expensive general
dispatch. [C-daisy-compiler]

The same prior audit distinguishes publication from complete execution admission:
unlifted forms or unresolved destinations can remain latent runtime stops. Its
historical certification figures are author reports, including the later
3,283 × 16 = 52,528 arithmetic total; they are neither a new CPU.0 observation nor
proof of a rerun at the final Daisy pin. **Applicability:** compare independently
authored recovery and state-comparison scenarios while preserving Forge's
explicit unsupported outcomes and provenance rules. No Daisy implementation,
test corpus, generated output or patches are incorporated. [C-daisy-cert]
[C-daisy-license]

### 6.9. Provenance and license implications

This table records inspected license facts and engineering consequences for this
research. It is not approval of any future copied component or shipped artifact.

| Project | Inspected terms | Consequence for CPU.0 and any later sourcing task |
| --- | --- | --- |
| LLVM | Apache-2.0 WITH LLVM-exception, with separately identified third-party material [C-llvm-license] | Existing dependency architecture may be studied; any additional selected material still needs its own notices and dependency audit |
| QEMU | Emulator as a whole GPLv2; TCG mostly BSD/MIT, explicitly with file-specific exceptions [C-qemu-license] | Do not label the entire translator permissive; no source import is proposed |
| Current VEX | The inspected `libvex_ir.h` and `libvex.h` say GPL-3.0-or-later; root `COPYING` is GPLv3 [C-vex-ir] [C-vex-api] [C-vex-license] | Older GPLv2 mirrors do not identify this baseline's terms; retain original comparative prose and no implementation/test material |
| Remill | Root Apache-2.0 [C-remill-license] | A future integration would still require exact source/dependency provenance, adaptation and qualification |
| FEX | Root MIT and inspected state/JIT files carry MIT SPDX headers [C-fex-license] [C-fex-state-license] [C-fex-jit-license] | A possible future mechanism source is not a selected dependency; review actual chosen files and transitive inputs |
| Ghidra | Root Apache-2.0; NOTICE identifies third-party module terms and separate GPL programs [C-ghidra-license] [C-ghidra-notice] | Do not extend root-license conclusions to every processor/module or support program without inspecting it |
| Daisy | COMP.1 retains the pinned PolyForm Noncommercial 1.0.0 assessment [C-daisy-license] | Behavioral questions and original analysis only; preserve its existing provenance/reuse boundary |

All fetched snapshots remained outside the Forge checkout. This is a
source-exposed research exercise, not a clean-room implementation claim. Source
identities are in the accompanying inventory; inspected portions are the linked
sections. Dated live documentation has no asserted Git identity. Native tests,
performance comparisons and source-integration experiments were not performed.

## 7. Architectural stress tests

All rows below are **thought experiments**. Only the current supported subset
has an implementation. “Reuse unchanged” means a mechanism has no identified
semantic reason to change; it does not assert that an unbuilt configuration
compiles, runs or meets performance requirements. New state and loader
implementations are not defects merely because they do not exist.

| Configuration | Reuse unchanged, in principle | Reuse with specialization / extend an existing boundary | Replace with guest/host-specific implementation | Substantial redesign or unresolved evidence |
| --- | --- | --- | --- | --- |
| Windows x86-64 → macOS ARM64 | Existing admitted pipeline, memory ownership and evidence machinery (**implemented**); support remains bounded | Current MEM/EXEC/RTP milestones expand their own contracts | None implied by CPU.0 | Complete FP/vector state, arbitrary recovery, concurrency and resumption remain outside current support, not qualified by this audit |
| Windows x86-32 → macOS ARM64 | Address-space/backing identities, checked extents, lifecycle and native publication (**inferred reuse**) | PE32/I386 parsing, pointer/handle serialization, effective-address widths, segmentation policy and stack/callback geometry | Mode-specific decode/semantics and calling adapters where x64 forms/rules differ | Version/bind artifact and execution-state identity; no assumption that truncating 64-bit values or return markers is correct. ARCH.1's narrower no-blocker conclusion remains conditional [F-ARCH] |
| Linux x86-64 → macOS ARM64 | Qualified x86 instruction semantics and storage/lifecycle mechanisms (**inferred reuse**) | Separate x86 proof transfer from Win64 call summaries and PE recovery evidence; specialize guest capabilities | ELF loader/recovery evidence, System V ABI adapters, Linux services/syscall/TLS/context and runtime providers | Public lift/readiness and service boundaries currently embed PE/Win64 types. Linux process behavior and signal/unwind semantics need their own audit; a new loader alone is insufficient [F-LIFT-API] [F-CATALOGUE] |
| Windows ARM64 → macOS ARM64 | Byte storage/ownership, Windows service algorithms with independent layout contracts, evidence transport (**inferred reuse**) | PE machine/unwind/relocation rules, Windows data adapters and capability queries | AArch64 decoding/semantics/state, call/return/preservation adapters | Same host ISA does not remove guest address checks or bridge obligations. The x64 execution record and return-stack model cannot be reused unchanged; ARM64EC is outside this row [F-PROCESS] [P-MS-ARM] |
| Linux ARM64 → macOS ARM64 | Memory/lifecycle/provenance and general publication machinery (**inferred reuse**) | Independently selected native/guest ABIs, ELF evidence and module admission | AArch64 frontend, Linux platform and runtime implementation | Combining two new dimensions requires composition evidence; it is not established by qualifying each in isolation [P-ARM-ABI] [F-RTP] |
| Big-endian PowerPC → macOS ARM64 | Byte-address authority, backing lifetimes, checked extents and evidence records (**inferred reuse**) | Endian-aware scalar/event lowering, guest data serialization, code-pointer and module identity | Chosen PowerPC mode/state/decoder/ABI/platform/recovery rules | **Underspecified profile.** Select ISA revision, 32/64-bit mode, ABI, OS, object format and permitted memory behavior first. Endian conversion alone cannot qualify atomic/reservation, fault or ordering semantics. No claim covers all PowerPC/console variants [P-POWER] [F-SERVICE-MEMORY] |
| Windows x86-64 → Linux ARM64 | Current guest semantics/policy and process-owned storage model (**inferred reuse**) | Native context layout verification, runtime builds, host mechanisms and target observations | Linux object/link/publication, startup/toolchain, host error/fault policy | Source-level POSIX similarity and runtime-only builds do not establish generated-executable portability; Darwin publication and SDK validation must change [F-NATIVE-OUTPUT] [F-RUNTIME-BUILD] |
| Windows x86-64 → macOS x86-64 | Guest semantics, PE evidence, Windows service contracts and macOS policy (**inferred reuse**) | LLVM native target/layout, context layout tests, runtime archive and call bridges | Native code generation and host-specific helpers/qualification where needed | x86 hardware does not justify direct guest pointers or skipping memory/permission/fault checks. Requalify optimized memory events, atomics and native fault handling [F-NATIVE-OUTPUT] [F-CONTEXT] [F-MEM] |

This matrix identifies bounded replacement work and shared-contract exposure. It
does not prove that all changes are small. No audited fact requires replacing the
common process/address-space ownership model. The current execution ABI and
PE/function-oriented recovery surface do require substantial boundary work before
the broader configurations could be admitted. The feasibility and cost of that
work remain CPU.5 questions.

Console platforms add kernel/service versions, formats, device behavior, graphics,
audio, scheduling and possibly privileged or device-memory semantics. CPU.0
protects places where those concerns would attach; it does not establish console
compatibility, a full-system machine model or the legal availability of inputs.

## 8. Architectural ownership map

These are conceptual responsibilities derived from existing owners. They are not
a required directory hierarchy, class graph or set of dynamic interfaces. A
boundary can be a checked value, a static helper or an existing function call.

| Component / current owner | Recommended responsibility and dependencies | Invariant / state owner | Potential generated-program cost |
| --- | --- | --- | --- |
| Parsed image and analysis | Format-specific facts, checked byte mapping and evidence; expose facts needed by recovery without inventing generic PE fields | Snapshot owns bytes; observed records stay distinct from inferred code | None for decoding/parsing performed ahead of time |
| ISA decoder and admission | Mode, length/alignment, operands, encoding restrictions, instruction requirements; consume bounded input bytes | ISA-specific representations retain enough raw evidence for rejection/diagnostics | None if selected during translation |
| ISA semantics and proof transfer | Register/flag effects, arithmetic, memory events, control flow and precise undefined behavior; CPU.2 specifies state/effect prerequisites for bounded retries; proofs and lowering must agree | Architectural rules belong to the selected guest profile; compiler facts are derived | Specialized operations/helpers; no necessary per-instruction ISA lookup |
| Recovery and group analysis | Reachability, admitted destinations and provenance; compose ISA control effects with format/ABI/platform evidence | Original guest addresses and validated edges remain authoritative, not native function pointers | Bounded indirect dispatch where the target remains dynamic |
| Guest ABI adapters | Calls, returns, preservation, stack roles, structure/variadic layout; compose with ISA semantics and service signatures | ABI owns placement/encoding; it does not own guest execution lifetime | Static adapters; conversions/checks only where required |
| Guest platform compatibility | Windows/Linux API meaning, loader/TLS/context policy, capability views and errors | Platform state stays with existing process/thread/provider owners | Actual service work and checked buffer transfers |
| Execution core and managed composition | Admission, process/thread/invocation identity, continuations, terminal propagation and cleanup; validate and instantiate the resolved state/ABI contracts | One authoritative owner for each execution value at each supported observation point | Materialization/dispatch only at required transitions; cost unmeasured |
| Memory core | Allocation/backing/view identity, permissions, commitment, scope/lifetime, revisions and normalized extent validation; MEM.3 realizes stack growth and pending memory-event retries with fresh authority | One process-owned authority; a live backing alone grants no access | Existing checked path or qualified proof/cache; CPU event semantics remain additional |
| Runtime providers | Implement the selected contract and runtime algorithms, coherent mutable state and lifecycle; depend on core/platform and guest ABI adapters. Compiler planning selects providers; runtime composition instantiates the resolved plan | One owner for a state/allocation family; equal symbol names do not establish ABI compatibility | Static binding where possible; required callback/unknown-target dispatch remains |
| Host backend and publication | Native storage, synchronization, descriptors, waits, object/linking, ABI and optional host facilities | Native resources retain concrete owners; host properties never redefine guest semantics | Mechanism-specific costs; ISA backend portability does not erase them |
| Qualification and evidence | CPU.3 supplies applicable semantic/regression evidence before new support promises; reuse shared stage identities, receipts, case selection, failure classification and reduction protocol with ISA-specific oracles/masks | Reference provenance and declared observation scope; production admission stays with its existing compiler owner | Test/tooling cost, not production overhead |

Current owners and dependency direction come from the design/runtime/provider
contracts and source inventories above. Rows describing future variation are
proposed boundary obligations. [F-DESIGN] [F-RUNTIME] [F-RTP] [F-MEM] [F-EVIDENCE]

### Composing contracts across owners

**A scalar access:** ISA semantics calculates the effective address and access
event; platform policy constrains the admitted address domain; memory core checks
extent, authority and backing lifetime; generated lowering or a qualified helper
performs the event with the required endianness/alignment/fault behavior. A checked
native pointer is a scoped result, not a new guest address or permanent permission.

**A service callback:** guest ABI lowering marshals the call; the service retains
only the registration/guest-address evidence its contract permits; execution
admission borrows the existing invocation and checks the continuation; the guest
frontend restores the state required at that particular boundary. IO retention
alone grants neither execution admission nor a memory borrow. [F-RUNTIME] [F-IO]

**A future additional image:** the compiler and RTP composition establish format,
ISA/mode, ABI, provider/state domain and capability compatibility before publishing
entry. Memory core registers its admitted bytes; execution core authorizes actual
entry. No new CPU module loader or parallel process owner is necessary. Exact
metadata/versioning belongs to that concrete consumer. [F-RTP] [F-ARCH]

**A fault:** the memory operation reports its authorized extent and failure;
instruction semantics determines which effects already committed; execution core
publishes the selected terminal/continuation outcome; a guest platform may later
deliver a qualified guest exception. Host signals, a memory diagnostic and a
restartable architectural context are different contracts. [F-MEM] [F-EXEC2]

**A MEM.3 guard-growth retry:** CPU.2 defines the state, effect ordering and retry
prerequisites; EXEC owns transitions, continuation authority and cleanup; MEM.3
owns growth, access authority and retry realization; CPU.3 provides the applicable
semantic qualification and regression evidence. The pending event resumes only
after fresh authority and its qualified effect boundary are established. This
composition introduces neither another execution owner nor a complete-context
requirement for every internal retry. See section 4.3. [F-MEM] [F-EXEC] [F-EXEC2]

## 9. Specialization and performance questions

| Decision point | Work that can plausibly specialize | Work that may remain dynamic | Qualification needed before claiming a saving |
| --- | --- | --- | --- |
| Forge build | Include only selected decoders/emitters when build consumers justify it | Tool may contain several guest frontends | Translator size/build-time measurements; do not confuse them with generated-runtime cost |
| Translation | ISA/mode, fixed register layout, ABI argument placement, endian conversions, admitted forms | Unknown values, indirect destinations, effectful memory checks | Compare generated IR and disassembly for equivalent admitted semantics |
| Composition/publication | Provider binding, compatible module/profile selection, native helper specialization | Future dynamic module admission or callbacks | Verify selected entry/provider identity and rejection before side effects |
| Native link/LTO | Inline eligible helpers and remove unused state/providers | Opaque C ABI or externally replaceable helpers may prevent elimination | Inspect actual linkage, inlining, code size and remaining calls |
| Process startup | Choose a qualified host implementation while preserving the guest promise | Per-process policy and backing addresses | Pin host requirements/fallback and prove query consistency |
| Execution | Keep architectural values in SSA/native registers between required observations | Fault checks, dynamic branches, asynchronous boundaries, shared-memory ordering and materialization | Correctness first; measure the actual hot path and observer model |

The source already uses translation-time x86 classification, static service
bindings and a concrete context layout. That is evidence that conceptually
separate owners need not imply a per-instruction registry. It is not evidence
that future adapters or state materialization are free. [F-RECOVERY]
[F-CATALOGUE] [F-CONTEXT]

**Zero overhead remains a design objective.** Measurements should report
translation wall time/peak RSS, generated text/data size, remaining calls,
loads/stores and fences, context size/materialization frequency, and native runtime
latency/throughput for named cases. Compare identical guest inputs, guest semantics,
optimization level, runtime and host conditions. Record cold/warm behavior,
dispersion, failures and negative controls. An unchanged instruction count is not
proof of unchanged latency; a faster unchecked access is not a valid comparison.

The first useful experiments belong to the first actual abstraction consumer:
compare a statically specialized adapter against the existing concrete path;
compare helper/inlined lowering for the same semantics; measure materialization at
named transitions; and qualify an ordering strategy against permitted histories
before timing it. A microbenchmark cannot establish application portability or
general ISA correctness. No such performance experiment was run for CPU.0.

## 10. Correctness qualification and CPU.3 prerequisites

### Existing observations and their limits

| Layer | Inspected mechanism | What it does not establish |
| --- | --- | --- |
| Integer units | Literal value/flag expectations, flag-availability masks and shift boundaries | Agreement between Forge analysis and emission is not an independent ISA oracle. [F-INTEGER-TEST] |
| Function Unicorn differential | Original x86-64 bytes; selected RCX/RDX/RAX/RSP initialization; RAX comparison and return RIP/RSP checks; bounded instruction execution | No complete architectural-state, fault, memory, FP or vector comparison. [F-NATIVE-TEST] |
| Operand generation | Twelve edge values crossed with each other plus 128 seeded random pairs (`0xF047E`) | Reproducible inputs for selected programs, not a systematic instruction-form/state generator. [F-NATIVE-TEST] |
| Optimization coverage | Native expectation mode runs baseline and O2; the Unicorn differential mode runs optimized IR only; broader differential suites have their own variants | Do not report all layers as the same baseline/O2 hardware certification matrix. [F-NATIVE-TEST] [F-DIFF-DRIVER] |
| Executable observations | Exact exit/stdout/stderr and separate conventional-startup/executable scopes | Matching process output does not observe every architectural effect or certify a whole application beyond its scenario. [F-COMPARISON] [F-DIFF] |
| Artifact/stage integrity | Producer/tool/input identities, stale-product clearing, required objects/executable outputs and explicit stage errors/timeouts | Hash agreement proves identity, not correct instruction semantics. [F-TEST-EVIDENCE] [F-NATIVE-BUILDER] |
| Negative controls | Mutated arithmetic/sign/stack behavior, missing wrappers/build products, loops/timeouts, stale/skipped reference records and undefined-flag rejection | Valuable checks that testing can fail; not exhaustive state-comparator or instruction-admission controls. [F-DIFF-NEGATIVE] |
| Coverage accounting | Reviewed fixture/configuration obligations, reference-only/blocked cases and reconciled producers | No general denominator of encoded forms × modes × features × state/exception classes. [F-COVERAGE] [F-COVERAGE-BASE] [F-DIFF] |
| Fault/effect research | EXEC.2a's retained terminal observations distinguish production results, live private observations and fixture knowledge | Historical receipts do not requalify current code or prove resumability. [F-EXEC2] [F-EVIDENCE] |

The audit found no general full-state instruction certification harness,
per-ISA defined-state comparator, random instruction-sequence generator or
automatic architectural failure reducer in the inspected test paths. This is a
bounded inventory result, not a claim that no existing tool could supply part of
one. Keep `differential` under its existing CTest name and preserve the
whole-executable regression gate. [F-NATIVE-TEST] [F-DIFF] [F-CI]

### Proposed incremental instruction-admission gate (CPU-D9)

**Proposed development acceptance requirement, pending maintainer acceptance:**
newly admitted instruction forms **must satisfy their applicable semantic
qualification obligations before becoming part of Forge's supported instruction
subset**. An admission-changing PR must identify the exact forms, applicable
obligations, sufficient evidence and remaining limitations. Required evidence is
an acceptance condition for the support expansion, not optional follow-up work.
This refines the existing design guide's tests, independent observations and
negative-coverage obligations; CPU.0a changes no authoritative implementation
contract or automatic admission mechanism. [F-DESIGN] [F-DIFF]

A form includes the relevant encoding/prefix, operand and address widths,
execution mode/profile and register-versus-memory behavior. Qualification of one
register form cannot stand in for a memory, faulting, repeated or atomic variant.
The admission review must resolve each applicable row below, recording why any
row does not apply to the declared form.

| Obligation | Evidence required within the declared support scope |
| --- | --- |
| Encoding and execution mode | Exact valid forms, prefixes, operands, modes and feature requirements; decoder recognition alone is insufficient. |
| Architectural inputs | Legal initial state, initialized operands, required defined flags, enablement and other input constraints. |
| Registers and flags | Defined outputs, preservation and partial-register effects; source-backed treatment/masks for undefined or implementation-defined results. |
| Memory and faults | Exact access extent/addressing/alignment, defined byte effects, applicable fault attribution/precedence and partial commitment; coordinate CPU.4/MEM where needed. |
| Control and architectural state | Branch/call/return effects, observation state and transition preservation under the relevant CPU.2/EXEC contract. |
| Optimization and native execution | Relevant supported configurations and native evidence for optimizer, target-layout, ordering or exception claims. Keep each suite's actual baseline/O2 scope explicit. |
| Negative admission and observation controls | Invalid or unsupported neighboring forms must reject; existing controls must establish that required observation classes and the intended execution path are actually checked. |
| Independent reference | Independent observations required by repository rules or the claimed semantics, with exact oracle identity and observation scope; self-consistency of Forge analysis and emission is insufficient. |
| Qualification limits | Record unavailable, skipped, deferred or narrower evidence and its effect on support status; an unobserved required effect is a gap, not a pass. |

Decoder recognition, compiler admission, semantic qualification, guest-visible
feature advertisement and unsupported/deferred behavior are separate statuses.
A passing compilation, verifier result or application launch cannot independently
establish semantic support. CPU.1 additionally needs applicable state and semantic
evidence before advertising a capability. [F-CFG] [F-COMP] [F-NATIVE-TEST]

If required evidence is unavailable, the proposed expansion stays unsupported in
production, or remains on an explicitly isolated experimental path that cannot
silently expand production admission or advertised features. This does not permit
downgrading existing enabled cases or weakening their expectations to pass the
gate. Existing evidence gaps remain visible without requiring retrospective
certification of every instruction before unrelated work continues. [F-DESIGN]
[F-DIFF]

Existing unit, integration and differential infrastructure can satisfy the gate
when its observation scope is sufficient. Implementing and qualifying a narrow
form may occur in the same change. No universal semantic IR, complete instruction
generator, full-state framework, duplicate runner or new mutation suite per form
is required; reuse adequate controls and add only the missing observations.

### What can be shared across ISAs

The useful common mechanisms are case identity, stage outcomes, source/producer
provenance, input and artifact hashes, baseline/O2 association, execution receipts,
failure storage and deterministic replay. The existing evidence machinery already
distinguishes historical integrity, source applicability and current
qualification. Reuse it instead of producing a second collection of unrelated
CPU reports. Current runner/tool/manifest assumptions still need deliberate
adaptation for another ISA. [F-EVIDENCE] [F-TEST-EVIDENCE] [F-DIFF-DRIVER]

ISA-specific components should own encoded instruction generation, mode/features,
initial architectural state, legal input constraints, defined-bit masks, fault
and partial-effect expectations, native reference execution and any architecture
coverage taxonomy. Shared transport may carry those records without interpreting
every register. Masks must follow the primary specification or a declared
implementation-defined profile: exclude truly undefined outputs while proving
that defined outputs cannot be accidentally masked away.

CPU.3's comparison unit should identify **bytes + mode/profile + initial state and
memory + admitted observations + oracle**. Decoder acceptance, Forge admission,
semantic test coverage and an advertised CPU feature are separate statuses. For
instance, one passing register form cannot stand in for a faulting memory form,
and a count of vector instructions cannot establish their control/status behavior.
Reference emulator, native guest hardware, guest OS/runtime and Forge each need
their own identities and scope. Oracle disagreement must remain visible rather
than choosing whichever agrees with Forge. [F-COMP] [F-DIFF]

### Sequence, failure and native qualification prerequisites

Instruction sequences should cover alias writes followed by address use, flags
across joins and calls, callbacks with state preservation, faulting later accesses
after committed effects, and selected atomic/order scenarios. New FP/vector,
capability or concurrent cases depend on the corresponding CPU.1/2/4 contract;
their absence must produce a deferred/rejected status rather than a false pass.

Negative controls should corrupt each promised observation class, remove an
execution receipt, change source bytes/producer, suppress the optional path and
misapply a defined-state mask. A case claiming an optional instruction ran should
fail when only its scalar fallback ran. Preserve immutable failing bytes/state,
seed, producer and observation before reduction; a reducer must preserve the
fault/precondition that made the original case meaningful. Start with replay and
manual reduction; automate only when the generator provides a consumer.

Native target execution is required for claims about native layout, optimizer
effects, ordering or exception behavior. An emulator run, IR verifier or
cross-compiled object cannot replace that observation. CPU.0 proposes these
qualification obligations and creates no new framework or passing certification
count.

## 11. Prioritized architectural findings

The classifications concern the pinned architecture. **Correct** means an
appropriate existing boundary; **intentional restriction** means valid current
scope; **local coupling** means specialization stays with its owner;
**architectural leakage** means another domain's assumption crosses a boundary;
**structural blocker** would require substantial redesign of shared foundations;
**unresolved** means evidence is insufficient. Lack of another target is not a
defect. Confidence below is confidence in source/contract interpretation, not
proof of portability or correctness.

“Address now” means preserve a requirement while ongoing foundations are being
built; the row names its actual implementation owner. It does not mean introduce
a standalone abstraction or interrupt unrelated milestones.

| ID / finding | Classification | Action and owner | Evidence / confidence |
| --- | --- | --- | --- |
| **CPU-F01 — one address authority** | Correct | **Retain:** MEM owns byte/range/backing authority; no per-ISA memory subsystem | [F-ADDRESS-SPACE] [F-MEM]; high |
| **CPU-F02 — widths and arithmetic** | Local coupling, with a boundary to preserve | **Address now:** carry ISA modular arithmetic versus normalized range/ABI-width distinctions through MEM.2b and future proof work | [F-RANGE] [F-OPERANDS] [F-ARCH]; high |
| **CPU-F03 — stack geometry in common access** | Architectural leakage | **Address now:** record the MEM.3 requirement; specialize return-slot/callback-home rules at that migration without weakening checks | [F-GUEST-MEMORY] [F-PROCESS]; high |
| **CPU-F04 — concrete decoder/state semantics** | Local coupling | **Retain:** x86 operand/register/flag descriptions remain ISA-specific; no generic register renaming | [F-CFG-H] [F-OPERANDS] [F-INTEGER-H]; high |
| **CPU-F05 — public compiler surface exposes x86/PE/Win64** | Architectural leakage | **Address before expansion:** separate reusable orchestration/evidence from actual frontend-specific payloads when another consumer arrives | [F-LIFT-API] [F-CALL-FLOW]; high |
| **CPU-F06 — GS address path selects Windows state** | Architectural leakage | **Address before expansion:** same-ISA/different-platform work supplies environment semantics separately from x86 arithmetic | [F-GS] [F-PARAMETERS]; high |
| **CPU-F07 — x64 execution/native C layout** | Intentional restriction | **Address before expansion:** CPU.2 + EXEC bind/version selected guest state and compatible native layout; do not reinterpret old descriptors | [F-PROCESS] [F-CONTEXT]; high |
| **CPU-F08 — terminal state is not a resume context** | Intentional restriction | **Address now for MEM.3:** CPU.2/EXEC specify bounded guard-growth retry state/effect prerequisites; MEM.3 realizes the retry with applicable CPU.3 evidence. Broader inspection/edit/restart/resumption remains consumer-triggered; preserve terminal propagation | [F-CHECKS] [F-LIFT-STACK-REP] [F-EXEC] [F-EXEC2] [F-MEM]; high |
| **CPU-F09 — unsupported CPU queries** | Intentional restriction | **Retain:** CPU.1 gate before advertisement; no demonstrated present reporting defect | [F-CPU-NEGATIVE] [F-EXEC-CPU-NEGATIVE] [F-COMP]; high within inspected scope |
| **CPU-F10 — need for another semantic representation** | Unresolved | **Address on demand:** evaluate a demonstrated semantic-IR/helper consumer through CPU.3/5; retain the current direct route meanwhile | [F-INTEGER] [C-remill-design] [C-vex-ir]; medium for future suitability |
| **CPU-F11 — endian specialization spans several sites** | Local coupling | **Address before expansion:** CPU scalar/event lowering, loader/ABI serialization and packed execution metadata must agree | [F-LOWER-MEMORY] [F-SERVICE-MEMORY] [F-CHECKS] [F-MANAGED]; high |
| **CPU-F12 — scalar size/row-crossing bounds** | Intentional current restriction with accepted expansion | **Address now for MEM.2b:** preserve accepted MEM-Q11 crossing scalar loads and qualify their exact extent, guest arithmetic, alignment, fault order/attribution, endianness and optimization/observer behavior with CPU.3/CPU.4 (section 4.5). Stores/RMW/atomics retain restrictions; wider/vector forms need their own evidence | [F-GUEST-MEMORY] [F-LOWER-MEMORY] [F-MEM-Q11] [F-MEM]; high |
| **CPU-F13 — broader CPU memory models** | Unresolved | **Address before expansion:** CPU.4 contributes event requirements to MEM/CONC.2a before new shared observers/atomics; no current race established | [F-LOWER-MEMORY] [F-CONC] [F-MEM]; high for current mechanism, unresolved for broader models |
| **CPU-F14 — function/evidence-oriented recovery** | Intentional restriction with future boundary risk | **Address on demand:** REC.1 on a rejected specimen; distinguish source functions, blocks and native packaging | [F-ANALYSIS] [F-LEAF] [F-RECOVERY] [F-COMP]; high for restriction, medium for expansion cost |
| **CPU-F15 — guest/native service ABI separation** | Correct | **Retain:** specialize guest adapters/layouts with a concrete second ABI; preserve one provider-state owner | [F-SERVICE-LOCATION] [F-LIFT-SERVICE] [F-RTP]; high |
| **CPU-F16 — target/publication is macOS ARM64** | Intentional restriction | **Address before expansion:** native target/layout/archive/ABI, output validation, linker/OS mechanisms and target execution all need qualification | [F-EMIT-TARGET] [F-NATIVE-OUTPUT] [F-RUNTIME-BUILD]; high |
| **CPU-F17 — tests have bounded observation scope** | Unresolved qualification coverage beyond current assertions | **Address now:** CPU.3 inventories coverage/observations and requires applicable semantic evidence before each newly supported form, under proposed CPU-D9 (section 10). Reuse sufficient infrastructure and preserve existing negatives; missing required evidence blocks expansion | [F-DESIGN] [F-NATIVE-TEST] [F-DIFF-NEGATIVE] [F-COVERAGE]; high for inspected scope |
| **CPU-F18 — independent process execution** | Correct | **Retain:** distinguish process portfolio/coexistence from guest-thread concurrency, multi-image execution and heterogeneous ISA mixing | [F-MANAGED] [F-PROCESS-TEST]; high |

No finding demonstrates that the common address-space or process ownership model
must be replaced. That is narrower than “no architectural work is needed” or
“all future targets are feasible.” The exposed execution schema, recovery
contracts and guest/native compatibility rules require real boundary changes;
CPU.5 must establish their feasibility for a chosen consumer. No present
instruction-semantic defect was reproduced by this source-only audit.

## 12. Architectural decision ledger

All CPU.0 dispositions below are **recommendations for maintainer review**. They
do not alter the authoritative contracts in another document.

| Decision | Recommendation | Rejected assumption / evidence required to revisit |
| --- | --- | --- |
| CPU-D1 — specialization first | Preserve concrete ISA lowering and existing owners; extract a boundary when it has a real consumer or removes demonstrated leakage | A conceptual distinction does not require a plugin API or virtual dispatch |
| CPU-D2 — semantic representation | Compare direct lowering, shared helpers, additional semantic IR and hybrids in CPU.3; no new universal IR in CPU.0 | Require a measured maintenance/correctness/optimization need and a bounded proof of benefit |
| CPU-D3 — state ownership | CPU.2 refines EXEC's state/transition contract, including bounded MEM.3 retry prerequisites; common lifecycle may manage an ISA-specific state payload without understanding every register | No second execution owner, universal register array, complete context for every internal retry or claim that current slots support arbitrary resumption |
| CPU-D4 — memory composition | Keep one byte/authority/lifetime core; CPU.4 owns ISA event requirements with MEM/CONC, including applicable qualification for accepted MEM-Q11 crossing loads | Host `seq_cst`, a checked pointer or a common backing does not establish the entire guest memory model; MEM-Q11 is not reopened |
| CPU-D5 — capability promises | Preserve CPU-I1–I7 and the bounded CPU.1 trigger; select representation only after the consumer contract | Neither host capability passthrough nor feature masking can replace admission |
| CPU-D6 — expansion identity | Bind guest ISA/mode, ABI/layout and platform policy separately from host target/native ABI before a second profile is admitted | No speculative artifact-version bump now; no reinterpretation of existing x64 descriptors |
| CPU-D7 — recovery | REC.1 investigates bounded block recovery with the same source provenance, effects and rejection obligations | More discovered code is not automatically more safely admitted code |
| CPU-D8 — timing | Continue current foundational implementation; apply narrow gates at the first new promise | Do not wait for all CPU research before unrelated memory, provider or synchronous IO work |
| CPU-D9 — evidence | Require applicable semantic qualification before each newly admitted form joins the supported subset, using the incremental acceptance gate in section 10; extend existing receipts/observations only as needed | Missing required evidence leaves expansion unsupported or explicitly isolated experimentally. Instruction counts, compilation and launch are insufficient; no retrospective global certification or new framework prerequisite |

## 13. Revised CPU research roadmap

The identifiers are preserved. The order below expresses dependencies and
consumer gates, not a total schedule. CPU.0's audit is input to every workstream;
accepted MEM, EXEC, CONC and RTP contracts remain authoritative.
Dependencies below concern the selected consumer's contracts and evidence, not
completion of an entire CPU track. CPU.1–CPU.4 research can proceed in parallel;
event/state requirements and their qualification can be developed together in a
bounded implementation slice without circular workstream-completion gates.

### CPU.0 — Architecture and extensibility audit

**Objective/deliverable:** this source-backed inventory, ownership map, eight
thought experiments, alternatives, classified findings and roadmap, accompanied
by pinned provenance. **Acceptance:** all requested subsystems have evidence and
an explicit status; no speculative production abstraction is introduced; source
and documentation checks pass. **Remaining uncertainty:** implementation effort,
native performance and the first expansion profile are not measured by an audit.

### CPU.1 — Guest CPU identity and capability contracts

**Objective:** define one bounded guest-visible query/feature/state promise for a
named CRT or application dispatcher. **Dependencies:** CPU.0 and COMP.1a;
primary ISA/platform rules; current admission/catalogue; the selected consumer.
Applicable CPU.2 state/transition requirements and CPU.3 semantic evidence are
needed before the profile is advertised; RTP/CONC extensions are needed only if
the consumer includes those behaviors.

**Deliverables:** query and feature requirements, supported-versus-enabled rules,
scope/lifetime, admission compatibility, source-backed dependency graph and
original qualification scenarios. Reuse COMP CPU-Q1–Q8 selectively; keep deferred
scenarios explicit. **Acceptance:** CPU-I1–I7 are addressed; inconsistent reports,
unsupported forms, skipped optional paths and incompatible modules cannot pass;
baseline/O2 and reference identity are retained. If positive execution evidence is
unavailable, retain rejection and identify the exact outstanding gate.

**Questions:** closed-artifact versus reusable-profile promise; first query/API
set; state enablement; unsupported selectors; module compatibility lifetime.
**Timing:** research can run beside CPU.2/CPU.3 now; finish qualification before
advertisement influences admitted guest dispatch. No unconditional MEM/IO gate.

### CPU.2 — Architectural state and execution boundaries

**Objective:** refine the existing EXEC contract for architectural versus temporary
state, materialization, preservation and observation. Do not duplicate EXEC.1 or
rename accepted EXEC.2a outcomes.

**Dependencies:** CPU.0, EXEC.1/EXEC.2a, current generated/runtime context and the
accepted MEM.3 guard-growth consumer. Other new boundaries (for example FP/vector
state or an invisible helper transition) add only their applicable requirements.
**Deliverables:** boundary/state matrix for guest calls, native services,
callbacks, faults, terminal exit and any explicitly proposed suspension;
current-value authority and version/layout consequences. Include a bounded MEM.3
retry matrix for working/pre-state, committed/pending effects, byte/origin/safety
updates, retained values, fresh access authority and failure continuation for
`PUSH`, `LEAVE` and supported repeated accesses (section 4.3). Original probes use
applicable CPU.3 observations; EXEC owns transition/continuation/cleanup changes
and MEM.3 owns growth and retry realization.

**Acceptance:** distinguish ABI clobber permissions from invisible-transition
preservation; identify required IP/flags/control/vector/continuation state and
committed effects at each observation; preserve single ownership; demonstrate
selected transitions in baseline/O2 or label evidence unavailable. No fault report
is called restartable without restart evidence. Distinguish terminal fault,
internal event retry, instruction restart and execution resumption. For MEM.3,
qualify no replay or duplicate RSP/register/byte/metadata/progress effects at the
selected retry phases and revalidate access authority after growth. A qualified
live continuation may retain sufficient state without a complete architectural
context; terminal receipts alone do not pass this gate.

**Questions:** first complete observation point, materialization policy, FP
environment handling, context layout compatibility and general resumption scope.
**Timing:** begin alongside CPU.1/CPU.3/CPU.4. Bounded CPU.2 + EXEC + MEM.3
qualification is required before enabling guard-growth retries. Unrelated MEM.3
work and other memory implementation do not await CPU.2 completion or general
instruction resumability. Other state/transition promises keep their own gates.

### CPU.3 — Instruction semantics and certification

**Objective:** establish the incremental admission-qualification gate in section
10 and a truthful denominator for admitted instruction forms, sequences and
effects. Evaluate semantic representation choices against actual requirements.

**Dependencies:** CPU.0, existing differential/evidence infrastructure and primary
ISA definitions. The initial integer/current-state audit can start now; new state
comparisons depend on the applicable CPU.2 contract, and ordering cases on CPU.4.
**Deliverables:** form-level support/evidence inventory, reference and mask rules,
state/memory/fault observations, deterministic generation/seeds, sequence cases,
negative controls, reduction/replay protocol and a bounded pilot plan. Each new
supported form needs a reviewable obligation/evidence/limitation record; existing
suites and controls may satisfy it without a new framework.

**Acceptance:** identify input bytes/mode/features, expected admission and oracle;
compare all declared defined observations; distinguish unsupported, unavailable,
skipped and failed; preserve separate unoptimized/O2 native results; demonstrate
that corrupted results, incomplete execution and stale inputs fail. Require a
specific consumer and evidence before selecting another semantic IR. Do not
replace the existing `differential` test identity. Before accepting new supported
forms, require their applicable section 10 evidence. Missing required observations
leave the proposed expansion unsupported or isolated experimentally, without
weakening existing enabled cases. Decoder recognition, compiler admission,
semantic qualification and feature advertisement remain distinct.

**Questions:** native versus emulator reference disagreement; treatment of
undefined flags and implementation-defined behavior; FP observability; reduction
of faulting/sequence cases without changing their preconditions. **Timing:** start
the coverage/evidence audit now; implement narrow qualification alongside the
form it qualifies, in the same change if useful, before it joins the supported
subset. Neither complete retrospective certification nor a generic framework is
a prerequisite for unrelated development.

### CPU.4 — CPU memory semantics and ordering

**Objective:** compose guest memory events with MEM authority/lifetimes for the
actual guest/host pair, including current single-execution consumers and later
CONC observers.

**Dependencies:** CPU.0, accepted MEM event/proof/fault contracts, including
MEM-Q11's MEM.2b crossing-load consumer; current access/atomic lowering; an explicit
admitted execution profile. CPU.2 supplies additional state only when the selected
fault/continuation consumer requires it. Broader observers add applicable CONC
requirements; they are not prerequisites for single-execution crossing loads.
**Deliverables:** event matrix (width, endianness, alignment, atomicity, ordering,
progress, executable mutation), direct/helper interoperability rules, host-lowering
options and litmus/fault qualification plan. Begin with the bounded MEM.2b
crossing-load matrix in section 4.5 and its applicable CPU.3 evidence.

**Acceptance:** for MEM.2b, qualify fully accessible crossing scalar loads and
faulting/negative cases: exact extent, guest arithmetic/alignment, little-endian
results, instruction/access-site attribution, applicable fault order and relevant
baseline/O2 paths. Retain crossing store/RMW/atomic restrictions and require
separate evidence for wider/vector forms. For broadened observers, cover aliasing
and overlapping mixed accesses, RMW/fences, fault-before/after effects and compiler
optimizations; preserve all allowed
observers; compare concurrent results with permitted histories, not one exact
schedule; document unavailable reference/native evidence. No C++ data race or
ordinary LLVM load is justified merely by host hardware behavior.

**Questions:** minimal first concurrent profile, reference memory model, host
primitives, instruction-fetch publication and partially completed instructions.
**Timing:** source/contract research may run in parallel with CPU.1–3 and MEM.
The applicable crossing-load slice gates MEM.2b's accepted expansion; completion
of all CPU.4 research or concurrent support does not. Further qualification is
required before broadening concurrent/shared memory, atomic forms or executable
mutation; ownership migration remains independent.

### CPU.5 — Multi-ISA architectural feasibility qualification

**Objective:** test the audit's reuse predictions against one chosen expansion
consumer, with a bounded original experiment before committing a public framework.

**Dependencies:** CPU.0; reviewed relevant CPU.1–4 contracts; an actual selected
ISA/mode/ABI/platform/format/host tuple and available reference environment.
**Deliverables:** component delta/ownership map, minimal isolated vertical probe,
artifact/context compatibility plan and measured translation/runtime costs where
the experiment claims an overhead result.

**Acceptance:** show shared infrastructure reused without a second memory or
execution owner; exercise a real call/state/memory boundary, negative admission
and an independent reference; identify all specialized/replaced parts; do not
promote a probe into supported execution. A host-port probe must also pass native
publication/layout checks, not just LLVM code generation.

**Questions:** which row in section 7 has a real consumer; whether state/recovery
exposure requires extraction or redesign; reference and licensing availability.
**Timing:** defer until that consumer exists. Do not implement eight speculative
targets to complete CPU.0.

### REC.1 — Bounded block-oriented code recovery

**Objective:** test recovery beyond existing function evidence for a concrete
currently rejected input while preserving admission, identity and effect proofs.

**Dependencies:** CPU.0 control-flow findings, current recovered-group contracts,
the blocked specimen and relevant EXEC/MEM stack rules. CPU.3 provides the
sequence/negative-control approach; this work need not wait for CPU.5 or a complete
instruction certification system.

**Deliverables:** pinned rejected specimen or original reproducer, comparison of
function/block/hybrid recovery boundaries, target-evidence rules, call/return and
continuation obligations, bounded experiment and implementation slices.

**Acceptance:** source bytes/mode and each admitted entry/edge remain traceable;
unknown/interior/overlapping targets cannot silently pass; stack, return-origin,
flags and memory facts survive the new boundary; negative variants reject; no
runtime interpretation/JIT fallback or imported Daisy tests are introduced.

**Questions:** shared tails, non-function entries, exception entries, jump-table
evidence and native recursion limits. **Timing:** start once a concrete recovery
consumer is selected; coordinate MEM.4's stack-balanced startup recovery instead
of assigning a competing owner or freezing MEM.2a.

### Parallelism and implications for other workstreams

| Consumer | Required coordination before the new promise |
| --- | --- |
| CPU capability advertisement | CPU.1 + applicable CPU.2 state/transition requirements and CPU.3 semantic evidence |
| New architectural state or transition | CPU.2 + EXEC; applicable semantic observations remain CPU.3 evidence |
| New instruction admission | Applicable CPU.3 qualification under proposed CPU-D9; no completed universal framework required |
| MEM.2b crossing loads | Accepted MEM-Q11 + applicable CPU.3/CPU.4 qualification; MEM.2b owns implementation |
| MEM.3 guard-growth retries | Bounded CPU.2 prerequisites + EXEC continuation/cleanup + MEM.3 realization, qualified with applicable CPU.3 evidence |
| Expanded shared-memory behavior | CPU.4 + MEM/CONC and applicable state/semantic evidence |
| Additional guest ISA | CPU.5 + relevant preceding contracts for the selected configuration |

| Workstream | Continue now | Narrow coordination/gate |
| --- | --- | --- |
| MEM.2a.3/.4 | Accepted page-state/transaction foundation | Keep internal widths separate from ISA arithmetic and retain access-event/fault requirements; no CPU profile framework required |
| MEM.2b | Accepted general-access and sparse-memory plan, including MEM-Q11 crossing scalar loads | Applicable CPU.3/CPU.4 crossing-load evidence (section 4.5); retain store/RMW/atomic restrictions without waiting for whole CPU tracks |
| MEM.3 | Accepted stack ownership, geometry, bounds and metadata work | Source geometry from guest/ABI policy; qualify bounded CPU.2 + EXEC + MEM.3 guard-growth retries with CPU.3 evidence before enabling them, without blocking unrelated stack work |
| MEM.4 | Accepted stack-balanced startup recovery | Coordinate EXEC and REC.1 on return/continuation proofs; no general CPU.2 completion gate |
| EXEC | Existing bounded transition/effect qualification | CPU.2 supplies additional state requirements within EXEC ownership |
| CONC | Existing contract/probe work | CPU.4 and state evidence before admitting new shared/concurrent execution |
| RTP | Bounded provider/composition work under its accepted dependencies | Preserve guest/native identity distinction; CPU.1 only when queries/dispatch are consumed; no duplicate module owner |
| IO/FS/NET | Resource-lifecycle research and qualified synchronous service slices | Guest data-layout adapters remain ABI-specific; retained operation lifetime does not grant CPU entry or memory authority; IO proposals retain status |

CPU.1–CPU.4 research can proceed in parallel. Applicable contracts and evidence
meet at each consumer's support gate: current MEM.2b crossing loads and MEM.3
retries are already concrete consumers, while expanded MEM/CONC behavior remains
separately qualified. REC.1 can proceed on a bounded specimen with the relevant
state/memory constraints. CPU.5 follows a real expansion decision.

## 14. Evidence limits, reproduction and validation

### 14.1. Limits and unresolved evidence

This investigation ran no Forge or upstream translation, guest CPU instruction,
Windows/Darwin reference, native sanitizer, benchmark, game or multi-ISA probe.
It inspected existing test assertions and historical reports without promoting
them to observations at this baseline. Later CI validates the documentation
revision through the existing repository jobs; it is not a new CPU certification
or comparative experiment.

The material open questions include the first capability-query consumer, complete
architectural-state observations beyond the bounded MEM.3 retry consumer,
qualification of that retry and MEM.2b crossing-load events, a source-backed REC.1
specimen, and the actual expansion tuple for CPU.5.
No complete instruction-form coverage denominator, portability cost or
zero-overhead result was established. A common ownership boundary is an argument
for reuse, not proof a second frontend can be added without further changes.

Primary documentation is versioned where available. Microsoft and Ghidra pages
remain dated live observations. The OpenPOWER specification index was available,
but the full v3.1c PDF could not be retrieved; this report therefore leaves the
PowerPC profile unspecified and makes no detailed Power ISA instruction or
memory-model conformance claim. Ghidra processor descriptions were not audited.
Daisy evidence is inherited from COMP.1/COMP.1a and its original inventory, not a
new source checkout, execution or final-pin certification rerun.

### 14.2. Reproducing source identity

The companion inventory contains **119 file/revision identities**: 92 Forge
baseline paths, the separately pinned IO draft report, and 26 upstream
source/document files. Each records a Git blob and SHA-256; live documentation
records its URL, date and inspected meaning instead. Source identity is not
behavioral equivalence. The compared Forge implementation/build paths did not
change between `9f19919e39b1c236339aaa8182a42477f34cd2a6` and the audit baseline.

Resolve the recorded commits using each project's `clone_url`, keeping upstream
checkouts outside Forge. The same repository root can serve both Forge revisions.
Missing objects are incomplete evidence; never replace them with current files.
For the IO snapshot, an exact reachable-object fetch is:

```sh
git fetch origin 80fda348d65009ccc80e17779408183e2ecdd51e
```

For all-project verification, set `CPU0_HISTORY_ROOTS` to a JSON object mapping
each inventory `repository` string to an absolute Git checkout path (including
`sourceware.org/valgrind` for the official Sourceware checkout). From Forge's root,
reuse the existing mechanism:

```sh
python3 -B - <<'PY'
import json
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path('docs/research').resolve()))
from evidence_revisions import History, sha256

inventory = json.loads(Path(
    'docs/research/guest-cpu-architecture-sources.json').read_text())
roots = json.loads(os.environ['CPU0_HISTORY_ROOTS'])
count = 0
for project in inventory['projects']:
    history = History(roots[project['repository']])
    revision = project['revision']
    if history.commit(revision) != revision:
        raise ValueError('revision identity mismatch')
    for item in project['files']:
        raw = history.read(revision, item['path'])
        if (history.object_id(revision, item['path']) != item['git_blob'] or
                sha256(raw) != item['sha256'] or
                len(raw.splitlines()) != item['lines']):
            raise ValueError(f"source mismatch: {revision}:{item['path']}")
        count += 1
for comparison in inventory['source_comparisons']:
    history = History(roots[comparison['repository']])
    if history.changed_paths(comparison['older'], comparison['newer'],
                             comparison['paths']) != comparison['changed_paths']:
        raise ValueError('source comparison mismatch')
print(f'{count} source identities verified; no execution claim')
PY
```

Local validation used committed Forge/official Valgrind objects and exact upstream
snapshots checked against pinned Git blob identities. It also checked SHA-256,
line counts, reference definitions, pinned source ranges and relative links.
The existing evidence-mechanism suite is reproduced with:

```sh
git fetch origin refs/pull/46/head:refs/remotes/origin/cpu0-rtp2a-history \
  refs/pull/48/head:refs/remotes/origin/cpu0-nop-history
python3 -B docs/research/test_evidence_revisions.py
git diff --check
git diff --cached --check
```

The fetched PR history is required for the suite's retained-evidence cases; an
initial run without it reported 13 skips and is not counted as full validation.
The completed run passed all 21 tests. This validates the existing historical
evidence mechanism, not this report's cross-ISA predictions. Local C++ formatting,
lint/build and native execution were not run because this research host lacks
CMake, the configured LLVM 23.1.5 tools and the macOS SDK. Applicable hosted jobs
remain unchanged; their final revision/status belongs to the PR checks.

Final review independently cross-checked compiler/runtime findings and the
comparative sources. Corrections clarified provider-selection ownership, the
native executable-only host gate, precise flag/register checks and LLVM racing
load semantics. No production behavior, dependency, test or workflow changed.

### 14.3. Memory and Resource Safety

The audit preserves the managed occurrence as lifetime owner, the common address
space as allocation/backing/view authority, and scoped borrows by generated code
and services. State materialization does not create a new owner; retaining backing
does not preserve permission, a valid code entry or a continuation. The proposed
MEM.3 boundary change must retain return/origin metadata protection and lifetime
coordination. Existing source/tests support these ownership descriptions; no new
CPU.0 runtime or sanitizer experiment exercised them.

### 14.4. CPU.0a correction validation

The follow-up rechecked all **93 pinned Forge file identities** (92 at the audited
revision and the separate IO snapshot) against committed blobs, SHA-256, byte and
line counts. The source-comparison record still matches. The inventory's **119
identities are unchanged**; the 26 upstream identities and their original
qualification limits are retained without a fresh upstream investigation.

All 116 original reference definitions remain unchanged. The added MEM-Q11
reference resolves to the accepted Q11 row at the original audited revision.
The resulting **117 definitions and 106 pinned GitHub file references** were
checked for inventory/range consistency, together with the report's relative
inventory link. CPU-F01–CPU-F18, CPU-D1–CPU-D9 and all roadmap identifiers remain
traceable. Independent read-only reviews checked the retry, crossing-load and
admission-gate corrections against their owners and pinned sources; the evidence
limits were updated to distinguish the identified MEM.3 consumer from still-open
complete-state consumers.

`python3 -B docs/research/test_evidence_revisions.py` passed **21 tests, with no
skips**. `git diff --check` passed. The correction changes only this report;
authoritative contracts, production code, tests and workflows are unchanged.
Local C++/native checks retain the toolchain limitations in section 14.2. Final
hosted-check results are recorded in PR #62 for its published head. Documentation
validation and existing CI do not qualify the proposed retries, crossing loads
or new instruction forms; their execution evidence remains future consumer work.

## 15. Source references

[C-daisy-cert]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/research/daisy-comparative-investigation.md#L674-L738
[C-daisy-compiler]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/research/daisy-comparative-investigation.md#L202-L277
[C-daisy-license]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/research/daisy-comparative-investigation.md#L158-L200
[C-fex-frame]: https://github.com/FEX-Emu/FEX/blob/d5175328f1b4dc9120860084c9031c8498d6267a/FEXCore/include/FEXCore/Core/CoreState.h#L439-L486
[C-fex-front]: https://github.com/FEX-Emu/FEX/blob/d5175328f1b4dc9120860084c9031c8498d6267a/FEXCore/docs/Frontend.md#L1-L24
[C-fex-ir]: https://github.com/FEX-Emu/FEX/blob/d5175328f1b4dc9120860084c9031c8498d6267a/FEXCore/docs/IR.md#L1-L40
[C-fex-jit]: https://github.com/FEX-Emu/FEX/blob/d5175328f1b4dc9120860084c9031c8498d6267a/FEXCore/Source/Interface/Core/JIT/JIT.cpp#L855-L870
[C-fex-jit-license]: https://github.com/FEX-Emu/FEX/blob/d5175328f1b4dc9120860084c9031c8498d6267a/FEXCore/Source/Interface/Core/JIT/JIT.cpp#L1
[C-fex-license]: https://github.com/FEX-Emu/FEX/blob/d5175328f1b4dc9120860084c9031c8498d6267a/LICENSE
[C-fex-memory]: https://github.com/FEX-Emu/FEX/blob/d5175328f1b4dc9120860084c9031c8498d6267a/FEXCore/Source/Interface/Core/JIT/MemoryOps.cpp#L767-L865
[C-fex-memory-doc]: https://github.com/FEX-Emu/FEX/blob/d5175328f1b4dc9120860084c9031c8498d6267a/FEXCore/docs/MemoryModelEmulation.md
[C-fex-memory-store]: https://github.com/FEX-Emu/FEX/blob/d5175328f1b4dc9120860084c9031c8498d6267a/FEXCore/Source/Interface/Core/JIT/MemoryOps.cpp#L1791-L1863
[C-fex-old-backends]: https://github.com/FEX-Emu/FEX/blob/d5175328f1b4dc9120860084c9031c8498d6267a/FEXCore/docs/CPUBackends.md
[C-fex-state]: https://github.com/FEX-Emu/FEX/blob/d5175328f1b4dc9120860084c9031c8498d6267a/FEXCore/include/FEXCore/Core/CoreState.h#L95-L139
[C-fex-state-license]: https://github.com/FEX-Emu/FEX/blob/d5175328f1b4dc9120860084c9031c8498d6267a/FEXCore/include/FEXCore/Core/CoreState.h#L1
[C-ghidra-license]: https://github.com/NationalSecurityAgency/ghidra/blob/22a486da46cb5c5a5404e2264c3fbc6e0e36b76e/LICENSE
[C-ghidra-notice]: https://github.com/NationalSecurityAgency/ghidra/blob/22a486da46cb5c5a5404e2264c3fbc6e0e36b76e/NOTICE
[C-ghidra-pcode]: https://ghidra.re/ghidra_docs/languages/html/pcoderef.html
[C-ghidra-sleigh]: https://ghidra.re/ghidra_docs/languages/html/sleigh.html
[C-llvm-codegen]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/CodeGenerator.md#L29-L297
[C-llvm-license]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/LICENSE.TXT
[C-llvm-ub]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/UndefinedBehavior.rst
[C-qemu-license]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/LICENSE
[C-qemu-mttcg]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/docs/devel/multi-thread-tcg.rst#L25-L35
[C-qemu-ops]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/docs/devel/tcg-ops.rst
[C-qemu-tcg]: https://github.com/qemu/qemu/blob/1774f2209b91274da1b83294a08ae1ab08995cd6/docs/devel/tcg.rst#L19-L173
[C-remill-design]: https://github.com/lifting-bits/remill/blob/66c488c9911fd9b368e4d0c9647d74239f8bba8b/docs/DESIGN.md
[C-remill-intrinsics]: https://github.com/lifting-bits/remill/blob/66c488c9911fd9b368e4d0c9647d74239f8bba8b/docs/INTRINSICS.md
[C-remill-license]: https://github.com/lifting-bits/remill/blob/66c488c9911fd9b368e4d0c9647d74239f8bba8b/LICENSE
[C-valgrind-tools]: https://valgrind.org/docs/manual/manual-writing-tools.html
[C-vex-api]: https://sourceware.org/cgit/valgrind/tree/VEX/pub/libvex.h?id=3d58dd8a3837d567743adfa1bf355857bdf60960
[C-vex-ir]: https://sourceware.org/cgit/valgrind/tree/VEX/pub/libvex_ir.h?id=3d58dd8a3837d567743adfa1bf355857bdf60960
[C-vex-license]: https://sourceware.org/cgit/valgrind/tree/COPYING?id=3d58dd8a3837d567743adfa1bf355857bdf60960
[F-ADDRESS-SPACE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/core/address_space.h
[F-ADDRESS-SPACE-IMPL]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/core/address_space.cpp
[F-ANALYSIS]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/analysis/analysis.cpp
[F-ANALYSIS-H]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/analysis/analysis.h
[F-ARCH]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/research/guest-architecture-extensibility.md
[F-CALL-FLOW]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/call_flow.h
[F-CATALOGUE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/include/forge/service_signature.h
[F-CFG]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/cfg.cpp
[F-CFG-H]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/cfg.h
[F-CHECKS]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/execution_checks.cpp
[F-CI]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/.github/workflows/ci.yml
[F-COMP]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/research/daisy-comparative-investigation.md
[F-COMPARISON]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/differential/comparison.py
[F-COMPILER-BUILD]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/CMakeLists.txt
[F-CONC]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/research/concurrent-guest-execution-research.md
[F-CONTEXT]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/execution_context.cpp
[F-CONTEXT-H]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/execution_context.h
[F-COVERAGE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/differential/coverage_report.py
[F-COVERAGE-BASE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/differential/coverage-baseline.json
[F-CPU-NEGATIVE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/integration/test_imports.py#L224-L245
[F-DESIGN]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/design-guide.md
[F-DIFF]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/differential/README.md
[F-DIFF-DRIVER]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/differential/differential.py
[F-DIFF-NEGATIVE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/differential/test_native_differential.py
[F-EMIT-TARGET]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/lift.cpp#L1146-L1153
[F-EVIDENCE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/research/evidence-revisions.md
[F-EXEC]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/research/guest-execution-state-research.md
[F-EXEC-CPU-NEGATIVE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/integration/test_executable.py#L1793-L1828
[F-EXEC2]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/research/managed-fault-effect-qualification.md
[F-GS]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/lift.cpp#L277-L300
[F-GUEST-MEMORY]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/core/guest_memory.cpp
[F-HOST-IO]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/platform/darwin/io.cpp
[F-HOST-WAIT]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/platform/darwin/wait.cpp
[F-INSTANCE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/core/instance.h
[F-INTEGER]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/integer.cpp
[F-INTEGER-H]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/integer.h
[F-INTEGER-TEST]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/unit/integer.cpp
[F-IO]: https://github.com/RecastIR/forge/blob/80fda348d65009ccc80e17779408183e2ecdd51e/docs/research/guest-resource-architecture.md
[F-LEAF]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/leaf_recovery.cpp
[F-LIFT-API]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/lift.h
[F-LIFT-DISPATCH]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/lift.cpp#L509-L580
[F-LIFT-FLAGS]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/lift.cpp#L590-L595
[F-LIFT-SERVICE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/lift.cpp#L654-L740
[F-LIFT-STACK-REP]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/lift.cpp#L418-L489
[F-LIFT-TRANSFERS]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/lift.cpp#L891-L974
[F-LIFT-VALUES]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/lift.cpp#L188-L263
[F-LOWER-MEMORY]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/memory.cpp
[F-MANAGED]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/managed_process.cpp
[F-MEM]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/guest-memory-architecture.md
[F-MEM-Q11]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/guest-memory-architecture.md#L1249-L1251
[F-NATIVE-BUILDER]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/differential/native.py
[F-NATIVE-OUTPUT]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/output/executable.cpp
[F-NATIVE-TEST]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/integration/test_native.py
[F-OPERANDS]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/operands.cpp
[F-PARAMETERS]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/compat/win32/process_parameters.cpp
[F-PARAMETERS-H]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/compat/win32/process_parameters.h
[F-PROCESS]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/include/forge/process.h
[F-PROCESS-IMAGE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/core/process_image.h
[F-PROCESS-TEST]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/unit/runtime_process.cpp
[F-PROGRAM]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/program-architecture.md
[F-RANGE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/include/forge/guest_range.h
[F-RECOVERY]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/recovery.cpp
[F-REGISTRATION]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/core/registration.cpp
[F-RTP]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/runtime-provider-architecture.md
[F-RTP-REF]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/research/multi-image-reference-qualification.md
[F-RUNTIME]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/docs/runtime-architecture.md
[F-RUNTIME-BUILD]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/CMakeLists.txt
[F-SERVICE-LOCATION]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/service_location.h
[F-SERVICE-MEMORY]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/include/forge/service_memory.h
[F-STARTUP]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/startup.cpp
[F-STARTUP-INFO]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/compat/win32/startup_info.cpp
[F-TEST-EVIDENCE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/tests/differential/evidence.py
[F-TLS-STATE]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/compat/process_state.h
[F-TOKENS]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/runtime/src/core/runtime.cpp
[F-VERIFY]: https://github.com/RecastIR/forge/blob/e8af5f58163481a0e310280f3bc47aab4fec3eea/compiler/src/lift/lift.cpp#L1222-L1232
[P-ARM-ABI]: https://github.com/ARM-software/abi-aa/blob/c51addc3dc03e73a016a1e4edf25440bcac76431/aapcs64/aapcs64.rst
[P-INTEL-STATE]: https://cdrdv2-public.intel.com/929351/253665-093-sdm-vol-1.pdf
[P-INTEL-XGETBV]: https://cdrdv2-public.intel.com/929356/334569-093-sdm-vol-2d.pdf#page=39
[P-LLVM-ATOMICS]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/Atomics.md
[P-LLVM-LANGREF]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md
[P-LLVM-UB]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/UndefinedBehavior.rst
[P-MS-ARM]: https://learn.microsoft.com/en-us/cpp/build/arm64-windows-abi-conventions?view=msvc-180
[P-MS-SYSTEM]: https://learn.microsoft.com/en-us/windows/win32/api/sysinfoapi/nf-sysinfoapi-getnativesysteminfo
[P-POWER]: https://openpowerfoundation.org/specifications/isa/
