# Guest and host target configuration proposal

**HOST.0 proposal; no public schema, selector or production target is added.**
The source baseline and status of adjacent work are recorded in the
[architecture report](../host-platform-portability.md). The
[source audit](source-audit.md) records where the dimensions below currently
appear. Existing PE admission, the service catalogue, MEM, EXEC and CPU
qualification remain the authorities for their respective contracts.

## 1. Three machine roles, two semantic descriptions

The **build machine** runs Forge and its tools. The **guest** is the machine and
operating-system environment that the input program expects. The **execution
host** runs the generated native program and Forge runtime. These can all differ.
An x86-64 Linux machine emitting a Windows object is neither Windows execution
evidence nor a Linux guest implementation. A Windows-hosted Forge compiler is
also a separate deliverable from cross-generating a Windows object on Darwin.

LLVM's target triple and data layout describe generated native code. They do not
identify the input program's address arithmetic, guest API compatibility,
resource ownership, providers or execution admission. The layout must agree with
the selected code generator; it is not a request to give guest pointers the
host's representation. [LLVM language reference](https://llvm.org/docs/LangRef.html#data-layout)
and [Clang cross-compilation](https://clang.llvm.org/docs/CrossCompilation.html)
are upstream contracts, not proof that Forge implements the proposed selection.

**Recommendation:** resolve two immutable semantic descriptions plus a native
toolchain selection. Keep build-environment provenance alongside them. Make the
current pair explicit before admitting the first alternative. Do not add a
generic backend registry or a universal guest-machine hierarchy during HOST.0.

## 2. Required dimensions and their owners

| Domain | Independently represented dimensions | Authority and admission rule |
| --- | --- | --- |
| Observed input | Exact image bytes, executable format/version, machine, entry metadata, sections, imports, relocation and unwind/TLS metadata | Existing loader/parser. These are observations, not CLI overrides. Conflicting requested ISA/format must be rejected before recovery. |
| Guest architecture | ISA family, execution mode, instruction/address operand semantics, endian rules, required architectural features | CPU/frontend. `x86` in 32-bit mode and `x86-64` in long mode are distinct interpretations even when LLVM emits the same host ISA. Feature-model work remains CPU.1. |
| Guest data model | Pointer storage width, integer/handle widths and signedness, layout/packing, effective-address rules, valid address policy | Guest ABI and platform policy. A wide internal address carrier does not widen guest fields. Checked extents and modular instruction arithmetic retain different owners. |
| Guest ABI | Entry/call/return conventions, stack/home-space rules, preserved state, callbacks, varargs/aggregates and guest unwind interpretation | ABI/frontend and EXEC. Current `win64` catalogue and bounded callbacks remain authoritative; a generic C ABI spelling is insufficient. |
| Guest platform | Windows API compatibility profile, startup/termination contract, namespace policy, error semantics and admitted OS mechanisms | Win32/CRT/provider owners. An exact native Windows version in a receipt is not the guest compatibility profile. |
| Guest execution admission | Selected roots, image/base configuration, bounded instruction forms, single managed execution, permitted services and continuation/effect contracts | Existing recovery, CPU, MEM, EXEC and service catalogue. HOST may neither enlarge nor bypass these gates. |
| Host architecture | Native ISA, endianness, CPU model and required features | Native target selection. Minimum features must be explicit; using the build machine's `native` CPU must not silently constrain a distributed executable. |
| Host ABI | Native calling convention, native C/C++ data model, aggregate/result lowering, object ABI, unwinder and runtime-library family | Target machine and native runtime build. MSVC-compatible and MinGW environments are separate configurations until qualified. |
| Host platform | OS family, minimum supported runtime level, SDK/import-library selection, loader/startup conventions and native resource mechanisms | Host runtime/output backend. The binary must be rejected or report a host-configuration failure if its required execution capabilities are absent. |
| Native product | Object/executable format, machine, subsystem, relocation/code model, symbol decoration, section/unwind policy, link mode and packaging | Output stage. Verify the emitted product against the resolved selection, not against filename extensions or linker success. |
| Forge native ABI | Public runtime ABI version, artifact descriptor version, internal body invocation contract and native structure layout | Existing runtime headers and compiler emission; future BUILD contract if adopted. Neither guest ISA nor a target triple implies ABI compatibility. |
| Provider composition | Guest contract/ABI, implementation identity, implementation ISA when relevant, state/allocator ownership, effect/callback contract and selected adapters | RTP/provider resolution and existing service catalogue. Same export spelling and native availability cannot select a provider by themselves. |
| Evidence | Case/input, observer, comparison/definedness policy, producer, toolchains, all required target/reference configurations and actual outcomes | Existing evidence owners and CPU qualification evaluator. Host identities extend configurations, not a new support ledger. |

These axes are separately represented, but they are not a promise of an arbitrary
Cartesian product. For example, PE32+ AMD64 input is inconsistent with a 32-bit
guest mode; a COFF machine field must match its native target; and a runtime
compiled for the SysV x64 ABI cannot satisfy a Windows x64 native adapter merely
because both use 64-bit pointers.

## 3. Prospective profile admission

| Guest → execution host | Purpose | Required changes beyond today's implementation | Status in HOST.0 |
| --- | --- | --- | --- |
| Windows x64 → macOS ARM64 | Existing primary pair | Make its existing selection and native ABI checks explicit while preserving admission and outputs | Sole production implementation target; this report does not requalify it |
| Windows x64 → Windows x64 | Isolate shared guest semantics from ARM64/Darwin mechanisms; preservation foundation | Windows target/layout, COFF/PE generation and verification, runtime/compiler host portability, startup and native ABI/resource qualification | Proposed first additional host; no integrated execution result |
| Windows x86 → Windows x64 | Preserve 32-bit applications in a native 64-bit container | PE32/frontend/mode support, x86 effective-address/stack/ABI/layouts, providers/callbacks and qualification, plus Windows host | Future guest work under ARCH/CPU; not a dependency of the first Windows x64 host |
| Windows x86 → macOS ARM64 | Exercise guest-width and host-ISA separation | Same x86 guest work, qualified ARM64 lowering and guest API layouts; existing host mechanisms where applicable | Future guest profile; not established by 64-bit internal carriers |
| Windows x64 → Windows ARM64 | Same OS with different generated ISA | Native ARM64 Windows ABI, COFF/PE machine, runtime/startup/unwind/toolchain and memory-event qualification | Future host profile. ARM64EC or mixed x64/ARM64 module loading is a separate product, not implied |
| Windows x86/x64 → Linux x64/ARM64 | Exercise another native OS and ABI | Selected guest frontend, ELF/native ABI and startup, Linux mechanism implementations, namespace/runtime semantics and qualification | Future hosts. A Linux build, ELF probe or lint result does not establish them |

32-bit guest pointers remain 32-bit values in guest memory when hosted by a
64-bit native executable. Their normalized internal carrier can be 64-bit.
Native pointers may address storage above 4 GiB because the resolver maps guest
addresses to backing-relative byte ranges. A future identity-mapping fast path
would introduce a separate placement requirement and must be justified and
qualified; it is not required for the first Windows host.
[ARCH.1](../guest-architecture-extensibility.md) and
[MEM address ownership](../../guest-memory-architecture.md) supply this boundary.

## 4. Resolution flow and failure behavior

The following are conceptual values and operations, not new class definitions:

1. **Parse observed guest facts.** Keep file/machine facts, recovery inferences
   and user-requested policy separate. Validate a supported guest interpretation.
2. **Resolve the host product.** Select a named admitted host configuration,
   explicit native ABI/toolchain, minimum OS/CPU features and output kind. An
   omitted selector continues to mean the existing Darwin ARM64 configuration.
   An unknown or unavailable pair fails before executable publication.
3. **Validate composition.** Match guest provider contracts, memory/execution
   assumptions, runtime/artifact/body ABI and native toolchain. Keep adapter
   requirements explicit. Report unsupported guest profile, unsupported host,
   incompatible runtime, missing native tool and invalid configuration separately.
4. **Create the target machine before host-layout-sensitive IR.** Obtain and
   record its layout; construct all native structures, helper signatures and
   target-sensitive attributes consistently. A disagreement with the runtime's
   target-compiled layout is an error, not a warning.
5. **Recover/lift using the admitted guest semantics.** Share the semantic
   recovery pipeline. Produce each host's module from the same coherent guest
   interpretation, but do not retarget an already optimized Darwin module by
   editing only its triple. Optimizations may already have consumed its layout.
6. **Verify, generate and link.** Verify LLVM IR and native artifacts; bind the
   correct runtime/startup archives and libraries. Publish only after complete
   product validation through the existing output transaction.
7. **Validate runtime admission.** Check the native artifact/runtime contract and
   capabilities that cannot be established at build time. Retain the existing
   process occurrence and execution owners. Do not silently fall back to direct
   guest execution, Wine, a host DLL or an unrequested target.

Native input/output operations belong to the **build-machine** substrate:
snapshot an opened input, retain its physical identity, create private staging,
check aliases and publish atomically on that filesystem. The runtime's native
memory/I/O operations belong to the **execution-host** substrate. They are
different consumers even if their first implementation runs on the same OS.
This distinction avoids coupling cross-compilation to a native Windows compiler
installation and avoids treating Win32 guest file services as compiler file I/O.

### Illustrative resolved pair

The following is explanatory notation only. It is intentionally **not** a
manifest accepted by Forge, a new cache format or an admitted Windows profile.

```text
Observed guest:  PE32+ / IMAGE_FILE_MACHINE_AMD64 / exact input digest
Guest machine:   x86-64 long mode; guest pointers 64; little endian
Guest ABI:       existing bounded Windows x64 entry/service contract
Guest execution: existing single managed occurrence and admitted instruction set
Host proposal:  x86_64-pc-windows-msvc; COFF object; PE32+ executable
Native ABI:      Microsoft x64; selected C/C++ runtime and unwind configuration
Layout:          derived from the exact target machine, never copied from guest
Runtime:         exact Forge runtime/artifact ABI + target-compiled layout identity
Providers:       explicit existing guest service contracts with Windows mechanisms
Toolchain:       exact LLVM, linker, SDK/import libraries and runtime artifacts
Admission:       Windows host remains unavailable until HOST implementation gates pass
```

Do not invent a historical-Windows compatibility version from the PE subsystem
version. Input metadata, selected compatibility policy and measured reference OS
must all be retained, with discrepancies diagnosed.

## 5. Native layout and guest state

The current `ContextLayout` explicitly describes native `forge_rt_execution`
storage. The same structure contains guest register integers, native pointers and
runtime tokens. Native `ptr` fields follow host layout; an `i64` guest register
does not become a native register assignment. The host compiler and emitted IR
must independently agree on field offsets, sizes, alignments and adapter
signatures. Existing C++ assertions are useful but do not constitute a complete
cross-target layout oracle. [Current layout](../../../compiler/src/lift/execution_context.cpp)
· [Native ABI](../../../runtime/include/forge/process.h)

HOST.1 should define a small target-compiled `sizeof`/`alignof`/`offsetof` oracle
for every structure actually shared with generated code, including nested
results and descriptors, and compare it with LLVM `DataLayout`. Reject mismatched
runtime artifacts before invoking translated code. Keep this target-specific
native layout separate from the guest's serialized structures and provider ABI.
Do not introduce a second writable architectural-state owner.

Both initial hosts are little endian and have 64-bit native pointers, which
reduces the first comparison. This is not evidence that all aggregate layouts,
native `long`/`wchar_t` types or C++ library ABIs coincide. Guest structures remain
explicitly serialized at their guest widths; native C++ objects never become a
portable artifact format. The current flags and register-origin representations
retain their documented observation limits. A host target choice cannot make an
asynchronous snapshot valid. [EXEC.1](../guest-execution-state-research.md)

## 6. Artifact identity and invalidation

Use the existing BUILD/RTP ownership direction. Do not create a HOST cache,
provider lockfile or compilation manifest alongside those tracks. The table
defines inputs that their future authoritative identity must consume. BUILD.1
is unmerged at the [recorded head](../host-platform-portability.md#active-work-inspected-separately).

| Identity or evidence | Inputs that change compatibility | Required consequence |
| --- | --- | --- |
| Guest interpretation/recovery | Input bytes/metadata; ISA/mode/ABI; roots; selected load base and relocation; provider binding/effect facts; admission and semantic versions | Re-evaluate dependent recovery/proofs. Host independence is permitted only if the summary demonstrably consumed no host-specific facts. |
| Emitted IR | Complete guest semantic snapshot; host triple/layout/ABI/features; execution/body ABI; lowered helper and provider contracts; layout-sensitive options | Regenerate before optimization on any incompatible change. Equal function names are not compatibility evidence. |
| Native object | Exact IR/summary contract; LLVM version/build and options; CPU/features; code/relocation model; native format/unwind policy; runtime ABI | Separate Windows x64, Darwin ARM64 and optimization configurations even when source bytes coincide. |
| Linked product | All object identities; runtime/startup archives; libraries/SDK/linker; link flags/subsystem/minimum OS; complete assembly and packaging rules | Re-link and revalidate. Machine-field agreement alone cannot prove native ABI or semantic compatibility. |
| Provider selection | Guest API/CRT identity; ABI/layout; implementation identity; state/allocator domain; callbacks/effects; adaptation policy | Re-resolve affected bindings and dependent proofs; no spontaneous selection of a newer native DLL at execution. OS-loaded system modules are constrained by the qualified deployment profile. |
| Qualification | Exact guest input; native artifacts; build/host configuration; observer and comparison contract; runtime/provider identity; required stages | New applicable evidence where required. Historical success and unchanged-source checks remain distinct from current qualification. |

Use canonical encoding, explicit schema versions and stable ordering at the
owning BUILD/RTP consumer. Preserve meaningful order and multiplicity. Native
pointers, absolute workspace paths, host HANDLE values and wall-clock timestamps
are not semantic cache keys. File hashes bind bytes; they do not prove that the
bytes implement the requested contract.

### Static requirements versus discovered capabilities

The selected backend can declare requirements such as an API family, a minimum
OS level or an alignment guarantee. At execution, query native page size and
allocation granularity, and validate any admitted dependency. Do not encode a
probe machine's page size as the guest page size. If code specialization consumes
a discovered native property, bind that assumption into the product identity and
check it before execution. Otherwise retain it as runtime provenance/capability
data. Guest commitment, retained backing and host residency stay separate.

## 7. Negative admission and compatibility cases

These are **required future HOST.1/HOST.2 checks**, not tests run by HOST.0:

| Case | Expected refusal or observation |
| --- | --- |
| PE machine/mode or pointer-width mismatch | Reject before decoding/recovery; do not reinterpret bytes under a convenient host ISA |
| Windows object supplied with Darwin runtime/startup | Reject incompatible native product/ABI before link or runtime invocation |
| Matching COFF machine with different execution-structure layout | Layout/ABI mismatch; no attempt to run |
| Same triple but changed CPU feature/minimum OS requirement | Distinct product identity and execution preflight |
| Changed provider callback/effect contract under same export names | Reassess binding/proofs; stale object reuse rejected |
| Same guest bytes at a different selected load base | Different configuration where addresses are baked into the current artifact |
| Retargeting optimized Darwin IR with a Windows triple | Reject the unsupported reuse route; regenerate target-sensitive IR |
| x86 pointer truncation, high-bit handles or wrong structure width | Checked guest-ABI adaptation failure, not silent narrowing |
| Native API absent or native allocation failed | Host-configuration/acquisition failure with original guest state unmodified where the existing transaction promises it |
| Unknown host or unqualified feature | Explicit unsupported configuration; no native guest-instruction fallback |

These checks establish configuration integrity. Actual guest correctness still
requires the [three-path qualification plan](qualification.md).
