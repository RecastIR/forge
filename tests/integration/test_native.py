"""Compile lifted PE bytes with LLVM. Exercise a native C call on Apple Silicon."""
import itertools
import json
import faulthandler
from pathlib import Path
import platform
import operator
import os
import random
import re
import subprocess
import sys
import tempfile
import time

from pe_layout import Layout
from unicorn_reference import original_results

MODE, FORGE, FIXTURES, OPT, LLC, READOBJ, HARNESS_OBJECT, *HARNESS_LINKER = sys.argv[1:]
MASK = (1 << 64) - 1


def run(*args, **kwargs):
    return subprocess.run(args, check=True, capture_output=True, timeout=45, **kwargs).stdout


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def record_reference_batch(path, name, rva, inputs, status, elapsed_seconds=None):
    # Keep nondeterministic timings out of the CTest behavioral output, which
    # the native concurrency qualification compares byte-for-byte. The existing
    # failed-native artifact already retains Testing/Temporary/*.log.
    row = {"case": name, "rva": hex(rva), "inputs": inputs, "status": status}
    if elapsed_seconds is not None:
        row["elapsed_seconds"] = elapsed_seconds
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(row, sort_keys=True) + "\n")


def check_ir(path, rva, wrapper):
    module = path.read_text()
    internal = f"define internal void @forge_lifted_{rva:x}("
    check(internal in module, f"{path.name} missing {internal}")
    # O2 can infer return attributes such as noundef and range.
    definitions = [line for line in module.splitlines() if line.startswith("define ") and " @forge_lifted(" in line]
    check(len(definitions) == int(wrapper), f"{path.name} wrapper={wrapper}")
    if wrapper:
        signature = r"^define (?:(?:noundef|range\(i64 -?\d+, -?\d+\)) )*i64 @forge_lifted\(i64 %\w+, i64 %\w+\)"
        check(re.match(signature, definitions[0]), definitions[0])


def report(image):
    return json.loads(run(FORGE, "inspect", image, "--format", "json"))["modules"][0]


def cases(work):
    root = Path(FIXTURES)
    add = root / "add.exe"
    yield "C addition", add, int(report(add)["entry_point_rva"], 16), lambda a, b: a+b
    image = root / "arithmetic.exe"
    exports = {e["names"][0]: int(e["rva"], 16) for e in report(image)["exports"]}

    def signed(x, width=64):
        return x - (1 << width) if x >> (width - 1) else x

    for name, reference in [
            ("entry", lambda a, b: a-b), ("product", lambda a, b: a*b),
            ("expr", lambda a, b: a + b*4 - 7 - 128),
            ("low_product", lambda a, b: (a*b-1) & 0xffffffff),
            ("select_signed", lambda a, b: min(signed(a), signed(b))),
            ("zero32", lambda a, b: 0), ("zero64", lambda a, b: 0),
            ("immediates", lambda a, b: ((a + 8*b - 3 - 0x12345678) & 0xffffffff) - 100000)]:
        yield name, image, exports[name], reference

    stack_image = root / "stack.exe"
    stack_exports = {name: int(e["rva"], 16) for e in report(stack_image)["exports"] for name in e["names"]}
    yield ("rep stosq", stack_image, stack_exports["repeat_qword"],
           lambda a, b: 3 * b + (24 if a == 0 else -8) + int(b == 0))
    yield ("rep stosq at a branch join", stack_image, stack_exports["repeat_join"],
           lambda a, b: b if a else 17)
    yield ("locked compare and exchange", stack_image, stack_exports["atomic_lock"],
           lambda a, b: b + (0x123456789abcdef0 if a == b else b) + 0x42 + int(a < b) + 2 * (a == b))

    # Every path executes the CS-prefixed NOP. Its decorative address is derived from
    # the input operand and is never accessed.
    cfg_image = root / "cfg.exe"
    cfg_exports = {name: int(e["rva"], 16) for e in report(cfg_image)["exports"] for name in e["names"]}

    def prefixed_nop(a, b):
        value = (0x7ff0000000000000 + a) & MASK
        return value ^ b if signed(a) < signed(b) else value - b
    yield "CS-prefixed NOP", cfg_image, cfg_exports["cfg_prefixed_nop"], prefixed_nop

    # Each admitted 0F 1F /0 spelling has a decorative operand built from undefined
    # registers or unmapped addresses. CMP's flags cross six NOPs to JL.
    def multibyte_nop(a, b):
        value = (a + 0x1234) & MASK
        return value ^ b if signed(a) < signed(b) else value - b
    yield "multibyte NOP spellings", cfg_image, cfg_exports["cfg_multibyte_nop"], multibyte_nop

    # Each branch returns distinct constants even when the compared operands are equal.
    original = image.read_bytes()
    layout = Layout(original)
    conditions = [
        (0x72, operator.lt, False), (0x73, operator.ge, False), (0x74, operator.eq, False),
        (0x75, operator.ne, False), (0x76, operator.le, False), (0x77, operator.gt, False),
        (0x7c, operator.lt, True), (0x7d, operator.ge, True), (0x7e, operator.le, True),
        (0x7f, operator.gt, True)]
    for name, width, prefix, taken, fallthrough in [
            ("select_unsigned", 32, bytes.fromhex("39 d1 72"), MASK, 0),
            ("equal", 64, bytes.fromhex("48 39 d1 75"), 0, 1)]:
        start = layout.file_offset(exports[name])
        check(original.startswith(prefix, start), f"unexpected CMP/Jcc encoding in {name}")
        for opcode, pred, is_signed in conditions:
            data = bytearray(original)
            data[start + len(prefix) - 1] = opcode
            variant = work / f"jcc-{width}-{opcode:x}.exe"
            variant.write_bytes(data)

            def reference(a, b, width=width, pred=pred, is_signed=is_signed,
                          taken=taken, fallthrough=fallthrough):
                mask = (1 << width) - 1
                a, b = a & mask, b & mask
                if is_signed:
                    a, b = signed(a, width), signed(b, width)
                return taken if pred(a, b) else fallthrough

            yield f"Jcc {width} {opcode:x}", variant, exports[name], reference

    # Change only the SUB opcode in the linked PE, preserving its RVA and signature.
    patched = bytearray(image.read_bytes())
    start = Layout(patched).file_offset(exports["entry"])
    check(patched.startswith(bytes.fromhex("48 89 c8 48 29 d0 c3"), start), "unexpected SUB fixture")
    patched[start+4] = 0x01
    image = work / "patched.exe"
    image.write_bytes(patched)
    yield "patched addition", image, exports["entry"], lambda a, b: a+b


def check_harness_input(exe, directory):
    empty = subprocess.run([exe], input=b"", capture_output=True, timeout=45)
    check((empty.returncode, empty.stdout, empty.stderr) == (0, b"", b""), ("empty input", empty))
    check(run(exe, input=b"1 2") == b"3\n", "complete pair at EOF")
    for tail in (b"4", b"4 ", b"0x"):
        partial = subprocess.run([exe], input=b"1 2\n" + tail, capture_output=True, timeout=45)
        check((partial.returncode, partial.stdout, partial.stderr) == (1, b"3\n", b""),
              ("incomplete pair at EOF", tail, partial))

    fd = os.open(directory, os.O_RDONLY)
    try:
        unreadable = subprocess.run([exe], stdin=fd, capture_output=True, timeout=45)
    finally:
        os.close(fd)
    check((unreadable.returncode, unreadable.stdout, unreadable.stderr) == (1, b"", b""),
          ("unreadable input", unreadable))


def main():
    # A timed-out process must leave its last entered case visible in CTest's
    # retained log instead of losing buffered progress when CTest terminates it.
    sys.stdout.reconfigure(line_buffering=True)
    if MODE != "codegen" and (platform.system(), platform.machine()) != ("Darwin", "arm64"):
        print("Native execution requires an Apple Silicon host.")
        return 77
    if MODE == "differential":
        try:
            import unicorn
        except ModuleNotFoundError:
            print("Optional Unicorn x86 oracle unavailable.")
            return 77
        print("Unicorn", unicorn.__version__)
        reference_timings = Path(FIXTURES).resolve().parents[1] / "Testing/Temporary/reference-batches.log"
        reference_timings.parent.mkdir(parents=True, exist_ok=True)
        reference_timings.write_text("", encoding="utf-8")
    edges = [0, 1, 2, 0x7fffffff, 0x80000000, 0xffffffff, 1 << 32,
             (1 << 63)-2, (1 << 63)-1, 1 << 63, MASK-1, MASK]
    vectors = list(itertools.product(edges, repeat=2))
    rng = random.Random(0xF047E)
    vectors.extend((rng.getrandbits(64), rng.getrandbits(64)) for _ in range(128))
    stdin = "".join(f"{a:x} {b:x}\n" for a, b in vectors)
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        ir, optimized, obj, exe = (work / f for f in ["lift.ll", "opt.ll", "func.o", "harness"])
        for name, image, rva, reference in cases(work):
            expected = [reference(a, b) & MASK for a, b in vectors]
            if MODE == "differential":
                print(name, hex(rva), "unicorn", len(vectors), "starting; fresh engine per input")
                record_reference_batch(reference_timings, name, rva, len(vectors), "starting")
                begin = time.monotonic()
                status = "failed"
                try:
                    expected = original_results(image, rva, vectors)
                    status = "completed"
                finally:
                    record_reference_batch(reference_timings, name, rva, len(vectors), status,
                                           time.monotonic() - begin)
                print(name, hex(rva), "unicorn", len(expected), "completed; fresh engine per input")
            cmd = [FORGE, "lift", image, "--rva", hex(rva), "--output", ir]
            if MODE == "codegen":
                run(*cmd)
                check_ir(ir, rva, wrapper=False)
                run(OPT, "-S", "-passes=default<O2>", ir, "-o", optimized)
                check_ir(optimized, rva, wrapper=False)
                run(LLC, "-O=2", "-filetype=obj", optimized, "-o", obj)
                check(b"Mach-O arm64" in run(READOBJ, "--file-headers", obj), name)
            run(*cmd, "--signature", "i64(i64,i64)")
            check_ir(ir, rva, wrapper=True)
            run(OPT, "-passes=verify", "-disable-output", ir)
            run(OPT, "-S", "-passes=default<O2>", ir, "-o", optimized)
            check_ir(optimized, rva, wrapper=True)
            for source in ([optimized] if MODE == "codegen" else [ir, optimized]):
                # Both IR configurations use the same explicit machine-code
                # optimization level. Baseline IR does not mean -O0 codegen.
                run(LLC, "-O=2", "-filetype=obj", source, "-o", obj)
                check(b"Mach-O arm64" in run(READOBJ, "--file-headers", obj), name)
                if MODE == "codegen":
                    continue
                run(*HARNESS_LINKER, HARNESS_OBJECT, obj, "-o", exe)
                if MODE == "native" and name == "C addition" and source == ir:
                    check_harness_input(exe, work)
                actual = [int(s, 16) for s in run(exe, input=stdin, text=True).splitlines()]
                check(len(actual) == len(expected), (name, source.name, len(actual), len(expected)))
                for pair, got, want in zip(vectors, actual, expected):
                    if got != want:
                        raise AssertionError((name, source.name, pair, hex(got), hex(want)))
                print(name, hex(rva), "baseline" if source == ir else "o2", len(actual),
                      "compared; llc -O=2")
            print(name, hex(rva), MODE, len(vectors) if MODE != "codegen" else "OK")
    return 0


if __name__ == "__main__":
    try:
        if MODE == "differential":
            # Dump the stalled Python/native-call boundary before CTest's
            # 180-second deadline. This watchdog only writes a traceback; it
            # does not interrupt the emulator or alter its execution limits.
            faulthandler.dump_traceback_later(150)
        sys.exit(main())
    except subprocess.CalledProcessError as error:
        print(error.stderr, file=sys.stderr)
        raise
    finally:
        if MODE == "differential":
            faulthandler.cancel_dump_traceback_later()
