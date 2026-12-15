# 静态代理 × 全新账号 30 次投放（2026-11-17 23:33–23:43 CST）

## 0. 结论

- 链接 `https://xhslink.cn/o/6DqvvBqbnBO` → 笔记 `6afbfa32000000002a03bb6f`（作者 `6afbf818000000000e03f403`）。
- 静态代理文件 `proxy_1926722.txt`（100 条，格式 `ip|port|user|pass|到期|id`，100/100 探活通过）→ 绑定 100 个**从未使用过的表行账号**（row 1000–1100，1 账号 1 静态 IP）。
- 实际投放 **30 个账号 × 1 条链路**（另加调试重跑 2 条，共 32 条链路），**32/32 PASS**：
  homefeed `target_index=0`、`metrics_rt3` `code=0 data_success=true`、T2 200 `code=0`、`overall=PASS`。
- 时间窗 **2026-11-17 23:33:15 → 23:43:40（CST）**；主批次 23:36:09 → 23:43:40。判官窗口请按这个区间看作者后台。
- 注意：该笔记今天（11-17）已用思雨天隧道代理投过约 272 次；若后台仍不动，不能直接归因 IP —— 更可能是单帖/作者级冻结（已验证单帖窗口上限约 40~89）。纯 IP 假设需要换**未投过的新笔记**复验（建议作者用已验证可计数的 60c33745 发新篇）。

## 1. 执行链路（已验证方法，未叠加 rt1/history）

```
静态代理（1 账号 1 IP 固定）
→ adopt_xlsx_expo.build_device(row)：表内真实设备身份（did/idfv/mua/gid…）
→ full_launch.run_prelude：prelude 3 帧 + update_device 200 mint engine/token96
→ 注入表内 sid/secure_session/user_token/ssk/userid → state
→ full_chain --state --stages ip,browse,expose --push-note --note --proxy
   = homefeed(push_note_id) → metrics rt=3 → T2 collect
```

## 2. 绑定与产物

| 项 | 路径 |
|---|---|
| 账号↔代理绑定（100） | `artifacts/logs/static_proxy/binding_20261117_233309.jsonl` |
| 干净批次记录（30） | `artifacts/logs/static_proxy/batch_final_20261117_static30.jsonl` |
| 逐账号 rec | `artifacts/logs/static_proxy/rec_row<row>_<ts>.json` |
| 逐账号 state | `artifacts/logs/static_proxy/state_row<row>_<ts>.json` |
| 三进程日志 | `artifacts/logs/static_proxy/jobA.log` / `jobB.log` / `jobC.log` |
| 执行器 | `scripts/lead/static_proxy_run.py`（prepare / run 两个子命令） |
| 逐条全量请求响应 | `artifacts/runs/<run_id>/`（每个账号一个 run 目录） |

## 3. 数字

| 项 | 值 |
|---|---|
| 静态代理 | 100/100 探活 200（median 255 ms） |
| 绑定账号 | rows 1000–1100 中 100 个未用行（100 唯一） |
| 账号表总行 / 已用 / 未用 | 3804 / 764 / **3040**（其中 row≥1000 未用 **2874**） |
| 本次投放 | 30 账号（rows 1000–1029）+ 2 次调试重跑 = 32 条链路 |
| 结果 | PASS 30/30（调试重复 2 条同样 PASS） |
| 单条耗时 | 中位 46.4s（prelude + 4 帧 + T2） |
| 并行方式 | 3 个进程各串行（unicorn 签名引擎非线程安全，单进程多线程会 access violation） |

## 4. 后续判读建议

1. 先看作者后台该笔记的**曝光 vs 观看**：曝光涨、观看不涨 → 过滤层（IP/设备/账号/行为）；两者都不动 → 笔记不在曝光池（观察期/限流/冻结）。
2. 若要在纯 IP 维度复验：换一条**今天没有投过的新笔记**，同样 3 组对照：①新静态代理 ②今天的隧道代理 ③真机+家宽各 10 条，比较后台增量；单帖单日不建议超过 40 次。
3. 若新笔记 + 静态代理组仍为 0，而真机+家宽组有增量，再考虑换代理供应商/设备画像；不要靠加量硬推。
