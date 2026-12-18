# A2.REC.6b · Release `Mask_mask` at `0x7e96`

**The eight-way index proof transfers to the recorded loop on successful,
preserving returns. The committed evidence does not establish that contract
for every guest arrival.** Keep the application edge unadmitted.

The guest could choose among eight ahead-of-time bodies in that restricted
domain. Starting at the listed seed, a visit to the call has full RSI
in 0–7 and R15 equal to the loaded base plus `0x1c320`. Any traversal
that completes the loop visits the eight slots in order, regardless of
which scores improve. A fault or a nonreturn can shorten that sequence.
There is no observation here that the application reaches the first visit.

[Plan](plan.md) · [Local proof](proof.md) · [Arrival and compiler evidence](closure.md) ·
[Reproduction and critical review](replay.md) · [All trials](trials.tsv)

## What changed from the synthetic result

[The earlier experiment][previous] supplied a closed graph and synthetic
bodies. This study uses the committed Release listing, linked map, PE
reports, build receipts, source and Forge contracts at
`1e8854cc04bb43bbf8135111134e9787d9ce0c73`. No input or verdict from
the separate recovery drafts is needed.

| Question | Finding | Limit |
|---|---|---|
| Which qword and target? | [Eight ordered entries at two bases](slots.tsv). Both users agree. The read is before the return push. | The survey projects initial contents. A live mapping needs loader, alias, permission and code stability. |
| What does each leaf consume? | [Eight local audits](frames.tsv) cover 364 instructions and nine returns. The calls supply width, source, destination and stack. | The actual pointers still need live extents. Argument bits cannot establish them. |
| Can either latch lose RSI or R15? | Under the checked-return contract, both carry the values on success. A separate ordinary-return argument bounds the actual saved slots for [all 40 QR widths](widths.tsv). | The second argument needs incoming object and width facts. The first cannot establish that the corresponding guest operations succeed. |
| Can the copy path be ignored? | **No.** The largest conservative score bound is 2,676,166. The initial best is 2,147,483,647. For the stated QR inputs the first completed scoring step takes the copy arm. | The all-direct history from the looser model disappears. With copy preservation missing there is then no complete history. |
| Are all entries known? | The [recorded graph](graph.tsv) reaches the first call with both mask sites cut. The only listed external caller of `Mask_mask` is `0x35cd`. | The [shortest route](route.txt) takes an inconsistent branch. The survey assumes returns and omits destinations. No exhaustive incoming-state certificate follows. |

The first gap for an unrestricted claim is **who may enter, and with what
state**. Even granting a normal entry, the last level load, the width
read, the lifetime of the source frame and the actual loaded image still
need justification. The source and receipts narrow these obligations
substantially. The [caller analysis](closure.md) identifies the exact
instructions. No out-of-range application execution was found.

## Decision

**Correctness.** Preserve the original guest memory access, full-width
destination, arguments, return VA, status and fault ordering. A target
membership check alone accepts a wrong in-set destination. A guard that
stops on a valid guest path cannot establish fidelity. The pinned
recognizer also expects a different predecessor at this CALL, and two
later arithmetic instructions lack a lowering in the reviewed source.
These are source findings. No compiler outcome was measured.

**Compilation and execution cost.** The fixed analysis uses eight
definition/frame audits and eight independent pixel-loop checks, exactly
the prior 16-inspection ceiling even if charged afresh to each trial.
Four other guest functions, a caller, service review and graph work
remain. The late case takes up to 1,101 instruction-state visits.
The count says nothing about native speed. Share a summary only when
its premises survive the new input. Revoke all dependent continuations
otherwise.

**Guest ISAs.** The proof obligation is a relation between an incoming
state, one guest read, the selected entry and a valid continuation.
A guest with a link register may split the load and branch, retain a
sampled value across a store, and save its link in another frame.
Recompute widths, scaling, addressing, return identity, clobbers and
exception behavior there. Neither Win64 shadow space nor RSI is a
portable invariant. No second ISA was tested.

**Recommendation.** Keep the sealed case as a research candidate. A
finite dispatch could share one return check when the input and effect
proofs hold. Static unrolling would still owe the real memory, scoring
and copy effects. The scalar writable cells at Debug `0x3c88` and
Release `0x1749c` still need their own reaching-value and
noninterference arguments. This work resolves neither. It confers no
authority to freeze a writable slot, substitute an interpreter or adopt
an architecture.

## One next experiment

Separately scoped, try to derive the input contract at `0x35cd` on the
committed caller graph. Track version, width, allocation identity, free
sites and the reloaded level across the six listed entries to
`0x3160`. Compare forward and reverse predecessor discovery. Require
the same complete obligations or the same named missing premise at
both orders for each entry. Withhold each of the version spill,
source lifetime and level preservation in turn. Require all 36 negative
runs (6 × 2 × 3) to withhold the affected fact, zero stale uses and no
additional indexed-body passes. Report visits and unresolved joins.
Stop if the input cannot be justified. This experiment has not started.

## Memory and Resource Safety

The observer reads pinned text and named receipt members in memory.
Each graph revision owns its tentative returns. All four evidence-only
trials and every negative trial retained zero. No invalid table read
was modeled. The [review](replay.md) explains the limits of those
checks. No private inputs, Mac allocation, Forge build, guest execution,
hosted job, production change, qualification or adoption. Existing
holds and freezes remain in force. Leave this draft unmerged.

[previous]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/research/application-workloads/a2-rec6a/README.md
