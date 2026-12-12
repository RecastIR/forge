# Minimum execution boundary

**No new profile is justified now.** For a pure function, the existing external harness already owns the host process. [E7](evidence/E7.txt) lifted the PE at RVA `0x1000`, generated both variants, created six objects and linked the two Linux x64 objects to [native_harness.cpp](../../../../tests/support/native_harness.cpp). Three pairs per variant covered ordinary addition, wrap and the sign boundary. All six results matched the inspected LEA/RET fixture. No Forge runtime, startup archive or translated application entry participated. This was a Linux executable containing a harness and retargeted code.

The distinction matters. [Resolution](../../../../compiler/src/target/configuration.cpp#L161) binds triple, machine layout and `forge.native.target` on an empty module. Every E7 function started with Darwin identity. Its Linux object came from external llc. No command accepted a Linux request through Forge. A target-resolved function could use this call shape without a standalone ELF publisher, but proving that path requires new work and review.

## ABI evidence

[E6](evidence/E6.txt) compiled the same [target-C probe](../../../../compiler/probes/native_abi.c) with LLVM 23.1.5. [E6b](evidence/E6b.txt) read the actual runtime-only GCC C++ archive observation. The generated digest remained the fixed Darwin input throughout. This isolates observed facts from asserted identity.

| Observation | Darwin ARM64 | Linux ARM64 | Linux x64 |
|---|---|---|---|
| Object / native C ABI | Mach-O, Apple ARM64 | ELF, AAPCS64 | ELF, SysV AMD64 |
| Data layout distinctions | Mach-O mangling, n32:64 | ELF, i8/i16 preferred alignment 32, n32:64 | ELF, f80, n8:16:32:64 |
| Plain char / wchar signed | yes / yes | no / no | yes / yes |
| long double size / alignment in bytes | 8 / 8 | 16 / 16 | 16 / 16 |
| Differences from Linux x64 runtime, 376 contract words | 11 | 9 | 0 |
| Ninth / tenth signed byte in the probe | adjacent stack bytes, signext | eight bytes apart, no signext | eight bytes apart, signext |
| Sequentially consistent exchange probe | ldaxr/stlxr | ldaxr/stlxr | xchg |

All 24 named layout arrays match on their numeric fields and names after stripping the alignment on the observation global and ELF `dso_local` marker. All 50 LLVM declaration lines hashed identically. Those lines do not include the definitions of numbered attribute groups. Equal arrays do not imply equal aggregate return, variadic or arbitrary C++ calling conventions. The extra byte-argument probe is a counterexample to generalization, outside the measured runtime signatures.

All layouts specify a 128-bit stack alignment. Register exhaustion still changes where arguments arrive. Preserve guest stack and Windows home space separately. Do not use native stack contents as guest state. A shared generic ARM64 exchange sequence says little about misaligned embedding, optional ISA extensions, concurrency or observed ordering. The CPU owner must retain natural alignment of both pointers, checked access, marks and the full memory-order contract. No ARM64 runtime was linked or executed.

## Conditional design, only if reopened

| Layer | Reuse unchanged | Narrow amendment or new work |
|---|---|---|
| Input and lift | Original Windows PE, selected root, guest machine admission, proofs and single semantic pipeline | No separate guest model. Keep unsupported forms rejected. |
| Target and ABI | Pre-IR resolution invariant, role and post-optimization checks, independent target-C observation strategy | Review an isolated, verification-only configuration with no CLI admission. Bind exact OS, ISA, ABI, toolchain, ELF, PIC/small, triple and TargetMachine layout. x64 needs x86 target-machine linkage and observations. ARM64 needs Linux ABI observations. Reject fallback, inconsistent features and stale optimized IR. |
| Object | Existing verifier and baseline/O2 separation | New ELF relocatable checks for class, byte order, machine, expected symbols, relocations, target options and dependency closure. Do not route through Mach-O validation or weaken Darwin checks. |
| Scalar harness | Existing signed two-word C wrapper, 64-bit bit patterns and deterministic batch protocol | Bind target C++ compiler, linker, sysroot, library versions and actual CPU. Check entry symbol, exact row count, clean EOF, status, stderr and child settlement. Exclude imported services or runtime helpers until explicitly required. |
| Managed extension | Existing process adapter, admission, mapped backing, import catalogue, full return, checked memory, retirement and public controls | Only for a measured gap. Require verified runtime role, source/member/option identity, target C vs implementation and actual link input checks for ELF. Verify output capture, signal conditions, wait, allocation failure, close and reap when exercised. No borrowed memory after close. |
| Standalone | Existing Darwin route remains authoritative | No Linux startup, app driver, ELF publishing, dynamic loader policy, deployment, process CLI or packaging needed for the above. A2 host entry and exit remain outside this boundary. |

The smallest future experiment should choose **one** ISA and a no-import function with a specific defect hypothesis. Use `x86_64-unknown-linux-gnu` with baseline x86-64 or `aarch64-unknown-linux-gnu` with generic AArch64, default baseline features and no native CPU tuning. Bind actual compiler defaults and reject unexpected requirements. These are proposals, never selectable profiles. Add runtime or service reach only if the first useful discriminating observation cannot be obtained otherwise. [Evidence rules](verification.md) apply before interpreting any result.
