"""Compare the readiness renderers of two contract executables on synthetic fixtures.

Usage: renderers.py START CANDIDATE LLVM_MC LLD_LINK LLVM_DLLTOOL

START is the contract executable of the starting revision with the `readiness` mode added.
It prints one TSV row per fixture. Nothing here reads an application binary.
"""
import json
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tests/integration"))
import test_local_call as contract  # noqa: E402
from pe_layout import Layout  # noqa: E402

START, CANDIDATE = sys.argv[1:3]
contract.CONTRACT, contract.MC, contract.LINK, contract.DLLTOOL = CANDIDATE, *sys.argv[3:6]


def require(condition, message):
    # Not an assert: the replay also runs this file with -O.
    if not condition:
        raise ValueError(message)


class Fixtures(contract.LocalCall):
    def runTest(self):
        pass


def tls(data):
    layout = Layout(data)
    struct.pack_into("<II", data, layout.directories + 9 * 8, min(layout.dir64_fields()) + 16, 40)


BROKEN = """.text
.seh_proc broken
broken:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    callq Unknown
    addq $40, %rsp
    retq
.seh_endproc
"""
SECOND = ".globl invoke_two\nload_two: movq cell(%rip), %rax\ninvoke_two: callq *%rax"
CASES = [
    ("admitted", {}, None),
    ("later body fails", dict(later="callq broken", extra=BROKEN), None),
    ("target body fails", dict(edits=[("movl %ecx, %ebx", ".byte 0x06")]), None),
    ("generation fails", dict(edits=[("movl %ecx, %ebx", "ud2")]), None),
    ("two sites", dict(later=SECOND, exports=("invoke_two",)), None),
    ("late producer bypass", dict(later="movq cell(%rip), %rax\njmp invoke"), None),
    ("import slot", dict(edits=[("movq cell(%rip)", "movq __imp___iob_func(%rip)")]), None),
    ("startup refuses", dict(extra=".quad 0, 0, 0, callbacks, 0\ncallbacks: .quad accessor, 0"), tls),
]


# The one normalization: this change reworded the note that ends a prefix-proof refusal.
OLD_NOTE = "; the cell is not load-only: "


def render(executable, pe):
    result = subprocess.run([executable, "readiness", pe], text=True, capture_output=True, timeout=30,
                            check=True)
    require(result.stderr == "", result.stderr)
    require(OLD_NOTE not in result.stdout or executable == START, "the candidate printed the old note")
    head, _, rest = result.stdout.replace(OLD_NOTE, contract.NOTE).partition("text\n")
    text, _, encoded = rest.partition("json\n")
    labels = {name: int(value) for name, value in (row.split()[1:] for row in head.splitlines())}
    return text.splitlines(), json.loads(encoded), labels


def without_basis(text, document):
    """Remove only what this change added."""
    rows = 0
    for group in ("calls", "unresolved_calls"):
        for row in document["context"][group]:
            rows += row.pop("writable_cell", None) is not None
    kept = [line for line in text if not line.startswith("    through writable cell ")]
    require(len(text) - len(kept) == rows, "a basis row and its text line disagree")
    return kept, document, rows


def cell_calls(text, document, labels):
    """Everything either renderer says about the calls through the cell."""
    sites = {hex(labels[name]) for name in ("invoke", "invoke_two") if name in labels}
    context = document["context"]
    rows = [row for group in ("calls", "unresolved_calls") for row in context[group]
            if row["instruction_rva"] in sites]
    lines = [line for line in text if any(f" at {site}" in line for site in sites)]
    return lines, rows


def main():
    Fixtures.setUpClass()
    fixtures = Fixtures()
    print("fixture\tcell\tcode\tbasis rows at start\tbasis rows at candidate\tstart equals candidate without them")
    try:
        for name, options, patch in CASES:
            seen = {}
            for guarded in (True, False):
                data = fixtures.image(guarded=guarded, **options)
                if patch:
                    patch(data)
                pe = fixtures.folder / "input.exe"
                pe.write_bytes(data)
                *before, labels = render(START, pe)
                *after, _ = render(CANDIDATE, pe)
                require("writable_cell" not in json.dumps(before[1]) and
                        not any("through writable cell" in line for line in before[0]),
                        f"{name}: the starting revision printed a basis")
                kept, document, rows = without_basis(*after)
                require([kept, document] == before, f"{name}: another field or line changed")
                seen[guarded] = (rows, cell_calls(*before, labels))
                print(f"{name}\t{'unreferenced' if guarded else 'referenced'}\t{document['code']}\t0\t{rows}\tyes")
            # Where both cells admit the same sites, the starting revision reports a guarded
            # and a proved admission identically. The prefix proof can refuse one side.
            if seen[True][0] == seen[False][0] > 0:
                require(seen[True] == seen[False],
                        f"{name}: the starting revision told the two admissions apart")
    finally:
        Fixtures.doClassCleanups()


if __name__ == "__main__":
    main()
