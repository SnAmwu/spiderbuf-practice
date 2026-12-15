# Vinted 26.42.0 设备注册谱系表（GENEALOGY）

> 样本锚点：IPA SHA256 `20e132535e1eb8234e0e3fb21d24f435589d00def63b6b611197ce95a90d0a45`（App Store 原件）；解密件 `24ca1043c14b9dea343a5ed1600f9a85985c05197af83afb51cebde1f6d7f8a2`（und3fined dump，verify_dump 189/189 过门）；bundle `lt.manodrabuziai.fr`；build 30260；FR 变体。
> 证据等级：**[S]**=符号/明文资源静态实证 | **[SD]**=解密件静态实证 | **[D]**=动态捕获实证 | **[?]**=候选/缺口。
> 权威细节：`artifacts/genealogy/GENEALOGY_BACKFILL.md`（解密件回填，47 证据文件）+ `artifacts/static/*`（加密期六维）+ `docs/STATIC_RECON.md`（综合）。

## 0. 解密件回填核心（全部 [SD]，锚点见 BACKFILL 报告）

### 0.1 端点族（188 条路由全表见 BACKFILL）

| 阶段 | 端点 | 说明 |
|---|---|---|
| 匿名 token | `POST {api.vinted.com}/oauth/api/token.issue` | VintedAPI 0x85310/func 0x74ed0；失败回退 legacy `oauth/token` |
| 登录/注册 | `idp/api/authenticate` | **无独立 /register——注册=authenticate 的 registration grant** |
| 会话自举 | `/api/v2/recommended_locale?accept_languages=` + `session_defaults` + `app_version` + `users/current` | 冷启动配置链 |
| attestation | `/api/attestation_challenge` + `/api/verify_attestation` | Pterodactyl 腿 |
| appHealth | `logs-ingress.svc.vinted.com/api/v3/sync(-public)` | |
| token 撤销 | `oauth/api/token.revoke`（iam/core/core_fallback 三变体） | |

### 0.2 头族

`X-Session-Id` | `X-ICloud-Identifier` | `Short-Bundle-Version` | `X-Upload-Form`(仅上传) | **`X-App-Verification-Key-Id` + `X-App-Verification-Token`（Pterodactyl attestation 头）** | `X-Incognia-Request-Token`（x-vinted/vinted- 前缀不存在）

### 0.3 关键值锚点

- UA 模板：`vinted-ios Vinted/<ver> (lt.vinted.vinted; build:<n>; iOS <os>) arm64`
- Keychain：access group `4Y2CNF6C99.com.vinted.keychain-group`；`DeviceTokenSessionUUID`/`DeviceTokenKeychainValue`/`deviceIdentifierKey`/`VintedSessionStorage`；device_token **permanent+session 双轨**；SharedTokenKeychain 存 token/refreshToken/token_expiration
- UserDefaults：`vinted.domain_failover.{app_version,last_known_good_index,open_until,active_primary_domain}` 等
- 路由枚举：HostTarget=`core|gateway`，Site=`central|edge`
- OAuth：grant_type+client_id（MOVZ 内联）；grant=password/refresh_token/assertion/**public_token**（匿名）；响应 `{accessToken,tokenType,expiresIn,refreshToken,scope,createdAt}`
- **Pterodactyl（Vinted 内部 attestation）**：payload `{keyId,token,signedRequestParameters}`→authorized|denied；keyId `e99fb0b3-…`；SecurityContract=类型契约，签名实现=主二进制 SecurityImplementation（下一个纯算目标）
- Incognia accountId `c82c2244-…`；DataDome origin 默认 `https://api-sdk.datadome.co/sdk/`
- 残留缺口 7 项（SystemConfiguration 网络路径/tokenCredentials 头名/keychain account 字面量/FingerprintPro key 等）——待动态或深反编译



## 1B. 冷启动终局全链（COLDSTART_REPORT.md 全量解析 [D]，2026-11-04）

- **token.issue 完整闭环**：body=`client_id=ios&scope=public&grant_type=public_token`（snake_case，修正静态 fieldmd camelCase 契约）→ 响应 **PS256 access+refresh JWT 对**（kid `E57YdruHPlAjU2cNo1DOrH3i27BU5l_op5PwPiHn5`，iss=vinted-iam-oauth，scope=public，sid=f64a127c-1793736422，access 24h/refresh 30d）→ 后续 Authorization=标准 Bearer
- **x-datadome 全捕获 0 次出现**；DataDome 仅 2×POST /sdk/（ddk=clientKey、ddv=3.8.5+build.7），#1 响应 `{"status":200,"cookie":"datadome=…; Domain=.facebook.com"}` = **无挑战直通**（触发上下文=FB SDK 请求，cookie 落 facebook 域）
- **注册链时序终版**：crashlytics→FB 域预取→token.issue→SDK 并发（installations/odm/odf/muf）→DataDome#1→www.vinted.com 单连接 6 流会话链（recommended_locale→session_defaults→system_configuration→abs/tests→banners/app_version）→flags OFREP(641 flag, targetingKey=anon_id)→翻译包→DataDome#2
- **Challenge/captcha 零**（全 200；`ios_incognia_account_and_tampering_protection=on`、`ios_arkose_bot_protection=off`）
- **新头**：`x-v-udt`=b64(b64(46B)) 恒定值（token 后/session_defaults 前生成）；**新 cookie 族**：`_vinted_fr_session`(368B 密文)/`anon_id`/`v_sid`/`__cf_bm`
- **未出现**（本窗口）：authenticate/users/current/attestation/revoke/appHealth/FingerprintPro 网络腿
- CCCrypt 簇归位：231-235=DataDome 体装配、239-256=bplist 持久层+Incognia ID 解密
- Incognia **纯本地**（无网络腿）；bot_signals 混淆端点 `j3r4zw/v1/{config,consume}` 备案未触发



| 字段 | 值 | 来源 | 角色 |
|---|---|---|---|
| api_domain | https://www.vinted.com/ | 静态常量 | 主 API 域 |
| api_gateway_url | https://api.vinted.com/ | 静态常量 | token 网关（匿名 token 获取） |
| edge_api_gateway_url | https://api.edge.vinted.com/ | 静态常量 | edge 网关 |
| sse_gateway_url | https://sse.vinted.com/ | 静态常量 | SSE |
| core_api_domain | https://core.vinted.com/ | 静态常量 | core API |
| api_failover_domain | https://www.vinted.fr/ | 静态常量 | FR failover |
| feature_flags_relay | https://flags.svc.vinted.com/ios | 静态常量 | 特性开关 |
| keychain_service | VintedFR | 静态常量 | Keychain service 名（account=?） |
| DataDomeKey | E6EAF460AA2A8322D66B42C85B62F9 | 静态常量 | DataDome clientKey |
| DataDomeProxyEnabled / AdvancedSignalsCollection | True | 静态常量 | DataDome 配置 |
| braze_sdk_endpoint / key | sdk.fra-01.braze.eu / 5685214b-… | 静态常量 | CRM 腿 |
| adjust_io_app_token | pcgdb27s4cgu（+9 事件 token） | 静态常量 | 归因腿 |

## 2. 注册链字段谱系（Stage 0-5，骨架 [S]，值层 [?]）

| 字段/机制 | 来源初判 | 生成算法 | 生命周期/绑定 | 单变量验证 | 等级 |
|---|---|---|---|---|---|
| anon_id / user_anon_id / old_anon_id | 服务端下发候选 | ?（EventBuilder 字段实证存在） | 轮换（old_anon_id 字段） | 待动态 | [S]存在/[?]值 |
| device_id / paired_device_id | 本地生成候选（IDFV/UUID/DCDevice/ASIdentifierManager import [S]） | ? | ? | 换装实验待做 | [?] |
| Public token（匿名会话 token） | 服务端下发 | POST {api_gateway}/<路径?> ← TokenFetchService | OAuth2Handler minTokenDuration 刷新 [S] | 待抓包 | [S]骨架/[?]路径 |
| User.anonId / identifier | 服务端下发 | login(OAuthCredentials)→User init [S] | SessionIdentitySyncing→analytics | 待抓包 | [S]骨架 |
| x-datadome（请求头） | **本地生成①**（DataDome 自研混淆，零系统加密 import [S]） | **未解**（算法在解密后 __TEXT；clientKey 已知） | 每请求/缓存候选 | 对拍≥3 组 | [?]→解锁中 |
| FingerprintPro visitorId/requestId | 服务端下发③ | ECIES(X963-SHA256+AESGCM)+ChaChaPoly 解信封 [S] | ? | hook SecKeyCreateDecryptedData | [S]通道/[?]值 |
| adj-signature 族（adj_signing_id/secret_id） | 本地生成①（AdjustSigSdk v3，串表 XOR 已破 [S]） | SDK Signature v3（握手模板已见） | 归因请求 | 待对拍 | [S]结构/[?]算法 |
| cfScore（反爬评分） | 服务端下发③ | userRegisterSuccess(cfScore:cfScoreThreshold:) [S] | 注册事件携带 | 待抓包 | [S]存在 |
| incogniaRiskAssessment 族 | 服务端下发③ | SystemIncogniaResultsExtra 7 字段 [S] | 风险事件 | 待抓包 | [S]存在 |
| X-Session-Id / X-Upload-Form（头名） | 会话透传候选③ | __DATA 明文头名 [S] | 会话 | 待抓包 | [S]名/[?]语义 |
| Vinted 自有 HMAC/CC 签名 | 本地生成①（主二进制 import CCHmac/CCCrypt/SecKeyCreateSignature/SecureEnclave.P256 [S]） | 未解（解密后开撕） | ? | 对拍 | [?] |
| Keychain(VintedFR) items | 混合 | SecItem* import [S]；account 名=密文→解密后回填 | kSecAttrAccessible{AfterFirstUnlock,…} [S] | 待观察 | [S]面/[?]项 |
| 域故障状态 | 本地生成（UserDefaults） | UserDefaultsDomainFailoverStorage [S] | appVersion 键控 | 待观察 | [S] |

## 3. 检测面矩阵（静态指示 → 待动态证实）

| SDK | 检测面（静态 import/类名 [S]） | 对抗状态 |
|---|---|---|
| DataDome 3.8.5+build.7 | dlsym+getsectiondata+dyld 枚举+method_exchangeImplementations+objc_setHook_getClass（反篡改自检）；NSURLSession swizzle（响应挑战） | 未证实触发；coldstart_v2 含最小中和（ptrace/sysctl/jb路径/线程名） |
| AdjustSigSdk v3 | 反模拟器族+镜像枚举+锚定 pinning | 未证实 |
| FingerprintPro | 位置/运营商/LAContext 信号 | 指纹采集非阻断型 |
| AppHarbr/GeoEdge | 广告防护 | 非目标 |
| ATOM(Verve) | 行为生物特征（加速度/手势→SQLite） | 采集型 |

## 4. 网络栈/观察覆盖（决定 hook 面，[S]）

- 系统栈（NSURLSession→libboringssl）：绝大多数 SDK ✓ hook
- KMP 自建 TLS：`_CNIOBoringSSL_SSL_read/write`（VintedKMPUmbrellaImplementation）✓ hook
- Secure Transport：主二进制 `SSLRead/SSLWrite` import ✓ hook
- WKWebView：com.apple.WebKit.Networking 进程（本 App 进程钩不可见——盲区，按需另开）
- QUIC：iOS 15.8.8 无 h3（assumesHTTP3Capable 不可用）[S 判定]

## 5. 未逆清单（字段级，随战役滚动）

1. 全部端点路径（oauth/token、system config、register…）→ 解密件到位后静态回填+动态对拍
2. x-datadome 算法体与密钥结构（解密 DataDomeSDK __TEXT）
3. 主二进制签名实现（CCHmac 族 canonical 串与密钥来源）
4. HTTPHeader 枚举 case/x-* 头全名
5. Keychain account 名
6. UserDefaults key
7. HostTarget/Site 路由 case
8. OAuth grant 参数与 token payload 字段
9. Cookie 名与生命周期
10. SecureEnclave P256 用途（服务端是否强校验 attest 语义）
