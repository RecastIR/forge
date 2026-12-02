.text
.globl entry

# Seed and read last error around each operation. The harness also snapshots
# the process registry at the real getter after each service returns.
.macro operation service, phase, failure
    movl $(900 + \phase), %ecx
    callq *__imp_SetLastError(%rip)
    leaq object(%rip), %rcx
    callq \service
    callq *__imp_GetLastError(%rip)
    cmpl $(900 + \phase), %eax
    jne \failure
.endm

.seh_proc entry
entry:
    pushq %rbx
    .seh_pushreg %rbx
    subq $48, %rsp
    .seh_stackalloc 48
    .seh_endprologue
    movl $73, %ebx
    movq $91, 40(%rsp)
    operation init, 1, failed
    operation acquire, 2, failed
    leaq first(%rip), %rcx
    leaq last(%rip), %rdx
    callq *__imp__initterm(%rip)
    cmpl $1, work(%rip)
    jne failed
    incl work(%rip)
    operation release, 5, failed
    operation retire, 6, failed
    operation init, 7, failed
    operation acquire, 8, failed
    operation release, 9, failed
    operation retire, 10, failed
    cmpl $2, work(%rip)
    jne failed
    movq before(%rip), %rax
    cmpq $0x11335577, %rax
    jne failed
    movq after(%rip), %rax
    cmpq $0x22446688, %rax
    jne failed
    cmpq $91, 40(%rsp)
    jne failed
    cmpl $73, %ebx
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

.seh_proc initializer
initializer:
    pushq %rbx
    .seh_pushreg %rbx
    subq $48, %rsp
    .seh_stackalloc 48
    .seh_endprologue
    movl $29, %ebx
    movq $37, 40(%rsp)
    operation acquire, 3, callback_done
    operation release, 4, callback_done
    cmpq $37, 40(%rsp)
    jne callback_done
    cmpl $29, %ebx
    jne callback_done
    incl work(%rip)
callback_done:
    addq $48, %rsp
    popq %rbx
    retq
.seh_endproc

.macro adapter name, service
.globl \name
.seh_proc \name
\name:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    callq *__imp_\service(%rip)
    addq $40, %rsp
    retq
.seh_endproc
.endm
adapter init, InitializeCriticalSection
adapter acquire, EnterCriticalSection
# Restore the original caller frame before the void service tail.
.globl release
.seh_proc release
release:
    pushq %rbx
    .seh_pushreg %rbx
    subq $32, %rsp
    .seh_stackalloc 32
    .seh_endprologue
    movq %rcx, %rbx
    movq %rbx, %rcx
    addq $32, %rsp
    popq %rbx
    rex64 jmp *__imp_LeaveCriticalSection(%rip)
.seh_endproc
adapter retire, DeleteCriticalSection

.section .CRT,"dw"
.p2align 3
first: .quad initializer
last:
.data
.p2align 3
before: .quad 0x11335577
object: .fill 40,1,0xa5
after: .quad 0x22446688
work: .long 0
