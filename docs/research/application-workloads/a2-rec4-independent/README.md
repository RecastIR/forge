# A2.REC.4, independent study · Can indirect-call recovery scale?

**The per-site mechanism is not what fails. One requirement placed on it
is.** To admit a call through a writable pointer cell, recovery must prove
that nothing the program ran earlier could have written the cell. On
qrencode each such proof still owes 317 to 729 stores through computed
pointers, the count grows with the program, and no use of the cell has
been admitted. Forge's table contracts accept less: they admit the initial
contents, compare the live value and fault on anything else. Whether one
never-stored, never-address-taken cell may be treated the same way is a
policy question. This study recommends putting it to the maintainers and
decides nothing.

**Answered on 2026-12-18: yes.** The maintainer asked for the follow-up
to be scoped. [Scope of A2.REC.5](rec5-scope.md) Nothing is implemented.

[Application evidence](application.md) · [Strategy comparison](comparison.md) ·
[Criteria fixed before measurement](protocol.md) · [Replay and checks](replay.md)

This is a research recommendation on
[#150](https://github.com/RecastIR/forge/pull/150) at `31ee52a3`. Nothing
in the compiler, runtime, tests or policy changed. No guest ran. *Measured*
means an earlier compiler run recorded it. *Modelled* means a script here
derived it from the recorded graph.

## Decision by call shape

| Call shape | Debug / Release sites | Decision |
| --- | ---: | --- |
| Import slot: called from memory, an adjacent load or a held register | 84 / 65 | **Retain** |
| Stack slot holding a saved import, reloaded before each call | 0 / 13 | **Retain** the per-site strategy. No rule exists at this pin. |
| Writable local cell, adjacent load then register call | 37 / 0 | **Revise**, conditional on the maintainer decision below. The answer was yes. |
| The same cell called from memory, held in a register or tail-jumped through | 0 / 36 | **Revise** on the same condition. These forms have no rule yet. |
| Constructor list walked from memory | 1 / 1 | **Retain** |
| Pointer table read by index | 4 / 4 | **Insufficient evidence**. The index bounds were not examined. |
| Walks through a cursor or second pointer, a mutable callback cell, a service result | 8 / 8 | **Insufficient evidence**. Classified only. |

Two architecture-wide alternatives were compared as well. **Shared static
proofs: not recommended.** **An image-wide target set: insufficient
evidence.** [Objections and reversal conditions for every row](#the-other-verdicts)

## Writable local cells: revise

One cell carries all 73 rows: MinGW's `__imp___acrt_iob_func`.

**What the proof costs.**

* *Measured.* `3c88` is refused at `42a3` for unproved call effects, 24
  positions into the walk.
* *Modelled, calibrated at that site only.* The other 36 Debug sites are
  refused by the same walk. With budgets lifted, every one needs 452 to
  1,016 positions against a limit of 256 and reaches a PE entry preceded
  by two TLS callbacks. The 36 Release uses have no applicable rule.
* *Modelled.* Each Debug site owes 317 to 729 distinct stores through
  computed pointers or of unknown extent. The count follows prefix size
  (rank correlation 0.94). Three earlier studies went into one callee
  with four of them. The next callee in the same loop has 293.

**What the image says about the cell.** [Table](cells.tsv)

* It passes the contract's validation: private writable data, one exact
  relocation, initial value a recorded function entry.
* No store with a statically known destination overlaps it.
* No instruction forms its address. Every reference is a load or a call.
* No relocated cell with a recorded value points at it. The archive does
  not record 42 Debug and 41 Release relocated values. The compiler can
  read them.
* No operand starts within 63 bytes below it, and no instruction carries
  its RVA or preferred address as a literal.
* The ledger decodes the whole code section except its last 40 bytes,
  which hold the constructor list.

So only a store through a pointer that was computed from something else
can change it. The whole-prefix proof exists to exclude that.

**What the live check does.** The emitted call already compares the full
64-bit value with the admitted target before the frame changes. That check
alone decides safety: a translated call cannot continue at a wrong body.
The proof adds completeness: it shows the check never fires. The table
contracts ship without that second guarantee. In the
[control model](comparison.md#controls), an unsound proof with the check
kept faulted in 8,164 cases and was never wrong. The same proof without
the check was wrong in all 8,164.

**Strongest objections.**

1. *Accepted policy may already answer no.* The recovery architecture
   says it "adds no dispatcher, interpreter, JIT, speculation or
   trap-based substitute for a missing destination".
   [REC-08](../../architecture-integration/int1b/capability-matrix.md#rec-08)
   excludes "computed function-pointer targets" and recommends to "prove
   finite targets". The cell contract itself says the check "cannot supply
   missing recovery evidence", in a document that also holds the table
   contracts. The distinction looks deliberate.
2. *The criteria cannot tell a good checked guess from a bad one.* Any
   target passes the safety test once it is checked. The case for this
   target rests on the structural facts above and on policy. The checked
   site-local set was added to the comparison after the criteria were
   fixed. [Departure 2](protocol.md#departures-recorded-after-measurement)
3. *A legitimate rewrite would fault in the middle of a run.* Today such
   a program does not build. Neither image contains one: the one cell
   that is rewritten, `stUserMathErr`, has no relocation and a visible
   store, and fails validation.

**What would reverse it.** The maintainers decline. Or a wider census
finds validated, never-stored cells that programs rewrite through
pointers. Or a general effect analysis discharges the pointer stores at
`3c88` and at one unrelated site without naming the program. Or an
implementation lets a wrong body run.

## Stack reloads of a saved import: retain the per-site strategy

*Decisive evidence.* [Table](reloads.tsv) One full-width save reaches all
13 reloads on every recorded path, and no path from the function entry
reaches a reload without it. Reload *k* crosses 6 + 7(*k* − 1) positions,
no store, no stack-pointer write, and only `_stricmp` calls. The proof is
local to the activation because the slot is redefined there. Sharing or a
target set would add nothing.

*Strongest objection.* The argument holds on the recorded graph of
`main`, which has three computed jumps. Each recorded edge list has one
entry per value its guard admits, and each guard reaches its jump along
one path. [Table](switches.tsv) So the graph is complete if the guards
are accepted. Two of them, a byte compare at `175b9` and a compare of
image memory at `178c8`, match no documented switch form, so nothing in
`main` can publish yet. That is a missing rule, not an unknown about the
program. The frozen experiment staged 13 bindings and published none,
according to [#151](https://github.com/RecastIR/forge/pull/151).

*What would reverse it.* A path on which another store reaches a reload,
an unrecorded edge into the chain, or a rule that cannot keep its binding
through graph closure.

No rule exists at this pin, so the current design admits nothing here.
"Retain" refers to the strategy. [Departure 7](protocol.md#departures-recorded-after-measurement)

## The other verdicts

| Verdict | Decisive evidence | Strongest objection | Reversed by |
| --- | --- | --- | --- |
| Imports: retain | The loader publishes each address. No prefix is consulted. 149 of 149 candidates known. | Held-register and saved forms still need per-call effect declarations. | An import call whose slot the program rewrites |
| Constructor list: retain | A documented walk with checked slots covers it. | Not re-measured here. | A refusal at `c4a0` or `8710` |
| Indexed tables: insufficient | All eight initial targets are recorded. No documented rule covers an indexed call. | Completeness depends on an index bound this study did not examine. | A bound proof, or its absence, at `b165` |
| Cursor walks, callback cell, service results: insufficient | The census derives no candidate. Three of the four walks resemble documented forms. | "Not examined" is weaker than "cannot be separated". | Running those sites against the existing rules |
| Shared static proofs: not recommended | Same premises as the per-site proof, so the same verdict in every case. Reuse pays only at heavy overlap. | A summary of a guest callee is new precision over today's walk, which refuses every guest call. That gain was not modelled. | A summary mechanism that discharges `color_set` without naming it |
| Image-wide target set: insufficient | No site needs one. It needs a dispatcher. | It is the only studied strategy that runs a legitimately rewritten cell. | A census with real mutable function pointers |

## Decision required from the maintainers

> For a writable local pointer cell that passes steps 1 and 2 of its
> contract, and that no decoded instruction stores to or takes the address
> of, may recovery admit the relocated initial target without the step 3
> prefix proof, keeping the full-width live comparison before the frame
> changes and a control fault for any other value?

A yes would, for that shape only:

* stop using step 3 as an admission gate. That removes the preservation
  proof, the refusal of independent or unknown callers, the refusal at
  pre-entry TLS callbacks and the 256-position and 256-edge budgets;
* leave step 4 nothing to revalidate, so these sites no longer consume
  lost-proof replays. The limit of eight is unchanged for other shapes;
* accept a control fault as the outcome for a value recovery did not
  prove impossible, against the two policy sentences quoted above;
* keep import precedence, candidate validation, checked loads, the
  comparison before frame mutation, fault order and protected returns.

A separate question is whether to add the three Release operand forms.
They need new rules under either answer.

It changes guest-visible behaviour only where the live cell differs from
its initial value: today no program is produced, and after a yes the
program runs until that call and faults.

**Answer.** Yes, given by the maintainer in the working session on
2026-12-18 to a short form of this question. It is not yet recorded on a
pull request. Scoping corrected the second point above: step 4 still has
to confirm on the settled graph that no edge reaches the call around its
load. [Scope](rec5-scope.md#what-was-approved)

## What a yes would buy

[Counts by stage](comparison.md#application-progress) No edge has been
published and no guest has run under any strategy. After 32 of 37 Debug
cell calls, the next call is the guest's own `fprintf`. Behind it lie 49
functions and 31 call sites of services outside the catalogue. The first
refusal would probably move there. That is an inference. The stack probe
at `c929` and the TLS callbacks stay open as well.
[What still blocks the application](application.md#what-still-blocks-the-application)

## How far two builds carry

They are one program from one toolchain. They establish that a single
linker idiom can carry more than a quarter of an application's indirect
calls, and what a preservation proof costs on a real prefix. They say
nothing about C++ virtual dispatch, other runtimes or how often cells are
rewritten. The conclusion about the requirement rests on the structure of
the proof, not on a count of applications.

## One follow-up

**A2.REC.5 · Admit load-only cells on a checked target, then measure it
once on Debug.** [Full scope](rec5-scope.md)

The answer was yes. On a draft branch, admit the adjacent-load form for
cells that meet the condition. Keep steps 1 and 2 and the live check. Run
the walk as a diagnostic in the observer only. Add no service, operand
form or limit.

* **Checkpoint.** The existing Debug observer records the edge
  `3c88 → 1aa50` after settle and partition, and reports a first refusal
  that is not the cell proof. Release is expected to stop at `17901`
  unchanged. Record both.
* **Stop** at the first of: the image scan finds a reference that fails
  the cell; a fixture for a [named control](named-controls.tsv) fails;
  the edge does not survive publication on the first attempt; the new
  first refusal is recorded. Do not pursue that refusal in the same
  assignment.

Had the answer been no, `3c88` would have been recorded as refused by
policy, with no further prefix lemmas commissioned for it.

## Memory and Resource Safety

**Ownership.** The scripts read one committed archive after checking its
digest and size, bound each member at 3 MB, and write only to standard
output. They touch no guest memory, private binary or runtime mapping.

**Access checks.** The control model orders each translated call as
checked load, comparison, frame change, transfer. It detects a frame
change before the check, a 32-bit comparison and a missing comparison.
These follow from how the model is built. They restate the contract and
do not test the compiler. Under the proposed contract the cell stays
guest-owned writable memory read through checked guest memory, the
admitted target belongs to the call-site record as it does for tables,
and the return slot keeps its current protection.

**Resource limits.** One slot, serial. Every observer ran under a
30-second cap. The slowest takes about five seconds. Peak traced memory
in the sweep stayed under 300 KiB. No solver ran.

**Coverage and limits.** 296,037 enumerated cases that reduce to 17 live
values at the call, 17 named controls, five broken variants and one
degraded variant, two calibration figures, and a byte-for-byte replay in
two Python modes. Import precedence, protected returns and facts that
depend on the edge under review are not modelled. No production memory
path was exercised and no sanitizer ran.

TOOL and the Darwin campaign stay postponed.
[#129](https://github.com/RecastIR/forge/pull/129) and
[#133](https://github.com/RecastIR/forge/pull/133) stay frozen outside the
build. [#132](https://github.com/RecastIR/forge/pull/132) stays failed,
incomplete and **UNCONFIRMED**.
[#112](https://github.com/RecastIR/forge/pull/112) stays suspended. All
holds, quarantines, evidence, resource claims and redistribution
restrictions stand. Windows x64 to native macOS ARM64 AOT remains the sole
production path.
