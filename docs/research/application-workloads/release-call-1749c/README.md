# Why Release stops at `0x1749c`

**The import lookup is correct.** The instruction reads a writable guest
function pointer. The linker calls the cell `__imp___acrt_iob_func`, but
neither import descriptor owns any of its eight bytes. Its initial value
identifies an indexed guest wrapper. The actual CRT import sits behind
that wrapper.

**Keep the refusal.** The smallest extension consistent with the
[current contract](../../../program-architecture.md#writable-local-pointer-cells)
would reuse the local pointer proof with the memory CALL itself as the
load. That alone cannot admit this site. Earlier guest calls and TLS
callbacks lack preservation evidence, and a complete walk of the observed
caller already exceeds the edge limit.

[Static observations](checkpoint.txt) · [Public reconstruction](audit.txt) ·
[Synthetic controls](synthetic.txt) · [Replay and self-review](replay.md)

## What the compiler saw

Four read-only observations used [#157 at `2884f0da`][base] and the
[pinned Release input][pin]. Recovery began at PE entry `0x14d0`. In
caller `0x17400`, block `0x17493`, `CALL64m` at `0x1749c` reads a qword
at the next PC plus a signed displacement. Both the raw operand and
the decoded operand give `0x174a2 + 0xcce = 0x18170`. Addresses below
are hexadecimal RVAs except file offsets and the VA columns.

| Guest base | VA read by CALL | Initial VA after relocation | Target RVA |
| --- | --- | --- | --- |
| `0x140000000` | `0x140018170` | `0x140016cc0` | `16cc0` |
| `0x143210000` | `0x143228170` | `0x143226cc0` | `16cc0` |

The ordinary and ASan/UBSan observers agreed byte for byte at each base.
Each checked `LIFT_UNSUPPORTED_CONTROL_FLOW` with
`no complete validated IAT slot at 0x18170` and no published call at
`1749c`. The [observer](observe.cpp) inspected the partial group in the
failure callback. The selected VAs come from
`imageBytes` on the same parsed snapshot. Recovery identities use RVAs.
No observation measured a live guest value.

### The failing predicate

1. [Discovery][cfg] sends an encodable RIP memory call to
   [`indirectFlow`][indirect]. Non-RIP table recognition does not apply.
   [`localFlow`][local] requires a direct register load and an adjacent
   MOV into the called register. A memory CALL has no `registerLoad`.
2. [`bindImport`][bind] obtains the validated ordinary and delay index.
   [`ImportBindings::at`][at] searches the sorted address-table starts.
   Here `upper_bound` returns `begin()` because `18170 < 252a0`. There is
   no preceding descriptor to index. The failure occurs before symbol,
   service or binding checks. A separate `overlapsIat` query on
   `[18170,18178)` returned false. These two predicates are different.
3. Discovery saves the exception and allows diagnostic fallthrough.
   [Ordered publication][publish] rethrows it after partition into 131
   blocks. The three published sites were `17435`, `17458` and `17484`.
   As [#157 recorded](../a2-rec5-release/README.md), all thirteen saved
   imports revalidated and zero reached publication. This study adds no edge.

| Descriptor | Lookup | Named slots | Null slot |
| --- | --- | --- | --- |
| `25000` KERNEL32.dll | `25040` | 16 in `[252a0,25320)` | `[25320,25328)` |
| `25014` msvcrt.dll | `250c8` | 58 in `[25328,254f8)` | `[254f8,25500)` |

The aggregate directory is `[252a0,25500)`. There are no delay imports.
GNU, LLVM and Forge records agree on the ordinary symbols and order.
`__acrt_iob_func` occurs in neither list. The [public survey][survey]
used a name to select this candidate, then read the qword. The [new
check](checkpoint.py) used the instruction, PE metadata and file offset
independently of symbol spelling.

### What the pointer means

The field maps to file offsets `[17770,17778)` in the private, cached,
writable `.data` section at RVAs `[18000,18180)`. It is aligned, outside
directories, functions and loader writes, with one exact DIR64 among
98. Its little-endian preferred value is `0x140016cc0`. The recorded
target `[16cc0,16cdf)` passed entry, immutable code and [unwind
stability][stable] checks. Exception record 239 is at `1eb34` with
eight unwind bytes at `1fb84`. The link map attributes both the cell and
wrapper to the same MinGW `libmsvcrt.a` member. The map places that object's
`.pdata` contribution at `1eb4c`, which belongs to another function in
the final PE. Use the final table for lookup.

The wrapper saves ECX in EBX, calls `17208` from `16cc7`, then adds
`48 × zero_extend_32(index)` to RAX and returns. The thunk jumps through
`25350`, slot 5 of `msvcrt.dll!__iob_func` (zero based). The caller
sets ECX to 2 at `17493`. On success that selects [stderr][streams],
96 bytes above the returned stream base. Binding the outer CALL directly
to [the service][service] would lose this offset, the nested guest frame
and its checks.

## Can the current proof establish the live value?

**No.** With all three switches partitioned, the [public
reconstruction](audit.py) and all four compiler observations agree on
every predecessor of this point back to the entry of `17400`. The
fingerprint includes duplicate edges. Using the five published header
lines per base, the public graph also reproduces both 245-line observer
stream hashes. This check covers predecessor membership, multiplicity
and emission order. It excludes other functions and makes no claim
about path feasibility or program-wide closure.

| Walk in `17400` | Positions including CALL | Predecessor visits | Distinct edges |
| --- | ---: | ---: | ---: |
| Suppress re-entry at `17448`, illustrative only | 43 | 42 | 42 |
| Partitioned graph, all arrivals | 240 | 276 | 272 |
| [Local proof limits][prefix] per site across callers | 256 | 256 | — |

The loop head has 34 incoming edges. Of the three switches, `17478`
contributes 17 entries to the reverse walk, `175d2` contributes 8 entries
to 4 destinations, and `178e9` contributes none. All thirteen saved sites
can precede this call through a loop. Its own continuation `174a2` is
absent from the walk. [Discovery][edges] retains repeated destinations.
[The proof][prefix] charges edges before deduplicating positions. Even
merging identical edges would still leave 272. These are measured graph
sizes. #157 never ran a local proof or reported exhaustion at this CALL.

* A unique chain runs back 17 edges to the returning guest call at
  `17458` (`getopt_long`). Case 118 leads to `atoi` at `17484`, a dword
  store at `237c8`, and the fallthrough of JNS at `17491` after a
  negative result. The store at `17498` writes four bytes at RSP + 56.
  Its stack provenance needs the separate [frame proof][frame]. Even
  granting that proof,
  [`preservesImage`][effects] has no returning guest certificate for
  `17458`. A witnessed RET supplies no such effect.
* All 28 RIP-relative dword stores miss the cell. The walk also includes
  eight pushes and four RSP-relative stores. Four `atoi` and 14
  register calls correspond to imports with [preserving effects][crt]
  when validated. Guest sites `17435`, `17458`, `17625` and `176c0`
  remain outside that rule. The first two occur even on the short walk.
  Separately, the path to PE entry encounters the explicit exclusion for
  pre-entry TLS callbacks (`87b0`, `8780`). The observations establish
  neither a write by those bodies nor preservation by them.

### Controls against simpler explanations

[Matched fixtures](synthetic.py) used the same nine bytes of code space
and the same target, data, relocation and continuation. The register
sequence `MOV r64,[RIP+disp32]` then `CALL r64` recovered the wrapper
and nested import. Three NOPs then `CALL [RIP+disp32]` failed. Changing
only the latter displacement to a real IAT slot recovered an import
without the wrapper. Partial slots, a null terminator and directory-only
ownership also fail complete lookup, but each overlaps import storage.
A malformed directory fails PE validation.

Another pair changes only an earlier returning guest body. One leaves A
in the cell. The other stores B, a distinct recorded guest function that
#157 accepts as returning in a direct-call control. Both memory sites
have the same validated initializer A. Replacing the load with A would
call the wrong function in the second case. Checking only for A would
introduce a control fault there. This is a static counterexample to using
the initializer and caller-local stores alone. A writable scalar lacks the
[bounded table contract][table] that authorizes a closed dispatcher.

## Smallest sound extension under the current policy

This is a design recommendation. There is no compiler or runtime change.

1. **Identify the load.** In original PE-entry mode only, recognize a
   decoded 64-bit, unindexed RIP-relative memory CALL in stable recorded
   code. Validate the address, full eight-byte range and import index
   first. Any overlap stays on the import path. Preserve ownership and
   binding failures. Only a wholly unowned field may proceed to shared
   [local pointer validation][cell]. Factor the field out of
   `requireRegisterLoad()` and pass it explicitly for both forms. Keep
   the alignment, backing, permission, loader, relocation and exact
   stable entry requirements.
2. **Prove the value before staging.** Carry a distinct memory source,
   the CALL PC as load evidence and the cell RVA. Start the predecessor
   proof immediately before the CALL. Keep MOV adjacency for register
   sources. Reject intervening aliases, incomplete effects, independent
   origins, unknown frames, TLS and exhaustion. Preserve 256 positions
   and edges, the separate 1,024-position / 4,096-edge frame limits and
   eight lost local proofs. Never use diagnostic fallthrough or a
   speculative return as evidence.
3. **Settle and publish.** Use [ordinary guest return discovery][stage],
   then [recheck][recheck] after new callers, resumed calls, switches and
   restored edges. Revoke the attempt on lost proof, including late
   callbacks before exposing partial results. Publish a distinct guest
   kind with continuation `174a2` for this example. Never use a new
   indirect source as a direct frame origin. Preserve the
   [registration-origin restriction][registration] and [readiness
   filtering][ready]. Report the instruction, cell and failed condition
   separately from a missing import.
4. **Read once at the CALL.** [Address analysis][plan] handles call sites
   before scalar operands. Require the checked memory capability **and**
   select the cell with [`fixedAccess`][image] at the chosen VA, width
   64, read. Keep its rebased writable backing. In [lowering][lower],
   perform one checked guest load at the decoded address. Compare the
   full loaded value with `guestBase + targetRva` before reserving the
   return slot, mutating RSP or invoking the guest. An unreadable cell
   faults first, a mismatch raises `FORGE_RT_FAULT_CONTROL`, then ordinary
   frame checks apply. Preserve protected return, nonvolatiles and
   terminal propagation. Retain no host pointer across the call.

**Next decision.** Keep the current import and scalar rules. Before
implementing the memory form for this application, establish whether
a bounded proof can meet two independent requirements.

* Prove preservation of the eight bytes across every origin, including
  startup, TLS and returning guest calls.
* Reduce the walk by at least 20 edges in this caller, plus the cost of
  reaching PE entry. Even perfect callee summaries leave 276 edges here.
  Require justified path elimination or separately reviewed accounting.
  Caching an answer cannot erase its dependencies or charged work.

Allowing a fault for an otherwise legal replacement would require an
explicit change to the [scalar policy][policy]. This study stops at
`1749c`.

[base]: https://github.com/RecastIR/forge/commit/2884f0da361943aca0b51c1004eddfbb39d00ee7
[pin]: ../../../../tests/differential/workloads/qrencode/images.json
[cfg]: ../../../../compiler/src/lift/cfg.cpp#L614-L632
[indirect]: ../../../../compiler/src/lift/recovery.cpp#L1175-L1210
[local]: ../../../../compiler/src/lift/recovery.cpp#L1058-L1116
[bind]: ../../../../compiler/src/lift/recovery.cpp#L932-L950
[at]: ../../../../compiler/src/pe/pe.cpp#L1288-L1399
[publish]: ../../../../compiler/src/lift/recovery.cpp#L1214-L1237
[survey]: ../../../../tools/qr-inventory/main.go#L167-L190
[stable]: ../../../../compiler/src/analysis/analysis.cpp#L22-L42
[streams]: ../../../runtime-architecture.md#legacy-msvcrt-standard-streams
[service]: ../../../../runtime/include/forge/service_signature.h#L572-L574
[prefix]: ../../../../compiler/src/lift/local_call.cpp#L57-L204
[edges]: ../../../../compiler/src/lift/cfg.cpp#L789-L795
[frame]: ../../../program-architecture.md#frame-stores-during-recovery
[effects]: ../../../../compiler/src/lift/call_inputs.h#L23-L59
[crt]: ../../../../runtime/include/forge/service_signature.h#L444-L455
[table]: ../../../program-architecture.md#bounded-indirect-calls-through-pointer-tables
[cell]: ../../../../compiler/src/lift/local_call.cpp#L30-L54
[stage]: ../../../../compiler/src/lift/recovery.cpp#L499-L555
[recheck]: ../../../../compiler/src/lift/recovery.cpp#L1601-L1624
[registration]: ../../../../compiler/src/lift/recovery.cpp#L1340-L1354
[ready]: ../../../../compiler/src/lift/executable.cpp#L82-L127
[plan]: ../../../../compiler/src/lift/group_analysis.cpp#L815-L831
[image]: ../../../../compiler/src/lift/image_memory.cpp#L879-L898
[lower]: ../../../../compiler/src/lift/lift.cpp#L815-L885
[policy]: ../a2-rec4/comparison.md#would-finite-dispatch-remove-the-need-for-preservation
