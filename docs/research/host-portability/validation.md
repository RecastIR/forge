# HOST.0 validation and review

## Scope

Source audit: `20b0d8d984ec8a35e253c034d59194d252bf93bb`.
Original E1 producer:
`1f2f0c7910e61b584a26c38791688e0b7ec7b20a`.
Validation date: December 8, 2026. Local execution environment: Linux x86-64,
kernel `6.18.64`, Python `3.12.16`. Native Windows and macOS execution were not
available in this local environment.

The [experiment README](experiments/README.md) and its retained receipts own the
actual LLVM commands, original producer/source identities, tool binary hashes,
raw observations and generated artifacts. This document reports repository
checks and review, not a competing execution or CPU qualification ledger.

The producer's exact Git commit/tree/blob objects are retained in
[producer.bundle](experiments/historical/producer.bundle), with the audited main
commit as prerequisite. Import that archive as described in the experiment
README before replay in a fresh checkout. The published review commit has its
own identity; publishing the review must not retag an earlier capture with new
commit metadata. The archive preserves the actual producer and observations.

## HOST.0a replay correction

HOST.0a starts from reviewed PR head
`362e7c090755fbf9d77b0ee37c19d17bd94326e2` and closes the relocation-target and
emitted-artifact binding gaps. It changes only research replay code, its
regression controls and documentation. The original producer, configuration,
receipt, generated IR/assembly/objects, producer bundle, original validation
transcripts and archived initial test source remain byte-for-byte unchanged.

The [new validation transcript](experiments/validation-host0a.json) uses the
existing local-validation record mechanism. It names the original producer and
capture digest separately from current verifier/test source identities and
records the commands, outcomes, reconstructed relationships and limitations.
The verifier/test source revision is
`578fe39` (the transcript records its full commit ID and all five source hashes).
The earlier [43-control record](experiments/validation.json) and
[26-control record](experiments/validation-initial.json) remain historical
records with their original source identities.

| Finding | Correction | Regression evidence | Boundary |
| --- | --- | --- | --- |
| F1: relocation targets and definition relationships lost | `object_relationships.py` independently reconstructs symbol indices, definitions, owning sections and values; relocation targets, addends, widths, reference classes and PC-relative behavior; native unwind references and the Mach-O SUBTRACTOR/UNSIGNED pair. `validate.py` compares the original observation projection, then checks the richer fixture contract. | Coordinated mutations substitute valid symbol/section targets, change symbol definitions/values/ownership/linkage, break relocation extents/attributes/pairs and alter initializers/unwind references. Artifact digests and exposed legacy summaries are reconciled where applicable. | Bounded decoder and exact historical fixture relationships; no disassembly or native machine-code equivalence claim. |
| F2: emitted IR and assembly insufficiently tied to the fixture | `emitted_artifacts.py` compares normalized emitted IR structure with the fixture read from original Git history, binds the exact historical layouts, and matches ordered native instructions/directives/labels/sections. | Both-target mutations change arithmetic, signatures, initializers, load/call/store/return relationships, coordinated layouts, stack/arguments/preservation/restoration/unwind and comment/declaration-only substitutions. Positive controls cover legitimate text/attribute normalization. | Static historical observations; no native link/execution, ABI, production LLVM, Forge integration or guest instruction qualification. |

The richer replay has its own versioned `forge.host0.historical-replay.v1`
result. The original `forge.host0.mechanism-capture.v1` schema is unchanged; its
receipt is never required to contain fields its producer did not emit. Only
successful cross-compilation rows receive richer replay observations. Failed
captures stay failures, and E2–E5 remain not run. Future producers cannot inherit
these exact offsets/instruction selections through the old producer contract.

The experiment guide contains the
[complete relationship scope](experiments/README.md#host0a-object-relationships),
[IR/assembly scope](experiments/README.md#host0a-emitted-ir-and-assembly) and
[cross-artifact verification boundaries](experiments/README.md#cross-artifact-consistency-and-verification-boundaries).
Independent reconstruction binds the common identities/initializers/references;
register/stack behavior remains evidence from textual assembly. Matching those
facts does not establish equivalence between machine code and IR.

### HOST.0a checks and hosted status

The exact local commands and results are retained in the new transcript. The
historical replay uses a separate bare history store populated with the audited
baseline and unchanged producer bundle, with no object alternates. The producer
is shown absent before bundle import and available afterward. It uses Python
and Git only; no LLVM library or original capture path is needed.

The source checks reconfirm all **92** source-audit blob/SHA-256/length identities
and all **16** protected producer/configuration/capture/artifact/transcript files.
The final HOST.0 evidence suite passes **125 tests** with no skips, failures or
errors, preserving all 43 earlier controls and adding 82 tests. Independent
review also found and corrected two additional prerequisites: the Mach-O data
alignment and the CIE's PC-relative pointer encoding. Each now has a rehashed
mutation control. The COFF unwind-removal control keeps auxiliary relocation
counts consistent so it reaches the missing-relationship check.
The unchanged shared historical-evidence tests pass **21 tests**, and the
unchanged CPU qualification tests pass **70 tests**. The first shared-history
attempt timed out while a partial clone retrieved old source blobs; after an
unfiltered fetch of history, the same command passed without changing tests or
their budget. That attempt and retry are both retained.

Final document/syntax checks pass **221** relative links and heading anchors
across **9** HOST.0 documents and **7** Python source files. All 43 original
test-method bodies are unchanged. The authored correction passes
`git diff 362e7c090755fbf9d77b0ee37c19d17bd94326e2 --check` without excluding
any file; the earlier raw-assembly EOF observation belongs to the original PR
diff and is preserved below.

The direct repository formatter/style command passes using clang-format
**23.1.5**. `make format-check` remains blocked by the absent full stable LLVM 23
installation; `make lint` and `make test CONFIG=Debug` remain blocked by missing
provisioned presets. Those failed local wrapper commands are recorded explicitly.
No native build, CTest, clang-tidy or sanitizer result is claimed for HOST.0a.

The pre-correction PR head's
[Forge CI run 412](https://github.com/RecastIR/forge/actions/runs/48096125679)
failed because `compilation_scalability_summary` exceeded its 30-second CTest
timeout in `macos-dev` (55 of 56 tests passed). The downstream regression gate
lacked the skipped release/reference evidence. `quality-linux`, `macos-presets`
and `macos-sanitize` succeeded. These are observed results for the original PR
head, not results for the correction. The timeout involves untouched BUILD
tests; HOST.0a does not alter their source, timeout or workflow. Publication CI
for the corrected head is reported separately in the PR.

### Memory and resource safety

The new replay uses owned Python bytes and bounded table/string/field reads. It
does not allocate guest/native resources or load LLVM. Symbol ownership,
section-relative ranges, auxiliary entries and relocation widths are validated
before use; unsupported encodings fail explicitly. Regression mutations exercise
those bounds and relationship checks. The native producer's original cleanup
review remains historical; this correction adds no native sanitizer evidence.

## Original HOST.0 checks

Commands below are relative to the repository root unless an absolute tool path
is shown. No provisioning or implicit dependency download was performed.

| Command / check | Actual result | Scope |
| --- | --- | --- |
| `python3 -B docs/research/host-portability/experiments/capture.py --producer 1f2f0c7910e61b584a26c38791688e0b7ec7b20a --library /usr/lib/x86_64-linux-gnu/libLLVM.so.19.1 --output docs/research/host-portability/experiments/evidence/linux-llvm19-attempt1` | Passed: two cross-compiled objects; four declared native/integration entries `not_run` | LLVM 19.1.7 mechanism only; no Forge lifting, native process execution or production pin qualification |
| `python3 -B docs/research/host-portability/experiments/validate.py --producer 1f2f0c7910e61b584a26c38791688e0b7ec7b20a --capture docs/research/host-portability/experiments/evidence/linux-llvm19-attempt1` | Passed; see retained validation record for the replay version and detailed outcomes | Historical source/configuration binding, complete declared inventory and retained artifact/observation validation |
| `python3 -B docs/research/host-portability/experiments/test_evidence.py --producer 1f2f0c7910e61b584a26c38791688e0b7ec7b20a --capture docs/research/host-portability/experiments/evidence/linux-llvm19-attempt1` | Passed: 43 controls; raw output retained in the experiment validation records | Missing/duplicate/unexpected inventory, historical configuration/source mutation, outcome promotion, raw/summary contradictions and artifact corruption controls |
| `python3 -B docs/research/test_evidence_revisions.py` | Passed: 21 tests | Existing shared historical-integrity/applicability mechanism |
| `python3 -B tests/differential/test_qualification.py` | Passed: 70 tests | Existing CPU qualification/evidence accounting; no new instruction claim |
| `python3 -B cmake/style.py format-check /workspace/scratch/9fbb274d3252/net1-tools/clang_format/data/bin/clang-format` | Passed, exit 0, no diagnostics; formatter reports 23.1.5 | Existing repository formatter/style mechanism with the pinned formatter; no C++ files changed |
| `PATH="/workspace/scratch/9fbb274d3252/net1-tools/cmake/data/bin:$PATH" make format-check` | Blocked, exit 2: stable LLVM 23 installation required | CMake 4.5.1 was available, but the full configured LLVM package was absent. The direct formatter result above does not claim this wrapper passed. |
| `make lint` | Blocked, exit 2: provisioned `lint` preset absent | No production compilation database or LLVM 23 clang-tidy invocation occurred |
| `make test CONFIG=Debug` | Blocked, exit 2: provisioned `dev` preset absent | No C++ build or CTest run occurred |

The small Python experiment uses LLVM's installed C API because native LLVM CLI
tools/headers and the configured toolchain were unavailable. The evidence code
reuses `evidence_revisions.py`; it does not introduce another general orchestration
framework or relax `tools/go.mod` or the repository toolchain pin.

## Source, document and change-scope checks

The source-audit author independently re-read every cited identity through
`git show BASELINE:path` and checked all 92 SHA-256 digests and lengths in
[source-identities.json](source-identities.json). The record also distinguishes
tracked-file scan coverage from files individually read in full. It is a source
inventory, not evidence that every platform behavior has executed.

Document review checked file links and headings, primary-source references,
classification coverage, table structure and whitespace. A final independent
check passed all 212 relative links across nine research documents,
recomputed all 92 audit identities from the baseline, and parsed every new
Python source. The staged `git diff --check` reports one intentional blank line
at EOF in the verbatim Windows LLVM assembly capture. That file is retained
byte-for-byte under its recorded digest; it is not reformatted as authored code.
The same check passes for the rest of the diff with that one raw artifact
explicitly excluded. No repository whitespace policy or CI gate was changed.
The only pre-task existing file changed is the research
index `docs/README.md`; production compiler/runtime, build configuration,
workflows, tests, guest admission and existing evidence remain untouched.

```sh
git diff --cached --check
git diff --cached --check -- . ':(exclude)docs/research/host-portability/experiments/evidence/linux-llvm19-attempt1/windows-x64/module.s'
```

## Independent review and corrections

One independent review compared the synthesis, target model and qualification
proposal against the source audit and owner contracts. It found no architectural
blocker. It specifically checked full guest exit status versus Darwin shell
status, target-sensitive IR construction, guest/native TLS and unwind, pointer
and resource identities, R/W/D independence and merged versus proposed status.

A second review inspected the LLVM C API ownership, static ABI evidence and
historical validator. It confirmed the original fixture's generated assembly
and resource-disposal order, and found two bounded issues addressed during
self-review:

- The original validator accepted a renamed COFF section when its artifact
  digest was recomputed, because section/symbol/relocation summaries were not
  decoded again from the retained object. The strengthened replay validates
  the claimed object tables directly and has coordinated-corruption controls.
- LLVM's symbol-name C API does not guarantee a terminator for an eight-byte
  COFF short-name field. The original fixture's following zero value made its
  retained observation correct; current inspection uses bounded format-aware
  names. The original producer commit and successful capture remain unchanged.

Historical producer integrity and the quality of a later replay validator are
different records. Corrections do not rewrite attempt1 or count a new native
execution. The evidence package explains which object fields are validated and
retains the limit that static object decoding is not disassembly-level semantic
proof or an executing ABI witness.

## Not run and remaining gates

- Repetition of E1 with Forge's LLVM 23.1.5 production pin and its exact
  production target/deployment configuration. The local Darwin mechanism probe
  uses macOS 15; production emission at the audit baseline uses macOS 11.
- E2: native Windows PE link/load/run and process-completion evidence.
- E3: real Windows reservation/commit/protection/mapped-alias experiments.
- E4: actual Windows caller/callee register, stack and result witnesses.
- E5: original Windows versus Forge Windows versus Forge Darwin execution.
- Full native production build, CTest, clang-tidy and sanitizer qualification.
- Any commercial-game, Windows x86 guest, Windows ARM64, Linux host, general
  exception/concurrency/networking or performance claim.

These are implementation/qualification handoffs in the report. The user task
allows absent native execution to remain explicit; cross-compilation success
does not discharge it. Publication CI is separate and must be reported at its
actual PR head. This change adds no CI waiver, retry or timeout adjustment.
