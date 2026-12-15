# UUTIX 冷启动传输层 / 网络层全链

> 观测点：DNS(getaddrinfo/res_*)、BSD socket/connect/connectx/sendto/recvfrom/send/recv/write/read、
> Network.framework(nw_connection_start/create)、系统 `libboringssl.dylib` 的 SSL_write/SSL_read、
> CommonCrypto。宿主侧按 SSL 会话重组 h1/h2（HPACK），产物 `flows_full.json`。

## 1. 分层覆盖

| 层 | 观测 | 本轮结果 |
|---|---|---|
| L1 DNS | `getaddrinfo` / `res_query` / `res_search` | 命中：`api-unionid.meituan.com`、`app.uutix.com`、`catdot.dianping.com`、`portal-portm.meituan.com`、`mrn.meituan.net`、`graph.facebook.com`、`app-measurement.com`、`device-provisioning.googleapis.com`、多个 NTP 池，以及直接以 IP 形式调用的 HTTPDNS 结果 |
| L2 BSD | socket/connect/connectx/sendto/recvfrom/send/recv | TCP:443 连接正常记录；UDP 以 NTP(123) 为主；未见 UDP:443（QUIC） |
| L2.5 nw | `nw_connection_create/start` | 140 次，CFNetwork 的 nw 连接；未提供 host（endpoint 为 IP/组合端点） |
| L3 TLS | `libboringssl.dylib` SSL_write/SSL_read | 732 条明文事件；ALPN=`http/1.1`（部分 h2）；SNI 与 peer 见 §2 |
| L4 Crypto | CCCrypt/CCCryptorUpdate/CCHmac/MD5/SHA1/SHA256 | 见注册链文档 §5；另有 SAKGuard 配置 AES 解密 |
| L5 Keychain | SecItemCopyMatching/Add/Update | 92 次观察（class/service/account/agrp） |

## 2. 主机与协议（三次抓包汇总）

| SNI / host | 作用 | 协议 |
|---|---|---|
| `api-unionid.meituan.com` | **设备注册** register/update/change | h1 |
| `app.uutix.com` | 海外业务 API（`/api/oversea/...`） | h1/h2 |
| `uutix-p0.wxmovie.com` | 静态图床（海报） | h1（大量 304） |
| `report.meituan.com` | 日志/上报 | h1 |
| `data-sdk-uuid-log.d.meituan.net` | uuid 维度的 SDK 日志 | h1 |
| `o1/m4/m6/p6/p10/s1/bd0.d.meituan.net` | 统计/日志分片 | h1 |
| `dreport.meituan.net` / `route-stats.dreport.meituan.net` / `fe_perf_crash.dreport.meituan.net` | 性能/崩溃上报 | h1 |
| `catdot.dianping.com` | 配置/埋点（`api/config`、`commandbatch`、`metrictag`） | h1 |
| `portal-portm.meituan.com` | horn 配置（`/horn_ios/mergeRequest`） | h1 |
| `mrn.meituan.net` / `dd.meituan.com` | MRN bundle 差分与 checklist | h1 |
| `dpmtpush.dianping.com` | 推送注册（`/sdkapi/newreg`） | h1 |
| `shark.dianping.com` | shark 负载均衡（`/api/multi/loadbalance`） | h1 |
| `app-measurement.com` | Google 归因 | h1 |
| `graph.facebook.com` / `ep2.facebook.com` | FBSDK | 未完成 TLS 明文化（仅 DNS） |

## 3. 冷启动时序（观测顺序）

1. `getaddrinfo www.meituan.com` + NTP 池（`cn/tw/hk/jp/asia/sg.pool.ntp.org`、`ntp.nasa.gov`、`time.asia.apple.com`）→ UDP:123 校时。
2. HTTPDNS 直连 IP（`203.76.217.243`、`101.50.8.64`、`103.63.160.64` 等）建立 TCP:443。
3. **register × 1~2** → `api-unionid.meituan.com`（详见注册链文档）。
4. 配置分发：horn `mergeRequest` → catdot `api/config`（`appId=521&appVersion=166&compress=true`）→
   `dd.meituan.com/config/mrn/checkListV4` → `mrn.meituan.net` 差分 bundle。
5. 统计/日志：`report.meituan.com`、`o1.d.meituan.net`、`dreport`、`data-sdk-uuid-log`。
6. 业务首页：`app.uutix.com/api/oversea/*`（广告位、版本查询、项目列表）→ 图床 `uutix-p0.wxmovie.com`。

## 4. 业务请求头指纹（可复现）

```
uuid: <64 位设备 uuid>
m-shark-traceid: 52120000000000000FB97091ED…<13位毫秒>.<6位随机>XXXXXX
pragma-os: MApi 1.1 (mtscope 1.6.6 appstore; iPhone 15.8.8 iPhone9,4; a0d0)
sakmodelsdkversionkey: 4.0.90
nvt: 1
clientplatform: 2
sellchannel: 32
cityid: 118
language: zh-HK / accept-language: zh-Hans-US, en, en-us;q=0.8
content-type: application/json
x-sakhttpcache-ignorequerykey: __reqTraceID
user-agent: uutix_ios_15.8.8
```

- **mtgsig v2**：仅出现在 `POST fe_perf_crash.dreport.meituan.net/perf/crash` 的请求头（JSON 串，
  `a0..a10,x0`），样本见 `SIGNATURE_MTGSIG_SAMPLE.md`。注册与 `app.uutix.com` 业务请求**不带**。
- **siua**：未作为请求头出现；horn 响应下发 `sakguard_dynamic_siua_keys`（加密动态配置）。
- `token` 头在部分请求出现（值短，未展开），来源与生命周期未测。

## 5. 请求/响应清单

三次抓包共 247 条 flow（117 + 14 + 116），去重后 88 个唯一端点。分组：

- 注册：`POST /unionid/ios/register`（1~2 次/冷启动）
- 配置：`/horn_ios/mergeRequest`、`/broker-service/api/config`、`/config/mrn/checkListV4`、`/mrn-diff/*`
- 统计：`/met_babel_ios`、`/metrictag`、`/commandbatch`、`/`（o1/m4/m6/p6/p10/s1/bd0）
- 推送：`/sdkapi/newreg`
- 崩溃上报：`POST fe_perf_crash.dreport.meituan.net/perf/crash`（38 KB gzip，带 mtgsig v2；含上一轮 watchdog 崩溃日志）
- 业务：`/api/oversea/advertisement/{kingKong/detail,position/detailV2}`、
  `/api/oversea/appVersion/queryMustUpdateVersion`、
  `/api/oversea/project/list/{history,hotsByRegion,hotsTab,localEntertainments}`
- 静态：`uutix-p0.wxmovie.com/myshow-oversea-fe/*`、`/mediaplus/uutix_supply_product/*`

## 6. 盲区（明确不可推出）

- **QUIC/Cronet**：无 UDP:443 事件，不能据此断言"App 不走 QUIC"，只能说本轮冷启动未观察到；
  App 内静态链接 Cronet（`enableCronet`/`cronet_api_list`），其 TLS 明文不在系统 libboringssl 覆盖内。
- **Facebook/Google SDK 的 TLS 明文化不完整**：只看到 DNS，未在 SSL 层配对到完整 h1（拉取时机/进程外）。
- **HPACK**：h2 会话按会话内有序重组；跨连接的动态表独立，热进程缺失上下文的问题本轮不存在（全部冷启动）。
- **UDP 载荷**只保留 512B 预览；NTP 语义未逐包解析。
- `nw_connection_*` 只给出端口/端点，未与 SSL 会话做可靠关联（SSL fd 常为 -1，内存 BIO）。

## 7. TN 私有长连接隧道（TLS 之外的传输层）

TN 是**美团自研长连接 SDK**，59 个 `TN*` 类静态链进主二进制，不是第三方指纹 SDK。
类族覆盖连接池、竞速、智能路由、压缩、心跳、QUIC：
`TNTunnel/TNTunnelKit/TNSendManager/TNSession/TNConnection/TNConnectionKit/TNSocket/
TNTCPSocket/TNQUICSocket/TNSharkPushTunnel/TNSmartRouting/TNHorseRace/TNRacingManager/
TNNetMonitor/TNCompressManager/TNKeychainBindings`。

启动期活跃证据：`TNRequestPackage buildEncryptData` 调 8 次、`TNKeyContent
getSecureKeyModel` 86 次、`TNSecureKeyInfo getKeyInfoFromKeyChain` 1 次；
t+0.71s 抓到的包体 header（98B）：

```
{"i":521,"p":2,"u":"000000000000FB97091ED5D243B2A1E38234E1E4629…"}
```

`u` 与设备 64 位 uuid 前缀一致；`body`/`shouldEncrypt`/`uid` 在该次调用为空。

线格式（静态 ivar 表，未做运行期对拍）：

| 结构 | 字段 |
|---|---|
| `TNPackage` | `_id,_version,_device,_type,_encrypt,_plainData,_cipherData` → JSON 头 `{i,p,u}` |
| `TNSecureProtocolData` | `_flag,_compressionType,_deviceType,_payload,_totalLength,_noSecureLength,_isSecure,_dataArr,_protocolVersion,_securePayload,_dataSource,_uid,_isNeedEncrypt,_enableCheckSum` |
| `TNSecureKeyModel` | `_b2,_b2Key,_timeStamp`（协商出的会话密钥） |
| `TNDataPacket` | `getSecureProtocol`/`getSecureProtocolJson` → `{b2,b2key,publicKey,signature,tid,timeStamp,deviceInfo}` |

**对观察面的影响**：TN 数据面是 TLS 之外的私有 TCP/QUIC，当前 SSL/`nw_connection` hook
覆盖不到。抓到的 9 个 SNI 全为美团/猫眼自有域，**未见第三方域名，也未见 TN 载荷外溢**，
因此判定 TN 属自有传输层、不在设备注册算法链上；但"TN 里没有风控上报"这一条
**未被证伪**，需裸 TCP 抓包才能下结论（列入盲区）。

## 8. 复现命令

```bash
.venv/Scripts/python.exe projects/uutix/scripts/parse_flows.py projects/uutix/capture/coldstart_20261028_205724
# 输出 flows_full.json；含 req_headers/req_body/status/resp_headers/resp_body
```
