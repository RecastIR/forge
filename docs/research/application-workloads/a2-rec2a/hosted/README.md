# A2.REC.2a hosted qualification

**Hosted qualification accepted.** The [closure decision](closure.json)
accepts [Forge CI run 49041155141, attempt 1](https://github.com/RecastIR/forge/actions/runs/49041155141/attempts/1)
for producer `c8eb38a8771b94e9851532f9d7c9035eab4ec362` and tested
integration tree `48ab66335efed04217205744513b47c978ac2c1a`.
All 14 applicable jobs passed, all 24 mandatory claims qualified (19 ordinary
and five managed), and all mandatory producer receipts validated. Both
policy-driven skips matched the [preflight](../hosted.md) and the recorded
Dev outputs. No further hosted qualification is required for A2.REC.2a.

The decision records the SHA-256 of the unchanged [results](result.json).
[PR #121](https://github.com/RecastIR/forge/pull/121) closed with
[evidence commit d81469a](https://github.com/RecastIR/forge/commit/d81469a99cb43a7a30eccdf268b45986af57a88c)
as its head and [c2d0bf9](https://github.com/RecastIR/forge/commit/c2d0bf92e0e98f3f2ac95ba9e53e7fa93e548fc6)
as the maintainer’s merge.
Both [qrencode graphs](../README.md#next-demonstrated-blockers) remain incomplete.

## Tested integration

| Identity | Git object |
|---|---|
| Main | `02fd39b6a05bc034179c6054aa9e26334de2f6ac` |
| Reviewed revision | `c09ad8aa238974145aa67b28e3dfc98c884789d2` |
| GitHub preflight merge | `cba0c9ef09f69ca869b970a276e21e7610b4b8b0` |
| Empty child for PR synchronization | `24db486947fa275e4c082734e2067a2250132988` |
| Tested merge of main and the empty child | `c8eb38a8771b94e9851532f9d7c9035eab4ec362` |
| Tree shared by the reviewed revision, both merges and trigger | `48ab66335efed04217205744513b47c978ac2c1a` |

The reviewed commit carried `[skip ci]`. The empty child selected one ordinary
`pull_request` run without changing any files. Before launch, the PR and
remote references, fetched merge, `git merge-tree --write-tree` and workflow
filters agreed. The actual merge preserved the tree and parent order. All 14
execution logs show that checkout. The producer identity is
`49041155141-1-c8eb38a8771b94e9851532f9d7c9035eab4ec362`.
The later evidence commit carries `[skip ci]` and has a different tree.

The preflight checked requested, waiting, pending, queued and in-progress
runs in `RecastIR/forge` and `RecastIR/forge-compat`. Both queues were empty.
The 34 monitoring snapshots and the final inventory from 2026-12-12 23:37:17
to 2026-12-13 00:17:12 UTC show only this run. A status read returned HTTP
502 during monitoring. Subsequent reads confirmed the same first attempt.
There was no rerun.

## Job selection and producer evidence

The [workflow](../../../../../.github/workflows/ci.yml) retained all 16 job
definitions and all 24 selections in order. All 40 policy inputs match
`4229677841f8036888e3594e48a7541e592ee59c`. The preflight also passed the
nine local evidence and seven prior hosted checksums, source binding checks,
and four focused CTests including fixtures. Structural and historical checks
each found 32 forms, 29 active contracts, zero failures and zero contract
changes requiring review.

The [regression gate](https://github.com/RecastIR/forge/actions/runs/49041155141/job/150859064632)
recorded the following decisions in its `JOBS` input. Repeating the exact
path comparisons between main and the tested merge gave the same result.

| Dev output | Matching paths | Effect |
|---|---|---|
| `capture_requested=false` | None across 24 pathspecs | No termination or abort capture requested. |
| `query_requested=false` | None across 30 pathspecs | No query capture requested and no query artifact supplied. |

`legacy-windows-capture` requires either request. `wine-query-capture`
requires the query request and query artifact ID. Both skipped jobs supply
zero execution evidence. All other conditions selected their jobs.

* Both Windows probes supplied their artifact IDs and SHA-256 values to the
  TLS and critical-section Wine jobs. The matherr captures also matched
  their Windows probe. The verifier checks Wine TLS by artifact and probe
  digest because the container receives no GitHub run variables.
* Windows fixtures succeeded. Dev published CPU inputs `16646366217`,
  target outcomes `16646490984` and standalone inputs `16646505594`.
  The integer and executable reference jobs both passed. The 132 standalone
  inputs matched the manifest shared by their consumers.
* Debug, Release and negative comparisons used fixture artifact `16645427092`
  and the matching native tool digests. Debug and Release each passed 82 of
  82 executed comparisons. Each retained 16 reference-only cases and two
  blocked cases. All 26 negative controls passed.
* The gate replay staged 13 inputs by artifact ID and reproduced all five
  hosted JSON reports. Forge validated the native host evidence, analysis
  inventory, Windows references, independent CPU receipts, differential
  results and both managed event captures. The intentional failure control
  preserved the failed baseline observation despite the passing Windows
  reference. [The result](result.json) lists every selected claim, producer,
  mandatory stage and terminal receipt.

## Resource measurements

| Preset | CTests passed | Process (s) | Managed (s) | Combined (s) | Fixture (s) |
|---|---:|---:|---:|---:|---:|
| [Dev](https://github.com/RecastIR/forge/actions/runs/49041155141/job/150849062281) | 89/89 | 32.4817 | 20.7112 | 53.1929 | 13.6238 |
| [Sanitize](https://github.com/RecastIR/forge/actions/runs/49041155141/job/150849062345) | 89/89 | 61.1322 | 32.4071 | 93.5393 | 11.8604 |
| [Release in presets](https://github.com/RecastIR/forge/actions/runs/49041155141/job/150848180446) | 7/7 | 22.4174 | — | — | 14.5242 |

All five configured commands and terminal receipts validated. Each preset
retained 36 retirement records. For successful reference inputs the existing
comparator matched 40 observations per preset against Windows and another
40 against Wine. Presets also passed the Xcode, layout and lint stages.
The macOS analysis inventory covered 157 commands.

All [policy](../../../compilation-validation/ci6c3/preflight.json) limits
and targets held. Process, managed, combined and Release watchdogs remained
95/65/160/95 seconds and engineering targets remained 75/50/125/45 seconds.
Combined time sums the two CTest durations. It excludes fixture generation
and scheduling gaps. The Sanitize receipts span 606.360 seconds, including
a 513.134-second gap while `compilation_scalability_summary`, `build_config`
and `guest_image` ran. Dev's gap was 21.567 seconds.

The run lasted **39m48s**, from 23:37:24 to 00:17:12 UTC. GitHub assignment
times sum to 102m05s across parallel jobs. The three `macos-26` assignments
totaled 83m58s, with 26m01s for Dev, 33m41s for Sanitize and 24m16s for
presets. Their queue times totaled seven seconds. These timestamps measure
assignment duration only. The build retained three workers and the Dev,
Sanitize and Release CTest defaults of three, two and one respectively.

## Scope and replay

The run qualifies the reviewed recovery change under ordinary Forge CI.
The [application blockers](../README.md#next-demonstrated-blockers) remain.
Debug still lacks `msvcrt.dll!atoi` and Release still rejects the saved-pointer
call. This campaign executed no qrencode workload and initiated no fresh A1
campaign. Prior evidence and the redistribution hold remain in force.

The [archive](archive.json) contains the preflight, Git commit records,
queue observations, 16 job records, 14 execution logs, collection scripts
and 6,033 files from all 30 artifacts. The [artifact index](artifacts.json)
records original ZIP sizes and digests. All 194,608,262 ZIP bytes were
checked against GitHub's sizes and SHA-256 values before extraction. The
three parts total 94,879,548 bytes and retain extracted contents. Local
reassembly verified all 6,086 member hashes. The [verifier](verify.py)
uses the tested merge's own validation code and reads the archived binaries
as data. The resulting report matched `result.json` byte for byte.

Run in Bash from the publication root with Forge's Python 3.12 environment.
Set `CHECKOUT` to the absolute path of a separate, clean, disposable
full-history checkout containing the trigger and the CI.6 policy history.
It must have no `build` directory. The following restores the transient GitHub
merge there, detaches that checkout at the tested revision and stages the
original inputs under its `build` directory. No network access is required.

```bash
set -euo pipefail
d="$PWD/docs/research/application-workloads/a2-rec2a/hosted"
mkdir -p build/tmp
work=$(mktemp -d "$PWD/build/tmp/rec2a-check-XXXXXX")
(cd "$d" && shasum -a 256 -c SHA256SUMS)
cat "$d"/evidence.tar.xz.part-* >"$work/evidence.tar.xz"
echo "0064afab4dc5bd9de5ca7ce41c4e885f9912241ccdbae0b111df3365ac37559d  $work/evidence.tar.xz" | shasum -a 256 -c -
tar -xJf "$work/evidence.tar.xz" -C "$work"
(cd "$work" && shasum -a 256 -c files.sha256 >checked.log)
test "$(wc -l <"$work/checked.log" | tr -d ' ')" = 6086
cmp "$d/artifacts.json" "$work/campaign/verified.json"
(
  cd "${CHECKOUT:?set CHECKOUT to a separate disposable full-history checkout}"
  test "$PWD" != "$OLDPWD" && test ! -e build || exit 1
  test -z "$(git status --porcelain)"
  tested=c8eb38a8771b94e9851532f9d7c9035eab4ec362
  test "$(git hash-object -t commit -w "$work/campaign/merge.commit")" = "$tested"
  git switch --detach "$tested"
  python3 -B "$d/verify.py" "$work" >"$work/result.json"
  cmp "$d/result.json" "$work/result.json"
)
```
