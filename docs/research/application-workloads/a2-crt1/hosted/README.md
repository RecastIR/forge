# A2.CRT.1c · Final hosted qualification

**The owner accepted A2.CRT.1c on December 13, 2026.** All 16 applicable jobs passed on [Forge CI run 49135161482, attempt 1](https://github.com/RecastIR/forge/actions/runs/49135161482/attempts/1). [PR #126](https://github.com/RecastIR/forge/pull/126) remains draft and unmerged.

## Reviewed integration

| Identity | Git object |
| --- | --- |
| Base | `d162439b4e30b2feffe8c388c75e24e6527afcff` |
| Reviewed head | `7c949ee04479f457a87716c8d2975cf1d6be36f3` |
| GitHub merge before launch | `97ddf8eac5f4aba2d558ca859ffa1069b6eaa585` |
| Empty trigger child | `cedf4d6609549c6561467209a75e62d382d23baf` |
| Tested merge | `c85788f7a2f16b909932153f09c5f0c56c07cc8b` |
| Shared integration tree | `b7cab1efe71ecafc6f051d64bd7855cbaec55feb` |

The producer identity is `49135161482-1-c85788f7a2f16b909932153f09c5f0c56c07cc8b`. Both capture requests evaluated true on the reviewed diff. Forge and Forge Compat had empty queues at launch, and 70 monitoring snapshots showed only this attempt. The three macOS allocations were Dev, Sanitize and Presets on `macos-26`, with three build workers and CTest limits of 3, 2 and 1. The workflow watchdogs in process, managed, combined and Release order were 95, 65, 160 and 95 seconds. The engineering targets were 75, 50, 125 and 45 seconds.

## Qualification evidence

The offline gate qualified **19 ordinary and five managed claims**. It reproduced five regression-gate reports, including the deliberately failing independent CPU control. The mandatory negative differential suite passed all 26 controls.

The focused Windows termination and abort captures matched 21 and 13 retained cases. The SDK check passed. Windows and Wine each matched 89 VirtualQuery rows against their own reviewed contracts.

| Preset | CTests recorded | Process (s) | Managed (s) | Combined (s) |
| --- | ---: | ---: | ---: | ---: |
| Dev | 89/89 | 38.4895 | 25.9228 | 64.4123 |
| Sanitize | 89/89 | 63.1356 | 29.0798 | 92.2154 |
| Release | 7/7 | 23.3822 | — | — |

The fresh Dev and Sanitize receipts each matched **4,120 exact returns** against the original Windows reference and passed **four Forge checked-memory fault controls**. Their runtime archive digests matched the corresponding hosted producers.

The generated ARM64 suite verified baseline and O2 at both load bases in Dev, Sanitize, and Release. The synthetic executable checked errno and saved-slot bytes as data, including the overlapping-write control.

The accepted service scope is managed C-locale `msvcrt.dll!_stricmp` with `ReadOnlyInputsExceptErrno`. Existing catalogue identities and default effects are preserved. Mixed null and unreadable operands remain Forge policy. The [Stage 1 Windows archive](../stage1/README.md) retains its original bytes and producer from run `49121648299`, attempt 1, artifact `16679198058`.

The original local Sanitize CTest timed out at 65.07 seconds. The archive retains the original progress, owner marker, JUnit and CTest log under `prior-local/quarantined`, and the later fresh-build result under `prior-local/fresh`. The original timeout remains an unresolved reliability observation. The interrupted build remains quarantined and the later result is an independent observation.

## Offline replay

The [archive manifest](archive.json) lists 37 original artifact ZIPs and 16 job logs, plus GitHub records, Git objects, prior local evidence and the offline reports. The [artifact index](artifact-producers.json) links verified ZIPs to their job IDs and digests.

From a publication checkout, use Bash and Python 3.12. The disposable clone borrows the publication checkout’s object history and installs the retained merge object locally. The verifier reads the archived binaries as data.

```bash
set -euo pipefail
d="$PWD/docs/research/application-workloads/a2-crt1/hosted"
work=$(mktemp -d "${TMPDIR:-/tmp}/forge-crt1c-replay.XXXXXX")
mkdir "$work/evidence"
(cd "$d" && shasum -a 256 -c SHA256SUMS)
cat "$d"/evidence.tar.xz.part-* >"$work/evidence.tar.xz"
printf '%s  %s\n' '47f4208bc05f511bb26a0a1f26a2a159900efca08ffbd067fb8862908060ac97' "$work/evidence.tar.xz" | shasum -a 256 -c -
tar -xJf "$work/evidence.tar.xz" -C "$work/evidence"
(cd "$work/evidence" && shasum -a 256 -c files.sha256)
git clone --shared --no-checkout "$PWD" "$work/checkout"
tested=c85788f7a2f16b909932153f09c5f0c56c07cc8b
test "$(git -C "$work/checkout" hash-object -t commit -w "$work/evidence/github/tested-merge.commit")" = "$tested"
git -C "$work/checkout" switch --detach "$tested"
status=0
(cd "$work/checkout" && python3.12 -B "$d/replay.py" "$work/evidence" "$work/reports") || status=$?
test "$status" -eq 0
cmp "$d/result.json" "$work/reports/result.json"
```

A records-only `[skip ci]` commit publishes the evidence. The tested producer remains the integration listed above.
