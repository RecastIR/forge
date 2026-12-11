"""Supplemental Linux x64 execution and macOS ARM64 code-generation checks.

Run from the repository root with LLVM tools and the standalone core build.
This does not supply required macOS ARM64 or Windows execution evidence.
"""
import argparse
import ctypes
import json
from pathlib import Path
import subprocess


def lower(lifter, pe, rva, output):
    with output.open('w') as stream:
        subprocess.run([lifter, '--emit-rebased', pe, rva, '0x140000000'], stdout=stream, check=True)


def realize(llvm, source, output, label, variant, arm64=False):
    if variant == 'o2':
        optimized = output / f'{label}-o2.ll'
        subprocess.run([llvm / 'opt', '-O2', '-S', source, '-o', optimized], check=True)
        source = optimized
    if arm64:
        subprocess.run([llvm / 'llc', '-mtriple=arm64-apple-macos', '-filetype=obj', source,
                        '-o', output / f'{label}-{variant}-arm64.o'], check=True)
    obj = output / f'{label}-{variant}-linux.o'
    library = output / f'{label}-{variant}.so'
    subprocess.run([llvm / 'llc', '-mtriple=x86_64-unknown-linux-gnu', '-relocation-model=pic',
                    '-filetype=obj', source, '-o', obj], check=True)
    subprocess.run(['cc', '-shared', obj, '-o', library], check=True)
    module = ctypes.CDLL(str(library.resolve()))
    function = module.forge_lifted
    function.argtypes = [ctypes.c_uint64, ctypes.c_uint64]
    function.restype = ctypes.c_int64
    return module, function


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--llvm', type=Path, required=True)
    parser.add_argument('--core', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    llvm, output = options.llvm, options.output
    output.mkdir(parents=True, exist_ok=True)
    lifter = options.core / 'tests/lift_contract'
    manifest = json.loads(Path('tests/differential/manifests/arithmetic_imul_immediate.json').read_bytes())
    expected = [int(value) for value in manifest['expected']['stdout'].splitlines()]
    arguments = [int(value) for value in manifest['args']]
    for config, rva in [('debug', '0x17e0'), ('release', '0x1580')]:
        source = output / f'{config}-unchecked.ll'
        lower(lifter, Path(f'build/fixtures/windows-x64/{config}/imul_immediate.exe'), rva, source)
        subprocess.run([llvm / 'opt', '-passes=verify', '-disable-output', source], check=True)
        for variant in ['baseline', 'o2']:
            module, function = realize(llvm, source, output, config, variant, arm64=True)
            actual = [function(arguments[index], arguments[index + 1]) for index in range(0, len(arguments), 2)]
            if actual != expected:
                raise ValueError(f'{config}/{variant}: defined projections differ')
            print(config, variant, len(actual), 'projections matched; ARM64 emitted; Linux x64 executed')

    # Expected sequence values use widened Python integers, independently of Forge.
    pe = options.core / 'fixtures/Debug/imul.exe'
    for name, rva in [('entry', 0x1000), ('alias', 0x1007), ('carry', 0x1011),
                      ('overflow', 0x1024), ('redefine', 0x1037), ('dependency', 0x104a)]:
        source = output / f'{name}-sequence.ll'
        lower(lifter, pe, hex(rva), source)
        for variant in ['baseline', 'o2']:
            module, function = realize(llvm, source, output, name, variant)
            function.restype = ctypes.c_uint64
            for bits in [0, 1, 0xffffffff, 0x80000000, 0x7fffffff, 0x10000]:
                signed = bits - (1 << 32) if bits & (1 << 31) else bits
                full = signed * (-1 if name == 'alias' else 65521)
                low = full & 0xffffffff
                expected = low
                if name in {'carry', 'overflow'}:
                    expected += int(not -(1 << 31) <= full < 1 << 31)
                elif name == 'redefine':
                    expected += int(low == 0)
                elif name == 'dependency':
                    expected = (low + 17) & 0xffffffff
                if function(0x1122334400000000 | bits, 0xaabbccddeeff0011) != expected:
                    raise ValueError(f'{name}/{variant}/{bits:#x}: sequence differs')
            print(name, variant, 'six dynamic sequence values matched on Linux x64')


if __name__ == '__main__':
    main()
