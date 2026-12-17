# Observe legacy __argv with command-line arguments "a b" and "".
# Keep addresses local to this process. Emit equality flags even when the DLL
# disagrees with Forge about whether the returned vector is the global one.
.text
.globl entry
.macro arguments row, status
    leaq 40(%rsp), %rcx
    leaq 48(%rsp), %rdx
    leaq 56(%rsp), %r8
    xorl %r9d, %r9d
    movl $0, 44(%rsp)
    leaq 44(%rsp), %rax
    movq %rax, 32(%rsp)
    callq *__imp___getmainargs(%rip)
    movl %eax, record+\status(%rip)
    testl %eax, %eax
    jne .Lreport
    movl 40(%rsp), %eax
    movl %eax, record+\row(%rip)
    cmpl $3, %eax
    jne .Lreport

    movq __imp___argv(%rip), %rdx
    movq 64(%rsp), %rcx
    cmpq %rcx, %rdx
    sete %al
    movb %al, record+\row+4(%rip)
    movq (%rdx), %r9
    movq 48(%rsp), %r8
    cmpq %r8, %r9
    sete %al
    movb %al, record+\row+5(%rip)
    testq %r9, %r9
    je .Lreport
    testq %r8, %r8
    je .Lreport

    movq 8(%r8), %rcx
    movq 8(%r9), %rdx
    cmpq %rcx, %rdx
    sete %al
    movb %al, record+\row+6(%rip)
    movq 24(%r9), %rax
    testq %rax, %rax
    sete %al
    movb %al, record+\row+7(%rip)
    testq %rcx, %rcx
    je .Lreport
    testq %rdx, %rdx
    je .Lreport
    # A shorter argument must not turn a parsing mismatch into an overread.
    .irp offset, 0, 1, 2
        movzbl \offset(%rcx), %eax
        testl %eax, %eax
        je .Lreport
        movzbl \offset(%rdx), %eax
        testl %eax, %eax
        je .Lreport
    .endr
    movl (%rcx), %eax
    movl %eax, record+\row+8(%rip)
    movl (%rdx), %eax
    movl %eax, record+\row+12(%rip)
.endm

.seh_proc entry
entry:
    subq $104, %rsp
    .seh_stackalloc 104
    .seh_endprologue
    movq __imp___argv(%rip), %rdx
    movq %rdx, 64(%rsp)
    movq (%rdx), %rax
    testq %rax, %rax
    sete %al
    movb %al, record+32(%rip)

    arguments 0, 44
    movq %r8, 72(%rsp)
    movq %rcx, 80(%rsp)
    movq 16(%r9), %rax
    testq %rax, %rax
    je .Lreport
    movzbl (%rax), %eax
    movb %al, record+33(%rip)

    # Mutate the application's four-byte copy, then follow the slot again.
    movl (%rcx), %eax
    movl %eax, record+36(%rip)
    movb $'!', record+36(%rip)
    movq __imp___argv(%rip), %rdx
    movq (%rdx), %rdx
    movq 8(%rdx), %rdx
    movl (%rdx), %eax
    movl %eax, record+40(%rip)

    arguments 16, 48
    movq 72(%rsp), %rax
    cmpq %rax, %r8
    setne %al
    movb %al, record+34(%rip)
    movq 80(%rsp), %rax
    cmpq %rax, %rcx
    setne %al
    movb %al, record+35(%rip)

.Lreport:
    movl $-11, %ecx
    callq *__imp_GetStdHandle(%rip)
    movq %rax, %rcx
    leaq record(%rip), %rdx
    movl $52, %r8d
    leaq 88(%rsp), %r9
    movq $0, 32(%rsp)
    callq *__imp_WriteFile(%rip)
    testl %eax, %eax
    je .Lfailed
    cmpl $52, 88(%rsp)
    jne .Lfailed
    movl $42, %ecx
    jmp .Lexit
.Lfailed:
    movl $1, %ecx
.Lexit:
    callq *__imp_ExitProcess(%rip)
.seh_endproc

.data
.p2align 2
record: .space 44
    .long -1, -1
