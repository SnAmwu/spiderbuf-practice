# ALGO_ST_DFP —— t.gif sctk 的 `st` 与 `dfp`：st 纯协议获取、dfp 纯算

- 任务：task-12「t.gif sctk 的 st/dfp 纯算化（本地可算或纯协议获取）」
- 执行者：teammate `static-deep`，2026-10-21
- 样本：`projects/pdd/binary_analysis/pinduoduo.1a7428ea6d3d2141.raw`
  （build `202610181455`，sha256 前缀 `1a7428ea6d3d2141`）
- 真机材料：`artifacts/proto_trace/risk_trace_20261021_184109.jsonl`（v3 trace：38 个 sctk 调用、st 38/38、dfp 39/39）
- 交付：
  - `tools/proto_client/tm_signinfo.py` —— **dfp 纯算**（设备风险画像 → dfp，含 selftest）
  - `tools/proto_client/analyse_token.py` —— **st 纯协议获取**工具（请求规格/响应解析/持久化校验，不做网络 IO）
  - `scripts/verify_st_dfp.py` —— 逐项验证器（本次 **8/8 ALL PASS**）
  - `artifacts/algo_st_dfp/TOKEN_REQUEST_TEMPLATE.md` —— **精确请求模板**（headers 全表/默认值/body 值来源/静态 vs 推断分级）
  - `artifacts/algo_st_dfp/TRANSPORT_CLIENT_NOTES.md` —— 给 transport-client 的集成说明（dfp `compute`/st fetch 规格）
  - `artifacts/algo_st_dfp/` —— 反汇编、unicorn 回放、16 项 flags→dfp 矩阵、协议规格、验证报告

## 0. 结论（先看这里）

| 字段 | 分类 | 结论 | 验证 |
|---|---|---|---|
| **`st`**（sctk tail / rctk_token） | **③ 服务端下发**（设备级 token；本地不可计算） | `st = -[PDDAnalyseTokenManager getToken]` 缓存值 ← `updateToken:` 写入的 `AMKVStorage['analyse_token'].token` ← **`POST /api/rctk/token/public`** 响应 JSON `result`；同值镜像到 App Group `risk_token`。首次安装/无缓存时用二进制内置兜底 `pdd_builtin_risk_token`。**精确请求模板见 §2 / `TOKEN_REQUEST_TEMPLATE.md`** | v3: **38/38** 相同、69 字符；与设备 App Group `risk_token` **逐字节相等**；内置兜底常量可二进制复核；请求模板静态齐备（8/8 验证） |
| **`dfp`**（`TMPddId/TMSignSDKInfo.signInfo`） | **① 纯算** | `dfp = base64(8B 自定义 TEA-like hash(8B block))`，`block = 0x21 ‖ flags ‖ 0…0`，`flags` 由 4 个设备风险输入按位组成（越狱/插件/残留/注入，见 §3）。**与 st/post/时间/机型无关** | **unicorn 回放 16/16 flags→dfp 全对**；v3 真机 **39/39** 观测 dfp=`3sx9KrmzAeE=` = flags `0x00` 纯算复现；Python 实现 vs unicorn **16/16** |
| **dfp 干净设备 profile** | ① 纯算 | 未越狱/无插件/无残留/无注入 → `flags=0x08` → **`dfp = GP9MJNBibIU=`**（推导+unicorn 结构验证；本机无干净设备 oracle，见 §5） |

> 该结论修正了两处旧判断：
> 1) 旧「dfp = base64(四个状态原样拼接)」**不成立**：真实实现是 4 个状态 → 1 字节 flags → 8B 自定义 hash → base64（12 字符）。900B 是函数体尺寸，不是输出长度。
> 2) 旧「st 用采集常量即可」只描述了现象；本轮给出**服务端获取接口 + 持久化+兜底完整链**，可纯协议替换。

## 1. `st`：③ 服务端下发 + 纯协议获取

### 1.1 静态证据链（实测反汇编，RVA 基准 `__TEXT` vmaddr `0x100000000`）

| RVA | 符号 | 作用 |
|---|---|---|
| `0x8da98` | `-[PDDAnalyseTokenManager getToken]` | 缓存 getter（size 0x28；`getToken` 返回 ivar token） |
| `0x44904` | `-[PDDAnalyseTokenManager init]` | 从 `AMKVStorage getObjectOfClass:forKey:@"analyse_token"` 取 `stringForKey:@"token" default:`；取不到 → `AMMainBundleInfoService objectForInfoDictionaryKey:@"pdd_builtin_risk_token"`；随后 `startUpdateToken:` |
| `0x4b3dc` | `-[PDDAnalyseTokenManager checkTokenRefreshNeeded]` | 读 KV `time` + 远端配置 `token_expired_interval`（module `analytics`）判断过期 |
| `0x767b78` | `-[PDDAnalyseTokenManager startUpdateToken:]` | 异步触发更新 |
| `0x767bc0` | `-[PDDAnalyseTokenManager updateToken:]` | 把 `@{@"token": x, @"time": @(now)}` 写回 KV key `analyse_token`；并调用 block 写 App Group |
| `0x767d88` | `risk_token_writer`（updateToken block） | `NSUserDefaults(suiteName:"group.com.xunmeng.pinduoduo") setObject:<token> forKey:@"risk_token"` |
| `0x767dd0` | `rctk_token_public_caller` | **获取接口实现**：构造参数 + PDDURLRequest + PDDAPIService 调用（见 §2） |
| `0x1007680b8` | response block | 响应 `stringForKey:@"result" default:nil` → `updateToken:` |
| `0x10301f728` | method 枚举表 | 4 个 CFString：`GET, POST, DELETE, PUT`（枚举 0..3）；本接口传 `1` = **POST** |
| `0x103166398` | CFSTR(base64 host) | base64 解码 = `http://risk-data-clean-api.risk.ft.srv.pdd.net`（HTTP） |
| `0x103166358` | CFSTR(path) | `/api/rctk/token/public`（cstring VA `0x10282d56f`） |

`updateToken:` 的 KV 写入字段：字符串 `'analyse_token'`、`'token'`、`'time'`；
App Group 写入：`'group.com.xunmeng.pinduoduo'`、`'risk_token'`（反汇编实测）。

### 1.2 真机/容器证据（强）

- v3 trace `risk_trace_20261021_184109.jsonl`：`PDDAnalyseTokenManager_getToken` leave **38 条**，token 唯一、**69 字符**：
  `00G476ZEekDUqe1g_YkX40_Gm8spX0vtL1H65Z0VnZ9HtDAgJb3mVGDLDqu2nYd-dkMkd`
- 设备容器 `binary_analysis/container/appgroup/group.com.xunmeng.pinduoduo.plist` 的 `risk_token` 与 trace st **逐字节相等**
  （sha256 前缀 `929a66e016ce4a47`）→ 服务端 token 已被持久化，与静态写入点一致。
- 二进制内置兜底常量 `pdd_builtin_risk_token`（cstring RVA `0x1027bd301`，69 字符
  `005C2sy10hknDE7gVW68ztdyQn-HGdIccfOP0jHUK2EtVG67awhBLbHVBh08B5dOPG4oP`）与本机 live token **不同** →
  live token 是服务端下发值，不是内置常量。
- 该 token 接口在本次全部 13 个抓包文件（`capture/*.jsonl`）中 **0 命中** → 采集窗口内 token 已缓存、未触发获取；
  **在线获取链未在抓包中观测**（如实标注，不伪造请求/响应）。

### 1.3 纯协议获取最小请求链（静态还原，待 e2e 实测）

```
# 前置材料（均已由其它模块纯算/画像提供）
device_id  = AMDeviceInfo.deviceId          # RVA 0x8bbc4
pdd_id     = PDDMeta.pddId                  # RVA 0x130a8
uid        = PDDUserUtil.userID             # 未登录 = ""
app_version= AMAppInfo.appVersion = "8.28.0"

POST http://risk-data-clean-api.risk.ft.srv.pdd.net/api/rctk/token/public
  body(JSON): {"uid":..., "pddId":..., "deviceId":..., "appVersion":...}
  headers: PDDURLRequest 默认头/签名栈（rctk / rctk-sign / anti-token / etag(api_uid,pdd_id) /
           x-pdd-queries …，由纯协议头栈生成）；channelType = 1
  # PDDURLRequest method 枚举 1 = POST（method 表 RVA 0x10301f728）；
  # bodyData = NSDictionary（PDDURLRequest 工厂 setBodyData:）

响应: JSON → dict["result"] = st（69 字符）
落盘: AMKVStorage["analyse_token"]{token,time} + App Group Defaults["risk_token"]（同一值）
```

`analyse_token.py` 提供：

```python
from analyse_token import build_token_request, request_template, parse_token_response, acquire_token, token_parts

req  = build_token_request(uid, pdd_id, device_id, "8.28.0")   # 业务层请求描述
spec = request_template()                                      # 完整模板：headers 表/默认值/body 值来源/证据 RVA
token, resp = acquire_token(send_fn, uid, pdd_id, device_id, "8.28.0")  # send_fn 由 transport 注入
parts = token_parts(token)            # {"tail45": st[:45], "suffix": st[45:], ...}
```

**依赖/未解**（不隐藏）：
1. `risk-data-clean-api.risk.ft.srv.pdd.net` 是 ft 内部域名、且 scheme 为 **HTTP**；可达性/DNS/路由需 e2e 实测。
2. body 序列化：`PDDURLRequest` `_bodySerializationType` 默认 **0 → application/json**（静态），实际 JSON 字节序/Content-Type 需实测。
3. 首次安装 token 空窗：`init` 先取内置兜底常量，`startUpdateToken:` 异步替换；该常量是显式已知值（非计算结果）。
4. 刷新间隔由远端配置 `token_expired_interval` 决定（module `analytics`），不可本地伪造时机。

## 2. 精确请求模板（headers/body/默认值；静态 vs 推断）

完整表格（含每条头的生产者 RVA、值格式、`静态确定/条件/抓包观测/推断` 四级标注）见
**`artifacts/algo_st_dfp/TOKEN_REQUEST_TEMPLATE.md`**，机器可读版为
`analyse_token.request_template()` / `st_protocol_spec.json.request_template`。要点：

**请求行**（静态确定）：`POST http://risk-data-clean-api.risk.ft.srv.pdd.net/api/rctk/token/public`
（scheme/host 由 CFSTR VA `0x103166398` base64 解码；path cstring VA `0x10282d56f`；
method 枚举表 RVA `0x10301f728` → `1=POST`；无 query/pathParams）。

**body JSON**（静态确定字段/值源）：`{"uid","pddId","deviceId","appVersion"}`
← `PDDUserUtil.userID` / `PDDMeta.pddId`(0x130a8) / `AMDeviceInfo.deviceId` / `AMAppInfo.appVersion`；
`_bodySerializationType` 默认 0 = JSON（`init` 0x1ff0c）。

**默认边界**（`-[PDDURLRequest init]` 0x1ff0c）：connectTimeout **10s**、timeout **30s**、
retryCount=`AMMConfig error_retry_count`(module network)、channelType 本请求显式 **1**（默认 2 被覆盖）、
shouldAutoLogin/shouldAutoSetAccountRelatedInfo/shouldCallbackOnMainThread 默认 1。

**请求头模板**（逐项证据见 TOKEN_REQUEST_TEMPLATE.md §4）：

| 分组 | Header | 级别 |
|---|---|---|
| 静态确定格式 | `Accept: */*`、`Accept-Language`、`X-PDD-QUERIES`（`+[PDDRequestHeaderUtil addAditionalHeaderFields:]` **0x15e73ec**，格式串 VA `0x1029131d4`）、`Content-Type: application/json`、`p-appname: pinduoduo`、`p-proc-time`、`User-Agent`（`+[AMNetworkUserAgent getDefaultUserAgent]` **0x16518**，模板串 VA `0x102817793`） | static |
| 条件（配置/登录/灰度） | `x-pdd-info`、`x-b3-ptracer`、`ETag`（=pdd_id，`eTagWithHost:` 0x15e9494）、`Cookie`(api_uid)、`x-client-region`、`x-client-language`、`AccessToken`、`lat`、`X-CHIRU-NORMAL`、`Accept-Encoding: br, gzip`、`Content-Encoding: gzip`、`rctk`、`rctk-sign`、`anti-token` | conditional |
| 抓包观测（同栈其它 API） | `pdd-config`、`x-app-ui`、`t-len/tk-ext/nonce/sver/multi-set/x-p-t/x-p1/x-d-t/x-mmr-id` | observed（本请求=推断） |

**抓包交叉验证**（flows_*.json，307 flows；非本接口）：`x-pdd-queries` 观测
`width=1242.000000&height=2208.000000&brand=apple&model=iPhone 7 Plus&osv=15.8.8&appv=8.28.0&pl=iOS&net=1&dpr=3.000000`
与静态格式串逐字段吻合；UA 观测含 `===  iOS/15.8.8 Model/iPhone9,4 BundleID/com.xunmeng.pinduoduo AppVersion/8.28.0 AppBuild/202610181455`；
`etag` 观测值 `imjn1yym` = `pdd_id`；`rctk`/`rctk-sign`/`anti-token` 形态与静态生产者一致。

## 2.1 头的产生/覆盖顺序（静态确定）

业务 `headers` → `+[PDDRequestHeaderUtil addAditionalHeaderFields:]`（X-PDD-QUERIES）
→ `PDDAPIHeadersExtraInfo.getExtraInfo` → `-[PDDURLRequest rewrite_URLRequestWithBrotliGray:]`（0x15e8504，主体）统一 `setHeaders:`
→ `-[PDDURLRequest prepareDefaultHeaders]`（Accept/Accept-Language）
→ `-[AMHTTPRequest rewrite_httpRequest]`（0x73e64：AccessToken/rctk/rctk-sign/anti-token/endorse）
→ NSURLSession（Cookie/Content-Length/网络层归一化）。

## 3. `dfp`：① 纯算（设备风险画像 → 12 字符 base64）

### 3.1 数据流（`+[TMSignSDKInfo signInfo]` RVA `0x1a2c52c`，size 0x384）

```
1) flags 缓冲 = new u8[5]：buf[0]=0x21, buf[1]=0, buf[2..4]=0
   bit0: +[TMJailbreakInfo jailbreakStatus]（0x1a258f4）== @"1"      → buf[1] |= 1
   bit1: +[TMJailbreakInfo jailPlugin]（0x1a25c98）返回串长度 > 0     → buf[1] |= 2
   bit2: +[TMJailbreakInfo eraseDevicePlugins]（0x1a25d00）长度 > 0   → buf[1] |= 4
   bit3: +[TMRockInfo injectCheck]（0x1a2bcf4）== 0x1bee             → buf[1] |= 8
         injectCheck: getenv("DYLD_INSERT_LIBRARIES")==NULL ? 0x1bee : 0x1bef
2) 8B block = [0x21, flags, 0,0,0, 0,0,0]      （0x1a2c624–0x1a2c684）
3) 8B out = TEA-like hash(block)               （0x1a2c6c8–0x1a2c784）
     v0=0x3298345e, v1=0xed12098f, delta=0x9e3779b9,
     K0=0x3ec96f6a, K1=0xae446e13, K2=0x59bb3928, K3=0xa225c746, 32 轮
     v0 ^= block[0:4]; v1 ^= block[4:8]
     每轮: v0 += ((v1<<4)+K0) ^ ((v1>>5)+K1) ^ (v1+delta)
           v1 += ((v0<<4)+K2) ^ ((v0>>5)+K3) ^ (v0+delta)
           delta += 0x9e3779b9              # 全 32-bit 回绕
4) dfp = base64( out )                          # 8B → 12 字符（含 '='）
```

- `+[TMPddId signInfo]`（RVA `0x1a27a9c`）经 `dispatch_once` 缓存，进程内只算一次（v3 中 TMSignSDKInfo 1 次、TMPddId 38 次，值相同）。
- **dfp 与 st/post/时间/机型/安装态无关**：block 中只有 flags 可变。

### 3.2 4 个输入语义（字节级证据）

| bit | 来源 | 函数 RVA | 判据 | 干净设备取值 |
|---|---|---|---|---|
| 0x01 | `+[TMJailbreakInfo jailbreakStatus]` | `0x1a258f4` | 返回 NSString 与 `@"1"` 相等（内部顺序：系统版本/cydiaCheck/fileVisitCheck/symbolicLinkCheck） | `"0"` |
| 0x02 | `+[TMJailbreakInfo jailPlugin]` | `0x1a25c98` | `NSProcessInfo.environment[@"DYLD_INSERT_LIBRARIES"]` 字符串长度 > 0 | nil/空 |
| 0x04 | `+[TMJailbreakInfo eraseDevicePlugins]` | `0x1a25d00` | 扫描 `/Library/MobileSubstrate/DynamicLibraries/` 与 `/usr/lib/DynamicLibraries/` 拼接串长度 > 0 | `""` |
| 0x08 | `+[TMRockInfo injectCheck]` | `0x1a2bcf4` | `getenv("DYLD_INSERT_LIBRARIES") == NULL` ⇒ 返回 `0x1bee` ⇒ 置位 | env 未设置 |

> 注意 bit3 是「干净位」（无注入时置位），与 bit0/1/2 的「异常位」方向相反——这是二进制的原始语义，已用 unicorn 逐字节验证。

### 3.3 本机观测 dfp 的 profile 解释（重要）

v3 trace 全部 39 条 dfp = `3sx9KrmzAeE=`，唯一对应 **flags=0x00**：
- `jailbreakStatus != "1"`：rootless palera1n 环境未被 PDD 的越狱检查命中（路径检查针对越狱 root 路径）；
- `jailPlugin`/`eraseDevicePlugins` 为空：rootless 下 `/Library/MobileSubstrate/...` 不存在、环境变量为空串；
- `injectCheck != 0x1bee`：**`DYLD_INSERT_LIBRARIES` 存在但为空串**（frida-spawn 进程环境）→ `getenv` 非 NULL 但字符串长度 0（同时满足 bit1=0 与 bit3=0，解开"矛盾"）。

因此：
- **观测设备 profile**（`observed_device_profile()`）→ flags `0x00` → `dfp = 3sx9KrmzAeE=`（与真机 39/39 相同）。
- **干净设备 profile**（`clean_profile()`）→ flags `0x08` → `dfp = GP9MJNBibIU=`。

### 3.4 flags→dfp 全表（unicorn 回放 + Python 双实现逐字节一致）

| flags | dfp | flags | dfp |
|---|---|---|---|
| 0x00 | `3sx9KrmzAeE=`（本机观测） | 0x08 | `GP9MJNBibIU=`（干净设备） |
| 0x01 | `iVqYQSkSoxA=` | 0x09 | `6rVktme6XGA=` |
| 0x02 | `/3wLJtoLf4U=` | 0x0a | `q5aCWw2J5Zk=` |
| 0x03 | `oZTqP/fOb74=` | 0x0b | `bu7aeWOEGzM=` |
| 0x04 | `wsug9tb1sds=` | 0x0c | `w8Y9hgjYDnI=` |
| 0x05 | `GXrCpNO6GMw=` | 0x0d | `kw9pkKoiTXQ=` |
| 0x06 | `cvwLbshLeiA=` | 0x0e | `DlYpTu6l7pQ=` |
| 0x07 | `XEvujxIAdSc=` | 0x0f | `EYbp+TDjUo8=` |

## 3.5 给 transport-client 的 dfp 纯算入口

```python
import sys; sys.path.insert(0, "projects/pdd/tools/proto_client")
from tm_signinfo import compute, clean_profile, compute_clean

dfp = compute(clean_profile())     # -> "GP9MJNBibIU="（干净设备）
dfp = compute_clean()              # 同上快捷入口
```

- 接口：`compute(profile)` / `compute_clean()` / `dfp_from_profile(profile)` / `dfp_from_flags(flags)` / `infer_flags(dfp)`
- profile 4 字段全部显式（不读环境变量）：`jailbreak_status`、`jail_plugin`、
  `erase_device_plugins`、`env_DYLD_INSERT_LIBRARIES`
- selftest：`python projects\pdd\tools\proto_client\tm_signinfo.py --selftest`
  （16/16 flags→dfp + `compute(clean_profile()) == "GP9MJNBibIU="` + 观测 profile `3sx9KrmzAeE=`）
- 集成说明与 st fetch 规格见 **`artifacts/algo_st_dfp/TRANSPORT_CLIENT_NOTES.md`**

## 4. 验证（`scripts/verify_st_dfp.py`，本次 8/8 ALL PASS）

| # | 检查 | 结果 |
|---|---|---|
| 1 | dfp selftest：16 个 flags→dfp 内置表 + 单射 + 干净/观测 profile | PASS |
| 2 | dfp Python vs **arm64 unicorn 回放**（16/16） | PASS |
| 3 | dfp 真机 v3 trace：**39/39** 观测值相同 → 反推 flags=0 → Python 复算逐字节相等 | PASS（39 样本） |
| 4 | st selftest：二进制内置 token 复核 + host base64 解码 + 接口常量 | PASS |
| 5 | st 真机 v3 trace：38/38 相同、69 字符 | PASS |
| 6 | st == 设备 App Group `risk_token`（逐字节） | PASS |
| 7 | st 静态链：path/host/method 枚举表（GET/POST/DELETE/PUT）/响应 key `result`/内置兜底 | PASS |
| 8 | **请求模板**：X-PDD-QUERIES 格式串、UA 模板、7 个关键头名字面串、抓包观测 X-PDD-QUERIES/UA 与模板吻合、`ETag=pdd_id`、默认值（10s/30s/JSON/channelType=1） | PASS |

unicorn 回放方式（`artifacts/algo_st_dfp/emu_signinfo.py`）：直接执行二进制 `0x1a2c52c`，
用 Python shim 替换 4 个风控输入与 `dataWithBytes:length:`/`base64EncodedStringWithOptions:`，
捕获 hash 输入（实测 `2100000000000000`）与输出，16 种 flags 全矩阵与纯 Python 实现一致。

## 5. 验证边界（诚实标注）

1. **st 不在本地计算**：它是服务端 token；本轮给的是「获取链 + 持久化 + 兜底」字段级证据。
   该接口在 13 个抓包文件中 **0 命中**（token 已缓存未触发），因此**请求/响应尚无真机在线样本**；
   纯协议链的可达性、Content-Type、body 序列化仍需 e2e 实测。不得把内置兜底常量当作计算结果。
2. **dfp 干净设备值 `GP9MJNBibIU=` 无干净设备 oracle**：它由二进制算法 + 显式 profile 推导，并经
   unicorn 结构验证（同一函数、同一 hash、flags=8 分支），但没有"未越狱真机"的观测样本对照。
   本机观测样本（flags=0）已逐字节复现，证明算法/编码正确。
3. dfp 的 bit 语义依赖 `TMJailbreakInfo/TMRockInfo` 实现；换 App 版本需重新定位 RVA 与判据。
4. `jailPlugin`/`injectCheck` 同源环境变量、但判据不同（长度 vs getenv 空非空）——空串场景使二者不一致，
   已由 unicorn+真机对拍确认，不是实现错误。
5. **请求模板**：headers 表中 `静态确定/条件` 项来自反汇编（X-PDD-QUERIES/UA 模板已与同栈抓包逐字段对拍）；
   但本接口自身未抓到样本，`条件` 头（rctk/rctk-sign/anti-token/AccessToken/ETag 等）是否在本接口携带、
   以及 body JSON 字节序/Content-Type，仍需 e2e 实测。

## 6. 接入说明（`telemetry_pure.py` 属 algo-risk 范围，本任务**未修改**）

建议在 `telemetry_pure.py` / sctk 生成器中把「模板常量 st/dfp」替换为显式参数：

```python
# --- 纯算 dfp（无设备依赖；显式设备风险画像）---
from tm_signinfo import compute, clean_profile
profile = clean_profile()          # 或由真实设备画像显式传入 4 个字段
sctk_params.dfp = compute(profile)          # 干净设备 = "GP9MJNBibIU="

# --- 纯协议 st（③；由调用方传入已获取的 token，不做网络 IO）---
from analyse_token import token_parts
token = context.st_token           # 由 acquire_token(send_fn, request_template(), ...) 或持久化提供
parts = token_parts(token)
# sctk 公式：tail = parts["tail45"]（= st[:45]）；rctk_token 段 = parts["suffix"]（= st[45:]）
```

新增可选显式参数字段（不隐藏常量）：
`profile={"jailbreak_status","jail_plugin","erase_device_plugins","env_DYLD_INSERT_LIBRARIES"}`
与 `st_token`。若 `st_token` 缺失：**显式报错**或显式选 `BUILTIN_TOKEN`（并标 ③ 兜底），不得静默用观测常量。

### 对 `docs/ALGO_TELEMETRY.md` §2.6 的更新建议（本任务无该文件写权限，未改）

| 字段 | 原分类 | 新分类 | 依据 |
|---|---|---|---|
| `st` | ③ 复用（采集常量） | **③ 服务端下发 + 纯协议可获取**（`POST /api/rctk/token/public`，RVA 0x767dd0；持久化 KV/App Group） | 本文 §1 |
| `dfp` | ② 设备态（拼接猜测） | **① 纯算**（4 输入 → flags → 8B TEA-like hash → base64；与 st 无关） | 本文 §3 |
| sctk 输入 | st ③ + post/ts ① | 不变（`st` 需协议获取；`dfp` 仍非 sctk 公式输入，仅用于可选 `#e2` 扩展段） | — |

## 7. 复现命令

```powershell
$env:PYTHONIOENCODING='utf-8'
Set-Location E:\PythonCodeObject1\ios_reverser_opus

# dfp 纯算自检（16 flags→dfp + compute(clean_profile()) + 干净/观测 profile）
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\tm_signinfo.py --selftest
# st 协议工具自检（内置 token/host/X-PDD-QUERIES 模板/UA 模板/头名复核）
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\analyse_token.py --selftest
# 打印完整请求模板（headers 表/默认值/body 值来源/证据 RVA）
.\.venv\Scripts\python.exe -c "import sys,json; sys.path.insert(0,'projects/pdd/tools/proto_client'); import analyse_token; print(json.dumps(analyse_token.request_template(), ensure_ascii=False, indent=1))"
# 一键验证（8 项）
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_st_dfp.py
# unicorn 回放（16 flags→dfp 矩阵）
.\.venv\Scripts\python.exe projects\pdd\artifacts\algo_st_dfp\emu_signinfo.py --all
```

## 8. 工件清单（`projects/pdd/artifacts/algo_st_dfp/`）

| 文件 | 内容 |
|---|---|
| `st_protocol_spec.json` | st 分类/接口规格/RVA/持久化/刷新/**完整 request_template**/验证数字 |
| `dfp_algorithm.json` | dfp 算法常量、输入语义、16 项 flags→dfp、clean/observed profile |
| `TOKEN_REQUEST_TEMPLATE.md` | **精确请求模板**：headers 全表（静态/条件/观测/推断）+ 默认值 + 抓包交叉验证 |
| `TRANSPORT_CLIENT_NOTES.md` | 给 transport-client 的 dfp `compute` 接口 + st fetch 规格（纯协议、无环境） |
| `verification_report.json` | `verify_st_dfp.py` 8/8 全 PASS 明细（含 request_template 项） |
| `emu_signinfo.py` + `emu_signinfo_matrix.json` | arm64 unicorn 回放器 + 16 flags 矩阵 |
| `python_hash_check.py` | Python hash vs unicorn 16/16 对拍脚本 |
| `disasm_st_dfp.py` / `disasm_st_chain.py` / `disasm_st_extra.py` / `disasm_st_sources.py` | 反汇编生成脚本 |
| `probe_headers*.py` / `probe_template_detail*.py` / `build_specs.py` | 请求头/模板取证与规格生成脚本 |
| `disasm_headers.txt` / `disasm_headers2.txt` / `disasm_headers3.txt` | PDDURLRequest 默认头/头改写/AMHTTPRequest 反汇编 |
| `disasm_template_detail.txt` / `disasm_template_detail2.txt` | init 默认值/eTag/body 序列化/X-PDD-QUERIES/UA/endorse |
| `header_string_xrefs.txt` / `header_callers.txt` / `pddurlrequest_ivars.txt` | 头名字面串 xref/调用点/ivar offset |
| `disasm_st_chain.txt` / `disasm_st_sources.txt` / `disasm_st_extra.txt` / `disasm_st_dfp.txt` | 关键函数带注解反汇编（token 链 / 4 个 dfp 输入 / signInfo） |
| `classes_methods.txt` | PDDAnalyseTokenManager/TMSignSDKInfo/TMJailbreakInfo/TMRockInfo 等方法→RVA |
| `dfp_constants.txt` / `disasm_pddurlreq_*.txt` | dfp 常量表 / PDDURLRequest method 枚举映射与工厂|

> 证据分级：§0 表格中「验证」列有数字的为实测/逐字节验证；§5 列出未解与验证边界。
> 所有 RVA 只对 build `202610181455` 有效；未连接设备、未注入 Frida、未改他人文件。
