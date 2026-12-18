# What the four instructions can establish

[Verdicts](README.md) · [Inputs and replay](replay.md) · [Architecture and costs](alternatives.md)

Numbers in instruction traces are hex RVAs. Ranges exclude the end.
The build labels refer to the **guest** builds. The two bases are
`0x140000000` and `0x143210000`. No PE or translated program was opened.

## Identify each slot and its owner

The [inventory][inventory] and [table description][tables] locate the
objects. The latter gives counts and encodings. In the
[committed archive][archive], `analysis/{Debug,Release}/inventory.tsv`
preserves ordered target RVAs. Its [producer][producer] read little-endian
qwords and subtracted the preferred base. Both users of each array agree
in order, as does the [secondary ledger][ledger]. Those readings share
one underlying projection. Neither symbols nor relocations recover missing
pointer bytes independently.

[All 32 slot observations](slots.tsv) give the two projected VAs of
each field and its initial pointee. Each field is aligned and fully
file-backed. For position `i` the slot RVA is `table + 8i`. An exact
DIR64 covers that field and no other fixup intersects it. At base `B`
the initial VA is `preferred + recorded RVA + (B − preferred)`. For
example Release slot 7 at `1c358` maps to file offset `1ab58`. At the
second base that is a read at `14322c358` initially yielding `1432178b0`.
The arithmetic projects initialization only. Live loads and compiler
admission remain separate questions.

| Observation | Release | Debug |
|---|---|---|
| `mask.c.obj` contribution and access | `.rdata [1c320,1c360)` R | `.data [1c040,1c080)` RW |
| File offsets | `[1ab20,1ab60)` | `[1a840,1a880)` |
| Slot 0 through 7, in order | `7550 75b0 7630 76a0 7710 7790 7820 78b0` | `aa89 ab2d abcc ac93 ad64 ae34 af19 afff` |
| First foreign byte, at index 8 | `1c360` starts `finder.0` in `mqrspec.c.obj` | `1c080` starts `mmask.c.obj` and holds the first Micro QR target `be81` in the initial projection |
| Recorded caller range | `[7e10,7f4a)` | `[b78a,b904)` |
| Other indexed user | `7dd0` in `Mask_makeMask` | `b165` in `Mask_makeMask` |

**Cross-checks.** The two `build/*-1/qr.map` files identify object
contributions. `symbols.txt` contains two `maskMakers` and duplicate
`Mask_mask0` through `3` labels per build. Resolve by address. Only
Debug has names on these eight `analyze.out` records. The ordered slots
lead to distinct recorded starts in immutable RX code. Compare
`inspect.out`, `analyze.out`, `gnu-image.txt` and `llvm-image.txt` for
ranges, final exception record, unwind address, version, flags and
operations. The Release map puts the object's `.pdata` contribution
at `1e4c8`. The first final record is at `1e4b0`. Using the contribution
as the final position would skip two entries.

The [entry ledger](entries.tsv) records every interval and its evidence
lines. The checks cover the full recorded instruction interval, exact
DIR64 lists (98 Release, 99 Debug), listed directories, IAT, TLS index
and overlapping records. The listed bodies, final records and version-1
unwind extents have no overlapping fixup, IAT or TLS index write. No
other nonzero directory besides import, exception, relocation, TLS and
IAT appears. This reconstructs the recorded profile. It cannot rerun
PE validation, establish all loader behavior, or turn `liftable` into
instruction qualification.

## Can the guest get there?

[Graph counts and arrivals](graphs.tsv) reproduce the [survey][survey]
from entry, two initializers and two TLS callbacks per image. All
52,795 candidate flags agree. The survey takes both conditional arms,
follows recorded initial targets and grants call fallthrough. It leaves
34 / 18 unknown transfers in the listings and 27 / 11 in its candidate
set (Release / Debug). In particular `8fa3,12c2f` and `cd33,169bf`
are unresolved jumps outside that set. Absence from it proves no
unreachability.

Cut **both** indexed calls through each object, including their
continuations. The survey still reaches `7e96` and `b838` from
`35cd` and `51f7` respectively, and none of the eight targets in
either build. `Mask_makeMask` is still a candidate in Debug via
`521c`. Its Release site is outside both surveys. Thus the primary
sites have independent structural paths under the other survey
assumptions. Their target paths remain hypotheses. No input or observed
execution is inferred.

The only listed external explicit arrival into each primary caller
is the direct CALL at its start. Each body has two listed external
target references, both to its entry. These are initial table edges.
The explicit arrival list in [graphs.tsv](graphs.tsv) also shows the
intra-caller branches. Sequential fallthrough and each possible
return are additional predecessors. Neither graph can exclude an
unobserved jump into an existing row.

## Bound the read before dispatch

### Release at `7e96`

1. `35c3–35cd` supplies source R14, width R13D and a third argument.
   The caller saves the width in EBP and the source in R14. Both
   allocation failures bypass the loop. `7e66` clears all RSI bits by
   writing ESI. `7e6e` forms R15 from RIP. `7e75` jumps to `7e8e`
   without an initial comparison.
2. `7e8e/7e91/7e94` form R8 = RDI (first allocation), RDX = R14,
   ECX = EBP. `7e96` reads one qword at `R15 + 8 × RSI` and calls
   that value. All address arithmetic here is 64-bit.
3. After a return, `7ef6` can branch to `7e80`. That arm increments
   RSI, compares with 8 at `7e84` and exits on equality. The copy arm
   increments at `7f08` **before** `memcpy` at `7f0c`. Its compare
   at `7f11` branches back on inequality at `7f15`. Both arms need
   RSI and R15 preserved across calls. A successful path from zero
   increments once and leaves on 8. An incoming 9 would pass a
   not-equal test. An edge straight to `7e8e` can skip both tests.

### Debug at `b838`

1. `51de–51f7` selects the automatic-mask path and supplies width,
   source and level. On two successful allocations `b7fd` stores a
   zero dword at `[rbp−4]`. `b804` jumps to `b8e4`. A signed
   compare against 7 and `jle` at `b8e8` admit the body at `b809`.
2. `b810` loads the dword into EAX. `b813` sign-extends EAX into
   RAX. `b815` scales by eight, `b81d` forms the base from RIP, and
   `b824` reads one qword into R9. Three frame reads at
   `b828/b82c/b830` prepare the destination, source and width.
   `b833/b836` finish R8 and ECX. No listed instruction rewrites R9
   before `call r9`. A clobber of any part of R9 or an entry after
   the MOV would invalidate this reasoning.
3. `b8bf` and the `memcpy` return at `b8e0` converge on the one
   dword increment. Zero plus unit increments proves the lower bound
   only if the frame and counter survive **all** intervening effects.
   A restored RBP alone says nothing about the dword. A write of
   `ffffffff` passes the signed upper test and selects `1c038`.

[The loop model](trace.cjs) explores both score outcomes from initialization
to exit, assuming successful calls preserve the required state. Forward
and reverse successor orders give 373 / 557 distinct (PC, index) states
and exactly 0–7 at both loads and calls. This counts neither dynamic trips
nor compiler work. At each site a proof needs the *actual* base and
effective address, a nonwrapping 64-byte extent, an aligned offset
`0 ≤ offset ≤ 56` and an ordinary checked eight-byte read. No
post-load check repairs an unjustified read. A mapped neighboring
object illustrates why a fabricated range fault can also change behavior.

[Boundary cases](bounds.tsv) include dirty high bits. `2^32 + 3` in
RSI changes the address despite matching low bits. `2^61 + 3` wraps
the scale back to slot 3. The latter passes an effective-address test
without proving the index or induction. The Debug dword producer
discards old high bits before signed extension. These controls separate
the index proof, the actual access check and the full target comparison.

### A mapped neighbor with the same name

Debug index 8 is a concrete test of three shortcuts. The next object
starts at `1c080`, has its own DIR64 and points at a valid entry also
called `Mask_mask0`. In rows 12424–12468 of Debug `inventory.tsv`,
`be81` saves the same three arguments. At `bef8` it loads its outer
row counter into EAX. The exit path from `befe` leaves that value
intact through `bf07`. There is no pixel-count accumulator. Its normal
user at `c1e6` does not consume EAX. The name, the argument registers
and full definedness on return all match the easier test.

For a **modeled** width of 21 and 441 source bytes of `80` hex,
the sign-bit arm of both routines copies a byte with bit zero clear.
The ordinary body at `aa89` returns 0, while the Micro QR body returns
21 in EAX on success. Substituting either for the other changes the
value stored at `b83b`. This comparison does not establish an actual
ninth iteration. If a legitimate write instead made `be81` selectable,
fidelity would require its actual result, even if it broke an assumed
range for the count.

The Release namesake at `8200` belongs to a **different** table at
`1c520`, well beyond index 8. For nonpositive width its `8205` branch
to `8252` reaches RET without defining EAX. The ordinary `7550` path
returns zero. Address, input state and continuation all matter.

## What can change the choice?

[Storage scan](storage.tsv) recomputes every RIP reference from the
next PC and signed displacement. Of 893 / 952 operands, 120 / 118
have MC write metadata. Their decoded widths miss all eight slots
and the scalar cell in their respective image. The only references
starting in each table are the two base LEAs. Neither a reference
census nor an exact DIR64 initial value controls a later indirect
store. The symbol pairs for the pseudo-relocation list coincide at
`1dc00 / 21ba0`. The runtime relocator loads pointers to those bounds
at `8b9e/8ba5` and `c92e/c935`. Equal symbol addresses alone do not
certify those loads or every effect of startup.

* **Release.** Under the [sealed managed image contract][sealed] a
  validated immutable, relocated, non-aliased backing makes all eight
  post-loader values stable. The program imports `VirtualProtect`.
  [Core's eligibility check][protect] requires private read-write source
  pages and claimed writable views. It cannot make this immutable
  `.rdata` writable in the supported profile. An unsupported request is
  still an execution obligation. The initial R bit by itself gives no
  guarantee across different loader, alias, remapping or protection rules.
* **Debug.** All eight slots are writable. Prove initial contents after
  loader activity, then preservation or a closed set of resulting values
  through TLS, CRT, callers, aliases, partial writes and copies, callbacks,
  earlier iterations, other users and subsequent invocations. Include
  outputs of the chosen body and of helper calls. Disjoint, live heap
  buffers would remove one source of interference. Their identity is
  an obligation. A writer after `b824` can change
  future reads while R9 retains the sampled value.
  There is no demonstrated out-of-set write in this program.

## What each body needs and what comes back

[Per-target checks](entries.tsv) use [a listing audit](entries.cjs)
independent of admission. Its two worklist orders visit 364 Release
and 494 Debug rows. The scope is the recorded leaf instructions, local
jumps and two arms of conditional branches. It tracks defined low
register bits, four used arithmetic flags, exact frame operands and
opaque saves, assuming successful noninterfering pointer accesses.
It does not recover code or prove a native lowering.

| Property | Release | Debug |
|---|---|---|
| Required at each of eight entries | ECX low 32, RDX and R8 full width, RSP, no incoming arithmetic flag | Same. R9 holds the live target at the CALL. The bodies do not need it as an argument. |
| Non-stack byte sites | One source read and one destination store per pixel. Target 1 uses `cmovns`. Others branch on the sign bit. | Test one source byte, reload it on the selected arm, write the destination, then read the destination back. Six static sites, four accesses per completed pixel. |
| Saved registers and depth below callee entry | 3–7 pushes, 24–56 bytes. The union of listed saves is RBX, RSI, RDI, RBP, R12–R14. | Save RBP and reserve 16 bytes, total 24. Three homes hold width, source and destination. |
| Normal exits | Nine RET sites. Target 1 also returns at `7622` on the nonpositive arm. The result comes from R9D or R10D. | Eight RET sites. EAX reloads the dword count at `[rbp−c]`. |
| First use of result | `7e9a` resumes, `7eaa` saves EAX to EBX before `7eac`. | `b83b` saves EAX to `[rbp−28]` before `b854`. |

**Memory.** For positive signed width `w` the listed loops traverse
`w` rows of `w` bytes. Require live readable source bytes and writable
destination bytes, with destination reads also permitted in Debug.
Preserve load/store order for aliases. Any assumption of disjoint
buffers must follow from allocation and lifetime facts. Do not let
pointer writes corrupt homes, saved registers, the caller’s induction
variable, a live return slot or a later selection. Certify disjointness
or account for the exact effect including a fault at the actual access.

The allocation size is the sign extension of a 32-bit product
(`7e30/7e34` or `b7a7–b7b0`). Successful allocation by itself does
not prove `w²` bytes. For example width 65,536 gives a low product
of zero. Even a non-null result cannot justify the traversal.
The [inventory][inventory] gives widths 21 and 25 on four encodes
(441 and 625 bytes). It supplies no global width invariant. A
nonpositive width skips the pixel loops. That does not validate the
later division by the product at `7ec2` or `b86b`.

**Frame and continuation.** Relative to incoming RSP, the two callers
descend 120 and 88 bytes, respectively. Both give 16-byte call
alignment from the x64 entry convention, with 32 bytes of outgoing
home space. A single push of the selected base plus `7e9a / b83b`
adds eight bytes. The local peak through a mask leaf is thus
`120 + 8 + 56 = 184` or `88 + 8 + 24 = 120` bytes below the
corresponding caller entry. No total stack bound follows. In Debug,
callee RBP is call-time RSP minus 16, so the stores at RBP+10h,
+18h and +20h use the first three homes. They do not reach the
caller's counter at call-time RSP+4ch.

The last two [entry columns](entries.tsv) give the fully defined
volatile registers and flags generated on **every** listed return,
excluding mere preservation of inputs. Across all eight destinations
only RAX is common among volatile registers. C, Z, S and O denote
carry, zero, sign and overflow. All four have local definitions on
every exit. Their values can differ. Other flags are outside the
audit. A 32-bit result write defines the high RAX half by zero
extension. A mere definedness check
missed a synthetic partial result in Debug because `ab1c` already
defined EAX. The replay checks the counter source at every epilogue and rejects
a new branch around that write.
Neither continuation consumes an incoming arithmetic flag before
another call or definition. Preserve every defined guest effect even
when this caller has no such use. Only a normal, verified RET resumes.
The count goes into scoring after the format helper. Scratch and source
addresses, the level, loop state, size and best result must survive
where live. `memcpy` uses the first scratch buffer as source and the
second as destination. On normal completion the first is freed and
the second returned. On second-allocation failure the first is freed.

The sibling users offer a check against accidental specialization.
`7da5/7da9` uses an unsigned guard on R8D, with the index saved in
EDI across allocation and extended at `7dc1`. `b0f9–b103` checks
both signs and upper bound before the later stack reload at `b13d`.
These have their own preservation obligations. They resume at
`7dd4 / b168` and ignore the mask count. A version valid only for
those callers cannot silently drop the count for `Mask_mask`.

[inventory]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/a2-1/inventory.md
[tables]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/a2-1/tables.tsv
[archive]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/a2-1/evidence/receipts.tar.xz
[producer]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/tools/qr-inventory/main.go#L192-L221
[survey]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/tools/qr-inventory/main.go#L224-L242
[ledger]: https://github.com/RecastIR/forge/blob/9d8e0d56012e747710d8d4a0a5078494d270cb84/docs/research/application-workloads/a2-rec4-independent/sites.tsv
[sealed]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/guest-memory-architecture.md#L705-L733
[protect]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/runtime/src/core/page_protection.cpp#L117-L155
