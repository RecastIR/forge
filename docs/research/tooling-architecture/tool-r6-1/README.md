# TOOL.R6.1 · Exact Python registration for process tests

**Accepted for grouped CTest interpreter registration.**

[Selecting Python](../../../building.md#python-and-conan) · [Original R6 investigation](../tool-r6/interpreter.md) · [Qualification impact](qualification.md) · [Reproduction](replay.md)

The common candidate `926f4cf63af4954e0714babbeea0f9800341889c` includes [R6 implementation `7c2784c`](https://github.com/RecastIR/forge/commit/7c2784cf4134dda74d4d77e6b2f40eb7b1051729) and acceptance `5061a06ab4d19ac355ed034a204ee886ee0ddeb0`. The acceptance and common candidate share tree `94ffffe8c4139d11cedcac0de01c26eb5952a617`. Refreshed main `02fd39b6a05bc034179c6054aa9e26334de2f6ac` was already an ancestor. No reconciliation change was needed.

## Maintainer acceptance

On December 12, 2026, the maintainer accepted [TOOL.R6.1 at `5f4b7e0113c5ec768c197cf4f1af12dcf8af851d`](https://github.com/RecastIR/forge/commit/5f4b7e0113c5ec768c197cf4f1af12dcf8af851d) in [PR #123](https://github.com/RecastIR/forge/pull/123). Acceptance covers the [nested fixture correction and scoped configure-time check](#changes), reuse of the producer's existing `command_digest()` implementation, and the demonstrated [compatibility results](#local-registration-results) and [negative controls](#sensitivity-and-limitations).

The maintainer accepted the failed-reconfiguration limitation. A failed attempt can leave old CTest files beside a changed cache. **Require successful configuration before execution**, including a successful reconfigure after any failure. Preserve exact lexical command binding and the unchanged, independent runtime checks by the producer and consumer. A successful probe cannot guarantee that the launch environment will stay the same.

The maintainer accepted the [402-path prospective qualification assessment](qualification.md). Preserve all [13 inherited assertion failures and their attribution](qualification.md#regression-attribution), the additional changes in source identity for `tests/CMakeLists.txt` and `tests/integration/test_process_inventory.py`, and all historical qualification records at their original identities. The [integration handoff](qualification.md#toolr7-handoff) requires the probe and its dependencies in the applicable production source closure. Production qualification remains open.

Python and the independent verification owners retain authority. This acceptance authorizes no production Go authority transition, hosted allocation, successor activation or merge into main.

## Why the original registration failed

On the tested Mac the venv's `sys._base_executable` names the Cellar framework binary. Launching that spelling produces a child whose `sys.executable` names the Homebrew `opt` binary. Both identify the same file. CPython replaces the first original argument with a path inside `Python.app`. The [producer](../../../../tests/integration/process_execution.py#L187-L206) validates that particular transformation and hashes the child-visible launcher with the remaining original arguments. The [reader](../../../../tests/integration/process_inventory.py#L137-L150) compares this digest with the original CTest vector. A different launcher spelling therefore invalidates the receipt even when every subsequent argument agrees.

The [baseline capture](evidence/baseline.json) was taken on the common candidate before editing. The unchanged R6 observer names its historical comparator `2e8e43f` in the `r6` row. The assessment verifies all 26 of those file hashes against the candidate. The nested test passed under direct Python. Under the venv it stopped at `guest_process: wrong process producer, command or interval` in Sanitize. All five real Sanitize listings passed configured-inventory validation with 89 rows. The two incompatible launches each failed both receipt comparisons.

## Changes

* [Fixture `c425497`](../../../../tests/integration/test_process_inventory.py) registers the launching `sys.executable` for Sanitize. Dev and Release still use a freshly created venv, now with spaces and Unicode. The controlled framework case supplies the real producer digest to a synthetic terminal record. The reader accepts the launcher vector and rejects the same-file framework alias.
* [Implementation `8fccb4cb73252787a8698d6e520b68be67319c00`](../../../../tests/CMakeLists.txt#L744) invokes a [small probe](../../../../tests/integration/probe_process_interpreter.py) before either grouped test is added. The existing Python discovery result launches a `-B` script with a five-second timeout. The probe compares the unchanged producer's digest with the expected invocation. CMake requires both success and the exact UTF-8 response containing the selected spelling. Extra stdout is a failure. Changes to the probe or its two Python dependencies request regeneration.
* The probe result is never cached. A failed reconfigure can leave the earlier generated CTest files and a changed CMake cache. Treat that tree as unusable until a successful reconfigure. Runtime validation remains necessary because Python, the filesystem and the execution environment can change independently.

## Local registration results

Darwin arm64, macOS 26.7.3, Homebrew CPython 3.12.16, Conan 2.34.0 in cache-only mode, CMake/CTest 4.5.1 and LLVM 23.1.5. The [registration ledger](evidence/registration.json) records commands, child observations, digests and diagnostics. All paths were hashed before replacing local prefixes for publication.

| Selection in Sanitize Debug | Matching groups before | After |
| --- | ---: | --- |
| Explicit venv `bin/python` as in [native setup](../../../../.github/actions/native-setup/action.yml#L38-L42) | 2/2 | 2/2 |
| Automatic with active venv, `bin/python3.12` | 2/2 | 2/2 |
| Explicit Homebrew `opt` Python 3.12 | 2/2 | 2/2 |
| Explicit Cellar Python 3.12 framework | 0/2 | Configuration rejected |
| Automatic framework Python 3.15.2 with venv bin still on PATH and no active venv | 0/2 | Configuration rejected |

Reconfiguring the original compatible roots without restating the override preserved **every parsed CTest row**, including command vectors and all properties. Dev and Sanitize each retained 89 tests. Release retained 88 before filtering and seven with the existing Python-generated filter. All three register the process group with a 95-second watchdog. Dev and Sanitize additionally register managed with 65 seconds. Both keep the `pe_images` fixture, `guest_process` resource lock, working directory, skip code 77 and original products.

The [independent observer](registration.py) used a disposable source projection with the production CMake declarations. After listing it substituted only the workload file contents at the registered path, verified the exact vectors in an isolated CTest listing, and ran only those inert scripts. This preserves even the script argument. The older R6 baseline observer substituted a different script path and compared each probe against its own listing. Neither observer executes application products or publishes qualification receipts.

## Sensitivity and limitations

Of 26 configurations in the corrected matrix, 11 compatible selections produced 21 matching group digests. Fourteen failed at the intended check. The final successful configuration was the deliberate omission.

* Explicit Homebrew `opt` 3.15.2 and the venv with spaces and Unicode both passed. Changing a cached venv to direct Python passed. Changing it to the incompatible framework failed, as did the next configure without an override. Reselecting the verified venv recovered both groups. The check also rejected that framework on Dev and Release. Fresh failures produced no registration file. Failed reconfigurations left the previous file byte-identical.
* The consumer rejected a same-file spelling, an actual different interpreter, a changed group argument and a changed Forge product for each observed command. The framework override `PYTHONEXECUTABLE` failed even when both spellings agreed. Setting it only **after** a successful Dev configure also triggered the unchanged runtime producer rejection. The same-path `__PYVENV_LAUNCHER__` case passed through the Make workflow. Apple's Python 3.9.6 failed with the missing `sys.orig_argv` diagnostic.
* Launchers that passed discovery and then exited 42, returned extra or empty stdout, timed out or launched another Python all reached the new error. The omission restored only the original CMake file in the disposable tree. It admitted the previously rejected framework and reproduced **0/2** exact receipt matches. Restoring the check rejected it again.
* Testing-disabled Dev and lint had zero tests. Core-only had 63, runtime-only had eight with Python discovery disabled, and Xcode had 88 including its ungrouped process test. None acquired the grouped check. This is a local compatibility observation. Other Python builds and hosts need their own observations.

## Regression checks

The [check records](evidence/checks.json) summarize the [local commands](replay.md). The initial reproduction attempt pointed to an empty nested Conan cache and stopped before configuration. The rerun with the populated private cache supplied all baseline evidence.

| Area | Outcome at the implementation |
| --- | --- |
| Inventory and build | All 17 inventory tests passed separately on direct Python 3.12, its venv and direct 3.15. Eight focused build checks and the opt-in cache-only provisioning CTest passed |
| R4 and R5 | 40 shared selection controls, 128 exact direct and sealed comparisons, two summary failures as expected, 35 completed-stage comparisons, three preflight presets and 23 admission plus five stage omissions passed |
| R6 | Standard and external Dev, Sanitize and Release controlled runs, serial native, refusal and publication paths, retirement and continuation passed. The separate fault campaign passed 21 cases and detected eight compiled omissions |
| Repository | Full vendored Go module tests with Go 1.27.4, nine orchestration, 12 workspace and two reference-workspace tests passed. Formatting, actionlint and full clang-tidy on 157 units passed. The 2,310 warning lines matched the prior R6 run after checkout prefix removal |
| Qualification | Both validators passed. The two candidate suites retain the [13 inherited failed assertions](qualification.md#regression-attribution) |

The R6 miniature fixture generates its own CTest rows and required no edit. Its replay used the pinned source views. The production registration matrix independently tests the new configure boundary. No hosted run, native application campaign, Go authority transition, successor activation or change to guest retirement follows from these results.
