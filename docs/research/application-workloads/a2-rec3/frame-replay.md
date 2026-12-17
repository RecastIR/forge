# A2.REC.3b — Checks and replay

[Findings and store ledger](frame-stores.md) · [Original procedure](replay.md)

## Inputs and scope

Use the [original host profile, PE sizes and SHA-256 pins](replay.md#original-measurement-and-limits).
One ordinary M2 Max slot, serial compilation, one LLD thread and one
ThinLTO job. Use the existing LLVM 23.1.5 installation and private scratch
outside quarantines. Keep both PEs read-only and all raw captures private.
Every observer has a 30 s limit. No command here launches a PE.

Use the [setup block](replay.md#set-up-a-fresh-scratch-directory) with these
substitutions from `B=` through the tree checks. The working tree can also
be the documentation-only follow-up.

```bash
B=e75032f8127386b8f6c30de05502b47d4ed6c346
H=18918bf8f7f98518b04852fe622efb24ee34820f
export FORGE_STYLE_BASE="$B"
test "$(git rev-parse "$H~3")" = "$B"
test "$(git rev-parse "$B^{tree}")" = e9ab65ac1220e505a16152e09da1204dcaba471d
test "$(git rev-parse "$H^{tree}")" = 72614b26c49c38b824b3fe4522cee1da25ac7ce4
```

The [base #146](https://github.com/RecastIR/forge/pull/146) remained
`fab92031d5f4a6d3765a818e89fe86d8411b059b`, tree
`5e9df846534a93c2418b14cf4cc6da8c85668f2a`. Its [three input heads](../a2-int1/README.md#revisions-and-independent-review)
matched. `ed23fbad` introduces the proof and paired control. `cc8e2699`
adds edge and budget controls. `18918bf8` also checks a conflicting base.

## Rebuild the comparison

1. Use [both host observer blocks](replay.md#rebuild-both-pe-entry-observers).
   Replace the conditional addition of `lift/local_call` in the subshell
   with the following two lines. Keep the original binding observer and
   the checked supplementary report unchanged.

```bash
  core+=(lift/local_call)
  if [[ "$label" = head ]]; then core+=(lift/frame_store); fi
```

2. In [the observation block](replay.md#repeat-the-private-observations)
   substitute the following Debug arm. Keep the original Release checks
   and `assert sample == previous[image]`. The Debug diagnostic changes,
   while the complete callback and group streams must agree.

```python
        if debug:
            assert failure == b"failure lifting 15230 15478 15496 CALL64r 0 0"
            binding = b"resolved 110584 15230 15453 168904 msvcrt.dll atoi forge_rt_msvcrt_atoi "
            assert group.splitlines().count(binding + b"ReadOnlyInputsExceptErrno") == 1
            assert all(int(r.split()[1]) not in (0x3c5d, 0x1aa57) for r in events)
            assert all(int(r.split()[3]) != 0x1aa57 for r in rows[1:])
            assert all(int(r.split()[6]) != 0x1aa50 for r in rows if r.startswith("guest "))
            reason = (b"unknown store destination at 0x42a8" if label == "base" else
                      b"unproved returning call effects at 0x42a3")
            assert diag.rstrip().endswith(b"cannot prove writable pointer cell 0x1c1e0 from load 0x3c81: " + reason)
```

Every archived blob matched its Git object, 85 baseline and 87 candidate.
Dependency files identified 42 and 45 first-party inputs. The only new
ones are `frame_store.cpp`, its header and the existing `forge/process.h`
stack constants. That header matched on both trees. Only `local_call.cpp`,
`local_call.h` and `recovery.cpp` changed among shared compilation inputs.
The SDK's `SDKSettings.json` is a system dependency.

The first build used `cc8e2699`. The clean replay at `18918bf8` reproduced
all four host binaries and 32 captures byte for byte. The [previous
callback and group hashes](atoi-replay.md#repeat-the-entry-comparison)
still apply, including Debug group SHA-256
`68c9e31e533619424b8375ed749863bf2869801f649b27fad32914b622dee1e3`.
Each row below covers four invocations of the clean replay, two per
observer. A fresh parent measured each child with `time.monotonic()`
and `resource.getrusage(RUSAGE_CHILDREN)`.

| Observation | Wall (s) | CPU (s) | Peak child RSS (bytes) |
| --- | ---: | ---: | ---: |
| Previous Debug | 0.908 | 0.437 | 12,435,456 |
| Previous Release | 0.164 | 0.159 | 7,766,016 |
| Tested Debug | 0.953 | 0.494 | 12,550,144 |
| Tested Release | 0.164 | 0.159 | 7,847,936 |

The 16 runs took 2.189 s wall and 1.249 s child CPU. The longest
took less than 0.354 s. The two clean observer builds together took
46.50 s wall with a peak of 401,719,296 bytes (`/usr/bin/time -l`).
These local costs exclude the separate diagnostics, focused IR builds
and sanitizers.

## Inspect the work without changing discovery

Use disposable source copies. Keep every original return and exception.
As in the [previous graph check](atoi-replay.md#check-the-graph-counts),
log prefix visits and `Prefix::reject` before enqueue, and record the
decoded predecessors twice in the notifying pass. In
`GroupDiscovery::proveCell` inspect `call.rva == 0x3c88` immediately before
`proveLocalCall`. Inspect `main` again immediately after the first
`discoverReturns()` and before `recheckLocalCalls()`. For the second
snapshot reuse the same read-only `graph` lambda from `proveCell`.
Neither observation schedules, resumes, partitions or admits anything.

In the tested revision include `lift/frame_store.h` and
`llvm/Support/raw_ostream.h` plus `<cstdlib>`. At each snapshot, guarded by
`onImportBinding` and the presence of `main`, use this query loop.
Log `positions`, `edges`, `frame.rsp`, `frame.floor`, `frame.rbp`,
`start` and `end` at the containment test inside `FrameStores::check`.
Then move the `FrameStores` declaration above the loop for the shared
measurement. The checks use the encoded width and address.

```cpp
const auto &steps = staging.at(0x3b7e).cfg.steps();
for (uint32_t pc : {0x3b89u, 0x3b8cu, 0x3b95u, 0x3b9cu, 0x3ba4u, 0x3bacu,
                    0x3bb4u, 0x3c34u, 0x3c47u, 0x4295u, 0x42a8u}) {
    if (!steps.contains(pc)) {
        llvm::errs() << "@absent " << pc << '\n';
        continue;
    }

    const auto &store = steps.at(pc);
    const auto op = integerInstruction(store.opcode);
    if (!op || op->op != Op::Mov || op->form != Form::Store) {
        std::abort();
    }

    FrameStores frames{inputs, graph, instructions, operands};
    const auto why = frames.check(0x3b7e, store, op->width / 8);
    llvm::errs() << "@verdict " << pc << ' ' << why.value_or("proved") << '\n';
}
```

On the previous tree, a disposable wrapper inside `local_call.cpp`
called `interference(store, {0x1c1e0, 0x1c1e8}, module, inputs, instructions, operands)`
for each present store. Keep probes separate from logs of the unmodified
production calls. Recompile only the instrumented units and relink
against their matching archive. Run twice per revision and image.
Removing only the extra log lines reproduced the entire supplementary
stdout and stderr. Both clean builds reproduced the traces. The observation
block with the substitution above also reproduced all 32 captures. A
separate build of the query loop shown here returned 20 proofs and two
absent sites across the two Debug snapshots, with no queries in Release.

* Count every collected position, every newly queued return-search position,
  each predecessor, forward merge, incoming origin and return-search
  follow. Their sums matched the counters. Count repeated visits. For
  structure alone, visit each position once and count incoming edges with
  multiplicity, stopping at the specified endpoint. Ordered block edges
  and the independent inventory agreed. Both tables matched the file's
  signed offsets at `0x1f278` (119) and `0x1f454` (42).
* Debug made 37 local proofs **per pass**. Thirty demanded frame analysis
  with 35 store queries including five cache hits. They charged 2,575
  positions and 4,376 edge visits in total, at most 258 and 515 for one
  proof. Thirteen classified `0x42a8`. The initial and notification passes
  agreed. Together they charged 5,150 and 8,752. The separate probes
  are excluded. Release made zero such queries.
* All 37 Debug candidates still failed. Of 30 previous unknown-destination
  failures, 16 reached unproved call effects, eight lacked a frame, four
  lacked RBP and two exceeded a proven interval. Seven other candidates
  still lacked call effects. The changed deferred diagnostics left all
  staged origins and ordered records intact.

## Focused tests and CPU-D9

Run the [focused compiler and IR block](replay.md#check-recovery-and-unoptimized-ir)
with `,frame_store` appended after `integer,local_call` in the brace list.
Keep the ordinary, host ASan/UBSan and offline commands. For the previous
result, build the same subset from an isolated archive of `B` using its original
source list and contract. Supply the identical pair generated by
[`test_frame_loop_after_return`](../../../../tests/integration/test_local_call.py)
to that driver in `inspect` mode in separate scratch. Use `frame` for
the tested import case and `inspect` for the guest case.

| 3,584-byte synthetic PE | SHA-256 | Previous result at `0x1036` | Tested result |
| --- | --- | --- | --- |
| Certified `atoi` | `9c58210c77db69b2e52afa451f5931960e3a8b8a1deda881d0764afafb26a6df` | Unknown store at `0x1017` | Guest `0x103f` from load `0x102f`, continuation `0x1038`, nested `__iob_func` at `0x1046` |
| Recorded guest helper | `0ea19d25e44609e89d02a6b81715872992376e8c023051b526d63cbc6be1e351` | Unknown store at `0x1017` | Unproved returning call effects at `0x1012`. No guest target or nested binding published |

The implementation commit passed its 19 methods. All 26 final methods
passed in both ordinary and sanitized builds. Eight offline `Admission`
tests passed. The [contract driver](../../../../tests/unit/local_call.cpp)
verified unoptimized IR at `0x140000000` and `0x240000000`. The conversion
input, `atoi`, dword mark and EAX data writes, ECX = 2 and checked cell
load retain their order. The two writes use the same stack offset.
The 64-bit guard precedes slot and RSP writes. Flipping bit 32 selects
the control fault. A base of `0x70000000` separately fails with
`LIFT_IMAGE_MEMORY` for overlapping the stack.

The old unknown-RSP test now has positive evidence after a fixed SUB
at the outer entry. Its paired pivot to the actual cell must fail.
Controls include weak bounds on a nested entry, a bypassed reservation,
return-slot and one-byte boundary crossings, extreme displacements,
alias writes, indexes, image overlaps, lost definitions, entry backedges,
duplicate and late table paths, failed and recursive calls, revoked
bindings, IAT priority and independent exhaustion of both proof budgets.

[CPU-D9](../../../instruction-qualification.md#cpu-d9-instruction-support-pr-acceptance-gate)
assessment follows the [original scope](README.md#synthetic-proof-and-cpu-d9).
This adds source evidence for already decoded scalar MOV stores through
RBP or RSP. It changes no instruction form, semantics, address or operand
width, lowering, ABI, oracle, case association or reviewed claim. There
are no new form IDs to select. All 24 [gate selections](../../../../.github/workflows/ci.yml)
remain unchanged. Static IR and host tests supply no independent execution,
register, flag, fault or memory qualification.

## Quality and resource safety

Run the [configuration-only check](replay.md#check-recovery-and-unoptimized-ir).
It registered each changed C++ unit once and one `local_call_contract`
command with the selected tools and a 90 s CTest timeout. No CMake
target was built. Use the [tidy script and operand overlay](replay.md#check-formatting-ownership-and-targeted-lint)
with this explicit scope.

```bash
bash "$T/tidy.bash" compiler/src/lift/{frame_store,local_call,recovery}.cpp tests/unit/local_call.cpp
PYTHONPATH=cmake python3.12 -B -c 'import lint_scope as l; u=l.first_party_units(); print("ownership",len(l.ownership(u)),len(u))'
make format-check LLVM_CONFIG="$LLVM_CONFIG"
git diff --check
git diff --cached --check
git diff --check "$B" HEAD
```

Formatting, ownership (161/161), targeted lint and whitespace checks passed.
Of 88 advisory diagnostics, only the conventional `#pragma once` in the
new header is on an added line. No new function-size or complexity
warning remains. The existing signedness warning at `operands.cpp:179`
and [historical tooling provenance mismatch](replay.md#check-formatting-ownership-and-targeted-lint)
remain.

* Discovery owns the decoded steps, call resolutions and inputs. The
  stack-local proof borrows them synchronously through `CallerCFG`. Its
  worklists and maps own RVAs and values. Only a fully grounded slice
  can share facts within the current proof. A failed query, throw,
  graph change or replay cannot carry that cache into the next proof.
  Every walk is iterative. No host pointer becomes a guest address.
* [The stack reservation](../../../../compiler/src/lift/memory.cpp#L236-L266)
  and [return checks](../../../../compiler/src/lift/lift.cpp#L841-L882)
  remain authoritative. The proof consumes neither a saved guest value
  nor any post-recovery address facts. No new guest storage, write,
  permission, lifetime or callback policy. The IR checks borrow
  instructions from the live module and inspect the stored indices
  only after checking the GEP shape.
* ASan/UBSan instrumented the focused host compiler and contract driver.
  For additional coverage, rebuild the tested observer subset, both
  drivers and the disposable trace units with
  `-fsanitize=address,undefined -fno-omit-frame-pointer -fno-sanitize-recover=all`
  at compile and link. Use the same sanitizer environment and 30 s limit.
  All three host observers read each image twice. All 24 streams
  matched their ordinary counterparts. Prebuilt LLVM, the runtime and
  guest instructions were outside instrumentation. No allocation-failure
  or concurrency campaign ran.

Author self-review only. No provisioning, full build or full lint,
heavy allocation, native guest product, guest execution, hosted run,
Windows comparison or qualification. Frozen #129 and #133 stayed outside
the build. Failed #132, quarantines, execution holds, claims and
redistribution restrictions remain in force.
