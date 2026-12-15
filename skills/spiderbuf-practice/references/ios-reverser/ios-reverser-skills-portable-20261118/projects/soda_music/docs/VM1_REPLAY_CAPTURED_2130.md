# 21.3.0 VM#1 程序#1 真实现场回放（np194/np193，task-126）

- 材料：`projects/soda_music/dynamic/runs/20261022_222052_np194/events.jsonl`、`..._221824_np193/events.jsonl`；二进制 `ipa/SchubertAppStore_21.3.0`
- 脚本：`projects/soda_music/scripts/vm1_2130_replay_captured.py`（`--reconstruct` / `--replay` / `--all`）
- 数据：`devirt/vm1_2130/replay_captured_np194.json`（2 snapshots，217KB 全分类 qword）、`replay_captured_np193.json`、`replay_captured_replay.json`（滑移空间回放结果）

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **dump 解析成功**：np194 2 条 snap 完全同构；localsHex 是 VM#1 解释器帧（0x200B @ fpsk=0x16FC2F1A0），其 qword 全部解出并分类（见 §1）。**关键字段齐全**：程序#1=0x1109886D0、tableA=0x1123D9590、tableB=0x1123B5CF8、VM f_pc magic=0xA061440A061440、**VM state=0x19637**、VM handler 返回址=0x10CD7B388、wrapper 0x10CDF5288 / 0x10CDF52F8、回调 adr 0x10CDFB658、4 个 ctx 栈指针 | 实证 |
| 2 | **progHex 与静态程序#1 逐字节一致**（`c1c61bb6 924747ee…` = 文件 0x1109886D0 内容）⇒ **程序数据无额外运行期解密**（“0xEE 编码”只是 VM 指令字的字节形态），可直接用静态二进制回放 | 实证（byte 对比） |
| 3 | **tableAHex/tableBHex 是运行期表内容**：tableA=0x1123D9590（6 个 __TEXT 代码指针）、tableB=0x1123B5CF8（VM opcode 编码表），已随 dump 一并保存 | 实证 |
| 4 | **回放已跑通到 VM#1 入口后 82 条指令**，但两种地址空间假设均以 `UC_ERR_EXCEPTION` 停在同一处（计算跳转到 0xFFFFFFFFFFFE69C9）⇒ 失败原因是 **x1（wrapper locals 块）/x4（out 结构）的精确地址未还原**，不是代码/数据缺失 | 实证（失败点明确） |
| 5 | **从 dump 找到 out 结构强候选**：locals qword[40..43] = `{0x10CDFB658(回调 adr), 0x16FC31410(栈缓冲指针), 0, 0}` → out 结构候选地址 = **fpsk+0x140**；另 qword[38]=`0x0000000100000171` 含 **w2=0x171** 标记 | 实证 |
| 6 | **回放所需完整初始状态**（下一抓取清单见 §4）：x0..x4 + sp/lr 寄存器快照（VM#1 入口 0x10CD78BA4 或 wrapper 0x10CDF5288 入口）、localsHex 的**精确起始地址**（相对 fp 的偏移）、heap 对象 0x2816D7A90/0x283133F00/0x2811C0400 的 dump | 待补 |
| 7 | **三头判定（更新）**：VM#1 程序#1 **无 BL/无外部调用**（task-123），因此它本身**不能产出 trio 头格式**；其输出写入 VM 内存（out/buffer），由 wrapper 0x10CDF5288 在 VM#1 返回后组装/写头。程序#1 的语义应为**中间摘要/数据变换**（20B/32B 级），三头需要 wrapper 的后续 native 代码 | 推理（基于 ISA/动态链） |

---

## 1. localsHex 结构（np194，static=qword-slide，slide=0xA30000）

| idx | runtime qword | 静态/含义 |
| --- | --- | --- |
| 0 | 0x17065F2A0 | 栈链（static 0x16FC2F2A0） |
| 1 | 0x10D7AB388 | **VM handler 0x10CD7B388**（lead np 帧链中的 VM handler） |
| 2 | 0x112E09590 | **tableA 0x1123D9590**（VM#1 x2） |
| 3 | 0xA061440A061440 | **VM f_pc 魔数**（PC 派生常量基底） |
| 4 | 0x1113B86D0 | **程序#1 0x1109886D0**（VM#1 x0） |
| 5 | 0x112DE5CF8 | **tableB 0x1123B5CF8**（VM#1 x3 派生表） |
| 6..9 | 0x170661320/308/318/300 | **4 个 ctx 栈指针**（static 0x16FC31320/308/318/300，与 ctx[] dump 对应） |
| 11 | 0x10D82B658 | **wrapper 回调 adr 0x10CDFB658** |
| 12..16 | 0x1706613F8/410/408/400 | 栈上下文指针（locals/out 候选） |
| 17..20 | 0x1888 / 0x1D / 0x1888 / **0x19637** | **VM state = 0x19637** ✓ |
| 22,33 | 0x10D825288 / 0x10D8252F8 | **wrapper 0x10CDF5288 / 返回址 0x10CDF52F8** |
| 25,29 | 0x10D8F2ACC / 0x10D8F2BCC | 0x10CEC2ACC / 0x10CEC2BCC（VM#0 调度器链） |
| 30 | 0x2816D7A90 | heap 对象（需 dump） |
| 34,39 | 0x283133F00 / 0x2811C0400 | heap 对象（需 dump） |
| 38 | 0x0000000100000171 | 含 **w2=0x171**（wrapper 模式参数） |
| 40..43 | `{0x10D82B658, 0x170661410, 0, 0}` | **out 结构候选**（回调 + 栈缓冲） |

---

## 2. 回放尝试与失败点

| 尝试 | 地址空间 | 假设 | 结果 |
| --- | --- | --- | --- |
| H1–H5 | 静态（image 0x100000000，切片 -slide） | x1/x4 = fp 偏移或 0x16FC314xx | 82 insn 后 `UC_ERR_EXCEPTION`，last_pc=0xFFFFFFFFFFFE69C9 |
| RT（runtime-space） | **运行时（image 0x100000000+slide，切片原始地址）** | x4=fp+0x58/0x50/0x60，x1=fp+0x78/0x80 | 同一失败点（VM 用真实 PC 派生常量时，out 结构/栈顶错位 → x11=*(x4+8) 取到垃圾 → 写入/跳转错乱） |

**失败点定位**：VM#1 prologue `ldp x10,x11,[x4]` → x11=栈顶（VM 用 x11 相对寻址），`x28=x11-0x120`（存程序指针）、`x24=x11-0x118`（寄存器文件）。若 x4 错，x11 错 → 82 条后 dispatch 目标算错。**结论：代码/数据正确，缺 x4 精确值**。

---

## 3. 程序#1 语义判定

- 程序#1（0x1109886D0，**256 words**，task-123）在 ISA 上是纯计算（无 BL/branch-out）；其输出写 VM 内存（out/buffer = x4 结构指向的区域），**不直接产生 26/36/942B 头**。
- 三头长度（26/36/942）与 20/32B 摘要的组装点在 **wrapper 0x10CDF5288 内 VM#1 返回之后**（与 lead 帧链 http_sign_gen_all=VM handler 内回调 0x10CD465BC 一致：遥测在 VM 内触发，但头字节组装在 wrapper）。
- 因此程序#1 的最可能角色：**为 wrapper 提供中间哈希/编码数据**（20B/32B 级），供 wrapper 后续与 device/时间/XOR 组合出 trio。

---

## 4. 回放所需补充材料（下一抓取清单）

| # | 缺什么 | 建议抓法 |
| --- | --- | --- |
| 1 | **VM#1 入口寄存器快照**：x0..x4, sp, lr（以及 wrapper 0x10CDF5288 入口的 x8,x0,x1,w2,x3） | 在 0x10CD78BA4 入口 hook（用**寄存器读取**，不 patch 指令；或先 hook wrapper 再在下一帧读取），dump 5 个寄存器即可 |
| 2 | **localsHex 的精确起始地址**（当前假定 = fpsk，需确认 dip 是否从 fp 或 fp-0x100 起） | 抓取时记录 buffer 的起始 runtime 地址（如 `Memory.read(fp-0x100, 0x300)`） |
| 3 | **out 结构内容确认**：x4 指向的 {callback, buffer_ptr, 0} 三 qword（当前候选 [40..43]） | dump x4..x4+0x20（若记录 x4）+ buffer_ptr 指向的 0x400B |
| 4 | **heap 对象 dump**：0x2816D7A90、0x283133F00、0x2811C0400（ctx 中引用） | 每对象 dump 0x120B（含 head + vtable） |
| 5 | ctx[] 4 个上下文与 0x10CD7B388 handler 的寄存器关系 | 在 VM handler 0x10CD7B388 处 dump x0..x19 + sp（VM 已进入 handler 时的现场） |

> 只要给到 #1（x0..x4/sp）与 #3（out 结构/buffer），本脚本即可完成完整回放（代码/程序/两表均已验证一致）。

---

## 5. 复现命令

```powershell
# 重构（生成 replay_captured_np194/np193.json）
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_captured.py --reconstruct
# 回放（静态 + runtime 两种空间假设）
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_captured.py --replay
```

产物：`devirt/vm1_2130/{replay_captured_np194.json, replay_captured_np193.json, replay_captured_replay.json}`

---

## 6. 未解

1. x4 out 结构与 x1 locals 块精确地址（决定回放成败的最后一块拼图；候选已在 §1 标出）。
2. 程序#1 的输出缓冲区长度/内容（需 #1+#3 后由 unicorn 观测）。
3. heap 对象语义（ctx 引用，可能携带 device/login 数据）。
4. wrapper 在 VM#1 返回后如何把程序#1 输出组装成 trio（需继续静态反汇编 0x10CDF5288 后段）。
