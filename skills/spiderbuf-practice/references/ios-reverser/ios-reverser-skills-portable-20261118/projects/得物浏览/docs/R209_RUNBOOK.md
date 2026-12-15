# R209 判官夜 + 05:35 后执行 Runbook（2026-10-19 02:22 定稿）

> 用途：判官窗口与 GO 序列的**可执行操作单**。所有路径相对 `projects\得物浏览`。

## 1. 时间线

| 时间 (+08) | 动作 | 判据 / 输出 |
|---|---|---|
| 03:26 | 值守提醒（已设） | 检查 judge 进程存在（CIM 查 `judge_night.py --mode night` 与 `--mode recheck`，每 mode 为 launcher+worker 一对） |
| 03:29–05:30 | `judge_sampler window`：A/B/control 三帖每 60s 只读 detail（121 tick×3） | 分帖 `count_timeline_<content>_<ts>.jsonl`，禁止混帖；0 写入 |
| 05:30 | 窗口结束 | — |
| 05:35 | `final`：读 batch totals + 对照 N 校正 | `judge_final_*.json`（`arms.A/B.outcome`、`control.natural_increment_N`、`matrix_decision`） |
| 05:35–05:40 | Lead 读矩阵，发 **GO + token** | 见 §3 |
| 05:40–06:05 | R211-C2 B（冷启动 900s）→ C（180s） | `FULL` 也要先跑，与留存结论解耦 |
| 06:10–06:25 | R212（spawn 出生链，唯一一次 wipe） | `FRESH_BIRTH_REPORT.md` + `RESTORE.md` |
| 12:45 | 硬截止：全部 detach | — |
| 13:05 | `final` 复核（recheck job） | 新 `judge_final_*.json` |

## 2. 当前已就绪（02:22 核验）

- judge 进程：`judge_night.py --mode night`（launcher+worker 一对）与 `--mode recheck`（一对）各 1 组，均为 02:21:40/41 启动；log 已有 night/recheck 行。
  - 注：venv `python.exe` 为 launcher，CI 里会看到同命令的父/子两个 PID，属正常，不是重复调度。
- 基线：`artifacts\r209_device_proof\baseline_20261018b\judge_baseline_20261018_230050.json`
- 批次：`r209_batch_A_20261018_230111.json`（532462542，24→33，9/9）、`r209_batch_B_20261018_234632.json`（535465130，27→36，9/9）
- 冻结帖：`532462542` / `535465130` / `528188360`（final 前禁止任何写入）
- 设备：App 运行中；Frida relay 27146 / SSH 2223；**05:35 前不碰设备**
- 判官身份：`UUID01e538ef8e35d39d7ca1344c3ae937f7`（15.6.1 只读；默认 `UUIDe8f9…` 因 iOS18.5 transport 不匹配不可用）

## 3. GO 序列（Lead 发 token 后执行）

### 3.1 R211-C2（device-capture）

```powershell
# P0（20s，不重启；必须全绿）
.venv\Scripts\python.exe projects\得物浏览\artifacts\r211_transport\cmodule_v2\run_cmodule_capture_v2.py --phase none --duration 20 --out projects\得物浏览\artifacts\r211_transport\cmodule_v2\captures --ssh
# B（唯一 1 次冷启动 ≥900s）
.venv\Scripts\tidevice.exe -u RETIRED_DEVICE_UDID kill com.siwuai.duapp
.venv\Scripts\python.exe projects\得物浏览\artifacts\r211_transport\cmodule_v2\run_cmodule_capture_v2.py --phase buffer --duration 900 --launch --launch-wait 20 --out projects\得物浏览\artifacts\r211_transport\cmodule_v2\captures --ssh
# C（180s all，warm，不重启）
.venv\Scripts\python.exe projects\得物浏览\artifacts\r211_transport\cmodule_v2\run_cmodule_capture_v2.py --phase all --duration 180 --out projects\得物浏览\artifacts\r211_transport\cmodule_v2\captures --ssh
```

判据见 `cmodule_v2\PLAN_V2_B_C.md`；`fail_unload` / crash / `cmodule_runtime_error` 一律停，不二次重启。

### 3.2 R212（device-capture）

```powershell
# dry-run PASS 后（token: LEAD-APPROVED-R212-FRESH-BIRTH）
.venv\Scripts\python.exe projects\得物浏览\artifacts\r212_fresh_birth\plan_fresh_birth.py --execute --confirm-wipe --approval LEAD-APPROVED-R212-FRESH-BIRTH --launch-mode spawn
```

产出 `FRESH_BIRTH_REPORT.md` + `RESTORE.md`；不自动恢复容器；是否恢复由 Lead 决定。

## 4. 判官自动流程失败的兜底命令（手动）

```powershell
$py="E:\PythonCodeObject1\ios_reverser_opus\.venv\Scripts\python.exe"
$proj="E:\PythonCodeObject1\ios_reverser_opus\projects\得物浏览"
$base="$proj\artifacts\r209_device_proof\baseline_20261018b\judge_baseline_20261018_230050.json"
# 手动 window（若自动 window 未启动）
& $py "$proj\artifacts\r209_device_proof\judge_sampler.py" window --post 532462542 --post 535465130 --post 528188360 --start "2026-10-19T03:29:00+08:00" --end "2026-10-19T05:30:00+08:00" --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 --output-dir "$proj\artifacts\r209_device_proof"
# 手动 final（自动 final 失败时；自动取最新 batch/window）
& $py "$proj\artifacts\r209_device_proof\judge_night.py" --mode recheck --baseline-file $base --post 532462542 --post 535465130 --post 528188360 --recheck-at "<now ISO +08:00>" --output-dir "$proj\artifacts\r209_device_proof" --log "$proj\artifacts\r209_device_proof\judge_manual.log"
```

## 5. 结局矩阵（05:35）

| A（真机证明） | B（纯 PC） | 结论与下一步 |
|---|---|---|
| FULL | NONE | **设备证明是留存变量** → 工厂默认真机证明；扩到多模板/多帖 |
| NONE | NONE | 证明不是变量 → 转帖级阈值/网络/SLS/行为单变量 |
| FULL | FULL | 9 条未到阈值（`below_volume_threshold`）→ 22+ 复验或跨帖分散 |
| 其它 | | 先排执行/判官误差，不直接下结论 |

## 6. 止损伤

- 判官期（03:29–05:35）三帖**零写入**；不运行 R209 以外的写入实验。
- 设备动作全部 attach-only（R211-C2 B 的冷启动是唯一例外，预算 1 次）；不 spawn/kill 其他进程；不清理他人 relay。
- 12:45 前 detach；13:05 复核前留缓冲。
