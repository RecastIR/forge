# A1.EXEC.1 — reconciliation with merged A1.CPU.2

The eight merge conflicts between EXEC head
`a0d7607411b1f438874011faa9c2bb638a9f17e7` and main
`4f6690db7b742966c0aa8b4ab2b79e0f8349161c` are resolved. Main contains merged PR #107
and its qualified five CPU2 forms. This is an integration candidate, not a new
native qualification result. Publication uses `[skip ci]`; no hosted allocation,
retry, merge of PR #106 or A1.2 execution is authorized by this reconciliation.
The exact integration implementation is merge commit
`978695b8a2eb50f0e1d2e79f16d8a76666d33ed4` (tree
`48ec78c644a5a3a7db5f7b9be79513597a29548a`). Later evidence-only publication does
not replace that tested producer.

## Resolution and retained identities

- CI retains the workspace capture/upload/download and all five CPU2 Windows
  captures, both managed receipts, every original negative/control stage, all 24
  mandatory instruction/observation selections, and the original runner budgets.
- The existing Windows reference adapter accepts CPU2's fixture selector and
  EXEC's explicit workspace options. One shared coverage helper checks producer,
  artifact, process and same-PE association; the original report keys remain.
- Case/coverage registries retain both additions: 100 catalog cases and 164
  required native configuration cells. CMake retains both harness/fixture/test
  registrations and both analysis-owner entries.
- Production compiler/runtime files exactly match accepted main. The workspace
  implementation, frozen zlib PEs, corpus and driver are unchanged. CPU2's source
  is consumed through its accepted main merge, not an unmerged branch.

All **353** main contract objects and **333** EXEC contract objects are retained
unchanged: **372 distinct objects**. Main's active form associations and required
form digests remain selected. The 19 `.a1exec1.v1` entries remain immutable inactive
historical entries. Both parents' historical transitions and complete hosted
records remain present. CPU2's original and follow-up successor inventories are
unchanged; EXEC's three failed allocations and rerun-preflight record are unchanged.

## Qualification reassessment remains blocked

The combined shared files change the source bindings of **29 active observation
contracts**. Current main's frozen hashes must not be rewritten to make these
observations appear current. Existing validators correctly report stale evidence.
This is an observer-applicability finding, not an instruction correctness finding.

The [exact review proposal](main-reconciliation-proposal.json) identifies 29
`.a1exec1.v2` successors and 29 dependent form-digest transitions, with the main
and historical EXEC predecessor identities and every old/new source hash. It is
losslessly reconstructible from the retained contracts. Only identity and scoped
source hashes would change; manifests, case definitions, inputs, observations,
semantic obligations, comparison policies and reference requirements remain intact.
The proposal also preserves EXEC's workspace dependency scope for CPU2 cases.

**The proposal is not installed or approved.** No contract source hash or successor
object has been regenerated in the active registries. Activating the proposal
requires explicit authorization under the prior no-regeneration constraint,
followed by applicable validation on that exact candidate. The source changes also
require a newly authorized ordinary qualification of the integrated revision.
Workflow `48826002312` tests the old producer and cannot qualify this merge by a
failed-job rerun; its conditional authorization has not been consumed or expanded.

## Local validation

The reduced Linux core build and static observer build passed against LLVM 23.1.5.
The focused runtime, memory-operand, checked lowering, workspace, lifecycle,
fixture and style CTests passed **16/16**, including required fixture setup.

Fifteen of seventeen existing Python regression groups passed. The remaining two
groups retain **13 failures** caused by stale observer bindings: nine in
`test_coverage.py` (58 tests) and four in `test_qualification_evidence.py` (66 tests).
Their synthetic success controls expect current reviewed bindings and therefore
cannot pass before successor activation. No assertion, validator, failure status
or observation contract was weakened to conceal this prerequisite.

The passing groups include both native Windows reference adapters (nine scalar
tests and two workspace tests), twelve workspace observation controls, the new
operand observations, 111 managed qualification controls and sixteen dependency
controls. Eight optional capture-replay checks in `test_memory_event_reference.py`
were skipped because no `--capture` was supplied; they are not counted as evidence.

Structural qualification validation against exact current main passed. Formatting
passed. Full `make lint` remains unavailable with the reduced CLI-disabled compile
database: it rejects missing CLI/full-build helper entries, as in the original
local record. The passing style CTest does not substitute for that lint gate.
Hosted macOS/Windows execution and new sanitizer execution were not performed.

The unchanged local workspace procedure then ran from the clean merge commit:

```sh
python3 -B docs/research/application-workloads/a1-exec1/local.py \
  --llvm /workspace/toolchains/LLVM-23.1.5-Linux-X64/bin \
  --core build/tmp/core-dev \
  --output /workspace/a1exec1-main-reconciliation/workspace-linux
```

All eight supplemental Linux products passed: Debug/Release, preferred/rebased
image, baseline/O2. Their 32 invocations retained exact input/readback, independent
full-width returns and stored values, guards/payload/reserved bytes, repeated-call
visibility, and successful process retirement. All 32 adverse-control processes
passed, including terminal-trap handling. LLVM verification and ARM64 object
realization passed; ARM64 execution was not performed. The graph check confirmed
that this fixture still uses none of the five CPU2 forms.

The [retained validation record](evidence/main-reconciliation.json) identifies
all commands, failures, source hashes, focused tests, resources and **70 unchanged
historical files** from both tasks. The [complete local receipt archive](evidence/main-reconciliation-receipts.tar.xz)
and [per-file inventory](evidence/main-reconciliation-archive.json) retain all eight
native products, raw streams, lifecycle records, generated IR/objects, test logs
and validation outputs. The workflow parses without duplicate keys/step IDs and
retains all 16 jobs and their runner/dependency/timeout/concurrency assignments.

## Memory and Resource Safety

No new runtime API, mapping, writable-backing claim, activation or process owner is
introduced. Both reference paths keep the existing Windows Job lifecycle, exact
streams, independent returned/stored fields, same-PE checks and explicit retirement
requirements. Runtime/core and observer builds here are not sanitizer-instrumented;
prebuilt LLVM and generated guest objects are not claimed as instrumented.
Historical process and resource outcomes remain attributable to their original
attempts. Hosted resource consumption for this reconciliation is zero. The measured
workspace check took 4.562 seconds wall, 2.955 child-user seconds, 1.095 child-system
seconds and 57,856 KiB peak child RSS. Build concurrency was two; total development
CPU and monetary cost were not measured.
