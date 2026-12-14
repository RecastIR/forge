# TOOL.R7-Q3.0a · Controlled host recovery

## December 14, 2026 · Current Phase A decision

**READY FOR CONTROLLED RESTART.** The maintainer confirmed that other Forge
work is saved and paused, no local or delegated job needs to keep running,
and heavy work will not automatically resume. This resolves the coordination
hold recorded below. The maintainer will perform one full restart of the
affected Mac after publication is verified. Keep heavy work withheld.

After confirmation, the private hardware identity, hostname, boot-session
identity and boot time matched the earlier observations. The boot predates
both incidents. The new private observation is the comparison point for
Phase B. No restart has been reported.

- The #135 and application checkouts were clean. Only this task appeared
  active among recent Forge sessions. Repository queries returned no visible
  self-hosted runners or outstanding workflow runs. The maintainer supplied
  the assurance about local work and resumption.
- All 62 scoped locations and marker records matched the sealed inventory.
  Both unresolved claims, all six retirement records and all 1,337 protected
  copies verified. The historical replay, redacted export, 12 original
  controls, incident and 14 recovery controls passed again.
- The [private handoff procedure](reproduction.md#private-continuity) now
  binds the new pre-restart observation, operator confirmation, checksums,
  scope and publication receipt. If work resumes before restart, reassess
  readiness. Keep the original roots and their markers intact.

### Current decisions and remaining criteria

**H** remains **UNCONFIRMED**. **R** still requires supported operational
recovery. **E** remains **NOT ESTABLISHED**. **A** withholds heavy work
pending clearance acceptance. No qualification or execution is authorized.

Criteria 1–3 and 11 are satisfied for preparation. Criteria 4–5 await the
operator report and independent verification of the new boot. Criteria 6–7
require reconciliation of both process families and surviving external
obligations. Criteria 8–9 require post-restart custody and reservation checks.
Criterion 10 requires a separate workspace assessment without provisioning.
Criteria 12–13 still require the final register and verified recovery
publication. Check criterion 14 for zero hosted runs after each publication.
Independent review and explicit maintainer acceptance remain outstanding.

## December 14, 2026 · Earlier coordination recheck

**NOT READY — ACTIVE WORK OR RESERVATION CONFLICT.** The #135 checkout
is now clean. The maintainer's coordination hold remains in force.
Confirmation that other work is paused, no local or delegated job requires
continuity and heavy work cannot automatically resume remains outstanding.
No restart request or Phase B action follows this recheck.

The #135 session appeared idle. Its checkout at `d631527` and the application
checkout at `828095c` were clean. Only the recovery session appeared active
among the recent Forge sessions inspected. The application session was
unloaded. Neither checkout state nor session visibility establishes an owner
acknowledgment. The repository reported no visible self-hosted runners and no
queued, in-progress, waiting, pending or requested workflow runs.

The kernel boot time and boot-session identity still matched the December 13
observation. All 62 scoped locations and their marker records matched the
sealed inventory. Both unresolved claims and all six retirement records
remain intact. The 1,337 protected copies matched their originals again.
The historical replay, private export comparison, original incident,
12 original controls and 14 recovery controls all passed again.

Historical settlement remains **UNCONFIRMED**. Supported recovery is still
required, environmental integrity is **NOT ESTABLISHED**, and heavy work
remains withheld pending independent review and maintainer acceptance.

## December 13, 2026 · Original readiness assessment

**Phase A · December 13, 2026 · NOT READY — ACTIVE WORK OR RESERVATION CONFLICT.**

Keep the restart on hold. The maintainer explicitly retained the hold while
coordination is outstanding. A second Forge task was active and its checkout
had unfinished edits during inspection. No heavy Forge work is admitted. No restart has been
requested or performed by this assessment.

[Accepted Q3.0 record](../tool-r7-q3-0/README.md) · [Incident ledger](../tool-r7-q3-0/incident.md) ·
[Reproduction and handoff](reproduction.md) · [Synthetic results](evidence/controls.json) ·
[Checksums](SHA256SUMS)

## Environment and custody

The reviewed #134 head was `509039bf41e3672747e4d80b63eb2f7263a0b1c7`,
whose parent is the consolidated candidate `5419b91`. All five full branch
identities matched the [reviewed relationships](../tool-r7-q3-0/incident.md#producer-boundaries)
and remote heads. The local main checkout was not used as the main reference.
The original #132 and #129 checkouts matched their registered physical
locations, common Git directory, source and build bindings.

The local Darwin ARM64 host matched the original #132 JUnit hostname.
The earlier Dev and Sanitize JUnit hostname fields are empty. Their physical
cache and source paths, recorded receipts and local file times agree.
Later focused Dev and Sanitize JUnit hostnames match this host. The earlier
claim binds the exact progress digest through the original run and group.
These observations support attribution within the accepted operator context.
There is no independently attested hardware or boot UUID from either incident.

The current boot predates the earlier Dev suite. Its claim and last progress
write precede the #132 acquisition. The interrupted Dev cohort ran inside
that allocation, which ended before this observation. Local JUnit start times
plus durations agree with file completion times within three seconds. The
private record includes hardware identity, kernel boot time and boot-session
UUID, allocation and run identities, observation times and the designated
manual operator. Only ordering and comparison results are published.

| Protected set | Verification |
| --- | --- |
| Original #132 allocation including `cohorts/dev` | 1,325 files, 241,458,433 bytes, 227 directories including root. Original active and start records match the published acquisition. Timing, stop, halted, watchdog and end records match. The 46-file export and 186 local hashes reproduced, including the product and fixture checks. |
| Earlier #129 evidence | Six files, 407,672,678 bytes. Dev claim and bound progress, Dev and Sanitize JUnit, stopped differential manifest and archive. All 6,377 stopped entries checked. |
| Temporary owner evidence | Six retirement records, 216 bytes, including the Q2a.1 final seal. Each covers only its own producer. |
| Private preservation | 1,337 files, 649,131,327 bytes. Separate single-link copies reopened and matched by relative name, size and SHA-256. Original metadata and digests matched across capture and replay. The protected local APFS directory is outside checkouts and temporary storage. It survives ordinary session cleanup but shares the original disk failure domain. |

The three 180.104 s timeouts in console, stack and image still yield CTest
exit 8 and zero qualifying cohorts. The older Dev failure remains 85/89.
Operation 558 in `test_store_then_faulting_load` still ends at launch with no
observed return. Sanitize remains 88/89 with a configuration failure.
Release differential remains 81/82 with a baseline timeout in
`memory_or32rm`. Its case-specific cleanup cannot settle another producer.

## Coordination and outstanding obligations

The scoped review covered 62 locations including the original and focused
builds, prior and stopped differential roots, Q2 family scratch and immediate
operation directories, and current cooperating worktrees. It found the two
unresolved reservations and six retirement markers. No additional active or
unsettled marker appeared at these boundaries. Neither existing claim proves
a live process. There is no global owner registry or continuous exclusion proof.

The recovery task and [#135](https://github.com/RecastIR/forge/pull/135)
occupied the two observed development slots. The application track appeared
idle and its A2.REC.2c checkout was clean. The #135 worktree had changing
uncommitted edits. A later sample was clean at a new commit. The owner
retained control throughout. A clean Git status cannot confirm a pause.
The repository
reported zero visible self-hosted runners and zero queued, in-progress,
waiting, pending or requested workflow runs at observation. That snapshot
cannot rule out local launchers, external delegates or automatic resumption.

Before a new readiness recommendation, obtain confirmation of saved and
paused work from cooperating owners through the maintainer, including the
application track. Reconcile pending jobs and any delegated resources.
Confirm that no heavy operation is admitted or configured to resume. Repeat
the physical, boot, custody, reservation and publication checks. Preserve
this assessment as history. Only a newly published, verified ready decision
can support a subsequent manual restart request.

## Decision register and acceptance

| Decision | Phase A disposition |
| --- | --- |
| Q3.0-H | **UNCONFIRMED**. Recovery supplies no original wait, family cleanup or release proof. |
| Q3.0-R | **Supported operational recovery required.** Manual restart deferred. |
| Q3.0-E | **NOT ESTABLISHED**. No verified new execution boundary. |
| Q3.0-A | **Withhold heavy work pending clearance acceptance.** |

For the [five conditions](../tool-r7-q3-0/README.md#clearance-predicate),
the original target is supported for preparation. Post-restart continuity,
coverage of both process families, current owner and external reconciliation,
and continued custody and exclusion in a recovered environment remain open.
Independent review and explicit maintainer acceptance are also outstanding.

| Task criterion | Phase A evidence or outstanding work |
| --- | --- |
| 1 | Pre-restart custody verified at observation. Refresh before restart. |
| 2 | Outstanding owner coordination and automatic resumption checks. |
| 3 | Durable private handoff prepared for the hold and subsequent verification. |
| 4–5 | No manual restart or independent new boot verification. |
| 6–7 | Both local process obligations and any surviving external obligations require reconciliation. |
| 8–9 | Pre-restart preservation and reservation observations only. Both require post-restart checks. |
| 10 | Future workspace eligibility deferred. No workspace created. |
| 11 | Original and extended synthetic controls passed. |
| 12 | Separate Phase A decisions recorded. Final assessment deferred. |
| 13 | This is a readiness publication only. Recovery publication remains outstanding. |
| 14 | CI hold retained. Verify zero runs on the published head after each push. |

No Phase B recommendation is issued. The [roadmap](../roadmap.md#native-qualification-prerequisites)
and [responsibility matrix](../tool-r7/transition.md#native-qualification-amendment)
retain Q3 through Q8 and the separate R8 transition. Disposition D, A2 F2,
applicable A2.REC.2c restrictions and all nine BUILD obligations remain open.
Python authority, strict AOT-only behavior, engineering targets, workers,
watchdogs and budgets are unchanged. Even accepted clearance would permit
only a separate authorization decision.
