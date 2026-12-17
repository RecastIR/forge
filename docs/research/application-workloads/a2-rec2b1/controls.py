"""Replay saved-import correspondence on a configured Dev build. No application inputs."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
INTEGRATION = HERE.parents[3] / "tests/integration"
sys.path.insert(0, str(INTEGRATION))
from pe_layout import Layout
import saved_import
import stricmp_fixture

FROZEN = HERE.parent / "a2-rec2b/evidence/controls.json"
SUCCESSORS = HERE.parent / "a2-crt1/native/successors.json"
QUALIFIED = {
    "qualified": "across",
    "qualified null_error": "across",
    "qualified repeated": "missing_binding unresolved",
    "qualified shadow": "across shadow",
    "qualified return_slot": "across return_slot",
}
UNSUPPORTED = "LIFT_UNSUPPORTED_CONTROL_FLOW"


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def run(*args, code=0):
    child = subprocess.run(args, timeout=30, capture_output=True, text=True)
    check(child.returncode == code, (args, child.returncode, child.stderr))
    return child


def refusals():
    # Read the maintained table without importing the CLI suite's argument parser.
    tree = ast.parse((INTEGRATION / "test_imports.py").read_text())
    method, = [node for node in ast.walk(tree)
               if isinstance(node, ast.FunctionDef) and node.name == "test_saved_import_refusals"]
    values = {node.targets[0].id: node.value for node in method.body
              if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)}

    def reason(expr):
        if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
            return ast.literal_eval(values[expr.left.id]) + ast.literal_eval(expr.right)
        return ast.literal_eval(expr)

    rows = values["rejected"]
    result = {ast.literal_eval(k): reason(v) for k, v in zip(rows.keys, rows.values, strict=True)}
    check(len(result) == len(rows.keys) and result.keys().isdisjoint(saved_import.POSITIVE), "duplicate controls")
    return result


def configured(build):
    commands = (build / "tests/CTestTestfile.cmake").read_text().splitlines()
    row, = [s for s in commands if s.startswith('add_test("native_executable"')]
    args = shlex.split(row[len("add_test("):-1])
    _, _, _, _, mode, _, forge, contract, opt, llc, readobj, _, _, *link = args
    check(mode == "native_executable" and Path(forge) == build / "forge"
          and Path(contract) == build / "tests/executable_contract", "review configured native driver")
    return Path(forge), build / "tests/recovery_contract", Path(contract), opt, llc, readobj, link


def stage_for(mode, reason):
    if not reason:
        return "ready"
    if reason == "read of undefined incoming RCX":
        return "post-recovery register check"
    if "bad_slot" in mode:
        return "IAT ownership"
    if mode.endswith("missing_binding"):
        return "service binding"
    if reason.startswith("saved import lost") or reason == "every incoming path":
        return "revalidation"
    return "direct register" if mode.startswith("direct") else "saved import proof"


def observe(tools, pe, mode, reason):
    forge, recovery, contract, opt, llc, _, link = tools
    module = json.loads(run(forge, "inspect", pe, "--format", "json").stdout)["modules"][0]
    site, = [item["rva"] for item in module["exports"] if "site" in item["names"]]
    layout = Layout(pe.read_bytes())
    check(layout.data.startswith(b"\xff\xd0", layout.file_offset(int(site, 16))), mode)
    imports = layout.imported_slots()
    stage = stage_for(mode, reason)
    complete = stage in ("ready", "post-recovery register check")
    output = pe.parent / "previous"
    output.write_bytes(b"unchanged")
    cli = run(forge, "lift", pe, "--executable", "--output", output, "--diagnostics-format", "json",
              code=int(bool(reason)))
    diag = json.loads(cli.stderr)
    ctx = diag["context"]
    check(not cli.stdout and ctx["entry_recovered"] and ctx["recovery_complete"] == complete, diag)
    check((output.read_bytes() == b"unchanged") == bool(reason), mode)
    if reason:
        check(diag["code"] == ("LIFT_UNDEFINED_REGISTER" if complete else UNSUPPORTED)
              and (ctx["instruction_rva"], ctx["opcode"], ctx["bytes"]) == (site, "CALL64r", "ffd0")
              and reason in diag["message"], diag)
    else:
        check(diag["code"] == "EXECUTABLE_READY" and not ctx["unresolved_calls"], diag)

    # Binding notifications may precede a refusal. Check actual group membership separately.
    probe = run(recovery, "--discovery-bindings", pe)
    report = json.loads(probe.stdout)
    check(not probe.stderr and ("failure" not in report) == complete, report)
    if not complete:
        check((report["failure"], report["instruction"]) == (UNSUPPORTED, site), report)
    bound = {}
    for event in report["bindings"]:
        name = event["dll"].lower(), event["symbol"]
        slot = hex(imports[name])
        at = event["instruction"]
        check(at not in bound and slot == event["slot"] and not event["has_thunk"], event)
        check(layout.data.startswith(b"\xff\xd0", layout.file_offset(int(at, 16))), event)
        bound[at] = [slot, "!".join(name)]
    check((site in bound) == (complete or stage == "revalidation"), report)
    check(report["published"] == (sorted(bound, key=lambda s: int(s, 16)) if complete else []), report)
    if site in bound:
        name = (("msvcrt.dll", "_stricmp") if mode.startswith("qualified") or "missing_binding" in mode
                else ("kernel32.dll", "GetLastError"))
        slot = imports[name]
        check(bound[site] == [hex(slot), "!".join(name)], report)
        if complete:
            check({"dll": name[0], "name": name[1]} in ctx["execution_imports"], ctx)
        else:
            check(ctx["iat_slot_rva"] == hex(slot), diag)
    if stage == "service binding":
        check((ctx["import_dll"], ctx["import_symbol"], ctx["iat_slot_rva"]) ==
              ("msvcrt.dll", "_stricmX", hex(imports["msvcrt.dll", "_stricmX"])), diag)
    if stage == "IAT ownership":
        check(ctx["iat_slot_rva"] == hex(imports["kernel32.dll", "GetLastError"] + 1), diag)
    if mode in QUALIFIED:
        expected = 3 if mode == "qualified repeated" else 2 if complete else 1
        check(len(bound) == expected and all(row[1] == "msvcrt.dll!_stricmp" for row in bound.values()), report)

    row = dict(case=mode, sha256=digest(pe), site=site, stage=stage, code=diag["code"],
               bindings=bound, published=report["published"])
    if reason:
        row.update(diagnostic=diag["message"], previous_output_preserved=True)
    # The observer above is RVA based. The executable compiler validates each load base.
    for base in saved_import.BASES:
        ir = run(contract, "--guest-base", hex(base), pe, code=int(bool(reason)))
        if reason:
            check(not ir.stdout and ir.stderr == diag["code"] + ": " + diag["message"] + "\n", ir.stderr)
            continue
        reads = ir.stdout.count(f"@forge_image_address(i64 {base + slot}, i64 8, i1 false,")
        check(not ir.stderr and reads >= 2, (mode, base, reads))
        check(row.setdefault("target_qword_lookups", reads) == reads, "rebase changed lookup count")
        if mode.endswith("missing_binding"):
            # These two now-valid originals return _stricmp("a", "b") = -1.
            # The maintained suite executes the other accepted images separately.
            exits = []
            for _, native in stricmp_fixture.variants(pe.parent, pe, base, contract, opt, llc, link):
                result = run(native, code=255)
                check(not result.stdout and not result.stderr, mode)
                exits.append(result.returncode)
            check(exits == [255, 255], mode)
            row.setdefault("original_baseline_O2", {})[hex(base)] = exits
    return row


def main(build):
    tools = configured(build)
    inputs = [FROZEN, SUCCESSORS, Path(__file__), saved_import.SOURCE, Path(saved_import.__file__),
              INTEGRATION / "test_imports.py", INTEGRATION / "test_executable.py",
              INTEGRATION / "stricmp_fixture.py", *tools[:3]]
    hashes = {path.name: digest(path) for path in inputs}
    originals = json.loads(FROZEN.read_text())
    earlier = json.loads(SUCCESSORS.read_text())
    check(hashes[FROZEN.name] == earlier["historical_sha256"] ==
          "ae81ebfecc237d5629c054773a6a6484d40e8a81bfd2b05023f555996abd86cc", "historical ledger drift")
    check(hashes[SUCCESSORS.name] == "7ae8f5f7a796577f97967344b8528dc5d08a3b4f35be6bc23797d89407a62376",
          "CRT successor ledger drift")
    crt = {row["case"]: row for row in earlier["successors"]}
    old = {row["case"]: row for row in originals}
    rejected = refusals()
    check(len(old) == len(originals) == 31 and len(crt) == 3 and crt.keys() <= old.keys(), "ledger coverage")
    cases = [*saved_import.POSITIVE, *rejected]
    check(old.keys() <= set(cases) and QUALIFIED.keys() <= set(cases), "missing maintained controls")
    record = {"inputs_sha256": hashes, "executable_contract_bases": list(map(hex, saved_import.BASES)),
              "bindings_by_site": ["IAT slot RVA", "DLL!symbol"], "originals": [], "crt_successors": [],
              "additional": []}
    with TemporaryDirectory() as temp:
        for mode in cases:
            pe = saved_import.assemble(Path(temp), tools[5], mode)
            reason = rejected.get(mode)
            if mode in old:
                check(digest(pe) == old[mode]["sha256"], mode)
                if mode in crt:
                    reason = "read of undefined incoming RCX" if mode == "missing_binding unresolved" else None
                row = observe(tools, pe, mode, reason)
                check(row["site"] == old[mode]["site"], mode)
                row["historical_gate"] = old[mode]["gate"]
                record["originals"].append(row)
                if mode in crt:
                    saved_import.missing(pe)
                    check(crt[mode]["original"] == row["sha256"] and digest(pe) == crt[mode]["successor"], mode)
                    successor = observe(tools, pe, mode, rejected[mode])
                    check(successor["site"] == row["site"], mode)
                    record["crt_successors"].append(successor)
            else:
                row = observe(tools, pe, mode, reason)
                if mode in QUALIFIED:
                    row["successor_of"] = QUALIFIED[mode]
                record["additional"].append(row)
    check(hashes == {path.name: digest(path) for path in inputs}, "inputs changed during replay")
    return record


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: controls.py DEV_BUILD")
    print(json.dumps(main(Path(sys.argv[1]).resolve()), indent=2))
