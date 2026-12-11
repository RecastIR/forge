# A1.CPU.2: snapshot each exact instruction before observation helpers clobber state.
.text
.macro memory_state accumulator
    movabsq $\accumulator, %rax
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
.endm
.globl memory_and32mi
.seh_proc memory_and32mi
memory_and32mi:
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
    subq $240, %rsp
    .seh_stackalloc 240
    .seh_endprologue
    movq %rsp, 176(%rsp)
    movq %rdx, 184(%rsp)
.section .drectve
.ascii " -export:memory_and32mi"
.text
    cmpq $0, %rcx
    je .Lmemory_and32mi_case0
    cmpq $1, %rcx
    je .Lmemory_and32mi_case1
    cmpq $2, %rcx
    je .Lmemory_and32mi_case2
    cmpq $3, %rcx
    je .Lmemory_and32mi_case3
    cmpq $4, %rcx
    je .Lmemory_and32mi_case4
    cmpq $5, %rcx
    je .Lmemory_and32mi_case5
    cmpq $6, %rcx
    je .Lmemory_and32mi_case6
    cmpq $7, %rcx
    je .Lmemory_and32mi_case7
    cmpq $8, %rcx
    je .Lmemory_and32mi_case8
    cmpq $9, %rcx
    je .Lmemory_and32mi_case9
    cmpq $10, %rcx
    je .Lmemory_and32mi_case10
    cmpq $11, %rcx
    je .Lmemory_and32mi_case11
    cmpq $12, %rcx
    je .Lmemory_and32mi_case12
    cmpq $13, %rcx
    je .Lmemory_and32mi_case13
    cmpq $14, %rcx
    je .Lmemory_and32mi_case14
    jmp .Lmemory_and32mi_case15
.Lmemory_and32mi_case0: # stack-0
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeefffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction0:
    .byte 0x81, 0xa4, 0x24
    .long 208
    .long 0x00000000
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case1: # stack-1
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00010000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction1:
    .byte 0x81, 0xa4, 0x24
    .long 208
    .long 0x0000ffff
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case2: # stack-2
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef12345678, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction2:
    .byte 0x81, 0xa4, 0x24
    .long 208
    .long 0x0000ffff
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case3: # stack-3
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef80000001, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction3:
    .byte 0x81, 0xa4, 0x24
    .long 208
    .long 0xffffffff
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case4: # stack-4
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeefffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction4:
    .byte 0x81, 0xa4, 0x24
    .long 208
    .long 0x80000000
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case5: # stack-5
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000003, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction5:
    .byte 0x81, 0xa4, 0x24
    .long 208
    .long 0x00000003
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case6: # stack-6
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000001, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction6:
    .byte 0x81, 0xa4, 0x24
    .long 208
    .long 0x00000001
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case7: # stack-7
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeeffffffffe, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction7:
    .byte 0x81, 0xa4, 0x24
    .long 208
    .long 0xfffffff0
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case8: # image-0
    leaq .Lmemory_and32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeefffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction8:
    .byte 0x81, 0x25
    .long .Lmemory_and32mi_data - . - 8
    .long 0x00000000
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case9: # image-1
    leaq .Lmemory_and32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00010000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction9:
    .byte 0x81, 0x25
    .long .Lmemory_and32mi_data - . - 8
    .long 0x0000ffff
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case10: # image-2
    leaq .Lmemory_and32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef12345678, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction10:
    .byte 0x81, 0x25
    .long .Lmemory_and32mi_data - . - 8
    .long 0x0000ffff
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case11: # image-3
    leaq .Lmemory_and32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef80000001, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction11:
    .byte 0x81, 0x25
    .long .Lmemory_and32mi_data - . - 8
    .long 0xffffffff
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case12: # image-4
    leaq .Lmemory_and32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeefffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction12:
    .byte 0x81, 0x25
    .long .Lmemory_and32mi_data - . - 8
    .long 0x80000000
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case13: # image-5
    leaq .Lmemory_and32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000003, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction13:
    .byte 0x81, 0x25
    .long .Lmemory_and32mi_data - . - 8
    .long 0x00000003
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case14: # image-6
    leaq .Lmemory_and32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000001, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction14:
    .byte 0x81, 0x25
    .long .Lmemory_and32mi_data - . - 8
    .long 0x00000001
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_case15: # image-7
    leaq .Lmemory_and32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeeffffffffe, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_and32mi_instruction15:
    .byte 0x81, 0x25
    .long .Lmemory_and32mi_data - . - 8
    .long 0xfffffff0
    jmp .Lmemory_and32mi_branches
.Lmemory_and32mi_branches:
    movq $0, 160(%rsp)
    jae .Lmemory_and32mi_unsigned_done
    movq $1, 160(%rsp)
.Lmemory_and32mi_unsigned_done:
    movq $0, 168(%rsp)
    jge .Lmemory_and32mi_signed_done
    movq $1, 168(%rsp)
.Lmemory_and32mi_signed_done:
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
    setp %cl
    setz %dl
    sets %r8b
    seto %r9b
    movzbl %al, %eax
    movzbl %cl, %ecx
    movzbl %dl, %edx
    movzbl %r8b, %r8d
    movzbl %r9b, %r9d
    shlq $2, %rcx
    orq %rcx, %rax
    shlq $6, %rdx
    orq %rdx, %rax
    shlq $7, %r8
    orq %r8, %rax
    shlq $11, %r9
    orq %r9, %rax
    movq %rax, 120(%rsp)
    movq 176(%rsp), %rdx
    cmpq %rdx, %rsp
    sete %al
    movzbl %al, %eax
    movq %rax, 128(%rsp)
    movq 224(%rsp), %rcx
    movq 0(%rcx), %rax
    movq %rax, 136(%rsp)
    movq -8(%rcx), %rax
    movq %rax, 144(%rsp)
    movq 8(%rcx), %rax
    movq %rax, 152(%rsp)
    movq 184(%rsp), %rdx
    cmpq $0, %rdx
    je .Lmemory_and32mi_projection0
    cmpq $1, %rdx
    je .Lmemory_and32mi_projection1
    cmpq $2, %rdx
    je .Lmemory_and32mi_projection2
    cmpq $3, %rdx
    je .Lmemory_and32mi_projection3
    cmpq $4, %rdx
    je .Lmemory_and32mi_projection4
    cmpq $5, %rdx
    je .Lmemory_and32mi_projection5
    cmpq $6, %rdx
    je .Lmemory_and32mi_projection6
    cmpq $7, %rdx
    je .Lmemory_and32mi_projection7
    cmpq $8, %rdx
    je .Lmemory_and32mi_projection8
    cmpq $9, %rdx
    je .Lmemory_and32mi_projection9
    cmpq $10, %rdx
    je .Lmemory_and32mi_projection10
    cmpq $11, %rdx
    je .Lmemory_and32mi_projection11
    cmpq $12, %rdx
    je .Lmemory_and32mi_projection12
    cmpq $13, %rdx
    je .Lmemory_and32mi_projection13
    cmpq $14, %rdx
    je .Lmemory_and32mi_projection14
    cmpq $15, %rdx
    je .Lmemory_and32mi_projection15
    cmpq $16, %rdx
    je .Lmemory_and32mi_projection16
    cmpq $17, %rdx
    je .Lmemory_and32mi_projection17
    cmpq $18, %rdx
    je .Lmemory_and32mi_projection18
    cmpq $19, %rdx
    je .Lmemory_and32mi_projection19
    cmpq $20, %rdx
    je .Lmemory_and32mi_projection20
    movq 168(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection0:
    movq 0(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection1:
    movq 8(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection2:
    movq 16(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection3:
    movq 24(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection4:
    movq 32(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection5:
    movq 40(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection6:
    movq 48(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection7:
    movq 56(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection8:
    movq 64(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection9:
    movq 72(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection10:
    movq 80(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection11:
    movq 88(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection12:
    movq 96(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection13:
    movq 104(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection14:
    movq 112(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection15:
    movq 120(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection16:
    movq 128(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection17:
    movq 136(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection18:
    movq 144(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection19:
    movq 152(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_projection20:
    movq 160(%rsp), %rax
    jmp .Lmemory_and32mi_return
.Lmemory_and32mi_return:
    addq $240, %rsp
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
.data
    .p2align 3
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_and32mi_data:
    .quad 0
    .quad 0x5a4938271605efde
.section .rdata,"dr"
.text
.globl memory_cmp32mr
.seh_proc memory_cmp32mr
memory_cmp32mr:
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
    subq $240, %rsp
    .seh_stackalloc 240
    .seh_endprologue
    movq %rsp, 176(%rsp)
    movq %rdx, 184(%rsp)
.section .drectve
.ascii " -export:memory_cmp32mr"
.text
    cmpq $0, %rcx
    je .Lmemory_cmp32mr_case0
    cmpq $1, %rcx
    je .Lmemory_cmp32mr_case1
    cmpq $2, %rcx
    je .Lmemory_cmp32mr_case2
    cmpq $3, %rcx
    je .Lmemory_cmp32mr_case3
    cmpq $4, %rcx
    je .Lmemory_cmp32mr_case4
    cmpq $5, %rcx
    je .Lmemory_cmp32mr_case5
    cmpq $6, %rcx
    je .Lmemory_cmp32mr_case6
    cmpq $7, %rcx
    je .Lmemory_cmp32mr_case7
    cmpq $8, %rcx
    je .Lmemory_cmp32mr_case8
    cmpq $9, %rcx
    je .Lmemory_cmp32mr_case9
    cmpq $10, %rcx
    je .Lmemory_cmp32mr_case10
    cmpq $11, %rcx
    je .Lmemory_cmp32mr_case11
    cmpq $12, %rcx
    je .Lmemory_cmp32mr_case12
    cmpq $13, %rcx
    je .Lmemory_cmp32mr_case13
    cmpq $14, %rcx
    je .Lmemory_cmp32mr_case14
    cmpq $15, %rcx
    je .Lmemory_cmp32mr_case15
    cmpq $16, %rcx
    je .Lmemory_cmp32mr_case16
    cmpq $17, %rcx
    je .Lmemory_cmp32mr_case17
    cmpq $18, %rcx
    je .Lmemory_cmp32mr_case18
    cmpq $19, %rcx
    je .Lmemory_cmp32mr_case19
    cmpq $20, %rcx
    je .Lmemory_cmp32mr_case20
    cmpq $21, %rcx
    je .Lmemory_cmp32mr_case21
    cmpq $22, %rcx
    je .Lmemory_cmp32mr_case22
    cmpq $23, %rcx
    je .Lmemory_cmp32mr_case23
    cmpq $24, %rcx
    je .Lmemory_cmp32mr_case24
    cmpq $25, %rcx
    je .Lmemory_cmp32mr_case25
    cmpq $26, %rcx
    je .Lmemory_cmp32mr_case26
    cmpq $27, %rcx
    je .Lmemory_cmp32mr_case27
    cmpq $28, %rcx
    je .Lmemory_cmp32mr_case28
    jmp .Lmemory_cmp32mr_case29
.Lmemory_cmp32mr_case0: # stack-0
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000001, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000002
.Lmemory_cmp32mr_instruction0:
    .byte 0x39, 0x84, 0x24
    .long 208
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case1: # stack-1
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000002, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000001
.Lmemory_cmp32mr_instruction1:
    .byte 0x39, 0x84, 0x24
    .long 208
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case2: # stack-2
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000007, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000007
.Lmemory_cmp32mr_instruction2:
    .byte 0x39, 0x84, 0x24
    .long 208
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case3: # stack-3
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x11223344ffffffff
.Lmemory_cmp32mr_instruction3:
    .byte 0x39, 0x84, 0x24
    .long 208
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case4: # stack-4
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef80000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000001
.Lmemory_cmp32mr_instruction4:
    .byte 0x39, 0x84, 0x24
    .long 208
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case5: # stack-5
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef7fffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x11223344ffffffff
.Lmemory_cmp32mr_instruction5:
    .byte 0x39, 0x84, 0x24
    .long 208
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case6: # stack-6
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000010, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000001
.Lmemory_cmp32mr_instruction6:
    .byte 0x39, 0x84, 0x24
    .long 208
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case7: # stack-7
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000001
.Lmemory_cmp32mr_instruction7:
    .byte 0x39, 0x84, 0x24
    .long 208
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case8: # stack-8
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef80000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x112233447fffffff
.Lmemory_cmp32mr_instruction8:
    .byte 0x39, 0x84, 0x24
    .long 208
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case9: # stack-9
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeefffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000000
.Lmemory_cmp32mr_instruction9:
    .byte 0x39, 0x84, 0x24
    .long 208
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case10: # image-0
    leaq .Lmemory_cmp32mr_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000001, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000002
.Lmemory_cmp32mr_instruction10:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_data - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case11: # image-1
    leaq .Lmemory_cmp32mr_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000002, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000001
.Lmemory_cmp32mr_instruction11:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_data - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case12: # image-2
    leaq .Lmemory_cmp32mr_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000007, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000007
.Lmemory_cmp32mr_instruction12:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_data - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case13: # image-3
    leaq .Lmemory_cmp32mr_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x11223344ffffffff
.Lmemory_cmp32mr_instruction13:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_data - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case14: # image-4
    leaq .Lmemory_cmp32mr_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef80000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000001
.Lmemory_cmp32mr_instruction14:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_data - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case15: # image-5
    leaq .Lmemory_cmp32mr_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef7fffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x11223344ffffffff
.Lmemory_cmp32mr_instruction15:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_data - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case16: # image-6
    leaq .Lmemory_cmp32mr_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000010, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000001
.Lmemory_cmp32mr_instruction16:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_data - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case17: # image-7
    leaq .Lmemory_cmp32mr_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000001
.Lmemory_cmp32mr_instruction17:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_data - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case18: # image-8
    leaq .Lmemory_cmp32mr_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef80000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x112233447fffffff
.Lmemory_cmp32mr_instruction18:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_data - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case19: # image-9
    leaq .Lmemory_cmp32mr_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeefffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000000
.Lmemory_cmp32mr_instruction19:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_data - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case20: # readonly-0
    leaq .Lmemory_cmp32mr_ro20(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000002
.Lmemory_cmp32mr_instruction20:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_ro20 - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case21: # readonly-1
    leaq .Lmemory_cmp32mr_ro21(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000001
.Lmemory_cmp32mr_instruction21:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_ro21 - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case22: # readonly-2
    leaq .Lmemory_cmp32mr_ro22(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000007
.Lmemory_cmp32mr_instruction22:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_ro22 - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case23: # readonly-3
    leaq .Lmemory_cmp32mr_ro23(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x11223344ffffffff
.Lmemory_cmp32mr_instruction23:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_ro23 - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case24: # readonly-4
    leaq .Lmemory_cmp32mr_ro24(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000001
.Lmemory_cmp32mr_instruction24:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_ro24 - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case25: # readonly-5
    leaq .Lmemory_cmp32mr_ro25(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x11223344ffffffff
.Lmemory_cmp32mr_instruction25:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_ro25 - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case26: # readonly-6
    leaq .Lmemory_cmp32mr_ro26(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000001
.Lmemory_cmp32mr_instruction26:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_ro26 - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case27: # readonly-7
    leaq .Lmemory_cmp32mr_ro27(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000001
.Lmemory_cmp32mr_instruction27:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_ro27 - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case28: # readonly-8
    leaq .Lmemory_cmp32mr_ro28(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x112233447fffffff
.Lmemory_cmp32mr_instruction28:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_ro28 - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_case29: # readonly-9
    leaq .Lmemory_cmp32mr_ro29(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000000
.Lmemory_cmp32mr_instruction29:
    .byte 0x39, 0x05
    .long .Lmemory_cmp32mr_ro29 - . - 4
    jmp .Lmemory_cmp32mr_branches
.Lmemory_cmp32mr_branches:
    movq $0, 160(%rsp)
    jae .Lmemory_cmp32mr_unsigned_done
    movq $1, 160(%rsp)
.Lmemory_cmp32mr_unsigned_done:
    movq $0, 168(%rsp)
    jge .Lmemory_cmp32mr_signed_done
    movq $1, 168(%rsp)
.Lmemory_cmp32mr_signed_done:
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
    lahf
    seto %dl
    movzbl %ah, %eax
    movzbl %dl, %edx
    andl $0xd5, %eax
    shlq $11, %rdx
    orq %rdx, %rax
    movq %rax, 120(%rsp)
    movq 176(%rsp), %rdx
    cmpq %rdx, %rsp
    sete %al
    movzbl %al, %eax
    movq %rax, 128(%rsp)
    movq 224(%rsp), %rcx
    movq 0(%rcx), %rax
    movq %rax, 136(%rsp)
    movq -8(%rcx), %rax
    movq %rax, 144(%rsp)
    movq 8(%rcx), %rax
    movq %rax, 152(%rsp)
    movq 184(%rsp), %rdx
    cmpq $0, %rdx
    je .Lmemory_cmp32mr_projection0
    cmpq $1, %rdx
    je .Lmemory_cmp32mr_projection1
    cmpq $2, %rdx
    je .Lmemory_cmp32mr_projection2
    cmpq $3, %rdx
    je .Lmemory_cmp32mr_projection3
    cmpq $4, %rdx
    je .Lmemory_cmp32mr_projection4
    cmpq $5, %rdx
    je .Lmemory_cmp32mr_projection5
    cmpq $6, %rdx
    je .Lmemory_cmp32mr_projection6
    cmpq $7, %rdx
    je .Lmemory_cmp32mr_projection7
    cmpq $8, %rdx
    je .Lmemory_cmp32mr_projection8
    cmpq $9, %rdx
    je .Lmemory_cmp32mr_projection9
    cmpq $10, %rdx
    je .Lmemory_cmp32mr_projection10
    cmpq $11, %rdx
    je .Lmemory_cmp32mr_projection11
    cmpq $12, %rdx
    je .Lmemory_cmp32mr_projection12
    cmpq $13, %rdx
    je .Lmemory_cmp32mr_projection13
    cmpq $14, %rdx
    je .Lmemory_cmp32mr_projection14
    cmpq $15, %rdx
    je .Lmemory_cmp32mr_projection15
    cmpq $16, %rdx
    je .Lmemory_cmp32mr_projection16
    cmpq $17, %rdx
    je .Lmemory_cmp32mr_projection17
    cmpq $18, %rdx
    je .Lmemory_cmp32mr_projection18
    cmpq $19, %rdx
    je .Lmemory_cmp32mr_projection19
    cmpq $20, %rdx
    je .Lmemory_cmp32mr_projection20
    movq 168(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection0:
    movq 0(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection1:
    movq 8(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection2:
    movq 16(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection3:
    movq 24(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection4:
    movq 32(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection5:
    movq 40(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection6:
    movq 48(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection7:
    movq 56(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection8:
    movq 64(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection9:
    movq 72(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection10:
    movq 80(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection11:
    movq 88(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection12:
    movq 96(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection13:
    movq 104(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection14:
    movq 112(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection15:
    movq 120(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection16:
    movq 128(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection17:
    movq 136(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection18:
    movq 144(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection19:
    movq 152(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_projection20:
    movq 160(%rsp), %rax
    jmp .Lmemory_cmp32mr_return
.Lmemory_cmp32mr_return:
    addq $240, %rsp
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
.data
    .p2align 3
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mr_data:
    .quad 0
    .quad 0x5a4938271605efde
.section .rdata,"dr"
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mr_ro20:
    .quad 0xdeadbeef00000001
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mr_ro21:
    .quad 0xdeadbeef00000002
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mr_ro22:
    .quad 0xdeadbeef00000007
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mr_ro23:
    .quad 0xdeadbeef00000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mr_ro24:
    .quad 0xdeadbeef80000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mr_ro25:
    .quad 0xdeadbeef7fffffff
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mr_ro26:
    .quad 0xdeadbeef00000010
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mr_ro27:
    .quad 0xdeadbeef00000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mr_ro28:
    .quad 0xdeadbeef80000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mr_ro29:
    .quad 0xdeadbeefffffffff
    .quad 0x5a4938271605efde
.text
.globl memory_cmp32mi
.seh_proc memory_cmp32mi
memory_cmp32mi:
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
    subq $240, %rsp
    .seh_stackalloc 240
    .seh_endprologue
    movq %rsp, 176(%rsp)
    movq %rdx, 184(%rsp)
.section .drectve
.ascii " -export:memory_cmp32mi"
.text
    cmpq $0, %rcx
    je .Lmemory_cmp32mi_case0
    cmpq $1, %rcx
    je .Lmemory_cmp32mi_case1
    cmpq $2, %rcx
    je .Lmemory_cmp32mi_case2
    cmpq $3, %rcx
    je .Lmemory_cmp32mi_case3
    cmpq $4, %rcx
    je .Lmemory_cmp32mi_case4
    cmpq $5, %rcx
    je .Lmemory_cmp32mi_case5
    cmpq $6, %rcx
    je .Lmemory_cmp32mi_case6
    cmpq $7, %rcx
    je .Lmemory_cmp32mi_case7
    cmpq $8, %rcx
    je .Lmemory_cmp32mi_case8
    cmpq $9, %rcx
    je .Lmemory_cmp32mi_case9
    cmpq $10, %rcx
    je .Lmemory_cmp32mi_case10
    cmpq $11, %rcx
    je .Lmemory_cmp32mi_case11
    cmpq $12, %rcx
    je .Lmemory_cmp32mi_case12
    cmpq $13, %rcx
    je .Lmemory_cmp32mi_case13
    cmpq $14, %rcx
    je .Lmemory_cmp32mi_case14
    cmpq $15, %rcx
    je .Lmemory_cmp32mi_case15
    cmpq $16, %rcx
    je .Lmemory_cmp32mi_case16
    cmpq $17, %rcx
    je .Lmemory_cmp32mi_case17
    cmpq $18, %rcx
    je .Lmemory_cmp32mi_case18
    cmpq $19, %rcx
    je .Lmemory_cmp32mi_case19
    cmpq $20, %rcx
    je .Lmemory_cmp32mi_case20
    cmpq $21, %rcx
    je .Lmemory_cmp32mi_case21
    cmpq $22, %rcx
    je .Lmemory_cmp32mi_case22
    cmpq $23, %rcx
    je .Lmemory_cmp32mi_case23
    cmpq $24, %rcx
    je .Lmemory_cmp32mi_case24
    cmpq $25, %rcx
    je .Lmemory_cmp32mi_case25
    cmpq $26, %rcx
    je .Lmemory_cmp32mi_case26
    cmpq $27, %rcx
    je .Lmemory_cmp32mi_case27
    cmpq $28, %rcx
    je .Lmemory_cmp32mi_case28
    jmp .Lmemory_cmp32mi_case29
.Lmemory_cmp32mi_case0: # stack-0
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef0000ffef, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction0:
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x0000fff0
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case1: # stack-1
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef0000fff0, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction1:
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x0000fff0
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case2: # stack-2
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef0000fff1, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction2:
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x0000fff0
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case3: # stack-3
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction3:
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x00000000
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case4: # stack-4
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeefffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction4:
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0xffffffff
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case5: # stack-5
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction5:
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x80000000
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case6: # stack-6
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef80000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction6:
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x00000001
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case7: # stack-7
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef7fffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction7:
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0xffffffff
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case8: # stack-8
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeefffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction8:
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x12345678
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case9: # stack-9
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000010, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction9:
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x00000001
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case10: # image-0
    leaq .Lmemory_cmp32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef0000ffef, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction10:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_data - . - 8
    .long 0x0000fff0
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case11: # image-1
    leaq .Lmemory_cmp32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef0000fff0, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction11:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_data - . - 8
    .long 0x0000fff0
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case12: # image-2
    leaq .Lmemory_cmp32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef0000fff1, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction12:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_data - . - 8
    .long 0x0000fff0
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case13: # image-3
    leaq .Lmemory_cmp32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction13:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_data - . - 8
    .long 0x00000000
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case14: # image-4
    leaq .Lmemory_cmp32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeefffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction14:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_data - . - 8
    .long 0xffffffff
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case15: # image-5
    leaq .Lmemory_cmp32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction15:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_data - . - 8
    .long 0x80000000
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case16: # image-6
    leaq .Lmemory_cmp32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef80000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction16:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_data - . - 8
    .long 0x00000001
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case17: # image-7
    leaq .Lmemory_cmp32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef7fffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction17:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_data - . - 8
    .long 0xffffffff
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case18: # image-8
    leaq .Lmemory_cmp32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeefffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction18:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_data - . - 8
    .long 0x12345678
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case19: # image-9
    leaq .Lmemory_cmp32mi_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000010, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction19:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_data - . - 8
    .long 0x00000001
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case20: # readonly-0
    leaq .Lmemory_cmp32mi_ro20(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction20:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_ro20 - . - 8
    .long 0x0000fff0
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case21: # readonly-1
    leaq .Lmemory_cmp32mi_ro21(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction21:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_ro21 - . - 8
    .long 0x0000fff0
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case22: # readonly-2
    leaq .Lmemory_cmp32mi_ro22(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction22:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_ro22 - . - 8
    .long 0x0000fff0
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case23: # readonly-3
    leaq .Lmemory_cmp32mi_ro23(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction23:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_ro23 - . - 8
    .long 0x00000000
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case24: # readonly-4
    leaq .Lmemory_cmp32mi_ro24(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction24:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_ro24 - . - 8
    .long 0xffffffff
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case25: # readonly-5
    leaq .Lmemory_cmp32mi_ro25(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction25:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_ro25 - . - 8
    .long 0x80000000
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case26: # readonly-6
    leaq .Lmemory_cmp32mi_ro26(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction26:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_ro26 - . - 8
    .long 0x00000001
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case27: # readonly-7
    leaq .Lmemory_cmp32mi_ro27(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction27:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_ro27 - . - 8
    .long 0xffffffff
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case28: # readonly-8
    leaq .Lmemory_cmp32mi_ro28(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction28:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_ro28 - . - 8
    .long 0x12345678
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_case29: # readonly-9
    leaq .Lmemory_cmp32mi_ro29(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp32mi_instruction29:
    .byte 0x81, 0x3d
    .long .Lmemory_cmp32mi_ro29 - . - 8
    .long 0x00000001
    jmp .Lmemory_cmp32mi_branches
.Lmemory_cmp32mi_branches:
    movq $0, 160(%rsp)
    jae .Lmemory_cmp32mi_unsigned_done
    movq $1, 160(%rsp)
.Lmemory_cmp32mi_unsigned_done:
    movq $0, 168(%rsp)
    jge .Lmemory_cmp32mi_signed_done
    movq $1, 168(%rsp)
.Lmemory_cmp32mi_signed_done:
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
    lahf
    seto %dl
    movzbl %ah, %eax
    movzbl %dl, %edx
    andl $0xd5, %eax
    shlq $11, %rdx
    orq %rdx, %rax
    movq %rax, 120(%rsp)
    movq 176(%rsp), %rdx
    cmpq %rdx, %rsp
    sete %al
    movzbl %al, %eax
    movq %rax, 128(%rsp)
    movq 224(%rsp), %rcx
    movq 0(%rcx), %rax
    movq %rax, 136(%rsp)
    movq -8(%rcx), %rax
    movq %rax, 144(%rsp)
    movq 8(%rcx), %rax
    movq %rax, 152(%rsp)
    movq 184(%rsp), %rdx
    cmpq $0, %rdx
    je .Lmemory_cmp32mi_projection0
    cmpq $1, %rdx
    je .Lmemory_cmp32mi_projection1
    cmpq $2, %rdx
    je .Lmemory_cmp32mi_projection2
    cmpq $3, %rdx
    je .Lmemory_cmp32mi_projection3
    cmpq $4, %rdx
    je .Lmemory_cmp32mi_projection4
    cmpq $5, %rdx
    je .Lmemory_cmp32mi_projection5
    cmpq $6, %rdx
    je .Lmemory_cmp32mi_projection6
    cmpq $7, %rdx
    je .Lmemory_cmp32mi_projection7
    cmpq $8, %rdx
    je .Lmemory_cmp32mi_projection8
    cmpq $9, %rdx
    je .Lmemory_cmp32mi_projection9
    cmpq $10, %rdx
    je .Lmemory_cmp32mi_projection10
    cmpq $11, %rdx
    je .Lmemory_cmp32mi_projection11
    cmpq $12, %rdx
    je .Lmemory_cmp32mi_projection12
    cmpq $13, %rdx
    je .Lmemory_cmp32mi_projection13
    cmpq $14, %rdx
    je .Lmemory_cmp32mi_projection14
    cmpq $15, %rdx
    je .Lmemory_cmp32mi_projection15
    cmpq $16, %rdx
    je .Lmemory_cmp32mi_projection16
    cmpq $17, %rdx
    je .Lmemory_cmp32mi_projection17
    cmpq $18, %rdx
    je .Lmemory_cmp32mi_projection18
    cmpq $19, %rdx
    je .Lmemory_cmp32mi_projection19
    cmpq $20, %rdx
    je .Lmemory_cmp32mi_projection20
    movq 168(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection0:
    movq 0(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection1:
    movq 8(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection2:
    movq 16(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection3:
    movq 24(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection4:
    movq 32(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection5:
    movq 40(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection6:
    movq 48(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection7:
    movq 56(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection8:
    movq 64(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection9:
    movq 72(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection10:
    movq 80(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection11:
    movq 88(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection12:
    movq 96(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection13:
    movq 104(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection14:
    movq 112(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection15:
    movq 120(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection16:
    movq 128(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection17:
    movq 136(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection18:
    movq 144(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection19:
    movq 152(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_projection20:
    movq 160(%rsp), %rax
    jmp .Lmemory_cmp32mi_return
.Lmemory_cmp32mi_return:
    addq $240, %rsp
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
.data
    .p2align 3
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mi_data:
    .quad 0
    .quad 0x5a4938271605efde
.section .rdata,"dr"
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mi_ro20:
    .quad 0xdeadbeef0000ffef
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mi_ro21:
    .quad 0xdeadbeef0000fff0
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mi_ro22:
    .quad 0xdeadbeef0000fff1
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mi_ro23:
    .quad 0xdeadbeef00000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mi_ro24:
    .quad 0xdeadbeefffffffff
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mi_ro25:
    .quad 0xdeadbeef00000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mi_ro26:
    .quad 0xdeadbeef80000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mi_ro27:
    .quad 0xdeadbeef7fffffff
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mi_ro28:
    .quad 0xdeadbeefffffffff
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp32mi_ro29:
    .quad 0xdeadbeef00000010
    .quad 0x5a4938271605efde
.text
.globl memory_cmp64mi32
.seh_proc memory_cmp64mi32
memory_cmp64mi32:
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
    subq $240, %rsp
    .seh_stackalloc 240
    .seh_endprologue
    movq %rsp, 176(%rsp)
    movq %rdx, 184(%rsp)
.section .drectve
.ascii " -export:memory_cmp64mi32"
.text
    cmpq $0, %rcx
    je .Lmemory_cmp64mi32_case0
    cmpq $1, %rcx
    je .Lmemory_cmp64mi32_case1
    cmpq $2, %rcx
    je .Lmemory_cmp64mi32_case2
    cmpq $3, %rcx
    je .Lmemory_cmp64mi32_case3
    cmpq $4, %rcx
    je .Lmemory_cmp64mi32_case4
    cmpq $5, %rcx
    je .Lmemory_cmp64mi32_case5
    cmpq $6, %rcx
    je .Lmemory_cmp64mi32_case6
    cmpq $7, %rcx
    je .Lmemory_cmp64mi32_case7
    cmpq $8, %rcx
    je .Lmemory_cmp64mi32_case8
    cmpq $9, %rcx
    je .Lmemory_cmp64mi32_case9
    cmpq $10, %rcx
    je .Lmemory_cmp64mi32_case10
    cmpq $11, %rcx
    je .Lmemory_cmp64mi32_case11
    cmpq $12, %rcx
    je .Lmemory_cmp64mi32_case12
    cmpq $13, %rcx
    je .Lmemory_cmp64mi32_case13
    cmpq $14, %rcx
    je .Lmemory_cmp64mi32_case14
    cmpq $15, %rcx
    je .Lmemory_cmp64mi32_case15
    cmpq $16, %rcx
    je .Lmemory_cmp64mi32_case16
    cmpq $17, %rcx
    je .Lmemory_cmp64mi32_case17
    cmpq $18, %rcx
    je .Lmemory_cmp64mi32_case18
    cmpq $19, %rcx
    je .Lmemory_cmp64mi32_case19
    cmpq $20, %rcx
    je .Lmemory_cmp64mi32_case20
    cmpq $21, %rcx
    je .Lmemory_cmp64mi32_case21
    cmpq $22, %rcx
    je .Lmemory_cmp64mi32_case22
    cmpq $23, %rcx
    je .Lmemory_cmp64mi32_case23
    cmpq $24, %rcx
    je .Lmemory_cmp64mi32_case24
    cmpq $25, %rcx
    je .Lmemory_cmp64mi32_case25
    cmpq $26, %rcx
    je .Lmemory_cmp64mi32_case26
    cmpq $27, %rcx
    je .Lmemory_cmp64mi32_case27
    cmpq $28, %rcx
    je .Lmemory_cmp64mi32_case28
    jmp .Lmemory_cmp64mi32_case29
.Lmemory_cmp64mi32_case0: # stack-0
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x00000000000015ae, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction0:
    .byte 0x48
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x000015af
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case1: # stack-1
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x00000000000015af, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction1:
    .byte 0x48
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x000015af
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case2: # stack-2
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x00000000000015b0, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction2:
    .byte 0x48
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x000015af
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case3: # stack-3
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xffffffffffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction3:
    .byte 0x48
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0xffffffff
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case4: # stack-4
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xffffffff80000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction4:
    .byte 0x48
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x80000000
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case5: # stack-5
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x0000000100000001, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction5:
    .byte 0x48
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x00000001
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case6: # stack-6
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x8000000000000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction6:
    .byte 0x48
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x00000001
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case7: # stack-7
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x7fffffffffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction7:
    .byte 0x48
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0xffffffff
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case8: # stack-8
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x0000000000000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction8:
    .byte 0x48
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0xffffffff
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case9: # stack-9
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x0000000000000010, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction9:
    .byte 0x48
    .byte 0x81, 0xbc, 0x24
    .long 208
    .long 0x00000001
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case10: # image-0
    leaq .Lmemory_cmp64mi32_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x00000000000015ae, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction10:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_data - . - 8
    .long 0x000015af
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case11: # image-1
    leaq .Lmemory_cmp64mi32_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x00000000000015af, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction11:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_data - . - 8
    .long 0x000015af
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case12: # image-2
    leaq .Lmemory_cmp64mi32_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x00000000000015b0, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction12:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_data - . - 8
    .long 0x000015af
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case13: # image-3
    leaq .Lmemory_cmp64mi32_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xffffffffffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction13:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_data - . - 8
    .long 0xffffffff
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case14: # image-4
    leaq .Lmemory_cmp64mi32_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xffffffff80000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction14:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_data - . - 8
    .long 0x80000000
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case15: # image-5
    leaq .Lmemory_cmp64mi32_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x0000000100000001, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction15:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_data - . - 8
    .long 0x00000001
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case16: # image-6
    leaq .Lmemory_cmp64mi32_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x8000000000000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction16:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_data - . - 8
    .long 0x00000001
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case17: # image-7
    leaq .Lmemory_cmp64mi32_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x7fffffffffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction17:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_data - . - 8
    .long 0xffffffff
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case18: # image-8
    leaq .Lmemory_cmp64mi32_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x0000000000000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction18:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_data - . - 8
    .long 0xffffffff
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case19: # image-9
    leaq .Lmemory_cmp64mi32_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0x0000000000000010, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction19:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_data - . - 8
    .long 0x00000001
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case20: # readonly-0
    leaq .Lmemory_cmp64mi32_ro20(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction20:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_ro20 - . - 8
    .long 0x000015af
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case21: # readonly-1
    leaq .Lmemory_cmp64mi32_ro21(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction21:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_ro21 - . - 8
    .long 0x000015af
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case22: # readonly-2
    leaq .Lmemory_cmp64mi32_ro22(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction22:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_ro22 - . - 8
    .long 0x000015af
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case23: # readonly-3
    leaq .Lmemory_cmp64mi32_ro23(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction23:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_ro23 - . - 8
    .long 0xffffffff
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case24: # readonly-4
    leaq .Lmemory_cmp64mi32_ro24(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction24:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_ro24 - . - 8
    .long 0x80000000
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case25: # readonly-5
    leaq .Lmemory_cmp64mi32_ro25(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction25:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_ro25 - . - 8
    .long 0x00000001
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case26: # readonly-6
    leaq .Lmemory_cmp64mi32_ro26(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction26:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_ro26 - . - 8
    .long 0x00000001
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case27: # readonly-7
    leaq .Lmemory_cmp64mi32_ro27(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction27:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_ro27 - . - 8
    .long 0xffffffff
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case28: # readonly-8
    leaq .Lmemory_cmp64mi32_ro28(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction28:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_ro28 - . - 8
    .long 0xffffffff
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_case29: # readonly-9
    leaq .Lmemory_cmp64mi32_ro29(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x8796a5b4c3d2e100
.Lmemory_cmp64mi32_instruction29:
    .byte 0x48
    .byte 0x81, 0x3d
    .long .Lmemory_cmp64mi32_ro29 - . - 8
    .long 0x00000001
    jmp .Lmemory_cmp64mi32_branches
.Lmemory_cmp64mi32_branches:
    movq $0, 160(%rsp)
    jae .Lmemory_cmp64mi32_unsigned_done
    movq $1, 160(%rsp)
.Lmemory_cmp64mi32_unsigned_done:
    movq $0, 168(%rsp)
    jge .Lmemory_cmp64mi32_signed_done
    movq $1, 168(%rsp)
.Lmemory_cmp64mi32_signed_done:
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
    lahf
    seto %dl
    movzbl %ah, %eax
    movzbl %dl, %edx
    andl $0xd5, %eax
    shlq $11, %rdx
    orq %rdx, %rax
    movq %rax, 120(%rsp)
    movq 176(%rsp), %rdx
    cmpq %rdx, %rsp
    sete %al
    movzbl %al, %eax
    movq %rax, 128(%rsp)
    movq 224(%rsp), %rcx
    movq 0(%rcx), %rax
    movq %rax, 136(%rsp)
    movq -8(%rcx), %rax
    movq %rax, 144(%rsp)
    movq 8(%rcx), %rax
    movq %rax, 152(%rsp)
    movq 184(%rsp), %rdx
    cmpq $0, %rdx
    je .Lmemory_cmp64mi32_projection0
    cmpq $1, %rdx
    je .Lmemory_cmp64mi32_projection1
    cmpq $2, %rdx
    je .Lmemory_cmp64mi32_projection2
    cmpq $3, %rdx
    je .Lmemory_cmp64mi32_projection3
    cmpq $4, %rdx
    je .Lmemory_cmp64mi32_projection4
    cmpq $5, %rdx
    je .Lmemory_cmp64mi32_projection5
    cmpq $6, %rdx
    je .Lmemory_cmp64mi32_projection6
    cmpq $7, %rdx
    je .Lmemory_cmp64mi32_projection7
    cmpq $8, %rdx
    je .Lmemory_cmp64mi32_projection8
    cmpq $9, %rdx
    je .Lmemory_cmp64mi32_projection9
    cmpq $10, %rdx
    je .Lmemory_cmp64mi32_projection10
    cmpq $11, %rdx
    je .Lmemory_cmp64mi32_projection11
    cmpq $12, %rdx
    je .Lmemory_cmp64mi32_projection12
    cmpq $13, %rdx
    je .Lmemory_cmp64mi32_projection13
    cmpq $14, %rdx
    je .Lmemory_cmp64mi32_projection14
    cmpq $15, %rdx
    je .Lmemory_cmp64mi32_projection15
    cmpq $16, %rdx
    je .Lmemory_cmp64mi32_projection16
    cmpq $17, %rdx
    je .Lmemory_cmp64mi32_projection17
    cmpq $18, %rdx
    je .Lmemory_cmp64mi32_projection18
    cmpq $19, %rdx
    je .Lmemory_cmp64mi32_projection19
    cmpq $20, %rdx
    je .Lmemory_cmp64mi32_projection20
    movq 168(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection0:
    movq 0(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection1:
    movq 8(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection2:
    movq 16(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection3:
    movq 24(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection4:
    movq 32(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection5:
    movq 40(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection6:
    movq 48(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection7:
    movq 56(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection8:
    movq 64(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection9:
    movq 72(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection10:
    movq 80(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection11:
    movq 88(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection12:
    movq 96(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection13:
    movq 104(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection14:
    movq 112(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection15:
    movq 120(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection16:
    movq 128(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection17:
    movq 136(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection18:
    movq 144(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection19:
    movq 152(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_projection20:
    movq 160(%rsp), %rax
    jmp .Lmemory_cmp64mi32_return
.Lmemory_cmp64mi32_return:
    addq $240, %rsp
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
.data
    .p2align 3
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp64mi32_data:
    .quad 0
    .quad 0x5a4938271605efde
.section .rdata,"dr"
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp64mi32_ro20:
    .quad 0x00000000000015ae
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp64mi32_ro21:
    .quad 0x00000000000015af
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp64mi32_ro22:
    .quad 0x00000000000015b0
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp64mi32_ro23:
    .quad 0xffffffffffffffff
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp64mi32_ro24:
    .quad 0xffffffff80000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp64mi32_ro25:
    .quad 0x0000000100000001
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp64mi32_ro26:
    .quad 0x8000000000000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp64mi32_ro27:
    .quad 0x7fffffffffffffff
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp64mi32_ro28:
    .quad 0x0000000000000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_cmp64mi32_ro29:
    .quad 0x0000000000000010
    .quad 0x5a4938271605efde
.text
.globl memory_or32rm
.seh_proc memory_or32rm
memory_or32rm:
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
    subq $240, %rsp
    .seh_stackalloc 240
    .seh_endprologue
    movq %rsp, 176(%rsp)
    movq %rdx, 184(%rsp)
.section .drectve
.ascii " -export:memory_or32rm"
.text
    cmpq $0, %rcx
    je .Lmemory_or32rm_case0
    cmpq $1, %rcx
    je .Lmemory_or32rm_case1
    cmpq $2, %rcx
    je .Lmemory_or32rm_case2
    cmpq $3, %rcx
    je .Lmemory_or32rm_case3
    cmpq $4, %rcx
    je .Lmemory_or32rm_case4
    cmpq $5, %rcx
    je .Lmemory_or32rm_case5
    cmpq $6, %rcx
    je .Lmemory_or32rm_case6
    cmpq $7, %rcx
    je .Lmemory_or32rm_case7
    cmpq $8, %rcx
    je .Lmemory_or32rm_case8
    cmpq $9, %rcx
    je .Lmemory_or32rm_case9
    cmpq $10, %rcx
    je .Lmemory_or32rm_case10
    cmpq $11, %rcx
    je .Lmemory_or32rm_case11
    cmpq $12, %rcx
    je .Lmemory_or32rm_case12
    cmpq $13, %rcx
    je .Lmemory_or32rm_case13
    cmpq $14, %rcx
    je .Lmemory_or32rm_case14
    cmpq $15, %rcx
    je .Lmemory_or32rm_case15
    cmpq $16, %rcx
    je .Lmemory_or32rm_case16
    cmpq $17, %rcx
    je .Lmemory_or32rm_case17
    cmpq $18, %rcx
    je .Lmemory_or32rm_case18
    cmpq $19, %rcx
    je .Lmemory_or32rm_case19
    cmpq $20, %rcx
    je .Lmemory_or32rm_case20
    cmpq $21, %rcx
    je .Lmemory_or32rm_case21
    cmpq $22, %rcx
    je .Lmemory_or32rm_case22
    jmp .Lmemory_or32rm_case23
.Lmemory_or32rm_case0: # stack-0
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000000
.Lmemory_or32rm_instruction0:
    .byte 0x0b, 0x84, 0x24
    .long 208
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case1: # stack-1
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000001, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000002
.Lmemory_or32rm_instruction1:
    .byte 0x0b, 0x84, 0x24
    .long 208
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case2: # stack-2
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef80000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000001
.Lmemory_or32rm_instruction2:
    .byte 0x0b, 0x84, 0x24
    .long 208
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case3: # stack-3
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000001, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334480000000
.Lmemory_or32rm_instruction3:
    .byte 0x0b, 0x84, 0x24
    .long 208
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case4: # stack-4
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334480000000
.Lmemory_or32rm_instruction4:
    .byte 0x0b, 0x84, 0x24
    .long 208
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case5: # stack-5
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeefffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000000
.Lmemory_or32rm_instruction5:
    .byte 0x0b, 0x84, 0x24
    .long 208
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case6: # stack-6
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000003, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000003
.Lmemory_or32rm_instruction6:
    .byte 0x0b, 0x84, 0x24
    .long 208
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case7: # stack-7
    leaq 208(%rsp), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef12340000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400005678
.Lmemory_or32rm_instruction7:
    .byte 0x0b, 0x84, 0x24
    .long 208
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case8: # image-0
    leaq .Lmemory_or32rm_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000000
.Lmemory_or32rm_instruction8:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_data - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case9: # image-1
    leaq .Lmemory_or32rm_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000001, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000002
.Lmemory_or32rm_instruction9:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_data - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case10: # image-2
    leaq .Lmemory_or32rm_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef80000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000001
.Lmemory_or32rm_instruction10:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_data - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case11: # image-3
    leaq .Lmemory_or32rm_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000001, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334480000000
.Lmemory_or32rm_instruction11:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_data - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case12: # image-4
    leaq .Lmemory_or32rm_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334480000000
.Lmemory_or32rm_instruction12:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_data - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case13: # image-5
    leaq .Lmemory_or32rm_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeefffffffff, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000000
.Lmemory_or32rm_instruction13:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_data - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case14: # image-6
    leaq .Lmemory_or32rm_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef00000003, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000003
.Lmemory_or32rm_instruction14:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_data - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case15: # image-7
    leaq .Lmemory_or32rm_data(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0xa5b6c7d8e9fa1021, %rdx
    movq %rdx, -8(%rax)
    movabsq $0xdeadbeef12340000, %rdx
    movq %rdx, 0(%rax)
    movabsq $0x5a4938271605efde, %rdx
    movq %rdx, 8(%rax)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400005678
.Lmemory_or32rm_instruction15:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_data - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case16: # readonly-0
    leaq .Lmemory_or32rm_ro16(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000000
.Lmemory_or32rm_instruction16:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_ro16 - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case17: # readonly-1
    leaq .Lmemory_or32rm_ro17(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000002
.Lmemory_or32rm_instruction17:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_ro17 - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case18: # readonly-2
    leaq .Lmemory_or32rm_ro18(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000001
.Lmemory_or32rm_instruction18:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_ro18 - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case19: # readonly-3
    leaq .Lmemory_or32rm_ro19(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334480000000
.Lmemory_or32rm_instruction19:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_ro19 - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case20: # readonly-4
    leaq .Lmemory_or32rm_ro20(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334480000000
.Lmemory_or32rm_instruction20:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_ro20 - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case21: # readonly-5
    leaq .Lmemory_or32rm_ro21(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400000000
.Lmemory_or32rm_instruction21:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_ro21 - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case22: # readonly-6
    leaq .Lmemory_or32rm_ro22(%rip), %rax
    movq %rax, 224(%rsp)
    movq $0, %rax
    cmpq %rax, %rax
    memory_state 0x1122334400000003
.Lmemory_or32rm_instruction22:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_ro22 - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_case23: # readonly-7
    leaq .Lmemory_or32rm_ro23(%rip), %rax
    movq %rax, 224(%rsp)
    movabsq $0x7fffffffffffffff, %rax
    cmpq $-1, %rax
    memory_state 0x1122334400005678
.Lmemory_or32rm_instruction23:
    .byte 0x0b, 0x05
    .long .Lmemory_or32rm_ro23 - . - 4
    jmp .Lmemory_or32rm_branches
.Lmemory_or32rm_branches:
    movq $0, 160(%rsp)
    jae .Lmemory_or32rm_unsigned_done
    movq $1, 160(%rsp)
.Lmemory_or32rm_unsigned_done:
    movq $0, 168(%rsp)
    jge .Lmemory_or32rm_signed_done
    movq $1, 168(%rsp)
.Lmemory_or32rm_signed_done:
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
    setp %cl
    setz %dl
    sets %r8b
    seto %r9b
    movzbl %al, %eax
    movzbl %cl, %ecx
    movzbl %dl, %edx
    movzbl %r8b, %r8d
    movzbl %r9b, %r9d
    shlq $2, %rcx
    orq %rcx, %rax
    shlq $6, %rdx
    orq %rdx, %rax
    shlq $7, %r8
    orq %r8, %rax
    shlq $11, %r9
    orq %r9, %rax
    movq %rax, 120(%rsp)
    movq 176(%rsp), %rdx
    cmpq %rdx, %rsp
    sete %al
    movzbl %al, %eax
    movq %rax, 128(%rsp)
    movq 224(%rsp), %rcx
    movq 0(%rcx), %rax
    movq %rax, 136(%rsp)
    movq -8(%rcx), %rax
    movq %rax, 144(%rsp)
    movq 8(%rcx), %rax
    movq %rax, 152(%rsp)
    movq 184(%rsp), %rdx
    cmpq $0, %rdx
    je .Lmemory_or32rm_projection0
    cmpq $1, %rdx
    je .Lmemory_or32rm_projection1
    cmpq $2, %rdx
    je .Lmemory_or32rm_projection2
    cmpq $3, %rdx
    je .Lmemory_or32rm_projection3
    cmpq $4, %rdx
    je .Lmemory_or32rm_projection4
    cmpq $5, %rdx
    je .Lmemory_or32rm_projection5
    cmpq $6, %rdx
    je .Lmemory_or32rm_projection6
    cmpq $7, %rdx
    je .Lmemory_or32rm_projection7
    cmpq $8, %rdx
    je .Lmemory_or32rm_projection8
    cmpq $9, %rdx
    je .Lmemory_or32rm_projection9
    cmpq $10, %rdx
    je .Lmemory_or32rm_projection10
    cmpq $11, %rdx
    je .Lmemory_or32rm_projection11
    cmpq $12, %rdx
    je .Lmemory_or32rm_projection12
    cmpq $13, %rdx
    je .Lmemory_or32rm_projection13
    cmpq $14, %rdx
    je .Lmemory_or32rm_projection14
    cmpq $15, %rdx
    je .Lmemory_or32rm_projection15
    cmpq $16, %rdx
    je .Lmemory_or32rm_projection16
    cmpq $17, %rdx
    je .Lmemory_or32rm_projection17
    cmpq $18, %rdx
    je .Lmemory_or32rm_projection18
    cmpq $19, %rdx
    je .Lmemory_or32rm_projection19
    cmpq $20, %rdx
    je .Lmemory_or32rm_projection20
    movq 168(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection0:
    movq 0(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection1:
    movq 8(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection2:
    movq 16(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection3:
    movq 24(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection4:
    movq 32(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection5:
    movq 40(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection6:
    movq 48(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection7:
    movq 56(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection8:
    movq 64(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection9:
    movq 72(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection10:
    movq 80(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection11:
    movq 88(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection12:
    movq 96(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection13:
    movq 104(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection14:
    movq 112(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection15:
    movq 120(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection16:
    movq 128(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection17:
    movq 136(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection18:
    movq 144(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection19:
    movq 152(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_projection20:
    movq 160(%rsp), %rax
    jmp .Lmemory_or32rm_return
.Lmemory_or32rm_return:
    addq $240, %rsp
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
.data
    .p2align 3
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_or32rm_data:
    .quad 0
    .quad 0x5a4938271605efde
.section .rdata,"dr"
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_or32rm_ro16:
    .quad 0xdeadbeef00000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_or32rm_ro17:
    .quad 0xdeadbeef00000001
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_or32rm_ro18:
    .quad 0xdeadbeef80000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_or32rm_ro19:
    .quad 0xdeadbeef00000001
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_or32rm_ro20:
    .quad 0xdeadbeef00000000
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_or32rm_ro21:
    .quad 0xdeadbeefffffffff
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_or32rm_ro22:
    .quad 0xdeadbeef00000003
    .quad 0x5a4938271605efde
    .quad 0xa5b6c7d8e9fa1021
.Lmemory_or32rm_ro23:
    .quad 0xdeadbeef12340000
    .quad 0x5a4938271605efde
.text
