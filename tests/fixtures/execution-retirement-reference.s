# Independent Windows/Wine observation of an unchanged retirement fixture body.
# generate.py selects the call target and links the original COFF object.
# The existing process-exit wrapper passes this observer's status to ExitProcess.
.text
.globl retirement_reference
.seh_proc retirement_reference
retirement_reference:
    subq $56, %rsp
    .seh_stackalloc 56
    .seh_endprologue

    xorl %ecx, %ecx
    callq *__imp_SetLastError(%rip)
    callq *__imp_GetLastError(%rip)
    movl %eax, %eax
    movq %rax, retirement_observation+40(%rip)
    leaq payload(%rip), %rcx
    xorl %edx, %edx
    movq %rcx, retirement_observation+24(%rip)
    movq %rdx, retirement_observation+32(%rip)
    movq (%rcx), %r10
    movq %r10, retirement_observation+48(%rip)
    callq {target}

    # Preserve every observed value before any output service can change it.
    movq %rax, retirement_observation+8(%rip)
    callq *__imp_GetLastError(%rip)
    movl %eax, %eax
    movq %rax, retirement_observation+16(%rip)
.irp offset, 0, 8, 16, 24, 32, 40, 48, 56
    movq effects+\offset(%rip), %r10
    movq %r10, retirement_observation+56+\offset(%rip)
.endr

    movl $-11, %ecx
    callq *__imp_GetStdHandle(%rip)
    movq %rax, %rcx
    leaq retirement_observation(%rip), %rdx
    movl $120, %r8d
    leaq 40(%rsp), %r9
    movl $0, 40(%rsp)
    movq $0, 32(%rsp)
    callq *__imp_WriteFile(%rip)
    testl %eax, %eax
    je output_failure
    cmpl $120, 40(%rsp)
    jne output_failure
    xorl %eax, %eax
    jmp done
output_failure:
    movl $1, %eax
done:
    addq $56, %rsp
    retq
.seh_endproc

.data
.p2align 3
retirement_observation:
    .ascii "EX2B1REF"
    # Return, last error, input address/count/last error/value, then effects[8].
    .quad 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
