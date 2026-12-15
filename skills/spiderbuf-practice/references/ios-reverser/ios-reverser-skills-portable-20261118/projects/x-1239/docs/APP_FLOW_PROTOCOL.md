# X App 端注册协议 (12.40 实测) + attest 硬依赖定性

来源: 用户重装的 12.40 真机 (keychain 全新 → attest 链复活) + run14 中途流恢复 + huffman 手解 :path。
12.39 IPA 静态分析与 12.40 实测同族; 协议字段以本文实测为准。

## 1. 端点 (huffman 解码自 HEADERS 帧)
- **`POST https://jf.x.com/onboarding/actions?isPhone=1`** — App 注册流状态机 (JSON body)
- `POST https://jf.x.com/onboarding/actions/start_face_liveness` — 活体子动作
- GraphQL `api.twitter.com/graphql/ZACPtXKkMW3SQtOvDuHKAw/CreateFaceLivenessSession` → `{session_id}`
- 活体执行: AWS `cognito-identity.us-east-1` (IdentityPool `us-east-1:26f1ce13-…` 换临时凭证) + `streaming-rekognition.us-east-1` (流式人脸)

## 2. 请求体 (完整 JSON, 三步实测样本在 artifacts/appflow_stream{5,7,9}.json)
```json
{
  "signup_token": "",                     // 步间链式传递 (响应签发, 如 018925ec-…)
  "flowPath": "regular",
  "castle_token": "Y21glfl0…",            // App 侧 CastleSDK 原生格式 (与 web 的 WcmFKZlD|JAB5… 不同族)
  "prelude_dispatch_id": "01a19d4d-…",    // UUIDv7
  "phone": "+14155550100", "code_destination": "",   // 发码时=phone
  "current_step": "1",                    // 1→3…
  "require_liveness": "", "face_liveness_passed": "", "face_liveness_resume": "",
  "palm_liveness_passed/resume": "",      // 掌纹变体字段
  "first_name": "", "name": "", "last_name": "", "apps": "",
  "discoverable_by_phone": "", "discoverable_by_email": "",
  "redirect_variant": "", "first_search_query": "", "preludeDispatchId": ""
}
```
状态机观测: 步1(空token+phone) → 签发 signup_token → 步3(require_liveness=1, face_liveness_resume=begin_verification, code_destination) → …

## 3. 必需头 (实测)
`authorization: Bearer <app bearer>` + `x-guest-token` + `x-client-uuid` + **`x-attest-token`** (integrity JWT) + **`x-attest-signature`** (SE 断言) + 12.40 版本族头。

## 4. attest 门 (纯协议定性, 决定性证据链)
| 探针 | attest_token_status | attest_signature_status | 结论 |
|---|---|---|---|
| 无 attest 头 | `missing_token` | — | 「请使用官方 X 应用继续操作」 |
| + 收割 token (12.39 头) | `client_version_mismatch` | — | JWT claims 绑 versionNumber=**12.40** |
| + token + 版本对齐 | **`valid_token`** | `invalid_signature` | token 层通过; 签名层拦下 |

- **X-Attest-Token**: `VerifyAppleIntegrityAttestationV2` 签发 HS256 JWT (claims: os/accountId/versionNumber/osVersion/deviceModel/clientIdentifier(=x-client-uuid)/keyId/publicKey/expiresAt(1h)/afrs)。可收割、1h 有效、版本+uuid 绑定。
- **X-Attest-Signature**: `base64sig + "." + base64(CBOR{signature})` — App Attest **generateAssertion(本请求摘要)**，Secure Enclave 私钥签，**逐请求唯一、不可伪造、收割无用（配对即失效）**。
- ⇒ **App 路线纯协议的硬边界 = SE 断言**（每请求）。混合 oracle（设备代签）也受限于"签的是它自己的请求"。
- 同一事实解释全部历史现象: task.json 366 / 空白页(attest 过期不刷新) / 重装复活(keychain 清理→attest 重跑)。

## 5. 交付定位
- **纯协议 e2e 走 web 通道** (`jf.x.com/onboarding/web/actions`): 无 attest 要求, castle 可自产(castle_harness2.mjs), txid 待逆/暂收割, 已实证到 SMS 派发层 (Q3)。
- App 通道交付物 = 本文档协议图谱 + attest 硬依赖披露 (按 ios-protocol-signature 谱系标准)。


## 6. attest 刷新链 (run16 实测, 设备自动执行)
1. `POST graphql/Ls2gs4LlEXN8gh0CIjJQag/GenerateAppleAttestationNonceForExchange` (空 body, 带 x-attest-* 头) → `{nonce: <uuid>}`
2. `POST graphql/WTepklPNp5Sr0FY1ZUCZOw/ExchangeAppleAttestationForToken` body=`{attestation_environment:Production, key_id, signed_hash: CBOR{signature, authenticatorData}, client_data:{versionNumber:12.40,…}}` → 新 integrity JWT (1h)
   - signed_hash = App Attest assertion(SE) over hash(clientData + nonce); nonce 服务端一次性
   - 每 GraphQL 调用自身也带独立 x-attest-signature → **断言逐请求、全链生效**
3. 终判: fresh token + 无签名 → `valid_token` + `attest_signature_status: missing` → 仍拒。**签名必填 = App 通道纯算法硬边界** (SE 断言不可造、收割配对即失效、nonce 一次性堵死 token 铸造)。


## 7. txid 定性 (web 通道收尾项)
- 样本 3 枚: 70B / b94, 全熵、零位重合 → 内容加密或强随机+校验
- 随机 70B 同格式 → "different method" (与缺 txid 同判) → **服务端解包校验, 非存在性检查**
- 收割路径实测可用 (Q1/Q3 过风险层); 自产逆向 = x-web bundle 加密方案逆向, 独立工程, **非 e2e 阻塞项**
