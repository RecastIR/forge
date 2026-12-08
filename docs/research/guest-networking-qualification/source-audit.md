# NET.1 implementation audit

**Source inspection only.** The production audit is
`20b0d8d984ec8a35e253c034d59194d252bf93bb`. [source-audit.json](source-audit.json)
records SHA-256 identities for each inspected source and authority document.
Experiment producers and final publication revisions are separate identities.

## Dependencies and authority

| Task | Reviewed PR head | Merged revision in this baseline |
| --- | --- | --- |
| [IO.1a / IO.1a.1, #61](https://github.com/RecastIR/forge/pull/61) | `3efe5e9267f9e5207387f4faa869dd0e9e51936e` | `2f27727a35f56a1d9977e38c3af7a4a58bffe594` |
| [IO.1b / IO.1b.1, #64](https://github.com/RecastIR/forge/pull/64) | `b9b3afd91607ce2b1d7a911dd2823c32d5a0cb8f` | `3ffe6a11a83e39018089deffb89769ef93601ea8` |
| [FS.1 / FS.1a, #66](https://github.com/RecastIR/forge/pull/66) | `71fa3ac0694c0d2ecc54efdaeffe43dc25eb42d6` | `ba7b67f806896349065ead040185287b59294144` |

All three merge revisions are ancestors of the audit baseline, checked with
`git merge-base --is-ancestor`. Their **research decisions remain proposed where
their documents say proposed**; merging a research report does not enact IO.2a.
FS.1's older description of an unmerged IO.1b is historical context, not the
dependency status used here. No separately inspected unmerged dependency is
silently adopted.

MEM owns allocation/backing/view identity and access. Core owns process/thread
and invocation admission. EXEC owns terminal execution and callback permission;
CONC owns concurrent ordering and future execution admission. RTP owns provider
selection, occurrence ownership and cleanup boundaries. NET.1 refines a socket
resource family inside the IO proposals; it creates no production authority.

## Search scope and negative findings

The audit searched `runtime/`, `compiler/`, `cli/`, `tests/fixtures/` and
`tests/differential/fixtures/` for Winsock exports, `ws2_32`, socket resources,
native socket operations, readiness, and network fixtures. Reproduce against the
pinned tree, not an arbitrary later working tree:

```sh
git grep -n -i -E 'winsock|ws2_32|wsastartup|socket|network|recv|sendto|connect' \
  20b0d8d984ec8a35e253c034d59194d252bf93bb -- \
  runtime compiler cli tests/fixtures tests/differential/fixtures
```

| Surface | Observed implementation | Consequence |
| --- | --- | --- |
| Import inspection | `compiler/src/pe/dependencies.cpp::classify` recognizes `ws2_32.dll` as `windows_system`, producing an external API classification. | Recognition is not a callable implementation. |
| Service catalogue | `runtime/include/forge/service_signature.h` owns imported service signatures, argument direction/extent, Win32 last-error policy, process requirement and control flow. No Winsock binding exists. | Every later Winsock export must use this authority; no independent networking import table. Signed `int` lengths and SOCKET return conventions need explicit catalogue adaptation. |
| Executable admission | `compiler/src/lift/executable.cpp` validates eager imports and recovered callable services. | A networking import must not become fabricated success just because the DLL is recognized. |
| Windows process state | `WindowsProcessState` owns parameters, captured standard handles, TLS/critical-section records, CRT state and termination records. | No Winsock startup count, provider/socket state, resolver owner, event registration or socket table exists. Add only concrete Windows state after IO.2a. |
| Guest thread state | Core `Thread` owns `lastError` and invocation routing. `WindowsProcessState::crtErrno` belongs to the current bounded CRT occurrence. | No guest WSA error policy exists; host thread `errno` cannot be reused as guest state. Any WSA/Win32 cell aliasing is a separate reference question, not an excuse to merge error domains. |
| Native owner | `darwin::Descriptor` is move-only. `capture` duplicates an existing descriptor with `F_DUPFD_CLOEXEC`, inspects the duplicate, and transfers one close obligation into an optional owner. | Useful ownership precedent. Its purpose is captured streams; it is not yet a socket transport/notification owner. |
| Existing socket recognition | The anonymous-namespace `classify` helper in `platform/darwin/io.cpp` detects `S_ISSOCK`. `nativeWrite` calls `send(..., MSG_NOSIGNAL)` for that kind. | Socket-backed stdout/stderr can carry output. This grants no guest socket creation, addressing, accept, receive, shutdown or Winsock support. |
| Readiness | Darwin `checkPipeSpace` creates a short-lived kqueue for pipe capacity; the portability branch uses poll. | These are CRT pipe-staging checks. No guest `select`, subscription ownership or reusable socket event dispatcher exists. |
| Guest memory | `GuestBuffer`/`ServiceInvocation` perform checked copies through the existing MEM access API. `AddressSpace` alone owns allocation/backing/view/page state. | Snapshotting data does not authorize deferred outputs or replacement-VA access. Networking must meet IO.1b §5.4. |
| Embedding | The public process API configures startup inputs and output-signal responsibility; `run` promises captured descriptor release before public terminal state. | No socket access policy, imported socket contract, network namespace, host resolver policy or post-terminal work contract is present. |
| Fixtures | Existing stream tests challenge output/descriptor ownership and process cleanup. Development containers often run with `--network none`. | Neither container policy nor build downloads constitute translated guest network behavior. This task's fixtures remain independent native experiments. |

## Existing guest-facing path involving a native socket

The sole relevant path is **standard output**, not a Winsock call:

1. Managed registration stages `StandardHandles::capture` on an unpublished
   occurrence. It duplicates fd 0/1/2 into individually owned native descriptors.
   Partial failure destroys already acquired duplicates.
2. Each captured stream receives a generated tagged guest handle, independent of
   the native descriptor integer. The three-entry array is the current lookup
   structure; it is not a general resource manager.
3. The shared service binding lowers guest `WriteFile` to `forge_rt_write_file`.
   `ServiceInvocation::resolveCurrent` validates the caller. The adapter rejects
   overlapped use, validates the input, initializes the DWORD count, resolves the
   captured handle and checks output permission.
4. `transferOutput` reads bounded 16 KiB staging chunks through MEM and invokes
   `Descriptor::write`; socket-kind output uses native `send`. Native positive
   counts accumulate before later errors. The current helper retries EINTR and
   drives the requested stream write to completion; it is unsuitable as the
   semantics of one Winsock `send`, which may return a short count.
5. `windowsWriteError` maps output-specific POSIX errors to **Win32 WriteFile**
   errors. It cannot be reused as a context-free Winsock error table.
6. The adapter publishes transferred bytes through the checked count operand.
   Existing faults and already committed output remain distinct.
7. `forge_rt_process_run` holds RUNNING lifetime admission while executing
   without broad registry/address-space locks. After applicable CRT stream
   finish, it resets standard handles **before** exposing EXITED/FAULTED.
   `process_close` returns BUSY while RUNNING; no arbitrary host interruption or
   deferred networking drain is implemented.

Pinned path links are available by combining each manifest path with
[`blob/20b0d8d984ec8a35e253c034d59194d252bf93bb/`](https://github.com/RecastIR/forge/tree/20b0d8d984ec8a35e253c034d59194d252bf93bb).
The audit does not claim these existing paths were rerun merely by reading them.

## Assumptions challenged by networking

| Change | Assumption that would become invalid | Required owner/qualification |
| --- | --- | --- |
| More than three sockets | Fixed standard-stream array and selector mapping | Windows socket namespace/profile; IO-I01/02/14 |
| Socket survives many calls | A call-local fd borrow alone is sufficient | Stable resource/native owner, per-operation admission |
| Blocking receive/connect | Native progress is promptly available and teardown can immediately finish | IO.1b/EXEC wait and terminal-drain contract; no registry lock across wait |
| Multiple occurrences | Host ports and provider state are private because guest tables are private | Explicit shared host namespace and actor scope; process-local WSA reference counts |
| Guest SOCKET/native fd reuse | Re-resolving an integer finds the admitted object | Binding/native/registration incarnations; no late integer lookup |
| Pending work after return | Stack buffers, output addresses and current thread remain usable | IO.1b owned operation plus MEM binding and EXEC notification permission |
| Native work after cutoff | A stored callback can execute, or retention keeps the process running | EXEC denies entry; native safety cleanup needs no guest code |
| Native dup used for safety | Retaining an fd has no transport-visible consequences | Duplicate can keep a connection open; closure must distinguish transport action and final ownership drain |
| Imported socket | Owns fd implies owns transport policy | Explicit state/notification/alias contract; initial exclusion |

## Unsupported production capabilities

At the audit revision **all Winsock APIs, general guest TCP/UDP, DNS, IPv6,
socket imports/duplication, guest select/poll/events, pending networking,
network sandboxing and networking callbacks are absent**. General concurrent
guest execution remains restricted by existing admission. A small research
fixture passing on Windows or Darwin changes none of these classifications.

The report's proposed implementation slices are inputs to IO.2b after IO.2a,
not tasks approved by this audit. Source hashes and historical capture hashes
have different purposes; preserving one cannot substitute for the other.
