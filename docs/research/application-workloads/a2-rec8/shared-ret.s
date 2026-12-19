# A2.REC.8 synthetic fixture: two callers with different live state share one helper
# and its single RET. cases.py replaces the marker comments. The helper and both
# callers precede the root so their RVAs do not move when the root's calls change.
.text
.globl helper, helper_zero, helper_done, callerA, callerB, root

.seh_proc helper
helper:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    cmpl $0, %ecx
    je helper_zero
    movl %ecx, %eax
    addl $5, %eax
    jmp helper_done
helper_zero:
    movl $1, %eax
helper_done:
    # helper_extra
    addq $40, %rsp
    retq
.seh_endproc

# Caller A: 40-byte frame, no nonvolatile register in use. Its argument defaults to
# the constant zero (`xorl %ecx, %ecx`). The `run` variants load it at run time.
.seh_proc callerA
callerA:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    # a_prepare
    # a_argument
    callq helper
    addq $40, %rsp
    retq
.seh_endproc

# Caller B: saved RBX live across the call, 48-byte frame, argument loaded at run time.
.seh_proc callerB
callerB:
    pushq %rbx
    .seh_pushreg %rbx
    subq $48, %rsp
    .seh_stackalloc 48
    .seh_endprologue
    movl value(%rip), %ebx
    # b_prepare
    movl %ebx, %ecx
    callq helper
    addl %ebx, %eax
    addq $48, %rsp
    popq %rbx
    retq
.seh_endproc

.seh_proc root
root:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    # root_save
    # calls
    # root_restore
    addq $40, %rsp
    retq
.seh_endproc

.data
.p2align 3
value:
    .long 7
    .long 0
scratch:
    .quad 0
