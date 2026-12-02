# Only the checked service selects the payload through the relocated writable cell.
.text
.globl entry, static_read, write_only, zero_count, released, copy_four, replace_spill, protect_write, narrow_read
.seh_proc entry
entry:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    # Taking the address of code grants no service-only executable backing.
    leaq entry(%rip), %rdx
    movq source_cell(%rip), %rcx
    callq *__imp_strlen(%rip)
    addq $40, %rsp
    retq
.seh_endproc

.seh_proc static_read
static_read:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    leaq entry(%rip), %rdx
    leaq payload(%rip), %rcx
    callq *__imp_strlen(%rip)
    addq $40, %rsp
    retq
.seh_endproc

.seh_proc narrow_read
narrow_read:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    movq source_cell(%rip), %rcx
    leal 1(%rcx), %ecx
    callq *__imp_strlen(%rip)
    addq $40, %rsp
    retq
.seh_endproc

.seh_proc write_only
write_only:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    movq destination_cell(%rip), %rcx
    leaq source_cell(%rip), %rdx
    movl $8, %r8d
    callq *__imp_memcpy(%rip)
    movq destination_cell(%rip), %rdx
    cmpq %rdx, %rax
    jne .Lbad
    movl $42, %eax
    jmp .Ldone
.Lbad:
    movl $1, %eax
.Ldone:
    addq $40, %rsp
    retq
.seh_endproc

.seh_proc zero_count
zero_count:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    movq source_cell(%rip), %rdx
    movq destination_cell(%rip), %rcx
    xorl %r8d, %r8d
    callq *__imp_memcpy(%rip)
    movq destination_cell(%rip), %rdx
    cmpq %rdx, %rax
    sete %al
    movzbl %al, %eax
    addq $40, %rsp
    retq
.seh_endproc

.seh_proc released
released:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    movl $4, %ecx
    callq *__imp_malloc(%rip)
    testq %rax, %rax
    je .Lreleased_done
    movl $65, (%rax)
    movq %rax, destination_cell(%rip)
    movq %rax, %rcx
    callq *__imp_strlen(%rip)
    movq destination_cell(%rip), %rcx
    callq *__imp_free(%rip)
    movq destination_cell(%rip), %rcx
    callq *__imp_strlen(%rip)
.Lreleased_done:
    addq $40, %rsp
    retq
.seh_endproc

# An unknown output aliases a spill. Only the subsequent strlen selects payload.
.seh_proc replace_spill
replace_spill:
    subq $56, %rsp
    .seh_stackalloc 56
    .seh_endprologue
    leaq source_cell(%rip), %rax
    movq %rax, 40(%rsp)
    leaq 40(%rsp), %rax
    movq %rax, destination_cell(%rip)
    movq destination_cell(%rip), %rcx
    leaq source_cell(%rip), %rdx
    movl $8, %r8d
    callq *__imp_memcpy(%rip)
    movq 40(%rsp), %rcx
    callq *__imp_strlen(%rip)
    addq $56, %rsp
    retq
.seh_endproc

.seh_proc protect_write
protect_write:
    subq $56, %rsp
    .seh_stackalloc 56
    .seh_endprologue
    callq write_only
    movq destination_cell(%rip), %rcx
    movl $1, %edx
    movl $2, %r8d
    leaq 40(%rsp), %r9
    callq *__imp_VirtualProtect(%rip)
    testl %eax, %eax
    je .Lprotect_done
    callq write_only
.Lprotect_done:
    addq $56, %rsp
    retq
.seh_endproc

# Process harness supplies two runtime guest VAs.
.seh_proc copy_four
copy_four:
    .seh_endprologue
    movl $4, %r8d
    jmp memcpy
.seh_endproc

.data
.p2align 3
source_cell: .quad payload
destination_cell: .quad sink
.section .sink,"dw"
sink: .zero 4096
.section .payload,"dr"
payload: .asciz "guest bytes"
# The static control needs this string's section for unbounded strlen as well.
# A separate eligible section measures the cost of retaining an unknown target.
.section .extra,"dr"
.fill 32768, 1, 0xa5
