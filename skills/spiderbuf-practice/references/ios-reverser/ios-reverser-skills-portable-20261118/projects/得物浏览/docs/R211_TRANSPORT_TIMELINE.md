# R211 传输时间线（独立复核，[RAW]）

> 数据源：`artifacts/r211_transport/captures/run_20261019_011158/events_20261019_011158.jsonl`（900.3 s，Cronet C API 观察）。
> 本文件由 Lead 直接解析原始 events 复核，不依赖 teammate 摘要。

## 1. 主机 / 协议分布（154 个 Cronet 请求）

| Host | 请求数 | 协议（响应侧） | 栈 |
|---|---:|---|---|
| `sensors.dewu.com` | 93 | unknown（`negotiated_protocol` 空） | **Cronet** |
| `du-app.cn-hangzhou.log.aliyuncs.com` | 29 | HTTP/1.1 | **Cronet**（SLS） |
| `app.dewu.com` | 24 | HTTP/1.1 | **Cronet** |
| `imagex-cdn.dewu.com` | 4 | **h2** | **Cronet**（图片） |
| `app-log.dewu.com` | 2 | **h2** | **Cronet** |
| `dw-widget.cn-hangzhou.log.aliyuncs.com` | 2 | HTTP/1.1 | **Cronet**（SLS） |
| `du-client-log.oss-cn-shanghai.aliyuncs.com` | 2（仅响应侧可见） | HTTP/1.1 | **Cronet**（zip 直传） |
| `dav.dewu.com` | 3 | HTTP/1.1 | 系统 `libboringssl` |

响应协议合计：h2 **6**、HTTP/1.1 **57**、unknown **93**。**h2 只出现在 imagex-cdn 与 app-log**；业务 API、SLS、OSS client-log 全部 HTTP/1.1。

## 2. `/sa` 心跳（sensors.dewu.com）

- 93 次 `POST /sa?project=production`，跨度 **892.3 s**；
- 间隔：min **83 ms**（启动 burst）、median **9999 ms**、max **12009 ms** → **≈10 s 常驻心跳**，不依赖浏览；
- 响应 200 / 217 B（见 teammate 报告）。

## 3. SLS 批次时间线（相对首个 Cronet 请求）

```text
+0.8 ~ +7.2 s   29 次（启动 burst，含 du-app 与 dw-widget 多个 logstore）
+307.1 s        1 次（≈5 min）
+607.1 s        1 次（≈10 min）
```

全部 `200`/`242 B ACK`。→ **启动爆发 + 5 min + 10 min 定时批次**可复现。

## 4. client-log

- 2 个响应指向 `du-client-log.oss-cn-shanghai.aliyuncs.com/iOS/Logs/App/2026/10/18/10/2956991349/<ts>_0.zip`，HTTP/1.1、200/310 B；
- 请求侧 `cronet_req_init` 未见对应 URL（**请求事件盲区**，可能早于 hook 或走 `UploadDataProvider`），需 CModule 补。

## 5. QUIC / UDP

- `udp_socket` 事件 102 个（Cronet 97），**无任何 `udp` 业务流量事件**（`udp_fds_with_traffic=0`、`udp_dest_ports={}`）；
- `quic_migration_*` 与 `ssl_cipher/version` 为盲区（LoadInfo 不可用）；
- 判定：**本 900 s 窗口未观察到 QUIC 业务流量**（强度中）。

## 6. 对 pure_client 的直接含义

1. **栈归属**：除 dav 外，SLS/`/sa`/app-log/client-log/imagex 全走 Cronet → 纯客户端若继续用系统 Safari 栈替代，会在 TLS 指纹/ALPN/h2 行为上与原生分叉。
2. **调度**：`/sa` ≈10 s 心跳、SLS 启动+5/10 min、client-log 启动期 zip——这三条是可直接对齐的确定性形状。
3. **协议**：业务 API/SLS/OSS 用 HTTP/1.1，imagex/app-log 用 h2；纯客户端当前按域分栈需按此表重排。
4. **仍缺**：Cronet 请求体（SLS/`/sa`/client-log）、cipher/版本、本地 socket 字节归因 → 由 R211-C CModule 补齐。

## 7. 证据

- events：`captures/run_20261019_011158/events_20261019_011158.jsonl`（sha256 见 run 级 `SHA256SUMS`）
- 报告：`CAPTURE_REPORT_R211.md`；观察器：`hooks/transport_observe.js`（sha256 `8775850f…`）
- 相关决策：`docs/R209_TRANSPORT_GAP.md` §6、`docs/R210_FACTORY_DESIGN.md` §5.1
