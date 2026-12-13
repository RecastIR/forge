"""Replay both static PE-entry traces and retain full edge streams and separate allocation samples."""
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from bench import HERE, NAMES, assemble, digest, identity
import probe
from probe import change, event, require

original = probe.instrument
decode = probe.decode
ALLOC = r"""
#include <cstdlib>
#include <cstdio>
#include <malloc/malloc.h>
namespace {
    malloc_statistics_t currentMemory() {
        malloc_statistics_t value{};
        malloc_zone_statistics(nullptr, &value);
        return value;
    }
    void sampleMemory(const char *kind, uint32_t site, malloc_statistics_t before) {
        const auto after = currentMemory();
        auto *file = std::fopen(std::getenv("FRAME_ALLOC"), "a");
        if (!file) std::abort();
        std::fprintf(file, "%s %u %u %zu %u %zu\n", kind, site, before.blocks_in_use,
                     before.size_in_use, after.blocks_in_use, after.size_in_use);
        if (std::fclose(file)) std::abort();
    }
}
"""


def instrument(name, text, current):
    lazy = "Discovery::activateFrame(" in text
    text = original(name, text, current)
    if name == "guarded_call" and current:
        return ALLOC + change(text, "auto result = walk.run(decoded, branchPredecessors);",
                              'const auto before = currentMemory();\nauto result = walk.run(decoded, branchPredecessors);\n'
                              'sampleMemory("proof", call.rva, before);')
    if name != "cfg" or not current:
        return text
    if lazy:
        text = ALLOC + change(text, "rsp = base;", event('"frame activate " << begin << " " << decoded.size()')
                              + "rsp = base;")
        anchor = "reached.resize(static_cast<unsigned>(bytes.size()));"
        text = change(text, anchor, 'const auto before = currentMemory();\n' + anchor +
                      '\nsampleMemory("visited", begin, before);')
        text = change(text, "reached.set(start.rva - begin);",
                      "reached.set(start.rva - begin);" + event('"frame state " << start.rva'))
        text = change(text, "reached.set(to - begin);",
                      "reached.set(to - begin);" + event('"frame state " << to'))
        text = change(text, "step.frameDepth.reset();\n                } else {",
                      event('"frame loss " << to') + "step.frameDepth.reset();\n                } else {")
        text = change(text, "work.push_back(&step);", "work.push_back(&step);" +
                      event('"frame work " << work.capacity() << " " << work.size()'))
    else:
        text = change(text, "rsp = i;", event('"frame activate " << begin << " " << decoded.size()') + "rsp = i;")
    text = change(text, "found->second.frameDepth.reset();",
                  event('"frame loss " << found->first') + "found->second.frameDepth.reset();")
    text = change(text, "if (rsp) {\n                    step.frameDepth",
                  'if (rsp) {\n' + event('"frame state " << rva') + "step.frameDepth")
    anchor = "Discovery::frameAfter(const Step &step) const {"
    return change(text, anchor, anchor + "\n" + event('"frame transfer " << step.rva'))


def inspect(build, binary, pe, name, key, work):
    memory = work / "samples"
    memory.write_text("")
    os.environ["FRAME_ALLOC"] = str(memory)
    capture = {}

    def record(raw):
        frames = [s.split() for s in raw.splitlines() if s.startswith("frame ")]
        trace = "".join(s for s in raw.splitlines(True) if not s.startswith("frame "))
        capture["events"] = trace
        capture["frames"] = dict(activations=[list(map(int, row[2:])) for row in frames if row[1] == "activate"],
                                 states=sum(r[1] == "state" for r in frames),
                                 evaluated_edges=sum(r[1] == "transfer" for r in frames),
                                 losses=sum(r[1] == "loss" for r in frames),
                                 max_queue_capacity=max((int(r[2]) for r in frames if r[1] == "work"), default=0),
                                 max_queued=max((int(r[3]) for r in frames if r[1] == "work"), default=0))
        return decode(trace)

    probe.decode = record
    capture["proof"] = probe.inspect(build, binary, pe, name, key != "base")
    capture["allocator"] = memory.read_text().splitlines()
    return capture


def main(base, reviewed, corrected, private):
    probe.instrument = instrument
    old = json.loads((HERE.parent / "proof.json").read_text())["inputs"]
    report = dict(runner=digest(Path(__file__)), tools={}, inputs={})
    with TemporaryDirectory() as temp:
        work = Path(temp)
        tools = dict(base=base, reviewed=reviewed, corrected=corrected)
        for key, build in tools.items():
            probe.observer(build, work / key, key != "base")
            report["tools"][key] = dict(**identity(build), observer=digest(work / key))
        readobj, = [Path(s.split("=", 1)[1]) for s in (corrected / "CMakeCache.txt").read_text().splitlines()
                    if s.startswith("llvm-readobj:FILEPATH=")]
        for name in dict.fromkeys([*old, *NAMES]):
            pe = assemble(work, readobj, private, name)
            record = dict(sha256=digest(pe))
            for key, build in tools.items():
                record[key] = inspect(build, work / key, pe, name, key, work)
            if name in old:
                require(record["sha256"] == old[name]["sha256"], name)
                for key, prior in (("base", "baseline"), ("reviewed", "candidate")):
                    now = json.loads(json.dumps(record[key]["proof"]))  # trace decoder uses tuples
                    require(now == old[name][prior], (name, key, "historical drift",
                            [k for k in now if now[k] != old[name][prior].get(k)]))
            def semantic(stream):
                # Field 6 of "direct site again positions edges sizeof(Step) slot".
                return re.sub(r"^(direct \d+ \d+ \d+ \d+) \d+ ", r"\1 SIZE ", stream, flags=re.M)
            a, b = record["reviewed"], record["corrected"]
            require(semantic(a["events"]) == semantic(b["events"]) and
                    a["proof"]["diagnostic"] == b["proof"]["diagnostic"], (name, "semantic drift"))
            if name in ("Debug", "direct"):
                require(not any(b["frames"].values()), (name, b["frames"]))
            if name == "Release":
                require(len(b["frames"]["activations"]) == 1 and len(b["proof"]["saved"]) == 13 and
                        all(not r["published_slot"] and not r["function_validated"]
                            for r in b["proof"]["sites"].values()), name)
            print(name, b["frames"], file=sys.stderr, flush=True)
            report["inputs"][name] = record
    return report


if __name__ == "__main__":
    print(json.dumps(main(*(Path(p).resolve() for p in sys.argv[1:])), indent=1))
