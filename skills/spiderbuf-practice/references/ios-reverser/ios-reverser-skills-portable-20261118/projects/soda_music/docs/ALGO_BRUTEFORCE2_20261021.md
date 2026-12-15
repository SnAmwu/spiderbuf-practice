# 离线重试：新 key + Medusa 重切 + 配置表解析（task-47）

> 材料：`dynamic/nextprobe21/{config_32hex_candidates.txt, config_table_dumps/(6×16KB), np21.events.jsonl}`、
> `dynamic/nextprobe20/values_real/crlf_X-Medusa.txt`、task-45 空间（181 抓包 + 8×16B key）。
> 产出：`devirt/sign_core/algo_bruteforce2/{results.json, medusa_prefix.bin, medusa_prefix.txt}`；脚本 `scripts/vm_algo2_task47.py`。纯离线。

## 0. 结论摘要

| # | 项目 | 结果 |
|---|---|---|
| 1 | **Medusa 重切** | `crlf_X-Medusa.txt` 实际仅含 **1 个连续 b64 run = 498 字符**（无第二段可拼接，其余为内存渲染的非 b64 字节）→ **完整 1256–1576 值不在该文件**。已定位其**合法前缀**：496ch/372B，首 4B LE=**1792598255**（unix），payload 前 16B **8/8 结构常量全吻合**（0x97/0xa0、0xd5/0x29、0x76/0x46、0x14/0x3c）→ 起点/格式确证；完整值需 probe22 同 anchor 扩窗（≥0x800） |
| 2 | **新 key 重跑（84 keys）** | 11 个 32hex × {raw16, ascii32, md5, sha256} + 原 40 变体 = **84 key**；重跑 task-45 的 575 消息模板 × 10 摘要算法（Gorgon 20B）+ 7 摘要/ AES-CBC/CTR（Helios 36B）+ 新增 AES-GCM(12+8+16) 试验 → **全部 0 命中（无首样本候选，无需 181 验证）** → 进一步否证「可见字段 + 配置 key」组合 |
| 3 | **配置表 6×16KB dump** | 解码后：**32hex 命中 10 个**（与 `config_32hex_candidates.txt` 的 11 个候选同源；1 个可能越窗/被过滤）、**64hex 命中 0**、**`%u-%s-%s`/sign_key/common_key 字面 0 命中**（窗口未覆盖该段）→ key 空间未实质扩充；需更宽窗口/换锚点（X-Medusa anchor 窗口固定落在其他表段） |
| 4 | 纯算边界 | Gorgon/Helios 仍不能由「可见字段 × 配置候选 key（84 变体）」复刻；Medusa 完整值仍缺（仅 372B 前缀） |

## 1. Medusa 重切结果

- 源文件 `dynamic/nextprobe20/values_real/crlf_X-Medusa.txt`：4790 字符/22 行；其中可打印 b64 仅 **1 个 run（498 字符）**，其后均为内存渲染的非 b64 字节（NUL/指针/其他数据）。
- 提取前缀（496 字符可 4 对齐 → 372B）：
  - 首 4B LE = **1792598255**（unix 秒 ✓）
  - payload 前 16B 8 个恒定字节位 **全部吻合** 181 样本统计模式（`0xA097_YY_XX / 0x29D5_YY_XX / 0x4676_YY_XX / 0x3C14_YY_XX`）
  - head `efe0d86a c7ab97a0 a395d529 d5557646…`；payload 熵 7.466
- 结论：**起点正确、格式正确，但值被 dump 窗口截断**（应为 1256–1576ch ≈ 941–1182B，当前仅 372B）；该文件无可拼接第二段。
- 已落盘：`medusa_prefix.bin`（372B）、`medusa_prefix.txt`（496ch）。

## 2. 新 key 重跑（task-45 空间扩展）

- key 集合：原 8 个配置 16B key × 5 变体 = 40；新增 11 个 32hex 候选 × 4 变体（raw16 / ascii32 / md5(raw16) / sha256(raw16)）= 44；合计 **84 keys**。
- Gorgon：575 消息模板 × 84 key × 10 算法（SHA1、SHA1(key‖msg)、SHA1(msg‖key)、HMAC-SHA1、SHA256 截 20B×2、SHA256(key‖msg) 截×2、MD5+SHA1）→ **首样本 0 命中**。
- Helios：同 575 模板 × 84 key × 7 摘要算法 + AES-CBC/CTR（IV=first16/first12pad × off 0/4/16）+ **AES-GCM（36B 布局 12 nonce + 8 ct + 16 tag）** 可打印判据 → **全部 0 命中**。
- 结论：扩展 key 后仍否证；Gorgon/Helios 的 key/消息不在「可见字段 + 这 84 个候选 key」空间内。

## 3. probe21 配置表 dump 解析

- 输入：`config_table_dumps/cfg_1..6_X-Medusa.hex`（6×16KB，共 96KB）。
- 解析结果：
  - **32hex（16B 候选 key）：10 个**（与 11 个候选同源；差异 1 个可能是边界截断/被上下文过滤）
  - **64hex（32B key）：0 个**
  - 格式串 `%u-%s-%s`：**0 命中**；`sign_key`/`common_key` 字面：0 命中
  - 窗口内可见锚点：X-Medusa(+8192)/X-Helios(+8048) 固定偏移（与既有表同源），但本窗口未覆盖 key 材料/格式串段
- 结论：本批 16KB dump 只能在候选 key 上重复已有 11 个 32hex；**要拿 sign_key/common_key 等 key 材料需扩大窗口（≥0x8000）或换锚点（format_strings 区）**。

## 4. 新输入需求清单（给 dynamic/probe22）

| 优先级 | 需求 | 说明 |
|---|---|---|
| **P0** | `X-Medusa` CRLF anchor 扩窗 ≥0x800 | 当前值被截断为 372B；同 anchor 读取 anchor+0x00..+0x800 即可拿完整 941–1182B（b64 1256–1576） |
| **P0** | Gorgon/Helios 值写入 PC | 值 buffer 只读 watchpoint/MemoryAccessMonitor，抓生成函数与实参（真实 key/消息） |
| P1 | 配置表扩窗/换锚点 | 取 `%u-%s-%s`/`sign_key`/`common_key` 段落（≥0x8000 或按 format 串锚点），补全 key 材料 |
| P1 | 会话/隐藏输入 | session key、trace 内部字段、随机 nonce（Gorgon/Helios 算法输入） |
| P1 | Medusa 加密参数 | 若为 AES：key/IV/nonce；前 16B 结构头可用作已知头校验 |
| P2 | CRLF 多轮扫描 | probe21 本轮 CRLF 0 命中（瞬态），可 ≥300MB/多轮 + name+0d0a 就地校验 |

## 5. 复现

```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_algo2_task47.py
# 输出 devirt/sign_core/algo_bruteforce2/results.json
#      devirt/sign_core/algo_bruteforce2/{medusa_prefix.bin, medusa_prefix.txt}
```

## 6. 否证/未解
- 否证：84 个 key 变体 + 可见字段组合仍无法复刻 Gorgon 20B / Helios 36B（摘要/AES/GCM 均 0）。
- 否证（本窗口）：配置表 16KB dump 未包含 `%u-%s-%s`/sign_key/common_key，也无 64hex。
- 未解：Medusa 完整值（缺 569–810B；需 probe22 扩窗）；Gorgon/Helios 真实 key/消息（需动态写点/watchpoint）；配置表 key 材料（需更宽窗口）。
