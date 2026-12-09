# CPU.3e supplemental managed-memory experiment

This directory contains a reproducible research caller for the existing
`ProcessExecution.test_memory_event_qualification` test. The test owns its cases,
expectations, independent reference and retained observation format. This caller
adds supplemental Linux execution and preserves the canonical Darwin artifacts.
It does not define another qualification inventory or native evidence owner.

The final capture is bound to published source
`b43a7c661fe509e428a76e63d3a5f15f6c14b603`. Its [report](report.json) and
[archive](evidence-linux.zip.xz) retain 34/38 baseline matches and 38/38 O2 matches;
the four original supplemental discrepancies keep the report failed. See the
[implementation report](../cpu3e-implementation.md) for the family results,
measurements, validation commands and outstanding native requirements.

## Reproduction

Use the repository's pinned LLVM 23.1.5 and an existing fresh Debug core/runtime
build under `build/tmp`, with CLI and ordinary tests disabled for this supplemental
build. Retain `configure.log` and `build.log` next to `CMakeCache.txt`. The build
must contain the unmodified production `libforge_core.a` and
`libforge_runtime.a`. LLVM's RTTI setting is detected by the caller when it links
the research tools. The ordinary native Dev/Sanitize builds remain separately
required.

The command below requires a fresh output directory. Replace the tool and build
locations with the actual provisioned paths. The optional XML-library argument
only replaces the matching `llvm-config` linker argument on a host without its
unversioned development symlink.

```sh
python3 -B docs/research/cpu3e-memory-events/capture_linux.py \
  --llvm-bin /path/to/llvm-23.1.5/bin \
  --producer-build build/tmp/native-producer \
  --xml2-library /usr/lib/x86_64-linux-gnu/libxml2.so.2 \
  --output build/tmp/cpu3e-capture \
  --report docs/research/cpu3e-memory-events/report.json \
  --archive docs/research/cpu3e-memory-events/evidence-linux.zip \
  --tests test_memory_event_qualification
```

The Python environment must provide pinned Unicorn 2.1.4 to the existing
independent producer. Run from the repository root. Commit the source first when
a capture must refer to a retrievable revision. The report records the actual
source contents before and after execution; those must remain unchanged during
the experiment. Source revision and content identities are not interchangeable.

The command deliberately exits unsuccessfully if an unmodified target case
disagrees, while still retaining the report and all completed observations.
Successful diagnostic or mutation controls do not convert such a case into a
passing target observation.

### Replay the retained capture

The published XZ stream is a lossless wrapper around the original ZIP. Decode
it, then extract into a fresh directory so the receipt's artifact paths remain
relative to their original owner. Replay uses the existing qualification command
and does not execute a retained native binary:

```sh
python3 - <<'PY'
import hashlib
import lzma
from pathlib import Path

raw = lzma.decompress(Path('docs/research/cpu3e-memory-events/evidence-linux.zip.xz').read_bytes())
assert hashlib.sha256(raw).hexdigest() == 'f9489061430b08be5d9637345bc36c5324805adde63a49dfa3105dc021965797'
output = Path('build/tmp/cpu3e-evidence.zip')
output.parent.mkdir(parents=True, exist_ok=True)
output.write_bytes(raw)
PY
python3 -m zipfile -e build/tmp/cpu3e-evidence.zip build/tmp/cpu3e-replay
python3 -B tests/differential/qualification.py --format json \
  --base-ref 49405676941d95289b7e6fd7d3993eed2519ae0f \
  --memory-event-receipt build/tmp/cpu3e-replay/managed-observations.json \
  --require-qualified x86-64.observation.managed-rep-progress \
  > build/tmp/cpu3e-replay-qualification.json
```

The qualification command returns 2: supplemental evidence cannot satisfy the
required native cells. Its retained capture metadata still reports the actual
baseline mismatch and O2 match. The independent reference's pure replay does not
require Unicorn; new reference execution requires the pinned package. Full local
structural, supplemental and absent-hosted reports are in
[`qualification-local.zip`](qualification-local.zip), with their exact commands
and validation costs in [`evidence-validation.json`](evidence-validation.json).

## Data flow and ownership

1. The existing core/runtime build supplies production behavior. Their archive
   identities, CMake cache, configuration/build logs and compile flags are kept.
2. The caller compiles the existing `tests/unit/lift.cpp` as `lift_contract` and
   the existing process and ABI harness sources. The small `inspect_probe.cpp`
   calls production `forge::inspect` and `printReport`; it adds no PE parser.
3. The existing fixture generator builds the PEs using the selected LLVM tools.
   The owner test runs its independent reference before inspecting/translating
   the target fixtures.
4. The owner test supplies the exact cases and assertions. Its Recorder retains
   the actual commands, streams, tool/input identities and structured outcomes
   using the explicit `supplemental-linux` configuration.
5. Every selected baseline/O2 module also produces a canonical Mach-O ARM64
   object. `llvm-readobj --file-headers` checks its format and architecture.
6. Supplemental execution changes only code generation by passing
   `-mtriple=x86_64-unknown-linux-gnu -relocation-model=pic` to `llc`. Those actual
   command arguments remain in the owner record. The linked process harness and
   runtime run on Linux; they supply no native macOS acceptance.

Baseline uses production-generated IR without an LLVM optimization pipeline.
O2 uses `-S -passes=verify,default<O2>,verify`. Both use the tool's default native
code-generation optimization; the exact commands and tool identities are kept.
The linked executables use `-Wl,--strip-debug`, recorded as an actual link flag.
Canonical unobserved IR, observer-enabled IR and optimized IR are separate files.
The report's IR instruction/call counts are descriptive, not a memory-semantics
oracle or an exact physical-access guarantee.

## Retained observations and controls

The archive contains the owner receipt and its artifacts, original and altered
fixture PEs, canonical and supplemental IR/objects, the actual executables,
command streams, before/after source identities and the complete inspection
report. Extract it into an empty directory to inspect relative artifact paths.
The large producer archives and linked LLVM inspection tools are identified by
hash and reproducible build/link commands rather than duplicated in the archive.

The executed controls are separate from the unmodified cases:

- **Missing prior write:** replace the first selected eight-byte guest data
  store in `store_then_load` with a zero-value store, preserving its address,
  checks and marks. Verify/optimize this valid module independently and execute
  both variants. The owner expectations must detect the changed nonzero prior
  effects. Zero-valued inputs remain legitimate unchanged controls.
- **Fixed opaque choices:** replace `freeze i64 poison` with `freeze i64 0` only
  in diagnostic copies of the two REP specimens. This chooses concrete backing
  bits for incoming opaque registers and preserves their origin marks. These
  copies help isolate a supplemental backend discrepancy; their outcomes never
  replace the original production IR observations.

## Discrepancy found during development

At the initial selected baseline, both REP directions produced the expected
partial-fault behavior. Their zero-count runs returned an ABI guard failure in
supplemental baseline execution, while O2 completed successfully. This happened
with and without the private observer. The first retained unmodified IR and
objects are kept in `initial-divergence.zip`; the final capture repeats the same
original cases and retains both outcomes.

The first established native divergence is the comparison of restored incoming
RDI with its frozen opaque entry value. In the initial Linux baseline object,
RDI's incoming bits were stored from one value of RAX, but the later equality
check compared restored RDI with RAX after it had become the process-result
pointer. The corresponding canonical Darwin object compares the loaded register
with itself at that point. The fixed-choice diagnostic copies match the existing
expectations in baseline and O2. See the
[LLVM memory audit](../cpu3e-llvm-memory-semantics.md) for the exact bounded
interpretation.

This is a reproducible **supplemental x86 code-generation discrepancy around
opaque frozen values**. It is not an executed macOS ARM64 failure or a qualified
statement about all LLVM freeze lowering. No production source or expected
outcome is changed. A native Darwin failure, if later observed, needs its own
original artifact and first-divergence investigation under CPU/LLVM ownership.

## Qualification limits

The [readiness audit](../cpu3e-memory-fault-readiness.md) identifies the supported
observations and blocked dependencies. The experiment establishes neither
positive crossing-load semantics nor guard-growth retry. It does not add guest
exception delivery, restart, resumption, full terminal flags, or a public state
API. The process handle owns every private borrowed view until close; retained
storage does not restore the retired invocation's authority.

Required native Darwin Dev/Sanitize observations, prior CPU.3d ordinary
Debug/Release qualification, fresh CPU.3c v3 captures and combined hosted
acceptance remain separate. A supplemental success cannot satisfy those cells,
and a supplemental backend mismatch is not relabeled as a Darwin failure.
