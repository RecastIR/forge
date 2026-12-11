# A1.CPU.2 — first authorized ordinary qualification

## Approval and producer boundary

On 2026-12-11 the maintainer replied “Authorize” to the request for exact head
`b1727110d5531178461a11d79794548353d808b9`, nineteen observation successors, ten
new observation objects, and opening a dedicated draft PR for one ordinary run.
The [original inventory](contract-transitions.json) is retained unchanged, including
its historical pre-approval wording. Its SHA-256 is
`98299c4208429b5acbf2bb29b2986679624a53b11ab2c64dc6ecdb4591907253`.
This authorization did not permit dedicated experiments, automatic retries, merge
or A1.2 application work.

Preflight found main at `699f6fab47661722377cbd0d5a6c012d49cde258`, ahead of the
inspected `d180526b10b5eab2ec470d9bc9688802b03aa2af` by TOOL.2a research-only
changes to fifteen files. No approved observation source binding intersected
those files. Structural review passed against actual main. Draft A1.EXEC.1 #106
was open at `f99c25856272e3e671cdc9081b89f7aa3ea9916a`; no workflow was active
or queued. Its working changes were not copied or merged.

Draft [PR #107](https://github.com/RecastIR/forge/pull/107) was opened with the
exact authorized head and actual main. It triggered
[Forge CI run 48811927002](https://github.com/RecastIR/forge/actions/runs/48811927002),
attempt 1. GitHub's branch head is the approved commit; the checkout/receipt
producer is test merge `319ea9974a5feb46f14c8810a38c6c0ffb0b45b2`, tree
`81f31eb0d21e153a01bfc4b918c5309400aa4a94`. Its production, fixture, observer,
workflow and contract sources match the approved head exactly; only the independent
TOOL.2a research files differ. Initial implementation remains
`5e3f94165321bb267db0ddc40a7d5255fa4d47a5`, with complete local producer
`7336b608ecf380e25927df6e848c988c56692109`.

## Observed failure and proposed correction

The Linux quality job failed in the managed dependency regression inventory:
`test_active_successors_cover_dependencies_without_rewriting_prior_versions`
still asserted five active managed contracts instead of the five original plus
five new instruction families. This is a real failed mandatory gate, not an
instruction success or an infrastructure waiver. The remaining jobs continued
on the same authorized producer; no rerun or replacement candidate was dispatched.
The macOS preset job also failed: Release and Xcode builds passed, but lint
refused the missing `tests/unit/memory_operands.cpp` analysis-owner entry before
performing analysis. Neither failure is waived.

Dev CTest completed 85/86 tests, including the new memory operand tests, checked
memory, stack/image, integer and IMUL regressions, and all 257 compilation-summary
controls (22.93 seconds within the unchanged 30-second watchdog). The single
failure was `entry_lifecycle_evidence`: a synthetic producer ZIP acquired different
filesystem timestamps across two reconstructions of the same identity. This
unchanged fixture bug was reproduced locally with a deterministic clock control
and corrected without weakening archive validation. The failed CTest stage
correctly withheld `producer.json`; subsequent CPU baseline/O2 observations and
their deliberate-failure control recorded unavailable target setup. Those are
not successful target observations, even though independent Unicorn and Windows
reference capture continued.

The [locally validated follow-up](followup.md) corrects two test files: the exact
managed-contract inventory and legacy reference selection, and the expanded
reference-caller target-group inventory. It preserves all original assertions,
reference failure isolation and historical records. All fourteen command groups
in the quality association stage pass locally after correction. The missing unit
is registered as `platform-sensitive`; all 156 first-party ownership entries and
its Darwin analysis inclusion validate locally. No production,
instruction fixture, reference implementation, process owner, workflow, expected instruction
result, watchdog, runner or resource budget changes.

Because both test files are conservative source bindings, the follow-up proposes
[ten immutable managed successors](followup-transitions.json), retaining all 343
previous objects. The original authorized transition inventory is not rewritten.
These successors and any additional ordinary allocation need explicit maintainer
review. Native observations from the first producer are not silently rebound to
them. The additional timestamp correction affects only a synthetic test builder;
the analysis manifest and that builder have no instruction observation binding.

## Final first-attempt result

The run completed **failed**. GitHub cancelled Sanitize after 29 min 20 s queued,
without a runner or any steps: “The job was not acquired by Runner of type hosted
even after multiple attempts.” Its annotations explicitly identify macOS ARM64
capacity constraints. No cancellation or retry was requested by this task.

The final regression gate correctly failed. Its ordinary report records all
nineteen required claims as `unknown`, including the five new instruction claims
and previously qualified IMUL/ordinary claims, because the required Dev tested
producer receipt is absent. Its managed report records that missing receipt and
no evaluated forms. Sanitize evidence is also absent. Historical qualification
records remain intact; no historical result is transferred to the changed source.

Successful independent observations remain useful within their scope:

- All 99 Debug and 99 Release Windows fixtures built. The ten exact new fixture
  PEs match the linked-byte inventory. Both native Windows x64 and Wine match all
  **5,720** new scalar projections, with complete streams, zero exit status and
  settled process ownership.
- Dev's raw managed owner completed all **206** baseline/O2 observations,
  including **130** new-form observations. All matched, with the independent
  memory reference reported passed. The missing tested-producer receipt prevents
  these raw facts from becoming CPU-D9 qualification evidence.
- Dev's new operand/proof and observation tests passed, alongside integer, IMUL,
  stack/image and checked-memory regressions. Release, Xcode Debug and Xcode
  Release build/CTest stages passed. Full native lint did not run past the missing
  ownership entry; Sanitize execution did not occur.

[The retained owner summary](evidence/hosted-run.json) preserves every selected
claim, failed/missing owner status, exact tested producer and artifact digest.
No application qualification or A1.2 execution claim follows from these results.

## Resources and retention

Exactly **one ordinary run, attempt 1**, was used. There were no dedicated
experiments, automatic retries or additional native allocations. Three macOS jobs
were requested; two acquired runners. Dev used 25 min 12 s and presets/quality
21 min 56 s, totaling **47 min 8 s** of acquired macOS job elapsed time. The
unassigned Sanitize queue interval is excluded. Workflow elapsed time was
33 min 13 s; all assigned jobs together account for 63 min 2 s. Overlapping elapsed
intervals are not CPU time or billed minutes. Peak RSS and monetary cost were not
measured. Existing watchdogs, lift budgets, selections and runner policy remain.

`evidence/hosted-receipts.tar.xz` retains the complete extracted contents of all
28 downloaded artifacts, fifteen executed-job logs, run/job/check metadata,
approval/preflight records, source equivalence, failed and corrected local checks,
and the read-only collection scripts. Every downloaded ZIP matched GitHub's size
and SHA-256 digest before extraction. A file-level manifest and adjacent archive
checksum bind the retained contents. The cancelled unassigned job has no log;
its raw check annotations explain the missing execution. Earlier local receipts
and the original approved transition inventory are unchanged.

## Memory and Resource Safety

The instruction implementation and checked-memory owners are unchanged by this
follow-up. Dev's managed captures preserve primary fault outcomes and retirement
as separate facts; all new effects and fault controls matched their owner
expectations. Windows capture retains Job/process and pipe settlement records.
No guard trap recovery or post-fault register observation was introduced.
The archive correction changes only synthetic ZIP metadata and retains temporary
directory ownership, strict identity admission and immutable historical archives.
No Sanitize claim can be made from the unassigned job.

## Publication and remaining authorization

Local correction commits are `b4fe5d7dd43c49ff3ce40533cc040014244ef20e`
(test inventories and ten managed successors) and
`617634ed6cfe74433b3f05ec23661dcac71be663` (analysis ownership and deterministic synthetic archive).
The publication uses `[skip ci]` to preserve the one-run authorization boundary.
The exact published head is recorded in PR #107 and the completion report; it is
not relabeled as the producer of first-attempt observations.

Final preflight still found main at `699f6fab47661722377cbd0d5a6c012d49cde258`.
A1.EXEC.1 draft #106 had advanced to `3262d39155f6dcc07a891208b17e96f4198bf7a6`
with ordinary run `48811671507` active. No shared working changes were copied.
Its metadata shows creation at 15:16:36 UTC, 78 seconds before this run's
15:17:54 UTC creation. The initial empty-run preflight did not prevent this race:
the workflows overlapped. The requested cross-task serialization was therefore
not established. This is retained as a coordination limitation, not a serialized
allocation claim; runner-capacity exhaustion is not attributed to a particular
competing job without evidence.
Any authorized next allocation must wait for that task's native allocation to
finish, recheck main, and reconcile/revalidate if its changes merge first.

The five instruction claims, previous required claims and proposed ten managed
successors still need a successful ordinary qualification on a reviewed current
candidate. A second run requires explicit maintainer authorization of the pushed
correction and [exact successor inventory](followup-transitions.json). Since the
publication skips CI, the authorized trigger would be a content-identical commit.
PR #107 remains draft and unmerged. A1.EXEC.1 retains workspace/backing/invocation/
readback ownership; application qualification and A1.2 remain outside this task.
