# CPU.3e.1 — Managed memory evidence integrity

## Result and source identities

CPU.3e.1 corrects the three review findings on PR #91: incomplete stage/artifact
binding, incomplete reference dependency applicability, and loss of independent
failure outcomes. It preserves the existing `guest_process` owner, the five
observation families, the qualification evaluator, P0/P1/P2 boundaries and the
original experimental results. No instruction semantics or admission changes
are introduced by this correction.

The reviewed CPU.3e head was `bc5216cae6f6afcf9275e7eec6ee1a36d1332aea`.
The earlier correction integrated main `ceed7fee20c645d8aeece248975974538b4447d6`
and published the first strengthened producer as
`ef713e1cfbe7e7e7955c39bf49c854380b83bac1`.

Final review also integrates accepted HOST.1 main
`bcf919aa1ada8b0bf2d7a351b4733ba2110ad061`. The completed source is published as
`d7a3210111ad47937a67504e2ee68472e9f31f3b`, tree
`1b2649d3ac5a52a1f0c6437d88a0b44d531b9b6d`.
The tested local merge `2181f5129dc4e49a10616432e7b5edbb9e84ec1a` has exactly that
same complete tree. The [retained source bundle](cpu3e1-memory-events/producer.bundle)
and [publication record](cpu3e1-memory-events/evidence-validation.json) preserve
both identities. The original test report is not relabeled as a different run.
New public reference captures were also executed from the published commit.

The [original implementation report](cpu3e-implementation.md),
[capability audit](cpu3e-memory-fault-readiness.md),
[LLVM investigation](cpu3e-llvm-memory-semantics.md) and original evidence remain
historical records under their producing contracts. This correction does not
establish native Darwin qualification.

## Complete stage and publication binding

The existing [recorder](../../tests/integration/memory_events.py) snapshots the
actual file inputs before and after each command and its resulting output
files. Input/output roles come from the actual command. It rejects stale output
destinations and retains started, unsuccessful, timed-out and unlaunched
operations with their real arguments, exit status, streams, duration and bounds.

The existing [evidence adapter](../../tests/differential/qualification_evidence.py)
validates these relationships:

| Boundary | Established relationship |
| --- | --- |
| Fixture selection | Original linked PE, declared crossing transform, exact selected bytes, actual translation path and translation-time input identity |
| Translation | Selected export/RVA, image base, execution profile and actual production IR from the translator's stdout |
| Observer preparation | Exact production IR to the declared existing P1/P2 observer transformation |
| Baseline verification | Exact baseline IR supplied to the verifier |
| Optimization | Actual baseline input to the produced O2 IR |
| Native object | Selected variant IR to its produced object |
| Native link | That object, the declared harness/runtime inputs and actual link command to the executable |
| Execution | Produced executable identity to the actual invocation and case matrix |
| Publication | Actual stage artifacts to their retained copies, allowing different execution/archive paths |

An intact file and plausible command arguments cannot independently establish a
producer/consumer relationship. Digest-consistent controls substitute genuine
retained PE, IR, object and executable bytes, then verify rejection at the
intended relationship. Synthetic control transcripts are explicitly test data,
not claims of fresh native execution. Independently produced identical baseline
and O2 object/executable bytes remain valid when their independent relationships
agree. No artificial requirement for different hashes was introduced.

## Independent failure accounting

The independent reference v2 format distinguishes completed matching execution,
semantic mismatch, execution failure, unavailable prerequisites, timeout and
not-attempted work. Checkpoints retain completed observations, actual available
failure state, diagnostics and unattempted cases. The validator derives the
aggregate from the outcomes; contradictory status fields cannot turn missing or
failed observations into success.

A semantic mismatch remains failed. Previously completed and subsequent safely
independent cases remain available. Actual fault identity, registers and memory
are retained when the failed reference operation established them; an exception
without such observations does not manufacture them. The existing engine and
hook cleanup remain in place between inputs.

Final independent review found and fixed two remaining collector defects:

- An exception with an empty message used an empty required case reason even
  though the structured failure already supplied a type-name fallback. The case
  now uses that existing structured diagnostic.
- A legitimate `OSError` without numeric errno caused the failure validator
  itself to interrupt collection. Missing errno is retained explicitly; invalid
  nonnumeric values are still rejected.

The public-capture regression injects these failures into the third attempt
while preceding and subsequent cases execute through fresh pinned Unicorn
engines. It checks all 22 original/mutation attempts, the completed prefix,
failed case, later outcomes, readable checkpoint and actual diagnostic fields.
Separate public CLI captures execute an actual prior-write semantic mutation and
preserve the resulting failed observation.

The managed caller has a distinct reference boundary. Reference failure does
not erase target outcomes, and target failure does not erase reference outcomes.
Neither side can fill required evidence missing from the other.

Baseline verification, generation, linking and execution now have their own
boundary before O2 optimization. O2 failure cannot be mislabeled as baseline
execution failure. A baseline-specific failure does not prevent an independent
O2 attempt. Shared translation failures leave both variants unattempted.
Publication/observer failures are captured inside the affected unittest subtest
before the subtest machinery can suppress the outer exception. The existing
qualification evaluator continues to derive failed or incomplete status.

## Bounded dependency applicability

The reference's explicit dependency scope includes `unicorn_reference.py`,
`provider_pair.py`, `pe_layout.py`, the selected fixture sources and its reference
validation controls. These cover extraction, export parsing, PE layout, initial
register values and completion boundaries. Every recorded identity is checked
against the committed producer source; matching current files alone is
insufficient historical evidence.

The process-test module also imports the existing fatal-CRT message helpers
before selecting this test. `amsg_exit.py`, `crt_streams.py`, `lifecycle.py` and
`forge-stderr.json` are retained as capture-startup applicability dependencies.
Their inclusion adds no CRT observations to the five memory families.

HOST.1 introduces four build recipes outside the separately bound compiler and
runtime trees. Current managed applicability now includes:

```text
cmake/native_target.cmake
cmake/native_target.h.in
cmake/runtime_target.cmake
cmake/native_archive.cmake
```

They affect native target identity, generated ABI declarations or runtime archive
production. The current receipt source inventory has **30 sources**. The
published pre-HOST.1 v2 inventory remains frozen at **26 sources** and is selected
only for its recognized producing-emitter identity. It remains readable without
inventing the four missing historical identities. Fresh hosted validation
requires the complete current inventory.

Real temporary Git repositories and committed source edits verify reassessment
for the reference helpers and all four native recipes. Fresh matching reference
execution, recomputed receipt digests, missing identities or current-file
agreement cannot approve an outdated observer. Unrelated source changes and
revisions preserving every applicable dependency remain eligible under the
existing rules.

The supplemental caller's LLVM link components were reconciled with HOST.1's
production core dependencies: IRReader and the AArch64 code-generation,
description and information components join the existing AsmParser dependency.
The pinned component inventory recognizes them. The local validation-only LLVM
installation lacks static libraries, so full link-flag expansion and a new
supplemental build were not completed or claimed.

## Reviewed observer succession and historical compatibility

All published `managed.*.v1` and `managed.*.v2` objects remain unchanged. Five
explicit v3 successors cover final failure handling, the complete dependency
scope and HOST.1 integration. The accepted ordinary HOST.1 observers and all
prior ordinary observer history are preserved.

The merged registry retains **94 observer objects**, **18 active contracts**,
**26 qualification claims** and **139 obligations**. Each active managed observer
has 38 explicitly scoped sources. Input matrices, expected behavior, observed
fields, comparison policies, configurations and architectural limitations remain
unchanged. Exact old/new contract digests and reassessment reasons are recorded
through the existing baseline transitions; they request maintainer review.
Fresh execution cannot independently approve changed observation semantics.

| Active successor | Canonical contract SHA256 |
| --- | --- |
| `managed.scalar-faults.v3` | `bcc75d786500e8c6e7fbf09e13ceddb0569c8d773480cc74db1cd9d53465df12` |
| `managed.exact-width.v3` | `fae133bf13ccb1810374464fc56ee81a64523ffbaf9c85d2e572e1afd65fe90e` |
| `managed.prior-store.v3` | `55436482ee69d1a63214c901e68313ed3e7cab9930ef91f36906de6f48f7381d` |
| `managed.rep-progress.v3` | `45fbdee792e3801e693471ab18b7794337757c0b9a45eed33cadfe0b7a1f58f8` |
| `managed.crossing-rejection.v3` | `2feef567e79e3a58d01015fd9cf462f6cdadbbeb6363cfa758669c40ace1d75a` |

Observer v3 IDs are independent of receipt schema versions. Current managed and
memory-reference receipts remain v2. CPU.3c's separate fresh execution schema
remains v3. A self-declared receipt schema cannot downgrade the source-bound
producer requirements. The existing Linux quality job fetches both published
historical producer commits so source-version controls remain usable after
squash merges; no CI job or runner allocation was added.

The historical CPU.3e v1 receipt is readable and explicitly reports that it lacks
the new stage/publication bindings. It is not upgraded retrospectively. Current
source applicability is changed, and supplemental Linux evidence cannot fill
native target cells under either format.

## Preserved experiment and qualification scope

| Family | Groups | Samples per configuration |
| --- | ---: | ---: |
| Scalar faults | 2 | 7 |
| Exact memory width | 4 | 8 |
| Prior committed store | 2 | 10 |
| REP progress | 4 | 8 |
| Crossing rejection | 2 | 5 |
| **Total** | **14** | **38** |

The seventeen independent original x86 reference cases and five executed
reference mutations remain selected. All eighteen named hosted requirements
remain. Successful crossing loads/stores/RMW, MEM.3 growth/retry, complete
terminal registers/flags, general runtime fault PC attribution, restart and
resumption remain outside the observation scope. Crossing rejection establishes
the current rejection behavior only.

The original supplemental result remains **34/38 baseline and 38/38 O2**.
Both REP directions, observed and public zero-count cases, ABI guard 3 outcomes,
production IR, Darwin/Linux objects, executions, first-divergence evidence and
fixed-choice diagnostic copies remain unchanged. The separate
[opaque incoming-RDI investigation](cpu-opaque-rdi-investigation.md) records the
follow-up. No LLVM defect or production Darwin defect is established here.

## Actual validation

[Validation records and reproduction](cpu3e1-memory-events/README.md) retain
commands, environments, streams, source publication and historical replay.
Pinned Unicorn 2.1.4 and LLVM 23.1.5 were used where execution was required.

| Suite | Passed |
| --- | ---: |
| Qualification accounting/transitions | 76 |
| Existing evidence adapters | 65 |
| Managed evidence, substitutions and historical scope | 105 |
| Committed dependencies and observer reassessment | 15 |
| Recorder and supplemental command retention | 21 |
| Variant/reference-caller failure isolation | 9 |
| Memory reference execution/replay/failure accounting | 34 |
| Architectural observations | 5 |
| Sequence observations | 9 |
| Sequence IR controls | 9 |
| Existing independent-reference controls | 124 |
| **Total, zero skips** | **472** |

Formatting, Python 3.9 grammar and `git diff --check` pass. Structural comparisons
pass against the reviewed head, original integration merge, both integrated main
revisions and the first published v2 producer. All eighteen active observer
contracts match their applicable source identities. Historical CPU evidence
accounting passes. Supplemental and missing-native named acceptance each return
2 as required.

The preservation audit compares **104 original research files, 16,475,776 bytes**
with the reviewed head, with no changes. This includes CPU.3a–CPU.3e captures,
reports, archives, research implementations and the qualification design/source
catalogue. The existing supplemental capture script is the explicitly excluded
changed source. The original archive's payload and producing source identities
are checked, and replay retains all four REP baseline mismatches.

New public reference captures from the published final source retain seventeen
original cases and five mutations. The normal capture passes; the declared
prior-write mutation exits 1 and remains failed with its preceding and subsequent
observations. No new complete target capture is presented as final native
qualification. Earlier temporary, unpublished validation material lost during an
environment replacement is not reconstructed or represented as retained evidence.

`make lint`, `make test CONFIG=Debug` and `make sanitize` stop before execution at
unprovisioned-preset checks on this Linux host. No sanitizer-instrumented Darwin
component was exercised. Native Dev/Sanitize, ordinary Debug/Release/Wine, fresh
CPU.3c v3 captures and combined hosted acceptance remain outstanding.

The original reviewed-head CI run `48175751371` reported the unrelated
`memory/overlap [release]` Wine loader startup failure (`0x0000054f`), with
185/186 Wine references passing. The subsequent pre-publication run for
`ef713e1`, `48186002561`, was observed queued. Neither observation is a native
qualification result. Publication does not wait for that hosted bottleneck and
does not weaken reference requirements.

## Memory and resource safety

The existing process remains the guest-memory and invocation owner. P1/P2 keep
their bounded original borrows. Evidence snapshots own copied path/content and
diagnostic data; they introduce no runtime owner or public architectural state.
Reference inputs use fresh engines and existing hook teardown. Isolation,
cleanup, failure-prefix, timeout and interruption controls pass. No local
sanitizer-instrumented Darwin execution is claimed.
