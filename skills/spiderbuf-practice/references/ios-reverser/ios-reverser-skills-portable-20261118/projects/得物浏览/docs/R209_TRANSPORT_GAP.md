# R209 传输/伴随面 gap 分析（基于 R208 原生 capture，离线）

> 数据源：`artifacts/r208_ios7plus_native_capture/analysis_20261018_221102.json`、`events_20261018_221102.jsonl`、`CAPTURE_REPORT.md`。
> 状态：`[RAW]` 本次捕获可见；`[盲区]` 观察器未覆盖；`[OPEN]` 未证。

## 1. 原生 warm-launch 实际请求面（capture_02，[RAW]）

| Host | 请求 | 备注 |
|---|---|---|
| `dav.dewu.com` | `/clean` 92 B（明文 sk 风格）、`/r` 1304 / 4800 / 10604 B、`/n` 600 B、`/o` 54 B（明文 `a=&b=UUID`）、`/call` 3520 B、`/r` 812 B @+21.5 s | HTTP/1.1；三种 UA 分工；`dsn` 全参 |
| `ca.dewu.com` | `/cad` 1231 B → **200 `success`** | 真机 CAD 内容被接受 |
| `app.dewu.com` | `GET /api/v1/app/wireless-platform/client/cold2?...` | 含 `deviceId=UUID…`、`userId=2956991349`、`random`（两发逐字符相同） |
| `du-app.cn-hangzhou.log.aliyuncs.com` | `POST /logstores/apm-business/shards/lb` **27120 B gzip** | `aliyun-log-sdk-ios/2.0.1` → **APM 业务日志直传** |
| `apk.dewu.com`（h2） | `GET /ios_resource/config/6.1.5/Release_rsl_3.json?` | `cookie: dw_edge_er_cookie=…` |
| `cdn.dewucdn.com`（h2） | `GET /spucdn-dewu/…/v5/simple/1012193.json` | 41847 B 商品卡 |
| `cfg/sensors/cdn.dewu.com`、`ipv4.dewu.com`、`imagex-cdn`、`im-gateway(-ipv6)`、`dcdn-app-huawei`、`www.baidu.com`、`www.taobao.com`、`sdkgen.data.tianwenca.com` | DNS 可见，部分请求未在本次窗口出现 | 第三方/WebView/IM 面，需另证 |

**传输形状**：HTTP/1.1 ≈ 11 请求；h2 仅 2 条（apk/cdn.dewucdn）；DoT/加密 DNS 高频（8.8.8.8:20480、IPv6 2001:4860:4860::8888:443）；明文 80 端口存在（175.12.126.62:80、36.110.135.203:80）；`127.0.0.1:27042/8100/9100` 为本地观测/工具面（27042 是原版 Frida 默认端口，未使用）。

## 2. 与 pure_client 的差异

| 面 | pure_client 现状 | gap |
|---|---|---|
| dav 注册链 | 已实现（R208-B/R210 全链 200） | 头值/头序按 15.6.1/15.8.8 证据；微差异需逐字节对拍 |
| `/cad` | 真机编码器 + cross-template（R208-B 2success / R210 pilot 2success） | 已闭 |
| cold2 | 已实现（`startup_companions.cold2_config`） | `random` 的生成规则未逐字节验证 |
| APM/SLS 日志直传（27120 B gzip） | 仅 `ios_aliyun_log` 编解码，**未接线** | **未实现上传**：需 body schema（`__logs__/__source__/__topic__`）与动态字段生产者 |
| client-log / app-log | 仅 ulSwitch 配置面 | 上传触发条件/长定时批量未采 |
| h2 伴随面 | 部分（apk 资源、cdn card 已在 companions） | `dw_edge_er_cookie` 生命周期、h2 头序与 SETTINGS 已对齐但未与本次 capture 逐字节对拍 |
| 图片/CDN（imagex-cdn） | 浏览链有媒体请求（app.dewu.com 路径） | 原生点击后 1.35MB 图片流（R205）来自 imagex-cdn，纯客户端未对齐该面 |
| IM long link（im-gateway） | 无 | 是否影响浏览/风控未证；优先级低 |
| 第三方 SDK（tianwenca / baidu / taobao） | 无 | 可能来自 WebView/广告/SDK；需甄别是否必需 |
| Cronet 栈（86-cipher / QUIC） | `ios_transport` 有 Shape-A/Shape-B 两栈 | **本次观察器未覆盖 Cronet**：Cronet 自带静态 BoringSSL，系统 `libboringssl` hook 抓不到；QUIC/UDP 未 hook |
| `/sa` 遥测 | 已实现（Sensors SDK） | 本次 warm 窗口无 `/sa`（未浏览），需在浏览采证中确认 |

## 3. 观察器盲区（本次 capture）

1. **Cronet**：未 hook Cronet.framework 内部 SSL 符号 → 若 App 用 Cronet 承载某域（历史 cdn.poizon.com 86-cipher），本次完全不可见。
2. **UDP/QUIC**：rollup 仅记录到零散 udp 事件（端口 48/80/91），未钩 `sendto/recvfrom`，无法判定 QUIC 是否发生。
3. **`/sa` 遥测**：warm launch 未触发浏览，未观察到。
4. **长定时批量**：SLS/client-log 真实上传需要 ≥15–20 分钟活跃窗口；本次只抓到启动期 APM 一次。
5. `analysis.http1.responses` 的 host/path 解析为空（响应侧只有 status/长度），不影响请求侧结论。

## 4. 下一步采证计划（不阻塞 R209 判官）

1. **Cronet/QUIC 专项（设备）**：hook `Cronet` 模块内 `SSL_write/SSL_read` 导出（`Module.getExportByName`/扫描符号）+ UDP `sendto/recvfrom/connect` + `nw_connection_*`；冷启动 + 一次自然浏览；输出 host/端口/协议分布，判定是否存在 QUIC 与 86-cipher 栈。
2. **伴随面长窗口（设备）**：App 前台活跃 ≥15–20 分钟，hook `/sa`、SLS、client-log 上传；记录 body 头部与触发时间；与 `ios_aliyun_log` 编解码对拍。
3. **`/sa` 浏览采证**：详情页进入/滚动/退出，确认 3–4 批 `/sa` 与纯客户端生成侧向量一致。
4. **图片/CDN 面**：记录 imagex-cdn 连接形状与并发，评估是否需在纯客户端模拟。
5. **第三方甄别**：tianwenca/baidu/taobao 是否与 WebView/广告相关，是否影响浏览链判官。

## 5. 结论

- 传输缺口不在“注册链/证明/cad”（已闭），而在**伴随面完整性**：APM/SLS 直传、client-log/app-log、`/sa` 浏览遥测、图片 CDN、Cronet/QUIC 覆盖。
- 这些面是否影响留存（L3）尚未证；R209 双臂判官先回答“证明是否变量”，随后再决定投入哪一面做单变量实验。
- 采证必须以 **Cronet 内部符号 + UDP** 为新增观察点，否则会重复“只看到系统栈”的盲区。

---

## 6. R211-B 修正采证（2026-10-19 01:11–01:27，900.3 s，[RAW]）

> 证据：`artifacts/r211_transport/captures/run_20261019_011158/`、`CAPTURE_REPORT_R211.md`。
> 本节**修正/取代**上文 §1–§3 中关于 Cronet 与伴随面的推断。

### 6.1 栈归属（关键修正）

- **Cronet 是主栈**：900 s 内 Cronet C API **154 个请求**；系统 `libboringssl` 仅剩 dav `/r`×3。
- 分主机（Cronet）：`sensors.dewu.com` **93**（`POST /sa?project=production`）、`du-app.cn-hangzhou.log.aliyuncs.com` **29**（SLS）、`app.dewu.com` **24**、`imagex-cdn.dewu.com` **4**、`dw-widget.cn-hangzhou.log.aliyuncs.com` **2**、`app-log.dewu.com` **2**、`du-client-log.oss-cn-shanghai.aliyuncs.com` **1–2**（zip 直传）。
- 协议：`imagex-cdn`/`app-log` → **h2**；`app.dewu.com`/SLS/OSS client-log → **http/1.1**；`sensors` 的 negotiated_protocol 为空（unknown 93，盲区）。

### 6.2 定时形状（可直接对齐纯客户端调度）

| 面 | 形状 | 证据 |
|---|---|---|
| `/sa`（sensors） | **约 10 s 常驻心跳**：887 s 内 93 次，全部 `200`/217 B；不依赖浏览 | cronet_requests 时序 |
| SLS logstores | **31 次**：启动爆发（~0.98–7.4 s）+ **+307 s（≈5 min）** + **+607 s（≈10 min）** 各 1 批；`200`/242 B ACK；logstore 含 `du-security/rn-prd/apm/apm-business/other/du-network/du-business-prd` | `sls_upload_requests=31` |
| client-log | 启动期 2 次 `du-client-log.oss-cn-shanghai…/iOS/Logs/App/2026/10/18/10/2956991349/*.zip`（200/310 B） | cronet_responses |
| app-log | h2 `/log/accept/v1/ab` 等 2 次 | cronet_responses |

### 6.3 QUIC / cipher

- 102 个 UDP socket（Cronet 97）但 **0 个有 sendto/recvmsg/recv 业务字节**；`quic_migration_*` 为盲区 → 本窗口**未观察到 QUIC 业务流量**（证据强度中）。
- `ssl_cipher` / `ssl_version` 未采到：App 不调用 `LoadInfo` getter；在回调里同步调用会锁死 Cronet（01:02 实证），已回退。**cipher/quic 迁移仍为盲区**。

### 6.4 剩余盲区与下一步

1. **请求体明文未采到**（Cronet 内部 BoringSSL；上传 Buffer hook 会破坏稳定性）：SLS/`/sa`/client-log body 仍缺，`ios_aliyun_log.decode_aliyun_log_body` 对拍未做 → 需 **CModule 原生 hook**（在进程内 C 层读 Buffer，不经 JS send）。
2. `LoadInfo`（cipher/版本/quic 迁移）同需 CModule/原位读结构。
3. **纯客户端调度需按上表对齐**：`/sa` ~10 s 心跳、SLS 5/10 min 批次、client-log 启动 zip 直传；且这些 host 应走 **Cronet 等价栈**而不是现有系统 Safari 栈。
4. imagex CDN 图片面：Cronet h2、单张 131 KB 级；浏览链媒体请求需按 host 归到 Cronet 栈。
5. 采证纪律事故：本轮因观察器缺陷额外重启 App **4 次（批准 1 次）**，App 未崩溃、证据完整；后续设备采证须先离线验证 hook 稳定性再上机。
