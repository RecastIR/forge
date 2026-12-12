# A1.2a fresh native campaign

**Accepted as the evidence for the bounded A1 milestone.**
Both Windows configurations were admitted, and all 40 native comparisons matched
their fresh same-PE references. This result uses only [run 49004487761, attempt
1](https://github.com/RecastIR/forge/actions/runs/49004487761/attempts/1).
The [original attempt](../attempt-1/README.md) and its incomplete disposition
remain intact.

The [A1 disposition](../README.md) records the accepted selected-root scope.
The archived result retains the review state at evidence publication.

## Provenance and allocation

| Boundary | Identity |
|---|---|
| Main | `8ad875fa00ec1c9030191f0a828325993e09a683` |
| Approved draft PR #113 head | `348e36bd2489130092e0b1287e8cd8d23864ad46` |
| Trigger and execution producer | `cc1416f44c92030be9462cae783b0302219727fa` |
| Accepted evidence publication | `9e7857b03f88cc1860142f95f367b26fe82e6bb0` |
| Trigger tree | `d6ab08d2002bdbbcaed77160ac79b4b00a5c43ac` |
| Rendered workflow SHA-256 | `614fbefe5449ef3ad3c509d1ecde84483121893ab536ffa03b2df7a3196470e9` |
| Frozen input ZIP SHA-256 | `65514c3aad386bc08980f3efca415f925858bdfe59a3c13d4ab28f194e1c2902` |

Preflight reopened the frozen PE ZIP, four retained build receipts, all 724
linked sites, four static ARM64 objects and the 134 source bindings. Structural
and historical qualification passed with all 459 retained contracts. Both
runner labels had recent successful assignments, GitHub Actions was operational,
and all five active run queries were empty before branch creation. The trigger
is the sole workflow-only child of the approved head. GitHub recorded one
push-triggered attempt and no overlapping run. PR #113 stayed at the approved
head until the allocation was complete.

| Job | Assigned UTC on 2026-12-12 | Queue | Assigned / ceiling | Conclusion |
|---|---|---:|---:|---|
| [Windows x64](https://github.com/RecastIR/forge/actions/runs/49004487761/job/150728724105) | 17:33:37–17:34:09 | 2 s | 32 / 600 s | success |
| [macOS ARM64](https://github.com/RecastIR/forge/actions/runs/49004487761/job/150728913940) | 17:34:12–17:38:20 | 2 s | 248 / 2700 s | success |

The run took 287 seconds from creation to final update, with 280 assigned
seconds and four queued seconds across the jobs. The allocation is consumed.

## Observed results

Windows Server 2022 build 20348, image 20261207.389.1, used AMD64 CPython 3.12.10.
The clock reported `QueryPerformanceCounter()` with a resolution of
`0.0000001` seconds. Both PEs exited zero and emitted ten ordered records,
111,950 stdout bytes, empty stderr and EOF on both streams. Each Job membership
query was complete and empty. No ObserverFailure occurred. The Windows job
reopened both receipts before publishing its manifest, and the macOS job
reopened them again before native setup.

| PE | Windows capture (ns) | Windows records | ARM64 baseline | ARM64 LLVM `default<O2>` |
|---|---:|---:|---:|---:|
| Debug | 51,114,300 | 10 admitted | 10 matched | 10 matched |
| Release | 6,852,100 | 10 admitted | 10 matched | 10 matched |

macOS 26.7.3 (25G342), image 20261207.0551.1, used Xcode 26.6 (17F113),
SDK 26.5, Apple clang 21, ld 1267 and LLVM 23.1.5. All four Mach-O ARM64
objects matched their retained static preparation hashes. The hosted LLVM
verification and all 12 controls passed. Independent replay reopened the
workspace initialization and readback, descriptor rows, both original Windows
streams, all four WSV1 streams, requests, executable and object files,
and process retirement receipts. All independent full64 returns and stored
statuses were zero. Cases 8 and 9 returned 835101582 in each product.
Each native product completed ten initializations and readbacks with intact
guards and reserved byte. All four direct children were reaped and their
process groups were empty. The independent matrix equals the hosted matrix.

## Retained evidence and replay

[Archive](evidence.tar.xz) · [Checksums](SHA256SUMS) · [Observed results](result.json)

The archive retains the preflight, rendered workflow and trigger, GitHub run and
job records, both logs, both original ZIPs, and the independent replay scripts
and outputs. The ZIP hashes match the GitHub API and upload logs.

| Artifact ID | Members | Bytes | ZIP SHA-256 |
|---|---:|---:|---|
| 16630025159 | 7 | 28,004 | `abf885e55875d3695a76677b1674b57d06062d632512e6361183fb39b3474f0d` |
| 16630160673 | 80 | 9,988,686 | `de91d1888eeeea0109f6042742d2bdbc56de520b09838b296d23100a3bb1e974` |

Run from the publication checkout with Bash and Python 3.12. If the trigger
commit is absent locally, fetch branch
`research/a1-2-348e36bd2489130092e0b1287e8cd8d23864ad46` from the repository.
This replay reads retained bytes without executing the workloads.

```bash
set -euo pipefail
A=docs/research/application-workloads/a1-2
T="$A/fresh-campaign"
(cd "$T" && sha256sum -c SHA256SUMS)
out=$(mktemp -d)
tar -xJf "$T/evidence.tar.xz" -C "$out"
(cd "$out" && sha256sum -c SHA256SUMS)
python3 -B "$out/replay/verify-hosted.py" | cmp - "$out/replay/run-summary.json"
git worktree add --detach "$out/trigger" cc1416f44c92030be9462cae783b0302219727fa
(
  cd "$out/trigger"
  python3 -m zipfile -e "$A/evidence/inputs.zip" build/inputs
  python3 -m zipfile -e "$out/hosted/windows-16630025159.zip" build/windows
  python3 -m zipfile -e "$out/hosted/mac-16630160673.zip" build
  python3 -B "$out/replay/source.py" | cmp - "$out/replay/source.json"
  python3 -B "$A/test_adler.py"
  python3 -B "$out/replay/windows.py" | cmp - "$out/replay/windows.json"
  python3 -B "$out/replay/products.py" | cmp - "$out/replay/products.json"
)
```
