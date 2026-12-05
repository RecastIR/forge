#include <stdio.h>
#include <stdlib.h>

static void finished(void) { puts("c-finalize"); }

int main(int argc, char **argv) {
    if (atexit(finished) != 0) return 2;
    printf("c-start:%d:%s\n", argc, argv[0]);
    return 0;
}
