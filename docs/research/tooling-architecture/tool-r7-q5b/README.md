# TOOL.R7-Q5b · Can the next operation still finish?

**Ready for independent offline review. Host admission stays blocked.**
A two-millisecond wait consumes the original one-millisecond margin and
stops the mandatory Dev console build before launch. An intact synthetic
sequence reaches publication and confirmed settlement. A separate upper
stress case misses three suite watchdogs even though the jobs have time
left. No host service time or scheduling change follows from this result.

[Accounting freeze](contract.md) · [Decisions and holds](handoff.md) ·
[Evidence guide](readback.md) · [Reproduce](replay.md) ·
[Full verdict](evidence/verdict.json) · [Account ledger](evidence/ledger.jsonl.gz)

## First limiting decision

The parent [caller](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/tests/integration/test_executable.py)
requires `dev/native_console#1580` after #1579. The lift in
`test_virtual_query_relocation_footprint` has 30 s. #1581 uses its
new executable under a 10 s window. Each operation retains 0.250 s for
drain and 0.750 s for settlement. Assertions, teardown and publication
reserve another 0.250, 0.250 and 0.500 s. The suite needs **43 s**.
The build and first use share the permit through retirement.

The synthetic wall starts at zero. The job starts at 1 s. Preparation,
build, an external fixture shared with stack, the external queue and a
scheduling gap put the original launcher at 100 s. The first message
arrives at 100.001 s. Handoff at 230 s cannot move the 280 s expiry.
The Q4a prefix at enqueue has 35 ticks remaining under the proposed
2 s per tick lower bound. The same clock bridge and absolute deadlines
apply at all three checks.

| Account | Expiry in s | Window plus residual in s | Slack at 236.999 s | Slack at 237.001 s |
| --- | ---: | ---: | ---: | ---: |
| Permit | 306.999 | 42 | 28.000 | 27.998 |
| Suite | 280 | 43 | +0.001 | **−0.001** |
| Dev job | 3,301 | 149 | 2,915.001 | 2,914.999 |
| Allocation sensitivity | 4,000 | 152 | 3,611.001 | 3,610.999 |

The job adds 1 s driver cleanup, 100 s mandatory suffix, 2 s transfer,
2 s independent readback and 1 s finalization. The wall adds 3 s custody.
These are proposed disjoint reserves. The [calculation](dispatch_test.go)
refuses at grant, cancels the pending request and records zero launches
for this pair. The held original execution evidence stays unchanged.

In the dishonest copy the producer moves its launcher to 230 s, derives
410 s expiry, reports 129.999 s of suite slack and reseals the entire
successful path. The [independent reader](admission.py) verifies the seals
and internal consistency, then derives the original refusal from the
unchanged input. See `dispatch.rejected.reset-suite` in the verdict.
Moving the same wait after grant instead first blocks immediately before
start. Neither fragment alone explains the overrun.

## Planning results

The [frozen placement](waves.json) uses three build workers, 3/2/1 CTest
slots, serial Xcode checks and the original four differential partitions
per configuration. Each synthetic service is 8 ms or 130 ms with 2 ms
drain. The explicit phase costs, logical rows and expected timeout remain
separate. The first four numeric columns below are modeled job elapsed
seconds. The wall column covers the complete allocation. Worker seconds
include concurrent demand. Wait is the largest embedded permit wait.

| Profile and scenario | Dev | Sanitize | Presets | Linux quality | Wall | Worker | Wait |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Parent nominal free | 120.205 | 119.815 | 128.670 | 21.001 | 196.151 | 1,041.192 | 0 |
| Parent nominal FIFO | 123.754 | 122.851 | 128.670 | 21.001 | 199.700 | 1,041.192 | 0.040 |
| Parent upper free | 671.523 | 816.557 | 301.178 | 21.001 | 860.899 | 3,366.512 | 0 |
| Parent upper FIFO | 718.292 | 860.524 | 301.178 | 21.001 | 904.866 | 3,366.512 | 0.528 |
| Jump nominal free | 115.126 | 120.739 | 128.673 | 21.001 | 191.072 | 990.658 | 0 |
| Jump nominal FIFO | 118.675 | 123.775 | 128.673 | 21.001 | 194.621 | 990.658 | 0.040 |
| Jump upper free | 677.058 | 828.095 | 301.181 | 21.001 | 872.437 | 3,336.230 | 0 |
| Jump upper FIFO | 723.827 | 872.062 | 301.181 | 21.001 | 916.404 | 3,336.230 | 0.528 |

Dev, Sanitize and presets/quality keep 3,300, 3,900 and 2,400 s. The
distinct Linux quality job keeps 2,100 s. Only the hypothetical wall has
4,000 s. The largest pre-start waits are 745.165 s and 756.702 s in
the two upper FIFO scenarios. They are charged to jobs. Parent upper
FIFO leaves 2,581.708 s Dev job margin and 3,095.134 s wall margin.
Jump leaves 2,576.173 s and 3,083.596 s respectively. These margins
cannot offset an inner miss.

| FIFO account in seconds | Nominal | Upper | Hard / target | Upper decision |
| --- | ---: | ---: | --- | --- |
| Dev console | 15.077 | 196.056 | 180 / 144 | Block by 16.056 |
| Dev stack | 15.680 | 204.244 | 180 / none | Block by 24.244 |
| Dev image | 17.016 | 222.740 | 180 / none | Block by 42.740 |
| Dev and Release executable, each | 8.325 | 103.241 | 180 / 144 | Fits this model |
| Sanitize executable | 10.744 | 139.735 | 180 / 144 | Fits this model |
| Sanitize console | 12.442 | 159.391 | 300 / 240 | Fits this model |
| Dev and Sanitize ordinary body, each | 6.630 | 82.636 | 95 / 75 | Review |
| Managed body, each | 2.995 | 37.277 | 65 / 50 | Fits this model |
| Combined bodies, each | 9.625 | 119.913 | 160 / 125 | Fits this model |
| Release ordinary body | 6.630 | 82.636 | 95 / 45 | Review |
| Dev lift sum | 6.252 | 71.034 | 75 + 55 + 50 / none | Fits within 180 |
| Dev jump, parent | 0.132 | 0.254 | 180 / none | Partial coverage |
| Dev jump, successor | 1.047 | 11.783 | 180 / none | Partial coverage |
| Dev indirect | 0.060 | 0.182 | 180 / none | Partial coverage |

Rows without a profile label are common to both subjects. The upper
ordinary outer suites also miss their targets. The full ledger keeps
every selected row, each partition, both process sums and both Xcode
stages. It separates missing limits from unassigned targets.

Each FIFO model binds 2,232 explicit publication-to-first-use intervals.
In the upper Dev group, 765 intervals require **203.029 s by 180 s**.
The necessary test already fails by 23.029 s at entry. At 222.339 s,
0.264 s is still due. All 1,426 checked entry and later windows for
that group miss. Without serialization the same three modeled suites
take 115.424, 158.874 and 175.971 s. Real placement, dispersion and
unpriced costs remain unknown. CTest remains the sole scheduler.

## Review pins and result identity

| Role | Revision | Tree |
| --- | --- | --- |
| Candidate after #138 | `9fb031674779890494dae945bd7795f350d3ace8` | `6f5947d5e54182798347c6d4db8250cacdf8ce27` |
| Read-only Q5a.2 | `c3960bd1f9c29f973c7cf1eaadbd1dbe57ec7e4e` | `460220a612a37e35982df7c52faab25d23d1d911` |
| Q5b freeze | `03046439a0b041c718ba04105a21599c006f083f` | `2f9ce41716cf956a710ece95f019b064672177b6` |
| Measured implementation | `6871501520dfcee4221c87e48367cde3d2e226ad` | `36a3736f439c20e2d64a15d3a17ca40d4a636879` |

The [comparison](evidence/comparison.json) matches all deterministic bytes
across two independent productions and a fresh relocated read. The
1,765-line expanded ledger has SHA-256
`f7f3af5125d2a286458f8304d6de814b220fb2a315eaa3d90e74f40797031dd9`.
The verdict including LF has SHA-256
`abd380468e1491bba78fe2ce8a3c6d992542f0dcbf02f1b1242f8732fb58728f`.
[File digests](evidence/SHA256SUMS) cover variable measurements separately.
This is author self-review and independent code-path verification.
Independent acceptance remains outstanding.
