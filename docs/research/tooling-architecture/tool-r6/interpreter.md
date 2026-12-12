# Sanitize interpreter registration

**Disposition for R6.** Keep the exact command digest comparison and run the live controls with the explicit Python 3.12 venv launcher. The mismatch can occur in production registration as well as in the nested fixture. The proposed correction below needs separate review.

[Independent observer](interpreter.py) · [Captured commands, process observations and source hashes](evidence/interpreter.json) · [R5 finding](../tool-r5/validation.md#interpreter-registration-corrective-obligation)

## Where the spelling changes

The [nested Sanitize case](../../../../tests/integration/test_process_inventory.py#L220-L247) registers `sys._base_executable`. In this Homebrew 3.12.16 venv that is the versioned Cellar framework path. The launched interpreter reports the Homebrew `opt` path in `sys.executable`. Both paths identify the same file. The [producer](../../../../tests/integration/process_execution.py#L187-L206) accepts a narrowly checked Darwin framework launch through `Python.app` in `sys.orig_argv[0]` and hashes `sys.executable` with the remaining arguments. The [consumer](../../../../tests/integration/process_inventory.py#L137-L150) compares against the original lexical CTest command. The spellings already differ before admission.

The unchanged [R5 observer](../tool-r5/environment.py) ran `CommandInvocation.test_ctest_producer_and_consumer` at integrated main `137e807`, R5 acceptance `016ab9f` and the R6 reconciliation `2e8e43f`. Direct Homebrew Python passed at each revision. The venv failed at each revision with the same Sanitize command mismatch. The fixture stops on the first failing process receipt. The [build_config suite](../../../../tests/integration/test_build.py#L290-L292) also invokes this nested test.

## Independent registration controls

Production [CMake discovery](../../../../tests/CMakeLists.txt#L441) supplies `Python3_EXECUTABLE` to [both registered groups](../../../../tests/CMakeLists.txt#L743-L752). Five fresh external Sanitize Debug roots each used cache-only Conan 2.34.0, LLVM 23.1.5 and CMake/CTest 4.5.1 on native Darwin arm64. Each actual `--show-only=json-v1` inventory had 89 tests and passed Python configured-command validation.

| Selection | CTest launcher | Child-visible spelling | Matching process and managed digests |
| --- | --- | --- | --- |
| [Explicit venv](../../../../.github/actions/native-setup/action.yml#L38-L42) | `$VENV/bin/python` | Same | 2 of 2 |
| [Active venv](../../../building.md#python-and-conan), automatic | `$VENV/bin/python3.12` | Same | 2 of 2 |
| Explicit Homebrew 3.12.16 | `/opt/homebrew/opt/python@3.12/bin/python3.12` | Same | 2 of 2 |
| Explicit venv base | Cellar 3.12.16 framework `bin/python3.12` | `/opt/homebrew/opt/python@3.12/bin/python3.12` | 0 of 2 |
| No override or active venv, venv bin still on PATH | Homebrew Frameworks 3.15 `bin/python3.15` | `/opt/homebrew/opt/python@3.15/bin/python3.15` | 0 of 2 |

Each independent CTest probe preserved the registered interpreter, `-B`, group and product arguments, replacing only the script with an inert observer. It checked its own registration before launch. All ten children reported matching arguments after the launcher. The digest comparison uses each probe's own exact command. The ledger separately retains the original registration and its digest. No original guest test or application binary was executed.

Ten synthetic consumer controls accepted the observed child spelling. Each rejected a different launcher spelling for the **same file** and a changed Forge product, giving 20 adverse checks. Same-file comparisons are diagnostic only. These are local observations of the listed environments. No hosted or application qualification follows.

## Corrective proposal for separate review

1. For the nested fixture, register the launching Python's `sys.executable` for Sanitize. Exercise the direct Homebrew and supported venv cases. Keep an adverse framework-alias case, the existing launcher identity checks and the changed-product controls.
2. For production, propose a configure-time check of the chosen interpreter's child-visible spelling for the affected CTest groups. Reject an incompatible absolute selection with the exact observed paths and instructions to select a verified venv via `-DPython3_EXECUTABLE`. Do not silently retarget the interpreter. Review how this affects explicit selections, automatic discovery and existing build caches before changing registration.
3. Repeat the controls on the actual supported hosts and reassess the qualification source bindings before any change. Preserve both producer and consumer comparison rules. R6 changes neither contract.

## Reproduction

Use the R6 checkout root and set `I` and `R5` to physical checkouts of the exact revisions above. Supply `OUT` as a private external directory, `CONAN_HOME` as a separate writable copy of the populated cache, `LLVM_CONFIG` for the complete LLVM 23.1.5 distribution, and `VIRTUAL_ENV` for the pinned build-tools venv. Export all six variables. The script checks the listed source hashes against Git before and after running. It keeps registrations, probe files and logs in a fresh directory beneath `OUT`.

```sh
export DIRECT=/opt/homebrew/opt/python@3.12/bin/python3.12
"$VIRTUAL_ENV/bin/python" -B docs/research/tooling-architecture/tool-r6/interpreter.py \
  > "$OUT/interpreter.json"
```

The ledger abbreviates local prefixes as `$SOURCE`, `$WORK`, `$LLVM` and `$VENV` after hashing the actual bytes. Fresh roots change absolute paths and raw digests. Compare each run against its own original registration.
