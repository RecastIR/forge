"""Compare fresh compiler processes only. All inputs are synthetic."""
from collections import defaultdict
from hashlib import sha256
import os
from pathlib import Path
from statistics import median
import subprocess

from fixtures import controls, fixture, import_failures, require
from checked_call import BASES, NO_SLOT

ROOTS = {name: Path(os.environ[name]) for name in ("B", "T", "L")}
PUBLIC = b"define dso_local ptr @forge_lifted_artifact()"
OBSERVED = b"define internal ptr @forge_observed_artifact()"


def run(case, profile, variant, base, error):
    executable = ROOTS["B" if variant == "157" else "T"] / profile / "out/measure"
    mode = "off" if variant == "157" else variant
    child = subprocess.run([executable, mode, hex(base)], cwd=case.folder, capture_output=True,
                           stdin=subprocess.DEVNULL, timeout=30)
    if error:
        require(child.returncode == 1 and not child.stdout and error.encode() in child.stderr and
                len(child.stderr.splitlines()) == 1, (variant, error, child.stderr[:300]))
        return child.stderr, ()
    require(child.returncode == 0 and not child.stderr, (variant, child.stderr[:300]))
    counts, _, ir = child.stdout.partition(b"\n")
    micros, rss, instructions, calls, reads = map(int, counts.split())
    require(0 < micros < 30_000_000 and rss > 0 and instructions > 0 and
            ir.count(PUBLIC) == int(mode == "off") and ir.count(OBSERVED) == int(mode != "off"),
            "missing measurement or wrong artifact boundary")
    return ir, (calls, reads, instructions, len(ir), micros, rss)


def check(case, profile, reverse, name, data, samples, evidence):
    (case.folder / "input.exe").write_bytes(data)
    control = name in ("direct", "bounded")
    for base in BASES:
        seen = {}
        modes = ["157", "off", "one"]
        if name in ("cell", "alias"):
            modes.append("pair")
        for repeat in range(1 if name == "combined" else 3):
            # Rotate launch order. RUSAGE_SELF is the compiler process only.
            for mode in modes[repeat:] + modes[:repeat]:
                ordinary = mode in ("157", "off")
                error = NO_SLOT if ordinary and not control else None
                ir, metrics = run(case, profile, mode, base, error)
                key = name, mode, profile
                if mode in seen:
                    require(seen[mode] == ir, "nondeterministic module or refusal")
                else:
                    seen[mode] = ir
                    evidence.append((name, str(reverse), hex(base), profile, mode,
                                     sha256(data).hexdigest(), sha256(ir).hexdigest()))
                    if not error:
                        subprocess.run([ROOTS["L"] / "opt", "-passes=verify", "-disable-output", "-"],
                                       input=ir, cwd=case.folder, timeout=30, check=True)
                if metrics and name != "combined":
                    require(metrics[:2] == (1 + int(name == "bounded" or mode == "pair"),
                                            int(name != "direct")), (key, metrics))
                    require((b"@forge_observe_uncovered_call" in ir) == (not control), "miss trace")
                    samples[key].append(metrics)

        require(seen["157"] == seen["off"], (name, "ordinary drift"))
        if control:
            require(seen["one"].replace(OBSERVED, PUBLIC) == seen["off"], (name, "control drift"))


def main():
    samples, evidence = defaultdict(list), []
    with fixture() as case:
        for profile in ("focus", "san"):
            for reverse in (False, True):
                for name, data in controls(case, reverse):
                    check(case, profile, reverse, name, data, samples, evidence)
            for name, data, reason in import_failures(case):
                (case.folder / "input.exe").write_bytes(data)
                for base in BASES:
                    outputs = [run(case, profile, mode, base, reason)[0]
                               for mode in ("157", "off", "one")]
                    require(len(set(outputs)) == 1, (name, profile, base, "import drift"))
                    evidence.append((name, "-", hex(base), profile, "all",
                                     sha256(data).hexdigest(), sha256(outputs[0]).hexdigest()))
            print(profile, "matched", flush=True)

    require(len(samples) == 20 and len(evidence) == 172, "incomplete cost matrix")
    def receipts(profile):
        return [(*row[:3], *row[4:]) for row in evidence if row[3] == profile]

    require(receipts("focus") == receipts("san"), "profile disagreement")
    lines = ["case\tmode\tprofile\tcalls\tloads\tinstructions\tmin_bytes\tmax_bytes\tmedian_us\tpeak_bytes"]
    for key, observations in sorted(samples.items()):
        # LLVM text escapes different bytes in relocated data at the two bases.
        # Repeatability for each fixed input/base is checked above on all bytes.
        counts = {row[:3] for row in observations}
        sizes = [row[3] for row in observations]
        require(len(observations) == 12 and len(counts) == 1, (key, counts))
        elapsed = median(row[4] for row in observations)
        peak = max(row[5] for row in observations)
        lines.append("\t".join(map(str, (*key, *counts.pop(), min(sizes), max(sizes), elapsed, peak))))
    out = ROOTS["T"]
    (out / "costs.tsv").write_text("\n".join(lines) + "\n")
    (out / "controls.tsv").write_text("".join("\t".join(row) + "\n" for row in evidence))
    print(len(evidence), "comparison receipts")


if __name__ == "__main__":
    main()
