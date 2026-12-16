# TOOL.R7-Q3b-V.0 · Darwin ARM64 qualification readiness

**Blocked for allocation.** The offline campaign is reproducible. The
six-hundred-second preparation phase cannot reserve even the five existing
BUILD windows. [Allocation decision and inventory request](allocation.md)
· [Unapproved manifest](allocation.json) · [Offline verification](verification.md)

The [accepted private scope](../tool-r7-q3b1/decisions.md#maintainer-acceptance)
stands. This package contributes zero live observations. It grants no
host access, workflow, reservation or operational authority.

## What to review

1. [Frozen inputs](inputs.sha256), [case table](cases.tsv), [expected observations](expect.tsv),
   [vectors](vectors.json) and [contract](oracle.json) precede the comparison code.
   [Freeze notes](freeze.md) explain table joins, status and transport.
2. [Bindings](bindings.py) stage the immutable subject. [Driver](driver.py)
   expands the recorded command sequence and applies the stop rules.
   [Fixture source](fixture.py) and [CTest entry](fixture_ctest.py) are passive.
   [Witness plan](observers.md) separates control substitutions from the
   future native proof and describes the private Go overlays.
3. [Reader](reader.py) reconstructs events against the frozen expectations
   and [scripted outside observations](observer.py).
   [Controls](controls.py) require the intended rejection for every mutation.
   [Evidence](evidence/bundle/verdict.json) binds the retained inputs and outputs.
4. [Verification](verification.md) records the allowlisted entry point,
   resource measurements, deterministic repeat, development failures,
   exclusions and review status. Verify the published package from this
   directory with `shasum -a 256 -c SHA256SUMS`.

## Schedule

| Phase | Scheduled executions | Adapter invocations | Extra work inside that count |
| --- | ---: | ---: | --- |
| Shared | 24 | 32 | Four S01 construction controls per pass |
| BUILD | 17 | 27 | C04 F1, paired disagreements, intermediate samples, first at wait, interrupted wait, membership and failed capture |
| Private CTest | 20 | 28 | T02 full and selected, T03 and T04 listing plus execution, two T09 companions |
| Total | 61 | 87 | No repetition replaced |

The [expanded ledger](evidence/bundle/schedule.json) has 117 platform rows
including 22 Make owners and eight nested writers, plus 22 preparation
descriptors including nested commands. A row may be a refused attempt.
There were zero real dispatches. C13 repeated closure and C17 receipt
checks make no additional launch. The two T09 refusals each have a
separate companion. T09.1 crosses cutoff inside Start. T09.2 observes
zero at cutoff after a pending sample. Both are scripted. The private
phase reserves 420 of 600 seconds including these companions. Setup,
observation and containment still require independent bounds.

Only the exact proposed subject can be reviewed. No changes to tools,
workflows, historical evidence, qualification gates or the producer input
closures are part of V.0. Independent TOOL and BUILD reviews are pending.
