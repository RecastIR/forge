# A1.1 · zlib Adler-32 Windows x64 inventory

Both zlib 1.3.1 images reproduce byte-for-byte. Forge recovers the complete static selected call graph in each image. The common CPU gap is a three-operand immediate multiply inside the modulo reduction. Debug has five additional unsupported memory forms. Independent execution comparison remains blocked.

| PE | Bytes | SHA-256 | Selected root and upstream RVA ranges, end exclusive |
| --- | ---: | --- | --- |
| Debug | 128017 | `bf6fa937c65483cd2a78ecd7b4fd194438131a6d47ecf7dbb8f5f2a486337a4f` | `1530–15fc`, `19a0–1e7d` |
| Release | 120037 | `cc9524715f5bab0ed80e934021e57b7124c99072dd88d7cdf620d9f4b431147f` | `1530–15a9`, `15b0–198e` |

[Workload, build and observation contract](../../../../tests/differential/workloads/zlib-adler32/README.md) · [Capability matrix and implementation ordering](capabilities.md) · [A1.2 handoff](handoff.md) · [Validation and replay](validation.md)

## Provenance and scope

The base is Forge main `26a1a5cf0860b71ebe5c26213e073cd1571e7efa`, following [TOOL.0 acceptance](../../tooling-architecture/README.md) on the consolidated implementation at `67db398bc3939d45ea206eb7a12df852a5bb76f8`. The [CI.5 run](https://github.com/RecastIR/forge/actions/runs/48629001790/attempts/3) tested merge `dcff2634f211f7c288114670b4ae92854caf0bf5` at PR head `754a5eafc2184eb171c93c915e2833afbe7a75ce`. Its tree equals the consolidated implementation tree `f77d63cf87a54e82169ea26ac6e167042c7b77b8`. Only TOOL.0 documentation differs between the tested tree and the inspected base. Dev/Release and negative evidence came from attempt 1, Sanitize/Debug from attempt 3. The [producer projection](evidence/ci5.json) identifies the aggregate artifact, exact owner reports and form dispositions. All historical results retain their original producers and scopes.

The source commit is `51b7f2abdade71cd9bb0e7a373ef2610ec6f9daf`. Both configurations used Debian 12 Linux/amd64 image `sha256:d1b734828f626e4c55d084481085d82afa29c149baa99b633ea069e9296b9a97`. The Windows x64 Win32-thread GCC package was `12.2.0-14+25.2`, the MinGW headers and libraries `10.0.0-3`, and binutils `2.40-2+10.4`. The target was `x86_64-w64-mingw32`; GNU ld reported 2.40. Docker Desktop ran on macOS 26.7.3 arm64, using an aarch64 LinuxKit VM and Rosetta for amd64 userspace. The compiler process environment exposed `/run/rosetta/rosetta`. Each accepted build used a fresh container and output directory. The four runs took 5.09, 5.21, 5.35 and 5.31 seconds. The largest container peak in those four was 124,416,000 bytes. Two additional unprivileged builds from the publication worktree reproduced both hashes in 9.06 and 5.22 s, peaking at 250,413,056 and 121,896,960 bytes. [Build and resource receipts](evidence/build.json)

## Linked image and selected graph

Both are AMD64 PE32+ console executables, preferred base `0x140000000`, process entry RVA `0x14d0`, zero timestamp, file alignment 512 and section alignment 4096. Each has twenty sections, including read/execute `.text`, read-only case data at RVA `0x5000`, writable virtual-only `.bss`, import and TLS storage, and nine DWARF sections. Release retains debug information from the linked toolchain objects even though the application objects used `-O2 -DNDEBUG`. The COFF symbol tables have 1,505 and 1,462 entries. Export ordinal 1 is the selected root. Both images have 46 DIR64 base relocations and two ABSOLUTE padding entries. The raw directory inventory includes exports, imports, exceptions, base relocations, TLS and IAT. Load configuration, debug-directory and delay-import entries are zero. The symbol and DWARF sections remain independently inspectable.

The image requires 12 KERNEL32 and 28 MSVCRT imports. Both include MinGW startup, two TLS callbacks, and unwind data for 53 Debug or 50 Release function ranges. The TLS data template spans eight bytes. Debug callbacks are at RVAs `2140/2110`, Release at `1c30/1c00`. GNU ld selected 71 archive members from five archives, including CRT initialization, import thunks and support code. The maps retain each member and requesting symbol, startup and final CRT objects and all searched archives. Strict dependency inspection with no configured DLL directory returns 3 for unresolved `msvcrt.dll`; KERNEL32 is classified as an external system API. This is an image/provider disposition for the inspected environment. It cannot establish whole-process admission or a need to emulate those imports to run the selected calculation.

The Windows `main` calls the exported root at Debug RVA `1825` or Release `2e8e`. A direct relative call at Debug `15c4` or Release `157b` reaches the original separately compiled `adler32_z`. Neither linked root inlines upstream. The root group contains two recorded ranges with no imports, indirect transfers, tail calls or helper callees. The rest of the upstream object, CRT and observer are outside that closure. Neither the selected instruction ranges nor the 160-byte case table overlaps a base-relocation write. The case table is reached with RIP-relative LEA and a 16-byte row stride.

| Static observation | Debug | Release |
| --- | ---: | ---: |
| Root blocks / instructions | 6 / 58 | 6 / 46 |
| Upstream blocks / instructions | 29 / 357 | 25 / 263 |
| Root return / upstream return RVA | `15fb / 1e7c` | `159c / 1776` |
| Recorded unwind RVAs, root / upstream | `7078 / 70a8` | `7078 / 70b0` |

GNU symbols, LLVM unwind ranges and the Forge function reports agree on the selected limits. Release's Forge function records lack source names for these ranges. Its export, COFF symbols and map still identify them. The byte-level comparison checks every statically reachable address, function owner and block successor, including the direct call and return continuation. Both graphs include rejection and null-buffer branches. Those branches have no valid-corpus execution claim. Release also contains physical alignment padding outside the reachable graph. No selected target is unresolved.

The [Debug instruction ledger](evidence/Debug-instructions.tsv) and [Release instruction ledger](evidence/Release-instructions.tsv) retain every recovered step, exact bytes, file offset, operands, address calculation and successors. The [form index](evidence/forms.tsv) joins these rows to Forge classifier, architectural effects, counts and example RVAs. The [raw evidence archive](evidence/static-receipts.zip) includes the complete section permissions and extents, data directories, imports, symbols, relocations, unwind metadata, link maps, actual compile/link invocations, dependencies, macros, compiler options and independent inspection reports.
