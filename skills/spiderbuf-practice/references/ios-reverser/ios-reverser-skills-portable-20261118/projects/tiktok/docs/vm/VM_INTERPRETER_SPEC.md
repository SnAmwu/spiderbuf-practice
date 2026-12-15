# VM_INTERPRETER_SPEC — MusicallyCore TVM（X-Argus 生产 VM）解释器规格

> 任务：为「离线 unicorn 仿真 TVM 以直取 X-Argus 生成公式（M1-M4）」提供可用的解释器规格。
> 范围：**纯离线**（零设备动作）。所有结论标注来源：**[F]** = 本次 MusicallyCore 文件反汇编实测；
> **[E]** = 既有工程证据（带文件出处）；**[O]** = 开放/未定（不许外推）。
> 生成日期：2026-10-14。二进制基线：`artifacts/vm_re/MusicallyCore`
> （545,603,280 B，sha256 `5873601b…86a05`，与 `binary_analysis/MusicallyCore` 逐字节同）；
> 从 `artifacts/swiftMetalIO.app.tar` 成员 `swiftMetalIO.app/Frameworks/MusicallyCore.framework/MusicallyCore` 提取。

---

## 0. 结论摘要（先读这段）

| # | 问题 | 结论 | 证据 |
|---|---|---|---|
| 1 | 解释器引擎入口 | **0x25FF3D90**（单一大函数；本函数体 = 引擎初始化 + 全部 handler，主 handler 值域 0x25FF3FA0..0x25FFCDBC、副 handler 0x25FF3FDC..0x25FF7540 全在其内；函数尾 ≈ 0x25FFCDD8，其后为独立小函数族） | [F] 见 §2/§3 |
| 2 | 指令格式 | **32-bit 小端字**，PC 每拍 +4；`word[5:0]`=主 opcode → 主表；`word[11:6]`=二级 opcode（仅主 op==0x22 用）→ 副表；操作数 = 4×5bit 字段（bits[16:12]/[21:17]/[26:22]/[31:27]）+ 各 op 自置的散布立即数 | [F]+[E: `binary_analysis/ida_out/r258e_vmbytecode_report.md`、`scripts/tk_r258e_vmdis.py`] |
| 3 | 主派发表 | 槽指针存于 ctx `[0x3968740]`=0x2B649F0，**减常量 0x12C7E18** 得真实表 RVA **0x189CBD8**（64 项） | [F] 逐值验证 |
| 4 | handler 地址换算 | `handler_rva = 表槽 raw 值 − 0x9A189`；引擎入口把 `[x29−0x58]` 置为 0x9A189，派发即 `handler = 表槽运行时值 − [x29−0x58]` | [F]（入口 0x25FF3DB0/Dispatch 0x25FF3F00-0x25FF3F38）+[E: R258e] |
| 5 | 上下文页 | 引擎入口 `adrp x20, #0x3968000` → **x20 = mcbase+0x3968000**；`[x20+0x740]`=主表槽指针、`[x20+0x748]`=副表槽指针 | [F] 0x25FF3E98-0x25FF3E9C |
| 5b | 双核镜像（新） | 同一 VM 设计在二进制内有**两个编译副本**，算术逐值互证：**Core-A**（入口 0x25FF3D90 / ctx 页 0x3968000 / 表 0x189CBD8+0x189CDD8 / `[x29−0x58]`=0x9A189 / 入口 MBA delta −0x12C7E18 / 105 个分发尾）与 **Core-B**（入口 0x25E46F5C / ctx 页 0x3960000 / 表 0x188ADF0+0x188BFF0 / `[x29−0x58]`=0xDDFC4 / 主 delta −0x76A2B0、副 delta −0x7692B0 / 104 个分发尾 in 0x25E4xxxx）。签名链走 **Core-A**（r322/r327 现场 + R258e 迹） | [F] §2.3 逐值验证 |
| 6 | VM 寄存器堆/PC | 寄存器堆 = `x21[0..31]`（u64，32 项）位于 VM 帧 x13−0x118..；PC 单元 = `[x19]`（x13−0x120），指向当前字节码字 | [F] 0x25FF3E4C-0x25FF3E54 |
| 7 | 程序（字节码）来源 | **运行时生成**，位于堆缓冲（实例样本 0x1271xxxxx/0x1299xxxxx 区）；解释器入口 `x0` = 程序基址。静态文件中不存在字节码 | [E: R258e §1/§2] + [F] 0x25FF3E8C |
| 8 | a2=64B「arm64 指令缓冲」的真相 | 该 64B 指针（r327 数据集）落于**模块自身 RVA 0x260D6748**，即文件里的 arm64 shim 块（`mov x2,x0; mov x0,x1; br x2` 等），**不是 VM 程序、不是独立缓冲**；它只是 0x25FFD170（单例 getter）调用点上 x2 的即时常驻值 | [F] r327 记录 + 基址反推 + 文件字节逐字节一致 |
| 9 | 0x25FFD170 的真身 | **`__cxa_guard` 单例 getter**（返回 `&unk_396A430`，慢路径 `unk_260C6F34` 初始化）；r327 的 4 条记录 = 该 getter 两个调用点的寄存器快照，不是「VM 步进」的参数 | [F] 0x25FFD170-0x25FFD1C8 反汇编 + [E: `ida_out/r43_0x25ffd170.txt`] |
| 10 | 0x260D5C54 | 混淆形状 = CFF 平坦化（0x260D733C 计算跳转蹦床 ×2 站点）；语义 = **标准 SM3 压缩原语**（state@x0+8..+0x28 32B、blk64@x1、写回 32B） | [F] 序言/蹦床站点 + [E: R258d 离线重算 32/32 逐字一致] |
| 11 | 0x25FC68BC | AES-128 T 表加密核（输入 `rev` 大端、4 张 T 表 @0x489750C/790C/7D0C/810C、轮数 [x0+0x1E0]、round keys [x0+0xF0/F8]） | [F] 头/主循环 + [E: R210-R213] |
| 12 | 0x25FFC4DC | op **0x2c** handler 体（handler 头 0x25FFC444）：`mem8[R_base + imm16] = (u8)R_val` + 尾部取指派发；即 r322 实测「解释器通用 strb 写算子」＝ **M2 装填逐字节写点** | [F] 全 handler 反汇编 |
| 13 | 0x260D733C | `mov x5,x30; add x5,x5,x0; mov x30,x5; ret` = **跳转到 LR+x0** 的计算跳转蹦床（全文件多份） | [F] |
| 14 | 最少可仿真集合 | 见 §6：静态侧几乎全在文件（引擎+表+ctx 页初值+程序 blob s1/s2）；**缺口 = 逐请求输入数据、A/B/C 段程序、运行时被改写的页、native callee 的输入密钥态** | §6 |

---

## 1. 基线与地址约定

- 段表（[F]，`artifacts/vm_re/vm_dis.py segs`）：

| 段 | vmaddr | vmsize | fileoff | filesize | 备注 |
|---|---|---|---|---|---|
| `__TEXT` | 0x0 | 0x17BC000 | 0x0 | 0x17BC000 | vmaddr == fileoff |
| `__DATA` | 0x17BC000 | 0xCC94000 | 0x17BC000 | 0x2AB8000 | 可写；vmaddr == fileoff（映射区） |
| `__BD_TEXT` | 0xE450000 | 0x190B0000 | 0x4278000 | 0x190B0000 | 420MB 代码段；fileoff = vmaddr − 0xA1D8000 |
| `__LTC_DATA` | 0x27510000 | 0x2564000 | 0x1D338000 | 0x2564000 | prot=1 |
| `__LINKEDIT` | 0x29A74000 | 0xFBA000 | 0x1F89C000 | 0xFB7ED0 | |

- 本规格中的一切地址均为**模块内 RVA**（`__TEXT vmaddr = 0`，故运行期 VA = mcbase + RVA）。
- 文件内的内嵌指针是**未 rebase 的裸 vmaddr**（= RVA）[E: VM_PROGRESS「文件字节对 __DATA/__BD_TEXT 内嵌指针是未 rebase 的」]，这也是本规格可以直接用文件值做算术的原因。
- 复现：`artifacts/vm_re/vm_dis.py {segs|range|func|hex|words|find}`；清单在 `artifacts/vm_re/listings/`；表 JSON 在 `artifacts/vm_re/vm_tables.json`。

---

## 2. 解释器总览

### 2.1 架构与数据流（全部 [F]，除非另注）

```
调用方（如 0x260D1F18）
  x0 = 程序基址(字节码)      ──┐
  x1 = args 指针 (帧数据)      │
  x2 = 常量/上下文指针         │   bl 0x25FF3D90
  x3 = 次常量指针              │
  x4 = &{thunk, vm_stack_top, extra}
                              ▼
引擎入口 0x25FF3D90（单一大函数）
  ├ 帧: stp x28,x27,[sp,#-0x60]! … x29=sp+0x50; sub sp,sp,#0x90
  ├ [x29-0x58] = 0x9A189            ← handler 派发减常量
  ├ x5 = adr 0x25FF3D90             ← 自址地标（MBA 输入；四个不透明谓词数值折叠后全部不跳转=取主路径，见 §4.4）
  ├ 从栈上切 8 个 16B 槽 (x6,x7,x23,x24,x25,x26,x30,x11)
  ├ x12,x13 = [x4], [x4+8]; x4' = [x4+0x10]
  │    x13 = VM 栈顶（调用方提供）
  │    x19 = x13-0x120   ← PC 单元        x21 = x13-0x118  ← 寄存器堆(32×u64)
  │    [x13-0xF8] = x1(帧数据/待调用目标槽)  [x13-0xF0] = x2(参数0槽)
  │    {[x13-0xE8]=x3,[x13-0xE0]=x12(thunk)}  [x13-0x20] = x4'
  │    ★ 覆写：x2 ← x12(=thunk 0x260D6748 等)、x3 ← x13（0x25FF3E7C/0x25FF3E84）
  │      ⇒ 这两个寄存器因此成为回填后的哨兵值（§2.4C 的 cmp x2/x4 用它）
  ├ x20 = adrp 0x3968000            ← VM 上下文页
  ├ 首拍: op = (u32)*x0 & 0x3F
  │    table = ([x20+0x740] − 0x12C7E18);  handler = table[op] − [x29-0x58]; br handler
  └ handler 链：每个 handler 尾部自行取指并派发（无中心循环）
```

### 2.2 关键寄存器/内存约定（x86 类比：x19≈"PC 指针"，x21≈"VM regfile"，x20≈"VM 全局 ctx"，x29-0x58≈"handler 基偏移"）

| 部件 | 位置 | 说明 | 证据 |
|---|---|---|---|
| PC 单元 | `[x19]`，x19 = x13−0x120 | 存"当前字节码字地址"；取指派发常以 `ldr w10,[x9,#4]!`（先取后自增 4）或 `ldr w8,[x19]; …; str x19,x8` 形式 | [F] 0x25FF62C0-0x25FF62C8、0x25FFC4E0-0x25FFC4E8 |
| 寄存器堆 | `x21[0..31]` u64 | 32 项；槽 0 在入口被 `str xzr,[x21]` 清零（近似 xzr 槽） | [F] 0x25FF3E50-0x25FF3E54 |
| VM 上下文页 | `x20 = mcbase+0x3968000` | `+0x740`=主表槽指针（0x2B649F0→表 0x189CBD8）；`+0x748`=副表槽指针（0x2B64BF0→表 0x189CDD8）；`+0x768` = `__cxa_guard`（单例 getter 用） | [F] 见 `vm_ctx_map.json` |
| 派发减常量 | `[x29−0x58]` = 0x9A189 | 引擎入口设置一次；handler = 表槽值 − 该常量 | [F] 0x25FF3DB0-0x25FF3DB8 |
| MBA 状态 | `x22`, `x16` | 入口计算一次：`x22 = ((0x00A060400A021040 | ~landmark) & 0x00A061440A061440) + (landmark & 0x0000010400040400)`；`x16 = 0xFF5F9EBBF5D494AC`；派发位移 = `(x22|0x01010104) ^ x16` = 常数 `−0x12C7E18` | [F] 0x25FF3EDC-0x25FF3EF8（并已数值验证） |
| VM 栈 | x13 向下 | x13−0x118..x13−0x18 = 寄存器堆；x13−0x120 = PC 单元；更下方为 VM 栈/帧 | [F] 0x25FF3E4C-0x25FF3E58 |
| 不透明谓词地标 | `adr x5/x8, #0x25FF3D90` | 引擎与多数 handler 的 MBA 均以"自身入口地址"为输入；数值折叠后所有 `b.lo/b.hs` 分支恒定向 | [F] §4.4 |

### 2.3 双核镜像（Core-A / Core-B）——[F] 逐值验证

同一 VM 设计被**编译成两个独立的核**（互不共享代码），结构完全同构、常量各异；用同一套算术逐值互证：

| 项 | Core-A（签名链用） | Core-B |
|---|---|---|
| 引擎入口 | **0x25FF3D90**（`stp x28,x27,[sp,#-0x60]!` …） | **0x25E46F5C**（同序言） |
| ctx 页（adrp x20） | 0x3968000 | 0x3960000 |
| 主表槽 / 存放值 | `[0x3968740]`=0x2B649F0 | `[0x3960960]`=0x1FF50A0 |
| 副表槽 / 存放值 | `[0x3968748]`=0x2B64BF0 | `[0x3960968]`=0x1FF52A0 |
| `[x29−0x58]` 减常量 | **0x9A189**（0x25FF3DB0-DB8） | **0xDDFC4**（0x25E46F7C-F84） |
| 自址地标 x5 | 0x25FF3D90 | 0x25E46F5C |
| MBA 常量 x16/x6 | 0xFF5F9EBBF5D494AC | 0xFF5F9EBBF48E4814 |
| 入口 MBA delta | **−0x12C7E18** | **−0x76A2B0** |
| 主/副表真实 RVA | **0x189CBD8 / 0x189CDD8**（差 0x200） | **0x188ADF0 / 0x188BFF0**（副表 delta 另为 **−0x7692B0**，与主差 0x1000） |
| 表项编码 | handler_rva + 0x9A189 | handler_rva + 0xDDFC4（如 0x25F2D9F8−0xDDFC4=0x25E4FA34 ✓） |
| handler 值域 | 0x25FF3FA0..0x25FFCDBC | 主 0x25E4716C..0x25E50008、副 0x25E471A8..0x25E50008（`vm_tables.json` core_b 全量） |
| 分发尾计数（[E] 姊妹专题 `vm_dispatch_class.json`，216 尾普查） | 105（0x25FF4030..0x25FFCD7C，用 `[x20+0x740]`） | 104（0x25E471FC..0x25E4FFC8，用 `[x20+0x960]`）+ 4 个用 0x968/0x970/0x978/0x980 |

- 校验样例（Core-B 主表 0x188ADF0 前 5 项 → handler）：0x25F2D9F8→0x25E4FA34、0x25F2DFCC→0x25E50008、0x25F2A3F4→0x25E4C430、0x25F286AC→0x25E4A6E8、0x25F2B320→0x25E4D35C（全落 Core-B handler 区）；副表 0x188BFF0 64/64 项同样成立。
- 方法学意义：**"存放值 + 站点 MBA delta = 表 RVA"** 这一模型在两个核上独立成立 ⇒ 对 unicorn 仿真的最强结论：**两核的表链都可用文件值静态重建**（无需堆/运行期 ctx）。
- 姊妹专题曾推测"ctx 是堆对象、表存于堆"（`VM_OPCODE_HANDLERS.md` §4.2(a) / `VM_CTX_MAP.md` §12）；本条给出反证：两核入口都用 `adrp x20,#0x396xxxx/0x3968000` **模块页**，且槽值+BMA 常量能**精确落地到 64 项表**。R231 的 x0=0x282e4db20 应为另一层对象（调用者自己的上下文），不是 dispatch ctx。

### 2.4 派发机制（opcode fetch / dispatch / handler 形态）


**A. 链式派发（主流）**（[F]，代表站点 0x25FF62C0…0x25FF6340；wloop 0x25FFC4DC 尾同构）：

```
ldr  x8, [x19]              ; x8 = 当前字地址
ldr  w8, [x8]               ; 取指令字（部分 handler 用 ldr w10,[x9,#4]! 取下一字）
and  x8, x8, #0x3f          ; 主 opcode = bits[5:0]
ldr  x9, [x20, #0x740]      ; 主表槽指针（0x2B649F0）
<MBA 化简 → 减 0x12C7E18>     ; x9 = 真实表 0x189CBD8
add  x8, x9, x8, lsl #3
ldr  x8, [x8]               ; 表槽值 = handler_rva + 0x9A189
ldur x9, [x29, #-0x58]      ; 0x9A189
sub  x8, x8, x9             ; → handler RVA
br   x8
```

**B. 二级（扩展）派发**（主 op == 0x22 即 META，handler 0x25FF3FA0，[F]）：
读**当前字本身**（不前进）→ `ubfx x8, w27, #6, #6`（bits[11:6]）→ 副表槽 `[x20+0x748]`（同 MBA −0x12C7E18 → 0x189CDD8）→ `handler = 槽值 − [x29−0x58]` → `br`。二级 handler 自行完成运算并执行尾部取指（每拍仍 +4）。

**C. 动态跳转/VM-CALL（meta sub-op 16 = handler 0x25FF61F8 体 @0x25FF62AC，[F]）**：
`x8 = regfile[字段]`；与哨兵比较：`cmp x2,x8` 命中 → 0x25FF6344 分支；`cmp x4,x8` 命中 → 0x25FFCDBC（VM 返回）。否则 `str x8,[x19]` 把 PC 设为该寄存器值并继续取指派发（间接跳转）。
0x25FF6344 分支逐指令（原文照录，不做超范围推断）：
```
0x25ff6344: ldr  x8, [x17]              ; x17 在入口 = 帧内槽指针 [x13-0xF8]（0x25FF3E60/E64 设定=入口 x1）
0x25ff6348: stp  x6, x0, [x29, #-0xa8]  ; 保存 x0..x7/x30（VM 寄存器暂存到栈）
0x25ff634c: ldur x9, [x29, #-0x90]      ; [x29-0x90] = x13-0xF0（入口 0x25FF3E78 设定）
0x25ff6350: ldr  x0, [x9]               ; x0 = [x13-0xF0]（入口 x2 的初值/程序可改写）
0x25ff6354: stp  x30, x7, [x29, #-0xb8]
0x25ff6358: stp  x2, x1, [x29, #-0xc8]
0x25ff635c: stp  x4, x3, [x29, #-0xd8]
0x25ff6360: blr  x8                     ; 调用 [x13-0xF8]
0x25ff6364: …lp/恢复 x0..x7/x30…
```
- [F] 佐证：x17 在引擎内有专用恢复点 `ldur x17,[x29,#-0x98]`（0x25FF46C8、0x25FF8038），而 [x29-0x98] 在入口 0x25FF3F34 被写成 x13-0xF8 ⇒ [x13-0xF8]（=入口 x1 初值）是"待调用目标"帧槽，x17=其指针；[x13-0xF0]（=入口 x2 初值）是"调用参数0"帧槽。
- [F] 0x25FF46C0-0x25FF46C4 另有 `eor x17,x16,x17; str x17,[x21,x15]`（把该槽指针白化后放入寄存器堆）⇒ **帧槽指针被暴露给 VM 程序**（程序可用 STR64 op 改写"待调用目标/参数"）。
- [E R258e] 设备迹上 VM CALL 首位目标 = 0x260D7310（"vcall 壳"，812 次）⇒ 实际运行时该帧槽被写入的是这一类 native 壳地址。
- **[O]**：x17 在 0x25FF61F8 体进入前是否保证已被某 handler 恢复，需执行迹核验；本规格只记录"机制存在 + 证据链"，不承诺无迹的可达性证明。

**D. handler 形态**（[F]）：handler 无独立 prologue（全部是同函数内的块，经 `br x8` 进入），每块：
①（可选）自身 MBA 不透明谓词；② 用 `ubfx/lsr/bfxil` 自 `w27/w9` 抽字段（每 op 自有散布公式）；③ 实施语义（读/写 x21 寄存器堆、或直接访存）；④ 尾部取指+派发（形如 A）。

---

## 3. 五个指定 RVA 的逐函数规格（全部 [F] 本次反汇编）

清单文件：`artifacts/vm_re/listings/`。以下"入口序言"均给出文件首批指令。

### 3.1 0x260D5C54 —— ARX 入口（混淆形状）/ SM3 压缩原语（语义）

- 函数范围：**0x260D5C54 – 0x260D6048**（尾声 `ldp x26,x25,[sp],#0x50` 位于 0x260D6048）；帧 = 0x50+0x320。
- 入口序言：
  ```
  0x260d5c54: stp x26,x25,[sp,#-0x50]!   ; 大栈帧
  0x260d5c58: stp x24,x23,[sp,#0x10]
  0x260d5c5c: stp x22,x21,[sp,#0x20]
  0x260d5c60: stp x20,x19,[sp,#0x30]
  0x260d5c64: stp x29,x30,[sp,#0x40]
  0x260d5c68: add x29, sp, #0x40
  0x260d5c6c: sub sp, sp, #0x320
  0x260d5c70: mov x20, x1        ; ← x20 = 参数2（块指针/密钥指针）
  0x260d5c74: mov x19, x0        ; ← x19 = 参数1（state 对象）
  ```
- **控制流骨架 = CFF 平坦化**：函数内仅 2 个蹦床调用点（0x260D5C8C、0x260D6350），形状：
  ```
  0x260d5c8c: adr x9, #0x260d733c      ; 蹦床地址
  0x260d5c94: mov x13, x30             ; 保存 LR 到 x13（跨块存活）
  0x260d5c98: mov w0, #0x14            ; delta
  0x260d5c9c: blr x9                   ; → PC = (0x260D5CA0) + 0x14 = 0x260D5CB4
  0x260d5cb4: mov x30, x13             ; 蹦床返回后恢复 LR
  0x260d5cb8: sub sp, sp, #0x10
  0x260d5cbc: stp x8, x30, [sp]        ; 把 {x8, LR} 压栈（栈上返回链）
  0x260d5cc0: adr x8, #0x260d5cd0
  0x260d5cc4: mov x30, x8
  0x260d5cc8: ret                      ; "ret" 到算出的后继块
  ```
  块间的"垃圾"指令（0x260D5CA0-0x260D5CB0 的 sub sp/mul 等）只在 delta 指向它们时执行，是干扰项；实际 delta 均落在块首。
- 语义（[E]，并入本规格）：`out = SM3_compress(V, blk64)`——V = state 对象 +8..+0x28（LE u32 标准 SM3 IV 数值）、blk64 = x1 处 64B 原始块（BE 字加载、无填充、无长度）、出 = 标准 64 轮 + Davies-Meyer CF 写回 +8（LE u32）。**R258d 全离线 Python 重算与设备输出 32/32 逐字节一致**（旋转 T 表预建于 0x260D5D40，256B 常量区 0x260D5E60）。
- 与既有命名对照：`ARGUS_LIVE_CAPTURE_20261013.md` §5「f(x19=state_ptr, x20=key_ptr)（帧 0x320+0x50），输出=写回 x19[+8..+0x20] 的 32B 反馈态」与上述完全同构；`VM_PROGRESS.md` R258d 给出"标准 SM3"判定。两者并入：**该函数 = TVM 化（CFF/trampoline）的标准 SM3 压缩原语**。
- 同区兄弟：0x260D5A84 另有独立函数（自身序言 + CFF；尾部同用 0x260D733C）；0x260D6748 起是 arm64 shim 块（见 §5.3）；0x260D6ABC/0x260D6AE0 等为一族 20B 级小函数（`ldr x8,[x0]; blr x8; str x0,[x19,#8]` 模式），其中之一（返回地址 0x260D6AD0）是 0x25FFD170 的间接调用点 B。

### 3.2 0x260D733C —— 计算跳转蹦床（+ 0x260D7350 常量桩）

```
0x260d733c: mov x5, x30
0x260d7340: add x5, x5, x0        ; x5 = LR + x0
0x260d7344: mov x30, x5
0x260d7348: ret                   ; → 跳转到 (blr 下一条) + x0
0x260d734c: ret
0x260d7350: adrp x8, #0x18b2000   ; 48B 常量初始化桩：
0x260d7354: add  x8, x8, #0xe28   ;   源 0x18B2E28（文件内容：u64 0x18B2E58 指针 + 零）
0x260d7358: ldp  q0, q1, [x8]     ;   目的 = x0
0x260d735c: stp  q0, q1, [x0]
0x260d7360: ldr  q0, [x8, #0x20]
0x260d7364: str  q0, [x0, #0x20]
0x260d7368: ret
```
- 用途：把 `blr` 变成"相对计算跳转"（等价 `pc += x0`）；调用方约定先 `mov x13,x30` 保存真 LR、`blr x9` 后于落点 `mov x30,x13` 恢复。[E: R258d「goto LR+4+x0 蹦床（全文件 87 份）」；本函数 = 该族的代表者，且被 0x260D5C54 使用]。
- 0x260D7350 桩的具体值可作"state 初值/常量表"用途（[O]：其语义归属未定；本规格只记录搬运点）。

### 3.3 0x25FFD170 —— `__cxa_guard` 单例 getter（原"prod_fn"命名修正）

```
0x25ffd170: stp x20,x19,[sp,#-0x20]!
0x25ffd174: stp x29,x30,[sp,#0x10]
0x25ffd178: add x29, sp, #0x10
0x25ffd17c: adrp x8, #0x3968000+0x768   ; guard 字节 0x3968768
0x25ffd184: ldar w8, [x8]
0x25ffd188: tbz  w8, #0, 0x25FFD1A0
0x25ffd18c: adrp x0, #0x396A430          ; 单例对象
0x25ffd194: ldp  x29,x30,[sp,#0x10]      ; 快路径返回 &unk_396A430
0x25ffd198: ldp  x20,x19,[sp],#0x20
0x25ffd19c: ret
0x25ffd1a0: adrp x0,#0x3968768; bl __cxa_guard_acquire
0x25ffd1ac: cbz  w0, 0x25FFD18C
0x25ffd1b0: adrp x0,#0x396A430; bl 0x260C6F34   ; 初始化器
0x25ffd1bc: adrp x0,#0x3968768; bl __cxa_guard_release
0x25ffd1c8: b    0x25FFD18C
```
- **结论**：无参数 getter；「每签被调 4 次」「a1=768B VM 上下文」等系 r327 钩子（`Interceptor.attach(0x25FFD170)`，读 x0..x3 所指内存）产生的**调用点寄存器快照**，不是本函数参数。
- r327 再解释（[F] 由 hook addr 反推模块基址 + [RVA 换算]）：
  - run `r327_single_20261013_232738`：hook addr 0x149515170 → mcbase=0x123518000。
  - **调用点 A**：返回地址 RVA **0x26097B98**（直接 `bl` 于 0x26097B94；sig-core 代码区）。快照：x0→64B 记录 `c844…`（实例常量描述符）、x1→**768B 请求上下文对象**（含内联串 `feed/`@+0x10A、`/aweme/v1/feed`@+0x110；逐签变化 54-107B）、x2=NULL、x3=0x1917cc3c0（**非模块内**，三进程相同 → 共享缓存常量指针，指向 arm64 函数序言）。
  - **调用点 B**：返回地址 RVA **0x260D6AD0**（间接 `blr x8` 于 0x260D6ACC，x8=[x0]）。快照：x0→64B 记录 `{fn=mcbase+0x25FFD170, 1, heap_ptr, fn2=mcbase+0x26063BF4, heap_ptr, 0x20}`（"调用计划"记录，首字段恰为本 getter 地址 → 通用"从记录调用函数指针"的小函数）、x1→768B 堆缓冲（逐签状态）、x2=mcbase+**0x260D6748**（模块 arm64 shim 块，见 §5.3）、x3→64B 堆记录（实例常量）。
- 工程含义：这条捕获的**有用物 = 768B 请求上下文对象与调用计划记录**（逐签状态载体），可作 VM 仿真的输入侧材料；但**不能**把 r327 当"VM 步进函数参数"使用（命名修正见 §0/#9）。

### 3.4 0x25FC68BC —— AES-128 T 表加密核（rev_core）

- 入口即序言（自包含函数）：
  ```
  0x25fc68bc: stp x26,x25,[sp,#-0x40]!
  0x25fc68c0: stp x24,x23,[sp,#0x10]
  0x25fc68c4: stp x22,x21,[sp,#0x20]
  0x25fc68c8: stp x20,x19,[sp,#0x30]
  0x25fc68cc: ldp w8, w9, [x1]        ; 输入 = x1 处（16B block）
  0x25fc68d0: rev w8, w8              ; ★ 字节反转（BE→LE），"rev 循环"即此
  0x25fc68d4: rev w9, w9
  0x25fc68d8: ldp w10, w11, [x1,#8]
  0x25fc68dc: rev w10, w10
  0x25fc68e0: rev w11, w11
  0x25fc68e4: ldp w12, w13, [x0,#0xF0]  ; round keys（x0 = 密钥调度对象）
  0x25fc68e8: eor w16, w12, w8          ; AddRoundKey
  0x25fc68ec: eor w17, w13, w9
  0x25fc68f0: ldp w8, w9, [x0,#0xF8]
  0x25fc68f4: eor w3,  w8, w10
  0x25fc68f8: eor w1,  w9, w11
  0x25fc68fc: ldr w8, [x0,#0x1E0]       ; 轮数（=10 → w9 = 轮数>>1 − 1 = 4）
  0x25fc6900: adrp x10,#0x4897000; add x10,x10,#0x50C   ; T0 表
  0x25fc6914: add  x11, x11, #0x90C                      ; T1 表
  0x25fc6920: add  x13, x13, #0xD0C                      ; T2 表
  0x25fc6928: adrp x14,#0x4898000; add x14,x14,#0x10C    ; T3 表
  0x25fc6930: lsr w8, w16, #0x18; ldr w8, [x10, w8, uxtw #2]   ; T0[b0]
  0x25fc6938: ubfx w4, w1, #0x10, #8; ldr w4, [x11, w4, uxtw #2]; eor w8, w4, w8
  0x25fc6944: ubfx w4, w3, #0x8, #8;  ldr w4, [x13, w4, uxtw #2]; eor w8, w8, w4
  0x25fc6950: and  w4, w17, #0xff;    ldr w4, [x14, w4, uxtw #2]; eor w8, w8, w4
  …（5 组双轮 = 9 主轮 + 末轮 S 盒/ShiftRows；big-endian 输出）
  ```
- 偏移关系：**x0 = 密钥/调度对象**（+0xF0/+0xF8 = 首轮 key；+0x1E0 = 轮数）；x1 = 16B 输入 block；T 表 = 模块静态（`__DATA` 0x489750C 起，4×1KB）；末轮在 0x25FC6BCC 附近收尾（[E: `ida_out/r43_0x25fc6bcc.txt`]）。
- 归属：[E R210-R213]「AES-128 T 表加密变体」；本规格确认其为**自包含函数**（对照：先前推断的 0x25FC5E30 是邻近的链表析构族，非本函数）。
- 与 X-Argus：该核即「密算核」候选（r301 采样的 state48B/key96B/out48B 现场对应同一族）；`ARGUS_LIVE_CAPTURE` §二「CCCrypt/CCCryptorUpdate 零命中」与其"自研实现"定位一致。

### 3.5 0x25FFC4DC —— op 0x2c（STRB 写算子）handler

- **不是函数入口**：handler 头在 **0x25FFC444**（含 MBA 守卫），体/写点 0x25FFC4DC。属于引擎大函数（0x25FF3D90 域内）。
- 反汇编（关键段）：
  ```
  0x25ffc444: adr x8, #0x25ff3d90           ; 自址地标（MBA 输入）
  … 不透明谓词 x8 折叠（恒不跳转，数值见 §4.4）…
  0x25ffc484: ldr x9, [x19]; ldr w9, [x9]   ; w9 = 当前指令字
  0x25ffc48c: lsr w10, w9, #0xb             ; bit11（imm 位散布用）
  0x25ffc490: lsr x11, x9, #0x1b
  0x25ffc494: and x11, x11, #0x10
  0x25ffc498: bfxil x11, x9, #0x16, #4      ; ★ regA(base) = ((w>>27)&0x10)|((w>>22)&0xF)
  0x25ffc49c: str w11, [x1]
  0x25ffc4a0: lsr x12, x9, #0x11
  0x25ffc4a4: and x12, x12, #0x10
  0x25ffc4a8: bfxil x12, x9, #0xc, #4       ; ★ regB(val) = ((w>>17)&0x10)|((w>>12)&0xF)
  0x25ffc4ac: str w12, [x24]
  0x25ffc4b0: ubfx x13, x9, #0x15, #0xb
  0x25ffc4b4: and  w13, w13, #0x3e0
  0x25ffc4b8: mov  w14, #0x7c1f
  0x25ffc4bc: and  w9, w14, w9, lsr #6
  0x25ffc4c0: orr  w9, w13, w9
  0x25ffc4c4: bfi  w9, w10, #0xf, #1        ; ★ imm16 = ((w>>21)&0x3E0)|((w>>6)&0x7C1F)|(((w>>11)&1)<<15)
  0x25ffc4c8: strh w9, [x7]
  0x25ffc4cc: ldr  x10, [x21, x11, lsl #3]  ; 基址 = regfile[regA]
  0x25ffc4d0: sxth x9, w9                   ; imm 符号扩展
  0x25ffc4d4: lsl  x11, x12, #3
  0x25ffc4d8: ldr  w11, [x21, x11]          ; 字节值 = regfile[regB] 低 32
  0x25ffc4dc: strb w11, [x10, x9]           ; ★ mem8[base+imm] = (u8)val
  0x25ffc4e0: ldr x9, [x19]; ldr w10, [x9,#4]!; str x9,[x19]   ; 取下一字(PC+=4)
  0x25ffc4ec: and x9, x10, #0x3f            ; 主 opcode
  0x25ffc4f0: ldr x10, [x20, #0x740]        ; 主表槽
  … MBA… 0x25ffc558 ldr x8,[x8]; ldur x9,[x29,#-0x58]; sub x8,x8,x9; br x8
  ```
- 对应 r322 实测 `(x9=下标, x10=基址, w11=字节)` 三元组（写目标 x10 = 签名线程栈 sp+0x320）——本 handler 即该写序列的**唯一指令级写点**。
- 工程含义：**M2「pieces 装填」的逐字节写就发生在这里**；S1 程序（s1_prog blob）中 op 0x2c 出现 6 次（§5.2），与"装填链"吻合。

---

## 4. ISA 规格

### 4.1 指令字（32-bit LE，PC+4）

```
31    27 26    22 21    17 16    12 11     6 5      0
+--------+--------+--------+--------+--------+--------+
|  F1    |  F2    |  F3    |  F4    |  SUB   |  OP    |
+--------+--------+--------+--------+--------+--------+
  5bit     5bit     5bit     5bit     6bit     6bit
```
- F1 = bits[31:27]（`lsr wN,wN,#0x1b`）、F2 = bits[26:22]（`ubfx #0x16,#5`）、F3 = bits[21:17]（`ubfx #0x11,#5`）、F4 = bits[16:12]（`ubfx #0xc,#5`）[F：引擎/handler 全体一致]。
- **字段角色随 op 而异**；立即数是"位散布"的（NEON 表族 0x48B7160 参与拼装），已验证公式（[E R15/R16 设备活值锚定]）+ 本规格新增 op 0x2c 公式（见 §3.5）：
  - `imm_36` LDR64、`imm_23` ADDI、`imm_02` LDR32S、`imm_2a` LDRB、`imm_39` STR64、`imm_04` STR32、`imm_17` ORI、`imm_20` ALUS —— 在 `scripts/tk_r258e_vmdis.py`（本规格复核过其位掩码）。
- 寄存器索引 0..31 → `x21 + idx*8`；索引 0 = 恒零槽（入口清零 + 多个 op 的字段在 idx0 时等效 xzr）。

### 4.2 两张派发表（文件值，64 项）

| 表 | 槽指针存放 | 槽指针文件值 | 站点 MBA offset | 真实表 RVA | 触发 |
|---|---|---|---|---|---|
| Core-A 主表 | `[x20+0x740]`=0x3968740 | 0x2B649F0 | −0x12C7E18 | **0x189CBD8** | `word[5:0]` |
| Core-A 副表 | `[x20+0x748]`=0x3968748 | 0x2B64BF0 | −0x12C7E18 | **0x189CDD8** | 仅主 op==0x22 时 `word[11:6]` |
| Core-B 主表 | `[x20+0x960]`=0x3960960 | 0x1FF50A0 | −0x76A2B0 | **0x188ADF0** | 同上 |
| Core-B 副表 | `[x20+0x968]`=0x3960968 | 0x1FF52A0 | −0x7692B0 | **0x188BFF0** | 同上 |

- 全表（raw 槽值 / handler RVA）见 `artifacts/vm_re/vm_tables.json`（Core-A）；Core-B 槽/表复核：`vm_dis.py words 0x1FF50A0 64`、`0x1FF52A0 64` + §2.3 算术（两表 64/64 项落地）。
- Core-A 主表 handler 全部落于 0x2608E129…0x26096F45（−0x9A189 后 = 0x25FF…）；副表 handler = 0x25FF4xxx…0x25FF7xxx 区（含 0x25FF61F8 动态跳转体、0x25FF3FDC 移位体等）。
- 共享槽：主表多 op（0/3/6/7/8/14/30/36/39/43/46/47/49/50/56/62/63）→ **0x25FFCDBC = VM 返回**（尾声 `sub sp,x29,#0x50; ldp x29,x30,[sp,#0x50]; …; ret`）。Core-B 对应返回槽 = 0x25E50008。
- [E 对照] `ida_out/r258_workers_decomp.txt` 给出 Core-A 表的等价读法（"表2/表1"），本规格的文件算术与之逐项一致（例：0x2608E129 − 0x9A189 = 0x25FF3FA0 = op 0x22 handler ✓）。

### 4.3 已解 opcode（来源：`scripts/tk_r258e_vmdis.py` OPTABLE/SUBOPS，证据等级随条目）

- 主 op：`0x00 RET`（共享槽）、`0x02 LDR32S`（Rd=sext32 mem32[Ra+imm]）、`0x04 STR32`、`0x23 ADDI`、`0x17 ORI`、`0x2a LDRB`、`0x36 LDR64`、`0x39 STR64`、`0x22 META`（二级派发）、`0x2c STRB+imm16`（本规格新解，§3.5）；其余 0x01/0x05/0x0f/0x14/0x16/0x1c/0x20/0x21/0x25/0x29/0x35/0x37 = "部分解"（ALU/比较/掩码族，字段角色未全定）。
- META 子 op（bits[11:6] → 副表）：`0x02 JMP`（PC←reg）、`0x10 LINKJ`（reg←PC+4; PC←reg；VM CALL/JMP）、`0x13 FENCE(dmb ish)`、`0x0d ADD`、`0x11 OR`、`0x12 SHL32`、`0x17 CMPLT`、`0x1c XOR`、`0x1d AND`、`0x20 SHIFT 变体`、`0x26 SHL`、`0x2f ASR32`、`0x30 SHL(掩码移位)`、`0x32 NOR`、`0x3e ADD32`。
- 小结：S1/S2 程序用到的 op 集合很小（§5.2 直方图）——**unicorn 路径可先只实现 ~17 个主 op + 10 个 meta 子 op**。

### 4.4 不透明谓词（全部数值折叠，[F]）

模式：`adr xN,#0x25FF3D90; (w+1)&~w; mvn; &maskA; +constB; cmp 0; b.lo`。四站点实测折叠值均**不跳转**（取主路径）：

| 站点 | maskA | constB | cmp | 折叠值 | 方向 |
|---|---|---|---|---|---|
| 引擎入口 0x25FF3DF4 | 0x20500410 | 0x0220E28D23D0 | 0xE7D90B | 0x22102DD27E0 | ≥ → 主路径（0x25FF3DFC） |
| wloop 0x25FFC47C | 0x02026210 | 0x08306E019F68 | 0x0E4C9FB9 | 0x83070040178 | ≥ → 体（0x25FFC484） |
| META 0x25FF4080 | 0x40853002 | 0x0040040_0B07F07E8 | 0x43482746 | 0x400400F10437EA | ≥ → 体（0x25FF4088） |
| 循环 0x25FF6234 | 0x02071410 | 0x02084002B1BB794D | 0x0FEBACD1 | 0x2084002B3C28D5D | ≥ → 体（0x25FF623C） |

- 备用入口 **0x25FF3F3C**（谓词若被翻向才是活路径）：会把**程序首字 in-place XOR 0x0CBF4861** 并把 `[x29−0x58]` 改成 `0x9A189 ^ 0x79BE4731` 后跳回主路径——即"加密程序/换密钥表"变体入口。**该路径当前为死代码**（谓词恒不取），但记录在案：它说明程序字流**可以**被逐字 XOR 编码（仿真器若遇到首字非合法 op 的 blob，可尝试此掩码）。[F]

---

## 5. VM 程序（字节码）来源

### 5.1 来源 = 运行时（x0 传入的缓冲）

- 入口契约：`x0 = 程序基址`；`0x25FF3E8C: str x0,[x19]`（PC 单元 ← 程序基址）；`ldr w10,[x0]; and x10,#0x3f` 取首拍。[F]+[E R258e §2.1]
- 程序不在静态文件里（R258e 全文件 256 字滑窗扫描：真字节码特征零命中；s1_prog 任意 24B 子串在 545MB 文件内零命中）。[E]
- 已验证的调用样本（[F] 0x260D1F18）：
  ```
  x0 = 0x48B14B0                    ; __DATA(rw-) 内的字流缓冲（"程序"）
  x1 = sp+8  = {arg0, 0x260D6748, sp+0x5E0, 0}     ; 帧数据
  x2 = 0x18B2C80                    ; 常量指针（u64 数组，+8 项起为一族指针/散列值）
  x3 = 0x18B2CC0                    ; 次常量指针（0x265E6788 族 = 模块 CODE rva 串）
  x4 = sp+0x10 = {0x260D6748, sp+0x5E0, 0}          ; {thunk, vm_stack_top, extra}
  bl 0x25FF3D90
  ```
- **注意 [F]**：0x48B14B0 位于 `__DATA` 的**零填充区**（越过 filesize=0x2AB8000；见 docs/vm/UNICORN_TVM.md §4 更正），
  文件在该 RVA **无字节**——此前"文件内容是合法 arm64"的读法是跨段误读（已修 `vm_dis.va2off`）。⇒ 该缓冲的运行期内容由 app 写入，
  "程序在运行期生成/写入"的结论不变且更强。仿真时**不得把文件偏移处的字节当该 RVA 的程序**，需运行时 dump 或复原写入者。

### 5.2 已持有的程序 blob（可仿真的起点）

| 文件 | 设备 VA | 大小 | 内容 | 证据 |
|---|---|---|---|---|
| `binary_analysis/s1_prog_0x12714b1d0.bin` | 0x12714B1D0 | 464B/116 字 | **S1/G 生产热环程序**（E 段） | 设备直读；r70 迹 10819/10819 逐字一致；boot 稳定 |
| `binary_analysis/s2_prog_0x127148cf4.bin` | 0x127148CF4 | 116B/29 字 | S2 环邻域（D 段） | 同上 |

- s1_prog op 直方图（[F] 本规格统计）：`02×6 05×2 0f×6 14×1 1c×1 20×11 22×45 23×4 25×1 29×1 2a×14 2c×6 35×1 36×11 37×4 00×1 01×1`；其中 META 子 op：`0d×8 10×1 11×6 12×3 17×4 1c×8 20×3 32×4 3e×7 02×1`。
- s1_prog 语义片段（[E] `tk_r258e_vmdis.py` 反汇编）：开头 `LINKJ R25,R31`（VM 调用/跳转）、随后自 `R29+0x38..0x50` 读入参（VM 帧指针 R29）、`LDRB` 取字节材料、XOR/OR/SHL 混合、`MISC2C(0x2c)` 逐字节落盘（即 §3.5 写点）。**R29-相对入参 = 该程序的输入接口**。
- 其余程序段（A/B/C/D）与"有洞"重建见 `artifacts/r258e_vmdump_*.bin`（r70 迹重建，未执行字=0，慎用）。

### 5.3 a2=64B「arm64 指令缓冲」的关系（任务问点 3 的直接回答）

- 真相（[F]）：r327 的 a2 指针 = **模块内 RVA 0x260D6748**（三次进程基址换算均同）。文件字节 = 
  ```
  0x260d6748: mov x2, x0 / mov x0, x1 / br x2              ; "参数换位尾调用" shim
  0x260d6754: ldp x3, x8, [x0] / ldr x2,[x0,#0x18] / ldrb w1,[x0,#0x10] / mov x0,x8 / br x3
  0x260d6768: ldr x2, [x0] / ldr w8, [x0,#8] / ldr x1,[x0,#8] / mov x0,x8 / br …
  ```
  与 r327 记录的 `e20300aa e00301aa 40001fd6 …` **逐字节一致**。
- 结论：a2 = **模块自身的 arm64 shim 块**（函数指针被当数据传递的一种"调用适配器"），与 VM 字节码无结构关系；它是 0x25FFD170（getter）调用点 B 的即时常驻 x2，被钩子读取时才"看起来像代码缓冲"。
- 与 VM 的间接关系（保留事实）：VM 的 CALL 族（meta 0x10 LINKJ 等）在设备迹上大量汇入 **vcall 壳 0x260D7310**（[E R258e]），而本 shim 块与之同区同族（0x260D6xxx/0x260D73xx）。⇒ 这类 arm64 shim 是 VM↔native 的调用适配层，但**不是** VM 程序来源。

---

## 6. 最少可仿真集合（unicorn，跑起一次签名）

### 6.1 映像与初始状态（清单）

| # | 项 | 值/做法 | 状态 |
|---|---|---|---|
| 1 | 段映射 | **按 RVA 映射**（base=0）：`__TEXT` r-x 0x0+0x17BC000、`__DATA` rw- 0x17BC000+0x2AB8000（文件态）、`__BD_TEXT` r-x 0xE450000+0x190B0000、`__LTC_DATA` r-- 0x27510000+0x2564000 | ✅ 文件全有 |
| 2 | 基址策略 | **base=0（不 rebase）**：表槽 raw=RVA+0x9A189、[x29−0x58]=0x9A189、MBA 位移 −0x12C7E18、ctx 页文件值 0x2B649F0 全部自洽 ⇒ `handler = table[op] − 0x9A189` 直接得 RVA，无需 dyld slide 模拟 | ✅ [F] 数值验证 |
| 3 | 入口 | `PC = 0x25FF3D90`，x0=程序 VA、x1=帧数据指针、x2/x3=常量指针、x4=&{thunk=0x260D6748, vm_stack_top, extra} | ✅ 入口在文件；x1..x4 具体值见 #7 |
| 4 | ctx 页 | 0x3968000 页按文件铺设（`+0x740`/`+0x748` 已含所需槽指针）；0x396B000 邻页（ARX/launcher 用）同铺。若将来仿真 Core-B：另铺 0x3960000 页（`+0x960`/`+0x968`） | ✅ 文件态可用（[O] 他处是否运行时改写未定） |
| 5 | 栈 | 分配 RW 栈（≥64KB）；VM 栈顶由 x4[1] 给出（入口会在此向下切寄存器堆/PC 单元/帧） | ✅ 由仿真器造 |
| 6 | 程序 | **s1_prog（464B）/ s2_prog（116B）**（若无对应运行时物，A/B/C 段缺失，见 #8） | 🟡 部分（E 段+D 邻域可跑；全链需 A/B/C） |
| 7 | 帧数据 x1 | 真实调用点给的是"记录数组/请求上下文"：样本 `{arg0, thunk, vm_stack_top, 0}`；sig-core 实际调用点（0x26097B94 / 0x260D6ACC）的 x1 现场 | 🔴 **缺**（需运行时抓或由调用点静态重建） |
| 8 | 程序间链接 | s1_prog 首拍 `LINKJ R25`——R25 等入口寄存器由**前一段程序/调用方**写入（跨程序状态） | 🔴 缺（需要前驱程序的产物/寄存器初值） |
| 9 | native callee | AES 核 0x25FC68BC（T 表 0x489750C/…、轮数 [x0+0x1E0]）、SM3 0x260D5C54、shim 0x260D6748、vcall 壳 0x260D7310、蹦床 0x260D733C、常量桩 0x260D7350 | ✅ 文件全有 |
| 10 | native 输入密钥态 | AES 的 round keys（[x0+0xF0/F8] 16B ×N）与轮数来自**逐签 state 对象**；SM3 的 IV/块来自调用现场 | 🔴 缺（逐请求材料；r327 的 768B 上下文/64B 记录为候选载体） |
| 10b | `__DATA` 零填充区运行期表（新，见 docs/vm/UNICORN_TVM.md） | AES T 表 @0x4897000（r212 设备 dump 有，0x2000B）；SM3 模式表 @0x48B7390（文件无字节，恢复值 0x7A879D8A×4，8/8 向量通过） | 🟡 两条已解决并注入路径固化；其余零填充区常量仍缺运行期 dump |
| 11 | libc 随机 | 每签 5 抽 `libc rand()`（[E] Argus 随机源全映射）——VM/native 里读取处需喂定值或钩 | 🟡 有映射（缺当场序列） |
| 12 | 运行时改写页 | 0x3970000 采样页（tk_ctx：文件为初值、运行时逐签改写）；`vm_ctx_map.json` 已存档文件态 | 🟡 文件初值有；运行态在 tk_ctx_*.bin（可离线读取） |
| 13 | 逐字节验收 | 与 oracle token 对拍（head2/head8/r3f/wvar/pieces/tail） | ✅ 既有 30+ token 数据集（harvest_dataset.json / r327_dataset.json） |

### 6.2 最小驱动流程（伪代码）

```
map_segments(RVA_base=0)
mem[0x3968000:0x3969000] = file;  mem[0x396B000:0x396C000] = file
stack = alloc_rw(0x10000); vm_stack_top = stack_end - 0x1000
prog  = load(s1_prog.bin) at 0x12714B1D0   # 或任意可写区
x0=prog; x1=&args_record; x2=CONST1; x3=CONST2; x4=&{0x260D6748, vm_stack_top, 0}
sp=stack_end; start(0x25FF3D90) end=0x25FFCDBC(返回)
# 期望：PC 走 s1_prog 的字流；写点命中 0x25FFC4DC（op0x2c）产出字节序列 = pieces/M2 证据
```

- 实施提示：① 引擎是"链式派发"，**不需要**单步循环拦截点，只需在 `br` 目标非法时停机；② 引擎范围 0x25FF3D90..0x25FFCDD8 一次映射即可（主/副表 handler 全部落在 0x25FF3FDC..0x25FFCDBC）；③ 若某 handler 跳向 0x25FF4xxx/0x25FF6xxx 副表体，同样在该段内；④ 遇 `blr` 进 native（如 AES/SM3）可真实执行（文件代码 + 文件数据表足够其纯函数部分）；⑤ 遇 `svc`/libc（rand/mach_absolute_time）需 shim。

### 6.3 缺口优先级（对"直取 M1-M4"）

1. **A/B/C 段程序**（签名链首程序 B 段 153 op、A/D 大函数）——决定能否覆盖 S1 前置链；抓取途径见 [E] r331 描述符扫描（已待命）。
2. **逐请求输入材料**：x1 帧数据 + 768B 上下文 + 64B 记录（r327 的 a0/a3 已是实例常量样本；**x1 768B 每签变化 54-107B** = 关键状态载体）。
3. **s1_prog 的入口寄存器初值**（R25/R29/…）——LINKJ 目标的来源。
4. 运行时 ctx/arena 页的**逐签快照**（tk_ctx_*.bin 在案 300+ 份，可按页 diff 出"运行时改写点"，本规格已把文件初值固定下来）。

---

## 7. 诚实边界与开放项

| 项 | 状态 | 说明/区分实验 |
|---|---|---|
| x20 上下文页：入口 `adrp 0x3968000`（[F]） vs r322 实测"base+0x3970000"（[E]） | **已基本收口** | 双核入口（Core-A 0x3968000 / Core-B 0x3960000，[F] §2.3）都取**模块页**且算术可静态落地 ⇒ dispatch ctx 不是 0x3970000。0x3970000 页经姊妹专题（`VM_CTX_MAP.md` §12：LazyRegData 记录族、恒零列）判定为**采样/记录页**，与 dispatch 表无关；r322 的"x20=0x3970000"读法应作测量偏差处理（[O] 保留：若将来出现第三核，需重核其 ctx 页）。 |
| `[x29−0x58]` 的名称/语义 | 已实测值 0x9A189（入口写入）；不是"模块基址" | 备用入口会把它 XOR 成另一常量（§4.4）——说明它是"变体密钥"而非 slide |
| "44B bundle"旧读法（R9-R13） | **已被 4B 字 ISA 取代** | 本轮全部反汇编（PC+4 一致、`ldr w10,[x9,#4]!`、表槽算术）与 R258e 的 32705/32705 命中一致；44B 说法大概率来自不同层（节点/描述符结构）混淆 |
| 0x48B14B0 类"程序缓冲"的运行时内容 | **[O]** | rw- 段可被改写；文件字节是 arm64 形态。需运行时抓取该地址内容（或对拍"抓到的程序字流是否满足 op 分布"） |
| 0x25FFD170 与签名流程的关系 | 已定性为单例 getter；其调用点 A 在 sig-core 区（0x26097B94） | 若后续仍要"生产环入口"，应改用 §3.5/§5.2 的可仿真资产，而不是该 getter |
| 副表 handler（0x25FF4xxx/0x25FF6xxx）字段角色 | 部分解 | 对 s1/s2 程序而言，META 子集 0d/10/11/12/17/1c/20/32/3e/02 已解；其余可延后 |
| native callee 的完整目录 | 未穷尽 | 现仅确认 AES/SM3/蹦床/shim；程序 CALL 目标目录可由 s1_prog 的 LINKJ 数据流 + vcall 壳锚点补 |

**验证（已脚本化，全绿）**：`artifacts/vm_re/verify_spec.py` —— 机器验收本规格的全部关键数值断言（Core-A/B 表链、MBA 折叠、蹦床/入口字节、a2 片段唯一命中、s1_prog 的 6 个 op0x2c 实例公式）。运行：
```
/e/PythonCodeObject1/ios_reverser_opus/.venv/Scripts/python.exe artifacts/vm_re/verify_spec.py   # 期望 RESULT: ALL PASS
```
**验证建议（继续做）**：① 用 `vm_dis.py` 复核本规格每个地址；② 用 `scripts/tk_r258e_vmdis.py <blob>` 复核 s1_prog 反汇编；③ 对 `vm_tables.json` 抽查 op 映射（如 op0x22→0x25FF3FA0、op0x2c→0x25FFC444）；④ 写 30 行 Python 单步解释器跑 s1_prog 的前 20 拍（op 02/20/22/23/2a/36 已全解），与 R258e 输出逐拍对拍。

---

## 8. 产物与出处

**本规格产物**（`projects/tiktok/`）：

| 路径 | 内容 |
|---|---|
| `docs/vm/VM_INTERPRETER_SPEC.md` | 本文 |
| `artifacts/vm_re/MusicallyCore` | 模块（sha256 5873601b…86a05，与 `binary_analysis/MusicallyCore` 同） |
| `artifacts/vm_re/vm_dis.py` | capstone 反汇编/CFG/指针搜索工具（seg/range/func/hex/words/find） |
| `artifacts/vm_re/gen_artifacts.py` | 一键生成下列产物 |
| `artifacts/vm_re/listings/*.asm`（12 份） | 引擎入口/备用入口/派发尾/META/STRB/ARX/蹦床/getter/AES/shim/launcher/掩码循环 |
| `artifacts/vm_re/vm_tables.json` | 主/副 handler 表全 64 项（raw + handler RVA） |
| `artifacts/vm_re/vm_ctx_map.json` | 0x3968000/0x396B000/0x3970000 页关键值 |
| `artifacts/vm_re/vm_constants.json` | 全部 MBA 常量、谓词折叠值、表地址链 |
| `artifacts/vm_re/programs.json` | s1/s2 程序 blob 元数据与 sha256 |
| `artifacts/vm_re/r327_reanalysis.json` | r327 寄存器捕获再解释（两调用点 + a2 真相） |
| `artifacts/vm_re/verify_spec.py` | 本规格关键数值断言的机器验收（期望 ALL PASS） |
| `artifacts/vm_re/unicorn_tvm.py` | **unicorn 仿真骨架**（load-map 映射 + 导入 shim + handler 级轨迹 + 表体系清点 + 5 组单测；见 `docs/vm/UNICORN_TVM.md`） |
| `docs/vm/UNICORN_TVM.md` | 仿真骨架文档：运行方法/单测结果表/派发轨迹样例/缺口清单/诚实边界 |
| `artifacts/vm_re/logs/unicorn_tvm_*.log` | 每次运行的完整日志（最近全绿：`..._130138.log`，6/6 PASS） |

**姊妹专题**（同目录/同根，勿互相覆盖）：`docs/vm/VM_OPCODE_HANDLERS.md` + `artifacts/vm_re/vm_dispatch_*.json`（216 分发尾普查、静态表族 84 张、thunk 池刻画、r327 片段全库检索——e203 片段唯一命中 0x260D6748 与本规格一致）；`docs/vm/VM_CTX_MAP.md` + `artifacts/vm_re/ctx_correlation.json`（tk_ctx 采样目录化/LazyRegData 记录族/与 token·M1 计数器交叉关联）。

**引用出处**：`docs/VM_PROGRESS.md`（R9-R13 派发环、R250-R258 载荷/AES 定位、R258d/§r258e 报告引用）；`docs/ARGUS_LIVE_CAPTURE_20261013.md`（r322 写循环/VM ctx 实测、r327 数据集、§六/§九/§二十/§二十一）；`binary_analysis/ida_out/r258e_vmbytecode_report.md` 与 `scripts/tk_r258e_vmdis.py`（ISA/表/程序位置）；`binary_analysis/ida_out/r43_0x25ffd170.txt`、`r43_0x25ffc4dc.txt`、`r211_dec_25fc68bc.txt`；`artifacts/r327_dataset.json` 与 `artifacts/r327_single_20261013_23*.json`；`artifacts/harvest_*/…/tk_ctx_*.bin`；`artifacts/tkmod/tkdump_v20.c`（ctx 采样地址来源）。
