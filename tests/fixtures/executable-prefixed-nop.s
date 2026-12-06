# Each function executes LLVM's ten-byte padding NOP, nopw %cs:0x0(%rax,%rax,1).
# Explicit bytes keep an assembler from choosing another padding encoding.
.macro cs_nopw
    .byte 0x66, 0x2e, 0x0f, 0x1f, 0x84, 0x00, 0x00, 0x00, 0x00, 0x00
.endm

.text
# An inferred leaf without unwind data. RAX holds a non-canonical decorative
# address. CMP's flags select the fallthrough, which returns R8 XOR R9.
inferred_leaf:
    cs_nopw
    cmpq %rdx, %rcx
    cs_nopw
    jae 1f
    cs_nopw
    movq %r8, %rax
    xorq %r9, %rax
    ret
1:
    xorl %eax, %eax
    ret

# A recorded function. ADD leaves RAX zero with CF set. ADC consumes that carry
# after the NOP.
.seh_proc recorded
recorded:
    .seh_endprologue
    movq %rcx, %rax
    addq %rdx, %rax
    cs_nopw
    adcq %r8, %rax
    cs_nopw
    ret
.seh_endproc

.globl entry
.seh_proc entry
entry:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    # The R8 and R9 sentinels have nonzero upper halves, so a 32-bit write would be
    # visible.
    movabsq $0x7ff0000000000000, %rax
    movabsq $0x0123456789abcdef, %r8
    movabsq $0xfedcba9876543210, %r9
    cs_nopw
    movl $1, %ecx
    movl $2, %edx
    call inferred_leaf
    cmpq $-1, %rax
    jne failed

    movabsq $0x8000000000000000, %rcx
    movq %rcx, %rdx
    call recorded
    movabsq $0x0123456789abcdf0, %r10
    cmpq %r10, %rax
    jne failed
    movabsq $0x0123456789abcdef, %r10
    cmpq %r10, %r8
    jne failed
    movabsq $0xfedcba9876543210, %r10
    cmpq %r10, %r9
    jne failed
    movl $42, %eax
    jmp done
failed:
    movl $1, %eax
done:
    addq $40, %rsp
    ret
.seh_endproc
