# TOOL.R7-Q3b-V.0d · Darwin bootstrap handoff

**Keep the [allocation blocked](../tool-r7-q3b-v0a/allocation.md).** The
original 600 seconds cannot fund five 121-second windows even with zero
overhead. The [next decision](observation.md) is whether an independent
authority can support one bootstrap-only observation. No request was issued.

[Contract](contract.md) · [Cases](cases.tsv) · [Challenges](challenges.tsv) ·
[Verdict](evidence/verdict.json) · [Log](evidence/commands.log) · [Checksums](SHA256SUMS)

## Recording boundary

The [old sequence](../tool-r7-q3b-v0/driver.py) offers prepare at elapsed
zero. Its unchanged indivisible path refused 605 against 600 after recording
only bootstrap. Its separate historical illustration charged 484 for four
windows and refused the fifth with 116 left. V.0d never splits the operation.

The [adapter](adapter.py) uses the first two of the [22 descriptors](../tool-r7-q3b-v0/preparation.json).
The first offer establishes ordering. Before the second, charge wall time
from the independent start, including admission, workspace setup and
bootstrap verification. Record the gap from handoff to decision once.
Compare the latest plausible handoff or decision against the earliest
plausible start in integer nanoseconds, then round up once. Pass the charge,
remaining phase seconds and one 605 + R window to V.0's recording interface.
R covers all future preparation, including work outside the timed windows
inside BUILD. The adapter stops at this decision.

Only the [synthetic fixture](policy.json) transfers 170 s from CTest.
It prices R at 15 s. Shared, BUILD and CTest each add 10 s to the
[retained charges](../tool-r7-q3b-v0a/evidence/bundle/schedule.json),
using 406/480, 332/480 and 430/430 s. Preparation has 770 s. Replay
keeps 240 s through the 2,400 s stop and custody keeps 300 s through
the 2,700 s wall. All cost assumptions remain unsupported for Darwin.

| Synthetic input | Charge | Left | Recorded decision |
| --- | ---: | ---: | --- |
| 150 s through handoff, no gap | 150 s | 620 s | Exact fit, bootstrap and prepare |
| 150 s + 1 ns or 151 s | 151 s | 619 s | `insufficient time reserve`, bootstrap only |
| 149.5 s + 0.5 s gap | 150 s | 620 s | Exact fit |
| 150 s + 1 ns gap or 1 ns handoff uncertainty | 151 s | 619 s | `insufficient time reserve`, bootstrap only |
| 151 s with a producer start shifted by 1 s | Invalid | — | `changed clock origin` |

No V.0d offer recorded a BUILD child. Nothing was dispatched. Every refusal
retained its reason and prefix on reuse. The lower limit of A must exceed
the hypothetical 150 s bound to contradict it. Uncertainty straddling that
bound is inconclusive and still costs the full upper charge. A fast sample
leaves the bound unproven.

## Check a record offline

Use a clean checkout and the installed Python 3.12.16. From the repository
root the first two commands below exit zero. The third must exit one with
`changed clock origin`. A valid refusal receipt exits zero because the
reader verified its refusal. Read the outcome before interpreting it.

```sh
D=docs/research/tooling-architecture/tool-r7-q3b-v0d
check_handoff() {
  /usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
    /opt/homebrew/bin/python3.12 -I -B -S "$D/readback.py" "$@"
}
check_handoff --observe "$D/evidence/external.json" "$D/evidence/producer.json"
check_handoff "$D/evidence/external.json" "$D/evidence/intact.json"
check_handoff "$D/evidence/external.json" "$D/evidence/shifted.json"
```

- The [external record](evidence/external.json) belongs to the independent
  custodian. Supply it separately. Each stamp binds one attempt, monotonic
  clock instance, reading and absolute error in ns. Require the start's
  latest instant no later than the first work's earliest. Use `kind`
  `external` for a future observation. Only `--observe` can consume it.
  Stop at verified handoff and omit the decision stamp in that case.
- The [producer record](evidence/producer.json) echoes the origin. It binds
  the measured subject, official distribution, detached clean linked checkout
  without overlays, cache state, exact descriptor, exit zero and fresh
  artifact. The external copy must agree on checkout, cache and reopened
  artifact identity. Each input is a JSON object of at most 65,536 bytes.
  Treat path tokens as the reviewed mapping to independently bound roots.
  No record path is executed or resolved as a command.
- [Readback](readback.py) shares [wire and identity checks](facts.py) and
  pinned data. It reconstructs the timing interval, phase charges, decision
  and row prefix independently of the adapter. The [intact](evidence/intact.json)
  and [shifted](evidence/shifted.json) records use identical external bytes.
  The sole raw edit moves the producer origin one second later. The derived
  decision now claims an exact fit and all hashes verify. Both paths reject
  the origin. Replacing the independent evidence itself is outside this
  consistency check. Custody and artifact authentication remain essential.
- Both eligibility and execution flags stay false. These synthetic checks
  establish neither a host binding nor a permission. The V.0 test token
  represents recording inputs only. The [blocked proposal](../tool-r7-q3b-v0/allocation.json)
  remains unbound.

## Reproduce L1 and L2

```sh
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
  /opt/homebrew/bin/python3.12 -I -B -S docs/research/tooling-architecture/tool-r7-q3b-v0d/verify.py
(cd docs/research/tooling-architecture/tool-r7-q3b-v0d && shasum -a 256 -c SHA256SUMS)
git diff --check 2e4761fa9b78357da12b8a631d75b418fe97d220 HEAD
```

[Runner](verify.py) uses the [V.0c Python supervisor](../tool-r7-q3b-v0c/verify.py).
Each of two serial passes ran `/opt/homebrew/bin/python3.12 -I -B -S
docs/research/tooling-architecture/tool-r7-q3b-v0d/exercise.py $OUT` from
the clean repository root. The private root is HOME, TMPDIR and the reader
subcommands' working directory. See [worker](exercise.py) for the Git reads,
[tests](suite.py) for the three reader commands and the resource receipts
for exact interpreter, checkout and exits.

- L1 checked lineage, scope, whitespace, 20 frozen inputs, the historical
  manifests and all 43 V.0, 48 V.0a and 13 V.0c checksums. All ten boundaries,
  42 intact-first challenges, digest and external-only controls passed.
- L2 checked all five retained maps against measured source bytes, including
  the minimal launcher module. The seven Python recording outputs matched
  byte for byte. V.0a full and controls readback matched the two published
  verdicts across 61 cases, 87 invocations and 1,564 expected rejections.
  No Go reselection or new producer execution occurred. The V.0c marker
  amendment remains separate.
- Both runs exited zero. Verdict, external and producer inputs, intact and
  shifted receipts and log matched byte for byte. No unexpected failure or
  retry. The runner retains partial results and stops on the first error.

| Receipt | Wall s | Peak sampled family RSS bytes | Peak sampled scratch bytes | Samples |
| --- | ---: | ---: | ---: | ---: |
| [First](evidence/first-resources.json) | 8.310 | 74,694,656 | 1,663,936 | 327 |
| [Repeat](evidence/repeat-resources.json) | 7.928 | 78,086,144 | 1,663,936 | 313 |

**Memory and Resource Safety.** The parent owns each private root, log and
worker group and waits for its worker. On monitor failure it stops that group.
Workers close input streams, mutate private copies and use integer arithmetic.
At most three processes were sampled. Stop margins of 1,740 s, 768 MiB RSS
and 448 MiB scratch precede the per-run ceilings of 1,800 s, 1 GiB and
512 MiB. Sampling can miss short peaks or work outside the family. It gives
no independent containment or settlement evidence.

## Revisions and review limits

| Role | Commit | Tree |
| --- | --- | --- |
| #137 start | `2e4761fa9b78357da12b8a631d75b418fe97d220` | `ca3ffbb02bae32f311870d23d66b375c63306827` |
| Merge base | `482f269d84f4a676a0ca1b2a531c671f6e13fdec` | `0164e528dd20a82d5212a804039b65fee9badde2` |
| Candidate after #140 and #141 | `065524b6a6b26992f14b436b981ce2d1e7f24587` | `517b9594503333002c548fd46d6ddd8d65b108ca` |
| [#139 decision](https://github.com/RecastIR/forge/blob/39388b1875256cec0b189fb386a855e2a3ea24eb/docs/research/tooling-architecture/tool-r7-q3b-v0b/README.md) | `39388b1875256cec0b189fb386a855e2a3ea24eb` | `a84b678697b3a6e697a24b8e18159497eec1ca4a` |
| [Measured Q3b.1](../tool-r7-q3b1/platform-qualification.md#revision-binding) | `ee9d89036ab510ec8feef4126ee03a48e2023c45` | `41050eff2967d2501e2a7b92a266f37505d287bb` |
| V.0d freeze | `06b9261b8d61dda92841377bb783161e7fdc6938` | `21bbec34ced64ef318d2bc940806ee8a5385c2e8` |
| V.0d measured harness | `64cfd1935faaba0cae05ec267d3530cb7b6be192` | `649cc73861f948a9f06d72393ec22bd13132723a` |

Remote comparison identified the candidate above while local tracking
still pointed at `9fb0316`. The base branch advanced independently of #137.
Its changes since the fork cover CI.LOCAL, the tooling index and Q5.
Use the [validation guide](https://github.com/RecastIR/forge/blob/065524b6a6b26992f14b436b981ce2d1e7f24587/docs/research/ci-local/README.md#pick-a-level)
for the affected paths on #137 only. No combined candidate qualification.
V.0d changes only its own offline producer, reader, tests and publication.
These paths fall outside the application, campaign, research trigger and
historical source selections. Measured tools remain
`420390d74adf0fa96dd39063a5c7e6bd32883368`.

No provisioning, real bootstrap, Go, Make, CTest, native or guest work,
host inventory, observer, reservation, hosted workflow, race, sanitizer or
platform qualification. No workflow edit, identity activation, Q3c, Q4b,
Q6, integration or merge. Preserve [all holds](../tool-r7-q3b-v0a/allocation.md#what-remains),
[R1](../tool-r7-q3b-v0a/continuity.md#r1--accepted-non-blocking-follow-up),
[polling-cost F3](../tool-r7-q3b-v0/observers.md#f3) and the T06 witness
limitation. Independent review remains outstanding.
