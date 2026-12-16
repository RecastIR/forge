"""Controlled CPU.3c workloads. No platform query, producer invocation or command execution."""
import json
from pathlib import PureWindowsPath

from obligations import fixture_bytes, logical, result
from origins import HERE, PILOT, PINS, check, encode, sha

OWNER = "parent:"+PILOT+"pilot.py"
INPUT = "/pilot/inputs"
FORGE = "/build/dev/forge"
LLVM = "/llvm/bin"
PYTHON = "/bin/python3.12"
WINDOWS = "native-windows-x64"
INJECTION = "forge-baseline/cpuq_alias8/codegen"


def tool(work, name):
    return fixture_bytes("simulated-tool", work.subject, LLVM+"/"+name)


def prepared_bytes(value):
    # The v3 readers bind the original LF representation, including member order.
    return (json.dumps(value, indent=2)+"\n").encode()


def binding(pilot, work):
    source = json.loads((HERE/"pilot-sources.json").read_bytes())
    objects = source["objects"][work.subject]
    return dict(source_revision=PINS[work.subject], source_files=source["sources"],
                producer_sha256=sha(encode(source["sources"])), committed_source=True, dirty_source_files=[],
                production_source_objects={key: objects[key] for key in pilot.SOURCE_SCOPE})


class Run:
    """One producer's own command, observation and publication obligations."""
    def __init__(self, work, arm, prior, prepared=None):
        self.work = work
        job = "windows-integer-reference" if arm == "windows" else "macos-dev"
        self.lane = work.lane("pilot", arm, producer=job)
        self.arm = arm
        self.input_digest = sha(prepared_bytes(prepared)) if prepared else None
        self.root = work.add(self.lane, "pilot-stage", arm, OWNER, after=prior,
                             inputs=dict(prepared=self.input_digest, control=arm == "control"))
        self.commands = []
        self.outputs = {}
        self.sizes = 0
        self.runs = {}

    def file(self, name, data):
        check(name not in self.outputs, name)
        self.outputs[name] = sha(data)
        self.sizes += len(data)
        return self.work.file(self.lane+"/"+name, data)

    def command(self, name, argv, *, product=None, data=None, text="", case=None, fail=False):
        entry = dict(label=name, argv=list(map(str, argv)), stdin=None, status="completed",
                     exit_code=0, stdout=text, stderr="", elapsed_seconds=0.01)
        if case:
            import pilot
            entry.update(stdin=pilot.stdin_for(case), stdout=pilot.raw_expected(case))
        if fail:
            check(name == INJECTION and self.arm == "control", name)
            entry.update(status="failed", exit_code=97, testing_control="deliberate-target-stage-failure")
        self.commands.append(entry)

        files = []
        if product:
            if data is None:
                data = fixture_bytes("pilot-product", self.work.subject, self.arm, name)
            files.append(self.file(product, data))
        request = dict(stdin=entry["stdin"], prepared=self.input_digest, sequence=len(self.commands))
        self.work.add(self.lane, "pilot-command", name, OWNER, parent=self.root, argv=entry["argv"],
                      cwd="C:/source" if self.arm == "windows" else "/source", inputs=request, seconds=45,
                      branch="injected-failure" if fail else "required", files=files,
                      want=result(entry["exit_code"], entry["stdout"].encode(), entry["stderr"].encode()))
        return entry

    def observe(self, backend, case, command=None, *, failure=False):
        name = case["name"]
        item = dict(case_sha256=sha(encode(case)), status="completed")
        if failure:
            item.update(status="failed", stage="codegen", failure=INJECTION+": failed: ")
        elif backend == "unicorn":
            import pilot
            item.update(observations=len(case["inputs"]), exit_code=0, stdout=pilot.raw_expected(case),
                        stderr="", instruction_limit=100, boundary_checks="RIP=sentinel, RSP=initial+8 on every input")
        else:
            item.update(observations=len(case["inputs"]))
            item.update({field: command[field] for field in ("exit_code", "stdout", "stderr", "elapsed_seconds")})
        self.runs.setdefault(backend, {})[name] = item
        self.work.add(self.lane, "pilot-observation", name, OWNER, parent=self.root,
                      variant=backend, reference=OWNER, want=logical(item), inputs=dict(prepared=self.input_digest))

    def close(self, facts):
        status = "failed" if self.arm == "control" else "completed"
        doc = dict(facts, schema="forge.cpu3a-pilot.v3", status=status, commands=self.commands, runs=self.runs,
                   input_sha256=self.input_digest, artifact_sha256=self.outputs,
                   artifact_bytes_before_receipt=self.sizes, elapsed_seconds=10, execution_limit_seconds=45,
                   testing_control=INJECTION if self.arm == "control" else None)
        data = encode(doc)+b"\n"
        self.work.add(self.lane, "pilot-receipt", self.arm, OWNER, parent=self.root,
                      files=[self.work.file(self.lane+"/receipt.json", data)],
                      want=logical(dict(status=status, exit=1 if self.arm == "control" else 0)))
        return dict(commands=len(self.commands), files=len(self.outputs), receipt=sha(data),
                    observations={k: sum(item.get("observations", 0) for item in v.values()) for k, v in self.runs.items()})


def prepare(work, folder, pilot, policy):
    stage = Run(work, "inputs", [work.last["dev/ctest"]])
    cases = pilot.catalog()
    source = b".set COFF, 1\n" + (folder/"parent"/PILOT/"pilot.s").read_bytes()
    version = "LLVM version "+policy.LLVM_VERSION
    mc = LLVM+"/llvm-mc"
    obj = INPUT+"/pilot.obj"
    stage.command("llvm-version", [mc, "--version"], text=version)
    stage.command("lld-link-version", [LLVM+"/lld-link", "--version"], text="LLD "+policy.LLVM_VERSION+"\n")
    header = stage.file("coff.s", source)
    work.add(stage.lane, "pilot-source", "coff.s", OWNER, parent=stage.root, files=[header])
    stage.command("assemble-pe", [mc, "-triple=x86_64-pc-windows-msvc", "-filetype=obj", INPUT+"/coff.s",
                                  "-o", obj], product="pilot.obj")
    views = json.loads((HERE/"pilot-inputs.json").read_bytes())
    images = {}
    common = [LLVM+"/lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0",
              *["/export:"+name for name in pilot.FUNCTIONS]]
    for kind, label, flags in (("exe", "link-forge-exe", ["/entry:cpuq_add8", "/subsystem:console"]),
                               ("dll", "link-reference-dll", ["/dll", "/noentry"])):
        name = "pilot."+kind
        raw = bytes.fromhex(views[kind])
        stage.command(label, [*common, *flags, "/out:"+INPUT+"/"+name, obj], product=name, data=raw)
        images[kind] = pilot.independent_image(raw, kind)
    inputs = dict(binding(pilot, work), schema="forge.cpu3a-input.v3", status="prepared",
                  profile=pilot.INDEPENDENT_PROFILE, catalog=cases, catalog_sha256=sha(encode(cases)),
                  llvm_version=version, llvm_distribution=policy.INDEPENDENT_LLVM_DISTRIBUTION,
                  tool_sha256={key: sha(tool(work, key)) for key in ("llvm-mc", "lld-link")},
                  commands=stage.commands, artifact_sha256=stage.outputs, images=images)
    raw = prepared_bytes(inputs)
    receipt = dict(binding(pilot, work), schema="forge.cpu3a-pilot.v3", status="prepared", mode="prepare",
                   commands=stage.commands, input_sha256=sha(raw), runs={}, testing_control=None,
                   llvm_distribution=inputs["llvm_distribution"], tool_sha256=inputs["tool_sha256"],
                   tool_paths={key: LLVM+"/"+key for key in inputs["tool_sha256"]},
                   artifact_sha256={**stage.outputs, "input.json": sha(raw)},
                   artifact_bytes_before_receipt=stage.sizes+len(raw), execution_limit_seconds=45,
                   host=dict(system="Darwin", machine="arm64"), source_root="/source", output_directory=INPUT,
                   input_directory=None, python_executable=PYTHON, llvm_bin=LLVM, elapsed_seconds=1)
    work.add(stage.lane, "pilot-prepared", "input.json", OWNER, parent=stage.root,
             files=[work.file("pilot/inputs/input.json", raw), work.file("pilot/inputs/receipt.json", encode(receipt)+b"\n")])
    return inputs


def windows(work, pilot, inputs):
    job = "workflow/windows-integer-reference#0"
    run = Run(work, "windows", [job, work.last["pilot/inputs"]], inputs)
    root = PureWindowsPath("C:/source")
    directory = PureWindowsPath("C:/pilot/inputs")
    python = "C:\\python\\python.exe"
    for case in pilot.catalog():
        name = case["name"]
        entry = run.command(WINDOWS+"/"+name+"/execute",
                            [python, "-B", root/PILOT/"pilot.py", "windows-worker", directory/"pilot.dll", name],
                            case=case)
        run.observe(WINDOWS, case, entry)
    return run.close(dict(binding(pilot, work), mode="windows-reference", source_root=str(root),
                          input_directory=str(directory), output_directory="C:\\pilot\\windows", python_executable=python,
                          host=dict(system="Windows", machine="AMD64", release="2022Server", version="10.0.20348"),
                          reference_identity=dict(backend=WINDOWS, version=["2022Server", "10.0.20348", "", "synthetic"])))
