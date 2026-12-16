# TOOL.R7-Q5b.3 · Can the next operation still finish?

**Ready for independent offline re-review. Host admission stays blocked.**
The producer and reader now bind a probe by the same rule: only the
unaltered frozen event. The producer no longer names any control. Seven
private claim changes on two held cases each fail with their frozen
diagnostic. Dispatch, stimuli, history, graphs and the ledger match the
Q5b.2 bytes. [Claim rules](claims.md) · [Frozen controls](claims.json)

All 34 enqueues across 46 named cases have verified roles. The two
#260 requests are queue-only probes. The #1473 waiter belongs to a
started image driver. The reader rejected a resealed copy that hid its
100 ms cleanup despite an unchanged aggregate settlement time.
[Ownership rules](ownership.md) · [Frozen bindings](ownership.json)

At 266.999 s the command watchdog closes dispatch and cancels the image
waiter. The active child retires at 267.099 s. The enclosing driver
finishes its separate cleanup at 267.199 s. The command stays failed.
[Before and after](handoff.md) · [Amendment](amendment.md) ·
[Machine-readable controls and omissions](amendment.json)

All 37 original decisions survive. The 27 missing driver records now
resolve to 26 observed cleanups and one open obligation. The verifier
still rejects all 11 Q5b.1 resealed controls. Both full graphs, the
planning ledger entries and historical outputs match the reviewed bytes.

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
| Original implementation | `6871501520dfcee4221c87e48367cde3d2e226ad` | `36a3736f439c20e2d64a15d3a17ca40d4a636879` |
| Reviewed publication | `67992e1bc7dfe146bea7d250a66bdbc04f9c04f3` | `33cac901d1e77a034c846de741384252e6387c3f` |
| Q5b.1 amendment | `8dd8858c40e13d6fe9aedba5f70aad861b0d7ee3` | `fe81e9cc176630714757b8aa2fa0305a4552f8c5` |
| Q5b.1 measured correction | `822a1aed6df9eec5ce9de18fd34771eb8f856186` | `08e58bd03a159051e338cff463f60f96f5932fe3` |
| Q5b.1 reviewed publication | `9fb1bb23c959d00b1151b5df825681305fefed77` | `32260e32df77a39e5b32b3cb646f7121ade5dae1` |
| Q5b.2 ownership freeze | `ada75459b9bb0b07406d4dec1719f4125872cc4c` | `42ce351685f728d830fd4f24d5213447075c3cfb` |
| Q5b.2 measured correction | `80438d6af73bd9500a24e55a97dd9ab49f727655` | `17b3d9fc4431a60f260b4590da7e22a8b669a1fa` |
| Q5b.2 reviewed publication | `681bd809ee6048da326e1324682d939d230c3aeb` | `ba79d63c8e3e0421e5c7ef322984d657bad8f972` |
| Q5b.3 claims freeze | `196b9016b39436b07191eb08e452e1999edae547` | `db8b7a5849ed23a237978a9b7a0366964caef761` |
| Q5b.3 measured correction | `e5a72aeada8bb83236acb70b65681739ba48e502` | `ccc1610112cc47fa8f2f883bd1787609f005b828` |

The [comparison](evidence/comparison.json) matches all deterministic bytes
across two independent productions and a fresh relocated read. The
1,765-line expanded ledger has SHA-256
`273a073f42571a73969857e89d55184442b98bb21654b3dc1aab257b72357bd0`,
unchanged from Q5b.2. The verdict including LF has SHA-256
`da3dfba4b4592f5cd50ce935498c934c413f046d39b854b9d0adf2512b146ce2`.
[File digests](evidence/SHA256SUMS) cover variable measurements separately.
The manifest has SHA-256
`c27778bb0e84e4c2ddac08c8b012e449c994315d0c8d46d3ab6db51e49f0057e`.
This is author self-review and independent code-path verification.
Independent acceptance remains outstanding.
