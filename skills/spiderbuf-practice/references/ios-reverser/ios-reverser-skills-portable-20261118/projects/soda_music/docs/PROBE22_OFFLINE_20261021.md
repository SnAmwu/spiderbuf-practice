# probe22 离线重切：Medusa/Helios 完整值 + 加密实验（task-49）

> 材料：`dynamic/nextprobe22/{crlf_blocks_full/(8 hex), values_trio/, crlf_hits_detail.txt}`、181 抓包、84 key 空间（8×16B + 11×32hex 变体）。
> 产出：`devirt/sign_core/probe22_offline/{medusa/, helios/, results.json}`；脚本 `scripts/vm_p22_offline.py`。纯离线。

## 0. 结论摘要

| # | 项目 | 结果 |
|---|---|---|
| 1 | **X-Medusa 完整值已重切成功** | 每块按 `X-Medusa\r\n` 后 **拼接多段 b64 run**（1141+196=1337 段），取最小合法 L=**1256ch**（→**942B**）：首 4B LE=**1792598799**（与同窗口 Helios 块 X-Khronos 1792598794 差 5s ✓）、payload 前 16B **8/8 结构常量吻合**。8 个块命中为**同一请求的 1 个唯一值**（已存 medusa_01..08.txt/.bin） |
| 2 | **X-Helios 完整值** | 4 块命中为同一值：`B1u6TzSbJ2p8De42htVeSmUyLYogUHpA3kuwfkdERppUaM6M`（48ch→36B，熵 **5.170**）；与 181 样本分布一致（old 熵均值 5.047，new 4 组均 5.17，same_distribution=True）；无恒定字节位（同 181） |
| 3 | **Medusa payload 结构** | raw=942B：`ts(4B LE) + payload(938B, 熵 7.829)`；payload 前 16B = `27a897a0 4396d529 35567646 288e143c`，与 181 样本模板 **完全同构**（每 4B 组 `[X][Y][0x97 0xa0 / 0xd5 0x29 / 0x76 0x46 / 0x14 0x3c]`）→ 确定性固定头/掩码确认 |
| 4 | **Medusa 加密实验（全否证）** | AES-ECB/CBC/CTR/GCM（84 key × IV=payload前16B/ts4补零/零 × offset）× 明文评分 → **0**；XXTEA（16B key, off 0/4/16）**0**；重复-key XOR **0**；PBStringEncrypt 在 main binary 无符号/字符串 → 无法离线验证（列动态） |
| 5 | **Helios 摘要/加密实验（全否证）** | 新样本+84 key：HMAC-SHA256/SHA1、SHA256、SHA1 对 khronos/argus/medusa_raw/medusa_payload 消息组合 → **0 命中**；AES-CBC/CTR（IV 候选/offset）→ **0**；与 task-45/47 一致 |
| 6 | **Gorgon 本轮** | probe22 CRLF 扫描 0 命中（与 probe21 一致）→ 仍缺 Gorgon 文本样本；真值仍用 probe19 恢复的 `8404404828005adca492eb816f191a9b3200a6e9b7d07a9776de` |

## 1. 完整值（已落盘）
- **Medusa**：b64 1256ch（值见 `medusa/medusa_01.txt`，8 个块内容相同）；raw 942B（`medusa_01.bin`）；ts=1792598799；payload 938B/熵 7.829；head `27a897a04396d52935567646288e143c`。
- **Helios**：`B1u6TzSbJ2p8De42htVeSmUyLYogUHpA3kuwfkdERppUaM6M`（4 块同值）；36B（`helios/helios_01.bin`）。
- 说明：本轮 8 个 CRLF 块来自同一请求窗口，Medusa/Helios 各 1 个唯一值（多块重复）；满足「≥1 完整值」，但**多请求分布对拍需 probe23 抓不同请求**。

## 2. 重切方法（可复现）
1. 对 `crlf_blocks_full/*.hex` 解码，定位 `X-Helios\r\n`/`X-Medusa\r\n`/`X-Khronos\r\n`/`X-Argus\r\n`。
2. Medusa 值在窗口中被非 b64 字节**打断为多段**（1141 + 196ch 等）→ 拼接该锚点后所有 `[A-Za-z0-9+/=]{16,}` run。
3. 在 L∈[1256,1576] 中找最小 L 使 decode 后：首 4B LE∈unix 区间且与同块 X-Khronos 差 ≤300s、payload 前 16B 结构常量评分 ≥6 → L=1256、ts=1792598799、sig=8/8。

## 3. 结构与算法结论
- Medusa payload 前 16B 是 **4×u32(LE)**：高 16 位常量（0xa097/0x29d5/0x4676/0x3c14），低 16 位为 `(34 态, 2 态)` 组合（181 样本统计）；本新样本 `27a897a0 4396d529 35567646 288e143c` 完全符合同构 → **确定性头块/固定 IV 加密头**，非随机 IV。
- 余下 922B 高熵（7.8）→ 加密/混淆负载；配置 key 的直接 AES/XXTEA/XOR 均否证。
- Helios 36B 与 181 样本同分布；配置 key 的摘要/AES 均否证。

## 4. 剩余动态输入清单（probe23）
| 优先级 | 需求 | 说明 |
|---|---|---|
| P0 | **Gorgon 文本样本** | CRLF 0 命中；改锚点 `\r\nX-Gorgon\r\n`/小写/发送点，或 P1 发送点 hook 取最终头值 |
| P0 | **Gorgon/Helios 值写入 PC** | watchpoint 抓生成函数与实参（真实 key/消息） |
| P0 | **Medusa 加密 key/nonce** | 生成函数处抓加密前后 buffer；前 16B 结构头可作已知头校验 |
| P1 | **PBStringEncrypt 实现** | main binary 无该符号 → 在目标进程/其他模块定位并取算法/密钥 |
| P1 | **配置表 key 材料扩窗** | 取 `%u-%s-%s`/sign_key/common_key 段（≥0x8000 或换锚点） |
| P1 | **多请求值样本** | probe23 抓不同 URL/请求的 Medusa/Helios（当前各 1 唯一值），做跨样本分布校验 |
| P2 | 会话/隐藏输入 | session key、trace 内部字段、随机 nonce（Gorgon/Helios 算法输入） |

## 5. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_p22_offline.py
# 输出 devirt/sign_core/probe22_offline/{results.json, medusa/*.txt|.bin, helios/*.txt|.bin}
```

## 6. 否证/未解
- 否证：Medusa payload 用 84 候选 key 的 AES-ECB/CBC/CTR/GCM、XXTEA、重复-key XOR 均不可解；Helios 36B 用 84 key 的 HMAC/SHA/AES 均不匹配。
- 未解：Medusa 加密算法/密钥、Helios 算法/密钥、Gorgon 文本样本（本轮 0）与真实生成输入；Medusa 多请求样本。
