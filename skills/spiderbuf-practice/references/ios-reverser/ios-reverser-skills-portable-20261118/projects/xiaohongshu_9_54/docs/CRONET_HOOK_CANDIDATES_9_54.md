# CRONET_HOOK_CANDIDATES_9_54 — 9.54 Cronet 明文观察点候选（静态交付）

- 项目：`projects/xiaohongshu_9_54/`
- App：`com.xingin.discover` 9.54 / build 9540813；主二进制 `ipa/discover.app/discover`（397,177,536 B，sha256 `D50F4FE6…CF1F89`）
- 角色：static-entry 交付给动态侧（lead 转交）；**本文件全部结论来自本地二进制静态分析**（lief/capstone/numpy 自写扫描），未注入、未连设备。
- 触发背景（动态侧现场）：注册态 idle 时业务请求 0 命中，`CronetNetworkDelegator` / `CRNHTTPProtocolHandlerProxy` 也 0 调用 → 需要找 **Cronet C++/NetLog/NSURLProtocol 层的明文观察候选**。
- 置信度：**A** = 直接读出的方法 IMP/字符串/函数起点；**B** = adrp+add 代码引用（xref）定位到的**包含函数起点**（function_starts 表给出，函数边界可靠度中等）；**C** = 仅字符串/常量线索。

## 0. 地址换算（先读）

- 文件偏移 ↔ preferred va：`file_off = va - 0x100000000`（本二进制 `__TEXT` 的 vmaddr=0x100000000、fileoff=0）。
- 运行态：`runtime_addr = (runtime __TEXT base - 0x100000000) + preferred_va`；本次动态侧实测 base=`0x104f3c000`（slide=`0x4f3c000`），**每次启动不同，必须现算**。
- 例：`XYCronet +startNetLogToFile:logBytes:` imp_va=`0x1012f0bb8` → 该次进程运行态 `0x1012f0bb8 + 0x4f3c000 = 0x10622cbb8`。
- 本二进制 **132 条 dylib 依赖里没有 libboringssl / 没有 Cronet.framework**（A，`headers/macho_loadcmds.txt`）→ BoringSSL 与 Cronet C++ 全部**静态链入主二进制**（A；`boringssl` 源码路径字符串 202 处）。
- 主二进制导出符号只有 1 个（`___cxa_throw`），**没有 C++ 符号表**（A）→ C++ 层位置只能靠“字符串 xref → 包含函数起点”给出（B）。

## 1. 结论摘要（按推荐优先级）

| # | 路径 | 能拿到什么 | 入口锚点（preferred va） | 置信度 |
|---|---|---|---|---|
| 1 | **NetLog 观察者 / NetLog 文件** | 请求 URL、method、**请求/响应 headers**、协议版本、QUIC/H2 事件、错误（Cronet 官方调试通道，最全） | `XYCronet +setExternalNetLogEntryObserver:typeList:sourceList:nonFilter:` `0x1012f0700`；`+startNetLogToFile:logBytes:` `0x1012f0bb8`；`+getNetLogPathForFile:` `0x1012f0a78`；`+stopNetLog` `0x1012f0cd4` | A |
| 2 | **NSURLProtocol handler（若业务走 NSURLSession）** | 每个 NSURLRequest 全文（URL/headers/body 引用）；响应 `NSURLResponse`+body bytes | `CRNHTTPProtocolHandler -startLoading` `0x10187f088`、`-initWithRequest:cachedResponse:client:` `0x10187ed5c`、`+canInitWithRequest:` `0x10187ebc4`；响应侧 `CRNHTTPProtocolHandlerProxyWithClientThread -didReceiveResponse:` `0x1018816a4` / `-didLoadData:` `0x1018815c4` / `-didFinishLoading` `0x101881910` | A |
| 3 | **TLS keylog（解密 pcap）** | TLS 会话密钥（NSS keylog 格式），配合设备 pcap 解出全部明文 | `XYCronet +setSslKeyLogFileName:` `0x1012efae0`；BoringSSL `SSLKEYLOGFILE` 读取函数起点 `0x10317d7b8` | A（入口）/ B（BoringSSL 函数） |
| 4 | **Request filter block** | 请求过滤回调（全量请求入口之一） | `XYCronet +setRequestFilterBlock:` `0x1012e9458`（`v24@0:8@?16`） | A |
| 5 | **C++ 直读候选** | QUIC/H3 参数、NetworkDelegate notify、X-EXT-XHS-URLRequestInfo 构造 | 见 §3 表 | B |

## 2. ObjC/Swift 类级全景（A，`headers/objc_class_index.tsv` / `objc_methods.tsv`）

`XYCronet` 是全部 Cronet 配置/观测的**唯一 ObjC 门面**（109 类方法），业务类在其上注册。

| 类（class_va） | 作用 | 关键方法（preferred va） |
|---|---|---|
| `XYCronet` `0x11361ae08` | Cronet 门面/全局配置 | `+start` `0x1012e93f8`；`+isStarted` `0x1012e9344`；`+registerHttpProtocolHandler` `0x1012e9580`；`+protocolHandlerClass` `0x1012e96c0`；`+installIntoSessionConfiguration:` `0x1012e96d4`；`+setRequestFilterBlock:` `0x1012e9458`；`+setSslKeyLogFileName:` `0x1012efae0`；`+setExternalNetLogEntryObserver:typeList:sourceList:nonFilter:` `0x1012f0700`；`+startNetLogToFile:logBytes:` `0x1012f0bb8`；`+getNetLogPathForFile:` `0x1012f0a78`；`+stopNetLog` `0x1012f0cd4`；`+stopExternalNetLog` `0x1012f0db0`；`+addEventStateObserver:` `0x1012f198c`；`+setExternalNetworkDelegate:` `0x1012f0530`；`+setExternalAsyncMetricsDelegate:` `0x1012f05c4`；`+setPlatformBridge:` `0x1012f0900` |
| `CronetNetworkDelegator` `0x11361b218` | ObjC 请求委托（动态侧已证 idle 0 调用） | `+sharedInstance` `0x10130d124`；`-urlRequest:url:method:startWithInfo:useQueue:` `0x10130d21c`；`headerWithInfo:` `0x10130d550`；`endWithInfo:` `0x10130dad8` |
| `CRNHTTPProtocolHandler` `0x11361b4e8` | **NSURLProtocol 子类**（NSURLSession 流量入口） | `+canInitWithRequest:` `0x10187ebc4`；`-initWithRequest:cachedResponse:client:` `0x10187ed5c`；`-initWithTask:cachedResponse:client:` `0x10187eee0`；`-startLoading` `0x10187f088`；`-ensureProtocolHandlerProxyCreated` `0x10187f450`；`-stopLoading` `0x10187f640` |
| `CRNHTTPProtocolHandlerProxyWithClientThread` `0x11361b538` | **响应/数据回调代理**（跨线程） | `-didCreateNativeRequest:` `0x1018819a0`；`-didReceiveResponse:` `0x1018816a4`；`-didLoadData:` `0x1018815c4`；`-didFinishLoading` `0x101881910`；`-wasRedirectedToRequest:nativeRequest:redirectResponse:` `0x101881784`；`-didFailWithNSErrorCode:netErrorCode:quicErrorCode:isQuicBroken:` `0x1018814b8` |
| `CRNHTTPURLResponse` `0x11361b3a8` | 响应对象（直接含 headerFields） | `-initWithURL:statusCode:HTTPVersion:headerFields:` `0x10186a8c0`；`-cr_HTTPVersion` `0x10186a8b0` |
| `CRNNetLogEntry` `0x11361aef8` | NetLog 条目对象（C++ → ObjC） | `-description` `0x1012fd138`；`-type` `0x1012fd3f8`；`-source` `0x1012fd400`；`-phase` `0x1012fd408`；`-time` `0x1012fd410`；**`-params` `0x1012fd418`**（字典：url/headers/error 等） |
| `CRNNetLogSource` `0x11361aea8` | NetLog source | `-initWithNativeType:` `0x1012fca9c`；`-description` `0x1012fcbd8` |
| `CRNURLRequestInfo` `0x11361af48` | 请求元信息 | `-description` `0x1012fd4a8`；`-remoteEndPoint` `0x1012fd814`；`-loadState` `0x1012fd8a4` |
| `CRNHTTPRequestInfo` `0x11361af98` | 原生请求信息 | `-initWithNativeData:` `0x1012fd8e4`；`-url` `0x1012fd918`；`-method` `0x1012fd92c`；**`-extraHeaders` `0x1012fd940`** |
| `CronetTransactionMetrics` `0x11361b268` | 每请求 metrics（含 request/response 对象） | `-request` `0x101311c64`；`-response` `0x101311c80`；`-networkProtocolName` `0x101311dd0`；`-traceId` `0x101312088` |
| `_TtC12XYWorldSnake17CronetNetLogProxy` `0x1141fb2b8` | Swift NetLog 代理（**观察者聚合**） | `-init:` `0x100945a4c`；`-observers` `0x100b7fce4`；`-setObservers:` `0x100c73314`；**`-onAddEnrty:` `0x1000b0fd4`**（注意 App 内拼写 Enrty） |
| `_TtC19XYApplicationModule24HaloCronetNetLogObserver` `0x1137385f0` | Halo（APM）NetLog 观察者 | **`-onAddEnrty:` `0x1000b10f0`**；`-initWithEventTypes:localEventTypes:sourceTypes:sampleRates:` `0x101057564` |
| `_TtC5XYAPM31CronetSessionMetricsLogObserver` `0x1136b55e8` | APM NetLog→事件观察者 | **`-onAddEnrty:` `0x100b846ac`**；`-ToEventDict:` `0x10108a850`（entry → NSDictionary，含 url/headers） |
| `_TtC12XYWorldSnake20CronetPlatformBridge` `0x1141fb600` | Cronet 平台桥（日志/实验/APM） | `+shared` `0x10046f918`；`-writeLog:level:tag:` `0x100fd4308`；`-reportEventWithName:params:sampleRate:` `0x101023b64` |
| `XYTKMobileShieldError` 等 APM GPB | 上报载体（非盾本体） | `XYTKIosCrnNetLogEvent` `0x113fd0f58`（GPBMessage，NetLog 事件上报载体） |

相关 ObjC **protocol**（`headers/objc_protocols.txt`）：`CRNNetLogObserver` `0x1122af7f0`、`CRNNetworkClientProtocol` `0x114620a98`、`CRNHTTPProtocolHandlerProxy` `0x114620af8`、`CRNNetworkDelegate` `0x11461e2d8`、`XYCronetNetworkDelegate` `0x1122a43d8`、`CRNAsyncMetricsDelegate` `0x11461e338`、`CRNEventStateObserver` `0x114dc85d8`、`CRNNetworkQualityObserver` `0x1132d8ff0`、`CRNCommonPlatformBridge` `0x1132d9070`、`CRNCryptoSessionPersistentStorage` `0x1132ddad8`。

## 3. C++ 字符串 xref → 包含函数起点（B）

方法：全 `__TEXT` 线性扫 `adrp+add` / `adrp+ldr`（3,440,293 个 adrp 候选，numpy 向量化），把命中串的绝对地址反查；再用 lief `function_starts`（2,531,107 项）bisect 求**包含函数起点**。产物：`headers/cronet_xrefs.txt`（含每条 xref 的 ±24 条反汇编）、`headers/cronet_xref_funcstarts.txt`。

| 字符串（含义） | 串 va / file off | xref va | **包含函数起点 va / file off** | 说明 |
|---|---|---|---|---|
| `X-EXT-XHS-URLRequestInfo` | `0x1155e0826` / `0x14e64826` | `0x1016bc66c`、`0x1016bc684` | **`0x1016bc1b0` / `0x16bc1b0`** | App 自定义请求信息 header 的构造点（SNS 网关注入/解析），紧跟 `0x1015bc1d8`（header 表查询） |
| `NetworkDelegate::NotifyBeforeURLRequest: ` | `0x115bd4c67` / `0x15458c67` | `0x10150800c` | **`0x101507fb0` / `0x1507fb0`** | C++ `NetworkDelegate` 通知链日志点；该函数内还有 `0x1017f4854`（URL 相关） |
| `quic_error`（NetLog param 名） | `0x115be4644` / `0x15468644` | 7 处 `0x10163b684…0x1016da274` | `0x10163b624`、`0x10163be74`、`0x10163bf90`、`0x1016cb6e8`、`0x1016cd4a4`、`0x1016d9bc8`、`0x1016da220` | QUIC 会话错误/NetLog 参数写入点（QUIC 路径确认编入） |
| `quic_version`（NetLog param 名） | `0x1155c8a0d` / `0x14e4ca0d` | `0x1014d53b8` | **`0x1014d51e8` / `0x14d51e8`** | QUIC 版本协商日志点 |
| `SSL_HANDSHAKE` / `HOST_RESOLVER`（NetLog event 名） | `0x115bd3748` / `0x115bd34dd` | `0x1014fb3f8`、`0x1014fb50c` | **`0x1014fac68` / `0x14fac68`** | NetLog event-type→字符串 的大 switch（事件族表；同一函数内还有大量 `0x115bd3xxx` 事件名） |
| `xy-crn-netlog thread` | `0x115bc0ccf` / `0x15444ccf` | `0x1013004d8` | **`0x1013003bc` / `0x13003bc`** | 创建 Cronet NetLog 线程（= NetLog 子系统初始化点） |
| `Can not start NetLog to ` | `0x115bc0c37` / `0x15444c37` | `0x1012ffc34` | **`0x1012ffaec` / `0x12ffaec`** | `XYCronet +startNetLogToFile:` 实现体附近（错误分支） |
| `StartExternalNetLog` | `0x115bc0e55` / `0x15444e55` | `0x1013026e0` | **`0x1013026cc` / `0x13026cc`** | 外部 NetLog（observer 流）启动函数 |
| `StopExternalNetLog` | `0x115bc0e69` / `0x15444e69` | `0x1013028f4` | **`0x1013028bc` / `0x13028bc`** | 外部 NetLog 停止函数 |
| `end_netlog.json` | `0x115bdc05a` / `0x1546005a` | `0x1015f62b4` | **`0x1015f62b0` / `0x15f62b0`** | `FileNetLogObserver` 收尾写出文件名（NetLog 落盘路径逻辑） |
| `SSLKEYLOGFILE` | `0x115cbc3c6` / `0x155403c6` | `0x10317d7dc` | **`0x10317d7b8` / `0x317d7b8`** | BoringSSL **NSS keylog 支持已编入**：getenv("SSLKEYLOGFILE")→fopen→写文件（0x1000 buffer）；确认可走环境变量或 `setSslKeyLogFileName:` 启用 |
| `HOST_RESOLVER`（另外两处副本） | `0x116100af0`、`0x115d439e0` | `0x10e6bb5a8`、`0x10e6bb638` | `0x10e6bb560`（另一处同族逻辑） | 另一份 NetLog 事件名/filter 逻辑（可能 third-party/Network.framework 侧） |

补充 A 级证据：`XYCronet` 提供 `+setExternalNetLogEntryObserver:typeList:sourceList:nonFilter:`（`v44@0:8@16@24@32B40`）→ 说明 Cronet 支持**由 App 注册 NetLog 观察者 + 类型/来源过滤**；App 内已有 3 个实现类（CronetNetLogProxy、HaloCronetNetLogObserver、CronetSessionMetricsLogObserver），都实现 `-onAddEnrty:`（拼写如此）。

## 4. 动态侧建议执行顺序（便宜 → 贵，先证“有没有”再开“大杀器”）

1. **确认 Cronet 是否由 NSURLProtocol 接管**：spawn 后 hook（native）`XYCronet +start` `0x1012e93f8`、`+registerHttpProtocolHandler` `0x1012e9580`、`+installIntoSessionConfiguration:` `0x1012e96d4`、`+isStarted` `0x1012e9344`；记录返回值/调用次数。若 `registerHttpProtocolHandler` 被调 → NSURLSession 流量会进 `CRNHTTPProtocolHandler`。
2. **首层计数**：hook `CRNHTTPProtocolHandler +canInitWithRequest:` `0x10187ebc4` 与 `-startLoading` `0x10187f088`；发一次业务请求（或等自然流量）看是否命中。命中即能直接在 `-startLoading` 里读 `self.request`（NSURLRequest：URL/method/allHTTPHeaderFields/HTTPBody）。
3. **NetLog 观察者是否已在跑**：hook `-onAddEnrty:` 三个实现（`0x1000b0fd4` / `0x1000b10f0` / `0x100b846ac`）。若命中 → 每个 entry 用 objc_msgSend 调 `-description`（`0x1012fd138`）与 `-params`（`0x1012fd418`）取明文；注意：**这三个类已注册，直接 hook 现成观察者比自建观察者省事**（本机魔改 Frida 无 ObjC bridge，自建 NSObject 观察者成本高）。
4. **开 NetLog 文件（最全证据）**：运行期用 `objc_msgSend` 调 `XYCronet +startNetLogToFile:logBytes:` `0x1012f0bb8`（路径用沙盒可写目录，如 `/var/jb/tmp/xhs954_netlog.json`，logBytes 建议 ≤ 20MB），触发请求后调 `+getNetLogPathForFile:` `0x1012f0a78` 确认实际路径、`+stopNetLog` `0x1012f0cd4`，再 SSH 拉文件。文件是 Chromium NetLog JSON：`URL_REQUEST_START_JOB`、`HTTP_TRANSACTION_READ_RESPONSE_HEADERS`、`QUIC_SESSION`、`SSL_HANDSHAKE` 等事件含 url/method/headers/error。
5. **响应明文**：hook `CRNHTTPProtocolHandlerProxyWithClientThread -didReceiveResponse:` `0x1018816a4`（NSURLResponse 对象，转 `CRNHTTPURLResponse` 可取 statusCode/headerFields；亦可用 sentinel `-initWithURL:statusCode:HTTPVersion:headerFields:` `0x10186a8c0` 直接抓 header 字典）与 `-didLoadData:` `0x1018815c4`（body bytes）。
6. **keylog（要 pcap 才升级）**：spawn 早期（`XYCronet +start` 前）调 `+setSslKeyLogFileName:` `0x1012efae0` 指定 `/var/jb/tmp/xhs954_keys.log`；验证文件增长（内容是标准 NSS keylog：`CLIENT_RANDOM <32B> <48B>`）。若 App 自身未调用，也可在 `+start` 的 hook 里先调用再放行。BoringSSL 侧另有 `SSLKEYLOGFILE` env 读取（函数起点 `0x10317d7b8`），但 iOS 进程环境变量不可控，优先用 setter。
7. **QUIC/H3 线索**（若业务走 h3）：字符串 `X-QUIC`、`x-quic`、`h3-` 15 处、`alt-svc` 12 处、QUIC 错误枚举（`QUIC_INTERNAL_ERROR`…）都有；`XYCronet +turnQuicEnabled:` `0x1012f02f4`、`+setQuicConf:` `0x1012eff5c`、`+addQuicHint:port:altPort:` `0x1012f0014`、`+isHostQuicBroken` `0x1012f03bc`；若 Request start 后无 NSURLProtocol 记录，优先怀疑直连 QUIC/Cronet C++ 路径，此时用 §3 的 QUIC 函数起点（B）配合 Stalker/断点粗定位。

## 5. hook 禁忌 / 风险

- **不要**把 hook 打在高频无过滤路径（`CRNHTTPProtocolHandler +canInitWithRequest:` 是每个 NSURLRequest 都会走；先计数，命中后再在 `-startLoading` 取内容）。
- **不要**在 `+start` 之后才调 `setSslKeyLogFileName:` 并假定生效（SSL_CTX 配置通常在 start/首个连接前固化；需在 start 前设置或 hook start 时插入）。
- `startNetLogToFile:logBytes:` 有上限与状态（`Can not start NetLog to ` 分支说明重复启动会拒绝）；**开一次、用完 stopNetLog**，不要长期开着（I/O 与 JFTD 上报面都变大）。
- App 内已有 `[JFTD]` 反 Frida/越狱/动态库扫描（`rule_frida_gadget`、`rule_substrate_string`、`rule_mshook_core`、`/Library/MobileSubstrate/DynamicLibraries`、`TIDylibCheck`）→ 注入窗口尽量短、hook 少而准；**不要**为取明文改类名/方法名或 dump 全量 dylib 列表。
- 本二进制无 C++ 符号表，§3 的函数起点来自 `function_starts`（2.5M 项，含误标可能）→ 在这些地址下 hook 属于 B 级；若行为异常，退回 §2 的 ObjC IMP（A 级）。
- 不要假设 `CronetNetworkDelegator` 会命中：它是 ObjC 委托路径，动态侧已在 idle 验证 0 调用；业务主路径更可能是 `CRNHTTPProtocolHandler`（NSURLProtocol）或 Cronet C++ 直连。

## 6. 静态未能确定（交动态验证 / 不猜）

| # | 未知 | 影响 | 验证法 |
|---|---|---|---|
| 1 | 业务请求到底走 NSURLSession(CRNHTTPProtocolHandler) 还是 Cronet C++ 直连 | 决定首选 hook 点 | 执行 §4-1/2 计数 |
| 2 | `CRNHTTPProtocolHandler` 是否在 9.54 启动时注册（`registerHttpProtocolHandler` 调用时机） | 同上 | hook `+registerHttpProtocolHandler` |
| 3 | 现有 3 个 NetLog 观察者的 `typeList/sourceList` 过滤范围 | 决定能否看到全量 URL/headers | hook `-onAddEnrty:` 看实际 entry 数 |
| 4 | NetLog 文件 writer 是否受 experiment/开关禁用 | 开文件是否成功 | 调 `startNetLogToFile:` 看返回值 |
| 5 | `setSslKeyLogFileName:` 生效时机与路径权限 | keylog 能否落盘 | 文件增长验证 |
| 6 | `X-EXT-XHS-URLRequestInfo` 的语义（请求头? 元信息?） | 是否携带签名材料 | 反汇编 `0x1016bc1b0` + 抓包对照 |

## 6.5 9.54 的 QUIC/H3 支持定性（A 地址 / B 语义）

- **结论：9.54 内含完整 Cronet QUIC/H3 能力**（编译进来且被 ObjC 层开关控制），不是纯 h2。
- 字符串计数：`QUIC` 479、`QuicSession` 165、`QuicStream` 19、`h3-` 15、`alt-svc` 8、`quic_version`/`quic_error` 均有 xref。
- ObjC 开关面（`XYCronet` 0x11361ae08，全部 A 级 imp_va）：
  `+turnQuicEnabled:` 0x1012f02f4、`+setQuicConf:` 0x1012eff5c、`+addQuicHint:port:altPort:` 0x1012f0014、
  `+isHostQuicBroken` 0x1012f03bc、`+setQuicJobPolicyEnabled:` 0x1012f2d98、`+setMultipathPreconnectionEnabled:` 0x1012f2da4、
  `+setH2SSLResumeEnabled:` 0x1012efab0、`+setTLSEarlyDataEnabled:` 0x1012efa80。
- `quic_error` 的 7 处 xref → 包含函数 0x10163b624/0x10163be74/0x10163bf90/0x1016cb6e8/0x1016cd4a4/0x1016d9bc8/0x1016da220；
  `quic_version` xref → 0x1014d51e8。这些是 C++ 层的 QUIC 错误/版本处理（B）。
- 对动态侧的意义：若请求走 h3，`CRNHTTPProtocolHandlerProxyWithClientThread` 的 ObjC 回调**仍**应收到
  `didReceiveResponse:`/`didLoadData:`（Cronet 的 NSURLProtocol 代理在 h3 下同样工作），
  但 QUIC 错误会出现在 `-didFailWithNSErrorCode:netErrorCode:quicErrorCode:isQuicBroken:`（0x1018814b8，A）→ 该方法是 h3 失败的第一现场。

## 7. 工件索引

- `headers/cronet_strings.txt`（1893 命中 / 40 关键词，含 off+va+上下文）、`headers/cronet_summary.txt`
- `headers/cronet_xrefs.txt`（21 条代码 xref + 反汇编）、`headers/cronet_xref_funcstarts.txt`（xref→包含函数起点）
- `headers/objc_methods.tsv`（A 级 imp_va 主表）、`headers/objc_class_index.tsv`、`headers/objc_protocols.txt`
- 脚本：`scripts/static_entry/cronet_scan.py`、`cronet_xref_scan.py`、`cronet_xref_funcstarts.py`
- 复现：
  ```powershell
  .\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\cronet_scan.py
  .\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\cronet_xref_scan.py
  .\.venv\Scripts\python.exe .\projects\xiaohongshu_9_54\scripts\static_entry\cronet_xref_funcstarts.py
  ```
