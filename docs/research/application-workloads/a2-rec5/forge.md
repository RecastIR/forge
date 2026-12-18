# Where both qrencode builds stop, and what the stop asks for

[Summary](README.md) · [Criteria fixed first](protocol.md) ·
[rev.ng source trace](revng.md) · [Comparison](comparison.md) ·
[References and calculations](references.md)

RVAs are hexadecimal. **Measured** means an earlier compiler run recorded
it. **Modeled** means a script in one of the drafts derived it from the
recorded graph. **Read** means this study read it in source or a contract at
`31ee52a3`. Nothing ran for this study.

The three drafts are read-only sources:
[#151](https://github.com/RecastIR/forge/blob/521bf0f88e30a78f4af013bc8ef122d3cde7d6a5/docs/research/application-workloads/a2-rec4/README.md),
[#152](https://github.com/RecastIR/forge/blob/1269f9182dd6345993101a90b4e0402c195eb122/docs/research/application-workloads/a2-rec4-guard/README.md) and
[#153](https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/README.md).

## Debug `0x3c88`

`3c81` loads the qword at `[1c1e0, 1c1e8)` into RAX and `3c88` calls
through RAX. The cell is writable `.data` with one DIR64 relocation and the
initial value `1aa50`, a recorded function entry.

### The stop

The [writable-cell contract](../../../program-architecture.md#writable-local-pointer-cells)
has four steps. Steps 1 and 2 pass. The refusal is step 3, the proof that
the eight bytes still hold their initial value at every execution of the
load.

| | Finding | Kind |
| --- | --- | --- |
| Where | The backward walk from `3c81` reaches the returning guest call at `42a3` in `main`, the call to `getopt_long`. | Measured |
| How far | 24 positions and 23 edges, against limits of 256 and 256. | Measured, reproduced by both models |
| Why | [`Prefix::interference`](../../../../compiler/src/lift/local_call.cpp#L66-L74) asks [`preservesImage`](../../../../compiler/src/lift/call_inputs.h#L36-L42) for every call it crosses. Only a returning import with a declared read-only effect answers yes, and a guest callee is never one. #153 finds the declaration on `atoi` and `_stricmp` alone. | Read |
| Error | `LIFT_UNSUPPORTED_CONTROL_FLOW`, "unproved returning call effects". Recovery published `atoi` at `3c5d` and declined `3c88`. | Measured |

The stop is at the call *to* `getopt_long`. The walk never entered it.

### Measured stop versus modeled cost

Only the first row below is a compiler observation. The rest is what the
same walk would meet with each earlier obstacle removed.

| Obstacle, in the order the walk meets it | Figure | Kind |
| --- | --- | --- |
| Unproved effects of the call at `42a3` | 24 positions, 23 edges | Measured |
| Position and edge budgets inside settled `main` | 282 and 318 against 256 and 256 | Modeled, calibrated |
| The same through `__tmainCRTStartup` and `mainCRTStartup` | 453 and 511 | Modeled |
| [Pre-entry TLS callbacks](../../../../compiler/src/lift/local_call.cpp#L148-L151): two per image, rejected at the PE entry whenever any exist | — | Read and modeled |
| Stores through computed pointers that must be shown not to alias the cell | 317 at this site, 317 to 729 across the 37 Debug sites | Modeled |

Removing one obstacle exposes the next. All 37 Debug uses of the cell fail
the same way in the model. Only `3c88` has a measured refusal.

### Reconciling #151 and #153

The two drafts agree on every fact they both examined.

| Point | #151 | #153 | Reconciled |
| --- | --- | --- | --- |
| Census | 134 Debug, 126 Release | The same | Agree |
| Measured stop | `42a3`, 24 / 23 | The same | Agree |
| Sites over the 256 cap | 18 of 37 | All 37 | Different scope. #151 stops each walk at its function boundary. #153 follows every caller to the PE entry, as [production does](../../../../compiler/src/lift/local_call.cpp#L142-L157). With #151's scope #153 reproduces 18 of 37 exactly. |
| Does sharing proofs help? | No precision gain; 302 of 1,263 visits saved | No precision gain | Agree |
| Is a live check with a fault a policy change? | Yes | Yes | Agree |
| Verdict | Retain the per-site proof | Revise: admit the initial target under the live check | **Disagree** |

The disagreement is not about evidence. #151 holds that a check cannot
stand in for a preservation proof without a maintainer decision and stops
there. #153 holds that the preservation proof is the requirement that does
not scale and asks for that decision. Both name the same decision.

### #153's guard against a legitimate replacement

#153 proposes, for a cell that passes steps 1 and 2 and that no decoded
instruction stores to or takes the address of: admit the relocated initial
target without step 3, keep the existing full-width comparison before the
frame changes, and raise a control fault for any other value.

The guard is sound in one direction only. Every execution that continues
past it took the admitted target, so no wrong body runs and every fact the
caller derived from that edge holds. It establishes nothing about the other
direction. Suppose the program legitimately stores the entry of another
function B into the cell:

* **Original program:** the call reaches B.
* **Today:** no program is produced.
* **Under the guard:** the translation runs up to the call, with every
  earlier effect committed, then raises `FORGE_RT_FAULT_CONTROL` before the
  return slot is written or RSP changes.

That is a legal call lost to a new fault. #153 says so and #151's
[counterexample](https://github.com/RecastIR/forge/blob/521bf0f88e30a78f4af013bc8ef122d3cde7d6a5/docs/research/application-workloads/a2-rec4/comparison.md#would-finite-dispatch-remove-the-need-for-preservation)
shows it. The structural condition does not exclude it. A store through a
pointer computed elsewhere can still reach the cell. The condition only
makes the initial value a well-founded guess.

In the terms of the [protocol](protocol.md#fact-classes), the guard takes a
class-O fact, the identity of the target, and uses it as the whole coverage
set. Coverage of every *other* legal destination is not attempted. The live
comparison is class T and already exists.

**What a maintainer would authorize by accepting it:**

1. A control fault becomes an accepted outcome for a value recovery did not
   prove impossible at a scalar function-pointer cell. The
   [cell contract](../../../program-architecture.md#writable-local-pointer-cells)
   says today that this check "cannot supply missing recovery evidence".
   The [recovery architecture](../../block-oriented-code-recovery.md#52-when-a-partial-graph-is-valid)
   "adds no dispatcher, interpreter, JIT, speculation or trap-based
   substitute for a missing destination".
2. A program that Windows runs to completion may stop mid-run with its
   earlier output already written. Before, it did not build.
3. For this shape, step 3 stops gating admission. That removes the
   preservation proof, the refusal of independent or unknown callers, the
   refusal at pre-entry TLS callbacks and both 256 budgets.
4. Nothing else changes: import precedence, candidate validation, the
   checked load, the comparison before frame mutation, fault order and the
   protected return all stay.

It does not authorize a dispatcher, a second target or any Release operand
form. Those need their own rules under either answer.

**After this section was written,** #153's branch gained a commit that
reports a yes to this question and scopes an implementation. Its table of
what a yes waives and keeps agrees with points 3 and 4. It adds two
things this section lacks: the condition should be a function of the image
alone, not of what discovery has decoded so far, and step 4 keeps the test
that no edge reaches the call around its load. This study does not rely on
the reported answer.
[What that commit says](references.md#work-that-appeared-during-the-study)

## Release `0x17901` and the twelve later reloads

`174d1` loads the `_stricmp` import slot `253b0` into RAX. `174d8` saves RAX
to `[rsp+38h]`. `174dd` calls it. Each of thirteen later sites reloads
`[rsp+38h]` and calls RAX. The first is `178fc → 17901`.

### The stop

[`Discovery::registerTarget`](../../../../compiler/src/lift/cfg.cpp#L416-L464)
looks for a producer of the call register: a same-block LEA, a guarded
pointer chain, a [reaching RIP-relative slot](../../../../compiler/src/lift/guarded_call.cpp#L135-L176)
or a table shape. The producer at `178fc` reads RSP-relative memory. No rule
at this pin recognizes that, so recovery cannot ask the question. The
measured result is `LIFT_UNSUPPORTED_CONTROL_FLOW` at `17901` after `174dd`
bound normally. *(Measured, per #151.)*

### Why a full definition makes the proof local

#152 explains the contrast with Debug. The save at `174d8` writes all eight
bytes of the slot inside the current activation, so nothing that happened
before it matters. What remains is small and structural:

* one reaching definition on every recorded path, with no path from the
  function entry that misses it;
* a slot in the current frame, with RSP restored on each return;
* only `_stricmp` crossed between save and reload, and `_stricmp` has a
  declared [returning effect](../../../runtime-architecture.md#returning-service-effects)
  that cannot write the slot;
* the ordinary import binding and a live comparison with the
  loader-published address.

The Debug cell is never redefined, so its proof owes everything since
process start. The Release slot is redefined once, so its proof owes six to
ninety-three positions.

### Three counts that must not be merged

| Count | What it is | Source |
| --- | --- | --- |
| **13 conditional offline identities** | All thirteen reloads name `msvcrt.dll!_stricmp` at both recorded bases, *if* the managed entry and checked return contracts hold and the three switch guards in `main` are accepted. | #152, offline |
| **13 provisional bindings** | The frozen experiment on [#129](https://github.com/RecastIR/forge/pull/129) staged all thirteen, then stopped at the jump `175d2` before final guard validation and partition. | Measured on a frozen branch |
| **0 finalized reloads** | No compiler run has published one. The current branch stops at the first. | Measured |

### Obligations that are not the call question

| Obligation | Evidence | Owner |
| --- | --- | --- |
| Switch recovery in `main` | Three computed jumps. `17478` is the documented held-base form. The byte guard at `175b9` and the image-memory guard at `178c8` match no [documented form](../../../program-architecture.md#bounded-indirect-branches). Until they do, nothing in `main` can publish. | Recovery, [#133](https://github.com/RecastIR/forge/pull/133) frozen, #152 |
| Startup | The stack probe at `c929 → d490` in Debug: no unwind record for the helper, and a read-modify-write of uninitialized stack. | MEM.4, MEM.3 |
| TLS | Two callbacks per image. Their dispatch is a separate contract. | Runtime, recovery |
| Services | 30 names outside the catalogue at 160 Debug and 155 Release sites, led by `memset`, `fputc`, `fputs` and `realloc`. | Runtime catalogue |

Every row stays open under every candidate in the
[comparison](comparison.md). They decide whether the application runs.
They do not decide how a call target is justified.

## What each stop asks for

| Site | Fact demanded today | Class today | Already checked at the transfer |
| --- | --- | --- | --- |
| Debug `3c88` | The cell holds `1aa50` on every path from process start | E, identity | Full-width equality with the admitted target, before the frame changes |
| Release `17901` | The slot holds the `_stricmp` address on every path from the save | E, identity | The same comparison against the loader-published slot value, for register import calls |

Both stops are identity proofs. Neither is a coverage proof: recovery never
asks whether some *other* translated entry could correctly take the call.

## What call lowering assumes downstream

[`lowerCall`](../../../../compiler/src/lift/lift.cpp#L815-L894) is where
target identity is consumed. Each assumption below would need an answer
before any call could be dispatched on a live value.

| # | Assumption | Where | What a live-dispatched call would need |
| --- | --- | --- | --- |
| 1 | The target is one native body, called directly through [`callBody`](../../../../compiler/src/lift/execution_context.cpp#L54-L67). | L863–L866 | A checked map from guest address to body. Bodies in a group share one native signature, apart from an optional hidden origin operand. |
| 2 | A table site already dispatches on the live value: a switch over full 64-bit guest addresses whose default is a control fault, then a second switch whose default is unreachable. | [L764–L813](../../../../compiler/src/lift/lift.cpp#L764-L813) | Nothing new for a finite per-site set. This is a per-site dispatcher with 1,024 entries per list at most. |
| 3 | The live target is compared **before** the return slot is written. | L825–L841 | The same order. |
| 4 | The caller saves and rechecks the non-volatile registers the callee is known to modify. | L853, L859, L882 | The union over all possible targets, or all eight. |
| 5 | Whether the continuation exists depends on the callee's `mayReturn`. | L800–L810, L868 | A continuation at every such site, and a terminal path as well. |
| 6 | Which registers and flags are defined after the call comes from the callee's summary. A table call takes the [intersection over its targets](../../../../compiler/src/lift/call_flow.cpp#L56-L83). | L883–L886 | The weakest summary of any possible target. Reads the caller can prove defined today may become unprovable. |
| 7 | The return is the other half of the call: the caller's own activation checks RSP, the stored address and the slot's protection. | [`pushReturn` and `popReturn`](../../../../compiler/src/lift/memory.cpp#L236-L270), L841, L881 | Unchanged. It does not depend on which body ran. |
| 8 | A callee knows all its callers. The cell proof and the [frame-store proof](../../../program-architecture.md#frame-stores-during-recovery) reject an "independent or unknown caller". | [L142–L146](../../../../compiler/src/lift/local_call.cpp#L142-L146) | Any function that can be reached through a lookup has an unknown caller. Every proof that enumerates callers would be refused for it, or would need an entry contract that does not depend on callers. |

Rows 4 to 6 and 8 are class-O facts that lowering and recovery consume as
if they were class E. Rows 2, 3 and 7 are class-T mechanisms that already
exist and do not depend on identity. That split is the subject of the
[comparison](comparison.md).
