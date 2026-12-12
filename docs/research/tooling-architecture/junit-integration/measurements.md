# How much work would move?

## Local measurements

Linux x86-64, 4 CPU allocation, 16 GiB, Python 3.12.14 and Go 1.27.4. [Raw samples](callers.json) record 20 sequential wall-clock observations per alternative in rotating order, using the same report bytes and prebuilt executable. Tables show medians in milliseconds. [Method](bench.py) includes process startup, file reads, JSON production, pipe transfer, Python decoding and strict validation wherever those occur. No hosted execution, cache-hit forecast or end-to-end CI claim.

### Standalone

| Operation | Python | Go | Saved | Cold / cached build break-even calls |
| --- | ---: | ---: | ---: | ---: |
| Third Dev native gate | 34.677 | 11.877 | 22.799 | 212 / 8 |
| Second Sanitize rejected gate | 33.238 | 11.258 | 21.979 | 220 / 8 |
| Third Release gate | 29.320 | 5.525 | 23.795 | 203 / 8 |
| Release filter | 29.960 | 2.162 | 27.798 | 174 / 7 |
| Native filter, control only | 28.824 | 2.294 | 26.529 | 182 / 7 |

[Five isolated builds](builds.json) took **4,818.38 ms cold** and **168.35 ms cached** at median. [The driver](builds.go) used an empty compilation cache per pair and removed the executable before the second build. All ten products matched SHA-256 `ed08afabae0a490991157250757a07de3be9da837d974601f7205c6527d481d1`. Storage was 4,541,311 executable bytes plus 46,402,741 logical cache bytes per fresh root, excluding Go, receipts, staging and growth with edits. Cold refers to Go's compilation cache. OS file caches were uncontrolled.

Break-even rounds up build time divided by unrounded median savings. One Release filter plus gate saves about 51.59 ms, requiring 94 cold or four cached pairs. Ordinary Dev and Sanitize each use one standalone gate and presets use one pair. Even warm rebuilding every time is expensive at that frequency. A local session reusing a verified tool can amortize the build. These estimates exclude [tool acquisition](integration.md#ci-placement), selection verification, staging and per-use identity checks. Measure those on real runners before approving any resource claim.

### Complete report-dependent caller operations

| Operation and input | Current Python | A · Go per projection | B · Python reuse | B · Go reuse |
| --- | ---: | ---: | ---: | ---: |
| Host, third Dev | 6.708 | 15.846 | 3.733 | 13.098 |
| Trial, third Dev | 11.216 | 40.189 | 7.970 | 27.591 |
| Trial, second Sanitize | 11.264 | 40.038 | 8.149 | 26.660 |
| Trial, absent name | 7.329 | 34.208 | 5.465 | 23.326 |
| Trial, invalid XML | 7.933 | 37.494 | 5.993 | 24.678 |
| Trial, invalid inventory | 10.780 | 34.394 | 7.774 | 22.995 |

- **Host.** Reopen actual third Dev product and expected run/revision, run `host_evidence.verify`, project and construct the observation comparison key via `compare_hosts.comparable`. Default and A parse twice, Python admission first. B replaces only the admission hook in a disposable context, validates the configured inventory, enforces complete executed admission and hands the same projection to comparison. Four alternatives launch 0/1/0/1 Go children. This uses a baseline Mac receipt. It excludes artifact transport, Mach-O scans, differential aggregation and comparison across two matched hosts.
- **Trial.** Exercise `measure` through writing `behavior.json` and `compare` on one serial directory, including log scanning, file writes, errors and independent reread. Supply fixed resources, fixtures, metadata and identity and copy the selected XML instead of running CTest. Keep simulated CTest exit zero to isolate disagreement due to report content. The ordinary loop reads three times. Reuse reads twice, eliminating only the second serial read inside compare. Child counts are 0/3/0/2. Timing excludes initial directory setup and extracting the final saved outcome. No CPU, RSS or elapsed measurement of native CTest changes here.
- All four paths accepted the Dev trial and rejected all adverse trials. Anonymous and malformed inputs retain errors. With `{}` as the canonical inventory, Python produced three missing groups and the Go adapter recorded `input_access/lift_inventory`. Missing-name and malformed controls change only one attribute key or remove the last 25 bytes from Dev. The other adverse XML is authentic. [Failure differences](diagnostics.md) matter even where decisions agree.

For context, isolated projection from a running Python parent took 3.199 vs 13.048 ms for Dev, 0.742 vs 6.523 for Release, 3.065 vs 12.043 for unsuccessful Sanitize. Release projects **native** missing names by design. There is no Release trial or native producer verification of Release XML. The corresponding real caller boundary is the standalone pair above.

### Memory

Each cell shows median peak MiB for a fresh Python harness / largest measured child over three separate repetitions. A dash means no child. Linux `VmHWM` includes imports and driver work. GNU time measures each executable separately to avoid inheriting the large benchmark parent's high-water mark. Peaks need not coincide and should never be summed. The [raw records](callers.json) include adverse paths and child counts for every measurement.

| Operation | Python | Go | Python reuse | Go reuse |
| --- | ---: | ---: | ---: | ---: |
| Dev gate | 26.91 / 12.12 | 26.89 / 6.98 | — | — |
| Release gate | 26.90 / 10.88 | 26.89 / 4.70 | — | — |
| Host | 27.36 / — | 27.56 / 7.23 | 27.30 / — | 26.93 / 7.23 |
| Dev trial | 27.84 / — | 27.56 / 7.23 | 27.82 / — | 27.59 / 7.23 |

## Recommendation

Choose **C, temporary retention**, for trial projection, host projection and producer-side report policy through standalone qualification. A costs more at every measured boundary and leaves two owners during host verification. B removes actual repetition. The Python reuse experiment provides a lower-cost control. A change to a bound producer solely for these millisecond savings does not warrant a separate campaign.

For 3t, read the serial baseline once **inside compare**, retain its immutable value for the first iteration and independently reopen every measured report. For 3h/3p, let a private Python verifier return the host plus a validated immutable projection for that exact artifact directory and digest. Keep the public `verify` contract for unrelated callers. Only the immediately following comparison may reuse it. Use tuples and read-only mappings internally and reconstruct existing JSON shapes at serialization. Keep metadata, product validation, log checks, fixture hashes, stable case comparisons and deterministic stdout/stderr unchanged. Never carry a projection across a mutable directory, run, attempt, measurement, independent command, downloaded artifact or verification scope.

Use one prebuilt Go call per independent read only after owners accept the measured overhead for single report-policy ownership and qualify each caller. Until producer review, a moved host comparison still pays A. Prefer reviewing it separately and activating B together with approved 3p to avoid that intermediate deployment. Re-measure complete real callers with identity checks and fresh platform evidence. If cost or compatibility fails review, stop at the previous qualified stage and reopen D16 before any further migration or retirement. No persistent cache, daemon, binding or process-lifetime change.
