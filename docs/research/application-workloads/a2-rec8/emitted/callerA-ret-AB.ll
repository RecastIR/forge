define internal i1 @forge_guest_101a(ptr %context) {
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
  br label %rva_101a

rva_101a:                                         ; preds = %entry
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

stack.fault:                                      ; preds = %rva_101a
  %22 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 0
  store i32 2, ptr %22, align 4
  %23 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 1
  store i32 9, ptr %23, align 4
  %24 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 4
  store i32 3, ptr %24, align 4
  ret i1 false

stack.ok:                                         ; preds = %rva_101a
  %25 = sub i64 %18, 40
  %26 = icmp ult i64 %18, 40
  %27 = xor i64 %18, 40
  %28 = xor i64 %18, %25
  %29 = and i64 %27, %28
  %30 = icmp slt i64 %29, 0
  %31 = xor i64 %27, %25
  %32 = and i64 %31, 16
  %33 = icmp ne i64 %32, 0
  %34 = icmp eq i64 %25, 0
  %35 = icmp slt i64 %25, 0
  %36 = trunc i64 %25 to i8
  %37 = call i8 @llvm.ctpop.i8(i8 %36)
  %38 = trunc i8 %37 to i1
  %39 = xor i1 %38, true
  %40 = getelementptr inbounds i64, ptr %registers, i32 7
  store i64 %25, ptr %40, align 4
  %41 = getelementptr inbounds i64, ptr %register.marks, i32 7
  store i64 -1, ptr %41, align 4
  %42 = call i8 @llvm.ctpop.i8(i8 0)
  %43 = trunc i8 %42 to i1
  %44 = xor i1 %43, true
  %45 = getelementptr inbounds i64, ptr %registers, i32 1
  store i64 0, ptr %45, align 4
  %46 = getelementptr inbounds i64, ptr %register.marks, i32 1
  store i64 -1, ptr %46, align 4
  %47 = getelementptr inbounds i64, ptr %registers, i32 7
  %48 = load i64, ptr %47, align 4
  %49 = getelementptr inbounds i64, ptr %register.marks, i32 7
  %50 = load i64, ptr %49, align 4
  %51 = icmp eq i64 %50, -1
  br i1 %51, label %stack.ok2, label %stack.fault1

stack.fault1:                                     ; preds = %stack.ok
  %52 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 0
  store i32 2, ptr %52, align 4
  %53 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 1
  store i32 9, ptr %53, align 4
  %54 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 4
  store i32 3, ptr %54, align 4
  ret i1 false

stack.ok2:                                        ; preds = %stack.ok
  %55 = and i64 %48, 15
  %56 = icmp eq i64 %55, 0
  %57 = sub i64 %4, 32
  %58 = icmp ule i64 %48, %57
  %59 = and i1 %56, %58
  br i1 %59, label %stack.ok4, label %stack.fault3

stack.fault3:                                     ; preds = %stack.ok2
  %60 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 0
  store i32 2, ptr %60, align 4
  %61 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 1
  store i32 9, ptr %61, align 4
  %62 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 4
  store i32 3, ptr %62, align 4
  ret i1 false

stack.ok4:                                        ; preds = %stack.ok2
  %63 = sub i64 %48, 8
  %64 = sub i64 %63, 1879048192
  %65 = icmp ule i64 %64, 4088
  %66 = icmp ule i64 %64, 4048
  %67 = icmp uge i64 %64, 4064
  %68 = or i1 %66, %67
  %69 = and i1 %65, %68
  br i1 %69, label %stack.ok6, label %stack.fault5

stack.fault5:                                     ; preds = %stack.ok4
  call void @forge_rt_report_scalar_boundary(ptr %context, i64 %63, i32 8, i32 2, i32 1)
  ret i1 false

stack.ok6:                                        ; preds = %stack.ok4
  %70 = getelementptr inbounds i8, ptr %1, i64 %64
  %71 = getelementptr inbounds i8, ptr %2, i64 %64
  store i64 5368713253, ptr %70, align 1
  store i64 -72340172838076674, ptr %71, align 1
  %72 = getelementptr inbounds i64, ptr %registers, i32 7
  store i64 %63, ptr %72, align 4
  %73 = getelementptr inbounds i64, ptr %register.marks, i32 7
  store i64 -1, ptr %73, align 4
  %74 = getelementptr inbounds i1, ptr %flags, i32 0
  store i1 false, ptr %74, align 1
  %75 = getelementptr inbounds i1, ptr %flags, i32 1
  store i1 %44, ptr %75, align 1
  %76 = getelementptr inbounds i1, ptr %flags, i32 3
  store i1 true, ptr %76, align 1
  %77 = getelementptr inbounds i1, ptr %flags, i32 4
  store i1 false, ptr %77, align 1
  %78 = getelementptr inbounds i1, ptr %flags, i32 5
  store i1 false, ptr %78, align 1
  %79 = call i1 @forge_guest_1000(ptr %context)
  br i1 %79, label %stack.ok8, label %stack.fault7

stack.fault7:                                     ; preds = %stack.ok6
  ret i1 false

stack.ok8:                                        ; preds = %stack.ok6
  %80 = getelementptr inbounds i64, ptr %registers, i32 7
  %81 = load i64, ptr %80, align 4
  %82 = getelementptr inbounds i64, ptr %register.marks, i32 7
  %83 = load i64, ptr %82, align 4
  %84 = icmp eq i64 %83, -1
  br i1 %84, label %stack.ok10, label %stack.fault9

stack.fault9:                                     ; preds = %stack.ok8
  %85 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 0
  store i32 2, ptr %85, align 4
  %86 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 1
  store i32 9, ptr %86, align 4
  %87 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 4
  store i32 3, ptr %87, align 4
  ret i1 false

stack.ok10:                                       ; preds = %stack.ok8
  %88 = icmp eq i64 %81, %63
  br i1 %88, label %stack.ok12, label %stack.fault11

stack.fault11:                                    ; preds = %stack.ok10
  %89 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 0
  store i32 2, ptr %89, align 4
  %90 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 1
  store i32 9, ptr %90, align 4
  %91 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 4
  store i32 2, ptr %91, align 4
  ret i1 false

stack.ok12:                                       ; preds = %stack.ok10
  %92 = sub i64 %63, 1879048192
  %93 = getelementptr inbounds i8, ptr %1, i64 %92
  %94 = getelementptr inbounds i8, ptr %2, i64 %92
  %95 = load i64, ptr %93, align 1
  %96 = load i64, ptr %94, align 1
  %97 = icmp eq i64 %95, 5368713253
  %98 = icmp eq i64 %96, -72340172838076674
  %99 = and i1 %97, %98
  br i1 %99, label %stack.ok14, label %stack.fault13

stack.fault13:                                    ; preds = %stack.ok12
  %100 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 0
  store i32 2, ptr %100, align 4
  %101 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 1
  store i32 9, ptr %101, align 4
  %102 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 4
  store i32 2, ptr %102, align 4
  ret i1 false

stack.ok14:                                       ; preds = %stack.ok12
  %103 = getelementptr inbounds i8, ptr %2, i64 %92
  store i64 -1, ptr %103, align 1
  %104 = add i64 %81, 8
  %105 = getelementptr inbounds i64, ptr %registers, i32 7
  store i64 %104, ptr %105, align 4
  %106 = getelementptr inbounds i64, ptr %register.marks, i32 7
  store i64 -1, ptr %106, align 4
  %107 = getelementptr inbounds i1, ptr %flags, i32 0
  %108 = load i1, ptr %107, align 1
  %109 = getelementptr inbounds i1, ptr %flags, i32 1
  %110 = load i1, ptr %109, align 1
  %111 = getelementptr inbounds i1, ptr %flags, i32 2
  %112 = load i1, ptr %111, align 1
  %113 = getelementptr inbounds i1, ptr %flags, i32 3
  %114 = load i1, ptr %113, align 1
  %115 = getelementptr inbounds i1, ptr %flags, i32 4
  %116 = load i1, ptr %115, align 1
  %117 = getelementptr inbounds i1, ptr %flags, i32 5
  %118 = load i1, ptr %117, align 1
  %119 = getelementptr inbounds i64, ptr %registers, i32 7
  %120 = load i64, ptr %119, align 4
  %121 = getelementptr inbounds i64, ptr %register.marks, i32 7
  %122 = load i64, ptr %121, align 4
  %123 = icmp eq i64 %122, -1
  br i1 %123, label %stack.ok16, label %stack.fault15

stack.fault15:                                    ; preds = %stack.ok14
  %124 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 0
  store i32 2, ptr %124, align 4
  %125 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 1
  store i32 9, ptr %125, align 4
  %126 = getelementptr inbounds nuw %forge.native.forge_rt_process_result, ptr %process.result, i32 0, i32 4
  store i32 3, ptr %126, align 4
  ret i1 false

stack.ok16:                                       ; preds = %stack.ok14
  %127 = add i64 %120, 40
  %128 = icmp ult i64 %127, %120
  %129 = xor i64 %120, 40
  %130 = xor i64 %120, %127
  %131 = xor i64 %129, -1
  %132 = and i64 %131, %130
  %133 = icmp slt i64 %132, 0
  %134 = xor i64 %129, %127
  %135 = and i64 %134, 16
  %136 = icmp ne i64 %135, 0
  %137 = icmp eq i64 %127, 0
  %138 = icmp slt i64 %127, 0
  %139 = trunc i64 %127 to i8
  %140 = call i8 @llvm.ctpop.i8(i8 %139)
  %141 = trunc i8 %140 to i1
  %142 = xor i1 %141, true
  %143 = getelementptr inbounds i64, ptr %registers, i32 7
  store i64 %127, ptr %143, align 4
  %144 = getelementptr inbounds i64, ptr %register.marks, i32 7
  store i64 -1, ptr %144, align 4
  %145 = getelementptr inbounds i1, ptr %flags, i32 0
  store i1 %128, ptr %145, align 1
  %146 = getelementptr inbounds i1, ptr %flags, i32 1
  store i1 %142, ptr %146, align 1
  %147 = getelementptr inbounds i1, ptr %flags, i32 2
  store i1 %136, ptr %147, align 1
  %148 = getelementptr inbounds i1, ptr %flags, i32 3
  store i1 %137, ptr %148, align 1
  %149 = getelementptr inbounds i1, ptr %flags, i32 4
  store i1 %138, ptr %149, align 1
  %150 = getelementptr inbounds i1, ptr %flags, i32 5
  store i1 %133, ptr %150, align 1
  ret i1 true
}
