"""Join controlled gate cells to previously verified deliveries without granting admission."""
from collections import Counter
import json

from origins import sha
from strict import equal, require


def packages(work, snapshot):
    checked = {}
    for row in work.rows.values():
        if row["identity"]["kind"] != "package":
            continue
        role, rid = row["identity"]["label"], row["id"]
        root = snapshot/"packages"/role
        members = row["request"]["inputs"]["members"]
        equal(sorted([*members, "SHA256SUMS"]), sorted(f.name for f in root.iterdir()), "package.names", rid)
        raw = (root/"SHA256SUMS").read_bytes()
        rebuilt = "".join(f"{sha((root/name).read_bytes())}  {name}\n" for name in members)
        equal(rebuilt.encode(), raw, "package.checksums", rid)
        equal(row["expect"]["effects"]["sha256"], sha(raw), "package.manifest", rid)
        checked[role] = dict(files=len(members), sha256=sha(raw))
    return checked


def ordinary(snapshot, fixture, configurations, independent):
    for build in ("debug", "release"):
        case = snapshot/"differential"/build/fixture
        result = json.loads((case/"result.json").read_bytes())
        wine = json.loads((snapshot/"windows"/build/fixture/"reference.json").read_bytes())
        equal([fixture, build, "passed", wine["binary"]],
              [result["fixture_id"], result["build_config"], result["status"], result["binary_sha256"]],
              "gate.ordinary", fixture)
        channels = ("stdout", "stderr")
        expected = wine["observed"]
        prefix = "differential-"+build+"-"
        required = ["wine", "baseline", "o2"]
        for variant in ("baseline", "o2"):
            source = result["variants"][variant]
            equal(["passed", "completed", wine["binary"], expected["exit_code"]],
                  [source["status"], source["execution_outcome"], source["binary_sha256"], source["native_exit_code"]],
                  "gate.execution", fixture)
            for name in channels:
                equal(expected[name].encode(), (case/variant/(name+".bin")).read_bytes(), "gate.stream", fixture)
        binary = fixture.split("/")[-1]
        if binary in independent:
            required.append("windows")
            require(build in independent[binary], "gate.windows", fixture)
            root = snapshot/"independent"/binary
            receipt = json.loads((root/"receipt.json").read_bytes())["configurations"][build]
            equal([wine["binary"], expected["exit_code"]],
                  [receipt["inputs"][binary+".exe"], receipt["exit_code"]], "gate.windows", fixture)
            for name in channels:
                equal(expected[name].encode(), (root/(build+"."+name)).read_bytes(), "gate.windows-stream", fixture)
        equal(sorted(prefix+role for role in required), sorted(k for k in configurations if k.startswith(prefix)),
              "gate.configurations", fixture)


def managed_captures(snapshot, verified):
    publications = []
    for preset in ("dev", "sanitize"):
        lane = preset+"/guest_process_managed"
        raw = (snapshot/lane/"memory-events.json").read_bytes()
        equal(verified[lane]["managed"]["receipt"], sha(raw), "gate.managed", lane)
        receipt = json.loads(raw)
        equal(preset, receipt["configuration"], "gate.preset", lane)
        publications.append(receipt)
    # Equality of the independent observations doesn't remove the requirement
    # for each producer to retain and validate its own source-bound receipt.
    for key in ("managed_contract_formulas", "cases", "mutations"):
        equal(publications[0]["reference"][key], publications[1]["reference"][key], "gate.reference", key)
    return publications


def managed(family, configurations, publications):
    required = ["managed-contract-reference"]
    for capture in publications:
        formulas = capture["reference"]["managed_contract_formulas"]["families"]
        groups = capture["families"][family]["groups"]
        require(formulas[family] and groups, "gate.family", family)
        for variant in ("baseline", "o2"):
            required.append("managed-"+capture["configuration"]+"-"+variant)
            for group in groups:
                result = group["variants"][variant]
                equal(result["expected_stdout"], result["actual_stdout"], "gate.managed-stream", family)
    equal(sorted(required), sorted(configurations), "gate.managed-configurations", family)


def bindings(snapshot, cases, verified):
    publications = managed_captures(snapshot, verified["process"])
    counts = Counter()
    for label, definition in cases.items():
        scheme, name = label.split("/", 1)
        cells = definition["configurations"]
        for key, cell in cells.items():
            if scheme == "cpu3a" and key == "native-linux-x64":
                equal("missing", cell["status"], "gate.linux", label)
                continue
            equal("passed", cell["status"], "gate.cell", label)
            counts[{"differential": "ordinary", "managed": "managed", "cpu3a": "pilot"}[scheme]] += 1
        if scheme == "differential":
            ordinary(snapshot, name, cells, verified["independent"])
        elif scheme == "managed":
            managed(name, cells, publications)

    return dict(ordinary=counts["ordinary"], managed=counts["managed"], evaluator_only=counts["pilot"],
                authority="none")
