# Gorgon Oracle Fit — 结构分析与假设测试

日期: 2026-07-15  
目标: `com.ss.ios.auto` / AutoMobile v9.1.6 · `x-gorgon` ct20 纯算  
输入产物:

| 文件 | 用途 |
|---|---|
| `artifacts/oracle_pairs_20260715_151426.json` | 可控 URL → 完整头 |
| `artifacts/gorgon_io_20260715_151727.json` | 签名窗口 memcpy dumps |
| `artifacts/h2_apis.json` | 自然流量 88+ Gorgon |
| `artifacts/gorgon_crypto_20260715_153723.json` | CC_MD5/CCCrypt 窗口 |
| `artifacts/gorgon_ptscan_20260715_154009.json` | memmove/memcpy≤512 + kBE 扫描 |
| `artifacts/gorgon_fit_result.json` | 明文×密钥格点穷举 |
| `artifacts/gorgon_decrypt_score.json` | 先解密再打分 |

脚本: `scripts/gorgon_fit.py` · `scripts/gorgon_decrypt_score.py` · `scripts/sign_gorgon_ptscan.py` · `scripts/sign_gorgon_crypto.py`

---

## 1. 结构（已钉死）

```
x-gorgon = 52 hex = 26 bytes
  [0:2]  magic   = 84 04          （恒定）
  [2:4]  nonce   = 客户端 2B      （每签变化；可任意喂）
  [4:6]  pad     = 00 00 | 08 01  （见 §1.1）
  [6:26] ct20    = 待还原变换     （①）
```

| 观察 | 证据 |
|---|---|
| magic 恒 `8404` | oracle 4/4 · h2 50/50 · ptscan |
| 同 URL 再签 → 新 nonce + 全新 ct20（汉明≈20） | oracle empty_a/b；h2 same_url |
| 一次 `native_sign` 内可出现 **2** 条不同 ascii52 | `gorgon_io` events：先出返回头 Gorgon，再出另一条 |
| 最终 hex 串在 RVA `0xeaaaaf4` / `0xeaaa9dc` / `0xeaa70c0` memcpy | ascii52；**从未**见 contiguous `bin26`（`84 04 …` 26B） |
| Argus/Ladon 与 khronos 公式仍成立 | oracle 再验 |

### 1.1 pad `0000` vs `0801`

早期假设「简 query → 0000、带额外 query → 0801」**不充分**：

- oracle: 同 base URL → `0000`；`&foo=1` / 带 `device_id` → `0801`
- ptscan 同 base URL 却得到 `0801`（`8404209c0801…`）

⇒ pad 更像 SDK 内部标志/版本/路径，**不是** ct20 密文的一部分，也**不能**单靠 URL 确定性预测。离线生成时可先固定 `0000`（抓包多数），或透传抓包 pad。

---

## 2. 假设测试结果（全部未全量命中）

### 2.1 明文×RC4 族密钥格点（`gorgon_fit.py`）

候选明文布局（含安卓经典 `url4|stub4|0|00010a04|kBE` 及多种 URL 切片 / LE·BE / pad 嵌入）  
× 密钥（安卓 `4A0016…`、swapN、aid=36 变体、`8404||nonce`、`a443669a` 等）  
× `rc4` / `rc4+nibble` / 重复 XOR  

**结果: oracle 4 条 0 full-match；h2 空 body 子集 0 full-match。**  
（不重复「安卓 RC4 证伪」叙事——本轮是在更大格点上再次确认 **0 命中**。）

### 2.2 先解密再打结构分（`gorgon_decrypt_score.py`）

用上述密钥族解密 ct20，检查是否出现 `kBE@16` / `stub@4` / `z8` / `pt12` / `url4:*`。

**结果: max score = 0**（oracle 4 条无一字段命中）。  
⇒ 即便「密钥错、明文布局对」也应对齐部分字段；当前密钥族下解密缓冲呈高熵，**不像**安卓 20B 明文。

### 2.3 同 URL 差分（假定安卓 PT）

`empty_a` vs `empty_b`：仅 khronos +1 ⇒ 假定 PT 只在 byte\[19\] 不同；导出 keystream **不相等**（符合 nonce 参与流密码）。无新信息，仅与「nonce 进密钥」相容。

### 2.4 I/O 相关缓冲

| 缓冲 | 结论 |
|---|---|
| `eabb444` 的 20B | 时序上夹在 ascii52 前后，但 **≠ ct20**，且 **不含 kBE/kLE** |
| 运行时 20B `49ad6ace507947afc696cbb7b2f58b90437451fe` | 会话内稳定；**不在** Mach-O 静态字面量；出现在 Gorgon hex **之后**；与 ct XOR/RC4 无结构命中 |
| `CC_MD5` @ `0x11124e48` | 吃 MSSDK JSON `{"req_info":…device_id…}` → 偏 Medusa/报告，**不是**短 URL hash |
| 签名窗口内 **无** URL/`pathq` 的 `CC_MD5` | url-hash 若存在，是 **自研变换**（非 CommonCrypto） |

### 2.5 明文猎取（`sign_gorgon_ptscan.py`）★★

武装 `getFeatureHash` 期间 hook **memcpy + memmove**，长度 **4–512**，事后在全部 dumps 里搜 `khronos` 的 BE 四字节。

| 轮次 | dumps | dumpHits(含 kBE) | 返回 Gorgon |
|---|---|---|---|
| `…153936` (16–64) | 13109 | **0** | `8404207c0000…` |
| `…154009` (4–512) | 23692 | **0** | `8404209c0801…` |

**结论（强）:**

1. 在 libc 拷贝可见范围内，**不存在**含 raw `khronos` BE/LE 的 20B 经典明文缓冲。  
2. 要么 iOS Gorgon **明文根本不含 khronos**（时间只走 Argus/Ladon），要么明文只通过 **寄存器/逐字节 STR/自研 copy** 组装（CFF 内）。  
3. **bin26 同样从未**经 memcpy/memmove 出现——26B 形态可能只在栈上拼完立即 hex，或只存 hex。

---

## 3. 静态 / IDA

| 项 | 状态 |
|---|---|
| `native_sign` VA `0x10ea81374` | CFF；序言 `w24 = 0xa443669a`；大量 BL |
| Stalker 热点 `0xeaea450/4a8` | 像 allocator/间接跳，非密码叶子 |
| `0xeabb444` | 函数中部 `add`，仅是某次 20B memcpy 的 LR |
| AutoMobile IDA | 进程在、`.id0` 锁着；**MCP `:13338` 无响应**（`:13337` 仍是别的 so） |
| Hex-Rays / CFF devirt | **阻塞** |

---

## 4. 分类（①②③）

| 字段 | 类 | 说明 |
|---|---|---|
| magic / 形态 | ① 协议 | 可离线组包 |
| nonce | ① 客户端盐 | 任意 2B（`CE0[7]\|\|CE0[3]`） |
| pad | ①/? | `CE0[1]\|\|CE0[6]`；可固定 `0000` 或 `0801` |
| ct20 | ① | ✅ classic XG；见 `sign_ios.gorgon_pure` |
| Medusa/Helios | ①+② | 后置；e2e 可 oracle 透传 |

---

## 5. 是否更新 `sign_ios.py`

**是。** 已写入 `gorgon_pure` / `x_gorgon` / `sign_with_gorgon`（字节级对拍通过）。

---

## 6. 首页 e2e

**已执行（单次）。** `artifacts/e2e_home_success.json` — HTTP 200 / `status:0`。

---

## 7. Blocker（历史）

| # | 项 | 现状 |
|---|---|---|
| B1 | ct20 叶子 | **已解除**（XG） |
| B3 | IDA Hex-Rays | 仍可选；Gorgon 不依赖 |
| # | Blocker | 建议动作 |
|---|---|---|
| **B1** | ct20 叶子未定位 | 恢复 AutoMobile IDA MCP（`Ctrl+Alt+M`），decompile `0x10ea81374` CFF → 找 20B 变换 handler |
| **B2** | 明文/bin26 不经 memcpy | **勿再 Stalker.transform**（会毁脚本）。已用 Interceptor 写采样：`gorgon_stalk_20260715_160458.json`；下一刀盯 **ascii52 上游**（hex 之前）或 `0xeabb444`↔ct20 差分 |
| **B3** | pad 非纯 URL 函数 | 先忽略；生成时默认 `0000` |
| B4 | Medusa/Helios | 等短 Gorgon e2e 证明是否强制 |
| B5 | Stalker 重插桩 | **已修** → Interceptor-only（`SIGN_PURE_IOS.md` §2.6） |

**明确非 blocker:** 短令牌（Khronos/Argus/Ladon/stub/dp）；设备 oracle（`getFeatureHash`）已稳定；写采样会话存活。

---

## 9. 补记（ascii52 上游 / bin26 / PT20 / ct20）

见 [GORGON_ASCII52_UPSTREAM.md](GORGON_ASCII52_UPSTREAM.md) 与 `artifacts/e2e_home_success.json`。

- **bin26 已抓到**（hex 叶 `0xeae0810` / builder `0xea4aa3c`），≡ 返回头。
- **PT20** = `MD5(query)[0:4] || 00×8 || 01060904 || BE(khronos)`。
- **ct20** = classic XG（`hex_CE0`→BA8→initial→calculate）；已写入 `sign_ios.gorgon_pure`；真机+artifact 全对拍；首页 e2e 成功。
- 安卓 R115 RC4 密钥族仍为 0 hit — 那是错族，不是「不可还原」。


```powershell
cd e:\PythonCodeObject1\ios_reverser_opus
.\.venv\Scripts\python.exe projects\dongchedi\scripts\gorgon_fit.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\gorgon_decrypt_score.py
# 设备（单次，不打业务网）:
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_gorgon_ptscan.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_gorgon_crypto.py
```
