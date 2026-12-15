# R209-2（22+ 复验）执行 Runbook

- 状态：**等代理恢复 + Lead 新 GO + R209-2 授权 token**（本文件不授权执行；当前阻塞详见
  `artifacts/r209b_22plus/PROXY_RECOVERY.md`）
- 一条命令编排（推荐）：`artifacts\r209b_22plus\run_r209b_pipeline.py`（见
  [R209B_PIPELINE.md](R209B_PIPELINE.md)）；本文是**手动分步版**，两者阶段/止损一致。
  注意：pipeline 把 A/B batch 写到 `artifacts\r209b_22plus\runs\`，D+1 final 用显式
  `--batch-a/--batch-b`（或先把最新两个 batch JSON 复制进 `judge/` 再跑 judge_night）。
- 设计依据：[R209B_PLAN_22PLUS.md](R209B_PLAN_22PLUS.md)
- 日期：2026-10-19（Asia/Shanghai）；执行日 D = 实际执行日，D+1 = 判官日
- 红线：不碰 527302399（R213 smoke 目标）、不碰 R209 三帖以外的写入面、27042/他人 relay 不碰、
  设备 attach-only（不 kill/spawn）、代理恢复前不启动任何写入。

---

## 0. 一览（时间轴，D 日）

| 时间 (+08) | 动作 | 责任/判据 |
|---|---|---|
| 18:20 | 代理恢复单次检查（`check_proxy_once.py`，最多 1–2 次） | `ok=true` + `exit_matches=true`；否则**不执行**并报告 |
| 18:40 | 真实 preflight A（device+proxy）/ B（synthetic+proxy） | 两份 JSON `verdict=pass` |
| 19:00 | 只读 baseline + 冻结（3 帖，fixed assignment） | `judge_baseline_*.json` 落盘；A=532462542/B=535465130/control=535413454 |
| 19:20 | dry-run 复核（高量预算） | `network_requests=0`/`device_connections=0` |
| **19:30** | **A 臂 22 条**（532462542，device-proof） | 22/22 `SENT_CONFIRMED`、`delta=1`；预计 21:20 结束（max 140min） |
| 21:30 | **B 臂 22 条**（535465130，synthetic） | 22/22；预计 23:30 结束（max 150min） |
| **00:30** | **硬停**（无论进度） | 00:30 前必须停止写入；03:00 前 detach 完毕 |
| D+1 03:20 | 判官值守启动（`judge_night.py --mode night`） | 03:30 自动开窗 |
| D+1 03:30–05:30 | 1 分钟窗口（A/B/control 三帖） | 分帖 `count_timeline_*.jsonl` |
| D+1 05:35 | final（writes 取 batch totals） | `judge_final_*.json` |
| D+1 13:05 | 复核（`judge_night.py --mode recheck`） | 二次对账检查 |

---

## 1. 前置命令（环境 + 代理恢复 + preflight）

```powershell
cd "E:\PythonCodeObject1\ios_reverser_opus\projects\得物浏览"
$env:PYTHONPATH="E:\PythonCodeObject1\ios_reverser_opus\projects\得物浏览\pure_client"
$PY="E:\PythonCodeObject1\ios_reverser_opus\.venv\Scripts\python.exe"

# 1.1 代理恢复单次检查（恢复后只跑 1 次；详见 PROXY_RECOVERY.md）
& $PY artifacts\r209b_22plus\check_proxy_once.py --output artifacts\r209b_22plus\proxy_probe.json

# 1.2 真实 preflight：A 臂（设备 + 代理 + /cad 接线 + mint）
& $PY artifacts\r209_device_proof\run_r209_ab.py --preflight --arm A `
    --template iphone_x_d22_ios_15_6_1 `
    --output-dir artifacts\r209b_22plus\preflight

# 1.3 真实 preflight：B 臂（synthetic /cad + 代理；无设备依赖）
& $PY artifacts\r209_device_proof\run_r209_ab.py --preflight --arm B `
    --template iphone_x_d22_ios_15_6_1 --skip-device `
    --output-dir artifacts\r209b_22plus\preflight
# 判据：两份 preflight JSON verdict=pass；任一 fail → 不启动写入，报告 Lead。
```

## 2. Baseline + 冻结（19:00；只读，写入前）

```powershell
$JUDGE="artifacts\r209b_22plus\judge"
& $PY artifacts\r209_device_proof\judge_sampler.py baseline `
    --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 `
    --post 532462542 --post 535465130 --post 535413454 `
    --fixed-assignment --assign-seed 20261019 `
    --output-dir $JUDGE
```

- 输出 `judge_baseline_<ts>.json`；记录其**绝对路径**为 `$BASELINE`（final 要用）。
- `fixed_assignment` 保证 **A=532462542（较低基线） / B=535465130 / control=535413454**，
  不随机分臂（保持 R209 历史角色）；`selection.warnings` 为空时基线对称（33/36，差 3）。
- 冻结：`532462542` / `535465130` / `535413454` 自 baseline 起到 D+1 final 完成前禁止其它写入；
  **527302399 不参与**。
- 若任一帖 drift≠0 或计数与 06:26 探针（33/36/320）差异 >5：记录并报告 Lead，再决定是否换备选
  （529435650 夜间 -14，仅最后手段）。

## 3. 写入（19:30 A → 21:30 B；高量参数已离线实现）

运行器高量参数（`run_r209_ab.py`，2026-10-19 离线实现）：
`--allow-high-volume` 把单帖上限从 10 放宽到 **25**；必须同时有
`--i-confirm-write-authorization`；默认路径（不带该 flag）行为完全不变。

```powershell
$JUDGE="artifacts\r209b_22plus\judge"

# 3.1 A 臂（19:30）：532462542 ×22，device-proof
& $PY artifacts\r209_device_proof\run_r209_ab.py --arm A `
    --post 532462542 --count 22 --allow-high-volume `
    --template iphone_x_d22_ios_15_6_1 --seed 20261019 `
    --output-dir $JUDGE --max-minutes 140 `
    --i-confirm-write-authorization
# 判据：r209_batch_A_*.json totals sent_confirmed=22 / delta_sum=22 / not_sent=0 / stopped_early=null

# 3.2 B 臂（21:30；若 A 晚于 21:20 结束，则 A 完成后 10min 内启动，且不晚于 22:10）
& $PY artifacts\r209_device_proof\run_r209_ab.py --arm B `
    --post 535465130 --count 22 --allow-high-volume `
    --template iphone_x_d22_ios_15_6_1 --seed 20261019 `
    --output-dir $JUDGE --max-minutes 150 `
    --i-confirm-write-authorization
# 判据：r209_batch_B_*.json totals sent_confirmed=22 / delta_sum=22 / not_sent=0
```

- 两臂 batch 摘要（手动分步版）写入 `artifacts\r209b_22plus\judge\`（`judge_night.py` 会在这里找
  `r209_batch_A/B_*.json`）；若用 pipeline（`run_r209b_pipeline.py`），batch 写在
  `artifacts\r209b_22plus\runs\`，D+1 用 `judge_sampler.py final --batch-a/--batch-b` 显式指定
  （或先把最新两个 batch JSON 复制到 `judge/` 再跑 judge_night）。两种方式不要混用目录。
- 种子固定 `20261019`：两臂行为抖动序列一致，减少行为面差异。
- 硬停：00:30（若 A 延误导致 B 无法在 00:30 前完成，按已写入条数收尾并报告；不补发）。
- 写后快照（可选、只读）：`judge_sampler.py baseline --post 532462542 --post 535465130
  --post 535413454 --output-dir artifacts\r209b_22plus\snapshot`（仅证据，不影响判官）。

## 4. D+1 判官（judge_night.py 参数化；3 帖、baseline、输出目录）

```powershell
$JUDGE="artifacts\r209b_22plus\judge"
$BASELINE="artifacts\r209b_22plus\judge\judge_baseline_<ts>.json"   # 用 19:00 生成的实际文件
$S=artifacts\r209_device_proof\judge_night.py

# 4.1 判官夜：03:30–05:30 窗口 + 05:35 final（脚本自己 sleep 到点；可提前启动）
& $PY $S --mode night `
    --baseline-file $BASELINE `
    --post 532462542 --post 535465130 --post 535413454 `
    --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 `
    --window-start 2026-10-20T03:30:00+08:00 `
    --window-end   2026-10-20T05:30:00+08:00 `
    --final-at     2026-10-20T05:35:00+08:00 `
    --output-dir $JUDGE --log artifacts\r209b_22plus\judge\judge_night.log

# 4.2 13:05 复核（二次对账检查）
& $PY $S --mode recheck `
    --baseline-file $BASELINE `
    --post 532462542 --post 535465130 --post 535413454 `
    --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 `
    --recheck-at 2026-10-20T13:05:00+08:00 `
    --output-dir $JUDGE --log artifacts\r209b_22plus\judge\judge_night.log
```

- `judge_night.py` 的 window 会写 `judge_window_*.json` + 分帖 `count_timeline_*.jsonl`；
  final 自动取 `$JUDGE` 下最新 `r209_batch_A/B_*.json` → **writes 取 batch totals**（不是计划值 22）。
- 值守：D+1 03:20 启动 4.1（确认进程活着、03:32 起有采样行）；05:40 检查 `judge_final_*.json`；
  13:00 启动 4.2；13:10 检查 recheck final。
- 若 judge_night 在窗口前发现 batch 摘要缺失，会最多等 20min 后继续（仍会跑 window/final）；
  窗口异常/中断**不要自动重跑 window**（单次观测纪律；先记录并报告 Lead）。

## 5. 判读（final 输出）

| 观测（对照 N 校正后，writes=实际 batch totals） | 结论 |
|---|---|
| A `NONE` + B `NONE` | 22+ 也被整批清除 → 阈值/清除面与设备证明无关（与用户情报一致）；证明不改变阈值以上行为 |
| A `FULL`/`PARTIAL` + B `NONE` | 真机证明在阈值以上仍影响留存（重要新证据） |
| A、B 均 `FULL` | 22+ 仍低于真实阈值 → 需要更高量/跨帖实验 |
| A `NONE` + B `FULL` | 方向相反 → 先排查执行/判官误差，不直接下反向结论 |
| 两臂 `PARTIAL` | 方向不可判；扩量或换帖，按 R207 矩阵处理 |

注意：两帖冻结基线（33/36）已含 R209 的 9 条保留；若判官只清"新批 22"→ 回到 ~33/36；
若连旧 9 条一起清 → 更低。`final` 的 `raw_delta/excess` 与 `judge_window.reconciliation_shape`
一起读（阶梯=批量重算；单步=定向删除）。

## 6. 失败兜底

| 情况 | 动作 |
|---|---|
| 代理单次检查 fail（code=10010） | **不执行**；按 PROXY_RECOVERY 让用户/供应商处理；报告 Lead |
| preflight fail（设备/`/cad`/mint） | 不启动 A 臂；B 臂可独立评估（但需 Lead 决定是否单独跑） |
| App 挂起 attach 失败 | `tidevice launch` + 20–30s（记录新 PID）；仍失败 → 停 A 臂、报告 |
| A 臂设备桥接风险/崩溃 | 立即停 A 臂（不 spawn/kill/重装）；B 臂按计划继续（除非 Lead 叫停） |
| 单条 `NOT_SENT` | 不补发；累计 2 条停该臂（runner 内建） |
| `SENT_UNCERTAIN` | 立即停该臂（runner 内建），保留原始响应 |
| 写入超过 00:30 | 硬停（`--max-minutes` 已在 00:15 左右兜底）；按实际 batch totals 判官 |
| judge window 进程崩溃 | 记录；若 0 采样且 Lead 批准，可重启一次 window；否则用已有采样 + final |
| final 缺 baseline/窗口 | 不伪造；报告缺失项，等 Lead 决定（只读，无写入代价） |

## 7. 离线 dry-run 结果（2026-10-19 06:30，本 runbook 依据）

| 命令 | 关键输出 |
|---|---|
| `--arm A --post 532462542 --count 22 --allow-high-volume --dry-run` | `volume.effective_max=25 / high_volume=true / high_volume_authorized=true`；预算 `118.1–183.4min`、`638–968 HTTP`、22 proxy、22 mint；`network_requests=0/device_connections=0` |
| `--arm B --post 535465130 --count 22 --allow-high-volume --dry-run` | `effective_max=25 / high_volume=true`；预算 `112.6–161.4min`、`638–968 HTTP`、22 proxy、0 mint；0 网络/0 设备 |
| `--count 22`（无 flag）dry-run | `effective_max=10` + `blocking_warning`；真实批次 exit 2（不建连） |
| `--count 26 --allow-high-volume` dry-run / 真实 | `blocking_warning`（硬上限 25）；真实批次 exit 2 |
| 默认 `--count 9` dry-run | 与改动前一致（`effective_max=10`，无 blocking/warning） |
| baseline dry-run（3 帖 + `--fixed-assignment`） | `expected_detail_requests=6`、`fixed_assignment=true`、`network_requests=0`；输出目录 `artifacts\r209b_22plus\judge` |

## 8. 证据布局

```
artifacts/r209b_22plus/
├── judge_baseline 前: judge/judge_baseline_<ts>.json（2×2 探针轮：061848 / 062630）
├── judge/judge_baseline_<D 19:00>.json      # 冻结基线（final 用）
├── judge/r209_batch_A_<ts>.json / r209_batch_B_<ts>.json
├── judge/r209_run_A_*.json / r209_run_B_*.json（22+22 条逐条记录）
├── judge/judge_window_<ts>.json + count_timeline_<content>_<ts>.jsonl
├── judge/judge_final_<ts>.json（05:35）+ recheck final（13:05）
├── preflight/r209_preflight_A_*.json / B_*.json
├── proxy_probe.json（恢复检查，单次）
└── PROXY_RECOVERY.md / check_proxy_once.py
```
