# BUILD.0d.3 resource accounting

December 10, 2026. Job durations are elapsed allocation occupancy, not billing
estimates. Concurrent intervals are summed as job-seconds, not wall time.

| Unique execution scope | macOS job-seconds | All-platform job-seconds |
| --- | ---: | ---: |
| Two earlier ordinary publications, 48457315159 and 48464197662 | 8,708 | 10,341 |
| One profiling campaign, 48532833683 | 121 | 121 |
| Ordinary 48538871675, attempt 1 | 5,198 | 6,155 |
| Focused F1 48547316321, attempt 1 | 538 | 538 |
| Total through focused F1 | 14,565 | 17,155 |

Earlier totals are retained from [profile report](profile-48532833683.md) and
[ordinary report](ordinary-48538871675.md). Ordinary allocation breakdown:
Dev 1,473 s, Sanitize 2,266 s, presets 1,459 s. Fourteen successful jobs consumed
6,155 s; two conditional jobs were inapplicable, not successful executions.
Ordinary workflow elapsed time was 2,585 s. Focused elapsed workflow time was
542 s; its sole allocation was 538 s. No replacement or retry is counted.

The two profiling analyses consume the same six observations and one 121-second
allocation. Neither independent analysis nor artifact reinspection is a second
campaign. Ordinary retained inspections report eleven downloads / 46,349,771 bytes
and a second inspection of eight / 45,175,709 bytes. They consume no additional
native runner allocation. Retained ZIP size is not the original download total.

This closure review reused repository archives and ran local integrity and
structural checks. It dispatched zero native jobs and downloaded no Actions
artifacts. Repository clone/fetch traffic is separate and was not metered;
no byte count or billing total is inferred. Local command timings and environment
are in [closure-validation.md](closure-validation.md). The selected final ordinary
run has not started: add its actual unique job intervals after publication,
including any failed observations, without overwriting these historical totals.

The subsequent D04 implementation used local tests only: full differential
controls (70 total, 69 passed and one existing filesystem-dependent skip),
76 qualification controls, 282 compilation discovery cases, 257 summary cases,
10 qualification scalability controls and 12 batch-accounting controls passed.
These overlap in test inventory and are not independent qualification campaigns.
[Exact commands, unittest durations, failures and environment](owner-validation.json)
are retained with the disposable Linux reaper and raw logs. Native allocation
consumption added by this work remains zero. PR #98's external merge blocked
the planned final ordinary publication; no run was dispatched.
