# Where the time goes

[Complete tables](observations.md) · [baseline calls and process counts](results/baseline.json) · [current calls](results/gate.json) · [builds](results/builds.json) · [sessions](results/sessions.json) · [parser profiles](xml/README.md)

## Three distinct costs

1. **Launch and current applicability dominate protected #112.** The Release filter is the clean control. Outputs match exactly and neither side parses a report. It took 2.10 ms bare, 78.15 ms protected and 46.05 ms Python. A no-op Python interpreter took 13.54 ms and a tiny external executable 1.30 ms. The Python CLI includes its imports and option handling. The protected path starts Python too.
2. **Go's incumbent XML reader is slower in process.** On Dev, 93.15% of profiled CPU samples in the unchanged walk included RawToken. Narrower extraction saved little. The largest independent opportunity was a different strict decoder, followed by avoiding repeated parsing and transfer. See [parser attribution and limits](xml/README.md).
3. **Construction dominates small jobs.** The measured cold and cached costs remain seconds, even when a gate takes milliseconds. A compilation cache avoids recompiling packages. It does not avoid authenticating the installation or publishing an independently usable executable.

### Unchanged #112

The Dev bare and protected paths took 18.72 and 94.17 ms. Median additional time across paired observations was **76.41 ms**. Sanitize, Release and a wrong-command report show similar protection overhead. The Python gate took 59.47 ms on Dev in that run. The #112 worker omits configured-suite and process checks and accepts the wrong command. That cross-language difference has no valid interpretation as a gate speedup. [Reconciliation controls](results/parity.json) are compared separately.

The instrumented Dev run took 97.22 ms versus 94.17 uninstrumented. Filter took 81.01 versus 78.15. The extra 3.05 and 2.87 ms are differences of run medians, including noise. The harness adds runpy, nested timers and writing the trace. Its startup bucket includes the shell, interpreter, imports and harness. Individual medians are nonadditive.

| Dev, instrumented phase | Median ms | Interpretation |
|---|---:|---|
| Startup through loaded verifier | 46.461 | Recurring bootstrap dominates. No-op interpreter time is only part of it. |
| Git subprocesses | 7.830 | Checkout, metadata, exclusions and revision are queried independently. |
| Driver digest | 13.754 | Checks continued installation identity. No compiler launch on this fast path. |
| Worker digest | 4.380 | Establishes present artifact identity. Retain this proof. |
| Source hashing and other manifest work | 0.528 and 1.360 | Cheap here, important for additions and stale inputs. |
| Lock and receipt | 0.011 and 0.281 | Removing these would sacrifice protection for little gain. |
| Host, pin, ownership, other checks | [Individual rows](observations.md#instrumentation) | Includes measured residual before exec. |
| Exec to wait | 18.475 | Handoff, worker, final trace overhead and parent wait. |

A traced ordinary filter used six PIDs with successful execs and eight images, including five Git commands in the traced checkout layout. Bare Go and Python used one each. Cold and cached v2 builds used 205 and 27 such PIDs. Explicit full verification took 155.65 ms. Trace runs are separate from timings. The historical four-Git result used another root layout. [Prior observations](https://github.com/RecastIR/forge/blob/3e7fca9a113c5dadccb4b7405dcc48244a5f7440/docs/research/tooling-architecture/junit-integration/boundary-validation.md) remain intact.

The #112 instrumented build medians were 8.892 s cold and 1.955 s cached. Cached installation verification consumed 1.394 s, discovery before/after 84/77 ms, compilation 226 ms, staged validation 30 ms and publication under 3 ms at summed phase medians. Compare 7.242 s for cold compilation. Historical prebuilt results excluded most of that work. Acquisition and pair lookup are separate from these build measurements.

## Current report admission

All four implementations match the pinned 54 outcomes including summaries. Wrong-command rejection is the adverse gate timing. One operation includes startup, completed XML, configured inventory, fresh lift access as applicable, receipt and method checks, stream policy, budgets and final rendering. Gate times exclude upstream execution, producer/artifact admission and subsequent aggregation on both sides. The opt-in Go protection uses the [proposed session contract](trust.md). Python has no equivalent external installation check. Isolate the cost of protection by comparing each worker against itself.

| Median ms | Dev | Sanitize | Release | Wrong command |
|---|---:|---:|---:|---:|
| Integrated Python | 66.19 | 83.66 | 79.30 | 68.32 |
| Extended #112, bare / protected | 24.34 / 29.02 | 26.85 / 33.35 | 11.69 / 21.61 | 22.37 / 29.37 |
| Narrow standard, protected | 30.33 | 32.66 | 21.89 | 31.22 |
| xmltext, bare / protected | 10.15 / 17.78 | 10.81 / 18.69 | 5.46 / 14.96 | 9.86 / 17.66 |
| Helium, protected | 25.89 | 32.52 | 23.31 | 26.88 |

On Dev the protected xmltext median is 73% below the incumbent CLI and 39% below the protected extended standard reader. The median paired saving relative to Python is 48.99 ms (descriptive 95% bootstrap interval 46.52–54.16). A late broken document took 21.66 ms even bare with xmltext because of the diagnostic walk. Python and Go both reject it but their XML diagnostics differ. The malformed timing is descriptive only.

**Warm callers matter.** Integrated Python parsed Dev in 3.66 ms, evaluated pre-parsed policy in 6.81 ms and completed both in 12.26 ms. An 8.01 ms in-process Python evidence projection already beats a new protected worker. Keep the consumer in process. [Python batches](results/inprocess.json) use the existing policy functions, fresh inventory reads and a memory sink. They measure projection separately from a 0.048 ms encoding of that small deterministic projection. Full fact serialization has a different shape and cost. The proposed gate passes typed data internally and emits no fact JSON.

The [Go allocation trial](results/allocations.json) on Dev recorded 2.77 MB and 6,999 allocations/op with the extended parser, 1.87 MB and 4,926 with xmltext, 5.47 MB and 4,742 with Helium. Policy itself used about 567 KB/op. The standalone allocation trial showed marked speed variance even for identical policy code across binaries. Do not rank CPU speed by these short sequential subbenchmarks. See repeated operation and paired CLI results instead.

The [interleaved repeat](results/repeat.json) used seven rotating batches at two schedulers and 250 ms per benchmark. Dev policy medians converged to 1.59–1.72 ms. Complete in-process medians were 13.64 ms extended, 14.02 ms narrow standard, 3.66 ms xmltext and 5.83 ms Helium. The first campaign’s 15.69 ms xmltext result did not reproduce in this trial. The original samples remain available. Scheduler setting, order, process reuse and host load differ. No single cause is inferred.

## Session economics

Each batch reopens the files and repeats admission. An already established xmltext session consumed 18.14 ms for one Dev check, 61.32 ms for ten and 236.50 ms for fifty. Equivalent separate Python CLI calls took 66.13, 653.68 and 3,184.42 ms. The extended standard reader took 29.38, 163.90 and 780.62 ms. One Release filter plus gate across two independent invocations took 20.79 ms for xmltext versus 105.50 ms for Python. Go revalidates session inputs on each launch. The repeated batch is a feasibility workload with stable inputs and one owner, not the frequency of a real job.

| Illustrative total including construction | One Dev | 50 Dev | Release pair |
|---|---:|---:|---:|
| Python, installed | 66 ms | 3.184 s | 105 ms |
| xmltext, cold construction | 10.462 s | 10.680 s | 10.465 s |
| xmltext, cached construction | 2.474 s | 2.692 s | 2.477 s |
| Extended standard, cached construction | 1.894 s | 2.646 s | 1.892 s |

These totals **add separately measured medians**. A [separate direct check](repeat.py) actually timed private publication through one successful protected Dev exit, including both builds, all checks and output capture. Five fresh/cached pairs gave 9.883 s cold and 2.288 s cached. The observed differences from the illustrative totals show why small cross-run differences are unreliable. The [two-operation traces](results/images.json) show only a launcher and an exec into its worker per variant. No recurring Python, Git or Go driver process. The estimates exclude installation/download, environment creation, CTest itself and OS cache control. The cached standard reader's smaller build cost cancels the xmltext advantage even at 50 in this model. Against existing CLI calls, a 48.99 ms paired saving implies roughly 214 independent calls to repay cold xmltext construction and 51 for cached construction. Real Dev and Sanitize jobs need one standalone gate each. No CI speedup is established. Prioritize ownership and warm reuse. Do not build solely to accelerate a single call.

## Complexity and method

The baseline production reader has 1,059 Go lines across six non-test files plus the 695-line verifier. The staged prototype retains that reader, adds 480 lines of report admission, a 135-line launcher, 100 lines of shared adapter facts and 65 xmltext-specific lines. It also uses Python for research construction and data extraction. This demonstrates fewer runtime boundaries and compiler-independent use under a restricted contract. It does **not** demonstrate a net reduction in source size or complete Python retirement. Elimination of the compatibility fallback, duplicate policy and experiment scaffolding needs separate evidence.

The private launcher is 4,308,428 bytes and the xmltext worker 5,234,897 versus a single 4,863,947-byte #112 reader. One session directory holds two binaries, a lock and a receipt (about 9.8 KB including research metadata versus about 2.6 KB v2). No marker, index, persistent XML or cross-job sharing. The compilation cache and prefetched module store are separate. The linked nonstandard package counts including the command are one for each standard variant, four for xmltext and 36 for Helium. See [build table](observations.md#private-session-build).

Linux amd64, Xeon Platinum 8573C, four CPU quota, 16 GiB, CPython 3.12.14, Go 1.27.4. Runs serialized across experiments. Fifty rotating rounds per CLI variant and operation, twenty sessions, twenty separate profiles, five matched fresh/warm compiler-cache pairs. First observations and tails retained. Cold means empty Go compilation cache, with downloaded modules present. Full build CPU includes children. Sample maximum RSS is not a simultaneous sum. Production-call timings use wait4, wall time and user plus system CPU. Use the separate small-parent RSS samples to avoid the Python parent's inherited high-water floor. Stage file writes are tested for parity and excluded from latency, where stderr is captured. No profiler inside the headline CLI calls.

[Summary generator](summarize.py) reports inclusive quartiles and percentile intervals from 3,000 seeded paired-median resamples. Small samples, shared host effects, changing load, possible autocorrelation and fixed report order limit generalization. In particular Python Dev varied from 59.47 to 66.19 ms across campaigns. Compare like rotations only. No native macOS, hosted CI, Windows or new qualification measurements.
