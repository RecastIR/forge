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
.macro setup
    leaq marker(%rip), %rcx
    movl $2, %r10d
    movl %r10d, %edx
.endm

proc entry
    setup
    call helper
    cmpl $42, %eax
    jne failed
    movl $-11, %ecx
    call GetStdHandle
    movq %rax, %rcx
    leaq marker(%rip), %rdx
    movl $1, %r8d
    leaq 48(%rsp), %r9
    movq $0, 32(%rsp)
    call WriteFile
    cmpl $1, 48(%rsp)
    jne failed
    movl $42, %eax
    jmp done
failed:
    movl $9, %eax
done:
    finish

proc helper
    cmpl $75, (%rcx)
    je guard
    movl $75, (%rcx)
guard:
    cmpl $2, %edx
.globl decision
decision:
    jne alternate
    movl (%rcx), %eax
    subl $33, %eax
    jmp done_helper
alternate:
    call other
done_helper:
    finish

proc other
    movl $19, %eax
    finish

# The second call site can be decoded only after the first callee proves a RET.
proc agree
    call first_agree
    call second_agree
    finish
proc first_agree
    setup
    call helper
    finish
proc second_agree
    setup
    call helper
    finish
proc gate
    movl $3, %eax
    finish
proc conflict
    setup
    call helper
    call gate
    leaq marker(%rip), %rcx
    movl $1, %edx
    call helper
    finish
proc indirect
    setup
    call helper
    call late_indirect
    finish
proc late_indirect
    leaq marker(%rip), %rcx
    movl $1, %edx
    leaq helper(%rip), %rax
    call *%rax
    finish

# The delayed path returns into a block already visited by the input proof.
proc bypass_root
    movl $2, %edx
    call bypass
    finish
proc bypass
    cmpl $0, marker(%rip)
    je delayed
again:
    cmpl $2, %edx
    je first
    call other
    jmp bypass_exit
first:
    movl $42, %eax
    jmp bypass_exit
delayed:
    call gate
    movl $1, %edx
    jmp again
bypass_exit:
    finish

proc unknown
    setup
    call helper
    leaq marker(%rip), %rcx
    movl marker(%rip), %edx
    call helper
    finish

# Zero-extension supplies a full 64-bit value. Two MOVABS callers agree only at 32 bits.
proc zero_root
    movq $-1, %rdx
    xorl %edx, %edx
    call wide
    finish
proc wide
    cmpq $0, %rdx
    jne wide_bad
    movl $42, %eax
    jmp wide_exit
wide_bad:
    call other
wide_exit:
    finish
proc low_agree
    leaq marker(%rip), %rcx
    movabsq $0x100000002, %rdx
    call helper
    leaq marker(%rip), %rcx
    movabsq $0x200000002, %rdx
    call helper
    finish

.seh_proc import_root
.globl import_root
import_root:
    pushq %rbx
    .seh_pushreg %rbx
    subq $32, %rsp
    .seh_stackalloc 32
    .seh_endprologue
    movl $7, %ebx
    call imported_effect
    addq $32, %rsp
    popq %rbx
    retq
.seh_endproc
proc imported_effect
    movl $42, %ecx
    call SetLastError
    cmpl $7, %ebx
    jne import_bad
    call GetLastError
    jmp import_exit
import_bad:
    call other
import_exit:
    finish

proc partial
    setup
    movb $1, %dh
    call helper
    finish
proc joined
    setup
    cmpl $0, marker(%rip)
    je join
    movl $1, %edx
join:
    call helper
    finish
proc budget
    setup
    .rept 32
    nop
    .endr
    call helper
    finish
proc recursive
    cmpl $2, %edx
    jne rec_exit
    movl $1, %edx
    call recursive
rec_exit:
    movl $17, %eax
    finish
proc recursion_root
    movl $2, %edx
    call recursive
    finish

proc independent
    setup
    call helper
    leaq callbacks(%rip), %rcx
    leaq callbacks_end(%rip), %rdx
    call _initterm
    finish
proc fault
    movl $1, %ecx
    movl $2, %edx
    call helper
    finish

.section .rdata,"dr"
.p2align 3
callbacks: .quad helper
callbacks_end:
.data
.p2align 2
marker: .long 0
