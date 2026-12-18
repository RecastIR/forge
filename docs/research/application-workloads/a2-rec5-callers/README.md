# What an unknown caller would cost on the two frozen builds

Follow-up to [A2.REC.5](../a2-rec5/README.md#one-follow-up). It answers
the question that study left as its
[most consequential unknown](../a2-rec5/comparison.md#the-most-consequential-unknown).

**Research only. A read-only count.** Nothing was implemented, built or
executed. No admission rule, limit, hold or quarantine changed. Every
decision stays with the maintainer.

Evidence: Forge's code at `31ee52a3`, the
[A2.1 archive](../a2-1/evidence/receipts.tar.xz) and the tables of
[#153](https://github.com/RecastIR/forge/pull/153) at `52036818`.

## Result

The two cell targets are the same function in both builds:
`__acrt_iob_func`, at `1aa50` in Debug and `16cc0` in Release.

| Question | Debug | Release |
| --- | ---: | ---: |
| Facts in the target's body that rest on its callers | 1 | 1 |
| Call sites on the cell that supply that fact | 37 of 37 | 35 of 35 |
| Direct callers that supply it | 12 of 12 | 12 of 12 |
| Facts lost if the cell sites enter as listed edges | 0 | 0 |
| **Admitted facts lost per call site gained** | **0 per 37** | **0 per 35** |
| Entries that could take each call, of 31 | 9 to 28 | 7 to 28 |

The one fact is that ECX is defined at entry. Every cell site writes ECX
with an immediate, or clears it, within two rows before the call.

Three findings follow.

1. **The cost the study feared is not there for these targets.** One fact
   rests on callers, and every caller supplies it.
2. **"Unknown caller" cannot mean Forge's existing independent entry.**
   That contract defines RSP and nothing else. Under it the one fact is
   lost and the build is refused. At least 20 of the 31 functions in the
   image-closed set fail the same way. A set needs an entry that supplies
   what each member's own body reads.
3. **The initial target is not the only entry that could take a call.**
   At least six other members pass at every site. A set is therefore
   larger than a single guarded target everywhere, and it needs a per-site
   filter that Forge does not have.

The study fixed two readings in advance. The first, that only the initial
target could take the call, did not hold. The second did: no admitted fact
is lost, so a set costs a table and a filter, and belongs in front of the
maintainer with the other
[reserved decisions](../a2-rec5/README.md#decisions-reserved-for-the-maintainer).

The count **stopped early on one rule and one bound**, as its stopping
condition requires. Both need facts that Forge computes only after
recovery passes the two anchors
([where](#where-the-count-stopped)).

## How the count was made

Every number here was **read**: from Forge's source for the rules, and
from the archived instruction rows for the bodies and sites. None was
produced by Forge. Neither build passes recovery, so Forge holds no
admitted fact for any function below. "Fact" means what a body needs under
the rules as written.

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
which the [catalogue][catalogue-iob] binds. So the count has no
descendants to follow.

**Who supplies ECX.** In each build twelve direct calls enter the body:
three from `_lock_file`, three from `_unlock_file`, three from `warnx`,
two from `__report_error` and one from `_matherr`. Ten write ECX in the
row before the call. Two write it earlier in the same run. No row between
writes ECX, and none is a branch target.

The cell sites do the same:

| | Debug `1c1e0` | Release `18170` |
| --- | ---: | ---: |
| Sites | 37 | 35 |
| ECX written by `mov ecx, imm` or `xor ecx, ecx`, one row before | 0 | 28 |
| The same, two rows before | 37 | 7 |
| Rows from that write to the call that are a branch target | 0 of 74 | 0 of 42 |
| First use of RAX after the call is a read | 37 | 35 |

The fourth row counts the call row and any row between it and the write.
It was tested against every direct branch target and every recorded
jump-table target in the image. The fifth follows unconditional jumps.

**So the answer depends on the entry.**

* **Listed edges.** The meet over 12 direct and 37 or 35 cell sites still
  defines ECX. Nothing is lost.
* **Independent entry.** ECX is undefined at entry. Lowering rejects the
  read at the third instruction, which refuses the build. No site is
  gained.

For this one target, a single guarded target and a set cost the same in
lost facts. What a set adds is other members.

## The image-closed set, member by member

#153 [counts][s153-sets] 32 members per build and says 31 are recorded
entries. Deriving the list again from the archive gives the same counts,
and names the odd one: `__CTOR_LIST__`, a data label inside `.text` that a
`.refptr` cell points at. It is not code and cannot be a member.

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

If each site kept its own list, as table sites do today, the lower bound
is 37 × 9 = 333 switch arms in Debug and 35 × 7 = 245 in Release
*(estimate)*. #153 found no store whose destination is known to be
[either cell][s153-cells]. So nothing in the decoded code is seen to put
another member there.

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
| What Forge would pay for a caller-independent entry "is not time. It is **proofs**." | For the two targets it pays none. One fact rests on callers, and all 49 and 47 entering sites supply it. |
| Three groups of caller-derived facts | Seven rules. C2, C5 and C6 were not listed. |
| "Its tables do not say which member is not a recorded entry." | It is `__CTOR_LIST__`, which is data. |
| A per-site filter is a part of K0+K3 | It is needed. Three members leave RAX undefined, and at least six besides the target pass. Forge's table analysis has no filter today. It meets every target. |
| "What an unknown caller costs in Forge. Unmeasured. It decides between a single guarded target and a set." | Counted for the two targets: nothing. So it no longer separates the two. The filter and the policy for a replaced pointer do. |

The study's verdicts are not restated here. The rows marked
**insufficient evidence** stay so: for the pointer tables and the cursor
walks, only the register side was counted. One reversal condition the
study fixed in advance was met: no admitted fact is lost, so the set goes
to the maintainer as a reserved decision.

## Limitations

* Read, not measured. Forge produced none of these numbers.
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
| Member list against #153's `sets.tsv` | Same counts in both builds: 99 and 98 relocated cells, 25 known code cells, 4 addresses formed by LEA, 32 members, 31 recorded entries |
| Site list against #153's `sites.tsv` | 37 and 35 cell sites, 13 and 26 other sites |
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
