# TOOL.2c.1 lift-inventory failure semantics

D04 is accepted and F1 is closed for TOOL.2c.1.
[Accepted contract](contract.md#d04--canonical-inventory-failure-classification) ·
[Draft PR #110](https://github.com/RecastIR/forge/pull/110)

## Maintainer decision

On December 11, 2026, the maintainer recorded this acceptance in the
TOOL.2c.1 task conversation.

> I explicitly accept D04 as scoped at revision `949fe24eb07a82e5da01dc2e31c998524a550eb3`.

The acceptance covers the existing shadow Go implementation, strict
inventory validation, lazy acquisition, typed `lift_inventory` diagnostics, exit 3,
empty stdout and the operation-specific diagnostic precedence reproduced
below. It covers the observed intentional differences from pinned Python,
including the inventory count types Python admits. The accepted revision
preserves the original historical observations and Python remains the sole
active qualification and producer-admission authority.

The TOOL.2d handoff is ready for separate review. Native qualification,
hosted CI allocation and active authority cutover still require separate
authorization. [TOOL.2d handoff](cutover.md)

## Reproduction

The comparison used Go policy from
`f2557a9f8df0a95bfc80c18c3d748aebd843b8aa` on integrated base
`451cb43ea53a6bb6622287350cacacec411176dc` and the pinned Python source at
`cc558b9006bb65249f23e8e842377638cc35475d`. The frozen source and archive
verification ran before inventory edits. The native cases used the
authenticated CI.5 Dev member `dev/required-tests.xml` or an explicitly
edited copy. The lazy Release policy check also used the authenticated
historical Release report. The CTest configuration used by the separate
Python producer check came from the CI.5 Dev archive. The record identifies
the archive members, report and inventory SHA-256 values, exact edits,
exit status, diagnostics, stdout publication and missing-oracle lists.
The case-by-case record retains the pre-acceptance observation labels
from the reviewed revision. The decision above records their disposition.
[Case-by-case results](inventory-equivalence.json)

The pinned Python module loaded the disposable inventory beside its verified
source. Go received the same root explicitly and identified that inventory
path in its diagnostic. Go parser facts also passed through the pinned
Python CLI, projection and producer. The exact-type comparator checked full
projections before computing digests. For the anonymous Python traceback,
the wrapper frames differ and the adapter comparison checks the last
exception line. The record normalizes only disposable filesystem paths
in diagnostics. Python's projection and producer results are function
returns or exceptions. Exit codes belong to CLI invocations, including the
test wrapper that bounds the Python projection in the FIFO checks.

| Inventory or observation | Pinned Python native policy and evidence | Candidate |
| --- | --- | --- |
| Missing, unreadable, directory | Policy exits 1 with an access error. Evidence raises `FileNotFoundError`, `PermissionError` or `IsADirectoryError` respectively. Mode 000 reproduced the unreadable case under the local account. | Both modes emit `lift_inventory`, exit 3 and leave stdout empty. |
| Zero bytes, empty object, malformed JSON, duplicate operation key, missing group, extra group, empty group, duplicate assignment | Policy exits 1 reporting all three lift groups. Evidence publishes a projection listing those groups. | Both modes reject with `lift_inventory`. |
| Case array in `lift_cyclic_state` | Only `lift_cyclic_state` is missing. | Both modes reject with `lift_inventory`. |
| Missing operations, null operations or negative count in `lift_general` | Only `lift_general` is missing. | Both modes reject with `lift_inventory`. |
| `true` or `1.0` replacing an inventory operation count of `1` | Native policy succeeds silently. Evidence lists zero missing oracles. Python producer admission also succeeds because the inventory comparison uses Python equality. | Both modes reject with `lift_inventory`. |
| Valid inventory, malformed `lift_writable_code` completion record | Policy exits 1 and evidence lists only `lift_writable_code` as missing. | The same policy and projection outcomes. |

## Diagnostic precedence and lazy loading

- With an eligible lift group and a missing file, Python policy reports
  the access exception before checking mandatory stdout, stderr or names.
  With malformed JSON, Python converts the affected lift checks to missing
  oracles and then reports truncation or raises the anonymous-case
  `KeyError`. Go policy surfaces `lift_inventory` first for both types of
  inventory failure. Go evidence preserves the name check, stdout check and
  stderr check in that order before it reaches the inventory. The failing
  evidence calls emit empty stdout.
- With another missing oracle, an unsuccessful lift testcase or a duplicate
  lift occurrence, Go still rejects failed configuration when another
  eligible lift group remains. Python can report a missing list for malformed
  JSON or an access exception for the missing file. When the only present
  lift group is unsuccessful or duplicated, both implementations keep the
  ordinary missing-oracle results without requiring inventory.
- With malformed recorded output in the only eligible group and an absent
  inventory, Python rejects the recorded output before it opens the file.
  Go loads the required configuration first. This accounts for the
  difference between a Python missing list and a Go configuration error.
- Both filters, parser-only mode, Release policy and native policy and
  evidence with no eligible lift groups completed with the file missing and
  with a FIFO in its place. The FIFO had no writer and all invocations had
  a timeout. Release policy also passed on the complete native report with
  all three eligible native lift groups. Native policy on the same report
  rejected the missing file, including when multiple lift groups needed it.

## Validation and applicability

All 34 inventory and precedence controls and 14 lazy-acquisition controls
passed. The comparison rejected two new compiled policy overlays in both
modes. One silently accepted a missing inventory and one fabricated a
missing-oracle list. Each baseline invocation produced the expected typed
error, each mutant built and completed with the declared faulty outcome,
and the exact comparator then rejected it. [Mutation results](inventory-mutations.json)

The portable [policy and qualification checks](validation.md#reproduction) were rerun
with offline Go 1.27.4 and Python 3.12.16 with Unicorn 2.1.4. For
`compare.py`, supply `--inventory-record build/inventory-equivalence.json`.
For `mutations.py`, supply `--inventory-record build/inventory-mutations.json`.
Keep both ordinary `--record` arguments directed at disposable outputs.

| Check | Local result |
| --- | --- |
| Offline Go build, dependency list, full module tests, focused vet, gofmt and focused race run | Passed. The reader's external-to-standard-library dependency list contains the command itself. |
| Parser, policy and lift fuzz regressions | Passed using 15 seconds per target and two workers. The run recorded 32,268 parser, 460,165 policy and 618,892 lift executions. |
| Frozen replay, supplemental parser and XML controls, original policy controls and A1.CPU.2 reports | Passed 53 frozen cases, 29 supplemental controls, 87 policy controls and all three retained reports. |
| Original mutation suite | All 12 comparator and 15 compiled-policy mutations rejected. |
| Four Python regression suites | All 207 passed. The qualification-evidence suite passed on a local retry outside the sandbox after the Unicorn control exited with SIGILL inside it. |
| Structural validation and applicable historical qualification | Both passed against `451cb43ea53a6bb6622287350cacacec411176dc`. |
| Qualification applicability | The recomputed record is byte-identical to the prior record against integrated main. It retains 29 selected contracts, 93 active source paths, 32 form digests and 21 shared-scalar inputs. The dynamic inventories have 20 compilation-unit paths, 21 block-recovery paths and 101 shared native differential paths. |
| Documentation and diff | Relative links, changed Python syntax and indentation, and `git diff --check` passed. |

The original equivalence, mutation and applicability records reproduced
byte for byte. The frozen replay retained the original historical producer
identities and evidence. The diff consists of shadow validation controls
and research records. Production Go, Python policy, canonical inventory,
protected baseline and associations retain their original bytes. The
follow-up activates zero qualification successors. The historical
[performance campaign](performance.md) still measures the exact production
implementation and was carried forward without a repeat campaign.

These controls use local macOS arm64, retained reports and a POSIX FIFO.
Native replacement and hosted runner qualification are outside this follow-up.
The TOOL.2d proposal identifies the caller-level checks required before any
cutover. [Applicability record](applicability.json) · [TOOL.2d proposal](cutover.md)
