"""Require the linked workspace leaf to retain its fixed existing instruction forms."""
import subprocess
import sys

from build import leaf_instructions


def check_listing(listing):
    body = list(leaf_instructions(listing, 'workspace_case').values())
    expected = ['mov rax,QWORD PTR [rdx+0x28]', 'mov r8,QWORD PTR [rdx+0xfbe]',
                'xor rax,r8', 'mov r8,QWORD PTR [rdx+0x1fbd]', 'xor rax,r8',
                'mov r8d,DWORD PTR [rdx]', 'add rax,r8',
                'mov r8d,DWORD PTR [rdx+0x4]', 'add rax,r8']
    for offset in (8, 39, 40, 11150, 11151, 11182, 11183):
        expected += [f'movzx r8d,BYTE PTR [rdx+0x{offset:x}]', 'add rax,r8']
    expected += ['xor rax,rcx', 'CONSTANT', 'xor r8d,ecx', 'mov DWORD PTR [rdx],r8d',
                 'mov r8d,DWORD PTR [rdx+0x28]', 'xor r8d,0x2468ace0',
                 'mov DWORD PTR [rdx+0x4],r8d', 'ret']
    constant = 24
    if len(body) < len(expected) or not body[constant].startswith('mov r8d,DWORD PTR [rip+'):
        raise ValueError('missing immutable workspace constant load')
    body[constant] = 'CONSTANT'
    if body[:len(expected)] != expected or any(not text.startswith('nop') for text in body[len(expected):]):
        raise ValueError('workspace selected leaf changed its instruction or observation contract')


if __name__ == '__main__':
    check_listing(subprocess.check_output([sys.argv[1], '-Mintel', '-d', '--no-show-raw-insn',
                                          sys.argv[2]], text=True))
