"""Project only the pinned Apple CLI branch, without running CMake."""
import re
from shlex import split

from obligations import fixture_bytes, logical
from origins import check, encode, imports

CMAKE = "parent:tests/CMakeLists.txt"
ORCHESTRATOR = "parent:tools/test-forge.sh"
PRESETS = ("dev", "sanitize", "release", "xcode-debug", "xcode-release")


def variables(source, preset):
    config = "Release" if preset.endswith("release") else "Debug"
    xcode = preset.startswith("xcode")
    build = "/build/" + ("xcode" if xcode else preset)
    products = "/" + config if xcode else ""
    tools = ("llvm-mc", "lld-link", "llvm-dlltool", "llvm-readobj", "llvm-ar", "clang", "llc", "opt")
    flags = ["-fsanitize=address,undefined"] if preset == "sanitize" else []
    linker = ["xcrun", "--sdk", "macosx", "/usr/bin/c++", *flags, "-arch", "arm64"]
    fixtures = f"{build}/fixtures/{config}"
    test = "/source/tests/integration"
    values = dict(PROJECT_SOURCE_DIR="/source", CMAKE_CURRENT_SOURCE_DIR="/source/tests",
                  CMAKE_COMMAND="/bin/cmake", PROJECT_BINARY_DIR=build, FORGE_BUILD_ROOT="/build",
                  Python3_EXECUTABLE="/bin/python3.12", LLVM_DIR="/llvm/lib/cmake/llvm", llvm_bin="/llvm/bin",
                  executable_test=test + "/test_executable.py", provider_pair_test=test + "/test_provider_pair.py",
                  FORGE_NATIVE_GENERATED_INCLUDE=build + "/generated", nested_build_slots="2", fixtures=fixtures,
                  executable_sdk="macosx", executable_link_flags=flags, harness_linker=linker, build_test_ccache="",
                  fixture_oracle=["--readobj", "/llvm/bin/llvm-readobj"],
                  object_tools=["/llvm/bin/" + tool for tool in ("opt", "llc", "llvm-readobj")],
                  build_test_args=["/source", "/bin/cmake", "/llvm/lib/cmake/llvm", "/llvm/bin", "/build/tmp",
                                   "1", build + "/toolchain.cmake", config, "Xcode" if xcode else "Ninja", "1", fixtures])
    values.update({tool: "/llvm/bin/" + tool for tool in tools})
    objects = dict(re.findall(r"add_library\((\w+) OBJECT (support/\w+.cpp)\)", source))

    def target(name):
        if name == "forge":
            return build + products + "/forge"
        if name in ("forge_startup", "forge_runtime"):
            return f"{build}{products}/lib{name}.a"
        return build + "/tests" + products + "/" + name

    def expand(raw):
        args = []
        for word in split(raw):
            if word.startswith("${") and word.endswith("}") and word[2:-1] in values:
                value = values[word[2:-1]]
                args.extend(value if type(value) is list else [value])
                continue
            word = re.sub(r"\$\{([^}]+)}", lambda m: values[m[1]], word).replace("$<CONFIG>", config)
            word = re.sub(r"\$<TARGET_FILE:(\w+)>", lambda m: target(m[1]), word)
            word = re.sub(r"\$<TARGET_OBJECTS:(\w+)>", lambda m:
                          f"{build}/tests/CMakeFiles/{m[1]}.dir/{objects[m[1]]}.o", word)
            check("$" not in word, word)
            args.append(word)
        return args

    for name in ("process_products", "process_owner"):
        values[name] = expand(re.search(r"set\(" + name + r" ([^)]+)\)", source)[1])
    return expand, target, build, config


def graph(folder, preset):
    source = (folder / "parent/tests/CMakeLists.txt").read_text()
    expand, target, build, config = variables(source, preset)
    xcode = preset.startswith("xcode")
    rows = {}
    props = {}

    def unfold(loop):
        blocks = []
        for value in loop[2].split():
            script = {"discovery": "test_functions", "guest_imports": "test_imports"}.get(value, "test_inspect")
            body = loop[3].replace("${" + loop[1] + "}", value)
            blocks.append(body.replace("$" + "{script}", script + ".py"))
        return "\n".join(blocks)

    source = re.sub(r"foreach\((suite|mode|memory_suite) ([^)]+)\)(.*?)endforeach\(\)", unfold, source, flags=re.S)
    for match in re.finditer(r"\b(add_test|set_tests_properties|set_property)\(([^)]+)\)", source):
        action, raw = match.groups()
        if action == "set_property" and not raw.startswith("TEST "):
            continue
        if "guest_process" in raw:
            grouped = "--group" in raw or "RESOURCE_LOCK" in raw
            if grouped == xcode or ("guest_process_managed" in raw and preset == "release"):
                continue
        if (("native_console PROPERTIES TIMEOUT 300" in raw or "guest_image PROPERTIES PROCESSORS" in raw)
                and preset != "sanitize"):
            continue
        if "COST " in raw and preset != "dev":
            continue
        args = expand(raw)
        if action == "add_test":
            keyword, name, command, *argv = args
            check((keyword, command) == ("NAME", "COMMAND") and name not in rows, name)
            if argv[0] == name:
                argv[0] = target(name)
            rows[name] = dict(name=name, config=config, command=argv)
            props[name] = {"WORKING_DIRECTORY": build + "/tests"}
        elif action == "set_property":
            for name in args[1:args.index("APPEND")]:
                check(args[-3:-1] == ["PROPERTY", "ENVIRONMENT"], name)
                props[name].setdefault("ENVIRONMENT", []).append(args[-1])
        else:
            pos = args.index("PROPERTIES")
            for name in args[:pos]:
                for key, value in zip(args[pos+1::2], args[pos+2::2], strict=True):
                    if key == "FIXTURES_REQUIRED":
                        props[name]["DEPENDS"] = ["fixtures"]
                    if key in ("FIXTURES_SETUP", "FIXTURES_REQUIRED", "RESOURCE_LOCK", "ENVIRONMENT"):
                        value = [value]
                    elif value.isdecimal():
                        value = int(value)
                    props[name][key] = value
    for name, row in rows.items():
        row["properties"] = [dict(name=k, value=v) for k, v in sorted(props[name].items())]

    with imports(folder / "candidate"):
        import native_oracles as candidate
        import ctest_selections
        selections = ctest_selections.NATIVE, ctest_selections.RELEASE, ctest_selections.BEHAVIOR
    with imports(folder / "parent"):
        import native_oracles as original
        check(selections == (original.REQUIRED, original.RELEASE_REQUIRED, original.BEHAVIOR_TESTS),
              "selection drift")
        complete = set(original.NATIVE_TESTS)
        if xcode or preset == "release":
            complete.remove("guest_process_managed")
        check(set(rows) == complete, (preset, complete.symmetric_difference(rows)))
        wanted = {"fixtures", "cli"} if xcode else set(original.RELEASE_REQUIRED) if preset == "release" else complete
        selected = [row for name, row in rows.items() if name in wanted]
        if not xcode:
            check(candidate.configured_commands(selected, preset) == original.configured_commands(selected, preset),
                  "command ownership drift")
        check(len(selected) == (2 if xcode else 7 if preset == "release" else 89), preset)
    return list(rows.values()), selected


def start(w, folder, preset, *, focused=()):
    """Build once. Require the setup producer before each fixture consumer."""
    all_rows, selected = graph(folder, preset)
    xcode = preset.startswith("xcode")
    producer = "macos-" + (preset if preset in ("dev", "sanitize") else "presets")
    if focused:
        selected = [r for r in selected if r["name"] in focused]
        check({r["name"] for r in selected} == set(focused), focused)
    lane = w.lane(preset, "registration", producer=producer)
    names = [r["name"] for r in selected]
    w.tallies[preset + "/ctest"] = dict(registered=len(all_rows), selected=names)
    config = selected[0]["config"]
    build = "/build/" + ("xcode" if xcode else preset)
    binary = build + ("/" + config if xcode else "") + "/forge"
    predecessor = [w.last["xcode-debug/ctest"]] if preset == "xcode-release" else []
    if "workflow/" + producer in w.last:
        predecessor.append(w.last["workflow/" + producer])
    if preset == "xcode-debug":
        predecessor.append(w.last["release/ctest"])
    limit = "--test-output-size-passed 1048576 --test-output-size-failed 1048576"
    arguments = f'CTEST_ARGS={limit} --output-junit "{build}/required-tests.xml"'
    if preset == "release":
        with imports(folder / "parent"):
            from native_oracles import RELEASE_REQUIRED
        arguments += ' -R "^(' + "|".join(map(re.escape, RELEASE_REQUIRED)) + ')$$"'
    command = ["make", "test", "PRESET=" + preset, "BUILD_TESTING=ON", arguments]
    if xcode:
        command = (["make", "test", "PRESET=xcode", "CONFIG=Debug", "CTEST_ARGS=-R ^cli$$"] if config == "Debug"
                   else ["cmake", "--build", build, "--config", config])
    stage = w.add(lane, "build-stage", preset, ORCHESTRATOR, after=predecessor,
                  argv=command, cwd="/source",
                  inputs={"test": "^cli$" if xcode else "release" if preset == "release" else "full",
                          "output-byte-bound": None if xcode else 1048576},
                  files=[w.file(preset + "/products/forge", fixture_bytes("forge", w.subject, preset))])
    if preset == "xcode-release":
        w.add(lane, "xcode-test", preset, ORCHESTRATOR, parent=stage, cwd="/source",
              argv=["ctest", "--test-dir", build, "--output-on-failure", "--no-tests=error", "-C", "Release",
                    "-R", "^cli$"])
    for row in all_rows:
        w.add(lane, "registered", row["name"], CMAKE, parent=stage, inputs=row, reviewed=True,
              want=logical(dict(selected=row["name"] in names)))
    order = w.add(lane, "selection", preset, ORCHESTRATOR, parent=stage, inputs=dict(names=names),
                  files=[w.file(preset + "/inventory.json", encode(dict(tests=all_rows, selected=names)) + b"\n")])
    ends = {}
    for row in sorted(selected, key=lambda r: r["name"] != "fixtures"):
        name = row["name"]
        props = {v["name"]: v["value"] for v in row["properties"]}
        suite = w.lane(preset, name, producer=producer)
        requires = [ends[d] for d in props.get("DEPENDS", [])]
        w.add(suite, "driver", name, CMAKE, parent=order, after=[order, *requires], argv=row["command"],
              cwd=props["WORKING_DIRECTORY"], seconds=props.get("TIMEOUT"), env=props.get("ENVIRONMENT", []),
              inputs=dict(binary=binary, built_by=stage, fixture=requires, properties=props),
              reviewed=True, branch="fixture" if name == "fixtures" else "selected")
        if name == "fixtures":
            if w.subject == "jump":
                from successor import fixture
                fixture(w, preset)
            ends[name] = w.add(suite, "shared", "pe_images", CMAKE, files=[
                w.file(preset + "/products/pe-images", fixture_bytes("PE-set", w.subject, preset))])
    return names


def close(w, preset, names):
    # Distinct suite completions and ordered JUnit inventory. No total order across workers.
    producer = w.lanes[preset + "/registration"]["producer"]
    dependencies = []
    for name in names:
        lane = preset + "/" + name
        dependencies.append(w.add(lane, "complete", name, ORCHESTRATOR, want=logical({"stream": "complete"})))
    w.add(w.lane(preset, "ctest", producer=producer), "ctest", preset, ORCHESTRATOR, after=dependencies,
          inputs=dict(names=names, archive=preset + "/junit.xml"), want=logical({"exit": 0, "skipped": []}))
