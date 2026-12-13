# A2.REC.2b.1b · Native execution watchdog

**The maintainer accepted the completed F2 investigation on December 13,
2026. F2 remains open for native qualification.** See the
[decision record](../README.md) for the accepted revisions.

**Hold the fresh aggregate campaign.** The original
Release baseline timeout remains unresolved. It did not recur in 18
sequential local observations on December 13, 2026. A latency increase
across unrelated functions is visible in the original four-worker run.
The available evidence cannot assign it to a particular system service,
scheduler event, guest instruction or observation phase.

[Failure reconstruction](failure.md) · [Suite costs](suites.md) ·
[Reproduction and checks](reproduce.md) · [Raw observations](pairs.jsonl) ·
[Timings in milliseconds](timings.csv) · [Offline summary](summary.json)

## What changed in the generated program?

There was no observed change within either variant. The three
[static observers](graph.cpp) use the Release PE at RVA `0x7fea`,
`RecoveryMode::FunctionLift` and each arm's own headers and Dev core
archive. They agree byte for byte on [one function](graph.txt.gz),
96 blocks, 807 steps and zero calls. The snapshot records entry and call
count, ordered block exits and successors, instruction boundaries, names,
bytes and flow. Independently, all nine fresh analyses and canonical IR
files matched the stopped producer. So did each corresponding compiler IR,
object and ARM64 executable.

[Function lowering](../../../../../compiler/src/lift/lift.cpp) selects
function recovery here. [Discovery](../../../../../compiler/src/lift/recovery.cpp)
enables register-import recovery for PE entry only. The first saved-import
query that activates [frame propagation](../../../../../compiler/src/lift/cfg.cpp)
cannot account for execution of this call-free function. Byte equality
also rules out a different emitted instruction stream in the observed
local products. It leaves open a transient failure of the same program.

## One local diagnostic campaign

Campaign `441c3337-03e2-4ebd-a388-9eb5d36ce126` used the [frozen order](plan.json)
and [checked builds](static.json). Each pair had its own run ID, fresh
root, input copies, reference validation, snapshot, analysis, lift and
CMake project. Each variant had a separate observation ID, build,
execution, comparison and retirement. No warm-ups or replacement attempts.

| Dev Forge build | Baseline wall ms in order | O2 wall ms in order |
| --- | --- | --- |
| Integrated `827e96d` | 1181.134, 253.544, 331.425 | 501.514, 242.894, 259.998 |
| Reviewed `3e61051` | 247.601, 288.139, 240.277 | 260.127, 492.536, 257.789 |
| F1 `fd30bef` | 242.507, 262.027, 256.793 | 246.865, 258.864, 384.515 |

**18/18 exact comparisons passed.** Every child exited zero and supplied
8,943 stdout bytes in one observed read, 528 lines, no stderr and EOF on
both streams. Each owner observed exit, reaped the leader, confirmed group
absence and reported zero cleanup errors. The largest measured interval
from the actual watchdog start through exit observation was 1.178 s.
Three samples per cell, fixed baseline-first ordering and a conspicuously
slower first pair do not support a revision performance ranking.

| Interval in ms | Minimum | Median | Maximum |
| --- | ---: | ---: | ---: |
| Whole `native.execute` | 240.277 | 259.431 | 1181.134 |
| Owned launch through constructor return | 1.320 | 1.651 | 1.958 |
| Constructor return to watchdog start | 0.031 | 0.040 | 0.063 |
| Watchdog start to first observed output | 237.059 | 255.642 | 1177.565 |
| Output to last observed EOF | 0.113 | 0.234 | 0.534 |
| Enter wait through non-reaping observation | 0.047 | 0.055 | 0.112 |
| Termination routine through direct reap | 0.124 | 0.229 | 0.390 |
| Cleanup entry through start of stream publication | 0.461 | 0.571 | 1.249 |
| Publish streams | 0.309 | 0.333 | 0.816 |
| Child user plus system CPU | 1.929 | 2.235 | 4.704 |

The largest wall interval had 2.305 ms of child CPU. Nearly all observed
wall time preceded the first read. This interval includes post-launch
startup, possible descheduling, guest work, stdio buffering, pipe delivery
and parent scheduling. The child CPU delta spans the whole child. No
marker identifies guest entry, first completed pair or kernel exit time.
The small measured wait and cleanup intervals apply only to these trials.
Some intervals overlap, particularly termination and cleanup.

### Isolation and the pause

The [preflight](preflight.host) found no competing named heavy work.
The [first sampler](first.host.jsonl) saw one TOOL.R7 match between the
two measured executions of pair 03. The [next pre-pair check](first.log.txt)
also saw it and returned nonzero before pair 04. No variant failed and no
watchdog fired. The [continuation](remaining.py) checked the original plan,
source hashes, idle-stop log and all three passing pairs, refused any other
attempt directory and scheduled only slots 04–09. It required two clear
samples two seconds apart before each remaining pair. The [remaining log](remaining.log.txt)
and [sampler](remaining.host.jsonl) contain no further named overlap.
No BUILD.1-V.2 match appeared. No other validation was launched alongside
the campaign by this investigation.

Across 26 samples, reported CPU idle was 75.81–93.35%, one-minute load
2.520–3.234 and the kernel memory pressure level was 1 throughout.
Samples also caught unidentified busy processes. A process-name match
does not measure its effect. These observations cannot prove continuous
exclusivity or reconstruct pressure at the historical failure.

## Decision and next work

- **Diagnosed** — widespread slow completions in the stopped invocation,
  byte-identical local code, and a separate Dev console reliability risk.
- **Unresolved** — why the baseline exceeded ten seconds. No deterministic
  compiler, runtime, orchestration or owner defect was established. No
  production, test selection, watchdog, workflow or tooling change follows.
- **Recommendation** — first address [native suite headroom](suites.md)
  under a separately reviewed qualification-infrastructure task. Require
  credible margin with all independent observations and a controlled host
  before requesting a fresh aggregate. If separately approved, serialize
  Dev 3, Sanitize 2 and Release 1 CTest workers. Retain all other mandatory
  gates, targets and selections. These serial fixture observations cannot
  establish reliability at four differential workers.
- **Qualification** — the original Release stage still failed 81/82.
  Debug differential and the planned new aggregate never started. Older
  incomplete Dev and Sanitize receipts and the quarantined Dev owner
  remain separate. [Hosted selection](../hosted.md) remains pending separate
  approval. Its production and qualification inputs did not change here.

[F1](../follow-up/README.md) is accepted and closed.
Its historical below-1% Debug overhead, 52 dispositions, 13 independent
omissions and approximately 5% long state-exhaustion cost stand on their
original evidence. Both 256-state and 256-edge bounds, service effects,
frame ownership and the live full-width target guard are unchanged.
Release still has 13 provisional `_stricmp` identities before `0x175d2`.
Debug still stops at `atoi` at `0x3c5d`. No application was run or
redistributed. No successor recovery work or hosted run was initiated.
