# CPU.3c: bounded scalar projections at one declared instruction boundary.
# RCX selects a finite initial-state vector; RDX selects destination/source/R8/flags.
# The selector is retained in R11 and does not affect the initialized observed state.
# COFF=0 permits the existing CPU.3a native-x64 bridge to audit these same bodies.
.ifndef COFF
.set COFF, 1
.endif
.text
.macro observation_leaf name
    .globl \name
.if COFF
    .seh_proc \name
.else
    .type \name, @function
.endif
\name:
.if COFF
    .seh_endprologue
    .section .drectve
    .ascii " -export:\name"
    .text
.endif
    movq %rdx, %r11
    # Erase the selector from RDX before finite-state initialization.
    movq $0, %rdx
.endm

.macro initial_state parent, source, witness, flag_left, flag_right
    movabsq $\parent, %rax
    movabsq $\source, %rdx
    movabsq $\witness, %r8
    movabsq $\flag_left, %r9
    movabsq $\flag_right, %r10
.endm

# All paths merge before flag initialization and the single instruction under test.
.macro alias_inputs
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
    initial_state 0x7fffffffffffff55, 0x80000000000000aa, 0x8899aabbccddeeff, 0xffffffffffffffff, 0
    jmp 8f
1:
    initial_state 0x1122334455667700, 0x8877665544332200, 0xc001d00d5a5a5a5a, 0, 0
    jmp 8f
2:
    initial_state 0xffeeddccbbaa990f, 0x0123456789abcd01, 0x0123456789abcdef, 0, 1
    jmp 8f
3:
    initial_state 0x13579bdf2468ac7f, 0xfedcba9876543201, 0xfedcba9876543210, 1, 0
    jmp 8f
4:
    initial_state 0x89abcdef012345ff, 0x76543210fedcba01, 0x55aa55aa55aa55aa, 0x8000000000000000, 1
    jmp 8f
5:
    initial_state 0x0123456789abcd80, 0xfedcba9876543280, 0xaa55aa55aa55aa55, 0x7fffffffffffffff, 0xffffffffffffffff
    jmp 8f
6:
    initial_state 0xf0e1d2c3b4a59681, 0x0f1e2d3c4b5a6901, 0x8000000000000001, 0x10, 1
    jmp 8f
7:
    initial_state 0x80000000000000fe, 0x7fffffffffffffff, 0x7ffffffffffffffe, 0x80, 0
8:
    cmpq %r10, %r9
.endm

# Save the complete destination before LAHF changes AH. SETO, LAHF and MOV do
# not change the flags being captured. Only then may projection selection CMP.
.macro six_flags
    seto %al
    lahf
    movzwl %ax, %eax
    movq %rax, %r10
.endm

# R9 is the saved full destination, RDX the source, R8 a distinct initialized
# non-destination witness, R10 the declared flag projection. There is one RET.
.macro return_projection name
    cmpq $0, %r11
    je 1f
    cmpq $1, %r11
    je 2f
    cmpq $2, %r11
    je 3f
    movq %r10, %rax
    jmp 4f
1:
    movq %r9, %rax
    jmp 4f
2:
    movq %rdx, %rax
    jmp 4f
3:
    movq %r8, %rax
4:
    ret
.if COFF
    .seh_endproc
.else
    .size \name, .-\name
.endif
.endm

observation_leaf observe_add_byte
    alias_inputs
    movq %rax, %rcx
    addb %dl, %cl
    movq %rcx, %r9
    six_flags
    return_projection observe_add_byte

observation_leaf observe_mov_ah
    alias_inputs
    movb %dl, %ah
    movq %rax, %r9
    six_flags
    return_projection observe_mov_ah

observation_leaf observe_mov_ax
    alias_inputs
    movw %dx, %ax
    movq %rax, %r9
    six_flags
    return_projection observe_mov_ax

observation_leaf observe_mov_eax
    alias_inputs
    movl %edx, %eax
    movq %rax, %r9
    six_flags
    return_projection observe_mov_eax

.macro shift_state parent, count, witness, flag_left, flag_right
    movabsq $\parent, %rax
    movq $\count, %rcx
    movabsq $\witness, %r8
    movabsq $\flag_left, %r9
    movabsq $\flag_right, %r10
.endm

observation_leaf observe_shr_dword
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
    shift_state 0xffff000040000001, 63, 0x1122334455667788, 0xffffffffffffffff, 0
    jmp 10f
1:
    shift_state 0x1122334480000001, 0, 0xc001d00d5a5a5a5a, 0, 0
    jmp 10f
2:
    shift_state 0x1122334480000001, 32, 0x0123456789abcdef, 0, 1
    jmp 10f
3:
    shift_state 0x1122334480000001, 64, 0xfedcba9876543210, 0x7fffffffffffffff, 0xffffffffffffffff
    jmp 10f
4:
    shift_state 0x1122334480000001, 96, 0x55aa55aa55aa55aa, 1, 0
    jmp 10f
5:
    shift_state 0xfedcba9880000001, 1, 0xaa55aa55aa55aa55, 0x8000000000000000, 1
    jmp 10f
6:
    shift_state 0x1234567800000002, 1, 0x8000000000000001, 0x10, 1
    jmp 10f
7:
    shift_state 0x5a5a5a5affffffff, 2, 0x7ffffffffffffffe, 0x80, 0
    jmp 10f
8:
    shift_state 0xc001d00d80000001, 31, 0x8899aabbccddeeff, 0, 0
    jmp 10f
9:
    shift_state 0x1111222233334444, 33, 0x0102030405060708, 0, 1
10:
    cmpq %r10, %r9
    shrl %cl, %eax
    # Preserve the entire source RCX before the four SETcc scratch projections.
    movq %rcx, %rdx
    setc %r9b
    setp %r10b
    setz %cl
    sets %ch
    movzbl %r9b, %r9d
    movzbl %r10b, %r10d
    movzwl %cx, %ecx
    shll $8, %r10d
    shll $16, %ecx
    orl %ecx, %r10d
    orl %r9d, %r10d
    movq %rax, %r9
    return_projection observe_shr_dword

.if !COFF
.section .note.GNU-stack,"",@progbits
.endif
