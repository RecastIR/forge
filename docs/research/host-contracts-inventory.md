# HOST.1 dependency disposition

This reconciles the [HOST.0 audit](host-portability/source-audit.md) with
HOST.1's [host contracts](../host-architecture.md). The baseline is
`800a1d745473c676c4ab978b728bf84ac67e60b2`. No production source changed between
the historical audit baseline `20b0d8d984ec8a35e253c034d59194d252bf93bb` and that
revision. Read the original audit for dependency risks and qualification
requirements; this table records the implementation disposition rather than
duplicating them.

Integrated main `7cfd438fa77baa7feff14261b03a206b8738ffe5` adds accepted
CI.4/reference process-exit fixtures, observers and test identities without
changing those production source areas. The original production comparison and
the newer review/fixture base remain distinct in the host contracts and evidence.

“Portable” means no new HOST wrapper is justified for its current contract.
It is not a claim that a complete Windows build has passed. “Isolated” names
the HOST.1 boundary while retaining Darwin as its production implementation.
Every deferred implementation still needs its target-native evidence.

| Audit entry | HOST.1 disposition | Concrete owner, retained constraint and downstream work |
| --- | --- | --- |
| H01 — PE input and guest decoder | Already portable within the current guest contract | Loader retains PE32+/AMD64 facts; decoder remains x86-64 Windows independently of native target. ARCH/CPU own new guest admission. |
| H02 — Native target/layout selection | Isolated by HOST.1 | Resolve target before native structures/IR. Reject contradictory or unavailable pairs and changed module layout. HOST.2a supplies the next profile. |
| H03 — Execution/result/native ABI records | Isolated by HOST.1 | Target-compiled authoritative header observation validates emitted native layouts and signatures. Windows execution/layout witness remains HOST.2a. |
| H04 — Memory lowering and atomics | Owned by CPU/MEM/CONC | Keep existing width/alignment/fault/order restrictions. Same-ISA Windows does not broaden an atomic form or concurrency contract. |
| H05 — Image native placement/initializers | Intentionally retained as Darwin-specific product behavior; Windows realization deferred to HOST.2a | Guest image plan/zero tails stay shared. COFF BSS, initialized fragments, dead-strip retention and startup ordering need explicit product tests. |
| H06 — Guest service argument adaptation | Already portable guest contract | Shared catalogue owns Win64 arguments and guest-valued pointers; native signature realization is checked against the selected ABI. |
| H07 — Guest bodies/calls/returns | Already portable guest contract; BUILD owns future unit ABI | Keep protected continuation/native-stack separation and normal lifting. HOST.2c qualifies Windows lowering, including callbacks and terminal propagation. |
| H08 — Guest unwind/exception metadata | Owned by existing loader/analysis/EXEC | Preserve guest admission; regenerate native unwind separately in HOST.2a. No guest exception delivery is added. |
| H09 — Mach-O generation, verification and linking | Isolated by HOST.1; Darwin backend retained | Product inspection/link policy is separate from shared emission/staging. COFF/PE backend remains HOST.2a. |
| H10 — Toolchain/runtime/startup configuration | Isolated by HOST.1 | Target-compatible artifacts and native tools are explicit inputs, independent of compiler-host identity. HOST.2a qualifies Windows SDK/CRT and archive compatibility. |
| H11 — Native tool execution | Isolated as build-machine responsibility | Reuse LLVM argument-vector launch and retain actual errors. Windows-hosted compiler path/launch work is deferred independently of Windows products. |
| H12 — Opened compiler input | Already isolated build-machine owner; POSIX implementation retained | `InputFile` pins opened identity and snapshot. A Windows-hosted compiler needs matching acquisition/share/identity semantics; no guest filesystem change. |
| H13 — Compiler paths/dependency lookup | Build-machine implementation intentionally retained | Keep current POSIX path representation and guest DLL spelling separate. Windows wide-path compiler implementation is outside HOST.2a's cross-generation requirement. |
| H14 — Staging/publication | Isolated build-machine owner; POSIX mechanism retained | Existing alias checks, destination-local staging, validation-before-rename and rollback stay authoritative. Windows filesystem publication awaits its own compiler-host consumer. |
| H15 — Compilation measurements | Owned by BUILD measurement contracts | Keep platform-conditioned RSS provenance/units; measurement does not determine target configuration or product support. |
| H16 — Logical address space | Already portable; MEM authority | One allocation/backing/view/page-state model. Host memory never becomes a second registry. |
| H17 — Ordinary backing bytes | Already portable | Keep vector/array owners and existing MEM borrowing/teardown. HOST.2b qualifies these on Windows without requiring sparse VM. |
| H18 — Native sparse backing experiments | Owned by MEM.2b | No production interface extracted from an unimplemented reservation consumer. Windows mechanisms require MEM adoption. |
| H19 — Logical protection/query | Owned by MEM and Win32 semantics | Keep guest page state, per-view protection and commitment authoritative; native protection calls do not replace them. |
| H20 — Tokens/native TLS routing | Already portable | Core nonrecycled guest tokens and C++ `thread_local` remain distinct. No unnecessary native TLS wrapper. |
| H21 — Managed lifecycle | Already portable; EXEC authority | One synchronous managed chain, tagged outcomes and settlement before return. Native startup consumes the result. |
| H22 — Scheduling/concurrent state | Owned by EXEC/CONC | Existing guest thread records do not imply host threads or scheduling. No new Windows thread engine. |
| H23 — Guest dynamic TLS | Already portable; Win32 authority | Guest slot bitmap/values and primary-thread state remain independent of native TLS indexes. |
| H24 — Guest critical sections | Already portable bounded contract | Keep guest token/depth and current contention rejection. Do not embed native Windows synchronization objects in guest bytes. |
| H25 — Faults and native exceptions | Owned by EXEC/CPU | Preserve checked tagged faults/legacy guards. Native fault-to-guest recovery remains unimplemented. |
| H26 — Owned native output | Isolated by HOST.1 | Private host output owner hides platform resource values; Darwin owns duplicates, native classification and exact write prefixes. Windows implementation is HOST.2b. |
| H27 — Guest standard handles and error adaptation | Isolated by HOST.1 | Win32 holds host output owners through a private contract and maps native categories to existing guest outcomes; opaque guest handles remain Win32-owned. |
| H28 — Native write/signal details | Intentionally retained as Darwin-specific implementation | Darwin pipe/regular-file/socket/signal mechanics stay beneath output contract. Real Windows partial-effect/error behavior is HOST.2b qualification. |
| H29 — CRT streams | Isolated by HOST.1 at the native output boundary | FILE layout, text conversion, buffering, return/errno and terminal flush remain legacy CRT semantics. A native Windows CRT is not substituted. |
| H30 — Native yield/wait | Isolated by HOST.1; Darwin implementation retained | Win32 selects behavior; private host wait contract supplies mechanisms. Windows wait/error evidence is HOST.2b; cancellation is IO/EXEC work. |
| H31 — Startup orchestration | Isolated by HOST.1 | Shared registration/run/retirement is separate from Darwin native entry, host inputs and output policy. Windows entry/capture is HOST.2a/2b. |
| H32 — Completion rendering | Isolated by HOST.1 | Full tagged guest value survives shared orchestration; Darwin policy renders low eight bits. Windows DWORD native exit is HOST.2a/2c. |
| H33 — Guest process parameters | Already portable guest serialization; native capture is startup-owned | Explicit guest byte/UTF-16 layouts remain independent of host `wchar_t`. Windows host capture/conversion is HOST.2a/2b. |
| H34 — Dependency/provider loading | Owned by RTP and loader contracts | Current import binding remains shared. General native DLL delegation/unload does not follow from Windows host selection. |
| H35 — Buffer ownership/publication | Owned by MEM/IO/EXEC | Preserve synchronous checked borrows, guest validation and terminal settlement. No pending operation/lease/cancellation architecture is introduced. |
| H36 — Files/sockets/async APIs | Owned by IO/FS/NET | Current output mechanisms admit no broader guest APIs. Future families consume their accepted semantic contracts. |
| H37 — Runtime source selection | Isolated by HOST.1 | Select current backend source set explicitly; preserve runtime-only build and static runtime/startup archives. Unsupported Windows production source selection fails until HOST.2b exists. Linux mechanism/analysis builds remain separately identified. |
| H38 — Compiler/dependency/toolchain admission | Existing build contracts retained; new Windows product inputs deferred to HOST.2a | Keep current pins and compiler/profile gates. A Windows-hosted compiler is separate work, not a hidden prerequisite. |
| H39 — Build locks/shell orchestration | Build-machine implementation intentionally retained; CI/tooling owner | POSIX locking/launchers remain valid for admitted build machines and cross-generation. Windows-hosted orchestration needs an explicit later profile. |
| H40 — Hosted setup and runner assignments | Owned by CI | Preserve ordinary macOS allocation budget and current host admission. HOST.2/3 measure/add Windows execution; a reference job is not backend qualification. |
| H41 — Differential execution/supervision | Owned by CPU/CI; Windows target consumer deferred to HOST.2c/3 | Reuse the current producer model and accepted lifecycle/independence work. Native Windows supervisor must prove termination/cleanup and preserve the other arms on failure. |
| H42 — Evidence/product validation | Owned by CPU/BUILD/CI; HOST adds native configuration inputs | Historical Mach-O validators keep their contract. HOST.3 introduces explicit Windows producer/configuration requirements, never a second instruction ledger. |
| H43 — Tests and quality inventory | Current suites retained and extended at concrete HOST boundaries | Keep Darwin semantics/negative cases, include new files in build/style inventory, and distinguish portable mechanism checks from target-native qualification. |

The deferred Windows-hosted compiler items H12–H14 and H38–H39 are not required
to cross-generate a Windows executable from an admitted Darwin build machine.
HOST.2a must still have working Windows-target tools and compatible native
runtime/startup artifacts. It may not bypass their checks because the compiler
itself runs on macOS.
