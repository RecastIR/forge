.text
.macro leaf name
    .globl \name
    .seh_proc \name
\name:
    .seh_endprologue
    .section .drectve
    .ascii " -export:\name"
    .text
.endm
.macro finish
    retq
    .seh_endproc
.endm
.macro initialize
    movq %rcx, 8(%rsp)
    movq %rdx, %rax
.endm
.macro and32
    .byte 0x81, 0x64, 0x24, 0x08
    .long 0xffff
.endm
.macro cmp32
    .byte 0x81, 0x7c, 0x24, 0x08
    .long 0xfff0
.endm
.macro cmp64
    .byte 0x48, 0x81, 0x7c, 0x24, 0x08
    .long -1
.endm
leaf entry
    initialize
    and32
    movq 8(%rsp), %rax
    finish
leaf compare_register
    initialize
    cmpl %eax, 8(%rsp)
    setb %al
    movzbl %al, %eax
    finish
leaf compare_immediate
    initialize
    cmp32
    lahf
    movzbl %ah, %eax
    finish
leaf compare_qword
    initialize
    cmp64
    setz %al
    movzbl %al, %eax
    finish
leaf logical_register
    initialize
    orl 8(%rsp), %eax
    finish
leaf signed_branch
    initialize
    cmpl %eax, 8(%rsp)
    jl 1f
    movl $0, %eax
    retq
1:
    movl $1, %eax
    finish
leaf unsigned_branch
    initialize
    cmp32
    jb 1f
    movl $0, %eax
    retq
1:
    movl $1, %eax
    finish
leaf defined_logical_flags
    initialize
    and32
    setc %al
    seto %dl
    setp %cl
    sets %r8b
    setz %r9b
    movzbl %al, %eax
    finish
leaf redefine
    initialize
    and32
    cmp32
    lahf
    movzbl %ah, %eax
    finish
leaf read_only_compare
    cmpl %ecx, constant(%rip)
    setb %al
    movzbl %al, %eax
    finish
leaf read_only_or
    movq %rcx, %rax
    orl constant(%rip), %eax
    finish
leaf read_only_qword
    .byte 0x48, 0x81, 0x3d
    .long constant - . - 8
    .long -1
    setz %al
    movzbl %al, %eax
    finish
leaf and_auxiliary_flag
    initialize
    and32
    lahf
    finish
leaf or_auxiliary_flag
    initialize
    orl 8(%rsp), %eax
    lahf
    finish
leaf joined_auxiliary_flag
    initialize
    cmpq %rcx, %rdx
    je 1f
    and32
1:
    lahf
    finish
leaf or_destination_unavailable
    movq %rcx, 8(%rsp)
    orl 8(%rsp), %eax
    finish
leaf compare_source_unavailable
    movq %rcx, 8(%rsp)
    cmpl %eax, 8(%rsp)
    movl $0, %eax
    finish
leaf address_unavailable
    movq %rcx, %rax
    orl (%r8), %eax
    finish
leaf immutable_destination
    .byte 0x81, 0x25
    .long constant - . - 8
    .long 0xffff
    movl $0, %eax
    finish
leaf unsupported_and_byte_immediate
    movq %rcx, 8(%rsp)
    andl $1, 8(%rsp)
    finish
leaf unsupported_or_qword
    initialize
    orq 8(%rsp), %rax
    finish
leaf unsupported_compare_qword_register
    initialize
    cmpq %rax, 8(%rsp)
    finish
leaf unsupported_address_size
    .byte 0x67, 0x0b, 0x01
    finish
leaf unsupported_lock
    .byte 0xf0, 0x81, 0x21
    .long 0xffff
    finish
.section .rdata,"dr"
constant:
    .quad -1
