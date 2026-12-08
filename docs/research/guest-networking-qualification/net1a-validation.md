# NET.1a validation record

## Scope and revision identities

NET.1a corrects the three evidence findings in
[the review disposition](net1a-review.md). The starting reviewed revision is
`51441f27fefc1b92aca82694b93d811118979075`. The original production audit remains
`20b0d8d984ec8a35e253c034d59194d252bf93bb`.

During the correction, the maintainer merged main into PR #71 at
`f903bfa2c3422fcc4b28794a16a6c905869f66c4`, with parents `51441f27…` and
`7cfd438fa77baa7feff14261b03a206b8738ffe5`. That merge is preserved in the
correction's ancestry. It changed neither the networking package nor the runtime
sources used by the recorded local regression checks. Its unrelated workflow and
research changes are not attributed to NET.1a.

The first corrected producer was
`9b12d6a164404687d0150ed7fbbcfacb30792610`, retained at
`evidence/net1a-model-producer`. Its incomplete source-admission attempt is
described below. The successful follow-up producer and reviewed verifier is
`b7dafb6b1232479bf12e2825f3f1fdcc8d13e80a`, retained at
`evidence/net1a-qualified-model`. Its receipt identity and final source
applicability are recorded in the qualification section below.
The exact publication head and observed final-head CI status are recorded in
[PR #71](https://github.com/RecastIR/forge/pull/71), avoiding a self-referential
commit identity in this file. The PR remains unmerged.

NET-D01–15, NET-I01–18, the proposed architecture, bounded nonblocking IPv4
profile, named implementation gates and IO.2b candidate sequence are unchanged.
There is no production networking or authority change.

## Reproductions and corrected behavior

| Finding | Original result | Corrected qualification |
| --- | --- | --- |
| Lifecycle guard coverage | Five separately compiled variants of exact `51441f27…`—baseline, socket check omitted, registration check omitted, both identity checks omitted, and cutoff check omitted—passed all thirteen old schedules with identical actual trace digest `89cfbe1cf6c59933128dc4581c3f6fd8ed91e8705701d1d4bb04efb54b3a167a`. | Fifteen schema-3 schedules distinguish original/replacement resources, owners, bindings, registrations, operations and notifications. Socket, registration and cutoff guard omissions now cause actual improper admission and are rejected by independently coded replay. |
| Successful diagnostic-bearing execution | ASan and UBSan stderr injected into an otherwise valid retained Darwin sanitizer receipt passed the original command/semantic and recomputed-envelope layers. Original-artifact binding separately rejected the altered bytes. | Successful execution requires empty stderr. Diagnostic controls reach this exact predicate after recomputing envelope digests. Failed historical stages retain their original substantive validation. |
| Incomplete Go source scope | Both uncommitted and committed benign additional sources entered the original driver and model builds without entering recorded source identities. | A canonical explicit input manifest, complete eligible-file checks and separately built driver/model records establish the strengthened contract. Unknown versions, hidden eligible inputs and disconnected driver identities are rejected. |

Raw reproductions are retained in
[model reproduction](checks/net1a-model-reproduction.json),
[diagnostic reproduction](checks/net1a-diagnostic-reproduction.json), and
[source-scope development reproduction](development/net1a-source-gap/README.md).
The isolated source-reproduction producer `e6aa9aae581bed81f57bf222cf138220c3e157b8`
is retained in its Git bundle. Those development captures are not registered
native or strengthened-model evidence.

The [baseline command](checks/net1a-baseline-command.json) and
[baseline result](checks/net1a-baseline-qualification.json) reproduce the original
eleven receipts, six successes, five failures, thirteen schedules and 301
controls. The [legacy-only gate check](checks/net1a-legacy-only-gate.json)
demonstrates that the original evidence cannot satisfy
`--require-strengthened-model`: it fails specifically for the absent schema-3
model under `net1a-explicit-go-v1`.

## Incomplete source-admission attempt

The canonical launcher built the `9b12d6a…` driver successfully using Go 1.26.5
and `-trimpath`. Running that driver rejected the standard-library import
`bytes`: the source classifier incorrectly depended on `go/build.Default`'s
implicit GOROOT, which the trimmed executable did not retain.

The original failed [receipt and launcher records](development/net1a-driver-attempt-9b12d6a/README.md)
are preserved unchanged. The receipt records `source-admission`, no completed
source map, no specimen commands and no normalized observations. This is an
explicitly unsupported incomplete source-admission failure contract outside the
authoritative ledger. It supplies no model or native qualification and is not
silently counted among qualified failed captures.

The corrected classifier resolves the installed Go 1.26.5 SDK through a bounded
10-second `go env` query under the canonical environment, clearing ambient
GOROOT. It uses that explicit SDK context with no GOPATH, vendor or module
fallback. The actual trimmed-driver regression failed before this correction
and passes afterward with GOROOT absent. Local SDK location is a verifier
prerequisite, not a historical path or toolchain-attestation claim. No original
Windows or Darwin producer, command or native specimen changed.

## Historical preservation and applicability

The original eleven ledger entries and producer contracts remain the unchanged
ordered prefix of the current inventories. Original receipts, five failed
captures, native observations, provider snapshots, original artifact ZIPs,
development archives/bundle and the production source audit retain their exact
bytes. The original model and native semantic implementation remain unchanged.

The final historical qualification checks all registered receipts against exact
source producers, source hashes, command environments, stage ordering, profiles,
outcomes, raw/normalized observations, provider event identities and artifact
members. Successful native captures still require their independently retained
hosted provenance. The two Linux portability receipts do not substitute for
Windows or Darwin. The schema-2 historical model does not satisfy the additional
schema-3 gate.

| Preserved reference | Exact commit |
| --- | --- |
| `evidence/net1-initial-event-80e5945` | `80e59457e542be6b2f7a288acb42a5525884e9b7` |
| `evidence/net1-second-event-5ad2a75` | `5ad2a758d5b99a99ef97a0bc3099c1f06210d600` |
| `evidence/net1-third-event-e647be1` | `e647be18521fe1b70f71b3619fc9f5e550e9dec7` |
| `evidence/net1-qualified-publication` | `51441f27fefc1b92aca82694b93d811118979075` |

The original producers remain available through those event parents and the
publication ancestry. They must not be replaced by a later squash identity.
Historical committed Go-tree inspection establishes the original three ordinary
source files under the recorded targets. It cannot reconstruct untracked inputs
in an old workspace or retrospectively supply an independent driver build.

Native recapture is **not required**: the successful retained native executions
already have empty stderr, and their native source and semantic obligations are
unchanged. This task adds only a new model capture.

## Repository checks and hosted CI

The [repository check record](checks/net1a-repository-checks.json) retains exact
commands and observed local outcomes. The runtime-only build passed and
[CTest passed all five tests](checks/net1a-runtime-ctest.log): runtime contract,
process admission, memory qualification, sleep adapter and C ABI smoke.
The runtime-only formatting check passed. Full `make format-check` could not run
without the required LLVM 23 installation; full `make lint` could not run without
the provisioned lint preset. Neither unavailable check is represented as passed.

Source-specific Go tests, vet, formatting, whitespace, local documentation links
and complete evidence qualification are recorded with the final producer below.
The ordinary final-head workflow is triggered by publication under the existing
repository policy. PR #71 records the observed run and check status after that
publication; a pending or failed workflow is not a passing regression gate.

The known unrelated `compilation_scalability_summary` 30-second timeout remains
outside this correction. The maintainer explicitly permits completed research
to be published without waiting for it. NET.1a neither investigates that issue,
changes timeouts, disables checks nor modifies the ordinary regression policy.
Any new NET-specific failure would remain a blocker.

## Memory and resource safety

Model records and copied snapshots use owned Go storage. Independent replay
checks individual resource, native-owner, binding, registration, event, operation,
notification and memory-binding obligations. Guard-removal controls execute
well-defined logical errors; they do not dereference invalid native storage.
Native descriptor reuse requires settlement of the original owner, and a
detached queued event cannot retain an unacknowledged native subscription.
The original admitted operation and memory binding remain separate from a
replacement socket's numeric slot.

Build and execution children have bounded timeouts. Disposable source-control
repositories and test executables have explicit temporary-directory cleanup;
authoritative driver build directories and incomplete-attempt artifacts remain
owned by the qualification record for inspection. The selected Go distribution
and reviewed executor remain trusted inputs. Source hashes and build metadata
are not cryptographic executable attestation or a defense against hostile
concurrent file replacement.

The model is bounded and sequential. It does not establish native callback
ordering, concurrency correctness, race freedom, deadlock freedom, transport
behavior or bounded native drain. The retained ASan/UBSan scope remains only the
standalone native specimen and exercised paths, with leak detection disabled;
there is no new production Forge, system-library, kernel or race-detector claim.

## Final strengthened qualification

**Passed:** the complete authoritative gate uses both `--require-native` and
`--require-strengthened-model`, with `--self-check`, exit 0 and empty stderr.
The [exact command and input hashes](checks/net1a-qualification-command.json)
bind the [complete result](checks/net1a-qualification-final.json) to the committed
`b7dafb6…` verifier. Its result digest is
`4e33f56834d6c89aef6bbbada8758d3215f3deb70bbfd0aa3ea18c4d39d67cf0`.

| Check | Observed result |
| --- | --- |
| Authoritative receipt inventory | Twelve registered receipts: seven passed, five historical failed captures. |
| Original native-profile gate | Passed: Windows x64 release, Darwin ARM64 release and Darwin ARM64 ASan/UBSan remain independently qualified. |
| Additional strengthened-model gate | Passed: fifteen schema-3 schedules from the new committed producer. The original thirteen-schedule receipt remains separately retained. |
| Complete corruption and positive controls | 362 controls: 332 intended rejections and 30 intended acceptances. |
| New model controls | Nineteen intended rejections and five positives. N01, N02 and N09 execute the corresponding faulty producer guard. |
| Go source controls | Seven intended rejections and three positives, including independent constraint/target cases. |
| Diagnostic-failure promotion control | The synthetic schema-2 diagnostic failure is accepted under its actual failed-stage contract; promotion to passed is rejected at the execution-diagnostic predicate after recomputing enclosing digests. |
| Focused Go suite | 34 top-level tests and 41 subcases passed; exit 0, empty stderr. |
| Go vet and gofmt | Passed; no diagnostics or formatting differences. |
| Historical preservation test | Passed: 51 historical files remain byte-identical, and both original ordered ledger/contract inventories remain unchanged prefixes. |

The successful [model receipt](evidence/model-v3-b7dafb6/receipt.json) has capture
ID `model-go-b7dafb6b1232-net1a-model-b7dafb6` and SHA-256
`6b262e16f419508c682f6df85c8fa719c0be3fb964c4197abc600475a0b9c213`.
It records receipt schema 2, model schema 3 / `network-lifecycle-v3`, and producer
contract `net1a-explicit-go-v1`. Host and execution are Linux AMD64, Go 1.26.5,
with no sanitizer instrumentation or native networking effect.

The [canonical capture invocation](checks/net1a-capture-command.json), separate
[driver build](checks/net1a-driver-build.json) and
[driver execution](checks/net1a-driver-execution.json) retain their actual
commands, environment, outputs, bounds and identities. All four specimen stages
(Go identity, host identity, build and execute) succeeded with empty stderr.
Driver and model builds use the same qualified six-file manifest, with separate
build records and executable roles. No source changed after the committed
producer was selected for capture.

The [focused check record](checks/net1a-focused-checks.json) binds the Go test,
vet and format commands to exact source bytes. Its
[raw test events](checks/net1a-verifier-tests.jsonl) retain each test outcome.
The post-registration [preservation test](checks/net1a-preservation-test.log)
checks the actual enlarged ledger. [Preservation and source applicability](checks/net1a-preservation.json)
retain per-file digests and producer relationships. The local documentation-link
and final whitespace results are recorded in
[documentation checks](checks/net1a-documentation-checks.json).

These passing research checks do not classify an unfinished ordinary hosted
workflow as passed. Final publication and CI status remain separately recorded
in PR #71 under the maintainer's explicit known-CI exception.
