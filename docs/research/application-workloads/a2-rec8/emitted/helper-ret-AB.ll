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
  %register.marks = getelementptr inbounds nuw %forge.native.forge_rt_execution, ptr %context, i32 0, i32 9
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
  %19 = getelementptr inbounds i64, ptr %register.marks, i32 7
  %20 = load i64, ptr %19, align 4
  %21 = icmp eq i64 %20, -1
  br i1 %21, label %stack.ok, label %stack.fault

rva_1009:                                         ; preds = %stack.ok2
  %CF3 = phi i1 [ %78, %stack.ok2 ]
  %PF4 = phi i1 [ %91, %stack.ok2 ]
  %AF5 = phi i1 [ %85, %stack.ok2 ]
  %ZF6 = phi i1 [ %86, %stack.ok2 ]
  %SF7 = phi i1 [ %87, %stack.ok2 ]
  %OF8 = phi i1 [ %82, %stack.ok2 ]
  %22 = getelementptr inbounds i64, ptr %registers, i32 1
  %23 = load i64, ptr %22, align 4
  %24 = trunc i64 %23 to i32
  %25 = getelementptr inbounds i64, ptr %register.marks, i32 1
  %26 = load i64, ptr %25, align 4
  %27 = trunc i64 %26 to i32
  %28 = getelementptr inbounds i64, ptr %registers, i32 0
  %29 = zext i32 %24 to i64
  store i64 %29, ptr %28, align 4
  %30 = getelementptr inbounds i64, ptr %register.marks, i32 0
  %31 = zext i32 %27 to i64
  %32 = or i64 %31, -4294967296
  store i64 %32, ptr %30, align 4
  %33 = getelementptr inbounds i64, ptr %registers, i32 0
  %34 = load i64, ptr %33, align 4
  %35 = trunc i64 %34 to i32
  %36 = getelementptr inbounds i64, ptr %register.marks, i32 0
  %37 = load i64, ptr %36, align 4
  %38 = trunc i64 %37 to i32
  %39 = icmp eq i32 %38, -1
  br i1 %39, label %stack.ok10, label %stack.fault9

rva_1010:                                         ; preds = %stack.ok2
  %CF11 = phi i1 [ %78, %stack.ok2 ]
  %PF12 = phi i1 [ %91, %stack.ok2 ]
  %AF13 = phi i1 [ %85, %stack.ok2 ]
  %ZF14 = phi i1 [ %86, %stack.ok2 ]
  %SF15 = phi i1 [ %87, %stack.ok2 ]
  %OF16 = phi i1 [ %82, %stack.ok2 ]
  %40 = getelementptr inbounds i64, ptr %registers, i32 0
  store i64 1, ptr %40, align 4
  %41 = getelementptr inbounds i64, ptr %register.marks, i32 0
  store i64 -1, ptr %41, align 4
  br label %rva_1015

rva_1015:                                         ; preds = %rva_1010, %stack.ok10
  %CF17 = phi i1 [ %96, %stack.ok10 ], [ %CF11, %rva_1010 ]
  %PF18 = phi i1 [ %110, %stack.ok10 ], [ %PF12, %rva_1010 ]
  %AF19 = phi i1 [ %104, %stack.ok10 ], [ %AF13, %rva_1010 ]
  %ZF20 = phi i1 [ %105, %stack.ok10 ], [ %ZF14, %rva_1010 ]
  %SF21 = phi i1 [ %106, %stack.ok10 ], [ %SF15, %rva_1010 ]
  %OF22 = phi i1 [ %101, %stack.ok10 ], [ %OF16, %rva_1010 ]
  %42 = getelementptr inbounds i64, ptr %registers, i32 7
  %43 = load i64, ptr %42, align 4
  %44 = getelementptr inbounds i64, ptr %register.marks, i32 7
  %45 = load i64, ptr %44, align 4
  %46 = icmp eq i64 %45, -1
  br i1 %46, label %stack.ok24, label %stack.fault23

stack.fault:                                      ; preds = %rva_1000
  %47 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 0
  store i32 2, ptr %47, align 4
  %48 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 1
  store i32 9, ptr %48, align 4
  %49 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 4
  store i32 3, ptr %49, align 4
  ret i1 false

stack.ok:                                         ; preds = %rva_1000
  %50 = sub i64 %18, 40
  %51 = icmp ult i64 %18, 40
  %52 = xor i64 %18, 40
  %53 = xor i64 %18, %50
  %54 = and i64 %52, %53
  %55 = icmp slt i64 %54, 0
  %56 = xor i64 %52, %50
  %57 = and i64 %56, 16
  %58 = icmp ne i64 %57, 0
  %59 = icmp eq i64 %50, 0
  %60 = icmp slt i64 %50, 0
  %61 = trunc i64 %50 to i8
  %62 = call i8 @llvm.ctpop.i8(i8 %61)
  %63 = trunc i8 %62 to i1
  %64 = xor i1 %63, true
  %65 = getelementptr inbounds i64, ptr %registers, i32 7
  store i64 %50, ptr %65, align 4
  %66 = getelementptr inbounds i64, ptr %register.marks, i32 7
  store i64 -1, ptr %66, align 4
  %67 = getelementptr inbounds i64, ptr %registers, i32 1
  %68 = load i64, ptr %67, align 4
  %69 = trunc i64 %68 to i32
  %70 = getelementptr inbounds i64, ptr %register.marks, i32 1
  %71 = load i64, ptr %70, align 4
  %72 = trunc i64 %71 to i32
  %73 = icmp eq i32 %72, -1
  br i1 %73, label %stack.ok2, label %stack.fault1

stack.fault1:                                     ; preds = %stack.ok
  %74 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 0
  store i32 2, ptr %74, align 4
  %75 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 1
  store i32 9, ptr %75, align 4
  %76 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 4
  store i32 3, ptr %76, align 4
  ret i1 false

stack.ok2:                                        ; preds = %stack.ok
  %77 = sub i32 %69, 0
  %78 = icmp ult i32 %69, 0
  %79 = xor i32 %69, 0
  %80 = xor i32 %69, %77
  %81 = and i32 %79, %80
  %82 = icmp slt i32 %81, 0
  %83 = xor i32 %79, %77
  %84 = and i32 %83, 16
  %85 = icmp ne i32 %84, 0
  %86 = icmp eq i32 %77, 0
  %87 = icmp slt i32 %77, 0
  %88 = trunc i32 %77 to i8
  %89 = call i8 @llvm.ctpop.i8(i8 %88)
  %90 = trunc i8 %89 to i1
  %91 = xor i1 %90, true
  br i1 %86, label %rva_1010, label %rva_1009

stack.fault9:                                     ; preds = %rva_1009
  %92 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 0
  store i32 2, ptr %92, align 4
  %93 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 1
  store i32 9, ptr %93, align 4
  %94 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 4
  store i32 3, ptr %94, align 4
  ret i1 false

stack.ok10:                                       ; preds = %rva_1009
  %95 = add i32 %35, 5
  %96 = icmp ult i32 %95, %35
  %97 = xor i32 %35, 5
  %98 = xor i32 %35, %95
  %99 = xor i32 %97, -1
  %100 = and i32 %99, %98
  %101 = icmp slt i32 %100, 0
  %102 = xor i32 %97, %95
  %103 = and i32 %102, 16
  %104 = icmp ne i32 %103, 0
  %105 = icmp eq i32 %95, 0
  %106 = icmp slt i32 %95, 0
  %107 = trunc i32 %95 to i8
  %108 = call i8 @llvm.ctpop.i8(i8 %107)
  %109 = trunc i8 %108 to i1
  %110 = xor i1 %109, true
  %111 = getelementptr inbounds i64, ptr %registers, i32 0
  %112 = zext i32 %95 to i64
  store i64 %112, ptr %111, align 4
  %113 = getelementptr inbounds i64, ptr %register.marks, i32 0
  store i64 -1, ptr %113, align 4
  br label %rva_1015

stack.fault23:                                    ; preds = %rva_1015
  %114 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 0
  store i32 2, ptr %114, align 4
  %115 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 1
  store i32 9, ptr %115, align 4
  %116 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 4
  store i32 3, ptr %116, align 4
  ret i1 false

stack.ok24:                                       ; preds = %rva_1015
  %117 = add i64 %43, 40
  %118 = icmp ult i64 %117, %43
  %119 = xor i64 %43, 40
  %120 = xor i64 %43, %117
  %121 = xor i64 %119, -1
  %122 = and i64 %121, %120
  %123 = icmp slt i64 %122, 0
  %124 = xor i64 %119, %117
  %125 = and i64 %124, 16
  %126 = icmp ne i64 %125, 0
  %127 = icmp eq i64 %117, 0
  %128 = icmp slt i64 %117, 0
  %129 = trunc i64 %117 to i8
  %130 = call i8 @llvm.ctpop.i8(i8 %129)
  %131 = trunc i8 %130 to i1
  %132 = xor i1 %131, true
  %133 = getelementptr inbounds i64, ptr %registers, i32 7
  store i64 %117, ptr %133, align 4
  %134 = getelementptr inbounds i64, ptr %register.marks, i32 7
  store i64 -1, ptr %134, align 4
  %135 = getelementptr inbounds i1, ptr %flags, i32 0
  store i1 %118, ptr %135, align 1
  %136 = getelementptr inbounds i1, ptr %flags, i32 1
  store i1 %132, ptr %136, align 1
  %137 = getelementptr inbounds i1, ptr %flags, i32 2
  store i1 %126, ptr %137, align 1
  %138 = getelementptr inbounds i1, ptr %flags, i32 3
  store i1 %127, ptr %138, align 1
  %139 = getelementptr inbounds i1, ptr %flags, i32 4
  store i1 %128, ptr %139, align 1
  %140 = getelementptr inbounds i1, ptr %flags, i32 5
  store i1 %123, ptr %140, align 1
  ret i1 true
}
