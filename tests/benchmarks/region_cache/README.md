# Region-cache research harness (MEM.1b.1)

This harness compares Forge's production managed scalar resolver, `forge_rt_resolve_process_scalar`, with bounded research candidates under single managed execution:

- native loads and stores;
- a sorted-region lookup ladder;
- a last-run cache;
- fully associative region caches of 4, 8 and 16 entries.

It is informational. `region_cache_bench` (timing) and `region_cache_stats` (counters) are `EXCLUDE_FROM_ALL`, and neither is registered with CTest.

| File | Responsibility |
| --- | --- |
| `address_space.*` | Research mapping table with space identity and a mapping revision |
| `candidates.*` | Sorted ladder, region cache, hit checks and miss paths |
| `oracle.*` | Independent byte-array reference with linear lookup |
| `traces.*` | Deterministic correctness traces and rebasing |
| `production.*` | Managed v6 process, CRT heap and `VirtualProtect` adapter for the production resolver |
| `verify.cpp` | Equivalence, production, rebasing, negative-control and counter checks |
| `loops.h`, `timing.*` | Timed workloads and case catalog |
| `fast_paths.cpp` | Code-size probes |

The JSON-lines writer and the seeded generator are shared with the other research harnesses in [`tests/benchmarks/research`](../research/).

The candidates share one declared semantic profile. The [MEM.1b.1 report](../../../docs/research/region-cache-measurements.md) defines it, records how to reproduce every result and states its limits. The [orchestrator](../../../tools/region-cache/README.md) builds, verifies and times the harness.
