.text
.globl entry
entry:
    ret

.macro begin name, frame=56
.globl \name
.seh_proc \name
\name:
    subq $\frame, %rsp
    .seh_stackalloc \frame
    .seh_endprologue
.endm

.macro finish frame=56
    addq $\frame, %rsp
    ret
.seh_endproc
.endm

begin pair
    movabsq $0x11111111fffffff9, %rcx
    movabsq $0x22222222fffffffe, %rdx
    call *__imp_Pair(%rip)
finish

begin triple
    movabsq $0x6000000000000000, %rcx
    movq $-9, %rdx
    movq $7, %r8
    call *__imp_Triple(%rip)
finish

begin four
    movabsq $0x12345678fffffffd, %rcx
    movq $-2, %rdx
    movq $-5, %r8
    movabsq $0xfedcba9876543210, %r9
    call *__imp_Four(%rip)
finish

begin echo_bits
    movabsq $0xfedcba9876543210, %rcx
    call *__imp_Address(%rip)
    movq %rax, %rcx
    call *__imp_Handle(%rip)
finish

begin six
    # Shadow space deliberately contains different values from the argument registers.
    movq $1, 0(%rsp)
    movq $2, 8(%rsp)
    movq $3, 16(%rsp)
    movq $4, 24(%rsp)
    movq $-1, %r8
    movq $13, %r9
    movl $-17, 32(%rsp)
    testq %rcx, %rcx
    jz .Lsix_call
    movabsq $0x7000000000000013, %rax
    movq %rax, 40(%rsp)
.Lsix_call:
    call *__imp_Six(%rip)
finish

begin bad_stack, 40
    # Argument six aliases the outer synthetic return address.
    movq $2, %r8
    movq $3, %r9
    movl $4, 32(%rsp)
    call *__imp_Six(%rip)
finish 40

begin bad_sig
    call *__imp_Bad(%rip)
finish

begin void_result
    call *__imp_SetLastError(%rip)
finish

begin repeat_after_void
    movq %rdx, 32(%rsp)
    movq %rdi, 48(%rsp)
    leaq 40(%rsp), %rdi
    movq $17, (%rdi)
    movl $89, %eax
    call *__imp_SetLastError(%rip)
    # Restoring only AL leaves the rest of the clobbered register undefined.
    movb $5, %al
    movq 32(%rsp), %rcx
    rep stosq
    movq 40(%rsp), %rax
    movq 48(%rsp), %rdi
finish

begin write_nested
    call write_stack_pointer
finish

.macro stack_record name, saved=0
begin \name, 104
    # Stack argument five holds a pointer relative to this nested activation.
    leaq 56(%rsp), %rax
    movq %rax, 32(%rsp)
    movq $7, 56(%rsp)
    movq $0, 64(%rsp)
    movq $0, 72(%rsp)
    movq $0, 80(%rsp)
    .if \saved
    leaq message(%rip), %rax
    movq %rax, \saved(%rsp)
    .endif
    leaq 48(%rsp), %r9
    leaq input_bytes(%rip), %rdx
    movabsq $0xfedcba9876543210, %rcx
    movl $3, %r8d
    call *__imp_WriteProbe(%rip)
    .if \saved
    movq \saved(%rsp), %rcx
    call *__imp_lstrlenA(%rip)
    .else
    movl 56(%rsp), %eax
    .endif
finish 104
.endm
stack_record write_stack_pointer
stack_record disjoint_record, 88
stack_record overlapping_record, 87

begin nested_disjoint
    call disjoint_record
finish

begin nested_overlap
    call overlapping_record
finish

begin nested_optional
    call write_call
finish

begin unmapped
    leaq -8192(%rsp), %rdx
    movq $0, 32(%rsp)
    leaq 48(%rsp), %r9
    movl $1, %r8d
    call *__imp_WriteProbe(%rip)
finish

# Mode 0 uses a null fifth argument. Mode 1 lends a complete in/out record.
# Other modes exercise failures and a null output.
.globl write_call
.seh_proc write_call
write_call:
    pushq %rbx
    .seh_pushreg %rbx
    subq $112, %rsp
    .seh_stackalloc 112
    .seh_endprologue
    movq %rcx, %rbx
    movl $0xdeadbeef, %ecx
    call *__imp_SetLastError(%rip)
    movabsq $0xfedcba9876543210, %rcx
    leaq input_bytes(%rip), %rdx
    movl $3, %r8d
    leaq 48(%rsp), %r9
    movq $0, 32(%rsp)
    cmpq $1, %rbx
    jne .Linput
    leaq 56(%rsp), %rax
    movq %rax, 32(%rsp)
    movq $11, 56(%rsp)
    movq $0, 64(%rsp)
    movq $0, 72(%rsp)
    movq $0, 80(%rsp)
.Linput:
    cmpq $2, %rbx
    jne .Loutput
    movl $4, %r8d
.Loutput:
    cmpq $3, %rbx
    jne .Loptional
    leaq 120(%rsp), %r9
.Loptional:
    cmpq $5, %rbx
    jne .Lrequired
    xorq %r9, %r9
.Lrequired:
    cmpq $6, %rbx
    jne .Lwrite
    xorq %rdx, %rdx
.Lwrite:
    call *__imp_WriteProbe(%rip)
    cmpq $5, %rbx
    je .Lsave
    movl 48(%rsp), %ecx
    addq %rcx, %rax
    cmpq $1, %rbx
    jne .Lsave
    movl 56(%rsp), %ecx
    addq %rcx, %rax
.Lsave:
    movq %rax, 88(%rsp)
    call *__imp_GetLastError(%rip)
    cmpl $0xdeadbeef, %eax
    jne .Lfailed
    movq 88(%rsp), %rax
    jmp .Ldone
.Lfailed:
    movq $-1, %rax
.Ldone:
    addq $112, %rsp
    popq %rbx
    ret
.seh_endproc

.macro spill_test name, output
begin \name, 72
    leaq message(%rip), %rax
    movq %rax, 56(%rsp)
    leaq \output(%rsp), %r9
    movq %rax, %rdx
    movl $3, %r8d
    movq $0, 32(%rsp)
    call *__imp_WriteProbe(%rip)
    movq 56(%rsp), %rcx
    call *__imp_lstrlenA(%rip)
finish 72
.endm
spill_test stale_spill, 56
spill_test disjoint_spill, 48

begin image_output
    leaq input_bytes(%rip), %rdx
    movl $3, %r8d
    leaq image_count(%rip), %r9
    movq $0, 32(%rsp)
    call *__imp_WriteProbe(%rip)
    movl image_count(%rip), %eax
finish

begin readonly_output
    leaq input_bytes(%rip), %rdx
    movl $3, %r8d
    movq %rdx, %r9
    movq $0, 32(%rsp)
    call *__imp_WriteProbe(%rip)
finish

.macro boundary_call name, input, output, read_tail=0
begin \name
    .if \read_tail
    movzwl boundary_tail(%rip), %eax
    .endif
    leaq \input(%rip), %rdx
    leaq \output(%rip), %r9
    movabsq $0xfedcba9876543210, %rcx
    movabsq $0x1234567800000003, %r8
    movq $0, 32(%rsp)
    call *__imp_WriteProbe(%rip)
finish
.endm
boundary_call counted_boundary, boundary_head, image_count
boundary_call counted_with_load, boundary_head, image_count, 1
boundary_call fixed_boundary, input_bytes, output_head
boundary_call counted_gap, gap_head, image_count

begin zero_count
    movq %rcx, %rdx
    movabsq $0xfedcba9876543210, %rcx
    xorl %r8d, %r8d
    xorl %r9d, %r9d
    movq $0, 32(%rsp)
    call *__imp_WriteProbe(%rip)
finish

begin stack_count
    # Only four bytes of the fifth argument are initialized on the short path.
    movl $1, 32(%rsp)
    testq %rcx, %rcx
    jz .Ltail
    movabsq $0xfedcba9800000003, %rax
    movq %rax, 32(%rsp)
.Ltail:
    leaq boundary_head(%rip), %rcx
    xorl %edx, %edx
    xorl %r8d, %r8d
    xorl %r9d, %r9d
    call *__imp_TailByte(%rip)
finish

# The fifth argument controls selection across the section boundary in the checked adapter.
begin tail_stack_count
    movl $3, 32(%rsp)
    call tail_count_wrapper
finish

.seh_proc tail_count_wrapper
tail_count_wrapper:
    .seh_endprologue
    movq $1, 32(%rsp)
    leaq boundary_head(%rip), %rcx
    xorl %edx, %edx
    xorl %r8d, %r8d
    xorl %r9d, %r9d
    jmp TailByte
.seh_endproc

# WideProbe has GetEnvironmentVariableW's shape: name, output and capacity in UTF-16 units.
.macro wide_spill name, capacity
begin \name, 72
    leaq message(%rip), %rax
    movq %rax, 56(%rsp)
    leaq wide_name(%rip), %rcx
    leaq 48(%rsp), %rdx
    movl $\capacity, %r8d
    call *__imp_WideProbe(%rip)
    movq 56(%rsp), %rcx
    call *__imp_lstrlenA(%rip)
finish 72
.endm
# Five units reach the saved pointer at 56 only when the capacity is counted in bytes.
wide_spill wide_stale_spill, 5
wide_spill wide_disjoint_spill, 4

.macro wide_call name, input, output, capacity
begin \name
    leaq \input(%rip), %rcx
    leaq \output(%rip), %rdx
    movabsq $\capacity, %r8
    call *__imp_WideProbe(%rip)
finish
.endm
# One unit at output_head spans two writable sections. Only the low DWORD of R8 counts.
wide_call wide_boundary, wide_name, output_head, 0x1234567800000001
wide_call wide_readonly, wide_name, input_bytes, 1
# The name's terminator lies in the next read-only section, within the three-unit limit.
wide_call wide_name_boundary, wide_head, output_head, 0

# The first argument supplies a capacity the compiler cannot bound.
begin wide_dynamic
    movl %ecx, %r8d
    leaq wide_name(%rip), %rcx
    leaq output_head(%rip), %rdx
    call *__imp_WideProbe(%rip)
finish

# A zero capacity needs no output, so the first argument can be any address.
begin wide_zero
    movq %rcx, %rdx
    leaq wide_name(%rip), %rcx
    xorl %r8d, %r8d
    call *__imp_WideProbe(%rip)
finish

.section .abia,"dr"
    .space 4095
boundary_head:
    .ascii "A"
.section .abib,"dr"
boundary_tail:
    .ascii "BC"
.section .abic,"dw"
    .space 4095
output_head:
    .byte 0
.section .abid,"dw"
    .space 3
.section .abie,"dr"
gap_head:
    .ascii "A"
.section .abif,"dr"
    .space 4094
wide_head:
    .short 'A'
.section .abig,"dr"
    .short 'B', 0

.data
image_count:
    .long -1
.section .rdata,"dr"
message:
    .asciz "saved"
    .p2align 1
wide_name:
    .short 'A', 'B', 0
.section .probe,"dr"
input_bytes:
    .ascii "ABC"
