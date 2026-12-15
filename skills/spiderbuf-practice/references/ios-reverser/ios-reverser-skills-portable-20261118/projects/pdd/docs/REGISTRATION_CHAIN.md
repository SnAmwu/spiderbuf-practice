# PDD 8.28.0 设备注册全链：传输层/网络层动态取证报告

- 目标：拼多多 8.28.0（bundle `com.xunmeng.pinduoduo`，build `202610181455`，TestFlight 分发）
- 设备：iPhone 7 Plus（`iPhone9,4`），iOS 15.8.8，jailbroken（Dopamine），Frida 魔改 27045
- 方法：**清缓存 → 冷启动**（kill → spawn → attach → resume）注入 `hooks/pdd_full_capture.js`，抓 **240 秒**全栈明文（自建 OpenSSL 记录层 + 系统 libboringssl + 网络层），用 `scripts/parse_flows.py` 离线还原 h1/h2 flow
- 关键操作要求（用户指出的坑，已实测验证）：**抓注册链必须先清 App 缓存再冷启动**。缓存不清时设备记录类请求被本地状态掩盖（3 次温启动均未出现 `galen/app_device/record`）；清缓存后首启立即抓到该注册上报。
- 证据强度约定：**强**=本机实测且服务端回显/回包互证；**中**=本机实测单一侧证据；**弱**=静态/推断；**未知**=未观察

> 前提说明：本机设备**已完成过注册**（本地已有 install_token/risk_token/pdd_id），且规则禁止清 Keychain/重装/换账号。本轮清的是**缓存层**（Caches/Cookies/HTTPStorages/WebKit/PinduoduoPrivate 等），保留 Preferences/App Group/MMKV/Keychain；因此抓到的是“缓存被清后的注册记录重新上报 + 服务端 cookie 重签发 + 风控参数消费链”，不是全新设备首装。首装差异见 §7。

## 1. 结论摘要

1. **注册记录上报点是 `POST api.pinduoduo.com/api/galen/app_device/record`**（清缓存后首启必现，明文 JSON，回包 `{"success":true,"error_code":1000000}`）。上传内容为完整设备/推送/环境画像：
   `uuid(设备 UUID) + vender_id(IDFV) + device_token(APNs 64hex) + voip_token + device_model + system_version + is_loc_enabled + time_sensitive + live_activity_enabled + lock_screen + is_push_enabled + push_auth_status + notice_center + is_ct_enabled + banner + action + pdd_id + log_time + platform`。
2. **四类身份材料贯穿全链**：
   - 服务端下发：`api_uid`（cookie，本次清缓存后实测**每个响应 `Set-Cookie` 新值**，一次启动出现 12 个不同值；客户端对后续请求复用其中一个）、`pdd_id`（`etag` 头 + `app_device/record`/meta 接口 body，服务端回显）、`pdd_vds`（m.pinduoduo.net cookie）；
   - 本地安装态：`install_token`（36 字符 UUID，App Group；请求 query/body/cookie 携带）；
   - 每请求风控凭证：`rctk`(`rctk_ts`+32hex `nonce`+`rctk_rpkg`) + `rctk-sign`(44B base64) + `anti-token`(67 字符，`1ac` 前缀)；
   - 设备硬件/系统：`uuid`、`vender_id`(IDFV)、`device_token`(APNs)、机型/系统/网络/屏幕等。
3. **温启动 vs 清缓存冷启动抓到的端点不同**（实测差异，重要）：
   - 温启动（缓存保留）：`/project/meta_info`（9.2KB 加密 data）、`/api/phantom/gbdbpdv/extra`（22KB encryptInfo）、`/api/aquarius/hungary/global/homepage`（IPv6/system_file_time 指纹）；
   - 清缓存冷启动：`/api/galen/app_device/record`（明文设备注册记录）+ 新 api_uid cookie 重签发；meta_info/phantom 本轮未出现（受本地缓存/状态门控）。
   → 结论：**两类启动都要抓**；注册记录明文链必须清缓存，加密上报链用温启动补。
4. `device_token`（64 hex）与静态 `NSUserDefaults.__DEVICE_TOKEN__`（前 6 位 `278ed6`）**同值**；APM protobuf 中的 `did=0C3C3726-…` 与 `app_device/record.uuid` **同值** → 静态/动态/埋点三侧互证（强）。
5. 仍未解：meta_info/phantom 加密体算法、rctk/rctk-sign/anti-token 生成算法、首装注册序列（需可重置设备）、Keychain 动态存储（hook 风险高，见 §7）。

## 2. 清缓存冷启动协议（本轮实测步骤）

只在**缓存层**操作，保留注册态；前后对 `Preferences`/App Group plist 做 sha256 比对，证明身份材料未变。

清理目录（容器 `/var/mobile/Containers/Data/Application/FCD13F7E-ACB3-4805-956B-AEE621CD9FD4/`）：

```
Library/Caches              (NSURLCache Cache.db、日志、lego bundle 等)
Library/Cookies             (Cookies.binarycookies)
Library/HTTPStorages
Library/WebKit
Library/SplashBoard
Library/com.xunmeng.pinduoduo_ammcomponents
Library/PinduoduoPrivate    (含 user.LuaLastUploadDeviceInfo 归档 —— 设备信息“上次上报”缓存)
Documents/com.pdd.legoLibCaches
tmp
```

**保留**：`Library/Preferences/com.xunmeng.pinduoduo.plist`（含 `__DEVICE_TOKEN__`、`client_ip_info`）、App Group
`group.com.xunmeng.pinduoduo`（`install_token`/`risk_token`/`curPddId`）、`Documents/mmkv/*`（含 keychain 缓存键）、Keychain。

实测：清理前 `Caches 10948KB`、`WebKit 228KB`、`Cookies 4KB`、`HTTPStorages 96KB`、`PinduoduoPrivate 60KB`；清理后各目录 0。
`Library/Preferences/com.xunmeng.pinduoduo.plist` sha256 `dce770d4bd463b0b` 与 App Group plist sha256 `5ec918455f9b50e8` **清理前后一致**。

复现：`scripts/pdd_cache_clear.py`（`--dry-run` 只列大小；默认 kill App → 清缓存 → 校验大小与保留项 hash），随后执行 `scripts/pdd_full_capture_run.py --seconds 240`。

## 3. 注册记录上报（核心证据，清缓存冷启动 240s）

### 3.0 最新整合轮（2026-10-21 17:15:07，单轮同时覆盖两类启动链）

`capture/pdd_full_20261021_171507.jsonl`（240s，清缓存冷启动）：**337 条 ssl 记录、31 条 h2 连接、70 条请求/响应、100% 成对、全部 200**；同一轮里同时出现：
- `device_record` 1 条（`POST /api/galen/app_device/record`，17:15:12.091，570B→60B，timeline #13）；
- `meta_info` 2 条（`/project/meta_info` 9152B 密文 → 回 `pdd_id/app_info/ext_data`；`meta.pinduoduo.com/one-gateway` 423B）；
- `phantom` 2 条（`/api/phantom/gbdbpdv/extra` 890B + 21001B encryptInfo → 各 82B）；
- `config` 6 条（polemon/grayscale/countries/video config/app_config 等）；
- 首页指纹 `POST /api/aquarius/hungary/global/homepage`（app_context 设备环境）；
- bootstrap 12 条（homepage hub 带 install_token、cells、message_box、luther、_stm 等）。

离线整理：`scripts/registration_chain_transcript.py` 已按连接（TLS 栈+SNI）成对输出请求/响应：
`artifacts/chain/transcript_20261021_171507.json`（sha256 前缀 `acaeda0a32458ffd`）与
`artifacts/chain/REGISTRATION_TRANSCRIPT_20261021_171507.md`（sha256 前缀 `38928c83f6fd94df`）；
时间线/阶段标注见 `artifacts/chain/run_171507.log`。该轮另含 2 条“无 HTTP 消息连接”（只有 h2 连接级帧），已标 not_captured 原因，未伪造响应。

### 3.1 `POST api.pinduoduo.com/api/galen/app_device/record`

- 请求头（同业务请求套件）：`etag=imjn1yym`、`rctk=…&rctk_ts=1792572932116&rctk_nonce=C4404FB4…&rctk_rpkg=0`、`rctk-sign=fKWl9BYS…=`(44)、`anti-token=1acCV1o7…`(67)、`x-pdd-queries=…model=iPhone 7 Plus…`、`p-appname=pinduoduo`、`p-proc-time=1114`、`pdd-config=V4:002.082800`。
- 请求体（明文，实测原文）：

```json
{"user_trace_vo": {
  "app_version": "8.28.0",
  "ext": {
    "uuid": "0C3C3726-7974-4611-8A25-A8702C447E4A",
    "is_loc_enabled": "2", "time_sensitive": "0",
    "system_version": "15.8.8",
    "live_activity_enabled": "0", "lock_screen": "0",
    "is_push_enabled": "0", "voip_token": "", "action": 1,
    "device_token": "278ed6…（64 hex，APNs token）",
    "banner": "0", "push_auth_status": "0", "notice_center": "0",
    "is_ct_enabled": "2",
    "device_model": "iPhone9,4",
    "vender_id": "B80AF9A6-96C0-48C7-8416-0A28ED15CCD9"
  },
  "pdd_id": "imjn1yym", "log_time": 1792572932106,
  "user_id": "", "platform": "iOS"
}}
```

- 响应：`{"success": true, "error_code": 1000000}` + `Set-Cookie: api_uid=CiOOL2rYfgeYtQC1qkXFAg==; domain=.pinduoduo.com`。
- 字段与静态证据互证：`device_token` = NSUserDefaults `__DEVICE_TOKEN__`（静态前 6 `278ed6`）；`uuid` = APM protobuf 的 `did`（另一轮抓包 `0C3C3726-…`）；`vender_id` 为 IDFV（与 IDFA 区分）。

### 3.2 api_uid：服务端按响应签发

- 清缓存后首个请求无 `api_uid` cookie；随后每个响应都带
  `Set-Cookie: api_uid=<16B base64>; expires=2037; domain=.pinduoduo.com; path=/`，本次启动共 **12 个不同值**（值形如 `CicFwGrYf…`、`CiyvX2rY…`）。
- 客户端会把其中某值写入后续请求（实测 `m.pinduoduo.net` 的 `_stm` 请求带 `api_uid=CidPv2rY…` + `pdd_vds=gaLLNyiL…` + `ETag=imjn1yym` + `install_token=80564A3C…`）。
- 结论：`api_uid` 属**服务端下发**（强），且疑似“每响应轮换/每设备多值”；客户端缓存与选值策略未验证（未知）。

## 4. 温启动补充链（缓存保留，前几轮 150s）

这些在清缓存冷启动本轮未出现，但温启动反复出现，属于注册/风控的加密上报侧：

| 接口 | 请求特征 | 响应 | 强度 |
|---|---|---|---|
| `POST api.pinduoduo.com/project/meta_info` | body `{"data2":"1","data":"<9.1~9.2KB 密文>"}`，同套 rctk/anti-token | `app_info{cur_version 3.40.0, api_domain http://api.yangkeduo.com, app_domain http://app.yangkeduo.com, chat_service ws://ws.yangkeduo.com/}`、`pdd_id=imjn1yym`、`ext_data{access_type, extra_access_array, phantom_span, racer, access_type_array, extra_access, phantom_config}` | 强（回显）/加密体未知 |
| `POST api.pinduoduo.com/api/phantom/gbdbpdv/extra` | body `{"encryptInfo":"{\"key\":\"<88B b64>\",\"data\":\"<~22KB b64>\"}"}` | `{"server_time":…,"pdd_id":null,"ext_data":{}}` | 强（链路）/加密体未知 |
| `POST api.pinduoduo.com/api/aquarius/hungary/global/homepage` | `app_context{idfa_mode:2, footprint:[], contacts_auth:2, local_ipv6{en0:[3 个 IPv6]}, paid{system_file_time, device_launch_time, file_time1}, accessible_mode, location_service, login_count}` + `business_context{install_token, idfa:""}` | 首页数据 | 中（请求侧） |
| `POST meta.pinduoduo.com/api/app/v2/experiment` | `device_id=imjn1yym`、`install_token`、`digest="B:1:8.28.0:5689E0E77E587E6C:C20D0232335E9F23:2:D3"` | AB/config | 中（请求侧） |
| `POST meta.pinduoduo.com/api/app/v1/bd/query` / one-gateway `component/fetch` | `device_id` + 机型/构建/组件（含 `firm.sec` 1.35.0） | server_time/latest | 强（回包） |

## 5. 字段谱系表（含清缓存轮新增字段）

| 字段 | 实测形态 | 出现位置 | 来源分类 | 判定依据 / 强度 |
|---|---|---|---|---|
| `api_uid` | 16B base64（每响应不同值，单次启动 12 个） | 响应 `Set-Cookie`；后续请求 cookie | **服务端下发（cookie，按响应签发/轮换）** | 清 Cookie 后重新出现；同启动多值；强 |
| `pdd_id` | `imjn1yym`（8 字符） | `etag` 头、`device_id` body、`app_device/record.pdd_id`、meta_info 响应 | **服务端下发 + 本地持久化** | meta_info 回显 + App Group `curPddId` 同值；强 |
| `install_token` | 36 字符 UUID 形态 | homepage query、experiment body、m.pinduoduo.net cookie、`business_context` | **本地安装态（App Group）** | 静态容器同值 + 动态多处携带；中-强 |
| `pdd_vds` | 52 字符 | m.pinduoduo.net cookie（响应 Set-Cookie） | **服务端下发（cookie）** | blank page 响应实测下发；作用未知；中 |
| `rctk` | `rctk_plat=…&rctk_ver=8.28.0&rctk_ts=<13位>&rctk_nonce=<32hex>&rctk_rpkg=0` | 几乎所有 api 请求头 | **本地每请求生成** | 逐请求 ts/nonce 变化；算法未知；中 |
| `rctk-sign` | 44 字符 base64（32B） | 与 rctk 成对 | **本地计算签名** | 逐请求变化；算法未知；中 |
| `anti-token` | `1ac…`（67 字符） | 多数 api 请求头 | **本地安全 SDK（TM/PddSecSDK）** | 逐请求变化；算法未知；中 |
| `uuid` | `0C3C3726-7974-4611-8A25-A8702C447E4A`（36） | `app_device/record.ext.uuid`；APM protobuf `did` | **本地设备 UUID（持久化，具体存储未验证）** | 注册上报 + APM 埋点同值；强（值一致）/存储位置未知 |
| `vender_id` | `B80AF9A6-96C0-48C7-8416-0A28ED15CCD9`（36） | `app_device/record.ext.vender_id` | **系统 IDFV** | 形态/字段名与 IDFV 一致；强（形态+字段） |
| `device_token` | 64 hex（`278ed6…`） | `app_device/record.ext.device_token`；= NSUserDefaults `__DEVICE_TOKEN__` | **平台下发（APNs token）** | 静态动态同值；强 |
| `voip_token` | 空串（本轮） | `app_device/record.ext.voip_token` | 平台下发（PushKit） | 未获取/空；中 |
| push/location/CT/lock 状态 | `is_push_enabled=0, push_auth_status=0, notice_center=0, banner=0, is_loc_enabled=2, time_sensitive=0, live_activity_enabled=0, lock_screen=0, is_ct_enabled=2` | `app_device/record.ext` | 本地系统状态（可查询） | 明文上报；中 |
| `idfa`/`idfv` | 抓包 header 无；business_context `idfa:""` | — | 系统 API | `AMDevice +idfv/+idfa` 类方法存在；本轮未在头出现；弱 |
| `__DEVICE_TOKEN__` | 64 hex | 容器 NSUserDefaults | 平台下发（APNs） | 与 `device_token` 同值；强（现已闭环） |
| `digest` | `B:1:8.28.0:5689E0E77E587E6C:C20D0232335E9F23:2:D3` | experiment body | 本地派生摘要 | 算法未知；弱 |
| `internal_no` | `1792306093665` | meta/experiment/one-gateway body | 本地构建常量（Info.plist 同值） | 静态互证；强 |

## 5.5 静态生产者映射（来自 `docs/STATIC_DEEP_DIVE.md`，RVA 仅 build 202610181455）

| 字段 | 静态生产者/调用链（实测静态，强） | RVA |
|---|---|---|
| 注册请求 | `-[PDDUserTraceManager uploadDeviceInfoWithForceUpdate:action:]` → `0x7694c8` → 载荷构建 `0x769558` → 组装 `0x769d90` → `-[PDDAPIService post:…]` | `0x768f34`/`0x7694c8`/`0x769558`/`0x769d90`/`0x5db72c` |
| `uuid` | `-[AMDevice deviceID]`（实例；类方法 `0x1b630`、`PDDDeviceUtil deviceID 0x41ff4`） | `0x1b620` |
| `vender_id`(IDFV) | `-[AMDevice idfv]` → `UIDevice.identifierForVendor.UUIDString` + NSUserDefaults 缓存键 `pdd_am_device_idfv_6_91_1` | `0x20d40` |
| `device_token`(APNs) | `-[AMUserNotification deviceToken]` ← NSUserDefaults `__DEVICE_TOKEN__`；写入点 `setRawDeviceToken:`（`%02x` hex + `AMDeviceTokenNotification`） | `0x420ec` / `0x206def8` |
| `voip_token` | `-[AMUserNotification voipToken]` ← `__VOIP_TOKEN__` | `0x8b8b4` |
| `pdd_id` | `+[PDDMeta pddId]` / App Group `curPddId` | `0x130a8` |
| `rctk` | `-[PddSignature generateSignatureWithTimestamp:path:access:host:post:get:]` → raw 串 `0x10328c/0x1033a4`；header 注入 `-[AMMCmtAdaptor headersForURL:data:]` | `0x102f7c` / `0x21157e0` |
| `rctk-sign` | `generateSignatureString:post:get:mode:` → 自实现哈希 `0x102740`（块 0x200/输出 0x20 ⇒ **SHA-256 强候选，未逐字节验证**） | `0x103908` / `0x1027dc` |
| `anti-token` | `-[TMAntiToken getAnitTokenWithData:]` ← `getHeadMarkData`（3 段原始数据，首段 “1ac” 候选）；消费 `-[AMHTTPRequest rewrite_httpRequest]` | `0x1a21d7c`/`0x1a21fe0`/`0x73e64` |
| `meta_info` `key/data` | `-[PDDMeta loadMetaInfoWithURL:…]` → `dictForPddIdWithInfo:` → `TMPddId dictForPddIdWithParam:` → 安全 JSON 构造器（`{"key":"%s","data":"%s"}`）；发送 `-[PDDBaseService post:parameters:formBody:onJsonResponse:]` | `0xb4db14`/`0xb61c2c`/`0x1a28984`/`0x1a208a8`/`0x5dda08` |
| `phantom encryptInfo` | `-[PDDMeta reportExtraInfo:config:]` → `TMAsyncReport asyncDataWithParams:turnOn:` → `TMRiskManagement encryptDictionary:`（JSON→gzip）→ `TMPddId pdd_encrypt:` → POST `/api/phantom/gbdbpdv/extra` | `0xb4e868`/`0x1a22cb0`/`0x1a2af6c`/`0x1a28a78` |
| 白盒/VM | `ALWhiteDecryptHelper whiteDecrypt:/firmDecrypt:func:`（静态调用点=Almighty 插件 `model.bin/config.json/filter.js` 解密）→ `PDDAlmighty setupNewFirmWithCompletion:` → `Proxima evalData:`（TACM 字节码 VM） | `0x4add44`/`0x4ad9b8`/`0x762540`/`0x10c6e4` |

判定：`rctk-sign` 由本地自实现哈希产生（①，算法强候选 SHA-256）；`anti-token`/`key/data`/白盒为本地生成但算法未解（未知）；`api_uid`/`pdd_id`/`pdd_vds` 为服务端下发（③）；`uuid`/`vender_id`/`device_token` 为本地/系统状态（②）。白盒主体不在主二进制原生代码，而在 `firm.sec`→Proxima 字节码侧（详见 STATIC_DEEP_DIVE §6.4）。

## 6. 链路分层（生产者→存储→消费者）

```
[服务端下发/刷新]
  ├─ api_uid cookie（清缓存后每响应签发，实测 12 值/启动；后续请求复用）
  ├─ pdd_id（meta_info 回显；本地 App Group curPddId；请求 etag/device_id）
  └─ pdd_vds（m.pinduoduo.net Set-Cookie）
[本地安装态/设备态]
  ├─ App Group: install_token / risk_token / curPddId
  ├─ NSUserDefaults: __DEVICE_TOKEN__(=APNs device_token) / client_ip_info / PddSecSDK-TMSEQ
  ├─ MMKV: kPDDRiskManagementKeyChainIdCacheKey（Keychain ID 缓存；Keychain 明文未读）
  └─ 设备: IDFV(vender_id)、设备 UUID(uuid)、机型/系统/推送/定位/CT 状态
[每次启动（清缓存后首启必现）]
  └─ POST api.pinduoduo.com/api/galen/app_device/record
        ├─ 上传: uuid + vender_id + device_token + voip_token + 设备/推送/锁定状态 + pdd_id
        └─ 回包: success/error_code=1000000；响应 Set-Cookie 刷新 api_uid
[每次启动（缓存/状态保留时）]
  ├─ meta.pinduoduo.com: bd/query, one-gateway component/fetch, app/v2/experiment（device_id+install_token）
  ├─ api.pinduoduo.com: /project/meta_info（加密 data → 回 pdd_id/app_info/phantom 配置）
  ├─ api.pinduoduo.com: /api/phantom/gbdbpdv/extra（encryptInfo 风控上报）
  ├─ api.pinduoduo.com: /api/aquarius/hungary/global/homepage（app_context 指纹：IPv6/system_file_time/device_launch_time）
  ├─ 业务请求统一头: api_uid cookie + etag pdd_id + rctk/rctk-sign + anti-token
  └─ m.pinduoduo.net: install_token/ETag/pdd_vds/api_uid cookie 复用
[消费侧，未验证] 服务端以 app_device/record、meta_info、phantom 何者作为注册/风控判据；未做重放对照
```

## 7. 未解项与下一步

1. **加密体未解**：`/project/meta_info.data`、`/api/phantom/gbdbpdv/extra.encryptInfo{key,data}`、`/video/config/.../x_d1`；容器已确认（`{data}`/`{key,data}`），算法/密钥来源未确认（`key` 88B base64 疑似 RSA-2048 密文，未验证）。
2. **rctk / rctk-sign / anti-token 生成算法未逆向**：需定位 TM/PddSecSDK 生产者并 hook+对拍；目前仅存在性/每请求变化。
3. **首装注册序列未复现**：本轮只清缓存不删身份材料（App Group/Keychain/Preferences 保留）。若要补首装链，需可重置设备/模拟安装环境并获明确允许；不得在现网设备上清 Keychain 试错。
4. **Keychain 动态证据缺失**：run3 尝试 hook `AMMobileKeychain`/`AMDevice` 类方法导致启动异常/会话卡死，已回退；`uuid` 与 `risk_token` 的真实存储位置（Keychain/MMKV/App Group）未动态确认。
5. **`api_uid` 多值/选值策略**：单次启动 12 个不同 Set-Cookie，客户端如何选择/何时复用未解（可能与域名、请求序号、风控有关）。
6. **温/冷启动端点门控条件**：为何清缓存后 meta_info/phantom 不出现、温启动 app_device/record 不出现，未定位到具体缓存文件与判据（候选：`PinduoduoPrivate/user.LuaLastUploadDeviceInfo`、Caches/NSURLCache、MMKV 状态）。
7. `/api/rctk/token/public`（静态候选）仍未在窗口内命中；`xg.pinduoduo.com/api/phantom/_stm` HEAD 200 无 body；与主链关系未知。
8. 长连接/WebSocket（`ws.yangkeduo.com`）、推送 token 服务端回执、`/api/dunkirk/liveactivity/*` 未在本轮窗口命中。
9. FairPlay：主二进制仅 4KB cryptid 区间未解（静态缺口），不阻塞本轮 hook。

## 8. 证据与复现

```powershell
$root='E:\PythonCodeObject1\ios_reverser_opus'
$env:PYTHONIOENCODING='utf-8'
# 1) 清缓存（保留注册态；--dry-run 先看目录大小）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\pdd_cache_clear.py" --dry-run
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\pdd_cache_clear.py"
# 2) 冷启动 + 全栈明文抓包
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\pdd_full_capture_run.py" --seconds 240
# 3) 解析 + 注册链抽取
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\parse_flows.py" projects\pdd\capture\<capture>.jsonl -o projects\pdd\artifacts --tag cacheclear
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\flows_list.py" projects\pdd\artifacts\flows_cacheclear.json
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\cacheclear_registration_details.py" projects\pdd\artifacts\flows_cacheclear.json
```

| 证据文件 | 内容 | sha256 前缀 |
|---|---|---|
| `capture/pdd_full_20261021_171507.jsonl` | **最新整合轮**：清缓存冷启动 240s，337 条 ssl 记录 / 31 连接 / 70 请求全成对；同时含 device_record+meta_info+phantom+首页指纹 | `eafb0a8f514d95f3` |
| `artifacts/chain/transcript_20261021_171507.json` | 请求/响应成对 transcript（含 SNI/栈/网络层标注、chain_stage） | `acaeda0a32458ffd` |
| `artifacts/chain/REGISTRATION_TRANSCRIPT_20261021_171507.md` | 人读版 transcript（脱敏） | `38928c83f6fd94df` |
| `artifacts/flows_cold3.json` | 最新整合轮 66 条 flow（解析器产物） | `3e5a916762e7afb7` |
| `artifacts/chain/chain_index.json` | 4+ 轮 transcript 汇总（capture hash/统计） | —— |
| `capture/pdd_full_20261021_165530.jsonl` | 清缓存冷启动 240s（首次抓到 app_device/record；62 请求 100% 成对） | `b2bd885d8718c879` |
| `artifacts/flows_cacheclear.json` | 上一清缓存轮 61 flow | `c4b8ba208b9c88a2` |
| `artifacts/cacheclear_reg_details.txt` / `cold3_reg_details.txt` | 清缓存轮注册流完整字段 | —— |
| `capture/pdd_full_20261021_164945.jsonl` | 温启动 150s（41 flow，meta_info/phantom） | `ce5bd4634841c371` |
| `artifacts/flows_final.json` | 温启动 41 flow | `241277af297913bb` |
| `artifacts/flows_full1.json` / `flows_full2.json` | 更早温启动轮（experiment/app_context 字段） | —— |
| `binary_analysis/pinduoduo.1a7428ea6d3d2141.raw` | 主二进制（68,003,696B） | `1a7428ea6d3d2141` |
| `docs/static_recon.md` | 静态基线（容器/注册态/字符串） | `aeb351bb683c017e` |
| `docs/STATIC_DEEP_DIVE.md` | 静态深挖（注册/风控/签名/白盒候选 RVA；teammate static-deep 产出） | —— |
