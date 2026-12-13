# R6.1 qualification applicability

**No successor activated.** The Python workflow and independent verification owners retain authority. [Assessment](assessment.py) · [Bindings and failed assertions](evidence/qualification.json) · [R6 ledger](../tool-r6/evidence/qualification.json)

## What changed

The comparison uses integrated main `02fd39b`, accepted R6 `7c2784c`, the combined base `926f4cf` and the tested implementation `8fccb4c`. The ledger contains the full revisions. Hashes are over file contents. Set digests use SHA-256 of the path-to-hash map serialized with the existing R4 canonical JSON function. The review scripts are recorded separately from the implementation under test.

* All 399 R6 paths match the accepted and combined Git objects. Two hashes changed at the implementation. The new configure probe brings that set to 400. The registration and assessment scripts bring the prospective review to **402 paths**. Apply the five old/new entries under `delta` to the R6 path map to reconstruct it. Each projected contract includes all three additions.
* All 29 selected observation contracts (36 links to 29 forms) still bind their reviewed identities. Six of their 134 active inputs now differ from main in every contract. R6 inherited changes in `Makefile`, `tests/differential/test_coverage.py`, `tests/integration/lift_inventory.py` and `tools/native_oracles.py`. R6.1 adds `tests/CMakeLists.txt` for grouped registration and `tests/integration/test_process_inventory.py` for the fixture and its controls. The extra probe is a prospective dependency outside the frozen lists. Its inclusion needs review before any successor decision.
* The CMake change alone changes the 102-file native differential source set and all five managed source sets, including the current 34-file set. The same file changes the BUILD.0, BUILD.1a and follow-up source projections (195, 147 and 222 paths). The ledger records each old and new set digest. Those source comparisons do not measure compiler behavior. BUILD.1-V remains open.
* The pilot's broader source scope gains three differences relative to R6, bringing the total against main to seven. The four prior differences remain. No producer, reader, workflow, inventory, Go, vendor or sealed-session source changed. The unchanged tooling module difference from main still applies to shared-scalar, compilation-units and block-recovery research.
* All 17 protected hashes and 459 retained observation objects were verified. Historical captures retain their original identities. The independently observed sealed guard and worker hashes match R6. The private worker ran in new sessions at the tested revision. The probe runs in production configuration and does not extend the R6 sealed worker's guard.

## Regression attribution

| Suite | Integrated main | Accepted R6 | R6.1 |
| --- | --- | --- | --- |
| `test_coverage.py` | 59 passed | 51 passed, 8 failing methods, 9 assertions | Same 9 assertions |
| `test_qualification_evidence.py` | 66 passed | 62 passed, 4 assertions | Same 4 assertions |

Both candidate suites exited 1. Every ordered method identity, failing case, subtest, assertion expression and observed result matched the R6 record. No errors or skips occurred. The unavailable and missing outcomes of the incomplete-evidence test account for two assertions in one method. Changed observers make previously current claims stale and affect derived counts. The additional source differences do not introduce a new assertion failure. The [ledger](evidence/qualification.json) retains all 13 failures under `regression`.

Both validators exited 0 against integrated main. Structural validation found 29 stale, two unqualified and one unknown form. Historical validation validated the pilot at its recorded identity and found 31 stale and one unknown form. Both reported 29 changed contracts and zero validation failures. The protected qualification baseline and associations are unchanged.

## TOOL.R7 handoff

Under the [maintainer acceptance](README.md#maintainer-acceptance), subsequent integration must include the [configure probe](../../../../tests/integration/probe_process_interpreter.py) and both project dependencies, [process_execution.py](../../../../tests/integration/process_execution.py) and [process_inventory.py](../../../../tests/integration/process_inventory.py), in the applicable production source closure. Preserve the historical bindings. Before any authority change, reassess the affected contracts and obtain fresh applicable producer evidence.

Retain independent producer and aggregate verification, the Python Release filter and the current build owner. Demonstrate guest-process settlement and quarantine enforcement for every path that can reuse a build. Neither a successful interpreter probe nor a retired tooling session establishes those properties. The R6 live controls remain disposable-fixture evidence only.
