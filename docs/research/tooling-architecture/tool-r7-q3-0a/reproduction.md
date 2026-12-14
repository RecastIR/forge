# Phase A verification and handoff

## Public replay

Use the recorded [Q3.0 setup and identities](../tool-r7-q3-0/reproduction.md#public-evidence)
from the #134 worktree with Homebrew Python 3.12.16, bytecode writes
disabled and the same pinned #132 evidence directory `D`. Keep the original
Q3.0 directory unchanged. The two control sets have independent numbering.

```bash
set -euo pipefail
N="$T/tool-r7-q3-0a"
git diff --exit-code 509039bf41e3672747e4d80b63eb2f7263a0b1c7 -- "$Q"
for dir in "$D" "$Q" "$N"; do (cd "$dir" && shasum -a 256 -c SHA256SUMS); done
"$P" -B "$Q/controls.py" "$D" | cmp - "$Q/evidence/decisions.json"
"$P" -B "$N/controls.py" "$D" | cmp - "$N/evidence/controls.json"
"$P" -B -Werror -m tabnanny "$N"
git diff --check 509039bf41e3672747e4d80b63eb2f7263a0b1c7 HEAD
```

The original 12 cases and incident matched. The extension reuses the
original incident reader and decisions, then checks stricter recovery
requirements against synthetic records. No synthetic result authenticates
a host, operator or acceptance. The published Phase A decision is separate.

| Cases | Required result |
| --- | --- |
| C01 | Matching authorized host restart, independent boot evidence and full custody allow review. |
| C02–C05 | Missing platform evidence, unchanged session, unrelated host and terminal-only restart withhold clearance. |
| C06–C08 | Changed evidence, unresolved external work and resumed conflicts withhold clearance. |
| C09–C11 | Preserve and exclude historical markers. Removal withholds clearance. An overlapping workspace refuses admission even with approvals. |
| C12–C14 | Pending acceptance withholds work. Independent review plus acceptance permits separate authorization only. Historical settlement stays unconfirmed after success. |

Additional checks cover missing session identifiers, invalid time ordering,
unreported recovery, application-only restart, incomplete coverage of either
claim, altered copies, unknown reservations, lost exclusion, unavailable
inspection and acceptance without review.

The #132 verification, adverse replay and historical reader reproduced
48 observations, three timeouts, all 23 adverse controls, 101 method bodies
and three profiles. The 276 published checksum entries comprise 67 from
#132, six from Q3.0, 194 adjacent TOOL and BUILD entries and nine hosted
archive publication hashes. The retained extraction matched 145 entries.
These are offline checks. Do not invoke any observer, emit mode, native
suite, build, archived product, heavy quality check or hosted workflow.

## Private continuity

The maintainer retains the private handoff beside the checkouts on persistent
storage. The handoff contains the task, pinned Git and resource bindings,
operator and boot observations, source and copy inventories, scoped owner
and runner snapshots, verification scripts and resume instructions. It
includes a checksum index and a separate publication receipt. Private
paths, claim bytes, binary copies and raw host identifiers stay local.

Apply the [original inspection rules](../tool-r7-q3-0/reproduction.md#private-inspection)
before reading the protected data. Compare metadata and digests before and
after replay. Rebuild only the redacted export in fresh private scratch.
Never replace historical evidence or reclaim a root. Report missing temporary
records separately from protected copy integrity. No process census, numeric
identity queries, lock acquisition or service intervention is involved.

The current handoff records **READY FOR CONTROLLED RESTART**. The two earlier
holds remain historical records. Verify the newest private checksum index
and publication receipt. Wait for the maintainer to report the full manual
restart before Phase B. Use the observation taken after coordination as the
pre-restart reference. Compare independent hardware and boot evidence,
repeat custody and owner checks, and account for external obligations.
Check a separate physical workspace proposal without provisioning it.
Keep the original markers intact throughout. Missing or contradictory
evidence retains the hold. Never repeat a restart as a verification step.
