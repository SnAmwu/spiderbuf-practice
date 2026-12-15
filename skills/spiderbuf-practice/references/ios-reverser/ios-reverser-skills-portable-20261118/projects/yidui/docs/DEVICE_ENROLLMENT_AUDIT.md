# iOS 设备注册与风控证据报告 — 伊对 (me.yidui) 8.6.700

> 按 `.claude/skills/ios-protocol-signature/assets/device-enrollment-audit.md` 填写。
> 只写已观察或有依据的节点；未执行写实验设计，未观察写未知。不记录可用秘密。

## 范围与判官

- 目标：
  - **设备登记**：`POST /api/v1/signature/key`（密钥协商）→ `POST /v2/devices`（设备注册）→ `GET /v3/aliyun/sts`（STS 下发）。
  - **密钥登记**：客户端 RSA-2048 公钥（`public_key: ENC:…`，735B）上传，服务端返回 RSA 加密的 `secret`（256B）。
  - **账号绑定**：未进入（未登录）。
  - **指定业务效果**：未定义（未登录，无下游业务判官）。
- 判官：`/v2/devices` 返回 `{"result":"success"}`（HTTP 200）。服务端入库/后续消费不可见。
- 本轮实际执行：两次冷启动真机取证（首次安装未启动；清空 data 容器后重启），各 150s；静态分析主二进制。
- 证据类型与强度：见各表「证据」列。

## 版本与证据锚点

| App/bundle ID/版本 | Team/App ID 与 entitlements | Mach-O UUID/hash/架构 | 系统与设备脱敏标签 | 账号/session | 网络库/协议/观察点 | 时间/证据目录 |
|---|---|---|---|---|---|---|
| `me.yidui` / Idui 8.6.700 (build 3) | `D83MP378UQ.me.yidui`；aps=production；applesignin；wifi-info；无 keychain-access-groups；无 App Attest/DeviceCheck | UUID `852c528e88003e0291e692b418279562`；sha256 `fa3e42a5…17a97`；arm64；cryptid=1 仅 __text 前 4KB | iPhone9,4 / iOS 15.8.8 / palera1n rootless | 无（未登录） | libboringssl(h2/h1) + Network.framework + NIMQuic；SSL_write/read + nw_connection_start | 2026-10-27；`capture/coldstart_run1`、`capture/firstlaunch_clean_run1` |

## SDK、配置与画像采集

### 16 面覆盖

| 面 | 状态 | 当前版本/路径 | 原始锚点 | 缺口 |
|---|---|---|---|---|
| 01 SDK/版本 | 已观察 | MLRequestSignature 0.1.0.beta5；SensorsAnalytics 4.9.0；RangersAPM；TuringShield；FlyVerify；Bugly 2.1.4；GDT；APMPlus | `x-sign-sdk-version` 头；UserDefaults 与文件落盘 | 各 SDK 精确版本未全部提取 |
| 02 初始化 | 已观察 | App 启动早期并发初始化 | 224 次 header 写入、首启 42 条 HTTP/1.1 流 | 各 SDK 初始化回调顺序未逐一关联 |
| 03 已有状态 | 已观察 | 清缓存后 data 容器 4.0K；Keychain 项未读取（按约束） | `du`/`find` before-after | Keychain 初始状态未知 |
| 04 远程配置 | 已观察 | `/v3/config/*`、`/v3/configurations`、`sc-sa/config/iOS.conf`、`/sensorsanalytics` 配置 | 响应体明文 | 配置生效版本未与后续行为关联 |
| 05 采集条件 | 部分 | 隐私合规勾选后启动链才出现（`isAgreePp=1`） | `upc.zztfly.com` 请求 | 未做未授权对照 |
| 06 画像采集 | 已观察 | Imei（空/零 UUID）、Idfv、经纬度(MMKV, 0.0)、network | `0x101856934` generateRcSign | 更多画像字段未枚举 |
| 07 特征加工 | 已观察 | RcSign = AES-256-CBC(JSON)；X-Sign = HMAC-SHA256(canonical) | 见字段谱系 | — |
| 08 身份/密钥 | 已观察 | device_id `fc_uuidForDevice`；RSA 密钥对每次启动生成；secret 落 Keychain | `0x1004953d0`、`0x10048e18c` | 私钥不可导出，未验证硬件保护（普通 RSA，非 SE） |
| 09 事件产生 | 部分 | Sensors `AppInstall/$AppStart/$AppRemoteConfigChanged/$AppViewScreen` | h2 `data_list` 解出 | 后续事件未覆盖 |
| 10 队列/批次 | 部分 | 首启 150s 内 4 批；客户端队列实现未静态确认 | h2 4 条 `/sa` | 入队/去重/flush 阈值未知 |
| 11 实际传输 | 已观察 | HTTP/1.1 + h2 + QUIC | SSL 明文 298 条 | QUIC 内容未解 |
| 12 回执语义 | 部分 | `/v2/devices` → `{"result":"success"}`；所有响应 `x-sign-verified: false` | flows.jsonl | 该字段语义未定 |
| 13 回执本地落库 | 已观察 | `aliStsRes`、`deviceToken`、`fc_uuidForDevice` 写 UserDefaults | `me.yidui.plist` | 写入原子性未验证 |
| 14 账号/会话 | 未进入 | 无登录 | — | 登录态整链未测 |
| 15 业务消费 | 未知 | — | — | 无服务端日志 |
| 16 更新/恢复 | 未测 | — | — | 见生命周期矩阵 |

### SDK 登记

| SDK | 初始化/条件 | 配置版本 | ready/失败分支 | 存储/网络栈/域名 | 证据/强度 |
|---|---|---|---|---|---|
| MLRequestSignature | 首启；`/api/v1/signature/key` 成功后 ready | `key_version=v2`，`expireAt`≈28 天 | 未就绪打印 `sign skipped, sdk not ready` | Keychain `com.mltech.requestsignature`/`key_info`；libboringssl | 静态+运行时；强 |
| SensorsAnalyticsSDK 4.9.0 | 首启 | 远程配置 `sc-sa/config/iOS.conf` | unknown | h2 `sc-sa.miliantech.com/sa`，gzip+base64 | 明文；强 |
| RangersAPM / Heimdallr | 首启 | `244941/642548_v3_config.json` | device ID 带过期 | `apmplus.volces.com`，自定义二进制帧 | 部分；中 |
| 腾讯 TuringShield | 首启 | DFC/Entitlement blob | unknown | `mazu.m.qq.com` | 文件痕迹；中 |
| 阿里 FlyVerify | 首启 | — | — | 请求未观察到 | 痕迹；弱 |
| Bugly 2.1.4 | 首启 | — | — | 未见上报 | 痕迹；弱 |
| 广点通 GDT | 首启 | — | — | `a.gdt.qq.com/sdk`，AES-ECB+RSA | 动态命中；强 |
| APMPlus（火山） | 首启 | `settings/get` | — | `apmplus.volces.com` | 明文；强 |

### 画像字段

| 字段 | 生产者 | 采集条件/缺省 | 变换 | 缓存 | 消费者 | 证据 |
|---|---|---|---|---|---|---|
| Imei | device-info 单例 +0x328 | 无 IMEI → `""` 或零 UUID | 直接入 JSON | 无 | RcSign | 解密实测 |
| Idvf | 单例 +0x348 | 首启早期可能为空 | 直接入 JSON | 系统 | RcSign | 解密实测 |
| Longitude/Latitude | MMKV `getDoubleForKey:` | 未授权 → 0.0 | Double→String | MMKV | RcSign | 解密实测 |
| network | 网络状态判定 | wifi/cellular | 直接入 JSON | 无 | RcSign | 解密实测 |
| device_id | `fc_uuidForDevice` | 首启生成 32 hex | 直接作 header/query | UserDefaults | `/v2/devices`、`/v3/aliyun/sts` | plist+抓包 |

## 事件账本与请求回执

| 事件/批次 | 触发与身份 | 入队/持久化 | flush/重试 | HTTP/ACK | 回执落库 | 下游消费 |
|---|---|---|---|---|---|---|
| AppInstall | 首启 | 未知 | 首启 150s 内发出 | h2 200，`crc`+gzip | 未知 | 服务端，不可见 |
| $AppStart | 首启 | 未知 | 同上 | h2 200 | 未知 | 不可见 |
| $AppRemoteConfigChanged | 配置到达 | 未知 | 同上 | h2 200 | 未知 | 不可见 |
| $AppViewScreen | LoginViewController | 未知 | 同上 | h2 200 | 未知 | 不可见 |
| `/stats/events` 自有埋点 | 权限状态变更 | 未知 | 即时 | HTTP 200 | 未知 | 不可见 |

## 材料依赖与服务端状态依赖

| 前置 → 目标 | 依赖 | 字段关系 | 时序/消费者 | 必要性 | 缺省/失败 | 证据 |
|---|---|---|---|---|---|---|
| `/api/v1/signature/key` → `/v2/devices` 带 X-Sign | **材料**：`secret`（RSA 解密 `data.key`） | `secret` 作 HMAC key | 先取 key 后签名 | **已证实必要**（未就绪则跳过签名） | 未就绪 → `sign skipped` | 静态 `0x10048b980` ready 判定 |
| 响应 `domains`/`exempt_paths` → 是否加 X-Sign | **材料**：服务端下发配置 | host∈domains 且 path 非 exempt | 每请求判定 | **已证实参与** | 无配置则不加签名 | 静态 + 抓包 8/8 一致 |
| `secret` 持久化 → 跨启动复用 | **服务端状态**：`expireAt` | Keychain `ServerKeyInfo.expireAt` | 到期刷新 | 候选必要 | 过期 → 重新协商 | 静态字段布局；未测到期 |
| `/v2/devices` → 业务可用 | **服务端状态**：设备记录 | 不可见 | 后续 API | 未知 | 未知 | 无服务端日志 |
| STS 下发 → 上传能力 | **材料**：`access_key_id/secret` | 明文缓存 UserDefaults | 后续 OSS 上传 | 已证实参与 | 无 STS 则上传失败（推断） | 响应+plist |

## 注册状态图

| 事件 | 前置 | 代码/接口锚点 | 输入 | 响应/错误 | 状态写入与下一消费者 | 证据等级 |
|---|---|---|---|---|---|---|
| 生成 device_id | 首启 | `fc_uuidForDevice` | — | — | UserDefaults → header `deviceid` | 强 |
| 生成 RSA 密钥对 | 首启 | `0x1004953d0 SecKeyCreateRandomKey` | RSA/2048 | — | 仅内存 | 强（静态）；私钥不落盘 |
| 密钥协商 | device_id + 公钥 | `POST /api/v1/signature/key` | `public_key: ENC:…`(735B) | `key`(256B)、`key_version=v2`、`domains`、`exempt_paths`、`expire_at` | RSA 解密 → secret → Keychain + self+0xb8 | 强 |
| 设备注册 | SDK ready | `POST /v2/devices` | `device_id=0000…`，RcSign + X-Sign | `{"result":"success"}`，`x-sign-verified:false` | 未知（deviceToken 首启为空） | 强（客户端侧） |
| STS 下发 | device_id | `GET /v3/aliyun/sts?device_id&sign&timestamp` | — | STS 凭据 | UserDefaults `aliStsRes` | 强 |
| 422 重签 | 服务端拒绝 | `0x487bbc` | — | 422 | 刷新 key → 重试带 `X-Sign-Resign:1` | 强（静态）；未实测 |

## 字段谱系

| 字段 | 身份类型 | 来源 | 算法/依赖 | 持久化 | 消费者 | 生命周期 | 证据 | 可复现性 |
|---|---|---|---|---|---|---|---|---|
| `deviceid` | 安装实例 | **本地生成** | 32 hex，非 IDFV/非 UUID 的 MD5（已排除 5 种推导） | `UserDefaults fc_uuidForDevice` | `/v2/devices`、`/v3/aliyun/sts` | 首次启动创建；重装未知 | 强 | 需入参 |
| `RcSign` | 设备画像 | **本地生成** | AES-256-CBC(JSON)，key=SHA256(静态常量)，iv=静态常量 | 不落盘，每次构造 | 全部 API 请求头 | 无（每请求计算） | **8/8 逐字节** | **完全纯算** |
| `X-Sign-Signature` | 请求签名 | **派生** | HMAC-SHA256(secret, 11 段 canonical) | 不落盘 | 非豁免 API | 每请求 | 规则闭合；未逐字节 | 需 `secret` 入参 |
| `secret` | 设备凭证 | **服务端下发**（RSA 加密） | RSA-PKCS#1v1.5 解密 → UTF-8 | Keychain `com.mltech.requestsignature`/`key_info`（明文） | HMAC key | `expireAt`≈28 天 | 强（静态） | 需私钥或已解密值 |
| `data.key` | 服务端下发密文 | 服务端 | RSA-2048 密文 256B | 不落盘 | 解密得 secret | 同 key 周期 | 强 | 需私钥 |
| `deviceToken` | 风险凭证 | 未知（首启为空） | 64 hex（后续观测） | UserDefaults | 请求头 `DeviceToken` | 未知 | 中 | 未知 |
| `aliStsRes` | 临时凭证 | 服务端下发 | 明文 JSON | UserDefaults | OSS 上传 | STS TTL | 强 | — |
| `IDFV` | Vendor 关联 | 系统 | — | 系统 | RcSign `Idfv`、神策 `$identity_idfv` | Vendor 级 | 强 | 需入参 |
| `SDI`（zztfly `user-identity`） | 设备级第三方标识 | 未知（第三方合规 SDK） | 40 hex（SHA1 长度） | 未知 | 仅 `upc/cfgc` 隐私合规请求 | **跨启动稳定**（清 data 后不变） | 中 | 未知 |

## 存储、身份与密钥边界

- IDFV：`4B330116-2918-407A-9F2D-6A1D12E99FCD`，与神策 `$identity_idfv` 一致；Vendor 范围与删除同 Vendor App 后的变化未测。
- IDFA/ATT：未观察到采集（`com.apple.AdSupport.plist` 存在但未见于上报）。
- Keychain：`class=genericPassword`、`service=com.mltech.requestsignature`、`account=key_info`、`accessible=AfterFirstUnlockThisDeviceOnly`、**无 accessGroup、无 synchronizable**；值为明文 JSON `ServerKeyInfo`。**未读取实际值**（按约束）。
- App Group：**无** entitlement；UserDefaults 为 App 私有域。
- 密钥：RSA-2048 由 `SecKeyCreateRandomKey` 生成，属性仅 keyType/keySizeBits，**非 Secure Enclave**、不可导出、仅内存。
- 平台证明：**未使用**（entitlements 无 App Attest / DeviceCheck）。缺失不影响本链。

## 平台证明

- App Attest：未集成（无 `com.apple.developer.devicecheck.appattest-environment`）。
- DeviceCheck：未集成。
- 本链无 Challenge/attestation/assertion；`secret` 为对称密钥，非平台证明。

## 生命周期矩阵

| 事件 | installation ID | IDFV | Keychain 项 | 公钥/设备记录 | 风险 token/session | 证据 |
|---|---|---|---|---|---|---|
| 进程重启 | 不变（UserDefaults） | 不变 | 未测 | 重新协商（私钥内存态） | 未测 | 两次启动 `device_id` 相同 |
| 清 data 容器后重启 | **重新生成** | 不变 | 未读取 | 重新协商 | — | 已执行（本轮） |
| 正常升级 | 未知 | 未知 | 未知 | 未知 | 未知 | 未测 |
| 到期/刷新 | — | — | 未测 | `expireAt` 逻辑已静态确认 | 未知 | 未测 |
| 卸载重装 | 未知 | 可能变（删全部同 Vendor App） | iOS 默认保留 | 未知 | 未知 | 未测 |
| 备份恢复/迁移 | 未知 | 未知 | `ThisDeviceOnly` → 不随备份迁移 | 未知 | 未知 | 静态推断 |

## 能力验收状态

| 场景 | 前置 | 判官 | 实际执行 | 未闭合 |
|---|---|---|---|---|
| 新安装/新身份建立（设备登记） | 清空 data 容器 | `/v2/devices` 200 + `result:success` | **已执行，两次均成功** | 服务端入库不可见 |
| 新安装密钥协商 | RSA 密钥对现场生成 | `/api/v1/signature/key` 200 返回 `key v2` | 已执行 | `secret` 未解密验证 |
| 正常进程冷启动 | 已有 UserDefaults/Keychain | `device_id` 复用 | 已执行（第二次启动） | Keychain 复用未直接观察 |
| 已有会话热启动 | 登录态 | — | 未执行 | 无账号 |
| 自然到期/刷新 | `expireAt` 到期 | 重新协商 | 未执行 | 需等待或改时间 |

## 分层结果与捕获盲区

| 层 | 观察点 | 事实 | 无法推出 |
|---|---|---|---|
| DNS/TLS/QUIC/边缘 | getaddrinfo / SSL / nw_connection / UDP | 17 主机；HTTP/1.1 明文 42 流、h2 11 流、QUIC 272 包 | QUIC 内容；WebView 内流量 |
| 签名/加密 | 静态 + 抓包 | RcSign 纯算 8/8；X-Sign 规则闭合 | X-Sign 未逐字节（缺 secret） |
| 设备登记/账号会话 | `/v2/devices` | 客户端侧成功 | 服务端入库/映射 |
| 行为/业务提交 | — | 未登录 | 无 |

MCP 观察记录：`ios_frida` 两次 spawn（150s / 150s），stop_reason=`one_shot_complete`；`capture/firstlaunch_clean_run1/events.jsonl` 1182 事件、682 blob、0 error。

## 预算与区分实验

| 请求 | 已有尝试（含首次） | 设备/账号 | 响应 | 停止条件 |
|---|---|---|---|---|
| `/api/v1/signature/key` | 2 | 同一设备，两次启动 | 均 200 | 不再重放 |
| `/v2/devices` | 2 | 同上 | 均 `success` | 不再重放 |
| `/v3/aliyun/sts` | 2 | 同上 | 均 200 | 不再重放 |

| 假设 | 支持/反证 | 干预变量 | 预期 | 预算/副作用 | 未执行 |
|---|---|---|---|---|---|
| X-Sign 是否被服务端校验 | `x-sign-verified:false` 恒定 | 篡改签名后观察业务码 | 通过/拒绝 | ≤3 次，改变请求字节 | 未执行 |
| `secret` 是否跨启动复用 | Keychain 持久化 + `expireAt` | 多次启动同一 token | 同 secret | 仅观察 | 未执行 |
| RcSign JSON 字段序是否影响服务端 | 解密后按 JSON 解析 | 不同字段序 | 均接受 | 1–2 次 | 未执行 |

## 交付边界

- 已证：客户端侧设备登记链（密钥协商→注册→STS）可复现；RcSign 纯算；X-Sign 规则闭合。
- 依赖外部材料：`secret`（RSA 解密后值）作为 X-Sign 的 HMAC key 入参。
- 未解：服务端入库/消费、`x-sign-verified` 语义、QUIC 内容、登录后整链、X-Sign 逐字节验证。
- 交付形态：纯算脚本 `scripts/pure_rcsign.py`（已完成）、`scripts/pure_xsign.py`（待 secret 验证）。
- 状态恢复：本轮清空过 data 容器（不可逆，已重新生成 device_id）；设备未重装、未改网络、未删 Keychain。
