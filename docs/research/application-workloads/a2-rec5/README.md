# A2.REC.5 · Can Forge separate AOT coverage from indirect-call optimization?

[Criteria fixed first](protocol.md) · [Forge grounding](forge.md) ·
[rev.ng source trace](revng.md) · [Comparison](comparison.md) ·
[References and calculations](references.md)

**Research only.** Nothing was implemented, built or executed. No
execution policy changes. Windows x64 to native macOS ARM64 AOT remains the
sole production path. Every decision below is left to the maintainer.

Evidence base: [#150](https://github.com/RecastIR/forge/pull/150) at
`31ee52a3`. Read-only sources:
[#151](https://github.com/RecastIR/forge/pull/151),
[#152](https://github.com/RecastIR/forge/pull/152) and
[#153](https://github.com/RecastIR/forge/pull/153). Primary implementation
study: rev.ng at `bb735a4c`.

**A later commit on #153.** While this study was being written, #153's
branch gained `9d8e0d56`. It reports that the maintainer answered yes to
#153's question in a working session, says the answer is not yet recorded
on a pull request, and scopes an implementation under the same name,
A2.REC.5. This study keeps the pin its assignment names, does not rely on that
report and writes every decision below as open. Its findings and that
scope note do not disagree.
[Details](references.md#work-that-appeared-during-the-study)

**A second study.** [#154](https://github.com/RecastIR/forge/pull/154) is
another draft for this assignment, opened while this one was being
finished. It was not read, so the two are independent.
[Details](references.md#a-second-study-of-the-same-assignment)

**The follow-up was run.** After publication the
[count](../a2-rec5-callers/README.md) proposed [below](#one-follow-up) was
authorized and made. It answers the unknown this study calls most
consequential. Its amendments are applied below. Each is marked and
[listed in the protocol](protocol.md#amendments-after-the-follow-up). No
verdict or recommendation changed.

## Recommendation by call shape

The shapes are the seven rows of #153's census. Sites are Debug / Release.

| Call shape | Sites | Recommendation | Decisive evidence |
| --- | ---: | --- | --- |
| Import slot, called from memory, an adjacent load or a held register | 84 / 65 | **Retain** | The loader-published slot is the identity. Every design studied tests imports first. Nothing is gained by changing it. |
| Stack slot holding a saved import, reloaded before each call | 0 / 13 | **Retain** the identity proof. A rule is missing, not a design. | The slot is fully redefined inside the activation, so the proof is local: 6 to 93 positions (#152). A guard would change no outcome, because `main` cannot publish until its switch guards are admitted. |
| Writable local cell, adjacent load then register call | 37 / 0 | **Revise, conditional on [decision 1](#decisions-reserved-for-the-maintainer)** | The stop is a proof of identity whose cost is the whole program prefix. The check that makes a wrong target impossible already exists. |
| The same cell called from memory or a held register | 0 / 35 | **Revise on the same condition**, as one rule keyed on the checked live value | A check at the transfer does not care how the value reached the call. The operand forms become one. The one tail jump through the cell is not a call and needs the tail-call frame contract as well. |
| Constructor list walked from memory | 1 / 1 | **Retain** | It is already a proved table with a per-site dispatch on the full guest address. |
| Pointer table read by index | 4 / 4 | **Insufficient evidence** | An index-bound proof or a set of entries would each admit it. Neither was examined or priced. |
| Cursor walks, a mutable callback cell, a service result | 8 / 8 | **Insufficient evidence** | For a cell the program writes at run time, no identity proof can exist. Only a set of entries can run it. Its cost in Forge is counted on the register side only *([amended](protocol.md#amendments-after-the-follow-up))*. |

#153 prints 36 in the fourth row: 35 calls and one tail jump. This table
counts calls
([reconciliation](references.md#one-census-table-that-does-not-sum)).

The rule behind the table: **prove identity where the proof is bounded by
the function, and check at the transfer where the proof is bounded only by
the program.**

## Verdict on the architecture

**Retain** Forge's function-level, proof-carrying AOT architecture.
**Do not adopt** rev.ng's block dispatch or superset coverage.
**Insufficient evidence** to adopt or reject a checked set of function
entries.

The answer to the title question is **yes for identity and no for
coverage**:

* **Target identity is an optimization fact that Forge consumes as an
  admission fact.** Both `qrencode` stops are refusals to prove which
  target a call reaches. Lowering then checks the live target anyway, in
  the right order, before the frame changes. Four more facts are in the
  same position
  ([table](comparison.md#the-answer-fact-by-fact)).
* **Coverage cannot move to the transfer.** No check can create a
  translation. The sources examined settle coverage in three ways only:
  prove it, translate every byte, or cover a stated set and report the
  rest. None proves coverage of a computed target without proving
  identity.

So Forge can let the guest compute a destination and guarantee that **no
wrong code runs**, with mechanisms it already has. It can guarantee that
**the legal call is preserved** only where it proves identity, or where it
has compiled every destination the guest could name. Between those lies a
reported stop, and whether that is acceptable is decision 1.

### Why not rev.ng's design

[The trace](revng.md) follows one indirect call and three transfers through
the source at `bb735a4c`.

* It does separate coverage from optimization, in `root`: every translated
  block accepts the same in-memory state from any predecessor.
* It proves no coverage. A guest code address with no translation prints
  and aborts ([path](revng.md#an-address-with-no-translation)).
* As implemented it fails three vetoes fixed in advance. Guest memory is a
  raw host access at the guest's own address. On an x86-64 guest an address
  outside the guest's code is jumped to natively. In isolated functions two
  defaults are `unreachable`, the return address is not written and the
  host return is unchecked.
* Its published speed is for a same-ISA host: 2.25× native with isolation
  and 3.20× without, on SPECint 2006. That run had an exception fallback
  and a return check that the source no longer has.
* Its host assumptions are ELF, one linker, libgcc unwinding and a signal
  handler that leaves by `longjmp`. None was tested on macOS ARM64, and
  two cannot transfer whatever the host: mapping the guest at its own
  addresses and jumping into host libraries
  ([list](revng.md#what-would-need-independent-evidence-on-macos-arm64)).

The diagram of its transfer paths is in the
[trace](revng.md#trace-2-three-transfers).

### Why not superset coverage

ElevatorII has Forge's guest and host ISAs and the only coverage argument
that needs no discovery. It publishes 51× code size and 2.48× to 3.40×
native run time. It keeps no caller-derived fact at any entry, so Forge's
definedness proofs would have nothing to stand on. Its behavior for a
target that does not decode is not stated.

### What is left open

A checked set of function entries, written K0+K3 in the comparison, is the
only design studied that preserves a legally replaced pointer under
Forge's existing checks. Its lookup is at most 1,184 bytes and seven
comparisons on these builds *(estimate)*. Its expected cost was the
proofs that a function loses when it gains an unknown caller. The
[count](../a2-rec5-callers/README.md) found none lost at the two cell
targets, provided each member is entered with what its own body reads.
What it costs instead is a per-site filter that Forge's table analysis
does not have. Its address facts are uncounted
*([amended](protocol.md#amendments-after-the-follow-up))*.

## Strongest objection

**To retaining the architecture.** It has a ceiling this evidence cannot
see. A pointer the program supplies at run time, such as a callback or a
C++ virtual call, has no identity to prove. Each build of this one small C
program has one cell that the program itself writes, and seven more sites
with no nameable target. Retaining on that evidence may be
optimizing for the wrong workload.

**To the conditional revision.** It replaces "no program" with "a program
that may stop partway, with its earlier effects committed".
[REC §5.2](../../block-oriented-code-recovery.md#52-when-a-partial-graph-is-valid)
excludes a "trap-based substitute for a missing destination", and the
[cell contract](../../../program-architecture.md#writable-local-pointer-cells)
says the live check "cannot supply missing recovery evidence". And it buys
little: with identity granted at both anchors, the application still meets
TLS callbacks, the startup stack probe, two unadmitted switch guards and
30 services outside the catalogue.

## Counterexample and reversal conditions

**Counterexample to the guard.** A program stores the entry of another
function B into the cell through a computed pointer. Windows calls B. The
translation runs to the call and stops with a control fault. No decoded
store with a known destination does this in either build, but 317 stores
through computed pointers precede `3c88` in the model and are not shown to
miss the cell.

| Recommendation | Reverses if |
| --- | --- |
| Retain the architecture | An application's required path contains a pointer the program supplies at run time. Identity proofs cannot admit it at any budget, and a set of entries stops being optional. |
| Insufficient evidence on a set of entries | The follow-up's count. If few admitted facts are lost, the set should be put to the maintainer. If many are, it closes. **The count found none lost at the two cell targets, so the set is put to the maintainer as [decision 5](#decisions-reserved-for-the-maintainer).** The verdict's wording stays, because address facts and the other call shapes were not fully counted *([amended](protocol.md#amendments-after-the-follow-up))*. |
| Revise the two cell shapes | A store with a known destination writes the cell, or one of the 42 Debug and 41 Release relocated values the archive does not record points at it. Then the initial value is no longer a well-founded guess for that cell. |
| Retain the stack-reload proof | The switch guards in Release `main` are admitted. The reload then becomes the binding stop and should be decided together with the cells. |
| Do not adopt block dispatch | The question becomes indirect jumps or returns rather than calls. Block entries are what those need. |
| Do not adopt superset coverage | A guest with fixed-width instructions. Decoding every aligned word there is an ordinary linear sweep, not a 51× expansion. |

## Unresolved evidence

1. **What an unknown caller costs in Forge.** Counted after publication
   for the two cell targets: no admitted fact is lost. It no longer
   separates a single guarded target from a set. The per-site filter and
   the policy for a replaced pointer do. Address facts and the upper
   bound of each site's set are still uncounted
   *([amended](protocol.md#amendments-after-the-follow-up))*.
2. **The true size of the image-closed set.** #153 names 32 members per
   build. One is `__CTOR_LIST__`, which is data, so 31 are functions
   *([amended](protocol.md#amendments-after-the-follow-up))*.
   42 and 41 relocated cells have no recorded value, so #153's bound is
   74 and 73.
3. **Anything at run time.** No guest has run under any strategy. There is
   no profile, no hot-call count, no emitted code size and no timing for
   either build.
4. **What rev.ng's program does at `unreachable`.** It was not built.
5. **ElevatorII's miss and memory model.** Not stated in the paper. No
   source was available.
6. **Workloads with real mutable function pointers.** Each build has one
   cell that the program writes, with one call through it. There is no C++
   dispatch and no callback table.
7. **Other guests.** The walk through AArch64 and ARM/Thumb is an argument
   from public definitions and from how the sources handle them.

## Decisions reserved for the maintainer

Nothing below is decided or assumed by this study.

1. **May a translated program stop with an attributed report when the live
   value at an indirect transfer is outside the set compiled for that
   site, where today the build is refused?** REC §5.2 and the cell contract
   say no. #151 and #153 name the same decision. Everything else here
   depends on it. #153's later commit reports a yes for one case, the one
   in decision 2, and says a durable record is still owed.
2. **If yes, for which set?** #153 asks for one case: a writable local
   cell that passes steps 1 and 2, that no decoded instruction stores to or
   takes the address of, admitted with its relocated initial target and
   without the step 3 proof. This study adds one question: should the rule
   be keyed on the checked live value, so that the 35 Release sites that
   call the cell from memory or a held register fall under it too?
3. **If yes, how is it reported?** Whether a site admitted this way must be
   marked unproved in the readiness output. Whether the report must tell
   valid code that was not compiled for the site from an address that is
   not code. Forge's control fault does not separate them today.
4. **The stack reloads in Release.** A local proof as #152 describes, or
   the same guard. This can wait for the switch guards.
5. **Whether a checked set of entries is worth the per-site filter it
   needs.** The follow-up was authorized and run. It found no admitted
   fact lost at the two cell targets, so this study's own
   [reversal condition](#counterexample-and-reversal-conditions) puts
   the set here. A yes would also need the discovery-order question in
   the [entry contract](comparison.md#combinations-that-change-an-outcome)
   answered
   *([amended](protocol.md#amendments-after-the-follow-up))*.

Unchanged and not open here: every admission rule, limit, hold and
quarantine. TOOL and Darwin stay postponed.
[#129](https://github.com/RecastIR/forge/pull/129) and
[#133](https://github.com/RecastIR/forge/pull/133) stay frozen outside the
build. [#132](https://github.com/RecastIR/forge/pull/132) stays failed,
incomplete and **UNCONFIRMED**.
[#112](https://github.com/RecastIR/forge/pull/112) stays suspended. JIT and
interpreter fallback stay out of production scope.

## One follow-up

**Run after publication · Count what an unknown caller would cost on the
two frozen builds.** It was proposed here and not begun when this study
was published. [The count](../a2-rec5-callers/README.md) reports it. The
definition below is unchanged, so the result can be read against it. It
is left unnumbered, because #153's later commit
uses the next name for a different assignment. It is independent of that
assignment. Neither needs the other.

It needs no decision first and changes no admission rule. It is a
read-only count.

* **What.** List every rule in recovery and lowering that consults the
  identity of a caller. This study found three groups: definedness of
  registers and flags at entry, cell and frame-store proofs that walk to
  callers, and return-address reads resolved against known continuations.
  For each member of the image-closed set in each build, count the
  admitted facts that rest on such a rule. For each of the 50 Debug and 61
  Release sites that do not call through an import slot, record how many
  members could take the call.
* **Application checkpoint.** For Debug `3c88` and the other 36 sites on
  cell `1c1e0`, and for the 35 Release sites on cell `18170`: the number of
  entries that could take each call, and the number of admitted facts lost
  if `1aa50` and `16cc0` take an unknown caller. One figure per build
  summarizes it: **admitted facts lost per call site gained.**
* **What each result means.** If only the initial target could take the
  call at all 72 sites, a set adds nothing over a single guarded target on
  this application, and the question closes for `qrencode`. If no fact is
  lost, a set costs a table and should be put to the maintainer.
* **Stopping condition.** Stop when both builds are tabulated. Stop
  earlier, and report it, at the first rule whose answer would need a
  guest to run or an admission rule to change. No recovery rule, service,
  operand form or limit is added. One research slot.

## Limitations

* One serial investigation. Read-only upstream access and committed Forge
  evidence. No prototype, script, build, guest execution or hosted job.
* Every statement about rev.ng's run-time behavior is a reading of the
  code that emits it. Its dependencies are not pinned by its tree.
* ElevatorII, x86recomp and N64Recomp were read as documents.
* The combinations in the comparison are analyses. None exists as code.
* Two builds of one C program from one toolchain. They say nothing about
  C++ dispatch, other runtimes or how often pointers are rewritten.
* Published performance figures keep their own hardware, workload and
  baseline. None is a prediction for Forge.

## Memory and Resource Safety

No code, test, build file or dependency changed. This section records what
the analysis found about lifetimes and access, since two of the designs
studied depend on them.

| Area | Owner and borrowers | Finding | Evidence and limits |
| --- | --- | --- | --- |
| Guest memory access | Forge's core resolves each guest range to a scoped native view. Generated code borrows it for one access. | rev.ng and x86recomp's x64 mode use the guest address as a host address, or add it to a base without a bound. That is the veto V2. No surviving design changes Forge's resolver. | Read in source and in a document. Not executed. |
| Lookup storage | The module would own an immutable table, as it owns a bounded table today. Call sites borrow it. | No new owner, no run-time mutation and no lifetime beyond the module's. | Read in [`lift.cpp`](../../../../compiler/src/lift/lift.cpp#L764-L813). No such table was built. |
| Execution context | One context per invocation, shared by nested bodies through a pointer. | A looked-up call passes the same pointer a direct call passes. It adds no owner and no retained borrow. | Read in [`execution_context.cpp`](../../../../compiler/src/lift/execution_context.cpp#L54-L67). |
| Return slot | The calling activation owns its protected slot and checks it on return. | Independent of which body ran. Unchanged by every surviving design. rev.ng's isolated functions drop it, which is the veto V1. | Read in [`memory.cpp`](../../../../compiler/src/lift/memory.cpp#L236-L270) and in rev.ng's source. |
| Host unwinding as a control transfer | In rev.ng a C runtime function raises through generated frames to a landing pad in `root`. | Not adopted. Forge's admitted tails use `musttail`, which removes frames an unwinder would walk. Destruction order across such a transfer was not examined, because nothing here proposes it. | Read only. |
| Host signals as a control transfer | In rev.ng a SIGSEGV handler leaves by `longjmp`. | Not adopted. Forge's Darwin startup owns the process's signal policy. | Read only. |

No sanitizer ran. No component was instrumented or exercised.

## What was checked

| Check | Result |
| --- | --- |
| Pins and upstream heads, before the first commit and before publication | No upstream head moved. #153's branch gained one commit, which is recorded and was read. #154 appeared, which is recorded and was not read. |
| Every cited upstream line range re-read at its pinned revision | Passed: 48 ranges in rev.ng, 6 in its QEMU fork, 4 in x86recomp, 12 in Forge. Paper figures come from the copies whose hashes are in the references. |
| Relative links and their anchors resolve in the branch tree | Passed |
| Links to the three drafts and their anchors, at the pinned revisions | Passed |
| Other external links | Every pinned GitHub file and commit exists. Five of six other links loaded. The 2016 DOI redirects to its publisher, which refused the automated request. |
| Scope of the diff | Only this directory, the follow-up's directory and two entries in `docs/README.md` |
| Whitespace | `git diff --check` passed |
| Build, tests, format, lint, sanitizers, guest execution, hosted jobs | **Not run.** Markdown only, and the study's constraints forbid them. |

## Files

| File | Holds |
| --- | --- |
| [protocol.md](protocol.md) | Criteria, vetoes, table rows and predictions, committed before any source was read. Departures are listed at its end. |
| [forge.md](forge.md) | Where each build stops, the measured stop against the modeled cost, #153's guard, and what call lowering assumes |
| [revng.md](revng.md) | One indirect call and three transfers through rev.ng's source, with a diagram, a mapping to Forge's owners and a comparison with its papers |
| [comparison.md](comparison.md) | Six candidates and three combinations: vetoes, outcome tables, application effect, cost, other guests |
| [references.md](references.md) | Revisions, dependency provenance, paper hashes, every calculation, prediction results |
| [The count](../a2-rec5-callers/README.md) | The follow-up, added after publication: caller-dependent facts in the two cell targets and entries that could take each call |
