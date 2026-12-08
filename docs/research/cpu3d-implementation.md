# CPU.3d instruction-sequence and LLVM optimization qualification

## Baseline and acceptance boundary

The implementation baseline is `main` at
[`a6a96f2063fd445f45faa526559e900a6de1f4a9`](https://github.com/RecastIR/forge/commit/a6a96f2063fd445f45faa526559e900a6de1f4a9),
the merge of CPU.3c / CPU.3c.1–CPU.3c.3 in
[PR #72](https://github.com/RecastIR/forge/pull/72). Windows x64 → macOS ARM64
remains the sole implementation target. No production compiler, runtime, CLI,
instruction-admission rule or execution-state ABI is changed.

Before the final capture, the branch also integrated documentation-only `main`
revision [`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`](https://github.com/RecastIR/forge/commit/9860bc2bac5a7536ffa863abd8b00b4685ccf24b).
Implementation sources and all final experimental inputs are committed at
[`bd57698d0634b262f9fa3701ce8b83fed11ce99c`](https://github.com/RecastIR/forge/commit/bd57698d0634b262f9fa3701ce8b83fed11ce99c).
Later evidence/documentation commits do not alter those measured inputs.

The GitHub interface published exactly the reviewed local source tree
`731d39914053fbeeb932d055e0788b33776ff7f9` under that new commit identity after
the local Git client lacked push credentials. Final producer, inspection,
native-control and current-cost captures were rerun from the published commit.
The earlier local capture and its committed source history remain separately
recoverable from the retained archive; no earlier report was relabeled.

Six bounded sequence families add **200 ordered scalar projections per execution
configuration** to the existing ordinary suite. Independent integer expectations,
native x64 specimen controls, fresh Unicorn execution of exact PE text,
production admission, baseline/O2 IR inspection and deliberately incorrect
specimen/IR controls are separate observations. None automatically certifies a
participating instruction form.

**Native macOS ARM64 ordinary Debug/Release baseline/O2 execution, associated
Wine receipts, fresh v3 CPU.3c native capture and combined hosted named acceptance
remain outstanding until the existing owners validate fresh evidence.** Merging
PR #72 does not discharge its requirements. Locally emitted ARM64 objects have
not been executed here. Supplemental Linux execution supplies no required
ordinary or independent-capture receipt. The known unrelated hosted bottleneck
is not awaited for publication.

The [instruction qualification contract](../instruction-qualification.md) remains
authoritative. CPU.3d uses its existing `kind: sequence`, ordinary cases, reviewed
observation contracts, baseline transitions and evidence-derived evaluator. It
adds no second sequence registry, reference engine, state snapshot or writable
guest context. CPU.3e owns fault/memory-event work; CPU.3f owns larger campaigns.

## Selected sequences and architectural observations

The new assembly is
[`sequence_observations.S`](../../tests/differential/fixtures/arithmetic/sequence_observations.S).
Each manifest uses the existing integer driver and takes
`(vector_index, projection_index)` through `i64(i64,i64)`. Its entire ordered
decimal output, exit status and stderr compare exactly. Both Debug and Release
are enabled; baseline IR and O2 retain distinct execution records.

| Ordinary case | Selected dependency | Four projections, in order | Vectors |
| --- | --- | --- | ---: |
| `arithmetic/sequence_alias` | MOV AH,DL → ADD AX,1 → full RAX consumer; later MOV EAX,EDX replaces the earlier value | Composed parent; preserved RDX; zero-extended replacement; six ADD flags | 8 |
| `arithmetic/sequence_carry_borrow` | ADD RAX,RCX → ADC RDX,R8; SUB R9,RCX → SBB R10,R8 | Addition low/high words; subtraction low/high words | 8 |
| `arithmetic/sequence_flag_preserve` | CMP RCX,RDX → MOV/LEA → CMOVB, SETB and JB | SETB-containing parent; source; conditional-move value; branch witness | 8 |
| `arithmetic/sequence_shift` | CMP seed → SHR EAX,CL → CMOVZ and ADC | Post-SHR parent; ZF-selected value; CF-dependent sum; CF/PF/ZF/SF | 10 |
| `arithmetic/sequence_join` | CMP/JB selects a full write or AH write; paths join before ADC | Merged parent; dependent result; source; six ADC flags | 8 |
| `arithmetic/sequence_stack` | Local slots → overlapping writes → reload → internal MOV helper → ADC | Readback through call; adjacent slot; dependent result; six ADC flags | 8 |

These claims name complete encoded specimens, including initialization,
projection helpers and validated return. Helpers can affect liveness and
optimization; this is not an invisible instruction-step observer.

Alias inputs have mixed nonzero upper bits and include AX wrapping from `ffff`
to zero, signed overflow from `7fff` to `8000`, unwritten parent-bit preservation
and replacement by a later dword write. Carry/borrow inputs test both dependency
outcomes, unsigned wrap and signed-overflow boundaries. Low/high results also
compare with independent 128-bit addition/subtraction; final chain flags are
outside that claim.

The preservation family distinguishes CMP's live CF from earlier seed flags that
CMP replaces. MOV, LEA, CMOVB and SETB preserve the consumed flag; both JB outcomes
return distinct values. At the join, the partial-write predecessor preserves
CF=1 while the full-write predecessor establishes CF=0 with `CMP RAX,RAX`. The
common ADC consumes the matching parent and carry.

Shift raw counts are `0, 32, 64, 96, 1, 1, 2, 31, 33, 63`: effective zero, one,
an interior count and the maximum count. Four masked-zero states give both
incoming values for each observed flag. The dword operation clears RAX's upper
half even on masked zero, as established by CPU.3c's retained observations.
Dynamic AF/OF are not consumed. CF/PF/ZF/SF are captured before ADC intentionally
replaces arithmetic flags; admission and proof rules are unchanged.

### Stack, calls and completion

The stack specimen reserves 56 bytes with Windows unwind metadata. Initialized
qwords at offsets 40 and 48 are separate from the 32-byte call shadow space.
The word at 42 and byte at 47 update only the first qword. The caller loads the
value into RCX; `sequence_stack_reload` performs `MOV RAX,RCX; RET`, preserving
carry for the later ADC. Another projection reads the adjacent slot. LEA restores
RSP without changing already captured flags.

Production entry/call contracts still validate return. The reused Unicorn helper
checks its exact stop address and final RSP. This is not a new target RSP snapshot
or general call-state observer. No arbitrary external call, guest exception,
retry, concurrency or memory-event claim is made. Guest local stack storage
differs from LLVM-generated native spills; scalar readback cannot prove that an
optimized native store occurred.

### Equivalent state across projections and linked checks

The selector moves from RDX to excluded R11 and is erased from RDX before finite
initialization. No sequence consumes R11 before capture. Each vector's four runs
therefore have equal claimed registers, flags, initialized memory and control
inputs. Flags are captured before selector comparisons replace them. Complete
non-destination preservation is not claimed.

[`build.py`](../../tests/differential/build.py) checks the exact contiguous
dependency/capture block, full-width projections, numeric branch destinations,
and real stack-helper metadata and instructions. Setup cannot reach a dependency
interior, projection or return while bypassing the declared boundary. Finding
expected mnemonics on some reachable path is insufficient. Selector use before
capture rejects.

## Independent expectations and reference policy

Literal manifests own the ordered inputs and exact expected streams.
[`test_sequence_observations.py`](../../tests/differential/test_sequence_observations.py)
derives them with mathematical integers, byte/word replacement, little endian
slot updates and independent flag formulas. It imports no Forge semantic helper.
Complete projection matrices are mandatory: empty, truncated, odd-length,
duplicated or reordered declarations reject.

| Mechanism | Established scope | Limit |
| --- | --- | --- |
| Independent formulas | Finite expected results, carry/borrow and defined flags | No execution evidence |
| Existing ordinary Wine producer | Original Windows executable under its pinned contract, separately for Debug/Release | Fresh receipts still required |
| Fresh Unicorn 2.1.4 helper | Exact PE text, explicit state, instruction budget and checked completion | Section-local integer profile; no Windows platform behavior |
| Existing scalar harness and SysV-to-Windows bridge | Actual GNU-linked x64 bytes and resolved CALL, compared with independent expectations | Supplemental Linux hardware reference |
| Production core and LLVM tools | Actual admission, baseline/O2 IR and ARM64 objects | Object creation is not execution |
| Explicit Linux code-generation override | Translated baseline/O2 scalar behavior on local x64 | Supplemental target; no ordinary macOS receipt |

The IR experiment completes all selected fresh Unicorn references before reading
the probe or querying native-only tools. A later producer/setup failure retains
the completed references. The existing helper is reused; no reference engine is
added. PE identity, RVA, exact inputs, observations, tool/source identities,
commands and separate variant artifacts are retained. Reference disagreements
are failures, never resolved by selecting whichever matches Forge.

## LLVM assumptions and observed transformations

The [bounded source and LLVM audit](cpu3d-llvm-semantics.md) maps participating
paths to overflow flags, exact arithmetic, shift masking, poison/freeze,
`inbounds`, alignment, extensions, PHIs and function attributes. Each mapping
records the guest requirement, production precondition, LLVM requirement, source
location, selected test and remaining gap.

The experiment builds the unchanged production core using its existing
standalone configuration and calls normal analysis, `generateIR`, verification
and publication APIs. Generated IR still targets Darwin ARM64. Baseline uses
`opt -passes=verify`; O2 uses `opt -passes=verify,default<O2>,verify`. Both ARM64
object paths use `llc -O=2`. Supplemental Linux execution explicitly overrides
the triple at code generation and reuses the native scalar harness. The ordinary
CMake fixture path retains its existing `llc -filetype=obj` invocation. Baseline
IR does not imply unoptimized machine code.

Inspected transformations include finite-input table formation, dead flag
calculation elimination, reduced register/flag PHIs, conditional flow expressed
as select, and elimination of private stack storage and the trivial helper.
The declared downstream values and completion must survive; guest instruction
count and physical intermediate storage need not. Optimizer-inferred
`nuw`/`nsw` and memory attributes require their actual range/locality proof.
No blanket prohibition on valid transformations is introduced.

LLVM validity, admission, reference agreement, baseline execution and O2 execution
are independently reported. A pass at one layer cannot fill an absent layer.
Retained IR makes the transformations reviewable without treating the verifier
as a guest-semantics oracle.

## Regression controls

Eight actual native specimen mutations must terminate normally, produce the
complete independently predicted changed four-value tuple, and fail specifically
the existing stdout comparator. Crashes, malformed streams, unrelated projection
changes or assembler failures do not count as successful controls.

| Executed mutation | Required mismatch |
| --- | --- |
| Change a preserved upper parent bit | Composed parent |
| Feed a full-register consumer its previous value | Stale dependency |
| Replace ADC by ADD | Lost high-word carry |
| Replace SBB by SUB | Lost high-word borrow |
| Insert CMP before flag consumers | SETB, CMOVB and JB effects |
| Clear carry after masked-zero SHR | Preserved CF and downstream ADC |
| Use the other predecessor's full value | Joined parent and ADC |
| Corrupt one selected stack byte | Readback and dependent result/flags |

A separate lowered-IR control changes the scalar wrapper's return with XOR 1.
It must remain valid IR, verify and execute normally in each configuration, and
expose precisely the expected changed result in both baseline and O2. Production
lowering has no injection switch. Mutant runs add no positive qualification.

Owner/accounting controls reject missing O2 evidence, baseline records substituted
for O2, and matching execution under a stale observer. Relabelled baseline records
still reject the wrong compiler-input binding. Equal artifact bytes are not
prohibited when the separately produced baseline/O2 relationships are valid.
Shape controls reject wrong branch/projection targets, selector dependence,
changed helper flags and setup bypasses.

## Qualification accounting and CI integration

New claims use `x86-64.sequence.differential-sequence-` followed by `alias`,
`carry-borrow`, `flag-preserve`, `shift`, `join` and `stack`. Each has four required
dependency observations and an explicit exclusion of independent instruction
certification. Existing return and comparison contracts enforce completion.
Both ordinary fixture configurations, both target IR variants and matching Wine
references remain required.

There are **21 claims, 126 obligations and 13 active ordinary contracts**. The
prior 15 claims and their unobserved instruction effects and historical pilot
requirements remain visible. Satisfying a sequence cannot promote a participating
instruction or fill historical evidence. Enabled coverage grows from 138 to 150
rows without removing a case or configuration.

All 20 previous contract objects remain unchanged. Seven prior active ordinary
cases receive explicit successors because shared build/observation dependencies
changed; six new sequence v1 contracts use initial-adoption records. Exact old/new
identities and reasons use the existing transition mechanism. There are 33
retained contracts and 31 transition records (18 form and 13 observation
transitions). These are requests for maintainer review, not automated approval.

The existing `differential` CTest, regression gate, Dev/Sanitize responsibilities,
fixture/reference producers and macOS allocation policy remain. The sequence
semantic check enters the existing CTest/native oracle set and Linux stage. The
gate preserves seven prior named selections and requires six new sequence claims.
All 16 hosted job identities and runner assignments remain; no dedicated native
job is added. Fresh independent captures still require v3, and historical v2
records are not relabelled. A structural-only report correctly gives 20
unqualified claims and one unknown unsupported claim; it invents no execution.

## Defect inventory and follow-up boundary

The selected source/IR/native experiments have not established a production
sequence mismatch. Initial experimental setup failures remain failures: the
standalone LLVM distribution needed matching no-RTTI compilation, and the probe
initially requested exports from function-analysis metadata that deliberately
omits them. The corrected probe uses an independently established PE export RVA.
No production parser, admission or semantics were changed to accommodate it.

Review corrected two new test-infrastructure false-pass paths: setup could bypass
a sequence while leaving it reachable elsewhere, and shortened input declarations
could omit observations. Dedicated controls reject both. Supplemental provenance,
probe output and object architecture also have explicit validation; source
digests alone cannot establish an arbitrary probe executable's build identity.

If native execution later disagrees, retain unchanged input, reference and both
IR variants, identify the first established divergence and create a separate
production correction task. Check input IR validity and truthful assumptions
before calling an O2-only mismatch an LLVM defect. No production correction is
silently folded into CPU.3d.

## Memory and resource safety

New ordinary fixtures use initialized registers and a bounded guest stack. Scalar
copies introduce no retained borrow or writable execution owner. The helper uses
the admitted frame/call contract and restores ordinary return. The reused Unicorn
helper owns a fresh emulator per invocation with explicit mappings and bounded
execution. Native subprocesses have deadlines and scoped temporary artifacts.
The production probe retains its parsed image while generation borrows it and
publishes IR while the LLVM context remains alive. These ownership checks do not
substitute for native Darwin sanitizer execution.

## Retained experimental results

The final [inspection report](cpu3d-sequences/report.json) records the source
revision, complete inputs, independent observations, production admission,
separate IR variants, actual tool identities, commands, timings and artifact
digests. The [complete compact archive](cpu3d-sequences/evidence-linux.zip)
contains that same report, all generated IR, objects and supplemental executables,
the recorded producer build/cache/logs, and earlier setup failures kept apart
from successful evidence. The [LLVM audit](cpu3d-llvm-semantics.md) describes
archive verification and fresh reproduction.

| Layer | Actual final result | Scope |
| --- | --- | --- |
| Guest input | All six complete finite matrices validated | 200 scalar observations per configuration |
| Independent Unicorn 2.1.4 | 200/200 agree, with checked stop and RSP | Executed before the lift probe or native-only tools were required |
| Native GNU x64 originals | 200/200 agree | Actual linked specimen bytes; supplemental Linux hardware reference |
| Production admission | 6/6 accepted | Unchanged production recovery, proof and lowering |
| LLVM validity | 6 baseline + 6 O2 modules verify | Separate `verify` and `verify,default<O2>,verify` commands |
| Darwin ARM64 code generation | 12/12 objects produced and headers checked | Mach-O ARM64 relocatables; no native Darwin execution |
| Supplemental Linux baseline | 200/200 agree | Explicit x64 code-generation override, `llc -O=2` |
| Supplemental Linux O2 | 200/200 agree | Separately optimized, compiled and executed artifacts |
| Native specimen mutations | 8/8 intended semantic mismatches detected | Normal completion and exact predicted mutant tuples |
| Lowered-IR mutation | Both variants detect all 32 changed outputs | Valid IR, normal completion, stdout-only mismatch |
| Ordinary native/hosted qualification | Outstanding | No required target or reference receipt is inferred from these experiments |

The [native-control report](cpu3d-sequences/native-controls.json) retains exact
linked instruction bytes, including resolved internal calls, original and mutant
streams, independent expected changes, source identities and actual commands.
Its source set matches the same committed capture revision. Temporary GNU
executables were disposed after their observations and encoded identities were
recorded; the IR experiment's executable artifacts are retained in the archive.

The original failed export-lookup experiment remains a failed setup report even
though all 200 independent references completed. The initial RTTI probe-link
failure has narrative metadata and available surrounding configure/build logs;
its raw failing link output was not retained. Neither earlier setup attempt is
relabeled as the final source-bound producer build or positive target evidence.

## Measured qualification cost

These measurements are local Linux x64 wall times, not production macOS latency
or whole-ISA estimates. Each compiled original specimen is reused for all its
ordered inputs. The capture used LLVM/LLD 23.1.5, pinned Unicorn 2.1.4 and the
existing scalar harness. Detailed commands, tool identities and phase timings
are in the retained reports.

| Final inspection phase | Seconds | Work measured |
| --- | ---: | --- |
| Fresh producer build | 26.631 | Configure 0.805; unchanged core build 21.345; probe link 3.077; recording overhead included |
| Guest fixture preparation | 0.019 | Assemble/link one PE and inspect its export inventory |
| Input-vector generation | 0.002 | Complete six-family input and expected-value matrices |
| Independent reference execution | 0.113 | 200 fresh Unicorn invocations |
| Translation | 0.043 | Six production admissions and baseline modules |
| LLVM verification and optimization | 0.169 | Six baseline verification and six O2 pipelines |
| ARM64 object generation | 0.197 | Both original variants for all six families |
| Supplemental native compilation | 1.014 | Existing harness, Linux objects and executable links |
| Supplemental native execution | 0.027 | 400 original baseline/O2 observations |
| Exact original comparisons | <0.001 | Independent expected streams versus execution |
| Artifact and object validation | 0.041 | Hashes and actual Mach-O ARM64 header inspections |
| Recorded producer validation | 0.901 | Committed inputs, tools, archive, cache, linked probe and logs |
| Source identity / tool identity | 0.235 / 0.050 | Current and committed bytes; selected executable identities |
| IR mutation verify / compile / execute / compare | 0.027 / 0.137 / 0.010 / <0.001 | Two negative-control variants, separate from positive observations |
| Complete inspection capture | 4.866 | Excludes the fresh producer build and final report serialization; includes orchestration |

Phase measurements do not form an exhaustive partition of total wall time.
Additional digest work and subprocess orchestration also cost time. Final JSON
serialization occurs after the reported total timer is sampled. These are
bounded observations on a shared host, not a benchmark
showing optimization throughput or a scheduling guarantee.

The [contract-cost record](cpu3d-sequences/contract-costs.json) compares the exact
CPU.3c implementation baseline with stable current inputs. It preserves original
baseline samples and superseded development samples rather than overwriting
them. Final source hashes match the publicly retrievable capture revision, with
HEAD fixed throughout the final measurements. Superseded batches retain their
own source identities and measurement notes.

| Workload | CPU.3c baseline | CPU.3d current | Interpretation |
| --- | ---: | ---: | --- |
| Structural/base validation | 0.432 s median of 3 | 0.342 s median of 3 | Host noise dominates this small check; no speedup claim |
| Accounting test subprocess | 74 tests; 14.987 s median of 3 | 76 tests; 28.814 s, 1 final sample | About 13.827 s more in this shared-host sample; larger contract inventory and controls |
| Structural JSON | 1,315,926 bytes | 2,004,568 bytes | 688,642 bytes of additional detailed accounting output |
| Native x64 semantic/control capture | 168 originals + 7 mutations; 1.668 s | 200 originals + 8 mutations; 1.396 s | One same-host sample each; different specimens, no comparative speed claim |
| Native-control report | 46,608 bytes | 159,431 bytes | Current report includes complete linked bytes and mutation provenance |
| Native temporary artifacts | 241,808 bytes | 400,622 bytes | Disposed after capture |

The comparison capture is retained as
[`cpu3c-native-comparison.json`](cpu3d-sequences/cpu3c-native-comparison.json).
It is a fresh supplemental measurement using unchanged CPU.3c inputs, not a
replacement for any historical evidence file.

The final IR directory uses 616,583 bytes before its 180,857-byte report.
The archive is 698,589 compressed bytes and contains 2,030,054 uncompressed bytes,
including separate setup records, the earlier local capture and its 331,327-byte
source-history bundle. It retains 149 entries, including all 64 artifact
identities in the final report and all 64 from the preceding capture. The large locally built core archive,
probe and toolchain are identified by digest and reproducible commands; they are
not copied into the repository. Revalidating their producer relationship after
the local build is discarded requires a fresh recorded build.

## Validation and remaining requirements

The tests below exercise the implemented source snapshot. The retained evidence
does not depend on treating a structural check as an execution receipt.

| Check | Result |
| --- | --- |
| `python3 -B tests/differential/test_sequence_observations.py --native-controls docs/research/cpu3d-sequences/native-controls.json` | 9 tests passed; six originals and eight actual native mutations passed their declared controls |
| `python3 -B -m unittest discover -s docs/research/cpu3d-sequences -p test_inspect_ir.py -v` | 9 producer/observer false-pass controls passed |
| `python3 -B tests/differential/test_fixture_shape.py` | 31 tests passed; separate checks also accepted all six actually linked PE bodies and the stack helper |
| `python3 -B tests/differential/test_manifests.py` and `python3 -B tests/differential/manifests.py` | 6 tests passed; all 93 manifests validated |
| `python3 -B tests/differential/test_qualification.py` | 76 passed, zero skips on final measured source set |
| `python3 -B tests/differential/test_qualification_evidence.py` | 65 passed, zero skips with pinned Unicorn |
| `python3 -B tests/differential/test_coverage.py` | 50 passed |
| `python3 -B tests/differential/test_differential.py` | 51 run: 50 passed and one expected case-insensitive-volume skip on this Linux filesystem |
| `python3 -B tests/differential/reference/test_runner.py` | 17 passed |
| `python3 -B docs/research/guest-instruction-qualification/test_independent_reference.py` | 124 passed with pinned Unicorn |
| `python3 -B tests/integration/test_unicorn_reference.py` | 16 reset/isolation controls passed |
| `python3 -B docs/research/guest-instruction-qualification/test_validate_evidence.py` | 27 historical evidence controls passed |
| `python3 -B docs/research/guest-instruction-qualification/validate_evidence.py` | Full original CPU.3a producer/source replay passed: six receipts and 131 supplemental negative controls; no new instruction observations |
| `python3 -B docs/research/guest-instruction-qualification/validate_sources.py` | 107 file identities, 81 pinned Forge links, 38 relative links and 12 decision IDs passed; optional upstream byte caches were not supplied |
| Historical `pilot.py verify-independent --require-complete` and `--require-control` | Original CPU.3c run415 nominal/Windows pair and failed target control passed their respective owner validators, including full Git source and v2 producer applicability checks |
| `python3 -B tests/differential/test_architectural_observations.py` with its optional native controls | 5 tests; 168 original projections and 7 actual native mutations passed |
| `python3 -B tests/differential/qualification.py --structural-only --base-ref a6a96f2063fd445f45faa526559e900a6de1f4a9` | Passed; 21 claims, 126 obligations, 13 current observers unchanged; 20 unqualified and one unknown |
| `make format-check` using LLVM 23.1.5 and the existing CMake installation | Passed; standalone probe also passes `clang-format --dry-run --Werror` |
| Python 3.9 grammar compatibility for changed Python modules | Passed |
| Fresh standalone `forge_core` and probe build | Passed using the existing core-only configuration and matching LLVM no-RTTI mode |
| `git diff --check` | Passed |

The [validation-log archive](cpu3d-sequences/validation-logs.zip) retains the
historical command index, owner results, source/byte-preservation checks,
independent-reference and reset test logs, and native prerequisite failures.
All 55 retained historical evidence/measurement/ledger files (5,778,618 bytes)
are identical to the implementation baseline. The broader 79-file CPU.3a/CPU.3c
source/document/data scope (6,438,692 bytes) is also unchanged. Historical v2
owner validation does not upgrade those records to v3.

One historical audit applicability check remains a pre-existing failure:
`inventory.py` exits 1 at both HEAD and implementation baseline `a6a96f2`, because
five paths already differ from its much older recorded audit. Those paths are
`compiler/src/lift/lift.cpp`, `tests/differential/cases.json`,
`tests/differential/coverage-baseline.json`, `tests/integration/test_executable.py`
and `tests/integration/test_process.py`. The exact same command with
`--target 34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f` passes the original 39-file
applicability check and still reports 49 categories unknown. No historical
inventory was rewritten to conceal this limitation. Logs retain all three
results separately.

`make lint`, `make test CONFIG=Debug` and `make sanitize` were invoked and each
stopped at the existing provisioned-preset prerequisite with exit 2. The requested
`lint`, `dev` and `sanitize` build directories are unavailable here. These are
unavailable native checks, not passing lint, CTest or sanitizer runs. The
standalone Linux core build is not a substitute for those production checks.

The required next evidence remains ordinary Windows fixtures and Wine references,
macOS ARM64 Debug/Release baseline/O2 executions, fresh v3 CPU.3c native captures,
and combined hosted named qualification acceptance through existing owners.
Publication does not wait for the known unrelated hosted bottleneck. The PR is
left unmerged for maintainer review of scope, explicit contract transitions and
remaining native acceptance.
