# Bounded calls through a persistent cursor, in the shape GCC emits for a NULL-terminated
# destructor list. Each walk loads a writable cell, calls each nonzero slot and stores the
# advanced cell after every returning call. `check` covers empty, singleton, duplicate-target
# and executable-section lists, re-invokes walkers, and lets callees move the cursor, replace
# a later slot and insert an earlier NULL. `entry` writes the visit trace `1233` and exits 42.
# Integration tests patch roots, cells and slots for the rejection and fault cases.
.text
.macro proc name
.globl \name
.seh_proc \name
\name:
    subq $56, %rsp
    .seh_stackalloc 56
    .seh_endprologue
.endm
.macro finish
    addq $56, %rsp
    retq
.seh_endproc
.endm

proc entry
    call check
    cmpl $42, %eax
    jne entry_done
    movl $-11, %ecx
    call GetStdHandle
    movq %rax, %rcx
    leaq trace(%rip), %rdx
    movl $4, %r8d
    leaq 48(%rsp), %r9
    movq $0, 32(%rsp)
    call WriteFile
    cmpl $4, 48(%rsp)
    jne failed
    movl $42, %eax
    jmp entry_done
failed:
    movl $8, %eax
entry_done:
    finish

proc check
    call repeat_walk
    call empty_walk
    call single_walk
    call many_walk
    call many_walk
    call single_walk
    call text_walk
    call text_walk
    call text_empty_walk
    movl repeats(%rip), %eax
    cmpl $1025, %eax
    jne check_failed
    cmpl $1, singles(%rip)
    jne check_failed
    cmpl $4, visits(%rip)
    jne check_failed
    cmpl $1, texts(%rip)
    jne check_failed
    leaq text_end(%rip), %rax
    movq text_cell(%rip), %rdx
    cmpq %rax, %rdx
    jne check_failed
    movl trace(%rip), %eax
    cmpl $0x33333231, %eax
    jne check_failed
    leaq slots+40(%rip), %rax
    movq many_cell(%rip), %rdx
    cmpq %rax, %rdx
    jne check_failed
    movl $42, %eax
    jmp check_done
check_failed:
    movl $9, %eax
check_done:
    finish

.macro walk name
\name\()_source:
    movq \name\()_cell(%rip), %rax
\name\()_load:
    movq (%rax), %rax
    testq %rax, %rax
    je .Ldone\@
    nopl (%rax,%rax)
\name\()_site:
    callq *%rax
    movq \name\()_cell(%rip), %rax
    leaq 8(%rax), %rdx
\name\()_next:
    movq 8(%rax), %rax
    movq %rdx, \name\()_cell(%rip)
    testq %rax, %rax
    jne \name\()_site
.Ldone\@:
.endm

proc empty_walk
    walk empty
    finish
proc single_walk
    walk single
    finish
proc repeat_walk
    walk repeat
    finish
proc repeat_callback
    addl $1, repeats(%rip)
    movl repeats(%rip), %eax
    cmpl $1025, %eax
    je repeat_done
    # Its next effective address is the first slot, even though this stored
    # cursor temporarily designates the preceding qword.
    leaq repeat_slots-8(%rip), %rax
    movq %rax, repeat_cell(%rip)
repeat_done:
    finish
proc many_walk
    walk many
    finish

# These lists mirror a destructor list in immutable executable bytes. The empty walk
# starts at the shared terminator, which ends the section.
proc text_walk
    walk text
    finish
proc text_empty_walk
    walk text_empty
    finish
proc text_callback
    addl $1, texts(%rip)
    finish

# The alternate branch becomes reachable after a returning helper. Tests redirect
# the jump into the guarded sequence to exercise completed-CFG validation.
proc late_walk
    testl %ecx, %ecx
    je late_source
    call append
late_edge:
    jmp late_done
    walk late
late_done:
    finish

.macro mark digit
    movl visits(%rip), %ecx
    andl $7, %ecx
    leaq trace(%rip), %rax
    movb $\digit, (%rax,%rcx)
    addl $1, visits(%rip)
.endm

proc changer
    mark 49
    leaq slots+8(%rip), %rax
    movq %rax, many_cell(%rip)
    finish
proc writer
    mark 50
    leaq append(%rip), %rax
    movq %rax, slots+24(%rip)
    movq $0, slots+40(%rip)
    finish
proc append
    mark 51
    finish
proc unexpected
    mark 88
    finish

# Tests install this callee in the first slot. Its store succeeds; the next load faults.
proc bad_changer
    leaq slots+9(%rip), %rax
    movq %rax, many_cell(%rip)
    finish

# An inferable leaf without an unwind record.
.globl single_callback
single_callback:
    addl $1, singles(%rip)
    retq

proc corrupt_empty
    leaq append(%rip), %rax
    movq %rax, empty_slot(%rip)
    call empty_walk
    finish

proc replace_end
    leaq single_callback(%rip), %rax
    movq %rax, single_slots+8(%rip)
    call single_walk
    finish

proc wrong_target
    call single_walk
    leaq single_callback(%rip), %rax
    movq %rax, slots(%rip)
    call many_walk
    finish

proc wide_target
    movabsq $0x100000000, %rcx
    movq slots(%rip), %rax
    addq %rcx, %rax
    movq %rax, slots(%rip)
    call many_walk
    finish

.macro bad_cursor name, disp
proc \name
    leaq slots+\disp(%rip), %rax
    movq %rax, many_cell(%rip)
    call many_walk
    finish
.endm
bad_cursor misaligned, 1
bad_cursor outside, 64

proc null_cursor
    movq $0, many_cell(%rip)
    call many_walk
    finish
proc terminal
    movq $1, single_cell(%rip)
    movl $57, %ecx
    call ExitProcess
.seh_endproc
proc faulting
    movq $1, single_cell(%rip)
    movl $1, %eax
    movq (%rax), %rax
    finish

.data
.p2align 3
repeat_cell: .quad repeat_slots
repeat_slots: .quad repeat_callback, 0
empty_cell: .quad empty_slot
single_cell: .quad single_slots
many_cell: .quad slots
late_cell: .quad single_slots
text_cell: .quad text_slots
text_empty_cell: .quad text_end
empty_slot: .quad 0
single_slots: .quad single_callback, 0, 0
slots: .quad changer, unexpected, writer, unexpected, append, append, unexpected, 0, 0
visits: .long 0
singles: .long 0
trace: .space 8
repeats: .long 0
texts: .long 0
.section .xlist,"xr"
.p2align 3
    .quad -1
text_slots: .quad text_callback
text_end: .quad 0
.section .ztail,"bw"
.p2align 3
zero_tail: .space 8
.globl many_source, many_site, many_load, many_next, many_cell, single_cell
.globl single_slots, single_site, empty_cell, empty_slot, empty_site, empty_load, slots
.globl zero_tail, late_edge, late_load, late_site, late_source, late_next, late_cell
.globl text_cell, text_empty_cell, text_slots, text_end, text_site, text_empty_site
.globl text_load, text_next, text_empty_load


.ifdef budget_cases
.text
proc budget
    walk budget_a
    walk budget_b
    walk budget_c
    walk budget_d
    walk budget_extra
    movl $42, %eax
    finish
.data
.p2align 3
.globl budget_first, budget_a_cell, budget_extra_cell, budget_extra_site, budget_a_site
budget_a_cell: .quad budget_first
budget_b_cell: .quad budget_first
budget_c_cell: .quad budget_first
budget_d_cell: .quad budget_first
budget_extra_cell: .quad budget_end
    .quad single_callback
budget_first:
.rept 1024
    .quad single_callback
.endr
budget_end: .quad 0
.endif
