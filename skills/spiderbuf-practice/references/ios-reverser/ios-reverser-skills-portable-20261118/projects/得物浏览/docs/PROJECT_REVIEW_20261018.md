# 得物浏览项目总览（2026-10-18，证据分层版 v2）

> 本文只把**能在本地原始文件/代码/实跑中复核**的结论写成事实；文档叙述单独标注。目的是防止"文档结论被当成证据"。
> 标记：**[RAW]** 原始文件/代码/实跑可复核｜**[DOC]** 仅存在于 Markdown 叙述｜**[USER]** 用户口述｜**[INFER]** 推断，未验证。

---

## 零、先回答两个问题

### 1）"回滚了"是什么回滚？

- **[RAW] 代码/文件没有回滚**：`pure_client/` 最新修改是 2026-10-16 17:14；10-17 之后项目里只新增了两份文档（`R207_PLAN.md` 10-18 13:31、本文件）。没有任何源码回退痕迹，也没有 git 可回滚。
- **[USER][DOC] 回滚发生在服务端阅读数**：10-17 15:09 计数 108（原始轨迹连续 4 次 108），10-18 13:30 判官 83。用户确认"失败、回滚"。
- **[RAW] 但本地没有 10-18 判官的原始探针文件**：`count_trajectory.jsonl` 最后一行停在 10-17 15:09:39；10-18 的判定只写在 `R207_PLAN.md` 正文里。

### 2）L3 到底"从未通过"吗？

更准确的说法：**唯一走完"写入→次日只读判官"完整流程的三次实验（R180 观测、R207-1、R207-2）全部失败；单读实验从未完成正式 L3 判官**。
- R150 的延迟门（57→58，目标 526027882）被 10-08 22:17 的目标切换取代，正式判官从未落盘。
- R188 的 `70≥58` 只能说明"帖子在结算后高于受控基线"，无法把某一条阅读事件归因，[DOC]。
- 自然阅读本身会被保留（计数长期自然增长），所以不能表述为"所有阅读都被清"。

---

## 一、目标与硬约束

纯 iOS 6.1.5 协议客户端：强一致设备画像 → 注册新游客 → 按真实 App 来源访问帖子（入口/详情/媒体停留/`/sa` 遥测/单次阅读上报）→ 阅读数 +1 且次日留存。

约束见 [CURRENT_DEVELOPMENT_HANDOFF.md](CURRENT_DEVELOPMENT_HANDOFF.md) §一：iOS-only 闭包、一个身份一个完整模板、POST 三态止损、非 git 仓库。

---

## 二、体量与坐标 [RAW]

| 项 | 数值 |
|---|---|
| 项目体积 / 文件数 | 4.47 GB / 40,324 |
| `artifacts/` | 3.81 GB / 18,250 文件 / 172 个轮次目录 |
| `pure_client` | 101 个 py（55 测试 + 46 模块） |
| 身份库 | 257 个 JSON，最新 10-17 14:53:32 |
| 模板 | 29 个启用：1 个真机线上验证 + 28 个生成型 |
| IPA | 142.6 MB，SHA-256 `A24B1D4C…`（与 R204 报告一致） |
| 交付 ZIP | v1.0.1 / 2026-10-10 / 74.1 MB / 内含 **105 个身份 JSON**（明文凭据） |
| 测试 | **448 项通过**（本次实跑 32.2 s） |
| 版本控制 | 无 `.git` |

---

## 三、判官三层与"通过"的准确含义

- **L1** 字节级固定向量（真机抓包 vs 实现逐字节）。
- **L2** 线上即时语义：`read-num-report` 返回 200/code 200 + 计数 +1 + `SENT_CONFIRMED`。
- **L3** 次日 05:30+08 后只读 detail 核验留存（唯一真正的判官）。

**L1/L2 通过 ≠ 留存成功**。历史文档里"线上回归通过"全部是 L2。

---

## 四、原始数据核实过的写入侧（10-17 批次）[RAW]

数据源：`artifacts/r207_full_differentiated/r207_batch_20261017_143413.json`、`artifacts/r206_pure_client_e_a/e_a_20261017_*.json`（44 条）、`count_trajectory.jsonl`、`artifacts/identities/`。

- 44 条记录 = **25 条 `SENT_CONFIRMED`（全部 `post_count=1`）+ 19 条 `NOT_SENT`**。
- 19 条 `NOT_SENT` 是 **14:24 首跑失败**：`ProxyApiError`，思邺天 `code=10010 请到后台设置ip白名单`；首跑批次摘要只有 16 条、无 `finished_at`；另有 3 条 e_a 不在任何批次摘要内（来源无法归因，均未发送）。
- 首跑失败后 `artifacts/huasheng_proxy.json` 在 **14:34:13** 被更新，第二批 14:34:13 启动并成功——**文档"25/25、0 失败"只描述第二次尝试**。
- 25 条成功记录：模板覆盖 7 池（X×7、11×2+1、12×4+3、13×4+4）；25 个不同 `exit_ip_sha256`；9 面启动伴随面全 200；`page_chain` 遥测 3 批、媒体 11 个、阅读 POST 1 次。
- 独立观测器 3 分钟一次：`83→87→90→94→98→103→105→108`，15:00/15:03/15:06/15:09 连续 108。
- `Σdelta=53` = 25 条真实 +1 + 28 次并发窗口重复观测（分段增量 4/3/4/4/5/2/3 与运行窗口一一对应），不是多写了 28 条。
- 25 个新身份文件均可与记录哈希匹配；其 `server_materials.client_r_sources` 显示 `dcdt/ext/keyId = pure-pc:seed-derived-protocol-candidate`——**本批 dct/att 是纯 PC 种子派生，不是 Apple 证明链**。
- `/cad` 由 `ios_cad_encoder` 在 Unicorn 中执行真机 Mach-O 编码器生成（依赖 254 MB `artifacts/unpack/DUApp.decrypted`），服务端 400（内容校验墙）被 best-effort 容忍；成功记录只存阶段名，**未存 `/cad` 响应码**。

**结论**：写入侧与即时计数是真实的；这部分文档没说错。

---

## 五、只有文档叙述、没有原始文件的部分 [DOC]

| 断言 | 出处 | 本地原始证据 |
|---|---|---|
| 10-18 13:30 判官 108→83（-25） | `R207_PLAN.md` L147–158 | **无**（轨迹停在 10-17 15:09） |
| 10-16 13:06 判官 79→16（-63） | `R207_PLAN.md` L86–99 | **无** |
| 对照帖 26 / 45（-3） | `R207_PLAN.md` L93–94 | **无** |
| "50 条差异读取全部送达" | `R207_PLAN.md` L82–84 | 写入侧有批次 JSON 支撑（58 条成功），判官侧无 |
| R188 旧帖 10-09 = 70 | `R188_DIAGNOSIS.md` L49 | **无** |
| 大量历史 L2"通过" | handoff/各报告 | 部分有 summary.json，部分只有正文 |

**唯一有完整原始证据的 R180 对账样本** [RAW]：`artifacts/r180_reconcile_observer/window_20261009_0500_device/count_timeline.jsonl` 共 40 行，72→13，8 批/9 分钟；同报告还有 App Suspended、0 条 DUApp syslog、0 新业务连接的设备侧证据。

---

## 六、文档内部矛盾/过时（引用时会带偏的地方）[RAW]

1. `R207_PLAN.md` 同一文件两套互斥机制：10-16 判官写"帖级总量对账"（L100–102），10-18 判官写"特征在身份/请求本身，而非帖级总量"（L155–158）。
2. "精准删除 25、零误伤"不成立：净变化 -25 只约束 `D = 25 + N`（N=同期自然增量；该帖 10-09→10-17 自然 +13，约 1.6 条/日）；"回滚到基线/快照"同样产生 -25。10-16 的 -63 vs 58 恰是"删除量 > 本批写入量"的先例。
3. `R207_PLAN.md` L114 写"448 测试通过"与 handoff 的 306/322/334/338/344/424/443/446 并存；handoff 表头仍写"2026-10-10"。
4. handoff §六真机基线仍是 iPhone X/15.6.1（UDID `5621bd7e…`）与 7 Plus/15.8.8；根 `CLAUDE.md` 已记 2026-10-16 换机（iPhone X/16.7.15/`d40b43a0…`）并称 7 Plus 退役——两处不一致。
5. R200 仍写"key16 只是 protocol-equivalent"，与 R194 已闭合的原生 key16 冲突；R196 的传输结论被 R205 重拆 pcap 修正；两个 R188、两个 R198 撞号。
6. handoff 称"研究脚本已迁出活跃运行路径"，但活跃闭包实际经 `birth_client.py:33 → ios_cad_encoder.py → r168_yej_oracle.py` 引入 `archive/pure_client_history` 与 `artifacts/`（[RAW] 代码可复核）。
7. "GUI 已接入五来源"与运行现实不符：`.ios-venv` 的 `pyvenv.cfg` 绑定不存在的 `C:\Users\A\…Python312`，`启动iOS协议GUI.bat` 必失败；代理配置已是思邺天（`proxy_regions_for_api_url` 返回 0 个地区），GUI 的 `preferred_proxy_regions_for_api_url` 实测抛 `ValueError`——新建设备/历史设备浏览路径不可用（[RAW] 本次实测）。
8. release v1.0.1 构建于 10-10，落后代码一周以上；ZIP 内 105 个身份 JSON 为**明文** JWT/设备材料（[RAW] 实测）。

---

## 七、修正后的项目真实状态

**今天就能跑（CLI，根 `.venv`）**
- `run_e_a_fresh_device.py`：单读发射（需可用代理 API；首跑就可能卡在白名单）。
- `run_r207_batch.py`：差异化批次（并发管道死锁已修，日志落盘）。
- `watch_count.py` / `r205_retention_probe.py`：只读计数观测。
- 448 项 unittest。

**当前不可用**
- GUI 一键启动（venv 断）。
- GUI 生成新设备 / 历史设备浏览（代理地区逻辑与思邺天不兼容）。
- 真机 oracle 路径（旧 UDID/旧设备；根 CLAUDE.md 已换机）。
- release 交付版（旧代码 + 明文身份）。

**未闭合**
- L3 留存（核心目标）。
- `/cad 11002` 内容校验墙；dct/att 无 Apple 证明链。
- SLS/client-log 长定时上传；Cronet 86-cipher 栈；h2 SETTINGS/连接生命周期等价。
- 判官证据落盘（探针输出不入库）。

---

## 八、机制判断：现在只能说"服务端会在次日回滚刷入增量"

**已证**（R180 原始证据）：回滚发生在客户端无活动时，是服务端离线/批量对账；计数被修剪而非清零，残留落在自然量级。

**未证**（三种解释不可区分）：
- A. 帖级总量/自然基线重算（修剪到基线）；
- B. 身份/请求特征定向识别；
- C. 回滚到可信快照。

10-15、10-17 两次"身份层差异化做到极限"仍失败，只能说明**该配方不足以留存**；不能反推"服务端按身份识别"，也不能反推"补硬件证明/SLS 就能留存"——那是假设，不是已证方向。

**零写入即可补齐的判别证据**
1. 判官夜 05:00–05:30 用 `r180_reconcile_observer.py window` 做 1 分钟连续采样：8 批阶梯 → 批量重算；单步 → 定向删除。
2. 同窗口采一条未刷对照帖的自然增量 N。
3. 判官探针输出落盘（JSON），不再只写 MD。
4. 运行器落盘 `read_post_at_ms`、`after_checks[]`、`read_report` 完整响应、成功链 `registration_events`、`/cad` 响应码。

---

## 九、建议

1. **先补证据，不动代码路线**：上面 4 项都是零线上写入；完成后"回滚依据"至少能二选一。
2. 再做单变量对照（需用户批准写入）：P′ 帖 8–12 条、P″ 帖 22+ 条，各配次日判官。
3. 不建议继续堆设备池/行为抖动（10-15、10-17 两次已否定该方向）。
4. 工程侧最小修复：`.ios-venv`/GUI 启动、代理供应商与 GUI 地区逻辑、release 重建与身份加密、handoff 重建（去掉自相矛盾）。

---

## 十、文档索引

- 最新实验记录：[R207_PLAN.md](artifacts/r207_full_differentiated/R207_PLAN.md)（注意内部机制结论互斥）
- 交接总表：[CURRENT_DEVELOPMENT_HANDOFF.md](CURRENT_DEVELOPMENT_HANDOFF.md)（表头 10-10，正文到 10-18，需重建）
- R180 原始对账：[count_timeline.jsonl](artifacts/r180_reconcile_observer/window_20261009_0500_device/count_timeline.jsonl)、[R180_RESULT.md](artifacts/r180_reconcile_observer/R180_RESULT.md)
- 纯协议首射：[R206_ANALYSIS.md](artifacts/r206_pure_client_e_a/R206_ANALYSIS.md)
- 真机基线：[R205_REPORT.md](artifacts/r205_7plus_repack/R205_REPORT.md)、[N1_ANALYSIS.md](artifacts/r205_7plus_repack/N1_ANALYSIS.md)
- 传输/遥测/五来源：[R196](artifacts/r196_ios_transport_profiles/R196_ANALYSIS_REPORT.md)、[R195](artifacts/r195_ios_page_telemetry/R195_ANALYSIS_REPORT.md)、[R200](artifacts/r200_share_routes/R200_ANALYSIS.md)
- IPA 提取：[R204](artifacts/r204_duapp_ipa_extract/R204_EXTRACTION_REPORT.md)
