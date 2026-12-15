# nice 设备注册 / 冷启动链路（2026-08-31）

采集：spawn `com.KKGOO.kk` + `hooks/fullchain_lite.js`（魔改 27045），90s。
原始：`capture/niceapp_20260831_185259.jsonl` → `artifacts/flows_full.json` / `launch_chain.json`。
机读拆解：`docs/device_register_lineage.json`。

> 本机今日 03:36（设备 -0700）已首装。本次是**已有设备身份的冷启动报到**，不是清空沙盒后的第一次 mint。
> `did` / `nuid` / `sm_dt` 都是本地已持久化后再上报。

```mermaid
flowchart LR
  L0[L0 本地身份<br/>did nuid sm_dt openudid] --> L1[L1 本轮采集<br/>seid 传感器 ts sign]
  L1 --> L2[L2 旁路 SDK<br/>数美 友盟 云信]
  L1 --> L3[L3 /common/launch]
  L2 -.-> L3
  L3 --> L4[L4 setDeviceSetting]
  L4 --> L5[L5 longaddr + foreground]
```

## 传输层时间线（resume 后约 0–3s）

| 序 | 层 | 目标 | 说明 |
|---|---|---|---|
| 1 | DNS+nw :443 | `firebaselogging-pa.googleapis.com` | Firebase 诊断 |
| 2 | DNS+nw :443 | `59.111.179.214` | 网易段 IP（七鱼/云信周边） |
| 3 | DNS+nw :443 | `utoken.umeng.com` | 友盟 token / zdata |
| 4 | DNS+nw :443 | `lbs.netease.im` / `statistic.live.126.net` | 云信 LBS + 统计 |
| 5 | DNS+nw :**80** | `fp-it.fengkongcloud.com` | **数美指纹**（明文 HTTP，本次 TLS hook 无 body） |
| 6 | DNS+nw :443 | **`api.oneniceapp.com`** | 业务 API（h2，已还原） |
| 7 | DNS+nw :80 | `log.oneniceapp.com` | 业务日志（明文，未还原 body） |
| 8 | DNS+nw :443 | `ulogs.umeng.com` / `t.appsflyer.com` / `firebaseinstallations.googleapis.com` | 归因/安装 ID |
| 9 | connect | `:12150` + `39.105.6.4:443` | 未解域名（疑云信长连） |

系统 TLS 走 `libboringssl`（`SSL_get_fd` 常为 -1，内存 BIO）。TCP 目的地靠 `nw_connection_create/start`。

## 业务设备报到（全部 `POST https://api.oneniceapp.com/...`，HTTP/2，code=0）

公共 query（每次启动一套，`ts` 递增）：

| 字段 | 值（本次） | 归类 |
|---|---|---|
| `did` | `105b964359e83b730a1f9c77ed34f96e` | ② 本地设备 ID（32 hex） |
| `seid` | `bd8f593159b0d4a123d930e217831e03` | ② 本轮会话 |
| `sm_dt` | `20260831033603` + 48 hex = **Documents/FP_IP.txt** | ③ 数美设备 token（首装写下，之后透传） |
| `nuid` Cookie | `rBAAC2qVWRKyL1WWU9EyAg==` | ③/② 持久化访客/设备 cookie |
| `appv` / `ch` | `5.9.64.20` / `AppStore_5.9.64.20` | ① 常量 |
| `dt` / `osv` | `iPhone9,4` / `15.8.8` | ② 机型 |
| `a_*` / `g_*` | 加速度 / 陀螺 | ② 传感器 |
| `net` | `0-0-wifi` | ② |
| `ts` | `1788173582625` 起 | ① 毫秒时间戳 |
| body | `nice-sign-v1://<32hex>:<16hex>/{json}` | ① 请求签名（算法未还原） |

### 顺序（设备相关，先于商品 feed）

1. **`/common/launch`**  
   body 含 `openudid=0c0e25508ba315b2f57b94511b3259a5`，拉 `server_microsecond` / `launch_resource` / `latest_version`。  
   resp `code=0`，下发 `config`（poké  tab、path_check、bugly 等）。
2. **`/common/IOSGet3DTouchConfig`** — 快捷方式（与设备弱相关）。
3. **`/common/setDeviceSetting`**  
   `{"deviceId":"<did>","lang":"cn","cert":"production","allow_notice":"yes","deviceType":"ios","push_id":""}`  
   这是冷启动里**最像设备注册/绑定**的接口。resp `data={}`。
4. **`/common/foreLoginConfig`** — 登录前配置，body `{}`，data `{}`。
5. **`/common/longaddr`** — 长连地址，resp `["47.95.21.40:9999"]`。
6. **`/common/foreground`** — 前台配置块（与 launch 同协议族）。

之后是商品首页（`/Product/*`），不再改设备身份。

## 旁路 SDK（设备身份材料，不是 nice 主 API）

| SDK | 接口 | 本地落点 |
|---|---|---|
| 数美 | `fp-it.fengkongcloud.com:80` | `Documents/FP_IP.txt`、`FP_SEQ.txt`（=1）；query `sm_dt` |
| 友盟 | `utoken.umeng.com/api/updateZdata/v4`、`ulogs.umeng.com/unify_logs` | prefs `UMENG*` / `UTDID` |
| 网易云信 | `lbs.netease.im` + `deviceId=8C882254-FB02-4987-A361-732A3F19B9BC` | prefs `NIMConfigTagDeviceID` |
| AppsFlyer | `t.appsflyer.com/api/v4/iosevent`（本次 400） | prefs `AppsFlyerUserId` |
| OpenUDID | launch body | prefs `OpenUDID` |

## 签名形态

```
Content-Type 下 body = nice-sign-v1://<digest32>:<nonce16>/<json>
```

每请求一对 digest/nonce，query 公共指纹 + Cookie `nuid`。算法未做 oracle（下一棒走 ios-protocol-signature）。

## 坑

- `nw_connection_create(endpoint, parameters)` 只能对 **a[0]** 调 `nw_endpoint_get_hostname`。对 a[1] 会 `doesNotRecognizeSelector` → scene-create 19s 看门狗 `0x8BADF00D`。
- 重 hook（`open`/`read`/`write`/`ptrace.replace`）同样拖死启动。日常用 `fullchain_lite.js`。
- 数美 / `log.oneniceapp.com` 走 **HTTP:80**，BoringSSL hook 看不到明文。
- 要看**第一次** mint `did`/`nuid`/`sm_dt` 必须清沙盒再 spawn（会掉登录）。本次未清。
