# REC.1 — Rejected shared-tail specimen

## Selection and provenance

The selected specimen is an **existing controlled Forge regression**, not a
commercial or other real-world executable. CPU.0 identifies function/evidence
recovery as REC work but does not provide an independently acquired, pinned
real-world binary with a reproducible recovery failure. The existing
`test_inferred_leaf_boundaries_and_effects` negative case supplies a smaller,
fully redistributable example of the precise ownership limitation.
[CPU.0 recovery findings](../guest-cpu-architecture.md#44-control-flow-code-recovery-and-executable-admission),
[original integration test](../../../tests/integration/test_functions.py),
[leaf fixture source](../../../tests/differential/fixtures/functions/call_leaves.S)

**Production source baseline:**
`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`.
The original `leaves.exe` is assembled from the exact recipe in
`tests/fixtures/generate.py`: its `entry: retq` stub, the existing
`call_leaves.S` source, and the existing executable `.probe` section. There are
no runtime imports or third-party code in this specimen. The research driver
applies the same caller and shared-tail byte edits as the integration test.
It also constructs two disjoint-tail controls, differing only in the second
leaf's bytes. The generated full PE images are frozen under
[specimens/inputs](specimens/inputs/); the final producer regenerates them and
requires byte-for-byte SHA-256 agreement with these immutable inputs.

| Input | SHA-256 | Purpose |
| --- | --- | --- |
| `leaves.exe` | `ff8aa73b7f12b400d70df91bca817f00739d1ec7728ce4f733d8e907b8e950fb` | Existing unedited fixture recipe |
| `shared-forward.exe` | `d6916c8c5bf9e138390ceb6bf77a7f8e73bf3dd15c9a204168244ee37a78666b` | Existing rejection; calls `0x4000`, then `0x4004` |
| `shared-reverse.exe` | `2bd6c93beb433fccf33867b693e466b71981abb6ed7a772b4e9988eac32cf1c1` | Same rejected shared tail with reversed call order |
| `disjoint-forward.exe` | `3261bce83d545a66390be485ef7f54d303f4fa8ba5c3da06f0ef402112521d01` | Same caller, two disjoint leaves |
| `disjoint-reverse.exe` | `2afc2d84fb8c8402b94d2b3ac7cf276b91432954036206cf38993cef52f82018` | Disjoint control with reversed call order |

The `.exe` files are research inputs. No Windows execution or translated native
execution is performed by this package.

## Exact recovery problem

The PE preferred base is `0x140000000`. The existing unwind-backed caller
`call_leaves` starts at RVA `0x1001`. Its rewritten body establishes incoming
RAX, creates the existing 40-byte guest stack frame, calls both roots, restores
the frame, and returns. The caller's two rel32 call instructions begin at
`0x1007` and `0x100c`.

The independently selected executable subspan is `.probe`, RVA `0x4000`, file
offset `0xa00`, length 9. Its exact bytes are `eb06cccceb02ccccc3`.
[Checked PE/subspan binding](specimens/inputs/region-binding.json)

| RVA | Bytes | Known control flow |
| --- | --- | --- |
| `0x4000` | `eb 06` | Direct jump to `0x4008` |
| `0x4002`–`0x4003` | `cc cc` | Unvisited gap bytes; not required code |
| `0x4004` | `eb 02` | Direct jump to `0x4008` |
| `0x4006`–`0x4007` | `cc cc` | Unvisited gap bytes; not required code |
| `0x4008` | `c3` | One shared RET instruction |

Both entries and the shared RET have ordinary, non-overlapping instruction
boundaries. The same byte `c3` has the same decoded meaning on both incoming
paths. This is **shared instruction ownership between two recovered function
views**, not two conflicting interpretations of overlapping byte sequences.
LLVM's independent disassembly of the retained full PE confirms both branch
destinations and the RET boundary. Its linear display also renders the gap
bytes as INT3; that does not establish their reachability or admission.

## Production observation and causal explanation

The isolated [research driver](specimens/recover.cpp) calls the unchanged
production `ParsedImage`, `AnalyzedImage` and `RecoveredFunctionGroup` APIs. It
does not reproduce the rejection with a handwritten model. Each candidate's
recovery uses `ParsePolicy::FunctionAnalysis`, matching the CLI's shared analysis
input. The original fixture's metadata-selection pass uses `Inspection`, because
that policy retains exports needed to select `call_leaves`; the existing
integration test likewise obtains its export through an inspection report.
It is a direct library probe, not execution of the full CLI command. It selects the
caller by the PE export table and the `.probe` region by the parsed section
table. Edits use offsets and bytes from the **same `ParsedImage` snapshot**;
the driver does not reopen the path after mapping it.

For `shared-forward.exe`, the expected and observed diagnostic is:

```text
LIFT_UNSUPPORTED_CONTROL_FLOW
0x100c: CALL64pcrel32 [e8f32f0000]: cannot recover leaf at 0x4004:
0x4008: RET64 [c3]: candidate overlaps decoded function 0x4000 called at 0x1007
```

Reversing call order keeps the same rejected shared instruction and target;
the diagnostic correctly changes the source CALL and incoming provenance.
Both disjoint variants recover 3 functions, 4 blocks and 9 instructions across
the caller and two leaves, with 1 intraprocedural CFG edge. Those counts describe the whole recovered group,
not only the 9-byte experimental subspan.

The rejection occurs in `LeafRecovery::decode`, after the first inferred leaf
has populated `BlockIndex`. The second leaf's RET extent overlaps the first
leaf's recorded block extent, so production refuses to publish the second
function. `LeafRecovery::recover` anchors the resulting failure to the source
CALL. There is no unsupported instruction, unresolved indirect target,
missing Windows API, runtime provider, or loader failure in this causal path.
[Production overlap check](../../../compiler/src/lift/leaf_recovery.cpp),
[existing expected rejection](../../../tests/integration/test_functions.py)

This is an intentional conservative restriction of the current model. The
experiment does not label production rejection incorrect. Removing it without
reworking per-function effects, incoming state, return provenance and emission
would be unsafe. The observed limitation is that a valid shared machine-code
structure cannot be represented by the current exclusive leaf ownership rule.

## Pilot bridge

Pilot fixture **S01** uses the same full-image SHA-256, actual RVA `0x4000`, exact
9-byte subspan and entries `0x4000`/`0x4004`. Its fixture runner reads the frozen
PE and checks the mapping and bytes. The expected structure is established by
the existing source test and direct rel8 arithmetic: three instructions and
three blocks; two jumps reach the same RET. The pilot must preserve both entry
origins and store the RET once.

The pilot's structural success does not imply production translation eligibility.
It does not analyze the original caller's register/flag state or guest frame,
emit LLVM IR, validate a generated return path, or execute guest instructions.
Those missing obligations remain explicit. The projection is useful precisely
because it changes the recovery representation while holding the original
rejected instruction bytes and entry provenance fixed.

## Reproduction and evidence contract

REC.1a adds an [independent structured observation contract](specimens/expected-observations.json)
and one Go validator shared by fresh capture and retained-output verification.
The [validation derivation and replay instructions](specimens/production-validation.md)
explain the exposed CALL context, nested RET context, independent count derivation
and fields unavailable in the retained diagnostic schema. Original receipts and
native producer sources remain unchanged. Stronger validation is recorded as a
new event rather than attributed to the original producer.

### Retained-observation validation

The REC.1a verification path builds only a source-bound Go validator. It verifies
the existing native output against the independent contract and records a fresh
event without building or executing the native probe:

```sh
GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off go run \
  docs/research/block-recovery/specimens/reproduce.go \
  docs/research/block-recovery/specimens/observations.go \
  docs/research/block-recovery/specimens/verify_observations.go \
  -root . \
  -verify-observations docs/research/block-recovery/specimens/evidence-linux-qualified \
  -verification-out build/tmp/rec1-production-observations-verification.json
```

Use a new output path. The validator checks the historical producer and baseline
Git objects, so import the unchanged original producer bundle first if those
objects are absent. This qualifies validation of the retained execution at
`9860bc2bac5a7536ffa863abd8b00b4685ccf24b`; it does not qualify the production
compiler after current-main integration.

### Pinned native capture recipe

The native recipe below describes the original baseline. Its guard rejects
production sources that differ from that baseline, including the integrated
current-main tree. REC.1a uses retained-observation validation; a new native
execution is unnecessary for this correction. The original recipe and producer
remain recoverable at `d82e9b4ee58310348c8a45172f9d40174c8fc782`.
Run the historical one-file invocation below from a checkout of that producer.

Use **Go 1.27.4**, the exact **LLVM 23.1.5** distribution identified by the
retained tool hashes, and a Linux x86-64 host with the LLVM distribution's
system link dependencies. Run from a committed producer tree. The tool rejects
uncommitted producer/input edits and production changes relative to the pinned
baseline. It captures the actual producer commit, production baseline, all
compiled source/header identities, compiler/LLVM identities, complete command
arguments, exit codes, duration and exact stdout/stderr in one receipt.

```sh
export GOTOOLCHAIN=local
export GOPROXY=off
export GOSUMDB=off
go run docs/research/block-recovery/specimens/reproduce.go \
  -root "$PWD" \
  -llvm-bin /absolute/path/to/llvm-23.1.5/bin \
  -out "$PWD/build/tmp/rec1-production-capture"
```

The selected Linux environment has the libxml2 runtime but no development
linker-name symlink. Its exact retained command adds:

```sh
-xml-library /usr/lib/x86_64-linux-gnu/libxml2.so.2
```

This explicitly supplies the same dependency requested by `llvm-config`; it
does not drop a library or weaken a build check. The producer records that
library's digest. Use a new output directory for every capture. Intermediate
object files and the rebuildable probe executable live in a fresh directory
under `build/tmp` and are not checked in.

The experiment deliberately compiles the `forge_core` source inventory from
`compiler/CMakeLists.txt` directly with LLVM's flags, C++20, exceptions enabled,
`-O0 -g0`, and the existing source/include directories. This is an **isolated
research harness build**, not a claim that the ordinary macOS preset or runtime
is qualified on Linux. It avoids changing production CMake, dependency locks,
host assignments or CI allocation. The probe's purpose is exercising actual
recovery policy before native code generation, where the APIs have no Darwin
execution dependency.

The current REC.1a native entry point compiles `reproduce.go`, `observations.go`
and `verify_observations.go` together. It applies the shared structured validator
to all four serialized outcomes after the C++ driver exits, checking exact
rejections, disjoint counts, required fields, case coverage and regenerated
PE/source digests. Its baseline guard remains in force. REC.1a exercised this
validator through retained-output verification, without a fresh native capture.
The original capture retains raw `production-recovery.stdout` and independent
LLVM disassembly for review.

**Accepted capture:** producer
`d82e9b4ee58310348c8a45172f9d40174c8fc782`,
[receipt](specimens/evidence-linux-qualified/receipt.json),
SHA-256 `752306ca51cbcb28c161e2d06e37b2099a3e8cd55b91b519cf674d3ccf9a9909`.
All 42 commands completed successfully; all 79 recorded source identities match
the producer's Git objects. Its original observer checked the serialized rejection
messages and case statuses; the stronger field/count validation belongs to the
separate REC.1a event. The [aggregate ledger](README.md) records the single-sample
durations and separates this capture from failed/development history.

## Development history and limitations

[Development attempt summary](specimens/development-attempts.json) refers to a
hashed archive of the exact original development records. The initial build
stopped at the absent libxml2 linker name. Another development run caught an
observer ownership defect: LLVM JSON borrowed `error.what()` storage beyond
the exception lifetime. The first serialized rejection became corrupt even
though the in-process predicate had seen the expected message. That receipt's
original passed status is explicitly **not accepted**. The corrected driver
owns the diagnostic string and the Go producer validates serialized output.
Old unstaged producer sources were not archived, so those digests do not claim
to make the earlier producer reconstructible. Only the final committed-source
capture supplies accepted experimental evidence.

The first committed producer (`3cc14d0178d79b58b12e62d47bca02a5c0b1c0bd`)
then exposed a separate observer setup mistake: using `FunctionAnalysis` for
the original metadata-selection pass omitted its exports, so the driver stopped
before recovering any candidate. Its failed
[receipt](specimens/evidence-linux-final/receipt.json) remains unchanged.
The correction keeps inspection for selecting the fixture and function analysis
for actual candidate recovery; it changes no production parser policy.

The timer measures parsing, function analysis and group recovery together. A
single tiny specimen cannot establish performance, large-image scalability or
production speedup; the rejected path does not finish the same work as the
successful control. No retained peak-RSS measurement is claimed for this
production probe. The pilot's separate allocation measurements therefore must
not be compared as a production memory ratio.

The specimen proves a concrete representation/admission limit at the recorded
production baseline. It does not establish frequency in real games, arbitrary
function discovery, safe general indirect control flow, callback/exception
entry eligibility, translated semantic equivalence or native runtime behavior.
Those remain explicit REC.2/CPU/EXEC follow-up obligations.

## Memory and resource safety

The parsed image owns the source snapshot; section views and byte offsets borrow
that image until fixture construction finishes. Each candidate is written and
closed before its independent production image is parsed. Each recovered group
is destroyed before its analyzed image. The failure record owns its text,
opcode and byte strings after exception destruction. Checked replacements reject
out-of-bounds edits and rel32 arithmetic outside the signed displacement range.
The driver checks output stream failures. The Go producer invokes bounded,
fixed fixture/compiler commands and preserves every failed command's output;
the user selects a fresh output directory. There is no guest execution, JIT,
host resource export or production lifetime change. Sanitizer qualification of
the driver is not claimed by the ordinary O0 capture.
