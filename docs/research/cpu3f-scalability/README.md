# CPU.3f — Scalable deterministic and randomized qualification

This is a bounded qualification methodology and implementation pilot. It adds
reproducible operand campaigns to existing case owners and removes measured
redundant accounting work. It does not expand production admission, implement
instruction semantics, or establish whole-ISA correctness. **Windows x64 →
macOS ARM64 remains the sole production target.** Linux results below are
supplemental; the native and hosted acceptance requirements remain outstanding.

The [CPU.3f.1 correction report](correction/README.md) records independent
preparation failures, incomplete-capture replay and exact native reference
object provenance. Its captures and measurements are separate from the original
CPU.3f results and retained artifacts below.

## Baseline, integration and authority

The comparable accounting investigation began at merged CPU.3e.1 main,
`7fce6b2d246a72bc553bd00d5039f58a62e62135` (PR #91): 26 claims, 139 semantic
obligations, 138 retained observation contracts, 18 active contracts and 18
named hosted requirements. Its measurements retain that exact inventory and
the actual dirty implementation snapshots. They are not relabeled as measurements
of the final registry.

Main subsequently advanced to `b06c66cd9e666cdee283a2a3d5b68b6f16344db0`,
including CONC.2a (#87), MEM.2b.1/MEM.2b.1a (#82), and REC.1/REC.1a (#89).
Those accepted source changes, observation-contract successors, historical
transitions and restrictions are preserved. The final source and exact inventory
identities are recorded with the campaign captures and the preservation audit.

The final producing revision is
[`7d570cc8ff4820cad84413bd92d5d81d9e3a1acd`](https://github.com/RecastIR/forge/commit/7d570cc8ff4820cad84413bd92d5d81d9e3a1acd),
tree `62fb50b32000908dc2f006da02ad5e65d33fc3da`. The final inventory is
**26 claims / 139 obligations / 161 retained contracts / 18 active contracts /
18 named hosted requirements**. All 156 contracts accepted at the reconciled main
are preserved; CPU.3f appends five managed v6 successors to accepted v5. Only the
two accounting-owner source identities change. Exact transition and contract
identities are in [main-reconciliation.json](validation/main-reconciliation.json)
and the [preservation audit](validation/preservation.json). Later documentation
and retained evidence commits do not change these producing source contents.

| Applicable input at final capture | SHA-256 |
| --- | --- |
| Qualification associations | `89d10107482bc89c64e52c01000408718d93b58017751bef5efd3d654f36a36c` |
| Qualification baseline | `d0270cd89168f8e7ae1eaddf26d3dca75aaa70a25146609e05e3ecb6ead6419e` |
| Qualification evaluator | `c1e55548184ae8470f0b190e9141a5bc04c3fcba2e6a103b06ed7b983867549b` |
| Observation identity owner | `1addac6b6e9ec56009beb005934525e80e842feed4958e8593a946a7bfd4a729` |

The [instruction qualification contract](../../instruction-qualification.md)
and its existing evaluator remain authoritative. `campaign.definition` resolves
the original `cpu3a/<case>` association, records the exact claim and related
observation contract identities, and retains the new experimental input domain.
It does not insert claims, cases, obligations or passing evidence into the
registry. `campaign_evidence.accounting()` calls the existing evaluator and
retains its complete report without importing campaign pass counts.

The widened operand domains and two additional test sequence templates require
explicit reassessment before they could extend a reviewed observation. This
pilot deliberately contributes **zero qualified cells**. The narrow accounting
owner changes use the existing successor/transition mechanism because those
owners themselves participate in managed observation source identities.

## What the measurements establish

The [accounting assessment](accounting/README.md) contains the repeated samples,
cProfile findings, source identities, instrumentation limits and synthetic
scaling data. With identical 76-test workloads and the original 138-contract
inventory, instrumented median duration fell from **61.958 s to 5.751 s**.
Independent structural processes, including startup, fell from **0.529 s to
0.307 s**; full historical processes fell from **2.909 s to 2.164 s**.

The principal suite cost was repeated catalog loading and shared source hashing
in observation fixture setup, not Git subprocesses: 575,423 SHA-256 constructions
covered 2.368 GB of constructor input per sample. The implemented operation-local
snapshot reduces that to 52,136 constructions over 214 MB. Historical source
applicability separately benefits from the existing history owner's batched Git
object retrieval. No persistent cache, successful-validation cache, reference
pool or cross-run source snapshot was introduced.

The earlier CPU.3c/3d/3e times were taken in different environments. These new
matched measurements explain the observed workload on this host; they do not
retroactively prove a common cause for every earlier duration. Historical
producer replay, negative controls, transition checks and per-receipt validation
remain real costs. Synthetic claim, observation and retained-contract growth is
approximately linear plus fixed overhead over the measured range, with a modest
superlinear component at the largest claim/observation points. Synthetic records
are temporary, test-only inputs and never supply semantic evidence.

## Executed campaign results

All four final captures use the producing revision above, explicit seed `0x3f`,
Linux x86-64 (Linux 6.18.64, AMD EPYC 9V74, nine CPUs visible), Python 3.12.16,
Unicorn 2.1.4 and LLVM 23.1.5. The compiler reports upstream commit
`392dfff97d29b59d77e5cac6d4b6ef2585fe7117`. The downloaded LLVM payload was
1,198,896,522 bytes, SHA-256
`c3107384835f788768f614db610e87fba7077f125ca950eb02a78bab0a308065`.
Each executable's actual bytes, version and command are independently recorded
in the captures. The fresh production probe/core build took **43.027 s**, used
two build jobs, and was reused across all tiers. It is separate from the campaign
times below. Source files matched the committed revision before and after each
capture; untracked measurement/report files are listed honestly in each receipt.

The [invocation records](validation/campaign-invocations.json),
[complete retention manifest](campaign-retention.json), and
[lossless evidence archive](campaign-evidence.tar.xz) are the underlying data.
There were **no unexpected scalar or execution mismatches**. Every input has
separate completed Unicorn, native Linux x86, Forge Linux baseline and Forge
Linux O2 outcomes. Both macOS configurations retain zero completed observations.

| Tier / generation | Inputs across 9 specimens | Completed comparisons across 4 configurations | Capture internal / process wall | Process peak RSS |
| --- | ---: | ---: | ---: | ---: |
| Smoke / mixed, requested 32 each | 288 | 1,152 | 7.804 / 8.041 s | 312,112 KiB |
| Standard / boundary, requested 256 each | 2,162 | 8,648 | 6.324 / 6.463 s | 315,640 KiB |
| Extended / mixed, 4,096 each | 36,864 | 147,456 | 28.743 / 29.307 s | 403,028 KiB |
| Randomized / 8,192 each | 73,728 | 294,912 | 55.415 / 56.477 s | 464,564 KiB |

These are four actual campaign executions, not repeated timing samples. Internal
time ends before final report serialization; parent process wall includes it
and interpreter startup. RSS is the Linux measuring process high-water value,
not a simultaneous process-tree total. The boundary run's lower time than smoke
reflects fixed costs and execution variability; it is not evidence that more
inputs cost less. Repeated component measurements below establish the scaling
behavior under controlled task concurrency.

The byte-ADD boundary domain has 114 distinct pairs, so standard mode stops there;
the other eight specimens use 256 each. Per-specimen unique architectural inputs
sum to 288 / 2,162 / 36,736 / 73,238, while effective-input counts sum to
242 / 1,777 / 35,063 / 73,238. The randomized ADD case has 490 duplicate pairs
(7,702 unique out of 8,192). Moreover, the generator intentionally shares operand
streams between specimens: distinct `(a,b)` pairs across all specimens are only
163 / 1,141 / 10,871 / 15,894. These different denominators are explicit in the
manifest. The three sequence templates do not create three times as many initial
register states, and none of these counts is a qualification percentage.

All tiers use **142 recorded build/tool/inspection subprocesses**. Native batch
subprocesses are 27 / 27 / 432 / 864 across the three executable configurations.
Fresh Unicorn instances are created once per generated input. Translation remains
about 0.07–0.19 s per campaign, baseline/O2 verification/optimization 0.17–0.20 s,
and target compilation 1.36–1.66 s. Fresh reference execution grows from 0.183 s
in smoke to 43.158 s in randomized. The full phase records also retain source/tool
identity work, fixture preparation, reference compilation, native execution and
producer validation. No successful result is reused across input observations.

### Repeated input and process scaling

[campaign-costs.json](campaign-costs.json) contains three unprofiled same-process
samples at each size for the dynamic-shift case. Each input still owns a fresh
emulator. No task-owned heavy build or other benchmark ran concurrently and no
OS file-cache eviction was attempted. A separate three-process Unicorn-import
sample took 0.135 / 0.070 / 0.064 s; it measures interpreter/import startup, not
cold storage or engine creation.

| Inputs | Fresh reference median (range) | Generation median | Raw observation/definition payload → gzip |
| --- | ---: | ---: | ---: |
| 32 | 0.0224 (0.0220–0.0402) s | 0.0040 s | 13,772 → 2,334 bytes |
| 256 | 0.1428 (0.1380–0.1480) s | 0.0044 s | 86,362 → 5,759 bytes |
| 1,024 | 0.5439 (0.5376–0.6949) s | 0.0073 s | 338,702 → 18,909 bytes |
| 4,096 | 2.2266 (2.2064–2.2996) s | 0.0182 s | 1,425,191 → 212,017 bytes |

Reference time and raw evidence volume are approximately linear over this range.
Generation/validation include fixed catalog/source work. Compression ratio changes
when a repetitive boundary prefix gives way to random values; input count alone
does not predict compressed size. The 4,096-input subset's median serialization,
gzip compression and decompression/parse/matrix-validation costs are 0.0110,
0.0267 and 0.0401 s respectively. This subset replay is distinct from full
artifact/provenance replay of all nine specimens.

For the same **1,024 inputs and one already compiled O2 executable**, three
repeated process-batch measurements give:

| Inputs per process | Processes | Median (range) |
| --- | ---: | ---: |
| 1 | 1,024 | 1.6662 (1.6013–1.7405) s |
| 32 | 32 | 0.0629 (0.0603–0.0630) s |
| 128 | 8 | 0.0315 (0.0241–0.0947) s |
| 256 | 4 | 0.0157 (0.0154–0.0157) s |

This measures process startup/transport overhead and justifies bounded batches;
it does not pool guest state. Every process retains ordered per-input outcomes.
The variable 128-input sample is retained rather than discarded. Compilation is
excluded from these repeated execution samples and separately measured above.

The separately profiled 256-input fresh-reference run took 0.1644 s. Named
outermost Unicorn method calls account for 0.0075 s creation, 0.0398 s mapping,
0.0041 s mapping/input writes, 0.0232 s architectural register initialization,
0.0386 s execution, 0.0097 s extraction, 0.0005 s completion queries and 0.0250 s
cleanup. The remainder is Python/reference/formula-comparison overhead. These
are instrumented phase measurements, not interchangeable with unprofiled times.
The costs are distributed across mapping, execution, initialization and cleanup;
they do not justify abandoning CPU.3c's fresh-instance ownership guarantee.

## Campaign design and participating semantics

The pilot uses the seven original CPU.3a/CPU.3c specimen bodies and independent
formulas in `guest-instruction-qualification/pilot.py` and `pilot.s`. Both files
remain unchanged. The original PE body fingerprints are checked; GNU reference
objects must contain the same selected x86 bytes. The two extra sequence bodies
are generated by inserting only explicit MOV/LEA steps into the existing CMP/
MOV/LEA/JB template. There are **five families and nine specimen/template pairs**.

| Family | Existing specimen(s) | Meaningful distinctions and restrictions |
| --- | --- | --- |
| Byte arithmetic | `cpuq_add8` | Wrapping result, carry, signed overflow, zero, parity, sign and auxiliary carry. Boundaries prioritize carry/overflow/nibble transitions. This is not a new SUB/ADC/SBB campaign. Existing CPU.3d carry/borrow controls remain required. |
| Register aliases | `cpuq_alias8`, `cpuq_alias16`, `cpuq_alias32` | AH/AX parent preservation and EAX replacement; nonzero upper parents, alternating patterns, individual bits and zeros. |
| Dynamic shift | `cpuq_shift32` | Actual operand variation, counts before/after masking, zero effective count, 1, 31, 32, 33 and larger counts; CF/PF/ZF/SF only. Undefined AF/OF are excluded by the existing specimen projection. |
| Flag dependency sequence | `cpuq_sequence`, templates 1 and 2 | Taken/untaken unsigned branch, LEA wrap, CMP→JB dependence across MOV/LEA. Added R8→R9 and R9→R8 transfers read only defined registers and preserve flags. |
| Private stack byte effect | `cpuq_memory` | A word write within a fully initialized private eight-byte stack slot, exact readback and preservation of neighboring bytes. This does not qualify managed crossing, fault, RMW or retry behavior. |

Boundary generation selects values for the participating semantics. It does not
multiply every bit pattern across every instruction. Boundary mode stops at its
finite domain instead of repeating values to reach the requested count. Mixed
mode uses that ordered prefix and then SplitMix64; randomized mode uses the
explicit SplitMix64 stream from the first input. Each seed is an unsigned 64-bit
value. No date, hash iteration order, scheduler or unrecorded random source
participates.

The algorithm identifier is `boundary-prefix-splitmix64-v1`. The generator source
digest is part of every definition, alongside the algorithm, seed, mode and
requested count. Actual ordered input pairs and formula observations are retained
in full. Seed equality by itself is insufficient provenance: changing generator,
oracle, reference dependencies, case contracts or comparison policy changes
applicability. Replay regenerates and compares the complete definition.

Every definition includes initial register/flag profile, permitted operands,
definedness restrictions, ordinary-return conditions, observation projection,
comparison policy, required/supplemental configurations and explicit execution/
storage budgets. The retained PE, function extent, specimen bytes, input values,
IR and objects complete the specimen identity. Instruction order is recoverable
from the exact assembly and retained disassembly. Arbitrary instruction streams,
undefined register consumers, template numbers outside 0–2, and templates applied
to unrelated cases are rejected explicitly.

### Coverage accounting

Each definition separately counts generated inputs, unique architectural input
pairs, duplicate pairs and unique effective operands. Semantic class sets retain
carry/overflow/zero outcomes, flag projections, effective shift counts, branch
directions, parent preservation and local byte-effect distinctions. The actual
per-input comparisons remain available even when many inputs share a class.

An effective count of zero is distinct from a nonzero raw count masked to zero.
Two inputs with different upper bits can be distinct architectural states but
equivalent effective shift operands. EAX writes intentionally discard the old
parent, so that input dimension does not inflate effective-input coverage. Large
counts therefore indicate work performed, not a proportional increase in
qualified semantics. No ISA coverage percentage is derived from them.

## References, target execution and batching

The existing fresh Unicorn 2.1.4 owner executes every input independently and
retains the full available architectural observation. The generator's oracle is
the frozen independent mathematical/byte-effect formula, never production LLVM
lowering or Forge's result. Reference execution precedes target setup, so a
translation or native build failure does not suppress independent outcomes.
Native Linux x86 execution is a second supplemental reference over the exact
same selected body and reviewed bridge. No new native Windows or Wine executions
are claimed; those applicable qualification obligations remain with their
existing owners.

The producer reuses CPU.3d's fresh `forge_core` probe build, translation and LLVM
inspection path. Baseline IR is verified separately; O2 uses
`verify,default<O2>,verify`. Both emit canonical Mach-O ARM64 objects, whose
headers and IR target are inspected. Those objects are **not executed here**.
Independent Linux baseline and O2 copies use an explicitly supplemental triple
and existing scalar harness. Their link products, stages, tools, before/after
executable identities and observation matrices are bound separately. Success
of one variant cannot fill the other's missing cells.

A specimen/configuration is compiled once, then processes at most 256 ordered
pairs per invocation. The existing differential subprocess supervisor owns each
process group and reaps it on all exits. Inputs use a bounded temporary file;
stdout and stderr each have a 65,536-byte ceiling, with a default 10-second
deadline. Input and output streams, process status/exit, completed prefix,
first missing observation, unresolved submitted inputs and later unattempted
inputs are retained. A process failure after all output lines still makes the
batch incomplete. The first missing or last completed input is never asserted
to be the guest instruction that caused termination.

## Failure retention and bounded reduction

An unexpected scalar/reference execution failure produces a standalone first
failure record per specimen, with all failing indices still retained in the
main matrix. It includes original campaign/seed/generator, actual original input,
initial state, exact specimen bytes, expected and actual outcomes by configuration,
source/tool identities and applicable IR/object/executable references. This
bounded representation avoids duplicating a full provenance snapshot for every
input in a widespread mismatch. Every underlying failed observation remains
available in the main report.

An interrupted process instead retains the exact bounded batch and its process
outcome without claiming an input-level cause. When an input failure and a batch
interruption coexist, both remain. Replay derives the expected failure records
from the validated matrices and rejects missing records, changed inputs or
outcomes, altered provenance and unsupported attribution.

The executed reduction control uses a clearly labeled **test-only x86 specimen
mutation**: before the original AH specimen's return, MOVABS/XOR flips parent bit
32. It is not a production miscompilation hook. Fresh Unicorn execution detects
the mismatch. The reducer clears set bits in the two original operands, running
every candidate, and accepts a step only when the XOR difference from the
independent formula is exactly bit 32. The original and reduced cases are
independently executed again. A different mismatch, exception, missing result
or out-of-domain operand cannot replace the original failure. The retained
attempts and budget make this a small feasibility pilot, not a general compiler
reduction framework. Sequence deletion and general initialization reduction are
deferred; original evidence is never overwritten.

In the smoke capture the original input at index 19 is
`[9223372036854775808, 254]`. The executed mutation returns
`9223372041149808128` instead of `9223372036854840832`. Nine executed candidates
reduce it to `[0, 0]`, whose expected result is zero and actual result is
`4294967296`, preserving exactly the same bit-32 mismatch within the 160-attempt
budget. Standalone original and reduced replays both reproduce that mismatch
without executing the campaign prefix. The complete original/reduction records
are retained for every tier; randomized mode uses its actual original random
input rather than substituting the boundary control.

## Evidence layout and replay

Each capture directory has one canonical `report.json` and a relative artifact
catalog. Definitions/inputs are stored once; case and variant records reference
them. Raw process streams and per-input observations are retained. Shared PE
images, harnesses, native objects and compiled executables are stored once per
capture and reused across every vector. Report storage is capped at 128 MiB and
catalog artifacts at 64 MiB, with at most 16,384 inputs per specimen. Oversize
diagnostic output is preserved with a failed budget status; it cannot replay as
accepted evidence.

The original CPU.3d production build receipt, CMake configuration and build logs
are retained. Their source, compiler, archive and probe identities are bound to
the campaign stages. The large LLVM toolchain/core/probe build is reproducible
from the exact source and recipe rather than copied into each campaign archive.
All translated IR, target/reference objects and executables required to replay
the actual observations are retained. If the original large local build is
available, the existing producer validator rechecks it. Archive-only replay
explicitly reports that full fresh-build replay still requires those artifacts;
it does not silently claim to have rerun the compiler.

The lossless retained archives preserve file contents and executable modes.
Storage measurements distinguish raw payloads, report bytes, compressed archive
bytes and replay time. Digests authenticate a present payload; a digest without
that payload never supplies an execution observation. Aggregate summaries are
recomputed from the complete ordered matrix, not accepted as evidence themselves.

### Measured retention and archive validation

Raw report sizes are **673,895 / 2,286,310 / 41,115,081 / 84,773,532 bytes**
for smoke, standard, extended and randomized. Artifact catalogs remain almost
constant at **722,782 / 722,822 / 722,820 / 729,138 bytes**, including the executed
reduction control. Successful per-input evidence, not compiled artifacts,
dominates storage growth.

All **504 original files** total **131,776,284 bytes**. Equal content/size/mode
files are represented by tar hardlinks, saving **2,046,684 bytes** without
changing any original file's identity. The resulting tar stream is 130,027,520
bytes including headers. A gzip-level-6 candidate is 34,951,325 bytes; XZ/LZMA2
preset 6 over the **identical tar stream** is **4,187,556 bytes**. The chosen
`campaign-evidence.tar.xz` retains every input, success, failure control, receipt,
IR and native artifact. The gzip container is not duplicated in Git; its measured
size/hash and the identical decompressed tar hash remain in the manifest/replay
records. No observation is discarded or replaced by a count.

Packaging the gzip candidate took 8.020 s, including input/report processing and
tar construction. XZ conversion took 33.996 s, including reading/decompressing
that candidate. These are observed packaging costs with different work boundaries,
not a controlled compressor-only speed comparison. XZ is an opt-in archival
tradeoff, not work added to CI. Extraction took **0.677 s**; every extracted
file's length and SHA-256 matched the original, and executable modes survive.

[archive-replay.json](archive-replay.json) retains three full validations per
extracted tier in one process. The median (range) is 1.325 (1.285–2.183) s for
smoke, 1.106 (1.070–1.137) s for standard, 4.025 (3.951–4.048) s for extended,
and 7.453 (7.321–7.703) s for randomized. Each call rereads artifacts, validates
source/producer identities, regenerates definitions and recomputes every matrix;
there is no successful-validation cache. The original large local producer
build was available and was revalidated in these samples. Peak process RSS was
628,060 KiB across the replay experiment. JSON materialization and provenance
validation remain bounded but nontrivial costs at larger tiers.

To replay the retained archive from the repository root:

```sh
mkdir -p build/tmp/cpu3f-retained
tar -xJf docs/research/cpu3f-scalability/campaign-evidence.tar.xz \
  -C build/tmp/cpu3f-retained
python3 -B tests/differential/campaign_evidence.py \
  build/tmp/cpu3f-retained/randomized --report build/tmp/cpu3f-retained-replay.json
```

Source revision `7d570cc8ff4820cad84413bd92d5d81d9e3a1acd` must be available to
Git and the applicable source files must still match. Changed reference, producer,
generator or registry dependencies require reassessment. The archived metadata
records original tool paths; absence of that large local build is reported as a
producer-replay limitation, while all actual observation payloads remain validated.
The complete existing-evaluator result is retained separately as
[qualification-current.json.gz](qualification-current.json.gz), with its raw
identity in the manifest. It preserves unresolved qualifications.

[producer.bundle](producer.bundle) preserves the exact producing Git commit and
changed source objects across a later squash merge. Its prerequisite is accepted
main `b06c66cd9e666cdee283a2a3d5b68b6f16344db0`; its identity and the complete
host/tool configuration are recorded in [environment.json](environment.json).
When the producer revision is absent from a clone, import the retained object
without moving the checked-out branch:

```sh
git bundle verify docs/research/cpu3f-scalability/producer.bundle
git fetch ./docs/research/cpu3f-scalability/producer.bundle HEAD
```

## Workload tiers and CI policy

| Tier | Intended invocation and resource policy | Qualification meaning |
| --- | --- | --- |
| Structural | Existing accounting/source/history checks; ordinary local work and existing hosted quality step. New 10-test source snapshot controls are bounded. | Same authoritative structural standard; no semantic execution inferred. |
| Smoke | Existing hosted quality step runs `test_campaign.py`: 32 generator, state, stream, failure and reducer controls. Pinned-Unicorn mutation tests execute where the dependency is present; otherwise they explicitly skip. Full nine-specimen ×32 capture is an explicit local command. | Regression controls only. Skipped reference execution is not evidence. |
| Standard | Explicit boundary-focused capture, requested 256 inputs/specimen; finite boundary sets may be smaller. Suitable when changing admitted input profiles or observer code. | Supplemental until reviewed into existing observer/configuration contracts. |
| Extended | Explicit 4,096 mixed or 8,192 seeded randomized inputs/specimen, bounded at 16,384. No automatic hosted invocation. | Larger actual observations with the same qualification restrictions. |
| Native qualification | Existing Dev/Sanitize, fresh CPU.3c v3, managed-memory and differential mechanisms on their exact required target/reference configurations. | Unchanged mandatory cells and all named hosted requirements. |

Only the small generator/transport and source-snapshot suites are added to the
existing `quality-linux` step. Their incremental costs were measured before
enablement. There is no new hosted job, macOS runner allocation, native campaign
loop, altered CTest identity or relaxed acceptance requirement. The ordinary
native workload remains with its established owner. Larger experiments stay
opt-in and were not used to request repeated native CI samples.

Three independent-process samples without optional Unicorn measured the new
early-hosted controls at medians **0.588 s** (`test_campaign.py`) and **0.116 s**
(`test_qualification_scalability.py`), about **0.704 s combined** on this host.
The first reports 32 tests with two explicit optional-execution skips; with
pinned Unicorn all 32 execute and pass. The ten snapshot controls pass without
skips. [smoke-incremental-cost.json](smoke-incremental-cost.json) retains the
outputs and timing ranges. An earlier sample taken concurrently with capture
validation is separately labeled and is not substituted for the idle-task
measurement. These costs are a local estimate, not a prediction of hosted runner
wall time.

## Reproduction commands

Use the pinned LLVM 23.1.5 toolchain, Unicorn 2.1.4, GNU assembler/compiler for
the supplemental native reference, and the existing producer's documented build
prerequisites. Commit source changes before capture; output directories must be
fresh. Paths below are placeholders for the actual installed tools.

```sh
python3 -B tests/differential/test_campaign.py
python3 -B tests/differential/test_qualification_scalability.py

python3 -B docs/research/cpu3d-sequences/capture_producer.py \
  --cmake /path/to/cmake --llvm-bin /path/to/llvm-23.1.5/bin \
  --output build/tmp/cpu3f-producer --jobs 2

python3 -B docs/research/cpu3f-scalability/capture_campaign.py \
  --llvm-bin /path/to/llvm-23.1.5/bin \
  --lift-probe build/tmp/cpu3f-producer/lift_probe \
  --producer-build-record build/tmp/cpu3f-producer/build-record.json \
  --output build/tmp/cpu3f-smoke --tier smoke --seed 0x3f

python3 -B tests/differential/campaign_evidence.py build/tmp/cpu3f-smoke \
  --report build/tmp/cpu3f-replay.json \
  --qualification-report build/tmp/cpu3f-qualification.json
python3 -B tests/differential/test_campaign_evidence.py --capture build/tmp/cpu3f-smoke

python3 -B docs/research/cpu3f-scalability/measure_campaign.py \
  --capture build/tmp/cpu3f-smoke --samples 3 --output build/tmp/cpu3f-costs.json
```

Select `--tier standard --mode boundary`, `--tier extended --mode mixed`, or
`--tier randomized --mode randomized`, with a fresh output directory, for larger
captures. `--count` can lower an experimental budget; it cannot exceed the cap.
An optional `--xml2-library` on the producer selects the actual system XML
library when its unversioned development link is absent, as in this Linux host.

Single-case reproduction needs no successful input prefix. The test mutation's
expected nonzero exit reports the preserved mismatch, not a broken replay:

```sh
python3 -B tests/differential/campaign_execution.py \
  build/tmp/cpu3f-smoke/semantic-mutation-reduction.json
python3 -B tests/differential/campaign_execution.py \
  build/tmp/cpu3f-smoke/semantic-mutation-reduction.json --reduced
```

For an unexpected target failure, select `--configuration forge-linux-baseline`
or `forge-linux-o2` against its retained failure JSON and adjacent artifacts.
For an unlocalized interruption use its exact configuration and `--batch N`.
This replays the retained bounded batch, not thousands of prior campaign inputs.

## Limits, defects and owning follow-ups

The original CPU.3e zero-count REP/opaque incoming-RDI discrepancy remains a
separate CPU/EXEC investigation. Its four supplemental baseline failures, zero-
count expectation and diagnostic-only fixed-choice copies are preserved. No
Darwin or LLVM defect is inferred and production opaque-register initialization
is unchanged. The [existing defect report](../cpu-opaque-rdi-investigation.md)
defines the necessary applicable evidence.

MEM.2b.1's accepted sparse reservation/backing lifecycle is preserved. It does
not make this private-stack pilot evidence for successful crossing loads/stores,
RMW/atomic events, growth/retry, guest exception delivery or resumable state.
CPU.2 admission/recovery and CPU.4/runtime state restrictions remain in force.
CONC.2a's shared-scalar experiment remains conditional on its own native evidence;
these deterministic single-thread campaigns do not qualify concurrent behavior.

Native macOS ARM64 execution, native Windows/Wine references for required cells,
native Dev/Sanitize and combined hosted acceptance are not available from this
Linux experiment. Valid ARM64 objects and successful Linux comparisons cannot
satisfy them. Publication does not wait for the known unrelated hosted quality
bottleneck, and the PR is left unmerged for maintainer review.

## Validation, discovered defects and review

[validation/README.md](validation/README.md) distinguishes original-baseline,
premerge, reconciled-tree and published-source checks. The published source passes
**680 tests across 19 suites, zero skips**, plus **32 campaign controls and 23
retained-capture mutation controls, zero skips**. The combined count is 735 tests
across 21 suites; execution captures and standalone failure reproduction are
additional experiments, not extra unit-test counts.

| Published-source checks | Result |
| --- | --- |
| Qualification accounting / new source-snapshot controls / evidence adapters | 76 / 10 / 65 passed |
| Managed qualification / dependency preservation | 110 / 16 passed |
| Memory reference / recorder / variant controls | 34 / 21 / 9 passed |
| Architectural / sequence / CPU.3d IR and producer controls | 5 / 9 / 9 passed |
| Fresh Unicorn ownership / independent-reference controls | 16 / 124 passed |
| Original CPU.3a evidence / shared Git history controls | 27 / 28 passed |
| Manifests / fixture shapes / coverage / reference runner | 6 / 31 / 54 / 30 passed |
| Campaign generation/state/transport/reducer controls | 32 passed with pinned Unicorn |
| Actual retained-capture mutation controls | 23 passed |
| Fresh managed reference capture | 17 observations and 5 executed mutation controls passed |
| Original CPU.3a historical replay and reconciled structural baseline comparison | Passed; no historical outcome rewritten |
| Fresh production core/probe build and all four campaign/replay tiers | Passed as supplemental Linux evidence |
| `make format-check`, Python 3.9 syntax compatibility, `git diff --check` | Passed |
| `make lint`, `make test CONFIG=Debug`, `make sanitize` | Invoked; blocked by absent provisioned lint/dev/sanitize presets, exit 2. No native or sanitizer success claimed. |

The capture mutation controls reject missing/reordered inputs, missing reference
or baseline/O2 configurations, changed bytes, rehashed IR/reference substitutions,
wrong optimizer/tool identities, a Forge executable substituted for the native
reference, an O2 Darwin object assigned to baseline, removal of the producer or
reduction record, a different reduced mismatch category, loss/change of failure
capsules, and promotion of Linux results into macOS cells. Actual process tests
exercise incomplete prefixes, timeouts, excess output and unsuccessful exits.
Real temporary source changes exercise stale reuse, source removal/repair and
changed generator/reference applicability. All mutation records remain test-only.

Independent review found evidence-reader association gaps during development:
producer removal, cross-configuration/native-reference substitution, missing
reduction/failure records, and unlocalized batch attribution. Those infrastructure
defects were corrected and gained the focused controls above. They were not
production semantic discrepancies. The initial managed dependency test also
assumed v4 stayed active after succession; its failing log is retained. Accepted
main independently fixed that assumption, and its exact test is preserved in the
final branch. No unexpected production mismatch was discovered in these bounded
campaigns, so no new semantic correction task is asserted. Any later discrepancy
must keep its original/reduced evidence and be assigned to the owning CPU/MEM/
EXEC track rather than changing this pilot's expected values.

The preservation audit checks all accepted contract bodies and transitions,
all 18 named hosted requirements, all 16 hosted job identities/allocation
definitions, the differential CTest identity, and unchanged compiler/runtime/CLI/
CMake/fixture production contents relative to reconciled main. It also verifies
115 historical research files (17,748,044 bytes) unchanged, and replays the original
CPU.3e archive: **34/38 baseline and 38/38 O2 matches**, with all four original
zero-count REP failures retained. Source-only contract succession creates no new
positive native evidence. Maintainer review of the methodology and transitions,
and the separately required native/hosted evidence, remain necessary.

## Memory and Resource Safety

The source-identity snapshot owns immutable bytes/digests for one validation
operation. No cached view survives into the next call. Real temporary source
changes, removed/repaired dependencies, distinct roots and changed required
configurations exercise its applicability boundary. Git batches keep ownership
inside the existing history reader and distinguish absent paths from unavailable
history.

Each reference call owns a fresh emulator until cleanup; no mutable state is
borrowed across inputs. The existing process supervisor owns child process
groups; bounded files/streams and selector contexts close on normal completion,
timeout, output limit and setup error. Executed process controls verify completed
prefix retention and reaping. Native/IR artifact payloads outlive their borrowed
case references in the capture, and replay checks containment, content identity
and ordered input associations. This review does not substitute for the required
native sanitizer run, which was unavailable here.
