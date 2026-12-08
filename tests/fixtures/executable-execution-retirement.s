# EXEC.2b: committed effects and forbidden continuations across three guest bodies.
# RCX supplies the scalar/string address or REP destination. RDX supplies REP count.
# Each root is translated independently; the unused roots supply no admission evidence.
.text

.macro frame name
    .globl \name
    .seh_proc \name
\name:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
.endm

.macro finish
    movl $42, %eax
    addq $40, %rsp
    retq
    .seh_endproc
.endm

.macro begin_root
    movq %rcx, read_address(%rip)
    movq %rdx, repeat_count(%rip)
    movq $0xa1, effects(%rip)
.endm

.globl entry
entry:
    jmp direct

frame direct
    begin_root
    call direct_b
    movq $0xa2, effects+24(%rip)
    finish

frame before_call
    begin_root
    movq (%rcx), %rax
    call direct_b
    movq $0xa2, effects+24(%rip)
    finish

frame direct_b
    movq $0xb1, effects+8(%rip)
    call scalar_c
    movq $0xb2, effects+32(%rip)
    finish

frame scalar_c
    movq $0xc1, effects+16(%rip)
    movq read_address(%rip), %rcx
    movq (%rcx), %rax
    movq $0xc2, effects+40(%rip)
    finish

# Both calls use the existing RIP-relative LEA/register-call proof and live guard.
frame indirect
    begin_root
    leaq indirect_b(%rip), %rax
    callq *%rax
    movq $0xa2, effects+24(%rip)
    finish

frame indirect_b
    movq $0xb1, effects+8(%rip)
    leaq scalar_c(%rip), %rax
    callq *%rax
    movq $0xb2, effects+32(%rip)
    finish

frame runtime
    begin_root
    call runtime_b
    movq $0xa2, effects+24(%rip)
    finish

frame runtime_b
    movq $0xb1, effects+8(%rip)
    call runtime_c
    movq $0xb2, effects+32(%rip)
    finish

frame runtime_c
    movq $0xc1, effects+16(%rip)
    movl $81, %ecx
    callq *__imp_SetLastError(%rip)
    movq read_address(%rip), %rcx
    callq *__imp_lstrlenA(%rip)
    movq $0xc2, effects+40(%rip)
    finish

# An already completed runtime operation survives a later architectural fault.
frame runtime_then_fault
    begin_root
    call runtime_then_fault_b
    movq $0xa2, effects+24(%rip)
    finish

frame runtime_then_fault_b
    movq $0xb1, effects+8(%rip)
    call runtime_then_fault_c
    movq $0xb2, effects+32(%rip)
    finish

frame runtime_then_fault_c
    movq $0xc1, effects+16(%rip)
    movl $81, %ecx
    callq *__imp_SetLastError(%rip)
    movq read_address(%rip), %rcx
    movq (%rcx), %rax
    movq $0xc2, effects+40(%rip)
    finish

# _initterm's bounded synchronous callback path is already admitted in production.
# A fault in scalar_c must suppress both the later initializer and its guest callers.
frame callback
    begin_root
    call callback_b
    movq $0xa2, effects+24(%rip)
    finish

frame callback_b
    movq $0xb1, effects+8(%rip)
    leaq initializers(%rip), %rcx
    leaq initializers_end(%rip), %rdx
    callq *__imp__initterm(%rip)
    movq $0xb2, effects+32(%rip)
    finish

frame later_initializer
    movq $0xd1, effects+48(%rip)
    finish

.macro repeated name, backward=0
frame \name
    begin_root
    call \name\()_b
    movq $0xa2, effects+24(%rip)
    finish

frame \name\()_b
    movq $0xb1, effects+8(%rip)
    call \name\()_c
    movq $0xb2, effects+32(%rip)
    finish

frame \name\()_c
    movq $0xc1, effects+16(%rip)
    # R11 retains the opaque incoming nonvolatile identity until ordinary return.
    movq %rdi, %r11
    movq read_address(%rip), %rdi
    movq repeat_count(%rip), %rcx
    movabsq $0x123456789abcdef0, %rax
.if \backward
    std
.endif
    rep stosq
.if \backward
    cld
.endif
    movq %r11, %rdi
    movq $0xc2, effects+40(%rip)
    finish
.endm

repeated repeat
repeated repeat_down, 1

frame exit_root
    begin_root
    call exit_b
    movq $0xa2, effects+24(%rip)
    finish

frame exit_b
    movq $0xb1, effects+8(%rip)
    call exit_c
    movq $0xb2, effects+32(%rip)
    finish

frame exit_c
    movq $0xc1, effects+16(%rip)
    movl $57, %ecx
    callq *__imp_ExitProcess(%rip)
    movq $0xc2, effects+40(%rip)
    finish

.section .CRT,"dw"
.p2align 3
initializers: .quad scalar_c, later_initializer
initializers_end: .quad 0

.data
.p2align 3
.globl effects, payload
# A1, B1, C1, A2, B2, C2, later initializer, untouched control.
effects: .quad 0, 0, 0, 0, 0, 0, 0, 0
read_address: .quad 0
repeat_count: .quad 0
payload: .quad 42
