# TikTok — iOS 逆向目标项目

## 目标
TikTok（国际版）iOS 端逆向分析，当前主线：请求签名（X-Gorgon / X-Ladon / X-Argus / X-Khronos）谱系拆解与纯算化。

> 与既有 `projects/awemels`（抖音系/aweme 生活服务样本）区分：本项目针对 TikTok 国际版，样本、hash、证据独立归档，不混用。

## 目标画像（已固定）
| 项 | 值 |
|---|---|
| Bundle ID | `com.zhiliaoapp.musically`（包名伪装 `swiftMetalIO.app`，可执行 `TikTok` 72KB stub） |
| 版本 / hash | 43.8.0 / build 438034；IPA SHA-256 `0c91da28…f5e26`，MusicallyCore SHA-256 `5873601b…0a05` |
| 加密 (cryptid) | cryptid=0 只说明这份重打包工件，不能当 FairPlay 验收。观察：`__BD_TEXT` 403MB 真实代码 CFF，`__LTC_DATA` VM 数据 |
| 网络栈 | 业务=cronet（MusicallyCore 内静态）；NSURLSession 路径走系统 libboringssl |
| 重打包 | tk-tools（wsyufu.cc 授权上报、内嵌 cycript/Reveal，注入层 libswiftMetalIODylib） |

## 现状 / 进度（2026-10-16 证据口径）

> **2026-10-16 设备切换**：活动设备换成 iPhone X / iOS 16.7.15 / palera1n（UDID `d40b43a0…`）。
> 魔改 frida（coreservd@27045）已在新机部署、SSH 免密已恢复、五处 MCP 配置与 checker 已同步（`PASS: 363 checks`）。
> 目标身份已核对：设备 MusicallyCore 与分析基线**逐字节同构**（仅签名段 5 字节/9,616B 差异）。
> 详细档案、attach 行为（后台挂起实例 attach 必失败，需先 `tidevice launch` 并等初始化跑完）与新增取证见 **`docs/NEWDEV_IPHONEX.md`**。

`docs/RECON_PROGRESS.md` 与 `docs/SIGNATURE_LINEAGE.md` 旧 §8 待办已过时。当前口径以本 README、`docs/NEWDEV_IPHONEX.md` 与 `docs/SIGNATURE_LINEAGE.md` 纠正后的 §4 / §5 / §8 为准。`delivery/` 是空目录，此处不链接交付包。

- [x] 项目骨架建立（2026-10-09）；样本固定（ipa/ + hash）
- [x] 入口/静态侦察（ios-recon）；装机与运行（AppSync + adhoc 重签；`docs/RECON_PROGRESS.md` 为当日快照）
- [x] 检测边界实测（CFNetwork IMP 换 / MC 内联钩 = 自杀；SSL 钩 / HWBP = 存活）
- [x] 签名 oracle 定位：`TTNetworkManager.addSecurityFactorBlock`（NSDictionary\* (^)(NSURL\*, NSDictionary\*)）
- [x] **X-Khronos ①纯算**（epoch 秒）
- [x] **X-Gorgon ①纯算（空 body）**：`scripts/tk_sign_pure.py`。2026-10-15 `scripts/verify_gorgon_pure.py` 对 `artifacts/oracle_pairs_20261009_193052.json` 为 8/8，全是空 body。有 body 分支仅有叙述 a28984d2，仓库无样本文件。
- [x] **e2e 只验收 follower/list 读接口**。r248（`artifacts/r248_e2e_reuse.json`）：原装与合成 Ladon 都是 HTTP 200 + `bd-tt-error-code: 0` + 379B；损毁 Ladon 仍 HTTP 200，但 Content-Length 0、Janus 转发，且没有 `bd-tt-error-code`。`Tt-Ticket-Guard-Result: 0` 在 R2 被拒时仍为 0，不能当验签通过。r272（`artifacts/r272_e2e_final_20261012_203306.json`）是纯算 Ladon + oracle 其余头，同构 379B 空列表。
- [x] **X-Ladon ①**：`scripts/tk_ladon_pure_final.py`。公式：`md5(r4_raw LE ‖ b"1233")` 拆 key/seed，LTC 逆块密钥流，`PLAIN = ascii(khronos)‖b"-466012054-1233"‖0x07×7`，再 XOR。2026-10-15 自测 24/24；`artifacts/r271_accept.json` 表外 3 个 r4（a7ddaf00 / 0768bb57 / 56779c78）h32 与 base64 均 match。`artifacts/tk_ladon_table.json` 只留互操作。
- [x] **SM3 压缩原语钉死（R259）**：核心 `0x260D5C54` = 标准 SM3 压缩（V+64B 原始块→LE 状态），离线重算 32/32 逐字一致；核心链 = install 常量（设备参数 599B SM3 链、SM3(sign_key)、M3 等）
- [x] **X-Argus：信封与给定会话材料的重装已复跑**。`scripts/tk_argus_pure_final.py` VERDICT ALL PASS（T2 旧 4/4、T3 新 18/18、holdout 3/3、T4 22/22、T5 pieces⊕state 195/195）。缺 pieces/head8/tail 时脚本拒绝造 token。从 (url, params, khronos) 独立生成未成立。`head8 = untransform(s2)[0:8]`，是 s2 尾部逆变换，不是从 rand 的生成式；`artifacts/vm_re/m1_runtime_closure/` 17 快照 / 10 会话 17/17 对上，不能写成可离线铸造 token。`wvar = LE(rand#2)[2:4]`。长度族 210/226/242B 由会话累积态决定，count 三档律已作废。

- [x] **★X-Argus 纯算链闭合（2026-10-17，R310-R345）**：`scripts/tk_argus_pure_v2.py` 全链（frame→SM3-keystream→fill_piece→T 环→s1 相位→s2→AES 信封）——已知 3/3 + **未见 holdout 3/3（644/644 逐字节）**。材料形态"①+材料"：frame(protobuf, 27% 静态可算)+head8/tail18/t0/P 等位材料；f3/f16 等逐签自由字段自造（e2e 接受性待验）。详见 `docs/GOAL_ARGUS_PURE.md` R333-R345。
- [x] **新机活体通道（2026-10-16，R310/R311）**：iPhone X 上 attach-only 活签名链路打通（`scripts/tk_live_sign.py`）。活 token 显示**新长度族**（raw 466/482B，pieces 427/443，仍 16 步长）；活机复核 ① 律 6/6（head2/wvar/rand3field）、`L=16-|X|` 外推到新值 1/13/16；**keystream 生产者活机逐字节钉死**（ARX 两级 SM3，输入 `sign_key‖LE32(rand#2)‖sign_key`，注意设备按 LE 字存、比较需逐 4 字节反转）；SM3 核心身份活证；装填逆对 300/300。**M2/M3 缺口已精确收敛为「帧的形态与装填输入映射」**（keystream/填装字节公式/S1 变换三环各自独立钉死；4 种候选映射全否、帧不在 ARX 缓冲邻域与签名线程栈内）。**M1/M2/M3/M4 仍未闭合**——详见 `docs/NEWDEV_IPHONEX.md` §5/§7。

未闭合（保持未知，不要写成已完成）：设备注册 16 面未做；登录 UI 未采纳（注入读回 ≠ 服务端入库）；App Attest / DeviceCheck / Secure Enclave 的服务端强制未知；X-Cylons 无金样本；Argus 从 URL 独立生成未成立（M1 head8 生成式 / M2 state / M3 帧会话域 / M4 tail X-Y 全开）。

> 证据分级：①=本地纯算（脚本自测或逐字节）；②=须会话材料，缺则拒绝造值。逐轮台账 `docs/VM_PROGRESS.md` 不覆盖本口径。谱系纠正见 `docs/SIGNATURE_LINEAGE.md` §4 / §5 / §8。

## 入口
- 原始/解密工件： `ipa/`（来源与 hash 分别保留，不混证据）
- 目标专属 Hook： `hooks/`；通用 Hook 用根 `hooks/`
- 签名/分析/RPC 代码： `scripts/`。Gorgon+Khronos：`scripts/tk_sign_pure.py`（空 body；有 body 无样本文件）。Ladon ①：`scripts/tk_ladon_pure_final.py`。Argus 给定材料重装：`scripts/tk_argus_pure_final.py`（不是从 URL 纯算）。`scripts/tk_sign_offline.py`、`scripts/tk_oracle_server.py`、`scripts/tk_argus_pure.py` 是更早实现。
- **活体取证（新机）**：`scripts/tk_live_sign.py`（attach-only 连签，env 驱动，R301 记录同构）、`scripts/tk_live_window_run.py` + `hooks/tk_live_window.js`（单签窗口转储）、`scripts/tk_live_scan.py`（签后内存扫描，注意：hex 串全扫过重，见 `docs/NEWDEV_IPHONEX.md` §4）、`scripts/tk_dev_auth_setup.py`（SSH 公钥恢复）。
- Ladon 表： `artifacts/tk_ladon_table.json` 只留互操作（构建 `scripts/tk_r250_table_build.py`）
- Mach-O 及 IDA 数据库： `binary_analysis/`（idalib 反编译产物在 `binary_analysis/ida_out/`）；jtool2/IDA 头文件结果： `headers/`
- 流量与日志： `capture/`；取证/测试产物： `artifacts/`
- 分析、进度与交接： `docs/`。**全项目状态总图（主线/已完成/卡点/待办/勿重复）见 `docs/STATUS_MAP.md`**；Argus 逐轮微观进展见 `docs/GOAL_ARGUS_PURE.md`（30 分钟自动化推进中）。现状口径以本 README 与 `docs/SIGNATURE_LINEAGE.md` 纠正后的 §4 / §5 / §8 为准。`VM_PROGRESS.md` 是逐轮台账；`RECON_PROGRESS.md` 是 2026-10-09 快照。二者的旧待办不覆盖上述口径。`delivery/` 当前为空，仓库里没有可转发的交付包。

## 依赖
- 主机：项目 `.venv` Frida **17.15.3**（禁全局 16.5.9）；设备入口 **coreservd@27045**，daemon `re.coreload.svc2`，禁 `get_usb_device()`、27042 与 `--set-default`。
- 设备：**iPhone X / iOS 16.7.15 / arm64 A11 / palera1n rootless**；完整 UDID `CHANGE_ME_REQUIRED`（2026-10-16 起；旧 iPhone 7 Plus / `RETIRED_DEVICE_UDID…` 已下线，历史结论仍有效）。设备档案、attach 行为与工具链重建见 `docs/NEWDEV_IPHONEX.md`。复用/新起 relay 先核完整 UDID 命中与监听 owner，新 relay 显式 `-u <完整UDID>`。
- 魔改 agent 无 ObjC bridge/裸 require，禁 `ObjC.classes`；纯原生 Interceptor/HWBP 或已知 selector 的 runtime C API 可用。
- SSH 首选 `ios_ssh`；备用 `ssh -i frida-mod/keys/id_ios root@127.0.0.1 -p 2222`（root 禁密码）。
- MCP：`ios-device`（`ios_diagnostics` 实时动作 1–15 秒、PCAP 1–100 包、不启动业务 App）、`ida-pro-mcp`（深度静态）。

## 用法
本地分析、设计不自动连接设备。确需运行期证据时：
1. 先完成可做的本地分析，固定版本/hash/目标能力与判官；
2. 按缺口选 Skill（入口静态 → ios-recon；FairPlay 区间 → ios-unpack；运行期/传输 → ios-dynamic；字段/密钥/业务链 → ios-protocol-signature）；
3. 补最窄运行证据，保存版本、身份、请求/事件关联、输入输出与观察盲区。

## 边界
- 保留现有进程、安装/注册、Keychain/密钥和 session；失败不自动 spawn、切前台、清状态、重装、换账号或修改网络/QUIC。`ios_frida` 默认 spawn 不覆盖该要求，需 attach 时显式选择。
- 同一请求同字节最多总计 3 次（含首次）；第三次同类失败停止同类线上实验，先离线差分再设计范围内对照；一次性 challenge/token 不重放。
- 不自行触发注册、登录或重装；新动作须有具体缺口、当前授权与影响/恢复条件。
- HTTP 200、SDK callback、结构解析或局部对拍均不能外推整条链；结论同时标证据类型与强度，未验证保留未知。

## 2026-10-28 瘦身

删除 250 个历史 harvest 采集目录（保留 h41/h48/h51/h53/h56 + v79h256–v79h262）、81 个 10-11 批 replay 快照、5 个重复 tar、`stock_signed2`/`stock_full` 重复解包树、`artifacts/stage`、`vm_re/MusicallyCore`、`farm_aawe`；`ipa/` 22G→4.1G，项目 42G→20.8G。原始 4 个 IPA、`stock_signed` 重签树、`binary_analysis/` IDA 库全部保留。
明细：`artifacts/_cleanup_20261028/manifest.tsv`；重建方式：`artifacts/_cleanup_20261028/README.md`。
