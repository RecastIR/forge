# rev.ng at `bb735a4c`: one indirect call and three transfers

[Summary](README.md) · [Criteria fixed first](protocol.md) ·
[Forge grounding](forge.md) · [Comparison](comparison.md) ·
[References and calculations](references.md)

Every statement about rev.ng's behavior below was **read** in source at
revision [`bb735a4c`][tree] (2026-12-11). Nothing was built or run, so a
statement about what the emitted program does at run time is a reading of
the code that emits it. **Published** marks a number or claim taken from a
paper. Line ranges are those of the revision named. rev.ng code is described,
not copied.

## What was read

| Source | Revision | Date | Standing on 2026-12-18 |
| --- | --- | --- | --- |
| `revng/revng` | `bb735a4cc038168918d2d478d3e75d258bc669e2` | 2026-12-11 | Head of upstream `develop`. No drift from the pinned revision. |
| `revng/qemu` | `71227211d08af04a909e7aeae069720e2ca39cdc` | 2026-11-13 | Head of `develop`. `VERSION` reads 8.2.1. Four files read. |
| `revng/revng-qa` | `b5d1fb0163805750902dbe10d5b5e09ac82f62ce` | 2026-11-24 | Head of `develop`. Test inputs and their configuration read. |
| `revng/llvm-project` | `42e31c52c2b09f6665133df158007e6be5f1a0db` | 2026-11-16 | Head of `develop`. Not read. |
| `revng/orchestra` | `57e52f36522136b75bbd2f31e11febb4be6e1503` | 2026-12-01 | Head of `develop`. Not read. |

The rev.ng tree has no submodule file and names no dependency revision. Its
build looks for an installed libtcg ([`CMakeLists.txt` L229–L235][cmake]).
The four dependency rows are therefore the heads on the day of reading, not
revisions that `bb735a4c` is known to have been built against.

The project as a whole is GPLv2 because it links QEMU. Individual files carry
the MIT license ([`README.md` L23–L28][readme]).

## The pipeline that produces an executable

Two artifacts produce a runnable program
([`pipeline.yml` L808–L833, L835–L861][pipeline]).

| Artifact | Starts from | Contains |
| --- | --- | --- |
| `recompile` | `lift` | The single `root` function and the runtime |
| `recompile-isolated` | `isolate` | `root`, one function per recovered guest function, and the runtime |

The [artifact reference](https://docs.rev.ng/references/artifacts/) describes
both as an ELF executable for Linux x86-64. `recompile-isolated` branches
from `isolate`, before ABI enforcement. Promoting registers to arguments and
locals happens on the `segregate-stack-accesses` branch, which leads to the
decompiler and not to an executable. The isolated functions that get compiled
therefore still pass all guest state through global variables.

The in-tree end-to-end test builds `recompile-isolated`, runs the original
under QEMU user mode and compares standard output
([`end-to-end-translation.yml` L9–L53][e2e]). Run commands ignore the exit
status, and the translated run discards standard error. The inputs are six
small C programs, statically linked for ARM, MIPS, x86-64, s390x and i386,
and dynamically linked for the native host. AArch64 is built but excluded
from the run and the comparison
([`runtime.yml`][qa-runtime], [`function-call.c`][qa-call]).

## Trace 1: one indirect call

The instruction is `call` through a register or a memory operand on x86-64.

| Step | What happens | Where |
| --- | --- | --- |
| 1. Guest semantics | QEMU loads the operand first. It then computes RSP − 8, stores the next instruction's address there, and writes RSP. It writes the target to the guest PC and ends the block as an indirect jump. | [`translate.c` L3578–L3584, L3601–L3610][q-call], [L2552–L2571][q-push], [L512–L516][q-jmp], [L7039–L7041][q-jr] |
| 2. Block end | libtcg disables QEMU's block chaining and block lookup, so the indirect jump ends in a plain exit from the translation block. | [`libtcg.c` L498–L499][q-flags], [`tcg-op.c` L3333–L3340][q-goto] |
| 3. TCG to LLVM | A guest load or store becomes an integer-to-pointer cast of the guest address and a host load or store. Registers and flags are global variables, called CSVs. The block exit becomes a call to a marker followed by `unreachable`. A constant that is stored to memory and lies in an executable range is registered as a jump target, which is how the pushed return address gets a translation. | [`InstructionTranslator.cpp` L846–L934][it-mem], [L1398–L1408][it-exit] |
| 4. Indirect exits | Each exit whose PC is not a constant becomes a branch to one shared block, `anypc`. | [`JumpTargetManager.cpp` L851–L883][jtm-indirect] |
| 5. Iterative discovery | Translation and analysis alternate until a round changes nothing. A value analysis looks at each PC write. If every possible value is a valid code address, the exit is replaced by a local switch over those values whose default is a second shared block, `unexpectedpc`. Otherwise the exit stays on `anypc`. The analysed region is walked backward inside one function and does not enter callers. Indirect calls are left alone. | [`RootAnalyzer.cpp` L866–L879][ra-all], [`JumpTargetManager.cpp` L75–L128][jtm-pin], [`code-discovery.md` L88–L95, L137][cd] |
| 6. Call identification | A call is a branch preceded by a store of the next instruction's address, into a register or onto the top of the stack, within one instruction plus any delay slot. The definition names no ISA. | [`FunctionCallIdentification.cpp` L80–L232][fci] |
| 7. Function entries | Callees of identified calls, plus addresses that were found in a constant or in unread global data and never used as a jump or a load address. | [`DetectABI.cpp` L1163–L1186][efa-callees], [`CollectFunctionsFromUnusedAddresses.cpp` L52–L117][efa-unused] |
| 8. Emitted dispatch | `root` holds one switch with a case for every registered jump target. In `recompile-isolated` a call inside an isolated function becomes a host call of the isolated callee when the recovered graph has exactly one callee, a call of `dynamic_<symbol>` for an import, and a call of `function_dispatcher` otherwise. | [`JumpTargetManager.cpp` L1216–L1290][jtm-rebuild], [`IsolateFunctions.cpp` L240–L297][iso-call] |

### What decides which guest addresses receive a translation

There are two sets, and neither comes with a completeness argument.

**Jump targets** are the entries of the `root` dispatcher. An address
qualifies if it lies in an executable segment and something registered it
([`JumpTargetManager.h` L302–L305, L326–L328][jtm-ispc],
[`JumpTargetManager.cpp` L999–L1079][jtm-register]). The reasons are
enumerated in [`JumpTargetReason.h` L22–L52][jt-reason]: the entry point,
code pointers in relocations, direct jump targets and fall-throughs,
constants written to the PC or to memory, values the analysis could
enumerate, return addresses, symbols and functions already in the model. A
scan of every segment for pointer-sized values that look like code addresses
runs only for position-dependent inputs
([`JumpTargetManager.cpp` L558–L605][jtm-harvest]).

**Function entries** are the entries of `function_dispatcher`. They are the
functions in the model: called addresses and address-taken candidates.

Registration only grows, and the loop stops when nothing changes
([`code-discovery.md` L147–L155][cd]). A branch that one round failed to
enumerate is revisited only if something marks it changed
([L57–L58][cd]). That affects which exits become local switches. It does not
remove a registered target from the dispatcher.

The dispatcher default exists because the set is incomplete. The 2016 paper
says so and measures it instead of proving it: 89.56% to 95.37% of code
covered, and three MIPS programs that failed on a missing target (Table 2,
**published**).

## Trace 2: three transfers

```mermaid
flowchart TD
    subgraph ROOT["root: one function holding every translated block"]
        D["dispatcher: switch on the guest PC"]
        B["translated block"]
        A["anypc"]
        U["unexpectedpc"]
        X["dispatcher.external"]
        K["unknown_pc: print the PC, abort"]
        T["entry trampoline: invoke F"]
        C["catch-all landing pad"]
        J["setjmp, registers to host, native jump to the PC"]
        R["return_from_external: registers back to CSVs"]
    end
    subgraph ISO["isolated functions, recompile-isolated only"]
        F["isolated function F"]
        FD["function_dispatcher: switch on the guest PC"]
        UN["unreachable"]
        AB["revng_abort: print, raise, abort"]
        DY["dynamic_SYMBOL"]
    end
    D -->|"case: jump target"| B
    D -->|"case: function entry"| T
    D -->|"default"| X
    X -->|"PC inside an executable guest segment"| K
    X -->|"PC anywhere else, x86-64 guest"| J
    J -->|"SIGSEGV at an executable guest address, longjmp"| R
    R --> D
    B -->|"direct or enumerated edge"| B
    B -->|"unresolved indirect exit"| A
    B -->|"default of a local switch"| U
    A --> D
    U --> D
    T -->|"normal return"| D
    T -.->|"unwind"| C
    C --> U
    F -->|"one known callee"| F
    F -->|"indirect call"| FD
    F -->|"imported call"| DY
    FD -->|"case: function entry"| F
    FD -->|"default"| UN
    F -->|"its own unexpectedpc"| UN
    F -->|"broken return, longjmp, unclassified exit"| AB
    DY --> AB
    AB -.->|"if the unwinder finds the landing pad"| C
```

### A recognized function entry

In `recompile` there is no function at run time. The dispatcher branches to
the entry block, a guest call is a branch, and a guest return is an
unresolved exit that goes back to the dispatcher with the popped address in
the PC.

In `recompile-isolated` the entry block in `root` is replaced by a
trampoline that invokes the isolated function and returns to the dispatcher
([`InvokeIsolatedFunctions.cpp` L78–L88, L149–L194][inv-tramp]). The
function has no parameters and no result
([`IsolateFunctions.cpp` L612][iso-type]). Inside it:

- A call with one known callee is a host call. Afterwards control continues
  at the static fall-through. The guest PC is not compared with the expected
  return address ([`Outliner.cpp` L379–L386][out-post]).
- The store that pushed the return address is overwritten with an opaque
  value so that the optimizer removes it, and that value is then replaced
  with `undef` ([`Outliner.cpp` L205–L235][out-ra],
  [`DropOpaqueReturnAddress.cpp` L23–L47][drop-ra]). The guest's return slot,
  or its link register, does not hold the return address on this path.
- A guest return is a host `ret`
  ([`IsolateFunctions.cpp` L344–L418][iso-anypc]).

### An unexpected entry into a translated block

The address has a translation in `root` but the recovered graph did not
predict the edge.

From `root`, the transfer succeeds. Every jump target is a dispatcher case
and every block reads the same global state, so any block can be entered
from the dispatcher. When a local switch misses, `unexpectedpc` branches to
the dispatcher and the transfer is retried there. A source note says that
path should fail hard instead
([`JumpTargetManager.cpp` L1159–L1167][jtm-form]).

From an isolated function, it does not:

| Exit | Emitted code | Where |
| --- | --- | --- |
| Indirect call or jump to an address that is not a function entry | `unreachable` | [`InvokeIsolatedFunctions.cpp` L217–L223, L247][inv-fd] |
| A local switch misses | `unreachable` | [`IsolateFunctions.cpp` L333–L342][iso-unexp] |
| A callee returns somewhere other than the fall-through | Not detected | [`Outliner.cpp` L379–L386][out-post] |
| An exit classified as a broken return, a `longjmp` or unclassified | `revng_abort` with a reason | [`IsolateFunctions.cpp` L344–L418][iso-anypc] |

The compile step sets no option that turns `unreachable` into a trap
([`CompileModulePipe.cpp` L130, L153–L159][compile]). What the machine code
does at those points was not observed.

`revng_abort` prints the reason, raises a host exception and aborts if the
raise returns ([`support.c` L522–L538][rt-abort]). `root` has a catch-all
landing pad that leads to `unexpectedpc`, with the C++ personality routine
([`InvokeIsolatedFunctions.cpp` L91–L122, L137–L147][inv-catch]). A source
comment says the catch block is not used at the moment
([L132–L135][inv-catch]). Reading did not settle whether such an exit resumes
in `root` or ends the process.

### An address with no translation

The `root` dispatcher default leads to a block that asks whether the PC lies
in an executable guest segment
([`ExternalJumpsHandler.cpp` L292–L336][ext-main],
[`support.c` L430–L439][rt-isexec]).

**Inside an executable guest segment.** This is a guest code address that
nothing registered. `unknown_pc` prints the address and aborts the process
([`JumpTargetManager.cpp` L1099–L1116][jtm-default],
[`support.c` L305–L318][rt-unknown]). This is the default path for a missed
guest target. It names the address. It is not a guest fault and execution
does not resume.

**Anywhere else, x86-64 guest.** The handler calls `setjmp`, copies guest
registers from the CSVs into the host registers of the same name with inline
assembly, and jumps to the PC
([`ExternalJumpsHandler.cpp` L143–L223][ext-out]). The guest address is used
as a host branch target, and a source comment calls it a blind jump
([L308–L310][ext-main]). This is how a call into a dynamically linked library
works. The library runs natively on the guest's stack with the guest's
registers. When it returns, it jumps to the guest return address, which lies
in a guest segment linked as data and not as code
([`LinkForTranslation.cpp` L209–L219][link-seg]). The resulting SIGSEGV
handler checks that the faulting address is executable guest code, saves the
host registers and calls `longjmp`
([`support.c` L441–L452][rt-segv]). The registers are copied back into the
CSVs and the dispatcher runs
([`ExternalJumpsHandler.cpp` L44–L128][ext-back]). A callback from native
code into guest code takes the same route.

**Anywhere else, other guests.** Only x86-64 has the jump sequence
([`Architecture.h` L282–L298][arch-jump]), so the default stays
`unknown_pc`. Linking refuses a dynamically linked input for any other
architecture ([`LinkForTranslation.cpp` L313–L328][link-pre]).

**From an isolated function.** An imported call reaches `dynamic_<symbol>`,
whose body is `revng_abort`. A comment sketches a faster version as future
work ([`InvokeIsolatedFunctions.cpp` L250–L282][inv-dyn]).

### Guest state across each transition

| Transition | Registers and flags | Guest memory | Guest stack | Host stack | Continuation |
| --- | --- | --- | --- | --- | --- |
| Block to dispatcher to block | CSVs, one process-wide copy | Guest segments linked at their original addresses. A guest address is a host address. Accesses are unchecked. | Real return addresses pushed | One frame of `root` | The PC variable |
| `root` to isolated function | Same CSVs. Nothing is passed. | Same | Same | One host frame per isolated call | On return, the PC variable through the dispatcher |
| Isolated call to isolated callee | Same CSVs | Same | The return slot is not written with the return address | The host return address is the continuation | The static fall-through, unchecked |
| `root` to native library | Single-variable registers copied to host registers. Registers split over several variables are skipped. Flags are not transferred. | Shared | The library uses it as its own stack | The `setjmp` buffer keeps `root`'s frame | SIGSEGV at the guest return address, then `longjmp` |
| Miss on a guest code address | n/a | n/a | n/a | n/a | None. The process aborts. |

Segments keep their addresses through fixed section placement, a
non-relocatable link and a 4,096-byte page size
([`LinkForTranslation.cpp` L156–L166, L230–L234, L259–L262][link-args]).

## Each responsibility and its Forge owner

Forge owners are those named in the
[runtime boundaries](../../../runtime-architecture.md#runtime-component-boundaries)
and the [CPU.0 ownership map](../../guest-cpu-architecture.md#8-architectural-ownership-map)
at `31ee52a3`.

| Responsibility | rev.ng at `bb735a4c` | Forge owner | Gap or difference |
| --- | --- | --- | --- |
| Which bytes are code | Executable segment ranges and the registered jump targets | Parsed image and analysis, then recovery | Forge records functions. It has no registry of block entries. [REC.1](../../block-oriented-code-recovery.md) specifies one and nothing implements it. |
| Instruction semantics | QEMU's translator and helper bitcode | ISA semantics and lifting, admitted per instruction form | rev.ng's semantics carry none of the evidence Forge's qualification contract requires. |
| Registers and flags | Process-wide globals | Generated module: one context per invocation, shared by nested bodies | A single global copy excludes threads. |
| Guest memory | Identity mapping, raw host access | Memory core, the image resolver and stack marks | rev.ng checks nothing. Forge may not treat a guest address as a host pointer. |
| Return address | `root` pushes and dispatches on the real value. Isolated code does neither. | Lifting: the protected return slot with RSP, address and mark checks ([`memory.cpp` L236–L270](../../../../compiler/src/lift/memory.cpp#L236-L270)) | Forge already checks every return at the transfer. rev.ng's fast path does not. |
| Target lookup | One switch over all jump targets, and one over function entries | Recovery: one proved target, or a bounded table per site ([`lift.cpp` L764–L813](../../../../compiler/src/lift/lift.cpp#L764-L813)) | Forge has per-site sets only and no process-wide lookup. |
| A miss | Abort at run time, `unreachable`, or a native jump | Recovery refuses the build. A table default raises a control fault. | rev.ng defers the miss to run time. Two of its three outcomes are not attributed. |
| Imports | Native jump with shared registers and stack | Managed process composition binds IAT slots through the service catalogue | The rev.ng mechanism needs the same ISA, ABI and address space on both sides. |
| Native code calling back | Any executable guest address that native code jumps to | Runtime: a proved entry, a signature and controlled re-entry | rev.ng's re-entry is implicit and unchecked. |
| Leaving the fast path | Host unwinder, C++ personality, landing pad, `setjmp` and `longjmp` | None. Forge has one realm. | A second realm would need a new owner in the execution core and in the Darwin layer. |
| Process start | A Linux stack with arguments, environment and auxiliary vector ([`support.c` L63–L205, L466–L520][rt-main]) | Shared startup and the Darwin entry | Nothing is reusable. |

Forge has no owner today for three things rev.ng's `root` relies on: a
process-wide registry of translated addresses keyed by guest address, an
entry contract that every registered address accepts from any predecessor,
and a run-time miss that reports missing coverage.

rev.ng has no owner for four things Forge's contracts require: checked
access order, import precedence over image addresses, a verified return, and
state that is not global.

## The source against the publications

| Topic | Published | Source at `bb735a4c` | Standing |
| --- | --- | --- | --- |
| Discovery analyses | 2016 §3–§4: a global data scan, the Simple Expression Tracker and OSRA | Neither analysis name occurs under `lib`, `include` or `tools`. A value analysis over an optimized copy replaces them. The data scan is limited to position-dependent inputs. | Changed |
| Completeness | 2016 §5.2: measured coverage, and a run-time failure on a missed target | Same structure: `unknown_pc` | Unchanged: measured, never proved |
| Every address as a jump target | 2016 §2.1 rejects it for its performance cost and, on variable-length ISAs, its output size | Not implemented | Rejected by the authors |
| Indirect call targets | 2017 §2.1: a separate problem that does not affect functionality, because the pointers appear elsewhere | Discovery leaves indirect calls alone. Entries come from address-taken candidates. | Unchanged |
| Call and return definition | 2017 §4.2: ISA-neutral, covering link registers and delay slots | Same pattern | Unchanged |
| Leaving an isolated function | 2019 §III-C and Fig. 1d: `function_dispatcher` raises an exception on a miss and `root` resumes | The default is `unreachable`. Only classified exits raise. | Changed |
| Bad return address | 2019 §III-C: checked after every call | No check. Three notes say checks should become optional. | Removed |
| Registers as locals | 2019 §V: future work | Present on the decompiler branch only | Decompiler-only |
| Dynamically linked inputs | 2016 and 2017: unsupported. 2019: assumed available. | x86-64 guests only, by native jump | Optional and same-ISA |
| Runnable guests | 2016: ARM, MIPS, x86-64. 2019: every QEMU architecture. | Seven PC handlers ([`ProgramCounterHandler.cpp` L904–L927][pch-create]). The test excludes AArch64 from running. | Narrower than published |
| Host targets | 2019 §I: every LLVM target with libgcc unwinding | ELF, x86-64, Linux: the linker, its emulation and the dynamic loader are named ([`LinkForTranslation.cpp` L156, L213–L214, L244–L253][link-args]) | Unavailable elsewhere |
| Performance | 2019 §IV: see below | No measurement in the tree | Published for a 2019 revision only |
| Purpose | 2016 and 2019: a binary translator | The [documentation](https://docs.rev.ng/what-is-revng/) presents a decompiler. Both recompile artifacts carry the `automation` tag. | Secondary use |

The 2019 measurement is SPECint 2006 built with GCC 4.9.3 for x86-64 Linux
and translated to x86-64 Linux, on an Intel Xeon L5420 at 2.50 GHz with 24 GB
of memory, three runs, using QEMU 2.5.0 and LLVM 7.0. Slowdown against native
code was 2.25× with isolation, 3.20× without and 6.11× under QEMU. Four of
twelve benchmarks raised exceptions: 329,261 in `gcc`, 26,905 in
`xalancbmk`, 8,444 in `perlbench` and 2 in `omnetpp`. Guest and host were the
same ISA. That run had the exception fallback and the return check that the
source no longer has.

The 2016 measurement is 104 coreutils programs, statically linked, for ARM,
MIPS and x86-64, translated to x86-64. Translating one ARM program of 305 KiB
on average took about 110 seconds on an AMD Opteron 8378 with 32 GiB.

A note in the tree, marked as outdated by its own header, says that
non-trivial register allocation on `root` can be prohibitively slow
([`FromIRToExecutable.rst` L1–L5, L114–L117][ir2exe]). The compile step still
disables one machine-level loop optimization
([`CompileModulePipe.cpp` L94][compile]).

## What would need independent evidence on macOS ARM64

None of these was tested. Each is an assumption the source makes about its
host, followed by what Forge would have to establish before relying on
anything similar.

| Assumption in the source | Why it does not transfer as read | Evidence needed |
| --- | --- | --- |
| **ELF.** Guest segments can be linked at their original addresses in a non-relocatable executable with 4,096-byte pages. | The link is written against one ELF linker and its options. Forge's guest image base is `140000000` and its contracts forbid treating a guest address as a host pointer whatever the host can map. | None is useful. The mechanism is excluded by Forge's memory contract, not by the host. |
| **Host unwinding.** A C runtime function can raise through any number of generated frames to a catch-all landing pad in `root`, using the libgcc interface and the C++ personality routine. | The unwinder, the unwind tables and the personality routine are the host's. Forge's admitted tails use `musttail`, which removes frames the unwinder would walk. | Whether a foreign exception raised below generated ARM64 frames reaches a landing pad on Darwin, at what cost, and with which unwind tables. |
| **Signals.** A SIGSEGV handler can read the faulting address and the saved registers by fixed index and leave by `longjmp`. | The register indices are those of one operating system and one ISA ([`Register.h` L1117–L1129][reg-mctx]). Forge's Darwin startup already owns the process's signal policy. | Whether any use of a host fault as a control transfer can coexist with that policy. |
| **External calls.** Library code is host code for the guest's ISA and ABI at an address the guest can jump to. | A Windows x64 import has no ARM64 body at its guest address. Forge binds imports to typed services. | None. The mechanism has no cross-ISA form. |
| **Guest state.** One global copy of the CPU state is enough. | It excludes threads. Forge's context is per invocation. | The cost of an in-memory context at every entry, which is the unknown P5 names. |
| **Memory ordering.** Host loads and stores have the guest's ordering. | True only when guest and host are the same ISA. | Outside this study. It belongs to CPU.4. |
| **Unreachable code.** Reaching `unreachable` is harmless enough to ship. | Whether the back end traps there depends on the target and its options. | None. Forge's V3 requires an attributed outcome at every miss. |

## What the trace establishes

Placed against the [fact classes](protocol.md#fact-classes):

- **Before execution**, rev.ng fixes the executable ranges, the set of jump
  targets and the set of function entries. It proves none of them complete.
- **At the transfer**, `root` tests membership of the full guest PC in the
  jump-target set, and membership of the address in the executable ranges.
  It tests nothing about the incoming state, because every block accepts the
  same one.
- **For optimization only**, it enumerates targets at individual exits,
  turns calls into host calls and splits `root` into functions.

`root` does separate coverage from optimization. It does so by making every
translated block accept the same in-memory state from any predecessor. The
published price of that contract is the difference between 3.20× and 2.25×,
on a same-ISA host. Isolation recovers the difference by dropping the
contract inside each function, and at this revision it also drops the
attributed miss.

Against the [predictions](protocol.md#predictions):

- **P1 held for `root`.** A missed guest code address ends in a failing
  default path. For isolated code it was too generous: two defaults are
  `unreachable`.
- **P2 held.** Isolated functions are a fast path over the dispatcher, with
  all CPU state in memory.
- **P3 held in part.** Leaving the fast path was designed around ELF
  exception handling, and returning from a native library depends on a Linux
  signal and `longjmp`. At this revision the most common miss in isolated
  code does not unwind at all.

## Limits

- Nothing was built or run. No statement here is an observation of a
  translated program.
- The LLVM fork, the build orchestration and most of QEMU were not read.
- The papers' measurements belong to revisions from 2016 to 2019 and to
  same-ISA or Linux-to-Linux configurations. None is a measurement of the
  revision traced here.
- Whether an exit through `revng_abort` resumes in `root` is unresolved.

[tree]: https://github.com/revng/revng/tree/bb735a4cc038168918d2d478d3e75d258bc669e2
[cmake]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/CMakeLists.txt#L229-L235
[readme]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/README.md#L23-L28
[pipeline]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/python/revng/internal/pipeline.yml#L808-L861
[e2e]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/share/revng/test/configuration/revng/end-to-end-translation.yml#L9-L53
[qa-runtime]: https://github.com/revng/revng-qa/blob/b5d1fb0163805750902dbe10d5b5e09ac82f62ce/share/revng/test/configuration/revng-qa/runtime.yml#L12-L56
[qa-call]: https://github.com/revng/revng-qa/blob/b5d1fb0163805750902dbe10d5b5e09ac82f62ce/share/revng/test/tests/runtime/function-call.c
[q-call]: https://github.com/revng/qemu/blob/71227211d08af04a909e7aeae069720e2ca39cdc/target/i386/tcg/translate.c#L3578-L3610
[q-push]: https://github.com/revng/qemu/blob/71227211d08af04a909e7aeae069720e2ca39cdc/target/i386/tcg/translate.c#L2552-L2571
[q-jmp]: https://github.com/revng/qemu/blob/71227211d08af04a909e7aeae069720e2ca39cdc/target/i386/tcg/translate.c#L512-L516
[q-jr]: https://github.com/revng/qemu/blob/71227211d08af04a909e7aeae069720e2ca39cdc/target/i386/tcg/translate.c#L7039-L7041
[q-flags]: https://github.com/revng/qemu/blob/71227211d08af04a909e7aeae069720e2ca39cdc/libtcg/libtcg.c#L498-L499
[q-goto]: https://github.com/revng/qemu/blob/71227211d08af04a909e7aeae069720e2ca39cdc/tcg/tcg-op.c#L3333-L3340
[it-mem]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/InstructionTranslator.cpp#L846-L934
[it-exit]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/InstructionTranslator.cpp#L1398-L1408
[jtm-pin]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/JumpTargetManager.cpp#L75-L128
[jtm-harvest]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/JumpTargetManager.cpp#L558-L605
[jtm-indirect]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/JumpTargetManager.cpp#L851-L883
[jtm-register]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/JumpTargetManager.cpp#L999-L1079
[jtm-default]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/JumpTargetManager.cpp#L1099-L1116
[jtm-form]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/JumpTargetManager.cpp#L1159-L1167
[jtm-rebuild]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/JumpTargetManager.cpp#L1216-L1290
[jtm-ispc]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/JumpTargetManager.h#L302-L328
[jt-reason]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/include/revng/Lift/JumpTargetReason.h#L22-L52
[ra-all]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/RootAnalyzer.cpp#L866-L879
[cd]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/share/doc/revng/developer-manual/code-discovery.md
[fci]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionCallIdentification/FunctionCallIdentification.cpp#L80-L232
[efa-callees]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/DetectABI.cpp#L1163-L1186
[efa-unused]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/CollectFunctionsFromUnusedAddresses.cpp#L52-L117
[iso-call]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L240-L297
[iso-unexp]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L333-L342
[iso-anypc]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L344-L418
[iso-type]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L612
[inv-tramp]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/InvokeIsolatedFunctions.cpp#L78-L194
[inv-catch]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/InvokeIsolatedFunctions.cpp#L91-L147
[inv-fd]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/InvokeIsolatedFunctions.cpp#L204-L248
[inv-dyn]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/InvokeIsolatedFunctions.cpp#L250-L282
[out-ra]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/Outliner.cpp#L205-L235
[out-post]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/Outliner.cpp#L379-L386
[drop-ra]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionCallIdentification/DropOpaqueReturnAddress.cpp#L23-L47
[compile]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Recompile/CompileModulePipe.cpp#L90-L192
[ext-back]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/ExternalJumpsHandler.cpp#L44-L128
[ext-out]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/ExternalJumpsHandler.cpp#L143-L223
[ext-main]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/ExternalJumpsHandler.cpp#L292-L336
[arch-jump]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/include/revng/Model/Architecture.h#L282-L298
[reg-mctx]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/include/revng/Model/Register.h#L1117-L1129
[pch-create]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Model/ProgramCounterHandler.cpp#L904-L927
[link-args]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Recompile/LinkForTranslation.cpp#L137-L298
[link-seg]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Recompile/LinkForTranslation.cpp#L209-L219
[link-pre]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Recompile/LinkForTranslation.cpp#L313-L328
[rt-main]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/share/revng/support.c#L63-L520
[rt-unknown]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/share/revng/support.c#L305-L318
[rt-isexec]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/share/revng/support.c#L430-L439
[rt-segv]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/share/revng/support.c#L441-L452
[rt-abort]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/share/revng/support.c#L522-L538
[ir2exe]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/docs/FromIRToExecutable.rst#L114-L117
