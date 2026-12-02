# Copy argv[1], then replace that vector element with argv[2].
.text
.globl entry
.seh_proc entry
entry:
    subq $104, %rsp
    .seh_stackalloc 104
    .seh_endprologue
    leaq 40(%rsp), %rcx
    leaq 48(%rsp), %rdx
    leaq 56(%rsp), %r8
    xorl %r9d, %r9d
    movl $0, 96(%rsp)
    leaq 96(%rsp), %rax
    movq %rax, 32(%rsp)
    callq *__imp___getmainargs(%rip)
    testl %eax, %eax
    jne .Lbad
    cmpl $3, 40(%rsp)
    jne .Lbad
    movq 48(%rsp), %rdx
    movq 8(%rdx), %rcx
    movq %rcx, 64(%rsp)
    callq *__imp_strlen(%rip)
    incq %rax
    movq %rax, 72(%rsp)
    movq %rax, %rcx
    callq *__imp_malloc(%rip)
    testq %rax, %rax
    je .Lbad
    movq %rax, allocated(%rip)
    movq 72(%rsp), %r8
    movb $0x7f, -1(%rax,%r8)
    movq 48(%rsp), %rdx
    movq 8(%rdx), %rdx
    movq allocated(%rip), %rcx
    callq *__imp_memcpy(%rip)
    movq %rax, copied(%rip)
    movq copied(%rip), %rdx
    movq allocated(%rip), %r9
    cmpq %r9, %rdx
    jne .Lfree_bad
    movq 64(%rsp), %r8
    xorl %ecx, %ecx
.Lbyte:
    movzbl (%r8,%rcx), %eax
    movzbl (%rdx,%rcx), %r9d
    cmpl %r9d, %eax
    jne .Lfree_bad
    incq %rcx
    movq 72(%rsp), %r9
    cmpq %r9, %rcx
    jb .Lbyte

    movq 48(%rsp), %rdx
    movq 16(%rdx), %rcx
    movzbl (%rcx), %eax
    movl %eax, 80(%rsp)
    movq %rcx, 8(%rdx)
    callq *__imp_strlen(%rip)
    movq %rax, 88(%rsp)
    movq 48(%rsp), %rdx
    movq 8(%rdx), %rcx
    movzbl (%rcx), %eax
    movl 80(%rsp), %edx
    cmpl %edx, %eax
    jne .Lfree_bad
    callq *__imp_strlen(%rip)
    movq 88(%rsp), %rdx
    cmpq %rdx, %rax
    jne .Lfree_bad
    movq 48(%rsp), %rdx
    movq 8(%rdx), %rcx
    callq tail_length
    movq 88(%rsp), %rdx
    cmpq %rdx, %rax
    jne .Lfree_bad

    movq copied(%rip), %rcx
    callq *__imp_free(%rip)
    movl $42, %eax
    jmp .Ldone
.Lfree_bad:
    movq allocated(%rip), %rcx
    callq *__imp_free(%rip)
.Lbad:
    movl $1, %eax
.Ldone:
    addq $104, %rsp
    retq
.seh_endproc

.seh_proc tail_length
tail_length:
    .seh_endprologue
    jmp strlen
.seh_endproc

.data
.p2align 3
allocated: .quad 0
copied: .quad 0
