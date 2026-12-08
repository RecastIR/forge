"""Exercise the formatting and lint policies with the selected LLVM tools."""
import json
import os
from pathlib import Path
import platform
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest


SOURCE, LLVM_BIN, TMP_ROOT = (Path(arg).resolve() for arg in sys.argv[1:])
sys.path.insert(0, str(SOURCE / 'cmake'))
from lint import worker_limit
FORMATTED = 'int example() {\n    int Old = 3;\n    int Value = 4;\n    return Old + Value;\n}\n'


class StyleChecks(unittest.TestCase):
    def setUp(self):
        TMP_ROOT.mkdir(parents=True, exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=TMP_ROOT, prefix='style checks ')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / 'src' / 'forge'
        self.root.mkdir(parents=True)
        self.env = dict(os.environ, LLVM_CONFIG=str(LLVM_BIN / 'llvm-config'), GIT_CONFIG_NOSYSTEM='1',
                        GIT_CONFIG_GLOBAL=os.devnull, CMAKE_BUILD_PARALLEL_LEVEL='1')
        for key in ('LLVM_DIR', 'FORGE_STYLE_BASE', 'CMAKE_ARGS', 'MAKEFLAGS', 'MFLAGS', 'MAKEOVERRIDES',
                    'BUILD_DIR', 'BUILD_ROOT', 'PRESET', 'CONFIG', 'CMAKE_TOOLCHAIN_FILE',
                    'FORGE_LINT_SCOPE', 'FORGE_LINT_EVIDENCE', 'FORGE_FULL_MACOS_LINT'):
            self.env.pop(key, None)
        self.env['FORGE_LINT_JOBS'] = '1'
        for file in ('CMakeLists.txt', 'CMakePresets.json', 'Makefile', '.clang-format', '.clang-tidy', '.gitignore'):
            shutil.copyfile(SOURCE / file, self.root / file)
        shutil.copytree(SOURCE / 'cmake', self.root / 'cmake')
        (self.root / 'compiler/src').mkdir(parents=True)
        self.file = self.root / 'compiler/src/legacy.cpp'
        self.file.write_text(FORMATTED)
        self.header = self.root / 'compiler/src/model.h'
        self.header.write_text('#pragma once\n\ninline int value() { return 3; }\n')
        self.caller = self.root / 'compiler/src/sample.cpp'
        self.caller.write_text('#include "model.h"\n\nint readValue() { return value(); }\n')
        self.run_command('git', 'init', '-q')
        self.run_command('git', 'add', '.')
        self.run_command('git', '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                         'commit', '-qm', 'baseline')
        self.run_command('git', 'update-ref', 'refs/remotes/origin/main', 'HEAD')

    def run_command(self, *args, success=True, env=None):
        p = subprocess.run(args, cwd=self.root, env=env or self.env, text=True,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        self.assertEqual(p.returncode == 0, success, f'{args}\n{p.stdout}')
        return p.stdout

    def fixture_lint_command(self):
        # Supply both native translation units to the real make lint entry point.
        flags = [str(LLVM_BIN / 'clang++'), '-std=c++20', '-I', str(self.root),
                 '-isystem', str(LLVM_BIN.parent / 'include')]
        if sys.platform == 'darwin':
            flags.extend(['-isysroot', self.run_command('xcrun', '--sdk', 'macosx', '--show-sdk-path').strip()])
        elif sys.platform == 'linux':
            flags.append('-stdlib=libc++')
        db = self.root / 'compile_commands.json'
        db.write_text(json.dumps([{'directory': str(self.root), 'file': str(path),
                                   'arguments': [*flags, '-c', str(path)]}
                                  for path in (self.file, self.caller)]))
        return ('make', 'lint', f'LINT_DATABASE={db}')

    def test_parallel_preserves_independent_diagnostics(self):
        command = self.fixture_lint_command()
        self.header.write_text('#pragma once\n\ninline int value(int BadParameter) { return BadParameter; }\n')
        self.file.write_text('int example(int value) {\n    if (value) ++value;\n    return value;\n}\n')
        self.caller.write_text('#include "model.h"\n\n'
                               '#ifdef __APPLE__\n'
                               'int darwinOnly(int value) {\n    if (value) --value;\n    return value;\n}\n'
                               '#endif\n\nint readValue() { return value(1); }\n')
        serial = self.run_command(*command, success=False, env=dict(self.env, FORGE_LINT_JOBS='1'))
        self.assertIn('legacy.cpp:2:15: error: statement should be inside braces', serial)
        self.assertIn("invalid case style for parameter 'BadParameter'", serial)
        self.assertEqual('sample.cpp:5:' in serial, sys.platform == 'darwin')
        if worker_limit(platform.system()) >= 2:
            parallel = self.run_command(*command, success=False, env=dict(self.env, FORGE_LINT_JOBS='2'))
            self.assertEqual(serial.replace('1 worker(s)', '2 worker(s)'), parallel)

    def test_external_compile_command_forms(self):
        command = self.fixture_lint_command()
        db = self.root / 'compile_commands.json'
        entries = json.loads(db.read_text())
        self.file.write_text('#if REQUIRED_VALUE != 7\n#error Missing compile definition\n#endif\n')
        argv = [*entries[0].pop('arguments'), '-DREQUIRED_VALUE=7']
        for form in ({'arguments': argv}, {'command': shlex.join(argv)},
                     {'arguments': argv, 'command': shlex.join(argv)},
                     {'command': shlex.join(argv[:-1]), 'arguments': argv}):
            with self.subTest(fields=list(form)):
                contents = json.dumps([dict(entries[0], **form), entries[1]]).encode()
                db.write_bytes(contents)
                self.run_command(*command)
                self.assertEqual(db.read_bytes(), contents)
        for form in ({'arguments': argv, 'command': ''}, {'arguments': [], 'command': shlex.join(argv)}, {}):
            db.write_text(json.dumps([dict(entries[0], **form), entries[1]]))
            self.assertIn('Invalid compile command', self.run_command(*command, success=False))

    def test_owned_compile_variants(self):
        command = self.fixture_lint_command()
        db = self.root / 'compile_commands.json'
        ordinary, caller = json.loads(db.read_text())
        variants = {'decimal_pairs': [], 'calculate_pairs': ['FORGE_CALCULATE_PAIRS']}
        manifest = {str(self.file.relative_to(self.root)): dict(classification='unqualified', variants=variants),
                    str(self.caller.relative_to(self.root)): 'unqualified'}
        (self.root / 'cmake/analysis-owners.json').write_text(json.dumps(manifest))
        self.file.write_text('#ifdef FORGE_CALCULATE_PAIRS\nint f(int x) { if (x) return x; return 0; }\n#endif\n')
        commands = [dict(ordinary, arguments=[*ordinary['arguments'], '-o', f'CMakeFiles/{target}.dir/unit.o',
                                              *['-D' + d for d in definitions]])
                    for target, definitions in variants.items()]
        # Linux owns only qualified portable sources. Use a qualified fixture on that host.
        if sys.platform == 'linux':
            self.qualify_fixture(self.file, [])
        env = dict(self.env, FORGE_LINT_SCOPE='owned')
        for inputs in ([commands[0]], [commands[0], commands[0]],
                       [commands[0], dict(commands[1], arguments=commands[1]['arguments'][:-1])]):
            db.write_text(json.dumps([*inputs, caller]))
            self.assertIn('compile command', self.run_command(*command, env=env, success=False))
        db.write_text(json.dumps([*commands, caller]))
        self.assertIn('statement should be inside braces', self.run_command(*command, env=env, success=False))

    def test_invalid_worker_count_and_compile_database(self):
        command = self.fixture_lint_command()
        for count in ('0', '01', '+1', '1.5', ' 1', '１', '9999999999'):
            with self.subTest(count=count):
                output = self.run_command(*command, success=False, env=dict(self.env, FORGE_LINT_JOBS=count))
                self.assertIn('FORGE_LINT_JOBS must be a decimal integer', output)
        db = self.root / 'compile_commands.json'
        entries = json.loads(db.read_text())
        entries[0]['invalid_key'] = 'example'
        db.write_text(json.dumps(entries))
        self.assertIn('Invalid compile command', self.run_command(*command, success=False))

    def qualify_fixture(self, unit, headers):
        script = '''
import json
import sys
from pathlib import Path
from lint_scope import analysis_definitions, include_inventory, input_fingerprint
unit, *headers = sys.argv[1:]
path = Path("cmake/analysis-owners.json")
manifest = json.loads(path.read_text())
entry = manifest[unit] if isinstance(manifest[unit], dict) else {}
entry.update(classification="portable", headers=headers,
             sha256=input_fingerprint(Path(unit), headers, analysis_definitions(), include_inventory()))
manifest[unit] = entry
path.write_text(json.dumps(manifest))
'''
        self.run_command(sys.executable, '-B', '-c', script, unit.relative_to(self.root), *headers,
                         env=dict(self.env, PYTHONPATH='cmake'))

    def test_portable_ownership_and_header_drift(self):
        manifest = self.root / 'cmake/analysis-owners.json'
        manifest.write_text('{}')
        linux_units = (sys.executable, '-B', 'cmake/lint_scope.py')
        self.assertIn('missing analysis ownership', self.run_command(*linux_units, success=False))
        self.caller.unlink()
        self.caller = self.root / 'cli/src/analysis_report.cpp'
        self.caller.parent.mkdir(parents=True)
        header = self.root / 'compiler/src/analysis/analysis.h'
        header.parent.mkdir()
        header.write_text('#pragma once\n')
        self.caller.write_text('#include "analysis/analysis.h"\n')
        command = self.fixture_lint_command()
        db = self.root / 'compile_commands.json'
        entries = json.loads(db.read_text())
        entries[1]['arguments'].extend(['-I', str(self.root / 'compiler/src')])
        db.write_text(json.dumps(entries))
        manifest.write_text(json.dumps({str(p.relative_to(self.root)): 'unqualified' for p in (self.file, self.caller)}))
        alias = self.caller.parent / 'include-alias'
        alias.symlink_to('original')
        self.qualify_fixture(self.caller, [str(header.relative_to(self.root))])
        self.assertEqual(self.run_command(*linux_units).strip(), '1')
        alias.unlink()
        alias.symlink_to('replacement')
        self.assertEqual(self.run_command(*linux_units).strip(), '0')
        alias.unlink()
        alias.symlink_to('original')
        header.write_text('// changed\n')
        self.assertEqual(self.run_command(*linux_units).strip(), '0')
        header.write_text('#pragma once\n')

        shadow = self.caller.parent / 'analysis/analysis.h'
        shadow.parent.mkdir()
        shadow.write_text('#include "report.inc"\n#if defined(__APPLE__) && ENABLE_DETAIL\n'
                          'inline int detail(int x) { if (x) return x; return 0; }\n#endif\n')
        self.assertEqual(self.run_command(*linux_units).strip(), '0')
        detail = shadow.with_name('report.inc')
        detail.write_text('#define ENABLE_DETAIL 0\n')
        self.run_command('git', 'add', '.')
        self.run_command('git', '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                         'commit', '-qm', 'add include candidates')
        detail.write_text('#define ENABLE_DETAIL 1\n')
        self.assertEqual(self.run_command(*linux_units).strip(), '0')
        if sys.platform == 'darwin':
            log = self.run_command(*command, success=False, env=dict(self.env, FORGE_STYLE_BASE='HEAD',
                                                                     FORGE_LINT_SCOPE='owned'))
            self.assertIn('statement should be inside braces', log)
        shadow.unlink()
        detail.unlink()
        self.assertEqual(self.run_command(*linux_units).strip(), '1')

    def test_interrupted_worker_is_reaped_before_overlay_cleanup(self):
        self.fixture_lint_command()
        script = self.root / 'tool'
        script.write_text('#!/usr/bin/env python3\n'
                          'import json, os, subprocess, sys, time\n'
                          'from pathlib import Path\n'
                          'overlay = next(arg.split("=", 1)[1] for arg in sys.argv if arg.startswith("--vfsoverlay="))\n'
                          'assert Path(overlay).is_file()\n'
                          'with open("worker-pipe", "w") as pipe:\n'
                          '    subprocess.Popen(["sleep", "60"], stdout=pipe)\n'
                          '    Path("starting").write_text(json.dumps([overlay, os.getpid()]))\n'
                          '    Path("starting").rename("started")\n'
                          'time.sleep(60)\n')
        script.chmod(0o755)
        fifo = self.root / 'worker-pipe'
        os.mkfifo(fifo)
        pipe = os.open(fifo, os.O_RDONLY | os.O_NONBLOCK)
        self.addCleanup(os.close, pipe)
        output = self.root / 'evidence'
        command = [sys.executable, '-B', 'cmake/lint.py', str(LLVM_BIN.parent / 'include'),
                   str(script), '-p', str(self.root)]
        with subprocess.Popen(command, env=dict(self.env, FORGE_LINT_EVIDENCE=str(output), FORGE_LINT_SCOPE='full'), cwd=self.root,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as process:
            try:
                started = self.root / 'started'
                deadline = time.monotonic() + 10
                while time.monotonic() < deadline and not started.exists():
                    time.sleep(0.05)
                overlay, worker = json.loads(started.read_text())
                with self.assertRaises(BlockingIOError):
                    os.read(pipe, 1)
                process.send_signal(signal.SIGTERM)
                log, _ = process.communicate(timeout=10)
                self.assertNotEqual(process.returncode, 0, log)
                self.assertIn('analysis interrupted', log)
                self.assertFalse(Path(overlay).exists())
                self.assertFalse(json.loads((output / 'analysis.json').read_text())['complete'])
                with self.assertRaises(ProcessLookupError):
                    os.kill(worker, 0)
                self.assertEqual(os.read(pipe, 1), b'')
            finally:
                if process.poll() is None:
                    process.terminate()

    def test_whole_function_and_lifetime_advisories(self):
        command = self.fixture_lint_command()
        self.header.write_text('inline int score(int Value) {\n    return Value;\n}\n')
        included = ('compiler/src/generated', 'compiler/src/third_party', 'tests/support/vendor',
                    'tests/differential/fixtures', 'tests/support', 'tests/unit')
        paths = []
        for index, directory in enumerate(included):
            path = self.root / directory / f'helper{index}.h'
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f'inline void helper{index}() {{ return; }}\n')
            paths.append(path)
        self.caller.write_text(
            '#include "../../compiler/src/model.h"\n' +
            ''.join(f'#include "{path.relative_to(self.root)}"\n' for path in paths) +
            '#include <llvm/ADT/Twine.h>\n'
            'std::string label(int Value) {\n'
            '    llvm::Twine Label = llvm::Twine("label") + llvm::Twine(Value);\n'
            '    return Label.str();\n}\n'
            'int choose(int Value) {\n'
            '    if (Value > 0) { return score(Value); } else { return 0; }\n}\n')
        self.run_command('git', 'add', 'compiler/src', 'tests')
        self.run_command('git', '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                         'commit', '-qm', 'baseline advisory fixtures')
        # Seven nested conditions score 28. Only the function body changes.
        body = ''.join('    ' * n + f'if (Value > {n}) {{\n' for n in range(1, 8))
        body += '    ' * 8 + 'return 1;\n'
        body += ''.join('    ' * n + '}\n' for n in reversed(range(1, 8)))
        self.header.write_text(self.header.read_text().replace('    return Value;', body + '    return Value;'))
        env = dict(self.env, FORGE_STYLE_BASE='HEAD')
        before = self.run_command('git', 'diff')
        output = self.run_command(*command, env=env)
        for check in ('readability-function-cognitive-complexity', 'readability-function-size'):
            self.assertRegex(output, rf'model\.h:1:\d+: warning: .*\[{check}\]')
        self.assertRegex(output, r'model\.h:\d+:\d+: note: \+\d')
        for check in ('llvm-twine-local', 'readability-else-after-return'):
            self.assertRegex(output, rf'sample\.cpp:\d+:\d+: warning: .*\[{check}\]')
        for path in paths[-2:]:
            self.assertRegex(output, rf'{path.name}:1:\d+: warning: .*\[readability-redundant-control-flow\]')
        for path in paths[:-2]:
            self.assertNotIn(f'{path.name}:1:', output)
        self.assertEqual(self.run_command('git', 'diff'), before)

        with self.caller.open('a') as stream:
            stream.write('int broken() { int *Pointer = nullptr; return *Pointer; }\n')
        output = self.run_command(*command, success=False, env=env)
        self.assertIn('[readability-function-cognitive-complexity]', output)
        self.assertIn('clang-analyzer-core.NullDereference', output)

    def test_constant_naming(self):
        self.caller.write_text("""\
struct Bounds {
    const int origin;
    const int Extent;
    static constexpr int maxWidth = 16;
};

constexpr int defaultWidth = Bounds::maxWidth;
const int DefaultHeight = defaultWidth;

int measure(const int start, const int End) {
    constexpr int UnitSize = 8;
    constexpr int extraUnits = 1;
    const int distance = End - start;
    const int Size = distance * UnitSize;
    return Size + extraUnits;
}
""")
        output = self.run_command(*self.fixture_lint_command())
        for kind, accepted, rejected in (
                ('constant member', 'origin', 'Extent'),
                ('constant parameter', 'start', 'End'),
                ('local constant', 'distance', 'Size'),
                ('constexpr variable', 'extraUnits', 'UnitSize')):
            with self.subTest(kind=kind):
                self.assertIn(f"invalid case style for {kind} '{rejected}' [readability-identifier-naming]", output)
                self.assertNotIn(f"'{accepted}' [readability-identifier-naming]", output)
        for name in ('maxWidth', 'defaultWidth', 'DefaultHeight'):
            self.assertNotIn(f"'{name}' [readability-identifier-naming]", output)

    def test_invalid_lint_configuration_fails(self):
        command = self.fixture_lint_command()
        config = self.root / '.clang-tidy'
        original = config.read_text()
        for valid, invalid, diagnostic in (
                ('readability-else-after-return', 'readability-misspelled-check', 'unknown check'),
                ("LineThreshold: '80'", "LineThreshold: 'invalid'", 'clang-tidy-config')):
            with self.subTest(invalid=invalid):
                config.write_text(original.replace(valid, invalid))
                output = self.run_command(*command, success=False)
                self.assertIn(diagnostic, output)
                self.assertIn(invalid.split(':')[0], output)

    def test_lint_across_compiler_move(self):
        self.run_command('git', 'mv', 'compiler/src', 'src')
        self.run_command('git', '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                         'commit', '-qm', 'former compiler layout')
        self.run_command('git', 'mv', 'src', 'compiler/src')
        self.file.write_text(FORMATTED + 'int next(int NewValue) { return NewValue; }\n')
        output = self.run_command(*self.fixture_lint_command(), env=dict(self.env, FORGE_STYLE_BASE='HEAD'))
        self.assertIn("'NewValue' [readability-identifier-naming]", output)
        self.assertNotIn("'Old' [readability-identifier-naming]", output)

    def test_lint_across_cli_move(self):
        (self.root / 'compiler/src/cli').mkdir()
        self.run_command('git', 'mv', self.file, 'compiler/src/cli/legacy.cpp')
        self.run_command('git', '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                         'commit', '-qm', 'CLI inside compiler')
        (self.root / 'cli').mkdir()
        self.run_command('git', 'mv', 'compiler/src/cli', 'cli/src')
        self.file = self.root / 'cli/src/legacy.cpp'
        self.file.write_text(FORMATTED + 'int next(int NewValue) { return NewValue; }\n')
        output = self.run_command(*self.fixture_lint_command(), env=dict(self.env, FORGE_STYLE_BASE='HEAD'))
        self.assertIn("'NewValue' [readability-identifier-naming]", output)
        self.assertNotIn("'Old' [readability-identifier-naming]", output)

    def test_whole_tree_formatting_and_entry_points(self):
        shutil.copytree(SOURCE / 'compiler', self.root / 'compiler', dirs_exist_ok=True)
        shutil.copytree(SOURCE / 'runtime', self.root / 'runtime', dirs_exist_ok=True)
        self.run_command('cmake', '-S', '.', '-B', 'build/dev', '-DFORGE_BUILD_CLI=OFF', '-DBUILD_TESTING=OFF')
        target = ('cmake', '--build', 'build/dev', '--target')
        bad = FORMATTED.replace('    int Value', '  int Value')
        self.file.write_text(bad)
        self.run_command('git', '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                         'commit', '-qam', 'incorrect indentation')
        env = dict(self.env, FORGE_STYLE_BASE='unknown-base')
        for command in (('make',), target):
            with self.subTest(command=command):
                self.file.write_text(bad)
                for check in ('format-check', 'format-audit'):
                    output = self.run_command(*command, check, success=False, env=env)
                    self.assertIn('compiler/src/legacy.cpp:', output)
                    self.assertEqual(self.file.read_text(), bad)
                self.run_command(*command, 'format', env=env)
                self.assertEqual(self.file.read_text(), FORMATTED)
                changes = self.run_command('git', 'diff')
                self.run_command(*command, 'format', env=env)
                self.assertEqual(self.run_command('git', 'diff'), changes)
                self.run_command(*command, 'format-check', env=env)

    def test_standalone_runtime_formatting(self):
        shutil.copytree(SOURCE / 'runtime', self.root / 'runtime')
        shutil.copytree(SOURCE / 'compiler/targets', self.root / 'compiler/targets')
        env = dict(self.env, LLVM_CONFIG=str(self.root / 'missing-llvm-config'),
                   PATH=str(LLVM_BIN) + os.pathsep + self.env['PATH'])
        self.run_command('cmake', '-S', '.', '-B', 'build/standalone',
                         '-DFORGE_RUNTIME_ONLY=ON', '-DBUILD_TESTING=OFF', env=env)
        header = self.root / 'runtime/include/forge/example.h'
        header.write_text('int  value;\n')
        target = ('cmake', '--build', 'build/standalone', '--target')
        output = self.run_command(*target, 'format-check', env=env, success=False)
        self.assertIn('runtime/include/forge/example.h:', output)
        self.run_command(*target, 'format', env=env)
        self.assertEqual(header.read_text(), 'int value;\n')
        self.run_command(*target, 'format-check', env=env)

    def test_namespace_indentation_and_paragraphs(self):
        self.file.write_bytes(b"""\
namespace forge {
namespace {
void report() {
const auto range = findRuntimeFunctionContainingAddress(Analysis.ExceptionDirectory.RuntimeFunctions, Address);

if (range) {
    printRange(range);
}


if (Verbose) {
    printDetails();
}
}
void finish() {}
} // namespace
} // namespace forge
""")
        expected = b"""\
namespace forge {
    namespace {
        void report() {
            const auto range = findRuntimeFunctionContainingAddress(
                Analysis.ExceptionDirectory.RuntimeFunctions, Address);

            if (range) {
                printRange(range);
            }

            if (Verbose) {
                printDetails();
            }
        }

        void finish() {}
    } // namespace
} // namespace forge
"""
        self.run_command('make', 'format')
        self.assertEqual(self.file.read_bytes(), expected)
        self.run_command('make', 'format')
        self.assertEqual(self.file.read_bytes(), expected)

    def test_file_selection(self):
        renamed = self.root / 'compiler/src/renamed file.cpp'
        self.run_command('git', 'mv', self.file, renamed)
        self.header.unlink()
        for directory in ('build', 'cli/src/generated', 'compiler/src/generated', 'compiler/src/third_party',
                          'tests/support/vendor'):
            folder = self.root / directory
            folder.mkdir(parents=True)
            (folder / 'ignored.cpp').write_text('int  x;\n')
        self.run_command('make', 'format-check')
        renamed.write_text(FORMATTED.replace('Value = 4', 'Value=5'))
        new = self.root / 'cli/src/new.cpp'
        new.write_text('int  Other;\n')
        runtime = self.root / 'runtime/src/core/runtime.cpp'
        smoke = self.root / 'tests/integration/runtime_smoke.c'
        for path in (runtime, smoke):
            path.parent.mkdir(parents=True)
            path.write_text('int sample;\n')
        probe = self.root / 'compiler/probes/native_abi.c'
        probe.parent.mkdir(parents=True)
        probe.write_text('int  probe;\n')
        native = self.run_command(sys.executable, '-B', 'cmake/style.py', 'native-sources').splitlines()
        self.assertCountEqual(native, [str(renamed), str(self.caller), str(new), str(runtime), str(smoke)])
        output = self.run_command('make', 'format-check', success=False)
        self.assertIn('cli/src/new.cpp:1:', output)
        self.assertIn('compiler/src/renamed file.cpp:3:', output)
        self.assertIn('compiler/probes/native_abi.c:1:', output)
        self.run_command('make', 'format')
        self.assertEqual(new.read_text(), 'int Other;\n')
        self.assertEqual(probe.read_text(), 'int probe;\n')
        self.assertEqual(renamed.read_text(), FORMATTED.replace('Value = 4', 'Value = 5'))
        self.assertEqual((self.root / 'compiler/src/third_party/ignored.cpp').read_text(), 'int  x;\n')

    def test_quality_commands_reject_wrong_tool_version(self):
        tools = self.root / 'decoy'
        tools.mkdir()
        config = tools / 'llvm-config'
        config.write_text(f'#!/bin/sh\nif [ "$1" = --bindir ]; then dirname "$0"; '
                          f'else exec "{LLVM_BIN / "llvm-config"}" "$@"; fi\n')
        config.chmod(0o755)
        for action, name in (('format-check', 'clang-format'), ('lint', 'clang-tidy')):
            tool = tools / name
            tool.write_text('#!/bin/sh\necho "LLVM version 23.1.50"\n')
            tool.chmod(0o755)
            output = self.run_command('make', action, f'LLVM_CONFIG={config}',
                                      f'LINT_DATABASE={self.root / "compile_commands.json"}', success=False)
            self.assertIn('23.1.5', output)
            self.assertIn('23.1.50', output)
            self.assertIn('LLVM_CONFIG', output)

        (tools / 'clang-format-23').symlink_to('clang-format')
        env = dict(self.env, PATH=str(tools) + os.pathsep + self.env['PATH'])
        output = self.run_command('cmake', '-DFORGE_RUNTIME_ONLY=ON', '-DACTION=format-check',
                                  '-P', 'cmake/quality.cmake', env=env, success=False)
        self.assertIn('23.1.50', output)
        self.assertIn('PATH', output)
        self.assertNotIn('LLVM_CONFIG', output)
        self.assertNotIn('LLVM_DIR', output)

    def test_fixture_brace_probe(self):
        fixture = self.root / 'tests/differential/fixtures/example.c'
        fixture.parent.mkdir(parents=True)
        bodies = ('if (N) ++N;', 'if (N) { ++N; } else --N;', 'for (; N;) --N;',
                  'while (N) --N;', 'do --N; while (N);')
        for body in bodies:
            with self.subTest(body=body):
                fixture.write_text('int example(int N) {\n  ' + body + '\n  return N;\n}\n')
                self.run_command('make', 'format')
                before = fixture.read_bytes()
                self.assertIn('add braces', self.run_command('make', 'format-check', success=False))
                self.assertEqual(before, fixture.read_bytes())
        fixture.write_text('int example(int N) {\n    while (N) {\n        --N;\n    }\n    return N;\n}\n')
        self.run_command('make', 'format-check')

        legacy = 'void f(int N) {\n  if (N == 1 ||\n      N == 2)\n    --N;\n  ++N;\n}\n'
        fixture.write_text(legacy)
        self.run_command('make', 'format')
        self.run_command('git', 'add', fixture)
        self.run_command('git', '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                         'commit', '-qm', 'legacy multiline control flow')
        env = dict(self.env, FORGE_STYLE_BASE='HEAD')
        self.assertIn('add braces', self.run_command('make', 'format-check', env=env, success=False))

    def test_header_lint_and_full_analysis(self):
        # The lint driver receives validated translation units from quality.cmake.
        db = self.root / 'compile_commands.json'
        db.write_text(json.dumps([{'directory': str(self.root), 'file': str(self.caller),
                                   'arguments': [str(LLVM_BIN / 'clang++'), '-std=c++20',
                                                 '-c', str(self.caller)]}]))
        command = (sys.executable, '-B', 'cmake/lint.py', LLVM_BIN.parent / 'include',
                   LLVM_BIN / 'clang-tidy', '-p', self.root, self.caller)
        self.header.write_text('#pragma once\ninline int value(int OldValue = 3, int newValue = 1) {\n'
                               '    return OldValue ? 2 : newValue ? 1 : 0;\n}\n')
        advisories = self.run_command(*command)
        self.assertIn("invalid case style for parameter 'OldValue' [readability-identifier-naming]", advisories)
        self.assertNotIn("parameter 'newValue'", advisories)
        self.assertIn('readability-avoid-nested-conditional-operator', advisories)
        self.run_command('git', '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                         'commit', '-qam', 'existing advisories')
        self.header.write_text(self.header.read_text() + 'inline int newValue(int new_name) { return new_name; }\n')
        advisories = self.run_command(*command, env=dict(self.env, FORGE_STYLE_BASE='HEAD'))
        self.assertIn("invalid case style for parameter 'new_name' [readability-identifier-naming]", advisories)
        self.assertNotIn("parameter 'OldValue'", advisories)
        self.assertNotIn('readability-avoid-nested-conditional-operator', advisories)
        for body in ('if (N) --N;', 'if (N) { ++N; } else --N;', 'for (; N;) --N;',
                     'while (N) --N;', 'do --N; while (N);'):
            with self.subTest(body=body):
                self.header.write_text('#pragma once\ninline int value(int N = 3) {\n  ' + body + '\n  return N;\n}\n')
                self.assertIn('readability-braces-around-statements', self.run_command(*command, success=False))
        self.run_command('git', '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                         'commit', '-qam', 'existing unbraced body')
        self.assertIn('readability-braces-around-statements', self.run_command(*command, success=False,
                      env=dict(self.env, FORGE_STYLE_BASE='HEAD')))
        self.caller.write_text('#include "model.h"\nint readValue() { int *P = nullptr; return *P; }\n')
        self.run_command('git', 'add', self.caller)
        self.run_command('git', '-c', 'user.name=Test', '-c', 'user.email=test@localhost',
                         'commit', '-qm', 'existing diagnostic')
        self.header.write_text('#pragma once\ninline int value() { return 4; }\n')
        self.assertIn('clang-analyzer-core.NullDereference', self.run_command(*command, success=False,
                      env=dict(self.env, FORGE_STYLE_BASE='HEAD')))


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
