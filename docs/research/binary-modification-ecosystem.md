# Community modification mechanisms and preservation compatibility

This PATCH.0 companion supports the [architecture investigation](binary-modification-preservation.md).
The Forge research baseline is `800a1d745473c676c4ab978b728bf84ac67e60b2`;
upstream inspection took place on **2026-12-08**. The bounded set below covers
application fixes, plugin loading, machine-code hooking, script extension,
subsystem replacement and offline deltas. It is not a popularity survey or a
claim that these projects work with Forge.

**Evidence vocabulary:** **source** means inspected code or build files at the
recorded commit; **documented** means the project's stated capabilities;
**inference** means a proposed consequence for Forge. No selected project or
commercial game was built or executed for this assessment. Full file identities,
retrieval method, source URLs and selected scope are retained in
[the source register](binary-modification-sources.json). Dependencies and
submodules were not recursively audited. No upstream implementation was copied
into Forge.

## 1. Pinned project inventory

| Project | Inspected source commit | Source availability and license evidence | Representative profile |
| --- | --- | --- | --- |
| [SilentPatch][sp-repo] | `74976544adc196fa664831ddc59778e684cf6af0` | Public source; [root MIT license][sp-license]. Required RenderWare SDK is a separate build input, not included in that license. | GTA III, Vice City and San Andreas PC fixes; inspected San Andreas code and Win32 ASI project. |
| [Ultimate ASI Loader][ual-repo] | `717f4f12a4bd226cdb0dc50b6d1634038f82a329` | Public source; [root MIT license][ual-license]; bundled/submodule dependencies require their own inventory for reuse. | Windows games loading one of the documented proxy DLL names; separate Win32 and Win64 builds. |
| [MinHook][mh-repo] | `1e2fe868bfae031db0013b4a51b73bd294ec23d6` | Public C source; [BSD two-clause notices][mh-license] for MinHook and its included disassembler. | Windows x86/x64 process hooking library, not a game-specific patch. |
| [xNVSE][nv-repo] | `dfb7928077fd86e6498cb90af690547d1dd70de6` | Public source. No repository-root, repository-wide license grant was identified. [Common code notice][nv-license] is expressly scoped; Algohol has a separate MIT notice. Whole-project reuse remains unresolved. | Fallout: New Vegas engine/script extension and native plugin API. |
| [cnc-ddraw][dd-repo] | `279a057ee7e1e4d584b56141c014ab01f3c6ee6d` | Public source; [root MIT license][dd-license]; vendored Detours and other included material retain separate notices. | Classic 2D games using DirectDraw software rendering; inspected MinGW build is i686. |
| [xdelta 3][xd-repo] | `84f69b76611b2740f53e8a851cebe8f6c24269c4` | Public source; [Apache-2.0 license][xd-license] for inspected xdelta3. The repository also contains separately licensed historical material. | Application-independent VCDIFF encode/decode; README identifies the current series as 3.2.x. |

Pins identify source, not a verified release binary. Project-level license
labels do not classify the rights in game inputs, plugin dependencies or output
artifacts. The xNVSE ambiguity is retained rather than treating publicly readable
source as an established grant to reuse it.

| Project | Original inputs and distribution model | Version identification and dependencies | Execution boundary |
| --- | --- | --- | --- |
| SilentPatch | User's corresponding game executable/assets plus an ASI and settings. Win32 project emits `.asi`. | Version-specific address maps, selected byte probes and masked patterns. Documented build requires Visual Studio, per-game RenderWare SDK and, for SA, libflac/vcpkg. An ASI loader and original game facilities are runtime prerequisites. | Extra x86 plugin code executes in the original Windows game process and changes code, data and script storage. [README][sp-readme], [project][sp-project], [version logic][sp-identity]. |
| Ultimate ASI Loader | Proxy DLL and configuration beside a game; independently distributed `.asi` modules and optional overlays. Original game and plugin dependencies remain required. | DLL import name and architecture select the loader route; the loader does not certify every plugin's game version. Windows DLL loading and each plugin's imports supply execution dependencies. | Loads guest Windows modules and invokes entry/initialization code. The same address space permits plugins to inspect or modify the game. [README][ual-readme], [loading code][ual-plugins]. |
| MinHook | Library/source linked into an authorized in-process component; target module plus supplied detour required. | Caller supplies target pointer, or module/export names. Checks executable addresses and whether a trampoline can be formed; this is not application-version qualification. | Original and replacement code use the process ISA/ABI; dynamically allocated trampoline is executable. [hook.c][mh-hook], [buffer.c][mh-buffer]. |
| xNVSE | Loader executable and DLLs copied into the user's Fallout NV installation; plugins distributed separately. | Documented Steam/GOG profile; explicitly excludes other named distributions. Loader reads version resources, scans PE characteristics and handles runtime 1.4.0.525 with fixed hook addresses. Windows x86 engine layouts, APIs and plugin dependencies remain necessary. | Extender patches game instructions and loads plugin DLLs; scripts can invoke newly registered native commands/callbacks. [README][nv-readme], [identification][nv-identify], [plugin API][nv-api]. |
| cnc-ddraw | `ddraw.dll`, configuration and optional shaders installed beside the game; original executable/assets remain necessary. | General API profile plus executable-name settings and optional `checkfile` discrimination; not an exact binary-digest admission contract. Windows/Wine, graphics/windowing APIs and selected renderer remain dependencies. | Replacement DirectDraw implementation returns COM-style objects and adapts window/input APIs, including IAT or detour hooks. [README][dd-readme], [configuration][dd-config], [hooks][dd-hook]. |
| xdelta 3 | Delta plus user-held source file; decoder reconstructs a distinct target file. No game execution required. | VCDIFF source ranges and target checksums; this pin defaults to BLAKE3 armor when built with armor support. Decoder/library version and compression options matter. | File transformation outside the game runtime; machine-code meaning is not understood by VCDIFF. [README][xd-readme], [armor][xd-armor], [decoder][xd-decode]. |

The documented xNVSE storefront exclusions and SilentPatch contribution rules
are upstream scope statements, not independently exercised compatibility
results. The same applies to cnc-ddraw's long supported-game list and Wine
claims. An x86 example demonstrates a modification mechanism; it does not expand
Forge's Windows x64 production input profile.

## 2. Concrete mechanism traces

### SilentPatch: one package contains several semantic classes

**Source.** San Andreas' `DllMain` obtains the main module, requests temporary
unprotection of `.text` and `.rdata` through scoped helpers, chooses a version
path, applies fixes and calls `FlushCodeChanges`. The Win32 build produces an
ASI. `MemoryMgr.GTA.h` uses selected
word probes for regional/version variants and pattern lookup. Unknown SA
versions fall through to a future-version category using newer patterns; this
is not whole-image identity validation. [Entry path][sp-entry],
[version logic][sp-identity], [build][sp-project].

The bicycle-fire fix combines a small instruction replacement, a redirected
call to plugin code and an intercepted original call. In contrast,
`MountainCloudBoysFix` scans a game-script segment, requires one match and
replaces script bytes; `IceColdKillaFix` changes a floating value in script
storage. A missed script pattern leaves that individual fix unapplied. These
are different effects even though users install one package.
[Instruction/call fix][sp-engine-fix], [script/data fixes][sp-script-fix].

**Inference.** An independently described constant/script change can become a
version-bound file or data transformation if its stage is known. A call into
ASI-owned x86 code additionally requires translated replacement code or a
qualified semantic adapter. Executing the ASI during Forge compilation would
grant arbitrary native-code authority and would not produce a reproducible,
data-only recipe. Forge must expose a required target's absence as failure,
even where an upstream best-effort mod elects to skip it.

### Ultimate ASI Loader: module admission and initialization are execution

**Source.** `LoadAsiFiles` enumerates `.asi` names, calls `LoadLibraryW`, and
invokes an exported `InitializeASI` if present. A set prevents repeated
initialization of already loaded modules. Search order includes the loader
directory, `scripts`, `plugins` and configured extra folders; the working
directory changes to the plugin folder. The early path inspects a resource
without execution, then separately loads marked modules. Windows DLL loading
runs module entry code before the explicit initializer. Failures are handled
per module and scanning continues. [Plugin implementation][ual-plugins].

**Documented.** The README describes ASI files as renamed DLLs, loader-lock
constraints, overlays, early loading and optional C++ snippets compiled at game
startup. This investigation inspected the ASI loading implementation, not the
snippet compiler or its claimed rollback behavior. [Plugin documentation][ual-readme].

**Inference.** `.asi` is packaging, not a portable patch language. Reading a
plugin file as data must stay distinct from authorizing its code. Reproducing
the folder layout does not establish guest DLL lifecycle, TLS, imports,
callbacks, or executable mutation support. Loader completion must not be
interpreted as successful application of every required preservation fix.
An asset overlay can instead be described at an FS/application-profile
boundary without importing the loader's executable component.

### MinHook: displaced instructions are an executable continuation

**Source.** `MH_CreateHook` verifies target/detour addresses, allocates a code
buffer and constructs a trampoline; the returned original pointer names that
trampoline. The builder decodes whole instructions, repairs relative addressing
and transfers back to the first undisplaced target instruction. It rejects
unhandled relative forms, incompatible internal-branch expansion and size
limits. The x64 path also builds a relay for the detour. [Creation][mh-hook],
[relocation][mh-trampoline], [allocation][mh-buffer].

Enabling replaces target instructions under changed page permissions, restores
protection and flushes the instruction cache. The freeze path enumerates peer
threads, attempts suspension and adjusts instruction pointers for suspended
threads. The source also handles failures to suspend; its existence is not a
proof that every thread is quiescent under every host condition.
[Publication and thread handling][mh-hook].

**Inference.** A native cache flush synchronizes modified instructions with
native instruction fetching; it does not regenerate Forge's previously emitted
code. A guest trampoline address is not a native continuation or authority to
resume a translated activation. A pre-compilation representation would need
to admit the redirected code and continuation explicitly. Runtime reuse needs
MEM/EXEC/CONC contracts and is deferred, even on a future Windows host.

### xNVSE: script compatibility can depend on native engine internals

**Source.** The loader binds version recognition to injection addresses.
`Hooks_Script.cpp` has address-specific instruction and call replacements;
`SafeWrite.cpp` changes page protection and writes those bytes. The plugin
manager loads DLLs, resolves `NVSEPlugin_Query`/`NVSEPlugin_Load`, queries
compatibility and invokes loading callbacks. Failed or incompatible entries
are skipped without a transactional all-plugins-success contract.
[Executable recognition][nv-identify], [engine hooks][nv-hooks],
[writes][nv-writes], [plugin lifecycle][nv-plugins].

The API exposes runtime version, command registration, messaging and save/load
callbacks. Those interfaces include game objects and native function pointers,
not just script text. [API definitions][nv-api].

**Inference.** Ordinary script files and scripts needing extender-native
commands have different prerequisites. Supporting the script language alone
does not supply engine patches, host/guest structure conversion, plugin-owned
code or callback authority. A preservation profile must enumerate those
requirements, including persistent-state compatibility. Native signature
similarity cannot establish a guest replacement's correctness.

### cnc-ddraw: replacing a DLL does not remove the subsystem contract

**Source.** The export table supplies DirectDraw entry points. The
implementation returns interface objects backed by explicit vtables. It
selects GDI/OpenGL/D3D9 renderers and starts a render thread. `hook.c` can
rewrite IAT entries under changed protection and, in the MSVC path, use Detours.
Thus this wrapper is not exclusively an import-name substitution.
[Exports][dd-exports], [interface methods][dd-interface],
[rendering/lifecycle][dd-core], [hook paths][dd-hook].

**Documented.** The supported profile is DirectDraw software-rendered 2D
games, not Direct3D games. Wine installations require a DLL override.
[Supported profile][dd-readme].

**Inference.** Forge could eventually supply a qualified subsystem provider,
or translate a deliberately admitted wrapper, but either route needs object
identity, guest vtables, callbacks, surface storage, thread/lifetime and host
presentation contracts. Merely linking native OpenGL does not make an existing
Windows x86 wrapper a native macOS ARM64 provider. The API's logical name and
the implementation's machine/ABI dependencies must remain separate.

### xdelta: byte identity and executable validity are separate checks

**Source.** The decoder applies VCDIFF operations and validates ranges/window
structure. An encoded Adler32 window checksum is verified unless disabled.
The CLI has a warning path for a delta lacking that integrity check. At this pin, armor
support is enabled by default: BLAKE3 source/target digests in the application
header allow an early source check and later reconstructed-target check.
`-a` or a build without armor disables that layer; nonseekable source decoding
warns and continues without the upfront source check.
[Decode validation][xd-decode], [CLI behavior][xd-main],
[armor contract][xd-armor].

**Documented.** Armor hashes the logical decompressed content. Therefore its
digest domain is not automatically identical to Forge's raw immutable image
snapshot. The preserved recipe must name the tool/build and transformation
options, and distinguish raw input, decompressed stream and target identities.
[Armor identity domain][xd-armor].

**Inference.** A delta is a good external pre-loader mechanism because its
result can reenter ordinary PE validation. The delta decoder is not a PE
validator or proof that introduced instructions are admitted. A successful
target digest is neither publisher trust nor a grant to distribute the target.
Forge should stage outputs privately and publish only a fully validated result,
independently of the external decoder's streaming/output behavior.

## 3. Static transformation mechanisms

This is an architectural classification, not a claim that every selected
project implements each format. VCDIFF describes byte reconstruction; PE/COFF
defines the file/image mappings that a PE-aware transformation must respect.
[VCDIFF specification][rfc3284] · [PE/COFF format][pe-format].

| Mechanism | What the locator establishes | Applicability and required subsequent validation |
| --- | --- | --- |
| Absolute file offset | Position in one exact file snapshot | Bind digest, bounds and expected bytes. Changed headers/sections can invalidate the correspondence with mapped code. |
| RVA or section-relative location | Offset in one image/section interpretation | Bind module identity and parser interpretation; map to file-backed bytes with bounds checks. Zero-fill ranges do not necessarily have corresponding bytes in the file. |
| Guest VA | Loaded address under a chosen base and occurrence | Bind guest base/module occurrence and checked VA/RVA conversion. Rebased images need relocation-aware evidence; subtracting a guessed preferred base is insufficient. |
| Exact expected bytes | A local precondition | Requires independently valid image/target identity and match cardinality; repeated constants or instructions are ambiguous. |
| Masked signature | A candidate set after wildcarding bytes | Constrain region/work and require exact expected count, boundaries and context. Wildcards can erase the very release or relocation distinctions that matter. |
| Binary delta | Reconstruction from source and literal/copy data | Require explicit raw source/target digests and options, bounded decoder work, isolated destination and complete output validation. |
| Section, import or relocation changes | A new executable interpretation | Revalidate layout, alignments, permissions, directories, imports, relocations and entry metadata. Discard prior recovery/admission proofs. |
| Added or relocated code/data | New semantic dependencies and address relationships | Recover new code and edges; admit every introduced instruction; check global references, callbacks and module/provider closure. No inherited proof merely because old ranges did not overlap. |

Regional executables, storefront builds, localization, updates and previous
mods are distinct inputs unless an explicit, qualified equivalence rule says
otherwise. Module identities must cover every module touched or depended upon.
Packed or runtime-decoded code cannot be treated as an ordinary already
recovered image. These are conservative PATCH proposals; the main report owns
the full target-resolution and transformation-placement decisions.

## 4. Runtime compatibility matrix

All Forge assessments in this table are **architectural inference**. No
compatibility admission is established here.

| Mechanism and inspected example | What actually changes | Original continuation and new code | Forge consequence |
| --- | --- | --- | --- |
| Inline detour, MinHook | Guest/native instruction bytes at function entry | Displaced instructions copied and relocated; new executable trampoline and detour body | Pre-lift rewrite/substitution may be representable with explicit obligations; live guest-code writes need coherence/invalidation and would be rejected by the proposed initial policy. Current enforcement gaps remain explicit in the contract assessment. |
| Call-site replacement, SilentPatch/xNVSE | Instruction operands/opcodes and branch destination | Original call may be retained in a wrapper; plugin provides executable replacement | Recover/admit replacement and continuation, retain call-site/guest state contract; plugin address cannot become a native pointer by casting. |
| IAT replacement, cnc-ddraw | Loaded pointer-sized data used by calls | Original provider pointer may be retained; replacement code already loaded | Data-write permission alone is insufficient: observed guest target and allowed dispatch/binding must change coherently. Static import lowering may otherwise keep old behavior. |
| Vtable/function-pointer replacement | Guest data that selects execution | Original method may be retained; hook code must exist | Preserve guest pointer equality and target admission. Interface-returning cnc-ddraw demonstrates vtable ABI dependence; arbitrary vtable replacement itself was not executed in this study. |
| ASI/native plugin loading, UAL/xNVSE | New module, imports, initialization, registrations and potentially hooks | Additional executable bodies; module lifetime affects callbacks | Requires admitted guest module lifecycle and target closure. Asset/script-only support does not supply this capability. |
| Runtime script/data fix, SilentPatch | Non-machine-code script storage or values | Usually no new machine code for the data itself; installing mod still executes plugin code | Can sometimes migrate to application-owned files or explicit data initialization. Qualify script semantics and timing independently of installer mechanism. |
| API wrapper, cnc-ddraw | Provider implementation plus objects, rendering state and optional hooks | Large executable provider and callbacks | Provider/host integration with explicit guest ABI and resources; not automatic DLL forwarding. |

Import/vtable/function-pointer writes are data mutations with execution
consequences. They must not be conflated with arbitrary instruction rewriting,
but also cannot bypass execution admission. Windows' documented cache-flush
obligation for executable pages concerns executing changed machine code; it
does not establish coherence between guest bytes and an independently compiled
representation. [VirtualProtect documentation][virtualprotect].

## 5. Distribution and trust findings

| Distributed item | Record separately | Unresolved issue before production reuse/distribution |
| --- | --- | --- |
| Independently authored declarative recipe | Author, recipe license, source/module identities, predicates and changed behavior | Whether embedded byte sequences or annotations include third-party expression; provenance and permitted distribution need their own review. |
| Binary delta | Delta author/license, decoder version/license, source/target digest domains | Deltas can contain literal target bytes; the container's openness does not establish rights in those bytes. |
| Original or modified executable | Original provenance/license and modification chain | Permission to distribute the executable cannot be inferred from a patch project's license. |
| Generated source or native output | Original input identity, tool/provider/replacement provenance and build receipts | Rights in input-derived content after translation remain a separate review question. |
| Replacement function or plugin | Author, exact revision, component/dependency notices, ABI and trust decision | Native loading executes code; scoped licenses and transitive dependencies require review. |
| Assets, scripts and save data | User input vs redistributed material; exact required versions | Different rights and compatibility requirements from the compiler/tool itself. |
| Runtime/provider dependencies | Exact component, license, linkage/distribution configuration | A project's root license does not cover proprietary SDKs or every bundled component. |

These are unresolved distribution questions, not legal conclusions about any
particular game. The investigation's concrete conservative model is to
distribute independently authored recipes and appropriately licensed
implementations, require user-provided original software, and retain separate
rights/provenance records. This study neither acquired commercial software nor
evaluated circumvention or anti-cheat mechanisms.

Source-specific constraints remain visible: SilentPatch documents an external
RenderWare SDK; xNVSE has no identified whole-project grant at the pin; xdelta's
Apache-2.0 xdelta3 must not be confused with historical GPL material; MinHook
includes disassembler notices; cnc-ddraw and UAL have dependencies beyond their
root licenses. None of the source inspections authorizes code copying into
Forge. [SilentPatch requirements][sp-readme], [xNVSE notice][nv-license],
[xdelta licensing][xd-readme], [MinHook notices][mh-license].

## 6. Findings carried into PATCH

1. Treat the **effect**, the **installer** and the **execution dependency** as
   separate facts. One ASI can modify scripts, data, instructions and callbacks.
2. Start with immutable user inputs and a distinct pre-loader derived image.
   Existing offline delta tools show that byte reconstruction can be kept
   external; ordinary Forge validation remains mandatory.
3. Require exact target resolution and declared required/optional outcomes.
   Best-effort mod scanning is not a successful transactional patch set.
4. Preserve guest code identity and explicit state/effect obligations for
   substitution. A trampoline or native C signature is not a replacement for
   execution authority.
5. Keep asset overlays with application/FS policy and subsystem replacement
   with RTP/HOST plus the relevant service owners. PATCH should own applicability
   and provenance, not duplicate those semantics.
6. Retain the existing COMP.2 lessons: application-owned substitutions,
   version-specific addresses, generated-source patching, silent missing
   targets, runtime overlays, coarse invalidation and observer sensitivity.
   [COMP.2 modification/build/qualification assessment](pcrecomp/ecosystem-preservation-build.md)
   is reused; no pcrecomp investigation was repeated.

Widescreen Fixes Pack and FusionFix were not separately sampled because the
selected application-fix and ASI mechanisms already cover the architectural
questions being tested. Detours is visible as cnc-ddraw's optional mechanism;
MinHook supplies the focused trampoline trace. dgVoodoo2 and engine
reimplementations are left outside this bounded set. No conclusions about
their internals or licensing are inferred from the selected projects.

[sp-repo]: https://github.com/CookiePLMonster/SilentPatch/tree/74976544adc196fa664831ddc59778e684cf6af0
[sp-license]: https://github.com/CookiePLMonster/SilentPatch/blob/74976544adc196fa664831ddc59778e684cf6af0/LICENSE
[sp-readme]: https://github.com/CookiePLMonster/SilentPatch/blob/74976544adc196fa664831ddc59778e684cf6af0/README.md
[sp-project]: https://github.com/CookiePLMonster/SilentPatch/blob/74976544adc196fa664831ddc59778e684cf6af0/SilentPatchSA/SilentPatchSA.vcxproj
[sp-identity]: https://github.com/CookiePLMonster/SilentPatch/blob/74976544adc196fa664831ddc59778e684cf6af0/SilentPatch/MemoryMgr.GTA.h
[sp-entry]: https://github.com/CookiePLMonster/SilentPatch/blob/74976544adc196fa664831ddc59778e684cf6af0/SilentPatchSA/SilentPatchSA.cpp#L11455-L11482
[sp-script-fix]: https://github.com/CookiePLMonster/SilentPatch/blob/74976544adc196fa664831ddc59778e684cf6af0/SilentPatchSA/SilentPatchSA.cpp#L924-L943
[sp-engine-fix]: https://github.com/CookiePLMonster/SilentPatch/blob/74976544adc196fa664831ddc59778e684cf6af0/SilentPatchSA/SilentPatchSA.cpp#L10196-L10209
[ual-repo]: https://github.com/ThirteenAG/Ultimate-ASI-Loader/tree/717f4f12a4bd226cdb0dc50b6d1634038f82a329
[ual-license]: https://github.com/ThirteenAG/Ultimate-ASI-Loader/blob/717f4f12a4bd226cdb0dc50b6d1634038f82a329/license
[ual-readme]: https://github.com/ThirteenAG/Ultimate-ASI-Loader/blob/717f4f12a4bd226cdb0dc50b6d1634038f82a329/readme.md
[ual-plugins]: https://github.com/ThirteenAG/Ultimate-ASI-Loader/blob/717f4f12a4bd226cdb0dc50b6d1634038f82a329/source/loader/plugins/plugins.cpp
[mh-repo]: https://github.com/TsudaKageyu/minhook/tree/1e2fe868bfae031db0013b4a51b73bd294ec23d6
[mh-license]: https://github.com/TsudaKageyu/minhook/blob/1e2fe868bfae031db0013b4a51b73bd294ec23d6/LICENSE.txt
[mh-hook]: https://github.com/TsudaKageyu/minhook/blob/1e2fe868bfae031db0013b4a51b73bd294ec23d6/src/hook.c
[mh-trampoline]: https://github.com/TsudaKageyu/minhook/blob/1e2fe868bfae031db0013b4a51b73bd294ec23d6/src/trampoline.c
[mh-buffer]: https://github.com/TsudaKageyu/minhook/blob/1e2fe868bfae031db0013b4a51b73bd294ec23d6/src/buffer.c
[nv-repo]: https://github.com/xNVSE/NVSE/tree/dfb7928077fd86e6498cb90af690547d1dd70de6
[nv-readme]: https://github.com/xNVSE/NVSE/blob/dfb7928077fd86e6498cb90af690547d1dd70de6/README.md
[nv-license]: https://github.com/xNVSE/NVSE/blob/dfb7928077fd86e6498cb90af690547d1dd70de6/common/common_license.txt
[nv-identify]: https://github.com/xNVSE/NVSE/blob/dfb7928077fd86e6498cb90af690547d1dd70de6/nvse/loader_common/IdentifyEXE.cpp
[nv-hooks]: https://github.com/xNVSE/NVSE/blob/dfb7928077fd86e6498cb90af690547d1dd70de6/nvse/nvse/Hooks_Script.cpp
[nv-writes]: https://github.com/xNVSE/NVSE/blob/dfb7928077fd86e6498cb90af690547d1dd70de6/nvse/nvse/SafeWrite.cpp
[nv-plugins]: https://github.com/xNVSE/NVSE/blob/dfb7928077fd86e6498cb90af690547d1dd70de6/nvse/nvse/PluginManager.cpp
[nv-api]: https://github.com/xNVSE/NVSE/blob/dfb7928077fd86e6498cb90af690547d1dd70de6/nvse/nvse/PluginAPI.h
[dd-repo]: https://github.com/FunkyFr3sh/cnc-ddraw/tree/279a057ee7e1e4d584b56141c014ab01f3c6ee6d
[dd-license]: https://github.com/FunkyFr3sh/cnc-ddraw/blob/279a057ee7e1e4d584b56141c014ab01f3c6ee6d/LICENSE
[dd-readme]: https://github.com/FunkyFr3sh/cnc-ddraw/blob/279a057ee7e1e4d584b56141c014ab01f3c6ee6d/README.md
[dd-config]: https://github.com/FunkyFr3sh/cnc-ddraw/blob/279a057ee7e1e4d584b56141c014ab01f3c6ee6d/src/config.c
[dd-hook]: https://github.com/FunkyFr3sh/cnc-ddraw/blob/279a057ee7e1e4d584b56141c014ab01f3c6ee6d/src/hook.c
[dd-exports]: https://github.com/FunkyFr3sh/cnc-ddraw/blob/279a057ee7e1e4d584b56141c014ab01f3c6ee6d/exports.def
[dd-interface]: https://github.com/FunkyFr3sh/cnc-ddraw/blob/279a057ee7e1e4d584b56141c014ab01f3c6ee6d/src/IDirectDraw/IDirectDraw.c
[dd-core]: https://github.com/FunkyFr3sh/cnc-ddraw/blob/279a057ee7e1e4d584b56141c014ab01f3c6ee6d/src/dd.c
[xd-repo]: https://github.com/jmacd/xdelta/tree/84f69b76611b2740f53e8a851cebe8f6c24269c4
[xd-license]: https://github.com/jmacd/xdelta/blob/84f69b76611b2740f53e8a851cebe8f6c24269c4/xdelta3/LICENSE
[xd-readme]: https://github.com/jmacd/xdelta/blob/84f69b76611b2740f53e8a851cebe8f6c24269c4/README.md
[xd-armor]: https://github.com/jmacd/xdelta/blob/84f69b76611b2740f53e8a851cebe8f6c24269c4/site/docs/armor.md
[xd-decode]: https://github.com/jmacd/xdelta/blob/84f69b76611b2740f53e8a851cebe8f6c24269c4/xdelta3/xdelta3-decode.h
[xd-main]: https://github.com/jmacd/xdelta/blob/84f69b76611b2740f53e8a851cebe8f6c24269c4/xdelta3/xdelta3-main.h
[pe-format]: https://learn.microsoft.com/en-us/windows/win32/debug/pe-format
[virtualprotect]: https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualprotect
[rfc3284]: https://www.rfc-editor.org/rfc/rfc3284
