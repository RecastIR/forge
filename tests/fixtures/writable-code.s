# Executable-content stability (MEM.G10). Roots live in .text. Every guest target that a
# root reaches lives in .wcode, a separate read-execute section that tests mark writable.
.text
.globl entry
entry:
    retq

.macro root name
    .globl \name
    .seh_proc \name
\name:
    .section .drectve
    .ascii " -export:\name"
    .text
.endm

root call_callee
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    callq wc_callee
    addq $40, %rsp
    retq
    .seh_endproc

root call_leaf
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    callq wc_leaf
    addq $40, %rsp
    retq
    .seh_endproc

root call_lea
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    leaq wc_lea_target(%rip), %rax
    callq *%rax
    addq $40, %rsp
    retq
    .seh_endproc

root call_cell
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    movq wc_cell_ref(%rip), %rax
    movq (%rax), %rax
    testq %rax, %rax
    je 1f
    callq *%rax
1:
    addq $40, %rsp
    retq
    .seh_endproc

root tail_jump
    .seh_endprologue
    jmp wc_tail
    .seh_endproc

# Ordinary mutable data adjacent to the code stays supported.
root write_data
    .seh_endprologue
    movl %ecx, counter(%rip)
    movl counter(%rip), %eax
    retq
    .seh_endproc

# Exports name the .wcode targets for tests. They do not make a target a recovery root.
.macro target name
    .section .drectve
    .ascii " -export:\name"
    .section .wcode,"xr"
    .globl \name
.endm

target wc_root
.seh_proc wc_root
wc_root:
    .seh_endprologue
    movl $40, %eax
    retq
.seh_endproc

target wc_callee
.seh_proc wc_callee
wc_callee:
    .seh_endprologue
    movl $41, %eax
    retq
.seh_endproc

target wc_lea_target
.seh_proc wc_lea_target
wc_lea_target:
    .seh_endprologue
    movl $42, %eax
    retq
.seh_endproc

target wc_cell_target
.seh_proc wc_cell_target
wc_cell_target:
    .seh_endprologue
    movl $43, %eax
    retq
.seh_endproc

target wc_tail
.seh_proc wc_tail
wc_tail:
    .seh_endprologue
    movl $44, %eax
    retq
.seh_endproc

# No unwind record: recovery infers this leaf from the call in call_leaf.
target wc_leaf
.p2align 4
wc_leaf:
    movl $45, %eax
    retq

.section .rdata,"dr"
.p2align 3
wc_cell_ref: .quad wc_cell
wc_cell: .quad wc_cell_target

.data
.p2align 3
counter:
    .long 0
