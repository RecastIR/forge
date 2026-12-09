; CONC.2a research only. No target triple: the capture records each llc target explicitly.
; A live, naturally aligned iN-sized scalar object is supplied by the C++ owner.
; All concurrent accesses in this fixture use the same atomic volatile representation.
; The caller already holds immutable fixture authority; these functions grant none.

define i64 @scalar_load_8_relaxed(ptr %address) {
entry:
  %value = load atomic volatile i8, ptr %address monotonic, align 1
  %wide = zext i8 %value to i64
  ret i64 %wide
}

define void @scalar_store_8_relaxed(ptr %address, i64 %value) {
entry:
  %narrow = trunc i64 %value to i8
  store atomic volatile i8 %narrow, ptr %address monotonic, align 1
  ret void
}

define i64 @scalar_load_8_acqrel(ptr %address) {
entry:
  %value = load atomic volatile i8, ptr %address acquire, align 1
  %wide = zext i8 %value to i64
  ret i64 %wide
}

define void @scalar_store_8_acqrel(ptr %address, i64 %value) {
entry:
  %narrow = trunc i64 %value to i8
  store atomic volatile i8 %narrow, ptr %address release, align 1
  ret void
}

define i64 @scalar_load_8_seq_cst(ptr %address) {
entry:
  %value = load atomic volatile i8, ptr %address seq_cst, align 1
  %wide = zext i8 %value to i64
  ret i64 %wide
}

define void @scalar_store_8_seq_cst(ptr %address, i64 %value) {
entry:
  %narrow = trunc i64 %value to i8
  store atomic volatile i8 %narrow, ptr %address seq_cst, align 1
  ret void
}

define i64 @scalar_load_16_relaxed(ptr %address) {
entry:
  %value = load atomic volatile i16, ptr %address monotonic, align 2
  %wide = zext i16 %value to i64
  ret i64 %wide
}

define void @scalar_store_16_relaxed(ptr %address, i64 %value) {
entry:
  %narrow = trunc i64 %value to i16
  store atomic volatile i16 %narrow, ptr %address monotonic, align 2
  ret void
}

define i64 @scalar_load_16_acqrel(ptr %address) {
entry:
  %value = load atomic volatile i16, ptr %address acquire, align 2
  %wide = zext i16 %value to i64
  ret i64 %wide
}

define void @scalar_store_16_acqrel(ptr %address, i64 %value) {
entry:
  %narrow = trunc i64 %value to i16
  store atomic volatile i16 %narrow, ptr %address release, align 2
  ret void
}

define i64 @scalar_load_16_seq_cst(ptr %address) {
entry:
  %value = load atomic volatile i16, ptr %address seq_cst, align 2
  %wide = zext i16 %value to i64
  ret i64 %wide
}

define void @scalar_store_16_seq_cst(ptr %address, i64 %value) {
entry:
  %narrow = trunc i64 %value to i16
  store atomic volatile i16 %narrow, ptr %address seq_cst, align 2
  ret void
}

define i64 @scalar_load_32_relaxed(ptr %address) {
entry:
  %value = load atomic volatile i32, ptr %address monotonic, align 4
  %wide = zext i32 %value to i64
  ret i64 %wide
}

define void @scalar_store_32_relaxed(ptr %address, i64 %value) {
entry:
  %narrow = trunc i64 %value to i32
  store atomic volatile i32 %narrow, ptr %address monotonic, align 4
  ret void
}

define i64 @scalar_load_32_acqrel(ptr %address) {
entry:
  %value = load atomic volatile i32, ptr %address acquire, align 4
  %wide = zext i32 %value to i64
  ret i64 %wide
}

define void @scalar_store_32_acqrel(ptr %address, i64 %value) {
entry:
  %narrow = trunc i64 %value to i32
  store atomic volatile i32 %narrow, ptr %address release, align 4
  ret void
}

define i64 @scalar_load_32_seq_cst(ptr %address) {
entry:
  %value = load atomic volatile i32, ptr %address seq_cst, align 4
  %wide = zext i32 %value to i64
  ret i64 %wide
}

define void @scalar_store_32_seq_cst(ptr %address, i64 %value) {
entry:
  %narrow = trunc i64 %value to i32
  store atomic volatile i32 %narrow, ptr %address seq_cst, align 4
  ret void
}

define i64 @scalar_load_64_relaxed(ptr %address) {
entry:
  %value = load atomic volatile i64, ptr %address monotonic, align 8
  ret i64 %value
}

define void @scalar_store_64_relaxed(ptr %address, i64 %value) {
entry:
  store atomic volatile i64 %value, ptr %address monotonic, align 8
  ret void
}

define i64 @scalar_load_64_acqrel(ptr %address) {
entry:
  %value = load atomic volatile i64, ptr %address acquire, align 8
  ret i64 %value
}

define void @scalar_store_64_acqrel(ptr %address, i64 %value) {
entry:
  store atomic volatile i64 %value, ptr %address release, align 8
  ret void
}

define i64 @scalar_load_64_seq_cst(ptr %address) {
entry:
  %value = load atomic volatile i64, ptr %address seq_cst, align 8
  ret i64 %value
}

define void @scalar_store_64_seq_cst(ptr %address, i64 %value) {
entry:
  store atomic volatile i64 %value, ptr %address seq_cst, align 8
  ret void
}
