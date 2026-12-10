# BUILD.0d.3 maintainer decision request

Prepared December 10, 2026 for PR #98. These are acceptance-record labels,
not development tracks. **All four decisions are pending.** Task assignment,
implementation instruction, workflow success and the original performance
decision are not approval. Approval reference/date/approver are unset for each
row; replace them only with an explicit scoped maintainer response.

| ID | Requested decision | Conditions and exclusions | Status / approval reference |
| --- | --- | --- | --- |
| BUILD0D-D01 | Permit integration of reviewed `7f860127` with F1 retained as unresolved intermittent correctness risk. | No actionable runtime defect established; original predicate unknown. Preserve every assertion, all 64 trials, sleep/signal semantics, sanitizers, runtime-only checks, deadlines, predicate diagnostics, nested failure evidence and fail-closed qualification. Any recurrence fails and requires investigation. No new reproduction authorization; not a declaration of correction. | Pending / none |
| BUILD0D-D02 | Accept current passing lift qualification with remaining timeout risk. | Historical 90.0371 s failure remains failed; current 75.0182 s pass is separate. Retain measured fixture correction, 90 s watchdog, all 27 cases and all independent oracle calls. No exact historical cause claimed; further optimization needs actionable evidence. | Pending / none |
| BUILD0D-D03 | Accept only the additional ordinary Dev 23.2187 s and Sanitize 26.5813 s summary deviations for the reviewed implementation. | Existing optimization, all 257 cases and historical validation stay required. Targets remain median ≤15 s and individual <20 s; mandatory watchdog remains 30 s. No acceptance of arbitrary future degradation or elimination of timeout risk. Original four-value acceptance remains limited to its original scope. | Pending / none |
| BUILD0D-D04 | Confirm a blocking disposition for the differential process-owner correction within the existing BUILD slot. | Review demonstrates unsafe signal-after-reap ordering and no general cleanup-confirmation result. No misdirected signal or leak observed. Do not silently defer or expand self-hosted macOS use. Follow the owner-specific handoff, review required contract successors and qualify natively before readiness. A separate disposition would require explicit evidence that no mandatory current safety requirement is waived; this report does not establish that. | Pending / none |

The [acceptance report](closure.md) and [owner handoff](differential-owner-handoff.md)
are the concrete review scope. The final publication-policy choice is already
recorded: one ordinary CI run after all final changes. It approves no residual
risk. If an approval narrows or rejects a request, retain its exact wording,
date and reference and keep the affected blocker open. No accepted revision
or integration-ready status may be recorded until conditions are fulfilled.
