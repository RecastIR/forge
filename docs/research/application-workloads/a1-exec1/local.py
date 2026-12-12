"""Supplemental Linux execution, using production checked IR and the real runtime.

Never substitutes for macOS ARM64 or Windows qualification. All child execution
uses the differential process owner. Output directories must be fresh.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import platform
import resource
import time
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / 'tests/differential'), str(ROOT / 'tests/differential/reference')]
import native
import workspace


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--llvm', type=Path, required=True)
    parser.add_argument('--core', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    llvm, core = args.llvm.resolve(), args.core.resolve()
    sequence = 0
    started = time.monotonic()

    def command(command):
        nonlocal sequence
        sequence += 1
        native.command([str(x) for x in command], output / f'command-{sequence}.stderr',
                       output / f'command-{sequence}.stdout')
        return (output / f'command-{sequence}.stdout').read_bytes()

    revision = command(['git', 'rev-parse', 'HEAD']).decode().strip()
    dirty = command(['git', 'status', '--porcelain']).decode()
    source = output / 'inputs.bin'
    source.write_bytes(workspace.request(workspace.fixture_inputs()))
    receipts = []
    for config in ('debug', 'release'):
        pe = ROOT / f'build/fixtures/windows-x64/{config}/workspace_checked.exe'
        exports = command([llvm / 'llvm-readobj', '--coff-exports', pe]).decode()
        rva = int(re.search(r'Name: workspace_case\s+RVA: (0x[0-9A-F]+)', exports)[1], 16)
        workspace_rva = int(re.search(r'Name: workspace_bytes\s+RVA: (0x[0-9A-F]+)', exports)[1], 16)
        graph = command([core / 'a1_static_observer', pe, hex(rva)]).decode()
        if 'root-imports 0' not in graph or 'unrecognized' in graph:
            raise ValueError('fixture closure is not admitted')
        for forbidden in ('AND32mi', 'CMP32mr', 'CMP32mi', 'CMP64mi32', 'OR32rm'):
            if forbidden in graph:
                raise ValueError('fixture consumes A1.CPU.2 form')
        for base in (0x140000000, 0x180000000):
            label = f'{config}-{base:x}'
            ir = output / (label + '.ll')
            ir.write_bytes(command([core / 'tests/lift_contract', '--emit-rebased-checked', pe,
                                    hex(rva), hex(base)]))
            text = ir.read_text()
            if text.count('call i32 @forge_rt_enter(') != 1 or text.count('call i32 @forge_rt_leave(') != 1:
                raise ValueError('generated activation owner differs')
            for variant in ('baseline', 'o2'):
                folder = output / (label + '-' + variant)
                folder.mkdir()
                module = ir
                if variant == 'o2':
                    module = folder / 'optimized.ll'
                    command([llvm / 'opt', '-passes=verify,default<O2>,verify', '-S', ir, '-o', module])
                command([llvm / 'opt', '-passes=verify', '-disable-output', module])
                command([llvm / 'llc', '-filetype=obj', module, '-o', folder / 'arm64.o'])
                obj = folder / 'linux.o'
                command([llvm / 'llc', '-mtriple=x86_64-unknown-linux-gnu', '-filetype=obj',
                         '-relocation-model=pic', module, '-o', obj])
                exe = folder / 'workspace'
                command(['c++', '-std=c++20', '-I', ROOT / 'runtime/include', ROOT / 'tests/support/workspace.cpp',
                         obj, core / 'libforge_runtime.a', '-pthread', '-o', exe])
                identity = dict(source_revision=revision, working_changes=dirty,
                                selected_root_rva=rva, native_target='x86_64-unknown-linux-gnu',
                                host=list(platform.uname()),
                                runtime=hashlib.sha256((core / 'libforge_runtime.a').read_bytes()).hexdigest(),
                                observer=hashlib.sha256((ROOT / 'tests/support/workspace.cpp').read_bytes()).hexdigest(),
                                input_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                                configuration=config, variant=variant, workspace_rva=workspace_rva,
                                pe=hashlib.sha256(pe.read_bytes()).hexdigest(), base=base,
                                product=hashlib.sha256(exe.read_bytes()).hexdigest())
                lifecycle = folder / 'lifecycle.jsonl'
                process = {}
                actual = native.execute(exe, [str(workspace_rva), str(source), str(lifecycle)], folder,
                                        retirement=process)
                workspace.accept(actual.stdout, workspace.fixture_inputs(), lifecycle.read_bytes(),
                                 process, identity, identity, workspace.fixture_expected())
                identity['workspace_controls'] = workspace.run_controls(native, exe,
                    [str(workspace_rva), str(source), str(lifecycle)], folder)
                workspace.validate_controls(folder)
                identity['lifecycle'] = process
                receipts.append(identity)
                (output / 'receipt.json').write_text(json.dumps(receipts, indent=2) + '\n')
                print(label, variant, 'workspace/controls/trap passed', flush=True)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    (output / 'resources.json').write_text(json.dumps(dict(wall_seconds=time.monotonic()-started,
        child_user_seconds=usage.ru_utime, child_system_seconds=usage.ru_stime,
        child_max_rss_kib=usage.ru_maxrss, commands=sequence, products=8, invocations=32,
        control_processes=32, hosted_allocations=0), indent=2) + '\n')


if __name__ == '__main__':
    main()
