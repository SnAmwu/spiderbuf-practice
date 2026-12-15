# VM_HANDLER_CENSUS —— TVM handler 普查、thunk 池块表与活对象 code ptr 鉴定

> 任务：为离线 unicorn 仿真（`unicorn_tvm.py`）提供 **opcode → handler → site** 的可核对清单，
> 并把设备侧 h22 活对象里的 code ptr RVA 鉴回 VM 体系。
> 范围：**全离线**（只读 `artifacts/vm_re/MusicallyCore` + 既有 harvest 产物；零设备动作）。
> 姊妹产物（**本文件不改动**）：`VM_INTERPRETER_SPEC.md`（Agent-1 规格）、`VM_CTX_MAP.md`（ctx 专题）。
> 字段命名与 unicorn 侧对齐：**pc / opcode / handler / site**（另加 slot_offset/key/delta/row 辅助字段）。
> 证据档位：**[实测]**（文件字节/反汇编/数值恒等式）、**[推断]**（多证据支撑未闭环）、**[未知]**。
> 复现脚本：`scripts/tk_vm_handler_census.py`、`tk_vm_table_xcheck.py`、`tk_vm_h22_ident.py`；
> 结构化产物：`artifacts/vm_re/handler_census.json`、`handler_xcheck.json`、`h22_ident.json`。

---

## 0. 摘要

| # | 结论 | 档位 |
|---|---|---|
| 1 | 4 张派发表（A/main 0x189CBD8、A/sub 0x189CDD8、B/main 0x188ADF0、B/sub 0x188BFF0）**各 64/64 项**解码后全落 `__BD_TEXT` 且全落本核 handler 区；槽指针文件值、`槽−delta=表RVA`、`key` 三重恒等式**全部自洽** | **[实测]**（独立复现 Agent-1 §2.3） |
| 2 | 216 分发点：`slot=+0x740` 106 个、`+0x960` 104、`+0x748/+0x968/+0x970/+0x978/+0x980` 各 1、未定 1；`op_field` bits[5:0] 210 / bits[11:6] 6；尾形态 `br` 212 | **[实测]** |
| 3 | **127/216 个 site 的 row 独立复算 = 恰好 `−delta`**（A: −0x12C7E18 63 个；B: −0x76A2B0 64 个）⇒ 这些 site 的表地址 = 槽 − delta = 上表 4 张；其余 43 输入相关 + 46 未解（NEON 等）| **[实测]**（127）/ [未知]（89） |
| 4 | op→handler 反向索引：A/main 64 op→48 个不同 handler（其中 17 个 op 共享 RET 槽 0x25FFCDBC）、A/sub→47（18 op 共享 0x25FF7540）、B/main→48（17 op 共享 0x25E50008）、B/sub→47（14 op 共享 0x25E4A6E8） | **[实测]** |
| 5 | thunk 池（0x260D6748±0x4000）：848 个块；0x260D6748 起连续 `12B/20B/20B` 三个 `br` 尾跳 thunk（#1 `mov x2,x0; mov x0,x1; br x2`）；窗口内 `bl→` 432 处、`b→` 179 处、`__DATA` 指针 56 处 | **[实测]** |
| 6 | 84 张 0x3960xxx 表：1189 个采样项**原值即 `__BD_TEXT`**（非 key 编码）；980 条 9×u64 描述符同理 ⇒ 它们是**普通指针表**，不是 opcode 表（opcode 表必须 key 编码）| **[实测]** |
| 7 | **h22 活对象鉴定**：A/B 共 21 个唯一 code ptr RVA，其中 **15 个是"调用后继续点"（前一条 = bl/blr）、6 个是块入口**（含 0x260D6748）；**0x25FF6364 落在 A/sub op 0x02（META JMP）handler 体内 +0xDC，紧跟一条 `blr x8`** | **[实测]** |
| 8 | 对象 C（mcbase+0x189C4C8 4KB）：468 槽 = 文件值+mcbase、39 槽 = 文件原值、**5 槽运行期改写**（+0x358、+0x530..+0x548 四连组）；该 4KB **内含 A/main、A/sub 两张编码表**（对象内 +0x710/+0x910） | **[实测]** |
| 9 | 对象 B 的 `{u32,0x0a}` 对（+0x9a0/+0x9a4）是 h22 唯一一对；0x0a 常量与 rand3field/Argus 结构 `count=10` 一致，但 h22 四 token 的 r3f 尾**全为 01d01718**（count 恒 10）⇒ **不可判别**（判别实验见 §7.4） | **[推断]** |

---

## 1. 四张派发表逐项核账（[实测]）

脚本 `tk_vm_handler_census.py` 输出（`handler_census.json → tables[]`）：

| 表 | 槽（ctx 页） | 槽文件值 | ∇delta | 真实表 RVA | key | 解码 64 项落 BD | 落本核区 |
|---|---|---|---|---|---|---|---|
| A/main | `[x20+0x740]` @0x3968740 | 0x2B649F0 | −0x12C7E18 | **0x189CBD8** | 0x9A189 | 64/64 | 64/64（0x25FF3FA0–0x25FFCDBC） |
| A/sub | `[x20+0x748]` @0x3968748 | 0x2B64BF0 | −0x12C7E18 | **0x189CDD8** | 0x9A189 | 64/64 | 64/64（0x25FF3FDC–0x25FF7540） |
| B/main | `[x20+0x960]` @0x3960960 | 0x1FF50A0 | −0x76A2B0 | **0x188ADF0** | 0xDDFC4 | 64/64 | 64/64（0x25E4716C–0x25E50008） |
| B/sub | `[x20+0x968]` @0x3960968 | 0x1FF52A0 | −0x7692B0 | **0x188BFF0** | 0xDDFC4 | 64/64 | 64/64（0x25E471A8–0x25E50008） |

- 三项恒等式（本文独立计算，非引用）：`槽文件值 == 文件里该槽的 u64` ✅；`槽文件值 − delta == 表RVA` ✅；`表项 − key ∈ 本核 handler 区` 64/64 ✅。
- 表内共享槽（[实测]，对仿真的影响：这些 op 是"别名"）：
  - A/main：**17 个 op → 0x25FFCDBC**（VM 返回）；A/sub：18 op → 0x25FF7540；B/main：17 op → 0x25E50008；B/sub：14 op → 0x25E4A6E8。
  - 逐 op 明细见 `handler_census.json → op_to_site[]`（字段：table_rva / core / kind / opcode / handler / site / handler_shared_n_ops）。

---

## 2. 216 分发点普查（[实测]）

字段口径：`pc/site` = 分发尾首指令（`add xD, xBase, xIndex, lsl #3`）地址；`fetch_pc` = 同 site 最近的取指指令
（`ldr w?, [x?, #4]!`，opcode 由它取出的 32-bit 字给出）；`slot_offset` = 该 site 取表槽的实例偏移。

### 2.1 分布

| 维度 | 计数 |
|---|---|
| slot_offset | +0x740: 106 · +0x960: 104 · +0x748/+0x968/+0x970/+0x978/+0x980: 各 1 · 未定: 1 |
| op_field | bits[5:0]: 210 · bits[11:6]: 6 |
| tail_form | `br`: 212 · 无（窗口内未见 br）: 4 |
| core 归属 | A: 107 · B: 108 · 未定: 1 |
| fetch_pc 可定位 | 206/216 |

> 与 Agent-1 "105/104 个分发尾"的差异：本文按 **尾形态（add…lsl#3+ldr+sub+br）** 计数得 A 107 / B 108；
> 差集 = 次级/变体尾（`bits[11:6]` 且取 `+0x748`，及 4 处窗口内无 br 的变体）。两口径不矛盾，**以 §2.2 的表为准**。

### 2.2 row（表内行选择偏移）分析 —— 本轮最有价值的独立验证

做法：对每个 site，取尾部 `add` 之前 40 条指令作为 row 链，用一个只覆盖 ALU/位域/槽读取的迷你求值器
（`emulate()`，未知 load 用"逐样本不同"的符号值）在 4 组全寄存器样本下求值，看 `xBase` 是否输入无关：

| row_class | 数量 | 含义 |
|---|---|---|
| `const` | **127** | row 与任何寄存器输入无关 → 可静态定值 |
| `input-dependent` | 43 | row 由寄存器（含 VM 状态 x21/x19/x8 等）计算 |
| `unresolved(unsupported-insn)` | 46 | 链含 NEON/`ext`/`scvtf` 等未实现指令 |

**127 个 `const` site 的 `row − 槽文件值` 精确等于 −delta**：

| core | 个数 | row−slot | 等于 |
|---|---|---|---|
| A（slot +0x740） | 63 | 0xFFFFFFFF_FED381E8 | **−0x12C7E18** |
| B（slot +0x960） | 64 | 0xFFFFFFFF_FF895D50 | **−0x76A2B0** |

⇒ 这 127 个 site 的**表地址 = 槽 − delta = 0x189CBD8 / 0x188ADF0**，与 §1 完全一致（对 Agent-1 规格的独立数值复现）。
43 个 `input-dependent` site 的零输入求值多为 `0x1010104`（= 链内 OR 掩码自身）⇒ 其 row 需运行期寄存器值，**[未知]**；
46 个未解 site（NEON 等）同样 **[未知]**。**不得**把这两类 site 的表地址当作已定。

### 2.3 样例（可直接喂给 unicorn 的字段）

```
site=0x25FFC554 fetch_pc=0x25FFC4E4 core=A slot=+0x740 op_field=bits[5:0] tail=br key=0x9A189
tail5:  add x8, x8, x9, lsl #3 | ldr x8, [x8] | ldur x9, [x29, #-0x58] | sub x8, x8, x9 | br x8
row:    const, row−slot = −0x12C7E18 ⇒ handler = table_A_main[op] − 0x9A189
```

---

## 3. thunk 池块表（0x260D6748 ±0x4000，[实测]）

脚本：`tk_vm_handler_census.py` §5。锚点取窗口内最小"被 bl/b 目标或 `__DATA` 指针引用"的地址 = **0x260D2808**（已证真实边界；
AArch64 定长 4B ⇒ 其后每个 4B 对齐地址都是指令边界），逐条解码 + 非法字重同步。

| 指标 | 值 |
|---|---|
| 窗口 | [0x260D2748, 0x260DA748) |
| 块数（以 `ret/br/b/b.cond` 结尾切分） | **848** |
| 结尾分布 | `b` 195 · `ret` 192 · `b.ne` 122 · `b.eq` 69 · `b.gt` 55 · `b.lo` 52 · `br` 41 · 其余条件分支 |
| 外部引用 | `bl` → 窗口 432 处 · `b` → 窗口 179 处 · `__DATA` 内 u64 → 窗口 **56** 处 |

**0x260D6748 邻域块表（锚点本身，r327 a2 指向处）**：

| pc | 块长 | 指令数 | 结尾 | 首指令 |
|---|---|---|---|---|
| 0x260D673C | 12B | 3 | `ret` | `ldp x29, x30, [sp, #0x10]` |
| **0x260D6748** | **12B** | 3 | **`br x2`** | `mov x2, x0`（= r327 a2 片段前 3 条） |
| 0x260D6754 | 20B | 5 | `br x3` | `ldp x3, x8, [x0]` |
| 0x260D6768 | 20B | 5 | `br x2` | `ldr x2, [x0]` |
| 0x260D677C | 44B | 11 | `ret` | `stp x20, x19, [sp, #-0x20]!` |
| 0x260D67A8 | 36B | 9 | `ret` | 同上 |
| 0x260D67CC | 32B | 8 | `ret` | `stp x29, x30, [sp, #-0x10]!` |
| 0x260D67EC | 52B | 13 | `ret` | `sub sp, sp, #0x30` |

> 注：这些块**未被** `bl`/`b`/`__DATA` 指针直接引用（`ref_bl/ref_b/ref_ptr` 全空）⇒ 它们通过**寄存器/堆对象**间接到达
> （与 r327 的 x2、h22 对象的字段一致）。全表 848 行见 `handler_census.json → thunk_pool[]`（字段 pc/len_bytes/n_insn/end_kind/ref_bl/ref_b/ref_ptr）。

---

## 4. 静态表交叉验证（84 张 + 980 条描述符，[实测]）

| 对象 | 规模 | 原值落 `__BD_TEXT` | `(值−keyA/keyB)` 落 BD | 结论 |
|---|---|---|---|---|
| `__DATA` [0x3960000,0x3978000) 指针表 | 84 张 / 1189 采样项 | **1189/1189 (100%)** | 1093/1189（92%，非 64 形态） | **普通指针表**（值即地址），非 key 编码 → **不是 opcode 表** |
| 9×u64（步长 0x48）描述符族 | ≥980 条（[0x1880000,0x18c0000)） | 行内 ≥4 个 BD 指针 | 行内 6033 个字段 key 解码落 BD | 描述符/方法表族（含共享 helper 0x2606BF1C/0x2606C358/0x25FD245C） |

**判别力告警（重要负面）**：`(值 − 0x9A189) 落核区` 这一谓词**不具判别性** —— 在 `__DATA` 文件区内有
**1716 个 64-项窗口**满足它（因为核区 0x25FF0000-0x26010000 是 raw 值的天然落点，0x2608xxxx-0x260Axxxx 区
全是 handler+key 形态的 raw 指针）。⇒ **表身份只能由"槽指针 + delta 恒等式"锚定**，不能由值算术反推。
（抽样 400 个窗口起点，仅 50 个被文件内 u64 引用。）

**Core-B 槽家族扩展（[推断]）**：把槽家族全体按 delta 解码：

| 槽 RVA | 槽文件值 | 用 −0x76A2B0 | 用 −0x7692B0 | 备注 |
|---|---|---|---|---|
| 0x3960960 | 0x1FF50A0 | **0x188ADF0**（64/64 落 B 核） | 0x188BDF0（64/64） | B/main（spec 已定） |
| 0x3960968 | 0x1FF52A0 | 0x188AFF0（64/64） | **0x188BFF0**（64/64） | B/sub（spec 已定） |
| 0x3960970 | 0x1FF54A0 | 0x188B1F0（54/64） | **0x188C1F0**（**64/64**） | ← 新候选表（本文） |
| 0x3960978 | 0x1FF54E8 | 0x188B238（54/64） | 0x188C238（56/64） | 形态不达 64/64 ⇒ 疑非 64 项表 |
| 0x3960980 | 0x1FF4FA0 | **0x188ACF0**（**64/64**） | 0x188BCF0（45/64） | ← 新候选表（本文） |

且 §2 普查确认这三个槽**各有 1 个分发 site**（0x25E4A714→0x970、0x25E4AECC→0x978、0x25E4B920→0x980），
与"Core-B 家族不止 2 张 64 项表"一致（[推断]，建议在 unicorn 里当可选表处理）。

---

## 5. h22 活对象 code ptr 鉴定（coordinator 追加项）

数据：`artifacts/harvest_20261014_124303_h22/.tkd/tk_obj_34041_*_{11040,11056,13008,50376}.bin`
（格式 `[u64 addr][4096B]`；mcbase = **0x123100000**）。产物：`artifacts/vm_re/h22_ident.json`。

对象：**A** @0x16E032B20 / 0x16E032B30（同对象两视图，错位 0x10）、**B** @0x16E0332D0、**C** @0x12499C4C8（= mcbase+0x189C4C8）。

### 5.1 A/B 的 21 个唯一 code ptr RVA（[实测]）

`kind`：前一条指令是 `bl/blr` ⇒ **post_call_continuation（调用后继续点/LR）**；是 `ret/br/b` ⇒ **block_entry**。

| rva | kind | 块长 | 块尾 | 鉴定 |
|---|---|---|---|---|
| 0x2517F534 | post_call_continuation | 60B | `br x4` | 0x2517xxxx 区（与两核 handler 区无交集） |
| 0x2518C22C | post_call_continuation | 92B | `b.eq` | 同上 |
| 0x25FE4F58 | post_call_continuation | 32B | `ret` | **0x25FE4xxx 方法表族**（对象 C 内 0x25FE4F30/78 同族） |
| 0x25FE615C | block_entry | 24B | `b #0x25FE1CC8` | 同族 |
| **0x25FF6364** | post_call_continuation | 60B | `b #0x25FF62C0` | **A/sub op 0x02（META JMP）handler 0x25FF6288 体内 +0xDC**；紧跟 `blr x8` |
| 0x260463D0 | block_entry | 96B | `ret` | 0x26046xxx 区 |
| 0x26047440 | post_call_continuation | 48B | `b.eq` | 前一条 = `bl #0x25FE4F30`（≈对象 C 首项同址） |
| 0x2604CCCC | block_entry | 16B | `ret` | 小 thunk |
| 0x2607DA88 | post_call_continuation | 16B | `ret` | 0x2607Dxxx thunk 族 |
| 0x2607DB54 | block_entry | **12B** | **`br x2`** | 与 0x260D6748 同型"转发 shim" |
| 0x260CF040 | post_call_continuation | 52B | `ret` | 0x260CFxxx（SM3/加密核邻区） |
| 0x260CF3A4 | post_call_continuation | 104B | `br x8` | 同上；紧跟 `blr x8` |
| **0x260D6748** | **block_entry** | **12B** | **`br x2`** | **r327 a2 同一地址**（thunk 池锚点，§3） |
| 0x260D69F4 | post_call_continuation | 16B | `ret` | 0x260D6xxx thunk 族（vcall 壳邻区） |
| 0x260D6E9C | post_call_continuation | 8B | `ret` | 最小 thunk |
| 0x260D7994 | post_call_continuation | 4B | `b #0x260D7F7C` | 尾跳桩 |
| 0x260EE4A8 | block_entry | 44B | `b.ge` | 0x260EExxx 区 |
| 0x2610F53C | post_call_continuation | 28B | `b #0x2610F880` | 0x2610Fxxx 族（0x260D73xx 蹦床曾 `b #0x2610xxxx`） |
| 0x2610F758 | post_call_continuation | 20B | `b #0x2610F880` | 同族 |
| 0x26110AEC | post_call_continuation | 32B | `b #0x26110BE8` | 0x2611xxxx 族 |
| 0x26110B70 | post_call_continuation | 28B | `b.eq` | 同族 |

**结论（对仿真的语义修正，[实测]）**：
1. 活对象里的 code ptr **大多数不是"函数指针"而是"返回地址/续点"**（15/21 的前一条指令是调用）。
   仿真器/采集侧把它们当"回调目标"会误判；正确读法是 **"这些是签名线程最近/当前执行栈的 PC 快照"**。
2. **对象持有 0x25FF6364 这一点把活对象直接钉到 VM 执行上**：该地址在 **Core-A 副表 op 0x02（META JMP）handler 体内**，
   且是 `blr x8` 之后的第一条指令 ⇒ 采集时刻签名线程正处在 **META-JMP handler 的中途**（刚从一个间接调用的返回点）。
3. **0x260CF3A4 / 0x2607DA88 / 0x260D69F4 / 0x260D6E9C / 0x260D7994 / 0x2610Fxxx / 0x26110xxx** 同为续点，
   分属 0x260CFxxx（加密核邻区）、0x260D6xxx/0x260D7xxx（vcall/蹦床区）、0x2610xxxx-0x2611xxxx 族；
   **0x260D6748 与 0x2607DB54 是真正的"块入口 shim"**（12B，`br x2`）。
4. `0x260CF3A4`、`0x2607DB54`、`0x25FE4F58` 等**都不是 4 张派发表内的 handler 入口**（`as_handler=False`），
   属于 **native 侧 helper/thunk**，与 VM handler 体系是"调用关系"而非"表项关系"。

### 5.2 对象 C（mcbase+0x189C4C8 的 4KB）逐槽归因（[实测]）

| 归因 | 槽数 | 说明 |
|---|---|---|
| `rt == 文件值 + mcbase` | **468** | 未 rebase 的静态指针（rebased by dyld） |
| `rt == 文件值`（原样） | 39 | 非指针（0、小整数 0x10/0x28/0x30…） |
| **运行期改写**（两者都不等） | **5** | +0x358（文件 0 → rt 0x180DE4CB4）；**+0x530/+0x538/+0x540/+0x548**（文件均 0x12E9248 → rt 0x1820CDEFC/0x18157D570/0x18BF7A1D8/0x18BF73B18，四个堆指针连组） |

- **"raw 表成对/成族"的答案**：该对象（4KB）**不是**一张派发表，而是 `__DATA` 0x189C4C8 起的**混合区**：
  前段为**普通 code 指针簇**（4KB 内 415 个，首址 0x25FE4F30/0x25FE4F78…，与对象 A/B 字段 0x25FE4F58 相邻同族），
  **Core-A 的两张 key 编码表就落在对象内部**：A/main @对象内 **+0x710**（= RVA 0x189CBD8）、A/sub @**+0x910**（= RVA 0x189CDD8）。
  ⇒ "与 mcbase+0x189C4C8 内容同型"的观察正确，但同型的对象是**"指针簇 + 编码表"共处一区**，而非两张表互为副本。
- 另有 **5 个运行期改写槽**（其中 4 个连组替换了同一个静态常量 0x12E9248）⇒ 该区**不是纯只读镜像**；
  unicorn 若映射该页做校验，需为这 5 槽留写口。

### 5.3 对象 A/B 的跨轮变化（[实测]）

| 对象 | 跨轮变化 qword | 其中 code ptr |
|---|---|---|
| A @0x16E032B20 | **45** | **0**（全部变化项为堆指针/时间戳式值，如 +0x238 `0x118AAC000→0x118AFC000`） |
| A @0x16E032B30 | **45**（同一对象的错位视图） | 0 |
| B @0x16E0332D0 | **49** | 0 |

- 变化字段示例（B）：`+0x9B0: 0x1A119673 → 0x0D39F76B`（递减；量级 ~1e8–4e8）、
  `+0x9A0: 0xA9B5844C_0000000A → 0x6F9E9545_0000000A`（低 32 位变化、高 32 位恒 0x0A）、
  `+0xA18: 0x100000000 → 0x1917C0B58`（后者与 r327 的 x3=0x1917CC3C0 同在 0x1917Cxxxx 区）。
- ⇒ **code ptr 集合跨轮稳定**（这正是"活上下文对象"可被复用做指纹/句柄的原因），变化部分是与时间/堆相关的运行态。

### 5.4 `{u32, 0x0a}` 与 rand3field count 的关联判定（[推断]，未闭环）

- 对象 B 4KB 内 `hi==0x0a` 的 `{u32,u32}` 对**只有 1 个**：`+0x99C = {0x1, 0x0A}`；
  而 `+0x9A0` 处的 u64 `XXXXXXXX_0000000A` 是**同一常量 0x0A 在 64-bit 粒度上的另一处**（低 32 位为变化值）。
- 语义对照：`rand3field = 0x0d ‖ LE(rand#3) ‖ 01D01718`，其中"count=10"是 Argus 结构的计数字段（ARGUS 文档 §1/§5），
  0x0A(=10) 与该常量一致；`+0x9A0` 的低 32 位是与之一同变化的数值（每轮递减，疑计时/剩余量）。
- **但 h22 四个 token 的 r3f 尾全为 `01D01718`（count 恒 10）**，故**无法判别** 0x0A 是否就是 count 的存储位：
  需要**一轮 count≠10 的样本**（即 token 族 290B / arg_len 388–466 那些轮）再看该字段是否随之变 0x0B/0x0C。
- 判别实验（最小、纯读）：对同一轮同时取 `tk_obj_..._13008.bin`（+0x99C/+0x9A0）与该轮 token 的 `r3f` 计数，
  比较 `count(token) vs 0x0A/0x0B/0x0C` 及 `+0x9A0` 低 32 位的变化方向；若 count 变而 0x0A 不变 ⇒ 该 0x0A 是**类型标签**，
  count 在别处。**本报告不主张已证明**。

---

## 6. 与姊妹产物的一致性与边界

| 议题 | 本文（handler 普查） | 姊妹产物 | 关系 |
|---|---|---|---|
| 双核 + 4 表 + key/delta | §1 独立复现（三项恒等式） | `VM_INTERPRETER_SPEC.md` §2.3/§4.2 | **一致**（本文为独立计算） |
| 分发尾数量 | 108/108（含次级与变体） | 105/104 | 口径差异（见 §2.1 注） |
| Core-B 副表家族 | 5 槽（§4），新候选 0x188C1F0/0x188ACF0 | 2 槽 | 本文**扩展**（[推断]） |
| `0x3970000` 性质 | 本文撤回旧假设 | `VM_CTX_MAP.md` §12 | 一致（以姊妹为准） |
| 0x260D6748 语义 | thunk 池锚点 + 12B `br x2` shim；活对象中为**块入口** | spec §4.3 同 | 一致 |

**未解/不主张**：
1. 89/216 site 的 row 未静态定型（43 输入相关 + 46 未解）→ 其表地址未定（[未知]）。
2. 163 个 op（4×64 里的重复项之外）的**语义**未在本文展开（以 Agent-1 OPTABLE 为准，本文只给地址映射）。
3. `{u32,0x0a}` = count 的判定需 count≠10 的样本（§5.4）。
4. 对象 A/B 的 "0x1917Cxxxx 区" 归属（shared cache vs 运行期映射）仍未定（与 r327 x3 同区）。

---

## 7. 复现

```powershell
cd E:\PythonCodeObject1\ios_reverser_opus\projects\tiktok
..\..\.venv\Scripts\python.exe scripts\tk_vm_handler_census.py    # → artifacts/vm_re/handler_census.json
..\..\.venv\Scripts\python.exe scripts\tk_vm_table_xcheck.py      # → artifacts/vm_re/handler_xcheck.json
..\..\.venv\Scripts\python.exe scripts\tk_vm_h22_ident.py         # → artifacts/vm_re/h22_ident.json
```

- 依赖：项目 `.venv`（capstone 5.0.7、numpy 2.5.1）；**只读** `artifacts/vm_re/MusicallyCore` 与 harvest 产物；离线。
- `handler_census.json` 主要键：`tables[]`（4 表逐项 raw/handler/in_bd）、`op_to_site[]`（opcode→handler→site）、
  `sites[]`（216 site 全字段）、`thunk_pool[]`、`thunk_refs`、`table_family`、`negatives[]`。
- `h22_ident.json` 主要键：`ident[]`（21 RVA 的 kind/block/attribution）、`objectC`、`objectB_0x0a_pairs`、
  `0x…_changed_qwords`（A/B 跨轮变化）。
