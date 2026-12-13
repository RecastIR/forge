# SDK-free PE entry. The runner defines slot, padding and mutually selected switches.
.text
.globl entry, site
.seh_proc entry
entry:
    subq $72, %rsp
    .seh_stackalloc 72
    .seh_endprologue
    movl $42, %ecx
    callq *__imp_SetLastError(%rip)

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
    # Observe both function addresses even when the final target is redirected in IR.
    movq __imp_SetLastError(%rip), %r11
    .ifdef split
        callq *__imp_GetLastError(%rip)
        testl %eax, %eax
        jne .Lother
    .endif
    .ifdef bad_slot
        movq __imp_GetLastError+1(%rip), %rax
    .else
        movq __imp_GetLastError(%rip), %rax
    .endif
    .ifndef direct
        .ifdef narrow
            movl %eax, slot(%rsp)
        .else
            movq %rax, slot(%rsp)
        .endif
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
.Lreload:
    .rept padding
        nop
    .endr
.ifndef direct
    movq slot(%rsp), %rax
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
