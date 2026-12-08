# Forge CLI reference

Run commands from the Forge checkout with `build/dev/forge`, or use `forge`
if the executable is on your `PATH`. Run `forge --help` or `forge -h` for
the command list. Use either spelling after a command for its arguments,
for example `forge lift -h`. Help goes to stdout and exits 0.

## Commands and options

| Command | Arguments and defaults |
| --- | --- |
| `inspect <image>` | Repeat `--dll-path <directory>` for existing directories in search order. `--format` accepts `text` (default) or `json`. `--verbose` adds details to text. `--strict` checks required dependencies. Both flags default off. |
| `analyze <image> --functions` | `--functions` is required. `--format` accepts `text` (default) or `json`. `--strict` checks function record findings and defaults off. |
| `lift <exe> --rva <rva> --output <file>` | An exact function-start RVA as an unsigned 32-bit decimal or hexadecimal with `0x` or `0X`. The default entry mode uses register state. The optional `--signature` accepts `i64(i64,i64)`. `--runtime` requires that signature and adds explicit runtime instance and thread parameters. `--checked-memory` also requires it, implies `--runtime`, and publishes selected image and active stack storage to native services. |
| `lift <exe> --executable --output <file>` | Selects the PE header entry and emits a native ARM64 Mach-O. Use `--executable` in place of `--rva` and the function-wrapper flags. |

Both lift modes accept `--diagnostics-format text` (default) or
`--diagnostics-format json`. The output must refer to a different file from
the input. In function mode, an output alias is a text usage error in either
diagnostic format. In executable mode, an alias of the input or a required
archive is a handled publication failure with code `OUTPUT_ALIAS`.

Both lift modes also accept `--profile` (off by default). It writes one compact
JSON line with schema `forge.compilation-profile.v1` to stderr. Handled
compilation diagnostics precede the record. Exceptions rendered by the outer
CLI, including a function-output alias usage error, follow it instead. Consumers
must identify the profile by its schema rather than assume it is the last line.
Argument parsing failures occur before profiling starts. The profile records
observed stage intervals and actual recovery/IR counts; a count is `null` when
its stage did not complete. The default command output and generated artifact
are unchanged.

Stage durations use a monotonic clock. UNIX nanosecond start/end timestamps let
the benchmark harness align independent process samples; system clock adjustments
can affect that alignment. CPU and RSS measurements describe Forge's process
only. RSS boundaries are current resident storage; the explicitly named
`parent_lifetime_peak_rss_*` fields are cumulative process high-water marks, not
stage-local peaks. External optimizer/backend/linker resource use must be measured
separately. `native_object_text_bytes` and `final_executable_text_bytes` sum
Mach-O instruction-bearing section sizes, including section padding and stubs.
The executable sum includes linked startup/runtime code; neither sum is a
guest-body-only instruction size. See the [compilation scalability investigation](research/compilation-scalability.md)
for process-tree accounting, sampling limits and reproduction.

## Argument compatibility

Each command takes exactly one nonempty input path. Options may appear on
either side of it. Use `--` before a filename beginning with a dash.
Pass option values as separate, nonempty arguments. Values beginning with
`--` are rejected. Repeated flags are idempotent. Each occurrence of a
scalar option must be valid, and the last value takes effect.

## Output and exit codes

Inspection and analysis write completed reports to stdout and human-readable
diagnostics to stderr. Function lifting writes IR to the requested file and
leaves both streams empty on success unless `--profile` is selected. Executable lifting publishes the
Mach-O and reports readiness on stderr. Usage errors print text and usage to
stderr in either diagnostic format.

| Exit | Meaning |
| --- | --- |
| `0` | Help or successful command completion. Inspection and analysis can complete with findings. |
| `1` | Input read, PE, lifting, native build, output, or other handled command failure. |
| `2` | Invalid arguments, invalid search-directory configuration, or a function-lift output that aliases the input. |
| `3` | Inspection found a [required dependency failure](inspection.md#required-dependencies) or analysis reported [function record findings](inspection.md#function-discovery) with `--strict`. |

These statuses belong to the CLI. For the generated Mach-O’s exit status,
see [execution and termination](lifting.md#execution-and-termination).
The [diagnostics guide](diagnostics.md) documents report formats and the
[design guide](design-guide.md#adding-a-cli-command) covers command
registration and compatibility tests.
