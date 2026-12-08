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

## Checks run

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
