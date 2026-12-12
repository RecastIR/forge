# Local cost of the complete live operation

[Driver](measure.py) · [Raw trials, phase clocks, launch counts and session costs](evidence/measure.json) · [Resource controls](evidence/resources.json)

The candidate reduced counted launches and still took longer on these small fixtures. Median wall time rose by 31.2 ms for Dev, 37.6 ms for Sanitize and 40.6 ms for Release. No application or hosted saving is established.

## Matched observations

Native Darwin arm64, CTest 4.5.1, two CTest workers, build parallelism two. Current main `02fd39b` supplies the Python stage functions and the unpatched comparison workflow. The protected R6 worker at `9e8739a` runs its handoff in a separate private projection of the same fixture. The [validation record](validation.md) identifies the inputs. One provision and warm-up per preset precede five alternating Python and R6 trials and an additional tracing trial outside the sample. Each operation reconfigures and builds, lists and runs the configured suite, performs admission, publishes timing, summary and output, and verifies the observed workload. Preparation, snapshotting by the caller and independent verification are outside the clocks. R6's own source and evidence checks are included. Results are descriptive.

The third arm establishes the accepted R5 worker at `016ab9f` separately. It replays copies of each successful R6 report and original inventory, using its measured three steps, physical root, original run ID, Make exit and digests. Replay excludes build, preflight and execution. Its output records matched the successful live stage. Comparisons cover one report at a time.

| Preset | Owner | Median wall ms (range) | CPU ms | Peak RSS MiB | Counted launches |
| --- | --- | ---: | ---: | ---: | ---: |
| Dev | Python | 828.7 (824.4–830.7) | 949.2 | 26.23 | 108 |
| Dev | Live R6 | 859.8 (854.5–880.5) | 956.2 | 26.16 | 98 |
| Dev | R5 replay | 54.3 (54.0–56.4) | 21.4 | 7.50 | 3 |
| Sanitize | Python | 1413.1 (1406.5–1439.6) | 1870.2 | 38.27 | 108 |
| Sanitize | Live R6 | 1450.8 (1428.7–1500.8) | 1879.1 | 38.33 | 98 |
| Sanitize | R5 replay | 54.3 (53.5–55.6) | 21.7 | 7.44 | 3 |
| Release | Python | 736.9 (723.3–742.3) | 689.2 | 25.95 | 23 |
| Release | Live R6 | 777.4 (771.9–818.4) | 704.1 | 26.00 | 17 |
| Release | R5 replay | 53.0 (52.4–53.7) | 20.0 | 6.59 | 3 |

Wall uses the caller's monotonic clock through exit. CPU and RSS are medians from Darwin `wait4` on the launched command. CPU includes waited work and may exceed wall time. RSS is an observed high-water value with no sum across simultaneous descendants. Both Release paths include Python filter generation. For R6 this separately measured process contributed a median 37.3 ms. The driver adds its time and CPU and takes the larger peak RSS.

Launch counts cover the initial launcher, traced named shell commands, Make and workflow, configure and build commands, both CTest launches and the 89 or seven observed test commands. R6 and R5 count the launcher's `uname` and `shasum`. Exec replaces the launcher image. The Python shell also uses `date` six times for native and three for Release. Counts omit shell-only forks, compiler, build-system, utility descendants and internal tool discovery. They are observations at the named boundaries. Raw shell traces containing job credentials are discarded. R6 launches no report-processing child.

## Phase observations

Median milliseconds. Python phase probes were separate from the complete trials. Python registration measures the actual subprocess call. Validation includes its file write. Execution measures the workflow call with its timing emission. Report read and XML parsing share one `ElementTree.parse` call, so that column also includes finding the cases. Policy includes inventory and evidence checks before summary. No extra parse was inserted.

| Python | Registration | Validation | CTest | Read and parse | Policy | Summary |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dev | 12.532 | 1.357 | 226.027 | 0.369 | 3.018 | 0.128 |
| Sanitize | 12.008 | 1.319 | 667.450 | 0.366 | 3.043 | 0.148 |
| Release | 9.788 | 0.636 | 105.129 | 0.123 | 1.316 | 0.125 |

The shell stage function around a successful empty action wrote thirty complete sets of output, timing and summary records in 208.1 ms, averaging 6.94 ms each. This separate estimate includes its subshell and date commands. Native publishes two such records and Release one.

| Live R6 | Registration | Validation | CTest | Report binding | Admission | Recheck | Publication |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Dev | 10.806 | 0.865 | 220.207 | 0.120 | 1.400 | 9.749 | 0.326 |
| Sanitize | 10.857 | 0.832 | 675.173 | 0.128 | 1.367 | 9.826 | 0.378 |
| Release | 8.244 | 0.473 | 104.558 | 0.118 | 0.514 | 9.379 | 0.257 |

R6 process clocks run from successful start through wait. Validation includes retaining and binding JSON. Report binding measures the post-wait identity check and hashing. Admission includes R4's independent bounded reads, checks, single XML parse and policy. Recheck covers the post-admission source, graph, executable, inventory and report verification. Publication is the remaining time inside the shared R5 stage finish, including summary and stage records. Other checks, nested timing, subprocess creation, handoff, configuration, build, final claim handling and event-file writes contribute to total wall time. These phase medians cannot be added to reconstruct a trial. CTest execution varies independently and is never credited as a tooling improvement.

## Session costs and memory

One fresh session per worker, in milliseconds of wall time, seconds of CPU and MiB of peak RSS. Both private installations and caches were removed before consumption. No persistent service, job sharing or cross-job compiler cache was used.

| Worker | Phase | Wall ms | CPU s | RSS MiB |
| --- | --- | ---: | ---: | ---: |
| R6 | Bootstrap | 6432.58 | 15.0724 | 308.16 |
| R6 | Establish | 2103.84 | 5.3648 | 128.91 |
| R6 | Retire | 40.86 | 0.0098 | 5.42 |
| R5 | Bootstrap | 6141.22 | 15.0616 | 300.48 |
| R5 | Establish | 1933.83 | 3.8306 | 109.70 |
| R5 | Retire | 41.18 | 0.0093 | 5.50 |

R6 incurred 8.54 seconds before consumption, excluding checkout and download. With one median Dev run and retirement that would be about 9.44 seconds. The live fixture reports are small, about 34 KiB native and 8 KiB Release. The [R4 resource profile](../tool-r4/resources.md) remains in force. In 31 separate limit samples the dense accepted shape reached 716.3 MiB, the fragmented 192 MiB payload reached 654.2 MiB, and an over-limit dense input reached 716.3 MiB. These observations provide no upper bound on process RSS. Preserve sequential report ownership and full provenance checks. The data does not justify another standalone parser or launcher optimization.
