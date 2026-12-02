# Each prefix ends with independently observable process and image state.
# Both the initializer and its outer caller own a live frame across the setter.
# escape and producer are Forge-only negative variants.
.text
.globl entry, handler_a, handler_b
.ifndef direct
.globl registration
.endif
.seh_proc entry
entry:
    pushq %rbx
    .seh_pushreg %rbx
    subq $48, %rsp
    .seh_stackalloc 48
    .seh_endprologue
    movl $73, %ebx
    movq $91, 40(%rsp)
    leaq first(%rip), %rcx
    leaq last(%rip), %rdx
    callq _initterm
    incl outer_count(%rip)
    cmpl $1, outer_count(%rip)
    jne failed
    cmpl $phases, resumed(%rip)
    jne failed
    cmpl $0, delivered(%rip)
    jne failed
    cmpl $73, %ebx
    jne failed
    cmpq $91, 40(%rsp)
    jne failed
    movl $42, %eax
    jmp done
failed:
    movl $1, %eax
done:
    addq $48, %rsp
    popq %rbx
    retq
.seh_endproc

.macro register_handler phase, ref
    movl $(70 + \phase), (%rbx)
    movl $(170 + \phase), %ecx
    callq *__imp_SetLastError(%rip)
.if \phase == 3
    xorl %ecx, %ecx
.else
    movq \ref(%rip), %rcx
.endif
.ifdef direct
    callq *__imp___setusermatherr(%rip)
.else
    callq registration
.endif
    incl resumed(%rip)
    cmpl $(70 + \phase), (%rbx)
    jne init_failed
    callq *__imp_GetLastError(%rip)
    cmpl $(170 + \phase), %eax
    jne init_failed
.ifdef direct
    movl $17, %eax
.elseif \phase == 3
    xorl %eax, %eax
.else
    movq \ref(%rip), %rax
.endif
    movq wrapper_cell(%rip), %rdx
    cmpq %rax, %rdx
    jne init_failed
.endm

.seh_proc initializer
initializer:
    pushq %rbx
    .seh_pushreg %rbx
    subq $48, %rsp
    .seh_stackalloc 48
    .seh_endprologue
    movq $37, 40(%rsp)
    callq *__imp__errno(%rip)
    movq %rax, %rbx
    register_handler 1, ref_a
.ifdef producer
    # An admitted math producer would need its own callback contract.
    callq *__imp_sqrt(%rip)
.endif
.if phases >= 2
    register_handler 2, ref_b
.endif
.if phases >= 3
    register_handler 3, ref_a
.endif
    cmpq $37, 40(%rsp)
    je init_done
init_failed:
    movl $-99, resumed(%rip)
init_done:
    addq $48, %rsp
    popq %rbx
    retq
.seh_endproc

.ifndef direct
.seh_proc registration
registration:
    .seh_endprologue
.ifdef escape
    # [RSP+104] is the first qword past the initializer callback's accessible stack.
    movq 104(%rsp), %rax
.endif
    movq %rcx, wrapper_cell(%rip)
    jmp __setusermatherr
.seh_endproc
.endif

handler_a:
    incl delivered(%rip)
    movl $1, %eax
    retq
handler_b:
    incl delivered(%rip)
    movl $2, %eax
    retq

.section .CRT,"dw"
.p2align 3
first: .quad initializer
last:
.section .handler,"dr"
.p2align 3
ref_a: .quad handler_a
ref_b: .quad handler_b
.data
.p2align 3
wrapper_cell: .quad 17
resumed: .long 0
outer_count: .long 0
delivered: .long 0
