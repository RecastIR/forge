# CPU.3f validation and preservation

These records distinguish the measured CPU.3e.1 baseline, the preliminary
CPU.3f branch, and accepted main after concurrent tracks merged. A passing
Python or historical replay test does not provide missing native execution.

## Final broader validation at the published source

[`published-suites.json`](published-suites.json) records a separate full rerun
at **`7d570cc8ff4820cad84413bd92d5d81d9e3a1acd`: 680 tests across 19 suites,
all passing with zero skips**. The tested sources match that published commit
and remained unchanged throughout. Each command has a distinct `published-*`
log. The existing coverage suite contains 54 tests after accepted main's
changes, one more than the earlier matrix below; all other suite counts remain
the same.

The final rerun also completed original CPU.3a historical replay and a fresh
managed reference capture containing 17 ordinary observations and five
executed mutation controls. The latter's full recoverable payload is
[`published-fresh-managed-reference.json.gz`](published-fresh-managed-reference.json.gz).
These runs use pinned Unicorn 2.1.4 and LLVM 23.1.5 on the recorded Linux host.
The 76 accounting tests took 6.347 seconds and the 16 managed dependency tests
took 4.381 seconds. Durations are validation costs during concurrent artifact
retention/documentation work; they are not isolated benchmark samples. The
earlier logs, source snapshots and failures below remain unchanged.

## Existing suite validation before the main reconciliation

[`existing-suites.json`](existing-suites.json) records **679 tests across 19
suites, all passing with zero skips**, plus a fresh managed reference capture
and full original CPU.3a historical replay. The observed HEAD was
`baf6c2155cc6aba3884e94e3ed8194efa8ce0c76`; actual dirty source identities and
working-tree state are retained, and every tested source snapshot was unchanged
during the run. This is the preliminary 143-contract branch, not final-main
qualification. Commands, exit codes, times, source/tool identities and complete
logs are retained individually.

The host was Linux x86-64, Python 3.12.16, pinned Unicorn 2.1.4 and LLVM
23.1.5. The installed LLVM optimizer and reader enabled the actual optional
execution controls. The fresh managed reference reused the two original
CPU.3e.1 PE fixtures from its retained archive and produced 17 ordinary
reference observations and five executed mutation controls. Its complete
recoverable payload is [`fresh-managed-reference.json.gz`](fresh-managed-reference.json.gz).
Its uncompressed SHA-256 and compressed identity are recorded in the suite
report. It is reference evidence, not a native target qualification receipt.

| Suite | Tests | Result |
| --- | ---: | --- |
| Qualification accounting | 76 | Passed |
| Bounded accounting scalability controls | 10 | Passed |
| Qualification evidence adapters | 65 | Passed |
| Managed-memory qualification | 110 | Passed |
| Managed source dependencies | 16 | Passed after the integration correction below |
| Managed recorder | 21 | Passed |
| Baseline/O2 managed variants | 9 | Passed, including actual LLVM optimizer failure retention |
| Memory-event independent reference | 34 | Passed with a fresh capture; zero optional skips |
| Architectural observations | 5 | Passed |
| Sequence observations | 9 | Passed |
| Fresh-instance Unicorn reference | 16 | Passed |
| Independent reference producer/contract controls | 124 | Passed |
| Original CPU.3a evidence validation | 27 | Passed |
| Shared historical source reader/replay | 28 | Passed |
| Manifest validation | 6 | Passed |
| Fixture shape | 31 | Passed |
| Coverage owner | 53 | Passed |
| Reference runner | 30 | Passed |
| CPU.3d IR/producer contracts | 9 | Passed |

The first managed-dependency run found a test-integration defect: the existing
test hardcoded active managed v4 after the branch introduced draft v5
successors. All 15 affected historical subtests failed; the full initial log is
preserved as [`managed-dependencies-initial.log.gz`](managed-dependencies-initial.log.gz).
The correction pinned immutable v4 hashes and selected the active successor by
case. All 16 tests then passed. Accepted main independently supplied that
correction, and the final merge takes its exact test contents. No test was
deleted and no semantic expectation was weakened.

## Reconciliation with accepted main

Main advanced to `b06c66cd9e666cdee283a2a3d5b68b6f16344db0` through CONC.2a
PR #87, MEM.2b.1 PR #82 and REC.1a PR #89. Its accepted registry contains 156
retained contracts. CPU.3f preserves those bodies and transitions and adds five
managed v6 successors for the two changed accounting owners. The final
inventory contains **26 claims, 139 obligations, 161 retained contracts,
18 active contracts and 18 named hosted requirements**.

[`main-reconciliation.json`](main-reconciliation.json) records the exact
accepted and new observer identities. It also records focused checks of the
resolved merge: structural validation against exact accepted main passed with
zero validation failures; the 76 accounting tests and 16 managed dependency
tests passed with zero skips. Their unprofiled test durations were 6.227 and
4.369 seconds. These are validation costs under concurrent work, not a new
comparable performance series. The complete structural report is retained as
[`main-structural-report.json.gz`](main-structural-report.json.gz), including its
recoverable underlying evidence and unresolved requirements.

The original performance measurements and the preliminary
`accounting/final-structural-report.json.gz` remain attached to their original
source and 138/143-contract inventories. They have not been relabeled as
measurements of the reconciled tree. Preliminary branch v5 identities do not
replace accepted main's different v5 contracts.

The resolved implementation was published as
`7d570cc8ff4820cad84413bd92d5d81d9e3a1acd`. Its complete tree is identical to
local merge `e8e8de8b5e6a5bb5fb8dc9fed958e8ae499ee25a`; the exact tree identity
is retained in the reconciliation and preservation reports. Focused validation
ran on the resolved merge before publication, and the tested source hashes are
present in that published tree. The 679-test premerge run keeps its distinct
original revision and dirty snapshot; whole-tree equality is not asserted for
that earlier run.

## Historical and production preservation

[`preservation.json`](preservation.json) records an independent comparison with
accepted main and a fresh replay of the original CPU.3e retained archive:

- All 156 accepted contract bodies, including the original 138, and every
  accepted transition remain intact. The five changed form projections change
  only their selected successor identities; obligations and case relationships
  remain unchanged.
- All 18 named hosted requirements, all 16 hosted job identities and their
  allocation definitions, fresh CPU.3c v3 requirements, managed hosted
  requirements and the existing differential CTest definition remain intact.
- Production compiler, runtime, CLI, CMake and fixture files have no CPU.3f
  difference relative to accepted main. Accepted changes from the other tracks
  remain present.
- 115 original research files, totaling 17,748,044 bytes, are unchanged from
  the CPU.3e.1 implementation baseline. The separately identified future
  CPU.3d probe-build helper adds already accepted HOST.1 link components; no
  historical capture is rewritten.
- The original CPU.3e archive has its original lossless ZIP identity and all
  1,071 payload files, including the receipt. Existing owner replay retains
  **34/38 baseline matches and 38/38 O2 matches**, including the original four
  zero-count REP `guard 3` failures. Expected results, original IR, fixed-choice
  diagnostics and every prior outcome remain unchanged.

The original managed capture is still historical v1 evidence. Its weaker
stage-binding facts remain explicitly unavailable, its source applicability at
its producer remains unchanged, and applicability at accepted main is changed.
No fixed-choice diagnostic result replaces the original four failures, and no
Darwin or LLVM defect is inferred from this supplemental Linux discrepancy.

## Limits

These checks do not execute native macOS ARM64 Dev/Sanitize or ordinary
Debug/Release qualification. They do not run a sanitizer-instrumented production
component, a new Windows/Wine campaign or combined hosted acceptance. Native
and hosted requirements therefore remain outstanding. Full campaign captures,
their independent execution/reduction controls, source applicability and
resource measurements are documented separately in the CPU.3f implementation
report. No new hosted job or additional macOS runner allocation is introduced.

Two verbatim historical validation logs use lossless `.log.gz` wrappers because their captured whitespace fails the repository whitespace gate. [log-retention.json](log-retention.json) records both original and compressed identities; decompress before reading their original text. No captured diagnostic bytes were edited.
