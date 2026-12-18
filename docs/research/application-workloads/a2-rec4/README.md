# A2.REC.4 · Indirect calls at application scale

**Retain the per-site decision for Debug writable cells.** At `0x3c88` even
a larger modeled walk stops at `getopt_long`. Reusing every repeated visit in the
37-site model could save only 302 of 1,263 visits. No available summary closes
the set of possible values, and pre-entry TLS independently prevents admission.

**Revise the evidence accepted for Release stack reloads.** Keep a per-site
query and let it ask which ordinary import was saved to these eight
bytes in this activation. A single rule explains `0x17901` and all twelve
successors. The [frozen experiment][f1] reached 13 provisional bindings and
**zero** finalized reloads. The current branch still stops at the first one.

**Insufficient evidence for application-wide scalability.** Keep recovery in
charge of admission, with shared graph and frame facts and conservative
revalidation. A cache cannot create a missing memory fact. The strongest
reason to share more is the long Release chain. It pays on an already settled
graph, a stage the compiler never reached for that caller. These are correlated
sites in two builds of one application, with no execution or qualification gain.

[Pre-measurement criteria](protocol.md) · [Application evidence](application.md) ·
[Comparison and counterexamples](comparison.md) · [Replay and checks](replay.md) ·
[All 260 sites](census.tsv)

## What changes the decision?

| Shape | Decision and strongest objection | Reversal condition |
| --- | --- | --- |
| Adjacent writable producer, Debug | **Retain.** Settled prefixes overlap heavily and 18/37 exceed a local limit structurally. The actual refusal is semantic. Sharing currently saves little on the paths that can be inspected. | Reconsider a shared effect analysis if it proves preservation or a complete set on the real prefix and another site without downstream facts, or cuts charged repeated work at least in half through revalidation. TLS still needs independent evidence. |
| Memory and held-register uses of the same kind of cell, Release | **Insufficient evidence.** 35 uses make a wider producer rule attractive. The current adjacency rule covers neither form. The load time, intervening register state and return effects differ. | Show the exact checked value and every origin on an observed path, including a later caller and the two uses of R13. A repeated initial RVA alone is weak evidence. |
| Stack-saved ordinary IAT slot, Release | **Revise the proof domain.** A different body, an inherited frame or one additional predecessor can invalidate every apparent success. Even the observed 13 share one save. | Withdraw the recommendation if a supported path can change a byte without detection, or the bounded rule cannot retain a provisional binding through graph closure. Require final observations before claiming application progress beyond staging. |
| Direct, adjacent or held import producers | **Retain** the ordinary binder and reaching-register proof. The inventory misses some known identities. | Revisit on a measured missed binding with stable slot ownership and proved unclobbered inputs. |
| Recognized bounded tables and guarded chains | **Retain** their specific admission and live checks. They already allow useful finite dispatch. | Reuse the dispatcher more widely only with independently closed membership and compatible continuation and fault semantics. |
| Other indexed calls and residual registers | **Insufficient evidence.** Initial table entries and suggestive data flow give candidates. | A complete domain and an observed caller could justify another bounded rule. |

## What blocks application progress?

**Debug 3c88 · Open.** The target is persistent mutable state. A proof can forget the
meaning of an option once it proves a write interval. Even permutation
correctness is unnecessary for one disjoint store. But later pointers come
from earlier writes. Their ownership, bounds, sentinel, aliases and successful
return paths still matter unless a coarser invariant protects all relevant
future reads. The [range experiment](application.md#can-recovery-ignore-the-parser)
shows the difference. A growing list of parser-specific lemmas makes a poor
compiler interface. No symbol exemption, new CRT service or increased cap
is justified by this evidence.

**Release 17901 · Open.** A full definition after the parser cuts off
earlier *contents* as a dependency. A checked frame, stable service and
unique reaching definition suffice locally, independent of the option,
the strings and the comparison result. Reuse that distinction. The current
[frame analysis](../a2-rec3/frame-stores.md) concerns storage. It cannot by
itself identify a saved value. The alternative has real implementation cost.
The historical extension relative to `827e96d7` changed seven lift files
(+718/−67) and five test files (+837/−6). Its [deferred frame work][cost]
also shows why eagerly analyzing every function would be a poor default.

**Scaling · Unverified.** Shared and fresh proofs gave the same answers.
On a fixed Release graph, retaining a single preceding answer reduced
visits from 2,626 to 394 through revalidation. Growing the graph during
discovery reduced the saving to 2,626 → 1,510. In a [longer synthetic
chain](comparison.md#when-a-longer-chain-runs-out-of-proof-budget)
even a warm cache refused demand 37. Preserving evidence limits matters
more than reducing lookup cost. A production rollout is premature.

This is a research recommendation on [#150](https://github.com/RecastIR/forge/pull/150)
over [#149](https://github.com/RecastIR/forge/pull/149). No adoption, rebasing,
integration or change to Windows x64 → native macOS ARM64 AOT follows.
The [accepted REC decisions](../../block-oriented-code-recovery.md#10-decision-recommendations-d1d11)
stand. A maintainer would need to authorize any production extension,
qualification or thaw separately. Treating an unproved target as a new
guest control fault changes policy and needs an explicit decision as well.

## Memory and Resource Safety

Recovery owns decoded steps and per-attempt facts. A proof can borrow them
only through that revision. Never carry references through partition or
retry. Runtime mappings, allocation identity, checked accesses, marks and
protected returns keep their current owners. [Controls and limits](replay.md#memory-and-resource-safety)
cover the offline models, including same-address reuse. No production memory
path was exercised. TOOL and Darwin remain postponed, #129 and #133 frozen
outside the build, #132 failed, incomplete and **UNCONFIRMED**, #112 suspended.
All holds, quarantines, evidence, resource claims and redistribution restrictions stand.

## One next assignment

**Test the remaining Release memory guard at `0x178e9` offline.** On the
public inventories, prove or refute that the checked dword comparison at
`0x178c8` and reload at `0x178d5` observe the same value on every admitted
arrival. Preserve both reads and their faults. Challenge the argument with
a changed value, an independent entry and a bypass of the unsigned guard.
At both recorded bases require all 14 ordered entries and 12 destinations
to agree with the [independent table record][tables]. Feed only justified
edges into the predecessor audit for **all 13** saved calls, including the
other two switch inventories. Report how many identities survive and the
first missing premise. Stop at that count or the first unresolved guard,
origin, effect or budget. A static inventory cannot establish publication.
This isolates an open condition for completing the caller without assuming
which diagnostic comes next or repeating the frozen saved-call development.

[f1]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/application.md
[cost]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/README.md#f1--defer-the-existing-depth-calculation
[tables]: https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/application.md#separate-memory-guard
