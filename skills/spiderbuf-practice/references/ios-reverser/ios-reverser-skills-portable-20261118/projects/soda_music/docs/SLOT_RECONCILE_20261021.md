# Slot 对账：runtime 0x1124CDD98 vs static 0x112E29D98 → 同一静态槽 0x1122E5D98（task-90）

> 材料：probe41/44/45 事件（含 module base）、main binary、probe41 vtable 32 项、probe44/45 provider slot 观测。
> 产出：`devirt/sign_core/slot_reconcile/slot_scan.json`；脚本 `scripts/vm_slot_reconcile.py`。纯离线。

## 0. 结论摘要

| # | 结论 |
|---|---|
| 1 | **probe44 的 0x112E29D98 与 probe45 的 0x1124CDD98 是同一静态槽**：按各自 module base 求 slide 后都换算到 **0x1122E5D98**（__DATA_CONST.__const） |
| 2 | **slide 表**：probe41 base=0x100980000→slide=0x980000；probe44 base=0x100B44000→slide=**0xB44000**；probe45 base=0x1001E8000→slide=**0x1E8000**；slot 差 0x95C000 = 0xB44000−0x1E8000 ✓ |
| 3 | **probe41 交叉验证完全吻合**：probe41 vtable 32 项 − slide 0x980000 = 静态 vtable 0x1122E5D98 的 32 项（如 0x10dae1718−0x980000=**0x10d161718**）；⇒ 之前字节匹配得 0x10d161618 是偏差（0x100），vtable+slide 才是权威 |
| 4 | **静态槽 0x1122E5D98 是静态初始化的 vtable（非 bss）**：`[0x1122E5D98]=0x10D161718`（vtable[0]），32 项全为函数指针（0x10d161700/704、0x10d16dad0、0x10d161aac/19b0/18a0/17d8/1b6c、0x10eaf9650… 等）→ task-88 的「文件值=0」是因为读了 probe44 的**运行期地址**（0x112E29D98），不是静态槽 |
| 5 | **真实 target = 0x10D161718**（静态）→ 运行期期望值 = **module_base + 0xd161718**（任何 run 都可用 base 验证）；该函数 192B，是闭包/方法 thunk：`x19=[x0+0x10]; refcount(x0+8); 布参数 0x10d16701c; call 0x10d161424(x19,...)`，无 FarmHash/MSSDK 直接调用 |
| 6 | invoker 0x10d16d9f4 指令边界确认：da10 slot_ptr；da14 target；da18 &value16B；da1c x3=0；da20 blr；**target = *(u64*)(*(u64*)(x0))** |

## 1. Slide 对账（决定性证据）

| run | module base | slide | 观测地址 | 换算静态 = 观测 − slide |
|---|---|---|---|---|
| np41 | 0x100980000 | 0x980000 | 0x10DAE1718 (vtable[0]) | **0x10D161718** = 静态 vtable[0] ✓ |
| np44 | 0x100B44000 | 0xB44000 | 0x112E29D98 (provider[0]) | **0x1122E5D98** ✓ |
| np45 | 0x1001E8000 | 0x1E8000 | 0x1124CDD98 (provider[0]) | **0x1122E5D98** ✓ |

- probe44 与 probe45 的 slot 地址差 **0x95C000 = slide44 − slide45**（16KB 对齐 0x257×0x4000）→ 同一静态全局。
- probe41 的 32 项 vtable 减 slide 后与静态表逐项吻合（旁证 slide 0x980000 与「观测值 = 静态值 + slide」关系）。
- 结论：**0x112E29D98/0x1124CDD98 均为运行期地址**；静态槽 = 0x1122E5D98（不需要 ±/偏移误读，也不需要 bss 写者假设）。

## 2. 静态槽 & vtable（0x1122E5D98）

- 段：`__DATA_CONST.__const`（静态初始化；**无运行期写者** — task-88 的「文件值 0」是读错地址导致）。
- 32 项（前 10）：`0x10d161718, 0x10d161700, 0x10d161704, 0x10d16dad0, 0x10d161aac, 0x10d1619b0, 0x10d1618a0, 0x10d1617d8, 0x10d161b6c, 0x10eaf9650, …`，其中 `vtable[0]=0x10d161718`（即 provider 的 blr target）。
- 对应 probe41 原始 32 项（0x10dae1718/0x10daedad0/0x10dae1aac…）−0x980000 后完全一致。
- 结论：provider 对象 `[0]` 指向该 vtable（运行期 = 0x1122E5D98+slide），`[[0]]` = vtable[0] = 0x10d161718（静态）。

## 3. invoker 指令边界（0x10d16d9f4，80B，36 条）

| 偏移 | VA | 指令 | 语义 |
|---|---|---|---|
| 0x00 | 0x10d16d9f4 | `sub sp,#0x30` | 入口；x0=provider, x2=&value16B |
| 0x10 | 0x10d16da04 | `ldr x8,[x2]; str x8,[sp,#8]; str xzr,[x2]` | 移入 16B 值 |
| **0x1c** | **0x10d16da10** | `ldr x8,[x0]` | x8 = provider→vtable（运行期 = 0x1122E5D98+slide） |
| **0x20** | **0x10d16da14** | `ldr x8,[x8]` | **x8 = target（静态 0x10D161718）** |
| 0x24 | 0x10d16da18 | `add x2,sp,#8` | x2 = &value16B |
| 0x28 | 0x10d16da1c | `mov x3,#0` | x3=0 |
| 0x2c | 0x10d16da20 | `blr x8` | 调用 target |
| 0x30 | 0x10d16da24 | `mov x19,x0` | 保存返回值；之后 0x10d137e60 清理 |

## 4. dynamic 最优 hook 方案（设备恢复后执行）

### 4.1 先拿 slide（必须）
```js
const mod = Process.getModuleByName('SchubertAppStore');
const base = mod.base;              // 期望 probe 后 base = 0x100000000 + slide
const slide = base.sub(ptr('0x100000000'));
// 期望：base + 0xd161718 == target（静态 vtable[0] + slide）
```

### 4.2 最优（推荐）：entry 内存读取链，无需 mid-function hook
- hook **module_base + 0xd16d9f4**（invoker 入口，onEnter）：
  - 保存 `x0`（provider）；
  - onLeave 中读取：`slot = u64(x0)`（= 静态 0x1122E5D98+slide）；`target = u64(slot)`；
  - **期望 target = base + 0xd161718**（静态 0x10D161718 + slide）；不一致 → 记录并 strip PAC 后用「前 32B 在 main binary 唯一命中」仲裁（注意用 slide 校正期望值，避免 task-82 的 0x100 偏差）。
- 该方案不依赖脆弱 mid-function attach（probe45 的 blr attach 失败）。

### 4.3 fallback
1. **mid-function hook**：`base + 0xd16da18`（`ldr x8,[x8]` 已执行、尚未 blr）onEnter 读 x8 = target；或 `base+0xd16da14`（读 x8=slot ptr）后按 [x8] 读 target。
2. **读运行期 slot**：`slot_rt = base + 0x122E5D98`（静态 0x1122E5D98+slide）；`u64(slot_rt)` = target（静态 vtable 已初始化，无需 watchpoint 写者）。
3. **target 入口**：`base + 0xd161718`；hook onEnter dump x0..x3/返回，并继续 hook **0x10d161424**（target 内调用的真实实现候选）。

### 4.4 target 函数 0x10D161718（静态，192B）行为
```
prologue（0xf0 栈）；x20=x3, x23=x2, x22=x1, x21=x0
x19 = [x0+0x10]
if (x0) refcount(x0+8)         // 0x10d147e44
ldr x8,[x23]; 移入 x2 参数     // 16B 值再搬运
0x10d145960 / 0x10d148090      // 参数构造（std::string/参数包）
0x10d16701c(...)               // 构造调用参数（6 参数）
0x10d161424(x19, ...)          // ← 真实实现候选（下一层，重点 hook）
0x10d1671b0 / 0x10d137e60      // 清理
返回 x19 = 0x10d161424 的返回值
```
- 该层无 FarmHash(0x10d10f4f8)/无 MSSDK CFF 直接调用 → 三头若在更深层，需 hook **0x10d161424** 及其子树。

## 5. 输出/验证清单
1. 设备恢复后：Frida 读 module base → slide；验证 target == base+0xd161718、slot_rt == base+0x122E5D98。
2. 打印 vtable 32 项（base+0x122E5D98 起），与静态表逐项比对（应全部 = 静态+slide）。
3. hook target 0x10D161718 与 0x10D161424：dump 入参/返回/输出 buffer；检查是否出现 26B/36B/942B/52hex/48b64；若出现则与 probe22/23 真值对拍。
4. 若 0x10D161424 内仍无三头输出 → 继续向下（caller/callee 图），或回到 B1 invoke 链（task-66/72/76 hook 清单）。

## 6. 对 task-88 结论的修正
- 「静态 slot=0x112E29D98、文件值=0、无静态写者」→ 错误：0x112E29D98 是 **probe44 运行期地址**；正确静态 slot = **0x1122E5D98**，是**静态初始化的 vtable**，vtable[0]=0x10D161718。
- 「probe41 真 target 0x10D161618（字节匹配）」→ 偏差 0x100；正确 = **0x10D161718**（vtable+slide 交叉验证）。
- 「0x10dae1718 是 strip 偏差」→ 实际 = 0x10D161718 + slide 0x980000（无偏差；probe41 值本身正确）。

## 7. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_slot_reconcile.py
# 输出 devirt/sign_core/slot_reconcile/slot_scan.json
#   含 slide 表/静态槽换算/invoker 指令/hook 方案/静态 vtable 32 项/target 分析
```
