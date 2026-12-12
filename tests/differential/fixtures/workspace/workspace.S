# Fixed supported MOV/ADD/XOR forms. No A1.CPU.2 memory arithmetic forms.
.text
.globl workspace_case
.seh_proc workspace_case
workspace_case:
    .seh_endprologue
    movq 40(%rdx), %rax
    movq 4030(%rdx), %r8
    xorq %r8, %rax
    movq 8125(%rdx), %r8
    xorq %r8, %rax
    movl (%rdx), %r8d
    addq %r8, %rax
    movl 4(%rdx), %r8d
    addq %r8, %rax
    .irp offset,8,39,40,11150,11151,11182,11183
    movzbl \offset(%rdx), %r8d
    addq %r8, %rax
    .endr
    xorq %rcx, %rax
    movl workspace_constant(%rip), %r8d
    xorl %ecx, %r8d
    movl %r8d, (%rdx)
    movl 40(%rdx), %r8d
    xorl $0x2468ace0, %r8d
    movl %r8d, 4(%rdx)
    ret
.seh_endproc
.section .rdata,"dr"
workspace_constant:
    .long 0x13579bdf
.bss
.balign 4096
    .space 64
.globl workspace_bytes
workspace_bytes:
    .space 11184
.section .drectve
    .ascii " -export:workspace_case -export:workspace_bytes,data"
