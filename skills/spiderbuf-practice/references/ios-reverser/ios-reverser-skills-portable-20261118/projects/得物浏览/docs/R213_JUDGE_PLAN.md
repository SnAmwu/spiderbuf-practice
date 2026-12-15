# R213 工厂 smoke 的次日判官计划（预置，待 05:35 后执行）

> 用途：工厂 smoke（3 条真机证明读取，目标帖 `527302399`）写入后，D+1 用同一套原始落盘判官验证**工厂产出的留存**。
> 与 R209 的区别：R209 是"真机证明 vs 纯 PC"的单变量对照；R213 是**工厂可重复性 + 多模板证明**的验收，不做证明对照组。

## 1. 时间线

| 时间 (+08) | 动作 | 说明 |
|---|---|---|
| D 06:0x（05:35 GO 后） | R213 smoke 写入 | 3 条：X → 11/15.8.8 → X；每条 1 次阅读；`--i-confirm-write-authorization` |
| D 07:00 前 | smoke 后只读快照 | `judge_sampler.py baseline --post 527302399 --post 535413454 --dry-run` 先校验，再实跑取 **post-smoke baseline**（2 次 probe/帖） |
| D+1 03:30–05:30 | 判官窗口 | 1 min × 2 帖（目标 527302399 + 对照 535413454）只读采样，分帖 JSONL |
| D+1 05:35 | final | 写入数 = smoke `totals.sent_confirmed`（3）；对照 N 校正 |
| D+1 13:05 | 复核 | 二次对账检查 |

> D = 2026-10-19（工厂 smoke 执行日），D+1 = 2026-10-20。

## 2. 命令（照抄）

```powershell
$root="E:\PythonCodeObject1\ios_reverser_opus"; $proj="$root\projects\得物浏览"
$py="$root\.venv\Scripts\python.exe"; $env:PYTHONPATH="$proj\pure_client"
Set-Location $proj

# 1) smoke 后基线（smoke 完成、07:00 前）
& $py "artifacts\r209_device_proof\judge_sampler.py" baseline --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 `
  --post 527302399 --post 535413454 --output-dir "artifacts\r213_factory\judge"

# 2) D+1 窗口（03:30–05:30）
& $py "artifacts\r209_device_proof\judge_sampler.py" window --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 `
  --post 527302399 --post 535413454 --start "2026-10-20T03:30:00+08:00" --end "2026-10-20T05:30:00+08:00" `
  --output-dir "artifacts\r213_factory\judge"

# 3) final（05:35 后；writes 用 smoke totals）
& $py "artifacts\r209_device_proof\judge_sampler.py" final --baseline-file "<上一步 judge_baseline_*.json>" `
  --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 --writes-a 3 --writes-b 0 `
  --window-json "<judge_window_*.json>" --output-dir "artifacts\r213_factory\judge"
```

## 3. 判据与结局

| 观测 | 结论 |
|---|---|
| 527302399 增量 ≥ 3（N 校正后 excess ≥ 2） | 工厂 3 条真机证明读取**留存** → 工厂可重复性成立 |
| 回落到批前基线（excess ≤ 0） | 3 条被清 → 证明不改变留存（与 R209 互证）/ 或帖级机制 |
| 中间值 | 部分留存，按 R207 结局矩阵归因 |
| 对照 N>5 或负跳变 | 判官噪声，记录并重采样 |

## 4. 纪律

- smoke 后立即取 post-smoke 基线并冻结 `527302399`/`535413454`（直到 D+1 final）；
- 判官只读、原始 JSON/JSONL 落盘；13:05 复核；不重试一次性材料；
- 工厂 smoke 的每一条记录需含 `o_bitmap`、`/cad` 2success、`read_post_at_ms`，与 31 键 native baseline 做 diff（`compare_o_bitmap.py --glob "artifacts\r213_factory\runs\<ts>\*.json"`）。
