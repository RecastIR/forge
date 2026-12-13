# BUILD.1: LLVM mechanism feasibility and retained obligations

**BUILD.1-V remains incomplete.** [BUILD.1-V.1 and BUILD.1-V.1a](retirement-f1/README.md)
are accepted for process ownership, retirement and terminal evidence.
Local macOS ARM64 retirement controls passed. The source-bound preflight
deliberately left LLVM unselected.
The original [queued observation](evidence/build1v/native-attempt-1.json)
and [later cancellation record](retirement/attempt-1-completed.json) describe
the same attempt. The job never received a runner. Native O0/O2 qualification
still requires a separately authorized campaign and complete offline replay.

[BUILD.1-V.2](integration/README.md) records the tooling candidate integration,
its separate producer identity and the remaining qualification work.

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

Use **go1.27.4** and **LLVM 23.1.5** on **native macOS ARM64**. The runner uses
only the existing Go module and standard library, with shared file hashing from
`internal/research`. It is outside default builds and required production gates.
The narrowly selected
[qualification workflow](../../../.github/workflows/compilation-units-native.yml)
uses the existing native LLVM and host provisioning conventions, a 20-minute
job limit, separate test/vet/build/native/replay stages and attempt-specific
artifacts. It does not run the BUILD.0 scalability matrix.

Start from a clean committed producer checkout. Build into a fresh directory:

```sh
export GOTOOLCHAIN=local
export GOPROXY=off
export GOSUMDB=off
go -C tools/compilation-units test .
go -C tools/compilation-units vet .
go -C tools/compilation-units run . -root ../.. \
  -prepare-build build/tmp/compilation-units-producer
build/tmp/compilation-units-producer/runner -root "$PWD" \
  -build-manifest "$PWD/build/tmp/compilation-units-producer/build.json" \
  -llvm-bin "$($LLVM_CONFIG --bindir)" -sdk macosx \
  -out build/tmp/compilation-units-native
build/tmp/compilation-units-producer/runner -root "$PWD" \
  -verify build/tmp/compilation-units-native
```

`-prepare-build` snapshots all runner/dependency/test source, the module file and
reviewed LLVM fixtures **before** compilation. It compiles from those copies,
embeds their aggregate digest and producing revision/tree, and retains build
argv, process outcome, raw streams and executable identity. Execution requires
the same embedded identity and executable bytes. Copying new source after an
old build cannot authorize it. The trusted checkout used for replay must contain
the recorded producer commit and matching producer source; hashes inside an
untrusted capture are not a source of authority.

The complete experiment inventory exists before any tool-dependent execution:
`preconditions`, O0/O2 `positive`, `missing-unit`, `duplicate-support`, and the
configuration-independent `incompatible-musttail`. Each row is `not_run`,
`blocked`, `running`, `passed`, `failed` or `interrupted`. Both configurations
remain present after fail-fast exits. A pending O2 row cannot be qualified by an
O0 pass. An interrupted command keeps its partial raw files and unfinished
receipt; it cannot become a complete result.

For each optimization level, the runner:

1. Verifies the three LLVM modules independently. At O2 it preserves the
   separate `opt -passes=default<O2> -verify-each` bitcode outputs.
2. Generates three independent PIC ARM64 Mach-O objects. It inspects the actual
   `unit-a.o` and `unit-b.o` with pinned `llvm-objdump`, and independently decodes
   their symbol tables, function extents, instruction words and external
   `ARM64_RELOC_BRANCH26` records. A `B` inside the intended tail function must
   refer to the other unit's undefined tail symbol; `BL`, a branch in another
   function, or a missing/contradictory relocation is rejected. Separate textual
   assembly is no longer the authoritative observation.
3. Links the exact inspected objects using the resolved native compiler driver
   with an explicit selected linker and SDK. The actual `clang -v` invocation
   must establish linker path, object inventory, output, architecture, SDK and
   deployment target. Tool identities are rechecked around use. The final
   executable's resolved tail branches are inspected before executing its exact
   retained bytes. Each native command has a 20-second bound.
4. Requires exit 0 and empty stdout/stderr for the unchanged bitset observer,
   establishing all five expected values above. Only then does it omit unit B
   for the required-symbol rejection and add identical copied support bytes for
   the duplicate-symbol rejection.

The incompatible-signature input must produce the expected verifier rejection
following successful positive inputs. A launch error, crash, timeout, leftover
process group, incomplete cleanup, unrelated diagnostic or successful exit
cannot count as an intended negative result.

Every stage binds exact input/output path, length and SHA-256. Optimized bitcode,
objects, inspection inputs, linker operands and executed image identities form
one checked chain. Atomic receipt updates and immediate file-backed stdout and
stderr retain incomplete execution without relying on in-memory buffers.

The offline verifier reconstructs experiment completion, raw outcomes, required
commands, source/tool versions, byte identities, object and linked-image
observations, actual link selection and positive/negative results. It does not
trust a producer's final `passed` field. Exit **0** means native qualification;
exit **2** means a valid but unqualified capture; exit **1** means invalid
evidence or a verifier error. Historical blocked captures remain unqualified.
Synthetic parser/receipt controls test false-pass rejection; they do not create
native qualification evidence.

### BUILD.1-V validation

Current execution status and exact retained attempts are recorded in
[validation.md](validation.md). BUILD1-NATIVE-1 through BUILD1-NATIVE-7 must all
be independently qualified before BUILD.1-V is complete. The two integration
obligations remain downstream even when the native mechanisms pass.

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
[reviewed preflight](evidence/go-preflight-reviewed/receipt.json) binds its historical
inputs. Both stop at the unavailable pinned toolchain, before any test or driver
execution.

### Capture limitations retained for native qualification

The [command owner](retirement/README.md) reserves the leader through
destructive cleanup and pre-reap settlement. The [v5 verifier](retirement-f1/README.md#corrected-contract)
binds the first terminal observation through intermediate settlement and
the final reap. It requires non-destructive confirmation of absence and
a matching v3 producer manifest for qualification.
The process-group observer conservatively fails on a remaining or uninspectable
group. Sending a stop signal is not proof of completed drainage. It does not
provide a process census, detect descendants that deliberately leave their
group, or measure descendant resources. No broader cleanup assurance is claimed.

The source-bound build, immutable fixture contract and actual link invocation
close the prior source-copy and `xcrun --find` limitations. Offline replay checks
internal consistency against a trusted producer checkout and the actual retained
object/executable bytes. It does not cryptographically attest execution or
protect against a compromised capture host replacing all observations. Hosted
run/job/artifact identities must be retained alongside any accepted capture.
There is no guest semantic or production ABI claim.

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
