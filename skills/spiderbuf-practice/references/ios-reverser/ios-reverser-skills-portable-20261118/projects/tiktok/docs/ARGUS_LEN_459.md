# X-Argus：459 / 461 长度点的静态定位（2026-10-15）

只找把长度设成 459（`0x1cb`）或 461（`0x1cd`）、并且这个长度用于 Argus pieces 或 S1 缓冲的指令或 VM 立即数。不连设备。不改 README。不再把 pieces 和帧做异或，不再跑 `fill_piece`。

已否定的长度差见 `docs/ARGUS_S1_FRAME_GAP.md`：h41、h48 的 S1 是 461，pieces 是 459，帧是 370。重放路径的 197 字节填充对不上设备 S1。本轮没有重测那两件事。

## 结论

**没有找到这样的长度点。** 已锚定的 VM 立即数公式扫完现有 optrace 和 VM 反汇编，`0x1cb` / `0x1cd` 的次数是 0。ARM 文本里出现的同值常量都有排除理由：要么是 Ladon / node 调度里的不透明谓词，要么是 mapout 冷路径上成组出现的状态码。没有一条把 459 或 461 写成 pieces 或 S1 缓冲的长度。

本轮没有用 query、body、khronos、显式 rand#2、rand#3 装配一条 X-Argus。整条 token 仍未纯算。没有 3 条未见真 token。

## 检索范围

VM 立即数只用已经锚定的位域，公式在 `scripts/tk_r258e_vmdis.py`：`imm_23`（ADDI）、`imm_17`（ORI，无符号）、`imm_20`（ALUS）、`imm_02`（LDR32S）、`imm_2a`（LDRB）、`imm_04`（STR32）、`imm_39`（STR64）、`imm_36`（LDR64）、`imm_2c`（STRB，`docs/vm/VM_INTERPRETER_SPEC.md` §3.5）。命中条件是解码后的立即数等于 `+0x1cb` 或 `+0x1cd`。ORI 用无符号 16 位，同样要求等于这两个值。地址偏移等于这两个数也算进扫描；结果仍是 0，所以没有“偏移碰巧是 459”的漏记。

META（主 opcode `0x22`）里已经写明的立即数是 5 位移位计数，最大 31，装不下 459。`docs/vm/VM_INTERPRETER_SPEC.md` 把 ALUI（`0x21`）和其他部分解主 opcode 标成字段角色未定。这些字没有另造公式。重放迹里落在锚定公式之外的，主要是 META，加上 ALUI：`optrace_020110.txt` 系 29 次，`optrace_regs_fixed.txt` / `r35_optrace.txt` / `r45_optrace.txt` / `r45c_optrace.txt` / `r70_optrace.txt` 各 46 次，另有 1 次主 opcode `0x16`。

| 材料 | 范围 | 规模 |
|---|---|---|
| `artifacts/r70_full_disasm.txt` | 段 A `0x12713c160`–`0x12713e950`，B `0x127142100`–`0x12714241c`，C `0x127144c00`–`0x127144c7c`，D `0x127146700`–`0x127149bb8`，E `0x12714afd0`–`0x12714b394` | 2,894,233 字节 |
| `binary_analysis/ida_out/r47_s1_prog_disasm.txt` | `0x12714b1d0`–`0x12714b39c` | 116 行 |
| `artifacts/vm_subroutine_A_disasm.txt` | `0x12a1fa70c`–`0x12a1fe0f8` | 3,708 行 |
| `artifacts/vm_subroutine_B_disasm.txt` | `0x12a1fe420`–`0x12a2026f8` | 4,279 行 |
| `artifacts/vm_subroutine_C_disasm.txt` | `0x12a204878`–`0x12a206fc8` | 2,517 行 |
| `artifacts/vm_opstream_translated.txt` | `0x12991c288`–`0x129928850` | 136 行 |
| `artifacts/vm_re/vm_key_disasm.txt` | `0x25e47140`–`0x260d73bc` | 519 行 |
| `docs/invoke_disasm.txt` | `0x2609f678`–`0x260a0674` | 1,024 行 |
| `binary_analysis/ida_out/r152_slots_disasm.txt` | `0x25fd36e8`–`0x274f7228` | 2,629 行 |
| `binary_analysis/ida_out/r83_worker_disasm.txt` | 入口 `0x148c2f99c`，命中点 `0x148c30410` | 1,026 行 |
| `binary_analysis/ida_out/r86d_ladonfn_disasm.txt` | ladon fn，运行时基址 `0x146b88c70` | 1,614 行 |
| `binary_analysis/ida_out/*.txt`、`*.md`、`*.json`、`*.asm`、`*.lst`、`*.inc`、`*.c`、`*.h` | 214 个文本文件 | 6,307,379 字节 |
| `artifacts/optrace_020110.txt`、`optrace_regs_020110.txt` | OP 2,278，PC `0x12991c160`–`0x12992b060` | 立即数命中 0 |
| `artifacts/optrace_new.txt` | OP 2,278，PC `0x12a1f8160`–`0x12a207060` | 立即数命中 0 |
| `artifacts/optrace_regs_fixed.txt`、`r35_optrace.txt` | OP 32,705，PC `0x12713c160`–`0x12714b394` | 立即数命中 0 |
| `artifacts/r45_optrace.txt`、`r45c_optrace.txt`、`r70_optrace.txt` | OP 33,564，同一 PC 段；后两份各有 LD 7,622 | 立即数命中 0，LD 值等于 `0x1cb`/`0x1cd` 的次数是 0 |
| `artifacts/r37_storm_optrace.txt` | 空文件 | 0 条 OP |

`r45c_optrace.txt` 与 `r70_optrace.txt` 的（PC，指令字）序列和 `docs/ARGUS_LEN_SLOT_STORE.md` 所记的同一条重放迹一致。寄存器快照按 `scripts/tk_vm_interp.py` 的布局读：`REGS` 后 32 个小端 u64。

S1 程序正文 `r47_s1_prog_disasm.txt` 里唯一的小加数是 `0x12714b1f8` 的 `R5 = R5 + 0x1`。没有 `+0x1cb` 或 `+0x1cd`。

## 重放迹里短暂等于 459 / 461 的寄存器

这些值不是立即数。它们出现在 `r70_full_disasm.txt` 已经标成 `x197` / `x194` 的重放环里，也就是已否定的 197 字节路径。全迹 15,993 条 REGS 里，寄存器低 32 位恰好是 `0x1cb` 或 `0x1cd` 且高 32 位为 0 的快照只有 18 条。

| 快照 PC | 字 | 指令 | 看到的变化 |
|---|---|---|---|
| `0x12714b150` | `0xa0420362` | META sub `0x0d`：`R1 = R1 + R20` | R21 从 `0xb9` 变成 `0x1cd`。这条字写的是 R1，立即数不是 461。前一条 `0x12714b148` 是 `ALUS R21, R22, +0x21`，立即数是 `0x21` |
| `0x12714b2e0` | `0xb94a0362` | META sub `0x0d`：`R5 = R5 + R23` | 同 PC 上 R7 一次从 `0x1cc` 到 `0x1cd`，另一次从 `0x1ca` 到 `0x1cb`。先经过 461，后经过 459，不是把长度固定成其中一个 |
| `0x12714b2f4` | `0xb9cc0362` | META sub `0x0d`：`R6 = R7 + R23` | R5 从 `0x143` 变成 `0x1cb` |
| `0x12714b2f0` | `0x314a0722` | META sub `0x1c`：`R5 = R6 ^ R5` | R5 从 `0x4` 变成 `0x1cb`。这是异或结果 |

`r70_full_disasm.txt` 里十进制 459 和 461 各出现两次，都是执行序号：`seq 459` 对应 `0x127146ae4` 的 `STR64 [R29 + 0xaf8], R1`，`seq 461` 对应 `0x127146aec` 的 `ADDI R18, R29, +0xaf8`。偏移是 `0xaf8`，不是长度 459 或 461。

## 排除掉的 ARM 常量

下面每个地址都在 `binary_analysis/ida_out/` 的文本里。同一条指令被多份 defrag 重复收录时，只记一处文件 VA。

### Ladon 调度里的不透明比较

`r257_clusterB_decomp.txt` 的 `0x26095C3C`（同一条也在 `r86d_ladonfn_disasm.txt` 的运行时地址 `0x146b89c3c`，以及 `r219_cff_graph.txt` / `r230_cff_states.txt` 的状态块 `#160`）：

```
0x26095C3C  mov w8, #0x1cd
0x26095C40  ccmp w9, w8, #0, ls
0x26095C44  mov w8, #7
0x26095C48  mov w9, #0x34
0x26095C4C  csel w8, w9, w8, gt
```

`w9` 来自刚写入 `0xf4` 的栈槽。`0x1cd` 只参加这次 `ccmp`，下一条就把 `w8` 改成 7。同一块前面还有 `mov w8, #0x1a2`、`mov w8, #0xf4`。这是 Ladon CFF 的不透明谓词，不是缓冲长度。

`r222_lin_26048080.txt` 的 `0x26048410`（`r49_0x2604809c.txt`、`r86b_core_0x2604809c.txt` 同一字；`r83_worker_disasm.txt` 的 `0x148c30410` 是同一形态）：

```
mov w8, #0x87
stur w8, [x29, #-0xa0]
ldur w9, [x29, #-0xa0]
cmp w9, #0x1cb
b.lt
```

被比较的 `w9` 就是刚写入的 `0x87`。`0x87 < 0x1cb` 恒成立，`b.lt` 是恒跳的不透明边。后面是 `madd` / `umull` / `msub #0x51`。不是长度比较。

### 不透明谓词的立即数池

`r118_b64h_0x260254ac_defrag.txt` 的 `0x25fc6e44`，以及 `r101_prod_runform_defrag.txt` 的 `0x14725ae44`，都是：

```
mov w0, #0x8e
mov w1, #0x1cd
mov w2, #0x1bc
```

同一块还有 `w11=#0x1e0`、`w12=#0x1ae`、`w15=#0x173`、`w16=#0x26`、`w17=#0x188`。随后真正 `str` 的是 `w11`/`w12`/`w15`/`w16`，喂给 `umull` 与 `#0x13` 的 `msub`。`w1` 没有被当成大小参数存下去。`0x25fc6e44` 落在 AES 函数 `0x25fc6c50` 附近的 defrag 块里。

`r118` 另有一条 `add x1, x1, #0x459`。这是十六进制 `0x459`（十进制 1113），不是 459。`r257` 里的 `25F459CC` 是地址里带有数字 459，不是立即数。

### nodeb8 与 syscall 桥里的成对状态字

`docs/VM_PROGRESS.md` 把 `0x260b507c`（`r154_dec_nodeb8_260b507c.txt`）记成节点编排，不是哈希。这里的 459/461 都是不透明谓词的一对 dword：

| 地址 | 指令 | 排除 |
|---|---|---|
| `0x260b6b8c` | `MOV W8, #0x1CD`；`STR [X19,#0x6E4]` | 配对槽写成 96。反编译是 `v5+1764 = 461`、`v5+1760 = 96`，循环条件看的是 `1760 <= 233`，461 只进入 `% 0x13` 的乘积 |
| `0x260b82a8` | `MOV W8, #0x1CB`；`STR [X19,#0x8C0]` | 配对 121。条件是该槽 `>= 125`，459 使比较恒真，循环体是 `% 0x51` |
| `0x260be658` | `MOV W8, #0x1CB`；`STR [X19,#0x10AC]` | 配对 `0xA2`，随后 `CMP` 的是 `0xD6`，再进同一类 `umull` |
| `0x260c0548` | `CMP W9, #0x1CB` | `W9` 刚从槽里读出，该槽上一条写成 `0x12F`（303）。反编译把循环写成 `v5+4768 <= 459`，而 `4768` 被写成 303。303 与 459 的比较恒真 |

`r159_dec_26011efc.txt` 是 `0x26011EFC`，`VM_PROGRESS.md` 记成 VM syscall/libc 桥（`_opendir` / `_getenv`）。

- `0x26012708`：`MOV W8, #0x1CB`，`STR [X19,#0x638]`，旁边槽是 14，然后 `CMP W9, #0xE8` 再 `mul`。反编译在 `___opendir2` 回调之后把 `v3+1592` 写成 459。紧挨着的 `strlen` 量的是解出来的字符串，长度参数不是 459。
- `0x26013a20`：`MOV W8, #0x1CD`，`STR [X19,#0x744]`，配对 `0x141`（321）。循环条件是配对槽 `<= 13`。321 与 13 的比较不成立，461 只留在模运算的另一个 dword 里。

### mapout 冷路径上的成组状态码

`r98_mo_h8b498_defrag.txt` 在 `0x146fe47f8` 的 `ret` 之后：

```
0x146fe47fc  mov w19, #0x1cd
0x146fe4824  mov w0, #3
0x146fe4828  mov w2, #0x1cd
0x146fe482c  bl  #0x1454bc180
```

下一块用 `#0x1d2`，再下一块用 `#0x1d3`，`w0` 都是 3，调用目标相同。`r98_mapout_defrag.txt` 与 `r98_mo_h8d098_defrag.txt` 是同一处。461 是这组状态码里的一个，不是单独的缓冲长度。

`docs/vm/H29_ENTRY_SEED_20261014.md` 里的 `0x1BD→0x1C5→0x1CB→0x1CC` 是快照里的单调计数值，不是指令立即数。

## 纯算

长度点没有落到 pieces 或 S1 上。ALUI 与其余未锚定主 opcode 没有新公式，不能从它们推出 459。本轮没有整段 token，也没有逐字节对拍。整条 token 仍未纯算。
