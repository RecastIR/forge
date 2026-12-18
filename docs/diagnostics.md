# Forge reports and diagnostics

Inspection and function analysis emit reports to stdout. Lift emits its
diagnostic or executable readiness report on stderr. See the
[CLI reference](cli-reference.md#output-and-exit-codes) for exit status and
argument errors.

## Inspection report

Default text shows section layouts and counts for each metadata table and
dependency status. Use `--verbose` for individual symbols, relocation entries,
exception ranges, callbacks, resolution edges, and search paths. With `--format
json`, stdout contains one schema-v1 document for a completed inspection.
Human-readable diagnostics go to stderr.

- `schema_version` is the integer `1`. `inspection.root_module` indexes `modules`. Each physical module records its first-discovered canonical path, binary metadata, sections, imports, exports, relocations, TLS, and exceptions. Absent TLS and exception directories are `null`. Empty tables use arrays.
- Fields ending in `_rva` are relative virtual addresses. VA and RVA fields are hexadecimal strings. File offsets and sizes are integers in bytes. Relocation types use PE numeric codes.
- `dependencies` retains one edge per import descriptor for each distinct importing directory. `importer` and `importer_directory` identify the source, and `import_index` indexes that module’s `imports`. A resolved edge’s `target_module` and `target_directory` identify the source of its outgoing edges. `path` preserves the selected filename, and `search_directory` records where Forge found it.
- `diagnostics` associates stable codes with dependency indices. `summary` counts edges by status across all importing directories. Paths are absolute. The same files, locations, and search order produce byte-identical JSON.

## Function analysis report

`analyze --functions --format json` writes a schema-v1 object with
`functions`, `unknown_executable_ranges`, and `diagnostics` alongside the
integer `schema_version`. Function rows are sorted by start RVA, end RVA,
unwind RVA, and original record index.

Each row includes `start_rva`, `end_rva`, `unwind_rva`, `source`
(`exception_directory`), `record_indices`, `status`, `liftable`, `size` in
bytes or null, `contains_entry_point`, and `contains_tls_callback`. Optional
fields describe the unwind version, a chained fragment, and a DWARF name and
location. Unknown executable ranges contain the start and exclusive end
RVAs. Diagnostic rows include `code`, `severity`, `message`, and
`record_indices`. See [function discovery](inspection.md#function-discovery)
for how those rows and findings are produced.

## Function lift diagnostics

For a handled function lift failure, `--diagnostics-format json` writes
one UTF-8 JSON object followed by LF to stderr. For usage errors and output
alias handling, see the [CLI reference](cli-reference.md#output-and-exit-codes).

```json
{"schema_version":1,"stage":"lifting","category":"unsupported","code":"LIFT_UNSUPPORTED_INSTRUCTION","message":"0x1003: PUSH64rmm [ff31]: unsupported instruction or operand form","context":{"input":"example.exe","entry_rva":"0x1000","end_rva":"0x1007","signature":"register-state","block_rva":"0x1000","instruction_rva":"0x1003","opcode":"PUSH64rmm","bytes":"ff31","file_offset":1027}}
```

The envelope contains integer `schema_version` 1 and string fields
`stage`, `category`, `code`, and `message`. Classify failures by the stage,
category, and code together. Paths and messages are rendered as valid UTF-8.

The function lift `context` includes `input` as supplied, the requested
`entry_rva`, and `signature` (the declared wrapper or `register-state`).
If known, `end_rva` is the exclusive end of the external entry. The
instruction can belong to another function.

| Context | Fields |
| --- | --- |
| Instruction | `block_rva`, `instruction_rva`, LLVM MC `opcode`, lowercase hex `bytes` (the available prefix on decode error), and byte `file_offset` from the instruction’s own section. |
| Call path | `function_rva` for the failing nested function. `caller_rva` and `call_site_rva` can identify the call that reached a candidate or callback. `initializer_target_rva` or `termination_target_rva` can identify the callback target. A failure inside an initializer retains its own instruction and any inner import identity. |
| Branch | `branch_target` is a signed integer for the computed image-relative destination before range checking. For a failure at a direct call to an import thunk, it identifies that thunk. Recovered table failures can include table bounds, entry index, and target details. |
| Pointer-table call | `table_header_rva` names a reverse table. `table_first_rva` and `table_last_rva` bound a forward range or a cursor walk's read span, and `pointer_load_rva` names the slot load. A cursor walk adds `cursor_cell_rva` and, once its span validates, `terminator_rva`. A returning walk also has `next_pointer_load_rva`. Before the span validates, a cursor failure names only the cell and load. `table_target_rva` identifies the admitted target whose recovery failed. |
| Import | `iat_slot_rva` identifies the addressed slot candidate. `import_dll` and `import_symbol` describe the resolved import when available. `import_descriptor_rva` identifies an offending descriptor or terminator. `import_ownership_reason` records `overlapping_iat`, `overlapping_lookup`, `overlapping_loader_field`, `relocated_ownership`, or `loader_written_ownership`. |
| Input and output | `architecture` identifies the detected guest for unsupported architecture failures. `output` identifies the destination for publication failures. |

RVA fields use lowercase hexadecimal strings with a `0x` prefix.
`file_offset` is an integer byte offset.

### Independent writable-target observations

An eligible caller does not establish an eligible destination. The differential
observer retains each selected recorded function or inferred leaf's section
identity, permissions and file-backed extent. Focused writable-target controls
also bind those facts to the PE section table and prove the reachable transfer
from instruction bytes and independent disassembly. They supply the expected
target RVA and recovery class independently of the compiler diagnostic.

`LIFT_UNSUPPORTED_CONTROL_FLOW` alone establishes only the reported category.
`validate_writable_target_failure` additionally checks the selected root, the
diagnostic-owning caller, the resolved destination and the applicable rejection
boundary. It never derives writability from the diagnostic message. A callee
failure cannot substitute `ENTRY_WRITABLE_CODE` for an otherwise eligible root.
No public diagnostic fields were added for this observation contract.

The bounded reason validator supports direct, LEA-resolved register,
guarded immutable pointer-cell, forward-table and direct tail transfers. Its
owner is the recorded root or a recorded caller with an explicit incoming edge
from that root. Missing evidence, deeper ownership and unsupported resolution
shapes fail closed. Dedicated specialized fixtures separately exercise the
other admitted table, initializer and termination mechanisms. These limits
describe the observer's evidence scope, not additional production admission.

Precedence follows the applicable recovery path. Recorded direct and
register-resolved callees retain relocation-overlap precedence; inferred windows,
tails and specialized table gates require immutable executable content before
decoding the destination. Invalid or ambiguous records, unmapped extents,
unsupported unwind metadata, chained fragments and DLL admission cannot be
used as evidence for an isolated writable-target rejection. PE-entry admission
also retains its whole-image startup policy. The
[MEM.G10a inventory](research/mem-g10-executable-coherence.md#9-memg10a-correction)
records the qualified mechanisms and outstanding execution gates.

## Executable readiness

A successful `lift --executable` emits `EXECUTABLE_READY` with stage
`publication` and category `success`. A handled rejection reports a failure
code for the blocker. The JSON renderer uses the lift diagnostic envelope
and adds the available readiness evidence to `context`. Early failures can
occur before the compiler has a readiness report.

| Context | Interpretation |
| --- | --- |
| `architecture`, `entry_rva`, `entry_recovered`, `recovery_complete` | Detected PE machine, header entry and the progress of static recovery. |
| `calls`, `unresolved_calls`, `tail_transfers` | Sites identified by caller and instruction RVAs. A resolved guest transfer carries its target RVA. Imported tails can carry IAT slot and import identity, with null target RVA for a direct IAT tail. A call through a writable local pointer cell adds [`writable_cell`](#writable-cell-calls). |
| `imports`, `execution_imports`, `load_imports` | Bindings encountered during eager admission or recovery, services encountered during recovery alone, and parsed eager and delayed import directories, respectively. Per-slot `catalogued_service` and `catalogued_data_export` flag candidate bindings. Executable admission separately checks slot and metadata integrity. |
| `tls`, `entry_unwind_handler` | Parsed TLS information and entry unwind handler evidence when available. |
| `branch_proofs`, `revoked_branch_proofs` | Conditional edge evidence and operand definitions. A revoked proof records which edge was restored and the invalidating evidence. |
| `initializer_tables`, `bounded_calls` | Optional call sites, half-open table bounds, and distinct initial target RVAs. A pointer-table call can identify its pointer load. A cursor row adds `cursor_cell_rva` and `terminator_rva`. Its `last_rva` is the exclusive end of the read span, which includes the terminator. A returning walk adds `next_pointer_load_rva`. |

Read the [renderer](../cli/src/diagnostic.cpp) for the emitted fields and
the [recovery contracts](program-architecture.md#current-architecture)
for the evidence behind them.

### Writable-cell calls

A CALL whose register was loaded from a
[writable local pointer cell](program-architecture.md#writable-local-pointer-cells)
says why recovery admitted its one target. The row keeps `caller_rva`,
`instruction_rva` and `target_rva` and adds a `writable_cell` object. Direct
calls, imported services and table calls never carry it, and their rows are
unchanged.

| Field | Meaning |
| --- | --- |
| `cell_rva` | The aligned qword the register was loaded from. |
| `producer_rva` | The adjacent `MOV r64, [RIP + disp32]` that loaded it. |
| `admission` | `prefix-proof`: every decoded path from PE entry to the load preserves the cell. `guarded-initial-target`: the [image scan](program-architecture.md#guarded-initial-target) found nothing that names the cell. This basis is experimental. |
| `cell_value_proved` | `true` only for `prefix-proof`. With `false`, nothing shows that the cell still holds its initial value at the call. |
| `guard.evidence` | Always `static`. The object describes the comparison Forge emits. It is never a fault that a run observed. |
| `guard.expected_target_rva` | The one value the live 64-bit register is compared with before RSP or the return slot changes. It equals `target_rva`. |
| `guard.mismatch_fault` | What any other live value raises: `FORGE_RT_FAULT_CONTROL`. |

The text renderer adds one indented line under the call:

```text
  0x1000 calls 0x1021 at 0x101a
    through writable cell 0x3008 loaded at 0x1013: guarded initial target, cell value not proved; static guard expects 0x1021, any other value raises FORGE_RT_FAULT_CONTROL where Windows would call it
```

A proved cell reads `prefix proof, cell value proved` and ends at the fault
name. With a guarded initial target the mismatch is reachable by a guest
that does nothing invalid: a store through a computed alias can put another
legal function pointer in the cell. Windows calls it. Forge stops.

The basis is reported for complete and partial recovery, and when startup
admission or IR generation fails after recovery completed. A site whose
admitted target has no recovered body appears under `unresolved_calls` with
the same object. A refused site, and a site that an abandoned attempt had
staged, has no admission and no object.

**A run does not attribute the fault.** The emitted guard records only the
generic `FORGE_RT_FAULT_CONTROL`. The process result names neither the call
site nor the live value, and the same fault code serves every other control
check. A run that stops there cannot tell a legal replacement from an
invalid address, or this guard from another. Use these static rows to list
the sites where the fault can arise. Attributing an observed fault needs a
runtime change that [has not been made](research/application-workloads/a2-rec5-load-only/README.md#runtime-attribution).

## Failure codes

The [failure registry](../compiler/src/diagnostics.def) defines stable
stage, category, and code values. The table below covers the lift pipeline
including native compilation.

| Stage | Category | Codes and meaning |
| --- | --- | --- |
| `input` | `io` | `INPUT_OPEN` for opening or validating the descriptor, `INPUT_READ` for acquiring the snapshot |
| `pe` | `invalid_input` | `INVALID_PE` for malformed or unmappable container metadata. PE initialization failures during jump-table recovery include the dispatch location and table range. Conflicting fixups within an entry also identify its index. |
| `pe` | `unsupported` | `UNSUPPORTED_ARCHITECTURE` for the PE machine or hybrid image |
| `entry` | `invalid_input` | `ENTRY_INVALID_START` for missing, invalid or ambiguous starts, `ENTRY_UNMAPPED_CODE` for a unique, non-overlapping exact record whose code bytes lack file backing |
| `entry` | `unsupported` | `ENTRY_DLL`, `ENTRY_UNWIND_VERSION`, `ENTRY_CHAINED_FRAGMENT`, `ENTRY_RELOCATION_OVERLAP`, `ENTRY_WRITABLE_CODE` for a selected function in a writable executable section, `EXECUTABLE_UNSUPPORTED_STARTUP` |
| `lifting` | `invalid_input` | `LIFT_INVALID_ENCODING` for undecodable or truncated instructions, `LIFT_INVALID_BRANCH_TARGET` for an invalid recovered table destination, `LIFT_INVALID_CALL_TARGET` for a call into a decoded instruction, outside file-backed executable bytes, to a start with malformed or conflicting function metadata, or to a candidate with conflicting instruction boundaries |
| `lifting` | `unsupported` | `LIFT_FUNCTION_SIZE`, `LIFT_IMAGE_MEMORY` (fixed access, collision, or mapping budget), `LIFT_UNSUPPORTED_INSTRUCTION` (including operand forms), `LIFT_UNSUPPORTED_REGISTER`, `LIFT_UNSUPPORTED_PREFIX`, `LIFT_UNSUPPORTED_CONTROL_FLOW`, `LIFT_UNDEFINED_REGISTER`, `LIFT_UNDEFINED_FLAG` |
| `lifting` | `internal` | `LIFT_BACKEND_SETUP` for LLVM decoder or native target-machine setup |
| `target` | `invalid_input` | `GUEST_CONFIGURATION_INVALID` for requested guest interpretation that contradicts the admitted PE/profile; `NATIVE_TARGET_INVALID` for incompatible native settings or module triple/layout/identity |
| `target` | `unsupported` | `NATIVE_TARGET_UNSUPPORTED` for an unavailable native host; `NATIVE_ABI_INCOMPATIBLE` for an incompatible requested native ABI |
| `verification` | `internal` | `IR_VERIFICATION_FAILED` for LLVM's rejection of generated IR or disagreement between emitted native types/helpers and the independent target-compiled ABI observation |
| `optimization` | `tool` | `NATIVE_OPTIMIZATION_FAILED` |
| `codegen` | `tool` | `NATIVE_CODEGEN_FAILED` |
| `linking` | `unsupported`, `io`, or `tool` | `NATIVE_HOST_UNSUPPORTED`, `NATIVE_TOOL_UNAVAILABLE`, or `NATIVE_LINK_FAILED`, respectively |
| `linking` | `invalid_input` | `NATIVE_ARTIFACT_INCOMPATIBLE` for a runtime/startup archive whose native product, role or compatibility record disagrees with the resolved target |
| `publication` | `invalid_input` | `OUTPUT_ALIAS` for an executable output that aliases the input or a required archive |
| `publication` | `io` | `OUTPUT_CREATE`, `OUTPUT_DESCRIPTOR`, `OUTPUT_WRITE`, `OUTPUT_CLOSE`, `OUTPUT_REPLACE` identify the failed operation |
| Respective stage | `internal` | `INPUT_INTERNAL`, `PE_INTERNAL`, `ANALYSIS_INTERNAL`, `ENTRY_INTERNAL`, `LIFTING_INTERNAL`, `VERIFICATION_INTERNAL`, `PUBLICATION_INTERNAL` cover unexpected handled exceptions |
