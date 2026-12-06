# Backing-storage measurement orchestrator (MEM.1b.2)

This research tool drives the C++ harness in [`tests/benchmarks/backing_storage`](../../tests/benchmarks/backing_storage/). It runs these steps in order:

1. **Build.** Configures and builds a disposable runtime-only Release build in `build/tmp/backing-storage-release`, with LTO off.
2. **Verify.** Runs `--verify`. A failed comparison, a failed property or an undetected negative control stops the run before any measurement.
3. **Observe resources.** Runs every case once per candidate, each in a fresh process, and records guest, store and host resources at each checkpoint.
4. **Observe reclamation.** Records what each host reclamation mode does to a decommitted mapped range.
5. **Time.** Runs every case and candidate in independent processes. Each process times one candidate, so allocator and VM state never carries from one candidate into another. Candidate order rotates by round and reverses in odd rounds, and case order reverses in odd rounds.
6. **Write results.** Writes one JSON result file with raw samples and summaries.

The tool is outside every default build and CI job, and it uses only the Go standard library. [`tools/go.mod`](../go.mod) pins the toolchain to `go1.27.4`. The child-process runner, the correctness gate, run identity capture and sample statistics come from the shared [`internal/research`](../internal/research/) package.

```bash
go -C tools/backing-storage run . -root ../..
```

The default output path is `docs/research/backing-storage-measurements.json`. `-build-dir` and `-out` are relative to the repository root, and the result records no absolute repository path. Useful flags:

- `-cases a,b` selects a subset of cases.
- `-processes` and `-samples` change the repetition counts.
- `-cooldown` changes the pause between timing processes.
- `-skip-build` reuses the existing build.
- `-allow-dirty` measures uncommitted changes. Without it the tool refuses a dirty tree, so every result names a commit.

Check the tool itself:

```bash
go -C tools/backing-storage vet ./...
```

```bash
go -C tools/backing-storage test ./...
```

The [MEM.1b.2 report](../../docs/research/backing-storage-measurements.md) describes the semantic profile, the cases and how to interpret the results.
