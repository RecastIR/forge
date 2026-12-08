#!/usr/bin/env python3
"""Bounded native-build recipe and artifact relationships for COMP.2a.

The snapshots are observations, not proof that bytes were executed. This module
reconstructs the reported synthetic experiment from those observations and the
retained, unquiet compiler commands. It never reads a historical absolute path.
"""

import hashlib
import math
from pathlib import Path
import re
import shlex


SNAPSHOT_STAGES = {
    "minimal_generated": ("E1.translate", None),
    "minimal_after_original": ("E1.translate", "E1.build-original"),
    "minimal": ("E1.translate", "E1.build"),
    "scale_generated": ("E5.translate-cold", None),
    "scale_cold": ("E5.translate-cold", "E5.build-cold"),
    "scale_noop": ("E5.translate-cold", "E5.build-noop"),
    "scale_identical_before_build": ("E5.translate-identical", "E5.build-noop"),
    "scale_identical_after_build": ("E5.translate-identical", "E5.build-identical"),
    "scale_edit_before_build": ("E5.translate-edit", "E5.build-identical"),
    "scale_final": ("E5.translate-edit", "E5.build-edit"),
}


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _integer(value, minimum=0):
    return type(value) is int and value >= minimum


def _successful(stages, name):
    return name is not None and stages[name]["status"] == "success"


def compile_flags(kit, contract, include_header=True):
    """Keep the explicit include adaptation visible in the actual command."""
    flags = list(contract["native_build"]["flags"])
    header = ["-include", "gen/recomp_funcs.h"]
    _require(flags[-2:] == header, "native build requires the declared header adaptation")
    return flags[:-2] + [f"-I{kit}/runtime/recomp32", "-Igen"] + (
        header if include_header else [])


def makefile_text(kit, contract):
    """Reconstruct the producer's recipe using its historical upstream path."""
    compiler = contract["native_build"]["compiler"]
    _require(contract["native_build"]["parallelism"] == 1,
             "the bounded build profile is serial")
    flags = compile_flags(kit, contract)
    # This producer supports the recorded simple POSIX paths, not arbitrary
    # Make expressions or shell fragments supplied through a capture manifest.
    for token in [str(kit), compiler, *flags, *contract["native_build"]["link_flags"]]:
        _require(not re.search(r"[\s$#;`\\]", token), "unsupported native recipe token")
    return (
        f"CC := {compiler}\nCFLAGS := {' '.join(flags)}\n"
        "SOURCES := $(wildcard gen/recomp_*.c) harness.c\n"
        "OBJECTS := $(SOURCES:.c=.o)\n"
        "all: native-probe\n"
        "native-probe: $(OBJECTS)\n"
        f"\t$(CC) $(OBJECTS) -o $@ {' '.join(contract['native_build']['link_flags'])}\n"
        f"%.o: %.c gen/recomp_funcs.h {kit}/runtime/recomp32/recomp_types.h\n"
        "\t$(CC) $(CFLAGS) -c $< -o $@\n")


def artifact_inventory(count, split):
    _require(_integer(count, 1) and _integer(split, 1), "invalid partition configuration")
    bodies = [f"gen/recomp_{index:04d}.c" for index in range(math.ceil(count / split))]
    sources = bodies + ["gen/recomp_dispatch.c", "harness.c"]
    objects = [name[:-2] + ".o" for name in sources]
    return {
        "body_sources": bodies,
        "generated_sources": bodies + ["gen/recomp_dispatch.c"],
        "generated_metadata": ["gen/recomp_funcs.h", "functions.json"],
        "infrastructure": ["Makefile", "harness.c", "input.exe"],
        "compilation_sources": sources,
        "objects": objects,
        "executable": ["native-probe"],
    }


def snapshot_delta(before, after):
    """Classify every artifact; content identity includes both digest and size."""
    result = {name: [] for name in ("unchanged", "retimestamped", "content_changed",
                                    "added", "removed")}
    result["added"] = sorted(set(after) - set(before))
    result["removed"] = sorted(set(before) - set(after))
    for name in sorted(set(before) & set(after)):
        old, new = before[name], after[name]
        if (old["sha256"], old["bytes"]) != (new["sha256"], new["bytes"]):
            result["content_changed"].append(name)
        elif old["mtime_ns"] != new["mtime_ns"]:
            result["retimestamped"].append(name)
        else:
            result["unchanged"].append(name)
    return result


def _identity(artifact):
    return {name: artifact[name] for name in ("sha256", "bytes")}


def _validate_artifact(artifact, label):
    _require(isinstance(artifact, dict) and set(artifact) == {"sha256", "bytes", "mtime_ns"},
             f"invalid artifact schema: {label}")
    _require(isinstance(artifact["sha256"], str)
             and re.fullmatch(r"[0-9a-f]{64}", artifact["sha256"])
             and _integer(artifact["bytes"], 1) and _integer(artifact["mtime_ns"], 1),
             f"invalid artifact identity: {label}")


def _validate_snapshots(receipt, contract, fixture_bytes, harness_text, stages):
    snapshots = receipt["snapshots"]
    _require(set(snapshots) == set(SNAPSHOT_STAGES), "build snapshot inventory mismatch")
    _require(set(receipt["build_recipes"]) == {"minimal", "scale"}, "build recipe inventory mismatch")
    fixture = contract["fixture"]
    kit = str(Path(receipt["paths"]["upstream"]) / "pcrecomp")
    recipe = makefile_text(kit, contract)
    expected_recipe = {"content": recipe, "sha256": sha256(recipe.encode())}
    for name, retained in receipt["build_recipes"].items():
        _require(retained == expected_recipe, f"native recipe differs from producer: {name}")

    digest_sizes = {}
    for name, files in snapshots.items():
        minimal = name.startswith("minimal")
        count = fixture["minimal_functions"] if minimal else fixture["scalability_functions"]
        split = fixture.get("minimal_split", 1) if minimal else fixture["scalability_split"]
        inventory = artifact_inventory(count, split)
        generated = set(inventory["generated_sources"] + inventory["generated_metadata"])
        compiled = set(inventory["objects"] + inventory["executable"])
        required = set(inventory["infrastructure"])
        translation, build = SNAPSHOT_STAGES[name]
        if _successful(stages, translation):
            required |= generated
        if _successful(stages, build):
            required |= compiled
        allowed = set(inventory["infrastructure"]) | generated | compiled
        if name in ("minimal_generated", "scale_generated"):
            allowed -= compiled
        _require(required <= set(files) <= allowed, f"artifact inventory mismatch: {name}")
        for artifact_name, artifact in files.items():
            _validate_artifact(artifact, f"{name}/{artifact_name}")
            prior_size = digest_sizes.setdefault(artifact["sha256"], artifact["bytes"])
            _require(prior_size == artifact["bytes"], "one artifact digest has contradictory sizes")
        edited = name in ("scale_edit_before_build", "scale_final")
        leaf = fixture.get("edited_leaf_value", fixture["leaf_value"] + 1) if edited else fixture["leaf_value"]
        original = fixture_bytes(None, count, leaf)
        for filename, content in (("input.exe", original), ("harness.c", harness_text.encode()),
                                  ("Makefile", recipe.encode())):
            _require(_identity(files[filename]) == {"sha256": sha256(content), "bytes": len(content)},
                     f"producer artifact mismatch: {name}/{filename}")
    return artifact_inventory(fixture["scalability_functions"], fixture["scalability_split"])


def _compiler_activity(text, kit, contract, sources, include_header=True, successful=True):
    """Read actual emitted command lines, rejecting altered or duplicate commands."""
    compiler = contract["native_build"]["compiler"]
    flags = compile_flags(kit, contract, include_header)
    expected = {tuple([compiler, *flags, "-c", source, "-o", source[:-2] + ".o"]): source
                for source in sources}
    objects = [source[:-2] + ".o" for source in sources]
    link = [compiler, *objects, "-o", "native-probe", *contract["native_build"]["link_flags"]]
    compiled, linked = [], 0
    for line in text.splitlines():
        # Diagnostics may contain quoting that is not shell syntax. Only the
        # recipe's command lines are parsed; diagnostic prose is not an oracle.
        first = line.lstrip().split(maxsplit=1)[0] if line.strip() else ""
        if first != compiler and Path(first).name not in {"gcc", "cc", "clang", "g++", "c++"}:
            if successful and line.strip():
                _require(re.fullmatch(r"make(?:\[\d+\])?: (?:Nothing to be done for ['`]all['`]\."
                                      r"|['`]all['`] is up to date\.)", line) is not None,
                         "unrecognized successful native build output")
            continue
        try:
            command = shlex.split(line)
        except ValueError as error:
            raise ValueError("malformed compiler command") from error
        key = tuple(command)
        if key in expected:
            _require(not linked and expected[key] not in compiled,
                     "duplicate compilation or compilation after linking")
            compiled.append(expected[key])
        elif command == link:
            linked += 1
            _require(linked == 1, "duplicate native link invocation")
        else:
            raise ValueError("unexpected native compiler command")
    _require(compiled == [source for source in sources if source in compiled],
             "native compilation order differs from serial recipe")
    return {"compiled_sources": compiled,
            "object_targets": [source[:-2] + ".o" for source in compiled],
            "link_invocations": linked}


def _build_transition(before, after, activity, sources, label):
    compiled = activity["compiled_sources"]
    produced = set(activity["produced_objects"])
    _require(activity["link_invocations"] == (1 if compiled else 0),
             f"missing or unexpected link invocation: {label}")
    _require(compiled == sources or not compiled,
             f"unexpected partial build in this experiment: {label}")
    for name in set(before) | set(after):
        if name in produced or (name == "native-probe" and compiled):
            _require(name in after, f"compiled artifact missing: {label}/{name}")
            if name in before:
                _require(after[name]["mtime_ns"] > before[name]["mtime_ns"],
                         f"compiled artifact timestamp did not advance: {label}/{name}")
        else:
            _require(name in before and name in after and before[name] == after[name],
                     f"uncompiled artifact changed: {label}/{name}")
    for source in compiled:
        object_name = source[:-2] + ".o"
        _require(after[object_name]["mtime_ns"] >= max(after[source]["mtime_ns"],
                                                       after["gen/recomp_funcs.h"]["mtime_ns"]),
                 f"object predates a generated dependency: {label}/{object_name}")
    if compiled:
        _require(after["native-probe"]["mtime_ns"] >= max(after[name]["mtime_ns"] for name in produced),
                 f"native executable predates its objects: {label}")


def _regeneration(before, after, generated, changed, label):
    _require(set(before) == set(after), f"regeneration added or removed artifacts: {label}")
    for name in before:
        old, new = before[name], after[name]
        if name in changed:
            _require(old["sha256"] != new["sha256"], f"expected changed content missing: {label}/{name}")
            _require(old["bytes"] == new["bytes"], f"single-immediate edit changed size: {label}/{name}")
        else:
            _require(_identity(old) == _identity(new), f"unexpected regenerated content change: {label}/{name}")
        if name in generated or name == "input.exe" and name in changed:
            _require(new["mtime_ns"] > old["mtime_ns"], f"regenerated timestamp did not advance: {label}/{name}")
        else:
            _require(new["mtime_ns"] == old["mtime_ns"], f"unwritten artifact timestamp changed: {label}/{name}")
    return snapshot_delta(before, after)


def _bind_executions(receipt, stages):
    bindings = receipt["execution_artifacts"]
    expected = {}
    for stage, snapshot in (("E1.execute", "minimal"), ("E5.execute-edit", "scale_final")):
        if stages[stage]["status"] in ("success", "nonzero_exit", "timeout"):
            files = receipt["snapshots"][snapshot]
            _require("native-probe" in files, f"executed native artifact absent: {stage}")
            expected[stage] = {"input": _identity(files["input.exe"]),
                               "native": _identity(files["native-probe"])}
        elif stage in bindings and stages[stage]["status"] == "launch_failed":
            # A launch can fail after the executable was inspected, for example
            # because the loader is unavailable. That receipt is still useful.
            files = receipt["snapshots"][snapshot]
            _require("native-probe" in files, f"launch receipt has no artifact: {stage}")
            expected[stage] = {"input": _identity(files["input.exe"]),
                               "native": _identity(files["native-probe"])}
    _require(bindings == expected, "native execution artifact binding mismatch")


def verify_builds(receipt, logs, contract, fixture_bytes, harness_text):
    """Validate retained build evidence and return its reconstructed conclusions.

    Failed stages retain role-bounded partial snapshots and parsed activity.
    Only successful stages contribute regeneration/build/edited-run conclusions.
    Stage status and prerequisite validation belongs to the capture contract.
    """
    stages = {stage["id"]: stage for stage in receipt["stages"]}
    inventory = _validate_snapshots(receipt, contract, fixture_bytes, harness_text, stages)
    snapshots = receipt["snapshots"]
    kit = str(Path(receipt["paths"]["upstream"]) / "pcrecomp")
    fixture = contract["fixture"]
    minimal_inventory = artifact_inventory(fixture["minimal_functions"], fixture.get("minimal_split", 1))
    activity = {}
    builds = (
        ("E1.build-original", "minimal_generated", "minimal_after_original", minimal_inventory),
        ("E1.build", "minimal_after_original", "minimal", minimal_inventory),
        ("E5.build-cold", "scale_generated", "scale_cold", inventory),
        ("E5.build-noop", "scale_cold", "scale_noop", inventory),
        ("E5.build-identical", "scale_identical_before_build", "scale_identical_after_build", inventory),
        ("E5.build-edit", "scale_edit_before_build", "scale_final", inventory),
    )
    for stage, before_name, after_name, selected in builds:
        if stage not in logs:
            continue
        parsed = _compiler_activity(logs[stage], kit, contract, selected["compilation_sources"],
                                    include_header=stage != "E1.build-original",
                                    successful=_successful(stages, stage))
        before, after = snapshots[before_name], snapshots[after_name]
        parsed["produced_objects"] = [name for name in parsed["object_targets"]
                                      if name in after and (name not in before or before[name] != after[name])]
        parsed["status"] = stages[stage]["status"]
        activity[stage] = parsed
        if _successful(stages, stage):
            expected = [] if stage == "E5.build-noop" else selected["compilation_sources"]
            _require(parsed["compiled_sources"] == expected, f"compilation inventory mismatch: {stage}")
            _require(parsed["produced_objects"] == parsed["object_targets"],
                     f"invoked compilation has no resulting artifact: {stage}")
            parsed["classification"] = "complete_recompilation" if expected else "no_compilation"
            _build_transition(snapshots[before_name], snapshots[after_name], parsed,
                              selected["compilation_sources"], stage)
        else:
            parsed["classification"] = "unsuccessful_execution"
            if stage == "E1.build-original" and stages[stage]["status"] == "nonzero_exit":
                _require(parsed["compiled_sources"] == selected["compilation_sources"][:1]
                         and parsed["link_invocations"] == 0 and not parsed["produced_objects"],
                         "original build failure lacks its bounded compilation observation")

    generated = set(inventory["generated_sources"] + inventory["generated_metadata"])
    deltas = {}
    if _successful(stages, "E5.build-noop"):
        deltas["noop"] = snapshot_delta(snapshots["scale_cold"], snapshots["scale_noop"])
    if _successful(stages, "E5.translate-identical"):
        deltas["identical_regeneration"] = _regeneration(
            snapshots["scale_noop"], snapshots["scale_identical_before_build"], generated, set(), "identical")
    edited_leaf = fixture.get("edited_leaf_value", fixture["leaf_value"] + 1)
    old_fixture = fixture_bytes(None, fixture["scalability_functions"], fixture["leaf_value"])
    new_fixture = fixture_bytes(None, fixture["scalability_functions"], edited_leaf)
    edited_offsets = [index for index, (old, new) in enumerate(zip(old_fixture, new_fixture)) if old != new]
    immediate_offset = 512 + (fixture["scalability_functions"] - 1) * fixture["function_stride"] + 4
    _require(len(old_fixture) == len(new_fixture) and edited_offsets == [immediate_offset],
             "fixture edit is not the declared one-byte immediate change")
    changed_body = inventory["body_sources"][-1]
    if _successful(stages, "E5.translate-edit"):
        deltas["edited_regeneration"] = _regeneration(
            snapshots["scale_identical_after_build"], snapshots["scale_edit_before_build"],
            generated, {"input.exe", changed_body}, "edited")
    if _successful(stages, "E5.build-identical"):
        deltas["identical_build"] = snapshot_delta(snapshots["scale_identical_before_build"],
                                                   snapshots["scale_identical_after_build"])
        for name in inventory["objects"] + inventory["executable"]:
            _require(_identity(snapshots["scale_identical_before_build"][name])
                     == _identity(snapshots["scale_identical_after_build"][name]),
                     f"identical-input native artifact content changed: {name}")
    if _successful(stages, "E5.build-edit"):
        deltas["edited_build"] = snapshot_delta(snapshots["scale_edit_before_build"], snapshots["scale_final"])
        for name in inventory["objects"] + inventory["executable"]:
            same = _identity(snapshots["scale_edit_before_build"][name]) == _identity(snapshots["scale_final"][name])
            _require(same == (name not in {changed_body[:-2] + ".o", "native-probe"}),
                     f"edited compiled content inventory mismatch: {name}")

    _bind_executions(receipt, stages)
    expected_return = fixture["scalability_functions"] - 1 + edited_leaf
    execution = None
    if _successful(stages, "E5.execute-edit"):
        from outcome_evidence import validate_native_execution
        execution = validate_native_execution(logs["E5.execute-edit"], expected_return, "E5.execute-edit")
    return {"artifact_roles": inventory, "activity": activity, "snapshot_deltas": deltas,
            "fixture_edit": {"offsets": edited_offsets, "old_leaf": fixture["leaf_value"],
                             "new_leaf": edited_leaf},
            "edited_execution": execution}
