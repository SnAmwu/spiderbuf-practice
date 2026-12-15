# native 消费方与 VM 帧对齐修正（task-135）

- 材料：`projects/soda_music/ipa/SchubertAppStore_21.3.0`、`dynamic/runs/20261022_231413_np219`
- 脚本/产物：
  - `scripts/vm1_2130_replay_np219.py`（**q1 放置基准修正**：preHex 基准 = q1−0x1000）
  - `devirt/vm1_2130/replay_deep_np219{,_noderefs}{,_n1,_n2}.json`（更新后的回放对照）
  - `devirt/vm1_2130/native_consumer_functions.json`、`native_consumer_frame_diff.json`、`native_consumer_f10*.txt`

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **帧对齐修正：task-134 的"快照静态基准"判断撤回**。实际 bug 在回放侧：`q1.preHex` 的基准是 **q1−0x1000**，此前误放在 q1 本身。修正后（runtime 基准、slide 不减）：
  **回放终态帧 vs `post.frameHex`/`preHex` 的差异从 2125B 降到 213B（n=1）/ 207B（n=2）**，且全部落在 **VM 自身写足迹 0x16EB735F0–0x16EB76EF0** 内（9 个连续小组，如 0x16EB735F1–0x16EB7364C、0x16EB73B40–0x16EB73B8B 等） | 实证 |
| 2 | **剩余 213B 差异的性质**：样本显示 `replay=40 c2 17 01…` / `post=00` ——即 **post/pre 快照在该帧区为零，而 replay 按 VM 真实执行写出了值**。且 `preHex == post.frameHex` 逐字节相同 ⇒ **post 快照是在 VM 帧已被清理/复用之后读取的**（或读到另一帧实例），**不能用来校验 VM 写入**；需在 **VM 返回瞬间** 抓帧。 | 实证 |
| 3 | **trio 真值仍不在 VM 内**：修正后三组真值（gorgon 26B/tail20、helios 36B）在回放终态帧/写足迹/final regs 中仍 **0 命中**（`trio_found=[]`） | 实证 |
| 4 | **0x10CEC4618 = 字符串/键值组装器，非 crypto/编码器**（0x1D8B / 118 insn）：XOR 解密全局串（0x1109BE6AC/6AF→0x115DD62A4）+ `0x10CD8532C`（std::string 构造）×2 + `0x10CDE1260`（比较/拼接）+ `0x10CDD4814/0x10CDD4B54/4B64/4B5C/4B6C`（字符串/容器助手）+ `0x10CD8541C/0x10CD854E0`（析构）；**无 hash/AES/hex/base64、无 20B 缓冲、无 VM 帧读取**；唯一 caller = **0x10CEC3EB8**（vm0_b 序列化块内） | 实证 |
| 5 | **0x10CDD46A8 = 通用序列化助手**（0x98B / 38 insn）：`0x10CD477F4/0x10CD477D4`（字符串操作）+ stub；**10 个 caller**（0x10CD5435C、0x10CD64D00、0x10CD82AF0/B40、**0x10CDB3250/32A0**、0x10CE2FC14、0x10CE36B8C、0x10CE430E8/43568）⇒ 跨模块通用，不是 trio 专用 | 实证 |
| 6 | **140B q1 写入者候选**：暂无直接命中；最可能形态是 **header 区块文本（"名: 值\n" 拼接 ≈140B）**：由 0x10CEC3EB8（序列化入口）→ 0x10CEC4618（k=v 字符串）→ 0x10CDD46A8（序列化）链路写入 q1 缓冲；候选扩查清单见 §4 | 推理 |

---

## 1. 帧对齐修正细节

**Bug**：np219 回放脚本把 `q1.preHex`（语义 = [q1−0x1000, q1+0x400)）放在了 **q1 地址** 而不是 q1−0x1000，导致：初始帧下移 0x1000 → 差异散布 2125B、且与 post 全不对齐。
**修正**：`place(q1_ptr - 0x1000, preHex)`（runtime 基准，不减 slide）。修正后：
- n=1：diff = **213B**（9 组）；n=2：diff = **207B**；
- diff 组全部在 VM 写足迹 `0x16EB735F0–0x16EB76EF0`（与 200 次写事件的地址范围一致）；
- `preHex == post.frameHex`（逐字节）且这些帧区内容为 **0x00**，而 replay 写出了非零值 ⇒ **post 读帧时 VM 帧已被清零/复用**。

## 2. 消费方函数分析（`native_consumer_functions.json`）

| 函数 | 大小/指令 | 调用 | caller | 判读 |
| --- | --- | --- | --- | --- |
| **0x10CEC4618** | 0x1D8 / 118 | XOR 0x10CD43B1C；0x10CD8532C×2（string ctor）；0x10CDE1260（比较/拷贝）；0x10CD854E0×2（dtor）；0x10CDD4814；0x10CDD4B54/4B64/4B5C/4B6C；0x10EA7EDCC×2（stub）；0x10CD8541C；0x10CDD44D8；0x10CD45B2C | 仅 0x10CEC3EB8 | **键值/字符串组装器**：XOR 解密全局串（0x115DD62A4/2A8 懒初始化）+ std::string 构造/比较/析构；**无 crypto/hex/base64/20B** |
| **0x10CDD46A8** | 0x98 / 38 | 0x10CD477F4；stub；0x10CD477D4 | 10 个（0x10CD5435C、0x10CD64D00、0x10CD82AF0/B40、0x10CDB3250/32A0、0x10CE2FC14、0x10CE36B8C、0x10CE430E8/43568） | **通用序列化助手**（字符串拼装），非 trio 专用 |
| 0x10CDD4B54 | 0x40 / 16 | —（无调用） | 10 个字符串/容器调用者 | 小型字符串助手（叶函数） |
| 0x10CEC3EB8 | 0xF0 / 54 | 0x10CEC4618、0x10CDD46A8、0x10CD43A00 | 无直接 caller（VM#0 CFF 块内调用） | **序列化入口**：vm0_b 块 0x10CEC3E8C 调它 |

⇒ trio 的 20B/36B 编码 **不在这些消费方内**（无 hash/AES/hex/base64、无 20B/36B 缓冲组装、无 VM 帧读取）。

## 3. 与 trio 真值对拍

np219 真值（gorgon=8404206f000093ded97f5fef089c50517a2f7295847fca0d2817；tail=93ded97f…；helios=36B raw 2516136e…）在：
- 回放终态帧（5KB）、VM 写足迹、final regs、消费方函数常量/字符串中 **均未出现**。

## 4. 140B q1 写入者候选（下一轮）

1. **header 区块文本假说**：140B ≈ "`X-Argus: ...\nX-Gorgon: ...`" 若干行的拼接长度 → 由 **0x10CEC3EB8 → 0x10CEC4618 → 0x10CDD46A8** 链路写入 q1 缓冲（q1=out[1]，VM 顶部；native 在其上方拼接）。
2. 静态扩查：搜索 **把 out[1]（偏移 +8）作为目标缓冲写入** 的函数（`ldr xN,[out+8]` 后 `str*/memcpy` 到 xN），范围限定在 VM#0 链（0x10CEC2xxx）与 0x10CDD46A8 的 10 个 caller；
3. 动态最小集：VM 返回瞬间抓 `q1-0x1000..q1+0x400` + 在该帧上打 **写监视**（HWBP 或 page-protect 模拟）→ 直接拿到 140B 写入者。

## 5. 复现命令

```powershell
# 干净回放（不含 d1/d2；q1 基准修正后）
$env:NP219_SKIP_DEREFS='1'; .\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_np219.py --all
# 对照生成
$env:NP219_SKIP_DEREFS=''; .\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_np219.py --all
```

产物：`devirt/vm1_2130/native_consumer_functions.json`、`native_consumer_frame_diff.json`、`native_consumer_f10cec4618.txt`、`native_consumer_f10cdd46a8.txt`、`native_consumer_f10cdd4b54.txt`、`native_consumer_caller_10cec3eb8.txt`
