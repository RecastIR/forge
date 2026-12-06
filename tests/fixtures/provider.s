# ForgeProvider.dll, the provider half of the RTP.4a.0 provider-pair fixture.
# The DLL has no entry point, imports, TLS or CRT. Every function is a Windows x64
# leaf: it changes no nonvolatile register, never moves RSP and needs no unwind record.
#
# provider_total_ref is an initialized pointer. Its file value is the preferred-base
# address of provider_total, so loading the DLL away from its preferred base must apply
# one IMAGE_REL_BASED_DIR64 relocation to it. provider_add writes through the stored
# pointer. It never forms the address from RIP, so the shared update depends on the
# relocation. provider_self, in contrast, forms its result from RIP.
#
# The generator defines both switches. decoy_pointer stores the address of a private
# object in provider_total_ref. decoy_self returns another valid function. Neither
# changes the code size, the data layout or the relocation inventory.

.text
.globl provider_add
# int32 provider_add(int32 value): adds ECX to *provider_total_ref and returns the sum.
provider_add:
    movq provider_total_ref(%rip), %rax
    addl %ecx, (%rax)
    movl (%rax), %eax
    retq

.globl provider_ref
# void *provider_ref(void): returns the stored pointer, not a recomputed address.
provider_ref:
    movq provider_total_ref(%rip), %rax
    retq

.globl provider_self
# void *provider_self(void): the RIP-relative address of provider_add.
provider_self:
.if decoy_self
    leaq provider_other(%rip), %rax
.else
    leaq provider_add(%rip), %rax
.endif
    retq

# A valid, unexported function. Only the function-address control returns it.
provider_other:
    xorl %eax, %eax
    retq

.data
.balign 8
provider_total_ref:
.if decoy_pointer
    .quad provider_decoy
.else
    .quad provider_total
.endif

.globl provider_total
.balign 4
provider_total:
    .long 0

# A private writable object that the pointer control refers to instead.
provider_decoy:
    .long 0
