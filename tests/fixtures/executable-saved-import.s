# SDK-free PE entry. The runner defines slot, padding and mutually selected switches.
.text
.globl entry, site
.seh_proc entry
entry:
.ifdef inherited
    # The same body entered via a tail transfer has no fresh CALL frame.
    .seh_endprologue
    jmp inherited_body
.seh_endproc
.seh_proc inherited_body
inherited_body:
.endif
    subq $72, %rsp
    .seh_stackalloc 72
    .seh_endprologue
    .ifdef missing_init
        # Bypass every call as well as the save on only one incoming path.
        movl cell(%rip), %ecx
        testl %ecx, %ecx
        jne .Lreload
    .endif
    movl $42, %ecx
    callq *__imp_SetLastError(%rip)

# Seed observable state before saving. Calls that inspect it have unknown
# effects and therefore belong after the last dispatch through the save.
.ifdef qualified
    callq *__imp__errno(%rip)
    movl $65, (%rax)
    .ifdef null_error
        xorl %ecx, %ecx
    .else
        leaq string(%rip), %rcx
    .endif
    leaq string+2(%rip), %rdx
    movq __imp__stricmp(%rip), %rax
    movq %rax, slot(%rsp)
    callq *%rax
    .ifdef null_error
        cmpl $0x7fffffff, %eax
    .else
        cmpl $-1, %eax
    .endif
    jne .Lfailed

    .ifdef repeated
        leaq string(%rip), %rcx
        xorl %edx, %edx
        movq slot(%rsp), %rax
        callq *%rax
        cmpl $0x7fffffff, %eax
        jne .Lfailed
    .endif
    leaq string+2(%rip), %rcx
    leaq string(%rip), %rdx
.else
.ifdef missing_binding
    leaq string(%rip), %rcx
    leaq string+2(%rip), %rdx
    movq __imp__stricmp(%rip), %rax
    movq %rax, slot(%rsp)
    .ifdef unresolved
        callq *%rax
        testl %eax, %eax
        jne .Lreload
        jmp .Ldone
    .endif
.else
    # Keep both function identities observable independently of execution.
    movq __imp_SetLastError(%rip), %r11
    .ifdef split
        callq *__imp_GetLastError(%rip)
        testl %eax, %eax
        .ifdef live
            je .Lother
        .else
            jne .Lother
        .endif
    .endif
    .ifdef pivot
        # Same runtime bits, but this coordinate change has no frame proof.
        movq %rsp, %r10
        movq %r10, %rsp
    .endif
    .ifdef replacement
        movq %r11, slot(%rsp)
    .endif
    .ifdef bad_slot
        movq __imp_GetLastError+1(%rip), %rax
    .else
        movq __imp_GetLastError(%rip), %rax
    .endif
    .ifdef producer_alias
        movb $0, %ah
    .endif
    .ifndef direct
        .ifdef narrow
            movl %eax, slot(%rsp)
        .else
            movq %rax, slot(%rsp)
        .endif
    .endif
    .ifdef table
        # One table edge goes straight to the reload. The other goes via
        # a replacement save, with only sequential flow into the join.
        xorl %ecx, %ecx
        cmpl $1, %ecx
        ja .Lfailed
        movl %ecx, %eax
        leaq .Lchoices(%rip), %r8
        movslq (%r8,%rax,4), %rax
        addq %r8, %rax
        jmp *%rax
.Lreplace:
        .ifdef different
            movq __imp_SetLastError(%rip), %rax
        .else
            movq __imp_GetLastError(%rip), %rax
        .endif
        movq %rax, slot(%rsp)
    .endif
    .ifdef across
        callq *%rax
        testl %eax, %eax
        jne .Lreload
        jmp .Lfailed
    .endif
    .ifdef disjoint
        movq $0, slot-8(%rsp)
    .endif
    .ifdef partial
        movb $0, slot+7(%rsp)
    .endif
    .ifdef overlap
        movl $0, slot-2(%rsp)
    .endif
    .ifdef implicit_store
        rep stosq
    .endif
    .ifdef locked_store
        lock cmpxchgq %r11, slot(%rsp)
    .endif
    .ifdef shifted
        subq $16, %rsp
    .endif
    .ifdef alias
        leaq slot(%rsp), %rdx
        movq %rdx, cell(%rip)
        movq cell(%rip), %rcx
        movb $0, (%rcx)
    .endif
    .ifdef output
        movq %r11, 48(%rsp)
        leaq slot(%rsp), %rcx
        leaq 48(%rsp), %rdx
        movl $8, %r8d
        callq *__imp_memcpy(%rip)
    .endif
    .ifdef outgoing
        # Fifth argument overlaps the save. Recovery-only control.
        xorl %ecx, %ecx
        leaq 48(%rsp), %rdx
        xorl %r8d, %r8d
        leaq 40(%rsp), %r9
        callq *__imp_WriteFile(%rip)
    .endif
    .ifdef guest
        callq overwrite
    .endif
    .ifdef split
        jmp .Lreload
.Lother:
        .ifdef resumed
            callq helper
        .endif
        .ifdef terminal
            movl $42, %ecx
            callq *__imp_ExitProcess(%rip)
        .else
            .ifdef frame_mismatch
                subq $16, %rsp
            .endif
            .ifndef bypass
                .ifdef different
                    movq __imp_SetLastError(%rip), %rax
                .else
                    movq __imp_GetLastError(%rip), %rax
                .endif
                .ifndef direct
                    movq %rax, slot(%rsp)
                .endif
            .endif
            jmp .Lreload
        .endif
    .endif
.endif
.endif
.Lreload:
    .rept padding
        nop
    .endr
.ifndef direct
    .ifdef narrow_reload
        movl slot(%rsp), %eax
    .else
        movq slot(%rsp), %rax
    .endif
    .ifdef observe
        # Check the saved bytes as data. Only a fresh IAT load supplies the CALL.
        .ifdef output
            movq __imp_SetLastError(%rip), %rdx
        .else
            movq __imp_GetLastError(%rip), %rdx
        .endif
        cmpq %rdx, %rax
        jne .Lfailed
        movq __imp_GetLastError(%rip), %rax
    .endif
.endif
site:
    callq *%rax
    .ifdef qualified
        cmpl $1, %eax
        jne .Lfailed
        callq *__imp__errno(%rip)
        movl (%rax), %edx
        cmpl $expected_errno, %edx
        jne .Lfailed
        callq *__imp_GetLastError(%rip)
    .endif
    .ifdef shifted
        addq $16, %rsp
    .endif
    jmp .Ldone
.Lfailed:
    xorl %eax, %eax
.Ldone:
    addq $72, %rsp
    retq
.seh_endproc

.ifdef resumed
.seh_proc helper
helper:
    .seh_endprologue
    xorl %eax, %eax
    retq
.seh_endproc
.endif
.ifdef guest
.seh_proc overwrite
overwrite:
    .seh_endprologue
    movq $0, slot+8(%rsp)
    retq
.seh_endproc
.endif

.data
cell:
    .quad 0
.section .rdata,"dr"
string:
    .asciz "a", "b"
    .quad entry

.ifdef table
.section .jtab,"dr"
.Lchoices:
    .long .Lreload-.Lchoices, .Lreplace-.Lchoices
.endif
