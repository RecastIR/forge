# BUILD.1-V.1a · Terminal observation consistency

**BUILD.1-V.1 and BUILD.1-V.1a accepted on 2026-12-13.** The maintainer
accepted the [process ownership and retirement model](../retirement/README.md)
together with the F1 correction at
[`516efc832c220bebbe49f684df12c36d5f1afda8`](https://github.com/RecastIR/forge/commit/516efc832c220bebbe49f684df12c36d5f1afda8).
F1 is closed under the coupled native v5 and runner-build v3 contract.
The earlier v4/v2 evidence remains read-only and unqualified.

The retirement corpus passed locally. The source-bound capture deliberately
stopped at preconditions with LLVM unselected. All seven BUILD1-NATIVE and
both BUILD1-INTEGRATION obligations remain open.

[Reproduction](reproduction.md) · [Checksums](SHA256SUMS) ·
[Capture and raw logs](evidence.tar.gz) · [Source and replay audit](review.json)

## Reproduction before correction

The [reviewed owner](https://github.com/RecastIR/forge/blob/d04c48292d173587a19da757d519af5b62e1b801/tools/compilation-units/owner.go)
saved a comparison value only when primary observation provided a terminal
status. After a timeout without one, the authority observation was recorded
but never became authoritative. Settlement and wait could agree with each
other while contradicting that observation. A terminal poll with another
member could also disappear from the trace. The old reader's pairwise
comparisons missed the first case.

The [same Go overlay](witness.go.txt) ran before any correction and again
on the clean corrected producer. Its zero-duration test deadline and injected
non-consuming samples produce timeout, authority exit 0 and settlement exit 7.
The fixture reaps one real `git rev-parse HEAD` child, checks actual exit 0
and substitutes 7 at the observation boundary. Membership and absence are
real. A guard intercepts any destructive request. Neither run issued one.
These observations demonstrate injected inconsistency, with no claim that a
kernel actually changed child status.

| Independently inspected result | [Reviewed d04c482](baseline.log) | [Corrected 9d714ca](corrected.log) |
| --- | --- | --- |
| Primary, command eligibility | Timeout without exit, false | Timeout without exit, false |
| Retirement after actual absence | Confirmed | Unconfirmed, conflicts on settlement and reap |
| File-backed stdout and stderr | Both hashed, 31 final inventory entries | Partial bytes, neither hashed, zero final entries |
| Reader disposition | Accepted the unmarked contradiction as internally consistent | Accepted the accurately marked failure only |
| Overall capture | Failed, unqualified | Failed, unqualified, further admission inhibited |

The baseline defect did not turn the timeout into a passing command. The
corrected reader separately rejects the unmarked trace, including a copy
with all affected inventories recomputed.

## Corrected contract

The [owner](../../../../tools/compilation-units/owner.go) snapshots the first
successful terminal result by value. It compares the full normalized code and
signal on every subsequent terminal sample. This works even if an observation
provider reuses its storage. The first result can arrive at primary execution,
authority recheck, a settlement poll, or the sole consuming wait. Only primary
observation supplies the command return code. Cleanup cannot replace a
timeout, cancellation, observation failure or construction outcome.

A successful non-consuming query returning no terminal result after a terminal
observation is a disappearance. Interrupted queries, failed queries and a
pending nonblocking consuming wait have different meanings. The owner checks
each sample before any dependent membership query or destructive decision.
A conflict ends that decision or poll immediately and permanently fails
retirement. Actual ECHILD alone signifies loss of wait authority here. With
authority intact, the owner still seals before the bounded wait and performs
the non-destructive absence probe after a consumed status, even if that
status conflicts. A subsequent matching result cannot clear the failure.

| Record | Current | Preserved history |
| --- | --- | --- |
| Capture and nested preparation | `forge-build1-native-mechanism-v5` | v4 and earlier |
| Runner build manifest | `forge-build1-runner-build-v3` | v2 and earlier |

The v4 reader prohibited a terminal payload on `additional`. The approved
coupled revision makes the following changes.

- A new `settlement_poll` step carries the terminal sample immediately before
  the first `additional` membership witness. Both must appear together in
  that order. The membership step keeps its old meaning. Identical repeated
  polls are compared in memory and need no new rows. The final `settle` step
  retains completion, error or the first contradictory sample. A terminal
  status survives even if the following membership query fails.
- An offending `authority`, `settle` or `reap` carries `terminal_conflict`
  (`changed` or `disappeared`), the matching diagnostic and the sampled exit
  when present. Replay compares every observation to the first. If settlement
  conflicts and the reap matches the first result, only settlement carries
  the conflict. If both disagree, both carry it.
- [Independent replay](../../../../tools/compilation-units/validate_owner.go)
  reconstructs the sequence without calling the owner's comparison helper.
  Missing polls, invalid attribution, omitted steps, a false retirement
  verdict, settled streams or falsely successful admission are contradictions.
  Even an exhausted poll reporting two members must retain the preceding
  pair. The existing CLI dispositions remain 1 for invalid evidence, 2 for
  well-formed unqualified evidence and 0 only for complete native qualification.
- [Producer validation](../../../../tools/compilation-units/provenance.go)
  requires the current pair at preparation, capture and verification.
  Both schema identifiers are embedded in the executable's observable build
  flags alongside source, revision and tree. Rewriting every schema and
  rehashing the old records still fails the binary check against matching
  historical sources.

## Local evidence

| Check | Observed result |
| --- | --- |
| Darwin ARM64 | macOS 26.7.3 (25G342), Darwin 25.6.0, SDK 27.2. Go 1.27.4 offline build, gofmt, vet, 67 top-level tests plus fuzz seeds and the full package race run passed. Each run logged 275 passing events including subtests. The Darwin ABI, kqueue and independent libproc parity probes passed. |
| Focused controls | 70 passing events in six top-level tests. The [Go cases](../../../../tools/compilation-units/terminal_test.go) exercise real wait and absence with scripted observer results, independent hand-built receipt traces and full failed-capture replay. |
| Linux ARM64 | Cross-built with the same Go toolchain, executed in the existing offline Ubuntu 24.04 container with init. 33 selected tests passed, 160 events. Includes the focused corpus and existing lifecycle and resource controls. |
| Fuzzing | `FuzzRetirementReplay`, two workers, 15 seconds, 684,404 executions, passed. |
| Compiled omissions | [Eight existing](original-omissions.json) and [eight new](omissions.json) variants reached their required boundaries and failed as expected. Both intact controls passed. The [Go harness](omissions/main.go) retains build and test arguments, binary SHA-256, actual exit, exact expected observation, diagnostic and output. A guard replaces native destructive signaling in each overlay. |
| Rehashed receipts | [Go audit](review.go) recorded the intact blocked result and 25/25 intended rejections. Checks include missing poll evidence, disappearance, altered signals, hidden or forged conflicts, final streams, preparation, version mixing and complete historical relabelling. The extracted archive reproduced the audit byte-for-byte using the same independent verifier. |
| Repository | Formatting and lint passed with the existing cache and LLVM 23.1.5. Existing unrelated C++ warnings remain. Structural and historical/current checks each selected 29 contracts with no changed identities, changes requiring review or validation failures. Qualification, coverage and evidence suites passed 78, 59 and 66 tests. |

The [archive](evidence.tar.gz) contains `capture/` and `validation/`.
`development/` preserves initial fixture failures. Cancellation first needed
a pending rendezvous before the owner's final primary sample. The first
Linux run at `40d8a93` also stopped before the failed-capture fixture because
the minimal image lacks Git. That one unbound, failure-only test now supplies
a private local command with fixed output and asserts the retained bytes.
Real Git remains mandatory for the witness and source-bound preparation.
The full campaign was repeated on the corrected fixture revision.

### Regression coverage

| Cases | Evidence |
| --- | --- |
| C01–C03 | Matching primary exit, timeout and cancellation with consistent retirement, distinct command eligibility. |
| C04–C09 | Authority, settlement and consuming wait disagreement, primary mismatch, changed signal, terminal disappearance and denied destructive authorization. |
| C10–C13 | Repeated extra-member samples, transient conflict, missing intermediate evidence, later agreement, final absence and three inert repeat calls. |
| C14–C16 | Partial evidence, rejection of published hashes, claimed success and concealed conflict, intended negative exit, replayable honest failure. |
| C17 | Owner build-command control plus `git-conflict` and `build-conflict` in [the audit](review.json). The latter changes both copies of the build command and refreshes inner and outer identities before verification. |

Additional controls cover a first status at consuming wait, pending and
interrupted waits, terminal status followed by membership failure, and
failed-trace omissions. The eight new compiled omissions target forgotten
authority status, unchecked settlement, unchecked reap, unchecked intermediate
polls, missing poll evidence, erased retirement failure, reader bypass and
premature stream publication.

## Identities and historical preservation

| Item | Identity |
| --- | --- |
| Original base | `d162439b4e30b2feffe8c388c75e24e6527afcff` |
| Reviewed PR revision | `d04c48292d173587a19da757d519af5b62e1b801` |
| Historical producer | `afe5209af0896f266e1ddb78521cb753bddf045d` |
| Corrected producer | `9d714ca5143b59d6401995bb652bb3b427136dd6` |
| Producer tree | `16d46b811bab341f5abbaa1bbb790d5d23d16c4d` |
| Source digest | `f71345b0222ae10de9894439da12da4f3791699c8c0b22e428d881ce7a632089` |
| Runner SHA-256 | `a352577796e0b430eab90ec078fdec5a9776f005babef78e582e5b5b54b25e42` |
| Build manifest SHA-256 | `9cf3a84f717e132227d569aa6f6dee34bdca6146529035d0589c832e27cb2acf` |
| Preparation receipt SHA-256 | `3c2d466aca44f87e679f81acab3577d44b4f7ebed2be000dc40578475cf63a89` |
| Blocked native receipt SHA-256 | `cc2131a67676165bc35931ae4ed5688432276abf05c2bc5a31021e295e08a2e7` |

The audit checked all 30 inputs against Git and both snapshots. Seven paths
changed within the producer closure, all private to this package. None is a
direct source of the 459 retained observation contracts. All five preparation
commands and the capture revision probe retained clean zero-exit traces.
Both configurations remain unattempted, with all eight experiment rows.

The [previous retirement evidence](../retirement/README.md) remains at tree
`02c0de50c11ef6fd8993e54b4d1707c4ec9687b7` and the original evidence at
`6d90ea56b7418bfa2d24cb8eb42c85e2cb66f5a5`. The current reader recognizes
exact published v4 capture and preparation receipt bytes and validates their
retained inventories, including the v2 manifest and runner. Their dispositions
remain blocked and `not_run`. The original v3 Linux capture and three
preflights remained blocked, the bootstrap remained failed and the pinned Linux
preparation remained `not_run`. Independent verifiers compiled from
the original v3 and v4 producer sources also returned 2 on their corresponding
blocked captures. Archived binaries were read solely as evidence.

## Memory and Resource Safety

One goroutine owns the child handle and exclusive consuming wait. The terminal
snapshot owns a copy of the normalized value. A test deliberately reuses the
observer's storage. File-backed streams remain owned by capture, including
on failed retirement. Twelve repetitions kept descriptors at 5 on Darwin and
7 on Linux and goroutines at 2 on both. Race instrumentation exercised the
Darwin Go package and helper commands. No new handle, dependency, asynchronous
cleanup or watchdog extension was introduced.

The [existing operating limits](../retirement/README.md#lifetime-and-failure-contract)
remain. One second bounds retirement polling, with no hard preemption of kernel
or scheduling stalls. Keep exclusive wait authority, normal SIGCHLD handling
and helpers within the owned group. Offline replay cannot attest the host.
Unconfirmed retirement stops the capture and preserves the failed directory.

The reference tooling candidate
`555ef3de9486b372d7be9d2ac2e87e8d45042a28` was excluded. Its 13 inherited
assertion failures and 29 changed contracts remain separate obligations.
No hosted allocation, native LLVM matrix, trial cleanup change, A1.EXEC.1
disposition change, production transition or qualification successor is
authorized by these results.
