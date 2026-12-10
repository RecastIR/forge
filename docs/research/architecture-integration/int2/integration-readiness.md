# INT.2b architectural acceptance and integration readiness

## Scope and current checkpoint

This is an integration record within the existing INT.2 analytical package.
The [decision register](decision-register.md) records acceptance; existing
component owners remain the architectural authorities. INT.2b continues from
reviewed `7cb1e9955ec6f9628ca6daabf4b7db0a3bc9edbf`, with inspected main
`cc591629aa864ebe3d7fdba9ea71fc079ccfc401`.

At **December 9, 2026, 21:04:48 EST / 2026-12-10 02:04:48 UTC**, all three
PRs remained draft, open and unmerged. The task records that INT.2a's evidence
correction passed review but explicitly does not approve D01–D12. PR #97 had no separate
approval in its discussion/reviews. All twelve decisions have complete pending
dispositions with null accepted scope, reference and date; zero owner proposals
are promoted in this preparation.

| Readiness dimension | Current disposition | Remaining gate |
| --- | --- | --- |
| Architecture acceptance readiness | Ready for scoped maintainer review; 0/12 decisions accepted. | Explicit IDs/scopes/conditions/reference/date, then consistent owner finalization. |
| Publication readiness | Documentation preparation and bounded local verification are complete; ordinary final-head checks are outstanding. | BUILD.0d validation/integration and runner coordination, then applicable audit and final #97 checks. `[skip ci]` is a publication hold, not success. |
| Merge readiness | Blocked; no audit or #97 merge authorized. | Controlled sequence below, including actual-main reconciliation and separate authorizations. |
| INT.3 readiness | Handoff input prepared; start blocked. | Accepted owner contracts and completed agreed integration boundary. No application build or final schedule in INT.2b. |

The latest [qualification addendum](qualification-reconciliation.md#int2b-publication-status-addendum)
records each head, base, tested merge, run and observed failure. Main's passing
execution belongs to main only. Acceptance cannot close absent implementation,
qualification debt or empirical questions.

## Preserved inputs and finalization boundary

| Input | Reviewed revision | Directory identity / treatment |
| --- | --- | --- |
| [INT.1a / #95](https://github.com/RecastIR/forge/pull/95) | `1933248ec72dbe4ebc17f22b78f7b52dbb31be6a` | `8aa97ac5f7232dba8c58e892b216721878f6d860`; all ten files unchanged. |
| [INT.1b / #96](https://github.com/RecastIR/forge/pull/96) | `2132dfffb85b8f19c5fbd5c8d060067eccb885ed` | `fbdadf7ee34534ce620316b427f083c69eeea9ff`; all thirteen files unchanged. |
| [Reviewed INT.2a / #97](https://github.com/RecastIR/forge/pull/97) | `7cb1e9955ec6f9628ca6daabf4b7db0a3bc9edbf` | Original evidence, comparison outputs, replay results and provenance unchanged. |

All 30 originals, 23 reconciliation items, 12 decision identifiers, 132
capability dispositions and 26 scenario walkthroughs remain. Original severities,
confidence and source references remain intact. Both dependency graphs retain
their original edges and conditions. The
[fifteen-amendment checklist](architecture-amendments.md#int2b-finalization-checklist)
includes older requirements and global status statements in each owner, not
only appended proposed headings. Its actions are prepared but unapplied.

The exact [offline replay procedure](evidence-preservation.md) passed all eight
EXEC comparisons again. Every result equals both its original output and
retained INT.2a replay, with 40 matches each. Four package identities, 815 member
identities, all six checksum entries, historical source/commit identities and
both audit trees pass. All seven retained evidence files remain byte-identical.
No original output or replay was overwritten. Historical replay does not
create current-source native qualification or reconstruct omitted container
archives; the original preservation and comparator limitations still apply.

## BUILD.0d and publication coordination

The two active development slots are **INT.2b and BUILD.0d**. BUILD.0d owns the
compilation timeout investigation, implementation, qualification and any shared
applicability-contract changes. INT.2b owns acceptance and documentation.
BUILD.0d receives priority for hosted macOS qualification.

At the inspection cutoff, repository Actions showed no queued or running
workflows, and no published BUILD.0d PR/clearly identified branch was found.
Unpublished work may be active; queue vacancy is not coordination consent.
This preparation therefore uses a documentation-only `[skip ci]` publication
and requests zero ordinary workflows, reruns or dedicated native experiments.
The PR description records this hold so publication does not compete for the
native pool. Skipped/pending checks remain outstanding.

After BUILD.0d's required validation and explicitly authorized integration,
inspect its actual merged commit and any shared source-applicability contract
changes. Preserve original evidence producer identities; record later
applicability separately. INT.2b must not regenerate registries, change validation
predicates, alter workflow scheduling/watchdogs or resolve BUILD-owned findings.

The current ordinary workflow has pull-request/push triggers and no manual
dispatch trigger. Any eventual action producing a new ordinary run must be
coordinated against BUILD.0d and the two-slot budget. Re-running an older attempt
does not test a later BUILD.0d-integrated head/base.

## Controlled integration sequence

| Step | Required action | Current state / evidence to record |
| --- | --- | --- |
| 1 | Obtain explicit architectural decision approval. | Pending D01–D12. Record exact accepted scope, approval reference/date, conditions/exclusions, owners and remaining obligations. Evidence-review approval is insufficient. |
| 2 | Finalize approved canonical amendments in #97. | Prepared, not applied. Reconcile every affected older requirement, retain history and unsupported gates, and update inbound fragments consistently. Partial approval permits only partial promotion. |
| 3 | Complete BUILD.0d validation and authorized integration. | Pending; exact correction/revision and applicable native results not yet available. INT.2b does not authorize this merge. |
| 4 | Establish applicable publication requirements for #95/#96. | #95 skipped ordinary CI; #96 failed at its own producer. Record the approved revision-specific treatment after BUILD.0d; do not substitute main's pass. |
| 5 | Obtain separate authorization to merge the audits. | Pending for both #95 and #96. Architecture approval does not authorize either merge. |
| 6 | Merge the audit PRs without changing reviewed snapshots. | Not performed. Avoid branch refreshes merely to update the base; any necessary reconciliation must preserve the exact audit directory trees above. |
| 7 | Reconcile #97 against the actual resulting main. | Pending steps 3–6. Use the actual integration commit, not a simulated or anticipated base. |
| 8 | Verify both preserved audit directory identities. | Reviewed-object checks pass now; actual integrated-main and final #97 checks remain required. |
| 9 | Verify architectural consistency and final integration scope. | Prepared map and local scope checks complete; repeat against accepted owner text and actual integrated base. Do not reopen unrelated research. |
| 10 | Complete applicable final-head publication checks. | Pending runner coordination and final head. Record PR head, base, tested merge, run/attempt and every applicable outcome. Neither skipped checks nor a previous run qualify a new revision. |
| 11 | Obtain separate authorization to merge #97. | Pending. Leave draft/open/unmerged; no automatic merge. INT.3 starts only after the agreed integration boundary. |

The prior conflict-free local integration simulation is historical preparation
only. It does not merge any PR or satisfy steps 6–10. Actual post-BUILD.0d main
must be inspected before those steps are represented as complete.

## INT.3 handoff

The [handoff](int3-handoff.md) retains all 132 dispositions, the six bounded
delivery slices and their conditions. Serial exclusive-body units, synchronous
files, frozen two-image composition, a real compiled-C component, single-threaded
applications and selected graphical workloads remain independently selectable
when their exact owner obligations are satisfied. General shared recovery,
asynchronous I/O, dynamic loading, broad ISA coverage, guest concurrency and a
general graphics layer are not artificial prerequisites.

Upstream zlib `adler32_z` remains a recommendation for INT.3 selection and actual
compiled-binary inventory. No candidate was built, final schedule established or
new development track started. The [validation/resource report](coverage.md#int2b-validation-and-resources)
records what was checked, actual local costs and unperformed publication work.
