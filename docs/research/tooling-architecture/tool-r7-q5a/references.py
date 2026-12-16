"""Pinned oracle inputs. No native observer, PE execution or environment probes."""
import ast
import json
import re
import struct
from zipfile import ZipFile

from obligations import anchor, assigned, functions, static_contract, fixture_bytes, logical, result
from origins import DIFF, INT, MIB, check, encode, imports, sha

REF = DIFF + "reference/"
OWNER = "parent:" + REF
BINARY = "independent/inputs/"
INTEGER = ("imul_immediate", "memory_and32mi", "memory_cmp32mr", "memory_cmp32mi",
           "memory_cmp64mi32", "memory_or32rm", "workspace_checked")


def packages(w, root, lane, selectors):
    with imports(root, REF):
        import crt_abort
        import entry_lifecycle
        packages = {"executable": "executable-inputs.txt", "entry-lifecycle": "entry_lifecycle.py"}
        if selectors["legacy"]:
            packages.update(termination="termination/inputs.txt", abort="crt_abort.py")
        if selectors["query"]:
            packages["query"] = "virtual-query-inputs.txt"
        for group, path in packages.items():
            if group == "abort":
                names = [f"crt-abort-{v}.exe" for v in crt_abort.VARIANTS]
            elif group == "entry-lifecycle":
                names = entry_lifecycle.input_names(entry_lifecycle.load_manifest())
            else:
                names = (root / REF / path).read_text().splitlines()
            check(len(names) == len(set(names)) and names, path)
            prefix = "packages/" + group + "/"
            files = [w.file(prefix + name, fixture_bytes("pe", w.subject, "dev", name)) for name in names]
            sums = "".join(f"{entry['sha256']}  {name}\n" for entry, name in zip(files, names, strict=True))
            files.append(w.file(prefix + "SHA256SUMS", sums.encode()))
            w.add(lane, "package", group, OWNER + path, files=files, inputs={"members": names},
                  want=logical(dict(sha256=sha(sums.encode()), research_only=group == "entry-lifecycle")))


def capture(w, root, lane, host, legacy, query):
    """These are independent reference bytes, never a reason to expect a test."""
    with imports(root, REF):
        import crt_abort
        import virtual_query as vq
        if legacy and host == "windows":
            path = DIFF + "fixtures/startup/termination/windows-raw.zip"
            with ZipFile(root / path) as archive:
                check(archive.getinfo("results.json").file_size < MIB, path)
                baseline = json.loads(archive.read("results.json"))
            names = (root / REF / "termination/inputs.txt").read_text().splitlines()
            labels = [name.removesuffix(".exe") + "-" + mode for name in names
                      for mode in (["captured", "clear"] if "startup" in name else ["captured"])]
            check(len(labels) == 21 and set(names) == baseline["pe_sha256"].keys() and
                  set(labels) == baseline["observations"].keys(), "termination observations")
            for label in labels:
                w.add(lane, "termination", label, OWNER + "termination/inputs.txt", reviewed=True,
                      reference="parent:" + path, want=logical(baseline["observations"][label]))
        if legacy and host == "windows" or host == "wine" and not query:
            expected = crt_abort.reference(host)["cases"]
            labels = [v + "-" + mode for v in crt_abort.VARIANTS for mode in crt_abort.modes(v)]
            check(len(labels) == 13 and set(labels) == expected.keys(), "abort inventory")
            for label in labels:
                w.add(lane, "abort", label, OWNER + "crt_abort.py", reviewed=True,
                      reference=OWNER + f"crt-abort-{host}.json", want=logical(expected[label]))
        if not query:
            return
        source = f"virtual-query-{host}.json"
        evidence = json.loads((root / REF / source).read_bytes())
        names = (root / REF / "virtual-query-inputs.txt").read_text().splitlines()
        manifest = "".join(f"{evidence['inputs'][name]}  {name}\n" for name in names)
        check(set(names) == evidence["inputs"].keys() and sha(manifest.encode()) == evidence["manifest"], source)
        children = {}
        for image, args, markers in vq.cases():
            key = " ".join([image, *args])
            child = evidence["cases"][key]
            check(child["status"] == 42 and not child["stderr"] and key not in children, key)
            decoded = vq.decode(bytes.fromhex(child["stdout"]), markers)
            children[key] = len(decoded)
            w.add(lane, "virtual-query", key, OWNER + "virtual_query.py", inputs=dict(markers=markers),
                  reference=OWNER + source, want=logical(dict(raw=child, records=decoded)), reviewed=True)
        check(children.keys() == evidence["cases"].keys() and len(children) == 40 and sum(children.values()) == 89,
              "VirtualQuery reference")
        w.tallies[lane + "/query"] = dict(cases=len(children), rows=sum(children.values()))


def streams(w, root, lane, host):
    with imports(root, REF):
        import crt_puts
        import crt_streams
        import crt_vfprintf
        import execution_retirement
        source = OWNER + "crt_streams.py"
        ref = OWNER + f"crt-stream-{host}.json"
        cases = crt_streams.evidence(host)["cases"]
        labels = [(mode, f"{i:02}") for mode in ("pipe", "file") for i in range(48)]
        labels += [("merged" if tail else "pipe", f"crt-stream-{name}.exe" + tail)
                   for name in ("return", "exit", "state", "sections") for tail in ("", "-merged")]
        if host == "windows":
            labels += [(mode, f"{mode}-{i}") for mode in ("missing", "broken", "short", "prefix")
                       for i in ([16] if mode == "prefix" else [0, 16])]
        check({k for _, k in labels} == cases.keys(), host + " streams")
        for mode, label in labels:
            w.add(lane, "stream-reference", label, source, variant=mode, want=logical(cases[label]),
                  reference=ref, reviewed=True)
        if host == "windows":
            w.add(lane, "invalid-file", "crt-stream-invalid.exe", source, want=logical(dict(
                status=0xc0000005, stdout="", stderr="")))
            for mode in ("missing", "broken", "short", "prefix"):
                w.add(lane, "block-records", "16", source, variant=mode, reference=ref, want=logical(dict(
                    status=42, output="" if mode == "short" else cases[mode + "-16"]["output"],
                    records=crt_streams.block_records(cases, mode).hex())))
        w.add(lane, "block", "crt-stream-block.exe", source, reference=ref,
              want=logical(dict(direct_transfer="checked")))
        for group, owner in (("puts", crt_puts), ("vfprintf", crt_vfprintf)):
            ref = f"crt-{group}.json"
            expected = json.loads((root / REF / ref).read_bytes())[host]
            observed = set()
            for variant in owner.VARIANTS:
                if group == "puts":
                    modes = sorted(owner.expected_modes(host)[variant])
                else:
                    modes = ["pipe", "file", *(owner.failure_modes(variant) if host == "windows" else [])]
                for mode in modes:
                    key = variant if mode in ("pipe", "file") else variant + "-" + mode
                    observed.add(key)
                    w.add(lane, group if group != "puts" else "puts-baseline", variant, OWNER + "crt_" + group + ".py", variant=mode, reviewed=True,
                          reference=OWNER + ref, want=logical(expected[key]))
            check(observed == expected.keys(), ref)
        for name in execution_retirement.ROOTS:
            w.add(lane, "retirement-reference", name, OWNER + "execution_retirement.py",
                  inputs={"image": execution_retirement.FILES[name]},
                  want=logical(dict(marker=execution_retirement.MARKER.hex(), size=execution_retirement.RECORD.size,
                                    effects="independent", lifecycle="complete")))


def lifecycle(binary, args, code, raw, owner):
    return dict(schema=owner.SCHEMA, platform="win32", ownership=dict(mechanism="job-object", limitation=None),
                command=["C:/fixtures/" + binary, *args], outcome="completed", phase="completed",
                process_terminated=True, guest_status=code, errors=[], failure_kinds=[], timeout_seconds=20,
                termination=dict(deadline_expired=False, ended_by="guest-before-deadline"),
                cleanup=dict(required=False, status="not-required", membership=dict(pids=[], complete=True, error=None)),
                redirection=dict(stdout="pipe", stderr="pipe"),
                streams={k: dict(owner.digest(v), error=None, eof_seconds=1) for k, v in raw.items()})


def integer(w, root, lane, refs):
    """Use the Windows owner to check the lifecycle and raw streams again in replay."""
    with imports(root, REF):
        import imul
        import workspace_reference
        check(tuple(imul.MEMORY_FIXTURES) == INTEGER[1:-1], "memory references")
        files = []
        for config in ("debug", "release"):
            prefix = BINARY + config + "/"
            members = []
            for name in INTEGER:
                path = name + ".exe"
                pe = fixture_bytes(w.subject, config, path)
                item = w.file(prefix + path, pe)
                members.append(f"{item['sha256']}  {path}\n")
                files.append(item)
            files.append(w.file(prefix + "SHA256SUMS", "".join(members).encode()))
            files.append(w.file(prefix + "build.json", encode({"config": config, "synthetic": True})))
        shared = w.add(lane, "reference-inputs", "integer", OWNER + "imul.py", files=files)
        for fixture in INTEGER:
            sources = imul.SOURCES
            if fixture == "workspace_checked":
                spec = workspace_reference.OPTIONS
                path, schema, sources = spec["manifest_path"], spec["schema"], spec["sources"]
            else:
                path, schema = imul.fixture_spec(fixture)
            manifest = imul.read(path)
            name, binary = manifest["id"], manifest["binary"]
            prefix = "independent/" + fixture + "/"
            receipt = dict(schema=schema, revision=w.lanes[lane]["revision"], run_id=w.lanes[lane]["run"],
                           host=dict(system="Windows", machine="AMD64", version="simulated"),
                           sources={p: imul.sha(root / p) for p in sources}, manifest_sha256=imul.sha(path),
                           args=manifest["args"], configurations={}, fixture_artifact_id="synthetic-1")
            for config in ("debug", "release"):
                expected = manifest["expected"]
                raw = {k: expected[k].encode() for k in ("stdout", "stderr")}
                inputs = {k: sha(w.artifacts[BINARY + config + "/" + k]) for k in (binary, "SHA256SUMS", "build.json")}
                life = lifecycle(binary, manifest["args"], expected["exit_code"], raw, imul.lifecycle)
                receipt["configurations"][config] = dict(inputs=inputs, lifecycle=life, exit_code=expected["exit_code"])
                w.add(lane, "native-reference", name, OWNER + "imul.py", parent=shared, variant=config,
                      argv=life["command"], cwd="C:/fixtures/" + config, seconds=20, after=[refs[config][name]],
                      inputs=inputs, reference="parent:" + str(path.relative_to(root)), reviewed=True,
                      files=[w.file(prefix + config + "." + k, v) for k, v in raw.items()],
                      want=result(expected["exit_code"], raw["stdout"], raw["stderr"],
                                  effects={"lifecycle": life}))
            w.add(lane, "reference-receipt", fixture, OWNER + "imul.py", parent=shared,
                  files=[w.file(prefix + "receipt.json", encode(receipt) + b"\n")])


def standalone(w, root, lane, host):
    path = INT + "test_executable.py"
    script = "parent:" + path
    modes = assigned(ast.walk(ast.parse((root / path).read_bytes())), "suites")
    classes = {key.value: ast.literal_eval(value) for key, value in zip(modes.keys, modes.values, strict=True)
               if key is not None}
    if host == "windows":
        control = "tools/verify-windows-references.sh"
        commands = (root / control).read_text()
        groups = re.findall(r"^integration (windows-\S+) ", commands, re.M)
        check(len(groups) == 10, "Windows groups")
        for name in re.findall(r"^passed (\w+)$", commands, re.M):
            w.add(lane, "windows-stage", name, "parent:" + control, want=logical(dict(
                passed=True, stdin_empty=True if name == "crt_streams" else None)))
        source = REF + "test_lifecycle.py"
        tests = sorted(node.name for node in ast.parse((root / source).read_bytes()).body
                       if isinstance(node, ast.ClassDef) and any(ast.unparse(base) == "unittest.TestCase"
                                                                 for base in node.bases))
        for label, node in functions(root / source, tests):
            excluded = label.startswith("CleanupPostconditions.")
            w.add(lane, "lifecycle-check", label, anchor("parent:" + source, node), inputs=static_contract(node),
                  branch="POSIX-only" if excluded else "windows",
                  want=logical(outcome="not-started" if excluded else "observed"))
    else:
        groups = ["reference"]
    for group in groups:
        for label, node in functions(root / path, classes[group]):
            w.add(lane, "reference-method", label, anchor(script, node), inputs=static_contract(node),
                  variant=group, want=logical(dict(unittest="passed")))
    with imports(root, REF):
        import provider_pair
        import virtual_protect as vp
        table = json.loads((root / REF / "virtual-protect.json").read_text())[host]
        check(len(table) == 45, "protection observers")
        for i, fields in enumerate(table):
            raw = struct.pack("<7I", *fields)
            vp.check_observation(host, i, 42, raw, b"")
            w.add(lane, "protection-reference", str(i), OWNER + "virtual_protect.py",
                  reference=OWNER + "virtual-protect.json", want=result(42, raw), reviewed=True)
        w.add(lane, "protection-errors", host, OWNER + "virtual_protect.py",
              reference=OWNER + "virtual-protect.json", want=result(42, vp.error_records(host)), reviewed=True)
        for name, (provider, kind) in provider_pair.CASES.items():
            for arm in ("plain", "loader"):
                w.add(lane, "provider-reference", name, OWNER + "provider_pair.py", variant=arm,
                      inputs={"provider": provider, "kind": kind},
                      want=logical(dict(records=True, requirements="satisfied")))
