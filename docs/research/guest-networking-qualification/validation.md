# NET.1 validation record

This is the historical NET.1 publication record for reviewed revision
`51441f27fefc1b92aca82694b93d811118979075`. Its eleven-receipt inventory and
thirteen-schedule model describe that publication. Current model qualification,
the strengthened producer contract, preservation checks and publication status
are recorded in [NET.1a validation](net1a-validation.md). Later main-branch
workflow changes are not attributed to the original NET.1 task.

## Scope and completion status

The production audit is `20b0d8d984ec8a35e253c034d59194d252bf93bb`.
The final change scope is the documentation index and research package. Temporary
capture wiring remains preserved in its producer history; the working
`.github/workflows/ci.yml` has been restored byte-for-byte to the audited
baseline. Production Winsock APIs, runtime ownership authorities and the public
ABI are unchanged. The architectural decisions remain proposed for IO.2a.

The Windows x64 reference, Darwin ARM64 release, Darwin ASan/UBSan and
sequential lifecycle model profiles have successful registered captures. Eleven
receipts are retained: six passed captures and five failed captures whose
recorded stages receive substantive historical validation. The two Linux
successes establish portability only. Historical failures retain their original
outcomes and do not supply a successful native-profile gate.

**Publication qualification:** **passed**, with `--self-check --require-native`, exit 0 and empty stderr.
**Publication-head regression gate:** see [PR #71, section 16](https://github.com/RecastIR/forge/pull/71) for the exact final head, hosted run and conclusion.
These are independent gates. A successful standalone capture does not establish
production Forge correctness or completion of the enclosing CI run.

## Revision and event retention

The [source audit](source-audit.md) and [47-file manifest](source-audit.json)
pin the production inspection. IO.1a/IO.1a.1 PR #61, IO.1b/IO.1b.1 PR #64,
and FS.1/FS.1a PR #66 are merged dependencies at that baseline. Their exact
reviewed heads and merge identities are recorded in the audit; all three merges
were verified as ancestors. Research decisions remain proposed where their
own documents say so.

| Native producer | Synthetic PR event merge | Preserved event branch |
| --- | --- | --- |
| `f4cfc249ea77f25c4431c8571d36a0ea489fad23` | `80e59457e542be6b2f7a288acb42a5525884e9b7` | `evidence/net1-initial-event-80e5945` |
| `1bb869aef76ee64ef7f4260243d65ec5bba1a964` | `5ad2a758d5b99a99ef97a0bc3099c1f06210d600` | `evidence/net1-second-event-5ad2a75` |
| `4c8fdb42c71f4bb07a7f857620c34bd5ce498108` | `e647be18521fe1b70f71b3619fc9f5e550e9dec7` | `evidence/net1-third-event-e647be1` |

Each synthetic merge has the audited baseline as its first direct parent and
the corresponding producer as its second. The third event was fetched and its
parents checked; both successful third-producer receipts independently record
that same event.
The original producer Git objects and source maps remain preserved. A later
publication or squash revision must not be substituted for a producer identity.

The reviewed final verifier is
`43ede05cee009af0154f53ebd807b3791ee86d54`, committed after the descriptor-width
correction and before retention of the third producer's receipts. The final
ledger, producer contracts and hosted provenance inputs are bound separately by
their recorded digests. The report commit preserves the verifier object as an
ancestor. The exact publication-head identity and final hosted gate are recorded
in [PR #71](https://github.com/RecastIR/forge/pull/71), which remains unmerged,
so this document does not require its own future commit hash.

## Capture matrix

[The capture ledger](captures.json), [producer contracts](contracts.json), and
[hosted provenance manifest](hosted-provenance.json) are the authoritative
inventories. They retain exact receipt/source digests, commands, profiles,
outcomes, native observations and applicable provider metadata. Observation
counts below describe validated raw inventories; a full inventory does not
convert a semantic failure into a successful capture.

| # | Producer | Profile / receipt | Recorded outcome | Validated observations |
| --- | --- | --- | --- | --- |
| 1 | `f4cfc249ea77` | [Sequential model](evidence/model-f4cfc24/receipt.json), Linux AMD64 | Passed | 13 schema-2 schedules |
| 2 | `f4cfc249ea77` | [Linux portability](evidence/linux-f4cfc24/receipt.json), AMD64 | Passed; portability only | 10 schema-1 rows |
| 3 | `f4cfc249ea77` | [Windows release](evidence/windows-f4cfc24-failed/receipt.json), AMD64 | Failed execution, exit 2 | Exact completed prefix: NET-ABI and NET-W01 |
| 4 | `f4cfc249ea77` | [Darwin release](evidence/darwin-release-f4cfc24-failed/receipt.json), ARM64 | Failed semantics at H01; native exit 0 | All 10 schema-1 rows |
| 5 | `f4cfc249ea77` | [Darwin ASan/UBSan](evidence/darwin-asan-f4cfc24-failed/receipt.json), ARM64 | Failed semantics at H01; native exit 0 | All 10 schema-1 rows |
| 6 | `1bb869aef76e` | [Linux portability](evidence/linux-1bb869a/receipt.json), AMD64 | Passed; portability only | 10 schema-2 rows |
| 7 | `1bb869aef76e` | [Windows release](evidence/windows-1bb869a/receipt.json), AMD64 | Passed | All 11 schema-2 rows |
| 8 | `1bb869aef76e` | [Darwin release](evidence/darwin-release-1bb869a-failed/receipt.json), ARM64 | Failed semantics at H02b; native exit 0 | All 11 schema-2 rows |
| 9 | `1bb869aef76e` | [Darwin ASan/UBSan](evidence/darwin-asan-1bb869a-failed/receipt.json), ARM64 | Failed semantics at H02b; native exit 0 | All 11 schema-2 rows |
| 10 | `4c8fdb42c71f` | [Darwin ASan/UBSan](evidence/darwin-asan-4c8fdb4/receipt.json), ARM64 | Passed | All 11 schema-2 rows |
| 11 | `4c8fdb42c71f` | [Darwin release](evidence/darwin-release-4c8fdb4/receipt.json), ARM64 | Passed | All 11 schema-2 rows |

Rows 10–11 were captured in
[Forge CI 48100355342](https://github.com/RecastIR/forge/actions/runs/48100355342).
Their exact capture IDs are `darwin-asan-4c8fdb42c71f-run48100355342-attempt1`
and `darwin-release-4c8fdb42c71f-run48100355342-attempt1`. The original ZIPs,
exact receipt members and independent provider records are retained and validated. Linux runs never substitute
for native Darwin or Windows qualification.

The native host profiles pin Windows x64 MSVC toolset 14.44.35207 / MSVC 19.44 /
SDK 10.0.26100.0 and Darwin ARM64 macOS 26.7.2 build 25G332 / Xcode 26.6 build
17F113 / SDK 26.5 build 25F70 / Apple clang 21.0.0
(`clang-2100.1.1.101`). Capture orchestration uses Go 1.26.5. Receipts retain
exact identity command outputs and effective configured environment.

Darwin ASan/UBSan instruments only the isolated native specimen and exercised
paths, with `detect_leaks=0`, immediate sanitizer failure and no recovery.
It establishes no LeakSanitizer, race-detector, Forge, system-library or kernel
instrumentation claim. Native execution in a failed semantic capture remains
failed qualification even when its execution exits zero without sanitizer output.

## Historical failures and applicability

### Original Windows execution failure

The first Windows producer completed NET-ABI and NET-W01, then exited 2 with
`integer getsockopt (native_error=0)`. The old diagnostic does not identify
which option, return value or returned extent violated the helper assumption.
Qualification checks the exact successful build, execution status, diagnostic
and typed ordered prefix. It does not invent observations for the unexecuted
scenario inventory or infer missing query fields from a later capture.

The successful second Windows producer records one-byte returned extents for
four named Boolean queries offered four-byte storage. It retains the API
return, error, option identity, lengths, raw storage and decoded returned prefix.
Its W09 cancelled retained receive reaches terminal cancellation, keeps failed
query outputs explicitly invalid and demonstrates subsequent socket usability.
The native query writes zero into byte-count storage; that does not authorize
interpreting the output as a valid transfer count.

### Original Darwin H01 rejection

Both f4 Darwin captures execute all ten rows and fail the original H01
predicate requiring TCP_NODELAY to be zero or one. The recorded native enabled
value is four. The separately inspected XNU getter returns the option bit.
The same receipts distinguish a bound-nonlistener pending connection from an
asynchronous refusal: EINPROGRESS, empty readiness, zero SO_ERROR and ENOTCONN
do not establish connection success.

The explicit f4 historical contract pins the original specimen, validator and
driver hashes; requires the exact original H01 failure and null normalized
claim; validates all ten rows under the corrected characterization; and
independently reproduces the original rejecting Boolean guard. Replacing the
value so that the original guard would pass, corrupting a later H08 row or
removing an observation is rejected. Neither receipt is promoted to passed.

### Second Darwin H02b rejection

Both 1bb Darwin captures execute all eleven schema-2 rows and fail only the
original H02b peer-query predicate expecting ENOTCONN (57). Their retained
anchored-refusal observations return EINVAL (22). Current characterization
allows the two source-backed post-refusal peer-query phases, 22 or 57, only
after the separate endpoint-retention, exclusion, readiness and connection-error
checks establish refusal. Pending H02 still requires ENOTCONN. The inspected
source explains the distinction and possible close deferral; the capture does
not claim to have measured every valid scheduling phase.

The explicit 1bb historical contract pins its original three source hashes,
requires the exact original failure reason and null normalized claim,
validates all eleven rows, and independently replays the original -1/57 guard.
Changing the old failed receipt from 22 to 57 is rejected because it removes
that receipt's original rejection, although 57 is legitimate in current
post-refusal characterization. Later-progress and missing-row controls also
reject. Both historical outcomes remain failed.

[Native scenarios](native-scenarios.md), [upstream identities](upstream-sources.md)
and the [qualification contract](README.md) contain the source-specific details.
Unknown historical failure contracts remain unsupported rather than receiving
digest-only acceptance.

### Final validator changes and capture ordering

The final verifier strengthens existing-field checks without altering the native
specimen or historical receipt bytes: Windows failed-connect readiness must be
exception-only; Darwin/Linux native descriptor identities must fit the admitted
nonnegative signed-int representation; Windows SOCKET width remains separate.
Direct and coordinated controls exercise the relevant field relationships,
including raw observations, normalized observations and recomputed receipt
digests. The descriptor-width correction does not require native recapture.

The second and third producers share native.cpp SHA-256
`83b2a9878a9bdb046f3c204c28872545dae00887db22b43be8d353459dd5b986`.
The third producer changes semantic qualification and moves the temporary
Darwin capture before the ordinary native build in the same existing jobs.
It invokes the existing host recorder first, keeps native capture commands and
host profiles unchanged, and uploads the capture before continuing the build.
No additional macOS allocation is required. The Windows temporary trigger is
removed; its original workflow remains available in the historical Git objects.

## Final evidence validation and control results

Run from the repository root using the committed final verifier:

```sh
/workspace/scratch/64187f086668/review-tools/go/bin/go -C docs/research/guest-networking-qualification/tool test -count=1 -v ./...
/workspace/scratch/64187f086668/review-tools/go/bin/go -C docs/research/guest-networking-qualification/tool vet ./...
/workspace/scratch/64187f086668/review-tools/go/bin/go -C docs/research/guest-networking-qualification/tool run . validate --ledger ../captures.json --self-check --require-native
```

Verifier revision: `43ede05cee009af0154f53ebd807b3791ee86d54`.
Final historical-validation command exit and output identity:
exit **0**, status **passed**, `required_native: true`; the
[command record](checks/qualification-command.json) retains the exact argv,
verifier source hashes, input digests and execution timestamps.
Retained full output: [qualification-final.json](checks/qualification-final.json),
SHA-256 `4de9fa75ac50fe196da10ae9f1fdc9ef5504e33b4bcb03060d51e20e9d7ec52b`;
[stderr](checks/qualification-final.stderr.txt) is empty (0 bytes).
Validated ledger, producer-contract and hosted-manifest digests:


| Input | SHA-256 |
| --- | --- |
| `captures.json` | `cd6de4831039fa9a4ef9601ed1d90509a83a4e8ff0023265c12ac13feefc680a` |
| `contracts.json` | `e7f86068c85d6f2dc44fe5f9123a39ede97dd110f332713bbf50e01ab2288c64` |
| `hosted-provenance.json` | `57c9d9226cde3b84cba7336265ad444601d51a8afa41c5ce32a5322bc08cc2cd` |

| Control group | Observed count in final retained output |
| --- | --- |
| Receipt, historical command, source, platform and outcome | 118 |
| Native semantic | 108 |
| Coordinated receipt envelopes | 25 |
| Independent provider run/attempt | 16 |
| Historical failed-capture semantics | 12 |
| Sequential model | 22: 21 negative rejections and one accepted unchanged trace |
| Total / rejected / accepted | **301 / 287 rejected / 14 accepted** |

Counts are derived from the complete retained control array. Native positive
controls preserve ephemeral identity relationships, stream segmentation,
Windows unsigned SOCKET width and source-backed peer-query phase variability.
Their synthetic mutations are validator controls, not additional native executions. The independent model
validates thirteen ordered schedules and does not establish concurrent
synchronization or production correctness.

Every hosted receipt is independently joined to retained GitHub run, job and
artifact responses and the original ZIP. Validation checks run/attempt,
producer/head/base/PR/workflow, job and runner, capture outcome, subsequent
upload, archive size/digest and exact receipt-member bytes. It permits unrelated
enclosing CI work to remain running; it never uses that permission to waive the
final repository gate. The committed ledger, contract and provider snapshots
are reviewed trust inputs, not cryptographic execution attestations against
simultaneous replacement of all authorities.

## Completed repository checks

All twelve top-level Go model/validator tests and `go vet` passed at verifier
`43ede05cee009af0154f53ebd807b3791ee86d54`, using Go 1.26.5 on Linux x86_64.
[Retained verifier test output](checks/verifier-tests.json) records the exact
commands, platform, revision, exit statuses and raw outputs. The final historical
validation record separately binds this verifier to the completed retained-input
inventories; no later receipt is implicitly claimed to exist inside the verifier
commit.

The 47-file source audit matches its baseline objects, all three dependency
merges are ancestors, and the three development archive file hashes and retained
Git bundle validate. The original schema-1 development model stays excluded
from authoritative gates. The final relative-link check resolves all 65 local
references across eight research Markdown documents; no link check is
substituted for semantic qualification.

The local runtime-only build used CMake 4.5.1, GCC 14.2.0 and Debug:

```sh
/workspace/scratch/9fbb274d3252/net1-tools/cmake/data/bin/cmake -S . -B build/tmp/net1-runtime -DFORGE_RUNTIME_ONLY=ON -DBUILD_TESTING=ON -DCMAKE_BUILD_TYPE=Debug
/workspace/scratch/9fbb274d3252/net1-tools/cmake/data/bin/cmake --build build/tmp/net1-runtime -j3
/workspace/scratch/9fbb274d3252/net1-tools/cmake/data/bin/ctest --test-dir build/tmp/net1-runtime --output-on-failure
```

All five tests passed: runtime_contract, runtime_process_admission,
runtime_memory_qualification, runtime_sleep_adapter and runtime_c_smoke.
The [retained CTest log](checks/local-runtime-ctest.log) records the executions.
Existing warnings were not suppressed. No production source changed afterward.

The supported formatting fallback passed with clang-format 23.1.5:

```sh
PATH=/workspace/scratch/9fbb274d3252/net1-tools/clang_format/data/bin:$PATH /workspace/scratch/9fbb274d3252/net1-tools/cmake/data/bin/cmake -DACTION=format-check -DFORGE_RUNTIME_ONLY=ON -P cmake/quality.cmake
/workspace/scratch/9fbb274d3252/net1-tools/clang_format/data/bin/clang-format --dry-run --Werror docs/research/guest-networking-qualification/native.cpp
```

Full `make format-check` could not select a complete LLVM 23 installation
locally. Full local `make lint` requires the provisioned LLVM/preset compilation
database and was unavailable. Those limitations remain separate from the
passing supported runtime-only and explicit specimen formatting checks.

## Observed earlier hosted regression limitations

The second producer's [Forge CI 48092052839](https://github.com/RecastIR/forge/actions/runs/48092052839)
did not pass the repository regression gate. Its ordinary macOS development
and sanitizer CTest runs each passed 55 of 56 tests; both reported
`compilation_scalability_summary` as a timeout. The presets job separately
reported that a hosted runner could not be acquired after multiple attempts.
Each macOS job also carried GitHub's notice that capacity constraints could
increase queue times for macOS ARM64 runners.

These are separate observed facts. The runner-capacity annotations do not
establish the cause of the CTest timeouts. The timed-out entry and its 30-second CTest limit are unchanged from the
audited baseline. A focused Linux diagnostic ran its 157 Python tests
successfully; no retained native stack trace establishes the hosted stall.
Neither that diagnostic nor a speculative timeout increase converts the
macOS result into a pass. Historical
native receipts from that run retain their independently validated outcomes;
neither those receipts nor the annotations satisfy the final publication-head
gate.

## Publication gate and remaining limits

The dedicated research PR is [#71](https://github.com/RecastIR/forge/pull/71)
and must remain unmerged for architectural review. Its body records the actual
publication-head SHA, final CI URL and regression-gate result after publication.
That external publication record avoids a self-referential commit hash in this
file and is required before declaring NET.1 accepted. The gate must match the actual
publication head, independently of the native producer runs. Failed, canceled,
skipped or missing required jobs do not satisfy acceptance.

The publication procedure preserves the qualified final head and verifier
ancestor under `evidence/net1-qualified-publication` after the required gates
pass. PR #71 records the actual preservation and gate outcome; a pending or
failed result must remain labeled as such.

Qualification is bounded to the selected loopback profiles and recorded native
hosts. It does not qualify a production Winsock implementation, general
concurrent execution, arbitrary imported sockets, pending writes, IOCP/APC,
DNS/IPv6 extensions, native throughput or networking isolation. The source
audit, native characterizations, sequential model and production regression
results retain separate applicability. Remaining admission gates and cross-track
decisions are recorded in the architecture report; no unavailable evidence is
manufactured to close them.
