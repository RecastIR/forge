# Compilation-unit mechanism probe (BUILD.1-V)

This isolated Go research driver verifies and compiles three original LLVM
modules as separate ARM64 Mach-O objects, binds actual object and executable
inspection to the link/execution inputs, and independently accounts for O0/O2
positive and negative experiments. It neither invokes Forge nor qualifies guest
semantics.

The [experiment contract](../../docs/research/compilation-units/README.md)
owns the immutable fixtures, expected observations, source-bound build and
reproduction commands. [Validation](../../docs/research/compilation-units/validation.md)
records actual outcomes separately from prepared mechanisms.

The exact module pin is **go1.27.4**. Required native tools are LLVM **23.1.5**
`opt`, `llc`, `llvm-objdump`, and the selected Apple compiler/linker/SDK on macOS
ARM64. Dependencies are standard-library-only, using the existing shared
`internal/research` file hashing. No default build or required CI gate is changed.

| Mode | Contract |
| --- | --- |
| `-prepare-build DIR` | Requires a clean producing commit and fresh output directory; snapshots inputs before building, embeds source/revision identity and retains build evidence. DIR is relative to `-root` unless absolute. |
| Native capture | Requires `-build-manifest PATH`, `-llvm-bin DIR` and new `-out DIR`; verifies the executing producer and every artifact handoff. Manifest is resolved from the current working directory; `-out` is relative to `-root`. |
| `-verify DIR` | Offline replay against trusted producer source selected by `-root`; does not run LLVM or a native image. Capture DIR is relative to the current working directory. |

Run focused controls using:

```sh
GOTOOLCHAIN=local go -C tools/compilation-units test .
GOTOOLCHAIN=local go -C tools/compilation-units vet .
```

Linux qualifies portable runner/control behavior and explicit unsupported-host
classification. Only native macOS ARM64 execution can qualify the mechanism
obligations. Exit 0 from offline replay requires the full native inventory;
valid unqualified evidence exits 2, while contradictions/errors exit 1.

Receipt schema `forge-build1-native-mechanism-v3` predeclares every experiment
and preserves failure/interrupt states, raw command streams, process cleanup,
source and tool identities, exact input/output hashes, inspection records and
both configuration outcomes. Historical v1/v2 attempts are retained unchanged
and can never become native success. No downloaded tool or older-toolchain
substitute is hidden inside this runner.
