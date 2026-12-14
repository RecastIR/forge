"""Deferred private PE-entry comparison. No guest execution or native publication."""
from hashlib import file_digest
from pathlib import Path
import shlex
import subprocess
import sys

from inventory import F1, probe, read_tables, require

change, event = probe.change, probe.event


def sources(root):
    lift = root / "compiler/src/lift"
    for name in ("guarded_call", "cfg", "recovery"):
        text = probe.instrument(name, (lift / (name + ".cpp")).read_text(), True)
        if name == "cfg":
            step = "auto &step = current->second;"
            text = change(text, step, step + "\n" + event('"decoded " << begin << " " << rva'))
            edge = "leader.explicitEntry |= explicitEntry;"
            text = change(text, edge, edge + "\n" + event(
                '"incoming " << begin << " " << s.rva << " " << target << " " << explicitEntry'))
        if name == "recovery":
            start = "GroupDiscovery discovery(entry, services, recovered, *decoder->dis,"
            text = change(text, start, event('"attempt " << retries << " " << notify') + start)
            finish = "function.graph = state.cfg.finish(state.imports());"
            text = change(text, finish, finish + "\n" +
                          event('"partition " << rva << " " << function.graph.size()') +
                          'for (const auto &part : function.graph) ' + event('"block " << rva << " " << part.first'))
            end = "if (!inputs.validate(recovered)) {"
            text = change(text, end, end + "\n" + event('"discard " << retries'))
            for marker in ("onFailure(*this, error);", "if (const auto *cycle = indexTransfers(recovered)) {"):
                text = change(text, marker, 'for (const auto &body : recovered) {\n' +
                              event('"body " << body.first << " " << body.second.graph.size()') +
                              'for (const auto &part : body.second.graph) ' +
                              event('"retained " << body.first << " " << part.first') + '}\n' + marker)
        yield name, text

    text = '#include "llvm/Support/raw_ostream.h"\n' + (lift / "lift.cpp").read_text()
    for anchor, phase in [
            ("x86::recordExecutableRecovery(readiness, group);", "group"),
            ("x86::validateExecutableStartup(entry, group, guestBase, readiness);", "startup"),
            ("analysisPhase.finish();", "analysis"),
            ("emissionPhase.finish();", "emission"),
            ("verifyLiftedIR(*module, group.image().module().path, group.root());", "verified")]:
        text = change(text, anchor, anchor + "\n" + event(f'"stage {phase}"'))
    yield "lift", text

    text = (F1.parent / "a2-rec1/trace.cpp").read_text()
    catch = "} catch (const InspectionError &error) {"
    report = event('"failure " << failureKind(error.kind).stage << " " << failureKind(error.kind).category')
    for key in ("entryRva", "functionRva", "blockRva", "instructionRva", "fileOffset",
                "importSlot", "branchTarget"):
        report += f"if (error.context.{key}) " + event(f'"{key} " << *error.context.{key}')
    yield "trace", change(text, catch, catch + "\n" + report)


def build_observer(dev, out):
    # As in F1, replace the executable_contract object in its own Unix Makefiles recipe.
    cache = (dev / "CMakeCache.txt").read_text().splitlines()
    home, = [Path(s.split("=", 1)[1]) for s in cache if s.startswith("CMAKE_HOME_DIRECTORY:INTERNAL=")]
    directory = dev / "tests"
    flags = (dev / "compiler/CMakeFiles/forge_core.dir/flags.make").read_text().splitlines()
    args = dict(line.split(" = ", 1) for line in flags if " = " in line)
    opts = [a for k in ("CXX_DEFINES", "CXX_INCLUDES", "CXX_FLAGS") for a in shlex.split(args[k])]
    link = shlex.split((directory / "CMakeFiles/executable_contract.dir/link.txt").read_text())
    old = "CMakeFiles/executable_contract.dir/unit/executable.cpp.o"
    require(link.count(old) == link.count("../libforge_core.a") == 1, "link recipe")
    objects = []
    for name, text in sources(home):
        source = out / (name + ".cpp")
        source.write_text(text)
        objects.append(source.with_suffix(".o"))
        subprocess.run([link[0], *opts, "-c", source, "-o", objects[-1]], cwd=directory,
                       check=True, timeout=120)
    tool = out / "trace"
    link[link.index("-o") + 1] = tool
    link[link.index(old):link.index(old)+1] = objects
    subprocess.run(link, cwd=directory, check=True, timeout=120)
    return tool


def observe(dev, private, out):
    out.mkdir()
    tool = build_observer(dev, out)
    control = dev / "tests/executable_contract"
    for path in [dev / "libforge_core.a", control, tool]:
        with path.open("rb") as stream:
            print(path, file_digest(stream, "sha256").hexdigest())
    for name in ("Debug", "Release"):
        digest, _ = read_tables(private, name)
        image = private / (name + "-1/bin/qrencode.exe")
        print(name, digest)
        for base in ("0x140000000", "0x143210000"):
            runs = []
            for label, command in [("control", [control, "--guest-base", base, image]),
                                   ("observer", [tool, image, base])]:
                prefix = out / f"{name}-{base}-{label}"
                with prefix.with_suffix(".stdout").open("wb") as stream:
                    run = subprocess.run(command, stdout=stream, stderr=subprocess.PIPE, timeout=60)
                prefix.with_suffix(".stderr").write_bytes(run.stderr)
                prefix.with_suffix(".status").write_text(str(run.returncode) + "\n")
                runs.append(run)
            check, traced = runs
            require(check.returncode == traced.returncode in (0, 1) and
                    check.stderr == traced.stderr.replace(b" ", b": ", 1), (name, base, "observer drift"))


if __name__ == "__main__":
    dev, private, out = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
    observe(dev, private, out)
