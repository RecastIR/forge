# TOOL.R3 · Sealed CTest sessions

**Opt-in, unqualified.** [Accepted R1.1–R1.3 and R1.7](../tool-r1/decisions.md) · [v2 and D14](../junit-integration/provisioning.md) · [Evidence](validation.md) · [Resource costs](performance.md) · [R2/R4 boundary](handoff.md)

The common branch joins reconciled [#112](https://github.com/RecastIR/forge/pull/112) at `3e7fca9` and integrated main at `1cc33fb`. Its exact merge is `5dd4d5718283af9f5621ff8b6ad5a69cc523ca77`. The standard-library reader, original verifier, v2 receipts and callers retain their prior meaning. The sealed implementation has no active gate or CI caller. Python still owns admission. Sealing authenticates a program for an operation. It supplies no testcase, configuration, process settlement, producer, reference or qualification verdict.

## Maintainer acceptance

On December 12, 2026 the maintainer accepted TOOL.R3 at [`20322692aa7d137442bea86fbe41de6f90a723e9`](https://github.com/RecastIR/forge/commit/20322692aa7d137442bea86fbe41de6f90a723e9) for subsequent candidate integration. Keep [PR #115](https://github.com/RecastIR/forge/pull/115) unmerged pending coordination with TOOL.R2.

Acceptance covers the verified bootstrap, independently authenticated Go lifecycle owner, job-owned detached linked worktree and conservative live source guard, atomic publication, strict receipts, protected execution and exclusive retirement. Established sealed sessions can run without the compiler. Sealed provisioning and consumption execute no project-owned Python. Ordinary mutable development retains the [accepted v2 contract](../junit-integration/provisioning.md).

The maintainer accepted the [measured recurring improvements and cold-construction costs](performance.md) for this stage. Reopen provisioning optimization only if new evidence from the combined R2/R3 workload warrants it.

Actual xmltext integration and [fresh combined-revision validation](handoff.md#combined-revision-validation) remain separate R4 responsibilities. This decision authorizes no active authority transition, successor activation, hosted allocation or production qualification.

## Who owns what

The job owns a fresh linked worktree at an independently approved full commit, the reviewed [entry script](../../../../tools/sealed-ctest.sh) held outside that checkout, and private local storage until all readers and writers finish. It supplies a clean execution environment, trusted OS utilities, Git repository, filesystem and stable compiler inputs. Use native Linux or Darwin, amd64 or arm64. Only Linux amd64 has runtime evidence.

One owner reserves the checkout with a Git worktree lock identifying its unique job root. The lock prevents cooperating jobs from claiming the same linked checkout and protects it from pruning. It cannot prevent edits. The owner prohibits all source edits and metadata changes for its lifetime. Reports and operation outputs belong outside the tree. Only this job's explicit shadow reader operations may share the session. Keep caller state and the launcher out of worker publication storage. Do not copy sessions between jobs.

The implementation requires a clean tree at bootstrap and establishment, a detached SHA-1 HEAD, absolute physical Git backlink and conventional `.git/worktrees/<name>` administration. It verifies the worktree directory and administrative directory by owner, device and inode. It rejects changed ownership markers, symbolic or alternate links, nonregular files, hard-linked files and group/world-writable inputs. Use the physical checkout root as the working directory. Unsupported layouts, mutable branches and ordinary developer edits remain on [v2](../junit-integration/provisioning.md).

The live applicability guard freshly walks the entire small tools module, all nested directory names, canonical data, distribution pins, bootstrap and launcher sources. It separately binds the Python selection loader, lift consumer and lift inventory. The oracle consumer is inside tools. It hashes contents including inactive, hidden, vendor and profile files. Additions, removals, renames, changed constraints, imports and new embed matches invalidate even when old paths and times still match. Incidental changes inside this superset can require a rebuild. Unrelated repository files outside the guard cannot enter the approved build. Runtime reports are reopened on each call. Inventory bytes remain bound even though loading stays lazy.

The source scan is independent of the manifest supplied by the reader. Construction compares live bytes to Git blobs and SHA-256, repeats compiler discovery and rescans before publication. Each launch checks current identity and the whole guard under the session lock. This detects observed changes. Neither scanning nor locking establishes a transactional snapshot against concurrent edits, transient change-and-restore or a hostile same-user writer. These are excluded. After any known source mutation or uncertainty stop sharing, retire and start another verified job. Never fall back to another compiler, Python or a previously successful verdict.

## Job protocol

Acquire the official platform archive before the offline phase. The trusted job must select the exact reviewed revision and bootstrap independently. In this example `REV`, `ARCHIVE`, `WORKTREE` and `PRIVATE` are provided by that job. Use a new private directory outside the checkout. Require success of each command before accepting its output.

```sh
set -eu
umask 077
git worktree add --detach "$WORKTREE" "$REV"
git --no-replace-objects show "$REV:tools/sealed-ctest.sh" >"$PRIVATE/entry"
chmod 500 "$PRIVATE/entry"
cd "$WORKTREE"
entry=$PRIVATE/entry
"$entry" bootstrap "$REV" "$ARCHIVE" >"$PRIVATE/job"
{ read -r job; read -r owner; } <"$PRIVATE/job"
"$entry" establish "$job" "$owner" >"$PRIVATE/cap"
read -r session receipt <"$PRIVATE/cap"
"$entry" run "$job" "$owner" "$session" "$receipt" -- \
  --policy --suite release --ctest-regex
"$entry" retire "$job" "$owner" "$session" "$receipt"
git worktree unlock "$WORKTREE"
```

Keep the bootstrap and both output records in trusted caller storage. The worker never supplies their values. The job handles error paths too, retiring every successful capability after consumers settle. A Go owner may retain the [typed Job and Capability](../../../../tools/internal/ctestsession/establish.go) and start the authenticated job executable for each operation. `Run` replaces the launcher process. It has no successful return. The parent observes exact worker streams, wait status and signal termination. Lifecycle rejection uses stderr and normally status 70. Shell and OS failures may return other nonzero statuses. No argument rewriting or detached verify-and-run interval. Repository flags may name only `.` or the authenticated physical root. Use one call per complete operation. A future multi-report owner can process the reports in that call. R3 adds no batch parser or new admission mode.

## Trust and publication

1. The job selects a verified script from the trusted revision. Host SHA-256 authenticates the exact Go 1.27.4 archive and physical driver against the [existing distribution identities](../../../../tools/ctest-junit-go-distributions.json). Trusted tar extracts the authenticated archive into an empty private location. No existing installation or ambient Go participates in bootstrap. The archive and fresh trusted extraction establish the bootstrap installation. Reusing an arbitrary previously extracted tree would break that argument.
2. The script stages the reviewed module and owner sources directly from Git, compares the live source before and after compilation, builds with a fresh private cache and embeds the expected revision. The independent driver and host tools inspect build information, platform format and owner digest before the caller accepts it. The script hashes the owner again before each execution. Protect that file and the trusted script through all uses. This is local trust, with no signature or portable authorization.
3. The [Go owner](../../../../tools/internal/ctestsession/compiler.go) reproduces the complete normalized v2 tree and driver identity before every independent reader build. It checks native OS, architecture and translation status. Discovery, settings and offline restrictions are recorded in the [handoff](handoff.md). The reviewed canonical selection byte pin is intentionally strict. Changes require explicit byte review and renewed Python and Go loader parity evidence. The staged probe confirms the actual embed between independent binary hashes.
4. A fresh private sibling holds a regular worker, empty lock and deterministic JSON receipt. Only the cooperating job publisher may create sessions. A 128-bit random ID and destination absence check prevent reuse. One same-parent rename exposes the complete directory. A failed build yields no capability. Interruption may leave unique staging or complete but unreturned files. Discard partial stdout and never search for or reconstruct capabilities. No claim of power-loss durability.
5. The [launcher](../../../../tools/internal/ctestsession/lifetime.go) acquires a shared lock before verification, rechecks the directory and lock descriptor against live identities, verifies the expected receipt SHA-256, validates the native session and source, and hashes the associated worker. The descriptor survives exec through worker exit. Failure closes it. Exclusive retirement waits for all readers, checks the exact owned set and worker digest, then renames out of the namespace and removes only known entries. A queued reader cannot revive a withdrawn lock. Source drift alone does not prevent retirement.

Retirement ends a tool lifetime. A1.EXEC.1 retains guest-process ownership and BUILD.1-V remains open. Unlock the dedicated worktree only at end of job. The owner can then discard its private installation, cache, bootstrap files, scratch and linked worktree using its normal job teardown. On failed authentication, unknown files, interruption or uncertain cleanup, stop and inspect that job's reserved paths. Never sweep a shared parent. A killed bootstrap can leave private scratch or a worktree reservation. No collector, background service, cross-job store or implicit latest lookup exists.
