# Forge

Forge is an experimental toolchain for translating Windows binaries into
native macOS programs. The long-term goal is to run Windows applications on
Apple Silicon from ahead-of-time recompiled binaries.

Forge reads a Windows PE file, recovers reachable x86-64 code, and lowers the
guest instructions to LLVM IR with Windows x64 calling and memory semantics.
LLVM compiles that IR to native ARM64 code. Supported Windows calls are handled
by Forge’s native runtime.

## What works today

- Inspect AMD64 PE32+ executables and DLLs for sections, imports, exports,
  relocations, TLS and exception metadata, and static DLL dependencies.
- Discover unwind-backed functions and report their ranges, including optional
  names and locations from embedded DWARF.
- Lift selected functions to LLVM IR, including supported integer instructions,
  statically resolved calls, guest stack accesses, and PE image memory.
- Build standalone ARM64 Mach-O executables from supported PE entry points.
  A bounded set of Win32 and legacy CRT services is available in the native runtime.

Lifting is experimental. The standalone path runs CRT-free fixtures and other
inputs that meet its entry, recovery, and import requirements. General Windows
application compatibility remains a goal. General DLL loading, PE TLS startup,
and Windows exception dispatch are outside the supported subset.

## Quick start

Use Apple Silicon with Apple’s developer tools, CMake, a complete stable LLVM
23.x toolchain, and Python 3.12 for the pinned build environment. See the
[build guide](docs/building.md) for toolchain selection and setup.

Run these commands from the repository root.

```sh
python3.12 -m venv build/tools/venv
. build/tools/venv/bin/activate
python -m pip install -r requirements-build.txt
make provision PRESET=dev
make build
make fixtures
build/dev/forge inspect build/dev/fixtures/Debug/metadata.exe --strict
```

The last command prints PE metadata and the static dependency report for a
bundled fixture. Follow [Getting started](docs/getting-started.md) to compile
and run the Windows console fixture as a native executable.

## How Forge is organized

The CLI reads a PE snapshot for inspection or function discovery. The compiler
recovers and validates a selected entry’s reachable code, then emits and verifies
LLVM IR. Executable mode also links the ARM64 object with the native startup
and runtime libraries. See the [program architecture](docs/program-architecture.md)
for stage boundaries and the [runtime architecture](docs/runtime-architecture.md)
for guest state and service ownership.

## Documentation

Start from the [documentation index](docs/README.md), or go directly to a guide.

| Guide | What it covers |
| --- | --- |
| [Getting started](docs/getting-started.md) | Build Forge and run your first native translation |
| [Building](docs/building.md) | Toolchains, Conan, presets, and troubleshooting |
| [CLI reference](docs/cli-reference.md) | Commands, options, and exit codes |
| [Inspection](docs/inspection.md) | PE metadata, DLL resolution, and function discovery |
| [Lifting](docs/lifting.md) | Examples, supported forms, and executable requirements |
| [Diagnostics](docs/diagnostics.md) | Structured reports, diagnostic context, and codes |
| [Testing](docs/testing.md) | Development checks, fixtures, and differential verification |
| [Licensing](docs/licensing.md) | License, notices, and distribution requirements |

## Contributing

Use the [design guide](docs/design-guide.md) to find the owning component and
the [C++ style guide](docs/cpp-style.md) for code conventions. Follow the
[testing guide](docs/testing.md) to verify your change and update the guide
that owns the affected contract. See [AGENTS.md](AGENTS.md) for repository
engineering and documentation conventions.

## License

Forge-authored material uses the Apache License, Version 2.0, with LLVM Exceptions
(`Apache-2.0 WITH LLVM-exception`). See the [full license](LICENSE) and the
[licensing guide](docs/licensing.md) for third-party materials and distribution.
