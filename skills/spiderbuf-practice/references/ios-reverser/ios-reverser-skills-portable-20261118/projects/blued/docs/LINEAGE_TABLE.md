# Blued iOS 注册链 — 字段谱系表（交付必需，四列零空洞）

> 来源四分类：**①静态常量** / **②本地生成** / **③服务端下发** / **④派生**
> 证据锚点：`artifacts/fc5.json`（真机 46 条 REQ）、`artifacts/profile_guide.json`、`_selftest_*`、实测 HTTP 响应

## A. 请求头（历史口径：7.48.8 真机 9 个，无 x-bcsign）

> ⚠️ 本节只适用于 7.48.8（`artifacts/fc5.json`，2026-11-05）。**7.51.1 起业务端点变 14 头、新增 `x-bcsign-timestamp`/`x-bcsign-signature`/`traceparent`，`/passport/device` 单独 6 头 —— 见 A2。**

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| `Accept-Language` | ①静态 | 常量 `zh-CN` | 全请求固定 | 抓包 46/46 一致 |
| `Channel` | ①静态 | 常量 `a0001i` | 全请求固定；与 body.channel 同值 | 抓包 46/46 一致 |
| `Content-Type` | ①静态 | 常量 `application/json` | 全请求固定 | 抓包一致 |
| `ua` | ①静态 | 固定短 UA（OS 16_5 伪装） | 全请求固定 | 抓包 46/46 一致 |
| `User-Agent` | ④派生 | `Mozilla/5.0 (iPhone; iOS {os}; Scale/3.00; CPU iPhone OS 16_5 like Mac OS X) iOS/{build}_{ver}_8022_2421 (US/Pacific) ... app/7`；实测 os=15.8.8 build=080847 ver=8.84.7 | 版本升级需同步 | 抓包逐字节一致 |
| `Host` | ④派生 | 从 URL 取 | 每请求 | HTTP 库自动生成 |
| `Authorization` | ④派生 | 未登录 `Basic base64("0:0")`；登录态 `Basic base64(uid:session_auth_token)` | 会话级 | 真机未登录态实测 `Basic Og==` |
| `Referer` | ④派生 | 通常= 自身 URL；`/users/` → `https://argo.blued.cn/users/?http_method_override=PUT` | 每请求 | 抓包 per-endpoint 提取 |
| `Accept-Encoding` | ①静态 | `br, gzip, deflate`（本地无 brotli 时降级 `gzip, deflate`） | 全请求固定 | 抓包一致 |

## A2. 请求头（7.51.1 真机实测，2026-11-06 09:38/09:55–09:58，来源：设备 Cache.db 归档 + 越狱机/干净机代理抓包）

**业务端点 14 头**（identify `/passport/3rd/message/auth`、`reg-pre`、`users/tags`、`register_profile_guide` 同构）：

| 字段 | 来源 | 实测值 / 生成算法 | 验证 |
|---|---|---|---|
| `Content-Type` | ①静态 | `application/json` | 4 端点 4/4 |
| `Authorization` | ④派生 | 未登录 `Basic Og==` | 4 端点 4/4 |
| `x-bcsign-timestamp` | ②本地生成 | unix 秒（identify 1793959068、guide 1793959076、tags 1793959077、reg-pre 1793959093） | 4 样本 |
| `x-bcsign-signature` | **未还原** | base64(`v1:<64hex>:300`)；样本 `v1:746d94db…:300`、`v1:79326c3a…:300`、`v1:aeb4222d…:300`、`v1:ec9eeb76…:300` | 4 样本，可离线反推候选 |
| `Channel` | ①静态 | `a0001i` | 4/4 |
| `Accept` | ①静态 | `*/*` | 4/4 |
| `Host` | ④派生 | 由 URL（guide 走原始 IP 但 Host=moments.irisgw.cn） | 4/4 |
| `Accept-Encoding` | ①静态 | `br, gzip, deflate` | 4/4 |
| `Accept-Language` | ①静态 | `zh-CN` | 4/4 |
| `Content-Length` | ④派生 | body 长度（identify 661、reg-pre 405） | 4/4 |
| `User-Agent` | ④派生 | 全 UA，派生串 **`iOS/010157_1.15.7_8022_2421`**（release=0） | 越狱 15.8.8 与干净 16.7.16 两端一致 |
| `Referer` | ④派生 | 自身 URL | 4/4 |
| `ua` | ①静态 | 短 UA（`…Mobile/15E148`） | 4/4 |
| `traceparent` | ②本地生成 | `00-<32hex>-<16hex>-01`，每请求随机；样本 `00-7c874a80dc3eaf53b09b60b47a843cc8-5867f52c94832f88-01` | 4 样本，格式固定 |

**`/passport/device` 专用 6 头**（entry 20，宿主 `argo.blued.cn`，body 14974B rH）：
`Accept: */*`、`Content-Type: application/json`、`User-Agent: …iOS/110157_1.15.7_8022_2421…`（**release=1**）、`Content-Length`、`Accept-Language: zh-CN,zh-Hans;q=0.9`、`Accept-Encoding: gzip, deflate, br`；**无 Authorization / Channel / ua / Referer / x-bcsign / traceparent**。

**数美端点 5 头**：`Accept: */*`、`Content-Type: application/octet-stream`、`Content-Length`、`Accept-Language: zh-CN,zh-Hans;q=0.9`、`Accept-Encoding: gzip, deflate`。

> 客户端实现：`reg_v2._headers` 现默认发 10 头（上表去掉 `x-bcsign-*` 两枚后 + `Accept`/`traceparent`）；`x-bcsign` 未还原，默认缺席（`BLUED_BCSIGN=1` 时 `bcsign_headers()` 直接 `NotImplementedError`，禁止占位伪装）。`register_offline.device_headers()` 发 /passport/device 的 6 头。

## B. 设备三件套

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| `boxid`（数美） | ③服务端下发 | ① 合成 78-key inner（`vendor/bluedproto/data/smsdk_inner2.json`）+ `mutate_inner` 每号重写 30+ 字段；② `data=AES-256-CBC(MD5(key16), IV=0102030405060708, raw-deflate(inner))`；③ `ep=RSA-OAEP-SHA256(cert,key16)`、`tn=RSA-OAEP-SHA256(cert,MD5(inner))`；④ `POST fp-it.fengkongcloud.com/deviceprofile/v4` → `code 1100` + `detail.deviceId` → 前缀 `B` | 设备级，永久；每号必须新签 | 实测 89 字符 `BBBtAA7...`，HTTP 200 / code 1100 |
| `bld_did_enc`（dna） | ③服务端下发 | `POST /passport/device`（WB-AES `3w/df0b` 信封）→ 响应 `data[0].device_id` | 设备级，永久；换号需换 | 实测 88 字符 `3wt+upZ...`，`check=0` |
| `dev_id` | ②本地生成 | `MD5(uuid‖K) ‖ MD5(m1‖K)`，K=`base64decode("hTFBGbJ1w2kD9W3S9a6QAA==")`，uuid 每次随机 | 每安装一次 | `register_offline._selftest_a2` |
| `smid` | ①静态 | 空字符串 `""`（iOS 注册链不发 smid；真机 46 条 REQ 中 body 内 smid 恒空） | 恒定 | 抓包比对 |
| `oaid` | ①静态 | 空（iOS 无 OAID） | 恒定 | 抓包比对 |
| `mac` / `imei` | ①静态 | `mac="02:00:00:00:00:00"`、`imei=""`（iOS 无权限） | 恒定 | 抓包比对 |

## C. auth 请求体（`/passport/3rd/message/auth`）

| 字段 | 来源 | 生成算法 | 生命周期 | 单变量验证 |
|---|---|---|---|---|
| `identity` | ④派生 | `"+86-" + phone` | 每号 | 抓包 |
| `type` | ①静态 | `mobile` | 恒定 | 抓包 |
| `stage` | ①静态 | `identify` / `verify` | 每阶段 | 实测两种 stage 均 code 200 / 业务码 |
| `captcha` | ①静态 | `""`（真机注册链无验证码，数美滑块 `/ca/v2/fverify` 0 命中） | 恒定 | 37 次 deviceprofile/cloudconf 对比，captcha 请求 0 条 |
| `authcode` | 用户输入 | 短信码 6 位 | 一次性，5 分钟 | 过期返回 4036001 |
| `bcencode_client_pk` | ②本地生成 | secp256k1 公钥 **PEM 文本**（`serialization.Encoding.PEM + SubjectPublicKeyInfo`） | 每号一对 | 安卓 `new_client_keypair()` 同构；服务端不校验其内容形态（verify 返回业务码而非 400） |
| `multiple_account` | ①静态 | `"0"` | 恒定 | 抓包 |

## D. 业务信封（`{"_": "3w..."}`）

| 项 | 来源 | 算法 | 生命周期 | 验证 |
|---|---|---|---|---|
| 信封 magic | ①静态 | `df0b`（base64 → `3w`） | 恒定 | 自检 `magic==df0b` |
| 布局 | ①静态 | `hex = df0b ‖ ct_hex[:13] ‖ iv_hex ‖ ct_hex[13:]` | 恒定 | EK1 加密 → 服务端 200；DK1 解响应成功 |
| 加密算法 | ①静态 | 白盒 AES-CBC（T-table 查表，`vendor/bluedproto/data/wb_tables.bin` 401408B，偏移 t0e@0/t0d@0x31000） | 恒定 | `envelope.selftest` ORACLE 对拍 |
| `EK1`（上行 key） | ①静态 | 360-hex `9858c9984d145e76...`；`rk[i]=key[i+4]^key[(i+4)%3]`，`algo=key[0]^key[3]` | 恒定 | `/passport/name` 实测 200 + `{"ret":"available"}` |
| `DK1`（下行 key） | ①静态 | 360-hex `2890c029740dd329...`，同上派生 | 恒定 | 响应解密得 `{"message":"","ret":"available"}` |
| `IV` | ②本地生成 | 16B `os.urandom` | 每请求 | 两次请求 IV 不同、服务端均接受 |

> 未解：真机 iOS 信封用本表 4 把 key × 72 半字节位置 × 双方向暴力解密 **0 命中** → iOS 的 key/表与安卓不同（`reg_v2` 用 EK1 已实测被服务端接受，属可用形态而非逐字节等同真机）。

## E. `session_auth_token`（登录态 Authorization）

| 字段 | 来源 | 算法 | 生命周期 | 验证 |
|---|---|---|---|---|
| token 密文 | ②本地生成 | `AES-128-CBC(key=base64decode("VlEc5qsEDXWChrWJ0AzMXQ=="), IV=随机16B, PKCS7)` → `df0b` nibble-13 帧 → base64 | 每请求 IV 新 | 自检 `aes_crypto_e` 输出以 `3w` 开头 |

## F. name / reg-pre / binding / users

| 字段 | 来源 | 算法 | 生命周期 | 验证 |
|---|---|---|---|---|
| `name`（nick） | ②本地生成 | 词池随机（8 词） | 每号 | `/passport/name` 200 + `ret=available` |
| `height`/`weight`/`role` | ②本地生成 | `177`/`60`/`-1` | 每号 | reg-pre/binding 接受 |
| `birthday` | ②本地生成 | reg-pre/binding：时间戳 or `YYYY-MM-DD`；`/users/` 实测真机用 **`YYYY-MM-DD`** | 每号 | 真机 `/users/` body 明文实录 |
| `tags` | ①静态 | `1_2,2_3,2_12,5_1,5_2,5_3,6_1_5,6_1_9,6_3_6`（真机实录值，`GET /users/tags` 校验 id 合法） | 每号 | 真机 body + tags 接口 200 |
| `headerPath` | ③服务端下发 | `GET /blued/api/noauth/register_profile_guide` → `data[0].register_profile_default_avatar.pic_1_5` | 每次注册 | 真机用的 `.../455631/tag5!Head.jpg` 与服务端下发**完全一致** |
| `new_user_update_profile` | ①静态 | **数字 `1`**（不是字符串） | 恒定 | 真机 `/users/` body 明文实录 |
| `token`（body 内） | ③服务端下发 | verify 响应的 `data[0]._` 解密后 `token` | 一次性注册令牌 | binding 使用，过期 4036400 |
| `uid` | ③服务端下发 | 同上 | 永久 | verify/binding 返回 |
| `avatar` | ③服务端下发 | reg-pre 用空串（真机第 1 次 reg-pre body 最短，不含头像） | — | 真机 body 长度递增序列 |

## G. 端点与方法（真机实录）

| 序 | 方法 | URL | 加密 | 鉴权 |
|---|---|---|---|---|
| 1 | GET | `moments.irisgw.cn/blued/api/noauth/recover_switch` | 无 | Basic Og== |
| 2 | POST | `passport.irisgw.cn/passport/3rd/message/auth` | `{"_":"3w..."}` | Basic Og== |
| 3 | GET | `moments.irisgw.cn/blued/api/noauth/register_profile_guide` | 无 | Basic Og== |
| 4 | GET | `social.irisgw.cn/users/tags` | 无 | Basic Og== |
| 5 | POST | `passport.irisgw.cn/passport/name` | `{"_":"3w..."}` | Basic Og== |
| 6 | POST | `passport.irisgw.cn/passport/noauth/reg-pre` | `{"_":"3w..."}` | Basic Og== |
| 7 | POST | `passport.irisgw.cn/passport/binding` | `{"_":"3w..."}` | Basic Og== |
| 8 | POST | `argo.blued.cn/users/?http_method_override=PUT` | **明文 JSON** | `Basic base64(uid:session_token)` |

## H. 实测验证的完整注册链（2026-11-06，号码 13276365918 / uid 120187693）

| 步 | 端点 | 实测 | 关键条件 |
|---|---|---|---|
| 1 | GET `recover_switch` | 200 | — |
| 2 | POST `auth` identify | 200 `data:[]` | **`data:[]` 是发码成功的正常响应** |
| 3 | POST `auth` verify | **4036300** + `data[0]._` | **4036300 = 新号成功码**；`DK1` 解出 `{token, uid}` |
| 4 | GET `profile_guide` | 200 | 给出 `headerPath` 预置头像池 |
| 5 | GET `users/tags` | 200 | `tags` id 合法性来源 |
| 6 | POST `name` | 200 `ret=available` | 只需 `{token, name}` |
| 7 | POST `reg-pre` | **200** | **必须在 binding 之前**（顺序错则 4036400 账户未验证） |
| 8 | POST `binding` | **200** + JWT | **必须带 `dev_id`**（缺则 `4036003 设备ID不合法`） |
| 9 | POST `binding/confirm` | **200** | `{token, uid}` 即可，注册闭环 |
| 10 | POST `/users/?http_method_override=PUT` | 401/404 | **未闭合**（见下） |

### 实测产物

- `uid` = `120187693`（passport 数字 ID）
- `reg_token` = `ef64dae3-6aec88a4edea41-37579550-697deb60`
- `access_token` = RS256 JWT（287 字符，`exp` = iat + 37 天），payload `{iat, exp, uid:"lVzOG3", app:1}`
  → **JWT 里的 uid 是业务短 ID（`lVzOG3`），不是数字 uid**
- binding 返回 40+ 字段的完整用户档案（`birthday:878572800`、`city_settled:"1_156_110101"`、`blued_score` 等）
- 存活复验：`POST /passport/name` 用该 reg_token 仍 200 `ret=available`

## I. 未闭合项（显式列出，不伪装）

| # | 项 | 现状 |
|---|---|---|
| 1 | **`/users/` 资料补全** | `Bearer JWT` → 数字 uid 401 / 业务 uid `lVzOG3` 404；`Basic uid:session(jwt)` → nginx 401。真机自身也发的是 `Basic Og==`（空凭证）故无正样本。注册本身已完成，此项属资料补全 |
| 2 | 真机 iOS 信封 key/表 | 4 把 key × 72 位置暴力 0 命中；不影响交付（EK1 被服务端接受） |
| 3 | reg-pre 7 次增量的逐次字段序列 | 已知长度 184→226→270→376→381→402→425B；当前单次全量提交实测 200 |
| 4 | 传输层 JA3/JA4 与真机逐位一致 | 已切 curl_cffi `safari15_5`（原生 App 走 BoringSSL，非同源） |
| 5 | 埋点面 | 真机见 `sofire.baidu.com` / `getui` / `opinstallinit` / `bugly`；纯协议侧未实现 |
