# PDD 8.28.0 传输层/网络层 Hook 与明文抓包方法（iPhone 7 Plus / iOS 15.8.8）

> 本文记录 2026-10-21 实测的 Hook 架构、RVA、抓包格式与复现命令。所有 RVA 只对 **PDD 8.28.0 build 202610181455**（主二进制 sha256 前缀 `1a7428ea6d3d2141`，LC_UUID `a54c3a9e-fc1e-3483-9dbd-0da1ed6a7c67`）有效；换版本必须重新定位。
> 证据类型：设备实测（Frida 运行期）+ 静态反汇编定位。未在真机复现的步骤在文中标“设计/未验证”。

## 1. 设备与工具链（实测）

| 项 | 值 |
|---|---|
| 设备 | iPhone 7 Plus（`iPhone9,4`，A10），iOS 15.8.8（Darwin 21.6.0），UDID `RETIRED_DEVICE_UDID…`（完整值见 CLAUDE.md 记录） |
| 目标 | 拼多多 8.28.0，bundle `com.xunmeng.pinduoduo`，进程名 `pinduoduo`，TestFlight 分发（`channel=app store` / `testflight`） |
| Frida | 主机 `.venv` frida **17.15.3** ↔ 设备魔改 `coreservd`（`re.coreload.svc2`）**27045** |
| 本机 relay | `tidevice -u <UDID> relay 27147 27045`（本轮自建，跑完后保留为只读入口；本机 27147 监听） |
| 网络环境 | 设备挂了 Shadowrocket（198.18.x fake-IP / 8.8.8.8:20480 隧道），影响 connect 目标 IP 解读，不影响进程内 TLS 明文 hook |

注意：设备后台挂起的 App **attach 必超时**（Frida `TransportError: timeout`）。本项目的稳定做法是 **kill → `device.spawn` → attach(suspended) → 装脚本 → resume**；证明过 attach 成功需要目标在启动后短窗口内。`get_frontmost_application()` 在锁屏/后台时常返回 None，不能用来判定 App 进程状态。

### 1.1 冷启动必须清缓存（用户经验 + 本轮实测验证）

只 kill 再 spawn（“温冷启动”）不够：本地缓存/状态会掩盖一批注册类请求。实测对比（同版本、同 Hook）：

| 启动方式 | 抓到的注册相关端点 |
|---|---|
| 温冷启动（缓存保留） | `/project/meta_info`（加密 data）、`/api/phantom/gbdbpdv/extra`（22KB encryptInfo）、`/api/aquarius/hungary/global/homepage`（IPv6/时间指纹） |
| **清缓存冷启动** | **`POST /api/galen/app_device/record`（明文设备注册记录，含 uuid/IDFV/APNs token/推送/定位/CT 状态）** + api_uid cookie 重签发 |

因此本项目的标准抓包前置是：`pdd_cache_clear.py`（清 Caches/Cookies/HTTPStorages/WebKit/SplashBoard/组件缓存/PinduoduoPrivate/legoLibCaches/tmp，保留 Preferences/App Group/MMKV/Keychain）→ `pdd_full_capture_run.py`。清理前后需核对 `Library/Preferences/com.xunmeng.pinduoduo.plist` 与 App Group plist 的 sha256 不变，证明注册态未被破坏。两类启动都应抓：清缓存拿注册记录明文链，温启动补加密上报链。

## 2. 上层结论：PDD 有“两套 TLS 栈”（实测）

| 栈 | 承载流量 | 观察点 | 证据 |
|---|---|---|---|
| **A. App 自建 OpenSSL** | `api.pinduoduo.com`、`meta.pinduoduo.com`、`m.pinduoduo.net`、`ccdn/img-*.pddpic.com` 等核心 API/CDN | 主二进制内静态链接 **OpenSSL 1.1.1zg**（字符串 `/private/tmp/lodi-task/583249947/workspace/openssl_src/openssl-1.1.1zg-iOS-arm64`），记录层函数按 RVA hook | 冷启动 150s 抓包：`pddOssl` 123 条记录事件，其中含 `api.pinduoduo.com` 全部明文请求 |
| **B. 系统 libboringssl** | `th-b/th.pinduoduo.com`（埋点）、`xg.pinduoduo.com`（phantom HEAD）、`apm*.pinduoduo.com`（APM）等 CFNetwork/NSURLSession 流量 | 系统 `libboringssl.dylib` 的 `SSL_write/SSL_read`（含 `SSL_get0_alpn_selected`） | 抓包 `libboringssl.dylib` 90 条记录事件；ALPN h2 |

结论：只 hook 系统 `libboringssl.SSL_write/SSL_read`（上一轮 2026-10 之前的通用模板）**会漏掉 `api.pinduoduo.com` 的全部门户/登录/设备链请求**——它们走 App 内置 OpenSSL；必须先定位记录层并 hook。

## 3. App 自建 OpenSSL 记录层定位（静态 + 运行期闭环）

方法：
1. 静态：LIEF 解析主二进制 `__TEXT/__cstring`，用 numpy 向量化扫描 `ADRP+ADD` 找自定义 TLS 日志字符串的引用，结合 `LC_FUNCTION_STARTS` 得到函数入口（脚本 `scripts/find_tls_anchors.py`、`scripts/disasm_report.py`）。
2. 运行期：hook `write/send`，当缓冲区首字节为 TLS record（0x16/0x17 + version 0x03xx）时取 `Thread.backtrace`/fp 链，得到记录层函数在栈上的 RVA。
3. 反汇编确认签名，再到入口 hook 参数。

确定的关键锚点（RVA，相对主二进制 `__TEXT` vmaddr `0x100000000`；运行期地址 = `pinduoduo` module base + RVA）：

| 用途 | RVA | 实测签名 | 说明 |
|---|---|---|---|
| **明文写** | `0x2662c8` | `(SSL *s, int type, const unsigned char *buf, size_t len, ...)` | `type==0x16` 为握手（`buf[0]==1` 时解析 SNI/ALPN）；`type==0x17` 时 `buf/len` 即 **应用层明文** |
| **明文读** | `0x2670b8` | `(SSL *s, int type, ..., unsigned char *buf, size_t len, ..., size_t *copied)` | `type==0x17` 且 `*copied>0` 时 `buf` 为 **解密后明文**；`*copied` 位于第 7 参数（x6） |
| 写路径 thunk | `0x271eb0` | 参数同 write | App 网络层 → `ssl3_write_bytes` 的薄封装（可作交叉验证） |
| 握手连接封装 | `0x1dd6bd0` 附近（`0x101dd6xxx`） | — | 日志含 `SSL_connect error:%d, errno:%d, index:%u, ip:%s` 的 AM 网络 TLS 层 |

验证方式（本轮实测）：`--seconds 150` 冷启动抓包中，`pddOssl` 产出 123 条事件（W 148930B / R 133480B），解析出 41 条完整 flow（含 `api.pinduoduo.com` 请求/响应），证明 hook 参数与读写方向均正确。

## 4. 网络层覆盖

`hooks/pdd_full_capture.js` 同时 hook：

- `connect(fd, sockaddr*, len)`：Darwin `sockaddr` 为 `sa_len@0 / sa_family@1`（不是 Linux 的 u16 family@0）；IPv4/IPv6 目标打印为 `ip:port`（设备处于 Shadowrocket fake-IP 环境时多为 `198.18.x.x`）。
- `getaddrinfo(node, …)`：记录域名解析（含 PDD 的 HTTPDNS 数字 IP 调用）。
- `nw_connection_create(endpoint, params)`：Network.framework TCP 的逻辑 `host:port`（注意 **a0 才是 endpoint**，a1 是 parameters；对 a1 取 hostname 会崩）。
- TLS ClientHello（App 自建栈的 `type==0x16` 记录）：解析 **SNI + ALPN**，连同 `ssl` 指针一起输出，用于把同一连接后续的明文流映射到 host（`alpn` 实测客户端提供 `http/1.1,h2`，服务端协商结果以流首部实际字节为准：h2 有 `PRI * HTTP/2.0` preface）。

实测宿主分布（150s 冷启动，`pdd_full_20261021_164945`）：
- 自建栈：`api.pinduoduo.com`（11 连接）、`meta.pinduoduo.com`（2）、`m.pinduoduo.net`（1）、`ccdn-2.pddpic.com`、`img-4.pddpic.com`（3）
- 系统栈：`th-b.pinduoduo.com`、`th.pinduoduo.com`、`xg.pinduoduo.com`、`apm.pinduoduo.com`、`apm-a.pinduoduo.com`（各 1）

探测类连接（非业务）：`8.8.8.8:20480`、`[2000::]:20480`、`114.110.97.97:80`、`198.18.1.x:80`、`127.0.0.1:27042/27043/7808` —— 前两类来自设备代理/网络探测，解析业务时忽略。

## 5. 抓包格式与离线解析

### 4.5 下一轮 Hook 点位（静态已定位，来自 `docs/STATIC_DEEP_DIVE.md` / `artifacts/static_deep/hook_targets.txt`）

RVA 只对 build 202610181455 有效；运行期=module base+RVA。本机魔改 Frida 无 ObjC bridge，建议按 IMP RVA 纯原生 `Interceptor.attach`，或已知 selector 走 runtime C API。

| 优先级 | 目标 | 类型 | RVA |
|---|---|---|---|
| P0 | `-[PDDAPIService post:pathParams:bodyParams:reformer:onResponse:]`（app_device/record 等发送点） | IMP | `0x5db72c` |
| P0 | `-[PDDBaseService post:parameters:formBody:onJsonResponse:]`（meta_info 发送点） | IMP | `0x5dda08` |
| P0 | 注册载荷构建（返回 `user_trace_vo` dict，C 函数） | C | `0x769558` / 组装 `0x769d90` |
| P0 | `rctk-sign` 哈希（块长 0x200、输出 0x20，SHA-256 强候选） | C | `0x1027dc`（内层 `0x102740`） |
| P0 | `-[PddSignature generateSignatureWithTimestamp:path:access:host:post:get:]`（rctk 头） | IMP | `0x102f7c` |
| P0 | `-[TMAntiToken getAnitTokenWithData:]` / `getHeadMarkData`（anti-token） | IMP | `0x1a21d7c` / `0x1a21fe0` |
| P0 | `TMPddId` 安全 JSON 构造器（`{"key","data"}` 产生点） | C | `0x1a208a8` |
| P0 | `-[TMRiskManagement encryptDictionary:]`（phantom encryptInfo 中间态） | IMP | `0x1a2af6c` |
| P1 | `ALWhiteDecryptHelper whiteDecrypt:` / `firmDecrypt:func:`（白盒资产解密） | IMP | `0x4add44` / `0x4ad9b8` |
| P1 | `Proxima evalData:`（TACM 字节码 VM 入口） | IMP | `0x10c6e4` |
| P2 | `-[PDDUserTraceManager uploadDeviceInfoWithForceUpdate:action:]`（注册触发） | IMP | `0x768f34` |
| P2 | `-[AMDevice deviceID]` / `idfv` / `-[AMUserNotification deviceToken]` | IMP | `0x1b620` / `0x20d40` / `0x420ec` |

## 5. 抓包格式与离线解析

### 5.1 JSONL 格式（`capture/pdd_full_*.jsonl`，每行一条）

```json
{"tag":"ssl","mod":"pddOssl","dir":"W","ssl":"0x105...","total":1234,"cap":1234,"alpn":"","_ts":1792572589.01,"_b64":"<明文 base64>"}
{"tag":"tlshello","ssl":"0x105...","sni":"api.pinduoduo.com","alpn":"http/1.1,h2","mod":"pddOssl","len":632}
{"tag":"tcp","fd":88,"dst":"101.226.147.13:443"}
{"tag":"nw","host":"api.pinduoduo.com","port":443}
{"tag":"dns","host":"api.pinduoduo.com"}
{"tag":"hook","what":"pddOssl","ok":true}
```

`_ts` 是 Python 侧收到事件的墙钟时间；`ssl` 指针用于按连接重组 W/R 字节流。自建栈与系统栈使用同一 schema，`mod` 区分。

### 5.2 解析命令

```powershell
$env:PYTHONIOENCODING='utf-8'
# 1) 解析（自动识别 h1/h2、HPACK、gzip）
.venv\Scripts\python.exe projects\pdd\scripts\parse_flows.py projects\pdd\capture\pdd_full_20261021_164945.jsonl -o projects\pdd\artifacts --tag final
# 2) 注册链字段/时间线抽取
.venv\Scripts\python.exe projects\pdd\scripts\analyze_registration_flows.py projects\pdd\artifacts\flows_final.json
.venv\Scripts\python.exe projects\pdd\scripts\registration_timeline.py
```

产物：`artifacts/flows_final.json`（41 条完整请求/响应）、`registration_candidates_final.json`、`registration_flows_final.txt`、`registration_timeline_final.json`。
解析器为 teammate `flow-parser` 适配自 `projects/kuniu/scripts/parse_flows.py`，30 条合成用例自测通过（`scripts/test_parse_flows.py`）。

## 6. 复现步骤（本轮实测命令序列）

```powershell
$root='E:\PythonCodeObject1\ios_reverser_opus'
# 0) 环境（本机已具备，勿重启设备服务）
#    relay: 需要时 .venv\Scripts\tidevice.exe -u RETIRED_DEVICE_UDID… relay 27147 27045
# 1) 清缓存（保留注册态/Keychain；先 --dry-run 看目录大小）
$env:PYTHONIOENCODING='utf-8'
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\pdd_cache_clear.py" --dry-run
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\pdd_cache_clear.py"
# 2) 冷启动 + 全栈明文抓包（内部会 kill 现有 pinduoduo → spawn → attach → resume）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\pdd_full_capture_run.py" --seconds 240
# 3) 解析 + 注册链抽取（见 5.2）
```

注意：每次运行都会**冷启动 App**（未清 Keychain / 未重装 / 未换账号）；清缓存会删除 NSURLCache/cookie/组件缓存等，但保留 App Group `install_token/risk_token/curPddId`、NSUserDefaults、MMKV、Keychain。抓包脚本默认不包含登录触发，不做 pinning 绕过或反检测清洗。

## 7. 踩坑记录（本轮实测）

| 现象 | 原因/处理 |
|---|---|
| attach 后台挂起 App 必超时 | 目标被系统挂起；需 kill+spawn（本项目稳定路径），不要误判为反 Frida |
| **温冷启动抓不到设备注册记录** | 本地缓存/状态（`PinduoduoPrivate/user.LuaLastUploadDeviceInfo`、NSURLCache、MMKV 等）会掩盖重新上报；先 `pdd_cache_clear.py` 清缓存再冷启动，实测必现 `/api/galen/app_device/record`；不清缓存则会出现另一组加密上报（meta_info/phantom），两类启动都要抓 |
| **App 启动数秒即消失、runner 卡死** | 实测偶发：冷启动注入后 App 被系统/自身进程结束，Frida `enumerate_processes` 等调用可能永久挂起。已给 runner 全部 Frida 调用加 `_laohe_call_with_timeout`（kill/spawn/attach/create_script/load/resume/enumerate 各 10-30s），超时即断开并落盘已有数据；重试一轮即成功（171507 轮） |
| `SSL_write` 抓不到 `api.pinduoduo.com` | 该流量走 App 静态 OpenSSL，不在系统 libboringssl；必须 hook `0x2662c8`/`0x2670b8` |
| `sockaddr` 读出 `af528/af7708` | Darwin `sa_len` 在 offset 0、`sa_family` 在 offset 1；按 Linux 布局读 u16 会错 |
| `nw_connection_create` 取 hostname 崩溃/重复触发 watchdog | a0 才是 endpoint；a1 是 parameters（本项目曾触发 `0x8BADF00D` 风险） |
| **hook `AMMobileKeychain`/`AMDevice` ObjC 类方法后启动异常、会话卡死** | run3 实测：加上 4 个 Keychain + AMDevice 类方法 IMP hook 后，`resume` 后 1 秒内无任何事件、会话不可用（App 进程未退出但无法继续观察）；已从默认抓包脚本移除（`hookRegState()` 保留为实验代码，默认注释）。Keychain/KeyID 的**动态**证据因此仍为缺口，改用静态容器证据 |
| 大 dump（`--dump-text`）期间 App 行为不可依赖 | 内存 dump 脚本曾因 `readUtf8String` 对 NUL 报错中断；本轮已修，但主线交付不依赖该 dump |

## 8. 相关文件

| 文件 | 说明 |
|---|---|
| `hooks/pdd_full_capture.js` | 当前主 hook（自建 OpenSSL 记录层 + 系统 libboringssl + 网络层 + ClientHello SNI），默认干净版 |
| `hooks/pdd_net_capture.js` | 上一版：仅系统 libboringssl + BSD/Network 层（保留作对照） |
| `hooks/pdd_tls_callsite_probe.js` | 从 write/send 抓 TLS 记录的调用栈探针（用于定位 RVA） |
| `hooks/pdd_sslread_probe.js` / `pdd_openssl_probe.js` | 读写函数候选验证探针 |
| `hooks/pdd_objc_methods_probe.js` | ObjC 类方法/属性枚举（定点 runtime C API） |
| `scripts/pdd_cache_clear.py` | **抓包前置**：清缓存（保留注册态/Keychain），前后校验 hash；`--dry-run` 只列大小 |
| `scripts/pdd_full_capture_run.py` | 抓包 runner（spawn/attach、落盘、meta） |
| `scripts/flows_list.py` | flow 清单/宿主统计 |
| `scripts/cacheclear_registration_details.py` | 抽取清缓存轮注册流（app_device/record）完整字段 |
| `scripts/find_tls_anchors.py` / `disasm_report.py` | 静态定位 RVA、反汇编确认参数 |
| `scripts/parse_flows.py` + `test_parse_flows.py` | 离线解析器与自测（flow-parser 交付） |
| `capture/pdd_full_20261021_171507.jsonl` | **最新整合轮**：清缓存冷启动 240s（337 条 ssl 记录 / 31 连接 / 70 请求全成对；同时含 device_record+meta_info+phantom+首页指纹；sha256 前缀 `eafb0a8f514d95f3`） |
| `artifacts/chain/transcript_20261021_171507.json` | 请求/响应成对 transcript（按连接、SNI、栈、网络层标注、chain_stage；sha256 前缀 `acaeda0a32458ffd`） |
| `artifacts/chain/REGISTRATION_TRANSCRIPT_20261021_171507.md` | 人读版脱敏 transcript（sha256 前缀 `38928c83f6fd94df`） |
| `capture/pdd_full_20261021_165530.jsonl` | 清缓存冷启动 240s 抓包（299 事件；sha256 前缀 `b2bd885d8718c879`） |
| `capture/pdd_full_20261021_164945.jsonl` | 温启动 150s 抓包（213 事件；sha256 前缀 `ce5bd4634841c371`） |
| `artifacts/flows_cacheclear.json` | 清缓存轮 61 条 flow（sha256 前缀 `c4b8ba208b9c88a2`） |
| `artifacts/flows_final.json` | 温启动 41 条 flow（sha256 前缀 `241277af297913bb`） |
| `scripts/registration_chain_transcript.py` | 请求/响应成对 transcript 生成器（teammate dyn-transcript，含 26 项自测 `test_registration_chain_transcript.py`） |
