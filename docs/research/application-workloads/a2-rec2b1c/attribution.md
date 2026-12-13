# Retained costs and attribution

[Replayable inventory](inventory.json.gz) · [Receipt indexes](receipts.json) ·
[Original command traces and JUnit hashes](https://github.com/RecastIR/forge/tree/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up)

## Provenance and time accounting

The corrected products correspond to F1 `fd30bef`. The comparison build
is reviewed `3e61051` with production `b03f906`. The focused evidence was
published at `c5dfdf1`, re-examined at `7296568` and accepted at `7f29434`.
The latter commits do not identify newly built products. All three profiles
ran sequentially with only the target and its fixture. Local copies of all
three original JUnits, compressed events and six product hashes per producer
were checked. The old truncated successful streams support timing only.

| Exclusive attribution, seconds | Dev console | Corrected Sanitize executable | Reviewed Sanitize executable |
|---|---:|---:|---:|
| Native child commands | 124.610 | 106.595 | 103.324 |
| Forge lift | 39.070 | 31.543 | 30.827 |
| Executable contract | 12.529 | 12.755 | 13.193 |
| Other work including residual, by displayed difference | 3.437 | 10.217 | 10.062 |
| CTest total | 179.646 | 161.110 | 157.406 |
| Fixture outside suite | 5.964 | 5.795 | 5.796 |
| Margin to 180 | 0.354 | 18.890 | 22.594 |
| Above 144 | 35.646 | 17.110 | 13.406 |

Dev has 853 driver commands and Sanitize 777. Per-command categories
include synchronous waiting. Internal compiler, recovery, linker and
runtime components cannot be added again. Direct commands have their own
rows. The original CLI/contract recovery estimates of 0.184 and 0.363 s
are already nested. Setup and cleanup totaled 0.044 and 0.041 s.
The 39.642 s saved method includes 27.950 s of native calls, 3.120 s lift
and 1.370 s contract. It requires 32 opt, 64 llc, 64 link and 64 native
operations. It contributes no time to console. The reviewed/corrected
3.704 s difference contains 3.271 s of child time and cannot isolate F1.

## Launch ordinal hypothesis

Starting afresh per method, mark each successful lift, contract or xcrun
command. Assign the next native command to the last such mark and further
launches without another mark to subsequent. No duration threshold enters
the classification. Exact input hashes, destination, execution flags,
output routing and file identity were not all observed. This is a sequence
proxy for publication. The focused pairs test the underlying hypothesis.

| Profile | First count / total s | First min / median / max ms | Subsequent count / total s | Subsequent min / median / max ms |
|---|---:|---:|---:|---:|
| Dev console | 305 / 123.961 | 351.716 / 390.251 / 650.394 | 87 / 0.649 | 4.186 / 6.603 / 14.054 |
| Corrected Sanitize | 234 / 106.066 | 395.314 / 430.603 / 876.810 | 25 / 0.529 | 15.042 / 21.351 / 34.806 |
| Reviewed Sanitize | 234 / 102.826 | 391.104 / 432.518 / 616.208 | 25 / 0.497 | 15.205 / 20.535 / 22.357 |

A particularly useful control already exists in `test_compiled_programs`.
Both invocations per newly deployed file use identical arguments and
expected streams. Ten corrected pairs have first/second medians of
427.564/21.570 ms. Reviewed medians are 436.915/20.781 ms. In contrast,
`test_binary_redirection_and_count` changes the destination between
launches and cannot isolate launch order by itself.

## Variability across producers

Original pre-F1 local aggregate Dev and Sanitize started on the original
production revision. Dev was 85/89 with console censored at 180.067 s,
ordinary process censored at 95.048 s, managed refused and build_config
failed. Sanitize was 88/89 with the same launcher defect. Dev console
overlapped the end of build_config, guest_image and guest_process.
Sanitize executable overlapped differential then console. Build and lint
activity overlapped these historical runs. The earlier isolated Dev console
136.59 s does not repair the failed receipt.

| Separate producers, seconds | Dev executable | Dev console | Sanitize executable | Sanitize console | Release executable |
|---|---:|---:|---:|---:|---:|
| Earlier application local | 92.953 | timeout | 173.330 | 216.672 | 62.083 |
| [A2.CRT.1c](../a2-crt1/hosted/README.md) hosted | 59.017 | 125.249 | 112.637 | 218.670 | 41.503 |

The hosted run used `49135161482-1-c85788f7a2f16b909932153f09c5f0c56c07cc8b`.
It predates saved dispatch. Its three original artifact ZIPs were rehashed.
Host, source, load and observer differences preclude a regression estimate.
No local result establishes a hosted tail probability.
