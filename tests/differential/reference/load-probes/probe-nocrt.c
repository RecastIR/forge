// windows-load probe without a C runtime, importing only kernel32. Built with
// -nostdlib and probe_start as the entry point; PROBE_RETURN selects whether the
// entry point returns 42, as the fixtures do, or ends the process with ExitProcess.
#include <windows.h>

#ifdef PROBE_RETURN
int probe_start(void) { return 42; }
#else
__attribute__((noreturn)) void probe_start(void) { ExitProcess(42); }
#endif
