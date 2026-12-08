	.text
	.def	@feat.00;
	.scl	3;
	.type	0;
	.endef
	.globl	@feat.00
.set @feat.00, 0
	.file	"host0-shared.ll"
	.def	host0_sum6;
	.scl	2;
	.type	32;
	.endef
	.globl	host0_sum6
	.p2align	4, 0x90
host0_sum6:
.seh_proc host0_sum6
	pushq	%rsi
	.seh_pushreg %rsi
	subq	$32, %rsp
	.seh_stackalloc 32
	.seh_endprologue
	movq	80(%rsp), %rax
	addq	%rdx, %rcx
	addq	%r8, %rcx
	addq	%r9, %rcx
	addq	88(%rsp), %rax
	addq	%rax, %rcx
	movq	host0_state(%rip), %rsi
	callq	host0_external
	addq	%rsi, %rax
	movq	%rax, host0_state(%rip)
	addq	$32, %rsp
	popq	%rsi
	retq
	.seh_endproc

	.data
	.globl	host0_state
	.p2align	3, 0x0
host0_state:
	.quad	7

	.globl	host0_slot
	.p2align	3, 0x0
host0_slot:
	.quad	host0_state

