# Comparative qualification of reusable leaf runtime components

Follow-up: [RTP.3 — runtime provider architecture](../runtime-provider-architecture.md)
is the canonical specification that consumes these findings. The decisions and
measurements below remain revision-specific and are not amended by it.

**RTP.2a.** Audited `main`:
[`fe170b53061a9e11847d7a3ac0a47d42e629b26b`](https://github.com/RecastIR/forge/commit/fe170b53061a9e11847d7a3ac0a47d42e629b26b),
December 5, 2026. [RTP.1, PR #43](https://github.com/RecastIR/forge/pull/43) and
[RTP.1a, PR #45](https://github.com/RecastIR/forge/pull/45) are merged in this audit.
The research adds original opt-in probes and evidence, not a provider or production
runtime change. Start with the [evidence and reproduction guide](runtime-leaf-qualification/README.md).

## Decision

**Retain Forge's checked `crtStrcmp`. Defer production `fmax` support.** Neither
operation currently justifies an upstream-provider integration task.

The complete retained Windows string corpus agrees exactly with the real Forge
service at both optimization levels. Musl's raw subtraction has the right sign
but not the selected runtime's complete integer result. Normalization repairs
that one distinction; it does not supply guest-memory authority, checked fault
propagation or an efficient maintainable borrow. Adapting the seven-line donor
algorithm to the existing checked operations would leave essentially all of the
current implementation responsibility with Forge.

For `fmax`, fresh Windows execution identifies a concrete UCRT contract and a
counterexample to result-only qualification: the Windows-compiled musl body
returns identical result bits but differs in exception flags. Compiler/header
configuration changes the classification instructions and helper closure. In
addition, the current service ABI does not admit floating-point arguments/results,
and guest FP status/control ownership is not established. No host environment is
silently promoted to guest architectural state.

| Candidate/route | Decision for the examined contract | Reason |
| --- | --- | --- |
| Existing checked `crtStrcmp` | **Retain** | Exact retained Windows vector, authoritative guest reads and explicit failure semantics already implemented. |
| Raw musl `strcmp` | **Reject unchanged substitution** | 64,797 exact integer differences in 65,590 cases; sign agreement is insufficient. |
| Unadapted Darwin native `strcmp` | **Reject unchanged substitution** | The same 64,797 exact differences occur in native ARM64 execution. Normalization needs its explicit profile rule before any future memory bridge is considered. |
| Musl plus normalization and checked access | **Retain existing implementation** | Return adaptation is small, but rewriting fallible reads and status propagation retains the substantive Forge algorithm. |
| Native musl/Darwin `strcmp` over guest storage | **Defer integrated use** | No qualified scoped string borrow; MEM.2b must establish extent, lifetime and the implementation's actual access footprint. |
| Full-string preparation as a generic `strcmp` bridge | **Reject** | It can add a fault after an earlier decisive pair; valid return vectors alone conceal this difference. |
| Preserved musl string body | **Defer provider adoption; retain independent-EXE evidence** | The O0 body executes through Forge on Darwin ARM64; O2 is rejected on a prefixed NOP. Neither result admits DLL providers or multi-image binding. |
| Unchanged Windows-compiled musl `fmax` | **Reject for the measured full UCRT result-and-state profile** | Result bits agree but required observed FP exception effects differ. |
| Darwin native `fmax` forwarding | **Reject unchanged forwarding for this profile** | 608 result-bit and 32 portable-flag differences per 3,200 cases, before guest ABI/state integration is considered. |
| Native/reused/adapted `fmax` in Forge | **Defer support** | First needs a real consumer, guest XMM ABI lowering and a minimal explicit FP state/effect contract. |
| Preserved `fmax` guest execution | **Defer** | FP/SIMD instruction/state support is absent; the ordinary Windows body experiment does not establish Forge execution or DLL admission. |

These decisions apply to the named files/configurations and runtime profiles.
They do not extrapolate from two leaves to general CRT compatibility or reject
the coherent stateful-component work in RTP.2b.

## Evidence authority and current-source audit

The [source audit](runtime-leaf-qualification/source-audit.md) explains the relevant
implementation; its [hash ledger](runtime-leaf-qualification/source-audit.json)
binds the inspected files to this main revision. The existing
[service catalogue](../../runtime/include/forge/service_signature.h), guest-memory
contracts and RTP.1/RTP.1a provenance remain authoritative. The new receipts are
experimental observations, not a second provider catalogue, signature schema or
memory map.

Labels used throughout:

- **Measured:** a new executed observation in the explicitly named environment.
- **Retained:** previous evidence replayed with its producer/corpus identities.
- **Source-supported:** an inspected source or instruction property.
- **Documented:** a published runtime/language contract.
- **Engineering assessment:** a cost or design implication, not a measurement.
- **Blocked/deferred:** an unexecuted or unsupported stage, never a successful qualification.

At this revision the MEM.1a contract, CONC.1, EXEC.1 and EXEC.2a are present.
MEM.1b, MEM.2a and MEM.2b remain future work. In particular,
`forge_rt_resolve_process_scalar` is an instruction-scoped mechanism for at most
eight bytes in one eligible row, not an unbounded native C-string service borrow.
Current `GuestBuffer` operations remain authoritative. The managed process still
admits one execution; no experiment changes that restriction.

The catalogue binds `msvcrt.dll!strcmp`, promises last-error preservation, and
rejects `Value::Float` with the diagnostic that XMM lowering is required.
`forge_rt_execution` does not contain a full XMM/x87/MXCSR environment. DLL entry
admission rejects `module.dll` with `ENTRY_DLL`. These source facts explain
integration limits separately from host execution outcomes.

## Exact qualification contracts

### Contract A: legacy MSVCRT `strcmp`

| Property | Examined requirement |
| --- | --- |
| Identity | System `msvcrt.dll`, named export `strcmp`; no UCRT/API-set/ordinal equivalence assumed. |
| Reference | Windows Server 2022 Datacenter, build 20348.5870; MSVCRT 7.0.20348.5756; SHA-256 `dde047f12a6b954773284e058631d9939ed1ef1d0f853d4343c320774129ab6e`. Fresh receipt records the actual loaded path and resolved export. |
| ABI | `int strcmp(const char *, const char *)`; two Windows x64 pointer arguments in RCX/RDX; observable signed 32-bit result in EAX. Upper register bits are not a separate promised result. |
| Valid input domain | Readable NUL-terminated byte strings; ordinal unsigned-byte comparison, independent of locale. Aliasing and identical read-only pointers are permitted. |
| Result profile | Language and Microsoft documentation require a negative/zero/positive relationship. The exact observed reference vector returns normalized `-1/0/+1`; this stricter profile is explicitly selected for comparison. |
| Memory effects | Input reads only; no retained pointer or persistent allocation in the scalar algorithm. Forge additionally requires authoritative checked guest access and its current structured faults. |
| Error state | Guest CRT errno and thread last error remain separate owners. Sentinel observations cover actual legacy errno, caller errno and last error; the Forge catalogue's preservation contract remains in force. |
| Invalid domain | Inaccessible/nonterminated/null strings characterize the selected implementation and Forge's checked guarantees; they do not become universal C or Windows requirements. |
| Upstream | Musl v1.2.5, revision `0784374d561435f7c787a555aeab8ede699ed298`, `src/string/strcmp.c`, as pinned by [RTP.1a provenance](runtime-component-sourcing/provenance-leaf.json). |

Microsoft's [comparison documentation](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/strcmp-wcscmp-mbscmp)
specifies the sign relationship and distinguishes `strcmp` from parameter-validating
multibyte functions. Its [x64 ABI](https://learn.microsoft.com/en-us/cpp/build/x64-calling-convention)
defines argument/result locations. The complete observed integer is nevertheless
visible to an existing compiled caller; an ISO C sign-only argument cannot prove
binary equivalence to this selected implementation.

### Contract B: UCRT binary64 `fmax`

| Property | Examined requirement |
| --- | --- |
| Identity | System `ucrtbase.dll`, named export `fmax`. The harness resolves the function and `_errno` from that same module and checks the resolved function owner. |
| Reference | Windows Server 2022 build 20348.5870; UCRT 10.0.20348.5756; SHA-256 `d06d0a421398fb663c6c49586e09774143460fdb1dce489aa9844846b9398555`. |
| ABI | `double fmax(double, double)`; IEEE binary64 operands in XMM0/XMM1, result in XMM0. No long-double or C++ overload is substituted. |
| Runtime-family boundary | Fresh `GetProcAddress` finds no `fmax` export in the selected legacy MSVCRT. UCRT provides this experiment's operation; no legacy MSVCRT or API-set binding is implied in Forge. |
| Documented behavior | Return the larger numeric operand; one NaN yields the other operand; two NaNs yield NaN. The numeric result is exact and does not depend on rounding. `_matherr` errors are not used. |
| Selected observational profile | Preserve exact result bits, signed-zero selection, NaN class/payload/sign, relevant masked FP flags, rounding mode, errno and last error as measured. Where documentation is silent, label this exact-version observation rather than a universal contract. |
| Guest memory | No pointer argument or guest buffer. ABI and FP state are still observable execution effects. |
| FP environment scope | Four rounding modes; default masked environment; clear flags and pre-existing divide-by-zero flag. Unmasked traps, alternate flush modes and arbitrary x87 contexts are unqualified. |
| Upstream | Same pinned musl revision, `src/math/fmax.c`, hash and original source identity from [RTP.1 evidence](runtime-provider-bootstrap/experiment-evidence.json). |
| Current Forge | No `fmax` service, no admitted `Float` service signature, no qualified guest FP state bridge. |

The operation stays `fmax`; the UCRT export provides the bounded reference, so no
substitution is necessary. [Microsoft's fmax documentation](https://learn.microsoft.com/en-us/cpp/c-runtime-library/reference/fmax-fmaxf-fmaxl)
supports the documented row. It does not, by itself, specify every signaling-NaN
payload or exception observation. The harness therefore reports both documentation
and exact implementation behavior.

## String comparison results

### Complete retained vector and real Forge calls

RTP.1a's original producer, LF/CRLF source identity, 65,590 ordered inputs and
complete result digest are verified before replay. The corpus is imported from
its original generator; a separately calculated result vector is used only after
its digest equals the retained Windows vector. Existing evidence is not replaced
or silently regenerated.

| Linux execution, each at O0 and O2 | Exact differences from Windows | Sign differences |
| --- | ---: | ---: |
| Actual Forge checked service in a managed invocation | 0 / 65,590 | 0 |
| Pinned native musl source | 64,797 / 65,590 | 0 |
| Native musl with explicit normalization | 0 / 65,590 | 0 |
| Dynamically resolved glibc `strcmp` | 64,797 / 65,590 | 0 |
| Normalized host call | 0 / 65,590 | 0 |
| Full-string staging plus normalized scalar result | 0 / 65,590 | 0 |

The last row is deliberately a negative implementation: it passes the ordinary
return-value vector while failing a relevant access-equivalence test. Guest errno,
guest last error and incidental host errno have zero observed changes in the real
Forge calls. [Actual-service evidence](runtime-leaf-qualification/forge-linux-evidence.json)
and [host/source evidence](runtime-leaf-qualification/strcmp-linux.json) keep those
distinct objects and execution stages separate.

Fresh Windows and native Darwin ARM64 replay the same complete corpus. The real
Forge service also has zero exact differences on Darwin at O0/O2, both normally
and with ASan/UBSan. Darwin's dynamically resolved native `strcmp` has 64,797
exact differences and zero sign differences, just as the raw source does in this
corpus; explicit normalization matches. Wine measurements remain a separate
comparison, never the Windows oracle. The
[cross-platform evidence](runtime-leaf-qualification/README.md#hosted-reference-execution)
records actual native execution separately from cross-compilation and linkage.

### Access, boundaries and fault behavior

The host probe executes 435 child-isolated guard cases per optimization: 87 per
candidate, of which 83 use valid C strings. The two input boundaries vary
independently. Cases include empty strings, long equal prefixes crossing an
accessible page, NUL immediately before a guard, a late difference followed by
a valid NUL, high-bit bytes, identical pointers, unaligned and overlapping
read-only ranges. The Windows harness separately captures 40 placements per
candidate/build using native `VirtualAlloc`/`VirtualProtect` and child processes.

Four Unix cases and five Windows cases intentionally leave the valid string
domain. A first difference immediately before an inaccessible tail and an early
difference before a later inaccessible region allow the incremental scalar
comparison to finish; complete-string preparation reads farther and faults.
Equal prefixes that reach inaccessible storage fault before a result exists.
Raw signal/Windows exception-termination observations are retained. The Windows
access-violation termination is `0xc0000005`; Wine's wrapper/debugger outcome is
reported as Wine behavior, not translated into that code without evidence.

The real Forge harness additionally asserts fourteen memory cases, including
an equal prefix spanning distinct native backings, early results before holes,
left/right first-fault ordering, read denial, null inputs, an address-addition
overflow and a NUL at synthetic guest address `UINT64_MAX`. Faults preserve the
result sentinel and report the checked fault address/access/reason. A synthetic
high guest address is not a Windows allocation claim. The harness registers an
enormous numeric guest reservation envelope with small sparse backings; it does
not reserve or allocate an equally sized host virtual-memory range. These new
boundary calls observe standalone checked-service failures. Generated terminal
fault propagation remains source-supported and separately covered by retained
EXEC.2a evidence.

Source and instruction evidence are deliberately bounded. Musl dereferences
ordinary pointers, may reread deciding bytes and does not impose C left-to-right
sequencing on comparison operands. The inspected scalar objects use byte loads.
Guard success cannot rule out extra same-page reads, establish speculative
hardware behavior or prove an exact order for a host-library implementation.
Darwin shared-cache code is not described as a hashed standalone library when
the resolved file is unavailable. The existing checked Forge implementation
explicitly reads the left byte, then the right byte, and stops after the decisive
pair. [Detailed access findings](runtime-leaf-qualification/strcmp-findings.md)

### Memory-bridge assessment

| Route | Assessment and boundary |
| --- | --- |
| A. Existing checked implementation | Already owns range arithmetic, mapping/permission checks, incremental reads, result normalization and fault propagation; retain. |
| B. Upstream plus guest-aware reads | Fallible reads/status handling replace the substantive native-pointer loop. This is a permanent adaptation with little algorithm left to delegate. |
| C. Native source or host-library call | A future borrow must authorize every actual read, preserve mapping lifetime and host backing continuity, and prevent escape. CString metadata alone cannot establish the required extent. Current execution is host-owned only. |
| D. Staged input | Full-string discovery adds reads and allocation/copy failure modes. Reject as the generic current-service replacement. Separately proven complete readable extents could justify a narrower route, which would need its own contract and tests. |
| E. Preserved guest body | Ordinary Windows-compiled instructions retain the source's guest ABI. A separately linked EXE can qualify an embedded body; `ENTRY_DLL` and multi-image ownership are independent barriers. |

No guest VA is cast to a native pointer, no secondary memory map is added, and no
pointer is lent beyond existing authority. There is no production provider registry
or provider-selection change.

### Preserved Windows guest body

The original single-image EXE embeds the separately compiled pinned musl body,
compares runtime-loaded mutable image data, checks raw `-25` and normalized `-1`,
and imports only `kernel32.dll!ExitProcess`. Both O0 and O2 execute on actual
Windows with exit 42. The PE digests and disassembly bind that evidence to the
ordinary Windows x64 ABI; no DLL is relabeled to obtain admission.

On Darwin ARM64 the O0 specimen passes Forge lifting, native publication and
execution, returning 42 with empty stdout/stderr. The O2 specimen is rejected
with `LIFT_UNSUPPORTED_PREFIX` at RVA `0x1056`: `NOOPW`, bytes
`662e0f1f840000000000`, in the compiled musl function at RVA `0x1040`.
**No O2 executable is published.** This is a concrete instruction-admission
limitation, not a numerical discrepancy or a reason to weaken publication gates.
The O0 success qualifies one independent embedded function body; it establishes
neither DLL-provider loading nor cross-image binding. The
[guest receipts](runtime-leaf-qualification/README.md#guest-body-reproduction)
preserve every stage separately.

## Floating-point results and optimization effects

The FP corpus has twenty exact binary64 patterns: finite/equal values, both
zeros, both infinities, minimum normal, minimum and maximum subnormals of both
signs, and quiet/signaling NaNs with distinct signs/payloads. Its 400 ordered
pairs run under four rounding modes and two flag seeds: **3,200 cases per
implementation/build**. Five variants, including two ABI identity controls,
produce 16,000 complete records per build.

Inputs arrive as hexadecimal integers. C representation transfer and a separately
compiled function-pointer call carry them across the measured ABI; Python does
not convert them to floats. Left/right identity controls exercise the same path
and reveal any signaling-NaN quieting or exception introduced by the transfer.
Each record retains result bits, flags before/after, control state, rounding,
runtime errno, harness errno and last error where meaningful. Raw host flag
constants are mapped to an explicit shared bit encoding, not confused across OSes.

| Measured source/compiler environment | Result-bit differences versus its local runtime | Portable fenv flag differences | Scope |
| --- | ---: | ---: | --- |
| Linux GCC 14.2 / glibc 2.41, musl O0 and O2 | 616 / 3,200 | 32 / 3,200 | Host comparison, not Windows qualification |
| Windows LLVM-mingw 18.1.8 / selected UCRT, musl O0 and O2 | 0 / 3,200 | 576 / 3,200 | Fresh Windows reference comparison |
| Darwin ARM64 Apple Clang 21 / libsystem_m, musl O0 and O2 | 608 / 3,200 | 32 / 3,200 | Native host-owned execution |
| Wine 8.0, identical Windows-compiled source and harness | 0 / 3,200 | 0 / 3,200 | Agreement with Wine's runtime, not with Windows |

The selected Windows UCRT is the common reference for the following comparison.
Each count is per build, with the same result at O0 and O2:

| Candidate | Exact result-bit differences | Portable flag differences | Added MXCSR status differences |
| --- | ---: | ---: | ---: |
| Linux-compiled musl | 0 | 0 | 0 |
| Darwin ARM64 musl | 0 | 0 | Not expressible as an x86 MXCSR comparison |
| Darwin native `fmax` | 608 | 32 | Not expressible as an x86 MXCSR comparison |
| Windows-compiled musl | 0 | 576 | 1,088 |
| Wine `ucrtbase!fmax` | 0 | 576 | 640 |

All entries compare 3,200 ordered cases. Native Linux/Darwin source agreement is
bounded host-harness evidence; it does not supply Forge's missing guest ABI or
state ownership. Wine's agreement with the Windows-compiled musl body on result
bits and portable flags would give a false qualification if Wine were treated
as the Windows oracle.

The Windows discrepancy is 72 ordered pairs repeated across eight FP contexts.
For example, `(1.0, sNaN)` returns the same numeric result but the selected UCRT
raises invalid while the Windows-compiled source does not. Both-NaN paths must
remain separate: a first quiet NaN can short-circuit classification and preserve
the second signaling payload. The records retain that behavior instead of
quieting or canonicalizing NaNs during comparison.

Portable fenv flags do not expose the x86 denormal-operand status bit. The
Windows source has 576 invalid-status differences and 576 denormal-status
differences, with 64 overlapping cases: 1,088 differences in the union. Wine's
runtime has 576 invalid and 128 denormal differences, with the same 64 overlap:
640 total. The comparison uses bits **added or lost relative to each call's
captured baseline**. Raw starting MXCSR values are not compared as function
effects: the harness's divide-by-zero seeding affects x87 only on Windows but
also MXCSR on Linux. No lost pre-existing flag or control-bit change is observed.
ARM64 FPCR observations and portable flags cannot qualify an absent guest
x86 denormal/control bridge.

In this toolchain the O0 source object calls `__isnan`/`__signbit` helpers; O2
inlines classification. The linked classification uses integer/sign-bit tests.
The Linux GCC build instead emits floating comparisons for relevant
classification. An unchanged source file therefore does not imply an unchanged
FP effect contract or dependency closure. This is a concrete RTP.2c requirement,
not an argument that either implementation violates every language-standard
interpretation. [Detailed FP findings](runtime-leaf-qualification/fp-findings.md)

The naive `x > y ? x : y` negative control differs from UCRT in 520 result-bit
cases and 576 flag cases per build. It exposes signed-zero and NaN differences;
ordinary finite values alone would not discriminate it. Rounding, pre-existing
flags, errno and last error are evaluated separately from result bits.
Across the four recorded environments, both identity controls preserve all input
bits and measured state; the selected calls preserve the errno/last-error
sentinels, rounding modes and pre-existing flag seeds. There are zero O0/O2
observation differences within each environment. The lossless
[FP vectors and comparator](runtime-leaf-qualification/README.md#durable-fp-vectors)
retain each value and state effect, including all negative and calibration rows.

Compilation disables builtin substitution and fast math, uses strict FP flags
where supported and keeps runtime-supplied inputs and separate translation units.
O0/O2 outcomes and disassembly are retained. No LLVM `maxnum`/`maximum` intrinsic
is accepted as a semantic substitute solely by name. No general FP/SIMD state
implementation, unmasked exception delivery or guest FP resumption is added.

## Comparative decision matrix

| Criterion | `strcmp` assessment | `fmax` assessment |
| --- | --- | --- |
| Windows semantic fidelity | Exact selected vector agrees with Forge and normalized musl; raw source differs in magnitude. Extra-read behavior is separately tested. | Exact UCRT bits and state measured; unchanged Windows source has exception-flag differences despite equal bits. |
| Guest ABI fidelity | Current catalogue and adapter are authoritative; real managed service execution is distinct from translated EXE execution. | Binary64 XMM contract identified; current service catalogue rejects it. |
| Guest-memory safety | Checked byte reads support separate backing, read-only overlap and overflow faults. Native string borrowing is absent. | No input pointers; execution-state and ABI ownership remain required. |
| Fault behavior | New checked-service failures are measured; terminal propagation is source/retained EXEC.2a evidence. Host invalid-pointer cases are isolated. No universal invalid-C-input equivalence asserted. | Masked flags observed. Unmasked traps/resumption unqualified. |
| Error/FP state | Guest errno, guest last error and incidental host errno tested separately. | Runtime-specific errno, last error, rounding and FP flags captured; no authoritative guest FP context yet. |
| Integration complexity | Native bridge is larger in responsibility than the seven-line donor loop; checked adaptation retains Forge's responsibilities. | Requires XMM lowering and state effects before any source/host adapter can be integrated. |
| Upstream reuse | Only byte-comparison arithmetic is delegated; no allocator, lifecycle or fault model is removed. | Classification/value-selection logic is delegated, but compiler/header helpers and observable exception policy remain configuration-dependent. |
| Licensing | Pinned musl MIT notice/provenance reused. Host forwarding adds no copied implementation source. | Pinned source notice plus actual helper/compiler/header closure; whole-harness startup is distinct from the leaf's object closure. |
| Maintainability | Existing implementation has no new upstream refresh/build burden. Any future borrow must be requalified per implementation/configuration. | Every configuration update needs bit/state/call-path qualification, not just source hash or ordinary numerical tests. |
| Current feasibility | Retain checked path; native guest borrowing deferred; independent body qualified only to recorded stages. | Host probes feasible; production support deferred by concrete ABI/state gaps. |

The matrix separates measured evidence from source-derived engineering judgments.
No invented numeric scores, speedups or implementation-time estimates are used.

## Integration cost, licensing and update maintenance

Measured implementation changes: **zero upstream source-body edits**, **zero new
production services**, **zero provider dependencies in ordinary builds**, and
**zero production bridge lines**. Experimental symbol-renaming definitions,
header isolation, wrapper calls and original harnesses are real research support;
they are not a zero-cost production port. The source-size observation (seven
physical lines for `strcmp`) describes the donor, not a prediction of savings.
The corresponding `fmax` donor has thirteen physical lines. Its O0 Windows
object additionally requires classification helpers from the pinned MinGW
configuration; the [FP closure analysis](runtime-leaf-qualification/fp-findings.md#compiler-header-and-dependency-closure)
records the actual files and applicable notices. A whole research executable's
startup/import dependencies are distinguished from the leaf object's closure.
Performance was not used to justify the decisions and no timing comparison is
presented as an algorithm speedup.

An eventual upstream integration would own source/license pin verification,
toolchain/header/helper closure, separately identifiable local modifications,
ABI and access/state adaptation, exact runtime-profile regressions and an update
review. A native host-library route instead depends on OS/runtime identity and
the same semantic regression burden. For these two leaves neither route currently
removes enough responsibility to justify bypassing the foundations.

[RTP.1a provenance](runtime-component-sourcing/provenance-leaf.json) owns musl's
string file notice/closure. [RTP.1 source evidence](runtime-provider-bootstrap/experiment-evidence.json)
owns the FP source pin. [Forge distribution policy](../licensing.md) remains
unchanged. Research archives retain the applicable source/toolchain notices;
no upstream checkout, generated executable, Microsoft DLL or copied proprietary
implementation text enters this PR. Host runtime files are identified in place.
The earlier ReactOS comparison remains historical and is not reopened.

For RTP.2c, refresh by acquiring the explicitly selected immutable inputs outside
the build, verifying their hashes, rebuilding in clean disposable directories,
inspecting the actual imports/helpers/instructions, replaying Windows and relevant
target comparisons, and reviewing all changes in effects and licensing closure.
Do not reuse a qualification label based only on an upstream version string.

## Contribution to the existing roadmap

| Work | Required contribution / next justified action |
| --- | --- |
| RTP.2b | Proceed independently with the coherent onexit-table family. Reuse identity, state-owner and stage-evidence discipline; examine allocator/callback/lifecycle savings that a seven-line leaf cannot demonstrate. |
| RTP.2c | Pin configuration and incorporated dependency closure, not merely source revisions. The O0/O2 math-helper difference and optimized NOP admission demonstrate why artifact inspection belongs in reproducible-provider builds. |
| RTP.3 | Define generic identity, ABI, access/effect, state ownership, lifetime and stage-specific qualification requirements through existing authorities. Keep function-specific normalization/NaN rules in their profiles. |
| RTP.4a | Own actual multi-image binding, provider data/lifetimes and cross-image calls. A successful independent EXE does not satisfy this work. |
| MEM.2a / MEM.2b | Preserve one address-space authority and decisive-read behavior. A future native borrow must justify full access extent, continuity, permissions, mutation stability, lifetime and non-escape. No roadmap reorder is necessary. |
| EXEC | Preserve terminal failure propagation and publication gates. Define the minimum XMM/FP status-control boundary only for a justified FP consumer; do not infer guest state from host fenv. |
| CONC | Later qualify mutation visibility, quiescence and borrow lifetime under actual concurrency. Single-execution guard cases establish no concurrent compatibility. |
| Bounded instruction admission follow-up | Investigate the optimized independent string specimen's rejected prefixed alignment NOP without changing this qualification's production sources or gates. |

Generic provider contracts are artifact/provenance identity, ABI/effect ownership,
memory authority, scoped lifetime, explicit failure and evidence completeness.
The exact `strcmp` integer profile and first-decisive-pair behavior, and `fmax`'s
NaN/zero/flag profile, are specific to these operations. There is no manufactured
leaf-provider implementation task: retain the evidence and use the stateful
comparison as the next independently justified consumer.

## Memory and Resource Safety

The actual-runtime harness owns stable corpus bytes and descriptors before
registration. The managed process owns thread/execution/CRT state; its native
entry borrows them synchronously. Checked reads copy one byte into automatic
storage. Mapping retirement, invocation leave, thread destruction and process
close precede backing destruction. Boundary tests use RAII and real registration
APIs, never fabricated native addresses. Guest faults write the fault slot and
preserve the result; they do not abandon a native frame or resume an exception.

Native source/host tests own their buffers and read-only mappings. Every deliberate
invalid-pointer case runs in a child; the OS reclaims resources after a terminal
fault. Returning paths release mappings and staging allocations. Dynamic-library
handles outlive every function-pointer use; the short Windows child retains its
selected System32 module until process exit. No pointer escapes into Forge.

FP harnesses retain their loaded library, materialize exact bits before a
synchronous call and restore the original host FP environment. Identity controls
measure whether the ABI transport itself changes NaNs/flags. Host, selected CRT
and guest error state are distinct. Successful local ASan/UBSan source-harness
coverage excludes host libc internals and disables LSan after a retained failed
attempt. The actual-runtime GCC sanitizer build failed before execution in
unchanged code; separately identified Darwin instrumentation is the authority for
that platform's coverage.

All instrumentation, failed attempts, native/guest stages and ordinary CI are
listed separately in the [verification record](runtime-leaf-qualification/README.md#verification).
No borrowed native guest string, concurrent execution, callback escape, arbitrary
library forwarding, unmasked FP trap or exception resumption is qualified here.
