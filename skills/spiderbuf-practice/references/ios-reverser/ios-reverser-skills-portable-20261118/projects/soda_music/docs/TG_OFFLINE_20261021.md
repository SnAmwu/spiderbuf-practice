# TicketGuard 离线攻坚：签到内容/验签算法已闭环，供给链=Apple App Attest（2026-10-21）

> 本文是 B2 的离线突破记录。输入：真机抓包（3 次点赞）+ verify_pub_key 供给链请求 + 运行期动态观测。
> 结论：**req_sign 的签名内容与算法已 100% 还原并能本地复现（3/3 抓包验签通过）；纯算客户端可生成合法签名与公钥头。
> 剩余门是「服务端是否只接受经 verify_pub_key/App Attest 注册的公钥」和 req_sign_ree 算法。**

## 1. 已闭环（离线，可复现）

### 1.1 签名内容（精确格式，3/3 抓包验签通过）

```
signed_content = "ticket=<x-tt-token>&path=<path_without_query>&timestamp=<unix_seconds>"
# 例（点赞 f0078，长度 478B；运行期 SecKeyCreateSignature 观测 data=461/479B 吻合）
ticket=003f9d81f85f62e51e2ed57a89a2d742520407d8c49ac07c670404dee9965b4e90bfa5d4259eca6e…
&path=/luna/me/collection/media&timestamp=1792586094
```

- `ticket` = 请求头 `x-tt-token`（运行期 `reqSignContentWithPath:ticket:timestamp:` 的 ticket 参数内存含同一前缀）
- `timestamp` = `bd-ticket-guard-client-data.timestamp` = `getVerifiedTimestamp:signReport:` 返回的 unix 秒
- `path` = 请求 path（不含 query）

### 1.2 签名算法与公钥头（3/3 验签通过）

| 项 | 值 |
| --- | --- |
| 算法 | **ECDSA P-256 (secp256r1) + SHA-256**，ASN.1 DER 签名（70–72B） |
| 签名头 | `bd-ticket-guard-client-data.req_sign`（base64 DER） |
| 验签公钥头 | `bd-ticket-guard-client-cert` = `base64("pub." + base64(65B 未压缩 P-256 公钥))`（124 字符，不是 X.509 证书） |
| 复现 | `pure_client/ticketguard.py`：`build_content()` / `sign_content()` / `client_cert_header()`；`verify_captured()` 3/3 PASS；`selftest()` PASS（71B DER、头格式往返） |
| 证据 | `artifacts/pure_client/ticketguard_verify2.json`、`scripts/tg_verify_sign2.py` |

### 1.3 其它已明

- `req_content: "ticket,path,timestamp"` 只是字段顺序说明，不是被签数据本身。
- `ts_sign`/`ts_sign_ree`/`static-sign`/`static-ts-sign` = 服务端下发或缓存值（TTL 86400，运行期验证），**可复用，不必本地生成**；`ts_sign` 前缀见抓包 `ts.1.4d247225…`。
- `SecKeyCreateSignature` 低频（1–3 次/窗口，ticket/证书周期），非每请求；每请求只注入缓存头。
- `req_sign_ree`（32B）候选 HMAC-SHA256 225 组（key/内容变体）全部不匹配 → 算法/密钥未知（见 §3）。

### 1.4 ★req_sign_ree 已闭环（2026-10-21 22:13 运行期突破）

```
req_sign_ree = base64( HMAC-SHA256(K, content) )
K = 5ff8076116373bc88372273c686915b7ef882a686aa688a4f96a214d88e8577d   # 32B 运行期常量（CCHmacOneShot alg=2/SHA256）
content = "ticket=<x-tt-token>&path=<path_without_query>&timestamp=<unix 秒>"
```

- 运行期 CCHmacOneShot 自校验 16/17 对 PASS（1 对为嵌套重入配对歧义）；**抓包 3/3 点赞本地复算全 PASS**。
- 已实现：`pure_client/ticketguard.py::req_sign_ree()` / `verify_captured()`（req_sign + req_sign_ree 3/3 PASS）。
- 运行期同窗口还直接验证了 `req_sign`（ECDSA P-256 DER）被签数据 461/477/479B 与 HMAC content 同一字符串，path 无 query，每请求独立签名。
- 剩余：K 的来源（task-10 静态溯源：二进制原始/V1_ror 均 0 命中，待查 V3_lcg/.mss KDF/调用者 0x109ee5598）；若 K 为 App 静态常量或确定性派生 → req_sign_ree 可纯算。

## 2. 供给链：首次公钥注册需要 Apple App Attest（硬件）

抓包中 `/passport/ticket_guard/verify_pub_key/`（POST，200，response `{"data":{"error_code":0},"message":"success"}`）：

- body（urlencoded）两个字段：
  - `bd-ticket-guard-attest-certs`（7260 b64）：CBOR `{fmt:"apple-appattest", attStmt:{x5c:[Apple Attestation CA 链], receipt:{...}}, authData:{...}}`
  - `bd-ticket-guard-attest-key`（44 b64）
- 即：客户端把 **Apple App Attest 证明 + 收据 + 证书链** 提交给服务端完成公钥注册/绑定。
- 证据：`artifacts/pure_client/ticketguard_provision.json`、`scripts/tg_provision_analyze.py`。

**影响**：App Attest 由 Secure Enclave + Apple 签名产生，纯软件无法伪造。
因此纯协议客户端有两条理论路径：
- **路径 A（推荐先验证）**：自生成 P-256 密钥 → 用 `pub.<b64(pub)>` 头 + 本地签名；**测试服务端是否在首次请求直接接受未注册公钥**（如果服务端仅做"签名自洽 + ticket 有效 + 时间窗"校验，则可绕过注册；若查注册库则被拒）。
- **路径 B**：复用真机已注册的 attested key —— 违反"不依赖真机/每次新设备"要求，不作为交付路径。
- **路径 C（REE）**：`req_sign_ree` 可能是软件/REE 通道；若服务端优先接受 REE 签名且其密钥可由 ticket 派生，则可能纯算，但算法未解。

## 3. 未解（下阶段动态目标）

| 编号 | 缺口 | 下一步最小动作（设备侧，安全 hook） |
| --- | --- | --- |
| C-TG-01 | `req_sign_ree`(32B) 算法/密钥 | hook `CCHmac`/`CC_SHA256`，在点赞/请求窗口抓 32B 输出与 key/data；或用 `SecItem`/CF 字典找 REE 密钥 |
| C-TG-02 | sec/ree 公钥与 TEE 公钥关系 | `SecItemCopyMatching` 结果 CFDictionary 读 `kSecAttrTokenID`（com.apple.setoken=SE / 空=软件）与标签；`SecKeyCreateSignature` 用 `CFDataGetBytePtr` dump 被签数据（应=478B 内容） |
| C-TG-03 | 服务端接受未注册公钥？ | 线上最小 A/B（1 次点赞请求）：用自生成密钥签名 + 自 pub 头 + 真实 ticket/ts_sign → 看 200/错误码；**需账号/会话与实验授权** |
| C-TG-04 | verify_pub_key 触发条件 | 观察 App 清缓存/重装后是否调用（本轮缓存命中，0 调用）；不主动清设备状态 |

## 4. 当前 B2 判定（更新）

- **签名数学/内容/头格式：已闭环（E1+E3+E4 交叉，3/3 抓包验签）**。
- **纯算可行性：密码学上成立；服务端策略上是未知门**（App Attest 注册 vs 首次即验签）。
- req_sign_ree 与 attestation 绑定是剩余两个未知；下一步动态 probe 按 §3 执行。

## 5. 复现

```powershell
# 抓包验签（3/3 PASS）
.\.venv\Scripts\python.exe projects\soda_music\pure_client\ticketguard.py
# 供给链（App Attest CBOR）解析
.\.venv\Scripts\python.exe projects\soda_music\scripts\tg_provision_analyze.py
```
