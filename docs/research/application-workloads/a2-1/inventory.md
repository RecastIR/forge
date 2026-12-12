# Executable inventory

All addresses below are hexadecimal RVAs in the [frozen pair](../../../../tests/differential/workloads/qrencode/images.json).
Numbers separated by a slash are Debug / Release. Evidence paths are relative to
[receipts.tar.xz](evidence/receipts.tar.xz). The PE header is the sole application entry.

## Image and loader surface

Both are AMD64 PE32+ console images at `140000000` with 4 KiB section alignment,
512-byte file alignment and zero COFF timestamp. There are 19 sections in each.
`analysis/<config>/inspect.out` lists every section, permission, relocation and directory
as observed by Forge. Compare `gnu-image.txt` and `llvm-image.txt` for the independent
reports, including debug sections, base relocations and every unwind operation.

| Range | Debug RVA, decimal virtual bytes | Release RVA, decimal virtual bytes | Access |
|---|---|---|---|
| .text | 1000, 106952 | 1000, 94120 | RX |
| .data | 1c000, 496 | 18000, 384 | RW |
| .rdata | 1d000, 19360 | 19000, 19456 | R |
| .pdata | 22000, 3852 | 1e000, 3000 | R |
| .xdata | 23000, 3788 | 1f000, 3064 | R |
| .bss | 24000, 19008 | 20000, 18976 | RW |
| .idata | 29000, 2572 | 25000, 2572 | RW |
| .CRT | 2a000, 96 | 26000, 96 | RW |
| .tls | 2b000, 16 | 27000, 16 | RW |
| .reloc | 2c000, 252 | 28000, 248 | R |

Images occupy 565248 / 475136 bytes. The exception directories yield 321 / 250
function records. There are 99 / 98 DIR64 writes and 3 / 2 ABSOLUTE padding entries.
The first DIR64 points into the constructor list in .text. Preserve initialization
before final permissions. No load configuration, CLR, delay or bound imports were seen.
The entry has a C-specific handler. Its single scope spans `[14d4,14e7)`, with
filter `cc80 / 8ef0` and continuation `14e7`. The handler thunk is `c410 / 8680`
and the scope table is `23054 / 1f054`. Discovery alone does not implement dispatch.

## From loader to process completion

1. The TLS directories at `20500 / 1c560` specify an eight-byte template, zero extra
   fill, an index cell at `27e2c / 23e0c` and callback vector at `2a038 / 26038`.
   Initial order is `__dyn_tls_init` at `c540 / 87b0` followed by `__dyn_tls_dtor`
   at `c510 / 8780`. Loader notifications and the subsequent CRT call with reason 2
   at `124a` have distinct roles. No process-attach or detach trace is inferred.
2. `mainCRTStartup` at `14d0` selects a console application and calls
   `__tmainCRTStartup` at `1180` from `14e1`. Its lock path reads `GS:[30h]`,
   uses locked compare/exchange at `11ec` and can call Sleep via R12 at `11e6`.
   On a fresh startup the C initializer call at `1494` precedes the C++ table
   at `142a` despite their address order. The tables start at .CRT+18h and .CRT+0
   respectively and each spans 16 bytes. The non-null initial targets are
   `pre_c_init` at `1010` and `pre_cpp_init` at `1130`.
3. `__getmainargs` at `116e` supplies narrow argc, argv and environment pointers.
   Preserve the guest name and command-line quoting, code page, NUL terminators and
   null sentinel. The relocator at `c8d0 / 8b40`, filter registration at `1258`,
   invalid-parameter handling, floating-point reset and `_acmdln` access precede
   the writable argv copy. `1322` requests `8*(argc+1)` bytes. The loop uses
   `strlen`, `malloc` and `memcpy` at `1344/1350/1368` for each NUL-inclusive string.
   `__main` at `1383` runs the constructor path. The one initial table target
   `1b190 / 17f70` jumps to `__gcc_register_frame`. Account for the destructor
   cursor and `atexit` → `_onexit` registration even with an empty initial list.
4. `13a9` calls upstream `main` at `3b7e / 17400`. MinGW `getopt_long` at
   `e030 / a2a0` consumes real argc/argv, optstring, option records and long-index
   pointer. `getopt_internal` can query the environment at `dc20 / 9e90`.
   `warnx` can reach `__p___argv`, which reads the DLL data binding through a
   reference cell. Do not collapse it into the application's copied argv.
5. The ordinary encoding path uses `QRcode_encodeString` at `56ee / 3be0` or
   `QRcode_encodeData` at `5880 / 3db0`. The code allocates input lists and
   bitstreams, partitions data and error correction blocks, builds a frame, and
   selects the lowest-penalty mask. The normal mask loop calls through eight
   pointers at `b838 / 7e96`. The Debug table at `1c040` is writable, while
   Release places it in read-only .rdata at `1c320`. Mutation, relocation and
   ownership must be proved before treating initial pointers as final destinations.
6. `writeASCII` at `2f5b / 2600` obtains stdout, allocates a row of
   `2*(width+2*margin)+2` bytes, writes doubled space or hash characters and LF
   through `fputs` and explicitly closes the stream at `318a / 27fd`. Row and QR
   objects must be retired. Diagnostic paths use MinGW's local `fprintf` wrapper
   calling `__mingw_vfprintf` at `15a5 / 1668`, plus imported stream operations.
   The DLL import named `fprintf` is a distinct dependency. Empty input reaches
   application failure handling with errno-dependent `perror`.
7. Success returns zero from main. The CRT stores EAX at `13b4`, checks managed
   state and on the unmanaged path calls `exit` at `14a8` with the result in ECX.
   Usage and argument failures can call `exit` directly. Keep alternate `_cexit`
   and fatal paths separate. Observe registered handlers, flushing, explicit
   close, process status, EOF, observer completion and resource retirement
   independently. Wine supplies exterior observations only.

## State and memory bounds

The Windows ABI passes the first four integer/pointer parameters in RCX, RDX, R8
and R9. Preserve 32 bytes of shadow space, the return slot, 16-byte call alignment
and nonvolatile registers. Entry reserves 40 bytes. The CRT saves five GPRs and
subtracts 144. Main saves two / eight GPRs and subtracts 104 / 88. Including
two pushed return addresses this puts the post-prologue main RSP 360 / 392
bytes below entry RSP. The fifth getopt argument is written to `[rsp+20h]`
at `4295 / 17448`. Release also spills XMM6 at `3173`.

Both headers reserve 2 MiB stack and 1 MiB heap with 4 KiB initial commits.
These are loader requests, not peak usage or hard heap limits. There are eight
direct calls per image to `___chkstk_ms` at `d490 / 9700`. The relocator calls
it at `c929 / 8b99`. Other callers are scan and format helpers. The probe walks
in 4 KiB steps and touches memory below RSP before caller adjustment. Keep
bounded backing, guard and fault behavior explicit. Full path maxima remain open.

The four encodes have at most 11 payload bytes, observed symbol widths 21 or 25
and row buffers of at most 60 bytes. Two mask scratch arrays each require at most
625 bytes for these symbols. Other allocations include frame and QR ownership,
growing bitstream storage, formatting temporaries and process-lifetime CRT data.
Retain writable option state, zero-filled globals, initialized GF lookup tables,
heap provenance and cleanup on partial allocations. Exact peak live allocations,
callback depth and complete stack high-water marks were not measured.

## Reading the instruction and transfer ledgers

`analysis/<config>/inventory.tsv` joins LLVM MC opcodes, operand text, potential
load/store effects, implicit register uses (`+`) and definitions (`=`), original
RVAs, lengths, labels and ordered targets. Labels follow objdump and may be local
symbols. Use `analyze.out` and the linked map for function ownership. MC flags
are conservative metadata. Explicit operands, call/return stack effects, flag
definedness and prefix semantics also matter. In particular MC splits LOCK from
the following CMPXCHG. Forge combines that pair in CFG discovery.

| Observation | Debug | Release |
|---|---:|---:|
| Linear rows before the constructor list | 28,239 | 24,556 |
| Distinct MC opcode names | 247 | 249 |
| Direct calls / register calls / memory calls | 1,312 / 112 / 22 | 1,232 / 32 / 94 |
| Direct control transfers including branches | 5,204 | 4,906 |
| Initial relative-table slots over 18 sites | 546 | 545 |
| Initial pointer slots over five sites, with repeated uses | 25 | 25 |
| Static candidate rows | 26,167 | 22,109 |
| Unresolved indirect sites, all / candidate | 18 / 11 | 34 / 27 |
| Other classifier rows / distinct opcodes | 757 / 101 | 778 / 100 |

[Go projection](../../../../tools/qr-inventory/main.go) verifies the PE digest and
matches each objdump instruction's bytes and length to its mapped address. It
excludes constructor/destructor data starting at `1b1a0 / 17f80`, including the
14 undecodable tail bytes per image. The prefix still includes alignment, thunks
and potentially dead instructions. The [reviewed table inputs](tables.tsv) come
from disassembled bounds, register producers and linked symbols. Signed 32-bit
entries are relative to the table base. Absolute entries are preferred-base VAs.
Every projected target starts a decoded row. This establishes neither a unique
incoming definition nor permission to translate it.

The survey starts from the header, two initializers and both TLS callbacks,
follows direct transfers, both conditional successors, call continuations and
the indicated initial tables. It assumes calls may return, including exit paths,
and does no path feasibility analysis. A missing edge stops exploration through
that target. Both overcounting and omissions are possible. `static_candidate=false`
means unestablished. No individual instruction has a dynamic execution claim.

`IAT` is a RIP-relative slot in the PE's IAT range. `IAT-load` identifies an
adjacent candidate load. `initial-iob` identifies the local writable
`__imp___acrt_iob_func` cell at `1c1e0 / 18170`, outside the IAT, pointing to
`1aa50 / 16cc0` which calls `__iob_func`. The address check matters particularly
for 34 Release calls. `unknown` retains unproved register or memory destinations,
including cases for which Forge already has partial evidence. See [readiness](readiness.md).
