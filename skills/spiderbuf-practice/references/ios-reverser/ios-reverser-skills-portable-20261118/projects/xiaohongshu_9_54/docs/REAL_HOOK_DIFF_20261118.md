# 真机全量 Hook 抓包 · 参数穿刺与合成链差异分析（2026-11-18）

> 目的：回答「为什么还是 unicorn 不是纯算」「我们的程序是不是哪里没做好、少了什么 log/缓存」，并给出不改动「小眼睛归因=首页推荐」这套逻辑的补足方案。
> 真机：iPhone 7 Plus（iPhone9,4）/ iOS 15.8.8（19H422）/ palera1n rootless / coreservd 27045
> 真机 App：`com.xingin.discover` **9.54.2 build 9542802**（UA 与 xy-platform-info 可证；项目默认模板是 9.54 build 9540813）
> Hook：`hooks/xhs954_hf_fullcap.js`（31,289B，v2：totalcap v1 + SSL SNI/ALPN + 全量明文，LIMIT=8MB、截断只标记不裁剪）
> 录制：`capture/hf_browse_20261118_0130.jsonl`（**20.7MB / 4712 events**），真机操作=首页刷 3–5 屏 + 点开 2–3 条笔记各停留几秒 + 下拉刷新一次
> 分析脚本：`scripts/dyn/analyze_hf_capture.py`（h2 重组 + HPACK）、`artifacts/_t2_extract.py`（T2 帧抽取）、`artifacts/_t2_proto.py` / `artifacts/_t2_events.py`（T2 protobuf 解析）
> 产出：`artifacts/capture_hf_20261118/{extracted.json,h2_streams.json,t2_frames.json,t2_events.json,summary.txt}`

---

## 0. 先回答两个问题

### 0.1 为什么 s1/x-mini-s1 还是 unicorn 不是纯算？
- 只有 **XVM token 生成器**（`0x101a7322c` / VM `0x101a1d988`）这一段还是 unicorn 本地全模拟；`pure/s1_local.py` 的 docstring 写得很明白：「尚未还原为可观测 Python 算法，采用本地二进制全模拟（unicorn 跑 App 自身代码，与 unidbg 同类）作为纯算后端」。
- 其余签名组件（mua / nsig / shield / d / x-s 拼装）已经纯算。
- 纯 Python 解释器**存在但没接进 9.54 运行链**：`pure/xvm.py` 只是骨架（「shell/ctr/b64 层已闭合；token 生成链 A 级已固化；pay57 函数体待接」）；`scripts/xvm/t25_pure.py` 复用的 `projects/xiaohongshu/scripts/s1_xvm_interp.py` 是旧项目的 A 级验证件（`docs/XVM_9_54.md:992` 记录「跨实现 ×5（纯解释器 vs unicorn）5/5 MATCH」；`docs/S1_PURE_VERIFY_9_54.md` 记录 A 1830/1830 解析、B1 16/16、B2 44/44、B3 20/20 raw62 MATCH）。`scripts/devirt/s1_pure.py` 的 `S1Engine`（L49）在 L64 导入 `UC_HOOK_MEM_UNMAPPED`，运行时确实走 unicorn。
- 结论：现状=「纯算为主 + s1 用 unicorn 兜底」；要变全纯算，缺口是 `pure/xvm.py` 的 **pay57 函数体** 接上旧项目的字节码解释器（工作量在解释器接入与输入桥，不在可行性）。

### 0.2 程序是不是哪里没做好？——不是「把请求发坏」，是「发得不像真机」
- 11-16 成功批次与 11-17/18 失败批次，请求层逐层对拍（阶段、metrics body、T2 帧替换、设备 kw、UA）完全一致，`scripts/lead/eye_selftest.py` 17 项 ALL_PASS；**PASS 只代表服务端受理，不代表计数**。
- 本次真机抓包给出了「计数链路」的真机原样（见 §2/§3），与我们的合成链存在**系统性差异**（见 §4）。差异分两类：
  1. **请求形态差异**（我们能改的）：App 版本、场景头、metrics 三连、history enable、imagefeed、T2 双端点/多帧/版本；
  2. **笔记/作者侧状态**（改不动的）：单帖可计入窗口（实测 43/70/89，冻结后新号也不计）。
- 因此「补不足」的方向明确：把合成链的请求组成对齐真机（§5），再在**新笔记**上做 A/B 对照（旧链 vs 补足链），用作者后台读数验收。

---

## 1. 真机一次「首页浏览」到底发了什么

### 1.1 带签名的 API 请求（TITiny 签名 49 条 / 92s）
| 次数 | 端点 |
|---:|---|
| 9 | `POST edith/api/sns/v1/note/metrics_report`（3 条笔记 × rt1/rt3/rt2） |
| 9 | `POST edith/api/sns/v1/interaction/backup/comment/page/l1` |
| 6 | `POST edith/api/sns/v2/note/widgets` |
| 3 | `POST edith/api/sns/v5/note/comment/list` |
| 3 | `GET edith/api/sns/v1/note/imagefeed`（点开笔记拉详情） |
| 3 | `POST edith/api/sns/v1/history/report`（浏览历史） |
| 3 | `GET edith/api/sns/v11/search/images/entrance/show` |
| 3 | `POST edith/api/im/smiles/note/add` |
| 3 | `GET edith/api/sns/v2/guide/home_guide` |
| 2 | `GET rec/api/sns/v6/homefeed` |
| 2 | `GET edith/speedtest` |
| 2 | `POST edith/api/sns/v1/note/detailfeed/preload`（预取下一篇，body 带 xsec_token） |
| 1 | `POST feresource/fe/resource/v1/distribute/app` |

### 1.2 不上 TITiny 签名的日志上传（T2 / spider-tracker）
- 34 个 HTTP/2 请求：`t2.xiaohongshu.com` **22** 个 + `spider-tracker.xiaohongshu.com` **12** 个。
- 共 **91 个 T2 帧**（79 帧去 t2、12 帧去 spider-tracker），每 POST 批 1–10 帧；帧内 App 版本全部 `discovery-9.54.2`。
- 帧 magic：**88 个 `5f4cf2bb`** + **3 个 `639fd3db`**（第二种帧类型，我们的模板里完全没有）。
- 帧内字段（protobuf）：`1` 设备/App 头（含 app 版本、session、did）、`2` 机型/系统/屏幕、`3` 设备 id 集合（idfa/idfv/ipv6…）、`4` 用户、`6` 来源（explore_feed / app_loading_page_v2 / note_detail_r10）、`8` 页面（homefeed_recommend）与 ubtsecret、`11` 曝光/笔记上下文（note、track、ads_track_id）、`164/220/221` 扩展块。
- 请求头只有：`charset: utf-8`、`Content-Type: application/octet-stream`、`Content-Encoding: gzip`、`HOST`、`User-Agent`（与合成链一致）。

### 1.3 事件计数
`hdrset 1558 / respdata 620 / resp 310 / ssl 224 / hmac 245 / bodyset 233 / halo 188 / sign_in 49 / sign_out 49 / sshandle_in 49 / sshandle_out 49 / respend 306`

---

## 2. 真实 metrics_report：一条笔记三条上报（关键！）

真机对**同一条笔记**发 3 条 metrics，同一 `request_id`（带连字符 uuid），顺序固定：

| 序 | 时间 | report_type | xy-scene（页头） | note.stay_seconds | 含义 |
|---|---|---:|---|---:|---|
| 1 | T | **1** | `point=601&fs=0`，`xy-direction: 72` | 0 | 首页 feed 曝光 |
| 2 | T+0.22s | **3** | `point=601&fs=0` | 0 | 进入 |
| 3 | T+5~10s | **2** | `point=2565&fs=0` | **9 / 5 / 6**（真实停留秒） | 详情停留 |

`source` 三条都是 `explore_feed&homefeed_recommend`；`author` 为笔记作者；body 648B（我们的 644B，差在 request_id 是 32 位 hex 而非 36 位带连字符 uuid）。
另：`POST /api/sns/v1/history/report` body 的 `"enable"` 真机是 **false**（我们的合成链是 true）。

## 3. 参数穿刺：签名链与赋值点

一次真机 metrics 请求的完整链路（时间轴，来自本次 capture；中间还夹着 T2 上传）：

```
halo       sid / opaqueId / did / idToken        → 网关头
sign_in    TITiny signWithMethod:url:payload:    → 明文 method+url+body
hmac S1    key=029e212a…(设备根) msg="EPOC&Q.." → out c2fa249f…
hmac S2    key=S1out  msg="NONC"+32hex nonce    → out=请求级 key
hmac S3    key=S1out  msg="TOKN"+同 nonce       → out
hmac S4    key=S3out  msg=nonce+mua(651B)       → out
hmac S5    key=S2out  msg="POST./api/sns/v1/note/metrics_report.."+body摘要+mua+ts+nonce+".S2" → out
sign_out   x-mini-sig / x-mini-mua / x-mini-nsig / x-mini-gid（按需 x-mini-s1）
hdrset     写入请求头
sshandle_in  (headers+body) → sshandle_out(shield=XYjv4AB1Vpm4am16RIl5…)
```

赋值点（`hdrset` 的调用栈首帧，来自 1558 条记录）：
| 请求头 | 赋值点 |
|---|---|
| `x-mini-sig` / `x-mini-mua` / `x-mini-nsig` / `x-mini-gid` | `discover+0x42fa434`（49/49） |
| `x-mini-s1` | `discover+0x42fa434`（34/49，只给需要的端点） |
| `x-legacy-did` | `discover+0x42fa374` |
| `x-legacy-fid` | `discover+0x42fa3a0` |
| `Referer` | `discover+0xe13a8` |
| `X-Net-Core` / `X-EXT-XHS-ClientClientAccept` | `discover+0xd3588` / `discover+0xd35b8` |
| `compositeRequest` / `X-XHS-TraceId` | `discover+0x34c1a6c` / `discover+0x34c1a94` |
| `User-Agent`/`HOST`/`charset`/`Content-Type`/`Content-Encoding`/`Connection` | `discover+0x1217xx`（网络层） |

**哪些端点带 s1（真机实测）**：metrics_report **不带**；widgets **不带**；其余（homefeed/imagefeed/comment page/comment list/history/search entrance/smiles/guide/speedtest/detailfeed/feresource）都带。

---

## 4. 真机 vs 我们合成链：差异清单（这就是「少了什么」）

| # | 项目 | 真机 | 我们（rows_quota 默认链） | 影响 |
|---|---|---|---|---|
| 1 | App 版本 | 9.54.2 / 9542802（UA、xy-platform-info、xy-common-params、T2 帧全一致） | 9.54 / 9540813（full_chain.py `PROFILE` 默认；已有 `UA_9542` + `--profile 9542802` 但未用） | 服务端版本画像/日志 schema 不一致 |
| 2 | metrics 序列 | **rt1 → rt3 → rt2**，同一 request_id，rt2 带真实 stay_seconds(5~10) | 只发 **rt3**；`--rt1` 变体才发 rt1→rt3→rt2，但 rt2 stay=4 且带 history_report(enable True) | **首页曝光 rt1 从未发过**；停留事件不真实 |
| 3 | 页面场景头 | homefeed/metrics rt1/rt3 `xy-scene: point=601&fs=0`、`xy-direction: 72`；rt2 为 `point=2565` | homefeed `point=84996&fs=1`、`dir=39`；metrics `point=2565`、`dir=22` | 服务端按场景归因，归因页与真机不同 |
| 4 | history/report | `enable: false` | `enable: true`（--rt1 时） | 行为不一致 |
| 5 | 详情请求 | 点开笔记：`imagefeed`（带 ads_track_id/ads_track_url/extra_params/track_info） | 默认 stages `ip,browse,expose` **不含 detail** | 缺少详情页事件链 |
| 6 | T2 日志 | 22 POST → t2 + **12 POST → spider-tracker**；91 帧批量（1–10 帧/包）；帧头 App=9.54.2；含 `639fd3db` 第二类帧 | 1 帧/账号 → 只发 t2；模板 `artifacts/device_inject/t2_raw_sid59.bin` 是 **9.54/9540813** 旧帧 | 真实曝光/停留日志形态缺失；`spider-tracker` 完全没发 |
| 7 | metrics 请求头 | 无 `x-mini-s1`、无 `X-Net-Core`、`Content-Type: application/json` | 有 s1、有 `X-Net-Core: crn`、`application/json; charset=utf-8` | 多出的头让请求画像偏离真机 |
| 8 | homefeed query | 带 `unread_begin_note_id / unread_end_note_id / unread_note_count`、`known_signal` 内含 `req_interval_info(exp_notes/req_ts/dwell_dur/req_id)` | 带 `launch_scenario`、缺 unread_* | 首页请求画像差异 |
| 9 | 其他真实请求 | comment page l1、widgets、comment list、smiles、search entrance、guide、speedtest、detailfeed preload | 均未发 | 缺少「真机行为上下文」 |
| 10 | 设备画像 | 真机 iPhone 7 Plus / iOS 15.8.8（UA 与 GW） | 表内设备 iPhone 17 Pro Max / iOS 26.5.1 | 表决定，不改方法；但 UI 事件与机型一致性可留意 |

> 结论：**链路逻辑（homefeed push_note_id → metrics → T2）没坏，坏在「像不像真机」。** 真机一次浏览里 49 条签名请求 + 34 条日志上传、91 个 T2 帧，我们只有 1 条 homefeed + 1 条 rt3 + 1 帧 T2。

---

## 5. 补足方案（不改「首页推荐→小眼睛」归因逻辑）

按「最小改动、可对照」排序：

1. **metrics 三连**（`scripts/pure_ops/full_chain.py stage_expose`）：默认改为 rt1 → sleep ~0.25s → rt3 → [进入详情后] rt2（同 request_id，uuid 用 `str(uuid.uuid4())` 带连字符）；rt2 的 `stay_seconds` 用 5–10 随机，`request_id` 三条一致；`history/report` 改 `enable: false`。
2. **场景/方向头对齐**：homefeed 与 metrics rt1/rt3 用 `xy-scene: point=601&fs=0`、`xy-direction: 72`；rt2（详情）用 `point=2565&fs=0`。
3. **版本对齐**：把默认 `PROFILE` 切到 `9542802/UA_9542`（文件里已有常量），并同步 `xy-platform-info`、`xy-common-params` 的 build/version；T2 模板换用 9.54.2 的帧。
4. **metrics 请求头瘦身**：去掉 `x-mini-s1`、`X-Net-Core`，`Content-Type` 改 `application/json`（对齐真机）。
5. **补 imagefeed（详情）**：`--stages ip,browse,detail,expose` 或 expose 前置 detail；参数照真机（ads_track_id 用 homefeed item 的 track_id、extra_params 保留 track_info）。
6. **T2 上传器升级**（重点「log/缓存」）：
   - 端点补 `spider-tracker.xiaohongshu.com`（真机 12/34 走它）；
   - 多帧批量：一次 POST 1–10 帧；
   - 模板换 9.54.2 帧（可用本次 capture 的 T2 帧做新模板，或真机再抓一帧同构帧做 slot）；
   - 帧内 App 版本/机型/session 与账号一致。
7. **homefeed query 对齐**：补 `unread_*` 三参、`known_signal.req_interval_info`，去 `launch_scenario`（可选）。
8. **验收**：新笔记（作者后台可读）→ A 组旧链 10 号×1、B 组补足链 10 号×1，间隔 ≥30 分钟，读作者后台 Δ，确认补足项是否把「0 变化」变成「有变化」。

> 有一条**不用改程序即可验证**的对照：本次 capture 证明真机对同一笔记连发 rt1/rt3/rt2，且 T2 双端点；如果我们把补足链在某条**全新笔记**上跑到 20 个号仍 0 变化，而真机同账号浏览能看到眼睛动，就能确定「计数不依赖我们缺的 log 形态」，而是笔记/作者态。反之补足链有效则说明差异项就是原因。

---

## 6. 文件索引

- 真机 capture：`projects/xiaohongshu_9_54/capture/hf_browse_20261118_0130.jsonl`（20.7MB）
- Hook：`projects/xiaohongshu_9_54/hooks/xhs954_hf_fullcap.js`；采集器 `scripts/dyn/xhs954_capture.py`
- 分析：`scripts/dyn/analyze_hf_capture.py`；产物 `artifacts/capture_hf_20261118/`
- T2 帧：`artifacts/_t2_extract.py` → `t2_frames.json`；事件：`artifacts/_t2_events.py` → `t2_events.json`
- 合成链：`scripts/pure_ops/full_chain.py`（`stage_expose` / `stage_detail` / `PROFILE` / `UA_9542`）；`pure/eye.py`（`build_metrics_body` / T2 替换）
- 运行产物：`artifacts/runs/20261117_234310_s794930190/`（旧链 metrics/T2 对照样本）
