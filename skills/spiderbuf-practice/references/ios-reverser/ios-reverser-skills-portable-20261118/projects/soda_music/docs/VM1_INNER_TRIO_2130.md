# VM#1 执行内部找 trio：trace 分析（task-133）

- 数据：`projects/soda_music/dynamic/runs/20261022_223911_np207/events.jsonl`（sig n=1/2 + derefs + q1 + post）
- 脚本：`projects/soda_music/scripts/vm1_2130_trace_np207.py`（`--n/--all`，`--derefs` 可选）、`scripts/pure_trio_2130.py`（格式骨架）
- 产物：`devirt/vm1_2130/vm1_signer_trace_np207.json`（汇总）、`vm1_signer_trace_np207_n1.json`（trace 概要）、`vm1_signer_trace_np207_n1.txt`（人类可读：写序列 + 最终帧）

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **VM#1 完整 trace 成功**：runtime 空间（slide=0x2BB4000，首轮 dyld rebase + 页基址修复）执行 **2,071 条指令 → VM 返回 handler（0x10CD81D7C）**；**200 次写内存 / 74 个地址，全部在 VM 帧区（0x16E5635F0–0x16E563C60，q1 下方）**；464 次读（276 image + 188 VM stack，**0 heap 读**） | 实证 |
| 2 | **final regs**：`x0=0xFF5F9EBBF4AD2A74(VM opaque)`、`x1=0xA061440A061440(f_pc)`、**`x2=0x250(592)`**、`x3=tableB`、`x4=out+0x18`、`x5=program`、`x6=VM1 entry`、`x7=f_pc`、`x8=0`、`x19=0x16E563B50`、**`x20=0x1183D8000`**、`x22=0x7C00467`、`x27=0x1F`、`x28=0x16E563B40`、`sp=0x16E563610`、`lr=0xFF5F9EBBF4AD2A74` | 实证 |
| 3 | **trio 真值搜索（全 trace + 帧 + 寄存器）**：np207 n=1/n=2 的 **20B gorgon tail**、**26B gorgon raw**、**36B helios raw**（含逆序/按位取反变体）在 trace 写值、最终帧 dump（5KB）、访问过的栈页、final regs 中**均无命中** | 实证（否定） |
| 4 | ⇒ **trio 不是 VM#1 字节码在本执行状态下直接写出的字节**：VM 无 BL、无外部调用、只写自身帧；本 trace 中程序也未消费 heap 输入（0 heap 读）。VM 输出是 frame 中间态（寄存器 x2=0x250=592 疑长度/状态量） | 实证 + 推理 |
| 5 | **本次回放的输入缺口（重要）**：np207 的 sig 事件**缺 `progHex`/`tableAHex`/`tableBHex`**（np205 有）⇒ program/两表只能从静态镜像加载；而放置 `derefs`（20 个 heap/代码上下文）会导致 **82 条即异常**——原因是 deref 覆盖了 VM 引擎依赖的 `0x115824xxx` 表槽页 / 代码页（`--derefs` 开关可复现）。因此 trace 模式=**静态程序 + 真实 locals/out/q1，无 heap 输入** | 实证 |
| 6 | **与 np205 对照**：np205 的 progHex/两表齐全，回放同样 2071 insns；np205/np207 的 sig 输入在捕获里逐字节相同（locals/out/q1）→ 两 trace 相同，但真机 trio 不同 ⇒ **区分 trio 的输入在未被捕获的 nested heap 数据中**（derefs 只到一层） | 实证 + 推理 |

---

## 1. Trace 统计（np207 sig n=1，`vm1_signer_trace_np207_n1.json`）

| 项 | 值 |
| --- | --- |
| 指令数 | 2,071（到 RET handler） |
| 写内存 | 200 事件 / 74 唯一地址；全部在 `0x16E5635F0–0x16E563C60`（VM 帧，q1=0x16E563C60 下方） |
| 读内存 | 464（276 image 区 + 188 VM 栈；**0 heap**） |
| 终态帧 dump | 5,120B（q1-0x1000..q1+0x400），其中非零 ~431B（VM regfile/栈） |
| final regs | 见 §0 表 |
| trio_found | `[]`（20B tail/26B/36B raw+rev+not 全部未命中） |

## 2. trio 搜索方法与结果

搜索目标（4 组真值 × 3 变体）：
- 20B tail：`a12c6ba3a19619cee82f4543d06c381b413c331e`（np207 n1）、`f44952bedd48159150babdaa132e176c462dbcf8`（n2）
- 26B raw gorgon（np207 n1/n2）
- 36B helios raw：`644e8d6fce98e90d24f647e4cc1042de7c86c4ea3e5eedb6bf00c9498a22ad50b3ac9a…`（解码后）

搜索位置：trace 全部写值、最终帧 dump、访问栈页、final regs、heap 页（本模式无 heap 访问）；变体：raw / 逆序 / `^0xFF`。**结果：全部未命中**（`trio_found=[]`）。

## 3. 判定与缺口

- **VM#1 内部不含 trio 字节**：与 task-123（VM 无 BL）、task-130/132（VM#0 CFF 层无 crypto/不读 VM 输出）一致 → trio 的**最终编码必须在 VM 之外**（wrapper 之后或另一个 native 层）。
- **本 trace 的输入缺口**：`progHex/tableAHex/tableBHex` 未捕获 + derefs 放置冲突 ⇒ heap 输入未进入 VM。**真机 trio 每请求不同**，而 sig 捕获的 locals/out/q1 相同 ⇒ 差异输入在 **nested heap**（derefs 二跳以上）。
- 需要补抓（最小集）：
  1) np207 同格式补 **progHex(0x1000)/tableAHex/tableBHex(0x400)**；
  2) **derefs 递归一层**（对每个 deref 里的指针再解引用 0x80–0x200B，depth=2）；
  3) VM 返回后（post 同刻）**q1-0x1000..q1+0x400** 全量（VM 帧真实快照）——与回放终态帧逐字节对拍；
  4) wrapper 返回后 out 结构的后续使用点（谁读 out[1]=q1 指针）。

## 4. 纯 Python 化（骨架已交）

`scripts/pure_trio_2130.py`：
- 已实现格式组装：`build_gorgon(variant2, tail20)`、`build_helios(36B)`、`build_argus(khronos)`、`build_ladon()`、`build_medusa(ts,938B)`；含 4 组真值解析与 `--selftest`（格式对拍 OK）。
- `compute_gorgon_tail` / `compute_helios_digest` / `compute_medusa_payload` 为 **TODO**（等 native 层定位/补抓）。

运行：`.\.venv\Scripts\python.exe projects\soda_music\scripts\pure_trio_2130.py --selftest`

## 5. 复现命令

```powershell
# trace（默认不含 derefs，避免覆盖 VM 引擎依赖页）
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_trace_np207.py --n 1
# 含 derefs（可复现 82 条异常，用于定位冲突页）
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_trace_np207.py --n 1 --derefs
# 格式自检
.\.venv\Scripts\python.exe projects\soda_music\scripts\pure_trio_2130.py --selftest
```

产物：`devirt/vm1_2130/vm1_signer_trace_np207_n1.json`（trace 概要：pcs/writes/reads/final_regs/dumps）、`vm1_signer_trace_np207_n1.txt`、`vm1_signer_trace_np207.json`

---

## 6. 最终判定

**trio 不由 VM#1 字节码直接产出**（本 trace + 前序证据一致）。VM#1 的职责是把输入加工成 frame/寄存器中的中间态（final regs x2=0x250 为线索）；trio 的 20B tail/36B 编码函数仍未定位，下一轮优先级：
1. 补抓 prog/tables + nested heap（depth=2）+ post 帧；
2. 静态搜索读取 out[1]/q1 与 VM 帧偏移（-0x120/-0x118）的函数（wrapper 之后）；
3. 沿 task-132 新锚点 0x10CEC4618 / 0x10CDD46A8 继续。
