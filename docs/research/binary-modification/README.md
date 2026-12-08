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
the bounded observations from the retained files. The original subsequent
`go test -count=1 -v .` run passed **7 top-level tests and 11 retained-evidence
mutation subtests**, with no skipped tests; `go vet .` completed with exit 0.
Those original checks did not independently bind the native specimen, completely
validate configuration/inventory, or separate historical integrity from current
source equality. PATCH.0a corrects those limits without changing the capture.
See the separate [strengthened validation record](../binary-modification-replay-validation.md).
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

## Historical producer and replay authority

The current replay contract is **`PATCH.0a/historical-v1`** in
[historical_verification.go](historical_verification.go). It independently selects:

| Role | Exact revision |
| --- | --- |
| Research baseline | `800a1d745473c676c4ab978b728bf84ac67e60b2` |
| Original producer | `b6b73f563a9b8921a256526b09217b259a3f64ba` |
| Reviewed capture | `b95fd0b1277b5ac79233b6fa5bedec29e55f7d84` |

The receipt cannot select another producer, including a descendant with identical
source files. The original `contract.json` and all seven archived producer inputs
are checked against objects at the selected producer. The capture receipt and
native executable are independently read from the selected reviewed revision.
The receipt's original raw identity and every artifact identity remain required;
reformatting or rehashing the receipt does not authorize another capture.

[historical_history.py](historical_history.py) uses the shared
[`evidence_revisions.History`](../evidence_revisions.py) and `compare` mechanisms.
It distinguishes missing commit/tree/blob objects from contradictions in available
objects, verifies baseline ancestry, disables lazy fetching and Git replacement
objects, and never substitutes working-tree files for missing historical source.
The reviewed capture has its own Git ancestry; the original producer is also
retained through its unchanged bundle. Both authorities must be available.

The [frozen v1 fixture](historical_v1_fixture.go) and
[v1 models](historical_v1_models.go) preserve the selected producer's bounded
E1–E6 semantics. The [observation checks](verify.go) retain exact PE differences,
target requests and outcomes, native state/memory assertions, coherence decisions,
and transactional composition/invalidation traces. They do not call mutable
current producer model helpers. The original observation schema is unchanged.
This is a stronger current validator with versioned historical semantics, not an
invocation of the vulnerable original verifier.

Historical integrity and current applicability are separate results. A committed
comparison target is selected with `-applicability` and assessed through the
shared history policy. A second, explicitly labeled working-tree comparison covers
the seven original producer inputs. Either comparison can report `unchanged`,
`changed` or `unknown`; it never invalidates otherwise consistent historical
observations. These comparisons establish source identity only, not current
execution qualification or semantic equivalence. The current verifier's own
source digests and revision are recorded separately in subsequent validation.

## Native artifact and configuration binding

The retained native specimen is independently pinned to Git blob
`f34f628637be8d7ba754588b1d5b8c5884e1316e`, size **16,128 bytes**, SHA-256
`ab66e96ded1992d46392958cfaaf172b3132f7c4fc28a9d813a1060bcfe6c7e1`.
[The bounded inspector](native_artifact.go) checks ELF64, little endian,
`EM_X86_64`, `ET_DYN`, current ELF versions, header bounds, all 14 program headers,
loadable file/memory extents and permissions, interpreter, and executable `.text`
entry mapping before the final fixed digest check. Entry `0x10c0` maps uniquely
to file offset `0x10c0` in the RX load segment. The four load segments are:

| File offset | Virtual address | File bytes | Memory bytes | Permissions |
| --- | --- | --- | --- | --- |
| `0` | `0` | `0x628` | `0x628` | R |
| `0x1000` | `0x1000` | `0x2a9` | `0x2a9` | RX |
| `0x2000` | `0x2000` | `0x2c4` | `0x2c4` | R |
| `0x2dd0` | `0x3dd0` | `0x248` | `0x250` | RW |

The historical C source, GCC identity and flags, build input/output arguments,
retained native bytes, execution command and exact raw observations form one
checked recorded chain. A substituted executable cannot become authoritative by
changing both mutable receipt identities. Historical identity, ELF inspection,
recorded relationships and the independent changed-behavior oracle are distinct
checks. They establish neither reproducible native compilation, C/machine-code
equivalence nor cryptographic execution attestation. Modeled RBX, flags and RSP
remain C fields; no physical-register or Forge ABI qualification is claimed.

[Configuration validation](historical_configuration.go) checks canonical SHA-256
hexadecimal digests and positive tool sizes; GCC version/build identity equality;
objdump version/original/derived identity equality; Go executable selection;
and the historical native execution identity. The exact applicable observations
are Linux x86_64, Go 1.27.4, GCC 14.2.0 and GNU binutils 2.44. A version mentioned
only on an unrelated line cannot satisfy the profile. Copyright/license text is
informational for version interpretation but remains covered by historical raw
artifact identity. The capture action, source, output directory and Go selection
must agree with all recorded commands. Old absolute paths are compared as data;
they do not need to exist during replay. Tool executable hashes do not cover
compiler subprocesses, libraries or the operating system.

The actual directory is enumerated independently against the historical contract:
**33 regular files** comprise the receipt, seven archived producer inputs, nine
artifacts and sixteen stdout/stderr records. Only the declared parent directories
are permitted. Missing records are incomplete; extras, nonregular files, unsafe
paths, duplicate JSON keys and symlink substitutions are invalid. Empty recorded
stdout/stderr files are valid zero-length artifacts; executable identities must
have positive size. This validates a static retained directory, not concurrent
hostile filesystem publication.

All eight commands must have completed with exit zero and their retained clean
stderr. Timeouts, failed launches, failed exits, interrupted retention and omitted
observations cannot support success. Semantic checks remain necessary after a
successful process exit. The five `unavailable-not-executed` lanes require their
exact original reasons and the six recorded absent prerequisites. Forge tools
were unavailable, the Windows reference environment was unavailable, and the
Linux x86_64 capture could not execute macOS ARM64 output. These records are not
an intentionally excluded supported profile, an attempted failed execution, or
a successful integration run. A new attempt needs its own profile and evidence.

## Reproduce the retained historical replay

Replay requires a suitable local Go toolchain, Git and Python 3 with its standard
library. The strengthened record was produced with Go 1.27.4. It needs neither
historical GCC/objdump installations nor the historical native environment and
never executes the retained executable. No download or fetch occurs in validation.

From this directory in a complete checkout of this PR, import the original
producer history. The reviewed capture and baseline must already be present.
If they are unavailable in a shallow checkout, obtain those exact objects before
starting offline replay; missing history returns **incomplete**.

```sh
git bundle verify producer.bundle
git fetch "$PWD/producer.bundle" refs/research/patch0-producer:refs/research/patch0-producer
```

The unchanged bundle's SHA-256 is
`80c551a0a1d3341b810f98cdf3ead56ca1fc9f5aea76e65ed0acde4475829f39`.
It retains producer `b6b73f563a9b8921a256526b09217b259a3f64ba` at
`refs/research/patch0-producer`, with baseline `800a1d745473c676c4ab978b728bf84ac67e60b2`
as prerequisite. It does not contain the later reviewed capture revision.

```sh
export GO111MODULE=off GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off
export GIT_NO_LAZY_FETCH=1 GIT_NO_REPLACE_OBJECTS=1
PATCH0_GO=/absolute/path/to/go/bin/go

"$PATCH0_GO" test -count=1 -v .
"$PATCH0_GO" vet .
"$PATCH0_GO" build -o /tmp/patch0-replay .
/tmp/patch0-replay verify -source "$PWD" -out evidence/linux-x86_64-v1 \
  -history "$(git rev-parse --show-toplevel)" -applicability HEAD \
  -report /tmp/patch0a-new-validation.json
```

Use a fresh report filename outside the historical capture; an existing record
is not overwritten. The built verifier exits **0 valid**, **1 invalid**, or
**2 incomplete**, with a diagnostic naming the contradictory or unavailable
subject. `go run . verify ...` is also convenient for a successful replay, but Go's
launcher itself does not preserve the child's numeric failure exit status.

To use an independent, fresh local Git history store, copy published history from
the checkout and import the same original producer bundle. These are local Git
transfers; verification itself performs no fetch:

```sh
PATCH0_CHECKOUT=$(git rev-parse --show-toplevel)
PATCH0_HISTORY=/absolute/path/to/new/patch0-history.git
git init --bare "$PATCH0_HISTORY"
git -C "$PATCH0_HISTORY" fetch --no-tags "$PATCH0_CHECKOUT" HEAD:refs/heads/current-review
git -C "$PATCH0_HISTORY" fetch "$PWD/producer.bundle" \
  refs/research/patch0-producer:refs/research/patch0-producer
git -C "$PATCH0_HISTORY" symbolic-ref HEAD refs/heads/current-review
/tmp/patch0-replay verify -source "$PWD" -out /absolute/path/to/relocated-capture \
  -history "$PATCH0_HISTORY" -applicability HEAD
```

Copy the unchanged capture to the selected relocated directory before the last
command. A relocated verifier source directory must also include
`historical_history.py` and the adjacent shared `../evidence_revisions.py`.
The original capture command remains archived at its exact producer revision;
the current entry point is replay only and rejects `capture` before any execution.
A new execution would require a separately reviewed producer/replay profile.

The regression suite retains all seven original tests and eleven original
retained-evidence mutation subtests. Added controls cover ELF structure and
coordinated substitution, cross-command/configuration contradictions, complete
file inventory, blocked-lane promotion, missing Git objects, identical-source
alternate producers, archive substitutions, separate applicability, and complete
source/evidence/history relocation. A recompiled verifier with current producer
helpers replaced by panics still validates v1 evidence using its frozen semantics.
No test recaptures the experiment or executes a retained artifact.

## Qualification handoff

PATCH.1 should turn identity, applicability and failure-atomicity requirements
into reviewed contracts. PATCH.2 must run original/derived images through normal
Forge admission and independently observed execution. PATCH.3 needs the actual
guest ABI, continuation, resource, memory and callback contracts before replacing
a function. E3's matching C type is not evidence that those obligations are
satisfied. BUILD owns dependency closure and artifact invalidation; E5's
conservative list is a research recommendation only. CPU and application owners
retain their existing evidence authority and unchanged-reference expectations.
