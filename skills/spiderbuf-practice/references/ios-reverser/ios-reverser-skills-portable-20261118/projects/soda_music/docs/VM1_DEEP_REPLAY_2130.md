# np219 深输入签名 VM 回放与 trio 对拍（task-134）

- 数据：`projects/soda_music/dynamic/runs/20261022_231413_np219/events.jsonl`（2×deep + 2×post + blob）
- 脚本：`projects/soda_music/scripts/vm1_2130_replay_np219.py`（`--all/--n`；环境变量 `NP219_SKIP_DEREFS`/`NP219_SKIP_Q1` 可切换变体）
- 产物：`devirt/vm1_2130/replay_deep_np219{,_n1,_n2}.json`（默认含 d1/d2）、`replay_deep_np219_noderefs{,_n1,_n2}.json`（不含 d1/d2 的干净回放）+ 对应 `.txt`

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **np219 rec 地址空间判定**：`progHex == file[x0−slide]`（x0=0x112D7CA30、slide=0x2400000、静态 0x11097CA30）⇒ **rec 是 runtime 地址**（与 np207 同类）；blob 内容为 runtime 指针（locals[0]=x1+0x37C8 等） | 实证 |
| 2 | **不含 d1/d2 的完整回放成功**：runtime 空间 + image 页按文件加载 + rebase，**2,071 条指令 → VM 返回 handler（0x10CD81D7C）**；**200 次写全部在 stack（VM 帧 q1 下方）**；464 次读（276 image + 188 stack，**0 heap**）；final regs 与 np205/np207 完全同型（`x2=0x250`、`x22=0x7C00467`、`x27=0x1F`、`x28=frame base`） | 实证 |
| 3 | **含 d1/d2 时 82 条即异常**（本次已按"先加载 image 再合并写"修复 task-133 的整页清零问题，仍复现）：捕获的 d1/d2 含**落在 image 页内的指针**（如代码页 0x10F1E7C48、数据页 0x11B2D7EEC 等），把运行期快照字节合并进 image 页后与 VM 引擎依赖的页内容冲突（dispatch 槽/表页或代码页）→ 第 82 条 `br x15` 跳到非法地址。⇒ **d1/d2 不能直接全量注入，只能白名单 heap 页** | 实证 |
| 4 | **q1 帧快照基准错位（关键）**：`q1.preHex == post.frameHex` **逐字节相同**（10240 hex=5120B），且与回放终态帧 **差 2125B**（no-derefs 运行）；而同一回放写入 200 次均落在该区间内（预期 diff ≈ 1600–2200B）。⇒ 快照很可能在**静态换算地址**（q1−slide）抓取，而非 runtime q1=0x16EB73C60 → **帧快照不可用于对拍，需重抓** | 实证 + 推理 |
| 5 | **trio 真值搜索（np219）**：gorgon 26B raw（`8404206f0000…`）、20B tail（`93ded97f5fef089c50517a2f7295847fca0d2817`）、helios 36B raw（`2516136e6e48f06ca5a2013e4172b6bec9cbae4f8e715746eb6fa12af480dbf4fd46c1b3`）及其逆序/取反变体，在最终帧、final regs、trace 写值中 **全部未命中**（`trio_found=[]`，两种模式一致） | 实证（否定） |
| 6 | ⇒ **VM#1 仍不直接产出 trio**（与 task-123/128/133 一致）：VM 只写自身帧且不读 heap；trio 计算在更外层 native（VM#0 链 0x10CEC4618/0x10CDD46A8 锚点或 140B q1 写入者） | 实证 + 推理 |

---

## 1. 回放结果对比

| 项 | 含 d1/d2（默认） | **不含 d1/d2（干净）** |
| --- | --- | --- |
| 指令数 | **82（异常）** `UC_ERR_EXCEPTION` | **2,071 → reached_ret_handler** |
| 写内存 | 36（stack） | **200（stack，74 地址）** |
| 读内存 | 8（image 3/stack 4/other 1） | 464（image 276/stack 188/**heap 0**） |
| final regs | 停在 prologue 后（x6=0x10F178BA4=VM1+slide ✓、x20=0x117C24000） | x0=0xFF5F9EBBF4AD2A74、x1=0xA061440A061440、**x2=0x250**、x3=tableB、x4=out+0x18、x5=program、x6=VM1+slide、x7=f_pc、x8=0、x19=frame+0x10、x20=0x117C24000、x22=0x7C00467、x27=0x1F、x28=frame、sp 见 JSON、lr=opaque |
| trio 搜索 | `[]` | `[]` |

## 2. 关键证据

1. **空间判定**：`progHex == file[0x11097CA30]`（=x0−slide），`file[x0]` 不匹配 ⇒ rec=runtime。
2. **d1/d2 冲突**：d1/d2 指针含 image 地址（如 0x10F1E7C48=代码、0x11B2D7EEC=数据）；即使按页合并（先 image 后覆盖）也会破坏 VM 引擎依赖页 → 82 条异常；把 d1/d2 关闭后一切正常 ⇒ **捕获数据的注入策略需要"仅 heap 页"白名单**。
3. **帧快照错位**：preHex==post.frameHex（逐字节），且与回放终态差 2125B——而回放写事件集中在该区间 ⇒ 快照与真实帧不同源/不同基准（疑似在静态地址 q1−slide 抓取）。需重抓 runtime 地址。
4. **trio 不在 VM 内**：两种模式均未命中 26B/20B/36B 及其变体；VM 不读 heap、不产出 trio 字节。

## 3. 后续 native 消费方（任务 ④）

若 VM 只产出中间材料（当前证据支持），trio 由以下候选产生/消费：
1. **0x10CEC4618**（vm0_b 序列化核心块调用，task-132 新锚点）
2. **0x10CDD46A8**（序列化族；vm0_b 块内调用）
3. **140B q1 写入者**（np207 post 差异 140B；在 VM 返回后的 native 链中）
4. **wrapper 0x10CDF5288 的后继**（薄壳返回后，VM#0 上层链 0x10CEC2D10/3FF0/2780；task-132 已 devirt 为字符串/配置组装）

## 4. 复现命令

```powershell
# 默认（含 d1/d2 → 82 条异常，用于定位冲突）
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_np219.py --all
# 干净回放（不含 d1/d2 → 2071 insns 到 RET）
$env:NP219_SKIP_DEREFS='1'; .\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_np219.py --all
# 变体：同时跳过 q1 放置
$env:NP219_SKIP_Q1='1'; .\.venv\Scripts\python.exe projects\soda_music\scripts\vm1_2130_replay_np219.py --all
```

产物：`devirt/vm1_2130/replay_deep_np219*.json/.txt`（含 rec/space/ins/err/final_regs/write_regions/read_regions/q1_compare/trio_found/placed/writes/reads/pcs）

## 5. 未解 / 下一步（最小集）

1) **重抓帧快照**：runtime 地址 `q1-0x1000 .. q1+0x400`（event 里 q1 ptr=0x16EB73C60 为 runtime，勿减 slide）——用于与回放终态逐字节对拍；
2) **d1/d2 白名单**：仅注入 heap 页（0x280… 段）；image 内指针仅用于观察，不写回；
3) 若重抓后回放仍不产 trio ⇒ trio 确认在 native 层：沿 0x10CEC4618 / 0x10CDD46A8 / 140B q1 写入者推进（纯 Python 骨架 `scripts/pure_trio_2130.py` 已就绪，`compute_*` 待填）。
