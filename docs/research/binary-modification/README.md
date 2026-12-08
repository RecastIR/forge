# PATCH.0 — Bounded modification experiments

These experiments support the [binary modification and preservation report](../binary-modification-preservation.md).
They are **research mechanisms and explicit models**, outside production builds,
the CPU qualification catalogue and BUILD artifact admission. Their receipt is
an experiment record, not another authoritative qualification ledger.

The research baseline is `800a1d745473c676c4ab978b728bf84ac67e60b2`.
The capture identifies a later committed producer, archives its complete source
inputs, and checks that the producer descends from that baseline. All fixture
code is independently authored for this investigation. No commercial binary,
game asset or upstream implementation is included.

## Retained result

[Linux x86_64 capture](evidence/linux-x86_64-v1/receipt.json), produced from
`b6b73f563a9b8921a256526b09217b259a3f64ba`, completed all eight declared tool
commands with exit status 0 and empty stderr. Independent replay reconstructed
the bounded observations from the retained files. The subsequent
`go test -count=1 -v .` run passed **7 top-level tests and 11 retained-evidence
mutation subtests**, with no skipped tests; `go vet .` completed with exit 0.
These are research validations; the five explicitly unavailable integration and
reference lanes were not executed or promoted to supported results.

| Retained observation | Result |
| --- | --- |
| E1 original/derived identity | Original SHA-256 `126be043ed2e5ebd937f79550656c394fa7808879b48c34f775ef9bd493aceba`; derived SHA-256 `26e5f6c53298494b6ce9b219a94b682fd15742173d7ac64a7940133e12a0e061`. Exactly one changed byte at file offset 513. Both failed applicability controls returned no derived image and preserved the original input. |
| E2 target cases | 8 retained cases: exact RVA and explicitly rebound RVA resolve; the other 6 reject for their specific identity, cardinality, boundary, bytes or address reason. |
| E3 host C explicit-state mechanism | Argument 7: original result/memory 9; replacement result/memory 12; replacement preserves modeled RBX/flags/RSP and the memory guard. Wrong arity records `invoked=0`, result 0 and unchanged memory. |
| E4 coherence model | 5 retained traces: unchanged and data-only updates admit 40; code write is denied before publication; unchecked negative model exposes guest expectation 42 versus compiled result 40; version-checked dispatch rejects the mismatch. |
| E5 composition model | 6 cases: 3 complete modeled commits and 3 rejected transactions. Rejected late stages retain the original publication despite prepared earlier candidates. |
| E6 changed-behavior observer | The deliberately defective replacement returns the intended 12 and writes 12, but modeled RBX changes from `1234605616436508552` to `1234605616436508553`; the full oracle rejects it. Original behavior remains separately expected to produce 9. |

[Raw model observations](evidence/linux-x86_64-v1/observations.json),
[raw native observations](evidence/linux-x86_64-v1/native-execute.stdout), and
[environment prerequisites](evidence/linux-x86_64-v1/prerequisites.json) are
retained alongside exact producer sources, PE artifacts and tool outputs.

## Evidence and limits

| Experiment | What actually runs | Observation and limit |
| --- | --- | --- |
| E1: static image transformation | A Go fixture constructor and `debug/pe` reader, plus GNU `objdump -x -d` against both retained PE files | The original contains `mov eax,40; ret`; one expected byte changes to produce `mov eax,42; ret`. Complete image SHA-256 identities, a transformation identity, all changed offsets, leaf unwind metadata, section permissions and instruction bytes are retained. The returned constants are instruction-level expectations, **not observed Windows/Forge execution**. |
| E2: target resolution | A deliberately bounded 32-byte fixture text search and explicit RVA/VA resolution | Eight cases cover exact, missing, ambiguous, interior-instruction, wrong-byte, wrong-version and rebased-image targets. The instruction starts are authored fixture annotations cross-checked at the main entry by objdump. They are not a production recovery or scanning API. |
| E3: function substitution | GCC builds and executes an original C host program with explicit guest-state fields and a selected implementation pointer | Original and replacement share guest entry `0x140001000`; argument 7 yields 9 and 12 respectively, and memory cell 0 follows the result. An arity mismatch rejects before invocation. The C struct is a model of guest state, **not Forge's context layout, a Windows calling convention or physical register capture**. |
| E4: executable coherence | A state model with independent guest bytes and a cached compiled constant | Mutated guest bytes imply 42 while the stale representation still yields 40. Immutable-code denial preserves original bytes; a version mismatch rejects dispatch. No executable memory is mutated, and no invalidation/recompilation implementation is added. |
| E5: composition and invalidation | In-memory fixed-byte transformations with staged candidates and all-or-nothing publication | Independent modifications compose. Overlap, missing prerequisites and a nonoverlapping write whose target signature was invalidated fail. A branch edit invalidates all modeled code dependencies; an external two-byte application asset affects only application scenario evidence. No real BUILD artifact or compiler proof is invalidated. |
| E6: changed-behavior qualification | A Go oracle reads the C program's raw JSON lines | The independent expectation is `argument + 5`, exact modeled state preservation, an exact memory effect and an untouched guard. The bad replacement returns the desired 12 and writes 12 but flips one bit of modeled RBX; the full oracle rejects it. Original behavior keeps its separate `argument + 2` expectation. |

The C mechanism uses actual host compilation and execution. It does not execute
the PE's instructions and does not replace a recovered Forge function. The PE
and C mechanism therefore establish different bounded facts; their results
must not be combined into a claim of end-to-end recompilation correctness.

The retained receipt must include all five unavailable lanes:

- Forge admission/lifting of the original image.
- Forge admission/lifting of the derived image.
- Windows reference execution.
- macOS ARM64 unmodified translated execution.
- macOS ARM64 modified translated execution.

The Linux capture records PATH probes for `forge`, `llvm-config`, `clang`,
`xcrun`, `wine` and `wine64`. None was available in this capture. `debug/pe` and
GNU objdump establish bounded file-format and disassembly observations only;
normal Forge validation, recovery, instruction admission and native execution
remain required before production use. There is no new hosted workflow or
macOS runner allocation.

## Exact synthetic image

| Region | RVA | File offset | Contents and permissions |
| --- | --- | --- | --- |
| Headers | 0 | 0 | PE32+, AMD64, preferred base `0x140000000`, console subsystem; deterministic zero timestamp; no imports or base relocations |
| `.text` | `0x1000` | `0x200` | RX, 32 virtual bytes, entry bytes `b8 28 00 00 00 c3`; separate branch fixture at `0x1010` |
| `.rdata` | `0x2000` | `0x400` | R, one runtime-function range `[0x1000,0x1006)` and version-1 leaf unwind metadata at RVA `0x2010` |
| `.data` | `0x3000` | `0x600` | RW, 16 virtual bytes, initial byte 1; used for data-only/wrong-version controls |

The original and derived PE files are exactly 2,048 bytes. The sole E1 edit is
file offset `0x201`, decimal 40 → 42. No size, instruction boundary, section,
import, relocation or unwind change is claimed by this experiment. The base
variation is a separate synthetic fixed-image variant: its preferred image
base changes, but **no Windows relocation application was executed**. Binding
the original digest rejects a different version before address matching; a
recipe intentionally admitting the new variant must bind its distinct digest.

The target-invalidated composition case is deliberately different from overlap:
the first edit changes the immediate at file offset `0x201`; the later edit
wants to change the return at `0x205`, but its applicability predicate still
requires the complete original six-byte function. Its write ranges do not
overlap, yet the later target predicate is false. This demonstrates a necessary
composition check, not a complete semantic conflict detector.

## Producer and evidence binding

[contract.json](contract.json) is the reviewed experiment inventory and the
small independent oracle configuration. The runner rejects source files that
are not identical to their recorded committed producer. It snapshots the seven
declared producer inputs before execution, records command arguments, tool
identities, stdout/stderr and exit statuses, and retains every generated PE plus
the actually executed original C executable. A new run requires a new output
directory; historical captures are never overwritten.

The [verifier](verify.go) reads actual retained bytes, independently recomputes
the original/derived difference, parses the PE, inspects the external objdump
observations, checks exact raw native fields, and replays the model traces. It
does not rely on process exit zero or an asserted `passed` summary. The complete
artifact, command, experiment-case and unavailable-lane inventories are checked
against the trusted producer contract. A changed digest inside an untrusted
receipt cannot authorize a changed producer: the archived source must also
match its recorded Git objects and the trusted replay checkout.

This follows the repository's [historical evidence rules](../evidence-revisions.md):
the baseline and producer are distinct, evidence is scoped, and blocked lanes
remain blocked. Source identity does not establish publisher trust, semantic
correctness of every implementation, a hermetic compiler environment or
cross-host reproducibility. Only Go 1.27.4, GCC 14.2.0 and GNU binutils 2.44 on
Linux x86_64 are covered by the current runner contract. Historical replay needs
the recorded producer commit available locally. The [producer Git bundle](producer.bundle)
retains its exact objects because API publication does not preserve locally
authored commit IDs. Import that history as shown below rather than substituting
new source. A current-source change requires a separate capture and reviewed
contract, not rewriting this capture's identities.

The bundle contains `b6b73f563a9b8921a256526b09217b259a3f64ba` at
`refs/research/patch0-producer`, with baseline
`800a1d745473c676c4ab978b728bf84ac67e60b2` as its prerequisite. Its SHA-256 is
`80c551a0a1d3341b810f98cdf3ead56ca1fc9f5aea76e65ed0acde4475829f39`.

## Reproduce

From this directory, import the retained producer history before tests or replay.
If the baseline is absent in a shallow checkout, first fetch that exact commit
from `origin`; do not replace it with current `main`.

```sh
git bundle verify producer.bundle
git fetch "$PWD/producer.bundle" refs/research/patch0-producer:refs/research/patch0-producer
```

Use the actual Go toolchain executable (the capture host's `/usr/bin/go` is an
unrelated program). No dependency download is needed:

```sh
export GO111MODULE=off
export GOTOOLCHAIN=local
export GOPROXY=off
export GOSUMDB=off
PATCH0_GO=/absolute/path/to/go1.27.4/bin/go

"$PATCH0_GO" test -v .
"$PATCH0_GO" vet .
"$PATCH0_GO" run . capture -out evidence/new-attempt -go "$PATCH0_GO"
"$PATCH0_GO" run . verify -out evidence/new-attempt
```

Capture requires all producer files committed at HEAD. A failed or interrupted
capture retains its partial receipt and outputs; it must not be reported as a
verified experiment. `verify` never executes a retained native binary or
downloads tools. It reads data and the named Git objects. The native C subprocess
is executed only by the explicit `capture` action.

To replay the retained capture and run mutation controls:

```sh
"$PATCH0_GO" run . verify -out evidence/linux-x86_64-v1
"$PATCH0_GO" test -v .
```

The final test exercises missing artifacts/commands/blocked lanes, a changed
producer, unrelated build operands, empty arguments, and contradictions whose
artifact hashes have been recomputed. It also tests exact observer sensitivity
to modeled register, flags, stack, memory-guard and identity regressions. Before
the first capture exists, that retained-evidence test reports a visible skip;
the completed investigation reruns it against retained evidence.

## Qualification handoff

PATCH.1 should turn identity, applicability and failure-atomicity requirements
into reviewed contracts. PATCH.2 must run original/derived images through normal
Forge admission and independently observed execution. PATCH.3 needs the actual
guest ABI, continuation, resource, memory and callback contracts before replacing
a function. E3's matching C type is not evidence that those obligations are
satisfied. BUILD owns dependency closure and artifact invalidation; E5's
conservative list is a research recommendation only. CPU and application owners
retain their existing evidence authority and unchanged-reference expectations.
