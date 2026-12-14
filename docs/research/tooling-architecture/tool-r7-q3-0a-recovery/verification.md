# Verification and discrepancies

## Public replay

Use the [Q3.0 setup](../tool-r7-q3-0/reproduction.md#public-evidence) with
the original pinned source checkouts, Python 3.12.16 and existing tools.
The current branch descends from the [verified readiness head](../tool-r7-q3-0a/README.md).
The pre-publication ref snapshot at `d9b6111` advanced only on #134 to
`4111031` as recorded in the separate ready receipt. All other pinned
heads matched. Compare the old bundles to their exact publication revisions.

```bash
set -euo pipefail
N="$T/tool-r7-q3-0a"
B="$T/tool-r7-q3-0a-recovery"
git diff --exit-code 509039bf41e3672747e4d80b63eb2f7263a0b1c7 HEAD -- "$Q"
git diff --exit-code 411103177640e7d2a463983eb7e5c1606751a7a6 HEAD -- "$N"
for dir in "$D" "$Q" "$N" "$B"; do (cd "$dir" && shasum -a 256 -c SHA256SUMS); done
"$P" -B "$Q/controls.py" "$D" | cmp - "$Q/evidence/decisions.json"
"$P" -B "$N/controls.py" "$D" | cmp - "$N/evidence/controls.json"
(cd "$H" && "$P" -B "$D/verify.py" && "$P" -B "$D/test_replay.py" && "$P" -B "$D/history.py" "$A")
git diff --check 411103177640e7d2a463983eb7e5c1606751a7a6 HEAD
```

The original 12 controls and incident, all 14 recovery cases and all 23
adverse replay tests passed. The historical readers matched 48 observations,
three concurrent timeouts, zero qualifying cohorts, 101 methods and three
profiles. All 276 historical publication checksums and 145 extracted entries
verified. The private receipt comparison and recreated 46-file redacted
export matched, including 186 local hashes and the original 6,377-entry
stopped manifest check. Public replay checks the evidence and decision
rules. Independent verification of the machine requires the private record.

## Private comparison

Verify the sealed handoff chain before running its readers. Compare the
operator statement and reported time with the final coordinated sample,
ready publication receipt and independent post-boot observations. Match the
physical worktrees, boot ordering, claims, guest diagnosis and original cache
and producer references as in [the scoped inspection](../tool-r7-q3-0/reproduction.md#private-inspection).
Use a fresh private output directory. Never execute a retained product.

The strict pre-restart readers failed their original-location checks.
The failures remain recorded. No historical manifest was relaxed or repaired.

| Original source | Observed discrepancy | Preserved evidence |
| --- | --- | --- |
| Q2 | Temporary root and 11 child locations absent | Baseline and corrected retirement records |
| Q2a | Temporary root and 13 child locations absent | Baseline and corrected retirement records |
| Q2a.1 | Temporary root and 13 child locations absent | Corrected and final-seal retirement records |

The main custody check reported five missing temporary sources. The separate
final-seal check reported the sixth. The combined replay exited 1 at the
repeated five-source check after its historical comparisons passed.
The reservation scan returned 25 rows including three missing roots.
Reconciliation against **all 62** pre-restart locations accounted for the
37 omitted descendants as well. All 40 former temporary locations were
absent, and no replacement matching those owner scratch names appeared.
The other 22 physical locations and their marker inventories matched exactly.

This loss of temporary paths is consistent with host cleanup. The exact
removal event is unknown. Each missing source was a 36-byte retirement
record already copied before restart. Each copy matched both its sealed
source digest and its own recorded identity and metadata. These six
records describe retired producers. Neither unresolved reservation was
among them. No original was recreated. No disappearance was used as
evidence that an owner retired.

Independently compare the original allocation tree, including 227 directories
and 1,325 files, plus the six earlier protected files against the original
per-path metadata and digests. Compare all 1,337 distinct copies separately
against the sealed inventories and original hashes, totaling 649,131,327
bytes. Both checks matched. No post-boot modification or change timestamp
was observed in either quarantined tree. This is bounded evidence of
non-reuse. Any missing or changed required incident file, copy or claim,
or an unexplained conflicting owner, would withhold clearance.

No build, native execution, sanitizer or differential campaign, launch
experiment, hosted workflow or further recovery operation was invoked.
Verify the final local, remote and draft PR identities and zero workflow
runs after publication. Review and acceptance remain separate.
