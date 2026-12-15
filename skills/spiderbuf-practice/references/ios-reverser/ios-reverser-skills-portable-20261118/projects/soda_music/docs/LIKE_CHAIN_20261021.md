# 汽水音乐点赞（喜欢/收藏）全链记录 —— 2026-10-21

> 目标：hook 汽水音乐传输层/网络层，完整记录用户操作期间的点赞全链请求与响应（不截断）。
> 结论先行：**点赞 = `POST https://api5-lq.qishui.com/luna/me/collection/media`（`collect_action=1`，收藏到「我喜欢的音乐」）**；
> 每次点赞前后固定出现 `POST /luna/card`（`user_action.action_type="digg"`）与 `POST /luna/media_v2`（`scene="collect_action_refetch"`）两段伴随请求。
> 本次共捕获 **3 次点赞**，全部 `added_to_liked_playlist=true`，随后 media_v2 回读 `state.is_collected=true`。

## 1. 环境与证据

| 项 | 值 |
| --- | --- |
| 设备 | iPhone X（iPhone10,3）iOS 16.7.15，palera1n rootless，UDID `CHANGE_ME_REQUIRED` |
| App | 汽水音乐 `com.soda.music` v21.1.0 (100211010)，`SchubertAppStore`（内部代号 luna/Schubert） |
| 抓取 | 魔改 Frida 27045 冷启动注入（hook 先于 App 正文装入）：`SSL_write/SSL_read` 明文 + `connect/connectx/getaddrinfo/sendto/recvfrom/nw_*` 网络层；宿主全量落盘，离线 HPACK/H2 还原 |
| 原始 capture | `projects/soda_music/capture/soda_20261021_203216/`（69 TLS 会话，W 1,557,836 B / R 54,154,963 B，streams 91.1 MB） |
| 解析结果 | `projects/soda_music/artifacts/parse_20261021_203713/`（265 flows：h2 221 / h1 44） |
| 点赞证据包 | `projects/soda_music/artifacts/like_chain_20261021_203718/`（LIKE_CHAIN.md 全文 dump / LIKE_CHAIN.json / LIKE_TABLE.json） |
| 抓取时间窗 | 2026-10-21 20:32:16 – 20:36:48（用户操作段 20:34:47 – 20:35:08） |

## 2. 全链结构（每次点赞 3 个关键请求）

```
① POST /luna/card                      user_action.action_type = "digg"   （点赞前卡片上下文）
        │  media_id = 即将点赞的 track
        ▼
② POST /luna/me/collection/media       collect_action = 1, scene="track_reco"
        │  media=[{type:"track", id:"...", attr:{duration:ms}}]
        ▼  200: added_to_liked_playlist=true, collected_media, playlist(我喜欢的音乐)
③ POST /luna/media_v2                  scene="collect_action_refetch"
        │  media=[{id,type:"track"}]
        ▼  200: media[0].entity.track_wrapper.track.state.is_collected = true
```

实测校验：全 capture 中 `user_action.action_type="digg"` 的 `/luna/card` 恰好 3 条，与 3 次点赞一一对应且 media_id 一致；其余 card 请求该字段为 None。

## 3. 三次点赞明细

| # | 时间(+08) | media_id | duration(ms) | like flow / h2 sid | refetch flow / sid | like 响应 logid | 点赞后 is_collected | 「我喜欢的音乐」count_tracks |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 20:34:54 | 7519064147595905034 | 198373 | f0078 / 155 | f0079 / 157 | 20261021203454EA9BB3C7E852898F265B | true | 1 |
| 2 | 20:35:03 | 7168835937533691942 | 342133 | f0087 / 173 | f0088 / 175 | 20261021203504C52D4796D802F28D3E77 | true | 2 |
| 3 | 20:35:08 | 6703809299988088833 | 230581 | f0096 / 191 | f0097 / 193 | 20261021203508C7FCFB23945E3B91AA7A | true | 3 |

播放列表：`playlist.id = 7610278551736336426`，`title = 我喜欢的音乐`；`added_to_liked_playlist = true`（3/3）。

## 4. 点赞请求（完整请求信息）

### 4.1 URL

```
POST https://api5-lq.qishui.com/luna/me/collection/media
?diversion_channel_name=luna_ug_xglt_ng_one_uju_ios&font_size=1.00&charge=1
&diversion_category_level_one=%E5%88%9B%E6%96%B0%E8%90%A5%E9%94%80&network_speed=389
&is_ios_carplay=0&save_power=0&volume=0.30&quality_ab=1
&diversion_category_level_two=%E6%98%9F%E5%9B%BE%E6%98%9F%E5%B9%BF%E8%81%94%E6%8A%95-%E5%B7%A8%E9%87%8F%E5%BC%95%E6%93%8E%E7%89%88
&luna_register_time=1771906917&battery=0.87&is_car_play=0
&klink_egdi=AALMfO92Io3hA_W4yIh0uno0BVLZJ_lS3M4gi2VbMJZ73h-yEPeyqPom
&build_number=100211010&openid=&channel_unit_id=&brightness=0.60&
```

（完整 query 见 LIKE_CHAIN.md 的 `:path` 记录；同一组公共参数也放在请求头 `x-common-params-v2` 中。）

### 4.2 请求体（三次原文，逐字节）

```json
// #1
{"collect_action":1,"scene":"track_reco","ab_param":"{}","media":[{"attr":{"duration":198373},"type":"track","id":"7519064147595905034"}]}
// #2
{"ab_param":"{}","media":[{"attr":{"duration":342133},"type":"track","id":"7168835937533691942"}],"collect_action":1,"scene":"track_reco"}
// #3
{"media":[{"attr":{"duration":230581},"id":"6703809299988088833","type":"track"}],"collect_action":1,"scene":"track_reco","ab_param":"{}"}
```

字段语义（实测）：`collect_action=1` 点赞/收藏（`0` 预期为取消，本会话未操作）；`scene="track_reco"` 入口场景；`ab_param` 为空实验参数；`media[0].type="track"`、`id` 为曲目 id、`attr.duration` 为时长 ms。

### 4.3 关键请求头（完整清单见 LIKE_CHAIN.md，此处为类别与已核实点）

- 传输/鉴权：`x-luna-is-login: 1`、`x-luna-api-version: 2023-01-04`、`x-tt-token`、`x-tt-token-supplement`、`x-ss-cookie`（sessionid/sid_guard/sid_tt/uid_tt/install_id 等）、`session-tlb-tag`、`token-tlb-tag`、`passport-*` cookie。
- **内容校验**：`x-ss-stub = 大写 MD5(request body)` —— 三次全部逐字节验证一致（B9E0419E… / D7536CA5… / 60FF0A70…）。
- **签名/风控头族**（全部存在）：`x-argus`、`x-gorgon`、`x-helios`、`x-medusa`、`x-ladon`、`x-khronos`（unix 秒）、`tt-request-time`（ms）。
- **BD Ticket Guard v3**：`bd-ticket-guard-client-cert`、`bd-ticket-guard-ree-public-key`、`bd-ticket-guard-client-data`（base64 JSON：`ts_sign` / `req_content:"ticket,path,timestamp"` / `req_sign` / `req_sign_ree` / `timestamp` / `ree_opt_ab_group` / `ts_sign_ree`）、`bd-ticket-guard-static-sign`、`bd-ticket-guard-static-ts-sign`、`bd-ticket-guard-sec-ts`、`bd-ticket-guard-key-sign`、`bd-ticket-guard-iteration-version: 3`、`bd-ticket-guard-version: 3` → **path 与 timestamp 参与签名**。
- 追踪：`x-tt-trace-id`（请求/响应同值）、响应 `x-tt-logid` 与 body `status_info.log_id` 一致；`x-ss-dp: 8478`（aid）。

### 4.4 响应（HTTP/2 200，关键字段）

```json
{"status_info":{"log_id":"20261021203454EA9BB3C7E852898F265B","now":1792586095},
 "collected_media":[{"id":"7519064147595905034","type":"track"}],
 "playlist":{"id":"7610278551736336426","title":"我喜欢的音乐","count_tracks":1,"stats":{"count_visible":1}},
 "playlists":[...],
 "added_to_liked_playlist":true}
```

响应头关键点：`server: volc-dcdn`、`x-tt-agw-login: 1`、`luna-region: CN`、`content-encoding: gzip`、`x-request-ip: 113.247.42.235`（家宽出口，本轮抓包时设备系统代理仍在 PC 出口链上）、`x-dsa-trace-id`。

## 5. 点赞后的刷新（media_v2）

请求：

```json
{"scene":"collect_action_refetch","scene_name":"","media":[{"id":"7519064147595905034","type":"track"}],"queue_type":""}
```

响应（取关键状态）：`media[0].entity.track_wrapper.track.state.is_collected = true`；
`stats.count_collected`：366789 / 159200 / 230241（全局计数，非严格 +1：启动 feed 同曲目为 366783 → 变化 +6，说明该计数是聚合值，**状态判据应取 `state.is_collected`**）。

## 6. 边界与未覆盖

- 本次用户只做了「点赞」，未做「取消点赞」：`collect_action=0` 未捕获，语义为推断（需一次取消操作即可实锤）。
- 签名算法本体（argus/gorgon/medusa/helios/ladon/ticket-guard 的生成逻辑）未逆；本轮只做传输层抓包记录。对应的静态分析与 VM 破虚拟化已派发子代理（task-2/task-3）。
- 媒体 QUIC 流量只在网络层捕获密文；点赞 API 走 TCP/TLS，已完整明文捕获。
- 点赞后的行为日志走 `log5-lq.qishui.com/service/2/app_log/` 批量上报（私有格式，未解码），不在业务判官链上。

## 7. 复现

```powershell
# 重新解析抓包
.\.venv\Scripts\python.exe projects\soda_music\scripts\parse_flows.py projects\soda_music\capture\soda_20261021_203216
# 重建点赞全链证据包
.\.venv\Scripts\python.exe projects\soda_music\scripts\like_chain.py
.\.venv\Scripts\python.exe projects\soda_music\scripts\like_table.py
```

脚本：`like_chain.py`（链提取）、`like_detail.py`（stub/MD5、card 上下文、refetch 字段）、`like_table.py`（明细表）、`find_like.py`、`action_scan.py`、`timeline.py`、`show_flow.py`、`deep_scan.py`（均在 `projects/soda_music/scripts/`）。
