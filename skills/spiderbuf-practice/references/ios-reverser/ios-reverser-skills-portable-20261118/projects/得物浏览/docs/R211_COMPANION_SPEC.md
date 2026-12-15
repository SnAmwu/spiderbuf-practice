# R211 原生伴随面 / SLS 请求规格（基于 R211-B 原始 events，[RAW]）

> 数据源：`artifacts/r211_transport/captures/run_20261019_011158/events_20261019_011158.jsonl`（900.3 s）。
> 用途：给 pure_client 的伴随面补齐提供**逐 host/path 的可执行规格**。请求体仍为盲区（Cronet 内部，等 R211-C2 B/C）。

## 1. 定时/心跳类（必须按时间对齐）

| 面 | 原生形状 | 次数/900s | pure_client 现状 | 差距 |
|---|---|---|---|---|
| Sensors `/sa` | `POST https://sensors.dewu.com/sa?project=production`，≈10 s 心跳 | **93** | 只有页面事件批（进入/滚动/退出），无 10s 心跳 | 需新增会话级心跳调度 |
| SLS 日志 | `POST https://du-app.cn-hangzhou.log.aliyuncs.com/logstores/<store>/shards/lb`，启动爆发 + 5/10 min | **29** | 仅 `ios_aliyun_log` 编解码，**未接线** | 需按 logstore 分批 + 定时 |
| SLS widget | `POST https://dw-widget.cn-hangzhou.log.aliyuncs.com/logstores/du-business-prd/shards/lb` | **2** | 无 | 同上 |
| client-log | `POST/GET https://du-client-log.oss-cn-shanghai.aliyuncs.com/iOS/Logs/App/<YYYY>/<MM>/<DD>/<HH>/<userId>/<ts>_0.zip` | **2**（仅响应侧可见） | 仅 ulSwitch 配置面 | 需 zip 直传（路径含 userId/时间） |
| app-log | `POST https://app-log.dewu.com/log/accept/v1/ab`（h2） | **2** | 无 | 需新增 |

### 1.1 SLS logstore 清单（du-app）

| logstore | 次数 |
|---|---:|
| `du-security` | 10 |
| `rn-prd` | 5 |
| `apm` | 5 |
| `other` | 2 |
| `apm-business` | 2 |
| `du-network` | 2 |
| `cold-duapp` | 2 |
| `du-iosarch` | 1 |

全部 `POST /logstores/<store>/shards/lb`，响应 200/242 B ACK。

## 2. 启动配置类 app.dewu.com（业务 API 面，按需对齐）

| Path | 次数 | 关键 query |
|---|---:|---|
| `/api/v1/app/wireless-resource-console/RNClient/resourceList/0` | 3 | `newSign` |
| `/api/v1/app/search/lexicon/v3/background_words` | 3 | `newSign` |
| `/api/v1/app/advertisement/adv/frequency/report`、`/metrics/report`、`/adv/getHomePopAdv` | 1 each | `newSign` |
| `/api/v1/app/dnps/v1/rule/page-id-list` | 1 | `newSign` |
| `/api/v1/app/commodity/ice/lv/spu/list`、`/background/img` | 1 each | `newSign` |
| `/hacking-growth-app/v1/common/{dynamic/privacy-policy-notice,preload-config,pop/all-config,growth/config}` | 各 1 | `newSign` 或 `appId/app_build/brand/duid/emu/isProxy/isRoot/mode` |
| `/api/v1/app/user_center/app/startup` | 1 | `newSign` |
| `/api/v1/app/wireless-platform/app/update2` | 1 | `appId/appKey/app_build/brand/buildNumber/cv/duid/emu/...` |
| `/sns-itr/v1/custom-emojis/list`、`/sns-conf/v1/config/client-conf`、`/sns-light/v1/light-icon/get` | 1 each | 见上（含 `mode/angleAb`） |
| `/api/v1/app/delivery-attribution/v1/common/asaV2` | 1 | `newSign` |
| `/api/v1/app/wireless-platform/pva/cl` | 1 | `newSign` |
| `/api/v1/app/wireless-resource-console/client/resourceList` | 1 | `newSign` |

协议：这些 **HTTP/1.1**（R211-B 实测）；`/sa` unknown；imagex/app-log 为 h2。

### 2.1 请求方法（新增硬证据，来自 upload-body observer 冷启动 `run_20261019_063428`）

R211-C2 只能看到 URL/协议；upload-body observer 的 `Cronet_UrlRequest_InitWithParams` hook 首次给出**方法**（420 s 冷启动，87 个请求）：

| 面 | 方法 | 次数（420s 冷启动） |
|---|---|---:|
| `sensors.dewu.com/sa` | **POST** | 44（≈10s 心跳） |
| SLS `du-security/shards/lb` | **POST** | 3（启动爆发） |
| SLS `rn-prd/shards/lb` | **POST** | 2（启动爆发） |
| `imagex-cdn.dewu.com/.../*.heic` | GET | 若干 |
| `app.dewu.com` 启动配置/业务 API | **多数 POST**（`growth/config`、`update2`、`light-icon` 为 GET） | 21 |
| `app-log.dewu.com/log/accept/v1/ab` | **POST** | 1 |
| `dw-widget.../du-business-prd/shards/lb` | POST | 1 |

方法分布：GET 14 / POST 73。→ 伴随面复刻必须按上表使用正确方法；此前 `/sa`、SLS、app-log 的方法未知，这里补齐。

## 2.2 SLS logstore 请求形状（冷启动确认）

冷启动 420 s 内出现 `du-security` 3 次、`rn-prd` 2 次（启动爆发）；R211-B 900 s warm 观察到的 `apm/apm-business/du-network/cold-duapp/du-iosarch/other` 需要更长窗口/互动才会触发。请求体仍未采到（见 `artifacts/r211_transport/upload_body/` 的数据面设计问题，待修）。

## 3. 图片面

- `imagex-cdn.dewu.com` 图片（h2），`cut-img/...jpg~tplv-...heic`、`png~tplv-...heic`，200，单张 ~131 KB 级（R211-B read bytes 统计）。
- pure_client 浏览链媒体目前走 app 面，**未按 imagex-cdn host 对齐**。

## 4. 与 pure_client 现有 9 面的差异汇总

| pure_client 已实现 | 原生是否观察到 |
|---|---|
| `ipv4.dewu.com/` 出口探测 | 本轮未出现（启动期 capture_01 有） |
| HTTPDNS `106.11.25.31/151623/ss` | 本轮未出现（启动期有） |
| `cdn.dewucdn.com/client-log/.../ulSwitch.json` | 本轮未出现 |
| OSS `buried-point-img.../app/eventList` | 本轮未出现 |
| `sensors.dewu.com/config/iOS.conf` | 本轮未出现 |
| `cdn.dewu.com/client-event-conf/monitor-events.json` | 本轮未出现 |
| `apk.dewu.com/ios_resource/config/6.1.5/Release_rsl_3.json` | 启动期出现（R208） |
| `cfg.dewu.com/config/release-<appKey>.json` | 启动期出现（R208） |
| `app.dewu.com/.../client/cold2` | 启动期出现（R208） |
| **新增缺失** | `/sa` 10s 心跳、8 个 SLS logstore、dw-widget、client-log zip、app-log/ab、启动配置 API 群、imagex 图片 |

> 注：R211-B 是 warm/前台 900s 窗口，启动期专属面（ipv4/httpdns/ulSwitch/eventList/sensors config/monitor）不在窗口内属正常；以 R208 启动 capture 为准。

## 5. 补齐优先级（等 R211-C2 B/C 拿到请求体后执行）

1. **P0 调度**：`/sa` ≈10 s 心跳 + SLS 启动/5/10 min 批次（形状已定，body 待 CModule 采证）。
2. **P1**：client-log OSS zip、app-log `/log/accept/v1/ab`。
3. **P2**：app.dewu.com 启动配置 API 群（按是否影响浏览/留存排序验证）。
4. **P3**：imagex-cdn 图片面按 host 归栈（Cronet 等价栈未实现，先记录）。

## 6. 证据

- events：`artifacts/r211_transport/captures/run_20261019_011158/events_20261019_011158.jsonl`
- 报告：`artifacts/r211_transport/CAPTURE_REPORT_R211.md`
- 时间线：`docs/R211_TRANSPORT_TIMELINE.md`
- 工厂缺口表：`docs/R209_TRANSPORT_GAP.md` §6、`docs/R210_FACTORY_DESIGN.md` §5.1
