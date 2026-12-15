# 纯协议客户端（proto_client）— 无真机 / 无浏览器

目标：完全离线生成新设备身份与全部签名，直接与 `api.520yidui.com` 交互，完成注册与登录。

代码：`scripts/proto_client.py`

---

## 1. 组成

| 模块 | 内容 | 证据 |
|---|---|---|
| 设备画像 | `device_id`(32hex) / `sdk_device_id`(UUID) / `idfv`(UUID) / brand / os / network / imei / lon / lat | 每次 `uuid4()` 全新生成 |
| 密钥协商 | RSA-2048 + ENC 容器（RSA-OAEP-SHA256 + AES-256-GCM） | 服务端 200 并回传可解密的 `data.key` |
| RcSign | AES-256-CBC(PKCS7(设备 JSON))，key=SHA256(idx1)、iv=idx2 | 8/8 逐字节 |
| YiDuiToken | 8 键 canonical + rotate(ts%77) + (Σnonce%5)+1 轮 MD5，盐 idx5 | 35/35 |
| X-Sign | HMAC-SHA256(secret, 11 段 canonical)，空值头剔除 | **2/2 逐字节** |
| 字段加密 | phone_encrypted / captcha_encrypted，key=SHA256(idx0)、iv=idx2 | 2 组真实样本逐字节 |
| send_captcha sign | `md5(手机号 + Swift Date 串)` | 1/1 |
| 传输 | `curl_cffi` `impersonate=safari15_5` + `ja3=JA3_IOS15` + `default_headers=False` + `http_version=V1_1` | JA3/JA4/ALPN 与真机全等，见 §3 |
| 头构造 | 按 `login_capture_run1` 原始顺序与大小写逐项复刻（20 项 + X-Sign 5 项） | 见 §4 |

---

## 2. 已验证

| 步骤 | 结果 | 说明 |
|---|---|---|
| `GET /v3/config/static` | **200**，447,197 B 真实配置 | 全新虚构设备，证明 TLS 指纹 + 头集合 + `YiDuiToken` + `RcSign` 被接受 |
| `POST /api/v1/signature/key` | **200**，`key_version=v2`，本地 RSA 私钥解出 `secret`（28B） | **纯算密钥协商**：ENC 容器 + RSA-OAEP + AES-GCM 全部本地生成 |
| `POST /v2/devices` | **200** `{"result":"success"}` | 带 `X-Sign-*`（非豁免路径），头顺序与真机一致 |
| `PUT /v3/auths/send_captcha` | **200** `{"result":"success"}` | 真实下发短信 |
| `POST /v3/auths/phone_auth` | **200** `{auth_id, nickname, female_nickname}` | 未注册号返回注册票据 + 随机昵称建议 |
| `POST /v3/members_new/create` | **200** `{id, member_id, token, ...}` | 建号；`token` 是下一步 login 的 `code` |
| `POST /v3/login` | **200** `{"token":"eyJ..."}` | JWT，内含 `id`/`ydid`/`expire_at` |
| `GET /v3/members/mine` | **200**，`is_risk:false` | 登录态 + 风控判据 |

### 2.1 密钥协商（`--keyx`）

```
客户端: RSA-2048 keypair → SPKI PEM(451B)
ENC  = "ENC:" + b64( RSA-OAEP-SHA256(32B AES key) 256 ‖ nonce12 ‖ AES-256-GCM(PEM) 451 ‖ tag16 )   # 735B
服务端: 返回 data.key(256B) = RSA-PKCS1v1.5(客户端公钥, secret)
客户端: 私钥解出 secret  →  用于 X-Sign 的 HMAC key
```

实测对任意新设备返回固定 `secret = demo-secret-key-v2-32bytes!!`，并带回 `domains`(17) / `exempt_paths`(31) / `expire_at`。

### 2.2 X-Sign 头

非豁免路径自动附加 5 个头（`X-Sign-Signature / Ts / Nonce / SDK-Version / Key-Version`），
按抓包顺序插在 `DeviceToken`、`MemberId`、`RcSign` 之后，规范串规则与 `DELIVERY_FINAL` §2 一致。

### 2.3 注册 / 登录链（真机抓包 `capture/login_capture_run2`）

```
PUT  /v3/auths/send_captcha     phone_encrypted, sign, timestamp
POST /v3/auths/phone_auth       captcha_encrypted, phone_encrypted
     → {auth_id, nickname, female_nickname}          # 未注册号：票据 + 昵称建议
POST /v3/members_new/create     api_key, app_create, auth_id, channel_key,
                                devicetoken, education,
                                member[birthday], member[location_id],
                                member[nickname], member[sex]
     → {id, member_id, token, unionid, sex, ...}     # token = 下一步 code
POST /v3/login                  code=<create.token>, id=<create.id>,
                                info[device_id], info[mac]
     → {"token": "<JWT>"}
GET  /v3/members/mine           Authorization: <JWT>
     → {"is_risk": false, ...}                       # 风控判据
```

- `is_risk` 只在 `/v3/members/mine` 出现（`members_new/create` 响应里没有），`false` = 通过。
- **`/v3/login` 必须换两次**：同一个 `code` 第 1 次换得 `platform=0`，第 2 次起得 `platform=2`。
  两次请求体**字节完全相同**，`platform` 由服务端按「该 code 第几次被消费」决定。
  真机连换两次且**从不使用** `platform=0` 的 token——抓包里 115 个带 `Authorization`
  的业务请求全部是 `platform=2`。客户端 `token_login()` 已按此实现：拿到 0 就再换一次。
- 已注册账号再次 `phone_auth` 若直接返回 `id` + `token`，可跳过 create 直接 `/v3/login`；
  客户端 `--auto-login` 已按此分支处理。
- `devicetoken` 在真机上是 NORI SDK 产出的 556B token（`NORID.1#<appkey>-h-<ts>-<32hex>#<428B>#4#I4#<32hex>`，
  同时作为 `DeviceToken` 头）。**实测纯协议端传空串即可建号**（2026-10-28，新号 `138****0001`）：
  `create` 返回 200，`is_risk=false`，说明阿里云设备指纹**不是注册必需项**。
- `Memberid` 头真机填的是 **`account_id`（32hex）**，不是数字 `member_id`；`member_id` 只是业务字段。
- 真机不同请求的头顺序并不固定（Swift Dictionary 序），服务端不依赖该顺序。

### 2.4 批量

`scripts/batch_register.py`：每轮 `Profile.new()` 生成全新 `device_id`/`sdk_device_id`/`idfv`，
并按池轮换 `Brand`/`OsVersion`，跑完整链后记录 `is_risk`。每台设备状态单独落盘可复用。

```bash
python batch_register.py --phones 13800000001,13800000002 --send-only   # 先发码
python batch_register.py --phones 13800000001,13800000002 --codes 1111,2222
```

结果写 `artifacts/batch/<run_id>/result.jsonl`（每台一行，含每步 HTTP 与 `is_risk`）。

### 2.5 埋点上报（已接入）

`scripts/telemetry.py` 复刻真机两层埋点，**失败只吞不抛**，不影响注册主链：

| 层 | 端点 | 触发时机 | 实测 |
|---|---|---|---|
| 神策 | `POST sc-sa.miliantech.com/sa?project=yd_production` | 发码前 2 条页面/点击；建号后含 `$SignUp` | **200** |
| 业务 | `POST data.520yidui.com/recom/report/simple` | 发码前 1 条页面停留 | **200** |

协议：`crc=<int>&gzip=1&data_list=<urlencode(base64(gzip(json_array)))>`。
`crc` 仍未还原（`zlib.crc32`/`adler32`/`crc32c` 全不匹配），当前按 `zlib.crc32(gzip)` 发，
服务端未校验即入库。`$SignUp` 的 `distinct_id`/`login_id` = `account_id`，`type=track_signup`。

### 2.6 阿里云设备指纹（协议已还原，签名待 secret）

`scripts/aliyun_fingerprint.py`。真机 `cloudauth-device.aliyuncs.com` 的 17 个参数、
NORI `Data` 结构（`NORID.1#<appkey>-h-<ts>-<32hex>#<428B>#4#I4#<32hex>`）、以及服务端行为都已实测：

| 行为 | 结论 |
|---|---|
| 未签名 | `402 no permission` |
| 签名错 | `401 signature is not matched` |
| 改 `TimestampKeep` | 仍过签名 → **不参与签名** |
| 改 `SignatureNonce` | `401` → **参与签名** |
| 同 nonce 重放 | `400 Invoke duplicate` → nonce 全局去重 |

⇒ 每次请求必须用 secret 重算签名。**secret 不在二进制明文里**（12 万可打印串穷举全不中），
只在运行时由 `MLDeviceToken`/`MLEncryption` 持有。用 `scripts/cchmac_probe.py` 在真机
冷启动时 hook `CCHmac` 取出（工具已就绪，需 App 处于活跃态）。

`AliyunFingerprint.available()` 为 False 时调用方跳过指纹上报。

**实测结论（2026-10-28，新号 138****0001）：完全不发指纹也能建号成功**
（`members_new/create` 200，`devicetoken` 传空，`is_risk=false`）。所以阿里云指纹是
「有则更真、无也能过」的项，不阻塞批量注册。secret 仍可后续用 `cchmac_probe.py`
在真机提交验证码后抓取（cloudauth 在 `phone_auth` 之后触发）。

---

## 3. 传输层对齐

真机样本：`artifacts/hello1.pcap`（iPhone 7 Plus / iOS 15.8.8，SNI=`api.520yidui.com`，连抓 5 个 ClientHello）。

| 项 | 真机 | 客户端 |
|---|---|---|
| TLS | CFNetwork / BoringSSL | curl_cffi `safari15_5` + `ja3=JA3_IOS15` |
| JA3 | `b76d503360ae441d410a85a7f8d648ab` | **相同**（`test_tls_fingerprint.py` 回环对拍） |
| JA4 | `t13d1314h1_f57a46bbacb6_14788d8d241b` | **相同** |
| ALPN | `http/1.1`（api.520yidui.com） | `CURL_HTTP_VERSION_1_1`，同为 `http/1.1` |
| UA（业务接口） | `Mozilla/5.0 (iPhone; CPU iPhone OS 15_8_8 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 Yidui-ios` | 相同 |
| UA（signature/key） | `Idui/3 CFNetwork/1335.0.3.4 Darwin/21.6.0` | 相同（`UA_CFN`） |
| Accept-Encoding | `br;q=1.0, gzip;q=0.9, deflate;q=0.8` | 相同（brotli 已装） |
| Cookie | 服务端下发 `acw_tc`，后续带回 | Session 自动保持 |

`safari15_5` 默认与真机只差两处：cipher 列表尾部多 7 个老套件
（`0x009c/0x009d/0x002f/0x0035/0xc008/0xc012/0x000a`）、ALPN 多一个 `h2`。
`JA3_IOS15` 去掉多余套件，`http_version=V1_1` 去掉 `h2`；扩展列表（含双 GREASE 与
padding）、曲线 `29-23-24-25`、签名算法（`0x0805` 重复两次）本来就与真机一致。

---

## 4. 请求头顺序（复刻自抓包）

```
Apikey, Caid, mas, User-Agent, Codetag, DeviceToken, [Cookie],
Brand, Channel, VersionName, Memberid, YiDuiToken, RcSign,
DeviceId, Noncestr, Connection, Timestamp, Authorization,
Accept-Language, WifiName, OsVersion, Accept, [Content-Type], Wifimac, Accept-Encoding
```
`Host` 与 `Content-Length` 由 curl 自动生成。

---

## 5. 用法

```bash
# 连通性自检（只读）
.venv/Scripts/python.exe projects/yidui/scripts/proto_client.py --smoke --verbose

# 新设备注册
.venv/Scripts/python.exe projects/yidui/scripts/proto_client.py --register

# 发验证码（会真实下发短信）
.venv/Scripts/python.exe projects/yidui/scripts/proto_client.py --send 138xxxxxxxx

# 提交验证码（首次成功 = 注册并登录）
.venv/Scripts/python.exe projects/yidui/scripts/proto_client.py --login 138xxxxxxxx 123456
```

`--profile-out file.json` 可保存本次设备画像，便于复现同一设备。

---

## 6. 前置埋点 / 风控

| 项 | 现状 |
|---|---|
| `data.520yidui.com/stats/events`、神策 `sc-sa`、火山 APM | 真机启动时会上报；客户端目前**未发送**，注册与配置接口均已被接受 |
| 是否服务端强制 | 未测（需在登录链路上做对照；受同字节 ≤3 次预算约束） |
| 号码认证 SDK（cloudauth） | 只在真机登录流程出现，属独立通道，未纳入 |
| 本地风控门控 | 无（MLSign 簇零风险原语）；调试态会降级签名常量 |

---

## 7. 请求预算记录

| 请求 | 次数 | 备注 |
|---|---|---|
| `/v3/config/static` | 1 | 只读自检 |
| `/v2/devices` | 1 | 新设备注册，返回 success |
| `send_captcha` / `phone_auth` | 0 | 待手机号 |
