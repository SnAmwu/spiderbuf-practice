# 随机目标 10 账号对照实验（2026-11-10 18:10–18:17）

## 目标（随机抽取，来自真机账号 homefeed 第 24 条流）

- 博主：**胡润百富**（小红书号 `6497187503`，user_id `64dc413e0000000001006e18`）
- 笔记：**《胡润解读2026百富榜，上榜人数创历史新高》**
  - note_id `6ae040df000000000901c3eb`
  - 类型：**视频**（type=video，非图文）
  - 分享链接（含 xsec_token）：
    https://www.xiaohongshu.com/discovery/item/6ae040df000000000901c3eb?xsec_token=FBGaf_vUTB4d44RxodQs_MdVOLcam9IgZb5xujN2iv1E0=&xsec_source=app_share&type=normal

## 数量记录（公开面）

| 时间 | 笔记点赞 | 博主粉丝 | 秋同学粉丝（对照） |
|---|---|---|---|
| 18:10 基线（homefeed/user_info） | **1,143** | **31,678** | 1,992 |
| 18:15–18:17 复查（页面 interactInfo） | **1,145** | **31,680** | **1,994** |

- 页面数据来源：`https://www.xiaohongshu.com/discovery/item/<id>?xsec_token=...` 的 `interactInfo.likedCount`（注意含千分位逗号，如 `1,145`）。
- 动作期间 like 接口返回的 `likes` 字段：1143×6 → 1144/1144/1145/1144（10 个账号）。

## 执行（10 个账号，全部 like+follow 成功）

| seed | like 返回 likes | 出口 IP |
|---|---|---|
| 107503 | 1143 | siyetian 49.75.x |
| 110846 | 1143 | siyetian 119.109.x |
| 114714 | 1143 | siyetian 49.70.x |
| 116142 | 1143 | siyetian 119.113.x |
| 122682 | 1143 | siyetian 175.155.x |
| 156500 | 1143 | siyetian 27.157.x |
| 180519 | 1144 | 本机 Clash 127.0.0.1:7892（代理池临时枯竭） |
| 188301 | 1144 | 本机 Clash |
| 192424 | 1145 | 本机 Clash |
| 201490 | 1144 | 本机 Clash |

- 每个账号 like=HTTP 200 `code=0,inlikes=true`；follow=`result=0,fstatus=follows`（无 -100/-103 失败）。
- 证据：`artifacts/synth/random10_actions.jsonl`、`artifacts/synth/random10c_actions.jsonl`、`artifacts/synth/random_target_20261110_181028.json`。

## 判读

1. 10 个账号动作全部被服务端接受（code=0），但公开面只 +2 赞、+2 粉丝 ⇒ **仍是大比例折叠/影子记录**，不是“完全不计”。
2. 昨天 50 个关注在秋同学号上最终公开 +52（1942→1994），说明关注计数可以延迟滚动累计；本目标只 +2 需要继续观察是否延迟补上。
3. 武汉贴 `6abd04a1…` 经页面 `initialState` 核实是**图文**（imageList，无 videoInfo，share type=normal），不是视频；本条随机目标才是视频。
