# CPU.3f test-only, operand-taking compositions of already admitted forms.
# Original pilot.s owns the leaf/finish macros. These templates introduce no
# production admission and require review before any expanded claim can qualify.

leaf cpuq_sub8
    subb %dl, %cl
    seto %al
    lahf
    movzwl %ax, %eax
    movzbl %cl, %r8d
    shll $16, %r8d
    orl %r8d, %eax
    finish cpuq_sub8

leaf cpuq_chain32
    # All high-half preparation precedes the low ADD that defines consumed CF.
    movl %ecx, %eax
    movq %rcx, %r8
    shrq $32, %r8
    movq %rdx, %r9
    shrq $32, %r9
    addl %edx, %eax
    adcl %r9d, %r8d
    shlq $32, %r8
    orq %r8, %rax
    finish cpuq_chain32

leaf cpuq_alias_consume
    movq %rcx, %rax
    movb %dl, %ah
    addw $1, %ax
    finish cpuq_alias_consume
