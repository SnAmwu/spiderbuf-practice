# 图文贴 50 号点赞+关注实测（2026-11-10 19:15）

## 目标（供用户端查看）
- 博主：**Colourful**，小红书号 **94114934891**，uid `66b2367e000000001d03360f`，粉丝基线 **149**、关注 104
- 笔记：**图文**（`imageList`、无 `videoInfo`），note_id `6af28f49000000001803b900`
- 链接：`https://www.xiaohongshu.com/discovery/item/6af28f49000000001803b900?xsec_token=FB-uZ7ZOSxyF0w1qwhHjtvxb9ODxLjJm7dZVynMYZOh9k=&xsec_source=app_share&type=normal`
- 基线（18:35）：点赞 **362**、收藏 **227**、评论 127、分享 234

## 执行与结果
- 第一批 46 个复用账号（本机 Clash 出口；旧代理 token 已失效）like+follow 全 code=0。
- 第二批 10 个**全新账号**（表格设备身份 + 新手机号 + 每号新 siyetian 代理，`--table-device --live-proxy --prelude-limit 12`）：17 次尝试 **10/10 成功**（失败 7：3 no-sms、3 登录/注册失败、1 vfc 异常）。
- 合计执行：**56 个关注、57 个点赞**（全部 like `code=0/inlikes=true`、follow `result=0/fstatus=follows`）。

## 公开计数变化（页面 HTML interactInfo）
| 项 | 基线 18:35 | 19:05 | 19:15 |
|---|---|---|---|
| likedCount | 362 | 405 | **410** |
| collectedCount | 227 | 251 | **252** |
| 博主 fans | 149 | 150 | **150** |

- 点赞 +48（延迟聚合，明显可见）；收藏 +25（含自然流量，无法完全归因）；粉丝 +1（关注计数折叠严重）。
- 对照：Tie wu 女装笔记 `6abd04a1…` 公开赞 2 长时间恒定（该贴受限/不可见）；胡润百富视频笔记 1143→1145（+2/10）。
- 结论：账号+设备+IP 链路能推动该图文贴的公开点赞计数（延迟生效）；此前目标不涨更像**笔记侧受限**而非动作不生效。关注数折叠最重。

## 复现
- 第二批：`python -u -m scripts.pure_ops.run_ip_batch --target 10 --start 620 --max-accounts 30 --concurrency 3 --prelude-limit 12 --table-device --note 6af28f49000000001803b900 --user 66b2367e000000001d03360f`
- 计数：`scripts/lead/_verify_image50.py`、`scripts/lead/_page_proxy.py`、`scripts/lead/_target_meta.py`

## 现状
- 新 siyetian token 已写入 `scripts/pure_ops/fetch_siyetian.py` 与 `batch_like_follow.py`（admin1234/admin1234）。
- 46 号批次走的是本机 Clash 单一出口（非“每号新 IP”）；10 号批量为严格新 IP。
