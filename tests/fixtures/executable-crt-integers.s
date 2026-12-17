# Windows x64 managed entry. Check EAX before another call and both full guest VAs.
.text
.globl entry
.seh_proc entry
entry:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    leaq margin(%rip), %rcx
    callq *__imp_atoi(%rip)
    cmpl $-1, %eax
    jne failed

    leaq signed_text(%rip), %rcx
    leaq 32(%rsp), %rdx
    xorl %r8d, %r8d
    callq *__imp_strtol(%rip)
    cmpl $-42, %eax
    jne failed
    movq 32(%rsp), %rax
    leaq signed_end(%rip), %rdx
    cmpq %rdx, %rax
    jne failed

    leaq unsigned_text(%rip), %rcx
    leaq 32(%rsp), %rdx
    movl $10, %r8d
    callq *__imp_strtoul(%rip)
    cmpl $-1, %eax
    jne failed
    movq 32(%rsp), %rax
    leaq unsigned_end(%rip), %rdx
    cmpq %rdx, %rax
    jne failed
    movl $42, %eax
    jmp done
failed:
    movl $1, %eax
done:
    addq $40, %rsp
    retq
.seh_endproc

.section .rdata,"dr"
margin: .asciz "-1"
signed_text: .ascii "  -0x2a"
signed_end: .asciz "!"
unsigned_text: .ascii "4294967295"
unsigned_end: .asciz "x"
