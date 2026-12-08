# IO.1b.1 historical capture contracts

This is an audit of the retained IO.1b producers and failure record. It does not
expand native coverage or turn an internally consistent failed experiment into a
successful one. The source audit remains pinned to
`2f27727a35f56a1d9977e38c3af7a4a58bffe594`.

## Audited producers and scope

The published producer `cd499a625a7c893a57c5d2d51e3e5991765d8aba`, corrected
Windows producer `a7b8dd72aa5e9e0f787724b67ce576fcf2bd82f6`, and archived local
producer `24d45a344e4a854b9370bf47aac42720afa3ce8e` use the identical capture
driver. The archived object inventory identifies the driver's same Git blob
`557f383cfc81c5cc2b650d72bf35ae9c905e6b66`; its original commit is restored
through the existing bundle procedure, not replaced with a published commit.

| Audited dependency | SHA-256 |
| --- | --- |
| capture.py | `b7d1023201fa155fa3eb9c38e6d628d505595f14edf4ef7d04683c3026060b6a` |
| evidence_revisions.py | `8ff0eb42e402e066e494a662a3c0c5a47f6ff358e5a9d9ae6cd035c1ca0b35f9` |
| Windows identity helper | `176c1f2e8e88d17f41137073b45bc01e8e1c10a1a24f5afb3ca07b4d42946a6e` |

[historical_contracts.py](historical_contracts.py) explicitly admits that driver
contract. Fixture and predicate identities are independently selected by
[semantic-profiles.json](semantic-profiles.json). A new driver or helper hash
requires review even when the fixture and predicate are unchanged. The preserved
local model uses `c++`; the published model uses `g++`. Both are legitimate
values of the audited driver's compiler argument, with the same command policy.
The admitted local banners are Debian GCC 14.2.0-19; the new hosted model banner
is Ubuntu GCC 13.3.0-6ubuntu2~24.04.1 with executable `g++`. Compiler name,
identity-probe arguments, banner and build executable must agree. An unrelated
executable cannot borrow a retained GCC identity merely by changing all three
command arguments together. These compiler profiles are explicitly bounded;
an additional compiler/banner requires an audit.

Every retained completed command has a 60-second timeout and records elapsed
time, raw stdout/stderr, an integer exit code, its argument array, working
directory, and configured environment overrides. The validator reconstructs the
exact ordered inventory and native source/binary paths from that audited policy.
It checks compiler identity consistency, absolute native paths, exact build
flags, the permitted per-command exit codes, and finite nonnegative elapsed
durations. Boolean exit codes and durations are rejected. Native Windows requires the
audited `cl` compiler identity. Darwin probes must substantively match the
retained macOS 26.7.2/25G332, Darwin 25.6.0, Xcode 26.6, SDK 26.5 and Apple
clang 21.0.0 profile; nonempty but unrelated OS, SDK or compiler output is not
accepted.

The historical driver omits `timed_out` on completion. Omission and explicit
boolean false are accepted completed-command representations; zero, strings and
null are rejected. The original receipts are not rewritten to add metadata.

The environment dictionaries record configured overrides, **not the complete
inherited process environment**. Compiler, identity probes and build require
empty override dictionaries. Only sanitizer execution uses the recorded
ASAN/UBSAN/LSAN override set. No reconstruction of unrecorded inherited variables
is claimed.

Instrumentation must match the exact historical declaration, translation unit,
flags, execution options, receipt kind and scope. The recorded declaration is
“only the standalone fixture and executed paths; no Forge or system-library
instrumentation.” Native Windows is unsanitized. ASan/UBSan instrument only the
named model or Darwin standalone translation unit and exercised paths. Leak
detection is disabled; race detection and production Forge, system-library or
kernel instrumentation are not claimed.

## Failure stages and unavailable observations

A failure is qualified only under an explicitly audited failure contract.
The retained ledger contains one such failed experiment: the original Windows
closure-predicate rejection. Other failure categories are classified and
**rejected as unsupported/incomplete evidence requiring review**, rather than
being accepted because they carry a failure string.

The following inventory describes the boundaries that an additional audited
failure contract would have to establish. It does not claim those unretained
failure profiles were experimentally qualified.

| Failure category | Completed stages / potentially available evidence | Failing outcome and unavailable observations |
| --- | --- | --- |
| Source admission | Initial host metadata and any source identity actually obtained | Checkout mismatch, missing history or dirty-source rejection; no admitted build, execution or semantic observations. The driver may not yet have recorded all source fields. |
| Host/toolchain admission | Admitted committed source; completed host probes, if reached | Host mismatch, unsupported SDK/toolset, unavailable compiler or failed compiler identity probe; no build or native semantic observation may be inferred. |
| Compilation | Admitted source/host/toolchain and ordered compiler/build command prefix | Failed or timed-out build with raw diagnostics; no successful executable or execution observation may be inferred. |
| Execution failure or timeout | Successful build and executable identity, then execute command | Nonzero exit or timeout with available raw stdout/stderr; no successfully decoded complete semantic result is assumed. |
| Output decoding/structure | Successful execution, available raw stdout/stderr | Decode/structure rejection; normalized rows and their digest are unavailable when assignment was not reached. |
| Semantic validation | Successful source/host/compiler/build/execution and successfully decoded observations | Raw digest and exact typed normalized agreement are mandatory; the audited original predicate must reject for the recorded reason. This does not count toward required successful profiles. |

The original producer leaves its stage label as `execute` while checking runtime
diagnostics and decoding output. Therefore that label alone cannot distinguish
execution failure, timeout and decoding failure. A future admitted record in this
category must also establish its actual command outcome, exception diagnostics,
and which normalized fields were available. No metadata is manufactured to
resolve that ambiguity. Unknown stage labels or unregistered failure identities
produce explicit rejection.

## Original Windows closure discovery

[evidence/windows-closure-predicate-failed.json](evidence/windows-closure-predicate-failed.json)
is bound to the authoritative ledger, exact original producer and source hashes,
the native Windows x64 host, SDK/toolset/compiler, successful compiler/build/
execution stages, and the original workflow event. For this retained record,
Windows Server 2022 Datacenter build 20348.5870 and compiler 19.44.35230 are
checked explicitly.

[historical_windows_v1.py](historical_windows_v1.py) is the **exact audited original
predicate**, copied as a reviewed local module. Its SHA-256 remains
`4ccf543d0960568f7505b9ad3e33217a33e7b04e336bfb5f6c1fd2c70299e13b`.
The historical validator never imports arbitrary code from a recorded Git
revision. The profile allowlists this static module and verifies its digest
before invoking its predicate.

The raw execution reports IO-O06 closure error 109, while explicit cancellation
reports 995. The original IO-O06 clause expected 995, so evaluating that original
predicate must yield exactly
`ValueError: IO-O06.packet_error: semantic mismatch`. The receipt must retain
`status: failed` and `failure_stage: semantic-validation`. The original predicate and original Windows producer are reserved for this
failed evidence contract independently of mutable ledger names and paths.
Promotion is rejected even when both statuses are changed, failure fields are
removed, the ledger identity is renamed, and raw/normalized closure observations
are coordinated to satisfy the original 995 hypothesis.

A separately pinned corrected observation predicate checks all nine native
scenarios and their allowed characterizations, including the observed closure
109. It supplies substantive observation checks for the rows after the original
predicate's early rejection; it does not replace that original pass/fail
predicate. The later successful Windows receipt remains a distinct capture under
the corrected predicate. Neither observation establishes general Windows closure
semantics outside the qualified fixture and configuration.

## Versioned model validation

Historical model receipts select `bounded-lifecycle-v1` through their recorded
fixture/predicate hashes. Their outcome summaries remain checked, and no
per-schedule transition traces are attributed to them. New model receipts select
`bounded-lifecycle-traces-v2`; the trace implementation and predicates are
described in [lifecycle-model.md](lifecycle-model.md).

`--require-profiles` retains the original five successful profile requirements.
`--require-model-traces` additionally requires release and sanitizer captures
under the strengthened contract. With `applicability`, that flag also requires
both trace captures' recorded source scopes to be unchanged at the requested
revision. Historical evidence remains valid when its current source scope has
changed.

## Corruption controls

[receipt_controls.py](receipt_controls.py) adds IO-EN01–IO-EN09 and IO-EN18–IO-EN23
to the retained receipt controls. Raw and normalized coordinated changes update
the raw digest, and each full-record control serializes its changed receipt and
recomputes the enclosing ledger digest. A rejection must match its intended
validation layer. The report includes the concrete reason for every control.

IO-EN24 exercises the audited producer-contract selector directly with an unknown
driver identity. It is reported as an isolated selector test: an earlier source
digest mismatch in the full provenance path is not counted as evidence that the
selector works. Additional controls reject every unsupported failure category.
Positive controls preserve omitted completed-command timeout fields, accept
explicit boolean false, and retain the audited Debian `c++`/`g++` argument
variation, without altering retained receipts. Additional compiler controls
reject nonsense identity output and coordinated executable substitution; Darwin
controls also reject unrelated OS/SDK probe observations. Existing model,
Windows and Darwin semantic controls and legitimate variations remain enabled.

The final revision's executed results, capture registration and preservation
checks belong in the package validation record and PR completion report. This
contract document does not substitute for that final validation.
