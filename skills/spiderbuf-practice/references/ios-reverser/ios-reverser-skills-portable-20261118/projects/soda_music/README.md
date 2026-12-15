# 汽水音乐（com.soda.music）传输层抓包 + 安全链逆向

目标设备：iPhone X / iOS 16.7.15 / palera1n rootless（UDID `CHANGE_ME_REQUIRED`）
App：汽水音乐 `com.soda.music`，版本 **21.1.0 (100211010)**，可执行文件 `SchubertAppStore`（ByteDance 内部代号 Schubert/luna）
通道：项目魔改 Frida `coreservd` @ `127.0.0.1:27045`（daemon `re.coreload.svc2`），主机 `.venv` frida 17.15.3。

本目录包含两阶段成果：
1) **传输层 + 网络层全量抓包**（SSL 明文 + socket/DNS/UDP/NW，全量不截断），含点赞全链；
2) **IPA/Mach-O 拉取 + 静态分析 + VM 破虚拟化/反混淆 + 运行期取证**（多子代理并行，2026-10-21）。
总记录：[docs/SECURITY_ANALYSIS_20261021.md](docs/SECURITY_ANALYSIS_20261021.md)。

## 1. 抓包（阶段一）

| 文件 | 职责 |
| --- | --- |
| `hooks/net_capture.js` | 纯原生 Frida hook（无 ObjC bridge）：SSL_write/SSL_read 明文、connect/connectx、getaddrinfo、sendto/recvfrom、Network.framework endpoint/明文、模块清单；二进制分块全量回传（512 KiB/块，不截断） |
| `scripts/frida_conn.py` | 只连魔改 27045；relay/USB/27042 均不走；带超时的 attach/spawn |
| `scripts/capture.py` | 记录器：spawn/attach 汽水音乐，消息落盘（`events.jsonl` + `streams/*.bin` + `streams.jsonl`），默认一直录到 Ctrl-C，App 崩溃/重启自动重新 attach |
| `scripts/parse_flows.py` | 离线还原 HTTP/2(HPACK) / HTTP/1.1 完整请求与响应，输出 `flows_full.json`、`flows_full.md`（正文不截断）、`SUMMARY.md`、`bodies/` |
| `scripts/precheck.py` | 只读预检：frida 连通 / App 进程与版本 / 依赖 |
| `scripts/like_chain.py` 等 | 点赞链提取与证据包（LIKE_CHAIN.md / LIKE_CHAIN.json / LIKE_TABLE.json） |

```powershell
.\.venv\Scripts\python.exe projects\soda_music\scripts\precheck.py
.\.venv\Scripts\python.exe projects\soda_music\scripts\capture.py --mode spawn --duration 0
.\.venv\Scripts\python.exe projects\soda_music\scripts\parse_flows.py
.\.venv\Scripts\python.exe projects\soda_music\scripts\like_chain.py
```

抓包结果（2026-10-21 20:32–20:36）：69 TLS 会话、W 1,557,836 B / R 54,154,963 B、265 flows（h2 221/h1 44）；点赞 3 次全链已完整还原（`docs/LIKE_CHAIN_20261021.md`）。

## 2. 安全链逆向（阶段二）

### 2.1 样本
- `ipa/SchubertAppStore`：376,411,840 B，sha256 `2479fc36b764191d29638577eea4891e345d10f68fa94aec5629505a8073c024`（=设备，`artifacts/pull/PULL_STATUS.json`）
- FairPlay 只加密 4 KiB（cryptoff=0x8000/cryptsize=0x1000），除该页外全明文；`__text` 0x8000..、`__cstring` 0xe9bbfe0、`__objc_methname` 0xf57dd34、`__objc_classname` 0x1102c048
- `ipa/frameworks/`：11/11（boringssl/RealXBase/isecgm/CLMEngineKit/VolcEngineRTC/TTFFmpeg/byteaudio/bytevc0/bytevc1enc/ByteRTCNICOExtension/libvcn）；`ipa/app_bundle_res.tar`：资源包 32,215,040 B（1,214 项）

### 2.2 静态分析（`binary_analysis/`、`headers/`、`docs/STATIC_20261021.md`）
- 点赞 API `/luna/me/collection/media` = CFString 0x11289aa58，在 `+[TTAccountTicketGuardSettings defaultTokenGuardPath]`（0x10ac9719c）白名单内；请求体 = Swift protobuf `STNetProto.CollectMediaListRequest`
- TicketGuard 整链 VA：`BDTGTicketManager` addNetworkFilter 0x109f04cc0 / handleTTNetRequestIfNeeded 0x109f04ea4 / addClientDataToRequest 0x109ef6ab0 / reqSignContentWithPath:ticket:timestamp: 0x109ef9830 / reeRequestSignForPath 0x109ef991c（SecKey）/ getVerifiedTimestamp 0x109ef7ed4；TEE static-sign 0x109eef918；attest 0x109edec7c
- TTNet 头机制：0x10d30c508（按 `x-metasec-bypass-ttnet-features` 清理 35 个头名）、X-SS-STUB 0x109671708、x-ss-stub setter 0x10d10d260、x-ss-cookie 0x10d32a064、tt-request-time 0x109661c2c
- MSSDK：`MSManagerML` 0x115212f68；`getFeatureHash:Body:` 0x10cd734d8；初始化链 0x1082e3b3c → MSConfigML/MSManagerML → BNMetaSecImp setManager:
- 未解 U-01..U-10 见 STATIC §8；给运行期的 hook 清单见 `headers/HOOK_TARGETS_DYNAMIC.md`

### 2.3 VM 破虚拟化 / 反混淆（`devirt/`、`scripts/vm_*.py`、`docs/VM_20261021.md`、`docs/VM_CFF_20261021.md`）
- **VM 证伪**：全 `__text`（0xe984ad0B）表驱动间接跳转 0 命中；自定义段（`__PUZZLEMETHOD__`/`__GAIA__SECTION`/XBM*/PIA*/LazyReg*）实为 ByteDance 注册清单表；MSSDK 入口为正常 LLVM 代码
- **字符串混淆已破**：MSSDK per-function 加密字符串（魔数 0xDEADBEEF）→ 189 解码器 / 3 变体 / 750 调用点 → 561 条明文（dtrait 设备指纹、device_register 端点、越狱检测、随机化类名等）；unicorn on-demand replay 4 个解码器字节级 PASS
- **CFF 去混淆**：0x10cdb7de8（9 状态/767 指令）→ TTNetworkManager 安全 filter 安装器（setAddSecurityFactorBlock/setEnableReqFilter/addRequestFilterBlock/addResponseFilterBlock）；`getFeatureHash` 核心 0x10cd7e690 亦为 CFF；签名头生成不在该 CFF 函数内

### 2.4 运行期取证（`dynamic/`、`scripts/dyn_*`、`docs/DYNAMIC_20261021.md`）
- **注入通道**：TTNetworkManager request filter 链（3 个 request filter + 3 个 response filter，同一 C++ request 对象原地改写）；MSSDK 安全 filter invoke=0x10cdb9218；`setEnableReqFilter:1`
- **x-medusa/x-helios**：运行期匿名 rw- 堆「签名头配置表」确证（含 sign_key/common_key/X-Cylons/X-Medusa/%u-%s-%s/X-Helios/iOS + 8×16B key + 0xff）；x-medusa 前 4B == 同请求 x-argus 4B（同源生成器）
- 设备配置只读导出：`dynamic/device_ms_files/`（24 文件 + MANIFEST）；`dynamic/evidence/runtime_config_table.{hex,md}`
- 7 轮 probe 证据：`dynamic/runs/*`；单次 spawn 后 App 退出（无 crash/无检测），未改设备

### 2.5 配置/服务端（`docs/STATIC_CONFIG_20261021.md`、`binary_analysis/config_decrypt/`）
- `tt_net_config.config` 无加密：自研 KV（`@$*` 记录分隔 / `&#*` 字段分隔，解析 0x10d36f854）→ 9 条明文（client_key 128hex=64B、device_id/session_id 与抓包一致）
- `.iphonems/mssdk/ml` 命名 = `.<type>_sha1(<setting>)`（sha1("mssdk_setting")=9b8ed995… 命中）；1 个明文 31×16B hex key 材料，其余加密缓存需运行期 key
- X-Medusa/X-Helios 名称**不是服务端下发**（五路反证）；服务端下发更可能是 key/会话材料

### 2.6 纯协议点赞（阶段三：需求/差距/对齐/脚手架）

文档：[PURE_PROTOCOL_LIKE_PLAN.md](docs/PURE_PROTOCOL_LIKE_PLAN.md)（需求拆解+差距审计+里程碑 M0–M6+判官）、
[RISK_LINEAGE_PURE_LIKE.md](docs/RISK_LINEAGE_PURE_LIKE.md)（字段谱系/证据等级/验收门 G0–G4/实验纪律）。

真机对齐证据（2026-10-21 运行期采集，设备零改动、抓后隧道已恢复）：

- **TLS ClientHello**：`scripts/tls_hello_relay.py`（ssh -R 隧道出口改本机中继）+ `scripts/capture_tls_hello_frida.py`
  （Frida hook `send/sendto/write/writev` 抓 BoringSSL 握手记录）→ `artifacts/pure_client/tls_profile.json`
  - api5-lq.qishui.com JA3 = `ba372925a8746de2e0d87b7966c1cd7d`（ALPN h2,http/1.1，GREASE+cipher/扩展顺序全量）
- **HTTP/2**：`scripts/fingerprint_extract.py` → `artifacts/pure_client/fingerprint_report.json`
  - SETTINGS `000100010000 000200000000 0003000003e8 000400600000 000600040000`（48/48 连接一致）
  - 连接 WINDOW_UPDATE=15663105；伪头顺序 `:method→:authority→:scheme→:path`（221/221）
- **请求模板**：`scripts/export_pure_templates.py` → `artifacts/pure_client/templates.json`（3 次点赞原文 + 169 条前置链）
- **纯协议脚手架**：`pure_client/`（common/profile/body/signatures/transport/telemetry/e2e_like/validate_parity）；
  `validate_parity.py` 7/7 PASS（body 语义、x-ss-stub=MD5、伪头、头顺序、h2 SETTINGS、TLS JA3、前置链），
  报告 `artifacts/pure_client/parity_report.json`；`e2e_like.py --dry-run` 通过并精确报出签名缺口。

当前阻塞（纯算 e2e 未交付的原因，详见 PLAN §3）：B1 argus/gorgon/medusa/helios 生成算法（静态已抽 CFF 状态机，待运行期 hook）、
B2' TicketGuard（**已突破**：签名内容/算法/公钥头格式闭环、纯算组件 3/3 验签通过；剩服务端是否接受未注册公钥 + req_sign_ree(32B) 算法 + App Attest 注册策略，
见 [TG_OFFLINE_20261021.md](docs/TG_OFFLINE_20261021.md)）、B3 新设备注册+账号会话、B4 前置埋点必要集；
B1 静态核心见 [SIGN_CORE_20261021.md](docs/SIGN_CORE_20261021.md)（0x10cd7e690 CFF / 0x10cdb9218 filter 串还原）。
传输/h2/请求模板层面的对齐已完成。

## 3. 目录

```
projects/soda_music/
├── README.md
├── hooks/            net_capture.js
├── scripts/          capture.py / parse_flows.py / like_*.py / static_*.py / vm_*.py / dyn_*.py
├── capture/          抓包原始证据（soda_20261021_203216/）
├── artifacts/        解析结果、点赞链证据、pull 元数据、like_chain_*/
├── ipa/              main + frameworks + 资源包
├── binary_analysis/  静态解析数据（macho/objc/symbols/xrefs/like_chain…）
├── headers/          MSSDK/TicketGuard/TTNet 边界与 hook 清单
├── devirt/           VM 证伪/字符串解密/CFF 还原/调用图/unicorn replay
├── dynamic/          运行期 probe 证据、配置导出、runtime_config_table
└── docs/             IPA_PULL / STATIC / VM / VM_CFF / STATIC_CONFIG / DYNAMIC / LIKE_CHAIN / CAPTURE_SESSION / SECURITY_ANALYSIS
```

## 4. 边界

- 4 KiB FairPlay 加密页（VA 0x100008000..0x100009000，LC_MAIN 入口）与 QUIC/UDP 媒体密文不在分析范围。
- 运行期只做最小 hook，未自动点击业务按钮；点赞由用户操作，抓包段已完整覆盖。
- 签名头算法本体（x-argus/x-medusa/x-helios 值生成）仍有未解项（DYNAMIC §4 C-01..C-08），已给出下一步 hook/静态入口。

## 2026-10-28 瘦身

删除 21.1.0 旧版 IDB `ipa/SchubertAppStore.id*/.nam/.til`(6.3G)；项目 13G→6.8G。21.3.0 主库 `binary_analysis/SchubertAppStore_21.3.0.idaprep.*`、两个版本二进制、`devirt/`、`artifacts/` 全部保留。
明细：`artifacts/_cleanup_20261028/manifest.tsv`；重建方式：`artifacts/_cleanup_20261028/README.md`。
