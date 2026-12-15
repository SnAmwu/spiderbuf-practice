# 小眼睛（浏览量）可见路径与判官协议 · 9.54 / 9.54.2（2026-11-15）

- 产出时间：2026-11-15 20:34 Asia/Shanghai（12:34 UTC）
- 任务：纯离线分析 + 极少量只读探测；不碰设备、不跑写接口
- 机器可读：`artifacts/eye_judge_20261115/view_count_paths.json`
- 证据等级沿用 AUDIT1113：A = 多组原始工件/逐字节/真机实测；B = 单次实测/间接推理；C = 仅文档或静态推断

---

## §0 一句话结论

**小眼睛只在作者侧可见**：App 笔记详情的「浏览」组件由 `isOwner` 门控（DSL 可见性表达式，A）；访客视角所有接口的 `view_count` 恒为 0（本期 184,538 个响应体、72 次字段命中，非零 0 次，A）；公开 web 笔记页的 `interactInfo` 根本没有浏览量字段（A）；作者侧真正的计数在创作者中心单篇分析页，字段名 `viewCount` / `implCount`（A，2026-11-15 线上 bundle）。

**因此判官必须用作者号读数，第二 observer 不能用访客账号**（访客读到的永远是 0），只能换成作者号的第二通道（创作中心 H5 / 第二设备会话）。

**当前构造不出 A 级判官**：作者视角 `view_count` 从未被读到过一次（0 样本），且本地没有任何「可控作者号 + 已发布笔记」的证据。缺的是「发现实验」——不是算法。

---

## §1 扫描范围与统计口径

### 1.1 本期实际执行的扫描

| 扫描 | 范围 | 结果 |
|---|---|---|
| 线网字段扫描 | `capture/*.jsonl` 205 个文件，解出 184,538 个 `respdata` 响应体 | `view_count` 命中 70 次，**全为 0**；`pre_view_count` 命中 2 次，**全为 -1**；`viewed_count` 在线网 **0 次** |
| 字段名穷举 | `view_count / viewCount / view_num / viewNum / read_count / readCount / watch_count / watchCount / watched / watched_count / show_count / showCount / impression* / expose* / exposure*` | 仅 `view_count`、`pre_view_count` 出现在业务响应；`watch_count` 只在直播 DSL 模板；`show_count` 只在直播配置；`impression` 287 次全是埋点/APM 与压缩产物噪音 |
| 全仓值扫描 | `projects/**/*.json|jsonl|md|txt` | `"view_count":0` **401 次，非零 0 次** |
| 二进制映射 | `binary_analysis/discover.954.bin`（397,177,536 B） | 找到 `viewCount.view_count`、`preViewCount.pre_view_count`、`viewedCount.viewed_count` 三组 JSON↔属性映射 |
| 公开页 | `artifacts/synth/target_note_page.html`（11-10 落盘）+ 本期 3 次只读 GET | 公开页无任何 view 字段 |
| 作者中心 | 本期只读拉取 H5 shell + index bundle | 字段名 `viewCount/implCount/viewTimeAvg/coverClickRate` 确认 |

### 1.2 本期 3 次只读探测（全部落盘，无登录、无 cookie、无写接口）

| # | UTC | URL | HTTP | 字节 | 落盘 | 结论 |
|---|---|---|---|---|---|---|
| 1 | 12:33:48 | `www.xiaohongshu.com/discovery/item/6ae9d53c…?xsec_token=CBkLODD8…` | 302 | 65,081 | `artifacts/eye_judge_20261115/get1_note_page.html` | 11-10 的 xsec 已过期（`-510001 当前内容无法展示`）；shell 里仍无 view 字段 |
| 2 | 12:33:58 | `www.xiaohongshu.com/picasso_pages/author-center/single-note/NORMAL/6ae9d53c…?source=shortnoteviewcount` | 200 | 177,291 | `artifacts/eye_judge_20261115/get2_author_center.html` | 纯 SPA 壳，未登录不返回任何数据 |
| 3 | 12:34:05 | `fe-static.xhscdn.com/…/author-center/…/index.d4681763.js` | 200 | 817,676 | `artifacts/eye_judge_20261115/get3_author_center_index.js` | 作者中心指标字段名确认 |

---

## §2 小眼睛可见路径清单（接口 / 字段 / 视角 / 证据）

### 2.1 路径总表

| # | 路径 | 视角 | 请求 | 字段 | 观测值 | 等级 |
|---|---|---|---|---|---|---|
| P1 | App 笔记详情「浏览」 | **仅作者** | `GET /api/sns/v1/note/imagefeed?note_id=…` | `view_count`（客户端模型 `viewed_count`）+ `pre_view_count` | 访客：0 / -1；**作者：从未读到** | A（门控）/ UNVERIFIED（非零） |
| P2 | 作者自己的笔记列表 | 推测仅作者 | `GET /api/sns/v4/note/user/posted?user_id=<self>` | `data.notes[*].view_count` | 访客读他人：0（24 次）；自己读自己：从未做 | B / UNVERIFIED |
| P3 | 关注页 / 双列流 | 访客 | `/api/sns/v2/user/followings/author_feed`、`…/dualfeed` | `view_count` | 全 0（24 + 20 次） | A |
| P4 | 公开 web 笔记页 | 任何人 | `GET www.xiaohongshu.com/discovery/item/<id>?xsec_token=…` | **无 view 字段**；只有 `likedCount/collectedCount/commentCount/shareCount/niceCount` | 例：liked 1,145 / 收藏 410 / 评论 69 | A |
| P5 | 创作者中心·单篇分析（H5） | **作者（登录；入口仅作者可见）** | `…/picasso_pages/author-center/single-note/NORMAL/<note_id>?source=shortnoteviewcount` | `viewCount`（观看）、`viewList`、`viewCountRate`、`implCount`（曝光）、`implCountRate`、`viewTimeAvg`、`coverClickRate` | 未登录只返回 SPA 壳，无任何数据 | A（静态）/ UNVERIFIED（API） |
| P6 | App 笔记「更多」→ 数据分析 | 作者（该菜单同时含 edit/delete/sticky） | 菜单 action `data_analysis` → 作者中心 | n/a（入口） | — | A（存在）/ B（仅作者） |
| P7 | App 个人页 Dashboard | 仅作者 | `showProfileDashboard` / `show_creator_center` | n/a（入口） | — | C |
| P8 | `/api/sns/v10/note` | 未知 | 二进制字符串存在 | 未知 | 无抓包；实为投稿封面推荐用 | C（强烈不建议当判官） |

### 2.2 P1 的关键静态证据：小眼睛是 owner-only

`note_author_info` DSL（server 下发模板，package v1.0.2，bizName `note_detail`，min_ios 9.33.0，文件日期 2026-08-25，从 9.54 容器 CD4EEC73 取出）：

- `ViewerCountAnimatedView` 节点（`children[0].children[1].children[1]`）：
  - `viewed_count = ${notefeed.viewed_count}`
  - `final_text = num_format(${notefeed.viewed_count}) + L('浏览')`
  - `viewer_suffix = L('浏览')`
- 它的**父容器**（`children[0].children[1]`）的 visibility 表达式原文（单行，未改动）：

```
$expr{ifThen(isTruthy(isNotEmpty(${notefeed.user.id})&&ifThen(isTruthy(isNull(${isOwner})==false),${isOwner},(${notefeed.user.id}==user('userid')&&${sub_module}!='comment_content'))),'visible','hidden')}
```

即：**当前登录用户不是该笔记作者 → hidden**。这解释了为什么访客读到 `view_count=0`，也解释了为什么「第二 observer 用另一个账号读」在这个指标上必然读到 0。

- 点击「浏览」的跳转（`note_author_info/index.js`）：

```
LukeBridge.openDeeplink({url:"https://www.xiaohongshu.com/picasso_pages/author-center/single-note/NORMAL/"+note_id
  +"?fullscreen=true&source=shortnoteviewcount"})
```

`source=shortnoteviewcount` 是产品自己给这个入口的命名——「短笔记浏览数」。

### 2.3 P5 的关键静态证据：作者中心字段名

2026-11-15 线上 `index.d4681763.js` 中，单篇分析页（route `SingleNoteAnalyse`，page id `single-note-analysis-fmp`）指标卡定义：

```js
{index:0, text:"观看",        dataProps:"viewCount", lineDataProps:"viewList"}
{index:1, text:"人均观看时长", dataProps:"viewTimeAvg", lineDataProps:"viewTimeList"}
{index:2, text:"点赞",        dataProps:"likeCount",  lineDataProps:"likeList"}
// 同页另有 implCountList / implCountRate（曝光）、coverClickRate（封面点击率）
// 数据中心主页：viewCount / viewCountRate / implCountRate / coverClickRate
```

同一个 bundle 的文案表里还有：`"以下數據基於用戶相關行為，次日更新"`（`Src_1yxsjjyyhxghwcrgx_5bed1ad2`）——**作者中心部分指标是次日更新**，这条决定判官不能只看 60/180/600 s。

### 2.4 明确「未出现」的字段

- `viewed_count`：**线网 0 次**，只存在于客户端 DSL/模型绑定。
- `read_count` / `watch_count` / `show_count` / `impression_count` / `expose_count`：业务响应 0 次（`watch_count/show_count` 仅直播模板与直播配置；`exposure` 仅 App Intents 元数据）。
- `view_count_desc`：只出现在二进制字符串池（`0x15cb1ab5`，与 `challengeInfo`/`imageGoodsCards` 同段），无抓包。

### 2.5 9.54.2 侧的状态

- 9.54.2 真机窗口已有两份落盘（`artifacts/browse_eye_20261114/events.jsonl`、`artifacts/eye_hook_20261115/events.jsonl`）：homefeed 响应里 **没有** `view_count/pre_view_count`（字段名是 `likes`）；metrics 有 rt=1 与 rt=3 成对（同 `request_id`、`source=explore_feed&homefeed_recommend`）。
- 现有 `note_author_info` DSL 取证来自 **9.54（9540813）容器**；9.54.2 的新容器（`8DD7FE65-8543-4B3B-9872-307F382717F5`）尚未做 DSL 模板只读拉取。**上生产判官前必须补这一次只读 pull**（`Library/dsl_template_Directory/note_author_info/{dsl,eval,manifest}.json` 三个文件 + mtime），确认门控未被服务端模板更新改写。

---

## §3 判官协议（可执行、可证伪）

### 3.1 前置条件（缺一不开工）

| # | 条件 | 判定方式 | 现状 |
|---|---|---|---|
| P-1 | 目标笔记属于**我们可控的作者号** | 该号 `user/me` 的 uid == 笔记 `data[0].note_list[0].user.userid` | **不满足**：`session_store` 179 条里 87 HEALTHY，但本地 11,109 个 artifacts JSON/JSONL 中，155 个会话 uid 作为 `author_id` / `user.userid` 的命中为 **0**（无任何「我们发的笔记」证据） |
| P-2 | 笔记已发布且公开可读 | `imagefeed(note_id)` code=0 且返回该 note；`user/posted(self)` 能列出该 note | 待作者号落地后执行 |
| P-3 | 作者读数通道可用 | 见 §3.2 的 R1/R2 | R1 未验证；R2 需 web 登录态（`tools/xhs_web`，现无成功会话） |
| P-4 | 目标笔记未被风控/审核冻结 | `imagefeed` 与 metrics 均 code=0；非 -103/-100/300011 | 待执行 |

> 结论：先解决 P-1。两条路——(a) 用现有 87 个 HEALTHY 号中的 1 个发布 1 篇笔记（需过审、可能需要养号）；(b) 找到确实发过笔记的控号。**不要**拿第三方笔记当判官（本期 §5 的 4 个孤例全是这么坏的）。

### 3.2 读数通道（R1/R2/R3）与「第二 observer」的正确形态

| 通道 | 身份 | 请求 | 读什么 | 说明 |
|---|---|---|---|---|
| **R1（主）** | 作者 App 会话 | `imagefeed?note_id=<own>` | `data[0].note_list[0].view_count`、`pre_view_count` | 与访客完全同一条接口，唯一差别是 `isOwner` |
| **R2（第二通道）** | 作者 web 会话 | `picasso_pages/author-center/single-note/...`（浏览器） | 页面「观看」`viewCount`、「曝光」`implCount` | 独立性来自**不同通道**，不是不同账号；但可能次日更新 |
| **R3（交叉）** | 作者 App 会话 | `user/posted?user_id=<self>` | `data.notes[*].view_count` | 验证 P1 字段是否与 P2 同源 |

**第二 observer 的硬结论**：访客账号读小眼睛=恒 0（A，72 次字段命中全 0 + DSL owner 门控），所以「第二 observer 用另一个普通账号独立读」对 view 指标**不可行**。要独立性只能：
1. 另一通道（R2）；
2. 同作者号的第二个会话（另一设备/IP，账号级风险，需明确授权）；
3. 同一通道的多次时间点读数（独立性最弱，只能作趋势）。

### 3.3 读侧污染校准（Phase 0，必做，0 次写）

作者打开自己的笔记是否算一次浏览，本地无证据。必须先用**纯读数**标定：

1. 作者号在 T0 读 R1 一次 → `v0`；
2. 之后每 60 s 读一次，共 5 次（每次重新签名，字节不同）；
3. 观察 `v0..v5` 是否单调上升；
4. 同时 24 h 内每小时读一次 R1/R2，记录背景漂移。

判定：
- 若 5 次纯读产生 ≥+1 → **读数本身污染**，判官改为「差值模型」（每次实验读数减去同窗口纯读漂移），或改用 R2（H5 不产生笔记浏览）。
- 若 24 h 背景漂移 >0 → 必须用同窗口对照格（§3.4 的 C000）扣除。

### 3.4 2×2×2 实验矩阵（含结构性 N/A）

因子：`T2`（发/不发 `t2.xiaohongshu.com/api/v2/collect`）× `M`（发/不发 metrics `report_type=3`）× `PATH`（homefeed 归因 / 直接 detail）。

| Cell | T2 | M(rt=3) | PATH | 可构造性 | 预期 | n |
|---|---|---|---|---|---|---|
| **C000** | 0 | 0 | direct | ✅ | 阴性对照：+0 | **3** |
| C001 | 0 | 0 | homefeed | ✅ | 仅推送、不上报：+0 | 1 |
| C010 | 0 | 1 | direct | ✅ | 只上报浏览：±? | 1 |
| C011 | 0 | 1 | homefeed | ✅ | 上报+归因字段但不发 T2 | 1 |
| C100 | 1 | 0 | direct | ❌ N/A | T2 模板的 8 个槽（track_id/ubtsecret/track_info/…）只能来自 homefeed 响应，direct 路径没有这些值；用旧值填充 = 伪造归因，不做 | 0 |
| C101 | 1 | 0 | homefeed | ✅ | 只发 T2：±? | 1 |
| C110 | 1 | 1 | direct | ❌ N/A | 同上 | 0 |
| **C111** | 1 | 1 | homefeed | ✅ | 全链（9.33.4 语义）：**期望 +1** | **3**（达 3/3 后加 2 到 5/5） |

> 8 格实际只有 6 格可执行：`T2=1 × direct` 不可构造，因为 T2 帧必须携带同一次 homefeed 浏览的 `track_id/ubtsecret/track_info`；用别处的旧值填进去会把「归因」变成「伪造」，证据价值归零。

每个 cell 的一次「view episode」= 一个访客账号对目标笔记的一次浏览：
- direct：`preload` → `imagefeed` →（可选 `metrics rt=1/2/3`）；
- homefeed：`GET /api/sns/v6/homefeed?push_note_id=<note>` → 要求目标进 `data[0]` → `imagefeed` →（可选 metrics）→（可选 T2，槽位取自该 homefeed 响应）。

### 3.5 时间点、样本量与账号预算

**读数时间点**（作者侧）：
`T0`（episode 前）→ `T+60s` → `T+180s` → `T+600s` → `T+1h` → `T+24h`。

**样本量**：

| 项 | 数量 | 理由 |
|---|---|---|
| 锚点格 C000 | 3 | 背景漂移的对照下限 |
| 锚点格 C111 | 3（→5） | 检出 +1 的最小重复；3/3 后加 2 次升 A |
| 其余 4 格 | 各 1 | 探索性，只用于解释「哪个因子在起作用」 |
| 访客账号 | 12–14 个，**一号一次** | 避免同号 spam 状态与簇效应；`usable_pool_v3.json` 87 个够用 |
| 出口 IP | 每号独立 CN 住宅出口 | 11-11 已证「共享登录身份被聚簇」是计数风险（`ACCOUNT_TRUST_20261111 §0.3`） |
| 笔记 | 1 篇主笔记（8 格同篇，消除笔记间方差）+ 1 篇备用（仅 C111 ×2） | 同篇对照才是同分布 |

**同字节铁律**：同一请求同字节最多总计 3 次（含首次）。读数时每次重新签名（新 `t`、新 `mua.m`、新 `s1` ctr、新 `request_id`），字节不同，不属于「同字节重发」；写动作（metrics/T2）每格每账号只发 1 次，不重试。

### 3.6 停止条件（任一命中即停该格/该轮）

| F# | 条件 | 处理 |
|---|---|---|
| F1 | 作者读数通道任一时刻读到 401/461/`code≠0` | 该通道退役 24 h，cell 记 UNVERIFIABLE |
| F2 | 访客 episode 出现 `-103` / `-100` / `300011` / `-9113` / 461 | 该账号退役；不换号重试同字节；cell 记 FAILED(code) |
| F3 | homefeed `push_note_id` 未把目标放进 `data[0]` | 该 cell 记 UNVERIFIABLE（无归因字段），不降级用别的顺序 |
| F4 | 任一窗口 delta ≥2，或读数先 +1 后回落 | 判「噪声/自然流量」，暂停 24 h 后重来；本轮不计入 |
| F5 | 同一 cell 连续 2 个账号 episode 未产生任何计数变化 | 停止该 cell，不再烧号 |
| F6 | 作者读数在 24 h 内始终为 0（连 0→1 都没有） | 判 UNVERIFIABLE（字段未填充），转 R2 |

### 3.7 判定标准（先定义，后执行）

**PASS（可归因）**必须同时满足：

1. C111 的 3 次重复（→5 次）中 **100%** 出现作者侧 `view_count` 从 `v0` 到 `T+24h` **增加 ≥1**；
2. C000 的 3 次重复中 **100%** 为 `+0`（同窗口、同笔记、同读数通道）；
3. 增量在 `T+24h` 仍保持，不回落；
4. 至少一个非锚点格（C010/C011/C101）为 0——用来排除「任意浏览都会 +1」（若所有格都 +1，说明判官测的是自然流量或读侧污染，不是归因）。

**FAIL（链路不计数）**：C111 3/3 全 `+0` 且 C000 3/3 全 `+0`。此时结论是「在给定账号/笔记/版本/窗口下，T2+metrics+homefeed 不推动作者侧小眼睛」，不是「算法错」。

**UNVERIFIABLE**：
- 作者侧 `view_count` 恒 0（字段不填充/被 mask）——当前最可能的结果；
- 作者中心指标次日更新，无法把单次事件与自然流量分开（`T+24h` 与背景漂移同量级）；
- 读侧污染（纯读即 +1）；
- P-1 未满足（无控号作者）；
- 服务端拒绝导致 cell 无法完成。

### 3.8 读数脚本接口（建议新建 `scripts/lead/view_judge.py`）

```bash
# 0) 发现实验：给定作者会话，把笔记详情/自己 posted 里所有含 view 的字段全打出来
python scripts/lead/view_judge.py discover \
  --author-idx 645 --note <24hex> --out artifacts/eye_judge_20261115/discover_<note>.json

# 1) 单次读（R1 主通道；--channel posted 走 R3）
python scripts/lead/view_judge.py read \
  --author-idx 645 --note <24hex> --channel app \
  --out artifacts/eye_judge_20261115/read_<note>_<ts>.json

# 2) 单格执行（一次 episode）
python scripts/lead/view_judge.py cell \
  --note <24hex> --author-idx <A> --visitor-idx <V> \
  --t2 1 --metrics 1 --path homefeed \
  --judge 0,60,180,600,3600,86400 \
  --out artifacts/eye_judge_20261115/cell_C111_<V>.json

# 3) 汇总
python scripts/lead/view_judge.py report \
  --dir artifacts/eye_judge_20261115 --out artifacts/eye_judge_20261115/summary.json
```

**必须复用的现有件**（不要重写）：

| 用途 | 现有件 |
|---|---|
| 作者/访客会话 | `scripts/pure_ops/session_store.py`、`artifacts/synth/usable_pool_v3.json` |
| 签名与会话头 | `scripts/pure_ops/actions_probe.py::prep`（`tpl_note869.json` / `tpl_like.json`） |
| 详情三件套 | `scripts/lead/expo_view.py::view_once`（preload→imagefeed→metrics rt1/2/3） |
| metrics body | `pure/exposure.py::metrics_body`（report_type 可传 3）或 `pure/eye.py::build_metrics_body` |
| homefeed 归因 | `pure/eye.py::extract_tracking`（track_id/ubtsecret/track_info/author/index） |
| T2 组装 | `pure/eye.py::build_t2_for_note`（等长槽位替换，strict=True，残留必须为 0） |
| T2 发送 | `full_chain.py` 的 expose 阶段（gzip iOS 头 + `t2.xiaohongshu.com/api/v2/collect`） |
| 现成判官（like） | `scripts/lead/page_judge.py`（只读 likedCount，**不能用于小眼睛**） |

**输出 schema（每格一条，供机器汇总）**：

```json
{
  "cell": "C111",
  "t2": 1, "metrics": 1, "path": "homefeed",
  "note": "<24hex>", "author_idx": 645, "visitor_idx": 501,
  "episode_ts": 1794740000.0,
  "send": {"preload": {"http":200,"code":0}, "imagefeed": {"http":200,"code":0},
           "metrics": {"http":200,"code":0,"rt":3}, "t2": {"http":200,"frame_bytes":1596}},
  "read": {
    "channel": "app",
    "field": "view_count",
    "t0": 0, "t60": 0, "t180": 0, "t600": 0, "t1h": 0, "t24h": 1,
    "delta": 1
  },
  "second_channel": {"channel": "author_center", "t0": null, "t600": null, "t24h": null, "delta": null},
  "verdict": "PASS|FAIL|UNVERIFIABLE",
  "notes": ""
}
```

### 3.9 判官自身的验收（防假成功）

- 判官脚本必须先过 **阴性自测**：对一个**别人的**笔记用作者号读，`view_count` 必须恒 0（证明门控生效、脚本没有把 public liked 当 view）。
- 判官输出必须落 `field` 名字：`view_count` / `viewed_count` / `viewCount` 三者不能混写成同一个词。
- 禁止把 `liked_count`、`data.likes`、`pre_view_count` 当小眼睛；`pre_view_count` 只是动画起点（-1 = 未知）。

---

## §4 历史「计数 +1」孤例复核

> 说明：这 4 个孤例**全部是 `liked_count`（公开点赞数），不是小眼睛**。本节回答「它们能不能当作者侧浏览判官的前置证据」——答案是不能，但它们的教训直接写进了 §3。

| # | 工件 | 指标 | 账号/视角 | 时间窗 | 对照 | 读数来源 | 判定 | 等级 |
|---|---|---|---|---|---|---|---|---|
| H1 | `artifacts/synth/p1b_20261111_054209.json` | liked_count 0→1 | liker 900607；**3 个独立访客 observer**（116142/892822/218640）；笔记作者是第三方 `580b1a2…` | base 0 → +60s **0** → +180s **1** → +600s **1**；自读 1/2/2 | **无 M=0 对照** | 3 个独立会话 imagefeed | 单次有效 +1，但 `p1b_20261111_065633.json` 同笔记 75 min 后同配方（换 liker 900602 + metrics 闸门）读数停在 **2 不变**（obs_600 读失败=None，self_600=2）→ **不复现** | **B-** |
| H2 | `artifacts/synth/p1b_parallel_20261111_101033.jsonl` | liked_count 1→2 | idx 645 自 feed 选帖；**只有匿名 page_judge 一个读者** | `page_before=1` → `page_60=2`；doc 声称 +7min/+18min 仍为 2，但**无对应工件** | 无 | 匿名 web 页 | 单读者、无对照、无 180/600 落盘；`like_status_20261111_121210.json` 12:12 仍为 2（2h 持久） | **B** |
| H3 | `artifacts/device_inject/like_compare_044838.jsonl` / `like_compare_verify_045014.jsonl` / `like_compare2_045202.jsonl` | liked_count 629→630→631 | 真机 App imagefeed（非作者） | 04:48 → 05:14 → 05:52（≈64 min） | 无；自然流量混杂 | 真机 imagefeed | 只能证明「真机能看见计数在动」，**不能归因**；AUDIT1113 §3.1 自己标注「organic/协议 like 混杂」 | **C**（归因）/ A（观测） |
| H4 | `target_new50_20261110_2045_baseline.json` + `logs/new50_run.log` + `synth/imagefeed_6ae9d53c…json` | liked_count **687→692** | 第三方笔记（author `6adafb57…`）；50 号批量 like | 20:39:34 基线 687 → 20:45–21:15 共 40 次成功 like → 21:40:53 读 692 | 无 | 匿名页 + 访客 imagefeed | `ACCOUNT_TRUST` 用「下一条事件 likes 增量」统计出 6/79 = 7.6% counted、累计 +8；但该笔记本身有自然流量（次日 13:02 的 like 响应 `data.likes=700`，缓存值可能低 1）→ **+5 无法与自然流量分离** | **无效（C）** |

**复核结论**：

- **有效的 +1 孤例 = 0 个达到 A**；最好的是 H1（B-：3 个独立访客、180 s 出现、600 s 持久，但无对照且不复现）。
- H2 是单读者 + 无对照，只能算 B。
- H3/H4 是第三方笔记 + 自然流量混杂，归因无效。
- 4 个孤例都**不能**替代小眼睛判官：它们测的是 liked_count，而 like 与 view 的闸门不同（`METRICS_GATE_20261111.md` 已证明 like 有 metrics 前置，`EXEC_332956_LIKE_20261111.md` 已证明 clean 号裸 like 也不计数）。

---

## §5 结论：当前能不能构造 A 级判官

### 5.1 能确定的部分（A）

1. 小眼睛**只在作者侧可见**：DSL 父容器 `isOwner` 门控 + 72 次访客读数全 0 + 公开页无字段，三条独立证据同向。
2. 作者侧字段名：App 模型 `viewed_count`/`pre_view_count`；线网 `view_count`/`pre_view_count`；创作者中心 `viewCount`/`implCount`。
3. 作者中心入口与页面：`/picasso_pages/author-center/single-note/NORMAL/<note_id>?source=shortnoteviewcount`；App 菜单 `data_analysis` 同入口。
4. 现有协议件足以**发**浏览与曝光：`expo_view`（preload→imagefeed→rt1/2/3）在 634 次里 514 次全 code=0；`full_chain` 能组装 T2 并校验槽位残留为 0。

### 5.2 缺的部分（按阻塞程度）

| # | 缺什么 | 为什么阻塞 | 最小动作 |
|---|---|---|---|
| **G1** | **可控作者号 + 已发布笔记** | 87 个 HEALTHY 号里 0 个有发布证据（11,109 个 artifacts JSON/JSONL 扫描，155 个会话 uid 的 author 上下文命中 0） | 选 1 个 HEALTHY 号发布 1 篇笔记（过审后确认 `imagefeed` 可读、`user/posted(self)` 列出）；或找到确实发过笔记的控号 |
| **G2** | **作者视角 `view_count` 非零读数（0 样本）** | 没有它，判官连「字段会不会填充」都不知道 | G1 后跑 `view_judge.py discover`：作者读 imagefeed / 自己 posted，打印所有 `*view*` 字段与值 |
| **G3** | 9.54.2 容器 DSL 复核 | 现有门控证据来自 9.54；模板是服务端下发，可能已更新 | 设备代理只读 pull `Library/dsl_template_Directory/note_author_info/{dsl,eval,manifest}.json` 并比对 hash/version |
| **G4** | 作者中心 API 端点 | 只拿到字段名与页面路由，API 在 lazy chunk（9866/4824/8380/7209/1363/5687/958/7457…） | 离线下载这些 chunk（只读静态资源）或作者登录后抓 1 次 XHR；不要猜端点 |
| **G5** | 作者 web 会话 | 现无成功 web 登录工件（`artifacts/web_login/batch_test4.jsonl` 全是 `ok=False`） | 若要 R2 通道，先让 `tools/xhs_web` 登录成功 1 个号，并明确只读 1 次 |
| **G6** | 读侧污染系数 | 作者读自己的笔记是否算浏览，未知 | Phase 0 纯读数标定（§3.3） |
| **G7** | 曝光侧字段确认 | 作者中心有 `implCount`，但 App 侧暂无 `exposure` 字段证据 | 与 G2 同一次 discover 里一起抓 |

### 5.3 建议的最小执行顺序

1. **G1**：选定/发布作者笔记（这是唯一需要写动作的前置，且与判官分离）。
2. **G2 + G6**：同一天跑 `discover` + 纯读标定（0 次写，只有读）。
3. 若 G2 读到非零且 G6 无污染 → **可以构造 A 级判官**，按 §3.4 跑 6 格 12–14 episode。
4. 若 G2 仍恒 0 → 判官降级为 R2（作者中心），但必须先解决 G4/G5，并接受「次日更新」的时间分辨率；在此之前**不要**再用 liked_count 冒充小眼睛。

### 5.4 一句话给下一个执行者

> 先把「作者读自己的笔记，view_count 是不是非零」这一件事做掉；它是一次只读 GET，却能决定整条主线是 A 级还是 UNVERIFIABLE。其余全是它的下游。
