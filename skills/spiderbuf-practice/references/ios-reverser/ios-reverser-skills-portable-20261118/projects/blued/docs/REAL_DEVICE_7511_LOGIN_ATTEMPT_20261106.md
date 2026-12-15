# 真机 7.51.1 登录尝试取证（设备本地 2026-11-06 01:57:33–01:58:14）

> 来源：真机 iPhone 7 Plus / iOS 15.8.8(19H422) / UDID `RETIRED_DEVICE_UDID`，
> App `com.danlan.xiaolan` 7.51.1（Apple 原生签名 cryptid=1），用户手动操作，我方无 hook、无 tcpdump。
> 取证方式：App 自身产物（NSURLCache + 各 SDK 本地 DB），非注入。
> 原始文件：`projects/blued/capture/evidence_20261106_0201/`（Cache.db/-wal、blued_log.db、Statistics.sqlite、gciopdb.sqlite、LoginDB.sqlite、YjdlShTYSZ*、fsCachedData 两个 body）。

## 1. 时间线（设备时钟 = UTC−8）

| 设备本地 | 事件 | 结果 |
|---|---|---|
| 01:57:33 | 数盟一键登录 SDK 取号 | **失败**：`resCode=1023 / innerCode=200027 / 蜂窝未开启或不稳定`，`telcom=UNKNOW`、`network=UNKNOW`，DID `36FA9710-B17B-4C29-9AF4-D48A47073D05`，sdkVersion 2.3.7.1 |
| 01:57:34 | `config2/onekey2/log2.cmpassport.com`（中国移动一键登录 SDK `quick_login_iOS_5.9.11`，appid `300013251403`） | uniConfig 200、getSdkPageOption 200、logReport 200；log 里 `"appVersion":"7.51.1"` |
| 01:57:48 | `POST https://passport.irisgw.cn/passport/3rd/message/auth`（rH 信封，Content-Length 661） | `{"code":200,"message":"","data":[],"request_id":"254052c08acfc242e3a98e7976e89227"}` |
| 01:57:57 | `GET https://222.246.139.150/blued/api/noauth/register_profile_guide?uid=120174110`（Host 头 = `moments.irisgw.cn`） | 200，body 10,232B：注册画像全量选项 + 默认头像 `pic_1_5` |
| 01:58:00 | `POST https://passport.irisgw.cn/passport/noauth/reg-pre`（3w 信封，Content-Length 405） | `{"code":200,"message":"","data":[],"request_id":"790a89a6009d86e20c8b6935dd3b1d1e"}` |
| 01:58:13 / 01:58:14 | `blued_log.db` 两条 `LoginAndRegisterProto` DAS 事件（`f1=180`、`f1=8`，其余字段空） | 仅本地队列，未反映线上错误码 |
| 之后 | NSURLCache 无任何新记录；`LoginDB.sqlite.loginUserTable` 0 行 | **本次流程未完成登录/注册** |

## 2. 本轮没有抓到「设备异常」那一步的线上响应

- NSURLCache 61 条记录里与 Blued 业务相关的只有：`social.irisgw.cn/users/tags`、`argo.blued.cn/passport/device`、上述 identify / guide / reg-pre；
- **没有** verify（第二次 auth）、`/passport/name`、`/passport/binding`、`/passport/binding/confirm`、`argo.blued.cn/users/` 的请求或响应记录；
- 因此「设备异常」若为服务端响应驱动，该请求本轮未进 NSURLCache（可能：响应头 no-store / 走 Flutter dart:io 通道 / 请求根本没发出，弹窗为本地判定）。

## 3. 真实 7.51.1 请求头（实测，12–13 个；LINEAGE_TABLE 记的「9 头、无 x-bcsign」是 7.48.8 时代，已过期）

```
Content-Type: application/json
Authorization: Basic Og==
x-bcsign-timestamp: 1793959068
Channel: a0001i
Accept: */*
x-bcsign-signature: <base64>   # 解出形如 v1:<hex64>:300
Host: passport.irisgw.cn
Accept-Encoding: br, gzip, deflate
Accept-Language: zh-CN
Content-Length: 661
User-Agent: Mozilla/5.0 (iPhone; iOS 15.8.8; Scale/3.00; CPU iPhone OS 16_5 like Mac OS X) iOS/010157_1.15.7_8022_2421 (US/Pacific) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 ibb/1.0.0 app/7
Referer: https://passport.irisgw.cn/passport/3rd/message/auth
ua: Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148
traceparent: 700-7c874a80dc3eaf53b09b60b47a843cc8-5867f52c94832f88-01
```

- UA 派生串实测 = `iOS/010157_1.15.7_8022_2421`（与 `verify_ua.py` 公式对 7.51.1 的预测一致；`080847/8.84.7` 属 7.48.8）。
- 例外：`argo.blued.cn/passport/device` 的 UA 是 `iOS/110157_1.15.7_8022_2421`（多一位前导 1），该端点另有 `Accept-Language: zh-CN,zh-Hans;q=0.9`、`Accept: gzip, deflate, br`、无 x-bcsign。

## 4. 信封与体积（实测）

| 端点 | 信封 | Content-Length |
|---|---|---|
| `/passport/3rd/message/auth`（identify） | rH（`rH2KszUCf…`） | 661 |
| `/passport/noauth/reg-pre` | 3w（`3wtdkNlar…`） | 405 |
| `argo.blued.cn/passport/device` | rH（`rH3TBuu6K…`） | 14974 |

- 全部响应均为明文 JSON，`Cache-Control: max-age=63072000`（所以能落 NSURLCache）。

## 5. 待确认

1. 「设备异常」弹窗的**原文与出现步骤**（点一键登录后 / 输入验证码后 / 资料页）→ 已由 §6 部分回答：项目内既有记录是 `4036224` / `401003` 两种文案。
2. uid `120174110` 来源：该号码此前是否注册过（uid 比 11/5 的 12018xxxx 小）。
3. 下一步取样方式：用户再操作一次 + 40 秒轻量 hook（仅 NSURLSession 请求/响应 + TLS，不挂 NSJSONSerialization/CCCrypt 热路径）以抓到那一步的真实响应。

## 6. 「设备异常」既有记录（用户提示后从项目工件定位，2026-11-06 18:0x 补）

### 6.1 结论

真机上的「设备异常」= **服务端设备风险类业务码**，项目里已实抓到两种文案（都不在本地二进制里，不是本地越狱检测）：

| code | 原文 | 出现阶段 | 实抓次数 |
|---|---|---|---|
| `4036224` | `您的设备存在风险，请更换设备后重新登录` | identify（发码） | 11/5 fc5 会话 i=3..7 连续 **5 次** |
| `401003` | `系统检测到风险设备，为保护账号安全已限制操作，请切换至安全设备后重试。` | **`POST /passport/binding`** | 11/5 三个会话各 **1 次** |

另：`4036204` = `今天的验证码已达到上限`（同会话 i=2 首次 identify 的响应，非设备风险）。

### 6.2 `401003` 三份工件（每份 1 次，均为 binding 的响应）

| 工件 | request_id | request_time(UTC+8) | 触发请求 | 响应时刻 |
|---|---|---|---|---|
| `artifacts/chain2.json:197` / `chain2.log:35` | `b93fe2938aade2ff12d3ddc8fb7a7377` | 2026-11-05 13:01:31 | `POST https://118.252.9.55/passport/binding`（Host=`passport.irisgw.cn`，rH body 1016B） | 19600 ms |
| `artifacts/fc4.json:4102` | `3232a76875ea60bf5f400746a230efd4` | 2026-11-05 16:54:29 | `POST /passport/binding` | — |
| `artifacts/fc5.json:10123` / `fc5.log:1968` | `792a89c27490da1b6d791e6b458b4b5a` | 2026-11-05 17:55:49 | `POST https://222.246.139.150/passport/binding`（Host=`passport.irisgw.cn`，rH body 1007B） | 2279980 ms |

binding 请求头（fc5 i=19，9 头，7.48.8 时代）：`Accept-Language: zh-CN` / `Channel: a0001i` / `Content-Type: application/json` / `ua: <短 UA>` / `Host: passport.irisgw.cn` / `User-Agent: … iOS/080847_8.84.7_8022_2421 …` / `Authorization: Basic Og==` / `Referer: https://passport.irisgw.cn/passport/binding` / `Accept-Encoding: br, gzip, deflate`；目标用**原始 IP**（`222.246.139.150` / `118.252.9.55`）但 Host 写正规域名。

### 6.3 fc5 会话完整链（46 请求，11/5 17:5x）

`recover_switch` 200 → identify ×6（`4036204` 验证码上限 1 次 + `4036224` 设备风险 5 次，分别打 118.252.9.55 / 222.246.139.150）→ identify 200 ×3 → **verify 4036300**（uid 120184365，`data[0]._` rH 88B）→ `register_profile_guide?uid=120184365` 200 → `users/tags` 200 → `/passport/name` 200 → reg-pre 200 ×3（i=16/17/18）→ **`POST /passport/binding` → 401003**（i=19，唯一）→ 失败后 reg-pre 重试 ×4（i=20..23，全 200）→ `/users/?http_method_override=PUT` ×20（i=24..43，`argo.blued.cn` 与原始 IP `222.246.139.21` / `118.253.152.141` 交替，`Authorization: Basic Og==`）+ bugly/opinstallinit 上报。

### 6.4 为什么今天（7.51.1）那段没进缓存

今天 NSURLCache 只到 `reg-pre` 200；`binding` 的请求与响应都没落缓存（11/5 的 binding 请求同样不在 Cache 里，说明该端点本身不走可缓存会话；错误响应一般 `no-store`）。所以今天的错误码没有本地留存，但 11/5 三次实抓已把这一步定性。

### 6.5 判读（承接 `BOX_PROGRESS_20261105.md` §28）

- §28.3 已排除：IP 问题（无代理，同 IP 纯协议账号认证成功）、协议实现（纯协议账号在真机认证成功并换发新 token）、本地越狱检测（二进制搜不到文案，是服务端码）；
- 剩下唯一解释：**服务端按设备指纹/环境/历史把该设备判为高风险设备**；
- 对主线的含义：不是「注册流程差一步」，而是「服务端给这台设备/这套指纹打了风险标签」。纯客户端要过，必须回答「为什么被判风险」（指纹来源一致性、越狱环境暴露、历史标记、行为节奏），只补流程/字段不解决。

## 7. 「选择虚拟头像」这一步的取证（2026-11-06 补充；用户指认报错位置）

用户指认：设备异常弹窗出现在**选择虚拟头像的步骤**。App 自身产物时间线（设备时钟 UTC−8）：

| 时间 | 证据 | 含义 |
|---|---|---|
| 01:57:57 | `GET register_profile_guide?uid=120174110` 200，body 10,232B | 下发注册画像选项：`register_profile_default_avatar`（`pic_1_1`…`pic_1_7`）、`mbti` 16 项、`role`/`type`/`character` 选项、`register_profile_guide_switch:1`、`register_profile_avatar_ui:2` |
| 01:58:00.24–00.37 | `Library/Caches/libCachedImageData/` 新增 **8+ 张 24–42 KB PNG** | 头像素材已下载 → 页面已渲染「虚拟头像选择」 |
| 01:58:00 | `POST /passport/noauth/reg-pre` 200（3w，405B） | 注册前置返回，随后进入资料/头像提交 |
| 01:58:13.31 / 01:58:14.16 | `blued_log.db` 两条 `LoginAndRegisterProto`（`f1=180`、`f1=8`，其余字段为 0） | 提交动作后落的本地 DAS 事件（未含错误码） |
| 之后 | NSURLCache / `Statistics.sqlite` / `LoginDB` 均无新增 | 头像提交对应的请求与错误响应**不进本地缓存** |

对照 11/5：同一动作（资料/头像提交）后，真机依次发 `/passport/name` → `reg-pre` → **`/passport/binding`**，其中 binding 返回 `401003`（§6.2）。因此这一步的「设备异常」= **服务端在「设备绑定/账号落地」时给出的风险码**（已实证 `401003`；不排除也可能返回 `4036224`，两者文案都指向"更换设备"）。

另：本地 7.48.8 二进制搜不到「设备异常/当前设备/更换设备/风险设备/安全设备/设备存在风险」任何中文串 → **该弹窗文案来自服务端响应，不是本地越狱检测弹窗**。
