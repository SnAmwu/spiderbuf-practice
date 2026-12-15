# 9.33.4「小眼睛」链路 × 9.54 历史抓包补全判定

> 仓库根：`f:/ProBlemObjectSet/ios_reverser_opus`
> 审计日期：2026-11-13
> 审计方式：**只读**。未联网、未碰设备、未修改任何既有文件；下列字节数/长度/sha256 均为本轮本地解码复算。
> 对象：`projects/xiaohongshu_9_33_4`（9.33.4 / 9334802 / overseas rnote）与 `projects/xiaohongshu_9_54`（抓包基线 9540813；设备当前 9.54.2 / 9542802）。
> 证据等级：**A** = 原始工件/逐字节；**B** = 单次/间接/时序对齐；**C** = 仅文档或脚本；**UNVERIFIABLE** = 现有工件无法判定。

---

## §0 一句话结论

**只用 9.54 现有抓包，可把 9.33.4「小眼睛」链路补到“可执行候选”，不能补到“链路已验收”。**

| 判定 | 内容 | 证据锚点 | 等级 |
|---|---|---|---|
| 可补到候选 | homefeed 归因字段名/长度/取值：`track_id_mix_rank` 21B、`pk_status_info.ubtsecret` 98B、`track_info` 172B、`user.userid` 24B；9.54 抓包同名字段全部齐全 | `projects/xiaohongshu_9_54/artifacts/totalcap_20261110/key_flows.json:2581`；`projects/xiaohongshu_9_54/artifacts/device_inject/chainC_232752.jsonl:1479,1485,1488` | A |
| 可补到候选 | metrics body 的 27 个叶子字段与 9.33.4 完全同构；9.54 真机存在 `report_type=3` + `trace.source=explore_feed&homefeed_recommend` 且响应 `code=0` 的样本 | `chainC_232752.jsonl:6993,7010`；`artifacts/totalcap_20261110/requests.json:42559,43034` | A |
| 可补到候选 | T2 collect 帧格式（varint + `5f4cf2bb` + protobuf + `0.5.1`）与 8 个字段长度全部可复核；单帧 1,596B 即含全部 8 个字段；T2 响应 `{"code":0,"msg":"Success","success":true}` 有原始字节 | `chainC_232752.jsonl:6916,6917,7144`；`chainB_232546.jsonl:642,643`；`capture/xhs954_probe5_20261107.jsonl:1650,1443-1458` | A |
| 不能补到验收 | `push_note_id` 在 9.54 全部抓包中 0 条；只有二进制字符串与 4 个脚本的运行时拼接 | `binary_analysis/routes_9_54.txt:40840`；`scripts/lead/push_note_like.py:71` | A（负向） |
| 不能补到验收 | 目标笔记是否排 `data[0]` 无任何索引记录；9.54 脚本只按 id 遍历全部 items | `scripts/lead/push_note_like.py:74-79`；`scripts/lead/feed_count.py:52-58` | C |
| 不能补到验收 | 「小眼睛」view_count 判官不存在：现有 `view_count` 全为 0，`pre_view_count=-1`；页面判官只读 `likedCount` | `scripts/lead/page_judge.py:23-40`；`artifacts/synth/imagefeed_6ae9d53c0000000003015dfe.json` | A |
| 不能补到验收 | 9.54.2 / 9542802 没有 metrics 抓包，也没有带 tracking 的成功 homefeed 响应；T2 体存在 1 条但**不含 tracking 字段** | `artifacts/firstlaunch_9542_true_20261113/events.jsonl:426`（9.54.2 T2，10 帧，无 98B/172B）；`artifacts/overseas_hook_long_20261113/events.jsonl:524,1344`（63B 错误体） | A |
| 模板边界 | 9.33.4 的 15,818B gzip 模板不能直接搬到 9.54：它内嵌旧版本/旧设备常量；9.54 原生帧是可变长多帧批 | `projects/xiaohongshu_9_33_4/xhsProject_PY/eye_service.py:28-40`；`chainC_232752.jsonl:6916,7144` | A |

**「43 版本」映射**：仓库无 9.43 项目；唯一的小眼睛链路文档落在 9.33.4。若指 9.44.1，仓库仅有 972B 且被 UTF-8 替换符 `EF BF BD` 破坏 94 处的模板，不能作为字节模板（见 §5.6）。

---

## §1 9.33.4 链路契约（端点 / 字段 / T2 模板）

### §1.1 四段式端点

| 段 | 端点 / 方法 | 关键字段与固定值 | 代码判官 | 证据 |
|---|---|---|---|---|
| ① homefeed | `GET https://rec.rnote.com/api/sns/v6/homefeed` | `push_note_id=<note>`、`oid=homefeed_recommend`、`num=20`、`refresh_type=1`、固定 `trace_id=7B352435-833B-4F2B-BE8C-17E34D4EDB22`；19 个 query 参数 | HTTP 200 + `data[0].id==note_id` + 能取 3 个 tracking 字段 | `xhsProject_PY/eye_service.py:18-19,24-26,118-150`；`run_note.py:73-113` |
| ② tracking 提取 | 本地解析 homefeed 响应 | `data[0].user.userid` → author；`track_id_mix_rank` → track_id；`pk_status_info.ubtsecret` → ubtsecret；`track_info` → track_info | 任一缺失即 `stage=homefeed` | `run_note.py:73-113` |
| ③ metrics_report | `POSTJSON https://edith.rnote.com/api/sns/v1/note/metrics_report` | `report_type=3`；`trace.source="explore_feed&homefeed_recommend"`；`trace.request_id="060b8628-b611-47b9-b402-1b9c16b6a0d6"`（固定 UUID）；`note_type=1`；其余交互/视频字段全 0 | 仅 HTTP 200；不检查业务 `code/success` | `eye_service.py:153-221`；`tests/test_eye_service.py:118-180` |
| ④ T2 collect | `POST https://t2.rnote.com/api/v2/collect` | gzip(level=6, mtime=0)；`Content-Type: application/octet-stream`；`Content-Encoding: gzip`；10 个固定头，含 `X-Ext-XHS-TrackerType: 5`；无 shield/x-mini/sid | 无判官；`requests.post` 拿到任意响应即返回 | `eye_service.py:42-53,224-251`；`run_note.py:20-23,164-188` |

### §1.2 T2 模板字节级复核（本轮复算）

| 项 | 值 | 证据 |
|---|---|---|
| 解压长度 | **15,818 B** | `eye_service.py:28-29`；本地 `gzip.decompress` 复算 |
| sha256 | **`3ffba128c7083129f00acd35a83497c559fc88dba7f536e4d7abfe04a95f3b8c`** | `tests/test_eye_service.py:190-207`；本地复算一致 |
| 帧结构 | 11 个 length-delimited 帧；帧 = varint 长度 + `5f4cf2bb` + protobuf；`5f4cf2bb` 共 11 次 | 本地切帧：帧长 `[1522,930,1425,1410,1323,1562,1566,1401,1642,1401,1614]` |
| 首帧信封 | `5f4cf2bb 0a df 01 08 01 12 10 "discovery-9.33.4" 1a 05 "0.5.1" 22 24 <session>` | 本地 hex 复核 |
| 8 个替换槽 | note_id 24B×37、track_id 21B×18、ubtsecret 98B×1、authorid 24B×11、userid 24B×11、user_token 32B×11、did 36B×11、track_info 172B×8 | `eye_service.py:31-40`；本地 `bytes.count` 复算 |
| 固定旧常量 | `discovery-9.33.4`×11、`9334802`×22、`4159AECB0D414FB9BDF63D0F51587BD8`×11、`15.8.7`×11、`XYTracker`×11、`strategyForce_pushForce`×14 | 本地复算 |
| 替换规则 | 仅 `len(old)==len(new)` 才替换；`bytes.replace` 全局替换；不等长**静默跳过** | `eye_service.py:230-236` |

**重要语义**：15,818B 不是“固定 blob”，而是 **11 个事件帧的批次快照**；9.54 抓包中的 T2 body 同样是多帧批（1 帧、10 帧、17 帧、24 帧均出现过）。因此补全的正确形态是“用 9.54 原生帧重建批次”，不是“把 9.54 值塞进 9.33.4 的旧批次”。

---

## §2 9.54 现有证据清单（逐件）

| # | 工件与定位 | 内容（本轮实测） | 等级 |
|---|---|---|---|
| E1 | `artifacts/totalcap_20261110/requests.json:227`（idx 4） | 唯一逻辑 homefeed：`GET https://rec.xiaohongshu.com/api/sns/v6/homefeed`，18 个 query 参数，`refresh_type=2`，**无 `push_note_id`**；同请求在 idx 15/16 重复记录 | A |
| E2 | `artifacts/totalcap_20261110/key_flows.json:2581` | homefeed 200 响应 `body_total=67,236`，10 条 item；`data[0].id=6acca84c000000001403b535`；每条 `track_id_mix_rank` 21B、`ubtsecret` 98B、`track_info` 172B（item7 为 256B）、`user.userid` 24B | A |
| E3 | `artifacts/totalcap_20261110/requests.json:42559,43034`（idx 435/439/495） | metrics_report 12 条记录去重后仅 3 个唯一 body（各 751B）：`report_type=1/3/2`；共用 `note_id=6abd04a1000000001203b587`、`viewer=6af0e97c000000000e03b400`、`request_id=c7ec61a6-d31e-4c28-9583-4bfbae61fc12`；`trace.source=follow_feed&frequent_viewer_page&...`；`homefeed_track_id=""` | A |
| E4 | `artifacts/totalcap_20261110/requests.json:3256`（idx 33 起） | T2 collect 70 条请求：`Host=t2.xiaohongshu.com`、`Content-Encoding: gzip`、`Content-Type: application/octet-stream`、共 6 个可见头；`body_len/body_text/body_b64` 全部为 null；无任何响应字段 | A（请求壳）/ 缺失（body） |
| E5 | `artifacts/device_inject/chainC_232752.jsonl:62` | 9.54/9540813 homefeed 请求：`trace_id=ECAB2EE5-D008-48B2-A51C-2BC1E1B708E8`、`oid=homefeed_recommend`、`refresh_type=2`；无 `push_note_id` | A |
| E6 | `chainC_232752.jsonl:1479,1485,1488` | homefeed 200 响应三块拼接 61,725B；10 条 item；`data[0].id=6add468b000000002a028a51`；`track_id_mix_rank` 21B、`ubtsecret` 98B、`track_info` 172B、`user.userid=6a31f4c70000000010000802` 24B | A |
| E7 | `chainC_232752.jsonl:6936,6993,7382` | 同一 note 的 metrics 三连：`report_type=1`（6936）/`3`（6993）/`2`（7382）；三者共用 `request_id=2cb28448-3ff1-4bfb-b6f3-11a7a0a88924`；**rt=3 的 `trace.source=explore_feed&homefeed_recommend`**；`homefeed_track_id=""` | A |
| E8 | `chainC_232752.jsonl:7010` | metrics rt=3 响应 65B：`{"code":0,"success":true,"msg":"成功","data":{"success":true}}` | A |
| E9 | `chainC_232752.jsonl:6916` | T2 单事件帧：gzip 1,257B → 原始 **1,596B**；1 个 `5f4cf2bb` 帧；含 `note_id`@1192(24B)、`ubtsecret`@1048(98B)、`track_id`@1240/1336(21B)、`authorid`@1263(24B)、`track_info`@1365(172B)、`did=F4B9EDB1-7DE7-4683-B16D-607747007197`(36B)、homefeed `trace_id=ECAB2EE5-...`(36B) | A |
| E10 | `chainC_232752.jsonl:6917` | T2 响应（SSL record 411B / **HTTP body 41B**）：`{"code":0,"msg":"Success","success":true}` | A |
| E11 | `chainC_232752.jsonl:7144` | T2 10 事件批：gzip 2,360B → 原始 **14,723B**；10 个 `5f4cf2bb` 帧；`metrics request_id=2cb28448-...` 出现 5 次；`track_info` 172B×9；`ubtsecret` 0 次 | A |
| E12 | `artifacts/device_inject/chainB_232546.jsonl:642,643` | T2 请求 738B（含 9B 前缀，**gzip payload 729B**）→ 原始 915B（1 帧，`discovery-9.54`）；T2 响应 SSL record 411B / HTTP body 41B | A |
| E13 | `capture/xhs954_probe5_20261107.jsonl:1650` | 9.54/9540813 的 T2 打到 **`t2.rnote.com`**：原始 **19,735B**、17 帧、4×98B `ubtsecret`、4×172B `track_info`、首帧 `discovery-9.54`；gzip 头 `1f8b0800000000000213` | A |
| E14 | `capture/xhs954_probe5_20261107.jsonl:1443-1458` | `t2.rnote.com` 响应多枚：SSL record 50B / **HTTP body 41B**：`{"code":0,"msg":"Success","success":true}` | A |
| E15 | `artifacts/overseas_hook_long_20261113/events.jsonl:580-585` | 9.54.2/9542802 T2 请求头 6 个：`charset=utf-8`、`Content-Type=application/octet-stream`、`Connection=Keep-Alive`、`Content-Encoding=gzip`、`HOST=t2.xiaohongshu.com`、UA `discover/9.54.2 ... Build/9542802 ... iPhone9,4` | A |
| E16 | `overseas_hook_long_20261113/events.jsonl:2923` | 9.54.2 T2 原始 **17,215B**、15 帧、3×98B `ubtsecret`、2×172B `track_info`、15×`discovery-9.54.2` | A |
| E17 | `overseas_hook_long_20261113/events.jsonl:2935` | 9.54.2 T2 响应 411B：`{"code":0,"msg":"Success","success":true}` | A |
| E18 | `overseas_hook_long_20261113/events.jsonl:3887` | 9.54.2 另一条 T2：原始 **21,147B**、18 帧、4×98B `ubtsecret`、2×172B `track_info` | A |
| E19a | `artifacts/firstlaunch_9542_true_20261113/events.jsonl` | 9.54.2 首启 677 条事件；`homefeed`/`metrics_report`/`track_id_mix_rank`/`ubtsecret`/`push_note_id` 字面命中为 **0**；但 **`:426` 有一条 9.54.2 T2 体**（解压 9,422B、10 帧、`5f4cf2bb`、信封裸 `9.54.2`、`Build/9542802`、14×XYTracker，**无 98B/172B tracking 字段**） | A（负向=homefeed/metrics；T2 存在） |
| E19b | 方法论修正 | `v2/collect` 字面 grep 为 0 是**假阴性**：URL 未进日志、帧体是 gzip 二进制且不含字段名；不能据此判 T2 缺席。判 T2 必须按 `ssl_w/req` + gzip 魔数 `1f8b` + `5f4cf2bb` 解帧复核 | A（方法论） |
| E20 | `overseas_hook_long_20261113/events.jsonl:524,1344` | 9.54.2 homefeed 响应仅 63B，无 tracking 字段；同窗口 3 条逻辑 homefeed（另有 3 条 categories）均无 `push_note_id` | A（负向） |
| E21 | `scripts/lead/push_note_like.py:67-79,82-102`；`scripts/lead/feed_count.py:42-58`；`scripts/lead/push_baseline_693.py:34-56` | 脚本在 `TPL[24]`（真机 homefeed 模板）query 后追加 `&push_note_id=<note>&insert_note_type=0`；只按 id 遍历 items，不记录 index；`insert_note_type` 在二进制与抓包中均无依据 | B（脚本）/ C（语义） |
| E22 | `artifacts/synth/push_like_690_124706.json`、`push_like_692_132129.json`、`push_baseline_693_133245.json`、`feed_count_6ae9d53c.csv` | 690：feed_likes=700，pages 全 700（600s）；692：feed_likes=701，pages 全 700；693：page0/pages 全 null，metrics 200/code=0；feed_count 24 轮 likes 在 700/701 抖动 | B |
| E23 | `scripts/lead/page_judge.py:23-40`；`scripts/lead/imagefeed_counts.py:1-40` | 唯一计数判官是页面 `likedCount`；imagefeed 提取 `likedCount/liked_count/likes/collectedCount/collected_count/commentCount/shareCount`，**无 view** | A（代码） |
| E24 | `artifacts/synth/imagefeed_6ae9d53c0000000003015dfe.json` | `view_count=0`、`pre_view_count=-1`、`liked_count=692`、`collected_count=243`、`comments_count=697` | A |
| E25 | `artifacts/totalcap_20261110/requests.json` idx 380/411/429/475 的 `resp.body_text` | `view_count` 全部为 0；`pre_view_count=-1`（imagefeed）；`user/posted` 与 `dualfeed` 亦为 0 | A |
| E26 | `artifacts/zero_state/launch_api_templates.json` | 68 条模板；T2/collect 模板 **0 条**；`templates[24]` 是 homefeed（`oid=homefeed_recommend`、`refresh_type=2`、**18 参**，无 push/unread） | A（负向） |
| E27 | `scripts pure hooks` 全目录 grep | `api/v2/collect` / `ubtsecret` / `track_info` / `15818` 的实现命中为 **0**；9.54 侧没有 T2 发送器，也没有 15,818B 模板 | A（负向） |
| E28 | `artifacts/accounts/accounts_1000.jsonl`（首行） | `user_id` 24B、`did` 36B、`user_token` 32B；9.33.4 账号表同形：`数据_补全.json` 450 条，`did` 36B、`user_id` 24B、`user_token` 32B | A |

---

## §3 字段对照表（9.33.4 ↔ 9.54）

| 维度 | 9.33.4 | 9.54 证据 | 同构？ | 等级 |
|---|---|---|---|---|
| homefeed host | `rec.rnote.com` | `rec.xiaohongshu.com` | 否（域名） | A |
| homefeed path | `/api/sns/v6/homefeed` | 同 | 是 | A |
| homefeed method | GET | GET | 是 | A |
| homefeed query | 19 参；含 `push_note_id`、`unread_begin/end_note_id`、`unread_note_count`；`refresh_type=1` | 18 参；无 push/unread；新增 `launch_scenario/note_index/real_note_index`；`refresh_type=2` | 否（参数集） | A |
| `push_note_id` | 模板固定位 | 真机抓包 0 条；仅二进制字符串 `routes_9_54.txt:40840` 与脚本拼接 | **未证实** | A（负向）/ C（语义） |
| `data[0]` 硬门 | `data[0].id == note_id` 才继续 | 自然流 `data[0]` 存在；push 后索引无记录 | 未证实 | C |
| `track_id_mix_rank` | 21B，T2 track_id 槽 | 21B×10（totalcap）/21B×10（chainC）；等于同响应 `rec_params.hfTrackId` | 是 | A |
| `pk_status_info.ubtsecret` | 98B，T2 ubtsecret 槽 | 98B×10；`pk_status_info` 为 JSON 字符串 | 是 | A |
| `track_info` | 172B（严格等长） | 172B×9 + 256B×1（totalcap item7）；chainC 10 条均 172B | 长度有 256B 变体 | A |
| `user.userid` | 24B，authorid 槽 | 24B×10 | 是 | A |
| `note_id` | 24B hex | 24B hex | 是 | A |
| metrics host | `edith.rnote.com` | `edith.xiaohongshu.com`（totalcap/chainC） | 否（域名） | A |
| metrics path | `/api/sns/v1/note/metrics_report` | 同 | 是 | A |
| metrics `report_type` | 固定 3 | 真机 1/2/3 都发；chainC rt=3 存在 | 枚举同；用法不同 | A |
| metrics `trace.source` | 固定 `explore_feed&homefeed_recommend` | chainC rt=3 同串；totalcap 另一窗口是 `follow_feed&frequent_viewer_page&...` | 串值可同；上下文不同 | A |
| metrics `trace.request_id` | 固定 `060b8628-...` | 每 view uuid4（同次 1/3/2 共用） | 否（生命周期） | A |
| metrics body 叶子路径 | 27 个 | 27 个，逐路径 diff 为 0 | 是 | A |
| metrics 判官 | 仅 HTTP 200 | 真机响应 `code:0/success:true`；项目脚本也只看 HTTP 200 | 代码判官同；服务端语义更强 | A |
| T2 host | `t2.rnote.com` | 9.54 海外窗口 `t2.rnote.com`（probe5）；CN 窗口 `t2.xiaohongshu.com`（totalcap） | 海外同；渠道分叉 | A |
| T2 path | `/api/v2/collect` | 同 | 是 | A |
| T2 帧 | varint + `5f4cf2bb` + protobuf；`0.5.1` | 同（9.54/9.54.2 均为 `0.5.1`） | 是 | A |
| T2 批次 | 11 帧 / 15,818B | 1 帧 1,596B；10 帧 14,723B；17 帧 19,735B；24 帧 29,188B（`chainC:2055`）；9.54.2 15 帧 17,215B | 帧数/长度可变 | A |
| T2 信封 app 串 | `discovery-9.33.4` | `discovery-9.54` / `discovery-9.54.2` / 部分帧 `9.54.2` | 否（版本串） | A |
| T2 固定头 | 10 个头（含 `X-Ext-XHS-TrackerType: 5`、Accept、Accept-Language、Accept-Encoding） | 抓包可见 6 个头；无 TrackerType/Accept 系列；无 shield/x-mini/sid | 否（头集）；签名都无 | A |
| T2 响应判官 | 代码不判，任意响应即完成 | 9.54 原始响应 411B `code=0 Success` | 代码弱；服务端语义已取证 | A |
| 8 槽长度兼容 | 24/21/98/24/24/32/36/172 | 同一 1,596B 帧内 7 个字段精确命中；user_token 仅长度 32B 形态，角色未独立证明 | 7/8 A；1/8 B | A/B |
| 签名族 | mini_mua v2.2.13；4×4 GF(2^8) lane；shield 134 字符 | mua v2.2.42；16×129 GF(2) lane16；shield 218/122 | 否 | A |
| UA | `discover/9.33.4 ... iPhone9,1` | `discover/9.54 ... iPhone9,4` / `9.54.2 ... iPhone9,4` | 否 | A |

---

## §4 补全矩阵

### §4.1 可补（现有 9.54 抓包直接提供）

| 能力 | 直接来源 | 证据 | 等级 |
|---|---|---|---|
| 取 homefeed 三件套 + 作者 id | 9.54 homefeed 200 响应 | `key_flows.json:2581`；`chainC_232752.jsonl:1479,1485,1488` | A |
| 取 viewer user_id | 9.54 metrics body | `chainC_232752.jsonl:6993` | A |
| metrics body 全字段模板 | 9.54 真机 751B body（27 叶子路径） | `chainC_232752.jsonl:6993`；`requests.json:43034` | A |
| metrics rt=3 语义 | 9.54 真机 rt=3 + `explore_feed&homefeed_recommend` + `code=0` | `chainC_232752.jsonl:6993,7010` | A |
| T2 帧格式与最小模板 | 9.54 单事件帧 1,596B | `chainC_232752.jsonl:6916` | A |
| T2 批次模板（含 metrics request_id） | 9.54 10 事件批 14,723B | `chainC_232752.jsonl:7144` | A |
| 海外 rnote 宿主模板 | 9.54 17 事件批 19,735B 打到 `t2.rnote.com` | `capture/xhs954_probe5_20261107.jsonl:1650` | A |
| 9.54.2 当前宿主/版本模板 | 9.54.2 17,215B / 21,147B 帧 + UA | `overseas_hook_long_20261113/events.jsonl:580-585,2923,3887` | A |
| T2 服务端回执语义 | 411B `code=0 Success`（9.54 / 9.54.2 均有） | `chainC_232752.jsonl:6917`；`chainB_232546.jsonl:643`；`overseas_hook_long_20261113/events.jsonl:2935` | A |
| homefeed `data[0]` ↔ T2 帧槽逐字节对拍 | note_id `6add468b000000002a028a51`、track_id `2h51l71wq9rgqzdzsdmil`、ubtsecret(98B)、track_info(172B)、author `6a31f4c70000000010000802`、did `F4B9EDB1-…` 全部与 `chainC:62` 的 homefeed 响应相等 | `chainC:1479,1485,1488` vs `chainC:6916` | A |
| 8 槽**长度兼容性**（非可用模板） | 用 9.54 值替换 9.33.4 模板：8 个旧替换值 0 残留、总长 15,818 不变；但 `discovery-9.33.4`×11、`9334802`×22、`15.8.7`×11、`iPhone9,1`、旧 session 仍在 | 本地复算；`eye_service.py:31-40` | A |
| 账号/设备字段长度 | `did` 36B、`user_id` 24B、`user_token` 32B | `artifacts/accounts/accounts_1000.jsonl`；`xhsProject_PY/数据_补全.json` | A |

### §4.2 部分（有工件但缺关键一环）

| 能力 | 已有什么 | 缺什么 | 证据 | 等级 |
|---|---|---|---|---|
| `push_note_id` 注入 | 脚本构造 + 4 份运行记录：目标出现在 feed、metrics 200/code=0 | 无原始 homefeed 请求/响应；无目标 index；`insert_note_type=0` 无二进制/抓包依据 | `scripts/lead/push_note_like.py:71`；`artifacts/synth/push_*` | B |
| `data[0]` 命中 | 9.33.4 硬门定义明确 | 9.54 脚本只遍历全部 items，不记录 index | `run_note.py:83-91`；`push_note_like.py:74-79` | C |
| protobuf 字段谱系 | 帧格式、magic、8 个值的字节存在性可复核 | 字段号/嵌套消息未解码；`user_token` 的槽位角色未独立证明 | `chainC_232752.jsonl:6916` | B |
| T2 host 归属（SSL-only 抓包） | ssl_w 带 `sni=t2.xiaohongshu.com`；chainC/chainB 有；probe5 有 `t2.rnote.com` | 部分 9.54.2 抓包 ssl_w 无 sni，host 靠时序/响应尺寸对齐 | `overseas_hook_long_20261113/events.jsonl:2923,2935` | B |
| metrics 固定 `request_id` 在 9.54 的接受度 | 9.54 真机 rt=3 全是 per-view uuid4 | 固定 `060b8628-...` 未在 9.54 服务端实测 | `eye_service.py:181`；`chainC_232752.jsonl:6993` | UNVERIFIABLE |
| 9.54.2 T2 与 homefeed 的配对 | 9.54.2 T2 body 含 98B ubtsecret + 172B track_info | 同窗口 homefeed 响应仅 63B，无 tracking；无法证明取自上一条 200 | `overseas_hook_long_20261113/events.jsonl:524,2923` | B |

### §4.3 缺失（现有抓包无法补，附最小新实验）

| 缺口 | 为什么现有抓包补不了 | 最小新实验 | 证据 | 等级 |
|---|---|---|---|---|
| 「小眼睛」view_count 判官 | 所有 `view_count=0`、`pre_view_count=-1`；页面判官只读 `likedCount` | 作者账号读 `user/posted` / 创作者中心观看量；发链前后各读一次，间隔 ≥10min | `page_judge.py:23-40`；`imagefeed_6ae9d53c...json`；`requests.json` idx 475 的 resp | A（缺失） |
| `push_note_id` 真实请求/响应 | 9.54 全部抓包 0 条；只有二进制字符串与脚本 | 单次 `GET homefeed?push_note_id=<24hex>`，记录完整 data 数组和目标 index；首轮不加 `insert_note_type` | `routes_9_54.txt:40840`；`push_note_like.py:71` | A（负向） |
| 9.54.2 metrics | 11-13 全部 events 中 `metrics_report` 字面命中 0；同时 9.54.2 有一条 T2 体但**无 tracking 字段**（`firstlaunch:426`） | 9.54.2 真机只读浏览一条笔记，抓 metrics body/headers/response | `firstlaunch_9542_true_20261113/events.jsonl:426`；`overseas_hook_long_20261113/events.jsonl` | A（负向） |
| 9.54.2 成功 homefeed tracking | 9.54.2 homefeed 响应仅 63B，无 tracking 字段 | 9.54.2 真机正常首页刷新一次，抓 200 响应完整 body | `overseas_hook_long_20261113/events.jsonl:524,1344` | A（负向） |
| T2 服务端“计入浏览”语义 | 只证明 HTTP 层 `code=0 Success`；不证明 view 计数变化 | 同一账号/笔记做“发 T2 / 不发 T2”两格对照，判官用 view_count | `chainC_232752.jsonl:6917`；`chainB_232546.jsonl:643` | B |
| 9.33.4 真实运行抓包 | 9.33.4 文档自述未执行任何真实请求；仓库无其抓包 | 若必须 9.33.4 真值，需该版本真机/代理抓一次 homefeed+metrics+T2 | `projects/xiaohongshu_9_33_4/docs/EYE_CHAIN_9_33_4.md:5` | C |
| 9.43/9.44 链路证据 | 无 9.43 项目；9.44.1 模板损坏 | 确认“43”指向；若 9.44.1，重抓未损坏模板；若 9.45.2，用 `fullnet_flows.json` 934B 单帧 | `projects/xiaohongshu/artifacts/t2_template_protobuf.bin`；`projects/xiaohongshu/artifacts/fullnet_flows.json` | A（损坏/存在性） |

---

## §5 风险与边界

### §5.1 签名族不同（禁止混用）

| 维度 | 9.33.4 | 9.54 | 证据 | 等级 |
|---|---|---|---|---|
| x-mini-mua | X25519 + 同一 `PEER_PUB c9b68adc...`；`v=2.2.13`；zlib level 9 | X25519 + 同一 `PEER_PUB`；`v=2.2.42`；zlib level 6 | `xhsProject_PY/mini_mua.py:21-22,240-278`；`pure/mua.py:26,75-81` | A |
| x-mini-sig/nsig | 4×4 GF(2^8) 矩阵 + 8 层 | 16×129 GF(2) 仿射 lane16；P2 同样含 `m/nonce/S2` | `mini_sig.py:125-155`；`pure/lane16.py:5-16,74-75` | A |
| x-mini-s1 | 固定 AES key `xiaohongshu20247` + VMP + 双 CRC；62B | 同 62B 外壳，但 token generator 为本地全模拟（XVM） | `mini_s1.py:10-24,64-112`；`pure/s1_local.py:1-40` | A |
| shield | `XY`+b64(99B)=134 字符；RC4 `std::abort();` | 218 字符（162B）/ 122 字符（90B anon） | `shield.py:260-278`；`pure/shield.py:11,25`；`docs/AUDIT_9_54_20261113.md:83` | A |
| T2 签名 | 无 | 无 | `eye_service.py:42-53`；`requests.json` T2 6 头 | A |

**边界**：T2 是唯一不带签名的环节；因此“用 9.54 原生 T2 帧做模板”不受签名族差异影响。homefeed/metrics 必须使用 9.54 的签名栈（`pure/signer.py` / `pure/forge.py`），不能移植 9.33.4 的 `mini_sig/mini_s1/shield`。

### §5.2 host / 渠道

- 9.33.4：`rec.rnote.com` / `edith.rnote.com` / `t2.rnote.com`（`eye_service.py:18-22`）。
- 9.54：`rec.xiaohongshu.com` / `edith.xiaohongshu.com`；T2 同时出现 `t2.xiaohongshu.com`（CN 窗口，`requests.json` idx 33 起）与 `t2.rnote.com`（海外窗口，`probe5:1650`）。
- 结论：海外链路的 T2 host 与 9.33.4 相同；homefeed/metrics host 不同。证据等级 A。

### §5.3 版本锚点

| 事实 | 值 | 证据 | 等级 |
|---|---|---|---|
| 9.54 项目静态基线 | 9.54 / 9540813 | `projects/xiaohongshu_9_54/README.md:13-14` | A |
| 设备当前版本 | 9.54.2 / 9542802 | `docs/AUDIT_9_54_20261113.md:36,42` | A |
| 富 homefeed tracking 响应 | 全部 9540813（9.54.2 窗口的 homefeed 只有 63B 错误体） | `requests.json` headers UA；`probe5:1650` 帧内 `discovery-9.54`/`9540813`；`overseas:524,1344` | A |
| 富 T2 body | **两版都有**：9540813（`chainC:6916,7144`、`probe5:1650`）与 9.54.2/9542802（`overseas:2923,3887`） | 同上 | A |
| 9.54.2 T2 body | 存在，17,215B/21,147B，帧内 `discovery-9.54.2` | `overseas_hook_long_20261113/events.jsonl:2923,3887` | A |
| 9.54.2 homefeed tracking / metrics | 0 条 | `firstlaunch_9542_true_20261113/events.jsonl`（677 行） | A（负向） |

**边界**：任何“可执行候选”必须把 UA/build/帧内版本串全部改到 9542802；直接复用 9540813 的 T2 帧会在版本三件套上自相矛盾。

### §5.4 文档漂移（以原始工件为准）

| 文档主张 | 原文位置 | 实际 | 证据 | 等级 |
|---|---|---|---|---|
| “9.54 未见 T2 链路，需重新取证” | `EYE_CHAIN_9_33_4.md:289` | 9.54 有 70 条 `t2.xiaohongshu.com/api/v2/collect`、`t2.rnote.com` 帧、以及 411B `code=0 Success` 响应 | `requests.json` idx 33 起；`probe5:1650,1443-1458`；`chainC:6916,6917` | A |
| “9.54 真机常规 metrics 是 report_type=1、source 为空、随机 request_id” | `EYE_CHAIN_9_33_4.md:287` | 9.54 真机同窗口实际发 1/3/2；rt=3 带 `explore_feed&homefeed_recommend` 且 `code=0` | `chainC:6936,6993,7382,7010` | A |
| “homefeed 带 push_note_id 是本项目特有杠杆” | `EYE_CHAIN_9_33_4.md:288` | 9.54 App 抓包 0 条；9.54 脚本实现了同一参数，但无 App 级证据 | `routes_9_54.txt:40840`；`push_note_like.py:71` | A/C |
| “9.54 的 nsig 前像没有 m/nonce/S2 尾” | `EYE_CHAIN_9_33_4.md:280` | `pure/lane16.py:15-16` 明确 `P2 = P1 + "\n" + m + "\n" + nonce + "\nS2"`；差异在 lane 变换，不在前像结构 | `pure/lane16.py:5-16` | A |
| “9.54 mua 是 token96+engine64” | `EYE_CHAIN_9_33_4.md:282` | `pure/mua.py` 同样是 X25519 + 同一 `PEER_PUB`；token96/engine64 属 shield/slot 体系 | `pure/mua.py:26,75-81` | A |
| “9.54 shield 218 固定” | `EYE_CHAIN_9_33_4.md:284` | 会话 218；匿名/首启 122（90B）；项目审计实测 27/27 为 122 | `pure/shield.py:11,25`；`AUDIT_9_54_20261113.md:83` | A |
| “9.54 项目基线 9540813” | `README.md:13-14` | 静态基线是 9540813；设备已升 9542802 | `AUDIT_9_54_20261113.md:36,42` | A |

### §5.5 模板 / 编码边界

| 风险 | 实测 | 影响 | 证据 | 等级 |
|---|---|---|---|---|
| 9.33.4 模板旧常量 | `discovery-9.33.4`×11、`9334802`×22、旧 session×11、`15.8.7`×11 | 直接发送会形成版本/设备交叉矛盾 | `eye_service.py:28-40`；本地复算 | A |
| gzip OS 字节 | iOS 抓包 `1f8b0800000000000213`；Python 3.13 `gzip.compress(...,mtime=0)` 为 `...00ff` | 逐字节复现时需手写 gzip 头或改 OS 字节 | `chainC:6916`；本地复算 | A |
| track_info 长度变体 | homefeed 有 172B×9 + 256B×1；T2 同时存在 172B 与 **256B**（`chainC:7660` 一条 8 帧请求里 field 188 出现 5×172B 与 1×256B） | 若目标笔记是 256B 变体，9.33.4 的 `len(old)==len(new)` 等长门会静默保留旧 9.33.4 `track_info`；必须加 256B 分支或显式报错 | `key_flows.json:2581`；`chainC:6916,7144,7660` | A |
| T2 批次不可按“单模板”理解 | 1/10/17/24/15/18 帧都出现过 | 必须按事件类型组批，不能假定固定 11 帧 | `chainC:6916,7144`；`probe5:1650`；`overseas:2923,3887` | A |
| 9.54.2 版本串长度 | `discovery-9.54.2` 16 字符 vs `discovery-9.54` 14 字符 | 帧长度前缀变化，不能对 9540813 模板做等长替换 | `overseas:2923`；`probe5:1650` | A |

### §5.6 “43 版本”指向

| 候选 | 仓库证据 | 能否补全 | 等级 |
|---|---|---|---|
| 9.33.4（当前唯一小眼睛文档） | `projects/xiaohongshu_9_33_4/docs/EYE_CHAIN_9_33_4.md:1-5` | 可补到可执行候选（本报告 §4） | A |
| 9.44.1 | `projects/xiaohongshu/artifacts/t2_template_protobuf.bin`：972B、`EF BF BD` 94 处、`5f4cf2bb` 0 次、`discovery-9.44.1` 1 次、`0.5.1` 1 次 | **不能**逐字节复用；需重抓未损坏模板 | A |
| 9.45.2 | `projects/xiaohongshu/artifacts/fullnet_flows.json` idx 85：`t2.xiaohongshu.com/api/v2/collect`，**同一记录 content-length=781 与 req_body 解码 934B 自相矛盾**，帧内版本串为 `0.0.0`（非 `0.5.1`），UA 9.45.2/9452801；`fullnet_request_layer.jsonl:36` 有 rt=3 metrics | 只能作“存在性参考”，不可直接当模板；需先解释 781/934 矛盾并重抓一致样本 | A（矛盾） |

---

## §6 下一步（最多 7 条，按性价比）

1. **先做离线 T2 帧编辑器（0 网络）**：以 `chainC_232752.jsonl:6916` 的 1,596B 单帧为最小模板，按 8 个字段做字节级替换；再以 `7144` 的 14,723B 批为“含 metrics request_id”模板。自检项：帧数、varint 长度、`5f4cf2bb`、8 个字段长度、gzip 头 `1f8b0800000000000213`。
2. **9.54.2 一次只读取证**：真机正常首页刷新 + 点开一条笔记（不点赞），抓 homefeed 200 完整响应、metrics body/响应、T2 body/响应；目标是补上 E19/E20 的 0 命中。单会话 1–2 分钟，不改 App 状态。
3. **`push_note_id` 单次实验**：复用 `TPL[24]` 与 9.54 签名，只加 `push_note_id=<24hex>`，记录完整 `data[]` 与目标 index；首轮不加 `insert_note_type`（该参数在 9.54 二进制与抓包均无依据）。同字节最多 1 次，失败即停。
4. **判官先行**：用作者账号或创作者中心读目标笔记观看量，定义“T2 前 / T2 后 +1”为过；若 view_count 不可读，明确改用其他下游判官，不得用 likedCount 冒充小眼睛。
5. **metrics 固定 request_id 单变量**：用 9.54 原生 rt=3 body，分别发固定 `060b8628-...` 与 uuid4 各 1 次，只比较 HTTP/业务 code；单请求、失败即停。
6. **版本对齐**：所有可执行候选统一改到 9.54.2/9542802（UA、build、T2 帧内 `discovery-9.54.2`、账号 did/user_token）；9540813 抓包只作格式参考，不作运行常量。
7. **确认“43”指向**：若用户实际指 9.44.1/9.45.2，改为使用 `projects/xiaohongshu/artifacts/fullnet_flows.json` 的 934B 单帧模板；不要使用 972B 损坏的 9.44.1 模板。
