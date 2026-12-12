# Installed and session costs

Supplemental Linux amd64, four CPU quota, Go 1.27.4, CPython 3.12.14. These are local observations. Some construction trials overlapped other local validation, OS page caches were left intact and elapsed times varied substantially. No hosted or Darwin savings estimate follows.

**The existing worker ran faster through the new protected path. The new cold job cost more.** For a short job, the fresh official installation and owner build can dominate any reduction in recurring work. The wider applicability scan and externally authenticated owner also cost more than the research launcher.

## Construction

[Raw construction observations](builds.json) · [Alternating driver](measure.py). Five fresh-cache groups per implementation with four warm repeats each, rotating the order per group. Acquisition of the 70,680,823-byte official archive took 2.596 s in one local download and standalone extraction took 2.222 s. The bootstrap measurements below start with that archive already available and include their own verification and extraction. The other two owners start with an installed compiler and verify it on each build.

| Median | Cold wall | Cached wall | Cold peak RSS | Cache file bytes |
|---|---:|---:|---:|---:|
| Accepted v2 | 16.181 s | 2.701 s | 250.3 MiB | 50,134,570 |
| R1 original extended reader and launcher | 14.745 s | 4.000 s | 257.2 MiB | 50,543,434 |
| R3 bootstrap | 22.552 s | Once per job | 255.8 MiB | 54,890,742 |
| R3 first worker after bootstrap | 3.398 s | 1.634 s | 93.7 MiB | 60,368,405 |

The five paired R3 first-job totals were 17.913, 25.949, 19.785, 39.979 and 39.740 seconds. **Median 25.949 s** before first operation. Shared standard-library cache entries from the owner build make a first worker cheaper. A repeat establishment in that same job still verifies the full installation and invokes the compiler. Two simultaneous establishments issued distinct capabilities in a median 2.194 s over five pairs. Median protected retirement across 25 samples took 23.81 ms. The complete job also needs storage teardown after releasing the worktree.

Median cached R3 phases measured 38.0 ms source authentication, 842.2 ms installation verification, 208.3 ms discovery, 309.1 ms build, 240.0 ms post-build checks and 0.94 ms publication. The outer wrapper, owner authentication and startup are additional. Independent medians need not sum to the median total. Raw observations include wall, user and system CPU and wait4 RSS. RSS is a peak including inherited memory and child accounting, never a simultaneous process sum.

The five construction groups used `eb75688` before the final bootstrap flag record, file-format corrections and fixture extension. [Final-source sample](calls.json) at `f8ff170` measured 17.134 s bootstrap and 3.082 s first worker. Installed Go occupied 244,338,457 logical bytes. Before worker publication the private job occupied 304,775,935 bytes including installation, owner, bootstrap material and cache. The final cache grew to 60,375,679 bytes. R3 owner, worker and receipt measured 5,437,586, 4,863,947 and 12,369 bytes. The empty lock and directories have filesystem metadata overhead. The original v2 worker and receipt measured 4,863,947 and 2,585 bytes. R1 launcher, extended worker and example receipt measured 4,308,428, 4,961,201 and 7,435 bytes.

## Consumption

[Raw calls](calls.json) · [Small-parent RSS](rss.json) · [Measurement code](calls.py). Fifty alternating complete invocations per cell. Median wall milliseconds followed by median peak KiB from five separate small Go-parent observations. The main Python harness's inherited high-water mark obscured process differences, so use the separate RSS series.

| Invocation | Release filter | Dev | Release report |
|---|---:|---:|---:|
| Bare Go | 2.86 / 3,760 | 22.93 / 7,728 | 11.43 / 5,936 |
| v2 protected | 109.42 / 13,812 | 118.12 / 13,816 | 104.94 / 13,824 |
| R3 protected | 32.12 / 5,680 | 48.80 / 7,984 | 38.49 / 5,936 |
| R1 research | 12.24 / 3,916 | 33.38 / 8,124 | 21.68 / 6,204 |
| Installed Python | 64.49 / 12,160 | 77.74 / 14,592 | 67.54 / 13,184 |

The direct, v2 and R3 reader SHA-256 was `acf2fa0e07c57ceb14bcde1e539b00a8495c71842056e28928ce2903c62b18b7`. The filter comparison also supplied those bytes to an isolated R1 launcher-only control with an independently retained test receipt. The R1 launcher trusts its own installation and scans a different closure. Its Dev and Release calls used its original extended worker. Python and R1 additionally perform process admission and emit verified summary bytes. The standard-library reader only supplies the existing shadow policy. Report-time differences across those distinct operations cannot be attributed entirely to lifecycle cost.

The R3 filter minus bare median was 29.26 ms. Twenty separately instrumented runs measured 0.67 ms lock and receipt acquisition, 4.22 ms live source validation and 5.26 ms worker verification. The difference also includes the trusted script, external launcher hashing, program startup, exec and scheduling. [Corrected exec observations](traces.json) count successful images and distinct executing PIDs. They exclude shell-only forks and threads. The original trace reader missed worker exec when Linux changed the executing thread ID. The repeat reconciles that transition and requires the worker. After physically removing Go and cache, R3 ran the entry script, uname, sha256sum, owner and worker in three executing PIDs. v2 also invoked Python and Git. No compiler, Git or Python image participated in R3 consumption.

## Ten-operation workloads

Five sessions each, three with ten Dev reports and two with a Release filter, Release report and eight Dev reports. Each report was reopened. R3 includes protected retirement. The repeated construction figures assume the job's installation and compilation cache already exist.

| Median milliseconds | Setup | Ten calls | Total |
|---|---:|---:|---:|
| Bare installed worker | 0 | 264.94 | 264.95 |
| Installed Python | 0 | 790.15 | 790.16 |
| R1 original admission | 3,479.79 | 512.15 | 3,847.58 |
| v2 | 2,397.28 | 1,219.87 | 3,698.13 |
| R3 | 1,702.76 | 539.76 | 2,266.99 |

A fresh R3 job additionally pays the full bootstrap cost and first-worker premium. This witness does not justify a gate switch or establish a multi-report admission implementation.

## Complexity and Python accounting

R3 adds 975 production Go lines and a 120-line shell entry script at the measured revision, plus separate tests, evidence and documentation. This exceeds the old verifier's line count. The new boundaries remove recurring compiler discovery and interpreter execution at the cost of an explicit trusted owner, fresh installation and a conservative live guard. There is no artifact index, service or shared cache.

The sealed path executes **zero project-owned Python files**. It displaces execution of the 695-line provisioning verifier and its 53-line selection loader during provisioning, and the verifier at each use. It also removes the separate Python receipt-path extraction from this interface. These source files remain in place for mutable v2 and historical replay. Their bytes are conservatively bound as source inputs. Zero Python source files were deleted. Python tests, research measurements and the authoritative Python admission path remain separate responsibilities.
