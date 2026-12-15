# BATCH_E2E — 并发批量实测

客户端：`scripts/batch_runner.py`（令牌桶限流 + 并发 worker + 每任务独立设备画像）
判官：响应含所请求 O&D 的真实航班（flight_number + departure_date_time）；HTTP 200 但空 trip 判负

## 实测记录（2026-10-28）

| # | 规模 | 并发 | 限流配置 | 结果 | 说明 |
|---|---|---|---|---|---|
| 1 | 20 | 8 | 14/60s | 14 ok / 6 fail | 6 个 fail 全是 `AIRPORT_CODE_NOT_FOUND`（SIN/KUL/KMG/CEB/REP 非 HKE 航点） |
| 2 | 20 | 8 | 14/60s | 12 ok / 8 fail | 5 个 403 限流（上一轮窗口未过）+ 3 个 400 机场码 |
| 3 | 34 | 8 | **13/60s** | **30 ok / 4 fail** | **限流 0 触发**；2 个 SGN 机场码错、2 个 TAK 为 200 空 trip（季节性停飞，判官正确判负） |

**结论**：令牌桶 13/60s 下 34 组并发批量零限流；判官对"200 但无航班"正确判负。

## 限流阈值实证（服务端配置 vs 实测）

| 项 | 服务端配置（system-metadata） | 实测 |
|---|---|---|
| RATE_LIMIT_MAX_REQUESTS | 15 | 20 并发 → 恰好 15 个 200 + 5 个 403 |
| RATE_LIMIT_WINDOW_SECONDS | 60 | 窗口内超限即 403，约 60s 后恢复 |
| 绑定维度 | — | **出口 IP**（换新 Session/新 cookie/新 deviceId 仍 403） |
| 403 语义 | — | `error_code=RATE_LIMIT_EXCEEDED`，`error_detail="...please complete hCaptcha verification"` |

## 有效航点（实测可达，16 个）

NRT HND KIX FUK ICN PUS TPE KHH BKK CNX SGN HAN MNL DAD BKI OKA TAK
（SIN/KUL/KMG/CEB/REP/CTS/KOJ 实测 `AIRPORT_CODE_NOT_FOUND`，非 HKE 航点或需精确子码）

## 并发稳定性

- 8 并发 + 13/60s：34 组 122 秒完成，零限流、零连接错误
- 每任务独立 Session（独立 cookie jar / deviceId / QM 会话），画像随机（8 机型 × 4 OS）
- 失败重试：403 走指数退避（3s→6s→12s，上限 20s），最多 2 次

## 产物

`capture/batch_*.json`（summary + 每任务画像/HTTP/判官轨迹）
