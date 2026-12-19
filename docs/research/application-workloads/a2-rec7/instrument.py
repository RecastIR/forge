"""Extend the corrected #157 observer, only in its disposable archive."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a2-rec5-release"))
from prepare import log, once

source = Path("report.cpp").read_text()
anchor = "            if (const auto *ext = call.external()) {"
source = once(source, anchor, (HERE / "site.inc").read_text() + anchor)
ctor = "x86::RecoveryMode::PeEntry, report);"
Path("on.cpp").write_text(once(source, ctor, ctor[:-2] + ", x86::CheckedCallExperiment{});"))

# A different executable uses export labels in the two-choice fixture.
# The application observer has neither an export lookup nor this option.
fixture = """
        x86::CheckedCallExperiment config;
        const auto label = [&](llvm::StringRef name) -> uint32_t {
            for (const auto &item : image.module().exports) {
                if (llvm::is_contained(item.names, name)) {
                    return item.rva;
                }
            }
            std::abort();
        };
        config.fixture = {label("invoke"), label("alternate")};
"""
anchor = "const x86::RecoveredFunctionGroup group("
pair = once(source, anchor, fixture + anchor)
pair = once(pair, "ParsePolicy::FunctionAnalysis", "ParsePolicy::Inspection")
Path("pair.cpp").write_text(once(pair, ctor, ctor[:-2] + ", config);"))

text = Path("recovery.cpp").read_text()
for anchor, event in [
    ("cfg.refreshCallInputs(site);", log("inputs", "site")),
    ("validateTableLoop(entry, cfg, cfg.steps().at(site), *table, ops);", log("loop", "entry", "site")),
    ("inputs.admit(address, caller, step.rva);", log("admit", "caller", "step.rva", "address")),
    ("dependencies[caller].insert(address);", log("dependency", "caller", "address")),
    ("caller.cfg.resume(site.instruction);", log("resume", "site.caller", "site.instruction", "target")),
    ("auto checked = checkedTargets(caller, active.code, call, cell);",
     "for (auto dest : checked.targets) {\n" + log("candidate", "caller", "call.rva", "cell", "dest") + "}\n"),
    ('"checked memory call changed during recovery");\n            }',
     "for (auto dest : checked.targets) {\n" + log("revalidated", "caller.entry", "step.rva",
                                                   "checked.cell", "dest") + "}\n"),
]:
    text = once(text, anchor, anchor + "\n" + event)
# A nonempty partition can still have a deferred error in ordered publication.
anchor = "                } catch (InspectionError &error) {\n                    if (rva != entry.rva)"
text = once(text, anchor, log("complete", "rva", "function.mayReturn",
                             "(function.graph.contains(rva) && !function.graph.at(rva).steps.empty())")
            + anchor)
Path("dispatch.cpp").write_text(text)
