"""Build only synthetic PE inputs, using the integration test's linker flags."""
from contextlib import contextmanager
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path[:0] = [str(ROOT / "tests/integration"), str(HERE.parent / "a2-rec5-release")]
import test_local_call as suite
from checked_call import ALIAS, combined_image, import_failures, procedure
from events import require


@contextmanager
def fixture():
    suite.MC, suite.LINK, suite.DLLTOOL = [
        Path(os.environ["L"], name) for name in ("llvm-mc", "lld-link", "llvm-dlltool")]
    suite.CONTRACT = Path(os.environ["T"], "focus/out/contract")
    case = suite.LocalCall()
    try:
        case.setUpClass()
        yield case
    finally:
        case.doClassCleanups()


def bounded(case, reverse):
    source = (ROOT / "tests/fixtures/executable-bounded-call.s").read_text()
    macros = source[source.index(".macro runner_frame"):source.index("runner run_count,")]
    require(macros.count(".macro ") == 4 and macros.count("callq *(%rbx)") == 1,
            "runner fixture drift")
    labels = ("entry", "invoke", "resume", "first", "second", "count_table")
    code = ".text\n.globl " + ", ".join(labels) + "\n" + macros
    code += "runner entry, count_table, invoke, resume\n"
    functions = [procedure("first", "movl $101, %eax\nretq"),
                 procedure("second", "movl $202, %eax\nretq")]
    code += "".join(reversed(functions) if reverse else functions)
    code += ".data\n.p2align 3\ncount_table: .quad 2, first, second\n"
    return case.assemble(code, "entry", labels)


def controls(case, reverse):
    yield "direct", case.dispatch_image(reverse=reverse, transfer="callq first")
    yield "bounded", bounded(case, reverse)
    yield "cell", case.dispatch_image(reverse=reverse)
    yield "alias", case.dispatch_image(reverse=reverse, before=ALIAS)
    yield "combined", combined_image(case, reverse)
