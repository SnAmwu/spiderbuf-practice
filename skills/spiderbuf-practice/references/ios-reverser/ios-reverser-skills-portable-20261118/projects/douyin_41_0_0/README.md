# 抖音 iOS 41.0.0 —— 冷启动设备注册链（静态 + 动态）

| 项 | 值 |
|---|---|
| App | 抖音（Aweme） |
| Bundle ID | `com.ss.iphone.ugc.Aweme` |
| CFBundleShortVersionString | **41.0.0** |
| CFBundleVersion | **410017** |
| 设备 | iPhone 7 Plus（`iPhone9,4`）/ iOS 15.8.8（19H422）/ UDID `RETIRED_DEVICE_UDID` |
| 越狱 | palera1n rootless（`/var/jb`） |
| 工具链 | Frida 17.15.3（项目 `.venv`）+ 魔改 agent `coreservd` 127.0.0.1:27045；pymobiledevice3；hpack；lief 0.17.6；capstone 5.0.7 |
| 取证日期 | 2026-11-16（Asia/Shanghai） |

任务：清理抖音 keychain + 全部缓存 → 冷启动首装；并行（1）IPA/二进制静态分析（设备注册/风控/签名/白盒/谱系）与（2）魔改 frida-server hook 冷启动注册全链（传输层 + 网络层请求/响应）。

## 结论速览

1. **注册请求**：隐私同意后 `POST https://klink.amemv.com/service/2/device_register/?device_id=&is_activated=0&aid=1128&tt_data=a&…`，HTTP/2，body = tc 加密容器（1414B），响应 JSON 返回 `device_id/install_id/device_token/klink_edi/eii/egdi/dtrait_*`。
2. **注册 body 明文已取到**：`magic_tag:"ss_app_log"` + `header`（45 字段，含 IDFV、cdid、egdi、指纹字段）；链 = JSON → gzip → tc。
3. **tc 容器结构 + 算法已完整闭环（静态还原 + 动态 oracle 双向验证）**：`6B "74 63 05 10 00 00" + 32B nonce + AES-128-CBC(PKCS7)(SHA-512(plain)64B‖plain)`，总长 `38+ceil16(64+len)`（27+9 个实测容器全对）；`key1/key2 = SHA-512( SHA-512(nonce) ‖ X )[0:32]`，X=64B 静态常量 @`__TEXT,__const 0x2A61D9F0`；nonce = `srand(time(NULL))` 后 32× libc `rand()`。**纯 python 可离线复现/解密**（`scripts/static_b_tc_offline.py`）；动态 KDF 探针 8/8、15/15 三元组与静态公式逐字节一致，15/15 容器用动态 key 解密成功（含注册 1462B→1350B gzip 明文）。
4. **双清不重置设备身份**：三次 keychain+容器双清后 `device_id=234668571821418`、`install_id=2803134721164048`、`new_user=0` 恒定；而 `cdid`/`egdi`/`AWEClientDeviceID` 每次都新 → 服务端用稳定指纹（IDFV/MSSDK 等）映射设备档；`TTInstall` 静态上不用 keychain（本地落 `ttinstall_ids.plist`）。
5. **签名头**：`x-gorgon`/`x-helios`/`x-medusa`/`x-argus`/`x-ladon`/`x-khronos`/`x-ss-stub`/`x-tt-trace-id` + BD Ticket Guard（HMAC 32B 内容签名 + 双向证书）；`x-argus`/`x-ladon` 首装为 4B 小值/占位；`x-helios`/`x-medusa` 在 AwemeCore 静态字符串 0 命中（运行时生成，生成函数收口中）。
6. **isecgm ≠ 签名壳**：mbedTLS 2.1.12 fork 的国密库（SM2/3/4），给 CJPay 用；无 VM/无白盒/无反调试；tc 不经 isecgm。
7. **注册是每次冷启动的动作**：三次首装 + 两次已注册态冷启动都调用 `device_register`（空 did → 首装发号；有 did → 续期换发）。已注册态 body 45 → **49 字段**（新增 `device_id/install_id/device_init_time/disk_mount_id`），`is_activated` 始终 0（未做激活实验）。
8. **凭证轮换闭环（逐字节实测）**：响应 `klink_egdi` → 下次冷启动 keychain `kKlinkEgdiStorageKey` 一致；响应 `device_token` → 下次冷启动请求头 `x-tt-dt` 一致（`x-tt-dt` = body `device_token`，首装为空不发）。

## 目录

```
projects/douyin_41_0_0/
├── ipa/app_bundle/        # 已解密工件：Aweme_stub(276KB, stub) / AwemeCore(989MB, 真实代码, cryptid=0)
│                          #                boringssl / isecgm / nativeserver
├── headers/               # objc_classes.tsv(134,865 类) / objc_methods.txt(207万行) + static_a 索引
├── binary_analysis/       # static_a_* / static_b_* 结构化结果（layout、xref、tc 反汇编证据等）
├── hooks/                 # ssl_capture.js / body_capture.js / kc_dump.js / tap_probe.js / tc_plaintext_hook.js
├── scripts/               # 抓包、清态、解析、时间轴、body/tc 提取、静态辅助（见下）
├── capture/               # 原始抓包 jsonl（prewipe/fresh1/2/3 + kc + body）
├── artifacts/             # 解析结果、flows json、注册明文/响应、tc 样本、keychain 预清取证
└── docs/                  # 静态 A/B/C 报告 + 动态注册链/ tc 容器文档
```

### 文档

| 文件 | 内容 |
|---|---|
| `docs/dynamic_register_chain.md` | **动态主线**：观察覆盖、清态配方、首装时间轴、注册请求/响应全量、body 明文（首装 45 / 已注册 49 字段）、参数谱系表（①②③）、keychain 三态+生命周期闭环、已注册态冷启动对照、MSSDK 指纹链、ticket guard、未解清单 |
| `docs/dynamic_tc_container.md` | tc 容器结构（动态硬验证 + 静态还原对照）、**KDF 公式与 X 常量、nonce 来源、离线复现/解密配方**、动态×静态交叉验证、样本文件 |
| `docs/static_a_register_chain.md` | 静态 A：`TTInstallIDManager` 注册链、请求构造/body 组装/响应处理 block、持久化、URL 来源、参数表逐字段 ①②③ |
| `docs/static_a_network_stack.md` | 静态 A：TTNet（Cronet/MDLv2/TTQuicHe）、boringssl、签名头名表构造器 |
| `docs/static_b_isecgm.md` | 静态 B：isecgm 全貌（mbedTLS fork、国密 API、AES 表运行时生成、无 VM） |
| `docs/static_b_signature_core.md` | 静态 B：tc 容器全链还原（0x12D21984→…→AES-CBC/KDF）、头名表、x-helios/x-medusa 缺口 |
| `docs/static_c_app_layers.md` | 静态 C：ObjC 全量索引、隐私门控、keychain 调用点、App Attest/BDTG、TTInstall 判定逻辑 |

### 关键脚本

| 脚本 | 用途 |
|---|---|
| `scripts/frida_conn.py` | 连接魔改 agent（127.0.0.1:27045，tidevice relay 自动拉起） |
| `scripts/capture.py` | spawn 冷启动抓包：`capture.py <秒> [--kc] [--body] --tag=NAME` |
| `scripts/kc_clean.py` | 进程内 SecItemDelete：清 keychain 三 class（App 身份执行，可 `--dry`） |
| `scripts/kc_snap.py` | attach 运行中进程 dump keychain 明文（不 spawn） |
| `scripts/tap.py` | 自动点首装隐私「同意」（ObjC runtime 遍历 + sendActions） |
| `scripts/parse_flows.py` | jsonl → 完整请求/响应 flows（h2 HEADERS/DATA+HPACK、h1 chunked）；`<jsonl> [out.json]` |
| `scripts/timeline.py` | 按 t_req 出时间轴 |
| `scripts/show_flow.py` | 按 host/path 过滤打印 flow（headers/body/hex） |
| `scripts/body_scan.py` / `body_extract.py` / `register_body_extract.py` | body hook 事件 → tc/gzip 链回溯 → 注册明文体 |
| `scripts/reg_body_scan.py` | 扫 body jsonl 取注册明文（自动 gunzip；`_b64` 是 base64）；`--dump` 落盘 |
| `scripts/save_tc_pair.py` | 从 body jsonl 提取"注册链"四段样本（明文/gzip/tc 入参/tc 容器）+ 长度公式校验 |
| `scripts/tc_verify.py` | 校验 tc 容器头/长度公式（对 body jsonl） |
| `scripts/save_tc_sample.py` | 导出 tc 二进制样本到 `artifacts/tc_fresh3/` |
| `scripts/kdf_probe.py` | spawn + hook KDF 解释器（AwemeCore+0x12D22968），抓 nonce→key1/key2 三元组 |
| `scripts/kdf_crosscheck.py` | 动态三元组 × `static_b_tc_offline.kdf()` 逐字节交叉验证；`--body` 用动态 key 解容器 |
| `scripts/str_scan.py` | spawn 后在全部已加载模块扫字符串（定位 x-helios/x-medusa 生产模块；结果：0 命中） |
| `scripts/static_b_tc_offline.py` | **tc 离线复现器**：`--verify` / `--nonce/--plain/--out` 生成容器 / `--parse` 解容器 |
| `scripts/flow_extract.py` | flows → 注册链关键 flow 子集 |
| `scripts/static_*.py` | 静态队友可复跑脚本（AwemeCore/isecgm 解析、tc 反汇编、xref 等） |

## 复现

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus
# 1) 清态（root SSH 或 MCP ios_ssh）：
#    python projects\douyin_41_0_0\scripts\kc_clean.py
#    killall -9 Aweme
#    find <container> -mindepth 1 ! -name '.com.apple.mobile_container_manager.metadata.plist' -exec rm -rf {} +
#    find <group>     -mindepth 1 ! -name '.com.apple.mobile_container_manager.metadata.plist' -exec rm -rf {} +
#    killall -9 cfprefsd
# 2) 抓包（420s，含 keychain 与 body 明文）
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\capture.py 420 --kc --body --tag=fresh4
# 3) ~32s 后点隐私同意（另一终端）
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\tap.py
# 4) 解析 + 出时间轴 + 取注册明文体 + 校验 tc
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\parse_flows.py projects\douyin_41_0_0\capture\douyin_fresh4_*.jsonl projects\douyin_41_0_0\artifacts\flows_fresh4.json
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\timeline.py projects\douyin_41_0_0\artifacts\flows_fresh4.json --filter device_register
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\body_scan.py
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\tc_verify.py projects\douyin_41_0_0\capture\douyin_body_fresh4_*.jsonl
# 5) 已注册态对照（不清态，直接冷启动；验证"每次冷启动都注册"+凭证轮换）
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\capture.py 90 --kc --body --tag=postreg3
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\reg_body_scan.py projects\douyin_41_0_0\capture\douyin_body_postreg3_*.jsonl --dump projects\douyin_41_0_0\artifacts\register_body_postreg3.bin
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\save_tc_pair.py projects\douyin_41_0_0\capture\douyin_body_postreg3_*.jsonl projects\douyin_41_0_0\artifacts\tc_postreg3
```

设备命令注意：只连 27045（魔改 agent），禁 `get_usb_device()`/27042；设备 zsh 无 awk/python3/sqlite3/gzip，容器定位用 `grep -la <bundle-id> <container>/.com.apple.mobile_container_manager.metadata.plist`。

## 证据与边界

- 原始证据保持不可变：`capture/*.jsonl`（抓包）、`artifacts/keychain_prewipe/`（清前 keychain db+wal+shm）、`artifacts/aweme_container_prewipe.tar` / `aweme_group_prewipe.tar`（清前容器）、`artifacts/prewipe_*`（prefs/server.json/mmkv）。
- 三次首装样本：fresh1/fresh2/fresh3（`device_id`/`install_id`/`new_user` 一致；cdid/egdi 每次新）；已注册态对照：postreg/postreg2/kcboot（15:03 短冷启动，keychain boot dump 用）；KDF oracle：kdf_20261116_151003（8 组三元组）+ kdfcombo（15 组三元组 + 15 容器），交叉验证证据 `artifacts/kdf_crosscheck.json`。
- 同请求同字节最多 3 次（本项目实际：prewipe 1 + fresh1/2/3 各 1 + 已注册态冷启动 3 次；均为不同冷启动的真实首请求，无重放）。
- 未解/UNCERTAIN 见各 docs 末尾；截至交付：tc 全链已闭环（KDF 公式+X 常量+nonce 来源；静态 byte-exact 2 样本 + 动态 8/8、15/15 交叉验证）；`x-tt-dt` 已证 = device_token（注入层在 TTNet 原生层）；**x-helios/x-medusa 生产模块未定位**（5 个二进制 + 853 个已加载模块内存扫描均 0 命中，头名疑运行时拼接）；签名头值生成函数（x-gorgon/x-argus/x-ladon/x-khronos）未定位；`phone_name` 散列来源、服务端设备映射机制未直证。
- App 已按用户要求清理并重建注册态（fresh3 结束时设备处于已注册 guest 状态，未登录）。

## 依赖（主机）

`.venv`：`frida==17.15.3`、`pymobiledevice3`、`hpack`、`lief==0.17.6`、`capstone==5.0.7`。IDA portable：`D:\BaiduNetdiskDownload\ida93sp1\portable_win`（如需交互式反编译；本项目主体用 python/lief/capstone）。

## 纯协议纯算 E2E 进展（2026-11-16 17:30，新目标 m01062）

> 新目标：不依赖真机/模拟器/浏览器、不依赖抓包中间态，纯算法客户端完成 feed/注册/互动 + 全量 hook 证据 + 传输层对齐。阶段状态见 `docs/e2e_status_20261116.md`。

| 新增文档 | 内容 |
|---|---|
| `docs/feed_pure_protocol.md` | **纯协议 feed e2e（已 200 + 数据解析）**：请求构造、纯算 6 头算法、可复现命令、边界 |
| `docs/e2e_status_20261116.md` | 目标①–⑤ 达成/未达成矩阵、证据位置、复现入口 |
| `docs/static_g2_tiktok_xfer.md` | TikTok 43.8.0 签名族迁移分析（gorgon/helios/medusa 公式谱系、可复用资产、VM 方法论） |
| `docs/static_h_gorgon_slot1.md` | （进行中）x-gorgon PT20 slot1 语义定位 |
| `docs/static_i_meta_headers.md` | （进行中）x-helios/x-medusa/x-argus 算法闭环 |

| 新增脚本 | 用途 |
|---|---|
| `scripts/g23_sign.py` | 纯算签名头生成 + `--verify` 对抓包 flows 逐字节自检 |
| `scripts/feed_fetch.py` / `feed_parse.py` | 纯协议拉 feed / 解析 protobuf（aweme_id/desc/create_time/music 等） |
| `scripts/pure_client.py` / `e2e_probe.py` | curl_cffi 纯协议客户端 / 纯算头替换 + ticket-guard 依赖 A/B |
| `scripts/static_b_tc_offline.py` | tc 容器离线 seal/open（含 KDF 与 X 常量） |
| `scripts/tg_pure.py` / `ec_hypo.py` | ticket-guard HMAC 纯算自检 / ECDH+HKDF 推导 |
| `scripts/full_capture.py` + `hooks/full_capture.js` | 全量不截断采集（SSL 明文/头/体/URL/tc 边界，raw bin + jsonl） |

已 e2e：**游客首页 feed 纯协议获取成功**（200、484KB protobuf、10 条 aweme 解析）。进行中：纯协议注册（新设备/新画像）、点赞/收藏/分享端点测绘。
- 2026-11-16 17:54 单命令 e2e 客户端 scripts/douyin_e2e_client.py --tag e2e1 跑通：纯算注册新设备（did 2134631715996400 / new_user=1）→ 纯算签名拉 feed 200/6 条 aweme；产物 artifacts/e2e_e2e1_*.json。
