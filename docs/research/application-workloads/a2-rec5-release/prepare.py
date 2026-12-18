"""Prepare observer sources inside a fresh archive. Never patch the working compiler."""
import hashlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
LIFT = Path("src/compiler/src/lift")


def once(text, anchor, replacement):
    if text.count(anchor) != 1:
        raise ValueError("observer anchor drift: " + anchor)
    return text.replace(anchor, replacement)


def report():
    binding = Path("src/docs/research/application-workloads/a2-crt1/binding.cpp").read_text()
    if hashlib.sha256(binding.encode()).hexdigest() != "9ec2d4a1aff221fe17c2d9f6eaf812b9b83c5de6a97bda34ead98a8bb3b1633d":
        raise ValueError("binding observer drift")
    group = "const x86::RecoveredFunctionGroup group(entry, win64::services, nullptr,"
    text = once(binding, group, (HERE / "group.inc").read_text() + group.replace("nullptr", "failure"))
    text = once(text, "return 0;", "inspect(group);\n        return 0;")
    guard = HERE.parents[3] / "tests/support/switch_guard.h"
    Path("switch_guard.h").write_bytes(guard.read_bytes())
    Path("report.cpp").write_text('#include "switch_guard.h"\n#include <cstdlib>\n' + text)


def log(tag, *fields):
    values = "".join(f" << ' ' << {field}" for field in fields)
    return f"""llvm::outs() << "@{tag}"{values} << '\\n';\n"""


def trace(unit, changes):
    text = (LIFT / (unit + ".cpp")).read_text()
    for anchor, before, after in changes:
        text = once(text, anchor, before + anchor + ("\n" + after if after else ""))
    Path(unit + ".cpp").write_text('#include "llvm/Support/raw_ostream.h"\n' + text)


def prepare(candidate):
    report()
    # Log one ordered vector only after scheduling all edges, including duplicates.
    table = ('llvm::outs() << "@table " << begin << " " << site << " " << proof.compareRva'
             ' << " " << proof.guardRva << " " << proof.loadRva << " " << proof.tableRva'
             ' << " " << decoded.at(proof.guardRva).relativeTarget();\n'
             'for (auto arm : edges.targets) { llvm::outs() << " " << arm; }\n'
             "llvm::outs() << '\\n';\n")
    trace("cfg", [
        ("schedule(jump, edges.targets[i], true, i);\n            }", "", table),
        ("validateGuards();\n            return partition();",
         "", ""),  # Require validation immediately before partition.
        ("            return partition();", log("guards", "begin", "resolved.size()"), ""),
    ])
    recovery = [
        ("discovery.run();", log("attempt", "notify"), ""),
        ("if (!discovery.validateAttempt(retries)) {", "", log("discard", "notify")),
        ("if (onImportBinding && !notify) {", log("settled", "notify"), ""),
        ("function.graph = state.cfg.finish();", "", log("partition", "rva", "function.graph.size()")),
    ]
    if candidate:
        recovery += [
            ("const auto proof = savedImport(active, call, order);",
             log("begin", "rva", "call.rva", "order"), log("proved", "rva", "call.rva", "proof.slot")),
            ("if (savedImport(body, call, site.earlierRegisters) != site.evidence) {",
             log("recheck", "site.caller", "site.instruction", "site.earlierRegisters"), ""),
            ("savedOrigins.try_emplace(site.caller, site.instruction, origins->size());", "",
             log("final", "site.caller", "site.instruction", "site.evidence.slot")),
        ]
        trace("guarded_call", [
            ("grounded.push_back(demand);", log("source", "call.rva", "step.rva", "*slot"), ""),
            ("displacement = disp;", "", log("reload", "call.rva", "step.rva", "disp")),
            ("if (!preserves(step, static_cast<uint64_t>(*displacement))) {",
             log("cross", "call.rva", "step.rva"), ""),
            ("return {*slot, *offset};", log("walk", "call.rva", "states.size()", "edges",
                                           "*slot", "*offset"), ""),
            ("void reject(StringRef reason, uint32_t pc) const {", "",
             log("refusal", "call.rva", "pc", "states.size()", "edges")),
        ])
        trace("frame_store", [
            ("if (!proof.transfer(function, cfg.steps().at(pc), out)) {", "",
             log("transfer-failed", "function", "pc", "out.rsp", "out.floor")),
            ("if (!solve(function, store)) {\n            const auto reason", "",
             ""),  # Keep the two frame consumers distinct.
            ("            const auto reason = positions > maxPositions ?",
             log("no-frame", "call.rva", "store.rva", "positions", "edges"), ""),
            ("const auto start = frame.rsp + displacement;",
             log("frame", "call.rva", "store.rva", "positions", "edges",
                 "frame.rsp", "frame.floor", "displacement"), ""),
        ])
    trace("recovery", recovery)


if __name__ == "__main__":
    if sys.argv[1:] not in (["base"], ["head"]):
        raise ValueError("specify base or head")
    prepare(sys.argv[1] == "head")
