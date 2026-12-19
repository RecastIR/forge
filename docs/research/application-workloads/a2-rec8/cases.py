"""A2.REC.8 offline check: does an emitted guest body depend on who calls it?

Assembles small synthetic PEs, lifts each with the focused probe and compares the
emitted LLVM bodies across caller sets. Generated guest code is never executed.

usage: cases.py PROBE LLVM_MC LLD_LINK SCRATCH_DIR > results.txt
"""
import difflib
import hashlib
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).parent
PROBE, MC, LINK = sys.argv[1:4]
SCRATCH = Path(sys.argv[4])
LIMIT = 30  # seconds for every subprocess

RET = (HERE / "shared-ret.s").read_text()
TAIL = (HERE / "shared-tail.s").read_text()
RET_LABELS = ("helper", "helper_zero", "helper_done", "callerA", "callerB", "root")
TAIL_LABELS = ("root", "leaf0", "leaf4")
DEFAULTS = {"a_argument": "xorl %ecx, %ecx"}

A, B = "callq callerA", "callq callerB"
AB, BA = A + "\n    " + B, B + "\n    " + A
RUN = "movl value(%rip), %ecx"
STORE = "movl %eax, (%rdx)"
A_STACK, B_STACK = "leaq 32(%rsp), %rdx", "leaq 40(%rsp), %rdx"
B_IMAGE = "leaq scratch(%rip), %rdx"
READ_R8, A_R8 = "addl %r8d, %eax", "movl $3, %r8d"
SHARED, OWN = ".byte 0xeb, 0x02, 0xcc, 0xcc", ".byte 0xc3, 0xcc, 0xcc, 0xcc"
# The root keeps incoming RBX in its own frame, which turns byte-origin tracking on.
MARKS = {"root_save": "movq %rbx, 32(%rsp)", "root_restore": "movq 32(%rsp), %rbx"}

# name: (template, labels, {marker: replacement}). The first sixteen were committed
# with the predictions. The rest were added after the first run to separate effects.
CASES = {
    "ret-A": (RET, RET_LABELS, {"calls": A}),
    "ret-B": (RET, RET_LABELS, {"calls": B}),
    "ret-AB": (RET, RET_LABELS, {"calls": AB}),
    "ret-BA": (RET, RET_LABELS, {"calls": BA}),
    "ptr-A": (RET, RET_LABELS, {"calls": A, "helper_extra": STORE, "a_prepare": A_STACK}),
    "ptr-B": (RET, RET_LABELS, {"calls": B, "helper_extra": STORE, "b_prepare": B_STACK}),
    "ptr-AB": (RET, RET_LABELS, {"calls": AB, "helper_extra": STORE, "a_prepare": A_STACK,
                                 "b_prepare": B_STACK}),
    "ptr-Bimage": (RET, RET_LABELS, {"calls": B, "helper_extra": STORE, "b_prepare": B_IMAGE}),
    "ptr-ABimage": (RET, RET_LABELS, {"calls": AB, "helper_extra": STORE,
                                      "a_prepare": A_STACK, "b_prepare": B_IMAGE}),
    "undef-A": (RET, RET_LABELS, {"calls": A, "helper_extra": READ_R8, "a_prepare": A_R8}),
    "undef-B": (RET, RET_LABELS, {"calls": B, "helper_extra": READ_R8}),
    "undef-AB": (RET, RET_LABELS, {"calls": AB, "helper_extra": READ_R8, "a_prepare": A_R8}),
    "tail-0": (TAIL, TAIL_LABELS, {"calls": "callq leaf0", "leaf4_bytes": SHARED}),
    "tail-04": (TAIL, TAIL_LABELS, {"calls": "callq leaf0\n    callq leaf4",
                                    "leaf4_bytes": SHARED}),
    "tail-40": (TAIL, TAIL_LABELS, {"calls": "callq leaf4\n    callq leaf0",
                                    "leaf4_bytes": SHARED}),
    "tail-own": (TAIL, TAIL_LABELS, {"calls": "callq leaf0\n    callq leaf4",
                                     "leaf4_bytes": OWN}),
    # Follow-up: caller A with a run-time argument, so no helper edge is pruned.
    "ret-Arun": (RET, RET_LABELS, {"calls": A, "a_argument": RUN}),
    "ret-ArunB": (RET, RET_LABELS, {"calls": AB, "a_argument": RUN}),
    # Follow-up: byte-origin tracking held on in every variant.
    "marks-A": (RET, RET_LABELS, {"calls": A, **MARKS}),
    "marks-Arun": (RET, RET_LABELS, {"calls": A, "a_argument": RUN, **MARKS}),
    "marks-B": (RET, RET_LABELS, {"calls": B, **MARKS}),
    "marks-AB": (RET, RET_LABELS, {"calls": AB, **MARKS}),
    "marks-BA": (RET, RET_LABELS, {"calls": BA, **MARKS}),
    "marks-ArunB": (RET, RET_LABELS, {"calls": AB, "a_argument": RUN, **MARKS}),
    # Follow-up: the undefined-register caller runs first.
    "undef-BA": (RET, RET_LABELS, {"calls": BA, "helper_extra": READ_R8, "a_prepare": A_R8}),
}

BODY = re.compile(r"^define [^\n]*@(forge_guest_[0-9a-f]+)\(.*?^}\n", re.M | re.S)
MARKER = re.compile(r"# ([a-z0-9_]+)$", re.M)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def lift(name):
    template, labels, edits = CASES[name]
    markers = MARKER.findall(template)
    assert not set(edits) - set(markers), name
    code = template
    for marker in markers:
        assert template.count("# " + marker + "\n") == 1, marker
        code = code.replace("# " + marker + "\n",
                            edits.get(marker, DEFAULTS.get(marker, "")) + "\n")
    folder = SCRATCH / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "case.s").write_text(code)
    subprocess.run([MC, "-triple=x86_64-pc-windows-msvc", "-filetype=obj", "case.s", "-o",
                    "case.obj"], cwd=folder, check=True, timeout=LIMIT)
    subprocess.run([LINK, "/threads:1", "/nodefaultlib", "/timestamp:0", "/entry:root",
                    "/subsystem:console", "/out:case.exe", "case.obj",
                    *("/export:" + label for label in labels)],
                   cwd=folder, check=True, timeout=LIMIT, capture_output=True)
    run = subprocess.run([PROBE, "case.exe"], cwd=folder, text=True, capture_output=True,
                         timeout=LIMIT)
    (folder / "module.ll").write_text(run.stdout)
    (folder / "stderr.txt").write_text(run.stderr)
    found = {label: int(rva, 16) for label, rva in re.findall(r"^; label (\S+) (\S+)$",
                                                              run.stdout, re.M)}
    bodies = {match.group(1): match.group(0) for match in BODY.finditer(run.stdout)}
    pe = hashlib.sha256((folder / "case.exe").read_bytes()).hexdigest()[:16]
    return {"status": run.returncode, "stderr": run.stderr.strip(), "labels": found,
            "bodies": bodies, "pe": pe, "module": run.stdout}


def body(name, label):
    result = RESULTS[name]
    if result["status"] != 0:
        return None
    text = result["bodies"].get("forge_guest_%x" % result["labels"][label])
    if text is not None:
        (SCRATCH / "emitted").mkdir(exist_ok=True)
        (SCRATCH / "emitted" / ("%s-%s.ll" % (label, name))).write_text(text)
    return text


def block(text, rva):
    """One LLVM basic block of a guest body, from its label to the next label."""
    match = re.search(r"^rva_%x:.*?(?=^\S+:|^})" % rva, text, re.M | re.S)
    return match.group(0) if match else None


def blocks(text):
    return " ".join(re.findall(r"^(rva_[0-9a-f]+):", text, re.M))


def facts(text):
    """Objective counts used to locate return authority."""
    return ("stack byte or mark addresses=%d, comparisons with a guest VA=%d, "
            "register-mark checks=%d, native returns true/false=%d/%d" %
            (len(re.findall(r"getelementptr inbounds i8, ptr %[12],", text)),
             len(re.findall(r"icmp eq i64 %\d+, \d{9,}$", text, re.M)),
             len(re.findall(r"load i64, ptr %\d+, align 4\n  %\d+ = (?:trunc i64 %\d+ to i\d+\n"
                            r"  %\d+ = )?icmp eq i\d+ %\d+, -1$", text, re.M)),
             text.count("ret i1 true"), text.count("ret i1 false")))


def compare(left, right, label="helper", show=0):
    a, b = body(left, label), body(right, label)
    lines = list(difflib.unified_diff(a.splitlines(), b.splitlines(), left, right, lineterm="",
                                      n=1))
    (SCRATCH / "diffs").mkdir(exist_ok=True)
    (SCRATCH / "diffs" / ("%s-%s__%s.diff" % (label, left, right))).write_text(
        "\n".join(lines) + "\n")
    added = sum(line.startswith("+") and not line.startswith("+++") for line in lines)
    removed = sum(line.startswith("-") and not line.startswith("---") for line in lines)
    print("%s %s -> %s: %s" % (label, left, right, "identical" if a == b else
                               "differs, -%d +%d lines" % (removed, added)))
    for line in lines[:show]:
        print("    " + line)


RESULTS = {name: lift(name) for name in CASES}

print("# A2.REC.8 offline check results")
print("# Evidence class: emitted (verified LLVM IR). Nothing here was executed.")
print("# Body digests are the first 16 hex digits of SHA-256 over the printed function.\n")
print("## Cases")
for name, result in RESULTS.items():
    if result["status"] == 0:
        listing = " ".join("%s=%s" % (label, sha(text)) for label in CASES[name][1]
                           if label in result["labels"] and (text := body(name, label)))
        print("%-12s pe=%s lifted module=%s bytes=%d\n             %s" %
              (name, result["pe"], sha(result["module"]), len(result["module"]), listing))
    else:
        print("%-12s pe=%s refused status=%d\n             %s" %
              (name, result["pe"], result["status"], result["stderr"]))

done = RESULTS["ret-AB"]["labels"]["helper_done"]
print("\n## P1 return authority")
tails = {name: block(body(name, "helper"), done) for name in ("ret-A", "ret-B", "ret-AB",
                                                              "ret-BA")}
print("block at helper_done identical text in ret-A, ret-B, ret-AB, ret-BA:",
      None not in tails.values() and len(set(tails.values())) == 1)
print("block at helper_done present:", {name: text is not None for name, text in tails.items()})
for name in ("ret-A", "ret-AB", "marks-AB"):
    print("helper  in %-8s %s" % (name, facts(body(name, "helper"))))
for label in ("callerA", "callerB"):
    text = body("ret-AB", label)
    print("%s in ret-AB   %s" % (label, facts(text)))
    print("%s in ret-AB   guest VAs compared: %s" %
          (label, re.findall(r"icmp eq i64 %\d+, (\d{9,})$", text, re.M)))
print("last five instructions of the helper in ret-A and ret-AB:")
for name in ("ret-A", "ret-AB"):
    print("    " + " | ".join(line.strip() for line in
                              body(name, "helper").splitlines()[-6:-1]))

print("\n## P2 coupling control: a caller constant prunes a helper edge")
for name in ("ret-A", "ret-Arun", "ret-B", "ret-AB", "ret-BA"):
    text = body(name, "helper")
    print("%-9s helper blocks: %-34s conditional branches on the guest compare: %d" %
          (name, blocks(text), len(re.findall(r"br i1 %\d+, label %rva_", text))))
compare("ret-A", "ret-AB")
compare("ret-A", "ret-Arun")

print("\n## P3 same helper bytes and CFG, different caller sets")
compare("ret-B", "ret-AB")
compare("ret-AB", "ret-BA")
compare("ret-B", "ret-ArunB")
compare("ret-Arun", "ret-B")
print("with byte-origin tracking held on in every variant:")
for right in ("marks-B", "marks-AB", "marks-BA", "marks-ArunB"):
    compare("marks-Arun", right)
compare("marks-A", "marks-AB")
compare("ret-Arun", "marks-Arun")
compare("ret-B", "marks-B")
print("callers alone and beside the other caller:")
compare("ret-A", "ret-AB", "callerA")
compare("marks-A", "marks-AB", "callerA")
compare("ret-B", "ret-AB", "callerB")

print("\n## P3 memory route: the helper stores through a caller-supplied pointer")
for name in ("ptr-A", "ptr-B", "ptr-AB", "ptr-Bimage", "ptr-ABimage"):
    text = body(name, "helper")
    print("%-11s helper=%s image resolver calls=%d process resolver calls=%d" %
          (name, sha(text), text.count("@forge_image_address("),
           text.count("@forge_rt_resolve_process_scalar(")))
compare("ptr-B", "ptr-AB")
compare("ptr-Bimage", "ptr-ABimage")
compare("ptr-AB", "ptr-ABimage")

print("\n## P4 definedness: one caller leaves R8 undefined")
for name in ("undef-A", "undef-B", "undef-AB", "undef-BA"):
    result = RESULTS[name]
    print("%-8s %s" % (name, "lifted" if result["status"] == 0 else result["stderr"]))

print("\n## P5 shared tail: REC.1 bytes as two inferred leaves")
for name in ("tail-0", "tail-04", "tail-40", "tail-own"):
    result = RESULTS[name]
    print("%-8s %s" % (name, "lifted, bodies: " + " ".join(sorted(result["bodies"]))
                       if result["status"] == 0 else result["stderr"]))
