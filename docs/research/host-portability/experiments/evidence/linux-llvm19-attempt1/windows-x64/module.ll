; ModuleID = 'host0-shared.ll'
source_filename = "host0-shared.ll"
target datalayout = "e-m:w-p270:32:32-p271:32:32-p272:64:64-i64:64-i128:128-f80:128-n8:16:32:64-S128"
target triple = "x86_64-pc-windows-msvc"

@host0_state = global i64 7, align 8
@host0_slot = global ptr @host0_state, align 8

declare i64 @host0_external(i64)

; Function Attrs: noinline nounwind uwtable
define i64 @host0_sum6(i64 %a, i64 %b, i64 %c, i64 %d, i64 %e, i64 %f) #0 {
entry:
  %ab = add i64 %a, %b
  %cd = add i64 %c, %d
  %ef = add i64 %e, %f
  %abcd = add i64 %ab, %cd
  %sum = add i64 %abcd, %ef
  %before = load i64, ptr @host0_state, align 8
  %external = call i64 @host0_external(i64 %sum)
  %result = add i64 %external, %before
  store i64 %result, ptr @host0_state, align 8
  ret i64 %result
}

attributes #0 = { noinline nounwind uwtable }
