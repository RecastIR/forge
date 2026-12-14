# Evidence and control results

The measured revision is `93cb27253d81787677b48e06f60c4bf9cf6ea442`.
Paths beginning with `checks/` or `tool/` below are inside the
[public evidence archive](evidence/checks.tar.gz). Times, PIDs and command
digests are invocation specific. No local observation is a hosted result.

## Retirement coverage

The [runner tests](../../../../tests/differential/test_differential.py)
include the [focused suite](../../../../tests/differential/test_retirement.py).
The matrix identifies observable boundaries. All rows passed, including
the expected refusals. [Harmless traces and historical replay](observations.py)
produce `checks/observations.json`.

| Control | Exercise | Observation |
| --- | --- | --- |
| Q2-C01 | natural trace and real startup shell | Exit 0, singleton, seal, one reap, ESRCH and release eligible |
| Q2-C02 | nonzero and signal traces | Original 7 and −15 preserved |
| Q2-C03 | writer trace and normal-exit writer controls | Leader 0 with two members, primary timeout while the pipe stayed open, no semantic result |
| Q2-C04 | timeout and retained descendant | Reserved group request, terminal drain and single bounded retirement |
| Q2-C05 | output limit and compound errors | Prefix capped, overflow remains primary even with denied cleanup |
| Q2-C06 | stop races natural status | Already observable 7 remains primary |
| Q2-C07 | constructor paused after acquisition | Registered child receives stop, same owner settles and releases |
| Q2-C08 | cancellation during wait and simultaneous close | A single consuming waiter, no released signal target |
| Q2-C09 | externally reaped owned child and authority changes | No signal on lost wait, fresh check also required for direct fallback |
| Q2-C10 | denied, empty, missing-leader singleton and duplicate membership | No confirmation, including after ESRCH |
| Q2-C11 | changed or disappearing sample and reap mismatch | Failure latches, earlier primary remains distinct |
| Q2-C12 | injected persistent second member | Deadline exhaustion remains an error after removal of leader |
| Q2-C13 | natural trace, earlier-failure and late-absence controls | ESRCH can confirm only a complete in-budget history |
| Q2-C14 | injected EPERM on the final probe following real zero exit | Exact matching output, infrastructure failure, one denied probe, no comparison |
| Q2-C15 | persistent occupancy | Probe only after consuming wait, bounded refusal |
| Q2-C16 | advancing clock, repeated stop and late ESRCH | First budget origin retained, no extension |
| Q2-C17 | repeated close and failed live reconstruction | Same receipt or inert refusal with no additional wait or signal |
| Q2-C18 | failing add and failing remove | No spawn on failed add, failed release blocks confirmation |
| Q2-C19 | missing retirement with valid bytes, real injected denial and campaign full batch | Comparison withheld and qualification refused |
| Q2-C20 | real two-worker selection with four queued cases, restart and negative-slot product | Only two launches, peer stopped, workers joined, reuse and transfer refused |
| Q2-C21 | replay accurately recorded denial | Diagnostic failure reconstructs from events without trusting summary |
| Q2-C22 | missing events, changed role, type, generation, registration, binding or verdict | Malformed success rejected |
| Q2-C23 | original SBB record against pinned predicate | Historical failure, zero fresh admissions |
| Q2-C24 | canonical result hashes bound to original native receipts and later aggregate | Four bounded workspace successes retained only under the prior predicate |
| Additional | changed membership at recheck, SIGCHLD prerequisite, group denial, pipe close, constructor exception, failed exec, wait loss, repeated descriptors, replaced marker, command history and publication controls | Failures stay restrictive. A newly sole terminal leader needs no further group request. |

The six focused Darwin traces used only small Python commands. Measured
cleanup from the recorded origin to release ranged from 0.099 to 13.135 ms.
These samples do not set a latency expectation. Open descriptor counts were
4 before and 4 after. The separate descriptor test also repeated successful
execution and missing-executable construction eight times. The denial
injection exercised a real runner, retained its partial result, verified
matching stdout, checked zero comparisons and proved that the next variant
and another invocation were refused. The two-worker control used the actual
pool and registration boundary, a launch barrier, one real sleeping peer
and a synthetic denial only on the owned probe. It does not infer a cause
for any historical errno.

## Omission sensitivity

[Omissions](omissions.py) ran each selected test in a fresh interpreter with
one exact source substitution in memory. All process creation, signals and
consuming waits are intercepted. The test kernel supplies the results. Each
of 11 intact tests passed. Each corresponding mutation caused exactly one
assertion failure at its intended boundary. Errors, skips, timeouts, an
unmatched substitution and unrelated diagnostics fail the harness.
`checks/omissions.json` retains argv, effective source hashes, expected text
and observed assertion text including multiline differences.

| Removed guarantee | Required diagnostic fragment |
| --- | --- |
| Exclusive waiter | implicit wait permitted |
| Reservation | wait before sealing or duplicate consumption |
| Authority check | operation after authority loss |
| Sole terminal leader | accepted extra member |
| Permanent seal | wait before sealing or duplicate consumption |
| Terminal consistency | changed sample ignored |
| Failure latch | earlier failure forgotten |
| Mandatory final observation | missing absence admitted |
| Restrictive EPERM | absence outcome misclassified |
| Closed admission | admitted after uncertainty |
| Summary reconstruction | contradictory summary admitted |

## Source bindings and compatibility

[Bindings](evidence/bindings.json) covers all 28 selections and both executable
identities. [Full membership](evidence/membership.json.gz) carries paths and
hashes. [Review](evidence/review.json) checks direct unions independently and
lists every dependent form. [Qualification](evidence/qualification.json)
retains old contract hashes, each reviewed-to-current difference, exact Q2
delta, dependent form IDs and the prospective per-contract hashes.
[Prospective inputs](evidence/prospective.json) are review candidates only.

| Selection | Q1a candidate | Q2 | Added or changed |
| --- | ---: | ---: | ---: |
| Reviewed | 1,934 | 1,937 | 22 |
| Guard files | 1,815 | 1,818 | 22 |
| Guard directories | 264 | 264 | 0 |
| Application | 1,813 | 1,816 | 22 |
| Ordinary applicability | 1,031 | 1,034 | 21 |
| Pilot | 846 | 849 | 19 |
| Worker compilation per target | 54 | 54 | 0 |
| Prospective common source map | 315 | 330 | See exact path changes |
| Active observation contracts already changed against reviewed catalog | 29 | 29 | All 29 have additional direct changes |
| Retained catalog entries | 459 | 459 | 0 |
| Form-to-observation links under review | 36 | 36 | 0 activated |

Three additions under existing directories are the reader, receipt fixtures
and focused retirement tests. The other 19 measured files changed in place.
The reviewed selection includes the unchanged 119 outside-guard files.
The expanded 1,997-file review adds research programs and the synthetic Adler test
outside the sealed producer. It does not alter the accepted selection.
The application source identity changed from
`916562c4b0b0c1741f71ed940f942318870a416e0b107be727f18b3688be267a` to
`dceb5b85956ce839b2d864c935c50db0fd2215863e68608e6df044fb9e04467a`. Launcher SHA-256 moved from
`81d4d52d26484f97e9f8ce3cda0cdaf95bfc81e407eba68f51c5e31c41bfcb3b`
to `c17d68b7c51f2577cb0c805688bff10a79ca85ed40259be9d373cd4742e7bf1e`.
The launcher build embeds the Git revision through `-X main.revision`.
Staged inputs, standard library identities and the four worker selections
are unchanged. Native worker SHA-256 remains
`9343dd030b35b89672c36c01c235e1afd2b1f4aae03461d13cc032f692ed0f0e`.

The active direct union contains 134 paths. Every active contract binds
`coverage_report.py`, `test_coverage.py`, `workspace.py` and
`tools/test-forge.sh`. These four changes affect evidence acceptance,
synthetic reconstruction, lifecycle admission and stage preflight. The ten
managed contracts have only these four direct differences. All 19 ordinary
contracts additionally bind the differential action, caller tables, runner,
lift diagnostics, native supervisor, process owner, startup and negative
suite. These eight changes cover publication, helper routing, worker shutdown,
execution and revised observation receipts. Each ordinary contract consequently
has twelve direct differences. The unchanged evidence and profile ownership
modules also each occur in those 19. These are source dependencies, without a
claim that every individual command executes on every fixture.

The prospective common map deliberately adds 15 explicit dependencies for
the reader, callers, publication guard and controls, including paths previously
present only on direct contracts. Repeated paths coalesce by identity.
The separate form projection hashes the replacement map for each of the 29
dependent form IDs and 36 links. The 17 protected source identities, all
contract definitions, form and observation projections and historical
associations match. No acceptance or successor activation is implied.

## Attribution and validation

[Regression ledger](evidence/regression.json) compares the ordered test
inventory, individual method and subtest, expression, complete diagnostic,
result and exit status. Only checkout prefixes, suite elapsed times and a
verified four-line shift above the nine coverage assertions are normalized.
The complete normalized logs match Q1a. Original logs and exit files remain
available.

| Suite | Candidate | Measured Q2 | Separate main |
| --- | ---: | ---: | ---: |
| Coverage | 9 failures / 59 | 9 failures / 59 | 59 passed |
| Qualification evidence | 4 failures / 66 | 4 failures / 66 | 66 passed |
| Qualification | 78 passed | 78 passed | 78 passed |

The 13 failures concern hosted acceptance and ordinary association expectations
on a tree with stale observer bindings. Equal failures cannot demonstrate
eligibility. Main is a comparator only. Structural and historical validation
had no validation errors or new contract review entries, with 29 changed
active contracts. The historical evaluation has 31 stale forms and one
unknown. Structural-only output has 29 stale, two unqualified and one
unknown. Neither output constitutes fresh execution.

Outside those suites, synthetic A1.2 controls ran 12 tests on each side.
Both have the same single pre-existing preflight failure. The action
`.github/actions/native-test/action.yml` already differs from the frozen
binding before the missing Release receipt assertion. The mock retirement
was updated so the other 11 checks reach their intended boundaries. The
preflight, reference inputs and recorded outcome were preserved. This
additional failure is separate from the 13 above.

| Focused or tooling check | Result |
| --- | --- |
| Darwin differential runner including 27 focused controls | 101 passed |
| CPU.3f campaign, workspace, workspace reference, reference runner | 34, 12, 2 and 30 passed |
| Build guard, process inventory, native CTest qualification evidence | 9, 17 and 30 passed |
| Trial retirement and family sampling with scripted inputs | 23 passed |
| Selected reference lifecycle checks on Darwin | 25 passed, five Windows-only skips |
| Private Linux ARM64 PID namespace | 112 passed, five Windows-only skips. Includes reference lifecycle and real owned group membership |
| Injected Linux membership in an isolated container | 64 passed |
| Native worker selection and qualification evidence controls | 2 passed |
| Style checks | 18 passed |
| Go offline build, vet, gofmt, tests and race | Passed, 12 package results for each test run |
| Sealed session | 128 matching admissions, two expected summary failures, 35 equal stage comparisons |
| Tooling replay and reuse | 100 offline checks, 40 shared decoding controls, 97 lifecycle observations and 43 competing calls refused without build mutation |
| History | 143 checksum lines match before and after including nine locally available R7 F1 observations |
| Format, offline lint, actionlint, shellcheck, shell syntax and whitespace | Passed. The full 157-unit C++ lint log contains 2,310 warning lines and no errors. No C++ file or warning policy changed. |

The reference lifecycle suite's real process-list branches ran only in the
controlled namespace. The regular Linux path has no enumeration permission.
The Linux adapter requires the fixture-only runner with private procfs and
Docker init. Its scan stops at two group members, 512 entries or 100 ms and
fails on incomplete visibility. Launch without verified visibility is
refused. These controls supply portability evidence only.

[Historical reconstruction](history.py) compared all embedded file manifests.
The five ordinary archives contain 5,594, 4,400, 1,228, 6,376 and 4,723 files
respectively, each including its own manifest. All remain failed. The
workspace archives have 6,439 and 24 files including manifests. All five
attempt-2 report hashes also match the nested coverage ZIP. Prior BUILD.1-V
and integration, R7, Q1 and Q1a ledgers were checked in place. See
`checks/history.json`, `checks/before.history.log` and `checks/after.history.log`.

### Acceptance limits

The focused evidence supports review of criteria 1–12 within the stated
model. Exact historical attribution remains unavailable, which criterion 1
allows. Criterion 13 is checked against the live publication rather than
claimed by a file inside its own commit. No full workload, A1 diagnostic,
native qualification, hosted allocation, ordinary or managed campaign was
run. No Windows mechanism or second production host was qualified.
