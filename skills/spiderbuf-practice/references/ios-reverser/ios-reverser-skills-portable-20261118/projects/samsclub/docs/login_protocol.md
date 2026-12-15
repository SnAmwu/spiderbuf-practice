# 登录 / 发码协议骨架（暂停深挖）

- **日期**: 2026-08-03
- **状态**: 请求体结构 + `EWithi` AES 已从 IDA 还原；**默认不发网**（真机已登录，批量设备身份不依赖再登录）
- **实现**: [`scripts/sams_login.py`](../scripts/sams_login.py)

## 为何暂停

真机 `cn.samsclub.iphone` **已登录**。批量目标是伪造设备指纹立会话（QIMEI + 同盾 + sbt + st），不是重做短信/一键登录。  
登录态 `get_ticket` 已用现成 `auth-token` 纯本地打通（Success）。空 auth 的 `AUTH_FAIL` 只说明 ticket 业务要会话，不阻碍设备身份层。

## 已还原（组包级）

| API | 类 | body 要点 |
|-----|----|-----------|
| `POST .../authorization/send_code` | `SCApiLoginPhoneAuthCode` | `mobile` **明文**, `countryCode`, `tongDunReportData`, `type` |
| `POST .../authorization/send_code_captcha/security` | `SCApiLoginPhoneBrushCode` | `mobile`=`EWithi(LOGIN)`, + `randStr`/`ticketId` |
| `POST .../authorization/mobile/security` | `SCApiLoginMobileLogin` | `mobile`+`code` 均 `EWithi(LOGIN)`, `countryCode`, `tongDunReportData` |
| `POST .../authorization/wechat_app` | `SCApiLoginWechatLogin` | `code`, `appId`, `tongDunReportData` |
| `POST .../authorization/mobile_sim_auth?v=1.0` | `SCApiOneClickLogin` | `loginToken`, `appkey`, `tongDunReportData` |
| `POST .../user/bind_mobile` | `SCApiLoginBindMobile` | `mobile`=`EWithi(BIND)`, `code` 明文, `auth-token`, `countryCode` |
| `POST .../user/profile` | `SCApiLoginGetUserInfo` | body/header `auth-token` |

### `EWithi:j:` @ `0x10116c060`

```
AES-128-CBC, PKCS7, key=i(16), iv=j(16), out=Base64
LOGIN: i="&I1l0OI08HYko;%$"  j="%$&I080OIHYko1l;"
BIND:  i="tencent_smmember"  j="tencent_memberiv"
```

需要登录协议时再补响应字段 / 验证码风控 / 一键 token 来源；**现在不发 send_code、不刷登录**。
