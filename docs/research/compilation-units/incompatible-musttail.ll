; Intentionally invalid: ordinary calling convention has mismatched arity.
target datalayout = "e-m:o-i64:64-i128:128-n32:64-S128"
target triple = "arm64-apple-macosx11.0.0"

declare i64 @build1_wrong_callee(ptr)

define i64 @build1_wrong_caller(ptr %ctx, i64 %unused) {
entry:
  %value = musttail call i64 @build1_wrong_callee(ptr %ctx)
  ret i64 %value
}
