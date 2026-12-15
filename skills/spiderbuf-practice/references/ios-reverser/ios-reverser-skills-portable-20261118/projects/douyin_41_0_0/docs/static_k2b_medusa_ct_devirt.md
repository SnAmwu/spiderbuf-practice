# static_k2b — medusa CT 区（ct597）反虚拟化 / mid-state 离线执行

> 目标（task-20）：把 medusa 主程序 `0x2A2BF9D0` 的 CT 区 `[+0x928C, +0xD608)`（4319 words）在 Python/unicorn 里离线执行，
> 产出 `ct597`（或 `ks597`），用 `artifacts/ks597_samples.json` 的 8 条真值验收；否则交出**指令级阻断证据**。
>
> 边界：离线只读，不碰设备；所有设备数据来自 `capture/`（lead 采集）。

## 1. 结论（一句话）

**mid-state boot 成功**：从 CT 区入口 `PC = PROG+0x9290`（`0x2A2C8C60`）起跑，用 pv45b n=8 的真实 32×u64 VM 寄存器组 + 4 个 4KB 栈页，
在 unicorn 里**真实执行了 568,111 条 VM 指令、覆盖 640 个 CT 区偏移**（`0x9290 → 0x9xxx → 0xA3xx → 0xA60C`），
证明 CT 区前半段（含写入 597B 缓冲前的准备代码）**可离线执行**。

**阻断点（指令级）**：执行停在 **`0xA194` 起的 SM3 形态 mix 循环**（`0xA194..0xA60C`，热点 `0xA3A8..0xA434`），
该循环的消息字读取基址寄存器 `X1` 在 boot 中为 `0` ⇒ 循环反复从地址 `0` 读 4 字节（`ct_boot_nullread.json` 记录 482 次低地址读），
**永远拿不到消息内容**，因此循环不退出、也不会再调用 provider、到不了 `b64enc` 站点 `+0xD608`。

**根因**：`X1` 由 `0x9354` 处的 `op45`（`X[dst] = *(u64*)(X[base]+sxth(imm))`）从 **`*(0x2BAA5DFF0)`** 载入，
`0x2BAA5D000` 是本帧（pv45b 会话）的**设备堆对象页（X16 = 0x2BAA5DE40 指向的 import/object 表）**，
pv45b 采集只含 4 个栈页、**不含该堆页** ⇒ 读到 0。跨会话 overlay（pv51 的 `0x2BAA5D000`）能把值变得"像指针"（另一会话内容），
但**语义不匹配本帧**，循环仍不退出（`artifacts/ct_boot_overlay.json`）。

⇒ **离线复现 ct597 现在只差「同一帧的设备堆页」**，具体是第 5 节列出的 5 个页（其中 `0x2BAA5D000` 最关键）。

## 2. mid-state boot 装置（`scripts/_ct_devirt_boot.py`）

### 2.1 输入（pv45b n=8，dec#3 调用后边界）

| 项 | 值 |
|---|---|
| capture | `capture/vm_pv45b_20261117_153546.jsonl`（20 行，`P45 ` 前缀） |
| fstart top | `0x1700B02B0` |
| x1 / x4 | `0x1700AE5A8` / `0x1700AE5B0`（描述符） |
| 描述符 3×u64 | `{0x2879EA420, 0x1700B02B0, 0x0}`（marker / stack_top / 0） |
| **入口 PC** | rf[31] = `0x2AA2C8C60` → unslid **`0x2A2C8C60` = PROG+0x9290**（dec#3 调用点 `+0x928C` 的返回地址） |
| regfile | 32×u64，`rf[1]=0x78CBC38`(dec 包装)、`rf[16]=0x2BAA5DE40`、`rf[8]=0xFFFFFFFD7F957990`、`rf[12..15]=0x3B8D5998..`（VM 堆指针） |
| 栈页 | `top-0x2000 / top-0x1000 / top / top+0x1000` 共 4×4KB（含 `KS20` 片段、`com.apple.os.update-…` 等） |

### 2.2 引擎序言（`0x791ABB4`）关键约定（反汇编实证）

- `x4` = 描述符：`[x4]`→x10、`[x4+8]`=**stack_top**、`[x4+0x10]`→x12；
- **regfile 基址 `x24 = stack_top-0x118`**、**PC 槽 `x28 = stack_top-0x120`**；
- `mov x5,x0` —— **x5 = 程序基址寄存器**（多个 handler 用 `add x16,x5,<off>` 计算下一 VM PC）；
- prologue 把 `x1/x2/x3` 存到 `top-0xf8/-0xf0/-0xe8`，把 `x0`（入口 PC）写入 PC 槽；
- 尾部直接按 `word&0x3F` 查表（`[0x3AA29000+0x3f0]`）`sub handler, bias(0x40E8C)` → `br`。

### 2.3 两个致命细节（都是真实踩过的坑）

1. **prologue 后必须在 `0x791ACF8` 处恢复 regfile**：否则 prologue 的 `str xzr,[x24]` 会清掉 X0、重写 `top-0xf8/-0xf0/-0xe8/-0x20/-0x30` 等栈槽。`Boot.on_restore` 在 `0x791ACF8` 首次命中时 `mem_write(x24, cap_bytes)`。
2. **必须同时恢复 `x5 = PROG`**：prologue 的 `mov x5,x0` 会把 x5 设成 CT 入口（`PROG+0x9290`）而不是程序基址 ⇒ 所有计算跳转基址错误，表现为"跑进别的程序 / 假的 0x9854⇄0x9880 循环"。修复后执行流立刻线性推进。

### 2.4 观测方法（重要方法学）

**不能**在 `0x791D36C`（dispatch tail `br x15`）记 VM PC —— handler 尾部会自行计算下一 handler 并直接 `br`（内联派发），
该 hook 漏计 99%。正确做法：**在 PC 槽 `[x28]` 上加 `UC_HOOK_MEM_WRITE`**，每次派发都会写 PC 槽，得到完整 VM 指令流。
（`scripts/_ct_boot_stream.py` / 各 `_ct_boot_*.py` 均用此法。）

### 2.5 实测结果

`python -u scripts/_ct_boot_stream.py --max-insns 40000000`：

```
rc ok   vm_instr(medusa) = 568111   distinct offsets = 640
min/max off = 0x9290 / 0xA60C
prov = 0    imports = 0    faults = 0
reached = {0xD608: False, 0xC1F4: False, 0xCD50: False}
hot: 0xA3A8..0xA3C8 (各 5148), 0xA40C..0xA434 (各 6322)
tail: 0xA530 0xA534 … 0xA60C → 0xA530（周期）
```

⇒ CT 区前半段真实执行，最后稳定陷入 mix 循环。

## 3. mix 循环结构（`0xA194 .. 0xA60C`）

- **循环头 `0xA194`**：连续 `op7`（`ldrsw`）取 8/16/24/28 偏移的字 → `op14`(sub17) ALU 混合 → `op0`(sub10/11) 位运算 → `op62/op18/op45/op46/op34`；
- **唯一向后条件分支 `0xA544`**（`op30 sub19`，`word 0x45FC4DE`）→ 回跳 `0xA194`；
- **SM3 形态证据**：入口寄存器快照 `X4=0x79CC4519`、`X5=0x7A879D8A`（SM3 T0/T1），`X6=-0x20`、`X7=0x10`；
- **计数器 `X20`** 每轮 +`0x40`（64B/块）：`0x0, 0x40, 0x80, …, 0x2C0, …`（`ct_boot_a194.json` 12 条快照）；
  `X20` 的唯一非循环初值来源：`0x98EC` 处 `op45` 载入 `X20 = *(X1+0x1460)`——X1 为消息基址指针；
- **空指针读**：`0xA258/0xA25C/0xA26C/0xA274/0xA284/0xA288…` 全部 `pc=0x0/0x4/0x8`（`ct_boot_nullread.json`，共 482 次低地址读）；
  即消息基址 = 0 ⇒ 读到的"消息字"实际是进程 0 页（boot 里表现为 `0xFEEDFACF` 等 Mach-O 魔数残值）。

⇒ **循环不是死循环 bug，而是"消息指针=0"导致它无法推进。**

## 4. 空指针的根因链（指令级阻断证据）

| VM off | 指令（VM 语义） | 观测 | 结论 |
|---|---|---|---|
| `0x9350` | `X1 = *(X16 + 0xD0)` 的地址计算 | 写 X1=`0x2BAA5DFF0` | 取 X16 对象的字段地址 |
| `0x9354` | **`X1 = *(u64*)0x2BAA5DFF0`** | **读到 0** | 页 `0x2BAA5D000` 未映射 |
| `0x9378/0x937C` | 同型读 `*(0x2BAA5DFE8)` | 读到 0 | 同上 |
| `0x93BC/0x93C0` | 同型读 `*(0x2BAA5DE98)` | 读到 0 | 同上 |
| `0x98EC` | `X20 = *(X1 + 0x1460)` | X20=0 | 消息基址为 0 |
| `0xA194…` | mix 循环读 | 从地址 0 读 4B ×482 | 循环无法推进 |

`X16 = 0x2BAA5DE40` 是 pv45b n=8 真实寄存器值，指向**本帧的设备堆对象页**（含字符串/对象表）；
pv45b 采集只有 4 个栈页 ⇒ 该页缺失，全 0。

### 4.1 已尝试的补救（全部否证）

| 尝试 | 结果 |
|---|---|
| 用 pv45b n=9 边界起跑 | n=9 是 p6_32 入口，此时 s700 已是 CT 体，无 ks 可用 |
| 用 pv51/pv50/pv49 的 `eng2p`/`cp` 页 overlay（同地址覆盖 7 页，含 `0x2BAA5D000`） | 能读到值（如 `0x2BAA5DFF0: 0x287923730`），但那是**另一会话**的堆内容；循环仍不退出（`ct_boot_overlay.json`） |
| 用 PT/597B 合成消息页 | 无效（`0x14EE26000` 合成后循环仍跑 `0xA544` 17 万次） |
| 用 pv51 页 + PT 页 + pv50 页三路 overlay | 仍停在 mix 循环 |
| SM3/SHA256(PT 597/606/640/1024B)、SM3(627B/body/T21/hdr20/var2/x/digest 组合) | 均不等于任何已知 32B 摘要/keystream 片段 |

## 5. 现在缺什么（精确请求）

要跑完 CT 区并产出 `ct597`，需要**与 pv45b 同一帧（n=8 边界）**的下列设备页（4KB 页，按设备地址原样）：

| 页地址 | 用途（已证） | 优先级 |
|---|---|---|
| **`0x2BAA5D000`** | X16 指向的 import/object 表；`+0xD0/+0x8/+0x1A8` 字段被 0x9350..0x93C0 读 | ★★★ |
| `0x14D9D1000` | boot 读到 off 0xC30（2 次） | ★★ |
| `0x14EE26000` | off 0x240（1 次） | ★★ |
| `0x14DB4A000` | off 0xD0（1 次） | ★★ |
| `0x14D98A000` | off 0x870（1 次） | ★ |

采集方式（lead 侧，2 分钟一发）：沿用 `hooks/vm_pv45b.js` 的边界 hook；在 **n==8（dec#3 离开）** 时刻，
对 `X16`（= `*(x24+16*8)`）所在 4KB 页、以及上述 4 个地址各 `readByteArray(4096)` 一次（`Process.findRangeByAddress` 兜底，失败发 null）。
该窗口只有 ~2.8ms（pv69 实测），但单次 4KB 读是同步的、足够快。

拿到后：`_ct_devirt_boot.py` 只需 `mem_map(页) + mem_write` 即可继续；预期循环退出 → 执行到 `0xA60C` 之后 → 若命中 `0xD608`（b64enc）则能直接抓出 597B 缓冲并与 `ks597_samples.json` 对拍。

## 6. 交付物

| 路径 | 内容 |
|---|---|
| `scripts/_ct_devirt_boot.py` | mid-state boot 装置（`load_boundary/Boot/preload/prologue-restore(x5 fix)/peek`） |
| `scripts/_ct_boot_stream.py` | PC 槽流统计（`rc/vm_instr/distinct/hot/tail/reached`） |
| `scripts/_ct_boot_mixrw.py` | mix 区读写页统计 |
| `scripts/_ct_boot_loop.py` | mix 区条件分支命中（`0xA544` 1421 次） |
| `scripts/_ct_boot_nullread.py` | 低地址读（空指针读）记录 482 条 |
| `scripts/_ct_boot_x20writers.py` | X20（消息块计数器）写入溯源 |
| `scripts/_ct_boot_op45.py` | op45 handler 语义验证 `X[dst]=*(u64*)(X[base]+sxth(imm))` |
| `scripts/_ct_boot_regwrites.py` | X1 写入序列（`0x9350..0x93EC`） |
| `scripts/_ct_boot_heappages.py` | boot 触及的堆页清单（5 个未捕获页） |
| `scripts/_ct_boot_overlay.py` | 跨会话页 overlay 实验 |
| `artifacts/medusa_ct_devirt.json` | 本任务证据汇总（mid-state/循环/空指针/阻断/所需页） |
| `artifacts/ct_boot_*.json` | 各探针原始输出（a194/a544/loop/mixrw/nullread/op45/x20writers/reg1/heappages/overlay） |

## 7. 与既有结论的一致性

- CT body 布局仍成立：`s700(627B) = head9(9B) + ct597(597B) + T21(21B)`；`envelope = hdr20+var2+flags+x(2)+body606+T21`。
- p6→enc 的 110–113 个单 bit 翻转（`PERM=[0,6,5,7,1,4,2,3]`、作用域 `s700[0:240)`）与本任务是**两步**：
  本任务卡在"生成 s700 主体"，p6→enc 是其后的小 patch。
- 一旦本任务的 5 个页补齐，预期路径：mix 循环退出 → 写 `s700` → `+0xD608` b64enc → 得到 `ct597`。

## §8 addendum (2026-11-17 21:30) — pv71/pv71b overlay 结果 + 循环不退出根因

### 8.1 overlay 实测
| overlay | VM 指令 | distinct | max medusa off | 0xD608 | 0xC1F4 | 0xCD50 | prov | imports |
|---|---|---|---|---|---|---|---|---|
| 无 | 568,111 | 640 | 0xA60C | ✗ | ✗ | ✗ | 0 | 0 |
| pv51+pv50（7 页） | 568,111 | 640 | 0xA60C | ✗ | ✗ | ✗ | 0 | 0 |
| pv71（6 页） | 568,111 | 640 | 0xA60C | ✗ | ✗ | ✗ | 0 | 0 |
| pv71b（20 页，enter8 全集） | 852,076 | 640 | 0xA60C | ✗ | ✗ | ✗ | 0 | 0 |

⇒ 页缺失不再是主阻断；pv71b 使循环多跑（568k→852k）但轨迹集合不变。

### 8.2 循环结构（实测寄存器）
- 循环头 `+0xA194`；每块内 `X15 += 1`（0x10→0x40，共 49 轮）；`X25 = X15*4`（0x40→0x100）。
- 轮回边 `+0xA544`（op30 a=1 b=0 imm=-237 → eq 回 `+0xA194`）。
- 块尾 `+0xA60C`（op58）后**无条件跳回 `+0xA530`**。
- 退出分支 `+0xA610`（op30 a=21 b=0 imm=16，eq → `+0xA654`）**从未执行**。
- `X20` = 块偏移，每块 +0x40，**无上界**（0x0,0x40,…,0x680,…）。
- `X21 = -221 - X20`（初值 `0xFFFFFFFFFFFFFF23`，来自 `+0x98EC` 从 fork slot `top-0x6F4` 的 op45 载入 = 设备栈垃圾 0xFFFFFF23）。
- 循环操作的数据基址 `X16=0x1700AF998 / X19=0x1700AEEE4 / X3=0x1700AEFE0` **都落在已捕获的栈页内** ⇒ 数据可用。

### 8.3 阻断结论
循环在 `+0xA530..+0xA60C` 之间自转：块尾 `+0xA60C` 无条件跳回，使 `+0xA610` 的退出比较永远得不到执行；唯一的块计数 `X20` 无上界。⇒ **mid-state 输入仍缺「能改变 +0xA60C 走向的状态」**，该状态在设备 n==8→n==9 窗口由 VM 内部产生。

### 8.4 交付与请求
- 产物：`artifacts/ct_boot_stream2_overlay.json`、`ct_boot_stream2_pv71.json`、`ct_boot_pv71b.json`、`ct_boot_pv71b_verdict.json`。
- 仍需（device）：medusa dispatch 进入 `+0xA194` 时的 32×u64 regfile；或 n==8→n==9 窗口内 `+0xA544` 的命中次数（判断设备侧跑多少轮）；
- 或如果设备侧在 `+0xA610` 之前有其它路径（上一个块之后回到 `+0x9xxx`/`+0xBxxx` 再回来），需要那段 VM PC 序列。

## §9 pv71/pv71b 页到场后的复跑结论（2026-11-17 21:4x）

### 9.1 输入
- pv71：6 页（`0x2baa5d000` X16 对象表 / `0x14d9d1000` / `0x14ee26000` / `0x14db4a000` / `0x14d98a000` / top 页）。
- pv71b：20 页（n==8 enter/leave、n=9 p6、n=10 b64enc 三个时刻的 32×u64 regfile 与 13/9/9 页）。

### 9.2 实测
| 配置 | rc | VM 指令 | distinct off | max off | providers | reached |
|---|---|---|---|---|---|---|
| pv45b n=8（无 overlay） | ok | 568,111 | 640 | 0xA60C | 0 | a544/a194 |
| pv71 6 页 overlay | ok | 568,111 | 640 | 0xA60C | 0 | a544/a194 |
| pv71b 20 页 overlay | ok | 852,076 | 640 | 0xA60C | 0 | a544/a194 |
| pv71b enter8 状态自身起跑 | ok | 200,000 | — | 0xA60C | 0 | a544/a194 |

⇒ **20 页 overlay 后指令流与无 overlay 完全相同**（轨迹集合一致，只是同样循环多跑几轮）；换成 pv71b 自己的 enter8 regfile 起跑也复现同一结论。

### 9.3 控制流结构（本 boot 实际路径）
- `0x9880`（op47）→ `0x9884` 顺序；`0x9904`（op30, a=21,b=0, eq→0xA654）**eq 不成立** ⇒ 走 `0x9908`（设备加密链分支，正确）。
- 之后 `0x992c..0xA004..0xA190→0xA204`，进入 `0xA194` mix 环。
- 环内：`0xA544`（op30 a=1,b=0, eq→0xA194）1,639 次不跳、34 次回环；`0xA60C`（op58 无条件跳回 `0xA530`）1,638 次。
- **退出点 `0xA610`（op30 a=21,b=0, imm=16 → 0xA654）在本 boot 从未执行**：`0xA60C` 是无条件跳转，`0xA610` 只能靠顺序执行到达 ⇒ 我们永远不经过它。
- `X20` 每外层 +0x40，无观测到的上界；`X21` = `0xFFFFFFFFFFFFFF23`(-221)，来自 `0x98E8` op7 读栈槽 `top-0x6F4`（设备未初始化容器 len 字段，与 pv45b 捕获一致）。
- 数据基址 `X16=0x1700AF998` / `X19=0x1700AEEE4` / `X3=0x1700AEFE0` 全部落在已捕获栈页内 ⇒ 循环数据是齐的。

### 9.4 结论与下一请求
阻断不是缺页：页齐了 VM 流一字不差。缺的是**循环上界/退出条件对应的寄存器值**（控制流状态）。设备必然另有路径通往 `0xA610` / `0xB090..0xC1F4`（lead trace 中的区域）。
请采：**op30 handler `0x7920CA4` 在 n==8→n==9 窗口内的前 ≤2000 次命中**，记录 `{vmpc off, X1, X21, X20, X12, 是否取跳(target=next off)}`。据此可反推循环边界寄存器与设备值。
## 11. pv81 分叉点裁决与 CT 生成归属（2026-11-17 23:0x）

### 11.1 0x9880 不是退出点（推翻 hot=30 结论）
- `scripts/_ct_pv81_diag.py` 对 `pv81_snap enter8` 监听 PC 槽 `top-0x120` 的全部写：
  `rc=ok, final_native_pc=0x7922090, arm_insns_in_engine=40000000, pc_writes=568115, nonprog=0`；
  前 80 条 = `0x9290..0x93cc` 线性。⇒ **`rc=ok` 是 `--max-insns` 预算耗尽，不是 VM 返回**；
  `hot/vmpc_trace=30` 只统计 `ENGINE` 与 `0x791D36C` 两处（call 级），会低估 4 个数量级。
- `0x9880` 处 `op47 sub=17`（`0x1622046f`，F1=2 F2=24 F3=17 F4=0）= **寄存器写/移位**：
  实测 X1 `0x1709a7958 → 0x16310000 → 0x163138ab → 0x163138ab0000`（逐步左移 16），PC 顺序推进。
- `0x9878/0x987c`、`0xbd80/0xbd84`、`0xbf68/0xbf6c`、`0xd090/0xd094`、`0xa64c/0xa650` 都是**同一对**：
  `f6400f4e` = `op14 sub=61`（F1=30 F2=25，把 X25 搬到 X30）；`f8019c8e` = `op14 sub=50` = **VM-CALL**
  （`X[31]=PC+4`，跳到 `X[25]=0x2879ea420` = native glue thunk 表）。设备 1ms 采样落在这一对上，
  是因为 VM 在 native call 内阻塞时 PC 槽仍指向 call 指令。

### 11.2 到 0xa610 的条件：长度槽 = 68
- 出口 `0xa610` 判据 = `X[21] == X[0]`；`X21` 由混环按 `*(int32*)(top-0x6F4)`（= s700 容器的 `len` 字段）导出。
- 设备实测（pv79 tick1，pc=0x928c）：**该字段 = 68**；pv72/pv81 快照里是 `-221(0xFFFFFF23)`（未初始化垃圾）。
- 打完 `len=68`：`0xa194=1`（混环只跑 1 块）、`0xa610=1`、`0xa654=1`、`0xb090=1`、`0xbf6c=1`、
  `0xc1f4=1`、`0xd608=1`、`0xd984=1`；设备 pv76/pv78/pv79 的 29 个采样点覆盖 **26**
  （缺 `0x928c` 入口本身与 `0xd094`）。
- 第二道门：`0xc1fc..0xc274` 自旋，判据 `X[18]`（快照值 `0xAE71980` 为垃圾）；置 `X[18]=68`
  （或 0x44/0x40/0x100/0x274/0x270）即出环。
- `scripts/_ct_native_probe.py`（Block 钩子统计非 VM/非 engine 代码块）：`native_blocks=0`。

### 11.3 结论：627B CT 由 native helper 写入，VM 只负责编排
- 即使 `len=68 + X18=68` 走完全段到 `0xd984`：`prov_seq=[]`、`engine_frames=1`（`nprov=0`）、
  `s700.cap=0 len=68 ptr=0`。⇒ VM 侧 2592 个不同 offset 的执行**完全不改 s700**。
- 设备侧 s700 时间线：`pc=0x928c → len=68 ptr=0`；`pc=0xbd84 → len=627 ptr=0x11a6c98c0
  head=924fc8ae650145171828…`（9B 结构头吻合）。⇒ **CT 在 dec#3 之后由 native 调用写入**，
  这些 native 目标（glue thunk `0x79EA4xx` → 真实函数）在 boot 的地址空间里没有被执行。
- 因此后续主线从「VM devirt」转为「native 链执行」：boot 必须让 `op14 sub50` 真正 `blr` 到 glue thunk。

### 11.4 复跑
```
python -u scripts/_ct_pv81_diag.py --cap pv81_snap --at enter8 --max-insns 40000000
python -u scripts/_ct_native_probe.py --cap pv72 --len 68 --x18 68
```
产物：`artifacts/ct_pv81_diag.json`、`artifacts/ct_pv81_split_verdict.json`、`artifacts/ct_native_probe.json`。


## 12. native 链真执行（§11 主线的落地）

### 12.1 为什么要覆写三处
`_ct_devirt_boot.Boot` 继承 `_pv16_real.RealRunner` -> `mssdk_vm_sem.Sem` ->
`mssdk_vm_thunk2.Thunk2`。`Thunk2._install_hooks()` 在
`TRAMP = R.NATIVE_CALL_BLR = 0x791D388` 上装 `UC_HOOK_CODE`，`_tramp` 自己把
`PC` 写成 `NATIVE_RET = 0x791D38C`——**`blr x8` 这条指令从未执行**，所以
`x8`（glue thunk，如 `0x2879EA518`）指向的代码一页也不会被 fetch。

让 native 真跑需要三处修改（`scripts/_ct_native_real.py`）：

1. `_tramp` 改成手工 `blr`：`LR = NATIVE_RET; PC = x8`。
2. **覆写 `Thunk2._map_page`**：原实现按 *unslid* vmaddr 查文件；`x8` 是
   *slid* 地址（`0x280000000 + vmaddr`），于是 `0x2879FC000` 这类页会被
   map 成**零页**，执行到 `udf #0` 抛 `UC_ERR_EXCEPTION`。修法：
   `page - 0x280000000` 落在 `0x8000..0x283D2A14` 时从 AwemeCore 文件
   fd 懒映射该 4KB 页（`self._img.seek(unslid)`）。
3. import 边界 shim（真实现位于 dyld/libSystem，离线进程没有）：
   - `SLIDE + 0x7C67684` = imported `malloc`（jump-island 链
     `0x7C67684 -> 0xF8F2DCC -> 0x175E1FE4 -> 0x1F264424 -> 0x26EDD890
     -> 0x283E2D1C(adrp x16;ldr x16,[x16,#0xa78];br x16)`）；
   - `SLIDE + 0x7C0A1B8 / 0x7C09CBC / 0x7C0A020` = `memcpy(dst,src,n)`；
   - `__stubs`(`0x283D2A14 + 0x12F48`) 与 `__stub_helper`
     (`0x283E595C + 0x12B7C`) 区间的其余 import：返回 0、`PC = LR`。

### 12.2 实测（`--cap pv72 --len 68 --max-insns 2000000`）
```text
rc                 : ok            （不再是 UC_ERR_EXCEPTION）
glue_hits          : 21            （glue thunk 第一次真被执行）
text_pages_mapped  : 104
shims              : {malloc:1, memcpy:4, unknown_import:935}
hot (VM 派发)      : 1             （PC 槽只写一次 0x92b8）
prov / engine_frame: [] / 1
s700               : cap=0 len=68 ptr=0
```
指令级轨迹（`artifacts/ct_native_trail.json`，36543 条 + 首次 glue 前后 144 条）：

```text
0x791d380 ldr x8,[sp,#0x30]       ; obj
0x791d384 ldr x0,[x9]
0x791d388 blr x8                  ; <- 被覆写为手工 blr
0x2879ea518  stp x20,x19,[sp,#-0x20]!   ; glue thunk (x2 = 0x2879FB22C)
0x2879ea520  bl 0x79EAC40
0x2879eac40  mov x19,x0 ; ldp x8,x0,[x0] ; ldr x1,[x19,#0x10] ; br x8
0x2879fb438  b 0x79FB3D8          ; std::string copy ctor
0x2879fb3e4  bl 0x79FC9D0         ; frame setup: add x29,sp,#0x20; mov x19,x0; ret
0x2879fb3f0  str x8,[x0]          ; vtable 0x32371F38
0x2879fb404  tbnz w20,#0x1f       ; 负长度检查
0x2879fb40c  bl 0x7C67684         ; -> 我的 malloc shim，返回 0x1a0000000
0x2879fb410  str x0,[x19,#0x10]   ; data ptr
0x2879fb424  bl 0x7C09CBC         ; -> 我的 memcpy shim
0x2879fb428  strb wzr,[x22,x20]   ; NUL
0x2879eac10  epilogue ; b 0x791d38c (NATIVE_RET)
0x791d38c    ldp x3,x7,[sp] …     ; 引擎恢复
0x791d2d0    （引擎主循环）
0x791d36c    （派发）
0x7921658    （op45 handler）
```

⇒ **native 链确实能真跑**：string copy ctor / malloc / memcpy 全部执行到底并
正确返回，引擎也回到主循环。**但 VM 只再派发 1 次就不前进了**（`hot=1`，
`PC` 槽仅 19 次写入且全是线性 `0x2a2c8c60/64/68...`），随后执行流落到
`0x286e0dcb8` 等 native 深区、反复撞 unknown-import shim。

### 12.3 结论与下一步
- 「native 不执行」已定位并解决到可以执行；剩下的偏差是 **native 返回后
  VM 状态被写坏**（最可能：`malloc` shim 返回的假堆指针让 ctor 走的
  `cap/len` 写回与设备不同，或 `unknown_import` 一律返回 0 破坏了某个
  控制路径）。
- 因此下一轮（不需要新采集）：
  1. 把 malloc 改成「按 obj 布局回写 cap/len/ptr + 返回 16 对齐稳定地址」，
     并把 `unknown_import` 改成「按被调函数名分派」（用 `__stubs` 顺序 +
     bind 信息反查符号）；
  2. 一旦 `hot` 恢复数量级，`0x928c..0x9850` 的 14 连 VM-CALL 就会真跑，
     届时直接观察 `s700` 是否被写成 627B；
  3. 若写满，取 `s700[9:606]` 与 `pt[:597]` 异或，对 `artifacts/ks597_samples.json`
     的 8 条真值逐字节比对。

### 12.4 复跑
```
python -u scripts/_ct_native_real.py --cap pv72 --len 68 --max-insns 2000000
```
产物：`artifacts/ct_native_real.json`、`artifacts/ct_native_trail.json`。


## §13 native 真执行打通（`_ct_native_real.py`）+ 设备 v2 采集口径

### 13.1 装置与三处修改
- `scripts/_ct_native_real.py`（`class NativeBoot(B.Boot)`）在 `_ct_devirt_boot.Boot` 基础上做三件事：
  1. 覆写 `_tramp`：在 `TRAMP=0x791D388`（`blr x8`）处不再走语义桩，改为 `reg_write(LR, NATIVE_RET=0x791D38C); reg_write(PC, x8)` —— 手工执行 `blr`；
  2. 覆写 `Thunk2._map_page`：原实现按 *unslid* vmaddr 查文件，而 `x8` 是 **slid** 地址（`0x280000000+vmaddr`），会把 `0x2879FC000` 之类页 map 成零页 → `udf #0`/`UC_ERR_EXCEPTION`；改为 `page-0x280000000 ∈ [0x8000,0x283D2A14)` 时从 `ipa/app_bundle/AwemeCore` 懒映射 4KB 页；
  3. import shim：`SLIDE+0x7C67684`=malloc（bump 分配器，`x0`=字节数）、`SLIDE+0x7C0A1B8/0x7C09CBC/0x7C0A020`=memcpy（`x0 dst/x1 src/x2 n`）、`__stubs`/`__stub_helper`（`0x283D2A14+0x12F48` / `0x283E595C+0x12B7C`）=未知 import 返回 0 且 `PC=LR`。

### 13.2 实测（`--cap pv72 --len 68 --max-insns 2000000`）
`rc=ok`，`glue_hits=21`，`text_pages_mapped=104`，`shims={malloc:1, memcpy:4, unknown_import:935}`，`hot=1`，`prov=[]`，`engine_frames=1`。
指令级轨迹证明 glue thunk 首次被真执行：

```
0x791d388 blr x8
0x2879ea518 (glue) 0x2879ea51c stp x20,x19,[sp,#-0x20]!
0x2879ea520 bl 0x79EAC40
0x2879eac40 mov x19,x0 ; 0x79eac44 ldp x8,x0,[x0] ; 0x79eac48 ldr x1,[x19,#0x10] ; 0x79eac4c br x8
0x2879fb438 b 0x79FB3D8                       ; copy ctor
0x2879fb3e4 bl 0x79FC9D0                      ; frame setup (add x29,sp,#0x20; mov x19,x0; ret)
       写 vtable 0x32371F38 → 0x2879fb40c bl 0x7C67684 (malloc shim → 0x1a0000000)
0x2879fb410 str x0,[x19,#0x10] → 0x2879fb424 bl 0x7C09CBC (memcpy shim)
0x2879fb428 strb wzr,[x22,x20] → epilogue → 0x791d38c (NATIVE_RET)
0x791d390..0x791d3b8 → 0x791d2d0 (引擎主循环) → 0x791d36c → handler
```

### 13.3 「设备侧 native 链其实早就在跑，只是被语义桩吃掉」的最终确认
- 语义桩位置：`mssdk_vm_thunk2.Thunk2._install_hooks()` 的 `hook_add(UC_HOOK_CODE, self._tramp, begin=TRAMP, end=TRAMP)`；`_tramp` 直接把 `PC` 改成 `NATIVE_RET`，因此 `blr x8` 与 x8 指向的 glue thunk 一页都不会被 fetch。
- `_pv16_real.RealRunner._tramp` 只在 `fn in PROVIDERS` 或 `is_wrapper(fn)`（fn∈TEXT 且前 0x140 内有 `b 0x791ABB4`）时才真执行；glue thunk（`0x79EA4xx/5xx`）不是 wrapper ⇒ 全走语义桩 ⇒ `prov_seq=[]/calls=[]/real_calls=0`。

### 13.4 native 真执行后的「第一次 glue」对象与缺页
`pv72 leave8` boot 中第一次 glue：
```
obj = top-0x208 (0x1709a80a8)，objh = b0c29d8702000000 b07c9a7001000000 0021f30901000000 e86d9a7001000000 54d8069801000000 0400000000000000
  obj[0x00] = 0x2879dc2b0
  obj[0x08] = 0x1709a7cb0   (sret)
  obj[0x10] = 0x109f32100   (arg 容器指针)  ← 页 0x109f32000 未采
  obj[0x18] = 0x1709a6de8
  obj[0x20] = 0x19806d854
  obj[0x28] = 0x4
```
`0x109f32000` 缺失时 copy ctor `ldr w20,[x1,#0xc]`（读容器 len）得 0 ⇒ malloc(1)+memcpy(0) ⇒ VM 只再派发 1 次后停（`hot=1`，PC 槽 19 次写全线性 `0x2a2c8c60/64/68…`）。注入合成 608B 容器页不改变结论（`pcwrites` 仍 19、`hot=1`）。

### 13.5 与设备 pv89 的对齐（关键，回答「0x109f32000 对应设备哪一页」）
`pv89`（`capture/vm_pv89_20261117_234103.jsonl`）自洽快照 `enter8:dec`，`top=0x16c9642b0`。前两次 `blr` 命中：
```
hit1 n=8 x8=0x2879ea518 obj=0x16c9640a8 (= top-0x208!)  fn=0x2879fb438(copy ctor) sret=0x16c963848
     arg=0x11f8387c0  vt=0x2b2371f38 cap=33 len=32  ptr=0x114dcf070
     arg 容器页 0x11f838000 已采（4096B）；容器数据页 0x114dcf000 未采
hit2 n=8 x8=0x2879ea48c 同 obj/同 arg，fn=0x2879246d8
hit3/4 x8=0x2879ea4fc obj=0x16c964098 (= top-0x218)，arg 是代码指针 0x2879246d8
```
- **结构完全一致**：设备 `obj = top-0x208`、第一次调用也是 `0x79EA518 → copy ctor`、arg 是 `<vt=0x2b2371f38, cap, len, ptr>` 的 `std::string` 容器。
- **会话无关锚点**：`obj = top - 0x208`；`arg = *(u64*)(obj+0x10)`；容器布局 `<Q vt @0, u32 cap @8, u32 len @0xc, Q ptr @0x10>`。
- **pv72 leave8 缺的页 0x109f32000 = 该 session 的「arg 容器页」**，在 pv89 里等价为 `0x11f838000`（已采）。但 pv89 也缺 **容器数据页** `*(arg+0x10)&~0xfff = 0x114dcf000`。

### 13.6 v2 采集口径（精确 spec，设备侧照做即可）
**目标**：让 boot 从同一 session 的 `enter8:dec` 快照起跑时，native 链能连续执行（当前第二次 native 调用后 VM 不再前进）。

采集时机与内容：
1. 时机：`n==8`（第三次 b64dec）进入后第一个 medusa 帧；快照用 `enter8:dec` 或 `leave8:dec` 均可（现有格式即可：`fstart` 四参 + `rf` 512 hex + `top`）。
2. 在 `AwemeCore+0x791D388`（blr 站点）上记录**该帧前 8 次命中**，每次记录：
   - `i, n, x8, x0, x1, x2, x3, lr`
   - `objh` = `x0` 起 0x30 字节
   - `arg` = `*(u64*)(x0+0x10)`；`argPage` = pageOf(arg) 整页 4096B；容器字段 `argVt/argCap/argLen/argPtr`（`<QIIQ>`）
   - `data` = `argPtr`；`dataPage` = pageOf(argPtr) 整页 4096B（若可读）
   - `sret` = `*(u64*)(x0+0x08)`；`sretPage` = pageOf(sret) 整页 4096B
3. **另加**：同一 frame 内 `top-0x8000 .. top+0x1000` 的连续栈页（19 页）与 `X16` 页（现有）。
4. 若能同时采 2–3 个 frame 更好（`n` 分别 8/9），用于交叉验证 `top-0x208` 锚点。

**为什么这些页**：boot 与设备的分叉发生在「native glue 读到容器 len 后决定分支/继续」；缺页会把 `len` 读成 0，导致 copy ctor 产出空串且后续分支走偏。容器页 + 数据页 + sret 页是这条链的全部输入输出落点。

### 13.7 现状与未解
- 已完成：native glue 真执行（`glue_hits=21`）、copy ctor/memcpy 语义、A-B-A 循环确认（`0x79EA518→0x79FB438→0x79FB3D8→0x79FC9D0→malloc/memcpy→0x79FC8C8→0x79EAC10→0x791D38C`）。
- 未完成：boot 在第二次 native 调用（`x8=0x2879ea48c`，fn=`0x2879246d8`）之后 VM 不再写 PC 槽；指令轨迹显示执行漂移到 `0x286e0dc90` 一带（static-init/dtor 轮），最终 `PC=0` 结束 ⇒ 疑 `unknown_import` 一律返回 0 破坏了某条初始化表路径，或第二次调用需要的 sret/arg 页仍缺。
- 下一步（二选一）：
  a) 按 §13.6 采一版 v2（首选，能直接补齐 0x109f32000/0x114dcf000 这类页）；
  b) 我方继续修 `unknown_import`（按 `__stubs` 索引 + 符号兜底）与 malloc（按 obj 布局回写 cap/len/ptr），使 VM 回到循环。

## 15. pv92–pv97：设备侧观测路线全部判死；Sem 装置收口到「单缺口」

### 15.1 设备侧四条观测路线与判死证据

| 路线 | 采集 | 结果 | 判死原因 |
|---|---|---|---|
| MemoryAccessMonitor（一次性、命中即 disarm） | pv88/pv92/pv97 | hits = 0 且**流程冻死** | arm MAN 后该线程被 frida/系统观察点路径阻塞：f 恒 1、n 恒 8、无后续 mc/prov，8s 超时 `man_timeout` |
| 主循环 / dispatch 尾 hook（`0x791D2D0` / `0x791D36C`） | pv21/pv21b | app 拖死 | hook 频率过高（每条 VM 指令一次 JS 回调） |
| handler 内 store 指令 hook（`0x7922FE4` 等） | pv74a/b/c | `eng=0/frame=0/n=0` 或 attach 即死 | handler bank 内联派发，attach 后 VM 静默冻结 |
| 1ms `setInterval` 页轮询（hash 变即 dump） | pv59/pv80b/pv93/pv94/pv95/pv96 | tick 实际 **100–190ms/次**，600ms 窗只 2–4 tick | 本机 frida JS 单线程即便去掉全部日志仍被饿死；而 alloc→首次 608 memcpy 的窗口本身仅 ~120ms |

结论：**设备侧不能再定位「谁写了 alloc 返回的 608B 缓冲」**。可静态确认的事实只剩：

1. `pv83`：`pc=0x928c` 时 s700 = `{vt, cap=128, len=68, ptr=heap}`；`pc=0xc488` 时 = `{cap=628, len=627, ptr=heap}`；
2. `pv94/pv95`：`0x79FCB80`(string ctor alloc) 返回 ptr → **到首次 608 memcpy 时该 ptr 处已是 CT**；608B 的拷贝目的地从来不是写入现场；
3. `pv96`：alloc(608) 与首次 608 memcpy 相隔约 120ms，其间 JS 定时器只能插 0–1 次；
4. `pv93`：608 blob 的源页（scratch）在 300ms 内被复用改写 19 次，poll 页 19 份快照里**从不出现 608 blob 头**（`78689206…`）——poll 页选错，写入瞬间已过。

### 15.2 Sem 装置状态（`scripts/mssdk_ct_sem.py`，可复跑）

从 pv91 的 v2 采集（leave8 自洽快照）恢复 mid-state，补 `*(int32*)(top-0x6F4) = 68`
（设备 pv79 在 `pc=0x928c` 实测的 s700.len）后：

```
rc=ok  pcwrites=18951 uniq_offsets=2635  first=0x9290 last=0xd980
sites: fork 0x9904=1 | mix 0xa194=1 | mix-tail 0xa544=49 | mix-exit 0xa610=1
       0xb090=1 | 0xbb1c=1 | 0xbd84=1 | 0xc1f4=1 | 0xd094=1 | 0xd608=1
s700: vtable=0x2b2371f38 cap=0 len=68 ptr=0x0
32B blocks: e8ef46f7b11b565f44ddfcf1f75f6624926215beed34f69773f071abea91aad5 (base=0)
```

⇒ **控制流 100% 与设备 pv76/pv78/pv79/84 的采样链一致**（native 请求序列也与 pv91 blr
i1..i8 逐项相同），唯一缺口是 **s700 / 608B 缓冲的 `ptr` 在快照里为 0**：设备上它由
`0x79FCB80`（`std::string` ctor 内的 alloc，`add w0,w2,#1; stp w0,w2,[x19,#8]; b 0x7C67684`）
分配；我们的 Sem 模型对该链只做了部分建模，容器 ptr 未被写入真实堆地址，于是 VM 的
op32 逐字节块写到地址 0。

### 15.3 为什么「608 = 19 × 32B」是关键线索

- 设备侧：wire CT = `x(2) ‖ body(606)` = **608 B**，且 `608 = 19 × 32`（整）；
- Sem 侧：VM 在 `0xbb24..0xbc40` 用 `op32`（`strb w2,[x16,x1]`）**逐字节**写出一个 32B 块；
- 若 608B 缓冲确实是 19 个 32B 块的拼接，则 keystream/CT body 的生成式 = 「32B 块迭代」
  （块函数候选：SM3（T0=0x79CC4519/T1=0x7A879D8A 在 mix 环内确证）、或其对计数器/会话
  摘要的变体）。此前 SM3-CTR/流构造 >90 万组 0 命中，缺的是「块输入的确切来源」。

### 15.4 最后一发设备采集（pv98，仅一次、不轮询、不 MAN）

同 pv91 的 leave8 自洽快照流程，额外 3 个**一次性** dump（都在 hook 回调内直接读，
不使用定时器）：

1. `0x7944660`(memcpy) onEnter：首次 `n==608` 时 dump `readByteArray(src, 608)` 全文；
2. `0x79FB158`(string data ctor) onEnter：`len∈[560,620]` 时 dump `readByteArray(x1, len)`
   （= PT 明文）；
3. `0x78CB4D4`(b64enc) onEnter：dump `readByteArray(x0, x2)`（= 653B wire envelope）。

三样与 Sem boot 的同会话输出对拍即可判定：608 blob 是 **keystream** 还是 **CT**，以及
32B 块流是否就是它的分块。这是目前唯一能同时拿到「同会话 PT / CT / 608 blob」的口径。

### 15.5 交付物清单（离线可复跑）

- `scripts/mssdk_ct_sem.py` — CT 区 Sem 端到端执行器（本文 15.2 的数字由它产出）
- `scripts/_ct_boot_v2.py` — v2 capture 解析 + 页重建
- `scripts/_ct_devirt_boot.py` — mid-state 恢复（prologue tail 恢复 regfile、`x5=PROG`）
- `artifacts/ct_sem_run.json` — 15.2 的机器可读结果
- `artifacts/ct_null_probe.json` / `ct_null_probe_pv72.json` — null-base 写入普查
- `artifacts/ct_x16_probe.json` — 32B 块循环的寄存器/PC 轨迹
- `artifacts/blk_provenance.json` — 32B 块对快照页做 SM3/SHA 扫描（0 命中 ⇒ 块由 VM 现场计算）

---

## §16 608 blob 终裁 + VM 32B 块可判定性分析

### 16.1 608 blob 不是 wire CT、不是 keystream（双独立复核）

| 对象 | head | 26-bit 头约束@offset 0..39 | 与 ct597 对齐 | 与 ks597 对齐 |
|---|---|---|---|---|
| `blob608_1` (pv85 f1) | `cc71b30b…` | **0 命中** | 无（任意偏移） | 最佳 7/529 B |
| `blob608_alt` (pv85 f2) | `38aa1822…` | **0 命中** | 无 | 无 |
| `blob616` | `94aa13af…` | **0 命中** | = ct597 + T21[0:19]（113 单 bit 差） | — |
| `blob627` (= s700) | `9257996979012e1118` | **offset 0 命中** | 唯一载体 `[9:606]` | — |

- lead 侧（m12160）与我这侧（m12072–m12158）**独立**得到同一结论：608 的两个 blob 在任何偏移都
  不满足 s700 head9 的结构掩码 ⇒ 它们不是 `x(2)+body606` 形式的 wire CT，也不是 keystream。
- `b616[597:616] == b627[606:627][:19] == T21[0:19]`（`2c643e87c7b81af44bfebdfff88f71fff88f71`）
  ⇒ **616 = ct597 ‖ T21[0:19]**、**627 = head9 ‖ ct597 ‖ T21(21)**。
- 结论：**CT 的唯一载体是 s700[9:606]**；616 是它的 pre-patch 冻结副本（113 个单 bit 差，PERM 规则）。

### 16.2 VM 的 32B 输出块：来自 s700 容器内容 + len 槽的函数

`scripts/_ct_null_probe2.py` + `scripts/mssdk_ct_sem.py`（pv91 leave8，page0 mapped）实测：

| 条件 | 32B 块 |
|---|---|
| payload=0x00*68, len=68 | `e8ef46f7b11b565f44ddfcf1f75f6624926215beed34f69773f071abea91aad5` |
| payload=0xAA*68, len=68 | `4c7e426216477ffb767c27404e3f39b92e6bde0d415c1fcfc9e0e23838a43430` |
| len=128 / 200 / 597 | `a274b83b…` / `c1cd1a97…` / `881f4934…`（见 `artifacts/ct_null_probe2_len.txt`） |

⇒ 块是 **`(s700 payload, len 槽)` 的函数**，`ptr=0` 时读到的是我们补的页内容，
所以**它天然无法与设备 CT 比对**——设备在同一位置的 `s700` 是 `cap=128,len=68,ptr=0x10db99a70`（pv83），
我们缺那 68 字节真实 payload。

### 16.3 SM3 族变体全部否证（本轮新增，全部 0 命中）

以 `payload=0xAA*68`、目标块 `4c7e4262…` 为靶，测试：

- `sm3(payload)` = `6e10c90d…`；`sm3(0xAA*64/72/96/128/32)` 全部不等；
- raw SM3 compression（无 padding）：`comp(IV, P[0:64])`（BE/LE 序列化）、
  `comp(comp(IV,P[0:64]), P[64:]+zero/len_be/len_le)`（6 种）全部不等；
- `sm3(len4le‖payload)`、`sm3(len8le‖payload)`、`sm3(payload‖len8le)`、
  `sm3(vtable‖payload)`、`sm3(vtable‖cap‖len‖payload)`；
- 双层 `sm3(sm3(payload))`、`sm3` 的 32/64 字节截断前缀、`key+data`/`data+key`
  （key = `9cfc1a85…c671`，pv91 第一个 blr 的 32B arg）；
- 字节序变体 `swap8` / `swap4`（按 8/4 字节反转）。

⇒ **32B 块不是任何标准 SM3/SHA 的直接输出、也不是 SM3 的无 padding 中间态**。
这条线索到此为止：要判定它是「SM3 的定制 padding/定制 IV 版本」还是「VM 自己的 mix 循环（非 hash）」，
必须先有设备的 s700 真实 payload。

### 16.4 唯一还能推进的设备口径（单点、低风险）

在 `n==8`（第三次 b64dec）**onLeave** 时刻：

1. 读 `top-0x700` 的 s700 容器头（vt / cap / len / ptr），记 `{vt,cap,len,ptr}`；
2. 若 `ptr != 0` 且 `Process.findRangeByAddress(ptr)` 可读：`readByteArray(ptr, min(len,256))`，hex 落盘。

不需要 blr/ctor/provider 日志，不需要 MAN，不需要定时器。拿到这 68 字节后：

- 把 payload 注入 `_ct_null_probe2.py` 的 page0 → 重算 32B 块；
- 若块 == 设备 `0x79EA4C0` memcpy 的 608/616 源内容片段 ⇒ VM 就是 CT 生产者，式子在 VM 循环里；
- 若不等 ⇒ CT 由 native 层生成，转 `0x79FCB80` caller 链分析（本 doc §13 已有 ABI）。

### 16.5 附：ks597 样本现为 9 条

`artifacts/ks597_samples.json` 已加 `pv85_f1`（head `de9abee4f43d4eb67d9156c10545a023…`，
tail `a0a4649b7e9b4e22164b78324553e24d`，entropy 7.652）。

## §17 收口（2026-11-18 01:00，lead 按 §16 + 本轮设备事实合并；vm-static 在落盘前崩，本节由 lead 补写）

### 17.1 patch 层定论：不是密码变换，是「位平面写序」（单层）
- `s700(627) = [9B 约束头][ct597][T21(21)]`；`616 = [ct597 pre-patch][T21[0:19]]`；
- `616` 与 `s700[9:625]` 相差 **113 字节、每字节恰 1 bit**，翻转位置全部落在 `i<=230`（前 232 字节），`i>=231` 无翻转；
- 翻转位索引 = `PERM[s700pos % 8]`，PERM=`[0,6,5,7,1,4,2,3]`；两种写法 `PERM[(i+1)%8]`（以 616 坐标 i 计）与 `PERM[s700pos%8]` 逐项等价，**不存在两个 patch 层**；
- 无数据相关触发条件（pre/post 双向 63 个 0→1、50 个 1→0；各种 bit/偏移相关性 ≤63.7% 噪声级）⇒ 判定为**写入顺序（位平面）**：616 是同一逻辑缓冲在最后一个 bit-plane 尚未写完时的快照，T21 已在缓冲内。
- 结论：CT 生成式不需要额外「patch 算法」层；设备真值（pre=616[0:597]、post=s700[9:606]）与 9B 约束头、T21 全部在手。

### 17.2 s700 容器生命周期（设备实测，同 run `capture/vm_pv101_20261118_005444.jsonl`）
| 时刻 | cap | len | ptr | payload 头 32B |
|---|---|---|---|---|
| first608（n=8，第一次 608B memcpy onEnter） | 609 | 608 | 0x14d504080 | `111d0843…`（非 26-bit 约束头） |
| p6enter（n=9） | 628 | 627 | 0x14d50fc10 | `9298a7e84d013b1918…`（满足 26-bit 约束头） |
| encenter（n=10） | 628 | 627 | 0x14d50fc10 | `929887e84d013b1119…`（p6 之后单 bit 写序后的终值） |

- 另：`leave8`（n==8 b64dec onLeave）时 s700 = `{vt=0x2b2371f38, cap=0, len=0xFFFFFF23(-221), ptr=0}`（**未初始化**；len=-221 即 VM fork 判据 X21 的来源）；pv83 观测到的 `cap=128/len=68/ptr=0x10db99a70` 是 leave8 之后（pc≈0x928c）的中间态。
- 608 blob（`111d0843…`/`cc71b30b…`/`38aa1822…`）在任意偏移均不满足 26-bit 约束头 ⇒ **非 wire CT、非 ks、非 616 来源**（9 类范式 + 约束复核双重否证）；608 是同一 s700 对象在 resize 前的另一内容，与 CT 生成链无直接关系。

### 17.3 设备侧观测手段判死清单
| 路线 | 结果 |
|---|---|
| MemoryAccessMonitor on 608 src 页 / alloc 页（pv92/pv97） | arm 后 VM 冻结、命中 0/1 次 ⇒ 不可用 |
| 1ms 定时器轮询 alloc 页（pv94/pv96/pv98） | 有 hook 回调时实际节拍 100–190ms/tick，120ms 写入窗口采不到 |
| blr 站点 0x791D388 + 页轮询（pv84/pv93/pv95） | 只能看到 memcpy 拷贝终点，看不到生成现场 |
| handler bank Interceptor（pv22/23/25/74） | 一律冻死或杀会话 |
| libSystem memcpy attach | 魔改 frida 永久挂死（内部 0x7944660 可用） |
| 定时器精度自测（`hooks/timer_test.js`） | 空闲 1.6ms/tick，有回调时被拖到 100ms+ |

### 17.4 最终裁决
- **已解并可复现**：x-medusa 顶层布局（653 信封 / 627 s700 / 9B 约束头 / T21）、`s700` 生命周期、patch 层（位平面写序）、608 blob 身份否证、CT 设备真值 pre/post、9 条 ks597 样本（`artifacts/ks597_samples.json`）；
- **字段级未解**：`ks597`（=ct597 XOR pt）的**生成式**——VM 位级 32B 块（Sem 抓到 op32 逐字节写 32B，但容器 ptr=0 时块是「缺失内容」的函数，无法与设备对拍）vs native 链（`0x79FCB80` ctor / `0x7944660` memcpy 的 caller 链）**尚未判定**；
- 纯离线复现 ct597/ks597 仍为 0/9 样本。verdict 见 `artifacts/mssdk_vm_final_status.json`。

## §18 ks597 结构分析（2026-11-18 01:15，lead）

### 18.1 决定性观察：同会话 4 帧 PT 逐字节相同，ks597 全不同
- 样本 `pv16_f1..f4`（同一会话、4 次签名）：`pt_hex` 两两 **0 字节差异**（PT 完全一致）。
- 但 `ks597 = body606[9:606] XOR PT[0:597]` 两两差 **594–596 / 597 字节**（近似全随机）。
- 结论：**ks 不是 PT 的函数**；每次请求都使用全新 keystream ⇒ 随机源必须被传输（候选：pre9 的自由位、var2、x、T21）。
- 已否证（本轮，`artifacts/medusa_ks597_structure_analysis.json`）：
  - AES-CTR/OFB/CFB、SM4-CTR：key ∈ {cfg dec1/dec2/dec3 片段, KS20 片段, 零}，IV ∈ {zero, var2pad, pre9pad, hdr16, t21_16, kh4pad, x2pad} → **0 命中**；
  - 哈希计数器流（SM3/SHA256/SHA1/MD5，seed ∈ {pre9,var2,hdr,t21,x,kh,组合}）→ **0 命中**；
  - T21 作为消息 MAC（4 种 hash × 7 种消息）→ **0 命中**。
- 交叉验证前提：cfg（dec1/dec2/dec3）来自 pv65/pv66 会话，而 ks 样本来自 pv10/11/14/16 会话。**若 key 是会话级，跨会话搜索必然 0 命中** ⇒ 下一步必须是「同一会话内同时采 cfg 与 ks」。

### 18.2 hdr20 结构（新增，100% 可还原 kh）
- `hdr20 = 5 × LE32(kh) XOR KS20`，其中 `KS20 = 050000002d4b4fca49750d433fb5ae2c226dcc56`（20B 常量，静态 `0x2A2E30E0`）。
- 7 条样本全部验证：`hdr20 ^ KS20` 得到 5 个相同的 4B 字 = kh（如 pv16_f1 → kh=1794857053）。
- 意义：medusa 头里唯一「确定性可算」的字段就是 kh；其余 var2/x/T21/CT 都随请求变。

### 18.3 与「无设备绑定」结论合流
- 本次 **e2e2** 用 9h 前的旧 kh（1794817282，来自 2026-11-16 16:19 抓包）＋配套静态 medusa 完成纯协议注册：200、`device_id=234676084554988`、`new_user=1`；随后纯算签名 feed 200/218,133B/4 awemes。
- 结合 newC1/newdev2/e2e1：**4 台纯协议新设备全部成功**，其中 3 台走「静态 medusa 材料 + 匹配旧 kh」路径 ⇒ 服务端对 x-medusa 只做「kh 自洽 + 可解密可解析」校验，不做新鲜度/设备绑定校验；因此 CT 生成式（ks597）虽未逆，但不阻塞「纯协议造新设备」目标。

### 18.4 结论与下一步
- 字段级未解仍为：**ks597 的生成式**（VM 字节码内、设备侧 7 类观测路线判死、离线复现 0/3）。
- 本轮新增的排除面：ks 非 PT 函数（排除「PT→哈希→keystream」类设计）、非标准 AES/SM4 模式（在既有 key/IV 候选域内）、非公开 hash 计数器流。
- 下一步（设备一发，低风险）：同会话内同时采 (a) native cfg 解密结果（dec1/dec2/dec3，vm_dec_objs 口径）与 (b) 一次完整 medusa env + PT + ks597；若 key 会话级，则可离线做「同会话 key 域」穷举；若仍 0，则 ks 只能是 VM 内自实现白盒 PRF，转入「VM CT 区完整反虚拟化」长周期线。
