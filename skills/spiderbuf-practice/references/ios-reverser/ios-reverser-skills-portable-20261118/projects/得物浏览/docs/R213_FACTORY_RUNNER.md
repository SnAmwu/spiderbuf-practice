# R213 多模板 device-proof 工厂运行器

- 状态：**离线实现完成，未执行线上写入**（代码 + dry-run；执行需 Lead 在 R209 判官 05:35 final 后 GO）
- 日期：2026-10-19（Asia/Shanghai）
- 角色：r209-harness（task-15）
- 证据标记：**[RAW]** 原始文件/实跑可复核｜**[DOC]** 仅文档｜**[INFER]** 推断

---

## 0. 一句话

把已单独证过的「新身份 + 真机 dct/att + 真机 `/cad` + 1 次阅读」流程做成**可重复工厂**：
每条工厂单元随机一个设备模板（fixture 模板走 `build_live_cad_body`，generated 模板走
cross-template `/cad`），串行调用 R209 A 臂运行器（每条一个独立进程），汇总模板分布、
成功/失败、每条 run 记录与 `o_bitmap` 摘要，输出 `factory_<ts>.json`。

R213 不是 R209 的对照实验复制：**R209 测留存（L3）**，R213 测**产能/一致性（L2 即时链 +
证据完整性）**。

---

## 1. 背景：两条已证单身份路径

| # | 路径 | 证据 | 对工厂的含义 |
|---|---|---|---|
| 1 | iPhone X/15.6.1 **fixture** 模板：真机 mint dct/att + 真机 `/cad` 963 B → `2success`；`/r(dct)`、`/r(att)` 200 | `artifacts/r208_device_backed/REPORT.md` §0/§4 [RAW] | 模板 `cad_fixture_id` 非空 → `build_live_cad_body` |
| 2 | iPhone 11/15.8.8 **generated** 模板：真机 mint dct/att + cross-template `/cad` → `2success`、JWT verified | `artifacts/r210_factory_pilot/pilot_register_20261019_003551.json` [RAW] | generated 模板 → `make_cross_template_cad_factory`（R180/R210 路径） |
| 3 | 设备侧 `/cad` 编码器支持两种 plain：R175 fixture plain（584 B）与 retarget 后的 cross-template plain（584 B） | `pure_client/ios_hardware_cad.py` `build_same_phone_cad_plain` / `build_cross_template_cad_plain` [RAW] | 工厂按模板 `cad_fixture_id` 二选一 |
| 4 | 模板池 = 29 个启用模板（1 online_verified + 28 generated） | `pure_client/device_templates.py` `enabled_device_templates()` [RAW] | `--template-pool auto` 全池；`list` 指定子集 |
| 5 | R208-B 崩溃教训（mint 后 `_Block_release→objc_msgSend` SIGSEGV）已由 task-4 加固与 R209 9 连跑验证 | `artifacts/r208_device_backed/REPORT.md` §6、`EXECUTION_LOG.md` §3 [RAW] | 每条一个独立子进程，App 崩溃只污染一条 |

---

## 2. 与 R209 单变量实验的区别（不要混用结论）

| | R209 A/B 实验 | R213 工厂 |
|---|---|---|
| 目的 | 设备证明是否影响**留存**（L3） | 真机证明链的**可重复产能/一致性**（L2 + 证据完整性） |
| 模板 | **固定** iPhone X/15.6.1（单变量） | **随机/指定池**（多模板） |
| 臂 | A 真机证明 vs B 纯 PC 合成 | 只有 device-proof（A 臂实现）；不做纯 PC 对照 |
| 帖子 | 两条自然基线接近的帖子 + 对照帖，冻结 | 一条由 Lead 指定的帖子；同样受单帖 ≤10 条上限 |
| 判官 | 次日 05:30+08 只读计数 + 03:30–05:30 窗口 + 对照 N | 每条 `SENT_CONFIRMED + delta=1`、`/cad 2success`、`o_bitmap`、字段齐全 |
| 可复用结论 | 留存方向 | **不能**用工厂结果反推留存；工厂失败也不否定 R209 留存结论 |

R213 的每条 run 复用 R209 运行器与记录结构，所以两条线的原始证据可以互查；但**不要把
工厂的"都能注册/都能 +1"写成"证明有效"**——那正是 R208 已经划清的边界（即时接受 ≠ 验签
接受 ≠ 留存）。

---

## 3. 模板池策略

### 3.1 `--template-pool auto`（默认）

- 池 = `enabled_device_templates()` 全部 29 个（含 1 个 fixture + 28 个 generated）；
- 每条 run 用 `random.Random(--seed).choice(pool)` 抽取（**有放回**，允许重复模板）；
- dry-run 打印 `template_sequence`（模板 + `cad_mode` + runner seed），与实际执行**同序**（可复现）；
- 记录 `template_pool.warnings`：
  - cross-template `/cad` 的 `2success` 证据目前只有 `iphone_11_n104_ios_15_8_8`（R210 pilot）；
  - 其余 27 个 generated 模板的 `/cad` 是否被服务端接受**未证**；若某条 `/cad` 被拒，
    A 臂运行器会当场失败（记录 `NOT_SENT`），工厂按失败率止损。

### 3.2 `--template-pool <逗号列表>`（显式池）

- 例：`--template-pool iphone_x_d22_ios_15_6_1,iphone_11_n104_ios_15_8_8`；
- 只允许 `enabled_device_templates()` 中的模板 ID，未知 ID 直接拒绝；
- 建议执行顺序（保守 → 扩张）：
  1. 先跑两条**已证**模板（X fixture + 11/15.8.8 cross-template），确认工厂在真机上可重复；
  2. 再按机型/OS 分桶扩张（如 12/13 的 15.6.1 与 15.8.8），每次 2–3 条；
  3. 最后再开 `auto` 全池——全池会引入 iOS 16/17/18/26 的 generated 模板，`/cad` 未证，
     失败率止损会生效，属于"探测"而非"产能"。

### 3.3 每条 run 的模板分派

| 分派点 | 实现 |
|---|---|
| R209 运行器 profile | `--template <tpl>`（R213 扩展），`DeviceProfile.fresh(seed, template_id=args.template)` |
| device provider | `IosHardwareAttestationProvider(target_template_id=args.template)`（只影响 `/call` 内 hardware_attestation 事件，不改变真机 mint 来源） |
| `/cad` = fixture 模板 | `build_live_cad_body(profile, remote, attach_existing=True)`（attach-only） |
| `/cad` = generated 模板 | `make_cross_template_cad_factory(remote)`；该 pure_client 工厂无 `attach_existing` 参数，R213 在创建前用 attach-only 预置共享 App session，保证工厂命中缓存、不会 kill/spawn |
| `DewuSession.create_fresh` | `template_id=args.template` |
| run record `template_id` | 取**实际 profile** 的 `profile.template_id`（并校验 `template_matches_request`） |

---

## 4. 用法

### 4.1 R209 运行器的 R213 扩展（`artifacts/r209_device_proof/run_r209_ab.py`）

```powershell
$env:PYTHONPATH="E:\PythonCodeObject1\ios_reverser_opus\projects\得物浏览\pure_client"
$PY="E:\PythonCodeObject1\ios_reverser_opus\.venv\Scripts\python.exe"

# 默认模板（iPhone X fixture）——默认行为不变
& $PY run_r209_ab.py --arm A --post 528188360 --dry-run

# generated 模板 → cross-template /cad
& $PY run_r209_ab.py --arm A --post 528188360 `
    --template iphone_11_n104_ios_15_8_8 --dry-run

# 单条真实执行（工厂内部就是这么调用的）
& $PY run_r209_ab.py --arm A --template iphone_11_n104_ios_15_8_8 `
    --post <post> --count 1 --i-confirm-write-authorization

# 离线 preflight 校验（强制 --skip-device/--skip-proxy，不写预检文件；可随时复核）
& $PY run_r209_ab.py --arm A --template iphone_11_n104_ios_15_8_8 `
    --preflight --dry-run

# 执行阶段真实预检（设备 + 代理；落 r209_preflight_*.json）
& $PY run_r209_ab.py --arm A --template iphone_11_n104_ios_15_8_8 `
    --preflight --output-dir artifacts\r213_factory\preflight
```

dry-run 新增字段：`template`（模板规格：status/machine/board/os_version/cad_fixture_id/
cad_mode）、`cad_mode`、`cad_factory`；`--preflight --dry-run` 输出
`dry_run=true / writes=0 / network_requests=0 / device_connections=0` +
`forced_offline_skips=["--skip-device","--skip-proxy"]`。默认 `--template` 仍为
`iphone_x_d22_ios_15_6_1`，`--arm B` 行为、授权门、止损完全不变。

### 4.2 工厂运行器（`artifacts/r213_factory/run_r213_factory.py`）

```powershell
# 计划/预算（离线：0 网络、0 设备动作、不写文件）
& $PY run_r213_factory.py --post 527302399 --count 3 --dry-run
& $PY run_r213_factory.py --post 527302399 --count 2 `
    --template-pool iphone_x_d22_ios_15_6_1,iphone_11_n104_ios_15_8_8 --seed 3 --dry-run

# 真实执行（必须有 Lead/用户写入授权；目标帖/条数/顺序以 GO 消息为准）
& $PY run_r213_factory.py --post 527302399 --count 3 `
    --template-pool "iphone_x_d22_ios_15_6_1,iphone_11_n104_ios_15_8_8" `
    --seed 3 --i-confirm-write-authorization
```

| 参数 | 默认 | 说明 |
|---|---|---|
| `--post` | 必填 | 纯数字 contentId（由 Lead 指定；不得是 R209 冻结帖） |
| `--count` | 3 | 工厂单元数，1..10（单帖写入上限；历史 >20 条/帖全清） |
| `--template-pool` | `auto` | `auto`=全池随机；或逗号分隔的显式模板 ID 列表 |
| `--seed` | 20261019 | 模板派发 + 每条 runner seed 的 RNG 种子（dry-run 与执行同序） |
| `--remote` | `127.0.0.1:27146` | 设备端魔改 Frida relay（禁 27042） |
| `--timeout` | 30.0 | runner 单条 HTTP timeout |
| `--lease-minutes` | 10 | 每条代理租期 |
| `--run-timeout-minutes` | 10.0 | **单条 run 子进程超时** |
| `--max-minutes` | 180.0 | 工厂整批墙钟上限 |
| `--stagger-seconds` | 60.0 | 条目之间固定间隔（串行） |
| `--max-failures` | 2 | `NOT_SENT` 累计达该值停工厂（不补发） |
| `--max-failure-rate` | 0.34 | 失败率阈值 |
| `--dry-run` | — | 打印计划/预算；`network_requests=0`、`device_connections=0` |
| `--i-confirm-write-authorization` | — | 写入授权门：缺失时 exit 2，不启动任何子进程 |

退出码：`0`=全部 `SENT_CONFIRMED` 且 `delta_sum==sent_confirmed`；`3`=部分完成/提前止损；
`4`=出现 `SENT_UNCERTAIN`（立即停）；`5`=设备桥接风险停止（立即停）；`2`=参数/授权门拒绝。

### 4.3 工厂子进程调用形态

```text
<root>.venv\Scripts\python.exe artifacts\r209_device_proof\run_r209_ab.py
  --arm A --template <tpl> --post <post> --count 1 --seed <run_seed>
  --remote 127.0.0.1:27146 --timeout 30 --lease-minutes 10
  --output-dir artifacts\r213_factory\runs\<ts>
  --i-confirm-write-authorization
```

- 每条一个**独立进程**：App 崩溃 / Frida 桥接失败 / 代理失败只污染一条；
- 每条独立 mint：真机 dct/att 是一次性材料，不重放、不跨身份复用；
- stdout 里解析 R209 `_compact_entry`（含 `record_file`），再读 run record 做汇总；
- 若 stdout 解析失败，只认「本次 launch 之后新出现」的 run record（防止把上一条当本条）。

---

## 5. 证据字段

### 5.1 每条 run（R209 运行器已有，工厂不改结构）

| 字段 | 说明 |
|---|---|
| `template_id` | 实际 profile 的模板 ID；`template_spec` 含 status/machine/board/os/cad_mode |
| `identity.device_uuid_sha256` / `_suffix` | 新身份标识（哈希，不落明文） |
| `proxy.route_id_sha256` / `exit_ip_sha256` / `exit_matches` | 出口 IP 证据 |
| `registration.stages[]` | 逐阶段 `stage/status/c/code/msg/body_length/body_sha256/body_text`（`/o`、`/n`、`/cad`、`client/init`、`/call`、`/r(*)`、`hardware_attestation`） |
| `o_bitmap` + `o_bitmap_source` | `/o` 短标量 policy bitmap（`birth_client.o_bitmap_snapshot`；长值 `<len:N>` 防泄漏） |
| `cad` / `proof.cad_source` | 实际 `/cad` 编码路径（fixture / cross-template）与 attach-only 元数据 |
| `delivery_state` / `before_count` / `after_count` / `delta` / `read_post_at_ms` | 阅读上报证据 |
| `after_checks[]` / `read_report` | 计数复查 + 上报完整响应 |
| `http.requests_by_path` / `read_report_requests` | 写入面审计（每条应恰好 1 次 read POST） |
| `secrets_included=false` | 敏感响应字段只留长度/sha256 |

### 5.2 工厂汇总（`artifacts/r213_factory/factory_<ts>.json`）

| 字段 | 说明 |
|---|---|
| `post` / `seed` / `requested_count` | 工厂参数 |
| `template_pool` | mode/pool_size/fixture 与 cross-template 列表/known evidence/warnings |
| `template_sequence[]` | 每条计划：index/template_id/template 规格/runner_seed/cad_factory（与执行同序） |
| `template_distribution` | 实际模板分布（按 `runs[].template_id`） |
| `runs[]` | 每条：template_id、template_spec、exit_code、delivery_state、before/after/delta、`read_post_at_ms`、`device_uuid_sha256`、proxy、registration（stage_names/stages/cad/cad_2success）、**o_bitmap 摘要**、record_file、record_lookup、wall_seconds、error |
| `totals` | attempted/sent_confirmed/sent_uncertain/not_sent/delta_sum/delta_exactly_one_runs/**cad_2success_runs**/**o_bitmap_identical_runs**/**o_bitmap_missing_runs** |
| `stopped_early` / `exit_code` | 止损原因与退出码 |
| `partial_write_at_ms` | 工厂运行期的进行中摘要落盘时间（异常中断也留证据） |

`o_bitmap` 摘要 = 与真机 baseline（`artifacts/r209_device_proof/o_bitmap_native_baseline.json`，
R208 两次冷启动逐字节一致）的 diff：`identical_to_native`、`added_in_run`、`missing_in_run`、
`changed`。该 baseline 是 31 键真机 `/o` policy bitmap；差异是**证据**而不是自动失败条件
（工厂失败判据是 delivery/即时链），但 `totals.o_bitmap_identical_runs` 必须随报告一起读。

---

## 6. 执行前置（Lead GO 之后）

1. **R209 判官完成**：03:29–05:30 窗口 + 05:35 final + 13:05 复核跑完、Lead 给出 GO；
   判官窗口期间**不上机、不跑工厂**。
2. **设备**：iPhone 7 Plus / iOS 15.8.8 / UDID `RETIRED_DEVICE_UDID…`，DUApp 6.1.5.510 前台运行，
   Frida relay `127.0.0.1:27146`（禁 27042）；全程 attach-only，不 spawn/kill/重装/清状态。
3. **代理**：思邺天 API 可用、出口验证通过（先排除 `code=10010` ip 白名单）；工厂 N 条 =
   N 次代理提取，注意配额。
4. **写入授权**：Lead/用户明确批准目标帖与条数（默认 3 条）；目标帖**不得是 R209 冻结帖**
   （`532462542` / `535465130` / `528188360`，以 final 完成为准）。
5. **先预检再工厂**：
   `run_r209_ab.py --preflight --arm A --template <首个模板>`（设备 + `/cad` 重编码 + mint +
   代理 + 模板 `/cad` plain 构建），通过后再启动工厂；多模板批次建议对每条模板各预检一次
   （或至少 fixture 与 generated 各一次）。
6. **止损纪律**：`SENT_UNCERTAIN` 立即停工厂；设备桥接风险立即停；`NOT_SENT` 不补发；
   失败率 > 1/3 停；每帖 ≤10 条。
7. **不碰**：27042、他人 relay、frozen posts、App/Keychain/容器、pure_client 业务代码。

---

## 6.5 执行计划（Lead 2026-10-19 决策；等 05:35 判官 final 后 GO）

> 本节是"照单执行"清单。**当前仍待命**：R209 判官 03:29–05:35 窗口与 13:05 复核结束、Lead 发出
> `GO` 后才上机；GO 消息会带 `R213 token + post + count + template 顺序`。

### 6.5.1 已定决策

| 项 | 决策 | 备注 |
|---|---|---|
| 目标帖 | **首选 `527302399`**（R209 未触碰；10-18 23:00:50 只读基线 **78**） | 基线文件 `artifacts/r209_device_proof/baseline_20261018b/judge_baseline_20261018_230050.json`；避免复用 R209 A/B/control 三帖 |
| 备选 | `535413454`（同基线文件 **320**；R209 未触碰） | 高基线：3 条写入的相对影响小、判官噪声大；仅在首选不可用时使用并标注 |
| R209 三帖 | `532462542` / `535465130` / `528188360` **等 05:35 final 后解冻，也不用于工厂 smoke** | 防止混帖/污染 R209 判官 |
| 模板顺序 | smoke 先跑两条**已证**模板：`iphone_x_d22_ios_15_6_1`（fixture 直连 `/cad`）→ `iphone_11_n104_ios_15_8_8`（cross-template `/cad`）→ 再一条 X（重复性） | 两条都过再按机型/OS 分桶扩到 5–8 条；`auto` 全池探测放**最后** |
| smoke 条数 | **3 条**（X、11/15.8.8、再一条 X），seed 固定 | 扩量 5–8 条等 R209 判官结论后由 Lead 决定 |
| 执行顺序（05:35 后） | R211-C2 P0 → B（900s）→ C（180s）≈30–35min → R212（spawn，7–12min）→ R213 preflight×2 → **R213 smoke（3 条，≈15–20min）** → 汇总 | **12:45 前全部 detach**；13:05 判官复核前留缓冲。**R213 preflight 必须在 R212 之后跑**（R212 清数据/spawn 后 oracle 状态需重新确认）；R212 失败则 R213 跳过并报告 Lead |
| 时间门 | 若 R213 smoke 在 **12:20** 前无法启动，则顺延，不赶 12:45 | 由 Lead 在执行时确认 |

### 6.5.2 smoke 模板顺序 ↔ seed 映射（工厂 `--template-pool "X,11"` + `--count 3`）

`plan_sequence()` 用 `random.Random(seed).choice(pool)` 逐条抽；下列 seed 可复现对应顺序
（已离线遍历验证，seed 取满足该顺序的最小值）：

| 期望顺序（X=iPhone X fixture，11=iPhone 11/15.8.8 cross-template） | seed |
|---|---|
| **X / 11 / X（推荐）** | **3** |
| 11 / X / 11 | 23 |
| X / 11 / 11 | 1 |
| X / X / 11 | 4 |
| 11 / 11 / X | 7 |
| 11 / X / X | 5 |
| X / X / X | 2 |
| 11 / 11 / 11 | 12 |

若 GO 指定其它顺序，用上表换 seed 即可；若 GO 指定的顺序不在表内（或要求混合更多模板），
改用逐条 runner 命令（见 6.5.4 备选执行形态）。

### 6.5.3 精确命令序列（PowerShell；在项目根执行）

```powershell
# 0) 环境（每次新 shell 都要设）
cd "E:\PythonCodeObject1\ios_reverser_opus\projects\得物浏览"
$env:PYTHONPATH="E:\PythonCodeObject1\ios_reverser_opus\projects\得物浏览\pure_client"
$PY="E:\PythonCodeObject1\ios_reverser_opus\.venv\Scripts\python.exe"

# 1) 执行前离线复核（任意时刻可跑；0 网络/0 设备/0 写文件）
& $PY artifacts\r209_device_proof\run_r209_ab.py --arm A `
    --template iphone_x_d22_ios_15_6_1 --preflight --dry-run
& $PY artifacts\r209_device_proof\run_r209_ab.py --arm A `
    --template iphone_11_n104_ios_15_8_8 --preflight --dry-run
& $PY artifacts\r213_factory\run_r213_factory.py --post 527302399 --count 3 `
    --template-pool "iphone_x_d22_ios_15_6_1,iphone_11_n104_ios_15_8_8" `
    --seed 3 --dry-run

# 2) 真实预检（设备 + 代理；在 R212 之后、R213 smoke 之前跑；会落 preflight JSON）
#    注意：R212 会清数据/spawn，oracle 状态需重新确认；R212 失败则跳过 R213。
& $PY artifacts\r209_device_proof\run_r209_ab.py --preflight --arm A `
    --template iphone_x_d22_ios_15_6_1 `
    --output-dir artifacts\r213_factory\preflight
& $PY artifacts\r209_device_proof\run_r209_ab.py --preflight --arm A `
    --template iphone_11_n104_ios_15_8_8 `
    --output-dir artifacts\r213_factory\preflight
# 判据：两份 preflight JSON 均 verdict=pass（device_checks / cad_encoder_reencode / mint /
#       proxy 全 ok，network_write_requests=0）。任一 fail → 不启动 smoke，先报告 Lead。

# 3) smoke（GO 之后；--i-confirm-write-authorization 是写入授权门占位——
#    只有收到 Lead GO 才加该 flag；GO token/时间记入执行日志，不写进代码）
& $PY artifacts\r213_factory\run_r213_factory.py `
    --post 527302399 --count 3 `
    --template-pool "iphone_x_d22_ios_15_6_1,iphone_11_n104_ios_15_8_8" `
    --seed 3 --i-confirm-write-authorization

# 4) 执行后核对（只读本地文件）
$latest = Get-ChildItem artifacts\r213_factory\factory_*.json |
          Sort-Object LastWriteTime -Descending | Select-Object -First 1
$s = Get-Content $latest.FullName -Raw | ConvertFrom-Json
[pscustomobject]@{
  factory_file   = $latest.Name
  exit_code      = $s.exit_code
  stopped_early  = $s.stopped_early
  attempted      = $s.totals.attempted
  confirmed      = $s.totals.sent_confirmed
  delta_sum      = $s.totals.delta_sum
  cad_2success   = $s.totals.cad_2success_runs
  o_bitmap_same  = $s.totals.o_bitmap_identical_runs
  sequence       = ($s.runs | ForEach-Object { $_.template_id }) -join " -> "
} | Format-List
```

预期（seed=3）：`sequence = iphone_x_d22_ios_15_6_1 -> iphone_11_n104_ios_15_8_8 ->
iphone_x_d22_ios_15_6_1`；`attempted=3 / confirmed=3 / delta_sum=3 / cad_2success=3`；
`stopped_early=null / exit_code=0`；`o_bitmap_identical_runs` 期望 3（若个别差异，记录 diff 但不阻断，
除非同时出现 delivery/cad 失败）。

### 6.5.4 备选执行形态（GO 要求逐条指定模板而非工厂顺序时）

工厂本身等价于下面三条串行命令（每条独立进程、独立输出目录），但**失去工厂汇总**：

```powershell
& $PY artifacts\r209_device_proof\run_r209_ab.py --arm A `
    --template iphone_x_d22_ios_15_6_1 --post 527302399 --count 1 `
    --output-dir artifacts\r213_factory\runs\manual --i-confirm-write-authorization
& $PY artifacts\r209_device_proof\run_r209_ab.py --arm A `
    --template iphone_11_n104_ios_15_8_8 --post 527302399 --count 1 `
    --output-dir artifacts\r213_factory\runs\manual --i-confirm-write-authorization
& $PY artifacts\r209_device_proof\run_r209_ab.py --arm A `
    --template iphone_x_d22_ios_15_6_1 --post 527302399 --count 1 `
    --output-dir artifacts\r213_factory\runs\manual --i-confirm-write-authorization
```

优先用 6.5.3 的工厂形态（有汇总、模板分布、o_bitmap 汇总、止损）。

### 6.5.5 smoke 判据（全部满足才算 PASS）

1. 3 条均 `delivery_state=SENT_CONFIRMED`、`delta=1`、`exit=0`；
2. 每条 `registration.stages` 有 `/cad` 200 且 `body_text=2success`，`/call`、`/r(mac)`、
   `/r(dct)`、`/r(att)` 均 `c=10000`；JWT `status=verified`；
3. 每条 record 的 `template_id` 与计划序列一致（且 `template_matches_request=true`）；
4. 每条 `o_bitmap` 存在；`totals.o_bitmap_identical_runs` 与 baseline（31 键）的差异被记录；
5. 每条 `http.read_report_requests=1`；`read_post_at_ms` 非空；
6. 设备 App 存活、无新 crash report；工厂 `stopped_early=null`、`exit_code=0`。

任一不满足：**不补发、不重试同一条**，保留 `factory_<ts>.json` + `runs/<ts>/` 原始记录，报告 Lead；
失败率/设备风险按工厂内建止损（`max_failures=2`、>1/3、SENT_UNCERTAIN、device_bridge_risk）执行。

### 6.5.6 smoke 通过后的扩张

1. 按机型/OS 分桶扩到 5–8 条：`--template-pool` 显式列出经验证桶（优先 11/12/13 的 15.6.1 与
   15.8.8）；每桶先 2 条；
2. 最后才 `--template-pool auto`（29 池）做探测——27 个 generated 的 cross-template `/cad`
   未证，失败会触发失败率止损，属**预期探测结果**；
3. 扩量条数与目标帖由 Lead 在 R209 判官结论出来后决定。

---

## 7. 预算（估算）

| count | 写入 | runner 子进程 | 代理提取 | 设备动作 | HTTP（估） | 墙钟（估） |
|---|---|---|---|---|---|---|
| 3 | 3 | 3 | 3 | 3 mint + 3 attest + 3 `/cad` | 87–132 | 10.5–19.5 min |
| 5 | 5 | 5 | 5 | 5 + 5 + 5 | 145–220 | 17.5–32.5 min |
| 10 | 10 | 10 | 10 | 10 + 10 + 10 | 290–440 | 35–65 min |

- 单条 R209 run 墙钟估 3.5–6.5 min（含代理提取、注册、出生间隔 30–150s、页面链、计数复查），
  条目间固定 60s 错峰；
- `--run-timeout-minutes 10` 是单条上限（超时按 `NOT_SENT` 记录 failure）；
- `--max-minutes 180` 是整批上限。

---

## 8. 风险与缓解

| 风险 | 影响 | 缓解 |
|---|---|---|
| 27 个 generated 模板的 cross-template `/cad` 未证 | 该条 A 臂在 `/cad` 阶段失败（`NOT_SENT`），失败率止损可能提前停工厂 | `auto` 模式显式 warning；建议先跑两条已证模板，分桶扩张；把 `/cad` 失败当作探测结果记录 |
| cross-template 工厂内部 `attach_app_process(attach_existing=False)` 在 frontmost=None 时可能 kill+spawn | 违反 attach-only、冷启动 App、改变运行态 | 运行器在创建工厂前用 attach-only 预置共享 session（`_seed_attach_only_session`）；失败即报“真机 attach-only 会话预置失败”，按设备桥接风险停 |
| App 崩溃（历史 mint 后 SIGSEGV） | 该条失败、后续条目也可能失败 | 每条独立进程；设备桥接风险立即停工厂；不自动重启 App（人工恢复后才继续） |
| 每 run 独立 Frida attach/detach（工厂 N 条 = N 次） | attach 挂起/detach 超时会让该条失败（R211-C2c 曾见 unload/detach 超时，属 CModule pin 场景，本链未复现） | 该条按 `NOT_SENT` 记录并计入失败率；连续设备风险立即停工厂；不 kill App、不 kill relay |
| 代理白名单/频控（思邺天 code=10010） | 连续 `NOT_SENT` | 预检先验证 1 次提取；`max_failures=2` / 失败率止损；N 条 = N 次提取，先确认配额 |
| 单帖写入过多（>10） | 历史证据：>20 全清，工厂无留存判官但会污染帖子 | `--count` 硬上限 10；目标帖由 Lead 指定；不与 R209 冻结帖重叠 |
| `o_bitmap` 与真机 baseline 有差异 | 不能说明设备证明无效；可能是 server policy 下发变化 | 摘要按 diff 落盘（added/missing/changed），与 delivery/cad 判据分开读；不把 diff 当失败条件 |
| 工厂与 R209 判官/其它实验抢设备 | 互相污染、判官窗口被破坏 | 工厂只在 Lead GO 后执行；判官窗口（03:29–05:35）与 13:05 复核期间不上机 |
| 子进程 stdout 解析失败/记录错配 | 汇总把上一条当本条 | stdout 解析不到时只认“本次 launch 之后新出现”的 run record，并记录 `record_lookup`；仍失败则记录 `record_file=null` 与原始 stdout/stderr tail |

---

## 9. 离线校验记录（本任务实跑，2026-10-19 02:2x）

环境：根 `.venv` Python 3.13.5，`PYTHONPATH=pure_client`；全程未联网、未连设备。

| # | 校验 | 结果 |
|---|---|---|
| 1 | `python -m py_compile run_r209_ab.py run_r213_factory.py` | **OK** |
| 2 | `run_r209_ab.py --arm A --post 528188360 --dry-run`（默认模板） | **OK**：模板仍为 `iphone_x_d22_ios_15_6_1`、`cad_mode=same-phone-fixture`、`cad_factory=build_live_cad_body (attach-only)`；其余计划/预算字段与改动前一致（仅新增 template/cad 字段） |
| 3 | `run_r209_ab.py --arm A --post 528188360 --template iphone_11_n104_ios_15_8_8 --dry-run` | **OK**：输出该模板（iPhone 11 / iPhone12,1 / 15.8.8 / status=generated）+ `cad_mode=cross-template` + `cad_factory=make_cross_template_cad_factory (+attach-only session seed)` |
| 4 | 离线 preflight（函数级，skip-device/skip-proxy）：fixture 与 generated 模板 | **pass**：`template_cad_path`/`cad_plain_build`（plain 584 B）/`cad_baseline_fixture` 全过 |
| 5 | `run_r213_factory.py --post 532462542 --count 3 --dry-run` | **OK**：`network_requests=0`、`device_connections=0`；`template_pool=auto`（29 池 + 27 generated cross-template 未证 warning）；`template_sequence` 3 条（模板/cad_mode/runner_seed）；预算 87–132 HTTP / 10.5–19.5 min / 3 子进程；`python_exists=true`、`runner_exists=true` |
| 6 | 显式池 dry-run（X + 11/15.8.8，count 2） | **OK**：序列只从该池抽；`seed=7` 可复现 |
| 7 | seed 复现性 | 同 seed 两次 dry-run 的 `template_sequence.template_id` **逐项一致** |
| 8 | 授权门：真实工厂无 `--i-confirm-write-authorization` | **exit 2**，不启动任何子进程 |
| 9 | `--count 11`（已授权） | **exit 2**，单帖上限拒绝 |
| 10 | 未知模板 `run_r209_ab.py --template no_such_template --dry-run` | **exit 2**，parser 明确报 `unknown or disabled device template` |
| 11 | 工厂汇总离线 selftest（mock `subprocess.run`，写假 run record + compact stdout） | **PASS**：3 条 → `totals.sent_confirmed=2`、`not_sent=1`、`cad_2success_runs=3`、`o_bitmap_identical_runs=2`（人为制造 1 条差异）、`record_lookup=compact_stdout`、exit=3；自测临时目录已删除 |
| 12 | 网络/设备行为 | 未联网、未连设备、未发请求；未改 `pure_client`；frozen posts/27042/他人 relay 未触碰 |
| 13 | `--preflight --dry-run`（iPhone X fixture，强制 skip 设备/代理） | **pass**：`template_cad_path` / `cad_plain_build`（584 B）/`cad_baseline_fixture` 全 ok；`writes=0`、`network_requests=0`、`device_connections=0` |
| 14 | `--preflight --dry-run`（iPhone 11/15.8.8 cross-template） | **pass**：同上 3 项全 ok；`cad_mode=cross-template`；0 写/0 网络/0 设备 |
| 15 | smoke seed ↔ 模板顺序映射 | **OK**：遍历 seed 得到 8 种顺序的最小 seed（X/11/X=**3**、11/X/11=23、X/11/11=1、X/X/11=4、11/11/X=7、11/X/X=5、X/X/X=2、11/11/11=12）；工厂 `--seed 3` dry-run 序列 = X→11→X |
| 16 | `offline_check_attach_only.py`（fake frida/session，不连设备） | **PASS**：generated 工厂创建前 attach-only 预置 1 次（`attach_existing=true`）；工厂内部 attach **cache_hit=1 / cache_miss=0 / kill_spawn_path=0**；`device.kill/spawn` 均 0 次；预置失败 → `真机 attach-only 会话预置失败…` 被 `_looks_like_device_bridge_failure` 判为设备风险；工厂在设备风险下**只跑第 1 条即停**（`stopped_early=device_bridge_risk`、exit 5）；临时目录已删 |
| 17 | 产物纪律 | 未创建 `artifacts/r213_factory/runs/`，无 `factory_*.json` / preflight JSON 落盘；离线检查临时目录已删除 |

---

## 10. 文件清单

| 文件 | 说明 |
|---|---|
| `artifacts/r209_device_proof/run_r209_ab.py` | 新增 `--template`（默认值不变）+ 模板 `cad_fixture_id` 分支 + 记录 `template_id` 取实际 profile + `o_bitmap` 顶层字段 + `--preflight --dry-run` 离线预检（0 写入）；其余授权门/止损/dry-run 不变 |
| `artifacts/r213_factory/run_r213_factory.py` | 多模板工厂：模板池/序列/串行子进程调用/汇总/预算/止损/dry-run |
| `artifacts/r213_factory/offline_check_attach_only.py` | cross-template attach-only 预置 + 失败即停的离线可复现检查（fake frida/session；不连设备） |
| `docs/R213_FACTORY_RUNNER.md` | 本文件（用法/策略/证据/前置/执行计划/风险/离线校验） |
| `artifacts/r213_factory/factory_<ts>.json` | 执行阶段产出（本任务未执行，未生成） |
| `artifacts/r213_factory/runs/<ts>/r209_run_A_01_*.json` | 执行阶段每条 run 原始记录（R209 运行器格式） |
| `artifacts/r213_factory/preflight/r209_preflight_A_*.json` | 执行阶段真实预检记录（设备+代理，`--preflight` 非 dry-run） |

---

## 11. 决策状态

### 已由 Lead 决策（2026-10-19，详见 §6.5）

1. 目标帖首选 `527302399`，备选 `535413454`；R209 三帖 final 后解冻且不用于工厂 smoke。
2. 模板顺序：smoke 先两条已证模板（X fixture → 11/15.8.8 cross-template）+ 重复一条 X；
   分桶扩 5–8 条；`auto` 全池最后。
3. smoke 条数 = 3；扩张条数等 R209 判官结论。
4. 执行窗口：05:35 GO 后 R211-C2 P0→B→C → R212 → R213 preflight×2 → smoke → 汇总；
   12:45 前全部 detach，13:05 判官复核留缓冲；smoke 最晚 12:20 启动。

### 仍待 GO / Lead 现场确认

1. **GO token**：写入授权凭据（Lead 消息内），执行时记入执行日志；命令中只有
   `--i-confirm-write-authorization` 授权门 flag，不含 token 明文。
2. **GO 指定的最终 post/count/template 顺序**：若与本文件 §6.5.2 的推荐顺序不同，
   按 seed 映射换 seed，或改用 §6.5.4 逐条 runner 命令。
3. **扩张计划**：smoke 通过后扩量条数/模板桶/目标帖由 Lead 定。
4. **与 R211-C2/R212 的现场排序**：按 §6.5.1 表执行，冲突时以 Lead 现场指令为准。
