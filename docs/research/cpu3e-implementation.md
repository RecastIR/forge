# CPU.3e architectural fault, memory-event and partial-effect qualification

## Baseline and acceptance boundary

CPU.3e adds a bounded memory-event consumer to the existing instruction
qualification system. The selected implementation baseline is
[`49405676941d95289b7e6fd7d3993eed2519ae0f`](https://github.com/RecastIR/forge/commit/49405676941d95289b7e6fd7d3993eed2519ae0f),
the merge of CPU.3d PR #86. The [readiness matrix](cpu3e-memory-fault-readiness.md)
records the exact Git blob versions of the consumed CPU, MEM, EXEC and CONC
contracts, their implementation states, and the unavailable observations.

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
| Supplemental baseline zero-count REP disagreement | Four original observations fail with ABI guard 3; O2 and all partial-fault inputs match. The issue also occurs without private observation. Original fixtures, inputs, IR, outputs, objects and disassembly remain in `initial-divergence.zip`; the final capture repeats the specimens. | CPU / LLVM investigation for the supplemental x86 path. No executed macOS production defect is established. |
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

The original initial divergence archive is retained unchanged. Final experiment
measurements and validation outcomes are recorded alongside this report after
freezing the implementation source. Measurements distinguish fixture generation,
reference execution, translation, verification/O2, canonical code generation,
supplemental compilation/linking, execution/observation, comparison and evidence
validation. Fault observation runs synchronously inside the measured process
execution; it is not assigned an invented isolated timing.

CPU.3d's retained bounded sequence workload took 4.866 seconds, excluding its
26.631-second fresh producer build. CPU.3e additionally prepares and links the
existing managed harness, executes twenty-eight process variants and keeps
both target and supplemental objects. The two complete wall times are different
workloads, not a compiler performance ratio. Exact stage-level comparison and
retained storage sizes belong to the final machine measurements; no speculative
cache or campaign framework is introduced.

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
