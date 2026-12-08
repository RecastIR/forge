# Original CPU.3a probes. COFF=1 is supplied by the capture driver.
.ifndef COFF
.set COFF, 0
.endif
.text
.macro leaf name
    .globl \name
.if COFF
    .seh_proc \name
.else
    .type \name, @function
.endif
\name:
.if COFF
    .seh_endprologue
.endif
.endm
.macro finish name
    retq
.if COFF
    .seh_endproc
.else
    .size \name, .-\name
.endif
.endm

# Result byte, six defined ADD flags, and LAHF's fixed bits are all observed.
leaf cpuq_add8
    addb %dl, %cl
    seto %al
    lahf
    movzwl %ax, %eax
    movzbl %cl, %r8d
    shll $16, %r8d
    orl %r8d, %eax
    finish cpuq_add8

leaf cpuq_alias8
    movq %rcx, %rax
    movb %dl, %ah
    finish cpuq_alias8

leaf cpuq_alias16
    movq %rcx, %rax
    movw %dx, %ax
    finish cpuq_alias16

leaf cpuq_alias32
    movq %rcx, %rax
    movl %edx, %eax
    finish cpuq_alias32

# All effective counts are 0..31; zero preserves the preceding CMP flags.
# Return result32 plus CF/PF/ZF/SF in bits 32/40/48/56. AF and OF are not read.
leaf cpuq_shift32
    movl %ecx, %eax
    movq %rdx, %rcx
    cmpq %rdx, %rdx
    shrl %cl, %eax
    setc %r8b
    setp %r9b
    setz %dl
    sets %dh
    movzbl %r8b, %r8d
    movzbl %r9b, %r9d
    movzwl %dx, %edx
    shlq $32, %r8
    shlq $40, %r9
    shlq $48, %rdx
    orq %r8, %rax
    orq %r9, %rax
    orq %rdx, %rax
    finish cpuq_shift32

# MOV and LEA must preserve CMP's carry until JB consumes it.
leaf cpuq_sequence
    cmpq %rdx, %rcx
    movq %rcx, %r8
    leaq 17(%r8), %rax
    jb 1f
    movq %rdx, %rax
1:
    finish cpuq_sequence

# Observe every byte of one slot after a partial write, then restore RSP.
# No observation of untouched stack bytes or fault/partial-commit behavior.
leaf cpuq_memory
    subq $24, %rsp
    movq %rcx, 8(%rsp)
    movw %dx, 10(%rsp)
    movq 8(%rsp), %rax
    addq $24, %rsp
    finish cpuq_memory

.if !COFF
.section .note.GNU-stack,"",@progbits
.endif
