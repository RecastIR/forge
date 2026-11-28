.text
.globl entry
.seh_proc entry
entry:
    subq $72, %rsp
    .seh_stackalloc 72
    .seh_endprologue
    leaq 40(%rsp), %rcx
    leaq 48(%rsp), %rdx
    leaq 56(%rsp), %r8
    xorl %r9d, %r9d
.ifdef forward_args
.globl argument_value, argc_sentinel, invoke, forward
argument_value:
    leaq newmode(%rip), %rax
    movq %rax, 32(%rsp)
argc_sentinel:
    movl $-1, 40(%rsp)
invoke:
    call forward
    testl %eax, %eax
    jne .Ldone
    cmpl $1, 40(%rsp)
    jne .Ldone
    movl $42, %eax
.else
    movq $0, 32(%rsp)
    call *__imp___getmainargs(%rip)
    testl %eax, %eax
    jne .Ldone
    cmpl $2, 40(%rsp)
    jl .Ldone
    movq 48(%rsp), %rdx
    movq 8(%rdx), %rcx
    call *__imp_strlen(%rip)
.endif
.Ldone:
    addq $72, %rsp
    retq
.seh_endproc

.ifdef forward_args
.seh_proc forward
forward:
    .seh_endprologue
    jmp __getmainargs
.seh_endproc

.section .rdata,"dr"
.p2align 2
newmode: .long 0
.endif
