# Accepted decisions and implementation order

The maintainer **accepted TOOL-D13 through TOOL-D18** at [reviewed revision `0b5643d1d2a078a91acd0b8614d20b6bd30e8a12`](https://github.com/RecastIR/forge/commit/0b5643d1d2a078a91acd0b8614d20b6bd30e8a12) with the sequencing amendment and conditions below. This continues [TOOL-D01–D12](../roadmap.md#alternatives-and-decision-register). Reader D01–D04 and the earlier CI.5 result decision retain their own scopes.

**Shared declarative selections must be established before the first active Go authority transition.** This supersedes the [original split sequence](https://github.com/RecastIR/forge/blob/0b5643d1d2a078a91acd0b8614d20b6bd30e8a12/docs/research/tooling-architecture/junit-integration/decisions.md). Design acceptance grants no native allocation, successor activation, active cutover or retirement. Python retains sole active qualification and producer-admission authority.

| Accepted decision | Problem and evidence | Disposition | Conditions and outstanding review |
| --- | --- | --- | --- |
| TOOL-D13 · selection ownership | [Python tuples and generated Go](integration.md#one-selection-owner) agree today. Builds alone cannot detect drift. | Accept Alternative B. Establish one ordered data file and narrow Python and Go loaders first. Go-only ownership would impose queries or generation on Python. | Require packaging, registration, selection and producer checks. Keep one lift inventory. The temporary Python-to-Go generator remains research-only. Any extension into active qualification needs separate authorization. |
| TOOL-D14 · provisioning | [Cold compilation](measurements.md#standalone) exceeds typical job savings. | Accept one verified build per applicable session or job for maintainability and ownership under the [2b.1 amendment](#accepted-tool-d14-amendment-for-2b1). No CI speedup has been established. | BUILD and CI owners must verify actual Darwin provisioning, concurrent publication, executable identity and installed cost. Keep the exact pin and offline isolation. Exclude per-call compilation, cross-job binaries and runtime dependencies. |
| TOOL-D15 · standalone authority | [Shell probes](test_probe.py) retain filters and rejection. [Context and input gaps](diagnostics.md) remain. | Accept standalone native and Release gates and filter integration, with separate reviews. Preserve all existing admission and independent observation requirements. | Require D13 and D14, real producers, adverse controls, diagnostic compatibility and D17–D18 review. Fail closed. No automatic Python retry, producer switch or process changes. |
| TOOL-D16 · in-process consumers | [Measured caller cycles](measurements.md) penalize per-projection children. Full admission rejects an authentic gate success. | Accept temporary retention of in-process Python. Preserve independent rereads. Investigate scoped immutable projection reuse separately. | Trial, comparison and producer owners must review costs, error order and evidence boundaries independently. Language consolidation alone cannot justify a subprocess. No persistent cache or assumed delegation. |
| TOOL-D17 · qualification | [Source review](qualification.md) reaches 29 selected cases and 29 affected forms at this base. | Accept append-only transitions. Retain historical objects and recompute every affected identity against actual integrated main and the final implementation. | Qualification and reference owners and protected reviewer @ziflex must review exact projections. Historical observations cannot qualify a new authority. Share fresh evidence only where scope, bytes and provenance agree. |
| TOOL-D18 · rollback and retirement | [Failures](diagnostics.md) can signify incomplete evidence, invalid configuration or genuine rejection. | Require explicit restoration of the last qualified bundle and separate, audited retirement. No automatic fallback, erased evidence or indefinite unreviewed dual authority. | Maintainer, caller, qualification and protected owners must review reversal and verification. Require zero live users and original owner approval for removal. Preserve justified Python responsibilities. |

## Accepted TOOL-D14 amendment for 2b.1

The maintainer accepted [the reviewed v2 design at `869d3ae7b4fe654a5fbd8ac6c8478eb9ae53c43a`](https://github.com/RecastIR/forge/blob/869d3ae7b4fe654a5fbd8ac6c8478eb9ae53c43a/docs/research/tooling-architecture/junit-integration/decisions.md#proposed-tool-d14-amendment-for-2b1), including the external Python bootstrap and applicability checks, their source-size increase and the [measured resource costs](https://github.com/RecastIR/forge/blob/869d3ae7b4fe654a5fbd8ac6c8478eb9ae53c43a/docs/research/tooling-architecture/junit-integration/boundary-validation.md#before-and-after). Further optimization requires new actionable evidence.

Retain one verified native build per local session or consuming job. BUILD owns verified acquisition, offline Go discovery, compilation and ordered publication. The external launcher owns checkout, current applicability, independent executable verification and lock lifetime. The Go reader owns report parsing and policy when explicitly invoked. Keep the existing bootstrap and support native Linux and Darwin amd64/arm64, with native Darwin arm64 qualification still required. Establish the bounded scan only on exact agreement with discovery. Require fresh enumeration and hashes at consumption and retain Go revalidation for uncertain cases. Use one explicit v2 pair. No cross-job reuse or authority transition.

[Lifecycle proof, alternatives and limitations](boundary.md) · [Resource and validation evidence](boundary-validation.md) · [2g handoff](provisioning.md#ci-boundary-and-2g-handoff)

The maintainer also approved a reader-specific restriction. Reject active local assembly in the reader and every nonstandard dependency reported by the pinned Go driver. Apply this at both provisioning scans and every full rediscovery. Inactive files, packages outside the reader closure and verified standard-library assembly remain eligible. This closes F1 without an assembler include scanner. TOOL.2d.2b.1 is complete. The candidate remains unqualified and 2g requires separate review and authorization.

## Implementation roadmap

### TOOL.2d.2 · four independent reviews

Refresh integrated main, reconcile parallel changes and repeat the live audit before preparing any candidate. Review the following changes separately. Review boundaries need no intermediate authority switches.

| Review | Required outcome before combined qualification |
| --- | --- |
| 2s · [canonical selections](integration.md#one-selection-owner) | Establish Alternative B while Python retains authority. Prove cross-language order, exact regex bytes, registration and configured inventory agreement. Verify the build and both readers have no dependency on the temporary generator. |
| 2b · [executable provisioning](integration.md#build-once) | Bind the canonical bytes, exact compiler and build inputs. Verify offline publication, session reuse, stale and incompatible tool rejection, and plan the required Darwin evidence. |
| 2g · [standalone gates](integration.md#standalone-boundary) | Review native and Release validation against the shared definition, including adverse inputs, stage failures and failed-report retention. Preserve complete Python admission. |
| 2f · [filter integration](integration.md#standalone-boundary) | Review exact filter output, final newline, Make escaping and actual CTest selection independently of gate success. |

Prefer **one final combined activation and one native qualification campaign** when all evidence requirements can be met on the same final candidate. Freeze that scope, [recompute successors](qualification.md#recomputed-applicability), rehearse rollback and request separate authorization for the [required allocations](qualification.md#allocation-proposal-only). Review actual results and protected changes before any activation. If evidence cannot be shared, stop for a revised scope and authorization. No split can bypass 2s or use the generator without separate authorization.

### TOOL.2d.3 · remaining consumers

After a qualified standalone transition, revisit the temporary division of responsibility. Investigate trial (3t) and host (3h) reuse within a single immutable operation. Keep measurement and independent verification reads separate. Compare complete caller cost and diagnostic behavior against in-process Python. Record an owner disposition at this review, including the next review point for any continued split. A producer change (3p) needs its own explicit design, admission review, successor assessment and qualification. No subprocess migration is presumed.

### TOOL.2d.4 · conditional retirement

Repeat the live audit on integrated source. Apply the [retirement criteria](#retirement-audit) individually and qualify any resulting source changes. Use one authoritative decision at each boundary. An authorized shadow comparison can never convert a rejected result into success.

## Recovery decision procedure

| First observed failure | Decision before any further execution |
| --- | --- |
| Tool missing, stale, wrong pin, build or write failure, timeout, signal | Mark the stage unavailable and preserve partial output separately. Check the deployment receipt and build logs. Require a corrected, verified installation before a new authorized attempt. |
| Candidate incompatibility or unexplained result disagreement | Freeze both outputs, inputs, identities and reproduction. Stop promotion and refer to caller and qualification owners for correction or reversal. |
| Invalid XML, missing names or truncation | Reject the report. Retain original bytes, offsets and stage diagnostics. Investigate production of the report and the accepted input boundary. |
| Invalid selection, configured inventory or D04 | Block the affected qualification. Retain actual configuration and acquisition errors. Repair through the owning configuration and source review. A valid inventory with defective recorded results remains an observation failure. |
| Failed, skipped, absent or duplicate testcase, bad deterministic behavior | Report the actual failed admission or gate. Preserve positive siblings and adverse observations. A policy rollback cannot repair a failed test. |
| Missing producer, receipt, reference or incomplete aggregate | Leave the claim unavailable or incomplete as applicable. Recover only admissible evidence under the original attempt rules. No inference from a passing local gate. |

For explicit reversal, record the failed revision, reason, affected cases, approvers and immutable evidence locations first. For the combined transition, restore the actual **qualified** Python selection identified by each [rollback entry](transitions.json). Confirm it against the final approved predecessor. Never select an unactivated intermediate. Restore caller, authority, build and toolchain configuration, selection source and loader, inventory, adapters, environment and receipt readers together. Invalidate current session paths. Ensure the actual restored source scope matches every selected digest. If later changes prevent that match, stop for new reviewed successors.

Retain both old and new objects. Repoint associations and append reviewed reverse transitions for observations and forms, checking for exactly one matching record. Restore applicable producer and reference pins. Review the protected diff against the pre-reversal base, replay history, run the approved fresh affected campaign, verify actual producer identities and check aggregate outcomes. Record the new result and link to the failure. Re-evaluation of rejected inputs requires explicit approval and cannot erase the original result.

## Retirement audit

Repeat import, subprocess, manual workflow, shell, registration, fixture and historical-source checks for every [inventory row](consumers.tsv). Require zero live users, passing adverse tests and complete applicable replay. Retire active Python CLI, report parsing, stream and missing decisions, decoded lift validation, residual selection copies and temporary adapter branches only where replaced and qualified. End live dependence on shadow comparators and the facts adapter. Keep the in-process Python path for all retained callers until a separately reviewed replacement qualifies.

Preserve frozen expectations, original modules at their exact Git objects, all archive and unsuccessful evidence, independent reference and test executions, Python configuration and admission, Conan and Unicorn integration, and aggregate ownership. Verify old and new revisions can still be examined independently. Keep rollback materials until owners explicitly release them. Removal of a live dependency grants no authority to delete its historical record.
