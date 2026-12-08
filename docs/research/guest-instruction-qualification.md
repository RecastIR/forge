# Guest instruction semantics, coverage and qualification (CPU.3a)

## 1. Recommendation and status

**Qualify a declared instruction form and its observable obligations, using the
existing Forge runners. Do not assign a certification percentage to the current
instruction set.** The implementation has useful typed integer semantics, explicit
admission, independent references and regression receipts. Its coverage is spread
across tests with different observation boundaries. A successful return-value test
does not establish all register, flag, memory, fault or transition effects of the
instructions it executes. [F-CPU0] [F-DESIGN] [F-NATIVE] [F-DIFFERENTIAL]

The immediate architecture is a reviewable association between admitted forms,
required observations and existing cases. Extend an observer only for a concrete
missing claim. Keep direct x86-to-LLVM lowering and the current execution ABI. A
second instruction IR, CPU plugin system or full architectural context has no
demonstrated consumer in this investigation. The proposals in the **CPU-QD1–12
ledger** remain subject to maintainer acceptance. This task treats CPU-D9 as the
instruction-support acceptance obligation requested by the maintainer; it does
not rewrite the historical status of that proposal in CPU.0a.

Windows x64 → macOS ARM64 is the sole implementation target. Linux x64 execution
in the pilot is a supplementary hardware reference for the selected ordinary
integer sequences, not Windows platform evidence or a supported Forge host.
Original probes and research-only validation do not expand production admission.

### Deliverables and reading order

| Artifact | Purpose |
| --- | --- |
| [Support inventory](guest-instruction-qualification/support-inventory.md) and [machine-readable inventory](guest-instruction-qualification/support-inventory.json) | Reproducible bounded admission categories, restrictions, source paths and evidence gaps |
| [Coverage matrix](guest-instruction-qualification/coverage-matrix.md) | What each existing test layer observes and what can be reused |
| [LLVM audit](guest-instruction-qualification/llvm-audit.md) | Representative lowering obligations and exact LLVM-version boundaries |
| [Pilot and reproduction](guest-instruction-qualification/README.md) | Original cases, actual outcomes, negative controls, costs and retained evidence |
| [Source inventory](guest-instruction-qualification-sources.json) | Pinned Forge/upstream identities and dated primary documentation |
| Sections 12–13 below | Proposed decisions and ordered implementation work |

These artifacts distinguish source inspection, historical observations, fresh
execution and proposals. A file hash establishes identity, not semantic
correctness. An ordinary CI pass validates the revision and existing tests; it
does not fill every gap in the coverage matrix. [F-EVIDENCE]

## 2. Baseline and execution restrictions

The investigation starts at `main`
[`34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`](https://github.com/RecastIR/forge/commit/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f),
including merged PR #62 (CPU.0/CPU.0a), #60 (COMP.1/COMP.1a) and #61 (IO.1a).
The pinned source inventory is the authority for source claims. Capture receipts
identify their own producer revisions, hashes, environments and configurations;
they are not relabelled as observations of this initial revision.

| Input | Baseline used and limitation |
| --- | --- |
| CPU.0/CPU.0a | Merged report at the investigation baseline; its original audit remains `e8af5f58163481a0e310280f3bc47aab4fec3eea` |
| COMP.1/COMP.1a | Merged report; Daisy remains `886245e9339aed815387677f688b4e1a5dc1ec1a`. No new Daisy execution or imported tests |
| EXEC.1/EXEC.2a | Preserve existing terminal outcomes, lifetime and partial-effect boundaries; EXEC.2a results retain their original tested revision |
| MEM | Preserve one address authority, current access restrictions, accepted MEM-Q11 crossing-load direction and MEM.3 retry obligations |
| LLVM | Build accepts stable LLVM 23.x; configured CI/quality version is **23.1.5**. Version-sensitive source audit uses LLVM commit `392dfff97d29b59d77e5cac6d4b6ef2585fe7117`, the inherited 23.1.5 pin |
| Unicorn | Repository dependency `2.1.4`; upstream tag resolved to `8028ec436f2d9376525352dd38ed9ed6b9f6be10`. Installed execution identity is recorded separately |
| Intel architecture | SDM revision 093, September 2026: volumes 1, 2A and 2B; exact URLs and relevant sections in the source inventory |
| Local workspace | Linux x86_64; no configured LLVM 23 compiler, CMake or macOS SDK at start. GCC hardware-reference execution is separately identified in the pilot |

[F-LLVM-CONFIG] [F-CI-HOST] [F-REQUIREMENTS] [P-LLVM-LANGREF]
[P-INTEL1] [P-INTEL2A] [P-INTEL2B]

### Concurrent main update during capture

While the pilot was running, main advanced to
`b2a44e51a89b0093dcbe1584e7ca401eb0993846` through MEM.2a.3 PR #59. The corrected
hosted producer is the actual merge checkout
`9e6d5b325b09b059ccfb9f59c25bf6e1d9699107`, combining that main revision with
research producer `b17363016f15c44d153c60cf4c5225f21f1675ee`.
The [applicability addendum](guest-instruction-qualification/main-update-applicability.md)
records the separate source inspection. All 39 instruction-support source
identities remain unchanged; runtime page-state changes are not relabelled as
observations of the original baseline.

The source inventory retains its original 82 Forge identities at `34ce8ca` and
adds 25 separately pinned identities for the main-update diff. CPU.0/COMP.1's
inherited baselines, the 49-category inventory and historical EXEC evidence are
not advanced. Each new receipt identifies its own actual producer and production
tree objects. Source applicability and the scope of the narrow leaf pilot remain
distinct from qualification of changed managed-memory behavior.

Current execution restrictions matter to qualification: initialized concrete
inputs and permitted opaque-preservation operations; admitted Win64 leaf or
managed entry; validated recovered control flow; protected guest returns and
stack-origin checks; supported memory ranges; no general same-process concurrent
guest execution; terminal fault propagation without guest exception dispatch or
general instruction resumption. Optional capability advertisement, FP/SIMD,
general context inspection and dynamic retry cannot be inferred from a passing
integer case. [F-CPU0] [F-EXEC] [F-EXEC2] [F-MEM] [F-PROGRAM]

## 3. Support and coverage identity

### 3.1. A form is a semantic obligation, not a mnemonic

The proposed identity is the tuple **ISA/mode + encoding/operand form + widths +
prefix/extension profile + addressing class + execution restrictions**. A case
then supplies exact bytes, initialized values, memory and a boundary. A practical
record can say `ADD, r8←r8+r8, x86-64, no LOCK, concrete inputs, leaf`, while its
case identifies the actual registers and byte sequence. An LLVM opcode name is a
useful decoder binding, not a stable architectural identity. [F-INTEGER]
[F-OPERANDS] [F-CFG]

| Dimension | Split evidence when this changes |
| --- | --- |
| Encoding/operands | Source/destination roles, immediate extension, high-byte/REX legality or destructive versus nondestructive behavior |
| Width/alias | Truncation, upper-register preservation/zero extension, flag sign bit, count mask or memory extent |
| Addressing | RIP-relative versus base/index arithmetic, displacement/scale, segment selection, address-size behavior |
| Prefix/profile | LOCK atomicity, REP progress, operand/address override, feature or enablement requirements |
| Architectural effects | Written/preserved/undefined flags, DF, implicit operands and control destinations |
| Memory/faults | Read versus write/RMW, permitted alignment/crossing, first fault and partial commitment |
| Execution context | Leaf, managed process, recovered call, native service or guest callback with distinct ownership/preservation rules |
| Preconditions | Available flags, register/byte origins, initialized memory, valid stack and recovered destinations |

**Evidence sharing is justified by an unchanged semantic path plus cases that
exercise its parameters.** Boundary enumeration across widths can qualify one
parameterized arithmetic rule. It does not automatically qualify decoding all
aliases, sign-extending immediates, an address calculation, a memory fault or a
LOCK-prefixed encoding. Record the shared obligation and separately cover the
form-specific admission and observation. Avoid requiring duplicate exhaustive
arithmetic vectors for two encodings that differ only in a separately qualified
decoder mapping; avoid declaring them equivalent solely because one helper is
called. [F-DESIGN] [F-INTEGER] [F-LIFT]

### 3.2. Statuses are independent dimensions

| Status | Evidence needed |
| --- | --- |
| Recognized | Decoder identifies the bytes in the selected ISA/mode |
| Admitted | All applicable operand, prefix, CFG, proof, memory and entry checks accept this form/context |
| Qualified | Every required observation for an explicitly bounded claim has applicable evidence at named configurations and references |
| Partially qualified | Relevant evidence exists, but named required observations or configurations are missing |
| Restricted | Admission is conditional on narrower forms, contexts, initialization, alignment or effects |
| Unsupported | An intentional rejection is established; keep its negative test |
| Unknown | The investigation has not established the particular combination |

A restricted form may also be admitted and partially qualified. Do not flatten
these facts into one success boolean. Decoder recognition and guest-visible
advertisement are separate facts; CPU.1 consumes semantic/profile evidence before
making a capability promise. Source-observed admission is distinct from a fresh
successful lift of a specific specimen. [F-CPU0] [F-COMP]

### 3.3. Bounded denominator

The support inventory enumerates reviewed selector/behavior categories and their
restrictions. It explicitly leaves the cross-product of all legal byte spellings,
register assignments, immediates, addressing details, contexts and proof states
unenumerated. Category count is useful for review completeness only. There is no
defensible overall “percent of x64 certified” in this work.

For incremental work, use two denominators: **newly requested form obligations**
in one support PR, and **the fixed enabled case/configuration/observation matrix**
in a suite. Both are finite and reviewable. Counts of cases, vectors, fields and
configuration executions are reported separately. A failed or unavailable required
row stays in its denominator. A legitimate non-applicable effect needs a reason;
it cannot be removed after observing a mismatch. [F-COVERAGE]

## 4. Implementation and test architecture

The source route is LLVM MC recognition → prefix/operand validation → recovered
CFG and call evidence → register/flag/origin and memory proofs → LLVM lowering →
runtime access and transition helpers → final artifact admission. These checks
compose; membership in an integer selector alone is insufficient. Full executable
admission additionally depends on PE/image/import/startup contracts that are not
properties of an instruction. See the detailed [support
audit](guest-instruction-qualification/support-inventory.md). [F-RECOVERY]
[F-CFG] [F-INTEGER] [F-LIFT] [F-EXECUTABLE]

There are justified multiple views of the same instruction: decoding,
availability transfer, origin/address transfer, call summaries, effect lowering
and test expectations. Their contracts must agree, but independently derived
test expectations must not simply call Forge's implementation. The actionable
duplication risk is a new form added to one view without the others. A shared
typed form/width descriptor is useful where existing consumers already use it;
a universal IR is not demonstrated as the solution. [F-INTEGER] [F-CALL-FLOW]
[F-DESIGN]

The [coverage matrix](guest-instruction-qualification/coverage-matrix.md) records
each layer's initialization, oracle, observations, optimization scope, failures,
controls and blind spots. The principal reuse decisions are:

- Keep `integer_semantics` for fast helper and defined-flag rules, with separate
  independent expected values and form/admission tests.
- Keep `native` and its baseline/O2 distinction for formula-based native behavior.
  Keep the existing **`differential` identity** for Unicorn comparisons; its current
  native comparison uses optimized IR only and primarily observes RAX.
- Reuse the general function differential's **Wine** receipts and the separately
  scoped native Windows executable/reference observations, exact input identities,
  fresh output publication and stage classifications for qualified target claims.
  A Windows CI job does not establish native Windows reference coverage for every
  general function fixture.
- Reuse EXEC.2a's bounded private observers for committed stores, REP progress,
  terminal propagation and lifetime-safe inspection. Do not read every execution
  slot as an architectural snapshot.
- Preserve the reviewed coverage baseline and **`regression-gate`**. New opt-in
  research evidence neither replaces those checks nor supplies missing standard
  stage receipts.

[F-UNIT-INTEGER] [F-NATIVE] [F-DIFFERENTIAL] [F-EXEC2] [F-CI]

## 5. Minimum architectural observations

### 5.1. Claim-specific observations

Use a declared observation projection at a named boundary, not another writable
execution-state owner. The schema is ISA-specific data carried by existing case
and receipt mechanisms. The actual values must be read or derived through a
qualified observer; a field's presence in `forge_rt_execution` does not establish
that its value is current. [F-PROCESS] [F-CONTEXT] [F-EXEC]

| Observation | Minimum requirement for a claim involving it |
| --- | --- |
| GPRs and aliases | Full containing-register value for a partial write, initialized input bits, expected changed and preserved portions; independently observe relevant non-destination registers |
| Arithmetic flags | Defined output bits and preserved input bits; source-backed per-case definedness; distinguish unavailable proof facts from arbitrary observed hardware bits |
| DF | Initialization, direction-dependent address/progress effects and required restoration at the declared ABI boundary |
| Instruction/continuation | Exact input bytes and guest RVA; reached successor/return identity, completion marker or existing validated return proof; do not substitute a source label for runtime fault attribution |
| SP and stack | Initial/final relative SP, slot widths/contents, protected return/origin requirements and frame/callback boundary |
| Memory | Initial bytes and permissions, required read/write extents, resulting bytes and untouched sentinels; preserve separate aliases to the same storage where relevant |
| Fault | Outcome class, access intent, failing address, instruction/event attribution where available, first failure and presence/absence of later effects |
| Partial effects | Earlier committed bytes and metadata, progress registers, pending event and whether retry/resumption is permitted |

A final memory digest cannot prove that an extra read never happened, that an
intermediate store was not visible or that an RMW was atomic. Use an existing
checked-helper observer, guarded range or CPU.4-approved event/observer scenario
when the claim needs those facts. Similarly, packing flag bits into RAX is a
useful narrow sequence observation but not full-state certification; the packing
instructions and their preservation rules are part of the case. [F-MEM]
[F-EXEC2] [F-MEMORY]

The later [MEM.2a.3 applicability review](guest-instruction-qualification/main-update-applicability.md)
provides a concrete example: logical backing realization can be published before
the machine store occurs. Observe that metadata and the changed bytes separately;
one cannot serve as proof of the other.

Future FP/SIMD work must declare lane widths, upper-lane behavior, NaN payload and
sign rules, rounding mode, exception/status/control bits, denormal handling, x87
stack/tag/precision state and transition preservation. None is represented as
qualified by these integer cases. Add only the state needed by a concrete
admission request, under CPU.2/EXEC ownership. [F-CPU0]

### 5.2. Observation boundaries

| Boundary | Present mechanism and proposal |
| --- | --- |
| Individual instruction completion | No general native instruction-step snapshot. For a narrow claim, end a carefully constructed sequence immediately after exposing its required effects; qualify the exposure code |
| Sequence completion | Input/output harness, bounded run, declared successor and exact result fields; detects dependencies the isolated helper misses |
| Function return | Existing i64 wrappers, SP/return validation and preservation harnesses. ABI-observable return does not expose all transient guest values |
| Native service transition | Existing catalogue/adapter and managed invocation ownership; observe only the state its contract requires and keep service mutation/callback effects visible |
| Guest callback | Nested invocation/stack limits, preservation and terminal propagation; reuse callback tests before introducing additional state inspection |
| Terminal fault | Production tagged outcome plus EXEC.2a's private live-owner observations; no implicit right to resume and no claim that flag slots are coherent |
| Internal memory-event retry | CPU.2/EXEC specify the pending uncommitted event and live state; MEM.3 supplies fresh authority and retry realization. Qualify no replay of prior effects, correct stack/origin/protected-return metadata and successful/failing growth separately |

[F-NATIVE] [F-EXEC2] [F-EXEC] [F-CPU0] [F-MEM]

For PUSH/LEAVE and REP-like operations, a saved SP or a partially advanced
register set may be working state rather than the state after a completed
instruction. The observer must identify that phase. A retry may retain sufficient
native-local values for the one pending memory event without materializing a
complete CPU context. CPU.3 supplies evidence for that specific contract; it
does not choose a retry or exception architecture. [F-CPU0]

## 6. Definedness and comparison policy

**Comparison rules are inputs to qualification. They are not tuned after a
failure.** Review the rules against the primary ISA specification, selected
profile and case preconditions before execution. Preserve raw observations,
including excluded bits, so a later dispute can be investigated. [P-INTEL1]
[P-INTEL2A] [P-INTEL2B]

| Situation | Proposed rule |
| --- | --- |
| Defined output | Compare it exactly, or through a declared lossless relation for addresses/identities |
| Preserved bit/register/byte | Compare against its initialized value, including aliases outside the destination width |
| Architecturally undefined output | Exclude only that output under the specific instruction/count/mode condition; cite the instruction definition |
| Unspecified/reserved bits | Apply the architecture/profile rule; do not assume all implementations choose zero or preserve them |
| Implementation-defined outcome | Name the implementation/profile choice and evidence; a native observation is one choice, not a universal mandate |
| Uninitialized input | Reject the case or establish a separate admitted opaque-preservation claim; never seed it silently from host state |
| Nondeterminism | Bound the allowed relation and repeated observations, or defer the instruction. Unsupported timer/random instructions are not added for this pilot |
| Several valid outcomes | Compare membership in a source-backed admissible relation, keeping the selected outcome visible |
| Reference disagreement | Keep both records, classify unresolved disagreement and consult specification/errata and a second independent mechanism |

Examples anchoring the policy: ADD defines its arithmetic status flags; ordinary
32-bit register results zero-extend while 8/16-bit writes preserve the containing
register's upper portion; shift counts and flag definedness depend on width and
effective count. A zero-count case cannot use the nonzero-count flag mask. A
defined mismatch cannot be masked away to match an emulator. [P-INTEL2A]
[P-INTEL1] [P-INTEL2B]

For each comparison mask, record its owning form, source section, predicate over
case inputs, included bits and excluded-bit justification. The validator must
derive/check the required mask independently of the observed output; mutating a
mask to drop a defined bit must fail even when the changed bit would otherwise
be ignored. For preserved state, the required set includes preservation checks,
not only newly written outputs.

Architectural undefined state is different from **LLVM `undef`, poison and
undefined behavior**. An architecture allowing an unconstrained flag value does
not authorize poisoning a branch, pointer or whole program. `freeze` can choose
a stable arbitrary IR value but does not restore a missing architectural fact or
prove a state is initialized. Forge's opaque preserved-origin mechanism is
separately constrained by its proof checks. See the pinned [LLVM
audit](guest-instruction-qualification/llvm-audit.md). [P-LLVM-UB]
[P-LLVM-LANGREF] [F-CONTEXT]

## 7. Independent references and disagreement

Use a claim-dependent hierarchy, not one universally trusted engine.

| Reference | Suitable role | State, faults and limits | Availability, cost and provenance |
| --- | --- | --- | --- |
| Native Windows x64 | Primary platform/ABI observation and ordinary instruction behavior on the recorded CPU | Can expose state through an original harness; faults require an explicit observer. OS, CPU features, enablement and microcode can matter | Existing Windows jobs; record OS/CPU/toolchain/binary/runner, timeout and raw outcome. Startup/transfer costs favor batching |
| Unicorn 2.1.4 | Fast deterministic x64 instruction/sequence reference with explicit mapped memory and state | Register access and code/memory/invalid-access hooks exist. MMU hooks may split accesses; emulator errors are not automatically Windows exception records | Existing pinned test dependency. Record core/binding/CPU model and reset policy, not just package name; batching is inexpensive after setup |
| Primary ISA documentation | Defines obligations, valid encodings, flags, faults and allowed outcomes | Text is a specification, not an executed oracle; version and applicable processor profile/errata remain explicit | Pin document revision/section. Independently review the extraction into case expectations |
| Independently derived arithmetic | Exact bounded bit-vector/result/flag checks and useful third vote | Not independent if it reuses Forge's semantic helper; cannot establish native fault delivery or OS behavior | Cheap, portable and suitable for local tests; bound widths and avoid source-language UB |
| Linux x64 hardware | Supplementary ordinary integer/alias/stack sequence behavior for this pilot | Does not establish Windows services, exceptions, ABI entry policy or platform state | Available locally; explicit Win64-register bridge and original code, with host identity retained |
| Other emulators/lifters | Secondary dispute investigation | Shared lineage or translation strategy can correlate bugs; breadth and fault behavior need separate audit | Separate opt-in pinned environment and licensing review; no imported tests or implementation in this PR |

[P-UNICORN-API] [P-UNICORN-X86] [P-UNICORN-README] [F-NATIVE]
[F-DIFF-README] [P-MS-ABI]

The existing Rosetta/Wine AF discrepancy documented in Forge's differential
guide is a concrete reason to keep disagreements visible rather than treating a
reference's popularity as proof. The inherited Daisy comparison similarly uses
reported, bounded state comparisons and Rosetta provenance; its historical
counts do not define Forge's denominator or qualify the final Daisy pin.
[F-DIFF-README] [F-COMP]

Resolution order is: verify identical bytes/state/observations and completion;
check case preconditions and mask rules; minimize without changing those rules;
consult the applicable instruction specification; compare another independently
implemented mechanism or native CPU; classify a Forge defect, reference defect,
invalid case, documented permissible difference or unresolved discrepancy.
Never silently select whichever oracle agrees with Forge. An unresolved required
effect blocks the new support claim while leaving the original evidence intact.

### Licensing and redistribution

Unicorn's pinned README identifies GPLv2 and its repository retains COPYING and
component notices. This task uses the existing dependency as an external test
reference and incorporates no Unicorn implementation or test cases. Treat
redistribution, vendoring and copied fixtures as separate reviews of the exact
material and notices. Native Windows execution uses the existing licensed hosted
environment; no Windows system binaries are redistributed. Intel/LLVM/Microsoft
documentation is cited, with original probes and independently written expected
formulas. No general legal compatibility conclusion is made. [P-UNICORN-README]
[P-UNICORN-LICENSE]

## 8. Cases, generation, sequences and replay

### 8.1. Minimum case identity and reuse

| Fact | Existing carrier or smallest extension |
| --- | --- |
| ISA/mode/profile and execution scope | Existing manifest/fixture contract; add a narrowly scoped research sidecar where no architectural fields exist |
| Original instruction bytes and entry/extent | PE hash, fixture/export/RVA plus retained selected bytes/disassembly; assembly source alone is insufficient after toolchain changes |
| Initial state and memory | Ordered inputs, setup code identity, explicit initialization/permission/alias contract; extend with only required fields |
| Expected admission | Existing structured diagnostic and stage status; distinguish decoder, proof, entry and target build rejection |
| Required observations and definedness | Reviewed per-case obligation map and comparison policy; not implicit in a stdout string |
| Oracle/Forge producer | Existing source/tool/binary hashes and stage receipts, plus reference CPU/model where relevant |
| Optimization | Separate baseline and O2 records, exact passes/codegen flags and runtime/link identities |
| Limits and completeness | Existing bounded subprocess/deadline/stream mechanisms, exact row count/IDs and completion checks |
| Failure replay | Exact immutable input bundle, raw expected/actual and source identities; do not overwrite a failed capture |

[F-MANIFESTS] [F-DIFFERENTIAL] [F-TEST-EVIDENCE] [F-EVIDENCE]

The existing manifest v1 describes a program invocation and exit/stream
expectations; it has no general register/definedness/initial-memory fields. The
pilot uses that concrete limitation to retain a small experiment-specific
observation/identity receipt alongside existing helpers. It is **not** a proposed
new cross-project case protocol or replacement for differential manifests. Before
production integration, add the smallest optional form-to-case association to
existing tooling and keep old manifests valid. Hash comparison policy and input
state as well as executable bytes: stale expected values with a fresh binary are
still stale evidence.

### 8.2. Input generation

| Method | Recommended use | Guardrail |
| --- | --- | --- |
| Hand-authored cases | First form, regression and diagnosis; explicit byte/operand relationships | Few cases cannot represent all values or forms |
| Boundary enumeration | Carry/sign/overflow, zero, extrema, alias and shift-mask edges | Enumerate relevant dimensions and preserve initialization; use mathematical integers in expected calculations |
| Seeded random inputs | Extend a known admitted form after boundary cases | Record seed, generator revision, corpus size and concrete failing inputs; seed alone is insufficient |
| Combinatorial operands | Register classes, high-byte versus REX, immediate extension, base/index overlap | Generate within validated encoding/profile constraints; cover pairwise interactions only where justified |
| Generated sequences | Producer/consumer flags, aliases, joins, spills, calls and faults after effects | Maintain a typed available-state/precondition model; do not generate mostly proof-invalid programs |
| Property-based tests | Invariants such as unaffected register/byte preservation, count masking and equivalent encodings | Metamorphic agreement is supplementary: two paths can share the same bug |
| Differential fuzzing | Optional bounded nightly/explicit campaigns after reset and replay are reliable | Separate generation rejection from execution failure, cap runtime/storage and retain minimal original failures |

No broad generator or fuzzing service is introduced. A generator should report
requested/admitted/rejected cases by reason. A rejection-heavy run is a generator
quality signal, not increased semantic coverage. Valid encoding is necessary but
not sufficient: initialized flags, safe stack geometry, pointer origins and
recovered control flow also constrain Forge's current profile.

### 8.3. Instruction and sequence evidence complement one another

An isolated ADD can establish wrapping arithmetic and defined flag production.
It cannot establish that a later conditional branch consumes the right flags
after a MOV, that a partial-register write preserves the full address used by a
load, or that a spill restores an opaque incoming register with its byte origins.
Use both direct result/flag cases and short producer/consumer sequences. [F-LIFT]
[F-CALL-FLOW] [F-NATIVE]

Required sequence families for applicable support expansions include partial
write → full read; arithmetic → flag-preserving instructions → Jcc/SETcc/CMOV;
shift at effective counts 0/1/boundaries; flag preservation across joins/calls;
spill/reload with origin checking; repeated stores with progress; callback/service
preservation; and successful effect → fault → no later effect. Multi-instruction
O2 cases are essential because optimization can combine or remove operations
across guest boundaries. Memory ordering and retry cases use CPU.4/MEM/EXEC
contracts rather than a new qualification-owned memory policy.

### 8.4. Failure reproduction and reduction

Retain original bytes, initialized state/memory, source and generator identities,
seed, expected admission, exact observations, mask policy, raw streams/status,
oracle and Forge revisions/binaries, host/toolchain, baseline/O2 artifact hashes,
execution limit and failure stage. Retain generated IR when diagnosing lowering
or optimization; retain enough commands and inputs to regenerate an artifact
whose hosted binary may expire. A build log without the original input is not a
reproducer. [F-EVIDENCE] [F-DIFFERENTIAL]

Start reduction manually: remove irrelevant instructions/inputs, shrink values
to relevant bit boundaries and simplify addresses while rerunning the original
failure predicate. Preserve flag availability, initialized bytes, return safety,
aliasing, fault phase and the original required observation. Reduction that turns
a wrong result into an admission rejection or changes a defined flag to undefined
has not preserved the defect. Keep the original case even after producing a
smaller one. Automated dependency-aware sequence reduction is deferred until a
generator and recurring failures justify it.

## 9. LLVM correctness boundaries

Three separate obligations apply:

1. **Guest semantics:** the selected instruction has the specified values,
   defined/preserved state, effects and fault behavior in its admitted profile.
2. **IR representation:** those rules are expressed using valid LLVM operations,
   alignments, object/lifetime assumptions and attributes for all admitted inputs.
3. **Optimization and target execution:** the stated pass pipeline, ARM64 code
   generation, link and runtime preserve those observations.

The [LLVM audit](guest-instruction-qualification/llvm-audit.md) traces ordinary
wrapping arithmetic, widened/masked shifts, signed multiplication, pointer/GEP
construction, poison/freeze, explicit alignment, helper calls, dead-effect
elimination and the restricted atomic path. A verifier pass addresses structural
validity; helper unit tests address only selected semantics; neither substitutes
for native optimized execution. [F-INTEGER] [F-MEMORY] [P-LLVM-LANGREF]

Keep baseline and O2 results separately even when their outputs agree. Record
both the IR pass pipeline and code-generation optimization: “baseline IR” does
not imply machine code generated with all optimizations disabled. The existing
integration drivers invoke `llc` with its default code-generation behavior;
production command configuration must be identified separately. Requalify the
affected corpus on LLVM/toolchain changes, changed alignment/alias attributes,
helper effect summaries and transformation of faulting operations. [F-NATIVE]
[F-DIFFERENTIAL]

Preservation of an observable checked fault, partial store or callback transition
must survive O2 without relying on an instrumentation call that accidentally
prevents the disputed motion. Compare instrumented and uninstrumented optimized
IR when private instrumentation is used, following EXEC.2a's approach. CPU.4
owns event requirements; MEM owns access authority; CONC owns future shared
observers. This research selects no new memory-ordering policy. [F-EXEC2]
[F-MEM] [F-CPU0]

## 10. Bounded pilot and costs

The [pilot record](guest-instruction-qualification/README.md) is authoritative for
exact commands, original cases, raw receipts, reference identities, outcome
counts, negative controls and measurements. It exercises five semantic
categories: arithmetic with defined flags, partial-register aliases, masked
shift counts, flag-dependent sequences and a bounded stack memory effect.

The target capture checks admission on the actual Forge path; a source selector
or mnemonic count supplies only an expectation until that stage runs.
Unsupported or failed specimens remain recorded rather than being implemented
or removed to complete the pilot. The observation projection
is deliberately bounded: it does not establish full GPR capture, every memory
event, native fault delivery, callbacks, instruction restart, FP/SIMD or another
guest ISA. Existing EXEC.2a evidence supplies a separately identified precedent
for terminal partial effects, not new pilot execution of those cases.

The initial hosted producer exposed a concrete admission distinction: its
functions were structurally marked liftable, but `forge lift` rejected the DLL
container before instruction execution. The retained Darwin and dependent
Windows attempts contain zero semantic observations. The corrected test producer
uses an EXE for Forge and a sibling DLL for Windows, requires identical function
bytes and records both image identities. This changes the specimen container,
not production support. The [attempt record](guest-instruction-qualification/README.md#attempt-record)
retains the failure and distinguishes it from subsequent execution evidence.

The corrected comparison completed at producer
`9e6d5b325b09b059ccfb9f59c25bf6e1d9699107`: **seven functions, 464 vectors and
2,320 scalar observations across five configurations**, with no mismatch in the
declared projections. The [completed comparison](guest-instruction-qualification/README.md#completed-comparison)
binds the actual tools, hosts, EXE/DLL byte relation and raw receipts.

| Configuration | Observations | Result |
| --- | ---: | --- |
| Forge baseline LLVM IR → ARM64 | 464 | Passed |
| Forge O2 LLVM IR → ARM64 | 464 | Passed |
| Unicorn 2.1.4 x64 | 464 | Passed |
| Native Windows x64 | 464 | Passed |
| Supplementary native Linux x64 | 464 | Passed |

Each selected capture rejected all ten original comparator/provenance control
types. Those v1 backend controls targeted each capture's first available backend;
they did not independently exercise baseline, O2 and Unicorn. CPU.3a.1's separate
[supplemental validation](guest-instruction-qualification/README.md#cpu3a1-supplemental-validation)
now binds applicable execution stages, artifact identities, inputs and observations,
checks reference/toolchain applicability independently of identity digests, and
exercises every selected backend. Its new control executions are validation
results, not additional instruction observations. All six original receipts and
their producer identities, catalogs, outcomes and control fields remain unchanged.
The earlier Linux capture is retained separately; initial failed hosted attempts
contribute zero observations. The corrected hosted run also passed its ordinary
regression gate. These results qualify only the named projections, exact bytes,
inputs and environments. They do not promote any of the 49 whole categories to
qualified status. In particular, O2 eliminates the pilot's private stack memory
operations into a scalar result: the memory claim is readback equivalence, not
an observed native write-set or preserved fault boundary.

The experiment records reference execution, translation, baseline/O2 native
compilation and execution, total capture duration and retained evidence size
where the stage runs. Unavailable stages have no fabricated timing or passing
result. Costs describe this small corpus on its recorded host, excluding ordinary
CI provisioning unless stated. They do not predict a whole-ISA campaign or large
application compilation; BUILD consumes stage measurements with their workload,
toolchain and caching conditions intact.

The [measured stages](guest-instruction-qualification/README.md#measured-capture-costs)
include 0.193 seconds for seven lifts, 0.238 seconds for verification/O2,
0.567/0.506 seconds for baseline/O2 code generation and linking, and
0.028/0.029 seconds for their native runs. Complete Darwin, Windows and Linux
captures took 8.804, 4.875 and 1.213 seconds respectively. Their sum is not CI
wall time and excludes provisioning and the ordinary Forge build. The three
selected raw receipts occupy 286,937 bytes; all six retained receipts occupy
469,980 bytes. These single measurements justify evaluating small batches in
existing producers; larger campaigns still require workload-specific budgets.

The implemented sensitivity controls corrupt arithmetic, defined flags, register
preservation and the observed memory projection; change the fixed flag-observation
declaration; omit/skip execution; and substitute stale inputs or reference
identities. Changing the declaration is rejected against the fixed case policy.
The pilot compares every returned bit exactly and applies no result mask, so
this control does not qualify an arbitrary architectural mask engine. A future
comparator that applies masks must separately demonstrate rejection of a mask
that suppresses a defined mismatch under the input-dependent policy in §6.
Reused standard negative tests remain distinct from pilot controls. A comparator
control demonstrates detection of a corrupted observation or binding, not an
intentionally introduced production miscompilation.

## 11. Incremental integration and multi-ISA boundaries

### 11.1. CPU-D9 during ordinary development

A support-changing PR should contain a compact acceptance record:

1. Exact added forms/widths/prefixes and restrictions, with neighboring forms that
   remain rejected and the changed admission/proof/lowering paths.
2. Obligations for values, preservation, flags, memory/faults and transitions;
   cite why an obligation is non-applicable where appropriate.
3. Existing or new case IDs and configurations satisfying each obligation, with
   independent reference/expected-value identities and controls.
4. Actual outcomes and applicable evidence; name unresolved or unavailable
   required observations before support is considered accepted.
5. Updates to the bounded form association and the reviewed enabled-case baseline
   whenever its matrix changes; no deleted/disabled case hidden in a count.

This is initially a review requirement using existing documents and manifests.
It need not block unrelated work while every existing instruction is backfilled.
For a changed/new form, a missing required observation blocks that support
expansion or keeps it on an explicitly isolated experiment. Existing admitted
forms retain their current restrictions and visible evidence debt; no automatic
claim of retrospective certification follows from grandfathering them.
[F-CPU0] [F-DESIGN] [F-COVERAGE]

For example, the [pilot's `cpuq_add8`](guest-instruction-qualification/pilot.s)
can supply evidence for the byte result and
six defined arithmetic flags of its exact ADD sequence. It does not observe the
upper bits of RCX after ADD, every unaffected register, or every byte-register
encoding. The separate MOV alias probes do not establish ADD's preservation
effects by association. A support PR claiming the complete ADD-byte form must
associate those remaining obligations with suitable cases or leave them visibly
unqualified. The form record names the obligation; its case record names the
specific bytes, inputs, reference and configuration that establish it.

### 11.2. Execution tiers

| Tier | Proposed contents | Gate and cost policy |
| --- | --- | --- |
| Fast local | Source/admission association checks, integer/proof units, case validation, deterministic boundary subset and comparator controls | Required for affected work; no network/reference capture dependency for hermetic checks |
| Standard PR | Existing native/differential/Windows/executable/regression stages plus applicable bounded form cases, baseline/O2 where claimed | Preserve current three ordinary macOS allocations and stage ownership; add cases to existing producers after measuring them |
| Larger deterministic regression | Wider fixed boundary/operand/sequence corpus and qualified reference captures | Scheduled or explicit run only after measured runtime/storage budget; failures produce replay bundles |
| Extended randomized | Seeded campaigns on admitted forms, rotating larger corpora and optional second references | Opt-in until proven affordable and reliable; never substitute volume for the standard finite gate |
| Requalification | Affected semantic helpers/forms and relevant target/reference configurations after source, profile or toolchain changes | Source applicability is a trigger/filter, not proof of semantic equivalence; retain historical failures and runs |

Use the measured pilot stages to size bounded batches; no universal per-case
cost or whole-suite CI budget is established. Follow-up implementation must set
concrete budgets from representative target runs and preserve cold-build/
provisioning versus steady-state execution distinctions. Existing CTest
identities and regression receipts remain authoritative. [F-CI] [F-EVIDENCE]

Historical integrity, source applicability and current qualification remain three
different operations. Reuse `evidence_revisions.History`, observations and source
scope comparison. Changing a proof helper can invalidate evidence for more than
the visibly changed mnemonic; changing a reference can require checking both old
and new observations against the same case. Requalification produces a new
receipt instead of rewriting an older one. [F-EVIDENCE]

### 11.3. Reusable mechanisms and specialized semantics

| Responsibility | Proposed owner and current implementation approach |
| --- | --- |
| Case identity, scheduling and execution limits | Shared harness orchestration; ordinary functions and existing manifests |
| Stage outcomes, source identities and retained artifacts | Shared evidence mechanisms with explicit subject/profile fields |
| Failure classification | Common failed/unavailable/timeout/mismatch stages plus ISA/platform-specific detail |
| Replay and reduction bookkeeping | Shared immutable artifacts/commands; validity predicate supplied by the case owner |
| Instruction generation and encoding | Guest ISA/mode, using its decoder/assembler and admitted form constraints |
| Architectural state and definedness | Guest ISA/profile; ABI/platform adds transition/preservation requirements |
| Reference execution | Adapter for the selected ISA/platform and observation scope; record shared lineage |
| Native compilation/execution | Host backend/toolchain, reusing the actual Forge output path |

These are responsibilities, not prescribed interfaces. Another ISA can reuse
immutable case IDs and stage receipts without pretending its registers or flags
are x64 slots. Compile-time specialization or ordinary functions are sufficient
until a real second consumer demonstrates runtime dispatch needs. Costs include
new state schemas, valid-input generators, masks, references and fault models;
reusing orchestration does not remove those semantic costs or prove zero overhead.
[F-CPU0] [F-DESIGN]

## 12. Proposed decision ledger

| ID | Alternatives and recommendation | Evidence, limits and reconsideration |
| --- | --- | --- |
| **CPU-QD1 — Form identity/denominator** | Reject mnemonic/opcode percentages and an impractical all-encoding enumeration. Use a bounded architectural form/restriction inventory and exact per-PR obligation/case matrices | Support audit and CPU-D9. Unknown cross-products remain visible; split categories when an encoding/context changes semantics or evidence |
| **CPU-QD2 — Observation model** | Reject a second full execution-state ABI. Use claim-specific immutable projections at declared boundaries through existing harnesses/private observers | EXEC.2a and coverage matrix. Full context, fault PC or retry state requires CPU.2/EXEC work before that claim |
| **CPU-QD3 — References** | Prefer specification + independent arithmetic/Unicorn for bounded pure behavior and native Windows for platform claims; use another reference on disagreement | Pinned references and existing AF discrepancy. No universal oracle; reconsider CPU model/extension support and correlated implementations |
| **CPU-QD4 — Definedness** | Require source-backed input-dependent masks/relations reviewed independently of outputs; preserve raw excluded bits | Intel instruction rules and pilot declaration-mutation control; an arbitrary result-mask engine is not exercised. Revisit with FP, implementation-defined profiles or nondeterministic forms |
| **CPU-QD5 — Instruction/sequence** | Keep direct arithmetic/flag tests and short dependency/transition sequences; neither alone is sufficient | Existing arithmetic, branch, spill, call and EXEC fixtures. Expand sequences only for a concrete new obligation or reproduced defect |
| **CPU-QD6 — Generation** | Begin with original boundary cases plus small seeded valid-input sets. Defer a general fuzzer/generator | Existing native vectors and bounded pilot. Reconsider when accepted-form modeling and failure volume justify automation |
| **CPU-QD7 — LLVM** | Qualify guest rules, IR validity and native preservation separately; retain baseline/O2 evidence and exact codegen flags | LLVM audit, native drivers and EXEC instrumentation. Requalify on toolchain/pass/attribute/helper-effect changes |
| **CPU-QD8 — Evidence/reproduction** | Extend existing stage receipts and history/applicability helpers with narrowly required observation facts; require internal consistency between each applicable execution stage, artifact/configuration identity, actual input and semantic observation; retain failures and original producer/comparison contracts before reduction | CPU.3a.1 validates distinct native and in-process reference contracts, independently checks applicability and records supplemental controls without rewriting receipts. Missing or contradictory execution evidence cannot be compensated by a successful scalar result. Existing manifests lack raw architectural fields; new shared serialization requires a demonstrated incompatible consumer |
| **CPU-QD9 — CI tiers** | Preserve `differential`, existing producers and `regression-gate`; add bounded mandatory cases and opt-in larger campaigns based on measurements | Coverage matrix, pilot costs and three-allocation runner policy. Reconsider only with measured scheduling/storage pressure |
| **CPU-QD10 — Multi-ISA ownership** | Share scheduling/provenance/replay, specialize generation/state/definedness/reference/ABI/host execution. Use ordinary functions first | CPU.0 boundaries; no second-ISA execution evidence or measured specialization cost. Revisit with an actual consumer |
| **CPU-QD11 — Semantic representation** | Retain typed x86 descriptions, integer helpers and direct LLVM lowering. Add targeted consistency checks before considering a new IR | Source audit finds multiple legitimate semantic views and drift risk, not proof a universal representation is required. Revisit after a defect shows repeated irreducible disagreement |
| **CPU-QD12 — Adoption/gaps** | Gate new/changed support incrementally, keep existing coverage debt visible, preserve every enabled test and negative admission | CPU-D9 and regression baseline. Prioritize debt by real application/semantic risk; no blanket freeze or unsupported certification claim |

## 13. Ordered implementation roadmap

These are proposed bounded follow-ups, not new production work in CPU.3a. They
can proceed by consumer without waiting for every CPU research track to finish.

| Order / task | Scope and acceptance | Dependencies and exclusions |
| --- | --- | --- |
| **CPU.3b — Form-to-case association** | Add the smallest reviewable association for the currently changed forms and pilot categories; validate unique IDs, explicit restrictions, required observations and missing configuration rows; keep unknown remainder visible | CPU-QD acceptance; reuse existing manifests/evidence, no universal case schema or retrospective full-set certification |
| **CPU.3c — Reference reset and observation gaps** | Qualify deterministic Unicorn reset and selected preservation/flag observations; separate validated input provenance from target success so an independent reference can observe a failing target case; retain corruption/completion controls | Existing `differential` retained; preserve its O2 coverage and add baseline comparison explicitly. No broad full-state ABI |
| **CPU.3d — Sequence and LLVM regression slice** | Add short alias/flag/spill/call sequences and required native baseline/O2 comparisons; retain a replay bundle for any real defect | Depends on the particular form/observer, not all of CPU.2; do not repair unrelated production defects inside evidence refactoring |
| **CPU.3e — Fault/event consumers** | Qualify accepted MEM-Q11 crossing scalar loads and MEM.3 pending-event retry cases when their implementation is proposed: exact width, bytes, alignment, fault order/attribution, partial effects, no overread/replay and fresh authority | CPU.4/MEM and applicable CPU.2/EXEC contract. Stores/RMW/atomics retain their restrictions; no new ordering/resumption policy |
| **CPU.3f — Measured larger campaigns** | Add a bounded deterministic valid-input generator and opt-in random tier; measure setup/translation/native execution/storage, cap resources, retain seeds and failure inputs | Reliable replay/definedness and a demonstrated coverage need; no general reducer or second ISA until justified |

Any discovered production defect receives a separate immutable reproducer,
classification and follow-up fix with regression evidence. A research PR must
not quietly change semantics to make its pilot pass.

## 14. Validation and limits

Research validation checks source identities at their recorded revisions,
inventory accounting, case/comparison contracts, retained receipts and negative
controls. CPU.3a.1 separates integrity, historical provenance, pilot applicability,
semantic comparison and current qualification. The historical producer and its
comparison dependencies are loaded from recorded Git objects; missing history
or dependencies are incomplete evidence. A versioned supplemental report records
the stronger execution/artifact and applicability checks without overwriting any
historical receipt or negative-control result. New automated tests validate
retained structures without requiring native macOS or Windows execution.
The [pilot record](guest-instruction-qualification/README.md) records
exact commands and actual outcomes; the PR records hosted checks at their exact
head. `git diff --check` is required. Local formatter/lint attempts and missing
toolchains are recorded explicitly rather than labelled successful.

The deliverable does not certify all currently admitted forms, all registers or
flags, generalized fault state, instruction retry, concurrency, FP/SIMD, another
ISA or compilation scalability. It establishes a bounded inventory, observed
pilot, reliable comparison controls and an actionable incremental qualification
path. No production compiler/runtime/ABI or admitted instruction is changed.
The stronger reader cannot independently rehash unavailable generated binaries;
the historical optimizer record contains no stdout/stderr, and Unicorn retains
its per-input completion assertion without individual RIP/RSP readings. These
limits remain explicit. CPU.3c continues to own independent reference execution
after target failure; none of the twelve proposed decisions or CPU.3b–CPU.3f
follow-ups is promoted to accepted or implemented by this correction.

### Memory and Resource Safety

The pilot owns its private artifacts and subprocesses; function wrappers borrow
only their declared inputs and stack slots. Production process ownership and
memory authority are unchanged. Proposed private state inspection remains within
the owning invocation/process lifetime, as in EXEC.2a, and retained bytes never
grant execution or retry authority. Sanitizer and target observations are reported
only for components actually exercised; source inspection alone is not a new
memory-safety qualification.

## Sources

Pinned file identities and dated documentation are in the [source
inventory](guest-instruction-qualification-sources.json). Relative companion
links aid navigation; source links below bind this report to the baseline.

[F-CPU0]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/research/guest-cpu-architecture.md
[F-COMP]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/research/daisy-comparative-investigation.md
[F-DESIGN]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/design-guide.md
[F-PROGRAM]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/program-architecture.md
[F-EXEC]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/research/guest-execution-state-research.md
[F-EXEC2]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/research/managed-fault-effect-qualification.md
[F-MEM]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/guest-memory-architecture.md
[F-EVIDENCE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/research/evidence-revisions.md
[F-NATIVE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/integration/test_native.py
[F-DIFFERENTIAL]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/differential.py
[F-DIFF-README]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/README.md
[F-TEST-EVIDENCE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/evidence.py
[F-MANIFESTS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/manifests.py
[F-COVERAGE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/coverage-baseline.json
[F-UNIT-INTEGER]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/unit/integer.cpp
[F-INTEGER]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/integer.cpp
[F-OPERANDS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/operands.cpp
[F-CFG]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/cfg.cpp
[F-RECOVERY]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/recovery.cpp
[F-CALL-FLOW]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/call_flow.cpp
[F-LIFT]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/lift.cpp
[F-EXECUTABLE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/executable.cpp
[F-MEMORY]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/memory.cpp
[F-PROCESS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/runtime/include/forge/process.h
[F-CONTEXT]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/execution_context.cpp
[F-CI]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/.github/workflows/ci.yml
[F-LLVM-CONFIG]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/cmake/llvm.cmake
[F-CI-HOST]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/cmake/ci_host.py
[F-REQUIREMENTS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/requirements-build.txt
[P-LLVM-LANGREF]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md
[P-LLVM-UB]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/UndefinedBehavior.rst
[P-INTEL1]: https://cdrdv2-public.intel.com/929351/253665-093-sdm-vol-1.pdf
[P-INTEL2A]: https://cdrdv2-public.intel.com/929353/253666-093-sdm-vol-2a.pdf
[P-INTEL2B]: https://cdrdv2-public.intel.com/929354/253667-093-sdm-vol-2b.pdf
[P-UNICORN-README]: https://github.com/unicorn-engine/unicorn/blob/8028ec436f2d9376525352dd38ed9ed6b9f6be10/README.md
[P-UNICORN-API]: https://github.com/unicorn-engine/unicorn/blob/8028ec436f2d9376525352dd38ed9ed6b9f6be10/include/unicorn/unicorn.h
[P-UNICORN-X86]: https://github.com/unicorn-engine/unicorn/blob/8028ec436f2d9376525352dd38ed9ed6b9f6be10/include/unicorn/x86.h
[P-UNICORN-LICENSE]: https://github.com/unicorn-engine/unicorn/blob/8028ec436f2d9376525352dd38ed9ed6b9f6be10/COPYING
[P-MS-ABI]: https://learn.microsoft.com/en-us/cpp/build/x64-software-conventions?view=msvc-170
