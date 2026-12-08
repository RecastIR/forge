# CPU.3d sequence dependencies and LLVM semantics

## Baseline and scope

This audit starts at **`a6a96f2063fd445f45faa526559e900a6de1f4a9`**, the main
revision containing merged CPU.3c PR #72. It examines the six selected
[`sequence_observations.S`](../../tests/differential/fixtures/arithmetic/sequence_observations.S)
families and their existing production lowering. It adds no instruction,
admission rule, runtime capability, execution-state ABI or memory authority.
Windows x64 to macOS ARM64 remains the production target.

The experiment uses the existing standalone `forge_core` build and
[`generateIR`](../../compiler/src/lift/lift.h), through a small
[`lift_probe.cpp`](cpu3d-sequences/lift_probe.cpp) caller. That API performs the
same recovery, architectural proof, lowering and module verification as the
ordinary scalar function path. The selected export's RVA comes from independent
`llvm-readobj` inspection. The probe does not pretend to be the production CLI or
an ordinary fixture producer.

The final recorded producer and experiment use committed source revision
**`bd57698d0634b262f9fa3701ce8b83fed11ce99c`**, the published source
commit after integrating the documentation-only main update. The production files audited below remain
identical to the baseline. The [final report](cpu3d-sequences/report.json) and
[complete compact evidence archive](cpu3d-sequences/evidence-linux.zip) retain
the actual source/tool/artifact identities and observed results.

LLVM semantic references use the immutable upstream source revision
**`392dfff97d29b59d77e5cac6d4b6ef2585fe7117`**, already selected by CPU.3a.
The relevant [LangRef][L] sections were reread through GitHub at that revision
for this audit: wrapping arithmetic, shifts, memory attributes, undef/poison,
GEP, alignment, PHI/select and freeze. The returned file blob identity is
`61d23eeee39cc49abd46bdacaed4cf8bc32bccf5`. The actual tools used in the new
experiment report LLVM/LLD **23.1.5**; the report records each executable's own
version query and digest. Historical CPU.3a/CPU.3c files are not rewritten.

CPU.3c's fresh v3 native capture and combined hosted named acceptance remain
outstanding. The Linux experiment below supplies neither of those obligations.

## Bounded risks and observations

Each manifest enumerates complete `(vector, projection)` input pairs. Five
families have eight initialized states and four projections; SHR has ten states
and four projections: **200 scalar observations per configuration**. The four
invocations of a state differ only in the retained projection selector R11 at
the common sequence boundary. All claimed registers and flags are initialized
identically before that boundary. Source and observation controls are in
[`test_sequence_observations.py`](../../tests/differential/test_sequence_observations.py).

| Family | Dependency at risk | Selected downstream observation | Boundaries retained |
| --- | --- | --- | --- |
| `sequence_alias` | AH replacement followed by AX addition loses parent bits, reads stale RAX, or survives a later EAX overwrite incorrectly | Full RAX copied through R8 after both partial writes; full RDX; later EAX replacement; six ADD flags | These aliases, constants and read points only; no complete non-destination snapshot |
| `sequence_carry_borrow` | ADD-to-ADC carry or SUB-to-SBB borrow is lost; saved low/high operands acquire already-modified values | Four full results: low/high addition and low/high subtraction, with independent saved operands | CF is observed through the high result; outgoing ADC/SBB flags are not separately claimed |
| `sequence_flag_preserve` | MOV, LEA, CMOV or SET destroys the CMP result before its next consumer | SETB-containing parent, source witness, CMOVB result and distinct JB outcome | Only the required CF dependency; no claim that every arithmetic flag is preserved by every admitted form |
| `sequence_shift` | Dynamic count masking, masked-zero preservation, or the handoff to CMOVZ/ADC changes the result | Full shifted value, CMOVZ choice, ADC carry consumption, CF/PF/ZF/SF projection | Dynamic SHR EAX,CL; no AF/OF consumption; effective counts 0, 1, 2 and 31 |
| `sequence_join` | Full and partial predecessor writes or predecessor-specific CF are merged incorrectly | Merged parent and subsequent ADC, source witness and six resulting ADC flags | Both paths initialize the required state; no observation of an unproved flag |
| `sequence_stack` | Overlapping local stores corrupt readback/neighbor bytes, or an internal call loses the reloaded value or initialized CF | Complete modified qword, adjacent source qword, ADC after helper return and six resulting flags | Valid fixed local frame and existing direct call only; no fault, retry, concurrent access or physical-store claim |

The alias family deliberately has two different observation times. The value
copied through R8 must retain the AH/AX composition; the later EAX write must
replace it and clear the upper parent. The intervening MOVs preserve ADD's flags.
This is not a claim that the superseded partial result remains in the final RAX.

The carry/borrow family saves both original left operands before performing the
addition, then uses those saved originals for subtraction. Its negative controls
therefore distinguish losing incoming CF from reading the already-updated
operand. Signed-overflow and unsigned-wrap inputs are included, but the four
results do not independently certify all final arithmetic flags.

## LLVM assumptions and their source relationship

The rows below describe emitter obligations and the selected test that reaches
them. The experiment's successful verifier results establish structural validity
only; the separate expected/reference/execution comparisons establish the stated
bounded observations.

| Mechanism | Guest requirement and lowering precondition | Applicable LLVM requirement | Source and selected coverage; residual risk |
| --- | --- | --- | --- |
| `nsw` / `nuw` | ADD, SUB, ADC, SBB and address arithmetic wrap at their guest width. `IntegerSemantics::addSub` emits ordinary add/sub and computes carry separately. | Overflow under a promised no-wrap condition produces poison. [L] | [integer.cpp](../../compiler/src/lift/integer.cpp), `addSub`/`arithmetic`; [lift.cpp](../../compiler/src/lift/lift.cpp), `effectiveAddress`. Alias/carry/join/stack exercise wrap and carry. Optimizer-inferred flags still require valid range reasoning; there is no blanket ban. |
| `exact` | SHR may discard nonzero bits. The selected result and last-bit carry shifts make no exactness assertion. | An `exact` right shift requires all discarded bits to be zero. [L] | `IntegerSemantics::shift`; shift vectors include discarded one bits. Neither baseline nor O2 selected modules contains `exact`. This does not audit other opcode families. |
| Shift counts | Mask CL to 31 for EAX; execute both result and last-bit calculations with valid distances, including effective zero. | Shift counts must be less than the LLVM operand width. [L] | `shift` masks count, extends the operand to i64 and masks `n-1` to 63 before the auxiliary shift. `sequence_shift` covers raw 0/32/64/96, 1/33, 2 and 31/63. Narrow byte/word shifts are outside this slice. |
| `undef` / `poison` | Every observed input bit must be concretely initialized; a physical backing bit cannot substitute for architectural availability. | Undef is not a stable value; poison must not reach uses requiring defined values. [L] | `Translator::readSaved`, `read`, `require`; `entryRegisterDefinitions` in [group_analysis.cpp](../../compiler/src/lift/group_analysis.cpp). All six specimens initialize their non-argument operands. Incidental reference register contents are not expectations. |
| `freeze` | Opaque incoming nonvolatile values may be preserved as identities, but cannot become arbitrary concrete guest inputs. | Freeze fixes an arbitrary value; it supplies no architectural definition. [L] | [execution_context.cpp](../../compiler/src/lift/execution_context.cpp), `initializeRegisters`; origin marks and `read` guard consumption. These six specimens do not use opaque nonvolatile inputs; neither IR variant contains freeze. Save/restore of opaque nonvolatiles is an existing separate obligation. |
| `inbounds` | Guest VA arithmetic stays integer arithmetic. Native state/stack pointers must remain within their owned arrays. | An inbounds GEP requires its documented allocation and nonwrapping relationships. [L] | `effectiveAddress`; [memory.cpp](../../compiler/src/lift/memory.cpp), `checkedOffset`, `stackLocation`, `reserveReturn`; context slot helpers. Stack/call checks dominate selected accesses. These tests do not qualify arbitrary image or process-backed addresses. |
| Load/store alignment | Guest local bytes can be addressed at byte granularity; state entries retain their existing four-byte public alignment. | Alignment must not be overstated. [L] | `GuestMemory::load`, `store`, `stackLocation` use `Align(1)`; register views use `registerStateAlignment`; entry state loads/stores use `Align(4)`. Stack overlap tests exact bytes, not every unaligned access class. |
| Extension/truncation | AH/AX preserve unwritten parent bits; EAX clears bits 32–63; flag packing cannot overwrite values before capture. | Integer conversions retain or extend the selected bits according to their operation. [L] | `modeledRegister` in [operands.cpp](../../compiler/src/lift/operands.cpp); `loadView`, `storeView`, `writeSaved` in `lift.cpp`. Alias and join consume complete parent values; SHR consumes its dword result as a full register. |
| PHI / select | A converged consumer must receive the value and available flags belonging to its actual predecessor. | A PHI selects its incoming edge; select chooses the corresponding operand. [L] | `Translator::translate`, `connectEdgeFlags`, `connectFlags`; definition intersection in [call_flow.cpp](../../compiler/src/lift/call_flow.cpp). Join and masked-zero SHR cover distinct predecessor state. Physical flag PHIs do not override `provedFlags`. |
| Function attributes | Scalar observations must retain all externally visible effects; private state may be simplified. | Memory attributes constrain observable effects, and may permit private alloca operations. [L] | `emitEntryAdapter`/`emitNativeWrapper` and `emitGroup` attach no broad manual purity/noalias promise. Intrinsic attributes come from LLVM. Actual O2 scalar wrappers acquire `memory(none)` after private effects are proved eliminable. No external runtime service is in these specimens. |

The search for explicit `CreateNSW*`, `CreateNUW*`, `CreateExact*`,
`setHasNoSignedWrap`, `setHasNoUnsignedWrap`, `UndefValue`, alias-scope/TBAA and
manual function-memory attributes found no such use in these selected production
paths. That is a bounded source result. It does not mean the emitted modules
contain no `nuw`: LLVM's struct GEP construction already emits justified pointer
flags, and O2 infers additional integer facts. The emitted artifacts, not just
the spelling of the builder calls, were examined.

The source locations below are at the exact baseline revision; none of these
production files changes in CPU.3d. Function names give stable navigation if a
later revision moves the lines.

| Baseline source location | Audited relationship |
| --- | --- |
| `compiler/src/lift/integer.cpp:180–357` | `flagEffect`, `resultFlags`, `addSub`, `arithmetic`, `shift`: flag availability, wrapping arithmetic and bounded result/carry shifts |
| `compiler/src/lift/lift.cpp:189–346` | `loadView`, `readSaved`, `read`, `storeView`, `writeSaved`, `require`, `effectiveAddress`, `move`: register aliases, origins, conversions, flag proof and integer addresses |
| `compiler/src/lift/lift.cpp:811–884,935–949` | `lowerCall` and `emitReturn`: fixed-frame continuation checks, call effect, nonvolatile validation and returned flag state |
| `compiler/src/lift/lift.cpp:1030–1130,1147–1201` | Flag PHI edge connection, `Translator::translate`, `emitGroup`: actual CFG edges, proof/value separation, production target and layout |
| `compiler/src/lift/execution_context.cpp:116–177,339–413` | `initializeRegisters`, `emitNativeWrapper`, `emitEntryAdapter`: opaque identities, owned state, public alignment and scalar observation boundary |
| `compiler/src/lift/memory.cpp:35–78,169–185,236–269` | `checkedOffset`, `stackLocation`, `load`, `store`, `reserveReturn`, `pushReturn`, `popReturn`: byte accesses within owned stack and protected continuation slots |
| `compiler/src/lift/call_flow.cpp:56–69`; `group_analysis.cpp:1002–1009,1078–1088`; `operands.cpp:32–61` | Internal return effects, shared flag availability, entry definition proof and high-byte register offsets |

The applicable immutable LangRef sections are [add/sub and no-wrap][L-add],
[right shifts and exactness][L-shift], [undefined values][L-undef],
[poison][L-poison], [GEP][L-gep], [load alignment][L-load], [PHI][L-phi],
[select][L-select], [freeze][L-freeze] and [function attributes][L-attributes].

### Flags and control-flow definedness

`flagEffect` in `integer.cpp` records generated versus carried flags. Analysis
uses the same function in `FunctionAnalyzer::recordEffect`; consumers in
`Translator::require` need both a proved flag and an actual lowering value.
This shared availability function is not an independent arithmetic oracle.
The independent integer formulas and actual x64 executions remain necessary.

For dynamic SHR, the implementation carries initialized CF/PF/ZF/SF through
effective-zero selection. AF and OF cannot be established for all possible
dynamic counts and remain unavailable. The fixture captures only the four
available flags before ADC intentionally replaces them. The O2 graph may split
the effective-zero cases from the shifted cases, but each path must supply its
own resulting flag values at the common consumers.

For the join, one predecessor copies the entire source into RAX and executes
CMP RAX,RAX, producing CF=0. The other writes AH and retains the original
comparison's CF=1. The common ADC must see the corresponding pair of register
value and carry. A merged register with the other predecessor's flag is wrong
even if each instruction is correct in isolation.

### Local stack and supported call boundary

`sequence_stack` reserves 56 bytes. Offsets 0–31 supply the existing call shadow
space; initialized qwords at offsets 40 and 48 fit below the caller's return
slot. The word write at 42 replaces bits 16–31 of the first qword; the byte write
at 47 replaces bits 56–63 with `0x5a`. The neighboring qword is independently
projected. A load of the first qword becomes RCX for the existing direct helper,
which executes only Intel-syntax `MOV RAX, RCX; RET`. CMP's initialized carry must
cross the loads, the call and the helper before ADC consumes it.

`Translator::lowerCall` stores physical flags before calling the recovered body,
uses `GuestMemory::pushReturn`/`popReturn` for the guest continuation, validates
the frame/nonvolatile contract, applies `callEffect`, and reloads only available
flags. An internal callee contributes its actual return effect. Imported calls
have different clobber semantics and are not covered here. `emitReturn` writes
back internal flags; the outer adapter verifies its own stack/continuation
requirements. The fixture restores RSP with LEA, leaving the captured arithmetic
flags unaffected before projection selection.

Successful scalar completion uses that existing validated boundary. It is not
an independent full RSP/continuation snapshot and says nothing about suspension,
exceptions, asynchronous callbacks, fault/retry, recursion, imports or concurrent
shared memory. Those limits remain visible in the claim and neighboring tracks.

## Actual baseline and optimized IR inspection

The [experiment](cpu3d-sequences/inspect_ir.py) retains each baseline/O2 module,
exact commands, output artifacts and tool identities. Baseline runs
`opt -passes=verify -disable-output`; O2 runs
`opt -S -passes=verify,default<O2>,verify`. Both native code-generation paths use
`llc -O=2`. Thus baseline means **unoptimized input IR**, not an unoptimized
machine-code pipeline. The standalone source build is Debug with the selected
LLVM distribution's RTTI setting; it is not an ordinary Debug fixture receipt.

The final source-bound capture reproduced these whole-module counts. They are
diagnostic observations, not shape requirements or proof that a particular pass
must fire. Native compilation also generates a Darwin ARM64 object from every
original IR module; this environment does not execute those objects.

| Family | IR lines baseline → O2 | Loads/stores baseline → O2 | PHIs baseline → O2 | Concrete transformation and surviving obligation |
| --- | ---: | --- | ---: | --- |
| Alias | 706 → 116 | 45/83 → 5/8 | 132 → 3 | Finite initialization becomes constant lookup tables; parent/alias stores become mask, shift, OR and i16 ADD. Complete post-composition parent, source and later dword replacement remain distinct values. |
| Carry/borrow | 678 → 132 | 41/71 → 10/7 | 132 → 10 | Private register storage is promoted; unused flag calculations disappear. Unsigned comparisons still feed the high ADD and the borrow-adjusted subtraction. Projection branches sink calculations to their actual consumers. |
| Flag preservation | 689 → 116 | 41/80 → 7/7 | 150 → 7 | The guest JB diamond becomes a select; CMOVB and SETB share the surviving unsigned comparison. Eliminating the other flags is valid because this claim observes only CF's consumers. |
| Dynamic shift | 891 → 150 | 55/99 → 3/9 | 156 → 13 | Known finite count classes split zero and nonzero paths. Masked-zero paths retain their CMP-derived flags; nonzero paths retain shifted-bit carry. Merged flags still feed CMOVZ, ADC and packing. |
| Join | 755 → 116 | 47/84 → 5/9 | 150 → 3 | Partial-write masks and a pair of selects replace the predecessor diamond. One value selects the pre-ADC merged parent; another selects the appropriate carry-adjusted result. Their relationship remains observable. |
| Stack/call | 1058 → 136 | 83/113 → 6/7 | 138 → 6 | The private guest stack and direct helper disappear. SROA/store forwarding produce the exact word/byte mask and replacement constant, then the carry-dependent result. The neighboring source remains separate. |

The stack module is a useful concrete counterexample to an IR-shape acceptance
rule. Baseline contains byte/word/qword stores, bounds/mark checks, the direct
helper call and protected-continuation checks. O2 has no guest-body function,
no alloca and no local guest-stack load/store. Its scalar result still matches
all four projections for all eight states. Therefore these observations establish
local-byte **semantics**, not an actual optimized native store, stable backing
address, fault location or guest-event ordering.

Some optimizer-added assumptions were examined directly:

- The shift module adds `nuw nsw` to the internal count-plus-63 calculation;
  that count is one of 1, 2 or 31 on its nonzero path. Its shifted dword result
  plus one-bit carry also fits well inside i64.
- Flag packing gains bounded `shl nuw` or `shl nuw nsw`, with input bits confined
  to their declared positions. These flags do not attach to unrestricted guest
  ADD/SUB in the carry chain.
- The stack result has high byte `0x5a` before adding at most one. The inferred
  no-wrap addition follows that finite range; it does not generalize to an
  arbitrary guest stack value.
- Lookup-table inbounds GEPs are reached only after the unsigned selector bound
  check. Scalar wrappers may acquire `memory(none)` because the remaining loads
  are private constant tables and the state is invocation-local. The preserved
  register-state adapters keep `memory(argmem: readwrite)`.

These are source-and-artifact-backed explanations for the observed transformations.
They are not independent proofs of every optimizer inference or every possible
input. No number of IR nodes, stores, branches or guest-looking operations is a
qualification requirement.

## Independent outcomes and controls

The supplemental experiment executes the existing fresh
[`unicorn_reference.execute`](../../tests/integration/unicorn_reference.py)
against the assembled PE **before reading the lift probe or querying native-only
tools**. It uses pinned Unicorn 2.1.4, EFLAGS=2, the existing explicit registers
and stack, a 1,000-instruction limit, and the existing exact return-address/RSP
checks. Each reference input owns a fresh engine. Expected streams come from
the ordinary manifests. The capture requires the complete ordered matrix and
checks its exact exit/stdout/stderr expectation against the independent sequence
formulas before running that family; an empty or truncated manifest cannot pass.

The same retained IR is additionally compiled with an explicit
`-mtriple=x86_64-unknown-linux-gnu` override and the existing scalar native
harness. This is supplemental translated execution. It does not extend Forge's
supported host set, validate a production Linux backend, or replace an ARM64
native result. The original target triple/data layout remains visible in the
retained modules and the override is recorded in every applicable command.

| Outcome | Actual local result | Meaning and limit |
| --- | --- | --- |
| Guest profile/reference setup | Six section-local PE exports plus one recovered helper | Exact assembled input identity retained; no arbitrary PE program claim |
| Independent reference agreement | 200/200 Unicorn scalar observations | Actual reference execution, independent of production success |
| Production admission | Six of six accepted | Existing production proof/admission accepts this bounded slice |
| LLVM verification | Six baseline and six O2 modules verify | Structural correctness only |
| ARM64 object generation | Twelve original Mach-O ARM64 relocatable objects, with inspected headers | No Darwin link or execution was performed |
| Supplementary baseline execution | 200/200 exact observations | Linux x64 retargeted code only |
| Supplementary O2 execution | 200/200 exact observations | Separate optimized artifacts and executions |
| Lowered-IR mutation | Both variants detect the intended 32-output mismatch | Test-only result corruption; not positive semantic observations |

The lowered-IR mutation changes the scalar wrapper's return to XOR its result
with one, then separately verifies/compiles/executes the mutated baseline and
the O2 module derived from it. Each execution must complete normally, return
exactly each expected value XOR one, and fail the existing comparator only for
stdout. Malformed IR, crashes, missing output or an unrelated mismatch cannot
satisfy this control. Production lowering is never modified to inject a fault.

No unexpected guest semantic or baseline/O2 mismatch was found in this bounded
experiment. Two setup issues were corrected before the successful run: the local
LLVM libraries require a matching `-fno-rtti` standalone core build, and the
research probe initially looked for exports in `FunctionAnalysis` metadata,
which deliberately omits them. The latter failed before production admission;
the earlier run still retained all 200 successful independent references. Those
are harness/configuration corrections, not discovered production CPU defects.

## Retained capture and measured cost

The final report records all 200 ordered inputs and independent reference
results before the production probe is queried. Its 84 experiment source
identities match the recorded commit and remain unchanged at completion. The
producer record separately binds the actual CMake configure, unchanged core
build and probe link to their committed source snapshots and retained tool,
configuration, archive and executable identities. All 64 report-listed artifact
digests were rechecked when packaging the archive; the archive's CRC check also
passed.

The archive contains `final/report.json`, `final/producer-build-record.json`,
the exact PE input, baseline/O2 IR, generated objects and supplemental native
executables, complete command outputs, CMake configuration and producer logs.
Its separate `setup/` directory preserves the original failed run's report and
earlier configure/build logs unchanged. `setup/notes.json` identifies those
earlier working-tree attempts and their limitations. No raw log was retained
for the initial RTTI link failure, so that error is recorded as narrative
metadata rather than a reconstructed log. The final successful capture never
overwrites or relabels the failed attempt.

Publication gave the source a new commit identity without changing its tree.
The preceding successful capture remains unchanged at
`setup/prepublication/report.json`, together with all of its raw artifacts.
Its source commit `57e4617e19b1efbcc458d87246b9ccb0b7a0f1b5` and the published
commit both have tree `731d39914053fbeeb932d055e0788b33776ff7f9`. The 331,327-byte
`setup/prepublication-source-history.bundle` retains the original local history;
its prerequisite public main commits, exact digest and successful Git bundle
verification output are retained in the adjacent publication notes. Fetching
those public prerequisites allows the older capture source IDs to be recovered.
The final producer and inspection were nevertheless rerun from the published
commit; the earlier capture was not relabeled with the new revision.

| Measured local phase | Seconds |
| --- | ---: |
| Fresh recorded producer, total | 26.631057 |
| CMake configure | 0.805338 |
| Unchanged production core build | 21.344853 |
| Probe link | 3.076692 |
| Inspection, total | 4.865674 |
| Input matrix/expectation validation | 0.002054 |
| Independent fresh reference execution | 0.113147 |
| Production analysis and IR translation | 0.042836 |
| LLVM verification and O2 | 0.169460 |
| ARM64 object generation | 0.197377 |
| Supplemental native compilation | 1.014441 |
| Supplemental native execution | 0.026943 |
| Exact positive comparison | 0.000454 |
| Mutation verification, compilation, execution and comparison | 0.173484 |
| Committed producer-record validation | 0.901161 |

The report keeps the finer stage costs, including source identity, tool queries,
PE preparation and evidence inspection. These phase samples do not sum to the
total: orchestration and additional digest work also cost time. Final report
serialization falls outside the reported total's timing boundary. The existing
core is built once, the guest PE once, and each native
configuration once per family; all state/projection inputs reuse those
artifacts. These Linux measurements do not estimate hosted macOS allocation or
ordinary CI latency.

Final experimental files occupy 616,583 bytes before the 180,857-byte JSON
report. Including the separately retained setup attempts, the evidence archive
has 149 entries, 2,030,054 uncompressed bytes and **698,589 compressed bytes**. Its
SHA-256 is
`a9ad7a57c16dd17d427f7f540328a1dc584d38029d893bad84b61d0743bf73b2`.

## Reproduction and remaining acceptance

The narrow [`capture_producer.py`](cpu3d-sequences/capture_producer.py) helper
builds the existing standalone core in a fresh disposable directory beneath
`build/tmp`, using the selected LLVM installation, `FORGE_BUILD_CLI=OFF`,
`BUILD_TESTING=OFF` and its matching RTTI configuration. It links the probe to
that archive and the LLVM libraries identified by `llvm-config`. It records the
actual configure/build/link commands and logs, source snapshots before/after,
source revision, compiler identity, cache identity, core archive and linked probe
identities. This diagnostic build record is separate from ordinary producer
receipts and adds no qualification-evidence format. No production build rule was
changed. The first environment's `llvm-config --system-libs` named `-lxml2`
without an installed development symlink, so its actual link command used the
existing `/usr/lib/x86_64-linux-gnu/libxml2.so.2` path. No dependency was downloaded.

From committed experiment inputs, with pinned Unicorn 2.1.4 already available,
run:

```sh
python3 -B docs/research/cpu3d-sequences/capture_producer.py \
  --cmake /path/to/cmake \
  --llvm-bin /path/to/LLVM-23.1.5/bin \
  --output build/tmp/cpu3d-producer-fresh

python3 -B docs/research/cpu3d-sequences/inspect_ir.py \
  --llvm-bin /path/to/LLVM-23.1.5/bin \
  --lift-probe build/tmp/cpu3d-producer-fresh/lift_probe \
  --producer-build-record build/tmp/cpu3d-producer-fresh/build-record.json \
  --output build/tmp/cpu3d-ir-fresh
```

Where needed, give the build helper `--xml2-library` with the existing library's
absolute path to record that explicit local substitution. The capture validates
the build record against committed and current source contents, actual tools,
archive, configuration, probe and logs. It binds the probe's schema/status/RVA
to the selected case and to the emitted module's root, state adapter, target
triple and data layout. It reads the actual generated object header before
calling an object Darwin ARM64. The nine hermetic controls in
[`test_inspect_ir.py`](cpu3d-sequences/test_inspect_ir.py) reject stale producer
inputs/artifacts, incomplete matrices, inconsistent probe reports and wrong
object architecture.

The output directory must be new. The report retains unsuccessful stages,
completed references, per-configuration artifact identities and timings; it
does not convert an unavailable native stage into a pass. Source identities are
compared with the recorded Git revision and rechecked after capture. A current
digest is not a reviewed ordinary observation contract.

Ordinary Debug/Release producers, baseline/O2 native execution, Wine reference
receipts and the existing named qualification evaluator remain authoritative.
The experiment introduces no job, runner allocation, reference backend,
qualification registry or automatic instruction-form promotion. Fresh v3
CPU.3c native captures and combined hosted acceptance remain separately required.

[L]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md
[L-add]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md#add-instruction
[L-shift]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md#lshr-instruction
[L-undef]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md#undefined-values
[L-poison]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md#poison-values
[L-gep]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md#getelementptr-instruction
[L-load]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md#load-instruction
[L-phi]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md#phi-instruction
[L-select]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md#select-instruction
[L-freeze]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md#freeze-instruction
[L-attributes]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/docs/LangRef.md#function-attributes
