#!/bin/sh
# Run inside the repository fixture toolchain image (see README).
set -eu
config=${1:?expected Debug or Release}
tree=${2:?expected a fresh output directory}
case "$config" in Debug|Release) ;; *) exit 2 ;; esac
mkdir "$tree"
cd "$tree"
cmake -S /suite/fixtures -B . -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE=/suite/toolchain/windows-x64.cmake \
  -DCMAKE_PROJECT_ForgeWindowsFixtures_INCLUDE=/a1/target.cmake \
  -DCMAKE_BUILD_TYPE="$config" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON >configure.log 2>&1
cmake --build . --target a1_adler32 --verbose >build.log 2>&1
ninja -t deps >dependencies.txt
python3 -B /a1/inputs.py
PYTHONPATH=/suite python3 -B -c 'from pathlib import Path; from build import inspect_pe; inspect_pe(Path("bin/a1_adler32.exe"), "a1/adler32")'
sha256sum bin/a1_adler32.exe
wc -c <bin/a1_adler32.exe
x86_64-w64-mingw32-objdump -p -h bin/a1_adler32.exe >gnu-image.txt
x86_64-w64-mingw32-nm -n bin/a1_adler32.exe >symbols.txt
for symbol in a1_adler32_case adler32_z; do
  x86_64-w64-mingw32-objdump -d -w -M intel --disassemble="$symbol" bin/a1_adler32.exe >"$symbol.asm"
done
dpkg-query -W >packages.tsv
x86_64-w64-mingw32-gcc-win32 -dumpspecs >gcc.specs
opt=-O0
if test "$config" = Release; then opt=-O2; fi
x86_64-w64-mingw32-gcc-win32 "$opt" -Q --help=optimizers --help=target >gcc-options.txt
if test -r /sys/fs/cgroup/memory.peak; then cat /sys/fs/cgroup/memory.peak >cgroup-memory-peak; fi
