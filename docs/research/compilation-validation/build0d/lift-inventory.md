# Lift CLI work on a complete success path

Expand the loops and helper calls in `tests/integration/test_functions.py`
at `ec2666f2`. A successful suite includes commands expected to reject.
Each `Case.report` includes an inspect. Each `diff.analyze` issues an inspect
and an analyze. Each `diff.lift` issues one lift. The unit of this table is
a Forge CLI invocation, excluding class/setup inspections, independent
`cmake` and LLVM processes, and path-dependent `recovery_contract` calls.
These source-derived counts describe a complete run.

| Method after test_ | Lift CLI | Analyze CLI | Inspect CLI |
| --- | ---: | ---: | ---: |
| Lift.atomic_publication | 3 | 0 | 0 |
| call_targets_and_callee_locations | 26 | 0 | 0 |
| cyclic_state_and_reachability | 136 | 0 | 0 |
| direct_call_to_linker_import_thunk | 1 | 0 | 0 |
| flag_missing_at_forward_join | 2 | 0 | 1 |
| function_relocation_intervals | 5 | 0 | 0 |
| guarded_readonly_callback | 10 | 0 | 0 |
| imported_call | 1 | 0 | 0 |
| inferred_leaf_boundaries_and_effects | 51 | 3 | 1 |
| json_diagnostics | 19 | 0 | 0 |
| json_usage_and_output_aliases | 9 | 1 | 1 |
| publication_at_name_max | 1 | 0 | 0 |
| publication_descriptor_transfer_failure | 1 | 0 | 0 |
| publication_in_percent_directory | 1 | 0 | 0 |
| reject_unsupported_and_unproven | 37 | 0 | 0 |
| relocated_callee_preserves_call_site | 3 | 0 | 0 |
| relocation_overlaps_instruction | 1 | 0 | 0 |
| signatureless_state_alignment | 1 | 0 | 0 |
| usage_and_invalid_rva | 12 | 1 | 1 |
| WritableCode.immutable_code_is_admitted | 6 | 0 | 0 |
| permissions_are_independent_evidence | 0 | 0 | 0 |
| specialized_writable_targets_through_independent_oracle | 8 | 8 | 8 |
| unsupported_relocation_keeps_its_diagnostic | 1 | 0 | 0 |
| writable_code_does_not_restrict_other_code_or_data | 1 | 0 | 0 |
| writable_code_is_rejected_on_every_path | 6 | 0 | 0 |
| writable_root_section_rejects_the_root | 1 | 0 | 0 |
| writable_target_diagnostics_through_independent_oracle | 12 | 12 | 12 |
| All bodies | 355 | 25 | 24 |

The cyclic-state method expands to 7 + 2 + 4 + 18 + 7 + 24 + 1 + 42 + 8 + 3
plus 2 + 11 + 5 + 2 invocations. In the NOP block, three spellings each use
five addresses for extension zero and seven reserved extensions. Three REX
spellings each add two cases. The length controls cover three through ten
bytes. The inferred-leaf test has 50 calls to its local lift helper and one
direct lift invocation. The call-targets test runs three direct invocations
and 23 calls of its diagnose helper. Repeated calls explicitly checking
reproducibility and every mutated or independently observed input stay
separate.

The first 19 cases account for 329 launches. The eight WritableCode bodies
account for 75. Add eight pristine inspections historically, one per case,
or one in the revised class setup. This changes 412 to 405. The 26 historical
completions already required 329 + 39 + 7 = 375. The last case originally
needed a further pristine inspection plus 36 CLI launches and oracle work.

## Independent caller checks

The following estimates assume the diagnostics and control flow defined by
these fixtures. `check_lift.py` exercises the five ordinary transfer shapes
on Linux with the existing differential unit fixtures. It substitutes the
unit disassembly and a successful dispatch-span process result. It checks
the actual Python decoder and helper request counts under those assumptions.
The specialized counts follow from source inspection.

| Rejected path | Decoder constructions | Recovery helper requests |
| --- | ---: | ---: |
| Ordinary selected root | 0 | 0 |
| Recorded direct call | 6 | 0 |
| Inferred direct call | 6 | 0 |
| LEA register call | 6 | 6 |
| Guarded-cell register call | 6 | 18 |
| Tail jump | 6 | 6 |
| Two specialized forward-table calls | 6 | 6 |
| Specialized import-thunk call | 3 | 0 |
| Specialized import-thunk tail jump | 3 | 3 |

For each non-root ordinary transfer, the rejected `diff.lift` parses the
failure once. The specific rejection check parses it and independently
resolves the transfer again. Altering the branch target costs one decode.
Omitting the target and substituting the function fail before a decode.
Contradicting the permission report costs another two decodes. This accounts
for six. Each specialized transfer needs just the initial parse and the
specific check, three decodes. `CallerTables.validate` returns early on the
direct cases, dispatches once on the register and tail paths, and adds two
pointer checks on the guarded-cell path.

Each `caller_decoder` runs CMake script mode and at least one
`llvm-objdump`. Nonlinear disassembly can request more. With both hosted
LLVM selectors present, `cmake/llvm.cmake` itself runs three
`llvm-config` queries and `cmake -E echo` per selection. Those descendants
are outside the Python launch count. The model therefore adds 42 CMake,
at least 42 disassembly and 39 helper requests to the Forge CLI totals.
It predicts 535 direct attempts before this change and 528 after it with
one disassembly per decoder. Of those, the last method alone accounts for
126 direct requests excluding setup. Neither a per-process cost nor a
completed launch count for the historical timeout follows from this model.

The revised diagnostic uses a process-local Python audit hook to count
direct `subprocess.Popen` attempts, including failed launches. It never
reads arguments or intercepts command execution. Starts and ends are
relative to the unittest run. Path records are cumulative since case start
and mark successful subtests. Case wall time includes setup and cleanup.
Child CPU is the change in the operating system's child user and system
CPU counters. Class setup lies outside the individual case timings but
inside the overall run. None of these counters establishes child ownership
or retirement. Existing command owners still enforce supervision and
cleanup.
