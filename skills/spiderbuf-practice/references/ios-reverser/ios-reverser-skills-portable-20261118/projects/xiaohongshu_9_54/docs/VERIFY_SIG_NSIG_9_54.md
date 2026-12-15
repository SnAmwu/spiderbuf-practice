# 独立复算 x-mini-sig / x-mini-nsig（9.54）

> 第二方验证：本文件由 `scripts/static_entry/verify_sig_nsig_954.py` 从原始抓包字节**独立实现**得出，
> 不引用 static-sig 的代码或中间量；仅固定参数 `ROOT_KEY` 采用 lead 提供的先验值。

## 1. 数据与口径

- 数据源：`capture/xhs954_spawn_20261107_190018.jsonl`（sign=105）+ `capture/xhs954_spawn_regbase_20261107.jsonl`（sign=102），共 **207** 条。
- 每条记录字段：`method/url/payload/mua(JSON)/sig(64hex)/nsig(64hex)`；`mua.n`=32hex nonce，`mua.m`=毫秒时间戳，`mua.k`=设备 key 材料。
- URL 落盘上限 **1200** 字符：=1200 者视为截断（4 条），不参与命中率统计，单独列出。
- 有效样本 **203** 条。

## 2. sig 结论（A）

公式：`P1 = METHOD + "\n" + path + "\n" + query + "\n" + sha256(body).hexdigest() + "\n" + mua_full`
判定：**mua_full = 原始 `x-mini-mua` 头值（base64url(JSON) + "." + base64url(416B)）**；`sig[32:64] == sha256(P1)[32:64]`。

| 变体 | full64 命中 | tail[32:64] 命中 |
|---|---|---|
| mua_full=raw | 0/203 | **203/203** |
| mua_full=b64 | 0/203 | **0/203** |
| mua_full=json | 0/203 | **0/203** |
| mua_full=json+dot+sig | 0/203 | **0/203** |

⇒ **命中 203/203（100%）**；`sig[:32]` 不来自 sha256(P1)（完整 64hex 不等），是另一段 16 字节标签（见 §4）。

## 3. nsig 结论（A）

公式：`ek = HMAC-SHA256(ROOT_KEY, "EPOC"+LE_u32(day))`（day=`mua.m//86400000`）；`nk = HMAC(ek,"NONC"+nonce_ascii)`；
`P2 = P1 + "\n" + mua.m + "\n" + nonce_hex + "\nS2"`；`nsig[32:64] == HMAC(nk,P2)[16:32]`。

- **nonce 以 ASCII hex 字符串参与 HMAC**（不是 bytes.fromhex）；ROOT_KEY 按 **hex 字节**使用。
- 有效样本命中 **203/203（100%）**。

| nonce 形式 | root key 形式 | tail[32:64] 命中 |
|---|---|---|
| ascii | hex | 203/203 |
| ascii | ascii | 0/203 |
| hex | hex | 0/203 |
| hex | ascii | 0/203 |

## 4. sig/nsig 前 32 hex 的来源（未闭合，独立尝试记录）

两条头值都是「前 16 字节 + 后 16 字节」双标签结构（64 hex = 2×16B）；后 16 字节已分别命中：
- `sig[32:64]` = `sha256(P1)` 的**第 16..32 字节**（hex 后 32 字符）；
- `nsig[32:64]` = `HMAC-SHA256(nk,P2)` 的**第 16..32 字节**。

前 16 字节在以下**全部候选族**上均 0 命中（每个候选都对 203 条样本逐条比对 5 种切片：0/16/32 起 × 16/32 长）：

1. 无 key 家族：`sha256(P1)`、`sha256(P2)`、`sha256(body)`、`sha256(mua_raw)`、`sha256(path)`、`sha256(query)`、`md5(P1)`、`md5(P2)`、`md5(mua_raw)`、`md5(mua_json)`、`md5(path)`、`md5(query)`、`md5(body)`；
2. 派生 key 家族：`HMAC(ek|nk|tk, P1|P2)`（ek/nk/tk 按 §3 公式派生）、`HMAC(*, md5)`；
3. mua 材料作 key：`mua.k`(32B)、`mua.s`(16B)、`mua.o`/`mua.u`(ASCII)、`x-mini-gid`、`x-mini-s1`(b64 解码 63B) × (`P1`/`P2`/`mua_raw`/`nonce`) 的 `HMAC`/`sha256(concat)`/`md5(concat)`；
4. 前缀/域分离：`S1/S2/SIG/NSIG/MINI/XMINI/mini` 为前缀/后缀 × `HMAC(ek|nk|tk)`/`sha256` × (`P1`/`P2`/`nonce`/`bodyhash`/`mua`)；
5. 交叉结构：`sha256(P1)[0:16]`+`sha256(P1)[16:32]` 之外，试过 `sig` 与 `nsig` 的前后半段互换/拼接来源，均不匹配。

⇒ 前 16 字节大概率由**另一套密钥**（S1/会话密钥/设备私钥派生，或服务端下发材料）生成，**静态侧未闭合**；不影响本第二方验证的核心结论（sig/nsig 后半段公式 203/203 复现）。证据脚本：`scripts/static_entry/_slice_probe.py`、`_slice_probe2.py`、`_slice_probe3.py`。

## 5. 失配与不可验清单

- 有效样本 **203/203 全部命中**（sig 后半段 + nsig 后半段）。
- 不可验 **4** 条：`url` 长度恰为 **1200**（动态侧落盘截断上限），签名原文无法重建 → 非公式失配。样本：
  - `GET https://rec.rnote.com/api/sns/v6/homefeed?client_volume=0&geo=&known_signal=…`（×2）
  - `GET https://edith.rnote.com/api/push/get_server_racing_result?flags=…`（×2）
  证据：这些记录的 `req.url` 与 `sign.url` 完全相等且都恰为 1200 字符 → 截断发生在动态侧，非签名侧。

## 5.1 验证强度与边界

- 强：同一公式在**两次独立抓包**（main 105 条 / regbase 102 条）上一致；`sig` 与 `nsig` 共用同一 P1（互证）；`mua_full` 变体区分度明确（其他 3 种变体 0 命中，排除"凑巧"）。
- 弱：`ROOT_KEY` 采用 lead 提供的先验值（未独立提取）；仅验后半段公式，前半段未闭合；`d/vd` 等 body 加密不在本验证范围。
- 结论：**sig/nsig 后半段生成算法可视为已确认（A 级），可用于离线对拍**；若 static-sig 还原了前半段，请用同一 203 条基线做交叉验证。

## 6. 与 static-sig 结论的一致性

- 一致：`sig` 后半段 = sha256(P1)[32:64]；`nsig` 后半段 = HMAC(nk,P2)[16:32]；`mua` 为签名主材料（含 nonce/m/k）。
- 独立新增：`mua_full` 必须用**原始 header 值**（含 "." 分隔的两段 b64），用解码 JSON 或单独 b64 段均 0 命中；nonce 以 ASCII 参与 HMAC。
- 待对齐：`sig[:32]`/`nsig[:32]` 的生成（static-sig 若已还原请对照本文件的 0 命中候选集）。

## 7. 工件

- 脚本：`scripts/static_entry/verify_sig_nsig_954.py`
- 原始命中矩阵/失配样本：`headers/verify_sig_nsig.txt`
- 抓包明文基线：`headers/cap954_main_sign.txt`（105 条）、`headers/cap954_regbase_sign.txt`（102 条）
