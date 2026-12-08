# pcrecomp ecosystem, preservation, builds and application qualification

This COMP.2 companion records source inspection on 2026-12-08. The Forge
baseline is **20b0d8d984ec8a35e253c034d59194d252bf93bb**. Repository source
establishes mechanisms; documentation and committed result summaries establish
what upstream reports. Neither establishes that this investigation ran a game.
No original game executable, game asset package, save, generated game source
or game-derived native executable was acquired or reproduced. Screenshots
already present in the upstream source trees were not used as execution proof.

## 1. Repositories and evidence boundaries

| Repository and canonical URL | Exact inspected commit | Status at the inspected revision | Implementation and relationship |
| --- | --- | --- | --- |
| [sp00nznet/pcrecomp](https://github.com/sp00nznet/pcrecomp) | a23ba8b9f765946714590b475222050608df9bfa | Development main; remote tag enumeration returned no tags on the inspection date | Python recovery/generation tools; C runtimes; some C++, Java and JavaScript utilities. Shared engine/toolbox used by all three game drivers. MIT for its own code; bundled material has its own notices. |
| [sp00nznet/redalert2-recomp](https://github.com/sp00nznet/redalert2-recomp) | c973ad7f6e04079f89a46ad38a905bcda7070e32 | Commit tagged v0.1.4; README status still says v0.1.0/playable | C application hosts and presentation/modification code, Python lift/test/package tools, CMake, shell and PowerShell setup. Separate targets for Red Alert 2 and Yuri's Revenge. |
| [sp00nznet/civ3](https://github.com/sp00nznet/civ3) | 672038e48cb295b703a4ab87aa93ce4acd822614 | Peeled v0.1.0 tag; README still says v0.1.0-dev/alpha | C hosts and input/recording adapters, Python lift/playtest/oracle tools, CMake, shell and PowerShell. Linux additionally translates two game DLLs. |
| [sp00nznet/kotor-recomp](https://github.com/sp00nznet/kotor-recomp) | 32b287ab3a63e56f48ab9f42137f1b407b1894b7 | Peeled v0.1.0 tag; README calls it alpha | C Windows host and input/oracle adapters, Python lift/conformance tools, CMake and PowerShell. The inspected implementation targets the Steam Windows x86 application. |

The three game trees contain source, setup recipes, analysis prose, screenshots
and small conformance baselines. They exclude the generated C, original
executables, ordinary run logs and working game corpora. The maintained scripts
are consequently inspectable, but the documented whole-game results cannot be
replayed from these checkouts alone. The repository tags were checked with
git ls-remote; a tag is a source-version identifier, not an independently
verified released executable.
[P: project inventory][p-readme] · [R: status][r-readme] ·
[C: status][c-readme] · [K: status][k-readme] ·
[R: exclusions][r-ignore] · [C: exclusions][c-ignore] ·
[K: exclusions][k-ignore]

### Shared and application-specific responsibilities

The inspected ecosystem combines reusable recovery and translation code with
substantial per-application work. These games import pcrecomp's generation
functions and x86-32 lifter into their own run_lift.py, then compile the output
with a selected shared runtime and a game host. They are not three uses of a
single fully automatic executable-to-port command. This does not negate the
shared tools: PE analysis, function recovery, instruction lowering, dispatch
helpers and compatibility implementations are real reusable components.
[R: driver imports][r-driver-imports] · [C: driver and modules][c-driver] ·
[K: driver][k-driver]

```mermaid
flowchart TD
    I["User executable"] --> A["Shared recovery tools"]
    S["Game seeds and annotations"] --> A
    A --> C["Function catalogue"]
    C --> L["Shared lifter"]
    P["Game driver and patches"] --> L
    L --> G["Generated C units"]
    G --> B["Native compiler and linker"]
    H["Game host and adapters"] --> B
    R["Shared runtime"] --> B
    B --> E["Native application"]
    D["User game assets"] --> E
```

This diagram is a source-backed build relationship, not a completeness claim.
The dependency edges are visible in the driver imports and CMake source lists:
[RA2][r-cmake], [Civ3][c-cmake], [KotOR][k-cmake].

| Responsibility | Shared implementation | Application-owned work observed |
| --- | --- | --- |
| Recovery | PE analysis, disasm32, RTTI/vtable scanning, branch-based extent and closure helpers | Choice of executable/version, extra seeds, catalogue paths and module placement |
| Translation | lift32 plus generate helpers, generated function declarations and dispatch representation | Selected forms/options, closure roots, chunk size, substitutions, address-specific patches |
| Windows integration | native32, image loader, register/memory/dispatch helpers | Import shims, original-code oracle integration, game command line, presentation and instrumentation |
| Non-Windows integration | win32hle with POSIX/libc/SDL mechanisms | Game startup, guest module arrangement, renderer/asset adaptations and application configuration |
| Testing | Shared CPU tests; similar reusable test patterns | Per-game state signals, input scripts, expected milestones, saves, screenshots and interpretation |
| Distribution | Toolkit publishing guidance; optional external launcher | Game setup recipe, asset discovery, version checks, packaging policy and dependency closure |

The original-code oracle is copied among the games rather than fully
centralized at this pin: KotOR's source explicitly identifies its third copy,
and its roadmap proposes moving it into native32. This is a useful distinction
between common architecture and one shared maintained implementation.
[K: oracle provenance][k-oracle] · [K: roadmap][k-roadmap]

The RA2 and KotOR launcher configurations refer to the separate
sp00nznet/recomp-launcher UI and request pcrecomp at floating main. The launcher
implementation itself is outside this investigation. Its configuration proves
orchestration intent; it is not evidence of guest translation or execution.
[R: launcher configuration][r-launcher] · [K: launcher configuration][k-launcher]

## 2. Inputs, dependencies and actual build targets

### Executable identities

RA2 targets game.exe 1.006 and gamemd.exe 1.001. Upstream reconnaissance
identifies their sizes as 5,077,312 and 5,286,208 bytes and describes i386/PE32
inputs. It reports Steam and EA App sections as equal while header signatures
differ. These measurements were **reported upstream**, not recomputed here.
The driver enforces a target-specific PE timestamp, and the runtime checks the
same generated timestamp before using the translated image.
[R: executable reconnaissance][r-recon] · [R: admission gate][r-gate] ·
[R: runtime gate][r-runtime-gate]

Civ3 targets the Steam Complete Conquests rebuild, not every Civ3 executable.
Its reconnaissance records PE32 i386, timestamp 0x550A3E1F and SHA-1
01f705b1ce6f5d1cfd5a861f88ca1413764f8019. KotOR targets the Steam 1.03 PE32
i386 executable; its reconnaissance records the original file SHA-1
440fe2b3a0c60849cfb996c4cf580fdcb9fd4ebb and a protected input. Those hashes
are upstream identity records, not locally acquired samples. KotOR's preparation
step is an input-availability limitation for this work; no protection-removal
operation was attempted.
[C: executable reconnaissance][c-recon] · [K: executable reconnaissance][k-recon]

### Build and runtime dependencies

The principal Python generation dependencies are pefile and Capstone. The
game scripts also require the pcrecomp source checkout. Windows builds use
Visual Studio's x86 toolchain or compatible clang-cl/MSVC mode, Windows SDK
libraries, CMake and Ninja. The original game's native DLLs remain relevant
on the Windows route; C generation does not replace those dependencies by
itself. For example, Civ3's Windows host executes jgl.dll and sound.dll as
original native DLLs, while the Linux path lifts both and rebases sound.dll
away from jgl's image base.
[C: module conversion][c-driver] · [C: linked targets][c-cmake] ·
[C: aggregate dispatch][c-dispatch] · [K: build requirements][k-readme]

Linux/macOS game hosts link win32hle, SDL2-compatible APIs, SDL2_ttf and
optionally or mandatorily FFmpeg components according to the game. RA2 allows
FFmpeg to be disabled, removing movie playback; Civ3's Linux configuration
requires it. RA2's special macOS dependency recipe pins source archives and
digests for SDL3, sdl2-compat, FreeType, SDL2_ttf and FFmpeg, unlike ordinary
system-package setup. The licence review below distinguishes those exact
recipe versions from whatever libraries a developer's pkg-config selects.
[R: native dependencies][r-cmake] · [C: Linux dependencies][c-cmake] ·
[R: pinned macOS recipe][r-deps]

| Game path | Guest input | Native artifact target established by source | Execution evidence in this investigation |
| --- | --- | --- | --- |
| RA2 on Windows | x86 PE32 | **x86 PE**, not x64: non-32-bit Windows builds are rejected | Upstream reports Windows playtests. No native game execution reproduced. |
| RA2 on Linux | x86 PE32 | Default build-linux.sh selects i386; CMake also has a 64-bit based-memory path | Upstream reports native Linux playtests. Exact architecture of a particular reported run is not established by the headline. |
| RA2 on macOS | x86 PE32 | Native 64-bit CMake path; build-macos.sh describes arm64 and x86-64, while package text targets the current machine | Upstream reports macOS playtests and discusses an M1 Max workload. No Mach-O or run independently inspected. |
| Civ3 on Windows | x86 PE32 | **x86 PE** via native32 | Upstream reports startup, scenarios and original-code comparisons. Not reproduced. |
| Civ3 on Linux | x86 PE32 plus jgl/sound | **i386 ELF**: CMake rejects all non-32-bit hosts | Upstream reports native Linux playtests. Not reproduced. |
| KotOR on Windows | x86 PE32 | **x86 PE**, MSVC-compatible x86 assembly required | Upstream reports an Endar Spire scenario. Not reproduced. |

Sources: [RA2 CMake][r-cmake], [RA2 Linux driver][r-linux-build],
[RA2 macOS driver][r-macos-build], [Civ3 CMake][c-cmake],
[KotOR CMake][k-cmake]. This table classifies what the recipes implement; it
does not claim an artifact was built merely because a configuration exists.
None of these three Windows game paths demonstrates x86 guest to Windows
x64 or Windows ARM64 native output. An installer named windows-x64 and an
x64 Windows operating system are different identities from the game executable.

For Forge HOST work, the observed reduction in provider work comes from
retaining a matching guest/native ABI on the Windows x86 route. It does not
establish that a cross-ISA or cross-pointer-width Windows host can forward
the same pointers, callbacks and structures unchanged. The companion
[memory/runtime assessment](memory-execution-runtime.md) owns those contracts.

## 3. Modification and preservation mechanisms

### Trace A: recover a disabled diagnostic function

The RA2 driver names the retail debug-print entry in its HOOKS table. During
generation, that recovered function is emitted as a wrapper calling
ra2_hook_debuglog instead of the lifted body. The Windows implementation reads
the format and arguments from the modeled guest stack, forwards the text to
the input observer, optionally prints it, and advances the guest stack for the
return. On the non-Windows route the adapter uses guest-address-aware
formatting. The game test harness then waits for application log events rather
than guessing a fixed startup delay.
[R: hook declaration][r-driver-imports] · [R: substitution][r-emission] ·
[R: Windows hook][r-debug-hook] · [R: non-Windows hook][r-linux-hook] ·
[R: state-driven tests][r-testing]

This is a concrete link from a recovered guest entry to native implementation
and observable behavior. It requires a version-specific target and a defined
guest ABI. It is application instrumentation, not newly supported instruction
semantics. The original-machine-code oracle also receives this debug hook:
oracle.c writes a jump at the selected guest entry. It is therefore a reference
for translation under shared instrumentation, not a completely untouched
shipping executable.
[R: oracle selection][r-runtime-gate] · [R: oracle hook installation][r-oracle]

### Trace B: make the original sidebar safe at a larger resolution

RA2's sidebar-row patch locates a division-by-50 instruction sequence inside
a bounded sidebar code range, additionally checking references to known
height/top globals. It inserts a cap of 30 rows after the recovered arithmetic
result. The stated application invariant is a 240-element button array divided
into four tabs of 60: two buttons per row allow 30 rows, while a 2160-line
display can request more. The target maps differ for game.exe and gamemd.exe.
[R: sidebar patch and rationale][r-sidebar] · [R: target maps][r-targets]

This combines shape matching with address and application-layout knowledge.
It does not recover a portable original C data structure, and it is not a
general high-resolution feature of a binary lifter. Forge could expose a
reviewed transformation point while leaving the row invariant, original
version selection and expected visual result with the application profile.

### Trace C: reuse original rendering code while adding presentation

The HD-voxel modifications inject C at selected guest instructions, run the
existing guest render-finish functions again with subpixel offsets, and pass
their products through game-owned native composition code. Separate address
tables map the two RA2 binaries. Some paths are explicitly opt-in because no
existing test puts the affected object on screen.
[R: voxel injection and target maps][r-voxels]

The architectural opportunity is controlled substitution and augmentation
around recovered code, retaining a target's useful original algorithms.
The particular pixel buffers, stack offsets, cache invalidation and rendering
rules remain game-specific. Compilation infrastructure should not own them.

### Trace D: overlay data mods at the filesystem boundary

RA2's Windows mod adapter redirects reads to a selected mod folder when a
replacement exists, sends writes there, and merges directory listings.
Its Linux host uses the shared compatibility layer's overlay mechanism.
Selecting a mod restarts the game because rules are read at startup.
The documented supported mod inputs are data such as rules, art, maps and
MIX files. Ares/Phobos/Syringe machine-code patch DLLs are explicitly
unsupported by this representation.
[R: overlay implementation][r-mods-source] · [R: mod compatibility][r-mods]

This is useful for FS policy and preservation: application asset overlays can
be independent of instruction transformation. Existing patch DLLs, however,
need an intentional migration mechanism; translating the base application
does not make runtime patches against its old machine code automatically work.

### Patch identity, conflicts and reproducibility

The reviewed modifications are versioned Python/C source and regenerated
programmatically; they do not depend on checking in hand-edited generated
game C. That is a meaningful reproducibility benefit. The remaining boundaries
are visible in the source:

| Boundary | Observed behavior | Implication for Forge |
| --- | --- | --- |
| Original binary identity | RA2 admission uses PE timestamp, while upstream itself describes different bytes/signatures and some same-timestamp variants | Bind executable sections or a precisely declared normalized identity, not timestamp alone; keep normalization policy explicit. |
| Instruction target | apply_patches finds an address-bearing generated comment; a missing match leaves the body unchanged | Require expected match counts, original bytes/semantic preconditions and a failed application result. |
| Patch composition | Target patch maps are combined by Python dictionary unpacking | The mechanism permits later same-address values to overwrite earlier values; this is not a general conflict detector or proof that current maps conflict. |
| Substitution ABI | A wrapper calls a void native hook using shared guest register/stack state | Declare argument locations, register/flag effects, guest return behavior, memory effects and callback/control outcomes. |
| Provenance | Address maps, source comments and driver source identify transformations | Useful audit information; not an ordered, machine-validated transformation manifest tied to every native object. |
| Rebuild invalidation | RA2 hashes three generation files; broader setup often checks existence | Persistent artifact keys must also bind inputs, recovery metadata, flags, runtime ABI and provider/dependency identities. |

Sources: [target map construction][r-targets],
[patch insertion][r-patches], [identity/freshness code][r-gate],
[substitution/generation][r-emission]. These are architectural implications,
not a request to change upstream's application-port workflow. E4 in this
investigation separately exercises the bounded patch helper on synthetic text.

KotOR's modern-PC fixes must be classified individually. Its roadmap still
lists frame capping, grass, shader effects, widescreen, movies and multicore
fixes as future work; input/gamepad adapters and display guards are separate
implemented host work. RA2's event-stream replay and observer document is
explicitly a design with no implementation yet. Neither roadmap is evidence
that the shared toolkit already supplies those preservation features.
[K: planned fixes][k-roadmap] · [R: replay design][r-replays]

## 4. Compilation architecture and scalability

### Translation units are useful, but not resource guarantees

The game drivers sort recovered addresses, generate C function definitions,
buffer a configured number of functions and flush numbered C translation
units. All three default to 400 functions per unit. A generated header declares
functions, and a dispatch table maps guest addresses to native functions.
Native CMake/Ninja compilation then produces ordinary objects and a linked
executable. This is genuine separate native compilation; a C translation
unit is not a separately recovered guest module.
[R: emission loop][r-emission] · [C: driver][c-driver] ·
[K: emission and tables][k-generation]

The units are bounded by a count of functions, not by recovered instruction
count, generated C size or compiler peak memory. A giant function can dominate
one unit. Generation/recovery still owns whole-image structures and its own
worklists, so splitting C files does not establish a bounded end-to-end
memory requirement. These are source-based inferences; no large-game memory
measurements were taken here.

The toolkit also contains pcrecomp_gen_parts, a distinct mechanism producing
one native DLL per translated guest module, with the executable exporting
runtime globals and native32 locating part dispatch tables. Its comment
describes a large native image failing to start and parts avoiding that image
layout problem. This helper is implemented in CMake, but none of the three
inspected game CMake files uses it. Do not conflate it with function-count
translation units or infer a measured memory improvement for these games.
[P: generated-source and part-DLL helpers][p-cmake]

### Optimization and dependency behavior differ by project

The shared CMake helper defaults generated code to O0 and retains normal
build settings for host code. These three game CMake files instead directly
select O2; KotOR documents an O1 clang-cl alternative because a large-function
optimization was slow. RA2's current MSVC branch conditionally disables an
optimizer component for compiler versions at or above 19.50, with a source
comment attributing a bounds-check failure to that compiler. These comments
are upstream-reported diagnoses, not compiler bugs independently reproduced
by COMP.2.
[P: default optimization][p-cmake] · [R: actual flags][r-cmake] ·
[C: actual flags][c-cmake] · [K: actual flags][k-cmake] ·
[K: toolchain caveat][k-readme]

RA2 and Civ3's GCC/Clang native configurations also select fwrapv and disable
strict aliasing. Toolchain flags are consequently part of the semantics
contract as well as the compile-time choice. The inspected CMake game paths
do not select LTO. A user can supply additional flags; that is outside the
reviewed default configuration.

### Incremental compilation is different from incremental translation

Changing a host C file and rebuilding through Ninja can reuse unrelated
objects. Rerunning a game lift deletes existing numbered generated C files
and rewrites the tree, header and dispatch products. This invalidates normal
mtime-based object reuse even when some source text is unchanged. Recovery
changes can also shift sorted chunk boundaries. No content-addressed
per-unit cache or transactional generated-tree publication was identified in
these specific drivers.
[R: delete/flush][r-emission] · [K: delete/flush][k-generation]

RA2 improves update behavior with lift_stamp.txt: a truncated SHA-1 of
lift32.py, generate.py and its own driver after newline normalization.
Its check mode compares that stamp. The input executable, catalogue, seeds,
selection arguments, Python dependencies, runtime headers and native compiler
are not inputs to this stamp. It is a practical generation-update signal,
not a complete semantic cache key.
[R: freshness contract][r-gate]

Civ3 and KotOR's Windows setup scripts skip several stages on file existence
unless forced; their completed executable can also be skipped. Interrupted
generation/build can retain earlier work, but these checks do not prove that
all retained products belong to one complete current configuration.
RA2 setup rebuilds through the native build system and relifts when its
generation stamp changes. The supported distinction is ordinary build
resumption versus verified recovery of immutable translation artifacts.
[C: setup skip conditions][c-setup] · [K: setup skip conditions][k-setup] ·
[R: documented update behavior][r-building]

For BUILD.1/2, take the separation between shared guest identity and native
translation units, direct cross-unit symbols where valid, and independent
object generation. For BUILD.3/4, retain Forge's stronger proposed identities,
atomic publication, stale-product rejection and measured resource budgeting.
The existing BUILD architecture already distinguishes analysis dependencies
from physical backend-unit co-residence; no parallel compilation track is
needed.
[Forge: unit and artifact design][f-build]

### What the reported scale numbers establish

| Upstream account at the pinned tree | Reported quantity | Limitation |
| --- | --- | --- |
| RA2 README | 24,954 lifted Yuri's Revenge functions and 23,201 Red Alert 2 functions; zero recorded lift errors | Reported generated-entry counts, not an instruction-form denominator or independently captured complete runs |
| Civ3 README | 15,929 lifted functions, 6.3 million C lines, zero lift errors; roughly 10 minutes catalogue, 4 minutes lift, 30 minutes build | No retained per-stage process-tree memory record or fully identified hardware/toolchain accompanying these estimates |
| KotOR README | 29,617 lifted functions, 4.2 million C lines, zero lift errors; first setup described as 30–60 minutes | README also retains older expected-output counts; those are historical text, not a single coherent measurement capture |

Sources: [RA2][r-readme], [Civ3][c-readme], [KotOR][k-readme].
These are useful feasibility signals that generated-C application ports have
reached substantial size. They are not comparable benchmarks against Forge.
For these commercial game workloads this investigation did not reproduce
recovered instruction counts, translation duration, compile/link duration,
peak memory, generated byte sizes, object sizes or final artifacts. E5 uses
a small synthetic workload and reports its own cold/regenerated boundaries;
it must not be extrapolated as a RAM requirement for a large commercial game.

COMP.2a strengthens that synthetic record with ten snapshots and explicit
compiler/link observations. The verifier derives the exact body, dispatch,
declaration, catalogue, observer, object and executable inventories; separates
identical-content timestamp rewrites from content changes; and reconstructs all
four build stages. An unchanged Make invocation does no work, while both
identical-input regeneration and the one-immediate edit rebuild all ten objects
and relink. The edit changes the final generated body unit and the corresponding
object/executable contents; the edited invocation independently expects return
105. These bounded observations preserve the existing BUILD recommendations
without establishing general incremental-compilation guarantees.
[E5 evidence and measurement limits](README.md#e5--compilation-and-regeneration)

## 5. Behavioral validation and independence

### Same-host original execution is a valuable localization tool

The Windows oracle maps the original executable, leaves guest code executable,
binds imports and calls its original entry point. Custom thunks route
native calls through the same shim ABI used by generated code. This gives an
independent instruction-execution mechanism while controlling much of the
host integration. RA2 additionally installs the selected diagnostic hook.
[K: native oracle][k-oracle] · [R: oracle][r-oracle]

Agreement can therefore strengthen a claim about translation under that
shared environment. It does not independently certify the shared loader,
shim, input or observer. A failure shared by both routes is not by itself a
proof of a host defect: it may also be a bad script or original application
behavior. The strongest Forge use is a diagnostic control alongside an
external original-application reference, with shared components named in the
evidence record.

### What each game's harness actually observes

| Project | Source-level observation mechanism | Scope and upstream report | Important limit |
| --- | --- | --- | --- |
| RA2 | Dialog/resource IDs, application debug events, frame checksum diversity, watchdog/exit state, unresolved-call/fault logs; selected HD-pixel/audio/configuration checks | README reports 30/30 cases per game across named OSes; suite exercises menus, campaigns/skirmishes and some mods/presentation behavior | A scenario pass is not per-frame visual or complete simulation-state equality. Replay/CRC comparison remains a design. |
| Civ3 playtest | Scripted menus, wait on application memory, screenshot contact sheets, fresh case directories, autosave counts, failures/exit state | README reports 100 scripted cases including civilizations, scenarios and in-game screens; documented long timed autopilot case | Documentation says the ordinary verdict cannot establish that the intended screen appeared; visual review is still required. |
| Civ3 oracle | Two original-code and two lifted runs from one start save; compare autosaves by common year after masks | Upstream reports 19 compared turns, 3900–2950 BC, with 42–58 differing bytes per save classified as noise | Save equality is masked, workload completion is not fixed, and raw saves are not retained in the tracked tree. |
| KotOR | Regex milestones for mapping, entry, movies, frames, module/lip-file opens and post-load frames; separate generated-tree health counts | Upstream reports 11/11 milestones through the Endar Spire opening conversation | Milestones are proxies. Free movement/fight progression and sound testing remain gaps; health baseline includes 159 unterminated bodies and one unresolved ITAIL label. |

Sources: [RA2 test design][r-testing], [RA2 verdict code][r-verdict],
[Civ3 testing][c-testing], [Civ3 comparator][c-oracle],
[KotOR milestone/gate code][k-conformance], [KotOR baseline][k-baseline],
[KotOR scenario limits][k-testing].

The application-specific state signals are a strong practical lesson. RA2
waits for named dialog resources and game events. Civ3 can wait for a turn
counter rather than assuming loading finishes after N seconds, and removes
stale autosaves before scoring subsequent turns. Both isolate per-case writable
configuration. These mechanisms reduce known false observations caused by
startup timing, live keyboard state and artifacts left by previous runs.
[R: input/instance isolation][r-testing] · [C: timing/reset lessons][c-testing]

### Civ3's save comparator is intentionally approximate

The comparator rejects unequal save lengths, removes bytes that differ
between duplicate runs of either route, excludes a header GUID region, then
ignores differences inside any overlapping four-byte window that looks like
zero or an address in a broad range. The source itself notes that small
numeric values next to zero bytes can appear pointer-like. Consequently a
stable gameplay-state difference can be masked even if no address is involved.
This is a concrete limitation of the predicate, not a claim that the reported
19 turns contained such a bug.
[C: comparison predicate][c-oracle]

The final verdict examines the intersection of autosave years from all four
runs, requires a nonempty intersection and accepts when all those common
years compare equal. It does not require a predeclared minimum set of years,
and the printed run failure status does not directly gate the final result.
Missing start input returns zero with a needs-input message. Thus shell
success alone cannot distinguish unavailable corpus from a successful,
complete extended scenario.
[C: workload/verdict logic][c-oracle]

### Startup gates also need status and observation contracts

KotOR's conformance gate retains the executed process status for reporting,
but its regression decision compares milestone counts and selected lift-health
counts. It does not separately require a successful process exit after those
milestones. Missing host/game inputs skip with exit zero. RA2's playtest also
returns zero when the required corpus is absent, while an actual selected
case's verdict does check expected exit/failure behavior. These are explicit
upstream workflow choices; Forge should ingest them as skip/report contracts,
not as an unqualified passing certificate.
[K: conformance decision][k-conformance] · [R: playtest decision][r-verdict]

None of the supplied screenshots, summary JSONs or status prose establishes
long-duration deterministic correctness. The repository provides useful
scripts for producing local logs/videos/saves, but the ordinary work/
evidence directories are excluded from source control. Full E6 game replay is
blocked here by unavailable user-owned inputs and execution environment;
synthetic comparator controls assess the observer itself without promoting
the commercial-game claim.

### Qualification layers for Forge

| Layer | Required claim boundary |
| --- | --- |
| Instruction certification | Exact form, architectural state, defined observations and independent execution configuration |
| Sequence certification | Dependencies among instructions, preserved state, control flow, faults and reset behavior |
| Subsystem qualification | Guest ABI/provider/memory/resource behavior with independent effects and failure observations |
| Startup qualification | Declared entry-to-milestone path, observer identity and explicit termination/failure classification |
| Scenario qualification | Fixed start state, selected input script/events, complete expected observation inventory and bounded workload |
| Extended application qualification | Multiple named scenarios or duration/workload targets, reproducible resets, reviewed nondeterminism, retained raw evidence and failure localization |

These layers compose evidence; one does not substitute for another. A useful
early game scenario can reveal a missing indirect target without qualifying
every instruction the application might eventually execute. An application
patch must additionally declare which observations intentionally change,
as Forge's existing compatibility/modernization distinction already requires.
[Forge: transformation contracts][f-transform]

## 6. Licensing and provenance

### Repository licences and generated material

pcrecomp, RA2, Civ3 and KotOR all include an MIT grant for repository code.
The game notices distinguish their own tools/hosts from original game
material and generated output. This report records those upstream positions;
it does not decide whether a particular derived artifact can lawfully be
distributed in a jurisdiction or under a user's game terms.
[P: licence][p-license] · [R: licence/notice][r-notice] ·
[C: licence][c-license] · [K: licence][k-license]

Two concrete provenance limitations require attention:

1. Civ3's licence appendix still names The Movies rather than Civ3. Its
   README and ignore rules identify Civ3 correctly. This is a documentation
   inconsistency that should be resolved before treating the appendix as an
   accurate title-specific distribution record; it does not erase the
   visible MIT grant.
2. RA2 has a macOS packaging script that copies the already linked native
   application, bundles dependency libraries and can extract an icon from
   the user's game executable. CMake links generated game functions into that
   native application. Requiring user assets at launch therefore does not
   establish that a produced package contains no transformed game code or
   game-derived art. Actual released archives were not downloaded or audited.
   Whether/how those packages are distributed, permitted and accompanied by
   required notices remains unresolved.

[C: title mismatch][c-license] · [R: linked generated source][r-cmake] ·
[R: package contents][r-package] · [R: generated-material notice][r-notice]

### Exact runtime dependency licence checks

The following inspection is deliberately limited to licence files at release
commits selected by RA2's checksum-pinned macOS recipe. These are **not**
claims that the libraries were built or installed in this investigation.
The archive digests are in the recipe; the commit identities below were
resolved from the matching upstream release tags. Archive-to-commit byte
equivalence was not independently reconstructed.

| Dependency | Release / inspected commit | Licence observation |
| --- | --- | --- |
| SDL3 | 3.4.18 / 829a65d769d935c4852f8159e964312c0957260a | zlib-style grant; origin, marked-alteration and source-notice conditions |
| sdl2-compat | 2.32.74 / e4df8a55f20da762290a78c2bbe8f8d89d01486a | zlib-style grant |
| SDL2_ttf | 2.24.0 / 2a891473eaf05ba1707a4b7913e6c4db7de7458a | zlib-style grant; linked font-engine licence remains separate |
| FreeType | 2.13.3 / 42608f77f20749dd6ddc9e0536788eaad70ea4b5 | Choice of FreeType Licence or GPLv2-or-later; top-level file also identifies component-specific notices |
| FFmpeg | 9.0.2 / 946fcce07b6dcd0331c8cc609192aeff5e1924f8 | LGPLv2.1-or-later baseline; GPL and external-library effects depend on enabled build configuration |
| ymfm, bundled inside pcrecomp | Files at the pcrecomp commit above | BSD 3-Clause; not selected by the three inspected game targets |

Sources: [recipe][r-deps], [SDL3 licence][sdl-license],
[sdl2-compat licence][sdl2-license], [SDL2_ttf licence][ttf-license],
[FreeType licence][ft-license], [FFmpeg licence][ff-license],
[ymfm licence][ymfm-license]. These dependencies are native C/C++ runtime
libraries; only their licence documents and the consuming recipe were
examined here. The recipe also permits FFmpeg 8.0.1 as a separately hashed
fallback; this work did not audit that fallback release.

RA2's special FFmpeg recipe enables a limited decoder/demuxer set and does
not request GPL components, whereas packaging can also traverse whatever
Homebrew libraries the chosen executable actually loads. This difference
prevents assigning one licence configuration to every produced package.
The packaging code copies libraries and signs binaries, but the reviewed
copying path has no step assembling a dependency licence/source-offer bundle.
That is an unresolved distribution-review requirement, not a determination
about an unseen release archive.
[R: FFmpeg configuration][r-deps] · [R: transitive bundling][r-package]

The build-time Python/toolchain dependencies are generally selected from the
user environment rather than one lockfile in these game recipes. The pinned
recipe is not a complete source/provenance closure for the Windows SDK, CRT,
Python packages, fonts, codecs, game DLLs or community modifications. A future
reuse proposal must enumerate exact selected artifacts and their notices.
Public availability, an upstream MIT file, or an analysis address map should
not be substituted for a separate licensing review of copied implementations
and redistributed outputs.

The applicable preservation lesson is a reproducible user-input pipeline with
separate rights records for tools, patches, original binaries/assets,
generated source, final executables and native dependencies. No upstream
implementation was copied into Forge for COMP.2.

## 7. Findings to carry into existing Forge tracks

| Finding | Track and priority | Follow-up and risk |
| --- | --- | --- |
| Native Windows can reduce provider work only inside a declared ABI/address model | HOST / RTP / ARCH; architectural decision | Qualify one exact native Windows profile, including callback, handle and pointer ownership; do not infer x64/ARM64 output from an x64 OS. |
| Game patches are a different semantic product from faithful translation | Future PATCH / ARCH; architectural decision | Bind targets and preconditions to input identities, declare changed observations, validate match cardinality/composition and record provenance. Address-only patching risks silent misapplication. |
| Function-count C chunks establish feasibility, not memory bounds | BUILD.1/2 and later BUILD.3/4; implementation opportunity | Define oversized-unit behavior, shared-state/symbol ownership and exact invalidation before persistent/parallel artifacts. Do not import the coarse stamp as Forge's cache contract. |
| Original-code execution under common shims is useful but only partly independent | CPU / EXEC / HOST qualification; high | Retain reference independence dimensions and use an external application reference for shared-provider behavior. Shared shims can preserve the same mistake on both sides. |
| Application state signals are better scenario boundaries than fixed sleeps | Existing qualification infrastructure / IO / FS; future consumer | Preserve start-state/reset identity and expected milestones; explicitly separate unavailable input, failed producer and successful scenario. |
| Approximate save masking can hide stable differences or incomplete workloads | Qualification; high before extended scenarios | Specify typed state normalization, fixed expected checkpoint inventory, gate run failures and retain unnormalized data. E6 supplies bounded observer probes. |
| Asset overlays and machine-code mods have different compatibility contracts | FS and future PATCH; future consumer | Keep data overlay policy with application profiles; require explicit migration for injection/patch DLLs. |
| Packaging requires a separate rights and dependency record | Existing licensing/RTP and future PATCH packaging; before distribution | Resolve title notices and inspect generated/native package contents; user-owned assets alone do not answer transformed-code or dependency obligations. |

These recommendations refine existing ownership. They do not establish new
production support, change Forge's admission rules, or create another
development track. The main COMP.2 findings register assigns concrete
follow-up dependencies and acceptance gates.

[p-readme]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/README.md#L15-L89
[p-cmake]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/cmake/pcrecomp_gen.cmake#L1-L126
[p-license]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/LICENSE#L1-L21
[r-readme]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/README.md#L1-L99
[r-ignore]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/.gitignore#L36-L64
[r-driver-imports]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/run_lift.py#L32-L77
[r-cmake]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/CMakeLists.txt#L8-L159
[r-recon]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/docs/RECON.md#L1-L65
[r-sidebar]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/run_lift.py#L79-L119
[r-voxels]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/run_lift.py#L122-L236
[r-patches]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/run_lift.py#L649-L661
[r-targets]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/run_lift.py#L664-L736
[r-gate]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/run_lift.py#L739-L800
[r-emission]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/run_lift.py#L835-L970
[r-debug-hook]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/src/runtime/host.c#L1417-L1429
[r-linux-hook]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/src/linux/main.c#L49-L67
[r-runtime-gate]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/src/runtime/host.c#L1690-L1744
[r-oracle]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/src/runtime/oracle.c#L124-L155
[r-mods-source]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/src/runtime/mods.c#L1-L155
[r-mods]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/mods/README.md#L1-L29
[r-testing]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/docs/testing.md#L1-L160
[r-verdict]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/tools/playtest.py#L661-L837
[r-replays]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/docs/replays.md#L1-L115
[r-building]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/docs/building.md#L16-L41
[r-linux-build]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/build-linux.sh#L1-L27
[r-macos-build]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/build-macos.sh#L1-L24
[r-launcher]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/launcher/launcher.json#L1-L22
[r-notice]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/NOTICE.md#L1-L16
[r-deps]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/tools/deps-macos.sh#L1-L84
[r-package]: https://github.com/sp00nznet/redalert2-recomp/blob/c973ad7f6e04079f89a46ad38a905bcda7070e32/tools/package_macos.py#L74-L391
[c-readme]: https://github.com/sp00nznet/civ3/blob/672038e48cb295b703a4ab87aa93ce4acd822614/README.md#L1-L209
[c-ignore]: https://github.com/sp00nznet/civ3/blob/672038e48cb295b703a4ab87aa93ce4acd822614/.gitignore#L27-L77
[c-recon]: https://github.com/sp00nznet/civ3/blob/672038e48cb295b703a4ab87aa93ce4acd822614/docs/RECON.md#L1-L45
[c-driver]: https://github.com/sp00nznet/civ3/blob/672038e48cb295b703a4ab87aa93ce4acd822614/run_lift.py#L1-L145
[c-cmake]: https://github.com/sp00nznet/civ3/blob/672038e48cb295b703a4ab87aa93ce4acd822614/CMakeLists.txt#L8-L90
[c-dispatch]: https://github.com/sp00nznet/civ3/blob/672038e48cb295b703a4ab87aa93ce4acd822614/src/linux/dispatch.c#L1-L19
[c-setup]: https://github.com/sp00nznet/civ3/blob/672038e48cb295b703a4ab87aa93ce4acd822614/tools/setup.ps1#L164-L190
[c-testing]: https://github.com/sp00nznet/civ3/blob/672038e48cb295b703a4ab87aa93ce4acd822614/docs/testing.md#L1-L105
[c-oracle]: https://github.com/sp00nznet/civ3/blob/672038e48cb295b703a4ab87aa93ce4acd822614/tools/oracle.py#L1-L112
[c-license]: https://github.com/sp00nznet/civ3/blob/672038e48cb295b703a4ab87aa93ce4acd822614/LICENSE#L1-L42
[k-readme]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/README.md#L1-L143
[k-ignore]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/.gitignore#L21-L48
[k-recon]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/docs/RECON.md#L1-L24
[k-driver]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/run_lift.py#L1-L109
[k-generation]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/run_lift.py#L109-L204
[k-cmake]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/CMakeLists.txt#L8-L56
[k-oracle]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/src/runtime/oracle.c#L1-L140
[k-testing]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/docs/testing.md#L1-L121
[k-conformance]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/tools/conformance.py#L1-L127
[k-baseline]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/conformance.json#L1-L8
[k-roadmap]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/ROADMAP.md#L1-L42
[k-setup]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/tools/setup.ps1#L175-L202
[k-launcher]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/launcher/launcher.json#L1-L18
[k-license]: https://github.com/sp00nznet/kotor-recomp/blob/32b287ab3a63e56f48ab9f42137f1b407b1894b7/LICENSE#L1-L43
[sdl-license]: https://github.com/libsdl-org/SDL/blob/829a65d769d935c4852f8159e964312c0957260a/LICENSE.txt
[sdl2-license]: https://github.com/libsdl-org/sdl2-compat/blob/e4df8a55f20da762290a78c2bbe8f8d89d01486a/LICENSE.txt
[ttf-license]: https://github.com/libsdl-org/SDL_ttf/blob/2a891473eaf05ba1707a4b7913e6c4db7de7458a/LICENSE.txt
[ft-license]: https://github.com/freetype/freetype/blob/42608f77f20749dd6ddc9e0536788eaad70ea4b5/LICENSE.TXT
[ff-license]: https://github.com/FFmpeg/FFmpeg/blob/946fcce07b6dcd0331c8cc609192aeff5e1924f8/LICENSE.md
[ymfm-license]: https://github.com/sp00nznet/pcrecomp/blob/a23ba8b9f765946714590b475222050608df9bfa/third_party/ymfm/LICENSE#L1-L29
[f-build]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/research/compilation-scalability-architecture.md#L155-L380
[f-transform]: https://github.com/RecastIR/forge/blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/docs/program-architecture.md#L244-L258
