# Retained CONC.2a evidence

This ledger separates successful supplemental experiments, compile-only ARM64
lowering, a failed development experiment, and missing native qualification.
The [architectural report](../README.md) and [semantic argument](../semantics.md)
own the conclusions. None of the data below enables production guest threads.

## Retained capture

[linux-x86_64-llvm23.1.5.tar.gz](linux-x86_64-llvm23.1.5.tar.gz) contains the complete
final capture, including source snapshots, command receipts, raw streams,
optimized IR, objects, native executables and disassembly.

- SHA-256: `c91f138a14446ca084c008111ce218d6def8efbe063fbbcaa2c133f854e1e425`.
- Size: 919,464 bytes.
- Capture time: December 8, 2026, 16:26:18 EST (`2026-12-08T21:26:18Z`).
- Repository baseline: `9860bc2bac5a7536ffa863abd8b00b4685ccf24b`.
- Research changes were uncommitted during capture. The actual source snapshot
  and per-file digests bind the tested implementation; the baseline revision
  alone does not claim that those files already existed in main.
- Host: Debian GNU/Linux 13, Linux x86-64; exact `uname` output in the bundle.
- Go: 1.27.4.
- Clang, opt, llc and llvm-objdump: LLVM 23.1.5, upstream
  `392dfff97d29b59d77e5cac6d4b6ef2585fe7117`.
- Native linker: GNU ld 2.44, selected explicitly by its recorded path.
- ARM64 lowering target: `arm64-apple-macosx11.0.0`, matching Forge's production
  module target. These objects were **not** executed on the Linux host.

The bundle contains **53 commands, 20 source snapshots and 152 artifacts**.
Each of its O0/O2 configurations executed 200 case records and 392,024 trial
outcomes, including the six denied-authority checks in each of four width
records. [Derived capture summary](summary.json)

| Evidence dimension | Result | Limit |
| --- | --- | --- |
| Exact LLVM 23.1.5 semantic/source review | Completed | Documentary argument, not execution proof. |
| O0 and O2 optimization characterization | Completed | Required event/control-flow reasoning remains part of review. |
| ARM64 Mach-O object generation and disassembly | Completed | Cross-target lowering only. |
| Linux x86-64 O0 concurrency fixture | 200/200 records passed; 392,024 outcomes; zero forbidden outcomes | Supplemental host observation. |
| Linux x86-64 O2 concurrency fixture | 200/200 records passed; 392,024 outcomes; zero forbidden outcomes | Supplemental host observation. |
| Evidence validator | ACCEPTED, 400 records | Integrity, compatibility and completeness under the trusted-capture model. |
| Native macOS ARM64 evidence | **BLOCKED** | No native capture is retained in this publication. |
| Architectural representation | **CONDITIONAL** | Requires reviewed admission, native evidence and remaining integration contracts. |
| Production adoption | Not performed | Managed execution and production memory operations are unchanged. |

Readable exact copies of selected bundle members are provided for review:
[O0 native observations](linux-O0-observations.jsonl),
[O2 native observations](linux-O2-observations.jsonl),
[optimized ARM64 probes](optimized-probes-arm64-O2.ll), and
[ARM64 scalar disassembly](scalar-arm64-O2-disassembly.txt).
Their digests are in `summary.json`; the complete capture remains the underlying
record. These copies are not an alternative evidence acceptance mechanism.

### Ordering observations

The captured store-buffering `00` counts, aggregated over all four path pairs:

| Configuration | Relaxed | Acquire/release | SC |
| --- | ---: | ---: | ---: |
| O0 | 8 | 83 | 0 |
| O2 | 133 | 9 | 0 |

Both weaker profiles permit `00`; the SC profile forbids it. These counts are
observations, not expected frequencies or performance results. A permitted
outcome need not appear in a bounded run. Zero forbidden MP/LB observations
cannot prove that a weaker representation supplies x64 ordering.

The optimized plain and unordered polling fixtures each contain one initial
read and no repeating observation loop. In the volatile SC fixture, the load
remains inside the loop and the back edge remains. The inspected inline helper
contains two volatile SC loads; the non-inlined comparison contains two calls.
The authority and revalidation branches remain visible before their accesses.
The report's interpretation depends on this control-flow and source-contract
inspection as well as emitted instruction widths.

For 8/16/32/64-bit direct primitives, the inspected relaxed ARM64 operations use
the corresponding ordinary load/store widths; acquire/release and SC variants
use LDAR/STLR-family operations with the matching width. That is a result for
this backend/configuration, not a general theorem obtained by matching a
mnemonic. All original objects and the full code-generation command are retained.

## Reproduce or validate the bundle

From the repository root:

```sh
mkdir -p build/tmp/conc2a-replay
tar -xzf docs/research/shared-scalar-memory/evidence/linux-x86_64-llvm23.1.5.tar.gz \
  -C build/tmp/conc2a-replay
cd tools
go run ./shared-scalar validate --root .. --evidence ../build/tmp/conc2a-replay
```

The extracted folder must contain only the original capture members. Adding
logs or a validation result inside it changes the artifact inventory and is
correctly rejected. Original absolute producer paths need not exist; current
experiment sources must match the snapshots exactly.

Expected validation result:

```json
{
  "evidence": "ACCEPTED",
  "native": "BLOCKED",
  "architecture": "CONDITIONAL",
  "records": 400
}
```

The actual JSON also contains an explanatory `reason`. Adding
`--require-native` **exits 1**, explicitly rejecting Linux evidence as a native
macOS qualification. That negative gate was exercised on this final capture.

To produce new evidence on native macOS ARM64:

```sh
cd tools
go test ./shared-scalar
go vet ./shared-scalar
go run ./shared-scalar capture --root .. \
  --llvm-bin /path/to/pinned/llvm/bin \
  --out ../build/tmp/conc2a-native --iterations 2000 --require-native
```

See the [tool guide](../../../../tools/shared-scalar/README.md) for every
configuration, timeout and validation rule. The hosted
[shared-scalar action](../../../../.github/actions/shared-scalar-qualification/action.yml)
runs in the existing macOS presets allocation when its inputs change, and
retains the complete native bundle. A pending or unrelated green CI run does
not close the native gate; the actual applicable artifact must be inspected.

## Validation record

| Command/check | Result |
| --- | --- |
| `go test ./shared-scalar` | Passed. Includes malformed, missing, duplicate, null, stale, failed, reordered and timed-out evidence; source/dependency closure; incompatible versions; missing mandatory source; hidden forbidden outcomes; helper lowering. |
| `go vet ./shared-scalar` | Passed. |
| `go run ./shared-scalar capture ... --iterations 2000` | Passed on Linux for O0/O2; exact commands and outputs in bundle. |
| `go run ./shared-scalar validate ...` | Passed on the final bundle. |
| Same validation with `--require-native` | Expected rejection, exit 1; native BLOCKED. |
| Native C++ builds with `-Wall -Wextra -Werror -Wconversion` | Passed in focused fixture validation. The capture retains its exact build flags separately. |
| LLVM 23.1.5 `clang-format --dry-run --Werror` on fixture C++/header | Passed. |
| LLVM 23.1.5 `clang-tidy` on both fixture C++ files | Exit 0; six advisory nesting/function-size findings in `native.cpp`, no blocking findings. |
| `make format-check` with pinned LLVM | Passed across the existing repository formatting inventory. |
| `make lint` | **Not completed:** the lint preset is not provisioned in this workspace. Command exited 2 and requested `make provision PRESET=lint`. Direct research-fixture analysis above was run separately. |
| Invalid native iteration arguments | Zero, negative, above limit, trailing garbage and overflowing values rejected with exit 2 and no success records. |
| Changed composite action YAML | Parsed successfully; focused integration reviewed against existing preset and regression-gate behavior. |
| `git diff --check` | Passed. |
| Sanitizers | Not run; no instrumented coverage claim. |
| Full Forge build / CTest / Windows differential execution | Not run locally; no production behavior was changed. Existing CI remains responsible for its normal gates. |

The remaining clang-tidy advisories arise from keeping worker lifetimes, phase
barriers and their observation loops together, and from the explicit matrix
loops. They were reviewed without suppressing warnings or compressing control
flow to satisfy a metric. Formatting and direct analysis of the new research
files are distinct from the production compilation-database checks.

## Failed development experiment

A pre-correction O2 fixture run reported one polling-budget exhaustion for
32-bit SC publication through a checked writer and direct reader: **1,999
successful publications, zero stale payloads, one timeout**. Its
[raw observations](development-timeout/o2.jsonl),
[exact old sources and their digest record](development-timeout/sources.tar.gz) and
[limitations](development-timeout/note.json) are retained.

That material is **exploratory development evidence, not a qualification bundle**.
The original native binary hash, separate native exit status and native stderr
were not retained before a rebuild. Those omissions stay explicit; this record
cannot be promoted by filling in metadata after the fact.

The old native source matches its pre-edit SHA-256
`523f5920c025f15a07c6a9497128ca70fc5310dad68116d680b4d3039c435f7f`.
It used a fixed one-million-poll budget. Scheduler delay during concurrent
analysis is a plausible explanation, not a diagnosis supported by a scheduling
trace.

The final fixture uses a monotonic two-second deadline, checked periodically,
with a secondary finite iteration bound and the capture's external timeout.
Timeouts still fail and remain distinct from forbidden values. The final
capture was rerun with the corrected source and passed; the failed exploratory
record has not been erased or presented as successful.

## Remaining qualification work

Native macOS ARM64 execution, general guest-byte object lifetime, mixed-width
overlap, concurrent permission/mapping mutation, vector operations, locked
instruction composition and guest fences remain unqualified. The first is a
CONC.2a native evidence gate. The remaining work is scoped in the
[CONC.2b recommendation](../README.md#6-conc2b-scope-and-prerequisites).

Hashes and exact receipts detect inconsistency and accidental alteration; they
do not prove that a malicious publisher ran a command. Source review, controlled
capture and the distinction between empirical acceptance and architectural
acceptance remain necessary.
