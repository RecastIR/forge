# A2.REC.8 synthetic fixture: the REC.1 shared-tail bytes as two inferred leaves.
# cases.py replaces the marker comments. The leaves carry no unwind records.
.text
.globl root, leaf0, leaf4

.seh_proc root
root:
    subq $40, %rsp
    .seh_stackalloc 40
    .seh_endprologue
    movl $1, %eax
    # calls
    addq $40, %rsp
    retq
.seh_endproc

.p2align 4, 0xcc
leaf0:
    .byte 0xeb, 0x06, 0xcc, 0xcc
leaf4:
    # leaf4_bytes
    .byte 0xc3
