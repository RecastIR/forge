; CONC.2a optimization-only probes. Never execute plain/volatile races.
; No alias/privacy/authority inference comes from guest address spelling.
; Inspect with LLVM 23.1.5 at verify-only O0 and default<O2>, then llc O0/O2.
; Absence of a transformation is an observation, not a contractual prohibition.
; The checked native concurrency fixture is separate in native.cpp.
source_filename = "shared-scalar-optimization"

declare void @opaque_event(ptr)
declare i1 @authorize(ptr, i64, i1)

define i32 @repeat_load_plain(ptr %p) {
entry:
  %a = load i32, ptr %p, align 4
  %b = load i32, ptr %p, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define void @repeat_store_plain(ptr %p) {
entry:
  store i32 1, ptr %p, align 4
  store i32 2, ptr %p, align 4
  ret void
}

define i32 @forward_plain(ptr %p) {
entry:
  store i32 7, ptr %p, align 4
  %v = load i32, ptr %p, align 4
  ret i32 %v
}

define i32 @poll_plain(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %timeout, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %again ]
  %v = load i32, ptr %p, align 4
  %seen = icmp ne i32 %v, 0
  br i1 %seen, label %found, label %again
again:
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %timeout, label %loop
found:
  ret i32 %v
timeout:
  ret i32 0
}

define i32 @licm_plain(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %zero, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %loop ]
  %sum = phi i32 [ 0, %entry ], [ %added, %loop ]
  %v = load i32, ptr %p, align 4
  %added = add i32 %sum, %v
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %exit, label %loop
exit:
  ret i32 %added
zero:
  ret i32 0
}

define i32 @opaque_plain(ptr %p) {
entry:
  %a = load i32, ptr %p, align 4
  call void @opaque_event(ptr %p)
  %b = load i32, ptr %p, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @alias_plain(ptr %base, i64 %offset) {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %q = getelementptr i8, ptr %base, i64 %offset
  %a = load i32, ptr %p, align 4
  store i32 19, ptr %q, align 4
  %b = load i32, ptr %p, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @order_plain(ptr %p, ptr %q) {
entry:
  store i32 1, ptr %p, align 4
  %v = load i32, ptr %q, align 4
  store i32 2, ptr %p, align 4
  ret i32 %v
}

define i32 @validation_plain(ptr %p) {
entry:
  %allowed = call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %denied
access:
  %v = load i32, ptr %p, align 4
  ret i32 %v
denied:
  ret i32 -1
}

define i32 @repeat_load_volatile(ptr %p) {
entry:
  %a = load volatile i32, ptr %p, align 4
  %b = load volatile i32, ptr %p, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define void @repeat_store_volatile(ptr %p) {
entry:
  store volatile i32 1, ptr %p, align 4
  store volatile i32 2, ptr %p, align 4
  ret void
}

define i32 @forward_volatile(ptr %p) {
entry:
  store volatile i32 7, ptr %p, align 4
  %v = load volatile i32, ptr %p, align 4
  ret i32 %v
}

define i32 @poll_volatile(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %timeout, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %again ]
  %v = load volatile i32, ptr %p, align 4
  %seen = icmp ne i32 %v, 0
  br i1 %seen, label %found, label %again
again:
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %timeout, label %loop
found:
  ret i32 %v
timeout:
  ret i32 0
}

define i32 @licm_volatile(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %zero, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %loop ]
  %sum = phi i32 [ 0, %entry ], [ %added, %loop ]
  %v = load volatile i32, ptr %p, align 4
  %added = add i32 %sum, %v
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %exit, label %loop
exit:
  ret i32 %added
zero:
  ret i32 0
}

define i32 @opaque_volatile(ptr %p) {
entry:
  %a = load volatile i32, ptr %p, align 4
  call void @opaque_event(ptr %p)
  %b = load volatile i32, ptr %p, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @alias_volatile(ptr %base, i64 %offset) {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %q = getelementptr i8, ptr %base, i64 %offset
  %a = load volatile i32, ptr %p, align 4
  store volatile i32 19, ptr %q, align 4
  %b = load volatile i32, ptr %p, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @order_volatile(ptr %p, ptr %q) {
entry:
  store volatile i32 1, ptr %p, align 4
  %v = load volatile i32, ptr %q, align 4
  store volatile i32 2, ptr %p, align 4
  ret i32 %v
}

define i32 @validation_volatile(ptr %p) {
entry:
  %allowed = call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %denied
access:
  %v = load volatile i32, ptr %p, align 4
  ret i32 %v
denied:
  ret i32 -1
}

define i32 @repeat_load_unordered(ptr %p) {
entry:
  %a = load atomic i32, ptr %p unordered, align 4
  %b = load atomic i32, ptr %p unordered, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define void @repeat_store_unordered(ptr %p) {
entry:
  store atomic i32 1, ptr %p unordered, align 4
  store atomic i32 2, ptr %p unordered, align 4
  ret void
}

define i32 @forward_unordered(ptr %p) {
entry:
  store atomic i32 7, ptr %p unordered, align 4
  %v = load atomic i32, ptr %p unordered, align 4
  ret i32 %v
}

define i32 @poll_unordered(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %timeout, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %again ]
  %v = load atomic i32, ptr %p unordered, align 4
  %seen = icmp ne i32 %v, 0
  br i1 %seen, label %found, label %again
again:
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %timeout, label %loop
found:
  ret i32 %v
timeout:
  ret i32 0
}

define i32 @licm_unordered(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %zero, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %loop ]
  %sum = phi i32 [ 0, %entry ], [ %added, %loop ]
  %v = load atomic i32, ptr %p unordered, align 4
  %added = add i32 %sum, %v
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %exit, label %loop
exit:
  ret i32 %added
zero:
  ret i32 0
}

define i32 @opaque_unordered(ptr %p) {
entry:
  %a = load atomic i32, ptr %p unordered, align 4
  call void @opaque_event(ptr %p)
  %b = load atomic i32, ptr %p unordered, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @alias_unordered(ptr %base, i64 %offset) {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %q = getelementptr i8, ptr %base, i64 %offset
  %a = load atomic i32, ptr %p unordered, align 4
  store atomic i32 19, ptr %q unordered, align 4
  %b = load atomic i32, ptr %p unordered, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @order_unordered(ptr %p, ptr %q) {
entry:
  store atomic i32 1, ptr %p unordered, align 4
  %v = load atomic i32, ptr %q unordered, align 4
  store atomic i32 2, ptr %p unordered, align 4
  ret i32 %v
}

define i32 @validation_unordered(ptr %p) {
entry:
  %allowed = call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %denied
access:
  %v = load atomic i32, ptr %p unordered, align 4
  ret i32 %v
denied:
  ret i32 -1
}

define i32 @repeat_load_monotonic(ptr %p) {
entry:
  %a = load atomic i32, ptr %p monotonic, align 4
  %b = load atomic i32, ptr %p monotonic, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define void @repeat_store_monotonic(ptr %p) {
entry:
  store atomic i32 1, ptr %p monotonic, align 4
  store atomic i32 2, ptr %p monotonic, align 4
  ret void
}

define i32 @forward_monotonic(ptr %p) {
entry:
  store atomic i32 7, ptr %p monotonic, align 4
  %v = load atomic i32, ptr %p monotonic, align 4
  ret i32 %v
}

define i32 @poll_monotonic(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %timeout, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %again ]
  %v = load atomic i32, ptr %p monotonic, align 4
  %seen = icmp ne i32 %v, 0
  br i1 %seen, label %found, label %again
again:
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %timeout, label %loop
found:
  ret i32 %v
timeout:
  ret i32 0
}

define i32 @licm_monotonic(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %zero, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %loop ]
  %sum = phi i32 [ 0, %entry ], [ %added, %loop ]
  %v = load atomic i32, ptr %p monotonic, align 4
  %added = add i32 %sum, %v
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %exit, label %loop
exit:
  ret i32 %added
zero:
  ret i32 0
}

define i32 @opaque_monotonic(ptr %p) {
entry:
  %a = load atomic i32, ptr %p monotonic, align 4
  call void @opaque_event(ptr %p)
  %b = load atomic i32, ptr %p monotonic, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @alias_monotonic(ptr %base, i64 %offset) {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %q = getelementptr i8, ptr %base, i64 %offset
  %a = load atomic i32, ptr %p monotonic, align 4
  store atomic i32 19, ptr %q monotonic, align 4
  %b = load atomic i32, ptr %p monotonic, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @order_monotonic(ptr %p, ptr %q) {
entry:
  store atomic i32 1, ptr %p monotonic, align 4
  %v = load atomic i32, ptr %q monotonic, align 4
  store atomic i32 2, ptr %p monotonic, align 4
  ret i32 %v
}

define i32 @validation_monotonic(ptr %p) {
entry:
  %allowed = call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %denied
access:
  %v = load atomic i32, ptr %p monotonic, align 4
  ret i32 %v
denied:
  ret i32 -1
}

define i32 @repeat_load_acqrel(ptr %p) {
entry:
  %a = load atomic i32, ptr %p acquire, align 4
  %b = load atomic i32, ptr %p acquire, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define void @repeat_store_acqrel(ptr %p) {
entry:
  store atomic i32 1, ptr %p release, align 4
  store atomic i32 2, ptr %p release, align 4
  ret void
}

define i32 @forward_acqrel(ptr %p) {
entry:
  store atomic i32 7, ptr %p release, align 4
  %v = load atomic i32, ptr %p acquire, align 4
  ret i32 %v
}

define i32 @poll_acqrel(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %timeout, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %again ]
  %v = load atomic i32, ptr %p acquire, align 4
  %seen = icmp ne i32 %v, 0
  br i1 %seen, label %found, label %again
again:
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %timeout, label %loop
found:
  ret i32 %v
timeout:
  ret i32 0
}

define i32 @licm_acqrel(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %zero, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %loop ]
  %sum = phi i32 [ 0, %entry ], [ %added, %loop ]
  %v = load atomic i32, ptr %p acquire, align 4
  %added = add i32 %sum, %v
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %exit, label %loop
exit:
  ret i32 %added
zero:
  ret i32 0
}

define i32 @opaque_acqrel(ptr %p) {
entry:
  %a = load atomic i32, ptr %p acquire, align 4
  call void @opaque_event(ptr %p)
  %b = load atomic i32, ptr %p acquire, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @alias_acqrel(ptr %base, i64 %offset) {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %q = getelementptr i8, ptr %base, i64 %offset
  %a = load atomic i32, ptr %p acquire, align 4
  store atomic i32 19, ptr %q release, align 4
  %b = load atomic i32, ptr %p acquire, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @order_acqrel(ptr %p, ptr %q) {
entry:
  store atomic i32 1, ptr %p release, align 4
  %v = load atomic i32, ptr %q acquire, align 4
  store atomic i32 2, ptr %p release, align 4
  ret i32 %v
}

define i32 @validation_acqrel(ptr %p) {
entry:
  %allowed = call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %denied
access:
  %v = load atomic i32, ptr %p acquire, align 4
  ret i32 %v
denied:
  ret i32 -1
}

define i32 @repeat_load_seq_cst(ptr %p) {
entry:
  %a = load atomic i32, ptr %p seq_cst, align 4
  %b = load atomic i32, ptr %p seq_cst, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define void @repeat_store_seq_cst(ptr %p) {
entry:
  store atomic i32 1, ptr %p seq_cst, align 4
  store atomic i32 2, ptr %p seq_cst, align 4
  ret void
}

define i32 @forward_seq_cst(ptr %p) {
entry:
  store atomic i32 7, ptr %p seq_cst, align 4
  %v = load atomic i32, ptr %p seq_cst, align 4
  ret i32 %v
}

define i32 @poll_seq_cst(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %timeout, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %again ]
  %v = load atomic i32, ptr %p seq_cst, align 4
  %seen = icmp ne i32 %v, 0
  br i1 %seen, label %found, label %again
again:
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %timeout, label %loop
found:
  ret i32 %v
timeout:
  ret i32 0
}

define i32 @licm_seq_cst(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %zero, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %loop ]
  %sum = phi i32 [ 0, %entry ], [ %added, %loop ]
  %v = load atomic i32, ptr %p seq_cst, align 4
  %added = add i32 %sum, %v
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %exit, label %loop
exit:
  ret i32 %added
zero:
  ret i32 0
}

define i32 @opaque_seq_cst(ptr %p) {
entry:
  %a = load atomic i32, ptr %p seq_cst, align 4
  call void @opaque_event(ptr %p)
  %b = load atomic i32, ptr %p seq_cst, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @alias_seq_cst(ptr %base, i64 %offset) {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %q = getelementptr i8, ptr %base, i64 %offset
  %a = load atomic i32, ptr %p seq_cst, align 4
  store atomic i32 19, ptr %q seq_cst, align 4
  %b = load atomic i32, ptr %p seq_cst, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @order_seq_cst(ptr %p, ptr %q) {
entry:
  store atomic i32 1, ptr %p seq_cst, align 4
  %v = load atomic i32, ptr %q seq_cst, align 4
  store atomic i32 2, ptr %p seq_cst, align 4
  ret i32 %v
}

define i32 @validation_seq_cst(ptr %p) {
entry:
  %allowed = call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %denied
access:
  %v = load atomic i32, ptr %p seq_cst, align 4
  ret i32 %v
denied:
  ret i32 -1
}

define i32 @repeat_load_volatile_seq_cst(ptr %p) {
entry:
  %a = load atomic volatile i32, ptr %p seq_cst, align 4
  %b = load atomic volatile i32, ptr %p seq_cst, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define void @repeat_store_volatile_seq_cst(ptr %p) {
entry:
  store atomic volatile i32 1, ptr %p seq_cst, align 4
  store atomic volatile i32 2, ptr %p seq_cst, align 4
  ret void
}

define i32 @forward_volatile_seq_cst(ptr %p) {
entry:
  store atomic volatile i32 7, ptr %p seq_cst, align 4
  %v = load atomic volatile i32, ptr %p seq_cst, align 4
  ret i32 %v
}

define i32 @poll_volatile_seq_cst(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %timeout, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %again ]
  %v = load atomic volatile i32, ptr %p seq_cst, align 4
  %seen = icmp ne i32 %v, 0
  br i1 %seen, label %found, label %again
again:
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %timeout, label %loop
found:
  ret i32 %v
timeout:
  ret i32 0
}

define i32 @licm_volatile_seq_cst(ptr %p, i32 %limit) {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %zero, label %loop
loop:
  %i = phi i32 [ 0, %entry ], [ %next, %loop ]
  %sum = phi i32 [ 0, %entry ], [ %added, %loop ]
  %v = load atomic volatile i32, ptr %p seq_cst, align 4
  %added = add i32 %sum, %v
  %next = add i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %exit, label %loop
exit:
  ret i32 %added
zero:
  ret i32 0
}

define i32 @opaque_volatile_seq_cst(ptr %p) {
entry:
  %a = load atomic volatile i32, ptr %p seq_cst, align 4
  call void @opaque_event(ptr %p)
  %b = load atomic volatile i32, ptr %p seq_cst, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @alias_volatile_seq_cst(ptr %base, i64 %offset) {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %q = getelementptr i8, ptr %base, i64 %offset
  %a = load atomic volatile i32, ptr %p seq_cst, align 4
  store atomic volatile i32 19, ptr %q seq_cst, align 4
  %b = load atomic volatile i32, ptr %p seq_cst, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @order_volatile_seq_cst(ptr %p, ptr %q) {
entry:
  store atomic volatile i32 1, ptr %p seq_cst, align 4
  %v = load atomic volatile i32, ptr %q seq_cst, align 4
  store atomic volatile i32 2, ptr %p seq_cst, align 4
  ret i32 %v
}

define i32 @validation_volatile_seq_cst(ptr %p) {
entry:
  %allowed = call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %denied
access:
  %v = load atomic volatile i32, ptr %p seq_cst, align 4
  ret i32 %v
denied:
  ret i32 -1
}

; Inlining must not turn event preservation into a call-boundary accident.
define internal i32 @inline_event(ptr %p) alwaysinline {
entry:
  %v = load atomic volatile i32, ptr %p seq_cst, align 4
  ret i32 %v
}

define i32 @noinline_event(ptr %p) noinline {
entry:
  %v = load atomic volatile i32, ptr %p seq_cst, align 4
  ret i32 %v
}

define i32 @inline_pair(ptr %p) {
entry:
  %a = call i32 @inline_event(ptr %p)
  %b = call i32 @inline_event(ptr %p)
  %r = xor i32 %a, %b
  ret i32 %r
}

define i32 @noinline_pair(ptr %p) {
entry:
  %a = call i32 @noinline_event(ptr %p)
  %b = call i32 @noinline_event(ptr %p)
  %r = xor i32 %a, %b
  ret i32 %r
}

; Even independently supplied guest resolutions may alias. No noalias parameter.
define i32 @independent_alias(ptr %p, ptr %q) {
entry:
  %a = load atomic volatile i32, ptr %p seq_cst, align 4
  store atomic volatile i32 23, ptr %q seq_cst, align 4
  %b = load atomic volatile i32, ptr %p seq_cst, align 4
  %r = xor i32 %a, %b
  ret i32 %r
}

; A later authority check cannot make an earlier revoked store legal.
; These probes check compiler visibility, not a real revocation protocol.
define i32 @revalidate_after_helper(ptr %p) {
entry:
  %first = call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %first, label %read, label %denied
read:
  %a = load atomic volatile i32, ptr %p seq_cst, align 4
  call void @opaque_event(ptr %p)
  %second = call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %second, label %again, label %denied
again:
  %b = load atomic volatile i32, ptr %p seq_cst, align 4
  %r = xor i32 %a, %b
  ret i32 %r
denied:
  ret i32 -1
}
