; ModuleID = '/workspace/scratch/099c48ead552/forge/build/tmp/conc2a1-linux-v2-scheduling/sources/docs/research/shared-scalar-memory/fixtures/optimization.ll'
source_filename = "shared-scalar-optimization"
target datalayout = "e-m:o-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-n32:64-S128-Fn32"
target triple = "arm64-apple-macosx11.0.0"

declare void @opaque_event(ptr) local_unnamed_addr

declare i1 @authorize(ptr, i64, i1) local_unnamed_addr

; Function Attrs: mustprogress nofree norecurse nosync nounwind willreturn memory(none)
define noundef i32 @repeat_load_plain(ptr nofree readnone captures(none) %p) local_unnamed_addr #0 {
entry:
  ret i32 0
}

; Function Attrs: mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: write)
define void @repeat_store_plain(ptr nofree writeonly captures(none) initializes((0, 4)) %p) local_unnamed_addr #1 {
entry:
  store i32 2, ptr %p, align 4
  ret void
}

; Function Attrs: mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: write)
define noundef i32 @forward_plain(ptr nofree writeonly captures(none) initializes((0, 4)) %p) local_unnamed_addr #1 {
entry:
  store i32 7, ptr %p, align 4
  ret i32 7
}

; Function Attrs: nofree norecurse nosync nounwind memory(argmem: read)
define i32 @poll_plain(ptr nofree readonly captures(none) %p, i32 %limit) local_unnamed_addr #2 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loopthread-pre-split

loopthread-pre-split:                             ; preds = %entry
  %v.pr = load i32, ptr %p, align 4
  br label %common.ret

common.ret:                                       ; preds = %loopthread-pre-split, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ %v.pr, %loopthread-pre-split ]
  ret i32 %common.ret.op
}

; Function Attrs: mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: read)
define i32 @licm_plain(ptr nofree readonly captures(none) %p, i32 %limit) local_unnamed_addr #3 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loop.preheader

loop.preheader:                                   ; preds = %entry
  %v = load i32, ptr %p, align 4
  %0 = mul i32 %v, %limit
  br label %common.ret

common.ret:                                       ; preds = %loop.preheader, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ %0, %loop.preheader ]
  ret i32 %common.ret.op
}

define i32 @opaque_plain(ptr %p) local_unnamed_addr {
entry:
  %a = load i32, ptr %p, align 4
  tail call void @opaque_event(ptr nonnull %p)
  %b = load i32, ptr %p, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: readwrite)
define i32 @alias_plain(ptr nofree captures(none) %base, i64 %offset) local_unnamed_addr #4 {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %a = load i32, ptr %p, align 4
  store i32 19, ptr %p, align 4
  %r = xor i32 %a, 19
  ret i32 %r
}

; Function Attrs: mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: readwrite)
define i32 @order_plain(ptr nofree writeonly captures(none) initializes((0, 4)) %p, ptr nofree readonly captures(none) %q) local_unnamed_addr #4 {
entry:
  store i32 1, ptr %p, align 4
  %v = load i32, ptr %q, align 4
  store i32 2, ptr %p, align 4
  ret i32 %v
}

define i32 @validation_plain(ptr %p) local_unnamed_addr {
entry:
  %allowed = tail call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %common.ret

common.ret:                                       ; preds = %entry, %access
  %common.ret.op = phi i32 [ %v, %access ], [ -1, %entry ]
  ret i32 %common.ret.op

access:                                           ; preds = %entry
  %v = load i32, ptr %p, align 4
  br label %common.ret
}

; Function Attrs: nofree norecurse nosync nounwind memory(argmem: readwrite, inaccessiblemem: readwrite)
define i32 @repeat_load_volatile(ptr nofree captures(address) %p) local_unnamed_addr #5 {
entry:
  %a = load volatile i32, ptr %p, align 4
  %b = load volatile i32, ptr %p, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: nofree norecurse nosync nounwind memory(argmem: readwrite, inaccessiblemem: readwrite)
define void @repeat_store_volatile(ptr nofree captures(address) %p) local_unnamed_addr #5 {
entry:
  store volatile i32 1, ptr %p, align 4
  store volatile i32 2, ptr %p, align 4
  ret void
}

; Function Attrs: nofree norecurse nosync nounwind memory(argmem: readwrite, inaccessiblemem: readwrite)
define i32 @forward_volatile(ptr nofree captures(address) %p) local_unnamed_addr #5 {
entry:
  store volatile i32 7, ptr %p, align 4
  %v = load volatile i32, ptr %p, align 4
  ret i32 %v
}

; Function Attrs: nofree norecurse nosync nounwind memory(argmem: readwrite, inaccessiblemem: readwrite)
define i32 @poll_volatile(ptr nofree captures(address) %p, i32 %limit) local_unnamed_addr #5 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loop

loop:                                             ; preds = %entry, %again
  %i = phi i32 [ %next, %again ], [ 0, %entry ]
  %v = load volatile i32, ptr %p, align 4
  %seen.not = icmp eq i32 %v, 0
  br i1 %seen.not, label %again, label %common.ret

again:                                            ; preds = %loop
  %next = add nuw i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %common.ret, label %loop

common.ret:                                       ; preds = %again, %loop, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ 0, %again ], [ %v, %loop ]
  ret i32 %common.ret.op
}

; Function Attrs: nofree norecurse nosync nounwind memory(argmem: readwrite, inaccessiblemem: readwrite)
define i32 @licm_volatile(ptr nofree captures(address) %p, i32 %limit) local_unnamed_addr #5 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loop

loop:                                             ; preds = %entry, %loop
  %i = phi i32 [ %next, %loop ], [ 0, %entry ]
  %sum = phi i32 [ %added, %loop ], [ 0, %entry ]
  %v = load volatile i32, ptr %p, align 4
  %added = add i32 %v, %sum
  %next = add nuw i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %common.ret, label %loop

common.ret:                                       ; preds = %loop, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ %added, %loop ]
  ret i32 %common.ret.op
}

define i32 @opaque_volatile(ptr %p) local_unnamed_addr {
entry:
  %a = load volatile i32, ptr %p, align 4
  tail call void @opaque_event(ptr nonnull %p)
  %b = load volatile i32, ptr %p, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: nofree norecurse nosync nounwind memory(argmem: readwrite, inaccessiblemem: readwrite)
define i32 @alias_volatile(ptr nofree captures(address) %base, i64 %offset) local_unnamed_addr #5 {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %a = load volatile i32, ptr %p, align 4
  store volatile i32 19, ptr %p, align 4
  %b = load volatile i32, ptr %p, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: nofree norecurse nosync nounwind memory(argmem: readwrite, inaccessiblemem: readwrite)
define i32 @order_volatile(ptr nofree captures(address) %p, ptr nofree captures(address) %q) local_unnamed_addr #5 {
entry:
  store volatile i32 1, ptr %p, align 4
  %v = load volatile i32, ptr %q, align 4
  store volatile i32 2, ptr %p, align 4
  ret i32 %v
}

define i32 @validation_volatile(ptr %p) local_unnamed_addr {
entry:
  %allowed = tail call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %common.ret

common.ret:                                       ; preds = %entry, %access
  %common.ret.op = phi i32 [ %v, %access ], [ -1, %entry ]
  ret i32 %common.ret.op

access:                                           ; preds = %entry
  %v = load volatile i32, ptr %p, align 4
  br label %common.ret
}

; Function Attrs: mustprogress nofree norecurse nosync nounwind willreturn memory(none)
define noundef i32 @repeat_load_unordered(ptr nofree readnone captures(none) %p) local_unnamed_addr #0 {
entry:
  ret i32 0
}

; Function Attrs: mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: write)
define void @repeat_store_unordered(ptr nofree writeonly captures(none) %p) local_unnamed_addr #1 {
entry:
  store atomic i32 2, ptr %p unordered, align 4
  ret void
}

; Function Attrs: mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: write)
define noundef i32 @forward_unordered(ptr nofree writeonly captures(none) %p) local_unnamed_addr #1 {
entry:
  store atomic i32 7, ptr %p unordered, align 4
  ret i32 7
}

; Function Attrs: nofree norecurse nosync nounwind memory(argmem: read)
define i32 @poll_unordered(ptr nofree readonly captures(none) %p, i32 %limit) local_unnamed_addr #2 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loopthread-pre-split

loopthread-pre-split:                             ; preds = %entry
  %v.pr = load atomic i32, ptr %p unordered, align 4
  br label %common.ret

common.ret:                                       ; preds = %loopthread-pre-split, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ %v.pr, %loopthread-pre-split ]
  ret i32 %common.ret.op
}

; Function Attrs: mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: read)
define i32 @licm_unordered(ptr nofree readonly captures(none) %p, i32 %limit) local_unnamed_addr #3 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loop.preheader

loop.preheader:                                   ; preds = %entry
  %v = load atomic i32, ptr %p unordered, align 4
  %0 = mul i32 %v, %limit
  br label %common.ret

common.ret:                                       ; preds = %loop.preheader, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ %0, %loop.preheader ]
  ret i32 %common.ret.op
}

define i32 @opaque_unordered(ptr %p) local_unnamed_addr {
entry:
  %a = load atomic i32, ptr %p unordered, align 4
  tail call void @opaque_event(ptr nonnull %p)
  %b = load atomic i32, ptr %p unordered, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: readwrite)
define i32 @alias_unordered(ptr nofree captures(none) %base, i64 %offset) local_unnamed_addr #4 {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %a = load atomic i32, ptr %p unordered, align 4
  store atomic i32 19, ptr %p unordered, align 4
  %r = xor i32 %a, 19
  ret i32 %r
}

; Function Attrs: mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: readwrite)
define i32 @order_unordered(ptr nofree writeonly captures(none) %p, ptr nofree readonly captures(none) %q) local_unnamed_addr #4 {
entry:
  store atomic i32 1, ptr %p unordered, align 4
  %v = load atomic i32, ptr %q unordered, align 4
  store atomic i32 2, ptr %p unordered, align 4
  ret i32 %v
}

define i32 @validation_unordered(ptr %p) local_unnamed_addr {
entry:
  %allowed = tail call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %common.ret

common.ret:                                       ; preds = %entry, %access
  %common.ret.op = phi i32 [ %v, %access ], [ -1, %entry ]
  ret i32 %common.ret.op

access:                                           ; preds = %entry
  %v = load atomic i32, ptr %p unordered, align 4
  br label %common.ret
}

; Function Attrs: mustprogress norecurse nounwind willreturn memory(argmem: readwrite)
define i32 @repeat_load_monotonic(ptr nofree captures(none) %p) local_unnamed_addr #6 {
entry:
  %a = load atomic i32, ptr %p monotonic, align 4
  %b = load atomic i32, ptr %p monotonic, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: mustprogress norecurse nounwind willreturn memory(argmem: readwrite)
define void @repeat_store_monotonic(ptr nofree captures(none) %p) local_unnamed_addr #6 {
entry:
  store atomic i32 1, ptr %p monotonic, align 4
  store atomic i32 2, ptr %p monotonic, align 4
  ret void
}

; Function Attrs: mustprogress norecurse nounwind willreturn memory(argmem: readwrite)
define i32 @forward_monotonic(ptr nofree captures(none) %p) local_unnamed_addr #6 {
entry:
  store atomic i32 7, ptr %p monotonic, align 4
  %v = load atomic i32, ptr %p monotonic, align 4
  ret i32 %v
}

; Function Attrs: norecurse nounwind memory(argmem: readwrite)
define i32 @poll_monotonic(ptr nofree captures(none) %p, i32 %limit) local_unnamed_addr #7 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loop

loop:                                             ; preds = %entry, %again
  %i = phi i32 [ %next, %again ], [ 0, %entry ]
  %v = load atomic i32, ptr %p monotonic, align 4
  %seen.not = icmp eq i32 %v, 0
  br i1 %seen.not, label %again, label %common.ret

again:                                            ; preds = %loop
  %next = add nuw i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %common.ret, label %loop

common.ret:                                       ; preds = %again, %loop, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ 0, %again ], [ %v, %loop ]
  ret i32 %common.ret.op
}

; Function Attrs: norecurse nounwind memory(argmem: readwrite)
define i32 @licm_monotonic(ptr nofree captures(none) %p, i32 %limit) local_unnamed_addr #7 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loop

loop:                                             ; preds = %entry, %loop
  %i = phi i32 [ %next, %loop ], [ 0, %entry ]
  %sum = phi i32 [ %added, %loop ], [ 0, %entry ]
  %v = load atomic i32, ptr %p monotonic, align 4
  %added = add i32 %v, %sum
  %next = add nuw i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %common.ret, label %loop

common.ret:                                       ; preds = %loop, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ %added, %loop ]
  ret i32 %common.ret.op
}

define i32 @opaque_monotonic(ptr %p) local_unnamed_addr {
entry:
  %a = load atomic i32, ptr %p monotonic, align 4
  tail call void @opaque_event(ptr nonnull %p)
  %b = load atomic i32, ptr %p monotonic, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: mustprogress norecurse nounwind willreturn memory(argmem: readwrite)
define i32 @alias_monotonic(ptr nofree captures(none) %base, i64 %offset) local_unnamed_addr #6 {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %a = load atomic i32, ptr %p monotonic, align 4
  store atomic i32 19, ptr %p monotonic, align 4
  %b = load atomic i32, ptr %p monotonic, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: mustprogress norecurse nounwind willreturn memory(argmem: readwrite)
define i32 @order_monotonic(ptr nofree captures(none) %p, ptr nofree captures(none) %q) local_unnamed_addr #6 {
entry:
  store atomic i32 1, ptr %p monotonic, align 4
  %v = load atomic i32, ptr %q monotonic, align 4
  store atomic i32 2, ptr %p monotonic, align 4
  ret i32 %v
}

define i32 @validation_monotonic(ptr %p) local_unnamed_addr {
entry:
  %allowed = tail call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %common.ret

common.ret:                                       ; preds = %entry, %access
  %common.ret.op = phi i32 [ %v, %access ], [ -1, %entry ]
  ret i32 %common.ret.op

access:                                           ; preds = %entry
  %v = load atomic i32, ptr %p monotonic, align 4
  br label %common.ret
}

; Function Attrs: mustprogress norecurse nounwind willreturn
define i32 @repeat_load_acqrel(ptr nofree captures(none) %p) local_unnamed_addr #8 {
entry:
  %a = load atomic i32, ptr %p acquire, align 4
  %b = load atomic i32, ptr %p acquire, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: mustprogress norecurse nounwind willreturn
define void @repeat_store_acqrel(ptr nofree captures(none) %p) local_unnamed_addr #8 {
entry:
  store atomic i32 1, ptr %p release, align 4
  store atomic i32 2, ptr %p release, align 4
  ret void
}

; Function Attrs: mustprogress norecurse nounwind willreturn
define i32 @forward_acqrel(ptr nofree captures(none) %p) local_unnamed_addr #8 {
entry:
  store atomic i32 7, ptr %p release, align 4
  %v = load atomic i32, ptr %p acquire, align 4
  ret i32 %v
}

; Function Attrs: norecurse nounwind
define i32 @poll_acqrel(ptr nofree captures(none) %p, i32 %limit) local_unnamed_addr #9 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loop

loop:                                             ; preds = %entry, %again
  %i = phi i32 [ %next, %again ], [ 0, %entry ]
  %v = load atomic i32, ptr %p acquire, align 4
  %seen.not = icmp eq i32 %v, 0
  br i1 %seen.not, label %again, label %common.ret

again:                                            ; preds = %loop
  %next = add nuw i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %common.ret, label %loop

common.ret:                                       ; preds = %again, %loop, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ 0, %again ], [ %v, %loop ]
  ret i32 %common.ret.op
}

; Function Attrs: norecurse nounwind
define i32 @licm_acqrel(ptr nofree captures(none) %p, i32 %limit) local_unnamed_addr #9 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loop

loop:                                             ; preds = %entry, %loop
  %i = phi i32 [ %next, %loop ], [ 0, %entry ]
  %sum = phi i32 [ %added, %loop ], [ 0, %entry ]
  %v = load atomic i32, ptr %p acquire, align 4
  %added = add i32 %v, %sum
  %next = add nuw i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %common.ret, label %loop

common.ret:                                       ; preds = %loop, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ %added, %loop ]
  ret i32 %common.ret.op
}

define i32 @opaque_acqrel(ptr %p) local_unnamed_addr {
entry:
  %a = load atomic i32, ptr %p acquire, align 4
  tail call void @opaque_event(ptr nonnull %p)
  %b = load atomic i32, ptr %p acquire, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: mustprogress norecurse nounwind willreturn
define i32 @alias_acqrel(ptr nofree captures(none) %base, i64 %offset) local_unnamed_addr #8 {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %a = load atomic i32, ptr %p acquire, align 4
  store atomic i32 19, ptr %p release, align 4
  %b = load atomic i32, ptr %p acquire, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: mustprogress norecurse nounwind willreturn
define i32 @order_acqrel(ptr nofree captures(none) %p, ptr nofree captures(none) %q) local_unnamed_addr #8 {
entry:
  store atomic i32 1, ptr %p release, align 4
  %v = load atomic i32, ptr %q acquire, align 4
  store atomic i32 2, ptr %p release, align 4
  ret i32 %v
}

define i32 @validation_acqrel(ptr %p) local_unnamed_addr {
entry:
  %allowed = tail call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %common.ret

common.ret:                                       ; preds = %entry, %access
  %common.ret.op = phi i32 [ %v, %access ], [ -1, %entry ]
  ret i32 %common.ret.op

access:                                           ; preds = %entry
  %v = load atomic i32, ptr %p acquire, align 4
  br label %common.ret
}

; Function Attrs: mustprogress norecurse nounwind willreturn
define i32 @repeat_load_seq_cst(ptr nofree captures(none) %p) local_unnamed_addr #8 {
entry:
  %a = load atomic i32, ptr %p seq_cst, align 4
  %b = load atomic i32, ptr %p seq_cst, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: mustprogress norecurse nounwind willreturn
define void @repeat_store_seq_cst(ptr nofree captures(none) %p) local_unnamed_addr #8 {
entry:
  store atomic i32 1, ptr %p seq_cst, align 4
  store atomic i32 2, ptr %p seq_cst, align 4
  ret void
}

; Function Attrs: mustprogress norecurse nounwind willreturn
define i32 @forward_seq_cst(ptr nofree captures(none) %p) local_unnamed_addr #8 {
entry:
  store atomic i32 7, ptr %p seq_cst, align 4
  %v = load atomic i32, ptr %p seq_cst, align 4
  ret i32 %v
}

; Function Attrs: norecurse nounwind
define i32 @poll_seq_cst(ptr nofree captures(none) %p, i32 %limit) local_unnamed_addr #9 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loop

loop:                                             ; preds = %entry, %again
  %i = phi i32 [ %next, %again ], [ 0, %entry ]
  %v = load atomic i32, ptr %p seq_cst, align 4
  %seen.not = icmp eq i32 %v, 0
  br i1 %seen.not, label %again, label %common.ret

again:                                            ; preds = %loop
  %next = add nuw i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %common.ret, label %loop

common.ret:                                       ; preds = %again, %loop, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ 0, %again ], [ %v, %loop ]
  ret i32 %common.ret.op
}

; Function Attrs: norecurse nounwind
define i32 @licm_seq_cst(ptr nofree captures(none) %p, i32 %limit) local_unnamed_addr #9 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loop

loop:                                             ; preds = %entry, %loop
  %i = phi i32 [ %next, %loop ], [ 0, %entry ]
  %sum = phi i32 [ %added, %loop ], [ 0, %entry ]
  %v = load atomic i32, ptr %p seq_cst, align 4
  %added = add i32 %v, %sum
  %next = add nuw i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %common.ret, label %loop

common.ret:                                       ; preds = %loop, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ %added, %loop ]
  ret i32 %common.ret.op
}

define i32 @opaque_seq_cst(ptr %p) local_unnamed_addr {
entry:
  %a = load atomic i32, ptr %p seq_cst, align 4
  tail call void @opaque_event(ptr nonnull %p)
  %b = load atomic i32, ptr %p seq_cst, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: mustprogress norecurse nounwind willreturn
define i32 @alias_seq_cst(ptr nofree captures(none) %base, i64 %offset) local_unnamed_addr #8 {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %a = load atomic i32, ptr %p seq_cst, align 4
  store atomic i32 19, ptr %p seq_cst, align 4
  %b = load atomic i32, ptr %p seq_cst, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: mustprogress norecurse nounwind willreturn
define i32 @order_seq_cst(ptr nofree captures(none) %p, ptr nofree captures(none) %q) local_unnamed_addr #8 {
entry:
  store atomic i32 1, ptr %p seq_cst, align 4
  %v = load atomic i32, ptr %q seq_cst, align 4
  store atomic i32 2, ptr %p seq_cst, align 4
  ret i32 %v
}

define i32 @validation_seq_cst(ptr %p) local_unnamed_addr {
entry:
  %allowed = tail call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %common.ret

common.ret:                                       ; preds = %entry, %access
  %common.ret.op = phi i32 [ %v, %access ], [ -1, %entry ]
  ret i32 %common.ret.op

access:                                           ; preds = %entry
  %v = load atomic i32, ptr %p seq_cst, align 4
  br label %common.ret
}

; Function Attrs: norecurse nounwind
define i32 @repeat_load_volatile_seq_cst(ptr nofree captures(address) %p) local_unnamed_addr #9 {
entry:
  %a = load atomic volatile i32, ptr %p seq_cst, align 4
  %b = load atomic volatile i32, ptr %p seq_cst, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: norecurse nounwind
define void @repeat_store_volatile_seq_cst(ptr nofree captures(address) %p) local_unnamed_addr #9 {
entry:
  store atomic volatile i32 1, ptr %p seq_cst, align 4
  store atomic volatile i32 2, ptr %p seq_cst, align 4
  ret void
}

; Function Attrs: norecurse nounwind
define i32 @forward_volatile_seq_cst(ptr nofree captures(address) %p) local_unnamed_addr #9 {
entry:
  store atomic volatile i32 7, ptr %p seq_cst, align 4
  %v = load atomic volatile i32, ptr %p seq_cst, align 4
  ret i32 %v
}

; Function Attrs: norecurse nounwind
define i32 @poll_volatile_seq_cst(ptr nofree captures(address) %p, i32 %limit) local_unnamed_addr #9 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loop

loop:                                             ; preds = %entry, %again
  %i = phi i32 [ %next, %again ], [ 0, %entry ]
  %v = load atomic volatile i32, ptr %p seq_cst, align 4
  %seen.not = icmp eq i32 %v, 0
  br i1 %seen.not, label %again, label %common.ret

again:                                            ; preds = %loop
  %next = add nuw i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %common.ret, label %loop

common.ret:                                       ; preds = %again, %loop, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ 0, %again ], [ %v, %loop ]
  ret i32 %common.ret.op
}

; Function Attrs: norecurse nounwind
define i32 @licm_volatile_seq_cst(ptr nofree captures(address) %p, i32 %limit) local_unnamed_addr #9 {
entry:
  %empty = icmp eq i32 %limit, 0
  br i1 %empty, label %common.ret, label %loop

loop:                                             ; preds = %entry, %loop
  %i = phi i32 [ %next, %loop ], [ 0, %entry ]
  %sum = phi i32 [ %added, %loop ], [ 0, %entry ]
  %v = load atomic volatile i32, ptr %p seq_cst, align 4
  %added = add i32 %v, %sum
  %next = add nuw i32 %i, 1
  %done = icmp eq i32 %next, %limit
  br i1 %done, label %common.ret, label %loop

common.ret:                                       ; preds = %loop, %entry
  %common.ret.op = phi i32 [ 0, %entry ], [ %added, %loop ]
  ret i32 %common.ret.op
}

define i32 @opaque_volatile_seq_cst(ptr %p) local_unnamed_addr {
entry:
  %a = load atomic volatile i32, ptr %p seq_cst, align 4
  tail call void @opaque_event(ptr nonnull %p)
  %b = load atomic volatile i32, ptr %p seq_cst, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: norecurse nounwind
define i32 @alias_volatile_seq_cst(ptr nofree captures(address) %base, i64 %offset) local_unnamed_addr #9 {
entry:
  %p = getelementptr i8, ptr %base, i64 %offset
  %a = load atomic volatile i32, ptr %p seq_cst, align 4
  store atomic volatile i32 19, ptr %p seq_cst, align 4
  %b = load atomic volatile i32, ptr %p seq_cst, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: norecurse nounwind
define i32 @order_volatile_seq_cst(ptr nofree captures(address) %p, ptr nofree captures(address) %q) local_unnamed_addr #9 {
entry:
  store atomic volatile i32 1, ptr %p seq_cst, align 4
  %v = load atomic volatile i32, ptr %q seq_cst, align 4
  store atomic volatile i32 2, ptr %p seq_cst, align 4
  ret i32 %v
}

define i32 @validation_volatile_seq_cst(ptr %p) local_unnamed_addr {
entry:
  %allowed = tail call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %allowed, label %access, label %common.ret

common.ret:                                       ; preds = %entry, %access
  %common.ret.op = phi i32 [ %v, %access ], [ -1, %entry ]
  ret i32 %common.ret.op

access:                                           ; preds = %entry
  %v = load atomic volatile i32, ptr %p seq_cst, align 4
  br label %common.ret
}

; Function Attrs: noinline norecurse nounwind
define i32 @noinline_event(ptr nofree captures(address) %p) local_unnamed_addr #10 {
entry:
  %v = load atomic volatile i32, ptr %p seq_cst, align 4
  ret i32 %v
}

; Function Attrs: norecurse nounwind
define i32 @inline_pair(ptr nofree captures(address) %p) local_unnamed_addr #9 {
entry:
  %v.i1 = load atomic volatile i32, ptr %p seq_cst, align 4
  %v.i = load atomic volatile i32, ptr %p seq_cst, align 4
  %r = xor i32 %v.i, %v.i1
  ret i32 %r
}

; Function Attrs: norecurse nounwind
define i32 @noinline_pair(ptr nofree captures(address) %p) local_unnamed_addr #9 {
entry:
  %a = tail call i32 @noinline_event(ptr %p)
  %b = tail call i32 @noinline_event(ptr %p)
  %r = xor i32 %b, %a
  ret i32 %r
}

; Function Attrs: norecurse nounwind
define i32 @independent_alias(ptr nofree captures(address) %p, ptr nofree captures(address) %q) local_unnamed_addr #9 {
entry:
  %a = load atomic volatile i32, ptr %p seq_cst, align 4
  store atomic volatile i32 23, ptr %q seq_cst, align 4
  %b = load atomic volatile i32, ptr %p seq_cst, align 4
  %r = xor i32 %b, %a
  ret i32 %r
}

define i32 @revalidate_after_helper(ptr %p) local_unnamed_addr {
entry:
  %first = tail call i1 @authorize(ptr %p, i64 4, i1 false)
  br i1 %first, label %read, label %common.ret

read:                                             ; preds = %entry
  %a = load atomic volatile i32, ptr %p seq_cst, align 4
  tail call void @opaque_event(ptr nonnull %p)
  %second = tail call i1 @authorize(ptr nonnull %p, i64 4, i1 false)
  br i1 %second, label %again, label %common.ret

common.ret:                                       ; preds = %entry, %read, %again
  %common.ret.op = phi i32 [ %r, %again ], [ -1, %read ], [ -1, %entry ]
  ret i32 %common.ret.op

again:                                            ; preds = %read
  %b = load atomic volatile i32, ptr %p seq_cst, align 4
  %r = xor i32 %b, %a
  br label %common.ret
}

attributes #0 = { mustprogress nofree norecurse nosync nounwind willreturn memory(none) }
attributes #1 = { mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: write) }
attributes #2 = { nofree norecurse nosync nounwind memory(argmem: read) }
attributes #3 = { mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: read) }
attributes #4 = { mustprogress nofree norecurse nosync nounwind willreturn memory(argmem: readwrite) }
attributes #5 = { nofree norecurse nosync nounwind memory(argmem: readwrite, inaccessiblemem: readwrite) }
attributes #6 = { mustprogress norecurse nounwind willreturn memory(argmem: readwrite) }
attributes #7 = { norecurse nounwind memory(argmem: readwrite) }
attributes #8 = { mustprogress norecurse nounwind willreturn }
attributes #9 = { norecurse nounwind }
attributes #10 = { noinline norecurse nounwind }
