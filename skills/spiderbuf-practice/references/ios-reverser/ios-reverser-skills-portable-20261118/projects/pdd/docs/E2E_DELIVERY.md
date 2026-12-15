# PDD 首页推荐纯协议客户端 —— e2e 交付说明（E2E_DELIVERY）

> 交付物：`projects/pdd/tools/proto_client/run_homepage_e2e.py`（默认 2 个读请求 + 可选埋点）
> 相关：传输层档案 [TRANSPORT_ALIGN.md](./TRANSPORT_ALIGN.md)、探针计划
> [experiments/README.md](../tools/proto_client/experiments/README.md)、实验原始结果
> [RESULTS_20261021_1753.md](../artifacts/transport/experiments/RESULTS_20261021_1753.md)。
>
> 证据分级：[实测·活体] 本机真实请求/响应；[实测字节] 抓包字节日志；[派生] 由实测字节推导；
> [未验证] 明确留白。全部结论绑定 **PDD 8.28.0 build 202610181455**。

---

## 0. 验收记录

| 时间 | 执行者 | 结果 | 证据 |
|---|---|---|---|
| 2026-10-21 17:56:33 | transport-client 自测 | **PASS**：新随机画像（seed 122917415）→ hub 200 success:true；cells 200 `goods_list=20`、首条 `goods_id=994355881560`；总耗时 450.2ms | `artifacts/e2e/runs/20261021_175633/judge.json` |
| **2026-10-21 17:59:42** | **Lead 独立复跑** | **PASS**：hub 200 success:true；cells 200 goods_count=20；first_goods_id=994355881560；total=441ms | 运行目录 `artifacts/e2e/runs/20261021_175942/`；stdout `artifacts/e2e/lead_verify.log`；离线硬验收复算 `judge_recheck.json` = PASS |
| 2026-10-21 18:01:05 | 埋点 smoke 第 1 轮（Lead 批准 1 次运行） | hub/cells **PASS**（count=5，goods=5）；t.gif **HTTP 200**（partial）；te.gif **TLS 层失败**（未拿到 HTTP，未重试） | `artifacts/e2e/runs/20261021_180105/` |
| **2026-10-21 18:15:13** | 埋点 smoke 第 2 轮（Lead 批准：te≤2 / t.gif≤2 / apm≤2，各单条新字节） | **t.gif HTTP 200**（image/gif，partial）；**apm pmm HTTP 200**（application/octet-stream+gzip，纯算封装）；**te.gif TLS 层失败：th.pinduoduo.com 协商 TLS 0x0303（TLS1.2），本客户端仅 TLS1.3** | `artifacts/e2e/telemetry/20261021_181513/`（results.json + request_*.json） |
| **2026-10-21 18:37:28** | **纯-Telemetry 集成验收**（Lead：纯生成器接入后跑 1 次） | hub/cells **PASS**（goods 5）；**te.gif 200**（TLS1.2，纯算体 te_generate）；**t.gif 200**（partial：仅 st/dfp 冻结，37 事件块/sctk 全部可解析）；**apm pmm 200**（纯算体 pmm_proto 重编码）；三次埋点均无 error_code | `artifacts/e2e/runs/20261021_183728/` + `artifacts/e2e/telemetry/20261021_183728/` |
| **2026-10-21 18:50:09** | t.gif 纯算 sctk 最终验收（Lead 批准第 3 次；st ③ 复用） | **t.gif HTTP 200**（TLS1.3+JA3/JA4 match；`content-type: image/gif`、空 body、无 error_code）：纯生成 body（37 事件块）+ **纯算 sctk**（`sctk_generate(st,post,8.28.0,ts,nonce)`，st=hook 实取 69 字符；公式①已 37/38 full_match 对拍） | `artifacts/e2e/telemetry/20261021_185009/`；run `artifacts/e2e/runs/20261021_183728/response_telemetry_t.gif.headers.json` |
| **2026-10-21 19:04:50** | **纯算集成验收**（Lead：st 纯协议获取 + dfp/device_hash 纯算） | st fetch **DNS 失败**（ft 内部域名不可达，无 HTTP status/错误码）→ 按批准显式回退内置 token ③；**dfp 纯算** `GP9MJNBibIU=`（flags=0x08）、**device_hash 纯算**（uuid→CFStringHash64）；hub/cells 200 PASS；**te.gif 200**（TLS1.2 纯算）、**t.gif 200**（TLS1.3 纯算 body+sctk）、**apm 200**（纯算） | `artifacts/e2e/runs/20261021_190450/` + `artifacts/e2e/telemetry/20261021_190450/` |
| **2026-10-21 18:16:49** | 埋点 te.gif 最终尝试（Lead 批准第 3 次；新增 TLS1.2 传输） | **PASS**：Python ssl 显式 TLS1.2（TLSv1.2 / ECDHE-RSA-AES128-GCM-SHA256 / ALPN h2）→ POST 纯算 body（589B）→ **HTTP 200，content-type: image/gif，body 0B，无错误码**；te.gif 链路补齐 | `artifacts/e2e/telemetry/20261021_181649/`（results.json + request/response） |

**task-7 状态**：transport-client 完成（Lead 复跑 PASS 后 complete）。
**本版本收尾变更**：① e2e 请求纳入同字节预算（`--ledger` 默认开启、`--no-ledger` 关闭）；
② 判官改硬验收（hub success:true / cells 200+goods≥1+每条 goods_id/goods_name+success|has_more）；
③ 新增 `--judge-only`（离线重算硬验收）与 `--telemetry-only`（只补发埋点、不重发 hub/cells）。

## 1. 判官定义（硬验收，退出码 0=PASS / 1=FAIL / 2=同字节预算拒绝）

`run_homepage_e2e.py` 一次运行 = 一个**随机新合成设备画像** + 2 个读请求：

| # | 请求 | 硬验收判据（代码 `judge_hub` / `judge_cells`） |
|---|---|---|
| 1 | `GET https://api.pinduoduo.com/api/alexa/homepage/hub` | HTTP 200 且 JSON 对象 `success is True` 且 `result` 为对象 |
| 2 | `GET https://api.pinduoduo.com/api/alexa/cells/hub/v3`（`--count`，默认 20） | HTTP 200 且 `data.goods_list`（或 `data` 列表 / 顶层 `goods_list`）长度 ≥1；**每条**商品（`item.data` 或 item 本体）含非空 `goods_id` 与 `goods_name`；且响应含 `success:true` 或 `has_more:true` |

附加条件：传输层 profile→DNS→TCP→TLS→h2 全成功、JA3/JA4 与真机一致；任意传输层失败立即 FAIL。
**同字节预算**：默认开启（`--no-ledger` 关闭）；每个请求按
`sha256(method+url+有序 headers+body)` 记入 `artifacts/transport/experiments/ledger.json`，
同一 sha256 累计 **≤3 次**（跨运行持久），超限直接拒绝并退出码 2。

判官输出（`judge.json`）：
`passed` + `hub.checks`（http_200/success_true/result_object）+ `cells.checks`
（http_200/goods_count_ge_1/all_goods_have_id_and_name/success_or_has_more）+
`summary`（status/success/goods_count/first_goods_id/first_goods_name/body sha256/duration/api_uid）。

**失败分层**（按顺序，最后到达层即判因起点）：
`TLS（握手/指纹） → DNS → TCP → HTTP/2（帧/HPACK） → HTTP status → body.success/error_code`。

## 2. 字段谱系（①客户端计算 / ②本地或设备状态 / ③服务端下发）

| 字段 | 分类 | 本客户端来源 | 服务端是否消费 | 状态 |
|---|---|---|---|---|
| ClientHello（cipher/扩展顺序/ALPN/keyshare） | ① | 真机 profile（`clienthello_parsed.json`）逐字节重建；仅 random/session_id/key_share 随机 | 指纹面（JA3/JA4 与真机一致被接受） | [实测] |
| h2 SETTINGS/WINDOW_UPDATE/伪头顺序 | ① | `h2_profile.json`（真机帧级档案） | 指纹面 | [实测] |
| `rctk` / `rctk-sign` | ① | `sign_rctk.signed_header_pairs()`（algo-sign 结案，105/105 真机抓包逐字节，含 43 条 gzip POST） | 服务端接受（新签名被 200 接受） | [实测] |
| `install_token` | ② | 合成 UUID（seed 生成；真机为 App Group 安装态） | 未见强制校验（合成值被接受） | [实测·合成] |
| `uuid` / `IDFV` | ② | 合成 UUID（真机来自 AMDevice/IDFV） | hub/cells 请求不携带；E1m bd/query 用设备字段 | [实测·合成] |
| `device_token`（APNs） | ② | 合成 64hex（本 e2e 未发送到任何接口） | **未验证** | [未验证] |
| 机型/系统/屏幕/UA/x-pdd-queries | ②（模板常量） | 真机模板（iPhone9,4 / 15.8.8 / 1242x2208 / 414x736），保持 UA 与字段自洽 | 可能用于风控画像 | [实测] |
| `api_uid`（cookie） | ③ | 服务端下发：任意 api.pinduoduo.com 响应（含 403）都 Set-Cookie 新值；e2e 不依赖旧值也可成功 | 服务端签发 | [实测] |
| `pdd_id`（= `etag` / bd/query `device_id`） | ③ | **未获取**（本 e2e 不发送 etag）；首次签发路径未解 | 未知（本接口不需要） | [未验证] |
| `pdd-config`（响应头） | ③ | 服务端下发，e2e 只记录不消费 | 配置版本 | [实测] |
| `anti-token` | ①（算法未解） | **不注入**（见 §3 单变量证据） | 本接口不需要；其它接口未知 | [实测·单变量] |
| te.gif 上报体 | ① | `risk_te.encrypt_events()`（gzip→AES-128-GCM，55/55 已验证）；默认关闭 | 服务端接收（未线上验证：TLS 未通） | [未验证] |
| t.gif 上报体 | ①+② | 真机模板 form → `gzip_like_apple`；`sctk/tk-ext` 等设备签名材料 **replay**；默认关闭 | HTTP 200（img/gif）但入库存疑 | [partial] |
| `list_id`/`client_time`（query 内） | ①/② | list_id 随机；client_time 毫秒 | 被接受 | [实测] |

## 3. 首页推荐接口不依赖 anti-token（单变量证据）

| 实验 | 请求差异 | 结果 |
|---|---|---|
| 真机抓包基线（171507） | 完整头（含 anti-token+etag+cookie） | hub 200 / cells 200 |
| **E2** 新设备、去 anti-token/etag/cookie、rctk 现算 | 只保留“必要”头 | **hub 200 success:true** |
| **E4** 同 E2 头集，`cells/hub/v3` | 同上 | **200，goods_list 20** |
| E2c 新 seed、完整 body 持久化 | 同 E2 | hub 200 success:true（结构同真机） |
| e2e 运行（自测 + Lead 复跑） | 新随机画像 | hub+cells 均 200、goods 20 → **PASS** |

结论（限定本接口+本次时间窗）：**hub / cells/hub/v3 不要求 anti-token、etag(pdd_id)、cookie**；
`rctk/rctk-sign` 现算 + 合成 install_token 已足够。[实测·单变量]，不能外推到其它接口。

## 4. 传输层对齐（摘要，详见 TRANSPORT_ALIGN.md）

* ClientHello 与真机 OpenSSL 1.1.1zg 自建栈逐字节同构：record 0x16/0x0301、24 cipher 顺序、
  11 扩展顺序、无 GREASE；JA3 `e00c56448194361fd428783c02c4a0a4` / JA4
  `t13d2411h1_df98b6d6dfe4_13d38146474a`（hub/cells/t.gif 实测均 match）。
* h2：SETTINGS `000300000064000200000000000400200000`、连接 WINDOW_UPDATE 10420225、
  伪头 `:method→:scheme→:authority→:path`、无 PRIORITY/PING。
* 实现：`tls13.py`（Python 自实现 TLS1.3，RFC8448+keylog 验证）+ `h2client.py`（手工 h2 帧）；
  生产建议迁移 Go utls（`go/` 骨架）。
* 按 host 选 profile：api record_len=308；meta record_len=309；th-b（t.gif）实测也接受同一
  pddOssl 模板（ClientHello 314B，record_len=309 的 meta 形态）。

## 5. 新画像（new profile）约束

* 每次 `--profile new`：install_token/uuid/IDFV 由随机 seed 生成 UUID 形态；device_token 随机
  64hex；**绝不复用真机身份材料**。
* 机型/系统/屏幕/UA/x-pdd-queries 用同一模板组合（iPhone9,4 / 15.8.8 / 1242x2208 / 414x736），
  改机型须同步改 UA、x-pdd-queries、bd/query body 的 model/os_version/screen。
* `--profile seed --seed N` 可复现同一画像（排障/对照用）。
* 画像只用于请求构造；不写设备/账号状态、不登录。

## 6. 前置埋点（`--telemetry te,t.gif,apm`，默认关闭）

### 6.1 三类埋点与实现

| 埋点 | 主机/路径 | 构造方式 | 定性 | 判据 |
|---|---|---|---|---|
| **te.gif** | `th.pinduoduo.com/te.gif` | 真机样本解密 → 明文事件 **form 串**（819B）→ 替换 install_token/uuid/idfv/pdd_id(空)/model/time/seq/log_id/local_port → 新 iv → `risk_te.encrypt_events()` 现算 `ct||tag`（自检 decrypt==new_plain） | **纯算（密码链）** + 事件 schema replay | 200 + 图片/空 body |
| **t.gif** | `th-b.pinduoduo.com/t.gif` | 真机模板 form（1127 field）→ 身份/时间/page_id 等替换 → `gzip_like_apple` | **partial**（sctk/tk-ext 等 replay） | 200（image/gif 或空 body） |
| **APM pmm** | `apm-a.pinduoduo.com/api/pmm/defined` | 真机 pmm **protobuf（解压后）** → **同长度**替换 `pid`(pdd_id→新 8 hex) / `did`(uuid→新 uuid) / 请求头 `etag` → `gzip_like_apple` → `rctk/rctk-sign`（post=wire gzip bytes 现算）→ `application/octet-stream` + `content-encoding: gzip` | **纯算封装**（protobuf 其余字段 replay） | 200 + 无 error_code |

均默认关闭；只有 `--telemetry te,t.gif,apm`（随 e2e 主流程）或 `--telemetry-only`（复用既有 run 画像）才发送；
每请求单条、不重试，预算按 wire 字节 sha256 由 ledger 限制（≤3）。

### 6.2 实测结果（2026-10-21 18:15:13，3 条各 1 次）

| 埋点 | TLS | HTTP | 响应头/错误 | 结论 |
|---|---|---|---|---|
| **te.gif** | TLS1.3 两次尝试均失败（服务端协商 0x0303=TLS1.2）；**第 3 次改用 Python ssl 显式 TLS1.2 → 成功**（TLSv1.2 / ECDHE-RSA-AES128-GCM-SHA256 / ALPN h2） | **200** | `content-type: image/gif`、`cache-control: no-cache, no-store`、body 0B、无 error_code | **链路补齐**：纯算 body（589B，AES-128-GCM + form 字段替换，自检通过）经 TLS1.2+h2 投递成功；服务端消费未验证；TLS1.2 路径用通用 OpenSSL 指纹，**不与 pddOssl ClientHello 对齐** |
| **t.gif** | TLS1.3 + JA3/JA4 match（ClientHello 314B） | **200** | `content-type: image/gif`、`cache-control: no-cache, no-store`、无 error_code、body 为空 | **partial**：链路通；replay 字段见 6.3 |
| **apm pmm** | TLS1.3 + JA3/JA4 match（合成 SNI profile） | **200** | `content-type: application/octet-stream`、`content-encoding: gzip`、`vary: Accept-Encoding`、`cache-control: no-cache, no-store`、无 error_code | **纯算封装通过**：同长度 protobuf 字段替换 + gzip + rctk 现算被接受（pid→2 处、did→1 处）；入库/消费未验证 |

证据：`artifacts/e2e/telemetry/20261021_181513/`（`results.json`、`profile.json`、`request_telemetry_{te.gif,t.gif,apm}.json`；
te 的 TLS 失败亦记录于 `artifacts/e2e/runs/20261021_180105/response_telemetry_te.gif.headers.json` 第 1 次尝试）。

### 6.3 t.gif 中仍为 replay 的字段（未还原边界）

已替换（合成值）：`install_token`(37 处)、`pdd_id`(→空/37 处)、`model`(37 处)、`uuid`(1)、`idfv`(1)、
`new_install`(→1)、`time`(35)、`seq`(37)、`page_goods_list_last_request_time`(30)、`page_id`(30)、`log_id`(25)。
**仍为真机 replay / 未还原**：`sctk`（多段签名串）、`tk-ext`、`internal_version`、`memory_size`、`disk_size`、
`kern_version`、`local_ipv6`、`install_time_tmp`、`file_time2`、`uin` 及 form 内其余设备态字段。
t.gif 的验签/消费逻辑未还原，**不能算纯协议埋点**。

### 6.4 te.gif：纯算密码链 + TLS1.2 传输（已补齐）

* 密码链：`risk_te` 解密真机样本 → form 字段替换（8 类字段）→ 新 iv AES-128-GCM →
  自检 `decrypt(new_body)==new_plain` 通过（`pure=True`）；`risk_te.py --verify` 55/55。
* 传输：th.pinduoduo.com 在 TLS1.3 握手中返回 **ServerHello legacy_version=0x0303（协商 TLS1.2）**，
  而 `tls13.py` 仅实现 TLS1.3 → 前两次（180105/181513）TLS 层失败。**第 3 次改用
  `telemetry_te_tls12.py`：Python ssl 显式 min=max=TLSv1_2 + ALPN h2，再走现有 h2 客户端**
  → TLS1.2/ECDHE-RSA-AES128-GCM-SHA256/ALPN h2 → **HTTP 200 image/gif（body 0B）**，链路补齐。
* 判定/边界：纯算 = 密码链现算（AES-GCM + form 字段替换 + 新 iv/新画像字段）；事件 schema 来自
  真机样本（结构 replay）；**服务端是否消费/入库未验证**；传输用通用 OpenSSL TLS1.2 指纹，
  未与 pddOssl ClientHello 对齐（该 host 为埋点域，按 Lead 口径先验是否接受，已接受）。
* 证据：`artifacts/e2e/telemetry/20261021_181649/`（results.json、request/response headers）；
  脚本 `tools/proto_client/telemetry_te_tls12.py`。

### 6.5 APM pmm：纯算封装（同长度 protobuf 字段替换）

* 源：`templates_20261021_171507.json` 的 `POST apm-a.pinduoduo.com/api/pmm/defined` `_b64` = **解压后 protobuf**（10723B）。
* 替换：`pid`=`imjn1yym` → 新 8 hex（2 处）、`did`=真机 UUID → 新合成 UUID（1 处）；**同长度**保证
  protobuf 长度前缀不变（替换后长度断言相等 10723B）；请求头 `etag` 同步替换。
* 重算：`gzip_like_apple(proto)` → `rctk/rctk-sign`（post = wire gzip bytes）→ 头
  `content-type: application/octet-stream` / `content-encoding: gzip` / `t-len` / `content-length` 按新 body。
* 结果：HTTP 200（application/octet-stream+gzip，无 error_code）。**纯算封装 = 是**；
  protobuf 其余字段（internalNo/时间戳/事件内容）仍 replay；服务端是否入库未验证。

### 6.6 系统栈 / te GIF host 的 TLS 档案差异（新增说明）

| host | 真机 App 使用的栈（抓包） | 实测对本客户端 pddOssl 档案的反应 | 结论 |
|---|---|---|---|
| `api.pinduoduo.com` / `meta.pinduoduo.com` | pddOssl 自建 OpenSSL | TLS1.3 接受，JA3/JA4 match，hub/cells/bd-query 200 | 档案匹配 |
| `th-b.pinduoduo.com`（t.gif） | libboringssl（CFNetwork/NSURLSession） | TLS1.3 接受（JA3/JA4 match），HTTP 200 | pddOssl 档案可通用 |
| `apm-a.pinduoduo.com`（pmm） | libboringssl | 用**合成 SNI profile**（模板替换 SNI）握手 TLS1.3 成功，HTTP 200 | 档案可通用（合成 profile 有效） |
| **`th.pinduoduo.com`（te.gif）** | libboringssl | **ServerHello legacy_version=0x0303（TLS1.2）**；pddOssl TLS1.3-only 失败；**Python ssl 显式 TLS1.2 成功（200 image/gif）** | **该 host 只/优先 TLS1.2**：与 App 系统栈（CFNetwork 支持 TLS1.2）行为一致；te.gif 用 TLS1.2 传输补齐。若要指纹也对齐需另建系统栈 TLS1.2 ClientHello 档案 |

结论：**“同一 App 的埋点 host 也有不同 TLS 终止配置”**——不能假设所有 pinduoduo.com 域名都接受
TLS1.3 + pddOssl ClientHello；te.gif 的三次失败并非 ClientHello 指纹差异，而是 **TLS 版本/终止配置差异**，
改用 TLS1.2 后即 200。

### 6.7 前置埋点验收表（纯算化前版本，历史留档）

| 埋点 | 纯算程度 | 传输/HTTP 结果 | 失败原因 / 边界 | 证据 |
|---|---|---|---|---|
| **te.gif** | **纯算**（AES-128-GCM：真机样本解密→form 字段替换→新 iv 现算，自检通过；事件 schema replay） | **200**（TLS1.2 + ALPN h2；`content-type: image/gif`，body 0B，无错误码） | 传输需 TLS1.2（pddOssl TLS1.3-only 不行）；服务端消费/入库未验证；TLS 用通用 OpenSSL 指纹未对齐 pddOssl | `artifacts/e2e/telemetry/20261021_181649/results.json`；脚本 `telemetry_te_tls12.py` |
| **t.gif** | **partial**（真机模板 form→gzip；身份/时间字段替换；`sctk/tk-ext` 等 replay） | **200**（TLS1.3 + JA3/JA4 match；`content-type: image/gif`，body 空，无错误码） | 验签/签名材料未还原；只证明 HTTP 链路通，不证明消费 | `artifacts/e2e/telemetry/20261021_181513/results.json` |
| **APM pmm** | **纯算封装**（真机 protobuf 同长度替换 pid/did/etag→gzip→rctk 现算；其余字段 replay） | **200**（TLS1.3；`application/octet-stream` + `content-encoding: gzip`，无错误码） | protobuf 事件内容/internalNo 等仍 replay；入库/消费未验证 | `artifacts/e2e/telemetry/20261021_181513/results.json` |

**汇总**：te.gif ✅ 补齐（TLS1.2 传输 + 纯算 body 200）；t.gif ✅ 链路通（partial）；apm pmm ✅ 纯算封装 200。
三者均**不代表服务端消费/入库**（本任务只验证链路与构造）。

### 6.8 纯生成器 + 纯协议 st + 纯算 dfp 接入与验收（2026-10-21 18:37–19:04）

> 本节为**最新**状态（§6.7 是纯算化前历史版本，保留用于对比）。

**接入改动（transport-client）**

| 组件 | 接入方式 | 纯算程度 |
|---|---|---|
| `telemetry_pure.py`（algo-telemetry 交付） | `telemetry.py` 三类 builder 全部改用它：`te_generate`（te.gif 29 字段 form 现生成）、`tgif_generate` + `sctk_generate`（t.gif 事件块 + sctk 公式①现算）、`pmm_generate_new` + `pmm_wrap`（APM pmm） | te/pmm/t.gif **纯算体**（`te_generate(..., st=)`/`tgif_generate(..., st=)` 显式 token；模板仅提供结构，不读值） |
| `pmm_proto.py` | APM protobuf 自实现 wire 编解码（`pmm_generate_new` 内部使用；`pmm_proto.py verify` 11/11、`telemetry_pure --all` pmm 58/58） | ① |
| `sign_rctk.py`（已结案） | 三类埋点/主链请求的 `rctk/rctk-sign`（post=wire bytes：APM 为 gzip 后 protobuf） | ①（105/105） |
| `risk_antitoken.py` | `headers.py` 新增 `make_anti_token()` 纯算 anti-token（`1ac`+base64(48B) AES-CBC）；离线自检 67 字符、`decrypt ok / reencrypt_equal`；**e2e hub/cells 仍按单变量证据不带 anti-token**（保留基线） | ①（35/35+57/57） |
| `key_src.py` | 已验证 `--selftest ALL PASS`（RSA-1024 key_src 11/11）；其消费者是 `risk_meta_cipher`/meta 加密（不在首页 e2e 路径） | ① |

**验收运行（`--profile new --count 5 --telemetry te,t.gif,apm`，新画像/新字节/各 1 次，不重试）**

| 请求 | 结果 | 纯算程度 / 证据 |
|---|---|---|
| hub | 200，`success:true` | 硬验收通过；`request/response` 见 run dir |
| cells/hub/v3 | 200，`goods_count=5`，首条 `goods_id=994355881560` | 硬验收通过 |
| **te.gif** | **200**（TLS1.2 / ECDHE-RSA-AES128-GCM-SHA256 / ALPN h2；content-type image/gif、body 0B、无 error_code） | **纯算体**：`te_generate(无模板值, st=)` 29 字段现生成 + `sctk_generate` 现算 + 新 iv AES-128-GCM（自检 decrypt==form / form_rebuild / sctk_parse 全通过）；无 replay 字段 |
| **t.gif** | **200**（TLS1.3+JA3/JA4 match；image/gif、空 body、无 error_code） | **纯算 body+sctk**：`tgif_generate(模板仅结构, st=)` 37 事件块现生成、37/37 sctk 现算（公式① 37/38 full_match、125/125 逐字符）；`dfp=GP9MJNBibIU=` 纯算（flags=0x08）；无 replay 字段 |
| **apm pmm** | **200**（application/octet-stream+gzip，无 error_code） | **纯算体**：`pmm_generate_new`（样本仅 schema 结构、leaf 全重算，raw 3673B）→ gzip 1226B → `rctk/rctk-sign` 现算 |

**过程说明（透明记录）**：首次执行（run ts `183707`）在 te.gif **HTTP 200 已返回后**因本地 results JSON 序列化 bug（bytes 未转 b64）中断 → 该次 hub/cells 已落盘（离线 `judge-only` = PASS），te 响应头保留在
`artifacts/e2e/telemetry/20261021_183707/` 但不计为验收证据；修复序列化后**重跑 1 次**得到上表验收结果。
请求计数：本阶段 hub×2 / cells×2 / te×2（两次均 200）/ t.gif×1 / apm×1；修复后无重试，ledger 逐条记录（同字节 ≤3）。

**t.gif 纯算 sctk 复验（2026-10-21 18:50:09，Lead 批准 t.gif 第 3 次、单条新字节）**
- 构造：st 取 hook trace `risk_trace_20261021_184109` 的 69 字符（当时写入常量，**已被 19:04:50 的纯协议获取取代，常量已删除**）；
  `tgif_generate` 逐事件块现生成（37 事件），每块 `sctk = sctk_generate(st, post, "8.28.0", ts, nonce)`（ts/nonce 现算），
  `apple_gzip` 后 TLS1.3+h2 发送；离线自检：`sctk_parse` 37/37、首块 `sig == sctk_signature(st,post,ts,nonce)` 一致、`tail == st[:45]`。
- 结果：**HTTP 200**，`:status 200 / content-type image/gif / cache-control no-cache,no-store`、body 0B、无 error_code（107.9ms）。
- 证据：`artifacts/e2e/telemetry/20261021_185009/`（results.json、request_telemetry_t.gif.json）+
  `artifacts/e2e/runs/20261021_183728/response_telemetry_t.gif.headers.json`。
- 边界：st 为 ③ 服务端 token；后续版本改为 `analyse_token_fetch.py` 纯协议获取（失败回退内置 ③ 兜底），见下节。
  `$k=v 注解` / `#e1#e2 扩展段` 选择规则仍未还原（当前生成 plain sctk）；服务端消费未验证。

**纯协议 st + 纯算 dfp 集成验收（2026-10-21 19:04:50，Lead 严格预算：各 1 次、新字节、不重试）**

- **st 获取（1 次）**：`analyse_token_fetch.fetch_st()` → `POST http://risk-data-clean-api.risk.ft.srv.pdd.net/api/rctk/token/public`
  （JSON body `{"uid":"","pddId":"9380c9c1","deviceId":"9616361B-…","appVersion":"8.28.0"}`，纯协议头栈含
  `rctk/rctk-sign`、`anti-token`（device_hash=CFStringHash64(uuid) 纯算）、`etag`、`x-pdd-queries`、`channelType:1`）。
  结果：**DNS 失败**（`socket.gaierror [Errno 11001]`，failed_layer=dns，http_status=None、无错误码）→
  按批准**显式回退** `analyse_token.BUILTIN_TOKEN`（69 字符，③ 兜底，`is_builtin=true`），不伪装 live。
  证据：`artifacts/e2e/runs/20261021_190450/analyse_token_fetch.json`（request body sha256、device_hash、anti_token 前缀、st_source）。
- **纯算 dfp**：`tm_signinfo.dfp_from_profile(clean_profile())` → flags=`0x08` → **`GP9MJNBibIU=`**（12 字符；unicorn 16/16 + 真机 39/39 对拍由 algo-risk 交付）。
- **device_hash**：`device_hash.device_hash(uuid)` = `CFStringHash64(uuid)` 小端 8B（selftest PASS）；
  已用于 anti-token 生成（`headers.make_anti_token(etag, uuid=...)`）与 fetch 请求头。
- **三类埋点（各 1 次）**：te.gif **200**（TLS1.2）、t.gif **200**（TLS1.3+JA3/JA4 match）、apm **200**；均无 error_code；
  body 由 `telemetry_pure` 全纯算生成（`te_generate(st=)` / `tgif_generate(st=)` / `pmm_generate_new`），
  `replay_fields=[]`；纯审计 `verify_telemetry_pure.py` 观测值命中 `te=[] tgif=[] pmm=[]` PASS。
- 主链：hub 200 `success:true`；cells 200 `goods_count=5`、首条 `994355881560`（硬验收 PASS）。
- 身份一致性：uuid/device_hash/dfp 三项三类 body 完全一致；**本次运行 fetch 请求 pdd_id=`9380c9c1` 与三个 builder
  各自生成的合成 pdd_id 不同**（各 builder 独立 `new_identity_profile()`；已修复为 fetch 后把同一 pdd_id 注入画像，
  离线验证三 body + fetch 身份四元组唯一；不影响本次 200 验收与纯算性）。
- 过程说明：首次执行（run ts `190438`）在 hub/cells 发出后因主流程 telemetry 未接线 st 而中止（**未发 fetch/te/t/apm**）；
  离线 `judge-only` 可 PASS；修复后重跑 1 次得到上表结果。请求计数：本阶段 fetch×1 / hub×2 / cells×2 / te×1 / t.gif×1 / apm×1，
  无同字节重试，ledger 逐条记录。
- 证据：`artifacts/e2e/runs/20261021_190450/`、`artifacts/e2e/telemetry/20261021_190450/`（sha256 见 §7.3）。

**证据（sha256 见 §7.3）**
- 运行目录：`artifacts/e2e/runs/20261021_183728/`（judge.json/meta.json/request_*/response_*.body.bin/transport_logs）
- 埋点目录：`artifacts/e2e/telemetry/20261021_183728/`（profile.json、request_telemetry_{te.gif,t.gif,apm}.json、results.json）
- 纯生成器：`tools/proto_client/{telemetry.py,telemetry_pure.py,pmm_proto.py,sign_rctk.py,key_src.py,risk_antitoken.py}`

## 7. 复现命令、输出样例与证据文件清单（含 sha256）

### 7.1 最小可复现命令

```powershell
$root='E:\PythonCodeObject1\ios_reverser_opus'
$env:PYTHONIOENCODING='utf-8'

# A) 一次 e2e（新随机画像；hub + cells；硬验收 + ledger；默认无埋点）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\run_homepage_e2e.py"

# B) 固定 seed 画像（可复现）+ 可选先 E1m 取 api_uid
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\run_homepage_e2e.py" `
    --profile seed --seed 20261021 --prefetch-api-uid

# C) 只构造不发送（离线）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\run_homepage_e2e.py" --dry-run

# D) 对已有 run 目录重算硬验收（不联网；写 judge_recheck.json）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\run_homepage_e2e.py" `
    --judge-only "$root\projects\pdd\artifacts\e2e\runs\20261021_175942"

# E) 埋点 smoke（默认关闭；本次 Lead 批准 1 次运行）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\run_homepage_e2e.py" `
    --profile new --count 5 --telemetry te,t.gif

# F) 只对已有 run 补发埋点（不重发 hub/cells）：先 preview，再 --execute
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\run_homepage_e2e.py" `
    --telemetry-only "$root\projects\pdd\artifacts\e2e\runs\20261021_180105" --telemetry te,t.gif,apm
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\run_homepage_e2e.py" `
    --telemetry-only "$root\projects\pdd\artifacts\e2e\runs\20261021_180105" --telemetry te,t.gif,apm `
    --force-telemetry --execute        # --force-telemetry: 忽略已有响应做一次新尝试（新字节）

# G) te.gif 的 TLS1.2 投递（仅该 host；单次不重试）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\telemetry_te_tls12.py" --dry-run
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\telemetry_te_tls12.py"

# H) 关闭同字节预算（默认开启；仅调试用）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\run_homepage_e2e.py" --no-ledger
```

退出码：0=PASS；1=FAIL（打印失败层/error_code）；2=同字节预算拒绝或缺少证据文件。

### 7.2 输出样例（自测 17:56:33）

```json
{
 "hub_status": 200, "hub_success": true, "hub_ok": true,
 "cells_status": 200, "cells_ok": true,
 "goods_count": 20, "goods_invalid_count": 0,
 "first_goods_id": 994355881560,
 "first_goods_name": "工厂直销180斤胖mm莫代尔女士内裤三角裤透气妈妈亲肤抗菌",
 "body_sha256_hub": "7843482257177c409d2f9da1c05dd9a94060b54dffbc830a2fc7a61b2042f313",
 "body_sha256_cells": "e7eced22cdcf6d66bd8150fdc765dcdf85acefec0f051867c2eda653e6ac0edc",
 "ja3_match": true, "ja4_match": true,
 "total_duration_ms": 450.2,
 "api_uid": "CiE4U2rYjWKGlQBewmdmAg=="
}
判官: PASS | 运行目录: ...\artifacts\e2e\runs\20261021_175633 | ledger=True
```

Lead 复跑（17:59:42）输出样例：`hub_success=true / goods_count=20 / first_goods_id=994355881560 /
total_duration_ms=441.0`，`artifacts/e2e/lead_verify.log`。埋点 smoke（18:01:05）t.gif
`status=200`，te.gif `failed_layer=tls`。

### 7.3 证据文件清单（sha256 为当前文件内容）

| 文件 | sha256 |
|---|---|
| `projects/pdd/tools/proto_client/h2client.py` | `2c1925dc603ed11c8bde667f94463f2d209c08e1bef0a647866beae6a92166a3` |
| `projects/pdd/tools/proto_client/headers.py`（anti-token + device_hash(uuid) 纯算） | `9bedcfe3f03bf479bc6f348287f69be260c82de1b9a452ee4df8214fc3dde47e` |
| `projects/pdd/tools/proto_client/transport.py` | `d63b70839859934661bff9c54e199a3903ed426c6ae1c41c254038a3ff0f4354` |
| `projects/pdd/docs/E2E_DELIVERY.md` | —（本文件不登记自身 hash；其余文件可用 Get-FileHash 复核） |
| `projects/pdd/docs/TRANSPORT_ALIGN.md` | `6c4ed29e41a44d9c2831ecfc4b27591ba04fc3a856a6a8925a28e2eaed98fc53` |
| `artifacts/e2e/runs/20261021_175633/judge.json` | `266febd73be380645fe888afc2992a198e6fa043cffebd7898c5d0f7d67b9c3f` |
| `artifacts/e2e/runs/20261021_175633/meta.json` | `ed02a5d991feb7bdf5dd0f266e3cc4c06b1b6f33b68f1b613a6890afc1350c63` |
| `artifacts/e2e/runs/20261021_175633/request_hub.json` | `0afe3cdfca5bf05dfc2e9d130952a496f77ba8474fdb9df701f8f9bde927f864` |
| `artifacts/e2e/runs/20261021_175633/request_cells.json` | `b7e46d57ea5ed089fb8e5a02d24a3d62f03cb2a5af4235acc02a5a839349690a` |
| `artifacts/e2e/runs/20261021_175633/response_hub.body.bin` | `44ffa356a748f368e5e59e3ddc9361da0598e3afcee1c70390e0cbaab353fdd5` |
| `artifacts/e2e/runs/20261021_175633/response_cells.body.bin` | `65794740d2d94eecf42d538e4ac5c2f3f1b570ae8f1aed7746ca4a7be350d02f` |
| `artifacts/e2e/runs/20261021_175633/transport_logs/proto_client_api.pinduoduo.com_20261021_175633.json` | `35d5abcbdbe22ccb1cee199b8f010ff4ea9cd4c94741349bb9715713fbeb5d40` |
| `artifacts/e2e/runs/20261021_175942/judge.json` | `bf3415eaeb137c9be3be6ded5fcbaab97cb253fef2098229c6f7decbde76bf3a` |
| `artifacts/e2e/runs/20261021_175942/judge_recheck.json` | `eeb6dbcdb74b2b35b82216a266d951417dc93b9ec5b8358181214597066de6d5` |
| `artifacts/e2e/lead_verify.log` | `1f742dd7876f899e9bfc9dc7290c50af9f9581475479f27819ed3d70696aa31f` |
| `artifacts/e2e/runs/20261021_180105/judge.json` | `c4dd5da80c60c169e163379b6901028ecc3acc40f97b363d1b58a2332e48218b` |
| `artifacts/e2e/runs/20261021_180105/response_telemetry_te.gif.headers.json` | `3ae15fe73bb8eb88df95d055cbaf8dd0403a9212c1a2701e42d94514b5daf6bc` |
| `artifacts/e2e/runs/20261021_180105/response_telemetry_t.gif.headers.json` | `ab3b142b8d0b1f1f579c0c43c833189aa98ea33b90c10d6e0dc5301ddf6eec48` |
| `artifacts/e2e/runs/20261021_180105/telemetry_only_20261021_180140.json` | `0f880cc4cc384bfab2aacdd477ed576e8e64363b4979d3e60b0e740988794fe6` |
| `artifacts/e2e/runs/20261021_180105/request_telemetry_t.gif.json` | `d8768b7b167e436ed13f9e1a2a7308c0ac5f06b29b960b9ca119e79f8846b109` |
| `artifacts/transport/experiments/ledger.json` | `2435cdc71ac482628e684df4c56713c53904cbff5612350c1165c4c5097b5782`（随运行增长） |
| `artifacts/e2e/telemetry/20261021_185009/results.json` | `3f0c384c8b9ef75c56d227aa27b272dbec31f008425a372c9bb0662b34f622d2` |
| `artifacts/e2e/telemetry/20261021_185009/request_telemetry_t.gif.json` | `3cdaea8ccd7fc8401893e2fe643605a3c11629a32830e5ee5d61359e7f5544a3` |
| `artifacts/e2e/runs/20261021_183728/response_telemetry_t.gif.headers.json` | `7ce8c0d40b727ad457e0c07528f74c3c3d2fbb185b1a9d93309b72b72cecdc0c` |
| `projects/pdd/tools/proto_client/telemetry.py`（全纯算 + 纯协议 st 透传版） | `a73970b88b312d911ee5e0b21b7e34be2d954ab20b4cac7be383f0e3ed662853` |
| `projects/pdd/tools/proto_client/telemetry_te_tls12.py`（send_via_tls12） | `dc2b96989417752578d96b3fc98bfb99e5d6135a41f4cf97ca290d25f9c59844` |
| `projects/pdd/tools/proto_client/pmm_proto.py` | `c3c1deaf0ae10dec079437db7290313a2c693f1748e34a1ba93451f5bc216296` |
| `projects/pdd/tools/proto_client/telemetry_pure.py` | `a0c2fe38297d9bdd6fabe4a0f299b1a87d0e78f1ea46e28d21629d8dee35f4ac` |
| `projects/pdd/tools/proto_client/key_src.py` | `57a13c4c1289b3eaaf130f30ff5d72e1bf302dbf69e46c33b5142ee2716eec8d` |
| `projects/pdd/tools/proto_client/risk_antitoken.py` | `ef91a07f77b31dc6b3bc90fca31400c3dd9dadb404b60c2788c51da38f9abc4e` |
| `projects/pdd/tools/proto_client/sign_rctk.py` | `a2290532125355d9e8ce7fac519d2499dfb453934135c66789af6f3193a4ae61` |
| `artifacts/e2e/runs/20261021_183728/judge.json` | `b6ca4543c3183e6d29dedf0e29fd33d7ba16bc767a8c0edadbba8663567d4930` |
| `artifacts/e2e/runs/20261021_183728/meta.json` | `e76fd180494543263af99482d59d3bbe080a09a5d69938835d123ca9a66ab1fe` |
| `artifacts/e2e/runs/20261021_183728/request_hub.json` | `30840ccc3523bde9e957d9739ba38fb7ad889367537aa133104383ed6a55a143` |
| `artifacts/e2e/runs/20261021_183728/request_cells.json` | `589478e18682402a1a0d817228765e477f41f87b88e8ac5536d9acd3dda656dd` |
| `artifacts/e2e/runs/20261021_183728/response_hub.body.bin` | `7d43a6783d4cffaa2fd7db51d2b690013aa41501d387c8ff49005cd5fcb9f554` |
| `artifacts/e2e/runs/20261021_183728/response_cells.body.bin` | `573e864c524268039abdf2156b1097eb9576c4b0d16756af26b3c72e4e0ca517` |
| `artifacts/e2e/telemetry/20261021_183728/profile.json` | `1695cb2a9e0dbdeb654fd4eb83859bb2dd8941ed9dee7da792875b624f0f1fec` |
| `artifacts/e2e/telemetry/20261021_183728/request_telemetry_te.gif.json` | `76907c01f36ff22e7fe576b96a3b958fd13f87b0bc55af1c727e1fca0e4aa9e6` |
| `artifacts/e2e/telemetry/20261021_183728/request_telemetry_t.gif.json` | `aed99865f9a9c6ca986c99ba0bb9e85e41e10618b2da9bcde94b9863e2014c68` |
| `artifacts/e2e/telemetry/20261021_183728/request_telemetry_apm.json` | `b83f49afd6072bdb2efa8e9a537392925740ddee2439a80eb6cf7bafb233d0ad` |
| `artifacts/e2e/telemetry/20261021_183728/response_telemetry_te.gif.headers.json` | `5a69f1640230aec813f0be522f0a57db60457d106f486519687f1d444f396acc` |
| `artifacts/e2e/telemetry/20261021_183728/results.json` | `6373d523d3c95988853b4129c6a65b3f33fafeecc34bd175144d00702e625059` |
| `projects/pdd/tools/proto_client/run_homepage_e2e.py`（st fetch + 纯算埋点接线） | `e67889cddbfaa46e1be0c9fd8563be7c8f184afa5d7d92d7332f3aff0b2d058e` |
| `projects/pdd/tools/proto_client/tls13.py`（更新后） | `0224def5e12ab9316025b5cdee3b701d6238504ddb7fe60045ae211ee099a385` |
| `artifacts/e2e/telemetry/20261021_181513/results.json` | `98cb76723c3c3f05139fd2a76243eb0ea6792a6400e045cf2486d5fcc02fc1bf` |
| `artifacts/e2e/telemetry/20261021_181513/profile.json` | `ab47713bdb839036a7226b6f0f3086c10fe676fd3da7632c4ceeac2505b0e898` |
| `artifacts/e2e/telemetry/20261021_181513/request_telemetry_te.gif.json` | `a0644173f4840b81ff224be7310d6e22453694344c9b6f445444678cdb2a5669` |
| `artifacts/e2e/telemetry/20261021_181513/request_telemetry_t.gif.json` | `61f08150478cb052d20d249459e3ef8d8f66d4ad4e7090b0c0e0cf0473923bcc` |
| `artifacts/e2e/telemetry/20261021_181513/request_telemetry_apm.json` | `335a6f415a7633d5cd3d8de448a8a856a55d6ce6d0ab00fcef99e2e87fd802a2` |
| `artifacts/e2e/telemetry/20261021_181649/results.json` | `71d03369b213b8cad85f0c6b745d24125261187dd12b4a45629e65a8924a44f9` |
| `artifacts/e2e/telemetry/20261021_181649/request_telemetry_te.gif_tls12.json` | `7e5e830017c28cd2e4473035b9b4867e46e2b4379baff7bde0b4a496057d9603` |
| `artifacts/e2e/telemetry/20261021_181649/response_telemetry_te.gif_tls12.headers.json` | `e068755356a9cae9d0caa9946c4d6ff0cb75398c7869cd49e237d6b44d31801a` |

| `projects/pdd/tools/proto_client/analyse_token_fetch.py` | `b893a88b66ffcd55fd0a0e9f24ed109ea7802f7f9ac0660107347a8d540dfed8` |
| `projects/pdd/tools/proto_client/analyse_token.py` | `c678ddbdc756998f7f47aa4bd2725cb46ca7fc873eb408df6ca17d7dce928b69` |
| `projects/pdd/tools/proto_client/tm_signinfo.py` | `d516ef0b296804d6665e5297f2122796be652e317374ec72d336988805613ca6` |
| `projects/pdd/tools/proto_client/device_hash.py` | `a95dbc023035259b2216c0c52dda5192c8daccd830df9102fb2a39f31ba778ff` |
| `artifacts/e2e/runs/20261021_190450/judge.json` | `e2fada95c0c5362db2ab706e0f0129093ab2e320188a99fe80ac74c074bd5a48` |
| `artifacts/e2e/runs/20261021_190450/meta.json` | `2a6fabe2d433f6ef185d4a8d002b08d11330d7f7c5ef3e37ff1c5bd3029db86f` |
| `artifacts/e2e/runs/20261021_190450/analyse_token_fetch.json` | `2435a7a69ac1353af7b6f1bf0624f078f7fbe5dcb9e7712cd05cda013b4cab4d` |
| `artifacts/e2e/runs/20261021_190450/request_hub.json` | `b5853c419c970ca71eb2cc840c8575ead72d0fed8dce424f1533a2875df3fdc4` |
| `artifacts/e2e/runs/20261021_190450/request_cells.json` | `931662c60fd2f85f3312021c372db1dcb36498016828637c1fcb417ecdaabf74` |
| `artifacts/e2e/runs/20261021_190450/response_hub.body.bin` | `3e82a974897e33b26e27bcf2c78d012ea8629997cd73069d91cfdbe18aef0f9c` |
| `artifacts/e2e/runs/20261021_190450/response_cells.body.bin` | `01608aeb310c03b1e9ab1c51d41556fe5d7af838a07b6081c12a9db55f4f7461` |
| `artifacts/e2e/telemetry/20261021_190450/results.json` | `6571d14870da20ee9a739e78ecfd2cca73912c793e92e98b0f72dee718d47484` |
| `artifacts/e2e/telemetry/20261021_190450/request_telemetry_te.gif.json` | `5561b9c6584a942fbaa1af5fbff005f3dcba11bbc2708800aae916da987a293f` |
| `artifacts/e2e/telemetry/20261021_190450/request_telemetry_t.gif.json` | `076116afb99e590eeb831e9555b9fd7a9018b85f8587640aebf1ac8def1d04d0` |
| `artifacts/e2e/telemetry/20261021_190450/request_telemetry_apm.json` | `87d9490217e42bcd6cde84bf375546977709678f150653d424c24163b283e4d7` |
| `artifacts/e2e/telemetry/20261021_190450/response_telemetry_te.gif.headers.json` | `7e32cbeea612271944f71525820ef9026ace84e56a5792bd674e2976e61714b0` |

> 校验：`Get-FileHash <file> -Algorithm SHA256`（PowerShell）。

### 7.4 产物目录结构

```
artifacts/e2e/runs/<ts>/
  judge.json                     # 硬验收判官（passed/checks/summary/telemetry/ledger）
  meta.json                      # 画像(seed/install_token/uuid/IDFV/device_token)/配置/时间
  request_hub.json / request_cells.json        # method/url/有序 headers/body hex
  response_<name>.headers.json                 # 完整响应头 + TLS 指纹 + h2 统计
  response_<name>.body.bin                     # 完整解码 body
  response_telemetry_*.{headers.json,body.bin}# 埋点（若开启）
  telemetry_only_<ts>.json                     # --telemetry-only 补发记录
  judge_recheck.json                           # --judge-only 离线硬验收重算
  transport_logs/*.json                        # transport 逐层日志
artifacts/e2e/telemetry/<ts>/                  # 前置埋点独立证据（profile/request/results）
artifacts/transport/experiments/ledger.json    # 同字节预算账本（e2e 与探针共用）
```

## 8. 前置实验证据（E1m / E2 / E2c / E4）

| 实验 | 请求 | 结果 |
|---|---|---|
| E1m | `POST meta.pinduoduo.com/api/app/v1/bd/query`（合成设备 body，无 rctk/anti-token/cookie） | **200**，body `{"server_time":...}`，Set-Cookie api_uid |
| E2 | hub（合成 install_token，去 anti-token/etag/cookie） | **200 success:true**，body 32597B |
| E2c | hub（新 seed + 完整 body 持久化） | **200 success:true**，body 32496B；result 23 keys（icon_set 15/all_top_opts 23/bottom_tabs 5/module_order 16，与真机结构一致；缺 `carousel_banner_visible`，原因未定） |
| E4 | `cells/hub/v3`（同 E2 头集） | **200**，`has_more:true`，`data.goods_list` **20 条**，首条 `goods_id=994355881560` |

## 9. 未解项（明确留白）

1. **anti-token 算法**（algo-risk 未结案）：本接口不需要（§3），其它接口/更强风控未知。
2. **pdd_id 首次签发路径**：本 e2e 不发送 etag/pdd_id 也能 200；签发/消费链未验证，可能影响
   个性化、频控与更高权限接口。
3. **APNs `device_token` 校验**：合成 64hex 未被本流程接口消费；需要 token 的接口未测。
   **st 纯协议获取**：ft 内部域名（risk-data-clean-api…）本机 DNS 不可达 → 未取得 live token（本次用内置 ③ 兜底）；
   可达环境下用 `analyse_token_fetch.py` 即可替换，接口规格/解析/持久化校验见 `docs/ALGO_ST_DFP.md`。
   **dfp 干净设备值**：`GP9MJNBibIU=`（flags=0x08）由算法+显式 profile 推导、unicorn 结构验证，无干净真机 oracle。
4. **te.gif**：已通过 TLS1.2 传输补齐（Python ssl TLS1.2+h2 → 200 image/gif）；剩余：服务端是否消费/
   入库未验证；TLS1.2 路径用通用 OpenSSL 指纹，未与 pddOssl/system-stack ClientHello 对齐（如需指纹一致
   需另建系统栈 TLS1.2 档案）。
5. **t.gif**：body 与 sctk 均已纯算（公式 37/38 full_match）；HTTP 200 只证明链路通，`$k=v 注解`/`#e1#e2 扩展段` 选择规则未还原、服务端消费未验证。
   **apm pmm** 纯算封装 200（octet-stream+gzip），同样只证明链路通，入库/消费未验证。
6. **内容个性化**：E4 与 e2e 两个不同画像首条 goods_id 相同、`user_type=UNKNOW` → 未登录用户
   推荐内容可能是同一通用池；个性化路径未验证。
7. **hub 结构差异**：32.5KB vs 真机 48.8KB、result 少 `carousel_banner_visible`（动态/AB 未定）。
8. **风控可见性/频率**：新合成设备连续请求的聚类风险、频控阈值未知；e2e 每次 2 读请求、无重试；
   ledger 防同字节 >3 次。
9. 传输层未验证项见 TRANSPORT_ALIGN.md §6（h2 头序是否强制、HPACK 编码风格、resumption 生命周期、
   TLS1.2 回落、证书链信任等）。
10. `list_id/client_time` 业务语义未验证（当前随机 list_id/当前时间）。
