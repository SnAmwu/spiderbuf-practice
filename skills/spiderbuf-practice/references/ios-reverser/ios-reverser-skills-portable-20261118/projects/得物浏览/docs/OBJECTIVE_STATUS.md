# 目标完成度矩阵（Objective Status，2026-10-19 06:56 快照）

> 目标：在 iPhone 7 Plus（iOS 15.8.8，`RETIRED_DEVICE_UDID…`）上完成得物 6.1.5.510 设备注册/风控/签名/白盒谱系全栈对齐；真机 DeviceCheck/App Attest + `/cad` 编码器替代 PC 合成；补齐 Cronet/第二栈/伴随面/SLS；交付"新设备模板 + 新出口 IP + 新游客身份 + 真机硬件证明"流水线；即时语义 + 次日留存双层验收。

## 1. 逐项状态

| # | 目标要件 | 状态 | 证据 |
|---|---|---|---|
| 1 | 设备注册谱系（材料/生产者/消费） | **DONE** | `docs/R208_DEVICE_GROUND_TRUTH.md`、`docs/R208_LINEAGE_MATRIX.md`（31 材料/45 步）、`docs/R207*` |
| 2 | 真机 DeviceCheck/App Attest 材料 | **DONE** | R208 capture：DC 2257 B（sha `b49365d5…`）、Attestation 5348 B（Apple 链校验 VALID）；R209 A 臂 9/9；R212 spawn 复证（DC 2257/ATT 5348） |
| 3 | 真机 `/cad` 编码器替代 PC 合成 | **DONE** | R208-B `/cad 200 "2success"`；R210 跨模板 pilot（iPhone 11/15.8.8）；R213 attempt1 `/cad 2success` + `o_bitmap` 31 键与真机 baseline 一致 |
| 4 | 签名/白盒（Sanwa key16/skc36/ltk/dhw/adi/JWT） | **DONE（对拍级）** | `pure_client` 55 文件/449 tests；JWT verified 680 B；`/r(*)` c=10000；R208_LINEAGE_MATRIX |
| 5 | 风控面 | **PARTIAL** | `/o` 316 B 策略位图已解码 + 每次注册自动落 `o_bitmap` + native baseline diff（`compare_o_bitmap.py`）；键语义未知（黑盒签名）；`flg/adl/rc/redt` 等未解释 |
| 6 | 传输层：Cronet 主栈 | **DONE（读侧）** | R211-B timeline；R211-C2 B：122 响应体/3.26 MB、host 分布、h2/h1；冷启动 87 请求 method/URL |
| 7 | 传输层：第二栈（system libboringssl → dav `/r`） | **DONE（观测）** | R208/R211 timeline；请求体未采（读侧已覆盖） |
| 8 | 伴随面/SLS | **PARTIAL** | `docs/R211_COMPANION_SPEC.md`：`/sa` 10s POST 心跳、8 个 SLS logstore、启动+5/10min、client-log zip、app-log、18 个启动 API method；**请求体盲区**（`upload_body/STOP_DECISION.md`） |
| 9 | 新设备模板（跨模板） | **DONE（2 模板实证）** | iPhone X fixture + iPhone 11/15.8.8 cross-template；R213 factory runner（`--template`/pool/seed/dry-run） |
| 10 | 新出口 IP | **BLOCKED（外部）** | 思邺天代理 `code=10010` 白名单；本机出口 `209.137.178.248`；`PROXY_RECOVERY.md` |
| 11 | 新游客身份 | **DONE** | R212 spawn 出生链：`/clean`→`/r`×3→`/cad` 200(1231B)→`/o` 316B→`/n`→`/call`→`client/cold2`→晚到 `/r` 812B；`client/init` 未观测（开放） |
| 12 | 真机硬件证明流水线 | **READY（smoke 待代理）** | R210 pilot + R213 runner dry-run；R213 smoke 两次 attempt 0 写入（一次网络瞬态、一次代理阻塞） |
| 13 | 即时语义验收 | **DONE** | 全部注册链：`/cad 2success`、`/call` c=10000、`/r(mac)/(dct)/(att)` c=10000、JWT verified、`o_bitmap` identical |
| 14 | 次日留存判官 | **PARTIAL（关键未决）** | R209 judge：A 24→33 / B 27→36（9/9 全留）；对照 40→18（窗口内对账）；矩阵 `below_volume_threshold`；**22+ 复验待代理**（`docs/R209B_PLAN_22PLUS.md`/`R209B_RUNBOOK.md`） |

## 2. 未决/盲区（明确列出，不夸大）

1. **22+ 阈值以上的证明差异**（决定性实验，44 条，待代理恢复）。
2. **请求体字节**：SLS gzip/protobuf、`/sa` body、client-log zip（`STOP_DECISION.md`）。
3. **cipher/ssl_version/QUIC migration**：R211-C2 C 失败（request 指针 UAF），已停止；协议面 h2/h1 已有。
4. **`client/init` 在 spawn 出生链未观测**（开放问题）。
5. **`/o` 位图键语义**（黑盒）。
6. **完整新设备**（Keychain/IDFV/Secure Enclave 未重置；R212 只清容器 = "半新身份"）。

## 3. 代理恢复后的执行序列（已就绪）

1. `check_proxy_once.py` 单查 → 2. R213 retry（3 条，token `LEAD-APPROVED-R213-FACTORY-SMOKE`）→ 3. R209-2（44 条，token `LEAD-APPROVED-R209B-22PLUS`）→ 4. D+1 03:30–05:30 窗口 / 05:35 final / 13:05 recheck。

## 4. 结论

**除"22+ 留存复验"与"请求体盲区"外，目标其余要件均已有原始证据支撑**。决定目标是否"达成"的唯一开放问题：**真机证明是否在阈值以上成为留存变量**——R209-2 完成后即可回答。
