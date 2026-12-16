# V.0 offline verification

**Offline only.** The reviewer can trace each record to the exact subject
and each substitution to the [witness plan](observers.md). No live proof
or independent reviewer sign-off is claimed.

## Revision chain

| Role | Commit or Git tree |
| --- | --- |
| PR #137 base, codex/tool-r2-r3-base | `482f269d84f4a676a0ca1b2a531c671f6e13fdec` |
| Q3b.1 subject | `ee9d89036ab510ec8feef4126ee03a48e2023c45` |
| Subject tree | `41050eff2967d2501e2a7b92a266f37505d287bb` |
| Tools subtree throughout | `420390d74adf0fa96dd39063a5c7e6bd32883368` |
| Prior evidence | `e2982904742d660f5f4e4eb1d11072d81c6ea733` |
| Starting head and acceptance | `13e6b9766b01d4a0215b8877132ceae72e4295a1` |
| V.0 freeze | `b794e294ef4541e8e5853b91f02d226485bb17a5` |
| V.0 harness, recorded observer and reader | `b8770339e685f9270cfced81d648f810af3a6009` |
| Harness tree | `b1f7c3bb54c2c2fa62c583664b72ae15f44d585a` |

The local checkout was behind the remote at inspection. A fast-forward
restored the exact accepted head before the freeze. Each measured run
started clean at the harness commit. The publication adds evidence,
documentation and discovery links only. [Source hashes](evidence/bundle/sources.json)
pin each harness, fixture, observer, reader and expectation file separately.
The [input manifest](inputs.sha256) also binds the original BUILD records
and Q3b.1 contracts. Git ancestry, trees and bytes are checked in
[bindings.py](bindings.py). The five maps agree with
[Q3b.1](../tool-r7-q3b1/evidence/impact.json) including 34 preparation inputs,
15 selected runner files, 14 launcher inputs including generated module,
eight bootstrap and 58 worker files. Neither test overlays nor harness
files enter either measured producer.

## Bounded commands

The maintainer explicitly approved Homebrew Go 1.27.4 and Python 3.12.16
for this offline task only. These commands were run serially at repository
root with a clean head check before each. Use only under applicable authority.

```sh
for mode in unit full controls; do
  test "$(git rev-parse HEAD)" = b8770339e685f9270cfced81d648f810af3a6009 || exit 1
  test -z "$(git status --porcelain)" || exit 1
  /opt/homebrew/bin/python3.12 -I -B -S docs/research/tooling-architecture/tool-r7-q3b-v0/verify.py "$mode" || exit 1
done
```

[Entry point](verify.py) uses the Q3b.1 resource profile and reuses only
the retained [offline sampler and tool fingerprints](../tool-r7-q4a/validate.py).
Each run gets a new private temporary root, HOME, Go path and caches.
Workspace, user Go config, proxies, checksum service, telemetry and CGO
are disabled. Local tools, vendored selections, serial package and test
execution, GOMAXPROCS=1 and GOMEMLIMIT=240MiB apply. The allowlist
excludes live tests. The entry fingerprint includes the installed driver,
GOROOT and interpreter and is rechecked after the run.

The resource records give exact executed step vectors, working directories,
durations and exit codes. ROOT denotes the checkout and OUT the unique
temporary root. The binding step also issues the Git reads and vendored
Go list queries in [bindings.py](bindings.py) and the existing historical
reader. The logs retain the sandbox's developer-tool file event and cache
warnings. Only timestamp and process identifiers on xcodebuild warning
prefixes are removed from public logs. No unredacted private path is required
for replay.

## Measurements

| Mode and exact step record | Seconds | Max sampled combined RSS bytes | Max sampled scratch bytes | Samples | Log |
| --- | ---: | ---: | ---: | ---: | --- |
| [unit](evidence/unit-resources.json) | 38.059 | 326,811,648 | 186,844,992 | 1,366 | [unit](evidence/unit-commands.log.gz) |
| [full](evidence/full-resources.json) | 38.276 | 329,383,936 | 186,712,800 | 1,419 | [full](evidence/full-commands.log.gz) |
| [controls](evidence/controls-resources.json) | 30.452 | 334,315,520 | 186,589,088 | 1,115 | [controls](evidence/controls-commands.log.gz) |

Per-run ceilings were 1,800 seconds, 1 GiB combined RSS and 512 MiB
scratch. Stop margins were 1,740 seconds, 768 MiB and 448 MiB.
The monitor samples the offline process family about every 20 ms while
a step runs and scans scratch every twelfth tick and at step boundaries.
The maximum observed family size was five. Short peaks, children between
samples and work outside the measured tree can escape these figures.
Fingerprinting and final record writes are not sampled continuously.
These figures cannot certify the proposed live envelope.

## Results

All three modes passed gofmt, source binding, vendored go vet and the
anchored tests. Each pass had 19 top-level tests and 161 passing entries
including subtests. No skip or failure occurred. Unit ran the Go side
once. Full ran two fresh passes and reopened a third copy under a directory
containing a space. Controls ran one pass followed by mutations. The
[three SHA-256 inventories](evidence/repeat.json) match across all ten
files including the reader verdict. The [control record](evidence/controls.json)
has the same nine raw input hashes as the [full verdict](evidence/bundle/verdict.json).

| Retained records | Findings |
| --- | --- |
| [Shared](evidence/bundle/shared.json) | 32 invocations, six pre-acquisition refusals, 16 confirmed synthetic retirements. Missing and occupied outside identities never prove absence. |
| [BUILD](evidence/bundle/BUILD.json) | 27 invocations, five retained stream pairs, 22 partial. Check file continuity before reading, exact raw bytes and hashes, terminal conflicts, repeated close and eligibility. The Go validator rejects both historical preparation mutations. |
| [Private CTest](evidence/bundle/R7.json) | 28 invocations, 24 process retirements, two refusals and two unresolved exhaustions. Retirement alone cannot establish successful transport, status or release. |
| [Outside](evidence/bundle/outside.json) | 87 independent scripted rows including all 28 private clock records, explicit missing identities, writer and cutoff observations. |

T09.1 Start spans 10 µs to 3 ms across the 2 ms cutoff. Retirement
starts at 3.01 ms and has 4.99899 s left. T09.2 observes natural zero
at 2 ms and preserves timeout without intervention. Each T10 stops
once before 5.002 s and refuses consumption at the boundary. Both keep
the claim and release only local resources. All times are virtual.
No synthetic record can establish actual Darwin timing.

**1,140 negative controls** failed at their named checks. These include
producer changes and omissions across all five maps, foreign subject,
omitted or duplicated cases, vector and directory changes, lost seal,
contradictory terminal and membership data, absent final observations,
clock loss and extension, calls at expiry, renewed retirement, altered
and rehashed output, partial publication, false acknowledgements and
release, lost claims, stale or absent authority and resource stops.
The control record retains every label and exact reason. The nine
adjacent pairs with identical operation, PID and result when timing is
removed are listed separately. No rejection is credited for swapping
indistinguishable observations.

**Zero-exit guard.** The C05-persistent and normal pair in
[TestQ3b1Settlement](../../../../tools/internal/cteststage/retirement_test.go)
verifies the unsettled zero veto and positive path with successful Make
status, including suppressed operation errors. The settled control reaches
the deliberate missing-claim diagnostic after the guard. The V.0 adapter
also pairs T01 listing success with T06–T08 zero exits whose failed
drains veto release and admission. No Oracle is issued. The private test
uses a real scratch marker and directory handle to check reuse after
cleanup. The original Make wait stays separate. Native Make ownership
and an end-to-end successful admission remain unverified.

## Development and review

[Earlier bounded runs](evidence/development.json) are separate from the
measurements above. The two format-mode runs targeted disposable copies
only. Three development failures exposed harness errors.

1. The first unit run assigned a private group where BUILD requires a
   session. The shared and BUILD scripts now use a session.
2. The expanded ledger collapsed the two T09.2 owners into one because
   their directory templates match. Owners now use occurrence identity.
3. The Release filter in the recorded Make command lost one dollar sign.
   Make receives two dollar signs and the CTest argument receives one.

Self-review also found a C15 mutation sharing a slice with the retained
record. Cloning the steps prevents the negative control from changing
the original. The frozen expectations stayed unchanged. Final checks
cover clock omissions, owner order, construction results and sentinel
changes. The scratch-only overlay and external reader keep production
boundaries intact. The independent reader reuses the Q3b.1 trace contract.
It does not constitute independent human review.

**Memory and resource safety.** The offline wrapper owns its command
group, private directories and logs. Go holds the sole scripted wait and
copies callback values before the next observation. The reader only
borrows retained bytes. Tests exercise rollback, interrupted waits, seal,
one release, descriptor routing, drain limits, transferred lock and reuse
vetoes. File continuity uses same-file checks in private scratch. Published
records use logical identities and synthetic timestamps. EOF for synthetic
transport is a fixture or adapter outcome, not a native writer lifetime
observation. Test-local handles can close while logical quarantine persists.
Outside-family survival, platform identity races and hard resource
enforcement need separately approved evidence.

**Unrun.** No physical inventory, reservation, native observer, helper
execution, live WNOWAIT or libproc qualification, independent native
absence check, F3 measurement, real preparation, official distribution
provisioning, sealed bootstrap, worker, Make, CTest, application suite,
guest, real timed race, native exhaustion or operational admission.
No whole-package sweeps, discovery, race build, sanitizers, broad
format/lint/quality jobs, CMake builds, platform or differential campaigns,
hosted workflows, downloads or installs. The bounded offline allowlist
excludes these. Independent TOOL and BUILD reviews, exact manifest
approval, execution authority and Q4 heavy-capacity retention remain open.
See the [allocation decision](allocation.md) for the phase deficit,
protected exclusions and requested inventory.
