# Managed fault and effect boundary qualification (EXEC.2a)

## Status and scope

**EXEC.2a — bounded runtime qualification.** This report measures what the existing managed execution path preserves and exposes when a supported memory operation fails after earlier guest effects have completed. It covers [EXEC.1](guest-execution-state-research.md) Q1 (a successful store followed by a faulting load) and the supported REP STOSQ part of Q2. It changes no production runtime, compiler, ABI or admission rule. The supporting test change adds two stack-fixture probes and private harness observation.

- **Starting revision:** `main` at [`6b6c6714160061b1969efb3c4fdab07ef82e4f6d`](https://github.com/RecastIR/forge/commit/6b6c6714160061b1969efb3c4fdab07ef82e4f6d). It includes MEM.1a, CONC.1 and EXEC.1.
- **Tested implementation revision:** [`6e056fdf8ffe359aa2a96b51fa86b014c89a4e7a`](https://github.com/RecastIR/forge/commit/6e056fdf8ffe359aa2a96b51fa86b014c89a4e7a). Every runtime result below was observed at this commit. The following commit on the same branch adds this report and documentation links only.
- **Accepted inputs:** EXEC.1 §4 (fault attribution and instruction effects), §6–7 (callback propagation, cleanup and continuation admission), §9 (MEM.2b requirements), §10 Q1/Q2 and §11. The [guest memory specification](../guest-memory-architecture.md#guest-fault-ordering) defines the fault descriptor that MEM.2b must eventually supply.

**This qualifies current terminal behavior only.** These cases do not establish instruction retry, guest exception delivery, resumability, or any architectural restart snapshot.

### Evidence categories

| Category | Meaning in this report |
| --- | --- |
| **Production diagnostic** | Returned by `forge_rt_process_run` in `forge_rt_process_result`, or by `forge_rt_process_get_state`. |
| **Private observation** | Read by the test harness through a test-only hook or the runtime's private headers, at a named point and while its owner is live. |
| **Fixture/source knowledge** | Known from fixture assembly, disassembly or source inspection. Never supplied at run time. |

Every result is labelled **passed** (a runtime assertion held in both variants), **not constructible**, **unavailable** (no observation exists at that point) or **not run**. No case failed and no host crash or timeout occurred.

## Method

### Fixtures

The tests use `stack.exe`, generated from [`tests/fixtures/stack.s`](../../tests/fixtures/stack.s) by `tests/fixtures/generate.py` with LLVM 23.1.5 `llvm-mc` and `lld-link /timestamp:0`. The image generated under both the `dev` and `sanitize` presets has SHA-256 `2521850fcc1ac850365afc9cdc461e8a32334f8c5f1230c6aa92e81a04acc828` and image base `0x140000000`. Instruction RVAs come from `llvm-objdump -d` of that image (fixture knowledge).

| Probe (export RVA) | Instructions under test | Width and intent |
| --- | --- | --- |
| `store_then_load` (`0x1b77`) | `0x1b77` `movq %rdx, 8(%rsp)` earlier store; `0x1b7c` `movq (%rcx), %rax` load; `0x1b7f` `movq %rax, 16(%rsp)` later sentinel store | 8-byte write, read, write |
| `repeat_to_address` (`0x19b6`) | `0x19c9` `rep stosq` with DF clear | 8-byte write per iteration |
| `repeat_down_to_address` (`0x1b85`) | `0x1b98` `std`; `0x1b99` `rep stosq`; `0x1b9c` `cld` | 8-byte write per iteration, descending |

`store_then_load` is new. Its earlier store targets the first home slot, `ENTRY_RSP+8` (`0x70000fe0`), which is admitted writable stack. The sentinel targets the second home slot, `ENTRY_RSP+16`, which stays uninitialized unless the sentinel runs. `ENTRY_RSP` is `0x70000fd8` (`1879052248`). The stored value is `RDX = 0x211223344`; the harness accepts operands only up to ±9,999,999,999. `repeat_down_to_address` is new and is the DF=1 counterpart of the existing `repeat_to_address`.

### Variants and toolchain

| Item | Value |
| --- | --- |
| Baseline | `lift_contract --emit-process stack.exe <rva> 0x140000000` output, unoptimized |
| O2 | `opt -S -passes=verify,default<O2>,verify` on the baseline module (`tests/integration/native_inputs.py`) |
| Code generation and link | `llc -filetype=obj` (default `-O2` code generation), then `xcrun --sdk MacOSX27.2.sdk /usr/bin/c++ -arch arm64` with the process harness and ABI adapter objects and `libforge_runtime.a` |
| LLVM | 23.1.5 (`opt`, `llc`, `llvm-mc`), LLD 23.1.5 at `392dfff97d29b59d77e5cac6d4b6ef2585fe7117`, provisioned in `build/tools/llvm-23.1.5` |
| Host | macOS 26.7.3 (25G342), arm64 Apple M2 Max, Apple clang 21.0.0 (clang-2100.4.1.1), CMake 4.5.1, Python 3.12.16 (build venv) |
| Configurations | `dev` preset (Debug) and `sanitize` preset (Debug, `-fsanitize=address,undefined`) |

Debug and Release builds are not compared. Both IR variants are linked against the same runtime build.

### Observation points

| Point | Location in the lifecycle | Mechanism | Valid because |
| --- | --- | --- | --- |
| **P0** Production result | After `forge_rt_process_run` returns | Public out-parameter and `forge_rt_process_get_state` | Public ABI |
| **P1** Checked failure edge | Inside the producer call: after a runtime producer published the tagged result, before the generated caller returns `false` | `test_process.py` renames `forge_rt_resolve_process_scalar` and `forge_rt_report_scalar_boundary` to harness probes. Each probe calls the production function first, then prints its arguments, the published result fields and a stack window. | The view is the producer's live argument during the active invocation. |
| **P2** After invocation retirement, before close | In the harness `main`, after the run returned and the terminal state was checked, before `forge_rt_process_close` | A test-only call at the top of the generated `forge_process_entry` records the view pointer. The harness then reads the private `forge_rt_instance` under its mutex and the view's stack bytes and marks. | The process handle owns the `ProcessImage`, including its view, stack bytes, marks and instance, until close. The pointer is cleared before close. |

The inline stack-mark producer writes the result directly in generated code ([`memory.cpp`](../../compiler/src/lift/memory.cpp) L96–105, [`execution_checks.cpp`](../../compiler/src/lift/execution_checks.cpp) L133–151). It calls nothing, so it has **no P1**. Adding a call there would change the generated failure path, so that observation is reported as unavailable.

The stack window holds four qwords: `ENTRY_RSP-8`, the outer return slot `ENTRY_RSP`, and the home slots `ENTRY_RSP+8` and `+16`. Each is printed as `value/marks`, both as little-endian qwords. The marks are `0` uninitialized, `0xfe` return and `0xff` concrete (`runtime.h`). REP mode adds the `RCX` (index 1) and `RDI` (index 11) register slots and `directionFlag`. P2 prints these only after a fault, because a normal return restores RDI to an opaque incoming value. P2 also prints the thread record's active invocation, the native `executingInvocation` routing token, and the number of stack reservations still registered.

### Instrumentation and its effect

- **Producer renames.** The production declarations carry no attributes, so a renamed declaration has identical optimization properties. Each probe forwards to the production function before reading anything, so classification and effects are produced by production code. The P1 print happens inside a call that production code already makes, and adds no ordering.
- **Entry capture.** One call, `probe_process_view(ptr %0)`, is inserted before generated initialization. It records only the pointer. For all three probes, the instrumented O2 module was compared with O2 of the uninstrumented production module, after mapping the probe names back and removing the capture call and declaration. The only remaining difference is the inferred `initializes(...)` attribute on `forge_process_entry`'s parameter. That attribute is a caller-facing summary; the runtime calls the entry through a function pointer. The guest code is otherwise identical.
- **Failure paths kept by optimization.** Each variant's IR is checked by the test for both renamed producer calls and the capture call. Artifact inspection counted the producers below; O2 folded only the constant-address range check of the home-slot store, which cannot fail.

| Module | Boundary-helper calls | Resolver calls | Inline mark-check fault blocks (`llvm.cttz` first-byte search) |
| --- | ---: | ---: | ---: |
| `store_then_load` baseline / O2 | 3 / 2 | 1 / 1 | 3 / 3 |
| `repeat_to_address` baseline / O2 | 1 / 1 | 1 / 1 | 1 / 1 |
| `repeat_down_to_address` baseline / O2 | 1 / 1 | 1 / 1 | 1 / 1 |

What P1 can see — register slots and stack bytes written before the producer call — follows from the production helper being an opaque call that receives the view pointer. It is a property of that call boundary, not a published state contract.

### Commands

```bash
make CONFIG=Debug
```

```bash
ctest --preset dev -C Debug -R '^guest_process$' --output-on-failure
```

```bash
make test CONFIG=Debug
```

```bash
make sanitize
```

```bash
make format-check LLVM_DIR=$PWD/build/tools/llvm-23.1.5/lib/cmake/llvm
```

```bash
make lint LLVM_DIR=$PWD/build/tools/llvm-23.1.5/lib/cmake/llvm
```

`make test CTEST_ARGS='-R ^guest_process$'` does not work as written: Make expands the `$` in a command-line variable, which corrupts the anchored filter. Run `ctest` directly for a single test. `LLVM_DIR` is required on this host because Homebrew's LLVM 23.1.6 is found first and the quality checks require 23.1.5.

The generated IR, objects and harness executables live only in temporary directories during CTest. To inspect them, repeat the `exercise()` steps from [`test_process.py`](../../tests/integration/test_process.py) by hand: lift, rename, insert the capture, run `opt`, `llc` and the link, then run the harness with `observe-store` or `observe-repeat` and the input pairs.

### Verification record

| Check | Revision | Result |
| --- | --- | --- |
| `guest_process`, `native_executable`, `native_console` (with `fixtures`), `dev` preset | `6e056fd` | Passed: 4 of 4 (`fixtures` 4 s, `native_executable` 36 s, `native_console` 93 s, `guest_process` 28 s) |
| Same tests, `sanitize` preset | `6e056fd` | Passed: 4 of 4 (`fixtures` 4 s, `native_executable` 46 s, `native_console` 118 s, `guest_process` 35 s); no sanitizer report |
| Full `make test CONFIG=Debug` | Working tree before the final harness simplification* | Passed: 44 passed, 0 failed; `build_provisioning` skipped itself (exit 77, a host condition unrelated to this change) |
| Full `make sanitize` | Same* | Passed: 44 passed, 0 failed, same skip |
| `make format-check` (clang-format 23.1.5) | `6e056fd` | Passed |
| `make lint` (clang-tidy 23.1.5, `FORGE_LINT_JOBS=1`) | Before the final harness simplification* | Passed. Changed-line advisories on `tests/support/process.cpp` were then rechecked with clang-tidy at `6e056fd`. Only `bugprone-exception-escape` on the harness `main` remains, and it is reported identically for the pre-change file. |
| Hosted CI | PR head | Reported in the pull request |

\* Between those runs and `6e056fd`, only the harness mode parsing (two booleans instead of an enum), a test keyword rename and formatting changed. The rows run at `6e056fd` cover every test that links the harness.

## Results

`test_process.py` asserts each output line below exactly, in both variants, so every **passed** cell is an observed value. In every row the baseline and O2 harness output lines were byte-identical.

### Q1: successful store, then faulting load

| Case / variant | Terminal result (P0) | Earlier effects | Later effects | Progress state | Observation point | Diagnostic gaps |
| --- | --- | --- | --- | --- | --- | --- |
| Control, `RCX = ENTRY_RSP+8` / baseline | `RETURNED`, value `0x211223344`; state `EXITED` | Home slot `+8` = `211223344/ff…ff` | Sentinel ran: `+16` = `211223344/ff…ff` | None defined | P0, P2 | — (control proving P2 sees the sentinel when it runs) |
| Control / O2 | Same as baseline | Same | Same | None | P0, P2 | — |
| Unmapped, `RCX = 1` / baseline | `EXECUTION_FAULT`, `GUEST_FAULT`, `fault=MEMORY`, `{1, READ, UNMAPPED}`, `value=0`; `FAULTED` | `+8` = `211223344/ff…ff` at P1 and P2 | `+16` = `0/0` at P1 and P2 | None defined | P1 (resolver: `1 8 READ stack=0`), P2 | No instruction RVA or width in production |
| Unmapped / O2 | Same | Same | Same | None | P1, P2 | Same |
| Protected outer return slot, `RCX = ENTRY_RSP` / baseline | `EXECUTION_FAULT`, `MEMORY`, `{ENTRY_RSP, READ, STACK}`; `FAULTED` | `+8` stored; return slot `4652474552455401/fe…fe` intact | `+16` = `0/0` | None | P1 (boundary helper: `ENTRY_RSP 8 READ stack=1`), P2 | `STACK` does not say which safety rule refused the access |
| Protected outer return slot / O2 | Same | Same | Same | None | P1, P2 | Same |
| Uninitialized home slot, `RCX = ENTRY_RSP+24` / baseline | `EXECUTION_FAULT`, `MEMORY`, `{ENTRY_RSP+24, READ, STACK}`; `FAULTED` | `+8` stored (P2) | `+16` = `0/0` (P2) | None | P2 only | **No P1** (inline producer). Requested address and width are not observable at run time. |
| Uninitialized home slot / O2 | Same | Same | Same | None | P2 only | Same |
| Load denied by access policy | **Not constructible** | — | — | — | — | See below |

The classifications come from three mechanisms:

- **Unmapped** comes from the runtime resolver. The resolver fails the inline interval search, calls the runtime, and `preflight` finds no row ([`guest_memory.cpp`](../../runtime/src/core/guest_memory.cpp) L168–170).
- **The return-slot refusal** comes from the generated boundary helper, after the compiled range check excludes the outer return slot. The runtime's `checkStack` then refuses any access to it (L150–153).
- **The uninitialized-byte refusal** comes from the inline mark check, which requires every lane to be `0xff` or `0xfe`.

Both refusals are Forge execution-safety refusals; a Windows guest could read either location. They share the guest-fault envelope `MEMORY/STACK` with stack-domain bounds failures (L460) and foreign-owner stack access (L115). The current result distinguishes them from an unmapped guest access only by `reason`. ABI and control refusals use `fault=ABI` and `fault=CONTROL` instead (EXEC.1 §4.3).

**Load denied by access policy: not constructible.** Inspected evidence:

- Every process row includes `FORGE_RT_READ` ([`image_memory.cpp`](../../compiler/src/lift/image_memory.cpp) L1283–1284).
- Sections that are neither `immutable()` nor `writableData()` — that is, without `r` — receive no row (L1072–1078 with [`pe/image.h`](../../compiler/src/pe/image.h) L35–39), so a load there reports `UNMAPPED`.
- Page-protection overlays deny writes only (`PageProtections::deniedWrite`, [`page_protection.cpp`](../../runtime/src/core/page_protection.cpp) L90–97), and the runtime consults them only for write intent (`guest_memory.cpp` L176–178, L410–412).
- `VirtualProtect` admits only `PAGE_READONLY` and `PAGE_READWRITE`; `PAGE_NOACCESS` returns `FORGE_RT_UNSUPPORTED_PAGE_PROTECTION` ([`virtual_protect.cpp`](../../runtime/src/compat/win32/virtual_protect.cpp) L84–98).

The existing `PERMISSION` scalar assertions are writes or read-modify-writes (`test_scalar_faults`, `test_atomic_access_contract`). They are supporting evidence for the write path, not for this case. No VM behavior was added to construct the case.

### REP STOSQ

| Case / variant | Terminal result (P0) | Earlier effects | Later effects | Progress state | Observation point | Diagnostic gaps |
| --- | --- | --- | --- | --- | --- | --- |
| DF=0 partial fault: `repeat_to_address`, `RDI = ENTRY_RSP-8`, `RCX = 3` / baseline | `EXECUTION_FAULT`, `MEMORY`, `{ENTRY_RSP, WRITE, STACK}`; `FAULTED` | Iteration 1: `ENTRY_RSP-8` = `123456789abcdef0/ff…ff` | Iteration 2 (return slot) still `4652474552455401/fe…fe`; iteration 3 target `+8` = `0/0` | `RCX=2`, `RDI=ENTRY_RSP`, `DF=0` at P1 and P2 | P1 (boundary helper: `ENTRY_RSP 8 WRITE stack=1`), P2 | Progress, width and RVA absent from production |
| DF=0 partial fault / O2 | Same | Same | Same | Same | P1, P2 | Same |
| DF=1 partial fault: `repeat_down_to_address`, `RDI = ENTRY_RSP+16`, `RCX = 3` / baseline | Same classification | Iterations 1–2: `+16` and `+8` = `123456789abcdef0/ff…ff` | Iteration 3 (return slot) intact; `ENTRY_RSP-8` = `0/0` | `RCX=1`, `RDI=ENTRY_RSP`, `DF=1` at P1 and P2 | P1, P2 | Same; DF is also absent from production |
| DF=1 partial fault / O2 | Same | Same | Same | Same | P1, P2 | Same |
| Zero count, DF=0: `RDI = 1` (unmapped), `RCX = 0` / baseline and O2 | `RETURNED`, value `0x123456789abcdef0` | — | No access: the unmapped destination produced no fault | Not observed | P0 | — |
| Zero count, DF=1 / baseline and O2 | Same | — | Same | Not observed | P0 | — |

The REP fixture identity (`rep stosq` at `0x19c9` and `0x1b99`) and the 8-byte iteration width are fixture knowledge. Width 8 is also visible at P1 as the helper's `size` argument. Production supplies neither.

The per-iteration rule — check and store a qword, then advance RDI by the DF stride and decrement RCX — is defined by [`lift.cpp`](../../compiler/src/lift/lift.cpp) L474–484. The observed progress matches it: the failing iteration's destination is in RDI, and RCX still counts the failing iteration. The existing DF=0 hook assertions (faulting qword, preceding stored qword, unchanged protected slot, `RCX=2`, `RDI` = faulting address) are kept within the new exact line, which adds the marks and P2. Cross-row access, internal retry prototypes and PUSH/LEAVE restart treatment are outside this task.

### Ordinary terminal completion

For every row:

- `forge_rt_process_run` returned `FORGE_RT_OK`.
- `forge_rt_process_get_state` reported `FAULTED` after a fault and `EXITED` after a return (P0, asserted by the harness).
- At P2: the thread record's active invocation was `0`, native invocation routing was `0`, and no stack reservation remained. The instance still referenced the same execution view, so its storage was retained but carried no authority.
- `forge_rt_process_close` returned `FORGE_RT_OK` and the handle was destroyed.

Terminal failure prevented the later sentinel store and REP iterations. The edge classification at P1 equals the final P0 classification in every row that has a P1, so generated propagation preserved it.

These fixtures import no services, so no captured descriptor or CRT stream is involved. Descriptor closure across completion kinds remains covered by `tests/unit/runtime_console_process.cpp`, which ran in the full suite. That is supporting evidence, not part of this qualification. Nested callback propagation (Q4) was not run.

## Diagnostic assessment

| Information | Production diagnostic | Private observation | Fixture/source knowledge | Assessment |
| --- | --- | --- | --- | --- |
| Responsible instruction (image and RVA) | None | None; the view has no RIP | `0x1b7c`, `0x19c9`, `0x1b99` | **Missing** |
| Requested effective VA | Not as such; `memory.address` is the first failing byte, equal to the request in these rows | P1 helper `address` argument (resolver and boundary helper only) | Fixture inputs | **Private only**, and absent for the inline producer |
| First failing VA | `memory.address` | — | — | **Available** |
| Event width | None | P1 helper `size` (8) | STOSQ/MOV operand size | **Private only**, and absent for the inline producer |
| Access intent | `memory.access` permission bits; `READ_SAVED` folds to `READ` (`guest_memory.cpp` L445–446) | P1 helper `access` | Instruction | **Available** as permission bits |
| Architectural reason vs Forge safety refusal | `memory.reason` (`UNMAPPED`, `STACK`, …); `fault` (`MEMORY`/`ABI`/`CONTROL`) | Which hook ran | Source | **Partial**: `STACK` merges protected-return, uninitialized/opaque-byte, foreign-owner and stack-bounds refusals |
| Failure producer | None | Hook identity at P1; absence of P1 for the inline producer | Generated IR | **Missing** (only needed to tell refusal kinds apart) |
| Completed earlier effects | None | Stack bytes and marks at P1 and P2 | Fixture | **Private only** |
| Safety metadata (byte marks, return protection) | None | Marks at P1 and P2 | Source constants | **Private only** |
| Suppressed later effects | None (implied by the terminal state) | Absence at P2, validated by the control row | Fixture | **Private only** |
| REP progress (RCX/RDI) and DF | None | Register slots and `directionFlag` at P1 and P2 | `lift.cpp` rule | **Private only** |
| Arithmetic flags and effect phase | None | Not observed | EXEC.1 §1.1: failure paths do not flush flag slots | **Missing** |
| Continuation capability | Implied: `FAULTED` admits no rerun | — | EXEC.1 §7.1 | **Available** as terminal-only |

### Recommendation for MEM.2b

The measured gap is attribution, not state capture. The smallest consumer-justified step for MEM.2b is a **static per-access-site record**, carried by every scalar and string failure producer.

- **Required information.** Image-relative instruction RVA, event width, requested intent (including `READ_SAVED`), instruction class (scalar access or repeated-string iteration), and a refusal category kept separate from `memory.reason`. The category distinguishes a guest memory condition (unmapped, permission, overflow), a protected-return refusal, an uninitialized or opaque byte, and stack-domain bounds.
- **Mechanism.** The compiler emits a constant, read-only site table. Each of the three producer kinds identifies its site on its cold failure path: the resolver, the boundary helper, and the inline mark check, which today writes the result itself. Hot-path code is unchanged. The bounded-table `value` annotation keeps its current meaning.
- **Lifetime.** The site index is a constant, and the runtime copies the attributed fields into occurrence-owned diagnostic storage at the failure edge. They remain readable until close. No native pointer becomes diagnostic payload.
- **Compatibility.** `forge_rt_process_result` has no trailing-extension contract, so it must not grow in place. Use a separately named, size- or version-checked diagnostic query, and new helper entry points or a new artifact descriptor version, so that version 1–8 artifacts keep linking and report attribution as unavailable. Existing `memory.reason` values keep their meanings.
- **Not justified yet.** Publishing REP RCX/RDI progress, DF, flags or a register context through production. Terminal diagnosis needs only the site's instruction class, because a repeated-string site may already have committed iterations. Progress publication should wait for an internal-retry consumer, which must qualify its own progress record (EXEC.1 §4.1).

## Limits

This qualification establishes only the listed rows: two fixtures, one load width, one REP form, single managed execution, on one host and toolchain, in both IR variants. Terminal backing-state observations do **not** establish:

- an architectural restart snapshot, or that P2 storage is a coherent guest context;
- safe retry of a partly completed instruction, including replaying a REP STOSQ from its observed RCX/RDI;
- complete guest-context capture (no RIP, flags, SIMD or full register validity);
- concurrent memory ordering, quiescence or authority revocation;
- guest exception dispatch, handler-visible context, or nonlocal cleanup.

P1 register and stack visibility depends on the production helper being an opaque call that receives the view. It does not hold at the inline producer or at arbitrary host instructions. P2 relies on the private ownership of retained storage until close; the public process ABI does not promise it. A missing observation is reported as a gap, not a pass. No Windows reference run applies, because each fault row is a Forge terminal outcome without a comparable Windows observable, and the control rows are covered by the runtime assertions.

## Memory and Resource Safety

| Area | Owner and borrowers | Finding | Evidence and limits |
| --- | --- | --- | --- |
| Entry view pointer (`observedView`) | The process handle owns `LoadedProcess`, and through it `ProcessImage::execution.view` with its stack bytes and marks. The generated entry borrows the view synchronously; the harness keeps a copy of the pointer from entry until just before close. | Read only between run return and `forge_rt_process_close`; cleared before close; never dereferenced after close. Reads take `instance.mutex`. | `guest_process` under the `sanitize` preset: the harness object and `libforge_runtime.a` are built with AddressSanitizer and UndefinedBehaviorSanitizer and exercised by every observed row. The generated guest objects (`llc` output) are not instrumented. Passed at `6e056fd` with no AddressSanitizer or UndefinedBehaviorSanitizer report. A use after close would be reported only on a path that executes it; none is exercised, because the pointer is cleared first. |
| P1 producer arguments | The producer's live view argument during the active invocation | Copied into `printf` output immediately; not retained | Same run |

## Source ledger

Repository links are relative to this revision. The starting revision is pinned above.

- Process harness and observation: [`tests/support/process.cpp`](../../tests/support/process.cpp), [`tests/integration/test_process.py`](../../tests/integration/test_process.py), [`tests/integration/native_inputs.py`](../../tests/integration/native_inputs.py)
- Fixtures: [`tests/fixtures/stack.s`](../../tests/fixtures/stack.s), [`tests/fixtures/generate.py`](../../tests/fixtures/generate.py)
- Scalar and REP lowering: [`compiler/src/lift/memory.cpp`](../../compiler/src/lift/memory.cpp), [`compiler/src/lift/execution_checks.cpp`](../../compiler/src/lift/execution_checks.cpp), [`compiler/src/lift/lift.cpp`](../../compiler/src/lift/lift.cpp), [`compiler/src/lift/image_memory.cpp`](../../compiler/src/lift/image_memory.cpp)
- Runtime producers, results and completion: [`runtime/src/core/guest_memory.cpp`](../../runtime/src/core/guest_memory.cpp), [`runtime/src/core/process.cpp`](../../runtime/src/core/process.cpp), [`runtime/src/core/process_image.h`](../../runtime/src/core/process_image.h), [`runtime/src/managed_process.cpp`](../../runtime/src/managed_process.cpp), [`runtime/include/forge/process.h`](../../runtime/include/forge/process.h), [`runtime/include/forge/runtime.h`](../../runtime/include/forge/runtime.h)
- Protection: [`runtime/src/core/page_protection.cpp`](../../runtime/src/core/page_protection.cpp), [`runtime/src/compat/win32/virtual_protect.cpp`](../../runtime/src/compat/win32/virtual_protect.cpp)
