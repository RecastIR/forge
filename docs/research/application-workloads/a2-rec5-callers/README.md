# What an unknown caller would cost on the two frozen builds

Follow-up to [A2.REC.5](../a2-rec5/README.md#one-follow-up), on the
question that study left as its
[most consequential unknown](../a2-rec5/comparison.md#the-most-consequential-unknown).

**It does not answer that question.** The follow-up was defined to report
one figure: admitted facts lost per call site gained. Both builds stop in
recovery, at `3c88` and `17901`, before any function counted here is
admitted. Forge therefore held no admitted fact to lose and gained no call
site. The figure was not measured. It is not zero.

What the count could establish is narrower. It is read from the archived
instruction rows and from the rules as written.

* The two cell targets are one helper. One fact in its body rests on its
  callers: ECX is defined at entry. ECX is written before every recorded
  transfer into it: 49 in Debug and 48 in Release, counting the Release
  tail jump at `0x1852`.
* All 72 call continuations after a call through the cell read RAX.

Four things stay open: whether any other member can occur at a cell site,
whether a set covers every legal destination, whether the sets can be
defined without depending on discovery order, and what a set costs in
total. The reversal condition the study fixed in advance is not met.

As first published, this lead said the note "answers" the question. The
[summary](../a2-rec5/README.md) and the
[dispositions](../a2-rec5/corrections.md#editorial-pass) say it does not,
and the lead now agrees with them.

**Research only. A read-only count.** Nothing was implemented, built or
executed. No admission rule, limit, hold or quarantine changed. Every
decision stays with the maintainer.

Evidence: Forge's code at `31ee52a3`, the
[A2.1 archive](../a2-1/evidence/receipts.tar.xz) and the tables of
[#153](https://github.com/RecastIR/forge/pull/153) at `52036818`.

**Corrected on 2026-12-18** after an independent review. The result is
restated as a static inference, the transfers into the helper are
recounted with the Release tail jump, and two conclusions are withdrawn.
Each corrected passage is marked, and the
[dispositions](../a2-rec5/corrections.md) list them.

## Result

The two cell targets are the same function in both builds:
`__acrt_iob_func`, at `1aa50` in Debug and `16cc0` in Release.

**This is a static inference about one helper**
*([corrected, F1](../a2-rec5/corrections.md#f1-caller-knowledge))*. Both
builds stop in recovery at the evidence base, at `3c88` and `17901`. Forge
admitted no fact in either, so there was nothing to lose and no call site
to gain. As published, this table had the row "Admitted facts lost per
call site gained: 0 per 37, 0 per 35". That row named a measurement that
was not made. It is withdrawn, and the figure stays unmeasured.

| Read from the archived instruction rows | Debug | Release |
| --- | ---: | ---: |
| Facts in the helper's body that rest on its callers | 1 | 1 |
| Direct calls of the helper | 12 | 12 |
| Calls through the cell | 37 | 35 |
| Separate tail jump through the cell, at `1852` | 0 | 1 |
| **Transfers that enter the helper** | **49** | **48** |
| Of those, ECX written in the straight-line run before the transfer | 49 | 48 |
| Call continuations whose first use of RAX is a read | 37 of 37 | 35 of 35 |
| Members that are register-compatible with each cell call, of 31 | 9 to 28 | 7 to 28 |

The one fact is that ECX is defined at entry.

**What survives for this helper.** If each of these transfers were an
enumerated edge into the helper, the meet at its entry would still define
ECX, and its one read of ECX would stay admissible. Nothing else in the
body rests on a caller
([why](../a2-rec5/comparison.md#what-this-leaves-for-__acrt_iob_func)).
That is a reading of the rules as written against the instruction rows.
It says what the rules would need. It does not say what recovery would
admit, because recovery does not reach these functions.

Three findings follow.

1. **For this one helper, the register side does not stand in the way.**
   One fact rests on callers, and every listed transfer supplies it.
2. **"Unknown caller" cannot mean Forge's existing independent entry.**
   That contract defines RSP and nothing else. Under it the one fact is
   lost and the build is refused. At least 20 of the 31 functions in the
   image-closed set fail the same way. A set needs an entry that supplies
   what each member's own body reads.
3. **The initial target is not the only member that is
   register-compatible.** At least six other members are, at every cell
   site. That is the weakest of
   [three questions](#three-questions-a-member-has-to-answer) a member has
   to answer, and the only one this count answers. Nothing here shows that
   any of the six can occur at those sites.

The study fixed two readings in advance. Neither can be claimed as it was
written. The first was that only the initial target could take the call.
It did not hold. The second was that no admitted fact is lost. Nothing was
admitted, so that reading was never tested. As published, this paragraph
went on: "so a set costs a table and a filter". That does not follow, and
it is withdrawn.

The count **stopped early on one rule and one bound**, as its stopping
condition requires. Both need facts that Forge computes only after
recovery passes the two anchors
([where](#where-the-count-stopped)).

## How the count was made

Every number here was **read**: from Forge's source for the rules, and
from the archived instruction rows for the bodies and sites. None was
produced by Forge. Neither build passes recovery, so Forge holds no
admitted fact for any function below. "Fact" means what a body needs under
the rules as written. "Lost" and "kept" below mean what those rules would
refuse or accept if recovery reached the body. Neither word reports an
outcome.

Reading has two bounds that matter.

* A register counts as defined at a site only if a row in the
  straight-line run before the call writes it. The run ends at the nearest
  earlier call, jump or return, or at a row that a branch targets. Forge's
  own flow proof can also carry a definition across a join or out of a
  callee. So the per-site counts are lower bounds.
* A member's reads are those of its own body. What it passes on to a
  direct callee was followed only for the two targets.

## Rules that consult a caller

Seven rules in recovery and lowering read which sites enter a function.
The study [listed three groups](../a2-rec5/comparison.md#the-most-consequential-unknown).
They are C1, C3 with C4, and C7.

| | Rule | What it needs from callers | Missing fact |
| --- | --- | --- | --- |
| C1 | [Entry definitions][flow-entry] | The meet of register and flag definitions over every entering site | **Refusal** at the first read of an undefined volatile register or flag ([check][read-saved]) |
| C2 | [Caller constants][inputs-collect] | The same constant in a register at every admitted caller, to decide a `cmp reg, imm` branch ([pattern][input-branch]) | The branch is not decided. Both arms are recovered. |
| C3 | [Cell prefix walk][cell-enter] | The list of entering sites, to walk each caller's prefix | **Refusal** of the cell proof |
| C4 | [Frame stores][frame-entry] | Every entering site a direct call | **Refusal** of the frame-store proof, and with it the cell proof |
| C5 | [Registration wrappers][reg-origin] | Every entering site a direct call with a proven callback | **Refusal** of the wrapper |
| C6 | [Address facts][addr-inputs] | Where each pointer argument points | A wider image selection. A refusal only outside a managed process or for an unusual extent ([rule][addr-service]). |
| C7 | [Return-address reads][ret-read] | The continuation of every entering site | The bytes are not selected |

Forge already has four ways to enter a body. The rules treat them
differently.

| Entry | C1 | C2 | C3 | C4 |
| --- | --- | --- | --- | --- |
| **Direct call** | Meet over the sites | Proof if all agree | Walk continues into the caller | Frame known |
| **Target of a table site.** Recorded as a caller like a direct call ([code][admit-table]). | Meet over the sites | Proof if all agree | Walk continues into the caller | **No frame** |
| **The selected root** | Set by the entry mode | No proof | The walk ends. Refused if the image has TLS callbacks. | Outer frame |
| **Independent entry.** A callback admitted from a CRT [initializer or registration][admit-callback]. | [RSP only][flow-callback] | [No proof][inputs-collect] | [Refused][cell-enter] | No frame |

The independent entry is the only one that matches "unknown caller" as the
study used the phrase. It supplies no argument register.

The second row is the one a checked set would use. A site that lists a
member is recorded as an entering site of it, like a direct call. So a
run-time choice among a compiled set leaves the member's callers
enumerated. What it leaves unknown is which member a given execution
takes. The study's comparison sets
[the three unknowns side by side](../a2-rec5/comparison.md#what-a-run-time-choice-does-to-caller-knowledge)
*([corrected, F1](../a2-rec5/corrections.md#f1-caller-knowledge))*.

## The two targets

The body is the same eleven instructions in both builds.

```text
push rbx
sub  rsp, 0x20
mov  ebx, ecx
call __iob_func
mov  ecx, ebx
lea  rdx, [rcx + 2*rcx]
shl  rdx, 0x4
add  rax, rdx
add  rsp, 0x20
pop  rbx
ret
```

| Rule | In this body | Count |
| --- | --- | ---: |
| C1 | `mov ebx, ecx` reads ECX. `push rbx` saves a nonvolatile, which needs no definition. No flag is read. | 1 |
| C2 | No conditional branch | 0 |
| C3, C4 | No call through a cell and no store through a frame pointer. Neither build has an admitted proof of either kind. | 0 |
| C5 | Not a registration wrapper | 0 |
| C6 | No memory operand besides the push and pop. Its one call passes no pointer. | 0 |
| C7 | No read of the return slot | 0 |

Its only callee is the import `__iob_func`, reached through its thunk,
which the [catalogue][catalogue-iob] binds with an address result. So the
count has no descendants to follow, and the helper's return does not
depend on which site enters it.

### The transfers that enter the helper

*([corrected, F1 and the addendum](../a2-rec5/corrections.md#f1-caller-knowledge))*

| | Debug | Release |
| --- | ---: | ---: |
| Direct calls | 12 | 12 |
| Calls through the cell | 37 | 35 |
| Separate tail jump, Release `1852` | 0 | 1 |
| **Total** | **49** | **48** |

As published, this note counted 49 and 47 "entering sites". The Release
figure left out the tail jump.

**Two inventories give different Release counts, and both are right.**

| Inventory | Debug | Release | What it counts |
| --- | ---: | ---: | --- |
| The A2.1 archive: rows its `edge` column labels `initial-iob` | 37 | 34 | Transfers the archive itself resolves to the cell's initial target. Debug: the 37 `call rax` rows that follow a load of the cell. Release: the 33 memory calls and the memory jump at `1852`, whose operands name the cell. |
| #153's [`sites.tsv`][s153-sites]: call sites whose field is the cell | 37 | 35 | **Calls** that go through the cell. Release: the 33 memory calls and the two `call r13` at `2d85` and `2e8b`, where a register holds the pointer loaded at `2c74`. |

The archive labels the two `call r13` rows `unknown`, so it has the jump
and not those calls. #153's table is a census of calls, so it has those
calls and not the jump. The union is 36 Release transfers through the
cell: 33 + 2 + 1. With 12 direct calls that is 48. The 36 is also the
number of uses of `18170` that #153's scope note leaves without a rule.

**The tail jump.** `openFile` ends with
`jmp qword ptr [rip + 0x16917]` at `1852`, whose operand is the cell
`18170`. ECX is written by `mov ecx, 0x1` at `1848`, three rows earlier.
The two rows between are `add rsp, 0x20` and `pop rbx`. Neither writes
ECX and neither is a branch target. The jump is a transfer of another
kind: it enters the helper with `openFile`'s caller as the return
continuation, so it is not one of the 72 call continuations below, and it
needs the tail-call frame contract as well as a target rule.

**ECX on each listed transfer.** The twelve direct calls are the same in
both builds: three from `_lock_file`, three from `_unlock_file`, three
from `warnx`, two from `__report_error` and one from `_matherr`.

| Rows from the write of ECX to the transfer | Debug direct | Debug cell | Release direct | Release cell calls | Release tail jump |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 0 | 10 | 28 | 0 |
| 2 | 0 | 37 | 0 | 7 | 0 |
| 3 | 1 | 0 | 1 | 0 | 1 |
| 5 | 1 | 0 | 1 | 0 | 0 |
| **Transfers** | **12** | **37** | **12** | **35** | **1** |
| Rows after the write, up to and including the transfer, that are a branch target | 0 | 0 | 0 | 0 | 0 |

Every write is `mov ecx, imm` or `xor ecx, ecx`. The last row was tested
against every direct branch target and every recorded jump-table target
in the image.

**RAX at each of the 72 call continuations.**

| First use of RAX after the call | Debug | Release |
| --- | ---: | ---: |
| `mov rcx, rax` | 32 | 30 |
| `mov r9, rax` | 1 | 2 |
| `mov rbx, rax` | 0 | 2 |
| `mov rdi, rax` | 0 | 1 |
| A store of RAX to a frame slot | 4 | 0 |
| **Continuations** | **37** | **35** |
| Reached in the next row | 35 | 3 |
| Reached after one unconditional jump | 2 | 0 |
| Reached after one to three rows that neither name RAX nor branch | 0 | 32 |

All 72 read RAX before anything writes it. No conditional branch stands
between any call and that read, so each continuation has one path to it.

**So the answer depends on the entry.**

* **Enumerated edges.** The meet over the 49 or 48 transfers still
  defines ECX. The rules would keep the one fact.
* **Independent entry.** ECX is undefined at entry. Lowering rejects the
  read at the third instruction, which refuses the build.

For this one helper, a single guarded target and a set need the same
entry fact. What a set adds is other members.

## The image-closed set, member by member

#153 [counts][s153-sets] 32 named addresses per build, calls them
members, and says 31 are recorded entries. Deriving the list again from
the archive gives the same counts, and names the odd one:
`__CTOR_LIST__`, a data label inside `.text` that a `.refptr` cell points
at. It is not code and cannot be a member. So the set has 31 entries, and
32 is a count of addresses.

The other 31 are functions. The nineteen that are not mask functions are
identical in the two builds once addresses are masked.

| Members | Count | Reads at entry, in its own body | RAX at return |
| --- | ---: | --- | --- |
| `__p__fmode`, `__p__commode`, `__p__acmdln`, `__p___argv`, `mingw_get_invalid_parameter_handler` | 5 | Nothing | Written on every path |
| `__do_global_dtors` | 1 | Nothing | Written on every path. The body holds a cursor call that no rule admits today. |
| `__mingw_invalidParameterHandler`, `__gcc_deregister_frame` | 2 | Nothing | Unchanged. Each is a bare `ret`. |
| `dtoa_lock_cleanup` | 1 | Nothing | Undefined after a tail jump to a void import |
| `register_frame_ctor`, `mainCRTStartup` | 2 | Nothing | Not decided. Each hands off to a function that was not read. |
| `__acrt_iob_func` | 1 | ECX | Written |
| `mingw_set_invalid_parameter_handler` | 1 | RCX | Written |
| `_lock_file`, `_unlock_file` | 2 | RCX | Undefined after a void import |
| `_matherr`, `_gnu_exception_handler` | 2 | RCX | Not decided. Each holds a computed jump. |
| `__dyn_tls_dtor`, `__dyn_tls_init` | 2 | EDX | Written on every path |
| Eight mask functions of `mask.c` | 8 | ECX, RDX, R8 | Written before every return |
| Four mask functions of `mmask.c` | 4 | ECX, RDX, R8 | They return nothing. Debug writes EAX on every path. Release was not decided. |

What the set would cost under each rule:

| Rule | Finding |
| --- | --- |
| C1, independent entry | **At least 20 of 31 refused.** They read an argument register that the entry does not define. 11 read none in their own bodies. |
| C1, listed edges | Nothing is lost if a member joins only the sites that define what it reads. Forge has no such filter. Today a table site meets every target, [at entry][flow-table-entry] and [at return][flow-table-return]. So one member the site does not cover is refused, and one member that leaves RAX undefined makes the caller's next read fail. |
| C2 | Two members compare an entry register with an immediate: the TLS callbacks. Neither has a guest caller, so no proof exists to lose. |
| C3 | No admitted proof exists in either build. The first one attempted is the Debug stop. |
| C4 | Nothing is lost today, for the same reason. The rule as written gives no frame to a body that a table site enters. A later cell proof whose walk passes through a set member would be refused. |
| C5 | No member is a registration wrapper. `atexit` is one, and it is not a member. The rule would refuse a set site that entered one. |
| C6 | 16 members read or write through an incoming pointer: the mask functions, `_lock_file`, `_unlock_file`, `_matherr` and `_gnu_exception_handler`. [Not evaluated](#where-the-count-stopped). |
| C7 | No member names its return slot in the plain forms, `[rsp]` or `[rbp + 0x8]`. Displaced forms after a frame adjustment were not resolved. |

## How many entries could take each call

A member passes at a site when the site defines every register the member
reads at entry, and the member leaves RAX defined if the continuation
reads it. All 72 cell sites write RCX, and all 72 read RAX afterwards.
"Passes" means **register-compatible** and nothing more.

### Three questions a member has to answer

*([corrected, F2](../a2-rec5/corrections.md#f2-cost-of-a-checked-set))* As
published, this section read as if passing made a member a candidate for
the site. Three separate things have to hold, and the count reaches only
the first.

| Question | What would answer it | Answered here |
| --- | --- | --- |
| **Register compatibility.** Does the site define what the member reads, and does the member define what the continuation reads? | The member's body and the site's straight-line run | Yes, for the members decided by reading |
| **Evidence that the destination can occur.** Can the member's address be the value in this cell at this call? | A store, a relocation or an address formation that puts it there | **No.** #153 found no store whose destination is known to be [either cell][s153-cells]. |
| **Coverage.** Does the site's list hold every destination a legal execution can produce, with every incoming state it can arrive in? | A proof about every write to the cell, or a located miss for the rest | **No.** This is the fact the study says cannot be created by a check. |

**One member shows the difference: `__p__fmode`**, at `1a920` in Debug and
`16b90` in Release. Its body is three instructions in both builds:

```text
mov rax, qword ptr [rip + …]   ; .refptr.__imp__fmode
mov rax, qword ptr [rax]
ret
```

| Question | `__p__fmode` at the 72 cell sites |
| --- | --- |
| Register compatibility | **Yes, at all 72.** It reads no incoming register and writes RAX on its only path. |
| Evidence that it can occur there | **None.** It is a member because the relocated cell `__imp___p__fmode` holds its address, at `1c180` in Debug and `18110` in Release. No archived instruction names that cell. Its one entering transfer in the archive is the direct call from `pre_c_init` at `1077`, in both builds. Nothing is seen to copy its address into the cell the 72 sites call through. |
| Coverage | **Adds nothing.** Listing it does not bring the site closer to holding every legal destination. If a legal execution replaced the pointer, nothing says the new value would be this one. |

So listing `__p__fmode` at those sites would add 72 switch arms, 72
entering edges to its body and one more member for every caller's
return-side meet. It would preserve no execution that is known to exist.
It would also be wrong in a way registers do not show: the helper returns
a stream pointer and `__p__fmode` returns a pointer to an integer mode
flag, which is an address fact, and address facts are
[not counted](#where-the-count-stopped).

The counts below are therefore counts of register compatibility. They are
an upper limit on what a filter could admit on that side alone. They are
not a count of candidates.

| At each of the 72 cell sites | Debug | Release |
| --- | ---: | ---: |
| Pass, by reading | 9 | 7 |
| Pass if its own cursor call is admitted (`__do_global_dtors`) | 1 | 1 |
| Excluded: RAX is undefined on a return path | 3 | 3 |
| Not decided by reading | 18 | 20 |

The seven are the target itself, the four `__p__` accessors and the two
invalid-parameter accessors. Debug adds the two bare-`ret` members,
because its sites load RAX before the call and a bare `ret` leaves it
defined. In Release the run before the call writes RAX at only 2 of the
35 sites.

The undecided members are the twelve mask functions and two TLS
callbacks, which need RDX or R8, and four whose return was not decided.
At the other 33 Release sites the two bare-`ret` members join them.

If each site listed every member that is register-compatible by reading,
as table sites list their targets today, that is 37 × 9 = 333 switch arms
in Debug and 35 × 7 = 245 in Release *(estimate)*. #153 found no store
whose destination is known to be [either cell][s153-cells]. So nothing in
the decoded code is seen to put another member there, and none of those
arms beyond the initial target has evidence behind it.

The other 39 sites that do not call through an import slot, by the
register side alone:

| Sites | Debug | Release | Argument registers written in the run before the call | Members whose own reads those cover |
| --- | ---: | ---: | --- | ---: |
| Pointer to the TLS initializer, `124a` | 1 | 1 | RCX, RDX, R8 | 31 |
| Mask tables read by index | 4 | 4 | RCX, RDX, R8 | 31 |
| Saved import reloaded from the stack | 0 | 13 | RCX, RDX | 19 |
| Result of `signal` | 3 | 3 | RCX | 17 |
| Thread-key destructor walk | 1 | 1 | RCX | 17 |
| The mutable callback cell | 1 | 1 | RCX | 17 |
| Destructor and TLS initializer walks | 2 | 2 | None | 11 |
| Constructor list, already a proved table | 1 | 1 | None on the loop's back edge | 11 |

At the thirteen reloads the next row reads EAX. Applying the return side
there leaves 11, or 12 with `__do_global_dtors`.

## Where the count stopped

The stopping condition was the first rule whose answer would need a guest
to run or an admission rule to change. Two questions reached it.

1. **C6, address facts.** A set joins the address facts of every member's
   arguments and of every member's returned pointer. What that widens is
   decided by Forge's group analysis, which runs only after recovery
   succeeds. Recovery stops at `3c88` and `17901`. Running the analysis on
   these builds needs one of the anchors admitted, which is a rule change.
   What reading does show: in a managed process the loss is a wider image
   selection and not a refusal. `vfprintf` and `fwrite`, the two
   catalogued stream services found,
   [declare no access][catalogue-iob] for the stream, so its provenance is
   not demanded there.
2. **The upper bound of each site's set.** Whether RDX and R8 are defined
   at a cell site is a flow fact across joins and callees. The same
   analysis decides it.

Neither changes the figure for the two targets.

## What this changes in the study

These amendments were applied to the [study](../a2-rec5/README.md)
after this note was first committed. Each amended passage there is
marked, and its
[protocol lists them](../a2-rec5/protocol.md#amendments-after-the-follow-up).

| The study said | The count finds |
| --- | --- |
| "Every member is treated as having an unknown caller from the start." ([the entry contract](../a2-rec5/comparison.md#combinations-that-change-an-outcome)) | Under Forge's only such contract, at least 20 of 31 members are refused. A member needs the registers its own body reads. That requirement can be read from the body and its direct callees without any caller. A filter judged against entries that are meets over the admitted sites feeds back on itself, so the study's discovery-order veto is open until the filter is defined without that dependence. That was not examined. |
| What Forge would pay for a caller-independent entry "is not time. It is **proofs**." | For the one helper at the two targets, the rules would need one caller-derived fact, and all 49 and 48 listed transfers supply it. That is read, not admitted. As published, this cell said "it pays none" and counted 47. |
| Three groups of caller-derived facts | Seven rules. C2, C5 and C6 were not listed. |
| "Its tables do not say which member is not a recorded entry." | It is `__CTOR_LIST__`, which is data. |
| A per-site filter is a part of K0+K3 | It is needed. Three members leave RAX undefined, and at least six besides the target are register-compatible. Forge's table analysis has no filter today. It meets every target. Register compatibility is not evidence that a member can occur at a site, and the count has none for any member but the initial target. |
| The count would show whether K0+K3 "costs a table" | It cannot. It reaches the register side for one helper. Address facts, the upper bound of each site's set, discovery order, code growth and run-time cost are all outside it. Filter design and experiments are later work. |
| "What an unknown caller costs in Forge. Unmeasured. It decides between a single guarded target and a set." | A site that lists a member does not make its callers unknown, so the question was put wrongly. For the one helper the register side was read: every recorded transfer writes ECX, and every call continuation reads RAX. That is not an admission. What separates a single guarded target from a set is the filter, the evidence that a member can occur, and the policy for a replaced pointer. |

The study's verdicts are not restated here. The rows marked
**insufficient evidence** stay so: for the pointer tables and the cursor
walks, only the register side was counted.

As published, this section ended: "One reversal condition the study fixed
in advance was met: no admitted fact is lost, so the set goes to the
maintainer as a reserved decision." The condition asked for a count of
admitted facts lost. None was admitted. **The condition is not met as it
was defined**, and the set stays at insufficient evidence
*([corrected, F1](../a2-rec5/corrections.md#f1-caller-knowledge) and
[F2](../a2-rec5/corrections.md#f2-cost-of-a-checked-set))*.

## Limitations

* Read, not measured. Forge produced none of these numbers. Both builds
  stop in recovery before any function here is admitted, so no statement
  is about an admission, a refusal that occurred, or a call site gained.
* The archive's function inventory marks all 31 members liftable. That
  flag comes from the A2.1 revision and is not an admission. `_matherr`
  uses SSE instructions, and three members hold calls of shapes that no
  rule admits today.
* Per-site counts are lower bounds on the register side. The return side
  was applied only at the 72 cell sites and the 13 reloads.
* Entry reads are each member's own. Only the two targets were followed
  into their callees. `mainCRTStartup` spans three labels in the archive,
  and its eight rows were read by address.
* The filter is an argument. No such mechanism exists or was prototyped.
  How to define it, and whether it can be defined without depending on
  discovery order, is left to later work.
* Register compatibility is the only one of the three questions answered.
  No member other than the initial target has evidence that it can occur
  at a cell site.
* The table of entry reads for the other 30 members, the table for the
  39 sites off the cell and the membership list were not checked by the
  independent review, as its addendum says. For the corrections one
  member, `__p__fmode`, was read again and matches its row. The rest
  stand as first read.
* Two builds of one C program. Both targets are the same eleven
  instructions from the same runtime.
* Nothing here says what a set costs at run time.

## Memory and Resource Safety

No code, test, build file or dependency changed. No sanitizer ran.

The count touches one access guarantee. A register read is admitted only
when every entering site defines it, and lowering then reads the shared
context slot without a run-time check. A set that entered a member from a
site that does not define the register would break that guarantee. That is
why the independent entry refuses such bodies and why a set needs the
filter. No owner, borrow or lifetime is involved, and none changes.

## What was checked

| Check | Result |
| --- | --- |
| Archive hash against `SHA256SUMS` | Matches `24a433e3…` |
| Member list against #153's `sets.tsv` | Same counts in both builds: 99 and 98 relocated cells, 25 known code cells, 4 addresses formed by LEA, 32 named addresses, 31 recorded entries |
| Site list against #153's `sites.tsv` | 37 and 35 cell sites, 13 and 26 other sites |
| Transfers into the helper, recounted for the corrections | 12 direct calls in each build, 37 and 35 calls through the cell, one Release tail jump: 49 and 48. The archive's `initial-iob` rows are 37 and 34. |
| ECX before each of the 49 and 48 transfers | Written in the same straight-line run in every case, 1 to 5 rows earlier, with no branch target after the write |
| RAX after each of the 72 cell calls | A read in every case, with no conditional branch before it |
| Cited line ranges in Forge at `31ee52a3` | Re-read |
| Relative links and anchors | Passed |
| Whitespace | No trailing space, tab or conflict marker |
| Build, tests, format, lint, sanitizers, guest execution, hosted jobs | **Not run.** Markdown only. |

**To repeat it.** Extract the archive and read
`analysis/<build>/inventory.tsv`, one instruction per row. A member is the
code target of a relocated cell that a symbol pair or a table edge names,
a code address formed by a RIP-relative LEA, the PE entry or a TLS
callback, as #153's [`targets.py`][s153-targets] defines it. A site is a
row of #153's [`sites.tsv`][s153-sites]. Each body and each site above was
read from those rows.

[flow-entry]: ../../../../compiler/src/lift/call_flow.cpp#L175-L211
[flow-callback]: ../../../../compiler/src/lift/call_flow.cpp#L185-L193
[flow-table-entry]: ../../../../compiler/src/lift/call_flow.cpp#L93-L109
[flow-table-return]: ../../../../compiler/src/lift/call_flow.cpp#L56-L72
[read-saved]: ../../../../compiler/src/lift/lift.cpp#L201-L209
[inputs-collect]: ../../../../compiler/src/lift/call_inputs.cpp#L109-L149
[input-branch]: ../../../../compiler/src/lift/cfg.cpp#L529-L546
[cell-enter]: ../../../../compiler/src/lift/local_call.cpp#L142-L158
[frame-entry]: ../../../../compiler/src/lift/frame_store.cpp#L149-L170
[reg-origin]: ../../../../compiler/src/lift/recovery.cpp#L1235-L1261
[addr-inputs]: ../../../../compiler/src/lift/group_analysis.cpp#L50-L95
[addr-service]: ../../../../compiler/src/lift/group_analysis.cpp#L693-L710
[ret-read]: ../../../../compiler/src/lift/group_analysis.cpp#L354-L369
[admit-callback]: ../../../../compiler/src/lift/recovery.cpp#L775-L806
[admit-table]: ../../../../compiler/src/lift/recovery.cpp#L548-L573
[catalogue-iob]: ../../../../runtime/include/forge/service_signature.h#L572-L596
[s153-sets]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/sets.tsv
[s153-cells]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/cells.tsv
[s153-sites]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/sites.tsv
[s153-targets]: https://github.com/RecastIR/forge/blob/52036818671fa82b6c3c03a4326e0f5254681882/docs/research/application-workloads/a2-rec4-independent/targets.py
