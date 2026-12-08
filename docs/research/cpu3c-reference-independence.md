# CPU.3c — Independent reference execution

Implementation baseline: `20b0d8d984ec8a35e253c034d59194d252bf93bb`, which contains
merged CPU.3b/CPU.3b.1. This document describes the independent capture path; it does not
reinterpret the original CPU.3a receipts. The original
[seven-function catalog](guest-instruction-qualification/README.md), 464 vectors,
formulas, encoded specimens, v1 producer, capture ledger and historical replay
remain unchanged.

CPU.3c.1 continues from reviewed `c972ba3dcb74f35a3fcce82c573ff9d62c903637`
after integration with main `7cfd438fa77baa7feff14261b03a206b8738ffe5` in
`f686b2a071684f612f9a61afbb0aa65c2ef4b71d`. Fresh captures use the explicit
v3 input/receipt contract described under
[independent prerequisite validation](#cpu3c1-independent-prerequisite-validation).
The run 415 and earlier receipts retain their original v2 interpretation and
limitations; no missing operation or tool query is added to historical evidence.

CPU.3c.2 continues from reviewed `94b59030edcda53481ba9521767f5ae56b4ece2c`.
Before implementation, integration commit
`38433040f53943675b29cdb310a39443f8d43976` incorporates main
`f7d9e7ea27f207ab4211fbd38c323e2362dbf0e5`, including PATCH.0. The correction
binds schema applicability to reviewed producer source identities and makes
the existing hosted path explicitly require v3; it introduces no new schema.

CPU.3c.3 continues from reviewed `2e53ea617050cf922422372b8e369127352b8916`
after integration with main `d506ded76d20c8575bbf78373a9eb147659e0770` in
`52c0496be060472d6a319441e162e6340c15a2ad`. It corrects recognition of the
actual pinned LLD release format and preserves failed preparation diagnostics.
The [investigation and validation record](cpu3c-implementation.md#cpu3c3-native-llvm-version-identity-integration)
separates verified macOS archive facts, actual Linux query results and the
unavailable original hosted query receipt. Producer-schema applicability and
instruction qualification scope remain unchanged.

## Decision and data flow

The existing `pilot.py` now has a bounded `independent` action. Preparation
produces the exact guest executable and its sibling reference DLL before any
Forge invocation. Target and reference consumers each validate that prepared
input and retain their own outcome. A target result is never an input
prerequisite for a native reference run.

The original `forge.cpu3a-input.v2` record binds the committed producer/source scope,
original input catalog and exact comparison policy, LLVM tool identities,
assembly and link commands, generated artifacts, full images and their export,
unwind, section, entry and instruction-body identities. The existing
`forge.cpu3a-pilot.v2` capture extension retains separate per-case outcomes and
commands. These are local research records under the existing pilot owner,
not a new differential runner or instruction-support registry. The existing
qualification evaluator and adapter consume them.

Preparation deliberately performs no Forge inspection, analysis, admission or
lifting. It uses the existing `pe_layout.Layout` fixture reader to validate the
small original containers. It accepts only AMD64 PE32+, the seven original
exports with exact recorded function extents, readable executable nonwritable
bodies, and the original no-entry DLL relationship. Import, relocation, TLS,
delay-import and all other directories except exports and exception metadata
must be absent. Forwarded exports, unexpected unwind records, incomplete spans
and altered entry points are rejected.

Equal bytes alone are insufficient. The context proof is limited to the
original reviewed assembly: registers, private local stack memory and one
branch wholly within its function. Its exact source and aggregate body-set
fingerprints are checked independently of the claimed image digests. It has no
image-relative data reference, external address or call, relocation-dependent
operand, DLL entry callback or TLS action. Both containers are linked from the
same recorded object and their actual bytes and execution contexts are
revalidated by every consumer. The distinct EXE/DLL image bases are retained,
not normalized into an assumed equal address space. Different initial image
addresses are valid for these bodies because no selected computation observes
those addresses. Any source/body change requires a newly reviewed context
profile; a digest refresh cannot extend this profile.

The fingerprints are an input restriction, not a successful observation. The
implementation does not reuse the historical pilot's results as new evidence.

## Independent execution and actual outcomes

On Darwin ARM64, Unicorn observes the prepared executable before target setup.
The original fresh-VM pilot observer remains the reference implementation for
this path: one VM per input, known GPR initialization, RFLAGS=2, private stack,
100-instruction budget, expected return sentinel and final RSP. The independent
path continues attempting the target even when a reference case fails.

The existing tested native Dev producer supplies Forge. Each case is lifted
once. Its baseline and optimized variants then run separate verification,
code generation, linking and execution stages. Failure of baseline code
generation does not skip an otherwise valid O2 attempt; O2 is recorded only
when its own commands execute. A shared lift failure records that failure for
both dependent variants. Later cases still run. The selected settings are:

| Configuration | IR processing | Native code generation | Harness |
| --- | --- | --- | --- |
| `forge-baseline` | `opt -S -passes=verify` | `llc -O=2 -filetype=obj` | Apple Clang C++20 `-O2` |
| `forge-o2` | `opt -S -passes=verify,default<O2>,verify` | `llc -O=2 -filetype=obj` | Apple Clang C++20 `-O2` |

Baseline therefore means baseline **IR**, not unoptimized machine code.
The original pilot used llc's default code-generation optimization; v2 records
it explicitly.

Windows x64 validates the prepared EXE/DLL artifacts and source identity, then
uses the original short-lived `windows-worker` and `ctypes` invocation contract.
It receives no target receipt. The supplementary Linux x64 mode reuses the
original GNU assembler, System V-to-Win64 bridge and native pair harness. It
checks its assembled function bodies against the validated guest bodies before
executing. Linux results do not establish Windows loader behavior or Darwin
translation correctness.

The actual outcomes are `completed`, `failed`, `semantic-mismatch`, `timeout`,
`unavailable` or `not-run`. Every selected backend/case has a record. Native
commands retain their arguments, exact input, exit status, stdout, stderr and
elapsed time, including unsuccessful executions. A nonzero exit is not
silently reclassified as a semantic mismatch or discarded. The aggregate is
failed whenever a selected required configuration does not complete. A passing
reference cannot make that aggregate pass.

A missing tested native Dev producer is an unavailable **setup dependency**.
The capture records `target_setup` with the exact requested Forge/producer path,
revision, role and actual `FileNotFoundError` from reading `producer.json`.
Both native configurations remain `not-run`; no native command, result,
artifact or validated producer identity may accompany this state. Unicorn is
validated using its own input and pinned reference profile. Every attempted
native stage still requires the full tested Dev producer, toolchain and native
host contract. A requested failure injection which never reached its stage
cannot satisfy `--require-control`.

The first hosted attempt at merge revision
`d348c54c19a6338cb6e644e839487b1f881af1dd` exposed this distinction: the Dev
producer receipt was absent, all native pilot stages remained unattempted, and
the ordinary/control captures retained 464 completed Unicorn observations each.
The independent Windows capture completed and its original receipt passes
owner validation. The original Darwin receipts predate the structured setup
record and retain their original validator rejection (`independent target tool
paths missing`). They are preserved unchanged as failed diagnostic captures;
they do not establish the intended injected code-generation control. The new
setup record is emitted only by fresh captures, never reconstructed into those
historical receipt bytes.

## Execution and source validation

The new branch in the existing `execution_evidence.py` checks the prerequisite
sequence and actual command for each outcome. Both successful and failed
execution records bind their input, exit, streams and elapsed time. A failed
record must identify an actual unsuccessful command at its stated stage; a
reason string alone is insufficient. A successful row requires all its own
build and execution stages and the named artifact identities. Missing baseline,
O2 or reference records are rejected rather than inferred from a sibling.

The v2 validator reuses the existing reviewed `applicability.validate_darwin`
requirements for the exact native Dev producer, run and source revision,
Darwin/ARM64 product, LLVM 23.1.5 archive, native compiler, SDK/deployment
relationship, and Unicorn 2.1.4 package/core/default-model policy. Preparation
owns the LLVM assembler/linker identities and version query; target execution
owns the optimizer/code-generator content identities and host queries. The
CPU.3c.1 review identified two limits: target setup failures beyond the recorded
missing-producer case could invalidate otherwise completed Unicorn evidence,
and v2 did not independently query the selected `opt`, `llc` or `lld-link`
versions. V3 establishes those facts directly; historical v2 records do not
establish them retroactively.

The execution receipt must retain the full prepared production-source scope,
producer digest, committed-source state and dirty-source inventory. Removing a
compiler/runtime scope from a new receipt cannot bypass current-source
applicability. The independent producer inventory additionally binds the
execution-evidence and applicability validators used by the new path.

`verify-independent` validates the raw prepared artifacts and rehashes retained
target/reference artifacts from each receipt's directory. The in-memory
`validate_independent_receipt(..., artifact_directory=...)` API offers the same
payload check to consumers. Without that optional directory, its scope is
recorded stage/artifact relationships, not a claim that discarded payloads
were freshly rehashed. These records are reproducible capture evidence, not
cryptographic execution attestation.

## CPU.3c.1 independent prerequisite validation

### Contract versions and separate prerequisites

| Contract | Interpretation |
| --- | --- |
| `forge.cpu3a-pilot.v1` | Frozen CPU.3a/CPU.3a.1 producer, applicability and historical replay contract. |
| `forge.cpu3a-input.v2` with `forge.cpu3a-pilot.v2` | Original CPU.3c input and execution records, including run 415. Original validation remains available; newly required tool queries and Linux byte records are absent. |
| `forge.cpu3a-input.v3` with `forge.cpu3a-pilot.v3` | Fresh CPU.3c.1 captures with explicit native prerequisites, actual-tool version bindings and retained Linux text/bridge validation. |

The input and execution versions must match. A new receipt cannot upgrade an
old prepared input by changing its schema label. Every consumer still validates
the guest images, exact seven bodies, EXE/DLL context relation, original vectors,
comparison policy, source identities and preparation artifacts.

### Producer-bound schema applicability (CPU.3c.2)

The producer's reviewed source identity establishes the permitted contract
before either public owner or execution dispatcher selects a version-specific
validator. The input and receipt labels must agree with that result. Pairing
two matching labels or recomputing record digests cannot establish eligibility
for a weaker historical policy.

The existing `applicability.py` owner recognizes immutable reviewed fingerprints
of the contract-emitting `pilot.py`. Historical v2 additionally requires one of
the three reviewed complete eleven-file producer identities for runs 405, 410
and 415. V3 recognizes the reviewed CPU.3c.1 and CPU.3c.2 emitters and the
explicitly reassessed CPU.3c.3 diagnostic emitter. The policy lives beside the
existing applicability requirements;
there is no separate evidence registry or validator framework.

Recognition is based on exact source identities, not a commit-date cutoff,
ancestor relationship, current checkout version or a claimed producer-version
field. Merge, squash and later revisions containing unchanged applicable
producer sources therefore retain the same contract eligibility. A changed or
unrecognized emitter requires explicit review and a corresponding applicability
update. Missing or unknown producer-contract evidence is unavailable; it never
falls back to v2.

| Recognized producer | Input / execution schemas | Result |
| --- | --- | --- |
| Historical v2 | v2 / v2 | Eligible for original validation |
| Reviewed v3 | v3 / v3 | Eligible for strengthened validation |
| Reviewed v3 | v2 / v2 | Rejected: producer-to-contract mismatch |
| Historical v2 | v3 / v3 | Rejected: producer-to-contract mismatch |
| Either | v2 / v3 or v3 / v2 | Rejected: schemas do not match the applicable producer contract |
| Unknown | Any / any | Unavailable; no positive qualification |

Producer-contract recognition does not replace source integrity or execution
validation. Full input validation still checks all recorded source digests and
production scopes against their committed Git revision. The hermetic path for
retained records may explicitly omit Git replay, but still checks the immutable
reviewed producer fingerprints, input/receipt relationship and original
execution invariants. That narrower check does not establish current source
applicability or fresh qualification. Missing historical Git objects remain
missing evidence when full replay is requested; current files are never used
as substitutes.

The current hosted nominal and deliberate-control commands pass
`--require-independent-contract v3` to the existing qualification evaluator.
Both hosted control-owner checks also pass `--require-contract v3` to
`pilot.py verify-independent`. Thus even a genuine, internally valid v2 capture
with unchanged source applicability cannot satisfy current v3 acceptance.
Historical inspection remains available without that fresh-contract requirement.
The adapter records recognized and required contracts separately from actual
execution outcomes and source applicability.

The principal downgrade control removes v3-only queries and prerequisite
records, changes both labels to v2 and recomputes affected digests while
preserving producer source identities, case observations and artifact
relationships. It establishes that the isolated legacy execution validator
accepts the resulting record, then checks that the public owner rejects it for
producer-to-contract incompatibility. A related control substitutes an
incompatible optimizer identity through the legacy path. These are synthetic
validation controls, not additional instruction-semantic evidence.

### Reference and native prerequisites

Unicorn validation reads its own pinned package/core/model and per-input
completion contract independently of native producer, compiler and SDK success.
Native validation requires a fixed ordered prefix of setup operations. These
are the prerequisites of this existing pilot, not a general execution-stage
framework or a new qualification-status owner.

| Native prerequisite | Retained evidence and failure boundary |
| --- | --- |
| Tested producer | Exact `producer.json` read; raw bytes permit parse and identity validation. Missing files, malformed contents and incompatible producer identities remain distinct. |
| Forge executable | Actual file identity must match the tested Dev product, source revision, platform and deployment profile. |
| Optimizer and code generator | Each actual `opt` and `llc` has its own file identity and `--version` command, checked against LLVM 23.1.5 and the provisioned native profile. |
| Host compiler | Actual `xcrun clang++ --version` command and compatibility with the tested producer. |
| SDK | Actual `xcrun --sdk macosx --show-sdk-version` command and deployment compatibility. |
| Native harness | Actual compilation command, streams, exit status or timeout. No guest lift or native execution may bypass it. |

File and identity operations retain structured evidence; unsuccessful
subprocesses retain their actual command records. The validator checks the
completed prefix, terminal outcome and absence of downstream execution. A
failure string without an operation or command does not prove an attempt.
Identity incompatibility is re-evaluated against the observed facts rather
than accepted from its reported category alone.

A valid failed setup remains readable together with independently valid
Unicorn observations. Both native configurations remain `not-run`, with the
exact setup outcome preserved separately in qualification provenance. This is
missing required target evidence, not a failed execution of every instruction.
Actual per-case native-stage failures retain their original failed outcomes.
Fabricated downstream execution or a contradictory setup record is rejected.
Invalid reference profile evidence is rejected even when native setup also
failed.

### Actual LLVM tools and the native producer

Preparation independently queries `llvm-mc` and `lld-link`; target setup
independently queries `opt` and `llc`. Each query binds the actual executable
path and content identity consumed by that stage. Exact version checks reject
an incompatible release even when every claimed digest is recomputed.

CPU.3c.3 recognizes the pinned LLD identity's upstream repository/revision
suffix, established from the verified archive and corroborated by an actual
release-tool query. LLD must report one complete `LLD 23.1.5` identity, either
plain, followed by exactly `(compatible with GNU linkers)`, or followed by
`(https://github.com/llvm/llvm-project <40-digit lowercase revision>)`.
The other LLVM tools require their single exact `LLVM version 23.1.5` line
within the ordinary multiline banner. Additional conflicting or malformed
identity claims, unrelated metadata, failed queries and nonempty stderr reject.
The [format investigation](cpu3c-implementation.md#established-format-and-original-hosted-evidence-limitation)
records which outputs were observed and which native facts remain unavailable.

The existing provisioning identity is the LLVM 23.1.5 macOS ARM64 archive,
SHA-256 `503de30ef90311e0b143623801b19af2250adac6d69faed65ad0051170202e3b`,
exported as `FORGE_LLVM_SHA256`. The native target must also match the tested
Forge producer's recorded LLVM archive and version. Preparation and target
records remain separate; the v3 validator does not assemble a synthetic v1
profile that substitutes the assembler's reported version for another tool's.
Installation paths may differ between preparation and execution. Each stage
must bind its own actual paths, commands and content identities.

Preparation retains selected paths, content hashes and the observed archive
identity on its receipt before a version query or policy rejection can fail.
Existing command rows keep raw streams and outcomes. A failed preparation
receipt is diagnostic only: it cannot stand in for validated `input.json`.
The existing CI uploads that receipt through a separate failure-only
diagnostic artifact, with no reference-consumer output. The authoritative
input artifact and all downstream execution gates still require successful
input preparation. The original run 440 receipt was not published and cannot
be reconstructed; the original job log and diagnostic archive remain preserved.

The existing baseline/O2 pipelines remain exact: verified baseline IR versus
`verify,default<O2>,verify`, with `llc -O=2` for both pilot variants. Substituting
one pipeline or an unbound executable rejects applicability. File hashes and
provisioning records preserve execution provenance; they are not a claim of
cryptographic execution attestation.

### Supplementary Linux specimen and bridge equivalence

V3 retains the extracted `text.bin` bytes and original `nm` symbol output.
Validation reuses the v1 `_linux_text()` checks to establish every original
symbol, offset and extent and the complete text identity against the validated
PE bodies. It independently binds the retained text bytes to that identity.
Malformed, duplicate or substituted symbols, bodies, extents and text hashes
are rejected.

Each attempted link also binds the original bridge source to its selected
probe: System V RDI/RSI map to Windows x64 RCX/RDX, the bridge reserves 40 bytes
for call alignment and shadow space, calls that probe and restores the stack.
The existing bridge bytes are reused. The retained bridge digest, link command,
executable identity and executed observation must agree. When artifact payloads
are supplied, the existing artifact path rehashes their actual bytes; without
payloads, validation establishes only the narrower retained-record relationships.

Linux remains supplementary x64 instruction-body evidence. It does not establish
Windows loader, exception or platform behavior and is not a fifth required
configuration. Valid unavailable supplementary observations remain visible
without making an otherwise complete four-configuration cohort incomplete.
An actual Linux mismatch still blocks successful qualification; invalid Linux
records are rejected rather than treated as absent optional evidence.

## Deliberate failure experiment

The selected control injects an actual process exit 97 at
`forge-baseline/cpuq_alias8/codegen`. The command retains the explicit
`deliberate-target-stage-failure` marker and the receipt identifies the requested
control. It is not a discovered Forge miscompilation.

`verify-independent --require-control` requires this exact baseline failure,
all other target cases/configurations completed, and independently completed
Unicorn observations. Windows executes the same prepared reference DLL in its
separate existing producer. The qualification adapter excludes positive
control observations from new semantic qualification while retaining the
actual failed target result. Reference failure and target failure remain
separate facts; neither replaces the other.

A control exits nonzero by design. CI must assert that exit and inspect the
exact failed outcome before declaring the control successful. A generic
`continue-on-error` or accepting any failed capture is insufficient.

## Reproduction in existing producers

Commit all relevant producer sources before capture. Use fresh output
directories. The baseline's pinned LLVM is 23.1.5.

```sh
python3 -B docs/research/guest-instruction-qualification/pilot.py independent \
  --mode prepare --llvm-bin "$LLVM_BINDIR" --expected-revision "$GITHUB_SHA" \
  --output "$RUNNER_TEMP/cpu3c-inputs"

python3 -B docs/research/guest-instruction-qualification/pilot.py independent \
  --mode darwin --input-directory "$RUNNER_TEMP/cpu3c-inputs" \
  --forge build/dev/forge --llvm-bin "$LLVM_BINDIR" \
  --expected-revision "$GITHUB_SHA" --output "$RUNNER_TEMP/cpu3c-target"

python3 -B docs/research/guest-instruction-qualification/pilot.py verify-independent \
  --input-directory "$RUNNER_TEMP/cpu3c-inputs" \
  --receipt "$RUNNER_TEMP/cpu3c-target/receipt.json" --require-complete --require-contract v3
```

Repeat the Darwin capture with a separate output directory and
`--inject-failure forge-baseline/cpuq_alias8/codegen`, assert exit 1, then verify
that receipt with `--require-control --require-contract v3`. Download the complete input directory
in the existing Windows reference job and run:

```powershell
python -B docs/research/guest-instruction-qualification/pilot.py independent `
  --mode windows-reference --input-directory cpu3c-inputs `
  --expected-revision $env:GITHUB_SHA --output cpu3c-windows
```

The Windows step must be eligible based on successful **preparation**, even
when target execution failed. Existing reference requirements and the overall
regression gate remain mandatory. CPU.3b.1's live hosted successful acceptance
is not inherited from its merge; its disposition remains in the main
qualification implementation report.

## Local validation and remaining evidence

The following original CPU.3c results remain historical. CPU.3c.1 and CPU.3c.2
control counts and current validation outcomes are recorded separately in the
[implementation report](cpu3c-implementation.md#cpu3c2-producer-to-contract-applicability).

At implementation time, the local Linux host provided Python, GNU `g++`, `as`,
`objcopy` and `nm`. It did not provide the pinned LLVM toolchain, Forge's Darwin
native binary or a Windows environment. No native Darwin or Windows result is
claimed from this host.

- `python3 -B docs/research/guest-instruction-qualification/test_independent_reference.py`:
  **50 passed**. These are explicitly test-only synthetic provenance and
  orchestrator controls, not additional successful instruction observations.
- `python3 -B docs/research/guest-instruction-qualification/test_validate_evidence.py`:
  **27 passed**, including unchanged original receipts, producer replay,
  selected cohort and failed historical captures.
- Python compilation and `git diff --check`: passed for this implementation.

The controls exercise input-source/context mutation, imports/relocations/TLS,
forwarded exports, wrong extents/entry/permissions, different sibling objects,
changed generated source and artifacts, per-variant failure independence,
missing configurations/references, fabricated failures, wrong failing-stage
commands, mislabeled injection, incorrect raw failure streams, source-scope
removal, changed native architecture, and contradictory emulator profiles.

The retained hosted run 410 uses producer merge
`739317360b467ab867bfc66e6315d80637b33b00`. Both Darwin captures pass full
input/payload/source and actual-outcome validation as **incomplete** evidence:
the tested Dev product is unavailable after a required BUILD timeout, all 14
native case/configuration rows remain `not-run`, and all 464 Unicorn
observations completed. The separately completed Windows receipt passes
`--require-complete` with 464 observations. It is usable independently of the
failed native producer.

The requested control's code-generation injection was not reached.
`--require-control` therefore rejects it, and the required original injected
target-stage-failure experiment remained pending at that attempt. Neither receipt contains a
native command or target artifact. The existing qualification evaluator exits
2 for ordinary plus Windows and control plus Windows, with no validation
failures and explicit incomplete accounting. At the captured source, ordinary
reference observations pass while both native configurations remain missing;
the control retains successful reference execution without adding positive
qualification. The seven historical selected forms remain partial.

Prepared inputs, both target receipts, the Windows receipt, reset timings and
the original hosted qualification reports are retained byte-for-byte in the
`cpu3c-run410-*` archives and readable records under the existing evidence
directory. The [implementation report](cpu3c-implementation.md) lists original
artifact IDs, digests, measured costs and all hosted outcomes. Fresh evaluation
against subsequently changed sources requires reassessment; the retained
run's source validity is not rewritten to imply a current-source pass.

### Completed run 415 experiment

Run 415 uses actual merge `969e0cd0d7c79149a04904da04ae337d6fc43312`.
Its Dev producer passed all 59 required CTests and issued the tested-product
record. The nominal capture then completed seven cases and 464 observations
separately in baseline native, O2 native and Unicorn execution. The independent
Windows capture completed the same seven cases and 464 observations without
consuming a successful target receipt. Full input, source, payload, command and
observation validation accepts all four required configurations.

The original deliberate control now reaches the exact
`forge-baseline/cpuq_alias8/codegen` stage. Its explicitly recorded Python
injection exits 97. The baseline alias8 link and execution never occur;
the remaining six baseline cases complete 400 observations. All seven O2
and Unicorn cases complete 464 observations each, and the separate Windows
capture remains applicable. All 48 retained control artifacts rehash correctly.
The failure is an intentional testing control, not a production miscompilation.

The owner accepts nominal evidence with `--require-complete` and the control
with `--require-control`. It rejects complete-success validation of that control.
The existing qualification evaluator, evaluated at the captured merge, returns
0 for nominal plus Windows (`incomplete=false`, no validation failures or missing
required configurations) and 2 for control plus Windows. The nominal original
forms remain partial for their other obligations; the control's AH form is failed.
Passing control executions retain their actual execution status but provide no
additional positive qualification. No optional Linux result is invented.

The original `cpu3c-run415-inputs-a1.zip`, `cpu3c-run415-target-a1.zip` and
`cpu3c-run415-windows-a1.zip` are retained alongside readable receipt copies.
They contain every prepared image and target IR/object/executable needed by
the existing owner, totaling 227,015 compressed bytes and 1,557,617 uncompressed
bytes. After extracting them into `inputs`, `target` and `windows` directories,
the existing commands reproduce the nominal and control checks:

```sh
python3 -B docs/research/guest-instruction-qualification/pilot.py verify-independent \
  --input-directory inputs --receipt target/ordinary/receipt.json \
  --receipt windows/receipt.json --require-complete
python3 -B docs/research/guest-instruction-qualification/pilot.py verify-independent \
  --input-directory inputs --receipt target/control/receipt.json --require-control
```

Both commands returned zero for the retained captures. The main implementation
report records per-stage translation, baseline/O2 compilation, execution,
reference and evidence-storage costs. These complete pilot captures do not
discharge missing ordinary Debug/Sanitize or preset checks: both macOS jobs were
cancelled while queued in attempt 1, and their same-head retry remains separate.

## Ownership and limits

The capture driver owns subprocesses and generated files. The original native
pair harness and short-lived Windows worker own native execution. Each
Unicorn VM owns one input's architectural state and mappings and is discarded
at the end of that invocation. The observation boundary and scalar ABI are
unchanged. There is no new runtime owner, guest context, production observer,
resumption API or instruction semantics.

Preparation reads local immutable snapshots and validates bounded PE spans
before slicing. It never executes invalid provenance or substitutes an
unrelated image. Native assembly/control tests are not sanitizer evidence;
native Dev/Sanitize validation remains the responsibility of the existing
hosted producers.
