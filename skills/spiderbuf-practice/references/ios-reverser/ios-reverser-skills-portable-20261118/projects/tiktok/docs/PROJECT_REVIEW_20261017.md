# TikTok 项目全面梳理（2026-10-17 收官审计）

> 审计时间：2026-10-17 23:40（Asia/Shanghai）。方式：**只读审计 + 本地离线验收复跑**；
> 未连接设备、未 spawn/attach、未修改任何样本、脚本或交付物。本文件是现状索引与问题清单，
> **不改写** `README.md` / `docs/STATUS_MAP.md` 的既有口径——二者的过期点在第 5 节逐条列出，待人工确认后再改。
> 真机核验后的最新主线与状态见 **`docs/MAINLINE_20261017.md`**（2026-10-17 23:50，含 lane-B/纯算复证）。

## 0. 一页结论

1. **签名四件套：3 个真纯算 + 1 个"算法闭合、材料未闭合"**。X-Khronos / X-Gorgon（空 body）/ X-Ladon 均为 ①，且纯算 G/L/K 已被真实服务端接受（R349 R2）；X-Argus v2 全链对 450B 帧族逐字节 6/6 + 未见 holdout 3/3（644/644），但**必须带 ~470B 同会话材料**，不能由需求给定的 `device_info+cookies` 推导。
2. **方言分叉是交付的最大隐性缺口**：需求原文 2 条 `x-argus` 样本是 **304 / 280 字符（226B / 210B）**旧族（参考判官 2 条亦为 304 字符），交付链 `tk_argus_pure_v2.py` 只吃 **450B 帧 → 644 字符**新族，且交付 RPC 层对非 450B 帧直接报错（`tk_material_rpc.py:61`；v2 本身按 `len(frame)` 泛化）。两者不互通，交付 README 未写这一条。
3. **10-17 晚间发生组件版本漂移**：设备签名组件从 `v05.02.03-ov-iOS` 变为 `-iOSH`，fill/keystream/环常量随之改变，旧 450B 链对当前设备产出的 token **失效**（R367–R369 三层证据闭环）。交付物（14:13 打包）早于该发现，因此"5/5 PASS"只证明**离线复现**，不证明**当前可在线使用**。
4. **设备注册线（R350–R371）是未进 README 的第二主线**：已把单发/全系序列重放做到"与真机响应字节级对等"（同为 `device_id:0`），tc-data oracle、zstd、5/8 哈希配方已落地；卡点是 TikTok 的身份授予策略与 `-iOSH` 组件的 fill 常量，不是协议缺口。
5. **治理债两项**：入口文档停在 R347（README）/ R320（STATUS_MAP），R348–R371 只存在于 `GOAL_ARGUS_PURE.md`；`account.json` 明文账密 + 18 份含真实会话 cookie 的文件 + 交付样本携带真实 cookie。

---

## 1. 项目是什么

**需求原点**（`artifacts/tiktok需求.MD`，50 行）：给定 `device_info` + `cookies`，离线产出 `x-gorgon` / `x-ladon` / `x-argus`；附 2 条真实样本（follower/list 读、commit/follow 写）+ 2 条参考判官（`fans_url.json` / `send_message.json`）。

| 主线 | 轮次 | 目标 | 现状 |
|---|---|---|---|
| **A. 签名谱系纯算化** | R1–R347 | 四件套从请求输入离线生成 | G/L/K ①；Argus ①+材料；450B 族闭合，210B 族（lane-B）未闭 |
| **B. 设备注册 / 虚拟身份** | R350–R371 | 协议化生成"新设备身份"，四层闭合（传输 / 网络 / 画像 / 零真机） | 与真机同响应（did=0）；tc oracle 可用；身份授予策略未知；零真机加密未闭 |
| 支线 | R280–R307 | 账号注入、登录链、VM/IDA 静态、X-Cylons 判型 | 均已归档为死路或未采纳；登录门 hook 待做（R371 用户需求） |

设备：iPhone X / iOS 16.7.15 / palera1n rootless，UDID `d40b43a0…`（`docs/NEWDEV_IPHONEX.md`）。**R371 已记录设备夜停**（coreservd 累计 9 次卡死、App 当日 2 次 `cpu_resource` 强杀）。

---

## 2. 资产清点

### 2.1 顶层（约 35 GB，57k+ 文件）

| 目录/文件 | 文件数 | 体积 | 内容 | 判断 |
|---|---:|---:|---|---|
| `artifacts/` | 39,891 | 18.8 GB | 采集、回放快照、材料、截图、harvest | 主体资产，含大量历史中间件 |
| `ipa/` | 15,975 | 8.6 GB | 4 个 IPA + 5 个 tar + 6 棵解包树 | 4 个 IPA 的 hash 互异（真工件）；解包树有重复 |
| `binary_analysis/` | 243 | 7.2 GB | `MusicallyCore.id0`(5.3G) + `_dbbak` id1(2.0G) + 核心二进制 | IDA 库 id1 为 0 字节，**库是坏的**，靠备份 id1 才能修复 |
| `delivery/` | 56 | 4.7 MB | 2 个 zip + `pkg/` + `rpc/` + `tiktok_rpc_sdk_v1.0/` | 可用，但见 §4 问题 |
| `scripts/` | 513 | 3.3 MB | 512 py / 53,243 行 | 330 个 `tk_r###_*` 单轮脚本 |
| `hooks/` | 257 | 1.1 MB | 全 JS | 26 个 `tk_live_*`；25 个含硬编码 JIT 地址 |
| `docs/` | 251 | 1.7 MB | 234 md / 15,570 行 | 225 篇 `ARGUS_*.md` |
| `capture/`、`headers/` | 0 | 0 | 空 | README 仍声称它们有内容 |
| `account.json` | 1 | 5.4 KB | 账号、明文密码、cookie、device JSON | **敏感，见 §6** |

### 2.2 体积构成（可回收项）

| 块 | 体积 | 说明 |
|---|---:|---|
| `artifacts/harvest_*` ×261 | **11.3 GB** | 每轮一份 `.tkd/`：10.8 GB `.bin` 页转储 + 0.47 GB log；`tokens_all` 合计 86,614 |
| `artifacts/replay_*` / `full_snap_*` ×100 | 4.2 GB | unicorn 回放快照（历史态） |
| `ipa/` 内 5 个 tar | 3.3 GB | 与解包树内容重复 |
| `binary_analysis` IDA | 7.2 GB | id0 5.3G + 备份 id1 2.0G |
| `artifacts/stage` | 0.67 GB | 已安装 App 的整树副本 |
| `artifacts/account_inject` | 0.32 GB | 122 张截图（63 张唯一，重复 0.12 GB） |
| `artifacts/farm_aawe` | 0.14 GB | AAWEBootChecker 的 IDA 库（支线） |

### 2.3 实测重复（SHA-256 前 16 位）

| 重复项 | hash | 单份 | 可回收 |
|---|---|---|---|
| `MusicallyCore` ×3（binary_analysis / artifacts/vm_re / artifacts/stage） | `5873601BEAFF7640` | 520.3 MB | **1.02 GB** |
| `TikTokCore`（stock_signed / stock_signed2） | `14E1D6C5F724C6D8` | 517.7 MB | 0.51 GB |
| `TikTokCore`（stock_full / Ame4380_extract） | `2E70EFAA5A196079` | 526.7 MB | 0.51 GB |
| `account_inject` PNG（122 → 63 唯一） | — | 3.7 MB/张 | 0.12 GB |
| 0 字节文件 | — | — | 160 个（artifacts 113、binary_analysis 2） |

### 2.4 代码与文档规模

- `scripts/`：512 py，**330 个单轮脚本**（`tk_r\d+`），278 个引用 frida/设备，346 个带 `__main__`；另有 61 个 `.pyc` 在 `scripts/__pycache__/`。
- `hooks/`：257 js，26 个 `tk_live_*`；25 个含 `0x12xxxxxxx` 硬编码地址，只有 4 个提到重定位。
- `docs/`：234 md；其中 **225 篇 `ARGUS_*.md`**（823 KB，全部生成于 10-15/10-16），只有 1 篇被顶层文档引用（`ARGUS_ANALYSIS.md`）；其余 224 篇无入口，只能按文件名检索。
- 顶层真源 6 篇：README(71) / STATUS_MAP(72) / GOAL(437) / SIGNATURE_LINEAGE(298) / NEWDEV(243) / VM_PROGRESS(1,718)。

---

## 3. 技术状态

| 组件 | 结论 | 关键证据 | 在线可用 | 边界 |
|---|---|---|---|---|
| X-Khronos | ① | epoch 秒，活机一致 | ✅ | — |
| X-Gorgon | ① | 空 body 8/8；有 body 1/1（需求 POST 样本） | ✅ 纯算（R349 R2） | body 样本仅 1 条；VER4 `21030205/21090304`、pad `00/80` 按构建参数化 |
| X-Ladon | ① | 24/24 + 表外 r4 3/3 + e2e 200/errcode 0 | ✅ 纯算 | r4 自选；LTC 定制 AES 全链 |
| X-Argus（450B 族） | **①+材料** | 已知 3/3 + fresh holdout 3/3（644/644） | ❌ 纯生成被拒（会话材料绑定）；oracle 活签通过 | 材料 ≈470B；f3/f10/f15/f16/t0/P/s1_last/r3tail4 自由；head8/tail18 生成式未闭 |
| X-Argus（210/226B 族） | ②→重装 | `tk_argus_pure_final.py` 22/22 等 | 未验 | **需求给的 2 条样本属此族** |
| 设备注册 | 协议复刻 | register/dsign/applog 全序列 200，`device_id:0` 与真机响应逐字节同型 | 部分 | 身份授予策略 + `-iOSH` 组件；tc-data 滚动状态机未闭 |
| 传输层 | 侦察完成 | 内嵌 boringssl 558 导出、h2 HPACK 离线解码、89 握手/100s | 未复刻 | ClientHello/JA3 基线未做；出口=商业代理 IP |

**e2e 台账**：读 `follower/list` 200 + `bd-tt-error-code:0`（oracle Argus）；纯 G/L/K + oracle Argus 过；纯算 Argus 0B 被静默拒。写 `commit/follow` **已打通**（errcode=0/224B，R349 W1）；`message/send` 被 Janus 拒（判官样本属另一构建会话）。

**当前卡点（按证据强度）**：
1. `-iOSH` 组件的 fill/keystream/环常量未重导（R369：s1=173 与 180B 帧所有结构组合代数一致性全空；f8 版本串多一个 `H`）。
2. 450/397/180 三种写入形状未参数化（R367：k=397 时 R 写入仅 2020 vs 450 形状 2282）。
3. Argus 会话材料绑定机制（f16/head8 疑逐窗轮换）未定性。
4. 需求方言（210/226B）链路未与需求样本对拍。

---

## 4. 交付包与验收

| 交付物 | 大小 | SHA-256(前 24) | 状态 |
|---|---:|---|---|
| `delivery/tiktok_signature_sdk_v1.1_20261017.zip` | 243.1 KB / 26 项 | `83535B09B03036C74F3814A5` | 与 `delivery/pkg/` 逐文件一致 |
| `delivery/tiktok_rpc_sdk_v1.0_20261017.zip` | 86.3 KB / 15 项 | `BB6FC23F2E0029BB6D058696` | 与 `delivery/tiktok_rpc_sdk_v1.0/` **不一致**（materials.json 不同） |

**本地复跑（本次实测，离线，`.venv` Python 3.13.5）**：`delivery/pkg/verify_all.py` → **5/5 PASS**
（Gorgon 8/8、Ladon 24/24、Argus 已知 3/3、未见 holdout 3/3、三件套组装）。结论：**离线复现能力真实可复跑**。

**交付包的 4 个问题**：
1. **混合会话材料**：`delivery/tiktok_rpc_sdk_v1.0/materials.json` 自带 note——"frame_template=上午会话缓存(450B)；head8/tail18/r3tail4=21:13 新抽；当前 App 形状 k=397"。这是 R367 的**诊断态**，不是可用材料；目录版与 zip 版材料不同。
2. **版本口径**：zip 名 `v1.1`，包内 `DELIVERY_README.md` / `交付报告.md` 均写 `v1.0`；R348 记录 v1.0/36 文件，实际 zip 26 项。
3. **方言未声明**：交付链只覆盖 644 字符族，甲方样本 304/280 字符不在覆盖范围，README 未写。
4. **真实凭据随包**：`samples/*.json` 携带完整 Cookie（含 `sessionid`，1,755 字符）。

---

## 5. 口径矛盾清单（入口文档 vs 最新证据）

| # | 文档:行 | 旧说法 | 实际（证据） | 影响 |
|---|---|---|---|---|
| 1 | `README.md:24`、`:52` | "`delivery/` 是空目录，没有可转发交付包" | 2 个 zip + 4 个目录 / 56 文件（R348/R352） | 读者会重做交付 |
| 2 | `README.md:31` | Gorgon 有 body 分支"仅有叙述，仓库无样本文件" | 需求 POST 样本 1/1 MATCH（`REQUIREMENT_INTERFACE_AUDIT.md:21`） | 低估已完成度 |
| 3 | `README.md:37`、`:40` | "Argus 纯算链闭合" + "从 URL 独立生成未成立" 并列 | 实为 **①+材料**；且 `-iOSH` 后旧链失效（`GOAL:414-421`） | 交付预期错位 |
| 4 | `docs/STATUS_MAP.md:44-50` | 卡点=Argus 装填构造式；"当前 pid 18823" | R333 起装填已解，真正卡点是方言/版本漂移（R367-R369） | 指引错误方向 |
| 5 | `docs/STATUS_MAP.md:60` | "`delivery/` 目前为空" | 同上 | 同上 |
| 6 | `docs/STATUS_MAP.md:13-14` | 两个写接口"从未 e2e" | `commit/follow` 已过（`GOAL:265`） | 低估已完成度 |
| 7 | `docs/NEWDEV_IPHONEX.md:128-139`（§7.4）、`:141-158`（§7.5） | 装填输入=query 串；pieces=f(query,rand2) 很可能成立 | R330/R333 证明输入是逐签高熵 protobuf 帧，query 只是帧内字段 | 已废弃假设未标记 |
| 8 | `docs/SIGNATURE_LINEAGE.md:76-78` vs `:150-157`（§8） | §4b 写"闭合"，§8 写"独立生成未成立" | 两者需并列标注为"①+材料" | 同一文档自相矛盾 |
| 9 | `delivery/pkg/docs/交付报告.md:5` | "四件套全部实现离线纯算化" | Argus 是 ①+材料，且在线被拒 | 对甲方表述过强 |
| 10 | `delivery/pkg/DELIVERY_README.md:13` | Argus "①+材料 全链"（正确）但未提版本漂移/方言 | R369 已证 `-iOSH` 失效 | 交付边界不足 |
| 11 | `docs/NEWDEV_IPHONEX.md` 结构 | §7.10 在 §7.4 之前、§6 在 §7.9 之后 | 章节乱序 | 阅读成本 |
| 12 | `README.md:45-52` | `headers/` 有 jtool2/IDA 结果、`capture/` 有流量日志 | **两目录均为空**；材料实际在 `artifacts/` | 入口失效 |

> 结论：**当前唯一完整覆盖到 R371 的文档只有 `docs/GOAL_ARGUS_PURE.md`（437 行）**，但它自我定位为"可删除的目标台账"。项目缺少一份 R348 之后的顶层状态文。

---

## 6. 风险与隐患

| 级别 | 项 | 事实 | 建议 |
|---|---|---|---|
| **P0** | 明文凭据 | `account.json` 含 `name_pwd` / `email_pwd` 明文、完整 cookies、`xTtToken`；18 个文件含 `sessionid/msToken/odin_tt`；交付样本带真实 Cookie | 轮换密码与 session；`account.json` 移出项目/加密；交付样本脱敏为 `IGNORE` |
| **P0** | 交付物不可直接复用 | 目录版 RPC 材料为混合会话诊断态；zip 与目录不一致 | 重建 v1.2 包 + `MANIFEST.sha256`；删除目录版旧材料 |
| **P1** | 设备侧停摆 | coreservd 9 次卡死、App 2 次 `cpu_resource` 强杀、`periodic_frida_check score:100` 遥测 | 按 R371 让设备静置；恢复前先 SSH-only 健康检查 |
| **P1** | IDA 库损坏 | `MusicallyCore.id0` 5.3 GB + `id1` 0 字节；备份 `_dbbak_20261013/MusicallyCore.id1` 2.0 GB | 用备份 id1 重建 `.i64`（R371 已挂起） |
| **P1** | 无版本控制 | 项目无 `.git`；35 GB 无法 diff/回滚 | 至少给 `docs/`、`scripts/`、`hooks/`、`delivery/` 建独立 git 或定期快照 |
| **P2** | 体积失控 | 11.3 GB harvest、4.2 GB 回放、3.3 GB tar、1.02 GB 重复 core | 见 §7 清理表 |
| **P2** | 供应链 | 目标包为第三方重打包（tk-tools/wsyufu），注入 cycript/Reveal，启动上报授权 | 已在文档记录；交付不依赖该包 |
| **P2** | 无效文件 | 160 个 0 字节文件、`__pycache__` 混入 `delivery/pkg/scripts`、空目录 | 清理并加 `.gitignore` 类规则 |

---

## 7. 建议（按优先级）

### P0 — 先让"口径"可信
1. **重写 `README.md` 的状态段**（17–40 行）到 R371：补 `delivery/` 实际内容、Argus "①+材料/两方言/`-iOSH` 失效"、设备注册主线、R348–R371 索引；删 24/52 行"空目录"。
2. **`STATUS_MAP.md` 降级为历史快照**（标题加"冻结于 R320"），或按 §5 表格逐条重写；删除 "pid 18823" 这类运行时状态。
3. **交付边界三句话**写进 `DELIVERY_README.md` 与 `交付报告.md`：450B 方言、会话材料绑定、`-iOSH` 后需重新标定；甲方 304/280 字符样本不在覆盖范围。
4. **凭据处置**：轮换 + 移出 + 样本脱敏（见 §6）。

### P1 — 让资产可用
5. **文档归档**：`docs/archive/argus/` 收纳 225 篇 `ARGUS_*.md`，自动生成 `INDEX.md`（文件名 / 日期 / 一句话结论 / 被引次数）；`docs/vm/` 与 `artifacts/vm_re/` 在 README 里补入口，并标注"VM 认识截至 R344，R331–R344 的 SIGN_KEY 混合器/T 环结论优先"。
6. **存储瘦身**（建议先出清单再动，保留 hash 证据）：

| 动作 | 对象 | 预计回收 |
|---|---|---:|
| 去重 | 3 份 `MusicallyCore` 保留 `binary_analysis/` 一份 + hash 清单 | 1.02 GB |
| 去重 | `stock_signed2` 或 `stock_signed` 其一；`Ame4380_extract` 或 `stock_full` 其一 | 1.02 GB |
| 冷存/裁剪 | 261 个 `harvest_*`（保留被文档引用的 h41/h48/h51/h53/h56/v79*，其余打包） | ≤11.3 GB |
| 冷存 | 100 个 `replay_*` / `full_snap_*` | 4.2 GB |
| 冷存 | `ipa/` 5 个 tar（解包树已验证可读） | 3.3 GB |
| 清理 | 160 个 0 字节文件 + 59 张重复截图 + `__pycache__` | 0.12 GB |

7. **IDA 库修复**：`id0 + _dbbak id1 → .i64`，预计缩到 1–2 GB（R371 已规划）。
8. **交付重建**：以 `pkg/` 为唯一源，生成 v1.2 zip + `MANIFEST.sha256`，目录版与 zip 用同一份材料；删除 `rpc/materials.json` 诊断态。

### P2 — 工程化
9. `requirements.txt` 补 `capstone`、`unicorn`、`numpy`、`pycryptodome`、`lief`（当前 `.venv` 实装 5.0.9/2.1.4/2.5.1/3.23.0/0.17.6，文档写 capstone 5.0.7）。
10. `scripts/` 分三层：`canonical/`（约 15 个）、`rounds/`（330 个）、`archive/`；hooks 统一"每 boot 重定位"前缀，禁止新脚本写死 JIT 地址。
11. `delivery/` 顶层加 README（版本、hash、目录说明、禁用目录版材料）。

---

## 8. 技术推进队列（建议顺序）

1. **`-iOSH` 常量重导**（最高优先）：按 R369 方案做 r70 式 Stalker fill 环迹，重导 fill_piece 常量、keystream 构造、SIGN_KEY 装载；对照 f8 版本串 `-iOS` vs `-iOSH`。判据：同签 fill 输出与 token 反解一致。
2. **形状泛化**：把 450/397/180 三形状的 `Y(j)=outs[L-3-j]`、T 环、Δ 相位参数化；先用 `tk_argus_fill_verdict.py` 类判定器离线跑，再上设备。
3. **需求方言对拍**：用 `artifacts/tiktok需求.MD` 的 304/280 字符样本，验证 210/226B 族是否仍被服务端接受（R368 记录"两方言均收"），决定交付是否需要第二实现。
4. **写接口**：`commit/follow` 已通；`message/send` 需同构建（438034）样本再判，勿再撕判官样本的构建差。
5. **设备注册 did=0**：零 frida 对照实验（R366 被污染作废）；SSH-only 观察 10–30 分钟 applog/mmkv；若仍 did=0，转向"长时使用/账号动作"触发实验（需用户确认副作用）。
6. **登录门 hook**（R371 用户需求）：`tk_topvc.py` 取登录 VC 类名 → hook `viewDidLoad` IMP 取 backtrace → block；不依赖 push/present。
7. **M1/M4 生成式**（长期）：head8 生产、tail X/Y 段；决定 Argus 能否从"①+材料"升到"①"。

---

## 9. 快速入口

| 用途 | 文件 |
|---|---|
| 需求原文 / 判官样本 | `artifacts/tiktok需求.MD`、`artifacts/fans_url.json`、`artifacts/send_message.json` |
| 四件套实现 | `scripts/tk_sign_pure.py`（Gorgon）、`scripts/tk_ladon_pure_final.py`、`scripts/tk_argus_pure_v2.py`（450B）、`scripts/tk_argus_pure_final.py`（旧族/信封） |
| 离线组装 | `scripts/tk_sign_offline.py`（Khronos+Gorgon+Ladon） |
| 一键验收 | `delivery/pkg/verify_all.py`（5/5） |
| 活体签名 / 材料抽取 | `scripts/tk_live_sign.py`、`delivery/tiktok_rpc_sdk_v1.0/tk_material_rpc.py` |
| 注册线 | `scripts/tk_register_e2e.py`、`tk_register_fullvirt.py`、`tk_replay.py`、`tk_timeline_extract.py` |
| 传输/加密观察 | `hooks/tk_ssl3_capture.js`、`hooks/tk_ccc_capture.js`、`hooks/tk_tc_oracle.js` |
| 当前台账 | `docs/GOAL_ARGUS_PURE.md`（R319–R371） |
| 历史台账 | `docs/VM_PROGRESS.md`（R3–R307）、`docs/SIGNATURE_LINEAGE.md`、`docs/ARGUS_ANALYSIS.md` |

---

## 10. 本次审计方法与未做

- **做了**：目录/体积/文件类型统计；大文件与重复项 SHA-256；全项目文本 UTF-8 校验（0 个非 UTF-8、0 个 BOM）；`delivery/pkg/verify_all.py` 离线复跑（5/5）；zip 与解包目录逐文件比对；材料一致性核对；文档口径逐条对照。
- **未做**：设备在线核验（按 R371 夜停）、任何 e2e/网络请求、IDA 打开、样本修改、README/STATUS_MAP 改写。
- 依据口径：**活体运行 > 捕获流量 > 当前源码 > 文档叙述**；本文所有"实际"列均指向可复跑的证据文件或脚本。
