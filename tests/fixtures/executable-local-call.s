.text
.globl entry, load_cell, invoke, resume, accessor, nested, cell
.seh_proc entry
entry:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    # prior
    movl $7, other(%rip)
    movl $2, %ecx
load_cell:
    movq cell(%rip), %rax
    # between
invoke:
    callq *%rax
resume:
    # later
    addq $40, %rsp
    retq
.seh_endproc

.seh_proc accessor
accessor:
    pushq %rbx
    .seh_pushreg %rbx
    subq $32, %rsp
    .seh_stackalloc 32
    .seh_endprologue
    movl %ecx, %ebx
nested:
    callq __iob_func
    addq %rbx, %rax
    addq $32, %rsp
    popq %rbx
    retq
.seh_endproc

.data
.p2align 3
other:
    .quad 0
cell:
    .quad accessor
    .quad 0
