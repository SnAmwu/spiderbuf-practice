# 小红书 iOS 首页数据采集 —— 加密参数分析

> 目标 App: `com.xingin.discover`（小红书 discover）· iOS 15.7.2 / iPhone 7 Plus · sign SDK v2.2.27
> 抓包手法: frida spawn + hook `NSURLSession dataTaskWithRequest:` & `NSMutableURLRequest setValue:forHTTPHeaderField:`（frida-compile + frida-objc-bridge@8.0.6 修 D-01）
> 产物: `capture/requests.jsonl`（85 个 API 请求，5 次 homefeed）

## 首页数据接口

```
GET https://rec.xiaohongshu.com/api/sns/v6/homefeed
```
URL query 关键参数：
| 参数 | 值/说明 |
|---|---|
| `num` | 20（每页 20 条笔记）|
| `oid` | `homefeed_recommend`（推荐流）|
| `refresh_type` | **2=下拉刷新 / 1=上滑加载更多** |
| `last_card_position` | 翻页游标（刷新=-1，加载更多=上次末位）|
| `trace_id` | 每次请求新 UUID |
| `known_signal` | 明文设备信号 JSON（battery/device_model/session_id/ug_user 时间戳等，非加密）|
| `client_volume` `personalization` `use_jpeg` `launch_scenario` `user_action` | 其它 |

> 相关接口：`rec.../api/sns/v6/homefeed/categories`（分类）、`edith.../api/sns/v1/note/detailfeed/preload`（详情预载）。主 API 域名 `edith.xiaohongshu.com`（业务）/ `rec.xiaohongshu.com`（推荐）/ `as.xiaohongshu.com`（注册/设备）。

## 加密/签名参数（全部在请求头）

| 头 | 形态 | 每请求变? | 性质（三分类）|
|---|---|:--:|---|
| **`x-mini-sig`** | 64 hex | ✅ 变 | **① 客户端纯算**——主请求签名（SHA256 级）|
| **`x-mini-nsig`** | 64 hex | ✅ 变 | **① 纯算**——二级签名 |
| **`x-mini-s1`** | base64 | ✅ 变 | **① 纯算**——加密载荷（AAQAAAAB.. 带版本头）|
| **`x-mini-mua`** | base64(JSON+密文) | ✅ 变 | **①**——环境包，见下 |
| **`shield`** | base64→100B（`XYAA…`，会话前84B静/后16B变）| ✅ 变 | **① XYSS 纯算**（`deviceId`+`currentToken` 为②）见 `docs/shield.md` |
| **`x-mini-gid`** | hex 56 | 固定 | **② 设备指纹**（gid，一次性采）|
| **`x-legacy-did`** | UUID | 固定 | **② 设备 id** |
| **`xy-common-params`** | 明文 kv | 半固定 | **②**——设备/App 公共参（见下）|
| `X-B3-TraceId`/`x-xray-traceid`/`trace_id` | hex/UUID | 变 | 链路追踪（客户端随机，非签名）|

### x-mini-mua 解码（base64 → JSON + 附加密文）
```json
{"a":"ECFAAF02","c":7,"i":2,"k":"340a30c9...62bdd3d","m":"1783741161264",
 "n":"7fe2a4a3d838400bae5fad0bf5ed82e1","o":"ATSc1pG7nJ9p-_m2LO4S4g","p":"i",
 "s":"5257e894...","u":"0000000009ae76e0...","v":"2.2.27"}
<后接加密二进制 blob>
```
- `a`=app_id `c`=递增计数器(1,3,7..) `m`=时间戳(ms) `n`=nonce `k/s`=hash `p`="i"(iOS) `v`="2.2.27"(sign SDK 版本) `u`=uid 态。

### xy-common-params（明文，② 设备指纹类）
```
SUE=1&app_id=ECFAAF02&build=9380855&channel=AppStore&deviceId=<UUID>&did=c521c9b5..&
gid=7c9b14ca..&platform=iOS&project_id=ECFAAF&device_model=phone&dlang=zh&...
```

## 结论 & 下一步

- **要离线生成合法 homefeed 请求，必须产出**：`x-mini-sig`/`x-mini-nsig`/`x-mini-s1`/`x-mini-mua`/`shield` 这 5 个 **① 客户端纯算** 签名（随请求变，与 URL+params+body+时间戳绑定），外加 `x-mini-gid`/`x-legacy-did`/`xy-common-params` 这些 **② 设备指纹**（一次性采）。
- **采集主战术（protocol-signature skill）**：frida RPC 把 sign SDK（x-mini 那套，v2.2.27）当 oracle 在线调用 → Python 拼 homefeed 请求 + RPC 拿签名头 → 直接采集；纯离线再砸壳静态还原 x-mini-sig 算法。
- **砸壳**（cryptid=1）：静态定位 x-mini-sig 生成函数用。

---

## 静态分析进展(砸壳后)

- 二进制:`ipa/discover.decrypted`(397MB thin ARM64,cryptid 已 patch=0;原加密区仅 4096B）。
- **sign SDK 身份 = 小红书自研 "tihalo"(TI)安全 SDK**:字符串区 0x15426000~0x1542c000 含 `com.xiaohongshu.tihalo`、`TITrackerV2`、`verifyRequestHeader`、`x-mini-mua`、base64url 表、`did/gid/magic/t_data` 等输入字段。
- **shield = `XYSSHandle`（业务盾）**：`setup(app,build,deviceId)` + `currentToken`→`reqAuthority`；已本地纯算（`scripts/shield_crypto.py`）。Turing/`getDFP` 是另一条设备指纹线，勿与 HTTP `shield` 头混为一谈。
- **App Attest**(`DCAppAttestService`/`tiny_app_attest_key_id`）：用于设备注册(`as.xiaohongshu.com/api/v1/register/ios`)= ③ 一次性 token,**非每请求硬件墙**（x-mini-s1 是软件加密载荷,版本头 `00 04 ..`，非 CBOR App Attest）→ 未撞 §6 真止损。
- **难点**:tihalo 函数**符号全剥离 + 白盒实现**（x-mini-sig 非 CommonCrypto，自研 hash）。定位 sign 函数需 IDA xref `x-mini-mua`/`verifyRequestHeader` 字符串，或单次 frida attach backtrace（风控敏感，禁高频 spawn）。

## 止损/风控记录
- **实测触发 XHS 风控**：数分钟内 spawn/kill 8 次 → App 停发正常 feed（S-05 印证）。后续动态一律**单次 attach 运行中实例**，不再 spawn。
