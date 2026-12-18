# Linked for static recovery and IR inspection only. The test supplies
# the ordered signed tables, their distinct case labels and the repeated calls.
.text
.seh_proc entry
entry:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    callq sample
    addq $40, %rsp
    retq
.seh_endproc

.seh_proc sample
sample:
    pushq %rdi
    .seh_pushreg %rdi
    subq $144, %rsp
    .seh_stackalloc 144
    .seh_endprologue
    leaq options(%rip), %rdi
again:
    callq choose
option_cmp:
    cmpl $118, %eax
option_ja:
    ja done
option_index:
    movl %eax, %eax
option_load:
    movslq (%rdi,%rax,4), %rax
option_add:
    addq %rdi, %rax
option_jump:
    jmpq *%rax

producer:
    leaq first(%rip), %rcx
    leaq second(%rip), %rdx
    movq __imp__stricmp(%rip), %rax
save:
    movq %rax, 56(%rsp)
seed:
    callq *%rax
    testl %eax, %eax
    jne setup0
    jmp done

byte:
    movq $-215, %rax
byte_cmp:
    cmpb $41, %al
byte_ja:
    ja done
byte_base:
    leaq bytes_table(%rip), %rdx
byte_index:
    movzbl %al, %eax
byte_load:
    movslq (%rdx,%rax,4), %rax
byte_add:
    addq %rdx, %rax
byte_jump:
    jmpq *%rax

memory_cmp:
    cmpl $13, selector(%rip)
memory_ja:
    ja done
memory_index:
    movl selector(%rip), %eax
memory_base:
    leaq choices(%rip), %rdx
memory_load:
    movslq (%rdx,%rax,4), %rax
memory_add:
    addq %rdx, %rax
memory_jump:
    jmpq *%rax
# chain
# arms
marker_path:
    leaq first(%rip), %rcx
    movq __imp_atoi(%rip), %rax
marker:
    callq *%rax
    jmp done
carry:
    adcl $0, %eax
    jmp done
done:
    xorl %eax, %eax
    addq $144, %rsp
    popq %rdi
    retq
.seh_endproc

.seh_proc delayed
delayed:
    .seh_endprologue
    retq
.seh_endproc

.seh_proc choose
choose:
    .seh_endprologue
    movl $1, %eax
    retq
.seh_endproc

.section .rdata,"dr"
first: .asciz "string"
second: .asciz "String"
.p2align 2
# tables
.data
    .quad entry
.bss
    .space 1024
selector:
    .space 8
