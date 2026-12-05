#!/usr/bin/env python3
"""Explicit, research-only RTP.1 probes; no Forge production integration.

Requires pinned musl/MinGW source checkouts and the LLVM-mingw 20240619 UCRT
Linux toolchain. Writes all generated files beneath --output. Performs no
downloads, executes only Linux-native harnesses, and never executes guest PEs.
"""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import subprocess


MUSL_REV = "0784374d561435f7c787a555aeab8ede699ed298"
MINGW_REV = "819a6ec2ea87c19814b287e21d65e0dc7f05abba"
LEAVES = {"memcmp": "src/string/memcmp.c", "strcmp": "src/string/strcmp.c",
          "fabs": "src/math/fabs.c", "fmax": "src/math/fmax.c"}
ONEXIT = "mingw-w64-crt/misc/onexit_table.c"

STATE_HEADER = r"""
#ifndef RTP_PROCESS_H
#define RTP_PROCESS_H
#define __cdecl
#define __MINGW_IMP_SYMBOL(name) rtp_import_##name
typedef void (*_PVFV)(void);
typedef int (*_onexit_t)(void);
typedef struct { _PVFV *_first; _PVFV *_last; _PVFV *_end; } _onexit_table_t;
int _initialize_onexit_table(_onexit_table_t *);
int _register_onexit_function(_onexit_table_t *, _onexit_t);
int _execute_onexit_table(_onexit_table_t *);
#endif
"""

STATE_HARNESS = r"""
#include "process.h"
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <pthread.h>
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static int held, live, fail_next, calls, trace;
static _onexit_table_t *active;
void _lock(int n) { assert(n == 8); assert(!pthread_mutex_lock(&mutex)); ++held; }
void _unlock(int n) { assert(n == 8 && held == 1); --held; assert(!pthread_mutex_unlock(&mutex)); }
void *rtp_calloc(size_t n, size_t s) {
    if (fail_next) { fail_next = 0; return NULL; }
    void *p = calloc(n, s); if (p) ++live; return p;
}
void *rtp_realloc(void *p, size_t n) {
    if (fail_next) { fail_next = 0; return NULL; }
    return realloc(p, n);
}
void rtp_free(void *p) { if (p) --live; free(p); }
static int first(void) { assert(!held); trace = trace * 10 + 1; ++calls; return 0; }
static int second(void) { assert(!held); trace = trace * 10 + 2; ++calls; return 0; }
static int third(void) { assert(!held); trace = trace * 10 + 3; ++calls; return 0; }
static int counter(void) { assert(!held); ++calls; return 0; }
static int register_during_dispatch(void) {
    assert(!held); trace = trace * 10 + 4; ++calls;
    assert(!_register_onexit_function(active, third)); return 0;
}
int main(void) {
    _onexit_table_t t, u;
    assert(_initialize_onexit_table(NULL) == -1);
    assert(_register_onexit_function(NULL, first) == -1);
    assert(!_initialize_onexit_table(&t) && !_execute_onexit_table(&t));
    assert(!_register_onexit_function(&t, NULL));
    assert(!_execute_onexit_table(&t) && calls == 0);
    assert(!_register_onexit_function(&t, first));
    assert(!_register_onexit_function(&t, second));
    assert(!_execute_onexit_table(&t) && trace == 21 && calls == 2);
    assert(!_execute_onexit_table(&t) && calls == 2);
    calls = 0;
    for (int i = 0; i < 40; ++i) assert(!_register_onexit_function(&t, counter));
    assert(t._end - t._first == 64);
    assert(!_execute_onexit_table(&t) && calls == 40);
    fail_next = 1;
    assert(_register_onexit_function(&t, first) == -1 && !t._first && !held);
    calls = 0;
    for (int i = 0; i < 32; ++i) assert(!_register_onexit_function(&t, counter));
    _PVFV *before = t._first;
    fail_next = 1;
    assert(_register_onexit_function(&t, counter) == -1);
    assert(t._first == before && t._last - t._first == 32 && !held);
    assert(!_execute_onexit_table(&t) && calls == 32);
    calls = trace = 0; active = &t;
    assert(!_register_onexit_function(&t, first));
    assert(!_register_onexit_function(&t, register_during_dispatch));
    assert(!_execute_onexit_table(&t) && trace == 41 && calls == 2);
    int first_pass = trace;
    trace = 0;
    assert(!_execute_onexit_table(&t) && trace == 3 && calls == 3);
    int second_pass = trace;
    assert(!_initialize_onexit_table(&u));
    calls = trace = 0;
    assert(!_register_onexit_function(&t, first));
    assert(!_register_onexit_function(&u, second));
    assert(t._first != u._first);
    assert(!_execute_onexit_table(&t) && trace == 1);
    assert(!_execute_onexit_table(&u) && trace == 12);
    assert(!live && !held);
    printf("{\"scenarios_passed\":9,\"growth_capacity\":64,"
           "\"callback_registration_first_pass\":%d,"
           "\"callback_registration_second_pass\":%d,\"live_allocations\":%d}\n",
           first_pass, second_pass, live);
}
"""

STATELESS_HARNESS = r"""
#include <errno.h>
#include <fenv.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
int rtp_memcmp(const void *, const void *, size_t);
int rtp_strcmp(const char *, const char *);
double rtp_fabs(double);
double rtp_fmax(double, double);
static int sign(int n) { return (n > 0) - (n < 0); }
static uint64_t bits(double d) { uint64_t u; memcpy(&u, &d, 8); return u; }
static double value(uint64_t u) { double d; memcpy(&d, &u, 8); return d; }
int main(void) {
    int mem_sign = 0, mem_exact = 0, str_sign = 0, str_exact = 0;
    for (unsigned i = 0; i < 256; ++i) for (unsigned j = 0; j < 256; ++j) {
        unsigned char a[] = {i, 0}, b[] = {j, 0};
        int x = rtp_memcmp(a, b, 1), y = memcmp(a, b, 1);
        mem_sign += sign(x) != sign(y); mem_exact += x != y;
        x = rtp_strcmp((char *)a, (char *)b); y = strcmp((char *)a, (char *)b);
        str_sign += sign(x) != sign(y); str_exact += x != y;
    }
    unsigned char data[64], copy[64];
    for (unsigned i = 0; i < sizeof data; ++i) data[i] = copy[i] = i;
    int span_cases = 0;
    for (unsigned off = 0; off < 8; ++off) for (unsigned n = 0; n <= 48; ++n) {
        mem_sign += sign(rtp_memcmp(data + off, copy + off, n)) != sign(memcmp(data + off, copy + off, n));
        ++span_cases;
    }
    const uint64_t input[] = {0, 0x8000000000000000ULL, 0x3ff0000000000000ULL,
        0xbff0000000000000ULL, 0x7ff0000000000000ULL, 0xfff0000000000000ULL,
        1, 0x8000000000000001ULL, 0x7ff800000000002aULL, 0x7ff0000000000001ULL};
    int fabs_diff = 0, fmax_diff = 0;
    printf("{\"memcmp_cases\":%d,\"memcmp_sign_mismatches\":%d,\"memcmp_exact_mismatches\":%d,"
           "\"strcmp_cases\":65536,\"strcmp_sign_mismatches\":%d,\"strcmp_exact_mismatches\":%d,",
           65536 + span_cases, mem_sign, mem_exact, str_sign, str_exact);
    for (unsigned i = 0; i < 10; ++i) {
        feclearexcept(FE_ALL_EXCEPT); errno = 73;
        double a = rtp_fabs(value(input[i])); int af = fetestexcept(FE_ALL_EXCEPT), ae = errno;
        feclearexcept(FE_ALL_EXCEPT); errno = 73;
        double b = fabs(value(input[i])); int bf = fetestexcept(FE_ALL_EXCEPT), be = errno;
        fabs_diff += bits(a) != bits(b) || af != bf || ae != be;
    }
    printf("\"fabs_cases\":10,\"fabs_observation_mismatches\":%d,\"fmax_differences\":[", fabs_diff);
    for (unsigned i = 0; i < 10; ++i) for (unsigned j = 0; j < 10; ++j) {
        feclearexcept(FE_ALL_EXCEPT); errno = 73;
        double a = rtp_fmax(value(input[i]), value(input[j])); int af = fetestexcept(FE_ALL_EXCEPT), ae = errno;
        feclearexcept(FE_ALL_EXCEPT); errno = 73;
        double b = fmax(value(input[i]), value(input[j])); int bf = fetestexcept(FE_ALL_EXCEPT), be = errno;
        if (bits(a) != bits(b) || af != bf || ae != be) {
            printf("%s{\"x\":\"%016llx\",\"y\":\"%016llx\",\"source\":\"%016llx\","
                   "\"host\":\"%016llx\",\"source_fenv\":%d,\"host_fenv\":%d,\"source_errno\":%d,\"host_errno\":%d}",
                   fmax_diff ? "," : "", (unsigned long long)input[i], (unsigned long long)input[j],
                   (unsigned long long)bits(a), (unsigned long long)bits(b), af, bf, ae, be);
            ++fmax_diff;
        }
    }
    printf("],\"fmax_cases\":100,\"fmax_observation_mismatches\":%d,"
           "\"strcmp_a_z_source\":%d,\"strcmp_a_z_host\":%d}\n", fmax_diff,
           rtp_strcmp("a", "z"), strcmp("a", "z"));
    return mem_sign || str_sign;
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--musl", type=Path, required=True)
    parser.add_argument("--mingw", type=Path, required=True)
    parser.add_argument("--toolchain", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output = args.output.resolve()
    args.output.mkdir(parents=True, exist_ok=True)
    commands = []

    def run(argv, *, stdout=None):
        argv = list(map(str, argv))
        result = subprocess.run(argv, text=True, capture_output=True, check=False)
        commands.append({"argv": argv, "returncode": result.returncode,
                         "stdout": result.stdout, "stderr": result.stderr})
        (args.output / "commands.json").write_text(json.dumps(commands, indent=2) + "\n")
        if stdout is not None:
            Path(stdout).write_text(result.stdout)
        if result.returncode:
            raise RuntimeError(f"command failed: {argv!r}\n{result.stderr}")
        return result.stdout

    for root, expected in [(args.musl, MUSL_REV), (args.mingw, MINGW_REV)]:
        if run(["git", "-C", root, "rev-parse", "HEAD"]).strip() != expected:
            raise RuntimeError(f"unexpected source revision: {root}")
        if run(["git", "-C", root, "status", "--porcelain"]).strip():
            raise RuntimeError(f"source checkout is modified: {root}")
    tool = args.toolchain / "bin"
    cc = tool / "x86_64-w64-mingw32-clang"
    sources = {name: args.musl / rel for name, rel in LEAVES.items()}
    provenance = {"musl_revision": MUSL_REV, "mingw_revision": MINGW_REV,
                  "platform": platform.platform(), "libc": platform.libc_ver(),
                  "gcc": run(["gcc", "--version"]), "clang": run([cc, "--version"]),
                  "source_sha256": {str(path.relative_to(args.musl)): hashlib.sha256(path.read_bytes()).hexdigest()
                                    for path in sources.values()}}
    provenance["source_sha256"][ONEXIT] = hashlib.sha256((args.mingw / ONEXIT).read_bytes()).hexdigest()
    native = args.output / "native"
    guest = args.output / "guest"
    native.mkdir(exist_ok=True)
    guest.mkdir(exist_ok=True)
    native_objects, guest_objects = [], []
    for name, path in sources.items():
        obj = native / f"{name}.o"
        run(["gcc", "-O2", "-fno-builtin", "-fno-fast-math", f"-D{name}=rtp_{name}", "-c", path, "-o", obj])
        native_objects.append(obj)
        obj = guest / f"{name}.obj"
        run([cc, "-O2", "-fno-builtin", "-fno-fast-math", "-funwind-tables", "-ffunction-sections", "-fdata-sections",
             "-D_CRTBLD", "-D__LIBMSVCRT__", "-c", path, "-o", obj])
        guest_objects.append(obj)
    (native / "stateless.c").write_text(STATELESS_HARNESS)
    run(["gcc", "-O2", "-fno-builtin", "-fno-fast-math", native / "stateless.c", *native_objects,
         "-lm", "-o", native / "stateless"])
    stateless = json.loads(run([native / "stateless"], stdout=args.output / "stateless.json"))
    (native / "process.h").write_text(STATE_HEADER)
    (native / "stateful.c").write_text(STATE_HARNESS)
    run(["gcc", "-O2", "-I", native, "-Dcalloc=rtp_calloc", "-Drealloc=rtp_realloc", "-Dfree=rtp_free",
         "-c", args.mingw / ONEXIT, "-o", native / "onexit.o"])
    run(["gcc", "-O2", "-I", native, native / "stateful.c", native / "onexit.o", "-pthread", "-o", native / "stateful"])
    stateful = json.loads(run([native / "stateful"], stdout=args.output / "stateful.json"))
    run([cc, "-O2", "-fno-builtin", "-funwind-tables", "-ffunction-sections", "-fdata-sections", "-D_CRTBLD", "-D__LIBMSVCRT__",
         "-c", args.mingw / ONEXIT, "-o", guest / "onexit.obj"])
    run([tool / "llvm-nm", "--undefined-only", guest / "onexit.obj"], stdout=args.output / "onexit-undefined.txt")
    all_exports = list(LEAVES) + ["_initialize_onexit_table", "_register_onexit_function", "_execute_onexit_table"]
    for name, exports in [("all", all_exports), ("leaf", list(LEAVES)),
                          ("data_root", [*LEAVES, "__imp__register_onexit_function DATA"])]:
        (guest / f"{name}.def").write_text("LIBRARY rtp_provider\nEXPORTS\n" + "\n".join(exports) + "\n")
    lib = args.toolchain / "x86_64-w64-mingw32/lib/libmsvcrt-os.a"
    metrics = {}
    for name, definition, objects, optimize in [
        ("all", "all", [*guest_objects, guest / "onexit.obj"], "ref"),
        ("leaf_noref", "leaf", [*guest_objects, guest / "onexit.obj"], "noref"),
        ("leaf_gc", "leaf", [*guest_objects, guest / "onexit.obj"], "ref"),
        ("leaf_source", "leaf", guest_objects, "ref"),
        ("leaf_data_root", "data_root", [*guest_objects, guest / "onexit.obj"], "ref"),
    ]:
        # Clang's MinGW COFF objects use MinGW unwind-section associations.
        # /lldmingw preserves those associations; raw MSVC link mode does not.
        run([tool / "lld-link", "/lldmingw", "/dll", "/noentry", "/nodefaultlib", "/machine:x64", "/timestamp:0",
             f"/opt:{optimize}", "/opt:noicf", f"/def:{guest / (definition + '.def')}",
             f"/out:{guest / (name + '.dll')}", *objects, lib])
        details = run([tool / "llvm-readobj", "--file-headers", "--sections", "--coff-imports", "--coff-exports",
                       "--coff-tls-directory", "--unwind", guest / f"{name}.dll"], stdout=args.output / f"{name}-pe.txt")
        metrics[name] = {
            "file_bytes": (guest / f"{name}.dll").stat().st_size,
            "text_virtual_bytes": int(re.search(r"Name: \.text .*?VirtualSize: (0x[0-9A-F]+)", details, re.S)[1], 16),
            "code_raw_bytes": int(re.search(r"SizeOfCode: (\d+)", details)[1]),
            "export_count": len(re.findall(r"^Export \{", details, re.M)),
            "import_count": len(re.findall(r"^  Symbol:", details, re.M)),
            "import_libraries": re.findall(r"^Import \{\n  Name: (.+)", details, re.M),
            "entry_rva": re.search(r"AddressOfEntryPoint: (0x[0-9A-F]+)", details)[1],
            "exception_directory_size": int(re.search(r"ExceptionTableSize: (0x[0-9A-F]+)", details)[1], 16),
            "tls_directory_size": int(re.search(r"TLSTableSize: (0x[0-9A-F]+)", details)[1], 16),
            "unwind_entries": len(re.findall(r"^  RuntimeFunction \{", details, re.M)),
        }
    run([tool / "llvm-ar", "rcs", guest / "leaf.a", *guest_objects])
    results = {"provenance": provenance, "stateless": stateless, "stateful": stateful, "dll_metrics": metrics,
               "artifact_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                                   for path in sorted(guest.glob("*.dll"))},
               "artifact_bytes": {path.name: path.stat().st_size for path in sorted(guest.glob("*.dll"))},
               "static_archive_bytes": (guest / "leaf.a").stat().st_size}
    (args.output / "results.json").write_text(json.dumps(results, indent=2) + "\n")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
