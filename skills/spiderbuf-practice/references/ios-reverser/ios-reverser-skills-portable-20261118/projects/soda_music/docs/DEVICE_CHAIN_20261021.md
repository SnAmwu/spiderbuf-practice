# 新设备注册/会话链还原（B3 / task-22）

- 目标：把「新设备 + 新画像 → 纯协议拿到可发请求的会话/设备身份」还原成可执行方案（纯静态 + 抓包，不依赖真机）
- 证据源：
  - 抓包 `projects/soda_music/artifacts/parse_20261021_203713/flows_full.json`（265 flow；启动链 31 条）
  - 模板 `projects/soda_music/artifacts/pure_client/templates.json`
  - 静态 `projects/soda_music/ipa/SchubertAppStore`（VA = fileoff + 0x100000000）
  - 已还原：`docs/REGISTRATION_20261021.md`（B2'/TicketGuard）、`docs/K_SOURCE_20261021.md`（K 需下发）、`docs/PURE_PROTOCOL_LIKE_PLAN.md`（传输/模板）
- 分析脚本：`projects/soda_music/scripts/vm_device_chain.py`（`--flows` / `--static` / `--all`）
- 数据：`projects/soda_music/devirt/device_chain/{startup_chain.json,startup_chain.md,static_identity.json,static_identity.md}`

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **本抓包是"已登录会话"**：第一条 flow（f0001 `/passport/user_info/get_sec_ts/`，t=1792585940.063）就带合法 `x-tt-token`；`device_register`（f0005, .071）在其后 8ms ⇒ 抓包里**没有**"全新设备首次拿 token"的引导链 | 实证 |
| 2 | **device_register 是设备身份的唯一 bootstrap**：`POST /service/2/device_register/`（query `tt_data=a&is_activated=0&…`，body 902B 二进制）→ 响应 JSON 返回 **device_id / install_id / device_id_str / install_id_str / device_token / klink_egdi / dtrait_pk1,pk2 / dtrait_pk1_version,pk2_version / dtrait_version / dtrait_token / new_user / server_time** | 实证（响应全文见 §2.2） |
| 3 | **设备身份归属**：`device_id`、`install_id`、`device_token`、`klink_egdi`、`dtrait_*` = **服务端下发**；`cdid`(UUID 形态)、`openudid`、`IDFV`(=抓包里的 `vid` EAC90915-…)、`IDFA`(占位 `__IDFA__`/全 0) = **客户端侧**材料 | 实证（值来源表 §2.3） |
| 4 | **会话/令牌链**：`x-tt-token`（请求头）→ `/passport/account/info/v2/` 响应头下发**新 x-tt-token + x-tt-token-supplement** → `/passport/token/beat/v2/` 心跳并下发 `sessionid`/`session_tlb_tag` cookie → `/service/1/update_token/`（form 表单，含 device_id/install_id/device 全字段）→ `sdi/get_token`（MSSDK 专用 did/iid token，供 B1 签名体系） | 实证 |
| 5 | **可省项（B4 前置集）**：`/luna/*` 业务列表、`/gkx/api/settings/v3`、`/ky/compliance/*`、`/monitor/*`、`/ies/speed/`、CDN/视频/图片、`app_alert_check`（仅上报，可省）、`/passport/dtrait/sinr/`（指纹上报，可省但影响风控画像）、`/passport/device/trust_users/`（可信设备，可省） | 实证（按依赖必要性） |
| 6 | **外部依赖**：真正的新设备会话获取**需要一次匿名/登录 token 引导**（抓包未覆盖）；`req_sign_ree` 依赖 **K（需下发，task-10）**；请求签名头依赖 **B1**（x-argus/x-medusa 等，TTNet+MSSDK filter 注入）；TicketGuard 依赖 **B2'** | 实证 + 已知依赖 |

---

## 1. 启动链时序（抓包按 req_ts，实证）

| 顺序 | flow | t（偏移） | 方法/路径 | 关键 query/body | 会话材料 | 作用/依赖 |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | f0001 | 1792585940.063 | POST `/passport/user_info/get_sec_ts/` | passport 公共参数 | **x-tt-token**（已在） | 取服务器安全时间（timestamp 校准，供签名/beat） |
| 1 | f0004 | .067 | GET `/luna/launch` | 启动公共参数（battery/亮度/net…） | x-tt-token + `uid_tt_ss` cookie + `x-ss-cookie` | 启动布局/boost 配置（业务可选，但提供客户端配置） |
| 2 | **f0005** | .071 | **POST `/service/2/device_register/`** | query：`tt_data=a`、`is_activated=0` + 公共参数；**body 902B 二进制** | 同上 | **设备身份 bootstrap**：返回 device_id/install_id/device_token/klink_egdi/dtrait 公钥与 token |
| 3 | f0098 | .107 | POST `/service/2/app_alert_check/` | `iid=3366067340315644&device_id=3147246402805212&vid=EAC90915-…&device_token=AAAXJWD5…` | 同上 | 崩溃/告警检查（**可省**） |
| 4 | f0114 | .374 | GET `/service/settings/v3/` | `aid=8478&device_id&iid&device_type&os_version&settings_time` | x-tt-token | 通用设置（TTNet/分享/Turing 等；部分子参数可省） |
| 5 | f0106 | .215 | GET `/get_domains/v5/` | - | 无 token | 域名下发（可用固定域名替代；**可省**） |
| 6 | f0024 | 941.557 | GET `/passport/account/info/v2/` | passport 公共参数（`scene=boot` 等） | x-tt-token | 账号信息（登录态才能通过）；**响应头下发新 x-tt-token + supplement** |
| 7 | f0029 | 941.748 | POST `/passport/dtrait/sinr/` | body `badger_payload_data=<加密设备指纹>` | x-tt-token | 设备指纹上报（dtrait → 影响风控画像；可省但降画像质量） |
| 8 | f0032 | 942.125 | GET `/passport/token/beat/v2/` | `scene=boot&first_beat=0&…` | x-tt-token | 令牌心跳；**下发 sessionid/session_tlb_tag cookie（会话建立）** |
| 9 | f0033 | 942.143 | POST `/service/1/update_token/` | form：`ac/aid/app_name/channel/device_brand/device_id/device_platform/device_type/install_id/…` | 会话 cookie | 注册/刷新 token 与设备字段（**设备身份→会话绑定**） |
| 10 | f0034 | 942.172 | POST `/passport/device/trust_users/` | - | 会话 | 可信设备列表（可省） |
| 11 | f0169 | 944.245 | POST `/sdi/get_token` | `iid=3366067340315644&did=3147246402805212&lc_id&mode=2…`；body 1204B 二进制 → resp 76B 二进制 | sessionid= | **MSSDK sdi token**（B1 签名体系用，MSSDK 专用） |
| 12 | f0070 | 976.254 | POST `/passport/ticket_guard/verify_pub_key/` | body 7595B（`bd-ticket-guard-attest-certs` 等）+ TicketGuard 相关头 | x-tt-token | **B2' TicketGuard 注册/验证链** |

> 关键观察：**f0005 之前没有任何"登录/取 token"请求**，而 f0001 已带 x-tt-token ⇒ 该 token 是**上一次会话缓存**（Keychain/偏好），抓包内没有冷启动首 token 获取链。这是纯协议新设备方案的核心缺口（§4）。

---

## 2. device_register 细节（实证）

### 2.1 请求

- `POST https://api5-lq.qishui.com/service/2/device_register/?<公共参数>&tt_data=a&is_activated=0&…`
- 公共参数（query）：`battery/brightness/charge/font_size/volume/network_speed/os_version/device_type/channel/version_name/version_code/build_number/aid=8478/channel=appstore/…`（与 `templates.json` 的公共参数集一致）
- **body = 902 字节二进制**（`bodies/f0005_req.decoded.bin`，sha256 `e4b08ac7…`；开头 `74 63 05 10 00 00 19 29 68 79…`）。⇒ 是**客户端设备数据封装体**（非 JSON），疑为 protobuf/自定义 TLV + TTNet 层 `tt_data` 加密。**格式未还原**（§6 未解 1）。
- 请求头：`x-tt-token`（既有会话）、`cookie: uid_tt_ss=…`、`x-ss-cookie: d_ticket=…; n_mh=…; odin_tt=…`，以及 TTNet/MSSDK 注入的风控签名头（B1）。

### 2.2 响应（f0005，全文关键字段）

```json
{
  "server_time": 1792585940,
  "device_id": 3147246402805212,        "device_id_str": "3147246402805212",
  "install_id": 4175316134136572,       "install_id_str": "4175316134136572",
  "device_token": "AAAYNSJCVHSXUW…Z7LUO",     // 41B base64-ish（服务端下发）
  "klink_egdi": "AALMfO92Io3hA…OqPom",        // 后续所有请求的公共参数 klink_egdi
  "new_user": 0,
  "dtrait_pk1": "LS0tLS1CRUdJTiBSU0EgUFVCTElDIEtFWS0tLS0t…",   // RSA 公钥(base64 PEM)
  "dtrait_pk2": "LS0tLS1CRUdJTiBSU0EgUFVCTElDIEtFWS0tLS0t…",   // 第二把 RSA 公钥
  "dtrait_pk1_version": "a0", "dtrait_pk2_version": "b0",
  "dtrait_version": 0,
  "dtrait_token": "v0_dBWYyPYtyVIxU0aMhX04LwxvOnyEypkU2/iXGf8…"  // dtrait 加密上下文/密钥（服务端下发）
}
```
- **Set-Cookie: `ttreq=1$559e1134…`**（后续所有请求回带，`Domain=qishui.com`）。
- 交叉证据：`dtrait_pk1/pk2/dtrait_token` 正是 MSSDK 侧 **dtrait 设备指纹加密体系**（见 `docs/VM_20261021.md` §4.3：`dtraitPublicKey1/2`、`dtrait_ciphertext/plaintext`、`bind_dtrait` 等解密字符串）⇒ 设备注册同时下发**指纹加密公钥体系**，后续 `/passport/dtrait/sinr/` 用其加密上报。

### 2.3 设备身份字段：来源与生成规则（实证/推断）

| 字段 | 观测值（本抓包） | 来源 | 规则/证据 |
| --- | --- | --- | --- |
| `device_id` | `3147246402805212`（16 位数字） | **服务端**（device_register 返回） | 服务端分配；后续所有请求公共参数携带 |
| `install_id` | `4175316134136572`（register 返回）/ `3366067340315644`（多数请求 `iid=`） | **服务端** | 注意本抓包含 **两个 iid 值**：`iid=3366067340315644` 出现在 app_alert/settings/sdi；register 返回 `install_id=4175316134136572`。→ 疑为"旧 iid（缓存）vs 新注册 install_id"或双账号/iid 轮换，**需一次注册对照确认**（未解 3） |
| `device_token` | `AAAYNSJCVHSXUW…`（register 返回，41B） / `AAAXJWD5VDQQ3…`（app_alert 旧值） | **服务端** | 注册/激活后服务端下发，用于 app_alert/sdi 等 |
| `klink_egdi` | `AALMfO92Io3hA…` | **服务端** | 注册返回，后续所有公共参数复用 |
| `cdid` | `16857054-9FA5-4C17-A3C7-9DDCF932103A`（UUID 形态） | **客户端生成** | 首次启动生成并持久化（标准 `CDID` 语义）；抓包恒定 |
| `openudid` | 抓包公共参数未直接出现（query 中多为空 `openid`）；静态二进制有 `openudid` 字符串 | **客户端生成** | 经典 OpenUDID 方案（40hex/随机持久化），本次抓包未携带 |
| `IDFV`（=抓包 `vid`） | `EAC90915-B15A-4F68-A24E-AA7BE219E46D` | **客户端/系统** | `vendor identifier`，同一 vendor 恒定；`vid` 与 `idfv` 同值即证据 |
| `IDFA` | `__IDFA__`（模板占位） / `00000000-0000-0000-0000-000000000000` | **客户端/系统** | 未授权或占位；纯协议可用全 0 |
| `aid` | `8478`（汽水音乐）；`4263`/`3216` 为其它 SDK 宿主 | 常量 | 汽水 = **8478**（所有主链请求）|
| `tt_data` | `a` | 常量 | device_register 专用参数（疑表 body 编码/加密版本） |

### 2.4 会话/令牌材料（响应头与 cookie）

- **x-tt-token**：请求头携带；`/passport/account/info/v2/` **响应头**返回新 token（`003f9d81…6b4e…`）+ `x-tt-token-supplement`（`025ae9b4…`）；`/passport/token/beat/v2/` 再刷新
- **cookies**：`ttreq=1$…`（register 下发）、`odin_tt`（settings 请求携带）、`sessionid=`（beat/update_token 后出现，值在抓包中为空但 `session_tlb_tag` 非空）、`session_tlb_tag=sttt|14|…`、`uid_tt_ss`、`x-ss-cookie`（`d_ticket`/`n_mh`/`has_biz_token=false`/`is_staff_user=false`）
- **判据**：`has_biz_token=false` ⇒ 本会话是**普通用户态**（未做 biz token 升级）；`d_ticket` 是 passport 侧票据

---

## 3. 静态定位（VA 证据，`devirt/device_chain/static_identity.*`）

### 3.1 关键字符串（`__TEXT,__cstring`，可直接下断/搜引用）

| 字符串 | VA（首现） | 说明 |
| --- | --- | --- |
| `/service/2/device_register/` | `0x10eef1fa6`（另一处 `0x10eef1ffc`） | 注册 URL（服务端地址常量） |
| `device_register` | `0x10ea7cde0`、`0x10eef1fb1`、`0x10eef2007` | 请求/日志/字段名 |
| `install_id` | `0x10e9d3585`、`0x10ea50f36`、`0x10f11c72e`、`0x10f1725c2`、`0x10f172f32`、`0x10f172f5a`（另有 `__objc_methname` 2 处） | 参数/字段/响应解析 |
| `x-tt-token` | `0x10ea57396`、`0x10ed2f5d2`、`0x10f1713f6`、`0x10f1726c5`… | 令牌头名（多处常量） |
| `klink_egdi` | `0x10eab6ec0`、`0x10f07cafa` | 注册下发字段名 |
| `new_user` | `0x10ea7bc61`、`0x10ea894d3`… | 注册响应解析（与 device_register 常量同区 0x10ea7b-0x10ea9a） |
| `tt_data` | `0x110115a35`（`__objc_methname`） | 注册请求参数（body 编码开关） |
| `dtrait_token` | 静态无明文（响应字段名由服务端 JSON 驱动） | 与 MSSDK dtrait 解密字符串体系对应 |

### 3.2 ObjC 类（`__objc_classname` 前缀扫描，`devirt/device_chain/static_identity.json`）

| 前缀 | 数量 | 与 B3 关系 |
| --- | --- | --- |
| `BDInstall` | 38 个类 | **设备注册/安装身份核心**（install_id/device_id/设备激活、dtrait 采集都在此域） |
| `TTAccount` | 40 个类 | passport 账号/token 管理（x-tt-token 缓存、登录态） |
| `TTNetwork` | 13 个类 | 请求 pipeline（公共参数/头注入，B1 依赖点） |
| `BDTGTicket` / `TicketGuard` / `BDTGCert` | 2 / 1 / 2 | B2' TicketGuard（注册/证书） |
| `BDTracker` | 40 个类 | 埋点（与 B3 无关，可忽略） |
| `BDToken` / `TTDevice` / `BDDevice` / `Passport` / `Session` | 1 / 2 / 1 / 2 / 4 | token/设备/passport/session 辅助类 |

> 细化到方法级（如 `+[BDInstall installID]`、`+[BDInstall cdid]`、`-[TTAccount token]` 的 IMP VA）需要跑 `scripts/vm_objc.py --prefix BDInstall,TTAccount` 的完整方法表（本轮时间盒未展开，见 §6 下一步）。

---

## 4. 账号/会话策略（纯协议可行性）

### 4.1 抓包所证：会话已存在 + 可刷新（**可复用**）
- 抓包里 `x-tt-token` 从第一条 flow 就有效；`/passport/account/info/v2/` 与 `/passport/token/beat/v2/` 都能**成功刷新**（200）⇒ **只要持有一个合法 `x-tt-token` + 配套 cookie（ttreq/odin_tt/uid_tt_ss），就能纯协议维持会话**。
- `x-tt-token`/`x-tt-token-supplement` 由 passport 响应头下发，**复用条件**：同一账号、同一设备身份（device_id/install_id 需与会话绑定一致）、token 未过期；`/passport/token/beat` 用于续期。

### 4.2 新设备首次获取 token（**抓包未覆盖**，需补证）
- 抓包内**没有**登录/匿名 token 获取请求 ⇒ 冷启动首 token 获取链**未观测**。候选路径（按 passport 常规）：
  1. **匿名/设备 token**：passport 用 `aid/device_id/install_id` 参数在首次启动时下发设备级 token（可能走 `/passport/token/beat/v2/?first_beat=1` 或 `/passport/device/*`）；抓包里 `first_beat=0` 说明非首次。
  2. **短信/一键登录**：`/passport/mobile/sms_login/`（`tt_net_config.config` 的 session_url 就是它）——**外部依赖（短信验证码/运营商）**，纯协议不可行。
  3. **账号会话复用**：直接复用已有 `x-tt-token`（推荐，最省）。
- ⇒ **纯协议"全新设备 + 全新画像"在无账号前提下不可闭环**（除非服务端允许匿名设备 token 自助下发，需一次冷启动抓包验证）。

### 4.3 账号维度依赖表

| 目标 | 是否可纯协议 | 依赖 |
| --- | --- | --- |
| 设备身份（device_id/iid/device_token） | **是**（首次匿名 register，需合法 x-tt-token 或匿名 token） | B1 签名头（TTNet filter 注入）+ body 编码格式（未解 1） |
| 会话维持（刷新/续期） | **是** | 已有 x-tt-token + cookies |
| 新账号会话（无已有 token） | **否/需补证** | 短信/一键登录或匿名 token 自助链（未观测） |
| 点赞等业务 | 依赖 B1（x-argus/x-medusa 等签名头）+ K（req_sign_ree，需下发） | B1 + task-10 结论 |

---

## 5. pure_client「新设备启动 + 会话」伪代码（含依赖标注）

```python
# ============ 阶段 0：客户端材料（本地生成/系统可取） ============
prof = {
  "aid": 8478, "channel": "appstore", "app_name": "luna",
  "version_name": "21.1.0", "version_code": 100211010, "build_number": 100211010,
  "device_platform": "iphone", "device_type": "iPhone10,3", "os_version": "16.7.15",
  "cdid": uuid4(),                 # 客户端生成/持久化
  "openudid": rand40hex(),         # 客户端生成（本次抓包未用到）
  "idfv": uuid4(),                 # = 抓包 vid（同一 vendor 恒定）
  "idfa": "__IDFA__",              # 占位
}
session = {"x_tt_token": None, "ttreq": None, "odin_tt": None, "uid_tt_ss": None}

# ============ 阶段 1：会话引导（缺口，需已有 token 或补抓冷启动） ============
# 方案 A（推荐/已验证）：复用已有 x-tt-token（同账号同设备）
# 方案 B（未证）：匿名设备 token 自助下发 —— 需抓一次全新安装首启（目标：first_beat=1 的 token/beat）
# 方案 C（不可纯协议）：短信/一键登录
assert session["x_tt_token"] or "anonymous bootstrap unknown"   # ← 外部依赖点

# ============ 阶段 2：设备身份 bootstrap（本任务核心，已还原） ============
body = build_device_register_body(prof, {"tt_data":"a","is_activated":0})  # 902B 二进制，格式未解
r = POST("https://api5-lq.qishui.com/service/2/device_register/",
         query=common_params(prof) | {"tt_data":"a","is_activated":0},
         headers={"x-tt-token": session["x_tt_token"],
                  "cookie": ...} | sign_headers(),        # ← B1 依赖
         body=body)
dev = r.json      # device_id / install_id / device_token / klink_egdi /
                  # dtrait_pk1,pk2 / dtrait_pk*_version / dtrait_version / dtrait_token
prof.update(device_id=dev["device_id"], install_id=dev["install_id"],
            klink_egdi=dev["klink_egdi"], device_token=dev["device_token"])
session["ttreq"] = r.set_cookie("ttreq")

# ============ 阶段 3：启动配置（可裁剪） ============
GET("https://api5-lq.qishui.com/luna/launch", query=common_params(prof))     # 业务可选
GET("https://is.snssdk.com/service/settings/v3/",
    query={"aid":8478,"device_id":prof["device_id"],"iid":prof["install_id"],
           "device_type":prof["device_type"],"os_version":prof["os_version"],
           "settings_time":int(time())})                                     # 设置必取子集

# ============ 阶段 4：passport 会话（复用/刷新） ============
GET("/passport/account/info/v2/", query=passport_common(prof))   # 响应头 → 新 x-tt-token + supplement
GET("/passport/token/beat/v2/",  query={"scene":"boot","first_beat":0}|passport_common(prof))  # → sessionid/session_tlb_tag
POST("/service/1/update_token/", form={**prof_form(prof)})       # 设备字段→token 绑定

# ============ 阶段 5：B1/B2' 依赖链（后续模块） ============
# sdi/get_token（MSSDK did/iid token）——B1 签名体系的前置材料
# ticket_guard/verify_pub_key + register ——B2'
# 然后才可发点赞等业务（需 B1 头 + K 下发后的 req_sign_ree）
```

### 5.1 材料清单（pure_client 需要的输入）

| 类 | 材料 | 来源 | 必需性 |
| --- | --- | --- | --- |
| 客户端常量 | aid=8478、channel、app_name、version/build、device_platform/device_type、os_version、公共参数（battery/brightness/charge/volume/font_size/network_speed…） | `templates.json` + `capture` | 必需 |
| 客户端身份 | cdid(UUID)、openudid、idfv/vid、idfa 占位 | 本地生成 | 必需 |
| 会话 | x-tt-token、x-tt-token-supplement、cookie(ttreq/odin_tt/uid_tt_ss/sessionid/session_tlb_tag) | 复用已有或补抓冷启动 | **必需（缺口）** |
| 服务端下发 | device_id/install_id/device_token/klink_egdi/dtrait_pk1,pk2/dtrait_* | device_register 响应 | 必需 |
| 时间 | 服务器安全时间（get_sec_ts） | f0001 | 必需（签名/beat） |
| 签名 | B1 头（x-argus/x-gorgon/x-medusa/x-helios/x-ladon/x-khronos）+ K | B1 攻关 + task-10（K 需下发） | 必需 |
| TicketGuard | B2' 注册材料（REE-only 可软件化） | REGISTRATION 文档 | 业务需要时必需 |

### 5.2 与 B1 / B2' 的依赖关系

- **B1（风控签名头）**：所有业务请求（含 device_register 自身可能有 `x-argus` 等）需 TTNet+MSSDK filter 注入；`sdi/get_token` 提供的 did/iid token 是 MSSDK 签名的输入之一 ⇒ 顺序上 **sdi 在业务签名之前**。
- **K（task-10）**：`req_sign_ree` 的 HMAC key 需服务端/KMS 下发；B3 的会话链拿到会话后，业务请求仍需此 K。
- **B2'（TicketGuard）**：`/passport/ticket_guard/verify_pub_key/` 在启动链尾部（f0070，t≈976s），REE-only 分支可软件化；业务若校验 TG 需先完成。

---

## 6. 未解 / 下一步

| # | 未解 | 建议下一步 |
| --- | --- | --- |
| 1 | **device_register 请求 body 格式**（902B 二进制，开头 `74 63 05 10`；`tt_data=a`） | ①用 `bodies/f0005_req.decoded.bin` 做熵/结构分析（TLV/protobuf 猜测）；②静态找 body 构造点：搜 `tt_data`/`device_register` 字符串 xref（需按 `__cstring` 精确 xref，本轮 `adrp+add` 未命中 → 多为 CFString/常量槽间接引用）；③运行期 hook TTNet `TTNetworkManager` 请求体（soda-dynamic） |
| 2 | **新设备首 token 获取链** | 抓一次**全新安装冷启动**（目标出现 `first_beat=1` / `/passport/*` 无 token 请求），确定匿名 token 是否自助下发；否则标注"需短信/一键登录"外部依赖 |
| 3 | **iid 双值之谜**（3366067340315644 vs register 返回 install_id 4175316134136572） | 对照 register 前后请求的 iid；检查 BDInstall 的 `installID` 生成/迁移逻辑（`doc` §3.2 类域） |
| 4 | 方法级 VA（`+[BDInstall installID]`/`cdid`、`TTAccount` token 缓存） | 跑 `vm_objc.py --prefix BDInstall,TTAccount` 全方法表，按 selector 过滤 device/token/install/cdid，记 IMP VA |
| 5 | `dtrait_token` 用法（是否即 MSSDK 的 `client_key`/KMS 材料） | 与 task-10 的 `tt_net_config.config` `client_key` 对照；运行期 dump `/passport/dtrait/sinr/` 明文 |

---

## 7. 复现命令

```powershell
# 启动链时序 + 设备身份轨迹
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm_device_chain.py --flows
# 静态：关键字符串 VA / xref / ObjC 类域
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm_device_chain.py --static
# 一步全做
.\.venv\Scripts\python.exe projects\soda_music\scripts\vm_device_chain.py --all
```

产物：`projects/soda_music/devirt/device_chain/{startup_chain.json,startup_chain.md,static_identity.json,static_identity.md}`
