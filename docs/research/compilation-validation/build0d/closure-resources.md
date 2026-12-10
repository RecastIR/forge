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

## BUILD.0d.3a

Run 48565946312 attempt 1 used 968 s of macOS presets, 1,544 s of Dev and 1,815 s of Sanitize. That adds 4,327 macOS job-seconds and 5,220 all-platform job-seconds. The cumulative historical totals through this failed run are 18,892 and 22,375 job-seconds respectively. Six downloaded artifacts had a combined GitHub-reported compressed size of 63,801,599 bytes. The retained subset is 887,139 bytes. Each member was checked against the [archive manifest](ordinary-48565946312-manifest.json). These are job intervals and artifact sizes. Network transport, Git fetches, container pulls, and billing were unmetered.

Measured local commands ran on arm64 macOS 26.7.3 (25G342), Xcode 27.2 (27B52), pinned LLVM 23.1.5 and Python 3.12.16 with Unicorn 2.1.4. Local positive stages used the existing Wine results and the pinned Ninja 1.11.1.4 distribution. GNU validation used disposable amd64 Debian containers on the arm64 host.

| Local invocation | Wall s | User s | System s | Maximum resident bytes |
| --- | ---: | ---: | ---: | ---: |
| 73 differential controls | 4.66 | 1.24 | 0.76 | 45,367,296 |
| 34 campaign controls | 1.66 | 0.65 | 0.13 | 56,262,656 |
| 257 compilation-summary controls | 13.02 | 6.52 | 5.34 | 167,280,640 |
| 282 compilation-discovery controls | 18.93 | 9.78 | 7.62 | 153,468,928 |
| 75 eligible Debug fixtures, both variants | 92.56 | 64.10 | 21.72 | 185,843,712 |
| 75 eligible Release fixtures, both variants | 94.63 | 67.29 | 22.70 | 189,333,504 |
| 26 mandatory negative controls, clean output root | 201.84 | 103.16 | 44.15 | 197,279,744 |

The [local validation archive](compound-local-validation.zip) retains per-invocation measurements, both local CTest inventories, earlier failed attempts and diagnostic outputs. Compilation discovery includes the summary tests. Local suites overlapped in wall time. No dedicated profiling, F1 or lift allocation was consumed for this correction. The final ordinary run, when authorized, belongs to the existing [PR #99 publication record](https://github.com/RecastIR/forge/pull/99).

The initial local Dev CTest took 994.76 s. The final-source 79-entry run took 647.44 s wall, 2,727.19 s user and 218.10 s system with maximum resident size 1,941,422,080 bytes. Its one failed entry passed separately in 47.60 s wall, 27.27 s user and 19.44 s system with maximum resident size 193,265,664 bytes. The local archive is 658,659 bytes, SHA-256 `11242fc1c7d864402d75818b45dcf42e20cf0bc0391b753e6d3223c436025811`.
