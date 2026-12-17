# A2.REC.3a — Checks and replay

[Decision and remaining requirements](atoi.md) · [Original procedure](replay.md)

## Repeat the entry comparison

Use the [original host profile, input hashes and safety limits](replay.md#original-measurement-and-limits).
Use one ordinary slot, a fresh private directory and existing tools.
Quarantines stay excluded. Keep both PEs read-only and keep all raw
results private. Each observer had a 30-second limit. Both revisions
descend from [#146](https://github.com/RecastIR/forge/pull/146) at
`fab92031d5f4a6d3765a818e89fe86d8411b059b`. Its three
[input pins](../a2-int1/README.md#revisions-and-independent-review)
matched. The conversion implementation is unchanged from #145.

1. From the candidate source tree or its documentation-only child, use
   [the setup block](replay.md#set-up-a-fresh-scratch-directory). Replace the
   lines from `B=` through the two tree checks with the following.

```bash
B=a9bb72f80d12cb50c8a89451b5daa2da6dbd51aa
H=79a5ad309bd2c5e4ad8620f4989209c98cf88533
export FORGE_STYLE_BASE="$B"
test "$(git rev-parse "$H^")" = "$B"
test "$(git rev-parse "$B^{tree}")" = 0a317cc6a75f6a4a2632331f293bd090f71548de
test "$(git rev-parse "$H^{tree}")" = 98148f491d3e4398d67df882a335cf2f4b79d1d0
```

2. Use [both observer build blocks](replay.md#rebuild-both-pe-entry-observers).
   Inside the subshell for each revision replace the conditional addition
   of `lift/local_call` with unconditional `core+=(lift/local_call)`.
   Each archive matched 85 Git blobs. Dependency files identified 42
   first-party inputs per revision. Only `runtime/include/forge/service_signature.h`
   differed. Comparing all fields of the 48 compiled services found a single
   change, index 45’s returning effects. Both images still have 35 service
   matches, five data matches and 34 unmatched imports across 74 eager slots.
3. In [the private observation block](replay.md#repeat-the-private-observations)
   replace the `if debug:` arm through the line before its `else:` with
   this check. Retain the Release branch and the common checks.

```python
        if debug:
            assert failure == b"failure lifting 15230 15478 15496 CALL64r 0 0"
            binding = b"resolved 110584 15230 15453 168904 msvcrt.dll atoi forge_rt_msvcrt_atoi "
            old, new = binding + b"other", binding + b"ReadOnlyInputsExceptErrno"
            assert group.splitlines().count(old if label == "base" else new) == 1
            assert all(int(r.split()[1]) not in (0x3c5d, 0x1aa57) for r in events)
            assert all(int(r.split()[3]) != 0x1aa57 for r in rows[1:])
            assert all(int(r.split()[6]) != 0x1aa50 for r in rows if r.startswith("guest "))
            reason = (b"unproved returning call effects at 0x3c5d" if label == "base" else
                      b"unknown store destination at 0x42a8")
            assert diag.rstrip().endswith(b"cannot prove writable pointer cell 0x1c1e0 from load 0x3c81: " + reason)
```

4. Replace the final indented `assert sample == previous[image]` with the
   following. This requires an exact one-row delta in Debug.

```python
            if debug:
                before, prior, _ = previous[image]
                assert sample == (before, prior.replace(old, new, 1), None)
            else:
                assert sample == previous[image]
```

The previous head reproduced the [published callback and group hashes](replay.md#original-measurement-and-limits).
Only the Debug group hash changed among those four SHA-256 values, to
`68c9e31e533619424b8375ed749863bf2869801f649b27fad32914b622dee1e3`.
Both observers repeated byte for byte per revision and image. A fresh
build reproduced all four binaries and all 32 output streams.
The first 16 observations took 3.293 s wall, 1.240 s child CPU and at most
12,435,456 bytes child RSS. The longest took under 1.264 s. These are
local costs, excluding builds, replay and diagnostics.

## Check the graph counts

In disposable copies only, log `Prefix::reject` with the rejecting RVA,
`seen.size()` and `edges`. During the notifying pass, enumerate
`RecordedCFG::steps()` and `predecessors` in `proveCell` for `0x3c88`,
then again for `main` after the initial `discoverReturns()`. Record
staged origins, direct targets, import returns, RETs and deferred errors.
In `onFailure`, compare each function’s graph and call map. Preserve every
exception, including later failures. Never insert an edge or resume
decoding to collect data. Two runs per image and revision gave identical
traces. Removing the extra lines reproduced the unmodified report and error.

Walk backward from `0x3c81`, counting the seed and visiting each position
once. Count every incoming edge even to a seen position. Cross-check
against consecutive block steps and each ordered successor of the last step.
The [Debug inventory](../a2-1/inventory.md#reading-the-instruction-and-transfer-ledgers)
independently reproduced the final 282 positions and 318 edges using
`[0x3b7e,0x42b5)`, both conditional arms, ordered table entries, ordinary
fallthrough and continuations of direct and IAT-load calls except `exit`.
Give initial accessor candidates no successor in this projection.
Both switch tables matched the signed file offsets entry by entry.

## Focused verification and resource safety

* Run the [runtime-only targets and selected drivers](../a2-int1/README.md#bounded-reproduction)
  in separate Release and Debug directories. Run the linked recipe in
  a subshell with a fresh `T` for each mode to keep its `B` and paths
  separate from the compiler replay. Use `--parallel 1`, CTest
  `-j1 --timeout 30` and 30 s per driver. For Debug enable
  `-DFORGE_ENABLE_SANITIZERS=ON` and compile and link the drivers with
  `-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer`.
  The four runtime CTests and the process, memory and parameter-charge
  drivers passed in both modes. The process owns the parameter and image
  backing. The invocation borrows them synchronously. Tests cover nested
  occurrence isolation, aliases, unchanged image bytes and stack marks,
  permission, null, address wrap, failed publication and the last permitted
  and first excessive scan byte. The opt-in adds no runtime allocation or borrow.
* The [managed observer](../../../../tests/integration/crt_integers.py)
  (`managed` only) passed 144 expectations and eight corruption controls
  per mode. Both 17,280-byte streams matched [A2.INT.1](../a2-int1/README.md).
  The ARM64 C probe kept all 55 declarations and 24 layouts. Only digest
  words 2–5 of 376 changed. Both archive pairs carry the new digest in
  every member (35 runtime, 3 startup) and the two public records. Rebuild
  matching archives even though the C ABI is unchanged.
* Run [the focused compiler block](replay.md#check-recovery-and-unoptimized-ir).
  All 18 synthetic tests passed normally and with ASan/UBSan, including the
  two-base IR control, overlapping store and late edge. The original and
  updated tests generated the same 3,584-byte `atoi` PE
  (`36a4e1d30c3bd14135725596face9feb91cba10e528cb84ac0dcf1049f8af4da`).
  The previous head refused `0x1022` on effects at `0x100b`. The candidate
  recovered the load at `0x101b`, body at `0x1029`, continuation at
  `0x1024` and nested `__iob_func` at `0x1030`. The matched `strlen`
  fixture refused on both revisions without a guest record.
* The sanitizer runs exercised the instrumented runtime and selected host
  drivers, plus the focused compiler units and contract driver. The
  analysis owns the image. Diagnostic views borrow discovery state only
  while live. Prebuilt LLVM, PE-entry observers and guest code were outside
  sanitizer coverage. No allocation-failure or concurrent-writer campaign.
* Eight offline admission tests, [formatting, ownership](replay.md#check-formatting-ownership-and-targeted-lint)
  (160 units), targeted lint and `git diff --check` passed. Use the existing
  overlay with the six units below.
  All 129 advisories fell outside changed C++ lines. The existing
  `operands.cpp:179` signedness warning remains.

```bash
bash "$T/tidy.bash" runtime/src/compat/crt/msvcrt.cpp \
  tests/unit/{runtime_process,runtime_memory}.cpp \
  compiler/src/lift/{local_call,recovery}.cpp tests/unit/local_call.cpp
```

Author self-review only. No provisioning, full build or full lint, guest
execution, native guest product, heavy allocation, hosted run, Windows
comparison or qualification. No instruction form, gate, claim or
redistribution change. Frozen #129 and #133 stayed outside the build.
Failed #132, the [historical provenance mismatch](replay.md#check-formatting-ownership-and-targeted-lint),
quarantines and all holds remain in force.
