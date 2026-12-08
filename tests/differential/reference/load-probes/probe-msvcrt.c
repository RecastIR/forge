// windows-load probe that imports msvcrt.dll through a dlltool import library, as the
// fixtures do, without CRT startup code. PROBE_RETURN selects whether the entry point
// returns 42 or ends the process with ExitProcess.
#include <windows.h>

int puts(const char *text);

#ifdef PROBE_RETURN
int probe_start(void) {
    puts("probe");
    return 42;
}
#else
__attribute__((noreturn)) void probe_start(void) {
    puts("probe");
    ExitProcess(42);
}
#endif
