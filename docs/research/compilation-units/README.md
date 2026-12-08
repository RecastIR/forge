# BUILD.1: LLVM mechanism feasibility and retained obligations

**Status: research fixtures prepared; canonical Go driver and native experiments
are not run.** The retained [Go toolchain preflight](evidence/go-preflight-reviewed/receipt.json)
records that the available Go 1.26.5 cannot satisfy the existing module's Go 1.27
requirement or pinned go1.27.4 toolchain. Test, vet and run invocations stop before
building the driver; none is a passing check. The host is also Linux x86-64 without
the selected LLVM tools or Apple's native toolchain. O0 and O2 remain explicitly
`not_run`. Environment discovery does not establish LLVM verification, ARM64
object generation, linking or native execution.

This appendix supports the [compilation-unit architecture](../compilation-unit-architecture.md)
and [cross-unit contracts](../compilation-unit-contracts.md). It supplies a small,
reproducible experiment for the native mechanism uncertainty identified by
BUILD.0's `BUILD-LLVM-1`. It does not satisfy that experiment's **translated guest
equivalence** requirement. That remains a BUILD.2 obligation even after a future
successful native mechanism capture. The other
[BUILD.0 LLVM experiments](../compilation-scalability-llvm.md#bounded-qualification-work-for-subsequent-tasks)
retain their original scope and are not silently closed here.

## Reuse decision

The first serial prototype should emit and verify one independently owned LLVM
module at a time, produce an ordinary ARM64 Mach-O object for it, then link the
complete object set with the shared support object and existing runtime/startup
archives. Keep LLVM's existing native tool selection. The [current output
stage](../../../compiler/src/output/executable.cpp) uses `opt` for O2, `llc` for
objects, and `xcrun clang++` for final linking. Separate native objects do not
require adopting LLD or ThinLTO.

| LLVM mechanism | Reuse or adaptation | Boundary and unresolved evidence |
| --- | --- | --- |
| Independent `LLVMContext`s | Reuse one context owning each live unit's types, constants and IR. Rebuild declarations in that context from Forge-owned values. | No `Type*`, `Value*`, `Function*` or module object may be borrowed across contexts. Destroy the module before its context. Actual Forge owner-release tests belong to the extraction implementation. [Context isolation][context] |
| Separate modules and external declarations | Reuse native-visible definitions and matching declarations for admitted body dependencies. | Opaque pointers and the linker do not verify Forge context layout, analysis snapshot, target inventory or guest invocation semantics. Forge's manifest and ABI checks remain necessary. |
| Native object generation | Reuse `llc -filetype=obj` for independently serialized units. The first implementation can keep the current O0/O2 pipelines. | Check target architecture, Mach-O file type, object completeness and expected ownership before assembly; backend success does not establish guest correctness. [llc][llc] |
| Native linking | Reuse the existing native linker via the configured compiler driver. Supply required objects explicitly in the serial prototype. | Object symbols can connect direct and recursive calls without a guest-address lookup. A successful link does not detect semantic snapshot or layout incompatibility. Host linker failures and manifest failures have separate diagnostics. |
| Bitcode serialization | Reuse LLVM's existing representation for staging a completed unit and passing it to an external optimizer/backend. | Record exact producer/target configuration. Serialized bitcode is neither a guest semantic summary nor a promise of bounded optimizer memory. Preserve buffer ownership when using a lazy reader. [Existing pinned API audit](../compilation-scalability-llvm.md#reuse-assessment) |
| `llvm-link` | Useful for isolated diagnostic comparisons, not the proposed assembly path. | It combines inputs into one bitcode artifact; merging all units before optimization would recreate a whole-program IR owner. [llvm-link][llvm-link] |
| Cross-module optimization | Ordinary native linking is sufficient for the initial contract. Defer optimization across units. | Losing cross-unit inlining can add call/state materialization costs; measure them on actual translated code. Source-level native feasibility does not estimate Forge overhead. |
| ThinLTO summaries/importing/cache | Reuse candidates for BUILD.5 after correct serial units exist. ThinLTO summarizes emitted native IR, combines an index, imports bodies and runs backends. | It cannot certify recovery closure, omitted-edge proofs, caller-dependent validity or guest semantics. Importing changes live IR, dependencies and cache identity. Keep Forge summaries authoritative. [ThinLTO][thinlto] |

The inherited BUILD.0 [source inventory](../compilation-scalability-sources.json)
pins the LLVM 23.1.5 implementation audit to commit
`392dfff97d29b59d77e5cac6d4b6ef2585fe7117`. The official pages linked here were
revisited on **2026-12-08**; they are mutable documentation, and some describe
LLVM 24 development. They are supporting mechanism descriptions, not evidence
that the prepared fixtures passed the pinned 23.1.5 toolchain. No upstream
implementation or performance claim is adopted by this appendix.

### Tail transfers need an exact contract

For the ordinary LLVM calling convention used by this probe, a `musttail` call
requires compatible caller/callee prototypes, calling convention and
ABI-affecting attributes, followed immediately by the permitted return. LLVM
also restricts access to storage whose lifetime ends with the caller's frame.
The probe passes pointers to support-owned global storage, never a local alloca.
Its negative fixture deliberately changes arity. These rules motivate one
artifact-agreed signature and frame ownership rule; they do not authorize a
new guest tail form. [LLVM call instruction][call]

The intended native evidence includes assembly inspection of both directions:
an ARM64 `b` to the other unit's tail entry, with no `bl` to that entry. A bounded
100,000-transfer execution supplements that check; it is not a mathematical
proof that every possible tail graph has bounded stack use. The final BUILD.2
qualification must additionally observe protected guest return handling,
activation identity, callback provenance and allowed terminal outcomes.

The native `musttail` cycle is a **mechanism probe only**. Forge currently rejects
recursive guest tail transfers; BUILD.2 must qualify its currently admitted
**nonrecursive** tail transfers and preserve that restriction. This handwritten
native cycle does not provide admission evidence for a recursive guest transfer.

## Prepared experiment

All four `.ll` inputs are original, SDK-free research fixtures. They share an
explicit ARM64 Darwin triple and data layout. This small native context has two
64-bit fields solely to expose independently compiled loads/stores; it is **not
Forge's proposed guest context layout**. No guest executable, runtime service,
guest instruction lowering, interpreter or JIT participates.

| Input | Role |
| --- | --- |
| [unit-a.ll](unit-a.ll) | Direct caller, one side of ordinary mutual recursion, and one side of a `musttail` cycle. Uses external shared-state declarations. |
| [unit-b.ll](unit-b.ll) | Direct callee that updates the sole image cell and context, opposite recursion and tail entries. |
| [support.ll](support.ll) | Sole definitions of the cell and context, plus a native `main` that checks each result. |
| [incompatible-musttail.ll](incompatible-musttail.ll) | Intentionally invalid ordinary-CC caller/callee arity; the verifier must reject that reason. |

Expected observations are derived directly from the fixture:

| Observation | Expected value and failure exit bit |
| --- | --- |
| Direct call | `3 + (40 + (3 + 5)) = 51`; bit 1 |
| Recursive call | Eight inter-object recursive steps add one to context base 3, yielding 11; bit 2 |
| Tail transfers | 100,000 inter-object transfers preserve the context base, yielding 3; bit 4 |
| Shared writable cell | One update from 40 to 48, observed by both body units and support; bit 8 |
| Shared context count | Two direct-body visits plus 100,000 tail transfers, yielding 100,002; bit 16 |

The successful native observation is exit **0** with empty stdout/stderr. A
nonzero exit is a bitset of failed conditions, not a new guest failure code.
Signals, timeouts and unexpected output are failures. The two body units also
compare their incoming context pointer with the support-owned external symbol.

### Execution and retention

On **native macOS ARM64**, use the LLVM 23.1.5 toolchain selected by the
[repository build instructions](../../building.md) and the existing
[`tools/go.mod`](../../../tools/go.mod) pin, **go1.27.4**. Per accepted
[D-P4/Q9](../../guest-memory-architecture.md#tooling), new orchestration lives in
[`tools/compilation-units`](../../../tools/compilation-units/README.md), uses the
standard library and shared `internal/research` file-identity helper, and stays
outside default builds and CI. Use a fresh output path:

```sh
go -C tools/compilation-units run . -root ../.. \
  -llvm-bin "$($LLVM_CONFIG --bindir)" \
  -sdk macosx \
  -out build/tmp/compilation-units-native
```

The driver performs only the following small, serial experiment at **each**
optimization level:

1. Verify each module independently. At O2, run the current
   `opt -passes=default<O2> -verify-each` pipeline for each module; at O0 retain
   the original verified IR.
2. Generate three ARM64 Mach-O objects with `llc -O0` or `llc -O2`, preserving
   the current PIC setting. Generate body assembly and inspect both tail
   branches. There is no bitcode merging or LTO.
3. Link all objects through `xcrun clang++`, validate the executable's ARM64
   Mach-O header and execute it. Each command has a 20-second cutoff, which is
   an experimental guard, not a performance threshold.
4. Omit `unit-b.o` and require an unresolved-symbol diagnostic naming
   `build1_direct_b`. Link a copied second support object and require a
   duplicate-symbol diagnostic naming `build1_image_cell`.

The verifier then processes the incompatible `musttail` module and must report
the mismatched parameter contract. An arbitrary nonzero exit or a crash does
not count as the intended rejection. The matching diagnostic check is confined
to this pinned research toolchain; it is not a production diagnostic parser.

Each attempt owns a new output directory and copies its input bytes into that
directory before LLVM reads them. The driver records exact argv,
working directory, raw stdout/stderr, return status, source hashes, tool binary
hashes and versions, target configuration, Xcode/SDK identities, assembly,
objects and executable hashes. It retains intermediate and failed outputs.
The report is updated between commands, so interruption leaves an incomplete
receipt. Never reinterpret a partial directory or `incomplete`, `blocked` or
`failed` receipt as success. Tool downloads are outside this driver.

Once the pinned Go driver can run, absent native preconditions produce a blocked
receipt and exit 2. In this environment the canonical invocation cannot reach
that branch: the Go module's minimum version check rejects the available 1.26.5
toolchain first. The exact attempted `test`, `vet` and `run` argv, selected
`GOTOOLCHAIN=local`, source/tool hashes, exit 1 and raw module-version diagnostics
are retained in the [reviewed Go preflight](evidence/go-preflight-reviewed/receipt.json). No
toolchain download, module pin change or older-toolchain test substitution was
made. Go 1.26.5's `gofmt` was used only to format and parse the Go source; it does
not establish compilation or passing tests under go1.27.4.

The prepared offline controls use the same pinned module:

```sh
go -C tools/compilation-units test .
go -C tools/compilation-units vet .
```

They are **not run** under the required toolchain. They check exact retained
output and reject false passes caused by unrelated
errors, success accompanied by an expected error string, or a signal accompanied
by that string, and verify that missing LLVM tools cannot become negative-test
success. One additional descendant control keeps inherited output pipes open
after a matching nonzero root exit; the driver must retain it as failed
infrastructure. They do not mock a successful LLVM/macOS run. No workflow,
ordinary CI allocation, reference-capture check or production compiler path is
changed by this preparation.

### Historical preflight preserved

An initial Python draft was invoked before the accepted Go orchestration rule
was located. Its [original receipt](evidence/python-preflight/receipt.json) and
raw observations are retained unchanged: **blocked, exit 2**, O0/O2 `not_run`.
Its exact producer bytes are archived as
[`producer-source.py.txt`](evidence/python-preflight/producer-source.py.txt),
matching the receipt's historical `run.py` digest; the four unchanged `.ll`
inputs remain here. The draft's executable entry and controls were removed
when the canonical implementation moved into the existing Go module. This is
historical source evidence, not a second supported orchestration path. No
successful native result was discarded or reclassified. The earlier draft's
local Python checks do not qualify the replacement Go implementation.

The [initial Go preflight](evidence/go-preflight/receipt.json) likewise remains
unchanged after review. Its [source archive](evidence/go-preflight/source-archive.json)
retains the exact changed Go inputs; the
[reviewed preflight](evidence/go-preflight-reviewed/receipt.json) binds the current
inputs. Both stop at the unavailable pinned toolchain, before any test or driver
execution.

### Capture limitations retained for native qualification

The driver requires a normal `exec.ExitError` for an expected nonzero command
result. It also probes the process group after root completion. Any remaining
group, including terminal members not yet drained, or an uninspectable group is
an infrastructure failure regardless of the diagnostic. A bounded stop request
and its result are retained; sending that signal does not establish completed
drainage. This deliberately conservative check does not implement a process
census, identify descendants that leave their process group, provide descendant
resource accounting or qualify successful cleanup. Native capture must retain
any toolchain behavior that violates the same-group assumption as an unresolved
infrastructure limitation.

Tool identities are observations from `xcrun --find clang++` and `--find ld`.
The link command subsequently resolves through `xcrun`, matching the current
production profile. The prepared driver does not yet bind the selected linker
to an actual verbose link invocation or detect a tool/SDK selection changing
between discovery and linking. A future native capture must retain and review
that actual selection before treating these discovery identities as proof of
the executed compiler/linker binaries. The local blocked preflight makes no
claim that either executable ran.

## Explicit qualification obligations

| ID | Question and current status | Closure evidence and owner |
| --- | --- | --- |
| BUILD1-NATIVE-1 | Direct calls across separate LLVM modules/ARM64 Mach-O objects: **not run**. | Complete native O0 and O2 receipts, required object identities and actual successful execution; BUILD.2 ABI/shared-support precursor. |
| BUILD1-NATIVE-2 | Ordinary recursion across object boundaries: **not run**. | Same capture, mutual references and observed recursive result. Forge recursion restrictions remain separately enforced. |
| BUILD1-NATIVE-3 | Cross-module `musttail`: **not run**. | Independent module verification, both ARM64 branch observations, execution, and arity-negative rejection. Exact Forge signature/frame qualification remains BUILD.2 work. |
| BUILD1-NATIVE-4 | One writable state owner referenced by both units: **not run**. | Observed cell/context updates and duplicate-support link rejection; this proves only one native fixture instance, not Forge process-occurrence ownership or MEM visibility. |
| BUILD1-NATIVE-5 | External context declarations: **not run**. | Shared pointer identity and field observations in both units. Forge layout fingerprints and incompatible-layout manifest controls are still required. |
| BUILD1-NATIVE-6 | Required symbol rejection: **not run**. | Retained missing-unit diagnostic with the intended symbol and successful positive link from the same inputs/toolchain. This does not validate the production assembly manifest. |
| BUILD1-NATIVE-7 | O0/O2 behavior: **not run**. | Distinct complete captures for each configuration, preserving intermediate artifacts; a pass at one level does not qualify the other. |
| BUILD1-INTEGRATION-1 | Independent owners, native calls and one support object integrated into Forge: **not implemented**. | Actual translated fixtures under one-unit and multi-unit plans, ownership/lifetime tests and the BUILD.2 matrix. |
| BUILD1-INTEGRATION-2 | Full guest-visible correctness across boundaries: **not qualified**. | Independent reference comparisons using the accepted CPU qualification contract, guest stack/register/flag/fault/callback observations, and current recovery admission. |

Relevant uncertainty therefore remains visible without holding BUILD.1's
architectural proposals out as an implemented compiler. Native capture may
invalidate this fixture or expose a toolchain limitation; retain that failure
and revise the recommendation before admitting the corresponding BUILD.2 path.
Production ThinLTO, cross-unit importing, caching and their resource experiments
remain BUILD.5 work. No memory or runtime overhead measurement is claimed here.

[context]: https://llvm.org/docs/ProgrammersManual.html#achieving-isolation-with-llvmcontext
[call]: https://llvm.org/docs/LangRef.html#call-instruction
[llc]: https://llvm.org/docs/CommandGuide/llc.html
[llvm-link]: https://llvm.org/docs/CommandGuide/llvm-link.html
[thinlto]: https://clang.llvm.org/docs/ThinLTO.html
