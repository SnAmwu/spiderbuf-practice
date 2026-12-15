# probe27 AES 调用用途判定（task-56）

> 材料：`dynamic/nextprobe27/{crypto_exports.txt, np27.events.jsonl}`（7 组 CCCrypt 调用、dataIn/密文、key/iv）。
> 产出：`devirt/sign_core/crypto_exports_analysis/{results.json, call_*_pt.bin}`；脚本 `scripts/vm_aes_exports.py`、`vm_aes_patch_results.py`。纯离线。

## 0. 结论摘要

| # | 结论 |
|---|---|
| 1 | **7 组 AES 调用属 MSSDK AppLog（ss_app_log）链路**，与 device_register tt-data、TicketGuard、B1 三头**无关** |
| 2 | **call 3/5 已完整解密**：ECB、key=ASCII `yuNttCSojTyxZods`(16B) → 256B JSON：`{"magic_tag":"ss_app_log","message":"success","server_time":"1792599628","is_crash":0,"stop_interval":3600,"configs":{"debug_settings":{"should_submit_debugreal":0},"file_settings":{"should_upload_file":0}},"success_count":2,"error_count":0,...}` → **AppLog 配置/响应解密确证**（明文已存 `call_3_pt.bin`、`call_5_pt.bin`） |
| 3 | call 1/2/4：CBC、key=ASCII `D58F7DE0-4020-4A9A-A11D-268BA6B0`(32B)、iv=ASCII `98C488C0-E69B-47`(15B+未知第16B)；启动 2.7–4.2s，与 call3/5 同链路，疑 AppLog 加密事件/文件数据；IV 未完整捕获 → CBC 未复现明文（CTR 试验仅首字节假阳性） |
| 4 | call 6/7：ECB **加密** 16B 数据（明文 `"469"+0x0d×13`）；key 分别 binary16 `fa943998…`(n6) / ascii32 `a925fe0f…`(n7)；输出 `77e78f72…`/`56fb1095…` → AppLog 小段数据（疑日志批号/事件块）加密，非 B1 头值 |
| 5 | **Gorgon/Helios 重试否证**：用真实 AES key/IV 对 575 消息模板做 AES-CBC/ECB 加密 → **0 命中**（不生成 `8404…` tail20 / `3zt…`/`B1u6…` 36B） |
| 6 | **Medusa 重试否证**：942B 负载用真实 key/IV 做 AES-CBC/CTR/ECB 解密 → **0 命中**；payload 前16B `27a897a0…` ≠ AES-ECB(零块) keystream → 非这些 key 的 AES 加密 |

## 1. 7 组调用明细与用途

| n | op | mode | 长度(in→out) | key/iv | 判定 |
|---|---|---|---|---|---|
| 1 | decrypt | CBC | 240→224 | key=ASCII UUID32 `D58F7DE0-…-268BA6B0`, iv=ASCII `98C488C0-E69B-47` | AppLog 加密事件（同链路） |
| 2 | decrypt | CBC | 256→240 | 同上 | 同上 |
| 3 | decrypt | **ECB** | 400→256 | key=ASCII `yuNttCSojTyxZods` | **AppLog JSON 解密（已复现）** |
| 4 | decrypt | CBC | 144→128 | 同上 CBC key/iv | AppLog 加密事件（疑） |
| 5 | decrypt | ECB | =n3 | =n3 | **AppLog JSON（=n3 同一密文）** |
| 6 | **encrypt** | ECB | 16→16 | key=binary16 `fa9439981492bd07450f42f47a0a6f59` | AppLog 小段加密：ct=`77e78f7211179ed539d72c9e6a163e94` |
| 7 | **encrypt** | ECB | 16→16 | key=ascii32 `a925fe0f8c0a09ff88ef27e0e90d3128` | AppLog 小段加密：ct=`56fb1095c97c17360d3dd5205692eab1` |

- 判据：call3/5 明文 magic_tag=**ss_app_log**（MSSDK AppLog SDK 标识）、JSON 内容为 AppLog 上报配置；全部调用在启动 2.7–4.2s（AppLog 初始化阶段），与请求/头值生成无关。
- call6/7 明文 "469\r\r…"（0x0d 是 AppLog 记录分隔/填充），加密输出 16B 小块，疑用于日志批号/块加密。

## 2. Gorgon/Helios/Medusa 重试（真实 AES key/IV）

- key 池：call 各组 key 变体（ASCII16/24/32、binary16、hex 变体）+ iv 池（ASCII15/16、zero、rand16）。
- Gorgon：575 模板 × AES-CBC/ECB 加密后比较 tail20（20B 段）→ **0 命中**。
- Helios：同法比较 36B 完整/after4/first32 → **0 命中**。
- Medusa（942B 完整值）：AES-CBC/CTR/ECB 解密全负载 → **0**；payload 前16B 与 AES-ECB(零块) 不匹配 → 非这些 key 的 AES 加密。
- 结论：**Gorgon tail20 / Helios 36B / Medusa payload 均不是这 7 组 AES key/IV 的 CBC/ECB 直接产物**；B1 三头算法仍需别的 key/路径（AppLog 链路无 B1 相关性）。

## 3. 剩余动态需求（probe28）
1. **CBC IV 完整 16B**：hook CCCryptorCreateWithMode 的 iv 参数按 16B 二进制 dump（当前仅 15B ASCII）→ 可解 call1/2/4 明文，最终确证 AppLog 事件用途。
2. **call 6/7 输出 buffer/去向**：抓加密输出指针与后续用法（是否进 AppLog 上报包）。
3. **请求窗口 AES**：在请求/头值生成窗口 hook CCCrypt（非启动阶段），记录调用栈，验证 device_register/TicketGuard/B1 头是否另有 AES。
4. **Medusa/Gorgon/Helios 生成函数 key**：对值 buffer 写点设 watchpoint，抓真实 key/消息。

## 4. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_aes_exports.py        # 解析 7 组 + 解密/加密/重试
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_aes_patch_results.py  # 写入用途结论
```
