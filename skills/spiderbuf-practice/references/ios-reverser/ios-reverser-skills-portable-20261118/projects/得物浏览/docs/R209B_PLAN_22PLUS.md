# R209-2（22+ 复验）设计 —— 阈值以上真机证明是否影响留存

- 状态：**设计完成，等 Lead GO 才执行**（本文件不授权任何写入；当前离线设计阶段，未连设备、未写帖子）
- 日期：2026-10-19（Asia/Shanghai）
- 角色：r209-harness
- 前置：R209 判官（05:35）结论 `below_volume_threshold`（A/B 各 9/9 全留）；R213 工厂 smoke 被外部代理阻塞（0 写入，见 `artifacts/r213_factory/R213_SMOKE_RESULT.md`）
- 证据标记：**[RAW]** 原始文件/实跑｜**[DOC]** 文档｜**[INFER]** 推断｜**[NOT-OBSERVED]** 未观察

---

## 0. 一句话

把 R209 的「真机证明 vs 纯 PC」单变量对照从 **9 条**推进到 **22+ 条/帖**，验证用户情报里的
「>20 全清」是否与设备证明无关，还是真机证明能在阈值以上改变留存；每臂 22 条、串行约 3.8–4.3h，
D+1 03:30–05:30 判官 + 05:35 final + 13:05 复核。

---

## 1. 目的与假设

| 项 | 内容 |
|---|---|
| 目标 | 验证「阈值以上（22+ 条/帖）时，真机证明是否影响留存」 |
| H2 | 22+ 条/帖时，设备证明是留存的影响变量（A 留 / B 清 或 A 留存率 > B） |
| H0 | 22+ 条/帖时证明不影响留存（A/B 同去同留）→ 阈值由帖级/网络/日志/行为面决定 |
| 与 R209 的关系 | R209（9 条）两臂均 FULL → 量未到阈值；R209-2 只把「条数」推进到阈值以上，**证明臂/模板/入口/行为/判官保持不变** |
| 与 R213 的关系 | R213 是工厂可重复性（多模板 smoke），非留存对照；R209-2 不混用 R213 目标帖 |

---

## 2. 候选帖评估（只读探针，2×2 实跑）

### 2.1 探针数据（2026-10-19，`judge_sampler.py baseline`，2 probes/帖 × 2 轮，间隔 60s）

| 帖 | 轮 1（06:18:48） | 轮 2（06:26:30） | 8min 漂移 | 历史计数/变化 | 判定 |
|---|---|---|---|---|---|
| **532462542** | **33** | **33** | 0 | 24（10-18 23:00 基线）→ 33（10-19 05:35，+9=R209 A 臂 9 条保留，自然 0） | **A 臂候选**（R209 A 臂 9 条留存；自然稳定） |
| **535465130** | **36** | **36** | 0 | 27（10-18 23:00）→ 36（+9=R209 B 臂 9 条保留，自然 0）；10-16 26→10-18 27 ≈ +0.5/日 | **B 臂候选**（R209 B 臂 9 条留存；自然稳定） |
| **535413454** | **320** | **320** | 0 | 320（10-18 23:00）→ 320（7.3h 自然 0）；R209 未写 | **对照候选**（自然稳定、R209 未触碰） |
| 529435650 | 75 | 75 | 0 | **89（10-18 22:55）→ 75（06:18，-14）**；10-15 48→10-16 45 也有 -3 修剪 | **备选（警告：夜间自然对账 -14，不适合做对照）** |
| 527302399 | 78 | 78 | 0 | 78（10-18 23:00）→ 78；R213 smoke 目标（本次 0 写入） | **排除**（Lead 指定不与 R213 混用） |

> 证据：`artifacts/r209b_22plus/judge/judge_baseline_20261019_061848.json`（轮 1）、
> `…_062630.json`（轮 2）。两轮逐帖计数完全一致、drift=0。
> 历史基线来源：`artifacts/r209_device_proof/baseline_20261018b/judge_baseline_20261018_230050.json`、
> `judge_final_20261019_053531.json`。

### 2.2 选帖结论

| 角色 | 帖子 | 理由 |
|---|---|---|
| **A 臂（device-proof）** | **532462542** | R209 A 臂同一帖、9 条留存（+9 = 24→33）；自然 0；与 B 帖对称（R209 写入历史相同） |
| **B 臂（synthetic）** | **535465130** | R209 B 臂同一帖、9 条留存（+9 = 27→36）；自然 0 |
| **对照帖** | **535413454** | 320 稳定（7.3h 自然 0），R209 未触碰；**不用 529435650**（夜间 -14） |
| 备选 | 529435650（`|N|` 噪声大，仅在 A/B/control 任一不可用时） | 若使用必须重取 baseline 并标注自然对账 |
| 排除 | 527302399（R213 smoke 目标，避免混帖）；528188360 / 526027882（R209 对照/历史） | — |

**固定分臂（不随机）**：A 臂→532462542、B 臂→535465130。理由：两帖在 R209 中分别是 A/B 臂且
各有 9 条留存历史，固定映射可保持与 R209 的**历史对称性**；随机分臂会破坏"同一帖前后对比"
的解释力。baseline 用 `judge_sampler.py baseline --fixed-assignment` 固定该顺序
（`selection.assignment_source = "fixed: shuffle_pair=False …"`）。

**运行器高量参数（已离线实现，2026-10-19 06:30）**：
`artifacts/r209_device_proof/run_r209_ab.py` 新增 `--allow-high-volume`：单帖上限 10 → **25**；
必须同时有 `--i-confirm-write-authorization`；不带该 flag 时行为与之前完全一致。
dry-run/批次摘要新增 `volume` 预算块（`effective_max_reads_per_post / high_volume / high_volume_authorized`）。
离线校验：`--count 22` 无 flag → dry-run 报 blocking warning、真实批次 exit 2；`--count 26
--allow-high-volume` → dry-run 报 hard-cap warning、真实批次 exit 2；默认 `--count 9` 输出不变。
执行 runbook 见 [R209B_RUNBOOK.md](R209B_RUNBOOK.md)。

---

## 3. 实验设计

| 维度 | 值 |
|---|---|
| 写入量 | **A 臂 22 条（532462542）+ B 臂 22 条（535465130）= 44 条**；每条 1 个全新身份、恰好 1 次 read POST |
| 模板 | **固定 `iphone_x_d22_ios_15_6_1`**（A 臂真机 `/cad` fixture 唯一支持；B 臂同模板保持单变量） |
| 入口 | `direct_share`（与 R209 一致） |
| 行为 | 停留 18–40s、初始延迟 2–9s、滑动 1.5–4s、滚动 2–6 步/停顿 0.6–1.8s（与 R209 同区间） |
| 出生间隔 | 30–150s；条间错峰 60–240s |
| 代理 | 思邺天，每条独立提取并验证出口（与 R209 同源） |
| 顺序 | 先 A 臂（设备），再 B 臂（无设备）——若 A 臂设备风险止损，B 仍可完成；记录顺序 |
| 判官 | D+1 03:30–05:30 1 分钟窗口（A/B/control 三帖）→ 05:35 final（对照 N 校正）→ 13:05 复核 |

**运行器改动已落地（不碰 pure_client）**：见 §2.2 末尾；GO 后执行时还需确认
`--max-minutes` 设置为 A 140 / B 150（00:30 硬停兜底），并由 Lead 下发 R209-2 授权 token。

---

## 4. 预算（44 条串行）

### 4.1 时长（用 R209 实测速率）

| 臂 | 实测（R209） | 单条 | 22 条 |
|---|---|---|---|
| A（device-proof） | 9 条 45min15s（23:01:11–23:46:26） | **5.03 min/条** | **≈111 min** |
| B（synthetic） | 9 条 48min11s（23:46:32–00:34:43） | **5.35 min/条** | **≈118 min** |
| 合计（串行，含错峰） | — | — | **≈229 min ≈ 3.8h** |
| 加基线/预检/收尾 | — | — | +20–30min → **≈4.1–4.3h** |

**时间排布建议**（D = 执行日；详细命令见 [R209B_RUNBOOK.md](R209B_RUNBOOK.md)）：
- D 18:20 代理**单次**恢复检查（`check_proxy_once.py`，`max_attempts=1`；不连刷）→ 通过才继续；
  当前 code=10010 **未通过**（见 `artifacts/r209b_22plus/PROXY_RECOVERY.md`）；
- D 18:40 真实 preflight（A 臂 device+proxy；B 臂 synthetic+proxy）→ 两份 verdict=pass；
- D 19:00 只读 baseline（A/B/control 各 2 probes，`--fixed-assignment`）+ 冻结；
- D 19:30 启动 A 臂 22 条（`--max-minutes 140`）→ 约 21:20 结束；21:30 启动 B 臂 22 条
  （`--max-minutes 150`）→ 约 23:30 结束；**00:30 硬停**；
- D+1 03:30–05:30 判官窗口（3 帖）；05:35 final；13:05 复核。
- 若 A 臂设备风险止损：B 臂照跑；A 臂不补发、报告后由 Lead 决定是否换日重跑（需新授权）。

### 4.2 资源

| 项 | 数量 |
|---|---|
| read POST | 44（A 22 + B 22） |
| 代理提取 | **44 次**（10min 租期；注意思邺天配额/频控） |
| 设备动作（A 臂） | 22 ×（DeviceCheck mint + App Attest attest + `/cad` 编码） |
| 每臂 HTTP 估算 | 22 ×（29–44）≈ 638–968；两臂合计 **1276–1936** |
| 判官只读请求 | baseline 4 + window 121×3=363 + final 6 ≈ **373** |
| 落盘 | 44 条 run JSON（每条 ~150–190KB）+ 2 batch + judge 文件 ≈ 10–12MB |

### 4.3 并发方案（是否可接受）

| 方案 | 墙钟 | 风险 | 建议 |
|---|---|---|---|
| **串行（A→B）** | ≈3.8h + 0.5h | 设备 22 连 mint 未证（R209/R213 只到 9–10 连）；代理 44 次配额 | **推荐**；00:30 硬停保护判官窗口 |
| A/B 两进程并发 | ≈2.5–3h | `FRIDA_DEVICE_LOCK` 串行化 mint；proxy 22 路并发易触发频控；失败归因变难 | 不建议首跑 |
| R207 式子进程并发 4 | ≈1.5–2h | 当前 R209 runner 是进程内串行批次，需要重构并发/收割；历史有管道死锁教训 | 不做，避免引入新故障面 |

---

## 5. 止损与纪律

| 触发 | 动作 |
|---|---|
| 单条 `NOT_SENT`（代理/注册/网络失败，未发 read POST） | 不补发；记录；累计 2 条停该臂 |
| 单条 `SENT_UNCERTAIN` | 立即停该臂；保留原始响应 |
| 失败率 > 1/3 | 停该臂 |
| A 臂设备桥接风险（真机/Frida/attach/`/cad` 错误、App 崩溃、PID 变化） | 立即停 A 臂；不 spawn/kill/重装/清状态；人工恢复后由 Lead 决定是否续 |
| A 臂 `/cad` 非 `2success` 或 `/call`/`/r(*)` 非 `c=10000` | A 臂失败停止（服务端/内容判官状态变化） |
| App 挂起（attach timeout） | 只允许已知恢复路径：`tidevice launch` + 20–30s；不 kill Frida App |
| 时间 | **00:30 硬停**（不论进度）；03:00 前必须 detach 完毕 |
| 一次性材料 | 每条 mint 一身份一用，不重放、不跨身份复用 |
| 写入上限 | 每帖 22 条（最多 25）；两臂合计 44（最多 50） |
| 帖子冻结 | baseline 冻结后 A/B/control 禁止任何其它写入；527302399 不参与 |
| 代理 | 开跑前连续 2 次 `_preflight_proxy()` 通过；否则不启动（当前 code=10010 未通过） |

---

## 6. D+1 判官

| 时间 | 动作 | 命令要点 |
|---|---|---|
| D+1 03:30–05:30 | 窗口采样 | 用 `judge_night.py --mode night`（见 [R209B_RUNBOOK.md](R209B_RUNBOOK.md) §4）：`--post 532462542 --post 535465130 --post 535413454`、baseline 文件、`--output-dir artifacts\r209b_22plus\judge`、窗口 03:30–05:30；分帖 JSONL、禁止混帖 |
| D+1 05:35 | final | 同一 `judge_night.py` 自动跑 `judge_sampler.py final`；**writes 取 batch A/B totals**（22/22，若部分失败取实际值） |
| D+1 13:05 | 复核 | `judge_night.py --mode recheck`（同 baseline/输出目录），防午后二次对账 |

**判读**（对照 N 校正后，writes=22）：

| 观测 | 结论 |
|---|---|
| A `NONE` + B `NONE` | 22+ 也被整批清除 → 阈值/清除面与设备证明无关（与用户情报一致），证明不改变阈值以上行为 |
| A `FULL`/`PARTIAL` + B `NONE` | **真机证明在阈值以上仍影响留存**（重要新证据） |
| A、B 均 `FULL` | 22+ 仍低于真实阈值（或帖级机制变化）→ 需要更高量/跨帖实验 |
| A `NONE` + B `FULL` | 与方向相反 → 先排查执行/判官误差，不直接下反向结论 |
| 两臂 `PARTIAL` | 方向不可判；按 R207 结局矩阵扩量或换帖 |

**注意**：两帖当前计数（33/36）已含 R209 的 9 条保留；R209-2 冻结基线就是 33/36，22 条写入后
若被清，判官可能看到"回到 33/36"（只清新批）或"回到 24/27 以下"（连旧 9 条一起清）或中间值——
这本身是清除粒度的直接证据，需在报告中分档记录（`final` 输出 raw_delta/excess；窗口形态见
`reconciliation_shape`）。

---

## 7. 执行前置（等 GO 才执行）

1. **Lead 新 GO + 写入授权 token**（R209-2 专用；44 条/2 帖）。
2. **代理恢复**：当前（2026-10-19 06:21:29 / 06:24:05）思邺天 API 仍
   `code=10010 请到后台设置ip白名单`；需供应商白名单/配置恢复（R207 先例：`huasheng_proxy.json`
   更新后恢复）。恢复检查用 `artifacts\r209b_22plus\check_proxy_once.py` **单次**测试
   （`max_attempts=1`，不连刷），通过后再跑正式 preflight。
3. **设备**：iPhone 7 Plus / iOS 15.8.8 / relay 127.0.0.1:27146（禁 27042）；App 前台（挂起先用
   `tidevice launch` 恢复）；无其它实验占用（R211-C2/R212/R213 已结束）。
4. **基线/冻结**：D 19:00 取 A/B/control baseline（2 probes/帖，`--fixed-assignment`），
   冻结至 D+1 final；527302399 不参与。
5. **运行器高量参数**：已离线实现 `--allow-high-volume`（硬上限 25）+ `--fixed-assignment`
   baseline；dry-run/参数门离线校验通过，不改 pure_client。
6. **判官值守**：D+1 03:30–05:30 窗口 + 05:35 final + 13:05 复核（judge_night.py）。
7. **不碰**：R209 三帖写入（R209-2 只写 532462542/535465130）、527302399、27042/他人 relay、App/Keychain/容器。

---

## 8. 风险

| 风险 | 影响 | 缓解 |
|---|---|---|
| **代理白名单当前不可用（code=10010）** | 44 次提取全部失败 | 开跑前单次恢复检查（`check_proxy_once.py`）+ 正式 preflight；未通过不启动；供应商恢复后需 Lead 重新确认 |
| A 臂 22 连 mint 未证（历史只到 9–10 连） | 中后期 App 崩溃/桥接失败，A 臂不完整 | 逐条记录 PID；设备风险立即停；A 臂可拆 2 段（11+11，中间 detach/等待）；B 臂不受影响 |
| 串行 3.8–4.3h 超时 | 写入跨过 03:30 判官窗口 | 00:30 硬停；若 A 臂超时则 B 臂顺延到次日（单臂数据仍有价值但需 Lead 决策） |
| 44 次代理提取配额/频控 | 中途 `NOT_SENT` 累积 | max_failures=2、失败率止损；预算 44 次，提前与供应商确认 |
| 同帖历史（R209 9 条）混入判读 | 清除粒度解释复杂 | 冻结基线=33/36；final 分档记录（只清新批/连旧批/中间），窗口形态辅助 |
| 判官对照帖选择 | N 估计偏差 | 选 535413454（7.3h 自然 0）；`|N|>5` 标注；529435650 弃用 |
| R213 smoke 未决 | 527302399 状态与 R213 judge 计划悬空 | R209-2 排除该帖；若 R213 之后重试 smoke，其 D+1 judge 与 R209-2 判官窗口需错开（Lead 排序） |
| 单次实验（每臂 22 条） | 无法给概率 | 结论按本条件；出现 PARTIAL 才考虑扩量 |

---

## 9. GO 后执行入口（占位；完整命令/值守/兜底见 [R209B_RUNBOOK.md](R209B_RUNBOOK.md)）

```powershell
# (GO 前) 代理单次恢复检查通过 + 两条真实 preflight pass + App 前台
# D 19:00 baseline/冻结（3 帖，--fixed-assignment）
# D 19:30 A 臂 / D 21:30 B 臂（batch 摘要都写到 judge 目录，供 judge_night 读取）：
#   run_r209_ab.py --arm A --post 532462542 --count 22 --allow-high-volume --seed 20261019 `
#     --template iphone_x_d22_ios_15_6_1 --max-minutes 140 --output-dir artifacts\r209b_22plus\judge `
#     --i-confirm-write-authorization
#   run_r209_ab.py --arm B --post 535465130 --count 22 --allow-high-volume --seed 20261019 `
#     --template iphone_x_d22_ios_15_6_1 --max-minutes 150 --output-dir artifacts\r209b_22plus\judge `
#     --i-confirm-write-authorization
# D+1 judge_night.py --mode night（3 帖/窗口 03:30–05:30/final 05:35，writes 取 batch totals）
#       judge_night.py --mode recheck（13:05）
```

---

## 10. 参考

- `artifacts/r209_device_proof/`（R209 原始记录、判官、baseline）
- `artifacts/r209b_22plus/judge/judge_baseline_20261019_061848.json`、`…_062630.json`（本轮 2×2 探针）
- `artifacts/r213_factory/R213_SMOKE_RESULT.md`（工厂 smoke 被代理阻塞，0 写入）
- `docs/R209_PLAN.md`、`docs/R213_FACTORY_RUNNER.md`、`docs/R213_JUDGE_PLAN.md`
- 执行：[docs/R209B_RUNBOOK.md](R209B_RUNBOOK.md)｜重试：[docs/R213_RETRY.md](R213_RETRY.md)｜
  代理恢复：[artifacts/r209b_22plus/PROXY_RECOVERY.md](../artifacts/r209b_22plus/PROXY_RECOVERY.md)
