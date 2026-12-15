# static_k_mssdk_vm — 抖音 41.0.0 iOS MSSDK VM 反虚拟化与 x-medusa CT 生成算法（task-18）

目标：`com.ss.iphone.ugc.Aweme` 41.0.0，主二进制 `AwemeCore`（1,036,201,232 B，cryptid=0，MH_DYLIB，`vmaddr == fileoff`），离线静态还原 MSSDK VM 并复现 `x-medusa` 的 CT。
工作模式：**只读离线**（不连设备、不联网、不重放请求）。运行时地址一律为 `runtime = 0x280000000 + vmaddr`。

本文件所有结论都标注证据类型：`[静态]` 反汇编/字节级 dump、`[仿真]` unicorn 片段执行、`[实测-数据]` 对仓库内 495 个 raw 抓包文件的统计、`[否证]` 已做并被排除的假设。

---

## 0. 结论表（TL;DR）

| # | 项目 | 结论 | 证据 |
|---|------|------|------|
| 1 | x-medusa 信封 | `raw = hdr20 ‖ var2(2) ‖ 0102 ‖ CT ‖ T21(21)`，225/225 unique CT 全部解析成功；信封回放 3/3 逐字节等于原始 raw | `[实测-数据]` `scripts/mssdk_vm_verify.py` / `scripts/mssdk_vm_repro.py --pairs` |
| 2 | VM 实例定位 | medusa 路径 VM = 引擎 `0x791ABB4`（由包装器 `0x7918C40` 在 `0x7918C9C` 调起） | `[静态]` |
| 3 | 解释器主循环 | `0x791F75C`–`0x791F838`，取指/解码/派发逐条见 §3 | `[静态]` |
| 4 | ISA 指令字 | 32-bit LE，`PC += 4`；`op = word[5:0]`；`sub = word[11:6]`；`F1..F4 = word[31:27]/[26:22]/[21:17]/[16:12]` | `[静态]` `ubfx/lsr` 五处 |
| 5 | handler 绑定 | `handler = table[op] − 0x4E8C`（bias 由 `mov w8,#0xe8c; movk w8,#4` 写入 `[x29−0x60]`） | `[静态]` |
| 6 | 表基址混淆 | 每个派发点用 `adr-self` + `mov/movk/orn/and/eor` 造 `delta`；`table = [0x3AA293F0] + delta`，**delta = −0x1124BA0** | `[仿真]` 55/64 个 tail 同值 |
| 7 | 64 个 op 的 handler | 已恢复 64 个 handler 块地址 + 指令类指纹（`artifacts/mssdk_vm_isa_table.md`）；147 项表 `0x3234E038` = 64 主 + 63 子 + 20 meta | `[静态]` |
| 8 | VM 字节码程序区 | **阻断**：`[0x3AA29440] = 0x3C137130` 落在 `__bss`（文件零填充），全文件对 `0x3C137130` 的静态引用 = **0**，且指令流会**自解码回写**（`0x791F83C`）⇒ 程序字节只在运行期存在 | `[静态]`+全量 xref |
| 9 | CT 生成算法 | **未还原**，静态侧已穷尽（见 §8/§9 的否证表） | — |
| 10 | 218 样本逐字节复现 | **0/218**。实测仓库内根本没有 218 对 `(PT,CT)`：495 个 raw 文件去重后 225 个 unique CT，其中**只有 3 个**能配到 PT（r17/r18/r19） | `[实测-数据]` |
| 11 | 需要 lead 做的动态观测 | 5 项（H1–H5）：运行期槽值、程序区 3 次 dump、逐指令 trace、handler 表核对、CT/keystream 缓冲。地址/ABI/预期见 §11 与 `binary_analysis/mssdk_vm_hook_plan.json`、`scripts/mssdk_vm_hook_plan.js` | — |

---

## 1. 验收口径与样本实况（先纠正任务书里的一个前提）

- 判官：对 `(PT, CT)` 逐字节复现 CT（至少 608 族全中）。
- 任务书称「218 个 (PT,CT) 样本」。**实测不成立**：`scripts/medusa_keystream.py --pair` 的配对条件（PT 头 `0a 10` + `KS20[4:20]`，raw 长 653/669/1037）遍历 `capture/` 全部 38 个采集目录，只有 3 个目录同时留下 PT（1024 B 报告 vector）与 raw：

| 目录 | kh (=X-Khronos, unix 秒) | var2 | CT len | CT[0:16] |
|------|--------------------------|------|--------|----------|
| `r17_r17a_20261116_192829` | 1794828528 | `9d5f` | 608 | `cdf39306594f26110018199559754a96` |
| `r18_r18a_20261116_193634` | 1794829011 | `dccd` | 608 | `bd7b93c33f7a4b11dc13185fc24bd66c` |
| `r19_r19a_20261116_194119` | 1794829296 | `0266` | 608 | `b87593a31dcd4d115e1b19b30b7d8cbc` |

三份 PT 的前 20 字节完全相同：`0a102d4b4fca49750d433fb5ae2c226dcc56100a`
（= protobuf `f1 (len 16) = KS20 tail16`，后接 `10 0a` = f2 varint 10）。

⇒ **验收样本必须重采**（或从现有 jsonl 里重新配对）。重采方法见 §12 第 5 步：PT 就是 1024 容量 vector（分配点 `0x799E740`/`0x799E714`），把该 buffer 与同一签的 raw 一起落盘即可；`capture/r19` 已经证明两者能同场捕获。

---

## 2. 地址模型（本二进制特有）

| 段/节 | vmaddr | fileoff | 说明 |
|-------|--------|---------|------|
| `__TEXT` | 0 | 0 | vmsize `0x31DE8000`；`__text 0x8000 + 0x283CAA14`；`vmaddr == fileoff` |
| `__DATA` | `0x31DE8000` | `0x31DE8000` | filesize `0x9778000`；`__const 0x31E24700`；`__data 0x3A630000` |
| `__bss` | `0x3B561A00` | — (0) | size `0x8EF720`，**文件零填充，运行期写入** |
| `__LINKEDIT` | `0x3BEC8000` | `0x3B568000` | filesize `0x26CAD10` |

- 运行期基址实测 `0x280000000`；本文件所有地址均为「文件 vmaddr / 运行期 = 0x280000000 + vmaddr」。
- MSSDK VM 的**上下文槽数组**在 `0x3AA29000` 页（`__data`，文件有初值）；本轮把整页 236 个 `adrp` 命中做了精确目标解析。

槽数组（文件值，u64；`[实测-静态]`）：

```
+0x2C0 0x3c9f4978  +0x2C8 0x3c9f4970 ... +0x310 0x3c9f49e4   (VM 实例 A/B/C 的字段视图)
+0x320 0x2b2b76ce ... +0x348 0x2b2b7710                     (字符串指针)
+0x3E8 0
+0x3F0 0x33472048    <-- 主 handler 表槽（运行期被改写，见 §5）
+0x3F8 0x33472248    <-- 副表槽
+0x400 0x33472448  +0x408 0x33472570  +0x410 0x33471f48
+0x430 0x0819804c  +0x438 0x08198100
+0x440 0x3c137130    <-- VM 程序基址槽（__bss！）
+0x448 0x3c6d5100  +0x450 0x3c137138  +0x458 0x3c137164  +0x460 0x34c917b8
+0x468 0x3c137131  +0x470 0x39c3be28  +0x478 0x39a80638
+0x480 0x32bb5e80  +0x488 0x32bb5ec0  +0x490 0x32bb5f00
+0x498 0x3c137150  +0x4A0 0x2aa09290
+0x4A8..0x4F8 = 0x3c1372xx 一族（__bss 内的另一组缓冲）
```

---

## 3. VM 结构图

```
   ┌─ 调用方（MSSDK x-medusa 路径；sign 回调 *(AwemeCore+0x3BE72E60) → 0x7944D2C）
   │
   ├─ 包装器 0x7918C40   sub sp,#0xFD0; 栈 canary; 组帧
   │     x0 = 0x2A198A40 (混淆字符串)   x1 = sp+8   (输入描述符)
   │     x2 = 0x3234DB00 (指针表)       x3 = 0x3234DEA0 (代码指针表 0x7C5A9F0…)
   │     x4 = sp+0x30   (帧描述符)      x5 = 0  0x7918C9C: bl 0x791ABB4
   │
   ├─ 引擎 0x791ABB4      sub sp,#0x100; 保存 x19–x28
   │     x20 = &槽数组(0x3AA29000)   x5 = x0
   │     x8 = [x20+0x3F0] (=0x33472048 静态)
   │     adr x6,#0x791ABB4 → 混淆算术(**同一 delta 家族**) → eor x9,x9,x30
   │     x8 += x9; x8 += 0x1F8;  [sp+0x18] = x8        ← 表/描述符候选
   │     [x29−0x60] = 0x4E8C                            ← handler 减常量
   │     从 x4 描述符：ldp x10,x11,[x4]; ldr x12,[x4+0x10]
   │       x28 = x11−0x120  (PC 槽)     x24 = x11−0x118 (寄存器堆 32×u64)
   │
   ├─ 主循环 0x791F740–0x791F838（每轮：完成上一 op + 取下一字 + 派发）
   │   0x791F744  ubfx w12,w1,#0x16,#5      ; F2 = word[26:22]
   │   0x791F748  lsr  w16,w1,#0x1b         ; F1 = word[31:27]
   │   0x791F75C  str  x15,[x24,w12,sxtw#3] ; X[F2] ← 上一 op 的结果
   │   0x791F76C  ldr  x16,[x28]            ; 当前字地址
   │   0x791F770  adr  x15,#0x791ABB4       ; adr-self 常量（混淆用）
   │   0x791F778–0x791F7B4  opaque 谓词（bic/mvn/and/add/cmp 恒真）
   │   0x791F7B8  ldr  w17,[x16,#4]!        ; 取下一字，x16 = 字地址+4
   │   0x791F7BC  str  x16,[x28]            ; PC ← 下一字地址
   │   0x791F7C0  and  x16,x17,#0x3f        ; op
   │   0x791F7C4  ldr  x17,[x20,#0x3f0]     ; 表基址（ctx+0x3F0）
   │   0x791F7C8–0x791F824  混淆算 delta（§5）
   │   0x791F824  add  x15,x17,x15
   │   0x791F828  add  x15,x15,x16,lsl#3
   │   0x791F82C  ldr  x15,[x15]            ; table[op]
   │   0x791F830  ldur x16,[x29,#-0x60]     ; 0x4E8C
   │   0x791F834  sub  x15,x15,x16          ; handler = table[op] − 0x4E8C
   │   0x791F838  br   x15
   │   0x791F83C–0x791F864  自解码分支：解出的字用 mvn/eor(#0x68275FEC) 变换后
   │                        **写回字节码缓冲** [x16] ← 自修改/惰性解码
   │
   ├─ handler bank（单个巨函数 0x791ABB4 …≈0x7927200，64 个 op 各有块）
   │   派发寄存器契约：x8=x19 x9=x23 x10=x22 x11=x21 x12=x25 x13=x27 x14=x26
   │   VM→native 回调 stub：0x791D36C … blr x8 … 0x791D38C 返回
   │       0x791D370  ldr x8,[sp,#0x30]; ldr x8,[x8]; ldr x0,[x9]; blr x8
   │       0x791D38C  ldr x4,[sp,#0x50]; x30 ← 0xFF5F9EBBF5EAA124（哨兵）
   │                 adr x6,#0x791ABB4; b 0x791D2D0   ← 回派发
   │
   └─ VM-CALL/META（另一条路径，0x791D200–0x791D2B8）
        X[F1] ← PC+4 ; 目标 = X[F4]
        if 目标 == 0xFF5F9EBBF5EAA124 → 0x791D370（native 回调）
        elif 目标 == [sp+0x40]      → 0x7923CF0（另一类出口）
        else PC = 目标（VM 内部 jmp）
```

关键寄存器（`[静态]`）：`x28` = PC 槽指针、`x24` = 32×u64 寄存器堆、`x20` = ctx（`[+0x3F0]` 表、`[+0x3F8]` 副表）、`[x29−0x60]` = 0x4E8C、哨兵 `0xFF5F9EBBF5EAA124`。
与 TikTok TVM（`projects/tiktok/docs/vm/VM_INTERPRETER_SPEC.md`）**同代不同核**：TikTok Core-A bias `0x9A189`、Core-B `0xDDFC4`，抖音 iOS 是 `0x4E8C`；TikTok 表槽 `ctx+0x740`，抖音 iOS 是 `ctx+0x3F0`。

---

## 4. ISA 表

### 4.1 指令字格式（`[静态]`，5 处独立 `ubfx/lsr` 交叉验证）

```
 31    27 26   22 21   17 16   12 11    6 5      0
┌────────┬───────┬───────┬───────┬────────┬────────┐
│   F1   │  F2   │  F3   │  F4   │  sub   │  op    │
└────────┴───────┴───────┴───────┴────────┴────────┘
  5 bit    5 bit   5 bit   5 bit   6 bit    6 bit
```

- `op = word[5:0]`：`0x791F7C0 and x16,x17,#0x3f`
- `F2 = word[26:22]`：`0x791F744 ubfx w12,w1,#0x16,#5` → 结果写 `X[F2]`
- `F1 = word[31:27]`：`0x791F748 lsr w16,w1,#0x1b`
- `F3 = word[21:17]`：`0x791D400 ubfx w14,w10,#0x11,#5`
- `F4 = word[16:12]`：`0x791D400 ubfx w13,w10,#0xc,#5`
- `PC += 4`：`0x791F7B8 ldr w17,[x16,#4]!` + `0x791F7BC str x16,[x28]`
- `sub = word[11:6]`：副派发用（同 TikTok 的 `op==0x22` 设计方案；本文件副表在 147 项表的 64..126 段）

### 4.2 64 个主 op 的 handler（`[静态]`，全部 64/64 已定位）

`handler = table[op] − 0x4E8C`，表取 `0x3234E038` 的 147 项指针串（`entries−bias` 全部落在 `0x791F8A4 … 0x7927098`，即引擎巨函数体内）。
完整 147 行（idx / handler / 相对引擎偏移 / 指令类 / 助记符）见 **`artifacts/mssdk_vm_isa_table.md`**（由 `scripts/mssdk_vm_decode.py --md` 生成）。

按指令类归纳（**语义假设，证据=块内实际指令**）：

| op 段 | handler 区间 | 块内实际指令 | 语义（假设） |
|-------|--------------|--------------|--------------|
| 0–1 | `0x791F8A4` `0x791F8A8` | `eor w16,w14,w15` + 两个 `movk` 立即数 + `ldr/str [x24+F]` | XOR 立即数（32/64 位两档） |
| 2 | `0x791F958` | 只有 `lsl` 链 | 逻辑左移 |
| 3 | `0x79209DC` | `and/eor/orn/orr/sub/add/csel/cmp + ldr/ldur/str/stur` | 带条件的三操作数 ALU |
| 4–5,9,12–14,31–33 | `0x791FA5C`…`0x792150C` | `add/sub/eor/ldr/ldur/str/stur` | 寄存器/内存加减与 XOR |
| 6–7 | `0x7920918` `0x791FB10` | `ldr/ldur/sub`、`mov/sub` | 内存读与立即数减 |
| 10 | `0x791FC5C` | `fmov/and/orr/lsl/ext` | 浮点/扩展搬运 |
| 11,15–18,19–20 | `0x7920B3C` `0x791FED0` `0x791FED4` `0x791F98C` `0x791F9A4` `0x791FC8C` `0x791FC9C` | `bfxil/bfi/ubfx/sbfx/adr/adrp/bic/mvn` | 位域抽取/插入（15 与 16 仅差 4 字节=不同立即数） |
| 22 | `0x7920A8C` | `eor/ldr/str/csel/sxth/ubfiz` | 子派发入口（同 TikTok op0x22） |
| 23–24 | `0x791FB40` `0x791FB50` | `and/lsr/orr` | 掩码/移位/OR |
| 27–28 | `0x7920C2C` `0x7920C98` | 只有 `mov/br` | 跳转/返回 |
| 34 | `0x792150C` | `ldar/eor/sbfiz` | 原子读 + XOR |
| 36–38 | `0x79215D8`…`0x7921690` | `bfxil/ext/fmov/sxth/ubfx` | 符号扩展/位域 |
| 39 | `0x7921778` | `ldar/orn` | 原子读 + ORN |
| 45–46 | `0x7921B48` `0x7921B44` | `sub`、`ldur/sub` | 减法/取反 |
| 47–48 | `0x7921BE8` `0x7921BEC` | `neg/lsl/lsr/mvn/bic/b.lo` | 取负 + 变长移位 |
| 49–50 | `0x7921DB0` `0x7921DAC` | `ldrsb/sxth/ubfx/lsr` | 符号字节读 + 位域 |
| 51 | `0x7921EC8` | `strb/ldrsb/sbfiz` | 存字节 |
| 54 | `0x7922E34` | `neg/ands/b.eq/bfxil` | 取负 + 条件分支 |
| 55 | `0x7922E24` | `b/b.ne` | 条件跳转 |
| 56 | `0x7922F58` | `adrp/dup/ushl/ext/strb` | 内存块操作（疑 memcpy/扩展） |
| 57,62–63 | `0x7922FB4` `0x79230FC` `0x792317C` | `strb/strh/stur/ext/bfxil` | 存字节/半字 |
| 58–60 | `0x7923050` `0x7923248` `0x7923258` | `sub/ldur/add` | 减法/加载 |

> op 15 与 op 16 的 handler 相差 4 B（`0x791FED0` / `0x791FED4`），即**同一段代码换一个行内立即数**——这是该 VM 编译器的常量内联手法，也解释了为什么 handler 入口可能落在立即数材料化的中间。

### 4.3 VM-CALL / META（`[静态]`，`0x791D248–0x791D2B8`）

```
ubfx w27,w22,#0xc,#5      ; F4
lsr  w25,w22,#0x1b        ; F1
ldr  x8,[x28]; add x8,x8,#4; str x8,[x24,w25,uxtw#3]   ; X[F1] ← PC+4（返回地址）
ldr  x8,[x24,w27,sxtw#3]                               ; 目标 = X[F4]
cmp  x10,x8;  b.eq 0x791D370    ; == 哨兵 → native 回调
ldr  x9,[sp,#0x40]; cmp x9,x8; b.eq 0x7923CF0
0x791D2D0: str x8,[x28]        ; 否则 PC = 目标（VM 内部调用/跳转）
```

---

## 5. 派发表与 delta 混淆（`[仿真]`）

派发点用 `adr-self`(x6/x15 = `0x791ABB4`) 造常量，掩码块位于 `0x791F7C8–0x791F824`：

```
mov x10,#0x400;  movk x10,#4,lsl#16;      movk x10,#0x104,lsl#32;      and x10,x6,x10
mov x11,#0x1040; movk #0xa02,lsl#16; movk #0x6040,lsl#32; movk #0xa0,lsl#48; orn x11,x11,x6
mov x12,#0x1440; movk #0xa06,lsl#16; movk #0x6144,lsl#32; movk #0xa0,lsl#48; and x11,x11,x12
add x10,x11,x10; orr x10,x10,#0x01010104
mov x11,#0xa124; movk #0xf5ea,lsl#16; movk #0x9ebb,lsl#32; movk #0xff5f,lsl#48; eor x10,x10,x11
add x15/R<x>, <表槽值>, x10
```

**做法**：不手算代数，直接用 unicorn 执行该片段（`scripts/mssdk_vm_isa.py delta_for_site`），把 `x15=x16=0x791ABB4`、`x17=0` 代入，取执行后的负值。
**结果**：`delta = −0x1124BA0`；`table = [0x3AA293F0] + delta`。
**覆盖**：64 个 tail 中 55 个给出同值（其余 9 个 tail 的混淆块位置/寄存器略有差异，未逐一手工补，属未解小项）。
**推论**：若运行期 `[0x3AA293F0]` 仍为文件值 `0x33472048`，则表基址 = `0x3234D4A8`；若表基址应为 `0x3234E038`，则运行期槽值 = `0x33472BD8`。二者必须由 **H1** 动态读槽值裁决。

`__DATA.__const` 里相邻的指针串（`[静态]`，`0x3234C000–0x32350000` 扫描，只列 run 长度 ≥4）：

| run 起点 | 条数 | 说明 |
|----------|------|------|
| `0x3234C418` | 133 | 0x7908xxx 代码指针 |
| `0x3234CD00` | 65 | 0x79162xx 代码指针 |
| `0x3234D280` | 271 | 混合（0x89CABxx 数据 + 0x7964xxx 代码）——`0x3234D4A8`/`0x3234D6A0` 都落在其中（+69 / +132） |
| `0x3234DEA0` | 45 | `0x7C5A9F0…`（包装器 x3 传入的代码表） |
| **`0x3234E038`** | **147** | `0x7924730…0x792B774`；`−0x4E8C` = `0x791F8A4…0x79268E8` = **64 主 + 63 子 + 20 meta**，与 ISA 完全吻合 |
| `0x3234F2A0` | 38 | `0x792E2E8…0x7930EA0`（OLLVM 扁平化 dispatcher 的二选一跳表） |

---

## 6. 程序区 dump 状态（本任务的硬阻断点）

### 6.1 事实

- `[0x3AA29440]`（文件 u64）= `0x3C137130` → 落在 `__bss`（`0x3B561A00 … 0x3C451120`，**文件零填充**）。
- 全文件 `adrp`→`0x3AA29000` 页 236 个命中，精确目标解析后：`0x3AA29440` **只有 1 个读者**（`0x792E224`），**没有写者**；对 `0x3C137130` 的精确引用 = **0**。
- 引擎侧存在**自解码回写**：`0x791F83C` 分支把解出的字做 `mvn/eor(#0x68275FEC)` 变换后 `str w17,[x16]` 写回字节码缓冲（`[静态]`）。
- `0x7918C40` 传入的 `x2=0x3234DB00` 是混合指针表（`0x3AD5FD20`/`0x32692960`/`0x2B678EF2`/`0x3BC06C0C`/`0x7C37504`…），不是 VM 字；`x3=0x3234DEA0` 是代码指针表（`0x7C5A9F0` 起 45 项）。
- `0x3235D540` 附近有一份结构化描述符候选 `{len=0x68, n=0x0a, code_ptr 0x797CD94, pool 0x2A2ED2D8, 1, pool2 0x2A2ED300, entry 0x3235D6B8…}`；但 `0x2A2ED2D8`/`0x2A2ED300` 实测是 **C++ RTTI/符号名字符串**（`14HandleFuncType`、`NS_9allocatorIS8_EEF`、`PNS2_25DecorativeHandleStatementERKNS2_16UnsafeStringViewEEEE`…），不是 VM 常量池。
- `0x3235D6B8` 起是 8 条 `{0x2B34222C, 1..4, 3, 0xE, 0x18/0x20/0x28/0x30, 0, 0x2A2B060F}` 记录表（`0x2B34222C/0x2B342212` 是 `{}`/`id`/`at`/`rl`/`ct`/`cs`/`ap` 字符串邻域）。

### 6.2 结论

**程序字节不在文件里**，且被运行期改写。静态侧能给出的全部是「解释器 + 指令集 + 表 + 常量池 + 描述符」，**不足以重建 opcode 流**，所以 §8 的 CT 算法无法只靠静态完成。这不是「没找」，是字段级可证伪的阻断：
- 若程序在文件里，必然存在对 `0x3C137130` 的 `adrp+add` 或 `adrp+ldr` 引用 → 实测 0；
- 若程序是静态常量经简单变换得到，`0x791F83C` 的回写分支就不会存在（回写意味着首次执行时缓冲里是未解码形态）；
- 引擎入口 `0x791ABB4` 的 31 个直接调用者全部在 MSSDK 代码区，没有一个是「静态程序初始化器」。

⇒ 解锁条件 = 运行期 dump（H1/H2/H3，见 §11）。

---

## 7. 常量池解释（`0x2A2E2FF0–0x2A2E3130`，`[静态]`）

| 偏移 | 内容 | 解释 |
|------|------|------|
| `+0x00–0x8F` | 144 B 高熵字节（`b8084674…`、`b8fe6c39…`、`ded46de9…`） | XXH3 128-bit secret（XXH3 需要 192 B，此处为起始段） |
| `+0x90–0xAF` | `67e6096a 85ae67bb 72f36e3c 3af54fa5 7f520e51 8c68059b abd9831f 19cde05b` | **SHA-256 IV**（LE 的 `6A09E667…5BE0CD19`） |
| `+0xB0` | `01 00 00 00 0E 00 00 00` | 1, 14（SHA-256 输出长 / 状态长） |
| `+0xC0` | `0x100` | 256（表长/块长） |
| `+0xD0/+0xE0` | `1`, `1` | 标志 |
| `+0xF0` | `−8, −16, −24, −32`（u64） | 掩码常量（`~7`,`~15`,`~23`,`~31`） |
| `+0x100` | `2d4b4fca 49750d43 3fb5ae2c 226dcc56` | **KS20 tail16**（= CT 明文 f1 的常量） |
| `+0x110` | `0xEA60 (60000)`, `0x3E8 (1000)` | 毫秒/秒换算 |
| `+0x120` | 16 B `dd871667 569117ec 57911fe7 dc8d2dea` | 高熵常量（未用点：仅 1 处 `adrp` 引用 `0x7A07B98`） |
| `+0x130` | `0, 2, 2, 1` | 参数 |
| `+0x140` | `00 08 04 0c 02 0a 06 0e 01 09 05 0d 03 0b 07 0f` | **nibble 位反转表**（0..15 的 4-bit 反转序） |

`[静态]` 精确引用：`0x2A2E30E0`(KS20 tail16)=0 条、`0x2A2E3060`(SHA-256 IV)=0 条、`0x2A2E3120`(nibrev)=1 条→`0x7A94DCC`、`0x2A2E2FF0`=1 条→`0x7970914`、`0x2A2E3100`=1 条→`0x7A07B98`、`0x2A2E3110`=1 条→`0x7A0A528`。
nibrev 使用者 `0x7A94D68`（4 字节各自 bit-reverse 拼 u64）/`0x7A94E18`（8 字节）/`0x7A94C44`（字节交换）/`0x7A94CAC`（64×64→128 乘）⇒ `0x7A94xxx` 是**数值/格式化算子库**，不是 medusa 密码本体。

---

## 8. x-medusa CT 数据侧实测（495 个 raw / 225 unique CT）

### 8.1 家族

| CT 长度 | raw 文件数 | 去重后 | 备注 |
|---------|-----------|--------|------|
| 608 | 331 | 120 | 主力族（medusa 报告）|
| 624 | 135 | 78 | |
| 992 | 21 | 19 | |
| 640 | 6 | 6 | |
| 1008 | 2 | 2 | |

`kh`(=X-Khronos) 实测范围 `1794823357–1794830707`，即 **unix 秒时间戳**（`r19_sig` 条目 `kh:"1794829296"`）。

### 8.2 CT 前缀的硬结构（26 bit，跨会话/跨长度稳定）

608 族（n=331 文件 / 120 unique）前 16 字节逐字节分布（`[实测-数据]`）：

| 位置 | 取值集合 | 说明 |
|------|----------|------|
| b2 | `{0x92:168, 0x93:163}` | 高 7 bit 固定，bit0 变 |
| b6 | 80 个值，**bit7=0** | 低 7 bit 随机 |
| b7 | `{0x01:158, 0x11:173}` | bit4 变，其余固定 |
| b9 | `0x12…0x1E`（16 值） | 高 nibble=1 固定，低 nibble 随机 |
| b10 | `{0x18:147, 0x19:184}` | bit0 变，其余固定 |
| 其余 b0,b1,b3,b4,b5,b8,b11…b15 | 85–102 个值 | 均匀随机 |

624 族同型（b2 `{0x92:74,0x93:61}`、b7 `{0x01:82,0x11:53}`、b10 `{0x18:47,0x19:88}`、b9 15 值、b6 55 值）；
640 族 28 bit、992 族 31 bit（样本少，含随机假阳性）。`scripts/mssdk_vm_verify.py` 计数：608→26 bit、624→26、640→28、992→31。

**由于 PT[0:18] 在所有样本里恒定**（`0a10` + KS20 tail16 + `100a`），这 26 bit 同时也是 **keystream 前缀**的结构。3 对样本的 ks 实测（`ks = CT ^ PT`）：

```
r17 ks[0:16] = c7e3be4d16856f640d5b2620f75968fb
r18 ks[0:16] = b76bbe8870b00264d15027ea6c67f401
r19 ks[0:16] = b265bee85207046453582606a551aed1
   → ks[2]=0xBE 恒定；ks[7]=0x64 恒定；ks[9]∈0x53..0x5C；ks[10]∈{0x26,0x27}；ks[6]<0x80
```

### 8.3 确定性：同一次签名的多份 dump 全等；但 CT 不是 (kh, var2, T21) 的函数（`[实测-数据]`，重要）

对 `r6_r6a_20261116_183053`（129 个 raw 文件）逐个解码实测：

- 129 个文件去重后只有 **51 个不同 CT**：每个签名被 dump 成 3–4 份（同一 buffer 在 alloc/free/中间点各存一次），同组文件 **CT 逐字节全等**。例：`000005–000008`（kh=1794825067, var2=e3b8）全等；`000145–000148` 与 `000150–000153` 各组 4 份全等；`000185–000187` 组 3 份全等。
  ⇒ CT 对**同一次签名是确定性的**，不存在每签随机 nonce。
- 但 **(kh, var2, T21) 完全相同的两次签名仍得到不同 CT**：
  - var2=`7007`，kh 均 1794825072，T21 均 `e1ac0cdca02e…`：`000145–000148` → CT `861e937b797f6f11281c192a…`；`000150–000153` → CT `e1fe937b79ff6d11de1b19c3…`（同位置差异 ≥100 B/608）。
  - var2=`35e4`，T21 均 `b1c32e81caa7…`：kh=1794825074（`000185–000187`）→ CT `d19c92fea1864611…`；kh=1794825075（`000188–000190`）→ CT `ff0192fe81064601…`。
  ⇒ **var2 / T21 / kh 都不是 CT 的种子**；CT 的输入必然还包含每次签名不同的内容（PT 报告本身，或其它每签输入）。
- 其它目录同型：`r18 kh=1794829011 var2=dccd` 的 `000121_f1raw653.bin` 与 `000214_medusa.bin` 同 CT；`r19 kh=1794829296 var2=0266` 的 `000014_f1raw653.bin` 与 `000314_medusa.bin` 同 CT。
- 不同签名之间（同会话内）：`r6` 目录 30 个 608 族 unique CT 的 435 对，同字节比例 mean **0.0095**、max 0.6875（即同 (var2,t21,kh) 的那一对，差异 ~190 B）、min 0.0；624 族 120 对 mean 0.0118、max 0.716；992 族 10 对 mean 0.0051。全库 1770 对 mean **0.00727**（随机期望 0.0039）。⇒ **不同签名的 keystream 几乎逐字节不同**（仅 ~1% 位置偶然相同），扩散是全量/强内容相关；罕见的 0.69–0.82 对是「同 var2/同 T21 的两次签名」，其差异集中在结构化区段（旧测 0–266 与 459–522 两带，约 190–260 B）。

⇒ 正确模型：`CT = F(PT, 其它每签输入)`；F 是确定函数、无随机、全量扩散，但**不能只由 (kh, var2, T21) 本地复算**。

### 8.4 中间缓冲实测（r19 采集目录）

- `000014_f1raw653.bin` = 完整 raw（653 B）＝`hdr20‖var2‖0102‖CT(608)‖T21(21)`；`000314_medusa.bin` 同 CT。
- `000044_buf654.bin` = raw[0:653]+1 B（`sz=654, alloc_lr=0x79FB1F4, free_lr=0x79FB4D0`）。
- `000047_buf628.bin` = raw[26:] 的错位视图（CT+2 起）。
- `000008_buf608.bin`（`alloc_lr=0x79EA480`，`free_lr=0x791D38C`=VM 返回点）与 `000004_buf609`/`000011_buf1024` 共享 608 B blob `7b901210553606542c647c430ae74d5fba39aee9dcfda6ca076f2abf05d8b469…` —— **只出现在本会话**（全库 16 B 前缀搜索仅 5 个文件命中），且 **blob ≠ ks、≠ CT**（实测 `blob ^ ks` 头部 = `c9f5acf807310230…`）⇒ 是会话级中间数据，不是 pad。
- PT 缓冲 = 1024 B protobuf（`alloc_lr=0x799E740/0x799E714`，`cls=proto`），另有 `000055_buf1024` 同 PT。
- `000297/000298_buf1024` = 文本化的 `X-Medusa\r\n…`（base64 后）。
- 早前动态侧：900 个 free + 301 个 live 缓冲做 8 B 滑窗搜 ks = 0 命中；608/609 中间 buffer 与 CT 的 Hamming 距离 2504/4864 bit。

### 8.5 已否证（不要重做）

| 假设 | 结果 |
|------|------|
| AES-128/256 ECB/CBC/CTR 全排列 | 0 命中（`[否证]`，见 `docs/static_j_medusa_keystream.md`） |
| LTC(`tk_r264`) U/enc 链 2562 个 key16 候选 | 0 命中 |
| SHA256 计数器链 | 0 命中 |
| 684 候选明文相似度 oracle | 全负 |
| 释放 buffer 即 ks / s8(`0x79E9F70`) 派生 ks | 0 命中 |
| 标准 AES/SM4 S-box 引用、ARMv8 AES/SHA 指令、CommonCrypto/boringssl AES 调用 | MSSDK 代码区 `0x7880000–0x7A10000` 内分别为 0/0/0 |
| ks 以独立缓冲出现 | 900 free + 301 live，0 命中；本轮又核了 `7b9012…` 608 B blob ≠ ks |
| 「同 var2 重签 CT 只有 344–510/608 相同」 | 旧结论来自跨目录按 var2 粗配。本目录实测：同 (var2,T21,kh) 的两次签名差异 ≥100 B/608；只有同一签名的多份 dump 才逐字节全等（§8.3） |
| 「var2 / T21 / kh 决定 CT」 | 否证：三者在两次签名间完全相同而 CT 不同（§8.3） |

---

## 9. keystream 公式/伪代码（当前状态）

**已证性质（可用于下一步验收）**

```
CT = F(PT, 其它每签输入)      # 同一签名的多份 dump 全等；var2/T21/kh 不足以复算（§8.3）
len(CT) = len(PT)             # 无填充（PKCS7 到 CT 同长），⇒ 流式/原地模式，非分组填充
同会话不同签名 ⇒ CT 同字节 ≈0.95%(608)/1.18%(624)  # ≈随机×2.4，keystream 每次都变（强扩散）
CT[0:16] 含 26 bit 固定结构（§8.2）    # 唯一未解释的结构性异常
F 不是任何标准分组密码/哈希计数器      # §8.5
```

**未完成的部分**：`F` 的代码在 VM 字节码里（§6），而程序字节只在运行期存在。
因此**不能**给出可运行的 `build_ct(pt, kh)`。`scripts/mssdk_vm_repro.py` 把能力分成三层，明确的接口 + 明确的阻断：

```python
# scripts/mssdk_vm_repro.py
KS20 = bytes.fromhex("050000002d4b4fca49750d433fb5ae2c226dcc56")

def build_envelope(ct, kh, var2, t21):      # 【已实现】3/3 逐字节复现原始 raw
    hdr = b"".join(((kh & 0xFFFFFFFF) ^ k).to_bytes(4, "little")
                   for k in [LE32(KS20[i:i+4]) for i in range(0, 20, 4)])   # hdr20
    return hdr + var2 + b"\x01\x02" + ct + t21

def build_ks(seed, length):                 # 【阻断】keystream 在 VM 字节码里
    raise VmBytecodeUnavailable("needs H2/H3 program trace")

def build_ct(pt, kh, extra=b""):            # 【阻断】F(PT, 每签输入) 在 VM 字节码里
    raise VmBytecodeUnavailable("needs H2/H3 program trace")
```

实测：`python scripts/mssdk_vm_repro.py --pairs` → **envelope 回放 3/3 逐字节等于原始 653B raw**（r17/r18/r19），`--check` → CT 复现 0/3 并打印解锁清单。

**关于 26 bit 异常的候选解释（未证）**：(a) CT 前 16 B 是 f1 常量字段在固定 mask 下的一次加密结果，掩码仅在某些 bit 上恒定；(b) VM 密码的第一块用固定 IV/固定状态初始化，请求熵从第二块才进入；(c) 前 16 B 由另一条（非流式）路径产生。
区分实验：H1+H2 拿到程序后，在 trace 里找对 CT 前 16 B 的写序列，看输入是常量还是 provider 输出。

---

## 10. 验证数字（本轮实测，可复跑）

| 指标 | 数值 | 命令 |
|------|------|------|
| raw 文件解析成功 | 495/495 | `scripts/mssdk_vm_verify.py` |
| unique CT | 225 | 同上 |
| 可配 PT 的样本 | **3**（r17/r18/r19） | 同上 / `scripts/medusa_keystream.py --pair` |
| CT 逐字节复现 | **0/3**（=0/218 任务口径） | `scripts/mssdk_vm_repro.py --check` |
| 信封组装回放 | **3/3** 逐字节等于原始 raw | `scripts/mssdk_vm_repro.py --pairs` |
| VM handler 定位 | 64/64 op | `scripts/mssdk_vm_decode.py` |
| 147 项表条目 | 147（64 主 + 63 子 + 20 meta） | `scripts/mssdk_vm_decode.py --json` |
| 派发 tail 定位 | 64 个 | `scripts/mssdk_vm_isa.py tails` |
| delta 仿真成功 | 55/64（同值 −0x1124BA0） | `scripts/mssdk_vm_isa.py tails` |
| 程序区静态引用 | 0 | `scripts/mssdk_vm_isa.py slots` + `scripts/mssdk_vm_xrefs.py adrp 0x3C137130` |
| 引擎直接调用者 | 31 | `scripts/mssdk_vm_xrefs.py callers 0x791ABB4` |

---

## 11. 动态验证 hook 方案（交给 lead；静态侧已无路）

机器可读版：**`binary_analysis/mssdk_vm_hook_plan.json`**；Frida 模板：**`scripts/mssdk_vm_hook_plan.js`**（只读：仅 `Interceptor.attach` + `Memory.read`，不改内存、不重放）。

| # | 目标 | 地址 / ABI | 预期 |
|---|------|------------|------|
| H1 | 运行期槽值 | 读 `0x3AA293E8…0x3AA29500`（初始化后，或第 2 次引擎进入时） | `[0x3AA293F0]`：若 = `0x33472048` → 活表 `0x3234D4A8`；若 = `0x33472BD8` → 活表 `0x3234E038`（147 项，与 ISA 吻合） |
| H2 | **程序字节** | 引擎入口 `0x791ABB4` onLeave，读 `[0x3AA29440]` 起 `0x8000` B；再在签名结束后重复 2 次并 diff | 非零字节（文件里是零填充）；两次 dump 的差异位置 = 自解码写回过的字 |
| H3 | **逐指令 trace** | hook 64 个 tail（扫描哨兵字节 `80 24 94 d2 40 bd be f2 60 d7 d3 f2 e0 eb ff f2`）；命中时 `x28`=当前 VM 字地址（`u32@x28`）、`x15`=handler 地址 | 一次签名的完整 `(pc, word, op, F1..F4, handler)` 流 = **可执行的 opcode 序列**，足以反虚拟化并复原密码 |
| H4 | handler 表核对 | 用 H1 得出的表基址 dump 147 项，`entry−0x4E8C` 与 `artifacts/mssdk_vm_isa_table.md` 对比 | 完全一致 ⇒ 表身份闭合 |
| H5 | CT/keystream 缓冲 | `0x79EA480`（608 B 分配器，`free_lr=0x791D38C`）；VM 返回点 `0x791D38C` | CT 是"原地写入该 buffer"还是"中间产物"；若中间产物，看它与 CT 的关系 |

纪律：一次签名一个采集；hook 在 VM 返回后立即关闭；不重放请求（同字节 ≤3 次）。

---

## 12. 未解清单（字段级）+ 下一步可执行清单

**未解（按重要性）**
1. VM 字节码程序（opcode 流）——`[0x3AA29440]` 运行期 BSS，静态不可得（§6）；**这是 CT 算法的唯一缺口**。
2. 运行期 `[0x3AA293F0]` 真值（决定活表 = `0x3234D4A8` 还是 `0x3234E038`）。
3. 9/64 个 tail 的 delta 未逐一仿真成功（不影响结论，值应同为 −0x1124BA0）。
4. 64 个 op 的**精确语义**：目前是「handler 地址 + 块内指令类指纹」（§4.2），完整语义表需要 H3 的 trace 配合（执行中观察 F 字段与结果）。
5. 26 bit 前缀结构（§8.2）的成因。
6. 218 对 `(PT,CT)` 验收样本不存在（§1），必须重采。

**下一步（可直接执行）**
1. 跑 H1（5 分钟）：读 8 个槽 → 定活表。
2. 跑 H2（10 分钟）：引擎入口 dump 程序区 ×3 → 有字节即可静态反汇编成 opcode 流；若无变化，直接进 H3。
3. 跑 H3（一次签名）：拿完整 trace → 用 §4 的 ISA 解码成伪代码，找 `CT[i] = ...` 的写序列与即时常量。
4. 用 `artifacts/mssdk_vm_pairs_scan.json` 的 3 对做首轮对拍；通过后再重采 200+ 对（PT buffer 分配点 `0x799E740`/`0x799E714`，raw 同场捕获，方式同 `capture/r19`）。
5. 如果 H3 的 trace 显示 password 输入来自 provider 输出（`0x79782A8` 256 B / `0x79DC338` 320 B / `0x797904C` 64 B / `0x79A3FE0` 32 B / `0x7979330` 256 B / `0x78CBC38` 解码的 146/260/32 B），把这些输出的实际字节一起落盘（它们是 key/IV/表的候选）。

---

## 13. 复跑与产物

```powershell
cd projects\douyin_41_0_0
..\..\.venv\Scripts\python.exe scripts\mssdk_vm_macho.py segs            # 段表/地址模型
..\..\.venv\Scripts\python.exe scripts\mssdk_vm_scan.py refs 0x3aa29000  # 槽数组 xref 全景
..\..\.venv\Scripts\python.exe scripts\mssdk_vm_xrefs.py callers 0x791abb4
..\..\.venv\Scripts\python.exe scripts\mssdk_vm_isa.py tails|tables|slots|const|decode|struct
..\..\.venv\Scripts\python.exe scripts\mssdk_vm_decode.py [--json|--md|--full 0x791f8a4]
..\..\.venv\Scripts\python.exe scripts\mssdk_vm_verify.py                # 样本/族/确定性/约束位
..\..\.venv\Scripts\python.exe scripts\mssdk_vm_probe.py                 # 中间缓冲/对拍实验
..\..\.venv\Scripts\python.exe scripts\mssdk_vm_repro.py --pairs         # 信封回放 3/3 + ks
..\..\.venv\Scripts\python.exe scripts\mssdk_vm_repro.py --check         # 验收：CT 复现 0/3 + 解锁清单
```

产物：
- `docs/static_k_mssdk_vm.md`（本文件）
- `scripts/mssdk_vm_{macho,scan,xrefs,isa,decode,verify,probe,repro}.py`、`scripts/mssdk_vm_hook_plan.js`
- `binary_analysis/mssdk_vm_struct.json`（引擎/循环/tail/表/槽/常量池/调用者）
- `binary_analysis/mssdk_vm_handlers.json`（147 项 handler + 指令指纹）
- `binary_analysis/mssdk_vm_hook_plan.json`（H1–H5）
- `artifacts/mssdk_vm_isa_table.md`（ISA 表）、`artifacts/mssdk_vm_verify.json`、`artifacts/mssdk_vm_pairs_scan.json`、`artifacts/mssdk_vm_repro.txt`（repro 输出快照）

## 14. 追加（task-19 续作）：medusa 主程序定位

task-18 的静态结论保留；task-19 用 lead 动态数据把 medusa 路径锁定在一个**静态 VM 程序**上，并解出 ISA/回调 ABI。详细见 `docs/static_k2_mssdk_medusa_vm.md`、`binary_analysis/mssdk_vm_medusa.json`、`artifacts/mssdk_vm_medusa_prog_disasm.txt`。

结论速览：
- medusa 引擎程序 = `0x2A2BF9D0`（__TEXT，18544 words / 0x121C0B，下一程序起点 0x2A2D1B90）。
- 32KB `[0x3AA29440]` 缓冲**不是** VM 程序（__bss 混合数据区，仅被 OLLVM 平坦化函数 0x792E204 读）。
- VM-CALL = `op22 sub16`，程序中 10 处（+0x3928/0x3D50/0x3F58/0x4050/0x425C/0x436C/0x7220/0x7420/0x7618/0x9D3C）。
- 8 步 native 链 ABI：x2=目标函数绝对地址、x0=对象/字符串指针、x1=常量 0xA061440A061440、x3=base+0x323711D0、sret=x8。
- 仍缺：真实 op 执行序（`scripts/mssdk_vm_ophook.js`）与 8 个 provider 的 sret 输出（`scripts/mssdk_vm_thunk_hook.js`），拿到后即可离线跑程序逐字节复现 CT。
