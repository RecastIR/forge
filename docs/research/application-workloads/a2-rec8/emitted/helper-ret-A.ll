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
  br label %rva_1010

rva_1010:                                         ; preds = %rva_1000
  %CF1 = phi i1 [ %39, %rva_1000 ]
  %PF2 = phi i1 [ %52, %rva_1000 ]
  %AF3 = phi i1 [ %46, %rva_1000 ]
  %ZF4 = phi i1 [ %47, %rva_1000 ]
  %SF5 = phi i1 [ %48, %rva_1000 ]
  %OF6 = phi i1 [ %43, %rva_1000 ]
  %53 = getelementptr inbounds i64, ptr %registers, i32 0
  store i64 1, ptr %53, align 4
  %54 = getelementptr inbounds i64, ptr %registers, i32 7
  %55 = load i64, ptr %54, align 4
  %56 = add i64 %55, 40
  %57 = icmp ult i64 %56, %55
  %58 = xor i64 %55, 40
  %59 = xor i64 %55, %56
  %60 = xor i64 %58, -1
  %61 = and i64 %60, %59
  %62 = icmp slt i64 %61, 0
  %63 = xor i64 %58, %56
  %64 = and i64 %63, 16
  %65 = icmp ne i64 %64, 0
  %66 = icmp eq i64 %56, 0
  %67 = icmp slt i64 %56, 0
  %68 = trunc i64 %56 to i8
  %69 = call i8 @llvm.ctpop.i8(i8 %68)
  %70 = trunc i8 %69 to i1
  %71 = xor i1 %70, true
  %72 = getelementptr inbounds i64, ptr %registers, i32 7
  store i64 %56, ptr %72, align 4
  %73 = getelementptr inbounds i1, ptr %flags, i32 0
  store i1 %57, ptr %73, align 1
  %74 = getelementptr inbounds i1, ptr %flags, i32 1
  store i1 %71, ptr %74, align 1
  %75 = getelementptr inbounds i1, ptr %flags, i32 2
  store i1 %65, ptr %75, align 1
  %76 = getelementptr inbounds i1, ptr %flags, i32 3
  store i1 %66, ptr %76, align 1
  %77 = getelementptr inbounds i1, ptr %flags, i32 4
  store i1 %67, ptr %77, align 1
  %78 = getelementptr inbounds i1, ptr %flags, i32 5
  store i1 %62, ptr %78, align 1
  ret i1 true
}
