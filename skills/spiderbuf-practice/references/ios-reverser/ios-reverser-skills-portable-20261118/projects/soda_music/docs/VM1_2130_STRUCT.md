# VM#1 (0x10CD78BA4) 结构笔记 — round 34

## 结论（已验证）
- wrapper 0x10CDF5288 是：
  ```
  sign(out=x8, x0, x1, w2, x3) {
    canary;
    locals = {out, x0, x1, w2, x3, adr 0x10CDFB658, sp+0x2118, 0};
    VM#1(0x1109886D0, &locals, 0x1123D9160, 0x1123D9590, sp+0x30);
  }
  ```
- VM#1 0x10CD78BA4 与 cff 同族：**PC 派生常量**（adr x6=0x10CD78BA4 → mask/orn/add 常量链 → x9）与 `br x15` 计算跳转；prologue 静态计算得：
  - `x8(最终) = 0x1123B5CF8`（__DATA_CONST 内的表基址）
  - 计算路径：`base = *(0x115824530)=0x112911BD0`；`x9 = ((x7|0x1010104) ^ 0xFF5F9EBBF4AD2A74)`；`x8 = base + x9 + 0x1F8`
- 表 0x1123B5CF8 前 12 项为 0x10CD9xxxx 的**编码跳转目标**（低 2 位非零）：0x10CD97D9B / 0x10CD95B0B / 0x10CD93FBB / 0x10CD95733 / 0x10CD9235B / 0x10CD957A7 / 0x10CD9551B / 0x10CD947CB / 0x10CD936EB / 0x10CD9515F / 0x10CD94EC7 / 0x10CD95B0B。
  - 对齐后部分落在函数 prologue（如 0x10CD95730=stp prologue），部分落在函数中部 → 与 cff 一样是 **addr = table[i] − state** 的编码目标（VM#1 中 `ldr x9,[x29,#-0x60]; sub x15,x8,x9; br x15`）。
- 描述符表 0x1123D9160：3 组 {data,key} 指向 __DATA/BSS（0x1168CEA40/0x113477710、0x116E73E64/0x111A251C0、0x116E73E50/0x111A25420），运行时由 VM#1 解密/填充。
- 跳转表 0x1123D9590：6 个 __TEXT 指针 0x10DE9E76C/784/79C/7C8/7E0/7FC（VM#1 内部 basic-block 续点）。

## 动态
- np103：VM#1 被调用 ≥4 次，入参含 heap 结构；np104 Stalker call 事件 4219 条（解析格式待修）。
- np101/np102：wrapper 调用 69–73 次（会话内），输出结构 deep-walk 2 层不含 trio → 三头值由 VM#1 内部产生并可能直接写入其它 buffer/header 结构。

## 下一步
1. 复刻 soda-vm 对 cff 的静态法：decode VM#1 的 state/OPAQUE 常量与跳转表（addr = entry − state）；枚举 12 个目标块并 lift。
2. 用 unicorn 只映射 __TEXT/__DATA_CONST 相关页，仿真 VM#1（stub 外部调用），喂入 np103 捕获的实际入参 → 得到输出对拍。
3. 从 0x1123D9160 解密数据（运行时 BSS；需仿真或 hook 读取）。
