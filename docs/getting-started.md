# Getting started

On Apple Silicon, build Forge from a checkout and run a known Windows input
from the repository. The example uses the SDK-free fixture generator.

## Prepare the development build

Install Apple’s developer tools, CMake, stable LLVM 23.x, and Python 3.12.
Follow the [LLVM setup](building.md#llvm-and-host-tools) and
[pinned Python environment instructions](building.md#python-and-conan) before
running these commands from the repository root.

```sh
make provision PRESET=dev
make build
make fixtures
```

The development preset puts the CLI at `build/dev/forge`. Run
`build/dev/forge --help` to see its commands. The fixture generator writes
Windows inputs under `build/dev/fixtures/Debug/`.

## Run a native executable

```sh
build/dev/forge lift build/dev/fixtures/Debug/hello.exe --executable --output build/dev/hello
file build/dev/hello
build/dev/hello
```

`file` identifies a Mach-O 64-bit arm64 executable. The fixture calls the
KERNEL32 services `GetStdHandle`, `WriteFile`, and `ExitProcess`. It checks its
write count, prints `Hello from Windows!` and a newline to inherited stdout,
and exits 0. Redirect `build/dev/hello >hello.txt` to capture the same 20 bytes.

You can move and run the linked executable independently of the source PE,
Forge CLI, LLVM tools, Wine, and Rosetta. See the
[executable requirements](lifting.md#standalone-executables) for which inputs
can use this workflow.

## Explore the fixtures

- [Inspect metadata and discover functions](inspection.md).
- [Lift a function and call it from a C++ harness](lifting.md#lift-and-run-a-function).
- [Read a build failure or readiness report](diagnostics.md#executable-readiness).
