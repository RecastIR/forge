# CPU.3c reference isolation, independent execution and architectural observations

## Baseline and current acceptance

Implementation starts at `20b0d8d984ec8a35e253c034d59194d252bf93bb`, including
merged [CPU.3b/CPU.3b.1 PR #68](https://github.com/RecastIR/forge/pull/68).
Windows x64 to macOS ARM64 remains the sole target. All changes are test,
qualification, evidence and documentation changes; production admission,
instruction semantics and guest-state ownership are unchanged.

**Hosted acceptance is not met: both retained runs failed; final-head validation
is pending.** PR #68's merge does not discharge its
outstanding successful hosted named-claim acceptance. The two original names
remain mandatory, with five new bounded observation names added. A failed
Windows reference producer or any missing required configuration still fails
the ordinary regression and qualification gates. The unrelated Windows process
completion reliability issue is outside CPU.3c; its actual outcome remains
visible rather than being waived.

The original CPU.3a six receipts, capture ledger, support/source inventory,
supplemental report and producer replay remain unchanged. New independent
captures use v2 input/receipt identities and the same immutable seven case
definitions; they do not overwrite the original captures or infer current
qualification from historical success.

## Decisions and implementation

### Reference isolation and baseline/O2 parity

The [reset audit](cpu3c-reference-reset.md) establishes which state the original
ordinary Unicorn runner retained and compares four reset choices on identical
inputs. **Fresh emulator per input** is selected. The private helper initializes
all integer GPRs, RFLAGS, stack contents, permissions, return sentinel and entry
address; no emulator, hook, translation cache or completion status survives the
invocation. The reference enforces the exact return address, final RSP,
instruction budget and elapsed-time limit.

Fifteen original real-Unicorn isolation controls qualify repetition, reversed/permuted
order, register/flag/DF/stack isolation, earlier unsuccessful invocations,
wrong completion, wrong stack position and budget exhaustion. A sixteenth
control verifies immediate engine release with cyclic GC disabled. The original
four-register reset retains deliberately modified state in the controls. This
is a test-infrastructure finding, not a claim that an existing admitted case
was already miscompiled.

The ordinary `differential` CTest now executes the reference before lifting and
compares both baseline and O2 native outputs against identical guest bytes and
inputs. Existing CTest identity, enabled fixtures and native Dev/Sanitize
responsibilities are preserved. Both configurations explicitly use `llc -O=2`;
baseline means verified unoptimized **IR**, not unoptimized machine code.

### Independent input preparation and reference capture

The existing [pilot](guest-instruction-qualification/pilot.py) gains an
independent mode. Its preparation stage produces and validates the EXE and
sibling DLL before a Forge target execution is attempted. The seven original
register/local-stack bodies are exactly bound to their reviewed source and
encoded bytes. The image relation also validates exports, unwind ranges,
entry context, section permissions and the absence of imports, relocations,
TLS, DLL initialization or image-relative dependencies. Identical bytes alone
are not accepted as an arbitrary executable/DLL equivalence argument.

Windows reference execution consumes these prepared inputs, without reading
or requiring a successful Darwin capture. Baseline, O2 and Unicorn retain
separate actual outcomes. A failed lift or target stage cannot manufacture a
later result, remove a completed reference or erase another failure. Invalid
provenance prevents execution.

The existing execution-evidence owner validates commands, their input/output
streams and exit outcomes, stage ordering, artifacts, toolchain/host identities
and source applicability for both successful and unsuccessful captures.
The [independence report](cpu3c-reference-independence.md) describes this
extension and its bounded failure controls.

CI runs input preparation and the ordinary/injected target batches inside the
existing `macos-dev` allocation. The existing `windows-integer-reference` job
runs the independent capture before its unrelated Windows probes, and can run
when prepared CPU inputs exist even if the target failed. Artifact publication
depends on input preparation, not target success. No native job or macOS
allocation is added.

The deliberate control fails `forge-baseline/cpuq_alias8/codegen`. It must
retain the exact failed stage, independently completed O2 and Unicorn
executions, and a separately completed Windows reference. The control is
explicitly labelled; it is not a discovered production miscompilation.

### Minimal architectural observations

Five new ordinary cases reuse `integer_driver.c`, the decimal-pair native
harness, fixture builders, independent Wine capture and the existing
baseline/O2 differential machinery. The [observation report](cpu3c-architectural-observations.md)
records complete initial vectors, encoded bodies, exact projections, helper
effects and native-x64 controls.

| Ordinary case | Exact core | Newly observable effects |
| --- | --- | --- |
| `observe_add_byte` | `ADD CL,DL`, `00 d1` | Byte result, entire RCX including preserved upper bits, entire RDX source, initialized R8, CF/PF/AF/ZF/SF/OF |
| `observe_mov_ah` | `MOV AH,DL`, `88 d4` | Entire RAX after AH write, preserved source RDX and initialized R8, six incoming arithmetic flags |
| `observe_mov_ax` | `MOV AX,DX`, `66 89 d0` | Entire RAX after AX write, preserved source RDX and initialized R8, six incoming arithmetic flags |
| `observe_mov_eax` | `MOV EAX,EDX`, `89 d0` | Entire zero-extended RAX, preserved source RDX and initialized R8, six incoming arithmetic flags |
| `observe_shr_dword` | `SHR EAX,CL`, `d3 e8` | Entire RAX, preserved RCX count source and initialized R8, defined/preserved CF/PF/ZF/SF |

Each vector runs four projections with identical relevant initialized state.
Only the private projection selector differs. Flags are captured before
projection selection changes them; the destination is saved before LAHF changes
AH. This is ordinary guest code, with no instrumentation of Forge's production
execution state or forced state materialization. Ordinary baseline/O2 pipelines
optimize the actual projected code. The claim covers this short sequence and
does not infer an unobserved interior snapshot or certify its helper instructions.

MOV aliases remain three separate claims. SHR includes effective counts zero,
one, two and 31, with raw masked-zero counts 0/32/64/96 and different incoming
flag patterns. Full RAX observations include the x64 dword zero-extension effect
even for a masked-zero count; preservation applies to the 32-bit destination and
incoming defined flags. AF/OF remain unresolved under the existing dynamic-count
flag-availability rules. Those rules were not widened.

The new slice does not establish full non-destination-state, DF, arbitrary
stack/memory effects, exceptional state, all register assignments or other
encodings. Existing register-state harnesses were evaluated; no new authoritative
state representation, public CPU context, suspension/resumption interface or
runtime owner was introduced. No new CPU.2/EXEC observation boundary is required.

### Qualification integration

The existing companion now contains **15 claims, 96 obligations and seven active
ordinary observation contracts**. The original instruction claims retain every
required baseline/O2/Unicorn/native-Windows configuration and every unrelated
unresolved/deferred obligation. New ordinary configurations add requirements
for observed effects; they never substitute Wine for required Windows evidence.
Initialized source/R8 witnesses have narrow explicit obligations, while complete
non-destination-state preservation remains unresolved.

Five separate observation claims cover only the new projections. They can qualify
without promoting the enclosing instruction. Fresh incomplete, failed,
unavailable, stale or incompatible evidence cannot satisfy the named gate.

The original v1 ordinary contracts remain immutable. Explicit v1-to-v2 transitions
bind changed shared build/shape registration for the original two observations;
five initial contracts bind the new assembly, initialization/projection helpers,
input/expected-stream owner, independent arithmetic review, native/reference
observer and transitive build/comparison sources. Exact previous/replacement
digests and reasons are in the existing baseline. These are review requests,
not automated assertions of maintainer approval.

`qualification.py --independent-inputs ... --independent-receipt ...` uses the
same evaluator after the pilot's owner validates inputs and each actual receipt.
It reuses case-definition identities with distinct fresh producer/receipt
provenance, and does not load historical success as a fallback. Duplicate
configuration captures are rejected. Deliberate control completions retain their
raw successful execution status but supply no additional positive semantic
qualification. The original target failure remains failed with an independently
passing Windows reference.

## Validation and retained observations

| Check | Local outcome |
| --- | --- |
| Real Unicorn 2.1.4 reset/isolation and lifetime controls | 16 passed |
| Native x64 original architectural projections | 168 observations, all exact |
| Actual assembled observer mutation controls | Seven detected, each affecting only its intended projection |
| Independent arithmetic/manifest/comparator controls | Five tests, including 13 specific scalar mutations |
| Independent provenance/orchestration/execution controls | 50 passed |
| Qualification/contract and baseline-transition controls | 74 passed |
| Evidence adapter and independent failure-accounting controls | 52 passed |
| Coverage and named hosted-acceptance controls | 47 passed |
| Manifest / fixture shape / reference runner controls | 6 / 26 / 17 passed |
| Differential infrastructure | 50 passed; one existing filesystem-specific control skipped |
| Provider-pair / fatal reference controls | 22 / 15 passed |
| CTest qualification tooling controls | Four passed |
| Existing BUILD summary/evidence controls with timeout diagnostics | 157 passed |
| Original CPU.3a.1 historical evidence validator | 27 passed, zero skipped |
| Historical evidence revision / multi-image retained evidence controls | 21 / 12 passed |
| Hosted native macOS ARM64 baseline/O2 function comparisons | Passed in Dev and Sanitize in run 410; unavailable on the local Linux x64 host |
| Required native suites and hosted named acceptance | Run 410: 58/59 CTests passed in each producer; BUILD timeout prevents suite and named-claim acceptance; final-head validation pending |

Local `make format-check` stopped because CMake is absent. `make lint`,
`make test CONFIG=Debug` and `make sanitize` stopped at their explicit
unprovisioned-preset checks. These are unavailable toolchain checks, not passing
build, lint or sanitizer results. Python 3.9 syntax, JSON/workflow parsing,
unchanged hosted job/runner assignments and `git diff --check` passed.

The new independent research CTest requires the original pilot's Python 3.10+
catalog. It returns 77 on Python 3.9; the ordinary structural tools retain their
3.9 floor. Hosted native execution is pinned to Python 3.12 and requires this
CTest to execute, so a skip cannot satisfy native acceptance.

The [native-x64 receipt](cpu3c-architectural-observations-linux.json) binds the
original and mutated sources, every observed output, compiler/assembler/harness
identity, commands and complete disassemblies. It is supplementary observation
validation, not the macOS target or Windows/Wine qualification result. The
[initial reset measurement receipt](cpu3c-reference-reset-measurements.json) and
[hook-free follow-up](cpu3c-reference-reset-followup-measurements.json) bind the
reset strategies, exact original input order, tools and their distinct published
source identities.

No production semantic defect was discovered in these local observations.
Any hosted semantic mismatch must remain a failed case and receive a separate
implementation correction record; it must not be repaired or removed silently
in this infrastructure change.

### First hosted attempt: preserve the failures and independent reference

[Run 405, attempt 1](https://github.com/RecastIR/forge/actions/runs/48086312518)
tested PR head `5069371c41488aeb38ea6f8e844b14395219b6e0` at the actual merge
checkout `d348c54c19a6338cb6e644e839487b1f881af1dd`. Linux quality and all
174 Wine reference cases passed. The five new fixtures account for ten
Debug/Release reference receipts and 336 exact scalar observations; their
complete PE bodies and identities are reviewed in the observation report.

The [Dev job](https://github.com/RecastIR/forge/actions/runs/48086312518/job/147550495773)
passed 57 of 59 CTests. `compilation_scalability_summary` timed out at
30.0181 seconds and the strengthened `differential` timed out at 180.485
seconds. Both timed-out processes had empty diagnostic output; neither
reported a semantic mismatch. The separate `native` baseline/O2 test passed in
12.5445 seconds. Reset, architectural-observer and independent-reference CTests
passed in 0.272707, 0.112383 and 1.67568 seconds respectively. These successes
do not discharge either timeout. The unchanged BUILD summary test uses a
temporary synthetic Git repository, so a cold fetch of main's historical objects
does not explain its empty first-test output.

Because the native suite failed, its required tested-product `producer.json`
was not issued. Independent preparation nevertheless completed in 4.237614
seconds and published validated inputs. Both ordinary and control target
captures retained 464 completed Unicorn observations, zero native commands and
14 native case/configuration outcomes marked `not-run`. Their whole-receipt
validation rejected the missing target-tool setup. Those original diagnostics
are preserved unchanged; no native target execution or successful injected
code-generation control is inferred from them. In particular, the requested
failure injection was **not reached**.

The separate
[Windows reference job](https://github.com/RecastIR/forge/actions/runs/48086312518/job/147561684377)
completed all seven cases and **464 observations** in 3.687 seconds despite
the failed Dev job. Its receipt passed the existing full input/context,
committed-source, command, observation and artifact validators. Windows Server
2022 x64 and Python 3.12.10 are recorded in that receipt. This establishes
reference execution independent of a failed native producer; it is not the
required deliberate target-stage-failure experiment or passing qualification.

The Dev environment recorded macOS 26.7.2 on ARM64, Xcode 26.6, Apple Clang
21.0.0, SDK 26.5, LLVM 23.1.5 and Python 3.12.10. The fresh reset helper measured
0.053643 seconds per 96-input batch on that host. That measurement, together
with the successful ordinary native test, does not justify treating a
180-second differential timeout as expected overhead.

The [Sanitize job](https://github.com/RecastIR/forge/actions/runs/48086312518/job/147550495835)
also passed 57 of 59 CTests: `differential` repeated the 180.02-second timeout,
and the unchanged `runtime_contract` returned failure with its guest-thread
lifetime-contract diagnostic. No AddressSanitizer report or individual failed
predicate was emitted. The BUILD summary test passed in this producer. The
runtime failure is an unresolved existing runtime-test result, not an
established instruction defect or a reason to alter production semantics here.
The preset job was cancelled while queued and supplied no analysis result.

The regression gate correctly failed. All seven required named observations
remain failed/incomplete because native ordinary-suite evidence is missing,
despite validated Wine references. The independent reports rejected the original
unstructured target-setup receipts. CPU.3b.1's two named obligations remain
outstanding. The Windows job's successful independent capture did not execute
its unrelated existing reference probes, whose prerequisite tested Dev product
was unavailable; their missing evidence is preserved by the gate.

All six original downloaded ZIP digests were verified before extraction and
retention under `guest-instruction-qualification/evidence/`. Readable JSON copies
preserve the exact archive-member bytes, including the Windows receipt's CRLF.
The original CPU.3a ledger and receipts remain unchanged.

| Artifact | ID | ZIP bytes | SHA-256 |
| --- | ---: | ---: | --- |
| `cpu3c-reference-inputs-a1` | 16181511728 | 12,608 | `aaaad767c4de21ef5b982bb70ec0960259a1ab7f1526b1c769766c0dabf938b3` |
| `cpu3c-target-outcomes-a1` | 16181581645 | 8,754 | `bd0b5a2126e041b461a62c43364ea8327f755b367222a7bdc288bcb7c56494a0` |
| `cpu3c-windows-reference-a1` | 16180878988 | 3,515 | `ca336a789810122049adba69d845e77d834ecdf7ff194e22b5dea504363eea45` |
| `native-diagnostics-dev-a1` | 16179638992 | 56,592 | `23ac2ab15bfe45daedd2eeedbc0d79249e3c59bc13cf831646af1e8cf664fe3f` |
| `native-diagnostics-sanitize-a1` | 16182109395 | 57,524 | `d24a0a3134dbbef63b73f4115031fa9528de6889334f393702cf7549d9e0d990` |
| `regression-coverage` | 16182808088 | 137,790 | `b71386c9cac6666350604b2a2c846484e58fb6b35b4729e65722041035e885af` |

The retained filenames use the prefix `cpu3c-run405-`; the Windows readable
receipt is `windows-cpu3c-run405-a1.json`. The ordinary and unreached-control
receipt hashes are respectively
`4be7d65b6ad103a1e30eab09a478a21a87151b0ec2bf68ef822114c1ff03c5b9`
and `a151a94b9b43d2048639e26ff7629b0b8313e8dbc7888b394bc550768e427fe8`.
The completed Windows receipt hash is
`cf7266511b1d2de5371e5ce11716c4693491641b99e1d48e59d1f851d26f3ac9`.
The producer checkout remains distinct from any follow-up implementation.

The follow-up records a missing tested producer as an explicit unavailable setup
dependency, with no native commands or observations. Ten added controls require
that distinction and reject invented native results, artifacts, producer identity
or an unexecuted injection. The ordinary differential driver now flushes each
reference-batch start, retains separate batch timing rows in existing diagnostic
artifacts, and emits a diagnostic traceback at 150 seconds if stalled. It keeps
the 180-second CTest limit, all 9,520 inputs, fresh instances and both native IR
comparisons. Timings stay outside deterministic behavioral output. No BUILD
test or production instruction behavior was changed to address the first run.

Inspection of the pinned Unicorn Python binding then established a concrete
resource-lifetime issue in the new completion hook: ctypes callback cycles
retained retired engines after `hook_del` until cyclic garbage collection. The
follow-up reserves an unmapped completion page and validates RIP/RSP without
registering a callback. All 16 real controls pass; an eight-call weakref control
with cyclic GC disabled establishes immediate engine release. A separate local
9,520-input campaign completed correctly in 6.327 seconds with zero retained
engines. This fixes the demonstrated retention, while its causal relationship
to the hosted timeout remains unproven until the next run. The initial committed
measurement receipt is retained unchanged and labelled with its original hook
implementation; fresh hosted measurements will describe the updated helper.

A final comparator-path review found that the independent Unicorn wrapper kept
a failed status but discarded an already captured mismatching observation. The
wrapper now retains its raw output, exit status, observation count and boundary
metadata, and labels the actual difference `semantic-mismatch`. A direct
wrapper control uses the real comparator and verifies that both the reference
mismatch and an earlier target failure survive; complete qualification remains
rejected. This is a diagnostic-retention correction, not an instruction-semantic
failure or a change to the comparison policy.

### Follow-up hosted attempt

[Run 410, attempt 1](https://github.com/RecastIR/forge/actions/runs/48095251672)
tests PR head `0e090d51f4f337fb4c48fb757d76d7e89a2225ac` at actual merge
checkout `739317360b467ab867bfc66e6315d80637b33b00`. The source predates
the final comparator-retention correction described above. Its
[Sanitize job](https://github.com/RecastIR/forge/actions/runs/48095251672/job/147582022021)
passed 58 of 59 CTests with zero skips. The only failure was the unchanged
`compilation_scalability_summary` timeout at 30.0192 seconds, again with empty
test output. `runtime_contract` passed in 5.09148 seconds.

The strengthened `differential` passed in 30.7319 seconds, retaining all 35
cases and 272 inputs per case. Its deterministic output separately records
9,520 fresh-reference observations, 9,520 baseline comparisons and 9,520 O2
comparisons. All 35 reference batches have paired start/completion records;
their elapsed times sum to 4.156568 seconds, with a median of 0.114518 seconds
per 272-input batch. The separate formula-backed `native` passed in 27.5988 seconds;
`codegen` passed in 16.7119 seconds. Reset/lifetime controls, architectural
controls and the 49 independence controls present at that source passed in
0.369608, 0.111649 and 1.41594 seconds respectively. The reference timeout did
not recur after the hook-lifetime correction; this run is not an isolated
performance experiment establishing the cause of the earlier timeout.

The full Sanitize CTest invocation took 1,061.56 seconds. Its suite failure
still prevents a tested Sanitize product and the downstream ordinary comparison
from being issued. Passing individual CPU tests does not turn that producer
or the overall qualification gate into a pass. The
[preset job](https://github.com/RecastIR/forge/actions/runs/48095251672/job/147580485320)
passed the Release/Xcode configurations, their fixture/CLI checks, layout checks
and macOS static-analysis gate. Its exact producer and analysis records are
retained separately; it is not a substitute for the failed Sanitize producer.

The [Dev job](https://github.com/RecastIR/forge/actions/runs/48095251672/job/147582021938)
also passed 58 of 59 CTests, with the same sole BUILD timeout at 30.0133
seconds and empty output. Its complete suite took 501.10 seconds. The
`differential` passed in 16.3858 seconds, including all 9,520 fresh-reference,
baseline and O2 observations; reference batch durations sum to 3.507432 seconds.
The separate `native` and `codegen` tests passed in 13.5919 and 6.77285 seconds.
No semantic mismatch was reported by either native producer.

Both target pilot captures correctly retain `target_setup.status=unavailable`
for the missing tested Dev producer. Each preserves 464 completed Unicorn
observations, all 14 native case/configuration rows as `not-run`, and zero
native commands or artifacts. Full owner validation now accepts these as
valid incomplete captures, while `--require-complete` rejects them. The
requested code-generation failure injection was again not reached, and
`--require-control` rejects it rather than counting a setup failure as the
deliberate experiment. The separately completed Windows capture contains all
464 observations and passes full payload/context and complete-reference
validation.

The existing evaluator and hosted regression gate preserve these distinctions.
The ordinary reference successes do not replace missing native Debug/Release
evidence, and all seven required named ordinary claims remain failed/incomplete.
The original two CPU.3b.1 hosted acceptance checks are still outstanding. The
Windows executable-reference job was skipped without a tested native product;
its absence is not hidden by the successful independent CPU reference job.

The BUILD summary still selects the same 157 tests from six unchanged test
modules at the run's source. Its first test creates a small synthetic Git
repository from unchanged BUILD producer/profile files; no CPU.3c fixture or
retained archive is consumed. A local instrumented first-test execution took
0.205 seconds and issued 78 Git subprocesses. The empty hosted output cannot
identify an import, a specific subprocess or another blocked operation. The
follow-up adds verbose test names and a one-shot traceback at 25 seconds to
the existing invocation, with all assertions, subprocess behavior and the
30-second CTest limit unchanged. All 157 tests pass locally with these
diagnostics. Its shared CMake identity is included in the pending observation
contract transition; the change does not repair or waive the BUILD failure.

The following original artifacts were digest-verified before retention. The
diagnostic ZIP includes the complete JUnit output and per-reference-batch
timings; the timing ZIP retains the producer's stage outcomes. Both retain
their original bytes under `guest-instruction-qualification/evidence/`.

| Artifact | ID | ZIP bytes | SHA-256 |
| --- | ---: | ---: | --- |
| `native-diagnostics-sanitize-a1` | 16187561687 | 59,912 | `65d997b037d09e86521282b7d068cca5348e927cb9e5292bcd6c85cfecc30393` |
| `native-timings-sanitize-a1` | 16187237287 | 19,144 | `ac107996f8ed85763228dc45ffaf6d6ae3c76ae51318b7f67483b481b1e4dfd3` |
| `quality-presets-a1` | 16188820750 | 4,480 | `4e759f77d57bc9f8d12413dadfb388ccf297bba42a4f1cd09cbfe9f6dd83de14` |
| `native-diagnostics-dev-a1` | 16189660863 | 58,971 | `edfec097332c76a91b89437cbb3fd7bea7067e63f578c1f4b7f3cd0cd08f5b8e` |
| `native-timings-dev-a1` | 16188636582 | 19,117 | `c21f54e6e256e5ea63d0a795cf409f2b514514727913993b6806fb3c3faaef7c` |
| `cpu3c-reference-inputs-a1` | 16188737725 | 12,611 | `75b8ff474d2d386a3da14aad24e2851d0a215873016e0a0b2aeb5de299f5d08e` |
| `cpu3c-target-outcomes-a1` | 16188428251 | 9,076 | `a2e4c6c427462158690f163dc15ac29c975bc0d10be9958e89fa305d4249c1a7` |
| `cpu3c-windows-reference-a1` | 16188546808 | 3,492 | `6512d1d216f31626041da2449d0e5a575f6d047189aff5f647f11c10372bc185` |
| `regression-coverage` | 16187828341 | 258,444 | `b95589d442dc9f5670f9417802d9d387f038dbadd838a441362d82341a1e27dd` |

## Measured costs and limits

| Operation | Observed local cost |
| --- | ---: |
| Current hook-free helper, 96-input batch, median of three | 0.060607 s |
| Independent fresh reset baseline, same follow-up batch | 0.068378 s |
| Context plus stack reset, same follow-up batch | 0.020641 s |
| Explicit GPR/flags/stack reset, same follow-up batch | 0.022265 s |
| Current reset comparison overhead, 96 observations | 0.000037 s |
| Current retained reset measurement record | 9,339 bytes |
| Initial helper with completion hook, original captured batch | 0.102166 s |
| Original x64 observer and seven compiled mutant controls, including harness compilation | 1.669892 s |
| Retained x64 observation/control receipt | 46,604 bytes |

The run 410 Dev host measured the same 96-input reset comparison with three
samples per strategy. The selected hook-free helper took 0.037963 seconds;
its final comparison took 0.000018917 seconds. The independent strategy
measurements separate the following components (independent medians need not
sum exactly):

| Strategy | Setup | Reset | Execution | Observation | Total | Mismatches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fresh per input | 0.037931 s | 0.001291 s | 0.015102 s | 0.003508 s | 0.059215 s | 0 |
| Legacy batch reset | 0.000198 s | 0.000613 s | 0.005653 s | 0.001204 s | 0.007775 s | 95 |
| Context plus stack reset | 0.000245 s | 0.000802 s | 0.006561 s | 0.001297 s | 0.009011 s | 0 |
| Explicit GPR, flags and stack reset | 0.000245 s | 0.003263 s | 0.006623 s | 0.001228 s | 0.011595 s | 0 |

The independent pilot's run 410 capture costs are separately recorded:

| Capture | Elapsed capture time | Recorded commands or reference batches |
| --- | ---: | ---: |
| Validated input preparation | 5.407612 s | 0.441989 s |
| Ordinary Darwin, target setup unavailable | 3.067982 s | 0.234528 s for 464 Unicorn observations |
| Requested control, target setup unavailable | 1.473536 s | 0.167647 s for 464 Unicorn observations |
| Native Windows reference | 3.047000 s | 0.625000 s for 464 observations |

Preparation commands separately measured LLVM identification (0.030893 s),
shared-object assembly (0.112121 s), EXE linking (0.278185 s) and DLL linking
(0.020790 s). Capture elapsed time also includes provenance validation and
wrapper work that these command timers do not separately attribute. The four
capture durations sum to 12.996130 seconds of work across producers, not
end-to-end CI wall time. Target translation, baseline/O2 compilation and native
pilot execution were **not attempted** and have no measured costs in these
receipts. The successful function-level CTest durations above cannot substitute
for those missing per-stage measurements.

The three original CPU capture ZIPs total 25,179 bytes and retain all 11 input,
reference and outcome files (136,010 uncompressed bytes). Including the
diagnostic, timing, preset and regression archives, the nine retained run 410
ZIPs occupy 445,247 bytes. Six readable record copies add 125,442 bytes.

The current local reset capture uses published producer
`0e090d51f4f337fb4c48fb757d76d7e89a2225ac`. These are separate bounded samples;
the before/after timing difference is not a controlled causal speedup estimate.
Rejected reuse alternatives are measurements, not qualified general reset
implementations. Hosted pilot receipts separately record assembly/linking,
translation, baseline verification, O2 optimization, native code generation,
execution, evidence size and total duration. Reset measurements also run inside
the existing Dev producer. No whole-ISA throughput or large-sequence estimate
is inferred from these small batches.

## Reproduction

Use the provisioned repository toolchain and exact current revision. The
ordinary CTests and existing hosted regression gate execute the new consumers.
The standalone controls also run locally:

```sh
python3 -B tests/integration/test_unicorn_reference.py
python3 -B tests/differential/test_architectural_observations.py
python3 -B docs/research/guest-instruction-qualification/test_independent_reference.py
python3 -B tests/differential/test_qualification.py
python3 -B tests/differential/test_qualification_evidence.py
python3 -B tests/differential/test_coverage.py
python3 -B tests/differential/qualification.py --structural-only --base-ref origin/main
python3 -B docs/research/guest-instruction-qualification/validate_evidence.py
git diff --check
```

Independent capture commands, exact outcome classes and retained failed-target
reproduction are documented in the [independence report](cpu3c-reference-independence.md).

## Memory and resource safety

Each reference call owns its emulator and mappings. The reserved completion
page remains unmapped; exact stop-address and final-stack checks need no Python
callback. Returned observations are copied immutable values with no borrow into
a retired engine, and the lifetime control verifies release without cyclic GC. Every batch gets fresh output directories, and
subprocess captures have bounded deadlines. The input validator bounds PE
metadata and function extents before reading source bytes. Existing native
harnesses own guest invocation state; scalar projections borrow no production
context and introduce no retained runtime state.

Python and native Linux observer controls are not sanitizer evidence. The
existing macOS Sanitize producer remains responsible for its instrumented
compiler/runtime/native suite, and its actual outcome must be recorded separately.
