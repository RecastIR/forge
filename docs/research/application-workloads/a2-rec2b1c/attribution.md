# Retained costs and attribution

[Replayable inventory](inventory.json.gz) · [Receipt indexes](receipts.json) ·
[Original command traces and JUnit hashes](https://github.com/RecastIR/forge/tree/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up)

## Provenance and time accounting

The corrected products correspond to F1 `fd30bef`. The comparison build
is reviewed `3e61051` with production `b03f906`. The focused evidence was
published at `c5dfdf1`, re-examined at `7296568` and accepted at `7f29434`.
The latter commits do not identify newly built products. All three profiles
ran sequentially with only the target and its fixture. Local copies of all
three original JUnits, compressed events and six product hashes per producer
were checked. The old truncated successful streams support timing only.

| Exclusive attribution, seconds | Dev console | Corrected Sanitize executable | Reviewed Sanitize executable |
|---|---:|---:|---:|
| Native child commands | 124.610 | 106.595 | 103.324 |
| Forge lift | 39.070 | 31.543 | 30.827 |
| Executable contract | 12.529 | 12.755 | 13.193 |
| Other work including residual, by displayed difference | 3.437 | 10.217 | 10.062 |
| CTest total | 179.646 | 161.110 | 157.406 |
| Fixture outside suite | 5.964 | 5.795 | 5.796 |
| Margin to 180 | 0.354 | 18.890 | 22.594 |
| Above 144 | 35.646 | 17.110 | 13.406 |

Dev has 853 driver commands and Sanitize 777. Per-command categories
include synchronous waiting. Internal compiler, recovery, linker and
runtime components cannot be added again. Direct commands have their own
rows. The original CLI/contract recovery estimates of 0.184 and 0.363 s
are already nested. Setup and cleanup totaled 0.044 and 0.041 s.
The 39.642 s saved method includes 27.950 s of native calls, 3.120 s lift
and 1.370 s contract. It requires 32 opt, 64 llc, 64 link and 64 native
operations. It contributes no time to console. The reviewed/corrected
3.704 s difference contains 3.271 s of child time and cannot isolate F1.

## Launch ordinal hypothesis

Starting afresh per method, mark each successful lift, contract or xcrun
command. Assign the next native command to the last such mark and further
launches without another mark to subsequent. No duration threshold enters
the classification. Exact input hashes, destination, execution flags,
output routing and file identity were not all observed. This is a sequence
proxy for publication. The focused pairs test the underlying hypothesis.

| Profile | First count / total s | First min / median / max ms | Subsequent count / total s | Subsequent min / median / max ms |
|---|---:|---:|---:|---:|
| Dev console | 305 / 123.961 | 351.716 / 390.251 / 650.394 | 87 / 0.649 | 4.186 / 6.603 / 14.054 |
| Corrected Sanitize | 234 / 106.066 | 395.314 / 430.603 / 876.810 | 25 / 0.529 | 15.042 / 21.351 / 34.806 |
| Reviewed Sanitize | 234 / 102.826 | 391.104 / 432.518 / 616.208 | 25 / 0.497 | 15.205 / 20.535 / 22.357 |

A particularly useful control already exists in `test_compiled_programs`.
Both invocations per newly deployed file use identical arguments and
expected streams. Ten corrected pairs have first/second medians of
427.564/21.570 ms. Reviewed medians are 436.915/20.781 ms. In contrast,
`test_binary_redirection_and_count` changes the destination between
launches and cannot isolate launch order by itself.

## Variability across producers

Original pre-F1 local aggregate Dev and Sanitize started on the original
production revision. Dev was 85/89 with console censored at 180.067 s,
ordinary process censored at 95.048 s, managed refused and build_config
failed. Sanitize was 88/89 with the same launcher defect. Dev console
overlapped the end of build_config, guest_image and guest_process.
Sanitize executable overlapped differential then console. Build and lint
activity overlapped these historical runs. The earlier isolated Dev console
136.59 s does not repair the failed receipt.

| Separate producers, seconds | Dev executable | Dev console | Sanitize executable | Sanitize console | Release executable |
|---|---:|---:|---:|---:|---:|
| Earlier application local | 92.953 | timeout | 173.330 | 216.672 | 62.083 |
| [A2.CRT.1c](../a2-crt1/hosted/README.md) hosted | 59.017 | 125.249 | 112.637 | 218.670 | 41.503 |

The hosted run used `49135161482-1-c85788f7a2f16b909932153f09c5f0c56c07cc8b`.
It predates saved dispatch. Its three original artifact ZIPs were rehashed.
Host, source, load and observer differences preclude a regression estimate.
No local result establishes a hosted tail probability.

## New direct observations

The [48 rows](timings.csv) report nanoseconds. [Summary](summary.json)
gives count, minimum, median and maximum in milliseconds. Each launch has
an independent terminal result. The same 20 Sanitize files each had two
mandatory launches. The eight greeting observations came from eight
fresh files. All 28 post-use digests were distinct.

| Producer and launch | n | Wall min / median / max ms | Parent / waited children median CPU ms | Smallest nominal margin s |
|---|---:|---:|---:|---:|
| #129 Dev greeting | 4 | 383.625 / 456.497 / 630.446 | 1.605 / 9.538 | 9.370 |
| #129 Sanitize first | 20 | 413.707 / 423.951 / 434.829 | 1.968 / 30.345 | 29.565 |
| #129 Sanitize second | 20 | 20.251 / 21.696 / 23.725 | 3.113 / 16.401 | 29.976 |
| Main Dev greeting | 4 | 380.614 / 386.156 / 388.250 | 1.627 / 10.483 | 9.612 |

Nominal margin subtracts the entire parent call from the 10 or 30 s
argument. CPython starts the communicate timeout after construction.
The figure is conservative and does not measure a kernel timer.

**Every Sanitize pair had a slower first call.** The within-file difference
ranged from 389.981 to 413.691 ms, with a median of 401.912 ms. The two
calls shared method, deployed file, arguments, working directory, PATH,
symbolizer settings and expected bytes. The parent checked device, inode,
size and modification/change timestamps around each use and hashed the file
after the last use. The records contain the digest, not a filesystem audit.
Fresh publications in the complementary probe pass produced different bytes.
Comparisons across passes match the semantic input, variant and launch
ordinal. No result or published file crossed a trial boundary.

### What the clock sees

[Observer](observe.py) brackets the original synchronous `subprocess.run`.
It checks the input when present. The successful lift or contract return
is an upper bound on when the producer had finished writing its output.
It is not the final deployment timestamp. The gap to the first launch
includes driver assertions, possible readobj, relocation/deletion work,
metadata checks and recording. Its median was 4.231 ms on #129 Dev and
19.194 ms on Sanitize. For a second launch `since_producer` includes the
first invocation. CPU is process time and the change in waited-child user
plus system time on the serial driver. The source splits user and system.

On detailed calls only, CPython 3.12 line and return callbacks record
the first visible identity after fork/exec returns, the exec error pipe
read, Popen constructor return, pipe reads by stream including EOF,
entry to the final wait, decoded status after direct wait, completed
communication and context exit. `closed` means Python completed its
ordinary direct-child path. The probe never becomes a waiter.
No child instrumentation, first instruction, kernel exit timestamp,
scheduler trace, code validation event or process-group retirement was
observed. The first independent sign of activity can be a pipe read with
data. EOF alone supplies no guest output. Neither establishes guest entry.

| Detailed calls, median ms | n | Identity / exec pipe / constructor from request | Constructor to first read | First read to return | First data from request (n) |
|---|---:|---:|---:|---:|---:|
| #129 Dev | 2 | 0.954 / 1.442 / 1.491 | 454.230 | 0.776 | 455.721 (2) |
| #129 Sanitize first | 10 | 2.167 / 2.637 / 2.708 | 421.314 | 0.295 | 412.724 (2) |
| #129 Sanitize second | 10 | 3.854 / 4.600 / 4.690 | 17.575 | 0.173 | 20.870 (2) |
| Main Dev | 2 | 1.011 / 1.507 / 1.557 | 385.541 | 0.883 | 387.098 (2) |

First data on Sanitize came only from fault diagnostics. The other
detailed launches there were silent. On first Sanitize launches median
stream drain, wait-to-status, status-to-collection and collection-to-close
were 0.109, 0.022, 0.089 and 0.008 ms. These are nested intervals with
different observation boundaries. Medians need not sum to a row total.

The dominant measured interval follows handoff and precedes visible
data or EOF. Repeating the required work on the same deployment collapses
that interval. Ordinary parent setup, final collection and measured child
CPU cannot explain most of the gap. This supports a first-launch cost
associated with fresh publication in this sample. Runtime setup, host
services, file activity, off-CPU delay and guest execution before the
first observable event remain inseparable. This evidence does not
identify a particular macOS service, CPU contention or a sanitizer defect.

### Observer controls

Delta is detailed minus minimal on the same input/variant and ordinal,
in ms. `setup` runs from the begin stamp through journal flush, hook
installation and CPU sampling to request. It lies outside launch wall.
The hook teardown, stream storage and digest work also lie outside wall.
Both arms include outer timing, file checks and recording. Their common
cost versus an untouched invocation is unmeasured.

| Matched launches | n | Wall min / median / max | Parent CPU median | Setup median |
|---|---:|---:|---:|---:|
| #129 Dev | 2 | −104.330 / −50.538 / +3.253 | +0.627 | +1.121 |
| #129 Sanitize first | 10 | −11.382 / −1.692 / +15.269 | +1.774 | +1.084 |
| #129 Sanitize second | 10 | +0.024 / +1.437 / +3.474 | +2.594 | +1.887 |
| Main Dev | 2 | +3.649 / +5.373 / +7.097 | +0.623 | +1.144 |

The probe has measurable cost, particularly on a short second call.
Negative differences include ordering and host variation. The paired
first-use effect is much larger and also occurs without hooks. No overhead
has been subtracted from any observation or extrapolated as a saving.

### Three-worker failure

[CTest](evidence/dev.ctest.log.gz) started all three scripts after the
fixture and before the first timeout. A single 185.834 s outer invocation
included a 5.705 s fixture and three overlapping 180.104 s failures.
There was no remaining margin. These are censored times, with no completed
suite distribution. The last visible Console success was
`test_embedded_abort_result`. The same 25-method prefix used 96.085 s and
236 native calls in the retained isolated profile. Its historical cost
does not tell us when the new prefix ended, how many new children ran or
which operation was interrupted. The two companions emitted no JUnit text.
The selected cohort shows that failure remains possible without concurrent
heavy builds. One cohort cannot isolate overlap causality or predict the
full scheduler's tail.
