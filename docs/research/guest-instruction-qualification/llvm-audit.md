# LLVM representation and optimization qualification audit

Companion to [CPU.3a](../guest-instruction-qualification.md). This is a bounded
source audit of Forge `34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`, with
qualification requirements rather than a proof of all emitted IR.

## 1. Toolchain and source identity

Forge accepts stable LLVM 23.x; hosted tool and quality selection pins
**23.1.5**. The LLVM documentation below was retrieved at CPU.0's existing
revision **`392dfff97d29b59d77e5cac6d4b6ef2585fe7117`**, associated there with
`llvmorg-23.1.5`. Its identities were rechecked on 2026-12-07. No LLVM 19 or
moving-main documentation substitutes for this baseline. [F-LLVM] [F-CI-LLVM]
[F-CPU-SOURCES]

| Pinned LLVM source | SHA-256 | Bytes / lines |
| --- | --- | --- |
| [LangRef.md][L-LANGREF] | `d05da7672c07beb53a01d77361b2c1a96f4fbd46aa30893cc40542a8a7c1ab2b` | 1,127,894 / 30,337 |
| [UndefinedBehavior.rst][L-UB] | `0e1bc27deaf1f5e6f899d374a8b28c7f11a23b3f7821933219085810112e17d4` | 13,820 / 442 |
| [Atomics.md][L-ATOMICS] | `f443cda9c244b63a10d523be207aec038c1916cb498731fcaf56dd1c28908763` | 31,103 / 663 |

Inspection locations: LangRef well-formedness L42–59; undef/poison
L5310–5430; integer ADD/SUB/MUL L10637 onward; shifts L11144–11281;
load/store L11728–11905; GEP L12196–12385; freeze L13434–13467.
UndefinedBehavior immediate/deferred UB, select and freeze discussions;
Atomics optimizer restrictions L44–175, L187–218 and L363–405.

## 2. Three obligations

| Obligation | What establishes it | What does not establish it |
| --- | --- | --- |
| Guest semantics | Source-backed x64 effects/preconditions and independent observations for the selected form | Successful LLVM decoding; another emulator's unexamined output |
| LLVM representation | Show the emitted operations, widths, flags, pointers and effects satisfy those requirements for every admitted input | `verifyModule` success alone |
| Optimization and code generation | Run the same defined observations through separate baseline/O2 artifacts and the selected native toolchain; retain failures | Matching IR shape; one optimized scalar return; a compiler build in Release |

The LLVM verifier checks well-formedness. LLVM wrapping arithmetic is compatible
with bounded integer bit patterns, while `nsw`/`nuw`, out-of-width shifts and
violated `inbounds` conditions can produce poison. Alignment claims are emitter
obligations. Freeze selects a stable arbitrary value; it is not an ISA definition
of an unknown input. [L-LANGREF]

LLVM immediate UB can invalidate preceding observable behavior. Poison can be
computed without immediately invalidating execution: a `select` with a defined
condition does not propagate poison from its unselected operand, and `freeze`
can stop propagation by choosing a stable value. A `select` after an executed
division by zero cannot repair that immediate UB. Qualification must establish
that executed operations avoid immediate UB and that undef/poison cannot reach
uses requiring a defined value, such as branch conditions or memory addresses,
without valid containment. Containment in IR still needs a source-backed
architectural definedness policy. [L-UB] [L-LANGREF]

## 3. Representative lowering paths

### Integer arithmetic and flags

`IntegerSemantics::addSub` emits width-preserving `CreateAdd`/`CreateSub`, derives
carry/borrow with unsigned comparisons, and computes OF, AF, ZF, SF and PF
separately. ADC/SBB perform the incoming-carry step and combine the two carry
events. INC/DEC preserve the prior CF. IMUL uses the signed
multiply-with-overflow intrinsic and takes its overflow bit for CF/OF.
`flagEffect` records which flags are generated or preserved; unavailable flags
are represented by missing lowering values, and consumers require proof of
availability. [F-INTEGER] [F-LIFT]

The audited lowering contains no explicit `CreateNSW*`, `CreateNUW*`,
`setHasNoSignedWrap` or `setHasNoUnsignedWrap` use. This is a bounded source
observation, not a prohibition on valid optimizer-inferred flags. The emitted
wrapping result must survive maximum/minimum, carry-in, borrow-in and
mixed-width inputs. `tests/unit/integer.cpp` supplies useful literal boundary
expectations; native sequences must additionally consume the defined flags.
[F-INTEGER] [F-INTEGER-TEST]

**Qualification obligation:** include ADD/ADC/SUB/SBB carry and signed-overflow
boundaries, INC/DEC preserving both incoming CF values, and IMUL's defined CF/OF
without inventing values for its undefined arithmetic flags. Reuse unit tests
for fast isolation, then execute dynamic operands and flag-consuming sequences
in both IR variants. Availability consistency is not an independent semantic
oracle because analysis and lowering share `flagEffect`. [F-INTEGER-TEST]

### Shift counts and signed interpretation

`IntegerSemantics::shift` masks counts to 63 for 64-bit operands and 31 for
narrower operands. It extends operands to i64 before shifting, sign-extending
only SAR, then truncates to the guest width. Both the result shift and the
intermediate “last one-bit step” use i64 distances below 64; the latter masks
`n-1` to 63. A constant masked-zero count returns the original operand. Dynamic
zero counts select prior available flags; narrow variable-count restrictions
remain conservative. [F-INTEGER]

**Qualification obligation:** exercise counts 0, 1, width−1, width, width+1,
31/32/33 and 63/64/65 where encodable, including high bits of CL. Verify narrow
zero/sign extension, result truncation, defined CF/OF classes and zero-count
flag preservation. A narrow guest shift must not be lowered directly to an i8
or i16 LLVM shift by a count at or above that IR width. Record conservative
admission failures separately from semantic mismatches. [F-INTEGER]
[F-INTEGER-TEST]

### Partial registers, initialization and freeze

`Translator::storeView` merges byte/word writes with the old parent bits;
32-bit writes zero-extend to the 64-bit parent. Byte-origin marks follow a
parallel update, with four concrete zero-byte marks for a dword write.
`readSaved` checks static availability, and ordinary `read` additionally checks
concrete marks when origins are tracked. These are two distinct obligations:
correct bits and valid provenance. [F-LIFT]

`initializeRegisters` uses frozen poison for opaque incoming values when the
entry contract supplies no concrete value, stores one chosen value per slot,
and separately initializes definition/origin metadata. Zeroed flag storage does
not grant proof that incoming arithmetic flags are available. The existing
proof and mark checks remain the authority for permitted consumers.
[F-CONTEXT] [F-LIFT]

**Qualification obligation:** seed explicit observable parent bits for
register-state probes, preserve the incoming opaque-save relation through
stack spills/restoration, and test byte/word/dword writes followed by full-width
reads. Do not compare an unspecified incoming value to a reference's incidental
zero, or use `freeze` to justify consuming an architecturally required but
uninitialized input. The independent register-state harness deliberately
provides a 4-mod-8 slot address and two distinct initialization rounds.
[F-REGISTER-HARNESS]

### Guest address arithmetic and native pointer bounds

`effectiveAddress` performs integer addition/multiplication for displacement,
base and index. It does not use `inbounds` guest-pointer arithmetic. Once an
access has been admitted by stack bounds/marks or the image/process resolver,
the lowering uses native GEPs into owned backing and state arrays.
`checkedOffset` checks the scalar extent before `stackLocation` creates its
inbounds pointers. The image resolver checks `size >= width`, offset bounds
and permission before returning a backing pointer. Its candidate-pointer path
uses ordinary GEP when selecting a potentially null immutable backing.
[F-LIFT] [F-MEMORY] [F-IMAGE]

**Qualification obligation:** preserve guest modulo arithmetic and explicitly
classified range overflow, the native allocation bounds backing each inbounds
assertion, and the resolver's dominance over dereferences. A retained backing
does not grant current guest access authority. New crossing-load paths require
fresh evidence for exact bytes/width, boundary/permission failure precedence,
little-endian assembly and no overread under the accepted MEM-Q11 direction.
CPU.4 and MEM own that access architecture. [F-MEMORY] [F-IMAGE]
[F-CPU-RESEARCH]

### Alignment and aliasing

Ordinary guest scalar loads/stores use `Align(1)`. Atomic exchange/compare-exchange
checks both guest and actual native backing addresses for eight-byte alignment
before emitting `Align(8)`. The register-state public entry can be four-byte
aligned and uses the corresponding alignment in its loads/stores.
[F-MEMORY] [F-LIFT] [F-CONTEXT]

No explicit production `noalias`, TBAA, alias-scope or invariant-load annotation
was found by the bounded compiler/lift/output search. This does not mean LLVM
has no alias knowledge: private globals, object identity, constants and
optimizer inference remain relevant. Image lowering deliberately obtains live
writable bytes from the process region table and uses constants for immutable
bytes. [F-IMAGE]

**Qualification obligation:** retain unaligned ordinary accesses, independent
guest/native atomic misalignment controls, overlapping byte/word accesses,
stack spills with aliases, and service writes followed by guest reads. Verify
observable aliasing after optimization, not just the presence of a resolver
call. Existing managed atomic alignment tests require unchanged bytes for all
three misaligned guest/native combinations. [F-PROCESS]

### Dead loads/stores, faults and ordering

Ordinary loads/stores are nonvolatile. Their data operations may be optimized
according to the IR contract; the guest's required failure behavior must be
represented by explicit checks/effects, not by hoping an invalid native load
will fault. Managed checks record a result and return on failure; unmanaged
checks terminate through `llvm.trap` and `unreachable`. Process scalar access
calls the runtime resolver before consuming the returned pointer. Inline
stack-mark failure paths calculate the first bad byte with `cttz` only on the
nonzero-invalid-mask edge. [F-MEMORY] [F-CHECKS]

For REP STOSQ the qword store succeeds before RDI advances and RCX decrements.
The loop therefore has partial progress that matters at a later fault. PUSH
writes the working RSP before the store; LEAVE assigns it before the pop load.
These are explicit CPU.2/EXEC/MEM retry questions, not evidence that replaying
the entire guest instruction is safe. [F-LIFT] [F-CPU-RESEARCH]

**Qualification obligation:** place an earlier committed store, a failing
operation and a later sentinel in one sequence. Require the earlier bytes,
unchanged failing destination where promised, and absent later effects in
both variants. Observe REP progress in both DF directions and zero-count
suppression. Test a load whose numerical result is dead but whose checked
failure remains required. Preserve distinctions among terminal failure,
internal memory-event retry, instruction restart and execution resumption.
[F-EXEC-RESEARCH] [F-CPU-RESEARCH]

The existing EXEC.2a observer works at a production opaque helper boundary and
on retained private backing before process close. Such observations can affect
optimization: they do not establish state visibility at every arbitrary native
instruction. Retain ordinary uninstrumented execution alongside any new
test-only observer, and qualify the observer's insertion boundary with CPU.2.
[F-EXEC-RESEARCH]

### Atomics and memory ordering

The admitted memory exchange and locked compare-exchange lower to LLVM
sequentially consistent atomic operations after access/alignment checks.
Ordinary memory arithmetic lowers to a load, arithmetic and store and is not
thereby atomic. Checked image initialization has its own acquire/release and
monotonic claim operations. These existing choices describe current code; they
do not select the future guest shared-memory policy. [F-MEMORY] [F-IMAGE]

LLVM's atomics documentation distinguishes volatile access from inter-thread
atomicity and constrains transformations according to the chosen ordering.
Ordinary racing operations cannot acquire atomic semantics merely by adding
fences elsewhere. [L-ATOMICS]

**Qualification obligation:** first retain single-execution value, flag,
read/write permission, aligned-backing and failure-before-mutation evidence.
CPU.4/CONC must define any later concurrent observer and outcome set; only then
can CPU.3 qualify the associated order/atomicity claim. No concurrent-memory
correctness conclusion follows from the existing scalar-return atomic fixture.
[F-PROCESS] [F-CPU-RESEARCH]

## 4. Optimization matrix and retained evidence

For each selected case, keep input PE/bytes and initial state fixed and preserve
separate rows for canonical IR and `default<O2>` IR. Record the actual `opt`
pipeline, target triple/data layout, `llc` arguments, native link identity and
producer build. The function differential path currently invokes `llc`
without an explicit optimization flag for both IR variants. The production
output path explicitly requests `-O0` or `-O2`, uses PIC and verifies the Mach-O
product. Consequently “baseline” means baseline IR in this research, not
absence of every backend optimization. [F-CMAKE] [F-OUTPUT]

The function-level Unicorn mode currently tests only the optimized native
variant; independent-formula `native` tests and the receipt-based function
differential cover both. Filling this asymmetry is a targeted testing extension,
not a production instruction change. [F-NATIVE] [F-DIFFERENTIAL]

When a mismatch is found, retain the original PE and precise byte span,
canonical/O2 IR hashes, tool identities and each observed state before
reduction. Re-run unchanged inputs through the independent reference, isolate
the first observable divergent boundary, and distinguish admission failure,
representation defect, optimization-only defect, codegen defect and reference
disagreement. A different IR shape is diagnostic evidence, not itself failure.

**Audit outcome:** the reviewed paths show deliberate wrapping, safe shift
distances, explicit byte alignment, proof-controlled flag use and explicit
managed failure edges. Their existing tests establish bounded examples. This
audit establishes no new production defect and no universal equivalence
claim. The gaps above are qualification obligations and consumer prerequisites;
they must not be reported as reproduced bugs or silently repaired in CPU.3a.

## 5. Reproduce the bounded source scan

Run at the recorded revision. These commands locate candidate operations; they
do not automatically validate dominance, lifetime, architectural semantics or
all optimizer-added attributes.

```sh
rg -n 'Create(Add|Sub|Mul|NSW|NUW|Shl|LShr|AShr|InBounds|Freeze)|setHasNo(Signed|Unsigned)Wrap|PoisonValue|UndefValue' compiler/src/lift
rg -n 'CreateAligned(Load|Store)|CreateAtomic|AtomicOrdering|noalias|NoAlias|TBAA|InvariantLoad|alias.scope' compiler/src/lift compiler/src/output
rg -n 'verifyModule|default<O2>|filetype=obj|relocation-model|optimize \?' compiler/src/lift/lift.cpp compiler/src/output/executable.cpp tests/CMakeLists.txt tests/integration/native_inputs.py
```

[F-LLVM]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/cmake/llvm.cmake
[F-CI-LLVM]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/.github/actions/llvm/action.yml
[F-CPU-SOURCES]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/research/guest-cpu-architecture-sources.json
[F-CPU-RESEARCH]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/research/guest-cpu-architecture.md
[F-INTEGER]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/integer.cpp
[F-LIFT]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/lift.cpp
[F-INTEGER-TEST]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/unit/integer.cpp
[F-CONTEXT]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/execution_context.cpp
[F-MEMORY]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/memory.cpp
[F-IMAGE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/image_memory.cpp
[F-CHECKS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/execution_checks.cpp
[F-REGISTER-HARNESS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/support/register_state.cpp
[F-PROCESS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/integration/test_process.py
[F-EXEC-RESEARCH]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/research/managed-fault-effect-qualification.md
[F-CMAKE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/CMakeLists.txt
[F-OUTPUT]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/output/executable.cpp
[F-NATIVE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/integration/test_native.py
[F-DIFFERENTIAL]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/differential.py
[L-LANGREF]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md
[L-UB]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/UndefinedBehavior.rst
[L-ATOMICS]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/Atomics.md
