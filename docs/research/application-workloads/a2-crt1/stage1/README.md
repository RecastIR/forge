# Stage 1 · Legacy MSVCRT on Windows Server 2022

**The reference completed. The service remains uncertified.** The valid
C-locale rows support subtracting two unsigned bytes after ASCII lowercase
conversion. All three null cases returned `INT_MAX` and wrote errno.
That write matters even though both parameters are inputs.

[Run 49121648299](https://github.com/RecastIR/forge/actions/runs/49121648299/attempts/1) · [Job 151104096022](https://github.com/RecastIR/forge/actions/runs/49121648299/job/151104096022) · [Original ZIP](windows.zip) · [Replay result](result.json) · [Contract review](../contract.md#null-returns-and-mapped-errno)

## Supported reference profile

On this system `C:\Windows\System32\msvcrt.dll` reported version
`7.0.20348.5756`, COFF timestamp `0xee390ecb`, image size `0xa3000`
and file SHA-256 `dde047f12a6b954773284e058631d9939ed1ef1d0f853d4343c320774129ab6e`.
Each child resolved `_stricmp` at RVA `0x5ddb0`, `_errno` at `0x8010` and
`setlocale` at `0x2c8f0` inside that module. The file identity, including
CodeView, is in `output/environment.json`. The PE has no static CRT
dependency. Only the tested Windows export supplies the observations.

* Both fresh startup and explicit C reported LC_CTYPE `C`. Their 2,058
  rows matched exactly, including all seeds, result bits and bytes.
  RCX and RDX supply the two guest VAs in a future binding. Interpret
  EAX as a signed 32-bit integer.
* For two readable strings, fold bytes `0x41` through `0x5a` by adding
  `0x20`. Keep every other byte unchanged. At the first differing folded
  pair return left minus right, widening each byte without sign extension.
  At a common NUL return zero. Continue through case-only differences.
  The [offline check](verify.py) reproduced every C result. Each group
  had 485 distinct results and 1,729 magnitudes above one.
* The corpus tests each byte against NUL and other discriminators,
  plus multi-byte, alias and boundary examples. It does not exhaust
  all ordered pairs or lengths. The rule is a bounded inference from
  the tested data. Use byte reads through the first decision in Forge.
  These observations cannot identify the DLL's internal read width.
* `English_United States.1252` changed 272 results compared with C.
  For example `c0` versus `e0` returned zero there and −32 in C.
  Preserve this group as evidence of locale dependence. Admission stays
  limited to the [closed C profile](../README.md#locale-boundary).

| Selected C cases | Signed result |
| --- | ---: |
| Empty, identical, mixed ASCII case, same address | 0 |
| `A` versus `z`, reversed | −25, +25 |
| `qr` versus `QR9`, reversed | −57, +57 |
| `19` versus `10` | +9 |
| Each of `0x5b` through `0x60` versus `A` | −6 through −1 |
| `80` versus `7f`, `ff` versus NUL, NUL versus `ff` | +1, +255, −255 |
| `Ab\0X` versus `aB\0Y` | 0 |
| Overlapping `aAaA` and its suffix `AaA` | +97 |
| Read-only `ABC` versus `abD` | −1 |
| Both final NULs on the last readable byte | 0 |

## Returns, faults and side effects

There were 6,182 attempts, 6,178 returns and four access-violation
statuses. On every return the seeded LastError and both 16-byte windows,
including available sentinels, were unchanged. All 6,174 valid calls
preserved seeded errno. The only observed changes to errno came from
null arguments. For faults only the pre-call record exists.

| Separate process | Outcome | errno |
| --- | --- | --- |
| Null left, null right, both null | Each returned `2147483647` | 72, 73 and 76 respectively became 22 |
| Inaccessible first byte on either side | Each exited `0xc0000005` | No post-call observation |
| Equal first byte then inaccessible left or right | Each exited `0xc0000005` | No post-call observation |
| `Z` at the last readable byte versus `Ab` | Returned +25 before requiring a terminator | 79 retained |

The exit status does not locate a faulting instruction or prove operand
order. The corpus did not combine a null with a different unreadable
pointer. It cannot establish the precedence of those errors.
`_set_invalid_parameter_handler` was absent in every child. Under the
[approved protocol](../reference.md#corpus-and-protocol) only the eleven
unconditional groups apply. No counting handler was installed. Zero counts
cannot exclude internal callbacks, allocation, locking or hidden writes.
In particular, the probe initializes CRT state by obtaining the errno
pointer before the call. It does not measure cold CRT initialization.

The [effect decision](../contract.md#null-returns-and-mapped-errno) remains
open for this export. An ordinary error return can reach guest fallthrough.
At [Release `0x174df`](../../a2-rec2b/README.md), `INT_MAX` would select
the same nonzero edge as an unequal comparison. A proof limited to equal
or non-null arguments cannot cover that edge without independent evidence.

## One job and its inputs

| Identity | Recorded value |
| --- | --- |
| Reviewed revision | [`775e55f045275cccb29f6f31fabe07a6dc544c97`](https://github.com/RecastIR/forge/commit/775e55f045275cccb29f6f31fabe07a6dc544c97) |
| Reviewed tree | `e5e9fb0a6be1d6944297ec61df99355d35418726` |
| Isolated launch | [`c28e877e53770114f81e2dd5fdd49dfa15fbe90d`](https://github.com/RecastIR/forge/commit/c28e877e53770114f81e2dd5fdd49dfa15fbe90d) |
| Launch tree | `d95c5627c469cf4a4a1a24903dc364cd67cb9476` |
| Probe SHA-256 | `a58682b0be62d98cbdfde853130bdb340a88803b8934b550d7283e0472947f27` |
| Artifact | [16679198058](https://github.com/RecastIR/forge/actions/runs/49121648299/artifacts/16679198058), 262,753 bytes, SHA-256 `27af7b0dc7e8992ec58c7de155d787b6a5031d2c4df18f7724e425e1d5b96984` |
| Runner | `windows-2022`, AMD64, Server build 20348, `win22` image `20261207.389.1`, Python 3.12.10 x64 |
| Job | Attempt 1, 2026-12-13 14:28:49–14:29:33 UTC, 44 seconds of a ten-minute cap |

The [launch workflow](stage1.yml) is retained here as an inert copy.
The dedicated `research/a2-crt1-windows-775e55f-stage1` branch started at
the accepted revision carrying `[skip ci]`. No PR used that branch.
The next push added only the workflow and the 79,872-byte approved PE.
The launch commit required that exact preceding revision, repository and
first attempt. Its only job used a literal Windows label, read-only
contents permission, fixed action commits and no matrix, dispatch or
retry. The [ordinary workflow](../../../../../.github/workflows/ci.yml)
selects pushes to main and PR events. All other existing push filters
named other branches. Preflight checked both trees and rejected a wrong
checkout and attempt 2 in a local rehearsal. GitHub reported one push
run, one Windows job and zero PR runs for the launch. The PE and active
workflow remain confined to the launch branch.

The job verified the launch commit and parent tree, then read the
[reviewed ledger](../evidence/SHA256SUMS) and all thirteen files from
parent Git blobs, avoiding Windows line-ending conversion. It checked
the producer hash before running the unmodified capture script once.
The original observer verifies the PE again before each child and
checks the system file hash at the end. The [GitHub receipt](github.json)
retains selected run, job, step and artifact API fields. The raw archive
contains the launch record, environment, final decoded campaign and
eleven sets of stdout, stderr and lifecycle records.

## Memory and resource safety

The child owns its module, version buffer and four-page test arena.
The observer snapshots only the readable windows. The DLL borrows its
argument pointers for the call. The child releases the buffer and arena
on the ordinary path. Process exit reclaims remaining resources on
exception. The parent used the existing suspended-start Job owner and
20-second deadline. All eleven children had distinct PIDs, confirmed
termination before the deadline, complete stream receipts, empty stderr,
clean EOF and confirmed empty Job membership. None needed forced cleanup.
The offline verifier checks the pinned ZIP before parsing it in memory
and never extracts a member or executes a captured file.

## Offline reproduction

Use the publication checkout with the original LF producer sources and
Python 3.12. Run from the root. This needs no runner or executable.

```bash
set -euo pipefail
R=docs/research/application-workloads/a2-crt1
A="$R/stage1"
shasum -a 256 -c "$R/evidence/SHA256SUMS"
(cd "$A" && shasum -a 256 -c SHA256SUMS)
python3 -B "$A/verify.py" | cmp - "$A/result.json"
python3 -B "$A/test_verify.py"
actionlint "$A/stage1.yml"
```

The verifier checks the original source hashes, job and artifact,
all 36 archive members, module and group identities and each stream
receipt. The reviewed decoder reconstructs `output/observations.json`
byte for byte, then the separate assessment checks results and effects.
Both offline tests passed, rejecting eleven mutations across evidence
completeness, stream and decode integrity, normalized or signed-byte
results, errno, LastError, callback counts and protected bytes.

To audit the launch commit in a checkout that also contains that Git
object, compare its parent, delta and both delivered files. These reads
are independent of the offline archive replay.

```sh
launch=c28e877e53770114f81e2dd5fdd49dfa15fbe90d
git show -s --format='%H %P %T' "$launch"
git diff --name-status "$launch^" "$launch"
git show "${launch}:.github/workflows/a2-crt1-stage1.yml" | cmp - "$A/stage1.yml"
git show "${launch}:input/probe.exe" | shasum -a 256
```

The [local build procedure](../reference.md#rebuild-without-windows)
reproduced the approved manifest and PE. All ten protocol controls,
`actionlint`, `make format-check` and `make lint` passed. The 157
translation units had existing advisory warnings. The runtime, compiler,
fixtures, qualification associations and active workflows on PR #126
are unchanged. The [earlier local suites](../validation.md) remain
preparation evidence. No new native service, performance result,
hosted regression, workload execution or recovery qualification is claimed.
