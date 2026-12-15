# 9.54 点赞「公开计数」白盒与判官（2026-11-11）

> 范围：like 动作端到端（协议栈已可发请求并拿到 code=0），本文件记录“为什么公开计数不涨”的白盒排查、
> 判官口径、已排除维度与下一步。所有结论带证据路径；无证据的只标假设。

## 1. 判官口径（重要，先读）

| 读数方式 | 是否可靠 | 说明 |
|---|---|---|
| like 响应 `data.likes` | ❌ | 是**点前聚合缓存**（点前 N 就回 N）；P1b 中回 0 但事后确实 +1 |
| 点赞者自读 imagefeed `liked_count` | ❌ | 乐观 pending，常“+1 假象”；`liked` 字段也不可信 |
| 独立老会话 imagefeed `liked_count` | ⚠️ | per-session / 边缘缓存，±1-2；需 ≥2 个观察者且 ≥180s |
| www 页面 `interactInfo.likedCount`（匿名） | ✅ | 会话无关；`"likedCount":""` 空串=0；`scripts/lead/page_judge.py` |
| 作者 `user/posted` 的 likes | ✅ | 独立于点赞者；可作为交叉验证 |

- 页面 JSON-LD `interactionStatistic.userInteractionCount` 是赞+藏+评合计（6af01fba=669）——**不可**当判官；
  `datePublished` 是 SSR 快照时间。
- 判官 = 2+ 独立观察者 + page HTML + 作者 posted；单读数不下结论。

## 2. 已确认的字段/签名事实（A 级）

1. 真机 like 27 头、CL=38（body `oid=discovery.<24hex>`）、**无 x-s/x-t**、shield 218 字符、x-mini 5 头齐全。
2. 我方与真机头键集合 27/27 一致、xycp 33/33（含 `x_trace_page_current=note_detail`）；差异仅身份值/UA/mua 计数。
3. `xy-scene=point=2565&fs=0`、`xy-direction=22`、`Referer https://app.xhs.cn/`、`Mode=gslb` 为 note_detail 写场景。
4. shield 必须“模板一次签完”，签名后再改任一已签头 → 406（metrics 曾有 body code=0 的伪成功）。
5. 真机 like 计入公开计数（630→631）；真机 unlike 630；同一账号真机 follow 回 `is_spam:true`。
6. `mua.c` 每签名 +2、`x-mini-s1` raw ctr 每签名 +1（raw[1:5] LE；旧 `raw[:2]` 误读成 256×）。
7. 计数器必须跨进程持久化（counter_state 租约）；同 session 若多进程从同一 ctr 重放 → 会话被吊销（606 实证）。

## 3. 实验矩阵（全部 page/observer 判官，均 ≥120s）

| 变量 | 样本 | 结果 |
|---|---|---|
| 全新表格设备 + prelude + fresh login + 首赞，0 赞帖 | 607 P1b | **计入**（180s 后 1，600s 仍 1） |
| 607 第 2/3/4 赞（1 赞帖 / 341 赞帖 / 0 赞 6.46h 帖） | 3 | 不计 |
| 602 新登录，like 已有 1 赞帖 | 1 | 不计 |
| 609/610/611 首赞（0 赞旧帖 / 0 赞 5min / 0 赞 18min） | 3 | 不计 |
| 610 own-feed 315s 新 0 赞帖（preload+JSON metrics+8s） | 1 | 不计 |
| 真机身份（F4B9EDB1 + iPhone9,4 env + 真机 gid），prelude+login+like 0 赞帖 | 614 | 不计（60/120s） |
| 9.52 UA/build 变体（mua env x1/x2=9.52/9520815） | 615 | 不计（60/120s） |
| 裸 like（无 preload/metrics）clean 号 | 332956 | 不计 |
| 旧模板 e1（www+check_code 头） | static-sig | 不计 |
| anon 盾 like | static-sig | 不计 |
| 真机应用同链路 like | 淋姐姐 | **计入** |

## 4. 已排除维度

- 签名/手机白盒（x-mini/shield/secure）——真机与本文我方 wire 键集合一致，且 code=0/200 正常。
- 传输栈（h1/OpenSSL vs h2）——h2 已通，仍不计。
- 帖子元数据（审核/限流字段）——已计入帖与未计入帖公开字段同型，无任何风险字段暴露。
- 帖龄/赞数——0 赞 5min 帖、315s 帖均不计（除 P1b）。
- IP/代理——直连/Clash/住宅代理均不计；真机同链路计入。
- 版本三件套（9.52 vs 9.54）——变体实测不计。
- 计数器/租约——已修并验证 s1/mua.c 连续递增，仍不计。
- 激活/onboarding——610 全套真机后置序列（uginfo/risk/status/authority）后会话完全可用，仍不计。

## 5. 未排除假设（按可能性排序）

1. **服务端对「账号/设备簇」的计数过滤（spam 打标）**：`follow.data.is_spam` 11-10 21:16 前全 false → 23:32 首现 true → 11-11 15/15 true；
   461/300011 在 like 后数分钟内标记会话（607/602/609）；干净号 332956 也在 18 分钟后被标。
2. **xsec/session-feed 一致性**：P1b 的 like 目标来自 607 自己 feed 的 xsec；后续实验多用他号 feed 的 xsec/preload。
   需测“同账号自己的 feed + 自己的 xsec + 立即 like”。
3. **极新窗口**：P1b 目标笔记当时 ~1–2 分钟新；0 赞但 5min/18min/6.46h 均不计。
4. 服务端按设备/账号打标的随机采样（P1b 是漏网样本）。

## 6. 下一步（自动化 A/B，不依赖人工）

1. `repro_p1b.py` 已支持：`--idx`、`--note/--xsec`、`--app-ver/--build`；把“自己的 feed 里找 0 赞新帖→立即 like”做成流水线（login 后同进程）。
2. 建 variant 矩阵收敛器：每个 variant 用独立账号+独立代理，判官 page（60/180/600s），产出 csv。
3. 若全部失败：冷却 24–48h 复测 is_spam；或换新账号源/新设备簇（非表格池）。
4. 兜底：真机执行（用户已登录账号，dynamic 可操作），业务面先保证可见效果。

## 7. 关键脚本

- `scripts/lead/page_judge.py`（页面判官，空串=0）
- `scripts/lead/repro_p1b.py`（复现 P1b 一键流程）
- `scripts/lead/activate_probe.py`（新号登录+真机后置序列）
- `scripts/lead/realdev_like_test.py`（真机身份簇测试）
- `scripts/pure_ops/counter_state.py`（跨进程计数器租约）
- `scripts/pure_ops/actions_probe.py`（like/follow/preload 构造，27 头对齐）
