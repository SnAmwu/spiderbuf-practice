# 小红书 9.54（com.xingin.discover）iOS 逆向 —— 静态 + 动态全链（已完成）

> 建立：2026-11-07 18:45 · 收尾：2026-11-07 22:25（Asia/Shanghai）
> 基线参照：`projects/xiaohongshu/`（9.45.2 / build 9452801，2026-09 历史项目）
> 本目录是**新版本 9.54**，与旧项目版本不同：**禁止直接复用旧地址/旧偏移**，只复用算法结论与取证方法。
> 交付入口：**`docs/FINAL_DELIVERY_9_54.md`**（总报告，含 §11 真·零态补测、§12 纯算化阶段）；纯算化交付：**`docs/PURE_DELIVERY_9_54.md`**；工件 hash 清单：`docs/ARTIFACT_MANIFEST_9_54.md`。

## 目标版本锚点（已实测核验）

| 项 | 值 |
|---|---|
| Bundle ID | `com.xingin.discover` |
| CFBundleShortVersionString | **9.54** |
| CFBundleVersion | **9540813** |
| MinimumOSVersion / SDK | 15.0 / iphoneos27.1 |
| 安装时间 | 2026-11-06 23:27（设备本地 PST，App Store 升级安装；容器为 Sep-03 旧数据） |
| Bundle 路径 | `/var/containers/Bundle/Application/C35EE4BF-88AB-4674-9E1E-3890F932C67F/discover.app` |
| 数据容器 | `/var/mobile/Containers/Data/Application/CD4EEC73-A77E-4CDF-BCB9-6F30BCDBC744` |
| 主二进制 | `discover`，397,177,536 B，thin arm64，UUID `6c42053d5acc3f17bb0ccab9d7b71c92`，sha256 `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89` |
| FairPlay | `cryptoff=0x38000`、`cryptsize=0x1000`、`cryptid=1`（仅 1 页 4KB 加密；运行态已 dump 解密，见 `artifacts/xhs954_decrypted_page_0x38000.bin`） |

## 设备锚点（已实测核验，2026-11-07）

| 项 | 值 |
|---|---|
| 设备 | **iPhone 7 Plus**（iPhone9,4），iOS **15.8.8**（19H422） |
| UDID | `RETIRED_DEVICE_UDID` |
| 越狱 | palera1n rootless（/var/jb） |
| 魔改 Frida | `/var/jb/usr/sbin/coreservd -l 127.0.0.1:27045`（root，运行中）；入口 27045 |
| 宿主 Frida | 项目 `.venv` **17.15.3**（禁全局 16.5.9） |
| 设备时间 | PST（与宿主 CST 差 16h） |

> ⚠️ 根 `CLAUDE.md` 记录的 “iPhone X / iOS 16.7.15” 本任务期间**不在线**（`tidevice list` 仅见 iPhone 7 Plus）。本任务全部实验以在线 iPhone 7 Plus 为准。

## 交付状态（2026-11-07 22:25）

| 主线 | 状态 | 交付 |
|---|---|---|
| A. 静态（IPA 静态分析：设备注册/风控/签名/白盒/谱系） | ✅ 完成 | `STATIC_ENTRY_9_54.md`、`SIG_WHITEBOX_9_54.md`、`LINEAGE_9_54.md`、`ANCHORS_FOR_DYNAMIC.md`、`ENDPOINT_MAP_9_54.md`、`TITINY_FLOW_9_54.md`、`CRONET_HOOK_CANDIDATES_9_54.md`、`DIFF_945_954_9_54.md`、`VERIFY_SIG_NSIG_9_54.md` |
| B. 动态（魔改 Frida hook 设备注册全链，传输层+网络层，请求+响应） | ✅ 完成 | `DYNAMIC_CHAIN_9_54.md`（63,195 B）；`capture/` **87 个 JSONL**（注册态/准零态/真零态/恢复/再登录全窗口）；`hooks/` 30+ 脚本 |
| C. 整合与验收 | ✅ 完成 | `FINAL_DELIVERY_9_54.md`（含 §11 真零态）；`ARTIFACT_MANIFEST_9_54.md`；Lead 独立复算 sig/nsig **主轮 410/410 + 真零态三窗 263/263** |
| D. 真·零态补测（用户纠偏：清 App 缓存后冷启动） | ✅ 完成 | 清容器/keychain/group → 隐私门绕过 → 既有账号登录 → as.rnote 三窗对照（首启/第二启/再登录）→ 恢复 → 再登录回到可用登录态 |
| E. 纯算化（用户约束：禁中间态/禁采集设备材料，给定入参→逐字节输出） | ✅ 主体完成 | `pure/`（lane16/xvm/s1_local/mua/d/signer）+ `scripts/devirt/{emu954,s1_pure}.py` 本地全模拟后端；sig/nsig **1830/1830**、s1 **Lead 50/50 + lane 80/80 + devirt 30/30 + signer 3/3**、mua 94/94、d 3/3、preset 独立性 5/5；未闭项见 `PURE_DELIVERY §6` |

> **纯算化结论（2026-11-08）**：签名前 16B lane（`sig[:32]=f(sha256(P1)[:16])`、`nsig[:32]=f(S5out[:16])`，f 为同一 16×129B 仿射映射）、`mua` 两段（X25519 + AES-128-CBC+PKCS7+zlib6+urlsafe b64）、`d`（同族信封）、`s1`（`00‖LE32(ctr)‖out57`，out57 由 token-gen 本地全模拟，PRNG=rand_r 16807、seed=请求内嵌 m//1000）、`vd`（`staging=ascii(body.d)‖LE32(vd_ctr)`，seed=body 构建 epoch 秒）均已纯算闭合并被多路独立对拍；剩余未闭：cfg data blob、vd msg 构造、96B token/Xy-Ter-Str 生成式、h3 wire、s1 算法本体（仍为本地全模拟而非可观 Python）。详见 `docs/PURE_DELIVERY_9_54.md`。

**一句话结论**：9.54 的设备注册链 = **as.rnote.com 上 shield/TITiny SDK v2.2.42 的 5 个端点**（不是账号注册），且触发与端点子集随状态变化——常规已注册启动 `cfg→register→profile→prb`，清容器首启（登录后）`profile→register`，已注册设备再登录仅 `profile`；as.rnote 走系统栈 h2 明文，业务 API 走 Cronet h3（响应明文从 ObjC 回调层拿全）；`x-mini-sig/nsig` 后 32 hex 已纯公式逐字节复算、`mua/s1/S1–S4` 站点实值落地；**前 16B lane、s1 pay56、d 加密点、96B token 铸发、S4/S5 消费点等 15 项未闭合**（`FINAL_DELIVERY_9_54.md` §8），不得宣称完全离线生成。

## 目录

```text
projects/xiaohongshu_9_54/
├── README.md            # 本文件（入口 + 交付状态）
├── ipa/                 # 原始 .app tar/解压、主二进制、Info.plist、1MB 头（只读证据）
├── headers/             # 90+ 静态产物：ObjC/Swift/imports/端点/crypt page/Cronet/diff
├── hooks/               # 89 个 9.54 Frida Hook 脚本（fullnet/zero/probe/wipe/restore/gate/login）
├── scripts/             # 分析脚本（static_entry / sig / dyn / lead 独立核验）
├── binary_analysis/     # IDA/反汇编/白盒中间产物（含主二进制副本 397MB）
├── capture/             # 87 个原始 JSONL（不二次加工）
├── artifacts/           # 转储/关键页/备份/崩溃日志（backup_20261107_1930 + backup_20261107_2025）
└── docs/                # 12 份报告（总报告 FINAL_DELIVERY_9_54.md 为入口）
```

## 关键文档入口

| 文档 | 内容 |
|---|---|
| `docs/FINAL_DELIVERY_9_54.md` | **总报告**：结论 / 静态 / 动态 / 签名复算 / 字段谱系 / 未解 / 复现 / 边界 / §11 真零态 |
| `docs/DYNAMIC_CHAIN_9_54.md` | 动态方法、19+ 窗口、启动时序链、字段现场值、§14 真零态全记录、未解 |
| `docs/SIG_WHITEBOX_9_54.md` | 签名/白盒/设备注册字段谱系与 D 清单（含 dispatcher DOM 化） |
| `docs/LINEAGE_9_54.md` | 字段级谱系表（来源/生成算法/生命周期/验证） |
| `docs/STATIC_ENTRY_9_54.md` | 静态侦察与注册链入口、风控面、9.45 diff |
| `docs/ANCHORS_FOR_DYNAMIC.md` | 给动态 Hook 的类/方法/偏移锚点 |
| `docs/ENDPOINT_MAP_9_54.md` | 动态端点→静态 ObjC owner 归属 |
| `docs/PURE_DELIVERY_9_54.md` | **纯算化交付**：五头/as.rnote 字段谱系、后端契约、验证矩阵、未逆清单 |
| `docs/DEVIRT_9_54.md` | 反混淆/去平坦化/unicorn 整核/s1 本地全模拟契约（§18） |
| `docs/XVM_9_54.md` | XVM 运行时、b64/token-gen、实例契约（§11.11） |
| `docs/S1_PRODUCER_9_54.md` | s1 生产者静态结论（lane 独立第二意见） |
| `docs/ARTIFACT_MANIFEST_9_54.md` | 全关键工件 size + sha256（§10 纯算阶段新增） |

## 复现速查

```powershell
cd projects\xiaohongshu_9_54
# 静态复算（sig/nsig，独立于动态）
python scripts\static_entry\verify_sig_nsig_954.py
python scripts\sig\verify_sig954.py
# Lead 独立核验任意 capture（sig/nsig 复算 + as.rnote body 抽取 + h2 帧解析）
python scripts\lead\verify_capture.py capture\<xhs954_*.jsonl>
# 纯算（不连设备）：
python scripts\lead\verify_signers_batch.py --n 30      # sig/nsig/s1 全链批量对拍
python scripts\devirt\s1_pure.py --staging artifacts\xvm_vm\staging_ctr94.bin   # s1 out57 逐字节
python scripts\lead\accept_all.py --n-sign 10 --n-vd 5                  # 一键验收（ALL_PASS=True）
python scripts\lead\verify_s1_lead.py --n 20            # Lead 独立 s1 验证
python -c "import pure.signer, pure.s1_local; print('pure ok')"
# 动态：设备在线 + App 前台 + 魔改 coreservd@27045
#   1) hooks/xhs954_fullnet.js              注册态全链（请求+响应明文）
#   2) hooks/xhs954_zero_capture.js + zero_extra.js   零态首启（D16/sign/SSK）
#   3) hooks/xhs954_state_wipe.js -> 零态 -> hooks/xhs954_restore.js（15/15 回放恢复）
#   4) 真零态：hooks/xhs954_gate_bypass.js（hasNotAgreedPrivacy→0）
#      + hooks/xhs954_login_click_capture.js（checkBox + recoverLogin）
#   5) scripts/dyn/xhs954_parse.py、scripts/lead/find_events.py 等解析
```

设备当前状态（收尾时）：discover **pid 65248 存活（Ts 挂起）**、已登录发现页（第三次清容器+再登录后的正常态）；keychain/容器/group 已恢复；**0 崩溃**。备份：`artifacts/backup_20261107_1930/`（第一轮 849.7MB 容器全量）与 `artifacts/backup_20261107_2025/`（真零态轮，回滚见 `MANIFEST.md`）。

## 边界与纪律

- 保留现有进程/安装/session；抹态/重装类操作必须先备份并记录影响与回滚方法（本项目两轮抹态均先全量备份、结束已恢复）。
- 同一请求同字节最多总计 3 次（含首次发送）；漂移立即停。
- 注入只用魔改 coreservd@27045 + 项目 `.venv` Frida；禁全局 frida、禁 27042。
- 设备端临时文件只落 `/var/jb/tmp/`；宿主机临时文件落本项目目录。
- 本目录含账号/会话/密钥材料，不外传。

## 2026-11-08 17:20 更新：纯算链补完（cfg / e.sid）+ 交付状态

**当前交付状态**：设备注册/签名链已从「可观测/中间态」推进到**纯算交付**（A 级验证），
`docs/PURE_DELIVERY_9_54.md` 为纯算总入口，`docs/FINAL_DELIVERY_9_54.md` 为全程总报告。

### 本轮新增闭合（A 级）

| 字段 | 公式/算法 | 实现 | 验证 |
|---|---|---|---|
| cfg 响应 data blob | 标准 b64 → AES-128-CBC/PKCS7（key `0c0bda827b5bc7c6d87988f52e5a2609`、iv `d361a1f7dbb7465618fe38865a417c24`，VA 0x1156b88e0/f0）→ 10,454B JSON | `pure/cfg.py` | 10,464B→10,454B 逐字节；accept 1/1 |
| e.sid | `"session." + decimal(ns*1000 + r)`（ns=创建 epoch ns，r=0..999 随机；创建一次后 shield 缓存复用） | `pure/sid.py` + `pure/signer.py::build_e` | 3 样本 round-trip；accept 3/3 |

### 一键验收（2026-11-08 17:18，50.0s）

`python scripts/lead/accept_all.py --n-sign 10 --n-vd 5` → **ALL_PASS=True**：
lane16 sig+nsig 1830/1830、signer sig+nsig+s1 10/10、mua 9/9、d 3/3、vd 5/5、cfg 1/1、e.sid 3/3
（证据 `artifacts/accept/accept_20261108_171808.json`）。

### 新增文档/入口

| 路径 | 说明 |
|---|---|
| `docs/CFG_BLOB_9_54.md` | cfg data blob 解密链/消费链/明文结构（x97 反越狱规则表、vw 白名单、c8.c/c8.d） |
| `pure/cfg.py` / `scripts/lead/verify_cfg_pure.py` | cfg 纯算解密 + 独立回归 |
| `pure/sid.py` / `pure/signer.py::build_e` | e.sid make/parse/render |
| `artifacts/sidgen/SUMMARY_20261108.md` | 窗口 B 取证与负结果（spawn 时间源 hook 触 watchdog；sid 缓存复用证据） |
| `artifacts/cfg_full/20261108_F/` | cfg 全量响应 21 文件（含 10,464B 密文） |
| `artifacts/hashes_final_20261108.md` | 本轮文档/工件 hash 终表 |

### 仍未解（字段级边界，不再伪装为纯算）

96B token（③服务端下发透传）、Xy-Ter-Str（①本地生成但实现点静态不可达）、s1 token gen 算法本体（本地全模拟形态，out57 已逐字节闭合）、h3 wire 加密细节、env_json 生成式（显式入参）、`o`（16B 每请求随机）/`u`（nil 语义）按输入项、cfg.x97→TI env riskItem 消费链（B 级，task-21）、c8.c/c8.d/tr 语义。

### 设备状态（2026-11-08 17:16）

discover **pid 90005** 存活（Ts 挂起、登录态）；容器/keychain 未动；relay 已停；本轮不再开窗口。

## 2026-11-08 17:29 更新：纯算 E2E 与一键验收

- 新增 `scripts/lead/pure_e2e_register.py`：F 窗 register 记录 11 项逐字节对拍全 PASS（P1/sig/nsig/mua/d/e.sid/s1/vd/五头）→ `artifacts/pure_e2e/e2e_register_F.json`。
- `scripts/lead/accept_all.py` 扩为 8 项（新增 cfg 解密、e.sid round-trip、纯算 E2E），8 项 ALL_PASS（56.9s）→ `artifacts/accept/accept_20261108_172913.json`。
- 文档同步：PURE_DELIVERY §11、LEAD_FINDINGS §34、FINAL_DELIVERY §12.6、ARTIFACT_MANIFEST §12；权威 hash 表见 `artifacts/hashes_final_20261108.md`。


## 2026-11-08 17:52 更新：e.sid 静态复核与语义修正（task-22）

- e.sid 结构修正为**十进制串拼接**：`session.` + sec + 9 位纳秒（零填充）+ 3 位随机；依据 = 22 位十进制超过 u64 上限，排除 `ns*1000+r` 数值模型。
- `pure/sid.py` 改为 `render_sid_parts(sec,nsec,r)` 语义（保留 `render_sid(ns,r)` 兼容入口），3 样本 + 前导零用例通过；`accept_all.py` 8 项仍 ALL_PASS（57.1s）。
- 静态复核（xvm954）：真实 `"session.%@ "` CFString = 0x111DD6180；消费侧 fn 0x10D7E18FC / 0x10D7EAF80；r 源 B 级未定（唯一 `arc4random_uniform(1000)` 组合语义不符），已排除 clock_gettime/gettimeofday/double 秒等 5 类假设；详见 `docs/XVM_9_54.md` §11.12 与 `docs/LEAD_FINDINGS_9_54.md` §36。


## 2026-11-09 03:25 更新：shield / Xy-Ter-Str 218 纯算闭合（task-23/24/25/27）

- 真实头名 **`shield`**，值 = `"XY" + base64(162B)`；`raw = 8efe|(PT160 XOR KS160)`，PT/KS 已逐字节定稿。
- 新增 `pure/xyter.py`（7,599B sha `93596db8…e8945c6`）：`build_shield(device_id, sid_digits, x5, r7, f2, trailer)` → 218 字符；自测+对拍通过。
- 验证：Lead 36/41（5 条已知错配对）；devirt 独立 **36/36 raw 逐字节**；`scripts/lead/accept_all.py` 增至 **9 项** ALL_PASS（56.9s）→ `artifacts/accept/accept_20261109_032728.json`。
- 文档：`docs/XYTER_PURE_9_54.md` 新建；`PURE_DELIVERY` §11、`FINAL_DELIVERY` §12.7、`LEAD_FINDINGS` §37、`ARTIFACT_MANIFEST` §13 已追加；权威 hash 表 `artifacts/hashes_final_20261108.md` 已刷新。
- 边界：f2/trailer 为输入项（写入点静态未定，不阻塞）；96B token=③透传；h3 wire=Cronet QUIC 帧；cfg tr/evd-sc 语义 B 级。


## 2026-11-09 03:45 补充：shield 结构静态补证（task-30）

- mua954 独立复核 36 条 good 逐字节一致：布局/派生链 A 级；f2=v1 低 2B（VM 运行态）、trailer=(v1[2:8]‖08 08‖v2) XOR KS（运行态/会话材料）；KS160 生成器定位 RC4 PRGA 0x10d796140（B+，key 未定）。
- 新增 `docs/XYTER_STRUCT_9_54.md`（11,442B sha `98DC8847…`）+ `artifacts/mua954/xyter_struct.json`（14,828B sha `2382BD2D…`）；pure 输入项处理不变，accept_all 9 项仍 ALL_PASS（accept_20261109_033201.json）。
- 剩余：devirt task-31（f2/trailer 写指令、sp8 去向、writer 外层 0007/单份裁剪静态定罪）；96B token=③透传；h3 wire；cfg tr/evd-sc。


## 2026-11-09 03:52 补充：shield 尾部收尾（task-31）

- 外层「裁剪+0007」= 负结果：`00 07` 是 XOR（PT[0:4]=x2 LE32=0xECFAAF02、PT[4]=x3=1），非插入；322B vs 162B 差异在 core 内部状态（B）。
- sp8 存 ctx+0x3c、消费点 0x10d798674 受不透明谓词保护（emu 未执行，与 dynamic 零差异一致）；f2/trailer 由 core 外全局/会话材料写入（helper 0x101b2fae8），已排除静态常量/1267 组摘要/简单摘录（B 未定）。
- 新增 `docs/XYTER_9_54.md` §23 + `artifacts/devirt954/xyter_tail_static.json`（53,300B sha `57309db4…`）；权威 hash 表已刷新。

## 2026-11-10 17:00 真机全量 Hook（totalcap）与参数穿刺

- 新增 `hooks/xhs954_totalcap.js`（只读：CRN/NSURLSession 最终请求、CRN 响应全量分块并按通道去重、TITiny 签名入参/出参、XYSSHandle shield 授权、CCCrypt、XVM F/HMAC 核、libboringssl 明文）与 `hooks/xhs954_open_note.js`。
- 真机 9.54 窗口（16:45:07–16:46:43，iPhone 7 Plus / iOS 15.8.8）：6,277 events、15.4MB JSONL、`trunc=0`；窗口内捕获真实 like / follow / unfollow。
- 纯算回验：`x-mini-sig/nsig` 107/107；`shield x5=H(engine64,D)` 312/312；shield 整串 218 重建 3/3；`engine64=F(token96,did)` 真机 vs 离线 1/1；`x-mini-s1` 3/3。
- 报告：`docs/TOTALCAP_9_54_20261110.md`；不截断转储：`artifacts/totalcap_20261110/FULL_DUMP.md`；解析器：`scripts/lead/{parse_totalcap,build_key_flows,write_totalcap_docs,write_analysis_doc}.py`。
- 实测偏差：`gid`/`id_token` 在一次启动内轮换，`Documents/Current_XYAUUser` 的 `idToken` 是旧值；真机 follow 返回 `is_spam=true`；注册 host 同时出现 `as.xiaohongshu.com`（pure 只写死 `as.rnote.com`）。
- 本 README 上方的旧计数（capture 87 / hooks 89 / docs 12）已过期，以实际文件与 `docs/TOTALCAP_9_54_20261110.md` 为准。
- 相关导入项目：`projects/xiaohongshu_9_33_4/`（9.33.4 海外 rnote「发现页归因/首页推荐小眼睛」链路；业务语义可参考，签名/盾算法与 9.54 **不同族，禁止混用**）。
