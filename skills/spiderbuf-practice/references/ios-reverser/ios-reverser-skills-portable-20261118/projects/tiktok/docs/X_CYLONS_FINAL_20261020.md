# X-Cylons 最终报告（2026-10-20，iOS TikTok 43.8.0 frontier WS）

> 结论先行：**18B 纯算闭环未完成**。已把目标从"无样本"推进到"结构+生产者机+输入材料"级：
> 18B = 2B 头 + 16B 块；token 由 MusicallyCore 的 **LTC/SM3 密算流水线**在客户端生成，
> 依赖 query 与时间；但后级掩码/装配（时间掩码函数）为定制实现，未能逆出纯 Python 公式。
> 本文件按目标 fallback 条款给出**最小取数方案**与全部证据索引。

## 1. 已验证的结构

| 结论 | 证据 |
|---|---|
| 24 base64 字符 = 18B = 2B head + 16B block + 2B trailer（head 是块首 2B，整体结构 [2B‖16B] 后接 2B 校验/尾部） | `x_cylons_golden_samples.json`、`real_tokens_*.json` |
| 同一 query、不同时间：**P={0..13,16,17} 共 16 个位置**上.token[t]^token[t0] 为同一字节（时间掩码 s(t) 单字节作用于 P） | 39 条同 query 连续样本（跨 ~180s），`real_tokens_20261020_182453.json`（第 29 轮复验：P 差值全等 True） |
| P 各位 = `B_k(query) XOR s(t)`（**B_k 逐位不同**，不是全 16 位同值；旧"全相等"结论属 oracle-block 路径） | 第 29 轮复验：P 内字节非全等，但跨时间差值恒等 |
| 特殊位（不在 P 内）：`T15 = v XOR C(query)`（组内恒定；39 条 C=0xBD，另一组 C=0xB6）；`T14 = f(v)`（组内单值、无冲突） | 第 29 轮 `tk_mask_solve.py` 复验 |
| 不同 query：B_k 任意变化 | 短 query vs 长 query 对比（N1/N2），`hs_full_20261020_190410.json` |
| ws_key（Sec-WebSocket-Key）不参与：同 query 不同 ws_key 的块差仍是单字节时间掩码 | 早期 6 组金样本 |
| 请求头里只有 X-Cylons 一个安全头（无 Argus/Gorgon/Ladon/Khronos） | `hs_full_*.json` |
| 时间取 epoch 秒（整秒）；同一秒/同一 query 下 token 相同 | 时间相关实验 `x_cylons_oracle_series_*`（block 路径样本）与真机样本 |
| 真 token 与 ws 重连方式无关，是 frontier 请求自身头 | 真 token oracle（poison 重连）40+ 条 |

## 2. 生产者机（已定位并部分复刻）

- **0x260D5C54 = SM3 压缩原语**（CFF 平坦化，函数范围 0x260D5C54–0x260D6048）；
  标准 SM3 IV（…b0fb0e4e），压缩重放 **457/457 与设备状态逐字节一致**；
- 状态布局：`[8B LE 消息长度][32B SM3 状态 V（32-bit 小端字序）]`；
- 纯 Python 已具备：`scripts/tk_sm3.py`（标准 SM3，设备材料逐字节验证）、
  `scripts/tk_arx_pure.py`（该 ARX/SM3 机纯复刻，truth 验证）、
  `scripts/tk_r264_g_pure.py`（LTC 定制 cipher 核）；
- 重连窗口真实 SM3 轨迹包含：
  - query/param 串 64B 分块（`lc_id=...`、`code=438034&aid=1233...` 等）；
  - `SM3(sign_key ‖ LE32(rand2) ‖ sign_key)`（68B，keystream 派生式）；
  - `SM3(0x00×16)`、`SM3(aid=1233&source_type=…&group_id=…)` 等；
  - sign_key = `b82dc67928c9669804a9bd55e5adaf6afc974e018ec91e7338cf5d80725c2433`；
- 结论：**18B 由客户端 LTC/SM3 流水线生成，不依赖服务端下发密钥**；
  但 16B 块不是任何 SM3 中间态/摘要的直接截取/异或（1488 候选 + 1350 时间函数候选全灭），
  后级存在定制掩码/装配步骤未能还原。

## 3. 已排除的路线（勿重复）

- MSSDK 注册的 http/ws "callback"（`+[MSBOV a:info:]` 的 info 字典值）是 `__DATA`
  数据/句柄，不是代码指针；重连窗口无调用；
- AES CBC 核（0x25FC6CF8/0x25FC6568）在重连窗口的调用是设备遥测流，与 token 无关；
- 设备代码段中无 "X-Cylons" 字面量；头名来自服务端 TNC 配置；
- 动态 hook 稳定性限制：memcpy stub（0x274f9e90）hook 会破坏 App；全堆 `Memory.scanSync`
  触发 Jetsam；`Stalker.follow` 网络线程挂死；br2/thunk 组合 hook 销毁脚本；
- 简单摘要时间掩码：306 + 1350 个候选（SM3/MD5/HMAC/appKey/keyed、多级、各种时间编码）
  在同 query 组上**全部不匹配** ⇒ s(t) 是定制 LTC/VM 函数。

## 4. 最小取数方案（fallback）

目标允许在无法纯算时给出最小取数方案。当前最小、可复现的取数路径：

1. **真 token oracle（已自动化）**：rootless 设备 + Frida agent；
   `scripts/tk_real_tokens_run.py`（`hooks/tk_real_tokens.js`）：
   重启 App → 快速 attach → 等首握手 → `poison`（对当前 SSL* 写非法 WS 帧）触发重连
   → 从 SSL_write 明文抓 `X-Cylons` 值 + 完整握手 URL；每次 ~1.7–4.8s，可连续采 40+ 条。
   产物：`artifacts/real_tokens_*.json`（token、ts、url）。
2. **同 query 组校准**：同一 query 下抓 ≥3 条不同秒 token，可提取时间掩码差分
   `s(t1)^s(t2) = token(t1)^token(t2)`（整块恒等字节）；
3. **若需任意未来时刻 token**：当前必须仍走设备 oracle（每次握手前采集）；
   纯算替代尚未完成（缺后级掩码/装配公式）。
4. 证据：40+ 真 token、短/长 query 模板 N1/N2、SM3 状态轨迹 457/457 重放、
   完整握手头、无效路线记录（见 §3）。

## 5. 后续 work（若继续）

- 静态：对 LTC 机（`tk_arx_pure.py` 已可执行 SM3/ARX）做**时间掩码生成**的穷举/符号化
  （给定 t、sign_key、rand2，输出 1B mask），用 39 条同 query 真 token 逐字节对拍；
- 或对 16B 块做 LTC cipher 输出/keystream 组合的更大规模搜索（多状态、置换、字节序）；
- 或继续找 header 注入点（NSURLRequest/CFHTTPMessage/TTNet header map）以抓完整输入。

## 6. 证据文件索引

- `artifacts/x_cylons_golden_samples.json`（最初 6 组金样本）
- `artifacts/real_tokens_*.json`（40+ 真 token，含 URL/时间）
- `artifacts/hs_full_*.json`（完整握手请求头 + token）
- `artifacts/sm3_state_*.json`（SM3 状态级轨迹，457/457 可重放）
- `artifacts/absorb_*.json`（64B 块级轨迹）
- `artifacts/mssdk_offsets_*.json`、`mssdk_enum_*`、`msbov_final_*`（MSSDK 面）
- `artifacts/aes_ws2_*`、`memcpy_trace_*`、`tokenscan`（失败路线证据）
- 工具：`hooks/tk_real_tokens.js`、`scripts/tk_real_tokens_run.py`（oracle）；
  `scripts/tk_sm3.py`、`scripts/tk_arx_pure.py`、`scripts/tk_r264_g_pure.py`（纯复刻组件）；
  `scripts/tk_offline_solve*.py`（离线候选检验）
