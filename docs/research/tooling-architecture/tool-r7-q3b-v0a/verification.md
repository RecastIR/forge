# V.0a offline verification

## Revision chain

| Role | Identity |
| --- | --- |
| Candidate base | `482f269d84f4a676a0ca1b2a531c671f6e13fdec` |
| Accepted Q3b.1 subject | `ee9d89036ab510ec8feef4126ee03a48e2023c45` |
| Subject tree | `41050eff2967d2501e2a7b92a266f37505d287bb` |
| Tools subtree throughout | `420390d74adf0fa96dd39063a5c7e6bd32883368` |
| V.0 freeze | `b794e294ef4541e8e5853b91f02d226485bb17a5` |
| V.0 harness | `b8770339e685f9270cfced81d648f810af3a6009` |
| Reviewed V.0 publication | `9912b01f9a215dc49e06db178825892c685b294d` |
| Reviewed tree | `f6a141b42eb72724fb242f8517d3d4c93d346dd2` |
| V.0a expectations and mutations | `a59ca7c431ed5cdadce9677629d4bc5c9462e1fe` |
| Development harness | `9a23025542e175c71dd9a7ec20d29de85d751f56` |
| Measured V.0a harness | `32ab54aad13db41aa8f7bd1e8d85ba6ec077d3db` |
| Measured harness tree | `04121a48c5b325012a97a70c2045251740d64d5e` |

[Bindings](baseline.py) check lineage without replacement objects, the
frozen contract and all 43 V.0 checksums at 9912b01. The 75 historical
checksums comprise 42 at 700b679 and 33 at e298290. The separate 33 at
13e6b97 cover the accepted version, where README and decisions changed.
[Manifest identities](evidence/history.json) matched across runs.
The [unchanged staging code](../tool-r7-q3b-v0/bindings.py) reconstructs
the five [source maps](evidence/bundle/sources.json) and checks the
Q3b.1 publication. They contain 34 BUILD inputs, 15 Darwin runner files,
14 launcher inputs, eight bootstrap inputs and 58 Darwin ARM64 worker
inputs. The [amendment](evidence/bundle/amendment.json) binds the new
overlay, reader, runner, controls and frozen inputs separately. The
original source record includes historical harness identities. Only
the V.0a CTest overlay and V.0a comparison entry point ran on new data.

## Bounded reproduction

Run only with task-specific offline authorization, from the repository
root at the measured harness commit. These are the measured run order
and preconditions. The development runs below are excluded.

```sh
for mode in controls unit full; do
  test "$(git rev-parse HEAD)" = 32ab54aad13db41aa8f7bd1e8d85ba6ec077d3db || exit 1
  test -z "$(git status --porcelain)" || exit 1
  /opt/homebrew/bin/python3.12 -I -B -S docs/research/tooling-architecture/tool-r7-q3b-v0a/verify.py "$mode" || exit 1
done
```

[Runner](verify.py) uses the V.0 allowlist with TestV0aCTest in place
of TestV0CTest. It uses the same offline installation fingerprints
(Homebrew Go 1.27.4, Python 3.12.16), fresh private HOME, temporary
roots and Go caches, local toolchain, disabled network dependency
resolution, workspace, user configuration, CGO and telemetry, serial
vendored packages and anchored test selection. GOMAXPROCS is 1 and
GOMEMLIMIT is 240 MiB. See the resource links for each step's complete
argv, cwd, elapsed time and exit code. $ROOT and $OUT denote the checkout
and private run directory. Internal Git reads and vendored Go list
queries follow the linked binding functions.

| Mode and steps | Seconds | Peak sampled combined RSS bytes | Peak sampled scratch bytes | Samples | Commands log |
| --- | ---: | ---: | ---: | ---: | --- |
| [Controls](evidence/controls-resources.json) | 34.449 | 328,368,128 | 186,609,600 | 1,218 | [log](evidence/controls-commands.log.gz) |
| [Unit](evidence/unit-resources.json) | 33.608 | 326,844,416 | 186,543,424 | 1,179 | [log](evidence/unit-commands.log.gz) |
| [Full](evidence/full-resources.json) | 37.377 | 330,694,656 | 186,597,280 | 1,330 | [log](evidence/full-commands.log.gz) |

Each run stayed within the measured stop margins of 1,740 seconds,
768 MiB RSS and 448 MiB scratch, below the per-run ceilings of 1,800
seconds, 1 GiB and 512 MiB. The maximum sampled family size was three.
The sampler polls about every 20 ms during steps and checks scratch
every twelfth tick and at step boundaries. Short peaks and activity
between samples, during fingerprinting or outside the measured tree
can escape it. These observations cannot prove whole-host enforcement.
The developer tools emitted sandbox file-event and cache-directory
warnings during Git checks. No provisioning or persistent changes followed.

## Reconciliation

All step exits were zero. gofmt, vendored vet and the anchored Go tests
passed in all modes. Each Go pass had 19 top-level and 172 total test
and subtest passes with zero skips. Unit and controls ran one pass each.
Full ran twice and independently reopened a relocated copy under a
path with a space. All 13 [file hashes](evidence/repeat.json) agreed
including the [verdict](evidence/bundle/verdict.json). All 12 raw files
also matched across unit, controls and full. No result from development
was substituted for a measured result.

[Schedule](evidence/bundle/schedule.json) retains 61 cases and 87
invocations (32 shared, 27 BUILD and 28 CTest), plus 22 Make owners and
eight nested writer descriptors. The 22 preparation descriptors are
unchanged. No command described by the synthetic schedule was dispatched.
The original stimuli, schedule, source maps, [shared](evidence/bundle/shared.json)
and [BUILD](evidence/bundle/BUILD.json) data are byte-identical to V.0.
[Recording](record.py) emits outside evidence before Go. [Replay](replay.py)
checks that evidence against the raw bundle without invoking the owner.

### V0-F1 · corrected

The [uncapped parser](uncapped.py) consumed 288 shared, 300 BUILD and
10,272 CTest calls. It reconstructs the steps from the complete ordered
stream and the fixture clock. It separately checks the legacy projection.
Valid original rows also passed. On both T10 repetitions, the original
reader accepted the exchanged exit and membership at 5,000,090,000 ns
with all counts preserved. The corrected parser rejected both at
`settlement order`. Each intact row has 5,010 calls. The parser never
uses that total to decide validity. The last sleep reaches the enclosing
boundary at 5,002,000,000 ns. No consuming wait or absence probe follows.
Handle cleanup ends at 5,002,010,000 ns and both claims stay held.

### V0-F2 · corrected

[Operation events](evidence/bundle/operations.json) join each synthetic
Make occurrence to its [child records](evidence/bundle/R7.json).
Both repetitions of each pair finish the first listing at 100,000 ns
and continue on the same clock to 200,000 ns with the original 15 s
expiry. Each operation has one locked directory, one verified marker,
one actual acknowledgement, a separate scripted Make completion (zero
to expose the CTest veto), one decision and one lock close.

* T02 populates FullRegistration and Registration. Full contains cli
  and extra, selected contains cli. Removing either prerequisite vetoes
  release. Both owners acknowledge zero and release.
* T03 populates Registration and Execution, binds the report, parses
  one cli fixture case and checks continuity. Both owners acknowledge
  zero and release. The separate missing-claim sentinel is reached.
* T04 retains the failed diagnostic and exit 7. V.0 had already reported
  success and release after listing. Now both owners acknowledge 7 only
  after execution, retain the marker and refuse reuse.

Six of 22 operations released, including the two T01 controls. The
two T09 companions have distinct owners. The twelve extra pair fixtures
exercise first-leg failure with suppression and second-leg refusal at
cutoff on every pair. None release. The silent-error and missing-claim
probes are counterfactual checks and issue no handoff. Fixture transport
and the sentinel cannot establish end-to-end application admission.

### V0-F3 · corrected

All 16 scheduled listings have [independent scripted clocks](evidence/bundle/outside.json).
The overlay uses inventoryPipe with an instrumented callback passed
to the unchanged runReserved adapter. The selected Q3b.1 tests retain
runCTest routing and partial-file coverage. For both T06 rows, retirement
starts at 40,000 ns, the handle is released at 100,000 ns and the
deadline remains 5,000,040,000 ns. The recorded timeout preserves the
received bytes, refuses acknowledgement zero and keeps the claim.

[Additional trials](evidence/bundle/faults.json) include two test-only
drain substitutions that restart five seconds at entry. Their supplied
deadline of 5,000,100,000 ns would satisfy V.0's duration-only check.
Both are rejected at `original deadline` despite the timeout. A separate
mutation changes only the supplied timestamp. The earlier enclosing
expiry caps a delayed acquisition at 5,002,000,000 ns with 4,998,990,000
ns budget. Pre-launch refusal supplies zero to bounded cleanup. Clean
EOF one nanosecond late fails completion. The 17 extra trials, including
the twelve pair faults, earn no scheduled or native credit.

## Controls and development history

[Control results](evidence/controls.json) list every inherited label and
reason, the 42 claim, release and acknowledgement checks moved to their
operation, all additions and the before witnesses. [Controls](adverse.py)
require exact rejection reasons. All 1,140 inherited controls matched,
none were superseded, and 194 added checks passed (23 F1, 84 F2, 87 F3).
The nine adjacent identical polls after projecting away time remain
ambiguities and earn no rejection credit.

[Development records](evidence/development/runs.json) comprise two
format passes on disposable copies around one failed controls run at
9a23025. The extra membership insertion at the last poll reached
boundary refusal before the intended settlement-order check. The
[failed run](evidence/development/failed-commands.log.gz) is retained.
The corrected injection targets an interior uncapped pair. A separate
post-seal control exercises boundary refusal. The same correction checks
the marker at launch and records its continuity through failed closure.
The frozen expectations did not change. To reconstruct the failed
inputs, use the three differing JSON files in the development directory
over the measured raw inputs and compare the [inventory](evidence/development/failed-inputs.sha256).
The traceback uses $ROOT and $OUT in place of private paths.

## Memory and resource safety

The scripted direct owner alone holds the leader until seal, consumption
or refusal. The recorder snapshots callback values before reuse. A child
borrows the output descriptors. The owner drops the listing writer once
even on refusal, the collector gives up its buffer under its lock and
the drain closes the read end. Overflow, denial, late EOF, repeated
closure and the two unresolved exhaustions exercise these distinctions.
The writer timeout is simulated after collecting the fixture prefix.
It establishes no real writer lifetime.

The operation keeps the original directory handle and bound marker
through both children and the decision. A successful release removes
only its temporary marker. Failures check marker identity and refused
reuse after lock closure, before the test directory is disposed. These
test-local claims provide no durable host reservation. No independent
human review is claimed.

No native qualification, host inventory, live fixture, native observer,
Make, CTest, sealed bootstrap, worker, guest, hosted workflow, broad
suite, race or sanitizer run was performed. The [allocation holds](allocation.md)
and all prior qualification restrictions remain in force.
