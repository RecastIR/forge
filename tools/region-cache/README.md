# Region-cache measurement orchestrator (MEM.1b.1)

This research tool drives the C++ harness in [`tests/benchmarks/region_cache`](../../tests/benchmarks/region_cache/). It runs these steps in order:

1. **Build.** Configures and builds a disposable runtime-only Release build in `build/tmp/region-cache-release`, with LTO off.
2. **Verify.** Runs `--verify` on the timing build and on the statistics build. A failed comparison, an undetected negative control or a failed counter scenario stops the run before any timing.
3. **Collect statistics.** Runs every case once in the statistics build to collect cache counters.
4. **Time.** Runs every case in independent processes. Case order reverses in odd processes. Inside each process the harness rotates candidate order on every sample.
5. **Inspect code.** Disassembles the timing build with the provisioned `llvm-objdump` and checks that each timed loop still performs its accesses and calls.
6. **Write results.** Writes one JSON result file and the inspected disassembly.

The tool is outside every default build and CI job, and it uses only the Go standard library. [`tools/go.mod`](../go.mod) pins the toolchain to `go1.27.4`. The child-process runner, the correctness gate, run identity capture and sample statistics live in the shared [`internal/research`](../internal/research/) package, which the other MEM.1b orchestrators also use.

```bash
go -C tools/region-cache run . -root ../..
```

The default output paths are `docs/research/region-cache-measurements.json` and `docs/research/region-cache-disassembly.txt`. Useful flags:

- `-cases a,b` selects a subset of cases.
- `-processes` and `-samples` change the repetition counts.
- `-skip-build` reuses the existing build.
- `-allow-dirty` measures uncommitted changes. Without it the tool refuses a dirty tree, so every result names a commit.

Check the tool itself:

```bash
go -C tools/region-cache vet ./...
```

```bash
go -C tools/region-cache test ./...
```

The [MEM.1b.1 report](../../docs/research/region-cache-measurements.md) describes the semantic profile, the cases and how to interpret the results.
