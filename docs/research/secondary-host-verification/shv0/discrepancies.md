# Why the Linux guard fires

**Bounded finding.** Under pinned LLVM 23.1.5, default x86-64 code generation loses an equality required by the incoming nonvolatile-register check in the selected modules. With the same unoptimized IR, explicit llc `-O0` restored the expected outputs. A separate, Linux-native IR reproducer with no Forge component returned false for two reads of an unchanged cell. This establishes a compiler-level problem worth independent review. The specific compiler pass, the full set of affected inputs and the impact on Darwin execution remain open.

## Provenance and reproduction

| Evidence | What was independently checked |
|---|---|
| [CPU.3e](../../cpu3e-memory-events/README.md), producer `b43a7c661fe509e428a76e63d3a5f15f6c14b603` | [E1](evidence/E1.txt) verified the decoded ZIP digest. The owner needed missing producer history. [E1b](evidence/E1b.txt) validated the legacy receipt after fetching it. The report preserves 34/38 baseline and 38/38 optimized matches. |
| [A1.CPU.2](../../application-workloads/a1-cpu2/validation.md), receipt `7336b608ecf380e25927df6e848c988c56692109` | [E8](evidence/E8.txt) checked actual versus expected stdout in 29 groups per variant. The five new forms contribute 65 lines per variant, all matching. Four baseline REP groups still disagree. Full matrix failed. |
| [CI.6b](../../compilation-validation/ci6b/README.md) and [CI.6b.1](../../compilation-validation/ci6b1/README.md) | E8 bound both original XML and managed captures by hash. The sorted eight failure IDs and messages are byte-identical across `835eae329f08230dd4b0be84eddd1c801a6db610` and `862932b86b2f30f92480623d71dfb31aa1aea4b6` in both Debug and ASan/UBSan. The predecessor comparison records 10 ordinary + 58 managed paired executions and 222 guest occurrences per build, 31 reference cases and five mutations. E8 did not rerun those campaigns. |
| [E4](evidence/E4.txt) historical regeneration | Rebuilt the runtime and harness from the CPU.3e commit. Eight regenerated objects from retained baseline/O2 IR matched the originals byte for byte. All eight batches reproduced the original stdout, **including all four failures**. Forward and backward partial faults matched for both observers and both variants. Only zero counts failed, with and without private instrumentation. |
| [E5](evidence/E5.txt) fresh accepted main | Re-lifted current PE fixtures through `lift_contract --emit-process`. Used the original process adapter, service catalogue, full guest returns and the same Linux PIC override. All four ordinary baseline failure groups reproduced. This is a focused comparison against [the owner](../../../../tests/integration/test_process.py#L694), outside its CTest admission path. |

The [original divergence](../../cpu3e-memory-events/initial-divergence.zip), later failed captures, unrelated [sanitizer timeout](../../compilation-validation/ci6b1/README.md) and incomplete hosted attempts remain intact. Successful reproduction means the mismatch recurred. It does not turn a failed comparison into a passing observation.

## What changes the result

`P` means return `0x123456789abcdef0`. `G` means ABI guard 3. A pair lists ordered invocations of one product. The last guard in the void-service test is intentional. All variants used the same input bytes for each fixture. The two optimization axes are distinct.

| Input | Expected | Unoptimized IR, default llc | O2 IR, default llc | Original IR, llc -O0 | Linux triple + layout only | All frozen seeds 0 | Only RDI seed 121 |
|---|---|---|---|---|---|---|---|
| REP up, address 1, count 0 | P | G | P | P | G | P | P |
| REP down, address 1, count 0 | P | G | P | P | G | P | P |
| After void, counts 0 and 1 | 17,G | G,G | 17,G | 17,G | G,G | 17,G | 17,G |
| Forward calls, twice | 42,42 | G,G | 42,42 | 42,42 | G,G | 42,42 | G,G |

The header substitution leaves Darwin identity metadata and producer decisions intact. It only tests whether changing those two textual fields is sufficient. Seed changes retain the origin marks but alter IR. None of these variants can qualify a form. In [E5b](evidence/E5b.txt), concretizing only RBX left the forward case failing, while concretizing only RSI or both restored 42 twice. The guard number alone could not identify the register.

## First divergence

[The fixture](../../../../tests/fixtures/stack.s#L807) saves RDI in R11, sets the destination and count, executes REP STOSQ and restores RDI. The reverse case also sets then clears DF. Zero iterations cannot access address 1. The [void-service fixture](../../../../tests/fixtures/service-abi.s#L82) restores only AL after the call. Count one needs undefined upper bits and must still trip the guard. [Forward calls](../../../../tests/fixtures/executable-forward-call.s) instead preserve RBX and RSI.

[Register order](../../../../compiler/src/lift/operands.cpp#L17) gives RBX, RSI and RDI slots 9, 10 and 11. [Entry initialization](../../../../compiler/src/lift/execution_context.cpp#L132) creates opaque bits with `freeze i64 poison` and independent origin marks. The [capture and return checks](../../../../compiler/src/lift/execution_context.cpp#L234) require both saved bits and marks to match. Undefined guest input never authorizes changing an already frozen choice.

In the historical unobserved module `experiments/009-repeat_to_address/baseline.ll`, slot 11 receives `%incoming3`. Values `%40` and `%67` must compare equal. Failure of that check or the marks check enters `stack.fault14`. In the regenerated x86 object the entry saves the current RAX bits into the register array. After the guest call, `lea 0x38(%rbx),%rax` selects the result pointer and `cmp %rax,0x58(%rbx)` tests restored RDI against that pointer. [E5c](evidence/E5c.txt) records the same faulty data dependency in **current** up, down and void objects, and a comparison at `0x50(%rbx)` for RSI in forward. The concrete seed controls discriminate that dependency from a missing restoration.

### Independent reduction

[E5b](evidence/E5b.txt) includes the entire verifier-clean LLVM module and C caller. Use Clang's native Linux x64 data layout. Store one frozen value, load the saved value, call a function that only reads the cell, reload and compare. No guest code, Forge ABI, retargeting, runtime, REP or private observer participates.

- llc `-O0` spills the saved value and returns equality 1. With `-O2` the machine code stores the incoming RAX, clears EAX after the call and compares memory to zero. The observed equality was 0. A different incoming RAX could mask this symptom. Compare the recorded instructions as well as the result.
- With a concrete 123, the [unchanged and incrementing controls](evidence/E5c.txt) return 1 and 0. Both ARM64 object probes for the original frozen case emit `cmp x8, x8` after reloading across the call. A callee incrementing the cell would require inequality for every original choice. This is a **static risk of missed changes**, with no native ARM64 outcome. It does not establish a defect in any shipped Darwin product. The reduced comparison lacks the additional Forge origin check.

## Competing explanations and ownership

| Explanation | Disposition for this sample |
|---|---|
| Guest semantics | Zero-count and partial-fault behavior are separable. Expected order and DF handling agree with the independent controls. The native reduction has no guest. No general proof of correct lifting follows. |
| Definedness | The count-one control still guards. The mismatch concerns a stable opaque choice, distinct from permission to read undefined bits. CPU owns preservation and mark controls. |
| Invalid IR or assumptions | All selected IR passed verification, which cannot exclude semantic UB. The reduction uses aligned storage and a nonmutating C callee. Review [freeze semantics](https://llvm.org/docs/LangRef.html#freeze-instruction) and generated memory attributes with LLVM owners. |
| LLVM target lowering | Strongest attribution. Changing only machine optimization discriminates observed outcomes. No specific pass or upstream issue number has been established. |
| Late retargeting | Unsuitable for admission. The layout-only control did not repair failures and the fully Linux reduction also diverged. |
| Native ABI or runtime | C and runtime layout errors remain plausible for other cases. Neither is necessary for the reduced failure. |
| Observer | Public and instrumented variants agree on failure. The CI split retained the failures. No expectation relaxation is supported. |
| Environment | E2 demonstrates a separate output mechanism discrepancy. No socket, host signal or mapped guest fault is needed for the equality reduction. |

**Follow-up for CPU, LLVM integration and BUILD.** Review the reduced module with exact llc identity, compare instruction selection and register allocation with an independent toolchain in a separately approved investigation, and test both preserved and deliberately changed opaque values. Compare published-product flags with test flags. Require original failing fixtures, negative controls, same-PE references and applicable native qualification for any future remedy. Do not hardwire zeros, switch optimization, drop the guard or relabel a supplemental result to make this record green. No upstream report or production change was made.
