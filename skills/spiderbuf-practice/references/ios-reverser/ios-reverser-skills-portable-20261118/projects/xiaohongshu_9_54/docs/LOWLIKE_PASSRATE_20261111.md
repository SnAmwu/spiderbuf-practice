# LOWLIKE 低赞帖协议点赞 pass-rate（Phase 1，2026-11-11 05:0x）

> 任务来源：Lead m00307（Phase1 30 号 × 30 篇 fresh 低赞帖；Phase2 同帖簇去重）。
> 执行：aged-like-test（协议侧）。全部请求 httpx(verify=False, trust_env=False, timeout=20)，签名复用 `scripts/pure_ops/actions_probe.prep`（Lead 已修的 27 头版本），未改设备。
> 产物：本文件 + `artifacts/synth/lowlike_probe_20261111_041143.jsonl`（run0）、`..._041844.jsonl`（run1）、`..._042848.jsonl`（run2）、`artifacts/synth/e0_spam_probe.json`、`e0b_spam_scan.json`。脚本：`scripts/lead/lowlike_passrate.py`、`scripts/lead/lowlike_probe.py`。

## 1. 结论（先说结果）

1. **今天 11-11 的协议 like 全部未进入公开计数：19 次尝试 / 16 次 code=0 成功 → 公开 liked_count 0 次可归因增长。**
   - run1：8/8 `metrics code=0` + `like code=0`，`resp data.likes == baseline`（0 增量），+60s/+180s 独立读 0 增量。
   - run2：13 行中 8 次 like `code=0`（另 1 次 300011、4 次 metrics -103/-100 被 skip），`resp data.likes` 全 0 增量，+60/+180 读 0；+600 读出全 None（观察者会话被读侧限流，见 §5）。
   - 逻辑测试 3 次 like（直连，metrics code=0）：2 次落在公开计数无变化，1 次落在热门帖（自然流量混叠，不可归因）。
2. **根因定位到账号级 spam 标记**：`POST /api/sns/v1/user/follow` 响应里的 `data.is_spam`：
   - E0（8 会话）：`218640/750753/558588/837214` → HTTP200 code=0、`data={"fstatus":"follows","is_spam":true}`；`800101` → -103「违规情形」；`453184/884499/122682` → -9113「关注操作过于频繁」。
   - E0b（6 个未使用过的 11-10 会话，synth/table 设备混合）：`219051/294917/295537` → code=0 `is_spam=true`；`252578/260948/280499` → -9113。
   - **共 10 次可读出 is_spam 的请求 10/10 = true，未发现任何 is_spam=false 的存活会话。**
   - 与 `docs/LIKE_COUNT_TRANSPORT_DIFF_20261111.md` 时间线一致：11-10 计数期 is_spam 全 false（47/47、83/87），11-10 23:32:10 首现 true，11-11 00:34 后 15/15 true。**今天所有写操作都在 spam 标记之后，因此被影子过滤。**
3. **计数门槛维度判定（按证据强度）**：
   - **账号级 spam 标记（最强，唯一与时间线吻合）**：is_spam=true ⇒ like 响应 code=0、inlikes=true，但公开计数不动。
   - 笔记热度/作者 fans：**不是门槛**。16 篇成功 like 的帖子覆盖 0–50 赞（多数 baseline=0）、作者 1–42 fans、帖龄 0.02–4.4h，全部 0 增量。
   - 会话年龄/注册批次：**不是门槛**。11-10 老号（122682、218640、453184 等）与 11-11 新号在 11-11 均 0 计数；11-10 当日（spam 翻转前）老号能计数（batch_lf 直连 48 like 递增 19316→19351）。
   - 代理 IP：**不是唯一门槛**。11-10 batch_lf 为直连且计数；11-10 代理批次在 is_spam=false 时也能计数；11-11 直连（122682/453184 逻辑测试）同样 0 计数。
   - 设备来源（表格 1000 行 vs synth）：两组今天均 0 计数。
   - 传输栈（httpx HTTP/1.1 vs 真机 cronet H2/QUIC）：尚未单独验证，列为下一变量。

## 2. 判官口径修正（本轮最重要的方法学发现）

**点赞者自己的 imagefeed 读数是乐观本地的假值，不能当判官。**

- `453184` 对 `6af36558000000001401eb46`（公开 1 赞）like 后：该账号自己读回 `liked_count=2, liked=true`；但独立会话 `884499/524040` 读 = **1**；作者 posted 独立端点（`/api/sns/v4/note/user/posted?...&user_id=6a1232be000000000d034c01`）返回该 note `likes=1`。→ 该 like 未被全局计数。
- `122682` 对同一 note 的 like（04:52，直连）同样：公开计数仍 1，作者 posted=1。
- `resp data.likes` 也只是 note 聚合缓存值（含自然流量），不可单独作为"本次计数"证据。
- 正确判官组合：**(a) 至少 2 个独立会话的 imagefeed 读；(b) 作者 posted 独立端点读；(c) 前后差 >0 且无自然流量歧义**。点赞者本人读数必须剔除。

## 3. Phase1 数据表（协议侧，条件与结果）

| # | run | seed | 设备来源 | login_mode | me frozen | 网络 | note_id | baseline | resp_likes | 帖龄(h) | 判官结果 |
|---|-----|------|---------|-----------|-----------|------|---------|----------|-----------|--------|---------|
| 1 | run1 | 453184 | table | fresh_sms | True | 代理 | 6af372590000 | 42 | 42 | 0.58 | 0（自然流量 42→45→50，不可归因） |
| 2 | run1 | 558588 | table | fresh_sms | False | 代理 | 6af36daa0000 | 5 | 5 | 0.91 | 0 |
| 3 | run1 | 330591 | synth | reuse | True | 代理 | 6af36c860000 | 2 | 2 | 0.99 | 0 |
| 4 | run1 | 837214 | table | fresh_sms | False | 代理 | 6af365d40000 | 1 | 1 | 1.47 | 0 |
| 5 | run1 | 511111 | table | fresh_sms | False | 代理 | 6af348f60000 | 4 | 4 | 3.52 | 0 |
| 6 | run1 | 661041 | table | fresh_sms | True | 代理 | 6af3489b0000 | 6 | 6 | 3.55 | 0 |
| 7 | run1 | 286370 | synth | reuse | True | 代理 | 6af343410000 | 1 | 1 | 3.93 | 0 |
| 8 | run1 | 687454 | synth | reuse | True | 代理 | 6af33c200000 | 17 | 17 | 4.43 | 0 |
| 9 | run2 | 218640 | synth | reuse | False | 代理 | 6af37a230000 | 0 | 0 | 0.02–0.6 | 0 |
| 10 | run2 | 961869 | — | — | True | 代理 | 6af378130000 | 0 | 0 | 同上 | 0 |
| 11 | run2 | 524040 | synth | reuse | True | 代理 | 6af377900000 | 0 | 0 | 同上 | 0 |
| 12 | run2 | 930455 | — | — | True | 代理 | 6af377000000 | 0 | 0 | 同上 | 0 |
| 13 | run2 | 900513 | table | fresh_sms | True | 代理 | 6af3741d0000 | 0 | 0 | 同上 | 0 |
| 14 | run2 | 750753 | table | fresh_sms | False | 代理 | 6af302d20000 | 0 | 0 | 同上 | 0 |
| 15 | run2 | 848114 | table | fresh_sms | True | 代理 | 6af2bab80000 | 0 | 0 | 同上 | 0 |
| 16 | run2 | 884499 | table | fresh_sms | True | 代理 | 6af227bb0000 | 0 | 0 | 同上 | 0 |
| 17 | 逻辑 | 122682 | synth | reuse | False | 直连 | 6af365580000 | 1 | 1 | 1.5 | 0（独立读+posted=1） |
| 18 | 逻辑 | 453184 | table | fresh_sms | True | 直连 | 6af365580000 | 1 | 1 | 1.5 | 0（自读 2，独立=1） |
| 19 | 逻辑 | 884499 | table | fresh_sms | True | 直连 | 6af28f490000 | 629 | 629 | 长期 | 不可归因（04:57 独立读 630） |

run2 另有 4 次 metrics 失败未发 like：`516585`(-103)、`800101`(-103)、`511499`(-100)、`671048`(-100)；`861109` metrics=0 但 like 返回 code=300011「账号异常，请稍后再试」。

## 4. 供给与工程损耗（为什么没跑满 30 号）

- **会话衰减**：03:32 池 36 valid → 04:26 只剩 29；`user/me` 复验后补 9 个（11-11 01:0x 注册批）到 38，但写时 4 个 metrics -103/-100、1 个 like 300011，最终成功 8。
- **读侧限流**：imagefeed 对大量会话返回 http=461 WAF（body `{"code":0,"success":true,"data":{}}`，与 -100 不同），+600 观察全灭；anon explore 也被限流。可用 reader 收敛到 884499/524040/837214/330591/245557/919621 等少数。
- **代理寿命**：siyetian 池 03:38 拉的 36 条约 3–5 分钟全死（04:15 run0 100% metrics EXC）；run 前现取 73 alive/36 用。代理不是计数门槛，但影响可执行性。
- **目标供给**：45 次 homefeed 拉取（10 items/次）仅得 ~36 篇 <50 赞 <48h 帖；每次新发现都是 0–0.6h 新帖、baseline 0。

## 5. is_spam 原始记录

`artifacts/synth/e0_spam_probe.json`（8 会话）与 `e0b_spam_scan.json`（6 会话）：
- code=0 且 is_spam=true：218640、750753、558588、837214、219051、294917、295537（7 个）
- -103 违规情形：800101
- -9113 关注过于频繁：453184、884499、122682、252578、260948、280499（6 个）
- **未出现 is_spam=false。**

## 6. 下一步建议（供 Lead 决策）

1. **暂停协议 like 批量**：所有存活会话 is_spam=true，继续按现在形态跑只会消耗账号/目标，pass 率结构性为 0。
2. **把 is_spam 作为每号准入闸**（1 次 follow 读出 is_spam；true 直接跳过该号），并在 like 后用「独立观察者 + 作者 posted」判官。
3. **冷却复测**：按 11-10 23:32 翻转时间推算，24–48h 后复测同一批号的 is_spam 与 1 次低赞帖 like；若 is_spam 回 false 且计数 +1，则实锤账号级 spam 标记是唯一门槛（单变量）。
4. **若要立即继续**：只剩两条干净路径——
   (a) 取 **is_spam=false 的新会话**（需新注册/新设备；当前 400 个 token_engine 中 0 个可用）；
   (b) 传输栈 A/B：httpx HTTP/1.1 → 支持 H2 的客户端/真机 cronet 形态（注意与账号标记不可单独区分，先确保 is_spam=false 再测）。
5. **Phase2（同帖簇去重）暂不可执行**：没有能计数的账号；等 is_spam 恢复后，用「同帖 × 3 个 clean 号」验证「每簇只 +1」，判官同上。
6. **真机侧**：Lead 的 device_inject A/B（like_compare_044838 / like_compare2_045202，04:48–04:52）正在跑；若真机能计数而协议号不能，则下一变量锁定「设备/传输栈指纹」而非账号批次本身。

## 7. 局限

- Phase1 未达 30 号（成功 like 16），account-level 相关性以 16 行为限；frozen/is_spam/设备来源未形成正交分组。
- 观察系统在 +600 崩溃（会话读限流），+180 之后数据仅作辅助。
- 6af36558 的「02:50 唯一 +1」不能排除自然流量（该帖 0.1h 新帖、公开页有真实流量），不作为计数证据。
