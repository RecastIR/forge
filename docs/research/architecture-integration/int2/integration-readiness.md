# INT.2b architectural acceptance and integration readiness

## Scope and current checkpoint

This is an integration record within the existing INT.2 analytical package.
The [decision register](decision-register.md) records acceptance; existing
component owners remain the architectural authorities. INT.2b continues from
reviewed `7cb1e9955ec6f9628ca6daabf4b7db0a3bc9edbf`, with inspected main
`cc591629aa864ebe3d7fdba9ea71fc079ccfc401`.

The earlier preparation checkpoint found no separate approval. On December 9, 2026 (EST), [maintainer approval record](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576), the maintainer explicitly accepted D01–D12 within the recorded scopes and exclusions. All fifteen mapped owner amendments are finalized in this branch; prior pending records remain at `9d5c1b6a19c83015917cdc4da493b66acdd75c69`. No merge, new implementation or qualification is authorized.

| Readiness dimension | Current disposition | Remaining gate |
| --- | --- | --- |
| Architecture acceptance readiness | **12/12 accepted; 15/15 owner amendments finalized in this branch.** | Recheck against actual integrated main; no unresolved mechanism/empirical question is implicitly settled. |
| Publication readiness | Documentation finalized; bounded in-memory document and Git-object checks recorded in coverage. Ordinary final-head checks and fresh checkout replay are outstanding. | BUILD.0d validation/integration and runner coordination, then applicable audit and final #97 checks. `[skip ci]` is a publication hold, not success. |
| Merge readiness | Blocked; no audit or #97 merge authorized. | Controlled sequence below, including actual-main reconciliation and separate authorizations. |
| INT.3 readiness | Handoff input finalized; start blocked. | Accepted owner contracts and completed agreed integration boundary. No application build or final schedule in INT.2b. |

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
only appended proposed headings. Its scoped actions are applied; unresolved broader proposals remain.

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

BUILD.0d is published as [PR #98](https://github.com/RecastIR/forge/pull/98), head `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184`. Its [ordinary CI run 48457315159](https://github.com/RecastIR/forge/actions/runs/48457315159) was in progress at the finalization inspection. This documentation-only publication uses `[skip ci]` to preserve BUILD.0d priority. No ordinary workflow, rerun or dedicated native experiment is requested. Skipped/pending checks remain outstanding.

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
| 1 | Obtain explicit architectural decision approval. | Complete: explicit D01–D12 approval recorded with date, exact scope, exclusions, owners and remaining obligations. |
| 2 | Finalize approved canonical amendments in #97. | Complete within the approved scope in this branch; original alternatives retained and unsupported gates preserved. Actual integrated-main consistency still requires step 9. |
| 3 | Complete BUILD.0d validation and authorized integration. | #98 published; ordinary run 48457315159 in progress at inspection. Required native validation and separate integration authorization remain pending. |
| 4 | Establish applicable publication requirements for #95/#96. | #95 skipped ordinary CI; #96 failed at its own producer. Record the approved revision-specific treatment after BUILD.0d; do not substitute main's pass. |
| 5 | Obtain separate authorization to merge the audits. | Pending for both #95 and #96. Architecture approval does not authorize either merge. |
| 6 | Merge the audit PRs without changing reviewed snapshots. | Not performed. Avoid branch refreshes merely to update the base; any necessary reconciliation must preserve the exact audit directory trees above. |
| 7 | Reconcile #97 against the actual resulting main. | Pending steps 3–6. Use the actual integration commit, not a simulated or anticipated base. |
| 8 | Verify both preserved audit directory identities. | Reviewed-object checks pass now; actual integrated-main and final #97 checks remain required. |
| 9 | Verify architectural consistency and final integration scope. | Owner amendments finalized; repeat consistency/scope checks against actual integrated base. Do not reopen unrelated research. |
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
