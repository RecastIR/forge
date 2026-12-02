# Inspection and function discovery

Forge reads AMD64 PE32+ EXEs and DLLs as files. Inspection reports section
layout, imports by name or ordinal, exports, base relocations, TLS, AMD64
runtime-function metadata, and static dependency edges. See the
[CLI reference](cli-reference.md#commands-and-options) and
[inspection report format](diagnostics.md#inspection-report).

## Inspect an image

Generate the fixtures with the [development build](getting-started.md#prepare-the-development-build) and inspect the metadata fixture.

```sh
build/dev/forge inspect build/dev/fixtures/Debug/metadata.exe --strict
```

To search your own image’s DLL directories, pass each existing directory in
search order. Replace the paths in this example with yours.

```sh
build/dev/forge inspect path/to/input.exe --dll-path ./bin --dll-path ./plugins --format json
```

## Dependency resolution

Discovery reads the direct and RVA-based delay import tables and preserves DLL
spelling, symbol names, and ordinals. Resolution matches filenames using ASCII
lowercase. For each physical DLL, Forge checks the importing module’s directory,
then each explicit `--dll-path` in order. Relative command-line paths use the
invocation directory. Each lookup considers only immediate directory entries.

The first matching directory wins. Case variants in the same directory produce
`ambiguous`. An incompatible file in the winning directory produces
`incompatible`. Forge parses each compatible DLL once by file identity. If hard
links expose it in two directories, Forge resolves its imports separately from
each directory. Aliases within one directory share a traversal. Symlinks use the
target’s canonical directory for that module’s imports.

| Kind | Forge policy |
| --- | --- |
| Windows system | `advapi32`, `combase`, `gdi32`, `kernel32`, `kernelbase`, `ntdll`, `ole32`, `shell32`, `shlwapi`, `user32`, and `ws2_32` (each with `.dll`) are recorded as `external_api`. |
| API set | Names beginning with `api-ms-`, `ext-ms-`, `api-win-`, or `ext-win-` are recorded as `unresolved_contract`. Mapping a contract to its host requires a Windows-version-specific mapping. |
| Third-party runtime | `msvcp140`, `msvcp140_1`, `msvcp140_2`, `vcruntime140`, and `vcruntime140_1` (each with `.dll`) require a compatible physical DLL. |
| Other | A compatible match is classified as `application`. A missing file remains `unknown`. |

Forge applies this static policy independently of the Windows loader. Dynamic
loads, export-forwarder resolution, API implementations, and symbol binding are
outside the dependency resolver. A resolved edge means Forge found and inspected a
compatible DLL. Exception results contain runtime-function metadata. Legacy
VA-based delay descriptors produce an unsupported-form diagnostic. Metadata
records and names require file-backed section data. Import thunk reads can extend
into a mapped section’s zero-filled tail. Variable-length tables and names have
per-image expansion limits of one million records and 64 MiB of name data.

### Required dependencies

Required edges are reachable from the root via direct imports alone.
Requiredness follows the importing module and directory together. A DLL’s
direct imports can be required through one hard link and optional through
another. Delay-only subgraphs remain in the report.

With `--strict`, any required `missing`, `ambiguous`, `incompatible`,
`inaccessible`, or `unresolved_contract` edge causes exit 3. The report
still contains the same edges. Strict mode accepts `external_api` as a
declared external provider.

## Function discovery

```sh
build/dev/forge analyze build/dev/fixtures/Debug/add.exe --functions
build/dev/forge analyze build/dev/fixtures/Debug/add.exe --functions --format json --strict
```

Analysis reads the root image's PE exception directory, conventionally stored in
`.pdata`. Each record reports a half-open interval `[start_rva, end_rva)`, byte
count, unwind RVA, original zero-based record indices, and
entry-point/TLS-callback membership. Where embedded DWARF is usable, LLVM supplies
the enclosing function's linkage name and source location, including when its
first instruction comes from an inlined call. Gaps in executable sections remain
`unknown_executable_ranges`. These may include leaf functions, padding, or
embedded data.

Exact duplicate triples share one row with all their indices. Overlapping, nested,
and same-range/different-unwind records share an overlap diagnostic identifying
the connected group of records. Each participating row is ineligible for lifting.
Invalid bounds, ranges outside file-backed executable sections, and zero,
unaligned, or unmapped unwind references produce warnings.

For AMD64 unwind versions 1 and 2, Forge checks the four-byte header and the
extent of the declared unwind codes. A record with `UNW_FLAG_CHAININFO` describes
a continuation of another function. Forge checks that its aligned chain trailer
fits and reports `chained_fragment: true`. A valid disjoint fragment counts as
covered code, passes strict analysis, and has `liftable: false`. Both lift
interfaces reject that start. An unrecognized version reports `status` as `"unsupported"` and includes the numeric `unwind_version`. Its range stays unknown. Strict
analysis returns 0 when the only issue is an unrecognized version.

A trailing partial record produces a finding and preserves the complete
records before it. `liftable` means discovery accepts the range. Instruction
and ABI checks run during [lifting](lifting.md#function-lifting).
See the [analysis report schema](diagnostics.md#function-analysis-report)
for row ordering and the [CLI exit codes](cli-reference.md#output-and-exit-codes)
for strict mode.
