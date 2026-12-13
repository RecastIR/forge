# What must survive

The [machine inventory](inventory.json.gz) is gzip JSON. [Replay](history.py)
reads both Git subjects, each AST method span, source digest and assertion
line numbers, then joins the PR methods to ordered original profiles.
Resolve `source` on [7f29434](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/tests/integration/test_executable.py)
and `main_source` on [827e96d](../../../../tests/integration/test_executable.py).
Every `profiles[label].methods[id]` preserves subtest completion labels in
order including repeats and a list of command tuples
`[name, exit, active subtest, PE digest or null, explicit base or null, microseconds]`.
Use class, method and ordinal together. Null fields mean unobserved. These
are observed paths alongside the test's actual assertions. A profiler
event alone proves neither successful cleanup nor output equality.

## Drivers and original obligations

[CTest](../../../../tests/CMakeLists.txt) schedules the configured Python
executable with `-B`. Both Dev and Sanitize select **89** tests (Debug).
The top-level [wrapper](../../../../tools/test-forge.sh) and
[oracle reader](../../../../tools/native_oracles.py) share the exact Release
selection of **7** — fixtures, cli, execution_observation, guest_process,
native_executable, runtime_contract and runtime_process_admission.
Xcode Debug and Release check the CLI with fixtures separately. Release
registration alone does not select console. The Darwin ARM64 drivers'
77 skip path cannot qualify a mandatory test.

| Diagnostic grouping on PR #129 | Methods | Subtest events | Commands | Native commands | Method wall s |
|---|---:|---:|---:|---:|---:|
| Console control flow, call inputs and cursor | 20 | 111 | 304 | 92 | 56.465 |
| Console CRT, streams and fatal handling | 16 | 201 | 391 | 226 | 81.258 |
| Console I/O, services and isolation | 17 | 47 | 158 | 74 | 41.801 |
| Native publication and isolation | 7 | 35 | 103 | 37 | 20.942 |
| Native execution, ABI, guards and services | 18 | 65 | 193 | 90 | 52.172 |
| Native startup and termination | 19 | 51 | 135 | 60 | 42.196 |
| Native saved dispatch | 1 | 79 | 316 | 64 | 39.642 |
| EntryLifecycle | 3 | 20 | 30 | 8 | 6.045 |

The first three rows are Dev console. The rest are corrected Sanitize
executable. The partition is analytical. Original order remains authoritative.
Main has 53 Console, 44 Native and three EntryLifecycle methods. PR #129 adds
saved dispatch and extracts the existing register-import mismatch linker
sequence into `link_import_ir`. The other 99 shared methods are byte-identical.
Keep the older fault check with its own mutated IR, object, link and exact
125/control-fault stderr. No main timing is inferred by subtraction.

* **Executable and console.** Each Workspace owns its temporary directory
  through unittest cleanup. `fixtures` runs the [PE generator](../../../../tests/fixtures/generate.py)
  for the configuration's `pe_images` before dependent tests. Workspace
  methods also edit independent PE copies, synthesize inputs or use private
  assembly, DLL libraries and PE links. [FixtureMetadata](../../../../tests/integration/native_inputs.py)
  reuses only selected fields for identical root bytes within one invocation.
  Keep caller-owned copies, deliberate unavailable tools, sentinel preservation,
  broken streams, permissions, merged pipes, redirected files, low exit bytes,
  full host results, and two-instance checks. CLI lift owns internal native
  publication. Contract and explicit opt/llc/xcrun paths have separate
  products. The Python driver owns direct children through `subprocess.run`,
  pipe collection, wait and exception cleanup. `program` and specific stream
  calls have 10 s, `run` including deployed translated binaries has 30 s,
  as do the direct saved-import and stricmp preparation helpers. An outer
  CTest interruption can prevent that cleanup. No group retirement receipt
  follows from a CompletedProcess.
* **References.** Preserve literal bytes, mutation-specific diagnostics,
  expected branch and service results, recorded Windows CRT and lifecycle
  fixtures, contract-derived IR checks and the independently maintained
  capture consumers. EntryLifecycle checks six translated single-thread
  fixtures including decoded records, two managed harness results and
  refused services without a published product. Host-side argument, error,
  fault and omitted-output checks are obligations even without a guest launch.
  The three `invalid_artifact` startup failures are independent negative
  controls under the original profiler's “other” category.
* **Application extension.** Preserve all 15 modes at `0x140000000` and
  `0x143210000`, verified baseline and O2, 60 exact returns of 42 and four
  bit-32 mutations returning 125 with the exact control-fault diagnostic.
  Independently check the readiness and slot accesses before linking.
  Reopen [the saved-dispatch reader](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/receipts.py)
  for each complete Dev, Sanitize and selected Release stream. Preserve
  guest_imports, recovery_contract, all 52 control outcomes and 13 omissions.
* **Function drivers.** [test_native](../../../../tests/integration/test_native.py)
  selects codegen, native or differential. Preserve machine-object checks,
  both IR variants at llc -O=2 for execution, the explicit harness protocol
  negatives, and each 144 edge plus 128 seeded input vector. Native uses
  Python arithmetic expectations. Differential creates a fresh Unicorn
  engine per input. The deterministic streams are checked separately.
  Each driver has 45 s subprocess calls and a 180 s outer limit.
* **Process groups.** [test_process](../../../../tests/integration/test_process.py)
  and [the observer](../../../../tests/integration/process_execution.py) keep
  existing command owners, batch identities, deadline-specific operations
  and exclusive `guest-process.active`. Direct process helpers use
  30 s calls and specific negative probes use 10 s. [The inventory](../../../../tests/integration/process_inventory.py)
  requires 27 ordinary methods, 162 subtests, 64 batches, 623 calls,
  146 products and 424 occurrences. Managed requires one method, 88
  subtests, 29 batches, 281 calls, 58 products and 206 occurrences.
  Keep 36 retirement records and ten managed families with 31 references
  and five mutations. The terminal digest follows cleanup and publication.
  Progress cannot complete a group. Release selects ordinary only.
* **Windows differential stages.** Separate [native.execute](../../../../tests/differential/native.py)
  and [ProcessOwner](../../../../tests/differential/process_owner.py) own
  bounded pipes, non-reaping observation, termination, direct reap and group
  retirement. Keep 180 s commands, shared 360 s native build allowance,
  10 s execution and separate 1 s cleanup. The Python reference and
  comparison path stays at four hosted workers. The prior 81/82 Release
  failure and 18 serial observations keep their original meaning.

## Scheduling, verification and authority

| Obligation | Watchdog s | Research target s |
|---|---:|---:|
| Dev console, Dev/Sanitize/Release executable | 180 each | 144 each |
| Sanitize console | 300 | 240 |
| Ordinary / managed / cumulative | 95 / 65 / 160 | 75 / 50 / 125 |
| Release ordinary | 95 | 45 |

Use three build workers and 3/2/1 Dev/Sanitize/Release CTest workers.
Dev fixtures reserve two slots with cost 8, build_config two with Dev
cost 350, provisioning and cpp_style one each. Sanitize guest_image
reserves two. The compilation summary runs serially. Nested CTest is
serial. No mutual lock serializes the two executable suites. The
`guest_process` lock protects the two process groups, and `lift_cli`
serializes the [three lift groups](../../../../tests/integration/lift_inventory.py)
at 75/55/50 s, cumulative 180. CI.5 preserves 27 cases, 244 subtests
and 528 direct launches. Fixture preparation, queuing and forced cleanup
are separate from summed suite budgets. Hosted Dev/Sanitize/presets job
limits are 55/65/40 minutes.

The [native action](../../../../.github/actions/native-test/action.yml)
owns clean job inputs, offline orchestration, diagnostics and artifacts.
The wrapper refuses an active marker and uses 1 MiB per CTest output
limit on both outcomes. Preflight checks full configuration and command
identity. The Python oracle requires unique successful mandatory entries
and rejects truncated output. Lift and process additionally validate
ordered method records. Console and executable currently lack equivalent
generic method receipts. Process validation also indexes native_executable
arguments, so removing that registration affects a separate contract.
[host_evidence](../../../../tools/host_evidence.py) reopens configured
tests, full JUnit, products, archives, host and run identity, retirement
and memory artifacts. Presets retain their own Release and Xcode checks.
The [workflow](../../../../.github/workflows/ci.yml) supplies producer-bound
inputs to the independent references and regression gate. Neither this
inventory nor a diagnostic XML can supply any missing producer.

## Companion and neighboring obligations

[Stack](../../../../tests/integration/test_stack.py) owns 16 StackTests
methods. [Image](../../../../tests/integration/test_image.py) has 31
ImageTests methods plus two from [ImageScaling](../../../../tests/integration/image_scaling.py).
Both use GuestExecution class cleanup and their own inspect, variants,
harness objects and links. Preserve stack/register expectations, malformed
and trap cases, image section, mapping, rebasing, loader, scaling and
relocation observations, including deterministic duplicate emissions.
The shared run helper uses 30 s, explicit traps 15 s and direct image
negative probes include 10 s calls. The Dev [registration](evidence/dev.inventory.json.gz)
supplies separate stack.exe and image.exe PEs, both harness objects and
`FORGE_TEST_LIFT_CONTRACT`. Both tests have 180 s outer deadlines and
no mutual exclusion with console. Their JUnits cannot establish method
completion on timeout. Treat them as independent obligations in any
scheduling change. Retain the separate portable, object, startup admission,
readiness and external comparison paths in test_executable.py. The two
threatened selections exercise only the three named classes above.
