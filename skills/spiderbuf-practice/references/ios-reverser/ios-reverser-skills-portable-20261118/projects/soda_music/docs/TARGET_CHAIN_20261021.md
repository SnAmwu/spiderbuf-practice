# Provider target 子链分析：0x10D161718 → 0x10d161424（task-91）

> 材料：main Mach-O、task-90 的静态 vtable 0x1122E5D98/vtable[0]=0x10D161718、probe 真值（Gorgon/Helios/Medusa）。
> 产出：`devirt/sign_core/target_chain/tc_scan.json`；脚本 `scripts/vm_tc_scan.py`。纯离线。

## 0. 结论摘要

| # | 结论 |
|---|---|
| 1 | target 链 **0x10D161718 → 0x10d16701c（参数构造）→ 0x10d161424（实现）** 全部在 main __TEXT（Swift/ObjC++ helper 区），**不调用 MSSDK CFF（0x10cc–0x10cf）、不调用 FarmHash64 0x10d10f4f8、无 hex/base64 表引用、无 26/36/942B 或 52hex/48b64 大 buffer** |
| 2 | 0x10D161718（192B）语义：闭包/方法 thunk — `x19=[self+0x10]; refcount(self+8); 由 0x10d16701c 构造 6 个参数的调用包；调用 impl 0x10d161424(x19,...)；清理并返回 impl 结果` |
| 3 | 0x10d161424（164B）是 **值/对象比较或 hash 类实现**（调用 0x10d15a68c/6b8/884/998、0x10d1614c8、0x10d16714c、0x10d1671b0 等 Swift helper；无字符串/hex/hash 生成） → **不是三头生成器** |
| 4 | ≤3 层 callee 图 19 节点，**0 个 MSSDK/FarmHash 命中**；整条链无输出 buffer 构造（只有 16B 值的搬移/析构） |
| 5 | **vtable 结构非纯函数表**：vtable[0..8] 为代码方法（192/4/20/4/192/252/272/200/44B），[9..16] 是 **数据/元数据指针**（0x10eaf9650、0x10ef4fa7e、0x10f414f1d、0x10e9f09ef、0x10ea938d0、0x10ef39618、0x10f414f27；反汇编为非法指令 → 非代码），[17,18] null，[19,20] 方法 0x10d16653c/6594(88B)，[21,22] 0x10d166674(52B)/666a8(48B)，[25,26] thunk 0x10d1672d0/2d4，其余 null |
| 6 | 结合真值：**provider 的 target 子链不是三头生成点**（无 84 04/52hex/48b64/942B 迹象）；与 task-82 的 Swift 闭包结论一致 → 该 provider 对象是 Swift 值/集合辅助对象，不是 B1 头 provider |

## 1. target 0x10D161718（192B）反汇编要点

```
sub sp,#0xf0；保存 x0..x3 → x21=self, x22=x1, x23=x2, x20=x3
x19 = [self+0x10]                      ; 取内部对象
if (self) refcount(self+8)             ; 0x10d147e44（引用计数）
ldr x8,[x23]; 移入 sp+0x48；[x23]=0    ; 移 16B 值
0x10d145960(sp+0x28, x22)              ; 参数拷贝
ldrb w22,[self+0x20]                   ; 标志/类型字段
0x10d148090(sp+0x18)                   ; 取另一参数
0x10d16701c(sp+0x50, sp+0x48, sp+0x28, self, x20, 1, x22)   ; 构造调用包（6 参）
0x10d161424(x19, sp+0x50)              ; ← impl 调用（返回值 x19）
0x10d1671b0(sp+0x50) / 0x10d137e60(sp+0x48)  ; 清理
return x19
```

## 2. impl 0x10d161424（164B）

- 调用：`0x10d15a68c(44B)`, `0x10d15a6b8(120B)`, `0x10d15a884(52B)`, `0x10d15a998(4B)`, `0x10d1614c8(164B)`, `0x10d16714c(100B)`, `0x10d1671b0(68B)`。
- 这些函数均为 main __TEXT 内的 Swift/C++ 辅助（无 selector/无字符串常量、无导入加密符号）；组合形态符合 **值比较/相等性/hash 辅助**。
- 无 26/36/942 大 buffer 立即数、无 hex/base64 表、无 0x10cc–0x10cf/0x10d10f4f8 调用。

## 3. vtable 32 项分类（静态 0x1122E5D98 起）

| 槽 | 值 | 分类 | 大小/说明 |
|---|---|---|---|
| 0 | 0x10d161718 | 方法 | 192B（target 本身） |
| 1 | 0x10d161700 | thunk | 4B（b） |
| 2 | 0x10d161704 | 方法 | 20B |
| 3 | 0x10d16dad0 | thunk | 4B |
| 4 | 0x10d161aac | 方法 | 192B |
| 5 | 0x10d1619b0 | 方法 | 252B |
| 6 | 0x10d1618a0 | 方法 | 272B |
| 7 | 0x10d1617d8 | 方法 | 200B |
| 8 | 0x10d161b6c | 方法 | 44B |
| 9–16 | 0x10eaf9650 / 0x10ef4fa7e / 0x10f414f1d / 0x10e9f09ef / 0x10ea938d0 / 0x10ef39618 / 0x10f414f27 | **数据/元数据指针** | 反汇编非法（非代码），应为类型元数据/字符串/常量指针（main __TEXT const 区） |
| 17–18 | 0 | null | — |
| 19–20 | 0x10d16653c / 0x10d166594 | 方法 | 各 88B |
| 21–22 | 0x10d166674 / 0x10d1666a8 | 方法 | 52B / 48B |
| 23–24 | 0 | null | — |
| 25–26 | 0x10d1672d0 / 0x10d1672d4 | thunk | 4B |
| 27–31 | 0/0/0/0 | null | — |

- 结论：该结构是 **Swift 类/值类型元数据与函数表混合体**（不是纯 C++ vtable）；vtable[0]=0x10D161718 是集合/值辅助方法，不是三头生成器。
- 注：条目 9–16 是 0x10e/0x10f 区指针（main binary const/元数据），**不是 dyld cache 系统函数**；本表无 dyld 项。

## 4. 与真值/三头关系
- Gorgon `84 04`+26B/52hex、Helios 36B/48b64、Medusa 4B ts+938B payload：**在本链中无任何对应输出**（无大 buffer/无编码器/无 hash/FarmHash/MSSDK）。
- 结论：provider target 链是 **Swift 值/集合辅助（Hashable/Equatable/描述类）**，与三头生成无关；三头生成点需在其它路径，不应继续追此 provider 对象。

## 5. dynamic 精确 hook 清单（设备恢复后）
| 目标 | 动作 | 过滤/期望 |
|---|---|---|
| invoker 0x10d16d9f4（base+0xd16d9f4） | onEnter 存 x0；onLeave 读 `slot=u64(x0)`，`target=u64(slot)` | 期望 target = base+0xd161718（若不等→PAC/字节匹配仲裁） |
| **target 0x10D161718**（base+0xd161718） | onEnter dump x0(self)/x1/x2(&16B value)/x3；dump x0 对象 +0x00..+0x80、x2 的 16B；onLeave dump x0 返回值 | 只在 target==base+0xd161718 时记录；输出与三头真值对拍（预期不匹配→无生成） |
| impl **0x10d161424**（base+0xd161424） | onEnter dump x0/x1（x0 通常 = self+0x10 对象）与返回 | 预期为值比较/hash，无大 buffer |
| 参数构造 0x10d16701c | 可选 dump 6 参数（含 16B 值来源/self 字段） | 用于理解 16B value 结构与 seq |
| vtable 数据项 9–16 | 不必 hook（非代码） | — |
| 若需三头 | 回到 B1 invoke 0x10cdb9218 / context_register 0x10d1bff80 / TTNet filter 链（task-66/72/76） | — |

## 6. 未解/边界
- 本链已证非三头生成；三头生成点仍未静态定位。
- vtable 条目 9–16 为数据指针（需运行时按其结构解析，但与生成无关）。
- 建议 dynamic 不再在 provider 调用处花时间，直接回 B1 invoke/TTNet header map 链，或 hook 三头文本最终写入点（probe32/33 map）。

## 7. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_tc_scan.py
# 输出 devirt/sign_core/target_chain/tc_scan.json
#   含三根函数反汇编/callee 图/vtable 分类/常量扫描
```
