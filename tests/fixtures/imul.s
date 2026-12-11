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
# Keep opcode 69 even when the immediate fits in a signed byte.
.macro multiply modrm, immediate
    .byte 0x69, \modrm
    .long \immediate
.endm

leaf entry
    multiply 0xc1, 65521 # EAX <- ECX * imm32; incoming RAX is unavailable.
    finish
leaf alias
    movq %rcx, %rax
    multiply 0xc0, -1
    finish
leaf carry
    cmpq %rcx, %rcx
    multiply 0xc1, 65521
    setc %dl
    movzbl %dl, %edx
    addq %rdx, %rax
    finish
leaf overflow
    cmpq %rcx, %rcx
    multiply 0xc1, 65521
    seto %dl
    movzbl %dl, %edx
    addq %rdx, %rax
    finish
leaf redefine
    multiply 0xc1, 65521
    cmpl $0, %eax
    setz %dl
    movzbl %dl, %edx
    addq %rdx, %rax
    finish
leaf dependency
    multiply 0xc1, 65521
    addl $17, %eax
    finish
leaf source_unavailable
    .byte 0x41, 0x69, 0xc0
    .long 65521 # EAX <- R8D * imm32; R8 is not a pair-entry argument.
    finish
leaf zero_source_unavailable
    .byte 0x41, 0x69, 0xc0
    .long 0 # A zero immediate does not waive the source proof.
    finish
.macro unavailable name, consumer:vararg
leaf \name
    cmpq %rcx, %rdx
    multiply 0xc1, 65521
    \consumer
    finish
.endm
unavailable zero_flag, setz %dl
unavailable sign_flag, sets %dl
unavailable parity_flag, setp %dl
unavailable auxiliary_flag, lahf
leaf joined_zero_flag
    cmpq %rcx, %rdx
    je 1f
    multiply 0xc1, 65521
    jmp 2f
1:
    movl %ecx, %eax
2:
    setz %dl
    finish
leaf memory_immediate
    .byte 0x69, 0x01
    .long 65521
    finish
leaf immediate_byte
    .byte 0x6b, 0xc1, 0x03
    finish
leaf immediate_word
    .byte 0x66, 0x69, 0xc1, 0xf1, 0xff
    finish
leaf immediate_qword
    .byte 0x48, 0x69, 0xc1
    .long 65521
    finish
leaf implicit_multiply
    .byte 0xf7, 0xe9
    finish
leaf unsigned_multiply
    .byte 0xf7, 0xe1
    finish
