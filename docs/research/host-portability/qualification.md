# Cross-host differential qualification proposal

**HOST.0 architectural proposal.** No additional host, instruction form,
observer or successful execution is admitted by this document. The
[instruction qualification contract](../../instruction-qualification.md)
continues to own qualification; its cases, associations and evidence owners are
reused. [HOST.0 architecture](../host-platform-portability.md) records the exact
source baseline, active dependencies and mechanism experiments actually run.

## 1. The three execution paths

For each selected bounded workload, retain these distinct paths:

| ID | Executed program and environment | What is independent; what is shared |
| --- | --- | --- |
| R | Original admitted Windows x64 PE, natively on a recorded Windows x64 host | Does not use Forge recovery/lifting/runtime. Can still share fixture compiler, input generator or observer bugs; record that lineage. |
| W | The same guest PE recovered and lifted by Forge, generated and linked as a Windows x64 native program, executed on Windows x64 | Shares Forge guest semantics with D. Native code generation/ABI/runtime mechanisms differ from D. Does not directly execute original guest instructions. |
| D | The same guest PE recovered and lifted by Forge, generated and linked for macOS ARM64, executed on macOS ARM64 | Existing production pair. Shares guest recovery and semantics with W, with different native code generation and host mechanisms. |

The exact input PE, load/entry configuration, fixture inputs and semantic
comparison contract must agree across paths. Retain distinct output identities
and outcomes. Matching source compiled separately for the three machines is a
useful mechanism control, but is not this experiment: it changes the object of
comparison and bypasses Forge.

Use the whole executable when the claim concerns startup, imports, TLS, errors,
resources or retirement. A function-level specimen may be used for a bounded
instruction projection only if its initialization, entry, decoded bytes,
permissions and completion boundary independently establish the same subject.
Do not replace an original PE with a DLL/function and assume equivalence from
matching instruction bytes alone.

Build and execute R independently of whether W or D recovered, generated,
linked or executed successfully. Input preparation may be shared only after
independent validation. The unmerged CPU.3c work proposes this independence for
its existing pilot; HOST.3 consumes an accepted implementation of that contract,
not an assumption that merge or a target pass proves it. Preserve a deliberately
failed-target control with a completed reference and the other target's actual
outcome. [Inspected CPU.3c head](https://github.com/RecastIR/forge/blob/5069371c41488aeb38ea6f8e844b14395219b6e0/docs/research/cpu3c-reference-independence.md)

## 2. Declare claims and the experiment denominator first

For every selected claim, the owning case contract declares **before execution**:

- Exact guest image/input identity, ISA/mode/ABI and entry/admission restrictions.
- Initialized state, deterministic input set, fixture/environment, allowed
  externally visible effects and completion condition.
- Observation boundary and fields, input-dependent definedness and comparison
  relations, including preservation obligations that a scalar return cannot see.
- Required R/W/D configurations, IR optimization pipelines, code-generation
  settings, native runtime/provider identities and independent references.
- Producer, observer and comparison-policy identities; expected stages and
  artifacts; bounded execution/cleanup policy; normalization rules.

Use that declaration to expand the finite inventory. For an illustrative two-case
campaign requiring R plus baseline/O2 W and D, the denominator is ten executions:
two R executions and eight translated executions. It is not the number of result
files found. If baseline and O2 generate identical bytes, their required
configuration outcomes are still separate. If native code-generation optimization
is also varied, expand it explicitly instead of calling every unoptimized-IR
run “O0.” [CPU-QI4, QI7 and QI9](../../instruction-qualification.md#qualification-invariants)

Missing, duplicate, unexpected, failed, skipped or unavailable entries cannot
turn a required configuration into a pass. Invalid inputs or evidence are
distinguished from semantic mismatches. An expected rejection test passes only
when its reviewed negative predicate is observed; it cannot qualify execution
of the rejected program. Raw nonzero exit status is not itself failure if it is
the case's defined expected result.

## 3. Observation and normalization contract

| Observation | Concrete comparison | Required boundary or limitation |
| --- | --- | --- |
| Integer result and completion | Exact declared-width bits, result kind and guest exit value | Current Darwin startup exposes only the low eight exit bits to the host shell. Capture the full tagged guest result separately; do not mask W/R to eight bits and claim full DWORD equality. |
| GPRs and preserved state | Initialized guest register bits, containing-register preservation, non-destination witnesses and ABI-preserved state | Use guest-state/projection observers, not native x64 `CONTEXT` from W or ARM registers from D. Native registers carry compiler temporaries. |
| Flags | Exact defined or required-preserved bits at the declared guest boundary; retain raw excluded bits | Current flag slots are not a universally coherent RFLAGS snapshot. A wrapper can clobber flags; capture or project them before observation code changes them. |
| Memory | Exact guest-visible bytes, extents, permissions and failure/partial-effect observations | Identify ranges by guest image/allocation identity and offset. Keep alias relationships, reuse/incarnations and unmodified sentinels observable. |
| Control flow | Declared branch/call/return/termination outcomes and side-effect witnesses | Equal return values alone cannot show that a required call, failure propagation or forbidden continuation was handled correctly. |
| Floating point | Exact or explicitly permitted values plus x87/SIMD/control/status effects required by the claim | No complete current observer/state model; a future gate under CPU/EXEC. No generic tolerance or host floating-point-state substitution. |
| Guest APIs | Return, guest last-error/errno when defined, buffer bytes/counts, partial effects and callback observations | Native error values or names are mechanisms. The guest provider contract determines observable error and publication ordering. |
| Resources | Creation, binding, duplicate/alias relationship, acquisition, close and actual settlement | Compare stable test identities and lifecycle events. Native HANDLE/descriptor/socket numbers are retained in raw evidence and excluded only as opaque identities. |
| Execution/synchronization | Admitted transition order, happens-before requirements, cancellation/settlement and cleanup | Compare the permitted partial-order relation, not an arbitrary identical interleaving. Concurrent guest execution remains unadmitted until its own gates pass. |
| Output and external effects | Exact deterministic stdout/stderr bytes and controlled file/object effects | Newline, encoding, path and buffering differences are normalized only if explicitly outside the guest claim. Output success does not replace process-completion/cleanup evidence. |

Normalization must preserve relationships and guest semantics:

| Nondeterministic input | Permitted treatment | Prohibited shortcut |
| --- | --- | --- |
| Native addresses/ASLR | Map known module/allocation addresses to stable identity+offset; retain raw values and range validity | Erasing guest pointers, return addresses or incorrect alias/reuse relationships |
| Native resource numbers | Bind logical test IDs at creation/acquisition; compare ownership and alias relations | Treating unrelated resources as equal because both were renamed “handle” |
| Timestamps and clocks | Supply controlled guest inputs where allowed; otherwise compare a predeclared monotonic/order/range contract with the exact clock source | Removing an observable timeout, overflow or clock-semantics mismatch after seeing results |
| Randomness | Retain seed and exact generated inputs; for OS randomness, test an explicitly bounded API contract or inject at a documented fixture seam | Reseeding each failed target until outputs happen to agree |
| Thread scheduling | Use barriers and bounded schedules for a specific lifecycle claim; retain actual event order and permitted relations | Sorting events so a use-after-close or early completion disappears |
| Filesystem/namespace | Prepare equivalent named fixtures under each host's explicit mapped namespace and record filesystem/options | Case-folding, slash rewriting or dropping deletion/share effects without a guest-contract justification |
| Environment | Pin arguments, environment, locale/codepage, current directory and explicit provider/OS settings relevant to the claim | Assuming native host defaults are the intended Windows guest configuration |
| Undefined/implementation-defined architecture effects | Establish definedness from the input/profile before comparison and retain excluded observations | Calling a defined mismatch “undefined,” or using majority agreement as the definition |

Where a historical application intentionally depends on an OS-version behavior,
name that compatibility contract and corresponding reference. Modern Windows is
not automatically an oracle for the old behavior the preservation profile wants.
An application patch that intentionally changes output requires a new reviewed
contract; it cannot revise the original fixture's expected values in place.

## 4. Initial integrated qualification slices

These are proposed HOST.2c/HOST.3 admission slices. Select concrete existing
admitted fixtures when implementing them; do not claim all their instruction
forms from a few scalar projections. The table is a plan, not a second evidence
ledger and not a claim that any row has run.

| Slice | Workload and observations | Independent/negative controls and prerequisites |
| --- | --- | --- |
| H-Q01: target/native ABI | Compare target-compiled native structure layout with emitted layout; native C calls with register and stack arguments, return and preservation | Deliberately wrong archive/layout/ABI rejected; inspect native unwind and stack alignment. E1 alone cannot satisfy this row. |
| H-Q02: integer guest effects | Existing bounded integer forms with defined inputs, parent-register preservation and flag projections | R independent of translation; baseline/O2 for W/D; deliberately mutated expected effect or generated computation must be detected. CPU observers must already cover each claimed field. |
| H-Q03: calls and control | Admitted direct call, recursion, current admitted tail transfer, guarded return and a callback where currently supported | Witness continuation after success and no continuation after terminal/fault outcome; do not add general tail/callback admission. |
| H-Q04: memory and aliases | Admitted reads/writes at boundaries, known aliases, protected accesses and earlier-effect preservation before a fault | Same guest VA with a later incarnation must not satisfy an earlier borrow; check original bytes and sentinels. Native memory faults are not accepted as guest checked faults. |
| H-Q05: provider/state | Selected existing pure integer/byte service and primary-thread dynamic TLS/last-error sequences, including nested callbacks | Native TLS/last-error perturbations cannot replace guest state; invalid caller/context and wrong ABI cases reject. |
| H-Q06: output/resource lifecycle | Existing standard-output profile, captured resource ownership, partial/error transfer and terminal closure | Verify raw bytes/count/error and actual EOF/closure, including failure and repeated-close controls. General file/socket support is not inferred. |
| H-Q07: startup/retirement | Explicit returned result versus explicit guest process exit; full guest value, streams and retained process state | Separate CRT main, raw PE entry and guest terminal-service contracts. A reference that never terminates is a failed reference, not success with matching output. |
| H-Q08: toolchain attribution | Exact verified unoptimized IR, exact optimization pipeline and native-codegen settings on W/D | Preserve rejected LLVM/native output; compare minimal reduced IR only as a diagnostic derivative linked to the original case. |

Before expanding to general Windows file/network APIs, guest threads, sparse VM,
exceptions or floating point, add the respective IO/FS/NET, CONC, MEM and
CPU/EXEC obligations. HOST.3 need not wait for all of those tracks to qualify the
existing bounded profile. It may not advertise those capabilities from a
successful simpler profile either.

## 5. Failure localization without overclaiming diagnosis

Retain all stages: input preparation, independent reference build/run, Forge
inspection/recovery/lifting, LLVM verification, optimization, native generation,
native link/product verification, startup, runtime invocation, observations,
comparison and cleanup. An artifact must identify its producer and the exact
previous-stage input. A later successful stage cannot erase an earlier failure
or manufacture a missing peer result.

| Observed result | Plausible investigation direction | What it does not prove |
| --- | --- | --- |
| R agrees with W and D for every required observation | This bounded contract is satisfied on the recorded configurations | Complete x64 semantics, other input populations, concurrency or another Windows version |
| R agrees with W; D disagrees | ARM64 lowering/codegen, Darwin mechanisms, target layout or a host-sensitive shared assumption | That all shared lifting is correct; host differences can expose a common defect |
| R agrees with D; W disagrees | Windows lowering/ABI/COFF/startup/runtime mechanisms, same-host provider adaptation | That Windows native delegation is inherently incorrect or Darwin universally correct |
| W and D agree but differ from R | Shared recovery/lifting/provider/observer contract, or an invalid reference assumption | Majority correctness; both translated paths share substantial implementation |
| All disagree or only some observations disagree | Reduce the exact failing effect; inspect initialization, definedness, ABI, stage artifacts and environment | A single layer diagnosis from the output pattern alone |
| R unavailable, failed or timed out | Reference infrastructure/input/completion investigation; retain W/D diagnostics | Differential qualification, even if W and D match |
| One target fails before execution | Localize the actual stage and retain the independent reference and other target | A semantic mismatch for code that never ran, or a pass for the missing target |
| LLVM verifies but native execution fails | Review assumptions in IR plus lowering/native mechanisms; minimize while preserving the original evidence | That valid IR implies correct guest semantics |

Use module/guest-RVA/site provenance to distinguish recovery from effect
lowering. Compare pre- and post-optimization IR at the failure boundary, then
native objects/disassembly and host mechanism traces. A manually reduced IR
probe establishes a mechanism claim only; it cannot overwrite the original
guest comparison. Native exception/unwind diagnostics concern generated host
frames unless an independently qualified guest mapping exists.

## 6. Evidence ownership and implementation handoff

The existing case manifests continue to own fixtures and expected observations.
Existing execution producers retain raw captures. The adopted CPU association
model names which cases discharge which form/sequence/observation obligations.
HOST contributes native target identities and required configurations to those
owners when a real integration consumer exists. It must not create a parallel
`windows_supported` boolean, a second form registry or a HOST pass ledger that
can override CPU qualification.

Historical mechanism receipts in
[the HOST.0 experiments](experiments/README.md) have narrower authority: they
record exact LLVM object-generation observations and unexecuted experiments.
They do not discharge any CPU instruction or complete Forge-host obligation.
Historical integrity, source applicability and fresh qualification follow
[the shared evidence rules](../evidence-revisions.md). A checked digest is
integrity evidence, not an independent execution attestation.

When introducing hosted production qualification:

1. Resolve CPU.3c's independent-reference/observer prerequisites at the then-current
   accepted revision; bind any new observer through its reviewed-contract
   transition rather than silently modifying a historical contract.
2. Declare the host/configuration matrix in the authoritative producer selection
   and reconstruct completeness from it, including historical workflow revision
   and producer contract where hosted evidence is used.
3. Retain source, tool and SDK/runtime identities; execution OS/architecture;
   input/output artifacts or digests; exact commands, raw streams/statuses;
   completion/cleanup evidence; failed attempts and absent stages.
4. Make newly required form claims explicit through the existing CPU-D9
   `--require-qualified` gate. Do not use a bounded observation claim to replace
   a complete instruction claim. Changes in scope/configurations require review.
5. Use existing macOS allocations and measure the added Windows execution cost.
   Keep independent stage receipts and the required regression gate. HOST.0 adds
   no workflow, retry, timeout change, required-check waiver or runner allocation.

The active CI.4 investigation is a dependency on reliable reference completion,
not permission to treat a stalled process as success. Its inspected revision is
listed in the architecture report; it remains separate from this proposal.
