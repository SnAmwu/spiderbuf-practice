# X 12.39 冷启动设备注册全链 — 动态采集

设备: iPhone 7 Plus / iOS 15.8.8 / rootless / UDID `f054f9edeb4dbea7978c24fe48f7b16f2be36f9`
注入: 魔改 frida `coreservd@27045` (`re.coreload.svc2`), 项目 `.venv` 17.15.3, `connect.get_modded_device()`
Hook: `hooks/x_coldstart_fullchain.js` (纯原生, 无 ObjC): DNS(getaddrinfo) + nw(nw_connection_start/copy_endpoint/nw_endpoint_*) + socket(connect/connectx/sendto) + TLS(libboringssl SSL_read/write + ALPN, 3s×60 延迟补钩) + SecTrustEvaluateWithError/h3-def 探针 + pthread 线程名清洗 (无路径隐藏/sysctl 清位 — 保留 DeviceRisk 自然越狱态)
最终采集: `capture/coldstart_run8_spawn/` (spawn, t=0 hook, 300s, 247 事件 / 71 blob / 0 error)
解析: `scripts/parse_h2_flows.py` (hyperframe+hpack, 中途流重同步) → `flows.jsonl`

## 1. 通往成功的三段修复 (全部已留证)

### 1.1 安装签名 (dyld Library missing)
- 原始安装即崩: `Library not loaded: @rpath/IOSSecuritySuite_-5B594600D65C7EA3_PackageProduct…` —
  AMFI 报 `mapping process is a platform binary, but mapped file is not` (打包者漏签该 SPM 产物)。
  崩溃: `Twitter-2026-11-02-053904.ips` (无注入对照亦崩 → 非 frida 问题)。
- 修复: 设备端 `ldid -S` 全量重签 (resign2.sh; 主二进制+全部 framework/dylib/appex)。设备副本自此偏离
  纯净 IPA (hash 见 README), 静态结论一律以纯净解包为准。
- 附带收获: 重签后 **frida spawn 恢复可用** (此前 spawn 在 dyld 初始化即崩 `0x6000000 @dyld!0x472cc`,
  同因坏签名触发)。WidgetExtension appex 仍循环崩溃 — 不阻塞主 App。

### 1.2 网络打通 (国内出口)
- 现象: 无代理下 google/twitter DNS 全 NXDOMAIN (rc=8), App 卡连通性检查, 0 TLS。
- 链路: 手机 Wi-Fi 代理 = `127.0.0.1:7894` ← `ssh -R 7894:127.0.0.1:7892` (usbmux ssh, 密钥
  `frida-mod/keys/id_ios`) ← 主机 clash `127.0.0.1:7892`。修改
  `/var/preferences/SystemConfiguration/preferences.plist` (备份 `.bak-x1239`) + `launchctl kickstart -k
  system/com.apple.configd`。踩坑: 原 plist 内两处 Wi-Fi 服务代理指向**不同死点** (.5:7892 与 .9:7892),
  逐值替换后成功; zsh `ztcp` 手打 CONNECT 得 `200 Connection established` 为链路判据。
- 采集后已回滚 (见 AUDIT §3)。

### 1.3 attach 时机
- attach 撞 dyld 初始化窗口 → 秒崩 (SIGSEGV @0x10, `Twitter-…-054649.ips`);
  +15s attach 曾在 ~60-90s 后疑似被杀一次 (与 XHS 早 attach 模式同形, 未证因);
  **spawn (t=0 hook) 全程 300s 存活** → 冷启动首选 spawn, 备选 +70s 晚 attach (run7 全程存活但错过爆发)。

## 2. 冷启动注册链 (run8_spawn, 时序即此)

| # | 请求 | 响应 | 语义 |
|---|---|---|---|
| 1 | `GET video.twimg.com/pbs.twimg.com/api.twitter.com /robots.txt` (UA `X/20 CFNetwork/1335.0.3.4 Darwin/21.6.0`, `x-client-uuid`) | 200 | 探活/连通 |
| 2 | `POST api.twitter.com/oauth2/token` — `Authorization: Basic IQKbtAYlXLripLGPWd0HUA:GgDYlkSvaPxGxC4X8liwpUoqKwwr3lCADbz8A7ADU`(b64) | 200 `{token_type:"bearer",access_token:"AAAA…"}` | 应用级 bearer (ck:CS 客户端凭证) |
| 3 | `POST api.twitter.com/1.1/guest/activate.json` — Bearer(上一步) | 200 `{"guest_token":"2117261998614536462"}` | **匿名设备注册** |
| 4 | `POST api.twitter.com/graphql/trZsbspXqUCERb5Y8g65WA/VerifyAppleIntegrityAttestationV2` — **OAuth 1.0a** | 200 `verify_apple_integrity_attestation_v2:{expires_in:3.6e6, token:JWT}` | **App Attest 完整性验证** |
| 5 | `GET /1.1/help/settings.json?allowlist_format=thrift&feature_set_token=79195919ad47b9…` | 200/304 | 配置拉取 |
| 6 | `POST firebaselogging-pa.googleapis.com/v1/firelog/legacy/batchlog` | 200 | Firebase 埋点 |

### §3 关键凭据/材料 (完整值见 flows.jsonl / artifacts/attestation_object.b64)
- **ck/CS** (OAuth consumer + Basic 同源): `IQKbtAYlXLripLGPWd0HUA` / `GgDYlkSvaPxGxC4X8liwpUoqKwwr3lCADbz8A7ADU`
- **#4 请求体**: `{attestation_environment:"Production", attestation_object(7196B b64 CBOR, "apple-appattest" 格式含证书链), key_id:"bPuWo0JFmbLG0Esm4CmZZehE7WKk7iiycDIzCwPxZkQ=", signed_device_id_hash(CBOR {signature:…}), signed_client_data_hash(CBOR {signature:…}), client_data(JSON b64: versionNumber 12.39…)}` — key_id 为 SE 侧 App Attest 密钥
- **#4 响应 JWT** (HS256, 服务端签名): claims 含 `accountId`(预登录会话标识), `osVersionNumber iOS/15.8.8`, `osPlatform Twitter-iPhone`, `deviceModel iPhone9,4`, `versionNumber 12.39`, `clientIdentifier = x-client-uuid`, `expires_in 3.6e6` (≈1h)
- **OAuth 1.0a 签名离线对拍 ✓**: base=`POST&<enc-url>&<enc-sorted-oauth-params>` (仅 consumer_key/nonce/signature_method/timestamp/version, 无 body hash, 无 token), key=`CS&`, HMAC-SHA1 → 与抓包 `S0o/c5YDic5SuTvg6rmwYU0WrrI=` **逐字节一致**
- 身份头: `x-client-uuid: 463EF093-1531-4FF0-BFB8-DDBC5F4319E6` (≠IDFV C84E46C6-…; 数据容器清空后仍存活 → **Keychain/装机级持久**, 单机证据); `x-b3-traceid` 每请求随机; API UA `Twitter-iPhone/12.39 iOS/15.8.8 (Apple;iPhone9,4;;;;;1;2016)`

## 4. 传输/网络层覆盖与盲区
- 覆盖: DNS(getaddrinfo) ✓ / nw 逻辑端点 ✓ / BSD connect/sendto(22×UDP 无对端属性) ✓ / TLS h2 明文(含 ALPN/逐 blob) ✓ / TLS 信任评估 ✓
- 域面: api.twitter.com, pbs/video.twimg.com, connectivitycheck.gstatic.com, firebaselogging-pa.googleapis.com, app-analytics-services.com, www.google.com
- 盲区: (a) attach 前建立的会话 HPACK 动态表缺失 → 中途流头部不可全解 (run8 为 spawn, 基本无此问题; run6 有); (b) 22 条 UDP sendto 未归属 (DNS/QUIC 探测, 对端解析失败); (c) 风控 SDK (Sardine/Socure/Castle) 冷启动**零外呼** — 属负结果; (d) libquic.dylib 已加载但未观测到 h3 业务流 (代理环境 UDP 不通, 是否回落/直连网络下使用 QUIC 未证)
