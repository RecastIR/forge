# Why neither writable scalar moves

[Verdicts](README.md) · [Two-base fields and entries](cells.tsv) · [Prefix counts](storage.tsv)

There is exactly one field to read at each site. That bounds the
**address of the operand**. It gives no upper bound on the set of
legal values loaded from it. Neither a complete index proof for
`Mask_mask` nor a larger lookup table changes this fact.

## Reconstruct the transfer

Both fields belong to file-backed private writable `.data` with one
exact DIR64. The entire eight bytes are outside the recorded import
ranges. There is no delay directory. The two descriptor spans including
terminators fill the IAT (16 and 58 names, two nulls). The `__imp_`
prefix in a symbol does not authorize service binding.

| Step | Debug | Release |
|---|---|---|
| Size or version path | `3c5d` calls `atoi`. Fall through `3c70` for a nonpositive size. | `17484` calls `atoi`. Fall through `17491` for a negative version. |
| Input | `3c7c` sets ECX to 2 | `17493` sets ECX to 2. `17498` spills EAX at RSP+38h. |
| Pointer | `3c81` MOV from `1c1e0` then `3c88` CALL RAX | `1749c` CALL reads `18170` |
| Initial wrapper | `[1aa50,1aa6f)` | `[16cc0,16cdf)` |
| Nested guest call, thunk, actual import slot | `1aa57 → 1af98 → 29350` | `16cc7 → 17208 → 25350` |
| Return | `3c8a` copies RAX into RCX, then `3c9a` calls local `fprintf` | `174a2` reloads R8D. `174ae` copies RAX into RCX before `174b1` calls local `fprintf`. |

The eleven-row wrapper saves RBX, reserves 32 bytes, preserves the index
in EBX and calls `msvcrt.dll!__iob_func` through its thunk. On normal
return it adds `3 × zero_extend_32(ECX saved in EBX) × 16` to the
returned base, restores its frame and returns. For index 2 this is a
96-byte displacement. Directly binding the outer call to the service
loses both that adjustment and the nested activation. Preserve the
full RAX result, permissions, stream effects and faults. Validate
the outer return independently of the inner one.

## Challenge the evidence

**Caller compatibility.** Recounting the [site ledger][sites] against
the archive gives 37 Debug and 35 Release cell CALLs plus 12 direct
CALLs per build into the initial wrapper. All supply ECX by a local
immediate write or zero idiom. All 72 cell CALLs read RAX afterwards.
Release includes two uses inferred from the held load at `2c74`.
The raw survey's 34 Release `initial-iob` transfers instead include a
jump at `1852` and omit those two held uses. A direct count of that
tag would answer a different question.

This agrees with [#155's local count][callers]. The
[9 / 7 passing members per site][counts] are lower bounds on a limited register and
result test. A function such as `__p__fmode` (`1a920 / 16b90`) can return
a defined pointer. That does not establish a stream contract, any write
of its address to the cell, or the absence of other choices. Conversely,
a guest that really chooses a different legal body must get that body's
effects. Filtering it out because the continuation would become harder
to analyze is unsound. The site's input must satisfy each legal entry,
including any dependencies on **other** callers.

**Replacement.** In [#158's control][replacement] an earlier returning
guest leaves A (`1026`) in one variant and stores a distinct returning
B (`1045`) in the other. Both share the initializer. Substituting A
misexecutes the second program. Checking only A gives a control fault
instead of calling B. A set containing A and B would handle this
particular pair only under their independent entry and exit contracts.
Nothing in the two application fields enumerates every legal B. The
[synthetic X and Y cases](events.tsv) show the same problem after one
enlargement. None of these is a claim that qrencode writes B.

**Guard policy.** [#156][guard] checks selected literal and displacement
references across executable bytes, then keeps the initial-target guard.
A computed store can evade that scan. Its permitted mismatch outcome
would change a valid call in this investigation. The draft reports
synthetic IR evidence, no application checkpoint and no executed
fault case at the pinned revision. The Debug archive cannot rule out
other byte windows. Release `2880` contains displacement `18174`,
numerically inside the cell, but the LEA forms `1a9fb`. The strict
literal test would reject it even if extended to this operand form.
No conclusion here changes that draft's scope or policy.

## First blockers and scale

* **Debug `3c88` stays refused.** The [baseline checkpoint][baseline]
  reaches the local form but lacks the returning image effect for
  `getopt_long` at `42a3`. The proven `atoi` effect and the
  [conditional argv work][argv] do not close it. A guard on RAX
  cannot prove that all earlier writes kept the value in a finite set.
* **Release `1749c` stays refused on the later path.** At the pinned
  base the earlier diagnostic is `17901`. On
  [#157's different revision][reval], the memory operand at `1749c` has no complete
  validated IAT slot. [The local rule][local] requires a register
  producer. Adding operand recognition alone would still leave caller
  effects including `17458`, frame facts and TLS unresolved. Neither
  study establishes an executed application failure or an admitted edge.

[Prefix replay](trace.cjs) explores each recorded `main` from its entry,
uses the ordered jump-table edges, stops at direct `exit` thunks and
grants every other call a return. The reverse slice includes the CALL
position. Removing its own fallthrough changes neither set of counts.
Release reproduces [#158's 240 positions and 276 visits][audit]
(272 distinct edges). Debug gives 283 and 319 (315 distinct).
These are **modeled full slices**, including repeated switch edges.
The [earlier Debug count][prior] of 279 and 315 ends at the parser
CALL `42a3`. Here four positions on the size-error path are also
needed, `3c76`, `3c7c`, `3c81` and `3c88`, each adding one visit.
The Debug local proof starts at the producer, one instruction earlier.
Even removing the final edge leaves 282 positions and 318 visits.
Both exceed the [256-edge cap][budget] before a complete interprocedural
proof. These counts do not say that a compiler exhausted a budget.
Pre-entry callbacks and unproved callee effects remain separate barriers.

[The Release ledger][reval-ledger] counts 13 bound, 13 finally
revalidated, **zero published** saved calls at each base. Partition
and ordered publication can still fail at another instruction. This
investigation creates zero compiler edges. A new live-value invariant,
compatible code for every resulting state and successful settled
publication would all be needed to reverse either scalar verdict.

**Subsequent check.** The [next #157 revision][review] explicitly
limits what the retained checkpoint shows. The original observer
checked the decoded JA and the partitioned JMP targets. It did not
establish that both JA successors survived partitioning. The new
guard and saved-stack checks apply to synthetic inputs. They supply
no later application result. No claim here requires both successors
to have survived in Forge.

[review]: https://github.com/RecastIR/forge/blob/554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761/docs/research/application-workloads/a2-rec5-release/README.md#L14-L29
[sites]: https://github.com/RecastIR/forge/blob/9d8e0d56012e747710d8d4a0a5078494d270cb84/docs/research/application-workloads/a2-rec4-independent/sites.tsv
[callers]: https://github.com/RecastIR/forge/blob/d08cbaaaf8612e62864a84b5d9fb4985a2457dd6/docs/research/application-workloads/a2-rec5-callers/README.md#L135-L165
[counts]: https://github.com/RecastIR/forge/blob/d08cbaaaf8612e62864a84b5d9fb4985a2457dd6/docs/research/application-workloads/a2-rec5-callers/README.md#L204-L231
[replacement]: https://github.com/RecastIR/forge/blob/65b2edda5abfeded3a5740a3edbf8ebd5064d439/docs/research/application-workloads/release-call-1749c/synthetic.txt#L12
[guard]: https://github.com/RecastIR/forge/blob/c906f759b32bd573fe02e5bc39a8bbdb063e5d12/docs/research/application-workloads/a2-rec5-load-only/README.md#L238-L264
[baseline]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/a2-crt4/README.md#L98-L108
[prior]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/qrencode-argv/README.md#L47-L60
[argv]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/docs/research/application-workloads/qrencode-argv/README.md#L180-L196
[reval]: https://github.com/RecastIR/forge/blob/2884f0da361943aca0b51c1004eddfbb39d00ee7/docs/research/application-workloads/a2-rec5-release/README.md#L23-L43
[reval-ledger]: https://github.com/RecastIR/forge/blob/2884f0da361943aca0b51c1004eddfbb39d00ee7/docs/research/application-workloads/a2-rec5-release/ledger.txt
[audit]: https://github.com/RecastIR/forge/blob/65b2edda5abfeded3a5740a3edbf8ebd5064d439/docs/research/application-workloads/release-call-1749c/audit.txt#L10-L16
[budget]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/local_call.cpp#L125-L151
[local]: https://github.com/RecastIR/forge/blob/31ee52a3ab5435cd0833cc8ba72d7efca48f7332/compiler/src/lift/recovery.cpp#L975-L1004
