# A2.REC.1 hosted qualification · attempt 1

**A2.REC.1 hosted qualification accepted.** [Run 49019439309, attempt 1](https://github.com/RecastIR/forge/actions/runs/49019439309/attempts/1)
recorded **14 successful jobs, two skipped jobs and zero failures**. For this
task, every applicable job must succeed under the unchanged Forge CI policy.
This criterion supersedes the original requirement for 16 successes. All
14 applicable jobs passed.

The [closure decision](closure.json) accepts the tested integration tree
`3f624affba95a272b9c95e3e770a50dc20633f09` and all **24 mandatory claims**
qualified by the [regression gate](https://github.com/RecastIR/forge/actions/runs/49019439309/job/150790919724)
(19 ordinary and five managed). There were zero validation failures. The
single allocation is consumed. [PR #119](https://github.com/RecastIR/forge/pull/119)
remains unmerged for the maintainer.

[Exact job and claim results](result.json) · [Artifact inventory](artifacts.json) · [Archive](archive.json) · [Implementation and PE evidence](../README.md) · [Reviewed proposal](../validation.md#reviewed-native-qualification-proposal)

## Why two jobs did not run

The preflight checked all 16 job definitions and 24 selections. The two
capture conditions were evaluated locally after the trigger. Neither of the
[Dev job's path filters](https://github.com/RecastIR/forge/blob/570a1635b45196a3de51fbc4cb237cc06d615189/.github/workflows/ci.yml#L265-L302)
matched any changed file between the base and the actual integration. The
24-path compatibility check and 30-path query check both returned empty
diffs. The aggregate job's recorded inputs confirm `capture_requested=false`
and `query_requested=false`.

| Skipped job | Condition and effect |
|---|---|
| [legacy-windows-capture](https://github.com/RecastIR/forge/actions/runs/49019439309/job/150787855645) | Requires either flag. No targeted Windows termination, abort or VirtualQuery capture ran. |
| [wine-query-capture](https://github.com/RecastIR/forge/actions/runs/49019439309/job/150787855693) | Requires the query flag and a query artifact. No targeted Wine VirtualQuery capture ran. |

The [existing consumer](https://github.com/RecastIR/forge/blob/570a1635b45196a3de51fbc4cb237cc06d615189/tests/differential/coverage_report.py#L578-L590)
requires those stages only when selected. The A2.REC.1 decision explicitly
accepts both policy-driven skips for this attempt. Neither job ran, and neither
contributes qualification evidence. The Windows integer and standalone Wine
reference jobs retain their separate scopes.

For future campaigns, [preflight](../../../../testing.md#hosted-qualification-preflight)
must evaluate the workflow conditions against the exact integration tree
before the trigger. Counting the 16 job definitions missed these exclusions.

## Exact integration

| Boundary | Git identity |
|---|---|
| Accepted implementation | `570a1635b45196a3de51fbc4cb237cc06d615189` |
| Current main at preflight, trigger and completion | `137e807786a8c94cd017415fd80c4fbf3cadbdb3` |
| GitHub preflight merge | `f77c24e65845063798fb92ab8a1f4ebb774fc12d` |
| Empty child triggering PR synchronization | `1629e108b1510e8ff3efa074a1fecf969e3b61f0` |
| Tested merge, parents main and trigger | `eea828987befec3327db63cbe03960076b18e428` |
| Accepted, preflight, trigger and tested tree | `3f624affba95a272b9c95e3e770a50dc20633f09` |

The accepted head carried `[skip ci]`. Before pushing the empty child,
`git ls-remote`, the GitHub PR record, the fetched pull merge and
`git merge-tree --write-tree` agreed. Main was already an ancestor of the
candidate. The empty child preserved every file. All 14 executed job logs
identify the tested merge. Artifacts bind to
`49019439309-1-eea828987befec3327db63cbe03960076b18e428`. Evidence publication
is a later documentation change and carries no additional hosted result.

Both visible RecastIR repositories, `forge` and `forge-compat`, had no
requested, waiting, pending, queued or in-progress runs directly before
the push. The 32 monitoring snapshots and the final run-window inventory
from 19:59:11 through 20:41:23 UTC on 2026-12-12 showed only this campaign.
The trigger has exactly one run and one attempt.

The [CI.6 preflight](../../../compilation-validation/ci6c3/preflight.json)
job and selection lists matched. The 40 recorded workflow, build, validation
and resource-policy files have the same Git blob identities as producer
`4229677841f8036888e3594e48a7541e592ee59c`. No worker override, limit or
watchdog was changed. The reviewed build uses three build workers, with
Dev and Sanitize CTest defaults of three and two. Release inherits the
single-worker default of `tools/test-forge.sh` through the presets action.

## Results and measured resources

| Preset | CTests passed | Process, s | Managed, s | Combined, s | Fixture, s | Retirement records |
|---|---:|---:|---:|---:|---:|---:|
| [Dev](https://github.com/RecastIR/forge/actions/runs/49019439309/job/150778590892) | 89/89 | 34.0682 | 19.2867 | 53.3549 | 11.6933 | 36 |
| [Sanitize](https://github.com/RecastIR/forge/actions/runs/49019439309/job/150778590914) | 89/89 | 72.8936 | 39.2809 | 112.1745 | 17.6112 | 36 |
| [Release in presets](https://github.com/RecastIR/forge/actions/runs/49019439309/job/150777859602) | 7/7 | 39.3539 | — | 39.3539 | 16.2006 | 36 |

All five configured commands and terminal receipts validated. The combined
column sums process group CTest durations, excluding fixture generation and
the scheduling gap. All met the 95/65/160/95-second process, managed,
combined and Release watchdogs and the 75/50/125/45-second engineering
targets. Both managed captures reopened through Forge's host evidence owner.
Release has no managed group under this policy.

* The Debug and Release comparison suites each passed 82/82 executed cases.
  Each retains 16 uncovered and two blocked entries. The negative suite
  passed 26/26 controls. All three suites used Windows fixture artifact
  `16635449510` and their respective tested native tool hashes.
* Independent CPU execution and the intentional failure control were admitted.
  The [result](result.json) lists every selected claim by ID. The control
  retains its expected failed observation. No instruction claim was added.
* The presets job passed Release, Xcode Debug, Xcode Release build and smoke
  tests, layout and lint. The macOS analysis inventory covered 157 commands.
  Linux quality also passed.
* The workflow ran from 19:59:19 to 20:41:23 UTC, **42m04s elapsed**.
  Summed assignment time was **106m23s**, including **91m30s on macOS**
  and 16 seconds of aggregate macOS queue wait. The three `macos-26`
  assignments used 27m44s Dev, 37m08s Sanitize and 26m38s presets.
  These are GitHub job timestamps, with parallel intervals counted for
  each job. They do not measure compiler cost or billable minutes.

**Application boundary.** The [static PE evidence](../README.md#independent-inspection-and-confidence)
still establishes recognition and reading of 119 ordered entries and
20 distinct destinations per image at both bases. The Debug jump at
`0x3d3a` and Release call at `0x17901` prevent complete graph validation.
The ordinary campaign exercised synthetic coverage. It performed no
qrencode execution or fresh A1 campaign. The original A1 evidence, workload
identities, redistribution hold and remaining application limitations stand.

## Evidence and replay

The publication retains preflight and merge records, queue and run metadata,
all 16 job records, all 14 available logs, and the contents of all 30 artifacts.
Their original ZIP sizes and SHA-256 digests matched GitHub before extraction
(194,651,374 bytes in total). The archive retains 6,188 extracted artifact
files with individual hashes. The [artifact list](artifacts.json) records the
original ZIP identities. The three archive parts total 94,962,744 bytes.
Reassembly, all 6,239 member hashes and a byte comparison of the regenerated
report passed locally.

The preflight repeated the [binding check](../bindings.py), the 15 original
evidence checksums, structural and historical validators and focused local
synthetic tests. All four CTests passed. The validators reported 32 forms,
29 active contracts, no failures and no contract changes requiring review.
The checks used the existing local Dev build, frozen replay inputs and fetched
GitHub merge. From the accepted checkout, with `D` and `H` as in the
[local replay](../validation.md), the checks were

```bash
R=docs/research/application-workloads/a2-rec1
base=137e807786a8c94cd017415fd80c4fbf3cadbdb3
merge=f77c24e65845063798fb92ab8a1f4ebb774fc12d
git merge-tree --write-tree "$base" 570a1635b45196a3de51fbc4cb237cc06d615189
python3 -B "$R/bindings.py" "$H/build/inputs"
(cd "$R/evidence" && shasum -a 256 -c SHA256SUMS)
python3 -B tests/differential/qualification.py --base-ref "$base" --format json --structural-only
python3 -B tests/differential/qualification.py --base-ref "$base" --format json --target "$merge"
ctest --test-dir "$D" --output-on-failure --no-tests=error -j2 -R '^(recovery_contract|lift_contract|guest_jump)$'
```

For offline evidence replay use Bash, the repository's Python 3.12 environment
and a full-history checkout of this publication with the CI.6 producer.
The following restores the transient merge object in a temporary Git object
directory. [verify.py](verify.py) reads the archived reports and calls the
existing evidence validators. It does not launch any archived executable.
A matching result preserves `all_16_succeeded: false`. That field records
the historical job count. The separate closure decision applies the accepted
criterion without altering the results or the verifier.

```bash
set -euo pipefail
d=docs/research/application-workloads/a2-rec1/hosted
mkdir -p build/tmp
work=$(mktemp -d "$PWD/build/tmp/rec-replay-XXXXXX")
(cd "$d" && shasum -a 256 -c SHA256SUMS)
cat "$d"/evidence.tar.xz.part-* > "$work/evidence.tar.xz"
echo "9709e7946f06cf9b96e32257b7825c40749ce28c237adabb1d17e89d799a0b5f  $work/evidence.tar.xz" | shasum -a 256 -c -
tar -xJf "$work/evidence.tar.xz" -C "$work"
(cd "$work" && shasum -a 256 -c files.sha256 > checked.log)
test "$(wc -l < "$work/checked.log" | tr -d ' ')" = 6239
cmp "$d/artifacts.json" "$work/campaign/verified.json"
(
  export GIT_ALTERNATE_OBJECT_DIRECTORIES="$(git rev-parse --path-format=absolute --git-path objects)"
  export GIT_OBJECT_DIRECTORY="$work/objects"
  mkdir "$GIT_OBJECT_DIRECTORY"
  git hash-object -t commit -w "$work/campaign/merge.commit"
  python3 -B "$d/verify.py" "$work" > "$work/result.json"
  cmp "$d/result.json" "$work/result.json"
)
```
