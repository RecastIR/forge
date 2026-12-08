# Compilation-unit mechanism probe (BUILD.1)

This isolated research driver verifies and compiles three original LLVM modules,
links ordinary ARM64 Mach-O objects, checks execution at O0 and O2, and retains
missing-unit, duplicate-support and incompatible-`musttail` negative observations.
It does not invoke Forge, execute guest code or qualify guest semantics.

The [experiment contract](../../docs/research/compilation-units/README.md) owns the
inputs, expected results, evidence interpretation and unrun obligations.

```sh
go -C tools/compilation-units run . -root ../.. \
  -llvm-bin "$($LLVM_CONFIG --bindir)" -sdk macosx \
  -out build/tmp/compilation-units-native
```

The output directory must be new. `-out` is relative to `-root`; `-llvm-bin` names
the selected LLVM 23.1.5 binaries. The native path requires macOS ARM64. The
source is restricted to Darwin and Linux, with a planned Linux path for blocked
preconditions; neither build nor execution has been qualified under the pinned
toolchain. Other hosts are outside this probe's scope. Each invocation is designed
to snapshot its input bytes before
passing them to LLVM, retains raw command observations, and exits 2 for a blocked
environment. An incomplete, blocked or failed receipt is never native success.

Per accepted [D-P4/Q9](../../docs/guest-memory-architecture.md#tooling), this uses
the existing module's pinned **go1.27.4**, only the standard library, and no
default build or CI integration. `internal/research.FileSHA256` supplies the
shared file-identity operation. The existing JSON-lines benchmark runner is not
used because LLVM/linker commands require separate raw streams, explicit
expected rejections and timeout/process-group cleanup. No existing Python
infrastructure is rewritten.

```sh
go -C tools/compilation-units test .
go -C tools/compilation-units vet .
```

These controls exercise real child processes and false-pass rejection. They do
not manufacture LLVM/macOS success. If the pinned Go toolchain is unavailable,
record that prerequisite failure; do not lower the module version or call tests
passed. The BUILD.1 environment and native limitations are retained in the
[experiment report](../../docs/research/compilation-units/README.md).
