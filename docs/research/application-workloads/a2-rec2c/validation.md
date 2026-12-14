# Development verification and open obligations

## Executed locally

macOS ARM64, Apple Clang 21.0.0, LLVM 23.1.5 and Python 3.12.16.
`P` names the provisioned interpreter, `LLVM_CONFIG` the pinned tool,
`PE` the private root and `T` the dedicated ignored scratch directory.
The shell had the pinned LLVM bin directory first on PATH.

```bash
export FORGE_STYLE_BASE=7f29434e5780cad7e36ef69deb12dcde00f3ceba
D=docs/research/application-workloads/a2-rec2c
T=build/tmp/rec2c
make format-check
git diff --check "$FORGE_STYLE_BASE"
for unit in compiler/src/lift/jump_table.cpp tests/unit/recovery.cpp; do
  /usr/bin/c++ -std=c++20 -fsyntax-only -stdlib=libc++ -Wall -Wextra -Wpedantic \
    -Wconversion -Wshadow -Icompiler/src -Iruntime/include \
    -isystem "$("$LLVM_CONFIG" --includedir)" "$unit"
done
cat tests/fixtures/jump.s tests/differential/fixtures/control_flow/jump_table.S |
  llvm-mc -triple=x86_64-pc-windows-msvc -filetype=obj -o "$T/jump.obj"
lld-link /threads:1 /nodefaultlib /timestamp:0 /entry:entry /subsystem:console \
  /export:entry /export:two_tables /export:table_budget /export:width_paths \
  /export:table_caller /export:case_caller /out:"$T/jump.exe" "$T/jump.obj"
llvm-objdump -d --x86-asm-syntax=intel "$T/jump.exe"
llvm-readobj --coff-exports "$T/jump.exe"
"$P" -B "$D/inventory.py" "$PE" | cmp - "$D/tables.csv"
"$P" -B tests/differential/qualification.py --base-ref "$FORGE_STYLE_BASE" --format json --structural-only
"$P" -B tests/differential/qualification.py --base-ref "$FORGE_STYLE_BASE" --format json
```

* Formatting passed after reflowing the C++ test. Diff whitespace and
  both serial syntax and warning checks passed without code generation.
  Reviewed the changed paths, alias views, ordered scheduling, scope of
  transient proofs, fatal diagnostics and original live dispatch.
* The SDK-free x64 Windows fixture assembled and cross-linked. SHA-256
  `9ff185e51783117252467e756d1abb1de5286297b08d21a163ffbdd60e1325bd`.
  Export RVAs were 0x1651 and 0x16f7. A local byte audit used
  `pe_layout.Layout`, linked exports and `struct.unpack_from` to
  compare 256 + 3 signed entries and four guard windows with independent
  offsets, branches, LEAs, saves and continuations. The audit extracted
  edit lists from the three test methods without invoking the CLI or
  harness. All 51 additional edits were distinct. Disassembling the
  changed windows with `llvm-mc --triple=x86_64-pc-windows-msvc --disassemble --show-inst`
  reached the intended JMP64r for each. The shifted-table control now
  adjusts all 41 complete entries so a bad earlier destination cannot
  mask truncation. This verifies inputs only.
* LLVM MC decoded the two private Release windows and the immediate
  boundary cases. Independent PE and historical trace replay reproduced
  all 403 CSV rows, SHA-256
  `611339108a231bb40a9a456b377afa386a7025df395130991314744923770678`.
  Python `-B -Werror` in-memory compilation of the changed Python and
  expansion of `observe.sources(Path.cwd())` matched all five sets of
  source anchors. The disposable observer was never built or invoked.
* Both offline qualification modes returned 0. The 32 forms had no
  validation failures, 29 observation contracts were unchanged and
  none required replacement review. This covers contract structure and
  historical applicability only. No new instruction form, baseline,
  service effect, observer association or activation follows.
* The corrected [control ledger](../a2-rec2b1/follow-up/controls.json)
  contains 31 originals, three CRT successors and 18 additions.
  The [omission ledger](../a2-rec2b1/follow-up/omissions.json) retains
  all 13 substitutions. Of its six source hashes only the unit suite
  changed. The correction's production, fixture and harness evidence
  retains its old producer. All historical results require their own
  [replay rules](../a2-rec2b1/history.md).

## Deferred checklist

The active resource reservation, stopped producer and two-task limit
exclude fresh builds, qualification campaigns and experiments here.
No marker was cleared. Run the following only with separate approval
on authorized resources.

1. Compare both clean revisions using the [static procedure](application.md#deferred-static-procedure).
   Capture all eight image, base and revision combinations. Resolve
   proof, diagnostic and boundary differences before further scope.
2. Rebuild the normal Dev and Sanitize owners. Run `make lint`, changed
   C++ style checks, fixtures and both expanded suites. Require
   `ctest --test-dir "$DEV" -R '^(fixtures|recovery_contract|guest_jump|guest_imports)$' --output-on-failure`
   and the corresponding Sanitize run with no skipped controls. Retain
   individual methods and failures. Focused runs cannot fill aggregate
   receipts.
3. With the clean Dev fixtures and `BUILD_ROOT` equal to the directory
   containing `dev`, follow the [F1 setup](../a2-rec2b1/follow-up/reproduce.md).
   Run `"$P" -B docs/research/application-workloads/a2-rec2b1/controls.py "$BUILD_ROOT/dev"`
   and `"$P" -B docs/research/application-workloads/a2-rec2b1/follow-up/omissions_followup.py`.
   Compare fresh image hashes, stages, both bases, provisional bindings,
   publications, prior-output preservation and all omission discriminators.
   Preserve initialization, overlap, effects, errno, revalidation, states,
   edges, grounding, activation, join, resume, restore and loss. Keep
   direct 257-edge acceptance and both saved-walk 256 boundaries.
4. Preserve [all native, differential and reference requirements](hosted.md).
   Include the service ABI, 34 saved refusals, saved dispatch modes,
   verified baseline/O2 controls, dynamic relocation and loader checks,
   approved tool and host identities, reference lifecycle and negative
   evidence. Reconcile prior A1 and A2 evidence using its original
   producers. No application execution, private PE publication, aggregate
   retry or new reference capture is part of this development task.

The implementation remains subject to compiler execution, integration
review, F2 and independent production qualification. Neither the input
audit nor old receipts establish the candidate's recovery behavior.
