# CPU.3e architectural fault, memory-event and partial-effect qualification

## Baseline and acceptance boundary

CPU.3e adds a bounded memory-event consumer to the existing instruction
qualification system. The selected implementation baseline is
[`49405676941d95289b7e6fd7d3993eed2519ae0f`](https://github.com/RecastIR/forge/commit/49405676941d95289b7e6fd7d3993eed2519ae0f),
the merge of CPU.3d PR #86. The [readiness matrix](cpu3e-memory-fault-readiness.md)
records the exact Git blob versions of the consumed CPU, MEM, EXEC and CONC
contracts, their implementation states, and the unavailable observations.

The frozen implementation used by the final capture is
[`b43a7c661fe509e428a76e63d3a5f15f6c14b603`](https://github.com/RecastIR/forge/commit/b43a7c661fe509e428a76e63d3a5f15f6c14b603),
source tree `e8a1286b5b925ad3a4c71c70ac8852a08975afd4`. The GitHub interface
published the identical tested local tree after the local Git client lacked push
credentials. The final experiment ran after fetching that published commit;
later evidence/documentation commits do not modify its measured source inputs.

Windows x64 to native macOS ARM64 remains the sole implementation target. This
change adds no instruction admission, memory-access implementation, runtime
state owner, public architectural-state API, retry, restart, or resumption. The
compiler and runtime source trees, original fixture assembly and existing native
process harness are unchanged from the baseline.

The implemented slice has five families, fourteen fixture/observer groups and
thirty-eight ordered input observations in each of baseline and O2. It exercises
actual terminal failures, preceding committed writes, exact selected byte
effects and REP progress. Successful MEM.2b crossing loads and MEM.3 guard-growth
retry remain blocked by their production dependencies. Their future obligations
are retained in the readiness matrix without impossible mandatory CI checks.

The retained local experiment is supplemental Linux x86-64 execution of
production-generated Darwin IR with an explicit code-generation override. Its
original baseline matches 34 of 38 observations; O2 matches 38 of 38. Four
zero-count REP baseline observations disagree at the opaque incoming-RDI
preservation check. The original failures, independent outcomes and first
divergence remain retained. No native macOS execution or current target
qualification is inferred from these results or from successful Mach-O generation.

## Selected observations

[`memory_events.py`](../../tests/integration/memory_events.py) owns the exact
symbolic input matrix, expected managed outcomes and private observation
transformation. It resolves image addresses from the original inspected PE and
uses the existing fixed managed-entry stack geometry. Expectations are computed
from initialized bytes and permitted writes, rather than copied from target
output. No output normalization is allowed.

| Family / new claim suffix | Groups | Inputs per variant | Established observation and limit |
| --- | ---: | ---: | --- |
| `managed-scalar-faults` | 2 | 7 | MOV32 successful loads; first/later unmapped byte, overflowing extent and denied write. P0 reports tagged outcome and fault address/access/reason. It does not report a runtime instruction PC or requested width. |
| `managed-exact-width` | 4 | 8 | MOV stores/reloads of 1, 2, 4 and 8 bytes at two offsets; exact selected bytes and initialization marks, including adjacent preservation in the four-qword window. This is an architectural observation window, not a physical-load or microarchitectural guarantee. |
| `managed-prior-store` | 2 | 10 | Prior home-slot store survives a later fault; the dependent sentinel is absent after failure and present on success. Eight observed inputs and two uninstrumented P0 controls retain terminal settlement and cleanup observations. |
| `managed-rep-progress` | 4 | 8 | Ascending/descending REP STOSQ commits its earlier qwords and retains pending RCX/RDI/DF at the protected synthetic return slot. Zero count suppresses access. Each direction also runs without the observer. No retry or Windows guard-page claim follows. |
| `managed-crossing-rejection` | 2 | 5 | Existing accessible cross-row load/store rejection, first inaccessible byte of a partly mapped extent, and adjacent successful controls. Passing rejection does not qualify successful crossing semantics. |

The observation points come from the existing EXEC.2a consumer:

- **P0:** the public tagged process result after the managed run. Normal return,
  memory fault, unsupported outcome, ABI guard and infrastructure failure remain
  distinct.
- **P1:** the existing forwarding helper calls the real scalar producer first,
  then copies its requested address/width/access and selected retained effects.
  Inline stack-mark refusals do not call that helper and therefore have no P1.
- **P2:** the existing process harness reads occurrence-owned bytes, marks and
  selected REP fields after invocation retirement and before close. Retained
  storage grants no renewed memory or continuation authority.

Guest instruction attribution is exact linked-fixture/export knowledge. The
public result has no general instruction-site field. Complete terminal registers
and arithmetic flags remain unavailable; the selected REP direction flag is a
separate existing observation. PUSH and LEAVE effect ordering is audited but not
promoted into an unobserved terminal RSP/RBP claim. Their prepared working-RSP
phase matters to any future retry and prevents a universal rollback assumption.

## Existing owners and evidence flow

The integration suite's
[`ProcessExecution.test_memory_event_qualification`](../../tests/integration/test_process.py)
is opt-in through `FORGE_MEMORY_EVENT_EVIDENCE`. Ordinary test behavior remains
available without a retained capture. The existing `guest_process` CTest owns
the native execution. No new CTest identity, runtime harness or certification
registry is introduced.

The sequence is:

1. Execute the independent reference from original linked fixtures before any
   target inspection or translation.
2. Resolve the reviewed symbolic matrix through production inspection; retain
   original PE bytes and inspection output.
3. Translate through the existing `lift_contract --emit-process` producer.
   Retain unobserved IR separately from the exact existing P1/P2 transformation.
4. Verify baseline IR and produce O2 with
   `-S -passes=verify,default<O2>,verify`. Compile, link and execute both variants
   independently, preserving actual commands and streams even on disagreement.
5. Import raw receipts through
   [`qualification_evidence.py`](../../tests/differential/qualification_evidence.py)
   and derive status through the existing
   [`qualification.py`](../../tests/differential/qualification.py) evaluator.

The Recorder binds exact source bytes before and after execution, compiler and
runtime Git tree identities, tool/runtime identities, original/transformed PEs,
IR, native objects/executables and ordered inputs. Every owner subprocess has a
bounded timeout. A timeout, nonzero host exit, stderr or incomplete command
sequence cannot become a correctly attributed guest memory fault. Serialized
`matches_expected` and `capture_complete` fields do not grant success: the adapter
recomputes comparisons and matrix coverage from the case owner and raw outputs.

The adapter checks artifact containment, digests and sizes; source applicability;
metadata against original PE layout; independent fixture/export identity; the
exact permitted observer transformation; LLVM version and optimization command;
link inputs; runtime arguments; and separately available baseline/O2 outcomes.
Missing native files and missing variants remain missing. A semantic mismatch
remains failed. A changed observer requires the existing reviewed-contract
reassessment, even when new target output matches its new expectations.

Native promotion additionally requires the existing hosted producer: the current
workflow run and source revision, an applicable attempt, qualified Dev/Sanitize
host/profile, runtime and product identities, successful native test evidence,
and the actual configured `guest_process` CTest command. A Darwin label alone,
supplemental Linux execution or an ARM64 object cannot fill a native cell.

## Independent references and controls

[`memory_event_reference.py`](../../tests/integration/memory_event_reference.py)
uses the existing pinned Unicorn 2.1.4 mechanism with a fresh engine and memory
state per observation. It extracts the selected instructions from original linked
PE bytes using an independent `llvm-readobj` export observation. Seventeen
original executions cover five scalar-fault inputs, eight exact-width inputs and
four prior-store inputs. The structured observations include the executed
instruction address, memory event width/access, selected bytes, terminal state
and defined register/flag facts within that reference model.

The independent model separately computes Forge-specific byte/mark effects,
overflow and crossing dispositions, synthetic return-slot protection and REP
progress. These formulas do not execute Forge or derive their outputs from its
success. REP and crossing have **zero executed x86 reference counterparts** in
the reported reference summary. Unicorn hooks do not establish Windows exception
delivery, Forge's protected return-slot policy or native Darwin behavior. Those
profile differences remain explicit in every family summary.

Five genuine x86 byte mutations execute independently: missing prior store,
incorrect width, removed terminal fault, incorrect fault site, and access beyond
the permitted extent. Their complete observations must disagree in the declared
way. Pure receipt replay recomputes the expected original and mutation matrices,
formula results, source and PE identities. It runs without importing Unicorn.

The supplemental target experiment also replaces the first prior guest store's
payload with zero in a valid IR copy, preserving checks and marks. The observer
detects the four nonzero-input mismatches in both baseline and O2; the four
zero-valued inputs remain legitimate unchanged controls. This demonstrates loss
of a required byte effect, not deletion of the store event. Diagnostic fixed
opaque-value copies are separate from this semantic mutation and never replace
the original target observations.

The focused tests exercise wrong width/site/value, incomplete or reordered input
matrices, missing O2, fabricated completion, crash/timeout/stderr confusion,
artifact/path/symlink tampering, PE metadata drift, changed observation IR,
optimizer/linker drift, stale sources, incorrect hosted producer binding,
supplemental promotion and reference-failure aggregation. Unsupported destination
state, retry and successful crossing controls stay explicitly synthetic or
blocked; none supplies positive qualification.

## LLVM audit and defect inventory

The [LLVM memory audit](cpu3e-llvm-memory-semantics.md) examines only the exercised
lowering paths: scalar checks and memory accesses, preceding writes, REP partial
effects, effectful failure helpers, pointer/alignment assumptions, poison and
completion guards. Private storage and native accesses can disappear when all
required observations survive. No universal volatile, atomic or optimization
barrier is added. An observed required fault or prior byte effect cannot be
discarded merely because the scalar return is unchanged.

| Finding | Evidence and disposition | Owner |
| --- | --- | --- |
| Supplemental baseline zero-count REP disagreement | Four original observations fail with ABI guard 3; O2 and all partial-fault inputs match. The issue also occurs without private observation. `initial-divergence.zip` retains the first two public zero-count failures and their IR/objects/disassembly. The complete four-observation result, including both private-observer groups, is retained in the final `report.json` and `evidence-linux.zip`. | CPU / LLVM investigation for the supplemental x86 path. No executed macOS production defect is established. |
| First established difference | Original baseline IR uses a frozen opaque incoming RDI. Supplemental x86 code stores it from RAX, then compares restored RDI with RAX after RAX becomes the process-result pointer. The corresponding Darwin object compares the loaded value with itself. Fixed `freeze i64 0` diagnostic copies match both variants and directions. | Preserve the original failure; a production-target conclusion requires native Darwin execution and its own first-divergence evidence. |
| Positive crossing scalar loads unavailable | Current fully accessible crossing returns `UNSUPPORTED`; no fragment-gathering implementation or reconstructed value is claimed. | MEM.2b prerequisite. |
| Guard growth/retry unavailable | No growth mechanism or qualified pending-event continuation is present. PUSH/LEAVE/REP phase and exactly-once obligations are retained. | MEM.3 with CPU.2 and EXEC prerequisites. |
| Full terminal state and general fault PC unavailable | Existing results and retained storage do not supply a coherent complete architectural snapshot. | CPU.2 / EXEC diagnostic and state contract. |

No production correction is folded into this PR. The diagnostic fixed-choice
copies select opaque backing bits only for the investigation; they do not change
production IR, expected outcomes or the qualification result.

## Qualification inventory and CI integration

The existing schema-version-2 association and baseline files gain five reviewed
observer contracts and thirteen obligations. The resulting inventory contains
26 claims, 139 obligations, 38 retained observation contracts and 18 current
observers. All previous forms, observation contracts and transitions remain
unchanged. New baseline transitions describe the five additions and require
maintainer review; refreshed hashes alone are not approval.

Each new claim requires `managed-dev-baseline`, `managed-dev-o2`,
`managed-sanitize-baseline`, `managed-sanitize-o2`, and
`managed-contract-reference`. The native test action records and uploads the
managed receipt/artifacts within its existing Dev/Sanitize jobs. The existing
regression gate imports those owner receipts and explicitly selects:

```text
x86-64.observation.managed-scalar-faults
x86-64.observation.managed-exact-width
x86-64.sequence.managed-prior-store
x86-64.observation.managed-rep-progress
x86-64.observation.managed-crossing-rejection
```

The original thirteen named selections remain in their original gate. Existing
Debug/Release differential responsibilities, fresh CPU.3c v3 native captures,
reference independence, CTest identities, macOS allocation policy and combined
hosted acceptance are unchanged. The five additions select implemented
observations only; they do not select blocked capabilities or substitute for an
instruction-form claim.

No hosted result is invented in this report. Required native Dev/Sanitize
baseline/O2 observations and prior CPU.3c/CPU.3d acceptance remain outstanding.
Publication does not wait for the unrelated hosted bottleneck.

## Reproduction, retained results and cost

The [experiment README](cpu3e-memory-events/README.md) documents the supplemental
caller, actual target override and artifact layout. The machine report and
archive retain commands, stage timings, source snapshots, independent reference,
raw owner receipt, original and modified PEs, IR, both architectures' objects,
supplemental executables and diagnostic/mutation controls. Producer archives and
large inspection tools are identified by hash and build/link provenance rather
than duplicated.

The [final report](cpu3e-memory-events/report.json) and
[complete archive](cpu3e-memory-events/evidence-linux.zip.xz) retain all fourteen
groups. The process exits 1 because four original baseline observations fail;
the report remains `failed` and `qualification_evidence: false`. Capture
completeness is independent of semantic agreement. All 238 recorded subprocesses
exited zero; the four failures are exact observation mismatches, with zero
harness errors or skips. All 266 recorded source identities match the published
source commit, and both before/after snapshots agree.

| Family | Baseline matches | O2 matches |
| --- | ---: | ---: |
| Scalar faults | 7/7 | 7/7 |
| Exact width | 8/8 | 8/8 |
| Prior store | 10/10 | 10/10 |
| REP progress | 4/8 | 8/8 |
| Crossing rejection | 5/5 | 5/5 |
| **Total** | **34/38** | **38/38** |

The initial divergence archive remains byte-for-byte unchanged. The final ZIP
contains 1,071 entries totaling 78,255,220 uncompressed bytes, including its
375,829-byte report. All 1,070 declared payload members match their size and
SHA256 identities and the ZIP CRC check passes. The compressed archive occupies
17,790,167 bytes; the original divergence archive occupies 1,308,909 bytes.
For publication, the original ZIP is enclosed in an XZ stream of 6,676,604 bytes.
Decoding that stream reproduces the original ZIP byte for byte, including its
SHA256 `f9489061430b08be5d9637345bc36c5324805adde63a49dfa3105dc021965797`.
The additional lossless packaging took 5.678 seconds, separately from the
experiment timing. The original capture and its member identities are unchanged.
Keeping the complete fixture generation and per-owner executable copies makes
storage substantially larger than the selected IR itself. No deduplication cache
or broader campaign machinery is added.

### Measured incremental cost

These are single local Linux x64 observations on a shared host. The final
experiment used LLVM/LLD 23.1.5 and Unicorn 2.1.4. The unchanged production core
and runtime were freshly built with the existing standalone CMake configuration
before the experiment; that separate build succeeded but was not assigned a new
timing measurement. Native macOS or sanitizer throughput is not measured here.

| CPU.3e phase | Seconds | Work measured |
| --- | ---: | --- |
| Existing inspection/lift tool linking | 10.018 | 4.577 inspection probe; 5.441 existing `lift_contract` |
| Existing process/ABI harness compilation | 1.004 | Unchanged native test sources |
| Fixture preparation | 3.855 | Existing full fixture generator, rather than a new minimal fixture pipeline |
| Independent reference execution | 0.113 | Seventeen original cases plus five executed mutations |
| Independent reference total | 0.159 | Includes PE/export inspection, formulas, identities and validation |
| Target translation | 0.110 | Fourteen original managed modules |
| Baseline verification / O2 | 0.265 / 0.782 | Independently recorded owner stages |
| Unobserved O2 audit copies | 0.471 | Separate comparison of modules without the observer |
| Canonical Darwin code generation / header inspection | 1.126 / 0.142 | Twenty-eight ARM64 objects; no execution |
| Supplemental Linux code generation / linking | 0.699 / 4.387 | Twenty-eight separately linked variants |
| Original execution and fault observation | 0.136 | Seventy-six ordered samples across both variants |
| Control verification/O2 / code generation/linking / execution | 0.082 / 0.756 / 0.017 | Semantic and diagnostic copies remain separate |
| Owner capture duration | 11.589 | Independent reference, original owner processing and synchronous receipt retention |
| Measured experiment duration | 30.503 | Preparation, execution, controls and source-stability gathering |
| Retained-archive extraction / raw owner validation | 0.523 / 0.236 | Fresh extraction and existing adapter replay |
| Pure reference replay / selected exact comparisons | 0.0025 / <0.001 | No Unicorn import or new execution during replay |
| Structural accounting / supplemental CLI projection | 0.424 / 0.818 | Existing evaluator; full reports retained |

The owner duration is nested in the experiment duration; the table is not an
additive partition. The experiment timer is sampled before final payload hashing,
JSON serialization and ZIP compression. Fault observation runs synchronously
inside measured process execution and has no invented isolated timing. The
[evidence-validation record](cpu3e-memory-events/evidence-validation.json)
retains the exact replay/CLI commands and timings.

CPU.3d's retained bounded sequence workload took 4.866 seconds, excluding its
26.631-second fresh producer build. Its fixture preparation, translation,
verification/O2, ARM64 generation and supplemental execution took 0.019, 0.043,
0.169, 0.197 and 0.027 seconds respectively. CPU.3e prepares the full existing
fixture set, links managed tools/harnesses and executes twenty-eight process
variants. These different workloads do not establish a compiler performance
ratio. Reference execution is small compared with tool/executable linking and
retention. Structural output grows from CPU.3d's 2,004,568 bytes to 2,236,451 bytes;
larger repeated-accounting and retention costs remain CPU.3f concerns.

## Validation and remaining requirements

The [local validation record](cpu3e-memory-events/local-validation.json) retains
exact arguments, streams, exit codes, measured durations and source identities.
The following Python checks passed with **374 tests and zero skips** in the final
recorded run. The reference-replay input was extracted unchanged from the final
owner receipt.

| Command | Actual result |
| --- | --- |
| `python3 -B tests/differential/test_qualification.py` | 76 passed |
| `python3 -B tests/differential/test_qualification_evidence.py` | 65 passed |
| `python3 -B tests/differential/test_memory_qualification.py` | 47 passed |
| `python3 -B tests/integration/test_memory_events.py` | 14 passed |
| `python3 -B tests/integration/test_memory_event_reference.py --capture build/tmp/cpu3e-final-reference.json` | 25 passed with Unicorn 2.1.4 |
| `python3 -B tests/differential/test_architectural_observations.py` | 5 passed |
| `python3 -B tests/differential/test_sequence_observations.py` | 9 passed |
| `python3 -B -m unittest discover -s docs/research/cpu3d-sequences -p test_inspect_ir.py` | 9 passed |
| `python3 -B docs/research/guest-instruction-qualification/test_independent_reference.py` | 124 passed |
| `make format-check` and pinned `clang-format --dry-run --Werror` on the research probe | Passed |
| Python 3.9 grammar check of all twelve changed/new Python files; `git diff --check` | Passed |
| Existing standalone CMake configure/build of `forge_core` and `forge_runtime` | Passed; compiler/runtime source unchanged; actual cache, commands and logs retained in the archive |
| Supplemental final owner capture | Exit 1; four original baseline REP mismatches, no harness errors/skips; all observations retained |
| Raw owner validation after extracting the final ZIP | Passed as an evidence validation; retains failed REP baseline and passing O2 rather than declaring semantic success |
| Structural validator against the PR baseline | Exit 0; 25 unqualified claims and one unknown claim; no target execution inferred |
| Supplemental receipt plus all five `--require-qualified` selections | Exit 2 as required: all native cells remain missing and all five claims remain unqualified |
| Hosted mode with absent Dev/Sanitize receipts | Exit 2 as required; both missing native producers remain explicit |
| `make lint` | Exit 2 before lint execution: `build/lint` is not provisioned |
| `make test CONFIG=Debug` | Exit 2 before CTest execution: `build/dev` is not provisioned |
| `make sanitize` | Exit 2 before instrumented execution: `build/sanitize` is not provisioned |

The required native presets cannot be claimed from this Linux x64 standalone
build. No sanitizer-instrumented native component was executed in the local
experiment. Dev/Sanitize native receipts, existing ordinary Debug/Release and
Wine observations, fresh v3 CPU.3c native evidence and combined hosted acceptance
remain required. The three complete local CLI reports are retained in
[`qualification-local.zip`](cpu3e-memory-events/qualification-local.zip), including
the two intentionally unsuccessful named-acceptance reports.

Preservation checks compare against the exact PR baseline: all 21 prior forms,
33 prior observation contracts, 78 form transitions and 42 observation
transitions remain unchanged; all thirteen old named selections retain their
order. Protected production, fixture/harness, CTest, CPU.3a/CPU.3c evidence and
CPU.3d evidence paths have no changes. The additional inventory is explicit
qualification work, not retrospective promotion of historical evidence.

## Memory and resource safety

The process handle remains the sole owner of the managed occurrence and its
backing. P1 borrows synchronously after the production helper publishes its
result; P2 borrows retained storage only while the handle is open. The existing
harness clears its view before close. Invocation/routing authority and stack
registration are retired independently of the surviving bytes. Production
ownership code and its destruction order are unchanged.

Each reference input creates fresh emulator mappings, registers and hooks. The
reference removes hooks/releases its engine and collects callback cycles on
success and failure. Dedicated tests exercise isolation, failure cleanup and
weak-reference release. Selected bytes are copied into owned Python values;
the receipt retains no native pointer or mutable runtime view.

Artifacts use a fresh capture directory, contained relative paths and exact
sizes/digests. The adapter rejects traversal and symlink escape. Existing PE
layout helpers bind the metadata used for address arithmetic to retained bytes;
focused malformed/truncated/changed metadata tests exercise that boundary.
Subprocesses are bounded and raw failures remain failures. Supplemental execution
does not exercise a sanitizer-instrumented native Darwin build; native Sanitize
remains a required separate producer.
