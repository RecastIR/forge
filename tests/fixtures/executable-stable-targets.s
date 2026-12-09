# MEM.G10a: every selected root stays in immutable .text. Tests change only the
# target section's write permission, reaching the specialized downstream gate.
.ifdef infer_target
.set selected_target, inferred_target
.else
.set selected_target, recorded_target
.endif

.macro export name
.globl \name
.section .drectve
.ascii " -export:\name"
.text
.endm

.macro frame name
export \name
.seh_proc \name
\name:
    pushq %rsi
    .seh_pushreg %rsi
    pushq %rbx
    .seh_pushreg %rbx
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
.endm

.macro finish
    movl $99, %eax
    cmpl $1, marker(%rip)
    jne .Lreturn\@
    movl $42, %eax
.Lreturn\@:
    addq $40, %rsp
    popq %rbx
    popq %rsi
    retq
.seh_endproc
.endm

.macro counted name, table
frame \name
    leaq \table(%rip), %rdx
    movq (%rdx), %rax
    movl %eax, %ecx
    cmpl $-1, %eax
    je .Lscan\@
.Lcount\@:
    testl %ecx, %ecx
    je .Ldone\@
    movl %ecx, %eax
    subl $1, %ecx
    leaq (%rdx,%rax,8), %rbx
    subq %rcx, %rax
    leaq -8(%rdx,%rax,8), %rsi
export \name\()_site
\name\()_site:
    callq *(%rbx)
    subq $8, %rbx
    cmpq %rsi, %rbx
    jne \name\()_site
.Ldone\@:
    jmp .Lfinish\@
.Lscan\@:
    xorl %eax, %eax
.Lnext\@:
    leal 1(%rax), %r8d
    movl %eax, %ecx
    cmpq $0, (%rdx,%r8,8)
    movq %r8, %rax
    jne .Lnext\@
    jmp .Lcount\@
.Lfinish\@:
    finish
.endm

counted count_root, count_table
counted sentinel_root, sentinel_table

frame forward_root
    leaq forward_table(%rip), %rbx
    leaq forward_end(%rip), %rsi
    cmpq %rbx, %rsi
    je .Lforward_done
.Lforward_load:
    movq (%rbx), %rax
    testq %rax, %rax
    je .Lforward_next
export forward_root_site
forward_root_site:
    callq *%rax
.Lforward_next:
    addq $8, %rbx
    cmpq %rbx, %rsi
    jne .Lforward_load
.Lforward_done:
    finish

frame cursor_root
    movq cursor_cell(%rip), %rax
    movq (%rax), %rax
    testq %rax, %rax
    je .Lcursor_done
    nopl (%rax,%rax)
export cursor_root_site
cursor_root_site:
    callq *%rax
    movq cursor_cell(%rip), %rax
    leaq 8(%rax), %rdx
    movq 8(%rax), %rax
    movq %rdx, cursor_cell(%rip)
    testq %rax, %rax
    jne cursor_root_site
.Lcursor_done:
    finish

frame initializer_root
    leaq forward_table(%rip), %rcx
    leaq forward_end(%rip), %rdx
export initializer_root_site
initializer_root_site:
    callq *__imp__initterm(%rip)
    finish

frame termination_root
    leaq selected_target(%rip), %rcx
export termination_root_site
termination_root_site:
    callq *__imp__onexit(%rip)
    callq *__imp__cexit(%rip)
    finish

export thunk_call_root
.seh_proc thunk_call_root
thunk_call_root:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
export thunk_call_root_site
thunk_call_root_site:
    callq import_target
    movl $42, %eax
    addq $40, %rsp
    retq
.seh_endproc

export thunk_tail_root
.seh_proc thunk_tail_root
thunk_tail_root:
    .seh_endprologue
export thunk_tail_root_site
thunk_tail_root_site:
    jmp import_target
.seh_endproc

export jump_root
.seh_proc jump_root
jump_root:
    .seh_endprologue
    xorl %ecx, %ecx
    cmpl $0, %ecx
    ja .Ljump_default
    movl %ecx, %eax
    leaq jump_table(%rip), %r8
    movslq (%r8,%rax,4), %rax
    addq %r8, %rax
export jump_root_site
jump_root_site:
    jmp *%rax
export jump_local_target
jump_local_target:
    movl $42, %eax
    retq
.Ljump_default:
    movl $99, %eax
    retq
.seh_endproc

export recorded_target
.section .wcode,"xr"
.p2align 4
.seh_proc recorded_target
recorded_target:
    .seh_endprologue
    addl $1, marker(%rip)
    movl $42, %eax
    retq
.seh_endproc

export inferred_target
.section .wcode,"xr"
.p2align 4
inferred_target:
    addl $1, marker(%rip)
    movl $42, %eax
    retq

export import_target
.section .wthunk,"xr"
import_target:
    jmpq *__imp_GetLastError(%rip)

.data
.p2align 3
count_table:
    .quad 1, selected_target
sentinel_table:
    .quad -1, selected_target, 0
forward_table:
    .quad selected_target
forward_end:
cursor_cell:
    .quad cursor_table
cursor_table:
    .quad selected_target, 0
marker:
    .long 0

.section .rdata,"dr"
jump_table:
.ifdef external_jump
    .long recorded_target-jump_table
.else
    .long jump_local_target-jump_table
.endif
