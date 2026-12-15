# np205 签名 VM（程序 0x110B38A30）回放与三头对拍（task-128）

- 数据：`projects/soda_music/dynamic/runs/20261022_223458_np205/events.jsonl`（sig n=1/2/3 + blob n=1/2 + trio）
- 脚本：`projects/soda_music/scripts/vm1_2130_replay_signer.py`（`--all/--n`）
- 产物：`devirt/vm1_2130/replay_signer_np205.json`、`replay_signer_np205_n{1,2,3}.json`

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **harness 已修复（P0 完成）**：task-127 的 `UC_ERR_EXCEPTION` 根因是**取页字节的地址错误**——必须 `img.rd(page_base, 0x1000)`（VA 页基址）后整页写入；若按 PC 取 0x1000 字节写到页首，会造成**页内偏移错位** → 执行到 0x10CD78C60 后 `br x15` 落到 0（已用指令级 trace 实证）。修复后回放 100% 可用 | 实证 |
| 2 | **签名 VM 回放成功**：np205 rec（x0=0x110B38A30 程序、x1=0x170ECF710 locals、x2=0x112593638、x3=0x112593650、x4=0x170ECF730 out、sp=x1、lr=0x10CFA19B8）→ **执行 2,071 条指令，命中 VM 返回 handler 0x10CD81D7C（干净返回）**；200 次写内存/74 个写地址（全部在 VM 帧/寄存器文件区 0x170ECF6B0–0x170D13B70）；prog/locals/tableA/tableB/out **执行前后 diff=0** | 实证 |
| 3 | **n=1/n=2 回放输出完全一致**（同 ins、同写、同 final regs），但真实三头不同 ⇒ **签名输入在 heap**：localsHex[9]/[10]/[14] 为 heap 指针（n=1: `0x2801E1CF0/0x2801E1DC0/0x2801E1DF0`；n=2: `0x2801CD230/0x2801CD220/0x2801CD180`），事件**未捕获 heap 内容**（我们映射零页）→ VM 在零输入上计算 ⇒ 输出必然不同 | 实证（强） |
| 4 | **final regs**：`x0=0xFF5F9EBBF4AD2A74`(=VM opaque 常量)、`x1=0xA061440A061440`(=f_pc 魔数)、`x2=0x250`、`x3=0x112593650`、`x4=0x170D13C48`、`x8=0x8` —— VM 以寄存器状态返回，**未在返回前写 out/locals**（写只发生在 VM 帧内） | 实证 |
| 5 | **三头对拍**：gorgon 20B tail（`0e7d7f59afe0336ceec7515c76ca1b28f4ccd847`）/ helios 36B 在 VM 写内存与 heap 中**均未出现**——因为输入基准缺失（heap 未捕获），不是算法不匹配 | 实证（缺料型） |
| 6 | **native 组合点**：locals 中已见 native 回调/助手地址 `0x10CD90FA4`（locals[7]）、`0x10CD91414/444/57C`（locals[16..18]）、out q0/q3 `0x10CFA3C48 / 0x10CF4CFA4`（静态 `0x10CDE7C48 / 0x10CD90FA4`）、tableA/B 内数据指针 `0x115E6..`。⇒ VM#1 执行程序后由这些 native 助手/回调做最终编码，wrapper（0x10CDF5288 链）再组装 trio——**与 task-123/125/126/127 结论一致** | 实证（地址） |

---

## 1. np205 sig 现场（静态地址，slide=0x1BC000）

| 字段 | 值 |
| --- | --- |
| x0（程序） | **0x110B38A30** |
| x1（locals） | 0x170ECF710 |
| x2（表A） | 0x112593638 |
| x3（表B） | 0x112593650 |
| x4（out） | 0x170ECF730 |
| sp / lr | 0x170ECF710 / 0x10CFA19B8 |
| outHex | q0=`0x010CFA3C48`(code) q1=`0x0170ECFC60`(stack, = VM 栈顶 x11) q2=0 q3=`0x010CF4CFA4`(code) |
| localsHex 关键 | [7]=0x010CF4CFA4(code) [12..15]=0x01159E07D0/800/7F8(data) [16..18]=0x010CF4D414/444/57C(code) [9],[10],[14]=heap 指针（n=1/n=2 不同） [22]=0xB(len 11?) |

blob（sig 后 4ms / 10ms）：
- n=1: X-Gorgon=`8404 c0020000 0e7d7f59afe0336ceec7515c76ca1b28f4ccd847`（26B = 6B 头 + **20B tail**）；X-Helios=`+jNGPBRW/MTYgZYsbjuz7vrb0YMSvkyJRiFpanLtmEq7ZCfy`（48 b64 = **36B**）；X-Khronos=1792679702
- n=2: X-Gorgon=`8404 a0120000 f7669d1b6915e55b059fd4b25fc02059b35103f4`；X-Helios=`kU9bLS+uC3z8u7/YrJ4XaRLommGe9UTIwuLSMJEOQznsQYVB`

⇒ sig n=1 的 VM 调用 = blob n=1 三头的生成调用（4ms 配对）。

---

## 2. 回放结果（`replay_signer_np205_n1.json`）

| 指标 | 值 |
| --- | --- |
| 执行指令数 | **2,071** |
| 终止 | **reached_ret_handler（0x10CD81D7C）= VM 干净返回** |
| 写内存 | 200 次 / 74 个地址（0x170ECF6B0–0x170D13B70，VM 帧/寄存器文件） |
| prog/locals/tableA/tableB/out diff | 全部 **0** |
| final regs | x0=0xFF5F9EBBF4AD2A74, x1=0xA061440A061440, x2=0x250, x3=0x112593650, x4=0x170D13C48, x8=0x8 |

**无 heap 写、无 trio 字节**；n=1 与 n=2 结果逐字节相同（heap 零输入导致）→ 证明签名数据经 heap 指针进入 VM。

---

## 3. harness 修复说明（P0，task-127 遗留问题关闭）

task-127 的失败点：`UC_ERR_EXCEPTION` @ 第 1 条指令/后 0x0。
- **根因 1**：`img.rd(va)` 需要 **VA**；task-127 传入 file offset → 全零页。
- **根因 2（真正致命）**：按需映射时用 `img.rd(pc, 0x1000)` 但写入 `pc & ~0xFFF` 的页首 → **页内偏移错位**（PC 非页对齐时整体错位 0x1A4），反汇编出"看似合理"的错位指令流，执行到 0x10CD78C60 `br x15` 时 x15=0 → PC=0。
- **修复**：`blob = img.rd(page_base, 0x1000)`（页基址 VA）+ 整页写入。修复后 VM 正确跑完 2,071 条到返回 handler。
- 同法已可复用到 np194/np199（task-126/127）的现场。

---

## 4. 三头/中间值判定

| 假设 | 证据 | 判定 |
| --- | --- | --- |
| VM 输出 = gorgon 20B tail | 零输入回放无该字节；真实 heap 输入未捕获 | **未验证（缺 heap）** |
| VM 输出 = helios 36B | 同上 | 未验证 |
| VM 输出 = 中间摘要（16/20B），由 native 助手→wrapper 编码成 trio | VM 返回值在寄存器/VM 帧；out/locals 未被写；locals 内有多处 native code 指针；wrapper 链 4ms 后出 trio | **最可能** |
| VM 直接产出 trio | VM 无 BL/无外部调用（task-123），只写自身帧 | **排除** |

---

## 5. 需要补抓（最小集，拿到即可完成对拍）

| # | 缺什么 | 建议抓法 |
| --- | --- | --- |
| 1 | **3 个 heap 对象内容**：n=1 `0x2801E1CF0/0x2801E1DC0/0x2801E1DF0`；n=2 `0x2801CD230/0x2801CD220/0x2801CD180`（各 0x200–0x400B） | 在 VM 入口 hook 读取 x1 指向的 locals 后，按本表指针 dump（或直接 dump 0x280000000 起 0x400000） |
| 2 | **5 个栈上下文**：locals[5]=0x170ECF8F0、[8]=0x170ECF920、[19]=0x170ED25A0、[20]=0x170ECF920?、[21]=0x170ECF94D（各 0x200B） | 同一次 hook 内 dump |
| 3 | **out 缓冲**：out q1=0x170ECFC60（VM 栈顶），执行前后各 0x400B | hook VM 返回处 dump |
| 4 | （可选）blob 对应请求的 **请求体/路径/时间戳**，用于核对 gorgon 头 6B（`8404 c0020000` / `8404 a0120000`） | 同窗口抓 TTNet 请求 |

> 把 #1–#3 加入 np205 的 sig dump（每字段 0x200–0x400B），本脚本 `--all` 即可直接对拍 gorgon 20B tail / helios 36B，并给出完整纯算步骤。

---

## 6. 纯算实现所需步骤（当前进度）

1. ✅ VM#1 ISA 全解（task-123：2×64 opcode 表、state=0x19637、94 handler）
2. ✅ 签名程序 0x110B38A30 可回放（本任务：2071 insns → RET）
3. ✅ 输入结构已定位（locals/heap/out/表），**缺 heap 内容**
4. ⬜ 用 heap 输入重放 → 得到 VM 输出（预期 16/20B 中间摘要）
5. ⬜ 追 native 助手（0x10CD90FA4 / 0x10CD91414/444/57C / 0x10CDE7C48）+ wrapper 0x10CDF5288 后段 → trio 编码（gorgon 头 6B + tail20B / helios 36B / medusa 942B）

---

## 7. 复现命令

```powershell
# 全部 sig（n=1/2/3）回放
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_signer.py --all
# 单条
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_signer.py --n 1
```

产物：`devirt/vm1_2130/replay_signer_np205.json`、`replay_signer_np205_n{1,2,3}.json`（含 ins/writes/final_regs/write_blobs/heap_nonzero/match）
