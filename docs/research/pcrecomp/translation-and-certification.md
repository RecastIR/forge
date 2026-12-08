# Binary recovery, instruction translation and certification

## Scope and evidence

This chapter inspects pcrecomp at
`a23ba8b9f765946714590b475222050608df9bfa` against Forge at
`20b0d8d984ec8a35e253c034d59194d252bf93bb`. **Source observation** below means
the inspected implementation, not an executed game or a certified instruction.
**Inference** identifies the architectural conclusion drawn from that source.
Fresh experiments and their actual configurations are recorded separately in
this investigation's evidence; they do not retroactively validate every path
described here.

The principal conclusion is that **pcrecomp contains several translation and
execution contracts**. Its shared toolbox is substantial, but the global-register
x86-32 route, explicit-CPU x86-32 route and explicit-CPU x86-64 route must not be
combined into one support claim. They differ in state representation, memory
assumptions, floating-point behavior, unresolved-operation policy and tests.
The primary game profiles studied here use the 32-bit ecosystem. The 16-bit and
64-bit routes establish additional implementation boundaries, not qualification
of those games on every advertised host. [P-route] [P-translator] [P-cpu32]
[P-cpu64]

## 1. Input and recovery architecture

### Formats, metadata and external analysis

The reusable PE analyzer obtains headers, image base, entry RVA, sections,
imports by name/ordinal and exports, including forwarded-export metadata. It
prefers `pefile`, with a manual `struct` parser when that package is unavailable.
Its `PEInfo` is metadata; function discovery and code generation remain separate
tools. The ordinary `python -m tools` route explicitly chooses the 32-bit
disassembler and global-register lifter. Recognizing a PE32+ header in the common
analyzer therefore does not make that route a 64-bit translator. The dedicated
64-bit recovery reader checks the PE32+ optional-header magic. [P-pe]
[P-translator] [P-pe64]

| Route | Source-observed recovery inputs | Qualification boundary |
| --- | --- | --- |
| Default PE32 pipeline | PE entry and exports seed `Disassembler.find_functions`; Capstone uses x86 32-bit mode; discovered `Function`/`BasicBlock` objects feed `lift32` | Automatic candidate recovery, not proof of complete executable coverage |
| PE32 generation helpers and project drivers | Entry/extents, optional names and recovered additions can feed shared linear-decoding and generation helpers; the standalone `generate.py` CLI scans its own entries | The selected driver's catalog source and accuracy remain material |
| Explicit-CPU PE32 | Bounds plus PE bytes and optional memory reader feed a separate lifter; relocation-site information can adjust image-address operands | Different emitter/runtime contract from the default route |
| PE32+ | `.pdata` primary entries separated from chained chunks, Guard CF, entry, exports, relocated code pointers, exception funclets and recursive descent | More structural seeds do not establish every indirect target or every instruction form |
| 16-bit routes | Dedicated DOS/NE analysis, segmented addresses, relocation/import processing and lifters | Separate machinery; not a variation of the PE32 flat-address proof |

[P-translator] [P-generate] [P-explicit32] [P-disasm64] [P-route]

The repository also supplies IDA/Ghidra exports, RTTI/vtable scanning, symbol-name
merging, linker-map/PDB references and recovery scoring. Their existence makes
manual and external analysis reusable; it does not make those tools mandatory
for every current route. In particular, the inspected `disasm64.py` obtains an
initial catalog without requiring IDA, despite older introductory text in
`generate64.py` describing an IDA-started workflow. The source route and chosen
driver take precedence over that historical description. [P-route]
[P-disasm64] [P-generate64]

### What the PE32 algorithm actually does

`find_functions` combines direct-branch scans, common function-prologue patterns,
explicit seeds and incrementally linked jump-thunk tables. Recursive discovery
then tracks decoded instruction starts, instruction interiors, owning bodies,
alternate entries and weaker pointer-shaped evidence. Executable-section checks,
IAT exclusion, padding treatment and probes that reject implausible instruction
runs help separate data from code. Later passes prune interior starts and reopen
extents that false candidates had truncated. This is more than a one-pass
disassembler; it is a growing collection of recovery rules informed by concrete
application failures. [P-disasm32-seeds] [P-disasm32-pointers]
[P-disasm32-prune]

Direct branches build a worklist of basic-block leaders. Recognized indexed
jump-table forms read a bounded run of code pointers, and their arms become
blocks in the owning function rather than necessarily separate native calls.
Additional generation logic recognizes selected computed-jump patterns and
keeps table bytes out of the lifted instruction stream. The bounds and patterns
are explicit: the ordinary disassembler's table helper defaults to 256 entries;
other generation helpers have their own limits. A rule's success on those
patterns is not general recovery of an arbitrary computed branch. [P-cfg32]
[P-extent]

`recover.py` scans existing bodies for direct destinations, code-like immediates,
alternate entries and fallthrough destinations. A `forced` list admits manually
identified candidates that overlap an existing body. `seed_from_log.py` turns
observed unresolved calls/tails into a future seed file, retaining the caller and
applying executable-section and decode plausibility gates. This is **offline
feedback into the next AOT build**. It is not, by itself, runtime interpretation
or automatic execution-time translation. [P-recover] [P-log-seeds]

**Inference for Forge:** retain a distinction between a candidate, its evidence
and permission to execute it. A runtime-observed address is useful recovery
evidence but cannot prove that the destination is a valid instruction boundary,
has a compatible entry contract, or preserves stack/control invariants. pcrecomp's
feedback loop is a strong practical input to the existing REC.1 investigation;
it does not justify weakening Forge's current admission boundary. The existing
REC.1 proposal already covers missing unwind records, callback addresses, shared
tails, code-like data, pointer-like numbers and unresolved destinations.
[F-recovery] [F-rec1]

### 64-bit recovery and catalog closure

The PE32+ generator supplements its input catalog with relocated code pointers,
aligned jump thunks and exception-related entries. It lifts bodies, extracts
literal dispatch destinations from emitted C, adds missing entries and repeats.
RIP-relative `LEA` targets supply additional address-taken candidates after a
plausibility check. Interior entries may overlap existing extents and receive
another lifted body. The source caps this loop at 16 rounds; the printed
description that a catalog is closed is therefore not an independent proof that
all dynamic destinations have been found. [P-generate64-closure]

This offers a useful **engineering pattern**: inspect the actual cross-function
edges emitted by a translator and reconcile them against the destination catalog.
For Forge, BUILD/REC should apply such consistency checks to typed recovery and
artifact records, with a visible unresolved set when a work budget is exhausted.
Parsing generated C is pcrecomp's concrete implementation, not a proposed second
source of truth for Forge. [F-design] [F-recovery]

### Incomplete recovery has several outcomes

| Inspected path | Actual source behavior | Consequence for evidence |
| --- | --- | --- |
| Unknown instruction in global `lift32` | Emits a null C statement with an `UNIMPLEMENTED` comment | C generation and compilation can succeed while omitting guest behavior |
| Emitter exception in `translator.py` | Emits an empty function and keeps it in the dispatch inventory | A generated function count includes failed bodies |
| Emitter exception in `generate.py` | Emits an empty error body and increments an error count | A caller must inspect the error accounting; a C file is not admission evidence |
| Missing global-runtime indirect call | Logs the unresolved guest VA and supplies zero in EAX without invoking a body | Reaching a later application point does not prove the missing operation occurred |
| Missing global-runtime indirect tail | Logs the unresolved target; selected alias/fallback cases are handled separately | An unresolved target must remain visible in scenario qualification |
| Generic unsupported explicit-CPU operation | Emits `RECOMP_TODO`; the default CPU headers abort | Usually an explicit runtime failure, rather than a translation-time rejection |
| Selected explicit-CPU approximations | Some forms, including `STD`, emit only comments despite a narrower state model | A TODO count alone is insufficient even for these routes |
| Missing statically named body | May surface as a native unresolved symbol, depending on driver and call representation | Link failure differs from missing semantic execution |

[P-global-fallback] [P-translator-errors] [P-generate-errors]
[P-dispatch-missing] [P-todo32] [P-explicit32-df] [P-explicit64-df]
[P-recover]

These findings describe particular paths, not an assertion that every pcrecomp
game silently accepts every unknown operation. Game drivers can install manual
dispatch replacements, change diagnostics and reject their own unsupported
inventory. The reusable compiler/runtime alone does not supply one uniform
fail-closed admission policy. Source-level TODO/comment counts, emitted-function
counts and upstream statements of zero lift errors must retain their different
meanings.

Module loading, import dispatch, native fallback and game-specific replacement
policies are assessed in the runtime and ecosystem chapters. A single-image
translation driver does not establish a complete multi-module execution contract.
Likewise, recovering exception funclet addresses establishes entry availability;
it does not establish exception propagation, unwinding or arbitrary resumption.

## 2. Translation representation and semantics

### Generated C is a machine-state program

The lifters decode instructions and produce C text that updates guest registers,
memory and flags, with labels, native calls and guest-address dispatch. They do
not recover the game's original C/C++ types, classes, source variables or original
control structures. The basic blocks and function catalog organize a mechanical
translation, while some emitter rules recognize instruction sequences or
compiler patterns. Native C compilation performs optimization and machine-code
generation afterward. [P-translator] [P-global-operands] [P-global-flags]
[P-explicit32] [P-explicit64]

| Semantic area | Global-register x86-32 | Explicit-CPU x86-32 / x86-64 |
| --- | --- | --- |
| GPRs | Shared 32-bit globals; an optional local-register configuration flushes/reloads around calls and exits | A `CPU *` argument with 8 or 16 GPRs; the x64 model has 64-bit parent registers |
| Partial writes | Helpers preserve unaffected low/high byte or word bits | Separate helpers; x64 32-bit writes explicitly zero the parent's upper half |
| Flags | Lazy operation/operand tuple plus carried state; static flag-consumer folding where known, runtime condition helpers at joins | Eager individual CF/ZF/SF/OF/PF/AF fields and arithmetic helpers |
| x87 | A shared stack represented with C `double`; optional ring/local storage and integer shadows | CPU32 uses a double stack; CPU64 deliberately emits TODO for x87 |
| SIMD | MMX/SSE helpers and selected shared state, distinct from x87 aliases | XMM unions expose float, double and integer lanes; 8 registers for x86-32, 16 for x86-64 |
| Memory operand | Integer guest address through runtime macros | Integer guest address through CPU runtime read/write helpers |
| Calls and control | Guest return/dispatch conventions over native C control flow | `CPU *` calls and dispatch, with separate guest stack bookkeeping |

[P-global-state] [P-global-operands] [P-global-flags] [P-cpu32]
[P-cpu64] [P-fp-global]

This representation makes generated behavior inspectable with ordinary native
debuggers and compiler tooling. It also makes the C abstract machine, chosen
compiler extensions, optimization settings and host floating-point environment
part of the preservation problem. Forge's typed LLVM lowering avoids some C
promotion/aliasing rules, but LLVM validity alone does not establish guest
semantics: width, poison/undefined operations, memory authority and native
execution still need qualification. That is already the boundary adopted by
CPU-QD7 and CPU-QD11. [F-qualification] [F-cpu-audit]

### Arithmetic, evaluation order and host-language hazards

The global lifter contains deliberate work to preserve unsigned wrapping and
widths. `test_wrap_arith.py` checks emitted forms for selected multiply, negate
and divide encodings; the shift emitter masks counts and handles narrow-width
carry extraction. `PUSH32` captures its source before decrementing the guest stack
pointer, preserving the effective-address order of stack-relative operands.
These are concrete correctness mechanisms, although source-text tests do not
alone prove native execution under optimization. [P-wrap] [P-global-shifts]
[P-push]

Several obligations remain route-specific:

| Obligation | Source observation and bounded implication |
| --- | --- |
| Signed arithmetic | The global route uses unsigned forms for selected wrapping operations. This is not an audit of every expression or every CPU-object helper. |
| Shift domain | Global helpers contain narrow-count guards. CPU32 `op_shl` derives a shift from operand width minus count; for a one-byte operand and masked count 9, that expression is negative. This is a source-derived C undefined-behavior risk, not evidence of a reproduced game defect. |
| Alignment and aliasing | Global `MEM16/32/64` and ordinary CPU read helpers use typed native pointer dereferences. `volatile` does not establish alignment, bounds or aliasing validity. Some SIMD accesses instead use `memcpy`. Exact helper, host and compile flags matter. |
| Evaluation order | Stack-source capture is explicit. Other multi-effect emitted expressions still require case-specific inspection; sequencing cannot be inferred from one macro. |
| Address width | Guest 32-bit values remain 32-bit; the pointer conversion and arena/direct-mapping route determine how they become host addresses. Native pointer width is not an automatic widening of the guest data model. |
| Atomicity/order | The global lifter strips LOCK on an assumed serialized machine execution path and treats fences as no-ops. Explicit-CPU routes use native atomic helpers for selected forms. Neither fact supplies complete guest memory-model qualification. |

[P-wrap] [P-global-shifts] [P-cpu32-shifts] [P-memory-typed]
[P-cpu32] [P-cpu64] [P-push] [P-global-lock] [P-global-fences]
[P-explicit32-lock]

The recommendation is to preserve Forge's existing explicit admission and
CPU.3/CPU.4 obligations. Borrow the idea of tiny regression sequences around
individual translation mistakes; do not use a C compiler flag, a machine lock
or one successful workload as a substitute for the semantic contract.

### Floating point and architectural state restrictions

The global x87 model stores stack values as binary64 C doubles, with exact
integer shadows for selected `FILD`/`FISTP` round trips. This is useful repair of
a concrete conversion problem; it is not an 80-bit x87 register model. Selected
integer conversion helpers consult the modeled control word, while ordinary
arithmetic remains host C arithmetic. The independent comparison profile must
state its precision and rounding assumptions. [P-fp-global]

The CPU32 route explicitly ignores `LDMXCSR`, reports a default value for
`STMXCSR`, and does not model rounding modes/FP exceptions through those
instructions. CPU64 stores/reloads the field, but the emitter states that ordinary
arithmetic uses the host rounding mode. CPU64 deliberately leaves x87 and MMX
unmodeled. These boundaries are visible in source and should remain explicit
when interpreting application success. [P-mxcsr32] [P-mxcsr64] [P-cpu64]

Direction state is another cross-instruction dependency. Both explicit-CPU
lifters turn `STD` into a comment that says string operations assume forward
direction. The global lifter has a separate direction-aware string path,
including overlapping repeated-copy handling. A successful global-lifter string
test therefore does not qualify the CPU-object routes. [P-explicit32-df]
[P-explicit64-df] [P-rep-global]

The CPU32 conditional-move emitter also documents that x86 memory-source reads
occur regardless of whether the destination is updated, then generates a
conditional C read for the application profile it targets. This is an example of
a workload assumption affecting fault behavior. A register-result test alone
cannot qualify the memory/fault obligation. [P-cmov32]

### CPU feature advertisement

The global runtime's MSVC CPUID path forwards the host result, then applies
configurable masks for selected feature leaves and optionally substitutes a
family/model signature. The masks default to all ones. Its own comments explain
that guest libraries can otherwise select SIMD paths the global lifter does not
implement. On the non-MSVC branch, this helper performs no CPUID state update;
that is a different behavior, not a portable emulation of the MSVC path.
[P-cpuid32]

CPU64 forwards host CPUID under MSVC and publishes zero-valued results in the
non-MSVC implementation. Its source rationale assumes the same host architecture,
but native CPU support still does not establish that the translator implements
each advertised guest instruction or operating-system state mechanism.
[P-cpuid64]

**Immediate CPU.1 implication:** keep guest identity, enabled architectural
state, admitted instruction forms and provider behavior consistent. Feature
masking is useful policy, but it must be derived from an explicit profile and
qualified path selection. Also test the scalar/fallback branch and unsupported
neighbors. Preserve the existing CPU-I/CPU-D5 direction; no separate capability
track is needed. [F-cpu-profile]

## 3. Tests and the meaning of coverage

The inspected tree contains decoder/recovery synthetic fixtures, generated-text
regressions, native runtime helper self-tests, 16/32-bit Unicorn comparisons and
a Windows x64 hardware comparator. This is meaningful test infrastructure.
However, none of the inspected routes supplies a complete instruction-form,
operand-width, addressing-mode, state and configuration denominator equivalent
to a claim of full x86 certification. Counts in a game catalog or a successful
lift remain occurrence counts for that input. [P-route] [P-disasm32-tests]
[P-wrap] [P-cpu32-tests] [P-difftest] [P-difftest64]

| Evidence dimension | What can be established | What does not follow |
| --- | --- | --- |
| Decoder recognizes bytes | Capstone or the selected 16-bit decoder returns an interpretation | The selected lifter implements that form |
| Emitter has a branch | A source path exists for the selected form | All operand widths, prefixes, faults or state interactions are correct |
| Source is generated/compiled | The chosen driver and C compiler accept the artifact | No omitted instruction, empty error body or runtime stub is reached |
| Runtime helper test passes | Its exact helper inputs and observations agree | End-to-end decoding/lowering is correct |
| Differential case passes | The compared fields match under the selected initialization and masks | Unobserved fields, optimized builds, fault paths or neighboring forms match |
| Game scenario succeeds | That workload reached its recorded observations | Complete instruction semantics or full application correctness |

### 32-bit snippet comparator

`difftest.py` creates a fresh Unicorn instance for each case, writes concrete
registers, memory, EFLAGS, x87 control and MXCSR, and executes the original bytes.
The lifted side resets its guest-memory window, GPRs, modeled x87 stack,
MMX/XMM storage and MXCSR before each case. It reports GPRs, named modeled flags
including DF, x87 depth and changed bytes. The comparator checks those fields,
excluding per-case named undefined flags. That is stronger than a scalar return
test. [P-difftest-reference] [P-difftest-build] [P-difftest-compare]

The limitations are concrete:

- It uses Unicorn as the reference even though its output calls the comparison
  “hardware.” This investigation identifies the mechanism accurately.
- Its reference `fpu_stack` returns no live values because the available Unicorn
  accessors are not usable for that purpose. Stored values can be compared through
  guest memory; depth alone cannot prove stack-value preservation, and the depth
  derives from a rotating TOP field rather than a full tag-word audit.
- MMX/XMM values are initialized but are not directly emitted and compared by
  the snippet comparator. They require explicit stores or another observation.
- The compiler command is `-O0 -g -w`; optimized C execution is a separate
  obligation. Compiler fallback chooses the first command that builds, so the
  actual compiler must be retained in an independent receipt.
- The lifted program is built and run before the per-case reference loop.
  Failure of the target can prevent these independent reference observations.
- Declared `known` mismatches remain printed but do not cause nonzero exit unless
  an unexpected failure also occurs. Passing process status and zero divergences
  therefore differ.

[P-difftest-reference] [P-difftest-build] [P-difftest-compare]
[P-difftest-main]

These restrictions do not erase the value of its regression corpus. They explain
which observations Forge can adopt as ideas and which additional receipt,
configuration and negative-control obligations CPU.3 must preserve.

The corrected COMP.2a experiment makes one such obligation concrete. The
investigation's original SSE fixture added into XMM0 but stored unrelated XMM3,
so two empty changed-memory maps could agree without exposing the arithmetic.
The corrected store now writes XMM0; the independent expectation reconstructs
3.75 (`0x40700000`) at the declared destination. Executed subtraction and
unrelated-register controls are rejected even though reference and target agree
with each other. All eight authored cases now require their complete declared
register/flag/memory projection and independently expected effects. The 419-case
upstream corpus remains a separately inventoried reproduction of upstream
verdicts. Neither result qualifies unobserved state or additional instruction
forms. [Corrected experiments and eight-case review](README.md)

### Whole-function comparator and sensitivity controls

The same tool can execute original PE function bytes with generated inputs and
compare a selected emitted body up to a boundary. It uses a reproducible input
seed, initialized stack/heap, control-flow observations and a bounded instruction
budget. The independent reference is captured before the target build in this
mode. Its self-check runs an original synthetic function and then swaps sine and
cosine in the translated body, requiring the mutated version to disagree. That
is useful evidence that a particular observer can reject a real semantic
mutation. [P-function-reference] [P-function-selfcheck]

Its application-oriented comparison policy needs careful labeling:

1. A Unicorn fault or timeout marks the corresponding target case skipped. The
   comparator accepts those skips as agreement, and the returned total remains
   the number of requested cases. Such rows cannot become qualified target
   executions in Forge's accounting.
2. Stack bytes below the final guest stack pointer, and some call-boundary return
   bytes, are excluded. That is a selected projection, not full memory equality.
3. x87 values use a relative tolerance. For differing complete four-byte memory
   words, the comparator also tries a float32 tolerance **without a semantic type
   annotation**. An integer byte mismatch can therefore be hidden if those bits
   happen to resemble nearby floats. Typed observation relations must be fixed
   before observing the result.
4. Faults are not complete architectural fault observations: a Unicorn error can
   collapse to `fault` without preserving the partially committed state. A
   seven-value x87 depth is also treated as a fault in this path, with the source
   explicitly noting its ambiguity.

[P-function-reference] [P-function-compare] [P-function-run]

The right adaptation for CPU.3 is the independent reference order, concrete
seed/input retention and meaningful observer mutation. Preserve skipped, faulted,
unavailable and semantically compared populations separately. CPU-QI4–QI9 already
prohibit using missing observations to discharge required obligations.
[F-qualification]

### 64-bit hardware comparator

`difftest64.py` uses a MASM harness to execute original bytes on a native Windows
x86-64 CPU and compares them with generated C. The current implementation
includes selected memory operands using a bounded scratch buffer, despite an
older register-only scope statement in its module docstring. It compares 15 GPRs
(RSP is excluded), modeled arithmetic flags, all 16 XMM registers and scratch
memory. RIP-relative addressing, segment memory, control-flow forms and division
are outside its sampled profile. [P-difftest64-scope] [P-difftest64-compare]

The harness uses instruction-specific undefined-flag masks and a separate allowed
relation for reciprocal/reciprocal-square-root estimates. This is a useful model
for definedness-aware comparison. It excludes bodies containing `RECOMP_TODO`,
counts native faults separately, and returns failure on observed mismatches;
it does not certify excluded forms or fault outcomes. [P-difftest64]
[P-difftest64-scope] [P-difftest64-compare]

Input register seeds use a fixed `Random(1234567)`, but function-order sampling
uses the module-global `random.shuffle`. Thus the fixed state seed does not by
itself reproduce the selected instruction corpus. The exact selected encodings,
source binary and bounds must also be retained. The build invokes Windows
`cmd`, Visual Studio's environment, `ml64` and `cl /Od`; a Linux x86-64 CPU alone
cannot reproduce that unchanged test path. [P-difftest64-scope]
[P-difftest64-build]

## 4. Comparative conclusions and downstream ownership

| Finding | Architectural value | Forge action and owner |
| --- | --- | --- |
| Recovery learns from callable addresses, relocations, runtime logs and compiler-specific patterns | More useful binary coverage can be obtained without reconstructing original source | REC.1: qualify candidates and conflicts against bounded synthetic fixtures; preserve actual evidence and unknown outcomes |
| Multiple state/emitter contracts share one repository | A toolkit can support application families without one universal semantic IR | CPU/ARCH: retain direct lowering and explicit profile boundaries; do not add a generic ISA plugin or C backend merely for similarity |
| Local-register flush/reload and emitted-edge catalog closure | Concrete places to check cross-unit state and callable entry contracts | BUILD.1 with CPU.2/EXEC: verify state materialization and typed cross-unit edge consistency |
| Null-statement omissions, error bodies and unresolved-return defaults coexist with TODO aborts | Artifact existence and zero thrown errors are weak support metrics | CPU.3/REC: preserve rejection tests and fail-closed admission; count omitted and substituted operations separately |
| CPUID policy can select unimplemented paths | Host hardware features are not translator capabilities | CPU.1: qualify advertised profile, selected implementation and fallback paths together |
| Direction, x87 depth, lazy flags, partial registers and faults cross instruction boundaries | Short sequences reveal errors that scalar instruction checks miss | CPU.3c and downstream sequence work: add only the missing observers for declared claims |
| Meaningful mutations test comparator sensitivity; skip/tolerance policies can also hide errors | Qualification must test the observer as well as the implementation | CPU.3: keep raw observations and typed masks; reject missing required rows and deliberately corrupted integer/state observations |
| Windows x64 original-byte execution supplies an independent reference | Same-ISA execution can strengthen reference diversity without changing Forge's output target | CPU.3/HOST: reuse when an actual bounded form requires it; retain Windows and ISA obligations separately |

These are research recommendations, not changes to Forge's current supported
subset. They preserve COMP.1's warning that implementation, independent
instruction evidence and application scenario evidence are different claims.
They also preserve Forge's adopted CPU-D9 gate and its visible existing
qualification debt. No copied pcrecomp implementation, production instruction
expansion or new runtime fallback is proposed. [F-comp1] [F-qualification]

## Pinned references

All `P-` references below use the same inspected pcrecomp commit. `F-` references
use the recorded Forge baseline; historical claims in those reports retain their
own original revisions.

[P-route]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/README.md#the-pipeline-by-architecture
[P-pe]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/pe/pe_analyze.py#L182-L296
[P-pe64]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/disasm/disasm64.py#L60-L85
[P-translator]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/translator.py#L25-L158
[P-translator-errors]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/translator.py#L116-L125
[P-disasm32-seeds]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/disasm/disasm32.py#L910-L1012
[P-disasm32-pointers]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/disasm/disasm32.py#L780-L908
[P-disasm32-prune]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/disasm/disasm32.py#L1450-L1590
[P-cfg32]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/disasm/disasm32.py#L554-L654
[P-extent]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/generate.py#L796-L972
[P-recover]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/recover.py#L1-L180
[P-log-seeds]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/disasm/seed_from_log.py#L1-L45
[P-disasm64]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/disasm/disasm64.py#L105-L259
[P-generate]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/generate.py#L1274-L1425
[P-generate-errors]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/generate.py#L1367-L1373
[P-generate64]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/generate64.py#L1-L33
[P-generate64-closure]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/generate64.py#L451-L585
[P-global-fallback]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift32.py#L2446-L2456
[P-dispatch-missing]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32/recomp_types.h#L1470-L1527
[P-todo32]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift32_cpu.py#L211-L223
[P-global-state]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32/recomp_types.h#L43-L182
[P-global-operands]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift32.py#L375-L517
[P-global-flags]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift32.py#L650-L780
[P-explicit32]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift32_cpu.py#L190-L245
[P-explicit64]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift64_cpu.py#L1030-L1103
[P-cpu32]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32_cpu/cpu.h#L37-L149
[P-cpu64]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp64_cpu/cpu64.h#L1-L107
[P-wrap]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/test_wrap_arith.py#L1-L55
[P-global-shifts]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift32.py#L542-L590
[P-cpu32-shifts]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32_cpu/cpu.h#L307-L321
[P-push]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32/recomp_types.h#L340-L355
[P-memory-typed]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32/recomp_types.h#L290-L307
[P-global-lock]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift32.py#L867-L878
[P-global-fences]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift32.py#L2432-L2435
[P-explicit32-lock]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift32_cpu.py#L428-L446
[P-fp-global]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32/recomp_types.h#L1082-L1195
[P-mxcsr32]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift32_cpu.py#L764-L775
[P-mxcsr64]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift64_cpu.py#L1018-L1028
[P-explicit32-df]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift32_cpu.py#L592-L610
[P-explicit64-df]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift64_cpu.py#L1475-L1518
[P-rep-global]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32/recomp_types.h#L310-L334
[P-cmov32]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/lift32_cpu.py#L459-L469
[P-cpuid32]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32/recomp_types.h#L1240-L1275
[P-cpuid64]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp64_cpu/cpu64.h#L191-L209
[P-disasm32-tests]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/disasm/disasm32.py#L1983-L2128
[P-cpu32-tests]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/runtime/recomp32_cpu/cpu_selftest.c#L50-L266
[P-difftest]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest.py#L1-L122
[P-difftest-reference]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest.py#L865-L924
[P-difftest-build]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest.py#L1006-L1092
[P-difftest-compare]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest.py#L1120-L1145
[P-difftest-main]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest.py#L1674-L1716
[P-function-reference]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest.py#L1255-L1318
[P-function-compare]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest.py#L1525-L1562
[P-function-run]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest.py#L1565-L1585
[P-function-selfcheck]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest.py#L1588-L1650
[P-difftest64]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest64.py#L1-L118
[P-difftest64-scope]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest64.py#L135-L269
[P-difftest64-compare]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest64.py#L455-L551
[P-difftest64-build]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/tools/lift/difftest64.py#L579-L648
[F-recovery]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/program-architecture.md#L32-L65
[F-rec1]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/daisy-comparative-investigation.md#L1136-L1153
[F-design]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/design-guide.md
[F-qualification]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/instruction-qualification.md
[F-cpu-audit]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/guest-instruction-qualification.md
[F-cpu-profile]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/guest-cpu-architecture.md#L998-L1006
[F-comp1]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/daisy-comparative-investigation.md
