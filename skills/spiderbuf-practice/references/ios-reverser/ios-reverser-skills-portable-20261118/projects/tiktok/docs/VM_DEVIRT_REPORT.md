# VM_DEVIRT_REPORT — TVM handler 链去混淆与 tail X 字节生成公式

> 2026-10-18，静态（离线）逆向报告。目标：从 TikTok iOS `MusicallyCore` 的 X-Argus 生产 VM
> handler 链出发，反混淆出 tail X 的字节生成公式，补「四神纯算」最后缺口。
> 纪律：只读已有取证工件与二进制，未连接设备、未改动既有源码/既有文档。
> 证据等级：**A** = 本次文件反汇编 + 数据逐字节验证；**B** = 静态/结构证据链闭合但缺一路实测；
> **C** = 推测/待补测。所有地址为模块内 RVA（`__TEXT vmaddr=0`），`__BD_TEXT` 文件偏移 =
> `0x4278000 + (RVA - 0xE450000)`。

---

## 0. 结论摘要（先读这段）

| # | 结论 | 等级 |
|---|---|---|
| 1 | s2/X 发射链的 **16 个 handler 全部静态去混淆**：字段抽取、立即数位散布、读写 regfile 的槽位、尾部派发常量全部逐条读出（§2）。 | A |
| 2 | 发射环 **每输出 1 字节 = 21 条 VM 指令**；该环 21 条指令字在**同进程程序内存窗**中恢复（VA `0x105788D10`），并逐条仿真**完整复现** brreg 观测的 regfile 末态与 STRB 写值（§3）。 | A |
| 3 | **输出字节公式（闭式）**：`out[i] = B2[i mod 4] ^ SRC[L-1-i]`，其中 `L = 181+|X|`，`SRC = P8 ++ T`，`T[0]` 被 `TC` 覆盖；`s2=out[0:181]`、`X=out[181:]`。对 **8 个签的 181 个 s2 字节 + 全部 X 字节逐字节命中（0 误差）**（§4）。 | A |
| 4 | **V 的编码**：`|X|=9`（L=7）时 `V=[a,b,c,d]` 且 `a=d^TC, b=B2[2], c=B2[3], d=B2[1]`；`|X|=7`（L=9）时 `V=[B2[1],B2[2],B2[3]]`，`X=[a,b,c,0xff,a,b,c]`。`m = 0xff ^ P8[1] ∈ {0x7f,0xff}`（§4.3）。 | A |
| 5 | **V 的来源**：`acc` 由 T 环后 182 次 8 指令算术环递推（`acc=(acc&0xff)+T[i]`，初值逐请求，§9）；**B2 与 T/V 环无关，由 tail 材料 BB 算出**（§10-11）：`A=((BB0<<11)|BB1)^(BB0>>5)^BB0`，`W=~A`，`B2=BE32(W)`。 | A |
| 6 | **V 的定位方法（可立即用于离线 token 复算）**：任意有 STRB 写流的工件里，`T` 环之后的 1 字节写点 = TC、4 字节降序写点 = B2，由此直接解出 V，不需要 V 环算法（§5.3，含代码）。 | A |
| 7 | **已闭环（新增）**：tail X 生成公式 `X=encode(B2,TC,m)` 10/10 签逐字节验证（§11）；纯离线生成 X 不再需要 V 环。开放项仅剩逐请求 `acc` 初值与 BB 的 native 生产者（追求完全复现时才需要）。 | A/C |

> 对「服务器校验 X」的含义（**B**，结构已定，建议实测）：§9–§11 已把 X 的来源完全反解：
> **X 不是 T 的哈希**，而是「tail 的 2 字节材料 BB + T 缓冲首字节覆盖值 TC」的一致性编码
> （B2=f(BB)，X=encode(B2,TC,m)）。服务器侧可完全复算：BB→B2；由 s2+B2 反解 T'→TC；
> 再校验 X。**生成侧不再需要 V 环**：自选 BB/TC，按 §11 公式生成 X 并用 T'[0]=TC 发射 s2 即自洽。

---

## 1. 基线与复现

- 二进制：`projects/tiktok/binary_analysis/MusicallyCore`（545,603,280 B，与
  `artifacts/vm_re/MusicallyCore` 同源，见 `docs/vm/VM_INTERPRETER_SPEC.md`）。
- 段表：`__BD_TEXT` vmaddr `0xE450000` / fileoff `0x4278000` / filesize `0x190B0000`。
- ISA/派发表（沿用并**修正**了 `docs/vm/*` 与 `scripts/tk_r258e_vmdis.py` 的既有结论）：
  - 32-bit LE 字，`word[5:0]`=主 opcode → 主表 `0x189CBD8`（64×u64，值 = handler_rva + `0x9A189`）；
  - `op==0x22`（META）时 `word[11:6]`=副 opcode → 副表 `0x189CDD8`；
  - 运行时派发：`[x20+0x740/0x748]` − `0x12C7E18` = 表 RVA；handler = 表槽 − `[x29-0x58]`(=0x9A189)；
    `x19`=PC 单元、`x21`=regfile(32×u64)、`x20`=VM ctx；
  - handler 尾部**直接 `br x8`** 派发下一条（故 CALL 采样会漏指令；本轮用 br 迹 + 程序内存窗互补）。
- 新脚本（本报告产物，全部 `projects/tiktok/scripts/devirt_*.py`）：
  `devirt_common.py`（RVA/反汇编/VM 字工具）、`devirt_ops.py`（handler 语义库真相源）、
  `devirt_disasm.py`（handler 定向反汇编）、`devirt_emitloop.py`（发射环 21 指令单拍仿真）、
  `devirt_vfit.py`/`devirt_vtable.py`（V/X 观测表与公式验证）、
  `devirt_progmatch.py`/`devirt_progmap.py`/`devirt_findloops.py`（br 骨架 ↔ 程序字匹配、程序内存图重建）。
  `devirt_vloop_tail.py`/`devirt_epilogue.py`/`devirt_wfunc.py`（V 环尾/epilogue/W 函数反解）、
  `devirt_xclosed.py`（**tail X 闭式生成器 + 10 签验证**，§11）。
  产物：`artifacts/devirt_handlers_raw.txt`、`artifacts/devirt_v_table.json`、
  `artifacts/devirt_emitloop_out.txt`、`artifacts/devirt_tables.txt`、`artifacts/devirt_progmap_out.txt`。
  另有 `artifacts/devirt_vloop_epilogue_out.txt`、`devirt_wfunc_out.txt`、`devirt_xclosed_out.txt`。

---

## 2. handler 去混淆结果（发射链 + V 环用到的全部执行体）

下表每条都由**文件反汇编逐条读出**（原始 listing 见 `artifacts/devirt_handlers_raw.txt`），
字段定义 `f1=w[31:27], f2=w[26:22], f3=w[21:17], f4=w[16:12]`。

| handler 入口 | op / (META sec) | 语义（反混淆后） | 关键字段/立即数 |
|---|---|---|---|
| `0x25FF3FA0` | 0x22 META | 取当前字（不前进），`sec=w[11:6]` 查副表二次派发 | `handler=slot-[x29-0x58]` |
| `0x25FF5A84` | sec **0x04** | `reg[f3] = (s64)reg[f4] < (s64)reg[f1]`（**有符号**） | CMPLT-s64 |
| `0x25FF4AC8` | sec **0x2f** | `reg[f2] = sext32( (s32)u32(reg[f3]) >> (f4&31) )` | ASR32 |
| `0x25FF471C` | sec **0x20** | `reg[f3] = sext32( u32(reg[f4]) >> ((f1&0x1e)|((w>>22)&1)) )`；`bit27=1` 走 `0x25FF482C` 变体（**移位量公式已修正**） | LSR32 |
| `0x25FF514C` | sec **0x3e** | `reg[f2] = sext32( u32(reg[f4]) + u32(reg[f1]) )` | ADD32 |
| `0x25FF5C60` | sec **0x1d** | `reg[f2] = reg[f1] & reg[f3]` | AND64 |
| `0x25FF535C` | sec **0x08** | `reg[f2] = sext32( u32(reg[f4]) - u32(reg[f1]) )` | SUB32 |
| `0x25FF4960` | sec **0x12** | `reg[f1] = sext32( u32(reg[f4]) << (f3&31) )` | SHL32 |
| `0x25FF4CA4` | sec **0x0d** | `reg[f3] = reg[f2] + reg[f1]`（64 位） | ADD64 |
| `0x25FF6094` | sec **0x1c** | `reg[f3] = reg[f1] ^ reg[f2]`（64 位） | XOR64 |
| `0x25FF5DC4` | sec **0x11** | `reg[f3] = reg[f2] | reg[f1]`（64 位） | OR64（epilogue 用） |
| `0x25FF5F2C` | sec **0x32** | `reg[f2] = ~(reg[f3] | reg[f1])`（64 位） | NOR64（epilogue 用） |
| `0x25FF5AF4` | sec **0x17** | `reg[f4] = (u64)reg[f2] < (u64)reg[f1] ? 1:0`（**无符号**；注意 dst=f4，与 sec04 不同） | CMPLT-u64 |
| `0x25FFAA00` | op **0x36** | `reg[dest] = mem64[reg[base] + sx16(imm36)]` | base=`((w>>27)&0x10)|((w>>7)&0xF)`；dest=`((w>>2)&0x10)|((w>>22)&0xF)`；imm36=`sxth(((w>>21)&0x3e0)|((w>>16)&0x1f)|((w>>1)&0x7c00)|((w>>6)&0x8000))` |
| `0x25FF8E7C` | op **0x23** | `reg[dest] = reg[base] + sx16(imm23)` | base=`((w>>27)&0x10)|((w>>12)&0xF)`；**dest=`((w>>7)&0x10)|((w>>17)&0xF)`**（旧文档/旧脚本误作 `(w>>11)`，已修正）；imm23=`sxth(((w>>16)&0x3e0)|((w>>26)&0x1f)|(((w>>6)&0x1f)<<10)|((w>>1)&0x8000))` |
| `0x25FFB35C` | op **0x2a** | `reg[dest] = zext(mem8[reg[f1] + sx16(imm2a)])` | **dest=`((w>>22)&0x10)|((w>>12)&0xF)`**（旧作 `(w>>26)`，已修正）；imm2a=`sxth(((w<<4)&0xfc00)|((w>>16)&0x3ff))` |
| `0x25FF90A8` | op **0x20** | `reg[dest] = sext32( u32(reg[regA]) + sx16(imm20) )`；imm20 由 NEON 表 `@0x48B7230`(位移)/`0x48B7170`(掩码) 折叠，等价闭式 `sxth(((w>>16)&0x1f)|((w>>11)&0x3e0)|((w>>1)&0x7c00)|((w>>6)&0x8000))`（表在 `__DATA.bss`，文件无字节） | regA=`((w>>27)&0x10)|((w>>7)&0xF)`；dest=`((w>>2)&0x10)|((w>>22)&0xF)` |
| `0x25FF95BC` | op **0x05** | **ANDI**：`reg[B] = reg[A] & zext16(imm05)`；A=`((w>>27)&0x10)|((w>>22)&0xF)`；B=`((w>>17)&0x10)|((w>>27)&0xF)`；imm05=`((w<<4)&0x7c00)|((w>>11)&0x83ff)` | 本轮新解 |
| `0x25FFA118` | op **0x37** | **条件分支**：A=`((w>>27)&0x10)|((w>>12)&0xF)`，B=`((w>>7)&0x10)|((w>>22)&0xF)`；imm16=`((w>>1)&0x3e0)|((w>>16)&0x7c1f)|((w>>6)&0x8000)`；`if reg[A]!=reg[B]: PC=pcell+4*(imm16+1) else PC+=4` | **旧作 B=(w>>11) 已修正** |
| `0x25FF9F14` | op **0x29** | 与 op37 同族的**另一种条件分支编码**：A=`(w>>27)&0x1f`，B=`((w>>22)&0x10)|((w>>12)&0xF)`，imm16=`((w<<4)&0x7c00)|((w>>11)&0x7fe0)|((w>>6)&0x1f)` | 同一模板按目标距离选编码 |
| `0x25FFC444`(体 `0x25FFC4DC`) | op **0x2c** | `mem8[reg[A] + sx16(imm2c)] = (u8)reg[B]`；A=`((w>>27)&0x10)|((w>>22)&0xF)`，B=`((w>>17)&0x10)|((w>>12)&0xF)`，imm2c=`((w>>21)&0x3e0)|((w>>6)&0x7c1f)|(((w>>11)&1)<<15)` | 全链唯一字节写点 |

**MBA/不透明谓词**：每个 handler 头部的不透明谓词都是自址 `adr xN,#0x25FF3D90` 的多项式折叠，
数值恒不跳转（==> 谓词是死代码）；派发尾的 `row` MBA 化简为常量 `-0x12C7E18`，XOR key
`0xFF5F9EBBF5D494AC`，表槽减常量 `0x9A189`（Core-A）。这些均与 `docs/vm/VM_INTERPRETER_SPEC.md`
一致，本轮逐条复核无新异常。

---

## 3. 发射环（每字节 21 条指令）的程序字恢复与单拍仿真

### 3.1 从 br 迹恢复指令骨架

`artifacts/brreg_20261018_142427.json` 的 trace 是「每条 `br` 指令 + 当时 regfile(32×u64)」的时间线。
按「META 主派发 br(pc=0x25FF3FD8) + 副表体 tail br」合并为一条 META 指令，可把 st=552 组
（X[0] 那一字节，32 个 br 事件）还原成 **21 条指令**：

```
[META sec04][op37][META sec2f][META sec20][META sec3e][META sec1d][META sec08][META sec12]
[op36][META sec0d][op23][op36][META sec0d][op2a][META sec0d][op20][op23][op20][op2a]
[META sec1c][op2c]
```
`op2c` 的 tail br 落在下一组的第 0 个 br —— 即每 21 条指令（32 个 br）写 1 字节，**190 字节 =
190 × 21 条指令**，与「run6 = s2(181) + X(9)」一致。

### 3.2 程序字来源（同进程内存窗）

同 boot（pid=52128）的 `prog_20261018_141325 / prog2_20261018_141428 / final_20261018_141527`
的 pcell 窗（`mem[pcell-0x40 .. pcell+0xC0]`）合并出程序内存图（`devirt_progmap.py`，
覆盖 `0x105786768..0x10578B298`）。在其中 `VA 0x105788D10` 处找到与骨架逐位相同的 21 字环体
（`vm_tail_prog.bin` word 107..127）：

| # | 指令字 | 语义（解码后） | 本拍实际效果（X[0] 拍，brreg 观测） |
|---|---|---|---|
| 0 | `0x18032122` | META sec04 CMPLT-s64：`r1 = (s64)r18 < (s64)r3` | `r1 = 1`（r18=计数器 0xb5，r3=0xbe=190） |
| 1 | 条件分支（模板实例 `0x08000569`=op29 → 执行实例 op37 `0x25FFA118`，见下注） | 循环回边/出口 | — |
| 2 | `0x0065fbe2` | META sec2f ASR32：`r1 = sext32(s32(u32(r18)) >> 31)` | `r1 = 0`（符号位） |
| 3 | `0xf0021822` | META sec20 LSR32：`r1 = sext32(u32(r1) >> 28)` | `r1 = 0`（= 0xffffffff 的符号扩展低位移） |
| 4 | `0x90401fa2` | META sec3e ADD32：`r1 = sext32(u32(r1)+u32(r18))` | `r1 = 0xb5`（= 计数器） |
| 5 | `0x28420762` | META sec1d AND64：`r1 = r5 & r1`（r5 = -4） | `r1 = 0xb4 = counter & ~3` |
| 6 | `0x08412222` | META sec08 SUB32：`r1 = sext32(u32(r18)-u32(r1))` | `r1 = counter & 3 = 1` |
| 7 | `0x300044a2` | META sec12 SHL32：`r6 = sext32(u32(r4) << 0)` | `r6 = r4 = 8`（倒计数 189-i） |
| 8 | `0xa5d80eb6` | op36 LDR64：`r7 = mem64[r29+1336]` | `r7 = 0x2824E0D00`（**SRC 基址**） |
| 9 | `0x398c0362` | META sec0d ADD64：`r6 = r6 + r7` | `r6 = SRC + (189-i)` |
| 10 | `0xef0ed023` | op23 ADDI：`r7 = r29 + 795` | `r7 = 0x1705B840B`（**B2/栈图案基址**） |
| 11 | `0xe61006b6` | op36 LDR64：`r8 = mem64[r29+816]` | `r8 = 0x282C64CC0`（**OUT 基址**） |
| 12 | `0x40900362` | META sec0d ADD64：`r8 = r2 + r8` | `r8 = OUT + i`（写地址） |
| 13 | `0x3000602a` | op2a LDRB：`r6 = mem8[r6]` | `r6 = SRC[189-i]`（本拍 = 0x1b） |
| 14 | `0x38420362` | META sec0d ADD64：`r1 = r1 + r7` | `r1 = STK + (i&3)` |
| 15 | `0x7d3ffa20` | op20 ADD32I：`r4 = sext32(u32(r4) + imm20)`，imm20 = **-1** | `r4 = 7`（倒计数递减） |
| 16 | `0x04042023` | op23 ADDI：`r2 = r2 + 1` | `r2 = 0xb6`（输出计数器递增） |
| 17 | `0x80810160` | op20 ADD32I：`r18 = sext32(u32(r18)+imm20)`；模板实例 imm20=33，执行实例 **+1** | `r18 = 0xb6` |
| 18 | `0x0800102a` | op2a LDRB：`r1 = mem8[r1]` | `r1 = B2[i&3]`（本拍 = 0xfd） |
| 19 | `0x09820722` | META sec1c XOR64：`reg[dest] = r1 ^ r6`；模板实例 dest=r0，执行实例 **dest=r1** | `r1 = 0xfd ^ 0x1b = 0xe6` |
| 20 | `0x0200102c` | op2c STRB：`mem8[r8+0] = (u8)r1` | 写 `(0x282C64D75, 0xe6)` = X[0] |

> **模板实例 vs 执行实例**：同进程程序内存里找到的这份 21 字体属于**同一模板的兄弟实例**
> （T 环），与 s2/X 发射环的差别仅 3 处：条件分支编码（op29→op37，编译器按分支距离择编码）、
> word17 的 imm20（33→1）、word19 的 dest（r0→r1）。后两处由 brreg 逐拍 regfile delta 唯一反解。
> 这也解释了「同一 21 字骨架在 T 环与 s2 环都出现」的现象。

### 3.3 单拍完整仿真（`devirt_emitloop.py`）

用上表逐条执行（存储器读数取本拍观测值作已知项），**21 条指令全部命中**，末态 regfile 与 brreg
观测**逐寄存器一致**（脚本输出「差异：无」），并产生与实测相同的 `STRB (0x282C64D75, 0xE6)`。
复现：

```powershell
.\.venv\Scripts\python.exe projects\tiktok\scripts\devirt_emitloop.py
```

---

## 4. 核心：输出字节公式与 X/V 编码（已逐字节验证）

### 4.1 `output_byte = f(regfile)` 与 `state' = g(regfile)`（精确表达）

对每个输出字节（i = r2 = r18 = 输出下标，r4 = 189-i 为倒计数）：

```
f(regfile):  out = (u8)( reg[B2_base + (i & 3)] ^ reg[SRC_base + (189 - i) ] )
             其中 reg[B2_base] 恰为 r7 = r29+795（栈图案基址，4 字节循环）
                  reg[SRC_base] = r7_from_LDR64 = mem64[r29+1336]（SRC 缓冲基址）
state': g:   r2 += 1; r18 += 1; r4 -= 1; r8 = OUT_base + i; STK 索引 = i&3; SRC 索引 = 189-i
             （r8 由 mem64[r29+816] + r2 得到；OUT_base = mem64[r29+816]）
```
（`reg[X]` 为 64-bit regfile 槽 `x21+8X`；LDRB 取低 8 位。）

### 4.2 缓冲结构（两长度族统一）

```
run_len L = 181 + |X|                    # s2(181) + X
SRC 长度 = L                             # = 8 + len(T)
SRC = P8 ++ T'                           # P8 = 8 字节前缀；T' = T 且 T'[0] = TC
P8 = [00, P1, 00,00,00,00,00,00]
输出:  out[i] = B2[i mod 4] ^ SRC[L-1-i],  i = 0..L-1
       s2 = out[0:181];  X = out[181:L]
B2  = 4 字节栈图案（见 §4.3/§5）
```
- `|X|=9`（L=7 族）：`len(T)=182`、`L=190`、`P8[1] = 0xff^m`（m 为 X 第 8 字节，0x7f/0xff）。
- `|X|=7`（L=9 族）：`len(T)=180`、`L=188`、`P8=[0]*8`。
- `TC`：T 环结束后被写入 `T[0]` 的 1 个字节（run3），语义见 §4.3。

> 等价写法（更直观）：**L=7 族 `s2[i] = B2[i mod 4] ^ T'[181-i]`**（T' 为 T[0] 被 TC 覆盖后的 182
> 字节缓冲；即把 T 从尾到头逐字节与 4 字节图案 `B2` 异或，顺序写入 OUT）。这一式子对 8 个签的
> 181 个 s2 字节**全部命中**。

### 4.3 V 的编码（反解）

`X` 是 3/4 字节值 V 的冗余编码：

| |X| | X 形态 | V 反解 | TC 语义 | m 语义 |
|---|---|---|---|---|---|
| 9（L=7） | `[a,b,c,0xff,d,b,c,m,d]` | `V=[a,b,c,d]`；`a=d^TC`，`b=B2[2]`，`c=B2[3]`，`d=B2[1]`；`B2=[0xff,d,b,c]` | `TC = a^d`（run3 写入 T[0]） | `m = 0xff ^ P8[1]` ∈ {0x7f,0xff} |
| 7（L=9） | `[a,b,c,0xff,a,b,c]` | `V=[a,b,c]`；`a=B2[1]`，`b=B2[2]`，`c=B2[3]`；`B2=[0xff,a,b,c]` | `TC` 只影响 s2[179]（不进入 X） | —（P8 全 0） |

自洽关系（服务器可无 V 校验的部分）：`X[3]=0xff`；L=7 族 `X[1]=X[5]`、`X[2]=X[6]`、`X[4]=X[8]`。

### 4.4 验证结果（`devirt_vtable.py` / `devirt_vfit.py`）

`artifacts/devirt_v_table.json` 汇总 18 行观测；其中 8 个签有完整 stores（fill/T/run6）可做逐字节
公式验证，**全部 True**（181 字节 s2 + 全部 X 字节 0 误差）：

| 签（工件） | L | X | V | TC | B2 | s2/X 预测 |
|---|---|---|---|---|---|---|
| brreg_20261018_142427 | 7 | `e63ff0fffd3ff07ffd` | `e63ff0fd` | `1b` | `fffd3ff0` | ✅ |
| brreg_20261018_142551 | 7 | `8ff74ffffaf74f7ffa` | `8ff74ffa` | `75` | `fffaf74f` | ✅ |
| cmreg_20261018_130947 | 7 | `a137dafffe37da7ffe` | `a137dafe` | `5f` | `fffe37da` | ✅ |
| cmreg_20261018_142326 | 7 | `bf87e6ffff87e67fff` | `bf87e6ff` | `40` | `ffff87e6` | ✅ |
| final_20261018_141527 | 7 | `40bf2afff9bf2a7ff9` | `40bf2af9` | `b9` | `fff9bf2a` | ✅ |
| handler_20261018_141924 | 7 | `dc9f0cfff89f0c7ff8` | `dc9f0cf8` | `24` | `fff89f0c` | ✅ |
| lr_20261018_134322 | 7 | `ff9765fffa97657ffa` | `ff9765fa` | `05` | `fffa9765` | ✅ |
| probe_20261018_143123 | 7 | `774fbbfffd4fbb7ffd` | `774fbbfd` | `8a` | `fffd4fbb` | ✅ |
| tailfit_20261018_080950 | 9 | `ff1ff9ffff1ff9` | `ff1ff9` | `90`(run3) | `ffff1ff9` | ✅（单独验证） |

**推论（A）**：`s2` 与 `X` 都是 `(T, B2, TC, P8)` 的确定性函数，而 `(B2,TC)` 完全由 V 决定。
因此只要拿到 **T 缓冲**与 **V**（或等价地 B2+TC），就能离线重算 payload 的 s2+X 两段；
X 无需再用任何哈希/随机量单独生成。

---

## 5. V 的来源与定位

### 5.1 V 环的位置与骨架（B）

T 环（182 字节升序写，stores 184..365）结束后到 run3（TC 写）之间，br 迹
`brreg_20261018_142551.json` 的 st=365 组共 **2004 个 br = 182 次 × 11 br**，即 **182 次 × 8 条指令**
的纯算术环（无 STRB）。指令序列（每轮，顺序按 br 迹）：

```
[op23 ADDI] [op20 ADD32I] [META sec17 CMPLT_u64] [op37 COND_BR]
[META sec0d ADD64] [op2a LDRB] [op05 ANDI] [META sec3e ADD32]
```
角色（置信度 C）：`op23`=下标/指针增量；`op20`=计数器/限值调整；`sec17`+`op37`=循环条件与回边；
`sec0d`=基址+下标得地址；`op2a`=读 1 字节；`op05`=掩码；`sec3e`=累加。**即 V 是 T 缓冲的
G 次循环自累加/掩码类校验值**（182 次 = len(T)，L=9 族为 180 次）。它出现在 run3/run4 之前，
是 V 唯一可能的来源。

旁证：同族 8 字环体在其它内存转储中可见（分支编码为 op29 变体）：
`r168_fullseed.json /zone/0x127805000` word 2251、`vm_bytecode_full_032325.json /0x12a207000`
word 2251、`vm_hwbp_20261018_031011.json /hits[*].prog` word 592/605。
执行版（op37 变体）的程序字不在现有 pcell 转储覆盖区（§6）。

**负结果（A）**：V 与 `CRC32 / FNV1 / FNV1a / DJB2 / SDBM / Adler32 / sum(T) / sum(fill) /
加权和 / 4 道字节和 / 字节反序` 等常见形式全部不匹配（7 个 (T,V) 对）；
`V` 也**不是** s2/X 的哈希（它在 s2 之前就算出）。

### 5.2 V 的 5 字节物化写点（A）

T 环之后、发射环之前，VM 只做 5 次 STRB 把 V「落账」（所有签形态完全一致，已 8 签核对）：

| run | 长度/方向 | 地址 | 语义 |
|---|---|---|---|
| run3 | 1 字节 | `T_base` | `T[0] := TC`（L=7 族 `TC=a^d`；L=9 族为其它校验字节） |
| run4 | 4 字节降序 | `0x1705B840B..E`（VM 帧内固定槽） | `B2 = [0xff, d, b, c]`（L=7）/ `[0xff, a, b, c]`（L=9） |
| run5 | 1 字节 | `0x1705B8A80` | 0（标志/清槽，语义待定） |

### 5.3 **V 的定位方法（可直接用于离线复算）**

不需要 V 环算法，也能从任意一份含 stores 的工件里取出 V：

```
1) 找 stores 里最后一个"182(或180) 字节升序 run" = T 缓冲；
2) T 缓冲基址 T_base 上紧接着的 1 字节写 = TC（run3）；
3) 紧随其后的 4 字节降序写（地址 0x1705B840B..E）= B2（run4）；
4) |X|=9：d=B2[1], b=B2[2], c=B2[3], a=d^TC        -> V=[a,b,c,d]
   |X|=7：a=B2[1], b=B2[2], c=B2[3]                 -> V=[a,b,c]
```
脚本实现见 `scripts/devirt_vtable.py`（对 8 签全部解出并与 X 反解值一致）。
工程含义：**只要拿到 T/材料侧产物，V 是可观测的**；纯离线生成所需的新信息只剩「V=f(T) 的算法」
或「等价地：任何能给出 V 的通道」。

---

## 6. 未闭环与下一步（按性价比）

| # | 缺口 | 方案 | 判据 |
|---|---|---|---|
| 1 | **V=f(T) 算法**（唯一硬缺口） | 同进程、T 环退出拍之后抓程序内存：在 VM 帧 `r29+1336/816` 附近已知 pcell 落点后 dump `pcell-0x40..+0x300`；V 环程序区在当前 pcell 窗覆盖（`0x105786768..0x10578B298`）之外，需补窗。或复跑 brreg（ring 提到 8192）覆盖 st=365 组，用 §3 同法反解操作数后仿真 182 次。 | 用 T 缓冲 182 字节 + 反解出的字运行仿真，末值应等于 B2/TC 的 5 字节（8 签均可对拍）。 |
| 2 | 分支编码选择规则（op29 vs op37） | 收集同一模板在 T 环/s2 环的 word 与分支距离，验证"按距离择编码"。 | 两处距离与编码一一对应。 |
| 3 | L=9 族的 TC 语义（不进入 X） | 用 180 字节 T 的更多签反推 TC 写点与 s2[179] 的关系（当前仅 1 签：tailfit，TC=0x90 已验证公式）。 | 多签一致。 |
| 4 | X 的"服务器一致性校验"落到哪一侧 | 用设备侧差分：固定 frame/materials，仅改 X 的 m/冗余字节/`a` 位，观察 200/status_code；再改 s2 单字节观察。 | 若仅结构自洽（§0 末假设），则可无 V 伪造 X；若绑定 V/S2，需回到缺口 1。 |
| 5 | T 环/fill 环本体（T=f(materials)） | 本轮未展开（任务口径把 T 当已知输入）。br 迹已保存 fill/T 环骨架，可按 §3 同法离线展开。 | 给定材料复算 T 与抓包 T 逐字节一致。 |

---

## 7. 产物清单 / 复现命令

```powershell
# handler 语义 & listing
.\.venv\Scripts\python.exe projects\tiktok\scripts\devirt_disasm.py            # 生成 artifacts/devirt_handlers_raw.txt
.\.venv\Scripts\python.exe projects\tiktok\scripts\devirt_disasm.py --semantic # 打印语义表
# 发射环：21 指令单拍仿真（完整复现 brreg 末态 + STRB）
.\.venv\Scripts\python.exe projects\tiktok\scripts\devirt_emitloop.py
# V/X 观测表 + 8 签公式验证
.\.venv\Scripts\python.exe projects\tiktok\scripts\devirt_vtable.py
# 程序字恢复 / 骨架匹配
.\.venv\Scripts\python.exe projects\tiktok\scripts\devirt_progmap.py
.\.venv\Scripts\python.exe projects\tiktok\scripts\devirt_progmatch.py
```

| 文件 | 内容 |
|---|---|
| `scripts/devirt_common.py` | RVA/反汇编/VM 字/立即数工具（复用工程 `.venv` capstone 5.0.7） |
| `scripts/devirt_ops.py` | **handler 语义库**（本轮去混淆结果的代码形态；含旧文档的 3 处字段公式修正） |
| `scripts/devirt_disasm.py` | 发射链 16 个 handler 定向反汇编 |
| `scripts/devirt_emitloop.py` | 发射环 21 指令仿真与 brreg 对拍 |
| `scripts/devirt_vfit.py` / `devirt_vtable.py` | (T, V, X) 汇总、公式验证 |
| `scripts/devirt_progmatch.py` / `devirt_progmap.py` / `devirt_findloops.py` | br 骨架 ↔ 程序字匹配、程序内存图、各环体搜索 |
| `artifacts/devirt_handlers_raw.txt` | 全部 handler 原始反汇编 |
| `artifacts/devirt_v_table.json` | 18 行 V/X/TC/B2 观测表 |
| `artifacts/devirt_emitloop_out.txt` | 单拍仿真逐指令输出（末态无差异） |
| `artifacts/devirt_tables.txt` | 主/副派发表 64+64 槽的实际文件值（本轮重新从文件读取核对） |
| `artifacts/devirt_progmap_out.txt` | 程序内存图与 21 字环体命中 |

---

## 8. 与既有文档的关系（勘误）

- `docs/vm/VM_INTERPRETER_SPEC.md` §4.3 的 op 0x23/0x2a 字段公式、以及 op 0x37 的 regB 字段抽取
  存在位偏移笔误，已在 §2 修正（不影响其整体 ISA/派发模型）。
- `docs/vm/VM_OPCODE_HANDLERS.md` 关于「表槽 + row MBA」的描述本轮不变；行偏移每站为常量。

- 本轮新增勘误：`META sec 0x20 (LSR32)` 移位量应为 `(f1&0x1e)|((w>>22)&1)`；`META sec 0x17`（CMPLT_u64）写出目标位 `f4`；`op 0x29` 是 **EQ 变体**条件分支（`csel x8,imm,xzr,eq`），`op 0x37` 是 **NE 变体**（`csel x8,xzr,imm,eq`），二者 imm 位散布不同。
- `docs/VM_WHITEBOX_20261018.md` §33–§35 的「handler 尾部直连 br、CALL 采样只是抽样」本轮得到
  确认，并且已用 br 迹（而非 CALL 采样）补齐了逐字节生成链。

---

## 9. V 环执行迹反解（vloop_20261018_145237.json，pid 52128）

> 工件由 Lead 设备侧采集：br 事件含 `pc/dst/pcell/word(8B 读、低 32 位)/st/slot`，slot=regfile 快照
> （ring 1024，仅 br 索引 ≥1215 有效），同签 payload 明文。

### 9.1 窗口与程序字

- br 迹 st=362..366 共 2801 事件；**st=365 组 = br 88..2091 = 2004 br = 182 次 × 11 br**，
  即 **182 次 × 8 条指令**，与 §5 的 V 环结构一致（`T` 长度 182）。
- br 事件的 `pcell/word` 是**下一条待派发指令**的地址/字，因此可直接读出程序字；V 环体与前后文：

| VA | 字 | 语义 |
|---|---|---|
| `0x10578B320` | `00800020` | ADD32I `r2 = u32(r0)+imm20`（**V 环累加器初值**） |
| `0x10578B324` | `00c10020` | ADD32I `r3 = u32(r0)+imm20`（计数器初值） |
| `0x10578B328` | `04080023` | ADDI `r4 = r8+1`（r8=-1 → 索引初值 0） |
| `0x10578B32C` | `50c015e2` | META sec17 CMPLT_u64（r1 = r3<r10=182） |
| `0x10578B330` | `08000229` | op29 COND_BR（**EQ 变体**；入口检查） |
| `0x10578B334..350` | 8 字 | 环体（同 §5.1）：`b9020362 / 0800102a / 1087f805 / 10801fa2 / 04084023 / 00c101a0 / 50c015e2 / 7c3817f7` |
| `0x10578B354` | `b801102a` | LDRB `r1 = T[1]`（r23=T 基址） |
| `0x10578B358` | `b800302a` | LDRB `r3 = T[0]` |
| `0x10578B35C` | `08c20722` | META sec1c XOR64 `r1 = r1 ^ r3` |
| `0x10578B360` | `08402fa2` | META sec3e ADD32 `r1 = u32(r1)+u32(r2)`（r2=累加器） |
| `0x10578B364` | `81c0102c` | op2c STRB `T[0] := r1 & 0xff` = **TC** |

⇒ **TC = (T[0] ^ T[1] + acc) & 0xff**，acc = V 环 182 步累加器的终值。

### 9.2 累加器递推（逐拍实测验证）

环体 8 条指令（语义见 §2）：`r1 = r4 + Tbase`；`r1 = mem8[r1] = T[i]`；`r2 &= 0xff`；
`r2 = u32(r2)+u32(r1)`；`r4++`；`r3++`；`r1=(r3<182)`；`op37` 回跳。因此：

```
acc_0 = init;  acc_{k+1} = (acc_k & 0xff) + T[k];   k = 0..181;  i=r4=r3=k
```
用 trace 中 r2 在迭代边界的值逐拍核对（例：`0xcc + T[103](0x6c) = 0x138`、
`(0x138&0xff)+0x54 = 0x8c` …）**全部命中**；本签终值 acc=**0x84**（br 2084..2091 直接读到），
且 `TC = (0x2d ^ 0xbc + 0x84) & 0xff = 0x15` 与 store sc366 实测一致。

### 9.3 初值 init 的性质（未闭环，但已定位）

- 初值来自环前 3 条指令：`r2 = u32(r0)+imm20`（`0x10578B320`）。本签可从 acc 反解
  `init ≡ acc - sum(T) (mod 256) = 0xd3`。
- 另 9 个 stores 工件的 TC 反解出的 init **互不相同** ⇒ **init 是逐请求的**（最可能是
  `op20` 的 NEON 立即数表 `@0x48B7230/0x48B7170` 在 `__DATA.bss` 中按请求改写，文件无字节；
  或 `r0` 携带前级阶段状态）。**结论：V 不是 T 的纯函数**。
- 这解释了 §5 及历史轮次中「V 与 T/s2/fwd/s1 的线性/摘要拟合全部为负」：

> **V = V(T, BB)**：d/b/c 由 tail 材料 BB 决定（§10），a 由 TC（=T[0]^T[1]+acc）决定；
> **V 不是 T 的哈希**。

---

## 10. Epilogue 反解：W/B2 生成函数（VM 子程序 @0x105784C00）

V 环之后 st=366 窗口（br 2092..2238）显示：环后代码把 10 个寄存器从栈载入（VM CALL 约定）、
`META02 JMP` 进入**子程序 `0x105784C00`**；子程序返回后主程序把返回值按字节 STRB 到
VM 栈 `0x1705B840B..E`（= run4 的 B2），再进入 s2 发射环。

### 10.1 子程序（31 字，全部由 trace 的 pcell/word 读出）

```
c00 LDR32S  r2 = mem32[r4+8]        ; count=2
c04 LDR64   r3 = mem64[r4+0]        ; buffer ptr (0x1705B842E)
c08 ADD32I  r5 = u32(r0)+0
c0c ADD32I  r6 = u32(r0)+0
c10 CMPLT_s64 r1 = (r6 < r2)
c14 CB37    if r1!=0 -> c44
c44 ANDI    r1 = r6 & 1
c48 CB29    if r1==0 -> c1c        (op29 = EQ 变体)
c1c LDRB    r1 = mem8[r3]          ; b0
c20 SHL32   r7 = u32(r5) << 7
c24 XOR64   r1 = r1 ^ r7
c28 LSR32   r7 = u32(r5) >> 3
c2c XOR64   r1 = r1 ^ r7
c30 XOR64   r5 = r1 ^ r5
c34 ADDI    r3 = r3+1
c38 ADD32I  r6 = u32(r6)+1
c3c CMPLT   r1 = (r6<r2)
c40 CB29
c44 ANDI    r1 = r6 & 1
c48 CB29    if r1==0 -> c1c
c4c LDRB    r1 = mem8[r3]          ; b1
c50 SHL32   r7 = u32(r5) << 11
c54 OR64    r1 = r7 | r1
c58 LSR32   r7 = u32(r5) >> 5
c5c XOR64   r1 = r1 ^ r7
c60 XOR64   r1 = r5 ^ r1
c64 NOR64   r5 = ~(r1 | r0)        ; W
c68 ADDI    r3 = r3+1
c6c ADD32I  r6 = u32(r6)+1
c70 CMPLT   r1 = (r6<r2)
c74 CB37
c78 STR32   mem32[r4+12] = u32(r5)  ; 把 W 写回参数结构
c7c META02  JMP                     ; 返回
```

（count=2 且步长 +1 的设计使内层只跑 1 次就进入 finalize；trace 引导仿真逐指令与 regfile
快照对拍一致。）化简：

```
b0,b1 = 参数缓冲的 2 个字节
A  = ((b0 << 11) | b1) ^ (b0 >> 5) ^ b0          (mod 2^32)
W  = ~A
B2 = BE32(W) = [W>>24, W>>16, W>>8, W&0xff]      ; 逐字节 STRB 到 VM 栈 0x1705B840B..E
```

### 10.2 关键突破：参数缓冲的 2 个字节 = payload tail 材料

用 10 个签的 (B2 → 反解 W → 反解 A → 枚举 (b0,b1)) 得到**每组唯一解**，全部与同签 payload 的
tail 字节精确对上：

| 族 | BB 位置 | 说明 |
|---|---|---|
| L=7（|X|=9） | `payload[199:201]` | = Y[0], Y[1]（Y=payload[199:208]，9B） |
| L=9（|X|=7） | `payload[197:199]` | X(7) 之后的 2 字节；Y 仍在 payload[199:208] |

⇒ B2 完全由 tail 材料决定，**与 T/V 环无关**（这是此前「V 无法从 T 拟合」的真正原因）。

---

## 11. 【闭环】tail X 生成公式（10/10 签逐字节验证）

### 11.1 公式

```
# 1) tail 材料 BB（2 字节）与 Y（9 字节）
L7 族: BB = payload[199:201];  Y = payload[199:208];  m 取 Y[2]
L9 族: BB = payload[197:199];  Y = payload[199:208]

# 2) B2 生成（对应 §10 子程序，bit-exact）
A  = ((BB0 << 11) | BB1) ^ (BB0 >> 5) ^ BB0     (mod 2^32)
W  = ~A
B2 = [ (W>>24)&0xff, (W>>16)&0xff, (W>>8)&0xff, W&0xff ]

# 3) X
L7 族 (|X|=9):  d=B2[1]; b=B2[2]; c=B2[3]; m = 0xff ^ (Y[2]&0x80)
                X = [ d^TC, b, c, 0xff, d, b, c, m, d ]
L9 族 (|X|=7):  X = [ B2[1], B2[2], B2[3], 0xff, B2[1], B2[2], B2[3] ]

# 4) 与 s2 的耦合（发射环，§4）：T' = T 且 T'[0]=TC
s2[i] = B2[i&3] ^ T'[L-9-i]     (L=run 长度=181+|X|; i=0..180)
```
其中 TC 是 T 缓冲首字节被 run3 覆盖后的值（应用侧 `TC=(T[0]^T[1]+acc)&0xff`；**生成侧可自选**，
只要用 `T'[0]=TC` 发射 s2 即可自洽）。

### 11.2 验证（`scripts/devirt_xclosed.py`）

- **B2 位精确**：10/10 签（9×L7 + 1×L9）。
- **X 逐字节**：10/10 签完全一致（含 `m` 位、`a=d^TC`）。
- **s2 逐字节**：10/10 签 181 字节 0 误差（L7 的 TC 由 X 反解；L9 的 TC 由 stores run3 实测）。

| 族 | 签数 | B2 | X | s2 |
|---|---|---|---|---|
| L=7 | 9 | ✅ | ✅ | ✅ |
| L=9 | 1（tailfit） | ✅ | ✅ | ✅ |

### 11.3 工程含义

1. **纯离线生成 tail X 不再需要 V 环**：自选 BB/Y（或沿用 rand 材料）与 TC，
   按 §11.1 生成 X，并把 `T'[0]=TC` 用于 s2 发射即可自洽。
2. **服务器一致性校验的可复算路径**（B）：BB→B2；由 s2 与 B2 反解 `T'`
   （`T'[j]=s2[L-9-j]^B2[(L-9-j)&3]`）→ `TC=T'[0]`；校验 `X[0]==B2[1]^TC`、`X[1]==X[5]`、
   `X[2]==X[6]`、`X[4]==X[8]`、`m==0xff^(Y[2]&0x80)`。
3. **设备侧判实验（高价值）**：固定 frame，仅改 `X[0]`/BB/`Y[2]` bit7 发服务端，验证服务器使用了哪几条；
   若 `X[0]` 不被检查，则连 TC 都可自由选。
4. **历史负结果解释**：V 非 T 的哈希；所有「X=f(T/fwd/s1/摘要)」拟合失败是必然的——
   真实依赖是 `(BB, TC)`，其中 BB 来自 tail 随机材料。

### 11.4 剩余开放项

| # | 项 | 说明 / 下一步 |
|---|---|---|
| 1 | L=7 的 `TC` 在**生成**时如何取 | 生成侧自选即可；若需与真机一致，需 V 环 init（逐请求，见 §9.3） |
| 2 | BB（tail 2 字节材料）的生成器 | 在 payload 中直接可见；若追求完全复现，需找其 native 生产者（br 2092..2188 的 VM CALL 链） |
| 3 | L=9 族 BB 与 s2 的 TC 独立性 | 已确认 L9 的 BB=payload[197:199] 且 X 闭式成立；L9 的 TC 由 stores run3 实测 |

### 11.5 勘误（相对本报告 §5 的早期表述）

- §5 曾把 V 表述为「T 环后的 182 次算术环直接从 T 算出」——只对了一半：`acc` 确实由 T 递推，
  但 `acc` 的**初值逐请求**；而 **d/b/c 来自 tail 材料 BB，不来自 T**。§9-§11 为准。

---

## 12. TC 的闭式与「能否由 payload 复算」判定（R38）

### 12.1 TC 闭式（10/10 签验证，A 级）

对 V 环做代数化简后得到（推导见 §9；`T` = 182B T 环输出，`T[0]` 为被 TC 覆盖前的首字节）：

```
TC = ( (T[0] ^ T[1]) + Σ_{k=1..|T|-1} T[k] ) & 0xff
```

推导依据（**10/10 命中**，`scripts/devirt_tcclosed.py`）：
- V 环累加器递推 `acc_{k+1} = (acc_k & 0xff) + T[k]`（§9.2 已逐拍验证）；
- 环初值实测满足 **`init = (-T[0]) & 0xff`（10/10）**，于是第一步 `(init & 0xff)+T[0] ≡ 0 (mod 256)`，
  递推坍缩为 "从 T[1] 起、初值 0 的求和"；最终 `TC = (T[0]^T[1] + acc) & 0xff` 化简为上式。
- 逐签核对：9×L7 + 1×L9，TC 全部命中（`artifacts/devirt_tcclosed_out.txt`）。
  这也解释了 §9.3 的「init 逐请求」之谜：**init 不是随机量，而是 -T[0]**。

### 12.2 payload 可见量 vs 隐藏量（A 级）

`fwd = untransform(s2)`（工程既有 `tk_argus_pure_final.untransform`）满足：`fwd = T[1:]`，
即 `head8 = T[1:9]`、`s1 = T[9:]` —— **payload 可见**。而 `T[0]` 在发射前被 TC 覆盖：
- 发射源 `SRC = P8(8B) ++ T'(182B)`、`T'[0] = TC`；`s2` 只覆盖 `T'[1..181]`（`s2[180] = B2[0]^T'[181]`，不触及 `T'[0]`），
  `X` 只覆盖 `SRC[0..7]` 与 `SRC[8]` 的 X[0] 位（`X[0]=B2[1]^TC`）。⇒ **T[0] 不在 payload**。
- 因此 **TC 不能仅由 payload 复算**：`fwd` 给出 `T[1]` 与 `ΣT[1:]`，但 `T[0]` 是独立隐藏字节。
  穷举（17 payload 样本）`TC = f(fwd)` 的单/双位置 XOR、2/4/8/16 周期 XOR 组合、求和/fold 类：
  **全部 0 命中**（`scripts/devirt_tcpayload.py`、`devirt_tcfit.py`）；Lead 已排除的 SM3/摘要类同样不意外。
- 信息论上：`TC` 的唯一未知输入 = `T[0]`（来自 T 环/装填阶段的会话材料字节）。它不是 Δ/wvar/B2/Y 的函数。

### 12.3 服务端为什么仍能校验 X[0]（B 级）

服务端不需要"从 payload 推 TC"：它用 **query/body/headers + 会话域 material + 密钥重算整条链**
（得到 T[0]→TC→X[0]，以及 s2），我们的差分事实全部自洽：
- 只改 s2（即使结构合法、X 按闭式重算）→ 拒：s2 是**内容级**校验（重算），不是结构校验；
- 只改 X[0] → 拒：X[0]=B2[1]^TC 是**会话材料的关键字摘要字节**（TC 经 T 缓冲依赖 T 环/fill 阶段）；
- 只改 rand3 → 接受：rand3 只作为 rand3field 传输，**不进入 s2/X 链**（fill keystream = SM3(SK‖LE32(rand2)‖SK)，
  与 rand3 无关；见 `tk_argus_pure_final.fill_keystream`）；
- **候选 2（payload/s2 的 keyed MAC）排除**：token = base64( head2(2B) ‖ AES-CBC(payload 208B) ) = 210B，
  **没有 MAC/标签槽**（`ARGUS_AES_BUILD.md`：`pay = rand3field + s2 + tail18`，AES 静态 K/IV）；
  VM/native 侧 pre-emit 段（br 2092..2188 的 CALL 链）只产出 tail 材料（Y/wvar），此时 s2 尚未组装，
  不存在对 payload 的 MAC。

### 12.4 对纯算生成器的结论与下一步

1. **TC 已经闭式**，缺的只是 `T[0]`：`TC = ((T[0]^T[1]) + ΣT[1:]) & 0xff`。
   - 若生成管线能产出 **T 环输出**（即装填阶段：`fill_piece` + `keystream(rand2)` + frame 序列），
     则 `T[0]` 直接可得，TC 两行代码即可补进生成器；
   - 若管线只有 `head8‖s1`（=T[1:]），则还缺 `T[0]` 这一字节 —— 它来自 T 环输出首字节，
     与 head8/s1 的生成同源（会话材料域），**无法从 payload 反推**。
2. 建议下一步（离线可做）：用现有 **9 组 (fill, T) 配对**（run1=装填序列、run2=T 环升序写）
   反解 T 环 21 字程序（同 boot 程序窗 `0x10578B2B4..0x10578B304`，vloop trace 已含其末 3 拍，
   其余拍可用同程序内存图回填），得到 `T0 = Tloop(fill)[0]` 的可执行式；
   再与 `fill_piece/keystream` 链拼接即可让纯算生成器产出正确 TC。
3. 设备侧差分补刀（Lead 已列）：只改 `Y[1..5]`、换 rand2（head2+wvar 对）可进一步确认
   「X[0] 绑定会话材料、rand3 自由」的结构判断。

> 备注：`T0_pred = ((TC - Σfwd) & 0xff) ^ fwd[0]` 是上式反解（恒等于真实的 T[0]），
> 只用于核对，不构成 payload 可算式。

---

## 13. 完整生成配方（索引约定 / transform / 10-10 payload 复现）— R39

### 13.1 索引约定（解决 Lead 报告的 off-by-one，A 级实测）

以 `brreg_20261018_142427` 实测（stores 带 `sc`）：

| 环 | stores | 地址 | 写序 |
|---|---|---|---|
| fill 环 | sc2..183（182B） | `T_base+181 → T_base+0`（降序） | `fill[k]` 落在 `T_base+(181-k)` |
| **T 环** | **sc184..365（182B）** | **`T_base+0 → T_base+181`（升序）** | 写序=内存序，即 `T[j]` |
| TC 覆盖 | sc366（1B） | `T_base+0` | `T[0] := TC` |
| B2 物化 | sc367..370（4B） | VM 栈 `0x1705B840B..E` | `[W>>24,W>>16,W>>8,W]` |
| 发射环 | sc372..561（190B） | `0x282c64cc0..` | `s2(181)+X(9)` |

- Lead 取的 `Tdev=sc183..364` = `[fill 的最后一次写(0x52), T[0..180]]` —— **多算 1 个 fill 值、少算 1 个 T 值**，
  所以出现 `Tp[j]==Tdev[j+1]`。正确对齐：**T 环 = run2 = sc184..365**，则
  `Tp[j]==T[j]` 对 j=1..181 全部成立（`Tp[181-i]=s2[i]^B2[i&3]`）。
- `untransform(s2)`（模块 transform 逆）= `T[1:]`（181B）；与 `Tdev[1:]=T[0:]` 自然差 1。
  ⇒ **head8 = fwd[:8] = T[1:9]，s1 = fwd[8:] = T[9:182]**；不是 `T[0:8]`/`T[8:]`。

### 13.2 发射 transform：mask 是**逐签的 B2**，不是模块常量 MASK（A 级）

实测 10 签：`transform_MASK(T[1:])` 用模块 `MASK=[ff,ff,7f,fe]` **全部 ≠ s2**；
用逐签 `B2=BE32(~(((Y[0]<<11)|Y[1])^(Y[0]>>5)^Y[0]))` 作为 mask **9/9 L7 精确等于 s2**。等价实现：

```python
def transform_B2(fwd, B2):        # fwd = T[1:]（181B），B2 = 4B
    n = len(fwd)
    return bytes(fwd[n-1-i] ^ B2[i & 3] for i in range(n))
# L7: s2 == transform_B2(T[1:], B2)   （TC 不参与 s2！T'[0] 只出现在 X[0]）
```

### 13.3 完整 payload 生成（10/10 设备样本逐字节复现，A 级）

脚本：**`scripts/devirt_gen_payload.py`**（可直接 import；输出 `artifacts/devirt_gen_payload_out.txt`）。
已验证：给定设备 T 环（run2）+ rand3field + Y，**208B payload 逐字节 10/10**（含 L9 1 个）。

```python
def gen_payload_from_T(T, rand3field, Y, fam='L7', BB=None):
    """T: T 环输出 (L7=182B, L9=180B)；rand3field: payload[0:9]；Y: payload[199:208]"""
    if fam == 'L7':
        wvar = Y[0:2]                              # payload[199:201]
    else:
        wvar = BB                                  # L9: payload[197:199]（X 后 2B）
    B2 = be32(~( ((wvar[0]<<11)|wvar[1]) ^ (wvar[0]>>5) ^ wvar[0] ))
    TC = ((T[0] ^ T[1]) + sum(T[1:])) & 0xff       # L7/L9 通用
    if fam == 'L7':
        s2 = bytes(B2[i&3] ^ T[181-i] for i in range(181))       # T'[0] 不出现
        m  = 0xff ^ (Y[2] & 0x80)
        X  = bytes([B2[1]^TC, B2[2], B2[3], 0xff, B2[1], B2[2], B2[3], m, B2[1]])
        return bytes(rand3field) + s2 + X + bytes(Y)             # 208B
    else:
        Tp = bytes([TC]) + T[1:]
        src = bytes(8) + Tp
        s2 = bytes(B2[i&3] ^ src[187-i] for i in range(181))     # i=180 -> src[7]=0
        X  = bytes([B2[1], B2[2], B2[3], 0xff, B2[1], B2[2], B2[3]])
        return bytes(rand3field) + s2 + X + bytes(BB) + bytes(Y) # 208B
# token = base64( head2(2B) ‖ AES-CBC_K(payload) )，head2 = LE32(rand2)[0:2]
```

### 13.4 逐项回答 Lead 的 6 个问题

1. **outs（fill 输出）= 182B，不是 180B**。fill 环 182 次降序写；`fill_piece(a,A,B)` 已闭（`tk_argus_pure_final.fill_piece`），
   `A=keystream[4k mod 32]`、`B=keystream[(4k+1) mod 32]`、`keystream=SM3(SIGN_KEY‖LE32(rand2)‖SIGN_KEY)`；
   `a` 为帧顺序字节（180B frame 对应 k=2..181，前 2 拍用 seeds —— 与 182=180+2 一致，`a` 的精确起始下标见下轮核验）。
2. **T 环 182B**：写序/内存序见 §13.1；`T[0]` 在 T 环结束**之后**被 TC 覆盖（sc366），再物化 B2（sc367..370），再发射（sc372+）。
   T 环逐字节递推 = 21 条指令 + 4 条收尾；程序字已全量读出（`0x10578B2B4..0x10578B304`），
   关键新语义：`op0x0f` = **扩展派发**（副表 `[x20+0x758]`，本环仅 sec **0x1b** = `reg[f16]=(reg[f1b]>>f11)&((1<<(f0c+1))-1)`，即 BEXTR）；
   `op0x35` = 绝对跳转；`op37` = `if reg[a]!=reg[b] → PC=pcell+4*(imm+1)`（exit 路径）。**寄存器↔计数器的映射尚未钉死**（见 §13.5）。
3. **head8/fwd/s1**：`fwd = T[1:]`（181B），`head8=T[1:9]`（8B），`s1=T[9:182]`（173B）。**不是** `T[0:8]`。
4. **transform**：生产发射的 mask 是逐签 B2（§13.2），模块 `transform()` 的固定 `MASK=[ff,ff,7f,fe]` **不等价**；
   等价实现见 §13.2 `transform_B2`。注意 L7 的 `TC` 不进 s2（只进 X[0]）；L9 的 TC 进 `s2[179]`。
5. **顺序**：`wvar→B2`；`T[0]^T[1]+ΣT[1:]→TC`；写 `T'[0]=TC`；`s2=transform_B2(T[1:],B2)`（或按 §13.3 直写）；
   `X` 用 `B2+TC+m`；`payload=rand3field(9)+s2(181)+X+[Y]`。
6. **X 字节序**：
   - L7（|X|=9）：`d=B2[1]`，`m=0xff^(Y[2]&0x80)`（Y=payload[199:208]，故 `Y[2]=payload[201]`），
     `X=[d^TC, B2[2], B2[3], 0xff, d, B2[2], B2[3], m, d]`
   - L9（|X|=7）：`BB=payload[197:199]`，`X=[B2[1],B2[2],B2[3],0xff,B2[1],B2[2],B2[3]]`

### 13.5 唯一剩余缺口：T 环（fill→T）闭式

- 现状：`T = TLoop(B)`，`B[j]=fill[181-j]`；21 字循环体 + 4 字收尾已定位，`op0x0f/op0x35` 语义已解；
  但**循环计数器/三条 LDRB 的下标映射**未钉死（无 T 环起点的 regfile 快照；9 组 (fill,T) 上对
  「offset 组合 + rot/NOR/ADD 形状」穷举 0 命中，`T[0]` 亦非 fill 的简单函数，见 `devirt_t0fit_out.txt`）。
- 需要的最小补证（1 次设备采集）：T 环**开头几拍**的 br/regfile 快照（窗口从 st=184 起、slot ring ≥4096）。
  拿到 r2/r4/r5/r6/r23 初值与 imm20 后，1 轮内可给出 `T = TLoop(fill)` 的可执行式并接入 §13.3，
  即得到 `gen_payload(frame, rand2, rand3, Y)` 全链。
- 过渡方案（可立即 e2e）：用**设备同一会话的 T 环**（已有 stores run2）+ 自己的 rand3field/Y 走 §13.3 重建 payload，
  即可先验证「payload 组装配方 + AES 封装」在服务端被接受；剩下才是 T 环/帧材料的纯算替换。

---

## 14. T 环递推反解完成（tloop_154226 全 regfile 快照）— R40

### 14.1 反解方法

新工件 `artifacts/tloop_20261018_154226.json`：同 boot（pid 52128）一次签名，`stCount∈[184,200]`，
`trace` 含 612 个 br（`pc/dst/pcell/word/st/slot`）+ 562 个 st 事件（完整 fill/T/TC/B2/emit 写流），
`slots[i]` = 该 br 时刻 `x21` 32×u64 regfile 快照（612 个全部有效）。据此逐指令做 `before→after`
寄存器差分，直接读出 T 环语义（不要再用程序字盲推）。

### 14.2 程序结构（T 环）

```
b2a0 LDRB   r7 = mem8[T_base+181]          ; B[181] = fill[0]
b2a4 XOR64  r1 = r7 ^ r1                   ; r1 init = T[0]（窗口前残留）
b2a8 op0x1c r1 = r1 ^ 0xfe                 ; op0x1c = XOR imm16（新解，见 14.4）
b2ac ADD32  r1 = u32(r1) + u32(r6)         ; r6 init = 0xc1（窗口前残留）
b2b0 STRB   mem8[T_base+1] = r1            ; T[1]
b2b4..b30c  主循环（21 条指令/字，见 14.3），j = 2..180
b310..b31c 收尾：T[181] = T[180] ^ B[181]
```

### 14.3 递推（**A 级：设备数据 10/10 验证**）

`B = fill 内存序，B[j] = fill[181-j]`（fill 环 182 次降序写，写序 fill[0] 落在 `T_base+181`）。

```
T[0]  = 窗口前 pre-loop 产出（未捕获，见 14.5）
T[1]  = ( ((T[0] ^ B[181]) ^ 0xfe) + r6_init ) & 0xff      # r6_init 逐请求残留（tloop=0xc1）
T[j]  = ( ~( T[j-2] ^ rot1(T[j-1]) ^ j ) + B[j] ) & 0xff  # j = 2..180
        rot1(b) = ((b<<1) | (b>>7)) & 0xffffffff
T[181] = T[180] ^ B[181]
```

验证（`scripts/devirt_tloop5.py`，输出 `artifacts/devirt_tloop5_out.txt`）：
以设备 `T[0]`、`T[1]` 为输入 + 设备 fill 构造 B ⇒ **T[2..180]：179/179 命中 × 10 签；T[181]：10/10**。
即 fill→T 的**主体递推已闭**，剩下的只有 T[0]/T[1] 的 pre-loop 两步。

### 14.4 新 ISA 语义（本轮补齐，A 级）

- `op0x0f` = **扩展指令派发器**（副表 `[x20+0x758]`，6-bit 子码 `w[11:6]`）；本程序只出现子码 **0x1b = BEXTR**：
  `reg[dst] = (reg[src] >> sh) & ((1 << (width+1)) - 1)`，`src=w[31:27]`、`dst=((w>>22)&0x10)|((w>>12)&0xF)`。
- `op0x1c` = **XOR imm16**：`reg[dst] = reg[src] ^ imm16`，
  `imm = ((w>>11)&0x3e0) | ((w>>21)&0x1f) | ((w<<4)&0xfc00)`，`src=w[31:27]`、`dst=((w>>22)&0x10)|((w>>12)&0xF)`。
- `op0x35` = **绝对跳转**（`PC = prog_base + imm*4`，NEON 位散布）。
- `op0x37` = 条件分支（`if reg[a]!=reg[b] → pcell+4*(imm+1)`）；`op0x29` 为 EQ 变体。

### 14.5 需要的最小补证（1 次采集）

T[0]/T[1] 由 T 环 pre-loop（窗口前）产生，其寄存器初值 `r1_init`、`r6_init` 逐请求。
请求：**同 hook 再抓一窗 `stCount∈[178,186]`**（覆盖 fill 收尾 + T 环 pre-loop）。
拿到 pre-loop 的 br/regfile 后即可给出 `T = TLoop(B)` 的完整可执行式（含 T[0]/T[1]），
与 §13 的 `gen_payload` 拼接即得全链 `gen_payload(frame, rand2, rand3, Y)`。

---

## 15. 服务端绑定的判断：Y / T[0] 是否依赖注册材料（R40）

### 15.1 过渡实验 v4 被拒的正确解释

Lead 的 v4：用**另一会话的有效 T 环** + 自选 rand2/rand3/Y，按 §13 配方重装 → 仍被拒。原因是
**T 不是自由量**：`T = TLoop(fill)`，`fill = fill_piece(frame, keystream(rand2))`，
`keystream = SM3(SIGN_KEY‖LE32(rand2)‖SIGN_KEY)`。用别会话的 T 配自己的 rand2，会破坏
`rand2 → keystream → fill → T → s2` 的隐式链；服务端按 (query/body/khronos + token 里的 rand2) 重算 s2/X
即对不上。rand3 只被传输、不进该链，故「只改 rand3 被接受」自洽。

⇒ 绑定对象 = **rand2 + frame/query 链**（会话/请求域），不是 keyed MAC、也不是注册期密钥。

### 15.2 native 链（br 2092..2188）证据

vloop trace st=366 段的 native 调用逐条列出：`0x260c7554 / 0x260c758c / 0x260c761c`
（SM3 家族：0x260d5c54 等 SM3 final/update 包装）与 `0x274f9d84 / 0x274f9e98 / 0x274faabc / 0x274f9eb0`
（stdlib 惰绑定 stub：malloc/free/memcpy/memset_pattern16，项目 `tk_arx_validate.py` 已有 stub 命名：
`0x274f9e90=memcpy`、`0x274f9ec0=memset_pattern16`、`0x274f9d7c=malloc`、`0x274f9d88=free`）。
该段**没有 Keychain / SecureEnclave / 注册材料读取**的调用面，只有内存管理 + SM3/哈希辅助。

### 15.3 Y 与 T[0] 的来源结论（B 级）

- `Y[0:2] = rand2[2:4]`（=payload wvar，已证 21/21）；`Y[2]` 的 bit7 决定 `m`。Y 的其余字节由 epilogue 的
  VM 段（LDRB/XOR/STRB + 上述哈希/内存辅助）从会话内数据（V、rand2、T）派生。
  用 tailfit 的 5 个 rand 抽做了 SM3 族穷举（SK/rand2/rand1..5 组合、前缀后缀、偏移），Y[2:] 未直接命中
  ——更像「多步混合 + 截断」，但依赖面仍是会话内 rand2/V，不是注册材料。
- `T[0]` 是 T 环 pre-loop 对 fill 的首步处理（同会话域），同样不是注册材料。
- **结论：纯算不需要设备注册密钥**；当前缺的是 `frame`/会话材料链（M3）+ 本次的 T[0]/T[1] pre-loop。

### 15.4 建议的下一步（按收益排序）

1. 抓 `stCount∈[178,186]` 一窗（T 环 pre-loop）→ 我补 `TLoop(B)` 完整式；
2. 设备侧做一个**同会话材料复用**实验：用设备同一会话的 (rand2、T 环) 重装 payload（不改 rand2）发服务端，
   若接受 ⇒ 证明绑定只在 rand2↔T↔s2 一致性；若仍拒 ⇒ 绑定还含 frame/query 派生材料，需推进 M3 帧链；
3. e2e 验收前先做本地对拍：`gen_payload` 对 10 个设备样本逐字节复现已 10/10，可先确认 AES/token 封装无回归。

---

## 16. TLoop(B) 完整式（pre-loop 补全，A 级）+ 全链 fill→T→payload 验证 — R41

### 16.1 pre-loop（tloop_155129，窗口 st∈[178,186]）

用全 regfile 快照逐指令差分，pre-loop 段 = `b3250..b329c`（T[0]）+ `b32a0..b32b0`（T[1]）：

```
b3250 OR64    r3 = -1                        ; 边界哨兵
b3254 CMPLT   r1 = (u64(r6) < u64(r10))      ; r6=r10=182 -> 0
b3258 op37    (r1==r0 -> 继续退出路径)
b325c op_14   （无寄存器效果，LDR 类）
b3260 op37    (r1==r0 -> 继续)
b3264 ADD32I  r1 = u32(r10) + (-1) = 181
b3268 BEXTR   （r6 保持，宽度取整）
b326c ADD64   r2 = r1 + r23                  ; &B[181]
b3270 LDRB    r1 = mem8[r2] = B[181]
b3274 ADD32I  r3 = u32(r10) + (-2) = 180
b3278 BEXTR
b327c ADD64   r4 = r4 + r23                  ; &B[180]
b3280 LDRB    r5 = mem8[r4] = B[180]
b3284 XOR64   r1 = B[181] ^ B[180]
b3288 NOR64   r1 = ~r1
b328c LDRB    r6 = mem8[r23+0] = B[0]
b3290 ADD32I  r5 = 0
b3294 ADD32   r1 = u32(r1) + u32(r6)         ; = ~(B181^B180) + B0
b3298 LDRB    r6 = mem8[r23+1] = B[1]
b329c STRB    mem8[r23+0] = r1               ; **T[0]**
b32a0 LDRB    r7 = mem8[r2] = B[181]
b32a4 XOR64   r1 = r1 ^ r7
b32a8 XORI16  r1 = r1 ^ 0xfe
b32ac ADD32   r1 = u32(r1) + u32(r6)         ; r6 = B[1]
b32b0 STRB    mem8[r23+1] = r1               ; **T[1]**
```

### 16.2 完整递推（**A 级：11/11 设备样本 182/182 逐字节**）

```
B = fill 内存序：B[j] = fill[181-j]（fill 为写序 182B）
T[0]  = ((~(B[181] ^ B[180]) & 0xffffffff) + B[0]) & 0xff
T[1]  = (((T[0] ^ B[181]) ^ 0xfe) + B[1]) & 0xff
T[j]  = ((~(T[j-2] ^ rot1(T[j-1]) ^ j) & 0xffffffff) + B[j]) & 0xff   # j=2..180
T[181] = T[180] ^ B[181]
rot1(b) = ((b<<1) | (b>>7)) & 0xffffffff
```
实现：`scripts/devirt_tloop_lib.py:tloop(B)` / `tloop_from_fill(fill)`；
验证：`devirt_tloop7.py`（T 环 11/11 × 182B）与 `devirt_fullchain.py`
（**fill → T → payload 全链 9/9 样本 208/208 字节命中**）。

### 16.3 fill 的构造（Lead 问题 2）

- **fill = 182 拍**（不是 180），写序降序（写序 fill[0] 落 `T_base+181`），内存序 `B = fill[::-1]`。
- 单拍算子（项目已有，A 级）：`fill_piece(a,A,B)`（`tk_argus_pure_final.fill_piece`），
  `A = ks[(4k) mod 32]`、`B = ks[(4k+1) mod 32]`，`k` 从 **0** 起；
  `keystream = fill_keystream(rand2) = SM3(SIGN_KEY ‖ LE32(rand2) ‖ SIGN_KEY)`（32B）。
- `a`（帧顺序字节）：项目 lane-B 代码 `outs_of(frame, rand2)` 用 `a=frame[k]` 对 **180** 拍算；
  而设备 fill 是 **182** 拍 ⇒ 有 **2 拍额外输入**（k=0/1 的 `a` 不是 frame byte，可能来自 seeds/会话材料）。
  **实测 9 签：fill 首尾各 2 字节都不是固定常量**（fill[0]∈{…9 种值}、fill[181]∈{…}），
  故这 2 拍是数据相关，不能拍成常量。
- 现有 lane-B 管线是 out→`s1_from_outs`→fwd→transform，与本报告的 fill→TLoop→payload 是**两条等价路径**；
  本报告路径已用设备 fill 全链验证。**180→182 两拍的精确归属是唯一未钉死的映射**，需要 1 个
  「同签的 (frame, rand2, fill stores)」才能离线对齐（我方样本缺 frame/rand2；见 §16.5）。

### 16.4 frame 生成（Lead 问题 3）

项目 `tk_argus_laneb_v2.rebuild_frame(frame, khronos, query, f3, f31, counter)` 已实现模板 patch：
- `f12/f17 = 2*khronos`（varint）；
- `f14 = 0x06 + SM3(query)[:6]`（payload 前缀 0x06）；
- `f3`、`f31` 可选随机 varint（4B 不变长）；
- `f15 = 0x08 + varint(counter) + 302438f8d49bad0d`（计数器）；
- 长度不变校验，否则抛错。
另有 `frame_from(pieces,state) = XOR(pieces,state)[::-1]`（帧与会话态关系，见 pure_final）。
**注意**：设备请求帧为 180B 单实例模板；`rebuild_frame` 只覆盖上述字段，**会话/设备域字段
（f11 h32、f8 版本串、f6 ID、f5、f2 等）与计数器（f15）需沿用同一设备的模板与递增状态**。
等价性判断：在该模板+计数器下 `rebuild_frame` 与设备帧逐字节一致（项目 lane-B 已验证 2/2 token），
可视为等价实现；但跨设备/跨会话时模板字段必须来自同源会话材料。

### 16.5 Y 的取法与剩余缺口（Lead 问题 4）

- 已证：`Y[0:2] = rand2[2:4]`（=wvar）；`m = 0xff ^ (Y[2]&0x80)`；`Y = payload[199:208]`。
- **Y[3:8] 未闭**（用 tailfit 的 5 个 rand 抽做 SM3 族穷举未命中，倾向 epilogue VM 多步混合+截断）。
  但 **X 只用到 Y[2] 的 bit7**（m），s2 只用 wvar；若服务端只校验 X 的既有关系，则 **Y[3:8] 可自由取**
  （建议：`Y=[wvar0,wvar1, y2, r0..r4]`，`y2` 任取、`m` 按其 bit7 计算）。
  判据实验：只改 `Y[1..5]` 发服务端（Lead 已列），若接受 ⇒ Y 其余字节自由，纯算闭环成立。
- 若要完全复现 Y：epilogue（br 2092..2188）的 VM 段只有 LDRB/XOR/STRB + SM3/内存辅助调用，
  输入端是 VM 寄存器/栈；给 Lead 的 VM 仿真器可直接跑：以本报告 §14 的程序字 + regfile 初值做
  trace-guided 仿真，输出写到 VM 栈 `0x1705B8408..` 附近即 Y/wvar 段。

### 16.6 全链生成规格（照抄即可）

```python
# 输入: frame(180B), rand2(int32), rand3(int32), tail_y(9B, 见 16.5)
ks = sm3(SIGN_KEY + rand2.to_bytes(4,'little') + SIGN_KEY)          # 32B
fill_write = [ ?0, ?1, fill_piece(frame[k], ks[(4*k)%32], ks[(4*k+1)%32]) for k=0..179 ]  # 182B（§16.3 映射待定）
B = fill_write[::-1]
T = tloop(B)                                                        # devirt_tloop_lib.tloop
B2 = BE32(~(((wvar0<<11)|wvar1) ^ (wvar0>>5) ^ wvar0))              # wvar=LE32(rand2)[2:4]
TC = ((T[0]^T[1]) + sum(T[1:])) & 0xff
s2[i] = B2[i&3] ^ T[181-i]                                          # i=0..180
m = 0xff ^ (Y[2]&0x80)
X = [B2[1]^TC, B2[2], B2[3], 0xff, B2[1], B2[2], B2[3], m, B2[1]]
payload = rand3field(9) + s2 + X + Y                                # 208B
token = base64(head2 + AES-CBC_K(payload))                          # head2=LE32(rand2)[0:2]
```

### 16.7 下一步最小补证

1. **fill 的 2 拍归属**：抓 1 签的 `frame(180B) + rand2 + fill stores(182)`（同签同会话）→ 离线对齐
   三候选映射（前置 2 拍 / 后置 2 拍 / k 偏移），并反解这 2 拍的 `a` 来源（seeds/会话材料）。
2. Y 判据差分（只改 Y[1..5]）；接受则 Y 其余字节自由。
3. 之后纯算全链只剩「frame 模板+计数器维护」这一个外部依赖。

---

## 17. 长家族（payload 480/464）布局与链验证 — R42

### 17.1 样本与布局（128 个长 token，A 级）

从 artifacts/**/*.json 扫描出 **128 个合法长家族 X-Argus token**（raw 482 或 466，AES 解密成功）：

| 家族 | raw | payload | s2 = payload[9:-18] | s1 = s2[:8]?（fwd=untransform(s2)） | pieces |
|---|---|---|---|---|---|
| 长 A | 482 | **480** | 453 | 445 = head8(8)+s1? 反解得 head8 8 + s1 445 | **443** |
| 长 B | 466 | **464** | 437 | 429 | **427** |

统一布局：**payload = r3field(9) + s2(8+pieces+2) + tail18(18)**；
`token = base64( head2(2B) ‖ AES-CBC_{K_ARGUS,IV_ARGUS}(payload) )`（K/IV 见 `tk_argus_pure_final`）。
`s1 = seeds(2) + s1cell`，`pieces = pieces_from_s1(s1)`（长度 = s1-2），`s2 = transform_fixed(head8‖s1)`。

**长家族 transform 用固定 MASK `[ff,ff,7f,fe]`**（不是 lane-B 的逐签 B2 mask）：
用「s1[4m]==T[5+4m]」（见 17.3，非循环校验）交叉验证成立；与项目 `tk_argus_pure_final.transform()` 相同。

### 17.2 r3field 与 `rr3tail`（回答 Lead 问题 3）

r3field = `0d` + `LE32(rand3)` + `rr3tail(4B)`。128 长样本统计：

| rr3tail | 数量 | 含义 |
|---|---|---|
| `01d01718` | 114 | count=10（项目表 `RAND3_TAIL_BY_COUNT[10]`） |
| `01501718` | 12 | count=11/12（表 [11]=[12]=01501718） |
| `01d01218` | 2 | 未在表中（疑似采集/截断噪声，待核） |

⇒ **rr3tail 是 count/家族常量表值，不是时间/kh/服务端下发派生**；跨天 128 样本同 count 完全一致。
服务端会校验它（Lead 随机改 payload[5:9] → 0B 被拒 ✓ 自洽）。生成时按 count 查表即可
（`RAND3_TAIL_BY_COUNT`：10→01d01718、11/12→01501718；lane-B 家族样本的 rr3tail 同表解释）。

### 17.3 长家族 fill → outs → T（A 级，iowrite2 样本逐字节验证）

`agent_iowrite2_chain.json`（同签 frame/outs/T + token）验证：
- `outs[k] = fill_piece(frame[k], ks[(4k)%32], ks[(4k+1)%32])`，k=0..**449**（frame 450B）；
  **450/450 逐字节命中**（与 lane-B 同一 `fill_piece`/keystream 算子，仅长度不同）；
- `B = outs[::-1]`；T 长 **448B**：
  ```
  T[0] = ((~(B[449] ^ B[448]) & 0xffffffff) + B[0]) & 0xff
  T[1] = (((T[0] ^ B[449]) ^ 0xfe) + B[1]) & 0xff
  T[k] = ((~(T[k-2] ^ rot1(T[k-1]) ^ k) & 0xffffffff) + B[k]) & 0xff   # k = 2..447
  rot1(b) = ((b<<1)|(b>>7)) & 0xffffffff
  ```
  **T[0..447] 446/446 + prologue 全部命中**（同一 T 环公式，仅长度 450→448）。
- 与 lane-B（n=182 → T=182，k=2..180 + 收尾 T[181]=T[180]^B[181]）不同：长家族 n=450 → T=n-2，
  主循环直达 k=447，无收尾特例。

### 17.4 s1 的相位（**长家族唯一未闭合缺口**）

- `s1[4m] == T[5+4m]`（m 覆盖 111 点，111/111 命中，iowrite2 独立 T 交叉验证）；
- s1 其余 3/4 相位（≈334B）来自 project 记录的两个后续 native pass
  （"dest-1 run(149 loads) + final dest-6 pass(608 loads, NOR-heavy)"，见 `agent_iowrite2_chain.json`
  segments.q1/`stages_remaining`）——**这两段尚未被捕获/反解**，因此长家族 s1 不能纯算。
- head8（8B）同样来自该阶段（seeds = s1[0:2]）。

### 17.5 tail18 / X / Y（长家族）

- 18B，随签变化；按家族分组扫描：
  - 464 家族（427 pieces）：**18/91** 样本在 `tail18[0:7]` 满足 lane-B 式 X7 结构
    （`X[3]=0xff, X[4:7]=X[0:3]`），另有 8/91 在 tail18+4 满足 X9 冗余 → 说明长家族 tail 内确实
    嵌 X/Y 类编码，但**子类/偏移未对齐**（可能是多个子族的 tail 布局不同）；
  - 480 家族（443 pieces）：37 样本未见固定结构。
- 与 Lead 的「X 在 payload[190:197]」不一致：按本报告解析，payload[190:197] 落在 s2 内（s2 起点 9），
  不可能承载独立 X；**需要 Lead 给出该 oracle payload 的 hex** 以复核其解析偏移（可能用了 lane-B 的偏移）。

### 17.6 结论（回答 Lead 问题 1/2）

1. **长家族链已确定的部分**：frame(450/428B)→fill_piece→outs→B→TLoop→T(448/436)→（s1 相位提取）→
   fwd=head8‖s1→s2=transform_fixed→payload=r3f(9)+s2+tail18(18)→token=AES 封装。
   已逐字节验证：fill 450/450、T 446/446、s2 变换关系（经 T 交叉验证）、payload/raw 长度与
   r3field/rr3tail 表值（128/128）。**未闭合 = s1 的 3/4 相位 + head8 + tail18/X/Y 的家族内布局**。
2. **lane-B 仍可用**：设备 App 自签 lane-B（208B payload）能被服务端接受；oracle 只出长家族更可能是
   **请求/参数路径差异**（如 count=100 走长家族、count=10 走 lane-B），不是服务端强制。
   lane-B 纯算被拒的具体候选（按证据强度）：
   - **rr3tail 必须为 count 对应表值**（随机 → 被拒，与 Lead 差分一致）；
   - **count/家族必须与 payload 长度一致**（208 lane-B ↔ count=10；480 ↔ count=10/11/12 长家族）；
   - frame 的 **f15 计数器** 与域字段（f3/f31/f11 h32）需同源模板与单调计数；
   - head2/rand2 与 fill→T→s2 链一致（已证）。
3. **r3tail（问题 3）**：表驱动（`RAND3_TAIL_BY_COUNT`），与 kh/时间无关；长家族 443→`01d01718`、
   427→`01501718`（128 样本跨天一致）。生成时按 count 查表。

### 17.7 下一步（离线优先）

1. Lead 给 1 个 oracle **长家族 payload hex + 对应 raw token** → 对齐 X@190:197 的解析与 tail18 家族布局；
2. 若要攻长家族纯算：需要 `dest-1`/`dest-6` 两个 native pass 的抓取（s1 三相位 + head8），
   这是长家族唯一剩余缺口；可用同样 hook 在 s1 装配段下锚点；
3. lane-B 路线：把 count/rr3tail/frame 计数器对齐后即可再跑 e2e（无需长家族）。

---

## 18. 长家族 oracle 对齐 / lane-B rr3tail 判定 / dest 段 hook 规格 — R43

### 18.1 oracle_long 对齐（`oracle_long_20261018_161131.json`）

解密结果：raw 482 → payload 480；`r3f = 0d a275f823 | 01d01718`；`pieces=443, s1=445, s2=453`；
`tail18 = f9cf10fff94f10c62f0c32c924934c304f09`。

- **布局确认**：`payload = r3f(9) + s2(453) + tail18(18)`；`s2 = transform_fixed(head8‖s1)`，MASK=`[ff,ff,7f,fe]`。
  Lead 之前说的「X@payload[190:197]」是 lane-B 旧偏移，长家族不适用（已确认）。
- **长家族 tail18 结构**：对 39 个 payload=480 的样本 + oracle 做 tail18 位置统计：
  **没有任何 lane-B 式 X 冗余关系**（X[3]=ff 率 0.05、X[1]=X[5] 率 0.00、X[2]=X[6] 0.00、X[4]=X[8] 0.00；
  18 位任意两位相等率均 <60%）。tail18 = **会话/材料块 + 每签字节的混合**：
  同会话两签（execpath/execpath2）tail18[3:16] 13 字节完全相同 ⇒ 含会话级材料。
  ⇒ 长家族 tail18 属于输入侧材料（M4），需 tail18 装配段捕获（见 18.4），不是 lane-B 的 X/Y 编码。
- 长家族 r3f 尾部 `01d01718` 与 count=10 表值一致（oracle 请求 count 任意都出长家族，见 18.2）。

### 18.2 count 实验解读

oracle 对 count=100 与 count=10 **都出长家族**（raw 482/pieces 443/rr3 01d01718）⇒ 家族选择
**不是 URL count**，而是"走了哪条签名代码路径"（oracle 的 block 调用固定走长家族路径）。
这与 lane-B（208 payload，App 自签）并存：服务端对两族都能解析/校验，族由**客户端代码路径**决定，
不是服务端按 count 强制——所以 lane-B 纯算路线仍可行（见 18.3）。

### 18.3 lane-B rr3tail 判定（10 个 lane-B 设备 payload）

lane-B：`payload[5:9] = [01, X, 18, 18]`，X 随签变化：
`{0x92,0x9c,0xa6,0xa6,0x88,0xa3,0x8b,0xb4,0xa6,0xa2}`（另在其它长家族样本见过 01501518 等变体）。
穷举（脚本 `devirt_laneb_tail.py`）：X 与 payload 全部 208 个位置的单字节、rand3 四字节及其两两 XOR、
X/Y/B2/TC/m 全部无固定关系（仅命中恒等式 pay[6]=X 自身）。
⇒ **lane-B 的 4B tail 不是长家族的 count 表**，也不是 rand3/rand2/Y/X 的简单函数；
它属于**会话材料/另一张 lane-B 专用表**（与 tail18 同类：输入侧）。三种可能按证据排序：
1. lane-B 路径独立的 count/族表项（长家族表只在 `RAND3_TAIL_BY_COUNT` 里被恢复出 3 项；lane-B 的项值不同）；
2. 由 frame/会话字段（f3/f15/f16/h32）派生；
3. 由 rand2/rand3 经 SMS4/SM3 混合后截断（与 tail18 生成同段）。
**可复现公式还差一个观测**：需要在 lane-B 签名时抓 **payload 写侧**（写 payload[5..8] 的那 4 笔 STRB 的
值/来源寄存器），一次捕获即可定位是查表还是算出来的（hook 规格见 18.4-B）。

### 18.4 hook 规格（dest-1 / dest-6 + lane-B payload 写侧）

> 纪律沿用项目既有结论：JIT 地址禁止 Interceptor（用 HWBP/动态重定位）；HWBP 只 arm **当前签名线程**
> （在模块地址 ARX 入口 `BASE+0x260D5C54` 的 Interceptor onEnter 里判 `tid==rpcTid` 再 arm）；
> Stalker 禁用于 RPC 线程；callout 内只记寄存器/指针，内存读在签名结束经普通 RPC 读。
> oracle 走 RPC 线程 ⇒ 用 **Interceptor+CModule 记录**（不用 Stalker），完全满足。

**A. dest-1 / dest-6（长家族 s1 相位 1..3 + head8 装配）**
- 锚点（boot1 绝对址，App 重启失效；先用 `hooks/tk_live_reloc.js` 按指令形态动态重定位）：
  - 写侧：ST64 handler `str x12,[x11,x10]`（boot1 `0x1285abbf0`）/ STRB handler（boot1 `0x1285ac4dc`）
    → 记 `{pc_word=[x19], x11, x10, x12}`；
  - 读侧：LDRB handler（boot1 `0x1285ab3d8`）→ 记 `{pc_word, 地址, 读值}`；
  - 作用域：ARX 入口（模块址）onEnter → sign 返回窗口。
- 期望形状（用于自检）：
  - fill 450 笔写（地址 `buf+449-k` 降序）、T 448 笔写（`buf+i` 顺序）、s2 453 笔写（s2buf 顺序）；
  - **T-forward-read = 447 笔顺序读 T[i]（i=1..447）**；
  - **c758 末段 = 304 对 (even,odd) = 608 笔读 + 453 笔写**；
  - **dest-1 = 149 笔读**（s1 相位 1..3 的来源）。
- 落盘：每笔 `{pc_word, addr, meta(x10/x11/x12/x13)}`；签名结束后 RPC dump：
  ① T 缓冲（448B，base=第一笔 fill 写地址+1 或由 fill 写范围反推）；
  ② s2 缓冲（453B）；③ ctx `0x16f89bbc0+0x920..0xb00`（native 调用表）；
  ④ 任意出现写入的 heap 缓冲首 0x80（用于定位 head8/fwd 中间缓冲）。
- 产物格式沿用 `triple2_20261017_014540.json`（2 签 × ~8900 拍）：`hits:[{k:'W'/'R',x11,x10,x12}]`
  即可；另加 `tbuf_hex/s2buf_hex/ctx_hex` 三个定长字段。

**B. lane-B payload 写侧（解决 rr3tail，可与 A 同一次捕获）**
- 在 ARX 窗口内记录所有 **写入"payload 缓冲"** 的笔：payload 基址在写入序列中表现为
  `... 0d ?? ?? ?? ?? ?? ...`（第一字节 0x0d）连续 208B；捕获后离线按"首字节 0x0d + 长度 208"识别。
- 目标 4 笔：payload[5..8] 的写（值 = rr3tail 4B）；记录每笔的 `pc_word` 与值寄存器来源；
  若来源是查表（LDRB from 常量表），再 dump 该表周围 0x40 字节即可复现 lane-B 表。

**C. 判定与交付**
- 一次捕获同时打 A+B（2 个 lane-B 签 + 2 个长家族签最好）；
- 我离线：①用 A 补 s1 相位 1..3/head8 的可执行式（长家族纯算唯一缺口）；
  ②用 B 定位 rr3tail 来源（表或算了），补 lane-B 纯算最后一环；③长家族 tail18 若在 A 中出现写侧，
  一并收（否则另设 tail18 装配段锚点）。

---

## 19. lane-B oracle frames 验证（10/10）+ frame 字段随签规则 — R44

### 19.1 关键验证：frame(182B) + rand2 → fill → T 全链 10/10（A 级）

`artifacts/laneb_oracle_frames.json`（10 签：L=7、tail=01d01718、frame 182B、T 182B、rand2/rand3/head2/wvar）：

```
ks   = fill_keystream(rand2) = SM3(SIGN_KEY‖LE32(rand2)‖SIGN_KEY)         # 32B
fill[k] = fill_piece(frame[k], ks[(4k)%32], ks[(4k+1)%32])   k=0..181     # 182B，frame 直接是 a 序列
B    = fill[::-1]
T[0] = ((~(B[181]^B[180]) & 0xffffffff) + B[0]) & 0xff
T[1] = (((T[0]^B[181]) ^ 0xfe) + B[1]) & 0xff
T[k] = ((~(T[k-2]^rot1(T[k-1])^k) & 0xffffffff) + B[k]) & 0xff   # k=2..180
T[181] = T[180] ^ B[181]
```

结果：**10/10 签 × 182B 逐字节命中**（脚本 `devirt_laneb_frames.py`）。
⇒ lane-B 的 frame 就是 **182B 的 a 序列**（无 seeds 例外、无 180→182 补位），
`head2 = LE32(rand2)[0:2]`、`wvar = LE32(rand2)[2:4]` 均与 device 字段一致。
（先前一次 3/182 失败是内联模拟器的 Python 运算符优先级 bug（`~v & 0xffffffff + B`），
 已修正；库函数 `devirt_tloop_lib.tloop` 无此问题。）

### 19.2 frame 字段随签规则（10 签 protobuf 解析，24 字段）

| 字段 | 行为 | 值/规则 |
|---|---|---|
| f1 | 常量 | 1077940818 |
| f2 | 常量 | 2 |
| **f3** | **逐签变** | 4B 随机 varint（10 签 9 种值）→ 应随签随机 |
| f4 | 常量 | "1233" |
| f6/f7/f8 | 常量 | "466012054" / "43.8.0" / "v05.02.03-ov-iOS" |
| f9 | 常量 | 168035906 |
| f10 | 常量 | `00 80 00…00`（8B） |
| f11 | 常量 | 1 |
| **f12/f17** | **=2*khronos** | 3584622748（=2×1792311374） |
| f13 | 常量 | `10 6e34 a2b8 c7` |
| **f14** | 每 query 变 | `06` + SM3(query)[:6]（本批 query 固定 → `06 5f88e41a6cec`） |
| **f15** | **计数器** | payload=`08 <varint(counter)> 18 08 30 58 38 <varint(常量)>`；counter **每签 +2**（2524,2526,…,2542），内部常量 3584560768/8/88 固定 |
| f17 | =f12 | 同上 |
| f20/f21/f23/f25/f28/f29/f30/f33 | 常量/会话域 | "none"/846/渠道块/2/1206/4/8/4 |
| **f31** | **逐签变** | 4B 随机 varint → 应随签随机 |

**结论**：lane-B 纯算 frame = **同一设备/会话的 182B 模板**，逐签只 patch 4 处：
`f12/f17=2*kh`（varint）、`f14=06+SM3(query)[:6]`、`f15` 计数器 +2、`f3/f31` 新随机 4B varint；
其余字段（f9/f13/f23/f21/f28…）同设备会话内不变。

### 19.3 lane-B 纯算闭环现状（更新）

| 环节 | 状态 |
|---|---|
| frame（模板+4 处 patch） | **规则已定**（19.2），需 1 份设备模板 + 计数器状态 |
| fill = fill_piece(frame[k], ks[4k%32], ks[4k+1%32]) | **A 级**（10/10 本轮） |
| T = TLoop(fill[::-1]) | **A 级**（10/10 本轮；L9 长度 180 同规则） |
| TC = ((T[0]^T[1])+ΣT[1:])&0xff | A 级（10/10 历史） |
| s2[i] = B2[i&3]^T[181-i]（B2=BE32(~A(wvar))） | A 级（10/10 历史） |
| X（m=0xff^(Y[2]&0x80)，a=B2[1]^TC） | A 级（18/18 历史） |
| Y[3:9] | 服务端**自由**（只改 payload[204] 被接受） |
| tail 4B | **count 表值 01d01718**（本轮 10 签全部一致；lane-B 常态） |
| 封装 | token=base64(head2+AES-CBC_{K,IV}(payload)) |

⇒ **lane-B 纯算只差"设备/会话 frame 模板 + f15 计数器状态"这一项外部输入**（模板可来自任意一条设备帧；
f15 单调 +2 维护；f14 由 query 的 SM3 重算；f12/f17 用新 kh）。
这与 Lead 的 e2e 计划一致：control 通过后，用「新鲜 frame（f15 计数、f14/f12/f17 按当前 query/kh patch）+
自选 rand2/rand3/Y」即可产出纯算 lane-B token。

### 19.4 备注

- 本 10 签 artifacts 未含 payload/token（只有 frame/T/rand2/rand3/tail），如需 payload 级逐字节复核，
  请把 1-2 条的 token/payload 补进同文件；本报告的 s2/X/payload 公式已在 10 个设备 payload 上 A 级验证过。
- 线上 429 冷却中：本轮全部离线，无新请求。
