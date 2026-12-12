#!/bin/sh
# Run in a completed configuration's build directory. Retain partial diagnostics.
set -eu
observer=${1:?absolute qr_observer path}
pe=bin/qrencode.exe
sha256sum -c pe.sha256
llvm-readobj --file-headers --section-headers --coff-imports --coff-exports \
  --coff-basereloc --coff-tls-directory --coff-load-config --coff-debug-directory \
  --unwind "$pe" >llvm-image.txt
llvm-objdump -d --x86-asm-syntax=intel "$pe" >llvm-asm.txt
for action in inspect analyze sites lift layout; do
  status=0
  "$observer" "$action" "$pe" >"$action.out" 2>"$action.err" || status=$?
  echo "$action $status"
  case "$action:$status" in
    inspect:3|analyze:0|sites:0|lift:1|layout:1) ;;
    *) exit 1 ;;
  esac
done
