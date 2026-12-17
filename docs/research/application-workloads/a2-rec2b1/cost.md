# Local recovery cost

[measure.py](measure.py) linked [one driver](measure.cpp) against the
unmodified integrated and candidate Dev archives. Normalized compile and
link recipes matched. macOS ARM64, Apple M2 Max, Apple clang 21, LLVM
23.1.5, Debug build. Each side ran in a fresh process. The profiling
phase surrounds group construction and its failure unwinding. Parsing,
base validation, emission and application execution are outside the timer.
Each pair alternated order after one discarded warm-up per side. The 264
processes covered six inputs, two bases and ten measured pairs per base.
See [raw samples, CPU, ranges and binary hashes](cost.json). This is local
Dev performance on specific inputs. There is no optimized compiler
throughput or hosted performance claim.

The two values in each cell correspond to `0x140000000` and `0x143210000`.
Times are medians in microseconds. Differences are medians of individual
paired differences. Memory is process lifetime high-water RSS measured at
phase end. It includes the loaded program and input.

| Input | Integrated µs | Candidate µs | Paired Δ µs | Paired Δ RSS KiB |
| --- | ---: | ---: | ---: | ---: |
| Direct | 236 / 225 | 246 / 236 | +13 / +6 | +64 / +64 |
| Saved | 314 / 323 | 279 / 280 | −26 / −50 | 0 / 0 |
| Repeated comparison | 361 / 375 | 509 / 513 | +164 / +122 | 0 / 0 |
| Exhausted | 743 / 719 | 1,153 / 1,130 | +400 / +411 | +64 / +64 |
| Debug | 47,522 / 47,703 | 56,199 / 56,626 | +8,943 / +9,096 | +216 / +192 |
| Release | 15,821 / 15,742 | 26,843 / 26,661 | +11,016 / +10,841 | +904 / +888 |

Direct and saved differences span both signs. The original saved case
fails, so its timing also includes error handling. The repeated case now
reaches both comparisons through saves and completes revalidation. The
exhaustion control incurs a full bounded refusal instead of stopping on
the first stack reload. Release spends about 69–70% longer, exploring
twelve more register sites and 663 saved states across 13 calls before
a different refusal. These unequal workloads cannot isolate the marginal
cost of one query.

Debug shows a material 18–19% increase despite identical direct counts
and no saved walk. [A private comparison](frame_cost.py) linked the
same driver to two fresh candidate CFG objects, disabling the initial
depth tracking only in one via a source substitution. The original
source and normal products were untouched. Both gave the same Debug
failure. Across ten pairs at the preferred base, enabling tracking
added a median 8,562 µs wall and 8,558 µs CPU, with nine positive wall
deltas. A concurrent Dev run increased noise (range −12,752 to +28,885
µs). [Attribution data](frame_cost.json) implicate eager frame tracking
for most of the observed Debug cost. Keeping the incremental meet gives
a simple single-loss rule on late edges. The measured cost warrants
review before broader adoption. No watchdog or production limit changed.

## Counted work and memory

The [separate trace](proof.json) measures proof activity at both bases.
The direct column includes the inexpensive failed attempts that enter
the saved path. Counts are walks / visited positions / edges, with
rechecks included in walks. Saved states and edges are totals across
all calls and rechecks for a single run.

| Input | Direct before | Direct after | Saved walks (rechecks) | Saved states / edges | Saved failures | Largest payload + scratch, bytes |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| Direct | 2 / 2 / 2 | 2 / 2 / 2 | 0 | 0 / 0 | 0 | 0 |
| Saved | 1 / 1 / 1 | 2 / 2 / 2 | 2 (1) | 6 / 6 | 0 | 544 |
| Repeated comparison | 2 / 3 / 3 | 6 / 8 / 8 | 4 (2) | 44 / 44 | 0 | 1,072 |
| Exhausted | 1 / 1 / 1 | 1 / 1 / 1 | 1 (0) | 256 / 256 | 1 state limit | 12,544 |
| Debug | 119 / 157 / 159 | 119 / 157 / 159 | 0 | 0 / 0 | 0 | 0 |
| Release | 5 / 24 / 26 | 17 / 36 / 38 | 13 (0) | 663 / 663 | 0 | 4,864 |

Direct rechecks were 31 in Debug and one in Release on each revision.
Maximum direct walk length was nine for each image. Separate traced
controls include successful split and table joins, the lost resumed
proof and two immediate refusals. No saved walk exists on the integrated
revision. The parallel-edge refusal is measured by the unit suite.

The trace sums the actual walk object, map value payloads, allocated
vector capacity beyond inline buffers and the grounding worklist when
used. It excludes container node links, allocator metadata, transient
reallocations, direct-walk storage and compiler call frames. It measures
retained payload at the observation points, without claiming an allocator
peak. The Dev `Step` grew from 312 to 328 bytes. Discovery clears the
depth and proof order at partition. Their inline storage remains. The
ordered index, queue and dependency links die on each return or throw.

For V decoded steps and A admitted edges, the frame meet charges each
edge on initial propagation and at most once again on loss of a known
depth, with ordered-map lookup costs. Invalidation can queue O(V)
pointers. For S demands, E inspected edges and C intervening calls,
a saved query uses O(S + E) temporary space and
O((S + E) log(V + S + 1) + C × catalogue size) work for the current
fixed signatures and indexed edges. Both S and E are independently
capped at 256. Grounding visits each node and dependence at most once.
Every recheck pays again. The direct query retains its original position
limit and separate edge traversal. No persistent proof cache is used.
