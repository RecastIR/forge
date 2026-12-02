.text
.globl empty_cleanup_exit, cleanup_site, pivot_cleanup, entry, terminal_runner, fault_runner, unbalanced, clobber, send, send_site
.globl initialize, init_list, register_callback
.seh_proc entry
entry:
    pushq %rbx
    .seh_pushreg %rbx
    subq $32, %rsp
    .seh_stackalloc 32
    .seh_endprologue
    movl $73, %ebx
    leaq written_byte(%rip), %rdx
    call write_byte
    cmpl $1, %eax
    jne failed
    cmpl $73, %ebx
    jne failed

    call initialize
    cmpl $7, visits(%rip)
    jne failed

    # Two distinct caller origins forward RCX through the same registration JMP.
    leaq first(%rip), %rcx
    call register_callback
    leaq first(%rip), %rcx
    cmpq %rcx, %rax
    jne failed
    leaq second(%rip), %rcx
    call register_callback
    leaq second(%rip), %rcx
    cmpq %rcx, %rax
    jne failed
cleanup_site:
    call cleanup
    cmpl $21, visits(%rip)
    jne failed
    leaq continued_byte(%rip), %rdx
    call write_byte
    cmpl $1, %eax
    jne failed
    cmpl $2, write_returns(%rip)
    jne failed
    movl $42, %eax
    jmp done
failed:
    movl $1, %eax
done:
    addq $32, %rsp
    popq %rbx
    retq
.seh_endproc

.seh_proc write_byte
write_byte:
    pushq %rbx
    .seh_pushreg %rbx
    subq $64, %rsp
    .seh_stackalloc 64
    .seh_endprologue
    movq %rdx, %rbx
    movl $-11, %ecx
    call GetStdHandle
    movq %rax, %rcx
    movq %rbx, %rdx
    movl $1, %r8d
    leaq 48(%rsp), %r9
    movl $-1, 48(%rsp)
    # The fifth argument is NULL. Either neighboring qword would select overlapped I/O.
    movq $17, 24(%rsp)
    movq $0, 32(%rsp)
    movq $19, 40(%rsp)
    call send
    incl write_returns(%rip)
    cmpq $19, 40(%rsp)
    jne write_failed
    cmpl $1, 48(%rsp)
    je wrote
write_failed:
    xorl %eax, %eax
wrote:
    addq $64, %rsp
    popq %rbx
    retq
.seh_endproc

.seh_proc send
send:
    pushq %rbx
    .seh_pushreg %rbx
    subq $32, %rsp
    .seh_stackalloc 32
    .seh_endprologue
    movl $99, %ebx
    # The lower neighbor is WriteFile's fourth home slot. Read it before the tail.
    cmpq $17, 72(%rsp)
    jne bad_home_canary
    addq $32, %rsp
    popq %rbx
send_site:
.ifdef relative_send
    jmp WriteFile
.else
    jmp *__imp_WriteFile(%rip)
.endif
    ud2
bad_home_canary:
    xorl %eax, %eax
    addq $32, %rsp
    popq %rbx
    retq
.seh_endproc

.seh_proc initialize
initialize:
    .seh_endprologue
    leaq init_list(%rip), %rcx
    leaq init_end(%rip), %rdx
    jmp _initterm
.seh_endproc

.seh_proc init
init:
    .seh_endprologue
    movl $7, visits(%rip)
    retq
.seh_endproc

.seh_proc register_callback
register_callback:
    .seh_endprologue
.ifdef callback_exit
    jmp *__imp__onexit(%rip)
.else
    jmp _onexit
.endif
.seh_endproc

.seh_proc cleanup
cleanup:
    .seh_endprologue
    # The nearby equivalent IAT thunk also exercises the short relative jump.
    jmp .Lcleanup_thunk
.seh_endproc
.Lcleanup_thunk:
    jmp *__imp__cexit(%rip)

.seh_proc pivot_cleanup
pivot_cleanup:
    .seh_endprologue
    addq $64, %rsp
    jmp *__imp__cexit(%rip)
.seh_endproc

.seh_proc first
first:
    .seh_endprologue
    incl visits(%rip)
    retq
.seh_endproc
.seh_proc second
second:
    .seh_endprologue
.ifdef callback_exit
    movl $57, %ecx
    jmp *__imp_ExitProcess(%rip)
.else
    movl $20, visits(%rip)
.endif
    retq
.seh_endproc

.seh_proc terminal_runner
terminal_runner:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    leaq written_byte(%rip), %rdx
    call write_byte
    movl $57, %ecx
    call terminate
    leaq continued_byte(%rip), %rdx
    call write_byte
    addq $40, %rsp
    retq
.seh_endproc
.seh_proc terminate
terminate:
    .seh_endprologue
    jmp *__imp_ExitProcess(%rip)
.seh_endproc

.seh_proc fault_runner
fault_runner:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    leaq written_byte(%rip), %rdx
    call write_byte
    # An address inside our frame with no initialized guest byte.
    leaq 32(%rsp), %rdx
    call write_byte
    leaq continued_byte(%rip), %rdx
    call write_byte
    addq $40, %rsp
    retq
.seh_endproc

# A callback is admitted, but the termination registry is empty. Even with a
# pivot, exit must publish its terminal outcome if no callback frame is used.
.seh_proc empty_cleanup_exit
empty_cleanup_exit:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    call initialize
    movl $63, %ecx
    addq $56, %rsp
    jmp exit
.seh_endproc

.globl failed_adapter_caller
.seh_proc failed_adapter_caller
failed_adapter_caller:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    call unbalanced
    # The probe prints a second G if an adapter failure resumes this caller.
    call GetLastError
    addq $40, %rsp
    retq
.seh_endproc

.seh_proc unbalanced
unbalanced:
    subq $16, %rsp
    .seh_stackalloc 16
    .seh_endprologue
    jmp *__imp_GetLastError(%rip)
.seh_endproc
.seh_proc clobber
clobber:
    .seh_endprologue
    movl $7, %ebx
    jmp *__imp_GetLastError(%rip)
.seh_endproc

.data
visits: .long 0
write_returns: .long 0
.section .rdata,"dr"
written_byte: .ascii "W"
continued_byte: .ascii "C"
.p2align 3
init_list: .quad init
init_end: .quad entry
