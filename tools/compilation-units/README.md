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

[BUILD.1-V.1a](../../docs/research/compilation-units/retirement-f1/README.md)
couples `forge-build1-native-mechanism-v5` capture and preparation receipts
to `forge-build1-runner-build-v3`. One owner reserves the child through
group settlement, seals signaling before its single consuming wait and
checks absence. The first terminal status remains authoritative even when
observed during cleanup. Conflict, disappearance, unexpected descendants
and uncertain retirement all defeat command acceptance. On unconfirmed
retirement keep the partial files and stop the campaign.

Use ordinary SIGCHLD handling, exclusive wait authority and helpers that
stay in the new group. Darwin ARM64 depends on the tested kernel ABI.
Linux controls require a complete local procfs view. Published historical
v1–v4 evidence is pinned and read-only. See the [offline review steps](../../docs/research/compilation-units/retirement-f1/reproduction.md).
The ownership model and F1 correction are accepted. Native mechanisms
remain unqualified.

The [shared wait mechanism](../internal/reservedwait/) serves the BUILD
adapter and private CTest operation. Producer snapshots include both
platforms, tests and test support. The observer fixtures now live in
`internal/reservedwait`. The native workflow tests and vets that package
in separate steps. Running whole package suites can launch live children
and requires a separately cleared environment. The
[Q3b.1 correction](../../docs/research/tooling-architecture/tool-r7-q3b1/README.md)
supersedes the original
[offline selection](../../docs/research/tooling-architecture/tool-r7-q3b/verification.md)
for acceptance.
