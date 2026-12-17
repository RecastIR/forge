# Maintainer decisions

No authority change is active. The immediate priority is the failed
allocation and the [design review](architecture.md).

| Decision | Evidence for review | Required before proceeding |
|---|---|---|
| Who can clear the interrupted Dev allocation? | Three CTest timeouts, an intact start marker and no independent proof of descendant retirement | Review the supported owner records. Keep the reservation and root intact until the owner can prove settlement or maintainers resolve quarantine through the supported procedure. |
| Which work must remain independent? | 53 Console methods, 45 Native methods, three EntryLifecycle methods on #129, ordered controls, references and negative paths | Approve a versioned per-configuration obligation map, independent expectations and rejection of missing, duplicate, stale and incomplete records. Resolve unobserved historical fields from source. |
| Can fresh launches be scheduled safely? | Large first-use cost, possible overlap sensitivity, no isolated host-service attribution | Decide whether to investigate resource reservations or a lock with measured queue and companion budgets. Require normal worker counts and explicit failure and retirement semantics first. |
| Is the current capacity sufficient? | The retained isolated suites miss 144 s by 35.646 and 17.110 s. A partition alone cannot yield those savings. | Retain current deadlines and targets. Review supported host capacity, incremental cost limits and how to defer changes that cannot fit. Any watchdog or job-policy change needs its own decision and evidence. |
| May the verifier or owner change? | Console and executable lack ordered aggregate receipts comparable to lift/process. Direct subprocess wait cannot prove descendant absence after CTest interruption. | Review Python driver ownership, safe cleanup, independent verification, archival limits, successor identities and failure controls before implementing any change. |
| May experimental work resume? | First watchdog stopped this allocation. No treatment or matched pair exists. | A separate task, resource clearance and explicit new allocation are required. No retry, automatic extension, full campaign, tooling transition or merge is approved. |

The next task should be an **independent native scheduling and settlement
design review**. Start offline with the stopped records. Settle the
ownership decision first, then specify a costed intervention with a
falsifiable prediction for both suites, the exact equivalence tests and
an admission rule for future workload growth. Do not spend another
allocation solely to obtain a passing sample.
