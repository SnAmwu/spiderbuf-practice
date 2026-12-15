# R209-2 / R213 retry 一条命令 Pipeline 编排器

- 状态：**离线实现完成，未执行**（当前代理仍 `code=10010`；代理恢复 + Lead 新 GO/token 后由 Lead 触发）
- 日期：2026-10-19（Asia/Shanghai）
- 红线：本文件与两个脚本都不联网、不连设备、不自动运行；真实执行必须显式 `--confirm-token`
  （token 由 Lead 提供，脚本不写死、不校验具体值）。

---

## 1. 两个编排器

| 脚本 | 用途 | 真实执行一条命令 |
|---|---|---|
| `artifacts\r209b_22plus\run_r209b_pipeline.py` | R209-2 22+ 复验（A 22 device-proof + B 22 synthetic） | `python artifacts\r209b_22plus\run_r209b_pipeline.py --confirm-token LEAD-APPROVED-R209B-22PLUS` |
| `artifacts\r213_factory\run_r213_retry_pipeline.py` | R213 smoke retry（3 条，`--timeout 60`） | `python artifacts\r213_factory\run_r213_retry_pipeline.py --confirm-token <Lead 提供>` |

先 dry-run（0 网络/0 设备，只做本地命令与参数断言）：

```powershell
cd "E:\PythonCodeObject1\ios_reverser_opus\projects\得物浏览"
$env:PYTHONPATH="E:\PythonCodeObject1\ios_reverser_opus\projects\得物浏览\pure_client"
$PY="E:\PythonCodeObject1\ios_reverser_opus\.venv\Scripts\python.exe"
& $PY artifacts\r209b_22plus\run_r209b_pipeline.py --dry-run
& $PY artifacts\r213_factory\run_r213_retry_pipeline.py --dry-run
```

退出码（真实）：`0`=通过；`2`=代理不可用/无 token；`3`=preflight fail；`4`=baseline fail（R209-2）
或 smoke 失败（R213 retry）；`5`=写入不完整/post-smoke baseline fail；`6`=系统性网络失败（0 写入）；
`7`=SENT_UNCERTAIN；`1`=dry-run 断言失败。

---

## 2. R209B pipeline 阶段（按顺序串行，失败即停，不补发）

| 阶段 | 内容 | 关键参数 | 失败动作 |
|---|---|---|---|
| 0 | 代理恢复单查 | `check_proxy_once.py`（`max_attempts=1`，仅 1 次） | exit 2，打印 `code/msg`（不继续网络阶段） |
| 1a | 真实 preflight X fixture | `run_r209_ab.py --preflight --arm A --template iphone_x_d22_ios_15_6_1 --output-dir artifacts\r209b_22plus\preflight` | exit 3 |
| 1b | 真实 preflight 11/15.8.8 cross-template | 同上 `--template iphone_11_n104_ios_15_8_8` | exit 3 |
| 2 | baseline 固定分臂 | `judge_sampler.py baseline --fixed-assignment --identity UUID01e538… --post 532462542 --post 535465130 --post 535413454 --output-dir artifacts\r209b_22plus\judge` | exit 4 |
| 3 | **A 臂 22 条**（device-proof） | `run_r209_ab.py --arm A --post 532462542 --count 22 --allow-high-volume --template X --seed 20261019 --max-minutes 140 --output-dir artifacts\r209b_22plus\runs --i-confirm-write-authorization` | 记录 batch totals；`SENT_UNCERTAIN`→exit 7；0 写入+NOT_SENT≥2→exit 6；设备桥接风险→警告并继续 B（B 无设备依赖，按 runbook） |
| 4 | **B 臂 22 条**（synthetic） | `run_r209_ab.py --arm B --post 535465130 --count 22 --allow-high-volume --template X --seed 20261019 --max-minutes 150 --output-dir artifacts\r209b_22plus\runs --i-confirm-write-authorization` | 同上；`SENT_UNCERTAIN`→exit 7 |
| 5 | **只读收尾**（不写判官 baseline） | 调 `judge_sampler` 的只读 probe：3 帖 ×2 probes（间隔 60s，禁止混帖），记录 post-write counts；写 `r209b_pipeline_<ts>.json` | 失败只记 warning，不阻断汇总 |

**Batch 输出目录说明**：按 Lead 指定，A/B 批摘要与逐条 run JSON 写入
`artifacts\r209b_22plus\runs\`（`r209_batch_A_<ts>.json` / `r209_batch_B_<ts>.json`）。
D+1 判官的两种接法：

```powershell
# 方式 A（推荐，无需复制）：window 输出到 judge/；final 显式给 runs/ 的 batch 路径
$JUDGE="artifacts\r209b_22plus\judge"; $RUNS="artifacts\r209b_22plus\runs"
$BASELINE="<阶段2 生成的 judge_baseline_*.json>"
$S=artifacts\r209_device_proof\judge_sampler.py
& $PY $S window --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 `
    --post 532462542 --post 535465130 --post 535413454 `
    --start 2026-10-20T03:30:00+08:00 --end 2026-10-20T05:30:00+08:00 `
    --interval 60 --output-dir $JUDGE
& $PY $S final --baseline-file $BASELINE `
    --batch-a "<$RUNS\ 最新 r209_batch_A_*.json>" `
    --batch-b "<$RUNS\ 最新 r209_batch_B_*.json>" `
    --window-json "<$JUDGE\ 最新 judge_window_*.json>" `
    --identity UUID01e538ef8e35d39d7ca1344c3ae937f7 --output-dir $JUDGE
# 13:05 复核：同 final 再跑一次

# 方式 B（若坚持用 judge_night.py）：先把最新两个 batch JSON 复制进 judge/，再按
# docs/R209B_RUNBOOK.md §4 跑 judge_night.py --mode night / --mode recheck。
```

**汇总 JSON（`artifacts\r209b_22plus\r209b_pipeline_<ts>.json`）字段**：
`confirm_token`（明文授权标记，由 Lead 提供）、`stages[]`（每步 command/exit_code/耗时/stdout tail/时间）、
`proxy`（check 结果 code/msg/exit 等）、`preflight1a/1b`（verdict/template）、
`baseline`（baseline_file/selection）、`batch.A/B`（path/totals/stopped_early/volume）、
`post_write_probes`（3 帖 ×2 probes 原始结果）、`totals`、`warnings`、`exit_code`、`started_at/finished_at`。

---

## 3. R213 retry pipeline 阶段

| 阶段 | 内容 | 失败动作 |
|---|---|---|
| 0 | 代理恢复单查（复用 r209b 的 `check_proxy_once.py`，1 次） | exit 2 |
| 1a/1b | 真实 preflight X + 11/15.8.8（`--output-dir artifacts\r213_factory\preflight`） | exit 3 |
| 2 | smoke 3 条：`run_r213_factory.py --post 527302399 --count 3 --template-pool "X,11/15.8.8" --seed 3 --timeout 60 --i-confirm-write-authorization` | 不重试：`SENT_UNCERTAIN`→exit 7；exit≠0 或 confirmed≠3 → exit 4 |
| 3 | post-smoke baseline（只读；仅 smoke 有写入时；`judge_sampler.py baseline --post 527302399 --post 535413454 --output-dir artifacts\r213_factory\judge`） | exit 5（只读失败不改变已写入事实，但需报告） |
| 4 | 写 `r213_retry_pipeline_<ts>.json`（proxy/preflight/smoke totals/factory 路径/baseline/时间线） | — |

- smoke 成功判据：`attempted=3 / sent_confirmed=3 / delta_sum=3 / cad_2success_runs=3 / exit=0`；
  模板序列应为 **X → 11/15.8.8 → X**。
- 授权：旧 attempt 1/2 合计 read POST=0，本轮 **3 条**为全部剩余；第一条再失败即终止（无 attempt 4）。
- D+1 判官按 `docs/R213_RETRY.md` §4（2 帖窗口 + final `--writes-a 3 --writes-b 0` + 13:05 复核）。

---

## 4. 执行前置（两 pipeline 共用）

1. **代理恢复**：Lead 侧 06:54 单查仍 `code=10010`；恢复后先跑
   `artifacts\r209b_22plus\check_proxy_once.py`（1–2 次以内），把 `proxy_probe_*.json` 给 Lead。
2. **Lead 新 GO + token**：
   - R209-2：44 条授权 token（示例 `LEAD-APPROVED-R209B-22PLUS`，实际以 Lead 消息为准）；
   - R213 retry：3 条授权 token（新 GO；旧 R213 token 对应已结束的 attempt 1/2）。
3. **设备/App**：iPhone 7 Plus / iOS 15.8.8；relay `127.0.0.1:27146`（禁 27042）；App 前台
   （挂起用 `tidevice launch` 恢复，PID 会变，记录）；无其它实验占用。
4. **帖子冻结**：R209-2 只写 532462542/535465130（control 535413454 只读）；**527302399 不参与**；
   R213 retry 只写 527302399（control 535413454 只读）；R209 三帖不写。
5. **时间**：同一晚只跑一个写入 pipeline；R209-2 00:30 硬停（A 19:30/140min、B 21:30/150min 兜底）；
   R213 retry 12:45 前全部 detach。D+1 判官窗口 03:30–05:30 + 05:35 final + 13:05 复核。
6. **止损**：`NOT_SENT` 不补发；`SENT_UNCERTAIN` 停；失败率/设备桥接风控按 runner 内建
   （`max_failures=2`、失败率 1/3、device_bridge_risk）执行；pipeline 只在阶段边界汇总与停止。

---

## 5. 预算

| 项 | R209-2 | R213 retry |
|---|---|---|
| read POST（授权） | 44（A22+B22） | 3 |
| proxy 提取 | 44 | 3（+preflight 里的代理验证各 1 次） |
| mint / attest / `/cad` | 22 / 22 / 22（仅 A 臂） | 3 / 3 / 3 |
| HTTP 估算 | 1276–1936 | 87–132 |
| 墙钟估算 | ≈4.1–4.3h（串行） | ≈10.5–19.5min |
| 汇总文件 | `runs/` batch + `r209b_pipeline_<ts>.json` | `factory_<ts>.json` + `runs/<ts>/` + `r213_retry_pipeline_<ts>.json` |

---

## 6. dry-run 证据（2026-10-19 06:55，离线实跑）

### 6.1 R209B pipeline

```
exit=0, verdict=pass, dry_run=true, network_requests=0, device_connections=0, stages=6
断言（13/13 全 ok）：
runner_exists / sampler_exists / proxy_check_script_exists / python_exists / identity_exists /
token_required_for_real_run / arm_a_flags / arm_b_flags / baseline_fixed_assignment /
runner_a_dry_run_volume / runner_b_dry_run_synthetic / baseline_dry_run / proxy_check_script_importable
```
- `runner_a_dry_run_volume`：`effective_max_reads_per_post=25 / high_volume_authorized=true /
  network_requests=0 / device_connections=0`；
- `runner_b_dry_run_synthetic`：`devicecheck_mint=0`、`high_volume=true`；
- `baseline_dry_run`：`fixed_assignment=true / expected_detail_requests=6 / network_requests=0`；
- `--dry-run --confirm-token TEST-ONLY-PLACEHOLDER`：`token_provided=true` 且 **0 网络/0 设备**（不执行）。

### 6.2 R213 retry pipeline

```
exit=0, verdict=pass, dry_run=true, network_requests=0, device_connections=0, stages=5
断言（13/13 全 ok）：
factory_exists / runner_exists / sampler_exists / proxy_check_script_exists / python_exists /
identity_exists / smoke_flags / baseline_posts / factory_dry_run_sequence /
preflight_dry_run_iphone_x_d22_ios_15_6_1 / preflight_dry_run_iphone_11_n104_ios_15_8_8 /
baseline_dry_run / proxy_check_script_importable
```
- `factory_dry_run_sequence=true`：`template_sequence = X → 11/15.8.8 → X`、`network_requests=0`、
  `device_connections=0`；
- `smoke_flags`：`--post 527302399 --count 3 --seed 3 --timeout 60 --i-confirm-write-authorization` 齐全；
- 两模板 offline preflight dry-run 均 `verdict=pass`；baseline dry-run `expected_detail_requests=4`。

### 6.3 无真实产物 / 无网络 / 无设备

- dry-run 前后：`artifacts\r209b_22plus\preflight`、`\runs` **不存在**；`r209b_pipeline_*.json`、
  `r213_retry_pipeline_*.json` 均 **0 个**；无 `proxy_probe_*.json`（未跑真实检查）。
- 两个脚本真实路径在无 token 时均 **exit 2**（不启动任何阶段、不建连、不 mkdir）。
- 未调用设备（无 tidevice/frida），未联网（dry-run 子命令均为本地 `--dry-run`）。

---

## 7. 参考

- 设计：[docs/R209B_PLAN_22PLUS.md](R209B_PLAN_22PLUS.md)
- Runbook：[docs/R209B_RUNBOOK.md](R209B_RUNBOOK.md)
- R213 retry：[docs/R213_RETRY.md](R213_RETRY.md)
- 代理恢复：[artifacts/r209b_22plus/PROXY_RECOVERY.md](../artifacts/r209b_22plus/PROXY_RECOVERY.md)
