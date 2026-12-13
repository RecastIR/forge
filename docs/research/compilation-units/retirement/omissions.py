"""Compile private Go overlays and require the exact independently observed failure."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[4]
PACKAGE = ROOT / "tools/compilation-units"
NORMAL = "exit,members,exit,members,wait,probe"
CASES = {
    # Name, source anchor, replacement, test mode, required boundary trace and diagnosis.
    "premature-reap": ("o.settle(until)", "o.finishWait(until)\n o.settle(until)",
                       "ordinary", "exit,members,wait", "boundary ordering mismatch"),
    "post-release-stop": ("o.closed = true", "o.closed = true\n o.ops.stop(r.PID)",
                          "ordinary", NORMAL + ",destructive-intent", "boundary ordering mismatch"),
    "duplicate-reap": ("o.confirmAbsence(until)", "o.confirmAbsence(until)\n o.ops.reap(r.PID)",
                       "ordinary", NORMAL + ",wait", "boundary ordering mismatch"),
    "cancellation-bypass": ("return o.retire()", "if ctx.Err()!=nil {o.ops.stop(r.PID)}\n return o.retire()",
                            "cancel", "exit,destructive-intent,members,exit,members,wait,probe",
                            "boundary ordering mismatch"),
    "no-settlement": ("o.settle(until)", "/* omitted */", "ordinary", "exit,members,wait,probe",
                      "boundary ordering mismatch"),
    "cleanup-replaces-primary": ("o.closed = true", "o.closed = true\n if o.err!=nil {o.row.ReturnCode=nil}",
                                 "cleanup-failure", NORMAL, "primary lost"),
    "accept-failed-negative": ("if err := errors.Join(runErr, closeErr); err != nil {",
                               "if rejection!=\"\" && runErr!=nil && row.ReturnCode!=nil && *row.ReturnCode==1 "
                               "{return \"\",nil}\n if err := errors.Join(runErr, closeErr); err != nil {",
                               "negative", NORMAL, "invalid command acceptance"),
    "unstable-output": ("if row.Owner.PID != 0 && !row.Owner.Retired {",
                        "if false {", "cleanup-failure", NORMAL, "unstable identity"),
}


def run():
    env = dict(os.environ, GOENV="off", GOWORK="off", GOTOOLCHAIN="local",
               GOPROXY="off", GOSUMDB="off", GOFLAGS="", CGO_ENABLED="0")
    version = subprocess.check_output(["go", "version"], env=env, text=True).strip()
    if version != "go version go1.27.4 darwin/arm64":
        raise RuntimeError(version)
    results = {}
    with tempfile.TemporaryDirectory(dir=ROOT / "build/tmp") as scratch:
        directory = Path(scratch)
        for name, case in {"intact": None, **CASES}.items():
            binary = directory / name
            overlay = directory / "overlay.json"
            replacements = {}
            for filename in ("owner.go", "capture.go"):
                original = PACKAGE / filename
                source = original.read_text()
                # Remove the real destructive primitive from every control binary.
                if filename == "owner.go":
                    call = "return syscall.Kill(-pid, syscall.SIGKILL)"
                    if source.count(call) != 1:
                        raise RuntimeError("destructive boundary changed")
                    source = source.replace(call, 'panic("unexpected native destructive request")')
                if case and filename == ("capture.go" if name in ("unstable-output", "accept-failed-negative")
                                         else "owner.go"):
                    old, new, mode, trace, error = case
                    if source.count(old) != 1:
                        raise RuntimeError(f"{name} anchor changed")
                    source = source.replace(old, new)
                private = directory / filename
                private.write_text(source)
                replacements[str(original)] = str(private)
            overlay.write_text(json.dumps({"Replace": replacements}))
            subprocess.run(["go", "test", "-c", "-mod=readonly", "-overlay", str(overlay), "-o", str(binary), "."],
                           check=True, cwd=PACKAGE, env=env, timeout=120)
            selector = "^TestInstrumentedRetirement$" + (f"/^{mode}$" if case else "")
            result = subprocess.run([binary, "-test.v", "-test.run", selector, "-test.timeout=15s"],
                                    cwd=PACKAGE, env=env, capture_output=True, text=True, timeout=20)
            output = result.stdout + result.stderr
            records = [line.split("boundary=")[1] for line in output.splitlines() if "boundary=" in line]
            if case:
                if (result.returncode != 1 or len(records) != 1 or
                        not records[0].startswith(f"{mode} events={trace} ") or error not in output or
                        f"--- FAIL: TestInstrumentedRetirement/{mode} " not in output or "panic:" in output):
                    raise RuntimeError(f"{name}: {output}")
            elif result.returncode or len(records) != 4:
                raise RuntimeError(output)
            results[name] = dict(binary_sha256=sha256(binary.read_bytes()).hexdigest(), exit=result.returncode,
                                 observations=records, detected=error if case else None)
    print(json.dumps(dict(go=version, controls=results), indent=2))


if __name__ == "__main__":
    run()
