# 汽水音乐 v21.1.0 —— 抓包 + IPA 拉取 + 静态分析 + VM/反混淆 + 运行期取证（总记录）

> 2026-10-21 单日两阶段工作总记录：
> ① 传输层/网络层抓包与「点赞」全链（用户操作段 20:34–20:35）；
> ② 多子代理并行：IPA/Mach-O 拉取 → 静态分析 → VM 破虚拟化/反混淆 → 运行期取证（20:42–21:20）。
>
> 所有结论来自本机实测/脚本解析，证据路径随结论列出；未解项单独列清单，不编造。

## 0. 结论速览

| 面 | 结论 | 关键证据 |
| --- | --- | --- |
| 样本 | 汽水音乐 `com.soda.music` v21.1.0（`SchubertAppStore`），main 376,411,840 B，sha256 `2479fc36…c024`；**FairPlay 只加密 4KiB**（cryptoff 0x8000/cryptsize 0x1000），其余明文可直接分析；11 个 Frameworks 全拉取 | `docs/IPA_PULL_20261021.md`、`artifacts/pull/PULL_STATUS.json` |
| 点赞链（网络） | `POST /luna/card`(`user_action.action_type="digg"`) → `POST /luna/me/collection/media`(`collect_action=1`) → `POST /luna/media_v2`(`scene=collect_action_refetch`)；3 次点赞全部 `added_to_liked_playlist=true`，回读 `state.is_collected=true` | `docs/LIKE_CHAIN_20261021.md`、`artifacts/like_chain_20261021_203718/` |
| 点赞 API 归属 | `/luna/me/collection/media` 在 `+[TTAccountTicketGuardSettings defaultTokenGuardPath]`（IMP 0x10ac9719c）白名单内 → 受 **bd-ticket-guard** 覆盖；请求体 = Swift protobuf `STNetProto.CollectMediaListRequest` | `docs/STATIC_20261021.md` §3 |
| 签名/风控头注入通道 | **TTNetworkManager request filter 链**（3 个 request filter + 3 个 response filter，每请求同一 C++ request 对象原地改写）：App filter、TicketGuard filter（invoke 0x109f04da8）、**MSSDK CFF 安装器注册的安全 filter（invoke 0x10cdb9218）**；`setEnableReqFilter:1` | `docs/DYNAMIC_20261021.md` §2.3 |
| x-medusa / x-helios | 静态无明文；运行期在匿名 rw- 堆的「签名头配置表」中确证（`%s/X-Gorgon/X-Khronos/%u/sign_key/common_key/X-Cylons/X-Medusa/%u-%s-%s/X-Helios/iOS` + 8×16B key + 0xff）；**x-medusa 前 4B == 同请求 x-argus 4B**（同源生成器） | `dynamic/evidence/runtime_config_table.md`、`DYNAMIC` §2.2 |
| 「VM」真相 | **没有字节码 VM**：全 `__text` 表驱动间接跳转 0 命中；`__PUZZLEMETHOD__/__GAIA__SECTION/XBM*/PIA*/LazyReg*` 是 ByteDance **注册清单表**（非 handler 表）。真正的保护 = ①MSSDK **per-function 加密字符串**（魔数 0xDEADBEEF，189 解码器/3 变体/561 明文，已破，unicorn 4 个解码器字节级 PASS）②MSSDK **CFF 控制流平坦化**（0x10cdb7de8 等，已去混淆） | `docs/VM_20261021.md`、`docs/VM_CFF_20261021.md`、`devirt/` |
| MSSDK 边界 | `MSManagerML`（0x115212f68）；`getFeatureHash:Body:` IMP 0x10cd734d8（启动窗口 0 调用，非热路径）；新实现核心 0x10cd7e690 才是 **CFF**；初始化链 0x1082e3b3c → MSConfigML/MSManagerML → BNMetaSecImp setManager: | `docs/STATIC_20261021.md` §5、`VM_CFF` §2 |
| TTNet 头机制 | `0x10d30c508` = 按 `x-metasec-bypass-ttnet-features` **清理** 35 个签名头（不是写入；含新字面量 x-tython），每请求 2–3 次；`x-ss-stub` setter 0x10d10d260 启动 0 调用；`X-SS-STUB` 在 0x109671708 | `STATIC` §7、`DYNAMIC` §2.1 |
| TicketGuard | 整链 VA 已定位：addNetworkFilter 0x109f04cc0、handleTTNetRequestIfNeeded 0x109f04ea4、addClientDataToRequest 0x109ef6ab0、reqSignContentWithPath:ticket:timestamp: 0x109ef9830（=抓包 req_content "ticket,path,timestamp"）、reeRequestSignForPath 0x109ef991c（SecKey）、getVerifiedTimestamp 0x109ef7ed4、TEE static sign 0x109eef918、attest 0x109edec7c | `STATIC` §6 |
| 服务端配置 | `tt_net_config.config` **无加密**（自研 KV：记录分隔 `@$*`/字段分隔 `&#*`）→ 9 条明文（client_key 128hex=64B、device_id/session_id 与抓包一致…）；`.iphonems/mssdk/ml` 命名 = `.<type>_sha1(<setting>)`；**X-Medusa/X-Helios 名称不是服务端下发**（五路反证），服务端下发的更可能是 key/会话材料（参与"值"生成） | `docs/STATIC_CONFIG_20261021.md` |

## 1. 样本身份与拉取

- 设备：iPhone X（iPhone10,3）/ iOS 16.7.15 / palera1n rootless，UDID `CHANGE_ME_REQUIRED`
- App：`com.soda.music` 21.1.0 (100211010)，bundle `44D39720-…/SchubertAppStore.app`
- main：`projects/soda_music/ipa/SchubertAppStore`，376,411,840 B，sha256 `2479fc36b764191d29638577eea4891e345d10f68fa94aec5629505a8073c024`（=设备 sha256sum）
- cryptid=1 但 **cryptoff=0x8000 / cryptsize=0x1000**（仅 `LC_MAIN` 入口页 4KiB 为 FairPlay 密文；`__cstring` 可打印率 0.9114 明文；逐页熵扫描仅该页 H=7.96）
- Frameworks 11/11（boringssl/RealXBase/isecgm/CLMEngineKit/VolcEngineRTC/TTFFmpeg/byteaudio/bytevc0/bytevc1enc/ByteRTCNICOExtension/libvcn），合计 28,961,728 B；资源包 `app_bundle_res.tar` 32,215,040 B（1,214 项）
- 传输方式：设备无 sftp-server，`scp -O`（legacy SCP）经 127.0.0.1:2222 relay 一次成功

## 2. 网络抓包与点赞全链（阶段一）

- hook：魔改 Frida 27045 冷启动注入，`SSL_write/SSL_read` 明文 + `connect/connectx/getaddrinfo/sendto/recvfrom/nw_*`；全量二进制落盘（91.1 MB），离线 h2/HPACK 还原
- 结果：69 TLS 会话（W 1,557,836 B / R 54,154,963 B），解析 265 flows（h2 221 / h1 44）
- 点赞 3 次：media `7519064147595905034`(198373ms)、`7168835937533691942`(342133ms)、`6703809299988088833`(230581ms)，全部 200 + `added_to_liked_playlist=true`；「我喜欢的音乐」playlist id 7610278551736336426，count_tracks 1→2→3
- `x-ss-stub` = 大写 MD5(body)（3/3 逐字节验证）；`x-khronos`=unix 秒、`tt-request-time`=ms；bd-ticket-guard-client-data 的 `req_content="ticket,path,timestamp"`（path 参与签名）
- 完整请求/响应正文（headers 全量、body 不截断）：`artifacts/like_chain_20261021_203718/LIKE_CHAIN.md`（1,081 行）

## 3. 静态分析（阶段二 task-2）

脚本：`scripts/static_macho.py`（结构/symtab/2,143,690 函数起点）、`static_scan.py`（numpy 全 __text ADRP+ADD/LDR/BL 扫描 ~1.2s/目标）、`static_objc.py`（44,116 类/1,908 category/249,062 selref）、`static_targets.py`（一键重算锚点）。
报告：`docs/STATIC_20261021.md`（逐头结论表 §4 + 未解 U-01..U-10 §8）；代码/接口清单：`headers/`（mssdk_boundary.md、HOOK_TARGETS_DYNAMIC.md、objc_class_index.tsv 等）。

## 4. VM 破虚拟化 / 反混淆（阶段二 task-3 + task-6）

报告：`docs/VM_20261021.md`、`docs/VM_CFF_20261021.md`；脚本 `scripts/vm_*.py`；数据 `devirt/`。

1) **VM 证伪**（实证）：10 个指定段 + 43 非标准段全部是注册清单（字符串/方法指针表），非 handler 表；全 `__text` 0xe984ad0B「adrp→跳转表→br」扫描 0 命中（MSSDK 1.6MB 域同 0，扫描器自校验通过）；MSSDK 入口为正常 LLVM 代码。
2) **真正混淆已破**：MSSDK per-function 加密字符串（魔数 0xDEADBEEF）→ 143 处/189 解码器函数/3 变体（ror32 链、链式 key、LCG key*0x08088405+1）；750 调用点 → 561 条唯一明文（272 可打印），含 device_register/app_alert_check 端点、**dtrait 设备指纹体系**（dtraitPublicKey1/dtrait_ciphertext/bind_dtrait）、越狱路径、随机化类名、bundle-id 白名单分派；unicorn on-demand replay 4 个解码器字节级 PASS。
3) **CFF 去混淆**：`0x10cdb7de8`（0xC48B、767 指令、9 状态、自址掩码解码 + `ldrb [x8,x11]` + csel + br）→ 语义为「线程安全懒初始化装配器」，向单例调用 `setAddSecurityFactorBlock:` / `setEnableReqFilter:` / `addRequestFilterBlock:` / `addResponseFilterBlock:`；调用者 0x10cddd434（MSSen 域）。它**不生成签名头**（范围内 0 个 __cstring/selref/解码器调用）。
4) `getFeatureHash` 新实现 0x10cdeb8e4 非 CFF，核心 **0x10cd7e690 本身是 CFF**（2 个字符串解码器）；返回 8 字节（「8 条 dict」前提修正为输出长度 8）；旧实现 0x10cd734d8 非 CFF 但键非静态字面量（未还原）。

## 5. 运行期取证（阶段二 task-4）

报告：`docs/DYNAMIC_20261021.md`（D-01..D-10 已证、C-01..C-08 未解）；证据：`dynamic/runs/*`（7 轮成功 probe 事件流）、`dynamic/evidence/runtime_config_table.{hex,md}`、`dynamic/device_ms_files/`（24 配置文件 + MANIFEST）。

- **注入通道已证**：TTNetworkManager request filter 链（不是 ObjC TTHttpTaskChromium、不是 securityFactorBlock）；3 个 request filter 依次拿同一 C++ request 对象，MSSDK filter（CFF 安装器注册的 invoke 0x10cdb9218）原地改写并返回同一指针；`setEnableReqFilter:` 被调 4 次全为 1。
- **x-medusa/x-helios 运行期存在**：匿名 rw- 堆「签名头配置表」：`%s | X-Gorgon | X-Khronos | %u | sign_key | common_key | X-Cylons | X-Medusa | %u-%s-%s | X-Helios | iOS` + 8×32-hex(16B) key 材料 + 0xff 哨兵；每请求出现小写头名+值（x-helios 48 字符、x-ladon="AAAAAA=="、x-argus=4B，且 x-medusa 前 4B==x-argus 4B）。
- 静态候选运行期角色修正：0x10d30c508 = 按 bypass 配置**清理 35 个签名头**（149 次/55s，非写入）；0x10d10d260 = x-ss-stub 单头 setter（0 调用）；TTHttpTaskChromium 三方法启动 75s 0 调用；getFeatureHash/getReportRaw/0x10cd7e690 启动窗口 0 调用。
- 设备配置导出：`tt_net_config.config`(1942B)、`.iphonems/mssdk/ml/*`(21 文件) 等 24 个文件，只读导出；`.mss_64750e04…`(992B=31×16B hex key) 与运行期表 tail 0/31 匹配 → key 来源另路。
- 通道观察：7 轮 probe 均为单次 spawn，会话结束 App 进程退出（无 .ips/无 jetsam，判为通道行为，无注入检测/秒退）。

## 6. 未解与下一步（如实）

- C-01 X-Medusa/X-Helios 头名的客户端构造方式（静态字面量/立即数/两种加密形态均未命中，运行期表已定位但名字写入点未抓）
- C-02 MSSDK filter 0x10cdb9218 内部写头逻辑（需 dump C++ header 容器或静态逆 CFF 体找 set-header helper）
- C-05 运行期表 tail key 来源；C-06 getFeatureHash 触发条件；C-07 0x10d10d260 触发条件
- C-08 TicketGuard 运行期对拍未做（静态入口清单已给：HOOK_TARGETS_DYNAMIC.md 第 3 组）
- U-01..U-10（STATIC §8）：MSSDK dict→HTTP 合并点、media_v2 路径常量、BDTG 头样式是否服务端驱动、Swift 请求发送层完整调用图等
- 4KiB FairPlay 页与 QUIC/UDP 媒体密文不在本次分析范围

## 7. 交付物索引

| 目录/文件 | 内容 |
| --- | --- |
| `ipa/SchubertAppStore`、`ipa/frameworks/`、`ipa/app_bundle_res.tar` | 拉取样本（hash 校验） |
| `capture/soda_20261021_203216/` | 抓包原始证据（events/streams） |
| `artifacts/parse_20261021_203713/`、`artifacts/like_chain_20261021_203718/` | 全量 flows 与点赞链 |
| `binary_analysis/`、`headers/` | 静态解析数据、MSSDK/TicketGuard/TTNet 边界、dynamic hook 清单 |
| `devirt/`、`scripts/vm_*.py` | VM 证伪、字符串解密、CFF 还原、调用图、unicorn replay |
| `dynamic/`、`scripts/dyn_*` | 运行期 hook、runtime_config_table、设备配置导出、7 轮 probe 证据 |
| `docs/*.md` | 本总记录 + 8 份分报告（IPA/STATIC/VM/VM_CFF/STATIC_CONFIG/DYNAMIC/LIKE_CHAIN/CAPTURE_SESSION） |

## 8. 边界

- 全程未改设备系统代理/不重装/不 respring；运行期只做最小 hook；未自动化点击业务按钮（点赞由用户操作，抓包段已覆盖）。
- App 会话按单次 spawn 使用，每轮结束进程退出，未做反检测规避以外的修改。
- 本记录中的"未解"均为如实标注，不把假设写成结论。
