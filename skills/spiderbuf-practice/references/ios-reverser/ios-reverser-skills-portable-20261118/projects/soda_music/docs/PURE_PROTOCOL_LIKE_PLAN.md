# 汽水音乐纯协议点赞 e2e —— 需求拆解、差距审计与执行方案（2026-10-21）

> 目标（用户口径）：**纯协议、纯算客户端完成点赞 e2e**；每次运行使用**新设备 + 新画像**；**不依赖真机/浏览器**；
> 网络层 + 传输层必须与真机请求对齐；包含**前置埋点上报**；按**风控 skills 谱系标准**交付。
>
> 本文件是阶段三的入口：先给可行性/差距审计（已有证据 vs 缺口），再给架构、里程碑与验收判官。
> 阶段一/二证据：`docs/SECURITY_ANALYSIS_20261021.md`、`docs/LIKE_CHAIN_20261021.md`、`docs/STATIC_20261021.md`、
> `docs/VM_20261021.md`、`docs/VM_CFF_20261021.md`、`docs/STATIC_CONFIG_20261021.md`、`docs/DYNAMIC_20261021.md`。

## 0. 需求 → 当前能力对照

| # | 需求 | 当前状态 | 证据/缺口 |
| --- | --- | --- | --- |
| 1 | 纯协议点赞 | 点赞 API/请求体/响应语义已完全还原；前置 card→collection→media_v2 链已还原 | `docs/LIKE_CHAIN_20261021.md`、`artifacts/pure_client/templates.json`（3 次真机点赞原文） |
| 2 | 每次新设备 + 新画像 | **部分**：可本地生成 画像字段（device_id/iid/cdid/install_id/IDFA/IDFV 等模板 + 生成规则）；**设备注册/会话/登录**的新设备路径未打通 | 启动链含 `/service/2/device_register/`、`/passport/*`；新设备需重放注册/登录（含签名依赖，见 §3 阻塞 B1） |
| 3 | 不依赖真机/浏览器 | 传输/头/体可离线构造；**签名值（argus/gorgon/medusa/helios）与 TicketGuard 签名**尚未纯算闭环 | 见 §3 阻塞 B1/B2 |
| 4 | 纯协议纯算客户端 e2e 交付 | 框架/模板/校验已落地（`pure_client/`）；**e2e 判官未通过（pre-e2e）** | `pure_client/validate_parity.py` 已对齐可校验项；签名 provider 置 Blocked |
| 5 | 网络层+传输层与真机对齐 | **已拿到真机指纹**：TLS ClientHello（JA3）与 HTTP/2 SETTINGS/伪头顺序/头顺序 | `artifacts/pure_client/tls_profile.json`（api5-lq: JA3 `ba372925a8746de2e0d87b7966c1cd7d`）、`artifacts/pure_client/fingerprint_report.json`（h2 SETTINGS 48/48 一致） |
| 6 | 前置埋点上报 | 前置链已枚举（169 条非媒体 flow：launch/device_register/config/card/comments/media-stats/media_v2/action/app_log/mon collect）；**哪些是必要前置未做 A/B** | `artifacts/pure_client/templates.json.pre_like_chain`、`docs/DYNAMIC_20261021.md`（filter 注入链） |
| 7 | 风控 skills 谱系标准 | 谱系表与验收门已建立 | `docs/RISK_LINEAGE_PURE_LIKE.md` |

## 1. 真机对齐证据（已就绪）

### 1.1 传输层（TLS ClientHello，真机运行期抓取）

抓取方法（本轮新增，设备配置零改动）：把设备代理隧道出口从 PC:7892 改到本地中继 7893（ssh -R），
同时用 Frida hook `send/sendto/write/writev` 抓 App 进程内 `boringssl` 写出的 TLS 握手记录，解析 ClientHello。
抓取时间 2026-10-21 21:24，44 条 ClientHello，5 个 JA3 变体；抓取后隧道已恢复原状并复验 `CONNECT 200`。

| 用途 | JA3 | 说明 |
| --- | --- | --- |
| **api5-lq.qishui.com（点赞 API）** | `ba372925a8746de2e0d87b7966c1cd7d` | TTNet/BoringSSL；ALPN `h2,http/1.1`；cipher 以 GREASE `0x8a8a` 开头：`0x1303,0x1301,0x1302,0xcca9,0xcca8,0xc02b,0xc02f,0xc02c,0xc030,0xc013,0xc014,0x009c,0x009d,0x002f,0x0035`；groups `GREASE,X25519,P-256,P-384`；sigalgs `GREASE(0x403?),rsa_pss...`；扩展顺序：GREASE(0x0a0a),SNI,ems,0xff01,groups,ec_point,session_ticket,ALPN,status_request,sigalgs,sct,key_share,psk_modes,supported_versions,compress_cert,alps,GREASE(0x3a3a),PSK |
| CFNetwork 普通请求（对照） | `403ffd0e335122bee66c33c31a8eacb6` | Apple 系统栈（不应被纯协议客户端模仿） |
| 媒体 QUIC 直连（IPv6） | `77ee8b07d125dd23a1ec28da94b8ddb8`（无 ALPN） | QUIC Initial；点赞链不涉及 |

完整 ClientHello 模板：`artifacts/pure_client/tls_profile.json`（含 `api5_lq_qishui_profile`、cipher/扩展顺序/groups/sigalgs/versions）；
原始记录：`artifacts/pure_client/clienthello_frida/20261021_212408/`。

### 1.2 HTTP/2 层（48 条真机连接一致）

- 客户端 SETTINGS payload：`000100010000 000200000000 0003000003e8 000400600000 000600040000`
  - HEADER_TABLE_SIZE=65536、ENABLE_PUSH=0、MAX_CONCURRENT_STREAMS=1000、INITIAL_WINDOW_SIZE=6,291,456、MAX_HEADER_LIST_SIZE=262,144
- 连接级 WINDOW_UPDATE increment = **15,663,105**（0xEEFF01）
- 伪头顺序：`:method → :authority → :scheme → :path`（221/221 请求一致；注意与 PDD 的 `method,scheme,authority,path` 不同）
- 普通头顺序 3 大变体（POST JSON / GET / WebSocket）：以点赞请求（58 条中的 POST 变体）为准，逐头顺序见 `templates.json.like_requests[*].header_order`
- 证据脚本：`scripts/fingerprint_extract.py` → `artifacts/pure_client/fingerprint_report.json`

### 1.3 请求级模板（真机原文）

`artifacts/pure_client/templates.json`：
- `like_requests`：3 次点赞完整方法/URL/头顺序/头值/body/响应
- `pre_like_chain`：启动→首次点赞之间 169 条非媒体 flow（时序与请求集合）
- `card_before_like` / `media_v2_refetch` / `startup_device_register`
- 关键对齐点：`x-ss-stub = uppercase MD5(body)`（3/3 字节级验证）；`x-khronos`=unix 秒；`tt-request-time`=ms；`x-common-params-v2` 与 URL query 同源

## 2. 架构（pure_client 包）

```
projects/soda_music/pure_client/
├── common.py        # artifacts 加载、常量（端点/UA/头顺序/h2 SETTINGS/TLS profile）、md5、khronos
├── profile.py       # 新设备 + 新画像生成（字段、规则、种子可复现；来源标注见 RISK_LINEAGE）
├── body.py          # 点赞请求体构造（JSON；collect_action/scene/ab_param/media）
├── signatures.py    # 签名 provider 接口：已实现 md5/khronos；argus/gorgon/medusa/helios/ticketguard 置 Blocked（含输入契约）
├── transport.py     # 传输层：JA3/TLS profile、ALPN、h2 SETTINGS/伪头顺序、头顺序强制；tls_client 适配
├── telemetry.py     # 前置埋点/启动链编排（launch/device_register/config/card/media-stats/action/app_log）
├── e2e_like.py      # e2e 编排器：dry-run（离线校验）→ live（阻塞时给出精确缺口，不发无效请求）
└── validate_parity.py  # 与真机抓包的对齐校验（body/stub/头顺序/SETTINGS/JA3）
```

原则：
1. **先对齐、后联网**：所有请求先在 dry-run 中与真机模板逐项比对；不通过不发线上请求。
2. **单变量实验**：新设备/新画像每次一个变量；同一请求同字节 ≤3 次（含首次），失败先离线差分。
3. **风控谱系优先**：每个字段标明生产者/存储/消费者/证据强度（见 RISK_LINEAGE）；未证字段不当作"已对齐"。

## 3. 阻塞（必须先解决的纯算闭环）

> 结论：**传输/h2/请求模板已对齐；e2e 的两个硬阻塞是签名值生成，不是网络层。**

- **B1 `x-argus/x-gorgon/x-medusa/x-helios/x-ladon` 生成算法未纯算闭环（硬阻塞）**
  - 现状：运行期已证由 TTNetworkManager request filter 链注入（3 个 filter，MSSDK CFF 安装器注册的 invoke=0x10cdb9218 原地改写 C++ request）；x-argus=4B、x-medusa 前 4B==x-argus 4B（同源生成器）；x-medusa/x-helios 头名在运行期表（客户端内置非字面量）。
  - 未拿到：生成函数入口 + 输入域（url/body/device/时间/token）+ 输出算法（可能需要逆 MSSDK CFF 核心 0x10cd7e690 或 filter 0x10cdb9218 的 C++ header 容器写点）。
  - 下一步：动态 hook MSSDK filter 0x10cdb9218 / 核心 0x10cd7e690，dump 输入/输出与 header map；静态逆 CFF 体找 set-header helper（见 DYNAMIC §4 C-01/C-02、VM_CFF）。
- **B2' `bd-ticket-guard-*`（已从硬阻塞降级：签名数学/内容/头格式已闭环，剩服务端策略与 req_sign_ree）**
  - 已闭环（`docs/TG_OFFLINE_20261021.md`、`pure_client/ticketguard.py`）：
    - 签名内容 = `ticket=<x-tt-token>&path=<path 不含 query>&timestamp=<unix 秒>`（3/3 点赞抓包 ECDSA 验签通过，478B 与运行期 SecKey 被签数据 461/479B 吻合）；
    - 算法 = ECDSA P-256 + SHA-256（DER 70–72B）；公钥头 `bd-ticket-guard-client-cert = base64("pub."+base64(65B pubkey))`；
    - 已实现纯算组件 `build_content/sign_content/client_cert_header`，selftest PASS，抓包复验 3/3 PASS；
    - `ts_sign/static-sign` 为服务端缓存值（TTL 86400）可复用；`SecKeyCreateSignature` 低频（ticket/证书周期）。
  - 供给链：`/passport/ticket_guard/verify_pub_key/` body = `bd-ticket-guard-attest-certs`（CBOR `apple-appattest`：x5c Apple Attestation 链 + receipt + authData）+ `bd-ticket-guard-attest-key` → **App Attest 是硬件证明，纯软件不可伪造**。
  - 剩余未知：①服务端是否只接受经 verify_pub_key 注册（attested）的公钥 —— 需线上最小 A/B（用自生成密钥签名 + 真实 ticket/ts_sign，观察 200/错误码）；②`req_sign_ree`(32B) 算法/密钥（HMAC 候选 225 组未命中，需 hook CCHmac）；③REE 是否可绕过 TEE 通道。
  - 动态目标（task-9 已建）：安全 hook `SecKeyCreateSignature`（CFDataGetBytePtr 取被签数据）/`CCHmac`/`SecItemCopyMatching` 属性。

- **B3 新设备注册/会话/账号链未打通**
  - 每次新设备 = 需要新的 device_id/iid/install_id/cdid + 注册（`/service/2/device_register/`）+ 账号会话（`x-tt-token`/sessionid/ticket）。
  - 需确认：点赞账号策略（每设备新号 or 同号换设备）、注册风控（同盾/BDTuring）、登录发码/一键登录是否必须。
- **B4 前置埋点必要集未定**
  - pre_like_chain 有 169 条；需 A/B 确认哪些是服务端判官前置（launch/config/mssdk 上报/action/app_log 批次），哪些可省。
- **B5 TLS/h2 精确复刻的工程化**
  - 已拿到真机 JA3/扩展顺序与 h2 SETTINGS；`tls_client` 可配 JA3 字符串但**不保证扩展内容/顺序与 SETTINGS 逐字节一致**；若要逐字节，需自建 TLS（参考 `projects/pdd/tools/proto_client/tls13.py` + `clienthello.py`）或 patch tls_client。
- **B6 出口 IP/设备画像一致性**
  - 真机抓包时设备走 PC 代理出口（香港池，`x-request-ip: 113.247.42.235` 是直连家宽记录）；新设备画像应配套稳定出口（住宅/机房选择影响风控），需单独定义。

## 4. 里程碑（M0–M6）与验收

| 里程碑 | 内容 | 验收（可证伪） |
| --- | --- | --- |
| M0 | 对齐基线（本轮已交付） | `validate_parity.py` 全绿：body JSON、x-ss-stub、头顺序、h2 SETTINGS、JA3 profile |
| M1 | 传输层逐字节（可选） | 重建 ClientHello 与真机抓包同长度/扩展顺序；JA3 一致；h2 SETTINGS/WINDOW/伪头顺序完全一致 |
| M2 | 签名 provider 纯算（B1/B2） | 同一输入下生成值 = 设备运行期同请求值（逐字节）；无真机参与 |
| M3 | 新设备注册/会话纯算（B3） | 新画像完成 device_register + 账号会话，服务端返回可用 token |
| M4 | 单请求可被接受（最小材料） | 新画像发 1 次点赞请求，服务端 200 且 `added_to_liked_playlist=true`（判官 A）；失败记录最后到达层 |
| M5 | 全链 e2e（含前置埋点） | 新设备→前置链→点赞→media_v2 回读 `is_collected=true`（判官 B）；同响应语义与真机一致 |
| M6 | 稳定性/谱系交付 | 连续 N 次新设备新画像成功/失败率与风控信号（验证码/403/降权）记录；交付 RISK_LINEAGE 定稿 |

实验纪律：单变量；同字节 ≤3 次；失败先离线差分再上线上；每次记录 TLS→DNS→HTTP2→status→body 的"最后到达层"；不把 200、SDK callback 或局部对拍外推为业务成功。

## 5. 当前立即可做（下一步执行顺序）

1. **B2 运行期对拍**（性价比最高）：hook `0x109ef9830` / `0x109ef991c` / `0x109eef918`，在点赞请求窗口 dump `req_content/ticket/timestamp/签名/证书`，与抓包 bd-ticket-guard-client-data 比对，确认纯算所需输入与证书链。
2. **B1 动态抓 header 容器**：hook MSSDK filter `0x10cdb9218`（或 CFF 核心 `0x10cd7e690`），dump 生成的 header key/value 与输入；若 filter 直接写 C++ map，需 hook `std::map` insert 或对 request 对象做 header diff。
3. **M1 工程化**：用真机 ClientHello profile 在本地重建 ClientHello 并与 44 条样本对拍（JA3+扩展顺序）；h2 层按 `fingerprint_report.json` 固化 SETTINGS/伪头顺序。
4. **B3 设备链**：从 templates 的 `startup_device_register` + passport 链拆字段，先做新画像 device_register 的纯算预演（签名 provider 用占位，仅验证传输/字段/服务端响应分层）。
5. **B4 前置集**：以 `pre_like_chain` 为全集，按 E1..En 单变量裁剪，记录每次响应分层。

## 6. 风险与边界

- **纯协议不等于绕过风控**：点赞是否成功由服务端判官决定；本方案只保证"请求与真机对齐 + 纯算"，不承诺成功率。
- 新设备/新画像频率过高会触发账号/设备维度风控（验证码、限流、降权、封号）；实验预算与节奏按 RISK_LINEAGE 的止损规则执行。
- 4 KiB FairPlay 页、QUIC 媒体密文不在本阶段范围；App 运行期取证已结束，设备上未留下注入状态。
- 所有"未解"（C-01..C-08 / U-01..U-10）未闭合前，不宣称 e2e 已完成。
