# 注册账号存档（状态已校正 2026-11-06）

> ⚠️ **重要更正**：本目录此前把 `binding` / `name` 返回 200 当作「存活」，这是**错的**。
> 实测：**已被锁定的账号，`binding` 与 `name` 仍返回 200 和完整 81 字段档案。**
> 唯一有效判据是 **登录 verify**：`4036501` = 账号已锁定。

## 账号状态（以登录验证为准）

| # | uid | 号码 | 注册 | 账号状态 | 依据 |
|---|---|---|---|---|---|
| 1 | 120187693 | 13276365918 | ✅ | **未知** | 未做登录验证 |
| 2 | 120188642 | 13298528852 | ✅ | **已锁定** | login verify → `4036501 账号已锁定` |
| 3 | 120189551 | 13306572873 | ✅ | **未知** | 未做登录验证 |
| 4 | 120184365 | 18173166978 | ✅ | **已锁定**（注册后约 5 分钟） | login verify → `4036501` |

**结论：注册技术链路通；但账号可用性未达标（2/2 已验证者均被锁）。**

## 判据定义（修正后）

| 层 | 探测 | 能证明什么 | 不能证明什么 |
|---|---|---|---|
| `token_probe` | `POST /passport/binding` 复调 | 注册令牌未失效、档案可读 | **不能**证明账号可登录/可用 |
| `login_verify` | `POST auth stage=verify` + 真实短信码 | code 200+档案 = 可用；`4036501` = 已锁；`4036005` = 设备禁止；`401003` = 风控 | — |

脚本：`scripts/account_status.py <account_json> [--login <码>]`

## 已知锁号根因假设（未验证）

`/passport/device` 设备注册体是 **Android 画像**（`android_id`/`imei`），而请求头 UA / Channel / 服务端 `platform` 全是 **iOS**。
**用安卓设备体冒充 iOS 客户端** → 最典型的风控特征。

修复方向已落地：`scripts/ios_stack.py` 提供 **iOS 原生设备栈**
（iOS 画像 `kern/sensor/hardware/OTA/inode` + Bangcle `rH` dna + iOS dev_id），
`e2e.py prepare <号码> --ios` 启用。**尚未做注册+登录的完整验证。**

## 每个账号 JSON 的字段

```
uid / account / name（服务端落库名）
access_token（RS256 JWT 37天）
ck（iOS 算法：AES-128-CBC + ac7d 信封）/ authorization（Basic uid:ck）
boxid / bld_did_enc / dev_id
device（设备画像）+ device_kind（android/ios）
proxy（本次出口 IP）+ proxy_switches（换 IP 历史）
codes（每步返回码，verify=4036300 表示新号成功）
server_profile（服务端返回 81 字段完整档案）
```

> 注意：JSON 里若有 `liveness` 段，那是**旧版按 binding 判定的结果，不可作为可用性依据**，以 `account_status.py` 的 `login_verify` 为准。
