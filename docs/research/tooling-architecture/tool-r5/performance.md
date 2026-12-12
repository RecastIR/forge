# Completed-stage cost and memory

[Raw observations](evidence/cost.json) · [Measurement driver](measure.py) · [Caller inventory](README.md#ownership-today-and-in-replay)

Local Darwin arm64, macOS 26.7.3, Go 1.27.4, CPython 3.12.16. The three trees are integrated main `137e807`, accepted R4 `c61a732` and [R5 implementation](https://github.com/RecastIR/forge/commit/1b0c3a0a5a4582ede876c89e70ad3ac91b2a6e60). The R4 worker SHA-256 was `ebdd7e54ced0214c5487ec7dee036c99148d8ce76441d5193155206ba3f89bd3` and R5 was `a17d5d5319700cf6dcab7ec04fc04c7f2c692964f5393d11bc36a46fbd09ad08`. Cold and cached builds agreed for each version.

## Operation medians

Each cell gives **wall ms / CPU ms / peak RSS MiB**. Twelve observations rotated the first implementation measured. The final column counts named external programs in separate traces in the same implementation order.

| Completed operation | Shell and Python | Shell and sealed R4 | Sealed R5 | Programs |
| --- | ---: | ---: | ---: | ---: |
| Dev | 73.24 / 66.19 / 23.83 | 80.63 / 41.15 / 9.95 | 61.57 / 26.67 / 10.33 | 8 / 10 / 3 |
| Sanitize | 73.48 / 66.10 / 23.80 | 80.06 / 41.31 / 9.64 | 62.54 / 26.91 / 10.59 | 8 / 10 / 3 |
| Release | 60.13 / 54.31 / 22.39 | 70.29 / 32.28 / 7.25 | 59.70 / 23.76 / 7.86 | 5 / 7 / 3 |
| Dev then Sanitize | 133.68 / 121.87 / 23.88 | 146.11 / 74.33 / 10.08 | 63.44 / 30.94 / 11.97 | 15 / 19 / 3 |
| Dev Make 42 with inspection | 62.22 / 56.76 / 23.91 | 69.11 / 33.67 / 10.12 | 58.79 / 25.86 / 10.52 | 5 / 7 / 3 |
| Dev without summary | 63.63 / 57.76 / 23.95 | 70.30 / 34.32 / 9.94 | 56.66 / 24.43 / 10.52 | 6 / 8 / 3 |

These are full **completed** operations from launch to exit, including evidence reads, checks, admission, diagnostics, stage records and, for Go, sealed verification. Main's `stage` function is extracted unchanged. A shell fixture emits the retained nested observations and returns the selected external status. The Python arm invokes the integrated gate. The R4 arm invokes protected `--admit` for each report. R5 takes the same observations on stdin and performs all publication itself. Every sample verifies exit, stderr and output records. The [separate integration comparisons](validation.md#stage-evidence) check the launcher and file formats.

Preparation, provisioning, preflight, filter generation, builds, actual CTest time, layout, Xcode and independent checks are outside this clock. Summed archived seconds would double count stages. The Dev summary difference was 9.61, 10.33 and 4.91 ms respectively. It includes all associated file work and shell clock calls. These short local samples cannot resolve small differences reliably, particularly Release.

The ordinary native action admits one report per job at 3 or 2 workers by default. The presets action has one Release gate. Matched-host stage calls are separate too. A local `--native` has two serial reports at the default one worker. Only that operation amortizes verification across both. Matched qualification rounds run a separate Python trial owner per plan and contribute no calls here. There is no cross-job batching.

* One inspection and one XML parse per report on these paths, including Make 42. Python and R4 use one gate command per report. R5 uses one protected invocation with one or two internal calls. A separate unsealed overlay counts actual R5 entry and parser visits. Python and R4 counts follow their single parse sites and traced gate calls.
* `wait4` supplies elapsed-process resource observations including waited children for CPU. A monotonic clock measures wall time. For RSS a small Go parent passes stdin through and reads child high-water usage independently, three trials per ordinary profile. Peak RSS is neither summed across processes nor equivalent to Go allocations.
* Shell tracing counts the initial launcher, `date`, interpreter, nested sealed entries, `uname` and `shasum`. Owner and worker replace the process image. Counts exclude shell-only forks and possible utility descendants. R5 has zero report-processing child processes. No shell trace carrying a capability is retained.

## Construction and retirement

Each implementation used one fresh job and its private Go cache, then a second establishment after retiring the first. Values are seconds of wall time from a verified local archive. The ledger includes CPU, peak RSS and receipt hashes.

| Worker | Bootstrap | First establish | First retire | Cached establish | Cached retire |
| --- | ---: | ---: | ---: | ---: | ---: |
| R4 | 5.880 | 1.851 | 0.044 | 1.363 | 0.043 |
| R5 | 6.234 | 2.015 | 0.047 | 1.472 | 0.044 |

The R5 first job costs about 8.30 seconds before adding consumption, excluding download and checkout. Even cached construction dominates these operations. The measured gain is removing repeated gate launches and shell publication boundaries within a job. This does not establish an end-to-end installation saving or a hosted speedup.

## Sequential memory and cancellation

The private stress copies expand both XML reports separately to 256 MiB with 192 MiB retained payload, including attributes and split output elements. Other inputs remain as captured. Both admissions have to pass. [R4 limits](../tool-r4/resources.md) apply per report. The operation adds a 1 MiB observation envelope and at most two rows. Each call owns its bounded bytes and facts. The next call receives only the selection and its own inputs. The results hold statuses and any publication error.

| R5 pair | Median peak RSS | Cumulative allocated bytes | Allocations | Live Go heap bytes after forced GC | Calls / parses |
| --- | ---: | ---: | ---: | ---: | ---: |
| Original | 11.97 MiB | 6,584,584 | 13,958 | 231,168 | 2 / 2 |
| Expanded | 756.59 MiB | 1,030,776,912 | 14,035 | 264,784 | 2 / 2 |

Two protected stress repetitions took a median 555.45 ms wall and 517.96 ms CPU. Counters come from one separate instrumented run per profile. Forced GC measures reachability after return. It cannot establish when the allocator will reclaim each buffer, or the maximum in-flight memory. Neither R4's 717.53 MiB observation nor this one is a ceiling. There is no concurrent parsing.

An initial signal test incorrectly expected Dev to be unfinished at a fixed delay. The corrected test waits for the Sanitize external record in a second expanded operation, checks the live lock, sends TERM and waits for exit. The worker returned 130. Dev and its oracle remained successful, Sanitize had no oracle success and the shared lock was released. This is an observed interruption window, with no assertion of a guaranteed cancellation latency.
