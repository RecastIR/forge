# A2.REC.5 · Can Forge separate AOT coverage from indirect-call optimization?

**Yes, if every legal transfer has a compatible ahead-of-time entry.** The guest can choose the destination. The compiler may even predict it badly. What cannot be left to chance is whether the selected code can run with the state that arrives, preserve prior effects and honor the continuation. Neither frozen `qrencode` build currently clears that bar at PE entry.

## Recommendations by call shape

The counts are static CALL sites, Debug / Release, on the [same two inventories](performance.md#count-the-same-thing). The 13 reloads share one save. The 72 cell calls use one stream-helper cell per image. The 260 sites are correlated observations from one application.

| Shape | Recommendation on this evidence | What would change it |
| --- | --- | --- |
| [Debug writable cell](forge.md#debug-at-3c88), 37 / 0 | **Retain refusal under #150. Apply [#153’s approved exception](https://github.com/RecastIR/forge/blob/9d8e0d56012e747710d8d4a0a5078494d270cb84/docs/research/application-workloads/a2-rec4-independent/rec5-scope.md?plain=1#L5-L44) only to qualifying adjacent load/call pairs.** At `0x3c88`, a qualifying cell could rely on the existing 64-bit guard. A mismatch would fault before the frame changes. The exception remains unimplemented. | An inconclusive screen leaves step 3 in place. Wider equivalence requires proof that only the initial value is legal or a compatible route for every legal replacement. |
| [Release saved import](forge.md#release-at-17901), 0 / 13 | **Favor a local proof of the saved value.** A full definition in this activation and known returning effects can cut off the earlier history. A global dispatcher buys little for one `_stricmp` identity. | A path bypasses the definition, a byte can change, or a formerly provisional binding fails final validation. |
| Ordinary IAT from memory, adjacent or held register, 84 / 65 | **Retain the binder and operand proof.** Preserve slot precedence and service effects. A known name can still lack a service. | A supported use loses a stable binding despite proved ownership and register provenance. |
| Release writable memory or held register, 0 / 35, plus one separate tail JMP | **Insufficient evidence.** Capture at the actual read. Two consumers of R13 can use the same old value. A tail inherits a frame. | Show all legal values and origins, including changes after the first read and the tail's return obligations. |
| Reverse constructor list, 1 / 1 | **Keep bounded dispatch for matching walks.** Live choice among admitted bodies already works in that contract. No claim that either whole application passed. | An observed in-scope choice or continuation that this contract cannot preserve. |
| Indexed arrays, 4 / 4 | **Insufficient evidence.** Initial entries give candidates. | Prove the index and slot access, live domain and each incoming state. |
| Other register calls, 8 / 8 | **Insufficient evidence.** Separate callback storage, pointer walks and service results. | Establish the writer, service or walk contract and validate the actual consumers. |

## Broader verdict

**Separate the proof of coverage from the choice of fast path in the reasoning. Evidence is insufficient to select a new production architecture.** A short proof may solve both problems cheaply. A long, unknown memory history may make a general entry preferable. The [common test and nine outcomes](comparison.md) and [comparison on both stops](alternatives.md#apply-each-mechanism-to-the-same-two-stops) explain when each claim holds.

- **Before admission**, establish a closed execution domain, qualified code or services for every legal destination and incoming state, and matching returns, exits and faults. Account for later edges and code versions.
- **At transfer**, perform the original checked access, use the full captured guest value, validate live conditions, select a trusted entry and preserve the guest frame exactly once. A failed prediction needs another correct route. No guest word becomes a host code pointer.
- **For speed**, prefer likely cases, chain blocks or isolate functions. A specialization that is the only copy has to handle every state sent to it. In that case its assumptions are part of correctness.

The [rev.ng discovery trace](discovery.md) shows how iterative analysis can add entries. The [dispatch diagram](dispatch.md) shows why that is insufficient. An interior destination can be reachable in the root while an isolated call to it reaches LLVM `unreachable`. A tagged case can also lead to an aborting stub. An [indirect tail jump](dispatch.md#an-indirect-tail-jump) can bypass that switch. Only selected paths attempt a host unwind. A host return can also lose a guest-visible saved address. The [papers and current artifacts](literature.md) answer different questions. Neither host unwinding nor a byte-indexed table establishes Windows service or return semantics.

**Strongest objection to retaining narrow proofs.** Debug stops after only 24 positions and 23 predecessor visits at `getopt_long`. With barriers removed, the modeled work is 282/318 through `main`, 453/511 through both callers. Even perfect reuse leaves unknown aliases, effects and TLS. A closed region with general entries could sidestep that entire target-preservation problem and run a legal B. Recovering a unique function boundary for each caller could be wasted work.

The counterweight is a B at the right address specialized for the wrong caller. Even a perfect lookup can silently omit B's write. Exhaustive starts help only with suitable state, supported instructions, memory authority and exits. In Release, 13 offline identities at two bases, 13 historical provisional bindings and **zero observed finalized reloads** show the gap between identifying a service and producing usable code. Neither switch completion nor application execution follows.

I would favor broader coverage if it kept legal transfers that the narrower rules lose, met the same observation contract and fit measured build, memory, code and runtime budgets on representative inputs. The [worked estimates and measurement design](performance.md) show why this cannot be decided by table size or a published speed ratio. The [x64, AArch64 and Arm/Thumb walkthrough](guests.md) separates reusable reasoning from guest-specific state, access order and target identity.

## The Debug decision and remaining choices

The [#153 decision](forge.md#subsequent-evidence-on-153) permits waiving the prefix proof for qualifying cells. The settled graph must still show that every path to the call executes the same load. If a computed alias installs a legitimate replacement, the approved behavior is `FORGE_RT_FAULT_CONTROL` before the frame changes. Windows could call the replacement, so the two outcomes differ. No such write was observed here, and the public records cannot establish that the Debug cell qualifies.

Maintainers retain authority over the admitted histories and exceptions, the evidence trusted for closure, the unit of executable entry, the state and continuation contract, proof ownership and budgets, service and qualification requirements, and whether to fund any experiment. This research adopts none of the candidates. Windows x64 → native macOS ARM64 AOT remains the only production path. JIT and interpreter fallback are excluded.

## Memory and Resource Safety

The managed occurrence owns image and stack backing. Guest operations borrow it only through checked accesses. A saved value cannot pin storage across free, re-entry or remap. Each activation owns its protected continuation. Any replacement path must preserve addresses, validity marks, fault order and cleanup across normal, terminal and exceptional exits. [Existing checks and limitations](forge.md#what-a-new-transfer-must-preserve-downstream) cover only their admitted cases. A native jump or a saved pointer into an expired signal frame supplies no such guarantee.

This study used one ordinary research slot, read-only sources and public records. No code or lifetime changed. No prototypes, new research scripts, imported sources, dependencies, builds, private images, guest execution, sanitizers, provisioning, hosted work or native qualification. See the [plan, pins and checks](plan.md). All admission rules, limits, holds, quarantines and redistribution restrictions stand. TOOL and Darwin remain postponed. #129 and #133 remain frozen outside the build. #132 remains failed, incomplete and **UNCONFIRMED**. #112 remains suspended.

## One proposed follow-up

**Proposed Release PE-entry publication check, subject to separate approval.** [#153’s Debug checkpoint](https://github.com/RecastIR/forge/blob/9d8e0d56012e747710d8d4a0a5078494d270cb84/docs/research/application-workloads/a2-rec4-independent/rec5-scope.md?plain=1#L183-L211) remains the scoped follow-up for the exception. It expects Release to stay at `0x17901` and [excludes the saved-import work](https://github.com/RecastIR/forge/blob/9d8e0d56012e747710d8d4a0a5078494d270cb84/docs/research/application-workloads/a2-rec4-independent/rec5-scope.md?plain=1#L240-L246). This study proposes a separate test of the saved-value proof and all three guards. It requires an approved candidate, explicit image clearance and a separate allocation. Nothing has started.

At each recorded base, compare the baseline refusal at `0x17901` with one candidate attempt. Require settled revalidation of all 175 ordered table slots at `0x17478`, `0x175d2` and `0x178e9`, partition of `0x17400`, and **13/13 finalized reload calls** to ordinary slot `0x253b0` with the correct producer and continuation. Record staged, revoked and published counts separately, the first remaining refusal, work, wall time and peak memory. Distinguish publication in a partial group from whole-entry success. Stop on the first failed prerequisite, control, changed assumption or missed checkpoint, or after recording the paired result. Do not widen the rule, pursue the next refusal or execute the guest.
