# experiments —— 新设备游客纯协议探针（**代码已就绪，未执行**）

> 状态：**DRAFT**。本目录只有构造/执行代码；本轮**没有发送任何线上请求**。
> 需 Lead 批准 `plan` 的 approval_token 后，才由 `execute.py --execute` 发送。
> 传输层基础：`../transport.py`（逐字节对齐 ClientHello + 精确 h2）；签名：`../headers.py`
> → `sign_rctk.signed_header_pairs()`（结案算法，105/105 真机抓包离线对拍通过）。

## 文件

| 文件 | 作用 |
|---|---|
| `guest_profile.py` | 合成新设备 profile（install_token / uuid / IDFV / 机型系统屏幕/网络/构建号）；seed 可复现，**不复用真机值** |
| `build_plan.py` | 从真机抓包/模板生成 E1/E2/E3 计划；产出 `artifacts/transport/experiments/plan_*.json/.md`；**不联网** |
| `execute.py` | 受控执行器：默认 PREVIEW；`--execute` + approval-token + ledger(≤3 同字节) 才发请求；解析 Set-Cookie api_uid 供下一步使用 |
| `README.md` | 本文件（计划、命令、预算、风险、判据） |

## 实验序列（Lead 定稿）

| ID | 请求 | 目的 | 预算 |
|---|---|---|---|
| **E1** | `POST api.pinduoduo.com/api/app/v1/bd/query`（Lead 指定） | 观察 status / Set-Cookie(api_uid) / body；判定新设备 api_uid 获取路径 | 1 次 |
| **E1m**（可选） | `POST meta.pinduoduo.com/api/app/v1/bd/query` | **真机抓包实际主机**（164945 transcript，libboringssl 栈）；与证据一致的对照 | 1 次 |
| **E2** | `GET api.pinduoduo.com/api/alexa/homepage/hub`（真机 query 模板，install_token 换新；去 anti-token/etag；rctk 现算；cookie=E1.api_uid） | 新设备是否可拿首页（200/403/其它） | 1 次 |
| **E3** | E2 + `etag`(真机 pdd_id) + `anti-token`(真机模板值，replay) + cookie=E2.api_uid | E2 失败时定位门在 anti-token/etag/pdd_id | 1 次 |

**E1 证据修正（重要）**：真机 `POST /api/app/v1/bd/query` 实际抓在 **meta.pinduoduo.com**
（`transcript_20261021_164945.json` conn15，`libboringssl` 栈，头里**没有** rctk/anti-token，
响应只有 `{"server_time": ...}` 且**没有 Set-Cookie**）。Lead 指定的 `api.pinduoduo.com`
组合未在真机观察到，因此计划同时生成 E1(api) 与 E1m(meta)，**建议先批 E1m 或明确 E1 组合的
预期**。

**api_uid 证据修正（重要）**：171507 抓包里 `api.pinduoduo.com` 的**全部响应**（含 403）
都带 `set-cookie: api_uid=…`（12 条不同值/轮）。因此 E1 不是 api_uid 唯一来源；若 E1 无
Set-Cookie，E2 响应本身也会下发 api_uid，可在 E2 后单独评估是否值得用新 api_uid 重试
（重试是**新字节**，需另计预算，默认不做）。

## 请求预算与安全（写入 execute.py 硬约束）

* 每实验 1 次；同一 wire 字节 sha256 的累计尝试 ≤ **3**（`ledger.json` 跨运行持久）。
* 默认只执行 `--ids E1`；其余需显式指定，避免一口气打光预算。
* 传输层失败（TLS/DNS/HTTP2）立即停止，不重试、不继续后续实验。
* 只读接口（bd/query、hub 均为读），不登录、不改账号/设备状态、不写业务数据。
* 合成设备：install_token/uuid/IDFV 全部 seed 生成（`guest_profile_seed_*.json`），
  **不复用真机身份材料**；UA/机型沿用 iPhone9,4/15.8.8（同 build 合理组合）。
* **E3 风险**：`etag=imjn1yym`（真机 pdd_id）与 `anti-token`（真机时效材料）是 replay，
  可能让服务端把合成设备与真机身份关联（风控可见性）；非必要不批，或先只批 E1/E1m/E2。
* 请求失败/被风控的可见性：新设备 + 合成安装标识 + 无注册链，服务端可能返回
  403/`error_code=40003`（与 scaffold 简单 GET 同款）或下发 api_uid；本实验目的就是记录
  失败层与响应差异，不做绕过。

## 命令

```powershell
$root='E:\PythonCodeObject1\ios_reverser_opus'
$env:PYTHONIOENCODING='utf-8'

# 1) 生成计划（离线，不发请求）——固定 seed 可复现同一台合成设备
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\experiments\build_plan.py" --seed 20261021

# 2) 预览（默认模式，不发请求）：确认目标/头/依赖占位符
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\experiments\execute.py" `
    --plan "$root\projects\pdd\artifacts\transport\experiments\plan_seed20261021_<ts>.json" --ids E1

# 3) 批准后执行（示例；approval-token 取 plan 里的值，改计划即失效）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\experiments\execute.py" `
    --plan "...\plan_seed20261021_<ts>.json" --ids E1 --execute --approval-token <token>
#    然后按结果决定是否 E2 / E3（每次单独批准、单独命令）：
#    ... --ids E2 --execute --approval-token <token>
#    ... --ids E3 --execute --approval-token <token>
```

## 产物与判读

* `artifacts/transport/experiments/`：
  - `guest_profile_seed_<seed>.json` 合成设备 profile
  - `plan_seed<seed>_<ts>.json/.md` 计划（含 approval_token / 每实验 body+header 顺序 + 判据）
  - `ledger.json` 同字节预算账本；`state.json` 跨实验状态（api_uid/etag）
  - `logs/` 每次请求的 transport 日志（逐层耗时、TLS 指纹、h2 帧、响应头）
  - `run_<ts>.json` 执行报告（status/set-cookie/api_uid/失败层/decision_hint）
* 判读顺序固定为失败层次：`TLS → DNS → TCP → HTTP/2 → HTTP status → body.error_code`。
  403 + `"error_code":40003` = 业务/风控层（传输层已对齐，不是 TLS/h2 失败）。

## 本轮未做的事

* 未执行任何 E1/E2/E3 请求；未生成线上 api_uid；未修改设备/账号状态。
* anti-token 算法仍未结案（algo-risk），E3 只能 replay 真机模板值；若 algo-risk 结案可替换成
  现算值再评估。
