"""Apply an additional kernel-level no-socket filter to this process and children."""
import ctypes as c
import runpy
import sys
lib = c.CDLL('libseccomp.so.2')
lib.seccomp_init.restype = c.c_void_p
ctx = c.c_void_p(lib.seccomp_init(0x7fff0000))
assert ctx
assert lib.seccomp_rule_add(ctx, 0x00050001, lib.seccomp_syscall_resolve_name(b'socket'), 0) == 0
assert lib.seccomp_load(ctx) == 0
sys.argv.pop(0)
runpy.run_path(sys.argv[0],run_name='__main__')
