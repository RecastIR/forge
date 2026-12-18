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

Three kinds of statement are kept apart below
*([corrected, B1 and B2](corrections.md#b-revng-trace))*:

- **Emitted IR.** What the passes read here put into the LLVM module. This
  is what the trace establishes.
- **Possible back-end behavior.** What the code generator may do with that
  IR. It is not established. The LLVM fork was not read and nothing was
  compiled.
- **Observed execution.** None.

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
small C programs ([`runtime.yml` L12–L56][qa-runtime],
[`function-call.c`][qa-call]). Which guests the test reaches follows from
the tags each build carries
*([corrected, B7](corrections.md#b-revng-trace))*:

| Guest build | Translated | Run | Compared with QEMU |
| --- | --- | --- | --- |
| ARM, MIPS, MIPSel, x86-64, s390x and i386, statically linked | Yes | Yes | Yes |
| The native host, dynamically linked | Yes | Yes | **No.** The QEMU run is selected for cross-compiled builds only, and the comparison leaves the native run out. Its output is compared with nothing. |
| AArch64, statically linked | **No.** It carries neither tag the translation step selects. | No | No |

Every translated input is a Linux ELF program built with `-fno-pic`,
`-fno-pie` and `-no-pie`, and the test takes the build that kept its debug
information ([`runtime.yml` L4–L11][qa-flags],
[`architectures.yml` L16–L20][qa-arch]). So the test translates and
compares six cross-built guests, counting MIPS in both byte orders, and
translates one native build that it compares with nothing. All seven are
position-dependent and unstripped. It translates no AArch64 guest, no
position-independent or stripped input and no PE file. Both artifacts are
described as executables for Linux x86-64, and no other host appears.

## Trace 1: one indirect call

The instruction is `call` through a register or a memory operand on x86-64.

| Step | What happens | Where |
| --- | --- | --- |
| 1. Guest semantics | QEMU loads the operand first. It then computes RSP − 8, stores the next instruction's address there, and writes RSP. It writes the target to the guest PC and ends the block as an indirect jump. | [`translate.c` L3578–L3584, L3601–L3610][q-call], [L2552–L2571][q-push], [L512–L516][q-jmp], [L7039–L7041][q-jr] |
| 2. Block end | libtcg disables QEMU's block chaining and block lookup, so the indirect jump ends in a plain exit from the translation block. | [`libtcg.c` L498–L499][q-flags], [`tcg-op.c` L3333–L3340][q-goto] |
| 3. TCG to LLVM | A guest load or store becomes an integer-to-pointer cast of the guest address and a host load or store. Registers and flags are global variables, called CSVs. The block exit becomes a call to a marker followed by `unreachable`. A constant that is stored to memory and lies in an executable range is registered as a jump target, which is how the pushed return address gets a translation. | [`InstructionTranslator.cpp` L846–L934][it-mem], [L1398–L1408][it-exit] |
| 4. Indirect exits | Each exit whose PC is not a constant becomes a branch to one shared block, `anypc`. | [`JumpTargetManager.cpp` L851–L883][jtm-indirect] |
| 5. Iterative discovery | Translation and analysis alternate until a round changes nothing. A value analysis looks at the PC written before every block exit, and an indirect call is one of them. If every possible value is a valid code address, the exit is replaced by a local switch over those values whose default is a second shared block, `unexpectedpc`. Otherwise the exit stays on `anypc`. The analysed region is walked backward inside one function and does not enter callers. | [`RootAnalyzer.cpp` L866–L879][ra-all], [L992–L1005][ra-pc], [`JumpTargetManager.cpp` L75–L128][jtm-pin], [`code-discovery.md` L88–L95][cd] |
| 6. Call identification | A call is a branch preceded by a store of the next instruction's address, into a register or onto the top of the stack, within one instruction plus any delay slot. The definition names no ISA. A call block that ends in a switch is recorded as an indirect call with no single callee. | [`FunctionCallIdentification.cpp` L80–L232][fci], [L244–L274][fci-indirect] |
| 7. Function entries | Callees of identified calls. Also a registered jump target that was found as a simple literal, in unread global data, or in a value stored to memory and never written to the PC. Such a target is left out when it is part of another function's graph, a direct-jump target, a return address or the address of a memory load. | [`DetectABI.cpp` L1163–L1186][efa-callees], [`CollectFunctionsFromUnusedAddresses.cpp` L52–L117][efa-unused] |
| 8. Emitted dispatch | `root` holds one switch with a case for every registered jump target. In `recompile-isolated` the call handler looks among the block's successors in the recovered graph for a call edge and expects at most one. With none it emits no call. With one, it emits a host call of the isolated callee when the edge names a function that the IR agrees on, a call of `dynamic_<symbol>` when the edge names a symbol, and a call of `function_dispatcher` otherwise. | [`JumpTargetManager.cpp` L1216–L1290][jtm-rebuild], [`IsolateFunctions.cpp` L240–L297][iso-call] |

**Discovery does not leave indirect calls alone**
*([corrected, B3](corrections.md#b-revng-trace))*. As published, step 5
ended with that sentence and cited the manual's L137. The manual's
sentence is about one rewriting of the graph, which replaces the edge from
each *direct* call to its callee with an edge to the return address. It
says nothing about discovery. In the source the value analysis registers
the PC written before every exit, and call identification expects the
switch that results. So `root` can hold a per-site target set for an
indirect call. It uses the set to optimize, with the dispatcher behind it
for every value outside the set. That is the pattern this study describes
for Forge: a target set consumed as an optimization fact.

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
functions in the model: called addresses, and address-taken candidates
under the exclusions in step 7.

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
        G["isolated caller G, at the fall-through of its call"]
        FD["function_dispatcher: switch on the guest PC"]
        HR["host ret, the PC variable left as it is"]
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
    B -->|"direct edge, or a local switch over enumerated targets"| B
    B -->|"unresolved indirect exit"| A
    B -->|"default of a local switch"| U
    A --> D
    U --> D
    T -->|"invoke"| F
    T -->|"normal return"| D
    T -.->|"unwind"| C
    C --> U
    F -->|"call edge names one function"| F
    F -->|"indirect call"| FD
    F -->|"call or tail jump that names a symbol"| DY
    FD -->|"case: function entry"| F
    FD -->|"default"| UN
    F -->|"its own unexpectedpc"| UN
    F -->|"after a call to a callee summarized as never returning"| UN
    F -->|"guest return"| HR
    F -->|"indirect tail jump that names no symbol"| HR
    HR -->|"host caller is the trampoline"| T
    HR -->|"host caller is isolated, PC not compared"| G
    F -->|"broken return, longjmp, killer block or unmatched jump"| AB
    DY --> AB
    AB -.->|"if the unwinder finds the landing pad"| C
```

The diagram is drawn from the emitted IR. It was not rendered for the
corrections, because no renderer was installed, and no path in it was
executed. As published it had no edge for a guest return or for a tail
jump out of an isolated function, and it showed two paths to
`unreachable` where there are three
*([corrected, B2 and B5](corrections.md#b-revng-trace))*.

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

- A call whose edge names one function is a host call. Afterwards control
  continues at the static fall-through. The guest PC is not compared with
  the expected return address ([`Outliner.cpp` L379–L386][out-post]).
- A guest return is a host `ret`
  ([`IsolateFunctions.cpp` L344–L418][iso-anypc]).
- An indirect jump that the analysis classifies as a tail call, and that
  names no symbol, is also a host `ret`
  ([below](#the-indirect-tail-jump)).

**The return address in the emitted IR**
*([corrected, B1](corrections.md#b-revng-trace))*. Before the host call,
the outliner injects a store of an opaque value into the place where the
return address was saved: the link register or the top of the stack. Its
comment gives the purpose, which is to make the instruction that saves the
return address dead so that an optimizer collects it
([`Outliner.cpp` L205–L235][out-ra]). A later pass replaces the opaque
value with `undef`
([`DropOpaqueReturnAddress.cpp` L23–L47][drop-ra]).

Which optimizer runs between the two depends on the branch:

| Branch | Passes between the outliner and code generation | Where |
| --- | --- | --- |
| Towards the decompiler | Dead-store and dead-code elimination, then `drop-opaque-return-address` | [`pipeline.yml` L326–L337][pipe-dse] |
| `recompile-isolated` | `drop-opaque-return-address` and `inline-segment-global-getters` only. The compile step then runs global dead-code elimination and the code generator. | [`pipeline.yml` L835–L852][pipe-iso], [`CompileModulePipe.cpp` L171–L173][compile] |

- **Emitted IR, on `recompile-isolated`:** the original store of the
  return address is still there, followed by a store of `undef` to the
  same place. The content of the slot at the call is unspecified.
- **Possible back-end behavior:** not established. A code generator may
  drop either store.
- **Observed execution:** none.

As published, this study said the return slot "does not hold the return
address on this path". The source does not support that. What the source
does show is that nothing compares the PC after the call.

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

| Exit | Emitted IR | Where |
| --- | --- | --- |
| Indirect call to an address that is not a function entry | `unreachable`, the default of `function_dispatcher` | [`InvokeIsolatedFunctions.cpp` L217–L223, L247][inv-fd] |
| A local switch misses | `unreachable` | [`IsolateFunctions.cpp` L333–L342][iso-unexp] |
| A callee summarized as never returning does return | `unreachable`, emitted after the call | [`Outliner.cpp` L246–L252][out-nr], [L366–L373][out-nr2], [`IsolateFunctions.cpp` L223–L228][iso-nr] |
| A callee returns somewhere other than the fall-through | Not detected | [`Outliner.cpp` L379–L386][out-post] |
| An indirect tail jump that names no symbol | Host `ret`. `function_dispatcher` is never reached. | [`CFGAnalyzer.cpp` L940–L949][cfg-tail], [`IsolateFunctions.cpp` L230–L237][iso-jump], [L393–L397][iso-anypc] |
| An exit classified as a broken return, a `longjmp`, a killer block or unreachable, or one that matches no edge | `revng_abort` with a reason | [`IsolateFunctions.cpp` L344–L418][iso-anypc] |

Three exits are a bare `unreachable`, not two
*([corrected, B5](corrections.md#b-revng-trace))*. The third follows a
call whose callee the analysis summarized as never returning. If that
summary is wrong, the emitted program has no defined behavior at that
point.

The compile step sets no option that turns `unreachable` into a trap
([`CompileModulePipe.cpp` L130, L153–L159][compile]). What the machine code
does at those points was not observed.

#### The indirect tail jump

*([corrected, B2](corrections.md#b-revng-trace))* As published, the first
row above read "Indirect call or jump". A jump does not take that path.

1. The analysis records an indirect jump that looks like a tail call as a
   call edge with no destination, marked as a tail call
   ([`CFGAnalyzer.cpp` L940–L949][cfg-tail]).
2. The isolation handler emits a call for an indirect jump only when the
   jump names a dynamic symbol
   ([`IsolateFunctions.cpp` L230–L237][iso-jump]).
3. The exit itself becomes `ret void`
   ([L393–L397][iso-anypc]).

So the emitted IR for such a jump is a host return with the target left in
the PC variable. Where that return lands depends on the host caller:

| Host caller of the function | What the emitted IR does next | Result |
| --- | --- | --- |
| `root`'s trampoline | Its normal return branches to the dispatcher, which switches on the PC ([`InvokeIsolatedFunctions.cpp` L78–L88][inv-ret]) | The tail target runs. Correct. |
| Another isolated function, by a host call | That caller resumes at its static fall-through. The PC is not compared. | The tail target never runs, even when it is a valid function entry. |

The second row is a silent wrong continuation: neither an abort nor an
`unreachable`. It is a reading of three code sites. It was not observed,
and whether another analysis prevents the combination was not
established. The 2019 paper describes a check after every call that would
catch it (§III-C, "Bad return address"). The source at this revision has
no such check.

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
| Isolated call to isolated callee | Same CSVs | Same | In the emitted IR the store of the return address is followed by a store of `undef` to the same slot, so the slot's content is unspecified. Machine code not observed. | The host return address is the continuation | The static fall-through, unchecked |
| Indirect tail jump out of an isolated function | Same CSVs | Same | Unchanged by the jump | The host frame is popped by a host `ret` | The host caller's: the dispatcher if that is the trampoline, otherwise an isolated caller's fall-through |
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
| Return address | `root` pushes and dispatches on the real value. Isolated code returns by a host `ret` and compares nothing, and its IR leaves the slot's content unspecified. | Lifting: the protected return slot with RSP, address and mark checks ([`memory.cpp` L236–L270](../../../../compiler/src/lift/memory.cpp#L236-L270)) | Forge already checks every return at the transfer. rev.ng's fast path does not. |
| Target lookup | One switch over all jump targets, and one over function entries. In `root`, also a local switch at each exit whose targets the value analysis enumerated, indirect calls included. | Recovery: one proved target, or a bounded table per site ([`lift.cpp` L764–L813](../../../../compiler/src/lift/lift.cpp#L764-L813)) | Forge has per-site sets only and no process-wide lookup. rev.ng has both, and treats the per-site set as an optimization. |
| A miss | Abort at run time, `unreachable`, a host return to another continuation, or a native jump | Recovery refuses the build. A table default raises a control fault. | rev.ng defers the miss to run time. Three of its four outcomes are not attributed. |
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
| Indirect call targets | 2017 §2.1: a separate problem that does not affect functionality, because the pointers appear elsewhere | The value analysis covers the PC written before an indirect call like any other exit. Where it enumerates every target, `root` gets a local switch. Function entries come from called addresses and address-taken candidates. | Not contradicted |
| Call and return definition | 2017 §4.2: ISA-neutral, covering link registers and delay slots | Same pattern | Unchanged |
| Leaving an isolated function | 2019 §III-C and Fig. 1d: `function_dispatcher` raises an exception on a miss and `root` resumes. An indirect jump calls the function dispatcher. | The default is `unreachable`. Only classified exits raise. An indirect tail jump is a host `ret` and never reaches the dispatcher. | Changed |
| Bad return address | 2019 §III-C: checked after every call | No check ([`Outliner.cpp` L379–L386][out-post]) | Removed. Nothing read says whether upstream means to restore it. |
| Registers as locals | 2019 §V: future work | Present on the decompiler branch only | Decompiler-only |
| Dynamically linked inputs | 2016 and 2017: unsupported. 2019: assumed available. | x86-64 guests only, by native jump | Optional and same-ISA |
| Runnable guests | 2016: ARM, MIPS, x86-64. 2019: every QEMU architecture. | Program-counter handling for seven architectures through two classes: one for ARM, and one shared by x86-64, x86, MIPS, MIPSel, AArch64 and SystemZ ([`ProgramCounterHandler.cpp` L904–L927][pch-create]). The end-to-end test translates six of the seven and never AArch64. | Narrower than published |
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

The paper states the gain as "an average speedup of 1.42×" from function
isolation, and attributes it to "the optimizations that LLVM can apply
thanks to the simpler and clearer control-flow in isolated functions". It
does not divide the gain among causes, and it measures no build that
differs in the entry contract alone
*([corrected, B6](corrections.md#b-revng-trace))*.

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
| **Signals.** A SIGSEGV handler can read the faulting address and the saved registers by fixed index and leave by `longjmp`. | The handler takes the registers from the Linux signal context ([`support.c` L441–L452][rt-segv]). The source holds general-register indices for x86-64 only ([`Register.h` L655–L699][reg-greg]) and a program-counter index for x86-64 and ARM ([L1117–L1129][reg-mctx]). Forge's Darwin startup already owns the process's signal policy. | Whether any use of a host fault as a control transfer can coexist with that policy. |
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
translated block accept the same in-memory state from any predecessor.

**What that contract costs is not published**
*([corrected, B6](corrections.md#b-revng-trace))*. As published, this
study called the difference between 3.20× and 2.25× "the published price
of that contract". The paper does not say that. The two figures are one
measured configuration against another, on a same-ISA host in 2019, and
the paper credits the difference to LLVM's optimizations on simpler
control flow. The two configurations differ in more than the entry
contract: host calls and returns replace dispatch, and the fallback and
the return check of that revision are present in one. Reading the whole
difference as the cost of the contract was this study's inference. It is
withdrawn as a figure. What stands is weaker: the configuration that kept
the uniform contract everywhere was the slower one in the only published
comparison.

At this revision isolation also drops the attributed miss inside each
function.

Against the [predictions](protocol.md#predictions):

- **P1 held for `root`.** A missed guest code address ends in a failing
  default path. For isolated code it was too generous: three exits are a
  bare `unreachable`, and an indirect tail jump is a host return that
  nothing checks.
- **P2 held.** Isolated functions are a fast path over the dispatcher, with
  all CPU state in memory.
- **P3 held in part.** Leaving the fast path was designed around ELF
  exception handling, and returning from a native library depends on a Linux
  signal and `longjmp`. At this revision a miss at an indirect call in
  isolated code does not unwind at all. Which miss is the most common was
  not measured, and the earlier wording that said so is withdrawn.

The corrections change the detail of P1 and P3 and neither result.

## Limits

- Nothing was built or run. No statement here is an observation of a
  translated program.
- The LLVM fork, the build orchestration and most of QEMU were not read.
  What the code generator does with a store of `undef`, or at an
  `unreachable`, is therefore not established.
- The indirect tail jump's wrong continuation is read from three code
  sites. Whether an earlier analysis keeps such a jump from being
  classified as a tail call inside a host-called function was not
  established.
- Which guests the end-to-end test translates was read from its
  configuration at the two pins. No test log was read.
- The papers' measurements belong to revisions from 2016 to 2019 and to
  same-ISA or Linux-to-Linux configurations. None is a measurement of the
  revision traced here.
- Whether an exit through `revng_abort` resumes in `root` is unresolved.

[tree]: https://github.com/revng/revng/tree/bb735a4cc038168918d2d478d3e75d258bc669e2
[cmake]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/CMakeLists.txt#L229-L235
[readme]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/README.md#L23-L28
[pipeline]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/python/revng/internal/pipeline.yml#L808-L861
[pipe-dse]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/python/revng/internal/pipeline.yml#L326-L337
[pipe-iso]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/python/revng/internal/pipeline.yml#L835-L852
[e2e]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/share/revng/test/configuration/revng/end-to-end-translation.yml#L9-L53
[qa-runtime]: https://github.com/revng/revng-qa/blob/b5d1fb0163805750902dbe10d5b5e09ac82f62ce/share/revng/test/configuration/revng-qa/runtime.yml#L12-L56
[qa-flags]: https://github.com/revng/revng-qa/blob/b5d1fb0163805750902dbe10d5b5e09ac82f62ce/share/revng/test/configuration/revng-qa/runtime.yml#L4-L11
[qa-arch]: https://github.com/revng/revng-qa/blob/b5d1fb0163805750902dbe10d5b5e09ac82f62ce/share/revng/test/configuration/revng-qa/architectures.yml#L16-L20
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
[ra-pc]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/RootAnalyzer.cpp#L992-L1005
[cd]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/share/doc/revng/developer-manual/code-discovery.md
[fci]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionCallIdentification/FunctionCallIdentification.cpp#L80-L232
[fci-indirect]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionCallIdentification/FunctionCallIdentification.cpp#L244-L274
[cfg-tail]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/CFGAnalyzer.cpp#L940-L949
[efa-callees]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/DetectABI.cpp#L1163-L1186
[efa-unused]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/CollectFunctionsFromUnusedAddresses.cpp#L52-L117
[iso-call]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L240-L297
[iso-nr]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L223-L228
[iso-jump]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L230-L237
[iso-unexp]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L333-L342
[iso-anypc]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L344-L418
[iso-type]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/IsolateFunctions.cpp#L612
[inv-tramp]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/InvokeIsolatedFunctions.cpp#L78-L194
[inv-ret]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/InvokeIsolatedFunctions.cpp#L78-L88
[inv-catch]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/InvokeIsolatedFunctions.cpp#L91-L147
[inv-fd]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/InvokeIsolatedFunctions.cpp#L204-L248
[inv-dyn]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionIsolation/InvokeIsolatedFunctions.cpp#L250-L282
[out-ra]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/Outliner.cpp#L205-L235
[out-nr]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/Outliner.cpp#L246-L252
[out-nr2]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/Outliner.cpp#L366-L373
[out-post]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/EarlyFunctionAnalysis/Outliner.cpp#L379-L386
[drop-ra]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/FunctionCallIdentification/DropOpaqueReturnAddress.cpp#L23-L47
[compile]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Recompile/CompileModulePipe.cpp#L90-L192
[ext-back]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/ExternalJumpsHandler.cpp#L44-L128
[ext-out]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/ExternalJumpsHandler.cpp#L143-L223
[ext-main]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/lib/Lift/ExternalJumpsHandler.cpp#L292-L336
[arch-jump]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/include/revng/Model/Architecture.h#L282-L298
[reg-greg]: https://github.com/revng/revng/blob/bb735a4cc038168918d2d478d3e75d258bc669e2/include/revng/Model/Register.h#L655-L699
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
