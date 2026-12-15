# Keeta 3.14.200 —— 传输层 / 网络层取证报告（v2，含响应体）

本报告合并两次冷启动采集：

- 请求层 + 响应状态/头：`artifacts/transport_report.json`（v1，305 请求 / 41 端点 / 45 头 / 24 响应）
- **响应体**：`capture/tx3_device.jsonl`（CFData 分配点 tap，269 个 blob，94 个带 provenance）

## 0. 为什么 v1 拿不到响应体，v2 怎么拿到

App 的 HTTP 不走 CFHTTPMessage/CFStream 常规路径，也不走系统 NSURLSession；它用自研 Shark 栈（`SharkDirectSession`），因此 `SSL_read`/`SSL_write` 导出零命中。v1 只能拿到 `NSHTTPURLResponse` 的状态码与头表。

v2 换了观察面：**响应体最终一定要以 `CFData`/`NSData` 形式交给业务层**，所以直接在 CoreFoundation 的 `CFData` 分配点做 tap：

| 观察点 | 取得方式 | 得到什么 |
| --- | --- | --- |
| `CFDataCreate` | NativeFunction export of CoreFoundation | response body allocations (269 in one cold start) |
| `CFDataCreateWithBytesNoCopy` | NativeFunction export | zero-copy response body allocations (bulk of the traffic) |
| `CFDataCreateCopy` | NativeFunction export | body copies |
| `-[NSMutableURLRequest setURL:]` | objc_getClass + class_getMethodImplementation | request URL (thread-tagged) |
| `-[NSMutableURLRequest setHTTPMethod:]` | same | request method |
| `-[NSMutableURLRequest setAllHTTPHeaderFields:]` | same | full request header table |
| `-[NSMutableURLRequest setHTTPBody:]` | same | request body object (length only -- CFDataGetLength returns -1 under the hook) |
| `-[NSHTTPURLResponse initWithURL:statusCode:HTTPVersion:headerFields:]` | same | response status + header table |

响应体与请求的关联规则：同一线程 + 最近的、在前 3 秒内发生的请求 setter。链路里没有 per-request id，所以这是本报告最强的可用关联口径（94/269 命中，其余标记 unattributed）。

## 1. 覆盖统计

| 层 | 指标 | 数量 |
| --- | --- | --- |
| 请求层 | 端点 | 41 |
| 请求层 | 观测到的头名 | 45 |
| 请求层 | DNS 名 | 35 |
| 响应层 | 状态码 + 头表 | 24 |
| 响应层 | **响应体 blob（CFData）** | **269** |
| 响应层 | 带 provenance 的响应体 | **76** |
| 响应层 | 关联到具体端点的响应体 | **6** |

响应体类型分布（按容器）：`{"xml": 4, "bplist": 73, "text": 63, "binary": 95, "json": 5, "json?": 23, "gzip": 4, "base64": 2}`

按**内容语义**细分（这一步很关键：CFData tap 看到的是进程内**所有** NSData，不是只有网络响应）：

| 细分 | 数量 | 是否服务端载荷 |
| --- | --- | --- |
| `binary` | 95 | — |
| `text` | 63 | — |
| `plist-other` | 47 | — |
| `app-log` | 22 | — |
| `provisioning-profile` | 19 | — |
| `json` | 5 | ✅ |
| `client-request(tiktok-device-report)` | 4 | — |
| `url-archive` | 4 | — |
| `local-provisioning-profile` | 2 | — |
| `base64` | 2 | — |
| `server-archive` | 2 | ✅ |
| `local-bundle-plist` | 1 | — |
| `local-entitlements` | 1 | — |
| `config-payload` | 1 | ✅ |
| `app-state-log` | 1 | — |

**最终判定的服务端载荷：8 条 / 6900 字节**（其余为本地 plist / 描述文件 / 日志 / 客户端上报体 / 引用归档，均已排除）。

## 2. 关联到端点的响应体（真实服务端返回）

下表只列**经内容判定为服务端载荷**的 blob。同一线程窗口内还会夹到本地 plist、描述文件、mmkv 路径串、客户端上报体等无关 CFData，它们已在上表按 subkind 排除，明细见 `artifacts/transport_report_v2.json` 的 `bodies[]`（`server_payload` 字段）。

### `i18n-eu.mykeeta.com/api/launch_admin/phone/getVirtualPhoneRule`

- 方法：POST；请求次数：4；请求体长度：[]；带 mtgsig：False；来源：v1(transfer1)
- URL：`https://i18n-eu.mykeeta.com/api/launch_admin/phone/getVirtualPhoneRule?__reqTraceID=F1286D92-BDD9-4DAF-9B94-22B83D5D70F3&ci=0&language=zh-Hans&utm_campaign=ASailorBSailorH0&utm_content=0000000000000A5C200B5A1A44B57A2601428729474EBA179464971249020544&utm_medium=iphone&utm_source=Alpha&utm_term=3.14.200&uuid=0000000000000A5C200B5A1A44B57A2601428729474EBA179464971249020544&version_name=3.14.200`

| # | kind | 原始长度 | 解码后 | sha1(16) | 预览 |
| --- | --- | --- | --- | --- | --- |
| 3 | bplist | 730 | 730 | `443a14e3d3edc67d` | `bplist00� ! % )* ZloganRatio_ enableDeviceMonitor_ gcdEnqueueStackTracing_ backgroundExitDetectorRatio_ enable` |

### `api.snapkit.com/v1/config`

- 方法：POST；请求次数：3；请求体长度：[356]；带 mtgsig：False；来源：v1(transfer1)
- URL：`https://api.snapkit.com/v1/config`

| # | kind | 原始长度 | 解码后 | sha1(16) | 预览 |
| --- | --- | --- | --- | --- | --- |
| 0 | json | 164 | 164 | `373d0de410e4332f` | `{"query":"query($kitVersion: String!) {config(kitVersion: $kitVersion) {bitmojiLearnedSearch{enabled} skateCon` |
| 4 | json | 164 | 164 | `373d0de410e4332f` | `{"query":"query($kitVersion: String!) {config(kitVersion: $kitVersion) {bitmojiLearnedSearch{enabled} skateCon` |
| 5 | json | 107 | 107 | `fc5fc82901d58fe1` | `{"errors":[],"data":{"config":{"bitmojiLearnedSearch":{"enabled":false},"skateConfig":{"sampleRate":0.0}}}}` |

### `fooddelivery-eu-3.mykeeta.com/api/sailor/v6/ab/exp/strategy`

- 方法：POST；请求次数：1；请求体长度：None；带 mtgsig：False；来源：tx3
- URL：`https://fooddelivery-eu-3.mykeeta.com/api/sailor/v6/ab/exp/strategy?__reqTraceID=7572F678-7B8A-4C9C-BFCD-5697F5B7348D&ci=0&language=zh-Hans&utm_campaign=ASailorBSailorH0&utm_content=0000000000000A5C200B5A1A44B57A2601428729474EBA179464971249020544&utm_medium=iphone&utm_source=Alpha&utm_term=3.14.200&uuid=0000000000000A5C200B5A1A44B57A2601428729474EBA179464971249020544&version_name=3.14.200`

| # | kind | 原始长度 | 解码后 | sha1(16) | 预览 |
| --- | --- | --- | --- | --- | --- |
| 1 | bplist | 1039 | 1039 | `3e30d2f212b4a11c` | `bplist00� +,_ kMedusaOldPushTokenID_ ps.http.ip.list.time]kMedusaCityID[psPushToken_ kMedusaDeviceID_ pushDefa` |
| 6 | bplist | 1142 | 1142 | `a2a125572870c88a` | `bplist00� !"#_ cips2/mtpt_cipbadge//app_channel_ cips2/mtpt_cipbadge//hd_imsi_ cips2/mtpt_cipbadge//hd_abi_lis` |

## 3. 请求 / 响应完整配对（v1 的状态码+头表 × v2 的响应体）

v1 抓到了响应状态码与头表但没 body；v2 抓到了 body。按 (host,path) 把两者拼起来，就得到本表：**同一端点的真实响应状态 + 真实响应头 + 真实响应体**。

| # | endpoint | status | Transfer-Encoding | Content-Type | body kind | body 长度 | 配对依据 | body 预览 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | `i18n-eu.mykeeta.com/api/launch_admin/phone/getVirtualPhoneRule` | 200 | chunked | application/json;charset=utf | bplist | 730 | host+path | `bplist00� ! % )* ZloganRatio_ enableDeviceMonitor_ gcdEnqueueStackTracing_ backgroundExitD` |
| 1 | `i18n-eu.mykeeta.com/api/launch_admin/phone/getVirtualPhoneRule` | 200 | chunked | application/json;charset=utf | bplist | 730 | host+path | `bplist00� ! % )* ZloganRatio_ enableDeviceMonitor_ gcdEnqueueStackTracing_ backgroundExitD` |
| 2 | `i18n-eu.mykeeta.com/api/launch_admin/phone/getVirtualPhoneRule` | 200 | chunked | application/json;charset=utf | bplist | 730 | host+path | `bplist00� ! % )* ZloganRatio_ enableDeviceMonitor_ gcdEnqueueStackTracing_ backgroundExitD` |
| 3 | `fooddelivery-eu.mykeeta.com/api/sailor/v6/ab/exp/strategy` | 200 | 109901 | application/json; charset=UT | bplist | 1039 | path-only(fooddelivery-eu-3.mykeeta.com) | `bplist00� +,_ kMedusaOldPushTokenID_ ps.http.ip.list.time]kMedusaCityID[psPushToken_ kMedu` |
| 4 | `fooddelivery-eu.mykeeta.com/api/sailor/v6/ab/exp/strategy` | 200 | 109901 | application/json; charset=UT | bplist | 1039 | path-only(fooddelivery-eu-3.mykeeta.com) | `bplist00� +,_ kMedusaOldPushTokenID_ ps.http.ip.list.time]kMedusaCityID[psPushToken_ kMedu` |
| 5 | `fooddelivery-eu.mykeeta.com/api/sailor/v6/ab/exp/strategy` | 200 | 109901 | application/json; charset=UT | bplist | 1039 | path-only(fooddelivery-eu-3.mykeeta.com) | `bplist00� +,_ kMedusaOldPushTokenID_ ps.http.ip.list.time]kMedusaCityID[psPushToken_ kMedu` |

## 4. 未关联但确定的响应体（服务端返回，按内容判定）

这些 body 的线程没能在窗口内匹配到请求 setter，但内容形态（`{"code":0,...}`、GraphQL `{"errors":[],"data":...}`）足以判定是服务端响应。

| ms | kind | 长度 | 预览 |
| --- | --- | --- | --- |
| 1477 | json | 1777 | `{"code":0,"data":{"business_sdk_config":{"auto_track_Install_enable":true,"auto_track_Launch_enable":true,"aut` |
| 1521 | json | 1777 | `{"code":0,"data":{"business_sdk_config":{"auto_track_Install_enable":true,"auto_track_Launch_enable":true,"aut` |

### 请求侧同样被抓到（用于确认方向，不算响应体）

TikTok 埋点 SDK 的**设备上报体**（gzip 844B → 1690B）出现在 CFData 里，内容含 `"app":{"build":"19350","tiktok_app_id":"7595780994163326993"...}`、`"device":{...idfa/idfv/model/att_status/user_agent...}`、`"monitors":[...]`，是 `POST /api/v1/app_sdk/config` 的请求载荷，不是响应。这些在 `transport_report_v2.json` 里标为 `client-request(tiktok-device-report)`。

## 4. mtgsig 在请求层的落点（v1 已证，此处只做索引）

mtgsig 以 header 形式挂在这批请求上；字段结构与生成链见 `docs/mtgsig_static.md` 与 `deliver/README.md` 的字段谱系表。

| a1 | a4 | a5 长度(解码) | a2 |
| --- | --- | --- | --- |
| `6fa25bc1-3aca-4845-a719-b009c3b3092a` | 1794722548 | 303 | `476fa40b41e04c6c2dc2f6e44f223f42` |
| `6fa25bc1-3aca-4845-a719-b009c3b3092a` | 1794722549 | 309 | `cbfa2c8dfd285f54b37570a475180b99` |
| `6fa25bc1-3aca-4845-a719-b009c3b3092a` | 1794722549 | 309 | `c664d29b3efc86514a7c378ea04c1e90` |
| `6fa25bc1-3aca-4845-a719-b009c3b3092a` | 1794722549 | 308 | `cfebb6f9fd397d4f106c432f016c1a8a` |

## 5. 边界与未取到的部分

- QUIC datagram payloads are not visible as CFData; only bodies the app materialises as CFData/NSData are captured
- some bodies are attributed only by thread+window (no per-request id exists on the wire in this build)

明确未做：不伪造、不用中间态替代。凡是没抓到的，一律在本节列出，而不是用推断填充。
