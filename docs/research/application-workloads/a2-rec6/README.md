# A2.REC.6 · Guest-selected calls with ahead-of-time code

**Yes, conditionally.** The guest can choose the address at runtime.
The translator needs enough code for **every legal choice in its
actual incoming state**. It must preserve the original access, faults,
call effects and eventual continuation. It can prove that obligation
locally or cover a larger domain with general entries. A guarded miss
that stops a valid guest call fails this test.

**Keep all four sites refused.** Release has a plausible narrower proof
using the slot index and a sealed mapping. Debug needs a separate proof
of what can be written. Neither writable scalar blocker moves. These
are research conclusions. No new application edge, executable support,
qualification or architectural decision follows.

[Plan recorded before evaluation](plan.md) · [Evidence by instruction](evidence.md) ·
[Architectural alternatives and costs](alternatives.md) · [Writable cells](cells.md) ·
[Checks and offline replay](replay.md)

## Decisions by site

Addresses are hexadecimal guest RVAs. “First missing” refers to the
proof for this site. A compiler can stop earlier in the program.

| Site and verdict | First missing premise | Strongest challenge |
|---|---|---|
| Release `7e96` · conditional eight-way mapping | Close every arrival to the memory CALL and prove the actual R15 base and 64-bit RSI in 0–7 across **both** latches. Stability also requires a sealed post-loader image. | A late edge can enter after the checks without adding a single reachable instruction. An incoming 9 passes the inequality backedge. Even 8 starts a different object. |
| Debug `b824 → b838` · insufficient evidence for an eight-way live set | Establish the lower bound and survival of the frame counter before the MOV. Even with that bound, no complete writer or replacement invariant covers the writable slots. | A negative dword passes the signed upper check. Index 8 names real Micro QR code with the same entry label but a different EAX result. An in-range slot could also acquire a legal ninth address. |
| Debug `3c81 → 3c88` · unchanged | The local proof lacks a returning image effect for `getopt_long` at `42a3`. No other proof bounds the live contents of `1c1e0`. | A returning writer can change A to B before the MOV. Substitution calls A. Checking only A faults instead of running B. |
| Release `1749c` · unchanged on the later recovery path | The actual memory operand `18170` has no validated IAT identity. Extending the register-only local rule would still lack prefix, callback and replacement evidence. | A valid replacement before the CALL defeats the initial singleton. Binding the outer call to the nested import even loses the original wrapper’s 96-byte adjustment. |

The counterexamples challenge **inferences**. No record demonstrates
an actual out-of-range iteration or out-of-set store in qrencode.
At the [pinned baseline][baseline] the earlier Release stop is `17901`.
The [later checkpoint][checkpoint] reached `1749c`. It revalidated
13 saved calls at each base and published zero. The
[observer correction][correction] adds no newer application result.

## What changed during the investigation

* **Reachability.** Cutting both users of each array and their
  continuations still leaves a survey path to each primary CALL.
  None of the sixteen leaf entries then has a survey path. This
  avoids using a table to justify its own targets. Unresolved transfers
  keep the whole-program proof open.
* **Contents.** [32 projections](slots.tsv) cover eight ordered
  qwords in each build at `0x140000000` and `0x143210000`.
  The committed inventory preserves their order. The secondary ledger
  shares that source. Relocations alone cannot recover the raw values.
  The [neighboring entry](evidence.md) made address-based disambiguation
  essential.
* **State and exits.** [Sixteen leaf audits](entries.tsv) cover 858
  listed instructions and 17 RETs. Under successful, noninterfering
  memory accesses they require ECX, RDX, R8 and RSP, and no incoming
  arithmetic flag. They produce a count in EAX. A partial-write
  control showed why proving that EAX was defined did not prove the
  count reached the continuation.
* **Timing.** In [matched traces](events.tsv) an intervening swap
  changes a memory CALL. A register CALL still uses the earlier sample.
  Moving validation to that load can also hide an intervening fault.
* **Order.** [403,200 schedules](orders.tsv) agree after reducing
  supplied facts. Freezing the first result can be wrong in 35,280
  of 40,320 orders. This leaves the actual discovery of all predecessors
  and returns as a separate obligation.

## Recommendation

Prioritize a proof of the **sealed Release mapping**. With eight
distinct initial entries a fixed mapping and a site set both need
eight compatible body edges. The former can use one index selection
and one full-value comparison while retaining the checked read.
The latter can follow legal swaps but still requires a closed set.
A wider, general AOT directory is attractive only if it can establish
a closed code domain at acceptable cost. The [comparison](alternatives.md)
includes refusal, write tracking, block coverage, work counts, and a
link-register guest. No performance winner has been measured.

Keep recovery, checked execution and optimization separate. Reconsider
the mapping if any legal alias changes a slot. Reconsider the wider
directory if it supplies compatible entries more cheaply or covers
choices a site proof cannot. Neither a new mismatch policy nor a
general registry is required to investigate the narrower question.

## One next experiment · proposed only

Can an offline proof **derive** the Release two-latch index invariant
from a small synthetic graph? Today's loop calculation assumes the
required preservation. Give the graph a sealed eight-slot array, a
zero seed, two increment paths and a helper between the second
increment and comparison. In the paired negative, add one late path
in the caller that sets RSI to 9 before that comparison. Keep the
table and eight bodies identical. Require a witness for each premise
that does not depend on admitting the call itself.

At both bases, present the helper path first and last. Require **four
positive proofs and four refusals** in eight trials. Each positive
must derive exactly 0–7 at the read. Each negative must identify
the out-of-range arrival before the read. Require identical
settled evidence under both orders, zero stale continuations, and
at most 16 full target checks per trial (one pass plus one recheck).
A correctness miss rejects the approach. Exceeding the work threshold
withdraws the cost recommendation. These are experimental thresholds.
This experiment has **not started**.

## Memory and Resource Safety

The guest owns its frame, buffers and pointer values. The callee
borrows the source and scratch destination. The caller retains the
two allocations, frees the first on second-allocation failure or
normal completion, and returns the second on success. A 32-bit size
product can wrap. The [access and stack analysis](evidence.md)
does not certify buffer capacity, alias freedom or every guest exit.
Runtime core owns mappings and backs checked guest accesses. No
native function pointer comes from guest data.

The [offline observer](replay.md) reads pinned text into owned memory.
Synthetic mutations affect copies or a single disposable observation.
No private image, guest, Forge build, Mac allocation, hosted job or
qualification was used. Existing holds, freezes and component
boundaries remain in place. Adoption, implementation, live validation
and any change to the permitted mismatch behavior remain undecided.

[baseline]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/qrencode-argv/README.md#L180-L196
[checkpoint]: https://github.com/RecastIR/forge/blob/2884f0da361943aca0b51c1004eddfbb39d00ee7/docs/research/application-workloads/a2-rec5-release/README.md#L1-L9
[correction]: https://github.com/RecastIR/forge/blob/554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761/docs/research/application-workloads/a2-rec5-release/README.md#L14-L29
