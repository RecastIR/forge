.text
.globl entry

.macro index slot
    # Indices consume the low DWORD even with a fully widened caller value.
    movabsq $0xfedcba9800000000, %rcx
    movl \slot, %eax
    orq %rax, %rcx
.endm

.macro lookup
.ifdef register_import
    callq read_slot
.else
    callq *__imp_TlsGetValue(%rip)
.endif
.endm

.macro read slot, value, failure
    movl $903, %ecx
    callq *__imp_SetLastError(%rip)
    index \slot
    lookup
    movabsq $\value, %rdx
    cmpq %rdx, %rax
    jne \failure
    callq *__imp_GetLastError(%rip)
    testl %eax, %eax
    jne \failure
.endm

.macro put slot, value, failure
    index \slot
    movabsq $\value, %rdx
    callq *__imp_TlsSetValue(%rip)
    testl %eax, %eax
    je \failure
.endm

.macro release slot
    index \slot
.ifdef register_import
    callq release_slot
.else
    callq *__imp_TlsFree(%rip)
.endif
    testl %eax, %eax
    je failed
.endm

first_value = 0xfedcba9876543210
second_value = 0x12345678abcdef05
replacement = 0x8040201008040201

.seh_proc entry
entry:
    pushq %rbx
    .seh_pushreg %rbx
    pushq %rsi
    .seh_pushreg %rsi
    pushq %rdi
    .seh_pushreg %rdi
    pushq %r12
    .seh_pushreg %r12
    subq $56, %rsp
    .seh_stackalloc 56
    .seh_endprologue
    movq %rsp, 40(%rsp)
    movq $91, 48(%rsp)
    movl $73, %r12d

    callq *__imp_TlsAlloc(%rip)
    cmpl $-1, %eax
    je failed
    movl %eax, %ebx
    movl %eax, first_slot(%rip)
    callq *__imp_TlsAlloc(%rip)
    cmpl $-1, %eax
    je failed
    cmpl %ebx, %eax
    je failed
    movl %eax, %esi
    movl %eax, second_slot(%rip)
    read %ebx, 0, failed
    read %esi, 0, failed

    movl $903, %ecx
    callq *__imp_SetLastError(%rip)
    index $1088
    lookup
    testq %rax, %rax
    jne failed
    callq *__imp_GetLastError(%rip)
    cmpl $87, %eax
    jne failed

    put %ebx, first_value, failed
    put %esi, second_value, failed

    leaq first(%rip), %rcx
    leaq last(%rip), %rdx
    callq *__imp__initterm(%rip)
    cmpl $1, visited(%rip)
    jne failed
    cmpl first_slot(%rip), %ebx
    jne failed
    cmpl second_slot(%rip), %esi
    jne failed
    read %ebx, replacement, failed
    read %esi, 0, failed

    movl $8, %ecx
    callq *__imp_malloc(%rip)
    testq %rax, %rax
    je failed
    movq %rax, %rdi
    movq $37, (%rdi)
    index %esi
    movq %rdi, %rdx
    callq *__imp_TlsSetValue(%rip)
    testl %eax, %eax
    je failed
    index %esi
    lookup
    cmpq %rdi, %rax
    jne failed
    cmpq $37, (%rax)
    jne failed
    release %esi
    cmpq $37, (%rdi)
    jne failed
    movq %rdi, %rcx
    callq *__imp_free(%rip)
    release %ebx

    movq 40(%rsp), %rax
    cmpq %rsp, %rax
    jne failed
    cmpq $91, 48(%rsp)
    jne failed
    cmpl $73, %r12d
    jne failed
    movl $42, %eax
    jmp done
failed:
    movl $1, %eax
done:
    addq $56, %rsp
    popq %r12
    popq %rdi
    popq %rsi
    popq %rbx
    retq
.seh_endproc

.seh_proc initializer
initializer:
    pushq %rbx
    .seh_pushreg %rbx
    subq $48, %rsp
    .seh_stackalloc 48
    .seh_endprologue
    movl $29, %ebx
    movq %rsp, 32(%rsp)
    movq $37, 40(%rsp)
    read first_slot(%rip), first_value, callback_done
    read second_slot(%rip), second_value, callback_done
    put first_slot(%rip), replacement, callback_done
    put second_slot(%rip), 0, callback_done
    movq 32(%rsp), %rax
    cmpq %rsp, %rax
    jne callback_done
    cmpq $37, 40(%rsp)
    jne callback_done
    cmpl $29, %ebx
    jne callback_done
    incl visited(%rip)
callback_done:
    addq $48, %rsp
    popq %rbx
    retq
.seh_endproc

.ifdef register_import
.macro adapter name, service
.globl \name
.seh_proc \name
\name:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    callq *__imp_\service(%rip)
    addq $40, %rsp
    retq
.seh_endproc
.endm

adapter allocate_slot, TlsAlloc
adapter store_slot, TlsSetValue
adapter lookup_slot, TlsGetValue

.globl read_slot, register_load, register_call
.seh_proc read_slot
read_slot:
    pushq %rbp
    .seh_pushreg %rbp
    subq $32, %rsp
    .seh_stackalloc 32
    .seh_endprologue
register_load:
    movq __imp_TlsGetValue(%rip), %rbp
register_call:
    callq *%rbp
    addq $32, %rsp
    popq %rbp
    retq
.seh_endproc

.globl release_slot, free_tail
.seh_proc release_slot
release_slot:
    pushq %rbx
    .seh_pushreg %rbx
    subq $32, %rsp
    .seh_stackalloc 32
    .seh_endprologue
    movq %rcx, %rbx
    movq %rbx, %rcx
    addq $32, %rsp
    popq %rbx
free_tail:
    rex64 jmp *__imp_TlsFree(%rip)
.seh_endproc
.endif

.section .CRT,"dw"
.p2align 3
first: .quad initializer
last:
.data
.p2align 2
first_slot: .long -1
second_slot: .long -1
visited: .long 0
