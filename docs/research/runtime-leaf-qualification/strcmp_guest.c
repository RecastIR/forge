/* Original independent single-image body fixture. Not a DLL provider. */
int rtp_musl_strcmp(const char *, const char *);
__declspec(dllimport) void __stdcall ExitProcess(unsigned int);

static volatile char left[] = {'a', 0};
static volatile char right[] = {'z', 0};

void entry(void) {
    int raw = rtp_musl_strcmp((const char *)left, (const char *)right);
    int normalized = (raw > 0) - (raw < 0);
    ExitProcess(raw == -25 && normalized == -1 ? 42 : 1);
}
