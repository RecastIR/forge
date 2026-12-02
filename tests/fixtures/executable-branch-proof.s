.text
.globl entry, bounds, after_load, guard, dead_call, bad, bad_site, end_cell, writable_cell
.globl partial, flags, alternate, changing, resumed, dispatch, independent, shared, budget, fault
.seh_proc entry
entry:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    call prefix
bounds:
    movq end_cell(%rip), %rax
after_load:
    movq start_cell(%rip), %rdx
    movl $30, suffix_input(%rip)
    subq %rdx, %rax
    cmpq $7, %rax
guard:
    jle finish
dead_call:
    call prefix
    call *__imp_GetLastError(%rip)
    call bad
finish:
    movl marker(%rip), %eax
    addl suffix_input(%rip), %eax
    addq $40, %rsp
    retq
.seh_endproc
.seh_proc prefix
prefix:
    .seh_endprologue
    movl $12, marker(%rip)
    retq
.seh_endproc

.seh_proc bad
bad:
    .seh_endprologue
bad_site:
    call *%r10
    retq
.seh_endproc

# A single reference execution checks both dispositions, wrapping arithmetic,
# 32-bit zero extension, and signed overflow in the CMP consumed by JLE.
.globl boundaries
.seh_proc boundaries
boundaries:
    .seh_endprologue
    leaq anchor+7(%rip), %rax
    movq start_cell(%rip), %r8
    subq %r8, %rax
    cmpq $7, %rax
    jle seven
    call bad
seven:
    leaq anchor+8(%rip), %rax
    movq start_cell(%rip), %r8
    subq %r8, %rax
    cmpq $7, %rax
    jle wrong
    movl $0, %eax
    subl $1, %eax
    cmpl $7, %eax
    jle negative
wrong:
    call bad
negative:
    movl $-1, %eax
    cmpq $7, %rax
    jle wrong
    movabsq $0x8000000000000000, %rax
    cmpq $7, %rax
    jle overflow
    call bad
overflow:
    movl $42, %eax
    retq
.seh_endproc

.macro rejected name
.seh_proc \name
\name:
    .seh_endprologue
.endm
.macro guard_bad
    cmpq $7, %rax
    jle 1f
    call bad
1:  retq
    .seh_endproc
.endm

rejected partial
    movq $0, %rax
    movb $9, %al
    guard_bad

rejected flags
    movq $0, %rax
    cmpq $7, %rax
    testl %ecx, %ecx
    jle 1f
    call bad
1:  retq
.seh_endproc

rejected alternate
    testl %ecx, %ecx
    jne 1f
    movq $0, %rax
2:  cmpq $7, %rax
    jle 3f
    call bad
3:  retq
1:  movq $9, %rax
    jmp 2b
.seh_endproc

rejected changing
    movq $0, %rax
1:  cmpq $7, %rax
    jle 2f
    call bad
2:  incq %rax
    jmp 1b
.seh_endproc

rejected resumed
    testl %ecx, %ecx
    jne 1f
    movq $0, %rax
2:  cmpq $7, %rax
    jle 3f
    call bad
3:  retq
1:  call prefix
    movq $9, %rax
    jmp 2b
.seh_endproc

rejected dispatch
    testl %ecx, %ecx
    jne 1f
    movq $0, %rax
case_compare:
    cmpq $7, %rax
    jle case_exit
    call bad
case_exit:
    retq
1:  cmpl $1, %ecx
    ja case_exit
    movl %ecx, %eax
    leaq targets(%rip), %r8
    movslq (%r8,%rax,4), %rax
    addq %r8, %rax
    jmp *%rax
.seh_endproc

rejected independent
    call entry
    call bad
    retq
.seh_endproc

rejected shared
    movq $0, %rax
    call shared_guard
    movq $8, %rax
    call shared_guard
    retq
.seh_endproc
rejected shared_guard
    guard_bad

rejected budget
    movq $0, %rax
    .rept 32
    nop
    .endr
    guard_bad

rejected fault
    movq $1, %rcx
    movl (%rcx), %ecx
    movq end_cell(%rip), %rax
    movq start_cell(%rip), %rdx
    subq %rdx, %rax
    cmpq $7, %rax
    jle 1f
    call bad
1:  movl $42, %eax
    retq
.seh_endproc

.section .rdata,"dr"
.p2align 3
end_cell: .quad anchor
start_cell: .quad anchor
anchor: .space 16
targets: .long case_compare-targets, case_exit-targets
.data
.p2align 3
writable_cell: .quad anchor
marker: .long 0
suffix_input: .long 0
