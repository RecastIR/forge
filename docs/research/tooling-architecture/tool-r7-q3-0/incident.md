# Allocation identity and interruption record

## Producer boundaries

| Role | Commit | Tree |
| --- | --- | --- |
| Consolidated `codex/tool-r2-r3-base` | `5419b91e1f55d9ddf07887530ccdb79bff8d933e` | `de679255adce3be304d37a1d87499282757c84c9` |
| [Q2a.1 publication, #131](https://github.com/RecastIR/forge/pull/131) | `34a43514a4b8d774e028652659b0795d902029e2` | `de679255adce3be304d37a1d87499282757c84c9` |
| Main reference | `827e96d753a96bbbc25a75735c802431c7b38947` | `1a8e011a2ca33e5c1f74166d0cd1848b9e563124` |
| [#132 record](https://github.com/RecastIR/forge/pull/132) | `398bf64ac5d9f8dd2902647c8c1329d9bebeaa15` | `be16b62e648c4bc9f4f44d5f39d9097a9c76abda` |
| [#129 subject](https://github.com/RecastIR/forge/pull/129) | `7f29434e5780cad7e36ef69deb12dcde00f3ceba` | `ac930a5602dbf746ff027a82fde52b8256f9fc37` |

The tooling merge parents are `d2b5e9850d423aacb5df9c34719a29a76c9d3e6c`
and the Q2a.1 publication in that order. R7 `8671c2e`, BUILD.1-V.2
`172649b`, Q1a `f8845b7` and Q2 `87512e6` are candidate ancestors,
absent from #129 ancestry. Main, #129 and #132 each share merge base
`d162439b4e30b2feffe8c388c75e24e6527afcff` with the candidate.
The #129 test merge `58cb82a6ef83806f4605e01aff624c53b8fa6950`
has main and #129 as parents and the #129 tree. It was a comparison
identity. #132 descends from main with documentation-only changes.

The [source ledger][sources] separates the F1 product revision `fd30bef`,
1b publication `7296568`, frozen adapter `bc37903` and corrected adapter
`6929490`. The final publication commit did not run the experiment.
The acquisition names `87512e6` as a separate Q2 operation checked
before admission. The diagnostic used its own shell and CTest invocation.

## Exact private allocation

The A2.REC.2b.1c operator's shell in the registered
`codex/a2-rec2b1c-native-scalability` worktree created
`build/tmp/rec2b1c` (`$WORK`). This is the original diagnostic root.
The full public [start record][start] has SHA-256
`4c7c79135dfc189c2cefbcaae941da4b611d22d1d0872fe98f6bdf800a141ce3`.
Its allocation field and the distinct Dev run in [context][context] and
[outer timing][times] identify the operation without republishing private
claim contents. The original `active` equals that start record byte for
byte. The physical `$WORK/cohorts/dev` cache points back to the #129
source and that exact build directory. A relative path in #129 or in
the tooling checkout would identify a different location.

## Ordered lifecycle

Times are seconds from the [acquisition][start] at 2026-12-13
21:52:29.198754 UTC, rounded from the monotonic clock. The original
[plan][plan], [operator account][execution], [observations][raw] and
[end record][end] supply the evidence.

| Offset | Directly supported observation |
| --- | --- |
| 0 | The operator checked the task limit and Q2 retirement records, recorded one Forge task and copied the start record into `active`. The launcher used a private reservation. Its preflight covered cooperating owners only. |
| 2.199–3.606 | Dev hello minimal passed two launches. At +5.323 the second preflight sample preceded a filename comparison refusal. The shell wrote `dev-probe` to `stopped` after the refusal. The method had not started. |
| 63.026–138.110 | The corrected prefix check retained the refusal and original clock. Dev detailed made two launches in one method, then two Sanitize methods made 20 launches each, then two main methods made two each. Six methods, 120 commands, 44 focused #129 and four secondary main launches. No repeated slot. |
| 221.663–249.121 | Preparation and pre-run samples bound the cache-only Dev setup. Eleven copied products matched after failure, six with earlier recorded hashes and five with local provenance only. The reader checked 89 configured tests. |
| 249.121 | From #129 the shell invoked direct Debug CTest with three workers. Fixture #51 passed in 5.70534 s with two linker warnings. Its 298 PE hashes matched the retained set. |
| During CTest | The [verbose log][log] shows #80 `native_console`, #81 `guest_stack` and #82 `guest_image` dispatched before any timeout. Each occupied one slot. Four aggregate samples give no child status. |
| First reported watchdog | Console is the first printed timeout. [JUnit][xml] records 180.104 s for each of the three. The last visible console success was `test_embedded_abort_result`, number 25 of 53. Stack and image have empty JUnit output. Neither the first actual expiry nor a particular in-flight child can be identified. |
| 434.955 | CTest returned 8 after 185.834 s of outer elapsed time. `--stop-on-failure` inhibited new dispatch. All selected companions had started. The shell saved the exit, wrote `halted`, copied it to `watchdog` on a timeout match, sampled again and returned 8. |
| 540.422 | The operator verified the preserved claim and failure markers and wrote the stop record. Initial collection ended with descendants unconfirmed. Offline packaging and review followed separately. |

The original [invocation][context] used `--test-dir $WORK/cohorts/dev`,
`-C Debug`, `--output-on-failure --verbose --no-tests=error --stop-on-failure`,
1 MiB passed and failed output limits, `--output-junit $WORK/dev.xml`
and `-R ^(native_console|guest_image|guest_stack)$`. The fixture was
automatically added. The external shell record corroborates command
ordering. No recorded family cancellation, signal result, exclusive
descendant wait or later claim release accompanies the [LastTest log][last].
The exact internal CTest termination sequence is unavailable.

The first failed cohort consumed one unpaired baseline attempt. There
were no treatments, completed comparison pairs, subsequent Sanitize
suite or qualifying receipts. The allocation ended at 540,421,587,625 ns
of 3,600 s. The remainder is unavailable. No retry or extension.

## Obligation ledger

The original [registrations][registration] and [driver inventory][inventory]
establish responsibilities. An inferred possible child family does not
establish a live child. Terminal evidence below describes what would
support settlement, without requiring later receipt formats retroactively.

| Original owner and resource | Acquisition and last trustworthy observation | Required terminal evidence | Available evidence and disposition | Permitted authority |
| --- | --- | --- | --- | --- |
| Diagnostic shell, exclusive allocation and clock | Start copied to `active`, same bytes at inspection | Owner settlement of delegated work and explicit release | Stop confirmed, release absent. Quarantined | Original owner with continuous authority, otherwise maintainer-directed operational recovery |
| Six focused Python unittest invocations and observer | Traces bind both adapter revisions and launches | Normal method end, command collection and monitoring teardown | Successful method records, stream checks and monitor release within the focused scope. No cohort credit | Original driver only |
| Operator, configuration, copied binaries and logs | Physical cache, product ledger, pre/post hashes, failed XML and logs | End of all writers, preservation and owner disposition | Export matches, future writer absence unproved. Preserve everything | Evidence custodian, no reclamation |
| CTest fixture generator and tools | Setup #51, generator subprocesses and fresh PEs | Successful setup with expected products | Pass and fixture set verified. Limited to setup | Original fixture owner |
| Shell waiting on CTest | Timed command, terminal status 8 | CTest return and status collection | Observed failed return. Direct invocation complete | Original shell |
| CTest owning three direct Python tests | Starts #80–82, three timeout results | Per-test termination and consumption under CTest control | Direct results reported. Separate wait and cleanup details unavailable | Original CTest invocation only |
| Console `Workspace`, programs, pipes and per-test directories | 25 successes, then no complete stream | Direct subprocess outcomes, stream collection, descendant retirement and unittest cleanup | No terminal ledger for interrupted work. Unconfirmed | Original script and delegated owners only |
| Stack `GuestExecution`, class workspace and harnesses | #81 started with stack fixture | All child terminals and class cleanup | No method terminal or teardown record. Unconfirmed | Stack driver and delegated owners only |
| Image `GuestExecution` and scaling cases | #82 started with image fixture | Independent child terminals and class cleanup | No method terminal or teardown record. Unconfirmed | Image driver and delegated owners only |
| Delegated Forge, LLVM, compiler, linker and emitted program families | Driver sources permit nested operations. Exact outstanding set unknown | Continuous attribution through final consumption and required family retirement | No complete family inventory or terminal evidence at interruption | Original waiters only. Never act on archived numbers |
| `native_executable` suite | Planned Sanitize companion set, never dispatched | None for an unstarted suite | No suite acquisition. Earlier focused calls remain distinct | No recovery action |

The [console driver][console] uses unittest cleanup and synchronous
subprocesses. [Stack][stack] registers class cleanup, which [image][image]
inherits. An outer interruption can prevent both waiting and teardown.
The focused observer borrowed call state. It had no wait or signal role.
Console program calls generally use 10 s and its command helper uses
30 s. Stack and image share a 30 s helper, with 15 s trap probes and
10 s image negatives. These timeouts depend on a functioning parent.
The interrupted scripts left no independent command or teardown
transcript. An EOF or a parent return could not discharge that gap.

## Other owners and applicability

| Owner or earlier producer | Scope and present disposition |
| --- | --- |
| [R7 managed CTest](../tool-r7/README.md#quarantine-contract) | No managed provisioning, authenticated handoff or sealed worker here. Directory exclusion or a returning CTest cannot retire test descendants. |
| [Q1](../tool-r7-q1/README.md) and [Q1a](../tool-r7-q1a/README.md) | No qualification trial, dual claim, reserved wait or v3 family trace. No later sampler can reconstruct missing identities. |
| [Q2](../tool-r7-q2/README.md), [Q2a](../tool-r7-q2a/README.md) and [Q2a.1](../tool-r7-q2a1/README.md) | Differential invocation, command retirement, scratch and artifact checks apply only to their scheduled producers. No differential owner ran this CTest cohort. |
| [BUILD.1-V.2](../../compilation-units/integration/README.md) | Go command ownership and v5/v3 validation are separate. No BUILD capture or group assignment here. |
| [Earlier Dev guest owner][guest] | Separate #129 worktree. [Original Dev][prior] failed 85/89 including console and ordinary process timeouts. The ordinary marker still binds the [retained progress][progress]. Operation 558 in `test_store_then_faulting_load` has a launch at 94.451423 s and no returned event. The managed group refused entry. Require original command settlement, cleanup and owner release. Keep this claim unresolved and the build quarantined. |
| [Earlier Sanitize][prior] | 88/89 with configuration failure. No active marker observed at its preset root. Preserve the failed producer. No inference of complete retirement from absence. |
| [Earlier Release differential][diff] | 81/82 passed. The baseline `memory_or32rm` timed out. Its own receipt records direct reap and group empty. This is case-specific cleanup. Preserve the failed producer, stopped archive and later 18 serial observations. No reuse or host clearance credit. |

The `guest-process.active` contract belongs to the scheduled process
groups. Neither stack nor image is such a group. The earlier guest
marker cannot be removed by a trial, differential or managed owner.
For unresolved rows only [operational recovery and review](README.md#clearance-predicate)
can restore eligibility if original proof remains unavailable.

[sources]: https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/integration.md
[start]: https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/evidence/start.json
[context]: https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/context.json
[times]: https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/evidence/dev.ctest.time
[plan]: https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/plan.json
[execution]: https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/experiments.md
[raw]: https://github.com/RecastIR/forge/tree/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/evidence
[end]: https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/evidence/end.json
[log]: https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/evidence/dev.ctest.log.gz
[xml]: https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/evidence/dev.xml.gz
[last]: https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/evidence/dev.LastTest.log.gz
[inventory]: https://github.com/RecastIR/forge/blob/398bf64ac5d9f8dd2902647c8c1329d9bebeaa15/docs/research/application-workloads/a2-rec2b1c/inventory.md
[registration]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/tests/CMakeLists.txt
[console]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/tests/integration/test_executable.py
[stack]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/tests/integration/test_stack.py
[image]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/tests/integration/test_image.py
[guest]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/tests/integration/process_execution.py
[prior]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/validation.md
[progress]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/old-progress.json
[diff]: https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/differential/README.md
