# TicketGuard 注册流静态还原（task-20）

> 基线 main Mach-O（sha256 2479fc36…，VA=fileoff+0x100000000）。反汇编全集：`devirt/sign_core/registration/reg_disasm.txt`
> 关联：task-18（`devirt/sign_core/kms/CACHE_CONTAINER.md` / `SERVER_CERT_POLICY.md`）、task-16（`docs/K_DERIVE_20261021.md`）

## 0. 一句话结论

注册 = **一次普通 TTNet JSON 请求（get-ticket/get-client-cert/verify-pub-key 域）**：
请求**头**携带 `bd-ticket-guard-client-cert` / `-client-csr` / `-ree-public-key` / `-server-cert-sn`（+ TEE 分支的 tee 头），
请求 **body** 是 ticket 请求 JSON（`tee_private_key`/`tee_pub_key`/`tee_csr`/`ree_private_key` 等，按 keyType 分支）；
响应由 `-handleGetTicketResponse:request:` 解析：**响应头 `bd-ticket-guard-server-cert` / `bd-ticket-guard-client-cert`** 落库 BDTGCertManager，
响应 body 的 server data（`client_cert`/`tickets`/`ts_sign`/`hmac`…）进 serverDataMap；serverCertSN 来自 server cert。
拿到 serverCert + 本地 REE 私钥后即可本地算 `K=HKDF-SHA256(ECDH,nil,nil,32)`。**REE-only 分支存在专用 API**（`+addHeadersToGetTicketRequestReeOnly:timeout:` 0x109efb074 / `+addHeadersToUseTicketRequestReeOnly:...` 0x109efb090），注册可走软件 REE，不依赖 TEE attest；attest 为独立可选链（BDTGKeyAttestationManager），服务端是否强制静态不可证。

## 1. 请求构造（`+[BDTGTicketManager addHeadersToGetTicketRequest:ticketName:timeout:reeOnly:]` IMP 0x109ef5368）

调用链：`+addHeadersToGetTicketRequest:` **0x109efa96c**(4B) → `+addHeadersToGetTicketRequest:ticketName:` **0x109efa970**(20B) → `+…:ticketName:timeout:reeOnly:` **0x109ef5368**（0x109ef5368..0x109ef5c7c，3304B）。
另有 REE-only 门面：`+addHeadersToGetTicketRequestReeOnly:timeout:` **0x109efb074**。

### 1.1 请求头（`setValue:forHTTPHeaderField:`，常量来自 __DATA_CONST 指针槽→CFString）

| 常量槽 | CFString 头名 | 值来源（指令证据） |
|---|---|---|
| **0x1120be4b8** | `bd-ticket-guard-client-cert` | BDTGCertManager `-clientCert`（TEE 分支 0x109ef56ac/56d4；REE 分支 0x109ef…）；值 base64 |
| **0x1120be4b0** | `bd-ticket-guard-client-csr` | CSR 字符串（`csrWithPrivateKey:keyType:` 0x109ee33a4 → `buidCSRStringWithSignedCSR:` → base64；0x109ef5704 分支） |
| **0x1120be4c0** | `bd-ticket-guard-ree-public-key` | `-publicKeyBase64`（REE manager；0x109ef57f0 分支） |
| **0x1120be4a8** | `bd-ticket-guard-server-cert-sn` | `[BDTGCertManager serverCertSN]`，nil 时用 cfstr `"0"`（0x1123f3c78）；0x109ef59b4 |
| （错误域）0x1120be430 | `com.bytedance.ticket.guard.error` | 错误对象 domain |
| （响应侧）0x1120be4a0 | `bd-ticket-guard-server-cert` | 响应头解析（task-18） |
| （数据键）0x1120be4d8/4d0/4e0 | `req_sign_ree` / `req_sign` / `timestamp` | 签名/时间字段名 |
| 其他（TEE 分支） | `teePubKeyRequestHeader`（`-[BDTGTicketManager config] -enableTeePubKeyOptimize:`，0x109ef54b4）| TEE 公钥优化头（具体头名由 config 提供） |

### 1.2 请求 body（JSON dict，`setValue:forKey:` 填充）

- **TEE 分支**：`tee_private_key`（0x109ef5498）、`tee_pub_key`（0x109ef5508）、`tee_csr`（0x109ef5670；CSR 由 `csrWithPrivateKey:keyType:` 0x109ee33a4 生成后 `base64EncodedFromString:`）。
- **REE 分支**（`-enableRee` 0x109ef5748 非零进入）：`-reeKeyManager` → `-privateKeyWithTimeout:error:` **0x109ee601c**；成功 → `-publicKeyBase64`（值写头 `bd-ticket-guard-ree-public-key`），失败 → body `ree_private_key` = 错误描述（cfstr `private key empty` 0x112842498）；随后 `bd-ticket-guard-client-csr` 等头由 REE CSR 填。
- 主体 JSON 序列化：`-btd_jsonStringEncoded`（0x109ef5898）用于日志/请求体；最终请求经 `BDTGNetworkPath`+TTNet 发出。
- 日志模板（成功/失败）：`start get ticket request with version:%@, server_data_key:%@, client_cert:%@, csr:%@, ree_public_key:%@`（cfstr 0x10f088165）；`Fail to add get ticket headers, %@`（0x1128424d8）。
- `-handleGetTicketRequest:` **0x109ef4b5c**：作为 TTNet **请求 filter**（`respondsToSelector:addValue:forHTTPHeaderField:`）为既有请求追加上述头；`-serverDataKeyForRequest:`（sel 0x109ef4bbc）取 server_data_key，`attachObject:toObject:withKey:kBDTGTicketGuardServerDataKey` 关联请求与服务端数据。

### 1.3 CSR 细节（`+[BDTGKeyPair csrWithPrivateKey:keyType:]` 0x109ee33a4）
- `0x109ee33a4..0x109ee3460`：取私钥 → `createCSRWithPublicKeyBits:privateKey:keyType:` **0x109ee3460**（1388B）→ `buildCSRInfoWithPublicKeyBits:` **0x109ee39cc**（380B）→ `buildPublicKeyInfo:` **0x109ee3b48**（344B）→ 签名（`SecKeyCreateSignature`；`_kSecKeyAlgorithmECDSASignatureMessageX962SHA256` 导入存在）→ `buidCSRStringWithSignedCSR:` **0x109ee3ca0**（DER→base64 字符串）。
- 曲线：P-256（ECDSA-secp256r1）；CSR 结构为 **PKCS#10 风格 DER**（buildPublicKeyInfo + buildCSRInfo 拼装，subject 含设备/公钥信息）；keyType 区分 REE/TEE（REE 为软件 SecKey）。
- 相关入口：`+[BDTGKeyPair publicKeyBase64WithPrivateKey:error:]` 0x109ee197c；`-publicKeyBitsWithPrivateKey:error:` 0x109ee319c；`-csrWithPrivateKey:keyType:` 0x109ee33a4。

## 2. 注册发送 / 响应处理链

| 环节 | VA | 关键内容 |
|---|---|---|
| 发送封装 | `-requestForJSONWithURL:params:callback:` **0x109efb5fc** → `...params:headerField:callback:` **0x109efb610** → `...method:params:extraGetParams:needCommonParams:follow302Redirect:headerField:callback:` **0x109efb688** | BDTGTicketManager 自有网络封装；最终走 App TTNet（`TTNetworkManager` Chromium 栈）→ **自动带公共参数/会话头/风控签名头**（见 §3） |
| 请求 filter | `-handleGetTicketRequest:` **0x109ef4b5c** | 对 get-ticket 请求追加 §1 头 + attach server data；非 get-ticket 请求返回 `request is not a get ticket request`（0x10f088…） |
| 响应 filter | `-handleGetTicketResponse:request:` **0x109ef60bc** | ①`saveCertInResponseIfNeeded:` **0x109ef5dfc**：响应头 `bd-ticket-guard-client-cert`(槽0x1120be4b8)/`bd-ticket-guard-server-cert`(槽0x1120be4a0) → `serverCertSN=serverCertSequenceNumberFromCert:` 0x109ee5988 → `BDTGCertManager updateClientCert:serverCert:serverCertSN:` **0x109ed35ac**；②client cert 亦可来自 body server_data `client_cert`（`stringValueForKey:inDictionary:` 0x10f088425）→ base64 → `updateClientCert:`；③server data → `addServerData:forKey:` 0x109ef4550（键 `server_data_<path>_<tag>`/`response_server_data_<path>_<tag>`，`serverDataKeyForRequestPath:tag:` 0x109efa334）；④日志 "Get client cert from response header/server data" / "Get cert from response header, client cert: %@, server cert: %@" |
| 数据落盘 | `-p_loadCachedServerData` **0x109ef4704** | serverDataMap 容器（见 CACHE_CONTAINER.md）；tickets/ts_sign 等字段用于后续 use-ticket |
| 错误码 | error domain `com.bytedance.ticket.guard.error`（槽 0x1120be430）；字串 **"1102"/"1103"**（0x10f088837/83c）、"ticket not match"（0x10f088841）、"request object is invalid"（0x10f0880fa） | 响应/请求校验错误；具体码语义需 dynamic 对响应 |
| 重试/attest 条件 | `+[BDTicketGuard attestRetryByResponseInvalidate]` 0x109f02c88；`+attestRetryByPubKeyCompensation:` 0x109f02c8c；`+attestRefreshByServerStorageEmpty` 0x109f02d24；`+loginSuccessAttest` 0x109f02cdc；`BDTGKeyAttestationManager -checkIfNeededAttestation:forceAttest:reuseExistingKey:oldResult:newResult:` 0x109edae14、`-preventRepeatAttesting` 0x109edb9d4、`BDTGKeyAttestTracker` 的 retryScene/attempt counts（0x109ed707c…） | 重试/attest 由 settings `bd_ticket_guard_config{enable_key_attestation, key_attestation_initial_delay:30, retry_delay:30, max_attempts:3, version 20261014.1}`（f0121 抓包）驱动；**REE 链不调 attest**，TEE/attest 另有独立链 |

## 3. 注册前置依赖（会话材料 / 风控签名头）

- **会话/设备材料**：注册请求作为普通 TTNet API 请求发出（BDTGTicketManager requestForJSON → TTNetworkManager），自动附带 App 公共参数（`x-common-params-v2` 内 device_id=3147246402805212/install_id/iid/cdid/aid=8478/channel=appstore 等）、`x-tt-token`/`x-tt-token-supplement`（登录态）、`sessionid`/`x-ss-cookie`、`tt-request-time`、`x-ss-stub`(MD5 body) 等 —— 与普通 luna 请求同栈（抓包所有请求均带这些头）。
- **风控签名头**：`x-argus/x-gorgon/x-medusa/x-helios/x-ladon/x-khronos` 由 TTNet+MSSDK 管道注入（同一 pipeline，B1 filter 每请求触发；静态无注册请求专属分支）。因此注册请求**同时依赖会话 + 风控签名链**；纯协议侧若缺少/伪造这些头，服务端可能直接拒绝（需 dynamic 实测最小集合）。
- **REE-only 可行性**：客户端提供 `+addHeadersToGetTicketRequestReeOnly:timeout:` 0x109efb074 与 `+addHeadersToUseTicketRequestReeOnly:ticket:tsSign:timeout:` 0x109efb090 → 软件 REE 路径是一等公民；attestation 仅 TEE/attest 链（`enable_key_attestation` 开关）。**服务端是否强制 attest 静态不可证**。
- **关键时序**：新设备首次：无 serverCert → 发 get-ticket/get-client-cert（带 hash 化 CSR/REE 公钥/client_cert）→ 响应头下发 server cert → 本地 ECDH+HKDF 得 K → REE storage 缓存。

## 4. pure_client 注册伪代码（供 soda-dynamic/协议侧实现）

```
# 0) 前置（已有会话/公共参数/风控签名头生成器，与普通 luna API 相同）
ctx = {device_id, install_id, iid, cdid, aid=8478, channel=appstore, x-tt-token, sessionid, ...}

# 1) 生成软件 REE P-256 私钥（软件，非 Keychain 必需；Keychain tag com.bytedance.ticket.guard 可选）
priv = EC_generate(P-256)                      # BDTGKeyPair createReePrivateKeyWithError: 0x109ee1c2c
priv_data = SecKeyCopyExternalRepresentation(priv)
pub_b64   = base64(publicKeyBits(priv))        # 0x109ee197c
csr_str   = base64(DER(PKCS#10{ pubkey, subject, ECDSA-SHA256 }))  # 0x109ee33a4/3460/39cc/3b48/3ca0

# 2) 发起注册/get-ticket 请求（TTNet JSON，method 由 service 决定；端点见 const 表）
headers = {
  "bd-ticket-guard-client-cert": client_cert or "",          # 首次可空/上次 cert
  "bd-ticket-guard-client-csr":  csr_str,
  "bd-ticket-guard-ree-public-key": pub_b64,
  "bd-ticket-guard-server-cert-sn": server_cert_sn or "0",
}
body = { "tee_private_key"/"tee_pub_key"/"tee_csr":  TEE 分支,
         "ree_private_key": ...,  # REE 分支失败占位；成功路径主要走 header
         "version": ..., "server_data_key": ... }
POST https://<domain>/passport/ticket_guard/get_client_cert/  (或 verify_pub_key/ + get-ticket 流程)
  headers += ctx.common_headers + ctx.risk_sign_headers      # x-tt-token/x-argus/... 由现有生成器提供

# 3) 解析响应（-handleGetTicketResponse:request: 0x109ef60bc）
server_cert_pem = resp.headers["bd-ticket-guard-server-cert"]     # ★ K 对端公钥来源
client_cert     = resp.headers["bd-ticket-guard-client-cert"] or body.server_data.client_cert
server_cert_sn  = serverCertSequenceNumberFromCert(server_cert)  # 0x109ee5988
server_data_map[server_data_<path>_<tag>] = body.server_data      # addServerData:forKey: 0x109ef4550
  # 典型 server_data 字段: tickets, ticket_name, ts_sign(_ree/_tee), hmac, client_cert, ree_public_key, ...
  # error codes: "1102"/"1103"/"ticket not match"/request invalid

# 4) 计算并缓存 K（新设备首次）
Z = ECDH(priv, publicKeyOfCert(server_cert))                     # 0x109ee4554（kSecKeyAlgorithmECDHKeyExchangeStandard）
K = HKDF-SHA256(Z, salt=nil, info=nil, L=32)                     # 0x109ed669c（=ecdhKey）
cache = {ecdhKey: K, serverCertSN: server_cert_sn, privateKeyData: priv_data,
         publicKey: pub_b64, reeTsSignPubKey: ..., privateKeyCreateLog: ...}
saveREEKeyStorage(cache)                                         # 0x10acd7d54 / next launch -> 0x109ee72d0 命中

# 5) 后续签名
req_sign_ree = base64(HMAC-SHA256(K, "ticket=<x-tt-token>&path=<no-query>&timestamp=<unix>"))  # 0x109ee545c
```

## 5. 必须动态取证的字段/行为清单

| 类别 | 必须获取 | 取证点（probe7/8） |
|---|---|---|
| 注册请求 | 实际 method/URL path/query、完整 header 列表（含 bd-ticket-guard-* 与 x-tt-token/x-argus 等）、body 原文 | hook `-requestForJSONWithURL:...` 0x109efb688 或 TTNet `initWithRequest`/filter；抓包该请求 |
| 响应 | 完整响应头（server cert/client cert/sn）、body server_data（tickets/ts_sign/hmac/client_cert…）、错误码 | hook `-handleGetTicketResponse:request:` 0x109ef60bc + `-saveCertInResponseIfNeeded:` 0x109ef5dfc + `-addServerData:forKey:` 0x109ef4550 |
| 证书 | server_cert PEM/DER、server_cert_sn、client_cert | 0x109ed35ac `updateClientCert:serverCert:serverCertSN:` |
| 会话/风控 | 注册请求实际携带的 x-tt-token/sessionid/device_id/install_id 与 x-argus/x-medusa/x-helios 值（判断最小必需集合） | TTNet 请求头差量 + filter；也可复算对比 |
| REE 材料 | REE 私钥 bits（可导出 P-256）、公钥 b64、CSR DER/base64 | 0x109ee13f8 / 0x109ee1c2c / 0x109ee33a4 |
| attest 判定 | 新设备 REE-only 注册是否被服务端要求 attestation（响应错误/重试/强制路径） | BDTGKeyAttestationManager 0x109edae14/0x109edb9d4；响应 error |
| 缓存格式 | REE key storage 序列化（ecdhKey/serverCertSN/privateKeyData/publicKey）与 server_data JSON 容器 | 0x109ee92d0→0x10acd7d54 / 0x109ef4704 |

## 6. 未解
1. 注册请求**具体端点编排**（get_client_cert vs verify_pub_key vs get_ticket 的调用顺序与 method/query）——静态见三路径与封装 API，但未展开 0x109efb688 内部（TTNet 调用与 URL 拼接在更深层）。
2. 错误码 1102/1103 的语义与重试策略细节（attest/网络错误补偿分支的触发条件需动态）。
3. **服务端是否强制 attestation / 最大尝试/冷却**：客户端逻辑已列（settings 配置 + BDTGKeyAttestationManager），服务端策略不可静态证。
4. 注册请求中风控签名头是否为服务端硬性要求（若缺少是否被拒）——需 dynamic 在受控会话下实测。
