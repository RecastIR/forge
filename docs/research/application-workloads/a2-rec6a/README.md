# A2.REC.6a · A sealed eight-way call with two loop paths

**The proof succeeds in the bounded synthetic model.** Starting with
zero, both paths derive precisely 0–7 at the read. The helper preserves
the index and table base for a reason we can check in its own frame.
A late predecessor invalidates the proof even after all eight choices
have returned. Losing the helper’s store location also forces refusal,
for a different reason.

**Forge support remains open.** The pinned compiler recognizes other
table walks. This experiment establishes a possible analysis for the
specified closed graph. It cannot establish the graph or helper
contracts of the application. No application call, production code,
qualification, policy or architectural decision changes.

[Prior proposal](https://github.com/RecastIR/forge/blob/3cab1da3877ce75a62a54ecd8612e1040a0c1454/docs/research/application-workloads/a2-rec6/README.md#L84-L103) · [Recorded plan](plan.md) ·
[Proof and limits](proof.md) · [Replay and review](replay.md) ·
[Complete results](expected.txt)

## Results

Each cell is a separate cold trial. First and last refer to revealing
the helper arm before or after the direct arm. The caller’s extra
predecessor always arrives **after both ordinary arms have settled**.

| Input | `0x140000000` first | Same base last | `0x143210000` first | Same base last |
|---|---|---|---|---|
| Ordinary | Proved 0–7 | Proved 0–7 | Proved 0–7 | Proved 0–7 |
| Late assignment of 9 | Refused at 9 | Refused at 9 | Refused at 9 | Refused at 9 |
| Separate missing-helper control | Unknown RSI | Unknown RSI | Unknown RSI | Unknown RSI |

The original eight trials yield **four proofs and four concrete
refusals**. The four additional trials all refuse for insufficient
evidence. The model attempted no invalid slot read. No stale return
was used or published. No continuation survived any refusal.

At each base the two orders agree on the complete settled state graph,
selected addresses, results, exits, refusal evidence and retained
continuations. They also agree across bases after translating guest VAs
back to offsets. The two orders take different amounts of work.

| Per trial | Ordinary | Late assignment | Missing evidence |
|---|---:|---:|---:|
| Final states / transitions | 82 / 89 | 93 / 107 | 66 / 65 |
| State visits, helper first / last | 148 / 132 | 241 / 225 | 73 / 116 |
| Indexed body inspections, model + independent check | 8 + 8 | 8 + 8 | 8 + 8 |
| Direct helper inspections, separately | 2 | 2 | 2 |
| Retained indexed / helper return states | 8 / 8 | 0 / 0 | 0 / 0 |

## Why the verdict changes

The second path increments RSI **before** calling the helper. The
comparison after the helper asks whether RSI differs from eight.
It admits nine. The smallest counterexample needs only one valid
call, to the target in slot zero.

```text
seed 0 → slot 0 → return → copy arm → increment to 1
       → helper restores 1 → new caller path sets 9
       → 9 differs from 8 → stop before the read at table + 72
```

This is a failed translation proof. No guest fault is inferred.
The [independent tree of paths](reference.js) finds 256 complete
score histories **and** 255 prefixes that would reach the bad read.
Keeping just the successful history would hide the problem.

The extra control changes no instruction. The helper saves RSI at
`[S−24,S−16)`, where S is the caller’s stack pointer. Its eight-byte
store normally ends exactly at `S−24`. Without that precise location,
the possible write spans the saved index. R15 and the return slot
are still known. The direct path still demonstrates all eight choices.
That does not establish safety on the other path.

## Judgment

* **Correctness.** Justify individual transitions from the seed and
  independent body facts. Keep tentative returns revocable until
  all predecessors are accounted for. Freezing the first local verdict
  would misclassify all four late trials and the two controls where the
  helper arrives last.
* **Cost.** The experiment meets the 16-check threshold exactly,
  including the independent pass. It has no room for another full
  indexed-body check. Rebuilding the graph avoids repeated body
  analysis only because those summaries have fixed, caller-independent
  preconditions. Graph visits and helper work still count.
* **Other ISAs.** The relation between incoming state, selected code
  and a valid return is reusable. The [guest boundary](proof.md)
  changes for a link-register guest. No second ISA was tested.

The result supports retaining the sealed mapping as a research
candidate. It supplies no basis for adopting a dispatcher or extending
the conclusion to writable Debug slots or either scalar cell.

## Memory and Resource Safety

The fixture owns frozen code, storage and frame evidence. A trial
owns the checked summaries. Each graph revision owns its temporary
returns and their consumers. On revision or refusal the model first
drops the dependents, then releases the returns. Its independent
event monitor detected deliberate violations of that order.

All checks used one isolated offline workspace with synthetic data.
No private image, Mac allocation, Forge build, guest execution or
hosted job was used. All prior holds and freezes stand. The
[replay record](replay.md) covers bounds, checks and remaining limitations.
