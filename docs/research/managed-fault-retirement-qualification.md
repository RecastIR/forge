# Managed terminal fault propagation and retirement (EXEC.2b)

## Status and scope

This investigation extends [EXEC.2a](managed-fault-effect-qualification.md) from
individual fault/effect boundaries to the currently admitted managed call chain.
The source baseline is `main` at
[`d506ded76d20c8575bbf78373a9eb147659e0770`](https://github.com/RecastIR/forge/commit/d506ded76d20c8575bbf78373a9eb147659e0770).
Windows x64 to native macOS ARM64 remains the implementation target. Single
managed execution, one-shot process admission and existing callback/instruction
restrictions are unchanged. There are no production changes in this task.

**Integration checkpoint:** implementation commit
[`cfbd855b5df69f14428b7f09d105160007fe5b47`](https://github.com/RecastIR/forge/commit/cfbd855b5df69f14428b7f09d105160007fe5b47)
is based on newer `main`
[`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`](https://github.com/RecastIR/forge/commit/9860bc2bac5a7536ffa863abd8b00b4685ccf24b),
which incorporates CPU.3c and IO.2a. The compiler and runtime Git subtrees are
identical at the original audit base, integration base and implementation commit.
Historical producer records below remain unchanged; they do not become final-head
receipts merely because production source is unchanged.
[Integration validation record](managed-fault-retirement-qualification/final-validation.json)

The mechanism is an explicit tagged execution result propagated through ordinary
native returns. A failing translated body returns a control indicator while the
shared execution record retains its outcome. The caller tests the indicator
before normal guest-return validation or subsequent guest instructions. Runtime
callbacks return through their existing service scopes. The outer runtime retires
the invocation and stack association, releases captured descriptors, and publishes
completion. This establishes no guest exception dispatch, guest unwind or
continuation capability. [Execution checks](../../compiler/src/lift/execution_checks.cpp)
· [Call lowering](../../compiler/src/lift/lift.cpp)
· [Managed runtime](../../runtime/src/managed_process.cpp)

**Source-observed** means inspected implementation, **experimentally observed**
means a named assertion actually ran, and **recommendation** means future work.
Unavailable native execution is blocked, not a semantic pass. Existing EXEC.2a
results retain their original revision/host applicability.

### Three different invocation meanings

| Term | Meaning and ownership |
| --- | --- |
| Managed execution | One `forge_rt_process_run` of one loaded occurrence and its primary guest thread. The process handle owns the occurrence. |
| Runtime invocation | The root token, active thread association and stack registration installed by core. Recovered calls and supported callbacks borrow it; they do not mint another root token. |
| Translated activation | A generated function's execution and retained caller expectations. LLVM can inline it or use a tail transfer without a separate physical host frame. |

Native retirement is not a guest `RET`, guest destructor execution, guest thread
destruction or process-storage destruction. A native frame count is not a guest
call-depth count. [EXEC.1 frame distinctions](guest-execution-state-research.md#51-two-related-frame-systems)

## Baseline execution-path inventory

All entries below are source-observed at the baseline.

| Path | Admission and owner | Detection and propagation | Effects, cleanup, retirement and observation |
| --- | --- | --- | --- |
| Managed root | Wrapper admits only `READY`, copies inputs and pins `LoadedProcess` with `RUNNING`; `ProcessImage::run` installs the root invocation. | Trusted artifact entry borrows occurrence-owned execution state; generated entry initializes inputs/origins/flags and calls its selected body. | Admission errors do not claim guest success. Root leave removes stack association and restores routing; eligible stream finishing and descriptor release precede public state/result. |
| Direct guest call | Recovered call site selects the translated body. Caller installs guest continuation and retains expected RSP/return target/nonvolatile state. | Callee publishes the shared result and returns `false`; caller propagates before guest-pop validation and fallthrough. A terminal callee can physically return solely to propagate. | Earlier writes remain; failure does not erase guest protected bytes. Ordinary native return retires surviving activations; root leave removes stack access. No per-body runtime invocation record exists. |
| Supported indirect guest call | Guarded register target or bounded-table evidence admits a specific target set. | Live target is checked, selected body follows the same result contract, and bounded-table provenance can be recorded separately. | Target mismatch is a control/safety refusal. Committed effects survive; arbitrary targets remain unadmitted. Root cleanup is identical to direct calls. |
| Guest to native provider | Shared catalogue defines ABI arguments, memory extent, guest errors and returning/terminal control flow. | Native status differs from guest return value; generated code checks status before consuming outputs. Checked-memory, unsupported and runtime errors have their existing distinct kinds. | Adapter locals release by ordinary scope exit; completed memory/native effects persist. An ordinary API error stays a guest result. |
| Provider to admitted callback | `_initterm`/termination dispatch borrows the same execution/thread/root token on the same carrier, with compiler-established target evidence. | Protected callback thunk propagates failure. Provider stops iteration; generated caller checks the already-published result before interpreting provider status. | Table borrows end before callback. Registry pops selected handler before dispatch. Native routing/depth restore on return; pending callbacks do not run. Failure bypasses normal guest callback-pop/origin restoration. |
| Scalar fault | Runtime resolver, boundary reporter or inline stack-mark guard detects failure. | Producer writes the result; callers return without repeating the access. | Earlier effects remain. Writable-page realization can precede a later instruction refusal and is not rolled back. Public result has its existing fields; private retained bytes are not a CPU snapshot. |
| Normal root return | Successful body passes outer return/nonvolatile/result-register checks. | Generated entry publishes `RETURNED`, status `OK`, guest RAX. | Different from nested boolean success. Root leave, eligible stream finish and descriptor release precede public `EXITED`. |
| Explicit termination | Supported terminal services require pending execution and publish `EXIT_PROCESS`. | Generated terminal path has no guest fallthrough; nested terminal result wins over provider status. | Only admitted service cleanup runs; no automatic general destructors/unwind. Native return and outer retirement still occur. |
| Native exception/infrastructure failure | Outer catch covers only exceptions reaching trusted artifact-entry boundary. | `bad_alloc` maps to exhaustion; other caught exceptions map to internal failure. `noexcept` callbacks/signals/nonlocal transfers are outside that catch contract. | Leave is attempted. A host crash is infrastructure failure, never inferred as the expected guest fault. Secondary-error limits are below. |
| Close/destruction | Close rejects `RUNNING`; destroy requires host quiescence. | Close is idempotent; terminal occurrence cannot rerun. | `LoadedProcess` retires address-space/thread borrows before storage destruction. Destruction runs no retained guest callback. A fresh execution requires a fresh occurrence. |

Sources: [process ABI](../../runtime/include/forge/process.h),
[core process](../../runtime/src/core/process.cpp),
[registration](../../runtime/src/core/registration.cpp),
[generated entry/thunks](../../compiler/src/lift/execution_context.cpp),
[scalar producers](../../runtime/src/core/guest_memory.cpp),
[initializer provider](../../runtime/src/compat/crt/initterm.cpp),
[termination provider](../../runtime/src/compat/crt/termination.cpp).

### Outcome authority

`forge_rt_process_run` returning `OK` means delivery of a tagged result, including
guest execution failure. Result kind is authoritative; console diagnostics and
native exit rendering are derived. No generalized result hierarchy is added.

| Event | Current representation | Boundary |
| --- | --- | --- |
| Guest function return | `true` from translated body, guest values in shared register state | Not managed completion. |
| Managed completion | `RETURNED / OK`, RAX in `value` | Public state follows cleanup. |
| Guest fault | `EXECUTION_FAULT / GUEST_FAULT`, class and applicable memory detail | Broad safety reasons can share this envelope; not a Windows exception record. |
| Unsupported execution | `UNSUPPORTED` and status/provenance | Compile-time rejection is a different stage. |
| Provider/runtime failure | `RUNTIME_FAILURE`, nonzero status distinct from `GUEST_FAULT` | Host-configuration/internal failures can occupy this kind; no separate host hierarchy. |
| Explicit process termination | `EXIT_PROCESS / OK`, zero-extended DWORD | Distinct from normal RAX return. |
| Ordinary API error | Adapter succeeds, API return/error state reports failure | Must not become terminal merely because guest API failed. |
| Unclassified host signal/crash | No safely delivered result guaranteed | Infrastructure failure, never a passing fault fixture. |

## Lifecycle and real ownership obligations

### Conceptual phases and invariants

| Phase | Meaning in current implementation |
| --- | --- |
| Admitted | Wrapper pins occurrence; root admission installs token/image/stack association. |
| Active | Generated bodies and synchronous providers borrow pending execution state. |
| Normally completing | Successful body admits only matching return checks; root eventually publishes `RETURNED`. |
| Terminally faulted | Producer has published the outcome; enclosing guest fallthrough and further callbacks are suppressed. |
| Retiring | Native returns end activation liveness; callback routing/depth restores; root leaves; descriptors release. |
| Retired | Public terminal result/state is available; occurrence storage can remain until close, without execution authority. |

These are conceptual states, not a new enum. Public `RUNNING` persists through
propagation/retirement and pins the occurrence after the first fault. `FAULTED`
marks completion publication, not the first detection point.

The existing invariants are one root admission/leave, exact token/routing checks
on leave, success-only guest return validation, nested callback result precedence
over provider status, and retirement of core borrows before their owners die.
Duplicate leave cannot silently succeed. Terminal services reject a nonpending
execution, but every low-level helper is not thereby a universal terminal gate;
trusted generated propagation remains part of the contract. Leave restores the
previous routing token, which need not universally be zero in embedding nesting.
Terminal occurrences cannot rerun. [Core lifecycle](../../runtime/src/core/registration.cpp)
· [Pending-result publication](../../runtime/src/core/process.cpp)

| Resource/authority | Owner and borrower | Release on normal/fault return | Surviving state |
| --- | --- | --- | --- |
| Loaded occurrence | Handle owns stable aggregate; `RUNNING` pins while generated/provider code borrows. | Run ends pin only after cleanup; close releases payload. | Execution view/image/Windows state until close. |
| Root invocation | Core Thread owns token/parent/image; native TLS routes carrier. | Leave validates identity, removes stack association, clears fields and restores parent TLS. | Thread identity/last-error cell remain; active token does not. |
| Stack registration | Address space owns records borrowing Thread and ExecutionContext arrays. | Root leave removes records on either result path. | Bytes/marks remain occurrence-owned, without stale-token access. |
| Generated expectations | Actual activation/optimized region owns expected RSP, return and origin values. | Ordinary native return ends liveness; guest-pop validation is success-only. | Committed bytes/result, no persistent enumerable frame record. |
| Callback/provider scopes | Callback routing token and termination depth/budget belong to existing synchronous scopes. | Return restores prior token and depth after fault; selected registry entry already popped. | Pending registrations remain data until close and do not execute. |
| Scalar pointer | Resolver lends pointer for current instruction under managed lifetime assumptions. | Instruction/transition ends borrow; no allocated lease object exists. | Backing bytes/realization remain; retained address is not authority. |
| Service buffers/locks | Checked call borrows identity; transfer locks and concrete staging are scoped. | Ordinary scope exit releases guards/containers. | Actual completed writes/output persist. |
| Standard descriptors | Windows slots own Darwin duplicates; host owns originals. | Wrapper resets duplicates on every outcome before public completion. | Host originals/unrelated resources remain owned by host. |
| CRT stream finishing | Occurrence owns FILE bookkeeping/staging, borrows output endpoints. | Only returned/exited results finish; faults skip finishing but still release descriptors. | Fault retirement does not flush uncommitted guest buffering. |
| Persistent guest state | Existing occurrence/thread owners hold heap, mappings, parameters, TLS and registrations. | Root leave does not destroy all resources; close retires mappings before bytes. | Earlier guest effects survive run; fresh occurrence owns new state. |

Sources: [ownership matrix](../runtime-architecture.md#resource-ownership-and-borrowing),
[image ownership](../../runtime/src/core/process_image.h),
[callback routing](../../runtime/src/core/instance.h),
[descriptor owner](../../runtime/src/platform/darwin/io.cpp),
[service memory](../../runtime/include/forge/service_memory.h).

Terminal propagation can leave guest RSP, protected return slots and origins
describing the abandoned guest chain in retained bytes. It skips normal guest
return restoration; the whole root stack association is retired. This is safe
only for the current terminal contract. Selective unwind/reuse needs different
frame/incarnation cleanup, and cannot be inferred from native return success.
[EXEC.1 cleanup boundaries](guest-execution-state-research.md#72-correct-cleanup-when-return-paths-are-bypassed)

## Fault identity and committed effects

| Information | Authority / propagation | Availability limit |
| --- | --- | --- |
| Kind, status, fault class | Shared result, unchanged by plain failure propagation | Core rejects malformed combinations as internal failure. |
| Failing VA, access, reason | Runtime producer or inline check writes memory detail | Address may be first failing byte, not requested starting VA. |
| Instruction/call provenance | Decoded site and generated control flow; bounded-table `value` can encode call/table origin | No general fault IP in public result. Enclosing call-site context must not masquerade as the faulting instruction. |
| Width/requested start | Scalar producer receives arguments; static fixture knowledge identifies form | Width is not retained publicly; private observation is not an ABI extension. |
| Execution identity | View/process/instance/thread and active root association | Result copy has no embedded execution ID. Trace binds identity while active. |
| Prior effects | Live backing/stack marks, provider state and actual output | No automatic rollback on terminal return. |
| REP progress | Completed qword store then production RDI advance and RCX decrement, with explicit DF slot | Instruction-specific private observation, not full coherent flags/GPR snapshot. |
| Terminal disposition | Result plus final public process state | No continuation capability or Windows exception record. |

General IP, width and public execution identity are **unavailable**, rather than
lost by a nested caller: the ABI never retained them. Replacing an already valid
fault with a later cleanup error is different; that information-loss boundary is
explicit below. [Fault ABI](../../runtime/include/forge/process.h)
· [Scalar producer](../../runtime/src/core/guest_memory.cpp)
· [EXEC.2a diagnostic assessment](managed-fault-effect-qualification.md#diagnostic-assessment)

## Native mechanism assessment

This is source-based design assessment, not an experiment with alternative
mechanisms or a performance ranking. The pinned LLVM/native mechanism review is
in [EXEC.1](guest-execution-state-research.md#82-exact-llvm-2315-review).

| Mechanism | LLVM, ABI, ownership and state implications | Disposition |
| --- | --- | --- |
| Explicit outcome propagation | Existing generated checks separate control success from guest values; shared result has one owner. Requires every caller to test before guest continuation, including provider callbacks. | Preserve and qualify. No new hierarchy or implicit diagnostic side channel. |
| Structured native returns | Existing host ABI handles actual returns and scope exit. Inlining/tail calls change physical frame geometry while preserving required observable behavior. Native temporaries die on return; guest bytes can remain. | Preserve. Observe actual surviving activations and guest effects independently. |
| Generated retirement paths | Existing failure blocks return `false`/`void`. Success-only guest-pop checks stay separate. No frame allocation or transactional rollback is necessary for terminal behavior. | Reuse. Selective guest unwind needs a separate contract. |
| Native scope-based cleanup | Lock guards, containers and concrete owners release on ordinary scope exit. Callback TLS/depth restoration is explicit control flow, not universal EH cleanup. | Preserve real owners; do not add synthetic production resources for test counters. |
| Host-language exceptions | Outer trusted-entry catch exists, but `noexcept` callbacks and runtime adapters are not a general exception bridge. Native unwinder cannot interpret guest Windows unwind semantics automatically. | Do not adopt for guest faults. Portability/state publication needs separate qualification. |
| Nonlocal transfer / `longjmp` / fibers | Can skip routing/depth restoration, lock/buffer release and root leave. Host saved registers do not capture guest origins or instruction effect phase. | Unqualified, out of scope. Fixtures must not use them to manufacture retirement. |

Structured returns permit future explicit publication before terminal propagation,
but do not allow reentry into an inlined body or restore discarded compiler-held
flags. Host portability depends on the actual target ABI and truthful LLVM call
effects. A guest stack shaped like Windows does not supply native cleanup rules.

## Cleanup errors and host integrity

| Boundary | Source-observed behavior | Disposition |
| --- | --- | --- |
| Root leave fails | `ProcessImage::run` returns `runtimeFailure(leave)`, replacing the produced guest result; rejected leave can leave active routing/association uncleared. | **Unresolved primary-outcome loss and integrity boundary.** No safe admitted producer found: stack removal is nonallocating/noexcept; invalid metadata/identities or host lock failure are separate failure domains. |
| Exception reaches outer catch | Catch replaces execution result with exhaustion/internal failure, then attempts leave. | Not guest recovery. Valid guest result followed by native exception lacks secondary-diagnostic channel; exceptions across `noexcept` remain outside this path. |
| Descriptor close | Destructor attempts close and has no returned close diagnostic. | Ordinary descriptor release is observed; deterministic close-error behavior is unqualified. |
| CRT finish fails | Only returned/exited paths finish; reported failure replaces that result with runtime failure. | Different from overwriting a guest fault, since faults skip finishing. No claim of successful normal cleanup after failed finish. |

Sources: [outer catch/leave](../../runtime/src/core/process.cpp),
[leave checks](../../runtime/src/core/registration.cpp),
[descriptor destructor](../../runtime/src/platform/darwin/io.cpp),
[finish ordering](../../runtime/src/managed_process.cpp).

**Recommended policy, not implemented here:** retain the primary guest outcome in
owned storage; record secondary cleanup diagnostics separately; expose whether
retirement completed; prohibit further execution on an affected carrier/environment
when routing, authority or resource ownership cannot be established. Do not hide
host integrity failure behind a valid-looking guest result. The current ABI
cannot express both pieces without a deliberate compatible extension or separately
owned query. A dedicated follow-up must select it rather than silently extending
`forge_rt_process_result` in place.

No fixture corrupts internal state to induce a nominally supported cleanup error,
and no test-only repair supplies missing production cleanup. Normal retirement
tests and clean ASan/UBSan runs do not qualify cleanup-error recovery.

## Qualification method

### Generated execution fixture

[`executable-execution-retirement.s`](../../tests/fixtures/executable-execution-retirement.s)
is integrated into the existing fixture generator and process harness. It uses
existing instruction forms and service bindings. Its eight-qword `effects` array
has independent A1/B1/C1 and A2/B2/C2 slots, a later-initializer slot and a reserved
zero slot. Concrete markers are `a1 b1 c1 a2 b2 c2 d1 0` in hexadecimal.

| Export | Production path and intended distinction |
| --- | --- |
| `direct` | A calls B calls C. C reads through input RCX; prior effect in every body precedes it and later effect follows it. |
| `before_call` | A's first effect commits before the faulting load; B/C must never enter on failure. |
| `indirect` | Same nested shape through currently admitted RIP-relative LEA/register calls with exact target checks. |
| `runtime` | C sets last error to 81, then `lstrlenA` reports a checked guest-buffer fault for an invalid pointer. |
| `runtime_then_fault` | C commits the same provider state change, then a guest scalar load faults. |
| `callback` | A calls B; existing `_initterm` dispatches C, followed by a second initializer only if C returns normally. |
| `repeat`, `repeat_down` | Nested C executes existing DF=0/DF=1 REP STOSQ forms; RDX supplies count, RCX destination. |
| `exit_root` | Nested C invokes existing ExitProcess; explicit terminal exit differs from a fault and suppresses fallthrough. |

Observation must compare actual retained effects against success controls; a
terminal status alone cannot prove suppression or preservation. Original and
observed generated variants are paired so instrumentation cannot supply the
guest outcome, release a frame or repair missing cleanup. Entry/return trace
events bind the live view/root token and unique activation identity. Missing,
duplicate, mismatched and wrongly ordered events are failures.

**Optimized shape is measured, not imposed.** Initial LLVM 23.1.5 inspection found
all guest bodies inlined into the process entry for direct, early-fault, indirect,
runtime and exit roots. Callback retains `forge_initterm_12bb`; both REP roots
retain their B body while C is inlined. Baseline roots have distinct bodies.
Tracing must observe the surviving definitions without forcing `noinline`, and
cannot claim three physical native frames in an O2 case where only one exists.
The [structural inventory](managed-fault-retirement-qualification/fixture-structure.json)
retains the exact initial exports, IR hashes and actual body sets. LLVM verification
and ARM64 object production are structural evidence only.

[`execution_observation.py`](../../tests/integration/execution_observation.py)
inserts observation after selecting/optimizing each module, without a subsequent
optimization pipeline. It retains every original instruction/terminator, adds
only entry/return calls and boolean widening, and removes the entry's inferred
`initializes` summary because the observer reads before initialization. Removing
those edits must reproduce the original module under that declared summary
change. Unknown attributes, unknown returns, reserved-name conflicts and
`musttail` fail closed rather than yield incomplete traces. The paired original
execution remains necessary: calls can change native code generation and register
allocation even when the original LLVM instructions are retained.

Seventeen observer/replay control tests cover accepted original/optimized shapes
and reject missing/duplicate/out-of-order returns, stale identities, wrong
parents, post-terminal admission, outcome replacement and incomplete root
retirement. Their success qualifies the observer's bounded validation behavior,
not a generated execution. [Controls](../../tests/integration/test_execution_observation.py)

### Runtime retirement and independent occurrences

[`runtime_retirement.cpp`](../../tests/unit/runtime_retirement.cpp) extends the
existing `runtime_process_admission` test. Its trusted C++ artifact entries
exercise actual runtime helpers and providers, without claiming translated-frame
evidence. Sixty-four fresh occurrences cycle normal return, repeated scalar
faults, nested initializer fault, termination-callback fault and explicit exit.

Assertions observe exact removal of the stack allocation/backing/view/page run,
commitment release, cleared thread association and restored native/callback
routing. They retain original fault fields, committed stack/image/heap effects,
and occurrence-owned heap/registrations until close. They reject stale authority
and rerun, check standard-handle release, repeat close/destroy without callbacks,
and require live tracked native allocations to return to baseline. Retirement
runs while the test's operator-new rejection is enabled and must attempt no
allocation. These assertions observe production ownership; they do not release
resources themselves.

Successful fresh admission does not resume a faulted occurrence. Even if a new
occurrence reuses guest VAs or host allocation addresses, its execution record
and nonrecycled tokens are distinct. The fixed iteration count measures bounded
nonaccumulation under these probes, not arbitrary-duration leak freedom.

### References and observation limits

Windows/Wine can provide independent ordinary values for suitable successful
nested fixtures, but cannot observe Forge invocation tokens or native ownership.
No new independent Windows/Wine capture is retained for this fixture. Protected
synthetic return-slot and uninitialized-origin refusals have no identical Windows
outcome. The invalid-pointer `lstrlenA` case establishes Forge's adapter contract,
not a claim about Windows API exception handling. Capturing post-fault sentinels
through a new Windows exception handler would change the fixture's admission
contract. Missing reference evidence is not a differential pass.

Private stack/result reads occur while the owning occurrence is still live and
end before close. A cached fixture image-row pointer is valid here only because
these paths do not replace/remap that row; this is not a general memory-view
retention API. REP progress is observed only at its established publication
boundary, never presented as reconstructed full CPU state.

## Evidence ledger

Statuses are **passed**, **failed**, **blocked**, **unsupported** and
**not applicable**. Every result is bounded by its mechanism and configuration;
structural success never substitutes for native execution. Production code is
the unchanged baseline `d506ded76d20c8575bbf78373a9eb147659e0770`. The initial local
test producer is that baseline plus the exact test source hashes recorded in
[runtime validation metadata](managed-fault-retirement-qualification/runtime-validation.json).
The fixture PE SHA-256 is
`b902210cf011cb7813af0213a7a1413013eef7fcd04de79559b3bf24a98f3b2f`.

| ID | Scenario and mechanism | Configuration / expected outcome | Observed outcome and effects | Reference / limitation | Status |
| --- | --- | --- | --- | --- | --- |
| E2B-S | Nine fixture roots through production process lift, O2 verification and ARM64 object generation | LLVM 23.1.5 Linux; baseline and `verify,default<O2>,verify`; valid actual propagation IR | 9/9 lifts and optimized modules verified; 18/18 Mach-O ARM64 objects emitted without diagnostics. Actual body inventories and IR digests retained. | Structural only; no guest/native execution claimed. | **Passed** structurally. |
| E2B-O | Passive observer insertion and trace-replay controls | Same nine selected modules; no post-instrumentation O2; Python control suite | 18/18 observed modules verify and emit ARM64 objects. 17 control tests and CTest `execution_observation` pass. | No native guest execution or physical-frame claim from structural checks. | **Passed** structurally and for control validation. |
| E2B-01 | Current EXEC.2a store/load and zero/partial DF=0/1 REP reproduction | Current fixture, baseline/O2, native macOS ARM64 | Historical assertions retained; no current native result yet in this ledger. | Prior `6e056fd` evidence is historical; protected-slot/mark refusals have no equivalent Windows result. | **Blocked** for current native qualification. |
| E2B-02 | Direct nested A/B/C and successful control | Baseline/O2 native; A1/B1/C1 retained, A2/B2/C2 suppressed on fault; all six on control; original diagnostic/retirement order | Structural path exists; current native observation not yet retained. | Independent Windows/Wine capture unavailable. | **Blocked** for native qualification. |
| E2B-03 | Fault before nested call | Baseline/O2 native; A1 retained, B/C never admitted, only actual admissions retire | Structural path exists; current native observation not yet retained. | Independent capture unavailable. | **Blocked** for native qualification. |
| E2B-04 | Supported guarded indirect path | Baseline/O2 native; direct-path effect/result obligations with production target guards | Structural path exists; current native observation not yet retained. | Broader indirect/callback targets remain unsupported. | **Blocked** for native qualification. |
| E2B-05 | Provider fault / provider effect then guest fault | Baseline/O2 native; SetLastError(81) survives, original guest memory detail wins, caller fallthrough absent | Structural paths exist; current native observation not yet retained. | Forge adapter contract; no asserted Windows lstrlenA fault equivalence. | **Blocked** for native qualification. |
| E2B-06 | Translated `_initterm` callback fault | Baseline/O2 native; retained A/B/C effects, no later initializer/caller effects, callback/routing retirement | Structural callback dispatch remains after O2; native observation not yet retained. | Forge-internal cleanup has no external reference. | **Blocked** for translated qualification. |
| E2B-07 | Nested REP in both directions | Baseline/O2 native; completed iterations survive, pending/later effects absent, declared RDI/RCX/DF progress | Structural loops and remaining optimized body identities retained; native observation not yet retained. | No independent partial-effect capture; protected outer marker is Forge-specific. | **Blocked** for native qualification. |
| E2B-08 | Nested explicit ExitProcess | Baseline/O2 native; EXIT_PROCESS distinguishes exit from fault and no caller fallthrough | Structural path exists; native observation not yet retained. | No new independent Windows/Wine capture. | **Blocked** for native qualification. |
| E2B-09 | Real runtime scalar faults, nested initializer/termination callbacks and root retirement from trusted C++ entry | Linux x86_64, Clang 23.1.5 runtime-only Debug; 64 occurrences | Original fault at `0x80000000`, READ/UNMAPPED retained; callbacks stop; token/stack/view/backing/page-run/commitment cleared exactly as asserted; stored image/stack/heap sentinel survives; registry depth and routing restored. | Tests runtime ownership only, not generated native frames. | **Passed**. |
| E2B-10 | Repeated faults and alternating successful fresh occurrences | Same Debug producer; no stale authority/result and bounded no-allocation retirement | Every cycle has newer token, fresh writable data, stale-access/rerun rejection, zero retirement allocation attempts, stable live allocation baseline after destroy, idempotent close and no retained callbacks on destruction. | Bounded 64-cycle observation, not arbitrary leak-freedom proof. | **Passed**. |
| E2B-11 | Existing descriptor owner tests, all completion kinds | `runtime_contract`, same Linux Debug build | Existing captured-duplicate cleanup/EOF and original-owner assertions pass within 5/5 runtime CTests. | Linux native mechanisms only; no close-error injection or abandoned frame. | **Passed** for existing scope. |
| E2B-12 | E2B-09/10 with ASan+UBSan | Linux Debug; runtime and runtime_process_admission instrumented | Selected test passed 1/1 with leak detection disabled after explicit LSan environment failure; no ASan/UBSan diagnostic. | Full sanitizer build exhausted disk in unrelated test compilation; no full suite or generated-object sanitizer claim. | **Passed** for selected ASan/UBSan scope. |
| E2B-13 | Original fault plus cleanup failure | No safe admitted producer identified | Source retains documented outcome overwrite / close-error blindness; no claimed execution result. | Requires primary/secondary diagnostic and host-integrity design. | **Unsupported** as a qualified preservation contract. |
| E2B-14 | General callback, concurrent execution, guest unwind, retry/nonlocal transfer | Existing admission restriction preserved | No implementation or experiment added. | Outside this task. | **Unsupported**. |

### Retained local checks

| Check | Exact evidence and result |
| --- | --- |
| Runtime-only Debug configure/build/CTest | [Metadata with commands and hashes](managed-fault-retirement-qualification/runtime-validation.json), [CTest output](managed-fault-retirement-qualification/runtime-debug-ctest.log): 5/5 passed. |
| Runtime-only sanitizer attempt | [Initial LeakSanitizer failure](managed-fault-retirement-qualification/runtime-sanitize-lsan-blocked.log) records ptrace restriction. Full build also encountered disk exhaustion in unrelated test compilation. Neither is a semantic failure or a pass. |
| Selected ASan/UBSan rerun | [Output](managed-fault-retirement-qualification/runtime-sanitize-asan-ubsan.log): `ASAN_OPTIONS=detect_leaks=0 ctest --test-dir build/tmp/runtime-sanitize -R ^runtime_process_admission$ --output-on-failure`, 1/1 passed. LeakSanitizer remains unqualified. |
| Fixture structure | [Inventory](managed-fault-retirement-qualification/fixture-structure.json): actual exports, baseline/O2 definitions, IR SHA-256 and 18 successful object emissions. |
| Fixture producer | [Commands and identities](managed-fault-retirement-qualification/fixture-producer.json): exact initial fixture source, generator, test catalogue and lift executable digests; unchanged baseline production. |
| Observer validation | [Observed module inventory](managed-fault-retirement-qualification/observed-fixture-structure.json), [17 controls](managed-fault-retirement-qualification/observer-controls.log), [CTest result](managed-fault-retirement-qualification/observer-ctest.log). |

Build the fixtures through the existing generator and execute `guest_process` for
generated-path qualification. Runtime-only tests use the root CMake project with
`FORGE_RUNTIME_ONLY=ON` in disposable `build/tmp` directories, as recorded above.
The O2 variant is LLVM IR optimization; `llc` has its own code-generation level.
Native Debug/Release/sanitizer results remain distinct. C++ runtime/harness
instrumentation does not automatically instrument `llc`-generated guest objects.

### Hosted execution selection

The existing Dev and Sanitize allocations run the complete Debug CTest suites.
The combined presets allocation now also selects Release `guest_process`,
`runtime_process_admission`, `runtime_contract` and `execution_observation`,
alongside `cli` and fixture setup. Previously its Release selection only ran
`cli`, so a green workflow alone could not establish Release retirement coverage.
The shared oracle list drives both selection and fresh JUnit validation, which
rejects missing, duplicate, skipped, failed and errored required results. This
uses the existing `release` stage receipt and adds no runner allocation.
JUnit and CTest diagnostics are retained. Wiring these checks does not turn a
queued or unexecuted native row into a pass.
[Stage orchestration](../../tools/test-forge.sh)
· [Required oracles](../../tools/native_oracles.py)
· [Preset diagnostics](../../.github/actions/presets-quality/action.yml)

Portable verification passed 6/6 orchestration tests, 50/50 coverage tests and
4/4 native-qualification control tests. Real local CTest probes accepted all six
passing required rows and rejected both skip-77 and omitted-`guest_process`
reports even when CTest itself returned zero. A deliberately failing unselected
test remained excluded; a real Make export probe preserved the exact regex and
a JUnit path containing spaces. These probes use trivial local bodies and do
not execute generated Darwin guests.
[Commands, output and source identities](managed-fault-retirement-qualification/ci-wiring-validation.log)

### Integration checkpoint and initial broader failures

The complete configured Linux core/runtime/test build passed at the integration
checkpoint. The local compiler build required `-fno-rtti` to match the available
LLVM distribution; this is a disposable local configuration, not a production
build-policy change. The first broader CTest run had **34 passed and 4 failed out
of 38**. Those failures remain in the original log and are not reclassified as a
passing suite. [Build output](managed-fault-retirement-qualification/core-build.log)
· [Initial CTest output](managed-fault-retirement-qualification/core-ctest.log)

| Check | Initial outcome and classification | Correction / acceptance boundary |
| --- | --- | --- |
| `differential_coverage` | Failed: new CMake test registration changes seven reviewed observation source contracts. The gate correctly rejects stale identities. | Retain predecessor contracts and add explicit successor/reassessment records without changing expectations or comparison policy; rerun the existing gate. |
| `instruction_qualification_evidence` | Failed for the same reviewed source-contract mismatch. | Fresh digests alone are insufficient. The reviewed associations and baseline must explain the CMake-only reassessment. |
| `build_config` | Failed: nested configure selected GCC, then linked against LLVM built without RTTI and encountered missing typeinfo symbols. | Rerun with Clang 23.1.5 selected explicitly and `CXXFLAGS=-fno-rtti`; this is host toolchain provisioning, not guest semantics. |
| `cpp_style` | Failed because test subprocess PATH did not contain `cmake`. | Rerun with the CMake and LLVM bin directories available; do not alter style expectations. |
| `make format-check` | Passed using LLVM/clang-format 23.1.5. | [Exact retained output](managed-fault-retirement-qualification/format-check.log). |
| `make lint` | Blocked by unprovisioned lint preset/compilation database. | [Exact retained output](managed-fault-retirement-qualification/make-lint.log); no full repository lint pass claimed. |
| Targeted clang-tidy | Completed for the changed process harness and runtime-retirement test with advisory diagnostics. | Harness `main` cognitive complexity 28 and included-header style/naming diagnostics remain; this check does not replace `make lint`. [Output](managed-fault-retirement-qualification/changed-cpp-tidy.log). |

**Corrected targeted reruns passed.** With the declared compiler/tool PATH and
no-RTTI flag, `build_config`, `cpp_style` and their `fixtures` dependency passed
3/3 (124.85 seconds total). This is a targeted rerun, not a claim of a newly run
38/38 suite. [Rerun output](managed-fault-retirement-qualification/build-style-recheck.log)

The source-contract reassessment retains all 20 predecessor contracts and their
order. Seven successor observation records change only their identity and the
`tests/CMakeLists.txt` source digest. Twelve associated form digests are rebound
without changing obligations, inputs, expected observations, comparison policy
or execution requirements. The existing structural check accepts all 19 declared
review transitions and reports seven active observation applicability records
unchanged. This is explicit contract reassessment for review, not fresh native
or independent reference evidence.
[Exact predecessor/successor identities and reasons](managed-fault-retirement-qualification/observation-reassessment.json)

| Reassessment check | Actual result |
| --- | --- |
| `test_coverage.py` | 48/48 passed. |
| `test_qualification_evidence.py` | 63 passed and one skipped out of 64; pinned Unicorn unavailable for its real-reference control. No skipped reference is counted as a pass. |
| `test_qualification.py` | 74/74 passed. |
| `qualification.py --structural-only --base-ref 9860bc2 --format json` | Passed; 19 explicit review transitions, seven active observations with unchanged applicability. |

The initial failed log remains retained. No dedicated PR native CI result existed
at the checkpoint; queued unrelated main CI is not evidence for this implementation.
The [validation record](managed-fault-retirement-qualification/final-validation.json)
binds the implementation checkpoint, subsequent qualification-manifest hashes,
exact recorded commands, results and retained log digests. Native generated-path
rows remain blocked until actual results exist.

The first dedicated [PR CI run](https://github.com/RecastIR/forge/actions/runs/48160986772)
passed the structural qualification and formatting steps, then correctly failed
analysis ownership because the new runtime test source was absent from
`cmake/analysis-owners.json`. The source is now assigned to native analysis as
`platform-sensitive`, consistent with its neighboring runtime tests. Local
inventory validation finds [all 139 first-party units declared](managed-fault-retirement-qualification/analysis-ownership-recheck.log).
The failure is
retained as an explicitly bounded [log excerpt](managed-fault-retirement-qualification/ci-initial-analysis-ownership.log);
this correction still requires CI confirmation. The native jobs had not run at
that observation point.

## Cross-track reconciliation

| Track | Consequence and required handoff |
| --- | --- |
| EXEC | Preserve one terminal outcome owner and ordinary-return retirement. EXEC.2c must state which values each selected boundary publishes and who can consume them; retained terminal bytes are not a resumable context. |
| MEM | Root leave releases stack authority without immediately freeing bytes. Committed backing realization/effects survive. MEM.3 selective frame reuse requires incarnation/protection cleanup beyond whole-root retirement. |
| CPU | REP progress is form-specific, not general context reconstruction. Missing IP/width/flags remain explicit. No new instruction form is admitted; any later semantic correction keeps CPU-D9 obligations. |
| CONC | Same-carrier single-chain assumptions remain. TLS restoration and instance locks do not establish future concurrent drain, quiescence or authority revocation. |
| IO | Internal terminal result cuts off guest continuation before public completion. Future retained operations need cancellation/drain/settlement owners; descriptor release alone does not prohibit late writes. Never replay completed I/O. |
| RTP | Admitted provider callbacks preserve terminal guest result even when adapter returns native OK. State/registrations retain declared ownership. General provider unwind/longjmp needs a separate bridge. |
| HOST | Return propagation uses actual native ABI without new Darwin exception/signal mechanisms. Close errors and poisoned-carrier handling need explicit diagnostic/lifecycle policy. Additional hosts remain unimplemented. |
| BUILD | Cross-unit guest-body ABI must preserve shared context, boolean/result convention, signature/layout identity and callback pending checks. Partitioning creates no independent terminal owner or memory authority. |
| ARCH | Admission, outcome ownership and native retirement are reusable responsibilities. x64 origin/register layout, CALL/RET, REP and Windows service semantics remain guest-specific. |

Inputs: [EXEC.1](guest-execution-state-research.md),
[memory contract](../guest-memory-architecture.md),
[CONC.1](concurrent-guest-execution-research.md),
[I/O execution](guest-io-execution-architecture.md),
[runtime providers](../runtime-provider-architecture.md),
[host portability](host-platform-portability.md),
[compilation units](compilation-unit-architecture.md),
[guest architecture](guest-architecture-extensibility.md).

## Findings and EXEC.2c readiness

| Priority | Finding / disposition | Next work |
| --- | --- | --- |
| P0 | Ordinary-return propagation is the actual mechanism; no production defect was demonstrated in admitted source paths. Source/structural checks alone do not establish translated behavior. | Complete paired native baseline/O2 fixture execution and retained evidence before accepting the generated-path qualification. |
| P0 | Cleanup error can replace primary result and leave integrity uncertain; explicitly unresolved. | Dedicated EXEC/HOST design for primary/secondary observation and unsafe-environment handling; then deterministic safe failure qualification. |
| P1 | Public result lacks general IP, width, execution identity and complete architectural state. | EXEC.2c chooses concrete consumers/publication points with MEM fault attribution; no in-place ABI growth. |
| P1 | Terminal return leaves guest protections that cannot support a continuing ancestor. | MEM.3/EXEC must distinguish surviving and abandoned frame/stack incarnations before selective unwind/retry. |
| P1 | Optimized native activations differ from guest call depth. | Publication contracts stay independent of native frame geometry; inspect actual generated variants. |
| P2 | Arbitrary exceptions/signals, foreign-thread callbacks and async work lack qualified cleanup bridges. | Defer to named EXEC/CONC/IO/HOST consumers; no speculative machinery here. |

**EXEC.2c readiness is blocked pending native EXEC.2b qualification.** Source-only
planning of publication/reconstruction boundaries can proceed, but the generated
paths still require the native rows above before their architectural dependency
is accepted. Runtime retirement tests do not authorize
resumption, guest handler dispatch, cleanup-error recovery or reuse of a faulted
occurrence. EXEC.2c should distinguish diagnostic inspection from permission to
edit state or execute a continuation and keep blocked dependencies visible.

### Memory and Resource Safety

The handle owns the occurrence; generated code/providers borrow its stable view
and backing. Root admission owns stack registration/routing, while generated
activations own local expectations. Observers end private borrows before close
and never supply cleanup. Tests check committed effects, exact stack-record
retirement, callback/routing restoration, retained persistent resources, stale
authority rejection and bounded independent-occurrence allocation balance.
ASan/UBSan covers the exercised C++ runtime and runtime test; generated code,
LeakSanitizer, arbitrary native cleanup errors and nonlocal abandonment are not
qualified by that result.

The complete structural reassessment output is retained as lossless gzip; the
validation manifest records both compressed and original byte identities.
