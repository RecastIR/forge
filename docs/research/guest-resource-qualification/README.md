# IO.1a resource qualification fixtures

These are original, standalone native reference fixtures and a small ownership
model. They do not link Forge, execute a translated guest, qualify a production
handle table, or change the current process execution restriction. Independent
Forge process occurrences may execute concurrently; the current restriction is
one active managed execution chain **per process occurrence**.

The canonical architectural decisions remain in the IO.1a research report. This
directory supplies the reproducible questions, observations and limitations.

## Experiments

`capture.py` runs one native fixture and the ownership model. Every executable
has a 30-second timeout; the model uses five-second condition-variable deadlines
and the Windows child uses a five-second process wait. Failures preserve the
command, exit status, stdout and stderr in `receipt.json`; a failed assertion
does not print expected facts as though they were observed. The runner requires
the exact expected observation inventory, unique names, matching scenario IDs,
boolean success and a successful process exit. Merely printing a success word
cannot pass capture.

| ID | Question and expected observation | Native Windows fixture | Native POSIX fixture / model | Implication and limit |
| --- | --- | --- | --- | --- |
| IO-R01 | Do duplicated references share a position? Reading through the original then duplicate yields `a`, then `b`. | `DuplicateHandle` on a synchronous disk file | `dup` on an ordinary file | Handle/descriptor identity is distinct from open-instance position. No overlapped-I/O qualification. |
| IO-R02 | Can independent opens identify the same file and have different positions? First reads return `a`; original stays at offset 2. | Compare volume serial + file index | Compare device + inode | Filesystem identity is not open-instance identity. No hard-link, replacement or remote-filesystem stability claim. |
| IO-R03 | Does closing the original invalidate a duplicate? The duplicate reads `c`. | `CloseHandle` | `close` | The surviving reference controls continued access. No pending-operation cancellation assertion. |
| IO-R04 | Does a deliberately reduced duplicate enforce file rights? Read succeeds; write fails with access denied. | Duplicate with `FILE_GENERIC_READ` | Not a POSIX emulation of Windows rights | One qualified disk-file reduction; does not claim every Windows object prohibits duplication with greater rights. |
| IO-R05 | Are closed, NULL, pseudo and wrong-type references interpreted by API context? Closed/NULL lookup and `SetEvent(file)` fail; current-process pseudo-handle can be duplicated. | Real handles and current-process pseudo-handle | Not applicable | Does not call `CloseHandle` on a pseudo/invalid handle under a debugger or turn all-bits-one into a universal invalid value. |
| IO-R06 | Can equal numbers denote new resources? Observe event handle reuse over 1,024 creates; require no particular reuse count. | Bounded observational loop | `dup2` deliberately replaces a descriptor number while a duplicate retains the original open description | Windows reuse timing is not a contract; POSIX replacement is not evidence of Windows allocation policy. |
| IO-R07 | Can a mapping survive handle closure? `abcd` remains readable after all originating file handles and the Windows mapping handle close. | `CreateFileMapping` / `MapViewOfFile` | `mmap` / `close` | View lifetime is separate. No Forge file backing, writeback, truncation, sharing, or mapping-rights qualification. |
| IO-R08 | What controls pipe EOF? An empty pipe remains connected while a duplicate writer exists; EOF/broken pipe appears after its final close. | `CreatePipe`, `PeekNamedPipe`, `ReadFile` | `pipe`, nonblocking `read` | Endpoint references matter. No asynchronous pipe engine or message-pipe qualification. |
| IO-R09 | Which descriptor flags are shared? `O_NONBLOCK` propagates through the duplicated open description; `FD_CLOEXEC` remains local. | Not applicable | `dup`, `fcntl` | Duplicating an embedding descriptor protects its number from closure but does not isolate shared status or position. |
| IO-R10 | Does event state survive closure of an original handle? Set and zero-time wait on a surviving duplicate succeed. | Manual-reset unnamed event | Not applicable | No wait-close race is executed. Closing a handle during a pending Windows wait is undefined. |
| IO-R11 | Which API owns closure after CRT conversion? `fclose` closes the supplied underlying reference; a duplicate survives and later closes independently. | `/MD` UCRT: `_open_osfhandle`, borrowed `_get_osfhandle`, `_dup`, `_fdopen`, `fclose`, `_close` | Native `fdopen`, `dup`, `fclose` | Windows result is specific to recorded UCRT/compiler/OS. No MSVCRT, cross-CRT occurrence, text-mode or buffering-equivalence claim. |
| IO-R12 | Are native resources retired on child exit while writes remain committed? Child intentionally omits close and exits 37; parent reads the written byte. | Reopen succeeds after child's exclusive-share open is retired | `fork`, `_exit`, `waitpid`, reopen | Windows exclusive-open release is observable. POSIX checks committed effect and OS child retirement, not a descriptor leak census. Neither proves Forge terminal ordering. |
| IO-R13 | Does the correct socket family own closure? `closesocket` succeeds for an unconnected Winsock socket; the following numeric-value query is recorded without requiring a particular result. A native duplicate remains live until final close. | `closesocket`, then observational `getsockopt`; no assumption that the retired number remains invalid | `AF_UNIX` `socketpair`, `dup`, final `close` and EOF | Windows allows immediate socket-number reuse, including provider activity outside the fixture's allocation sequence. This does not use `CloseHandle(socket)` as a portable contract, race close with another call, test TCP state, or qualify pending completions. |
| IO-R14 | Are failed acquisition and unpublished ownership bounded? Failed duplicate preserves source without `DUPLICATE_CLOSE_SOURCE`; descriptor exhaustion recovers after closing acquisitions; rejected model publication destroys once. | Invalid target-process duplication, no destructive-transfer flag | Temporarily lower `RLIMIT_NOFILE`, acquire until `EMFILE`, close acquisitions, restore limit, retry; close staged unpublished duplicate; model rejection | No Windows handle-exhaustion experiment. This does not override `DUPLICATE_CLOSE_SOURCE` effects on failure or prove Forge rollback paths. |
| IO-R15 | Does retaining an object and authority snapshot prevent identifier reassociation? A synchronized worker retains the old object/read-only rights while a slot is replaced; old object dies after worker release. | Portable C++ model only | Same model, plus logical negative control resolving the raw slot to the replacement | Demonstrates a minimum lifetime distinction, not the performance, completeness or selection of a production `shared_ptr` design. No UAF is intentionally executed. |

The two fixtures cover different native APIs. Identical scenario IDs identify a
question; they do not imply identical observable semantics. In particular,
`ERROR_BROKEN_PIPE` and a zero-byte POSIX read both establish the tested final
writer condition, but are retained as different observations.

## Reproduction

Start from a committed research revision and use a new output directory for each
capture. `--expected-revision` must be that complete 40-character revision. The
receipt records the actual operating system, architecture, compiler output, SDK
where relevant, build flags, binary hashes, raw results and source SHA-256s. The
Windows fixture records the path of **the UCRT it actually loaded**; capture
hashes that file and reads its version using the existing research helper.

On a native Darwin ARM64 host:

```sh
python3 -B docs/research/guest-resource-qualification/capture.py \
  --expect-platform darwin --expected-revision "$SOURCE_REVISION" \
  --output build/tmp/io1a-darwin-release
python3 -B docs/research/guest-resource-qualification/capture.py \
  --expect-platform darwin --expected-revision "$SOURCE_REVISION" \
  --output build/tmp/io1a-darwin-sanitize --sanitize
```

Capture checks ARM64 both in the Python process and with `lipo` on the two native
executables, rejects Rosetta, and records the actual page size and SDK version.
The regular profile uses `-O2`; the sanitizer profile uses `-O1`, ASan and UBSan,
nonrecovering sanitizer failures and frame pointers. Both original translation
units are instrumented and exercised; Forge and native system libraries are not.
Effective ASan/LSan/UBSan options appear in every sanitizer receipt. Sanitizer
success alone is not a resource leak census.

On native Windows x64, first select the Visual Studio x64 developer environment
(`vcvars64.bat`), then run:

```powershell
python -B docs/research/guest-resource-qualification/capture.py `
  --expect-platform windows --expected-revision $env:SOURCE_REVISION `
  --output build/tmp/io1a-windows
```

This uses MSVC `/W4 /WX /O2 /MD`, C11 for the API fixture and C++20 for the lifetime
model. The captured executable must be AMD64 PE32+. This profile makes no Windows
sanitizer claim. A later Windows release, CRT binary or compiler is a new native
profile and needs its own receipt; a runner label alone is not a pinned semantic
profile.

For a Linux portability check, use `--expect-platform linux`. Linux results
must remain labeled Linux, even when all POSIX assertions pass. The same source
can run on a different native host, but that does not replace Darwin evidence.

During local development only, `--allow-dirty` permits producer files which are
not yet committed. The receipt lists them and reports
`passed-uncommitted-development`; it cannot claim exact committed-source
qualification. A failed capture remains `failed` and may not be overwritten by
a retry. For example, this execution environment's Linux LeakSanitizer failed
because it runs under ptrace. A separate explicitly labeled ASan/UBSan run with
`ASAN_OPTIONS=detect_leaks=0` can test exercised memory accesses, but provides no
leak-detection evidence and does not erase that failed attempt.

## Evidence boundaries

The runner uses [`History`](../evidence_revisions.py) to bind each producer and
helper to its recorded revision. Retained evidence must also be checked for
capture ancestry, workflow/head binding and later applicability through the
shared [research evidence mechanism](../evidence-revisions.md). Working-tree
hashes alone are insufficient for a historical qualification claim.

Windows is the reference for Windows contracts; Darwin supplies observations
of native host mechanisms; the C++ model supplies evidence only for its explicit
ownership scenario. Source-audited Forge tests are separate implementation
evidence and must not be described as executed by this harness. Native future
consumers still need synchronous/overlapped profiles, cancellation/draining,
memory authority, policy, resource-specific close behavior and concurrency
qualification.

In particular, this corpus does not test Windows asynchronous retention,
IOCP/APCs, mutex abandonment, inheritance/cross-process duplication, adversarial
filesystem replacement, stale guest memory access, guest execution admission,
or an actual Forge handle table. Those remain named verification obligations in
the main report. The negative model control demonstrates reassociation without
intentionally dereferencing freed storage or asking the native OS to define
undefined behavior.
