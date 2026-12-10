# BUILD.0d ordinary CI: independent runtime-failure assessment

## Observed primary failure

Run `48457315159`, attempt 1, tested merge producer
`8e2768f30a85cc94c8d389ddaa46eaa2f98e3a67`. Dev job `148850135759`
failed its native-test stage because the outer `build_config` CTest failed.
The retained job log and `16361362225/required-tests.xml` report 78 of 79
outer CTests passing. `build_config` took 480.067 seconds.

The failing unittest is `BuildConfig.test_runtime_only_without_compiler_packages`.
Its traceback identifies `tests/integration/test_build.py:279`, the second
standalone-runtime CTest invocation, after enabling
`FORGE_ENABLE_SANITIZERS`. Eight of its nine CTests passed. Its
`runtime_contract` test failed in 3.96 seconds with:

> Guest thread access or destruction violated its lifetime contract

The earlier ordinary `runtime_contract` CTest passed in 2.83129 seconds.
The standalone diagnostic is a generic application assertion result, not an
AddressSanitizer or UndefinedBehaviorSanitizer diagnostic.

`tests/unit/runtime.cpp:233` emits this message for any failed `sleepContract`,
one of up to 64 `raceDestruction` trials, or a failed final `forge_rt_destroy`.
The retained output does not identify which predicate failed. The underlying
runtime cause is unestablished; this failure must not be relabeled harmless or
attributed to host load merely because another configuration passed.

## Summary results and downstream failures

Both native summaries completed the same 257 required cases, with zero skips
and the exact expected inventory:

| Configuration | CTest seconds | Python suite seconds | Result | Headroom under 30 seconds |
| --- | ---: | ---: | --- | ---: |
| Dev | 26.7358 | 26.105 | Passed | 3.2642 |
| Sanitize | 13.8613 | 13.537 | Passed | 16.1387 |

Dev timing is retained in artifacts `16361362225` and `16361156482`;
Sanitize timing is retained in artifact `16360819829`. Their local receipt JSON
files contain archive identities and extracted observations. These are two
individual native samples, not a matched before/after native experiment.
Dev misses the requested sub-20-second engineering target and has limited
watchdog headroom. Passing these samples does not establish that timeouts
cannot recur or explain the difference between their durations.

Dev's 25-second diagnostic shows `WorkerPipes.await_ready` during the existing
outer-timeout ownership control. That test subsequently passes, as do the
remaining controls and the complete suite. The diagnostic is a snapshot of
ongoing execution, not evidence of a persistent lifecycle hang.

After the failed native CTest stage, native producer publication was skipped.
Darwin CPU execution then reported missing `build/dev/producer.json`; the
independence control subsequently reported missing
`forge-baseline/cpuq_add8`. These are downstream missing-evidence failures,
not observed CPU semantic mismatches.

## Relationship to the BUILD correction

The failing build-config result was reported at 02:54:28 UTC; the summary
started only at 02:56:29 UTC after all other outer CTests completed. Therefore
execution of the changed summary fixtures/profiler controls cannot be the
direct preceding cause of the runtime failure. BUILD.0d does not change the
runtime, `runtime.cpp`, `test_build.py`, CMake registration, or the production
dependencies of that standalone test.

This distinguishes the observed failure from the changed code. It does not
identify the runtime defect or exclude every possible environmental cause.

## Bounded child/thread ownership inspection

This source inspection covered `sleepContract`, `waitsAcrossSignals`,
`exerciseInterruptedWaits`, `raceDestruction`, and `observeRetirement` in
`tests/unit/runtime.cpp`. The guest-token create/destroy implementation and
sleep adapter were also read to distinguish token state from host workers.

- `raceDestruction` creates one `std::thread`. Once created, every ordinary
  Boolean-result path sets the completion flag and calls `reader.join()` before
  returning. The reader can report a failed assertion, but it is not detached.
  Thus the ordinary failed-predicate path shown by the generic message does not
  leave this reader running as a background worker.
- `forge_rt_thread_create` issues a token and inserts a guest-thread record;
  it does not create an OS thread. Short-circuit failure can omit a per-token
  destroy call, but that is not evidence of a native background process. The
  runtime instance is subsequently offered for destruction and the test process
  exits on failure.
- `waitsAcrossSignals` creates one child using `fork`. When `waitpid` reports
  that child, it has been reaped before the function interprets its status and
  returns either success or failure. The child uses explicit `_exit` paths for
  setup/assertion failures and sets up a resetting SIGALRM handler for its
  indefinite-wait observation; it creates no further child in this path.
- If the five-second parent deadline expires, the source sends SIGKILL and
  calls blocking `waitpid`, retrying EINTR. There is no evidence this deadline
  path occurred in the observed 3.96-second runtime test.
- One source-only limitation remains: an unexpected negative `waitpid` result
  other than EINTR returns false without an explicit retirement attempt or
  retained cleanup status. ECHILD would indicate no waitable child; the log
  retains neither errno nor the child PID, so this branch cannot be diagnosed
  here. The source does not prove all unexpected wait-error paths leak-free.
  This is not evidence that the branch was taken or that a child survived.

No process-tree/PID snapshot, CPU telemetry, or I/O contention observation was
retained for the gap between the runtime failure and the summary. Accordingly,
there is no evidentiary basis to attribute Dev's longer summary duration to a
leaked runtime child, an unjoined reader, or host contention. The joined reader
path is specifically accounted for; unexpected wait errors remain a qualified
source limitation. Other runtime-contract helper modules were not subjected to
a new whole-binary lifecycle audit in this bounded follow-up.

## Inspection limits

This assessment used retained logs, CTest receipts, and source inspection only.
No test process was executed, no CI run was dispatched or retried, and no source
file was changed. It does not reproduce the runtime failure or provide native
contention measurements. Required Dev and downstream aggregate acceptance
remain failed/incomplete, and the Dev summary's limited headroom remains visible.
