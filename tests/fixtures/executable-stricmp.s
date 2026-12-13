# The saved ordinary function address is only ever compared as data.
.text
.globl entry, direct_site, register_site
.macro check_error expected
    callq *__imp__errno(%rip)
    movl (%rax), %edx
    cmpl $\expected, %edx
    jne failed
    callq *__imp_GetLastError(%rip)
    cmpl $901, %eax
    jne failed
.endm

.macro check_saved
    movq 56(%rsp), %rax
    movq __imp__stricmp(%rip), %rdx
    cmpq %rdx, %rax
    jne failed
.endm

.seh_proc entry
entry:
    pushq %rbx
    .seh_pushreg %rbx
    subq $80, %rsp
    .seh_stackalloc 80
    .seh_endprologue
    movl $901, %ecx
    callq *__imp_SetLastError(%rip)
    callq *__imp__errno(%rip)
    movl $65, (%rax)

    # Direct IAT, read-only image versus stack. Fold the first byte and
    # compare the high bytes unsigned. Consume every bit of EAX.
    movl $0xff61, 40(%rsp)
    leaq text(%rip), %rcx
    leaq 40(%rsp), %rdx
direct_site:
    callq *__imp__stricmp(%rip)
    cmpl $-127, %eax
    jne failed
    check_error 65

    movl $4, %ecx
    callq *__imp_malloc(%rip)
    testq %rax, %rax
    je failed
    movq %rax, %rbx
    movl $0x8061, (%rbx)
    movq %rbx, %rcx
    leaq text(%rip), %rdx
    movq __imp__stricmp(%rip), %rax
    movq %rax, 56(%rsp)
register_site:
    callq *%rax
    testl %eax, %eax
    jne failed
    check_saved
    check_error 65
    movq %rbx, %rcx
    callq *__imp_free(%rip)

    # Read the errno cell as "A", then let the null path change those same bytes.
    callq *__imp__errno(%rip)
    movq %rax, %rcx
    leaq single(%rip), %rdx
    callq *__imp__stricmp(%rip)
    testl %eax, %eax
    jne failed
    check_error 65
    callq *__imp__errno(%rip)
    movq %rax, %rdx
    xorl %ecx, %ecx
    movq __imp__stricmp(%rip), %rax
    movq %rax, 56(%rsp)
    callq *%rax
    cmpl $0x7fffffff, %eax
    jne failed
    check_saved
    check_error 22

    # An actual checked output replacing the save must be visible to the same read.
    movq __imp_GetLastError(%rip), %rax
    movq %rax, 48(%rsp)
    leaq 56(%rsp), %rcx
    leaq 48(%rsp), %rdx
    movl $8, %r8d
    callq *__imp_memcpy(%rip)
    movq 56(%rsp), %rax
    movq __imp_GetLastError(%rip), %rdx
    cmpq %rdx, %rax
    jne failed
    movq __imp__stricmp(%rip), %rdx
    cmpq %rdx, %rax
    je failed
    movl $42, %eax
    jmp done
failed:
    movl $1, %eax
done:
    addq $80, %rsp
    popq %rbx
    retq
.seh_endproc

.section .rdata,"dr"
text: .byte 65, 128, 0
single: .asciz "a"
