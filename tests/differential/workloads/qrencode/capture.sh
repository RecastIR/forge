#!/bin/sh
# Inside the pinned Forge fixture image, fresh directory per pass.
set -eu
case "$1" in Debug|Release) ;; *) exit 2 ;; esac
mkdir "$2"
cd "$2"
cat /sys/fs/cgroup/cpu.stat >cpu.before || :
date +%s.%N >start
cmake -S /suite/fixtures -B . -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE=/suite/toolchain/windows-x64.cmake \
  -DCMAKE_PROJECT_ForgeWindowsFixtures_INCLUDE=/workload/target.cmake \
  -DCMAKE_BUILD_TYPE="$1" -DCMAKE_EXPORT_COMPILE_COMMANDS=ON >configure.log 2>&1
cmake --build . --target qrenc --verbose >build.log 2>&1
ninja -t deps >dependencies.txt
pe=bin/qrencode.exe
PYTHONPATH=/suite python3 -B -c 'from pathlib import Path; from build import inspect_pe; inspect_pe(Path("bin/qrencode.exe"), "qrencode")'
sha256sum "$pe" >pe.sha256
x86_64-w64-mingw32-objdump -p -h "$pe" >gnu-image.txt
x86_64-w64-mingw32-nm -n "$pe" >symbols.txt
x86_64-w64-mingw32-objdump -d -w -M intel "$pe" >gnu-asm.txt
dpkg-query -W >packages.tsv
x86_64-w64-mingw32-gcc-win32 -dumpspecs >gcc.specs
opt=-O0
if test "$1" = Release; then opt=-O2; fi
x86_64-w64-mingw32-gcc-win32 "$opt" -Q --help=optimizers --help=target >gcc-options.txt
# Include system headers, all linked archives and CRT objects as well as compiler programs.
{
  sed -n 's/^    //p' dependencies.txt
  sed -n '/^LOAD dll stuff$/d;s/^LOAD //p' qr.map
  find qr -name '*.obj'
  for tool in gcc-win32 as ld ar objdump nm; do command -v "x86_64-w64-mingw32-$tool"; done
  command -v ninja
  command -v cmake
  for tool in cc1 collect2; do x86_64-w64-mingw32-gcc-win32 -print-prog-name="$tool"; done
  printf '%s\n' /suite/toolchain/windows-x64.cmake /suite/fixtures/CMakeLists.txt /suite/toolchain/Dockerfile \
    /workload/capture.sh /workload/target.cmake /workload/upstream/CMakeLists.txt
} | LC_ALL=C sort -u >input-paths
xargs -d '\n' sha256sum <input-paths >inputs.sha256
grep -F ' -c /workload/upstream/' compile_commands.json >compile.txt
test "$(wc -l <compile.txt)" -eq 10
if grep -E 'HAVE_(PNG|LIBPTHREAD)=1' compile.txt || grep -iE 'DLL Name: .*(png|winpthread)' gnu-image.txt; then exit 1; fi
mkdir notices
for pkg in mingw-w64-common mingw-w64-x86-64-dev gcc-mingw-w64-base gcc-mingw-w64-x86-64-win32-runtime gcc-mingw-w64-x86-64-win32 binutils-mingw-w64-x86-64; do
  cp "/usr/share/doc/$pkg/copyright" "notices/$pkg"
done
cp /usr/share/common-licenses/GPL-3 notices/
cat /sys/fs/cgroup/cpu.stat >cpu.after || :
cat /sys/fs/cgroup/memory.peak >memory.peak || :
date +%s.%N >end
cat pe.sha256
