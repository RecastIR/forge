"""Replay retained CPU.3f diagnostic evidence and retain qualification debt.

This reader validates input/observation/configuration relationships. It never
imports campaign pass counts as qualification. Existing owner/evaluator inputs
remain unchanged and their complete report is available through accounting().
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import time

import campaign
import campaign_execution as execution
from pe_layout import Layout


ORIGINAL_PRODUCER = "7d570cc8ff4820cad84413bd92d5d81d9e3a1acd"
CORRECTED_SOURCE_PATHS = {"tests/differential/campaign_evidence.py", "tests/differential/campaign_execution.py",
                          "docs/research/cpu3f-scalability/capture_campaign.py"}
REFERENCE_STAGE_OWNER = "docs/research/guest-instruction-qualification/execution_evidence.py"


def source_paths(*, historical=False, owned=True):
    sys.path.insert(0, str(campaign.ROOT / "docs/research/cpu3d-sequences"))
    import capture_producer
    paths = set(capture_producer.source_paths())
    paths.update(("tests/differential/campaign.py", "tests/differential/campaign_execution.py",
                  "tests/differential/campaign_evidence.py", "tests/differential/comparison.py",
                  "tests/differential/native.py", "tests/differential/reference/protocol.py",
                  "tests/differential/reference/docker_wine.py", "tests/differential/manifests.py",
                  "tests/differential/qualification-associations.json", "tests/differential/qualification-baseline.json",
                  "tests/integration/unicorn_reference.py", "tests/integration/pe_layout.py",
                  "tests/integration/native_inputs.py", "tests/fixtures/provider_pair.py",
                  "tests/integration/memory_events.py", "tests/differential/test_sequence_observations.py",
                  "tests/support/native_harness.cpp", "docs/research/evidence_revisions.py",
                  "docs/research/cpu3d-sequences/inspect_ir.py",
                  "docs/research/guest-instruction-qualification/pilot.py",
                  "docs/research/guest-instruction-qualification/pilot.s",
                  "docs/research/cpu3f-scalability/capture_campaign.py"))
    if owned and not historical:
        paths.update(("tests/differential/process_owner.py", "tests/benchmarks/compilation/profile_ownership.py",
                      "tests/differential/retirement.py", "tests/differential/invocation.py", "tools/trial_owner.py", "cmake/build_guard.py"))
    if not historical:
        paths.add(REFERENCE_STAGE_OWNER)
    return sorted(paths)


def artifact(directory, record):
    campaign.require(type(record) is dict and set(record) == {"path", "sha256", "bytes"}, "invalid artifact identity")
    name = Path(record["path"])
    campaign.require(not name.is_absolute() and name.parts and all(part not in (".", "..") for part in name.parts),
                     "artifact path escapes capture directory")
    path = directory / name
    campaign.require(not any(parent.is_symlink() for parent in (path, *path.parents) if parent != directory.parent),
                     "artifact path contains a symlink")
    campaign.require(path.is_file() and path.resolve().is_relative_to(directory.resolve()), "missing artifact payload")
    raw = path.read_bytes()
    campaign.require(len(raw) == record["bytes"] and hashlib.sha256(raw).hexdigest() == record["sha256"],
                     "changed evidence artifact: " + str(name))
    return raw


def command(report, label):
    found = [row for row in report["commands"] if row["label"] == label]
    campaign.require(len(found) == 1, "missing or repeated stage: " + label)
    row = found[0]
    campaign.require(row.get("exit_code") == 0 and "status" not in row, "unsuccessful stage: " + label)
    return row


def stage_bindings(report):
    """Check original recorder boundaries, independently of artifact summaries."""
    sys.path.insert(0, str(campaign.ROOT / "docs/research/cpu3f-scalability"))
    from capture_campaign import CampaignCommands
    stages = report["stage_receipts"]
    campaign.require(len(stages) == len(report["commands"]), "missing raw stage receipt")
    campaign.require(len({row["stage"] for row in stages}) == len(stages), "repeated stage receipt")
    source_root = Path(report["source_directory"])
    for row, public in zip(stages, report["commands"]):
        campaign.require(row["stage"] == public["label"] and row["argv"] == public["argv"], "stage command identity differs")
        tool = CampaignCommands.command_tool(row["stage"])
        campaign.require(row["argv"][0] == report["tools"][tool]["path"], "stage tool identity differs: " + row["stage"])
        campaign.require(row["returncode"] == public["exit_code"] and row["stdout"] == public["stdout"]
                         and row["stderr"] == public["stderr"], "stage outcome differs")
        campaign.require(type(row["started"]) is bool and type(row["timed_out"]) is bool
                         and (row["returncode"] is None or type(row["returncode"]) is int), "malformed stage outcome")
        campaign.require(type(row["stdout"]) is str and type(row["stderr"]) is str
                         and type(row["timeout_seconds"]) in (int, float) and 0 < row["timeout_seconds"] <= 45,
                         "malformed stage streams or execution budget")
        campaign.require((public.get("status") == "timeout") == row["timed_out"], "contradictory stage timeout")
        if row["timed_out"]:
            campaign.require(row["started"] and row["returncode"] is None, "contradictory timed-out stage")
        elif row["returncode"] is None:
            campaign.require(row.get("infrastructure_error") or row.get("boundary_error"), "stage lacks an actual failure")
        else:
            campaign.require(row["started"], "unstarted stage claims an exit status")
        if row.get("infrastructure_error"):
            campaign.require(not row["started"] and row["returncode"] is None and not row["timed_out"],
                             "contradictory stage launch failure")
        if row.get("boundary_error"):
            campaign.require(set(row["boundary_error"]) == {"type", "reason"}
                             and all(type(value) is str and value for value in row["boundary_error"].values()),
                             "malformed stage boundary failure")
        inputs, outputs = CampaignCommands.command_files(row["stage"], row["argv"])
        success = stage_succeeded(row)
        campaign.require(set(row["inputs"]) <= set(inputs) and set(row["inputs_after"]) <= set(inputs)
                         and set(row["outputs"]) <= set(outputs), "unexpected stage file role")
        if success:
            campaign.require(set(row["inputs"]) == set(inputs) and row["inputs"] == row["inputs_after"], "stage input snapshot differs")
            campaign.require(set(row["outputs"]) == set(outputs), "stage output snapshot missing")
        elif row["started"]:
            campaign.require(set(row["inputs"]) == set(inputs), "attempted stage lacks its input snapshot")
        else:
            campaign.require(not row["outputs"], "unstarted stage claims a produced artifact")
        if row["inputs"] != row["inputs_after"]:
            campaign.require(row.get("boundary_error"), "changed stage inputs lack a boundary failure")
        for paths, identities in ((inputs, row["inputs"]), (inputs, row["inputs_after"]), (outputs, row["outputs"])):
            for role, identity in identities.items():
                path = paths[role]
                campaign.require(set(identity) == {"path", "sha256", "size"}, "malformed stage file identity")
                campaign.require(identity["path"] == path, "stage file path binding differs")
                parsed = Path(path)
                relative = str(parsed.relative_to(source_root)) if parsed.is_relative_to(source_root) else None
                if relative in report["sources"]:
                    expected = report["sources"][relative]
                else:
                    if "capture_directory" in report:
                        origin = Path(report["capture_directory"])
                        campaign.require(parsed.is_relative_to(origin), "stage file is outside its capture/source owner")
                        name = str(parsed.relative_to(origin))
                    else:
                        name = parsed.name
                    campaign.require(name in report["artifacts"], "unretained stage input")
                    expected = report["artifacts"][name]
                campaign.require(identity["sha256"] == expected.get("sha256") and identity["size"] == expected.get("bytes"),
                                 "stage/artifact content binding differs: " + row["stage"])


def stage_succeeded(row):
    return row["started"] and row["returncode"] == 0 and not row["timed_out"] and not row.get("boundary_error")


def preparation_contract(cases):
    """The fixed campaign's existing stage prefixes and actual prerequisites.

    This describes retained evidence, not an execution scheduler. The producer
    keeps the existing explicit specimen/reference/target loops.
    """
    plans = {"unicorn": ([], []), "native-harness": (["compile-reference-harness"], []),
             "target": (["compile-existing-harness"], []), "reduction": ([], ["unicorn", "specimen/0"])}
    for template in (0, 1, 2):
        specimen = f"specimen/{template}"
        plans[specimen] = ([f"{stage}/{template}" for stage in ("assemble", "link-pe", "exports", "disassembly")], [])
        plans[f"native-template/{template}"] = ([f"{stage}/{template}" for stage in
            ("assemble-reference", "extract-reference", "reference-symbols")], [specimen])
    for case in cases:
        tag, template = case["name"], case["template"]
        plans["native/" + tag] = (["link-reference/" + tag],
            [f"specimen/{template}", "native-harness", f"native-template/{template}"])
        plans["lift/" + tag] = (["lift/" + tag], ["target", f"specimen/{template}"])
        for variant in ("baseline", "O2"):
            plans[f"variant/{tag}/{variant}"] = ([("verify/" if variant == "baseline" else "optimize/") + tag,
                f"codegen-arm64/{tag}/{variant}", f"inspect-arm64/{tag}/{variant}",
                f"codegen-linux/{tag}.{variant}", f"link-linux/{tag}.{variant}"], ["lift/" + tag])
    return plans


def preparation_bindings(report):
    """Validate unsuccessful prefixes as strictly as their completed stages."""
    from capture_campaign import CampaignCommands
    preparations = report.get("preparations")
    campaign.require(type(preparations) is dict, "missing structured preparation outcomes")
    campaign.require(set(report["tools"]) <= {"llvm-mc", "lld-link", "llvm-readobj", "llvm-objdump", "objcopy",
                     "as", "nm", "g++", "opt", "llc", "clang++", "lift_probe"}, "unknown campaign tool")
    plans = preparation_contract(report["cases"])
    for name in report["tools"]:
        if name != "lift_probe":
            plans["tool/" + name] = (["version/" + name], [])
    campaign.require(set(preparations) == set(plans), "missing or unknown preparation boundary")
    stages = {row["stage"]: row for row in report["stage_receipts"]}
    order = {row["stage"]: index for index, row in enumerate(report["stage_receipts"])}
    campaign.require(set(stages) <= {label for labels, _ in plans.values() for label in labels}, "unknown campaign stage")
    for key, (planned, dependencies) in plans.items():
        row = preparations[key]
        campaign.require(type(row) is dict and {"status", "stages", "not_attempted", "blocked_by"} <= set(row)
                         and set(row) <= {"status", "stages", "not_attempted", "blocked_by", "reason", "error_type", "failure_stage"},
                         "malformed preparation outcome: " + key)
        actual = [label for label in stages if label in planned]
        campaign.require(actual == planned[:len(actual)] and row["stages"] == actual
                         and row["not_attempted"] == planned[len(actual):], "preparation stage prefix differs: " + key)
        failed = [label for label in actual if not stage_succeeded(stages[label])]
        campaign.require(not failed or failed == actual[-1:], "preparation continued after failed stage: " + key)
        unavailable = [name for name in dependencies if preparations[name]["status"] != "ready"]
        if row["blocked_by"]:
            campaign.require(row["blocked_by"] == unavailable and not actual and row["status"] == "not-attempted",
                             "contradictory blocked preparation: " + key)
        elif row["status"] == "ready":
            campaign.require(not unavailable and actual == planned and not failed
                             and not ({"reason", "error_type", "failure_stage"} & set(row)),
                             "successful preparation lacks complete prerequisites: " + key)
        elif row["status"] in ("failed", "unavailable", "incompatible"):
            campaign.require(not unavailable and type(row.get("reason")) is str and row["reason"]
                             and type(row.get("error_type")) is str and row["error_type"], "missing preparation failure: " + key)
            campaign.require(row.get("failure_stage") == (failed[-1] if failed else key + "/validation"),
                             "contradictory preparation failure stage: " + key)
        else:
            campaign.require(row["status"] in ("not-attempted", "interrupted") and not failed
                             and type(row.get("reason")) is str and row["reason"], "invalid unattempted preparation: " + key)
            campaign.require(row["status"] == "interrupted" or not actual, "unattempted preparation contains commands")
        for label in actual:
            campaign.require(not unavailable, "stage executed after unavailable prerequisite: " + label)
            for dependency in dependencies:
                prior = preparations[dependency]["stages"]
                campaign.require(not prior or order[prior[-1]] < order[label], "preparation precedes prerequisite: " + label)
            if not label.startswith("version/"):
                tool = CampaignCommands.command_tool(label)
                if tool != "lift_probe":
                    campaign.require(preparations["tool/" + tool]["status"] == "ready"
                                     and order["version/" + tool] < order[label], "stage used unavailable tool: " + label)
    runtime = report.get("reference_runtime", {})
    unicorn = preparations["unicorn"]
    if unicorn["status"] == "ready":
        campaign.require(runtime.get("unicorn") == runtime.get("required_unicorn") == "2.1.4", "incompatible reference runtime")
    elif unicorn["status"] == "incompatible":
        campaign.require(runtime.get("required_unicorn") == "2.1.4" and runtime.get("unicorn") not in (None, "2.1.4"),
                         "contradictory incompatible reference runtime")
    elif unicorn["status"] == "unavailable":
        campaign.require("unicorn" not in runtime and runtime.get("required_unicorn") == "2.1.4", "contradictory unavailable reference runtime")
    for name, tool in report["tools"].items():
        if name == "lift_probe":
            continue
        outcome = preparations["tool/" + name]
        if outcome["status"] == "ready":
            import re
            campaign.require(type(tool.get("sha256")) is str and re.fullmatch(r"[0-9a-f]{64}", tool["sha256"])
                             and type(tool.get("bytes")) is int and tool["bytes"] > 0
                             and tool.get("version") == stages["version/" + name]["stdout"], "incomplete tool identity")
            if name.startswith(("llvm", "lld")) or name in ("opt", "llc", "clang++"):
                campaign.require(re.search(r"(?<![0-9.])23\.1\.5(?![0-9.])", tool["version"]), "incompatible prepared LLVM tool")
    return preparations


def preparation_commands(report):
    """Bind even unsuccessful commands to the fixed campaign's selected files."""
    origin, source = Path(report["capture_directory"]), Path(report["source_directory"])
    campaign.require(origin.is_absolute() and source.is_absolute(), "capture paths must be absolute")
    expected = {
        "compile-reference-harness": ["-std=c++20", "-O2", "-c", source / "tests/support/native_harness.cpp", "-o", origin / "reference-harness.o"],
        "compile-existing-harness": ["-std=c++20", "-O2", "-c", source / "tests/support/native_harness.cpp", "-o", origin / "harness.o"],
    }
    for template in (0, 1, 2):
        coff, obj, image = [origin / f"template-{template}{suffix}" for suffix in (".s", ".obj", ".exe")]
        assembly, reference, text = [origin / f"reference-template-{template}{suffix}" for suffix in (".s", ".o", ".bin")]
        expected.update({
            f"assemble/{template}": ["-triple=x86_64-pc-windows-msvc", "-filetype=obj", coff, "-o", obj],
            f"link-pe/{template}": ["/threads:1", "/nodefaultlib", "/timestamp:0",
                *["/export:" + name for name in campaign.pilot.FUNCTIONS], "/entry:cpuq_add8", "/subsystem:console", "/out:" + str(image), obj],
            f"exports/{template}": ["--coff-exports", image],
            f"disassembly/{template}": ["-d", image],
            f"assemble-reference/{template}": ["--64", assembly, "-o", reference],
            f"extract-reference/{template}": ["--only-section=.text", "-O", "binary", reference, text],
            f"reference-symbols/{template}": ["--format=posix", "--print-size", reference],
        })
    for case in report["cases"]:
        tag, template = case["name"], case["template"]
        base = origin / (tag + ".baseline.ll")
        expected["link-reference/" + tag] = [origin / "reference-harness.o", origin / f"reference-template-{template}.o",
                                            origin / (tag + "-bridge.s"), "-o", origin / (tag + "-reference")]
        if "entry_rva" in case:
            expected["lift/" + tag] = [origin / f"template-{template}.exe", f"{case['entry_rva']:x}", base]
        expected["verify/" + tag] = ["-passes=verify", "-disable-output", base]
        expected["optimize/" + tag] = ["-S", "-passes=verify,default<O2>,verify", base, "-o", origin / (tag + ".O2.ll")]
        for variant in ("baseline", "O2"):
            ir, obj, arm = [origin / (tag + "." + variant + suffix) for suffix in (".ll", ".o", ".arm64.o")]
            expected[f"codegen-arm64/{tag}/{variant}"] = ["-O=2", "-filetype=obj", ir, "-o", arm]
            expected[f"inspect-arm64/{tag}/{variant}"] = ["--file-header", arm]
            expected[f"codegen-linux/{tag}.{variant}"] = ["-O=2", "-mtriple=x86_64-unknown-linux-gnu",
                "-relocation-model=pic", "-filetype=obj", ir, "-o", obj]
            expected[f"link-linux/{tag}.{variant}"] = [origin / "harness.o", obj, "-o", origin / (tag + "." + variant)]
    for row in report["commands"]:
        label = row["label"]
        wanted = ["--version"] if label.startswith("version/") else expected.get(label)
        campaign.require(wanted is not None and row["argv"][1:] == [str(value) for value in wanted],
                         "preparation command binding differs: " + label)


def execution_preparation(report, case, configuration, result, derived):
    """Missing execution is accountable without inventing downstream artifacts."""
    preparations = report["preparations"]
    tag, template = case["name"], case["template"]
    specimen = f"specimen/{template}"
    if configuration == "unicorn":
        needed = [specimen, "unicorn"]
    elif configuration == "native-linux-x64":
        needed = [specimen, "native-harness", f"native-template/{template}", "native/" + tag]
    elif configuration.startswith("forge-linux-"):
        variant = "baseline" if configuration.endswith("baseline") else "O2"
        needed = [specimen, "target", "lift/" + tag, f"variant/{tag}/{variant}"]
    else:
        return
    attempted = "batches" in result or any(row["status"] in ("completed", "failed", "unresolved") for row in result["rows"])
    if attempted:
        campaign.require(all(preparations[key]["status"] == "ready" for key in needed),
                         "execution contradicts unsuccessful preparation: " + configuration)
        if configuration != "unicorn":
            campaign.require(type(result.get("batches")) is list and result["batches"],
                             "completed native execution lacks batch provenance")
    else:
        campaign.require(type(result.get("reason")) is str and result["reason"], "unattempted execution lacks a reason")
        selected = result.get("preparation")
        if selected is not None:
            campaign.require(selected in needed and preparations[selected]["status"] != "ready",
                             "unavailable execution cites a successful or unrelated preparation")
        campaign.require(not any(key in result for key in ("executable", "object", "bridge")),
                         "unattempted execution fabricates native artifacts")


def target_prefix_bindings(report, directory, case):
    """Check every retained successful target prefix, including failed variants."""
    import inspect_ir
    stages = {row["stage"]: row for row in report["stage_receipts"]}
    tag = case["name"]
    lifted = stages.get("lift/" + tag)
    if lifted is None or not stage_succeeded(lifted):
        campaign.require(not any(key in case for key in ("production_lift", "ir_identity", "baseline_ir")),
                         "unsuccessful admission fabricates successful producer outputs")
        campaign.require(not case["variants"], "unsuccessful admission fabricates variant records")
        campaign.require(case["outcomes"].get("admission") != "succeeds", "unsuccessful admission claims success")
        return
    identity = report["artifacts"][tag + ".baseline.ll"]
    text = artifact(directory, identity).decode()
    try:
        metadata = json.loads(lifted["stdout"])
        target = inspect_ir.validate_probe(metadata, case["entry_rva"], text)
    except (ValueError, UnicodeError):
        campaign.require(report["preparations"]["lift/" + tag]["status"] == "failed"
                         and not case["variants"], "completed target admission has invalid production metadata")
        return
    for field, expected in (("production_lift", metadata), ("ir_identity", target), ("baseline_ir", identity)):
        if field in case or report["preparations"]["lift/" + tag]["status"] == "ready":
            campaign.require(case.get(field) == expected, "completed admission output binding differs: " + field)
    campaign.require(set(case["variants"]) <= {"baseline", "O2"}, "unknown target variant")
    for variant in ("baseline", "O2"):
        key = f"variant/{tag}/{variant}"
        prep = report["preparations"][key]
        item = case["variants"].get(variant)
        if item is None:
            campaign.require(not prep["stages"], "attempted target variant lacks its record")
            continue
        campaign.require(type(item) is dict and set(item) <= {
            "status", "verification", "ir", "shape", "target", "darwin_object", "darwin_object_header",
            "darwin_execution", "linux_execution", "failure"}, "malformed target variant prefix")
        configuration = "forge-linux-baseline" if variant == "baseline" else "forge-linux-o2"
        result = case["executions"][configuration]
        if prep["status"] == "failed":
            campaign.require(item.get("status") == "failed" and item.get("failure") == prep["reason"],
                             "variant failure contradicts its preparation outcome")
        else:
            campaign.require("failure" not in item, "successful or unattempted variant invents a failure")
            expected_status = ("matches" if result["summary"]["status"] == "complete" else result["summary"]["status"]) if "batches" in result else "incomplete"
            campaign.require(item.get("status") == expected_status, "variant status contradicts actual execution")
        label = ("verify/" if variant == "baseline" else "optimize/") + tag
        checked = stages.get(label)
        if checked is None or not stage_succeeded(checked):
            campaign.require(not any(field in item for field in ("verification", "ir", "target", "darwin_object", "linux_execution")),
                             "unsuccessful variant fabricates downstream artifacts")
            continue
        record = report["artifacts"][tag + "." + variant + ".ll"]
        fields = inspect_ir.validate_ir_target(artifact(directory, record).decode(), case["entry_rva"])
        if "ir" in item:
            campaign.require(item["ir"] == record and item.get("target") == fields and item.get("verification") == "succeeds",
                             "completed variant IR binding differs")
        arm = stages.get(f"codegen-arm64/{tag}/{variant}")
        inspected = stages.get(f"inspect-arm64/{tag}/{variant}")
        if "darwin_object" in item:
            campaign.require(arm is not None and stage_succeeded(arm)
                             and item["darwin_object"] == report["artifacts"][tag + "." + variant + ".arm64.o"],
                             "completed Darwin object binding differs")
        if inspected is not None and stage_succeeded(inspected):
            try:
                header = inspect_ir.darwin_object_header(inspected["stdout"])
            except ValueError:
                campaign.require(report["preparations"][f"variant/{tag}/{variant}"]["status"] == "failed"
                                 and "linux_execution" not in item, "invalid Darwin header claims native execution")
            else:
                if "darwin_object_header" in item:
                    campaign.require(item["darwin_object_header"] == header, "completed Darwin header differs")


def require_artifact(report, record):
    campaign.require(report["artifacts"].get(record["path"]) == record, "artifact relationship is not retained")


def output_binding(report, label, output, inputs):
    row = command(report, label)
    argv = row["argv"]
    campaign.require(argv[-2:] == ["-o", str(output)], "stage output binding differs: " + label)
    campaign.require(all(str(value) in argv for value in inputs), "stage input binding differs: " + label)
    return row


def native_reference_template(report, directory, template):
    """Bind the inspected GNU object to its actual source and PE template."""
    labels = [f"assemble-reference/{template}", f"extract-reference/{template}",
              f"reference-symbols/{template}"]
    assembly, extraction, inspection = [command(report, label) for label in labels]
    origin = Path(assembly["argv"][-1]).parent
    source, obj, text = [origin / f"reference-template-{template}{suffix}" for suffix in (".s", ".o", ".bin")]
    campaign.require(assembly["argv"][1:] == ["--64", str(source), "-o", str(obj)],
                     "native reference assembly/template binding differs")
    campaign.require(extraction["argv"][1:] == ["--only-section=.text", "-O", "binary", str(obj), str(text)],
                     "native reference extraction must consume the assembled template object")
    campaign.require(inspection["argv"][1:] == ["--format=posix", "--print-size", str(obj)],
                     "native reference symbol inspection must consume the assembled template object")
    stages = {row["stage"]: (index, row) for index, row in enumerate(report["stage_receipts"])}
    assembled, extracted, inspected = [stages[label][1] for label in labels]
    campaign.require(stages[labels[0]][0] < stages[labels[1]][0] < stages[labels[2]][0],
                     "native reference inspection precedes object production")
    identity = assembled["outputs"]["object"]
    campaign.require(identity == extracted["inputs"]["object"] == inspected["inputs"]["input"],
                     "native reference inspection object identity differs from assembly")
    for path in (source, obj, text):
        campaign.require(path.name in report["artifacts"], "missing native reference template artifact")
    campaign.require(artifact(directory, report["artifacts"][source.name]) == campaign.sequence_source(template).encode(),
                     "native reference assembly source differs from its declared template")
    raw = artifact(directory, report["artifacts"][text.name])

    # Reuse CPU.3c's complete symbol/extent check. The template source changes
    # one reviewed sequence, so all seven bodies remain section-local and the
    # text has no padding or unaccounted bytes. This checks offsets as well as
    # the selected body's bytes without trusting an equivalent scalar result.
    image_record = report["images"][str(template)]
    image = artifact(directory, image_record["image"])
    layout = Layout(image)
    pdata, size = layout.directory(3)
    extents = [struct.unpack_from("<III", image, layout.file_offset(pdata) + at) for at in range(0, size, 12)]
    code = {}
    for name in campaign.pilot.FUNCTIONS:
        rva = image_record["exports"][name]
        ends = [end for start, end, _ in extents if start == rva]
        campaign.require(len(ends) == 1 and ends[0] > rva, "ambiguous native reference PE extent")
        offset = layout.file_offset(rva)
        code[name] = {"hex": image[offset:offset + ends[0] - rva].hex()}
    from execution_evidence import _linux_text
    _linux_text({"code": code, "artifact_sha256": {"text.bin": hashlib.sha256(raw).hexdigest()}}, inspection["stdout"])
    return {"origin": origin, "object": identity, "record": report["artifacts"][obj.name],
            "code": code, "inspection_index": stages[labels[2]][0]}


def native_reference_binding(report, directory, case, definition, body, templates):
    """Require the linker and every batch to consume the verified specimen."""
    template, tag = case["template"], case["name"]
    if template not in templates:
        templates[template] = native_reference_template(report, directory, template)
    prepared = templates[template]
    reference = case["executions"]["native-linux-x64"]
    linked = command(report, "link-reference/" + tag)
    stages = {row["stage"]: (index, row) for index, row in enumerate(report["stage_receipts"])}
    link_index, link = stages["link-reference/" + tag]
    campaign.require(link["inputs"]["object"] == prepared["object"]
                     and reference["object"] == prepared["record"],
                     "native reference linked object is not the inspected template object")
    campaign.require(link_index > prepared["inspection_index"], "native reference link precedes verified body")
    campaign.require(bytes.fromhex(prepared["code"][definition["name"]]["hex"]) == body,
                     "native reference body differs from the selected PE specimen")

    origin = prepared["origin"]
    harness, obj = origin / "reference-harness.o", Path(prepared["object"]["path"])
    bridge, executable = origin / (tag + "-bridge.s"), origin / (tag + "-reference")
    output_binding(report, "link-reference/" + tag, origin / reference["executable"]["path"],
                   [harness, obj, origin / reference["bridge"]["path"]])
    campaign.require(linked["argv"][1:] == [str(harness), str(obj), str(bridge), "-o", str(executable)]
                     and reference["bridge"]["path"] == bridge.name
                     and reference["executable"]["path"] == executable.name,
                     "native reference link/bridge/template binding differs")
    for key in ("bridge", "executable", "object"):
        require_artifact(report, reference[key])
    campaign.require(artifact(directory, reference["bridge"]).decode() ==
                     campaign.pilot.independent_linux_bridge(definition["name"]), "reference bridge differs")

    compiled = command(report, "compile-reference-harness")
    source = Path(report["source_directory"]) / "tests/support/native_harness.cpp"
    campaign.require(compiled["argv"][1:] == ["-std=c++20", "-O2", "-c", str(source), "-o", str(harness)],
                     "native reference harness compilation differs")
    compile_index, compilation = stages["compile-reference-harness"]
    campaign.require(compile_index < link_index and compilation["outputs"]["object"] == link["inputs"]["harness"],
                     "native reference linked harness differs from its producing compilation")
    produced = link["outputs"]["executable"]
    expected = {"sha256": reference["executable"]["sha256"], "size": reference["executable"]["bytes"]}
    campaign.require(produced == {"path": str(executable), **expected},
                     "native reference executable differs from its producing link")
    campaign.require(all(batch["executable"] == produced["path"] for batch in reference["batches"]),
                     "native reference batch did not invoke the linked executable identity")
    for batch in reference["batches"]:
        execution.validate_executable_identity(batch, expected)


def native_prefix_bindings(report, directory, templates, preparations):
    """A later link failure cannot hide an already inspected reference body."""
    stages = {row["stage"]: row for row in report["stage_receipts"]}
    for template in (0, 1, 2):
        for name, expected in ((f"reference-template-{template}.s", campaign.sequence_source(template)),
                               (f"template-{template}.s", ".set COFF, 1\n" + campaign.sequence_source(template))):
            if name in report["artifacts"]:
                campaign.require(artifact(directory, report["artifacts"][name]) == expected.encode(),
                                 "retained assembly source differs from its declared template")
        labels = [f"{stage}/{template}" for stage in ("assemble-reference", "extract-reference", "reference-symbols")]
        completed = all(label in stages and stage_succeeded(stages[label]) for label in labels)
        ready = completed if preparations is None else preparations[f"native-template/{template}"]["status"] == "ready"
        if ready:
            campaign.require(completed, "prepared native reference lacks completed stages")
            templates[template] = native_reference_template(report, directory, template)


def producer_binding(report, directory, *, check_local):
    producer = report.get("producer_build")
    campaign.require(type(producer) is dict and set(producer) == {"record", "source_revision", "validation"},
                     "missing production build provenance")
    require_artifact(report, producer["record"])
    record = json.loads(artifact(directory, producer["record"]))
    campaign.require(record.get("schema") == "forge.cpu3d-probe-build.v1" and record.get("status") == "passed",
                     "incomplete production build record")
    campaign.require(record.get("source_revision") == producer["source_revision"] and
                     producer["validation"] == "current-committed-inputs-and-artifacts-match", "producer source relationship differs")
    import capture_producer
    campaign.require(set(record["sources_before"]) == set(capture_producer.source_paths()) and
                     record["sources_before"] == record["sources_after"], "producer source snapshot differs")
    for name, identity in record["sources_before"].items():
        campaign.require(identity == {key: report["sources"][name][key] for key in ("sha256", "bytes")},
                         "producer and campaign sources differ")
    for field, tool in (("probe", "lift_probe"), ("compiler", "clang++"), ("llvm_config", "llvm-config")):
        if tool == "llvm-config":
            # The build receipt owns this tool; its version is explicitly
            # recorded there, while native_tools queries the target executables.
            campaign.require(record[field]["version"].strip() == "23.1.5", "producer LLVM version differs")
            continue
        selected = report["tools"].get(tool)
        if selected is not None:
            campaign.require(all(record[field][key] == selected.get(key) for key in ("path", "sha256", "bytes")),
                             "production executable/tool identity differs")
        else:
            from capture_campaign import CampaignCommands
            campaign.require(not any(CampaignCommands.command_tool(row["label"]) == tool for row in report["commands"]),
                             "executed producer stage lacks its tool identity")
    commands = record["commands"]
    campaign.require([row["label"] for row in commands] == ["configure", "build-core", "link-probe"]
                     and all(row["exit_code"] == 0 for row in commands), "producer build stages differ")
    for row in commands:
        for stream in ("stdout", "stderr"):
            retained = report["artifacts"]["producer-" + row["label"] + "." + stream]
            campaign.require(all(row[stream][key] == retained[key] for key in ("sha256", "bytes")), "producer build log differs")
    config = report["artifacts"]["producer-CMakeCache.txt"]
    campaign.require(all(config[key] == record["configuration"][key] for key in ("sha256", "bytes")), "producer CMake cache differs")
    probe = record["probe"]["path"]
    campaign.require(all(row["argv"][0] == probe for row in report["commands"] if row["label"].startswith("lift/")),
                     "translation did not use the recorded production probe")
    if check_local:
        # Use the existing producer validator while its build outputs exist.
        # Archives retain IR/objects/executables plus the complete build record;
        # the large compiler/probe build is reproducible, not copied per tier.
        available = all(Path(record[key]["path"]).is_file() for key in
                        ("cmake", "compiler", "llvm_config", "core_archive", "configuration", "probe"))
        if available:
            capture_producer.validate_record(record, Path(probe))
            return "existing owner verified local build artifacts and committed sources"
        return "retained build identities; full local producer replay requires the recorded fresh build"
    return "test-only data replay; local producer artifacts not revalidated"


def reduction_binding(report, directory):
    selected = report.get("reduction_control")
    campaign.require(type(selected) is dict, "missing executed reduction control")
    require_artifact(report, selected)
    failure = json.loads(artifact(directory, selected))
    campaign.require(failure.get("classification") == "deliberate-test-only-semantic-mutation", "reduction must remain a test-only failure")
    definitions = [row for row in report["definitions"] if row["identity"] == failure.get("campaign_identity")]
    campaign.require(len(definitions) == 1, "reduction campaign identity differs")
    definition = definitions[0]
    campaign.require(definition["name"] == failure.get("name") == "cpuq_alias8", "unsupported reduction family")
    index = failure["original_input_index"]
    campaign.require(type(index) is int and 0 <= index < len(definition["inputs"]), "invalid original failure index")
    campaign.require(failure["generator"] == definition["generator"] and failure["input"] == definition["inputs"][index]
                     and failure["expected"] == definition["expected"][index], "reduction does not retain the original generated input")
    case = next(row for row in report["cases"] if row["campaign_identity"] == definition["identity"])
    original = bytes.fromhex(case["specimen_hex"])
    mutant = original[:-1] + bytes.fromhex("49b800000000010000004c31c0c3")
    campaign.require(failure["original_specimen_hex"] == original.hex() and failure["specimen_hex"] == mutant.hex()
                     and failure["specimen_sha256"] == hashlib.sha256(mutant).hexdigest(), "reduction specimen mutation differs")
    campaign.require(failure["initial_state"] == definition["initial_state"] and failure["source_revision"] == report["source_revision"]
                     and failure["sources"] == report["sources"] and failure["tools"] == report["tools"], "reduction source/state provenance differs")
    result = failure["reduction"]
    campaign.require(result["category"] == failure["category"] == "upper-parent-bit-32" and
                     result["original_input"] == failure["input"], "reduction mismatch category differs")
    campaign.require(type(result["budget"]) is int and 1 <= result["budget"] <= 512
                     and 1 <= len(result["attempts"]) <= result["budget"], "reduction exceeded its budget")
    current = list(failure["input"])
    for attempt_index, attempt in enumerate(result["attempts"]):
        pair = attempt["input"]
        campaign.require(len(pair) == 2 and all(type(value) is int and 0 <= value <= campaign.MASK for value in pair), "invalid reduced precondition")
        campaign.require(attempt_index != 0 or pair == current, "first reduction attempt must be original")
        if "actual" in attempt:
            expected = campaign.pilot.expected("cpuq_alias8", *pair)
            campaign.require(attempt["expected"] == expected, "reduction oracle changed")
            same = attempt["actual"] ^ expected == 1 << 32
            campaign.require(attempt["same_category"] == same, "reduced case fails differently")
            if same:
                current = pair
        else:
            campaign.require(attempt.get("same_category") is False, "failed execution cannot supply successful reduction")
    campaign.require(result["attempts"][0].get("same_category") is True and result["reduced_input"] == current,
                     "reduction result lacks a same-category execution")
    campaign.require(failure["outcomes"] == {"test-mutant-unicorn": result["attempts"][0]["actual"]}, "original failure execution differs")
    return {"original_input": failure["input"], "reduced_input": current, "attempts": len(result["attempts"]),
            "category": result["category"], "scope": "retained actual mutation executions; use reproduce_reference for fresh execution"}


def failure_payloads(report):
    """Retain the first established input failure and every interrupted batch.

    A process failure is unlocalized: even a completed output prefix does not
    establish which input caused it. Its exact bounded batch is independently
    replayable, without claiming the first missing or last completed input failed.
    """
    capsules = []
    for case, definition in zip(report["cases"], report["definitions"]):
        indices = sorted({failure["index"] for result in case["executions"].values()
                          for failure in result["summary"]["failures"]})
        interrupted = []
        for configuration in sorted(case["executions"]):
            result = case["executions"][configuration]
            for batch in result.get("batches", []):
                if batch["status"] == "completed":
                    continue
                first, count = batch["first_index"], batch["submitted_inputs"]
                missing = batch["first_missing_index"]
                interrupted.append({"configuration": configuration, "batch": batch,
                                    "ordered_inputs": definition["inputs"][first:first + count],
                                    "expected": definition["expected"][first:first + count],
                                    "first_missing_input_index": None if missing is None else first + missing,
                                    "attribution": "unlocalized process outcome; no failing input or guest instruction established"})
        if not indices and not interrupted:
            continue
        index = indices[0] if indices else None
        capsules.append({"schema": "forge.cpu3f-failure.v1", "classification": "observed-campaign-failure",
                         "campaign_identity": definition["identity"], "case_name": case["name"], "name": definition["name"],
                         "generator": definition["generator"], "original_input_index": index,
                         "input": None if index is None else definition["inputs"][index],
                         "expected": None if index is None else definition["expected"][index],
                         "initial_state": definition["initial_state"], "specimen_hex": case["specimen_hex"],
                         "specimen_sha256": case["specimen_sha256"], "source_revision": report["source_revision"],
                         "sources": report["sources"], "tools": report["tools"],
                         "variants": {key: {field: row[field] for field in ("ir", "darwin_object") if field in row}
                                      for key, row in case["variants"].items()},
                         "execution_artifacts": {key: {field: row[field] for field in ("object", "executable") if field in row}
                                                 for key, row in case["executions"].items()},
                         "outcomes": {} if index is None else {key: row["rows"][index] for key, row in case["executions"].items()},
                         "interrupted_batches": interrupted, "all_failed_input_indices": indices,
                         "first_established_divergence": "scalar/reference execution outcome" if indices else "unlocalized batch process outcome"})
        if report.get("schema") == "forge.cpu3f-experiment.v5":
            capsules[-1].update(schema="forge.cpu3f-failure.v2", producer=report["producer"])
    return capsules


def failure_bindings(report, directory):
    expected = failure_payloads(report)
    retained = report.get("failures")
    campaign.require(type(retained) is list and len(retained) == len(expected), "missing or extra failure capsule")
    for record, payload in zip(retained, expected):
        require_artifact(report, record)
        campaign.require(json.loads(artifact(directory, record)) == payload, "failure capsule differs from validated observations/provenance")
    return len(expected)


def validate(directory, *, check_sources=True):
    begin = time.monotonic()
    directory = Path(directory).resolve()
    report_path = directory / "report.json"
    campaign.require(report_path.stat().st_size <= campaign.MAX_REPORT_BYTES, "campaign report storage budget exceeded")
    report = json.loads(report_path.read_bytes())
    historical = report.get("schema") == "forge.cpu3f-experiment.v1"
    owned = report.get("schema") == "forge.cpu3f-experiment.v5"
    plan = report.get("producer")
    if owned:
        campaign.require(plan["root"] == report["capture_directory"] and plan["revision"] == report["source_revision"]
                         and plan["generation"] == report["generation"] and plan["stage"] == "campaign"
                         and len(plan["attempt"]) == 32, "campaign producer")
    campaign.require(owned or historical or report.get("schema") == "forge.cpu3f-experiment.v2",
                     "unknown campaign evidence schema")
    if not historical and not owned:
        campaign.require(report["sources"]["docs/research/cpu3f-scalability/capture_campaign.py"]["sha256"] ==
                         "a4018272240f6885f6bcc74a1a9c0fff78cba7a4a8a97feb90054cd9621e4732", "historical v2 schema requires the reviewed v2 producer")
    if historical:
        campaign.require(report.get("source_revision") == ORIGINAL_PRODUCER,
                         "historical campaign schema is restricted to its exact producing revision")
    campaign.require(report.get("status") in ("supplemental-complete", "incomplete-or-failed", "incomplete", "failed", "budget-exceeded"),
                     "invalid campaign status")
    campaign.require(report.get("source_unchanged_during_capture") is True, "source changed during campaign")
    campaign.require(report.get("qualification_effect") == "none: generated domains require explicit observation reassessment",
                     "campaign must not assert qualification authority")
    payload_bytes = 0
    for name, record in report["artifacts"].items():
        campaign.require(record["path"] == name, "artifact catalog key differs")
        payload_bytes += len(artifact(directory, record))
    campaign.require(payload_bytes <= 64 * 1024 * 1024, "retained artifact budget exceeded")
    campaign.require(set(report["sources"]) == set(source_paths(historical=historical, owned=owned)), "incomplete producer/reference source scope")
    stage_bindings(report)
    if check_sources:
        from evidence_revisions import History
        sources = report["sources"]
        originals = History(campaign.ROOT).read_many(report["source_revision"], sorted(sources))
        for path, identity in sources.items():
            campaign.require(identity["matches_source_revision"] is True, "uncommitted producing source")
            raw = originals[path]
            campaign.require(len(raw) == identity["bytes"] and hashlib.sha256(raw).hexdigest() == identity["sha256"],
                             "historical producer source differs: " + path)
            if not (historical and path in CORRECTED_SOURCE_PATHS):
                campaign.require(campaign.file_digest(campaign.ROOT / path) == identity["sha256"],
                                 "changed producer/reference dependency requires reassessment: " + path)
        if historical:
            # CPU.3f.1 changes only the three explicitly reviewed transport,
            # preparation and validation owners. Original source identities
            # still resolve exactly; generation, formulas and all observations
            # retain their old contracts. Current producers cannot opt into v1.
            imported = History(campaign.ROOT).read_many(ORIGINAL_PRODUCER, [REFERENCE_STAGE_OWNER])
            campaign.require(hashlib.sha256(imported[REFERENCE_STAGE_OWNER]).hexdigest() ==
                             campaign.file_digest(campaign.ROOT / REFERENCE_STAGE_OWNER), "historical native stage owner changed")
    expected_names = [(name, 0) for name in campaign.pilot.FUNCTIONS] + [("cpuq_sequence", 1), ("cpuq_sequence", 2)]
    campaign.require(len(report["definitions"]) == len(report["cases"]) == len(expected_names), "incomplete campaign specimen inventory")
    campaign.require([(row["name"], row["sequence_template"]) for row in report["definitions"]] == expected_names,
                     "missing or reordered campaign definitions")
    preparations = None if historical else preparation_bindings(report)
    if not historical:
        preparation_commands(report)
    target_attempted = any(row["label"].startswith("lift/") for row in report["commands"])
    if report.get("producer_build") is not None or target_attempted:
        producer_replay = producer_binding(report, directory, check_local=check_sources)
    else:
        campaign.require(not any("batches" in case["executions"].get(config, {}) for case in report["cases"]
                                 for config in ("forge-linux-baseline", "forge-linux-o2")), "missing production build provenance")
        producer_replay = "not applicable: no target-producing stages completed; independent reference evidence retained"
    if preparations is not None:
        campaign.require(preparations["target"]["status"] != "ready" or report.get("producer_build") is not None,
                         "successful target preparation lacks production build provenance")
        selection = report.get("target_selection")
        campaign.require(selection is not None or preparations["target"]["status"] == "not-attempted",
                         "attempted target preparation lacks its prerequisite identity")
        if selection is not None:
            campaign.require(type(selection) is dict and {"probe", "record"} <= set(selection)
                             and all(type(selection[key]) is str and Path(selection[key]).is_absolute() for key in ("probe", "record")),
                             "invalid attempted producer identity")
            if report.get("producer_build") is not None:
                campaign.require("record_artifact" in selection, "accepted producer lacks its attempted input")
                accepted = json.loads(artifact(directory, report["producer_build"]["record"]))
                campaign.require(accepted["probe"]["path"] == selection["probe"], "accepted producer differs from selected probe")
            if "record_artifact" in selection:
                require_artifact(report, selection["record_artifact"])
                if report.get("producer_build") is not None:
                    campaign.require(selection["record_artifact"]["sha256"] == report["producer_build"]["record"]["sha256"],
                                     "accepted producer differs from attempted record")
    configurations = ("unicorn", "forge-macos-baseline", "forge-macos-o2", "native-linux-x64", "forge-linux-baseline", "forge-linux-o2")
    summaries = []
    reference_templates = {}
    native_prefix_bindings(report, directory, reference_templates, preparations)
    original_code = (campaign.pilot.independent_image(artifact(directory, report["images"]["0"]["image"]), "exe")["code"]
                     if "0" in report["images"] else {})
    for case, definition in zip(report["cases"], report["definitions"]):
        campaign.validate_definition(definition)
        campaign.require(case["campaign_identity"] == definition["identity"], "case/input/oracle binding differs")
        campaign.require("inputs" not in case and "expected" not in case, "case must refer to its single campaign input definition")
        expected_tag = definition["name"] + (f"-template-{definition['sequence_template']}" if definition["sequence_template"] else "")
        campaign.require(case["name"] == expected_tag and case["template"] == definition["sequence_template"], "specimen template binding differs")
        image_record = report["images"].get(str(case["template"]))
        if image_record is None:
            campaign.require(preparations is not None and preparations[f"specimen/{case['template']}"]["status"] != "ready",
                             "missing applicable PE specimen")
            campaign.require(not any(key in case for key in ("entry_rva", "specimen_hex", "specimen_sha256", "production_lift", "baseline_ir"))
                             and not case["variants"], "unavailable specimen fabricates producing artifacts")
            rva, body = None, None
        else:
            if preparations is not None:
                campaign.require(preparations[f"specimen/{case['template']}"]["status"] == "ready", "specimen contradicts preparation")
            source = artifact(directory, image_record["source"])
            campaign.require(source == (".set COFF, 1\n" + campaign.sequence_source(case["template"])).encode(), "generated template changed")
            image = artifact(directory, image_record["image"])
            layout = Layout(image)
            rva = image_record["exports"][definition["name"]]
            campaign.require(rva == case["entry_rva"], "different selected PE entry")
            pdata, size = layout.directory(3)
            extents = [struct.unpack_from("<III", image, layout.file_offset(pdata) + at) for at in range(0, size, 12)]
            ends = [end for start, end, _ in extents if start == rva]
            campaign.require(len(ends) == 1 and ends[0] > rva, "ambiguous selected function extent")
            body = image[layout.file_offset(rva):layout.file_offset(rva) + ends[0] - rva]
            campaign.require(body.hex() == case["specimen_hex"] and hashlib.sha256(body).hexdigest() == case["specimen_sha256"],
                             "selected specimen bytes differ from retained PE")
            if case["template"] == 0:
                campaign.require(body.hex() == original_code[definition["name"]]["hex"], "changed original case body")
        campaign.require(set(case["executions"]) == set(configurations), "missing reference or target configuration")
        summary = {"campaign": definition["identity"], "accounting": definition["accounting"], "configurations": {}}
        for configuration, result in case["executions"].items():
            derived = campaign.validate_matrix(definition, result["rows"])
            if "batches" in result:
                binding = {}
                if owned:
                    suffix = {"native-linux-x64": "-reference", "forge-linux-baseline": ".baseline",
                              "forge-linux-o2": ".O2"}[configuration]
                    binding = dict(plan=plan, configuration=configuration,
                                   executable=Path(plan["root"]) / (case["name"] + suffix))
                derived = execution.validate_batch_evidence(definition, result, require_cleanup=owned, **binding)
                require_artifact(report, result["executable"])
                executable = result["executable"]["path"]
                campaign.require(all(Path(row["executable"]).name == executable for row in result["batches"]),
                                 "batch executable binding differs")
                expected_executable = {"sha256": result["executable"]["sha256"], "size": result["executable"]["bytes"]}
                for batch in result["batches"]:
                    execution.validate_executable_identity(batch, expected_executable)
            else:
                campaign.require(result["summary"] == derived, "aggregate summary differs from observations")
            if preparations is not None:
                execution_preparation(report, case, configuration, result, derived)
            if derived["completed_observations"]:
                campaign.require(body is not None, "completed execution lacks its specimen")
                if configuration not in ("unicorn", "forge-macos-baseline", "forge-macos-o2"):
                    campaign.require("batches" in result, "completed native execution lacks batch provenance")
            if configuration == "unicorn":
                from unicorn_reference import INITIAL_RSP, STOP
                if derived["completed_observations"]:
                    campaign.require(report.get("reference_runtime", {}).get("unicorn") == "2.1.4"
                                     and result.get("engine_ownership") == "fresh Unicorn 2.1.4 instance for each input",
                                     "completed reference lacks pinned independent runtime")
                for row in result["rows"]:
                    if row["status"] == "completed":
                        observed = row["architectural_observation"]
                        campaign.require(observed["result"] == row["actual"] and observed["rip"] == STOP
                                         and observed["rsp"] == INITIAL_RSP + 8, "reference completion or projection differs")
            if configuration.startswith("forge-macos-"):
                campaign.require(derived["status"] == "incomplete" and derived["completed_observations"] == 0,
                                 "supplemental producer cannot populate native qualification cells")
            summary["configurations"][configuration] = derived
        reference = case["executions"]["native-linux-x64"]
        if "batches" in reference:
            native_reference_binding(report, directory, case, definition, body, reference_templates)
        if preparations is not None:
            target_prefix_bindings(report, directory, case)
        for variant, config in (("baseline", "forge-linux-baseline"), ("O2", "forge-linux-o2")):
            actual = case["executions"][config]
            if "batches" not in actual:
                continue
            item = case["variants"][variant]
            campaign.require(item["linux_execution"] == {"configuration": config}, "variant execution association differs")
            for key in ("ir", "darwin_object"):
                require_artifact(report, item[key])
            tag = case["name"]
            # Paths in commands refer to the original capture directory. Replay
            # binds basenames and content identities, permitting archive moves.
            original_directory = Path(command(report, "lift/" + tag)["argv"][-1]).parent
            base = original_directory / (tag + ".baseline.ll")
            current = original_directory / item["ir"]["path"]
            lifted = command(report, "lift/" + tag)
            campaign.require(lifted["argv"][1:] == [str(original_directory / image_record["image"]["path"]), f"{rva:x}", str(base)],
                             "production translation input differs")
            if variant == "baseline":
                checked = command(report, "verify/" + tag)
                campaign.require(checked["argv"][1:] == ["-passes=verify", "-disable-output", str(base)], "baseline verifier differs")
                campaign.require(current == base, "baseline IR substituted")
            else:
                checked = command(report, "optimize/" + tag)
                campaign.require(checked["argv"][1:] == ["-S", "-passes=verify,default<O2>,verify", str(base), "-o", str(current)],
                                 "O2 pipeline or input differs")
            codegen = output_binding(report, "codegen-linux/" + tag + "." + variant,
                original_directory / actual["object"]["path"], [current])
            campaign.require(codegen["argv"][1:5] == ["-O=2", "-mtriple=x86_64-unknown-linux-gnu", "-relocation-model=pic", "-filetype=obj"],
                             "supplemental code generation configuration differs")
            output_binding(report, "link-linux/" + tag + "." + variant,
                           original_directory / actual["executable"]["path"],
                           [original_directory / "harness.o", original_directory / actual["object"]["path"]])
            arm = original_directory / item["darwin_object"]["path"]
            arm_command = output_binding(report, "codegen-arm64/" + tag + "/" + variant, arm, [current])
            campaign.require(arm_command["argv"][1:] == ["-O=2", "-filetype=obj", str(current), "-o", str(arm)],
                             "Darwin object configuration differs")
            inspected = command(report, "inspect-arm64/" + tag + "/" + variant)
            campaign.require(inspected["argv"][1:] == ["--file-header", str(arm)], "Darwin object inspection differs")
            import inspect_ir
            campaign.require(item["darwin_object_header"] == inspect_ir.darwin_object_header(inspected["stdout"]),
                             "Darwin object header differs")
            campaign.require(item["target"] == inspect_ir.validate_ir_target(artifact(directory, item["ir"]).decode(), rva),
                             "IR target identity differs")
        summaries.append(summary)
    if preparations is None or preparations["reduction"]["status"] == "ready":
        reduction = reduction_binding(report, directory)
    else:
        campaign.require("reduction_control" not in report, "reduction contradicts unsuccessful preparation")
        reduction = {"status": preparations["reduction"]["status"], "reason": preparations["reduction"]["reason"]}
    failure_count = failure_bindings(report, directory)
    complete = all(row["configurations"][config]["status"] == "complete" for row in summaries
                   for config in ("unicorn", "native-linux-x64", "forge-linux-baseline", "forge-linux-o2"))
    execution_complete = all(result["summary"]["completed_observations"] == len(definition["inputs"])
        and all(batch["status"] == "completed" for batch in result.get("batches", []))
        for case, definition in zip(report["cases"], report["definitions"])
        for configuration, result in case["executions"].items() if not configuration.startswith("forge-macos-"))
    disagreements = sum(failure["category"] == "scalar-mismatch" for row in summaries
                        for result in row["configurations"].values() for failure in result["failures"])
    comparisons = sum(result["comparisons"] for row in summaries for result in row["configurations"].values())
    # No aggregate pass can hide a per-input disagreement or missing variant.
    if report["status"] == "supplemental-complete":
        campaign.require(complete, "asserted supplemental success lacks complete outcomes")
    return {"schema": "forge.cpu3f-replay.v1", "supplemental_complete": complete,
            "evidence_integrity": "valid", "qualification_eligible": False,
            "supplemental_execution_complete": execution_complete,
            "semantic_comparison": "disagreement" if disagreements else "matching-observed-values" if comparisons else "unobserved",
            "semantic_disagreements": disagreements,
            "campaign_completeness": "incomplete: native macOS execution remains unavailable",
            "source_compatibility": "CPU.3f.1 reviewed reader/transport correction for exact original producer" if historical else "current producer",
            "native_qualification": "incomplete", "campaigns": summaries, "payload_bytes": payload_bytes,
            "report_bytes": report_path.stat().st_size,
            "producer_replay": producer_replay, "reduction": reduction,
            "failure_capsules": failure_count,
            "elapsed_seconds": time.monotonic() - begin}


def accounting():
    """Ask the existing evaluator; experimental domains supply no passing rows."""
    import qualification
    from qualification_evidence import CONFIGURATIONS, load_catalog
    cases, metadata = load_catalog()
    result = qualification.evaluate(qualification.read_json(qualification.ASSOCIATIONS), cases,
                                    CONFIGURATIONS, qualification.read_json(qualification.BASELINE))
    result.update(mode="structural-only; CPU.3f generated domains are supplemental", evidence=metadata)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--qualification-report", type=Path)
    args = parser.parse_args()
    result = validate(args.directory)
    if args.report:
        args.report.write_text(json.dumps(result, indent=2) + "\n")
    if args.qualification_report:
        args.qualification_report.write_text(json.dumps(accounting(), indent=2) + "\n")
    print(json.dumps({key: result[key] for key in ("supplemental_complete", "native_qualification", "payload_bytes", "elapsed_seconds")}))
    return int(not result["supplemental_complete"])


if __name__ == "__main__":
    raise SystemExit(main())
