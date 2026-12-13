# Reproducible legacy Windows observation

[Stage 1](stage1/README.md) ran this exact producer and observer once on
Windows Server 2022. The
[producer record](evidence/producer.json) pins the recipe, tools, sources,
generated data, PE and inspections. [Protocol controls](evidence/protocol.log)
use synthetic values, including intentionally changed error state. They
supply no expected legacy values.

## Rebuild without Windows

In a Forge checkout with the provisioned macOS ARM64 LLVM 23.1.5 tools
and Python 3.12 environment, use Bash from the root.

```bash
set -euo pipefail
P=tests/differential/reference/stricmp
R=docs/research/application-workloads/a2-crt1
mkdir -p build/tmp
T=$(mktemp -d "$PWD/build/tmp/crt1-XXXXXX")
for n in one two; do
  python3 -B "$P/build.py" "$("$LLVM_CONFIG" --bindir)" "$T/$n"
  cmp "$R/evidence/producer.json" "$T/$n/producer.json"
done
cmp "$T/one/probe.obj" "$T/two/probe.obj"
cmp "$T/one/probe.exe" "$T/two/probe.exe"
python3 -B "$P/test_capture.py" "$T/one/probe.exe"
shasum -a 256 -c "$R/evidence/SHA256SUMS"
```

The [builder](../../../../tests/differential/reference/stricmp/build.py)
writes only a new output directory. An earlier rebuild exposed a
time-dependent COFF object header even though the PE was stable.
Disabling incremental linking in Clang sets that timestamp to zero.
Two builds separated by more than a second now agree on the object,
manifest and PE. The executable has 79,872 bytes and SHA-256
`a58682b0be62d98cbdfde853130bdb340a88803b8934b550d7283e0472947f27`.
The [import report](evidence/imports.txt) shows AMD64 PE32+, zero
timestamp, explicit entry at RVA `0x1000`, no delay directory and just
14 KERNEL32 and three VERSION imports. The PE links no CRT startup,
import library for a CRT, or SDK. Only the reference probe loads a DLL.
The isolated launch branch carried the digest-bound PE. The evidence
PR retains its recipe, source and observations. Intermediate objects,
definition files and disassembly stay in local build storage.

The [probe](../../../../tests/differential/reference/stricmp/probe.c)
uses the explicit-entry approach of the [legacy math reference](../../../../tests/differential/reference/matherr.c).
It loads System32 MSVCRT, resolves exact export names and checks each
address's owning module. Required exports are `_stricmp`, `_errno` and
`setlocale`. Only an absent `_set_invalid_parameter_handler` with error
127 permits omission of the two handler groups. A forwarded export or
failed installation blocks completion. For installed cases the second
setter must return the callback just registered. The callback counts
entries without calling the CRT.

## Corpus and protocol

The [corpus](../../../../tests/differential/reference/stricmp/corpus.py)
defines both the compiled inputs and the decoder's case order. The hashed
generated header fixes the bytes, offsets, aliases, protection and group
spans. Each selector is a single letter starting at A in producer order.

| Children | Observations |
| --- | --- |
| startup, explicit-c, english-1252 | 2,058 rows each in a fresh process. Query initial LC_CTYPE. Leave unchanged, select C or request English_United States.1252. The third child is a discriminator outside the admitted profile. |
| Eight isolated probes | Null left, right and both. Inaccessible left and right. Equal first byte then inaccessible left or right. A first-byte mismatch just before inaccessible storage. |
| handler-valid, handler-null | Conditional on setter availability. Repeat all valid rows and a separate null-left observation with a counting handler. |

The valid matrix pairs every possible byte with 0, 65, 97, 127, 128, 255,
itself and its bit-5 toggle, removing duplicate pairs. Other rows include
both empty, identical, mixed case, opposite order, prefixes, digits, each
punctuation byte from 91 through 96, differing tails after a common NUL,
read-only inputs, aliasing and overlap. The final repetition checks the
early nonunit discriminator after earlier calls in the same process.

Each argument window spans the last 16 bytes of a readable 4 KiB page
followed by a page with no access. Each usual window starts with two
`a5` bytes and has `5a` padding after the input. Boundary cases put NUL
in the last readable byte. Offset 16 points into the next page and 255
selects null. For invalid pointers only the adjacent readable test windows
are snapshotted. No observer dereferences an invalid argument. The two
readable pages temporarily lose write access for the read-only rows.

All records are little endian. The [observer](../../../../tests/differential/reference/stricmp/capture.py)
validates exact sizes, identity and order before publishing a campaign.

| Bytes | Record |
| --- | --- |
| 688 | Magic, group, file version words, loaded COFF timestamp and image size, four export RVAs, UTF-16 path and two LC_CTYPE names. Match System32 path and on-disk AMD64 metadata. |
| 44 per attempt | Index, seeded LastError and signed errno readback, then both complete before windows. |
| 52 per return | Index, observed LastError, signed errno, signed comparison result, handler count and both after windows. |
| 64 per completed group | Final locale name. Require agreement with the selected name. |

Cache the legacy thread's errno pointer before comparisons. After the
pre-call write, restore the seeds to undo observer effects. In the pinned
disassembly, `0x17fc` calls SetLastError, `0x1802–0x1805` place the
pointers in RCX/RDX and `0x1808` calls through the resolved address.
`0x180c` saves EAX before GetLastError at `0x1810` and errno readback
at `0x181a`. Preserve the numeric results even when they refute the
candidate behavior. A normal process explicitly exits 42.

## Observation integrity and resource safety

Use the [existing lifecycle owner](../../../../tests/differential/reference/lifecycle.py)
to start each child suspended, assign it to a kill-on-close Windows Job
and resume it under observation. Require guest termination before the
20-second deadline, clean pipe EOF and matching stream receipts, empty
stderr, confirmed empty membership and no observer errors. No retries.
Capture raw per-child bytes and lifecycle records before decoding.
Observer failures retain available lifecycle records. Timeouts also
retain any partial streams supplied by the owner. Unexpected statuses
block publication. An isolated `0xc0000005` after exactly one complete
pre-call record is retained as an access-violation status with no return
fields. Exit status alone cannot locate a faulting instruction or
establish pre-fault handler activity. An unexpected termination requires
review of the raw record.

The child owns its loaded module and optional handler until ExitProcess.
The version buffer is bounded to 1 MiB and released after identification.
The four-page arena is released after the final observation. On early
failure or exception process teardown releases remaining resources. No
pointers cross the process boundary. The parent records system DLL hash,
version, export RVAs, file identity, host image, Python version, source
digests and run identity, and compares the DLL across groups. File hashes
do not identify arbitrary changes in mapped memory.

Verify the approved source checkout and exact producer before launch. Only
a fully decoded sequence publishes `observations.json` by rename into a
new result directory. Retain environment, streams, lifecycle, job identity
and artifact digest even if publication fails. A well-formed capture
still needs independent semantic review. In particular, compare both C
groups, both operand orders, the high-byte and termination cases, and all
observed writes and error effects. Keep the non-C and invalid groups
separate. A clean sentinel check cannot exclude writes elsewhere.
