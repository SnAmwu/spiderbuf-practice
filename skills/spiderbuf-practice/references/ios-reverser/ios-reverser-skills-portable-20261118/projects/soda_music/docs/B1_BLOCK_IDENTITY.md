# 21.3.0 B1 块身份与 VM#2 追踪记录（round 43–46）

## B1 真实身份（round 43 确证）
- `__DATA_CONST` 0x1123E4FC0 block 描述符：size 0x20，签名 **`v16@?0@"TTHttpRequest"8`**；
- block literal：flags 0x50000000，**invoke = 0x10CE9E218（B1 invoke）**，descriptor=0x1123E4FC0；
- 相邻块：completion `v40@?...TTHttpResponse...` invoke 0x10CE9F4E4；MSSDK block invoke 0x10CEA4F90；`MSConfigML` 系列块（invoke 0x10CEA0E68）。
- ⇒ B1 = TTNet 注册的 **TTHttpRequest 请求过滤器**（每请求调用；np137 trio 写前 84ms）。

## 36 模块 handler 表（round 44）
- 0x1123E4E80–0x1123E4F98 共 36 个代码指针；np137 实测只有 9 个在启动早期各调用 1 次，之后不再调用 → **一次性初始化/vtable 项**，非每请求路径。

## B1 callee 清单（round 44）
- 361 BL / 89 唯一目标；工具类为主（0x10EA81CA0×84、0x10CD43B1C×14、0x10CD43A00×26）
- 唯一每请求一次的大调用：**0x10CE6120C（VM#1 runner）**
- 其余可疑：0x10CD743E8（tokenize/strlen）、0x10CD7464C（strcpy）、0x10CD460E0（std::string 拷贝）、0x10CD54488（vtable 封装）、0x10CD543FC（单例）、0x10CE300D0（时间）

## VM#1 程序#2（soda-vm task-124，round 45）
- 程序数据 **0x1109B8930**，runner 0x10CE6120C 调用 VM#1 0x10CD78BA4：
  - x0=程序#2, x1=locals{x0,w1,x2,x3}, x2=**0x1123E3540**（3 objc_const + 5 __LINKEDIT 只读常量）, x3=**0x1123E3680**（8 个 __TEXT native helper 0x10DBC7654…78C）, x4=out；
  - 程序#2 = **3072 words = 12KB 真程序**（程序#1 仅 256 words），循环展开缓冲区处理；native helper = ObjC/Swift isa 派发 + 字符串/数据拼接；
  - unicorn：合成输入下执行 200 万条无非法指令，但循环不终止 ⇒ 需真实输入。

## 动态限制
- hook VM runner / VM#1 会崩溃（VM 用 adr/PC 派生常量，Interceptor 重定位破坏）——np139 实测。
- malloc/free 热 hook 同样会拖垮/watchdog（np128–130、np142）。
- 可用：Process.setExceptionHandler、MemoryAccessMonitor、Memory.scanSync；无 Thread HWBP API（np141）。

## B1 调用 VM#2 前后（静态，round 46）
```
0x10ce9e82c bl 0x10ce300d0          ; 时间(ms)
0x10ce9e838 stp x8, x0, [sp,#-0x10]! ; 0x115dd49c4 + ts
0x10ce9e848 bl 0x10cd85de8          ; 格式化到 x19
0x10ce9e854 ldr x0,[x8]             ; x8=[x29-0xA0] → 上下文指针
0x10ce9e858 stp xzr,xzr,[x26,#8]; str xzr,[x26]  ; 清空 out 结构 (0x18)
0x10ce9e860 w1=0; x2=x24(ctx); x3=x26(out)
0x10ce9e86c bl 0x10ce6120c          ; VM#2
0x10ce9e870 mov x0,x26; bl 0x10ea7e49c ; 处理/释放 out
0x10ce9e878 x0=x25; bl 0x10cd43a00     ; 清理
```
⇒ VM#2 输出到栈结构 x26（0x18 大小），随后立即被 0x10EA7E49C 处理。

## 下一步
1. 反汇编 0x10EA7E49C，确认其语义（析构/释放）；在上游 0x10CE9E870 之前无 hook 手段时，改用 MemoryAccessMonitor 观察 x26 页面写入（配合 Process.setExceptionHandler 拿 fault PC）；
2. 用 np46 已知的 b1 调用时序 + x24 上下文对象地址，抓 x24/ x26 内存快照（B1 onLeave 时栈内容可能残留）；
3. 继续 unicorn：尝试用真实快照（B1 onLeave 栈拷贝）喂 VM#2。
