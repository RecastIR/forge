# A1.EXEC.1b — Single Darwin ARM64 retirement diagnostic

**EPERM did not recur. Disposition D stands.** The [original Debug O2 failure](hosted-qualification-fourth.md)
still has unconfirmed cleanup and no comparison. This observation cannot identify
the former group, establish a root cause or qualify a producer. The authorization
for the [focused observation](retirement-investigation.md#proposed-native-observation)
is consumed. No retry or further allocation followed from this diagnostic.

## Execution and provenance

[Run 48893306283](https://github.com/RecastIR/forge/actions/runs/48893306283),
attempt 1, had one [job](https://github.com/RecastIR/forge/actions/runs/48893306283/job/150365244359).
The dedicated [workflow](https://github.com/RecastIR/forge/blob/943f248d089060358c56ada3fb79ad63b4dccef5/.github/workflows/a1-exec1b-retirement.yml)
ran on creation of `research/a1-exec1b-retirement-1ffd4bc` only. It did not
trigger ordinary CI. [PR run 48892092174](https://github.com/RecastIR/forge/actions/runs/48892092174)
already existed at preflight and supplies no diagnostic evidence.

| Verified before execution locally and on the runner | Identity |
| --- | --- |
| Main | `451cb43ea53a6bb6622287350cacacec411176dc` |
| Draft PR #106 and diagnostic parent | `1ffd4bca785eafc056fe81184cc23ce4d2e42699` |
| Diagnostic commit | `943f248d089060358c56ada3fb79ad63b4dccef5` |
| Tests tree shared with the fourth producer | `1e69360f3173d7a2f0544f10ecade2c8f49c68d7` |
| Original EXEC evidence tree | `7bc3eb81cbaaec45c4276092f2c857b88d465af7` |

The [observer](https://github.com/RecastIR/forge/blob/943f248d089060358c56ada3fb79ad63b4dccef5/docs/research/application-workloads/a1-exec1/observe-retirement.py)
verified the fourth archive digest, internal member hashes, attempt
`48877853344-1-28aba557c6a698d7d8940e580544a0a6fefa8b88`, failed case receipt,
optimized IR and original manifest. The retained 34,168-byte ARM64 Mach-O
from artifact 16573716478 had SHA-256
`9a28ab77069b86b3806a23da6e513b1d255b5d1fa7b789eef6ae8a22a486b3a9`.
The runner verified its signature and passed all 42 original arguments to
`native.execute` once. No rebuild or signing occurred. The host matched
the historical macOS 26.7.3 build 25G342 and image 20261207.0551.1.
This job recorded Darwin 25.6.0 ARM64 and Python 3.12.10.

## Four owner traces

| Single invocation | Observed before reap | Primary outcome | Reap | First group probe |
| --- | --- | --- | ---: | --- |
| SBB Debug O2, 1456 | NOTE_EXIT, only 1456, direct signal only | Completed | 0 | ESRCH |
| Natural writer, 1457 | NOTE_EXIT, 1458 and 1457, group and direct signals, both again then only 1457 | Completed | 0 | ESRCH |
| Timeout, 1459 | No exit event by one second, group and direct signals | TimeoutExpired | −9 | ESRCH |
| Interrupt, 1463 | Interrupted kqueue call, group and direct signals | KeyboardInterrupt | −9 | ESRCH |

The writer selected only the existing status-zero subcase. The second test
method exercised timeout and interrupt once each. Neither adverse path queried
membership. Each command had one direct wait, all destructive signals preceded
it, and the owner confirmed group absence with no cleanup errors. The two
adverse primary outcomes remained distinct from the cleanup SIGKILL statuses.
SBB retained 169 stdout bytes and empty stderr. No new Windows comparison ran.

Python trace events observed the unchanged calls and remaining cleanup budget.
Tracing can perturb timing. No extra probes, clock replacements or deadline
changes were used. A two-slot response can truncate. Neither this successful
occurrence nor the matched image establishes what happened to group 83659.

## Evidence and cost

The [original artifact ZIP](evidence/retirement-diagnostic.zip) contains
`observation.json` with source hashes and monotonic events, plus both streams.
Its 3,433 bytes match GitHub artifact 16579854493, SHA-256
`40571107e4b24c5f42827b040bbce77a36748a7c1cc4c450f9e252d8be477695`.
Local checks verified the three members, matched the observation to the job
log and checked all four signal, reap, probe and cleanup sequences.
[Run, job and member identities](evidence/retirement-diagnostic-run.json)
retain the timestamps and digests.

On December 11, 2026 UTC the job queued at 22:55:01, started at 23:18:25 and
finished at 23:19:01. **36 assigned macOS seconds** included setup, the
11-second diagnostic step and teardown within the ten-minute limit. Queue
time was 1,404 seconds and workflow elapsed time was 1,441 seconds. The four
ordinary allocations remain 15,469 assigned macOS seconds, or 15,505 with this
separate diagnostic. CPU, peak memory, local session totals and billing were
not measured end to end. No owner, contract, gate or production changes.
