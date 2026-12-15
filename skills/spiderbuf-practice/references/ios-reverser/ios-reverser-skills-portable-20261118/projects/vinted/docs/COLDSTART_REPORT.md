# Vinted 26.42.0 冷启动全流量解码报告（coldstart4）

> 日期：2026-11-04 | 输入：`projects/vinted/capture/coldstart4/`（blob ×229 + meta_index.csv，seq 4-256）
> 设备：iPhone9,4 / iOS 15.8.8（实测 UA 佐证）；App build 30260（lt.manodrabuziai.fr FR 变体）
> 解码器：`projects/vinted/scripts/parse_coldstart4.py`（h2 帧重组 + HPACK + 约束求解归属 + 内容指纹校验）
> 中间产物：`projects/vinted/artifacts/coldstart4_decoded/`（conn_*.json 全量头/体、bodies/、assignment_trace.txt、late_region_manual_map.md）
> 证据等级沿用 GENEALOGY：本报告全部为 **[D] 动态捕获实证**（关键响应另有 standalone HPACK 二次解码交叉验证）。

## 0. 输入核验与方法（先说清可信度）

- **meta_index.csv 形态异常**：真 seq/dir/len 挤在第一列（行如 `4W661,X,0`），第二列恒 `X`。按第一列正则还原后：W=blob（SSL_write 明文）、R=blob（SSL_read 明文）、C=CCCrypt 事件（无 blob）、X=非二进制事件（仅 seq162 一条）。
- **尺寸交叉校验：229 个 W/R blob 的 CSV len 与文件大小 100% 一致，零偏差**（CSV 转录无损）。
- **重组难点与算法**：多条 h2 连接在 seq 轴上交错、两条大下载互相穿插、且存在 1 条"写入侧未捕获"的连接（见 §6 DataDome#2）。求解器按 PRI 前导切连接，对每个 blob 做候选试投递（帧结构合法 / 流状态机 / PING payload 配对 / GOAWAY 生命周期 / 每连接单一 server-SETTINGS 且必为首帧 / 请求 :authority 一致 / 响应 server+体内容指纹 / content-length 总量），失败回滚换候选；无法归属时开虚拟连接。
- **遗留不确定（诚实声明）**：① Google 系（odm/odf/muf config、firebase installations）5 条连接的响应与请求在"连接级字节重组文件"里存在族内错配——每条响应的**内容**已 standalone 解码锁定（见 §3 表），但"哪条连接承载哪个 config"按邻接/指纹推断；② seq 133/135/136 三个 1378B 中段块与两条交错 app-ads 下载的**字节级切分**未定（载荷为 Privacy Sandbox psm 信号，注册链无关）；③ 仅有单一时间锚点（seq4≈T+1.2s），无逐事件时间戳，时序以 seq 顺序呈现。

## 1. 连接总表（18 条：17 条 PRI 实证 + 1 条写入侧缺失）

| conn | PRI seq | :authority | 流/端点 | 生命周期（GOAWAY） |
|---|---|---|---|---|
| c0 | 4 | firebase-settings.crashlytics.com | GET /spi/v2/platforms/ios/gmp/1:370947398364:ios:31d2e4a9… | 14 |
| c1 | 5 | ep2.facebook.com | GET /v17.0/502159173164171/server_domain_infos | （开） |
| c2 | 15 | **api.vinted.com** | **POST /oauth/api/token.issue** | 53 |
| c3 | 17 | odm.app-ads-services.com | GET /odm/config | 36 |
| c4 | 18 | firebaseinstallations.googleapis.com | POST /v1/projects/vinted-1041/installations/ | 134* |
| c5 | 20 | muf.app-ads-services.com | GET /muf/psm/config | 48 |
| c6 | 21 | vintedapp.com | GET /index.json（S3/CloudFront 静态） | 62 |
| c7 | 27 | odf.app-ads-services.com | GET /odf/config | （开） |
| c9 | 67 | odm.app-ads-services.com | POST /odm/psm（psm_request 载荷） | 90 |
| c10 | 69 | muf.app-ads-services.com | POST /muf/psm/groupids | 127 |
| c11 | 71 | **www.vinted.com** | **6 流多路复用会话链**（recommended_locale/session_defaults/system_configuration/abs/tests/banners/app_version） | （开） |
| c12 | 72 | graph.facebook.com | POST /v17.0（gzip JSON batch: gatekeepers+app settings） | （开） |
| c13 | 74 | graph.facebook.com | POST /v17.0（同上第二发） | （开） |
| c14 | 76 | **api-sdk.datadome.co** | **POST /sdk/**（×2，第二次在 §6 的 PRI-less 连接） | 161 |
| c18 | 163 | firebase-settings.crashlytics.com | crashlytics settings 二拉 | （开） |
| c21 | 188 | flags.svc.vinted.com | POST /ios/ofrep/v1/evaluate/flags ×2 | （开） |
| c22 | 192 | localisation-assets.vinted.com | GET /bundles/ios/en-US.json | （开） |
| 虚拟 | — | （PRI 未捕获） | **POST /sdk/（DataDome #2，W230+W236）** | — |

*c4 的 134 号 GOAWAY 实为下载区关闭，族内错配项，见 §0③。

## 2. 冷启动注册链时序（seq 顺序；seq4≈T+1.2s，此后无秒级刻度）

```
seq 4   [W] c0  GET crashlytics settings（Firebase 设置先行）
seq 5   [W] c1  GET ep2.facebook server_domain_infos（FB SDK 域名预取）
seq 6-14[R] crashlytics settings_v3 响应(ESF/gzip 378B) + PING + GOAWAY 关连
seq15-16[W] c2  POST api.vinted.com/oauth/api/token.issue  ← 匿名 token 引导（§3.1）
seq17-27[W] 全 SDK 并发建连: odm/muf/odf config、firebaseinstallations、vintedapp/index.json
seq22-66[R] 上述响应陆续回: muf config(43-45) → installations create(78-80) → odm config(57-59)
                  → vintedapp/index.json = "{}"(66, S3/CloudFront 静态空对象) 等
seq50-53[R+W] token.issue 响应(cloudflare/__cf_bm/PS256) → 客户端 GOAWAY 关网关连接
seq67-70[W] odm/psm POST + muf/psm/groupids POST（Privacy Sandbox 信号上载）
seq71   [W] c11 www.vinted.com 建连, s1=GET /api/v2/recommended_locale?accept_languages=zh-Hans-US,en
seq72-75[W] graph.facebook ×2（FB SDK gzip batch 事件）
seq76-77[W] c14 POST api-sdk.datadome.co/sdk/  ← DataDome 首次（§5）
seq78-107[R] app-ads 响应: installations(ESF) → 空响应+PING 关连 → datadome cookie(105)
seq107-157[R] googleadservices getSignals 59,648B + ~28KB 两条交错下载（clen 佐证）
seq122/123 [R] graph.facebook app settings 响应 ×2（x-fb-rev 1052897873）
seq158-161[R+W] 下载收尾 + PING 0x24c + GOAWAY
seq163  [W] c18 crashlytics settings 二拉（cache_duration 到期）
seq167-168[R] c11 s1 recommended_locale 响应: {"recommended_locale":"en-us-fr",...,"code":0}
seq169/170/183[W] c11 s3/s5/s7 = session_defaults、system_configuration、abs/tests 请求
seq171-175[R] crashlytics settings_v3 二次响应(ESF)
seq177-187[R] 会话链响应交错回: system_configuration(5773B)、abs/tests(3083B)、session_defaults(99B)
seq188-206[W+R] c21 flags.svc.vinted.com OFREP evaluate/flags ×2 → 641 个 flag（§4）
seq192-229[R] localisation-assets en-US.json 翻译包（AmazonS3/br ~126KB, {"texts":{…}}）
seq230/236[W] DataDome /sdk/ 第二次 POST（PRI 未捕获连接; §6）→ 响应未在捕获内
seq237/238[W] c11 s9/s11 = banners、app_version 请求 → 响应未及捕获（窗口截止）
seq231-256[C] CCCrypt 事件簇（§7）
```

**注册链里明确"没有出现"的**（对照静态骨架逐项核过）：`idp/api/authenticate`、`users/current`、`/api/attestation_challenge`、`/api/verify_attestation`、`oauth/api/token.revoke`、logs-ingress appHealth、FingerprintPro 任何域名。即：**本次冷启动只走到"匿名 token + 会话自举"，未发生注册/登录/attestation 业务腿**。

## 3. 关键端点全录

### 3.1 POST api.vinted.com/oauth/api/token.issue（seq15-16 → 响应 seq50-52）★★★

请求头（全部）：
```
:method: POST  :path: /oauth/api/token.issue  :authority: api.vinted.com  :scheme: https
content-type: application/x-www-form-urlencoded
accept: */*   accept-language: fr   accept-encoding: gzip, deflate, br
x-session-id: 1abd4cb1-8628-4369-a83a-da7bc5997205        ← 客户端 UUID，token 之前就存在并沿用
x-anon-id: 8a2adadc-46e0-413b-962f-0a33523b6684           ← 匿名 ID（与 abs/tests、cookie anon_id 同值）
x-device-uuid: dbfda3b0fef9f7e2e4184a4fce5a08a3
user-agent: vinted-ios Vinted/26.42.0 (lt.manodrabuziai.fr; build:30260; iOS 15.8.8) iPhone9,4
short-bundle-version: 26.42.0   x-app-version: 26.42.0   x-device-model: iPhone9,4
content-length: 50
（无 authorization、无 cookie、无 x-datadome）
```
请求体（form 编码，实测印证 grant=public_token）：
```
client_id=ios&scope=public&grant_type=public_token
```
响应（200，server: cloudflare，cf-ray SIN，`x-envoy-upstream-service-time: 4`，`set-cookie: __cf_bm=…`，content-encoding br，979B）**全文**：
```json
{"access_token":"eyJhbGciOiJQUzI1NiIsImtpZCI6IkU1N1lkcnVIcExBanUyY05vMURvckgzajI3QkU1LXNfT1A1UHdQaWhuNU0ifQ.<payload>.<sig>",
 "created_at":1793736422,"expires_in":86400,
 "refresh_token":"eyJ…(PS256 同 kid)…",
 "scope":"public","token_type":"bearer"}
```
access_token JWT（PS256，kid `E57YdruHPlAjU2cNo1DOrH3i27BU5l_op5PwPiHn5`）claims：
`{"app_id":2,"aud":"fr.core.api.vinted.com","client_id":"ios","exp":1793822823,"iat":1793736422,"iss":"vinted-iam-oauth","purpose":"access","scope":"public","sid":"f64a127c-1793736422"}`
refresh_token claims 同结构 `purpose:"refresh"`、exp=+30d。**IAM 链为 snake_case（`access_token/token_type/created_at`），与静态 fieldmd 的 camelCase（SvcIamOauthApiTokenIssueResponse）不一致——上线的可能是 legacy 形态或契约变更，实测为准。**

### 3.2 会话自举链（c11 www.vinted.com，单连接 6 流多路复用）

全部请求公共头（s3 起追加 `x-v-udt`，见 §4）：`authorization: Bearer <access_token>` + `x-session-id`(同上) + `x-anon-id` + `x-device-uuid` + UA/版本三件套 + `locale: en-US`（recommended_locale 响应后出现）+ cookies（§4.3）。

| seq | 端点 | 响应（时序=响应到达 seq） | 摘要 |
|---|---|---|---|
| 71→167 | GET `/api/v2/recommended_locale?accept_languages=zh-Hans-US,en` | 200（istio-envoy/varnish/x-served-by cache-kul9824-KUL） | `{"recommended_locale":"en-us-fr","recommended_iso_locale":"en-US","code":0}`（79B 全文） |
| 169→187 | GET `/api/v2/configurations/session_defaults` | 200 | `{"session_defaults_configuration":{"locale":"en_US","currency":"USD"},"code":0}`（99B 全文） |
| 170→177 | GET `/api/v2/system_configuration` | 200（5773B） | `{"system_configuration":{"host_name":"https://www.vinted.com","domain_names":["vinted.fr","vinted.be",…28 个国家域…]},…}` ★**静态遗留缺口#1 的答案：它就是端点**（也不排除同时是本地缓存 key） |
| 183→184 | GET `/svc/abs/tests?anon_id=8a2adadc-…` | 200（3083B） | `{"anon_id":"…","ab_tests":[{"id":103708,"name":"favourites_holdout","variant":"on"},…]}`（AB 分桶以 anon_id 为键） |
| 237 | GET `/api/v2/banners` | 请求已发，**响应未及捕获** | — |
| 238 | GET `/api/v2/app_version` | 同上 | — |

### 3.3 feature flags（c21 flags.svc.vinted.com，OpenFeature OFREP）

POST `/ios/ofrep/v1/evaluate/flags` ×2（seq188+189、203+204）。请求体：`{"context":{"app_version":"26.42.0","targetingKey":"8a2adadc-46e0-413b-962f-0a33523b6684",…}}`（**targetingKey = anon_id**）。响应#1（cloudflare/br 9997B 全文已存 bodies/manual_flags_s1_body.json）641 个 flag，全部 `reason:STATIC`。防护相关：
```
ios_incognia_account_and_tampering_protection = true  (on)   ← Incognia 闸门开着，但本窗口无 Incognia 网络腿
ios_incognia_login                            = false (off)
ios_arkose_bot_protection                     = false (off)
ios_bot_signals_configuration = {"c":"j3r4zw/v1/config","t":"j3r4zw/v1/consume"}  ← 混淆路径的 bot 信号端点
ios_bot_signals_siid_header / ios_bot_signals_snapshot / ios_bot_signals_item_upload_interaction = off/control
```
响应#2（s3，~10KB br）在 seq211-220 区。

### 3.4 其余端点（与注册链弱相关，形态备查）

- **crashlytics settings**（seq4、163 两次）：`{"settings_version":3,"cache_duration":…,"features":{"collect_logged_exceptions":true,…}}`，头族含 `x-crashlytics-installation-id`/`x-crashlytics-developer-token` 等（crashlytics 首选 fid=dr-4tahm80D7kH7z7p7nqi）。
- **firebaseinstallations**：POST /v1/projects/vinted-1041/installations/，头 `x-goog-api-key: AIzaSyDrt-g2ZgJZlFwnZ7s7kYYZCq_X-vuM_gc`，体 `{"appId":"1:370947398364:ios:31d2e4a9f4d80842","fid":"dr-4tahm80D7kH7z7p7nqi","authVersion":"FIS_v2","sdkVersion":"i:12.19.2"}`（**fid 已存在=旧安装**）；响应含新 authToken（ES256）。注意：项目号 370947398364 与 crashlytics 一致。
- **ep2.facebook**：响应即 FB SDK 域名表 `{"data":[{"endpoints":[{"key":"activities","value":{"att_opt_in_domain_prefix":"ep1","att_opt_out_domain_prefix":"ep2"}}…`。
- **graph.facebook**（×2）：gzip JSON batch（gatekeepers + app settings + app_events），响应#1=`[{"code":200,"body":"{\"app_events_feature_bitmask\":67077,\"name\":\"Vinted\"…}"]`；响应#2 br 1541B 跨 blob 未完整解压。
- **app-ads（odm/odf/muf）**：GET config 三连 + `/odm/psm`、`/muf/psm/groupids` POST（体为 `{"odmed":"CBIS…","psm_request":"CigK…"}` base64-proto 载荷；响应一条为 0B 空 200，另一条为 googleadservices 59,648B（p3p/f.txt/cafe/clen 实证）+一条 ~28KB 交错下载）。
- **vintedapp.com/index.json**：**响应体就是 `{}`（2 字节）**——S3 静态对象（etag=MD5("{}")、last-modified 2026-09-08、x-cache Hit from cloudfront、MRS52 POP），即 app-ads 归因文件未配置。
- **localisation-assets en-US.json**：~126KB br 翻译包 `{"texts":{"Main_photo_not_fully_visible_chip":"Partly visible",…}}`（头 32KB 已存 bodies/）。

## 4. 头族实测总面（本次新增/确认）

### 4.1 请求头（Vinted 自有，全部实测值形态）
```
authorization: Bearer <PS256 JWT>            ← token.issue 产物；token 请求本身无此头（残留缺口#2 就此收口：标准 Bearer）
x-session-id: 1abd4cb1-8628-4369-a83a-da7bc5997205   (客户端 UUID，冷启动前已持久化，全程不变)
x-anon-id: 8a2adadc-46e0-413b-962f-0a33523b6684      (与服务端 anon_id/cookie/abs/tests/targetingKey 同值)
x-device-uuid: dbfda3b0fef9f7e2e4184a4fce5a08a3      (32 hex)
x-v-udt: Z051b0UySjNKZzZt…PT0=             ★新头（静态全表未命中）: b64(b64(46B binary))，
          内层三段以 "--" 分隔（payload--sig--id 形态）; 首次出现于 session_defaults 请求(seq169)，
          recommended_locale(seq71)尚无 → 生成时机=token 之后/会话自举之内; 全程恒定
short-bundle-version: 26.42.0 | x-app-version: 26.42.0 | x-device-model: iPhone9,4
locale: en-US（locale 协商后追加）
user-agent: vinted-ios Vinted/26.42.0 (lt.manodrabuziai.fr; build:30260; iOS 15.8.8) iPhone9,4
            （SDK/系统腿用另一形态: Vinted/30260 CFNetwork/1335.0.3.4 Darwin/21.6.0；FB: FBiOSSDK.18.0.3）
```
**未观测到**：`x-datadome`（见 §5）、`X-Incognia-Request-Token`、`X-App-Verification-Key-Id/-Token`、`X-ICloud-Identifier`、`X-Upload-Form`。

### 4.2 响应侧被消费的头（实测在响应中出现）
`x-envoy-upstream-service-time`、`set-cookie`（__cf_bm）、`server`(cloudflare/istio-envoy/AmazonS3/cafe/ESF/DataDome)、`x-cache`/`via`(cloudfront/varnish)。

### 4.3 Cookie 族（c11 请求实测，全部随会话链携带）
```
_vinted_fr_session=<368B base64url>   ← 解出前缀 "az3sj84Ep+dCCabLSeR+…"（密文 blob; 服务端会话）
anon_id=8a2adadc-46e0-413b-962f-0a33523b6684
v_sid=8eac3571928a78b5f6cea54db2bcf559     (32 hex)
__cf_bm=RCuw0ogEykcf9gaAibcrAKr…           (Cloudflare bot mgmt, 源=token.issue 响应 set-cookie)
```

## 5. DataDome 专节（何时出现、值形态、头位置）

- **调用点 1（seq76-77，c14）**：POST `https://api-sdk.datadome.co/sdk/`，`content-type: application/x-www-form-urlencoded`，UA=CFNetwork 形态，体 795B 关键参数：
  `ddk=E6EAF460AA2A8322D66B42C85B62F9`（= Info.plist DataDomeKey ✓）、`ddv=3.8.5+build.7`、`inte=urlsession`、`d_p_thermal=nominal`、`d_b_state=full`、`d_r_pname=Vinted`、`d_uii=phone`、`d_cores=2`、`screen_x=1080.0&screen_y=1920.0&screen_d=2.608…`、`osn=iOS&osv=15.8&osr=15.8.8`、`mdl=iPhone9,4`、`events=[[id…]]`（首行为事件计数）。
- **响应 1（seq105，233B 全文）**：
```json
{"status":200,"cookie":"datadome=Tp5cJhUqeWLOhKUhZYOYwBc0I6f0nQoEOw_tLPiTQBQ2X8KATval7Whkt3A042ce7rCwVRlIutQRLOWYc_7QP7C_iXIvToyYkbkWC8CeGz9FBnzc5rk8SqpDuTTz1pnx; Max-Age=31536000; Domain=.facebook.com; Path=/; Secure; SameSite=Lax"}
```
  `server: DataDome`，**status=200=直通无挑战**；下发 cookie 的 **Domain=.facebook.com**（本次触发上下文是 FB SDK 请求域，非 vinted 域）。
- **调用点 2（seq230/236，PRI 未捕获连接）**：体 2215B，events 为两条 `"response validation"`（date 1793736422755/863）——SDK 对首次响应 cookie 的校验回执；其响应不在捕获窗口内。
- **x-datadome 头：全捕获 229 blob 中 0 次出现**（请求/响应两侧都没有）。原因与 .facebook.com 域 cookie 一致：本窗口 DataDome 只为 FB 请求域跑了采集+发 cookie，**未对 vinted 域请求启用头注入**（或需 datadome cookie 落在 vinted 域后才注入——本窗口无此态）。x-datadome 值形态在本样本中**不可实证**。

## 6. PRI-less 连接（写入侧捕获缺口）

W230（HEADERS s3，29B）+ W236（DATA 2215B）构成 DataDome #2 请求，但**无 PRI 前导写入被捕获**——该连接的建连写未过钩子（或建立于挂钩前）。求解器将其暂挂在 c22（localisation 连接）的 s3 上，其 `:authority` 因动态表错位解成 localisation-assets.vinted.com，**真实主机=api-sdk.datadome.co**（体 ddv= 参数铁证）。报告与工件均已标注。

## 7. CCCrypt 事件簇与网络行为的关联（seq 231-256）

| seq | 事件 | 关联 |
|---|---|---|
| 231-235 | AES-256-CBC op=1（解密 16/32/48B 小值），key=`7W1XoTlMqKuNUUioyINW9X4yZihE8AUf` | 处在 W230（datadome#2 头已发）与 W236（2215B 体待发）之间——**datadome 上报体/事件字段的就地解密装配** |
| 236→239 | W236 发出后 | 转入下一簇 |
| 239-256 | key=`bR3p6SMd8Q3mMvWyBUkD709bZ7zOhj3p` op=0 **加密**，明文头 `bplist00`（NSKeyedArchiver） | 会话状态落盘（与网络无直接关联；体量与 keychain/defaults 写入节奏吻合） |
| 252 | AES-128 key=`dh4pq1x54cgdsh91` op=1 解密出 `ILM-ID-0ED179ED-5B78-4FD8-B03D-7159ED8AF38C:c82c2244-a676-4769-8d6d-11c20a9897c8` | **Incognia 安装 ID 对**（ILM-ID:accountId；accountId 与静态锚点 0x4111260 一致）。Incognia 全程零网络腿——闸门 flag=on 但冷启动只做本地初始化 |

## 8. 与静态骨架对照（docs/GENEALOGY.md 0 节 + BACKFILL 端点表）

**确认（[S]→[D]）**：token.issue 路径与 public_token grant（form 编码实锤）；失败回退未触发；X-Session-Id/Short-Bundle-Version 头名与用法；recommended_locale+session_defaults+app_version 会话自举序；DataDome origin=api-sdk.datadome.co/sdk/ + clientKey=ddk；UA 模板（含 FR 变体 bundle 名）；x-envoy-upstream-service-time 消费；Keychain 双 device token 之外的网络面本次未见（合理）。

**修正**：
1. `system_configuration` 在 BACKFILL §1 被判为"存储 key 而非端点（未命中）"——**实测它就是网络端点** `GET www.vinted.com/api/v2/system_configuration`（200，返回 host_name+domain_names）。静态串表未命中是因为路径经路由表拼装。
2. token 响应字段为 **snake_case**（access_token/token_type/created_at），非 fieldmd 的 camelCase 契约。
3. "Authorization/Bearer 字面量仅 AppAuth 区 1 处"——实测生产链就是标准 `Authorization: Bearer`（闭包内联拼装，静态不可见的判断正确，头名非自定义）。

**新增（动态独有）**：`x-v-udt` 头（§4.1）；`x-anon-id`/`x-device-uuid`/`x-app-version`/`x-device-model` 头；`/svc/abs/tests?anon_id=` 端点与 anon_id 键控分桶；flags OFREP `/ios/ofrep/v1/evaluate/flags` + `context.targetingKey=anon_id` + 641 flag 全表；cookie 族 `_vinted_fr_session`(368B b64url 密文)/`anon_id`/`v_sid`；firebaseinstallations 项目 `vinted-1041` + API key `AIzaSyDrt-g2ZgJZlFwnZ7s7kYYZCq_X-vuM_gc` + 已存 fid；vintedapp.com/index.json=`{}`（app-ads 未配置）；DataDome cookie 域=.facebook.com 的首发形态；`ios_bot_signals_configuration` 的混淆端点 `j3r4zw/v1/{config,consume}`。

## 9. 未解/不确定清单（字段级）

1. `x-v-udt` 的生成方（本地加密 or 服务端下发）、46B 内层明文与生命周期——需 hook 其提供者闭包。
2. `_vinted_fr_session` 368B 密文结构（可能对应 CCCrypt key1/key2 族）。
3. DataDome `x-datadome` 头与 `datadome` cookie 在 vinted 域上的注入时机（需触发 vinted 域受保护请求的冷启动后行为）。
4. Google 系（odm/odf/muf/installations）响应↔连接的族内归属（§0③；内容已各自锁定）。
5. seq133/135/136 与两条 psm 下载的字节切分；b123（FB 第二响应 br 1541B）完整解压。
6. banners/app_version 响应、DataDome#2 响应——捕获窗口外。
7. 秒级时间轴（仅 seq4≈T+1.2s 单锚点；服务端 PING payload 0x203/0x277/0x2a7/0x1d/0x25/0x292/0x24c/0x7a 非单调，不构成时钟）。
