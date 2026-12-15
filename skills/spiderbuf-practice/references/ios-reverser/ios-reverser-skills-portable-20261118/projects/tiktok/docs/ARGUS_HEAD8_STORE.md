# X-Argus：head8 的 8 字节写入点（2026-10-15）

只找一件事：哪条指令或 VM store 把 8 字节 head8（fwd 前 8 字节，`[W4 W4]`）写入缓冲，以及写入前源寄存器从哪来。不连设备。不改 README。不改 `scripts/tk_argus_pure_final.py` 的 `sign_argus`。不扫 `tk_fr` 页。不重验 `head8 = untransform(s2)[0:8]`。

## 结论

没有找到把原始 8 字节 head8 写进 fwd 缓冲的生成式指令。

已执行的 S2 环里有一条 STRB。它写入的是「fwd 里已经存在的那个字节 XOR mask」，目标是 S2 输出缓冲。源寄存器是这个异或结果。这是正向变换的落笔，不是从 rand、query、body 或 khronos 生成 head8。

fwd 头 8 字节在带 LD 的 optrace 里只作为 LDRB 出现，8 个值都是 `0x00`。这是 061324 重放，该会话已发表的 W4 为 `00000000`。这些文件没有 ST 行，看不到谁把这 8 个字节写进 `0x2200015b0`。h41 的 head8 `00c2223c0e0717cd` 不是这条重放的值。

整条 token 仍未纯算。

## 环内那条 STRB

材料是 `artifacts/r70_full_disasm.txt`，LD 地址来自 `artifacts/r70_optrace.txt` 与 `artifacts/r45c_optrace.txt`。两份 optrace 的 OP 都是 33564 条；r45c 的 LD 条数与 r70 同为 7622。`artifacts/r45_optrace.txt` 没有 LD 行，地址不从它读。

| 项 | 值 |
|---|---|
| VM PC | `0x127148d60` |
| 指令字 | `0x0200102c` |
| 执行次数 | 205（seq 36495..41391） |
| 解码 | `mem8[R8 + 0] = (u8)R1` |
| 原生落点 | handler `0x25ffc444`，体在 `0x25ffc4dc`：`strb w11, [x10, x9]` |

原生这一条在 `artifacts/vm_re/listings/handler_25FFC444_MISC2C.asm` 和 `binary_analysis/ida_out/r43_0x25ffc4dc.txt`。`w11` 从 VM 寄存器堆按源寄存器号取出。它是所有 STRB 共用的写字节，不是 head8 的专用生成式。

同一拍里，R1 在写入前按这个顺序得到：

1. `0x127148d44`，字 `0x3000602a`：`LDRB R6, [R6+0]`。读的是 fwd 字节。末 8 拍的有效地址从 `0x2200015b7` 降到 `0x2200015b0`，8 个值都是 `0x00`。r70 里这 8 次 LD 的序号是 41214、41238、41262、41286、41310、41334、41358、41382。
2. `0x127148d58`，字 `0x0800102a`：`LDRB R1, [R1+0]`。读 mask 字节。与最后一拍（地址 `0x2200015b0`）配对的 mask 读是序号 41388，地址 `0x16e0c7edb`，值 `0xff`。
3. `0x127148d5c`，字 `0x09820722`：`R1 = R1 XOR R6`。
4. `0x127148d60` 把这个 R1 按字节写入 `[R8+0]`。

R8 不是 fwd 头。`0x127148d3c` 是 `LDR64 R8, [R29+0x330]`。槽地址 `0x16e0c7ef0`，环内值 `0x2200014a0`。下一条 `0x127148d40`，字 `0x40900362`，是 `R8 = R2 + R8`。`R2` 在 `0x127148cf4` 被置 0，每拍在目的地址算完之后加 1。写出的位置是 S2 输出游标，基址 `0x2200014a0`。

fwd 基址来自 `0x127148d30`，`LDR64 R7, [R29+0x538]`，随后 `R6 = R4 + R7` 再做上面的 LDRB。槽地址 `0x16e0c80f8`。环内（seq 36479 起）这个槽的值是 `0x2200015b0`。更早两次读是别的指针：seq 1930 为 `0x220000840`，seq 11507 为 `0x220000b10`。已执行反汇编里，立即数 `+0x538` 只出现在这两处 LDR64（`0x127147ed0`、`0x127148d30`），没有 `STR* [R29+0x538]`。指针是在 seq 11507 和 seq 36479 之间进槽的；写指针的那条指令不在这份立即数存储里。那是指针槽，不是 8 字节数据。

环开始之前的 STRB 也不是这 8 字节：

| PC | 字 | 解码 |
|---|---|---|
| `0x127148c70` | `0xe34017ac` | `mem8[R29+798] = R1` |
| `0x127148c78` | `0xe340276c` | `mem8[R29+797] = R2` |
| `0x127148c80` | `0xe340272c` | `mem8[R29+796] = R2` |
| `0x127148c88` | `0xe34016ec` | `mem8[R29+795] = R1` |
| `0x127148cb8` | `0xb342042c` | `mem8[R29+2448] = R0` |

## 这条为什么不是生成式

STRB 的两个输入都是已经在内存里的字节：fwd 字节，以及栈上的 mask。末 8 拍读到的 fwd 头是 8 个 `0x00`。写出的是这些字节和 mask 的异或，目的地是 S2 缓冲。它不写出 h41 的 `00c2223c0e0717cd`，也不把原始 8 字节写入 `0x2200015b0`。

`untransform(s2)[0:8]` 本轮没有再验。那条定义是从 s2 尾部逆读。本轮这条是正向环：读 fwd，写 S2。方向相反，同样不生成 head8。

## 已查范围

optrace 都没有 ST 行。下表是行首事件种类。

| 文件 | 行数 | 事件 |
|---|---:|---|
| `artifacts/r70_optrace.txt` | 42501 | OP 33564，LD 7622，CALL 1313，LDERR 2 |
| `artifacts/r45c_optrace.txt` | 42501 | 同上 |
| `artifacts/r45_optrace.txt` | 34877 | OP 33564，CALL 1313 |
| `artifacts/r35_optrace.txt` | 34018 | OP 32705，CALL 1313 |
| `artifacts/optrace_regs_fixed.txt` | 34018 | OP 32705，CALL 1313 |
| `artifacts/optrace_020110.txt` | 2418 | OP 2278，CALL 140 |
| `artifacts/optrace_regs_020110.txt` | 2418 | 同上 |
| `artifacts/optrace_new.txt` | 2418 | 同上 |

对 `0x2200015b0`–`0x2200015bf` 的 LD，r70 里有 16 次，都在 PC `0x127148d44`。其中 `0x2200015b0`–`0x2200015b7` 这 8 次是 `0x00`。没有第 9 次，也没有写记录。

VM 反汇编：

| 文件 | 范围 | 和这条 8 字节的关系 |
|---|---|---|
| `artifacts/r70_full_disasm.txt` | 段 A–E，`0x12713c160`–`0x12714b394` | 上面的 STRB 与 LDRB 在段 D |
| `artifacts/vm_subroutine_A_disasm.txt` | `0x12a1fa70c`–`0x12a1fe0f8`，store 749 | 相邻两条同基址、同源、偏移正好差 4 的 STR32：0 对 |
| `artifacts/vm_subroutine_B_disasm.txt` | `0x12a1fe420`–`0x12a2026f8`，store 962 | 同上，0 对 |
| `artifacts/vm_subroutine_C_disasm.txt` | `0x12a204878`–`0x12a206fc8`，store 721 | 同上，0 对 |
| `artifacts/vm_re/vm_key_disasm.txt` | `0x260d6700`–`0x25fc6938` | store 行 0 |

`binary_analysis/ida_out/` 有 216 个文本文件。文件名里没有 `head8`、`15b0`、`260d9b2c`。按文件名打开并读过正文的是：

| 文件 | 正文里和存储有关的内容 |
|---|---|
| `r43_0x25ffc4dc.txt` | `0x25ffc4dc: STRB W11, [X10, X9]`，即上面的共用写字节 |
| `r43_0x260db5e8.txt` | `call_once` 之后 `BL rand`，然后 `RET`。没有 8 字节缓冲存储 |
| `r82f_decompile_0x26080d30_ladon_w4.txt` | 锁上读 `a1+0x188` 的 u32。没有缓冲写入 |
| `decompile_0x260463d0.txt` | `0x260463f4: STR W4, [X19,#0xC]`。这里的 W4 是 ARM 参数寄存器，随即还有 `STP` 保存别的寄存器。不是字段 W4，也不是 8 字节 head8 |

其余文本按字节针扫过：`memcpy` 出现在 7 个文件，`STRB` 出现在 51 个文件。没有一条被标成 head8 的生成式写入。`260d9b2c` 这个地址串在这 216 个文件里是 0 次。

## 纯算

query、body、khronos、显式 rand#2、rand#3 没有在本轮独立产生一条 X-Argus。没有整段 token 的逐字节对拍，也没有 3 条未见签。找到或没有找到这条 STRB，都不说明整条 token 已从 query 纯算。整条 X-Argus 纯算未交付。

## 本轮没有做的事

没有连设备。没有扫 `tk_fr`。没有改 README。没有改 `sign_argus`。没有重验 `untransform(s2)[0:8]`。
