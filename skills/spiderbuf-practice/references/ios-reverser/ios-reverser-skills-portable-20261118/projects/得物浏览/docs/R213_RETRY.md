# R213 smoke 重试 Runbook（代理恢复 + 新 GO 后执行）

- 状态：**BLOCKED，等代理恢复 + Lead 新 GO（新授权 token）**；本文件不授权执行。
- 授权延续：R213 smoke 的 **3 条写入授权仍有效**（attempt 1/2 合计 read POST = **0**）；
  重试仍为 3 条、post/pool/seed 不变、`--timeout 60`。
- 失败历史：`artifacts/r213_factory/R213_SMOKE_RESULT.md`
  - attempt 1：注册/证明全绿（`/cad 2success`、`/r(*) c=10000`、JWT verified、`o_bitmap` 31 键 identical），
    页面媒体 body-read 30s 超时 → `NOT_SENT`、0 read POST；
  - attempt 2：代理 `code=10010 请到后台设置ip白名单` → 0 得物请求、0 read POST；
  - 目标帖计数未变（527302399 78→78，535413454 320→320）。
- 代理恢复检查：`artifacts/r209b_22plus/PROXY_RECOVERY.md`（单次检查，不连刷）。
- 一条命令编排（推荐）：`artifacts\r213_factory\run_r213_retry_pipeline.py`（见
  [R209B_PIPELINE.md](R209B_PIPELINE.md) §3）；本文是**手动分步版**，阶段/止损一致。
  真实执行需 `--confirm-token <Lead 提供>`；dry-run 为 0 网络/0 设备。

---

## 0. 时间轴（D = 重试日）

| 时间 (+08) | 动作 | 判据 |
|---|---|---|
| D 起跑前 | 代理单次恢复检查 | `check_proxy_once.py` → `ok=true` + `exit_matches=true` |
| 起跑前 | App 前台检查（挂起则 `tidevice launch`，记录新 PID） | DUApp 进程存在、可 attach |
| 起跑前 | preflight X + 11 两条模板 | 两份 JSON `verdict=pass` |
| 起跑前 | 只读 baseline（527302399 + 535413454） | 2 帖计数稳定（期望 78 / 320） |
| D | smoke 3 条（`--timeout 60`） | 3/3 `SENT_CONFIRMED`、delta_sum=3、exit 0 |
| smoke 完成 | post-smoke baseline（2 probes/帖）+ 冻结 | 两帖冻结至 D+1 final |
| D+1 03:30–05:30 | 判官窗口（2 帖） | 分帖 JSONL |
| D+1 05:35 | final（writes-a=3 / writes-b=0） | `judge_final_*.json` |
| D+1 13:05 | 复核 | recheck final |
| **12:45 前** | 全部 detach/收尾 | 无残留 session |

---

## 1. 前置命令（代理恢复 + preflight）

```powershell
cd "E:\PythonCodeObject1\ios_reverser_opus\projects\得物浏览"
$env:PYTHONPATH="E:\PythonCodeObject1\ios_reverser_opus\projects\得物浏览\pure_client"
$PY="E:\PythonCodeObject1\ios_reverser_opus\.venv\Scripts\python.exe"

# 1.1 代理恢复单次检查（只跑 1 次；详见 PROXY_RECOVERY.md）
& $PY artifacts\r209b_22plus\check_proxy_once.py --output artifacts\r209b_22plus\proxy_probe.json

# 1.2 App 前台（仅挂起时；R212 后已知做法）
# & "E:\PythonCodeObject1\ios_reverser_opus\.venv\Scripts\tidevice.exe" -u RETIRED_DEVICE_UDID launch com.siwuai.duapp
# 等 20–30s；记录新 PID

# 1.3 两条模板的真实 preflight（必须都 pass）
& $PY artifacts\r209_device_proof\run_r209_ab.py --preflight --arm A `
    --template iphone_x_d22_ios_15_6_1 `
    --output-dir artifacts\r213_factory\preflight
& $PY artifacts\r209_device_proof\run_r209_ab.py --preflight --arm A `
    --template iphone_11_n104_ios_15_8_8 `
    --output-dir artifacts\r213_factory\preflight
```

## 2. 只读 baseline（smoke 前；2 帖 baseline-only）

```powershell
$JUDGE="artifacts\r213_factory\judge"
& $PY artifacts\r209_device_proof\judge_sampler.py baseline `
    --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 `
    --post 527302399 --post 535413454 `
    --output-dir $JUDGE
# 期望：527302399=78、535413454=320（drift=0）；记录 judge_baseline_<ts>.json 绝对路径
```

## 3. smoke 重试（3 条；`--timeout 60`；新 runs/<ts> 自动生成）

```powershell
& $PY artifacts\r213_factory\run_r213_factory.py `
    --post 527302399 --count 3 `
    --template-pool "iphone_x_d22_ios_15_6_1,iphone_11_n104_ios_15_8_8" `
    --seed 3 --timeout 60 `
    --i-confirm-write-authorization
# 预期：sequence = X → 11/15.8.8 → X；attempted=3 / sent_confirmed=3 / delta_sum=3 /
#       cad_2success_runs=3 / exit=0 / stopped_early=null
```

成功后立即：

```powershell
# 3.1 工厂汇总核对
$latest = Get-ChildItem artifacts\r213_factory\factory_*.json |
          Sort-Object LastWriteTime -Descending | Select-Object -First 1
($latest.FullName)
$s = Get-Content $latest.FullName -Raw -Encoding UTF8 | ConvertFrom-Json
$s.totals; $s.runs | ForEach-Object { [pscustomobject]@{ template_id=$_.template_id; state=$_.delivery_state; before=$_.before_count; after=$_.after_count; delta=$_.delta; cad=$_.registration.cad_2success; o_bitmap=$_.o_bitmap.identical_to_native } }

# 3.2 o_bitmap 与 31 键 native baseline diff（runs/<ts> 来自上一步 $s.runs_dir）
& $PY artifacts\r209_device_proof\compare_o_bitmap.py `
    --glob "artifacts\r213_factory\runs\<ts>\*.json"

# 3.3 post-smoke baseline（2 probes/帖；冻结两帖至 D+1 final）
& $PY artifacts\r209_device_proof\judge_sampler.py baseline `
    --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 `
    --post 527302399 --post 535413454 `
    --output-dir $JUDGE
```

## 4. D+1 判官（2 帖；writes-a=3 / writes-b=0）

```powershell
$JUDGE="artifacts\r213_factory\judge"
$BASELINE="<post-smoke baseline 的绝对路径>"   # 3.3 生成
$S=artifacts\r209_device_proof\judge_sampler.py

# 4.1 窗口（D+1 03:30–05:30，1 min，2 帖分文件）
& $PY $S window --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 `
    --post 527302399 --post 535413454 `
    --start 2026-10-20T03:30:00+08:00 --end 2026-10-20T05:30:00+08:00 `
    --interval 60 --output-dir $JUDGE

# 4.2 final（05:35 后；writes-a=3, writes-b=0）
& $PY $S final --baseline-file $BASELINE `
    --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 `
    --writes-a 3 --writes-b 0 `
    --window-json "<4.1 生成的 judge_window_*.json>" `
    --output-dir $JUDGE

# 4.3 13:05 复核（同 4.2 再跑一次，仅换输出文件）
& $PY $S final --baseline-file $BASELINE `
    --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 `
    --writes-a 3 --writes-b 0 `
    --window-json "<最新 judge_window_*.json>" `
    --output-dir $JUDGE
```

判读（按 `docs/R213_JUDGE_PLAN.md`）：527302399 增量（N 校正后）≥2 → 工厂 3 条留存；
回落 ≤0 → 3 条被清（与 R209 结论互证）；中间值/对照 N>5 → 记录噪声并标注。
注意 `final` 的 `arms.A` = baseline 的 A 帖（baseline-only 2 帖时随机 arm 名不可靠），
R213 判官直接看 `counts.final['527302399'] - counts.baseline['527302399']` 与 `control.natural_increment_N`。

## 5. 重试纪律（Lead 条件）

1. 两次旧 attempt 合计 read POST=0；本轮 3 条为**全部剩余授权**：**最多 3 条 read POST**。
2. 若本轮第一条再失败 → **不再有下一轮**；记录并交付 "smoke blocked by external network/proxy"。
3. 失败率/设备风险触发即停、不补发；一次 identity 一次性材料不重放。
4. 12:45 前结束并 detach；不碰 R209 三帖（只读判官除外）；27042/他人 relay 不碰。
5. 若代理在 smoke 中途再次报 `code=10010`：立即停，按实际写入条数记录，报告 Lead。

## 6. 与 R209-2 的排序

- R213 retry 与 R209-2 都是**写入实验 + D+1 判官窗口**；同一晚只应跑一个（否则 D+1 窗口需并行
  5 帖判官、且代理/设备争用）。
- 建议 Lead 顺序：先 R213 retry（3 条，约 20min + D+1 判官），再 R209-2（44 条，约 4h + D+1 判官）；
  或反之。**不要同一晚混跑**。
- R213 retry 完成后更新 `artifacts/r213_factory/EXECUTION_LOG.md` 与 `R213_SMOKE_RESULT.md`。

## 7. 离线验证（已跑，2026-10-19 06:30）

- `run_r213_factory.py --dry-run`（post=527302399, count=3, pool X+11, seed=3）：
  `network_requests=0`、`device_connections=0`；`template_sequence = X → 11/15.8.8 → X`；
  预算 87–132 HTTP / 10.5–19.5 min / 3 子进程 / 3 proxy / 3 mint。
- `run_r209_ab.py --preflight --dry-run` 两模板：均 pass（0 写/0 网络/0 设备）。
- 本文件命令均未执行（等代理恢复 + 新 GO）。
