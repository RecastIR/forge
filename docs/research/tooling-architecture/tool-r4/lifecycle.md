# Sealed report admission

The [R3 job protocol](../tool-r3/README.md#job-protocol) still applies. Select an independently approved full revision and a separate clean, detached linked checkout per job. Keep the entry script, job path, owner SHA-256, session ID and receipt SHA-256 in trusted caller storage. Protect the checkout, script and job storage through all consumers. Use an official pinned Go archive, a native host and physical paths. Runtime reports, captured configuration, summaries and scratch files belong outside the checkout.

After bootstrap and establishment, invoke the worker through the verified entry. `RUN_ID` identifies the original run and `PRESET` is one of `dev`, `sanitize` or `release`.

```sh
"$entry" run "$job" "$owner" "$session" "$receipt" -- \
  --admit --preset "$PRESET" --run-id "$RUN_ID" --inventory "$INVENTORY" -- "$REPORT"
```

Use the exact flag positions. The worker reads the canonical process and lift inventories under the authenticated working directory. There is no argument selecting either file or another checkout. An incompatible launcher request fails before execution with status 70. A valid launch preserves worker status and streams. Retire explicitly after all readers have settled, including after admission rejection. Never recover a capability from files left by an interrupted publisher.

## Construction and consumption

* The [entry](../../../../tools/sealed-ctest.sh) stages the two owner packages directly from Git. It supplies an independently pinned, three-directive declaration solely within this fresh private copy. No production module graph, vendor sources, workspace, module cache or network resolution enters the owner build. The launcher uses `-mod=readonly -trimpath -buildvcs=false -pgo=off` with the approved revision injected. It must link zero external modules. The owner checks the private stage against live authenticated sources before and after construction.
* The [dependency policy](../../../../tools/internal/ctestsession/policy.go) authenticates the complete [accepted R2 contract](../tool-r2/contract.json) by its compiled-in digest before reading its dependency fields. The historical local graph is separate from the new application. Verify the exact module declaration, both h1 entries and all 26 vendor files, including the license, manifest and inactive SIMD source. The three reviewed external packages must select the exact 23 active upstream files for this native target. The four local packages are the reader, admission, input and report.
* Both worker discoveries and construction use `-mod=vendor -trimpath -buildvcs=false`. The independent owner checks the actual native executable, toolchain, build settings, package and linked module identity. Go 1.27.4 leaves the linked sum empty in vendor mode. The policy and source checks supply the independent checksum evidence. A selection probe between two executable hashes binds the canonical embed. No worker-supplied material can extend the dependency set.
* Sealed receipt schema 2 binds the review and bootstrap declaration digests, linked module identities, ordered flags, owner and worker discoveries, native toolchain and source identities. It is distinct from historical mutable v2. The live guard includes the R2 contract, canonical process inventory, existing selectors and lift inputs, and all files and directory names in `tools`. Every launch repeats the source and artifact checks under the lock held through exec. The compiler, its cache and Git are unnecessary after establishment.

## Reproduction

Use the [R4 harness](lifecycle.py) from the integration branch. Supply a disposable clean detached checkout with a space in its path, first at `20322692aa7d137442bea86fbe41de6f90a723e9` and then at the combined commit under review. The harness temporarily changes source, Git administration, artifacts and private installation bytes, and commits an intentionally broken test revision only in that disposable checkout. It restores the starting revision on the successful path. Never run it against a developer or shared worktree.

```sh
D=docs/research/tooling-architecture/tool-r4
python3.12 -B "$D/lifecycle.py" "$ARCHIVE" "$DISPOSABLE" "$FIXTURES" > "$RESULT"
```

For each preset the external fixture directory contains `required-tests.xml`, `inventory.json`, `run` and the independently recorded Python `stderr`. On Darwin arm64 with Rosetta already installed set `R4_TEST_ROSETTA=1` to test translated rejection. The test harness uses Python independently of the protected operation.

The [historical observations](lifecycle-r3.json) repeat all 61 R3 checks including the three compiled omissions. The FIFO rendezvous exercises the existing V1 interface of the same binary. Admission requires regular files. The Darwin admission trace observes the launched PID's exec, fork and exit events through kqueue and resolves its executable with libproc. An exclusive lock delays the owner, then a prefilled stderr pipe delays the worker at its real summary write. The observer checks that exclusive locking fails while the worker is live, then drains the known padding and compares summary bytes. This trace measures the protected process directly. It does not enumerate grandchildren of the entry shell's OS digest utilities.

### Native observations

On Darwin arm64 the [combined worker at c74154c](lifecycle-r4.json) passed 97 observations. These include the same 61 historical checks and 36 additional controls. The three compiled owner omissions each proved sensitivity to a distinct loss of source checking, worker hashing or lock inheritance. The job rejected Rosetta, changed reviewed and inactive vendor inputs, unauthorized bootstrap files, altered linked dependency identity in the receipt, and attempts to select other canonical data. [Focused Go tests](../../../../tools/internal/ctestsession/policy_test.go) separately exercise wrong linked metadata and missing or changed files against the reviewed vendor set.

With the private installation and cache physically removed, all three preset reports matched the retained Python expectations. The adverse wrong-run and missing-inventory calls matched an independent Python execution. After the entry shell's owner check, the Darwin trace recorded the owner executing the worker, then exit, with no additional fork or exec event. The worker SHA-256 was `ebdd7e54ced0214c5487ec7dee036c99148d8ce76441d5193155206ba3f89bd3`. This replay covers Darwin arm64 only. A new revision always requires a fresh job.

### Earlier local attempts

* The earlier worker at `bf2047e` passed the same 97 checks before the numeric compatibility corrections. The `earlier` field in [the ledger](lifecycle-r4.json) retains that complete observation, including worker SHA-256 `f878f749b91a96d27ad5e9eec95fdff17939bd8dc4a59242da5cfc60d975e0d0`. The remaining top-level fields are the fresh harness output from `c74154c`.

* A construction probe at `de828ce` rejected the still incomplete worker package set. The admission and input packages were committed subsequently.
* The first full attempt at `742149f` reached physical compiler and cache removal, then the observer lost a short-lived PID image during exec. A signal-based retry observed the worker's successful exit before it could suspend the image. The first lock/pipe probe timed out because its start token contained a literal escape. After correcting that token, the separate probe observed the owner and worker, confirmed the shared lock and matched all three original preset outcomes, wrong-run and missing-inventory rejection. These partial probes do not count toward the full replay.

These controls address job-owned tooling lifetime. They make no claim about guest-process settlement, independent reference results, producer verification, hosted costs or production qualification.
