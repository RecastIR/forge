; BUILD.1 mechanism probe, not translated guest code or a production ABI.
target datalayout = "e-m:o-i64:64-i128:128-n32:64-S128"
target triple = "arm64-apple-macosx11.0.0"

%Build1Context = type { i64, i64 }
@build1_context = external global %Build1Context
@build1_image_cell = external global i64

declare i64 @build1_direct_b(ptr, i64)
declare i64 @build1_rec_b(ptr, i64)
declare i64 @build1_tail_b(ptr, i64)

define i64 @build1_direct_a(ptr %ctx, i64 %n) {
entry:
  %same = icmp eq ptr %ctx, @build1_context
  br i1 %same, label %valid, label %invalid
invalid:
  ret i64 -1
valid:
  %countp = getelementptr %Build1Context, ptr %ctx, i32 0, i32 1
  %count = load i64, ptr %countp, align 8
  %next = add i64 %count, 1
  store i64 %next, ptr %countp, align 8
  %base = load i64, ptr %ctx, align 8
  %argument = add i64 %base, %n
  %result = call i64 @build1_direct_b(ptr %ctx, i64 %argument)
  %shared = load i64, ptr @build1_image_cell, align 8
  %coherent = icmp eq i64 %shared, %result
  %sum = add i64 %result, %base
  %answer = select i1 %coherent, i64 %sum, i64 -2
  ret i64 %answer
}

define i64 @build1_rec_a(ptr %ctx, i64 %n) {
entry:
  %done = icmp eq i64 %n, 0
  br i1 %done, label %base, label %recurse
base:
  %value = load i64, ptr %ctx, align 8
  ret i64 %value
recurse:
  %next = sub i64 %n, 1
  %value2 = call i64 @build1_rec_b(ptr %ctx, i64 %next)
  %result = add i64 %value2, 1
  ret i64 %result
}

define i64 @build1_tail_a(ptr %ctx, i64 %n) {
entry:
  %done = icmp eq i64 %n, 0
  br i1 %done, label %base, label %transfer
base:
  %value = load i64, ptr %ctx, align 8
  ret i64 %value
transfer:
  %countp = getelementptr %Build1Context, ptr %ctx, i32 0, i32 1
  %count = load i64, ptr %countp, align 8
  %count2 = add i64 %count, 1
  store i64 %count2, ptr %countp, align 8
  %next = sub i64 %n, 1
  %result = musttail call i64 @build1_tail_b(ptr %ctx, i64 %next)
  ret i64 %result
}
