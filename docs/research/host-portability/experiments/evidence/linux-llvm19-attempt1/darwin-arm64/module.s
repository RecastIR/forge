	.section	__TEXT,__text,regular,pure_instructions
	.build_version macos, 15, 0
	.globl	_host0_sum6
	.p2align	2
_host0_sum6:
	.cfi_startproc
	stp	x20, x19, [sp, #-32]!
	.cfi_def_cfa_offset 32
	stp	x29, x30, [sp, #16]
	.cfi_offset w30, -8
	.cfi_offset w29, -16
	.cfi_offset w19, -24
	.cfi_offset w20, -32
	add	x8, x0, x1
	add	x9, x2, x3
	adrp	x19, _host0_state@PAGE
	add	x10, x4, x5
	add	x8, x8, x9
	ldr	x20, [x19, _host0_state@PAGEOFF]
	add	x0, x8, x10
	bl	_host0_external
	ldp	x29, x30, [sp, #16]
	add	x0, x0, x20
	str	x0, [x19, _host0_state@PAGEOFF]
	ldp	x20, x19, [sp], #32
	.cfi_def_cfa_offset 0
	.cfi_restore w30
	.cfi_restore w29
	.cfi_restore w19
	.cfi_restore w20
	ret
	.cfi_endproc

	.section	__DATA,__data
	.globl	_host0_state
	.p2align	3, 0x0
_host0_state:
	.quad	7

	.globl	_host0_slot
	.p2align	3, 0x0
_host0_slot:
	.quad	_host0_state

.subsections_via_symbols
