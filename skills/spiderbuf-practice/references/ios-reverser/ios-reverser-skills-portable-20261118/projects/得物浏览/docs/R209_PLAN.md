# R209 设备证明留存实验协议（A 真机证明臂 / B 纯 PC 合成臂）

- 状态：**离线准备完成，未执行**（本文件与运行器/判官采样器均为离线产物）
- 日期：2026-10-18（Asia/Shanghai）；执行日期记为 D，判官日期 D+1（建议 D=2026-10-19，D+1=2026-10-20）
- 角色：r209-harness（task-5）；执行者待定；依赖 task-4「真机 oracle 稳定性加固」结论
- 证据标记：**[RAW]** 原始文件/实跑可复核｜**[DOC]** 仅文档叙述｜**[INFER]** 推断｜**[NOT-OBSERVED]** 未观察

---

## 0. 一句话

在同一台物理设备、同一模板、同一入口/行为/代理配方下，只把「注册时的设备证明来源」换成
**真机 mint 的 dct/att + 真机 `/cad`（A 臂）** 与 **现状纯 PC 合成（B 臂）**，各在两条自然
基线接近的帖子上写入 8–10 条**单读**，然后用「次日 05:30+08 后只读计数 + 03:30–05:30
1 分钟连续采样 + 未刷对照帖自然增量 N」这一套原始落盘的 L3 判官，判断设备证明是否影响留存。

R209 是**第一次**把「真机证明」作为自变量做留存实验：历史 10-15（58 条 20→79→16）、
10-17（25 条 83→108→83）两次写入侧的 dct/att 都是**纯 PC 种子派生**，而 R208-B 只证明了
真机材料在**即时链**被服务端接受，从未做次日留存判官。

---

## 1. 证据基础与缺口（为什么是这个设计）

| # | 事实 | 证据 | 对 R209 的含义 |
|---|---|---|---|
| 1 | 真机 dct（2257 B）/att（5349 B）+ 真机 `/cad`（963 B）在纯协议注册链被即时接受：`/cad=200 "2success"`、`/call`/`/r×3 = c 10000`、JWT 680 B verified | `artifacts/r208_device_backed/REPORT.md` §0/§4 [RAW] | A 臂的**即时链可行性已具备**；R209 不需要重新证明"能否被接受"，只测留存 |
| 2 | `/r(dct)`、`/r(att)` 的 `c=10000` 对材料真实性**无判别力**：R171 纯 PC 合成同码，R208 原生链同码 | 同上 §5 反例表 [RAW] | **不能用即时码判设备证明的价值**；L3 才是判官 |
| 3 | `/cad` 的 `2success` 是强内容判官（R171/R172 变异矩阵：11002/11001；784 B 模式只给 `success`） | 同上 §0.1 第 2 条 [RAW] | A 臂 `/cad` 必须 `2success`，否则 A 臂当场失败（不降级、不重试） |
| 4 | 历史两次 L3 全清：10-15 20→79→16（-63）；10-17 83→108→83（-25） | `artifacts/r207_full_differentiated/R207_PLAN.md` L55–108、L135–158 [DOC]（判官数字只有 MD，无原始探针文件） | 本次**必须原始落盘**判官轨迹；两根历史臂的证明来源都是纯 PC |
| 5 | R180 有完整原始对账证据：72→13，05:18–05:27 八批阶梯下跌，客户端无活动 | `artifacts/r180_reconcile_observer/window_20261009_0500_device/count_timeline.jsonl`（40 行）[RAW] | 03:30–05:30 连续采样可区分"批量重算形态 vs 定向删除形态" |
| 6 | 用户现场经验：「十几个可能留存，>20 全掉」 | `docs/PROJECT_REVIEW_20261018.md` §五 [USER]（未经受控复验） | 单帖 8–10 条落在可测区间；22+ 复验是 R209 之后的独立实验 |
| 7 | 判官侧只有 MD、无原始文件 | `PROJECT_REVIEW_20261018.md` §零/§五 [RAW] | R209 判官 JSON + JSONL + sha256 全部落盘（本协议 §4.3） |

**缺口**：L3 留存实验从未测过「真机证明」这个变量。R209 只回答这一个问题。

---

## 2. 双臂设计

### 2.1 变量与常量

| | A 臂（device-proof） | B 臂（synthetic） |
|---|---|---|
| 证明来源 | 真机 `IosHardwareAttestationProvider`：`DCDevice.generateToken`（本机实测 2257 B）+ `DCAppAttestService.generateKey/attestKey`（5349 B），每次注册全新 mint | `PurePcAttestationProvider(seed)`：种子派生 dct/att（2321 B 形态，R171/R207 同款） |
| `/cad` | 真机 DUApp 原生编码器、R175 同机 fixture，963 B 级 → 期望 200 `2success`（失败即 A 臂失败） | `ios_cad_encoder`（Unicorn 执行真机 Mach-O）合成的首装体 → 服务端 400 内容校验按设计 best-effort 容忍 |
| JWT | `verified` 必须成立（uuid==本地 profile） | 同 A |
| 身份 | 每条读取一个全新 seed/游客身份 | 同 A |
| 模板 | **固定 `iphone_x_d22_ios_15_6_1`（iPhone X / D22AP / iOS 15.6.1）** | **同 A（固定）** |
| 入口 | `direct_share` | 同 A |
| 行为 | 停留 18–40s、初始延迟 2–9s、滑动 1.5–4s、滚动 2–6 步/停顿 0.6–1.8s | 同 A（同一区间，逐条随机） |
| 出生-阅读间隔 | 30–150s | 同 A |
| 读取条数 | 默认 9（允许 8–10），单帖 ≤10 | 同 A |
| read POST | 每条恰好 1 次 | 同 A |
| 代理 | 思邺天，每条独立提取并验证出口 | 同 A |
| 传输 | 同模板 TLS profile（`ios_custom_tls_client_for`） | 同 A |

**为什么模板锁定 iPhone X/15.6.1**：真机 `/cad` 编码器的已验证 fixture 只覆盖
`r175_same_phone_iphone_x_d22_ios_15_6_1`（`ios_hardware_cad.build_same_phone_cad_plain` 对
不匹配模板直接抛错）。若 B 臂用 7 模板池，模板会成为第二个自变量，A/B 差异不可归因。
R207 的「设备池随机」轴已被 10-15/10-17 两次失败否定，不需要在 R209 重复。

**A 臂是"证明 bundle"而非单一材料**：A 同时换了 dct/att 与 `/cad`。R209 无法把留存差异
归因到三者中的某一个（要做需第三臂：真机 dct/att + 合成 /cad）；这一点在 §9 局限中明写。

### 2.2 两条帖子与备选（执行时先只读探针再定）

R209 要求 A/B 两帖自然基线尽量接近，先只读探针取基线，再**随机分配** A/B 臂（避免把
较低基线固定给某一臂）。候选池与历史计数：

| 帖 contentId | 历史计数（日期） | 最近写入历史 | 选取理由/风险 |
|---|---|---|---|
| 528188360 | 16（10-16 判官）；79 收盘（10-15） | R180（10-09）、E-A（10-15）、R207-1（10-15 58 条） | 原始证据最全的帖子；**历史污染最重**（3 次刷入），只作为候选，若被选中需在报告标注污染 |
| 535465130 | 26（10-15、10-16 两次探针持平） | 无写入记录 | **首选对照帖**：自然稳定、无污染 |
| 529435650 | 45（10-16；前一日 48，-3 自然修剪） | 无写入记录 | 中基线候选/对照备选；有自然修剪先例，N 估计需记录 |
| 535413454 | 19（10-06，R189 author_profile） | R189（10-06 1 条读取） | 中低基线候选；久未复测，需现场基线 |
| 526027882 | 83（10-18 判官回滚后） | R207-2（10-17 25 条） | 大基线备选（若低基线候选全部失效）；判官噪声最大 |

**执行时选帖流程**（`judge_sampler.py baseline` 自动完成，见 §4.2）：

1. 对候选池（默认上述 5 条）各做 2 次只读 detail 探针，间隔 60 s，记录 `read_count` 与漂移；
2. 剔除 `read_count` 非整数、< 15、或两次漂移 ≠0 的帖子；
3. 在剩余帖中选 **|A-B 基线差| 最小** 的一对（同差时取基线更低者）；差 > 15 时降级并写 warning；
4. 用固定 seed（默认 20261019）随机决定哪条是 A、哪条是 B，写 `assignment_seed` 以便复核；
5. 对照帖 = 剩余候选中基线最接近 A/B 均值、且探针稳定的一条；
6. 其余可用帖按接近程度列为**备选**（`backup_posts`），冻结信息写入 baseline JSON 的 `freeze`。

**备选轮换规则**：写入开始前若基线探针漂移/帖子被限流/其它实验占用了选中帖，可整对换到
备选帖（换帖后重新取基线并重新随机分臂，记录原因）；**写入开始后禁止换帖**（会造成判官混帖）。

**对照帖**：一条**未刷**的第三条帖，同窗口同频采样，用于估计自然增量 N：
`N = control_final − control_baseline`。N 用于把 A/B 的 `raw_delta` 校正成
`excess = raw_delta − N`（见 §4.4）。控制帖与 A/B 的活跃度不可能完全相同，N 的帖间代表性
是 R209 的主要统计局限之一。

### 2.3 每条读取的完整链（两条臂相同）

```
全新 seed → 代理提取+出口验证 → 传输(模板 TLS) → 注册:
  /o → /n → /cad → client/init → /call → /r(mac) → [/r(dct) → /r(att)]
  → JWT 校验(uuid==profile, status=verified)
→ 出生间隔 30–150s
→ direct_share 路由 → 详情 before 计数 → 媒体/伴随页/遥测 → 停留/滑动/滚动
→ 1 次 read POST → 3 次内 after 复查(2s/2s) → 记录 delta
```

判据：`delivery_state=SENT_CONFIRMED` 且 `delta=1` 才算**已写入**；`NOT_SENT` 不补发；
`SENT_UNCERTAIN` 立即停整臂（§5）。注册链任一阶段失败即 `NOT_SENT`（未发阅读 POST）。

---

## 3. 时间线（D 日写入 / D+1 判官）

| 时间 | 动作 | 输出 |
|---|---|---|
| D 20:00 前 | 预检（见 `REPORT_PREP.md` §3）：task-4 稳定性结论、设备 attach、代理、基线、写入授权 | `r209_preflight_<arm>_<ts>.json` |
| D 20:00–20:30 | `judge_sampler.py baseline` 取候选基线并冻结 A/B/control | `judge_baseline_<ts>.json` |
| D 21:00 前 | 写入授权确认（`--i-confirm-write-authorization` 人工门） | — |
| D 21:30–00:30 | 先 A 臂后 B 臂（各 9 条，每条间隔 60–240s）；A 臂中途设备崩溃则停 A、B 照跑 | `r209_run_A_*.json` / `r209_batch_A_*.json` / B 同名 |
| D 23:30 左右 | 写后只读计数快照（可选，只读；不参与正式判官） | 记录在 batch 摘要 `post_batch_probe`（可选补） |
| **D+1 03:30–05:30** | `judge_sampler.py window`：A/B/control 三帖 1 分钟连续采样、分文件落盘 | `count_timeline_<content>_<ts>.jsonl` + `judge_window_<ts>.json` |
| **D+1 05:35** | `judge_sampler.py final` 正式判官（含对照 N 校正 + 结局矩阵） | `judge_final_<ts>.json` |
| D+1 13:00 | 复核判官（同命令再跑一次，防"延迟到午后"的二次对账） | `judge_final_<ts2>.json`（复核） |

为什么窗口从 03:30 开始：R180 的批量回滚发生在 05:18–05:27，05:30 才判官会漏掉形态；提前到
03:30 可以同时捕获"凌晨静默期批量重算"与"更早的定向删除"两种形态。窗口内**只读**，历史
证据（R180 40 次连续探针、R207 全程探针）显示 detail GET 不增加计数。

---

## 4. 判官设计

### 4.1 三层判官与本实验对应

| 层 | 判官 | R209 是否使用 |
|---|---|---|
| L1 | 固定输入逐字节对拍（真机抓包 vs 实现） | 不单独做；A 臂材料真实性沿用 R208-B 离线结构核验 |
| L2 | 线上即时语义（read POST 200/code 200、delta=1、SENT_CONFIRMED） | 用作**写入确认**，不是留存结论 |
| **L3** | **次日 05:30+08 后只读 detail 计数 + 窗口形态 + 对照 N** | **唯一留存判官** |

L2 通过 ≠ 留存；R208 已证明真机材料即时被接受但未测留存。

### 4.2 判官采样器（`judge_sampler.py`，只读）

| 子命令 | 作用 | 关键落盘字段 |
|---|---|---|
| `baseline` | 候选池各 2 次 probe（间隔 60s）→ 选 A/B/control → 冻结 | `posts[content].{read_count,drift,stable,probes[]}`、`selection.{arm_a_post,arm_b_post,control_post,assignment_seed,pair_gap}`、`freeze` |
| `window` | 03:30–05:30 每 60s 对 A/B/control 各一次 detail GET；**每帖独立** `count_timeline_<content>_<ts>.jsonl`，行内带 `content_id` | `posts[content].{first,last,minimum,maximum,transitions[],negative_transition_observed}`、`reconciliation_shape`、文件 sha256 |
| `final` | 每帖 2 次 probe（间隔 10s）→ 基线对比 → 对照 N 校正 → 结局矩阵 | `counts.{baseline,final}`、`control.natural_increment_N`、`arms.{A,B}.{raw_delta,control_adjusted_excess,outcome}`、`matrix_decision`、`window_evidence` |

约束：

- **零写入**：只发 detail GET，不调用 read-num-report、不建身份、不改帖子；每行 `read_report_sent=false`。
- **禁止混帖**：每个 content_id 一条独立 timeline 文件，judge JSON 按帖分节；`mixed_posts=false` 固定写入汇总。
- **原始落盘**：采样行逐行 append + flush；汇总 JSON 原子写；记录每文件 bytes/sha256；
  这直接补上 `PROJECT_REVIEW_20261018.md` §八第 3/4 项（判官探针输出落盘）。
- 判官身份固定 `UUIDe8f9a27a2d771ae2f0b2ca0280816e23`（R207 同一只读观测身份，JWT 有效期至
  2027-10-10；`baseline`/`window`/`final` 的 dry-run 会离线核验身份文件与过期时间）。

### 4.3 自然增量 N 与校正

```
N       = control_final − control_baseline            # 同窗口/同频采样的未刷对照帖
d_arm   = final_arm − baseline_arm                    # A/B 各自原始变化
excess  = d_arm − N                                   # 归因于本臂写入的净增量（估计）
outcome = FULL     if excess >= writes − 1
          PARTIAL  if 1 < excess < writes − 1
          NONE     if excess <= 1
          INVALID  if writes <= 0 或计数缺失
```

- `writes` 取该臂 batch 摘要的 `totals.sent_confirmed`（`final --batch-a/--batch-b`），不取计划条数。
- `|N| > 5` 时 `final` 输出 `control.noise_warning=true`，判官结论必须带注释；`final` 同时检查
  `judge_after_0530`，早于 05:30 会写 warning 并要求 05:30 后重跑。
- 窗口形态（`reconciliation_shape`）作为佐证：**多次阶梯下跌**→批量重算形态；**单步下跌**→
  定向删除形态；**无下跌**→本窗口无对账动作。形态不单独判"证明有效/无效"，但会写进
  `judge_final.window_evidence`，供解释 -writes 幅度与对照噪声。

### 4.4 三种结局矩阵（主判官）

| 结局 | 观测条件（对照 N 校正后） | 结论 | 下一步 |
|---|---|---|---|
| **#1 A 留 / B 清** | A `excess ≥ writes−1`；B `excess ≤ 1` | **设备证明影响留存**（方向成立） | 复核窗口形态与 N；固化真机证明配方，再做 A 单臂 22+ 条容量实验 |
| **#2 A 清 / B 清** | 两臂 `excess ≤ 1` | **在本量级设备证明不影响留存**；回滚更可能来自帖级/网络/SLS 等其它面 | 回到 `PROJECT_REVIEW_20261018` §八三种不可区分解释；优先补 SLS/client-log 与帖级总量对照 |
| **#3 A 留 / B 留** | 两臂 `excess ≥ writes−1` | **量未到阈值**（8–10 条/帖低于清除阈值）；本次未测到证明差异 | 进入 22+ 条复验（先 B 再 A）或跨帖分散实验 |

扩展格（必须如实记录，不强行套主矩阵）：

| 结局 | 含义 | 处理 |
|---|---|---|
| A PARTIAL / B NONE | 证明方向证据但留存率不满 | 报告 `excess/writes` 留存率；窗口形态 + 单臂加量复测 |
| A NONE / B FULL | 与"证明有效"相反 | 先排查执行/判官误差（实际写入条数、对照噪声、帖子历史污染），不直接下反向结论 |
| 两臂 PARTIAL | 方向不可判 | 扩量或换帖重复；核对 N 与实际 writes |
| 任一 INVALID | 判官数据缺失 | 不入矩阵；修数据后重跑判官（只读，无写入代价） |

**归因边界**：结局 #1/#2/#3 只能说明"在本帖、本量级、本执行条件下，设备证明这个 bundle
对留存的影响方向"；不能外推为"服务端验签通过/不通过"，也不能区分 dct、att、`/cad` 三者
各自的贡献（§9）。

---

## 5. 止损与纪律

| 触发 | 动作 |
|---|---|
| 单条 `NOT_SENT`（注册/证明/代理/网络失败，未发 read POST） | **不补发、不重试**；记录后继续下一条；累计 2 条即停本臂 |
| 单条 `SENT_UNCERTAIN`（read POST 已发但业务结果不可判定） | **立即停整臂**（含后续计划条数），保留原始响应与阶段记录 |
| 失败率 > 1/3 | 停本臂（`--max-failure-rate 0.34`） |
| A 臂设备桥接风险（`真机`/`Frida`/`attach_existing`/`/cad` 相关错误、App 崩溃） | **立即停 A 臂**，不 spawn/kill/重装/清状态；记录后交人工决定是否恢复设备 |
| A 臂 `/cad` 非 `2success`（400/11001/11002/success） | A 臂当场失败并停止：真机内容判官不成立时，A 臂不再是"真机证明臂" |
| A 臂 `/call`/`/r(*)` 非 `c=10000` | 同上失败停止（服务端拒绝真机材料，说明服务端状态已变，需重做 R208-B 式即时验证） |
| 超过 `--max-minutes 120`（单臂） | 停本臂，记录 `stopped_early=max_minutes` |
| 单帖写入 >10 条 / 两臂合计 >20 条 / 超过冻结帖 | 运行器拒绝启动（`--count` 上限硬校验）；执行者不得绕过 |
| 一次消耗性材料（mint 出的 dct/att） | 一身份一用，不重放、不跨身份复用 |
| 同一请求同字节 | 最多 3 次（含首次），R209 本身不设自动重发；代理 `acquire_verified` 内部 ≤3 次属既有边界 |
| 判官探针 | 只读；03:30–05:30 窗口内人工不得碰 A/B/control 任何写入路径，不得用其它实验复用这三帖 |
| 帖子冻结 | baseline 冻结后至 final 完成前，A/B/control 三帖禁止任何其它写入；发现冻结后异常计数变化→记入报告，判官结论标注 |

**授权门**：运行器真实批次必须带 `--i-confirm-write-authorization`，且执行前需用户/Lead
明确批准本次写入条数与两帖；无授权时运行器直接 exit 2，不建连。

---

## 6. 预算

| 项 | A 臂 | B 臂 | 合计 |
|---|---|---|---|
| 写入读取（read POST） | 9（8–10） | 9（8–10） | 18（≤20） |
| 每臂 HTTP 请求（估） | 261–396 | 261–396 | 522–792 |
| 每臂耗时（估） | 47–74 min | 45–65 min | ~2 h（含错峰） |
| 设备动作 | 9 mint + 9 attest + 9 /cad 编码（+预检 1 次 mint/编码） | 0（离线 Unicorn 编码 9 次） | 仅 A 臂依赖设备 |
| 代理提取 | 9（每条 1 次） | 9 | 18（思邺天频控/白名单风险） |
| 判官只读请求 | baseline 10 + window 363 + final 6 ≈ **379**（三帖窗口） | | |
| 落盘 | 每臂 9 条 run JSON + 1 batch JSON + 判官 JSON/JSONL（每条读取 20–100 KB 量级） | | |

设备动作预算说明：`mint` 与 `/cad` 编码是 R208-B 已跑通的同一桥接路径；R209 把 mint 次数从
2 提高到 ~10，**必须先有 task-4 的稳定性结论**（§8 预检第 1 项）。

---

## 7. 交付物与命名（全部在 `artifacts/r209_device_proof/`）

| 文件 | 来源 | 内容 |
|---|---|---|
| `run_r209_ab.py` | 本任务 | A/B 双臂运行器（device-proof / synthetic），`--dry-run` / `--preflight` |
| `judge_sampler.py` | 本任务 | 判官采样器（baseline/window/final），只读、分帖落盘 |
| `REPORT_PREP.md` | 本任务 | 用法、预检清单、风险 |
| `r209_run_<arm>_<NN>_<ts>.json` | 执行 | 每条读取：before/after/delta、模板、证明来源、`read_post_at_ms`、`after_checks[]`、`read_report` 完整响应、注册链逐阶段 status/响应摘要、HTTP 路径计数 |
| `r209_batch_<arm>_<ts>.json` | 执行 | 逐条时间戳 + 逐条 delivery_state + totals + 止损原因 |
| `judge_baseline_<ts>.json` | 判官 | 候选基线、A/B/control、随机分臂、冻结信息 |
| `count_timeline_<content>_<ts>.jsonl` | 判官 | 每帖 1 分钟原始采样（带 content_id） |
| `judge_window_<ts>.json` | 判官 | 窗口形态、逐帖首末/最小/转移、文件 sha256 |
| `judge_final_<ts>.json` | 判官 | 基线/终值、对照 N、A/B outcome、矩阵决策、窗口证据 |
| `r209_preflight_<arm>_<ts>.json` | 执行 | 预检结果（设备/代理/离线依赖） |

所有记录 `secrets_included=false`；响应敏感字段（k/stoken/sm/adk/achl/et/dcdt/ext/keyId 等）
按 R208 规则脱敏为长度+sha256；身份只存 uuid sha256 前缀。

---

## 8. 执行前置条件（详见 `REPORT_PREP.md` §3）

1. **task-4 稳定性结论**：常驻 mint 会话连续 3 次 mint 后 App PID 不变、无新 crash report；
   未给出"可进入批量"结论前 A 臂不得执行（B 臂不依赖设备，可独立执行）。
2. **设备就绪**：iPhone 7 Plus / iOS 15.8.8 / UDID `RETIRED_DEVICE_UDID…`，DUApp 6.1.5.510 已在前台运行，
   Frida relay `127.0.0.1:27146`（禁 27042）；attach-only，不 spawn/kill。
3. **代理可用**：思邺天 API 提取成功且出口验证通过（历史上出现过 `code=10010 请到后台设置
   ip 白名单`，需先排除）。
4. **基线已取并冻结**（`judge_baseline_*.json`），A/B/control 三帖确认无其它实验占用。
5. **写入授权**：用户/Lead 明确批准本实验的两帖与条数（默认各 9 条）。
6. **判官时段**：D+1 03:30–05:30 必须有人/进程值守跑 `window`；05:35 跑 `final`；13:00 复核。
7. **B 臂离线依赖**：`artifacts/unpack/DUApp.decrypted`（266,655,216 B）与 `unicorn` 可用。

---

## 9. 已知混杂与局限（必须随判官结论一起读）

1. **A 臂是 bundle**：dct/att 与 `/cad` 同时变化，无法归因到单一材料；跨模型（物理 7 Plus
   vs profile 声明 iPhone X）仍是既知变量。
2. **两帖不同**：自然活跃度/历史污染不可能完全一致；N 只有一条对照帖，帖间代表性有限。
   528188360 历史被刷 3 次，若被选中需单独标注。
3. **写读时段不同步**：A 臂先跑、B 臂后跑，两臂相差约 1 小时；跨夜对账时点相同，但对账窗口
   内的相对先后可能影响"最新簇"识别（历史机制两种解释都未排除）。
4. **单次实验**：每臂 9 条只有一次成败，不能给概率；结局 #2 不能证明"证明无效到永远"，
   只能证明"本条件下影响未达可测"。
5. **判官窗口只读采样本身**：detail GET 历史证据显示不增计数，但若服务端把高频只读也纳入
   异常面，窗口采样可能在 05:30 前改变结果——这是本设计的固有风险，窗口前会先做基线稳定性
   探针；若窗口内计数异常上涨，记录并标注。
6. **用户情报阈值**（十几条留存、>20 全清）未受控复验；R209 的 8–10 条选择本身依赖该情报。
7. **设备时区/环境**：设备本地 PDT、Nextin VPN、代理出口等已知混杂项与 R208-B 相同。
8. **服务端内部**：是否真的调用 Apple DeviceCheck/App Attest 验签、`/cad` 是内容判官还是
   反作弊证据，均 [NOT-OBSERVED]；R209 只测"行为层留存是否随证明 bundle 改变"。
9. **不回答**：证明必要性/充分性、材料 TTL、keyId 生命周期、账号级风控、SLS/client-log
   缺失的影响——这些需要独立实验。

---

## 10. 引用

- `artifacts/r208_device_backed/REPORT.md`（真机证明即时接受 + `/r` 判别力反例 + 崩溃风险）
- `artifacts/r207_full_differentiated/R207_PLAN.md`（两次 L3 全清、用户阈值情报、差异化配方）
- `docs/PROJECT_REVIEW_20261018.md`（证据分层、L3 判官定义、R180 原始对账、零写入判别建议）
- `artifacts/r180_reconcile_observer/window_20261009_0500_device/`（1 分钟采样与批量回滚原始证据）
- `artifacts/r206_pure_client_e_a/run_e_a_fresh_device.py`、`artifacts/r207_full_differentiated/run_r207_batch.py`
  （本运行器的上游基础）
- `pure_client/r180_reconcile_observer.py`、`pure_client/r205_retention_probe.py`（判官采样器复用）
- `pure_client/ios_hardware_attestation.py`、`pure_client/ios_hardware_cad.py`（task-4 加固对象）
