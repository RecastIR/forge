# IO.1b.1 validation and review disposition

## Revisions and boundaries

- Starting PR #64 revision: `157c745e3676e139b99261bb7104b8304ce0cf02`.
- Original production audit: `2f27727a35f56a1d9977e38c3af7a4a58bffe594`, unchanged.
- Separately inspected FS.1 proposal: PR #66 at `58ed2223a9fac13e6e3b677a4fc815e193cdd4c7`.
- Integrated main: `b2a44e51a89b0093dcbe1584e7ca401eb0993846` (MEM.2a.3).
  Its current page-state/realization contract remains consistent with IO §5.4.
  This integration does not move the production source audit or qualify an I/O API.
- Final main reconciliation: `ba7b67f806896349065ead040185287b59294144`, retaining
  merged CPU.3a and FS.1/FS.1a research. The only index conflict was resolved by
  retaining every research link. FS.1 at `71fa3ac0694c0d2ecc54efdaeffe43dc25eb42d6`
  was rechecked; its synchronous contract is unchanged from the inspected proposal.
- Initial v2 producer: `2c4bdda56f08627b77ef40ca98346abdb5b84e4b`.
- Final formatted v2 producer: `ced36e5e2c058d83439199dcc8b3ac57db0a4698`.
- Full registered-evidence checkpoint: `a220c3828e04b92b0304987e1a33aef7121fa090`.
- Complete no-skip validation checkpoint: `32a2f08d6abc3512011acd997a80b27a68a6c0ee`.
- Exact final PR head and its final Forge CI/regression-gate result are recorded in
  the completion section of [PR #64](https://github.com/RecastIR/forge/pull/64).
  A capture run or superseded CI run cannot stand in for that gate.

The task changes research artifacts and documentation. Native fixtures, the
capture driver, public ABI and production I/O implementation are unchanged.
The attached workspace executor was unavailable; executable checks ran on hosted
runners with exact recorded revisions. No local test execution is claimed.

## Review-finding disposition

| Finding | Correction | Evidence and remaining boundary |
| --- | --- | --- |
| Synchronous publication did not explicitly require the original binding | [Architecture §5.4](../guest-io-execution-architecture.md#54-minimum-synchronous-deferred-memory-contract) requires verified whole-call stability or MEM-bound checked original access for every deferred operand. | FS.1 reconciliation is revision-pinned; M07/M08/M09/M18 distinguish replacement, scalar binding and current authority. Production MEM and first-consumer qualification remain open. |
| Failed native receipts bypassed substantive checks | The reserved Windows failure passes through source, ledger, workflow, host, command, output and semantic-failure checks. Unknown stage contracts are rejected explicitly. | Original IO-O06 109, original 995 predicate rejection and exact failure reason are checked. Failure never satisfies successful-profile gates. |
| IO-M21 discarded actual transition traces | `bounded-lifecycle-traces-v2` retains actual identity-bound events as the model executes each action and ownership release. | All 20 legal schedules, independent causal/outcome checks, event-derived facts and totals; counter-preserving trace controls. Historical v1 retains summary-only scope. |
| Historical producer contracts were incomplete | Exact audited driver/helper identities, commands, timeouts, compiler/OS/SDK probes, environments and instrumentation scope. | Positive historical timeout/alias representations remain accepted; unknown contracts require audit. No unrecorded inherited environment is reconstructed. |

All IO-ED01–IO-ED12 and IO-EI01–IO-EI16 remain proposed pending IO.2a.
Sections 9–11 preserve the original decisions, invariant, risk and consumer-gate
ledgers. IO.2a remains reconciliation; IO.2b remains implementation planning.
NET.1 and FS.1a remain independently executable tracks.

## Reproduced false passes

[Baseline reproduction](baseline_reproduction.py) ran against the exact starting
revision in a detached worktree. [Run 47960802656](https://github.com/RecastIR/forge/actions/runs/47960802656)
reproduced all eight historical receipts, the original 184 controls/seven
variations, and unchanged source applicability for the original five profiles.

The [retained mutation report](validation/baseline-false-passes.json) records
**18 false passes**: changed raw or normalized failed observations, coordinated
closure 109→995, raw digest contradiction, invalid native host/architecture,
unrelated build/execution targets, contradictory command success, wrong stage
and failure reason, changed command timeout, false-like timeout fields, negative
elapsed time, broader instrumentation, unsupported build override and wrong
receipt scope. The uncoordinated failure promotion was already rejected by the
original ledger-status check. Every mutated receipt digest was recomputed; the
original files and ledger were untouched.

Independent review of the first implementation found five further concrete
false passes. [The isolated reproduction](followup_reproduction.py) at
`2c4bdda...` and [its report](validation/review-findings.json), executed in
[run 47962311822](https://github.com/RecastIR/forge/actions/runs/47962311822),
reproduced renamed coordinated promotion to passed with closure 995, nonsense
model compiler output, coordinated compiler-executable substitution, and
unrelated Darwin SDK/OS probe text. The reserved original predicate is now
failure-only regardless of mutable labels, and audited compiler/OS profiles
reject those observations. Corresponding controls reach their intended layers.

These are validator experiments, not additional native coverage.

## Synchronous memory and FS.1 handoff

Each deferred read destination, input snapshot/chunk, transfer count, status and
metadata output needs either verified whole-call stability or MEM identity-bound
access to its originally admitted allocation/view/backing incarnation. A
RUNNING process, resource pin or fresh numeric-address check is insufficient.

Mapping and content stability are separate. A retained allocation can still
have concurrently modified contents. Write snapshot timing and later chunks
require an explicit content policy. Direct native access needs MEM authority
for its actual duration and extent; stack operands keep invocation/stack and
access-safety restrictions. Overlapping outputs require a defined API order or
pre-effect rejection. Late publication failure preserves native progress and
committed effects; it never authorizes replay or retargeting.

FS.1 already states the shared original-binding prerequisite. Its first slice
selects bounded staging and excludes concurrent content changes, including by
the embedder. IO.1b's broader direct-access or snapshot policies need separate
qualification. IO.2a must settle actual exclusion/capability admission,
input/output ordering and alias policy, cursor/lock authority and retirement
failure behavior. The [reconciliation tables](../guest-io-execution-architecture.md#fs1-synchronous-handoff-reconciliation)
map those choices to existing first-consumer gates. FS.1 artifacts were not edited.
No asynchronous subsystem is required for initial synchronous filesystem support.

## Historical failure and producer qualification

[historical-contracts.md](historical-contracts.md) documents all six stage
categories and their available/unavailable evidence. Only the retained Windows
semantic-failure contract is currently admitted. Other source, host/toolchain,
compile, execute/timeout and decode/structure failure contracts are rejected as
unsupported/incomplete until audited. The historical driver left its stage as
`execute` during decoding; no new metadata is manufactured to disambiguate it.

The original closure capture compiled and executed successfully. Its raw rows
and exact typed normalized observations show explicit cancellation 995 and
last-server-handle closure 109 under its qualified Windows configuration.
The exact audited original predicate, retained as
[historical_windows_v1.py](historical_windows_v1.py), expects 995 for closure and
must reject for `ValueError: IO-O06.packet_error: semantic mismatch`.
The receipt remains failed. A separately pinned corrected predicate validates
all nine observed rows but cannot change the experiment's original result.
The later successful Windows capture remains a separate observation; no general
Windows closure rule is inferred.

The driver and helper contracts bind independently of fixture/predicate hashes.
Each reached command must match ordered argv, paths, cwd, exact 60-second timeout,
allowed integer exit, typed stdout/stderr, finite nonnegative duration and its
configured environment overrides. Completed commands can omit `timed_out` or
record boolean false; zero, strings and null fail. Instrumentation matches the
exact original declaration and source unit. Compiler/OS/SDK identities are
bounded to audited retained and new hosted profiles.

## Lifecycle traces and controls

Both final model profiles contain all 21 scenario families. Each of 20 IO-M21
schedules retains 22 actual bound events: preparation/admission/submission/call
return, C/T/P/D/X attempts and decisions, native cleanup, resource cleanup and
destruction, native-buffer destruction, notification settlement and final
operation settlement/destruction. Events are emitted by the state methods and
owners as transitions execute. They are not reconstructed from the declared
schedule or counters.

The independent predicate derives all 20 legal permutations under selected
`T < P < D`, verifies actual actions and typed identities, checks permitted
causality and independently expected outcomes, then derives counts from traces.
The preserved totals per capture are:

| Observation | Total |
| --- | ---: |
| Schedules | 20 |
| Native cleanups / settlements / resource destructions | 20 each |
| Committed effect units | 80 |
| Accepted / rejected publications | 10 / 10 |
| Delivered / suppressed notifications | 5 / 15 |
| Accepted cancellation requests | 5 |
| Destruction violations | 0 |

Each v2 capture rejects 33 model semantic controls, including all IO-EN10–IO-EN17
classes. The original 17 controls remain; M08/M09 add scalar-binding and revoked
authority controls, and 14 controls challenge actual traces, identities, ownership,
inventory or version admission. M07 and deliberate M18 retain their distinct
safe/unsafe numeric-address publication observations.

The complete twelve-receipt historical run rejects 566 control instances and
accepts 35 positive variations; 43 controls exercise the failed Windows record.
Full-record mutations preserve coordinated raw/normalized agreement where
appropriate, recompute raw and enclosing digests, and require the intended
validation layer. [historical.json](validation/historical.json) records every
reason. IO-EN24 explicitly exercises the audited contract selector in isolation,
rather than counting a preceding source-digest mismatch as selector coverage.
Positive variations include omitted/false timeout fields, audited Debian
compiler aliases and the existing native characterizations.

## Captures and provenance preservation

| Evidence | Producer / hosted result |
| --- | --- |
| Initial v2 normal and ASan/UBSan | `2c4bdda...`; model jobs passed in [run 47961609125](https://github.com/RecastIR/forge/actions/runs/47961609125). The separate formatter job found serializer line wrapping; the complete run is not claimed successful. |
| Final formatted v2 normal and ASan/UBSan | `ced36e5...`; both capture/control jobs and formatter passed in [run 47962311822](https://github.com/RecastIR/forge/actions/runs/47962311822). |
| All registered receipts and preservation | `32a2f08...`; [run 47964431466](https://github.com/RecastIR/forge/actions/runs/47964431466) passed historical validation, current source applicability, fresh restoration, formatting, all 21 shared evidence tests without skips and runtime-only tests. |

All 12 receipts have distinct ledger entries; all eight original entries and
receipt bytes are unchanged. The original failed receipt retains its identity.
The initial new trace pair remains historical evidence after the formatter-only
fixture change; the final pair supplies current unchanged applicability.

The local producer bundle remains 83,424 bytes with SHA-256
`61dea2dbc4072ba5bb7908cf443f3e10eb31e5979b4a2f41fe6cce44e81145f4`.
A new bare history repository first lacked local producer
`24d45a344e4a854b9370bf47aac42720afa3ce8e`. Bundle import restored it, its tree
matched published producer `cd499a625...`, all 35 inventoried objects matched
their types, sizes and content identities, and all 12 historical receipts
validated using that fresh history. All 36 original production-audit identities
were rechecked at the unchanged baseline.
[preservation.json](validation/preservation.json) records the result.

The initial and final hosted model event commits
`7ac242212ae3d159646d8580c6880d23efb2a188` and
`84e248ca15d6d6cd407cce9a7c92bb65c22a3cc5` are retained as ancestors.
Ledger entries bind actual producer, run/attempt/job/artifact, event and workflow
bytes. New receipt bytes were recovered from exact chunked job output and their
SHA-256 values matched the producer's file digests; artifact metadata is recorded
separately. This consistency is not independent execution authentication.

**Native recapture: unnecessary.** Windows/Darwin fixtures, capture driver and
native source scopes did not change. No native producer defect was found.

## Repository checks and final gate

Executed at the complete no-skip checkpoint `32a2f08...` in
[run 47964431466](https://github.com/RecastIR/forge/actions/runs/47964431466):

- Full historical check with `--require-profiles --require-model-traces --self-check`: passed.
- Applicability at checked HEAD with both required-profile flags: passed.
- Fresh archive restoration, original bytes/ledger and source-audit checks: passed.
- All three standalone specimens: clang-format 23.1.5 passed.
- Python AST and JSON parsing, `git diff --check`: passed.
- Runtime-only Debug configure/build and all 4 CTests: passed.
- Shared evidence tests: all 21 passed, zero skips. The initial checkpoint ran
  8 mechanism tests and skipped 13 unrelated RTP tests because their producer
  history was absent. Fetching the six recorded revisions allowed the complete
  suite to execute. [shared-tests.json](validation/shared-tests.json) records
  the complete result.

A post-main-integration attempt failed only because its whitespace comparison
still used the older base and included already-merged FS raw logs. The comparison
was corrected to the integrated PR base; no FS evidence was changed. The complete
no-skip run above passed all checks.

The final research diff removes temporary active workflow wiring while retaining
[model-ci.yml](model-ci.yml) and [validation-ci.yml](validation-ci.yml).
The validation workflow records the actual checked branch revision, allowing
an explicit rerun to validate the exact final head after temporary wiring is
removed. Its event/source revision and actual checked revision remain distinct.

Ordinary repository formatter/lint/build/differential and regression-gate results
come from the final head's Forge CI run. The [PR completion record](https://github.com/RecastIR/forge/pull/64)
identifies that exact head and run, including any failed or unrun stage. Earlier
successful gates are not substituted. Leave the PR unmerged.

## Memory and resource safety

The model's World/Record outlive Resource, Operation, Backing and NativeBuffer
owners. Operations retain original resource/backing borrows until their modeled
native/publication obligations settle. New identity labels are copied values;
they add no authority or storage retention. Actual destructor events and weak
expiration remain independently checked. Cleanup is once-only and independent
of guest notification delivery; rejected publication preserves native effects.

ASan/UBSan instrument and exercise only standalone lifecycle.cpp and the retained
Darwin specimen profiles. Windows is unsanitized. Leak detection is disabled;
no race-detector, Forge, system-library or kernel instrumentation is claimed.
Logical memory controls do not establish MEM capability correctness, actual
whole-call exclusion, production synchronization, EXEC callback admission,
deadlock freedom, fairness or bounded native drain. Publication-before-notification
remains this model's selected policy, not a universal guest notification rule.

## Applicability and remaining obligations

| Evidence family | Historical integrity | Current source applicability |
| --- | --- | --- |
| Original Windows/Darwin passing profiles | Valid | Unchanged |
| Original Windows closure experiment | Valid failed record | Never counted as successful qualification |
| Original v1 model profiles, published and archived | Valid at summary-only scope | Changed lifecycle.cpp and model_semantics.py |
| Initial v2 model pair | Valid actual-transition scope | Changed lifecycle.cpp formatting |
| Final formatted v2 model pair | Valid actual-transition scope | Unchanged |

Source applicability compares recorded source identity; it does not reconstruct
unrecorded environment state or prove production API correctness. All named
consumer gates remain open as stated in the architecture, including MEM/EXEC/
CONC composition, resource-family cancellation/closure, notification routing,
bounded retention and public terminal cleanup guarantees.
