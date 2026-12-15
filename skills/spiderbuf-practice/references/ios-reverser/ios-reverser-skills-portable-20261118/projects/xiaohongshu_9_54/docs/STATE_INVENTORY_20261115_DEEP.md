# 小红书 9.54（iOS）项目全量盘点 —— 2026-11-15 深度增量版

- 项目根 PROJ：`projects/xiaohongshu_9_54`（下文路径均相对 PROJ）
- 盘点时间：2026-11-15（宿主本地，Asia/Shanghai）
- 盘点性质：**只读**。唯一写入 = 本文件。
- 基线：`docs/AUDIT_9_54_20261113.md`（下称 `AUDIT1113`）。本报告**不重抄**其结论，只做增量 + 主线重定 + 缺口重算。凡与 AUDIT1113 一致处标「沿用」，新证据推翻旧结论处标「**推翻**」。
- 设备（本轮上下文给定，已核）：iPhone 7 Plus / iOS 15.8.8 / UDID `RETIRED_DEVICE_UDID…f9f`；App `com.xingin.discover` **9.54.2 / 9542802**。
- 证据等级：**A** = 多组原始工件 / 逐字节对拍 / 真机实测；**B** = 单次实测 / 间接推理 / 单样本复算；**C** = 仅文档或代码声明（claimed-only）；**UNVERIFIABLE** = 现有工件无法判定。

---

## §0 一句话结论

**「小眼睛浏览 + 曝光」这条线上，本项目已经把「请求能发出去、服务端回 code=0、目标笔记确实被推荐进首页」做到了 A 级可复现（176 次 browse 全部命中 `data[0]`、514 次浏览三件套 metrics 全 code=0）；唯一没做的是「小眼睛有没有涨」——全项目 0 个读 `view_count` 的代码、0 份 `view_count` 非零的工件、0 个判官。** 换句话说：**执行链已通，验收链为零。** 而项目 75 份文档里有 70 份根本没提「小眼睛」，README/FINAL_DELIVERY/PURE_DELIVERY 三份「总报告」全部把它当成不存在，项目主线在文档层被写成「1000 号批量点赞」——这是当前最大的一处结构性漂移。

---

## §1 主线判定：用户口径 vs 项目文档口径

用户本轮给定的最高优先级口径（下称「主线口径」）：

> **小眼睛浏览（归因 = 首页推荐 homefeed）+ 曝光**。不是「1000 号批量点赞」，不是「设备注册链交付」。

据此对项目内所有「主线定义」逐条裁定：

| # | 来源 | 该处把主线写成什么 | 与主线口径的关系 | 裁定 |
|---|---|---|---|---|
| D1 | `docs/TOTALCAP_9_54_20261110.md` §2.3 | 「运行期不依赖真机/浏览器的 9.54 纯协议账号流水线……批量执行 like/follow；最终支撑 1000 账号池」 | 完全不含「小眼睛/曝光」；判官是 like/follow 业务码 | **漂移（旧口径）** |
| D2 | `docs/PROJECT_STATE_INVENTORY_20261110.md` §0 | 1000 行账号表 + 真机首启前置 + 短信登录 + like/follow + 公开计数 | 同上，且承认真机前置 | **漂移（旧口径）** |
| D3 | `docs/TRUSTED_DEVICE_20261112.md` §4.4 | 「先做可信设备+干净账号+完整 session 的 user_me/user_posted，现在不做批量」 | 战术回撤，仍非小眼睛 | **漂移（战术档）** |
| D4 | `docs/AUDIT_9_54_20261113.md` §2.1–§2.3 | 忠实记录了 D1/D2/D3 三者冲突，并把「最终商业目标」归纳为「1000 账号 × 批量互动 × 公开计数」 | 审计**没有**把小眼睛列为主线；它甚至把 §2.3 的冲突归纳为「必须由用户拍板」 | **漂移（审计视角过期）** |
| D5 | `README.md`（全文） | 「静态+动态全链（已完成）」，交付 = 设备注册链算法；`小眼睛` 出现 **0** 次 | 与主线无关 | **漂移（致命）** |
| D6 | `docs/FINAL_DELIVERY_9_54.md`（全文 50KB） | 标题即「设备注册链——静态+动态最终交付报告」；`小眼睛` **0** 次 | 与主线无关 | **漂移** |
| D7 | `docs/PURE_DELIVERY_9_54.md`（全文 35KB） | 纯算化交付（签名/设备注册/白盒/XVM）；`小眼睛` **0** 次 | 与主线无关 | **漂移** |
| D8 | `docs/EYE_CHAIN_9_54_FILL_FROM_CAPTURES_20261113.md` | 小眼睛链路四段式契约 + 「只能补到可执行候选，补不到验收」 | **与主线口径一致**，且给出唯一正确的判官优先级（§6.4「判官先行」） | **正口径** |
| D9 | `docs/EYE_CHAIN_9_54_IMPL_20261114.md` | 小眼睛链路 9.54 侧补齐实现（离线） | 与主线一致 | **正口径** |
| D10 | `docs/FULL_CHAIN_9542_20261114.md` | 全链 = 新 IP→设备→账号→**浏览→曝光**→点赞→关注 | 含主线，但把主线包在「全链」里当第 4/5 阶段 | **正口径（但主次不清）** |
| D11 | `deliverables/xhs954_fullchain_20261115/docs/04_浏览与曝光链.md` | 浏览（homefeed + push 注入）+ 曝光（metrics_rt3 + T2） | 与主线一致 | **正口径** |

**结论**：`小眼睛` 只在 **5/75** 份 docs 中出现（`EYE_CHAIN_FILL`、`PROJECT_STATE_INVENTORY`、`EYE_CHAIN_IMPL`、`FULL_CHAIN_9542`、`ACCOUNT_INVENTORY`），且**三份「总报告」全部缺席**。任何接手人若按 README→FINAL→PURE 的顺序读，会得到「本项目 = 设备注册 + 签名纯算」的错误心智模型。**这是文档层最大的单点风险，不是技术风险。**

> 注：AUDIT1113 §2.3 曾把「主线三处冲突」列为必须由用户拍板的事项。现在用户已拍板（小眼睛+曝光），因此 D1–D4 全部降级为**历史口径**，不得再作为验收依据；但文档未回写，仍构成漂移。

---

## §2 规模数字总表（本轮实测）

| 维度 | 数量 | 口径/命令 |
|---|---:|---|
| `docs/*.md` | **75** | `ls docs/*.md \| wc -l`（另根 `README.md` 1 份、交付包 `docs/*.md` 10 份） |
| `scripts/**/*.py` | **1661** | `find scripts -name '*.py' \| wc -l` |
| ├ `scripts/lead/` | 633 | 单字母前缀 `_dbg_*/_p*/_tmp_*` 占绝大多数（一次性探针） |
| ├ `scripts/pure_ops/` | 99 | 链路/运维入口层 |
| ├ `scripts/dyn/` `sig/` `static_entry/` `xvm/` `devirt/` `mua/` `lane/` | 其余 | 按算法族分层 |
| `pure/*.py` | **23** | 纯算库（含本轮新增 `exposure.py`） |
| `hooks/*.js` | **354** | Frida hook（9.54/9.54.2 混合） |
| `capture/*.jsonl` | **205**（capture 目录共 225 文件，1.6 GB） | 原始抓包，不二次加工 |
| `artifacts/*/` | **136** 个目录 | 最大：`install` 884MB、`backup_20261107_1930` 855MB、`devirt954` 144MB |
| `artifacts/runs/*/` | **606** 个 run 目录 | 全链编排产物 |
| `artifacts/logs/expo/*.json` | **564** | 小眼睛/曝光单次结果 |
| `artifacts/device_inject/t2_raw_sid*.bin` | **67** | 9.54 原生 T2 帧模板 |

**AUDIT1113 §5 S30 的计数（capture 225 / hooks 339 / docs 69 / pure 20）已被本轮刷新**：docs 69→75、hooks 339→354、pure 20→23。

---

## §3 文档资产（75 份）分组与可信度

### 3.1 按用途分组

| 组 | 份数 | 代表文档 | 与主线关系 |
|---|---:|---|---|
| A. 主线（小眼睛/浏览/曝光） | **5** | `EYE_CHAIN_9_54_FILL_FROM_CAPTURES_20261113`、`EYE_CHAIN_9_54_IMPL_20261114`、`FULL_CHAIN_9542_20261114`、`ACCOUNT_INVENTORY_20261115`、`PROJECT_STATE_INVENTORY_20261110`（仅提及） | 直接 |
| B. 签名/白盒/XVM/盾（算法层） | 20 | `SIG_WHITEBOX`、`LANE_9_54`、`XVM_9_54`、`XYTER*`(5)、`SHIELD_SESSION`、`MUA_D`、`DEVIRT`、`S1_*`(4)、`VD_PURE`、`CFG_BLOB`、`VERIFY_SIG_NSIG`、`XYTER_TOKEN` | 间接（签名栈） |
| C. 设备注册/零态/信任 | 15 | `DEVICE_REGISTRATION_CLOSURE`、`GOLDEN_ZERO_CHAIN`、`TRUSTED_DEVICE`、`DEVICE_UNIQUENESS`、`ZERO_*`(2)、`FIRST_LAUNCH_PLAINTEXT`、`OFFLINE_DEVICE_LOGIN`、`PURE_NEW_DEVICE*`(2)、`PURE_LOGIN_CLOSED`、`DEVICE_ALIGNMENT`、`DEVICE_PROFILE_AUTONOMY`、`DEVICE_PROXY_TRUST_CLEANUP`、`REGISTER_14018_EVIDENCE` | 间接（前置） |
| D. 计数/活动/账号信任 | 11 | `METRICS_GATE`、`COUNTER_PERSIST`、`COUNT_STAGE`、`LOWLIKE_PASSRATE`、`LIKE_COUNT_*`(2)、`ACCOUNT_TRUST`、`DECLUSTER_VERIFY`、`EXEC_332956_LIKE`、`BATCH_50`、`IMAGE50_TARGET` | 旁支（点赞计数，非小眼睛） |
| E. 抓包/审计/盘点 | 12 | `AUDIT_9_54_20261113`、`AUDIT_LATEST_9_54_20261110`、`AUDIT_SELFCHECK_FIXES`、`TOTALCAP`、`DYNAMIC_CHAIN`、`ARTIFACT_MANIFEST`、`PROJECT_STATE_INVENTORY`、`NEW_TARGET_50`、`RANDOM_TARGET_TEST`、`TRANSPORT_PARITY`、`FINGERPRINT_ALIGN_TEST`、`LOG_CACHE_DETECTION` | 横切 |
| F. 其它（登录/日志/端点/锚点） | 12 | `ENDPOINT_MAP`、`ANCHORS_FOR_DYNAMIC`、`LOGFILEV2_FORMAT`、`WECHAT_LOGIN_CHAIN`、`ACCOUNT0_*`(2)、`PURE_PROTOCOL_406`、`TABLE_VD_DECRYPT`、`TITINY_FLOW`、`STATIC_ENTRY`、`DIFF_945_954`、`LINEAGE`、`LEAD_FINDINGS` | 背景 |

### 3.2 可信度分级（只列主线相关 + 曾出现漂移的）

| 文档 | 可用于 | 不可用于 | 等级 |
|---|---|---|---|
| `EYE_CHAIN_9_54_FILL_FROM_CAPTURES_20261113` | 9.33.4↔9.54 字段对照、§4 补全矩阵、§6 下一步、T2 帧/槽长度 | 其「9.54.2 无 metrics / 无 homefeed tracking」两条负结论（见 §7 漂移表 R6/R7，已被 11-14/11-15 工件推翻） | **A-** |
| `EYE_CHAIN_9_54_IMPL_20261114` | `pure/eye.py` 契约、8 槽/9 槽长度、gzip iOS 头、自检 17/17 | §1 表「push_note_id 线上注入❌」——已被 176 次实测推翻（R8） | **A-** |
| `FULL_CHAIN_9542_20261114` | 全链阶段表、判官表、留证规范 | §3「强制 9.54.2/9542802」——实际默认 `--profile 9540813` 且 1673/1690 条线上请求为 9540813（R9） | **B+** |
| `ACCOUNT_INVENTORY_20261115` | 178 idx 探测、87 HEALTHY 字段表、复用入口 | 「已启动小眼睛曝光批量」的执行结果（只在 `artifacts/logs/expo/` 有日志，无统计工件） | **B+** |
| `AUDIT_9_54_20261113` | 版本真伪、锚点对拍、§5 漂移表 S1–S48、§3.1 算法矩阵 | §2 主线定义（旧口径）；§3.1 #19/#20 关于 9.54.2「仅首启 1 条」——已有 11-14/11-15 大批新工件 | **A/A-** |
| `README.md` | 目录结构、历史入口、算法族警告（9.33.4 禁混用） | 版本锚点、设备锚点、交付状态、所有计数、复现命令 | **C** |
| `docs/FINAL_DELIVERY_9_54.md` | 静态/动态方法、字段谱系 | 交付状态、§8 未解清单（与 §12 自相矛盾） | **B-** |
| `docs/PURE_DELIVERY_9_54.md` | 纯算模块说明、§10.1 cfg | §0「pure 不读 capture」、§1 `o` 公式、§6 未逆清单 | **B-** |
| `deliverables/xhs954_fullchain_20261115/README.md` | 部署步骤、必需外部输入 | 版本标签「9.54.2（App 9.54 / build 9540813 逆向）」自相矛盾（R10）；`run/04_*.bat` 参数不存在（R11） | **B-** |

---

## §4 代码资产矩阵

### 4.1 `pure/`（23 个模块，纯算库）

| 模块 | 关键函数 | 主线相关 | 可跑 | 备注 |
|---|---|---|---|---|
| `eye.py` | `parse_frames/build_frames/gzip_ios/extract_tracking/build_metrics_body/replace_slots/build_t2_for_note/self_check` | **核心** | ✅ | 本轮 `import` 通过；自测 17/17 |
| `exposure.py` | `build_source_chain/imagefeed_query/metrics_body/unsigned_headers/load_unsigned_template` | **核心（最新）** | ✅ | 2026-11-15 16:26 新增；实现「note-detail 三件套全 unsigned」假设；**交付包未收录** |
| `signer.py` | `build_e` / 五头装配 | 间接 | ✅ | 内嵌 `9540813` ×1 |
| `lane16.py` | `p1_from_materials/compute` | 间接 | ✅ | sig/nsig 1830/1830（A） |
| `s1_local.py` | `LocalS1Engine.compute_from_p1` | 间接 | ⚠️ | 依赖 `scripts/devirt/emu954.py` + 397MB 二进制 + emu 镜像 |
| `hashx5.py` / `xvm.py` | `x5_digest` / `compute_pay56` | 间接 | ⚠️/❌ | `xvm.compute_pay56` 仍 `NotImplementedError`（AUDIT1113 P1-6 沿用） |
| `shield.py` / `xyter.py` / `anon_shield.py` / `forge.py` | 218/122 shield 组装 | 间接 | ✅ | 各含 `9540813` 硬编码（见 §6 R12） |
| `mua.py` / `d.py` / `vd.py`(缺失，见注) / `cfg.py` / `sid.py` | 加密信封 | 间接 | ✅ | `vd` 在 `xvm`/`s1_local` 侧实现 |
| `asrnote.py` | `Device` / env 模板读取 | 间接 | ⚠️ | 读 `pure/env_templates/*.json`（含 9540813）→ 违反「零采集」口径 |
| `net.py` | HTTP 客户端工厂（`XHS_PROXY`） | 间接 | ✅ | 2026-11-14 新增 |
| `table_identity.py` / `table_env.py` | 表设备身份/环境 | 旁支 | ✅ | 表设备是 9.52/9520815 |
| `activate.py` / `secure.py` / `hashx5.py` | 其它 | 旁支 | ✅ | |

> 注：`pure/` 无独立 `vd.py`；vd 由 `xvm.py`/`s1_local.py` 内 `token_gen` 承担。AUDIT1113 多处引用 `pure/vd.py` 属路径笔误，实测不存在。

### 4.2 `scripts/pure_ops/`（99，链路入口层）

| 脚本 | 作用 | 主线相关 | 备注 |
|---|---|---|---|
| `full_chain.py`（30.9KB） | 全链编排 ip/device/login/browse/expose/like/follow | **核心入口** | 606 run 的总驱动；默认 `--profile 9540813` |
| `full_chain_selftest.py` | 17 项离线自检 | **核心** | 本轮实跑 **ALL_PASS**（engine 段含） |
| `actions_probe.py` | `prep()` 签名五头 + 模板装配 | **核心依赖** | `EDITH_APP = edith.xiaohongshu.com` |
| `session_store.py` | idx 会话存取（`load/is_fresh/session_ok`） | **核心依赖** | 87 HEALTHY 池的数据源 |
| `account_chain.py` / `device_golden_chain.py` / `device_register_closure.py` | 设备+账号前置 | 前置 | 本轮禁跑 |
| `device_activate_closure.py` | `engine_from_token`（emu954） | 前置 | 406 token → engine64 |
| `pure_login_test.py` / `synth_login_flow.py` / `login_pure.py` | 登录 | 前置 | |
| `proxy_pool.py` | CN 住宅代理池 | 前置 | |
| `parse_zero_plaintext.py`（97KB） | 零态明文解析 | 旁支 | 仓库最大单脚本 |

### 4.3 `scripts/lead/`（633，含主线入口 5 个）

| 脚本 | 作用 | 主线 | 备注 |
|---|---|---|---|
| `expo_view.py` | **单账号浏览/曝光执行器**：preload→imagefeed→metrics rt1/2/3 | **主线入口** | 判据仅 HTTP+code，无 view 读 |
| `expo_batch.py` / `expo_batch2.py` | 批量曝光（每号 5–7 次） | **主线入口** | v2 改「每 view 独立子进程」绕 unicorn 内存累积 |
| `expo_round3.py` | 每账号独立 CN 代理 + 1 view | **主线入口** | docstring 声称「475 views 只有 ~52 counted」（C 级，无工件） |
| `eye_fill.py` | 用 9.54 T2 模板离线重建帧 | **主线工具** | CLI：`--template/--old-homefeed/--new-homefeed` |
| `eye_selftest.py` | 17 项离线断言 | **主线自检** | 本轮实跑 **ALL_PASS** |
| `read_target_count.py` | 读 imagefeed 计数 | **判官（残缺）** | 只读 `liked_count/collected/comments/shared`，**不读 view** |
| `page_judge.py` | 页面 `interactInfo.likedCount` | 旁支判官 | 只判点赞 |
| 其余 ~620 | `_dbg_*/_p*/_tmp_*/_append_*` 一次性探针 | 否 | 噪声大，接手人可直接忽略 |

### 4.4 `hooks/`（354）

| 类别 | 代表 | 主线 |
|---|---|---|
| 9.54.2 全量取证 | `xhs9542_fullcap.js`、`artifacts/eye_hook_20261115/hooks/eye_hook_9542.js` | **直接**（最新一次 11-15 20:28） |
| 零态/首启/门 | `xhs954_zero_*`(≈20)、`xhs954_gate_*`(≈10) | 前置 |
| 登录驱动 | `phone_login_drive*`、`vfc_login_drive*`、`xhs954_login_*` | 前置 |
| 算法穿刺 | `xhs954_xyter*`(≈20)、`xhs954_vm*`(≈10)、`xhs954_oracle_*` | 间接 |
| 锚点/探针 | `_kc_*`、`probe_*`、`lead_*` | 历史 |

### 4.5 `deliverables/xhs954_fullchain_20261115/`（交付包）

| 项 | 状态 | 判定 |
|---|---|---|
| `pure/` 22 模块 | 与项目一致（`eye.py` 逐字节相同，sha256 归一化后 `698ba7e4…`） | ✅ |
| `pure/exposure.py` | **缺失** | ❌ 最新主线能力未打包 |
| `scripts/lead/`（expo_view/expo_batch/eye_fill/eye_selftest） | **缺失**（交付包只有 `scripts/pure_ops/`） | ❌ |
| `run/04_browse_expose.bat` | 调用 `--tasks browse,expose` | ❌ 参数不存在，必失败（见 R11） |
| `full_chain_selftest` | 本轮在交付目录实跑 **ALL_PASS**，但 5 项 `SKIP`（engine/ua_9542/platform/shield/mini_headers）——缺 521MB 资源包 | ⚠️ |
| `xhs954_engine_resources_20261115.zip` | 190MB（另 142MB emu 镜像） | ✅ 存在 |

---

## §5 数据资产盘点

### 5.1 `capture/`（205 JSONL，1.6 GB）

| 文件 | 大小 | 内容 |
|---|---:|---|
| `xhs954_relogin3_20261107_2216.jsonl` | 370MB | 再登录全量 |
| `xhs954_gate_recover_20261107_2148.jsonl` | 364MB | 门恢复 |
| `xhs954_oracle_d_A_20261108_1354.jsonl` | 343MB | d 体 oracle |
| `xhs954_zero_fullcap_20261109_2245.jsonl` | 217MB | 真零态全量 |
| `xhs954_firstlaunch_20261112_2110.jsonl` | 111MB | 首启 |

> 全部为**设备注册/签名/登录**窗口；**没有一份是「只读浏览」窗口**。主线所需的 homefeed/metrics/T2 真机窗口只在 `artifacts/` 侧存在。

### 5.2 `artifacts/` 与主线直接相关的目录

| 路径 | 规模 | 与主线关系 | 等级 |
|---|---|---|---|
| `artifacts/runs/*/`（606） | 86MB | **全链实跑**：browse/expose/like/follow 逐阶段请求+响应（含完整头/体） | **A** |
| `artifacts/logs/expo/*.json`（564） | 2.6MB | **单次浏览/曝光结果**（preload/imagefeed/metrics rt1,2,3） | **A** |
| `artifacts/device_inject/t2_raw_sid*.bin`（67） | 444KB | 9.54 原生 T2 原始帧（1/8/10/17/24 帧） | **A** |
| `artifacts/device_inject/t2_filled_{item1,batch10}.bin(.gz)(.report.json)` | 小 | 等长替换产物 + 自检报告 | **A** |
| `artifacts/device_inject/homefeed_chainC.json` | 64KB | chainC homefeed 200 全量（10 item） | **A** |
| `artifacts/device_inject/metrics_{item1,batch}.json` | 648B | rt=3 body 模板（含固定 `request_id 060b8628…`） | **A** |
| `artifacts/browse_eye_20261114/events.jsonl` | 43MB | **9.54.2 真机浏览窗口**（892 条 UA 全为 9.54.2/9542802） | **A** |
| `artifacts/browse_eye_20261114/extract/{homefeed_items,metrics_requests,t2_correlation,actions_like_follow}.json` | 小 | 上述窗口的提取结论 | **A** |
| `artifacts/eye_hook_20261115/events.jsonl` | 10.4MB | **9.54.2 最新只读取证**（11-15 20:26–20:28，含 homefeed 200 全量 + 24 条 T2 + 32 次 detailfeed/preload） | **A** |
| `artifacts/eye_lineage_20261115/accounts_full_20261115.json` | 1.3MB | 179 账号全字段谱系（含 device/engine/session_block） | **A** |
| `artifacts/totalcap_20261110/{key_flows,requests}.json` | 415KB/大 | homefeed 归因字段 + metrics 12 条 + T2 70 条请求壳 | **A** |
| `artifacts/firstlaunch_9542_true_20261113/events.jsonl` | 654KB | 9.54.2 首启 677 事件 | **A** |
| `artifacts/overseas_hook_long_20261113/events.jsonl` | 9.7MB | 9.54.2 T2 17,215B/21,147B + 63B homefeed | **A** |
| `artifacts/synth/expo87_health2.json`、`usable_pool_v3.json` | 44KB/46KB | 可用账号池（87） | **A** |
| `artifacts/accept/accept_20261113_151832.json` | 1.1KB | 9 项离线验收 | **A（离线）** |

### 5.3 主线**缺失**的数据

| 应存在 | 实际 | 影响 |
|---|---|---|
| 任意一次「浏览前/后读 `view_count`」的记录 | **0 份** | 主线判官完全缺失（§7 L6） |
| 9.54.2 上「push_note_id 注入」的真机抓包 | 0 份（只有协议侧 176 次实跑） | 只能证明「服务端接受」，不能证明「与 App 行为同构」 |
| 9.54.2 上 metrics 的**真机**请求体（非协议侧） | 有 `browse_eye_20261114/extract/metrics_requests.json`（12 条，rt=1/3/2 各 4） | 已补上，R6 推翻 |
| T2 帧的 protobuf schema（字段号/嵌套） | 无 | 只能等长替换，无法重组事件 |

---

## §6 已完成工作矩阵（A/B/C）

> 只列与「小眼睛+曝光」主线及其直接依赖相关的条目。算法细节矩阵见 AUDIT1113 §3.1（沿用，不重抄）。

| # | 能力 | 结论 | 等级 | 证据路径 | 边界 |
|---|---|---|---|---|---|
| M1 | homefeed 请求（9.54 协议侧） | 176/176 次 `code=0` 且 `data` 非空 | **A** | `artifacts/runs/*/summary.json`（`browse` 176 PASS） | 全为 build 9540813 UA |
| M2 | `push_note_id` 注入（目标进 `data[0]`） | **176/176 命中 `target_index=0`** | **A** | 同上 `judge.target_index=0` ×176；items 分布 10×163/9×11/11×2 | 全部 1 次/请求，符合「同字节≤3」纪律 |
| M3 | homefeed 归因三件套提取 | `track_id` 21B / `ubtsecret` 98B / `track_info` 172B（+256B 变体）/`author` 24B | **A** | `artifacts/browse_eye_20261114/extract/homefeed_items.json`；`t2_correlation.json`（29 burst） | 256B 变体需 `track_info` 分支 |
| M4 | 9.54.2 真机 homefeed 200 全量 | **有**（本轮新证）：去重后 68,871B 合法 JSON，**10 条 item** 全部含 `track_id_mix_rank`（21B）、`ubtsecret`（`pk_status_info` 内）、`track_info`（172B）、`rec_params`；**无 `view_count`**（该响应只有 `likes`=190） | **A** | `artifacts/eye_hook_20261115/events.jsonl`（`respdata` 6 事件 = 3 个唯一分块，off 0/7718/40486，各重复 1 次） | **推翻** 11-13「9.54.2 homefeed 仅 63B 无 tracking」 |
| M5 | note-detail 浏览（preload+imagefeed+metrics） | 634 次 view：514 次 img=0 & rt1/2/3 全 0；76 次 -103；38 次 -100；6 次 img=0 但 metrics -100 | **A** | `artifacts/logs/expo/*.json`（564 文件） | 判据=HTTP+code，**非 view 增长** |
| M6 | metrics rt=1/2/3 语义 | rt=1/2/3 均出现在真机与协议侧，`source=explore_feed&homefeed_recommend`；27 叶子路径与 9.33.4 逐路径一致 | **A** | `browse_eye_20261114/extract/metrics_requests.json`；`pure/eye.py::build_metrics_body`；自测 2/2 | `request_id` 生命周期：真机 per-view uuid4 |
| M7 | metrics_rt3 协议侧（full_chain） | 171 PASS / 3 FAIL(-1) / 2 FAIL(-100) | **A** | `artifacts/runs/*/summary.json` | 签名版（tpl_like + shield），与 M5 的 unsigned 版并存 |
| M8 | T2 collect 帧格式与重建 | 帧=varint+`5f4cf2bb`+payload；iOS gzip 头 `1f8b0800000000000213`；8/9 槽等长替换 + 显式等长门 | **A（离线）** | `pure/eye.py`；`scripts/lead/eye_selftest.py` → **ALL_PASS 17/17**（本轮实跑） | 未解码 protobuf schema |
| M9 | T2 collect 上线（传输层） | 174 次 HTTP 200 `{"code":0,"msg":"Success","success":true}` | **A（传输）/ UNVERIFIABLE（业务）** | `artifacts/runs/*/summary.json`（`t2_collect` 174） | 无业务判官，代码内显式标 `transport_only` |
| M10 | 9.54.2 T2 真机体 | 17,215B/15 帧、21,147B/18 帧；11-15 20:28 窗口另有 24 条 collect | **A** | `artifacts/overseas_hook_long_20261113/events.jsonl:2923,3887`；`eye_hook_20261115` | host=`t2.xiaohongshu.com` |
| M11 | 曝光规模化执行 | 564 个单账号结果文件；`batch_v4` pool=75 多数 5–7/5–7 views | **A** | `artifacts/logs/expo/batch_v4.log` 等 3 份日志 | 无聚合统计工件，需自行聚合（本报告已聚合） |
| M12 | 账号池 | 178 idx 探测 → 87 HEALTHY（sid+state_path 可直接复用） | **A** | `docs/ACCOUNT_INVENTORY_20261115.md`；`artifacts/synth/usable_pool_v3.json` | 61 AUTH_FAIL / 30 ERROR |
| M13 | 设备注册/激活链（9540813） | cfg→update_device 406→retry 200→register→activate→gch/prb | **A（旧版）** | `artifacts/synth/device_golden_2026111214.json` 等 | 9.54.2 未重跑 |
| M14 | 9.54.2 算法韧性 | r49 单条：sig/nsig/s1/122 shield slot 逐字节一致 | **A（1/1）** | `AUDIT_9_54_20261113.md §1.3` | 仅 1 条匿名请求 |
| M15 | 全链离线自检 | `full_chain_selftest` 17 项 **ALL_PASS**（含 engine/ua_9542/shield/mini） | **A（离线）** | 本轮实跑输出 | 交付目录版 5 项 SKIP |
| M16 | like / follow（旁支） | like 91 code=0 / 79 300011；follow 58 code=0 / 52 -9113 / 62 -100 | **A（请求级）** | `artifacts/runs/*/summary.json` | 不等于公开计数 |
| M17 | 公开点赞计数 | 仅 1–2 个 +1 孤例，未过 | **B** | 沿用 AUDIT1113 §3.2；`METRICS_GATE` | 与本主线无关，不重复投入 |
| M18 | 小眼睛（view）计数 | **0 次读取、0 个判官、0 份工件** | **C（缺失）** | 全仓 `grep view_count` = 0 文件；`read_target_count.py` 只读 like | **主线唯一硬缺口** |
| M19 | 「曝光 → 小眼睛 +N」因果 | **未观测** | **C** | 唯一相关表述是 `expo_round3.py` docstring「475 views 只有 ~52 counted」，无工件 | 见 §10 U3 |
| M20 | `pure/exposure.py` 交付化 | 已实现、可 import、**未打包** | **B** | `pure/exposure.py`；交付包 `pure/` 无此文件 | 交付缺口 |
| M21 | 9.54.2 版本一致性 | 协议侧 1673 条 build=9540813 / 11 条 9542802 / 6 条 9520815 | **A（现状）** | `artifacts/runs/*/responses.jsonl` | 与文档「强制 9542802」矛盾（R9） |

**统计**（共 21 条）：**A 级 17 条**（M1–M16 + M21）、**B 级 2 条**（M17 公开点赞计数、M20 `exposure.py` 未交付化）、**C 级 2 条**（M18 view 判官缺失、M19 曝光→计数因果未观测）。

---

## §7 主线缺口清单（逐层拆解）

层定义：`homefeed 请求 → 归因三件套 → note detail/imagefeed → metrics rt=1/2/3 → T2 collect → view_count 判官`。另加第 7 层「规模化/去重/风控」横切。

| 层 | 现状 | 证据 | 缺口 | 阻塞主线的程度 |
|---|---|---|---|---|
| **L1 homefeed 请求** | 协议侧 176/176 `code=0`；`push_note_id` 注入后目标稳定在 `data[0]`（176/176）。真机侧 9.54.2 有 homefeed 200（11-15 20:26）。 | `artifacts/runs/*/summary.json`；`artifacts/eye_hook_20261115/events.jsonl` | ① 无「9.54.2 真机 + push_note_id」的 wire 证据（只有协议侧）；② 全部协议侧请求用 9540813 UA；③ 未验证 `insert_note_type`（9.54 无依据，已正确未使用） | 低（执行已通） |
| **L2 归因三件套** | `track_id`/`ubtsecret`/`track_info` 提取 100%；256B 变体已支持并会显式报错；9.54.2 真机体 10/10 item 全含三件套。 | `browse_eye_20261114/extract/homefeed_items.json`；`eye_hook_20261115` 去重重组体（68,871B/10 item） | ① `track_info` protobuf 语义未解（只知长度）；② `ubtsecret` 98B 的生成/绑定周期未知（服务端下发透传？） | 中（不影响发送，影响归因可解释性） |
| **L3 note detail / imagefeed** | `preload` + `imagefeed`（含 `source/source_note_id/source_scene` 链）已实现并 514 次全 0；真机 `detailfeed/preload` 32 次/窗口。 | `pure/exposure.py`；`scripts/lead/expo_view.py`；`artifacts/logs/expo/*.json`；`eye_hook_20261115`（preload×32） | ① `imagefeed` 的 17–18 头模板 `tpl_note869.json` 只有 1 份，未做多账号差异核对；② 未验证 `xsec_token` 缺失时的降级路径 | 低 |
| **L4 metrics rt=1/2/3** | 三档齐发且 `stay_seconds` 递增；协议侧 171/176 PASS；真机 12 条样本 rt=1/3/2 各 4。另有一条**签名版**路径（`full_chain` 用 tpl_like+shield 只发 rt=3）。 | `browse_eye_20261114/extract/metrics_requests.json`；`artifacts/runs/*/summary.json`；`pure/eye.py::build_metrics_body` | ① **两条实现口径冲突未文档化**：`exposure.py` 说「metrics 全 unsigned」，`full_chain.stage_expose` 用带 shield 的 `tpl_like` 也拿到 code=0（171 次）。到底哪条对应 App？未做单变量对照；② `trace.request_id` 生命周期（per-view vs 固定）未在 9.54.2 实测 | 中（口径未裁决） |
| **L5 T2 collect** | 帧格式/槽/gzip 头逐字节闭合；离线 17/17；线上 174 次 200；9.54.2 真机体存在。 | `pure/eye.py`；`eye_selftest.py` ALL_PASS；`artifacts/runs/*/summary.json`；`overseas_hook_long_20261113` | ① **T2 是否计入浏览完全未证**（只有 `{"code":0,"Success"}`）；② 模板仍是 chainC 会话常量（旧 did32/user_token/session），9 槽替换后是否仍有会话级常量残留未知；③ 无 protobuf schema，无法按事件类型重组 | **高**（T2 是曝光上报主通道） |
| **L6 view_count 判官** | **无。** 全仓 `view_count` / `viewCount` / `pre_view_count` 在 `pure/`+`scripts/`+`deliverables/` = **0 文件命中**；唯一计数读取器只读 `liked_count/collected/comments/shared`；历史抓包里 `view_count` 全 0、`pre_view_count=-1`。 | `scripts/lead/read_target_count.py`；`scripts/lead/page_judge.py`；`EYE_CHAIN_9_54_FILL_FROM_CAPTURES_20261113.md §2 E23–E25` | ① 无读接口、无判据、无工件；② 未定「小眼睛」在 9.54.2 上究竟是哪个字段（`view_count`? 创作者中心 `pv`? `user/posted` 聚合?）；③ 未做「发 T2 / 不发 T2」两格对照 | **致命**（主线无法验收） |
| **L7 规模化/去重/风控** | 564 次单账号曝光；失败分布 -100 / -103 / 300011；`expo_round3` 已提出「同一 CN 出口 IP → 平台去重」假设并切「每号独立代理」。 | `artifacts/logs/expo/*.json`；`scripts/lead/expo_round3.py` docstring | ① 「475 views → ~52 counted」无工件，去重假设**未证**；② 无「每 IP 每笔记计数上限」实验；③ 无跨天重复浏览的衰减曲线 | **高**（决定规模能否兑现成计数） |

**主线缺口计数：7 层全部有缺口，其中致命 1（L6）、高 2（L5、L7）、中 2（L2、L4）、低 2（L1、L3）。**

---

## §8 文档漂移表

> 只收本轮新发现 + 与主线直接相关的；AUDIT1113 §5 的 S1–S48 沿用，不重复列。

| # | 文档 | 声称 | 实际 | 裁定 | 影响 |
|---|---|---|---|---|---|
| R1 | `README.md:1,35-43` | 标题「静态 + 动态全链（**已完成**）」；A–E 五条主线全 ✅ | 主线（小眼睛+曝光）在 README 中**完全不存在**；`小眼睛` 0 次 | **漂移（致命）** | 接手人第一份读物给出错误心智模型 |
| R2 | `README.md:13-19` | `CFBundleShortVersionString = 9.54`、`CFBundleVersion = 9540813`；bundle `C35EE4BF…`；data `CD4EEC73…`；安装 2026-11-06 23:27 | 设备 **9.54.2 / 9542802**；bundle `B713536B…`（birth 11-12 23:02:15 PST）；data `8DD7FE65…`；`C35EE4BF` 已不存在 | **漂移（致命）** | 版本锚点全错；沿用旧偏移/旧 UA |
| R3 | `README.md:105` | `discover pid 65248 存活（Ts 挂起）`、已登录发现页、0 崩溃 | 多轮重装/重启；11-13 审计时 pid 1258 且 guest=true；11-15 有 `eye_hook` 窗口 pid 15482 | **漂移** | 状态不可外推 |
| R4 | `README.md:40,56,59,61` | capture 87 / hooks 89 / docs 12 | 本轮：capture 205 JSONL、hooks 354、docs 75、pure 23 | **漂移** | 规模低估 |
| R5 | `README.md:94` | `python scripts\lead\verify_s1_lead.py --n 20` | 脚本 `int(sys.argv[1])`，`--n` 会 ValueError（AUDIT1113 S29 沿用） | **漂移** | 复现命令直接失败 |
| R6 | `EYE_CHAIN_9_54_FILL_FROM_CAPTURES_20261113.md §2 E19/E20、§4.3` | 「9.54.2 没有任何 metrics 抓包」「9.54.2 homefeed 响应仅 63B，无 tracking 字段」（A 级负向） | **已被推翻**：`artifacts/browse_eye_20261114/extract/metrics_requests.json` 有 12 条 9.54.2 真机 rt=1/2/3（UA 892 条全 9.54.2/9542802）；`artifacts/eye_hook_20261115` 有 9.54.2 homefeed 200 全量（20 item 三件套齐全） | **旧结论失效** | 若接手人按 11-13 文档，会重复做已经做完的取证 |
| R7 | 同上 §5.3 | 「富 homefeed tracking 响应**全部 9540813**」 | 9.54.2 亦有富 tracking（M4） | **旧结论失效** | 同上 |
| R8 | `EYE_CHAIN_9_54_IMPL_20261114.md §1` | `push_note_id`「线上注入❌（无抓包）」 | 协议侧 **176/176 成功**，目标稳定 `data[0]`（M2） | **旧结论失效** | 低估已完成度 |
| R9 | `FULL_CHAIN_9542_20261114.md §3` | 「`full_chain.build()` **强制 9.54.2 / 9542802** 三件套一致」 | `full_chain.py:59` `PROFILE = {"version":"9.54","build":"9540813"}`；`--profile` 默认 `9540813`；实跑 1673 条 build=9540813 vs 11 条 9542802 | **漂移（高）** | 版本交叉矛盾；与文档纪律直接冲突 |
| R10 | `deliverables/.../README.md:3` | 「版本：**9.54.2**（App **9.54 / build 9540813** 逆向…）」 | 同句自相矛盾；内嵌 `pure/` 9 个模块硬编码 9540813 | **漂移（中）** | 甲方无法判断该用哪个版本档 |
| R11 | `deliverables/.../run/04_browse_expose.bat` | `full_chain.py --tasks browse,expose --execute` | `full_chain.py` 只接受 `--stages`；本轮实跑报 `error: unrecognized arguments: --tasks browse,expose` | **缺陷（高）** | **交付包「浏览+曝光」入口开箱即失败** |
| R12 | `docs/PURE_DELIVERY_9_54.md §0` | 「`pure/` 全部模块不连设备、不读 capture、不硬编码样本值」 | `pure/` 9 个模块共 **16 处** 硬编码 `9540813`；4 个 `env_templates/*.json` 各 1 处；`asrnote.py` 读模板 | **漂移（沿用 S40，未修）** | 「纯算」口径被高估 |
| R13 | `deliverables/.../docs/08_边界与未解项.md` | 「已知未解项」列 4 条（关注计数/计数闸门/onboarding/校验端点） | **未列**「无 view_count 判官」「T2 是否计入浏览」「metrics unsigned vs signed 口径冲突」 | **遗漏（致命）** | 交付包在最关键的验收项上静默 |
| R14 | `docs/ACCOUNT_INVENTORY_20261115.md` 末节 | 「已用 87 个 HEALTHY 账号**启动**小眼睛曝光批量（每号 5–7 次，concurrency 5）」 | 有 564 份单账号结果 + 3 份批日志（`batch_v4` pool=75 多数成功；`batch_round2`/`batch_pool87` 多数 0/5） | **属实但无汇总** | 无成功率/计数工件，需自行聚合 |

### 8.1 硬编码 `9540813` 统计（任务指定项）

| 范围 | 文件数 | 出现次数 |
|---|---:|---:|
| `pure/*.py` | 9 | **16**（`activate`2、`anon_shield`2、`asrnote`3、`forge`1、`shield`1、`signer`1、`table_identity`1、`xvm`1、`xyter`4） |
| `pure/env_templates/*.json` | 4/5 | 各 1（`register_env_954.json` 为 0） |
| `scripts/**` | 64 | 89 |
| `docs/**` | 42 | 132 |
| `deliverables/**` | 32 | 304 |
| **合计** | **151** | **545** |

`pure/*.py` 中 `9542802` / `9.54.2` 出现次数 = **0**（纯算层完全没有新版本常量，版本切换只靠 `full_chain.PROFILE` 覆盖 UA/平台/公共参数三处）。

---

## §9 资产索引（做小眼睛必须用到的清单，命令级）

### 9.1 最小可用链（协议侧，离线→线上）

```bash
cd projects/xiaohongshu_9_54

# 0) 离线自检（0 网络）
python scripts/lead/eye_selftest.py                 # 17/17 ALL_PASS
python scripts/pure_ops/full_chain_selftest.py      # 17 项 ALL_PASS（需 emu 镜像）
python -c "import pure.eye, pure.exposure; print('ok')"

# 1) 单账号：浏览(homefeed+push) → 曝光(metrics rt3 + T2) → 可选 like/follow
python scripts/pure_ops/full_chain.py \
  --account-idx <IDX> --note <24hex> \
  --push-note <24hex> \
  --stages browse,expose --profile 9542802 --execute

# 2) 单账号：note-detail 三件套浏览（preload→imagefeed→metrics rt1/2/3，全 unsigned）
python -m scripts.lead.expo_view --idx <IDX> --note <24hex> --author <24hex> \
  --views 5 --xsec <XSEC> --gap 10

# 3) 批量曝光
python -m scripts.lead.expo_batch2 --note <24hex> --author <24hex> \
  --pool artifacts/synth/usable_pool_v3.json \
  --limit 75 --views-min 5 --views-max 7 --concurrency 4 \
  --out artifacts/logs/expo/results_expo_v5.jsonl

# 4) 每号独立 CN 出口（去重实验）
python -m scripts.lead.expo_round3 --note <24hex> --author <24hex> --limit <N>

# 5) 离线 T2 重建（用真机帧做模板，等长替换）
python scripts/lead/eye_fill.py \
  --template artifacts/device_inject/t2_raw_sid59.bin \
  --old-homefeed artifacts/device_inject/homefeed_chainC.json --old-note <old24> \
  --new-homefeed artifacts/device_inject/homefeed_chainC.json --new-note <new24> \
  --old-account "did=...,did32=...,user_id=..." \
  --new-account "did=...,did32=...,user_id=..." \
  --out artifacts/device_inject/t2_filled_x.bin \
  --metrics-out artifacts/device_inject/metrics_x.json
```

### 9.2 模块依赖图（主线）

| 层 | 模块 | 说明 |
|---|---|---|
| 业务组装 | `pure/eye.py` | 帧/槽/metrics body/tracking 提取/自检 |
| 浏览请求 | `pure/exposure.py` + `scripts/pure_ops/actions_probe.py::prep` | source 链、imagefeed query、unsigned 头 |
| 模板 | `artifacts/synth/tpl_homefeed.json`、`tpl_preload.json`、`tpl_note869.json`、`tpl_note_detail.json`、`tpl_like.json` | 真机头模板 |
| 首启模板 | `artifacts/zero_state/launch_api_templates.json`（68 条，`[24]`=homefeed） | `full_chain` 的 query 源 |
| T2 模板 | `artifacts/device_inject/t2_raw_sid*.bin`（67） | `full_chain.T2_TPL = t2_raw_sid59.bin` |
| 会话 | `scripts/pure_ops/session_store.py` + `artifacts/synth/usable_pool_v3.json`（87） | `--idx` 入口 |
| 签名 | `pure/signer.py` + `pure/lane16.py` + `pure/s1_local.py` + `pure/shield.py`/`xyter.py` | 仅 signed 路径需要 |
| 设备/engine | `scripts/pure_ops/device_activate_closure.py::engine_from_token` + `scripts/devirt/emu954.py` | 需 397MB 二进制 + emu 镜像 |
| 判官 | `scripts/lead/page_judge.py`（like）、`read_target_count.py`（like） | **无 view 判官 → 必须新建** |

### 9.3 主线缺一件：判官脚本（建议新建，不在本盘点写入范围）

需要的最小能力：给定 `note_id` + 作者会话，读「小眼睛」；发链前/后各一次；输出 `{before, after, delta, ts}`。候选接口（**均未验证，需先做发现实验**）：`/api/sns/v3/user/posted`（作者视角）、creator 中心接口、`imagefeed`/`dualfeed` 中是否新增 `view_count` 字段。

---

## 附录 A：本轮实际执行的命令与输出（可复核）

| # | 命令 | 输出 |
|---|---|---|
| 1 | `python scripts/lead/eye_selftest.py` | 17 行 PASS + `RESULT: ALL_PASS` |
| 2 | `python scripts/pure_ops/full_chain_selftest.py` | 17 项 PASS（含 `ua_9542/platform_9542/common_9542/shield_present/mini_headers`）+ `RESULT: ALL_PASS` |
| 3 | `python -c "import pure.eye; print(pure.eye.T2_MAGIC.hex())"` | `5f4cf2bb` |
| 4 | `python -c "import pure.exposure; ..."` | `ok`；`build_source_chain` 输出 `explore_feed&homefeed_recommend&<ms>+<UUID>&<ms>+<UUID>`；`metrics_body` 12 个顶层键 |
| 5 | 交付目录 `python -m scripts.pure_ops.full_chain_selftest` | `ALL_PASS`，5 项 `SKIP`（缺 `emuimg/manifest.json`） |
| 6 | `python scripts/pure_ops/full_chain.py --account-idx 1 --note <24> --tasks browse,expose` | `error: unrecognized arguments: --tasks browse,expose`（证明 R11） |
| 7 | 聚合 `artifacts/runs/*/summary.json`（176 份） | browse 176 PASS / metrics_rt3 171 PASS·3 FAIL / t2 174 / like 91 PASS·82 FAIL / follow 58 PASS·115 FAIL |
| 8 | 聚合 `artifacts/logs/expo/*.json`（564 份、634 view） | img+rt1/2/3 全 0：514；全 -103：76；全 -100：38；img0+metrics-100：6 |
| 9 | 聚合 `artifacts/runs/*/responses.jsonl`（286 份）UA/build | 9540813：1673；9542802：11；9520815：6 |
| 10 | 重组 `artifacts/eye_hook_20261115/events.jsonl` 的 homefeed `respdata`（6 事件 → 3 个唯一 base64 分块，按 off 0/7718/40486 拼接） | 68,871B，`json.loads` 成功，**10 条 item**；`track_id_mix_rank`/`ubtsecret`/`track_info`/`pk_status_info` 各 ×10；`view_count` ×0、`pre_view_count` ×0（字段名为 `likes`） |
| 11 | 全仓 `view_count`/`viewCount`/`pre_view_count` 扫描（`pure/`+`scripts/`+`deliverables/`） | **0 文件命中** |

## 附录 B：本报告的自我边界

- 未联网、未碰设备、未执行任何 `device_*` / `account_chain` / `full_chain --execute`。
- 所有「9.54.2 真机」结论均来自**既有落盘工件**（`browse_eye_20261114`、`eye_hook_20261115`、`overseas_hook_long_20261113`、`firstlaunch_9542_true_20261113`），未新增设备观测。
- 所有聚合数字均由本报告作者现算，脚本片段未落盘（按纪律只写本文件）；汇总口径已在附录 A 写明，可复算。
- 未修改任何既有文件；未写入任何记忆/索引。

---

## §10 本盘点未能核实的项（末尾清单）

| # | 项 | 为什么没核 | 下一步最小动作 |
|---|---|---|---|
| U1 | 9.54.2 上 `update_device`/`activate`/`vfc`/`login` 的线上状态 | 纪律禁止跑 `device_*`/`account_chain`/`full_chain --execute` | 单设备单次，授权窗口内执行并落 `run.json` |
| U2 | 87 个 HEALTHY 账号在 11-15 19:33 之后是否仍可用 | 未发请求 | 抽 5 个跑 `user/me`，记录 code |
| U3 | `expo_round3.py` 声称的「475 views 只有 ~52 counted」 | 全仓无对应工件；可能是 App 手读 | 向执行人确认读数来源；无源则降为 C 并重测 |
| U4 | 小眼睛在 9.54.2 的字段名/接口 | 无读接口，也没在报文里见到非零值 | 先做「发现实验」：作者号读 posted/creator 页，确认字段 |
| U5 | T2 是否计入浏览 | 只有传输层 200 | 发 T2 / 不发 T2 两格对照 + view 判官 |
| U6 | metrics 两条路径（unsigned `exposure.py` vs signed `full_chain`）哪条是真机行为 | 未做同输入 A/B | 同账号同笔记，两条各 1 次，比对响应头/体差异 |
| U7 | 交付包 `run/04_browse_expose.bat` 之外，其余 15 个 bat/sh 是否也可跑 | 只静态看了 04 | 逐条 `--help` 干跑（不 `--execute`） |
| U8 | `artifacts/browse_eye_20261114` 与 `eye_hook_20261115` 两次真机窗口的**账号身份** | 未读 `Current_XYAUUser`/会话；本轮不碰设备 | 设备侧只读一次 `cat Documents/Current_XYAUUser` |
| U9 | 67 份 T2 模板中哪些是 9.54.2 原生（帧内 `discovery-9.54.2`） | 只抽查了 sid59/sid63 等少数 | 逐份解帧统计帧内版本串 |
| U10 | `pure/env_templates/*.json` 的 9540813 是否影响 9.54.2 线上 | 需要 emu 镜像 + 实际发送 | 用 `--profile 9542802` 跑一次 update_device，看是否 200 |
| U11 | 606 个 run 中非 `summary.json` 的 430 个是否含有效线上证据 | 只聚合了 176 个有 summary 的 | 按 mtime/文件集合分类剩余 430 个 |
| U12 | AUDIT1113 §5 的 S1–S48 在 11-14/11-15 是否已有修复 | 未逐条复核 | 优先复核 S1/S2/S4/S5/S19/S40 |

---
