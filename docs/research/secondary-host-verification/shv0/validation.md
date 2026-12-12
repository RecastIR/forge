# Research method, receipts and limits

See the [baseline](baseline.md) for versions and archive pins. No runner was requested. All experiments ran locally on Linux x86-64. Existing hosted observations are historical. Research additions are confined to this directory.

## How to reproduce

Use a disposable clean checkout of `1cc33fb916ac36853261f6abcadfb2fb3136cd81`. Place the tools at the recorded paths or adjust absolute local paths consistently. Verify both upstream archive hashes. The original repository was shallow. Main history alone did not contain the pre-squash CPU.3e producer. For a complete replay make that object available with `git fetch origin b43a7c661fe509e428a76e63d3a5f15f6c14b603`. To observe E1's original history failure instead, start with a shallow checkout and no producer object.

Prepare the following context from the checkout root. The command block in each receipt starts after its limits and ends before the dated output. Review the recorded commands and prerequisites before running one. Use separate empty directories for repeated studies. These are historical receipts with embedded diagnostic source, not an execution service.

```sh
export PATH=/workspace/go/bin:/workspace/shv-tools/bin:$PATH
export LLVM_CONFIG=/workspace/llvm/bin/llvm-config
export PYTHONDONTWRITEBYTECODE=1
T=build/tmp/shv
R=docs/research
L=/workspace/llvm/bin
mkdir -p "$T"
```

For each trial its question, input choice, commands, wall and CPU limits and stop condition were recorded before execution. The default enclosing command was `time timeout SECONDS taskset -c 0-LAST bash -eo pipefail` with the context above. Each CTest invocation is a bounded sample that reports all its selected cases. Shell status reflects completion of the commands, independently of the observed guest outcomes. E2d used two bounded invocations outside the restrictive sandbox. No automatic retries. E1b and E2b–d isolate identified prerequisites or failure mechanisms. E5b, E5c and E6b narrow findings from earlier trials.

## Local results in execution order

| Receipt | Wall s | Result and interpretation |
|---|---:|---|
| [E1](evidence/E1.txt) | 1.994 | Failed, 3 pass and one error. The archive verified. Historical source was absent. |
| [E2](evidence/E2.txt) | 61.571 | Runtime-only Debug built. Seven of eight tests passed. Original `runtime_contract` aborted. Memory qualification passed in 27.63 s. |
| [E1b](evidence/E1b.txt) | 1.146 | After fetching the exact producer, the historical validator confirmed four failures and the O2 matches. |
| [E2b](evidence/E2b.txt) | 2.879 | A copy of the test logged the passing read-only pipe row followed by closed socket error 5 instead of 109. Original assertion still aborted. |
| [E2c](evidence/E2c.txt) | 0.046 | Minimal closed AF_UNIX socketpair send with MSG_NOSIGNAL returned EPERM under the sandbox. |
| [E2d](evidence/E2d.txt) | 0.882 | Same probe outside the sandbox returned EPIPE. Same original failed test binary passed in isolation. No clean eight-test rerun is claimed. |
| [E3](evidence/E3.txt) | 107.266 | 19/19 selected core-only CTests including fixture setup passed. 62 registered. LLVM discovery warned about missing libxml2 development files. Selected targets linked. |
| [E4](evidence/E4.txt) | 18.036 | Eight original object and stdout pairs matched. Four zero-count baseline guest observations remained failed. |
| [E5](evidence/E5.txt) | 6.155 | Four current fixture groups × six diagnostic arms. Four ordinary comparisons failed on baseline. See [attribution](discrepancies.md). |
| [E5b](evidence/E5b.txt) | 1.067 | Isolated RSI sensitivity. Verifier-clean native reduction returned unexpected 0 with llc -O2. |
| [E6](evidence/E6.txt) | 0.312 | Three target-C compilations and edge probes. Cross-compilation only for both ARM targets. |
| [E7](evidence/E7.txt) | 0.870 | Six objects, two linked x64 harnesses, six matching add results. No standalone translated program. |
| [E8](evidence/E8.txt) | 0.873 | A1 and CI.6b artifact comparisons. Tab-separated fields are family, groups, baseline line count and mismatching groups in baseline then O2. |
| [E5c](evidence/E5c.txt) | 0.263 | Concrete unchanged/changed controls discriminated. ARM objects exposed a risky comparison. |
| [E6b](evidence/E6b.txt) | 0.122 | All 376 words of local runtime implementation and target-C x64 probe matched. Both ARM contracts differed. |

[Output classification](../../../../runtime/src/platform/darwin/output.cpp#L10) maps EPERM to access denied and EPIPE to disconnected. The [test](../../../../tests/unit/runtime_console_process.cpp#L1496) and standalone control strongly implicate host execution restrictions. The minimal probe is a separate process, not a syscall trace of the runtime. Keep both environments visible. For a text-safe transcript, four carriage returns before line feeds in E2b are printed as literal `\r`. Restoring them yields SHA-256 `1c111ae1e7b8d3113ae347fbcc669236c7c6c8acbbb18877eea1af0cee8d1755`. The raw failure and compiler diagnostics are retained.

## Costs and exclusions

Sum of 16 timed intervals in 15 receipts is **203.482 wall seconds**, **335.166 user CPU seconds** and **54.708 system CPU seconds**. This excludes discovery, installation, waits between experiments, static analysis, report generation and publication. Up to three CPUs per trial. Working targets were 12 GiB memory and 20 GiB temporary storage. The cgroup provided 16 GiB memory. No separate peak RSS measurement or hard 12 GiB cap was available in these receipts. Sampled build and experiment files occupied about 1,045 MiB. Including local toolchains, compressed downloads and Go cache, the sampled total was around 14.3 GiB excluding checkout. No archive of duplicate binaries is committed.

Sandbox network access initially prevented Git and upstream package retrieval. Approved network provisioning supplied the checkout and tools. The first LLVM extraction failed on zstd's default window limit. After digest verification, decoding with `zstd --long=30 -dc` and extracting with `tar --strip-components=1` succeeded. These were setup failures. No experiment was repeated to improve a score.

No fresh ASan/UBSan campaign, Darwin execution, native Windows reference, Wine run, full CLI suite or Linux ARM64 run was attempted. The bounded observations cannot generalize to unobserved services, host kernels or other LLVM versions. [ARM64 review plan](roadmap.md) remains unexecuted.

## Document checks

- Compared the machine inventory to the E3 CTest JSON name set and actual log selection. Checked 35 dependency IDs, seven classifications, registration and manifest paths, suite references, selection counts, managed totals, ordinary rows and obligation totals. [Coverage reconstruction](coverage.md) identifies the retained producers.
- Replayed the [offline ledger](economics.md) with pinned Go, `GOPROXY=off`, `GOWORK=off` and `GOTOOLCHAIN=local`. `gofmt -l` produced no names, `go vet` passed, and `cmp` matched the retained TSV. A separate timed ledger replay took 12.240 wall seconds, 12.574 user and 5.168 system. Summing durations by runner label independently matched the published totals. The exploratory archive reader failure is recorded in economics.
- Checked relative document targets, staged whitespace, branch base and path confinement before publication. The CI-trigger review is independent of functional validation. All receipt outputs remain supplemental.
