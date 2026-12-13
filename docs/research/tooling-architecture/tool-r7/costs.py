"""Recompute tables from one paired campaign and the job's real registration records."""
from datetime import datetime
import json
import os
from pathlib import Path
from statistics import median

OUT = Path(os.environ["OUT"])
app = json.loads((OUT / "registration.json").read_bytes())
lab = json.loads((OUT / "measure.json").read_bytes())
assert lab["sessions"]["go"]["worker"] == app["worker"]
presets = ("dev", "sanitize", "release")


def row(*values):
    print("| " + " | ".join(str(v) for v in values) + " |")


def table(*columns):
    print()
    row(*columns)
    row("---", *(["---:"] * (len(columns)-1)))


def duration(proc):
    if not proc["PID"]:
        return 0
    start, end = (datetime.fromisoformat(proc[k]) for k in ("Started", "Completed"))
    return (end-start).total_seconds() * 1000


def ms(value):
    return f"{value/1e6:.2f}"


print("""# Local operation cost

[Paired observations](evidence/measure.json) · [Registration jobs](evidence/registration.json) · [Driver](replay.py) · [Table calculation](costs.py)

The full rows below are single operations on the synthetic suite. Each preset had an initial run, five alternating warm pairs and a separate launch trace. Both sides used the same generated workload, two CTest workers and build parallelism two. The incumbent uses the unmodified workflow at integrated main with the native or Release stage isolated. The live worker includes the sealed launch, actual Make and build workflow, registration, execution, evidence checks, admission and publication. The separate R5 arm replays the captured reports only. Both Release paths include incumbent filter generation.

Native Darwin arm64. Wall time runs through exit. CPU and RSS use Darwin wait4, including waited work. RSS is a high-water observation, without summing simultaneous descendants. The last column counts the named shell launches, Make, workflow, configure, build, CTest and fixture commands observed by the independent trace. Internal compiler and utility descendants and shell-only forks are outside this count. The live launcher uses exec. These are local measurements under shared machine load. They predict neither hosted savings nor application test time.""")
table("Preset", "Owner", "Median wall ms", "Range ms", "Median CPU ms", "Median peak MiB", "Counted launches")
deltas, scans = [], []
for preset in presets:
    pairs = lab["trials"][preset]
    assert len(pairs) == 5
    deltas.append((median(p["go"]["wall_ns"] for p in pairs) -
                   median(p["python"]["wall_ns"] for p in pairs)) / 1e6)
    scans.append(median(p["go"]["sealed_ns"]["applicability"] for p in pairs) / 1e6)
    for key, title in (("python", "Python"), ("go", "R7"), ("replay", "R5 replay")):
        data = [p[key] for p in pairs]
        wall = [d["wall_ns"] for d in data]
        count = sum(lab["launches"][preset][key].values())
        row(preset, title, ms(median(wall)), f"{ms(min(wall))}–{ms(max(wall))}",
            f"{median(x['cpu_s'] for x in data)*1000:.1f}",
            f"{median(x['rss_bytes'] for x in data)/1048576:.2f}", count)
print(f"""
The median R7 wall time minus Python was {deltas[0]:+.0f} ms for Dev, {deltas[1]:+.0f} ms for Sanitize and {deltas[2]:+.0f} ms for Release. Median sealed checkout scans took {min(scans):.0f}–{max(scans):.0f} ms. Compare these costs with the launches saved.

## Phase observations

Medians in milliseconds. Python phases come from separate clock probes. The aggregate Python publication includes a separate shell cost. Go source checks overlap some rechecks and exclude the initial staged-source comparison. The sealed checkout scan is timed separately. XML acquisition, validation, I/O and parsing have different boundaries between the two owners. Do not add these columns to reconstruct wall time.""")
table("Python", "Configure", "Build", "Inventory", "Validate", "CTest", "Read and parse", "Policy", "Summary")
for preset in presets:
    samples = lab["python_probes"][preset]
    row(preset, *(ms(median(d[k] for d in samples)) for k in
                  ("configure", "build", "registration", "validation", "execution", "read_parse", "policy", "summary")))
print("\nThirty empty shell publications took " + ms(lab["thirty_shell_publications"]["wall_ns"]) +
      " ms in a separate sample. Native emits two stage records and Release emits one.")
table("R7", "Sealed scan", "Source checks", "Configure", "Build", "Inventory", "Validate", "CTest", "Bind XML", "Admit", "Recheck", "Publish")
for preset in presets:
    samples = [p["go"] for p in lab["trials"][preset]]
    scan = ms(median(d["sealed_ns"]["applicability"] for d in samples))
    row(preset, scan, *(ms(median(d["phases_ns"][k] for d in samples)) for k in
                    ("source", "configure", "build", "registration", "validation", "execution",
                     "acquisition", "admission", "recheck", "publication")))
print("""
## Sealed job costs

One fresh measurement per phase, paid separately from each operation. Bootstrap authenticates and builds the owner. Establishment compiles the worker. The driver removes the private compiler and cache before the first invocation.""")
table("Job phase", "Wall ms", "CPU ms", "Peak MiB")
for name, job in (("Synthetic", lab["sessions"]["go"]), ("Application graph", app)):
    for phase in ("bootstrap", "establish", "retire"):
        d = job[phase]
        row(name+" "+phase, ms(d["wall_ns"]), f"{1000*d['cpu_s']:.1f}", f"{d['rss_bytes']/1048576:.2f}")
print("""
## Real application registration

One fresh configuration and compilation at each path. All six builds share one private ThinLTO cache within this job. Order was external first, then standard, so elapsed differences cannot be attributed to the path choice. Inventory time includes both listings for Release. Validation includes binding the command products. Enclosing Make includes its wait for the worker. No application test ran.""")
table("Build", "Configure s", "Build s", "Inventory ms", "Validate ms", "Source checks ms", "Make s", "Product paths")
for role in ("explicit", "standard"):
    for preset in presets:
        label = role + "-" + preset
        obs = app[label]["observation"]
        row(label, *(f"{v/1e9:.2f}" for v in obs["BuildNS"]),
            f"{duration(obs['Registration']) + duration(obs['FullRegistration']):.2f}",
            ms(obs["Validation"]), ms(obs["SourceChecks"]), f"{duration(obs['Make'])/1000:.2f}", len(obs["Products"]))
