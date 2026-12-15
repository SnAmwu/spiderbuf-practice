# `[R29+0xad0]` 的 STORE 字段检索

离线静态。没有连设备。没有再扫 ARM `STR`、基址 R29、立即数 `0xad0`。

问题：谁用 VM STORE 把 u32 写入帧槽 `[R29+0xad0]`。该槽的值在已有材料里等于 `len(s2)+16-L`。本轮只查字节码字段里的偏移，不推 L 的公式。

## 用的 STORE 编码

偏移来自指令字的位域，不是 ARM 立即数。公式与 `scripts/tk_r258e_vmdis.py` 的 `[D]` 锚定、以及 `docs/vm/VM_INTERPRETER_SPEC.md` §3.5 的 handler 反汇编一致。`scripts/tk_r260_pieces.py` 的 `op04` / `op39` / `op2c` 是同一组。

| opcode | 语义 | 基址 | 源 | 偏移 |
|---|---|---|---|---|
| `0x04` STR32 | `mem32[Ra+sxth(imm)] = (u32)Rs` | `(w>>27)&0x1f` | `((w>>22)&0x10)\|((w>>12)&0xF)` | `sxth(((w>>16)&0x1f)\|((w>>1)&0x3e0)\|((w>>11)&0x7c00)\|((w<<4)&0x8000))` |
| `0x39` STR64 | `mem64[Ra+sxth(imm)] = Rs` | `((w>>27)&0x10)\|((w>>7)&0xF)` | `((w>>2)&0x10)\|((w>>17)&0xF)` | `sxth(((w>>26)&0x1f)\|((w>>6)&0x3e0)\|((w>>11)&0x7c00)\|((w>>1)&0x8000))` |
| `0x2c` STRB | `mem8[Ra+sxth(imm)] = (u8)Rs` | `((w>>27)&0x10)\|((w>>22)&0xF)` | `((w>>17)&0x10)\|((w>>12)&0xF)` | `sxth(((w>>21)&0x3e0)\|((w>>6)&0x7c1f)\|(((w>>11)&1)<<15))` |

对照：已知加载字 `e8563402`（opcode `0x02`）用 `imm_02` 解出基址 R29、目的 R3、偏移 `+0xad0`。同一页 `artifacts/vm_bytecode_full_032325.json` 的 `0x12a204d04` 就是这个字。STR64 样本 `e03e06f9` 解出 `[R29+0x418]`，与 `artifacts/r70_full_disasm.txt` 一致。

`scripts/tk_vm_interp.py` 里另有一版 STRB：`imm=(w>>6)&0x3f`，最大 `0x3f`，写不出 `0xad0`。本轮按 handler 的 16 位公式扫；6 位公式本身也不可能是这个槽的写入。

META 二级子操作在 `tk_r260_pieces.py` 的表里是寄存器 ALU / 跳转，不是 `mem[Ra+imm]=Rs`。`0x16` / `0x29` 在同一文件里是比较和 qword 内字节装填，没有按帧 STORE 去套。

命中条件：上述三类里，解码后的有符号偏移等于 `+0xad0`。基址不限 R29。

## 结果

**没有找到写入指令。** 三类 STORE 的偏移字段等于 `+0xad0` 的次数都是 0。没有源寄存器，也就没有更早 step 里的源值可以读。不能判断源是常量、计数器还是另一个槽。

### 字节码映像

每个对齐 u32 都按上表解码，数据区里碰巧低 6 位像 opcode 的字也算在内。0 命中包含这些碰撞，不是只数了已执行的指令。

| 材料 | 范围 | u32 数 | STR32 / 其中基址 R29 | STR64 / R29 | STRB / R29 | 偏移 `+0xad0` |
|---|---|---:|---:|---:|---:|---:|
| `artifacts/vm_bytecode_full_032325.json` | `0x12a1f5000`–`0x12a225fff`，49 页 | 50176 | 756 / 261 | 4298 / 3972 | 838 / 117 | 0 |
| `artifacts/vm_bytecode_full_031920.json` | `0x101ded000`–`0x101e1cfff`，48 页 | 49152 | 143 / 2 | 153 / 0 | 186 / 0 | 0 |
| `binary_analysis/s1_prog_0x12714b1d0.bin` | `0x12714b1d0` 起 464 字节 | 116 | 0 / 0 | 0 / 0 | 6 / 0 | 0 |
| `binary_analysis/s2_prog_0x127148cf4.bin` | `0x127148cf4` 起 116 字节 | 29 | 1 / 1 | 0 / 0 | 1 / 0 | 0 |

032325 这一段就是含该加载的程序缓冲。加载点 `0x12a204d04` = 字 `e8563402`。同一缓冲里有数以千计的 `[R29+imm]` STR64，没有一条 imm 是 `+0xad0`。

s2 这 116 字节里，加载在 `0x127148d04`（`LDR32S [R29+0xad0]`，字 `e8563402`）。其中唯一的 STR32 是 `0x127148d00`，字 `e80814c4`，解出来是 `[R29+0x268], R4`，不是 `0xad0`。STRB 是 `0x127148d60`，`[R8+0]`，字 `0200102c`。

### 已解码文本

这些文本用的是同一套位域反汇编。`+0xad0` 只出现在加载上。

| 文件 | 范围 | `+0xad0` |
|---|---|---|
| `artifacts/r70_full_disasm.txt` 段 D | 执行过的字，加载在 `0x127146f28` 至 `0x127148d04` | 18 处去重 PC，全部是 `LDR32S`，没有 STR32/STR64/STRB |
| `artifacts/vm_subroutine_A_disasm.txt` | `0x12a1fa70c`–`0x12a1fe0f8` | 0 |
| `artifacts/vm_subroutine_B_disasm.txt` | `0x12a1fe420`–`0x12a2026f8` | 0 |
| `artifacts/vm_subroutine_C_disasm.txt` | `0x12a204878`–`0x12a206fc8` | 3 处加载：`0x12a204b14`、`0x12a204cb0`、`0x12a204d04`，形式是 `R?=s32(mem32[R29+0xad0])`。没有 `mem*[R*+0xad0]=` |
| `artifacts/vm_opstream_translated.txt` | 020110 那次 opstream 的译文 | 字符串 `0xad0` 为 0 |

### opstream / optrace

下表是执行实例数（循环会重复计数），不是去重后的静态条数。静态条数已经在上面的页扫描里。

| 文件 | OP 字 | PC | STR32 / R29 | STR64 / R29 | STRB / R29 | 偏移 `+0xad0` |
|---|---:|---|---:|---:|---:|---:|
| `artifacts/r70_optrace.txt` | 33564 | `0x127142100`–`0x127149bb8` | 2646 / 2640 | 2592 / 2592 | 859 / 16 | 0 |
| `artifacts/r45_optrace.txt`、`artifacts/r45c_optrace.txt` | 同上 | 同上 | 同上 | 同上 | 同上 | 0 |

这三份的（PC，指令字）序列 SHA-256 前缀都是 `22f8fb5576ea6240`，是同一条迹的三份副本。

| 文件 | OP 字 | STR32 / R29 | STR64 / R29 | STRB / R29 | 偏移 `+0xad0` |
|---|---:|---:|---:|---:|---:|
| `artifacts/r35_optrace.txt` | 32705 | 2646 / 2640 | 2592 / 2592 | 0 / 0 | 0 |
| `artifacts/optrace_regs_fixed.txt` | 32705 | 2646 / 2640 | 2592 / 2592 | 0 / 0 | 0 |
| `artifacts/optrace_020110.txt` | 2278 | 55 / 52 | 657 / 657 | 0 / 0 | 0 |
| `artifacts/optrace_regs_020110.txt` | 2278 | 55 / 52 | 657 / 657 | 0 / 0 | 0 |
| `artifacts/optrace_new.txt` | 2278 | 55 / 52 | 657 / 657 | 0 / 0 | 0 |
| `artifacts/vm_opstream_020110.json` | 1496（136 条 × 11 字） | 243 / 0 | 6 / 0 | 23 / 0 | 0 |

`optrace_020110.txt` 的 PC 从 `0x129922100` 到 `0x12991e18c`。`optrace_new.txt` 从 `0x12a1fe100` 到 `0x12a1fa18c`。opstream 条目地址在 `0x129922xxx`。

## 还缺什么

写入这条 u32 的指令不在上列字节码和 opstream 里。已有记录里，h198 的栈在循环拍之前已经是 477，写它的 PC 不在已采 step 中；本轮没有重测那两件事，也没有从 step 里读出源寄存器。

缺的是：这段程序映像之外、第一次 `LDR32S [R29+0xad0]` 之前，把该 u32 写进槽的那条指令，以及它的源在写入当时的值。本轮没有 L 的新公式。
