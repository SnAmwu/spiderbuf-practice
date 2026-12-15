# 21.3.0 VM#1 (0x10CD78BA4) 反虚拟化（task-123）

- 材料：`projects/soda_music/ipa/SchubertAppStore_21.3.0`（`__text 0x100008000..0x10EA74A7C`）
- 脚本：`projects/soda_music/scripts/vm1_2130.py`（tables/program/unicorn 一站式）、复用 `scripts/vm2130_cff.py`（Mach-O 解析/反汇编）
- 数据：`projects/soda_music/devirt/vm1_2130/`
  - `tables.json`（两张 opcode 表 64×2 项 + 状态常量）、`program.json`（VM 程序 256 指令字解码）、`handlers.json` + `disasm/handlers.txt`（94 个 handler 块反汇编）、`opcode_semantics.json`（64×2 opcode→语义表）、`unicorn/replay.json`

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **VM#1 是 threaded-code（线索码）寄存器 VM**（不是 cff 那种惰性解密器）：prologue → opcode 表 → `dispatch: entry=table[idx]; target=entry-state; br x15`；**两张 64 项 opcode 表**（一对 opcode：每 32-bit 指令字低 6 位 + 次 6 位） | 实证（反汇编 + unicorn） |
| 2 | **静态求值全部成立**：`f_pc=0xA061440A061440`、`derived=0xFFFFFFFF_FFAA3F30`、**`state=0x19637`**、`table0=**0x1123B5B00**`（`*(0x115824530)+derived`）、`table1=**0x1123B5D00**`（`*(0x115824538)+derived`）、`+0x1F8` 变体=`0x1123B5CF8`（与 lead 值一致） | 实证 |
| 3 | **表解码 64/64 有效**（target=entry−state 全部 4 字节对齐且落在 `__TEXT`）；枚举 **94 个唯一 handler 块 / 147 个 handler 槽**（table0：47 个非 RET + 17 个 RET 索引；table1：64 个非 RET、无 RET，18 个索引走 fallback 0x10CD7C4D4） | 实证 |
| 4 | **unicorn 对拍 PASS**：仿真 prologue→首个 `br`（80 条指令），`x15=0x10CD7F70C` **== 静态 table0[0] target**；`[x29-0x60]` 内存值 `0x19637` == 静态 state | 实证（`unicorn/replay.json`） |
| 5 | **VM#1 内 0 个 BL、0 处 hash 引用**（24k 字符反汇编文本：`bl `=0，`0x10CD465BC`/`0x10CD46618`/常量区 `0x1109C7BF0` 均 0）⇒ **VM#1 纯计算、无任何外部调用**，不可能在本函数内调用 SHA1/其它原语 | 实证（否定） |
| 6 | **三头（x-gorgon/x-helios/x-medusa）不由 VM#1 直接产出**：VM#1 是纯寄存器/内存 VM，输出经 x4 结构；动态 deep-walk 也不含 trio。三头更可能由 **VM#0 handler 链（native）或 wrapper 的兄弟 handler** 产出（下一阶段目标） | 实证 + 动态互证 |
| 7 | 但 **VM#1 的 ISA 已完整还原**（2×64 opcode、handler 语义分类、指令字位域），**可在 Python 中复刻解释器**；由于三头不在其内，纯算价值取决于下一步定位 | 实证 |

---

## 1. 结构与静态求值（指令级证据）

### 1.1 prologue（0x10CD78BA4 起）

```asm
0x10cd78ba4  sub sp,sp,#0x100 ; stp x28..x21 ...            ; 帧
0x10cd78bcc  adrp x20,#0x115824000 ; ldr x8,[x20,#0x530]    ; base1 = *(0x115824530) = 0x112911BD0
0x10cd78bd4  adr  x6,#0x10cd78ba4                           ; ← 自址
0x10cd78bdc  mov/movk x9,#0x0000010400040400 ; and x9,x6,x9 ; 掩码链
0x10cd78bec  mov/movk x10,#0x00A060400A021040 ; orn x10,x10,x6
0x10cd78c00  mov/movk x11,#0x00A061440A061440 ; and x10,x10,x11
0x10cd78c14  add  x7,x10,x9                                 ; x7=f_pc（纯 PC）
0x10cd78c20  orr  x9,x7,#0x01010104
0x10cd78c24  mov/movk x30,#0xFF5F9EBBF4AD2A74                ; OPAQUE（本 VM 专属）
0x10cd78c34  eor  x9,x9,x30                                 ; derived
0x10cd78c38  add  x8,x8,x9 ; add x8,x8,#0x1f8 ; str [sp,#0x18]; (+0x1F8 变体)
0x10cd78c44  mov w8,#0x9637 ; movk w8,#1,lsl16 ; stur x8,[x29,#-0x60]  ; state=0x19637
...
0x10cd78c98  ldr  w8,[x0]              ; program word[0]
0x10cd78c9c  and  x8,x8,#0x3f          ; opA = bits[0:6)
0x10cd78ca4  add  x9,x10,x9            ; table = base1 + derived
0x10cd78ca8  ldr  x8,[x9,x8,lsl#3]     ; entry = table[opA]
0x10cd78cac  ldur x9,[x29,#-0x60]      ; state
0x10cd78cb0  sub  x15,x8,x9             ; target = entry - state
0x10cd78ce4  br   x15                  ; 首次派发
```
- **静态值**：`x7=f_pc=0xA061440A061440`，`derived=0xFFFFFFFF_FFAA3F30`，
  `base1=0x112911BD0` → `table0=0x1123B5B00`；`base2=*(0x115824538)=0x112911DD0` → `table1=0x1123B5D00`；
  `base1+derived+0x1F8 = 0x1123B5CF8`（= lead 给的表基）。
- **次派发**（如 0x10CD78CEC 起）：`ubfx x15,w10,#6,#6`（opB = bits[6:12)）→ `table1[opB] - state` → `br`。

### 1.2 state 与 x22 类常量

| 量 | 值 | 说明 |
| --- | --- | --- |
| f_pc | `0xA061440A061440` | 掩码/orn 链作用在 `adr` 自址上 |
| derived | `0xFFFFFFFF_FFAA3F30` | `(f_pc|0x01010104) ^ OPAQUE` |
| OPAQUE | `0xFF5F9EBBF4AD2A74` | mov/movk 常量链实证 |
| **state** | **`0x19637`** | `stur [x29,#-0x60]`，派发时 `entry-state` |
| table0 | `0x1123B5B00` | `*(0x115824530)+derived`，64×u64 |
| table1 | `0x1123B5D00` | `*(0x115824538)+derived`，64×u64 |
| table(+0x1F8) | `0x1123B5CF8` | lead 报的“表基址”（本函数另一用途） |

### 1.3 指令字位域（由 handler 内 ubfx 实证）

32-bit word：`[0:6)=opA, [6:12)=opB, [12:17)=regA, [17:22)=regB, [22:27)=regC, [27:32)=imm/shift`
（例如 handler 0x10CD78D24：`ubfx w13,w10,#0x11,#5 / ubfx w14,#0xc,#5 / ubfx w12,#0x16,#5 / lsr w11,#0x1b`）

### 1.4 dispatch 伪代码

```c
uint64_t f_pc(uint64_t pc) {
    uint64_t a = pc & 0x0000010400040400;
    uint64_t b = (((~pc) | 0x00A060400A021040) & 0x00A061440A061440);
    return (b + a);
}
const uint64_t STATE = 0x19637;
const uint64_t OPAQUE = 0xFF5F9EBBF4AD2A74;

void vm1(uint32_t *program /*x0*/, locals *L /*x1*/, desc3 *d /*x2*/,
         bb6 *b /*x3*/, out *o /*x4*/) {
    uint64_t der = (f_pc((uint64_t)&vm1) | 0x01010104) ^ OPAQUE;
    uint64_t *tab0 = (uint64_t*)(*(uint64_t*)0x115824530 + der);   // 0x1123B5B00
    uint64_t *tab1 = (uint64_t*)(*(uint64_t*)0x115824538 + der);   // 0x1123B5D00
    uint32_t w = program[0];
    for (;;) {
        uint64_t t0 = tab0[w & 0x3F]  - STATE;   // handler A
        goto *t0;
        // handler A 尾部：[6:12) → tab1 → handler B
        uint64_t t1 = tab1[(w >> 6) & 0x3F] - STATE;
        goto *t1;
        // handler B 尾部：载入下一 word（或修改 pc），继续
    }
}
```
- handler 尾部一律回到 `br x15`（间接派发）；`0x10CD81D7C` = `ret` handler（table0 17 个索引映射到它 → 保留/非法 opcode 的 halt）。

---

## 2. 两张 opcode 表（64×2，`tables.json` / `opcode_semantics.json`）

- **table0（0x1123B5B00）**：64 项全部有效；**48 个唯一 handler 目标**，其中 17 个索引（6,11,14,15,19,22,27,33,37,45,46,50,51,53,55,58,61）→ `0x10CD81D7C`（RET/halt）；其余 47 个为 ALU/LOAD/STORE/CMP-BR 处理器。
- **table1（0x1123B5D00）**：64 项全部有效、**47 个唯一目标**、无 RET；18 个索引（0,10,11,14,16,20,25,26,29,30,…）→ fallback `0x10CD7C4D4`（generic dispatch 处理器）。
- handler 语义分类（自动分类器，`opcode_semantics.json` 全量）：
  - **ALU/移位族**：SHIFT(lsl/asr) + ADD + AND/ORR/BIC/EOR + ubfx（寄存器-移位-算术）
  - **内存族**：LDR/LDRB/STR/STRB（指针来自 x1 locals / x2 描述符 / VM 寄存器文件）
  - **控制族**：CMP + b.cond、`br x15`（派发）、RET
  - **MUL 少数**（idx 2/27/8 等）
- **0 个 BL / 0 个 blr 调用域**（除派发 `br`）→ 纯计算。
- handler 全反汇编：`disasm/handlers.txt`（94 块，含 op_index 标注）。

### 2.1 关键 handler（示例）

| op idx | target | 语义（分类） |
| --- | --- | --- |
| t0[0] | 0x10CD7F70C | SHIFT+ADD+XOR+AND+OR+LOAD+EXTRACT+DISPATCH（首个 handler，被 unicorn 验证） |
| t0[6] | 0x10CD81D7C | **RET**（halt/保留） |
| t1[3] | 0x10CD78D24 | `regC = regA << imm`（从反汇编直接读出） |
| t0[63] | 0x10CD7E764 | SHIFT+ADD+XOR+AND+OR+LOAD+DISPATCH |
| t1[2] | 0x10CD7C0FC | …+MUL+DISPATCH（乘法族） |

---

## 3. VM 程序数据（`program.json`）

- x0 = `0x1109886D0`（`__TEXT,__const`），解码 **256 个 32-bit 指令字**（样例）：

| i | VA | word | opA | opB | A | B | C | imm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | 0x1109886D0 | `0xB61BC6C1` | 1 | 27 | 28 | 13 | 24 | 22 |
| 1 | 0x1109886D4 | `0xEE474792` | 18 | 30 | 20 | 3 | 25 | 29 |
| 2 | 0x1109886D8 | `0xEE470712` | 18 | 28 | 16 | 3 | 25 | 29 |
| 12 | 0x110988700 | `0x780AC080` | 0 | 2 | 12 | 5 | 0 | 15 |
| 14 | 0x110988708 | `0x56B7F826` | 38 | 32 | 31 | 27 | 26 | 10 |
| … | … | … | … | … | … | … | … | … |

> 观察：多数字 `opA=18`（table0[18]=0x10CD80948，SHIFT/ADD/XOR/AND/OR/LOAD 族），少量 `opA=0`（table0[0]=dispatch handler）→ 与“每字两 op、按 opA→opB 链”一致。程序真实语义需实现解释器逐条执行（ISA 已还原，工作量大但可行）。

---

## 4. unicorn 最小 replay（`unicorn/replay.json`）

- 映射：`__TEXT` 按需分页 + 栈 + out 区；入参按 wrapper 实际传参（x0=0x1109886D0、x1=locals 合成、x2=0x1123D9160、x3=0x1123D9590、x4=out）。
- 运行到首个 `br`（0x10CD78CE4），80 条指令，结果：

```json
{"ins":80,"error":null,
 "x7_fpc_static":"0xa061440a061440","x9_derived_static":"0xffffffffffaa3f30",
 "x15_target":"0x10cd7f70c","state_mem":"0x19637",
 "static_first_target":"0x10cd7f70c","match_first_target":true}
```

⇒ **静态求值（f_pc/derived/state/table0[0]-state）与 unicorn 实际执行完全一致**。

---

## 5. 三头 / SHA1 关联判定

- VM#1 全窗口（含 94 个 handler）：**`bl` 0 次**、`blr` 仅派发/异常一处、**无 0x10CD465BC（hash ctx init）/0x10CD46618（SHA1 轮）/常量区 0x1109C7BF0 引用**。
- ⇒ **VM#1 不可能产出 SHA1 摘要**：它是**纯解释执行**的寄存器/内存 VM，所有计算在 VM 内部完成（ALU/移位/load/store），无函数调用能力。
- 动态互证：`np103` VM#1 被调 ≥4 次；wrapper 输出 deep-walk 不含 trio（np101/np102）。
- ⇒ **三头不在此函数产出**。候选去向：
  1. **VM#0 handler 链**（0x10CEC2xxx 的 `blr x28` 目标表 → 各 native handler；wrapper 只是其中之一）；
  2. wrapper 之后的 telemetry/格式化链；
  3. VM#1 输出（x4 结构）经 VM#0 后续 handler 编码成头。
- 内联 hash 0x10CD465BC/0x10CD46618 的调用者应在此前/后链（VM#0 handler 或 wrapper 兄弟），**下一阶段优先追 VM#0 的 handler 注册表**。

---

## 6. 纯算可行性

| 层 | 可行性 | 说明 |
| --- | --- | --- |
| VM#1 ISA（2×64 opcode + 位域 + state + 派发） | **已可复刻** | 全部表/handler 语义已入档；可写 Python 解释器逐字执行 program |
| VM#1 程序（0x1109886D0）语义 | 需实现解释器（中工作量） | ISA 明确；寄存器文件/内存模型需按 handler 细化 |
| 三头算法 | **不在 VM#1** | 需先定位真正产出点（VM#0 handler 链 / hash 调用者） |
| 结论 | VM#1 纯算可行但不是终点 | 优先把 VM#0 handler 注册表 + hash 调用者逆向出来 |

---

## 7. 复现命令

```powershell
# 表解码 + handler 枚举 + program 解码 + unicorn 对拍（一步全做）
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130.py --all
# 单项
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130.py --tables
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130.py --program
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130.py --unicorn
# VM#1 全函数反汇编（复用 cff 工具）
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm2130_cff.py --func 0x10CD78BA4 --depth 2 --maxlen 0x8000
```

产物：`devirt/vm1_2130/{tables.json,program.json,handlers.json,opcode_semantics.json,disasm/handlers.txt,unicorn/replay.json}`

---

## 8. 未解 / 下一步

1. **VM#0 handler 注册表**：0x10CEC2xxx 中 `blr x28` 的目标来源（注册表 → wrapper 0x10CDF5288 之外的兄弟 handler），这是三头最可能的产出链。
2. **hash 调用者**：0x10CD465BC/0x10CD46618 的静态 BL callers（不在 VM#1）——定位后与三头长度（26/36/942B）对拍。
3. **VM#1 程序语义**：ISA 已还原，可写解释器跑 0x1109886D0 的 256 指令字（下一步如有需要）。
4. wrapper 输出 x4 结构的后续消费者（谁把它写进 header）。
