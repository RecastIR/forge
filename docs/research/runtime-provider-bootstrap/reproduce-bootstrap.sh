#!/usr/bin/env bash
set -euo pipefail
: "${RTP_LLVM_BIN:?Set to the bin directory of LLVM-MinGW 20240619 UCRT}"
: "${RTP_GO_BIN:?Set to the bin directory of Go 1.23.2 for the build host}"
: "${RTP_BOOTSTRAP_OUT:?Set to a disposable output directory outside the repository}"
RTP_BOOTSTRAP_SOURCE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
mkdir -p "$RTP_BOOTSTRAP_OUT"
RTP_BOOTSTRAP_OUT=$(CDPATH= cd -- "$RTP_BOOTSTRAP_OUT" && pwd)
cp "$RTP_BOOTSTRAP_SOURCE"/bootstrap.c "$RTP_BOOTSTRAP_SOURCE"/bootstrap.cpp "$RTP_BOOTSTRAP_SOURCE"/bootstrap.go "$RTP_BOOTSTRAP_OUT"/
cd "$RTP_BOOTSTRAP_OUT"
"$RTP_LLVM_BIN/x86_64-w64-mingw32-clang" -O2 -g -fdebug-compilation-dir=. -Wl,--no-insert-timestamp bootstrap.c -o c-bootstrap.exe
"$RTP_LLVM_BIN/x86_64-w64-mingw32-clang++" -O2 -g -fdebug-compilation-dir=. -Wl,--no-insert-timestamp bootstrap.cpp -o cpp-bootstrap.exe
GOOS=windows GOARCH=amd64 GOAMD64=v1 CGO_ENABLED=0 GOTOOLCHAIN=local GOCACHE="$RTP_BOOTSTRAP_OUT/go-cache" "$RTP_GO_BIN/go" build -trimpath -buildvcs=false -o go-bootstrap.exe bootstrap.go
GOTOOLCHAIN=local GOCACHE="$RTP_BOOTSTRAP_OUT/go-cache" "$RTP_GO_BIN/go" run "$RTP_BOOTSTRAP_SOURCE/inspect-pe.go" c-bootstrap.exe cpp-bootstrap.exe go-bootstrap.exe > bootstrap-inventory.json
"$RTP_LLVM_BIN/llvm-readobj" --file-headers --coff-imports --coff-tls-directory c-bootstrap.exe cpp-bootstrap.exe go-bootstrap.exe > llvm-readobj.txt
"$RTP_LLVM_BIN/llvm-objdump" -d c-bootstrap.exe cpp-bootstrap.exe > c-cpp-disassembly.txt
GOTOOLCHAIN=local "$RTP_GO_BIN/go" tool objdump -s '_rt0_amd64_windows|_rt0_amd64$|runtime.rt0_go|runtime.wintls' go-bootstrap.exe > go-entry-disassembly.txt
GOTOOLCHAIN=local "$RTP_GO_BIN/go" version -m go-bootstrap.exe > go-build-info.txt
"$RTP_LLVM_BIN/x86_64-w64-mingw32-clang" --version > clang-version.txt
sha256sum c-bootstrap.exe cpp-bootstrap.exe go-bootstrap.exe
