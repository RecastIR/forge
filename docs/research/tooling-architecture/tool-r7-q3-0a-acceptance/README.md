# TOOL.R7-Q3.0a · Independent clearance review and maintainer acceptance

**December 14, 2026 · Operational clearance accepted with CUST-01 retained.**
The maintainer accepted the independent review of [Phase B at
`470af32fd7b0b8f26d24bc11c8037c8493494d6a`](https://github.com/RecastIR/forge/blob/470af32fd7b0b8f26d24bc11c8037c8493494d6a/docs/research/tooling-architecture/tool-r7-q3-0a-recovery/README.md)
on [draft PR #134](https://github.com/RecastIR/forge/pull/134). This closes
the host clearance decision. Each heavy-work allocation requires separate
authorization. No allocation, qualification credit, successor activation,
production transition or merge follows from this decision.

## Final decision register

| Decision | Maintainer disposition |
| --- | --- |
| Q3.0-H | **UNCONFIRMED.** No contemporaneous original-owner evidence established the missing waits, family cleanup and releases. |
| Q3.0-R | **No additional recovery required.** |
| Q3.0-E | **ESTABLISHED** within the independently inspected scope, with CUST-01 retained. |
| Q3.0-A | **Operational clearance accepted.** The host is eligible for separately authorized heavy-work allocations. |

## Independent review

**Recommendation accepted · ACCEPT CLEARANCE WITH NON-BLOCKING CUSTODY EXCEPTION.**
The reviewer applied the [five original conditions](../tool-r7-q3-0/README.md#clearance-predicate)
to the sealed private handoff, original owner records, live observations and
published evidence. The first four findings preceded maintainer acceptance.

1. **Identity verified.** The hardware UUID, hostname, Darwin ARM64 platform,
   physical worktrees, caches, allocation and run bindings agreed. The #132
   JUnit hostname matched. Earlier Dev and Sanitize JUnit hostnames were empty.
   Their attribution also relied on receipts, paths, hashes and focused runs.
   Neither incident supplied contemporaneous hardware or boot UUID attestation.
2. **Recovery verified.** The operator confirmed coordination and reported the
   requested full manual restart. The original boot preceded both incidents.
   The last coordinated sample and verified [readiness publication](../tool-r7-q3-0a/README.md)
   followed both interruptions and preceded the new boot. Both kernel boot
   time and session UUID changed. The new boot was about 74 seconds before
   the operator's approximate time. Two post-boot observations and the
   reviewer's live check agreed. The #132 console, stack and image families
   and the earlier #129 guest family, including local descendants, could no
   longer execute across that boundary.
3. **Owners and external obligations reconciled within scope.** The Q3a and
   application checkouts were clean at their recorded heads. Scoped session
   and reservation checks identified no resumed heavy work and no competing
   or unknown claim. The incident drivers used local execution. Docker/Wine
   belonged to a separate reference selection. The operator had confirmed
   no delegated continuation was required. No relevant outstanding external
   obligation, visible repository runner or pending job was found.
4. **Custody and exclusion verified with CUST-01.** The reviewer compared
   both post-boot scans against all 62 original locations and independently
   reopened the permanent originals and protected copies. Both unresolved
   claims remain intact. The proposed separate workspace was absent and
   unregistered. Its physical ancestors, access and separation from protected
   resources checked out. No workspace was provisioned or reserved.
5. **Approval complete.** After independent review the maintainer explicitly
   accepted clearance at the reviewed revision with the exception below.
   The earlier hold and pending recommendations remain in their original
   records. PR #134 remains draft for consolidated TOOL integration review.

## CUST-01 · Original-location preservation exception

All 22 permanent locations and their marker inventories matched. The 25-row
post-boot scans also reported three missing temporary roots. Direct checks
of the 37 omitted descendants accounted for all 40 absences. Q2 lost 12
locations, Q2a lost 14 and Q2a.1 lost 14, including their respective roots.
No matching replacement scratch appeared. The removal event is unknown.

| Original check | Retained failure |
| --- | --- |
| `custody.py check` | Exit 1. Five missing sources covering Q2 baseline and corrected, Q2a baseline and corrected, and Q2a.1 corrected. |
| `extra.py check` | Exit 1. The sixth source was the Q2a.1 final-seal retirement record. |
| `replay.sh` | Exit 1. Historical comparisons succeeded before the five-source check failed again. |
| Scope marker-set equality | False. The six temporary sources were absent. |

The reviewer reproduced the five-source and final-seal failures without rewriting
the records. **Original-location preservation failed for these six files.**
Each was a 36-byte retirement record copied before restart. All six protected
copies matched the sealed source digests and copy metadata. No missing path
was used to infer retirement. No original was restored.

The 1,325 allocation files and 227 directories, six earlier protected files
and both unresolved reservation markers matched the original inventories.
All 1,337 distinct protected copies matched by relative name, size, identity,
metadata and digest, totaling 649,131,327 bytes. No post-boot change or
modification timestamp was observed in either quarantined tree.

The maintainer accepted the loss of the six original locations solely for
this review because their evidence survived intact and neither unresolved
claim was affected. **The custody contract and synthetic expectations remain
unchanged.** [Recovery control C06](../tool-r7-q3-0a/controls.py) still
withholds clearance for `originals_match=False`. The reviewer reproduced that
refusal. This decision grants no general exception for lost sources, altered
evidence, missing copies or changed reservations.

## Continuing obligations and limits

- Preserve the entire #132 allocation and earlier #129 Dev build, both
  markers and all aliases. Exclude them from execution, inputs, outputs,
  scratch, cleanup and reuse. Keep former owner scratch paths excluded.
- The [historical failures](../tool-r7-q3-0/incident.md) stand. #132 returned
  8 with three 180.104 s timeouts and zero qualifying cohorts. Earlier Dev
  remained 85/89 with no recorded return for operation 558. Sanitize remained
  88/89. The failed Release differential remained 81/82 with its stopped
  archive. The baseline case's cleanup settles only that case.
- Local protected copies share the device failure domain. The operator's
  timing reply gave no separate post-boot inactivity guarantee. Owner,
  timestamp and queue observations cannot establish continuous host-wide
  exclusivity.
- Before any separately authorized allocation, recheck owners, external
  work, reservations and physical identities. Reject resumed work, unknown
  claims, aliases or substitutions. Bind fresh exclusive checkout, build,
  evidence and output locations and separate scratch at creation under the
  [R7 ownership contract](../tool-r7/README.md#quarantine-contract).
- The [roadmap](../roadmap.md#native-qualification-prerequisites) and
  [prerequisite matrix](../tool-r7/transition.md#native-qualification-amendment)
  retain the Q3–Q8 sequence, separate R8 authority, Python production
  ownership, existing budgets and the strict AOT-only contract. Disposition D,
  A2 F2, applicable A2.REC.2c restrictions and all nine BUILD obligations
  remain open.

## Verification record

The reviewer verified nine private checksum manifests and the [Phase B
comparisons](../tool-r7-q3-0a-recovery/verification.md). The retained incident,
12 original controls, 14 recovery controls, 23 adverse tests and pinned Q1,
Q1a, Q2 and Q2a replays matched. Historical checks covered 48 observations,
101 method bodies, three profiles, 276 publication hashes, 145 extracted
entries and the 6,377-entry stopped manifest. The private receipt comparison
and 46-file export matched, including 186 local hashes, 11 products and
298 fixtures.

At review, local HEAD, the remote branch and the open draft PR matched the
reviewed revision above against base `5419b91e1f55d9ddf07887530ccdb79bff8d933e`.
GitHub reported zero workflow runs for that head and branch. The acceptance
publication has its own commit identity in the PR. Verify this record with
`shasum -a 256 -c SHA256SUMS` from this directory.
