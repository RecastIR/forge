# Existing instruction qualification evidence and gaps

Companion audit for [CPU.3a](../guest-instruction-qualification.md). The source
baseline is Forge `34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f`. This document
describes what the existing tests assert; it does not turn a source inspection
into a fresh execution result. The pilot and the main report record actual runs
separately.

## 1. Bounded accounting

At this revision, `tests/differential/manifests/` contains **82 manifest files**.
`cases.json` contains **66 definitions: 64 enabled and two explicitly blocked**.
The reviewed `coverage-baseline.json` contains **128 required rows**, the 64
enabled definitions in both Debug and Release. Every enabled row requires
separate `baseline` and `o2` native variants. There are **26 mandatory methods
in the native negative-test stage**, including its successful control cases.
These are fixture/configuration and infrastructure counts, not instruction-form
counts, 26 injected miscompilations or a certification percentage.
[F-CASES] [F-BASELINE] [F-COVERAGE] [F-NEGATIVE]

The coverage gate requires the enabled set to equal the reviewed baseline. It
also requires the selected run's complete stage receipts and tested producer
identities. This prevents deleting an enabled definition, reclassifying it as
blocked, losing a variant, or substituting an older result from being reported
as an intact regression run. It does not associate each machine instruction
with a complete architectural observation obligation. That association is the
CPU.3a proposal. [F-COVERAGE] [F-COVERAGE-TEST]

To reproduce the inventory counts without building Forge:

```sh
python3 - <<'PY'
import ast
import collections
import json
from pathlib import Path

root = Path('tests/differential')
cases = json.loads((root / 'cases.json').read_text())
rows = json.loads((root / 'coverage-baseline.json').read_text())['required_cases']
tree = ast.parse((root / 'test_native_differential.py').read_text())
suite = next(node for node in tree.body
             if isinstance(node, ast.ClassDef) and node.name == 'NativeDifferentialTests')
print('manifests:', len(list((root / 'manifests').rglob('*.json'))))
print('definitions:', len(cases))
print('enabled:', sum('blocked_reason' not in case for case in cases))
print('blocked:', sum('blocked_reason' in case for case in cases))
print('required rows:', len(rows), dict(collections.Counter(row['config'] for row in rows)))
print('mandatory methods in native negative-test stage:', sum(isinstance(node, ast.FunctionDef)
      and node.name.startswith('test_') for node in suite.body))
PY
```

## 2. Layer-by-layer audit

### Compiler arithmetic and proof unit tests

- **Inputs and initialization:** explicit `IntegerSemantics` operations with
  constant operands and supplied flag values; flag-availability tests enumerate
  incoming availability masks. Address/proof tests construct exact, unknown,
  stack-relative and continuation facts. [F-INTEGER-TEST] [F-LIFT-TEST]
- **Observations:** integer result, six tracked arithmetic flags and their
  availability, address alternatives, register-origin/stack-spill facts and
  selected emitted IR properties. The arithmetic test folds the actual emitted
  IR with LLVM's constant folder. [F-INTEGER-TEST] [F-LIFT-TEST]
- **Oracle independence:** literal result/flag expectations provide an
  independent bounded check. Availability consistency tests compare lowering
  with production `flagEffect`; this detects disagreement between consumers
  but cannot expose an error shared by both consumers. LLVM constant folding
  also shares the LLVM implementation used downstream. [F-INTEGER-TEST]
- **Optimization:** compiler build configuration varies in CI; this test is
  constant evaluation, not native execution of baseline/O2 instruction
  sequences. [F-INTEGER-TEST] [F-CMAKE]
- **Failure detection and controls:** wrong constants, missing/extra defined
  flags, accepted neighboring unsupported forms and unsound proof joins throw
  or fail assertions. A test with a malformed form proves recognition refusal,
  not all later admission stages. [F-INTEGER-TEST] [F-LIFT-TEST]
- **Accounting and reuse:** retain these fast local tests for arithmetic
  boundaries and proof-transfer invariants. Link their exact input classes to
  form obligations; do not count the availability-mask loop as independent ISA
  certification. Dynamic operands, machine-code decoding, native faults and
  optimization across guest instructions remain outside this layer.

### Decoder, admission and recovery tests

- **Inputs and initialization:** linked PE fixtures and test-only byte edits
  select operand encodings, prefixes, undefined entry registers/flags, branch
  graphs, frame shapes and import/call targets. [F-FUNCTIONS] [F-RECOVERY-TEST]
- **Observations:** successful analysis/lift, exact diagnostic category/code,
  instruction bytes and location, rejected scope, and absence/preservation of
  output on failure. Examples include memory-source PUSH, unsupported LOCK,
  duplicate prefixes and a conditional use of unavailable AF. [F-FUNCTIONS]
- **Oracle independence:** hand-authored valid/invalid expectations are
  independent of the admission decision; decode spelling and PE metadata still
  use the configured LLVM/Forge pipeline. A shape assertion is a separate
  obligation from semantic execution.
- **Optimization:** these exercise admission before native optimization.
  Running the compiler in Release does not add an optimized guest execution.
- **Failure detection and controls:** accepted negative bytes or changed
  structured diagnostics fail. The native differential negative suite also
  rewrites a function to unsupported `PUSH [RCX]`, checks its byte/location
  diagnostic and requires that no IR file was published. [F-NEGATIVE]
- **Accounting and reuse:** keep neighboring-form rejection and undefined-input
  cases with every support expansion. The existing cases do not enumerate all
  prefix/address/width/context combinations, and no count here is the admitted
  support denominator.

### LLVM IR and object validation

- **Inputs and initialization:** generated modules, exact fixture entry RVAs
  and selected entry signatures. Production `verifyModule` and test `opt
  -passes=verify` validate structure. [F-LIFT] [F-NATIVE]
- **Observations:** module validity, wrappers, internal body names, selected
  guards/calls, Mach-O ARM64 object shape and, in focused suites, required memory
  or failure edges. [F-NATIVE] [F-PROCESS]
- **Oracle independence:** LLVM verifies its own representation; explicit shape
  assertions inspect required lowering properties. Neither proves x64
  semantics. A valid `add` replacing a required `sub` can pass verification.
- **Optimization:** the code-generation layer verifies and emits optimized IR;
  native helpers retain separate baseline/O2 modules. See §4 for the distinct
  machine-code optimization axis. [F-NATIVE] [F-NATIVE-INPUTS] [F-CMAKE]
- **Failure detection and controls:** invalid IR, missing wrappers, missing
  optimized IR and failed native links have distinct infrastructure failures.
  The negative suite checks that a successful command with no output product
  cannot pass compilation. [F-DIFF-TEST] [F-NEGATIVE]
- **Accounting and reuse:** reuse structural checks as prerequisites. Add a
  check only when its property protects a semantic obligation; preserve actual
  execution after it. No blanket substring ban on optimizer-inferred `nsw` or
  `inbounds` follows from this audit.

### Native ARM64 execution against independent expected values

- **Inputs and initialization:** `test_native.py` uses 12 boundary values in a
  Cartesian product and 128 deterministic random pairs (`0xF047E`), for **272
  input pairs per listed function/encoding scenario**. The native wrapper accepts
  RCX/RDX arguments under the selected guest entry contract. [F-NATIVE]
- **Observations:** returned RAX encoded as hexadecimal, exact number of output
  rows, command completion and successful native link. Formula-based cases
  cover arithmetic, predicates, repeated stores and a locked compare/exchange
  sequence through their return values. [F-NATIVE] [F-HARNESS]
- **Oracle independence:** Python arithmetic/bit formulas are independent of
  production lowering, with explicit 64-bit result masking. Formula scope
  remains each complete fixture; it is not a full register/memory snapshot.
- **Optimization:** the `native` CTest mode executes both original and O2 IR.
  [F-NATIVE]
- **Failure detection and controls:** differing results, missing/extra lines,
  nonzero subprocess exits and timeouts fail. Harness tests reject incomplete
  input pairs and unreadable input. [F-NATIVE] [F-HARNESS]
- **Accounting and reuse:** good first consumer for additional bounded scalar
  sequences. To claim register preservation, flags or no unintended writes,
  make those effects observable explicitly; a correct return value alone does
  not establish them.

### Unicorn differential execution (`differential`)

- **Inputs and initialization:** the same 272 vectors and PE function bytes;
  a mapped executable section, a 4 KiB stack and a stop address. The runner
  installs a synthetic return address before the loop, then resets RSP, RCX,
  RDX and a sentinel RAX for each vector. The VM is reused across vectors;
  other registers, flags and
  writable memory are not reset per vector by this code. [F-NATIVE]
- **Observations:** RAX, plus the prerequisite that RIP reached the stop address
  and RSP advanced by eight. Execution is capped at 100 instructions. There is
  no all-GPR/flag dump, memory-difference observer or successful fault oracle.
  [F-NATIVE]
- **Oracle independence:** Unicorn executes x64 bytes independently of Forge's
  semantic lowering. The version is pinned to `2.1.4` in
  `requirements-build.txt`. This is an implementation reference, not an
  authoritative specification. [F-REQUIREMENTS]
- **Optimization:** **only the O2 IR native variant** is compared with Unicorn
  in this existing mode; `native` is the mode that tests both IR variants.
  [F-NATIVE]
- **Failure detection and controls:** emulator errors, failure to return,
  wrong native results and row-count mismatches fail. Missing Unicorn or a
  non-Darwin/ARM64 host returns 77, registered as a CTest skip. A skip is not
  qualification. [F-NATIVE] [F-CMAKE]
- **Accounting and reuse:** preserve the CTest identity `differential`. For
  new qualification cases, initialize every consumed input and record/reset
  every relevant state component. Add the baseline comparison and bounded
  state observations through this path or its existing helpers. Do not extend
  its 100-instruction cap silently when introducing larger sequences.

### Windows-platform references and Wine function differential

- **Inputs and initialization:** versioned original fixture sources, exact PE
  digests, ordered arguments and expected streams. Wine capture uses a pinned
  container, private immutable PE snapshot, isolated prefix/work directory,
  bounded streams and deadlines. Native Windows CI runs specialized integer,
  prefix, startup and platform probes against downloaded checked inputs.
  [F-REFERENCE] [F-ARTIFACTS] [F-CI] [F-README]
- **Observations:** exit status, stdout/stderr and specialized probes' explicit
  outputs. Integer fixtures pack selected flags and results through SETcc/LAHF
  sequences; the harness observes these encodings, not complete machine state.
  [F-INTEGER-FIXTURES] [F-COMPARISON]
- **Oracle independence:** the general function differential runner currently
  reopens **Wine** reference receipts. `reference/artifacts.py` requires
  `execution_backend="wine"`; the presence of native Windows CI does not
  convert every enabled function fixture into a native-Windows reference.
  Wine and native Windows results keep separate provenance. [F-ARTIFACTS] [F-CI]
- **Optimization:** Debug and Release guest PE configurations are separate
  inputs; each enabled function row requires baseline and O2 Forge IR/native
  receipts. [F-DIFFERENTIAL] [F-CMAKE]
- **Failure detection and controls:** stale PE/manifest/reference digests,
  unsupported enabled cases, stream differences, timeouts, incomplete phases
  and missing native products fail explicitly. The native negative suite
  mutates return values, sign extension, an index scale and a branch loop, and
  tests stale-reference rejection. [F-NEGATIVE] [F-DIFF-TEST]
- **Accounting and reuse:** retain manifest v1 and stage receipts. A bounded
  probe can emit a deterministic structured observation in its existing stream
  contract. A source-backed mask policy and required-state list need an explicit
  reviewable association; the existing exit/stream comparator has no arbitrary
  architectural mask mechanism.

### Executable, memory, call and managed-fault regression tests

- **Inputs and initialization:** linked PE modules, managed process setup,
  selected input arguments, mapped image/stack memory, service configuration
  and explicit malformed/unsupported variants. [F-EXECUTABLE-TEST] [F-PROCESS]
- **Observations:** whole-program output/exit, process result/state, service and
  callback behavior, selected memory contents, frame/origin invariants. EXEC.2a
  additionally observes a bounded stack window and marks at a failure helper
  and after retirement; REP probes observe RCX, RDI and DF. [F-PROCESS]
  [F-EXEC-RESEARCH]
- **Oracle independence:** application output is compared with guest-platform
  references where applicable; Forge safety refusals use the explicit Forge
  contract. A protected-return/uninitialized-stack refusal is not a Windows
  architectural exception. Private harness access must not be presented as a
  public execution-state ABI. [F-EXEC-RESEARCH]
- **Optimization:** the managed process helper verifies and executes baseline
  and O2 variants; whole-executable tests exercise the production output path.
  [F-PROCESS] [F-NATIVE-INPUTS] [F-EXECUTABLE-TEST]
- **Failure detection and controls:** successful load controls demonstrate the
  later sentinel can run; fault variants require its absence and retain prior
  writes. Zero-count REP and alignment/permission negatives establish narrower
  contracts. The negative suite also tests origin/continuation failures.
  [F-PROCESS] [F-NEGATIVE]
- **Accounting and reuse:** reuse these observers for boundary/partial-effect
  obligations. Arbitrary instruction snapshots, all fault-producer attribution,
  guard-growth retries and a complete call/host-callback state matrix remain
  gaps owned jointly with CPU.2, CPU.4, MEM and EXEC.

### Native implementation sanitizers

- **Inputs and initialization:** the Sanitize preset rebuilds configured C/C++
  components with ASan/UBSan and runs CTest plus its assigned differential stage.
  [F-ROOT-CMAKE] [F-CI]
- **Observations and oracle:** instrumented host memory/UB violations and
  sanitizer process failures, independently of guest result comparisons. These
  establish properties only of instrumented, exercised paths.
- **Optimization:** instrumented compiler/runtime/harness configuration is
  distinct from the generated IR variant. Direct `llc` invocation does not
  itself add ASan/UBSan passes to arbitrary generated guest loads. The
  instrumented harness/runtime and semantic tests still run. [F-CMAKE]
- **Failure detection and controls:** compiler/link support checks reject an
  unusable sanitizer configuration; the native negative suite verifies its
  instrumented harness link. [F-ROOT-CMAKE] [F-NEGATIVE]
- **Accounting and reuse:** retain sanitizer coverage for observation helpers'
  host storage/lifetimes. A green sanitizer run does not qualify x64 arithmetic,
  defined flags, guest fault order or an uninstrumented generated load.

### Evidence, reproducibility and regression gate

- **Inputs and initialization:** immutable PE/export checksums, manifest and
  reference digests, canonical and optimized IR, native tool digests, input
  artifact IDs, host receipts and run/attempt identity. [F-EVIDENCE]
  [F-COVERAGE] [F-HOST-EVIDENCE]
- **Observations and independence:** the gate reopens raw streams and computes
  differences again instead of trusting a `passed` label. It checks expected
  suite membership, the complete negative inventory and each native variant.
  This independently validates receipt consistency, not the original ISA
  expected-value derivation. [F-COVERAGE]
- **Optimization and failure detection:** canonical versus compiler-input IR
  digests bind the separate variants. Missing/skipped stages, altered IR,
  substituted Debug results, stale run IDs, partial execution and incorrect
  producer associations fail gate tests. [F-COVERAGE-TEST]
- **Negative controls and accounting:** `test_coverage.py` directly damages
  receipts, membership, artifacts and outcomes; `test_native_differential.py`
  performs actual native mutations when its environment exists. Unit/mock
  control success cannot substitute for a missing native mutation run.
- **Reuse and gaps:** use this infrastructure for tiered scheduling, freshness
  and artifacts. Add only the bounded architectural input/observation identity
  that a case actually needs. A source pin alone cannot establish that a
  historical qualification result applies after a semantic or toolchain change.

## 3. Observation coverage is claim-specific

| Required observation | Existing evidence surface | Remaining qualification gap |
| --- | --- | --- |
| Result register | Scalar return in native/Unicorn/function suites | Other defined destination/preserved registers need explicit probes |
| Partial aliases | Mixed-width sequences and register-state harness | Exhaustive parent/alias, high-byte/REX and initialization combinations |
| Defined arithmetic flags | Unit expectations and packed SETcc/LAHF sequence results | Complete per-form/width/input-class map; direct flag corruption controls |
| DF and string progress | Managed REP observers | Other string forms, every transition and retry boundary |
| Instruction identity | PE/function/RVA and diagnostic evidence | Uniform faulting instruction/continuation attribution at every producer |
| RSP/continuation | Unicorn stop/RSP check, stack/call/continuation suites | Snapshot claims across every call/callback/terminal boundary |
| Memory bytes | Selected readback, image/stack and retained-fault windows | Full declared touched/preserved range set for each semantic claim |
| Memory event order | Selected failure-helper edges and end-state controls | General access trace; CPU.4 owns any observer/order contract extension |
| Fault and partial effects | Managed result plus private bounded observations | CPU.2 attribution/state sufficiency and MEM retry qualification |
| FP/SIMD/system state | No qualification established by this bounded scalar audit | Future dedicated state, definedness, reference and observation work |

The table identifies available mechanisms, not present universal coverage.

The later [CPU.3a pilot](README.md#completed-comparison) adds scoped observations
for seven original sequences at its separately recorded producer. Its control
that corrupts a projected defined flag bit was rejected in each completed
capture. This fills that narrow comparison-sensitivity example; the complete
per-form/width/input-class flag map, broader state observation and general
definedness-mask application controls remain outstanding. It does not rewrite
the baseline test architecture audited above.
Its gaps cannot be filled by inferring unobserved effects from a matching RAX.
[F-NATIVE] [F-INTEGER-FIXTURES] [F-PROCESS] [F-EXEC-RESEARCH]

## 4. Keep four optimization identities separate

1. **Guest fixture compilation:** Debug/Release changes the original PE bytes.
2. **Forge producer compilation:** Dev/Release/Sanitize changes the compiler
   and runtime that produce and execute the translation.
3. **Guest LLVM IR transformation:** `baseline` versus `default<O2>` changes
   the translated module; these results must remain separate.
4. **Native code generation:** the function differential CMake path invokes
   `llc -filetype=obj` without an explicit optimization level for both IR
   variants. Production native output explicitly selects `llc -O0` or `-O2`
   according to its optimize option. Therefore a “baseline” function receipt
   is not evidence of completely unoptimized machine code. [F-CMAKE]
   [F-OUTPUT] [F-EXEC-RESEARCH]

CPU.3 adoption should record all four, reusing existing build metadata and
command receipts. Expanding the matrix is justified only for a concrete
semantic/toolchain risk; current baseline/O2 coverage must remain intact.

[F-INTEGER-TEST]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/unit/integer.cpp
[F-LIFT-TEST]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/unit/lift.cpp
[F-RECOVERY-TEST]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/unit/recovery.cpp
[F-FUNCTIONS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/integration/test_functions.py
[F-LIFT]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/lift/lift.cpp
[F-NATIVE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/integration/test_native.py
[F-HARNESS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/support/native_harness.cpp
[F-REQUIREMENTS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/requirements-build.txt
[F-NATIVE-INPUTS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/integration/native_inputs.py
[F-CMAKE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/CMakeLists.txt
[F-ROOT-CMAKE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/CMakeLists.txt
[F-OUTPUT]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/compiler/src/output/executable.cpp
[F-DIFFERENTIAL]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/differential.py
[F-REFERENCE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/reference/run.py
[F-ARTIFACTS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/reference/artifacts.py
[F-CI]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/.github/workflows/ci.yml
[F-README]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/README.md
[F-INTEGER-FIXTURES]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/fixtures/arithmetic/integer_cases.S
[F-COMPARISON]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/comparison.py
[F-NEGATIVE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/test_native_differential.py
[F-DIFF-TEST]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/test_differential.py
[F-PROCESS]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/integration/test_process.py
[F-EXECUTABLE-TEST]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/integration/test_executable.py
[F-EXEC-RESEARCH]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/docs/research/managed-fault-effect-qualification.md
[F-CASES]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/cases.json
[F-BASELINE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/coverage-baseline.json
[F-COVERAGE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/coverage_report.py
[F-COVERAGE-TEST]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/test_coverage.py
[F-EVIDENCE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tests/differential/evidence.py
[F-HOST-EVIDENCE]: https://github.com/RecastIR/forge/blob/34ce8cac9649e8496f3f4bd9a7bc86f6991d3e8f/tools/host_evidence.py
