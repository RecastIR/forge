define internal i1 @forge_guest_1000(ptr %context) {
entry:
  %runtime.instance = getelementptr inbounds nuw %forge.native.forge_rt_execution, ptr %context, i32 0, i32 0
  %runtime.thread = getelementptr inbounds nuw %forge.native.forge_rt_execution, ptr %context, i32 0, i32 1
  %region.table = getelementptr inbounds nuw %forge.native.forge_rt_execution, ptr %context, i32 0, i32 2
  %0 = load ptr, ptr %region.table, align 8
  %stack.bytes = getelementptr inbounds nuw %forge.native.forge_rt_execution, ptr %context, i32 0, i32 3
  %1 = load ptr, ptr %stack.bytes, align 8
  %stack.valid = getelementptr inbounds nuw %forge.native.forge_rt_execution, ptr %context, i32 0, i32 4
  %2 = load ptr, ptr %stack.valid, align 8
  %process.result = getelementptr inbounds nuw %forge.native.forge_rt_execution, ptr %context, i32 0, i32 7
  %registers = getelementptr inbounds nuw %forge.native.forge_rt_execution, ptr %context, i32 0, i32 8
  %flags = getelementptr inbounds nuw %forge.native.forge_rt_execution, ptr %context, i32 0, i32 10
  %direction.flag = getelementptr inbounds nuw %forge.native.forge_rt_execution, ptr %context, i32 0, i32 11
  %3 = getelementptr inbounds i64, ptr %registers, i32 7
  %4 = load i64, ptr %3, align 4
  %5 = getelementptr inbounds i1, ptr %flags, i32 0
  %6 = load i1, ptr %5, align 1
  %7 = getelementptr inbounds i1, ptr %flags, i32 1
  %8 = load i1, ptr %7, align 1
  %9 = getelementptr inbounds i1, ptr %flags, i32 2
  %10 = load i1, ptr %9, align 1
  %11 = getelementptr inbounds i1, ptr %flags, i32 3
  %12 = load i1, ptr %11, align 1
  %13 = getelementptr inbounds i1, ptr %flags, i32 4
  %14 = load i1, ptr %13, align 1
  %15 = getelementptr inbounds i1, ptr %flags, i32 5
  %16 = load i1, ptr %15, align 1
  br label %rva_1000

rva_1000:                                         ; preds = %entry
  %CF = phi i1 [ %6, %entry ]
  %PF = phi i1 [ %8, %entry ]
  %AF = phi i1 [ %10, %entry ]
  %ZF = phi i1 [ %12, %entry ]
  %SF = phi i1 [ %14, %entry ]
  %OF = phi i1 [ %16, %entry ]
  %17 = getelementptr inbounds i64, ptr %registers, i32 7
  %18 = load i64, ptr %17, align 4
  %19 = sub i64 %18, 40
  %20 = icmp ult i64 %18, 40
  %21 = xor i64 %18, 40
  %22 = xor i64 %18, %19
  %23 = and i64 %21, %22
  %24 = icmp slt i64 %23, 0
  %25 = xor i64 %21, %19
  %26 = and i64 %25, 16
  %27 = icmp ne i64 %26, 0
  %28 = icmp eq i64 %19, 0
  %29 = icmp slt i64 %19, 0
  %30 = trunc i64 %19 to i8
  %31 = call i8 @llvm.ctpop.i8(i8 %30)
  %32 = trunc i8 %31 to i1
  %33 = xor i1 %32, true
  %34 = getelementptr inbounds i64, ptr %registers, i32 7
  store i64 %19, ptr %34, align 4
  %35 = getelementptr inbounds i64, ptr %registers, i32 1
  %36 = load i64, ptr %35, align 4
  %37 = trunc i64 %36 to i32
  %38 = sub i32 %37, 0
  %39 = icmp ult i32 %37, 0
  %40 = xor i32 %37, 0
  %41 = xor i32 %37, %38
  %42 = and i32 %40, %41
  %43 = icmp slt i32 %42, 0
  %44 = xor i32 %40, %38
  %45 = and i32 %44, 16
  %46 = icmp ne i32 %45, 0
  %47 = icmp eq i32 %38, 0
  %48 = icmp slt i32 %38, 0
  %49 = trunc i32 %38 to i8
  %50 = call i8 @llvm.ctpop.i8(i8 %49)
  %51 = trunc i8 %50 to i1
  %52 = xor i1 %51, true
  br i1 %47, label %rva_1010, label %rva_1009

rva_1009:                                         ; preds = %rva_1000
  %CF1 = phi i1 [ %39, %rva_1000 ]
  %PF2 = phi i1 [ %52, %rva_1000 ]
  %AF3 = phi i1 [ %46, %rva_1000 ]
  %ZF4 = phi i1 [ %47, %rva_1000 ]
  %SF5 = phi i1 [ %48, %rva_1000 ]
  %OF6 = phi i1 [ %43, %rva_1000 ]
  %53 = getelementptr inbounds i64, ptr %registers, i32 1
  %54 = load i64, ptr %53, align 4
  %55 = trunc i64 %54 to i32
  %56 = getelementptr inbounds i64, ptr %registers, i32 0
  %57 = zext i32 %55 to i64
  store i64 %57, ptr %56, align 4
  %58 = getelementptr inbounds i64, ptr %registers, i32 0
  %59 = load i64, ptr %58, align 4
  %60 = trunc i64 %59 to i32
  %61 = add i32 %60, 5
  %62 = icmp ult i32 %61, %60
  %63 = xor i32 %60, 5
  %64 = xor i32 %60, %61
  %65 = xor i32 %63, -1
  %66 = and i32 %65, %64
  %67 = icmp slt i32 %66, 0
  %68 = xor i32 %63, %61
  %69 = and i32 %68, 16
  %70 = icmp ne i32 %69, 0
  %71 = icmp eq i32 %61, 0
  %72 = icmp slt i32 %61, 0
  %73 = trunc i32 %61 to i8
  %74 = call i8 @llvm.ctpop.i8(i8 %73)
  %75 = trunc i8 %74 to i1
  %76 = xor i1 %75, true
  %77 = getelementptr inbounds i64, ptr %registers, i32 0
  %78 = zext i32 %61 to i64
  store i64 %78, ptr %77, align 4
  br label %rva_1015

rva_1010:                                         ; preds = %rva_1000
  %CF7 = phi i1 [ %39, %rva_1000 ]
  %PF8 = phi i1 [ %52, %rva_1000 ]
  %AF9 = phi i1 [ %46, %rva_1000 ]
  %ZF10 = phi i1 [ %47, %rva_1000 ]
  %SF11 = phi i1 [ %48, %rva_1000 ]
  %OF12 = phi i1 [ %43, %rva_1000 ]
  %79 = getelementptr inbounds i64, ptr %registers, i32 0
  store i64 1, ptr %79, align 4
  br label %rva_1015

rva_1015:                                         ; preds = %rva_1010, %rva_1009
  %CF13 = phi i1 [ %62, %rva_1009 ], [ %CF7, %rva_1010 ]
  %PF14 = phi i1 [ %76, %rva_1009 ], [ %PF8, %rva_1010 ]
  %AF15 = phi i1 [ %70, %rva_1009 ], [ %AF9, %rva_1010 ]
  %ZF16 = phi i1 [ %71, %rva_1009 ], [ %ZF10, %rva_1010 ]
  %SF17 = phi i1 [ %72, %rva_1009 ], [ %SF11, %rva_1010 ]
  %OF18 = phi i1 [ %67, %rva_1009 ], [ %OF12, %rva_1010 ]
  %80 = getelementptr inbounds i64, ptr %registers, i32 7
  %81 = load i64, ptr %80, align 4
  %82 = add i64 %81, 40
  %83 = icmp ult i64 %82, %81
  %84 = xor i64 %81, 40
  %85 = xor i64 %81, %82
  %86 = xor i64 %84, -1
  %87 = and i64 %86, %85
  %88 = icmp slt i64 %87, 0
  %89 = xor i64 %84, %82
  %90 = and i64 %89, 16
  %91 = icmp ne i64 %90, 0
  %92 = icmp eq i64 %82, 0
  %93 = icmp slt i64 %82, 0
  %94 = trunc i64 %82 to i8
  %95 = call i8 @llvm.ctpop.i8(i8 %94)
  %96 = trunc i8 %95 to i1
  %97 = xor i1 %96, true
  %98 = getelementptr inbounds i64, ptr %registers, i32 7
  store i64 %82, ptr %98, align 4
  %99 = getelementptr inbounds i1, ptr %flags, i32 0
  store i1 %83, ptr %99, align 1
  %100 = getelementptr inbounds i1, ptr %flags, i32 1
  store i1 %97, ptr %100, align 1
  %101 = getelementptr inbounds i1, ptr %flags, i32 2
  store i1 %91, ptr %101, align 1
  %102 = getelementptr inbounds i1, ptr %flags, i32 3
  store i1 %92, ptr %102, align 1
  %103 = getelementptr inbounds i1, ptr %flags, i32 4
  store i1 %93, ptr %103, align 1
  %104 = getelementptr inbounds i1, ptr %flags, i32 5
  store i1 %88, ptr %104, align 1
  ret i1 true
}
