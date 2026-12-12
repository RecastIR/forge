# TOOL.R2 local measurements

One Linux amd64 host (AMD EPYC 9V74, four CPU quota, 16 GiB), Go 1.27.4, CPython 3.12.14. The [driver](measure.py) uses two Go schedulers for runtime samples and four for builds. The [inputs](results/reports.json) identify the CI.6c.3 and A1.CPU.2 reports by size and SHA-256. The early failure prefixes Dev with a mismatched end tag. The late failure appends a single opening angle bracket. The wrong-command control is the authenticated Dev mutation from the current corpus.

## Warm extraction

Seven rotating 250 ms batches per implementation and input. Read and authenticate before timing. The comparator is the reviewed R1 all-stream extension of #112. Python builds the same ElementTree projection used in R1, including lists of every direct text. All three validate the entire document for success. Throughput uses decimal MB/s and the complete file size on successful inputs only.

| Report | Extended ms | Python ms | R2 ms | R2 CPU ms | R2 MB/s | R2 allocations | R2 bytes allocated |
|---|---:|---:|---:|---:|---:|---:|---:|
| dev | 11.248 | 2.690 | 1.285 | 1.550 | 739 | 859 | 1,262,084 |
| sanitize | 11.240 | 2.413 | 1.160 | 1.388 | 820 | 860 | 1,262,612 |
| release | 6.275 | 0.963 | 0.420 | 0.474 | 1139 | 169 | 486,942 |
| a1_cpu2_dev | 9.374 | 2.135 | 0.989 | 1.202 | 764 | 835 | 1,063,856 |
| a1_cpu2_sanitize | 8.969 | 2.005 | 0.942 | 1.103 | 803 | 835 | 1,064,689 |
| a1_cpu2_release | 4.386 | 0.562 | 0.262 | 0.301 | 1327 | 169 | 355,945 |
| early | 0.024 | 0.029 | 0.025 | 0.025 | — | 8 | 401 |
| late | 11.594 | 2.374 | 1.398 | 1.714 | — | 864 | 1,262,270 |

[Raw warm samples](results/warm.json) give iteration count, total elapsed ns and process CPU ns, then two separately instrumented fields. Go reports per-operation allocations and cumulative bytes from five additional iterations. Python reports live blocks and peak bytes from one tracemalloc iteration. These last two Python fields cannot be compared directly with Go totals.

Dev extraction fell about 89% from the extended reader, with median allocations down from 2,963 to 859 and cumulative bytes from 2,168,668 to 1,262,084. Compare the [R1 observations](../tool-r1/xml/README.md) of 10.79, 4.38 and 1.62 ms respectively. Both Python and the new Go path ran faster here. R1 used a different CPU and shorter, fixed-order extraction batches. Within-host rotations control ordering better than comparisons between campaigns. Repeating the [unchanged R1 Python extraction harness](results/r1-python-repeat.json) on this host yielded 2.732 ms. The faster Python result persists with the original harness. No absolute speedup is inferred for another host.

The [initial warm](results/split-always-warm.json) and [CLI](results/split-always-cli.json) observations used split text on every document, before the non-ASCII profile correction. Dev R2 took 1.807 ms and approximately 3.16 MB per operation. At 32 KiB per chunk the stream builder grows repeatedly. With the entire document bounded to 1 MiB or less, even a whole text token is bounded. In that case the final implementation uses whole tokens and copies the decoded stream once in the common single-token case. Larger documents retain chunking. The two campaigns differ in host load and name checking too. Late rejection now costs about one extraction with no diagnostic reparse.

## Whole operations

Warm times include parsing. Generic checks cover successful mandatory observations, eligible lift and truncation. The Python generic control calls the historical switch on the integrated missing-oracles function to exclude process validation. Composed trials include the separate R1 offline configured-suite and receipt experiment. The extended generic path retains the earlier first-stream truncation check. Timed successful inputs have one direct stream per occurrence at most. Exact adverse behavior was checked separately.

| Operation | Extended ms | Python ms | R2 ms | R2 CPU ms |
|---|---:|---:|---:|---:|
| Dev generic | 13.268 | 3.998 | 2.348 | 2.668 |
| Sanitize generic | 11.396 | 3.531 | 1.798 | 2.070 |
| Release generic | 5.604 | 1.081 | 0.495 | 0.549 |
| Dev composed | 14.383 | 9.592 | 2.640 | 3.061 |
| Sanitize composed | 14.090 | 8.956 | 2.617 | 2.962 |
| Release composed | 6.188 | 3.907 | 0.831 | 0.908 |

[Fresh process samples](results/cli.json) include process startup, report access, configuration and stderr. Each timing tuple contains wall ns, user seconds and system seconds. Fifty rotations per operation with no profiler, summary destination or provisioner. Five independent small-parent wait4 RSS trials per variant avoid the Python parent's inherited peak. Each timing row is a median. Malformed inputs have different diagnostic owners and exit codes. Composed admission remains experimental.

| Operation | Extended ms | Python ms | R2 ms | R2 CPU ms | Peak KiB extended / Python / R2 |
|---|---:|---:|---:|---:|---:|
| Dev | 19.31 | 62.18 | 7.82 | 8.37 | 8124 / 14564 / 7488 |
| Sanitize | 17.90 | 52.55 | 6.97 | 7.65 | 8124 / 14592 / 6976 |
| Release | 9.94 | 51.54 | 3.87 | 4.06 | 6204 / 13184 / 5184 |
| Wrong command | 18.28 | 54.98 | 7.57 | 8.21 | 7996 / 14572 / 6848 |
| Early malformed | 2.80 | 46.00 | 2.61 | 2.73 | 4796 / 12416 / 5056 |
| Late malformed | 15.51 | 42.90 | 4.29 | 4.42 | 7612 / 13568 / 6336 |

## Offline construction

[Five alternating pairs per standalone command](results/builds.json). Each pair starts with an empty Go compilation cache, then reuses that cache with a distinct output path. Neither downloads nor installation are timed. CPU includes children. Retain the initial slower cached observations. Peak RSS in this file is the parent's wait4 high-water observation and can include inherited RSS. It cannot measure simultaneous compiler memory.

| Reader | Executable bytes | Cold wall / CPU s | Cached wall / CPU ms |
|---|---:|---:|---:|
| Extended | 4,868,371 | 5.586 / 17.064 | 44.39 / 99.24 |
| R2 | 5,081,607 | 5.485 / 17.421 | 44.49 / 98.42 |

The executable grew by 213,236 bytes. All ten R2 builds matched SHA-256 `5996fd966927eed008a9f3075283d6d89d1847a66a32981425910b64949ff5b8`. The build difference is small relative to host variation. The 26-file vendor tree is 220,665 bytes including the license, metadata and excluded SIMD kernel. The active external Go files account for 216,928 bytes.
