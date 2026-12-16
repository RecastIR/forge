# TOOL.R7-Q5a · Independent receipt verification

**Private offline research for independent review.** The verifier
reconstructs the work before opening a submission. It checks who owed
each observation, what was actually retained, and where the evidence
stops. Production owners, workflows, limits and gates are unchanged.

[Q5a.2](applicability.md) separates completion order from permission to
launch. After the Dev console watchdog the [failed witness](evidence/watchdog.json)
still accounts for 730 obligations. All 72 dependent rows report
non-launch, including 39 Release and eight negative commands. Its
evidence is complete and its semantic result remains failed. The original
contradictory archive is now a separate [regression](evidence/controls.jsonl).

[Q5a.1](corrections.md) addressed the independent review of
[the original draft](https://github.com/RecastIR/forge/commit/bf649a99745becc64e1d773bcfe7d8e3ccbe6ad5).
It corrects inherited command directories, requires agreement through
the enclosing command's retirement and restores every simulated jump-table
entry. Use the revised [evidence](evidence/README.md) for re-review.

## Start with the omission

Read [the raw before and after witness](evidence/omission.json).
`dev/native_executable#1057` is one of the 60 required saved-import
successes on the [parent](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/tests/integration/test_executable.py).
It is the `qualified repeated` mode at `0x143210000`, optimized IR,
exit 42. Its working directory is `/build/dev/tests` and the executable
lives in the temporary workspace. Remove just that observation from
the plan, execution, manifest and XML. Repair the dependency links,
command positions, parent slices, counts, lengths and hashes. The
producer still says `passed` with 38,731 occurrences. The verifier
expects 38,732 and
reports `plan.missing` for exactly that ID.

Compare this controlled omission with [the historical stop](history.md).
The 25 completed console methods form a prefix. Three timeouts and
CTest exit 8 remain failures. Descendant settlement is **UNCONFIRMED**.
An internally consistent account of that failure earns no permission
to clear a claim.

## Review path

| Question | Evidence or implementation |
| --- | --- |
| How do I reproduce this? | [Commands and limits](replay.md) · [Evidence and checksums](evidence/README.md) |
| Which work was due? | [Baseline, roles and rules](contract.md) · [Source map](sources.json) · [Coverage by owner](coverage.md) |
| What changed during self-review? | [Companion calls](supplement.md) · [Lift sites](lift-detail.md) · [Process detail](process-detail.md) · [Delivery checks](delivery.md) · [Dependencies](precedence.md) · [Pilot control](pilot-detail.md) |
| How did the independent findings change the reader? | [Directory and status rules](corrections.md) · [Correction ledger](corrections.json) · [Reconstruction](corrections.py) |
| What must happen when native verification fails? | [Stage conditions](applicability.md) · [Frozen dispositions](applicability.json) · [Reader decisions](stage_conditions.py) |
| How are receipts admitted? | [Wire contract](wire.md) · [Entry point](verify.py) · [Reconciliation](reader.py) · [Owner checks](owners.py) |
| Where do I check the challenges? | [Focused tests](test_q5a.py) · [Twin campaign](campaign.py) · [All rejection records](evidence/controls.jsonl) |
| What survives from the earlier generations? | [Provenance](historical.json) · [Historical verification](historical.py) · [Results and gaps](history.md) |
| What could a later reviewer use? | [Q5b input status](handoff.md) · [Design decisions and self-review](review.md) |

The [Q3 receipt contract](../tool-r7-q3/evidence.md),
[authority map](../tool-r7-q3/authorities.md),
[integration ledger](../tool-r7-q3/integration.md),
[Q2a.1 retention](../tool-r7-q2a1/README.md) and
[responsibility matrix](../tool-r7/transition.md#native-qualification-amendment)
remain controlling. The proposed definitions and format still need
owner review. No new workload, resource claim, host capacity, release,
execution, integration or qualification is authorized. No Q5b work
or native qualification has begun.
