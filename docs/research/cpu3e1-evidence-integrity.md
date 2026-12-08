# CPU.3e.1 — Managed memory evidence integrity

## Baseline and scope

This correction continues reviewed PR #91 at
`bc5216cae6f6afcf9275e7eec6ee1a36d1332aea`. The branch integrated current main
`ceed7fee20c645d8aeece248975974538b4447d6` before implementation. The integration
tree was published as merge `b7d7f1df419007e71dcba120c72f6df3c8301b34`.
The merge preserved main's thirteen additional ordinary observer versions and
CPU.3e's five original managed versions: 51 retained observation-contract objects,
26 claims, 139 obligations and eighteen active named hosted selections.

The correction strengthens evidence validation within the existing
`guest_process` owner, reviewed observation contracts and qualification evaluator.
It does not change production instruction semantics, admission, the private
P0/P1/P2 observation boundaries, or the original experimental results.
The [CPU.3e implementation report](cpu3e-implementation.md),
[capability readiness audit](cpu3e-memory-fault-readiness.md),
[LLVM investigation](cpu3e-llvm-memory-semantics.md) and their retained captures
remain historical records under their original contracts.

Implementation and validation are in progress. The final validation record and
successor identities will be recorded after the scoped sources are frozen.

## Review findings and required relationships

| Finding | Required correction | Existing owner |
| --- | --- | --- |
| Stage-to-artifact binding | Capture actual inputs and outputs at stage boundaries; relate temporary execution paths to retained publications; validate every producer/consumer relationship | `memory_events.Recorder`, `test_process.py`, `qualification_evidence.py` |
| Reference dependency applicability | Bind the selected reference's actual helpers to committed producer sources and reviewed observation versions | `memory_event_reference.py`, managed source applicability, `qualification_observations.py` |
| Independent failure accounting | Retain each actual reference and baseline/O2 outcome, completed prefixes, precise failure stage and unattempted work | Existing reference capture, managed owner and qualification evaluator |

An intact file and a plausible command are insufficient evidence that the
command produced that file. The relationship must join the original linked PE,
any declared fixture transformation, translation-time bytes, selected entry and
image base, actual translation result, observer preparation, exact verification
and optimization inputs, selected variant object, linker inputs, executable and
actual invocation. Retained paths may differ from temporary execution paths;
the publication records connect their exact byte identities.

Independently produced baseline and O2 objects may have equal bytes. Qualification
must establish each actual production and execution relationship without
requiring artificial digest differences. Substitution controls must therefore
use otherwise valid artifacts with recomputed digests and still detect a
disagreement in those relationships.

## Bounded dependency reassessment

The selected independent reference has a small, explicit project dependency
chain. No repository-wide dependency discovery is required.

| Source | Role on the selected path |
| --- | --- |
| `tests/integration/memory_event_reference.py` | Reference case matrix, fresh engines, memory events, formulas and outcome validation |
| `tests/integration/unicorn_reference.py` | `ReferenceCode` extraction, register names, initial GPR value, page/completion constants and `ReferenceFailure` |
| `tests/integration/pe_layout.py` | PE optional header and section mapping for instruction/data selection; transformed crossing fixture layout |
| `tests/fixtures/provider_pair.py` | Existing `llvm-readobj` text parser and export-name/RVA conversion, selected through `read_exports` |
| `tests/fixtures/image.s`, `tests/fixtures/stack.s` | Original instruction bodies and data layout for the selected linked fixtures |
| `tests/integration/test_memory_event_reference.py` | Existing declared reference validation controls and source inventory |

`unicorn_reference.py` and `provider_pair.py` were already recorded inside the
original independent reference capture but were absent from the managed capture
scope and the five reviewed managed contracts. The reference test file was also
absent from the managed capture scope, although it was already in those reviewed
contracts. The strengthened capture scope includes the full declared reference
source set, and the successor contracts retain every prior scoped source.

The actual selected process-test module also initializes its unrelated R6008
constant during import. That imports `tests/differential/reference/amsg_exit.py`,
which imports `crt_streams.py`, which imports `lifecycle.py`, and reads
`tests/differential/fixtures/startup/amsg-exit/forge-stderr.json`. These four files
are included as **capture-startup applicability dependencies**. They add no CRT
observations to the memory families. Unused provider assembly, unrelated CRT
captures and other repository sources are outside this bounded scope.

Source consistency has two distinct checks. The recorded identities must match
the committed producer revision, and those applicable sources must remain
compatible with the reviewed observer and requested qualification revision.
Comparing only with current working-tree bytes cannot establish either a
historical producer identity or approval of changed observation semantics.
An omitted dependency is missing evidence, not proof that it was unchanged.

The focused dependency tests use real temporary Git repositories containing
copied project files and actual commits. They edit the reference helpers, verify
historical source bindings, test missing identities and exercise the existing
reassessment mechanism. A distinct revision that preserves all applicable
dependencies stays eligible; an unrelated file change does not invalidate the
observation merely because it is in the same repository.

## Reviewed contract succession

The five original `managed.*.v1` objects are retained unchanged. Each receives
an explicit `managed.*.v2` successor. Only the corresponding managed associations
move to the new versions. Existing definition, input, observation, comparison,
configuration and limitation scopes are preserved.

The existing baseline records the exact old/new observation IDs and canonical
digests, the reassessment reason, and the affected form-contract transitions.
This is an explicit request for maintainer review. Fresh matching execution or
recomputed current digests cannot independently approve an updated observer.
The original 51 merged objects remain available, and five managed successors
are added without deleting any ordinary observation history.

## Historical compatibility boundary

Original CPU.3a–CPU.3e reports, receipts and archives remain byte-for-byte
unchanged. The original managed v1 record has no complete set of the newly
required stage-boundary identities. Its readable historical result must retain
that limitation. It cannot be reconstructed into v2 evidence from the current
working tree, plausible command arguments, or retained file hashes alone.

Fresh hosted qualification requires the strengthened contract applicable to its
committed producer. A schema label supplied by a receipt cannot downgrade that
requirement. Historical interpretation and current qualification eligibility
remain separate, and supplemental Linux evidence remains ineligible for native
Darwin cells under either version.

The [original supplemental report](cpu3e-memory-events/report.json) records
**34/38 baseline matches and 38/38 O2 matches**. Four zero-count REP cases retain
ABI guard 3: ascending and descending specimens, each with and without private
observation. Original IR, Darwin/Linux objects, executions, first-divergence
evidence and fixed-choice diagnostic copies stay intact. The separate
[opaque-RDI investigation recommendation](cpu-opaque-rdi-investigation.md)
defines the follow-up without resolving it in this correction.

## Preserved qualification scope

| Family | Groups | Samples per variant |
| --- | ---: | ---: |
| Scalar faults | 2 | 7 |
| Exact width | 4 | 8 |
| Prior committed store | 2 | 10 |
| REP progress | 4 | 8 |
| Crossing rejection | 2 | 5 |
| **Total** | **14** | **38** |

The seventeen independent x86 reference cases and five executed reference
mutations remain selected. Successful crossing loads, crossing stores/RMW,
MEM.3 guard-growth retry, complete terminal register/flag state, general runtime
fault instruction attribution, restart and resumption remain outside the
qualified observations. A passing crossing-rejection case continues to establish
the existing rejection behavior only.

## Hosted status observed before the correction

The reviewed PR-head CI run was
[`48175751371`](https://github.com/RecastIR/forge/actions/runs/48175751371).
Its
[`windows-fixtures` job](https://github.com/RecastIR/forge/actions/runs/48175751371/job/147865195497)
reported `memory/overlap [release]` at 2026-12-08 22:25:57 UTC as
`Windows loader startup failure (0x0000054f)` with launcher status 1. The debug
overlap case passed. Reference collection continued and reported **185/186 Wine
references passed**, followed by job exit 1. This is a reference startup failure,
not an observed architectural guest fault or an established relationship to the
managed evidence correction.

The job retained
[`windows-diagnostics-a1`](https://github.com/RecastIR/forge/actions/runs/48175751371/artifacts/16225610209),
18,482,019 bytes, with uploaded ZIP SHA256
`c0ed2f0d5b66919bbbbedfa59b9d23bd8e59e0ec469c7cb8a8fc300132be2401`.
At inspection, `quality-linux`, the Windows dynamic-TLS/matherr/critical-section
jobs and the dynamic-TLS/critical-section Wine jobs had passed; the three macOS
allocations were queued. These are observations of that run, not final native
qualification results.

Native Dev/Sanitize execution, ordinary Debug/Release/Wine qualification, fresh
CPU.3c v3 captures and combined hosted acceptance remain separately required.
The existing jobs, allocations and named requirements are preserved. Publication
of this focused correction does not wait for the unrelated Wine loader blocker.

## Validation record

Validation is pending completion of the strengthened producer and adapters.
Required checks include real-source reassessment, digest-consistent artifact
substitution, reference failure preservation, baseline/O2 isolation, existing
owner/adapter/accounting controls, baseline transitions, historical replay and
byte preservation, formatting and `git diff --check`. Results will be recorded
with actual commands after the implementation is frozen.
