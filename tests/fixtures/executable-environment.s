# Each row stores a seed, EAX, immediate GetLastError, and 24 guarded bytes.
.data
rows:
.irp id, 0,1,2,3,4,5,6
    .long 0x53100000 + \id, -1, -1
    .fill 24, 1, 0xa5
.endr
length = . - rows

.section .rdata,"dr"
key:     .short 102,111,114,103,101,95,97,50,0  # forge_a2
missing: .short 65,66,83,69,78,84,0            # ABSENT
empty:   .short 69,77,80,84,89,0                # EMPTY

.text
.macro observe id, name, capacity
    movl rows+36*\id(%rip), %ecx
    callq *__imp_SetLastError(%rip)
    leaq \name(%rip), %rcx
.if \capacity
    leaq rows+36*\id+16(%rip), %rdx
.else
    xorl %edx, %edx
.endif
    movabsq $(0x1234567800000000 + \capacity), %r8
    callq *__imp_GetEnvironmentVariableW(%rip)
    movl %eax, rows+36*\id+4(%rip)
    callq *__imp_GetLastError(%rip)
    movl %eax, rows+36*\id+8(%rip)
.endm

.globl entry
.seh_proc entry
entry:
    subq $56, %rsp
    .seh_stackalloc 56
    .seh_endprologue
    observe 0, key, 0
    observe 1, key, 3
    observe 2, key, 4
    observe 3, key, 8
    observe 4, missing, 8
    observe 5, empty, 0
    observe 6, empty, 1

    movl $-11, %ecx
    callq *__imp_GetStdHandle(%rip)
    movq %rax, %rcx
    leaq rows(%rip), %rdx
    movl $length, %r8d
    leaq 40(%rsp), %r9
    movq $0, 32(%rsp)
    callq *__imp_WriteFile(%rip)
    testl %eax, %eax
    je failed
    cmpl $length, 40(%rsp)
    jne failed
    xorl %eax, %eax
    jmp done
failed:
    movl $1, %eax
done:
    addq $56, %rsp
    retq
.seh_endproc
