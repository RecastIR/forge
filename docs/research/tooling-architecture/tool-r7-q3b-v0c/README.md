# TOOL.R7-Q3b-V.0c · Marker SHA-256 in offline replay

**Q5a handoff H2 (P3) corrected in V.0c and ready for independent L1 review.**
On all four passes the [pinned reader](../tool-r7-q3b-v0a/operations.py)
accepted nine empty T04.1 digests together, including close. The
[amended reader](amendment.py) rejects the identical inputs at
`marker digest syntax`. Changing one held digest to a different valid
value still fails at `marker digest`.

[Before](evidence/before.json) · [After](evidence/verdict.json) ·
[Replay log](evidence/commands.log) · [Repeat comparison](evidence/comparison.json)

## What the verdict covers

The reader checks the original shape, then requires a full match of
`[0-9a-f]{64}` for every present marker, without trimming or case
conversion. It delegates descriptor agreement, marker continuity,
release, ordinals and disjointness to V.0a. An absent marker is legal
only at a released close. The V.0c verdict requires all these checks
and a byte-identical replay of the historical bundle verdict in private
storage.

Each pass joins 22 operations and 17 fault fixtures with its own
[sidecar](../tool-r7-q3b-v0a/evidence/identities/). Controls, unit,
full-first and full-repeat each had 297 checkpoints, 291 valid strings
and six expected absences. The total was **1,188 checkpoints, 1,164
valid strings and 24 expected absences**.

The [frozen catalogue](challenge.py) accepts an intact twin before each
challenge. Each mutation changes only the specified fields in memory.
The before and after records bind the same mutated inputs by canonical
JSON hash. Hash and parse errors occur outside the refusal checks.

| Mutation across four passes | V.0a | V.0c | Cases |
| --- | --- | --- | ---: |
| All nine T04.1 digests empty, short, long, uppercase, non-hex or newline-terminated | Accepted | `marker digest syntax` | 24 |
| T04.1 retained close alone | `marker release` | `marker digest syntax` | 4 |
| T03.1 decision before release or T01.1/capped fault checkpoint alone | `marker digest` | `marker digest syntax` | 8 |
| Missing SHA256 field or integer value | `identity record` | Same | 8 |
| Premature absence or retained marker after release | `held marker` or `marker release` | Same | 8 |
| One different valid held digest | `marker digest` | Same | 4 |
| All nine replaced with the same different valid digest | Accepted | Accepted | 4 |

**56 new refusals and four accepted substitutions.** Syntax and agreement
alone cannot authenticate an equally substituted, well-formed digest.
The publication hashes bind the retained inputs separately.

The [V.0a amendment driver](../tool-r7-q3b-v0a/adverse.py) ran on every
pass with the V.0c identity check and the original operation check.
All 198 identity and 32 operation labels and reasons matched the
[retained catalogue](../tool-r7-q3b-v0a/evidence/controls.json).
These 230 distinct controls belong to the historical 1,564. The other
1,334 historical negatives were not rerun.

Each pass preserved six synthetic helper releases. Both T03 evidence
probes refused at `open Makefile: no such file or directory`. Both T04
executions retained `fixture failed\n`, exit 7, the claim and refusal
of reuse. [H1](../tool-r7-q3b-v0a/continuity.md#v0-f2--demonstrated-scope)
remains limited to synthetic orchestration and production helper decisions.

## Reproduce

Use a clean checkout of this publication with local history and the
installed Python 3.12.16. From the repository root run the single
[entry point](verify.py) under network denial.

```sh
/usr/bin/sandbox-exec -p '(version 1)(allow default)(deny network*)' \
  /opt/homebrew/bin/python3.12 -I -B -S docs/research/tooling-architecture/tool-r7-q3b-v0c/verify.py
```

The [contract](contract.md) and challenge were frozen at
`de9dec7217943a9b85252784089700f91eed2f04`. The [original run](evidence/witness.log)
was committed at `fd61ef5b47905b3fd18d36aaec341e248ceb5cb0` before
the correction. The measured reader was
`264e2152449d93eaaf25509031a027af75966aaa`.
The [before receipt](evidence/before.json) binds the V.0a publication,
reader, subject and 17 private inputs. All 48 V.0a checksums and the
inherited manifests verified. The [new verdict](evidence/verdict.json)
binds the correction, sampler, freeze and witness. [SHA256SUMS](SHA256SUMS)
covers this publication separately.

The runner prints each fresh private root and retains partial results on
failure. Both serial runs reproduced the original witness and agreed
byte for byte on the amended verdict and log. On the published checkout
these three comparisons also use the retained copies.

| Measured run | Seconds | Peak sampled family RSS bytes | Peak sampled scratch bytes | Samples |
| --- | ---: | ---: | ---: | ---: |
| [Before](evidence/witness-resources.json) | 4.568 | 68,288,512 | 1,446,560 | 175 |
| [First](evidence/first-resources.json) | 10.237 | 77,414,400 | 1,462,944 | 409 |
| [Repeat](evidence/repeat-resources.json) | 10.010 | 77,840,384 | 1,462,944 | 404 |

The parent owns the private root, child process group and log. It samples
its family and scratch about every 20 ms during replay, stops the group on
monitor failure and waits for the child. At most three processes were
observed. Stop margins were 1,740 s, 768 MiB RSS and 448 MiB scratch
within the 1,800 s, 1 GiB and 512 MiB ceilings. Sampling can miss brief
peaks and activity outside the measured tree. It supplies no containment
guarantee.

## Remaining limits

The changes affect the offline reader, its evidence and tooling index
links. V.0a, the Go subject, application and campaign source selections,
workflow triggers and protected records remain unchanged. No Go campaign,
Make, CTest, native execution, observer, inventory request, hosted run or
heavy allocation was used. This replay earns zero live credit.

Keep the [V.0b budget refusal](https://github.com/RecastIR/forge/blob/39388b1875256cec0b189fb386a855e2a3ea24eb/docs/research/tooling-architecture/tool-r7-q3b-v0b/README.md)
unchanged. Its separate use of H2 concerns the [T06 timing witness](../tool-r7-q3b-v0a/continuity.md#reader-and-control-corrections),
which transcribes the V.0 duration check. That limitation remains open.
[R1](../tool-r7-q3b-v0a/continuity.md#r1--accepted-non-blocking-follow-up),
polling-cost F3, the 605/600-second conflict, reservation, containment
and launch authority remain open. Preserve [all holds and prior failures](../tool-r7-q3b-v0a/allocation.md#what-remains),
both quarantines, aliases, claims and markers. Settlement stays
**UNCONFIRMED**. CUST-01 covers only six missing temporary originals.
Darwin allocation remains blocked.
