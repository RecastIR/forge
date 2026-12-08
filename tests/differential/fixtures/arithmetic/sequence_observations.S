# CPU.3d: four scalar projections of six bounded instruction-sequence families.
# RCX selects a finite initialized state; RDX selects one projection. R11 alone
# retains the projection selector at each common sequence boundary. COFF=0 uses
# the identical instruction bodies with the existing supplemental x64 bridge.
.ifndef COFF
.set COFF, 1
.endif
.text

.macro sequence_leaf name, frame=0
    .globl \name
.if COFF
    .seh_proc \name
.else
    .type \name, @function
.endif
\name:
.if \frame
    subq $\frame, %rsp
.if COFF
    .seh_stackalloc \frame
.endif
.endif
.if COFF
    .seh_endprologue
    .section .drectve
    .ascii " -export:\name"
    .text
.endif
    movq %rdx, %r11
    movq $0, %rdx
.endm

.macro sequence_state parent, source, witness, flag_left, flag_right
    movabsq $\parent, %rax
    movabsq $\source, %rdx
    movabsq $\witness, %r8
    movabsq $\flag_left, %r9
    movabsq $\flag_right, %r10
.endm

.macro sequence_inputs
    cmpq $0, %rcx
    je 1f
    cmpq $1, %rcx
    je 2f
    cmpq $2, %rcx
    je 3f
    cmpq $3, %rcx
    je 4f
    cmpq $4, %rcx
    je 5f
    cmpq $5, %rcx
    je 6f
    cmpq $6, %rcx
    je 7f
    sequence_state 0x7fffffffffffff55, 0x80000000000000aa, 0x8899aabbccddeeff, 0xffffffffffffffff, 0
    jmp 8f
1:
    sequence_state 0x11223344556677ff, 0x88776655443322ff, 0xc001d00d5a5a5a5a, 0, 0
    jmp 8f
2:
    sequence_state 0xffeeddccbbaa990f, 0x0123456789abcd01, 0x0123456789abcdef, 0, 1
    jmp 8f
3:
    sequence_state 0x13579bdf2468acff, 0xfedcba987654327f, 0xfedcba9876543210, 1, 0
    jmp 8f
4:
    sequence_state 0x89abcdef01234500, 0x76543210fedcba01, 0x55aa55aa55aa55aa, 0x8000000000000000, 1
    jmp 8f
5:
    sequence_state 0x0123456789abcd80, 0xfedcba9876543280, 0xaa55aa55aa55aa55, 0x7fffffffffffffff, 0xffffffffffffffff
    jmp 8f
6:
    sequence_state 0xf0e1d2c3b4a59681, 0x0f1e2d3c4b5a6901, 0x8000000000000001, 0x10, 1
    jmp 8f
7:
    sequence_state 0x80000000000000fe, 0x7fffffffffffffff, 0x7ffffffffffffffe, 0x80, 0
8:
    cmpq %r10, %r9
.endm

.macro sequence_six_flags
    seto %al
    lahf
    movzwl %ax, %eax
    movq %rax, %r10
.endm

.macro sequence_return name, first, second, third, fourth
    cmpq $0, %r11
    je 1f
    cmpq $1, %r11
    je 2f
    cmpq $2, %r11
    je 3f
    movq %\fourth, %rax
    jmp 4f
1:
    movq %\first, %rax
    jmp 4f
2:
    movq %\second, %rax
    jmp 4f
3:
    movq %\third, %rax
4:
    ret
.if COFF
    .seh_endproc
.else
    .size \name, .-\name
.endif
.endm

sequence_leaf sequence_alias
    sequence_inputs
    # The first full-width consumer must see both partial writes. The later
    # dword write deliberately replaces those effects and zeroes the upper half.
    movb %dl, %ah
    addw $1, %ax
    movq %rax, %r8
    movq %r8, %r9
    movl %edx, %eax
    movq %rax, %r8
    sequence_six_flags
    sequence_return sequence_alias, r9, rdx, r8, r10

.macro chain_state low_left, low_right, high_left, high_right
    movabsq $\low_left, %rax
    movabsq $\low_right, %rcx
    movabsq $\high_left, %rdx
    movabsq $\high_right, %r8
.endm

sequence_leaf sequence_carry_borrow
    cmpq $0, %rcx
    je 1f
    cmpq $1, %rcx
    je 2f
    cmpq $2, %rcx
    je 3f
    cmpq $3, %rcx
    je 4f
    cmpq $4, %rcx
    je 5f
    cmpq $5, %rcx
    je 6f
    cmpq $6, %rcx
    je 7f
    chain_state 0x8000000000000000, 0xffffffffffffffff, 0x8000000000000000, 0x7fffffffffffffff
    jmp 8f
1:
    chain_state 0xffffffffffffffff, 1, 0x1122334455667788, 0x8877665544332211
    jmp 8f
2:
    chain_state 0, 1, 0x1122334455667788, 0x8877665544332211
    jmp 8f
3:
    chain_state 0x7fffffffffffffff, 1, 0x7fffffffffffffff, 0
    jmp 8f
4:
    chain_state 0x8000000000000000, 1, 0x8000000000000000, 1
    jmp 8f
5:
    chain_state 0xffffffffffffffff, 0xffffffffffffffff, 0xffffffffffffffff, 0
    jmp 8f
6:
    chain_state 0, 0, 0, 0
    jmp 8f
7:
    chain_state 0x0123456789abcdef, 0xfedcba9876543210, 0x13579bdf2468ace0, 0xfdb97531eca86420
8:
    movq %rax, %r9
    movq %rdx, %r10
    addq %rcx, %rax
    adcq %r8, %rdx
    subq %rcx, %r9
    sbbq %r8, %r10
    sequence_return sequence_carry_borrow, rax, rdx, r9, r10

sequence_leaf sequence_flag_preserve
    sequence_inputs
    movq %rax, %rcx
    cmpq %rdx, %rcx
    movq %rcx, %rax
    leaq 8(%rax), %r8
    cmovbq %rdx, %r8
    setb %al
    jb 1f
    movabsq $0x1020304050607080, %r9
    jmp 2f
1:
    movabsq $0xfedcba9876543210, %r9
2:
    sequence_return sequence_flag_preserve, rax, rdx, r8, r9

.macro sequence_shift_state parent, count, witness, flag_left, flag_right
    movabsq $\parent, %rax
    movq $\count, %rcx
    movabsq $\witness, %r8
    movabsq $\flag_left, %r9
    movabsq $\flag_right, %r10
.endm

sequence_leaf sequence_shift
    cmpq $0, %rcx
    je 1f
    cmpq $1, %rcx
    je 2f
    cmpq $2, %rcx
    je 3f
    cmpq $3, %rcx
    je 4f
    cmpq $4, %rcx
    je 5f
    cmpq $5, %rcx
    je 6f
    cmpq $6, %rcx
    je 7f
    cmpq $7, %rcx
    je 8f
    cmpq $8, %rcx
    je 9f
    sequence_shift_state 0xffff000040000001, 63, 0x1122334455667788, 0xffffffffffffffff, 0
    jmp 10f
1:
    sequence_shift_state 0x1122334480000001, 0, 0xc001d00d5a5a5a5a, 0, 0
    jmp 10f
2:
    sequence_shift_state 0x1122334480000001, 32, 0x0123456789abcdef, 0, 1
    jmp 10f
3:
    sequence_shift_state 0x1122334480000001, 64, 0xfedcba9876543210, 0x7fffffffffffffff, 0xffffffffffffffff
    jmp 10f
4:
    sequence_shift_state 0x1122334480000001, 96, 0x55aa55aa55aa55aa, 1, 0
    jmp 10f
5:
    sequence_shift_state 0xfedcba9880000001, 1, 0xaa55aa55aa55aa55, 0x8000000000000000, 1
    jmp 10f
6:
    sequence_shift_state 0x1234567800000002, 1, 0x8000000000000001, 0x10, 1
    jmp 10f
7:
    sequence_shift_state 0x5a5a5a5affffffff, 2, 0x7ffffffffffffffe, 0x80, 0
    jmp 10f
8:
    sequence_shift_state 0xc001d00d80000001, 31, 0x8899aabbccddeeff, 0, 0
    jmp 10f
9:
    sequence_shift_state 0x1111222233334444, 33, 0x0102030405060708, 0, 1
10:
    cmpq %r10, %r9
    shrl %cl, %eax
    movq %rax, %r9
    cmovzq %r8, %rax
    # Capture only available flags before ADC intentionally replaces them.
    setc %r10b
    setp %ch
    setz %dl
    sets %dh
    movzbl %r10b, %r10d
    movzbl %ch, %ecx
    movzwl %dx, %edx
    movq $0, %r8
    adcq %r9, %r8
    shll $8, %ecx
    shll $16, %edx
    orl %ecx, %r10d
    orl %edx, %r10d
    sequence_return sequence_shift, r9, rax, r8, r10

sequence_leaf sequence_join
    sequence_inputs
    movq %rax, %rcx
    cmpq %rdx, %rcx
    jb 1f
    movq %rdx, %rax
    cmpq %rax, %rax
    jmp 2f
1:
    movb %dl, %ah
2:
    movq %rax, %r9
    movq $0, %r8
    adcq %rax, %r8
    movq %r8, %rcx
    sequence_six_flags
    sequence_return sequence_join, r9, rcx, rdx, r10

sequence_leaf sequence_stack, 56
    sequence_inputs
    # 0..31 is call shadow space. Both qwords are initialized before the word
    # and byte overlaps. The neighboring source slot must remain unchanged.
    movq %rax, 40(%rsp)
    movq %rdx, 48(%rsp)
    movw %dx, 42(%rsp)
    movb $0x5a, 47(%rsp)
    cmpq %rdx, %rax
    movq 40(%rsp), %rcx
    callq sequence_stack_reload
    movq %rax, %r9
    movq 48(%rsp), %rdx
    movq $0, %r8
    adcq %r9, %r8
    movq %r8, %rcx
    sequence_six_flags
    leaq 56(%rsp), %rsp
    sequence_return sequence_stack, r9, rdx, rcx, r10

# Existing direct-call recovery and Windows shadow/alignment rules apply. The
# helper changes only RAX; MOV preserves the caller's initialized carry flag.
.globl sequence_stack_reload
.if COFF
.seh_proc sequence_stack_reload
.else
.type sequence_stack_reload, @function
.endif
sequence_stack_reload:
.if COFF
    .seh_endprologue
    .section .drectve
    .ascii " -export:sequence_stack_reload"
    .text
.endif
    movq %rcx, %rax
    ret
.if COFF
.seh_endproc
.else
.size sequence_stack_reload, .-sequence_stack_reload
.section .note.GNU-stack,"",@progbits
.endif
