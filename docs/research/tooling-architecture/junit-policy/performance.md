# Complete policy performance and resources

[Raw samples and report identities](performance.json) · [Driver](resources.py) ·
[Go benchmarks](../../../../tools/ctest-junit/benchmark_test.go) ·
[Historical parser measurements](../junit-reader/performance.md)

On this Apple M2 Max, macOS 26.7.3 arm64, the prebuilt Go command completed
a standalone check in **6.38–11.44 ms** across nine report medians. Python
took **30.54–37.65 ms**. Inside a running process, a complete Go gate took
**2.07–3.12 times** the Python time. These results support evaluating the
prebuilt command for standalone callers. They do not establish a benefit
for callers already running Python.

## Method

Run the [offline setup](validation.md#reproduction), then from the root:

```sh
python3.12 -B "$p/resources.py" --record build/performance.json
```

The driver verifies the same archive members for both paths and uses
the original Python reader from the pinned revision. It checks command
status and both streams on every timed invocation, and compares the
full projection separately. The pre-CI.5 case is a deliberate rejection
on both sides. Go 1.27.4 and Python 3.12.16 run on the same host. The
Python command uses `-B`. No hosted workers or native test executions
are involved.

Each standalone pair alternates order over 20 repetitions with captured
output, including process launch, file access, XML and policy. Three
additional runs per command use `/usr/bin/time -l` for peak resident
memory. Values below are medians. The binary was **4,401,890 bytes**.
Five builds in separate empty Go caches took a median **1.971 s**
(range 1.963–2.088 s). Rebuilding against each populated cache took
**83.71 ms** (82.44–84.57 ms). These builds include the standard library.

## Standalone command

Pairs are Go / Python. Allocation columns are the Go in-process complete
gate, excluding process and report acquisition.

| Report | Exit | Wall ms | Peak RSS MiB | Bytes/op | Allocs/op |
| --- | ---: | ---: | ---: | ---: | ---: |
| CI.5 Dev | 0 | 9.60 / 32.68 | 9.23 / 18.70 | 2,167,739 | 4,199 |
| Pre-CI.5 Dev | 1 | 8.81 / 31.98 | 7.67 / 18.66 | 1,852,015 | 2,650 |
| Historical Release | 0 | 6.39 / 30.70 | 6.69 / 17.61 | 1,425,515 | 285 |
| A1.CPU.1 Dev | 0 | 9.84 / 32.87 | 9.44 / 18.80 | 2,177,580 | 4,306 |
| A1.CPU.1 Sanitize | 0 | 9.62 / 32.69 | 9.41 / 18.81 | 2,181,764 | 4,308 |
| A1.CPU.1 Release | 0 | 6.38 / 30.54 | 6.70 / 17.61 | 1,426,191 | 285 |
| A1.CPU.2 Dev | 0 | 11.44 / 37.65 | 9.36 / 19.28 | 2,251,172 | 4,386 |
| A1.CPU.2 Sanitize | 0 | 10.98 / 35.55 | 9.31 / 19.11 | 2,254,388 | 4,384 |
| A1.CPU.2 Release | 0 | 7.11 / 32.98 | 6.72 / 17.62 | 1,426,083 | 285 |

Standalone filter generation took 3.42 / 29.43 ms for native and
3.47 / 29.51 ms for Release, with peak RSS of 4.75 / 17.22 MiB and
4.67 / 17.22 MiB respectively. In-process filter generation took about
1.4 / 43 µs for native and 0.2 / 5 µs for Release. Launch and imports
account for most of the standalone filter cost.

## In-process operations

Each Go benchmark ran five samples of at least 100 ms with allocation
reporting. Python used five batches of 30 calls with GC enabled. Facts
includes XML decoding and extraction of the same ordered attributes, flags
and streams. Policy starts from each reader's parsed cases and performs
all applicable checks. Lift isolates all three groups and includes each
implementation's normal inventory reads. Complete starts with the report
bytes and evaluates the selected gate. Evidence starts with the same bytes
and builds the native projection, including its missing list. Neither
complete operation serializes JSON. These are separate measurements and
should not be summed.

| Report | Facts ms | Policy ms | Lift ms | Complete ms | Evidence ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| CI.5 Dev | 5.196 / 2.051 | .373 / .587 | .302 / .347 | 5.574 / 2.686 | 5.590 / 2.726 |
| Pre-CI.5 Dev | 4.885 / 1.934 | .059 / .212 | — | 4.937 / 2.104 | 4.946 / 2.155 |
| Historical Release | 2.585 / .819 | .051 / .035 | — | 2.628 / .846 | 2.623 / .867 |
| A1.CPU.1 Dev | 5.204 / 2.082 | .374 / .589 | .301 / .346 | 5.625 / 2.719 | 5.673 / 2.762 |
| A1.CPU.1 Sanitize | 5.221 / 2.090 | .372 / .591 | .300 / .349 | 5.646 / 2.722 | 5.642 / 2.772 |
| A1.CPU.1 Release | 2.605 / .814 | .052 / .035 | — | 2.628 / .844 | 2.626 / .873 |
| A1.CPU.2 Dev | 6.026 / 2.339 | .397 / .624 | .314 / .351 | 6.375 / 3.051 | 6.503 / 3.008 |
| A1.CPU.2 Sanitize | 5.896 / 2.357 | .397 / .605 | .311 / .352 | 6.305 / 3.012 | 6.344 / 3.039 |
| A1.CPU.2 Release | 2.608 / .845 | .052 / .039 | — | 2.740 / .877 | 2.662 / .947 |

The pre-CI.5 input has no eligible groups. Release selects none. Go spends
roughly 94% of its current native gate time acquiring typed XML facts.
On A1.CPU.2 Dev the facts difference alone is 3.69 ms, larger than the
3.32 ms complete difference because Go policy is faster once facts exist.
The small Release selection has little work to offset in-process parsing.
The Release policy difference is under 20 µs on these inputs. This agrees
with the earlier tokenizer profile and leaves D03 intact. The Go validator
reads the inventory once while the Python implementation reloads per group.
The measurements cover one local machine, warm repeated invocations and
the retained workloads. They do not predict hosted timing or native
qualification budgets.
