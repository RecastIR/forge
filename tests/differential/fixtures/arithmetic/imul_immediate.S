# A1.CPU.1: repeated scalar projections of one fully initialized IMUL boundary.
# Every GPR is saved before helpers change it. Only CF and OF are observed.
.text
.globl imul_immediate
.seh_proc imul_immediate
imul_immediate:
    pushq %rbx
    .seh_pushreg %rbx
    pushq %rbp
    .seh_pushreg %rbp
    pushq %rsi
    .seh_pushreg %rsi
    pushq %rdi
    .seh_pushreg %rdi
    pushq %r12
    .seh_pushreg %r12
    pushq %r13
    .seh_pushreg %r13
    pushq %r14
    .seh_pushreg %r14
    pushq %r15
    .seh_pushreg %r15
    subq $160, %rsp
    .seh_stackalloc 160
    .seh_endprologue
    movq %rdx, 144(%rsp)
    movq %rsp, 136(%rsp)
    .section .drectve
    .ascii " -export:imul_immediate"
    .text
    cmpq $0, %rcx
    je .Lcase0
    cmpq $1, %rcx
    je .Lcase1
    cmpq $2, %rcx
    je .Lcase2
    cmpq $3, %rcx
    je .Lcase3
    cmpq $4, %rcx
    je .Lcase4
    cmpq $5, %rcx
    je .Lcase5
    cmpq $6, %rcx
    je .Lcase6
    cmpq $7, %rcx
    je .Lcase7
    cmpq $8, %rcx
    je .Lcase8
    cmpq $9, %rcx
    je .Lcase9
    cmpq $10, %rcx
    je .Lcase10
    cmpq $11, %rcx
    je .Lcase11
    cmpq $12, %rcx
    je .Lcase12
    cmpq $13, %rcx
    je .Lcase13
    cmpq $14, %rcx
    je .Lcase14
    cmpq $15, %rcx
    je .Lcase15
    cmpq $16, %rcx
    je .Lcase16
    cmpq $17, %rcx
    je .Lcase17
    cmpq $18, %rcx
    je .Lcase18
    jmp .Lcase19

.macro state source, value, prior
    movq $0, %rax
    .if \prior
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    .else
    cmpq %rax, %rax
    .endif
    movabsq $0x8796a5b4c3d2e100, %rax
    movabsq $0x8796a5b4c3d3e201, %rcx
    movabsq $0x8796a5b4c3d4e302, %rdx
    movabsq $0x8796a5b4c3d5e403, %rbx
    movabsq $0x8796a5b4c3d6e504, %rbp
    movabsq $0x8796a5b4c3d7e605, %rsi
    movabsq $0x8796a5b4c3d8e706, %rdi
    movabsq $0x8796a5b4c3d9e807, %r8
    movabsq $0x8796a5b4c3dae908, %r9
    movabsq $0x8796a5b4c3dbea09, %r10
    movabsq $0x8796a5b4c3dceb0a, %r11
    movabsq $0x8796a5b4c3ddec0b, %r12
    movabsq $0x8796a5b4c3deed0c, %r13
    movabsq $0x8796a5b4c3dfee0d, %r14
    movabsq $0x8796a5b4c3e0ef0e, %r15
    movabsq $\value, %\source
.endm

.Lcase0: # zero-source
    state rcx, 0x1122334400000000, 0
    .byte 0x69, 0xc1
    .long 0xffffffff
    jmp .Lsnapshot
.Lcase1: # zero-immediate
    state rcx, 0x11223344ffffffff, 1
    .byte 0x69, 0xc1
    .long 0x00000000
    jmp .Lsnapshot
.Lcase2: # positive
    state rcx, 0x1122334400000007, 0
    .byte 0x69, 0xc1
    .long 0x00000003
    jmp .Lsnapshot
.Lcase3: # negative-source
    state rcx, 0x11223344fffffff9, 1
    .byte 0x69, 0xc1
    .long 0x00000003
    jmp .Lsnapshot
.Lcase4: # negative-immediate
    state rcx, 0x1122334400000007, 0
    .byte 0x69, 0xc1
    .long 0xfffffffd
    jmp .Lsnapshot
.Lcase5: # both-negative
    state rcx, 0x11223344fffffff9, 1
    .byte 0x69, 0xc1
    .long 0xfffffffd
    jmp .Lsnapshot
.Lcase6: # positive-boundary
    state rcx, 0x112233447fffffff, 0
    .byte 0x69, 0xc1
    .long 0x00000001
    jmp .Lsnapshot
.Lcase7: # negative-boundary
    state rcx, 0x1122334480000000, 1
    .byte 0x69, 0xc1
    .long 0x00000001
    jmp .Lsnapshot
.Lcase8: # positive-overflow
    state rcx, 0x1122334440000000, 0
    .byte 0x69, 0xc1
    .long 0x00000002
    jmp .Lsnapshot
.Lcase9: # negative-overflow
    state rcx, 0x11223344c0000000, 1
    .byte 0x69, 0xc1
    .long 0x00000003
    jmp .Lsnapshot
.Lcase10: # minimum-negated
    state rcx, 0x1122334480000000, 0
    .byte 0x69, 0xc1
    .long 0xffffffff
    jmp .Lsnapshot
.Lcase11: # immediate-sign-bit
    state rcx, 0x1122334400000001, 1
    .byte 0x69, 0xc1
    .long 0x80000000
    jmp .Lsnapshot
.Lcase12: # immediate-positive-full
    state rcx, 0x1122334400000002, 0
    .byte 0x69, 0xc1
    .long 0x7fffffff
    jmp .Lsnapshot
.Lcase13: # workload-overflow
    state rcx, 0x1122334400010000, 1
    .byte 0x69, 0xc1
    .long 0x0000fff1
    jmp .Lsnapshot
.Lcase14: # workload-fit
    state rcx, 0x1122334400008000, 0
    .byte 0x69, 0xc1
    .long 0x0000fff1
    jmp .Lsnapshot
.Lcase15: # workload-negative
    state rcx, 0x11223344ffffffff, 1
    .byte 0x69, 0xc1
    .long 0x0000fff1
    jmp .Lsnapshot
.Lcase16: # alias-eax
    state rax, 0x1122334480000000, 0
    .byte 0x69, 0xc0
    .long 0xffffffff
    jmp .Lsnapshot
.Lcase17: # alias-edx-workload
    state rdx, 0xaabbccdd00008000, 1
    .byte 0x69, 0xd2
    .long 0x0000fff1
    jmp .Lsnapshot
.Lcase18: # extended-registers
    state r10, 0xaabbccddfffffff9, 1
    .byte 0x45
    .byte 0x69, 0xca
    .long 0xfffffffd
    jmp .Lsnapshot
.Lcase19: # same-low-result
    state rcx, 0x11223344c3d2e100, 1
    .byte 0x69, 0xc1
    .long 0x00000001
    jmp .Lsnapshot
.Lsnapshot:
    movq %rax, 0(%rsp)
    movq %rcx, 8(%rsp)
    movq %rdx, 16(%rsp)
    movq %rbx, 24(%rsp)
    movq %rbp, 32(%rsp)
    movq %rsi, 40(%rsp)
    movq %rdi, 48(%rsp)
    movq %r8, 56(%rsp)
    movq %r9, 64(%rsp)
    movq %r10, 72(%rsp)
    movq %r11, 80(%rsp)
    movq %r12, 88(%rsp)
    movq %r13, 96(%rsp)
    movq %r14, 104(%rsp)
    movq %r15, 112(%rsp)
    setc %al
    seto %dl
    movzbl %al, %eax
    movzbl %dl, %edx
    shlq $8, %rdx
    orq %rdx, %rax
    movq %rax, 120(%rsp)
    movq 136(%rsp), %rdx
    cmpq %rdx, %rsp
    sete %al
    movzbl %al, %eax
    movq %rax, 128(%rsp)
    movq 144(%rsp), %rdx
    cmpq $0, %rdx
    je .Lprojection0
    cmpq $1, %rdx
    je .Lprojection1
    cmpq $2, %rdx
    je .Lprojection2
    cmpq $3, %rdx
    je .Lprojection3
    cmpq $4, %rdx
    je .Lprojection4
    cmpq $5, %rdx
    je .Lprojection5
    cmpq $6, %rdx
    je .Lprojection6
    cmpq $7, %rdx
    je .Lprojection7
    cmpq $8, %rdx
    je .Lprojection8
    cmpq $9, %rdx
    je .Lprojection9
    cmpq $10, %rdx
    je .Lprojection10
    cmpq $11, %rdx
    je .Lprojection11
    cmpq $12, %rdx
    je .Lprojection12
    cmpq $13, %rdx
    je .Lprojection13
    cmpq $14, %rdx
    je .Lprojection14
    cmpq $15, %rdx
    je .Lprojection15
    movq 128(%rsp), %rax
    jmp .Lreturn
.Lprojection0:
    movq 0(%rsp), %rax
    jmp .Lreturn
.Lprojection1:
    movq 8(%rsp), %rax
    jmp .Lreturn
.Lprojection2:
    movq 16(%rsp), %rax
    jmp .Lreturn
.Lprojection3:
    movq 24(%rsp), %rax
    jmp .Lreturn
.Lprojection4:
    movq 32(%rsp), %rax
    jmp .Lreturn
.Lprojection5:
    movq 40(%rsp), %rax
    jmp .Lreturn
.Lprojection6:
    movq 48(%rsp), %rax
    jmp .Lreturn
.Lprojection7:
    movq 56(%rsp), %rax
    jmp .Lreturn
.Lprojection8:
    movq 64(%rsp), %rax
    jmp .Lreturn
.Lprojection9:
    movq 72(%rsp), %rax
    jmp .Lreturn
.Lprojection10:
    movq 80(%rsp), %rax
    jmp .Lreturn
.Lprojection11:
    movq 88(%rsp), %rax
    jmp .Lreturn
.Lprojection12:
    movq 96(%rsp), %rax
    jmp .Lreturn
.Lprojection13:
    movq 104(%rsp), %rax
    jmp .Lreturn
.Lprojection14:
    movq 112(%rsp), %rax
    jmp .Lreturn
.Lprojection15:
    movq 120(%rsp), %rax
    jmp .Lreturn
.Lreturn:
    addq $160, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %rdi
    popq %rsi
    popq %rbp
    popq %rbx
    retq
.seh_endproc
