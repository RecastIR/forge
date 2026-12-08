# CPU.3c reference isolation, independent execution and architectural observations

## Baseline and current acceptance

Implementation starts at `20b0d8d984ec8a35e253c034d59194d252bf93bb`, including
merged [CPU.3b/CPU.3b.1 PR #68](https://github.com/RecastIR/forge/pull/68).
Windows x64 to macOS ARM64 remains the sole target. All changes are test,
qualification, evidence and documentation changes; production admission,
instruction semantics and guest-state ownership are unchanged.

**CPU.3c and the CPU.3c.1/CPU.3c.2/CPU.3c.3 validation corrections are implemented and locally
validated; combined hosted acceptance is not met.** Fresh v3 native capture
has not been established in the local Linux workspace. The follow-up baseline,
review closure, validation and historical limits are recorded below.
Run 415 completes the original nominal independent execution and deliberate
failure experiment. Dev passes all 59 CTests and the Release ordinary suite,
but queued macOS cancellations leave Debug/Sanitize and preset acceptance
outstanding. The same-head retry was still queued when the maintainer directed
publication without waiting for the known CI issue on December 8, 2026.
The original final evidence/documentation commit did not change that tested
implementation. CPU.3c.1 changes the evidence owner and requires fresh producer
identities for its stronger contract. Hosted results are not assumed: the PR
records the latest final-head run separately, and this report retains the exact
captured source identities below. No queued, cancelled or unexecuted check is a pass.
PR #68's merge does not discharge its
outstanding successful hosted named-claim acceptance. The two original names
remain mandatory, with five new bounded observation names added. A failed
Windows reference producer or any missing required configuration still fails
the ordinary regression and qualification gates. The unrelated Windows process
completion reliability issue is outside CPU.3c; its actual outcome remains
visible rather than being waived.

The original CPU.3a six receipts, capture ledger, support/source inventory,
supplemental report and producer replay remain unchanged. Original CPU.3c
independent captures use v2 input/receipt identities. Fresh CPU.3c.1 captures
use paired v3 identities and the same immutable seven case definitions. They
do not overwrite original captures or infer current qualification from
historical success.

## CPU.3c.1 review correction

### Updated branch and preserved scope

The reviewed CPU.3c head was
`c972ba3dcb74f35a3fcce82c573ff9d62c903637`. Before follow-up implementation,
the branch incorporated main
`7cfd438fa77baa7feff14261b03a206b8738ffe5` in published integration commit
`f686b2a071684f612f9a61afbb0aa65c2ef4b71d`. That merge preserves accepted
COMP.2, HOST.0, BUILD.1 and CI.4/process-exit changes from PRs #74, #75, #73 and
#76. No production compiler, runtime or CLI change is added relative to main.

The two qualification JSON conflicts were reconciled through the existing
baseline-transition mechanism. Main's eight v1-v4 observation contracts and
transitions retain their original bodies. The seven active merged contracts
are `ordinary.arithmetic.flag_add.v5`, `ordinary.arithmetic.shift_dword.v5`
and the five `ordinary.arithmetic.observe_*.v2` contracts. All 20 retained
contract entries remain reviewable. The old CPU.3c v2 identities that collide
with main's distinct v2 names are explicitly recorded with exact hashes and
immutable source locations in the associations and transition reasons; they
are not relabelled as main's contracts. The merged dependencies were reassessed
without weakening an obligation or removing another track's transition.

CPU.3c.1 subsequently changes only independent capture validation, its adapter,
tests and documentation. It introduces no further ordinary observer identity
change. The five architectural fixtures and their 168 scalar projections per
configuration are unchanged. The inventory remains **15 claims and 96
obligations**; all seven explicit hosted claim selections and all 16 existing
workflow jobs retain their identities, runner assignments and matrix policy.
Complete register preservation, SHR AF/OF, DF, broader memory effects,
fault/retry behavior and full state observation remain unresolved.

### Closure matrix

| Review finding | Resolution | Evidence | Status |
| --- | --- | --- | --- |
| Reference independence across native setup failures | V3 separates validated inputs and the Unicorn profile from one ordered native prerequisite sequence. File reads, parsing, identity decisions and subprocess attempts retain their actual evidence; a stopped sequence prohibits native results. | Native failure controls plus the real owner/adapter integration: 464 Unicorn observations survive an actual missing-producer read. Unsupported operation proof, invalid Unicorn identity and fabricated downstream execution are rejected. | Implemented; local controls pass. Fresh applicable native v3 capture remains unavailable locally. |
| Target LLVM toolchain applicability | Preparation records each `llvm-mc` and `lld-link` query; target setup records each actual `opt` and `llc` read, digest and query. Each requires LLVM/LLD 23.1.5 and the existing provisioned archive relationship. Commands bind the selected tools and exact baseline/O2 pipelines. | Incompatible versions, rehashed incompatible identities, missing identities, unbound commands and substituted pipelines reject; compatible separate installation paths accept. | Implemented; local controls pass. Historical receipts do not supply the newly required queries. |
| Supplementary Linux byte and bridge equivalence | V3 retains extracted text bytes and reuses `_linux_text()` to bind PE bodies, symbols, offsets/extents and `text.bin`. Every attempted probe link binds the exact existing SysV-to-Win64 bridge. Payload files use the existing artifact rehash path. | Fifteen Linux controls reject body, symbol, extent, text identity, bridge mapping/stack/probe and payload mutations, and validate Linux evidence without target success. | Implemented; hermetic controls pass. Linux remains supplementary and adds no required fifth configuration. |

The [independence report](cpu3c-reference-independence.md#cpu3c1-independent-prerequisite-validation)
is the canonical explanation of the fixed prerequisites and retained fields.
Its bounded sequence covers producer read/parse/applicability, Forge identity,
actual optimizer/code-generator identity, compiler/SDK discovery and harness
compilation. Unavailable operations, incompatible identities, failed commands,
timeouts and unattempted native cases remain distinct. Validation independently
repeats parse/identity decisions from the observed inputs. A failure string
alone does not prove an attempted operation.

The actual tools compose through the existing provisioned
`LLVM-23.1.5-macOS-ARM64.tar.zst` identity, SHA-256
`503de30ef90311e0b143623801b19af2250adac6d69faed65ad0051170202e3b`,
which the LLVM action verifies and exposes as `FORGE_LLVM_SHA256`.
Preparation and native execution keep separate tool paths, content identities
and version commands. No assembler version stands in for `opt` or `llc`, and
no synthetic v1 applicability record combines separate stages. Baseline still
uses `opt -passes=verify`; O2 uses `opt -passes=verify,default<O2>,verify`.
Both use `llc -O=2` and the shared `-O2` harness.

The adapter keeps the actual receipt schema and native setup outcome alongside
each native configuration. Passing references cannot fill missing target
evidence. An unavailable or stale supplementary Linux capture does not make
Linux mandatory; a failed, timed-out or mismatching per-case Linux outcome
remains visible and prevents a complete successful cohort. Invalid Linux evidence is rejected
by its owner before accounting.

### Historical compatibility and control interpretation

Fresh inputs and receipts use `forge.cpu3a-input.v3` and
`forge.cpu3a-pilot.v3`, with strict paired versions. V1 producer replay remains
frozen. V2 execution retains its original validator body and interpretation.
Four original applicability functions, fourteen original pilot functions and
fifteen original execution helpers remain unchanged. Renaming the existing v2
execution function for dispatch does not change its body.

All **49 retained evidence and measurement files** were checked byte-for-byte
against the reviewed CPU.3c head. The new history tests freeze the thirteen
run 415 capture files, check six readable records against their original ZIP
members (including Windows line endings), and run the actual v2 owner against
extracted artifacts. They preserve nominal 464 observations in each of four
configurations, the baseline AH codegen control's exit 97 and 400 observations,
and its independently complete O2/Unicorn observations. The same 464 Windows
observations are shared with the nominal capture; they are not counted twice.

Retained-record tests deliberately omit Git source applicability so they can
replay historical bytes hermetically. The separate original CPU.3a.1 validator
and its full producer/source replay also passed. Neither validation upgrades
historical source applicability or invents the absent v3 `lld-link`, `opt` and
`llc` queries. Earlier rejected setup failures remain rejected under their
recorded contract; CPU.3c.1 does not reconstruct them as new observed operations.

New native and Linux mutation records are explicitly synthetic testing
controls. The owner/adapter integration uses a temporary synthetic Git source
snapshot with real Unicorn 2.1.4 execution and a real missing-file error. It
does not mock owner or adapter verdicts and leaves source validation enabled.
Its declared Darwin host is test input, not evidence that a native Darwin
producer ran. These controls add no instruction-semantic observations to the
qualification inventory.

### Follow-up validation and unavailable environments

The following commands ran after integration and the correction, using
Python 3.12.16 on Linux x64. Reference tests used pinned Unicorn 2.1.4
(`PYTHONPATH=/workspace/scratch/9d22a12b88c0/cpu3c-python`). Paths below are
relative to the repository root.

| Command | Actual result |
| --- | --- |
| `python3 -B docs/research/guest-instruction-qualification/test_independent_reference.py` | 99 passed in 2.891 s: 50 original, 30 native/preparation, 15 Linux and 4 retained-history tests |
| `python3 -B tests/differential/test_qualification_evidence.py` | 58 passed in 5.714 s, including the real 464-input owner/adapter setup-failure control |
| `python3 -B tests/differential/test_qualification.py` | 74 passed |
| `python3 -B tests/differential/test_coverage.py` | 48 passed |
| `python3 -B tests/integration/test_unicorn_reference.py` | 16 passed |
| `python3 -B tests/differential/test_architectural_observations.py` | 5 passed, including 13 scalar mutation controls |
| `python3 -B tests/differential/test_manifests.py` | 6 passed |
| `python3 -B tests/differential/test_fixture_shape.py` | 26 passed |
| `python3 -B tests/differential/reference/test_runner.py` | 17 passed |
| `python3 -B tests/differential/test_differential.py` | 50 passed; one existing filesystem-specific control skipped |
| `python3 -B docs/research/guest-instruction-qualification/test_validate_evidence.py` | 27 passed, zero skipped |
| `python3 -B docs/research/guest-instruction-qualification/validate_evidence.py` | Passed full original producer/source replay; zero new instruction observations |
| `python3 -B tests/differential/qualification.py --structural-only --base-ref origin/main` | Passed; seven active observation identities unchanged; structural validation makes no execution claim |
| Python 3.9 grammar and compilation checks for the eight changed Python files; qualification JSON/workflow parsing | Passed; all sixteen main workflow job assignments preserved |
| `git diff --check origin/main` | Passed |
| `make format-check` | Unavailable: CMake absent (make exit 2, nested command 127) |
| `make lint` | Unavailable: lint preset unprovisioned (exit 2) |
| `make test CONFIG=Debug` | Unavailable: Dev preset unprovisioned (exit 2) |
| `make sanitize` | Unavailable: Sanitize preset unprovisioned (exit 2) |

The local workspace has no provisioned Darwin ARM64 producer or LLVM
23.1.5 tools. Its controls do not establish fresh native v3 identities or a
new Windows capture. Those newly required facts must come from fresh applicable
producers under their own source and receipt identities. Existing CI consumes
the updated capture command and the expanded test loader without a new job.
Final-head hosted status is recorded in PR #72 without waiting for the known
unrelated CI bottleneck. CPU.3b.1's combined named acceptance and any unexecuted
native/build/lint/sanitizer checks remain outstanding.

The correction changes no production instruction semantics and discovers no
new production miscompilation. Its findings concern evidence validation.
Additional local test durations above measure validation controls only; they
do not update the original execution-cost measurements below or establish a
fresh native v3 capture cost.

## CPU.3c.2 producer-to-contract applicability

The follow-up addresses review finding **P2: evidence could select a historical
schema without establishing that its producer was eligible for that schema**.
It continues from reviewed
`94b59030edcda53481ba9521767f5ae56b4ece2c`. Before implementation, published
merge `38433040f53943675b29cdb310a39443f8d43976` incorporated main
`f7d9e7ea27f207ab4211fbd38c323e2362dbf0e5`, including PATCH.0. The merge was
conflict-free and preserved both tracks' documentation. This correction adds
no new evidence schema, architectural observation or native experiment.

### Resolution and boundaries

| Review finding | Resolution | Evidence | Status |
| --- | --- | --- | --- |
| Producer-to-evidence-schema applicability | The existing applicability owner resolves the permitted contract from immutable reviewed producer source fingerprints before input, receipt or execution dispatch can select v2/v3. Fresh hosted nominal and failure-control acceptance explicitly require v3. | Consistent schema downgrades preserve verified committed sources, streams and artifacts, recompute affected digests, pass the isolated legacy execution validator, and fail through the public producer-contract boundary. Genuine historical v2 evidence remains readable; required-v3 acceptance rejects it even with unchanged applicability. | Implemented and locally validated. Fresh native v3 execution and combined hosted acceptance remain outstanding. |

The [producer-bound schema contract](cpu3c-reference-independence.md#producer-bound-schema-applicability-cpu3c2)
describes the authoritative relationship. Three historical complete eleven-file
producer fingerprints establish v2 eligibility. Their recorded merge revisions
are `d348c54c19a6338cb6e644e839487b1f881af1dd` (run 405),
`739317360b467ab867bfc66e6315d80637b33b00` (run 410), and
`969e0cd0d7c79149a04904da04ae337d6fc43312` (run 415). These fingerprints were
checked against the committed source bytes; their matching branch-parent
sources have the same identities. Recognizing their original contract does not
change their failed, incomplete or completed execution outcomes.

V3 recognizes the complete reviewed CPU.3c.1 `pilot.py` source fingerprint and
this correction's complete emitter fingerprint:
`9982c0fb39eed0828570fe1f59c63efd5910b383380411a29d10b83c8a6b5524`.
The anchors reside in existing `applicability.py`, outside the fingerprinted
file, avoiding a self-referential digest. They do not use the current checkout,
a revision cutoff or a supplied schema label as the contract authority. An
unrecognized changed emitter requires explicit applicability review.

Full input validation continues to verify all recorded source files and
production trees against Git. A hermetic retained-record check can explicitly
omit that replay, but cannot omit reviewed producer-contract recognition.
This keeps original record validation usable without depending on ephemeral
merge objects after squash integration; it makes no claim about fresh source
applicability. Missing source history during a requested full replay remains
missing evidence, and an unknown producer contract cannot fall back to v2.

The adapter records `independent_contract`, `required_independent_contract`
and each capture's `producer_contract`. Actual execution outcomes, historical
validity and current source applicability remain separate. The qualification
CLI's `--require-independent-contract v3` is mandatory in both existing hosted
nominal/control calls. Both hosted control-owner verifications use
`--require-contract v3`. A missing or unknown contract produces an explicit
incomplete result with no positive qualification; a recognized producer with
incompatible schema or acceptance requirement is rejected.

### Controls and validation

The principal negative control uses real temporary Git commits for the exact
producer sources and synthetic native execution records. It changes both
schemas to v2, removes v3-only tool queries, native prerequisites and
distribution fields, then recomputes input and producer-related digests. It
preserves committed source identities, observations and generated artifact
bytes. The private original v2 validator accepts this structural record;
public input, receipt and execution dispatch reject it specifically because
the verified producer requires v3. The incompatible-optimizer variant exercises
the same bypass with an altered optimizer content identity.

Other controls reject individual schema downgrades, historical-v2 relabeling
as v3, unknown committed producers and a historical pilot fingerprint mixed
with current dependencies. Positive controls retain v3 setup-failure behavior,
accept an unchanged producer at a later commit, and validate genuine run 415
records without a Git checkout. The adapter acceptance control uses the actual
retained record/payload owners with an explicitly synthetic unchanged-source
comparison, proving that current-v3 rejection does not depend on incidental
source drift. Neither set of controls mocks the contract resolver or adds
instruction-semantic observations.

| Command or check | Actual CPU.3c.2 result |
| --- | --- |
| `python3 -B docs/research/guest-instruction-qualification/test_independent_reference.py` | 107 passed, zero skipped, in 4.857 s: all 99 previous controls plus six producer-contract and two historical controls |
| `python3 -B tests/differential/test_qualification_evidence.py` | 64 passed, zero skipped, in 5.382 s: six new acceptance/accounting controls; the real 464-input reference/setup-failure control remains passing |
| `python3 -B tests/differential/test_qualification.py` | 74 passed in 15.763 s |
| `python3 -B tests/differential/test_coverage.py` | 48 passed in 5.330 s |
| `python3 -B docs/research/guest-instruction-qualification/test_validate_evidence.py` | 27 passed, zero skipped, in 14.520 s |
| `python3 -B docs/research/guest-instruction-qualification/validate_evidence.py` | Full original producer/source replay passed; zero new instruction observations |
| `python3 -B tests/differential/qualification.py --structural-only --base-ref origin/main --format json` | Passed; 15 claims, 96 obligations and seven unchanged active contracts |
| Python 3.9 grammar/compilation for eight changed Python files; workflow parsing | Passed |
| Retained evidence preservation against reviewed CPU.3c | All 49 files, totaling 5,576,068 bytes, unchanged |
| Workflow and architectural-scope preservation | All sixteen job identities/allocations and seven named selections preserved; five fixtures and 168 projections per configuration unchanged |
| `git diff --check origin/main` | Passed |
| `make format-check` | Unavailable: CMake absent; make exit 2, nested command 127 |
| `make lint` / `make test CONFIG=Debug` / `make sanitize` | Unavailable: corresponding presets unprovisioned; each make exits 2 |

These checks used the same local Python 3.12.16 / Linux x64 environment and
pinned Unicorn 2.1.4 as CPU.3c.1. Frozen v1/v2 capture and validation bodies
remain unchanged; only public dispatch adds producer-contract enforcement.
No new ordinary observer identity was introduced, so no additional
observation-contract transition is required. No compiler/runtime semantics,
fresh-instance reset policy, baseline/O2 behavior or supplementary Linux status
changed. Original measurements and all six CPU.3a receipts remain unchanged.

The final-head hosted status is recorded in PR #72 without waiting for the
known CI bottleneck. This correction supplies no fresh native v3 execution or
combined CPU.3b.1 hosted acceptance. Both obligations remain explicit. No new
runtime resource owner is introduced: source recognition is read-only, existing
subprocess bounds remain intact, and temporary test repositories use scoped
cleanup without global Git configuration changes.

## CPU.3c.3 native LLVM version identity integration

### Baseline and closure record

The correction starts from reviewed PR #72 head
`2e53ea617050cf922422372b8e369127352b8916`. Before implementation, integration
commit `52c0496be060472d6a319441e162e6340c15a2ad` incorporates main
`d506ded76d20c8575bbf78373a9eb147659e0770`, including NET.1/NET.1a from PR #71.
The merge has no conflicts. All 119 networking files, 4,820,088 bytes, match
that main revision, and its documentation-index entry is preserved.
CPU.3c.2's producer-to-schema applicability finding is accepted and closed;
this correction uses its existing explicit fingerprint reassessment.

| Finding | Resolution | Evidence | Status |
| --- | --- | --- | --- |
| Actual `lld-link` version identity rejection | Recognize the pinned distribution's complete `LLD 23.1.5 (<upstream repository> <40-digit revision>)` identity while retaining exact release, executable, command, archive and tested-producer checks. Retain failed preparation identities before validation and publish the existing failed receipt as diagnostics only. | Verified macOS archive and executable bytes, matching upstream printing source, four actual Linux release-tool queries, 17 added owner controls, existing downgrade controls and failure-only artifact wiring. | Format integration corrected and applicable local checks pass. Original run 440 raw query/receipt is unavailable; direct current macOS preparation and fresh hosted v3 acceptance remain outstanding. |

The complete [investigation record](guest-instruction-qualification/evidence/cpu3c3-tool-identity-investigation.json)
binds the archive and member hashes, byte offset of the LLD identity, upstream
source identities, exact commands, original job and retained diagnostic files.
The [actual query record](guest-instruction-qualification/evidence/cpu3c3-tool-version-queries.json)
preserves stdout, stderr, exit status, executable paths and content identities
for each attempted tool query. These are diagnostic research records; they
are neither prepared guest inputs nor new instruction-semantic evidence.

### Established format and original hosted evidence limitation

[Run 440, Dev job](https://github.com/RecastIR/forge/actions/runs/48134913060/job/147723436699)
tested merge `2fca5c243bc34e7be86a17219a1840cbc4f9afe5` for reviewed head
`2e53ea6`. On Darwin arm64, macOS 26.7.2, the LLVM action verified
`LLVM-23.1.5-macOS-ARM64.tar.zst` with SHA-256
`503de30ef90311e0b143623801b19af2250adac6d69faed65ad0051170202e3b` and passed
its provisioning queries. CMake selected
`/Users/runner/work/_temp/forge-llvm/bin/lld-link`. Preparation subsequently
reported `v3 applicability: lld-link version requires 23.1.5` and exited 1.
Target captures and validated CPU input publication were skipped.

The original failed `receipt.json` was not published. The existing native
diagnostic upload completed before preparation; the validated input uploader
correctly required successful preparation. The retained
[original diagnostic ZIP](guest-instruction-qualification/evidence/cpu3c3-run440-native-diagnostics-dev-a1.zip)
contains only native build/test diagnostics. The
[decoded job log and artifact metadata](guest-instruction-qualification/evidence/cpu3c3-run440-dev-log.zip)
preserve the original error and ordering. The missing receipt, raw version
stdout/stderr and that job's actual linker content digest are not reconstructed.
The reviewed failure path implies that the query had already passed successful
completion and empty-stderr checks, but this inference is not substituted for
a retained raw command record.

The investigation downloaded and hashed the exact 870,686,518-byte macOS
archive. Its `bin/lld-link` is a relative symlink to `lld`, whose executable
SHA-256 is
`f5969770a63ce52e1626bdecb0bc24c14a862a698fa52e66e35754034aa7294a`.
That same digest is already present in the unchanged run 415 input record.
At byte offset 118,954,556, the Mach-O contains this NUL-terminated identity:

```text
LLD 23.1.5 (https://github.com/llvm/llvm-project 392dfff97d29b59d77e5cac6d4b6ef2585fe7117)
```

The release tag resolves to that exact revision.
[LLD's version implementation](https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/lld/Common/Version.cpp)
constructs this release/repository/revision string, and the
[COFF driver's `--version` handler](https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/lld/COFF/Driver.cpp)
prints it through `getLLDVersion()`. The old parser rejects this established
format because its only optional suffix is `(compatible with ...)`.
This is a legitimate release-format mismatch, supported by the exact
provisioned distribution and its source; it is not a guessed vendor suffix or
an observed incompatible release. The original job's missing raw output
remains an explicit evidence limitation.

The same release's Linux x64 archive was also streamed and fully verified:
1,198,896,522 bytes, SHA-256
`c3107384835f788768f614db610e87fba7077f125ca950eb02a78bab0a308065`.
All four selected Linux tools executed their exact absolute-path `--version`
commands, exited 0 and produced empty stderr. LLD stdout is the identity above
followed by a newline. The other tools contain one `LLVM version 23.1.5` line
within their ordinary LLVM banner; `opt`/`llc` additionally describe the default
target and host CPU. All actual outputs are retained, and the original run 415
macOS `llvm-mc` output supplies a separate historical native-format control.

| Tool | Actual version-format evidence | Required parser change |
| --- | --- | --- |
| `lld-link` | Exact macOS binary string and source; matching successful Linux query | Accept the observed upstream repository and 40-digit lowercase revision suffix |
| `llvm-mc` | Successful Linux query and original run 415 macOS query | None; retain the exact standalone LLVM release line |
| `opt` | Successful Linux query; shared LLVM version printer reviewed | None; retain the exact standalone LLVM release line |
| `llc` | Successful Linux query; shared LLVM version printer reviewed | None; retain the exact standalone LLVM release line |

These Linux queries establish parser behavior only. Their actual archive
identity is rejected by the full Darwin native applicability owner. The
macOS executables are available as inspected bytes, but this workspace is
Linux x64: all four direct macOS query attempts fail to launch with `OSError`,
errno 8 (`Exec format error`). They have no process exit status or raw
stdout/stderr, and the record uses null for those unavailable fields. No
successful macOS input preparation or native qualification is claimed.

### Correction, diagnostic boundary and producer reassessment

The existing v3 `independent_tool_version()` owns the correction. For LLD it
matches one complete identity, preserving the reviewed plain and exact GNU linker
compatibility forms and adding only the evidenced upstream repository/revision form. The
captured release token must equal `23.1.5`. Additional, duplicate or conflicting
identity lines reject. The other LLVM tools still require a single exact
release line within their multiline output; an additional malformed or
conflicting version line cannot hide behind a valid line. There is no generic
version substring fallback and no new vendor or repository format.

Preparation now stores its selected executable paths, actual content hashes
and provisioned distribution identity on the existing receipt before queries
or validation can fail. The successful provenance reuses those observed
identities. Existing command capture retains exact arguments, streams, status,
exit code, timing and errors. Failed preparation cannot write validated
`input.json`; its diagnostic receipt is rejected by the input owner.

The existing workflow uploads only that failed receipt to
`cpu3c-preparation-diagnostics-a<attempt>` after a failed, noncancelled
preparation. This uses `actions/upload-artifact@v4` and the existing seven-day
diagnostic convention. It has no step ID or job output, and no reference or
qualification consumer. Validated inputs remain under the original
success-only artifact and artifact-ID output. Target/control and Windows
reference gates are unchanged. No failure becomes a success and no hosted job
or LLVM provisioning behavior changes.

The complete replacement pilot fingerprint is
`bae048b13c32ecb7e7ad7bd51bc81ae15129d3879e6a70b4a11f950aba3abf0f`.
It is added through CPU.3c.2's existing explicit producer-contract mechanism;
the earlier v3 fingerprints `8d8a4159...` and `9982c0fb...` and all three v2
producer identities remain intact. The full replacement fingerprint is checked
against the source bytes, including the published commit. Fresh hosted
acceptance still requires v3. Both digest-consistent downgrade controls remain
passing. No schema, applicability authority or evidence-validation framework
is added. An AST review finds changes only in `prepare_independent()` and
`independent_tool_version()`; execution owner functions remain unchanged.

### Actual validation and preservation

The focused checks ran on Python 3.12.16/Linux x64 with pinned Unicorn 2.1.4.
Commands are relative to the repository root; reference tests use
`PYTHONPATH=/workspace/scratch/9d22a12b88c0/cpu3c-python`.

| Check | Actual result |
| --- | --- |
| `python3 -B docs/research/guest-instruction-qualification/test_independent_reference.py` | 124 passed, zero skipped, 4.251 s; all 107 prior controls plus 17 focused controls |
| `python3 -B tests/differential/test_qualification_evidence.py` | 64 passed, zero skipped, 5.690 s; diagnostic wiring assertions included |
| `python3 -B tests/differential/test_qualification.py` | 74 passed, zero skipped, 14.943 s; observation-contract and baseline-transition controls |
| `python3 -B tests/differential/test_coverage.py` | 48 passed, zero skipped, 5.822 s |
| `python3 -B docs/research/guest-instruction-qualification/test_validate_evidence.py` | 27 passed, zero skipped, 14.202 s |
| `python3 -B docs/research/guest-instruction-qualification/validate_evidence.py` | Full original producer/source replay passed; zero new instruction observations |
| `python3 -B tests/differential/qualification.py --structural-only --base-ref origin/main --format json` | Passed; all seven active ordinary identities unchanged |
| Actual release-tool version queries | Four Linux queries completed; four macOS queries unavailable on this host; Linux archive rejected by Darwin applicability |
| Four changed Python files: Python 3.9 grammar and compilation | Passed |
| Workflow parsing and preservation | All 16 job identities, allocations, dependencies and outputs preserved; LLVM provisioning action unchanged |
| Whole-PR `git diff --check origin/main` | Passed |
| Required `make format-check` / `make lint` | Unavailable, both exit 2: CMake absent (nested 127) / lint preset unprovisioned |

The new negative controls reject `23.1.50`, `23.1.4`, `24.0.0`, a required
version appearing only in unrelated metadata, missing/ambiguous identities,
failed queries, incompatible archives and wrong executable bindings. Actual
retained queries and archive-derived strings are distinguished from synthetic
mutations. Failed-preparation tests use real temporary committed source
snapshots and the actual capture publication path; only version processes
are simulated. Resolver and owner verdicts are not mocked. Failed queries
retain only their attempted prefix; no assembly, input artifact or reference
execution is fabricated. These controls add no semantic observations.

All 49 historical evidence/measurement files, 5,576,068 bytes, remain
byte-identical to both reviewed CPU.3c `c972ba3` and CPU.3c.2 `2e53ea6`.
This includes all six original CPU.3a receipts and run 415's 1,856 nominal
scalar observations and original deliberate failure experiment. The existing
ledger and supplemental validation are also unchanged. The 15 claims,
96 obligations, seven active ordinary contracts, five architectural fixtures
and 168 projections per configuration are unchanged. No modified source
intersects an active ordinary observation scope, so no ordinary-contract
transition is needed. New diagnostic files do not enter qualification
associations or upgrade historical evidence.

The original Dev run also reports the unrelated
`compilation_scalability_summary` timeout. BUILD timeouts and other CI
behavior are untouched. Final-head hosted status is recorded in PR #72 without
waiting for that bottleneck. Direct native macOS preparation, fresh v3 native
capture and CPU.3b.1's combined named-claim acceptance remain outstanding.
Full native build/CTest/sanitizer execution was not attempted in this Linux
workspace for this narrow correction.

**Memory and resource safety.** Preparation owns the small identity maps and
reuses the same recorded hashes in successful provenance. Binary reads and
version subprocesses remain within the existing capture lifetime and
45-second command limit. Failure publication exposes only diagnostic JSON;
it grants no execution input or runtime state. Temporary test repositories
use scoped cleanup. No compiler/runtime ownership or production semantics
change, and these controls do not constitute sanitizer evidence.

## Decisions and implementation

### Reference isolation and baseline/O2 parity

The [reset audit](cpu3c-reference-reset.md) establishes which state the original
ordinary Unicorn runner retained and compares four reset choices on identical
inputs. **Fresh emulator per input** is selected. The private helper initializes
all integer GPRs, RFLAGS, stack contents, permissions, return sentinel and entry
address; no emulator, hook, translation cache or completion status survives the
invocation. The reference enforces the exact return address, final RSP,
instruction budget and elapsed-time limit.

Fifteen original real-Unicorn isolation controls qualify repetition, reversed/permuted
order, register/flag/DF/stack isolation, earlier unsuccessful invocations,
wrong completion, wrong stack position and budget exhaustion. A sixteenth
control verifies immediate engine release with cyclic GC disabled. The original
four-register reset retains deliberately modified state in the controls. This
is a test-infrastructure finding, not a claim that an existing admitted case
was already miscompiled.

The ordinary `differential` CTest now executes the reference before lifting and
compares both baseline and O2 native outputs against identical guest bytes and
inputs. Existing CTest identity, enabled fixtures and native Dev/Sanitize
responsibilities are preserved. Both configurations explicitly use `llc -O=2`;
baseline means verified unoptimized **IR**, not unoptimized machine code.

### Independent input preparation and reference capture

The existing [pilot](guest-instruction-qualification/pilot.py) gains an
independent mode. Its preparation stage produces and validates the EXE and
sibling DLL before a Forge target execution is attempted. The seven original
register/local-stack bodies are exactly bound to their reviewed source and
encoded bytes. The image relation also validates exports, unwind ranges,
entry context, section permissions and the absence of imports, relocations,
TLS, DLL initialization or image-relative dependencies. Identical bytes alone
are not accepted as an arbitrary executable/DLL equivalence argument.

Windows reference execution consumes these prepared inputs, without reading
or requiring a successful Darwin capture. Baseline, O2 and Unicorn retain
separate actual outcomes. A failed lift or target stage cannot manufacture a
later result, remove a completed reference or erase another failure. Invalid
provenance prevents execution.

The existing execution-evidence owner validates commands, their input/output
streams and exit outcomes, stage ordering, artifacts, toolchain/host identities
and source applicability for both successful and unsuccessful captures.
The [independence report](cpu3c-reference-independence.md) describes this
extension and its bounded failure controls.

CI runs input preparation and the ordinary/injected target batches inside the
existing `macos-dev` allocation. The existing `windows-integer-reference` job
runs the independent capture before its unrelated Windows probes, and can run
when prepared CPU inputs exist even if the target failed. Artifact publication
depends on input preparation, not target success. No native job or macOS
allocation is added.

The deliberate control fails `forge-baseline/cpuq_alias8/codegen`. It must
retain the exact failed stage, independently completed O2 and Unicorn
executions, and a separately completed Windows reference. The control is
explicitly labelled; it is not a discovered production miscompilation.

### Minimal architectural observations

Five new ordinary cases reuse `integer_driver.c`, the decimal-pair native
harness, fixture builders, independent Wine capture and the existing
baseline/O2 differential machinery. The [observation report](cpu3c-architectural-observations.md)
records complete initial vectors, encoded bodies, exact projections, helper
effects and native-x64 controls.

| Ordinary case | Exact core | Newly observable effects |
| --- | --- | --- |
| `observe_add_byte` | `ADD CL,DL`, `00 d1` | Byte result, entire RCX including preserved upper bits, entire RDX source, initialized R8, CF/PF/AF/ZF/SF/OF |
| `observe_mov_ah` | `MOV AH,DL`, `88 d4` | Entire RAX after AH write, preserved source RDX and initialized R8, six incoming arithmetic flags |
| `observe_mov_ax` | `MOV AX,DX`, `66 89 d0` | Entire RAX after AX write, preserved source RDX and initialized R8, six incoming arithmetic flags |
| `observe_mov_eax` | `MOV EAX,EDX`, `89 d0` | Entire zero-extended RAX, preserved source RDX and initialized R8, six incoming arithmetic flags |
| `observe_shr_dword` | `SHR EAX,CL`, `d3 e8` | Entire RAX, preserved RCX count source and initialized R8, defined/preserved CF/PF/ZF/SF |

Each vector runs four projections with identical relevant initialized state.
Only the private projection selector differs. Flags are captured before
projection selection changes them; the destination is saved before LAHF changes
AH. This is ordinary guest code, with no instrumentation of Forge's production
execution state or forced state materialization. Ordinary baseline/O2 pipelines
optimize the actual projected code. The claim covers this short sequence and
does not infer an unobserved interior snapshot or certify its helper instructions.

MOV aliases remain three separate claims. SHR includes effective counts zero,
one, two and 31, with raw masked-zero counts 0/32/64/96 and different incoming
flag patterns. Full RAX observations include the x64 dword zero-extension effect
even for a masked-zero count; preservation applies to the 32-bit destination and
incoming defined flags. AF/OF remain unresolved under the existing dynamic-count
flag-availability rules. Those rules were not widened.

The new slice does not establish full non-destination-state, DF, arbitrary
stack/memory effects, exceptional state, all register assignments or other
encodings. Existing register-state harnesses were evaluated; no new authoritative
state representation, public CPU context, suspension/resumption interface or
runtime owner was introduced. No new CPU.2/EXEC observation boundary is required.

### Qualification integration

The existing companion now contains **15 claims, 96 obligations and seven active
ordinary observation contracts**. The original instruction claims retain every
required baseline/O2/Unicorn/native-Windows configuration and every unrelated
unresolved/deferred obligation. New ordinary configurations add requirements
for observed effects; they never substitute Wine for required Windows evidence.
Initialized source/R8 witnesses have narrow explicit obligations, while complete
non-destination-state preservation remains unresolved.

Five separate observation claims cover only the new projections. They can qualify
without promoting the enclosing instruction. Fresh incomplete, failed,
unavailable, stale or incompatible evidence cannot satisfy the named gate.

The original v1 ordinary contracts remain immutable. CPU.3c's initial transitions
bound changed shared build/shape registration for the original two observations;
five initial contracts bound the new assembly, initialization/projection helpers,
input/expected-stream owner, independent arithmetic review, native/reference
observer and transitive build/comparison sources. Exact previous/replacement
digests and reasons, including the later main-integration reassessments above,
are in the existing baseline. These are review requests,
not automated assertions of maintainer approval.

`qualification.py --independent-inputs ... --independent-receipt ...` uses the
same evaluator after the pilot's owner validates inputs and each actual receipt.
It reuses case-definition identities with distinct fresh producer/receipt
provenance, and does not load historical success as a fallback. Duplicate
configuration captures are rejected. Deliberate control completions retain their
raw successful execution status but supply no additional positive semantic
qualification. The original target failure remains failed with an independently
passing Windows reference.

## Original CPU.3c validation and retained observations

| Check | Local outcome |
| --- | --- |
| Real Unicorn 2.1.4 reset/isolation and lifetime controls | 16 passed |
| Native x64 original architectural projections | 168 observations, all exact |
| Actual assembled observer mutation controls | Seven detected, each affecting only its intended projection |
| Independent arithmetic/manifest/comparator controls | Five tests, including 13 specific scalar mutations |
| Independent provenance/orchestration/execution controls | 50 passed |
| Qualification/contract and baseline-transition controls | 74 passed |
| Evidence adapter and independent failure-accounting controls | 52 passed |
| Coverage and named hosted-acceptance controls | 47 passed |
| Manifest / fixture shape / reference runner controls | 6 / 26 / 17 passed |
| Differential infrastructure | 50 passed; one existing filesystem-specific control skipped |
| Provider-pair / fatal reference controls | 22 / 15 passed |
| CTest qualification tooling controls | Four passed |
| Existing BUILD summary/evidence controls with timeout diagnostics | 157 passed |
| Original CPU.3a.1 historical evidence validator | 27 passed, zero skipped |
| Historical evidence revision / multi-image retained evidence controls | 21 / 12 passed |
| Hosted native macOS ARM64 baseline/O2 function comparisons | Passed in Dev and Sanitize in run 410; unavailable on the local Linux x64 host |
| Required native suites and hosted named acceptance | Run 415: Dev 59/59, zero skips, and Release ordinary/negative suites passed; Sanitize/Debug and presets cancelled while queued; combined named acceptance remains outstanding |

Local `make format-check` stopped because CMake is absent. `make lint`,
`make test CONFIG=Debug` and `make sanitize` stopped at their explicit
unprovisioned-preset checks. These are unavailable toolchain checks, not passing
build, lint or sanitizer results. Python 3.9 syntax, JSON/workflow parsing,
unchanged hosted job/runner assignments and `git diff --check` passed.

The new independent research CTest requires the original pilot's Python 3.10+
catalog. It returns 77 on Python 3.9; the ordinary structural tools retain their
3.9 floor. Hosted native execution is pinned to Python 3.12 and requires this
CTest to execute, so a skip cannot satisfy native acceptance.

The [native-x64 receipt](cpu3c-architectural-observations-linux.json) binds the
original and mutated sources, every observed output, compiler/assembler/harness
identity, commands and complete disassemblies. It is supplementary observation
validation, not the macOS target or Windows/Wine qualification result. The
[initial reset measurement receipt](cpu3c-reference-reset-measurements.json) and
[hook-free follow-up](cpu3c-reference-reset-followup-measurements.json) bind the
reset strategies, exact original input order, tools and their distinct published
source identities.

No production semantic defect was discovered in these local observations.
Any hosted semantic mismatch must remain a failed case and receive a separate
implementation correction record; it must not be repaired or removed silently
in this infrastructure change.

### First hosted attempt: preserve the failures and independent reference

[Run 405, attempt 1](https://github.com/RecastIR/forge/actions/runs/48086312518)
tested PR head `5069371c41488aeb38ea6f8e844b14395219b6e0` at the actual merge
checkout `d348c54c19a6338cb6e644e839487b1f881af1dd`. Linux quality and all
174 Wine reference cases passed. The five new fixtures account for ten
Debug/Release reference receipts and 336 exact scalar observations; their
complete PE bodies and identities are reviewed in the observation report.

The [Dev job](https://github.com/RecastIR/forge/actions/runs/48086312518/job/147550495773)
passed 57 of 59 CTests. `compilation_scalability_summary` timed out at
30.0181 seconds and the strengthened `differential` timed out at 180.485
seconds. Both timed-out processes had empty diagnostic output; neither
reported a semantic mismatch. The separate `native` baseline/O2 test passed in
12.5445 seconds. Reset, architectural-observer and independent-reference CTests
passed in 0.272707, 0.112383 and 1.67568 seconds respectively. These successes
do not discharge either timeout. The unchanged BUILD summary test uses a
temporary synthetic Git repository, so a cold fetch of main's historical objects
does not explain its empty first-test output.

Because the native suite failed, its required tested-product `producer.json`
was not issued. Independent preparation nevertheless completed in 4.237614
seconds and published validated inputs. Both ordinary and control target
captures retained 464 completed Unicorn observations, zero native commands and
14 native case/configuration outcomes marked `not-run`. Their whole-receipt
validation rejected the missing target-tool setup. Those original diagnostics
are preserved unchanged; no native target execution or successful injected
code-generation control is inferred from them. In particular, the requested
failure injection was **not reached**.

The separate
[Windows reference job](https://github.com/RecastIR/forge/actions/runs/48086312518/job/147561684377)
completed all seven cases and **464 observations** in 3.687 seconds despite
the failed Dev job. Its receipt passed the existing full input/context,
committed-source, command, observation and artifact validators. Windows Server
2022 x64 and Python 3.12.10 are recorded in that receipt. This establishes
reference execution independent of a failed native producer; it is not the
required deliberate target-stage-failure experiment or passing qualification.

The Dev environment recorded macOS 26.7.2 on ARM64, Xcode 26.6, Apple Clang
21.0.0, SDK 26.5, LLVM 23.1.5 and Python 3.12.10. The fresh reset helper measured
0.053643 seconds per 96-input batch on that host. That measurement, together
with the successful ordinary native test, does not justify treating a
180-second differential timeout as expected overhead.

The [Sanitize job](https://github.com/RecastIR/forge/actions/runs/48086312518/job/147550495835)
also passed 57 of 59 CTests: `differential` repeated the 180.02-second timeout,
and the unchanged `runtime_contract` returned failure with its guest-thread
lifetime-contract diagnostic. No AddressSanitizer report or individual failed
predicate was emitted. The BUILD summary test passed in this producer. The
runtime failure is an unresolved existing runtime-test result, not an
established instruction defect or a reason to alter production semantics here.
The preset job was cancelled while queued and supplied no analysis result.

The regression gate correctly failed. All seven required named observations
remain failed/incomplete because native ordinary-suite evidence is missing,
despite validated Wine references. The independent reports rejected the original
unstructured target-setup receipts. CPU.3b.1's two named obligations remain
outstanding. The Windows job's successful independent capture did not execute
its unrelated existing reference probes, whose prerequisite tested Dev product
was unavailable; their missing evidence is preserved by the gate.

All six original downloaded ZIP digests were verified before extraction and
retention under `guest-instruction-qualification/evidence/`. Readable JSON copies
preserve the exact archive-member bytes, including the Windows receipt's CRLF.
The original CPU.3a ledger and receipts remain unchanged.

| Artifact | ID | ZIP bytes | SHA-256 |
| --- | ---: | ---: | --- |
| `cpu3c-reference-inputs-a1` | 16181511728 | 12,608 | `aaaad767c4de21ef5b982bb70ec0960259a1ab7f1526b1c769766c0dabf938b3` |
| `cpu3c-target-outcomes-a1` | 16181581645 | 8,754 | `bd0b5a2126e041b461a62c43364ea8327f755b367222a7bdc288bcb7c56494a0` |
| `cpu3c-windows-reference-a1` | 16180878988 | 3,515 | `ca336a789810122049adba69d845e77d834ecdf7ff194e22b5dea504363eea45` |
| `native-diagnostics-dev-a1` | 16179638992 | 56,592 | `23ac2ab15bfe45daedd2eeedbc0d79249e3c59bc13cf831646af1e8cf664fe3f` |
| `native-diagnostics-sanitize-a1` | 16182109395 | 57,524 | `d24a0a3134dbbef63b73f4115031fa9528de6889334f393702cf7549d9e0d990` |
| `regression-coverage` | 16182808088 | 137,790 | `b71386c9cac6666350604b2a2c846484e58fb6b35b4729e65722041035e885af` |

The retained filenames use the prefix `cpu3c-run405-`; the Windows readable
receipt is `windows-cpu3c-run405-a1.json`. The ordinary and unreached-control
receipt hashes are respectively
`4be7d65b6ad103a1e30eab09a478a21a87151b0ec2bf68ef822114c1ff03c5b9`
and `a151a94b9b43d2048639e26ff7629b0b8313e8dbc7888b394bc550768e427fe8`.
The completed Windows receipt hash is
`cf7266511b1d2de5371e5ce11716c4693491641b99e1d48e59d1f851d26f3ac9`.
The producer checkout remains distinct from any follow-up implementation.

The follow-up records a missing tested producer as an explicit unavailable setup
dependency, with no native commands or observations. Ten added controls require
that distinction and reject invented native results, artifacts, producer identity
or an unexecuted injection. The ordinary differential driver now flushes each
reference-batch start, retains separate batch timing rows in existing diagnostic
artifacts, and emits a diagnostic traceback at 150 seconds if stalled. It keeps
the 180-second CTest limit, all 9,520 inputs, fresh instances and both native IR
comparisons. Timings stay outside deterministic behavioral output. No BUILD
test or production instruction behavior was changed to address the first run.

Inspection of the pinned Unicorn Python binding then established a concrete
resource-lifetime issue in the new completion hook: ctypes callback cycles
retained retired engines after `hook_del` until cyclic garbage collection. The
follow-up reserves an unmapped completion page and validates RIP/RSP without
registering a callback. All 16 real controls pass; an eight-call weakref control
with cyclic GC disabled establishes immediate engine release. A separate local
9,520-input campaign completed correctly in 6.327 seconds with zero retained
engines. This fixes the demonstrated retention, while its causal relationship
to the hosted timeout remains unproven until the next run. The initial committed
measurement receipt is retained unchanged and labelled with its original hook
implementation; fresh hosted measurements will describe the updated helper.

A final comparator-path review found that the independent Unicorn wrapper kept
a failed status but discarded an already captured mismatching observation. The
wrapper now retains its raw output, exit status, observation count and boundary
metadata, and labels the actual difference `semantic-mismatch`. A direct
wrapper control uses the real comparator and verifies that both the reference
mismatch and an earlier target failure survive; complete qualification remains
rejected. This is a diagnostic-retention correction, not an instruction-semantic
failure or a change to the comparison policy.

### Follow-up hosted attempt

[Run 410, attempt 1](https://github.com/RecastIR/forge/actions/runs/48095251672)
tests PR head `0e090d51f4f337fb4c48fb757d76d7e89a2225ac` at actual merge
checkout `739317360b467ab867bfc66e6315d80637b33b00`. The source predates
the final comparator-retention correction described above. Its
[Sanitize job](https://github.com/RecastIR/forge/actions/runs/48095251672/job/147582022021)
passed 58 of 59 CTests with zero skips. The only failure was the unchanged
`compilation_scalability_summary` timeout at 30.0192 seconds, again with empty
test output. `runtime_contract` passed in 5.09148 seconds.

The strengthened `differential` passed in 30.7319 seconds, retaining all 35
cases and 272 inputs per case. Its deterministic output separately records
9,520 fresh-reference observations, 9,520 baseline comparisons and 9,520 O2
comparisons. All 35 reference batches have paired start/completion records;
their elapsed times sum to 4.156568 seconds, with a median of 0.114518 seconds
per 272-input batch. The separate formula-backed `native` passed in 27.5988 seconds;
`codegen` passed in 16.7119 seconds. Reset/lifetime controls, architectural
controls and the 49 independence controls present at that source passed in
0.369608, 0.111649 and 1.41594 seconds respectively. The reference timeout did
not recur after the hook-lifetime correction; this run is not an isolated
performance experiment establishing the cause of the earlier timeout.

The full Sanitize CTest invocation took 1,061.56 seconds. Its suite failure
still prevents a tested Sanitize product and the downstream ordinary comparison
from being issued. Passing individual CPU tests does not turn that producer
or the overall qualification gate into a pass. The
[preset job](https://github.com/RecastIR/forge/actions/runs/48095251672/job/147580485320)
passed the Release/Xcode configurations, their fixture/CLI checks, layout checks
and macOS static-analysis gate. Its exact producer and analysis records are
retained separately; it is not a substitute for the failed Sanitize producer.

The [Dev job](https://github.com/RecastIR/forge/actions/runs/48095251672/job/147582021938)
also passed 58 of 59 CTests, with the same sole BUILD timeout at 30.0133
seconds and empty output. Its complete suite took 501.10 seconds. The
`differential` passed in 16.3858 seconds, including all 9,520 fresh-reference,
baseline and O2 observations; reference batch durations sum to 3.507432 seconds.
The separate `native` and `codegen` tests passed in 13.5919 and 6.77285 seconds.
No semantic mismatch was reported by either native producer.

Both target pilot captures correctly retain `target_setup.status=unavailable`
for the missing tested Dev producer. Each preserves 464 completed Unicorn
observations, all 14 native case/configuration rows as `not-run`, and zero
native commands or artifacts. Full owner validation now accepts these as
valid incomplete captures, while `--require-complete` rejects them. The
requested code-generation failure injection was again not reached, and
`--require-control` rejects it rather than counting a setup failure as the
deliberate experiment. The separately completed Windows capture contains all
464 observations and passes full payload/context and complete-reference
validation.

The existing evaluator and hosted regression gate preserve these distinctions.
The ordinary reference successes do not replace missing native Debug/Release
evidence, and all seven required named ordinary claims remain failed/incomplete.
The original two CPU.3b.1 hosted acceptance checks are still outstanding. The
Windows executable-reference job was skipped without a tested native product;
its absence is not hidden by the successful independent CPU reference job.

The BUILD summary still selects the same 157 tests from six unchanged test
modules at the run's source. Its first test creates a small synthetic Git
repository from unchanged BUILD producer/profile files; no CPU.3c fixture or
retained archive is consumed. A local instrumented first-test execution took
0.205 seconds and issued 78 Git subprocesses. The empty hosted output cannot
identify an import, a specific subprocess or another blocked operation. The
follow-up adds verbose test names and a one-shot traceback at 25 seconds to
the existing invocation, with all assertions, subprocess behavior and the
30-second CTest limit unchanged. All 157 tests pass locally with these
diagnostics. Its shared CMake identity is included in the pending observation
contract transition; the change does not repair or waive the BUILD failure.

The following original artifacts were digest-verified before retention. The
diagnostic ZIP includes the complete JUnit output and per-reference-batch
timings; the timing ZIP retains the producer's stage outcomes. Both retain
their original bytes under `guest-instruction-qualification/evidence/`.

| Artifact | ID | ZIP bytes | SHA-256 |
| --- | ---: | ---: | --- |
| `native-diagnostics-sanitize-a1` | 16187561687 | 59,912 | `65d997b037d09e86521282b7d068cca5348e927cb9e5292bcd6c85cfecc30393` |
| `native-timings-sanitize-a1` | 16187237287 | 19,144 | `ac107996f8ed85763228dc45ffaf6d6ae3c76ae51318b7f67483b481b1e4dfd3` |
| `quality-presets-a1` | 16188820750 | 4,480 | `4e759f77d57bc9f8d12413dadfb388ccf297bba42a4f1cd09cbfe9f6dd83de14` |
| `native-diagnostics-dev-a1` | 16189660863 | 58,971 | `edfec097332c76a91b89437cbb3fd7bea7067e63f578c1f4b7f3cd0cd08f5b8e` |
| `native-timings-dev-a1` | 16188636582 | 19,117 | `c21f54e6e256e5ea63d0a795cf409f2b514514727913993b6806fb3c3faaef7c` |
| `cpu3c-reference-inputs-a1` | 16188737725 | 12,611 | `75b8ff474d2d386a3da14aad24e2851d0a215873016e0a0b2aeb5de299f5d08e` |
| `cpu3c-target-outcomes-a1` | 16188428251 | 9,076 | `a2e4c6c427462158690f163dc15ac29c975bc0d10be9958e89fa305d4249c1a7` |
| `cpu3c-windows-reference-a1` | 16188546808 | 3,492 | `6512d1d216f31626041da2449d0e5a575f6d047189aff5f647f11c10372bc185` |
| `regression-coverage` | 16187828341 | 258,444 | `b95589d442dc9f5670f9417802d9d387f038dbadd838a441362d82341a1e27dd` |

### Run 415: completed independent capture and original failed-target experiment

[Run 415, attempt 1](https://github.com/RecastIR/forge/actions/runs/48109164427)
tests PR head `9a77c1da94ca5a9f9171ae19a5656d05d6d34a49` at actual merge
`969e0cd0d7c79149a04904da04ae337d6fc43312`. The
[Dev producer](https://github.com/RecastIR/forge/actions/runs/48109164427/job/147631326293)
passed all **59 CTests with zero skips**, then passed the ordinary Release
and negative suites. Its `differential` passed in 17.3753 seconds, `native`
in 15.9176 seconds and `codegen` in 9.74896 seconds. All original 35 cases and
272 inputs per case remain present. Reset/lifetime, architectural and the
50 independent-reference controls also passed.

The unchanged BUILD summary completed all 157 tests in 26.609 seconds
(26.7793 seconds as measured by CTest). The one-shot 25-second diagnostic fired
after 118 tests had completed, while historical BUILD evidence validation was
resolving an assembly-input path through `Path.resolve`. Another 39 tests
completed afterward. This records near-limit evidence processing in a passing
run, not an identified cause of the earlier empty-output timeouts. The
diagnostics did not change assertions, subprocess behavior or the 30-second
limit. Earlier failures remain retained.

The ordinary independent capture now completes all four required
configurations. Every complete configuration contains seven cases totaling
464 input observations. The full owner rehashed all 50 ordinary target
artifacts and all 48 control artifacts, validated the prepared EXE/DLL context
and source bindings, and independently checked the original command and stream
relationships.

| Configuration | Nominal outcome | Deliberate-control outcome |
| --- | --- | --- |
| Baseline native | Seven completed cases, 464 observations | Six completed cases, 400 observations; `cpuq_alias8` failed at codegen |
| O2 native | Seven completed cases, 464 observations | Seven completed cases, 464 observations |
| Unicorn | Seven completed cases, 464 observations | Seven completed cases, 464 observations |
| Native Windows x64 | Seven completed cases, 464 observations | The same independently captured Windows observations remain available |

The original failure is the explicitly marked
`forge-baseline/cpuq_alias8/codegen` injection. Its recorded Python subprocess
exits **97**, and no baseline alias8 link or execution command is fabricated.
The same case independently completes O2 and reference execution. The strict
control validator passes; `--require-complete` correctly rejects the control.
This is a testing control, not a discovered production miscompilation.

The existing evaluator returns **0** for nominal Darwin plus Windows evidence,
with no validation failures, no missing required configuration and
`incomplete=false`. The seven original instruction forms remain **partial**
because their other architectural obligations are unchanged. Control plus
Windows returns **2**: the AH form is **failed** because its baseline codegen
failed, while successful control executions retain their actual execution
status without adding positive semantic qualification. Source applicability
is unchanged at the captured merge. No historical receipt is used as a
substitute for current execution.

The five new Release architectural cases independently pass baseline and O2
comparison: 168 outputs per configuration, **336 target outputs**. Including
the original `flag_add` and `shift_dword` observations gives 402 target
outputs across 14 variants. The existing per-case owners also validate all
14 selected Debug/Release Wine receipts and their 402 reference outputs,
exact PE identities, complete function bodies, manifests, streams and current
observation contracts. This is Release target evidence; Debug target execution
remains missing in attempt 1.

Both the preset and Sanitize jobs were **cancelled while queued**, without
executing their checks. All Windows/Wine jobs completed successfully, including
the existing executable-reference job. The regression gate remains failed for
the missing macOS producers and Debug ordinary evidence. CPU.3b.1's successful
combined hosted acceptance is still outstanding. The failed/cancelled jobs were
requested again on the same head through the existing workflow retry mechanism;
no runner allocation policy, job definition or required gate was changed.

These original artifacts and readable receipt bytes are retained under the
existing evidence directory. The reference subset is explicitly derived from
the verified original fixture archive and supports the selected seven-case
review, not a complete fixture-suite replay; its selection and exact member
preservation are documented in the [architectural report](cpu3c-architectural-observations.md).

| Artifact | ID | ZIP bytes | SHA-256 |
| --- | ---: | ---: | --- |
| `native-timings-dev-a1` | 16191675893 | 27,951 | `1f405b4746f0ca732f355f15bdab9e764a3546fc21938af0f7e0624f460c4bcc` |
| `cpu3c-reference-inputs-a1` | 16190789426 | 12,602 | `ae6d352ef12444bfd13b8e5f5e44103cbcc8224f3c8c2bb41ae84aee359839e4` |
| `cpu3c-target-outcomes-a1` | 16190692485 | 210,910 | `1ad71d239a013f320b0ea8dc00cbba0ab0c80dd9dc4c4b3bc94ddc0cf5d0c212` |
| `cpu3c-windows-reference-a1` | 16191087397 | 3,503 | `f81874d2778c5f1c7ae03ae96a8a749de4914d70d75709b85c097160eee0d595` |
| `macos-arm64-differential-release-a1` | 16192171265 | 1,815,199 | `e568d10eac5b84cb513134d7cafae71613375b9ed667cf2f39be5ff60c0b8363` |
| `regression-coverage` (attempt 1) | 16189819808 | 262,495 | `15927f3d6ae478ae7e477f2bb5da4f15d2b28c89b3abb512369bf5c6b3d9051b` |
| Selected reference extraction from `windows-x64-inputs` | source 16188773540 | 1,480,011 | `81571b70ede9127f7a335a6e4024eb789240151cc0db962092cef10aafd710c7` |

The complete original fixture ZIP was 17,190,495 bytes, SHA-256
`9f939022ad89ea327ddabf2aabb507558eece1acf42bc35966acf0f18aab3438`.
The derived extraction preserves 60 original members totaling 3,626,176
uncompressed bytes, including complete selected PE containers, original
reference streams/receipts, and both unchanged build metadata/checksum files.

## Measured costs and limits

| Operation | Observed local cost |
| --- | ---: |
| Current hook-free helper, 96-input batch, median of three | 0.060607 s |
| Independent fresh reset baseline, same follow-up batch | 0.068378 s |
| Context plus stack reset, same follow-up batch | 0.020641 s |
| Explicit GPR/flags/stack reset, same follow-up batch | 0.022265 s |
| Current reset comparison overhead, 96 observations | 0.000037 s |
| Current retained reset measurement record | 9,339 bytes |
| Initial helper with completion hook, original captured batch | 0.102166 s |
| Original x64 observer and seven compiled mutant controls, including harness compilation | 1.669892 s |
| Retained x64 observation/control receipt | 46,604 bytes |

The run 410 Dev host measured the same 96-input reset comparison with three
samples per strategy. The selected hook-free helper took 0.037963 seconds;
its final comparison took 0.000018917 seconds. The independent strategy
measurements separate the following components (independent medians need not
sum exactly):

| Strategy | Setup | Reset | Execution | Observation | Total | Mismatches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh per input | 0.037931 s | 0.001291 s | 0.015102 s | 0.003508 s | 0.059215 s | 0 |
| Legacy batch reset | 0.000198 s | 0.000613 s | 0.005653 s | 0.001204 s | 0.007775 s | 95 |
| Context plus stack reset | 0.000245 s | 0.000802 s | 0.006561 s | 0.001297 s | 0.009011 s | 0 |
| Explicit GPR, flags and stack reset | 0.000245 s | 0.003263 s | 0.006623 s | 0.001228 s | 0.011595 s | 0 |

The independent pilot's run 410 capture costs are separately recorded:

| Capture | Elapsed capture time | Recorded commands or reference batches |
| --- | ---: | ---: |
| Validated input preparation | 5.407612 s | 0.441989 s |
| Ordinary Darwin, target setup unavailable | 3.067982 s | 0.234528 s for 464 Unicorn observations |
| Requested control, target setup unavailable | 1.473536 s | 0.167647 s for 464 Unicorn observations |
| Native Windows reference | 3.047000 s | 0.625000 s for 464 observations |

Preparation commands separately measured LLVM identification (0.030893 s),
shared-object assembly (0.112121 s), EXE linking (0.278185 s) and DLL linking
(0.020790 s). Capture elapsed time also includes provenance validation and
wrapper work that these command timers do not separately attribute. The four
capture durations sum to 12.996130 seconds of work across producers, not
end-to-end CI wall time. Target translation, baseline/O2 compilation and native
pilot execution were **not attempted** and have no measured costs in these
receipts. The successful function-level CTest durations above cannot substitute
for those missing per-stage measurements.

The three original CPU capture ZIPs total 25,179 bytes and retain all 11 input,
reference and outcome files (136,010 uncompressed bytes). Including the
diagnostic, timing, preset and regression archives, the nine retained run 410
ZIPs occupy 445,247 bytes. Six readable record copies add 125,442 bytes.

The completed run 415 pilot supplies the previously unavailable target-stage
measurements. The following ordinary-capture times are sums of actual command
durations for seven cases; they are not isolated instruction latency:

| Operation | Recorded duration |
| --- | ---: |
| Validated input preparation, total | 4.955470 s |
| Shared target harness compilation | 2.154650 s |
| Guest translation | 0.372409 s |
| Baseline IR verification | 0.281555 s |
| Baseline code generation | 0.382029 s |
| Baseline native linking | 1.017811 s |
| Baseline execution, 464 inputs | 0.066423 s |
| O2 IR optimization and verification | 0.285362 s |
| O2 code generation | 0.270276 s |
| O2 native linking | 0.834408 s |
| O2 execution, 464 inputs | 0.154435 s |
| Unicorn initialization, execution and capture, 464 inputs | 0.262143 s |
| Ordinary target capture, total | 13.029441 s |
| Deliberate-control target capture, total | 5.955757 s |
| Windows reference batches, 464 inputs | 0.688000 s |
| Windows capture, total | 3.391000 s |

Both pilot target configurations explicitly use `llc -O=2` and the shared
`-O2` harness. Baseline IR runs `opt -passes=verify`; O2 runs
`opt -passes=verify,default<O2>,verify`. The ordinary five-case fixture builds
use their separate existing rules: `opt -passes=default<O2>` for optimized IR
and `llc -filetype=obj` with no explicit optimization-level argument for either
variant. No unoptimized-machine-code claim is made for either baseline.

Host compiler/SDK identification accounts for 2.715398 seconds in the ordinary
pilot capture. A further 4.232542 seconds covers unsplit source/input validation,
hashing, comparisons and orchestration. Comparison time is not independently
instrumented there. Windows batch timings include child-process startup. The
ordinary and control captures share a host with different warm-up conditions;
their timing difference is not a controlled performance comparison. Preparation,
ordinary target and Windows sum to 21.375910 seconds; adding the deliberate
control gives 27.331667 seconds of accumulated capture work, excluding reset
measurements and CI provisioning/build time.

The five new Release fixture builds separately record 1.169 seconds summed
across baseline build measurements and 1.509 seconds across O2 builds. The full
ordinary Release stage took 55 seconds with four workers. These artifacts do
not separately time each selected case's translation, execution or comparison;
the [architectural report](cpu3c-architectural-observations.md) records those
limits and per-case build values.

Run 415's selected reset helper took 0.049788 seconds per 96 inputs, including
its validation and copied observations. Comparison took 0.000019875 seconds.
Its three original independent-capture ZIPs total 227,015 bytes and preserve
1,557,617 uncompressed bytes, including all target executable/IR payloads and
the original failed-target control. Ordinary-suite and selected-reference
storage costs are separately listed above.

The current local reset capture uses published producer
`0e090d51f4f337fb4c48fb757d76d7e89a2225ac`. These are separate bounded samples;
the before/after timing difference is not a controlled causal speedup estimate.
Rejected reuse alternatives are measurements, not qualified general reset
implementations. Hosted pilot receipts separately record assembly/linking,
translation, baseline verification, O2 optimization, native code generation,
execution, evidence size and total duration. Reset measurements also run inside
the existing Dev producer. No whole-ISA throughput or large-sequence estimate
is inferred from these small batches.

## Reproduction

Use the provisioned repository toolchain and exact current revision. The
ordinary CTests and existing hosted regression gate execute the new consumers.
The standalone controls also run locally:

```sh
python3 -B tests/integration/test_unicorn_reference.py
python3 -B tests/differential/test_architectural_observations.py
python3 -B docs/research/guest-instruction-qualification/test_independent_reference.py
python3 -B tests/differential/test_qualification.py
python3 -B tests/differential/test_qualification_evidence.py
python3 -B tests/differential/test_coverage.py
python3 -B tests/differential/qualification.py --structural-only --base-ref origin/main
python3 -B docs/research/guest-instruction-qualification/validate_evidence.py
git diff --check origin/main
```

Independent capture commands, exact outcome classes and retained failed-target
reproduction are documented in the [independence report](cpu3c-reference-independence.md).

## Memory and resource safety

Each reference call owns its emulator and mappings. The reserved completion
page remains unmapped; exact stop-address and final-stack checks need no Python
callback. Returned observations are copied immutable values with no borrow into
a retired engine, and the lifetime control verifies release without cyclic GC. Every batch gets fresh output directories, and
subprocess captures have bounded deadlines. The input validator bounds PE
metadata and function extents before reading source bytes. Existing native
harnesses own guest invocation state; scalar projections borrow no production
context and introduce no retained runtime state.

Python and native Linux observer controls are not sanitizer evidence. The
existing macOS Sanitize producer remains responsible for its instrumented
compiler/runtime/native suite, and its actual outcome must be recorded separately.

CPU.3c.1 retains producer bytes only for repeatable parse/identity validation;
Forge and tool contents are read, hashed and released without a retained borrow.
Command captures retain the existing 45-second deadline. The owner/adapter
control confines its Git repository, files and patched host declarations to a
temporary-directory scope with cleanup; it changes no global Git configuration.
Historical archive extraction checks the immutable archive hash before using
its members. These Python controls do not exercise instrumented native code.
