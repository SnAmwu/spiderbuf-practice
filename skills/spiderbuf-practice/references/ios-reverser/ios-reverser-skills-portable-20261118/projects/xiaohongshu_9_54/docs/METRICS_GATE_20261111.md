# metrics_report → like 计数闸门：首个 M=1 样本（2026-11-11）

状态：进行中（M=1 已复现 1 次，复现/对照被会话风控阻塞）。
任务来源：Lead m01004 / m01227 / m01295 / m01399。

## 结论（当前证据）

- **公开计数可被协议 like 触发**（11-11 05:00 之后的首个成功样本）：
  - 账号 idx 645（seed 900645，phone 9703632436，did BF2AEAB7-80AD-4584-9D4A-47A37F5FC312）
  - 序列：fresh login(code=0, uid 69f09013000000000103c400) → own-feed 选帖 → **preload → sleep 1s → metrics_report(HTTP200 code=0 data.success=true, dt 3.82s) → sleep 8s → like(HTTP200 code=0 data.likes=2 inlikes=true)**
  - 目标帖 6af3ca99000000002b01f766（age 1096s、feed likes=1、author 66738c290000000003031b84）
  - 判官（匿名 `page_judge.page_count`，无会话）：page_before=1 → **page_60=2**；+7min=2；+18min=2（持久）
- 帖龄 18.3min、已有 1 赞（非「0 赞极新」窗口）仍 +1 → **metrics(V→L) 更像计数闸门，且与「极新」解耦**。
- 对照缺口：M=0（无 metrics 的 like）尚未取得有效样本（见下）。

## metrics_report 请求规格（645 实测成功的逐字参数）

- 端点：`POST https://edith.xiaohongshu.com/api/sns/v1/note/metrics_report`
- 签名：`ap.prep(st, "POST", "/api/sns/v1/note/metrics_report", "", body, "edith.xiaohongshu.com", "normal", "tpl_like.json")`
- **签完后只改两项**（不改 xy-scene/shield）：`Content-Type: application/json; charset=utf-8`；`pop("Content-Length")`
- body（JSON，一次请求一个 uuid4）：
  ```json
  {"source":"explore_feed","viewer":{"followed_author":0,"user_id":"<uid>"},
   "note_id":"<note>","trace":{"source":"explore_feed","request_id":"<uuid4>"},
   "note_type":1,"report_type":1,"video":{"duration":0,"play_time":0},
   "share":{"share_count":0},"note":{"dislike":0,"stay_seconds":8,"report":0},
   "interaction":{"comment":0,"like":0,"collect":0},
   "author":{"user_id":"<author>","followed_viewer":0,"disliked":0}}
  ```
- 无 `trace.homefeed_track_id`；`source=explore_feed`（非 note_detail）。
- 失败模式（修正前）：Content-Type 被 prep 设为 form → 服务端 400 `required param check: note_id ... got none`。

## 运行记录（own-feed，脚本 scripts/lead/p1b_ownfeed.py）

| idx | 结果 | 关键数字 |
|---|---|---|
| 642 | metrics_fail(400) | note 6af3c76a，Content-Type form 根因 |
| 643 | metrics_fail(400) | note 6af3c82e |
| 645 | **M=1 HIT** | 见上；artifacts/synth/p1b_parallel_20261111_101033.jsonl；actions_like_normal_900645.json |
| 646 | no_page_cand | fresh login OK；feed 30/n_normal 6/n_zero_like 2，2 候选 page 均不可读（140s 无 interactInfo；82543s None）→ 未发 like |
| 647 | no_sms | sms8 180s 无码 |
| 648 | no_cand | fresh login OK，feed 无 0–2 赞候选 |
| 646 reuse | no_cand | 复用态：user/me -1 "viewerUserId is empty"；feed -100 登录已过期 → 态废 |
| 648 reuse | no_cand | 复用态：user/me 200 code=0，但 feed http461 emptdata → WAF |
| 648 M=0 控制 | like 未发出 | preload http461 code0；like http461 code 300011「账号异常」；page 保持 2 |

## 复现器与判官

- 判官：`scripts/lead/page_judge.py::page_count(note, xsec)`（匿名 discovery/item 页面，`interactInfo` 存在才可判；`"likedCount":""` = 0）。
- 运行器：`python -u -m scripts.lead.p1b_ownfeed --start/--idx ... --judge 60,180,600 --reuse/--skip-metrics`
  - 父进程每 idx 一个短命子进程，记录 `t_login/t_preload/t_metrics/t_like`、metrics_http/body、page_60/180/600。
- 关键纪律：不用点赞者自己的 imagefeed 读数（乐观 +1）；like 响应 data.likes 为点前聚合缓存，仅参考。

## 下一步

1. 新号（idx≥652）跑 M=1 复现（同规格：metrics 200→sleep8→like，page 0/1 可读候选）。
2. 同号/同类帖做 M=0 对照（--skip-metrics，preload→like），预期 page 不变；若也 +1 则推翻 metrics 闸门假设。
3. 每次记录：note、page_before、metrics_http/code、like data.likes/inlikes、page_60/180/600、did/login_secs、t_* 间隔。
