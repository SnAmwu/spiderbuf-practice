# 抖音 41.0.0 静态 A 线 — 网络层 / 签名头静态定位

> 目标：`com.ss.iphone.ugc.Aweme` 41.0.0（CFBundleVersion 410017），主二进制 `ipa/app_bundle/AwemeCore`
> （MH_DYLIB，imagebase=0x0，cryptid=0，1,036,201,232 B）。
> **本线只做静态定位**：定位调用链位置、协议分支证据、头名引用点；**不做算法还原**，
> 签名值生成算法静态未定位的部分全部标 **UNVERIFIED**。
>
> 配套文档：`docs/static_a_register_chain.md`（注册链本体）。
> 段映射：`__TEXT` vm=foff=0；`__text` addr=0x8000 sz=0x283caa14；`__cstring` addr=0x2addd380；
> `__const` addr=0x29d808c0；`__DATA` vm=foff=0x31de8000；`__cfstring` addr=0x3434d608。
> **__TEXT/__DATA 内 文件偏移 == 虚拟地址**（可直接 `dd skip=<va>`）。

---

## 0. 结论速览（TL;DR）

1. 抖音 App 的网络栈是 **TTNet = Cronet 引擎 + MDL v2(multidomain loader) + TTQuicHe(quiche)** 三层，
   全部编译进 AwemeCore（C++ mangled 名可证），ObjC 门面类为 `TTNetworkManager`(234 方法) 与
   `TTNetworkManagerChromium`(334 方法)。
2. 设备注册请求经 **`TTNetworkManager`** 发出（`0x12cfda14 adrp x8,#0x3950d000; ldr x0,[x8,#0x780]`
   → 槽 0x3950d780 内指针 = 类对象 **0x39d5f9f8**，随后 `bl 0x175e34e0` = arm64e msgSend）。
3. **H2 与 QUIC 两条分支都在 AwemeCore 内**：quiche 的 `spdy/core/http2_frame_decoder_adapter.cc`、
   `hpack/hpack_decoder_adapter.cc`、`quic/core/http/quic_spdy_session.cc` 等源路径串全部命中；
   协议选择头为 **`x-ttnet-http-proto-type`**（`__const` 0x2a5ab9ea 与 `__cstring` 0x2b375a1f 双份）。
4. ALPN 失败分支字符串：`ALPN: server did not agree on a protocol. Uses default.` @0x2b65c741、
   `Server did not select ALPN` @0x2b6a7a6f。
5. QUIC 开关/状态串：`supports_quic`、`used_quic`、`quic_broken`、`quic_servers`、`quicInfo`、
   `ietf_quic_sessions`、`quic_version`、`retry_without_alt_svc_on_quic_errors`、
   `quic_disable_bidirectional_streams`、`set_quic_flags`、`x-ttnet-bypass-quic-broken`、
   `ttquiche_native_request_log`；ObjC 侧 `TTQUICModule`(0 个 ObjC 方法，纯壳) 与 `TTQuicHint`(Host/Port/AlterPort)。
6. TLS 由 **独立 dylib `ipa/app_bundle/boringssl`**（1,272,208 B，7,777 个函数）提供：
   BoringSSL fork，源码路径 `/Users/bytedance/workspace/boringssl/boringssl/src/ssl/tls13_{both,client,enc,server}.cc`，
   支持 TLS1.3 / ALPN / EarlyData / QUIC 参数（`quic_parameter_mismatch`、`alpn_mismatch`、
   `ALPN_MISMATCH_ON_EARLY_DATA`、`NEGOTIATED_BOTH_NPN_AND_ALPN`）。
7. **签名头头名表**在 C++ 函数 **`0x12ecfb34`**（210 条指令）内初始化：一次写入 35 个请求头名
   （含 x-ss-stub / x-ss-dp / x-khronos / x-gorgon / x-ladon / x-tython / x-argus）。
8. 签名头名全部是 **裸 `__cstring`（无 CFString 包装）**，即 C++ 层直接使用；**唯一例外是 `x-tt-dt`**
   有 ObjC `__CFConstantString`（结构 0x3444a8e8，引用点 0x12b8f51c）→ 说明 x-tt-dt 有 ObjC 层注入点。
9. **x-argus 等签名值的生成函数静态未定位**（`Argus*` 类经核实是 WebView/Lynx 风控验证框架，
   不是网络签名算法）→ 全部 **UNVERIFIED**；`mssdk` 指纹域名在已扫 6 个 section **零命中**。
10. `x-helios` / `x-medusa` 静态零命中（与 AwemeLS 先验一致）。

---

## 1. ObjC 层网络组件（全部来自 `headers/static_a_classes.txt`）

| 类 | cls_va | 方法数 | 说明 |
|---|---|---|---|
| `TTNetworkManager` | **0x39d5f9f8** | 234 | 网络门面（注册链的发送入口） |
| `TTNetworkManagerChromium` | 0x39d5fb88 | 334 | Cronet 引擎实现层 |
| `TTNetworkManagerApiParameters` | — | 75 | 请求参数封装 |
| `TTQUICModule` | — | **0** | QUIC 模块入口（无 ObjC 方法 → 纯 C++ 实现，ObjC 只是壳） |
| `TTQuicHint` | — | Host/Port/AlterPort + `.cxx_destruct` | QUIC 端口提示（Alt-Svc 同族） |
| `TTNetURLSessionDelegate` | — | 1 | URLSession 兼容面 |
| `TTNetProtocolUtil` | — | — | 协议工具（H2/QUIC 判定同族） |
| `TTNetInitMetrics` / `TTNetInitWatcher` | — | 36 / 17 | 初始化度量/看护 |
| `TTNetRequestLevelController` | — | 39 | 请求分级控制 |
| `TTNetForegroundRequestSender` | — | 8 | 前台请求调度 |
| `CronetQueryServerInfoJob` / `CronetUploadJob` | — | 10 / 12 | Cronet 侧后台任务 |
| `TTNetworkMonitor` / `TTNetworkQuality` / `TTNetworkQualityV2` | — | 19 | 网络质量监控 |

关键引用证据（注册链 → 网络栈的连接点）：
```
0x12cfda14  adrp x8, #0x3950d000
0x12cfda18  ldr  x0, [x8, #0x780]        ; 槽 0x3950d780 → 内容 0x39d5f9f8 = TTNetworkManager 类对象
0x12cfda1c  bl   #0x175e34e0             ; arm64e msgsend trampoline
```
（`__objc_classrefs` 槽的 qword 是类对象指针；`fnstrings` 会把槽内容解出，故选 "classref 引用 = 类使用点" 的证据强度为**强**。）

---

## 2. C++ TTNet 模块（`__const` 中的 mangled 类型名，直接证明模块被编入）

AwemeCore `__const`/`__cstring` 里命中以下 TTNet 内部类型（`static_a_query.py strings` 检索 `ttm`/`mdlv2`/`Cronet`）：

| mangled / 名称 | 说明 |
|---|---|
| `com::ss::ttm::mdlv2::MDLCronetEngine::SetQuicEngine(Cronet_Engine*)` | MDL v2 引擎设置 QUIC 引擎（H2/QUIC 双栈装配点） |
| `com::ss::ttm::mdlv2::MDLQuicManager::OnResponseStarted(TTQuicHe_HttpRequestCallback*, TTQuicHe_HttpRequest*, Cronet_UrlResponseInfo*, TTQuicHe_HttpInfo*)` | QUIC 响应回调（TTQuicHe = 自研 quiche 封装） |
| `NSt3__110__function6__funcIZN3com2ss3ttm5mdlv215MDLCronetEngine13SetQuicEngineEP13Cronet_EngineE...` | 上述调用的 std::function 模板实例（在 0x2a17da05 / 0x2a18c9f3 附近） |

由此可静态判定模块结构：
```
ObjC 门面 TTNetworkManager / TTNetworkManagerChromium
  └─ C++ com::ss::ttm::mdlv2::MDLCronetEngine        (Cronet 引擎封装)
       ├─ SetQuicEngine(Cronet_Engine*)              → QUIC 引擎装配
       └─ MDL v2 (multidomain loader)                 → 多域名/多 IDC 调度
  └─ com::ss::ttm::mdlv2::MDLQuicManager             → TTQuicHe(quiche) 请求/响应桥
       └─ quiche (Chromium net/third_party/quiche)    → QUIC/HTTP2 编解码
  └─ boringssl dylib                                  → TLS1.3 / ALPN / QUIC crypto
```
> `MDL` = **M**ulti**D**omain **L**oader（字节系 TTNet 的调度组件；本目标只定位到 mangled 名，未见源码级语义 → 名称展开标 UNVERIFIED）。

---

## 3. H2 与 QUIC 分支证据

### 3.1 Chromium/quiche 源路径串（编译证据，强度：强）

| 源路径串（原文） | 地址 | 归属 |
|---|---|---|
| `../../net/third_party/quiche/src/quiche/spdy/core/http2_frame_decoder_adapter.cc` | 0x2b6a831c | H2 帧解码 |
| `../../net/third_party/quiche/src/quiche/spdy/core/hpack/hpack_decoder_adapter.cc` | 0x2b6a7fcf | H2 HPACK |
| `../../net/third_party/quiche/src/quiche/spdy/core/spdy_frame_builder.cc` | 0x2b6a86e7 | SPDY 帧构造 |
| `../../net/third_party/quiche/src/quiche/spdy/core/spdy_protocol.cc` | 0x2b6a87d8 | SPDY 协议常量 |
| `../../net/third_party/quiche/src/quiche/quic/core/http/quic_spdy_session.cc` | 0x2b69a510 | QUIC 上的 H3 |
| `../../net/third_party/quiche/src/quiche/quic/core/http/quic_spdy_client_session_base.cc` | 0x2b69a3b3 | QUIC 客户端会话 |
| `../../net/third_party/quiche/src/quiche/quic/core/http/quic_spdy_stream.cc` | 0x2b69adb7 | QUIC 流 |
| `../../net/third_party/quiche/src/quiche/quic/core/http/quic_spdy_stream_body_manager.cc` | 0x2b69b29d | QUIC body 管理 |
| `../../net/third_party/quiche/src/quiche/spdy/core/spdy_frame_builder.h` | 0x2b69388b | 头声明 |

### 3.2 协议选择 / ALPN

| 证据 | 地址 | 说明 |
|---|---|---|
| `x-ttnet-http-proto-type` | `__const` **0x2a5ab9ea** + `__cstring` **0x2b375a1f** | TTNet 协议类型请求头（响应侧据此判定 H2/QUIC/HTTP1.1） |
| `ALPN: server did not agree on a protocol. Uses default.` | 0x2b65c741 | ALPN 协商失败回落 |
| `Server did not select ALPN` | 0x2b6a7a6f | 服务端未选 ALPN |
| `NEGOTIATED_BOTH_NPN_AND_ALPN` / `INVALID_ALPN_PROTOCOL(_LIST)` / `ALPN_MISMATCH_ON_EARLY_DATA` | boringssl dylib 0xbe84d / 0xbe630 / 0xbe646 / 0xbdee3 | BoringSSL 侧 ALPN 状态 |
| `alpn_mismatch` / `quic_parameter_mismatch` | boringssl dylib 0xd0c2e / 0xd0c57 | QUIC TLS 参数不匹配 |

### 3.3 QUIC 开关 / 状态串（`__cstring`，逐条可 `strings` 复核）

`supports_quic`、`used_quic`、`quic_broken`、`quic_servers`、`quicInfo`、`ietf_quic_sessions`、
`quic-transport`、`quic_version`、`retry_without_alt_svc_on_quic_errors`、`quic_disable_bidirectional_streams`、
`set_quic_flags`、`quicUpstreamLossRate`、`quicDownstreamLossRate`、`ttquiche_native_request_log`、
**`x-ttnet-bypass-quic-broken`**（请求级绕过 QUIC broken 标记的头名）。
> 语义推断（UNVERIFIED）：`bypass-quic-broken` 表明 TTNet 对"QUIC 曾失败"的域名有降级记忆，请求可显式绕过该降级。

---

## 4. TLS 层：独立 dylib `boringssl`

| 项 | 值 |
|---|---|
| 路径 | `projects/douyin_41_0_0/ipa/app_bundle/boringssl` |
| 大小 | **1,272,208 B** |
| 段 | `__TEXT` vm=0x0 vsz=0xd8000（foff 0）；`__DATA` vm=0xd8000 vsz=0x18000（foff 0xd8000）；`__LINKEDIT` vm=0xf0000 vsz=0x4c000 / **foff 0xec000**（vm≠foff，差 0x7000）|
| Sections | 14 |
| 函数数 | **7,777**（LC_FUNCTION_STARTS） |
| 构建源码根 | `/Users/bytedance/workspace/boringssl/boringssl/src/...` |
| 关键源文件 | `ssl/tls13_both.cc` @0xd140e、`ssl/tls13_client.cc` @0xd16e3、`ssl/tls13_enc.cc` @0xd172d、`ssl/tls13_server.cc` @0xd1ada |
| 能力证据 | TLS1.3（tls13_* 系列）、ALPN（`alpn_mismatch`、ALPN_* 状态串）、EarlyData（`ALPN_MISMATCH_ON_EARLY_DATA`）、QUIC TLS（`quic_parameter_mismatch`） |

字符串索引产物：`binary_analysis/static_a_boringssl_strings.json`（2,096 B，关键词 `h2,alpn,ALPN,SSL_write,SSL_CTX,tls1,quic`）。

可复跑：
```powershell
$py = '.\.venv\Scripts\python.exe'; $bs = 'projects\douyin_41_0_0\ipa\app_bundle\boringssl'
& $py projects\douyin_41_0_0\scripts\static_a_macho.py --bin $bs layout
& $py projects\douyin_41_0_0\scripts\static_a_macho.py --bin $bs strings --keywords 'h2,alpn,ALPN,SSL_write,SSL_CTX,tls1,quic' `
     --out projects\douyin_41_0_0\binary_analysis\static_a_boringssl_strings.json
& $py projects\douyin_41_0_0\scripts\static_a_query.py strings --file projects\douyin_41_0_0\binary_analysis\static_a_boringssl_strings.json --any 'alpn,h2,tls,quic'
```

---

## 5. 签名头：生成点与引用点（静态定位，强度分级）

### 5.1 头名表函数 `0x12ecfb34`（210 insns，函数范围 0x12ecfb34–0x12ecfe7c）

形态：`stp x22,x21,[sp,#-0x30]!` / `sub sp,sp,#0x380` / `add x19,x0,#0x358`，随后循环
`add x0, x20, #0x18*n` + `adrp x1, page` + `add x1, x1, #imm` + **`bl 0xf9b4e44`**（std::string 赋值辅助）
→ 即"把一个对象（x20 基址）的 35 个 std::string 字段填成 TTNet 请求头名"。
函数内另有 `bl 0x12bfa0f0`（疑似 guard/assert）、`bl 0x12ecfe7c`、`bl 0x12dfd6d8`。

**按写入顺序的 35 个头名（全部裸 `__cstring`）**：

| # | 头名 | cstr VA | # | 头名 | cstr VA |
|---|---|---|---|---|---|
| 1 | `x-bd-client-key` | 0x2b68a283 | 19 | `x-tt-trace-id` | 0x2b21c708 |
| 2 | `x-bd-lanusk` | 0x2b68a4ed | 20 | `x-tt-trace-log` | 0x2b24b9e5 |
| 3 | `x-bd-kmsv` | 0x2b68a4f9 | 21 | `x-client-ip-v4` | 0x2b67eea7 |
| 4 | `x-bd-lanusv` | 0x2b68a503 | 22 | `x-tt-bp-v4` | 0x2b68a5b0 |
| 5 | `x-common-params-v2` | 0x2b68a4da | 23 | `transaction-id` | 0x2b378888 |
| 6 | `tt-cold-start` | 0x2b68a50f | 24 | `bypass-boe` | 0x2b68a5bb |
| 7 | `tt-config-updated` | 0x2b68a51d | 25 | `x-tt-request-tag` | 0x2b106580 |
| 8 | `tt-config-version` | 0x2b68a52f | 26 | `x-ss-tc` | 0x2b68a5c6 |
| 9 | `tt-tnc-etag` | 0x2b68a541 | 27 | **`x-ss-dp`** | **0x2b68a5ce** |
| 10 | `tt-tnc-canary` | 0x2b68a54d | 28 | `x-tt-bypass-dp` | 0x2b370515 |
| 11 | **`x-ss-stub`** | **0x2b6742a4** | 29 | `x-ss-req-ticket` | 0x2b68a5d6 |
| 12 | `x-ab-id` | 0x2b68a55b | 30 | `x-vc-bdturing-sdk-version` | 0x2b68a5e6 |
| 13 | `x-tt-store-idc` | 0x2b68a563 | 31 | **`x-khronos`** | **0x2b68a600** |
| 14 | `x-tt-store-region` | 0x2b674a37 | 32 | **`x-gorgon`** | **0x2b68a60a** |
| 15 | `x-tt-store-region-src` | 0x2b674a49 | 33 | **`x-ladon`** | **0x2b68a613** |
| 16 | `x-tt-store-region-did` | 0x2b68a572 | 34 | **`x-tython`** | **0x2b68a61b** |
| 17 | `x-tt-store-region-uid` | 0x2b68a588 | 35 | **`x-argus`** | **0x2b68a624** |
| 18 | `x-tt-local-region` | 0x2b68a59e | | | |

> 该表是**头名**表（名字 → 字段），不是签名值生成逻辑。它证明"A 线签名头的名字在 AwemeCore 内由 TTNet 层统一持有"，
> **不证明**任何签名算法的位置。

### 5.2 各签名头的引用点与证据强度

| 头名 | cstr VA | 引用/包装 | 引用函数（add 形态） | 证据强度 |
|---|---|---|---|---|
| `x-ss-stub` | 0x2b6742a4 | 裸 cstring | 头名表 `0x12ecfb34`；另有 **0x14c88250**（adrp 0x14c882b0, ref 0x14c882b4） | **强**（2 处独立引用） |
| `x-ss-dp` | 0x2b68a5ce | 裸 cstring | 头名表 `0x12ecfb34`；另有 **0x12dfec9c**（adrp 0x12dfee14） | 强 |
| `x-khronos` | 0x2b68a600 | 裸 cstring | 头名表 `0x12ecfb34` | 强（头名表项） |
| `x-gorgon` | 0x2b68a60a | 裸 cstring | 头名表 `0x12ecfb34` | 强（头名表项） |
| `x-ladon` | 0x2b68a613 | 裸 cstring | 头名表 `0x12ecfb34` | 强（头名表项） |
| `x-tython` | 0x2b68a61b | 裸 cstring | 头名表 `0x12ecfb34` | 强（头名表项） |
| `x-argus` | 0x2b68a624 | 裸 cstring | 头名表 `0x12ecfb34` | 强（头名表项） |
| **`x-tt-dt`** | 0x2b374418 | **有 ObjC CFString**：结构 0x3444a8e8（cstr 指针→0x2b374418，len 7） | **0x12b8f51c**（adrp 0x12b8f570, ref 0x12b8f574） | **强（唯一 ObjC 层包装）** |
| `x-tt-device-dtrait` | 0x2b374a34 | 裸 cstring | dtrait 链（`0x7ea4e74` / `0x7ea847c` 引用 URL 0x3444b048 同族） | 中 |
| `x-tt-device-dtrait-token` | 0x2b374a5a | 裸 cstring | 同上 | 中 |

**`x-tt-dt` 有 ObjC 包装的含义**：注册响应 block（`0x13455704`）把 `device_token` 写进存储，
App 层（ObjC）再把该 token 作为 `x-tt-dt` 注入请求头 → 与 AwemeLS 先验"x-tt-dt = 上一轮 device_register 响应的 device_token 链式滚动"
方向一致；但**具体注入代码点（哪个 ObjC 方法读 dToken 并写头）静态未定位 → UNVERIFIED**。
（可复核入口：`-dToken` IMP 0x12b94e40、`-setDeviceToken:` 0x6784c98（BDUG 侧）等，均未见直接头写入。）

### 5.3 明确未定位（UNVERIFIED）与噪声澄清

1. **签名值生成算法**（x-argus/x-gorgon/x-khronos/x-ladon/x-ss-stub）：静态只到"头名 + 头名表"。
   在 `__cstring`/`__const`/`__objc_methname`/`__objc_classname`/`__objc_methtype`/`__oslogstring` 六个 section 里，
   这些名字**没有第二次出现**（除上表引用外），也没有 `gorgon`/`argus`/`ladon` 作为类名的算法实现类。
2. **`Argus*` 类不是网络签名**：索引里 `Argus*` 共 60+ 个类（`ArgusConfigManager` 50 方法、
   `ArgusAspectVerifyHandler` 12、`ArgusAspectVerifyResult` 40、`ArgusFeSchemaVerifyStrategyImpl` 14 等），
   方法名全部是 Web/Lynx 侧校验（`ArgusFeSchemaVerify*`、`ArgusJSBAuth*`、`ArgusFallbackWebMainFrameIntercept*`、
   `ArgusInjectLoginStateVerify*`、`ArgusGPListVerify*`），**不是 HTTP 签名算法**。
   `AWEKMPArgusKMPService` / `ByteKMPIArgusKMPServiceImplWrapper`(5 方法) 是 KMP 桥的 WebView/Lynx delegate 工厂。
3. **`mssdk` 指纹链**：`mssdk` 关键字在已扫 6 个 section **零命中**（AwemeLS 的 `mssdk.bytedance.com`
   `/dc/rnd`、`/ri/report`、`/sdi/get_token`、`/pilvinen/v1/sseelfk/haku` 在本目标未验证）；
   可能域名在其它 section/运行时拼接 → 本线未定位。
4. **`x-helios` / `x-medusa`**：静态零命中（与 AwemeLS 一致）。
5. **`x-ss-tc` / `x-vc-bdturing-sdk-version` / `x-bd-kmsv`** 等头名只在头名表出现，语义未展开。

---

## 6. 请求头注入路径（静态可见）

1. App 业务层构造参数（`TTNetworkManagerApiParameters`，75 方法）；
2. TTNet 请求对象经 `TTNetworkManager`（234 方法）/`TTNetworkManagerChromium`（334 方法）进入 Cronet；
3. C++ 侧 `MDLCronetEngine` / `TTQuicHe` 组装 HTTP 头 —— **头名集由 `0x12ecfb34` 初始化的表提供**（§5.1）；
4. TLS 由 `boringssl` dylib 承担（TLS1.3 + ALPN，h2/h3 的 ALPN 值由 Chromium 网络栈提供）；
5. 请求级开关头包含 `x-ttnet-http-proto-type`、`x-ttnet-bypass-quic-broken`、`x-ttnet-protocol-handler`、
   `x-ttnet-req-biz-id` 等（`x-ttnet-*` 头名在 0x2a5a90a0–0x2b6eab70 区间多处，本节只列已核实项）。

> 注：与 AwemeLS 先验一致，注册链**不通过 `NSMutableURLRequest setValue:forHTTPHeaderField:` 注入签名头**，
> 而是走 `TTInstallGetHTTPRequestSerializer` + TTNetworkManager（见 register_chain 文档 §4.4）。
> 本目标是否完全不存在 NSMutableURLRequest 路径：App 其它业务类里仍有相关调用（未逐条枚举），注册链本身未见 → 表述限定为"注册链"。

---

## 7. 产物与复跑

| 产物 | 内容 |
|---|---|
| `binary_analysis/static_a_layout.json` | AwemeCore 5 segment / 121 section 布局 |
| `binary_analysis/static_a_strings.json` | 6 个 section 的关键词命中（42,158 条，5.5 MB） |
| `binary_analysis/static_a_xref_strings.json` | 19 个目标地址的 adrp+add/ldr xref（3,631 条，其中精确命中约 120 条） |
| `binary_analysis/static_a_objc_all.json` | 全量 ObjC 索引（134,865 类 / 1,869,463 方法，313 MB） |
| `binary_analysis/static_a_objc_classes.tsv` / `static_a_objc_methods.tsv` | 紧凑索引（6.2 MB / 153 MB） |
| `binary_analysis/static_a_boringssl_strings.json` | boringssl dylib 关键词命中 |
| `binary_analysis/static_a_summary.json` | 本文档结论的机器可读汇总 |
| `headers/static_a_classes.txt` | 1,766 个注册/网络相关类（cls_va + 方法数） |
| `headers/static_a_methods.txt` | 1,128 个关键方法（func_start/imp/class/sel/types） |
| `headers/static_a_strings.txt` | 48 条字符串锚点（va + section + 原文 + 备注） |

复跑一键：
```powershell
$env:PYTHONIOENCODING='utf-8'; $py = '.\.venv\Scripts\python.exe'
& $py projects\douyin_41_0_0\scripts\static_a_macho.py  --bin projects\douyin_41_0_0\ipa\app_bundle\AwemeCore layout
& $py projects\douyin_41_0_0\scripts\static_a_impindex.py build
& $py projects\douyin_41_0_0\scripts\static_a_headers.py
```

---

## 8. 未解缺口

1. 签名头值生成函数（x-argus/x-gorgon/x-khronos/x-ladon/x-ss-stub/x-tt-dt）——静态未定位。
2. `mssdk` 指纹域及其 4 个端点——本目标未验证（零命中）。
3. `x-tt-dt` 从 device_token 到请求头的注入代码点。
4. QUIC/H2 的实际切换判定逻辑（`x-ttnet-http-proto-type` 的消费点函数地址）。
5. `boringssl` 的 SSL_write 调用者（即"谁在加密前最后一次改 header"）——需要 dylib↔AwemeCore 的跨模块调用解析（arm64e island 两跳），本线未展开。
