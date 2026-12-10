# INT.2b architectural acceptance and integration readiness

## INT.2c integration record · December 10, 2026

**Architecture integration is complete at `9e85c3480c8ee4b53716a939a7c674a3bffad593`.**
The maintainer selected one open INT.3 documentation PR for this closeout and the roadmap.
GitHub records `ziflex` merging each architecture PR. The December 9 approval applies
to the decision scopes. The individual merge events establish the publication history.

| Integration order | Reviewed head | Result on main | Verified publication scope |
| --- | --- | --- | --- |
| [BUILD.0d #98](https://github.com/RecastIR/forge/pull/98) | `7f8601270e6b475f408456155b251c8c3323566e` | `14c470735f4421f6de1149c8076a51a7138435c7` | Accepted implementation baseline. Its ordinary CI producer is recorded in [BUILD applicability](qualification-reconciliation.md#build-applicability-after-integration). |
| [INT.1a #95](https://github.com/RecastIR/forge/pull/95) | `1933248ec72dbe4ebc17f22b78f7b52dbb31be6a` | `9db50ab82b3fec84b3ed1e5e88fd485e71b83cee` | 10 audit files. Integrated subtree `8aa97ac5f7232dba8c58e892b216721878f6d860`. Ordinary CI held at reviewed head. |
| [INT.1b #96](https://github.com/RecastIR/forge/pull/96) | `2132dfffb85b8f19c5fbd5c8d060067eccb885ed` | `92f28a49d9c745d36f3628e314206398add555e1` | 13 audit files. Integrated subtree `fbdadf7ee34534ce620316b427f083c69eeea9ff`. Historical Sanitize summary timeout and aggregate failure remain recorded. |
| [INT.2 #97](https://github.com/RecastIR/forge/pull/97) | `28f8502f9b74129ff6e0f07ad49b7f19efdb532e` | `9e85c3480c8ee4b53716a939a7c674a3bffad593` | Final head `2c50751c5214f7800e12e6f506407cbba3b56da2` incorporated #96's resulting main. All 39 documentation and evidence paths retain their reviewed blobs and modes. Final head and published main have identical complete trees. |

### Acceptance by dimension

| Dimension | Disposition |
| --- | --- |
| Architectural consistency | The decision register and 15 mapped owner amendments retain the 12 approved scopes. #98's implementation and the audit publications introduced no competing owner requirement in those amendments. Original findings, dependencies and exclusions remain traceable. |
| Documentation integrity and publication | Both audit snapshots and INT.2 are published. The scoped checks below cover the integrated contents. At the December 10 inspection, the effective main rules prohibited deletion and non-fast-forward updates. GitHub listed zero required status contexts. The ordinary #97 run had no final conclusion at the inspection cutoff. [CI producer](https://github.com/RecastIR/forge/actions/runs/48597154527/attempts/1) |
| Implementation readiness | INT.3 can plan the A1 candidate. CI.5 integration and a qualified implementation baseline precede workload implementation. [Roadmap](../int3/README.md) |
| Native qualification | #98's accepted tested merge, #96's failed run, #97's ordinary run and #99's failed tested merge have separate producers and scopes. [Qualification record](qualification-reconciliation.md#build-applicability-after-integration) |
| Production capability admission | Existing owner contracts govern exact binary, form, profile, independent observation and runner requirements. This documentation publication adds zero admitted capabilities. |

### Verification against integrated main

Compare each audit's directory object at its reviewed head, first integrated commit and
final main with `git rev-parse REV:docs/research/architecture-integration/DIR`.
Inspect `git diff --name-status PARENT MERGE` for each publication. For #97, compare
each of its 39 paths with `git ls-tree` at reviewed head and published main, then run
`git diff --exit-code 2c50751 9e85c34`. The #95, #96 and #97 inventories contain documentation and
retained evidence exclusively. Executables, build configuration, workflows, test
predicates, admission mechanisms and qualification registries have zero changed paths.

The traceability check matches 30 audit finding IDs, severities and confidence levels
to 23 reconciliation items in both directions. The 26 register dependencies and
46 typed planning edges, 12 decisions, 15 owner mappings, 26 scenarios and 132 ordered
capability IDs survive integration. The [amendment map](architecture-amendments.md#amendment-map)
locates the normative text for each decision. The [dependency register](dependency-analysis.md#typed-edge-register)
retains the conditions for each planning edge.

The [offline replay procedure](evidence-preservation.md#exact-offline-replay-commands)
passed on integrated main. The seven retained files match the reviewed Git objects.
`sha256sum -c` verified all six entries in the checksum file. Exact member sets,
sizes and SHA-256 digests matched for all 815 files in the four ZIPs
(677 retirement, 26 historical source, 60 supporting and 52 replay). All eight
baseline/CI.4c × Dev/Sanitize × Windows/Wine comparisons matched their original
output and archived replay byte-for-byte. These comparisons execute the retained
comparator on historical data. Native execution remains attributable to the original producers.

A local structural check covered Markdown tables, relative file links, heading and
line fragments in the published architecture scope and roadmap. It parsed the
audit, reconciliation and preservation JSON and resolved immutable Forge source
links against the cited Git objects. The upstream zlib commit, source, headers and
license blobs were checked against its Git tree. The PR diff is limited to Markdown.
Use the existing documentation CI hold for this publication while CI.5 owns the
native allocation. The hold supplies no native result.

The following INT.2b sections preserve the sequence and pending states as observed
before these integrations.

## Scope and current checkpoint

This is an integration record within the existing INT.2 analytical package.
The [decision register](decision-register.md) records acceptance; existing
component owners remain the architectural authorities. INT.2b continues from
reviewed `7cb1e9955ec6f9628ca6daabf4b7db0a3bc9edbf`, with inspected main
`cc591629aa864ebe3d7fdba9ea71fc079ccfc401`.

**Historical preparation checkpoint — December 9, 2026, 21:04:48 EST /
2026-12-10 02:04:48 UTC:** all three PRs were draft, open and unmerged. INT.2a's
evidence correction had passed review, but assignment/evidence review supplied
no D01–D12 approval. PR #97 then had no separate approval; all twelve acceptance
dispositions were pending and zero owner proposals had been promoted. That
observation remains accurate for its cutoff.

**Current architectural disposition — 12 accepted, 0 pending within the offered
scopes.** The [explicit maintainer approval](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576)
is dated **December 9, 2026 (EST)** and recorded at `2026-12-10T02:29:49Z` against
published preparation `9d5c1b6a19c83015917cdc4da493b66acdd75c69`. It supersedes
the preparation's pending acceptance status. All fifteen mapped amendments are
finalized in their existing owners, including in-place reconciliation of earlier
requirements. The approval does not authorize any merge, production change,
qualification-mechanism change, new native research, application build or INT.3 start.

The subsequent publication `b5e32e3fc3e512d07e6232c4e90c124755a95adb`
(`2026-12-10T02:45:53Z`) also records scoped acceptance/finalization. Its
[validation account](https://github.com/RecastIR/forge/blob/b5e32e3fc3e512d07e6232c4e90c124755a95adb/docs/research/architecture-integration/int2/coverage.md)
describes Git-object/document checks and an unavailable executable checkout at
that capture. This continuation retains that history and reconciles the owners
using the available checkout; the current [validation report](coverage.md)
separately records resumed local verification. Earlier checks are not relabelled
as later executions or native qualification.

| Readiness dimension | Current disposition | Remaining gate |
| --- | --- | --- |
| Architecture acceptance readiness | Complete within the offered scopes: 12/12 decisions accepted and all fifteen amendments finalized. | Implementation, qualification and empirical obligations remain explicit. Repeat integration consistency checks against actual resulting main. |
| Publication readiness | Documentation finalization is prepared for publication in existing #97; ordinary final-head qualification remains outstanding. | BUILD.0d validation/integration and runner coordination, then applicable audit and final #97 checks. `[skip ci]` is a publication hold, not success. |
| Merge readiness | Blocked; no audit or #97 merge authorized. | Controlled sequence below, including actual-main reconciliation and separate authorizations. |
| INT.3 readiness | Handoff input reflects accepted contracts and qualification limits; start remains blocked. | Complete the agreed integration boundary. INT.3 must select/inventory its actual compiled binary; no application build or final schedule in INT.2b. |

The latest [qualification addendum](qualification-reconciliation.md#int2b-current-publication-checkpoint)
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
their original endpoints/classes and semantic conditions; acceptance-dependent
annotations now identify the discharged decision gates. The
[fifteen-amendment checklist](architecture-amendments.md#int2b-finalization-checklist)
includes older requirements and global status statements in each owner, not
only appended headings. Its scoped documentation actions are applied. AM13 and
AM15 retain their factual corrections with acceptance addenda; they supply no
new lifecycle or current-source qualification.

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

At the historical 21:04:48 EST preparation cutoff, repository Actions showed no
queued/running workflows and no published BUILD.0d PR or clearly identified branch.
That observation did not establish absence of unpublished work or coordination
consent. The later inspection identifies **[BUILD.0d PR #98](https://github.com/RecastIR/forge/pull/98)**
at `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184`; its
[run 48457315159](https://github.com/RecastIR/forge/actions/runs/48457315159)
was **in progress at the latest inspection** (22:02:19 EST / 03:02:19 UTC):
the presets job succeeded, macOS Dev failed, and Sanitize was still running. No accepted BUILD.0d integration is recorded.
Its completion/outcomes must be inspected before the integration gate can advance.

INT.2b retains documentation-only `[skip ci]` publication and requests zero ordinary
workflows, reruns or dedicated native experiments.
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

Historical INT.2b checklist. The [INT.2c record](#acceptance-by-dimension) gives the disposition after publication.

| Step | Required action | Current state / evidence to record |
| --- | --- | --- |
| 1 | Obtain explicit architectural decision approval. | Complete for INT2-D01–D12: December 9, 2026 (EST), [approval reference](https://github.com/RecastIR/forge/pull/97#issuecomment-7572871576). Exact scopes, exclusions, owners and remaining obligations are recorded individually. |
| 2 | Finalize approved canonical amendments in #97. | Complete as documentation: all fifteen mappings finalized, earlier incompatible requirements scoped/superseded, history and unsupported gates retained. Publication remains in existing #97. |
| 3 | Complete BUILD.0d validation and authorized integration. | Pending. #98 head `fc8393d1fdfb6c5a9d68abf99c9e5d41f1e18184`, run `48457315159`: presets succeeded; Dev failed and Sanitize remained in progress at the latest inspection. No accepted integration or merge permission is inferred from architectural approval. |
| 4 | Establish applicable publication requirements for #95/#96. | #95 skipped ordinary CI; #96 failed at its own producer. Record the approved revision-specific treatment after BUILD.0d; do not substitute main's pass. |
| 5 | Obtain separate authorization to merge the audits. | Pending for both #95 and #96. Architecture approval does not authorize either merge. |
| 6 | Merge the audit PRs without changing reviewed snapshots. | Not performed. Avoid branch refreshes merely to update the base; any necessary reconciliation must preserve the exact audit directory trees above. |
| 7 | Reconcile #97 against the actual resulting main. | Pending steps 3–6. Use the actual integration commit, not a simulated or anticipated base. |
| 8 | Verify both preserved audit directory identities. | Reviewed-object checks pass now; actual integrated-main and final #97 checks remain required. |
| 9 | Verify architectural consistency and final integration scope. | Accepted-owner reconciliation is recorded and bounded local checks apply to this documentation revision; repeat against actual integrated main and the final #97 scope. Do not reopen unrelated research. |
| 10 | Complete applicable final-head publication checks. | Pending runner coordination and final head. Record PR head, base, tested merge, run/attempt and every applicable outcome. Neither skipped checks nor a previous run qualify a new revision. |
| 11 | Obtain separate authorization to merge #97. | Pending. Leave draft/open/unmerged; no automatic merge. INT.3 starts only after the agreed integration boundary. |

The prior conflict-free local integration simulation is historical preparation
only. It does not merge any PR or satisfy steps 6–10. Actual post-BUILD.0d main
must be inspected before those steps are represented as complete.

## INT.3 handoff

The [handoff](int3-handoff.md) reflects all twelve accepted decision scopes and
retains all 132 dispositions, the six bounded delivery slices and their conditions.
Serial exclusive-body units, synchronous
files, frozen two-image composition, a real compiled-C component, single-threaded
applications and selected graphical workloads remain independently selectable
when their exact owner obligations are satisfied. General shared recovery,
asynchronous I/O, dynamic loading, broad ISA coverage, guest concurrency and a
general graphics layer are not artificial prerequisites.

Upstream zlib `adler32_z` remains a recommendation for INT.3 selection and actual
compiled-binary inventory. No candidate was built, final schedule established or
new development track started. The [validation/resource report](coverage.md)
records what was checked, actual local costs and unperformed publication work.
