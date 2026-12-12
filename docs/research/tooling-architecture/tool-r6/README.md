# TOOL.R6 · Live CTest preflight and execution

**Accepted for opt-in use with controlled fixtures only.** Production uses the existing Python workflow and gate. The only live runs here are disposable CMake fixtures on Darwin arm64. No application, hosted, reference or successor qualification is claimed.

[Validation and reproduction](validation.md) · [Interpreter investigation](interpreter.md) · [Measurements](performance.md) · [Qualification applicability](qualification.md) · [R5 replay](../tool-r5/README.md) · [R4 admission](../tool-r4/README.md)

## Maintainer acceptance

On December 12, 2026, the maintainer accepted [TOOL.R6 at `7c2784cf4134dda74d4d77e6b2f40eb7b1051729`](https://github.com/RecastIR/forge/commit/7c2784cf4134dda74d4d77e6b2f40eb7b1051729) as the reviewed opt-in live CTest operation candidate **within the [controlled-fixture boundary](validation.md#real-operations-synthetic-workload)**. Acceptance covers the disposable workflow handoff, transfer of the existing directory flock, typed invocation planning, acquisition and validation of the original preflight inventory, live CTest execution, fresh evidence binding, in-process R4 admission and failure propagation through the enclosing Make operation.

The maintainer accepted the [measured performance and resource trade-offs](performance.md), including the higher complete-operation times despite fewer launches. No further standalone parser or launcher optimization campaign is authorized. The [interpreter investigation and proposed direction](interpreter.md#corrective-proposal-for-separate-review) are accepted. Review the registration correction separately and preserve exact lexical command binding.

Acceptance includes the [A2.REC.1 reconciliation](#review-boundary) and [399-path prospective qualification assessment](qualification.md). Preserve the [13 inherited assertion failures](qualification.md#regression-attribution), their attribution, all protected evidence and the historical source identities. The assessment grants no production qualification.

Tooling lifetime, build-directory ownership and guest-process settlement remain separate obligations. Neither retiring the tooling session nor releasing the flock proves that guest processes have settled. Keep experimental roots isolated from production callers. Before any authority transition, establish applicability to the complete production registration and demonstrate that every production path capable of reusing a build enforces quarantine when settlement is uncertain.

Python and the independent verification owners retain authority. Keep [draft PR #122](https://github.com/RecastIR/forge/pull/122) unmerged pending review of this acceptance record. No production authority transition, successor activation, hosted allocation or merge into main is authorized.

## Review boundary

Use `git diff 9c9271e5d6d26e79b993e2b3977f4cae4644ecea...HEAD` for R6 alone. The draft targets `codex/tool-r2-r3-base`. Its default diff includes earlier tooling and application work.

| Step | Identity and evidence |
| --- | --- |
| Common candidate | `1770d5c0317475e50db806cb4f4bbddd6f1002e1` after #118. Same tree as accepted R4 `c61a732`. #115 and #116 are integrated. #112 stays suspended |
| R5 | #120 merge `5c725f581e20c3182ae4761088d098bb0932865e` retains implementation `d2c3433522781a109201f4e285bf4279c01e9ca3` and acceptance `016ab9f7830195a8ef5ed9c9ee91b33e6c5a6ce9` |
| First reconciliation | `2e8e43f926b931a668c428a0989ff0ba4258cef1` has those two candidate parents in order. Its tree `b948a0063645937fdfc8c9933a4e20f8ededb86f` matches R5 acceptance and merge exactly, including integrated A2.1 at `137e807786a8c94cd017415fd80c4fbf3cadbdb3` |
| Refreshed main | #119 advanced main to `02fd39b6a05bc034179c6054aa9e26334de2f6ac` during preparation. Its 42 paths include six compiler/test inputs. No CTest owner, registration declaration, interpreter probe input or reviewed qualification baseline changed |
| Final reconciliation | `9c9271e5d6d26e79b993e2b3977f4cae4644ecea` merges refreshed main onto the first reconciliation. Tree `e02d039122c7992e21c2c1e00bf7631040fd3f0a` includes 41 exact imports and the three-way [testing guide](../../../testing.md) preserving both accepted selection wording and the added allocation policy. Import patch ID for that file is `f8763bf53f9ad6d68fec9be55e7cf8d0eac781e5` on both sides |
| Combined implementation | `9e8739a30a2cf245ee425096a96d5f0528b45e73` retains both the R6 implementation history and that final reconciliation. The [assessment](assessment.py) compares Git objects, including the original A2.1 payload, independently of file timestamps |

## Choice of handoff

The tracked [workflow](../../../../cmake/workflow.py) has no CTest handoff. Adding one there would immediately change a reviewed qualification input. A launcher outside Make that waits for the workflow to finish would leave an ownership gap. Calling another Go process from the workflow would split the session, lose the enclosing Make observation and put the final decision back in the caller.

One sealed worker starts the real Make recipe. A [five-site patch](handoff.py) installs a temporary endpoint in a **disposable source projection only**. It requires the original workflow hash and unique replacement sites. The resulting workflow hash, Makefile, preset file and helper bytes are checked by the [planner](../../../../tools/internal/cteststage/live_plan.go). The trusted job separately binds all staged files outside the mutable standard build subtree. The [fixture](fixtures.py) projects the current main build preamble and dependency profiles, with a miniature compiled target and controlled tests. Its source digest is separate from the reviewed worker revision. It cannot establish provenance for an arbitrary application checkout.

| Responsibility | Active owner | R6 boundary |
| --- | --- | --- |
| Bootstrap, dependency and execution protection | Trusted job and R3/R4 session | Same verified owner and receipt. [Session](../../../../tools/internal/ctestsession/lifetime.go) checks the requested revision, expanded source guard, live worker and capability. The worker marks the session lock close-on-exec before starting Make |
| Job scope and run ID | Caller and shell | Trusted job passes its original run and child environment before the sealed entry sanitizes its own PATH. R6 rejects contradictions. The fixture generates a fresh ID per request |
| Generation, preset identity and provisioning | Python, CMake, Conan | Unchanged build owner, real cache-only provision, configure and compile. Caller supplies an already provisioned root. R6 never provisions Go or Conan |
| Build exclusion | Python's configuration directory flock | Python acquires once, checks the build identity and transfers a duplicate of **that open file description**. Go keeps it through Make exit, evidence checks and publication |
| Native and Release selection | Python and shared ordered declarations | Typed Go vectors, [configured-suite validation](../../../../tools/internal/ctestadmission) and execution. Python still generates the exact Release regex |
| Inventory, freshness, CTest and completion | Shell, workflow and Python preflight | [Live process owner](../../../../tools/internal/cteststage/live_process.go) captures the original JSON, observes two real CTest children and waits separately for Make |
| Report and diagnostics | Python gate and shell | [Live stage](../../../../tools/internal/cteststage/live.go) uses the same in-process R4 admission, R5 ordering and [publication](../../../../tools/internal/ctestpublish) as authenticated replay |
| Remaining jobs | External orchestration | Lint, Xcode, layout, producer record and verification, independent references, trials, matched hosts and aggregate qualification retain their existing owners |
| Guest lifetime | [A1.EXEC.1](../../application-workloads/a1-exec1/README.md) and [BUILD.1-V](../../compilation-units/README.md) | No new supervisor. Tooling retirement, a released flock, a missing marker or a waited direct child cannot prove descendant settlement |

The candidate moves the nine CTest responsibilities from planning through publication in the controlled operation. It removes one Python report invocation per preset and the embedded Python preflight from that path. The Python build invocation remains, as do Python fixtures, Conan, independent observers and one filter invocation for Release. **Zero active Python callers have been retired.**

## Invocation and trust

Use the [sealed job protocol](../tool-r3/README.md#job-protocol) at the exact reviewed commit on native Darwin arm64. The reproducible entry is [the lab](lab.py) with [the sealed driver](live_corpus.py). A trusted caller keeps the job and capability private, supplies separate fresh physical event and publication destinations outside the checkout, records the child's output streams and retires through the same verified entry on all exits.

```sh
rc=0
"$entry" run "$job" "$owner" "$session" "$receipt" -- \
  --live-stage --scope "$scope" --run-id "$run" --evidence "$events" --revision "$revision" \
  <"$request" >"$stdout_log" 2>"$stderr_log" || rc=$?
"$entry" retire "$job" "$owner" "$session" "$receipt" || exit "$?"
exit "$rc"
```

* The reviewed job supplies a strict JSON object on stdin up to 1 MiB. `Source` names a private physical projection. `SourceSHA` is SHA-256 over sorted relative file names, NUL, lowercase content hashes and LF, excluding top-level `build/`. `Environment` is the original build environment as string pairs, including `FORGE_TEST_RUN_ID`, trusted PATH and explicit output locations. `ReleaseFilter` is empty except for Release. No completion, executable vector or report digest is an input. Unsealed binaries serve tests only.
* Scope is `dev`, `sanitize`, sequential `native` or `release`. Native uses Debug. Release uses Release. A standard root selects the named CTest preset. External roots use the exact physical test directory, output-on-failure and no-tests error. An exact `BUILD_DIR` must agree with the single selected preset. Unowned directories, aliases, unsupported transport characters, repeat/rerun and caller CTest overrides fail closed.
* The [R5 plan](../../../../tools/internal/cteststage/config.go) retains the 1–2147483647 worker range, empty default of one, supplied or local memory evidence, Release cache arguments, 1 MiB per passed and failed output, the matched native 900-second timeout and the quoted JUnit destination. Release checks the seven names in order and doubles the final dollar for Make. The plan compares the post-Make, post-shlex vector and applicable environment against the handoff. Only internally constructed vectors run.
* Trust covers the job, build inputs, environment, native tools, filesystem and exclusive cooperating writers. This is a local experiment, without isolation from malicious same-user writers, untrusted CMake programs or changes made and restored entirely between observations. The environment digest is retained in place of raw environment contents. The sealed checkout never receives a patched workflow.

## Ownership, evidence and failure ordering

1. The caller supplies the configuration directory. Go records its device and inode. Python checks both unsettled markers under its existing flock and creates an exclusive operation claim before configuration. The claim persists on uncertainty so reuse can be refused. Exclusion still comes from the original flock. The endpoint rejects contention without waiting.
2. After build and identity revalidation, Python sends the descriptor via `SCM_RIGHTS` on the private inherited socket, followed by one bounded envelope. The [receiver](../../../../tools/internal/cteststage/handoff.go) checks the claim, descriptor identity, physical directory, owner PID, environment, preset, configuration and arguments. The PID comes from the authenticated workflow endpoint. Python waits for the CTest result. Neither CTest child inherits the control socket or the tooling or build locks.
3. Go moves prior XML and JSON into a new private subdirectory under the build. It binds the generated CTest graph and cache and runs `--show-only=json-v1` with the same configuration and selection. It exclusively stores the exact original bytes up to 16 MiB. `Selection.ValidateConfigured` checks the independent 57 mandatory, 89 configured or seven Release expectations, expanded fixtures, scheduling, watchdogs and process vectors. Failure stops execution.
4. Go rechecks the lock, source, generated files and inventory and requires an absent report. It checks the resolved CTest program and hash, inherits the workflow's actual environment, forwards stdout and stderr and waits. The report identity comes from the completed write. Files must be regular, single-link, bounded and stable across identity and SHA-256 checks. The original XML and inventory remain available after rejection.
5. Python receives the observed child status. Go waits for the enclosing Make result and retains both, including negative signal numbers. A Make failure wins over diagnostics. A failed native execution can receive one diagnostic inspection and no oracle success. Failed Release returns before inspection. A successful execution can be followed by a separate failed oracle. The R4 parser sees bound bytes once, with no fact serialization or child admission. File and graph identities are checked again before accepting the result.
6. Each preset gets an exclusive event directory with `outcome.json`, process observations, hashes, stage results and phase durations. Native timing goes to that directory's `stages.tsv`. Release keeps the supplied timing file. Python emits configure and build records, Go emits CTest and the enclosing records. Stage outputs describe individual actions. The enclosing exit is authoritative, including status 5 for otherwise successful work with failed publication. Append-only sinks cannot roll back earlier records.
7. Go waits once per owned child. A lost Make owner cancels outstanding CTest work. A signal or owner loss can leave an external descendant alive. A missing or uncertain result requires preservation and a **fresh root**. Only an intact normal Make and CTest completion with unchanged evidence, no cancellation and no guest marker can clear the candidate claim. Failed admission alone does not imply a running producer. Keep these roots private to this experiment. The tracked production workflow has no knowledge of the candidate claim. No automatic cleanup, retry in a suspect root or cross-job reuse is supported.

## Next decision

Review the [interpreter correction](interpreter.md) separately. Then design one explicit post-build hook with the existing build owner, contingent on independent process retirement proof, a reviewed qualification closure and fresh producer evidence. Retire the disposable patch and fixture-only entry at that boundary. Keep R5 historical replay separate. No authority change, persistent adapter, hosted allocation, filter move or successor activation follows from this draft.
