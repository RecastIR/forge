# Shutdown guard negative control

The retained result and logs demonstrate a failure of the earlier owner at
`cbfaa72cd428bd5645e0c64881d89667f1241a38`: an `atexit` callback was able to
launch a new-session leaf after the worker restored its process guards. The
regression reported `blocked = false` and `child_reaped = true`. The harmless
leaf was boundedly waited for and reaped; this fixture left no survivor.

The regression test had been added in the working tree before applying the
owner fix. Its exact SHA256 is recorded in result.json; it is the test file
retained at final implementation `49a46b2a25497f4a40cf44a4d8ae370282726186`.
To reproduce the failure, use a disposable checkout of `cbfaa72c`, copy only
`tests/benchmarks/compilation/test_profile_validation.py` from `49a46b2a`, then
run the recorded single-test command. Do not reinterpret the modified test
file as part of the older commit's tree.

The final implementation keeps guarded APIs and the audit hook active through
OS exit. The same control passes within the 34-test focused suite and the
206-test full suite. See ../focused-shutdown-control/focused-observation.json
and ../summary-final/report.json for their original source/hash records.
The negative-control wall time is diagnostic, not a performance observation.
