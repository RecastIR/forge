# BUILD.0: LLVM capabilities and compilation precedents

This supporting investigation accompanies the [compilation scalability report](compilation-scalability.md). It evaluates reusable mechanisms, not a replacement for Forge's guest semantics. The [source inventory](compilation-scalability-sources.json) records the inspected revisions, file hashes, and scope of each source.

## Evidence and toolchain identity

The Forge baseline is `2f27727a35f56a1d9977e38c3af7a4a58bffe594`. It requires stable LLVM 23.x; hosted qualification selects **23.1.5**. The upstream annotated tag `llvmorg-23.1.5` resolves through tag object `604d7ddfacefc074968a9ba0d88c667ab31b42bd` to commit **`392dfff97d29b59d77e5cac6d4b6ef2585fe7117`**. LLVM implementation claims below use that commit. Online documentation was retrieved on December 7, 2026 and remains explicitly mutable; some current pages describe the development version. [Forge build configuration][F-BUILD] · [LLVM tag resolution][LLVM-TAG]

All external findings here are **source or documentation observations**. No ThinLTO, rev.ng, McSema, or Daisy performance experiment was executed for this supporting report. Upstream performance anecdotes do not supply Forge amplification factors. No upstream implementation is adopted into production Forge; separately licensed musl probe source is retained as research evidence.

### Darwin resource accounting

The inspected Apple source is **XNU `xnu-12377.1.9`**, commit `f6217f891ac0bb64f3d375211650a4c1ff8ca1ea`. This public implementation explains the accounting model; it does not identify the hosted runner's exact kernel or replace native measurement qualification. The source inventory pins the three accounting files.

`getrusage(RUSAGE_SELF)` reads the process's own record. Forge's stage CPU and lifetime RSS counters therefore describe the parent; they exclude external LLVM and linker processes. On normal exit, XNU combines the process record with accumulated child usage. `wait4` returns that saved record, while reaping propagates it into the parent's `RUSAGE_CHILDREN` record. CPU time can consequently include waited descendants across the reaping chain. This is not an unconditional descendant census: `P_NOCLDWAIT`, orphaned or unwaited descendants, and abnormal termination require separate treatment. [Usage selection and aggregation][XNU-RESOURCE] · [Exit, wait and reaping][XNU-EXIT]

The aggregation function `ruadd` **adds user/system CPU time but takes the maximum of `ru_maxrss`**. A completed compiler's `wait4` memory value is therefore a maximum of the contributing lifetime process peaks, not simultaneous process-tree RSS. `calcru` copies Mach's `resident_size_max` directly into `ru_maxrss`; the Mach interface explicitly defines that field in **bytes**. Keep parent lifetime peaks, this reaped-process maximum and externally sampled process-group RSS as distinct measurements. Neither adding independent process peaks nor treating a non-atomic RSS scan as an exact simultaneous peak is justified by these interfaces. [Aggregation and RSS assignment][XNU-RESOURCE] · [Mach byte units][XNU-TASK-INFO]

The [native capture](compilation-scalability.md#achieved-memory-sampling-and-cpu-scope) supplies a concrete limitation: one `xcrun` initialization showed 0.98 seconds of descendant `xcodebuild` CPU while root `wait4` reported only 0.149428 seconds. The recorded root usage therefore must not be presented as complete process-tree CPU. The exact helper/reaping cause was not established.

### Darwin timeout teardown

The same pinned XNU revision admits a specific group-signaling race. `killpg1` returns `ESRCH` if the group lookup fails, but excludes `SZOMB` members before counting signalable targets. If the group exists and no targets are counted, the POSIX path returns `EPERM`. `pgrp_iterate` first snapshots filtered process IDs, then looks them up after releasing the group lock; disappeared processes and changed group membership are skipped. An existing group can therefore yield no counted targets during teardown. This is a **plausible source-level mechanism**, not a demonstrated diagnosis of the hosted failure. Permission and MAC policy checks can also deny a signal. [Signal filtering and result, lines 1642–1718][XNU-SIGNAL] · [Iteration, lines 4266–4324][XNU-PROCESS]

Apple's public `killpg` wrapper at Libc commit `71bbe350ab79eef58113991d817ccc6165061a64` selects the POSIX flag under `__DARWIN_UNIX03` and forwards it with the negative group ID to `__kill`. Neither that libc revision/symbol variant nor the exact XNU revision was identified on the hosted runner. [Wrapper, lines 40–60][LIBC-KILLPG]

The retained `673631e` failure recorded two final group scans with zero RSS, then root reaping; its resource-observer diagnostics also retain `EPERM`. Its process-inventory state fields describe first observations, and it did not retain final cleanup rows or the failing call site. These data cannot prove that all descendants had exited or that the error was harmless. The corrective observer policy is to drain fresh process-state observations for a bounded interval after an accepted stop signal and root reaping, avoiding redundant group signals. Completion requires absent or terminal members; permission errors, observation failures and persistent live descendants remain failures. Cleanup observations and elapsed time stay separate from compilation resource measurements. See the [main report](compilation-scalability.md) for the preserved failed capture and observer qualification.

## Reuse assessment

| Mechanism | Established capability | Application to Forge and required work |
| --- | --- | --- |
| Separate modules and contexts | `LLVMContext` owns uniqued types/constants and provides no internal locking guarantee. LLVM documents concurrent work on isolated contexts. [Context header][LLVM-CONTEXT] · [Programmer's Manual][LLVM-CONTEXT-DOC] | Reuse one worker-owned context and module at a time. A context must outlive its IR. Do not share `Value*`, `Type*`, or module-owned bodies between workers. Share immutable Forge summaries and reconstruct local declarations. |
| Bitcode serialization and lazy materialization | LLVM exposes both borrowing and owning lazy bitcode readers. The owning reader transfers its buffer only on success. [Reader interface][LLVM-BITCODE] | Reuse bitcode for staging and worker inputs. Preserve buffer ownership until materialization ends. Lazy parsing can postpone work, but optimization can still materialize substantial IR; it does not establish a memory bound. |
| ThinLTO summary construction | `buildModuleSummaryIndex` and the module summary analysis produce an index from emitted LLVM IR. ThinLTO links summaries before backend transformations. [Summary API][LLVM-SUMMARY] · [ThinLTO design][LLVM-THIN] | Reuse for optimization planning after correct unit IR exists. Forge must independently compute recovery, register/flag, stack, image, call-target and runtime-binding facts. A summary of emitted IR cannot certify omitted guest behavior. |
| Cross-module importing | ThinLTO backends import selected definitions and optimize modules independently. [ThinLTO design][LLVM-THIN] | Potentially recover inlining across unit boundaries in BUILD.5. Importing increases a backend's live IR and invalidation dependencies. Measure imported IR and peak memory, not only original unit size. Preserve stable externally callable guest entries. |
| Parallel native backends | Mach-O LLD selects an in-process ThinLTO backend with configurable concurrency; it also supports writing per-module indices. [Mach-O LTO implementation][LLVM-MACHO] · [Options][LLVM-MACHO-OPTIONS] | Reuse the backend machinery after a toolchain experiment. Forge's current production link uses `xcrun clang++`, not a selected `ld64.lld` binary. An LLD experiment is not authorization to change that production toolchain. |
| Backend object cache | The pinned LTO cache key includes compiler identity, module hashes, imports/exports, symbol resolutions and selected target/optimization configuration. [Cache key implementation][LLVM-LTO] | Reuse ThinLTO caching for its own backend artifacts. A separate Forge identity must cover all guest analysis and lowering dependencies before LLVM receives IR. Audit custom API configuration: the source itself notes incomplete generic `TargetOptions` hashing. |
| Native object linking | `llc` can emit objects; Mach-O LLD provides a native object linker. `llvm-link` instead combines bitcode into a single IR artifact. [llc][LLVM-LLC] · [Mach-O LLD][LLVM-MACHO-DOC] · [llvm-link][LLVM-LINK] | Native relocations can connect independently emitted bodies. Re-merging every partition with `llvm-link` before optimization would restore a large live IR stage and undermine the intended bound. |
| Resource-aware scheduling | LLVM's own build configuration derives Ninja job limits from available physical memory and configured RAM per job; it separately limits nested ThinLTO link concurrency. [Build scheduling source][LLVM-SCHEDULE] | Reuse the budgeting principle, not the build-system code as a compiler scheduler. Forge needs measured job estimates, reserved headroom, accounting for parent state, and a policy for oversized jobs. |
| Distributed ThinLTO | The pinned LLD documentation limits integrated DTLTO to ELF and COFF. [DTLTO][LLVM-DISTRIBUTE] | It is not an immediately reusable Mach-O distributed compilation service. Distributed execution is unnecessary for the first bounded AOT prototype and is not proposed for BUILD.0. |

### A compilation unit needs a stable contract first

At the Forge baseline, `emitGroup` creates internal guest bodies in one module. Their argument lists depend on group facts such as callbacks, tail transfers and registration origin; the context layout is constructed from group analysis. Merely exporting those internal symbols would not make two separately compiled groups compatible. [Current emission][F-LIFT]

**Inference for BUILD.1:** specify and version the guest-body boundary before choosing partition sizes. It must identify context layout, supported guest state, result/terminal propagation, stack and callback coordinates, registration provenance, and guest-address mapping. One process or image owner must continue to own shared mutable image storage. Per-unit globals must not accidentally duplicate that storage. The [architecture audit](compilation-scalability-architecture.md) develops these semantic obligations.

Recursion does not by itself require LLVM-module co-location. Native object symbols can refer to definitions in other objects, including mutual references. Forge may need a fixed point across a recursive dependency group to establish sound facts, while emitting the resulting functions into different modules. The analysis dependency group and the code-generation unit are separate choices. A cross-unit contract must still express every value that flows around the cycle; unknown or unsupported guest behavior remains an admission failure. This is an architectural inference, not an executed Forge recursion experiment. [Native compilation][LLVM-LLC] · [Current program contract][F-PROGRAM]

ThinLTO is an optimization opportunity after this contract works. It cannot infer the intended guest meaning of an incorrectly lowered helper, repair a wrong context layout, or turn incomplete static recovery into a correctness guarantee. Do not mark an external service `readnone`, `nounwind`, or otherwise more constrained merely to improve optimization; any such attribute needs its own semantic justification.

### What partitioning would and would not bound

Separate contexts permit reclaiming a completed unit's IR and its context-owned allocations. Separate backend processes provide an additional lifetime boundary, but process exit can cost startup time and I/O. Neither choice makes global function catalogues, summary indices, image bytes, native linker state, or a single very large function disappear. This follows from the proposed ownership division; it is not a measured claim of a particular memory saving. [Context ownership][LLVM-CONTEXT] · [ThinLTO summary design][LLVM-THIN]

A memory budget therefore needs at least three terms: persistent frontend/global state, the simultaneously active units and their backend state, and the link/publication phase. It also needs reserve for imported functions, diagnostics, sampling uncertainty and other host activity. A unit budget expressed only as a count of recovered instructions is a useful initial predictor, not an enforced upper bound on LLVM allocation.

Forge already serializes IR and invokes `opt`, then `llc`, while its caller-owned LLVM module remains alive. Those processes run sequentially with respect to each other, but overlap the parent module's residency. The current output stage also keeps temporary IR, optional optimized bitcode, native object and link output until publication cleanup. Any claimed end-to-end peak must include these simultaneous owners. Releasing parent IR earlier is a separate lifetime/ownership change to evaluate after measurement. [Native output source][F-OUTPUT]

## Persistent artifacts and invalidation

There are two distinct potential reuse layers:

1. **Forge analysis and unit IR.** The identity includes source-byte dependencies, recovery/admission configuration, proof summaries, guest semantics, lowering identity, runtime and context ABI, memory/CPU contracts, target, and artifact schema. Correctly recording the dependency closure is Forge's responsibility.
2. **LLVM backend objects.** A valid unit IR input can feed an LLVM backend cache. Imports and linker resolutions can change the generated object even when that unit's original bitcode is unchanged. The pinned `computeLTOCacheKey` accounts for these LLVM-level dependencies. [LTO implementation][LLVM-LTO]

Start with conservative compiler/toolchain version invalidation. Fine-grained semantic invalidation is a later optimization requiring explicit evidence: enumerate dependencies on instruction forms, service effects, admission rules, data-layout versions and summary schemas; record unknown dependence conservatively; propagate changes through all affected consumers. A source-file hash alone cannot prove that a compiler fix affects only one instruction family. The corresponding correctness tests must mutate each input independently and verify a miss or a newly qualified artifact. These are proposed Forge requirements, not capabilities supplied by ThinLTO.

LLVM's compatibility policy does not justify reusing old native code across an LLVM change. It distinguishes bitcode upgrade support from textual IR compatibility, and allows some older metadata to be discarded. Even readable old bitcode does not establish identical optimization or runtime behavior. Store the exact producer/toolchain identity and verify the chosen compatibility policy explicitly. [LLVM IR compatibility policy][LLVM-POLICY]

For publication, LLVM's local cache writes a private temporary and closes it before committing; on POSIX the rename replaces the destination atomically. Its code also handles interaction with cache pruning. These are useful implementation precedents, not a Forge multi-artifact transaction or a power-loss durability guarantee. [Local cache source][LLVM-CACHE]

Forge already verifies native outputs before a same-filesystem rename, and IR publication preserves the old destination on write/close failures. Preserve these properties when adding resumable compilation. A future immutable artifact should be recognized only after all expected bytes and metadata are complete and validated. A final manifest should name the complete set of accepted artifacts; interrupted partial files must not count as successful work. Concurrent writers need equivalent identities and isolated staging, while resume must revalidate the baseline and dependencies. [Native publication][F-OUTPUT] · [IR publication][F-PUBLICATION]

## Binary translation precedents

| System and inspected baseline | Relevant observation | Transferable lesson and limit |
| --- | --- | --- |
| Daisy, `886245e9339aed815387677f688b4e1a5dc1ec1a` | The 32-bit build's ARM64 route compiles emitted C shards, combines their objects, and tests selected modification times/base identity for reuse. Its rewrite concurrency uses a memory estimate. The 64-bit driver caps compile workers by CPU count and a memory-per-job heuristic. [32-bit build][DAISY-32] · [64-bit build][DAISY-64] | Shards and memory-aware scheduling are concrete precedents. Those heuristics and cache conditions are specific to Daisy; they neither provide Forge costs nor establish a complete semantic invalidation contract. Preserve the COMP.1 distinction between its build paths. |
| rev.ng, online documentation retrieved 2026-12-07; no implementation revision pinned here | The pipeline documents per-function LLVM artifacts, model-driven invalidation and cached savepoints. Its documented `recompile-isolated` path still builds a root-with-functions module for compilation. [Artifacts][REVNG-ARTIFACTS] · [Model][REVNG-MODEL] · [Pipeline][REVNG-PIPELINE] | Artifact granularity and recovery resumption are useful concepts. Per-function analysis output alone does not prove bounded-memory native code generation. The documented translated output targets Linux x86-64, so this is not native Darwin qualification. |
| rev.ng helper pipeline, same documentation scope | The pipeline uses declaration-only, selected-inline and full helper modules at different stages. [Helper documentation][REVNG-HELPERS] | Materialize implementation bodies only when a consumer needs them. Forge would still need its own helper-effect and import contracts. No upstream helper library or license-dependent code is adopted. |
| McSema, `26368053f761be05dab708bc28fb97090c64b2be` | The instruction-lifting explanation separates a CFG representation from LLVM emission and gives lifted functions explicit state, PC and memory arguments. [Instruction pipeline][MCSEMA] | Explicit state can make boundaries representable independently of conventional source-language ABI recovery. Its historical ABI is not Forge's context, guest-memory or terminal-execution contract, and the source supplies no Forge-equivalent scaling measurements. |

These precedents support investigating separate units and summaries. They do not establish compatibility with proprietary applications, a particular guest ISA feature set, or a measured advantage over Forge.

## Bounded qualification work for subsequent tasks

The following experiments remain **unrun** in this external-source investigation. Keep their receipts distinct from BUILD.0 workload measurements.

| ID | Proposed experiment | What would resolve the obligation |
| --- | --- | --- |
| BUILD-LLVM-1 | Emit two units with a shared versioned body/context contract, direct calls in both directions, and one shared image owner. Compile/link at O0 and O2 on the qualified Darwin ARM64 toolchain. | Defined guest observations match the monolithic artifact and the independent reference; duplicate state and unresolved symbols fail explicitly. |
| BUILD-LLVM-2 | Write/read each unit's bitcode in an independent context, destroy units between jobs, and track parent/child memory at boundaries. | Independent ownership is verified; no stale context pointers or buffer borrows; measured resource effects rather than assumed deallocation savings. |
| BUILD-LLVM-3 | Compare native object linking, bounded ThinLTO, and full merging on the same admitted units and exact LLVM/SDK/linker versions. | Record imports, unit and backend peaks, combined-index cost, link cost, native size and runtime observations. Show cross-unit boundaries remain correct without importing. |
| BUILD-LLVM-4 | Mutate a callee body, exported summary, guest semantics version, target option and runtime ABI independently, then interrupt publication. | Appropriate cache misses/rebuilds; no incomplete artifact accepted; same-key concurrent writers produce equivalent validated results. |
| BUILD-LLVM-5 | Sweep backend job limits under a reserved memory budget, including one exceptionally large function. | Record aggregate simultaneous RSS, throughput, estimate error and explicit oversize admission outcome. No claim that a nominal unit size or job count is a hard memory cap. |

BUILD.1 should settle semantic summaries and ABI identities now. BUILD.2 can first use ordinary objects with a bounded number of workers; ThinLTO need not block that prototype. BUILD.3 must define conservative invalidation and publication before cache reuse becomes authoritative. BUILD.4 adds measured admission/scheduling; BUILD.5 evaluates importing and backend caching against that budget. Final sequencing remains subject to the [main report](compilation-scalability.md), including its native observations and remaining measurement obligations.

[F-BUILD]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/docs/building.md
[F-PROGRAM]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/docs/program-architecture.md
[F-LIFT]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/compiler/src/lift/lift.cpp
[F-OUTPUT]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/compiler/src/output/executable.cpp
[F-PUBLICATION]: https://github.com/RecastIR/forge/blob/2f27727a35f56a1d9977e38c3af7a4a58bffe594/compiler/src/output/publication.cpp
[LLVM-TAG]: https://api.github.com/repos/llvm/llvm-project/git/tags/604d7ddfacefc074968a9ba0d88c667ab31b42bd
[LLVM-CONTEXT]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/include/llvm/IR/LLVMContext.h
[LLVM-CONTEXT-DOC]: https://llvm.org/docs/ProgrammersManual.html#achieving-isolation-with-llvmcontext
[LLVM-BITCODE]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/include/llvm/Bitcode/BitcodeReader.h
[LLVM-SUMMARY]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/include/llvm/Analysis/ModuleSummaryAnalysis.h
[LLVM-THIN]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/clang/docs/ThinLTO.md
[LLVM-LTO]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/lib/LTO/LTO.cpp
[LLVM-MACHO]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/lld/MachO/LTO.cpp
[LLVM-MACHO-OPTIONS]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/lld/MachO/Options.td
[LLVM-LLC]: https://llvm.org/docs/CommandGuide/llc.html
[LLVM-MACHO-DOC]: https://lld.llvm.org/MachO/index.html
[LLVM-LINK]: https://llvm.org/docs/CommandGuide/llvm-link.html
[LLVM-SCHEDULE]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/cmake/modules/HandleLLVMOptions.cmake
[LLVM-DISTRIBUTE]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/lld/docs/DTLTO.rst
[LLVM-CACHE]: https://github.com/llvm/llvm-project/blob/392dfff97d29b59d77e5cac6d4b6ef2585fe7117/llvm/lib/Support/Caching.cpp
[LLVM-POLICY]: https://llvm.org/docs/DeveloperPolicy.html#ir-backwards-compatibility
[DAISY-32]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tools/build.py
[DAISY-64]: https://github.com/nullmoth/daisy/blob/886245e9339aed815387677f688b4e1a5dc1ec1a/tools/daisy64.py
[REVNG-ARTIFACTS]: https://docs.rev.ng/references/artifacts/
[REVNG-MODEL]: https://docs.rev.ng/what-is-revng/
[REVNG-PIPELINE]: https://docs.rev.ng/references/pipeline/
[REVNG-HELPERS]: https://docs.rev.ng/developer-manual/qemu-helpers/
[MCSEMA]: https://github.com/lifting-bits/mcsema/blob/26368053f761be05dab708bc28fb97090c64b2be/docs/LifeOfAnInstruction.md
[XNU-EXIT]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_exit.c
[XNU-RESOURCE]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_resource.c
[XNU-TASK-INFO]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/osfmk/mach/task_info.h
[XNU-SIGNAL]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_sig.c
[XNU-PROCESS]: https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_proc.c
[LIBC-KILLPG]: https://github.com/apple-oss-distributions/Libc/blob/71bbe350ab79eef58113991d817ccc6165061a64/compat-43/FreeBSD/killpg.c
