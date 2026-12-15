# 21.3.0 worker 0x10CD780A8 调用树与 VM#1 程序点静态解码（task-125）

- 材料：`projects/soda_music/ipa/SchubertAppStore_21.3.0`
- 脚本：`projects/soda_music/scripts/vm1_2130_worker.py`（`--callsites/--programs/--extra/--all`）
- 数据：`devirt/vm1_2130/`
  - `worker_vm_callsites.json`（127 个 VM#1 BL 调用点 + 每点 x0/x2/x3/x4/x8 静态解析）
  - `worker_programs.json`（126 个唯一程序：规模/opcode 分布/表指针）
  - `worker_extra.json`（worker 入口/body、wrapper、CECF 集群分类）
  - `worker_worker_entry.disasm.txt` / `worker_worker_body.disasm.txt`

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **worker 入口 0x10CD780A8 是跳板**：`b 0x10CD77A88`；真实 body = **0x10CD77A88**（opaque 常量分支调度 + 94 条 BL），规模 ≥0x600B | 实证 |
| 2 | **VM#1 是通用解释器**：全镜像 **127 个 `bl 0x10CD78BA4` 调用点**，其中 **126 个的 x0（程序数据）可静态解析，且 126 个程序各不相同**（= 每个虚化函数一套程序+两表） | 实证 |
| 3 | **worker 路径上的 VM 程序已定位**：`0x110869320`（site 0x10CD77A10，743 words）、**`0x110869FB0`**（wrapper **0x10CD84D0C**，192 words）、**`0x11086A280`**（wrapper **0x10CD84D98**，64 words）——后两者正是 lead 动态环里 `0xcd84d0c → VM#1 → 0xcd84eec` 的静态对应 | 实证 |
| 4 | **wrapper 模板确认**（0x10CD84D0C / 0x10CD84D98 同构）：保存 args → 构造 out `{adr callback, sp+栈缓冲, 0}` → `x0=程序VA, x1=&locals, x2=数据表, x3=代码表, x4=out` → `bl VM#1` → canary 校验 | 实证 |
| 5 | **0x10CD84EEC 不是 VM wrapper**：它是泛型可调用对象派发 `ldp x8,x0,[x0]; ldr x1,[x19+0x10]; blr x8`（带 magic 常量 `0x8FC37E4800000000`）→ 属 worker 用到的 callback/post 工具 | 实证 |
| 6 | **0xCECF 集群 = 编译器生成的异常/RTTI/容器辅助**：12 个条目均 0x18–0x1E8B，特征为 **vtable 存储**（如 0x10CECF090 把 `0x1123E6020` 写入 `[x0]`）、`ldr x9,[x2,#0x20]` 树搜索（0x10CECF160/1A8）、尾分支与 `blr` 间接调用，无业务字符串/无明显 hash 结构 ⇒ 与 0xCE59xx 同族（闭包/异常片段），**动态 hook 崩溃原因**（异常表/landing pad 语义）得到静态解释 | 实证 |
| 7 | **三头生成路径的重要线索**：worker body **直接调用 hash 上下文初始化 0x10CD465BC**（`bl 0x10cd465bc` @0x10CD78074），同段还有 XOR（0x10CD43B1C）、字符串比较（0x10CDB3924）等 ⇒ **三头/SHA1 级摘要的 native 部分在 worker 本体**，VM#1 程序是配套的数据变换（不是唯一生成点） | 实证 |

---

## 1. worker 入口/body

### 1.1 入口 0x10CD780A8

```asm
0x10cd780a8  b #0x10cd77a88        ; 尾跳到真实 body
```
其后紧跟的是**独立小 thunk 簇**（如 `0x10cd780ac ldrb w0,[x0,#0x10]; ret`、`0x10cd780b4 b __stubs` 等）——**不是** worker 代码，不要按线性反汇编误判。

### 1.2 body 0x10CD77A88（片段）

```asm
0x10cd77a88  stp x20,x19,[sp,#-0x20]! ... sub sp,sp,#0x30
0x10cd77a98  mov x19,x0                       ; 入参（请求参数对象）
0x10cd77a9c  mov w8,#0xad17 ; movk #0xa57a,lsl16   ; opaque 常量
0x10cd77aa4  mov w9,#0xc4e9 ; movk #0x70f8,lsl16
0x10cd77aac  mov w10,#0xc339 ; movk #0x1a77,lsl16
...          madd/udiv/cset 不透明谓词
0x10cd77b08  adrp x13,#0x1123b5000 ; ldr x13,[x13,#0x810]   ; VM 表槽 #1
0x10cd77b14  adrp x15,#0x1123b5000 ; ldr x15,[x15,#0x818]   ; VM 表槽 #2
...
0x10cd77bf8  bl 0x10cdb3924        ; 字符串比较
0x10cd77c5c  bl 0x10cd43b1c        ; XOR 字符串原语
0x10cd77c74  bl 0x10cd850d0        ; 子流程
0x10cd77c94  bl 0x10cd85de8
0x10cd77db0  bl 0x10cd780c0        ; thunk 簇（惰性初始化）
0x10cd78024  bl 0x10cd43b1c
0x10cd78074  bl 0x10cd465bc        ; ★ hash ctx init（SHA1 级）
```
- body 内的 BL 目标：`0x10CDB3924`（strcmp）、`0x10CD43B1C`（XOR）、`0x10CD850D0`、`0x10CD85DE8`、`0x10CD78558`、`0x10CD77CB4`、`0x10CD77E44`、**`0x10CD465BC`（hash init）**、`0x10EA7EDCC/7EEA4/7EEB0/7FC00/82714`（stubs）。
- ⇒ 与 lead 动态环（np172）一致：worker 线程内既有字符串/签名工具也有 VM#1 调用。

---

## 2. 所有 VM#1 调用点（127 → 126 程序）

`worker_vm_callsites.json` 逐点给出 `site / x0(程序) / x2(数据表) / x3(代码表) / x4(out)`。前 12 条：

| site | x0 程序 | x2 数据表 | x3 代码表 |
| --- | --- | --- | --- |
| 0x10CD77A10 | **0x110869320** | 0x1123B5840 | 0x1123B58C0 |
| **0x10CD84D68** | **0x110869FB0** | **0x1123B6240** | **0x1123B6290** |
| **0x10CD84DF4** | **0x11086A280** | **0x1123B6A18** | **0x1123B6A30** |
| 0x10CD8C0C4 | 0x11086B550 | 0x1123BAC90 | 0x1123BACB0 |
| 0x10CD8C158 | 0x11086E060 | 0x1123BB9D0 | 0x1123BB9E0 |
| 0x10CD8CB08 | 0x11086F080 | 0x1123BBC00 | 0x1123BBC20 |
| 0x10CD939E0 | 0x110873630 | 0x1123CA2F0 | 0x1123CA340 |
| 0x10CD93ED4 | 0x1108747D0 | 0x1123CAD00 | 0x1123CAD50 |
| 0x10CD98E24 | 0x110876E90 | 0x1123CB198 | 0x1123CB1A0 |
| 0x10CD98ED4 | 0x110876F70 | 0x1123CB910 | 0x1123CBB80 |
| 0x10CD98F68 | 0x1108BF990 | 0x1123CCAA0 | 0x1123CCAC0 |
| 0x10CD98FF8 | 0x1108C0AE0 | 0x1123CCB30 | 0x1123CCB50 |

**统计**：126 个程序规模 64–4096 words；opA top 恒为 `{0, 18, 39}`（ALU/dispatch 族）+ 少量 1(CMP/BR)、49 等。→ **VM#1 = MSSDK 的通用虚化函数库执行器**（每个被虚化的 native 函数对应一套程序+两表），不是单一签名程序。

worker 路径关键程序（`worker_programs.json`）：

| 程序 | 规模 | 调用点 | 表 | 备注 |
| --- | --- | --- | --- | --- |
| **0x110869FB0** | 192 words | 0x10CD84D68（wrapper 0x10CD84D0C） | 0x1123B6240 / 0x1123B6290 | lead 动态环中的 VM#1 调用 |
| **0x11086A280** | 64 words | 0x10CD84DF4（变体 0x10CD84D98） | 0x1123B6A18 / 0x1123B6A30 | 同模板第二实例 |
| 0x110869320 | 743 words | 0x10CD77A10（body 邻接函数） | 0x1123B5840 / 0x1123B58C0 | 与 worker 同区 |
| 0x11086B550 / 0x11086E060 / 0x11086F080 | 2755 / 1031 / 3606 | 0x10CD8C0C4/158 / CB08 | — | 大程序（可能是 signv5 主算法） |

> **三头判定**：这些程序本身**没有显式 26/36/942B 或 20/32B 长度常量**（VM 数据中未出现），且 worker body 直接调用了 hash init（0x10CD465BC）——因此**三头/SHA1 摘要的 native 部分在 worker 本体**，VM#1 程序承担配套数据变换（如 buffer 编码/拼装）。程序#2（0x1109B8930，B1 路径）与 worker 路径程序不同但同族。

---

## 3. wrapper / 工具静态形态（`worker_extra.json`）

| 函数 | 大小 | bl | blr | 判读 |
| --- | --- | --- | --- | --- |
| 0x10CD84D0C | 0x88 | 1 | 0 | **VM#1 wrapper**（out 模板 + 程序 0x110869FB0 + 两表） |
| 0x10CD84D98 | 0x88 | 1 | 0 | **VM#1 wrapper 变体**（程序 0x11086A280 + 两表；第 1 参经 x8 传入） |
| **0x10CD84EEC** | 0x30 | 0 | 1 | **泛型可调用派发**：`ldp x8,x0,[x0]; ldr x1,[x19,#0x10]; mov x2,#0x7e4800000000; movk #0x8fc3,lsl48; blr x8` → 不是 VM，是 callback/post 工具（magic 0x8FC37E4800000000 疑为元数据 tag） |
| 0x10CDD51B0 | 0x30 | 0 | 0 | 小函数（单例/引用包装类，无 BL） |

### 3.1 CECF 集群（12 条，`worker_extra.json → cecf_cluster`）

均为 0x18–0x1E8B 的小函数，特征：
- **vtable 存储**：`0x10CECF090: adrp 0x1123E6000+0x20 → str [x0]`（设置对象 vtable 指针）
- **容器/树搜索**：`0x10CECF160/1A8: ldr x8,[x1]; ldr x9,[x2,#0x20]; csel ... cbnz` → 典型 `std::map`/红黑树查找
- **尾分支/间接调用**：多条 `b`/`tail-branch`、`blr`；无业务字符串、无 XOR/hash 模式
⇒ **编译器生成的异常/RTTI/容器辅助片段**（与 0xCE59xx 闭包/异常片段同族）。**动态 hook 崩溃**由此得到解释（异常落地/异常表语义被破坏），后续静态分析应排除该簇。

---

## 4. 三头生成路径修正（相对 task-124）

1. task-124 的 B1 路径程序#2（0x1109B8930，runner 0x10CE6120C）仍然成立（B1 filter 每请求调用）；
2. **worker 路径（0x10CD780A8）才是 trio 相关主线程**：worker body 直接调用 **hash ctx init 0x10CD465BC** + XOR/strcmp 工具 + **VM#1 程序（0x110869FB0/0x11086A280/0x110869320 等）**；
3. **VM#1 不是单一签名器，而是 126 个虚化函数的通用执行器**——三头算法应定位在"worker body 的 native 段（hash init + 后续 XOR/编码）"与"worker 调用的某几个 VM 程序（如 0x11086B550/0x11086E060 等大程序）"的组合。

---

## 5. 下一步（优先级）

1. **完整反汇编 worker body（0x10CD77A88..0x10CD78300）** 并沿 `bl 0x10cd465bc`（hash init）追输入 buffer 与轮函数调用链（0x10CD46618 SHA1 轮）→ 还原 SHA1/SHA256 类摘要的输入域（很可能是 trio 的 20/32B 摘要）。
2. **反汇编 worker 的两个子流程 0x10CD850D0 / 0x10CD85DE8**（worker body 的直接 callee）→ 里面应有更多 VM#1 wrapper（对应程序 0x110869FB0 等）与头值组装。
3. 对 worker 路径的 3 个已定位程序（0x110869FB0 / 0x11086A280 / 0x110869320）用 unicorn 喂真实输入（worker body 参数对象）验证输出；
4. 126 程序按 `x0` 地址分组可反查各自所属 native 函数（site→wrapper→caller），形成"MSSDK 虚化函数库清单"（本轮已给 JSON，可继续批量命名）。

---

## 6. 复现命令

```powershell
# 全量：VM#1 调用点 + 程序解码 + worker/extra 分类
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_worker.py --all
# 单项
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_worker.py --callsites
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_worker.py --programs
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_worker.py --extra
# worker body 反汇编（已有 worker_worker_body.disasm.txt；重新生成见 --extra）
```

产物：`devirt/vm1_2130/{worker_vm_callsites.json, worker_programs.json, worker_extra.json, worker_*.disasm.txt}`

---

## 7. 未解

1. worker body 的 hash 调用（0x10CD465BC/0x10CD46618）输入来源与轮数/输出长度（需继续反汇编 0x10CD77A88 后续段）。
2. VM#1 126 程序与 native 函数的对应命名（已有 site→程序 映射，缺函数名）。
3. wrapper 表 0x1123B6240/0x1123B6290 的具体内容语义（8 指针数据表 + 8 native helper，与 task-124 的 0x1123E3540/0x1123E3680 同构）。
4. trio（26/36/942B）在 worker 代码中的最终组装/写头点需继续静态追踪。
