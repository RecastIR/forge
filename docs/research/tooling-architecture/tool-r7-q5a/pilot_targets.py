"""Project the independent pilot's two target arms from the pinned v3 stages."""
from origins import PINS, encode, sha
from obligations import logical
from pilot_cases import FORGE, INJECTION, INPUT, LLVM, OWNER, PYTHON, Run, binding, tool


def prerequisites(run, output, policy):
    work = run.work
    revision = PINS[work.subject]
    distribution = policy.INDEPENDENT_LLVM_DISTRIBUTION
    binary = work.artifacts["dev/products/forge"]
    compiler = "Controlled compiler\nTarget: arm64-apple-darwin"
    sdk = "15.0"
    producer = dict(revision=revision, role="dev", run_id="1-1-"+revision, synthetic=True,
                    llvm_version=policy.LLVM_VERSION, llvm=policy.LLVM_ARCHIVE_SHA256,
                    host=dict(system="Darwin", architecture="arm64", os=sdk, sdk=sdk, compiler=compiler),
                    products=dict(forge=dict(arch="arm64", minos=sdk, sdk=sdk, sha256=sha(binary))),
                    build_tools=dict(unicorn=policy.UNICORN_VERSION))
    raw = encode(producer)+b"\n"
    metadata = "/build/dev/producer.json"
    steps = []

    def add(name, operation="identity", **values):
        item = dict(name=name, operation=operation, status="completed", elapsed_seconds=0.01, **values)
        steps.append(item)
        if operation != "command":
            work.add(run.lane, "pilot-prerequisite", name, OWNER, parent=run.root, want=logical(item))

    def read(name, path, data, **kwargs):
        add(name, "read_bytes", path=path, size_bytes=len(data), sha256=sha(data), **kwargs)

    def command(name, argv, **kwargs):
        run.command(name, argv, **kwargs)
        add(name, "command", command=name)

    read("producer-read", metadata, raw, content_hex=raw.hex())
    add("producer-parse", "parse_json")
    add("producer-identity")
    read("forge-read", FORGE, binary)
    add("forge-identity")
    tools = {}
    for name in ("opt", "llc"):
        path = LLVM+"/"+name
        data = tool(work, name)
        tools[name] = sha(data)
        read(name+"-read", path, data)
        command("target-"+name+"-version", [path, "--version"], text="LLVM version "+policy.LLVM_VERSION+"\n")
        add(name+"-identity")
    command("host-cxx-version", ["xcrun", "clang++", "--version"], text=compiler)
    add("host-cxx-identity")
    command("host-sdk-version", ["xcrun", "--sdk", "macosx", "--show-sdk-version"], text=sdk)
    add("host-sdk-identity")
    command("compile-target-harness", ["xcrun", "clang++", "-std=c++20", "-O2", "-c",
                                       "/source/tests/support/native_harness.cpp", "-o", output+"/harness.o"],
            product="harness.o")
    setup = dict(status="completed", stage="compile-target-harness", steps=steps, forge_path=FORGE,
                 producer_path=metadata, llvm_bin=LLVM, expected_revision=revision,
                 expected_role="dev", llvm_distribution=distribution)
    return dict(target_setup=setup, forge_path=FORGE, forge_sha256=sha(binary), forge_producer=producer,
                forge_producer_sha256=sha(raw), tool_sha256=tools, llvm_distribution=distribution)


def variant(run, case, output, backend, passes):
    name = case["name"]
    prefix = backend+"/"+name+"/"
    ir = name+"."+backend+".ll"
    exe = name+backend
    obj = exe+".o"
    target = output+"/"+exe
    step = "verify" if backend == "forge-baseline" else "optimize"
    run.command(prefix+step, [LLVM+"/opt", "-S", "-passes="+passes, output+"/"+name+".ll",
                              "-o", output+"/"+ir], product=ir)
    label = prefix+"codegen"
    if run.arm == "control" and label == INJECTION:
        run.command(label, [PYTHON, "-c", "raise SystemExit(97)"], fail=True)
        for skipped in ("link", "execute"):
            run.work.add(run.lane, "pilot-refusal", prefix+skipped, OWNER, parent=run.root,
                         branch="prior-codegen-failure", want=logical(dict(failed=label), outcome="not-started"))
        run.observe(backend, case, failure=True)
        return
    run.command(label, [LLVM+"/llc", "-O=2", "-filetype=obj", output+"/"+ir, "-o", target+".o"], product=obj)
    run.command(prefix+"link", ["xcrun", "clang++", output+"/harness.o", target+".o", "-o", target], product=exe)
    observed = run.command(prefix+"execute", [target], case=case)
    run.observe(backend, case, observed)


def target(work, pilot, inputs, policy, arm):
    prior = work.last["pilot/inputs" if arm == "ordinary" else "pilot/ordinary"]
    run = Run(work, arm, [prior], inputs)
    output = "/pilot/"+arm
    for case in pilot.catalog():
        run.observe("unicorn", case)
    setup = prerequisites(run, output, policy)
    passes = {"forge-baseline": "verify", "forge-o2": "verify,default<O2>,verify"}
    for case in pilot.catalog():
        name = case["name"]
        rva = inputs["images"]["exe"]["code"][name]["rva"]
        run.command("lift/"+name, [FORGE, "lift", INPUT+"/pilot.exe", "--rva", hex(rva),
                                   "--signature", "i64(i64,i64)", "--output", output+"/"+name+".ll"],
                    product=name+".ll")
        for backend, flags in passes.items():
            variant(run, case, output, backend, flags)

    reference = dict(backend="unicorn-and-independent-formulas", version=policy.UNICORN_VERSION,
                     unicorn_core_version=policy.UNICORN_CORE_VERSION, unicorn_cpu_model_policy=policy.UNICORN_MODEL_POLICY)
    return run.close(dict(binding(pilot, work), **setup, mode="darwin", source_root="/source",
                          input_directory=INPUT, output_directory=output, python_executable=PYTHON, llvm_bin=LLVM,
                          host=dict(system="Darwin", machine="arm64"), reference_identity=reference,
                          configuration={k: "opt -passes="+v+"; llc -O=2; harness -O2" for k, v in passes.items()}))
