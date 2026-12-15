# 离线算法穷举：Gorgon 20B / Helios 36B / Medusa payload（task-45）

> 数据：抓包 181 条（`artifacts/parse_20261021_203713/`）、task-33 payload 样本、probe19/20 新值、
> 配置表 8×16B key（probe4 运行期表）。产出：`devirt/sign_core/algo_bruteforce/{bruteforce_results.json, np20_medusa_*}`；
> 脚本 `scripts/vm_algo_bruteforce.py`。纯离线，不连设备。

## 0. 结论摘要

| # | 项目 | 结果 | 强度 |
|---|---|---|---|
| 1 | **Gorgon[6:26] 20B 穷举**：575 个消息模板（单/双/关键三字段，字段含 URL/path/query/body/body-MD5/khronos/argus/ladon/tt-token/tt-request-time/trace-id/cookie/UA/device_id/install_id/sessionid；分隔符 ""/&） × **40 个 key 变体**（8 配置 key 的 raw16/ascii32/rev16/sha256/md5） × 10 算法（SHA1、SHA1(key‖msg)、SHA1(msg‖key)、HMAC-SHA1、SHA256 截断 20B×2、SHA256(key‖msg) 截断×2、MD5+SHA1 拼接）→ **0 命中（首样本即无匹配，故无需 181 验证）** | 否证（在空间内） |
| 2 | **Helios 36B 穷举**：同上 575 模板/40 key × {HMAC-SHA256、HMAC-SHA1、SHA256、SHA256(key‖msg)、HMAC-SHA384 截 36、SHA384 截 36、SHA1 组合截 36}，对照 full/after4/first32/last32/first20 → **0 命中**；AES-CBC/CTR（16 key×IV=first16/first12pad×off 0/4/16）可打印率>0.85 → **0 命中** | 否证（在空间内） |
| 3 | **Medusa**：①probe20 CRLF 长 b64 候选 **最长连续 b64=498 字符→372B**，首 4B LE=**1792598255**（unix ✓）——但值被 dump 窗口截断（期望 1256–1576 字符），**真值仍缺**；②**181 条真实 payload 的字节位结构已定量**（见 §3）：每 4B 组 = `[X(34 值)][Y(2 值)][固定][固定]`，16B 内 8 个字节位恒定 → 非随机 IV，而是**固定头/掩码或固定 IV 加密的头块**；③AES-CBC/CTR（key 候选×IV=前16B/ts4/zeros）、重复-key XOR、XXTEA（16B key，LE，off 0/4/16；严格可打印判据）→ **全部 0 命中** | 部分（格式/结构定量，算法否证） |
| 4 | 纯算边界 | **Gorgon/Helios/Medusa 均不能由「配置表 key + 可见请求字段」纯算复刻**（本空间穷举完成）；需动态获取 hash/AES 的**真实 key 与输入**（见 §4） | 高 |

## 1. Gorgon 穷举（181 样本）

- 目标：`gorgon[6:26]` = 20B 高熵段（bytes: `84 04 | flags | ... | 20B`）。
- 搜索空间：
  - 消息模板 575：16 字段单字段、双字段（无分隔/`&`）、6 组关键三字段拼接；
  - key 变体 40：8 个配置 16B key × {raw16, ascii32, rev16, sha256(raw), md5(raw)}；
  - 算法 10（见 §0-1）。
- 结果：**首样本零命中 → 直接否证该空间**，无需 181 一致性检验（181 样本全部要求同一算法/模板/key）。
- 边界缩小：20B 段不是「可见字段简单拼接的 SHA1/HMAC-SHA1/HMAC-SHA256 截断 + 配置表 key」；**需要动态输入**：
  1. 实际参与 hash 的**规范消息**（很可能含隐藏字段：session key、trace 内部字段、随机 nonce、请求体摘要的非可视域）；
  2. 实际 **key**（配置表 `sign_key/common_key` 的真实解码字节、或运行时派生 key）；
  3. 20B 是 SHA1 截断还是自定义 MAC（若 SHA1 精确 20B；否则前 20B/后 20B 选择）。

## 2. Helios 穷举（181 样本，36B）

- 搜索空间：575 消息模板 × 40 key × 7 摘要算法（HMAC-SHA256/SHA1、SHA256、SHA256(key‖msg)、HMAC/SHA384 截 36、SHA1 组合），对照 full / after4 / first32 / last32 / first20；AES-CBC/CTR 解密（key 16/24/32 候选；IV=first16/first12pad；offset 0/4/16）。
- 结果：**全部 0 命中**。
- 边界：36B 不是「可见字段 + 配置表 key 的 HMAC/SHA 截断」；AES 也无法用简单 IV 解出明文。可能为 AES-GCM（36=12 nonce+24/…）或**自定义白盒/混淆 MAC**；需动态取 key/nonce/明文。

## 3. Medusa 结构与穷举

### 3.1 probe20 CRLF 候选（新样本）
- 文件 `dynamic/nextprobe20/values_real/crlf_X-Medusa.txt`：最长连续 base64 **498 字符**（→372B），解码首 4B LE = **1792598255**（unix，格式 ✓）；后续被非可打印字节打断（dump 窗口截断）→ 期望完整值 1256–1576 字符，**仍缺尾**。
- 已落盘：`np20_medusa_value.txt`（498ch）、`np20_medusa_raw.bin`（372B）、`np20_medusa_meta.json`。

### 3.2 181 条 payload 前 16B 字节位统计（**关键新结果**）
对 181 个抓包 payload（raw[4:]，即去掉 4B ts 后的负载）逐位置统计 unique：

| 位置 | unique | 常量 |
|---|---|---|
| 0 / 4 / 8 / 12 | **34** | — |
| 1 / 5 / 9 / 13 | **2** | — |
| 2 / 6 / 10 / 14 | **1** | `0x97 / 0xd5 / 0x76 / 0x14` |
| 3 / 7 / 11 / 15 | **1** | `0xa0 / 0x29 / 0x46 / 0x3c` |

- 即 **16B = 4 × u32（LE）**，每个 u32 形如 `0xA097_YY_XX` / `0x29D5_YY_XX` / `0x4676_YY_XX` / `0x3C14_YY_XX`，其中高 16 位常量、byte1 仅 2 值、byte0 34 值。
- 解释假设：
  1. **固定头/掩码**：16B 头为结构化的元信息（版本/类型/tag + 2-bit 标志 + 34 态计数），非随机 IV；
  2. **固定 key/IV 加密的头块**：若 plaintext 头块为小整数（高字节 0），经固定 IV 的块加密后仅低字节变化 → 与观测一致；
  3. 16B 可能对应 4 个 **word 标签**（0xA097/0x29D5/0x4676/0x3C14 为高 16 位常量标签）。
- 结论：**payload 不是「随机 IV+密文」简单结构**，前 16B 是确定性的结构化头；这为后续「取 key 后解密余下 payload」提供已知头部（可做已知明文攻击/验证）。

### 3.3 算法试验（全部否证）
- AES-CBC/CTR：key 候选 40 变体（16/24/32B）× IV ∈ {payload 前 16B, ts4 补零, 零} × 载荷偏移 {0,4,16} → 可打印率 >0.9 命中 **0**；
- 重复-key XOR（8 key×4 载荷）>0.8 可打印 → **0**；
- XXTEA（16B key、LE、32B 块、off 0/4/16）严格可打印 >0.85 → **0**；
- PBStringEncrypt：静态无该函数名（main binary 无命中），未实现专用试验 → 若无沙箱内算法样本无法验证，列为待动态。
- **结论**：payload 加密算法不是「配置表 key 直接 AES-CBC/CTR/XOR/XXTEA」；但前 16B 结构化头揭示可做**已知头验证**，需动态取 key/nonce 后再试。

## 4. 必须动态 hook 的输入清单（按优先级）

| 优先级 | 目标 | 说明 |
|---|---|---|
| P0 | **Gorgon/Helios 值写入 PC** | 对值 buffer 设只读 watchpoint / `MemoryAccessMonitor`，抓写入函数入口与实参（消息、key、中间状态） |
| P0 | **Medusa 生成函数** | 同 watchpoint 抓 payload 生成点；同时抓加密前后 buffer（前 16B 结构化头已知，可验证） |
| P0 | **配置表消费点** | hook 0x10cd93a08/0x10cde5ed0 等，dump `sign_key/common_key` 等 entry 的**真实字节值与使用位置** |
| P1 | 会话/隐藏输入 | 抓生成时的 session key/trace 内部字段/随机 nonce（非可见 header） |
| P1 | 加密参数 | AES key/IV/nonce（若 Medusa 为 AES；前 16B 头可做匹配） |
| P2 | probe21 CRLF 扩窗 | `X-Medusa\r\n` 命中后 dump anchor+0x00..+0x800，补全 Medusa 真值（498→1256–1576 字符） |

## 5. 复现

```powershell
.\.venv\Scripts\python.exe projects\soda_music/scripts/vm_algo_bruteforce.py
# 输出 devirt/sign_core/algo_bruteforce/bruteforce_results.json（gorgon/helios/medusa 全部试验）
#      np20_medusa_value.txt / np20_medusa_raw.bin / np20_medusa_meta.json（probe20 CRLF 候选）
```

## 6. 否证清单（本空间内）
1. Gorgon[6:26] ≠ 可见消息字段拼接的 SHA1/HMAC-SHA1/HMAC-SHA256-截断（配置表 8 key 的 40 变体）。
2. Helios 36B ≠ 可见消息字段的 HMAC-SHA256/SHA1、SHA256/384 截断、AES-CBC/CTR 简单解密（同 key 集）。
3. Medusa payload ≠ 配置表 key 的 AES-CBC/CTR、重复-key XOR、XXTEA 解密；payload 前 16B = 4×u32 结构化头（8 个恒定字节位），非随机 IV。
4. Medusa 完整值仍缺（probe20 候选 498/1256+ 字符）→ probe21 扩窗。
