# A2.REC.8 offline check — predictions, replay and observations

[Decision](README.md) · [Results](results.txt) · [Fixture](shared-ret.s) ·
[Shared-tail fixture](shared-tail.s) · [Driver](probe.cpp) · [Cases](cases.py)

## Question and predictions

When two callers with different live state share a helper and its single RET, what
in the helper's emitted body depends on who calls it?

These predictions were committed with the probe sources before the first run.
"Helper body" means the `forge_guest_<rva>` LLVM function printed by the probe.

| ID | Prediction | What a failure would mean |
| --- | --- | --- |
| P1 | The helper's block holding its RET is the same text in `ret-A`, `ret-B`, `ret-AB` and `ret-BA`. Each caller's own body carries its expected return VA and RSP. | Return authority is specialised inside the callee. The case for keeping the existing return path weakens. |
| P2 | Coupling control. `ret-A` passes a constant zero, so the helper loses the not-taken edge of its `JE`. `ret-AB` keeps both edges. | The comparison cannot detect a caller-derived fact. P1 and P3 would then show nothing. |
| P3 | With the same helper bytes and the same helper CFG, the body is byte-identical in `ret-B`, `ret-AB` and `ret-BA`. In the pointer family the store through a caller-supplied pointer may select a different memory route. No other difference appears. | Each extra difference is one more caller-derived fact a caller-independent entry must replace. Enough of them moves the choice toward a clean block lowering. |
| P4 | `undef-A` lifts. `undef-B` and `undef-AB` are refused at translation time for an undefined incoming R8. | Definedness would not be the admission rule the documents describe. |
| P5 | `tail-04` and `tail-40` are refused during recovery with "overlaps decoded function". `tail-0` and `tail-own` lift. | The shared-tail limit would lie somewhere other than exclusive ownership. |

Outcome mapping fixed in advance:

- P1 to P5 hold. Caller coupling is confined to proof inputs that can be listed.
  A caller-independent entry over the existing bodies is a bounded change.
- P3 fails. List each additional coupling and price it against a block lowering.
- P1 fails. Prefer a RET that reads its continuation from guest state.
- Blocked on an interface. Publish the minimal reproducer and keep the baseline.

## Replay

Environment of the recorded runs: macOS 26.7.3 on arm64, Apple clang 21.0.0
(clang-2100.5.3.3), Python 3.15.2 and the pinned LLVM 23.1.5 tools that
`make provision` installs under `build/tools/llvm-23.1.5`. Compiler sources are the
tree of `554f38bb9b7cf0e53107b781e3d4ddbbb1dfb761`.
`git diff --exit-code 554f38bb -- compiler cmake runtime tests` was clean on the study
branch. Everything runs serially from the repository root.

```bash
export R="$PWD" A=docs/research/application-workloads
mkdir -p "$R/build/tmp" && export T=$(mktemp -d "$R/build/tmp/a2-rec8-XXXXXXXX")
export LLVM_CONFIG="$R/build/tools/llvm-23.1.5/bin/llvm-config"
test "$("$LLVM_CONFIG" --version)" = 23.1.5
export L=$("$LLVM_CONFIG" --bindir)
export CXX=$(xcrun --sdk macosx --find clang++)
export SDKROOT=$(xcrun --sdk macosx --show-sdk-path)
export MACOSX_DEPLOYMENT_TARGET=$(sw_vers -productVersion | cut -d. -f1-2)
export OMP_NUM_THREADS=1 CMAKE_BUILD_PARALLEL_LEVEL=1 PYTHONDONTWRITEBYTECODE=1
bash "$A/a2-rec8/build.bash" > "$T/build.log" 2>&1
python3 "$A/a2-rec8/cases.py" "$T/probe/out/probe" "$L/llvm-mc" "$L/lld-link" \
  "$T/cases" > "$T/results.txt"
cmp "$T/results.txt" "$A/a2-rec8/results.txt"
```

A worktree without its own provisioned tools can point `LLVM_CONFIG` at another
checkout's `build/tools/llvm-23.1.5`. The recorded runs did that.

[`build.bash`](build.bash) is the focused recipe from
[A2.REC.3](../a2-rec3/replay.md) with the two A2.REC.5-Release amendments. It compiles
30 compiler units and [`probe.cpp`](probe.cpp) at `-O0` and links them with the static
LLVM libraries. It builds no CLI, runtime or output pipeline. The slowest compile step
took 2 s and the link 15 s. The build prints the one sign-conversion warning in
`operands.cpp` that #157 already records.

[`cases.py`](cases.py) assembles each variant with `llvm-mc`, links it with
`lld-link /timestamp:0`, runs the probe and prints digests, counts and diff statistics.
All 25 cases together take about 2 s. Each tool call has a 30 s limit. The probe calls
the real `generateExecutableIR` and `verifyLiftedIR` and prints the verified module.
**It never runs the emitted code.** The script writes the full bodies and diffs under
`$T/cases`. Four bodies are retained in [`emitted/`](emitted/).

| Check | Result |
| --- | --- |
| Focused build | Passed. Exit status 0 in both scratch directories. |
| First run, the 16 predicted cases | Passed as a run. Exit status 0. The raw output had SHA-256 `d46f2050d467eafdfd550fe1107aaa4b68185e03948c6faf24ef9585bf4cb57d`. [`first-run.txt`](first-run.txt) is that output with trailing spaces removed from five diff-context lines, SHA-256 `9dc1eed10357c766debaee4a5f648d34e69c1420324051ad758cd6b8bd8751da`. It prints every diff in full. |
| Extended run, 25 cases | Passed as a run. Exit status 0. [`results.txt`](results.txt), SHA-256 `68c0fea17fc543de59fae7e58d7edbe3c8ee60932e87e913d356e3a3d1bc6a4e`. |
| Replay in a second, clean scratch directory | Identical `results.txt`. The two probe binaries are also identical, SHA-256 `4cb27cf894a9de5838bf8275bc93eecf3a56e81af4053e009483563ab2c96e85`. |
| Guest execution, full build, hosted run | Not run. Out of scope for this study. |

## What was added after the first run

The first 16 cases are the ones the predictions name. They ran from the committed
state `6f5199b5`. Their PE, module and body digests are the same in
[`first-run.txt`](first-run.txt) and in the extended run.

The first run exposed one coupling the predictions did not name and one prediction
that was wrong. Nine cases were added to isolate them. They are observations, not
predictions, and they carry no advance commitment:

- `ret-Arun` and `ret-ArunB` give caller A a run-time argument. This separates edge
  pruning from every other effect of adding caller B.
- `marks-A`, `marks-Arun`, `marks-B`, `marks-AB`, `marks-BA` and `marks-ArunB` make the
  root save and restore RBX. That turns byte-origin tracking on in every variant.
- `undef-BA` swaps the call order of `undef-AB`.

The same change reduced the script's output from full diffs to digests, counts and
diff statistics. The fixture gained three substitution markers and no instruction.

## Observations against the predictions

Evidence class for every row: **emitted**. The facts are properties of LLVM IR that
passed `verifyLiftedIR`. No row is an observation of execution.

| ID | Verdict | Observation |
| --- | --- | --- |
| P1 | **Holds in substance. Fails as worded.** | The three helper variants that were counted (`ret-A`, `ret-AB`, `marks-AB`) address no stack byte or mark and compare nothing with a guest VA. The two retained ones end in six flag stores and `ret i1 true`. Caller A stores `0x140001025` with return marks, calls `@forge_guest_1000(ptr %context)`, then compares RSP, the slot and its marks. Caller B does the same with `0x14000103c`. The wording failed because `ret-A` has no block at the RET label at all (P2 pruned its only predecessor edge), and because the origin mode adds four register-mark checks, each with a failing return, to the helper. |
| P2 | **Holds.** | With a constant zero argument the helper has two blocks and no conditional branch. With a run-time argument or a second caller it has four blocks and one. **The pruned body carries no run-time check of the constant it relied on.** Its only native return is `ret i1 true`. |
| P3 | **Fails. One more coupling exists.** | `ret-B`, `ret-AB`, `ret-BA` and `ret-ArunB` give one helper digest, as predicted. But `ret-Arun` differs from `marks-Arun` by 120 removed and 198 added lines with identical helper bytes, CFG and callers. The difference is the group-wide byte-origin mode. Caller B's `PUSH RBX` turns it on for every body in the group. With that mode held on, the helper is one digest (`77d30ffe345cdd85`) across nine caller-set variants. The memory-route coupling appeared as predicted: zero resolver calls when every caller passes a stack pointer, one image and one process resolver call when any caller passes an image pointer. |
| P4 | **Holds for `undef-B`. Wrong for `undef-AB`.** | `undef-B` and `undef-BA` are refused with `LIFT_UNDEFINED_REGISTER` at the helper's `ADD`. `undef-AB` lifts. Caller A runs first and leaves R8 defined, and nothing between the two calls clears it. Definedness is path-sensitive through call summaries. It is still decided at translation time. |
| P5 | **Holds.** | `tail-04` and `tail-40` are refused in leaf recovery with "candidate overlaps decoded function". `tail-0` and `tail-own` lift. No lowering ran for the refused pair. |

Applying the outcome mapping: **P3 failed, so every additional coupling is listed and
priced.** The [decision record](README.md#what-couples-a-body-to-its-callers) does that.
The check itself found one addition, a compile-time mode switch. With that mode on,
the helper has one digest in nine variants. A source read after the run found seven
more couplings of the same kind that no case exercises. They are listed with the rest.

## Controls

- **Positive control for the comparison.** P2 shows that the digest comparison detects
  a caller-derived fact. Without it, the identical digests in P3 would prove nothing.
- **Negative control for return authority.** The caller bodies contain exactly the
  stack and guest-VA comparisons that are absent from the helper. The counter can
  therefore see them where they exist.
- **Order control.** `ret-AB` against `ret-BA`, and `marks-AB` against `marks-BA`,
  give the same helper and caller bodies. Only the root differs.
- **Refusal controls.** `undef-B` and `tail-04` fail with the expected structured
  codes. The probe exits 1 on an `InspectionError` and 2 on anything else. No case
  returned 2.

## Limits

- Two small synthetic families. Thirty-one instructions at most. No application bytes.
- Emitted IR only. Nothing shows that the bodies behave correctly when run.
- The probe varies the caller set, call order, one constant, one pointer class, one
  undefined register and one nonvolatile save. Couplings outside those axes would not
  show. The [decision record](README.md#what-couples-a-body-to-its-callers) lists the
  ones that were read in the source and not exercised here.
- Digests cover the printed function text. A difference in global data or declarations
  shows only in the module digest.
- One host and one toolchain. The fixture bytes come from the pinned `llvm-mc` and
  `lld-link`. Body digests depend on LLVM's value numbering and can change with any
  compiler change.
