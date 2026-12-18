# How far back the proof goes

[Decision](README.md) · [Local proof](proof.md) · [Replay](replay.md)

## The only listed caller

Use one-based lines of `analysis/Release/inventory.tsv` in the
[receipt manifest][manifest] archive. The [prefix tests](prefixes.tsv)
walk the two functions with every prior call allowed to return. They
stop at the first arrival. Deleting any of the 23 listed operations before `35cd`, or
any of ten before the first `7e96`, removes all routes to the
respective goal. The frame-failure path at `3593` and the allocation
failures at `7f41/7f39` cannot reach those goals. These are necessity
tests on recorded edges. They do not prove that a call returns or a
saved value survives.

| Interval | Established by the recorded path | Additional fact required |
|---|---|---|
| `3160–31d3`, lines 2199–2226 | Five CALLs and one tail JMP target `QRcode_encodeMask.constprop.0` at entry. The caller tests MQR, bounds version unsigned by 40 and level by 3. | Account for all entries, the live input and effects after the tests. Version zero is initially allowed. |
| `31d3–339e` | After `QRinput_getByteStream`, reload version at `3220`, save it at caller RSP+0x44 and reload at `338a`. `3397` calls `QRspec_getWidth`. `339e` puts EAX in R13D. | The conversion [can update version][versions]. Retain the version spill across calls and aliased writes. Establish validity **when the width read executes**. |
| `63f0–6408`, lines 5861–5866 | The width read uses `1bea0 + 28*sign_extend(version)`. This is a seven-int stride. There is no local range test. | A stable constant with the claimed value at the selected offset. The archive gives its location and owner. A digest cannot be inverted to read its bytes. |
| `33a1–33ac` and `65d0–6a12`, lines 2343–2346 and 6006–6313 | ESI supplies the version again. The unsigned test `(version−1) > 39` branches to `69b9`, clears R10 and returns zero through `692b`. A non-null result therefore requires version 1–40. The normal route uses the same stride and `calloc` at `6613`. | Preserve ESI and the table between the two uses. This later check constrains arrivals at `35cd`. It cannot make an earlier invalid access safe. |
| `33a6–35cd`, ending at line 2483 | R14 takes the frame. Frame filling writes via results of `3040` at `3421`/`3484` and `34e3`. Four frees precede the final remainder loop. The only explicit transfer into `Mask_mask` passes R13D, R14 and a fresh dword from `[RAX+4]`. | Preserve R13, R14, input identity and the frame allocation through the fills and frees. Establish the level **again** at `35c9`. It has no new range test here. |

The six listed transfers to `3160` are `3b60, 3bd0, 3c2e, 3d2e,
3ed7, 4070`. The second is the JMP, outside the survey candidate
set. At `7e10` the only listed external arrival is `35cd`.
The [frame checks](frames.tsv) also enumerate external entries to
the scoring routines and leaves. There are no recorded transfers
from outside these intervals to an interior instruction. Unvisited
padding before the entries cannot rule out an omitted edge.

The [capacity source][widths] lists exactly 21,25,…,177 for
versions 1–40. The bound is supported by matched source hashes in
the build input receipt, the [constant declaration][maximum], symbol,
map and the two matching addressing expressions. That is stronger
than inferring a limit from example outputs. It is a source-to-image
premise. The listing projects target qwords but provides no equivalent
dump of all 40 capacity words or the initial direction/bit pair loaded
from `1b528` at `33cb`.

The [source frame constructor][create] allocates then zeroes.
The optimized listing calls `calloc` with w² and one. The
[frame filler][fill] uses a caller-local structure beginning at
RSP+0x60, with base at +0x68 and coordinates at +0x70. The
[raw owner][raw] frees the data, error-correction storage, block
array and raw object. The listing loads +0x28, +0x30, +0x38 and
RBP for `349d/34a7/34b1/34b9`, consistent with those distinct
allocations. On the [source success path][encode] the frame survives
until the mask call. No direct R14 free precedes it on that path.
These observations do not prove that all earlier pointer stores
preserve the saved objects or that [every earlier call][rawnew]
has the necessary memory effects. A post-call register check alone
does not supply those facts.

## Test for circular reachability

The [graph observer](graph.cjs) reproduces all 22,109 candidate
bits set among 24,556 rows from the header, two initializers and
two TLS roots. The [survey semantics][survey] include guessed
continuations. Its 34 unknown transfers comprise 32 calls and two
jumps. Only 27 are candidate rows. The jumps `8fa3` and `12c2f`
are outside that set. Cutting both `7dd0` and `7e96`, **including
their continuations**, still reaches the first `7e96` in 21,380
rows. It reaches neither `7e9a` nor any of the eight entries.
The other table user `7dd0` is outside the candidate set but remains
an independent listed arrival at the leaves.

Next solve for possible returns from the empty set. RET supplies a
base case. A branch needs some returning successor. An ordinary
call needs a returning target **and** returning suffix for the
caller to return. Forward discovery may enter the callee even if
it has no return. Grant selected external summaries, keeping the
two sites cut. Exclude the terminating `_amsg_exit`, `abort`,
`exit` and `ExitProcess` from the IAT-return assumption. This
avoids the survey's spurious return through `140c`. Other initial
table edges remain provisional. A finite RET path need not be
feasible.

| [Graph variant](graph.tsv) | Rows | Unresolved sites left | First call reached |
|---|---:|---:|---|
| Five roots, no external returns | 601 | 4 | No |
| Add possible returns only at matching IAT service names | 6,067 | 6 | Yes |
| Allow all other nonterminal IAT returns | 20,974 | 10 | Yes |
| Also follow the initial writable local cell | 21,160 | 10 | Yes |
| Also assume unknown calls may resume | 21,323 | 26 | Yes |
| Start at `7e10`, no external returns | 19 | 0 | No |
| Start at `7e10`, nonterminal IAT returns | 52 | 0 | Yes |

The first local barrier without external summaries is the first
allocation at `7e3f`, through thunk `172f8`. The committed service
source gives a normal-success contract for this call. The global
result with matching names is deliberately generous about the other
services. It says nothing about arguments, actual return feasibility,
permission to skip failed calls or unmodeled callbacks.

The [344-edge route](route.txt) in that model goes through `13a9`
to `main`, then `17bda → 3be0`, `3c2e → 3160` and `35cd → 7e10`.
Its lines 100–122 expose a contradiction. `17413` zeros R14D.
No listed write intervenes before `17785` tests R14. Under
preserving returns the JE at `17788` must jump to `17b07`.
This route falls through instead. Reject the witness. That rejects
neither other paths nor the local induction.

### Challenge the six unknowns

It would be too strong to call six survey labels six feasible
entrances. The following are **sensitivity tests**. Grants add only
a local return, never an invented destination. Each run recomputes
possible returns from scratch. Count sites still unaccounted for under
its stated assumptions.

1. `11e6`, `8d3d`, `90ca` and `174dd` have candidate register
   producers at `11c8` (Sleep), `8d0e` (VirtualProtect), `90b6`
   (TlsGetValue) and `174d1` (the comparison service). Include
   `90cf` from `90bd` (GetLastError) when reached. The two LEAs
   at `87e0/87e7` both resolve to `26058`. Along that entry,
   `87f1` skips the empty range containing `8800`. These grants
   leave **three** sites, `124a, 90e1, 17901`. The latter two were
   hidden by earlier withheld returns.
2. The two read-only DIR64 fields at `1d230` and `1c540` and the
   TLS vector suggest the call through RAX at `124a`. They do not
   independently project both pointer contents. Grant its return,
   plus all 13 main calls immediately preceded by a load of RAX from
   RSP+0x38. This is a hypothesis about their effect, with no reliance
   on any other draft. **One** site remains, `90e1`.
3. `90e1` calls a pointer from a key-destructor node. Its two
   listed callers into `9090` are `924f` and `92d0`, on detach
   paths. The list head at `23e80` is in zero-fill storage.
   The fixed stores at `9157` and `91e8` are outside the survey
   and the candidate store at `92a0` clears it. Fixed references
   cannot exclude writes through aliases. Limit just the TLS roots
   to process attach (reason 1), keeping the later CRT reason-2
   return as a separate grant. This gives 6,108 rows and **zero**
   remaining unknowns.
4. Restore all other nonterminal IAT summaries and the writable
   initial cell in that last model. Four sites reappear. Grant three
   possible register returns in the lock code using the sources
   at `12b31/12b7e`. The remaining `2d85/2e8b` use R13 and
   have a candidate load at `2c74` from writable `18170`.
   Granting them too gives 21,226 rows with **zero** remaining
   unknowns. The zero depends on assumptions about the very storage
   that still needs proof.

In particular, stopping a search at an unresolved call can make the
rest of the graph look closed. Conversely a late return may expose
an incompatible predecessor. None of these variants licenses a new
edge. A future group proof could enforce a single validated entrance
and refuse uncertified arrivals without resolving every dead site.
Here the [actual ordered slots](slots.tsv) establish a local candidate
set. The archive supplies no complete certification of all origins,
callbacks, exceptional transfers and saved memory for this group.

## What Forge could consume at the pin

* [Discovery][cfg] queues a non-RIP memory call for bounded recovery.
  [Resolution][recover] invokes the [table recognizer][choose].
  This memory form takes the [reverse walk][reverse]. The first
  [backward expectation][prefix] is `LEA64r`. The immediately
  preceding non-padding instruction at `7e94` is `MOV32rr`.
  There is no count-header proof here. The
  [forward and cursor families][families] use register calls. Discovery may explore
  fallthrough to order diagnostics after a failed proof. That is
  separate from a validated return or an admitted target.
* Even with that recognition problem removed, the scoring sequence
  contains `CDQ` and `IDIV32r` at lines 7910–7911. Neither appears
  in the [integer decoder][integer] or the
  [result-register alternatives][result] used by [lowering][lower].
  `CDQE` is a different operation. This is a source-level check of
  two specific gaps. No new forms or coverage claims are proposed.
* Of 74 eager slots, 36 import names match registered
  [services][names] and five match [CRT data names][cells], including
  `__argv` at this revision. A matching name is not full binding
  evidence. [Executable validation][eager] visits every descriptor
  and slot. These facts alone rule out inferring whole-image
  readiness from the loop.

This study issued no compiler request. It cannot report which
diagnostic would surface first, a new application admission,
translated execution or any change in the status of earlier blockers.

[manifest]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/research/application-workloads/a2-1/evidence/SHA256SUMS
[versions]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/qrinput.c#L1112-L1135
[widths]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/qrspec.c#L43-L96
[maximum]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/qrspec.h#L34
[create]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/qrspec.c#L426-L442
[fill]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/qrencode.c#L287-L350
[raw]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/qrencode.c#L180-L187
[rawnew]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/qrencode.c#L109-L145
[encode]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/tests/differential/workloads/qrencode/upstream/qrencode.c#L431-L515
[survey]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/research/application-workloads/a2-1/inventory.md#L112-L154
[cfg]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/cfg.cpp#L605-L620
[recover]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/recovery.cpp#L575-L605
[choose]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/bounded_table.cpp#L631-L656
[reverse]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/bounded_table.cpp#L211-L229
[prefix]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/bounded_table.cpp#L111-L125
[families]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/docs/program-architecture.md#L152-L162
[integer]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/integer.cpp#L111-L138
[result]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/operands.cpp#L236-L260
[lower]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/lift.cpp#L514-L565
[names]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/runtime/include/forge/service_signature.h#L639-L689
[cells]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/executable.cpp#L150-L166
[eager]: https://github.com/RecastIR/forge/blob/1e8854cc04bb43bbf8135111134e9787d9ce0c73/compiler/src/lift/executable.cpp#L274-L292
