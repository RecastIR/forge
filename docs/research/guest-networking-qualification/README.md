# NET.1 networking qualification

This package contains isolated native characterization and a sequential ownership
model. It does not implement guest networking, prove production synchronization,
or certify a translated instruction sequence. The
[architecture report](../guest-networking-architecture.md) owns the proposed
networking decisions; MEM, EXEC, CONC, IO and RTP retain their existing authority.

## Reproduction and qualification levels

The driver uses the Go standard library; no package download is needed. The
module supports Go 1.23+ for development; registered capture profiles require
Go 1.26.5, matching the committed hosted recipe. Run from the repository root:

```sh
go -C docs/research/guest-networking-qualification/tool test ./...
go -C docs/research/guest-networking-qualification/tool vet ./...
go -C docs/research/guest-networking-qualification/tool run . self-check
go -C docs/research/guest-networking-qualification/tool run . model
```

A development invocation is not historical qualification. To retain a capture,
commit the producer source first, then run the matching profile on that native
platform. The output directory must not already exist. The driver checks the
working source bytes against `git show HEAD:path`; unrelated research edits do
not affect producer admission.

```sh
go -C docs/research/guest-networking-qualification/tool run . capture \
  --profile linux-portability --output /absolute/new/capture-directory
```

Available profiles are `windows-release` (Windows AMD64), `darwin-release` and
`darwin-asan` (Darwin ARM64), `linux-portability` (Linux AMD64), and `model-go`.
Linux results never satisfy Darwin or Windows gates. `darwin-asan` instruments
only `native.cpp` and exercised paths, with AddressSanitizer and UBSan, immediate
undefined-behavior termination and `detect_leaks=0`. It makes no LeakSanitizer,
race, Forge, system-library or kernel instrumentation claim. The Go model is
unsanitized and has no native networking effect.

`capture` writes one self-contained `receipt.json`: exact producer revision,
source hashes, native profile and ABI, recorded host/toolchain environment,
ordered commands with argv/cwd/configured environment/timeout/exit/stdout/stderr,
executable digest, typed normalized observations, and the actual outcome/failure
stage. Successful API error fields retain their immediate raw values; they are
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
  --ledger ../captures.json --self-check --require-native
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

`--require-native` requires successful Windows release, Darwin release,
Darwin ASan/UBSan and model captures. An empty ledger or missing profile fails;
failed capture integrity never supplies a successful capability gate. The
native scenario inventory and semantic acceptance rules are described in
[native-scenarios.md](native-scenarios.md), while the actual retained results
belong in [validation.md](validation.md).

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
| Other or unrecorded stage | Receipt remains retained, but historical qualification rejects the unknown/incomplete contract explicitly | Requires an audited stage-specific extension; no blanket digest-only acceptance |

A partial malformed JSON line or incomplete model output is explicitly outside
the initial historical failure contracts. The receipt remains a failed capture;
it cannot be relabeled as a qualified failure by dropping the partial bytes.
Predicates are local inspected code, never code loaded and executed from an
arbitrary recorded commit. A materially changed historical predicate requires
preserving and selecting its original implementation before old semantic
failure receipts can be credited.

## Sequential networking ownership model

The authoritative model uses schema 2 (`network-lifecycle-v2`). The original
prepublication schema-1 development capture remains archived with its exact
producer under `development/`; it is excluded from authoritative profile gates.

The model separates process admission, socket-binding incarnation, acquisition,
native ownership, local connected capability, a monotonic external accepted
connection effect, read/write halves, admitted operation,
native terminal outcome, cancellation request, retained and active readiness
registration state, queued event targets, original
MEM generation, committed bytes, publication, notifications and final cleanup.
An original socket number and native descriptor can be reused for a replacement
without moving an old operation or registration to the replacement owner.

| Schedule | Actual ordered actions and disputed obligation |
| --- | --- |
| NET-M01 | Native accept, guest publication rejection, final owner destruction; the accepted connection existed before publication failed |
| NET-M02 | Native accept, process cutoff, denied binding publication, final cleanup |
| NET-M03 | Register and queue readiness with original binding/owner/registration identities, close old binding and stop registration admission, reuse socket/descriptor identity, reject the stale target, unregister, destroy old owner |
| NET-M04 | Write half-close while native owner and connected transport remain retained; close and final destruction are later |
| NET-M05 | Nonconsuming close failure leaves admission live; receive, publication, operation settlement, later consuming close |
| NET-M06 | Admit receive, remove initiating binding, request cancellation, native progress completes, original-binding publication, ownership settles |
| NET-M07 | Cutoff and binding removal precede cancellation/completion; committed progress survives, publication and notification are suppressed |
| NET-M08 | Replace memory generation before completion; preserve consumed bytes and reject publication into replacement storage |
| NET-M09 | Complete and publish an operation, deliver one registered notification, then retire registration and owner |
| NET-M10 | Admit a write before write half-close; preserve already admitted native progress and settle it independently |
| NET-M11 | Retained storage after close cannot authorize a new operation |
| NET-M12 | Reuse socket/descriptor number while an old operation survives; complete and publish through original identities |
| NET-M13 | Queue and deliver valid readiness while the original binding and registration remain admitted; positive counterpart to NET-M03 |

Every accepted native acquisition records an external accepted-connection effect
that survives publication rejection and final local owner cleanup. The
`connected` field describes the retained local capability; clearing it on owner
destruction does not undo the external connection.

Every event records the actual before/after state, admission decision, ordered
sequence, original process/binding/owner/operation/registration identities, and
the queued readiness event target. Replay checks those targets against current
incarnations and active admission; it also requires the positive delivery route.
Replay does not call the producer transition function. It checks exact schedule
inventory and independently reconstructs every state delta, so matching final
counters alone cannot qualify a trace. State labels are model symbols, not
observed native identifiers or an assertion that production encodings are fixed.

NET-M03 models rejection of a newly surfaced stale readiness event at the
registration/admission boundary. It has no Windows message-queue carrier and
does **not** prohibit a previously queued `WSAAsyncSelect` message from remaining
in a Windows queue after cancellation or close; that documented guest behavior
requires separate notification-policy qualification. Likewise, final owner
cleanup settles Forge-owned descriptors, buffers, callbacks and borrowers. It
does not claim that the kernel TCP stack must finish all later packet
transmission before a legitimate close or process-terminal return.

Twenty-one deliberate model corruptions reject reused socket/descriptor
association, retired-registration delivery, cutoff publication/delivery, MEM
replacement publication, lost/invented progress, half-close destruction,
consuming nonconsuming-close failure, premature/duplicate cleanup,
counter-preserving reordering/relabeling, storage-only admission, cancellation
mistaken for native completion, schedule substitution, queued event owner/binding
reassociation, rejection of valid readiness, and reversal of the already
accepted external effect. The unchanged model
is a positive control. Native semantic controls and full receipt command/source
controls are reported separately by `validate --self-check` so their validation
layer is explicit. Three additional native controls coordinate raw and normalized
changes, recompute the enclosing receipt/ledger digest, and exercise the same
ledger-bound validation path for stale readiness, UDP truncation and failed
connection classification.

This is a small, deterministic sequential model of proposed IO.1a/IO.1b
composition. It does not run Winsock, Darwin sockets, concurrent schedules or
production Forge. Native closure behavior, wait interruption, actual concurrent
linearization and MEM/EXEC integration remain consumer qualification gates.
