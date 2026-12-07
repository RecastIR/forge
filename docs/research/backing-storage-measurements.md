# Backing storage and sparse commitment measurements (MEM.1b.2)

## Status and scope

**MEM.1b.2** is the second bounded slice of [MEM.1b](../guest-memory-architecture.md#mem1b-investigation-scope). It asks which backing-storage organization should carry Forge's planned reserve, commit, decommit and release operations on ordinary macOS ARM64, and it compares three families under identical logical guest-memory operations:

- **A.** ordinary owned chunks of 4 KiB, one host page and 64 KiB;
- **B.** bounded backing arenas;
- **C.** native VM-backed storage, one anonymous private `mmap` per guest allocation.

It is a research experiment. It changes no production runtime, compiler, ABI, default or admission rule, and it adds no production VM backend. Every recommendation below **awaits maintainer acceptance**. The one-entry versus four-entry cache choice from [MEM.1b.1](region-cache-measurements.md) stays deferred. MEM.1b is **not complete**: see [Remaining decisions](#remaining-decisions).

**Later disposition (MEM.1b.3).** This report describes the status at the revisions it records. Its results, revisions and labels are unchanged. The memory specification now holds the [disposition of D-P5 to D-P7](../guest-memory-architecture.md#reconciled-decisions), the owner of each [remaining decision](../guest-memory-architecture.md#deferred-investigations) and the [native-verification ledger](../guest-memory-architecture.md#outstanding-research-verification) for the follow-up below. [MEM.1b.2-V](#native-darwin-qualification-mem1b2-v) subsequently closes native Darwin verification with separately retained evidence.

- **Starting revision:** `main` at [`b494ba60bb0566d7a9c1b868f1930521dca59068`](https://github.com/RecastIR/forge/commit/b494ba60bb0566d7a9c1b868f1930521dca59068). It includes MEM.1a and MEM.1b.1.
- **Shared-support revision:** [`41225c58ddd7f6bbe5be681c98e1ab566996421e`](https://github.com/RecastIR/forge/commit/41225c58ddd7f6bbe5be681c98e1ab566996421e) moves the generic MEM.1b.1 orchestration and harness helpers so that both experiments use one copy. It changes no MEM.1b.1 behavior or result.
- **Harness revisions:** [`1a7d977a53a321698b2b935c251ec58e3f9991c5`](https://github.com/RecastIR/forge/commit/1a7d977a53a321698b2b935c251ec58e3f9991c5) adds the C++ harness, and [`099449de2c63dc1ca4cceb00023fc654fd38bb01`](https://github.com/RecastIR/forge/commit/099449de2c63dc1ca4cceb00023fc654fd38bb01) adds the Go orchestrator.
- **Measured revision:** [`e5f94aca21477e74b1ac968c4a8a23263eee83e8`](https://github.com/RecastIR/forge/commit/e5f94aca21477e74b1ac968c4a8a23263eee83e8) applies the findings of the [independent review](#independent-review).
  - The original performance, resource and reclamation results below were observed at this commit. Later follow-up sections identify their own revisions and evidence separately.
  - The following commit adds this report, the result file and documentation links only.
- **Follow-up revision:** corrections to the harness and this report after a review of [`523fe3b`](https://github.com/RecastIR/forge/commit/523fe3b8b8dedb3d011d7c7bc979ad6402d0b5a9). See [Follow-up corrections](#follow-up-corrections). It changes no recorded measurement.
- **Accepted inputs:**
  - the [guest memory model](../guest-memory-architecture.md#memory-model) and its terms *backing object*, *canonical host byte view*, *backing congruence* and *effective access run*;
  - [mixed page granularity](../guest-memory-architecture.md#mixed-page-granularity);
  - the [MEM.1b scope](../guest-memory-architecture.md#mem1b-investigation-scope) and its questions 3 and 6;
  - [research §5](guest-memory-investigation.md#5-macos-capabilities-and-a-portable-baseline) and [§12](guest-memory-investigation.md#12-reproducible-performance-investigation);
  - the [MEM.1b.1 method](region-cache-measurements.md#method).

Each result is labeled **measured** (observed in this run), **hypothesis** (an explanation the run does not establish), **passed**, **not constructible**, **not run** or **unavailable**.

## Current-source audit

Observed at the starting revision.

| Fact | Evidence |
| --- | --- |
| Production uses no host VM facility. A search of `runtime/src`, `compiler/src` and `cli/src` finds no `mmap`, `mprotect`, `madvise` or Mach VM call. | Source search at `b494ba6` |
| Writable image backing is one eagerly zero-filled `std::vector` per backing template, sized to the whole template and filled from its fragments. | [`process.cpp`](../../runtime/src/core/process.cpp) (`ProcessImage::bindRegions`), gap G12 |
| A CRT heap block is one `std::vector` of the whole block, with one region and one claim word. | [`instance.h`](../../runtime/src/core/instance.h) (`HeapBlock`) |
| Every region is one contiguous native range: `forge_rt_image_region` is `{start, size, bytes, permissions, claim}`. The resolver, the service borrows and the MEM.1b.1 cache candidates all rely on that. | [`runtime.h`](../../runtime/include/forge/runtime.h), [`instance.h`](../../runtime/src/core/instance.h), [MEM.1b.1](region-cache-measurements.md#semantic-profile) |
| There is no reserve, commit or decommit. Guest protection is a per-page software overlay, so nothing assumes a 4 KiB host page. | [`page_protection.cpp`](../../runtime/src/core/page_protection.cpp), [mixed page granularity](../guest-memory-architecture.md#mixed-page-granularity) |
| Native congruence is not guaranteed for heap blocks (gap G9). | [`heap.cpp`](../../runtime/src/core/heap.cpp) |
| No code reads resident size, physical footprint or page residency. | Source search at `b494ba6` |

So the experiment cannot instrument a production commit path. It is a standalone model, and its candidates are compared with each other and with two whole-allocation controls that have production's shape.

## Semantic profile

The same logical layer, [`GuestSpace`](../../tests/benchmarks/backing_storage/guest_space.h), runs over every candidate. A candidate holds bytes only.

| Dimension | Declared profile |
| --- | --- |
| Memory | Ordinary, private, nonstack guest memory in a 47-bit guest address range |
| Execution | Single managed execution, one thread. No lease, lock or concurrent mutation. |
| Guest page | 4 KiB (`FORGE_RT_GUEST_PAGE_SIZE`). The host page is discovered with `sysconf` and never assumed. |
| Inputs | Validated, page-aligned requests. No Win32 rounding, flag translation, error precedence, guard page or copy-on-write. |
| Permissions | No access, read-only or read-write per guest page, enforced in software by the logical layer |
| Outcomes | `Ok`; `Rejected` for an invalid request; `HostFailure` when a host acquisition fails; `Busy` when a commit needs storage a borrower still holds; or `Fault` with the first failing address and its reason (unmapped, not committed or protection) |
| Scalars | Widths 1, 2, 4 and 8 at any offset. A store that would fault writes nothing. |

| Operation | Behavior in this profile |
| --- | --- |
| Reserve | Creates an allocation with a never-reused allocation identity and a never-reused backing identity. Commits nothing. |
| Commit | Stages backing for every uncommitted page of the range, then publishes. A failure publishes nothing. A newly committed page reads zero. |
| Commit of a committed page | Keeps contents and applies the requested permission |
| Protect | Changes permission on committed pages only and keeps contents |
| Decommit | Removes commitment and access at once. Contents are discarded logically, whatever the store retains. |
| Commit after decommit | Reads zero |
| Release | Ends the allocation and every view of it |
| Resolve | Returns a native pointer, the permitted contiguous extent, and the allocation identity, backing identity and revision that a later validation compares |
| Retire backing | Storage that a borrower still holds stays intact until the last borrow ends, then goes back to the store |

Commitment is logical state. No candidate and no check infers it from host residency.

## Candidate designs

| ID | Family | Mechanism | Native congruence to guest |
| --- | --- | --- | --- |
| `chunk-4k` | A | One `aligned_alloc` chunk per guest page, keyed by guest address | 4 KiB |
| `chunk-host` | A | One chunk per host page (16 KiB here), keyed by guest address rounded down | Host page |
| `chunk-64k` | A | One 64 KiB chunk, keyed by guest address rounded down | 64 KiB |
| `arena-1m` | B | 1 MiB arenas of 4 KiB slots. First fit for a whole run, otherwise a new arena. Arenas are added and removed, never grown or moved. One empty arena is kept. | 4 KiB |
| `vm-mmap` | C | One anonymous private read-write `mmap` covering the reservation, taken at reserve and unmapped at release. Commit and decommit are logical. Storage is retained. | Host page |
| `vm-mmap-managed` | C | The same mapping created `PROT_NONE`. A host page becomes accessible when its first guest page commits. When its last guest page decommits it gets `MADV_FREE` and `PROT_NONE` again. | Host page |
| `whole-calloc` | Control | `calloc` of the whole reservation at reserve | 16 bytes |
| `whole-vector` | Control | Zero-filled `std::vector` of the whole reservation at reserve: production's shape today | 16 bytes |

A chunk is freed when its last guest page decommits. A chunk, an arena slot or a retained mapped page that held contents before is zeroed when it is committed again. `vm-mmap-managed` keeps the host protection of a shared host page at read-write while any guest page in it is committed, so guest permissions stay a software matter, as the [baseline](../guest-memory-architecture.md#mixed-page-granularity) requires.

All host calls go through one shim, [`host_memory.cpp`](../../tests/benchmarks/backing_storage/host_memory.cpp). It counts acquisitions and releases, injects failures at a chosen acquisition, and under AddressSanitizer poisons storage the guest has given up.

Not evaluated: `mmap(MAP_FIXED)` overlays, `munmap` of part of a reservation, Mach VM calls, the native 4 KiB process mode, guard pages, copy-on-write and other arena sizes or fit policies. Unmapping part of a reservation would let another mapping take the hole, and reclaiming it would need a fixed-address mapping, which the [architecture](../guest-memory-architecture.md#guest-platform-memory-core-and-host-backend) tells Forge to avoid.

### Ownership

```mermaid
flowchart LR
    subgraph Logical["Guest space (same for every candidate)"]
        A["Allocation<br/>allocation ID, backing ID, revision"]
        S["Page-state runs<br/>committed, permission"]
        P["Pins<br/>open borrows, deferred retirements"]
    end
    subgraph Store["Backing store (candidate)"]
        U["Unit per backing ID"]
        N["Native storage<br/>chunks, arena slots or one range"]
    end
    V["View<br/>native pointer, extent, IDs, revision"]
    A --> S
    A -- "owns by backing ID" --> U
    U -- owns --> N
    V -. "borrows" .-> N
    V -. "validated against" .-> A
    P -. "keeps storage until last borrow ends" .-> U
```

```mermaid
flowchart TB
    subgraph A["A. Ordinary chunks"]
        a1["Allocation"] --> a2["Sorted chunk table"]
        a2 --> a3["Chunk 0"]
        a2 --> a4["Chunk 1"]
        a2 --> a5["... one per touched chunk"]
    end
    subgraph B["B. Bounded arenas"]
        b1["Allocation"] --> b2["Sorted extent table"]
        b2 --> b3["Arena 0: slots shared by allocations"]
        b2 --> b4["Arena 1"]
    end
    subgraph C["C. Mapped range"]
        c1["Allocation"] --> c2["One native range<br/>base + guest offset"]
    end
```

| Question | A. Ordinary chunks | B. Bounded arenas | C. Mapped range and the controls |
| --- | --- | --- | --- |
| Who owns native backing | The store owns each chunk, on behalf of one backing identity | The store owns each arena. A slot is lent to one backing identity at a time. | The store owns one range per backing identity |
| What identifies one backing lifetime | Backing identity plus the chunk's life, which ends when its last guest page decommits | Backing identity plus the slot assignment, which ends at decommit | The backing identity alone. The range lives from reserve to release. |
| Who may borrow the canonical byte view | A holder of a view that still validates, during the single managed execution | Same | Same |
| What bounds a contiguous borrow | The earliest of the page-state run end and the chunk end | The earliest of the page-state run end and the extent end, at most one arena | The page-state run end. Storage never bounds it. |
| What invalidates a resolution | Decommit, protect, release, and a commit that changes a committed page's permission. Each raises the allocation's revision. | Same | Same |
| When retired storage may be reused | After the last borrow of that backing ends. Then the chunk goes back to the allocator. | After the last borrow ends. Then another allocation may take the slot. | A decommitted page is reused only by its own allocation, after zeroing. The range returns to the host at release, after the last borrow ends. |
| Retained ownership after guest release | None, unless a borrow is open. Then the store keeps the chunks until it ends. | The arena stays while any slot in it is live, and one empty arena is kept | None, unless a borrow is open |
| Future concurrency: physical reclamation | Native storage can be freed at any decommit, so reclamation must also wait for admitted readers at every decommit | Same, and a recycled slot can hold another allocation's bytes, so access through stale authority would reach foreign data rather than a fault | Native storage is reclaimed only at release. Nothing ever moves. |
| Future concurrency: access revocation | Protection narrowing, decommit and release revoke authority before they report success | Same | Same. Retained storage does not remove this obligation. |

No candidate relocates live backing. The arena candidate adds arenas and never grows one, so it does not have the relocation problem the task warns about.

The research keeps four things apart, as the [access contract](../guest-memory-architecture.md#guest-memory-access-contract) does:

1. **Access authority** is the logical page state. Decommit and protect remove it at once, even while storage survives.
2. **Backing lifetime** is the store's unit. It may outlive authority.
3. **Reuse eligibility** begins when the last borrow ends, never at decommit itself.
4. **Mutation completion** is the publication point of a commit, after every acquisition succeeded.

The candidates differ in backing lifetime and reuse, not in access authority. Stable contiguous backing simplifies physical retirement and reclamation because ordinary decommit does not release native storage. It does not eliminate the need to revoke old access authority, invalidate derived access state, and coordinate mapping mutations. Every revoking operation remains subject to the established CONC.1 and EXEC.1 contracts. The [memory specification](../guest-memory-architecture.md#requirements-for-future-concurrent-execution) states both obligations for each operation.

A commit into a backing whose decommitted pages a borrower still holds returns `Busy`. Serving it would need second storage for the same guest pages, which a model with one canonical view per backing does not have. Production needs a deliberate answer here: refuse, wait for the borrow or give the page a new backing identity.

## Method

### Harness and orchestration

- **Code.** [`tests/benchmarks/backing_storage`](../../tests/benchmarks/backing_storage/README.md) is C++20. Its one target, `backing_storage_bench`, is `EXCLUDE_FROM_ALL`, is not registered with CTest, and disables LTO and unity builds. It links `forge_runtime` only for the public guest page size.
- **One logical layer.** Reservations, page state, permissions, identities, views and borrows live in `GuestSpace`. The candidates differ only in the store behind it. Every timed phase therefore includes the same logical bookkeeping, and a difference between two candidates comes from the store and the host.
- **Orchestration.** [`tools/backing-storage`](../../tools/backing-storage/README.md) is Go 1.27.4, standard library only, outside every build and CI job. It runs:
  1. build;
  2. `--verify`, where any failure stops the run;
  3. `--observe` once per case and candidate, each in a fresh process;
  4. `--reclaim` for four host reclamation modes and two scenarios;
  5. timing;
  6. result writing.
- **Shared support.** The child-process runner, the correctness gate, identity capture and statistics come from [`tools/internal/research`](../../tools/internal/research/), which MEM.1b.1's orchestrator now uses as well. MEM.1b.1's result files are unchanged.

### Toolchain and host

| Item | Value |
| --- | --- |
| Host | Apple M2 Max (`Mac14,6`), 8 performance and 4 efficiency cores, macOS 26.7.3 (25G342), arm64 |
| Effective host page size | 16384 bytes, from `sysconf(_SC_PAGESIZE)` in the harness and from `hw.pagesize` |
| Compiler | Apple clang 21.0.0 (clang-2100.4.1.1), SDK 27.2, CMake 4.5.1 |
| LLVM | Not part of the measured binary. LLVM 23.1.5 from `build/tools/llvm-23.1.5` supplied `clang-format` and `clang-tidy` for the quality checks. |
| Build | Runtime-only (`FORGE_RUNTIME_ONLY=ON`), `CMAKE_BUILD_TYPE=Release` (`-O3 -DNDEBUG`), `CMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF`, sanitizers off |
| Orchestrator | Go 1.27.4, standard library only |
| Tree | The measured revision with one untracked directory, `.claude/`, which holds an unrelated session's worktree and no source of this change. The orchestrator refuses any untracked file, so the run used `-allow-dirty`. The result file records the status line. |
| Power and load | **Battery power**, 69% at the start and 68% at the end. No thermal, performance or CPU-power warning recorded by `pmset -g therm` before or after. 1-minute load average 1.16 at the start and 1.23 at the end. The low-power-mode line was unavailable from `pmset -g`. |
| Scheduling | Each process requests `QOS_CLASS_USER_INTERACTIVE`. macOS offers no core pinning, so performance-core placement is not guaranteed. |
| Clock | `std::chrono::steady_clock`, which ticks every 41.7 ns on this host |
| Memory statistics | `task_info(TASK_VM_INFO)` for virtual size, resident size and `phys_footprint`, `mincore` for the residency of a mapped range, and `malloc_zone_statistics`. Each record says whether a statistic was available. All were, except `mincore` after a range is unmapped. |
| Hardware counters | **Unavailable.** No unprivileged PMU access, so the results have no instruction, fault-latency or cache-miss counts. |

### Sampling

- Each case and candidate runs in **5 independent processes**. A process times **one candidate**, so allocator caches and mappings never carry from one candidate into another.
- Candidate order rotates by round and reverses in odd rounds. Case order reverses in odd rounds. The tool pauses one second between processes.
- Inside a process, the harness runs the whole case once as a **cold run**, then 9 more times. Every run builds a fresh store and guest space and tears them down, and the harness checks that no native storage is left.
- That gives **45 samples and 5 cold runs** per candidate and case. Cold runs are reported separately and are not samples.
- A sample is the sum of the `steady_clock` intervals of one lifecycle phase in one run. The clock ticks every 41.7 ns on this host, so a phase that takes less than about 2 µs in total is **not resolved** and is not compared.
- Sweeps and chases verify their checksum or final address after the timed interval. Nothing is `volatile`.

After the cold run, the ordinary allocator recycles memory the process already touched, while a fresh `mmap` always starts untouched. The warm samples therefore describe **repeated** commitment inside a long-lived process, and the cold runs describe **first** commitment. Both are reported, because a guest that commits each page once looks like the cold run.

### Workloads

All workloads are synthetic. Sizes and patterns are chosen, not observed, and **they do not establish what real applications reserve or commit**. Every candidate replays the same operation list, built once from fixed seeds. A case commits at most 256 MiB. The eager control `whole-vector` is **not run** for reservations above 512 MiB, where it would allocate and zero the whole reservation.

| Family | Cases | Shape |
| --- | --- | --- |
| Sparse reservation | `sparse-empty-8g`, `sparse-clustered-8g`, `sparse-scattered-8g`, `sparse-many-64x128m` | 8 GiB reserved in one or 64 allocations, with nothing, one 4 MiB cluster, 1,024 scattered single pages or 64 KiB per allocation committed |
| Incremental commitment | `incremental-1p`, `incremental-16p` | 16 MiB committed 1 or 16 pages at a time in address order |
| Dense commitment | `dense-16m`, `dense-128m`, `dense-64x256k` | One fully committed allocation, decommitted and recommitted whole, or 64 small fully committed allocations |
| Stack-like growth | `stack-down-16x1m` | 16 reservations of 1 MiB, each committed downward 16 KiB at a time |
| Decommit and recommit | `recommit-single`, `recommit-runs` | Every fourth page, or 8 of every 32 pages, of 4 MiB decommitted and recommitted while the neighbors stay live |
| Allocation churn | `churn-mixed` | 2,048 seeded reserve-and-commit or release steps over 48 slots of 1 to 64 pages |
| Fragmentation | `fragment-holes` | Half of 16 MiB decommitted page by page, then 8 MiB committed elsewhere in mixed run sizes |
| Mixed page state | `mixed-state` | 16 MiB as a repeating pattern of writable, reserved, read-only and writable pages, so every 16 KiB host page holds four different guest states |
| Access | `chase-dense`, `chase-scattered-8g` | 65,536 dependent loads over 1,024 pages, in one 4 MiB run or scattered through 8 GiB |

The lifecycle phases are `reserve`, `commit`, `touch` (first write to every committed page), `sweep` (sequential reads through resolved spans), `chase`, `decommit`, `recommit`, `retouch`, `protect`, `release` and `teardown` (destroying the guest space and the store, which returns whatever a store kept). Backing acquisition and zeroing happen inside `commit` and `recommit` for the ordinary candidates and inside `touch` for a fresh mapping, so the report also gives `commit + touch`, the cost of bringing a page into use.

## Reproduction

The measured revision builds and verifies itself before it measures. From the repository root:

```bash
go -C tools/backing-storage run . -root ../..
```

The tool refuses a tree with uncommitted or untracked files unless `-allow-dirty` is given. To run the conformance suite alone:

```bash
cmake -S . -B build/tmp/backing-storage-release -DFORGE_RUNTIME_ONLY=ON -DCMAKE_BUILD_TYPE=Release -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF
```

```bash
cmake --build build/tmp/backing-storage-release --target backing_storage_bench
```

```bash
build/tmp/backing-storage-release/tests/backing_storage_bench --verify
```

Single measurements use the same binary:

- `--list-cases` prints the case and candidate catalog.
- `--time <case> --candidate <name> --process <k> [--samples <n>]` times one candidate.
- `--observe <case> --candidate <name>` records resources at each checkpoint.
- `--reclaim <mode> --scenario <full|interior>` observes one host reclamation mode.

[`backing-storage-measurements.json`](backing-storage-measurements.json) is the machine-readable result. It records:

- revision, tree status, toolchain identities, build cache entries and the binary's SHA-256;
- host conditions before and after the run;
- every verification record;
- every resource observation, span record and peak;
- every reclamation observation;
- raw timing samples per process and phase, cold runs, pooled summaries and per-process medians.

## Correctness results

Conformance ran before any measurement, in the Release build of the measured revision, and **passed**. The orchestrator stops at the first failed comparison, failed property or undetected control.

Each candidate replays every trace in lockstep with an independent [reference model](../../tests/benchmarks/backing_storage/reference_model.h). The reference keeps one record and one 4 KiB byte array per committed page in ordered maps. It shares no allocator, page-run, transaction or resolution code with the candidates. After every operation the harness compares status, fault reason, fault address and value. At the end of a trace it compares the state of every page and every committed byte.

| Required scenario | How it is checked | Result |
| --- | --- | --- |
| Large untouched reservation | `untouched-reservation` trace on 8 GiB, and the `sparse-reservation` property: no backing, and metadata that does not grow with the reservation | Passed for 7 candidates. **Not run** for `whole-vector`, which would zero 8 GiB. |
| Sparse commitment | `sparse-commit`: only committed pages resolve | Passed |
| Initial commitment | `initial-zero`: every byte of a new page is read | Passed |
| Duplicate commitment | `duplicate-commit`: contents survive, the new permission applies | Passed |
| Partial decommit | `partial-decommit`: the page faults, neighbors keep bytes and permissions | Passed |
| Recommit | `recommit-zero`, and the `stale-recommit` control | Passed |
| Mixed permissions | `mixed-page-group`: one host page holds writable, read-only, no-access and reserved guest pages | Passed |
| Allocation replacement | `allocation-replacement`: an obsolete view fails validation at the same guest address, and the `recycled-identity` control | Passed |
| Backing reuse | `backing-reuse`: reused storage reads zero and carries no written-page mark | Passed |
| Fragmented backing | `fragmented-backing`: every returned span is read to its end and compared, and the `span-ignores-placement` control | Passed |
| Guest rebasing | Every trace runs at three bases: `0x10000000`, `0x7ffc00001000` near the top of the 47-bit range, and `0x234567000`. The last two are not host-page aligned. The reference model confirms the rebased traces are equivalent. | Passed |
| Alignment | Every resolved view in every replay: native address congruent to guest address modulo the candidate's declared granule | Passed |
| Failed commitment | `failed-commit` property and the `partial-publication` control | Passed where a commit acquires anything. See below. |
| Process teardown | Every replay: no native acquisition outlives the store | Passed |

Totals: **568 trace comparisons passed and 3 were not run**. That is 45 traces on each of the 8 candidates, 42 on each of 5 reclamation variants, and one reference self-check. The three not run are the 8 GiB untouched reservation on `whole-vector` at its three bases.

### Independent guest pages inside one host page

The discovered host page is 16,384 bytes, so one host page holds four guest pages. The property is **passed**: 39 of 39 `mixed-page-group` replays passed, across 8 candidates and 5 reclamation variants at 3 bases. On a host with 4 KiB pages the harness reports this property as **not constructible** instead.

The trace lays out 16 adjacent guest pages so that each of four host pages holds a writable, a read-only, a no-access and a reserved guest page, each committed page with distinct contents. It then decommits interior pages and commits them again with other permissions. It checks that:

- the neighbors keep their bytes and permissions;
- a decommitted page does not resolve, although every candidate still holds host storage for its neighbors;
- a view taken before the decommit no longer validates;
- a recommitted page reads zero and is marked unwritten;
- a span never extends across a page whose state differs.

The `access-follows-storage` control grants access wherever storage survives. It is detected, which shows the check does not pass by accident.

### Transaction failure

The harness injects a failure at the first, the middle and the last host acquisition of one multi-page commit over a partly committed range. After the failed commit it requires:

- the same logical state as before, compared with the reference model;
- unchanged contents of the pages that were already committed;
- the same store accounting, including staged slots and chunks;
- the same count of live host acquisitions and the same host-accessible bytes.

| Candidate | Acquisitions in the commit | Result |
| --- | ---: | --- |
| `chunk-4k` | 594 | Passed at 0, 297 and 593 |
| `chunk-host` | 148 | Passed at 0, 74 and 147 |
| `chunk-64k` | 36 | Passed at 0, 18 and 35 |
| `arena-1m` | 2 | Passed at 0 and 1 |
| `vm-mmap-managed` | 3 | Passed at 0, 1 and 2 |
| `vm-mmap`, `whole-calloc`, `whole-vector` | 0 | **Not constructible.** Commit acquires nothing, so nothing can fail. A failed reservation is injected instead and **passed**. |

A real `mmap` failure is also provoked with a request the host cannot satisfy, for both mapped candidates. It leaves no unit and no mapping: **passed**.

**Not run at the measured revision:** failure of the harness's own bookkeeping allocations (`std::bad_alloc` from a metadata vector). The stores reserve metadata capacity before they change anything, but no test forced that path. The claim did not hold for `RangeStore`: its recommit allocated after it had begun to change state. [Follow-up corrections](#follow-up-corrections) fixes that and adds deterministic allocation-failure injection.

### Negative controls

Each control plants one defect and must be reported. All six were **detected**.

| Control | Planted defect | Detected by |
| --- | --- | --- |
| `stale-recommit` | Recommit skips zeroing of retained storage | A byte mismatch in `recommit-zero` |
| `access-follows-storage` | A decommitted page stays accessible while its chunk lives | Guest accounting differs from the reference |
| `recycled-identity` | A new allocation reuses the old identities | An obsolete view validates |
| `span-ignores-placement` | A span runs past a storage boundary | A load returns bytes from the wrong slot |
| `partial-publication` | A failed commit publishes the pages it had staged | The invariant that every committed page has storage |
| `advice-on-shared-host-page` | `madvise` is applied to a host page that still holds a committed guest page | The store's self-consistency check |

The last control needs the self-consistency check because `MADV_FREE` discards nothing on this host until memory is short, so the neighbor's bytes survive the defect. See [Host reclamation](#host-reclamation).

## Performance results

Timing cells are the **median [p10–p90]** over 45 samples from 5 processes. Cold values are the median of the 5 cold runs, one per process, so they are weaker evidence than the samples.

### Noise

Measured before any difference is interpreted:

- **Across processes.** The median per-process spread, (max − min) / median of the 5 per-process medians, is **14.6%** over the 774 resolved cells. The 90th percentile is 36.5%. For the 127 whole-lifecycle totals it is 13.4%, with a 90th percentile of 35.1%.
- **Within pooled samples.** The median relative MAD is **8.4%**.
- **Not resolved.** 242 cells take less than 2 µs per run and are left out of these figures.
- **Why it is higher than MEM.1b.1's 3.0%.** These phases are allocator calls, system calls and page faults, not user-space loops, and the host ran on battery power. The run does not separate those causes.

This report treats a ratio below about **1.5** between two candidates as **not established**. Where it quotes a smaller ratio it says so. The store's own counts (units, capacity, spans, metadata) are deterministic and do not depend on this threshold.

### Whole lifecycle

Milliseconds for one complete run of a case: every reserve, commit, access, decommit and release, plus teardown of the store.

| Case | `chunk-4k` | `chunk-host` | `chunk-64k` | `arena-1m` | `vm-mmap` | `vm-mmap-managed` | `whole-calloc` | `whole-vector` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sparse-empty-8g` | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] | 0.00 [0.00–0.00] | 0.04 [0.03–0.05] | 0.04 [0.02–0.04] | 0.05 [0.04–0.06] | — |
| `sparse-clustered-8g` | 1.36 [1.23–1.50] | 0.89 [0.82–1.00] | 0.78 [0.76–1.21] | 0.73 [0.60–0.74] | 1.10 [0.94–1.24] | 0.97 [0.86–1.16] | 0.98 [0.85–1.16] | — |
| `sparse-scattered-8g` | 2.36 [2.12–2.62] | 2.38 [2.16–2.78] | 2.65 [2.39–3.63] | 2.24 [2.04–2.51] | 7.87 [7.22–9.36] | 4.99 [4.50–5.92] | 8.02 [7.24–9.42] | — |
| `sparse-many-64x128m` | 1.40 [1.29–1.48] | 1.00 [0.92–1.09] | 0.78 [0.72–1.21] | 0.77 [0.71–0.87] | 2.49 [2.29–3.02] | 1.45 [1.31–1.84] | 156 [84.6–497] | — |
| `incremental-1p` | 3.51 [3.10–5.38] | 2.66 [2.41–3.31] | 2.23 [1.89–3.07] | 2.79 [2.57–3.72] | 2.65 [2.37–4.18] | 3.34 [2.97–5.23] | 1.73 [1.58–2.23] | 1.91 [1.61–2.40] |
| `incremental-16p` | 3.04 [2.70–4.28] | 2.29 [2.07–3.12] | 2.17 [1.96–3.29] | 1.71 [1.48–2.19] | 2.36 [2.16–3.50] | 2.66 [2.32–4.15] | 1.59 [1.32–1.98] | 1.59 [1.42–1.92] |
| `dense-16m` | 3.94 [3.51–5.13] | 2.99 [2.66–3.83] | 2.76 [2.47–3.40] | 1.80 [1.68–2.39] | 2.46 [2.24–3.89] | 3.22 [2.96–4.96] | 1.77 [1.49–2.28] | 1.74 [1.52–2.28] |
| `dense-128m` | 17.6 [17.5–23.6] | 13.3 [13.3–15.6] | 11.8 [11.6–14.1] | 6.45 [6.20–7.34] | 10.4 [9.99–12.4] | 14.4 [14.3–16.9] | 5.36 [5.18–6.30] | 5.36 [5.23–6.10] |
| `dense-64x256k` | 3.37 [2.93–4.84] | 2.50 [2.21–3.17] | 2.06 [1.85–2.96] | 1.94 [1.72–2.55] | 2.62 [2.38–4.29] | 2.75 [2.47–4.25] | 1.71 [1.38–2.28] | 1.67 [1.54–2.26] |
| `stack-down-16x1m` | 3.68 [3.29–5.85] | 2.76 [2.46–3.84] | 2.21 [1.99–3.47] | 2.68 [2.43–3.79] | 2.57 [2.26–4.09] | 3.74 [3.41–5.66] | 1.66 [1.52–2.34] | 1.76 [1.52–2.38] |
| `recommit-single` | 1.35 [1.20–1.62] | 0.79 [0.70–0.92] | 0.73 [0.65–1.27] | 0.78 [0.61–1.37] | 1.07 [0.84–1.30] | 1.07 [0.84–1.26] | 0.64 [0.38–0.92] | 0.79 [0.64–1.12] |
| `recommit-runs` | 1.26 [1.01–1.51] | 0.81 [0.71–1.31] | 0.69 [0.59–1.30] | 0.51 [0.42–0.92] | 0.88 [0.72–1.00] | 1.14 [0.90–1.62] | 0.49 [0.43–0.71] | 0.51 [0.42–0.76] |
| `churn-mixed` | 4.95 [4.36–6.11] | 4.19 [3.65–5.20] | 3.92 [3.45–4.85] | 3.20 [2.31–4.05] | 6.66 [5.49–9.49] | 7.13 [6.42–8.85] | 3.37 [3.09–3.86] | 3.11 [1.69–3.49] |
| `fragment-holes` | 4.62 [4.18–6.17] | 2.81 [2.46–3.58] | 2.70 [2.35–3.60] | 2.80 [2.47–3.89] | 3.53 [3.15–4.99] | 3.73 [3.44–5.50] | 2.28 [2.13–3.75] | 2.50 [2.17–3.25] |
| `mixed-state` | 3.73 [3.29–4.59] | 3.20 [2.47–4.20] | 3.13 [2.77–4.15] | 3.30 [2.91–4.53] | 3.65 [3.23–5.11] | 4.02 [3.57–5.70] | 3.06 [2.68–3.86] | 2.87 [2.61–3.57] |
| `chase-dense` | 4.16 [3.73–4.90] | 3.92 [3.38–4.91] | 3.20 [2.81–4.05] | 2.42 [2.15–3.04] | 2.03 [1.67–2.39] | 2.07 [1.81–2.53] | 1.58 [1.37–1.97] | 1.73 [1.55–2.04] |
| `chase-scattered-8g` | 5.00 [4.51–5.94] | 5.15 [4.66–6.19] | 5.36 [4.82–7.23] | 5.30 [4.76–6.47] | 9.75 [9.01–11.9] | 6.93 [6.25–8.51] | 9.88 [9.00–12.1] | — |

- `chunk-4k` is the slowest candidate in every dense case. It is 1.6 to 2.0 times slower than `vm-mmap` in `dense-16m`, `dense-128m` and `chase-dense`.
- `vm-mmap` is within the threshold of `chunk-host` and `chunk-64k` in 12 of 17 cases. It is faster in `chase-dense` (1.6 to 1.9 times). It is slower in the three cases that commit small pieces of very large reservations, `sparse-scattered-8g`, `chase-scattered-8g` and `sparse-many-64x128m` (1.8 to 3.3 times), and in `churn-mixed` (1.6 to 1.7 times).
- `vm-mmap-managed` is faster than `vm-mmap` by more than the threshold only in `sparse-scattered-8g` and `sparse-many-64x128m`, where its release is cheaper.
- `whole-calloc` takes 156 ms [84.6–367] for 64 reservations of 128 MiB, more than 60 times any other candidate. See [Reserve and release](#reserve-and-release).

### Bringing pages into use

`commit + touch`, in nanoseconds per 4 KiB guest page. This is the cost from a reserved page to a page that has been written once.

| Case and quantity | `chunk-4k` | `chunk-host` | `chunk-64k` | `arena-1m` | `vm-mmap` | `vm-mmap-managed` | `whole-calloc` | `whole-vector` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dense-16m` | 245 [216–317] | 186 [163–234] | 175 [159–215] | 74.2 [66.0–90.2] | 251 [228–391] | 248 [224–403] | 27.1 [22.3–31.6] | 27.1 [22.4–31.4] |
| `dense-128m` | 195 [194–353] | 151 [150–184] | 137 [132–166] | 62.7 [58.5–76.2] | 182 [171–225] | 174 [170–214] | 18.2 [16.7–21.6] | 18.1 [16.6–21.1] |
| `incremental-1p` | 397 [350–764] | 297 [270–376] | 243 [197–416] | 391 [356–512] | 338 [300–519] | 511 [452–762] | 100 [92.1–118] | 101 [92.0–130] |
| `incremental-16p` | 280 [248–539] | 208 [189–278] | 199 [176–358] | 91.7 [80.9–118] | 262 [239–386] | 324 [282–485] | 30.0 [27.1–38.4] | 33.1 [29.4–38.4] |
| `stack-down-16x1m` | 398 [355–808] | 247 [212–332] | 222 [201–403] | 229 [199–379] | 311 [269–469] | 461 [411–625] | 76.3 [69.0–150] | 77.2 [69.8–98.8] |
| `dense-64x256k` | 253 [226–548] | 218 [192–289] | 200 [174–337] | 130 [115–220] | 307 [273–472] | 316 [281–476] | 69.6 [56.5–104] | 69.7 [64.1–79.9] |
| `sparse-clustered-8g` | 268 [246–304] | 190 [177–215] | 171 [166–595] | 90.4 [76.0–98.2] | 347 [284–418] | 325 [282–429] | 326 [247–388] | — |
| `sparse-scattered-8g` | 941 [833–1,034] | 897 [815–1,083] | 1,127 [954–1,909] | 950 [849–1,058] | 1,769 [1,629–2,137] | 2,413 [2,181–3,072] | 1,762 [1,619–2,125] | — |

Cold runs, same unit:

| Case and quantity | `chunk-4k` | `chunk-host` | `chunk-64k` | `arena-1m` | `vm-mmap` | `vm-mmap-managed` | `whole-calloc` | `whole-vector` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dense-16m` | 771 | 665 | 771 | 679 | 432 | 519 | 442 | 32.6 |
| `dense-128m` | 771 | 634 | 646 | 517 | 382 | 380 | 361 | 34.9 |
| `incremental-1p` | 1,254 | 885 | 763 | 1,170 | 671 | 1,030 | 528 | 274 |
| `incremental-16p` | 801 | 866 | 805 | 700 | 427 | 587 | 429 | 41.7 |
| `stack-down-16x1m` | 1,255 | 920 | 712 | 1,002 | 573 | 1,031 | 479 | 213 |
| `dense-64x256k` | 1,088 | 821 | 710 | 715 | 595 | 602 | 433 | 81.7 |
| `sparse-clustered-8g` | 924 | 742 | 684 | 612 | 455 | 413 | 392 | — |
| `sparse-scattered-8g` | 1,593 | 2,700 | 2,701 | 1,541 | 3,041 | 4,793 | 3,106 | — |

**Measured:**

- **Where the time goes differs.** For a fresh mapping almost all of it is the first touch: `dense-16m` spends 0.10 ns per page in commit and 251 in touch. For chunks most of it is allocation and zeroing inside commit: 136 to 197 ns per page, then 40 to 46 in touch.
- **Warm, dense.** `arena-1m` is 2.2 to 3.4 times cheaper than the chunks and `vm-mmap` in `dense-16m`, `dense-128m` and `incremental-16p`. The differences among `chunk-host`, `chunk-64k` and `vm-mmap` are below the threshold.
- **The controls move their cost into reserve.** `whole-calloc` and `whole-vector` show 18 to 27 ns per page here, but their warm reserve of 16 MiB costs 141 to 147 µs, which is another 34 to 36 ns per page.
- **One page at a time.** In `incremental-1p` the arena loses its advantage (391). Its commit costs 365 ns per page there, against 61 when 16 pages are committed at once.
- **Scattered single pages.** The mapped candidates cost 1,769 to 2,413 ns per page against 897 to 1,127 for chunks and arenas, 1.6 to 2.7 times more.
- **Cold.** In every case except `sparse-scattered-8g`, the cold median of `vm-mmap` is lower than that of every chunk and arena candidate, by 1.1 to 2.2 times.

**Hypothesis, not established:** after the cold run, the ordinary allocator hands back memory that is already resident, so warm ordinary commits pay zeroing but no page fault, while every fresh mapping faults again. In the cold run everything faults, and the ordinary candidates also pay the allocator and an explicit clear. No fault counter was read inside the timed phases.

### Decommit and recommit

Nanoseconds per guest page.

| Case and quantity | `chunk-4k` | `chunk-host` | `chunk-64k` | `arena-1m` | `vm-mmap` | `vm-mmap-managed` | `whole-calloc` | `whole-vector` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dense-16m` decommit | 47.7 [43.5–62.3] | 27.8 [26.0–37.6] | 21.0 [18.3–24.0] | 3.68 [3.20–4.65] | 0.23 [0.15–0.90] | 37.8 [33.9–52.9] | 0.19 [0.12–0.27] | 0.15 [0.10–0.28] |
| `dense-16m` recommit + retouch | 231 [208–280] | 182 [161–231] | 173 [152–206] | 68.5 [61.8–78.3] | 54.3 [47.5–65.2] | 214 [189–279] | 59.3 [51.6–72.4] | 57.0 [52.2–73.5] |
| `dense-128m` decommit | 44.5 [43.7–48.4] | 27.4 [27.2–31.3] | 18.8 [18.0–23.1] | 2.33 [2.10–2.80] | 0.03 [0.02–0.06] | 25.3 [24.5–30.7] | 0.02 [0.01–0.03] | 0.02 [0.02–0.03] |
| `dense-128m` recommit + retouch | 195 [193–206] | 150 [149–171] | 135 [132–155] | 61.3 [58.2–69.4] | 46.9 [45.6–52.2] | 158 [157–184] | 47.5 [45.3–53.9] | 47.8 [45.9–51.8] |
| `recommit-runs` decommit | 129 [101–165] | 83.0 [63.8–111] | 46.5 [37.6–64.8] | 43.5 [31.7–65.8] | 35.2 [23.6–61.2] | 495 [344–645] | 41.3 [24.7–81.7] | 43.1 [24.6–86.6] |
| `recommit-runs` recommit + retouch | 707 [547–897] | 313 [267–490] | 243 [207–312] | 166 [139–230] | 183 [139–203] | 488 [386–626] | 148 [126–191] | 150 [121–204] |
| `recommit-single` decommit | 540 [488–699] | 198 [169–243] | 184 [149–232] | 287 [240–411] | 194 [131–309] | 256 [219–347] | 212 [119–306] | 282 [193–413] |
| `recommit-single` recommit + retouch | 985 [875–1,162] | 552 [489–645] | 533 [473–620] | 944 [745–1,409] | 935 [711–1,212] | 947 [777–1,107] | 790 [470–1,080] | 960 [781–1,341] |

**Measured:**

- **Retaining storage makes recommit cheap.** In `dense-16m`, `vm-mmap` recommits and rewrites a page in 54 ns: 31 to clear it and 22 to write it. The chunks free at decommit and allocate again, and take 173 to 231 ns, 3.2 to 4.3 times more. `arena-1m` takes 68.5 ns, within the threshold of `vm-mmap`.
- **Host protection and advice cost what retention saves.** `vm-mmap-managed` takes 214 ns in `dense-16m`, 3.9 times `vm-mmap`, and 495 ns per page to decommit runs in `recommit-runs`, 14 times `vm-mmap`.
- **Zeroing.** Chunks and the arena clear every page at every commit: 32 MiB in `dense-16m`. The mapped range starts from pages the host supplies as zero and clears only pages it retained: 16 MiB.
- **Single pages amid live neighbors.** In `recommit-single` every candidate lands between 533 and 985 ns per page, and the spreads there are 15% to 69%. Those costs are mostly the sorted page-state vector of the shared logical layer, which every candidate pays. The range stores also update a second run table that records which pages were retained. Production can fold that into the page state.

### Reserve and release

Microseconds per operation.

| Case and quantity | `chunk-4k` | `chunk-host` | `chunk-64k` | `arena-1m` | `vm-mmap` | `vm-mmap-managed` | `whole-calloc` | `whole-vector` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sparse-empty-8g` reserve 8 GiB | 0.12 [0.08–0.12] | 0.08 [0.08–0.17] | 0.12 [0.08–0.17] | 0.12 [0.08–0.17] | 22.0 [16.6–28.3] | 22.6 [9.21–27.5] | 28.0 [20.3–34.1] | — |
| `sparse-empty-8g` release | 0.04 [0.00–0.04] | 0.04 [0.00–0.04] | 0.04 [0.00–0.04] | 0.04 [0.00–0.04] | 14.0 [10.6–18.8] | 13.9 [7.75–17.3] | 19.9 [13.7–24.3] | — |
| `dense-16m` reserve 16 MiB | 0.17 [0.08–0.75] | 0.17 [0.08–0.38] | 0.17 [0.08–0.75] | 0.17 [0.08–0.83] | 2.38 [1.75–6.46] | 2.83 [2.08–7.71] | 147 [122–176] | 141 [121–179] |
| `dense-16m` release | 95.6 [88.4–133] | 32.4 [30.1–53.8] | 21.1 [18.4–24.9] | 12.8 [11.8–14.5] | 108 [98.9–142] | 104 [90.8–137] | 0.50 [0.42–1.04] | 0.46 [0.38–0.79] |
| `dense-128m` reserve 128 MiB | 0.12 [0.08–0.54] | 0.17 [0.08–0.46] | 0.17 [0.08–0.38] | 0.12 [0.08–0.54] | 3.42 [2.50–5.38] | 3.00 [2.54–7.38] | 971 [953–1,224] | 994 [967–1,231] |
| `dense-128m` release | 720 [687–754] | 279 [278–301] | 108 [107–130] | 71.3 [64.4–82.1] | 688 [640–860] | 520 [498–613] | 1.00 [0.88–1.42] | 0.83 [0.75–1.04] |
| `sparse-many-64x128m` reserve, each | 0.05 [0.04–0.13] | 0.06 [0.05–0.14] | 0.06 [0.04–0.12] | 0.06 [0.04–0.12] | 0.56 [0.49–0.88] | 0.69 [0.55–0.98] | 2,425 [1,313–7,759] | — |
| `sparse-many-64x128m` release, each | 0.58 [0.54–0.65] | 0.39 [0.35–0.42] | 0.32 [0.27–0.35] | 0.27 [0.25–0.34] | 22.7 [20.9–26.0] | 3.41 [2.88–4.08] | 0.35 [0.33–0.47] | — |
| `dense-64x256k` reserve, each | 0.08 [0.05–0.21] | 0.09 [0.05–0.29] | 0.11 [0.05–0.22] | 0.11 [0.05–0.27] | 0.76 [0.61–1.37] | 0.78 [0.63–1.23] | 2.72 [2.14–3.42] | 2.29 [2.13–8.23] |
| `dense-64x256k` release, each | 1.78 [1.62–2.57] | 0.81 [0.72–1.17] | 0.56 [0.50–0.67] | 0.49 [0.43–0.63] | 3.16 [2.90–4.82] | 3.32 [2.97–4.70] | 0.52 [0.44–0.63] | 0.53 [0.48–0.61] |
| `sparse-scattered-8g` release | 23.8 [22.3–27.9] | 32.1 [29.4–44.7] | 72.3 [68.0–80.0] | 4.21 [3.96–4.83] | 4,815 [4,332–5,699] | 1,078 [958–1,473] | 4,952 [4,347–5,869] | — |

**Measured:**

- **Reserve.** Chunks and arenas do nothing at reserve, and the cell is not resolved. An 8 GiB `mmap` takes 22 µs. A 16 MiB or 128 MiB `mmap` takes 2.4 to 3.4 µs.
- **`calloc` of a whole reservation is cheap once and expensive when repeated.** Its cold reserve of 16 MiB takes 7.5 µs, but the warm reserve takes 147 µs for 16 MiB, 971 µs for 128 MiB and 2,425 µs [1,313–7,759] for each of 64 reservations of 128 MiB. **Hypothesis:** the allocator clears a block it recycles. The run does not show what the allocator did.
- **`std::vector` is eager.** Its cold reserve is 2.2 ms for 16 MiB and 15.5 ms for 128 MiB, and it was **not run** at 8 GiB.
- **Release of touched pages costs about the same by `munmap` or by 4 KiB `free`.** 16 MiB: 108 µs mapped, 96 µs `chunk-4k`, 32 µs `chunk-host`, 21 µs `chunk-64k`, 13 µs `arena-1m`. The controls take 0.5 µs because `free` keeps the block. See [Resource accounting](#resource-accounting).
- **Releasing a sparse mapping that was touched in many places is slow.** `sparse-scattered-8g` takes 4.8 ms to unmap 1,024 touched host pages spread through 8 GiB, 4.7 µs per touched page, against 24 to 72 µs for chunks and 4 µs for the arena. `vm-mmap-managed` takes 1.1 ms.

### Access consequences

A sweep reads every committed page through resolved spans. A chase performs dependent loads, each resolved separately.

| Case and quantity | `chunk-4k` | `chunk-host` | `chunk-64k` | `arena-1m` | `vm-mmap` | `vm-mmap-managed` | `whole-calloc` | `whole-vector` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dense-128m` sweep, ns per page | 80.9 [80.3–87.6] | 69.0 [68.6–77.7] | 68.0 [67.5–82.8] | 68.0 [67.5–76.2] | 68.1 [67.7–76.6] | 67.9 [67.6–75.7] | 67.5 [66.8–79.9] | 67.5 [66.8–77.2] |
| `sparse-clustered-8g` sweep, ns per page | 129 [117–142] | 84.6 [77.0–94.8] | 72.6 [71.7–81.2] | 77.2 [63.3–78.3] | 80.2 [69.6–87.4] | 71.8 [63.7–81.2] | 70.1 [63.8–84.8] | — |
| `stack-down-16x1m` sweep, ns per page | 124 [106–150] | 107 [93.7–145] | 77.0 [68.4–109] | 106 [98.1–154] | 70.8 [63.2–121] | 62.3 [57.5–110] | 72.3 [66.0–96.4] | 75.7 [66.8–103] |
| `mixed-state` sweep, ns per page | 141 [124–172] | 125 [96.5–166] | 125 [110–152] | 121 [107–149] | 119 [108–177] | 117 [104–176] | 135 [116–166] | 125 [114–159] |
| `chase-dense` ns per load | 58.6 [52.5–68.5] | 55.6 [47.9–69.4] | 45.1 [39.7–55.1] | 33.9 [30.5–38.7] | 23.2 [19.6–26.9] | 23.5 [21.0–29.4] | 20.9 [18.8–26.4] | 23.2 [20.7–27.2] |
| `chase-scattered-8g` ns per load | 63.4 [57.7–75.7] | 65.4 [59.4–76.8] | 65.0 [58.8–75.9] | 68.3 [61.5–80.3] | 51.7 [47.4–62.9] | 55.1 [50.0–64.2] | 51.7 [47.5–64.4] | — |

Spans returned by one sweep, and the longest span:

| Case | `chunk-4k` | `chunk-host` | `chunk-64k` | `arena-1m` | `vm-mmap` | `vm-mmap-managed` | `whole-calloc` | `whole-vector` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dense-16m` | 4,096 / 4 KiB | 1,024 / 16 KiB | 256 / 64 KiB | 16 / 1,024 KiB | 1 / 16,384 KiB | 1 / 16,384 KiB | 1 / 16,384 KiB | 1 / 16,384 KiB |
| `stack-down-16x1m` | 4,096 / 4 KiB | 1,024 / 16 KiB | 256 / 64 KiB | 1,024 / 16 KiB | 16 / 1,024 KiB | 16 / 1,024 KiB | 16 / 1,024 KiB | 16 / 1,024 KiB |
| `recommit-single` | 1,024 / 4 KiB | 256 / 16 KiB | 64 / 64 KiB | 4 / 1,024 KiB | 1 / 4,096 KiB | 1 / 4,096 KiB | 1 / 4,096 KiB | 1 / 4,096 KiB |
| `fragment-holes` | 2,048 / 4 KiB | 512 / 16 KiB | 128 / 64 KiB | 88 / 320 KiB | 1 / 8,192 KiB | 1 / 8,192 KiB | 1 / 8,192 KiB | 1 / 8,192 KiB |
| `mixed-state` | 3,072 / 4 KiB | 2,048 / 8 KiB | 2,048 / 8 KiB | 2,048 / 8 KiB | 2,048 / 8 KiB | 2,048 / 8 KiB | 2,048 / 8 KiB | 2,048 / 8 KiB |
| `sparse-scattered-8g` | 1,024 / 4 KiB | 1,024 / 4 KiB | 1,024 / 4 KiB | 1,024 / 4 KiB | 1,024 / 4 KiB | 1,024 / 4 KiB | 1,024 / 4 KiB | — |

**Measured:**

- **Spans.** A range store returns one span per page-state run. A chunk store returns one span per chunk: 4,096 spans for 16 MiB with 4 KiB chunks, 1,024 with host-page chunks and 256 with 64 KiB chunks. The arena returns one span per arena when it was filled in address order.
- **Boundary crossings.** One sweep of 16 MiB crosses 4,095, 1,023 or 255 storage boundaries in the chunk stores and 15 in the arena. It crosses none in a range store.
- **Arena contiguity depends on commit order.** `stack-down-16x1m` commits downward, so each new group lands in a slot run that does not continue the previous one. The arena then returns 1,024 spans of 16 KiB where the mapped range returns 16 spans of 1 MiB. After `fragment-holes` it returns 88 spans.
- **Mixed page state bounds every candidate equally.** In `mixed-state` the page-state runs are 8 KiB, and every candidate except `chunk-4k` returns the same 2,048 spans.
- **Sequential throughput follows span length.** `chunk-4k` is slower in every sweep: 80.9 against 67.5 to 69.0 ns per page in `dense-128m`, a ratio of 1.2 with narrow ranges, and 129 against 70 to 85 in `sparse-clustered-8g`, 1.5 to 1.8 times. In `stack-down-16x1m` the two stores that return 16 KiB spans, `chunk-host` and the arena, take 106 to 107 ns against 62 to 77 for the stores with longer spans, 1.4 to 1.7 times. Other differences are below the threshold.
- **Dependent access.** In `chase-dense` a load costs 21 to 24 ns through a range store, 33.9 through the arena and 45 to 59 through chunks, 1.9 to 2.8 times more. In `chase-scattered-8g` chunks and the arena cost 63 to 68 ns against 52 to 55, a ratio of 1.2 to 1.3, which is below the threshold.

Each resolution asks the store where a page lives. A range store adds an offset to a base. A chunk store searches the allocation's chunk table, and the arena searches its extent table. A [region cache](region-cache-measurements.md) would hide part of that cost, and a chunk boundary would end every cached run.

## Resource accounting

The harness keeps these quantities apart and never derives one from another:

| Quantity | Source |
| --- | --- |
| Guest reserved, guest committed | The logical layer's page state |
| Live backing | Bytes of committed guest pages the store holds storage for. It equaled guest committed bytes at all 618 checkpoints. |
| Allocated capacity | Native bytes the store holds for guest pages: whole chunks, whole arenas, the host pages of a mapped range that hold or held a committed page, or the whole allocation for the controls |
| Retained | Storage of decommitted pages that the store still holds |
| Metadata | Bytes of the logical layer's tables and of the store's tables, counted separately |
| Host virtual, resident, footprint | `task_info(TASK_VM_INFO)` for the whole task, as the change since the start of the case. Footprint is `phys_footprint`. |

Sizes are MiB unless marked. One fresh process per case and candidate.

| Case | Candidate | Guest reserved | Guest committed | Live backing | Store units | Allocated capacity | Retained | Logical metadata, bytes | Store metadata, bytes | Host virtual | Resident | Footprint |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sparse-empty-8g` | `chunk-4k` | 8192.0 | 0.0 | 0.0 | 0 | 0.0 | 0.0 | 88 | 32 | 0.0 | 0.0 | 0.0 |
| `sparse-empty-8g` | `chunk-host` | 8192.0 | 0.0 | 0.0 | 0 | 0.0 | 0.0 | 88 | 32 | 0.0 | 0.0 | 0.0 |
| `sparse-empty-8g` | `chunk-64k` | 8192.0 | 0.0 | 0.0 | 0 | 0.0 | 0.0 | 88 | 32 | 0.0 | 0.0 | 0.0 |
| `sparse-empty-8g` | `arena-1m` | 8192.0 | 0.0 | 0.0 | 0 | 0.0 | 0.0 | 88 | 32 | 0.0 | 0.0 | 0.0 |
| `sparse-empty-8g` | `vm-mmap` | 8192.0 | 0.0 | 0.0 | 1 | 0.0 | 0.0 | 88 | 128 | 8192.0 | 0.0 | 0.0 |
| `sparse-empty-8g` | `vm-mmap-managed` | 8192.0 | 0.0 | 0.0 | 1 | 0.0 | 0.0 | 88 | 128 | 8192.0 | 0.0 | 0.0 |
| `sparse-empty-8g` | `whole-calloc` | 8192.0 | 0.0 | 0.0 | 1 | 8192.0 | 0.0 | 88 | 128 | 8192.0 | 0.1 | 0.1 |
| `sparse-clustered-8g` | `chunk-4k` | 8192.0 | 4.0 | 4.0 | 1,024 | 4.0 | 0.0 | 208 | 24,608 | 0.0 | 4.2 | 4.1 |
| `sparse-clustered-8g` | `chunk-host` | 8192.0 | 4.0 | 4.0 | 256 | 4.0 | 0.0 | 208 | 6,176 | 0.0 | 4.1 | 4.1 |
| `sparse-clustered-8g` | `chunk-64k` | 8192.0 | 4.0 | 4.0 | 64 | 4.0 | 0.0 | 208 | 1,568 | 0.0 | 4.1 | 4.1 |
| `sparse-clustered-8g` | `arena-1m` | 8192.0 | 4.0 | 4.0 | 4 | 4.0 | 0.0 | 208 | 992 | 0.0 | 4.1 | 4.1 |
| `sparse-clustered-8g` | `vm-mmap` | 8192.0 | 4.0 | 4.0 | 1 | 4.0 | 0.0 | 208 | 320 | 8192.0 | 4.0 | 4.1 |
| `sparse-clustered-8g` | `vm-mmap-managed` | 8192.0 | 4.0 | 4.0 | 1 | 4.0 | 0.0 | 208 | 320 | 8192.0 | 4.0 | 4.1 |
| `sparse-clustered-8g` | `whole-calloc` | 8192.0 | 4.0 | 4.0 | 1 | 8192.0 | 0.0 | 208 | 320 | 8192.0 | 4.1 | 4.1 |
| `sparse-scattered-8g` | `chunk-4k` | 8192.0 | 4.0 | 4.0 | 1,024 | 4.0 | 0.0 | 73,816 | 24,608 | 0.0 | 4.2 | 4.2 |
| `sparse-scattered-8g` | `chunk-host` | 8192.0 | 4.0 | 4.0 | 1,024 | 16.0 | 0.0 | 73,816 | 24,608 | 0.0 | 16.3 | 16.3 |
| `sparse-scattered-8g` | `chunk-64k` | 8192.0 | 4.0 | 4.0 | 1,021 | 63.8 | 0.0 | 73,816 | 24,608 | 0.0 | 16.4 | 16.5 |
| `sparse-scattered-8g` | `arena-1m` | 8192.0 | 4.0 | 4.0 | 4 | 4.0 | 0.0 | 73,816 | 25,376 | 0.0 | 4.2 | 4.2 |
| `sparse-scattered-8g` | `vm-mmap` | 8192.0 | 4.0 | 4.0 | 1 | 16.0 | 0.0 | 73,816 | 49,376 | 8192.0 | 16.2 | 20.2 |
| `sparse-scattered-8g` | `vm-mmap-managed` | 8192.0 | 4.0 | 4.0 | 1 | 16.0 | 0.0 | 73,816 | 49,376 | 8192.0 | 16.2 | 20.2 |
| `sparse-scattered-8g` | `whole-calloc` | 8192.0 | 4.0 | 4.0 | 1 | 8192.0 | 0.0 | 73,816 | 49,376 | 8192.0 | 16.2 | 20.2 |
| `sparse-many-64x128m` | `chunk-4k` | 8192.0 | 4.0 | 4.0 | 1,024 | 4.0 | 0.0 | 10,240 | 26,624 | 0.0 | 4.2 | 4.2 |
| `sparse-many-64x128m` | `chunk-host` | 8192.0 | 4.0 | 4.0 | 256 | 4.0 | 0.0 | 10,240 | 8,192 | 0.0 | 4.2 | 4.2 |
| `sparse-many-64x128m` | `chunk-64k` | 8192.0 | 4.0 | 4.0 | 64 | 4.0 | 0.0 | 10,240 | 3,584 | 0.0 | 4.1 | 4.1 |
| `sparse-many-64x128m` | `arena-1m` | 8192.0 | 4.0 | 4.0 | 4 | 4.0 | 0.0 | 10,240 | 4,352 | 0.0 | 4.1 | 4.1 |
| `sparse-many-64x128m` | `vm-mmap` | 8192.0 | 4.0 | 4.0 | 64 | 4.0 | 0.0 | 10,240 | 17,408 | 8192.0 | 4.1 | 5.1 |
| `sparse-many-64x128m` | `vm-mmap-managed` | 8192.0 | 4.0 | 4.0 | 64 | 4.0 | 0.0 | 10,240 | 17,408 | 8192.0 | 4.1 | 5.1 |
| `sparse-many-64x128m` | `whole-calloc` | 8192.0 | 4.0 | 4.0 | 64 | 8192.0 | 0.0 | 10,240 | 17,408 | 8193.0 | 5.1 | 6.1 |
| `dense-16m` | `chunk-4k` | 16.0 | 16.0 | 16.0 | 4,096 | 16.0 | 0.0 | 160 | 98,336 | 0.0 | 16.2 | 16.2 |
| `dense-16m` | `chunk-host` | 16.0 | 16.0 | 16.0 | 1,024 | 16.0 | 0.0 | 160 | 24,608 | 0.0 | 16.2 | 16.2 |
| `dense-16m` | `chunk-64k` | 16.0 | 16.0 | 16.0 | 256 | 16.0 | 0.0 | 160 | 6,176 | 0.0 | 16.0 | 16.0 |
| `dense-16m` | `arena-1m` | 16.0 | 16.0 | 16.0 | 16 | 16.0 | 0.0 | 160 | 2,464 | 0.0 | 16.1 | 16.1 |
| `dense-16m` | `vm-mmap` | 16.0 | 16.0 | 16.0 | 1 | 16.0 | 0.0 | 160 | 272 | 16.0 | 16.0 | 16.1 |
| `dense-16m` | `vm-mmap-managed` | 16.0 | 16.0 | 16.0 | 1 | 16.0 | 0.0 | 160 | 272 | 16.0 | 16.0 | 16.1 |
| `dense-16m` | `whole-calloc` | 16.0 | 16.0 | 16.0 | 1 | 16.0 | 0.0 | 160 | 272 | 16.0 | 16.1 | 16.1 |
| `dense-16m` | `whole-vector` | 16.0 | 16.0 | 16.0 | 1 | 16.0 | 0.0 | 160 | 272 | 16.0 | 16.1 | 16.1 |
| `mixed-state` | `chunk-4k` | 16.0 | 12.0 | 12.0 | 3,072 | 12.0 | 0.0 | 147,544 | 73,760 | 0.0 | 12.4 | 12.4 |
| `mixed-state` | `chunk-host` | 16.0 | 12.0 | 12.0 | 1,024 | 16.0 | 0.0 | 147,544 | 24,608 | 0.0 | 16.3 | 16.3 |
| `mixed-state` | `chunk-64k` | 16.0 | 12.0 | 12.0 | 256 | 16.0 | 0.0 | 147,544 | 6,176 | 0.0 | 16.3 | 16.3 |
| `mixed-state` | `arena-1m` | 16.0 | 12.0 | 12.0 | 12 | 12.0 | 0.0 | 147,544 | 50,976 | 0.0 | 12.3 | 12.3 |
| `mixed-state` | `vm-mmap` | 16.0 | 12.0 | 12.0 | 1 | 16.0 | 0.0 | 147,544 | 49,376 | 16.0 | 16.3 | 16.3 |
| `mixed-state` | `vm-mmap-managed` | 16.0 | 12.0 | 12.0 | 1 | 16.0 | 0.0 | 147,544 | 49,376 | 16.0 | 16.3 | 16.3 |
| `mixed-state` | `whole-calloc` | 16.0 | 12.0 | 12.0 | 1 | 16.0 | 0.0 | 147,544 | 49,376 | 16.0 | 16.3 | 16.3 |
| `mixed-state` | `whole-vector` | 16.0 | 12.0 | 12.0 | 1 | 16.0 | 0.0 | 147,544 | 49,376 | 16.0 | 16.3 | 16.3 |

**Measured:**

- **An untouched 8 GiB reservation is free in every sparse candidate.** Chunks and arenas hold 120 bytes of metadata and nothing else. The mapped range holds 216 bytes and 8 GiB of host virtual address space, with no resident memory. `whole-calloc` also stays nonresident, with 8 GiB counted as allocator capacity.
- **Metadata follows the store's unit, not the reservation.** For a 4 MiB cluster: 24,608 bytes for 1,024 chunks of 4 KiB, 6,176 for 256 host-page chunks, 1,568 for 64 chunks of 64 KiB, and 320 for the mapped range.
- **Isolated guest pages cost a host page each wherever storage is host-page congruent.** 1,024 scattered pages are 4 MiB of guest memory. `chunk-4k` and `arena-1m` keep the footprint at 4.2 MiB. `chunk-host` and `chunk-64k` reach 16.3 and 16.5 MiB. The mapped range reaches 20.2 MiB, of which 16.2 MiB is resident data. **Hypothesis:** the other 3.9 MiB is page-table memory for 1,024 separate places in 8 GiB.
- **`chunk-64k` allocates 16 times the committed bytes for isolated pages** (63.8 MiB of capacity for 4 MiB), although only the touched host pages become resident.
- **A reserved guest page inside a live host page costs memory.** In `mixed-state` three of every four guest pages are committed. Stores with 4 KiB placement hold 12 MiB. Host-page-congruent stores hold 16 MiB.

- **Fragmentation keeps partly used storage.** `fragment-holes` decommits every other page of 16 MiB and then commits 8 MiB elsewhere, so 16 MiB is committed at the end. `chunk-4k` holds exactly 16.0 MiB. `chunk-host` holds 23.1 MiB, `chunk-64k` 24.0 MiB, the arena 24.0 MiB and the mapped ranges 23.1 MiB of host pages. A freed 4 KiB piece inside a larger unit cannot be given back, and the arena's single free slots cannot hold the longer runs.
- **Peaks** for every case and candidate are in the result file.

What happens to the same 16 MiB through `dense-16m`. Each cell is retained / resident / footprint in MiB:

| Candidate | After touch | After decommit | After recommit | After release | Host virtual after release | Host acquisitions |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `chunk-4k` | 0.0 / 16.2 / 16.2 | 0.0 / 16.2 / 0.2 | 0.0 / 16.2 / 0.3 | 0.0 / 16.2 / 0.3 | 0.0 | 8,192 |
| `chunk-host` | 0.0 / 16.2 / 16.2 | 0.0 / 16.2 / 16.2 | 0.0 / 16.2 / 16.2 | 0.0 / 16.2 / 16.2 | 0.0 | 2,048 |
| `chunk-64k` | 0.0 / 16.0 / 16.0 | 0.0 / 16.0 / 16.0 | 0.0 / 19.2 / 19.2 | 0.0 / 19.2 / 19.2 | 0.0 | 512 |
| `arena-1m` | 0.0 / 16.1 / 16.1 | 1.0 / 16.1 / 16.1 | 0.0 / 19.1 / 19.1 | 1.0 / 19.1 / 19.1 | 0.0 | 31 |
| `vm-mmap` | 0.0 / 16.0 / 16.1 | 16.0 / 16.0 / 16.1 | 0.0 / 16.0 / 16.1 | 0.0 / 0.0 / 0.0 | 0.0 | 1 |
| `vm-mmap-managed` | 0.0 / 16.0 / 16.1 | 0.0 / 0.0 / 0.0 | 0.0 / 16.0 / 16.1 | 0.0 / 0.0 / 0.0 | 0.0 | 1 |
| `whole-calloc` | 0.0 / 16.1 / 16.1 | 16.0 / 16.1 / 16.1 | 0.0 / 16.1 / 16.1 | 0.0 / 16.1 / 16.1 | 16.0 | 1 |
| `whole-vector` | 0.0 / 16.1 / 16.1 | 16.0 / 16.1 / 16.1 | 0.0 / 16.1 / 16.1 | 0.0 / 16.1 / 16.1 | 16.0 | 1 |

**Measured:**

- **Decommit returns nothing to the host unless the store asks.** `vm-mmap`, the arena and the controls keep 16 MiB resident. So do the chunks, although they called `free` 4,096, 1,024 or 256 times.
- **What `free` does to the footprint is the allocator's choice.** After decommit the footprint fell to 0.2 MiB for `chunk-4k` and stayed at 16 MiB for `chunk-host` and `chunk-64k`. In `dense-128m` it fell for `chunk-4k` and `chunk-host` and stayed for `chunk-64k`. Resident size did not fall in any of them.
- **Only an unmapped range gives everything back.** After release the mapped candidates return to zero resident memory, zero footprint and zero host virtual size. Every ordinary candidate keeps 16 to 19 MiB resident, and the controls also keep the virtual range.
- **`vm-mmap-managed` drops resident size and footprint at decommit**, from 16.1 MiB to 0.0, and faults the pages in again at recommit.

## Host reclamation

One mapped range of 64 MiB is committed and written with a known pattern. Then it is decommitted in one of two ways:

- **full:** every guest page is decommitted, so every host page is idle;
- **interior:** three of the four guest pages in each host page are decommitted, so no host page is idle.

The store then applies one reclamation mode to the idle host pages. The harness waits 2 seconds, reads the retained bytes directly from the host, commits again and reads through the guest.

| Mode | Scenario | Accessible guest pages after decommit | Host pages advised | Resident host pages 2 s later | Footprint, MiB: touched → 2 s after decommit | Decommitted pages still holding old bytes / zero | Recommitted pages reading zero | Kept neighbors intact | Footprint after recommit, MiB | Footprint after release, MiB |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `retain` | full | 0 | 0 | 4,096 of 4,096 | 65.0 → 65.0 | 16,384 / 0 | 16,384 of 16,384 | — | 65.0 | 1.0 |
| `retain` | interior | 4,096 | 0 | 4,096 of 4,096 | 65.0 → 66.0 | 12,288 / 0 | 12,288 of 12,288 | 4,096 of 4,096 | 66.2 | 2.1 |
| `madv-free` | full | 0 | 4,096 | 4,096 of 4,096 | 65.0 → 65.0 | 16,384 / 0 | 16,384 of 16,384 | — | 65.0 | 1.0 |
| `madv-free` | interior | 4,096 | 0 | 4,096 of 4,096 | 65.0 → 66.0 | 12,288 / 0 | 12,288 of 12,288 | 4,096 of 4,096 | 66.2 | 2.1 |
| `madv-free-reusable` | full | 0 | 4,096 | 4,096 of 4,096 | 65.0 → 1.0 | 16,384 / 0 | 16,384 of 16,384 | — | 65.0 | 1.0 |
| `madv-free-reusable` | interior | 4,096 | 0 | 4,096 of 4,096 | 65.0 → 66.0 | 12,288 / 0 | 12,288 of 12,288 | 4,096 of 4,096 | 66.2 | 2.1 |
| `madv-dontneed` | full | 0 | 4,096 | 4,096 of 4,096 | 65.0 → 65.0 | 16,384 / 0 | 16,384 of 16,384 | — | 65.0 | 1.0 |
| `madv-dontneed` | interior | 4,096 | 0 | 4,096 of 4,096 | 65.0 → 66.0 | 12,288 / 0 | 12,288 of 12,288 | 4,096 of 4,096 | 66.2 | 2.1 |

The task asks for five events to be kept apart. On macOS 26.7.3 (25G342), without memory pressure:

| Event | When it happened |
| --- | --- |
| Guest accessibility removed | At decommit, in the logical layer, in every mode and every candidate. It never waited for the host. |
| Guest contents discarded | Logically at decommit. Physically, **no mode discarded them**: 2 seconds after `MADV_FREE`, `MADV_FREE_REUSABLE` or `MADV_DONTNEED`, all 16,384 decommitted pages still held their old bytes. |
| Capacity returned to an allocator | Never for a mapped range. For chunks and arenas at decommit, by `free`. |
| Host virtual mapping released | Only at release, by `munmap` |
| Physical residency reduced | Not by `MADV_FREE` or `MADV_DONTNEED`: all 4,096 host pages stayed resident and the footprint stayed at 65.0 MiB. `MADV_FREE_REUSABLE` left the pages resident by `mincore` but lowered the footprint to 1.0 MiB at once, and `MADV_FREE_REUSE` at recommit restored it. `munmap` returned everything. |

**Measured, and central to the recommendation:**

- **Zero on recommit never came from the host.** Every recommitted page read zero in every mode (16,384 of 16,384 and 12,288 of 12,288) because the store clears a page that held contents before it is committed again. Without that clear the guest would have read its own old bytes in every mode. The `stale-recommit` control shows the conformance suite catches exactly that.
- **A guest page that shares a host page with a committed neighbor cannot be reclaimed.** In the interior scenario no host page is idle, so no mode advises anything, 48 MiB stays retained and the footprint does not move. All 4,096 kept neighbors were intact.
- **`MADV_FREE` followed by `PROT_NONE` behaves differently from `MADV_FREE` alone.** `vm-mmap-managed` applies both, and its resident size and footprint fell to zero at decommit in `dense-16m` and `dense-128m`. The reclamation runs above apply advice only. Which call causes the drop, and whether the pages were freed or only unmapped from the task, was **not isolated**.

These are observations of one macOS build without memory pressure. They are not contracts. The `madvise(2)` manual page says of `MADV_FREE` that the pages "may be reused right away", which permits and does not promise, and it says nothing about contents afterwards. `MADV_FREE_REUSABLE` and `MADV_FREE_REUSE` are defined in the SDK's `sys/mman.h` and are not in the manual page.

## Analysis

### Question 1: can ordinary allocation support large sparse reservations?

**Yes, if the allocation's bytes may be split.** Chunks and arenas allocate nothing at reserve, hold 120 bytes for an 8 GiB reservation, and pass every conformance check. Among all candidates they are the cheapest way to commit isolated pages in a large reservation and the cheapest to release it.

**No, as one contiguous range that Forge controls.** `std::vector` zero-fills the whole reservation. `calloc` did stay nonresident for 8 GiB in this run, but that is the allocator's behavior for large blocks, not something Forge asked for, and its repeated use cost a median of 2.4 ms per 128 MiB reservation. After release the allocator kept the virtual range and the footprint.

### Question 2: which backing granularity?

For chunked storage, **64 KiB is the best of the three, and 4 KiB the worst**:

- 4 KiB chunks are slower in every sweep and in dense lifecycles, and they need the most metadata. Their one advantage is packing isolated pages.
- Host-page and 64 KiB chunks are within the threshold of each other in whole-lifecycle time. 64 KiB needs a quarter of the units and metadata, gives spans four times longer and matches the Windows allocation granularity. It over-allocates isolated pages, but only touched host pages become resident.

**No chunk size removes the structural costs:** a storage boundary ends every span, each resolution searches a table, and decommit frees storage that a recommit must acquire again. The recommended granularity is therefore the allocation itself. See [Recommendation](#recommendation).

### Question 3: do bounded arenas help?

**They help warm dense commitment and isolated pages, and they add state that nothing else needs.**

- For: `arena-1m` was 2.2 to 3.4 times cheaper than chunks and the mapped range to bring dense pages into use in a warm process, it packed scattered pages at 4 KiB, and its release was the cheapest of the sparse candidates.
- Against: its cold cost matched the chunks. Its contiguity depends on commit order, and downward growth produced 1,024 spans where a range produced 16. A slot goes to another allocation after decommit, so a late reader would see foreign bytes instead of stale ones. It keeps an extent table per allocation and an occupancy map per arena, and it never returns an arena's memory to the host while one slot is live.
- Only one configuration was measured: 1 MiB arenas with first fit.

Its measured advantage comes from reusing resident memory in a process that repeats the case. A retained mapped range has the same advantage for recommit, with no slot table. Arenas are **not justified** as the initial mechanism.

### Question 4: does MEM.2a require native VM facilities?

**No.** MEM.2a introduces backing objects, page-state runs and transactional publication for allocations that are fully committed when created. Ordinary allocation serves those, as it does today.

**A sparse reservation held as one contiguous range does need the host to materialize pages on first use.** That arrives with the first reserve operation in MEM.2b or with stacks in MEM.3. An anonymous private `mmap` provides it with two calls, `mmap` and `munmap`. The measurements give no reason to add more:

- `mprotect` bought no semantic property, because 4 KiB state is enforced in software, and it cost 3.9 times more per recommitted page.
- `madvise` alone discarded no contents and left every page resident. Only `MADV_FREE_REUSABLE` lowered the footprint.
- Mach VM calls and fixed-address mappings were not needed for any required behavior and were not evaluated.

Native VM is not required for correctness: chunks and arenas pass the same checks. It is the simplest way to keep the contiguous region that every current consumer relies on.

### Question 5: how does ownership accommodate 4 KiB guest pages on larger host pages?

- **Guest page state is logical and per 4 KiB page.** It is never derived from host protection or residency. All 39 mixed-page replays passed on every candidate and reclamation mode.
- **Host storage is owned per host page or coarser.** A host page stays allocated, readable and writable while any guest page in it is committed, and may stay so while one is merely retained.
- **A host operation applies only to a host page with no committed guest page.** The `advice-on-shared-host-page` control shows what the check catches.
- **Zeroing is done per guest page by the store.** The host cannot zero a quarter of a host page.
- **The cost is memory, not correctness:** up to four guest pages of host memory for one isolated guest page, and a reserved page inside a live host page is backed.

### Question 6: which operations and lifetime guarantees become the foundation?

The operations of the [semantic profile](#semantic-profile) held for every candidate and are independent of the backing choice:

- reserve creates identities that are never reused;
- commit stages, then publishes, and a failure publishes nothing;
- decommit and protect remove authority at once and raise the revision;
- a view validates by allocation identity, backing identity and revision;
- storage that a borrow still covers is retired only after the last borrow ends;
- a page that held contents is cleared before it is committed again.

The backing choice decides how often native storage is physically reclaimed, not how often access must be revoked. With one range per allocation the backing lifetime is the allocation lifetime, and storage is reclaimed at one point, release. With chunks or arenas it is freed or changes owner at every decommit. Under every candidate, protection narrowing, decommit and release revoke access authority and invalidate derived access state, and recommit coordinates initialization, publication and new admission.

## Recommendation

**Every row awaits maintainer acceptance.** The proposed decisions are [D-P5 to D-P7](../guest-memory-architecture.md#proposed-decisions). They select nothing in production.

| Decision | Recommendation | Measured justification |
| --- | --- | --- |
| **Initial backing mechanism** | An ordinary private anonymous allocation initially uses one backing object holding one contiguous native range that covers its reservation. This is an initial policy for that allocation class, not a cardinality rule between allocations and backing objects (D-P5). A sparse reservation takes its range from an anonymous private `mmap` and returns it with `munmap` (`vm-mmap`). An allocation that is committed in full when created, such as an image section or a heap block, keeps ordinary allocation. | Keeps the contiguous region that the resolver, service borrows and cache candidates assume. One span per page-state run, 21 to 24 ns per dependent load against 45 to 59 for chunks, and recommit 3.2 to 4.3 times cheaper than chunks. Small fully committed allocations cost 1.5 to 2.1 times less through ordinary allocation in `churn-mixed` and `dense-64x256k`. |
| **Backing granularity** | The reservation of an ordinary private anonymous allocation. No chunk size and no pool. Native addresses are congruent to guest addresses modulo the host page, which the conformance suite checked at guest bases that are not host-page aligned. | No chunk size removes span boundaries or per-resolution lookups. 64 KiB is the fallback if chunks are ever needed. |
| **Sparse representation** | Sparse sorted page-state runs in core for commitment and permission. The host materializes storage on first touch. Commitment is never read from residency. | An 8 GiB reservation costs 216 bytes and no resident memory. Metadata follows page-state runs: 73,816 bytes for 1,024 isolated pages, the same for every candidate. |
| **Contiguity** | A resolved span ends at a page-state run or at the allocation end. Storage never bounds it. | 1 span for 16 MiB against 256 to 4,096 for chunks. Unaffected by commit order, unlike the arena. |
| **Reclamation** | Decommit removes access and retains storage. Retained storage grants no access. A page that held contents is cleared when committed again. Storage returns to the host at release, after the last owner or borrower that still references it finishes. No `madvise` and no `mprotect` initially. | No advice mode discarded contents or reduced residency, and none can act on a host page with a committed neighbor. Retention made recommit 3.9 times cheaper than the managed variant. |
| **Ownership** | Core owns the backing object and its identities. The host backend creates and destroys the range and decides nothing about guest state. A view borrows bytes and validates by allocation identity, backing identity and revision. | Conformance, failure injection and six negative controls on this exact shape. |
| **Mixed-page handling** | Software state per 4 KiB guest page. A host page stays read-write and backed while any guest page in it is committed. Host operations, if added later, apply to whole idle host pages only. | 39 of 39 mixed-page replays. Cost: 16 MiB held for 12 MiB committed in `mixed-state`, and 16.2 MiB resident for 4 MiB of isolated pages. |
| **Native VM dependency** | **Not required now.** MEM.2a needs no VM call. **Required with the first sparse reservation** under this recommendation, and then only `mmap` and `munmap`. `madvise` is **optional later**. `mprotect`, Mach VM calls and fixed-address mappings are **unjustified** by this evidence. | Question 4. |
| **Extension strategy** | **Stacks:** one reservation per stack with downward commitment, guard pages as page state. **Aliases:** a second guest range that refers to the same backing object and the same native range, never a second native mapping (D-P2). **File mappings and shared memory:** later backing-object types with their own qualified ownership and coherence contracts, which may relate allocations and backing objects differently, for example several views of one backing. **Concurrency:** native storage is reclaimed only at release and never moves, so physical reclamation is coordinated at release. Access revocation is not reduced: protection narrowing, decommit and release still revoke old authority and invalidate derived access state, and recommit coordinates initialization, publication and new admission, under the CONC.1 and EXEC.1 contracts. | `stack-down-16x1m` gives 16 spans of 1 MiB. Aliases, file mappings and concurrency were **not run**. |

**Relation to the established baseline.** The [decision log](../guest-memory-architecture.md#established-decisions) establishes ordinary native macOS allocation as the baseline and treats newer platform facilities as optional. Anonymous `mmap` is available to every macOS process, needs no entitlement and no fixed address, and leaves the guest address envelope alone. It is still a host VM call that production does not make today. D-P6 therefore asks maintainers to decide whether it belongs inside that baseline for sparse reservations. If it does not, the `chunk-64k` fallback below applies.

**Why not the candidate that looked fastest.** `arena-1m` had the best warm dense numbers and `chunk-4k` or the arena the smallest footprint for isolated pages. Neither is chosen:

- The arena's advantage is reuse of resident memory in a repeated synthetic case, and a retained range has it too.
- Both end spans at storage boundaries and release or re-lend storage at decommit, which adds a physical reclamation event to every decommit. The revocation that decommit needs is the same for every candidate.
- The task asks for the simplest candidate that meets the contract and the measured resource needs. One range per allocation has the least state: no chunk table, no extent table, no slot map.

**Where the recommendation is weakest.** A guest that commits many isolated pages across a very large reservation pays for it with a mapped range: 1.6 to 2.7 times more to bring each page into use, about 4 times the resident memory, and milliseconds to release. No input is known to do this, and the synthetic cases do not show how common it is. If one appears, 4 KiB placement in arenas is the measured answer for that allocation type.

**If maintainers decline any VM call,** `chunk-64k` is the fallback: it passes every check, needs no host facility beyond the allocator and was the best of the chunk sizes. It would require every contiguous-region consumer to handle spans that end every 64 KiB.

## Remaining decisions

- **Acceptance of D-P5, D-P6 and D-P7.** They are proposed, not adopted.
- **Whether real inputs scatter isolated commits through large reservations.** That is the case the recommendation serves worst.
- **Commit into pages a borrower still holds.** The research returns `Busy`. Production must choose between refusing, waiting and giving the pages a new backing identity.
- **When to reclaim decommitted pages.** No trigger is proposed. A footprint requirement from a real input would decide it. The interaction of `MADV_FREE` with `PROT_NONE` should be isolated first.
- **Where the retained-page record lives.** The research store keeps its own run table. Production can keep a needs-clear mark in the page state.
- **The size below which an allocation keeps ordinary storage.** The recommendation splits by kind, not by size, and proposes no threshold.
- **The one-entry versus four-entry cache choice** from MEM.1b.1 stays deferred.
- **Other MEM.1b questions** stay open: the allocation index, the invalidation scope, hoisted span validation, runtime stack bounds and the machine-defined mark state.

## Limits

- **Single managed execution only.** No lock, lease or concurrent retirement exists in the research stores.
- **Synthetic workloads.** Sizes, counts and commit patterns are chosen, not observed.
- **Noise.** Battery power, a median per-process spread of 14.6% and no hardware counters. Ratios below 1.5 are not established, and the explanations marked as hypotheses are not established either.
- **Warm samples reuse allocator memory.** The 45 samples describe repeated commitment in one process. First commitment is described by 5 cold runs per cell.
- **No memory pressure.** Reclamation was observed on an idle host. Behavior under pressure, where `MADV_FREE` pages may actually be taken, is **not run**.
- **Whole-task memory statistics.** Resident size and footprint include the harness, its metadata and allocator caches. They come from one process per case and candidate.
- **`mincore` after release** is **unavailable**, because the range no longer exists.
- **One arena configuration,** 1 MiB with first fit.
- **Not evaluated:** `mmap(MAP_FIXED)`, partial `munmap`, Mach VM calls, the native 4 KiB process mode, guard pages, copy-on-write, aliases, file mappings and stacks with guard growth.
- **Not run:** `whole-vector` on 8 GiB reservations, and any case above 256 MiB of committed memory. Bookkeeping allocation failure was not run at the measured revision. The [follow-up](#follow-up-corrections) adds it, with the limits stated there.
- **One host.** One M2 Max, one macOS build, 16 KiB host pages. A 4 KiB host page would make the mixed-page property not constructible, and the harness reports that case as such.
- **Host-compiled stand-in.** Native C++ stands in for generated code and for the production runtime, which has no commit path to measure.

## Verification record

| Check | Revision | Result |
| --- | --- | --- |
| `backing_storage_bench --verify` (Release) | `e5f94ac` | Passed: 568 comparisons passed and 3 not run, 27 properties passed, 3 not constructible and 1 not run, 6 of 6 controls detected |
| Sanitizer batch (`sanitize` preset, ASan and UBSan): `--verify`, 9 timing cases with their observations for every candidate that runs them, and 8 reclamation runs | `e5f94ac` | Passed: 571 comparisons, 28 properties, 3 not constructible, 6 of 6 controls, 150 measurement runs, no ASan or UBSan report. The untouched reservation is 256 MiB in this build, so the eager control runs it. LeakSanitizer is unavailable on macOS arm64, so `ASAN_OPTIONS=detect_leaks=0`. |
| Full measurement, `go -C tools/backing-storage run . -root ../.. -allow-dirty` | `e5f94ac`, with one unrelated untracked directory | Completed. The conformance gate passed before any measurement. |
| First full measurement | `099449d` | **Discarded** after the independent review. It is not part of the result file. |
| `make test CONFIG=Debug` | Working tree of the report commit | 45/45 passed, `build_provisioning` skipped |
| `make sanitize` (CTest, ASan and UBSan) | Working tree of the report commit | 45/45 passed, `build_provisioning` skipped |
| `make format-check`, `make lint` (`LLVM_DIR=$PWD/build/tools/llvm-23.1.5/lib/cmake/llvm`) | Working tree of the report commit | Passed |
| `region_cache_bench --verify`, `region_cache_stats --verify` (Release, after the shared-support extraction) | Working tree of the report commit | Passed |
| `gofmt -l`, `go vet ./...`, `go test ./...` in `tools` | Working tree of the report commit | Passed. `tools/region-cache` has no test files. |
| Hosted CI | — | Reported in the pull request |

The report commit changes documentation and the result file only, so the working-tree checks ran the code of the measured revision.

`make lint` leaves these advisories on the harness:

- 24 `bugprone-easily-swappable-parameters` findings on guest address, page count and size parameters;
- 15 `readability-function-size` findings, all for nesting depth 4 against a threshold of 3, from loops over runs, chunks and pages inside a guarded branch.

They are kept as written. Splitting those loops would add trivial helpers without making the stores or the checks clearer.

## Independent review

One bounded review was performed by a separate AI reviewer with fresh context: a subagent of the authoring session, not a person. It read the diff from the shared-support revision to the orchestrator revision and was limited to lifetime handling, transaction failure, measurement comparability and mixed-page correctness. It changed no code.

It reported **no defect** in lifetime handling, rollback or mixed-page behavior. Its findings concerned measurement comparability and what the checks could miss. The first full measurement, taken at the orchestrator revision, was discarded. Every finding except one part of one was resolved in the measured revision, and everything was rerun.

| Finding | Severity | Resolution in the measured revision |
| --- | --- | --- |
| Exact-size `reserve` calls on bookkeeping vectors made incremental commitment quadratic in every candidate | High | Geometric growth. `incremental-1p` for `chunk-4k` fell from 17.4 ms to 3.5 ms. |
| The retaining mapped store computed idle host pages and discarded them. Chunk and arena decommit scanned a whole table per call. | Medium | Decommit touches only the affected chunks and extents. The retaining store computes nothing. |
| Arena extents merged only with the previous extent, which overstated span counts | Medium | Extents merge with both neighbors. |
| Warm samples compare recycled allocator memory with fresh mappings, and cold runs had no summary | Medium | Cold runs are summarized and reported beside the warm samples. The asymmetry remains and is stated in [Sampling](#sampling) and [Limits](#limits). |
| The arena's kept empty arena was freed outside every timed phase | Low | Store teardown is a timed phase. |
| Only the default reclamation mode was conformance-checked. Neighbors under advice were not verified. The host-page-group property passed from the page size alone. | Medium | Five reclamation variants replay the traces. A sixth negative control and a store self-check cover advice on a shared host page. Reclamation runs keep and check a neighbor per host page. The property result comes from the mixed-page replays. |
| The failed-commit snapshot missed staged slots and host protection. A commit with nothing to inject could pass. `std::bad_alloc` paths were unexercised. | Low | The snapshot includes claimed storage and host-accessible bytes. A run with nothing to inject fails. Bookkeeping allocation failure remains **not run**. |
| Ending a borrow forgot the pin before a decommit that could throw | Low | Storage is retired first. |
| A chase was normalized per step, not per load | Low | A chase counts its loads. |

The fixes were not reviewed by a second reviewer. The reruns in the [verification record](#verification-record) cover them.

## Follow-up corrections

A review of this report at [`523fe3b8b8dedb3d011d7c7bc979ad6402d0b5a9`](https://github.com/RecastIR/forge/commit/523fe3b8b8dedb3d011d7c7bc979ad6402d0b5a9) raised three findings. This section records how each was resolved. **Every timing, resource and reclamation result above still belongs to the measured revision `e5f94ac`.** None was rerun on the measurement host, and none describes the corrected harness.

| Finding | Resolution |
| --- | --- |
| The report said that a contiguous range needs concurrency coordination only at release and recommit, not at every decommit. That conflated backing lifetime with access authority. | Corrected in the [candidate comparison](#candidate-designs), [Question 6](#question-6-which-operations-and-lifetime-guarantees-become-the-foundation), the [recommendation](#recommendation) and D-P5. A contiguous range reduces how often storage is physically reclaimed. Protection narrowing, decommit and release still revoke access authority under every candidate. The [memory specification](../guest-memory-architecture.md#requirements-for-future-concurrent-execution) now states both obligations per operation. No concurrency protocol is introduced, and single managed execution is unchanged. |
| `RangeStore::refill()` is `noexcept` but allocated, so the commit's claim that nothing after acquisition can fail was false | Corrected in the harness, with new evidence. See below. |
| D-P5 read as one backing object per guest allocation for every allocation | D-P5 is now the initial policy for ordinary private anonymous allocations. Allocations, backing objects and backing views keep their separate roles, and other allocation classes may relate to backing objects differently under their own qualified contracts. D-P6 and D-P7 are unchanged in substance. All three remain proposed. |

### Range-store commit path

The commit of a range store has these steps. A step that can fail must come before every step that cannot be undone.

| Step | Kind | Fallible | Phase after the correction |
| --- | --- | --- | --- |
| Reserve room in the backed, stale and advised run tables | Bookkeeping allocation | Yes | Preparation |
| List the host pages that serve nothing (managed kind only) | Bookkeeping allocation | Yes | Preparation |
| Enable host access to those pages (managed kind only) | Host protection change | Yes, and it takes back its own grants | Acquisition |
| Announce reuse of advised host pages (`madv-free-reusable` only) | Host advice | No | Publication |
| Clear pages that held contents | Explicit content initialization | No | Publication |
| Erase advised and stale records, record the run as backed | Backing-state change within reserved capacity | No | Publication |
| `GuestSpace` assigns the page state | Logical page-state publication within reserved capacity | No | After the store commit |

**Defect.** At `523fe3b`, `refill()` built two `std::vector` results with `PageRuns::present()` for every run. For the managed kind that allocation came after host access had been widened. For every kind, the allocation for a later run came after earlier runs had been cleared and recorded as backed. Because `refill()` is `noexcept`, an allocation failure there called `std::terminate`. Removing `noexcept` would only have exchanged that for a partial commit.

**Correction.** `PageRuns::forEachPresent()` visits the same merged pieces without allocating, and `present()` is now built on it, so there is one traversal. `refill()` uses it, and `commit()` is written as preparation, acquisition and publication. `noexcept` stays, and no exception is caught after a change.

**Adjacent paths inspected.** `decommit()` reserves all capacity before it changes anything, and the idle host pages it lists stay within the capacity it reserved, at most one entry per run. `release()`, `dispose()` and the rollback inside `enable()` do not allocate. `reserve()` acquires the range before it adds the unit, and a failure to add returns the range before rethrowing. The chunk and arena stores reserve before they change anything. The same failure pattern was found nowhere else.

### Qualification

`allocation_failure.cpp` replaces the global allocation functions in the harness. Verification can make every throwing allocation after a chosen number of successes throw `std::bad_alloc`, until it stops the injection, just as `Host::failAfter` does for native steps. Without an injection, an allocation costs one extra comparison.

A new transaction exercises the corrected path. Pages 0 to 63 of a 128-page reservation are committed and marked at both ends of every page. Four disjoint holes are decommitted: pages 9–10 and 21–22 share host pages with committed neighbors on a 16 KiB host, and pages 16–19 and 40–47 cover whole host pages. Pages 56–63 become read-only. One commit over pages 8 to 51 then recommits all four holes.

| Property | What it checks | Candidates |
| --- | --- | --- |
| `failed-recommit` | Host failure at the first, middle and last fallible step of the recommit | Every candidate whose recommit acquires anything. The others report **not constructible**. |
| `allocation-failure-reserve` | Allocation failure at every allocation of a reservation, including the one after a range is mapped | All |
| `allocation-failure-commit` | The same for the existing commit over three disjoint unbacked runs | All |
| `allocation-failure-recommit` | The same for the recommit above | All |
| `allocation-failure-decommit` | The same for a decommit of pages 8 to 51, which retires five disjoint runs around the holes | All |

Each injected run must report a host failure, leave the guest state, the store's accounting, live acquisitions and host access unchanged, match the reference model, and then succeed when retried. Comparison against the reference covers zero-filled recommitted pages and the bytes and permissions of every neighbor. Every subject is then torn down and must leave no native acquisition behind.

**Regression evidence.** With the new properties and the original `range_store.cpp`, verification ended in `std::terminate` from `std::bad_alloc` in the first range candidate's `allocation-failure-recommit` run. The existing `allocation-failure-commit` run passed there, because only a recommit of retained pages makes `refill()` look up stale and advised runs.

### Follow-up verification

No macOS host was available. The checks below ran on Linux x86-64 with a stand-in for `host_memory.cpp` kept outside the repository. The stand-in uses the same calls where Linux has them and maps `MADV_FREE_REUSABLE` to `MADV_FREE`. With `SHIM_HOST_PAGE=16384`, it reports a 16 KiB host page and aligns each mapping to it, so the mixed-page logic and the advice control run as they do on Apple Silicon. Resource statistics are unavailable there, and Darwin host behavior is not exercised.

| Check | Result |
| --- | --- |
| `--verify`, GCC 13.3 with ASan and UBSan, emulated 16 KiB host page | Passed: 571 comparisons, 68 properties passed, 8 not constructible, 6 of 6 controls detected, no sanitizer report |
| The same with the native 4 KiB host page | 571 comparisons and 68 properties passed. `host-page-group` is not constructible and the `advice-on-shared-host-page` control is undetected, as at the starting revision, because no host page holds two guest pages. |
| `--verify`, Clang 18 with `-O1` and the project's warning flags, emulated 16 KiB host page | No warnings. All new properties passed. `whole-calloc` failed the three untouched 8 GiB reservations and `sparse-reservation`, because this machine cannot allocate 8 GiB. The starting revision fails the same four checks there. |
| The new properties against the original `range_store.cpp` | `std::terminate`, as described above |
| Focused timing cross-check: `dense-16m`, `recommit-single` and `recommit-runs` for `vm-mmap`, `vm-mmap-managed`, `chunk-64k` and `arena-1m`, three processes of 15 samples each, before and after | Median recommit and retouch time per page changed by a factor of 0.91 to 1.02. The range candidates were 7 to 9% faster in `recommit-single`, and the chunk and arena controls were unchanged within the noise. This machine is not the measurement host, and these numbers are not part of the result file. |
| `cmake/style.py format-check` with clang-format 23.1.5 | Passed |
| clang-tidy 23.1.6 with `.clang-tidy` on the changed translation units | No new findings: the same 13 advisories as at the starting revision, all on unchanged functions. 23.1.5 was not available. |
| Analysis ownership manifest | Consistent, with `allocation_failure.cpp` classified as platform-sensitive |
| Hosted CI, the `sanitize` preset on macOS, `make lint` and a measurement rerun on the M2 Max | **Not run** for this follow-up |

**Measurement impact.** The correction changes measured code in two ways. `refill()` no longer builds two temporary vectors per recommitted run in the range candidates and their reclamation variants, and every candidate pays one comparison per allocation for the injection hook. The local cross-check suggests neither changes the recommendation. At this follow-up revision it remained a **hypothesis** pending native timing. The later [MEM.1b.2-V qualification](#native-darwin-qualification-mem1b2-v) records a paired comparison on a different native host, its limited precision, and the unchanged architectural disposition; the original measurement host was not rerun.

**Remaining limits.**

- Only reservation, the two commits and the decommit above are swept. Protect and release allocate nothing in the stores, and release is `noexcept`.
- Over-aligned allocation forms are not replaced. Memory the C++ runtime obtains without `operator new`, such as exception objects, is not injected.
- Real host memory exhaustion was not provoked.
- The [MEM.2a transaction contract](../guest-memory-architecture.md#commitment-accounting-and-resource-failure) requires every fallible step, bookkeeping included, to come before publication. The harness evidence does not establish that for production code.

## Native Darwin qualification (MEM.1b.2-V)

This follow-up starts from `main` at [`c132822cc94e363bc4d6167fc7e714a1b109095e`](https://github.com/RecastIR/forge/commit/c132822cc94e363bc4d6167fc7e714a1b109095e). The native capture revision is [`ce690b00501f07989d7c9b9906cfc4b5c64f7eb2`](https://github.com/RecastIR/forge/commit/ce690b00501f07989d7c9b9906cfc4b5c64f7eb2), which adds only the explicitly invoked [qualification workflow](../../.github/workflows/backing-storage-native.yml). The [capture run](https://github.com/RecastIR/forge/actions/runs/47834031218) builds the excluded `backing_storage_bench` target directly; ordinary CTest results are not used as its verification evidence.

**Source audit.** The `tests/benchmarks/backing_storage` tree is `a6e54a8913e5af79145c3d0bb5f5640d8057a1eb` at both the corrected PR #50 head `7dd18fdf20b5f48bc239e79924839e5be0726bf2` and the native capture revision. The shared `tests/benchmarks/research` helpers and both Go orchestration directories are also unchanged. The root sanitizer configuration and the research target definition are unchanged. Later production changes, including the new address-space source in MEM.2a.1, are outside the harness's exercised scope; the harness links the runtime for its public guest-page definition.

The original `e5f94ac` dataset remains unchanged. This capture uses a separate native host and pairs the original measured revision with the corrected harness on the same host using the same compiler and build options. It does not rerun the original M2 Max host or replace its historical measurements.

**Result, December 7, 2026: native verification complete.** Corrected Release and Debug with ASan/UBSan both passed on the actual Darwin host layer. The focused timing comparison completed with limited precision. No correctness contradiction or reliably attributable material regression warrants changing the accepted initial backing strategy. These results do not establish that performance is identical or quantify the traversal correction's speedup.

### Native host and build configuration

| Item | Observed value |
| --- | --- |
| Host | GitHub-hosted `macos-26`, native ARM64 execution in `VirtualMac2,1`; Apple M1 (Virtual), 3 vCPUs, 7 GiB RAM |
| OS and image | macOS 26.7.2 (25G332); image `20261130.0538.1` |
| Pages | Actual `sysconf(_SC_PAGESIZE)` and `hw.pagesize`: 16,384 bytes; guest page: 4,096 bytes |
| Apple toolchain | Xcode 26.6 (17F113), SDK 26.5 (25F70), Apple Clang 21.0.0 (`clang-2100.1.1.101`), linker 1267 |
| CMake | 4.5.1, Unix Makefiles |
| Release | Supported standalone runtime-only configuration, `Release`, `-O3 -DNDEBUG`, sanitizers and LTO off |
| Sanitize | Supported standalone runtime-only configuration, `Debug`, `-g`, ASan and UBSan; every one of the 14 harness translation units has `-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer`; the executable links with both sanitizers |
| Scheduling | Every timing process reports `user-interactive` QoS. No CPU pinning, thermal observation or frequency control. |
| Load observations | Before builds: 1/5/15-minute averages 100.35/50.61/20.70. After timing: 2.65/9.90/12.76. The first observation preceded an eight-minute sanitizer verification and is **not** the load during timing. No immediate pre-timing load sample was recorded. |

The runtime-only build is an existing supported configuration. It is deliberately separate from the Conan-managed `release` and `sanitize` preset directories; those presets cannot be combined with `FORGE_RUNTIME_ONLY=ON`. The sanitizer option and flags are the same root-CMake mechanism. This is not a claim that `make sanitize` or the full production CTest suite ran in the qualification job.

The following shell commands reproduce the argument lists recorded by the workflow when run from its checkout root:

```sh
export DEVELOPER_DIR=/Applications/Xcode_26.6.app/Contents/Developer
cmake -S "$PWD" -B "$PWD/build/tmp/backing-storage-corrected-release" \
  -G "Unix Makefiles" -DFORGE_RUNTIME_ONLY=ON -DCMAKE_BUILD_TYPE=Release \
  -DFORGE_ENABLE_SANITIZERS=OFF -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
cmake --build "$PWD/build/tmp/backing-storage-corrected-release" \
  --target backing_storage_bench --parallel 3 --verbose
"$PWD/build/tmp/backing-storage-corrected-release/tests/backing_storage_bench" --verify

cmake -S "$PWD" -B "$PWD/build/tmp/backing-storage-corrected-sanitize" \
  -G "Unix Makefiles" -DFORGE_RUNTIME_ONLY=ON -DCMAKE_BUILD_TYPE=Debug \
  -DFORGE_ENABLE_SANITIZERS=ON -DCMAKE_INTERPROCEDURAL_OPTIMIZATION=OFF \
  -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
cmake --build "$PWD/build/tmp/backing-storage-corrected-sanitize" \
  --target backing_storage_bench --parallel 3 --verbose
ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=print_stacktrace=1:halt_on_error=1 \
  "$PWD/build/tmp/backing-storage-corrected-sanitize/tests/backing_storage_bench" --verify
```

The existing host preflight, `python3 -B cmake/ci_host.py record`, selected and checked this toolchain before building. `sw_vers`, `uname -a`, `sysctl`, `xcodebuild -version`, `xcrun`, `cmake --version`, `file`, `lipo -archs` and `otool -L` observations are retained. Each binary reports `arm64`. The original control was checked out at exact revision `e5f94ac` beneath `build/tmp/backing-storage-original`, built separately with the same Release options into `build/tmp/backing-storage-original-release`, and passed its own existing `--verify` suite before timing.

### Native conformance results

All commands below exited zero. The raw counts distinguish executed passes from the existing exclusions.

| Configuration | Comparisons passed | Properties passed | Not run | Not constructible | Negative controls |
| --- | ---: | ---: | --- | ---: | ---: |
| Corrected Release | 568 | 67 | 3 comparisons and 1 property | 8 properties | 6/6 detected |
| Corrected Debug, ASan + UBSan | 571 | 68 | None | 8 properties | 6/6 detected |
| Original Release control, `e5f94ac` | 568 | 27 | 3 comparisons and 1 property | 3 properties | 6/6 detected |

- Both corrected runs passed **39/39 mixed-page trace runs**, using four independent 4 KiB guest pages per actual 16 KiB host page.
- All **32 bookkeeping allocation-failure properties** passed in both configurations: four operations across all eight ordinary candidates. Host-step commit and four-hole recommit failure injection also passed wherever a fallible native acquisition exists. The eight nonconstructible properties are three `failed-commit` and five `failed-recommit` combinations with no native acquisition to fail.
- Sparse commitment, partial decommit, multi-run recommit, explicit zeroing, neighboring bytes and permissions, rollback, backing retirement and clean reuse were exercised by the complete existing suite. Five advice variants also passed their conformance traces.
- The Release exclusions are the eager `whole-vector` candidate's untouched 8 GiB reservation comparisons and sparse-reservation property. ASan uses the harness's existing 256 MiB reservation limit, so those checks execute there. The size difference is preserved, not counted as equal coverage.
- **Sanitizer findings: none.** Both corrected verification stderr files and all timing stderr files are empty. ASan/UBSan instrumented and exercised the harness. LeakSanitizer remains disabled because it is unavailable for this Darwin configuration; native acquisition balance is a bounded cleanup check, not a general C++ heap-leak proof.
- The original control's configure emitted two existing CMake developer warnings because its source-local `build` path did not yet exist. Configuration and compilation succeeded; no warning was suppressed and no harness defect was exposed.

### Focused timing confirmation

Only `dense-16m`, `recommit-single` and `recommit-runs` were timed. All eight existing candidates were retained: the four `RangeStore` kinds use the corrected traversal, and the chunk/arena candidates provide controls for the global allocation hook and execution conditions. No resource-observation or reclamation timing matrix was run.

There were **240 independent timing processes**: 3 cases × 8 candidates × 5 rounds × 2 revisions. Each process performed one separately retained cold run and nine samples on fresh stores. Candidate order rotated by round and reversed on odd rounds; case order reversed on odd rounds; original/corrected order alternated within each pair. Cooldown was 0.1 seconds, compared with one second in the historical full experiment. Both source trees were clean and were compiled with the same host compiler and options. The timing window was 14:00:26–14:01:21 UTC on December 7.

Each process executed the existing interface below. The complete ordered argument lists, start times, exit codes and stdout are retained in the new evidence file.

```sh
"$PWD/build/tmp/backing-storage-corrected-release/tests/backing_storage_bench" \
  --time dense-16m --candidate vm-mmap --process 0 --samples 9
"$PWD/build/tmp/backing-storage-original-release/tests/backing_storage_bench" \
  --time dense-16m --candidate vm-mmap --process 0 --samples 9
```

The table reports the pooled median of **recommit plus retouch, in ns per 4 KiB guest page**. The phases are added within each actual sample before division by the page count: 4,096 for `dense-16m`, 256 for either fragmented case. Cold runs are excluded from these medians and retained separately. Quantiles use the existing research helper's linear interpolation. All samples, separate phases, p10/p90 values, process medians, paired ratios and cold observations remain available in the [new evidence](backing-storage-native-qualification.json).

| Candidate | `dense-16m` original → corrected | `recommit-single` original → corrected | `recommit-runs` original → corrected |
| --- | ---: | ---: | ---: |
| `chunk-4k` | 241.45 → 242.68 | 754.88 → 726.73 | 560.39 → 450.52 |
| `chunk-host` | 180.83 → 176.50 | 436.85 → 422.69 | 480.31 → 193.52 |
| `chunk-64k` | 169.41 → 191.99 | 423.18 → 402.83 | 192.22 → 155.28 |
| `arena-1m` | 69.98 → 67.87 | 1423.02 → 690.59 | 292.80 → 114.75 |
| `vm-mmap` | 56.69 → 52.40 | 847.50 → 819.18 | 234.87 → 179.85 |
| `vm-mmap-managed` | 188.83 → 192.84 | 895.67 → 753.91 | 584.47 → 370.61 |
| `whole-calloc` | 51.05 → 51.81 | 1412.44 → 799.32 | 235.02 → 200.03 |
| `whole-vector` | 48.74 → 50.54 | 1385.42 → 598.14 | 239.09 → 198.24 |

**Variation and interpretation.** Across both revisions and all eight candidates, the median between-process spread `(max − min) / median` is 23.0% for dense, 87.1% for single-page recommit and 61.4% for run recommit; maxima are 56.2%, 195.8% and 156.3%, respectively. These are descriptive spreads, not confidence intervals. The intervals from repeated samples are also not confidence intervals for an architectural effect.

Large apparent gains occur in controls as well as range stores. For example, `arena-1m` single-page recommit has a pooled corrected/original ratio of 0.485, but its median paired-process ratio is 0.968. Within original `chunk-64k` single-page process 2, recommit, retouch and sweep all become markedly faster during the last three of nine samples. A source change cannot explain a speed transition inside one process. Changing VM scheduling, CPU placement, frequency or contention is a plausible explanation; the capture does not identify which mechanism caused it. Do not attribute those pooled changes to the allocation-free traversal.

For the selected retaining `vm-mmap` candidate, median paired-process ratios are 0.953, 0.962 and 0.925 for the three cases, but their p10–p90 intervals include 1. No precise speedup or performance-equivalence bound is established. In the comparatively stable dense case, corrected `vm-mmap` remains 52.40 ns/page, versus 191.99 for `chunk-64k` and 192.84 for `vm-mmap-managed`. That bounded observation preserves the dense-case ordering relevant to the recommendation.

**Architectural disposition.** Retain D-P5–D-P7 and the accepted initial backing strategy. The corrected harness passes the actual Darwin conformance and failure paths. Focused timing provides no reliably attributable material regression that warrants changing the strategy. Retained backing still grants no access authority; decommit and protection changes revoke access independently of the storage lifetime. This qualification neither reopens the architecture nor qualifies production transactions. A future numerical optimization or equivalence claim would require a more stable measurement experiment; it is not a prerequisite for closing this native verification obligation.

### Evidence, review and remaining limits

The separate [`backing-storage-native-qualification.json`](backing-storage-native-qualification.json) retains the manifest, summaries and **566 exact UTF-8 evidence files**, including the 565 hashed capture files and their hash inventory. It contains verification JSONL, every timing process's raw output, command receipts and stderr, full compile databases, link commands, CMake caches, build logs, observed host/toolchain identities and executable digests. All capture hashes and all 272 successful command receipts were checked after retrieval. The historical measurement JSON retains Git blob `f3a7eb300846d9eeb90200fae077f59c1c2a3bbc`.

Capture provenance: workflow run **47834031218**, attempt **1**, job **146680104399**, artifact **16066974346**. GitHub reported ZIP digest `sha256:27bb75b9ff877a234e7204c7ba4e4ad2f3268fcfa2cc36e5554ac56d5a1784fb`; the ZIP itself was not independently rehashed. Text evidence was retrieved from the workflow's compressed log copy of the evidence directory and checked against its per-file hashes. Hosted artifacts expire January 6, 2027; the committed text records remain available. Executable hashes identify the captured binaries, which are not committed.

Two separate AI reviewers, not human reviewers, checked the workflow, safety scope and empirical records. One independently checked verification counts, hashes, instrumentation and failure coverage. The other independently reconstructed all 240 timing command positions and all 48 original/current case-candidate combined distributions. Neither found a new harness defect or an arithmetic/ordering error. No additional benchmark run was made to seek cleaner-looking ratios.

**Memory and Resource Safety.** Stores retain sole ownership of native chunks, arenas or ranges; views borrow bytes, and `GuestSpace` owns the pins that delay retirement. The suite checks native acquisition balance after teardown, removes access before storage reuse, preserves held bytes until retirement and checks clean recommit. Preparation and failed acquisition precede publication, and the four selected transaction sweeps verify rollback and successful retry. No production owner, borrower or access path changed.

Remaining bounds are the existing single-managed-execution research profile, no deliberate real host exhaustion, no over-aligned or exception-runtime allocation injection, and no production transaction qualification. Advice variants receive conformance traces, not the ordinary candidates' allocation-failure property loop. The existing borrow trace uses one held borrow per backing; concurrent borrowers and allocation failure inside borrow/end-borrow are not separately qualified. The original M2 Max was not rerun, and fragmented-case performance attribution remains inconclusive. None of these is a newly discovered blocker for MEM.2a or MEM.2b.

## Memory and Resource Safety

The harness owns and frees native memory, so this section covers its own lifetimes. No production lifetime or access guarantee changes.

| Area | Owner and borrowers | Finding | Evidence and limits |
| --- | --- | --- | --- |
| Native storage of every candidate | The store owns each chunk, arena or range and takes it only through the `Host` shim. `GuestSpace` refers to it by backing identity. A view borrows native bytes. | Every acquisition has one release: at decommit for a chunk or an empty arena, at release for a range, and in the store's destructor for anything left. The shim counts both sides. | Every replay requires that no acquisition outlives the store. Timing does the same after every run. Under ASan a double free or a use after free would be reported. |
| Borrows across decommit and release | `GuestSpace` owns the pin for each open borrow. The store keeps the storage. | Guest access ends at decommit or release. Storage that a borrow still covers is retired only when the last borrow ends, and retirement happens before the pin is forgotten, so a store that fails leaves the borrow open. | `borrow-retirement` at three bases reads through a held view after the guest page is gone, then ends the borrow. Under ASan, storage that is retired is poisoned, so a read through a view that should be dead is reported. |
| Staged commit | The store owns staged storage until `publish`. `abandon` returns it. | A commit publishes logical state only after every acquisition succeeded. A failure returns the staged storage and changes no logical state. | Failure injection at the first, middle and last acquisition for every candidate whose commit acquires anything. Bookkeeping `std::bad_alloc` paths were **not run** at the measured revision. The [follow-up](#follow-up-corrections) found and fixed an allocation after the start of a `RangeStore` recommit and injects every allocation of four transactions. |
| Bookkeeping allocation inside transactions (follow-up) | Each store and `GuestSpace` own their run tables and unit tables. `allocation_failure.cpp` owns only its injection counters, and every block it hands out is freed by the matching replaced `operator delete` with `free`. | At `523fe3b`, `RangeStore::refill()` allocated after a commit had begun to change host access and earlier runs, under `noexcept`. It now traverses runs without allocating, and every allocation of a range-store commit precedes its first change. | `allocation-failure-*` and `failed-recommit` first ran on the Linux stand-in. [MEM.1b.2-V](#native-darwin-qualification-mem1b2-v) subsequently passes them on native Darwin in Release and the supported runtime-only Debug ASan/UBSan configuration. The original code terminates under the new properties. The full managed `sanitize` preset was not run in this qualification. |
| Views and identities | A view holds a native pointer, an extent, the allocation identity, the backing identity and the revision. | A view is used only after it validates. Identities are never reused, and every change of authority raises the revision. | `allocation-replacement`, `backing-reuse` and the `recycled-identity` control. |
| Guest pages that share a host page | `RangeStore` owns the mapping and the record of which guest pages are backed. | Host protection and host advice apply only to a host page with no committed guest page. Zero on recommit comes from an explicit clear of the 4 KiB guest page, never from the host. | `mixed-page-group` on all candidates and reclamation variants, the `advice-on-shared-host-page` control, and the kept-neighbor check in every `interior` reclamation run. |
| Bounds and arithmetic | Callers pass guest addresses and sizes. `GuestSpace` validates them. | A request must be page-aligned, nonempty, inside the 47-bit guest range and inside one allocation. Offsets are computed after validation. | `rejected-requests` at three bases: unaligned, empty, overlapping, cross-allocation and out-of-range requests. UBSan reported nothing. |
| Instrumented and exercised at the original measured revision `e5f94ac` | `sanitize` preset: every harness translation unit with ASan and UBSan | `--verify` ran in full, with the untouched reservation at 256 MiB instead of 8 GiB. 9 timing cases and their observations ran for every candidate that runs them, and all 8 reclamation runs. | No ASan or UBSan report in 571 comparisons, 6 controls and 150 measurement runs. The other 8 timing cases reuse the same stores with other parameters and were not run under sanitizers. LeakSanitizer is unavailable on macOS arm64, so `ASAN_OPTIONS=detect_leaks=0`, and the shim's acquisition balance stands in for it. Timing used the uninstrumented Release build. This row is historical; MEM.1b.2-V's instrumentation and exercised scope are recorded separately above. |

## Source ledger

- **Production state audited:**
  - [`process.cpp`](../../runtime/src/core/process.cpp) (`ProcessImage::bindRegions`);
  - [`instance.h`](../../runtime/src/core/instance.h) (`HeapBlock`, `Reservation`);
  - [`heap.cpp`](../../runtime/src/core/heap.cpp);
  - [`page_protection.cpp`](../../runtime/src/core/page_protection.cpp);
  - [`runtime.h`](../../runtime/include/forge/runtime.h) (`forge_rt_image_region`).
- **Harness:** [`tests/benchmarks/backing_storage`](../../tests/benchmarks/backing_storage/README.md), [`tests/benchmarks/research`](../../tests/benchmarks/research/), [`tests/CMakeLists.txt`](../../tests/CMakeLists.txt), [`cmake/analysis-owners.json`](../../cmake/analysis-owners.json).
- **Orchestration:** [`tools/backing-storage`](../../tools/backing-storage/README.md), [`tools/internal/research`](../../tools/internal/research/).
- **Results:** original [`backing-storage-measurements.json`](backing-storage-measurements.json); separate native follow-up [`backing-storage-native-qualification.json`](backing-storage-native-qualification.json).
- **Contracts:** [guest memory architecture](../guest-memory-architecture.md), [guest memory investigation](guest-memory-investigation.md), [MEM.1b.1 measurements](region-cache-measurements.md).
- **Host interfaces:** `mmap(2)`, `munmap(2)`, `mprotect(2)`, `madvise(2)` and `mincore(2)` manual pages of the measured macOS, and `task_info` with `TASK_VM_INFO` from the SDK's `mach/task_info.h`.
