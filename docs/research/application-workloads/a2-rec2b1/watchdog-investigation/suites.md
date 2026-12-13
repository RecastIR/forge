# Why the aggregate should wait

The corrected Dev console run used 179.646 of 180 seconds. An average
increase of **0.903 ms across its 392 native commands** would consume
the 0.354 s margin, even if everything else stayed fixed. That is about
0.28% of their combined time. An earlier isolated console run took
136.59 s and the [original aggregate](../validation.md) timed out at
180.07 s. These producers differ and the timeout is censored. They
cannot establish a reliable passing distribution.

[Raw data and JUnit identities](../follow-up/diagnosis.md) ·
[Offline reconciliation](verify.py) · [Results](summary.json)

## Attribution

Each cell gives seconds. The saved method is a subset of corrected
Sanitize executable. It is absent from Dev console. The separate
fixture test runs outside each individual 180 s watchdog.

| Work | Dev console | Sanitize executable | Saved method |
| --- | ---: | ---: | ---: |
| Fixture dependency, excluded | 5.964 | 5.795 | shared dependency |
| In-test synthetic assembly, import libraries and PE linking | 0 | 0.540 | 0.491 |
| Forge inspect | 0.444 | 0.815 | 0.683 |
| Forge lift | 39.070 | 31.543 | 3.120 |
| Executable contract | 12.529 | 12.755 | 1.370 |
| Direct opt verification and optimization | 0 | 0.969 | 0.814 |
| Direct llc object generation | 0.359 | 1.769 | 1.427 |
| Direct xcrun commands, including linking | 0.501 | 4.901 | 3.639 |
| Native child commands | 124.610 | 106.595 | 27.950 |
| Other commands | 1.047 | 0.631 | 0 |
| Residual inside elapsed time | 1.087 | 0.592 | 0.150 |
| Total inside watchdog | **179.646** | **161.110** | **39.642** |
| Remaining | **0.354** | **18.890** | within parent |

The [driver](../../../../../tests/integration/test_executable.py) invokes
Forge and the contract helper synchronously. Those totals include any
internal optimization, code generation and linking. No retained timer
can split those nested steps. The direct-tool rows count separate
children only. Native includes startup, computation, waiting and stream
handling. Residuals include Python, profiling, test setup and teardown
and timing-boundary differences. Measured setup plus cleanup totals
0.044 s in console and 0.041 s in Sanitize. Summing test, subtest and
command times together would double count work.

The separate recovery estimates of 0.184 s for Dev, 0.363 s for
Sanitize and 0.056 s for the saved subset already sit inside command
costs. Dev covered 330/330 lift and contract commands and Sanitize
248/249, missing a failed publication lift. Even removing all estimated
Dev recovery would leave only about 0.54 s. The historical reviewed
Sanitize trial took 157.406 s. Native children explain 3.271 s of
the 3.704 s observed increase to corrected. Neither comparison isolates
the causal effect of F1.

## Repeated work

[Profiler events](../follow-up/console.jsonl.gz) were grouped by child
command label, exact input SHA-256, recorded base argument and exit
status. A repeated key is a candidate for inspection. The key omits
options, output destination, ownership, subprocess environment and test
purpose. The elapsed time for occurrences after the first is an
accounting total, not a savings estimate.

- **Dev console** — 10 later CLI lifts cost 1.805 s and 12 later contract
  invocations 1.711 s. Nine of the lift repeats cross test methods and
  independent temporary directories, including broken versus read-only
  output and successful versus failing CRT streams. Contract repeats
  include the baseline and optimized variants of call inputs and
  persistent cursors, and different math-error outputs. The largest
  method, `test_crt_vfprintf` (26.698 s), checks each base and separate
  failure modes. These distinct observations must survive.
- **One immediate duplicate** — `test_branch_proofs_and_fault` compiles
  the same `branch-proof` image first for diagnostics and again at the
  head of its execution loop. The second lift took 0.127231 s. Even
  crediting that entire invocation at zero cost yields 0.481 s of
  margin and would couple diagnostic and execution preparation. This
  alone does not justify changing the test.
- **Sanitize executable** — four later keyed lifts cost 0.478 s and
  29 later contract commands 5.040 s. The [events](../follow-up/corrected.jsonl.gz)
  include different archive failures, deliberate opt, llc and linker
  failures, and attached versus detached compilation under two optimization
  settings. The unkeyed failed lift is excluded from duplicate counts.
- **Saved dispatch** — 15 distinct [fixture modes](../../../../../tests/integration/saved_import.py)
  have 15 keyed lifts and 30 distinct PE/base contract inputs. The two
  DLL import libraries are prepared once in the method. Each image gets
  its own assembly and PE link. The readiness checks inspect CLI diagnostics.
  Emitted IR at `0x140000000` and `0x143210000` feeds baseline and O2,
  including two extra corrupted-reload inputs. There are 32 optimization
  commands, 64 object generations, 64 links and 64 executions. Sixty
  returned 42 and four returned the required control fault status 125.
  Reusing results would lose independent evidence.

## Separate recommendation for native qualification

Have the maintainers of `native_console`, `native_executable` and their
CTest registration evaluate launch latency and suite organization on a
controlled host. First measure time from fresh executable publication
to child startup and first output with matched test order and CPU and
pressure observations. Include the normal worker mix and retain ordinary
commands and deadlines. If splitting the console workload is necessary,
review the full mandatory method inventory, fixture dependency, complete
receipt reconciliation, end-to-end budget and independence together
before changing registration. Do not mask an overrun by granting extra
aggregate time. The existing suites, test names and all gates stay intact.

A separately authorized, fresh qualification is warranted after the
owner demonstrates repeatable headroom with those constraints. Any
future watchdog stop must retain the failing owner evidence and prevent
further scheduling. No additional suite execution was used here.
