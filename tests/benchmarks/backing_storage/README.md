# Backing-storage research harness (MEM.1b.2)

This harness runs one logical guest-memory model over interchangeable backing stores, so that the stores differ only in how they hold bytes:

- ordinary owned chunks of 4 KiB, one host page and 64 KiB;
- bounded 1 MiB arenas with 4 KiB slots;
- one anonymous private `mmap` per allocation, with and without host protection and `madvise`;
- whole-allocation controls (`calloc` and a zero-filled `std::vector`, production's shape today).

It is informational. `backing_storage_bench` is `EXCLUDE_FROM_ALL`, is not registered with CTest and changes no production code.

| File | Responsibility |
| --- | --- |
| `model.h` | Guest page size, access bits, statuses and outcomes shared by every part |
| `page_runs.*` | Sparse sorted page runs used for commitment, permissions and store bookkeeping |
| `guest_space.*` | Logical guest state: reservations, commitment, permissions, identities, views and borrows |
| `backing_store.h` | The candidate interface and the per-backing unit table |
| `chunk_store.*`, `arena_store.*`, `range_store.*` | The candidates |
| `candidates.*` | Candidate catalog and construction |
| `host_memory.*` | The only code that allocates, maps, protects, advises or reads host statistics; also failure injection and sanitizer poisoning |
| `allocation_failure.*` | Replaced global allocation functions that let verification fail ordinary allocations, such as bookkeeping growth, deterministically |
| `reference_model.*` | Independent per-page reference with its own byte arrays |
| `traces.*` | Scripted conformance scenarios, seeded traces and rebasing |
| `verify.*` | Lockstep comparison, properties, failure injection and negative controls |
| `workloads.*` | The measured case catalog |
| `measure.*` | Timing, resource observation and host reclamation observation |

The JSON-lines writer and the seeded generator are shared with the other research harnesses in [`tests/benchmarks/research`](../research/).

## Modes

| Invocation | Result |
| --- | --- |
| `--verify` | Conformance against the reference model. Exit status 1 on any mismatch or missed negative control. |
| `--list-cases` | Case and candidate definitions |
| `--time <case> --candidate <name> --process <k> [--samples <n>]` | One cold run and `n` further runs, each on a fresh store, reported per lifecycle phase |
| `--observe <case> --candidate <name>` | Guest, store and host resources at each checkpoint, span statistics and peaks |
| `--reclaim <mode> --scenario <full\|interior>` | What a host reclamation mode does to a decommitted mapped range, and whether recommit reads zeros |

Run one candidate per process. Allocator and VM state would otherwise carry from one candidate into the next.

Reclamation modes are `retain`, `madv-free`, `madv-free-reusable` and `madv-dontneed`.

## Conformance

`--verify` replays every scripted and seeded trace on every candidate in lockstep with the reference model. Each replay also checks native congruence, the store's accounting and that no native acquisition outlives the store. Separate properties cover a sparse reservation, injected commit, recommit and reservation failures, a mapping the host cannot satisfy and guest pages that share a host page. Allocation-failure properties fail every ordinary allocation of a reservation, a commit, a recommit of decommitted pages and a decommit in turn, and require each to change nothing. It also replays the traces on five verification-only variants of the mapped candidates, named `<candidate>+<mode>`, so each reclamation mode is checked for correctness and not only observed.

Six negative controls each plant one defect and must be detected: stale bytes after recommit, access that follows retained storage, a recycled identity, a span that ignores placement, partial publication after a failed commit, and host advice on a host page that still holds a committed guest page.

The [MEM.1b.2 report](../../../docs/research/backing-storage-measurements.md) defines the semantic profile, records how to reproduce every result and states its limits. The [orchestrator](../../../tools/backing-storage/README.md) builds, verifies and measures the harness.
