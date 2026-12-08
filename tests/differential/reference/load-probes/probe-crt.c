// windows-load probe: the smallest msvcrt program, ending through the CRT exit path
// that the reference fixtures use.
#include <stdio.h>

int main(void) {
    puts("probe");
    return 42;
}
