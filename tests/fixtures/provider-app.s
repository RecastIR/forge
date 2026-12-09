# provider-app.exe, the application half of the RTP.4a.0 provider-pair fixture.
# It is CRT-free, links at a fixed base without relocations, and imports three
# functions and one data object by name from ForgeProvider.dll. Its only platform
# imports report the observations and end the process.
#
# The original entry reads the provider_total import slot, calls provider_ref, reads
# the provider_add import slot and calls provider_self. It writes the address line
# and only then compares the relocated pointer with the data slot and provider_self
# with the function slot. Nothing is stored before both comparisons pass. It then
# stores 40 through the data slot, calls provider_add(2), reads provider_total
# through the data slot, writes the storage line, checks the sum and the read in
# that order, and exits through ExitProcess. Exit statuses:
#   42  every check passed
#   10  provider_ref() differs from the imported provider_total address
#   11  provider_self() differs from the imported provider_add address
#   12  provider_add(2) did not return 42
#   13  the direct read of provider_total after provider_add is not 42
#   20  an observation line could not be written completely to standard output
#
# Output, one LF-terminated line each, with lowercase zero-padded hexadecimal:
#   provider-pair/1 app=<16> total=<16> ref=<16> add=<16> self=<16>
#   provider-pair/1 sum=<8> read=<8>
# app is the RIP-relative address of the generated process entry, not the program
# entry that it calls. total and add are the import slot
# values, ref and self the provider results, sum the provider_add result and read
# the 32-bit value read through the data slot.

.macro put_hex value, field, digits
    movq \value, %rcx
    leaq \field(%rip), %rdx
    movl $\digits, %r8d
    callq format_hex
.endm

.text
.globl entry
.seh_proc entry
entry:
    pushq %rbx
    .seh_pushreg %rbx
    pushq %rsi
    .seh_pushreg %rsi
    pushq %rdi
    .seh_pushreg %rdi
    pushq %r12
    .seh_pushreg %r12
    pushq %r13
    .seh_pushreg %r13
    subq $48, %rsp
    .seh_stackalloc 48
    .seh_endprologue
    movq __imp_provider_total(%rip), %rbx
    callq *__imp_provider_ref(%rip)
    movq %rax, %rsi
    movq __imp_provider_add(%rip), %rdi
    callq *__imp_provider_self(%rip)
    movq %rax, %r12
    leaq forge_process_entry(%rip), %r13

    put_hex %r13, address_app, 16
    put_hex %rbx, address_total, 16
    put_hex %rsi, address_ref, 16
    put_hex %rdi, address_add, 16
    put_hex %r12, address_self, 16
    leaq address_line(%rip), %rcx
    movl $address_end-address_line, %edx
    callq emit

    movl $10, %ecx
    cmpq %rbx, %rsi
    jne .Lexit
    movl $11, %ecx
    cmpq %rdi, %r12
    jne .Lexit

    movl $40, (%rbx)
    movl $2, %ecx
    callq *__imp_provider_add(%rip)
    movl %eax, %esi
    movl (%rbx), %edi

    put_hex %rsi, storage_sum, 8
    put_hex %rdi, storage_read, 8
    leaq storage_line(%rip), %rcx
    movl $storage_end-storage_line, %edx
    callq emit

    movl $12, %ecx
    cmpl $42, %esi
    jne .Lexit
    movl $13, %ecx
    cmpl $42, %edi
    jne .Lexit
    movl $42, %ecx
.Lexit:
    callq *__imp_ExitProcess(%rip)
.seh_endproc

# Writes RCX as R8D lowercase hexadecimal digits ending before RDX + R8D.
# A leaf: it changes only RAX, RCX and R8.
format_hex:
    movl %ecx, %eax
    andl $15, %eax
    addl $48, %eax
    cmpl $58, %eax
    jb 1f
    addl $39, %eax
1:  movb %al, -1(%rdx,%r8)
    shrq $4, %rcx
    decl %r8d
    jnz format_hex
    retq

# Writes EDX bytes at RCX to standard output, or exits with status 20.
.seh_proc emit
emit:
    pushq %rbx
    .seh_pushreg %rbx
    pushq %rsi
    .seh_pushreg %rsi
    subq $56, %rsp
    .seh_stackalloc 56
    .seh_endprologue
    movq %rcx, %rbx
    movl %edx, %esi
    # The DWORD selector is valid even with all upper RCX bits set.
    movq $-11, %rcx
    callq *__imp_GetStdHandle(%rip)
    movq %rax, %rcx
    movq %rbx, %rdx
    movl %esi, %r8d
    leaq 40(%rsp), %r9
    movl $0, 40(%rsp)
    movq $0, 32(%rsp)
    callq *__imp_WriteFile(%rip)
    testl %eax, %eax
    jz 1f
    cmpl %esi, 40(%rsp)
    jne 1f
    addq $56, %rsp
    popq %rsi
    popq %rbx
    retq
1:  movl $20, %ecx
    callq *__imp_ExitProcess(%rip)
.seh_endproc

.data
address_line:
    .ascii "provider-pair/1 app="
address_app:
    .space 16, 0x3f
    .ascii " total="
address_total:
    .space 16, 0x3f
    .ascii " ref="
address_ref:
    .space 16, 0x3f
    .ascii " add="
address_add:
    .space 16, 0x3f
    .ascii " self="
address_self:
    .space 16, 0x3f
    .ascii "\n"
address_end:

storage_line:
    .ascii "provider-pair/1 sum="
storage_sum:
    .space 8, 0x3f
    .ascii " read="
storage_read:
    .space 8, 0x3f
    .ascii "\n"
storage_end:
