# A2.REC.6c · Release inputs to `Mask_mask`

**No. The committed records do not establish the contract at `0x35cd`
for all six transfers to `0x3160`.** They establish a useful conditional
result. With an intact QR input, the specified helper effects, matching
image constants and valid distinct allocations, the caller supplies
`ECX = 17 + 4v` for `1 ≤ v ≤ 40`, `RDX` pointing to a live initialized
frame of `ECX²` bytes, and `R8D` in 0–3. The inner CALL would return to
the loaded base plus `0x35d2`. Each of these claims has a specific
dependency. The records alone leave every entry open.

[Plan](plan.md) · [Six entries and conversion](inputs.md) ·
[Memory and call boundary](memory.md) · [Reproduction and review](replay.md)

This is [the experiment proposed in A2.REC.6b][proposal], pinned to
`d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a`. Analysis ends at the call.
It establishes neither an application arrival there nor a guest failure.
[The previous loop proof][previous] stays conditional. No application
edge, writable-cell recovery, lowering or architecture change follows.

## Where the proof stops

| Question | Strongest result | What still matters |
|---|---|---|
| Who supplies the input? | [Five calls and one tail jump](entries.tsv). All test zero mode on the input they pass. | Two sites construct only Micro QR inputs. Preserving their mode excludes those routes. A borrowed pointer, a list iteration and a fresh allocation carry different obligations. |
| Can version zero get through? | The regular conversion forces 1–40 on success if the input and relevant effects are intact. It may change the version. | Its entry can observe a different mode if preservation is lost. Validity is needed before `0x31ff`, well before the frame allocator's range check. |
| Does the saved version survive? | [Both loads](loads.tsv) at `0x338a` and `0x34be` have the same fixed writer at `0x3239`. All 35 stack loads have a unique conditional byte origin. | Unknown aliasing and call effects remain. The current guest-return address analysis clears saved stack facts. |
| Is the frame live? | [Four necessary frees](frees.tsv) consume the data, parity, blocks and raw object under the ownership model. No direct frame free reaches the call. | A successful allocation, preserved identity, in-bounds filling and the absence of hidden releases still need evidence. |
| Is the level valid? | The early unsigned check and the final load both address the level of the same saved input under preservation. | `0x35c9` reads memory again. One late change suffices to lose the guarantee. |

There is also a concrete service dependency. In [all 160 source cases](bounds.tsv)
the first block has data and parity. Its successful
encoding needs `memset` and one of two `memmove` calls. Both names are
absent from the [pinned service catalogue][catalogue]. This remains an
obstacle even after granting ordinary library semantics for the guest
proof. Skipping blocks gives a shorter route through the recorded graph
that contradicts the positive block counts.

## Acceptance results

| [Trial](trials.tsv) | Runs | Conditional facts lost | [Joins missing a demanded fact](joins.tsv) per run |
|---|---:|---|---:|
| Baseline | 12 | None under the stated premises | 0 of 12 |
| Remove the version spill | 12 | Version link, matching width and initialized extent | 12 of 12 |
| Withhold frame lifetime | 12 | Lifetime and initialized readable extent | 2 of 12 |
| Withhold final level preservation on the remainder path | 12 | Level | 2 of 12 |

All 24 forward/reverse pairs agreed at **every one of 240 retained
instructions** and matched full recomputation. All 36 withdrawals
removed their intended support. Zero stale consumers, zero admissions,
zero additional indexed-body passes. All 12 baseline joins in each run
still depend on outside premises. The controls test facts downstream
of a hypothetical checked arrival even for the two conditionally
excluded sites. They give no credit for an infeasible path.

## Decision and tradeoffs

**Correctness and fidelity.** Keep the proof open. A range check at
the final call can detect some bad arguments. It cannot recover the
value used for earlier reads, establish an object's generation or
justify discarding a valid guest path. Preserve original reads, faults,
nonreturns, aliasing, return identity and cleanup order. No change to
the holds at Debug `0x3c88` or Release `0x1749c`. A writable destination
still needs its own all-writer and current-value proof.

**Compilation and performance.** Across the 48 four-stage trials the
[worklist](work.tsv) took 35,412 instruction transfers. A fresh
opposite-order sweep check took 458,808 transfers. These are different
schedules and include deliberately redundant validation. They cannot
predict compiler speed or runtime overhead. Reusable range and effect
summaries would have to keep their input, allocation and dependency
identities. A full recomputation is a useful check on invalidation.
No dispatch strategy was benchmarked or selected.

**Guest ISAs.** The portable question is which bytes a guest operation
reads or writes, under which object lifetime, and which return state
survives every predecessor. A guest decoder and ABI must supply register
widths, address arithmetic, endianness, clobbers, call linkage and fault
order. The Win64 home area, zero extension of a 32-bit GPR write,
PE import slots and a pushed return address belong to this example.
A link-register guest would need its own saved-link and spill proof.

## One next experiment

Separately scope a proof of the `0x31d3` return for the ordinary fresh
byte-input arm at `0x3b60`. Start with the four source pairs whose padded
bit length fits the initial 128-byte buffer. For both discovery orders
require the same justified footprint or named gap for the live input,
its saved pointer, converted version, level and returned data extent.
Withhold list separation, the length bound and the temporary-free
identity separately. Require 8 baselines, 24 sensitive withdrawals,
zero stale consumers and zero indexed-body passes. Count visits and
refuse any unproved pair. This experiment has not started.

[proposal]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/docs/research/application-workloads/a2-rec6b/README.md#L78-L87
[previous]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/docs/research/application-workloads/a2-rec6b/proof.md#L10-L28
[catalogue]: https://github.com/RecastIR/forge/blob/d7812d50d7c17a3d1a06a29ee74541c19ffa5f5a/runtime/include/forge/service_signature.h#L639-L689
