# Offline review and reproduction

Use the [exact commits](incident.md#producer-boundaries) in the same
object store, with the existing Python 3.12.16 environment on Darwin ARM64.
Use physical paths and fresh private scratch outside every evidence root.
`H` is the recorded #132 checkout, `A` the clean #129 checkout, `R` the
reviewed `3e61051` checkout and `TOOLS` the existing provisioned tools.
Public replay can use separate clean checkouts at the same commits.
Private inspection requires the original owner context.

## Public evidence

From the Q3.0 checkout, after verifying the expected GitHub branch and
PR heads, run in Bash with assertions enabled.

```bash
set -euo pipefail
BASE=5419b91e1f55d9ddf07887530ccdb79bff8d933e
T="$PWD/docs/research/tooling-architecture"
U="$PWD/docs/research/compilation-units"
Q="$T/tool-r7-q3-0"
D="$H/docs/research/application-workloads/a2-rec2b1c"
P=/opt/homebrew/opt/python@3.12/bin/python3.12
export PYTHONPATH="$TOOLS/venv/lib/python3.12/site-packages"
export PATH="$TOOLS/venv/bin:$TOOLS/llvm-23.1.5/bin:$PATH"
export GIT_OPTIONAL_LOCKS=0 PYTHONDONTWRITEBYTECODE=1
O=$(mktemp -d)
O=$(cd "$O" && pwd -P)
git show -s --format='%H %T %P' "$BASE" 34a43514 827e96d7 398bf64a 7f29434e
git diff --exit-code 34a43514 "$BASE"
for ref in 8671c2e 172649b f8845b7 87512e6 34a43514; do
  git merge-base --is-ancestor "$ref" "$BASE"
done
test "$(git -C "$H" rev-parse HEAD)" = 398bf64ac5d9f8dd2902647c8c1329d9bebeaa15
test "$(git -C "$A" rev-parse HEAD)" = 7f29434e5780cad7e36ef69deb12dcde00f3ceba
test -z "$(git -C "$H" status --porcelain)"
test -z "$(git -C "$A" status --porcelain)"
(cd "$D" && shasum -a 256 -c SHA256SUMS)
(cd "$Q" && shasum -a 256 -c SHA256SUMS)
(cd "$H" && "$P" -B "$D/verify.py" && "$P" -B "$D/test_replay.py" && "$P" -B "$D/history.py" "$A")
"$P" -B "$Q/controls.py" "$D" | cmp - "$Q/evidence/decisions.json"
"$P" -B -Werror -m tabnanny "$Q"
git diff --check "$BASE" HEAD
```

The #132 manifest has 67 entries. Its pinned readers reproduced the
timing summary, 48 focused observations, all three timeouts, zero
qualifying cohorts, 101 application methods, three historical profiles,
the prior 1b evidence and CI.5 archives. All 23 original adverse controls
passed. Do not invoke the launch observer or any emit mode.

## Decision controls

[The fixture](controls.py) checks the exact #132 manifest and incident
records and consumes the [redacted inspection](evidence/inspection.json).
It tests the review rules on supported facts. It cannot authenticate an
operator statement or determine live host status. Historical confirmation
requires original, bound, complete and uncontradicted terminal evidence.
The current assessment separately requires a matched environment,
settlement or verified replacement and reconciled reservations. Only
preservation, exclusion of quarantine and acceptance together allow a
positive admission recommendation.

All twelve controls and the incident comparison passed.
[Four outputs per case](evidence/decisions.json)

| ID | Input | Checked outcome |
| --- | --- | --- |
| C01 | Complete original owner proof and separately accepted current evidence | Historical settlement confirmed |
| C02 | CTest completion only | Unconfirmed |
| C03 | Direct child exit with missing family proof | Unconfirmed despite other terminal fields |
| C04 | Available lock, unresolved claim and proposed reuse | Refuse admission and reuse |
| C05 | Archived numeric PID missing | No continuity or settlement credit |
| C06 | Apparently idle host | No settlement or clearance credit |
| C07 | All current owners settled, review pending | Eligible for independent review, admission withheld |
| C08 | Verified fresh environment, evidence preserved, reservations reconciled and acceptance recorded | Integrity established, history unconfirmed, separate authorization still required |
| C09 | New build directory alone | Withhold heavy work |
| C10 | Original host inaccessible | Unavailable for inspection, withhold |
| C11 | Unknown reservation despite fresh environment | Withhold, also checked an explicit conflict |
| C12 | Complete record belonging to another producer | No historical or current credit |

Additional assertions remove each historical obligation in turn, contradict
release with an active claim, distinguish a reachable original owner and
check history alone, unmatched identity, acceptance, preservation and
exclusion of quarantined roots. Context such as idle load never enters
the affirmative evidence set.

## Private inspection

On December 13, 2026, the operator record and `git worktree list --porcelain`
identified the original worktrees. Match branch, HEAD, common Git directory
and physical top level before accessing private records. Reject symlink
components or changed identities. Only then bind `W=$H/build/tmp/rec2b1c`.
Require regular single-link claim and timing records. Compare `active` and
`start.json` with #132's `evidence/start.json`, the run and status with
`dev.ctest.time` and the two cache paths with the exact source and cohort.
The operator command history provides the shell ordering in the timeline.
It is private and outside the public replay.

Before and after inspection, compare sorted relative inventories of `W`
including the root. Use `lstat` device, inode, mode, length, modification
and change times in ns, link count and SHA-256 for each regular file.
Compare those records privately. No directory links or special files
were present. The snapshots matched across 1,325 files (241,458,433 bytes)
and 227 directories. Also compare the six protected earlier files below.
Snapshot equality proves preservation over the observed boundaries only.

```bash
W="$H/build/tmp/rec2b1c"
test "$(git -C "$R" rev-parse HEAD)" = 3e6105148dd437e97d2b4304b1b361899e0b2557
cmp "$W/active" "$D/evidence/start.json"
cmp "$W/start.json" "$D/evidence/start.json"
for name in dev.ctest.time stopped halted watchdog end.json; do
  cmp "$W/$name" "$D/evidence/$name"
done
"$P" -B "$D/local_history.py" "$A" "$R" | cmp - "$D/receipts.json"
(cd "$A/build/tmp/rec2b1/history/a2-crt1/evidence" && shasum -a 256 -c files.sha256)
(cd "$H/docs/research/application-workloads/a2-crt1/hosted" && shasum -a 256 -c SHA256SUMS)
"$P" -B "$D/package.py" "$W" "$A" "$TOOLS" "$O/rebuilt"
diff -qr "$O/rebuilt" "$D/evidence"
```

The export matched all 46 files, including all 186 local hash entries.
The original receipts, 6,377 stopped-manifest entries, nine hosted
publication hashes and 145 extracted files checked out. Do not distribute
the rebuilt directory or original inventory.

The earlier protected files are the Dev marker, its bound progress file,
Dev and Sanitize `required-tests.xml`, the stopped differential manifest
and its archive. Derive the ordinary progress directory from the marker's
run using #129 `process_inventory.digest`. Compare the progress hash
with `follow-up/old-progress.json`. Read that file only using #129
`process_execution.diagnose`. Keep its raw output private.

For reservation review, check the allocation and cohort, original
Dev/Sanitize/Release, focused Dev/Sanitize, reviewed and main Dev,
prior and stopped differential roots and the owner-recorded Q2, Q2a
and Q2a.1 scratch roots and immediate operation directories. Check for
`active`, `*.active`, `*.reservation`, `*.unsettled`, `.ctest-unsettled`,
`.forge-ctest-managed` and retirement markers without taking locks.
The two claims in the ledger were present. Other inspected roots
showed no additional active or unsettled marker at these boundaries.
This is a scoped observation, with no host-wide absence claim.

Compare the private JUnit hostname locally with the host name and the
original platform with the local platform. Compare aggregate
`sysctl -n kern.boottime` seconds to the UTC allocation interval in
`start.json` and `end.json`. Retain only equality and ordering results.
Never use raw process identifiers or publish private environment data.
An inaccessible host or unavailable input must remain an explicit gap.

## Adjacent owner checks

Use separate clean checkouts `V2`, `V3`, `D2` and `D2A` at the four
measured commits below. The [Q1a](../tool-r7-q1a/reproduction.md)
and [Q2a.1](../tool-r7-q2a1/reproduction.md) readers require these exact
Git identities. Use only the replay arguments shown.

```bash
for dir in "$T/tool-r7/evidence" "$T"/tool-r7-{q1,q1a,q2,q2a,q2a1} "$U"/{retirement,retirement-f1,integration}; do
  (cd "$dir" && shasum -a 256 -c SHA256SUMS)
done
export Q1="$T/tool-r7-q1" Q1A="$T/tool-r7-q1a"
export CAND=b9b3e34d7f3163df70af11668155b84691cb4193
export WORKER_REV=9fc59a8f18ccfa56177639c173a68cb4b4faac10
mkdir "$O/q1" "$O/q2" "$O/q2a"
tar -xzf "$Q1A/evidence/checks.tar.gz" -C "$O/q1" checks/mini-v2 checks/mini-v3 checks/v2.json
(cd "$V2" && O="$O/q1" "$P" -B "$Q1A/capture.py" replay) | cmp - "$Q1A/evidence/v2-replay.json"
(cd "$V3" && O="$O/q1" "$P" -B "$Q1A/capture.py" replay) | cmp - "$Q1A/evidence/v3-replay.json"
export CAND=d2b5e9850d423aacb5df9c34719a29a76c9d3e6c
export WORKER_REV=93cb27253d81787677b48e06f60c4bf9cf6ea442
for id in q2 q2a; do
  root="$D2"
  if [ "$id" = q2a ]; then
    root="$D2A"
    export CAND="$WORKER_REV" WORKER_REV=6aa3e561faf259dd6cd56a8614bec52921e1a957
  fi
  dir="$T/tool-r7-$id"
  tar -xzf "$dir/evidence/checks.tar.gz" -C "$O/$id" checks/observations.json checks/history.json
  (cd "$root" && O="$O/$id" "$P" -B "$dir/observations.py" replay)
done
```

All nine manifests passed (194 entries). Both trial summaries matched,
including partial disposition and v3 refusal of v2. Both differential
replays passed, retaining the failed historical denial. The R7 evidence
contains 43 unchanged reuse cases and 97 lifecycle observations. These
are historical checks, with no new managed session.

For [BUILD.1-V.2](../../compilation-units/integration/README.md#receipt-boundary),
check the three published receipt and manifest digests. Use the existing
local bootstrap matching the independently recorded verifier SHA-256 in
`integration/audit.json` and the clean `935fdc641b03f3afeccabfa1ceb7d7275a1bf589`
source checkout `B`. Extract only regular files and directories under
`capture/` from the verified integration archive into fresh scratch.
Never execute an archived product.

```bash
test "$(git -C "$B" rev-parse HEAD)" = 935fdc641b03f3afeccabfa1ceb7d7275a1bf589
"$P" -B - "$U/integration/evidence.tar.gz" "$O/build-history" <<'PYTHON'
import sys, tarfile
with tarfile.open(sys.argv[1]) as archive:
    members = [m for m in archive if m.name.startswith("capture/")]
    if len(members) != len({m.name for m in members}) or not all(m.isdir() or m.isfile() for m in members):
        raise ValueError("unexpected capture member")
    archive.extractall(sys.argv[2], members, filter="data")
PYTHON
test "$(shasum -a 256 < "$BOOTSTRAP" | cut -d' ' -f1)" = "$(jq -r .verifier "$U/integration/audit.json")"
rc=0
"$BOOTSTRAP" -root "$B" -verify "$O/build-history/capture" > "$O/result.json" || rc=$?
test "$rc" = 2
jq -e '.status == "blocked" and .native_qualified == false' "$O/result.json"
```

The outer verifier validated nested preparation and returned 2, blocked.
An initial extra application of the outer reader to `capture/producer`
returned 1, `unexpected execution budgets`. Rechecked as a negative
case. Preparation uses 120 s and `validatePreparation`, while standalone
capture requires 20 s. Neither generation was changed.

## Limits and review

No build, native suite, sanitizer, differential campaign, launch experiment,
archived executable, live trial or hosted job is needed for this review.
Full formatting, lint builds and production qualification are deferred under
the hold. No production source, workflow, gate or authority changes here.
Review the staged and committed diff, local links, redaction, manifest
coverage and original source identities. Verify draft status, branch heads
and zero hosted runs independently after publication. Evidence review
does not itself grant operational closure.
