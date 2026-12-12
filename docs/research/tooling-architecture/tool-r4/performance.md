# Local admission and sealed-session costs

**On this Darwin arm64 host, the protected worker used less CPU than standalone Python but took longer to return on every input.** Bare Dev admission took 9.80 ms. Repeating the same operation on the very same executable through the verified entry took 58.60 ms. Standalone Python took 50.79 ms. Construction cost dominates short sessions. Keep verification, and evaluate any future owner against its total workload.

[Raw observations](cost.json) · [Driver](campaign.py) · [Archive measurements](history/installation.txt) · [Worst-case memory](resources.md)

## Complete calls

Apple M2 Max, 96 GiB, macOS 26.7.3, native arm64, CPython 3.12.16 and Go 1.27.4. Each cell shows median **wall ms / CPU ms / peak MiB**. Wall and CPU cover 50 rotating complete invocations. CPU sums user and system time reported by wait4. Peak RSS uses five separate launches per cell from the [small R1 parent](../tool-r1/xml/rss.go) to avoid the Python harness's high-water mark. Darwin reports bytes. A peak is never the sum of simultaneous resident processes. The raw ledger retains the original wait4 observations too.

| Input | Python | R4 bare | R4 sealed | Sealed minus bare wall ms |
| --- | ---: | ---: | ---: | ---: |
| Dev | 50.79 / 47.85 / 23.84 | 9.80 / 8.62 / 10.30 | 58.60 / 25.21 / 9.91 | 48.80 |
| Dev rejected | 48.20 / 45.24 / 23.73 | 9.34 / 8.17 / 10.05 | 58.10 / 24.70 / 10.02 | 48.76 |
| Sanitize | 50.23 / 47.22 / 23.89 | 9.80 / 8.65 / 10.41 | 58.53 / 25.62 / 10.30 | 48.73 |
| Sanitize rejected | 49.54 / 46.61 / 23.72 | 9.88 / 8.64 / 10.34 | 58.25 / 25.22 / 10.17 | 48.37 |
| Release | 45.41 / 42.35 / 22.39 | 7.66 / 6.01 / 7.42 | 56.24 / 22.85 / 7.45 | 48.58 |
| Release rejected | 44.40 / 41.38 / 22.09 | 7.51 / 5.83 / 7.33 | 56.04 / 22.41 / 7.33 | 48.53 |

The three positives are real retained reports. Negative controls use truncated stderr on Dev and Release, and a missing sanitizer on the Sanitize command. Complete calls reopen the files and check status and both streams against integrated Python, including timing or incomplete notes. No summary file was requested during measurement. Differences are between medians. Per rotation, summing the six calls yielded median totals of 289.46 ms Python, 54.23 ms bare and 345.61 ms protected, with corresponding CPU totals of 271.73, 46.01 and 146.25 ms.

Python and bare calls launch one program each. Warm calls create no child. Protected consumption has one entry PID through owner and worker exec. The entry's Darwin digest commands add `uname` and `shasum`, for five named program stages in three executing PID roles. The [native trace](lifecycle.md#native-observations) directly verifies the owner and worker on one PID and no further fork after entry verification. The two utility roles come from the entry source. Shell-only forks and utility descendants were not enumerated. The harness is outside these counts. No application Python, Git, Go driver or build cache participates in ordinary protected consumption.

### Prior implementations

Generic policy only. These calls check the archived shadow status. In particular, the Sanitize negative still passes generic policy. Exclude these observations from comparisons of complete admission. Each R3 pair shares the identical historical R3 executable. Each R4 pair shares the combined worker with SHA-256 `ebdd7e54ced0214c5487ec7dee036c99148d8ce76441d5193155206ba3f89bd3`.

| Input | R2 reader | R3 bare | R3 sealed |
| --- | ---: | ---: | ---: |
| Dev | 6.09 / 4.48 / 8.28 | 13.20 / 12.25 / 9.97 | 59.24 / 26.16 / 10.03 |
| Dev rejected | 6.14 / 4.51 / 8.28 | 13.14 / 12.17 / 10.05 | 59.18 / 26.44 / 9.92 |
| Sanitize | 6.10 / 4.46 / 8.28 | 13.16 / 12.15 / 10.03 | 59.14 / 26.40 / 9.95 |
| Sanitize adverse | 6.18 / 4.48 / 8.25 | 13.18 / 12.21 / 9.77 | 59.40 / 26.39 / 10.02 |
| Release | 5.16 / 3.51 / 6.38 | 8.43 / 6.96 / 7.62 | 54.58 / 21.21 / 7.55 |
| Release rejected | 5.17 / 3.54 / 6.56 | 8.45 / 7.02 / 7.66 | 54.29 / 20.84 / 7.61 |

## Construction and complete sessions

A separate 68,231,011-byte archive acquisition took 3.045 s. Independent archive SHA-256 took 0.21 s, extraction 2.52 s and installed driver SHA-256 0.06 s. Every bootstrap below starts with a local authenticated archive and includes its own verification and extraction. Do not add the separate probe to these measurements.

| R4 operation | Samples | Wall ms | CPU ms | Peak MiB |
| --- | ---: | ---: | ---: | ---: |
| Bootstrap, new installation and owner | 5 | 6,267.22 | 15,515.76 | 276.16 |
| First worker after bootstrap | 5 | 1,914.93 | 3,750.37 | 109.12 |
| Another worker within the same job | 20 | 1,410.99 | 2,261.90 | 102.30 |
| Explicit retirement | 25 | 44.11 | 10.20 | 5.78 |

Five new jobs each used a private installation and initially empty build cache. The first worker benefits from standard packages compiled during bootstrap. Four subsequent establishments per job retained the installation and that job's cache. All 25 sessions reopened the six inputs in rotating order and retired explicitly. The table below sums complete external operations per sample, excluding harness bookkeeping, Git checkout preparation, external archive acquisition and removal of job storage after unlock.

| Workload | Median ms | Range ms |
| --- | ---: | ---: |
| Six established operations | 347.51 | 337.65–435.41 |
| Six established operations with retirement | 391.56 | 379.65–488.37 |
| Cached establishment through retirement | 1,802.32 | 1,748.47–2,198.45 |
| First establishment through retirement | 2,302.67 | 2,242.20–3,403.61 |
| New bootstrap plus first establishment | 8,162.21 | 8,129.77–11,841.54 |
| New job through six calls and retirement | 8,549.95 | 8,509.42–12,295.29 |

Median cached phases took 76.08 ms for source authentication, 591.84 ms for installation verification, 157.19 ms for discovery, 170.01 ms for compilation, 372.99 ms for post-build checks and 0.51 ms for publication. The wrapper, owner authentication, launch and scheduling add to that work. The first observed complete job was the slowest at 12.295 s. It remains in every applicable series. Medians of components need not sum to the total median.

Installed Go occupied 240,208,599 logical bytes. The first R4 job after bootstrap occupied 311,007,000 bytes including a 65,557,940-byte cache. The cache reached 73,563,778 bytes on first establishment. The owner, worker and receipt measured 5,118,466, 5,246,162 and 22,285 bytes respectively. R2's standalone reader was 4,882,402 bytes. The two additional jobs used solely for rotating comparisons remain separate in the ledger. R3 measured 6.814 s bootstrap and 1.965 s establishment with 5,100,930 / 4,673,938 / 12,512 bytes for owner / worker / receipt. The comparison R4 job took 7.497 s and 2.270 s. No job reused another job's artifacts.

## In-process measurements

Each cell shows parse / policy on already parsed facts / complete milliseconds. Parse starts from resident XML bytes. Complete reopens inputs and constructs the note. Python executes the actual integrated admission body with prepared arguments and stderr captured in memory. For policy only the XML assignment is replaced by preparsed facts. The [Go benchmark](../../../../tools/internal/ctestadmission/admit_test.go) returns the typed outcome before publication. Neither includes CLI process startup, shell verification or appending a summary file. These are component measurements. Use complete calls above for equivalent end-to-end responsibilities.

| Input | Python ms | Go ms | Go complete B/op | Go complete allocs/op | Python complete peak traced B / live blocks |
| --- | ---: | ---: | ---: | ---: | ---: |
| Dev | 2.997 / 5.241 / 8.961 | 0.681 / 3.720 / 4.630 | 3,211,747 | 6,331 | 2,024,260 / 4,476 |
| Dev rejected | 2.997 / 2.554 / 6.088 | 0.675 / 3.137 / 4.015 | 2,804,706 | 4,274 | 1,871,588 / 2,066 |
| Sanitize | 2.918 / 4.858 / 8.043 | 0.646 / 3.644 / 4.650 | 3,219,034 | 6,335 | 2,029,830 / 4,534 |
| Sanitize rejected | 2.970 / 4.090 / 7.268 | 0.647 / 3.501 / 4.281 | 3,135,128 | 6,257 | 1,870,885 / 4,397 |
| Release | 1.302 / 2.295 / 3.836 | 0.308 / 2.255 / 2.707 | 1,269,112 | 1,815 | 1,087,731 / 490 |
| Release rejected | 1.305 / 1.370 / 2.853 | 0.263 / 2.158 / 2.600 | 1,209,679 | 1,512 | 1,080,776 / 272 |

Python samples use medians of five batches of 30, validating diagnostics against standalone execution. Go reports medians of three 200 ms benchmarks per phase with allocation counters. Python tracemalloc reports peak traced bytes and live blocks after a separate invocation. Those live blocks cannot measure cumulative allocations or be compared to Go allocs/op. The raw observations include phase-specific allocations and bytes, Python CPU, and whole Go benchmark process CPU including calibration.

## Repeat

Use the [validation inputs](validation.md#reproduction) with dedicated, unlocked, clean detached R3 and W checkouts. Set `A` to the verified native Darwin arm64 archive. Run `python3.12 -B "$R/campaign.py" "$OUT/cost.json"` from the combined tree. Keep the results outside those checkouts. The driver retains all rotating samples, five construction groups, separate single-session comparison jobs, exact revisions, report and executable hashes, timings and RSS. Installation probing used `/usr/bin/time -l` around the public archive download, `shasum -a 256` on the archive, `tar -xzf` into an empty directory and the same driver checksum.

The campaign started after local fuzz and lint workloads exited. The host and page cache were not isolated. The values support no hosted savings estimate, no provisioning change and no activation decision.
