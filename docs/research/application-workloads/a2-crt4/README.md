# A2.CRT.4 — Checked byte search and qrencode recovery

**One more import resolves in each image. No new application call edge was
published.** The [managed and standalone service](../../../runtime-architecture.md#checked-msvcrt-byte-search)
returns a borrowed 64-bit guest address. Both size-option consumers work in
a focused host fixture. The [two downstream stores](stores.md) have
conditional bounds. Recovery still lacks a preservation proof for
`getopt_long`.

[Checks and replay](replay.md) · [Windows comparison](replay.md#opt-in-windows-comparison) ·
[Historical site ledger](../a2-rec3/getopt-writes.tsv) · [Earlier frame proof](../a2-rec3/frame-stores.md)

## What the callers do

The [source](../../../../tests/differential/workloads/qrencode/upstream/qrenc.c#L76-L103)
supplies `ho:r:l:s:v:m:d:t:Skci8MV` and option record 4, `size`, with
a required argument, null flag and value 115. The
[managed fixture](../../../../tests/unit/runtime_process.cpp) registered
the Debug slot alongside the integer imports. Both wrong export case
(`strchR`) and wrong DLL (`ucrtbase.dll`) failed, leaving registration retryable.

| Input | Observed in the host fixture | Corresponding decoded Debug use |
| --- | --- | --- |
| Short option string, search `s` | Offset 7, following byte `:` | `dbba` returns a pointer. `dbc8` loads byte +1. `dbdf/dbe2` select the argument path. `dce8` uses attached bytes or `dfa1` stores the next argument. |
| `size=0`, search `=` | Offset 4. Reading at +1 gives `0`. `atoi` gives zero, then 7 after changing that byte to `7`. | `d681` returns the separator. `d695/d699` compute the suffix and the four-byte name length. `d831` stores the suffix as `optarg`. |
| `size`, search `=` | Zero result. `strlen` gives 4 and searching for NUL gives offset 4 at the last readable byte. | `d878` gets the length. `d90a/d919` load and store the next vector element. A null sentinel takes the missing-argument path before either parser store. |

An accepted `size` sets the index to 4. The null flag skips `d85e` and
leaves EAX = 115. `db81` or `df6c` transfers EAX to EBX, `dd7b` copies
it back and the wrapper preserves it. `42a8` saves the result.
Only entry 115 in the 119-entry switch at `3beb` selects `3c50`.
The relocated reference at `21380` points at `optarg` (`27f30`).
`3c57/3c5a` load it into RCX for `atoi` at `3c5d`. Zero fails the
positive test at `3c6e/3c70` in the [size arm](../../../../tests/differential/workloads/qrencode/upstream/qrenc.c#L1246-L1277).
This is a decoded explanation. No parser, application or error message ran.

The [synthetic PE](../../../../tests/integration/test_local_call.py)
uses a direct thunk, tests RAX, forms RAX + 1 and calls `atoi`.
The [static IR check](../../../../tests/unit/local_call.cpp) observed
RCX and 32-bit EDX, the bridge status guard, the 64-bit output
load into RAX and the 64-bit suffix passed in RCX at two image bases.
Changing the import to `strchR` failed at its own slot. Moving a correct
`strchr` before the writable-cell load also failed, on unproved effects.

## Measured recovery

The two [pinned inputs](../../../../tests/differential/workloads/qrencode/images.json)
were read at their original entry `0x14d0`, preferred base `0x140000000`.
[Baseline #148](https://github.com/RecastIR/forge/pull/148) is
`7338bcf6262fe4d4a931df82251063538fbad463` on
[#146](https://github.com/RecastIR/forge/pull/146) at
`fab92031d5f4a6d3765a818e89fe86d8411b059b`.
The checked adapter is `8436d6b8`. The measured candidate including
the fixtures is `5cce8b13db9c9d35b8ca42a06b1cae1618a8900c`.
The compiler recovery sources match exactly.

| Layer | Debug | Release |
| --- | --- | --- |
| Catalogue at both revisions | 35 services + 5 data → 36 + 5 of 74. Only `29490` changed. | Same counts. Only `25490` changed. |
| Staged `strchr` resolutions | 0 → 5 through `1b0c0` | 0 → 5 through `17330` |
| Successful binding callbacks | 48 → 48 | 4 → 4 |
| Ordered partial group, unchanged | 5 bodies, 15 single-target guest records, 17 external | 18 bodies, 16 single-target guest records, 17 external |
| Published `strchr` calls | 0 → 0 | 0 → 0 |

All RVAs in these tables are hexadecimal. The [comparison](entry.py)
reconciles the named eager imports with both archived arrays, the five
[CRT data exports](../../../../compiler/src/lift/executable.cpp) and the
actual slot bytes. Only DLL names fold case. Historical catalogue flags
remain as recorded. The service array grew from 48 to 49 entries.

| Debug caller and site | Release caller and site | Role |
| --- | --- | --- |
| `d630 / d681` | `98a0 / 98f1` | Find the first `=` in the long token |
| `d9d0 / db59` | `9c40 / 9dc9` | Test a short candidate in long-only mode |
| `d9d0 / dbba` | `9c40 / 9e2a` | Find the short character and inspect its following byte |
| `d9d0 / dc6c` | `9c40 / 9edc` | Test whether a lone dash can be an option |
| `d9d0 / dcad` | `9c40 / 9f1d` | Inspect the dash entry on the option path |

The roles above follow the Debug decoding. Each direct call in
[staging](../../../../compiler/src/lift/recovery.cpp) changes from a
deferred unsupported-import error to `forge_rt_msvcrt_strchr`.
`hasImportReturn` changes from 0 to 1 and `preservesImage` remains 0.
The two callers lose their deferred failures but retain their return
evidence. Direct thunks bypass the ordinary binding callback. Staging
can continue after a deferred failure. The set of decoded steps did
not grow.

| Snapshot | Bodies / steps | Bound sites | Deferred site errors |
| --- | ---: | ---: | ---: |
| Debug at `3c88` proof | 24 / 1,303 | 32 → 37 | 16 → 11 |
| Debug after return discovery | 188 / 12,306 | 228 → 233 | 119 → 114 |
| Release after return discovery | 71 / 3,710 | 61 → 66 | 33 → 28 |

Both original diagnostics, all callback rows and all partial-group rows
matched byte for byte across revisions. Both refusals are
`LIFT_UNSUPPORTED_CONTROL_FLOW` on `CALL64r`.

* **Debug** stops in `main` (`3b7e`), block `3c76` at `3c88`.
  The load `3c81` reads the writable cell `[1c1e0,1c1e8)`. Its initial
  target `1aa50` still lacks preservation across `getopt_long` at `42a3`.
  `atoi` at `3c5d` remains published. There is no admitted `3c88 → 1aa50`
  edge, continuation `3c8a` or published nested `__iob_func` at `1aa57`.
  The latter two instructions do appear later in staging. The warning
  helper has independent direct calls to `1aa50`.
* **Release** stops in `17400`, block `178eb` at `17901`. The
  [stack reload](../a2-rec2b/README.md) at `178fc` supplies neither a
  same-block RIP-relative LEA nor a guarded read-only pointer chain.
  `_stricmp` at `174dd` is still observed before ordered publication.
  The refused call contributed no edge.

The [offline graph](handoff.py) starts with the original 687 instructions
in seven Debug bodies. Cutting the historically unsupported continuations
gives 369 reachable instructions and 287 on structural routes back to RET.
Changing only the five `strchr` continuations gives **663 / 607**,
including both stores on return routes. This deliberately allows both
branch arms, ignores other unsupported instructions and assumes successful
calls. It measures neither extra recovered steps nor feasible executions.

## Decision and scope

Keep the existing checks for IAT conflicts, checked live loads,
full-width guards, all predecessors and origins, revalidation, and
[work limits](../a2-rec3/frame-stores.md#returns-charged-work-and-graph-growth).
The prefix still has its 256-position / 256-edge limits and eight-replay
ceiling. No guest-call summary, instruction claim, CPU-D9 selection,
admission, qualification, hosted run or redistribution change follows.
[#129](https://github.com/RecastIR/forge/pull/129) and
[#133](https://github.com/RecastIR/forge/pull/133) stay frozen.
[#132](https://github.com/RecastIR/forge/pull/132) stays failed.
All holds, quarantines and resource claims remain in force.

**Next action** — Establish which incoming paths at `42a3` can supply
and retain the same live allocation, saved pair and sentinel across the
initialization calls and loop re-entry. Refuse any path with unknown
effects or an independent origin. The larger loop, `color_set`, startup
writes, TLS, warning imports and Release target proof remain open.
