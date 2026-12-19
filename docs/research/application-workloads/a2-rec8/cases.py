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

CALL_A, CALL_B = "callq callerA", "callq callerB"
STORE = "movl %eax, (%rdx)"
A_STACK, B_STACK = "leaq 32(%rsp), %rdx", "leaq 40(%rsp), %rdx"
B_IMAGE = "leaq scratch(%rip), %rdx"
READ_R8, A_R8 = "addl %r8d, %eax", "movl $3, %r8d"
SHARED, OWN = ".byte 0xeb, 0x02, 0xcc, 0xcc", ".byte 0xc3, 0xcc, 0xcc, 0xcc"

# name: (template, labels, {marker: replacement})
CASES = {
    "ret-A": (RET, RET_LABELS, {"calls": CALL_A}),
    "ret-B": (RET, RET_LABELS, {"calls": CALL_B}),
    "ret-AB": (RET, RET_LABELS, {"calls": CALL_A + "\n    " + CALL_B}),
    "ret-BA": (RET, RET_LABELS, {"calls": CALL_B + "\n    " + CALL_A}),
    "ptr-A": (RET, RET_LABELS, {"calls": CALL_A, "helper_extra": STORE, "a_prepare": A_STACK}),
    "ptr-B": (RET, RET_LABELS, {"calls": CALL_B, "helper_extra": STORE, "b_prepare": B_STACK}),
    "ptr-AB": (RET, RET_LABELS, {"calls": CALL_A + "\n    " + CALL_B, "helper_extra": STORE,
                                 "a_prepare": A_STACK, "b_prepare": B_STACK}),
    "ptr-Bimage": (RET, RET_LABELS, {"calls": CALL_B, "helper_extra": STORE,
                                     "b_prepare": B_IMAGE}),
    "ptr-ABimage": (RET, RET_LABELS, {"calls": CALL_A + "\n    " + CALL_B,
                                      "helper_extra": STORE, "a_prepare": A_STACK,
                                      "b_prepare": B_IMAGE}),
    "undef-A": (RET, RET_LABELS, {"calls": CALL_A, "helper_extra": READ_R8, "a_prepare": A_R8}),
    "undef-B": (RET, RET_LABELS, {"calls": CALL_B, "helper_extra": READ_R8}),
    "undef-AB": (RET, RET_LABELS, {"calls": CALL_A + "\n    " + CALL_B,
                                   "helper_extra": READ_R8, "a_prepare": A_R8}),
    "tail-0": (TAIL, TAIL_LABELS, {"calls": "callq leaf0", "leaf4_bytes": SHARED}),
    "tail-04": (TAIL, TAIL_LABELS, {"calls": "callq leaf0\n    callq leaf4",
                                    "leaf4_bytes": SHARED}),
    "tail-40": (TAIL, TAIL_LABELS, {"calls": "callq leaf4\n    callq leaf0",
                                    "leaf4_bytes": SHARED}),
    "tail-own": (TAIL, TAIL_LABELS, {"calls": "callq leaf0\n    callq leaf4",
                                     "leaf4_bytes": OWN}),
}

BODY = re.compile(r"^define [^\n]*@(forge_guest_[0-9a-f]+)\(.*?^}\n", re.M | re.S)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def lift(name):
    template, labels, edits = CASES[name]
    code = template
    for marker in re.findall(r"# ([a-z0-9_]+)$", template, re.M):
        assert template.count("# " + marker + "\n") == 1, marker
        code = code.replace("# " + marker + "\n", edits.get(marker, "") + "\n")
    assert not set(edits) - set(re.findall(r"# ([a-z0-9_]+)$", template, re.M)), name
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
    labels = {label: int(rva, 16) for label, rva in re.findall(r"^; label (\S+) (\S+)$",
                                                               run.stdout, re.M)}
    bodies = {match.group(1): match.group(0) for match in BODY.finditer(run.stdout)}
    pe = hashlib.sha256((folder / "case.exe").read_bytes()).hexdigest()[:16]
    return {"status": run.returncode, "stderr": run.stderr.strip(), "labels": labels,
            "bodies": bodies, "pe": pe, "module": run.stdout}


def body(result, label):
    return result["bodies"].get("forge_guest_%x" % result["labels"][label])


def block(text, rva):
    """One LLVM basic block of a guest body, from its label to the next label."""
    match = re.search(r"^rva_%x:.*?(?=^\S+:|^})" % rva, text, re.M | re.S)
    return match.group(0) if match else None


def blocks(text):
    return re.findall(r"^(rva_[0-9a-f]+):", text, re.M)


def diff(left, right, a, b):
    lines = list(difflib.unified_diff(left.splitlines(), right.splitlines(), a, b, lineterm="",
                                      n=1))
    return "\n".join("    " + line for line in lines) or "    (identical)"


results = {name: lift(name) for name in CASES}

print("# A2.REC.8 offline check results")
print("# Evidence class: emitted (verified LLVM IR). Nothing here was executed.\n")
print("## Cases")
for name, result in results.items():
    if result["status"] == 0:
        listing = " ".join("%s=%s" % (label, sha(text)) for label in CASES[name][1]
                           if result["labels"].get(label) is not None
                           and (text := body(result, label)))
        print("%-12s pe=%s lifted module=%s bytes=%d\n             %s" %
              (name, result["pe"], sha(result["module"]), len(result["module"]), listing))
    else:
        print("%-12s pe=%s refused status=%d\n             %s" %
              (name, result["pe"], result["status"], result["stderr"]))

ret = {key: results["ret-" + key] for key in ("A", "B", "AB", "BA")}
helper = {key: body(value, "helper") for key, value in ret.items()}
done = ret["AB"]["labels"]["helper_done"]
print("\n## P1 return authority: the helper's block holding its RET")
tails = {key: block(text, done) for key, text in helper.items()}
print("identical in A, B, AB, BA:", len(set(tails.values())) == 1 and None not in tails.values())
print("helper RET block as emitted (ret-AB):")
print("\n".join("    " + line for line in tails["AB"].splitlines()))
for key in ("A", "B"):
    caller = body(ret["AB"], "caller" + key)
    checks = [line.strip() for line in caller.splitlines()
              if re.search(r"icmp eq i64 .*, \d{6,}$", line.strip())]
    print("caller%s constants compared after the call (ret-AB): %s" % (key, checks))

print("\n## P2 coupling control: a caller constant prunes a helper edge")
for key in ("A", "B", "AB", "BA"):
    print("ret-%-2s helper blocks: %s" % (key, " ".join(blocks(helper[key]))))
print("helper differs between ret-A and ret-AB:", helper["A"] != helper["AB"])

print("\n## P3 anything else: same helper bytes, same CFG, different caller sets")
print("helper identical in ret-B, ret-AB, ret-BA:",
      helper["B"] == helper["AB"] == helper["BA"])
print("diff helper ret-B -> ret-AB:")
print(diff(helper["B"], helper["AB"], "ret-B", "ret-AB"))
print("diff helper ret-A -> ret-AB:")
print(diff(helper["A"], helper["AB"], "ret-A", "ret-AB"))
for key in ("A", "B"):
    alone, both = body(ret[key], "caller" + key), body(ret["AB"], "caller" + key)
    print("caller%s identical alone and in ret-AB: %s" % (key, alone == both))

print("\n## P3 memory route: the helper stores through a caller-supplied pointer")
ptr = {key: results["ptr-" + key] for key in ("A", "B", "AB", "Bimage", "ABimage")}
store = {key: body(value, "helper") if value["status"] == 0 else None
         for key, value in ptr.items()}
for key, text in store.items():
    print("ptr-%-8s %s" % (key, "helper=" + sha(text) if text else
                           "refused: " + ptr[key]["stderr"]))
for left, right in (("A", "AB"), ("B", "AB"), ("B", "Bimage"), ("AB", "ABimage")):
    if store[left] and store[right]:
        print("diff helper ptr-%s -> ptr-%s:" % (left, right))
        print(diff(store[left], store[right], "ptr-" + left, "ptr-" + right))

print("\n## P4 definedness: one caller leaves R8 undefined")
for key in ("A", "B", "AB"):
    result = results["undef-" + key]
    print("undef-%-2s %s" % (key, "lifted" if result["status"] == 0 else result["stderr"]))

print("\n## P5 shared tail: REC.1 bytes as two inferred leaves")
for key in ("0", "04", "40", "own"):
    result = results["tail-" + key]
    print("tail-%-3s %s" % (key, "lifted, bodies: " + " ".join(sorted(result["bodies"]))
                            if result["status"] == 0 else result["stderr"]))
