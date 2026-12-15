# TikTok TVM —— opcode 处理程序与代码块来源（离线反汇编侦察）

> 任务：为"离线仿真 TVM"提供 opcode 表素材。全程离线（未接触设备）。
> 依据：工作区 `CLAUDE.md`（证据优先、离线优先、结论标证据强度）；`docs/ARGUS_LIVE_CAPTURE_20261013.md` 第六/九/二十一节。
> 样本：`artifacts/vm_re/MusicallyCore`（545,603,280 B，md5 `a7c9a174d1e3f44211e43e979bb70f8f`，File 内 `LC_ENCRYPTION_INFO cryptid=0` = 已解密；
> 与 `artifacts/stage/swiftMetalIO.app/Frameworks/MusicallyCore.framework/MusicallyCore` 同源同尺寸）。
> 段表（`__TEXT` vmaddr=0）：`__TEXT` 0x0..0x17bc000 (r-x)、`__DATA` 0x17bc000..0xe450000 (vmsize 0xcc94000，**filesize 仅 0x2ab8000**)、
> `__BD_TEXT` 0xe450000..0x27500000 (420MB r-x)、`__LYNX__DATA`/`HTS_*`/`__MKSD_DATA`/`__LTC_DATA`/`__LINKEDIT`。
> **注意：`__DATA` 的 fileoff == vmaddr == 0x17bc000，故 `__DATA` 的 RVA == 文件偏移；`__BD_TEXT` 文件偏移 = RVA − 0xa1c8000。**

本文所有结论分三档标注：**[实测]**（文件字节/反汇编直接可见）、**[推断]**（有多条独立证据支撑但未闭环）、**[未知]**（无证据，不猜）。

---

## 0. 先说结论（TL;DR）

| 问题 | 结论 | 档位 |
|---|---|---|
| opcode 提取表达式 | `op = (*(u32*)(cursor)) & 0x3F`，cursor 每次 +4；另一路 `op2 = (*(u32*)cursor >> 6) & 0x3F` | **实测** |
| 分发表的基址来源 | 实例上下文 `ctx+0x740` 与 `ctx+0x960` 各一张 64 项表（共 208/216 个分发尾用它俩）；另有静态槽 `*(0x3960968/970/978/980)` | **实测** |
| 表项编码 | `handler = *(table + row + op*8) - frame_key`（`frame_key = [x29-0x58]`），行偏移 `row` 由 VM 状态经 MBA 混淆算出 | **实测** |
| 表能否静态还原 | **不能**：表基址取自实例堆对象 `ctx+0x740/0x960`（校正后结论），其值不在文件里；`row` 选择器与解码 `frame_key` 亦为运行期值 | **实测**（表达式）/ [推断]（ctx 归属） |
| 静态 handler 候选表 | `__DATA` 0x3960428 / 0x3960698 / 0x3966560 … 共 84 张、6–35 项，目标全在 0x25Exxxx 族 | **实测**（定位）/ [推断]（语义） |
| 代码块池坐标 | RVA 0x260D6748（fileoff 0x1befe748，`__BD_TEXT`）：`br` 尾跳小 thunk 池（实测 0x260D6748–0x260D677B 连续 12B/20B/20B）；r327 a2 片段全长 64B **唯一命中**于此 | **实测** |
| r327 "a2/a3 = VM 指令" | **需修正**：被钩的 0x25FFD170 是 once 门 getter（不读参数），a2/a3 是调用现场残留寄存器 | **实测** |
| f657 片段（rec0/rec2 a3） | 不在本地 432 个二进制中（尾部 0 命中）；其地址 0x1917cc3c0 跨 3 次启动**恒定**（非模块、非堆）⇒ 疑 dyld shared cache 系统库代码 | [推断] |

---

## 1. r327 数据集的 64B 片段提取与精确搜索

脚本：`scripts/tk_vm_frag_scan.py`；输出：`artifacts/vm_re/vm_frag_scan.json`。
数据源：`artifacts/r327_dataset.json`（9 entry × 每 entry 4 rec）+ `artifacts/r327_single_*.json`（6 文件，其中 3 个有 signs）。
共 14 个唯一小实参（≤128B）；用 capstone 逐条解码判定"代码/数据"。

### 1.1 唯一命中的代码片段（rec1/rec3 的 a2）

片段 hex（64B，16 条 arm64）：

```
e20300aa e00301aa 40001fd6 032040a9 020c40f9 01404039 e00308aa 60001fd6
020040f9 080840b9 010840f9 e00308aa 40001fd6 f44fbea9 fd7b01a9 f30300aa
```

精确搜索（全文件字节匹配）结果 —— **全库唯一 1 处**：

| 项 | 值 |
|---|---|
| 段 | `__BD_TEXT` |
| RVA | **0x260D6748** |
| 文件偏移 | **0x1BEFE748** |
| 段内偏移 | 0x17C86748 |
| 命中数 | 1（`mmap.find` 全长 64B 精确匹配） |

反汇编（`artifacts/vm_re/vm_key_disasm.txt` 第 1 区）：这是**小 thunk 池**中连续 3 个 thunk + 第 4 个的开头：

```
0x260d6748:  mov x2, x0 ; mov x0, x1 ; br x2                        ← thunk#1, 12B
0x260d6754:  ldp x3,x8,[x0] ; ldr x2,[x0,#0x18] ; ldrb w1,[x0,#0x10] ; mov x0,x8 ; br x3   ← thunk#2, 20B
0x260d6768:  ldr x2,[x0] ; ldr w8,[x0,#8] ; ldr x1,[x0,#0x10] ; mov x0,x8 ; br x2          ← thunk#3, 20B
0x260d677c:  stp x20,x19,[sp,#-0x20]! … blr x8 ; str x0,[x19,#0x20] ; … ret                ← 真函数, 48B
```

**要点**：三个 thunk 均以 `br` 结尾（尾跳），无 `ret`；64B 窗口恰好横跨 3 个 thunk 边界 ⇒ "64B 代码块"是**指针 + 固定 64B 读取**的捕获口径，不是 VM 的指令块本身。

### 1.2 未命中片段（rec0/rec2 的 a3）

片段 hex（64B）：

```
f657bda9 f44f01a9 fd7b02a9 fd830091 f40302aa f30301aa f50300aa 210200b4
68fe5dd3 1f5100f1 c1010054 08018e52 a86a6838 68022837 9f0e40f2 88fe44d3
```

- 全长 64B 精确匹配：**0 命中**。
- 子窗口 `b[4:]`、`b[8:]`、`b[16:]`、`b[24:]`、`b[32:]`（59/56/48/40/32B）全部 **0 命中**（尾部完全不在文件里）。
- 前 24B（`stp x22,x21,[sp,#-0x30]! / stp x20,x19,[sp,#0x10] / stp x29,x30,[sp,#0x20] / add x29,sp,#0x20 / mov x20,x2 / mov x19,x1 / mov x21,x0`）在 `__BD_TEXT` 有**大量**命中 ⇒ 该 7 指令序言是**生成器模板**（`__BD_TEXT` 内成百上千个函数共用同一序言），不构成归属证据。
- 扩大到本地 **432 个二进制**（`artifacts/stage/**`、`ipa/*_extract`、各 Frameworks：cycript/boringssl/crypto/TTFFmpeg/…）搜索：f657 **仍 0 命中**；而 e203 片段在 3 个变体包里都能命中（MusicallyCore 0x1befe748 / TikTokCore 0x1bee3748 / Ame4380 tar 0x1e66c548）⇒ e203 是**跨版本稳定代码**，f657 不是 App 模块代码。

### 1.3 该片段的来源地址（诚实结论）

r327 的 `rec0/rec2` 里 `x3 = 0x1917cc3c0`（宿主内存地址）。用每轮自身的 ASLR 基址（见 §2.2）换算：

| entry | 模块基址（实测反推） | x3 相对基址 |
|---|---|---|
| e0-e2 | 0x123518000 | 0x6e2b43c0（越界，> 模块尾 0x2a62e000） |
| e3-e5 | 0x121428000 | 0x703a43c0（越界） |
| e6-e8 | 0x120fe0000 | 0x707ec3c0（越界） |

但 x3 的**绝对值 0x1917cc3c0 在三轮不同 slide 下完全相同** ⇒ 既不是 App 模块（会随 slide 变）、也不是堆（同轮内 x0/x1 堆指针都在变）。
**[推断]**：这是同一 boot 内固定的 dyld shared cache（系统库）地址；该 64B 是某个系统函数序言 ⇒ **与 TVM 无关**，且离线无法比对（工作区没有 shared cache 镜像）。

---

## 2. 关键语义修正：0x25FFD170 不是"VM 步进"，是 once 门 getter

**实测**（`vm_key_disasm.txt` 第 6 区）：

```
0x25ffd170:  stp x20,x19,[sp,#-0x20]! ; stp x29,x30,[sp,#0x10] ; add x29,sp,#0x10
0x25ffd17c:  adrp x8,#0x3968000 ; add x8,x8,#0x768 ; ldarb w8,[x8]     ; once 标志 @0x3968768
0x25ffd188:  tbz  w8,#0,#0x25ffd1a0
0x25ffd18c:  adrp x0,#0x396a000 ; add x0,x0,#0x430                      ; 返回 &0x396a430
0x25ffd194:  ldp x29,x30,[sp,#0x10] ; ldp x20,x19,[sp],#0x20 ; ret
0x25ffd1a0:  … bl #0x274f716c(once 守卫) … bl #0x260c6f34(&0x396a430) … 回到 0x25ffd18c
```

- 函数体**从不读 x0–x3**，只做 once 门 + 返回 `&(RVA 0x396a430)` ⇒ 入参不对函数行为负责。
- `hookArx` 的记录语义（`hooks/tk_r311_findbuf.js` L156-162）是 `args[i] = hexOf(args[i].readByteArray(len))`，即**对寄存器值解引用读内存**；`ptrs[i]` 才是寄存器原值。
- 因此 r327 的 `a0/a1/a2/a3` = "**当时 x0/x1/x2/x3 指向的内存的快照**"，与 getter 参数无关；文档第六节"a2 = VM 指令"应修正为"调用现场**残留寄存器**所指内存"。
- 两个调用点（实测反汇编）：
  - `lr=0x260D6AD0`：thunk 池内 `0x260D6ABC: ldr x8,[x0]; blr x8; str x0,[x19,#8]`（**间接**调用，x8 来自 `[x0]`）。
  - `lr=0x26097B98`：大函数内 `0x26097B94: bl #0x25ffd170`（**直接**调用）。
- `x2` 在全部 9 entry（3 次启动）都等于 **0x1495ee748 → RVA 0x260D6748**（即 §1.1 的 thunk 池首地址，与本次唯一命中互相印证）⇒ 该地址被上游代码当作**静态常量**（不是每次分配的堆对象）持有。

**[推断]** 0x260D6748 = 一个被长期持有的静态 thunk（如"回调/描述符"），不是某个 opcode 的操作数。

---

## 3. 分发（dispatch）：opcode 提取表达式与 216 个分发点

### 3.1 主分发序列（实测，0x25FFC4E0）

```
0x25ffc4e0:  ldr  x9, [x19]            ; x9  = *x19            ← 字节码游标（指针的指针）
0x25ffc4e4:  ldr  w10, [x9, #4]!       ; w10 = *(x9+4); x9+=4  ← 取指：32-bit 字 + 游标自增
0x25ffc4e8:  str  x9, [x19]            ; 回写游标
0x25ffc4ec:  and  x9, x10, #0x3f       ; op = w10 & 0x3F       ← ★ opcode（低 6 bit）
0x25ffc4f0:  ldr  x10, [x20, #0x740]   ; 表基址 = ctx[+0x740]
0x25ffc4f4:  mov  x11, #0x400 ; movk x11,#4,lsl#16 ; movk x11,#0x104,lsl#32
0x25ffc500:  and  x11, x8, x11         ; 以下 0x14 条 = 行偏移 row 的 MBA（用 VM 状态 x8）
0x25ffc504:  mov  x12, #0x1040 ; movk x12,#0xa02,lsl#16 ; movk x12,#0x6040,lsl#32 ; movk x12,#0xa0,lsl#48
0x25ffc514:  orn  x8, x12, x8
0x25ffc518:  mov  x12, #0x1440 ; movk x12,#0xa06,lsl#16 ; movk x12,#0x6144,lsl#32 ; movk x12,#0xa0,lsl#48
0x25ffc528:  and  x8, x8, x12
0x25ffc52c:  add  x8, x8, x11
0x25ffc530:  mov  w11, #0x104 ; movk w11,#0x101,lsl#16 ; orr x8, x8, x11
0x25ffc53c:  mov  x11, #0x94ac ; movk…#0xf5d4,lsl#16 ; movk…#0x9ebb,lsl#32 ; movk…#0xff5f,lsl#48
0x25ffc54c:  eor  x8, x8, x11          ; row（含每处不同的 32-bit XOR key：此处 0x9ebbff5f94acf5d4）
0x25ffc550:  add  x8, x10, x8          ; 表基址 + row
0x25ffc554:  add  x8, x8, x9, lsl #3   ; + op*8                ← 8 字节表项
0x25ffc558:  ldr  x8, [x8]             ; raw = table[row + op]
0x25ffc55c:  ldur x9, [x29, #-0x58]    ; frame_key（栈上，函数级）
0x25ffc560:  sub  x8, x8, x9           ; handler = raw - frame_key   ← 表项编码
0x25ffc564:  br   x8                   ; 跳 handler
```

**opcode 提取表达式（最终答案）**：

```
cursor   : 由 x19 指向的指针给出；每条指令 `x9 = *(x19); w = *(u32*)(x9+4); x9 += 4; *(x19) = x9`
opcode   : `op = w & 0x3F`        （另一族用 `op2 = (w >> 6) & 0x3F`，见 §3.3）
table    : `T = *(u64*)(ctx + 0x740)` 或 `T = *(u64*)(ctx + 0x960)`
handler  : `h = *(u64*)(T + row + op*8) - *(u64*)(x29 - 0x58)`
```

`row` 是 VM 状态经 MBA（per-site 常量不同）算出的**行选择偏移** ⇒ 表是"多行 × 64 项"的**实例内表**，不是文件里的静态数组。

### 3.2 分发点普查（216 处，实测）

扫描法：全可执行段匹配尾形态 `add xD,{xT,xI},lsl#3` + `ldr xD,[xD]` + `sub` + `br xD`（`scripts/tk_vm_dispatch_census.py`）。

| 属性 | 数量 |
|---|---|
| 分发尾总数 | **216** |
| 索引 = `w & 0x3F`（bits[5:0]） | **208** |
| 索引 = `(w>>6) & 0x3F`（ubfx #6,#6，bits[11:6]） | **6** |
| 未判定 | 2 |
| 表源 = `ctx+0x740` | **105** |
| 表源 = `ctx+0x960` | **104** |
| 表源 = 静态槽 `*(0x3960968/970/978/980)` | 4（各 1） |
| 未判定 | 3 |

（逐点明细见 `artifacts/vm_re/vm_dispatch_class.json`；掩码窗口取分发尾前 40 条指令。）

**双内核结构（实测 + 强推断）**——按地址聚类：**两个内核各 108 个分发尾，完全对称**。

| 内核 | 地址范围 | 分发尾 | 主表（104 处） | 次级分发（4 处） |
|---|---|---|---|---|
| **Core-A** | 0x25FF3FC8 – 0x25FFCD7C | **108** | `*(ctx+0x740)`，索引 bits[5:0] | 索引 bits[11:6]，表源 2 处未判定 / `*(0x3960968及邻槽)` |
| **Core-B** | 0x25E47194 – 0x25E4FFC8 | **108** | `*(ctx+0x960)`，索引 bits[5:0] | 索引 bits[11:6]，表源 `*(0x3960968/970/978/980)` |

即 `0x25FFxxxx` 与 `0x25E4xxxx` 是**两份镜像解释器**（各 104 个内联分发点 + 4 个次级分发），各自一张 64 项实例表。
次级分发（6 处 `bits[11:6]`）的表基址取自静态槽 `*(0x3960968/0x3960970/0x3960978)`（在文件里是**非零**指针，见 §4.2(b)）。

取样证据（Core-A 0x25FFC4E0 见 §3.1；Core-B 两型）：

```
# Core-B 型1：fetch+自增，op=bits[5:0]，表=ctx+0x960
0x25e471d0: ldr x8,[x19] ; ldr w9,[x8,#4]! ; str w10,[x26] ; str x8,[x19]
0x25e471e0: and x8,x9,#0x3f ; ldr x9,[x20,#0x960] ; mov w10,#0x104 ; movk w10,#0x101,lsl#16
0x25e471f0: orr x10,x22,x10 ; eor x10,x10,x6 ; add x9,x9,x10
0x25e471fc: add x8,x9,x8,lsl#3 ; ldr x8,[x8] ; ldur x9,[x29,#-0x58] ; sub x8,x8,x9 ; br x8

# Core-B 型2：取指不自增，op=bits[11:6]，表=*(0x3960968)
0x25e4716c: ldr x8,[x19] ; ldr w27,[x8] ; ubfx x8,x27,#6,#6
0x25e47178: adrp x9,#0x3960000 ; ldr x9,[x9,#0x968] ; … row MBA（XOR key 0x9ebbff5f4814f48e）…
0x25e47194: add x8,x9,x8,lsl#3 ; ldr x8,[x8] ; ldur x9,[x29,#-0x58] ; sub x8,x8,-x9… br x8
```

---

## 4. 表结构扫描（0x260D733C 与 0x25FFD170 邻域）

### 4.1 邻域实测

| 邻域 | 发现 |
|---|---|
| 0x25FFD170 ±0x1000 | `adrp→` 数据引用命中的**指针数组**：`0x18a2eb8`、`0x189d3b8`、`0x189d400`、`0x3968768`（once 标志所在对象）、`0x396a430`（getter 返回值） |
| 0x260D733C ±0x1000（按指令边界线性扫描） | `0x18b2030`（4 个 `__BD_TEXT` 指针：0x260d4c8c/0x260d45dc/0x260d45c8/0x260d47f0）、常量桩源 `0x18b2e28 / 0x18b2ed0 / 0x18b2f80`（0x28–0x38B 常量对象，首字段指向同区 `0x18b2e58` 等） |

### 4.2 三类候选表（地址 + 长度 + 指针分布）

**(a) `ctx+0x740` / `ctx+0x960` 实例表（首要候选；表本体不在文件里，槽位归属已由姊妹专题校正）**
- 实测（§3.1）：分发尾从 `[x20+0x740]`（Core-A）/ `[x20+0x960]`（Core-B）取表基址，再 `+row+op*8`、`-frame_key`。
- **校正（姊妹专题 `VM_CTX_MAP.md` §12 的硬约束）**：旧文档"VM 上下文 = base+0x3970000（x20 实测）"这一读法**不成立**：
  - 坐标核对：`0x3970740` = `__DATA.LazyRegData`（vmaddr 0x396e2a8，size 0x9580，1196 条 ×0x20）**记录 292 的第 4 字段**；`0x3970960` = 记录 309 的第 4 字段；该列是**恒零列**（镜像值 0，采样 6949 样本 + 48 轮 delta：无任何运行期填充、该页从未出现在 delta 中）。
  - 因此"文件为 0 ⇒ 运行期填充"应**撤回**：这两个地址不是表指针槽，而是 LazyRegData 的零列；**若实例表确由 `ctx+0x740/0x960` 读取，则 ctx ≠ base+0x3970000**（更可能是堆对象；旁证 `VM_PROGRESS.md` R231：签名核入口 x0 = ctx = 0x282e4db20 堆地址）。
- 本文档保留的**不变**部分：`handler = *(*(ctx+0x740 或 0x960) + row + op*8) - frame_key` 这一**取值表达式**（实测反汇编），以及 8 字节表项 / 64 项宽度 / 索引位与编码方式。
- **仍缺**：堆 ctx 上 `+0x740`/`+0x960` 两槽的**实际值**（即表基址）⇒ 见 §6 缺口 1。

**(b) 静态 handler 表族（可离线使用，0x396/0x397 区）**
- 在 `__DATA` [0x3960000, 0x3979000) 区间共 **84 张**指针表，长度 6–35 项，全部 8 字节表项（含 `0x3960428`(30) / `0x3960698`(26) / `0x3966560`(35) / `0x39667c0`(12) …）。
- 指针分布（实测，样本 1189 个指针）：**全部落 `__BD_TEXT`**；按 1MB 桶：0x25E 区 310（26.1%）、0x260 区 299（25.1%）、0x25F 区 103、0xe4/0xe5/0xef 区约 166。例：`0x3966560`(35 项) = `0x25e73e90, 0x25e1e328, 0x25e73e94, 0x25e1f298, 0x25e33734, 0x25e45714, …`，目标都是小函数/尾跳 thunk 开头（`stp …` 序言或 `b #…`）。
- **[推断]** 这些是 `__BD_TEXT` 处理器体的**静态登记表**（"code 块/方法表"），是"opcode→handler 表"最接近的静态形态；但**不等于**实例表（实例表基址在堆 ctx 的 `+0x740/+0x960`，见 §4.2(a)），二者对齐仍需运行期取值比对。
- 另有静态槽 `0x3960960/0x3960968/0x3960970/0x3960978/0x3960980` 分别指向 `0x1ff50a0 / 0x1ff52a0 / 0x1ff54a0 / 0x1ff54e8 / 0x1ff4fa0`，这些是**0x50 字节步长的元数据记录表**（记录内含 {u32 id, u32 n, u32 size, u64 __TEXT 代码指针×2}；`__TEXT` 指针如 0x3eecf79/0x3fd858d 属低地址元数据），服务于 `bits[11:6]` 次级分发；**不是 64 项 handler 表**。

**(c) 9×u64（0x48 步长）描述符记录族（0x25FFD170 邻域）**
- `0x189d3b8`、`0x189d400`、`0x18a2eb8`、`0x18a0000…`、`0x18b18c8…`：步长 **0x48 (9×8B)**，字段模式 `{thunkA, thunkB, 共享helper, thunkC, 共享helper, 共享helper, thunkD, 0, 0}`。
- 在 [0x1880000, 0x18c0000) 区间按该模式计数得 **≥980 条**记录（含少量误检，量级可靠）。
- 每族固定出现的共享实现：`0x2606bf1c`、`0x2606c358`、`0x25fd245c`；族内局部标签如 `0x25ffd1e4/0x25ffd1e8`（与 0x25FFD170 同函数族）。
- **[推断]** 这是 Core-A `0x25FFxxxx` 的"处理器/闭包描述符"登记表（每个记录绑定一对相邻 label + 共享实现），是"操作码 → 处理程序"的**配置面**候选（区别于 (a) 的运行期跳转表）。

**(d) 巨型地址表 0x3977828（实测结构，语义未定）**
- 起点 RVA 0x3977828（`__DATA`，fileoff 同值），连续 **380,751 个 u64**，**4 字节对齐比例 = 1.0000**。
- 取值分布：95.5% ∈ [0xe450000, 0x20000000)（`__BD_TEXT` 前段）、3.8% ∈ [0x25000000, 0x27500000)（`__BD_TEXT` 后段）；最大 0x2745f8b4。
- 相邻步长：96.4% 递增（小步长样本 356,617 个，**中位 +132B，p90 +940B**）⇒ 像"代码块/标签地址的密集枚举"；但**存在 18,702 处 >1MB 跳变**（在 0xe48xxxx 与 0x25c/0x26dxxxxx 两池间来回），故**非全局单调**。
- **重要反面**：**0x260D6748（本任务命中的 thunk 池）不在该表内**（表覆盖 0xe480d20…0x2745f8b4 但**跳过**该区）。
- **[未知]** 精确语义（块起始表 / 标签表 / 重定位类表）未定，**不可**当"全局块索引"直接使用；如需建"PC→块"映射，应改用 §5 的池内实际反汇编边界 + 本表分段统计（中位块长 ~132B）交叉验证。

### 4.3 相邻结论：计算跳转蹦床（0x260D733C，实测）

```
0x260d733c:  mov x5, x30        ; x5 = LR（bl 之后的返回地址）
0x260d7340:  add x5, x5, x0     ; LR += x0（x0 = 相对偏移，调用方算好）
0x260d7344:  mov x30, x5
0x260d7348:  ret                ; 间接跳转到任意地址
```

= 混淆的**计算跳转**原语；紧随其后 `0x260D7350/0x260D739C/0x260D73C0` 是常量初始化桩（从 `0x18b2e28 / 0x18b2ed0 / 0x18b2f80` 拷 0x28–0x38B 到 `[x0]`）。

---

## 5. 代码块池坐标（汇总）

| 池 | 坐标 | 内容 | 证据 |
|---|---|---|---|
| **thunk 池（主）** | `__BD_TEXT`，唯一命中点 **0x260D6748**（fileoff 0x1befe748）；邻域实测 0x260D6748–0x260D677B 连续 3 个 `br` 尾跳 thunk（12B/20B/20B，无填充） | 小 thunk（`mov x2,x0; mov x0,x1; br x2` 型转发/闭包调用器） | 实测反汇编 + 全长精确匹配 |
| 同族 thunk 区（次） | `__BD_TEXT` 0x260D6ABC（`ldr x8,[x0]; blr x8` = 调用点1 所在 thunk）、0x260D733C（`LR+=x0; ret` 计算跳转）、0x260D7350+ 常量桩 | 12–0x38B 小桩连续排布 | 实测反汇编 |
| 镜像 thunk/处理器区 | `__BD_TEXT` 0x25E471FC–0x25E4FFC8（Core-B）、0x25FF4030–0x25FFCD7C（Core-A） | 各 104 个内联分发点 + 处理器体 | 216 分发尾普查 |
| 处理器元数据（静态） | `__DATA` [0x3960000, 0x3978000) 共 84 张表（6–35 项，全指向 `__BD_TEXT`） | 静态 handler 登记候选 | 指针表扫描 |
| 处理器描述符（9×u64） | `__DATA` 0x1880000–0x18c0000（≥980 条，步长 0x48；如 0x189d3b8/0x18a2eb8） | `{thunkA…thunkD + 共享 helper}` | 指针表扫描 |
| 地址表（巨型，语义未定） | `__DATA` **0x3977828**（380,751 × u64，4B 对齐，96.4% 递增，中位步长 132B；**不含** 0x260D6748） | 疑似"代码块/标签地址枚举" | 指针表扫描（[未知] 语义） |
| 实例表指针槽 | **堆 ctx 对象**的 +0x740（Core-A）/ +0x960（Core-B）（**不是** base+0x3970000，见 §4.2(a) 校正） | 64 项 handler 表基址（编码表） | 实测取值表达式；槽值未取 |
| 字节码本体 | 运行期（x19 指游标；32-bit 字流） | `op = w & 0x3F` | 实测 |

---

## 6. 对"离线仿真 TVM"的可执行结论与缺口

**可直接用的素材**
1. opcode 位域与取指语义（§3.1，实测）：`op = (*(u32*)cursor) & 0x3F`，游标 +4；次级 `(w>>6)&0x3F`。
2. 双内核拓扑（Core-A/B）+ 216 个分发点坐标（`artifacts/vm_re/vm_dispatch_census.json`）。
3. 处理器候选取值集：`__DATA` 84 张静态表 + 980+ 条 9×u64 描述符（可先按它们枚举候选 handler 集合，验证覆盖率）；
   块长先验：0x3977828 地址表的小步长中位 132B / p90 940B（仅作切块参考，表语义未定）。

**当前硬缺口（未闭环，无证据不猜）**
1. **实例表内容**：`ctx`（堆对象，非 base+0x3970000，见 §4.2(a)）的 `+0x740` / `+0x960` 两个槽值、`row` 选择器与 `frame_key`（`[x29-0x58]`）都未取到。最小补证动作 = 任一窗口内在分发点或签名核入口抓一次 ctx 指针，读 `[ctx+0x740]`、`[ctx+0x960]` 两槽，再回读两处指针的 64×8B（1 次指针 + 2 次 512B 纯读取，不改内存、不挂钩）。
2. **字节码本体来源**：游标 `x19` 指向的缓冲区尚无静态坐标（r322 观测到写目标在签名线程栈 sp+0x320；栈上瞬态）。
3. **Core-A/B 的分工**（哪个是"主"解释器）与 handler 语义分类，需要 handler 体逐个反汇编（216 处，可按 §5 坐标批量做）。
4. f657 片段归属（系统库 vs 运行期生成）只能靠 shared cache 镜像或运行期 `whereIs` 解决；已判定**与 TVM 无关**，可不投入。

**建议下一步（按性价比）**
1. 离线：批量反汇编 216 个分发点所在的 4KB 页，按"表源寄存器/索引位"聚类，产出 handler 体清单与共享 helper 图（纯离线，可立即做）。
2. 离线：以 0x260D6748 为锚点做**边界可靠**的块扫描（用 `br/ret` 结尾 + 已知入口对齐，避免 4B 起点的假边界），统计 thunk 池的真实块长分布，与 84 张静态表/980 条描述符做覆盖交叉验证。
3. 运行期（需另行授权，非本任务范围）：读 `ctx+0x740/0x960` 两槽 + 表体 ⇒ 直接得到 opcode→handler 明文映射，一步闭环。

---

## 7. 复现与产物

| 产物 | 说明 |
|---|---|
| `scripts/tk_vm_macho.py` | Mach-O 段表解析 / RVA↔文件偏移（所有脚本共用） |
| `scripts/tk_vm_frag_scan.py` | r327 片段提取 + 分类 + 全库精确搜索 → `artifacts/vm_re/vm_frag_scan.json` |
| `scripts/tk_vm_dispatch_scan.py` | 分发惯用法 + `__DATA` 指针表扫描 → `vm_dispatch_scan.json` |
| `scripts/tk_vm_dispatch_census.py` | 216 分发尾普查（按段迭代，含 ctx+0x740 读取点） → `vm_dispatch_census.json` |
| `scripts/tk_vm_dispatch_ctx.py` | 逐分发点回溯表源/掩码 → `vm_dispatch_ctx.json` |
| `scripts/tk_vm_dispatch_focus.py` | 表索引读取点、分发点完整窗口 → `vm_dispatch_focus.json` |
| `scripts/tk_vm_pool_and_refs.py` | thunk 池刻画 + 邻域表引用 → `vm_pool_and_refs.json` |
| `scripts/tk_vm_dump_key.py` | 关键区域反汇编导出 → `artifacts/vm_re/vm_key_disasm.txt` |

运行环境：项目 `.venv`（capstone 5.0.7、numpy 2.5.1），全程离线、只读文件。

**采信边界**：本文所有"实测"档结论均可在上述脚本 + 二进制上复现（RVA/文件偏移已给出）；"推断"档不得直接用于仿真正确性判据；`row`/`frame_key`/表体的运行期取值**未取**，任何"opcode N = handler X"的断言在拿到 §6 缺口 1 之前都不成立。

---

## 8. 与姊妹专题的交叉（同目录并行任务）

`docs/vm/VM_CTX_MAP.md`（+ `scripts/tk_vm_ctx_map.py`、`artifacts/vm_re/ctx_correlation.json`、`vm_ctx_map.json`、`vm_tables.json`、`programs.json`、`r327_reanalysis.json`、`vm_constants.json`、`listings/`）由**并行任务**产出，与本专题共用 `artifacts/vm_re/`。

两专题的接口（已互相对齐）：

| 议题 | 本专题（opcode/handler） | 姊妹专题（ctx/相关性） | 合并结论 |
|---|---|---|---|
| base+0x3970000 是什么 | 曾据旧文档当作 VM ctx | 实测 = `__DATA.LazyRegData` 静态窗口（镜像+基址，恒零列） | **本文 §4.2(a) 已按姊妹证据校正**：ctx ≠ base+0x3970000 |
| 0x3970740 / 0x3970960 | 曾当作表指针槽（文件 0） | = LazyRegData 记录 292/309 的零列 | **撤回"运行期填充"表述**；槽位在堆 ctx 上 |
| 静态 `__data` 邻域 | 0x3960428/0x3960698/0x3966560… 表族、静态槽 0x396096x | M1 计数器 0x3967c28/0x396b110/0x396b114 | 同一 `__data` 邻域；`LazyRegData` 止于 0x3977828 = 本文巨型地址表起点 |
| 巨型地址表 0x3977828 | 380,751×u64、4B 对齐、96.4% 递增、**非全局单调**、不含 0x260D6748 | 姊妹文档引用的"全 `__BD_TEXT` 单调"为本文**已修正前的旧表述** | 以本文 §4.2(d) 校正版为准 |

本文不改动、不覆盖姊妹专题的任何产物；`artifacts/vm_re/README.md` 已列出两专题文件清单。
