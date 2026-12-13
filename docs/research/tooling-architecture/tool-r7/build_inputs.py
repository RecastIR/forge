"""Reopen generated CMake dependencies offline and compare them to the sealed source map."""
from hashlib import file_digest
from pathlib import Path
import re
import subprocess


def digest(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def project(graph, trusted):
    external, result = {}, {}
    for layout in ("explicit", "standard"):
        source = graph / layout / "Forge π"
        root = source / "build" if layout == "standard" else source.parent / "build µ"
        for preset in ("dev", "sanitize", "release"):
            build = root / preset
            make = build / "CMakeFiles/Makefile.cmake"
            group = make.read_text().split("set(CMAKE_MAKEFILE_DEPENDS\n", 1)[1].split("\n  )", 1)[0]
            seen, generated = set(), {}
            for name in re.findall(r'^  "([^"]+)"$', group, flags=re.M):
                p = (build / name).resolve(strict=True)
                if p.is_relative_to(build):
                    generated[str(p.relative_to(build))] = digest(p)
                elif p.is_relative_to(source):
                    rel = str(p.relative_to(source))
                    assert digest(p) == trusted[rel], rel
                    seen.add(rel)
                else:
                    binding = digest(p)
                    assert external.setdefault(str(p), binding) == binding
            assert {"CMakeLists.txt", "tests/CMakeLists.txt", "tests/integration/probe_process_interpreter.py",
                    "tests/integration/process_execution.py", "tests/integration/process_inventory.py"} <= seen
            cache = build / "CMakeCache.txt"
            assert "CMakeCache.txt" in generated
            failed = preset == "dev" and layout == "explicit"
            stamp = dict(project=sorted(seen), generated=generated, make=digest(make), after_failure=failed)
            result[layout + "-" + preset] = stamp
            if not failed:
                stamp["settings"] = dict(re.findall(
                    r"^(CMAKE_(?:CXX_COMPILER|C_COMPILER|GENERATOR|OSX_SYSROOT|COMMAND|MAKE_PROGRAM|BUILD_TYPE)|"
                    r"FORGE_(?:CONFIGURED_PRESET|CONFIGURED_PROFILE_ID|ENABLE_SANITIZERS)|Python3_EXECUTABLE)"
                    r":[^=\n]*=(.*)$", cache.read_text(), flags=re.M))
                assert stamp["settings"]["FORGE_CONFIGURED_PRESET"] == preset
    tools = {}
    for name in ("ld", "clang", "clang++", "make"):
        path = Path(subprocess.check_output(["/usr/bin/xcrun", "--find", name], text=True).strip())
        tools[name] = dict(path=str(path), sha256=digest(path))
    return dict(configurations=result, external=external, selected_tools=tools)
