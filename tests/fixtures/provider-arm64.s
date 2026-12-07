# The incompatible-machine control of the provider-pair fixture: the same exports,
# data and DIR64-relocated pointer as provider.s, assembled for ARM64. An AMD64
# application cannot load it.

.text
.globl provider_add
provider_add:
    adrp x8, provider_total_ref
    ldr x8, [x8, :lo12:provider_total_ref]
    ldr w9, [x8]
    add w0, w9, w0
    str w0, [x8]
    ret

.globl provider_ref
provider_ref:
    adrp x8, provider_total_ref
    ldr x0, [x8, :lo12:provider_total_ref]
    ret

.globl provider_self
provider_self:
    adrp x0, provider_add
    add x0, x0, :lo12:provider_add
    ret

.data
.balign 8
provider_total_ref:
    .quad provider_total

.globl provider_total
.balign 4
provider_total:
    .long 0
