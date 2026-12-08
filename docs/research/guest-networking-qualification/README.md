# NET.1 networking qualification

This package contains isolated native characterization and a sequential ownership
model. It does not implement guest networking, prove production synchronization,
or certify a translated instruction sequence. The
[architecture report](../guest-networking-architecture.md) owns the proposed
networking decisions; MEM, EXEC, CONC, IO and RTP retain their existing authority.

NET.1a strengthens lifecycle guard necessity, execution diagnostics and Go
build-input provenance. The [review disposition](net1a-review.md),
[schema 3 model](model-v3.md), and [source-inventory contract](source-inventory.md)
describe those corrections. Original captures and their narrower historical
contracts remain preserved.

## Reproduction and qualification levels

The driver uses the Go standard library; no package download is needed. The
module retains its Go 1.23 language declaration. Use installed Go 1.26.5 on PATH
for the checks below: capture and source/receipt validation select that exact
toolchain, including when a trimmed driver has no embedded GOROOT. Run from the
repository root:

```sh
go -C docs/research/guest-networking-qualification/tool test ./...
go -C docs/research/guest-networking-qualification/tool vet ./...
go -C docs/research/guest-networking-qualification/tool run . self-check
go -C docs/research/guest-networking-qualification/tool run . model
```

A development invocation is not historical qualification. New authoritative
model capture uses the committed single-file `bootstrap/launch.go` entry and
the explicit Go environment in the [source-inventory recipe](source-inventory.md).
Commit its producer first. The launcher inspects the complete eligible package
inventory, builds the capture driver from the explicit manifest, records that
build separately, and then invokes capture. Direct `go run . capture` is no
longer an authoritative entry. The model executable has its own explicit build
command and binary identity. Output and driver-build directories must be fresh
and separate. Unrelated documentation edits do not grant or revoke source
admission; selected working inputs must match their exact committed bytes.

Retained profiles are `windows-release` (Windows AMD64), `darwin-release` and
`darwin-asan` (Darwin ARM64), `linux-portability` (Linux AMD64), and `model-go`.
Linux results never satisfy Darwin or Windows gates. `darwin-asan` instruments
only `native.cpp` and exercised paths, with AddressSanitizer and UBSan, immediate
undefined-behavior termination and `detect_leaks=0`. It makes no LeakSanitizer,
race, Forge, system-library or kernel instrumentation claim. The Go model is
unsanitized and has no native networking effect. NET.1a recaptures only the model;
the new launcher is deliberately bounded to that consumer. Future native
recapture requires a reviewed invocation/hosted recipe for the selected producer
contract; the retained original recipes remain historical evidence.

`capture` writes one self-contained `receipt.json`: exact producer revision,
source hashes, native profile and ABI, recorded host/toolchain environment,
ordered commands with argv/cwd/configured environment/timeout/exit/stdout/stderr,
executable digest, typed normalized observations, and the actual outcome/failure
stage. A successful specimen execution requires zero exit, no timeout, complete
valid stdout and **empty execution stderr**. Host and compiler commands retain
their separate diagnostic contracts. Unexpected execution diagnostics preserve
raw stdout/stderr and any independently valid observations, with the new
`execute-diagnostics` failure stage. Successful API error fields retain their immediate raw values; they are
not assumed to be meaningful success-status outputs. Native scenarios flush
complete JSONL rows immediately. Failed execution retains the observed prefix
and diagnostics rather than inventing rows for unexecuted scenarios.

The executable digest records the built object identity; the executable itself
is not committed. Receipts preserve configured overrides and selected relevant
inherited variables, not a reconstruction of the entire inherited environment.
Offline source/receipt checks cannot independently authenticate that a remote
runner executed the recorded commands.

## Authoritative retained evidence

The versioned [capture ledger](captures.json) names every retained receipt,
including failures, its exact digest, identity, outcome, profile and producer.
[Producer contracts](contracts.json) separately allowlist inspected historical
producer source scopes and their applicable workflow. Native source, driver,
model, semantic predicates, module and exact active hosted workflow are checked
against the original Git objects. Darwin scopes also pin `cmake/ci_host.py` and
the native-test, native-setup and LLVM composite actions that establish its
host environment. An unknown producer is not admitted merely
because a receipt names it. Preserve original producer history after squash
merges. Do not replace an original producer with a squash commit.

After inspecting a newly retained receipt and its producer, registration is:

```sh
go -C docs/research/guest-networking-qualification/tool run . register \
  --receipt ../evidence/CAPTURE/receipt.json --ledger ../captures.json
go -C docs/research/guest-networking-qualification/tool run . validate \
  --ledger ../captures.json --self-check --require-native --require-strengthened-model
```

`register` rejects a substituted producer, malformed commands or observations
before adding the ledger entry and contract. It does not declare missing native
profiles satisfied. `validate` reconstructs the receipt inventory below
`evidence/`, rejects duplicate IDs/paths, unregistered receipts, missing files,
symlinks, substituted digests and ledger/receipt outcome disagreements. Native
success requires the original registered hosted event. The event head must be
the source producer; the synthetic merge must have the recorded base and head
as its two direct parents in that order. The exact workflow ref must identify
`refs/pull/<recorded-number>/merge`; the job must match its profile. Workflow and
composite-action policy bytes at the event merge must match the audited producer,
so an unrelated workflow override cannot borrow its source identity. The run
ID/attempt/job, repository, event, PR number, workflow ref and base SHA remain
separate identities. Git history must contain the synthetic merge object for
that check; fetch and retain it when collecting artifacts.

`--require-native` retains its original requirement for successful Windows
release, Darwin release, Darwin ASan/UBSan and model captures.
**`--require-strengthened-model` additionally requires a successful schema 3
model under the named strengthened Go producer contract.** The original schema 2
model cannot satisfy that gate. Both flags are required for NET.1a publication.
An empty ledger or missing profile fails;
failed capture integrity never supplies a successful capability gate. The
native scenario inventory and semantic acceptance rules are described in
[native-scenarios.md](native-scenarios.md). The
[original NET.1 validation record](validation.md) preserves the historical native
results. The [NET.1a validation record](net1a-validation.md) records the new model,
current qualification, preservation checks and publication status.

### Independent hosted provenance

[hosted-provenance.json](hosted-provenance.json) joins every hosted ledger receipt
to separately collected GitHub run, job and artifact responses and the original
artifact ZIP. The capture process does not write these provider records. Exactly
one manifest entry is required per hosted receipt; unused or duplicate capture
entries are rejected. Local model/Linux captures require no invented hosted
metadata. Registration also requires this binding before accepting a native
hosted receipt.

Each entry uses this schema; paths are relative to this package:

```json
{
  "capture_id": "the exact receipt capture_id",
  "receipt_sha256": "SHA-256 of the exact retained receipt bytes",
  "run_id": 48085463811,
  "run_attempt": 1,
  "job_id": 147544625381,
  "artifact_id": 16177564521,
  "run_metadata": {"path": "provenance/CAPTURE/run.json", "sha256": "file digest"},
  "jobs_metadata": {"path": "provenance/CAPTURE/jobs.json", "sha256": "file digest"},
  "artifacts_metadata": {"path": "provenance/CAPTURE/artifacts.json", "sha256": "file digest"},
  "archive": {"path": "provenance/CAPTURE/artifact.zip", "sha256": "file digest"},
  "receipt_member": "receipt.json"
}
```

The top-level object is `{"schema":1,"captures":[...]}`. Collect the full
provider JSON responses from the relevant run/attempt, job list and artifact
list. Prefer the attempt-specific run and job endpoints when a run has been
retried; a latest-attempt response must not be relabeled as an older attempt.
Request enough results to retain the complete list (`total_count` must equal the
returned inventory). Download the selected artifact's original ZIP unchanged.
Inspect its member names: the Darwin multi-path artifact may contain
`net1-darwin-release/receipt.json` rather than a root-level `receipt.json`.
Copy that member's exact bytes into the registered receipt path, hash all five
files, and add the manifest entry before running `register`/`validate`.

Validation matches the provider's run ID/attempt, workflow, branch, PR number,
head and base, repository, job ID/name/profile, and runner label to the capture.
The capture step must have completed with the recorded outcome, and the
subsequent NET.1 upload step must have succeeded. The archive hash must equal
both its manifest digest and the provider artifact digest, and its byte length
must equal the provider's artifact size; its selected member must match the
exact registered receipt bytes. An enclosing CI run/job may
still be running or may fail later for an unrelated stage: neither circumstance
rewrites the independently completed native capture. Final repository CI remains
a separately reported gate. The maintainer's known ordinary-CI exception does
not turn a failed or unfinished regression gate into a pass.

Two focused controls coordinate changed receipt run/attempt fields, capture ID
and enclosing receipt digest, then require rejection against the unchanged
provider responses at the intended provider-binding layer. Tests also reject
substituted archive-member bytes, a contradictory archive size and a
contradictory capture-step outcome,
while accepting an independently successful capture inside a running or failed
outer CI job. Synthetic metadata used by those tests is explicitly test data,
not hosted execution evidence.

The ledger, provenance manifest and provider snapshots are reviewed committed
trust inputs. This catches missing metadata, accidental substitution and
coordinated reassociation that leaves the independently collected provider
records intact. It does not claim cryptographic execution attestation or the
ability to detect simultaneous malicious replacement of all those authorities.

### Historical command contracts and failed records

The validator reconstructs exact command inventories from a bounded profile.
It checks argument order, compiler selection, explicit SDK path, flags, source
and output paths, per-stage timeout, environment overrides and instrumentation.
Extra source inputs, recovery flags, swapped stages and a forged instrumentation
label fail. It checks substantive host/compiler outputs, including the selected
Windows VCTools 14.44.35207 / MSVC 19.44 / SDK 10.0.26100.0 profile and
Go 1.26.5. The inspected Darwin baseline requires Xcode 26.6 build 17F113,
SDK 26.5 build 25F70, Apple clang 21.0.0 (`clang-2100.1.1.101`), macOS 26
build 25G332 and ARM64. `DEVELOPER_DIR`, compiler and SDK paths must agree.
The compiler is `/usr/bin/clang++`, avoiding a different LLVM compiler on PATH.
Inherited sanitizer options are recorded and execution uses explicit options;
Linux portability cannot satisfy this native profile.

| Failure stage | Required retained facts | Qualification limit |
| --- | --- | --- |
| `build` | Complete successful host/toolchain prefix; exact build command; nonzero exit or timeout and raw diagnostic; no binary or observations | Preserves failed compilation; no native behavior |
| `execute` | Successful build and binary digest; exact execution command and failed status; all completed native rows satisfy their exact ordered prefix predicates; matching raw/normalized prefix | No full scenario inventory or successful profile |
| `semantics` | Successful execution; original complete-observation predicate rejects with the exact recorded reason; no successful normalized claim | Preserves the rejected experiment; changing the predicate requires a separately reviewed contract |
| `execute-diagnostics` (strengthened producer only) | Zero exit/no timeout, unexpected execution stderr, exact diagnostic failure classification, and matching independently validated complete model or native-prefix observations | Failed capture; never a successful profile. Invalid/incomplete observations remain raw evidence and require explicit failure-contract review. |
| Other or unrecorded stage | Receipt remains retained, but historical qualification rejects the unknown/incomplete contract explicitly | Requires an audited stage-specific extension; no blanket digest-only acceptance |

A partial malformed JSON line or incomplete model output is explicitly outside
the initial historical failure contracts. The receipt remains a failed capture;
it cannot be relabeled as a qualified failure by dropping the partial bytes.
Predicates are local inspected code, never code loaded and executed from an
arbitrary recorded commit. A materially changed historical predicate requires
preserving and selecting its original implementation before old semantic
failure receipts can be credited.

The first producer, `f4cfc249ea77f25c4431c8571d36a0ea489fad23`, has one
explicitly audited Darwin semantic-failure contract. Its native execution
completed all ten schema-1 rows, but its original H01 predicate required
`TCP_NODELAY` to be 0 or 1. The retained Darwin getter returned 4, the native
enabled-bit representation. Qualification pins the original specimen,
validator and driver hashes, requires the original failure stage/reason and
null normalized claim, validates all ten rows using the corrected typed
characterizations, and independently evaluates the original H01 rejecting
clause. A changed reason, later malformed row, missing row or replacement
Boolean value that would have passed the original guard is rejected. This
keeps the receipt failed; it does not satisfy a successful native-profile gate.
The same narrowly selected contract applies to the original producer's Darwin
release and sanitizer captures if both record that exact first failure.

The second producer, `1bb869aef76ee64ef7f4260243d65ec5bba1a964`, has a
separate explicit Darwin contract for its H02b peer-query rejection. Its
original predicate expected `getpeername` to fail with `ENOTCONN` (57);
the retained terminal-refusal observation instead returned `EINVAL` (22).
The corrected selected contract permits H02b's post-refusal peer query to
return either 22 or 57 only after independently establishing refusal through
the retained endpoint, readiness and connection-error observations. Pending
H02 still requires 57. Qualification pins the second producer's original specimen,
validator and driver hashes, requires its exact original failure reason and
null normalized claim, checks all eleven schema-2 rows, and independently
replays the original `return == -1 && error == 57` guard to prove the
recorded rejection. Changing this original failed receipt's peer error to 57
would remove its original rejection, so the historical control must reject
that change even though 57 is a legitimate current characterization outcome
after independently proven refusal. Later-progress and missing-row controls
also reject. Both release and sanitizer receipts retain failed status when
they match this contract; they cannot satisfy successful-profile gates.

Native row schema is also bound to the committed specimen. The exact first
specimen hash selects schema 1. The current inspected specimen declares
`constexpr int observationSchema = 2;`; every row must agree with that
source version. Schema 2 records the nonlistener connection observation with
neutral field names and an explicit pending/refused result, and adds the
separate Darwin H02b retained-port refusal scenario. Its Darwin inventory is
eleven rows; schema-1 Darwin history remains ten. Unknown source versions and
cross-producer observation-schema substitution fail closed.

Coordinated raw/normalized/digest controls deliberately exercise the receipt
and source-semantic layer through `validateBoundReceipt`. They do not claim
that changed receipt bytes pass the independent original-archive binding.
Provider run/attempt reassociation and ZIP/member controls test that separate
layer. The historical Darwin failure controls leave its normalized null claim
and failed outcome intact while changing raw rows and recomputing the receipt
envelope digest, so rejection must come from the audited failure contract.

The final validator also strengthens the Windows failed-connect readiness
predicate: the selected `select` observation must contain the exception bit
and no write bit. A direct native control and a coordinated raw/normalized/
digest control reject adding write readiness while retaining exception
readiness and the native refusal error. The published
`1bb869aef76ee64ef7f4260243d65ec5bba1a964` Windows receipt already records
exception-only readiness and passes this stronger check. This is a validator
correction against existing recorded fields; the native specimen, capture
commands, original producer identities, source maps and receipt bytes remain
unchanged. It requires revalidation of retained evidence, not native recapture.

## Sequential networking ownership models

The current strengthened contract is schema 3 (`network-lifecycle-v3`), described
in [model-v3.md](model-v3.md). It preserves the thirteen original scenario
families and adds two independently targeted schedules. Separate records retain
the original and replacement resource, native owner, binding, registration,
queued event, operation, notification and admitted memory identities. Actual
before/action/admission/after records receive independent causal replay and
identity-specific final-settlement validation.

The original schema 2 model (`network-lifecycle-v2`) remains unchanged in
`tool/model.go`, with its original authoritative receipt and controls. NET.1a
reproduces its narrower coverage: removing socket identity, registration identity
or notification-cutoff checks leaves the original thirteen schedules accepted.
Original M03 had no live replacement binding/registration, and M07 had no
otherwise eligible notification. That historical pass cannot establish necessity
of those guards and cannot satisfy `--require-strengthened-model`.

The new model rejects stale events while a replacement binding and registration
are live, qualifies registration replacement on the same socket, separates guest
slot reuse from native-number reuse after release, and completes an admitted
operation through its original resource and operand while replacement state
remains untouched. A matched completion-notification pair isolates process cutoff
without depending on a readiness registration. Producer-side guard omissions
must cause actual erroneous admissions before independent replay rejects them.
Valid replacement readiness and pre-cutoff completion remain positive cases.

The original prepublication schema-1 development capture stays archived under
`development/` and supplies no authoritative gate. All models remain bounded,
sequential logical experiments; none establishes native transport behavior,
concurrent synchronization, callback ordering, deadlock freedom, bounded native
drain or production Forge correctness. Detached logical event storage remains
separate from a native subscription borrower. The model does not impose a rule
that already queued Windows messages disappear after cancellation or close.

### Final Darwin recapture ordering

The last native producer keeps the same standalone C++ specimen as
`1bb869aef76ee64ef7f4260243d65ec5bba1a964` and records the reviewed post-refusal
peer-query contract. Its temporary CI recipe invokes the existing
`cmake/ci_host.py record`, then captures and uploads the native receipt before
the ordinary `native-test` composite runs. The same two Dev/Sanitize allocations,
qualified runner labels, Apple toolchain, loopback fixture, native commands and
profile gates apply. The ordinary build/test and regression steps remain intact.
This prevents an independent native specimen from waiting for the full Forge
build. The original after-build ordering remains pinned in the earlier producer
workflows. Windows already has its successful retained profile, so the completed
Windows capture trigger is removed; its recipe and exact historical workflow
remain retained. All temporary Darwin wiring is removed at final publication.
