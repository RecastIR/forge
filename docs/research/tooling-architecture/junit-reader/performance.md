# TOOL.2b performance and resources

Measured on one Apple M2 Max host, macOS 26.7.3 arm64, with Go 1.27.4 and Python 3.12.16. The [raw samples](performance.json) retain the input archive and member hashes, build and process samples, allocation measurements and host information.

## Method

From the Forge root, run:

```sh
python3.12 -B docs/research/tooling-architecture/junit-reader/measure.py \
    --record /tmp/forge-tool2b-performance.json
```

The command verifies the archived inputs and compares the same bytes for both languages. Five cold builds use separate empty compiler caches. Each matching warm build repeats the same command against that cache. Go publishes the measured binary to `build/tools/bin/ctest-junit`. The Python comparison uses the incumbent ElementTree parser and the same fact fields in a test-only standalone script. Its script, interpreter and standard library are used directly.

Each row has 20 standalone process samples per language, alternating which runs first and capturing output through a pipe. The `--help` samples approximate launcher and argument handling overhead. Per-process peak RSS uses three `/usr/bin/time -l` samples per report. In-process parsing excludes file I/O. The Go parse walk validates the document without collecting case facts, while the Python parser returns its ElementTree. The projected phase adds each implementation’s extraction into the same logical schema. Serialization starts with prebuilt facts and produces UTF-8 JSON. The Go and Python encoders may escape different characters. Five Go benchmark samples of at least 100 ms and five Python batches of 30 operations with garbage collection enabled measure the phases separately.

## Build and standalone process

The Go binary is 4,261,650 bytes. Cold build median was 2.027 s (2.016–2.124 s) and cached build median was 87.3 ms (83.5–88.5 ms). The `--help` median was 3.68 ms for Go and 27.78 ms for Python. The first Go help sample took 253.27 ms and the first Python help sample took 43.04 ms. The raw samples retain these first-launch observations. The timed report runs use warmed filesystem and process-launch conditions.

| Retained input | XML bytes | Go command ms | Python command ms | Go peak RSS MiB | Python peak RSS MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| CI.5 Dev | 682,309 | 11.09 | 32.88 | 10.00 | 21.38 |
| Pre-CI.5 Dev | 643,380 | 10.57 | 32.37 | 9.83 | 20.39 |
| Historical Release | 347,369 | 7.50 | 29.24 | 7.78 | 17.41 |
| A1.CPU.1 Dev | 690,705 | 11.50 | 34.94 | 9.92 | 21.45 |
| A1.CPU.1 Sanitize | 691,091 | 11.20 | 34.29 | 10.05 | 21.45 |
| A1.CPU.1 Release | 347,371 | 7.76 | 31.02 | 7.80 | 17.59 |
| A1.CPU.2 Dev | 756,093 | 12.35 | 35.27 | 11.48 | 23.80 |
| A1.CPU.2 Sanitize | 756,477 | 12.13 | 35.30 | 11.33 | 23.84 |
| A1.CPU.2 Release | 347,372 | 8.08 | 31.47 | 7.91 | 17.48 |

## In-process phases

All timings below are medians in milliseconds. Go allocation counts and allocated bytes are for the parse-plus-projection phase.

| Retained input | Parse Go / Python | Project Go / Python | Serialize Go / Python | Go bytes/op | Go allocs/op |
| --- | ---: | ---: | ---: | ---: | ---: |
| CI.5 Dev | 5.198 / 1.938 | 5.307 / 2.076 | 0.677 / 2.199 | 1,881,308 | 2,623 |
| Pre-CI.5 Dev | 5.074 / 1.832 | 5.042 / 1.984 | 0.634 / 2.118 | 1,847,724 | 2,560 |
| Historical Release | 2.643 / 0.841 | 2.707 / 0.856 | 0.402 / 0.895 | 1,427,573 | 276 |
| A1.CPU.1 Dev | 5.412 / 2.031 | 5.505 / 2.189 | 0.702 / 2.360 | 1,887,152 | 2,715 |
| A1.CPU.1 Sanitize | 5.443 / 2.045 | 5.527 / 2.183 | 0.702 / 2.381 | 1,892,472 | 2,716 |
| A1.CPU.1 Release | 2.702 / 0.832 | 2.751 / 0.861 | 0.404 / 0.941 | 1,427,233 | 276 |
| A1.CPU.2 Dev | 5.971 / 2.229 | 6.023 / 2.273 | 0.743 / 2.483 | 1,955,205 | 2,778 |
| A1.CPU.2 Sanitize | 5.945 / 2.210 | 5.977 / 2.367 | 0.742 / 2.478 | 1,962,617 | 2,779 |
| A1.CPU.2 Release | 2.706 / 0.841 | 2.743 / 0.862 | 0.406 / 0.938 | 1,425,961 | 276 |

Go’s complete command ran in 7.50–12.35 ms across the nine report medians. Python took 29.24–35.30 ms for the equivalent read, projection and serialization command. In-process Go parsing and projection took 2.5–3.2 times as long as ElementTree’s C-backed parse and Python projection. On the A1.CPU.2 Sanitize input, parsing alone accounted for 5.945 ms of the 5.977 ms Go projection median. A separate two-second Go CPU profile on that SHA-verified report attributed 78% of total CPU samples to `encoding/xml` tokenization and 74% to its decoded text path, both inclusive percentages. The profile showed the byte-at-a-time reader and buffer writes inside that path. The remaining cost includes runtime allocation and collection. The standard-library tokenizer is the principal measured cost, so this task retains the simplest parser that meets the boundary.

The original frozen replay took a median of 4.442 s across three runs (4.372–4.513 s). The combined validation took a median of 11.064 s (11.059–11.254 s) across three separate runs. Combined validation includes source authentication, archive decompression, case setup, Go processes, Python policy and supplemental controls. Both timings describe validation work on retained evidence and are distinct from the single-report operations above.
