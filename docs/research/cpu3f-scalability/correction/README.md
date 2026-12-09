# CPU.3f.1 — Campaign independence and exact reference provenance

Both CPU.3f review findings are corrected. Backend-specific preparation failures
preserve independent execution, and the native reference reader binds the
inspected object to the actual linked executable. The existing experimental
campaign still contributes **no qualified cells**. Native macOS and combined
hosted acceptance remain outstanding.

## Baseline and closure

The reviewed head was `99d28e6b99158b9f6bb2b03a561e2728364f893b`. After fetching
main, merging `b06c66cd9e666cdee283a2a3d5b68b6f16344db0` reported already up to
date: that accepted main was already contained in the reviewed head. This is
the exact integrated implementation baseline; accepted MEM, CONC and REC work
was not reverted. The final correction source is
`d67642a08fc96f41e4bb03271de1d2c29aa19029`, following implementation commit
`1ec78aa99656630d61159f7a39e56b2a10a6273f`. Later publication changes contain
documentation and retained evidence.

The capture commits are retained in the correction source bundle. Authenticated
API publication preserves the reviewed file tree with a separate publication
commit identity; capture records are never relabeled to that identity. A fresh
checkout that lacks the capture commits must import the bundles before replay,
including before merge.

| Review finding | Resolution | Evidence | Status |
| --- | --- | --- | --- |
| Independent campaign preparation and incomplete replay | Separate common specimens, Unicorn, GNU harness/templates/links, target setup, admission and baseline/O2 preparation. Validate retained failed prefixes and completed observations independently. | Four public smoke captures; 14 preparation controls; 24 incomplete-replay controls; raw unsuccessful GNU compiler invocation. | Resolved locally; native qualification remains incomplete. |
| Exact native reference object provenance | Bind declared source/template, assembler output, extraction input, symbol input and extent, PE body, bridge/harness/link, executable and actual batches. | 36 evidence controls using original artifacts, including equivalent-outcome cross-template substitutions and independently rebuilt equivalent artifacts; all original archive tiers replay. | Resolved locally; no qualification expansion. |

## Preparation and replay behavior

The producer keeps its existing explicit loops and existing `memory_events.Recorder`.
The fixed `preparations` records describe their attempted prefixes and actual
dependencies; they do not schedule work. There is no new orchestration service,
provenance framework, registry, evaluator or persistent cache.

| Boundary | Executions depending on it |
| --- | --- |
| Committed generator/formulas and valid ordered inputs | All applicable configurations |
| A prepared and inspected PE template | Only cases consuming that template |
| Compatible Unicorn 2.1.4 | Unicorn observations and the existing mutation/reduction control |
| GNU reference harness | GNU native references |
| GNU assembly, text extraction and symbol inspection for one template | GNU references using that template |
| Reference bridge and link for one case | That native reference executable |
| Validated production probe/build and target harness | Forge target execution |
| Successful production admission for one case | Its baseline and O2 variants |
| Baseline verifier or exact O2 pipeline, variant code generation and link | The corresponding target variant |

Unicorn import/version checking no longer runs inside common source identity
capture. Missing and incompatible installations retain distinct outcomes; the
2.1.4 pin is unchanged. GNU harness compilation and each template preparation
have their own boundaries. A malformed PE or native symbol response fails its
dependent template without preventing another template from executing.

Target preparation still calls the existing CPU.3d producer validator and
inspection pipeline. The selected probe/build-record paths and any available
candidate record are retained before validation. Rejection never creates a
successful `producer_build`. Baseline and O2 remain separate and keep the exact
`verify,default<O2>,verify` optimizer pipeline, actual tool identities and
bounded subprocess execution.

Each preparation records its status, actual stage labels, unattempted suffix,
blocking prerequisites and, when unsuccessful, reason, error type and failure
stage. Existing raw receipts retain argv, input/output identities, start/timeout
state, exit status and stdout/stderr. Partial outputs remain evidence of an
unsuccessful attempt. An optional reference checkpoint failure is recorded and
does not prevent independent target work.

Replay now distinguishes evidence integrity, observed semantic disagreement,
execution completeness, aggregate supplemental success and qualification
eligibility. A missing backend can leave a valid incomplete capture. A complete
semantic mismatch remains valid evidence of disagreement. Neither grants
aggregate success. Native macOS cells remain unavailable even in the successful
Linux supplemental control.

Unsuccessful status does not skip validation. The reader checks exact stage
prefixes, failure/timeout/launch consistency, tool preparation, command arguments,
source/artifact relationships and prerequisite ordering. A completed admission,
verified IR or inspected native object remains subject to its checks after a
later stage fails. Completed target observations still require successful actual
producer provenance; unavailable targets require no invented downstream IR or
objects. A real unavailable executable launch retains its failure and zero
observations, while other completed specimens remain accountable.

## Exact native reference relationship

Each of the three sequence templates binds through the same existing recorder:

1. The reviewed or generated assembly source equals its declared template.
2. The actual GNU assembler command produces the recorded reference object.
3. Text extraction and symbol inspection consume that exact object identity.
4. The existing CPU.3c text/symbol verifier checks offsets, extents, section
   contents and all selected PE instruction bodies.
5. The link consumes that verified object, the case's expected SysV/Win64 bridge
   and the harness object produced by its actual compilation command.
6. Every native batch invokes the link's executable path and records its content
   identity before and after execution, with explicit treatment of launch failure.

Recorded execution paths remain unchanged when captures move. Published payloads
are resolved beneath the extracted archive directory and compared with the
original producing-stage identities; an archive need not occupy its original
temporary path. Repository source identity takes precedence over a generated
artifact with the same basename.

The principal controls link template 0's valid object for template 1 and template
1's valid object for template 2. They retain valid artifacts, recompute affected
identities and preserve matching scalar outcomes. Replay rejects their inconsistent
template/object relationship. Additional controls substitute text, symbol-inspection
objects, offsets/extents, source, bridge and executable; an entire coherent
transplant from a different template still conflicts with the declared source.
Actual independently rebuilt byte-identical objects and executables are accepted
when all relationships are established. Binary inequality is never required.

## Actual corrective captures

All four public captures use the correction source above, seed `0x3f`, smoke
count 32 per specimen, the unchanged nine combinations and independent formulas.
The environment is Linux 6.18.64 x86-64/glibc 2.41, Python 3.12.16, LLVM 23.1.5,
GNU g++ 14.2/binutils 2.44 and pinned Unicorn 2.1.4 where applicable.
The official LLVM payload retains SHA-256
`c3107384835f788768f614db610e87fba7077f125ca950eb02a78bab0a308065`.

A fresh standalone Linux core/probe build passed in **49.637 s**, using two
build jobs. Its build source is the reviewed `99d28e6` revision. The existing
producer validator establishes that every compiled/build input is identical
at the correction source; the build is not relabeled as produced at `d67642a`.
Each applicable capture retains the original build record, configuration and logs.

| Public capture | Unicorn comparisons | GNU native comparisons | Forge baseline comparisons | Forge O2 comparisons | Capture / public replay exit | Replay integrity |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| `complete` | 288 | 288 | 288 | 288 | 0 / 0 | Valid; supplemental complete |
| `no-producer` | 288 | 288 | 0 | 0 | 1 / 1 | Valid; incomplete |
| `no-unicorn` | 0 | 288 | 288 | 288 | 1 / 1 | Valid; incomplete |
| `no-as` | 288 | 0 | 288 | 288 | 1 / 1 | Valid; incomplete |

The `no-as` control uses a PATH containing the real GNU compiler, linker,
inspection tools and Git, with no GNU assembler. The real harness compilation
returns exit 1 and reports that it cannot execute `as` (`posix_spawnp: No such
file or directory`). The separate assembler-version attempt records its actual
launch failure. No fake executable or successful producer receipt supplies
these results. The default Python environment in `no-unicorn` genuinely lacks
the package; the other captures explicitly select the isolated pinned installation.

The [invocation record](validation/capture-validation.json) preserves actual argv,
selected environment, exit codes, elapsed times, source identities and public
replay reports. New [capture retention](capture-retention.json),
[lossless archive](captures.tar.xz) and [source bundle](producer.bundle) are
separate from the original CPU.3f archive and measurements.
The new archive preserves all 400 corrective files (4,675,302 raw payload bytes).

Hermetic controls cover incompatible Unicorn, invalid producer provenance,
compiler failure, missing assembler, baseline-only/O2-only failures, shared
specimen failure, reference mismatch and contradictory stage records. Successful
compiler fixtures used by those controls are explicitly test-only; they do not
publish fabricated production evidence. The incomplete-replay suite additionally
executes a real permission-denied launch in a temporary relocated copy, preserving
288 Unicorn and 256 native-reference observations from unaffected specimens.

## Historical compatibility and preservation

New producers write `forge.cpu3f-experiment.v2`. The existing v1 schema is accepted
only for original producer `7d570cc8ff4820cad84413bd92d5d81d9e3a1acd`, whose
recorded source identities must still resolve exactly. The correction explicitly
permits changes to the three reviewed campaign preparation/transport/reader files.
Generator, formulas, initialization, observation contracts and other source
dependencies retain their applicable checks. The reused CPU.3c stage verifier
is also checked against that original Git revision. A current producer cannot
request weaker validation by declaring the old schema.

All **504 original files**, their modes and path set, and **131,776,284 bytes**
of uncompressed payload match the original retention manifest. The original
archive, manifest, source bundle, mutation/reduction evidence, accounting data
and campaign measurements are unchanged. All four original tiers replay under
the strengthened reader, three times each:

| Original tier | Inputs | Retained completed comparisons |
| --- | ---: | ---: |
| Smoke | 288 | 1,152 |
| Boundary-focused | 2,162 | 8,648 |
| Extended mixed | 36,864 | 147,456 |
| Seeded randomized | 73,728 | 294,912 |
| Total | 113,042 | 452,168 |

The original receipts establish the native assembly/extraction/inspection/link
relationships required by the new reader. No missing historical command or
identity was reconstructed. The old standalone producer build paths are absent
on this host, so historical replay validates retained build identities and
stage evidence; it does not claim to have rebuilt that original producer.

The original CPU.3e archive remains **34/38 baseline and 38/38 O2**. Its four
zero-count REP failures, ABI guard 3 observations and separate fixed-choice
diagnostic copies remain unchanged. Its public qualification reader retains
an unsuccessful qualification outcome, as required. Its original v1 evidence
still lacks the later v2 stage/publication relationships; source applicability
is unchanged at its original producer and changed at the correction revision.
Historical preservation does not turn it into current qualification. Detailed historical reports
and preservation checks are in [validation/historical](validation/historical).

Qualification inventory remains **26 claims, 139 obligations, 161 retained
contracts, 18 active contracts and 18 named hosted requirements**. Existing
qualification JSON and historical contract objects are unchanged. No changed
campaign source belongs to an active ordinary observation contract, so no new
contract transition is needed. Existing reviewed transitions remain authoritative.

## Focused replay cost

[Matched samples](validation/historical/replay-performance.json) compare the
reviewed and corrected readers over the same extracted original artifacts,
three source-validating `validate()` calls per tier. Measurements include retained
source/stage/artifact/observation validation and exclude process startup. No
instruction campaign was rerun and no task-owned heavy tests or build ran during
the after samples. No OS cache eviction was attempted.

| Tier | Before median | After median | Difference |
| --- | ---: | ---: | ---: |
| Smoke | 0.369 s | 0.476 s | +0.107 s / +28.9% |
| Boundary-focused | 0.495 s | 0.527 s | +0.032 s / +6.5% |
| Extended mixed | 3.015 s | 2.937 s | −0.078 s / −2.6% |
| Seeded randomized | 6.293 s | 6.841 s | +0.548 s / +8.7% |

The additional fixed checks are measurable for smoke, and the randomized sample
also shows overhead. All samples and their variability are retained; the negative
extended delta is not a new optimization claim. Templates are checked once per
validation operation, with no whole-campaign replay per input/batch and no
persistent cache. The accepted accounting improvements remain unchanged:
61.958 → 5.751 s, structural 0.529 → 0.307 s, historical 2.909 → 2.164 s.

## Validation and reproduction

The [suite report](validation/suites-final.json) contains the exact commands,
source snapshots, test counts, exit codes and logs. The first pass's missing
historical Git objects, skips and unavailable replay remain in
[suites.json](validation/suites.json); exact-object fetches and the focused
history retry are recorded separately. No historical source was substituted.
The final applicable matrix passes **786 tests across 23 suites with zero skips**.
Raw logs, executed measurement scripts and large historical owner reports are
stored losslessly as gzip. [Validation retention](validation/retention.json)
maps each original filename and digest to its published payload, preserving raw
whitespace and original command-report identities.

The campaign suites comprise 32 generation/execution tests, 36 retained-evidence
controls, 14 preparation controls and 24 actual-incomplete-capture controls.
The broader matrix covers qualification/accounting/scalability, evidence adapters,
historical applicability, reviewed observation contracts, managed recorder/variant
owners, independent references, coverage and existing production IR inspection.
A fresh managed reference capture exercises 17 observations and five mutations.

`make format-check`, Python 3.9 grammar checks, bytecode compilation and
`git diff --check` pass. `make lint`, `make test CONFIG=Debug` and `make sanitize`
were invoked and exit 2 because their existing presets are unprovisioned on
this Linux host. The [quality record](validation/quality.json) retains the exact
messages. No native or sanitizer success is claimed for those unavailable checks.

For replay in a checkout containing the exact historical source objects:

```sh
git fetch docs/research/cpu3f-scalability/producer.bundle \
  HEAD:refs/research/cpu3f-original
git fetch docs/research/cpu3f-scalability/correction/producer.bundle \
  HEAD:refs/research/cpu3f1-producer
mkdir -p build/tmp/cpu3f1-replay
tar -xJf docs/research/cpu3f-scalability/correction/captures.tar.xz \
  -C build/tmp/cpu3f1-replay
python3 -B tests/differential/campaign_evidence.py \
  build/tmp/cpu3f1-replay/complete --report build/tmp/cpu3f1-complete-replay.json
python3 -B tests/differential/campaign_evidence.py \
  build/tmp/cpu3f1-replay/no-producer --report build/tmp/cpu3f1-incomplete-replay.json
python3 -B tests/differential/test_campaign_incomplete.py \
  --no-producer build/tmp/cpu3f1-replay/no-producer \
  --no-unicorn build/tmp/cpu3f1-replay/no-unicorn \
  --no-as build/tmp/cpu3f1-replay/no-as
```

The incomplete public replay intentionally exits 1 while writing a valid
incomplete report. `capture-retention.json` records the source-bundle prerequisite
and verification. Import the unchanged original producer bundle before the
correction bundle if the producing commits are unavailable after a squash.
Fresh execution requires the real toolchain and existing validated probe build;
the exact exercised capture commands are retained rather than silently replacing
their original temporary paths.

## Outstanding native and hosted requirements

Read-only inspection of [reviewed run 48301554141](https://github.com/RecastIR/forge/actions/runs/48301554141)
confirmed both native profiles failed `compilation_scalability_summary` at the
unchanged 30-second timeout and `build_config` in its nested standalone
`runtime_contract` (guest thread access/destruction lifetime contract). The
existing tested-native-products publication step was consequently skipped.
Successful existing qualification/process tests in that run do not override
those prerequisites. [Retained excerpts](validation/hosted-review.json) identify
the inspected jobs and outstanding owners.

Compilation measurement remains with BUILD; the nested runtime lifecycle issue
remains with its runtime/CONC and BUILD integration owners. Tested native producer
identities, fresh independent CPU.3c v3/managed acceptance and combined hosted
acceptance remain outstanding. Separate Windows executable-reference and lifecycle
observer failures retain their Windows owners. This correction changes no unrelated
timeout, producer publication rule, workflow, hosted requirement, CTest identity,
Dev/Sanitize responsibility or macOS allocation. Extended campaigns remain opt-in.
No new native job or unnecessary full campaign was initiated.

## Memory and Resource Safety

The existing subprocess supervisor owns process groups, temporary stdin files,
pipes and selectors and kills/reaps children at unsuccessful exits, deadlines
and output limits. This correction preserves that owner and adds retained
identity handling for actual launch failure. Process/failure replay tests and
the real permission-denied control exercise those boundaries. GNU compiler and
assembler failures retain output without converting partial files into success.

Capture files belong to the experiment directory; observations borrow their
recorded immutable identities. Verification associates those identities with
the actual source/producer paths before permitting execution evidence. Temporary
substitution tests copy artifacts and clean up through `TemporaryDirectory`;
original archives are never mutated. The reader's template reuse lasts only
for one validation call. Fresh Unicorn instance ownership remains unchanged.
No production memory/lifetime implementation changed, and no sanitizer-instrumented
production component was exercised locally.
