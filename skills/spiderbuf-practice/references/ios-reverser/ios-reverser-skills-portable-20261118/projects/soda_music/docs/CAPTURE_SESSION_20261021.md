# 汽水音乐抓包会话记录（2026-10-21 20:32 – 20:36）

> 目标：hook 汽水音乐 **传输层 + 网络层** 数据接口，完整记录请求相关信息与响应信息（不截断），
> 配置完成后由用户在设备上操作，本记录持续更新。

## 1. 环境与目标

| 项 | 值 |
| --- | --- |
| 设备 | iPhone X（`iPhone10,3`，iOS 16.7.15，palera1n rootless） |
| UDID | `CHANGE_ME_REQUIRED` |
| App | 汽水音乐 `com.soda.music` v**21.1.0** build 100211010，可执行文件 `SchubertAppStore`（ByteDance 代号 Schubert/luna） |
| Frida | 主机 `.venv` frida 17.15.3 ↔ 设备魔改 `coreservd`@127.0.0.1:27045（`re.coreload.svc2`） |
| 启动方式 | `--mode spawn` 冷启动：hook 先于 App 正文装入，保证连接从头抓取（HPACK 上下文完整） |
| 记录器 | 后台 job `pwsh-89b123c97a3b4130`（`.venv\Scripts\python.exe projects\soda_music\scripts\capture.py --mode spawn --duration 0`）；用户操作结束后已停止，证据冻结 |

## 2. hook 配置（全部纯原生 Interceptor，无 ObjC bridge）

传输层（明文）：

- `SSL_write` onEnter / `SSL_read` onLeave，覆盖：
  - App 自带 `SchubertAppStore.app/Frameworks/boringssl.framework/boringssl`（base `0x11d384000`）
  - 系统 `/usr/lib/libboringssl.dylib`
  - 自动扫描所有已加载模块导出，按符号地址去重
- 每个 `SSL*` 记录 SNI / ALPN / fd（`SSL_get_servername` / `SSL_get0_alpn_selected` / `SSL_get_fd`）
- `SSL_set_tlsext_host_name` 兜底 SNI

网络层：

- `connect` / `connectx`（Darwin sockaddr：IPv4/IPv6 + port，fd→对端）
- `getaddrinfo`（DNS 域名）
- `sendto` / `recvfrom`（UDP/QUIC 数据报全量 payload）
- Network.framework：`nw_connection_start` + `nw_connection_copy_endpoint` + `nw_endpoint_get_hostname/port`；
  `nw_connection_send` 的 `dispatch_data` 明文（dispatch_data_create_map 可用时）
- `pthread_getname_np` 线程名特征清洗（只清 gum-js/gmain 类，不改业务逻辑）

hook 状态（启动即确认）：`ssl:boringssl ok=True W/R/SNI/ALPN/fd 全真`、`ssl:libboringssl.dylib ok=True`、
`connect/connectx/getaddrinfo/sendto/recvfrom/nw_connection_start/nw_connection_send ok=True`。

## 3. 证据目录

- 原始证据：`projects/soda_music/capture/soda_20261021_203216/`
  - `events.jsonl`：控制事件 + tls_session + net 事件（14,523 行）
  - `streams/*.bin`：传输层/网络层原始字节（按到达顺序，512KiB/块，**不截断**；合计 ~91 MB）
  - `streams.jsonl`：每块索引（stream/off/len/ts）
  - `status.json` / `summary.json`：实时与最终统计
- 解析产物（全量）：`projects/soda_music/artifacts/parse_20261021_203713/`
  - `flows_full.md`：逐条完整请求/响应（headers 全量；文本 body 全文；二进制 body 落 `bodies/*.bin` + sha256）
  - `flows_full.json`、`SUMMARY.md`、`bodies/`
- 点赞专项证据：`projects/soda_music/artifacts/like_chain_20261021_203718/`（LIKE_CHAIN.md / LIKE_CHAIN.json / LIKE_TABLE.json）
- 点赞记录文档：`projects/soda_music/docs/LIKE_CHAIN_20261021.md`

## 4. 抓取结果（20:32:16 – 20:36:48）

- 69 个 TLS 会话；W 584 块 / 1,557,836 B；R 5,423 块 / 54,154,963 B
- 解析 265 条 flow（HTTP/2 221 / HTTP/1.1 44），主要 host：
  - `api5-lq.qishui.com`(97)、`log5-lq.qishui.com`(19)、`api3-lq.qishui.com`、`conf5-lq.qishui.com`
  - `security.snssdk.com`、`log.snssdk.com`、`mon.zijieapi.com`、`mssdk.bytedance.com`、`pitaya.bytedance.com`
  - `tnc0-aliec2.zijieapi.com`（TNC 域名调度）、`is.snssdk.com`/`abtest-ch.snssdk.com`
  - `frontier100-normal.zijieapi.com`（WebSocket 101，`/ws/v2`）
  - 媒体 CDN：`v*-luna.douyinvod.com`（audio_mp4 206，完整 body）、`*.douyinpic.com`、`*.douyinstatic.com`
- 网络层：DNS 解析、connect 目标、QUIC/UDP 数据报（媒体 QUIC 仅网络层密文可见，TCP/TLS fallback 的媒体已明文捕获）
- 用户操作段（20:34:47–20:35:08）完整命中 3 次点赞，链路已还原（见 LIKE_CHAIN_20261021.md）

## 5. 边界

- 媒体 QUIC（UDP/443）明文不可解（无导出密钥）；该类流量只有网络层数据报与端点。
- 系统代理抓包期间在 PC 代理链上（设备 `127.0.0.1:7892` → PC 7892），点赞等 HTTP API 均走 TCP/TLS，不受影响。
- 签名/风控头生成逻辑不在本抓包范围；已派发静态分析与 VM 破虚拟化子代理（task-2/task-3）。

## 6. 复现

```powershell
.\.venv\Scripts\python.exe projects\soda_music\scripts\precheck.py
.\.venv\Scripts\python.exe projects\soda_music\scripts\capture.py --mode spawn --duration 0
# 用户操作结束后 Ctrl-C；解析：
.\.venv\Scripts\python.exe projects\soda_music\scripts\parse_flows.py
```
