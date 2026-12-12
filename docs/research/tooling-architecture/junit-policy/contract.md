# TOOL.2c policy contract and lift ownership

This is the design for the shadow command at integrated base
`451cb43ea53a6bb6622287350cacacec411176dc`. The [roadmap](../roadmap.md)
and [D01–D03](../junit-reader/xml-compatibility.md#maintainer-decisions)
govern the experiment. The frozen reader at `cc558b9006bb65249f23e8e842377638cc35475d`
has identical reader, host, lift module and inventory bytes here. Replay must
still obtain those bytes from the historical revision.

## Incumbent contract

| Owner | Input and result | Failure and order |
| --- | --- | --- |
| [Parser](../junit-reader/README.md) | Ordered occurrences, decoded attributes, three direct marker flags, nullable first direct stdout and stderr | Reject invalid documents before delivering any facts. An absent name is a fact. |
| [Native policy](../../../../tools/native_oracles.py) | REQUIRED (54, including GROUPS in place), RELEASE_REQUIRED (seven), BEHAVIOR_TESTS (codegen, native, differential) | Exact case-sensitive names, ordered anchored CTest alternatives with final LF. Default native. Release is a strict subset. The shell handles Make's dollar escaping. |
| missing_oracles | Visit the selection in declaration order. Require one occurrence with status `run`, no skipped, failure or error child and valid CI.5 stdout for an eligible lift group | Append each unsuccessful name once. Absent status differs from the empty string. No validation of unrelated cases, stream presence or truncation here. Invalid record data is a missing oracle. |
| oracle_streams | In document order inspect each first direct stream for the exact substring `[This part of the test output was removed since it exceeds the threshold of ` (including final space) on native REQUIRED, even for Release | Stop on first truncation for that stream. Then look up every name. For behavior tests the last **present** stream wins, including empty strings. Absence never erases an earlier value. |
| junit_evidence | Stable name-sorted rows of name, nullable status, failure, skipped and error, followed by behavior, stderr and native missing_oracles | Name access precedes stdout and stderr. A missing list with entries still yields a projection. Even Release input gets native projection. |
| CLI | Compute selected missing names, then check stdout, then stderr. Silent zero or exact rejection text, filter bytes or argument error | Stdout truncation precedes anonymous name, then stderr truncation, then ordinary missing results. Missing name raises KeyError during stream projection. An empty or unknown name alone is allowed. |
| [Producer](../../../../tools/host_evidence.py) | native_tests validates configuration first, then streams, nonempty deterministic stdout, mandatory oracles, unique configured names, exact executed inventory and successful execution of **all** cases | record and verify both enforce admission. Unknown or failed extra cases and absent deterministic output illustrate why standalone checks cannot certify a producer. |
| Qualification consumers | [Trial measurement and reread](../../../../tools/qualify-native-ctest.py) compare projected behavior and retain reader errors. [Host comparison](../../../../tests/differential/compare_hosts.py) also verifies producers. [Aggregate](../../../../tests/differential/coverage_report.py) verifies evidence and independent claims | None of these gates moves. [test-forge.sh](../../../../tools/test-forge.sh) and the native, presets and qualification Actions keep their Python interfaces. |

## CI.5 dependency map

[Python module](../../../../tests/integration/lift_inventory.py) ·
[Inventory](../../../../tests/integration/lift-inventory.json) ·
[Producer](../../../../tests/integration/test_functions.py)

| Entry | Direct consumers and transitive responsibility |
| --- | --- |
| GROUPS | native_oracles expands REQUIRED and checks eligibility. inventory and validate_configuration check the group set. lift_evidence_fixtures uses it in synthetic regressions. CMake independently registers the three concrete suites. |
| inventory() | test_functions loads the partition before discovery. validate_records reloads it. lift_evidence_fixtures and test_coverage construct and challenge synthetic evidence. |
| selection() | test_functions checks discovery against the sorted union `lift` and executes the ordered selected group. validate_records uses the same selection. The union belongs to execution, outside the candidate's mandatory groups. |
| validate_records() | test_functions validates its own in-memory observations after execution. validate_output supplies decoded observations during report review. |
| validate_output() | missing_oracles invokes this for each eligible group. This reaches the shell gates, projection callers and producer, including both historical replay paths. |
| validate_configuration() | Only host_evidence.native_tests directly calls this. It checks the fixture, commands, lock, dependencies, disabled flag and 75/55/50 second watchdogs. |

The native producer records 18/1/8 cases and 90/117/37 ordered subtests in
general, cyclic state and writable code. It counts commands and independent
observations, including recovery_contract and validate_writable_target_failure.
Their implementations stay independent. Result checking compares recorded
obligations and cannot establish semantic correctness by itself. Pinned
[replay](../junit-corpus/README.md) and the [facts adapter](../junit-reader/validate.py)
load the original module and producer. The current 29 selected contracts each
bind both inventory files, test_functions, native_oracles, host_evidence and
test-forge. Any change to a responsibility in those files affects the whole
file identity, even if another caller never invokes that function. The trial
and host comparison scripts have no direct selected source binding at this base.

## Decisions approved by the maintainer for TOOL.2c

**B approved.** Check only recorded results in the existing Go command,
reading the one inventory at runtime. Use the typed facts directly. Preserve
case definition order and reject duplicate keys, record shape changes, missing
or extra cases, reordered subtests, missing observer operations and inadequate
disassembly. Permit more llvm-objdump calls, including when the minimum is zero.
All other operation counts must match exactly. Python remains the only active
authority. Remove the shadow selection generation at qualified cutover and
retire Python report validation after its final consumer moves. Python can
still check the producing test run against the same inventory.

**A considered.** A single Python child per eligible report avoids a second
decoder but requires interpreter discovery, a data protocol, reliable stderr
and exit handling, and a distinct failure for unavailable or interrupted
validation. A 15-sample local feasibility probe of all three CI.5 Dev streams
(50,543 bytes of JSON) measured 0.37 ms median in Python versus 27.53 ms
through a fresh Python process with piped input. This excludes Go launch and
serialization. The bridge would need removal at a later validator migration.
**C deferred.** Moving execution, discovery or CTest reconciliation would bind
the change to test and producer ownership, source transitions and native
qualification without improving the read-only result check.

**Completion count approved.** Require exactly one integer fixture inspection
for writable code and an empty object elsewhere. Python compares the complete
dictionary using ordinary equality, admitting true and floats equal to one.
Preserve those observations and classify the stricter candidate result
separately. Passed-case counts already require nonnegative integers.

**Diagnostics approved.** Keep the Go usage, file and XML categories. D02
identifies the report, zero-based occurrence and absent name attribute at
the operation that needs it. Keep original Python errors in the replay.
Preserve exact success, filter, missing-oracle and truncation CLI bytes.

## D04 — Canonical inventory failure classification

**Accepted for the shadow candidate at `949fe24eb07a82e5da01dc2e31c998524a550eb3`.**
The canonical lift inventory is qualification configuration. When an
operation reaches a selected lift group with exactly one successful testcase, acquire and
validate the canonical inventory as a whole. The first eligible group
loads the file and subsequent groups share the validated inventory for
that invocation.

If the inventory cannot be acquired or validated, return `lift_inventory`
with diagnostic kind `input_access`, exit 3 and empty stdout. If the
inventory is valid, an invalid lift observation contributes the affected
group to the ordered missing-oracle list. Filters, parser-only reads,
Release policy and native operations with no eligible lift groups complete
their own checks without opening the file.

After report access and XML parsing, native policy computes missing
oracles before validating streams. A required inventory failure therefore
wins before truncation, anonymous names or ordinary missing results.
Evidence checks names and streams before missing oracles. An earlier
name or stream defect can win and still leaves stdout empty. For both
paths, the [reproductions](inventory-failures.md) specify the differences
from Python for inaccessible files, malformed definitions and compound
failures. The maintainer accepted those reproduced differences and the
existing Go implementation. TOOL.2d must review caller expectations
before changing qualification authority.
[Maintainer decision](inventory-failures.md#maintainer-decision)
