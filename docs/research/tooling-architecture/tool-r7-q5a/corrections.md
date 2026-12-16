# Q5a.1 · Command and jump-table corrections

The [reviewed head](https://github.com/RecastIR/forge/commit/bf649a99745becc64e1d773bcfe7d8e3ccbe6ad5)
remains reproducible with its own reader. Rebuild every commitment through
[the pilot](pilot-detail.md) before applying [this projection](corrections.py).
[The correction ledger](corrections.json) binds each old and new expansion,
directory counts, closure IDs, table hashes and eight additional controls.
Keep all earlier control identities and first rejection rules.

## F1 · Working directory

Use the registered driver's `WORKING_DIRECTORY` for the driver and its
children, including attached helper lanes. A temporary workspace owns
files. It changes the process directory only at an explicit override.
The following audit uses the [parent sources](https://github.com/RecastIR/forge/tree/7f29434e5780cad7e36ef69deb12dcde00f3ceba/tests/integration)
and the [successor](https://github.com/RecastIR/forge/blob/8da7ecec4be7d65317f6ddd6ac00d7afc1a59e20/tests/integration/test_jump.py).

| Scope | Source rule and changes per selected stream |
| --- | --- |
| Saved dispatch | `saved_import.assemble` passes `cwd=work` for two libraries and 15 assembly/link pairs. The 284 other calls, including `Workspace.program`, inherit the registered directory. The 316 commands and all occurrence IDs stay fixed. |
| Imports | 21 setup inspections and 34 inspection/refusal pairs inherit the driver. The 70 saved assembly helpers keep their workspace. The attached calls already inherit. |
| Service ABI, ordinary and managed process | 196, 623 and 278 calls inherit respectively. Three managed Git reads pass the source directory. Ordinary `git -C` keeps its inherited process directory. |
| Other executable, stack, image, behavior and lift | Already inherited. Preserve the 20 explicit deployment-directory calls per full executable stream. The separate stricmp assembly helper passes absolute operands. |
| Successor | All 87 additional calls inherit. Bind the temporary image, IR, object and executable paths to the driver's absolute synthetic workspace. |
| Outside CTest | The [comparison](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/docs/research/application-workloads/a2-rec2b1/follow-up/reproduce.md) runs from the checkout. Eight original-binding calls use `/source`. The 14 native Windows integer/workspace calls inherit `C:/source` from the workflow via `imul.capture` and `crt_streams.launch`. Use the configuration-specific absolute binary in both lifecycle copies. Keep the pilot's explicit root and differential owner and execution directories. |

Reject the old workspace at parent `dev/native_executable#1057` and the
inherited directory at witness assembly `#6`. Each mutation must be caught
at `request.cwd` even after resealing. Keep the earlier sibling mutation.

## F2 · Build, test and command completion

The [wrapper](https://github.com/RecastIR/forge/blob/7f29434e5780cad7e36ef69deb12dcde00f3ceba/cmake/workflow.py)
builds before testing and propagates CTest failure to the Make recipe.
Keep `registration#0` as the logical build-ready publication for Make.
Xcode Release retains a physical CMake build and a separate logical
`xcode-test` request. The logical boundary binds the enclosing argv digest.
The selected suite completions precede `ctest#0`, which owns the test result
and XML. The new `ctest#1` closes the enclosing invocation and carries
its only physical receipt. It does not launch another test. All previous
consumers of `ctest#0` must also wait for `ctest#1`.

A driver watchdog requires failed XML, CTest exit 8 and a failed summary.
The controlled Make failure status is 2, a simulation choice distinct from
the wrapper's exit 8. The direct Xcode Release CTest would return 8.
Both primary and retirement must match. Without a watchdog both are zero.
The driver cleanup remains −9. Only a coherent failure is complete and
semantically failed. Contradictory receipts remain incomplete. This
projection does not model a new hosted failure branch or change history.

## F3 · Successor table

Decode the bounded literal lists, concatenation and repetition in
`JumpTables.test_byte_switch`. Encode all 256 signed differences from the
synthetic table RVA to the synthetic root plus each destination. Keep the
same 1,024 bytes at both load bases and in both simulated variants until
corruption. Zero just the first word. Slot 41 must still target root + 96.
Keep the original independently calculated return vectors and trap oracles.
The relocated C12 case changes slot 41 of the damaged IR and reseals its
descriptor. Require `file.content` at its owner. This exercises a simulated
table and carries no native execution credit.
