# static_e_mssdk.md —— MSSDK / SDI / 风控 / 埋点 端点·容器·schema·生成侧（task-7 交付）

> 版本锚点：抖音 iOS `41.0.0` / `CFBundleVersion 410017` / bundle `com.ss.iphone.ugc.Aweme`
> 样本：`ipa/app_bundle/` 5 个二进制（AwemeCore 1,036,201,232B `cryptid=0`、Aweme_stub、boringssl、isecgm、nativeserver）
> 抓包：`artifacts/flows_fresh1.json`(332) / `flows_fresh3.json`(312) / `flows_postreg.json`(95) / `flows_postreg2.json`(73) / `flows_kcboot.json`(79)
> 全部分析纯离线：不连设备、不联网。tc 容器解密用 B 线既有 KDF 常量（`X`=64B @ `__TEXT,__const 0x2A61D9F0`）。
> 证据强度标注：**[A]** 字节级/实测复现；**[B]** 多样本统计一致；**[C]** 单样本或静态推断；**UNVERIFIED** 需实验区分。

---

## 0. TL;DR（10 条）

1. **MSSDK 四端点信封结构已还原**：`f1`=常量 `1077938244 (0x40400844)`(req)/`1076102692 (0x40240624)`(resp)；`f2`=2；**`f3`=命令号**（1=`/mscc/common_setting`、2=`/sdi/get_token`、10=`/dc/rnd`，`/ri/report` 无 f3）；`f4`(req)/`f6`(resp)=命令载荷；`f5`(req)=**unix 时间戳 500µs 单位（ms<<1）**；resp `f5`=echo(req f3)；`ri/report` resp 另有 `f7`=服务端接收时刻(500µs 单位)、`f8`=服务端 unix ms。**[A]**
2. `f4/f6` 载荷是 **16 字节整数倍的近随机块**（get_token 1056/1248B、dc/rnd 恒 2384B、ri/report 5984–6336B、resp 240/224/48/32/288B；entropy 7.78–7.97），跨样本**无同偏移块相等、无任意偏移公共块** → 排除 ECB/固定 IV 的 CBC 复用；无压缩命中、无摘要前缀自校验 → **块加密（随机 IV）或流加密，算法/密钥未定位（最大缺口）**。**[A/B]**
3. **x-ss-stub == 大写 MD5(请求 body)：44/44 mssdk 样本 + 若干 form/text 端点全部成立**（`static_e_envelope.json`）；但 JSON body 端点（bytebench、feed 等）**不成立** → 该组 body 存在另一层 body 保护/改写（UNVERIFIED，实验见 §7 U4）。**[A]**
4. **大量“风控/埋点 body”其实是已解出的 tc 容器**：stats_collect、app_log、device_register(klink)、monitor batch、collect_with_multiple_header、app_notice_status、log_settings 请求体全部 `74 63 05 10 00 00`(`b"tc\x05\x10\x00\x00"`)+nonce32+AES-128-CBC 开头；批量解密 **61/61 `digest_ok`（容器内 SHA-512(plain) 自校验全过）** → 明文 JSON/protobuf 全拿到。**[A]**
5. 压缩层配置化：fresh1/fresh3 = `tc→gzip`；postreg/postreg2/kcboot = `tc→zstd`（`28 b5 2f fd`）；app_notice_status = `tc→urlencoded form`；stats_collect = `tc→gzip→base64 文本→内层容器`（内层 `ac 00 14 00`+32B nonce+16×N，非 tc 算法，未解）。**[A]**
6. `klink /service/2/device_register/` 明文 = 完整体检单：`is_jailbroken:false`、`ipv6_list`(client_anpi/client_tun，含 `198.18.0.1`/`fdfe:dcba:9876::1` 隧道地址)、`boot_time`/`mb_time`、`phone_name` 哈希、`idfa` 全零、`mcc_mnc:310240`、`region:US`+`tz US/Pacific`+`listing_region_code:HK`+`language zh-Hans-US`、`libra_client_experiments_info.layer_login_device_id_check_type:247` 等实验位。**[A]**
7. `verify_pub_key` 表单只有两个字段：`bd-ticket-guard-attest-certs`(7204B base64 DER，CBOR 头 `o2NmbXRvYXBwbGUtYXBwYXR0ZXN0...`=`fmt: apple-appattest`，Apple App Attest 证明证书链) 与 `bd-ticket-guard-attest-key`(44B b64)。**TicketGuard 依赖硬件 App Attest** —— 纯协议复现的硬依赖项（§5.4/§6.3）。**[A]**
8. **MSSDK 生产组件不在本 bundle**：`/sdi/`、`dc/rnd`、`ri/report`、`x-helios`、`x-medusa` 静态串 0 命中，信封常量字节 `44084040`/`24062440` 代码/数据 0 命中；仅存 App 侧集成类 `AWESecurityMSSDKInitTask`(0x2BC74761)、`securityMSSDKInit`(0x2E9587B4)、`AWECnryphoctMSSDKCollectModeManager`(0x2F4A0A60/0x2F4FA71E) 与 metasec 配置键簇(0x2B68A16F)。**[A]**
9. 头值生成侧同样缺失/另处：`x-helios`/`x-medusa` 在 5 个二进制 0 串命中，但流量中 4 个 mssdk 端点全部携带（且 `x-medusa` ≈700B base64）；`x-argus`(4B)、`x-ladon`(6B)、`x-gorgon`(52B) 均随请求下发。**值生成器应在其缺失模块/mmap 之外**（C 级，实验见 U5）。**[A/C]**
10. tc 容器生成侧 A 级锚点：`+[NSData(DataDecorator) bd_dataByDecorated] 0x12D21984`、`-bd_dataByRandom 0x12D21994`、selref 槽 `0x38E495C8/0x38E495D0`、`bd_dataByRandom` 调用点 `0x12D21984`（同一方法体内）、`bd_dataByDecorated` 调用点 11 处（0x6C05F04、0x6E2682C、0x7F0DDE8、0x7F14F54、0x12D2A6C0、0x12D2A78C、0x130EBC08、0x130EBE38、0x148A54C8、0x1493720C、0x1536F1D4），KDF `0x12D22804`、AES-CBC `0x12D26468`。**[A]**

---

## 1. 证据与方法

### 1.1 数据加工链（全部可复现）

| 步骤 | 脚本 | 产物 |
|---|---|---|
| 抓包 jsonl → flows json | 既有 `scripts/parse_flows.py`（H2 HEADERS/DATA+HPACK、h1 chunked） | `artifacts/flows_*.json` |
| 端点/容器盘点 | **`scripts/static_e_flows.py inventory`** | `binary_analysis/static_e_flow_inventory.json`、`static_e_inventory.log` |
| body 抽取（req/resp + 解压 + meta） | **`static_e_flows.py bodies --host … --tag …`** | `binary_analysis/static_e_bodies/<tag>/<NNN>_<file>_<host>_<path>.{req,resp}.bin` + `.inflate.bin` + `meta.json` |
| protobuf 字段树 / schema 聚合 / diff / blob 检验 | **`scripts/static_e_pb.py`**（`parse/schema/diff/blob/hex`） | 控制台 + `--json` |
| 信封相关性（stub/时间/dp） | **`scripts/static_e_env.py`** | `binary_analysis/static_e_envelope.json` |
| 大 blob 假设检验 | **`scripts/static_e_blob.py`**（`scan/blocks/prefixes/sniff`） | 控制台 |
| tc 容器批量解密 + 压缩层剥离 | **`scripts/static_e_tc_batch.py`**（复用 `static_b_tc_offline.open_container`） | `binary_analysis/static_e_plain/<tag>/*.{plain,decoded}`、`index.json` |
| 字符串/hex → 代码 xref（含 selref/CFString 槽两级） | **`scripts/static_e_xref.py --data`** | `binary_analysis/static_e_xrefs_<tag>.json` |
| 端点头/容器矩阵 | 见 §8 `static_e_header_matrix` 生成法 | `binary_analysis/static_e_header_matrix.json`（366 flow 行） |
| 信封字段偏移表 | 同上 | `binary_analysis/static_e_schema_table.json` |

### 1.2 判定口径

- **A 级**：字节级复现（tc 容器 digest_ok、字段偏移逐字节、md5 全样本比对）。
- **B 级**：多 session 统计一致（跨 `fresh1/fresh3/postreg/postreg2/kcboot` 5 个 session、37 分钟）。
- **C 级**：单样本/静态推断，必须标 UNVERIFIED 并给区分实验。
- 抓包时间取 `t_req`（SSL 事件时间），时钟误差 ±1–2s，因此时间单位判定用**跨 session 差值**校验，不用绝对对齐。

---

## 2. ① 端点表（方法 / URL 模板 / query 必填 / body 容器 / 响应容器）

### 2.1 MSSDK（metasec/sdi）四端点 —— 核心

两个 authority 等价（同一 SDK，不同机房域名，行为一致）：
`mssdk.zijieapi.com`、`mssdk3-normal-lq.zijieapi.com`。

| # | 方法 | URL 模板 | query（18 键，顺序固定） | 命令号 f3 | body 容器 | 响应容器 |
|---|---|---|---|---|---|---|
| M1 | POST | `https://{mssdk_host}/sdi/get_token?…` | 见下 | 2 | pb 信封，`f4`=加密载荷 1056B(fresh1)/**1248B(后续 session)** | 原始 `content-encoding: br` 258B/242B → inflate **pb 253B/237B**，`f6`=240B/224B 加密载荷 |
| M2 | POST | `https://{mssdk_host}/dc/rnd?…` | 同上 | 10 | pb 信封，`f4`=2384B（恒） | pb 60B，`f6`=48B |
| M3 | POST | `https://{mssdk_host}/ri/report?…` | 同上但 **`mode=3`** | **无 f3** | pb 信封，`f4`=5984–6336B（32 条样本，14 种长度，均 16×N） | pb 56B：`f6`=32B + `f7`/`f8` 服务端时间 |
| M4 | POST | `https://{mssdk_host}/mscc/common_setting?…` | 同上，`mode=2` | 1 | pb 信封，`f4`=96B | 原始 br 306B → inflate **pb 301B**，`f6`=288B |

query 键（**全部 18 键在两个 host 的 4 个端点都出现**；空值也发）：
`lc_id, platform, device_platform, sdk_ver, sdk_ver_code, app_ver, version_code, aid, sdkid, subaid, iid, did, device_id, bd_did, client_type, region_type, mode, full_update_version_code`

实测值（fresh1，同一设备会话）：

```
lc_id=712198790&platform=iOS&device_platform=ios&sdk_ver=v04.10.05-ml-iOS
&sdk_ver_code=67765505&app_ver=41.0.0&version_code=410017&aid=1128
&sdkid=&subaid=&iid=2803134721164048&did=234668571821418&device_id=234668571821418
&bd_did=&client_type=inhouse&region_type=ml&mode=2(&mode=3 for /ri/report)
&full_update_version_code=410017
```

- `lc_id`=712198790：未知语义（**UNVERIFIED**，见 U11：疑似 loc/lifecycle 配置 id，非本机时间戳；实验=换会话/换设备对比是否恒定）。
- `did` 与 `device_id` 恒相同（= 安装级 device id）；`bd_did` 空。
- `region_type=ml` 恒定（抓包环境 US/Pacific，**非地域推断值**，更可能是 SDK 部署区域枚举）。
- `client_type=inhouse`、`sdk_ver=v04.10.05-ml-iOS`、`sdk_ver_code=67765505`。

**请求头（4 端点完全相同，15 项）**：[A]
`content-length`、`accept: */*`、`cookie: ttreq=1$a8cf648df1ea040d821acbac81024b7b9bd260b2`、`sdk_aid: 3019`、`x-tt-request-tag: t=1;n=1;s=-1`、`content-type: application/octet-stream`、`user-agent: ByteDance-MSSDK`、`x-vc-bdturing-sdk-version: 4.2.2`、`bd-ticket-guard-sec-ts`、`bd-ticket-guard-static-sign`、`x-ss-stub`、`x-ss-dp: 1128`、`x-tt-trace-id`、`accept-encoding: gzip, deflate, br`、`x-argus`、`x-gorgon`、`x-khronos`、`x-ladon`、`x-helios`、`x-medusa`。

关键头值实测（fresh1 M1）：
- `x-argus: DaL6ag==`（b64 8 字符=4B）、`x-ladon: AAAAAA==`（b64 8 字符=4B）、`x-khronos: 1794810381`（10 位秒级，比 `t_req` 小 2–3s）
- `x-gorgon: 840450fa000089cbdd903b6e0f8435cbeba780e491f6efa10a2b`（52 hex 字符，首 8 hex 与 session 相关：`840450fa`/`840400f8`）
- `x-helios: 6tEEDV42V4qFg+ADOLBnx54q1KhfTYw6aolx1D5VwibT/ZnV`（b64 48 字符=36B）
- `x-medusa` 852 字符 b64（解码 **637B**，首字节 `08 a2 fa 6a …`，非 JSON，疑 COSE/protobuf 风格密文包）
- `x-ss-stub`: `3BFCF7C4489C715AB68FE9CD05C3900F` = **MD5(1076B body)** [A]
- `bd-ticket-guard-sec-ts`: `#/6bdsH/C9Cie7TuulYT7jaC4l/4601oG53i/XDI7CUyTN3J7762veV2vLH3u`（61 字符，`#/` 前缀 + 58 字符 b64 风格）
- `bd-ticket-guard-static-sign`: `MEQCIG0DVaeAPjprNQrUwo9MUiCs2IKVB8bsGm00xn0K3MoiAiAvKWfqNtyz3Fu4nKzoddE7uvH8XhoT5Oc8Al+HapxFTQ==`（96 字符，DER ECDSA-256）

### 2.2 相邻风险/埋点/配置端点（body 容器已判）

| 目的 | 方法 | host + path | body 容器（层叠） | 响应容器 | 备注 |
|---|---|---|---|---|---|
| 设备注册(klink) | POST | `klink5-lq.amemv.com`/`klink.amemv.com` `/service/2/device_register/` | **tc→gzip→JSON** 1350/1414/1462B | JSON | magic_tag=`ss_app_log`；首次 `device_token:""` |
| 设备告警检查 | GET | `klink.amemv.com` `/service/2/app_alert_check/` | 空 | JSON 22B `{"message":"success"}` | query=设备信号（见 §5） |
| 埋点主通道 | POST | `log0-misc.amemv.com`/`log0-misc-hl.amemv.com` `/service/2/app_log/` | **tc→gzip→JSON**（fresh）/**tc→zstd→JSON**（postreg 后）1.7KB–66KB | bin（响应 240B–27KB，未解压/未细读） | 39 条样本；`x-tt-dt` 头在此出现 |
| 埋点性能 | POST | `log0-misc-hl.amemv.com` `/service/2/app_log/performance/p2/` | tc→zstd→JSON | bin | 本地时延切片 |
| SDK 统计 | POST | `log.snssdk.com` / `log-lq.snssdk.com` `/service/3/device_sdk/stats_collect/` | **tc→gzip→base64 文本**（854B/2038B） | JSON | base64 解码后再套内层容器（§3.5） |
| 通知状态 | POST | `api3-normal-c-lq.amemv.com` `/service/1/app_notice_status/` | tc→urlencoded form 1286/1334B | JSON | `ac/aid/app_name/channel/device_brand/device_platform/device_type/ext{...}` |
| 日志设置 | POST | `log0-misc.amemv.com` `/service/2/log_settings/` | tc→gzip→JSON 1446B | JSON | AppLog 采集开关 |
| Heimdallr 批量上报 | POST | `mon0-misc.amemv.com` `/monitor/collect/batch/` | tc→gzip→JSON 1398B | JSON | 含 `settings_params`、`klink_egdi` |
| Heimdallr 多头上报 | POST | `mon0-misc-hl.amemv.com` `/monitor/collect/c/collect_with_multiple_header/` | tc→zstd→JSON 40182/40902/40790B | JSON | postreg 后 |
| Heimdallr cloudcontrol | POST | `mon0-misc-hl.amemv.com` `/monitor/collect/c/cloudcontrol/get` | 空 | JSON `{"data":"<base64 密文 504B>"}` | 云控配置加密下发（**未解** U7） |
| 内存趋势 | POST | `mon0-misc-hl.amemv.com` `/monitor/collect/c/memory_usage_trend_log` | tc→? 758/769/795B | JSON | |
| 设备性能分 | POST | `api3-normal-c.amemv.com` `/bytebench/api/sdk/device/score` | JSON 638B | JSON 930B（分数+`cache_duration:86400`） | 设备分是**服务端计算回填** |
| 设备策略元数据 | POST | `api3-normal-c.amemv.com` `/bytebench/api/sdk/device/strategy/meta` | JSON 638B | JSON 2877B（策略键+`param_list`） | `cache_duration:600` |
| 设备策略批量 | POST | `api3-normal-c.amemv.com` `/bytebench/api/sdk/device/strategy/batch/v2` | JSON 856–1011B | JSON 3735B | 策略参数下发 |
| 二次时间戳 | POST | `api3-normal-c(-lq).amemv.com` `/passport/user_info/get_sec_ts/` | 空 | JSON 36B `{"data":null,"message":"success"}` | 未登录时 data=null |
| **App Attest 注册** | POST | `api3-normal-c.amemv.com` `/passport/ticket_guard/verify_pub_key/` | **form-urlencoded 7487/7551B**：`bd-ticket-guard-attest-certs`(7204B b64 DER)+`bd-ticket-guard-attest-key`(44B b64) | JSON 49B `{"data":{"error_code":0},"message":"success"}` | **硬件 App Attest，关键依赖** |
| 配置下发 | POST | `saveu.zijieapi.com`/`saveu5-normal-lq`/`security.snssdk.com` `/api/byte/config/v5/` | JSON（10B 级） | JSON | |
| 直播埋点 | POST | `webcast.amemv.com` `/webcast/trace/report/` | JSON | JSON | `content-type: application/octet-stream; charset=utf-8` |
| 直播策略 | POST | `webcast.amemv.com` `/webcast/strategy/setting/` | 空 | JSON 261944B | 直播侧策略大配置 |

### 2.3 头集合矩阵（关键：MSSDK 与 App 请求的差异）

| 头 | MSSDK 4 端点 | app_log/device_register/stats_collect | api3 JSON 端点 | get_sec_ts/cloudcontrol |
|---|---|---|---|---|
| `x-argus`/`x-gorgon`/`x-ladon`/`x-khronos`/`x-helios`/`x-medusa` | 全部 | 全部 | 全部 | 全部 |
| `x-ss-dp:1128` | ✔ | ✔ | ✔ | ✔ |
| `x-ss-stub` | ✔(=MD5(body)) | ✔(=MD5(body)) | ✔（但 ≠MD5(JSON body)） | 空 body 时无 |
| `sdk_aid:3019` | ✔ | 部分（monitor batch ✔） | ✘ | ✘ |
| `sdk-version`/`passport-sdk-version`/`passport-sdk-settings`/`tt-request-time`/`aid` | ✘ | ✔ | 部分 | ✔ |
| `bd-ticket-guard-client-data`/`-iteration-version`/`-ree-public-key`/`-version` | ✘（MSSDK 只带 `-sec-ts`/`-static-sign`） | ✔（klink/stats/collect_with_multiple_header） | 部分（bytebench/verify_pub_key） | 部分 |
| `x-common-params-v2` | ✘ | ✘ | ✘（仅 app_alert_check） | — |
| `x-tt-dt`（device_token） | ✘ | ✔（app_log/monitor） | 部分 | ✔ |
| `user-agent` | `ByteDance-MSSDK` | `Aweme 41.0.0 rv:410017 (iPhone; iOS 15.8.8; zh-Hans_US) Cronet` | 同 Aweme UA | 同 Aweme UA |
| `content-type` | `application/octet-stream` | `application/octet-stream`（app_log/register）/`application/json` | json/form | json/form |

→ **MSSDK 请求走独立 header 套件（UA+content-type+sdk_aid 三项与 App 流量区分），但共用同一套风控签名头（x-gorgon/x-argus/x-ladon/x-khronos/x-helios/x-medusa + ticket-guard）**。**[B]**

---

## 3. ② protobuf schema 反推（字段号 / 类型 / 语义 / 字节偏移）

### 3.1 MSSDK 信封（请求）—— 三处端点同一 schema

样本：`001_fresh1_..._sdi_get_token.req.bin`（1076B）、`003_..._dc_rnd.req.bin`（2404B）、`004_..._ri_report.req.bin`（6034B）、`026_fresh3_..._mscc_common_setting.req.bin`（115B）；32+ 条样本一致。

| 字段 | wire type | 偏移（M1/M2/M4） | 偏移（M3 ri_report） | 长度 | 语义 | 证据 |
|---|---|---|---|---|---|---|
| **f1** | varint | `0x0–0x5`（6B 含 tag，5B 值） | 同 | 恒定 | 协议/版本常量 `1077938244 = 0x40400844` | 5 session 恒定 [A] |
| **f2** | varint | `0x6–0x7` | 同 | 1B | 常量 2（版本/编码标记，C 级） | 44/44 [A] |
| **f3** | varint | `0x8–0x9` | **不存在** | 1B | **命令号**：1=common_setting, 2=get_token, 10=dc/rnd | [A] |
| **f4** | len-delim | tag@`0xA`，`hlen=3`，payload@`0xD`，end=1069/2397/108 | tag@`0x8`，`hlen=3`，payload@`0xB`，end=6027 | 16×N | **命令载荷（加密）** | entropy 7.81–7.97 [A] |
| **f5** | varint | 尾部 7B（`0x42D`…1076） | `0x178B`…6034 | 7B | **unix 时间戳，单位 500µs**（=unix_ms×2） | 跨 session 差值吻合 [A] |

响应（br 解压后）：

| 字段 | wt | 偏移（M1 253B） | 偏移（M2 60B） | 偏移（M3 56B） | 偏移（M4 301B） | 语义 |
|---|---|---|---|---|---|---|
| **f1** | varint | 0–5 | 0–5 | 0–5 | 0–5 | 常量 `1076102692 = 0x40240624` [A] |
| **f2** | varint | 6–7 | 6–7 | 6–7 | 6–7 | 常量 2 |
| **f5** | varint | 8–9 | 8–9（val=10） | **不存在** | 8–9（val=1） | **echo(req f3)** [A] |
| **f6** | len-delim | tag@0xA, hlen=3, payload@0xD, len=240 | tag@0xA,hlen=2,payload@0xC,len=48 | tag@0x8,hlen=2,payload@0xA,len=32 | tag@0xA,hlen=3,payload@0xD,len=288 | 响应载荷（加密） |
| **f7** | varint | — | — | `0x2A–0x30`（7B：1B tag+6B varint） | — | 服务端处理时刻(500µs 单位)≈req f5+0.5–0.8s [B] |
| **f8** | varint | — | — | `0x31–0x37`（7B：1B tag+6B varint） | — | 服务端 unix ms（如 `1794810390132`）[B] |

**`.proto` 草案（UNVERIFIED 字段名，编号/类型有字节证据）**：

```proto
// 请求：sdi/dc/ri/mscc 共用
message MetaSecReq {              // 观测 4 种 f3
  uint64  ver_const   = 1;        // 0x40400844 常量
  uint32  proto_magic = 2;        // == 2
  uint32  cmd         = 3;        // 1=CommonSetting 2=GetToken 10=DecisionRandom; report 省略
  bytes   payload     = 4;        // 16 字节对齐密文
  uint64  client_us500= 5;        // unix_ms*2
}
message MetaSecResp {
  uint64  ver_const   = 1;        // 0x40240624 常量
  uint32  proto_magic = 2;        // == 2
  uint32  cmd_echo    = 5;        // 回显 req.cmd
  bytes   payload     = 6;        // 16 字节对齐密文
  uint64  srv_recv_us500 = 7;     // 仅 /ri/report
  uint64  srv_ts_ms      = 8;     // 仅 /ri/report
}
```

> 命名 UNVERIFIED：f1/f2 究竟为“版本+魔数”还是“aid 派生常量”，需 hook 生成侧确认（U1）。字段号是真的（wire 解析）；语义是相关性与常量推断。

### 3.2 多套样本 diff（关键差异）

| 端点 | f1 | f2 | f3 | f4 len（各 session） | f5 | resp f6 len |
|---|---|---|---|---|---|---|
| get_token | 恒 `0x40400844` | 2 | 2 | fresh1: 1056；fresh3/postreg/postreg2/kcboot: 1248（6 条样本 2 种） | 7B 时间戳 | 240（postreg 后 224 出现） |
| dc/rnd | 同 | 2 | 10 | **恒 2384**（5 样本一致） | 7B | 48（5 样本一致） |
| ri/report | 同 | 2 | 无 | 5984/6002/6016/6034/6082/6146/6178/6210/6226/6242/6258/6274/6290/6306/6322/6354（20 样本 14 种） | 7B | 32（20 样本一致） |
| common_setting | 同 | 2 | 1 | 96（1 样本） | 7B | 288（br 解压后） |

**f4 长度全 = 16 的整数倍**：1056=66×16、1248=78×16、2384=149×16、96=6×16；resp：240=15×16、224=14×16、48=3×16、32=2×16、288=18×16。结合 entropy 与跨样本块比对 → §3.3。

### 3.3 f4/f6 载荷加密证据（结论：块加密/流加密，算法未定位）

| 检验 | get_token | dc/rnd | ri/report | 结论 |
|---|---|---|---|---|
| 长度对齐 16 | ✔ | ✔ | ✔ | 块密码（AES 类）可能 |
| Shannon entropy | 7.81–7.87 | 7.92–7.93 | 7.96–7.97 | 近随机，非文本/非结构化 |
| 已知明文串（token/did/http/ JSON 片段） | 0 | 0 | 0 | 无明文泄漏 |
| 压缩魔数 gzip/zlib/brotli/zstd/lzma | 0 | 0 | 0 | 非压缩 |
| SHA-1/256/512 前缀自校验 | ✘ | ✘ | ✘ | 非摘要头容器 |
| 单样本 16B 块是否有重复 | 全唯一 | 全唯一 | 全唯一 | 无 ECB 内部重复 |
| 跨样本同偏移块相等 | **0/6** | **0/5** | **0/32** | 无 ECB |
| 跨样本任意偏移公共块 | 0 | 0 | 0 | 无固定 IV CBC 明文块复用 |
| 逐字节恒定位置 | 无 | 无 | 无 | 非掩码/XOR 常量 |

→ 最可能：**AES-CBC 随机 IV / GCM / 自定义流密码 + 密封头**（rand IV 每请求不同）。缺密钥/IV 派生式，**无法纯离线区分**（U1）。

### 3.4 响应语义（可判部分）

- `get_token`：resp `f6`=240B（postreg 后 224B）密文 → **推测为 SDI token + 有效期密封包**（C 级，UNVERIFIED）。证据：同 `cmd=2`、`ri/report` 立即跟随（每 ~1s ×10 条，见 flows）、`ri/report` resp 带服务端时间。
- `dc/rnd`：`Decision/Random` → 设备决策点；resp `f6`=48B 密文（比 token 短，可能是决定+种子）。
- `ri/report`：`Report/Info` → 上报采集数据；resp `f6`=32B 密文 + 服务端时间戳回执（`f7/f8`），用于时钟校准/防重放。
- `common_setting`：`f6`=288B 密文 → 下发采集/上报配置（与 AppLog/Heimdallr 的 settings_params 同类，C 级）。

### 3.5 stats_collect 内层容器（部分解出，内层算法未解）

外层：`tc\x05\x10\x00\x00` + nonce32 + AES-128-CBC(PKCS7；KDF(nonce)) → `digest_ok` ✔。
中层：gzip → **base64 文本**（011 样本 924 字符）。
内层：base64 解码 → 692B：`ac 00 14 00`(4B 魔数) + **与外层相同的 nonce32**(`213f8bd0eef2fd91…`) + 656B(=41×16)。
- 用 tc 同一 KDF 按“nonce+密文”试解 → PKCS7 pad=140 非法 → **不是 tc 算法**（U3）。
- 结构上仍是“4B 头 + 32B nonce + 16 对齐密文”，与 tc 同族但更紧凑（无 32B 摘要头）。**UNVERIFIED：可能是 SDI 的第二种容器（magic `ac 00 14 00`）**。

### 3.6 明文 JSON schema（tc 解密后）—— 字段级

**device_register**（`tc→gzip→JSON`，klink）结构：

```
{ magic_tag:"ss_app_log",
  header:{ listing_region_code:"HK", region:"US", access:"WIFI", os_version:"15.8.8",
           device_model:"iPhone9,4", cdid:"FD53645C-4532-49DE-BF7A-46ACC12DA78B",
           app_name:"aweme", carrier:"Carrier",
           vendor_id:"DA67F3D8-3895-44D1-A2D0-795C4C0D644C", scene:0, sdk_version:265,
           custom:{ earphone_status, cold_boot:1, build_number:"410017", launch_mode:"main",
                    client_ipv4:"209.137.178.243", user_mode:0, app_region:"US",
                    is_ios_fold:0, filter_warn:0, loc_switch:false, app_language:"zh",
                    gd_label:"", libra_client_experiments_info:{ layer_login_device_id_check_type:247,
                    layer_delay_did:180, layer_enable_push_token_register_forward_dy:66, ... },
                    user_period:0, web_ua:"Mozilla/5.0 (iPhone; CPU iPhone OS 15_8_8 ...)",
                    enterprise_user_type:0, push_id:"" } },
  model_display_name:"iPhone9,4", display_name:"抖音",
  phone_name:"867e57bd062c7169995dc03cc0541c19",   // 哈希后的手机名
  device_token:"",                                  // 首次注册空
  disk_total:127968497664, channel:"App Store",
  boot_time:"1794634994.611025",                    // 开机时刻(秒.微秒)
  app_region:"US", hardware_model:"D111AP", auth_status:2,
  user_agent:"Aweme 41.0.0 rv:410017 (iPhone; iOS 15.8.8; zh-Hans_US) Cronet",
  mem_total:3144810496, idfa:"00000000-0000-0000-0000-000000000000",
  mb_time:"1786442166.472656",                      // 主板/首次启动时刻
  os:"iOS", tz_name:"US/Pacific", cpu_num:2, tz_offset:-28800,
  carrier_region:"us", is_upgrade_user:false, mcc_mnc:"310240", aid:"1128",
  package:"com.ss.iphone.ugc.Aweme", is_jailbroken:false,
  language:"zh-Hans-US", locale_language,
  ipv6_list:[ {type:"client_anpi", value:"fe80::1816:cbff:fe82:cf75"},
              {type:"client_tun",  value:"fe80::2d07:6486:795c:479c"},
              {type:"client_tun",  value:"fe80::4334:..."},
              {type:"client_tun",  value:"fe80::ce81:..."},
              {type:"client_tun",  value:"fdfe:dcba:9876::1"},
              {type:"client_tun",  value:"198.18.0.1"} ],
  app_version:"41.0.0", resolution:"1242*2208", timezone:-8 }
```

**app_log**（`tc→gzip|zstd→JSON`）顶层键：`log_data`（6 条 bb_proxy 播放事件，含 `file_Key/req_end_t/sdk_version:"2.1.291.15"/v_stag/group_id/trace_id`）、`header`（同 device_register header 形态，`device_id:"234668571821418"`、`sdk_version:1002180000`）、`launch`（`ab_sdk_version/tea_event_index/datetime/session_id:"7CB4613B...-0"/user_id:0/local_time_ms/is_background`）、`event_v3`（**198 条**；首条 `event:"passport_load_login_token"`，params 含 `extra_headers/token_tlb_tag/csrf_token_status/token_mask/passport_sdk_version:"7.2.20-rc.1"`）、`iv`/`key`（UUID 串 `8E0D8D1E-53CC-40…` / `7F8ACF62-441B-4D4E-9BFF-2AFFC577…`，用途 UNVERIFIED，疑为服务端下发的加密密钥别名，U10）、`uid_enable:1`、`options{log_back{}, event_sampling{version:0,config_ids:[],capability:1}}`、`magic_tag`。

**monitor/collect/batch**（Heimdallr `0.8.105.0-rc.7-Aweme`）：
`{"settings_params":{"1128":{hmd_build_uuid, sdk_version:"34338756_0.8.105.0-rc.7-Aweme", heimdallr_version, aid, iid, is_env_abnormal:"1", klink_egdi:"AAL-uP4HasNszLKT52hatH9KaI5KuhOluYrT_I4T4BzasNRqUVje7Sjv", device_performance_level:"2", mcc_mnc:"310240", cdid, is_upgrade_user, carrier_region, uid_type, is_vcd, os_api:"18", language:"zh", …}}, "list":[…]}`。

**app_notice_status**（tc→form）：`ac=WIFI&aid=1128&app_name=抖音&channel=App Store&device_brand=Apple&device_platform=iPhone&device_type=iPhone 7 Plus&ext={"alert_setting":"disabled", …}`。

---

## 4. ③ 客户端生成函数地址与数据来源（带 xref 锚点）

> 地址均为 AwemeCore 未偏移 VM 地址（`__TEXT` 起始 0x8000，`__text`+0x283caa14）。ObjC 方法只经 `objc_msgSend` 调用，**BL 扫描得 callers=0 是正常的**（§4.5 教训）。

### 4.1 tc 容器生成链（A 级，与 B 线 `docs/static_b_signature_core.md §11`/`docs/dynamic_tc_container.md` 交叉一致）

| 环节 | 地址 | 证据 |
|---|---|---|
| `+[NSData(DataDecorator) bd_dataByDecorated]` | **0x12D21984** | selref 槽 `0x38E495C8` 的代码引用点（`__objc_selrefs`）；11 处调用点见 §4.2 |
| `-bd_dataByRandom`（随机填充/随机模式） | **0x12D21994** | selref 槽 `0x38E495D0`；**唯一代码引用点 0x12D21984**（即在 `bd_dataByDecorated` 方法体内调用）→ 两方法强绑定 |
| 属性开关 `setBd_dataUseRandom:` / `bd_dataUseRandom` | 0x65A13F4 / 0x65A13F8 | objc_methods 表 |
| tc 编码核心 | 0x12D21A4C → 0x12D21B40 | B 线反汇编 |
| nonce 生成 | 0x12D221A4（`srand(time(NULL))` + 32×`rand()`） | B 线按位复现 |
| KDF | **0x12D22804**（`key1/key2 = SHA-512(SHA-512(nonce) ‖ X)[0:32]`，X=64B@`0x2A61D9F0`） | 离线 `--verify` byte-exact |
| 头+nonce 写入 | 0x12D25830 | B 线 |
| AES-128-CBC | 0x12D26468（块函数 0x12D26914） | B 线 |
| SHA-512 init/update/final | 0x12D2463C / 0x12D246F8 / 0x12D24A44 | B 线 |

`bd_dataByDecorated` 的 11 个调用点（按 adrp+ldr selref 扫描）：`0x6C05F04`(func 0x6C05ED8+0x2C)、`0x6E2682C`(0x6E26794+0x98)、`0x7F0DDE8`(0x7F0DDC0+0x28)、`0x7F14F54`(0x7F14F40+0x14)、`0x12D2A6C0` 与 `0x12D2A78C`(func 0x12D2A388+0x338/+0x404)、`0x130EBC08`(0x130EBA70+0x198)、`0x130EBE38`(0x130EBDB0+0x88)、`0x148A54C8`(0x148A4CF0+0x7D8)、`0x1493720C`(0x149371D0+0x3C)、`0x1536F1D4`(0x1536F19C+0x38)。
→ **这 11 个调用点就是请求体的 tc 封装点**（AppLog/klink register/stats/monitor/notice 等上传通道），可作动态 hook 的精确断点集合（U9 实验用）。

### 4.2 AppLog / klink / TTInstall 数据来源锚点（③ 数据来源）

| 数据来源（客户端） | 锚点 | 对应 body 字段 |
|---|---|---|
| 注册总入口 `-[TTInstallIDManager startRegisterDeviceWithAutoActivated:success:failure:scene:]` | **0x12CF355C** | device_register 整套 |
| `-registerDeviceWithSceneStatus:completionHandler:` | **0x7EA0930** | 注册请求构造/重试 |
| `-registerDeviceWithCompletionHandler:callback:` | **0x12CFC79C** | 注册回调 |
| `-activateDeviceWithRetryTimes:scene:trackerModel:completionHandler:` | **0x14181E48** | 激活重试（与 `retryCount` 字段） |
| `-ticketGuardHeadersWithUrl:signItem:useTicketRequest:` | **0x7EA1EF8** | `bd-ticket-guard-*` 头注入点 |
| `TTInstallRegisterTrackerModel`（37 方法） | 属性：`listingRegionCode/deviceCurrentRegion/requestType/egdiResult/stratRegisterTime/sendRequestTime/recvResponseTime/serializeResponseTime/didCallbackTime/retryCount` | header 里 `listing_region_code/duration_*` 指标 |
| `-[TTInstallUtil isJailBroken]` | **0x12CFF63C** | `is_jailbroken` |
| `-[TTInstallUtil resolutionString]` | **0x12D01120** | `resolution` |
| `-[TTInstallUtil carrierTypeWithIPV6]` / `-carrierParameterWithIPV6` | **0x12DE8E88 / 0x12DE8B84** | `ipv6_list`、`carrier_region` |
| `-[TTInstallUtil commonURLParameters]` | **0x141820F8** | query 公共参数拼装 |
| `-[TTInstallUtil buildQueryFromDictionary:]` | 0x1417DB90 | query 序列化 |
| `-[TTInstallUtil onTheFlyParameter]`（obfuscated） | **0x12CFE25C** | 设备指纹即时采集 |
| `-[TTInstallUtil generateMockDeviceInfo]` | 0x7EA3C3C | 模拟器/异常环境对抗证据 |
| `-[IESAppLogger appLogOnEvent:params:eventType:uploadToBusiness:]` | **0x14AF74AC** | app_log `event_v3` 入口 |
| `-[IESGurdAppLogger uploadEvent:data:]` | 0x12C51FD0 | Gurd 侧事件 |
| `-[BDXBridgeReportAppLogMethod callWithParamModel:completionHandler:]` | 0xEFD2F84 | WebView 侧埋点 |

cstring 键簇（值来源的字符串证据）：
- AppLog 簇 `0x2B21E800–0x2B21F000`：`magic_tag`@0x2B21E9B0、`ss_app_log`@0x2B21E9BA、`cold_start_id`、`sdk_event_launch/fatal/latency/cleanup/intercepted`、`max_request_frequency`、`interval_scope`、`backoff_radio`、`/service/2/app_log_monitor/`。
- TTInstall/klink 簇 `0x2B374300–0x2B3747ED`：`device_register`@0x2B37436A、`is_jailbroken`@0x2B3746DC、`vendor_id`@0x2B374722、`x-tt-dt`@0x2B374418、`kTsSignStorageKey`、`kEncryptDidStorageKey`、`kEncryptIidStorageKey`、`kClientDIDStorageKey`、`duration_business_to_sdk_init`/`duration_stich_request`/`duration_register_param_ready`/`duration_dr_request`/`duration_response_serialize`/`duration_did_callback`、`dr_register_result`、`is_auto_activated_int`、`egdi_result_int`、`register_custom`、`klink_egdi`、`TTInstallKeyChainService`、`TTInstallCloudUtil`、`ATTrackingManager`。

### 4.3 头生成/消费锚点（复述 B 线，A-/B 级）

- 头名集中 cstring：`x-argus 0x2B68A624`、`x-gorgon 0x2B68A60A`、`x-ladon 0x2B68A613`、`x-khronos 0x2B68A600`、`x-tython 0x2B68A61B`、`x-ss-tc 0x2B68A5C6`、`x-ss-dp 0x2B68A5CE`、`x-ss-req-ticket 0x2B68A5D6`、`x-vc-bdturing-sdk-version 0x2B68A5E6`。
- **唯一静态消费方 = 35 项头名集合构造器 0x12ECFB34**（唯一 BL caller 0x12EE5480，属 TTNet 头策略注册）→ 说明这些头由 TTNet 策略层统一注入，**值生成器在别处**。
- `X-SS-STUB` cstring `0x2B379B2F`，代码引用 `0x12E54088`（func 0x12E53FC8）、`0x14C882B0`（func 0x14C88154）；邻串 `x-tt-encrypt-info 0x2B379B39`、`x-metasec-bp-body-compress 0x2B379B4B`（→ JSON body 的 stub 不匹配很可能与这两条链路相关，U4）。
- `x-ss-stub` cstring `0x2B6742A4`，代码引用 `0x12ECFC50` + `0x14C882B0`。
- `sdk_aid` 字面量 `0x2A5B1BF7(__const)` / `0x2B1446AD` / `0x33827ED2`，代码引用 func `0x1447DC0C(+0x114)`、`0x14BF3B10(+0x2B4)`、`0x27DA7D64(+0x30)`、`0x27DB0124(+0xC4)`（→ `sdk_aid:3019` 的注入点候选）。
- `x-ss-dp` 代码引用 `0x12DFEDD4(+0x40)`、`0x12ECF914(+0x43C)`。
- `x-tt-request-tag` 14 处引用（0x5D658AC/0x5F7CE88/0x5F7F2CC/0x5F9805C/0x5FF7610/0x606F524/0x60780CC/0x6078218/0x12DFEBD8/0x12E604F0/0x12ECF914/0x12F0F510 …）。

### 4.4 MSSDK 生产组件缺失证据（为何 ③ 中 MSSDK 只能给集成层锚点）

| 检验 | 结果 |
|---|---|
| `mssdk`/`MSSDK` 字面量 | 仅 App 集成层：`AWESecurityMSSDKInitTask`@0x2BC74761、`securityMSSDKInit`@0x2E9587B4、`AWECnryphoctMSSDKCollectModeManager`@0x2F4A0A60/0x2F4FA71E、`kAWEMSSDKCollectModeKey`@0x2C18A37F、metasec 配置键 `x-metasec-process-mssdk-async-mode` 等 @0x2B68A16F、`x-metasec-bypass-mssdk`@0x2B37050F |
| `/sdi/`、`dc/rnd`、`ri/report` | **0 命中**（全文件字节扫描；`get_token` 命中均为 passport 路由） |
| `x-helios`、`x-medusa` | **5 个二进制 0 命中**（B 线运行时 853 模块内存扫也 0） |
| 信封常量 `0x40400844`/`0x40240624` 字节 `44 08 40 40`/`24 06 24 40` | 代码/数据 **0 命中**（`static_e_xrefs_applog.json`） |
| `ipa/app_bundle` 内容 | 仅 5 个二进制，**无 Frameworks 目录** |

→ **结论（B 级）**：本 bundle 是残缺集合（或 MSSDK/metasec 以独立 dylib 形式存在于未 dump 的 Frameworks，或由 extension/其他进程代发）。App 侧只有初始化与采集模式开关。**要还原 MSSDK 生成侧，静态路必须补拿含 metasec 的镜像；否则只能动态 hook（U5/U6 实验）**。

### 4.5 死路与教训（供后续接手者省时）

- `static_c_callers.py`（BL imm26 扫描）对 `0x12D21984/0x12D21994/0x12CF355C/0x7EA0930/0x12CFC79C/0x14181E48` **全部 callers=0** —— ObjC 方法经 `objc_msgSend` 调用，**BL 直调不存在**；找 ObjC 调用方必须走 `__objc_selrefs` 指针槽 → `adrp+ldr` 代码 xref（本任务已补齐到 `static_e_xref.py --data`）。
- `static_e_pb.py parse` 对 stats_collect 854B 报 `wiretype 3/4 at 0` —— 不是 schema 问题，是 **tc 容器**；遇到解析失败先看前 6 字节魔数。
- `static_e_blob.py` 的端点别名必须用**路径前缀**（`/sdi/get_token`），写成 `sdi_get_token` 会静默空结果。
- `--str` 是 `--strings` 的 argparse 缩写，重复传参只有最后一个生效 —— 多串用逗号分隔。

---

## 5. ④ 风控信号清单 + 响应语义

### 5.1 设备/环境信号（值全部来自解密后的 device_register，[A]）

| 信号 | 实测值 | 风控含义（推断，C 级） |
|---|---|---|
| `is_jailbroken` | `false` | 越狱检测（失败→register 可能被降级/拒） |
| `ipv6_list[].type=client_anpi/tun` | `fe80::1816:cbff:fe82:cf75`、`fe80::2d07:6486:795c:479c`、`fdfe:dcba:9876::1`、**`198.18.0.1`** | 检测 VPN/代理/隧道（`198.18.0.0/15` 与 `fdfe:dcba:9876::1` 是常见 fake-IP 隧道网段） |
| `idfa` | 全零 | ATT 未授权（`auth_status:2`=denied） |
| `auth_status` | `2` | 广告追踪授权状态 |
| `boot_time` / `mb_time` | `1794634994.611` / `1786442166.472` | 开机/主板时间，判“刚刷机/刚重启/时间异常” |
| `mcc_mnc` / `carrier_region` | `310240` / `us` | 运营商+国家（与 IP 地域交叉校验） |
| `region` / `app_region` / `listing_region_code` / `tz_name` / `language` | `US` / `US` / **`HK`** / `US/Pacific` / `zh-Hans-US` | 地域一致性：**Apple ID 区域(HK) ≠ 设备区域(US) ≠ 语言(zh)** → 典型跨区/账号异常信号 |
| `device_model`/`hardware_model`/`cpu_num`/`mem_total`/`disk_total`/`resolution` | `iPhone9,4`/`D111AP`/2/3144810496/127968497664/`1242*2208` | 机型指纹（仿冒检测） |
| `phone_name` | md5 哈希串 `867e57bd…` | 设备自定义名（“iPhone”默认名 vs 异常名） |
| `cdid`/`vendor_id`/`custom_idfv`/`vid` | `FD53645C-…` / `DA67F3D8-…` | 安装级/设备级标识（重装可重置） |
| `web_ua` | `Mozilla/5.0 (iPhone; CPU iPhone OS 15_8_8 …)` | WebView UA 一致性 |
| `libra_client_experiments_info.layer_login_device_id_check_type:247` / `layer_delay_did:180` | 实验位 | 服务端实验分流（登录设备 id 校验类型 247、延迟 did 180 秒） |
| `is_vcd`/`is_guest_mode`/`is_upgrade_user`/`user_mode`/`cold_boot`/`launch_mode` | `1`/`0`/`false`/`0`/`1`/`main` | 环境/生命周期状态 |
| `klink_egdi` | `AAL-uP4HasNszLKT52hatH9KaI5KuhOluYrT_I4T4BzasNRqUVje7Sjv`（见 monitor batch；app_log query 也带） | **设备注册凭证（服务端下发，③ 类）**，注册接口返回 |
| `device_performance_level` | `"2"` | 机型性能分级（服务端/客户端分档） |
| `is_env_abnormal` | `"1"` | Heimdallr 环境异常标记（隧道/越狱/异常环境命中，需与 `is_jailbroken:false` 一起看：**说明异常判定另有来源**） |

### 5.2 请求头层的信号（[B]）

- `x-gorgon`：52 hex，含时间/设备/session 派生（首 8 hex 与 session 相关，**算法未定位**）。
- `x-khronos`：秒级时间戳（服务端可判时钟漂移/重放）。
- `x-argus`（4B）/`x-ladon`（6B）：首装短值，疑似“未登录/低信任”状态码，未登录态固定 `DaL6ag==`/`AAAAAA==`（C 级：需登录后对比，U12）。
- `x-helios`（36B）/`x-medusa`（≈700B）：MSSDK 侧设备证据/加密包，服务端风控主力输入。
- `x-ss-stub`：body 完整性（已解，MD5）。
- `x-ss-dp`：`1128`（套餐/包 id，=aid）。
- `bd-ticket-guard-*`：sec-ts/static-sign/client-data/iteration-version/ree-public-key/version → App Attest/TicketGuard 链路（§5.4）。
- `x-tt-dt`：device_token（注册响应下发；首装空不发；app_log/monitor 侧出现）。
- `x-common-params-v2`：仅 app_alert_check 出现（UNVERIFIED，疑与 passport 公共参数版本相关）。
- cookie `ttreq=1$a8cf648df1ea040d821acbac81024b7b9bd260b2`（48 字符）（服务端下发，③ 类；跨 4 端点相同，会话级）。

### 5.3 服务端响应语义（实测）

| 端点 | 响应 | 语义结论 |
|---|---|---|
| `app_alert_check` | `{"message":"success"}` | 判定在服务端，**不下发明确 verdict**（无 risk_score/decision 字段）；客户端行为由后续业务接口决定 |
| `get_sec_ts` | `{"data":null,"message":"success"}` | 未登录无 ts；登录后应为 `data.sec_ts`（U12 实验） |
| `device/score` | `{cache_duration:86400, data:{cpu_score:7.4663, gpu_score:6.4327, memory_score:8.6379, io_score:8.0134, overall_score:7.9718, video_record_scene:6.8878, app_launch_scene:7.5237, …}, status_code:0}` | **服务端计算并缓存 24h** → 设备分是服务端资产，客户端只上报测量值（上报内容未捕获，UNVERIFIED） |
| `device/strategy/meta` | `{cache_duration:600, is_test_device:false, strategy_meta_list:[{key, namespace, config_type, param_list:["device_id","uid","thermal_state",…]}]}` | 策略引擎元数据：哪些策略依赖 device_id/uid 等 → **device_id 参与策略命中** |
| `device/strategy/batch/v2` | JSON 3735B（策略参数） | 设备对应策略参数下发 |
| `verify_pub_key` | `{"data":{"error_code":0},"message":"success"}` | App Attest 公钥注册成功 |
| `cloudcontrol/get` | `{"data":"<~500B base64>"}` | 云控配置加密下发（**未解** U7） |
| `ri/report` | 56B pb：`f6`=32B 密文 + `f7` 服务端接收时刻 + `f8` 服务端 unix ms | 上报回执+时钟同步（可为后续签名提供时间基准） |
| `stats_collect` | JSON | 埋点统计（应用侧接收） |
| MSSDK `get_token` | 253B pb：`f6`=240B 密文 | token 下发（内容未解） |

### 5.4 App Attest / TicketGuard（硬件依赖证据，[A]）

`POST /passport/ticket_guard/verify_pub_key/` 表单仅 2 字段：

```
bd-ticket-guard-attest-certs = o2NmbXRvYXBwbGUtYXBwYXR0ZXN0Z2F0dFNt...   (7204 chars, base64)
    base64 解码 → CBOR: {"fmt":"apple-appattest","attStmt":{...},"x5c":[ DER 链 ]}
    DER 首证书 subject: "Apple App Attestation CA 1", issuer "Apple Inc.", 有效期 2026-11-15→2026-11-18
bd-ticket-guard-attest-key   = 8DPeC2+c6DpdgNmo357HV68RT5LtKUGlppA4s5VYaDk=  (32B key id)
```

→ 该链路是**苹果安全芯片（SE）App Attest**：私钥不可导出、由 Apple 证书链背书。**纯协议离线不能伪造**（除非目标接口不校验该证明，需 oracle 实验）。

---

## 6. ⑤ 纯协议最小必要集合与缺口（①②③ 分类）

> 分类口径：① 客户端纯算；② 可采设备指纹/环境值；③ 服务端下发透传（可协议链补齐）。

### 6.1 字段级分类表

| 字段/构件 | 分类 | 现状 | 缺口 |
|---|---|---|---|
| MSSDK 信封 `f1/f2/f3/f5` | **①** | 常量/命令号/时间戳(ms<<1) 已解 | 无 |
| MSSDK query 18 键 | **①+②** | 键序/取值已解；`lc_id` 语义未知 | `lc_id` 来源（U11） |
| `x-ss-stub`(octet-stream) | **①** | = 大写 MD5(body)，44/44 验证 | JSON body 变体（U4） |
| `x-ss-dp` | **①** | = aid 1128 | 无 |
| `content-type/UA/accept/x-tt-request-tag/x-vc-bdturing-sdk-version` | **①** | 常量已解 | 无 |
| `x-khronos` | **①** | unix 秒（±1–3s） | 精确取时口径（用 f5 回推即可） |
| `x-gorgon` | **①** | 52 hex 存在；**算法未定位** | 生成函数（U5） |
| `x-argus`/`x-ladon` | **①** | 未登录态短常量；算法未定位 | 生成函数（U5） |
| `x-helios`/`x-medusa` | **①(+②输入)** | 值存在、生成器不在 bundle | 组件缺失（U6） |
| `cookie ttreq=1$…` | **③** | 会话 cookie，服务端下发 | 从上游响应取（协议链可取） |
| `bd-ticket-guard-sec-ts/static-sign` | **①/③** | 值与签名存在，算法未定位 | 生成链（U8） |
| `bd-ticket-guard-attest-certs/key` | **硬件（超出①②③）** | Apple App Attest 证书链 | 硬件 oracle / 服务端不强制实验（U8） |
| MSSDK `f4` 请求载荷（96/1056/1248/2384/5984–6336B） | **①** | 16×N 块加密，无密钥 | **最大缺口（U1）** |
| MSSDK `f6` 响应载荷（240/224/48/32/288B） | **①** | 同上；含 token/决策/配置 | **最大缺口（U1）** |
| `ri/report` resp `f7/f8` | **③** | 服务端时间，已被动可读 | 无（协议可读） |
| tc 容器（AppLog/klink/stats/monitor/notice） | **①** | **已完全解**（KDF+X 常量+nonce 生成，digest_ok 61/61） | 无 |
| stats_collect 内层容器（`ac 00 14 00`） | **①** | 未解（非 tc 算法） | U3 |
| device_register 内容字段 | **②+①** | 采集/拼装已定位（§4.1/4.2） | 无（可离线构造） |
| `did/device_id/iid/bd_did` | **②/③** | 安装级标识；did 来自设备注册响应/本地 | 需一次性采集 |
| `device_token`（`x-tt-dt`） | **③** | klink 注册响应下发 | 协议链可取 |
| `klink_egdi` | **③** | 注册响应下发（monitor/app_log 回传） | 协议链可取 |
| `sec_ts` | **③** | `get_sec_ts` 下发 | 登录后协议可取 |
| 设备分/策略 | **③** | 服务端计算下发（缓存 24h/10min） | 可协议取 |

### 6.2 复现 MSSDK 三端点（get_token → dc/rnd → ri/report）的最小必要集合

**必需（全部 ① 项已具备）**
1. 信封构造：`f1=0x40400844`、`f2=2`、`f3∈{1,2,10}`、`f5=unix_ms<<1`（varint 编码）。
2. query 18 键（含 `mode=2/3` 差异）+ 双 host 任选。
3. 请求头 15 项（UA=`ByteDance-MSSDK`、`content-type: application/octet-stream`、`sdk_aid:3019`、`x-ss-dp:1128`、`x-ss-stub=MD5(body)`、`x-tt-request-tag: t=1;n=1;s=-1`、`x-vc-bdturing-sdk-version: 4.2.2`）。
4. cookie `ttreq`（③：客户端首次从上游响应拿，或会话持久化）。
5. `f4` 载荷加密（**缺**）+ `f6` 解密（**缺**）。

**阻塞项（按难度）**
- **B1（硬）**：`f4/f6` 加解密算法+密钥（疑在缺失的 metasec/MSSDK 模块，U1）。
- **B2（硬）**：`x-gorgon`/`x-argus`/`x-ladon`/`x-helios`/`x-medusa` 生成（生成器不在 bundle，U5）。
- **B3（硬件级）**：`bd-ticket-guard-attest-*`（App Attest，U8）；MSSDK 侧只需 `-sec-ts/-static-sign`（B3 弱化版，仍需私钥/证书链）。
- **B4（可补）**：`ttreq` cookie、`klink_egdi`、`device_token`、`sec_ts` —— 协议链可取（③）。

### 6.3 交付形态判定（按 `reverse_principles.md §5` 三级）

| 形态 | 是否成立 | 依据 |
|---|---|---|
| **解析型（纯算）** | ✘ 目前不成立 | `f4/f6` 载荷与风控头生成算法未定位；App Attest 硬件依赖 |
| **绕过型** | 可能成立（需实验） | 若服务端对 `x-*` 头缺失/旧值不校验，或 SDK 端点在低信任下仍放行（首装 `x-argus` 仅 4B 小值本身提示“弱校验阶段”）；需 oracle 实验（U8） |
| **混合型（离线主体+在线取 ③）** | ✔ 可作为下一阶段目标 | 信封/query/tc/body 全解；仅需补 f4/f6 算法（静态补镜像或动态 hook）+ 头生成器 |

**最小必要集合的分层结论**：
- **已可离线复现**：AppLog/device_register/stats_collect/monitor/app_notice_status 的 **tc 容器 + 压缩层 + 明文 schema**（digest_ok 61/61，byte-exact）。
- **可离线复现（协议层）**：所有 ③ 类下发值（ttreq/device_token/klink_egdi/sec_ts/设备分/策略）→ 打上游接口取。
- **不可离线（当前证据）**：MSSDK f4/f6 载荷、`x-gorgon/x-argus/x-ladon/x-helios/x-medusa` 值、App Attest 证明。

---

## 7. 未解清单 + 区分实验（每项给可执行实验）

| ID | 未解 | 现有证据 | 区分实验 |
|---|---|---|---|
| **U1** | MSSDK `f4/f6` 载荷算法/密钥 | 16×N、entropy≈7.9、跨样本无块复用→CBC 随机 IV/流密码 | ① 静态补拿含 `metasec`/`sdi` 串的镜像（Frameworks 目录不在本 dump）；② 动态 hook `bd_dataByDecorated` 11 个调用点 + MSSDK 网络出口（`NSURLSession`/TTNet）抓 `f4` 明文→密文对；③ 若拿到算法，用同一 nonce/IV 明文对拍 |
| **U2** | `get_token` resp `f6`(240B) 语义 | 长度随 session 变化（240→224），ri/report 紧随 | 解 U1 后直接解包；或 hook token 消费方（`x-tt-dt`/sec-ts 生成函数）看输入 |
| **U3** | stats_collect 内层容器 `ac 00 14 00` | 4B 魔数+同一 nonce+16×N；tc KDF 解密失败 | 枚举 KDF 变体（X 偏移/长度、SHA-256 替代、AES-256）；或 hook stats 上报通道 |
| **U4** | JSON body 端点 `x-ss-stub ≠ MD5(body)` | bytebench/feed JSON 全部不匹配；octet-stream/form 全部匹配 | 对比 `x-tt-encrypt-info`/`x-metasec-bp-body-compress` 链路：抓 TTNet 加密后字节算 md5；或对同一 body 改 1 字节看 stub 变化面 |
| **U5** | `x-gorgon/x-argus/x-ladon/x-helios/x-medusa` 生成 | 值存在、字面量 0 命中；`x-medusa` ≈700B | 运行时遍历模块找实现（`/sdi/` 串同样 0 命中 → 模块缺失）；或 hook 头构造处（35 项集合构造器 0x12ECFB34 的调用者） |
| **U6** | MSSDK 组件是否在另一 dylib/extension | app_bundle 仅 5 二进制、无 Frameworks | 检查 IPA 原始 zip 是否含 Frameworks（本任务只有 app_bundle）；或运行时 `dyld` 镜像列表找 sdi/metasec |
| **U7** | cloudcontrol 加密 data | 504B JSON，data=base64 密文 | 解 U1/App 侧同一加密库；或 hook Heimdallr 配置解密 |
| **U8** | App Attest/TicketGuard 算法与校验强度 | 证书链+32B key id；`error_code:0` 成功 | 复用旧 attestation 重放（服务器是否绑定 nonce/时间）；`bd-ticket-guard-iteration-version`/`-version` 变化面 |
| **U9** | `/ri/report` 内容语义与节奏 | 32 条，每 ~1s×10；f4 长度 5984–6354 递增 | 解 U1 后差分（长度增长=追加采样累积）；hook 采集源 |
| **U10** | app_log `iv`/`key` UUID 串用途 | 明文字段，UUID 形态 | 查 AppLog 解密/校验链路（是否服务端下发密钥别名） |
| **U11** | `lc_id=712198790` 语义 | 跨 5 session 恒定 | 换会话/重装是否变化；或静态查 `lc_id` 串 |
| **U12** | 登录态头值变化（`x-argus`/`x-ladon`/`x-common-params-v2`/`sec_ts`） | 首装短值/未登录 data=null | 登录后同端点抓包对比（需新授权，不在本离线任务范围） |

---

## 8. 复现入口（命令）

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\douyin_41_0_0
$PY = ..\..\.venv\Scripts\python.exe

# 1) 端点盘点
& $PY scripts\static_e_flows.py inventory
# 2) 抽 mssdk / 埋点 / 配置 body
& $PY scripts\static_e_flows.py bodies --host mssdk --tag mssdk
& $PY scripts\static_e_flows.py bodies --host "snssdk|amemv|zijieapi" --tag stats
# 3) 信封 protobuf 解析 + schema 聚合
& $PY scripts\static_e_pb.py parse --file binary_analysis\static_e_bodies\mssdk\001_fresh1_mssdk.zijieapi.com__sdi_get_token.req.bin
& $PY scripts\static_e_pb.py schema --dir binary_analysis\static_e_bodies\mssdk --suffix .req.bin --json binary_analysis\static_e_schema.json
# 4) 信封相关性（stub/时间/dp）
& $PY scripts\static_e_env.py
# 5) tc 批量解密（stats/amemv/…）
& $PY scripts\static_e_tc_batch.py --tag stats
& $PY scripts\static_e_tc_batch.py --tag amemv
# 6) 字符串→代码 xref（两级：CFString/selref 槽）
& $PY scripts\static_e_xref.py --tag applog3 --data --strings "bd_dataByDecorated,bd_dataByRandom,magic_tag,ss_app_log,device_register" --max-per-str 3
```

产物索引：
- `binary_analysis/static_e_flow_inventory.json` —— 端点/容器/长度全集
- `binary_analysis/static_e_bodies/{mssdk,stats,amemv,byteconfig}/` —— 366 条 flow 的 req/resp 原始 body + meta.json
- `binary_analysis/static_e_plain/{stats,amemv}/` —— tc 解密后的明文（index.json 含层叠/校验/长度）
- `binary_analysis/static_e_envelope.json` —— 44 条 mssdk 信封字段与头关系验证
- `binary_analysis/static_e_schema_table.json` —— 各端点字段偏移表
- `binary_analysis/static_e_header_matrix.json` —— 366 flow 的头/query/容器矩阵
- `binary_analysis/static_e_xrefs_applog{,2,3}.json` —— 字面量/代码 xref 结果

---

## 9. 边界与未做

- 未连设备、未联网、未做任何线上请求（本任务边界）。
- 响应侧只解到容器/明文层：`get_token`/`dc/rnd`/`ri/report`/`common_setting` 的密文载荷**未解**（U1），此为唯一阻断“纯协议解析型”交付的算法缺口。
- 未读：`/aweme/v2/feed/` 明文 protobuf（538KB）、webcast 策略大配置（262KB）、passport `dtrait` 表单等业务域 —— 与 MSSDK 主目标无关，按需另行分析。
- `docs/static_e_*` 之外未改任何文件；未覆盖 B/C 线既有产物。
