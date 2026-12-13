.text
.globl entry
.seh_proc entry
entry:
    .seh_endprologue
    cmpl $2, %ecx
    ja .Loutside
    movl %ecx, %eax
    leaq .Lsmall(%rip), %r8
    movslq (%r8,%rax,4), %rax
    addq %r8, %rax
    jmp *%rax
.Lcarry:
    movq %rdx, %rax
    adcq $0, %rax
    ret
.Lother:
    ret  # RAX is the actual runtime target VA.
.Loutside:
    movq $-91, %rax
    ret
    .byte 0x0f  # Unreachable truncated encoding for the invalid table-entry test.
.seh_endproc
.section .jtab,"dr"
.Lsmall:
    .long .Lcarry-.Lsmall, .Lother-.Lsmall, .Lcarry-.Lsmall
.section .jtfix,"dr"
.quad entry

.text
.globl width_paths
.seh_proc width_paths
width_paths:
    .seh_endprologue
    testq %rdx, %rdx
    je .Lwidth_guard
    cmpl $1, %ecx
    ja .Lwidth_default
    jmp .Lwidth_guard  # The negative fixture redirects only this edge to .Lwidth_base.
.Lwidth_guard:
    cmpl $1, %ecx
    ja .Lwidth_default
    movl %ecx, %ecx
.Lwidth_base:
    leaq .Lwidth_table(%rip), %r8
    movslq (%r8,%rcx,4), %rax
    addq %r8, %rax
    jmp *%rax
.Lwidth_zero:
    movl $11, %eax
    ret
.Lwidth_one:
    movl $22, %eax
    ret
.Lwidth_default:
    movl $33, %eax
    ret
.seh_endproc
.section .rdata,"dr"
.Lwidth_table:
    .long .Lwidth_zero-.Lwidth_table, .Lwidth_one-.Lwidth_table

.text
.globl table_caller
.seh_proc table_caller
table_caller:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    callq entry
    addq $40, %rsp
    ret
.seh_endproc

.text
.globl two_tables
.seh_proc two_tables
two_tables:
    .seh_endprologue
    cmpq $1, %rcx
    ja .Ldone_two
    leaq .Lfirst(%rip), %r8
    movslq (%r8,%rcx,4), %rax
    addq %r8, %rax
    jmp *%rax
.Lsecond_guard:
    cmpq $1, %rdx
    ja .Ldone_two
    leaq .Lsecond(%rip), %r8
    movslq (%r8,%rdx,4), %rax
    addq %r8, %rax
    jmp *%rax
.Lresult:
    movq $77, %rax
    ret
.Ldone_two:
    movq $-19, %rax
    ret
.seh_endproc
.section .jtnest,"dr"
.Lfirst:
    .long .Lsecond_guard-.Lfirst, .Ldone_two-.Lfirst
.Lsecond:
    .long .Lresult-.Lsecond, .Ldone_two-.Lsecond

# Four full tables exhaust the function budget. A test redirects one entry
# in the fourth table to a fifth otherwise unreachable dispatch.
.macro stage n, destination
.text
.Lstage\n:
    cmpq $1023, %rcx
    ja .Lbudget_ret
    leaq .Lbudget\n(%rip), %r8
    movslq (%r8,%rcx,4), %rax
    addq %r8, %rax
    jmp *%rax
.section .jtmax,"dr"
.Lbudget\n:
    .rept 1024
    .long \destination-.Lbudget\n
    .endr
.endm

.text
.globl table_budget
.seh_proc table_budget
table_budget:
    .seh_endprologue
    stage 1, .Lstage2
    stage 2, .Lstage3
    stage 3, .Lstage4
    stage 4, .Lbudget_ret
    stage 5, .Lbudget_ret
.text
.Lbudget_ret:
    movq $53, %rax
    ret
.seh_endproc

.text
.globl case_caller
.seh_proc case_caller
case_caller:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    cmpl $1, %ecx
    ja .Lcase_done
    movl %ecx, %eax
    leaq .Lcase_table(%rip), %r8
    movslq (%r8,%rax,4), %rax
    addq %r8, %rax
    jmp *%rax
.Lcase_call:
    callq .Lcase_leaf
.Lcase_done:
    movl $1, %eax
    addq $40, %rsp
    ret
.seh_endproc
.Lcase_leaf:
    addq %r10, %rax             # R10 is undefined at the only call site.
    ret
.section .jtcall,"dr"
.Lcase_table:
    .long .Lcase_call-.Lcase_table, .Lcase_done-.Lcase_table

# The checked dword is reloaded before RAX is reused for the table address.
.text
.globl frame_switch
.seh_proc frame_switch
frame_switch:
    pushq %rbp
    .seh_pushreg %rbp
    subq $32, %rsp
    .seh_stackalloc 32
    leaq 32(%rsp), %rbp
    .seh_setframe %rbp, 32
    .seh_endprologue
    movl %ecx, -8(%rbp)
    .space 3, 0x90  # Room for a negative control between the guard and reload.
.Lframe_guard:
    cmpl $2, -8(%rbp)
    ja .Lframe_default
    movl -8(%rbp), %eax
    leaq (,%rax,4), %rdx
    leaq .Lframe_table(%rip), %rax
    movl (%rdx,%rax), %eax
    cltq
    leaq .Lframe_table(%rip), %rdx
    addq %rdx, %rax
    jmp *%rax
.Lframe_shared:
    movl $37, %eax
    adcq $0, %rax
    jmp .Lframe_return
.Lframe_one:
    movl $61, %eax
    jmp .Lframe_return
.Lframe_default:
    movl $95, %eax
.Lframe_return:
    addq $32, %rsp
    popq %rbp
    ret
.seh_endproc
.section .jtframe,"dr"
.Lframe_table:
    .long .Lframe_shared-.Lframe_table, .Lframe_one-.Lframe_table, .Lframe_shared-.Lframe_table
.section .drectve
.ascii " -export:frame_switch"

# A nonvolatile address spans a returning call and a table-discovered loop.
.text
.globl held_switch
.seh_proc held_switch
held_switch:
    pushq %rdi
    .seh_pushreg %rdi
    subq $32, %rsp
    .seh_stackalloc 32
    .seh_endprologue
    leaq .Lheld_table(%rip), %rdi
.Lheld_loop:
    callq .Lindex
    cmpl $-1, %eax
    je .Lheld_default
.Lheld_guard:
    cmpl $3, %eax
    ja .Lheld_default
    movl %eax, %eax
    movslq (%rdi,%rax,4), %rax
    addq %rdi, %rax
    jmp *%rax
.Lheld_repeat:
    callq .Lresume
    .space 7, 0x90  # Late incoming definition controls.
    movl $1, %ecx
    jmp .Lheld_loop
.Lheld_shared:
    movl $74, %eax
    jmp .Lheld_return
.Lheld_one:
    movl $17, %eax
    jmp .Lheld_return
.Lheld_default:
    movl $81, %eax
.Lheld_return:
    addq $32, %rsp
    popq %rdi
    ret
.Lheld_long:
    .space 1024, 0x90  # Only the budget control reaches this path.
    jmp .Lheld_loop
.seh_endproc
.seh_proc .Lindex
.Lindex:
    .seh_endprologue
    movq %rcx, %rax  # Keep dirty high bits until the guarded dword copy.
    ret
.seh_endproc
.seh_proc .Lresume
.Lresume:
    .seh_endprologue
    .space 2, 0x90  # A corrupt callee must fail its existing ABI return check.
    ret
.seh_endproc
.section .jtheld,"dr"
.Lheld_table:
    .long .Lheld_shared-.Lheld_table, .Lheld_one-.Lheld_table
    .long .Lheld_shared-.Lheld_table, .Lheld_repeat-.Lheld_table
.section .drectve
.ascii " -export:held_switch"

# The two incoming paths may disagree about the upper half of RAX.
.text
.globl register_switch
.seh_proc register_switch
register_switch:
    .seh_endprologue
    movq %rcx, %rax
    testq %rdx, %rdx
    jne .Lregister_guard
    movl %ecx, %eax
.Lregister_guard:
    cmpl $3, %eax
    ja .Lregister_default
    movl %eax, %eax
    leaq (,%rax,4), %rdx
    leaq .Lregister_table(%rip), %rax
    movl (%rdx,%rax), %eax
    cltq
    leaq .Lregister_table(%rip), %rdx
    addq %rdx, %rax
    jmp *%rax
.Lregister_shared:
    movl $26, %eax
    adcq $0, %rax  # At index 3 CMP clears carry, but ADD sets it.
    ret
.Lregister_va:
    ret
.Lregister_default:
    movl $81, %eax
    ret
.seh_endproc
.section .jtreg,"dr"
.Lregister_table:
    .long .Lregister_shared-.Lregister_table, .Lregister_va-.Lregister_table
    .long .Lregister_default-.Lregister_table, .Lregister_shared-.Lregister_table
.section .drectve
.ascii " -export:register_switch"
