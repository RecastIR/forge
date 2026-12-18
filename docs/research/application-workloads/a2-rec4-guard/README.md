# Release guard at `0x178e9` · A2.REC.4 follow-up

**13 of 13 saved CALL identities survive at both recorded image bases.**
All thirteen still name the ordinary `msvcrt.dll!_stricmp` import at
RVA `0x253b0` on the complete **listed caller graph**, conditional on the
managed entry and checked return contracts below. The 12 destinations of
the last switch reach 77 positions. **None** belong to the 237 positions
that can lead to the save or a saved CALL. The jump has no fallthrough
to the adjacent first reload path.

**No published edge has been observed for any of the thirteen.** The
[current compiler evidence](../a2-crt4/README.md#measured-recovery)
stops at CALL `0x17901`. The [frozen F1 observation][f1] provisionally
bound all thirteen, then stopped at JMP `0x175d2` before final guard
validation and partition of this caller. The [byte guard][byte] on
#133 remains frozen. No compiler observation puts `0x178e9` next.

[Decision rules](protocol.md) · [All slots and calls](audit.txt) ·
[Replay, controls and hashes](replay.md)

## Why the memory guard holds here

Addresses below are hexadecimal RVAs unless stated otherwise. The dword
is mutable. This caller alone has 14 direct RIP-relative stores to it.
The proof needs no initial value, option semantics, complete writer list
or preservation through `fprintf`.

| RVA | Evidence and required behavior |
| --- | --- |
| `17896`, `178c3` | The taken JE and a possible successful return from `fprintf` are the two inputs to `178c8`. Either can supply arbitrary memory contents. Both must execute CMP. |
| `178c8` | A checked four-byte read uses next RIP `178cf + bed5 = 237a4` in RVA coordinates. CMP against 13 sets CF on unsigned less and ZF on equality. Failure stops before JA. |
| `178cf` | JA consumes those flags. With both clear, branch to `17d09` and skip the reload. Otherwise the first dword is in 0…13. |
| `178d5` | The second checked four-byte read uses `178db + bec9 = 237a4`. Preserve a fault at this read. Success writes EAX and clears the high half of RAX. |
| `178db`, `178e2` | LEA forms RDX from `178e2 + 3822 = 1b104` plus the guest base. MOVSXD reads one checked dword at RDX + 4 × RAX. Its fault precedes the addition. |
| `178e6`, `178e9` | Add RDX to the signed displacement, preserve the ADD flags and dispatch on the full 64-bit guest VA. Keep the existing mismatch fault. |

**Why the two successful reads agree.** Both cover `[237a4,237a8)` in the
same occurrence's writable, non-shared `.bss` (`[20000,24a20)`, zero raw
bytes). The managed image supplies [private virtual backing][backing].
There is exactly one intervening instruction, JA. It cannot write a byte,
invoke a service or change the mapping. [Single managed execution][scope]
excludes a concurrent observer. The [process lifecycle][lifecycle] and
[invocation checks][access] exclude re-entry and foreign transfers.
No callback, remap, free, reallocation or retained external writer can act
in this interval. Each alias of that backing observes the same bytes in
program order. Each new arrival starts the proof again.

The proof concerns **values**. Each access still needs its own authority,
permissions and fault behavior. No pointer borrow crosses the branch.
The argument does not extend to a function-level host lending storage,
concurrent guests or a future asynchronous writer. A single low-byte
write changing 13 to 14 would select `1b13c`, the first byte beyond the
table, before a live target check could help. Independent entry at the
reload also permits 14. A signed test could admit `ffffffff`.
[Symbolic checks](bounds.py) show these cases and the positive bound
for arbitrary input bytes. No replacement trap or check is proposed.

## Which edges are justified?

[The input checks](switches.py) use the [A2.1 instruction ledger][a21],
the [independent PE record][csv] and the [recorded windows][windows].
The switches use the [existing table contract][policy]. Their index
proofs differ. The [current recognizer][reader] accepts the first form
only. In particular, the second read here is RIP-relative and precedes
the LEA. The frame-relative split-address rule does not match.

| JMP | Compare, unsigned default and in-range index | Table | Slots / destinations |
| --- | --- | --- | ---: |
| `17478` | `17466` compares EAX with 118. JA to `17976`. MOV EAX,EAX clears upper bits. RDI comes from `17424`. | `1ae80` | 119 / 20 |
| `175d2` | `175b9` compares AL with 41. JA to `1799a`. LEA RDX preserves AL, then MOVZX EAX,AL drops every higher bit. | `1b05c` | 42 / 5 |
| `178e9` | The two reads above and JA to `17d09`. | `1b104` | 14 / 12 |

All 175 signed entries agree in order at guest bases `0x140000000` and
`0x143210000`. These are arithmetic replays on recorded RVAs. Each
four-byte field lies in file-backed immutable `.rdata`. Each signed sum
lands on an instruction start in the sole overlapping unwind interval
`[17400,17f5a)` in stable `.text`. The code, tables and index cell are
disjoint from the IAT, TLS index and 98 DIR64 writes. The PE has no load-config
or delay-import directory. Duplicates count against the 1,024/site and
4,096/function limits. Indices 0/1 share `17a16` and 5/6 share `179fe`.

[The predecessor audit](audit.py) covers all 624 listed instructions.
Start with both branch arms, no outgoing table edges and all register
CALL continuations cut. Allow a possible resumption from other calls
except terminal `exit`. This tests structural inputs conditional on a
successful checked return. It grants no callee a return proof.

* Both arrivals at the last CMP are already present. The first switch
  is also reachable. Its proposed edges expose the byte guard without
  relying on a saved call. For each of the six table insertion orders,
  recheck each prefix after every addition. Any independent entry in
  (CMP, JMP] defeats the proof, including the fallthrough leader after JA.
  A backedge to CMP recomputes the bound.
* The [held-base walk][held] must reach the same RDI LEA on every path.
  The first graph needs 15 positions and 15 incoming edges. Including
  backedges and every possible ordinary resumption gives 223 and 260.
  All positions are grounded, without an alias write, under the Windows
  x64 nonvolatile return contract. This limit is 1,024 **positions**.
* With the first two switches and all potential ordinary resumptions,
  557 positions and 741 edges are reachable. The last switch raises this
  to 623 and 821, counting duplicate slots. Only the padding NOP at
  `17f59` after a terminal exit lacks an incoming path. The 77 positions
  downstream include 11 already reachable elsewhere. All predecessor
  lists in the reverse slice of the thirteen calls are unchanged.

The only listed transfer from outside the interval is the direct CALL
`13a9 → 17400`. No other function start, export, TLS callback or listed
RIP reference provides an interior origin. This is a local result
under [REC D4–D6][rec]. The two unresolved register jumps at `8fa3`
and `12c2f` are outside this caller. The ledger cannot exclude unlisted
transfers globally. Any newly admitted interior origin requires revalidation.

## What survives the return checks?

1. Option entry 116 leads to `174c0`. For fresh checked entry RSP E, the
   prologue gives S = E − 152. All routes to the producer require a
   successful return at `17458` that has already checked the lower slot
   at S − 8. The first trip to the producer spans 113 positions and 135
   edges without any register CALL. All potential loop returns give
   237/273 in the separate [frame analysis][frame].
2. The ordinary IAT load at `174d1` supplies RAX. The full save at
   `174d8` replaces `[S+56,S+64) = [E−96,E−88)` before `174dd`.
   The already observed first binding and [declared effect][effect]
   allow two read-only inputs and a disjoint managed errno write on a
   successful return. The push and 32-byte home area miss the save.
   Require the same activation, RSP restoration, protected returns,
   no callback and the full target comparison before frame mutation.
3. The JNE at `174e1` alone enters `178eb`. The reload at `178fc`
   supplies `17901`. To avoid assuming future returns, cut each CALL's
   continuation and all later ones while deriving its identity. Only
   already established predecessors can provide effects. Recompute on
   the full graph from scratch in both demand orders. Both bases agree
   at every site through `17f0e → 17f13`.
4. Each [saved walk][walk] costs 9, 16, …, 93 states and as many edges
   using F1 accounting, below 256 each. One final pass at either base
   counts 663 states and 663 edges. Frame counts are separate. Withhold
   the effect of `174dd` and zero survive. Withhold `17901` and one survives.
   Removing the last call's effect leaves thirteen because it cannot
   influence its own input.

**Decision.** Retain the per-site saved-value recommendation. A local
proof of stability across one JA suffices for this memory switch in the
managed model. No model of qrencode's image types or option parser is
needed. The decisive missing application evidence is one settled
compiler attempt that revalidates all three guards and the saved calls,
partitions the caller and records actual published slots. That observation
requires separate authorization. Stop here at the offline count.

## Memory and Resource Safety

The occurrence owns the mutable image and activation. A checked access
borrows backing through its instruction. The proof retains only values.
The offline reader owns bounded public records and graph copies. No
production storage is exercised. [Replay and limitations](replay.md)
cover fault order, allocation reuse, bounds, invalidation and resource
caps. TOOL and Darwin remain postponed, #129 and #133 frozen outside
the build, #132 failed, incomplete and **UNCONFIRMED**, #112 suspended.
All holds, quarantines, evidence, resource claims and redistribution
restrictions stand.

[f1]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/application.md
[byte]: https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/README.md
[backing]: ../../../../compiler/src/lift/image_memory.cpp#L314-L332
[scope]: ../../../guest-memory-architecture.md#proof-scope-and-observers
[lifecycle]: ../../../guest-memory-architecture.md#current-guarantees
[access]: ../../../../runtime/src/core/guest_memory.cpp#L157-L185
[a21]: ../a2-1/inventory.md#reading-the-instruction-and-transfer-ledgers
[csv]: https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/tables.csv
[windows]: https://github.com/RecastIR/forge/blob/828095c8554852159a90d307a2edf708375686f3/docs/research/application-workloads/a2-rec2c/application.md#separate-memory-guard
[policy]: ../../../program-architecture.md#bounded-indirect-branches
[held]: ../../../../compiler/src/lift/cfg.cpp#L710-L753
[rec]: ../../block-oriented-code-recovery.md#d4--control-flow-representation
[frame]: ../a2-rec4/application.py#L246-L299
[effect]: ../../../runtime-architecture.md#returning-service-effects
[walk]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/compiler/src/lift/guarded_call.cpp#L138-L411
[reader]: ../../../../compiler/src/lift/jump_table.cpp#L227-L269
