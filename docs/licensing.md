# Forge licensing and distribution

Forge-authored material is licensed under the Apache License, Version 2.0, with
LLVM Exceptions (`Apache-2.0 WITH LLVM-exception`). This covers the compiler and
analysis infrastructure, runtime and compatibility libraries, CLI, Blueprint
infrastructure, supporting tools, tests, fixtures, documentation, and examples.
Third-party material, including quoted or captured diagnostics, retains its
original terms. [Full license](../LICENSE)

## Release archives

Include the root `LICENSE` and applicable third-party notices in each release
archive. Stage binary notices separately from the Forge license, using the texts
from the exact build inputs. For a CLI release, include the CLI11 license, the
LLVM license and applicable notices for code incorporated by LLVM. Check the
actual link inputs for transitive dependencies such as statically linked zstd and
include their required notices. Keep the notices with the archive and verify its
contents before publication.

## Generated artifacts

Review the rights and notices for the translated input and any Forge runtime or
third-party material included in a generated artifact before distributing it.
Apply the LLVM Exceptions according to their terms and the circumstances of the
build.

## Third-party runtime source and distribution

Forge authors the runtime implementation. Keep any future third-party subset in an
identifiable upstream source directory, with its notices, local changes and
provenance record alongside it. Keep Forge adapters separately identifiable.
Select a Wine helper only after tracing its dependencies. A bounded helper may be
used in-process without adopting Wine's process infrastructure or wineserver.
Directory boundaries make the audit possible. Compatibility of the actual file
licenses and the obligations of the shipped combination still require review under
the distribution policy below. [Forge license](../LICENSE) · [Wine source
investigation](runtime-architecture.md#wine-source-investigation)

Forge preserves observable functional behavior. Reproduce third-party
human-readable wording verbatim only when compatibility requires the exact text
and the redistribution basis has been established. An observable message or a
publicly accessible capture does not establish that basis. The Forge license
covers Forge-authored runtime code, tests, and prose. Retained error identifiers,
conventional labels, and framing serve the compatibility contract. [Forge
license](../LICENSE) · [Microsoft CRT diagnostic
identifiers](https://learn.microsoft.com/en-us/cpp/error-messages/tool-errors/c-runtime-errors-r6002-through-r6035)

**PR #27 diagnostic provenance.** The original fatal-message table, test expectations, Windows observation archive, and CRT stream capture contained wording emitted by Microsoft's legacy MSVCRT. The runtime and native tests now use independently authored explanations. The Windows archive has been replaced with a labeled projection of the original evidence. The summary retains the original OS and DLL version records, capture identities and archive digest. Fresh Windows runs check the stream fingerprints. For diagnostic-bearing CRT stream cases, the observer verifies the binary record prefix before publishing fields, including on failure paths. Local private runs can produce raw observations. The pinned Wine archive retains its upstream provenance and numeric terminal observations. [Runtime table](../runtime/src/compat/crt/fatal.cpp) · [Reference evidence and reproduction](../tests/differential/fixtures/startup/amsg-exit/)

**Remaining historical rights review.** Previous commits and hosted runs may still contain verbatim Microsoft wording, including older CRT stream uploads and Windows app-type logs. The redistribution basis for those historical copies remains unverified. Any distribution that includes them remains blocked on rights review. The remediation applies to the current source, build products, and new reference evidence. It is an engineering provenance assessment. [Example historical run](https://github.com/RecastIR/forge/actions/runs/46799985961)

For copied or modified Wine source, include the upstream repository, release and
commit, original paths, copyright holders, precise file and dependency licenses,
generated inputs and scripts, dated local modifications and their rationale. Keep
the patch or diff reproducible. Record the refresh command, patch order, local
reference tests, and who maintains the subset. Update the provenance, notices,
tests and comparison results together on each refresh.

Wine's root notice grants LGPL-2.1-or-later. The headers in the cited KernelBase,
NTDLL, Unix and server implementation files carry that grant and individual author
notices. The error table and its generator have their own LGPL headers, as do the
status/error input headers. The export spec files used to trace forwarding do not
declare an individual license at their start, and KERNEL32's spec cites other
inputs. Resolve their provenance before copying them. NTDLL's build also includes
a conditional musl dependency. Its copyright file lists both MIT and file-specific
licenses. Audit the actual files and generated artifacts selected by a proposed
build. [Wine license][w-license] · [Spec provenance][w-k32spec] · [Generated
table][w-map-table] · [Generator][w-generator] · [Status definitions][w-ntstatus]
· [Error definitions][w-winerror] · [musl notices][w-musl]

| Future distribution | Engineering implications to verify for the shipped artifact |
| --- | --- |
| Copied, modified or forked library | LGPL 2.1 §§1–2 require preserving notices and marking modified files with dates. Under §2(c) the entire distributed derivative library must carry the LGPL. Identifiable independent works can retain their own terms when distributed separately. §4 requires complete corresponding source for a distributed library object, including its interface definitions and build/install scripts. Record where recipients obtain the matching source, including local changes. |
| Static link or combined archive | For a §6(a) relink route, provide the library source and a machine-readable form of the application, such as linkable objects, so a recipient can rebuild an executable with a modified library. Include the necessary instructions, link inputs and toolchain details. Review §7 when combining independent facilities into a single archive, including a separate uncombined copy of the covered work and notice. |
| Replaceable dynamic library | §6(b) has a shared-library route when the application loads the separate library and operates with an interface-compatible replacement. Distributing a modified dylib still entails its own source and notice obligations. Verify that signing, runtime search paths, hardened-runtime rules and packaging allow the intended replacement on macOS. |

Both §6 linking routes require prominent notice of the LGPL library, a copy of its
license, and terms permitting modification for the user's own use and reverse
engineering to debug those modifications. For each release containing third-party
code, record the chosen license version and distribution route, the exact shipped
binaries, source location, notices, and the relink or replacement procedure with
its test result. Review obligations for any distributed third-party guest
code/objects, the chosen boundaries between Apache and LGPL works, and whether
signing or store terms affect replacement or debugging. The final packaging and
license choices require separate review. This engineering policy records technical
evidence and open questions. [Pinned LGPL text, especially §§1–7][w-lgpl] · [Forge
license](../LICENSE)

[w-k32spec]: https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/dlls/kernel32/kernel32.spec
[w-map-table]: https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/dlls/ntdll/error.h
[w-generator]: https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/dlls/ntdll/make_errors
[w-license]: https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/LICENSE
[w-lgpl]: https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/COPYING.LIB
[w-musl]: https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/libs/musl/COPYRIGHT
[w-ntstatus]: https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/include/ntstatus.h
[w-winerror]: https://github.com/wine-mirror/wine/blob/b073859675060c9211fcbccfd90e4e87520dc2c2/include/winerror.h
