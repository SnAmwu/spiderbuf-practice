# 登录 / 短信验证码链路 — 动态抓包分析

日期：2026-10-28
方式：attach 到运行中的 `me.yidui`（pid 31571），不 spawn、不切前台
窗口：请求 900s，实际操作集中在 **t=1.0–28.2s**
证据：`capture/login_capture_run1/`（352 事件 / 204 blob）

> ⚠️ 原始抓包含手机号与验证码明文，仅存本地。本文档中的 PII 已脱敏。

---

## 1. 覆盖层

| 层 | 观察点 | 本次命中 |
|---|---|---|
| L1 DNS | `getaddrinfo` / `res_send` / `res_search` | 26 条 |
| L2 BSD socket | `socket` / `connect` / `send` / `recv` / `write` / `read` | 5 sock + 4 conn + 8 tcpio |
| L2.5 Network.framework | `nw_connection_create` / `start` | 23 条 |
| L3 TLS 明文 | 系统 `libboringssl` `SSL_write` / `SSL_read` | **136 条**（14 个请求） |
| 请求头 | `setValue:forHTTPHeaderField:` | **65 条** |
| 密码学原语 | `CCCrypt` / `CCHmac` / `SecKey*` | 8 条 |

---

## 2. 时间线

```
t=12.46 / 12.57  POST data.520yidui.com/recom/report/simple       (埋点)
t=17.59          POST api.520yidui.com/v3/logouts/logout_status
t=17.75          PUT  api.520yidui.com/v3/auths/send_captcha      ← 发验证码
t=18.59          POST /recom/report/simple
t=20.01          POST a.gdt.qq.com/sdk
t=21.92          POST api.520yidui.com/v3/auths/phone_auth        ← 提交验证码
t=22.04–23.65    POST cloudauth-device.aliyuncs.com/ ×6           ← 阿里号码认证 SDK
t=28.2           之后无事件（用户操作结束）
```

---

## 3. 发验证码 `PUT /v3/auths/send_captcha`

请求头（签名相关）：

```
Apikey: 18387e27
Codetag: yidui-8.6.700
DeviceId: a2bd40bdbf9247b49b3d8147a22f5075
Noncestr: DTMhyifXUVRuDCUucrhHagmeoPLJLudY
Timestamp: 1793160433
YiDuiToken: B34C180F165DC2AD5A993038F94229F4
RcSign: 0935fb47…(320 hex)
mas: 1
Content-Type: application/x-www-form-urlencoded
```

请求体（115 B）：

```
phone_encrypted=<32 hex>&sign=<32 hex>&timestamp=1793160433.3314738
```

响应：

```http
HTTP/1.1 200 OK
x-sign-verified: false
yds: true

{"result":"success"}
```

### 3.1 `phone_encrypted` —— 字段级 AES，已逐字节验证

```
key = SHA256("AJ03lQmVmtomCfug")                # 配置表 idx0
iv  = 1e5673b2572af26a8364a50af84c7d2a          # idx2
ct  = lower(hex(AES-256-CBC(PKCS7(UTF8(手机号))))
```

实测：解密得 11 位手机号；用同一 key/iv 回加密与抓包 **完全一致**。
（此前该算法只有静态证据，本次首次拿到真实样本 → 由「实现自洽」升级为「逐字节验证」。）

### 3.2 `sign` —— 新还原

```
sign = lower_hex( md5( 明文手机号 + timestamp字符串 ) )
```

实测 `md5("<手机号>" + "1793160433.3314738")` 与抓包 `84fa97bd…` 一致。
无分隔符、无盐；timestamp 是 Swift `Date` 的描述串（带 7 位小数），与 `Timestamp` 头的整秒值不同。

---

## 4. 提交验证码 `POST /v3/auths/phone_auth`

请求体（99 B）：

```
captcha_encrypted=<32 hex>&phone_encrypted=<32 hex>
```

响应：

```http
HTTP/1.1 400 Bad Request
x-sign-verified: false
yds: true

{"code":50100,"error":"验证码错误"}
```

`captcha_encrypted` 用同一套字段加密，解密即用户输入的错误验证码。

---

## 5. 签名头观察

| 头 | 本链路表现 |
|---|---|
| `YiDuiToken` | 每请求不同（旧版 MD5 方案，已 35/35 还原） |
| `RcSign` | 两次请求值不同（`0935fb47…` vs `baaf6c34…`），与此前结论一致——明文 JSON 字段序/取值时机不同会产生不同合法密文 |
| `X-Sign-*` | **未出现**：`/v3/auths/*` 命中服务端下发的 `exempt_paths`（`~* .*auth.*`），按门控规则不加签 |
| `x-sign-verified` | 全部为 `false`（含 400 响应） |

`/v3/auths/send_captcha` 与 `/v3/auths/phone_auth` 都属豁免路径，因此本次没有新增 X-Sign 样本——与 `exempt_paths` 门控模型的预测一致（第 3 次独立验证）。

---

## 6. 附带观察：阿里号码认证 SDK

`cloudauth-device.aliyuncs.com` 共 **86 条 SSL 事件**（POST /，h2），在 `phone_auth` 之后 0.1–1.7s 内连发 6 个请求。

- 这是 FlyVerify / 号码认证 SDK 的设备信息上报，与 App 自身签名链无关。
- 服务端返回 `InitDeviceConfigResponse`（XML，`Code=200`，含加密的 `DeviceConfig` blob）。
- 说明该 SDK 在登录流程中并行工作，若要完整覆盖「登录风控」需要单独分析这条通道。

---

## 7. 结论与影响

| 项 | 状态 |
|---|---|
| 发码链路（请求→响应） | ✅ 完整 |
| 验证码失败链路（400 + 50100） | ✅ 完整 |
| 字段级 AES | ✅ **由静态推断升级为逐字节验证**（2 组真实样本） |
| `send_captcha` 的 `sign` | ✅ 新还原（md5(手机号+时间戳)） |
| X-Sign 门控模型 | ✅ 第 3 次独立验证（豁免路径不加签） |
| 号码认证 SDK 通道 | ⚠️ 仅观测到存在，未分析 |

回归向量已写入 `artifacts/login_flow_vectors.json`，测试断言加入 `scripts/test_pure_algo.py`（现 35 项）。
