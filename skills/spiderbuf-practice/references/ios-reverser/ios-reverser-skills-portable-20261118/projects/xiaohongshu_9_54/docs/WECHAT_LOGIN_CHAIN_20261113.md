# 小红书 9.54.2 微信授权登录全链取证（2026-11-13）

> 版本锚点：`com.xingin.discover` **9.54.2 / 9542802**，设备 iPhone 7 Plus / iOS 15.8.8（越狱 Dopamine），出口 **US 209.137.178.242**。
> 取证方式：`discover` 进程 `xhs9542_fullcap.js` + `_wechat_login.js`（30 min 实时落盘），WebKit.Networking 进程 `_sslcap.js`。
> 原始工件：`artifacts/wechat_login_20261113/events.jsonl`（5,264 事件）；抽取件：`artifacts/wechat_login_20261113/extract/`。

## 0. 一句话结论

微信授权登录链在本构建上分两段：**微信 SDK 接力（明文 URL 交接）→ XHS `POST /api/sns/v5/user/login/social`（明文 form + x-mini 签名 + 218 shield）**；本轮两次尝试都返回 `code:0` 且 **`user_exists:false`**（该微信 `unionId` 未绑定任何小红书账号），因此登录未完成，App 仍为 `guest:true`，后续需要走绑定手机号/注册分支。

## 1. 时间轴（两次尝试）

| 阶段 | 时间(dt) | 事件 |
|---|---|---|
| 1 | 51,276 ms | `POST https://edith.xiaohongshu.com/api/sns/v5/user/login/social`（第 1 次，code `053e9c0w3IHT683gQX3w3U8ZL50e9c0V`） |
| 1′ | 54,694 ms | 响应 200 `code:0`，`user_exists:false`，`tmp_social_token`（exp 1794566047） |
| 1″ | 55,410 ms | `CCCrypt` 解密一个 AES-256 响应（feature flags，见 §5） |
| 2 | 106,314 ms | 第 2 次 `login/social`（code `023Lft0w3fKa783nBJ1w3nX7e10Lft0A`，新 `client_public_key_base64`） |
| 2′ | 110,800 ms | 响应 200 `code:0`，`user_exists:false`，`tmp_social_token`（exp 1794566103） |

两次 `client_public_key_base64` 不同：第 1 次 `aQSjMAWbF3iEMhhHpQLmLWApthWfrQ7qSl6DkD/QCko=`，第 2 次 `YsC4g7WxBZMCtfBEJ7ZC2PBvM2JnqzQrDmv6BH+CCFA=` → **每次登录现场生成 X25519 公钥**（不是固定 install key）。

## 2. 微信 SDK 接力（明文）

### 2.1 发出授权请求

```
SendAuthReq: scope=snsapi_userinfo  state=nil  openID=nil  extData=nil
WXApi +sendReq:completion:
```

### 2.2 跳转 URL（完整）

```
weixin://app/wxd8a2750ce9d46980/auth/?scope=snsapi_userinfo&state=&isOption1=0&nonautomatic=0
  &wechat_app_bundleId=com.xingin.discover
  &_wechat_sdk_support_url_params=1
  &_wechat_sdk_biz_data_len=268
  &_wechat_sdk_biz_data=YnBsaXN0MDDWAQIDBAUGBwgJCgsMVnJlc3VsdFZzZGt2ZXJcaXNBdXRvUmVzZW5kXXVuaXZlcnNhbExpbmtXY29tbWFuZF1yZXR1cm5Gcm9tQXBwUTFVMi4wLjYIXxA3aHR0cHM6Ly93d3cueGlhb2hvbmdzaHUuY29tL3d4X2Nvbm4vd3hkOGEyNzUwY2U5ZDQ2OTgwL1EwUTAIFRwjMD5GVFZcXZeZAAAAAAAAAQEAAAAAAAAADQAAAAAAAAAAAAAAAAAAAJs%3D
```

`_wechat_sdk_biz_data` 解码（bplist）：

```json
{"result":"1","sdkver":"2.0.6","isAutoResend":false,
 "universalLink":"https://www.xiaohongshu.com/wx_conn/wxd8a2750ce9d46980/",
 "command":"0","returnFromApp":"0"}
```

### 2.3 微信回调（含授权 code）

```
https://www.xiaohongshu.com/wx_conn/wxd8a2750ce9d46980/wxd8a2750ce9d46980/oauth?code=053e9c0w3IHT683gQX3w3U8ZL50e9c0V&state=
https://www.xiaohongshu.com/wx_conn/wxd8a2750ce9d46980/wxd8a2750ce9d46980/oauth?code=023Lft0w3fKa783nBJ1w3nX7e10Lft0A&state=
```

## 3. XHS 登录请求（完整，不截断）

**URL**：`POST https://edith.xiaohongshu.com/api/sns/v5/user/login/social`
**Content-Type**：`application/x-www-form-urlencoded; charset=utf-8`

### 3.1 请求头（17 个）

```
Accept-Encoding: gzip;q=1.0,compress;q=0.5
Accept-Language: zh-Hans-US;q=1, en;q=0.9
Connection: Keep-Alive
Content-Type: application/x-www-form-urlencoded; charset=utf-8
Host: edith.xiaohongshu.com
Mode: gslb
Referer: https://app.xhs.cn/
User-Agent: discover/9.54.2 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.54.2 Build/9542802 Device/(Apple Inc.;iPhone9,4) NetType/WiFi
X-B3-TraceId: 312443e9f59980d2
X-Ext-XHS-TrackerType: 1
X-raw-ptr: 0
x-xray-traceid: d0ea3a12bd6e4820b1b4b65fdfc37d74
xy-business-params: preferred_content_language=zh_cn
xy-common-params: SUE=1&active_ctry=CN&app_id=ECFAAF02&auto_trans=0&build=9542802&channel=AppStore&data_ctry=CN&deviceId=424E86D8-4FD7-4314-A830-ADE6DA9916A2&device_level=-1&device_model=phone&did=be0943146005d8b0c35ba44998690bbb&dlang=zh&fid=&gid=7f72a7f45cd15758212484bb8601bf4f54cf4c3847359a1b77f66450&holder_ctry=CN&id_token=VjEAAEwxX9a928yor/3UscLRht8BgIE9wYkvkqAoG/sDAtsgOVllCezvXDJc0SVSg%2BtIc9UJjF9Rr%2BJhak%2BHk4AbEwbjcUlExwibSDQQ97HMaqANWoQce0bbYScgeqDRFrfGvc9N&identifier_flag=0&ios_fold_type=0&is_mac=0&lang=zh-Hans&launch_id=816258481&mlanguage=zh_cn&nqe_score=63&overseas_channel=0&platform=iOS&project_id=ECFAAF&sid=session.1794563047559490679388&t=1794565743&teenager=0&tz=US/Pacific&uis=light&version=9.54.2
xy-direction: 72
xy-platform-info: platform=iOS&version=9.54.2&build=9542802&deviceId=424E86D8-4FD7-4314-A830-ADE6DA9916A2&bundle=com.xingin.discover
xy-scene: point=3019&fs=0
```

### 3.2 请求体（306 B，明文 form）

```
acct_group_id=9cpn16gi2ym4xzoj3mweshckz
&after_register=1
&client_public_key_base64=aQSjMAWbF3iEMhhHpQLmLWApthWfrQ7qSl6DkD%2FQCko%3D
&code=053e9c0w3IHT683gQX3w3U8ZL50e9c0V
&idfa=00000000-0000-0000-0000-000000000000
&idfv=C64B29E7-1680-4527-879F-E4A768737DF3
&openid=
&ruleId=1
&source=explore_feed
&token=
&type=weixin
```

## 4. 签名 / 加密三件套（明文入参 → 加密位置 → 加密后结果）

### 4.1 明文入参

- `TITiny +signWithMethod:url:payload:` 的 `payload` = **上述 306 B form 原文**（`_NSInlineData`，len=306）；
- 微信交接明文：`SendAuthReq.scope`、`weixin://` URL、回调 `code`。

### 4.2 加密位置

| 位置 | 观测 | 说明 |
|---|---|---|
| `TITiny +signWithMethod:url:payload:` | payload=306B form，返回 5 个头 | x-mini 签名族 |
| `XYSSHandle +reqAuthorityWithHeaders:request:bodyData:` | 入参：请求头 + 306B body；出参：218 字符 shield | 盾生成 |
| `CCCrypt op=1(decrypt) alg=0(AES) keyLen=32` | key 明文 ASCII `924CA30707319B2B76FAC5E14170E9DC`，IV `KxkzgfPn73vT9qKW`，inLen=768 | **响应解密**（feature flags），调用栈 `discover+0x259b88 / 0x259750 / 0x191b84 / 0x259608 / 0x259664 / 0xe66af9c / 0xe66b95c / 0x14771c`（9542802 偏移） |

### 4.3 加密后结果（登录请求实际发出的头）

```
x-mini-sig: cdcb93845cc226fcbbda411c74cece2a51498338429b105e2dd162ae503a6979
x-mini-nsig: 26f8d41f25418ab666e6ac4867eb9b7c89f677a57a2ba6dc8b9b942ec863e705
x-mini-gid: 7f72a7f45cd15758212484bb8601bf4f54cf4c3847359a1b77f66450
x-mini-s1: AE0AAAABVA9lIJvXr8vo8O8Vqq2H78KN9sIulvPOzygWNoAjxQt1f+V8XPSpDXJqWDQYCHYxR5Tn9apL7kE=
x-mini-mua: eyJhIjoiRUNGQUFGMDIiLCJjIjoxNDYsImkiOjIsImsiOiJhYjNlZmYzYjAxYzEyMzJkYjQzOGIwZGE1NWMxYTExMzE4YzU1YmY1Nzk5OWM2YzRiYjJmOWMwMmQxM2Y1Njc3IiwibSI6IjE3OTQ1NjU2OTYwNzUiLCJuIjoiOTZhNDNiODg0MWVjMDBiNjQyYjBiNzQ4OGU3MDUyYTUiLCJvIjoiWmQxc0t1OWc4VUJlT1VfREpYTm5FZyIsInAiOiJpIiwicyI6IjcyZTdjNWMwNzYxMzljMzEwNjM4NGM0YzUyNTk2NTM5IiwidSI6IjAwMDAwMDAwNDQ2ZTNjYWU3OGU1MGI1Njc1YThhMmE1YjdhODE5YmYiLCJ2IjoiMi4yLjQyIn0.EymNm9...
shield: XYjv4AB1Vpm4am16RIl5z5Y00F9ogiiK7umVnBwBqxcoeLfsOh3EJ1Ot/w7bMPAI0WjeZ9qxz+ppwAl8HqEH55LVPy8OsUE0xXYwhttzYCjzVb0+3kIiGkvw5BPxhNavn2rA5asSAuzaMaJRRDhYjT9XoRZaiXJP5EWl4kONi9rY1inNtS1N5oUHj6NAd0TMI0A0wNkdV4s3VuPYX7WQHXtY6v   (218 字符)
```

`x-mini-mua` 解码后 JSON（base64 段）：

```json
{"a":"ECFAAF02","c":146,"i":2,
 "k":"ab3eff3b01c1232db438b0da55c1a11318c55bf57999c6c4bb2f9c02d13f5677",
 "m":"1794565696075","n":"96a43b8841ec00b642b0b7488e7052a5",
 "o":"Zd1sKu9g8UBeOU_DJXNnEg","p":"i",
 "s":"72e7c5c076139c3106384c4c52596539",
 "u":"00000000446e3cae78e50b5675a8a2a5b7a819bf","v":"2.2.42"}
```

## 5. 响应（完整）

### 5.1 `login/social` 200

```json
{"code":0,"success":true,"msg":"","data":{
  "follows":0,"gender":0,"need_verify_id":false,"red_official_verify_type":0,
  "bind_phone":false,"shop_as_3tab":0,"switch_host":false,"blocked":false,
  "tmp_social_token":"eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpbWFnZSI6Imh0dHBzOi8vdGhpcmR3eC5xbG9nby5jbi8uLi4iLCJ1bmlvbklkIjoib2t5Mi10M1BXSE9TSVQ3a3RDQ3NXSF9FZGcwTSIsIm9wZW5JZCI6Im9KNXJnanAtOTJRUndBSVJLdGZ6c0VEODl1Z28iLCJuaWNrbmFtZSI6Imxhb2hlIiwiZXhwIjoxNzk0NTY2MDQ3fQ.biklIbIhPnliwBJv2i-dmbcBZH5g2Ghnisra8GzuQ_o",
  "need_show_tag_guide":false,"red_id_can_edit":false,"onboarding_flow_type":0,
  "show_skip":false,"ndiscovery":0,"video_2tab_exp":0,"show_red_official_verify_icon":false,
  "fans":0,"liked":0,"red_official_verified":false,"score":0,"user_exists":false,
  "rear_interest":false,"collected":0}}
```

`tmp_social_token` 载荷（HS256，服务端签名）：

```json
{"image":"https://thirdwx.qlogo.cn/mmopen/vi_32/.../132",
 "unionId":"oky2-t3PWHOSIT7ktCCsWH_Edg0M",
 "openId":"oJ5rgjp-92QRwAIRKtfzsED89ugo",
 "nickname":"laohe","exp":1794566047}
```

### 5.2 同期 `user/login/validate/device-password` 200

```json
{"code":0,"success":true,"msg":"成功","data":{"passed":true}}
```

### 5.3 CCCrypt 解密出的 feature flags（AES-256）

```json
{"bind_official_account":false,"brand_account":false,"goods_cooperate_account":false,
 "has_collection_permission":false,"has_goods_permission":false,"has_pgy_permission":false,
 "is_creator":false,"is_leverage_user":false,"is_professional_account":false,
 "is_shake_user":false,"live":true,"max_tags_in_post":10,
 "not_override_cache_keys":["has_collection_permission"],"post_video":true,
 "show_cooperation_center":false,"show_creator_center":false,"show_distribution_market":false,
 "show_high_options":false,"show_history_record":true,"show_note_select":false,
 "show_profile_atme_notes":false,"show_profile_dashboard":false,"show_profile_goods_list":false,
 "urge_update_author_switch":false,"user_comment_manage":true,
 "wallet_url":"xhsdiscover://rn/wallet-rn/user/wallet"}
```

## 6. 参数谱系表（字段级）

| 字段 | 来源 | 生成/取值 | 生命周期与绑定 | 单变量验证点 |
|---|---|---|---|---|
| `code` | 微信回调 URL | 微信授权码，一次性 | 单次使用（约 5 min） | 同 code 二次提交应失败 |
| `type=weixin` | 静态常量 | 固定 | — | 改类型→服务端拒绝 |
| `source=explore_feed` | 静态/场景 | 登录入口场景 | 随入口变化 | 改 source 看响应差异 |
| `ruleId=1` | 静态常量 | 固定 | — | — |
| `after_register=1` | 本地状态 | 注册后标志 | 账号生命周期 | 改 0 看分支 |
| `acct_group_id` | **本地持久化（KV）** | `9cpn16gi2ym4xzoj3mweshckz`，落盘于 `Documents/XYStorageCoreRoot/Common/XYStorageDefaultCenter/KVPairs/specialCharacter/90cd51cc…` | 账号/设备组级 | 换值→服务端归属变化 |
| `client_public_key_base64` | **本地生成** | 每次登录现场生成 X25519 公钥（两次不同） | 单次登录 | 复用旧 key 看是否被拒 |
| `idfv` | 系统 | `C64B29E7-1680-4527-879F-E4A768737DF3` | 设备/厂商级 | 换 IDFV→账号绑定变化 |
| `idfa` | 系统 | 全 0（未授权 ATT） | 设备级 | — |
| `openid` | 本地 | 空（由 code 换） | 单次 | — |
| `token` | 本地 | 空 | 单次 | — |
| `xy-common-params.sid` | 服务端下发 | `session.1794563047559490679388`（guest 会话） | 会话级 | 过期→-100 |
| `xy-common-params.id_token` | 服务端下发 | `VjEAAEwxX9a9…`（游客 id_token） | 会话级 | 换值→风控/拒绝 |
| `xy-common-params.gid` | 服务端下发 | `7f72a7f4…`（56 hex） | 设备级 | 换 gid→设备不一致 |
| `xy-common-params.did` | 本地生成 | `be0943146005d8b0c35ba44998690bbb` | 设备级 | 换 did→设备身份变化 |
| `xy-common-params.deviceId` | 本地持久化 | `424E86D8-4FD7-4314-A830-ADE6DA9916A2`（App 的 did UUID，**非 IDFV**） | 设备级 | 与 IDFV 分离验证 |
| `x-mini-sig/nsig` | 本地生成 | TITiny 对 (method,url,payload) 签名；后 32 hex = sha256(P1)[32:64] | 单请求 | 改 1 字节→拒 |
| `x-mini-s1` | 本地生成 | 本地 VM 生成（s1 族） | 单请求 | 对拍 |
| `x-mini-mua` | 本地生成 | base64(JSON)+签名；含 c(计数器)/m(毫秒)/n/o/s/u | 单请求 | 计数器/时间窗 |
| `x-mini-gid` | 服务端下发 | 同 `gid` | 设备级 | — |
| `shield` | 本地生成 | 218 字符 `"XY"+b64(162B)`；入参=请求头+body | 单请求 | 逐字节对拍 |
| `xy-scene=point=3019&fs=0` | 静态/入口 | 登录入口点 | 入口级 | 改 point→场景差异 |
| `xy-direction=72` | 本地生成 | 方向/设备姿态 | 单请求 | — |

## 7. 未闭合 / 下一步

1. **登录未完成**：两次 `user_exists:false`，App 仍 `guest:true`；缺「绑定手机号/注册」分支的取证（若要做，需在 App 内继续完成绑定流程）。
2. `tmp_social_token` 的下游消费点未捕获：它应被用于注册/绑定接口（如 `user/register` 或 `login/social/…`），本轮未出现。
3. `wx_conn` 页面：回调 URL 为 `https://www.xiaohongshu.com/wx_conn/…/oauth?code=…`，App 可能用 WebView 加载；本轮 WebKit 抓包 0 流量，未证实其内容与用途。
4. 微信侧网络（mars/mmtls 自研栈）不可见；只拿到进出 XHS 的明文交接点。
5. `acct_group_id` 的原始写入点未定位（KV 文件里是裸值，键名被 MMKV 编码）。
6. `x-mini-mua.u=00000000446e3cae78e50b5675a8a2a5b7a819bf` 的语义（用户/设备标识）待定。
7. `CCCrypt` 的 AES-256 key `924CA30707319B2B76FAC5E14170E9DC` 为**响应解密 key**，其存放/派生位置未定位（调用栈见 §4.2，偏移为 9542802）。

## 8. 工件清单

| 路径 | 内容 |
|---|---|
| `artifacts/wechat_login_20261113/events.jsonl` | 5,264 事件原始流（30 min） |
| `artifacts/wechat_login_20261113/extract/login_social_requests.json` | 登录请求全量（URL/头/body） |
| `artifacts/wechat_login_20261113/extract/login_social_responses.json` | 登录响应全量 |
| `artifacts/wechat_login_20261113/extract/wx_handoff.json` | 微信接力（SendAuthReq/weixin URL/回调 URL/biz_data） |
| `artifacts/wechat_login_20261113/extract/sign_and_shield.json` | x-mini 五件套 + 218 shield |
| `artifacts/wechat_login_20261113/extract/cccrypt_flags_plaintext.json` | AES-256 响应明文 |
| `artifacts/wechat_webkit_20261113/events.jsonl` | WebKit 进程（本轮 0 流量） |
