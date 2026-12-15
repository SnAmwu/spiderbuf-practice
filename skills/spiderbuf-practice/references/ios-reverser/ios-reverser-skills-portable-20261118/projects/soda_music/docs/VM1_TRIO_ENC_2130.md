# np207 签名 VM 回放 + wrapper trio 编码追踪（task-129）

- 数据：`projects/soda_music/dynamic/runs/20261022_223911_np207/events.jsonl`（sig n=1/2 + derefs 20 项 + q1 + post n=1/2 + blob/trio）
- 脚本：`projects/soda_music/scripts/vm1_2130_replay_np207.py`（`--all/--n`）
- 产物：`devirt/vm1_2130/replay_signer_np207.json`、`replay_signer_np207_n{1,2}.json`、**`replay_signer_np207_post.json`**（sig vs post / VM-after vs post 对照）

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **np207 回放成功（含真实 heap 输入）**：修复两点后 VM 完整执行 **2,071 条指令 → VM 返回 handler**；runtime 空间回放需补 **dyld rebase**（`__DATA_CONST/__DATA` 页内静态指针 +slide）+ **页基址取码**（`img.rd(base-slide)`） | 实证 |
| 2 | **VM 输出不在 out/locals/q1 捕获区**：回放后这些区域与捕获前 **diff=0**；200 次写全部落在 **VM 帧区（q1 指针下方，如 0x16E563B40–0x16E563B70）**。⇒ VM 输出在 **frame（未捕获区间）与寄存器**：final regs `x0=0xFF5F9EBBF4AD2A74(VM opaque)`, `x1=0xA061440A061440(f_pc)`, `x2=0x250`, `x3=tableB`, `x4=out+0x18` | 实证 |
| 3 | **n=2 的 post 差异来自 VM 返回后的 native 段**（不是 VM 本身）：pre vs post：q1 **140B diff**、locals **33B diff**、out **19B diff**；我们的 VM-only 回放 after == pre ⇒ 这些写入发生在 VM 返回后的 VM#0 调用链 | 实证 |
| 4 | **wrapper 0x10CDF5288 是薄壳：VM 返回后无 trio 编码**！`bl VM#1` @0x10CDF52F4 → 返回点 0x10CDF52F8 → canary 检查 → `ret` @0x10CDF5320。堆内 helpers `0x10CD90FA4/0x10CD91414/0x10CD91444/0x10CD9157C` 均为 **metadata 分发 thunk**（`ldp x2,x0,[x0]; mov x1,#0xD35200000000; movk #0x684D; br x2`，tag=0x684DD35200000000），**不是 crypto 函数** | 实证（反汇编） |
| 5 | **trio 编码位于 VM#0 调用链**：0x10CEC2D10 → 0x10CEC3FF0 → 0x10CEC2780（round-55 backtrace 同链）。三者的 BL：0x10CD562E0 / 0x10CD56674 / 0x10CD43A00 / 0x10CEC47F0 / 0x10CD53D54 / 0x10CD568C4 / **0x10CD43B1C(XOR 原语)**。hash 原语 `0x10CD465BC` 的 callers 含 **0x10CD78074（worker body）**、0x10CD9767C、0x10CD51xxx 群；SHA1 轮 `0x10CD46618` **唯一 caller = 0x10CD4733C** | 实证（BL 扫描） |
| 6 | **trio 编码判定（长度/形态）**：gorgon 26B = `84 04` + 2B 变体(0xC053/0xC084) + 2B 0x0000 + **20B tail**（20B = SHA1 家族摘要长度）；helios 36B = base64(36B)（**36 = 32B 摘要 + 4B 时间戳** 或 16+20 组合）；medusa 942B = **4B LE ts + 938B 加密 payк**（与 21.1.0 一致）。trio 不在 VM 输入/post 中（lead 已证）⇒ 由 VM#0 native 段用 VM 输出 + 请求/设备字段计算 | 推理（强长度证据） |
| 7 | 纯算路径已清晰到"补齐最后一步"：①VM 输出（frame/regs，需补抓 q1-0x1000..q1）②SHA1 封装 0x10CD4733C 的输入 ③头格式/编码函数（gorgon 20B、helios base64、medusa 加密）——下一步为静态追 0x10CD4733C 的 callers 与 VM#0 链内的 buffer 组装函数 | — |

---

## 1. np207 现场与回放结果

| 项 | sig n=1 | sig n=2 |
| --- | --- | --- |
| slide | 0x2BB4000 | 同 |
| rec | x0=0x113531B50(程序) x1=0x16E563710 x2=0x114F8B6B8 x3=0x114F8B6D0 x4=0x16E563730 sp=x1 lr=0x10F999A48 | 同 |
| 回放 | **ins=2071，reached_ret_handler**，200 写/74 地址 | 同 |
| final regs | x0=0xFF5F9EBBF4AD2A74, x1=0xA061440A061440, x2=0x250, x3=0x114F8B6D0, x4=0x16E563C48 | 同 |
| VM frame 输出 | frame[q1-0x900..q1+0x300] 仅 431 非零字节（VM 栈/regfile，无 trio 形态） | 同 |

**回放修复点**（承接 task-128 的页基址 bug）：
1. runtime 空间下 `ensure` 必须用 **`img.rd(page_base - slide, 0x1000)`**（页基址，不是 PC）；
2. runtime 空间下 `__DATA_CONST/__DATA` 页内指针需 **+slide（模拟 dyld rebase）**，否则 VM dispatch 表基 `*(0x115824530)+derived` 错位 → 跳进数据（上次 last_pc=0x75616665645dbff5 即 ASCII 数据）。

---

## 2. sig → post 状态对照（`replay_signer_np207_post.json`）

| 区域 | n=1 pre→post | n=2 pre→post | 解读 |
| --- | --- | --- | --- |
| out | diff 0（len 64→512） | **diff 19B**（off 0/1/2/3/8/9/10/11/12/16/17…：指针字段被更新） | VM 返回后 native 段改写 out 头字段 |
| locals | diff 0 | **diff 33B**（off 72/73/80/81/112/113/472–480…） | 同上（栈上临时/指针） |
| q1 | diff 0 | **diff 140B**（off 1/2/3/4/8/10–16…） | VM 栈顶缓冲在 VM 返回后被 native 段写入（**真实输出候选区**） |

> **n=1 的 sig 与 post 完全相同**：说明 n=1 的 post 抓取时机/目标与 sig 相同（无新写入），或该次调用结果未落到这三区。**n=2 明确显示：VM 返回后 native 段写 q1 缓冲 140B** —— 这就是 trio 编码发生的阶段。

---

## 3. wrapper 0x10CDF5288 静态（VM 返回后路径）

```asm
0x10cdf52ac  stp x8,x0,[sp,#8]          ; save (out, x0)
0x10cdf52b0  str x1,[sp,#0x18]
0x10cdf52b4  str w2,[sp,#0x20]
0x10cdf52b8  mov w8,#0x2118 ; add x8,sp+0x48 ...
0x10cdf52c4  adr x9,#0x10cdfb658        ; callback adr
0x10cdf52cc  stp x3,x9,[sp,#0x28]      ; locals[5]=x3 locals[6]=callback
0x10cdf52d0  stp x8,xzr,[sp,#0x38]
0x10cdf52d4  x0 = 0x1109886D0 (程序#1!)
0x10cdf52dc  x2 = 0x1123D9160 ; x3 = 0x1123D9590
0x10cdf52ec  x1 = sp+8 (locals) ; x4 = sp+0x30 (out)
0x10cdf52f4  bl 0x10CD78BA4               ; ← VM#1
0x10cdf52f8  canary check
0x10cdf5310  epilogue
0x10cdf5320  ret                          ; ★ VM 返回后无任何计算/BL
```
⇒ **trio 编码不在本 wrapper**。相邻函数 0x10CDF5328（下一个函数入口）才是处理逻辑（stp/主流程），属 VM#0 handler 的兄弟。

### 3.1 helpers（metadata 分发 thunk，非 crypto）

| helper | 形态 | 判读 |
| --- | --- | --- |
| 0x10CD90FA4 | `ldp x2,x0,[x0]; mov x1,#0xD35200000000; movk #0x684D; br x2` | ObjC/Swift 元数据 token 0x684DD35200000000 → 转发 vtable 调用 |
| 0x10CD91414 / 0x10CD91444 / 0x10CD9157C | 同型（`blr x8` / `br x2` + 同 tag） | 同上；分别存储返回到 [x19+0x18]/[x19+0x10] 等 |

---

## 4. trio 编码定位（静态）

### 4.1 VM#0 调用链 BL 清单

| 函数 | BL 目标 |
| --- | --- |
| 0x10CEC2D10 | 0x10CD562E0、0x10CD56674×2、0x10CD43A00 |
| 0x10CEC3FF0 | 0x10CEC47F0、stub、0x10CD56674、0x10CD53D54、0x10CD568C4、stub |
| 0x10CEC2780 | **0x10CD43B1C（XOR 原语）** |

### 4.2 hash 链

- `0x10CD465BC`（hash ctx init）callers：0x10CD46288、0x10CD4F3E0、0x10CD51xxx 群、**0x10CD78074（worker body，task-125）**、0x10CD91D30、0x10CD9767C……
- `0x10CD46618`（SHA1 轮）**唯一 caller = 0x10CD4733C** ⇒ 0x10CD4733C 是 **SHA1 封装函数**；找它的 callers 即可定位 digest 计算点（trio 20B/32B 提供者）。
- `0x10CE30104`（时间）callers：0x10CD43280、0x10CD43678、0x10CD97D20、0x10CDAADC4、0x10CE07124、0x10CE4B8C0、0x10CE74174、0x10CECF970（**0x10CECF 集群内的 0x10CECF970** → 说明时间戳在 VM#0 链内取得）。

### 4.3 trio 格式与 crypto 判定

| 头 | 观测值（n=1 / n=2） | 结构 | crypto 判定 |
| --- | --- | --- | --- |
| X-Gorgon | `8404c0530000` + `a12c6ba3a19619cee82f4543d06c381b413c331e`（20B） / `8404c0840000f44952bedd48159150babdaa132e176c462dbcf8` | 6B 头（`84 04` + 2B 变体 0xC053/0xC084 + 2B 0） + **20B tail** | 20B = SHA1 家族摘要长度（X-Gorgon 经典 26B 结构）；tail 随请求变化，需 SHA1 封装输入 |
| X-Helios | `ZE6Nb86Y6Q0k9kfkzBBC3nyGxOo+Xu22vwDJSpriIVPomswl` / `WFy5NJCK4hPeYTW4PlVaP4MmB903d6joDKQR3AzVgCFUechC` | base64 → **36B** | 36 = 32B 摘要 + 4B ts（LE）或 16+20 组合；待 0x10CD4733C/SHA256 验证 |
| X-Khronos | 1792679702（ns 前 10s 级时间戳，秒级） | int | 时间源 0x10CE30104 |
| X-Medusa | 942B = 4B LE ts + 938B 密文（21.1.0 同构） | 加密容器 | 938 = 16 对齐块数 ×?；AES-CBC/CTR + key/IV 待定位 |

> **结论**：trio 的 raw/hex/base64 不在 VM 输入/post 中（lead 已证）⇒ **VM#1 只产出中间材料（frame/寄存器），VM#0 native 链完成 SHA1/编码/AES**。gorgon 20B tail 与 helios 36B 均非 VM 直接输出。

---

## 5. 纯 Python 实现步骤（当前状态）

1. ✅ VM#1 ISA 全解 + 签名程序可回放（2071 insns→RET，np207 含真实 heap）
2. ✅ VM 输出定位：frame（q1-0x1000..q1，**需补抓**）+ 寄存器（x2=0x250 疑长度）
3. ⬜ **补抓 VM 帧**：q1 ptr 下方 0x1000B（执行后，post 阶段）→ 提取 VM 输出（预期 16/20/32B 摘要）
4. ⬜ 静态追 **0x10CD4733C（SHA1 封装）callers** 与 VM#0 链（0x10CEC2D10/3FF0/2780）的 buffer 组装函数 → 得到 gorgon/helios 的输入拼接顺序
5. ⬜ 定位 medusa 加密（4B ts + 938B 密文）的 key/IV（可能在 0x10CD51xxx hash 群 / table 数据）
6. ⬜ Python 复刻：SHA1(输入) → 6B 头 + 20B；helios base64(32B+4B ts)；medusa AES(ts||payload)

---

## 6. 复现命令

```powershell
# np207 全部 sig 回放（含 post 对照）
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_np207.py --all
# 单条
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_np207.py --n 2
```

产物：`devirt/vm1_2130/replay_signer_np207.json`、`replay_signer_np207_n{1,2}.json`、`replay_signer_np207_post.json`

---

## 7. 未解 / 下一步

1. **VM 帧输出未捕获**（q1 下方 0x1000B）——补抓后即可给出 VM 输出长度/内容，与 gorgon 20B/helios 36B 对拍。
2. **SHA1 封装 0x10CD4733C 的 callers** 与输入拼接（静态，可立即做）。
3. VM#0 链 0x10CEC2D10/3FF0/2780 内的 buffer 组装/编码函数（"8404"+tail、base64、medusa AES）定位。
4. medusa key/IV 来源。
