# ALIGNMENT — 纯协议客户端 vs 真机请求对齐报告

基准：真机冷启动全链 transcript `capture/cold_20261028_001005/transcript.txt`（128 请求全解码）
客户端：`scripts/hkx_client.py`（curl_cffi impersonate `safari15_5` = iOS 15.x Safari/NSURLSession TLS 栈 + HTTP/2）

## 传输层

| 维度 | 真机 | 纯协议客户端 | 对齐 |
|---|---|---|---|
| HTTP 版本 | h2（业务 API 全部） | h2（curl_cffi safari 目标自动 ALPN h2） | ✅ |
| TLS 栈 | iOS 15.8.8 NSURLSession（BoringSSL） | curl_cffi `safari15_5`（iOS 15.x Safari ClientHello/JA3） | ✅ 同代伪装（逐 JA3 字节对拍未做，列为残余项） |
| 域名 | api.hkexpress.com | 同 | ✅ |
| 路径前缀 | `/i/<service>/`（App） | `/i/` | ✅（web 是 `/w/`，未采用） |

## 网络层（头集/头序/UA/cookie）

业务 API 头序（真机 transcript 逐条对照）：

```
accept: application/json, text/plain, */*          ✅ 同
authorization: <空>                                  ✅ 同（匿名态）
x-signature: X-SIGNATURE                            ✅ 同（真机字面占位值，逐字节一致）
x-uo-version-code: 739                              ✅ 同
accept-language: zh-CN,zh-Hans;q=0.9                 ✅ 同（客户端画像随机语言池）
accept-encoding: gzip, deflate, br                  ✅ 同
platform: ios                                       ✅ 同
x-mlc-access-token: X-MLC-ACCESS-TOKEN              ✅ 同（占位值一致）
x-uo-version-name: 4.28.0                           ✅ 同
user-agent: HKExpress/4.28.0 (iOS <ver>)            ✅ 同格式
content-type: application/json（POST）               ✅ 同
```

### Akamai _bm 链

| 项 | 真机 | 客户端 | 对齐 |
|---|---|---|---|
| UA | `Akamai BAPSDK/4.3.0 (iOS; 15.8.8; Apple; iPhone9,4; zh)` | 同格式（画像机型/OS 随机） | ✅ |
| get_params query | type=sdk-dci&starttime&systemVersion&model=iPhone&deviceHardwareType&appIdentifier&deviceId | 同结构 | ✅ |
| deviceId | 真机 IDFV | 每次运行新 UUID（新画像要求） | ✅ 语义一致（值即新设备） |
| **响应** | **503 pageguard HTML（2630B）** | **503 同款 pageguard HTML（2630B）** | ✅ **完全一致** |

### QM 前置埋点

| 项 | 真机 | 客户端 | 对齐 |
|---|---|---|---|
| 端点/参数 | `/horizon/hkexpress?Q=1&u=…&z=1&v=<ms>&X=<32hex>&T=B&Y=1` | 同结构 | ✅ |
| 自定义头 | devicetype/devicename/qmnative=1.1.90/ostype/os/browser=HKExpress/browsermajorversion=4.28.0 | 同 | ✅ |
| UA | `HKExpress/739 CFNetwork/1335.0.3.4 Darwin/21.6.0` | 同（双 UA 体系与真机一致） | ✅ |
| body | deflate(DOM 快照) / deflate([事件{pstart,w,h,…,ekey}]) | 同结构（合成快照/占位 ekey） | ◐ 结构对齐；ekey 真机为 RSA-2048 密文（见 RISK_LINEAGE 未解项） |
| 结果 | 200 | 200（遥测接收） | ✅ |

### Cookie 链

| Cookie | 来源 | 客户端行为 | 对齐 |
|---|---|---|---|
| `bb5eb283…`（WAF） | content-management 响应 set-cookie | 同链路自动收取并回带 | ✅ |
| 真机另有 `32f8dec2…`/`82cc4f13…`（data-masking/nsk 请求后） | 客户端未走该两接口 | —（不适用） | n/a |

## 残余对齐缺口（如实登记）

1. **JA3 逐字节对拍未做**：curl_cffi safari15_5 与 iOS 15.8.8 NSURLSession 的 ClientHello 差异未量化
   （网关当前不拦截——判官 3/3 通过即为实证；若后续被 TLS 指纹拦截再做差分）
2. QM `ekey` RSA 密文未还原（遥测 200 接收不影响业务判官；真机公钥 modulus B7DECB17… 已记录在案）
3. h2 SETTINGS/WINDOW_UPDATE 帧序列未逐帧对齐（curl_cffi 默认值 vs NSURLSession；未观察到拦截）
4. `rl.quantummetric.com/hkexpress/hash-check`（真机 ×70 完整性自检）未复刻——非业务 gate，列入谱系观察项
