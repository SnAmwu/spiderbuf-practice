# 签名交付报告（task-12 · 纯静态）：K/KMS 链路 + B1 头写入点

- 日期：2026-10-21（Asia/Shanghai）· 纯静态（main Mach-O `projects/soda_music/ipa/SchubertAppStore`，sha256 2479fc36…，VA=fileoff+0x100000000）
- 任务：①K（req_sign_ree HMAC key）下发/KMS 链路；②x-argus/x-medusa/x-helios 运行期写入点（B1）
- 复现脚本：`scripts/vm_sign_core.py`（`--part hw` / `--part kms` / 全量）
- 数据与反汇编：
  - `devirt/sign_core/kms/K_CHAIN.md`（K 链细节）、`kms/key_manager_xrefs.json`、`kms/crypto_callers.json`、`kms/hmac_signer_refs.json`
  - `devirt/sign_core/header_write/HEADER_WRITE_FINDINGS.md`、`header_write/xor_decoded.json`（509 条 XOR 解码明文）、`b1_disasm.txt`、`xrefs.json`

## 0. 结论速览（可纯算 / 需下发 / 未知）

| 对象 | 结论 | 强度 |
|---|---|---|
| **K（req_sign_ree HMAC key）** | **不是服务端 32B 明文，也不是纯 KMS 解封；K = HKDF-SHA256(ECDH(设备 REE P-256 私钥, 服务端 cert/key_share), salt/info)**。签名前由 `[BDTicketGuard reeKeyManager]` → `[BDTGREEKeyManager ecdhKey]` 即时派生（调用点 0x109ef9b04） | 高（指令级：0x109ef9b20–0x109ef9b3c） |
| 纯算可行性 | **条件可纯算**：拿到 ①服务端 key_share/cert（网络响应）②设备 REE 私钥（Keychain，可动态导出）③HKDF salt/info（静态 0x109ee4554 内可提）→ 本机可离线算出 K 并复算 req_sign_ree（公式已由 task-9 3/3 验证） | 中高 |
| **x-argus / x-medusa / x-helios 值生成** | 位于 **MSSDK 签名域 0x10cd9xxxx–0x10cddxxxx**；16B 常量 `1ce199a4cfc3f510bd15059ea6dff2ad` 的两个使用函数 **0x10cd93a08**、**0x10cdba4e4** 为值拼装/加密候选；头名仍无任何静态明文（本任务新增 509 条 XOR 解码明文也无） | 中（候选 VA 确定，算法/输入域未闭合） |
| 请求头最终写入点 | B1 **0x10cdb9218 = MSSDK report/filter block invoke**（非最终头写入 helper）；头写入更可能在 TTNet headerBlock/filter（0x109675308/0x1096782ec/0x1096736f4）或 MSSDK `getFeatureHash` dict 合并（0x10cd734d8） | 中高（B1 性质确定） |
| 头名是否服务端下发 | **否**（延续 task-5）：tt_net_config.config/ml 文件/明文/混淆串/XOR 串均无 → 客户端派生 | 中高 |

## 1. K/KMS 链路（详见 `devirt/sign_core/kms/K_CHAIN.md`）

### 1.1 签名器身份（修正）
- `+[BDTGKeyPair hmacForString:symmetricKey:enableTrack:]` **IMP 0x109ee545c**，types `@36@0:8@16@24B32`；
  x2=content(NSString)，**x3=K(NSData)**，x4=enableTrack；内部 `_CCHmac`（alg=SHA256）调用点 **0x109ee5594**；方法表实证在 `__objc_const` 0x1145664a0 区（name 0x1145664f8 / types 0x114566500 / imp 0x114566508）。
- K_SOURCE 记的 0x109ee5478 为 prologue 后地址；真实函数起点 0x109ee545c。

### 1.2 K 的唯一静态产生点
`-[BDTGTicketManager reeRequestSignForPath:request:content:privateKey:enableTrack:hmacError:]` **IMP 0x109ef991c** 内：
```
0x109ef9ae0  classref 0x114b13a48 = BDTicketGuard
0x109ef9aec  selref 0x114a312d0 = "reeKeyManager"   -> +[BDTicketGuard reeKeyManager]
0x109ef9b00  selref 0x11497dca8 = "ecdhKey"         -> [reeKeyManager ecdhKey] = K(NSData)
0x109ef9b20  classref 0x114b3ae70 = BDTGKeyPair
0x109ef9b28  selref 0x1149b25c8 = "hmacForString:symmetricKey:enableTrack:"
0x109ef9b34  x3 = K
0x109ef9b3c  objc_msgSend -> CCHmac-SHA256(K, content)
```

### 1.3 ecdhKey = ECDH + HKDF（KDF 原语实证）
- `-ecdhKey`（BDTGREEKeyManager，class_va 0x115180840；super BDTGPrivateKeyManager 0x1151807a0）：
  getter 函数 0x109ee7298；计算 0x109ee8d70 / 0x109ee925c / 0x109ee9fd4（TEE 版）。
- 计算路径调用 `+[BDTGKeyPair ecdhKeyWithServerCert:clientPrivateKey:error:]` **IMP 0x109ee4554**
  （`_SecKeyCopyKeyExchangeResult` 0x109ee47e0 = ECDH）；
  其内部调用 `+[BDTGHKDFKit deriveKey:info:salt:outputSize:]` **IMP 0x109ed669c**（调用点 **0x109ee480c**）：
  - `+[BDTGHKDFKit extract:salt:]` 0x109ed6764（`_CCHmac` 0x109ed6834）→ PRK
  - `+[BDTGHKDFKit expand:info:outputSize:offset:]` 0x109ed6890（`_CCHmacInit/Update/Final` 0x109ed69a8/0x109ed69dc/0x109ed6a34）→ 32B ecdhKey
- 客户端 REE 私钥（动态已证 P-256 软件 key，Keychain tag `com.bytedance.ticket.guard`）：
  `-[BDTGKeyPair cachedPrivateKeyInKeyChainWithType:error:]` 0x109ee13f8（SecItem 0x109ee1618）、
  `-createReePrivateKeyWithError:` 0x109ee1c2c（SecKeyCreateWithData 0x109ee21e8 / CreateRandomKey 0x109ee2d54）、
  `-privateKeyWithType:error:` 0x109ee1a2c；Keychain tag 串 @0x10f083e2c/e54、kBDTGCachedReePrivateKey @0x10f083e13。
- 服务端 ECDH 材料（网络下发）：`net/tt_net/encrypt/tt_encrypt_key_manager.cc` 实现 **0x10d3bba48**
  （0x10d3bba48..0x10d3bc508）解析 `version/ticket_exp/ticket/random/cert/pubkey/curve=secp256r1/cipher_suite/key_share/ticket_long/ticket_long_exp`，
  使用 `_EVP_PKEY_get1_EC_KEY`/`_EVP_PKEY_free`/`_EVP_sha256`/`_SHA256`；ticket 解密走 TTNet `netlog/tt_encrypt_util`
  decrypt **0x10d36fa74**（ctx+8/+0x10 key/IV）/encrypt 0x10d36fe3c，与 `tt_net_config.config` 的 client_key(64B)/kms_version=1 衔接
  （client_key_manager：InitClientKeyAndSessionInfo **0x10d331620**、config 0x10d332154；另 0x10d33094c 含 EVP_DigestSign/RSA-PSS）。

### 1.4 抓包侧字段
- **f0121 GET `/service/settings/v3/`**（parse_20261021_203713/flows_full.json）响应含：
  `bd_ticket_guard_config{enable_key_attestation:true, key_attestation_initial_delay:30, key_attestation_retry_delay:30, key_attestation_max_attempts:3, key_attestation_enable_invalidate:false, ticket_guard_config_version:"20261014.1"}`、
  `ticket_guard_config{... enable_token_guard:true ...}`、badger_config。
- 该响应只有开关/时序，**无 key_share/cert/ticket**；K 材料来自 TicketGuard ticket 获取/使用 API（代码：`-handleGetTicketResponse:request:` 0x109ef60bc、serverDataMap 0x109ef44e0、serverDataKeyForRequestPath:tag: 0x109efa334）。

## 2. B1 头写入点（详见 `devirt/sign_core/header_write/HEADER_WRITE_FINDINGS.md`）

- **B1 = 0x10cdb9218**：MSSDK block invoke（block 表 `__DATA_CONST,__const` 0x1122c9dd0：invoke=0x10cdb9218，desc=0x1122c9da0），3976B；
  无 BL 调用者/无 8B/32-bit 相对引用 → 运行期注册回调（每请求，dynamic 观测）。
- B1 开头 5 个 dispatch_once XOR 解码（新发现的第 4 族编码，助手 **0x10cc5eb1c**：`dst[i]=src[i]^key[i]` 直到 key 为 0）：
  `%s_%llu`、`report_async`、`report_sync`、`&cdi=%0.2f&sh=%s`、`;` → **MSSDK 网络上报参数拼装**（report filter），非最终 HTTP 头写入。
- **XOR 助手全量**：1123 调用点 → 成功解码 509 条唯一明文（`xor_decoded.json`）。命中签名/风控串：
  `http_reqsign`/`prb_http_reqsign`、`secdeviceid`、`dcToken`、`METASEC`、`com.bytedance.shell.TTSECINFO`、
  `signv5_ctrl`/`d_signv5_ctrl`/`signpath_count.*`、`http_sign_gen_all/error`、`http_sign_init_all/error`、
  `http_sign_thread_check_all/error`、`http_sign_callstack_check_all/error`、`http_sign_ttnet_check_all/error`、
  `risk_app_key_cache`、`ms_settings_archive_switch_key`、`PBStringEncrypt`、`Sha1Checksum`、`X-Neptune`、
  `MetaSecSDK_ML/module/sdk_main/ios/MSConfig.m`（→ MSSDK=MetaSecSDK_ML）。
- **16B 常量 `1ce199a4cfc3f510bd15059ea6dff2ad` 的两个使用函数（x-argus/medusa/helios 值拼装/加密候选）**：
  - **0x10cd93a08**（0x10cd93a08..0x10cd943a4，2460B）：同函数 XOR 解 `enable_sign_verify`(src 0x1108c6720)、`release_test_mode_key`(0x1108c6970) 等 → 签名开关/配置校验候选。
  - **0x10cdba4e4**（0x10cdba4e4..0x10cdbabc0，1756B，5 参 x1–x4）：与 B1 相邻，直接使用该 16B 常量 → 报文体/密文构造候选。
  - 输入域候选：设备指纹/请求信息（MSSDK 内部容器 0x10ccef6c0 系）+ 16B 常量/服务端 key（risk_app_key_cache / mssdk_setting / ms_settings_archive_switch_key）；算法原语候选：定制 XOR/分组加密 + PBStringEncrypt/Sha1Checksum。
- 头名与最终写入：TTNet 明文名单 func 0x10d30c508；headerCallback/headerBlock/runRequestFiltersAndStart = 0x109675308/0x1096782ec/0x1096736f4；MSSDK 签名 dict 入口 `-[MSManagerML getFeatureHash:Body:]` 0x10cd734d8。x-medusa/x-helios 名称无明文（含本次 509 条 XOR 明文）→ 客户端派生，非服务端下发。

## 3. 交付给 dynamic 的 hook 清单（P0 → P2）

| 优先级 | 目标 | 观测 | 目的 |
|---|---|---|---|
| P0 | **0x109ee545c** `+[BDTGKeyPair hmacForString:symmetricKey:enableTrack:]` | x2 content、**x3=K bytes/len**、x4 | **直接拿 K（32B）**→ 纯算 req_sign_ree 立即闭环 |
| P0 | **0x109ef9b04**（[reeKeyManager ecdhKey] 调用点）/ 0x109ee7298 / 0x109ee8d70 | 返回 NSData hex、入参对象 | 交叉确认 K 产生/缓存 |
| P0 | **0x109cd734d8** `getFeatureHash:Body:` | x2 feature、x3 body、返回 dict 全量 | x-argus/x-medusa/x-helios 最终名/值 |
| P0 | **0x10cdba4e4**（16B 常量用户） | 5 参数 x1–x4、输出 buffer、是否出现 cdi/sh/sign 字段 | 值拼装/加密输入输出 |
| P1 | **0x109ee4554**（ECDH+HKDF） | x2 cert、x3 私钥、返回值；HKDF 调用前 salt/info/outputSize（0x109ee4750–0x109ee480c） | 静态 HKDF 参数对拍，离线复算 K |
| P1 | **0x109ee13f8 / 0x109ee1c2c**（Keychain 私钥） | SecItem query/service、返回 CFData hex | 拿 REE 私钥（离线派生 K 必需） |
| P1 | **0x109ef60bc / 0x109ef44e0 / 0x109efa334**（TicketGuard serverData） | 响应 JSON 中 cert/key_share/pubkey/curve/cipher_suite/ticket/ticket_exp | 拿服务端 ECDH 材料 |
| P1 | **0x10cd93a08**（签名开关/16B 常量） | 入参、返回、XOR 解密明文 | 判定签名启用/服务端配置关系 |
| P2 | 0x109675308 / 0x1096782ec / 0x1096736f4（TTNet header callback/filter） | headerBlock invoke、filter 前后 header 差量 | 头 dict→HTTP 合并点 |
| P2 | 0x10d3bba48（TTNet key manager ECDH）+ 0x10d36fa74（tt_encrypt_util decrypt） | 响应字段、client_key/IV、解密后 ticket | ticket 解密链 |
| P2 | 0x10cd7e690（MSSDK CFF 核心，启动 0 调用） | 点赞窗口是否触发 | 评估 MSSDK 深层参与 |

## 4. 未解 / 下一步静态
1. **HKDF salt/info 常量**：0x109ee4554 内 0x109ee4750–0x109ee480c 未细读（时间盒），预期静态常量 → 读到后可与动态对拍，K 离线派生条件齐备。
2. **16B 常量 0x1ce199a4… 的算法语义**（AES key/IV/配置摘要）与 0x10cdba4e4 的 5 参数输入域（需继续反汇编 0x10cdba4e4–0x10cdbabc0 + 两个 16B 常量函数）。
3. **x-argus/x-medusa/x-helios 名称生成点**：本任务 XOR 509 明文仍未命中；建议 dynamic 从 getFeatureHash 返回 dict 直接取最终名/值（task-4 已有 hook 方案），静态侧可继续按 `http_sign_*`/`signv5_ctrl` 调用点做子树反汇编。
4. **B1 与最终头写入的关系**：B1 已定性为 report invoke；头写入点需 dynamic 用 header 差量在 TTNet filter/headerBlock 侧确认（静态无明文名可闭合）。
