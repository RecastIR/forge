# Admission at qualified main

**Both original PEs stop in REC during executable recovery of upstream main.**
The primary evidence is the first JSON line of [Debug](evidence/Debug.jsonl) and
[Release](evidence/Release.jsonl). The second line in each is the compiler's
`forge.compilation-profile.v1`. Bind by configuration to the
[PE identity manifest](../../../../tests/differential/workloads/qrencode/images.json).
The profile records successful parsing and discovery, then failed recovery.

| Real invocation | Debug | Release |
|---|---|---|
| Strict inspection without configured DLLs | 3, `DLL_NOT_FOUND` for msvcrt.dll | same |
| Enriched function analysis | 0, no findings | same |
| Executable lift | 1, `LIFT_UNSUPPORTED_CONTROL_FLOW` | same |
| Entry recovered / group complete | true / false | true / false |
| Function / block / instruction RVA | 3b7e / 3bca / 3beb | 17400 / 1746f / 17478 |
| Partial calls / unresolved calls / tail transfers | 1 / 11 / 0 | 12 / 3 / 3 |
| Partial execution imports / initializer tables | 12 / 2 | 14 / 2 |
| Independent layout check | 1, executable requires TLS initialization | same |

[Observer](observe.cpp) calls the actual parser-free CLI `executeLift` with
`executable=true`, default load base and target, JSON diagnostics and profiling.
It uses the same inspect, analysis and rendering implementations. The reduced
Linux build omits CLI11 parsing and has no configured Apple publication toolchain.
There is no selected RVA, patched input, fabricated provider or relaxed guard.
Strict dependency search is a separate observation. No IR or native product
was published. The independent layout probe invokes `validateExecutableLayout`
on the parsed original image at its preferred base. It does not advance or
replace the failed translation.

## First failure

Both diagnostics give stage `lifting`, category `unsupported`, opcode `JMP64r`,
bytes `ffe0` and reason `unsupported control transfer: unrecognized relative
jump-table dispatch`. The [current recognizer](../../../../compiler/src/lift/jump_table.cpp)
requires a contiguous RIP-relative LEA, signed indexed load and ADD leading to
the jump, with a bounded index. Both producers differ.

* **Debug.** After `getopt_long` at `42a3`, the loop tests for -1. At `3bc0`
  the unsigned bound is `[rbp-1ch] <= 76h`. On fallthrough the code reloads
  EAX, forms the scaled offset separately, materializes table `1f278`, loads
  a dword, sign extends with CDQE, rematerializes the base in RDX and adds.
  The default edge is `4246`.
* **Release.** RDI is established at `17424` for table `1ae80` before the
  getopt loop. The call at `17458` returns the index in EAX. After -1 and
  unsigned bounds checks, `1746f` zero-extends by self-move, `17471` loads
  the signed displacement and `17475` adds RDI. The default edge is `17976`.
  Nonvolatile preservation and all loop predecessors matter.

Both tables have 119 signed entries and 20 distinct destinations. For example
`t` maps to `3e5a / 174c0`, `m` to `3da8 / 1755e`, `l` to `3d02 / 175a8`,
`8` to `416d / 17722` and `V` to `4227 / 176f1`. Index zero maps to
`4270 / 17448`. Keep all slots, including repeated default targets. These
data explain a necessary correction. No later first rejection has been observed.

## Independent loader and binding findings

Both PEs have static TLS and a reachable entry handler. The
[executable checks](../../../../compiler/src/lift/executable.cpp) validate layout
before reachable handlers and eager imports, after recovery. Layout fails in
isolation. The handler rejection follows from the recorded entry scope and
current policy. The import findings below are descriptor facts combined with
the current catalogue, independent of graph completion.

Each PE requires all 74 eager slots. The raw `context.load_imports` records every
name, IAT slot, descriptor, delay/bound flag and catalogue disposition.
The KERNEL32 and MSVCRT IAT starts are `292a0 / 252a0` and `29328 / 25328`.
Thirty services (11 + 19) and four MSVCRT data exports (`_acmdln`, `__initenv`,
`_fmode`, `_commode`) have catalogue entries. A catalogue hit leaves slot
stability, argument/state semantics, lifetime and execution evidence outstanding.

| Owner and missing surface | No catalogue binding in either PE |
|---|---|
| RTP/Win32 environment and conversion | `GetEnvironmentVariableW`, `IsDBCSLeadByteEx`, `MultiByteToWideChar`, `WideCharToMultiByte` |
| ARCH/PE and RTP exception entry | `__C_specific_handler` |
| CRT data and synchronization | `__argv`, `_lock`, `_unlock` |
| CRT locale and characters | `___lc_codepage_func`, `___mb_cur_max_func`, `islower`, `isspace`, `isupper`, `isxdigit`, `localeconv`, `tolower` |
| CRT numeric and string conversion | `_stricmp`, `atoi`, `strchr`, `strerror`, `strncat`, `strncpy`, `strtol`, `strtoul`, `wcslen` |
| CRT storage | `memmove`, `memset`, `realloc`, `_strdup` |
| CRT streams and diagnostic I/O | `fclose`, `feof`, `fopen`, `fprintf`, `fputc`, `fputs`, `fread`, `getc`, `perror`, `ungetc` |
| CRT signal state | `signal` |

The first missing descriptor-order slots are `GetEnvironmentVariableW` at
`292b0 / 252b0` and `___lc_codepage_func` at `29328 / 25328`. `__argv`
is data at `29338 / 25338`. An application-level absence of file input does
not eliminate eager file API bindings. No no-op stubs, broad filesystem work
or dynamic provider loader are justified by this list.

## Remaining graph, CPU and runtime exposure

* The ledger deliberately leaves non-adjacent register producers open. Examples
  include the startup Sleep loop, the CRT TLS call, the empty initializer cursor,
  runtime relocation protection, math/signal callbacks, key destructors and dtoa
  locks. Release adds two R13 stream calls in structured mode and 14 RAX calls
  in main consistent with `_stricmp` loaded at `174d1`, spilled at `174d8` and
  reloaded from `[rsp+38h]`. Prove the reaching value across all paths first.
  The independent ledger's unknowns differ from Forge's partial worklist.
* Release recovery already records the CRT TLS reason and empty pseudo-relocation
  branch proofs and bounded constructor/TLS tables. The Debug partial result
  cannot inherit those proofs. The remaining 17 relative jumps per image and
  indirect mask dispatch require their own recovery dispositions.
* The [linear survey](inventory.md#reading-the-instruction-and-transfer-ledgers)
  checks the integer, stack, NOP and result-register classifiers. To reconcile
  `other` with [Translator::lower](../../../../compiler/src/lift/lift.cpp),
  separate four `STOSQ` rows (`f3 48 ab`), two `XCHG64rm` rows and one
  `LOCK_PREFIX` plus `CMPXCHG64rm` pair per PE. These have specialized paths.
  The 44 / 65 `NOOP` rows are all `66 90`. The current
  [prefix check](../../../../compiler/src/lift/cfg.cpp) excludes that encoding.
  Padding after an unconditional transfer may never enter the recovered group.
* The remaining **705 sites in each PE** have no ordinary lowering match
  (96 / 95 distinct MC opcode names). Of these, 688 / 684 are static candidates.
  Reproduce by filtering `inventory.tsv` to `classifier=other`, excluding exactly
  the five names above, then checking `static_candidate`. The first by address
  in both is `TEST8mi` at `12fd`, testing bit zero of `[rsp+5ch]`. The branch
  at `12f6` can bypass it. This source-level comparison assumes an ordinary
  emitted step. Earlier prefix checks, specialized call handling and path
  proofs can change what reaches emission. No full-group or CPU-D9 result exists.
* Concrete computation examples include Debug `AND8rm` at `50a7`, `SHR8m1` at
  `50b7` and `IMUL32rm` at `3038`. Release has `MOVUPSmr` at `3173`,
  `MOVDI2PDIrr` at `3235`, `PUNPCKLDQrr` at `324b`, `MOVPQI2QImr` at `3255`,
  `CDQ / IDIV32r` at `7ec1 / 7ec2` and `TEST8mi` at `2757`. These require
  exact data widths, memory faults, flags or SIMD state, extending beyond
  [A1's immediate multiply](../a1-cpu1/README.md) and
  [five memory forms](../a1-cpu2/README.md). Other linked code includes x87,
  floating conversion and scanning operations. The ledgers do not prove their
  execution by any case.
* The external Wine observations establish runs of the Windows programs under
  Wine only. No dynamic dependency or instruction trace, native Windows reference,
  Darwin translation, resource settlement proof for Forge, or comparison exists.
