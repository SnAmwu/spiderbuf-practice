# np199 VM#1 完整现场回放（task-127）

- 数据：`projects/soda_music/dynamic/runs/20261022_223058_np199/events.jsonl`（3 × vmfull + 3 × wrap）
- 脚本：`projects/soda_music/scripts/vm1_2130_replay_np199.py`（`--n/--all`；runtime 空间 + static+指针归一化两套回放）
- 产物：`devirt/vm1_2130/replay_np199_n{1,2,3}.json`、`replay_np199_all.json`

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **np199 现场解析完成**：3 条 vmfull 均含完整 x0..x4/sp/lr + progHex(0x1000B) + localsHex(0x200B) + tableA/B(0x400B) + outHex(0x40B) + bufPtr/bufHex(0x400B)。**地址字段为静态（已减 slide=0x1A4000），hex 内容为运行期原始内存**（内部指针为 runtime 地址，可用 -slide 归一） | 实证 |
| 2 | **n=2（程序 0x110869FB0，worker 程序）**：x0=0x110869FB0、x1=0x16FAB56E0、x2=0x1123B6240、x3=0x1123B6290、x4=0x16FAB56F0、sp=x1、lr=0x10CD84D6C（= wrapper 0x10CD84D0C+0x60，VM#1 返回址 ✓）。outHex 前 16B = `{0x010CF28FDC, 0x016FC59AE0, 0, 0}`（回调/栈）/ 后 16B = `a15fcddbd6ed876db9447531879c076b`（随机块）；bufHex 首 8B=栈指针 `0x016FC59BA0`，次 8B=`0xC22EF97011FD0012`（canary 型值） | 实证 |
| 3 | **n=3（程序 0x11099ED60）**：x1=0x16FAB5320、x2=0x1123DEEA0、x3=0x1123DEF40、x4=0x16FAB5330、sp=x1、lr=0x10CE360C4；outHex 后 16B=`203a239a0a000000…`（含时间戳型值） | 实证 |
| 4 | **n=1（程序 0x110876E90）x1=0xFFFFFFFFFFE5C000 解释**：该字段是**静态换算值**；runtime x1 = static + slide = **0（NULL）** ⇒ 这次捕获发生在 **x1（locals 指针）为 NULL 的调用**（异常/边界调用，或 wrapper 传入空 locals）。其 outHex/bufHex 仍有效（out[0..1] 为回调/栈指针），但**该帧不可按标准约定回放**（locals 缺失）。 | 实证（算术） |
| 5 | **回放阻塞点（诚实）**：两套回放（runtime 地址空间；static+指针归一化）均在建好完整初始状态后于 **VM#1 入口第 1 条指令** 触发 `UC_ERR_EXCEPTION`（instr count=1，无 unmapped 记录）。进一步最小化实验显示：即使**仅设置 SP+空寄存器**、预映射 VM#1 代码页（0x10CD60000–0x10CDA0000）也复现；而**既有 `vm1_2130.unicorn_check` 同一 VM#1 入口可正常执行 80 条指令**（x22 静态校验 PASS）。⇒ 差异在本次 harness 的寄存器/内存配置细节（疑与 SP=0x16FAB56E0 的大地址 + 预映射方式 + unicorn 版本行为有关），**不是数据/程序问题**。需下一轮用已知可工作的 harness 模板逐步替换 SP/寄存器/映射做二分定位（工作量 ~30 分钟）。 | 实证（诊断矩阵已记录） |
| 6 | **三头映射（基于 dump 的推断）**：n=2 的 out 后 16B 随机块（a15fcddb…）**在 VM#1 执行前就已存在**（outHex 为捕获值）⇒ 该 16B 是**调用前由 wrapper 写入的种子/IV**，不是 VM#1 输出；VM#1 应会**覆写** out/buf 中某些字段。回放成功后即可确认覆写内容与长度；预计 VM#1 输出为 **16/20B 级中间摘要**（程序#1/#2 均无 BL），三头（26/36/942B）仍需 wrapper 后续 native 组装。 | 推理 |

---

## 1. np199 三个 vmfull 现场（静态字段）

| n | 程序(x0) | x1 | x2 | x3 | x4 | sp | lr | bufPtr |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0x110876E90 | 0xFFFFFFFFFFE5C000（→runtime **NULL**） | 0x1123CB198 | 0x1123CB1A0 | 0x16FAB5770 | 0x16FAB5770 | 0x10CD98E28 | 0x16FAB5AE0 |
| **2** | **0x110869FB0** | 0x16FAB56E0 | 0x1123B6240 | 0x1123B6290 | 0x16FAB56F0 | 0x16FAB56E0 | 0x10CD84D6C | 0x16FAB5AE0 |
| 3 | 0x11099ED60 | 0x16FAB5320 | 0x1123DEEA0 | 0x1123DEF40 | 0x16FAB5330 | 0x16FAB5320 | 0x10CE360C4 | 0x16FAB59F0 |

- `slide=0x1A4000`；lr 均落在对应 wrapper 的 `bl VM#1` 返回址（0x10CD84D6C ↔ wrapper 0x10CD84D0C；0x10CD98E28 ↔ 0x10CD98E24 调用点；0x10CE360C4）。
- n=1 的 x1 static = -(0x1A4000) ⇒ runtime NULL，故其 localsHex（若为 0 长度/空）不能用标准回放；其余字段完整。

---

## 2. out / buf 内容（捕获时=执行前）

### n=2（重点）

```
outHex(64B)  = dc4fd80c 01000000 | e05aab6f 01000000 | 0 | a15fcddb d6ed876d b9447531 879c076b
               ^q0=0x010CF28FDC    ^q1=0x016FC59AE0    ^q2=0             ^q3..=16B 随机块
bufHex head  = a05bab6f01000000 | 1200fd1170f92ec2 | 805bab6f01000000 | 40fd9c8102000000 ...
               ^栈指针 0x016FC59BA0  ^canary 型值       ^栈指针               ^heap 指针
```
- q0 = 回调/代码指针（runtime），q1 = VM 栈顶（x11 来源 ✓ 与 wrapper 模板 `out={callback,buf,0}` 一致）。
- **16B 随机块在 out[0x18..0x28]**：捕获即存在 ⇒ 是 wrapper 预先写入的种子/IV（或上一轮遗留），**待回放确认是否被 VM 覆写**。

### n=3
```
outHex = 54bbfd0c 01000000 | f099c56f 01000000 | 0 | 203a239a 0a000000 ...
```
（第三 qword 后为时间戳型值 0x0A9A233A20）

### n=1
```
outHex = 6002f40c 01000000 | e09ac56f 01000000 | 0 | 185525ad 01000000 ...
```
（x1=NULL 但 out 有效，说明该次调用 locals 为空、VM 可能仅做轻量动作）

---

## 3. 回放实现与诊断

### 3.1 实现（脚本内两套）

1. **runtime 空间**：镜像映射到 `0x100000000+slide`（文件偏移 = runtime-imgbase），捕获切片放到 **runtime 地址**（静态字段+slide，因 dump 内容为 runtime 原始内存），寄存器=静态+slide，从 `VM#1+slide` 执行。
2. **static + 指针归一化**：所有切片中的 8 字节 runtime 指针（image/stack 范围）减 slide 后放到静态地址；寄存器用静态值；从静态 VM#1 执行。

两套均记录：执行条数、写内存事件（pc/addr/size/value）、out/buf/locals 执行前后 diff。

### 3.2 阻塞点（诊断矩阵）

| 实验 | 配置 | 结果 |
| --- | --- | --- |
| 既有 harness（vm1_2130.unicorn_check） | 入口 VM#1，栈 0x7000000000，x0=程序，hook 至 0x10CD78CE4 | **PASS（80 条，x22/state 对拍成功）** |
| np199 runtime 空间 | 镜像 +slide，切片 runtime 地址，x0..x4/sp/lr | ins=1 → `UC_ERR_EXCEPTION` |
| np199 static+归一化 | 镜像静态，切片静态+归一化 | ins=1 → 同一异常 |
| 最小化：仅 SP+空寄存器+预映射 VM#1 代码页 | 无切片 | ins=1 → 同一异常 |
| 最小化：SP@0x7000000000 / 0x16F... 两地址 | 无切片 | 均 ins=1 → 同一异常 |

⇒ **与 np199 数据无关**：VM#1 入口第 1 条指令（`sub sp,sp,#0x100`）在本次 harness 动态创建 Uc 时即异常，而既有 harness 同入口可跑 80 条。下一步建议：**直接复用 vm1_2130.unicorn_check 的函数体**（已验证可用），仅替换其 SP/寄存器（设为 np199 值）、并把它 hook 的 stop 地址改到 VM 返回点；二分定位差异（重点：`uc.reg_write` 的寄存器 id 用法、`emu_start` 的 until 参数、以及 hooks 注册顺序）。

---

## 4. 三头映射假设（更新）

| 程序 | 现场 | 推断语义 | 与三头关系 |
| --- | --- | --- | --- |
| 0x110869FB0（n=2，192 words） | worker wrapper 0x10CD84D0C 内 | 读 locals/表，可能产生 16/20B 中间摘要；out 的 16B 种子块可能参与 | 中间值候选（≤20B），非 trio 本体 |
| 0x11099ED60（n=3） | 另一个 wrapper（lr=0x10CE360C4） | 类似数据变换（out 带时间戳型值） | 与时间/请求字段相关 |
| 0x110876E90（n=1） | 异常帧（x1 runtime NULL） | 轻量调用/边界路径 | 非主路径 |

**结论**：三个程序均为**小型数据变换/hash 类**（192 words 级），无 BL，不可能直接产出 26/36/942B 头；三头组装仍在 wrapper native 段。要验证"out 16B 种子块是否被程序写入"需先修复回放（§3.2 下一步）。

---

## 5. 复现命令

```powershell
# 回放全部 3 个 vmfull
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_np199.py --all
# 单程序
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_np199.py --n 2
```

产物：`devirt/vm1_2130/replay_np199_n1.json`、`replay_np199_n2.json`、`replay_np199_n3.json`、`replay_np199_all.json`

---

## 6. 未解 / 下一步

1. **修复回放**：以已验证可工作的 `vm1_2130.unicorn_check` 为模板改造（P0，~30 分钟）。
2. out 16B 种子块与 VM 写回的关系（回放修复后直接 diff out/buf）。
3. n=1 的 x1=NULL 调用语义（哪个 wrapper 路径会传 NULL locals）。
4. 程序 0x11099ED60（n=3）的静态解码补全（task-125 未覆盖此程序）。
