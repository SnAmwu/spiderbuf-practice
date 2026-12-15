# 懂车帝网络链路 + 抓包方法（2026-07-17 重写，纠正旧结论）

> ⚠️ 本文 2026-07-17 大改。旧版结论「hook 系统 libboringssl 即可抓」**对核心业务 API 是错的**，
> 详见下「三层网络真相」。核心 API 只能走 **ObjC 层抓包**。

## 结论摘要

| 项 | 值 |
|---|---|
| Bundle | `com.ss.ios.auto`（AutoMobile / 懂车帝 9.1.6，`aid=36`，`app_name=automobile`）|
| 业务主域 | **`api.dcarapi.com`**（+ `api5-normal/api3-normal.dcarapi.com` 由 TNC 调度）；passport 走 `security.snssdk.com` |
| 传输 | **TCP:443 / HTTP2**（实测 udp443=0，本轮**未走 QUIC**）|
| 网络栈 | 字节 **TTNet / cronet**(Objective-C `TTNetworkManager` 门面 + C++ chromium 内核) |
| **绕代理** | TTNet **不吃系统 HTTP 代理** → Charles/mitmproxy 抓不到业务；必须 hook |

## 三层网络真相（本轮实证，别再踩）

App 内**并存两份 BoringSSL**，抓包成败全看抓哪一份：

1. **`boringssl.framework`**（独立动态库，导出标准 `SSL_read`/`SSL_write`，cryptid=0）
   → 只承载**边角料**：settings/v3、passport 头像、广告、gecko、监控埋点、DoH。
   → hook 它（`scripts/live_capture.py` + `hooks/ssl_capture.js`，解 h2+HPACK）能抓，但**抓不到业务 API**。
2. **TTNet cronet 自带的私有静态 BoringSSL**（**静态编译进主二进制、符号剥离、多层 thunk 混淆**）
   → 承载**全部核心业务 API**(登录/关注/motor feed/搜索)。`findExportByName('SSL_write')` 找不到，
   模式扫描也难(thunk 混淆)。**标准 SSL hook 一律漏抓**——这是旧 NETWORK.md 的错。
3. 系统 `libboringssl.dylib`：只零星系统流量。

**判据**：冷启动 boringssl.framework hook 抓 100+ 边角料接口,却**一个 `api.dcarapi.com/motor/*` 业务请求都没有** → 业务走的是第 2 份。

## ✅ 可行抓包法：ObjC 层（TTNetworkManager 序列化器）

绕开 SSL 混淆,在**明文序列化层**抓,不管底层哪份 BoringSSL：

- 工具：`scripts/ttnet_capture.py`（驱动）+ `objc_agent/agent_capture.js`（agent，frida-compile 打包 `frida-objc-bridge`）。
- hook 点：
  - 请求 `TTHTTPRequestSerializerBaseChromium -URLRequestWithURL:headerField:params:method:...`
    （及 `URLRequestWithRequestModel:`）→ 拿 NSURLRequest 的 URL/参数/头/HTTPBody。
  - 响应 `TTHTTPJSONResponseSerializerBaseChromium -responseObjectForResponse:jsonObj:...` → 拿响应 NSData/JSON。
- 跑法：`python scripts/ttnet_capture.py spawn`（spawn 前装 hook，轮询等 TTNet 类加载后装一次；**别周期重装**→ isecgm 判篡改闪退）。
- 产物：`capture/ttnet_decoded.log`（人读）+ `capture/ttnet_endpoints.txt`（去重接口表，本轮 71 接口）。
- **局限**：签名头(x-argus/gorgon/helios/medusa)是 native cronet 在序列化器**之后**加的，ObjC 层看不到；
  接口 URL/参数/body/响应完整,签名算法另见 `SIGN_PURE_IOS.md`（已离线还原）。

> frida 连接必须走魔改 27045（`scripts/frida_conn.py`），严禁 `get_usb_device`（27042 被检测秒退）。
> frida17 读内存用 `ptr.readByteArray(len)`，非已移除的 `Memory.readByteArray`（踩过，抓 0 的坑）。

## 启动链路（典型，2026-07-17 冷启动实测）
1. TNC 域名调度 `tnc0-aliec2.zijieapi.com/get_domains/v5/` + `security.snssdk.com/api/byte/config/v5/`
2. 设备/配置 `service/2/device_register/`、`is.snssdk.com/service/settings/v3/`、`motor/backup/common_config/`
3. 首页/业务 `api.dcarapi.com/motor/brand_go/v8/brand/`、`/motor/category_*`、`/motor/card/api/v2/*`、`/motor/searchapi/*`
4. 登录 `security.snssdk.com/passport/*`（详见 `LOGIN_FOLLOW_APIS.md`）
5. 埋点 `datasail5-*.dcarapi.com/service/2/app_log/`、`mon11-misc-lf.zijieapi.com/monitor/*`

## 接口详单
- 登录（Apple SiWA）+ 关注/点赞：`docs/LOGIN_FOLLOW_APIS.md`
- 全量去重接口表：`capture/ttnet_endpoints.txt`
