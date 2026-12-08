; HOST.0 E1 mechanism fixture. No Forge lifting or guest runtime is exercised.
; Plain integer operations have wrapping semantics. The external function and
; global pointer require target-specific call and address relocations.
source_filename = "host0-shared.ll"

@host0_state = global i64 7, align 8
@host0_slot = global ptr @host0_state, align 8

declare i64 @host0_external(i64)

define i64 @host0_sum6(i64 %a, i64 %b, i64 %c, i64 %d, i64 %e, i64 %f) noinline nounwind uwtable {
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
