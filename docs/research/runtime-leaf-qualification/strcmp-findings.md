# String probe findings and reproduction

These are the host/source and independent-PE parts of RTP.2a. The [main
report](../runtime-leaf-qualification.md) owns the integrated decision and Forge
results. [RTP.1a provenance](../runtime-component-sourcing/provenance-leaf.json)
owns the source revision, source digest and licensing record; this probe does
not create a competing upstream inventory.

## Examined return profile

The retained reference is the complete 65,590-case valid-string corpus for
Windows Server 2022 Datacenter build 20348.5870, system `msvcrt.dll` version
7.0.20348.5756, SHA-256
`dde047f12a6b954773284e058631d9939ed1ef1d0f853d4343c320774129ab6e`.
The original [capture](../runtime-component-sourcing/windows-reference.json)
remains unchanged. Its MSVCRT `strcmp` contract passes two Windows x64 guest
pointers in RCX/RDX and returns the signed 32-bit integer in EAX. The
[shared signature](../../../runtime/include/forge/service_signature.h) remains
the production authority.

The new script imports the original corpus generator. Before calling any
candidate, it verifies the original producer hash using the recorded LF/CRLF
rule, producer commit agreement, complete ordered input digest, case count and
complete Windows result digest. The independently generated sign-normalized
byte sequence is used for exact per-case comparison only after matching that
captured full-vector digest. This is replay against retained Windows evidence,
not a new Windows execution.

## Linux and Darwin native execution

The [Linux receipt](strcmp-linux.json) records Linux x86_64/GCC 14.2.0 and the
[Darwin receipt](strcmp-darwin.json) records actual macOS ARM64 execution, not
cross-compilation. The Darwin host was macOS 26.7.2, Darwin 25.6.0, with Apple
Clang 21.0.0 and macOS SDK 26.5 build 25F70. Each receipt records source and
harness hashes, compiler flags, result-vector digests, artifact identities,
guard observations, negative controls and sanitizer coverage. The final Darwin
receipt comes from [run 47597745294](https://github.com/RecastIR/forge/actions/runs/47597745294),
[job 145918604671](https://github.com/RecastIR/forge/actions/runs/47597745294/job/145918604671),
source `3208f7dc577832e926859eddbbc4d194c8906471`. Its complete result vectors,
guard JSONL bytes and negative-control outcomes reproduce the earlier corrected
Darwin capture. Native artifact hashes are recorded for each producing build;
Darwin binary reproducibility across hosted captures is not claimed.

The Linux symbol resolved to the hashed system `libc.so.6`. Darwin's symbol
resolved through `dlsym`/`dladdr` to `/usr/lib/system/libsystem_platform.dylib`;
the readable file's SHA-256 was
`1468b4750e0fe21a79a9ac35dd33b7157b213e27fa4540b2d9b9356130b48566`.
This is a resolved-image path and file identity, not a reconstruction of every
byte loaded from the Darwin shared cache.

Both O0 and O2 produced the following results in **each** native environment:

| Candidate | Exact differences from retained Windows | Sign differences | Host errno changes |
| --- | ---: | ---: | ---: |
| Pinned musl scalar source | 64,797 / 65,590 | 0 | 0 |
| Musl plus explicit sign normalization | 0 / 65,590 | 0 | 0 |
| Dynamically resolved native `strcmp` | 64,797 / 65,590 | 0 | 0 |
| Native `strcmp` plus explicit sign normalization | 0 / 65,590 | 0 | 0 |
| Complete-string staging plus normalized musl | 0 / 65,590 | 0 | 0 |

The last row is a negative implementation. Its ordinary return values pass,
but its memory behavior fails the incremental-access comparison below. This
prevents a return-value-only result from masquerading as bridge qualification.

Inputs cover all byte pairs, high-bit bytes, empty/equal/prefix cases, long equal
prefixes and ignored bytes after NUL. The ordinary corpus uses runtime-owned
buffers and separately compiled source. `-fno-builtin`, `-fno-lto`, the renamed
musl symbol, and a `dlsym`-resolved function-pointer call prevent accidental
builtin or host-library substitution. Inspection of the O0/O2 object and shared
library confirmed byte-load source loops, calls to `rtp_musl_strcmp`, and indirect
calls through `host_compare`. Darwin's adapter disassembly contains actual `bl`
calls to the scalar body and `blr` calls to the resolved host function at both
optimization levels. The disassembly text hashes match the receipts. This
inspects the source body and original adapter, not the host libc implementation.

**These native calls use host-owned buffers.** They do not cross Forge's
service boundary, borrow from a Forge guest mapping or qualify direct forwarding
of guest addresses. The actual Forge checked-service probes and independently
translated-body attempt have separate receipts and stage classifications in the
[main report](../runtime-leaf-qualification.md).

## Boundary and fault experiments

Each optimization in each native environment executes 435 isolated child cases:
87 per candidate. The Linux [O0](strcmp-linux-guards-O0.jsonl) and
[O2](strcmp-linux-guards-O2.jsonl) and Darwin
[O0](strcmp-darwin-guards-O0.jsonl) and [O2](strcmp-darwin-guards-O2.jsonl)
records retain every case. The exact Darwin receipt keeps its original
`guards-O0.jsonl` / `guards-O2.jsonl` artifact names; the committed copies add the
`strcmp-darwin-` prefix and match the recorded hashes byte for byte. Each child
owns two independent anonymous mappings,
with two accessible pages between inaccessible pages. Inputs become read-only
before comparison. The 83 valid cases per candidate comprise:

- Eighty independent boundary placements: five lengths and the Cartesian product
  of left gaps `{0, 1, 7, 31}` and right gaps `{0, 3, 15, 63}`. Lengths include a
  prefix longer than one host page, so reads cross an accessible page boundary.
- A first difference immediately before a valid final NUL near the guard.
- Identical pointers and overlapping, unaligned read-only strings.

Every valid case returned the expected sign. Musl raw results also matched the
unsigned-byte difference; explicitly normalized variants matched the selected
Windows integer profile. No returning case changed the C-measured errno sentinel
12345.

Four cases per candidate deliberately lack a reachable NUL and therefore lie
outside the valid C-string domain. They characterize access behavior only:

| Invalid-input case | Musl raw/normalized and host raw/normalized | Full-string staging |
| --- | --- | --- |
| Unequal bytes at the last accessible byte | Returned the expected sign | Faulted |
| Unequal first byte with a later inaccessible region | Returned the expected sign | Faulted |
| Equal prefix reaches inaccessible left input | Faulted | Faulted |
| Equal prefix reaches inaccessible right input | Faulted | Faulted |

Linux reported signal 11 for these faulting children; Darwin reported signal 10.
These are the actual host termination observations, not Forge tagged faults or
Windows exception-code equivalence.

The staging implementation uses volatile reads to determine both complete
lengths before allocating and copying. Its additional reads are observable as a
fault while incremental comparison has already determined a result. This is a
negative control for preserving Forge's current incremental checked-access
behavior. It does **not** establish a universal Windows compatibility obligation
for invalid C inputs. Corresponding fresh Windows characterization belongs to
the separate Windows evidence.

The guard test proves that these executions did not hit inaccessible pages; it
cannot detect extra reads within an accessible page, physical speculative
accesses, or exact operand access order. Distinct native backing allocations do
not qualify discontinuous Forge guest mappings. Guest address overflow and guest
last error belong to the actual Forge probe, not to forged native addresses.

## Fresh Windows and pinned Wine execution

The [fresh Windows receipt](strcmp-windows.json) re-executes the complete corpus
against the same system MSVCRT version/digest as RTP.1a. It also executes the
Windows-compiled musl variants in a native Windows harness. Both O0/O2 builds
report exact agreement for the selected MSVCRT, normalized musl and staged
negative; raw musl has 64,797 exact differences and zero sign differences.
Legacy MSVCRT errno, the harness's caller-CRT errno and Windows last error remain
unchanged over all corpus calls. The captured sentinel values are errno 173 and
last error `0x6a09e667`.

Each Windows variant/optimization additionally executes 35 valid boundary
placements and five deliberate invalid-input cases, 320 isolated processes in
all. Every returning boundary call preserved all three sentinels. Invalid equal
prefixes and inaccessible first operands terminated with `0xc0000005`. On both
invalid early-difference cases MSVCRT and incremental musl returned, while the
staging negative terminated with `0xc0000005`. These observations characterize
this Windows implementation; invalid C input does not define a universal CRT
compatibility requirement.

The [Wine string receipt](strcmp-wine.json) executes the **same hash-verified
Windows binaries**, separately from the Windows oracle, under Wine 8.0
(`Debian 8.0~repack-4`) in the existing pinned reference image. Its image identity
is `sha256:2e4f86fc501687235689be009200b71035bfb295dbda4aff4e876a4695f6e699`.
The mapped Wine `msvcrt.dll` file hash is
`3e11c9af5a4b04da3e6b6626f181233a583ce173ce74910da4aad9742fcb585f`;
Wine loader/native dependencies remain part of the image closure. The
[Wine aggregate receipt](wine-evidence.json) retains environment and image
identity separately from these function observations.

Both Wine optimizations reproduce the Windows exact result vector for Wine
MSVCRT and normalized variants, and reproduce the raw-musl 64,797 exact
mismatches with zero sign mismatches. All observed error-state sentinels remain
unchanged. The bounded Wine boundary subset has six valid and three invalid
cases per variant/optimization, 72 observations total. Its early-difference
staging controls and equal-prefix fault case agree in outcome with the Windows
characterization.

Wine's debugger wrapper returned host exit **zero even after a guest read page
fault**. The probe therefore requires a fixture JSON result for a normal return,
and records an explicit Wine read-page-fault diagnostic for a fault. It leaves
the guest exception code unknown instead of interpreting the wrapper's zero as
successful comparison or inventing a Windows exception status. Those diagnostic
classifications and limitations remain in the receipt. Wine agreement supports
this bounded comparison; the actual Windows capture remains the primary oracle.

## Source and integration assessment

The pinned musl source occupies seven physical lines. It compares through
native pointers, advances those pointers, and rereads the deciding bytes to
produce an unsigned-byte subtraction. C does not impose a left-then-right
evaluation order on the equality operands. The examined compiler configurations
emit scalar byte accesses, but that is a per-build observation.

Forge's current `compare` implementation in
[`msvcrt.cpp`](../../../runtime/src/compat/crt/msvcrt.cpp) instead obtains a
checked unsigned byte from the left buffer, obtains a checked byte from the
right buffer, returns either access failure immediately, then returns a
normalized integer after the first NUL or difference. Its checked operations
own guest-address overflow handling, permissions and the tagged fault. It does
not pre-scan strings and does not fast-path identical guest pointers.

| Route | Function-specific assessment |
| --- | --- |
| Existing checked implementation | Retain. It already expresses the selected return profile and current incremental guest-access contract. |
| Musl with guest-aware access | Changing ordinary pointer dereferences/increments into fallible checked guest reads and changing the return protocol rewrites the substantive seven-line algorithm. No meaningful implementation responsibility is delegated. |
| Native musl or host-library call | Defer integrated use until a qualified scope supplies the required access authority, contiguity, lifetime and actual implementation access footprint. The current byte-string signature alone does not establish that scope. |
| Complete-string staging | Reject as a blanket replacement of the current incremental access contract. It can fail after a decisive earlier difference. A route with separately justified complete readable input extents is a different contract. |
| Preserved Windows body | Useful body/ABI evidence; independent executable success must remain distinct from provider-DLL and multi-image execution. |

No production provider, dependency, adapter or service behavior was added. Host
reuse still needs result adaptation and the complete guest memory/state bridge.
Source-line reduction alone does not justify that burden. No performance claim
is made.

## Independent Windows executable

[`strcmp_guest.c`](strcmp_guest.c) builds an ordinary Windows x64 executable
around the separate, exact pinned musl scalar translation unit. Its custom entry
compares mutable image buffers, checks raw `-25` and normalized `-1`, and imports
only `kernel32.dll!ExitProcess`, returning exit code 42 on success. The O0/O2
commands, executable hashes, import inventories and instruction evidence are in
the Linux receipt. The O2 disassembly confirms a real call to the musl body and
an actual byte-load loop; it does not consist of a constant folded answer.

This is an independently linked single-image function-body specimen, not a DLL
relabeled to bypass admission. The Linux build is cross-compilation and object/PE inspection only. The separate
[Windows guest receipt](guest-windows.json) records actual O0 and O2 Windows
execution, both with exit 42 and the same executable hashes as the Linux
cross-build. The [main report](../runtime-leaf-qualification.md) records Forge's
separate attempt; neither successful Windows execution nor an independent
single-image translation establishes DLL-provider admission.

## Reproduction

Use the already acquired musl and LLVM-mingw inputs from
[RTP.1 acquisition](../runtime-provider-bootstrap/experiments.md#reproduction).
Verify the pinned archive digest before executing its tools. The new script
verifies the incorporated musl source against RTP.1a on every run. No download
occurs in a build or test.

```sh
python3 -B docs/research/runtime-leaf-qualification/strcmp_probe.py \
  --musl /absolute/path/to/musl \
  --cc cc \
  --toolchain /absolute/path/to/llvm-mingw-20240619-ucrt-ubuntu-20.04-x86_64 \
  --output build/tmp/rtp2a-string/reproduce
```

Omit `--toolchain` for native Darwin execution without the Linux cross toolchain.
Pass `--objdump "$(xcrun --find llvm-objdump)"` on Darwin to require an explicit
inspection tool. Darwin compilation and linking explicitly select the SDK
returned by `xcrun --sdk macosx --show-sdk-path` with `-isysroot`; the receipt
records its version and build. An explicitly selected disassembler failure aborts the probe;
the Linux negative check with `/bin/false` verified that no successful receipt
is produced. The receipt records the selected tool and version. Disassembly
covers the source object and original adapter, not inaccessible Darwin
shared-cache implementation bytes; host-library origin is recorded using
`dladdr` independently.
The same script builds and runs O0/O2 native source, dynamically resolved host
library, and guard probes. It emits `RTP2A_STRCMP_JSON=...`, `receipt.json`, full
`guards-O0.jsonl` / `guards-O2.jsonl`, artifacts and disposable command transcripts.
Every output directory must be new. `--sanitize` adds a standalone executable
with ASan/UBSan covering source and harness; its valid-byte corpus has 65,536
cases per variant, not the complete 65,590 Windows replay corpus.

The first local sanitizer attempt used `ASAN_OPTIONS=detect_leaks=1` and failed
with LeakSanitizer's fatal environment/ptrace diagnostic. The receipt preserves
that attempt and does not assert its underlying cause. The subsequent clean
ASan/UBSan run used:

```sh
ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 \
  python3 -B docs/research/runtime-leaf-qualification/strcmp_probe.py \
  --musl /absolute/path/to/musl --cc gcc --sanitize \
  --toolchain /absolute/path/to/llvm-mingw-20240619-ucrt-ubuntu-20.04-x86_64 \
  --output build/tmp/rtp2a-string/reproduce-sanitized
```

Both Linux optimization levels passed the explicitly instrumented source/harness
run; leak detection was disabled and host libc itself was not instrumented.
Darwin also executed the instrumented source/harness at both optimization levels,
65,536 valid byte pairs per variant, with zero semantic or errno differences.
Its actual sanitizer command transcripts contain no stderr diagnostics. Darwin
used its default sanitizer environment; no separate leak-sanitizer capability is
inferred from those successful runs. Deliberate
guard faults were exercised separately by uninstrumented child isolation. The
clean replay reproduced complete result vectors, guard observations, native
artifact hashes and both PE hashes. These are research checks, separate from
ordinary hosted Forge CI.

## Memory and Resource Safety

Python owns each valid corpus buffer through the synchronous native call; the
loaded library object remains live throughout. The adapter never retains input
pointers. Each guard child owns two mappings, makes them read-only, and unmaps
both after successful comparison. On fault or setup failure the child process
terminates and the OS reclaims its mappings. The parent closes both pipe ends
on their respective paths and reaps each child. Allocation/copy negative controls
free both staging buffers after a normal call; partial allocation failure frees
both acquired pointers before process termination. No mapping or pointer escapes
into production or guest state.

ASan/UBSan instrumented and exercised the upstream scalar body and original
harness at O0/O2 over valid buffers, including the copying negative implementation.
That result does not cover host libc internals, abandoned Forge frames, Windows
exception resumption, concurrent mapping mutation or a future native borrow.
