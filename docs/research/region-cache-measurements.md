# Resolver and region-cache measurements (MEM.1b.1)

## Status and scope

**MEM.1b.1** is the first bounded slice of [MEM.1b](../guest-memory-architecture.md#mem1b-investigation-scope). It measures Forge's current managed scalar access path and a small set of research candidates under **single managed execution**:

- native loads and stores;
- a sorted-region lookup;
- a one-entry last-run cache;
- one fully associative region cache, evaluated at 4, 8 and 16 entries.

It asks whether a region cache is worth implementing later. It changes no production runtime, compiler, ABI, default or admission rule. MEM.1b is **not complete**: the questions in [Remaining MEM.1b questions](#remaining-mem1b-questions) stay open.

**Later disposition (MEM.1b.3).** This report describes the status at the revisions it records. Its results, revisions and labels are unchanged. The memory specification now holds the [initial access strategy](../guest-memory-architecture.md#initial-access-strategy) that uses this evidence and the owner of each [remaining question](../guest-memory-architecture.md#deferred-investigations).

- **Starting revision:** `main` at [`0f5c3459935a69b7bf609a48b7413ff116f83263`](https://github.com/RecastIR/forge/commit/0f5c3459935a69b7bf609a48b7413ff116f83263). It includes MEM.1a, CONC.1, EXEC.1 and EXEC.2a.
- **Harness revision:** [`7e71c8cb9adc228c7034fba766c0d7706572e559`](https://github.com/RecastIR/forge/commit/7e71c8cb9adc228c7034fba766c0d7706572e559) adds the C++ harness.
- **Measured revision:** [`8f2e36b12ebae68ca0acf5cf9eea44ac0656c2a9`](https://github.com/RecastIR/forge/commit/8f2e36b12ebae68ca0acf5cf9eea44ac0656c2a9) adds the Go orchestrator.
  - Every result below was observed at this commit, with a clean tree.
  - The following commit adds this report, the result files and documentation links only.
  - A later commit corrects the interpretation of two results (component attribution in question 1 and invalidation overhead in questions 2 and 4). It is a documentation correction, not a new measurement run. Every recorded value is unchanged and still comes from this revision.
- **Accepted inputs:**
  - [Access strategies](../guest-memory-architecture.md#access-strategies), especially the [cached-access contract](../guest-memory-architecture.md#b-cached-access) and [current path classification](../guest-memory-architecture.md#how-the-current-paths-classify);
  - the [MEM.1b scope](../guest-memory-architecture.md#mem1b-investigation-scope);
  - [research §12](guest-memory-investigation.md#12-reproducible-performance-investigation);
  - EXEC.2a's [observation discipline](managed-fault-effect-qualification.md#observation-points).

Each result is labeled **measured** (observed in this run), **hypothesis** (an explanation the run does not establish), **passed**, **not constructible** or **not run**.

## Semantic profile

| Dimension | Declared profile |
| --- | --- |
| Memory | Ordinary, private, nonstack guest memory. Production regions are CRT heap blocks and, for one case, a v6 image row with section protections. |
| Execution | One managed process, one guest thread. The harness runs inside the artifact entry, so every access happens inside a live managed invocation. |
| Widths | Qwords for timing. Widths 1, 2, 4 and 8 for correctness. No alignment requirement, matching production. |
| Range check | Overflow first (`address + width - 1` must not wrap), then first byte mapped, then permission. A scalar must lie inside one region. |
| Outcomes | `Ok`; `Fault` with the first failing VA and reason (unmapped, permission or overflow); or `Unsupported` for a fully accessible scalar that spans two regions. These are production's existing classes. |
| Out of scope | Stack-origin checks, protected return slots, shared-memory ordering, atomics, crossing support, page-state runs |

### Candidates and their differences

| Candidate | What one access does | Not included |
| --- | --- | --- |
| **Native** | Plain load or store at a host address. Explicitly weaker lower bound. | Translation, range, permission and lifetime checks |
| **Production** | `forge_rt_resolve_process_scalar`, an out-of-line C ABI call. It takes the instance mutex, checks the managed execution and the thread and invocation, runs two binary searches (reservation, then row), checks width and permission, checks `deniedWrite` and records realization for protected image rows, then returns the pointer. The caller loads or stores through it. | — |
| **Sorted lookup** | Out-of-line binary search over a sorted region vector. Returns `native + offset`. | Width, range and permission checks. Not a semantic candidate. |
| **Sorted checked** | Lookup, overflow-safe width and range, and permission. **This is the research general path** and every cache's miss handler. | Lock, execution-scope validation, realization |
| **Sorted +scope** | Checked, plus a thread-record hash lookup and a thread-local invocation compare shaped like production's | Lock, realization |
| **Sorted +lock** | +scope, plus an uncontended `std::mutex` and a `try` boundary shaped like production's `withInstance` | Realization, second lookup level |
| **Last-run** | Inline probe of one cached entry. A miss calls the sorted checked path out of line and fills on success. | Same as sorted checked |
| **Assoc-4/8/16** | The same implementation with more entries: inline most-recently-used-first probe, then a linear scan, FIFO replacement | Same as sorted checked |

The ladder rungs **approximate the shape** of production's components. They are not production code. They estimate component costs (question 1) and are never presented as an end-to-end speedup over production.

**Lifetime and backing.**
- Production heap blocks own their bytes for the managed execution. The research address space borrows the same native bytes at the same guest VAs, so backing organization is identical across candidates.
- A production replacement moves backing. The research space is remapped outside timing before any research candidate runs again.

**Cache entries.**
- An entry records start, length, permission and native start. The whole cache carries one tag: space identity plus mapping revision.
- A hit checks, in order and before deriving a pointer:
  - the tag;
  - `width <= length`;
  - `address - start <= length - width`, using unsigned overflow-safe arithmetic;
  - the permission.

**Invalidation.**
- Every map, unmap and protect, including widening, bumps the process-wide revision.
- A stale tag misses every entry. The miss path flushes the cache before filling.
- Space identities and revisions are never recycled.

**What a cache never decides.** Only a successful general resolution fills an entry. Faults and unsupported crossings never fill. Cache validity does not stand in for execution-safety checks, which are out of this profile.

**Legacy image resolver.** The generated image resolver `forge_image_address` is **not measured**. Measuring it needs a lifted v5 artifact, which existing infrastructure does not make cheap here. It is a sealed, static, compile-time table with no invalidation ([classification](../guest-memory-architecture.md#how-the-current-paths-classify)), and no claim is made about its cost.

## Method

### Harness and orchestration

- **Code.** [`tests/benchmarks/region_cache`](../../tests/benchmarks/region_cache/README.md) is C++20. Its two targets are `EXCLUDE_FROM_ALL` and are not registered with CTest:
  - `region_cache_bench`, the timing build;
  - `region_cache_stats`, the same sources plus `FORGE_REGION_CACHE_STATS`.
- **Build settings.** Both targets disable LTO and unity builds and use hidden visibility.
  - Without hidden visibility, weak template instantiations were exported and reached through dyld stubs, while the production resolver is a direct `bl`. Hidden visibility makes every out-of-line call a direct branch.
  - The cache probe and the access helpers are `always_inline`, so every capacity is measured with an inline probe, as generated code would emit it. Without this, the compiler declined to inline the 16-entry probe.
- **Orchestration.** [`tools/region-cache`](../../tools/region-cache/README.md) is Go 1.27.4, standard library only, outside every build and CI job. It runs:
  1. build;
  2. `--verify` on both binaries, where any failure stops the run;
  3. `--stats` once per case;
  4. timing;
  5. disassembly checks;
  6. result writing.

  Go is used as the [Tooling](../guest-memory-architecture.md#tooling) section and [Q9](../guest-memory-architecture.md#questions-for-maintainers) set out. The tool wraps the existing CMake path and the provisioned LLVM tools and replaces no Python infrastructure.

### Toolchain and host

| Item | Value |
| --- | --- |
| Host | Apple M2 Max (`Mac14,6`), 8 performance and 4 efficiency cores, macOS 26.7.3 (25G342), arm64 |
| Effective host page size | 16384 bytes (`hw.pagesize` and `sysconf`) |
| Compiler | Apple clang 21.0.0 (clang-2100.4.1.1), SDK 27.2, CMake 4.5.1 |
| Build | Runtime-only (`FORGE_RUNTIME_ONLY=ON`), `CMAKE_BUILD_TYPE=Release` (`-O3 -DNDEBUG`), `CMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF`, sanitizers off. `forge_runtime` is the optimized production archive from the same build. |
| Disassembler | LLVM 23.1.5 `llvm-objdump`, provisioned in `build/tools/llvm-23.1.5` |
| Power and load | AC power, battery at 98–99%. No thermal, performance or CPU-power warning recorded by `pmset -g therm` before or after. 1-minute load average 3.94 at start and 3.52 at the end, from ordinary desktop activity. The low-power-mode line was unavailable from `pmset -g`. |
| Scheduling | Each process requests `QOS_CLASS_USER_INTERACTIVE`. macOS offers no core pinning, so the performance-core placement is not guaranteed. |
| Hardware counters | **Unavailable.** No unprivileged PMU access, so the results have no instruction-retired or cache-miss counts. |

### Sampling

- Each case runs in **5 independent processes**. Case order reverses in odd processes.
- Inside a process:
  - setup (allocation, first touch by initialization, mapping) is timed separately;
  - every candidate runs one warm-up pass;
  - then come 9 rounds. Each round times every candidate once, with the order rotated per round and reversed in odd processes.
- That gives **45 samples per candidate and case**.
- A sample is one `steady_clock` interval over about 2²¹ accesses (2²⁰ for the 32 MiB chases), reported as nanoseconds per access.

### Workloads

All layouts are synthetic. Region counts are a modest documented range, and **they do not establish how many allocations or page runs real applications create**. Each sample consumes its loads through a checksum, or through the dependency chain itself for chases. After timing, the harness checks the checksum and every written qword against independently computed values. Nothing is `volatile`.

| Family | Cases | Shape |
| --- | --- | --- |
| Sequential | `seq-{read,write}-r{1,8}-{32k,32m}` | Qword pass over 1 or 8 regions, region by region. 32 KiB total (L1-resident) or 32 MiB total. |
| Dependent chase | `chase-r{1,4,16,64}-32k`, `chase-r{1,64}-32m` | 64-byte nodes in one Sattolo cycle. Each node holds the next node's guest VA (host address for native). Node *n* lives in region *n* mod R. |
| Alternating | `alt-r{2,4,5,8,9,16,17}` | Round-robin over R regions of 4 KiB, so consecutive accesses always change region. R = N+1 is the deterministic adverse order for an N-entry FIFO cache. |
| Live-count scaling | `scale-l{8,64,512}` | `alt-r2` with 64-byte background regions so that 8, 64 or 512 regions are live. Production and the sorted ladder only. |
| Mapping change | `mutate-replace-r8`, `mutate-protect-r8` | `seq-read-r8-32k` batches of 4096 accesses. After each batch, one region is either replaced at the same VA (unmap, map, re-initialize 4 KiB) or narrowed to read-only and widened again. Production replaces by `free` and `malloc` at the same VA. |
| Realization | `image-write-32k` | Qword writes over a 32 KiB writable row of the v6 image, whose production path checks `deniedWrite` and records private realization |

## Reproduction

The measured revision builds and verifies itself before timing. From the repository root:

```bash
go -C tools/region-cache run . -root ../..
```

To run the correctness suites alone:

```bash
cmake -S . -B build/tmp/region-cache-release -DFORGE_RUNTIME_ONLY=ON -DCMAKE_BUILD_TYPE=Release -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF
```

```bash
cmake --build build/tmp/region-cache-release --target region_cache_bench region_cache_stats
```

```bash
build/tmp/region-cache-release/tests/region_cache_bench --verify
```

```bash
build/tmp/region-cache-release/tests/region_cache_stats --verify
```

To time a single case, run `region_cache_bench --time <case> --process <k> [--samples <n>]`. `--list-cases` prints the catalog.

[`region-cache-measurements.json`](region-cache-measurements.json) is the machine-readable result. It records:

- identities, build cache entries and binary SHA-256s;
- host conditions before and after the run;
- every verification record;
- the statistics-build counters;
- raw samples with order positions, warm-up and setup times;
- pooled summaries and per-process medians;
- mutation costs and code sizes;
- the disassembly assertions.

[`region-cache-disassembly.txt`](region-cache-disassembly.txt) retains the inspected disassembly of every timed loop and code-size probe.

## Correctness results

Correctness ran before any timing, in both the timing and statistics builds of the measured revision, and **passed**. Timing never decides correctness.

| Check | What it covers | Result |
| --- | --- | --- |
| Research equivalence | Oracle against sorted checked, +scope, +lock, last-run and assoc-4/8/16, comparing every outcome, loaded value and final mapped byte. Traces: `boundary`, `invalidation`, and three seeded `random` traces of 100,000 accesses each (seeds 1–3). Each trace also runs rebased to high (`0x7ffe00000000`) and top-of-space (`2^64 - 2^20`) guest bases. | **Passed**, 105 comparisons |
| Rebasing | Oracle outcomes of each rebased trace match the original, with fault addresses moved by the delta. Overflow probes stay absolute. | **Passed**, 10 comparisons |
| Production equivalence | Two traces (seeds 11 and 12) recorded against `forge_rt_resolve_process_scalar` inside a managed v6 process and replayed on the oracle and every semantic research candidate. Each has 20,150 accesses: about 12,900 ok, 5,000 unmapped, 1,100–1,200 permission, 3 overflow and about 1,000 unsupported. They include abutting CRT heap blocks, a freed gap, alignment padding, abutting image rows, the image hole, `VirtualProtect` narrowing and widening of a row, and replacement at the same VA by `free` and `malloc`. | **Passed**, 16 comparisons |
| Negative controls | Last-run caches that ignore the revision, the width or the permission. Each must produce a mismatch on the boundary and invalidation traces. | **Passed**, 3/3 detected |
| Forced paths | Statistics build only. Exact hit, miss, fill, fault, unsupported and flush counts for last-run and assoc-4 in five scripts: locality, two-region alternation, five-region cycle, invalidation (narrowing, revoked write, replacement with fresh contents) and crossing. | **Passed**, 10/10 |
| Sanitizers | `sanitize` preset (ASan and UBSan, Debug): `--verify` on both binaries, plus `--time` (1 sample) and `--stats` for `mutate-replace-r8`, `mutate-protect-r8`, `chase-r64-32k`, `image-write-32k`, `seq-write-r8-32k`, `alt-r17` and `scale-l512` | **Passed**, no reports |

The random traces fault often by design: seed 1 has 41,171 ok, 48,094 unmapped, 10,034 permission and 701 unsupported outcomes. Production narrowing is constructible only on image rows, not on CRT heap blocks. Research traces additionally cover no-access protection and shrinking replacements, which production cannot construct on heap blocks; those comparisons are research-only.

The scripted traces cover:
- loaded values and stored bytes;
- the final valid byte and the first invalid byte for every width;
- unmapped gaps;
- overflow at the top of the address space;
- a crossing into an abutting region (unsupported, nothing stored);
- crossings into a gap and into a read-only neighbor (fault at the first failing byte);
- narrowing after a cached writable hit;
- no-access protection;
- removal;
- replacement at the same VA with distinguishable contents;
- a shrinking replacement that must not admit the old tail.

## Performance results

Cells are the **median [p10–p90] nanoseconds per access** over 45 samples from 5 processes.

### Noise

Measured before any difference is interpreted:

- **Across processes.** The median per-process spread, (max − min) / median of the 5 per-process medians, is **3.0%** over all candidate-case cells. The 90th percentile is 9.0%.
- **Within pooled samples.** The median relative MAD is **0.43%**.
- **Noisy cells.** All 20 cells with a process spread above 10% are memory-bound (`chase-r64-32m`, at up to 25%), native 32 MiB writes, `alt-r4`/`alt-r5` native, or sorted cases at 64 and 512 live regions. Their p90s show occasional slow processes.

This report treats a difference of less than about 10% between two candidates as **not established**.

### Sequential access and realization

| Case | Native | Production | Lookup | Checked | +Scope | +Lock | Last-run | Assoc-4 | Assoc-8 | Assoc-16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `seq-read-r1-32k` | 0.30 [0.28–0.30] | 14.70 [14.58–14.74] | 1.98 [1.95–1.99] | 2.76 [2.72–2.77] | 5.00 [4.99–5.02] | 10.88 [10.87–10.90] | 1.18 [1.16–1.18] | 1.21 [1.19–1.22] | 1.22 [1.21–1.22] | 1.21 [1.17–1.22] |
| `seq-read-r8-32k` | 0.32 [0.31–0.33] | 17.05 [16.78–17.13] | 3.36 [3.24–3.38] | 3.83 [3.78–3.84] | 5.83 [5.82–5.85] | 11.68 [11.65–11.80] | 1.20 [1.20–1.21] | 1.30 [1.28–1.30] | 1.30 [1.28–1.30] | 1.29 [1.25–1.30] |
| `seq-read-r1-32m` | 0.38 [0.37–0.39] | 14.71 [14.69–14.75] | 1.99 [1.98–2.00] | 2.72 [2.72–2.73] | 5.00 [5.00–5.03] | 10.89 [10.87–10.91] | 1.18 [1.18–1.18] | 1.22 [1.21–1.22] | 1.24 [1.24–1.25] | 1.22 [1.21–1.23] |
| `seq-read-r8-32m` | 0.38 [0.36–0.39] | 16.39 [16.22–16.45] | 3.22 [3.14–3.23] | 3.64 [3.61–3.66] | 5.73 [5.73–5.75] | 11.57 [11.55–11.60] | 1.18 [1.18–1.19] | 1.21 [1.21–1.22] | 1.23 [1.23–1.23] | 1.22 [1.20–1.23] |
| `seq-write-r1-32k` | 0.30 [0.29–0.30] | 14.70 [14.63–14.74] | 2.02 [1.99–2.03] | 2.83 [2.77–2.84] | 5.00 [4.99–5.02] | 11.66 [11.62–11.70] | 1.18 [1.15–1.18] | 1.21 [1.21–1.22] | 1.21 [1.21–1.22] | 1.21 [1.18–1.22] |
| `seq-write-r8-32k` | 0.33 [0.31–0.33] | 17.05 [16.87–17.17] | 3.34 [3.22–3.36] | 3.82 [3.78–3.83] | 5.84 [5.83–5.86] | 11.84 [11.80–11.89] | 1.20 [1.20–1.21] | 1.30 [1.29–1.31] | 1.29 [1.29–1.30] | 1.29 [1.24–1.30] |
| `seq-write-r1-32m` | 0.36 [0.29–0.39] | 14.80 [14.77–14.88] | 2.02 [2.00–2.03] | 2.90 [2.84–2.98] | 4.99 [4.98–5.01] | 11.69 [11.65–11.72] | 1.17 [1.15–1.18] | 1.21 [1.19–1.22] | 1.20 [1.19–1.22] | 1.20 [1.19–1.21] |
| `seq-write-r8-32m` | 0.30 [0.28–0.34] | 16.49 [16.40–16.92] | 3.22 [3.14–3.28] | 3.63 [3.60–3.78] | 5.77 [5.74–5.89] | 11.82 [11.78–12.31] | 1.17 [1.15–1.22] | 1.21 [1.19–1.25] | 1.21 [1.19–1.25] | 1.20 [1.19–1.25] |
| `image-write-32k` | 0.30 [0.29–0.30] | 18.80 [18.57–18.93] | — | 2.80 [2.77–2.85] | — | — | 1.18 [1.14–1.18] | — | — | — |

### Dependent pointer chasing

| Case | Native | Production | Lookup | Checked | +Scope | +Lock | Last-run | Assoc-4 | Assoc-8 | Assoc-16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `chase-r1-32k` | 0.86 [0.83–0.89] | 14.70 [14.65–14.91] | 2.06 [2.06–2.10] | 2.69 [2.68–2.72] | 4.90 [4.90–4.98] | 10.89 [10.86–11.06] | 1.88 [1.75–1.91] | 1.91 [1.78–1.94] | 1.92 [1.78–1.95] | 1.87 [1.77–1.96] |
| `chase-r4-32k` | 0.85 [0.81–0.90] | 21.77 [21.01–22.10] | 8.65 [8.59–9.25] | 9.30 [9.10–9.89] | 11.22 [10.99–11.34] | 14.30 [14.24–14.57] | 7.71 [7.40–7.89] | 2.52 [2.44–2.57] | 2.57 [2.46–2.62] | 2.52 [2.45–2.61] |
| `chase-r16-32k` | 0.84 [0.81–0.88] | 29.74 [29.01–30.25] | 13.07 [13.04–13.99] | 13.06 [13.01–13.83] | 13.84 [13.37–14.47] | 14.77 [14.72–14.84] | 13.60 [13.20–14.25] | 13.82 [13.42–14.24] | 12.11 [11.74–12.37] | 5.95 [5.67–6.18] |
| `chase-r64-32k` | 0.82 [0.81–0.86] | 31.32 [30.55–33.03] | 17.70 [17.67–17.77] | 17.65 [17.61–17.71] | 18.04 [17.98–18.78] | 19.16 [18.48–19.28] | 17.80 [17.75–18.77] | 18.35 [18.28–19.53] | 18.54 [18.29–19.74] | 19.22 [18.67–20.16] |
| `chase-r1-32m` | 27.27 [27.12–27.57] | 32.33 [32.20–33.04] | 28.08 [27.90–28.92] | 28.36 [28.17–28.65] | 28.41 [28.24–28.70] | 28.88 [28.66–29.42] | 27.89 [27.69–28.51] | 27.93 [27.78–28.40] | 27.87 [27.77–28.22] | 27.94 [27.76–28.24] |
| `chase-r64-32m` | 29.71 [29.42–37.61] | 59.28 [58.70–69.90] | 46.51 [46.14–55.64] | 46.42 [46.03–60.90] | 46.53 [46.16–59.06] | 46.53 [46.13–57.09] | 46.98 [46.19–58.25] | 46.77 [46.39–57.44] | 46.51 [46.13–64.99] | 46.03 [45.63–68.82] |

### Alternating regions

| Case | Native | Production | Lookup | Checked | +Scope | +Lock | Last-run | Assoc-4 | Assoc-8 | Assoc-16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `alt-r2` | 1.17 [1.12–1.24] | 18.05 [17.47–18.60] | 2.54 [2.49–2.61] | 3.16 [3.12–3.25] | 5.37 [5.36–5.53] | 11.34 [11.32–11.65] | 4.68 [4.64–4.81] | 2.24 [2.21–2.30] | 2.24 [2.20–2.30] | 2.24 [2.18–2.30] |
| `alt-r4` | 1.16 [1.11–1.25] | 19.04 [18.30–19.59] | 3.11 [3.00–3.16] | 3.62 [3.56–3.68] | 5.67 [5.65–5.84] | 11.60 [11.57–11.81] | 5.14 [5.13–5.32] | 2.58 [2.54–2.66] | 2.62 [2.58–2.74] | 2.62 [2.56–2.72] |
| `alt-r5` | 1.18 [1.13–1.25] | 19.00 [18.45–19.78] | 3.42 [3.30–3.59] | 3.97 [3.89–4.13] | 5.78 [5.76–5.98] | 14.37 [14.20–14.89] | 5.42 [5.40–5.62] | 7.75 [7.72–8.00] | 2.82 [2.79–2.93] | 2.83 [2.76–2.94] |
| `alt-r8` | 1.15 [1.12–1.22] | 21.30 [21.09–21.69] | 3.87 [3.80–4.01] | 4.44 [4.36–4.51] | 8.15 [8.07–8.27] | 13.93 [13.86–14.07] | 5.90 [5.88–5.97] | 8.17 [8.15–8.27] | 3.38 [3.28–3.42] | 3.39 [3.32–3.46] |
| `alt-r9` | 1.15 [1.12–1.21] | 22.63 [22.12–22.74] | 4.10 [3.99–4.18] | 4.66 [4.59–4.68] | 6.10 [6.09–6.13] | 14.12 [14.02–14.24] | 6.09 [6.07–6.11] | 8.52 [8.38–8.55] | 10.84 [10.80–10.87] | 3.65 [3.57–3.70] |
| `alt-r16` | 1.15 [1.11–1.21] | 23.38 [23.07–23.87] | 5.49 [5.40–5.80] | 6.13 [6.01–6.29] | 7.93 [7.90–7.95] | 13.58 [13.54–13.61] | 7.73 [7.72–7.75] | 9.89 [9.86–9.94] | 10.88 [10.83–10.92] | 5.43 [5.24–5.62] |
| `alt-r17` | 1.15 [1.12–1.23] | 23.70 [23.08–24.24] | 4.88 [4.79–5.16] | 6.21 [6.07–6.69] | 10.08 [9.94–10.45] | 15.81 [15.73–16.16] | 7.84 [7.77–8.04] | 10.14 [10.04–10.31] | 12.94 [12.85–13.14] | 16.64 [15.99–17.29] |

### Live-region scaling

| Case | Production | Lookup | Checked | +Scope | +Lock |
| --- | ---: | ---: | ---: | ---: | ---: |
| `scale-l8` | 20.17 [19.44–21.03] | 4.24 [4.10–4.43] | 4.90 [4.72–5.07] | 6.20 [6.17–6.33] | 12.47 [12.33–13.41] |
| `scale-l64` | 23.21 [22.59–23.80] | 7.59 [7.49–8.25] | 8.09 [8.04–8.86] | 9.98 [9.70–10.19] | 14.46 [14.39–14.53] |
| `scale-l512` | 28.38 [27.05–29.62] | 11.91 [11.85–13.07] | 12.85 [12.79–14.11] | 14.27 [14.19–15.65] | 18.51 [18.11–18.93] |

### Mapping changes between batches

| Case | Production | Checked | Last-run | Assoc-4 | Assoc-8 | Assoc-16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `mutate-replace-r8` | 16.97 [16.75–17.04] | 3.85 [3.81–3.86] | 1.22 [1.21–1.23] | 1.32 [1.32–1.33] | 1.33 [1.29–1.34] | 1.32 [1.32–1.33] |
| `mutate-protect-r8` | — | 3.83 [3.75–4.10] | 1.21 [1.19–1.37] | 1.30 [1.27–1.47] | 1.31 [1.27–1.53] | 1.31 [1.27–1.46] |

| Mapping change alone (4096 changes, 5 repetitions × 5 processes) | Median [p10–p90] ns per change |
| --- | ---: |
| Research replace: unmap, map, re-initialize 4 KiB | 78.2 [72.1–82.2] |
| Production replace: `free`, `malloc` at the same VA, resolve the new native start, re-initialize 4 KiB | 272.7 [252.1–298.9] |
| Research protect: narrow to read-only, widen to read-write | 6.7 [6.6–8.1] |

### Cache behavior (statistics build)

Misses per access, from one counted sample per case:

| Case | Last-run | Assoc-4 | Assoc-8 | Assoc-16 |
| --- | ---: | ---: | ---: | ---: |
| Sequential, 1 region | 0 | 0 | 0 | 0 |
| `seq-*-r8-32k` | 0.0020 | 0.0020 | 0 | 0 |
| `chase-r4-32k` | 0.762 | 0 | 0 | 0 |
| `chase-r16-32k` | 0.943 | 0.783 | 0.518 | 0 |
| `chase-r64-32k` / `-32m` | 0.986 / 0.984 | 0.945 / 0.938 | 0.893 / 0.876 | 0.770 / 0.750 |
| `alt-r2`, `alt-r4` | 1 | 0 | 0 | 0 |
| `alt-r5`, `alt-r8` | 1 | 1 | 0 | 0 |
| `alt-r9`, `alt-r16` | 1 | 1 | 1 | 0 |
| `alt-r17` | 1 | 1 | 1 | 1 |
| `mutate-*-r8` | 0.0020 | 0.0020 | 0.0020 | 0.0020 |

Every miss is one general-path call. Sorted candidates and production make one general call per access by construction. In `mutate-*`, the process-wide revision makes each cache refill all 8 regions after every mapping change. With 4096 accesses per batch, that is 0.0020 misses per access for every capacity.

### Code size

Instructions and bytes of one qword load through each candidate, compiled with the timing build's flags. Each count covers the whole function, including the call to the failure handler and the miss call.

| Candidate | Load probe | Timed `alternating` loop |
| --- | ---: | ---: |
| Native | 6 (24 B) | 27 |
| Production | 19 (76 B) | 49 |
| Sorted checked | 14 (56 B) | 46 |
| Last-run | 39 (156 B) | 72 |
| Assoc-4 | 92 (368 B) | 134 |
| Assoc-8 | 140 (560 B) | 188 |
| Assoc-16 | 236 (944 B) | 296 |

All 86 disassembly assertions held:
- every production loop calls `forge_rt_resolve_process_scalar`;
- every cache loop calls its out-of-line `fill`;
- every sorted loop calls `resolveSorted`;
- every read loop loads, and every write loop stores.

The native loops are scalar, with one `ldr` or `str` per qword and no vectorization, so the lower bound is a scalar loop. The linker folded identical `fill` bodies across cache instantiations, so a probe's disassembly can name a folded alias, such as the `IgnorePermission` control's `fill` in the last-run probe.

## Analysis

### Question 1: lookup versus other required work

**Measured.** For one live working region (`seq-read-r1-32k`), production costs 14.70 ns per access. The ladder rungs measure 1.98 (lookup), 2.76 (checked), 5.00 (+scope) and 10.88 ns (+lock). These are separate observations of separately compiled programs.

**Estimate.** The research ladder suggests that synchronization and scope validation can be substantial costs at low region counts. Between adjacent rungs, adding the checks costs about 0.78 ns, the scope-shaped validation about 2.24 ns, and the uncontended lock with its exception boundary about 5.88 ns. Its incremental timings are estimates from substitute implementations, not a profile or additive decomposition of the production resolver. The production measurement and each research-variant timing remain separate observations, so this report assigns no share of production's time to any component.

**Hypothesis.** Production costs about 3.8 ns more than the +lock rung. This experiment does not attribute that difference. It may come from production's second lookup level, segment construction and additional state checks, or from differences between the substitute rungs and production's code.

**Measured.** Lookup cost grows with live regions:
- From 8 to 512 live regions, production rises from 20.17 to 28.38 ns and sorted checked from 4.90 to 12.85 ns, about 1.3 ns per doubling for each.
- At 512 live regions, the lookup rung is the largest increment in the research ladder.

**Hypothesis.** Lookup is a correspondingly larger part of production's cost at high region counts. The experiment does not profile production, so this is not established.

**Measured.** On protected image rows, production writes cost 18.80 ns against 14.70 ns on heap blocks. Sorted checked shows no difference (2.80 against 2.83).

**Hypothesis.** The 4.1 ns difference is production's `deniedWrite` check and `recordWrite` realization.

**Conclusion.** With few regions, production costs several times the research lookup path (14.70 against 1.98–2.76 ns). The ladder suggests that synchronization and scope validation can be substantial at low region counts, and lookup cost grows with live regions in both production and the ladder. This experiment does not establish which component dominates production's time.

### Question 2: one-entry cache under strong locality

**Measured.** On every sequential case, last-run costs 1.17–1.20 ns per access against:
- production at 14.70–17.05 ns, 12–14 times higher;
- sorted checked at 2.72–3.83 ns, 2.3–3.2 times higher;
- native at 0.30–0.38 ns, 3.1–3.9 times lower.

**Measured.** `chase-r1-32k` costs 1.88 ns against 0.86 ns native.

**Measured.** With 32 MiB working sets, memory latency dominates: `chase-r1-32m` is 27.89 ns for last-run, 27.27 ns native and 32.33 ns production.

**Measured.** At one mapping change per 4,096 accesses, the mutation workload's measured medians were within noise of the corresponding no-mutation workload (last-run: 1.22 ns in `mutate-replace-r8`, 1.21 ns in `mutate-protect-r8`, against 1.20 ns in `seq-read-r8-32k`). The experiment found no resolved slowdown at that rate. It does not establish an upper bound on invalidation overhead, isolate the cost of revision handling, or determine behavior at higher mutation rates.

**Conclusion.** A one-entry cache removes most per-access overhead when consecutive accesses stay in one region.

### Question 3: associative caches under alternation

**Measured.** When every access changes region, last-run misses every time and costs 4.68–7.84 ns. That is 1.26–1.48 times sorted checked on the same case, and 3.0–3.9 times better than production. The miss penalty over the plain general path is about 1.4–1.6 ns (probe plus fill).

**Measured.** An associative cache helps while the alternating set fits:

| Cache | Fits | Cost while it fits | Sorted checked | Last-run |
| --- | --- | ---: | ---: | ---: |
| Assoc-4 | 2–4 regions | 2.24–2.58 ns | 3.16–3.62 ns | 4.68–5.14 ns |
| Assoc-8 | up to 8 regions | 2.24–3.38 ns | — | — |
| Assoc-16 | up to 16 regions | 2.24–5.43 ns | — | — |

**Measured.** In dependent chasing:
- `chase-r4-32k`: assoc-4 2.52 ns, last-run 7.71 ns, sorted checked 9.30 ns.
- `chase-r16-32k`: only assoc-16 helps, at 5.95 ns against 13.06 ns.
- `chase-r64-32k`: nothing helps (17.65–19.22 ns).

**Measured.** One region beyond capacity is the adverse case: FIFO replacement then misses every access, and the probe cost is added to every miss.

| Case | Cache | Cache cost | Sorted checked | Last-run |
| --- | --- | ---: | ---: | ---: |
| `alt-r5` | Assoc-4 | 7.75 ns | 3.97 ns | 5.42 ns |
| `alt-r9` | Assoc-8 | 10.84 ns | 4.66 ns | — |
| `alt-r17` | Assoc-16 | 16.64 ns | 6.21 ns | — |

The 16-entry miss costs about 10 ns more than the general path alone.

**Measured.** Even when everything hits, a 16-entry scan in `alt-r16` costs 5.43 ns, close to sorted checked's 6.13 ns.

### Question 4: miss cost, code size and invalidation

**Measured miss cost.** Each cache miss costs its probe plus one general resolution plus a fill. Relative to sorted checked, that adds about 1.4–1.6 ns at one entry and grows with capacity to about 10 ns at 16 entries in the adverse order.

**Measured code size.**
- The inline load probe grows from 39 instructions at one entry to 92, 140 and 236 instructions at 4, 8 and 16 entries.
- Sorted checked is 14 instructions and production 19, because their work is out of line.
- **Hypothesis.** Every guest memory instruction would carry the inline probe, so the 4- to 16-entry sizes are significant for code growth and instruction-cache pressure in large translated functions. This harness does not measure that cost.

**Measured invalidation.**
- With a process-wide revision, a mapping change costs the change itself plus one refill per region used afterwards: 6.7 ns per protect pair, or 78.2 ns per research replacement including a 4 KiB re-initialization.
- At one mapping change per 4,096 accesses, the mutation workload's measured medians were within noise of the corresponding no-mutation workload. The experiment found no resolved slowdown at that rate. It does not establish an upper bound on invalidation overhead, isolate the cost of revision handling, or determine behavior at higher mutation rates. The timed `mutate-*` workload includes the mapping changes and the subsequent refills, not only the revision check.
- This experiment provides no measured justification for adding per-region invalidation to the initial design.
- Production's own replacement (`free` and `malloc`) costs 272.7 ns. It does not involve a cache.

**Measured correctness.** The cache never admitted:
- a write after narrowing;
- an access after removal;
- an old backing after replacement at the same VA;
- an access beyond a shrunken range.

The negative controls confirm that the suite detects each of those defects.

### Question 5: recommendation

**Recommendation: pursue a one-entry last-run cache for the declared profile, and collect one more specifically justified measurement before choosing between one and four entries.**

1. **Measured.**
   - Last-run is the simplest candidate on the measured frontier for locality: within noise of every associative size on all sequential, `chase-r1` and `mutate` cases.
   - Its hit path is the smallest of the caches, at 39 instructions.
   - Its worst measured case is about 1.5 times the research general path, which itself is far below production.
2. **Measured.**
   - Assoc-4 beats last-run substantially only when 2–4 runs alternate (`alt-r2`, `alt-r4`, `chase-r4`).
   - It loses to last-run and to the general path at 5 or more alternating runs.
   - It costs 2.4 times the probe code.
   - Assoc-8 and assoc-16 add code size, and their adverse cases are 2.3–2.7 times the general path. **Do not pursue 8 or 16 entries** on this evidence.
3. **Additional measurement.** Replay access traces from representative translated programs (MEM.1b question 5) to measure how often consecutive scalar accesses alternate between 2–4 effective runs. Synthetic layouts cannot decide this. Choose one or four entries from that distribution.
4. **Keep the sorted general path.** The sorted vector remains the miss handler and the semantic control for every cache test. Index scaling needs real live-region counts first (MEM.1b question 5).
5. **Hypothesis.** The ladder suggests that work like production's lock and scope validation can be substantial. That is the kind of work a cache entry valid "within the current execution scope" may take off the hit path. Today this is safe only because single managed execution leaves no concurrent mutator. The miss path must keep production's full checks. The cache must not hide write realization: a writable entry over protection-tracked image pages needs "special handling pending", for example by sending the first write per page to the general path. This run measured realization only on production, so that design is open.

None of this changes a production default. Adoption, the hit-path ABI and how realization interacts with entries belong to a later milestone (MEM.2b's unified access resolution).

## Remaining MEM.1b questions

MEM.1b.1 does not answer:

- live-allocation and page-run counts and mutation rates of real programs, which decide both the cache size and whether the sorted vector suffices (question 5);
- stable per-allocation backing versus bounded offset arenas, and backing chunk size (question 3);
- sparse reservations and whether MEM.2 needs host VM facilities (question 6);
- direct-mapped and set-associative page TLBs, and mixed 4 KiB/16 KiB page state (question 2);
- break-even for compiler-hoisted span validation, including code growth (question 4);
- runtime-selected stack bounds and machine-defined mark state (question 7);
- the isolated cost of revision handling, and per-region invalidation under higher mutation rates than measured here (question 8);
- the generated image resolver, widths above 8 bytes, crossing accesses, RMW and atomics;
- write realization in a cache design.

## Limits

- **Single managed execution only.** Nothing here qualifies shared-memory behavior, concurrency or cache invalidation under concurrent mutation.
- **Synthetic workloads.** Region counts, sizes and orders are chosen, not observed.
- **Approximate ladder.** The ladder uses substitute implementations shaped like production's components, not production's code. Its increments are estimates, not a profile or additive decomposition of production, and the difference between production and the top rung is not attributed.
- **Mutation resolution.** The `mutate-*` comparison resolves no slowdown at one change per 4,096 accesses. It sets no upper bound on invalidation overhead and does not isolate revision handling.
- **Host-compiled stand-in.** Host-compiled C++ (Apple clang, `-O3`) stands in for generated code. Call shapes match: an inline probe, out-of-line misses and a direct call to the production resolver. Instruction selection inside generated code may differ.
- **No hardware counters.** Without PMU counters, the explanations for chase-latency effects are hypotheses.
- **One host.** All results come from one M2 Max with ordinary desktop background load. Results on other Apple Silicon generations, macOS versions or efficiency-core placement are **not run**.
- **Not run.** The legacy generated image resolver and `forge_image_address` were not run.

## Verification record

| Check | Revision | Result |
| --- | --- | --- |
| `region_cache_bench --verify`, `region_cache_stats --verify` (Release) | `8f2e36b` | Passed (131 comparisons, 3/3 controls, 10/10 counter scripts) |
| Sanitizer `--verify` on both binaries, plus 7 timing and stats cases (`sanitize` preset) | Harness as committed in `7e71c8c` | Passed, no ASan or UBSan reports. LeakSanitizer is unavailable on macOS arm64, so `ASAN_OPTIONS=detect_leaks=0`. |
| `make sanitize` (CTest, ASan and UBSan) | Working tree before `7e71c8c`, during final edits that touched only the excluded research targets | 45/45 passed, `build_provisioning` skipped |
| `make test CONFIG=Debug` | Working tree of `7e71c8c` | 45/45 passed, `build_provisioning` skipped |
| `make format-check`, `make lint` (`LLVM_DIR=$PWD/build/tools/llvm-23.1.5/lib/cmake/llvm`) | Working tree of `7e71c8c` | Passed |
| `gofmt -l`, `go vet ./...`, `go test ./...` in `tools/region-cache` | `8f2e36b` | Passed |
| Full measurement, `go -C tools/region-cache run . -root ../..` | `8f2e36b`, clean tree | Completed, all 86 disassembly assertions held |
| Interpretation correction (documentation only, no rerun): `git diff --check` and a search of this report and the pull request description for production shares and invalidation upper bounds | Correction commit after `d1d5a4e` | Passed. Recorded values, result files and code unchanged. |
| Hosted CI | — | Reported in the pull request |

`make lint` leaves these advisories on the harness:
- 16 `bugprone-easily-swappable-parameters` findings on address, width and size parameters;
- 10 `readability-function-size` nesting findings, all at depth 4 against a threshold of 3, from nested pass, region and offset loops and from guarded mutation lambdas.

They are kept as written. Splitting the loops would add trivial helpers to the timed code without making it clearer.

## Memory and Resource Safety

| Area | Owner and borrowers | Finding | Evidence and limits |
| --- | --- | --- | --- |
| Production heap backing in timing | The runtime's `HeapBlock` owns the bytes. The harness and the research address space borrow the native start during the managed execution. | A production replacement frees the old block. The harness marks the research space stale and remaps every working region before the next research candidate runs, outside timing. No research access can reach freed backing. | `mutate-replace-r8` ran under ASan and UBSan. Release timing checks every checksum. |
| Research backing in verification | `OwnedSpace` owns each backing in a `std::deque`, never freed before the run ends. Regions and cache entries borrow it. | Retired backing is quarantined, and each allocation has an 8-byte tail. A stale or over-wide cache hit reads old or slack bytes, which shows up as a mismatch rather than undefined behavior. An early run without the tail trapped in libmalloc under the width-ignoring negative control, which led to this design. | `--verify` under ASan and UBSan, including all three negative controls. |
| Cache entries | Each cache borrows the address space and its regions' native starts. | An entry is used only under a matching space identity and revision, and after its range, width and permission checks. A stale tag flushes the cache before any fill. | Exact counter scripts, negative controls, and the invalidation and random traces. |
| Execution-result view | The runtime owns `forge_rt_execution`. `ProductionAccess` and `ManagedServices` borrow it during the entry. | After an expected resolver failure, the harness reads the tagged result and restores the pending value, so later accesses run in the same live invocation. The entry publishes its own final result. | Production traces with about 7,000 failures each, under ASan. |
| Instrumented and exercised | `sanitize` preset: `forge_runtime`, its CRT heap and `VirtualProtect` paths, and every harness translation unit | Exercised by `--verify` (all candidates, production traces) and by 7 timing cases. The remaining 20 timing cases reuse the same loops and types with other parameters and were not run under sanitizers. | Debug sanitizer build only. Timing used the uninstrumented Release build. |

## Source ledger

- **Production path:**
  - [`guest_memory.cpp`](../../runtime/src/core/guest_memory.cpp) (`forge_rt_resolve_process_scalar`, `Cursor`, `forge_rt_report_scalar_boundary`);
  - [`instance.h`](../../runtime/src/core/instance.h) (`withInstance`, `Reservation`);
  - [`page_protection.cpp`](../../runtime/src/core/page_protection.cpp) (`deniedWrite`, `recordWrite`);
  - [`heap.cpp`](../../runtime/src/core/heap.cpp);
  - [`execution_checks.cpp`](../../compiler/src/lift/execution_checks.cpp) (generated call);
  - [`image_memory.cpp`](../../compiler/src/lift/image_memory.cpp) (`forge_image_address`).
- **Harness:** [`tests/benchmarks/region_cache`](../../tests/benchmarks/region_cache/README.md), [`tests/CMakeLists.txt`](../../tests/CMakeLists.txt), [`cmake/analysis-owners.json`](../../cmake/analysis-owners.json).
- **Orchestration:** [`tools/region-cache`](../../tools/region-cache/README.md).
- **Results:** [`region-cache-measurements.json`](region-cache-measurements.json), [`region-cache-disassembly.txt`](region-cache-disassembly.txt).
- **Contracts:** [guest memory architecture](../guest-memory-architecture.md), [guest memory investigation](guest-memory-investigation.md), [EXEC.2a qualification](managed-fault-effect-qualification.md).
