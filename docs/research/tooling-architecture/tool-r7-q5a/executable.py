"""Bind the frozen executable command sites, lifetimes, consumers and effects."""
from pathlib import PurePosixPath as Path

import effects
from obligations import logical, result, fixture_bytes
from origins import DIFF, INT, check, encode
import outcomes
import programs


class Executable(programs.Plan):
    def __init__(self, w, folder, lane, env):
        super().__init__(w, folder, lane, env)
        self.refs = effects.References(folder)
        self.cache = {}
        self.fixture, = self.request["inputs"]["fixture"]
        self.build = Path(self.tools["FORGE"]).parent

    def project(self, method, node, source):
        self.products = {}
        self.expected = {}
        for event in self.events(node, method, source):
            self.event_row = event
            self.action(event)

    def add(self, kind, argv=(), *, want=None, product=None, seconds=30, name=None, data=None,
            owner=None, inputs=None, reference="", variant="", env=None, cwd=None, branch="always"):
        e = self.event_row
        need = {"line": e.line, "expression": e.expression, **(inputs or {})}
        consumed = {str(x): self.products[x] for x in argv if x in self.products}
        if consumed:
            need["consumed"] = consumed
        for arg in argv:
            if isinstance(arg, Path) and arg.parent == self.tools["FIXTURES"]:
                need.update(fixture=self.fixture, image=arg.name)
        files = []
        if product:
            index = self.w.positions[self.lane]
            path = f"{self.lane}/retained/{index}/{product.name}"
            need.update(product=str(product))
            if data is None:
                data = fixture_bytes(kind, self.lane, index, list(map(str, argv)), need)
            files.append(self.w.file(path, data))
        rid = self.w.add(self.lane, kind, name or f"{self.node.name}:{e.line}",
                         owner or effects.EXE + ":" + str(e.line), parent=e.parent, argv=argv,
                         cwd=cwd or self.request["cwd"], env=env, seconds=seconds, inputs=need, want=want,
                         files=files, reference=reference, variant=variant, branch=branch)
        if product:
            self.products[product] = rid
        return rid

    def action(self, e):
        fn, v, argv = e.action, e.values, e.argv
        if fn == "bounded_fixture":
            image = argv[2]
            if image in self.cache:
                self.add("metadata-consumer", inputs=dict(image=str(image), producer=self.cache[image]),
                         branch="same-shared-input", want=logical(dict(reused=True), outcome="not-started"))
            else:
                rid = self.add("inspect", argv, owner="parent:" + INT + "native_inputs.py:16-30",
                               want=result(out=encode(dict(modules=[{"image_base_va": "0x140000000"}]))))
                if image.parent == self.tools["FIXTURES"]:
                    self.cache[image] = rid
            return
        if fn == "stricmp_fixture.assemble":
            self.assemble()
            return
        if fn.startswith("diff."):
            self.diagnostic(e)
            return
        if fn == "stricmp-variant":
            ir = self.directory / "baseline.ll"
            if v["source"] == ir:
                data = fixture_bytes("stricmp IR", v["base"])
                self.add("emit", [v["CONTRACT"], "--guest-base", hex(v["base"]), v["pe"]], product=ir,
                         want=result(out=data), data=data)
                other = self.directory / "baseline.o2.ll"
                self.add("opt", [v["OPT"], "-S", "-passes=verify,default<O2>,verify", ir, "-o", other],
                         product=other)
            self.link(v["source"], v["binary"])
            return
        if fn == "self.link_import_ir":
            self.link(v["mutated"], v["self"].output)
            return
        if fn == "shutil.copyfile" or fn.endswith(".replace"):
            source, dest = argv
            previous = self.products.get(source, self.fixture)
            self.add("move" if fn.endswith(".replace") else "copy", product=dest,
                     inputs=dict(original=str(source), producer=previous))
            return
        if fn.endswith((".write_bytes", ".write_text")):
            path, = argv
            kind = {".ll": "modified-ir", ".exe": "modified-image"}.get(path.suffix, "created-file")
            self.add(kind, product=path, inputs=dict(method=self.source, fixture=self.fixture,
                                                     original=self.products.get(path)))
            return

        if fn in ("self.program", "self.abort_output", "self.run_output_pipe", "subprocess.run") or (
                fn == "run" and str(argv[0]).startswith("/job/")):
            self.child(e)
            return
        if e.line == 4964:
            self.add("startup-failure", argv, want=result(125, err=v["expected"].encode()),
                     env=dict(FORGE_TEST_ARTIFACT=v["mode"]))
            return
        if ("success=False" in e.expression or e.line in (3583, 4205, 4442, 5054, 5073, 5082)
                or e.line == 3565 and v["low"] == 47):
            path = v["self"].output
            self.add("compile-refusal", argv, inputs=dict(prior=self.products.get(path)), want=outcomes.refusal(e))
            return
        check(fn in ("self.compile", "run"), fn)
        product = None
        out, err = b"", b""
        if "--output" in argv:
            product = argv[argv.index("--output")+1]
            if "--diagnostics-format" in argv:
                err = encode(dict(code="EXECUTABLE_READY", context=dict(architecture="AMD64",
                             recovery_complete=True, unresolved_calls=[]), simulated=True))
        elif "--object" in argv:
            product = argv[argv.index("--object")+1]
        elif "-o" in argv:
            product = argv[argv.index("-o")+1]
        elif v["self"].output in argv and argv[0] == v["CONTRACT"]:
            product = v["self"].output
        elif argv[0] == v["CONTRACT"]:
            out = fixture_bytes("executable IR", e.line)
        elif argv[0] == v["READOBJ"]:
            kind = "Relocatable" if e.line == 5037 else "Executable"
            out = f"Format: Mach-O arm64\nFileType: {kind}\n".encode()
        elif argv[0] == "/usr/bin/otool":
            out = b"translated:\n/usr/lib/libSystem.B.dylib\n"
        elif e.line == 5050:
            product = v["incompatible"]
        elif e.line == 3645:
            out = encode(dict(modules=[dict(image_base_va="0x140000000")]))
        else:
            raise ValueError((e.line, argv))
        self.add("build" if product else "tool", argv, product=product,
                 want=result(out=out, err=err, effects=dict(published=product is not None)))

    def child(self, e):
        want = outcomes.program(e, self.node, self.refs)
        v, line = e.values, e.line
        program = e.argv[0]
        check(program in self.products, (self.node.name, line, str(program)))
        kind = {3200: "merged", 3467: "pipe", 4955: "isolation"}.get(line, "program")
        stdin = "null" if e.action.startswith("self.") else {4102: "7373", 5149: "73"}.get(line, "inherited")
        inputs = dict(executable=self.products[program], stdin=stdin, stream_role=want["routing"])
        cwd = env = None
        if line == 5004:
            cwd = str(program.parent)
            env = dict(PATH="", ASAN_SYMBOLIZER_PATH="/usr/bin/atos", UBSAN_SYMBOLIZER_PATH="/usr/bin/atos")
        reference = effects.EXE + ":" + str(line)
        if line in (3196, 3200, 3458, 3467):
            reference = effects.REF + "crt-stream-windows.json"
        elif line == 3281:
            reference = effects.REF + "crt-abort-windows.json"
        elif line in (3310, 3317, 3332, 3336):
            reference = effects.REF + "crt-vfprintf.json"
        elif line in (3391, 3394, 3424, 3428, 3431):
            reference = effects.REF + "crt-puts.json"
        elif line == 3531:
            reference = effects.REF + "virtual-query-windows.json"
        elif line in (4366, 4497):
            reference = "parent:" + DIFF + "fixtures/startup/termination/windows-raw.zip"
            inputs.update(pe=self.refs.startup["pe_sha256"][v["name"]])
        if kind == "pipe":
            inputs.update(named=v["named"], mode=v["name"], room=v["room"])
        self.add(kind, e.argv, want=want, inputs=inputs, seconds=30 if e.action == "run" else 10,
                 reference=reference, cwd=cwd, env=env, name=v["name"] if kind == "pipe" else None,
                 variant=str(v["base"]) if line in (3196, 3200) else "")

    def assemble(self):
        tools = Path(self.tools["READOBJ"]).parent
        libraries = []
        for dll in ("KERNEL32", "msvcrt"):
            library = self.directory / (dll + ".lib")
            libraries.append(library)
            self.add("library", [tools / "llvm-dlltool", "-m", "i386:x86-64", "-d", library.with_suffix(".def"),
                                 "-l", library], product=library)
        obj = self.directory / "entry.obj"
        pe = self.directory / "stricmp.exe"
        self.add("assemble", [tools / "llvm-mc", "-triple=x86_64-pc-windows-msvc", "-filetype=obj",
                              "/source/tests/fixtures/executable-stricmp.s", "-o", obj], product=obj)
        self.add("link-pe", [tools / "lld-link", "/threads:1", "/nodefaultlib", "/timestamp:0", "/entry:entry",
                             "/subsystem:console", "/export:direct_site", "/export:register_site", "/out:" + str(pe),
                             obj, *libraries], product=pe)

    def link(self, source, program):
        startup, runtime, sdk, *flags = self.tools["LINK"]
        obj = source.with_suffix(".o")
        self.add("object", [self.tools["LLC"], "-filetype=obj", source, "-o", obj], product=obj)
        self.add("link", ["/usr/bin/xcrun", "--sdk", sdk, "clang++", "-arch", "arm64", *flags, obj,
                          startup, runtime, "-o", program], product=program)

    def diagnostic(self, event):
        """Local CALL, incoming CALL and forwarding proof have different short circuits."""
        line, v = event.line, event.values
        forge, pe = self.tools["FORGE"], v["pe"]
        case = v["case"]
        if line == 2923:
            for name, options in (("inspect", []), ("analyze", ["--functions"])):
                self.add("popen", [forge, name, pe, *options, "--format", "json"], seconds=180,
                         product=self.directory / (name+".json"), inputs=dict(symbol="outer"))
            return
        if line == 2925:
            self.add("popen", [forge, "lift", pe, "--rva", "0x1000", "--signature", "i64(i64,i64)",
                               "--output", self.directory/"generated/lifted.ll", "--diagnostics-format", "json",
                               "--checked-memory"], seconds=180, want=result(1, err=encode(dict(
                                   code=v["code"], stage="lifting")), effects=dict(published=False)))

        def decode(*, validate=False, failure=False, nested=False):
            first, last = (0x1100, 0x1180) if nested else (0x1000, 0x1100)
            self.add("llvm-directory", ["cmake", "--log-level=ERROR", "-P", "/source/cmake/llvm.cmake"],
                     want=result(out=b"/llvm/bin\n"))
            self.add("decode", ["/llvm/bin/llvm-objdump", "-d", "--disassemble-zeroes", "--x86-asm-syntax=intel",
                                f"--start-address={0x140000000+first}", f"--stop-address={0x140000000+last}", pe],
                     inputs=dict(first=first, last=last, extra_chunks="PE-dependent"))
            if validate:
                self.add("caller", [self.build/"tests/recovery_contract", "--check-dispatch-spans", pe,
                                    hex(first), hex(last)], want=result(1, err=b"unstable caller dispatch")
                         if failure else result())

        if line in (2948, 2957, 2960, 2965):
            decode(validate=line in (2948, 2965), failure=line == 2965)
        else:
            check(line in (2925, 2942), line)
            changes = v["changes"] if line == 2942 else {}
            wrong_site = "call_site_rva" in changes
            if case in ("nested", "callback"):
                decode(validate=not wrong_site)
            # Missing load fails field validation. Moving a nested load to the
            # outer site fails ownership before the second decode.
            if not (wrong_site or changes.get("pointer_load_rva") is None and "pointer_load_rva" in changes
                    or case == "nested" and "pointer_load_rva" in changes):
                redirected = "table_target_rva" in changes
                decode(validate=not changes or redirected, failure=redirected, nested=case == "nested")
        self.add("diagnostic-check", want=logical(dict(accepted=line in (2925, 2948), case=case)))
