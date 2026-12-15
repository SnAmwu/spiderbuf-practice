# E1 入口/曝光链实验 — 执行结果（2026-10-20，[RAW]）

> 假设：服务器对"有真实曝光→点击→详情因果链"的阅读更信任；仅 `direct_share` 直进详情的读数即使身份干净，也会因缺曝光链被清除。
> 设计：两臂同一纯 PC 合成路径、同一模板、同一 uniform 行为，**唯一变量 = 入口**；30+ confirmed/臂（>25 阈值）。

## 1. 写入结果

| 臂 | 帖子 | 入口 | 尝试 | 确认 | 其他 | 帖计数 |
|---|---|---|---:|---:|---|---:|
| **A organic** | 529435650 | `recommend_feed`（曝光→点击→详情，`route_entry.prefetched=true`） | 32 | **31** | 1 NOT_SENT | 68 → **99** |
| **B direct_share** | 526027882 | `direct_share`（旧口径，report_source=7） | 35 | **30** | 1 UNCERTAIN / 4 NOT_SENT | 83 → **113** |
| 对照 | 535413454 | 未写 | 0 | 0 | — | 325 |

- 两臂均 **>25 confirmed**，消除"量差"混淆；
- 全部即时语义：`SENT_CONFIRMED`、`delta=1`、`read_report_requests=1`、`o_bitmap_keys=31`；
- 入口证据：organic 记录 `route.name=recommend_feed / from_prev_page=2 / report_source=1`，且实际发出 recommend 入口请求（entry prefetch + 停留 1.5–8s 后进详情）；direct_share 记录 `from_prev_page="" / report_source=7`。

## 2. 判官布置（D+1 = 2026-10-21）

- baseline：`e1_judge/judge_baseline_20261020_125741.json`（A=68 / B=83 / control=325，drift=0）；
- 聚合 batch：`e1_judge/r209_batch_A_20261020_190531.json`（confirmed=31）、`r209_batch_B_20261020_190531.json`（confirmed=30）；
- judge night（detached）：**2026-10-21 03:30–05:30 窗口 → 05:35 final**；recheck 13:05。

## 3. 判定口径

| organic（A） | direct_share（B） | 结论 |
|---|---|---|
| 留 | 清 | **入口/曝光链是留存关键变量** → 后续全部改用 organic 入口 |
| 清 | 清 | 入口不是变量 → 转 E2 时间分散 / E3 行为分布 / E5 日志面 |
| 留 | 留 | 30 条在该帖未触发 → 转 E4 阈值边界 |
| 清 | 留 | 先排查执行/帖子差异（罕见） |

## 4. 备注

- 代理在运行期出现瞬态 503/NOT_SENT，均按"新身份、不重放"处理；两臂失败数不同（A 1 / B 5），已用额外新身份补齐到 >25；
- 两臂帖计数差异（99 vs 113）来自基线不同（68 vs 83），判官用各自 baseline + 对照 N 校正。
