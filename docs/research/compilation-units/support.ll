; The sole definitions of shared state and process entry in this native probe.
target datalayout = "e-m:o-i64:64-i128:128-n32:64-S128"
target triple = "arm64-apple-macosx11.0.0"

%Build1Context = type { i64, i64 }
@build1_context = global %Build1Context { i64 3, i64 0 }, align 8
@build1_image_cell = global i64 40, align 8

declare i64 @build1_direct_a(ptr, i64)
declare i64 @build1_rec_a(ptr, i64)
declare i64 @build1_tail_a(ptr, i64)

define i32 @main() {
entry:
  %direct = call i64 @build1_direct_a(ptr @build1_context, i64 5)
  %recursive = call i64 @build1_rec_a(ptr @build1_context, i64 8)
  %tail = call i64 @build1_tail_a(ptr @build1_context, i64 100000)
  %shared = load i64, ptr @build1_image_cell, align 8
  %countp = getelementptr %Build1Context, ptr @build1_context, i32 0, i32 1
  %count = load i64, ptr %countp, align 8
  %bad_direct = icmp ne i64 %direct, 51
  %bad_recursive = icmp ne i64 %recursive, 11
  %bad_tail = icmp ne i64 %tail, 3
  %bad_shared = icmp ne i64 %shared, 48
  %bad_count = icmp ne i64 %count, 100002
  %direct_code = select i1 %bad_direct, i32 1, i32 0
  %recursive_code = select i1 %bad_recursive, i32 2, i32 0
  %tail_code = select i1 %bad_tail, i32 4, i32 0
  %shared_code = select i1 %bad_shared, i32 8, i32 0
  %count_code = select i1 %bad_count, i32 16, i32 0
  %code1 = or i32 %direct_code, %recursive_code
  %code2 = or i32 %tail_code, %shared_code
  %code3 = or i32 %code1, %code2
  %code4 = or i32 %code3, %count_code
  ret i32 %code4
}
