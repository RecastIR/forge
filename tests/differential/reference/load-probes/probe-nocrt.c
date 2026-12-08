// windows-load probe without a C runtime: the process ends through kernel32 alone.
// Built with -nostdlib and this function as the entry point.
#include <windows.h>

__attribute__((noreturn)) void probe_start(void) { ExitProcess(42); }
