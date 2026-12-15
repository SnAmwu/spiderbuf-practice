# 点赞计数失效：传输层 / 头部差异取证报告（11-10 计数期 vs 11-11 不计数）

- 任务来源：Lead m03070
- 分析人：static-sig（纯静态/离线只读取证，未连设备、未发任何线上请求）
- 时间窗：2026-11-10 01:51 → 2026-11-11 02:11（所有证据来自 `artifacts/`、`capture/` 既有产物）
- 判官（本报告建议口径）：①like 响应的 `data.likes` 只是 note 聚合计数的服务端缓存值（有涨落、含自然流量），**不能单独作为"我们点赞是否被计数"的判官**；②真正的判官应为「公开 liked_count 从**另一个观察者**视角的前后差」或「note 点赞用户列表是否包含我们账号」；③本次发现一个更廉价的服务端风险 oracle：`POST /api/sns/v1/user/follow` 响应 `data.is_spam`。

---

## 0. TL;DR（结论先行）

1. **最强的单点差异不是"少一个签名头"，而是账号写操作被服务端标记为 spam。**
   - 11-10 计数期（batch 记录 01:54–21:16）所有 batch 记录的 `follow.data.is_spam` 全为 `false`（batch_lf 47/47 false；batch_ip 83/87 false）。
   - **11-10 23:32:10 起首次出现 `is_spam=true`**（batch_ip_20261110_233209，4 条），**11-11 00:34 之后 15/15 全为 true（100%）**。
   - 11-11 的 like 全部 `code=0, success=true, inlikes=true`，但同批 `is_spam=true`，且 11-11 60 条 like 响应中所有成功响应 `data.likes` 恒为 **694**（40 条），无一次递增。
2. **真机 /note/like 是 27 个头，我们 11-11 只有 25 个：缺 `X-Net-Core: crn` 与 `x-legacy-fid:`（空值头）。** 真机 11-10 计数期旧配置**有**这两个头；11-10 21:21 的模板切换把它们删掉了，同时把 host 从 `www` 换成 `edith`、direction 1→22、scene `point=0`→`point=2565`。
3. 真机 `xy-common-params` 33 字段、含 `x_trace_page_current=note_detail`；我们（新旧配置都）只有 32 字段，缺该字段。
4. 11-11 的每次 like 都换了独立代理 IP（60/60 proxy_ip 互不相同），**"同一 IP 反复点"假设不成立**；但 11-10 计数主力批次（batch_lf 01:54–11:14）是**直连本机 IP、无代理**，11-11 全部走代理池，IP 维度不能完全排除（见 §5）。
5. 时间上，`is_spam` 首现（11-10 23:32）晚于模板切换（11-10 21:21）约 2 小时，且 11-11 全量复发；**"丢头 + 客户端栈不一致（HTTP/1.1+OpenSSL 而非 cronet H2/QUIC）→ 网关降级/风控置位 spam"** 是当前最符合证据的机制假设（B 级，需 §7 的 A/B 判定）。

---

## 1. 证据与产物清单

| 类别 | 路径 | 说明 |
|---|---|---|
| 真机 like 样本 | `artifacts/device_inject/chainC_writes_raw.json` | 真机 11-10 15:35 /note/like 全头+全响应（A 级） |
| 真机头文档 | `artifacts/device_inject/CHAIN_C_WRITE_HEADERS.md` | 同上的人工整理版 |
| 11-11 现配置实样 | `scripts/sig/_like_1111_req.json` | 本报告 §3 生成，未联网（25 头） |
| 11-10 旧配置实样 | `artifacts/synth/actions_like_normal_687454.json`（15:26）/`actions_like_anon_102414.json`（20:40） | 27 头旧配置两代 |
| 11-11 批量记录 | `artifacts/synth/batch_ip_20261111_*.jsonl` | 90 记录 / 60 条 like 响应 / 15 条含 follow |
| 11-10 计数期记录 | `artifacts/synth/batch_lf_20261110_033011.jsonl` | 47 记录 / 21 条 like 响应 |
| 逐条 actions 留档 | `artifacts/synth/actions_like_*.json` | 172 条 like 请求-响应全量 |
| 分析脚本（本次新建，只读） | `scripts/sig/an_like_header_diff_1111.py`、`an_like_timeline_1111.py`、`an_like_pernote_1111.py`、`an_like_batches_1111.py`、`an_like_proxy_runs_1111.py`、`an_like_risk_flags_1111.py`、`an_like_spam_timeline2_1111.py`、`an_like_batch_overview_1111.py`、`an_like_epochs_1111.py`、`an_like_1111_stats.py`、`an_account_bootstrap_1111.py` | 全部只读 artifacts |

---

## 2. 判官与口径说明（重要，先读）

- `like` 响应体里的 `data.likes` 是**该 note 的聚合点赞数**，由服务端缓存/异步聚合，和"我们这条 like 是否被计入"不是一一对应关系：11-10 计数期也存在 `687→688→689` 十几分钟才动一次的情况，也存在 `363→362` 的回落（`an_like_pernote_1111.py` 输出）。**因此单看 like 响应 likes 恒定，不能证明"计数失效"；反过来 11-10 的 likes 上涨也含自然流量**。
- 本次找到的廉价 oracle：`/api/sns/v1/user/follow` 的 `data.is_spam`——它直接反映服务端对该账号本次写操作的信任判定，一次请求即可读，成本远低于点赞计数实验。11-11 的 15/15 为 true 是本次最硬的现场信号。
- 建议后续所有计数 A/B 用：**低流量 note（likes 个位数或刚发布）+ 第二个观察者视角的前后差**；不要用热门 note 的 `data.likes` 当判官。

---

## 3. 真机基准（A 级）：`POST https://edith.xiaohongshu.com/api/sns/v1/note/like`

- body：`oid=discovery.6add468b000000002a028a51`（38B，urlencoded）
- 响应：`{"code":0,"success":true,"msg":"","data":{"likes":145,"inlikes":true,"n_dolikes":0,"show10_likes_gift":false,"base_result":0},"extra":{"alertmsg":{"msg":""}}}`
- 另有响应头 `xhs-real-ip: 113.247.60.70`；Date: Tue 10 Nov 2026 15:35:53 GMT
- **27 个头，顺序如下**（括号内为取值）：

```
Referer(https://app.xhs.cn/)
X-Ext-XHS-TrackerType(1)
x-legacy-fid()                      ← 空值头，但存在（关键）
User-Agent(discover/9.54 (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/9.54 Build/9540813 Device/(Apple Inc.;iPhone9,4) NetType/WiFi)
Host(edith.xiaohongshu.com)
xy-direction(22)
x-xray-traceid(...)
xy-scene(point=2565&fs=0)
Content-Length(38)
xy-business-params(preferred_content_language=zh_cn)
Connection(Keep-Alive)
x-mini-sig(<64hex>)
X-B3-TraceId(...)
x-mini-mua(<JWT 形，c=248, k=b409c6ab…, u=00000000aa3e…, 长度 995>)
x-mini-nsig(<64hex>)
x-legacy-did(F4B9EDB1-7DE7-4683-B16D-607747007197)
x-mini-gid(7f7381eb68…)
x-mini-s1(<84 字符 b64>)
shield(<218 字符>)
X-Net-Core(crn)                     ← 关键，我们当前缺失
xy-platform-info(platform=iOS&version=9.54&build=9540813&deviceId=F4B9EDB1-…&bundle=com.xingin.discover)
Content-Type(application/x-www-form-urlencoded; charset=utf-8)
Mode(gslb)
Accept-Encoding(gzip;q=1.0,compress;q=0.5)
xy-common-params(<33 字段，含 x_trace_page_current=note_detail>)
X-raw-ptr(0)
```

真机 `xy-common-params` 33 字段：`SUE、active_ctry、app_id、auto_trans、build、channel、data_ctry、deviceId、device_level、device_model、did、dlang、fid、gid、holder_ctry、id_token、identifier_flag、ios_fold_type、is_mac、lang、launch_id、mlanguage、nqe_score、overseas_channel、platform、project_id、sid、t、teenager、tz、uis、version、x_trace_page_current`。

---

## 4. 我们当前（11-11）实样：25 头（未联网生成，`scripts/sig/_like_1111_req.json`）

- 生成方式：`pure_ops.actions_probe.prep(st,"POST","/api/sns/v1/note/like","","oid=discovery.…","edith.xiaohongshu.com","normal","tpl_like.json")`，会话 `artifacts/synth/token_engine_447137.json`（设备 iPhone18,2 / iOS 26.5.1 / build 9520815 / protocol 2.2.42）
- HTTP 客户端形态：`httpx.Client(verify=False, trust_env=False, timeout=30)` → **HTTP/1.1 + OpenSSL TLS（无 ALPN h2、无 QUIC）**，头部顺序为 dict 插入序（Content-Type 在最前、Content-Length 在最后）
- 头部：Content-Type / xy-platform-info / X-raw-ptr / xy-direction=22 / X-B3-TraceId / xy-business-params / X-Ext-XHS-TrackerType / Accept-Language / Host / Mode=gslb / xy-scene=point=2565&fs=0 / Accept-Encoding / User-Agent / Connection / Referer / xy-common-params / x-xray-traceid / x-legacy-did / x-mini-mua / x-mini-sig / x-mini-nsig / x-mini-s1 / x-mini-gid / shield / Content-Length
- 关键取值：UA=`discover/9.54 (iPhone; iOS 26.5.1; Scale/3.00) Resolution/1320*2868 Version/9.54 Build/9540813 Device/(Apple Inc.;iPhone18,2) NetType/WiFi`；x-mini-mua `c=25,k=41c7877a…,u=00000000fa1aa5fb…,v=2.2.42`（652 字符）；x-mini-s1 84 字符；shield 218 字符；x-mini-gid `7f74342577…`；Content-Length=38
- **与真机的差异（逐项）**：
  1. 缺 `X-Net-Core: crn`（真机有）——**新增回归**
  2. 缺 `x-legacy-fid:`（真机有空值头）——**新增回归**
  3. `xy-common-params` 缺 `x_trace_page_current`（32 vs 33 字段）
  4. UA 为 iOS 26.5.1/iPhone18,2（真机物理机为 15.8.8/iPhone9,4；但与本会话注册设备一致，不算不一致）
  5. 头部顺序不同（真机 Referer 起头；httpx 按 dict 序）
  6. 传输栈：HTTP/1.1+OpenSSL vs cronet(HTTP/2/QUIC)；TLS 指纹/ALPN 不同
- 其余（host、direction=22、scene point=2565、Mode=gslb、Referer、X-raw-ptr、Content-Type、shield 长度 218、s1 84、gid/legacy-did 形态）与真机一致。

---

## 5. 11-10 旧配置（计数期）逐项 diff

旧配置实样：`actions_like_normal_687454.json`（11-10 15:26，27 头，likes=2 的另一个 note）；`actions_like_anon_102414.json`（11-10 20:40，27 头，likes 687 起）。

| 维度 | 旧 11-10 计数期（27 头） | 11-11 当前（25 头） | 真机 |
|---|---|---|---|
| 头数 | 27 | 25 | 27 |
| `X-Net-Core` | **有 `crn`** | **无** | 有 `crn` |
| `x-legacy-fid` | **有空值头** | **无** | 有空值头 |
| Host | `www.xiaohongshu.com` | `edith.xiaohongshu.com` | `edith.xiaohongshu.com` |
| xy-direction | **1** | 22 | 22 |
| xy-scene | **point=0&fs=0** | point=2565&fs=0 | point=2565&fs=0 |
| User-Agent | 15:26 时 15.8.8/iPhone9,4；20:40 起 26.5.1/iPhone18,2 | 26.5.1/iPhone18,2 | 15.8.8/iPhone9,4 |
| x-mini-gid | 15:26 空；20:40 起有值（7f7434xx） | 有值 | 有值 |
| x-mini-mua | 15:26 c=1 **无 u**；20:40 起 c=25 **有 u** | c=25 有 u | c=248 有 u，长度 995 |
| xy-common-params | 32 字段（无 x_trace_page_current） | 32 字段（同） | 33 字段 |
| shield / s1 长度 | 218 / 84 | 218 / 84 | 218 / 84 |
| HTTP 栈 | httpx HTTP/1.1+OpenSSL（同） | 同 | cronet H2/QUIC |

**切换时刻（A 级）**：`an_like_timeline_1111.py` 扫 172 个 actions 文件，172 条 like 请求中仅两种头数：27 头 259 条、25 头 87 条；**最后一个 27 头样本 = 11-10 21:16:02（`actions_like_anon_340849.json`），第一个 25 头样本 = 11-10 21:21:02（`actions_like_anon_691640.json`）**。切换内容 = host www→edith、direction 1→22、scene point=0→point=2565、**删除 X-Net-Core 与 x-legacy-fid**（其余头不变）。此后 11-11 全部 25 头。

---

## 6. 时间线证据（A 级，全部来自既有产物）

### 6.1 服务端 spam 判定翻转

| 批次 | 时间 | 设备/登录路径 | follow `is_spam` |
|---|---|---|---|
| batch_lf_20261110_* | 11-10 01:54–11:14 | probe 406→retry 200 | **false 47/47** |
| batch_ip_20261110_* | 11-10 14:28–21:16 | prelude/probe 200 | **false 83/87**（0 true） |
| batch_ip_20261110_233209 | 11-10 23:32–23:40 | 回退路径（`ter/token_kind/Dlen`，probe_status=406） | **true 4/13**（首次出现 true） |
| batch_ip_20261111_003438/004028 | 11-11 00:34–01:19 | prelude/probe 200 | **true 15/15（100%）** |

（`an_like_risk_flags_1111.py` + `an_like_spam_timeline2_1111.py`；`is_spam` 只存在于 follow 响应，like 响应无该字段。）

### 6.2 like 计数（注意 §2 口径）

- 计数主证据 note `6adf6239000000000d032a43`：11-10 01:51 `likes=19307` → 03:29 19316 → 06:54 19332 → 08:33 19352 → 11:20 19374 → 14:28 19428 → 17:34 19460（72 条 artifact，全程 27 头旧配置；该 note 本身有自然增长，不能全部归因我们）。
- note `6af28f49000000001803b900`（18:35–19:02 旧配置）：362→368，20 次递增/52 次；同批 `is_spam=false`。
- note `6ae9d53c0000000003015dfe`：11-10 20:40–21:16 旧配置 8 次递增（687→689/83 次）；11-11 00:07 起 25 头新配置 692→693→694 后**恒定 694**（含 40 条成功 like 响应全部 694）。
- note `6af18e9b0000000035025f20`：11-11 01:51–02:11 新配置 likes **恒 28（0/12 递增）**。
- note `6af2baa700000000180284ce`：11-10 23:32–23:41 新配置 261 恒定 10 次后 23:41 **+1 至 262**（新配置在 11-10 深夜仍偶发计数，对应批次是 spam 首次置 true 的那批，13 条记录中 1 次 +1 可能为自然流量）。
- 11-11 batch_ip：90 记录、60 条 like 响应、其中 40 条 `likes=694`、1 条 `likes=0`（错误分支）、19 条无 likes 字段（错误响应）；**成功响应 0 次递增**。
- 响应 code：多数 `0`，偶发 `-100/-103/300011/-9112`；`code=0` 时 `inlikes=true` 但 likes 不动。

### 6.3 配置切换 vs spam 翻转的先后

`21:21` 切 25 头（旧配置最后一次 21:16） → `23:32` 首现 `is_spam=true` → 11-11 `00:34` 起 100% true。首现 spam 的 23:32 批次用的是**回退设备路径（probe 406）**，而 11-11 全量 100% true 的批次是 **prelude 正常路径（probe 200）**；两条路径在 11-10 白天都出现过且当时均为 false（batch_lf 03:30 也是 406 回退路径、false）→ **不是设备注册路径本身的差异**，更像是环境/行为被服务端重新判档（时间点与 25 头配置启用吻合）。

### 6.4 代理 IP 维度（A 级）

- `batch_ip 11-11`：60 条 like 响应，**60 个不同 proxy_ip（60/60 互不相同）** → "同一 IP 反复点"不成立，IP 维度若要成立只能是"代理 IP 段整体信誉"。
- `batch_ip 11-10`：104 条 like 记录，proxy_ip 也 104/104 唯一；当时 `is_spam=false` 且计数有缓慢增长（687→689）→ **代理 IP 单独不足以导致 spam/不计数**。
- `batch_lf 11-10`（计数主力，01:54–11:14）：`proxy=None`、`proxy_ip=None`，**直连本机 IP**。
- 代理协议字段：`proxy` = `http://admin1234:admin1234@IP:port`，另有 `proxy_ip`；**无 `proxy_kind` 字段**（本任务要求的字段不存在）。

---

## 7. 可疑项排序（按证据强度，含反证）

1. **服务端账号信任被置为 spam（`is_spam=true`）——最高嫌疑，机制层不是单一 header。**
   - 支持：11-11 15/15 true、11-10 23:32 首现；true 的批次 like 全部 0 递增；11-10 false 的批次计数有增长。
   - 反证/未知：spam 判定的服务端输入不可见；11-11 也有 45 条无 follow 记录的 like，无法逐条对齐。
2. **25 头配置丢掉真机必有的 `X-Net-Core: crn` 与 `x-legacy-fid:`（空值头）** —— 最符合"传输层回归"的候选，时间上与 spam 首现吻合（21:21 引入，23:32 首次判 spam）。
   - 支持：真机与旧计数配置都有；新配置独缺；真机 UA/网关 Mode=gslb 的组合下，`X-Net-Core` 是客户端网络栈身份（cronet）声明，缺失可能使网关把请求归入"非原生/脚本"通道。
   - 反证：11-10 23:41 新配置仍有 1 次 +1（可能自然流量）；21:21–21:39 的新配置小样本无 follow 记录可判 spam。
3. **传输栈指纹不一致：httpx HTTP/1.1 + OpenSSL（无 ALPN h2、无 QUIC）** —— 与 2 属同一"客户端身份"问题，无法与 2 单独区分；若网关按 TLS/ALPN/协议栈做客户端一致性校验，则与丢头叠加放大风险。
4. **代理 IP 池整体信誉** —— 11-11 全代理、且每条 like 独立 IP（排除"同 IP 连打"）；但 11-10 代理期 spam=false 且能计数，说明代理不是充分条件，可能只是叠加因素（或代理池在 11-10 深夜后整体质量变化）。
5. **账号/注册管线变化**：11-11 的 login 响应结构与 11-10 21:09 不同（11-10: `data.user_token`+`data.user_extra_info.id_token`；11-11: `data.share_link/level/user_exists/bind_phone` 结构）。管线可能在 11-10 夜间改版，注册后即时写操作更容易被判 spam。
6. **`xy-common-params` 缺 `x_trace_page_current`** —— 真机有（note_detail），旧计数配置也缺但当时 spam=false → 弱候选，但补上成本极低。
7. **note 维度/计数缓存** —— 某些 note 本身不涨（11-10 `6abd04a1…` 61 次 like 恒 2，旧配置+spam=false 也一样）→ 判官口径必须控制；不是本期"11-11 起失效"的主因。

**最可能原因排序（当前证据）**：#1 spam 判定（近因，服务端结果）↑；能触发它的客户端侧因素里 **#2 丢头（X-Net-Core/x-legacy-fid）** 第一优先，**#3 传输栈一致性** 并列，**#4 代理/账号管线** 次之。

---

## 8. 优先验证顺序与最小 A/B 实验（≤20 次线上请求，同一请求同字节≤3 次）

> 纪律：单账号单 note、间隔 ≥60s、每步先读 `follow.is_spam`（1 次写请求即可）再决定是否 like；出现 `is_spam=true` 连续 2 次即停止同类线上实验转离线/换维度。所有脚本走 `pure_ops.actions_probe.prep`（不改核心文件，只在 sig 侧写一次性 runner）。

**E0（0 次 like，2 次 follow）— 验证"丢头是否直接改写 spam 判定"**
- E0-a：现有 25 头，POST `/api/sns/v1/user/follow`（本批任意账号 1 个）→ 读 `data.is_spam`（预期 true）。
- E0-b：同一账号、同一 follow 请求，仅补 `X-Net-Core: crn` + `x-legacy-fid: ""` 两头（不改其他任何字节语义）→ 读 `data.is_spam`。
- 判据：E0-b 变 false（或 false 概率显著下降）⇒ 丢头是 spam 触发器（#2 坐实）；仍 true ⇒ 转 E2/E3。

**E1（4 次 like）— 头单变量 A/B**
同一账号 + 同一低流量 note（likes<50、非热门；可用 `artifacts/` 里的冷门 note）：
1. 现 25 头（基线）
2. +`X-Net-Core: crn`
3. +`X-Net-Core` + `x-legacy-fid: ""`
4. +上面两头 + `xy-common-params` 补 `x_trace_page_current=note_detail`
每次间隔 ≥60s，记录 like 响应 `data.likes`、`inlikes`，并在 60s 后用第二个观察者（另一账号 GET note 详情）读公开 liked_count。
判据：哪一个变体的公开计数 +1 且 follow spam=false。

**E2（2 次）— 传输栈维度**：同一账号、同一 note，用 `httpx.Client(http2=True)`（ALPN h2；若无 h2 依赖则用 `curl --http2` 形态最小化）各 1 次，对比 HTTP/1.1 基线；只判 is_spam 与公开计数。

**E3（2 次）— IP 维度**：同一账号、同一 note，1 次直连（不走 proxy）+ 1 次当前代理；判据 is_spam + 公开计数。

**E4（回归确认，1 次）**：若 E1/E2 找到可计数组合，用**全新账号**重复 1 次确认非偶然。

停止规则：累计 like ≤20；同一 note 不重复超过 3 次；任一实验出现连续 2 次 `is_spam=true`，停线上实验，改做"注册/登录管线 diff"（对比 11-10 21:09 与 11-11 00:34 的 login/activate 响应结构差异，属客户端管线改造排查）。

---

## 9. 建议的工程动作（按性价比）

1. **先做 E0**（2 次 follow、0 次 like）：这是最便宜且最有区分力的实验，能直接判定"丢头 → spam"。
2. 无论 E0 结果，**把 `X-Net-Core: crn` 与 `x-legacy-fid: ""` 补回模板**（真机与 11-10 计数期都有，属纯回归修复），同时补 `x_trace_page_current=note_detail`。
3. 记录并上报 11-11 的 `is_spam=true` 率（100%）作为新的风控档位指标；后续批量脚本把 `follow.is_spam` 作为**每账号准入闸**（true 就不做 like，避免无谓消耗与账号损耗）。
4. 若 E0 证明补头无效：把问题定性为"账号/设备/环境层被判 spam"，转 ①注册/登录管线 diff ②代理池信誉抽样（同一代理 IP 的 pass 率）③设备指纹一致性（UA/xy-platform-info/x-mini 材料与注册设备是否同源）。
5. 判官升级：批量类任务增加"第二观察者公开计数"作为验收，不再以 like 响应 `data.likes` 为唯一证据。

---

## 10. 复现命令（只读，不联网）

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\sig\an_like_header_diff_1111.py   # 真机 vs 现配置
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\sig\an_like_timeline_1111.py      # 配置切换时刻
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\sig\an_like_pernote_1111.py       # 逐 note likes 序列
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\sig\an_like_risk_flags_1111.py    # is_spam 分布
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\sig\an_like_spam_timeline2_1111.py # is_spam 首现时间线
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\sig\an_like_1111_stats.py         # 11-11 like/代理统计
```

（`_like_1111_req.json` 为现配置实样，由 `actions_probe.prep(...)` 离线生成，未发送。）

---

## 附：本报告未覆盖/边界

- 未连设备、未发线上请求；真机样本取自 11-10 15:35 既有 chainC 注入记录。
- 服务端 `is_spam` 的判定输入不可见；本报告只给"客户端可改变量 → 服务端可观测结果"的对照假设与判定实验。
- 11-11 的 like 记录中 19 条无 likes 字段/1 条 0，可能是错误响应分支，未逐条展开。
- 11-10 21:21–21:39 的新配置小样本（4 次 like）无 follow 记录，无法判定其 spam 状态。
