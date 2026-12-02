.text
.macro mark name
.globl \name
\name:
.endm

.macro proc name
.globl \name
.seh_proc \name
\name:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
.endm

.macro finish
    addq $40, %rsp
    retq
.seh_endproc
.endm

proc selected_marker
    movl $42, %eax
    finish

proc alternate_marker
    movl $19, %eax
    finish

.macro arms name, value
mark \name\()_compare
    cmpl $\value, %edx
mark \name\()_decision
    jne \name\()_alternate
mark \name\()_selected
    call selected_marker
    jmp 1f
mark \name\()_alternate
    call alternate_marker
1:
.endm

.macro predecessors name, padding
proc \name\()_root
mark \name\()_definition
    movl $2, %edx
mark \name\()_call
    call \name\()_helper
    finish

proc \name\()_helper
    # The prologue contributes one edge before the first NOP.
    .rept \padding
    nop
    .endr
    arms \name, 2
    finish
.endm

predecessors pred_at, 255
predecessors pred_over, 256

.macro ancestry name, sites
proc \name\()_root
mark \name\()_call
    call \name\()_wrapper
    finish

proc \name\()_wrapper
mark \name\()_first_definition
    .rept \sites
    movl $2, %edx
    call \name\()_helper
    .endr
    finish

proc \name\()_helper
    arms \name, 2
    finish
.endm

# The root-to-wrapper call contributes the last edge of each ancestry walk.
ancestry ancestry_at, 255
ancestry ancestry_over, 256

proc replay_root
    .irp n, 8, 7, 6, 5, 4, 3, 2, 1, 0
    movl $2, %edx
    call replay_b\n
    .endr
    movl $1, %edx
mark replay_conflict
    call replay_b0
    finish

.macro decision n, next
proc replay_b\n
    cmpl $2, %edx
mark replay_b\n\()_decision
    jne replay_b\n\()_alternate
mark replay_b\n\()_selected
    movl $7, %eax
    jmp 1f
mark replay_b\n\()_alternate
    movl $1, %edx
mark replay_b\n\()_call
    call \next
1:
    finish
.endm

decision 0, replay_b1
decision 1, replay_b2
decision 2, replay_b3
decision 3, replay_b4
decision 4, replay_b5
decision 5, replay_b6
decision 6, replay_b7
decision 7, replay_b8
decision 8, fresh_helper

proc fresh_helper
    arms fresh, 1
    finish

proc fresh_root
    movl $1, %edx
    call fresh_helper
    finish

proc staged_root
    # Publish both marker bodies before scanning staged_helper.
    call selected_marker
    call alternate_marker
mark staged_root_definition
    movl $2, %edx
mark staged_root_call
    call staged_helper
mark staged_dependency_call
    call staged_dependency
mark staged_caller_call
    call staged_caller
    finish

proc staged_helper
mark staged_compare
    cmpl $2, %edx
mark staged_decision
    jne staged_alternate
mark staged_selected
    call selected_marker
    jmp 1f
mark staged_alternate
    call alternate_marker
mark staged_restored_failure
    callq *restored_slot(%rip)
1:
    finish

proc staged_dependency
mark staged_provisional_failure
    callq *provisional_slot(%rip)
    finish

proc staged_caller
    cmpl $0, flag(%rip)
    je delayed
mark staged_definition
    movl $2, %edx
mark staged_site
    call staged_helper
    jmp 1f
delayed:
    # The return continuation installs a new leader after the call was analyzed.
    call staged_gate
.ifdef staged_bypass
    jmp staged_site
.else
    jmp staged_definition
.endif
1:
    finish

proc staged_gate
    xorl %eax, %eax
    finish

.section .rdata,"dr"
.p2align 3
provisional_slot: .quad 0
restored_slot: .quad 0

.data
.p2align 2
flag: .long 0
