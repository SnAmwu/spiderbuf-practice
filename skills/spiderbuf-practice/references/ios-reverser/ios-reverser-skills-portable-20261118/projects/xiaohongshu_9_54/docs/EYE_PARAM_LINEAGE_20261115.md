# 小红书 9.54 小眼睛链路 · 参数谱系（字段级）

> 目标：`xiaohongshu_9_54`（静态基线 9.54 / 9540813；真机当前 9.54.2 / 9542802）
> 链路：`homefeed → note detail(preload) / imagefeed → metrics_report(rt=1/2/3) → T2 collect(/api/v2/collect)`
> 方式：**纯离线**。不联网、不碰设备、不跑会发请求的脚本。全部数字可用 `scripts/lead/_lineage_scan_20261115.py` 复算。
> 机读版：`artifacts/eye_lineage_20261115/fields.json`（143 字段 × 五列）；扫描汇总 `artifacts/eye_lineage_20261115/scan_summary.json`；T2 帧统计 `artifacts/eye_lineage_20261115/t2_frames.json`。
> 判级：**A** = 原始工件可复算；**B** = 单次/间接/文档+派生；**C** = 仅文档或代码；**NA** = 未观测/未取证。
> 来源分类：① 客户端纯算 ② 设备指纹/本地态 ③ 服务端下发 ④ 静态常量 ⑤ 运行态计数。

---

## §0 一句话结论

**`pure/exposure.py` 的「preload / imagefeed / metrics_report 三类 unsigned，17-18 个头，无 shield 无 x-mini」在 wire 级不成立**：那是 `NSURLSession.dataTaskWithRequest:` 这一层 hook 的**签名前快照**；同一逻辑请求在 `CRN.initWithTask` / `CRN.init`（NSURLProtocol 层，落 socket 前最后一站）都带 **218 字符 shield + 5 个 x-mini**（metrics 为 4 个，无 `x-mini-s1`）。
**真正 unsigned 的只有 T2 collect**：9.54.0813 抓包 70/70 条、9.54.2 会话 5/5 次头写入，只有 6–7 个头，无 shield、无 x-mini、无 Cookie。

**谱的规模**：`fields.json` 共 **143 个字段**，全部填实（143/143）；其中 **127 条 A 级**（含 4 条 A 级负证据）、**16 条 B 级**、0 条 C、0 条 NA。分节：header 33 / query 36 / metrics 27 叶 / T2 帧 23 / 加密链 17 / 判官 7。

---

## §1 证据基线与「hook 层」辨伪

### §1.1 本轮读取的原始工件

| 工件 | 内容 | 用途 | 等级 |
|---|---|---|---|
| `artifacts/totalcap_20261110/requests.json`（551 条） | hook 抓包：`idx/src/method/url/headers/body_text/…`（**无 response 字段**） | 逐 endpoint 的 hook 层与头集 | A |
| `artifacts/totalcap_20261110/key_flows.json` | 8 条 flow 的 `request/sign/shield/shield_authority/hmac_chain/s1/mua/xy_common_params` | 签名材料链 | A |
| `artifacts/browse_eye_20261114/events.jsonl`（12,349 事件） | 9.54.2 hook 事件流：`req/req_full/sign_in/sign_out/ss_in/ss_out/ss_token/w_hdr/w_hdr_all/w_body/resp/respdata/ssl_w/ssl_r` | wire 级头集、metrics 体、响应体 | A |
| `artifacts/eye_hook_20261115/events.jsonl`（2,458 事件，2026-11-15 20:26–20:30） | 9.54.2 浏览会话：homefeed 响应 + preload + T2 | 增量核对（见 §9） | A |
| `artifacts/device_inject/t2_raw_sid*.bin`（67 份） | 从 chainC 解出的 T2 解压体 | 帧/槽位 | A |
| `artifacts/device_inject/homefeed_chainC.json` | chainC 的 homefeed 200 全量响应（10 条 item） | 归因三件套真值 | A |
| `artifacts/device_inject/chainC_232752.jsonl` | 9.54.0813 全量 hook 日志（含 ssl write 原始字节） | T2 gzip 头、metrics 体、homefeed 响应 | A |

### §1.2 同一逻辑请求被 3 个 hook 各记一次（这是「unsigned」误判的根因）

以 9.54.2 `browse_eye` 为例，按 `tag=req` 的 `src` 分组（扫描器 `scan_browse_eye()` 输出）：

| 端点 | `NSURLSession.dataTaskWithRequest:` | `CRN.initWithTask` | `CRN.init`（NSURLProtocol） | 逻辑请求数 |
|---|---|---|---|---|
| homefeed | 18 头 / shield=否 / x-mini=0 | 26 头 / shield=是 / x-mini=5 | 27 头 / shield=是 / x-mini=5 | 4 |
| preload | 17 头 / 否 / 0 | 25 头 / 是 / 5 | 27 头 / 是 / 5 | 7 |
| imagefeed | 18 头 / 否 / 0 | 26 头 / 是 / 5 | 27 头 / 是 / 5 | 3 |
| metrics_report | 17 头 / 否 / 0 | 24 头 / 是 / 4 | 26 头 / 是 / 4 | 9 |

三个层是**同一次请求的三个观测点**，判据：

1. `x-xray-traceid` 完全相同。`totalcap/requests.json` idx172（17 头）与 idx173（25 头）同为 `d0e25102cf35589e89d9c0ef41429b72`，`ts` 差 6.4 ms（`1794300315.444` vs `1794300315.451`）。
2. 同 URL、同 method、同 body；只差签名头与 `Content-Length`/`X-Net-Core`。
3. `CRN.init` = `CRNHTTPProtocolHandler initWithRequest:cachedResponse:client:`（`browse_eye` 的 `hooked` 事件），是 NSURLProtocol 层，即**落 socket 前最后一站**；该层从不缺 shield/x-mini。
4. 每个逻辑请求只有 1 个 HTTP 200 响应（`resp` 事件计数 = 2×逻辑数，`didReceiveResponse` + `...OnClientThread` 各一次）。

**推论**：`totalcap/requests.json` 里的 17–18 头形态是**抓包层伪影**，不是线上形态。`pure/exposure.py` 的注释把这一层当成 wire。

> 例外与补充：9.54.0813 的 **homefeed** 在 `dataTaskWithRequest:` 层就已经是 24 头 + shield（`requests.json` idx4）。说明 homefeed 在创建 task 前完成签名，而 preload/imagefeed/metrics 的签名发生在网络栈内层——这正是早期审计只在这三类上看到「无签」的原因。

---

## §2 请求头层（逐字段五列）

> 完整版见 `fields.json → sections.header`（33 行）。下表按「全部四类 / 按端点」分组；「证据」列给 `路径:行号` 或 JSON key 路径。

### §2.1 业务基线头（签名前就写好的 16–18 个）

| 字段 | 适用 | 类 | 取值式 / 算法 | 生命周期 | 验证 | 证据 |
|---|---|---|---|---|---|---|
| `User-Agent` | 四类 | ④ | `discover/<ver> (iPhone; iOS 15.8.8; Scale/3.00) Resolution/1080*1920 Version/<ver> Build/<build> Device/(Apple Inc.;iPhone9,4)[ NetType/WiFi]` | 整包（升级即变） | A | `requests.json` idx4 `.headers.User-Agent`；`browse_eye` req 事件（9542802） |
| `Referer` | 四类 | ④ | `https://app.xhs.cn/` | 整包 | A | idx4 / idx172、`browse_eye.req.headers.Referer` |
| `Host` | 四类 | ④ | `rec.` / `edith.` / `t2.xiaohongshu.com` 按端点 | 整包 | A | 各端点记录 `.headers.Host` |
| `Content-Type` | preload/metrics/T2 | ④ | preload=`application/x-www-form-urlencoded; charset=utf-8`；metrics=`application/json`；T2=`application/octet-stream` | 按端点 | A | `browse_eye` req(CRN.init)；`requests.json` idx33 |
| `Accept-Language` | 四类 | ④ | `zh-Hans-US;q=1, en;q=0.9` | 整包 | A | `browse_eye.req.headers` |
| `Accept-Encoding` | 四类 | ④ | 常见 `gzip;q=1.0,compress;q=0.5`；9.54.0813 homefeed 为 `br;q=1.0,gzip;q=1.0,compress;q=0.5` | 整包/按请求族 | A | idx4 vs idx172 |
| `Connection` | 四类 | ④ | `Keep-Alive` | 整包 | A | `browse_eye.req.headers.Connection` |
| `Mode` | 四类 | ④ | `gslb` | 整包 | A | 同上 |
| `X-raw-ptr` | 四类 | ④ | `0` | 整包 | A | 同上 |
| `X-Ext-XHS-TrackerType` | 四类 | ④ | `1`（T2 无此头） | 整包 | A | `browse_eye`；`requests.json` idx33 仅 6 头 |
| `x-xray-traceid` | 四类 | ①/⑤ | 32 hex，每请求随机；同请求各 hook 层一致 | 单请求 | A | idx172/173 同值；`browse_eye.req.headers` |
| `X-B3-TraceId` | 四类 | ①/⑤ | 16 hex，每请求随机 | 单请求 | A | `browse_eye.req.headers['X-B3-TraceId']` |
| `xy-direction` | 四类 | ② | 9.54.0813=`22`；9.54.2=`72`（随设备/方向态） | 设备态 | A | idx4=`22`；`browse_eye`=`72` |
| `xy-scene` | 四类 | ①/⑤ | `point=<int>&fs=<0\|1>`；`point` 观测 601/869/1959/85594（入口场景相关） | 单场景 | B | `browse_eye` preload `point=601&fs=0`；idx172 `point=85594&fs=0` |
| `xy-business-params` | 四类 | ④ | `preferred_content_language=zh_cn` | 整包 | A | `browse_eye.req.headers` |
| `xy-platform-info` | 四类 | ② | `platform=iOS&version=<ver>&build=<build>&deviceId=<36B UUID>&bundle=com.xingin.discover` | 设备绑定 | A | idx4；`browse_eye.req.headers` |
| `xy-common-params` | 四类 | ②+③ | **28 键（9.54.0813）/ 32–33 键（9.54.2，多 `active_ctry`/`device_level`/`nqe_score`/`teenager`）**，`&` 连接：`SUE④/app_id=ECFAAF02④/auto_trans④/build②/channel④/data_ctry②/deviceId②/device_level②/device_model④/did②/dlang④/fid③/gid③/holder_ctry②/id_token③/identifier_flag④/ios_fold_type④/is_mac④/lang④/launch_id⑤/mlanguage④/nqe_score⑤/overseas_channel④/platform④/project_id=ECFAAF④/sid③/t⑤/uis④/version④` | 混合（设备+下发+运行） | A | `key_flows.json flows.homefeed.xy_common_params`（逐键 JSON）；`browse_eye.req.headers` |
| `xy-live-net-bandwidth` | imagefeed/homefeed（部分） | ②/⑤ | 运行期测量带宽整数（观测 36983254 / 5173877 / 37225818） | 单请求快照 | B | idx429；`browse_eye` imagefeed |
| `xy-live-net-networktype` | 同上 | ② | 如 `HighSpeed-MiddleLatency-LowLoss-MiddleStable`（9.54.2 出现 `HighSpeed-HighLatency-LowLoss-LowStable`） | 单请求快照 | B | `browse_eye` imagefeed |
| `X-Net-Core` | 四类 | ④ | `crn`（CRN 层加入；`dataTask` 层没有） | 整包 | A | `browse_eye` `CRN.init` headers |
| `Content-Length` | POST | ⑤ | 按 body 长度（preload 1554）；仅 `CRN.init` 层出现 | 单请求 | A | `browse_eye` preload CRN.init |
| `Transfer-Encoding` | POST（内层） | ⑤ | 内层写入 `chunked` 后被 `Content-Length` 取代，最终头集无该键 | 单请求 | B | `w_hdr.field=Transfer-Encoding` ×7；`CRN.init.headers` 无 |
| `X-EXT-XHS-ClientClientAccept` | POST（内层） | ④ | 内部头，落地前剥离 | 整包 | B | `w_hdr` 319 次；`req.headers` 无 |
| `Cookie` | 四类 | — | **未观测**：`requests.json .cookie` 全 null；`req.headers` 无 Cookie 键 | — | A（负向） | `requests.json` 551 条 `.cookie`；`browse_eye` req |

### §2.2 签名/安全头（wire 上一定存在，除 T2）

| 字段 | 适用 | 类 | 取值式 / 算法 | 生命周期 | 验证 | 证据 |
|---|---|---|---|---|---|---|
| `x-mini-sig` | homefeed/preload/imagefeed/metrics | ① | `hex( lane16(sha256(P1)[:16]) ‖ sha256(P1)[16:32] )`，64 hex | 单请求（绑定 P1） | A | 本报告 §4.3 复算：`sha256(P1)[16:32]==sig[32:]`；`pure/lane16.py:compute` |
| `x-mini-nsig` | 同上 | ① | `hex( lane16(HMAC(nk,P2)[:16]) ‖ HMAC(nk,P2)[16:32] )`，`P2=P1+"\n"+mua.m+"\n"+mua.n+"\nS2"` | 单请求 | A | 本报告 §4.3：`HMAC(nk,P2)[16:32]==nsig[32:]`，P2=2806B 与 chainC S5 等长 |
| `x-mini-mua` | 同上 | ②+① | `b64url(JSON{a,c,i,k,m,n,o,p,s,u,v}) + "." + blob_b64`；`k`=X25519 公钥、`m`=毫秒、`n`=16B nonce hex、`u`=install id、`o`=22 字符随机、`s`=per-launch 派生 | launch 级；`m/n/o` 每请求变 | A | `key_flows.json flows.homefeed.mua.json`；`browse_eye sign_out.headers['x-mini-mua']`（995 字符） |
| `x-mini-s1` | homefeed/preload/imagefeed（metrics 无） | ① | `std_b64( 00 ‖ LE32(ctr) ‖ out57(01‖pay56) )` = 84 字符；`staging = P1 ‖ LE32(ctr)`，XVM 本地全模拟 | 单请求；全局 `ctr` 计数 | A | `key_flows flows.homefeed.s1`（ctr=1, raw62=62B）；`browse_eye`：metrics 18/18 签名态 req 事件**无** `x-mini-s1` |
| `x-mini-gid` | 四类 | ③/② | 56 hex，与 `xy-common-params.gid` 同值 | 会话级 | A | `browse_eye.req.headers['x-mini-gid']` |
| `shield` | homefeed/preload/imagefeed/metrics | ① | `"XY" + b64(raw162)`，218 字符；`raw162 = 8e fe ‖ BE16(len(build)) ‖ (PT160[2:] XOR KS160[2:])` | 单请求（PT 内嵌毫秒 `v1`） | A | `browse_eye ss_out.out` 长度分布：homefeed 4 / preload 7 / imagefeed 3 / metrics 9 次 218；`pure/shield.py:build_raw` |
| `x-legacy-did` | 有签名形态 | ② | 设备 did（36B UUID，如 `424E86D8-4FD7-4314-A830-ADE6DA9916A2`） | 永久 | A | `browse_eye.req.headers['x-legacy-did']` |
| `x-legacy-fid` | 有签名形态 | ④ | 空串（362/362） | 整包 | A | `browse_eye.req.headers['x-legacy-fid']==''` |
| T2 头集合（7 字段） | T2 collect | ④ | `charset=utf-8` / `Content-Type=application/octet-stream` / `Connection=Keep-Alive` / `Content-Encoding=gzip` / `HOST=t2.xiaohongshu.com` / `User-Agent=discover/9.54.2 …` / `Transfer-Encoding`（内部）；**无 shield、无 x-mini-*、无 Cookie** | 整包 | A | `eye_hook_20261115` `w_hdr(url=/api/v2/collect)`：7 字段×5 次；`requests.json` idx33–550 共 70 条 T2 全 6 头、`has_shield=false`、`x_mini={}` |

---

## §3 URL / query 层

### §3.1 homefeed（`GET rec.xiaohongshu.com/api/sns/v6/homefeed`）

**观测参数个数：9.54.0813 = 18（含 3 个空值键）；9.54.2 = 20**。键按**字母序**排列（直接进 P1 原文，改动顺序等价改签名材料）。
证据：`requests.json` idx4/16 query（`parse_qsl(..., keep_blank_values=True)` → 18）；`browse_eye` homefeed `sign_in.url` → 20。

| 参数 | 类 | 取值式 | 验证 | 证据 |
|---|---|---|---|---|
| `client_volume` | ⑤ | `0` | A | idx4 |
| `geo` | ⑤ | 空串 | A | idx4（`geo=`） |
| `known_signal` | ①②⑤ | 956–1235B JSON：`req_interval_info{req_ts,notes,exp_notes,unread_notes,dwell_dur,req_id}`、`device_level`、`battery`、`volume`、`brightness`、`session_id`、`ug_device`、`ug_user`、`g_speed_y`、`s30d`、`hp_type`… | A | idx4；`browse_eye.sign_in.url` |
| `last_card_position` | ⑤ | `-1`（9.54.2 观测 `4`） | B | idx4；`browse_eye` |
| `last_live_id` | ⑤ | 空串 | A | idx4 |
| `last_live_position` | ⑤ | `-1` | A | idx4 |
| `launch_scenario` | ⑤ | `1` | A | idx4 |
| `loaded_ad` | ⑤ | 空串 | A | idx4 |
| `note_index` / `real_note_index` | ⑤ | `0` | A | idx4 |
| `num` | ⑤ | `20` | A | idx4；`browse_eye` |
| `oid` | ④ | `homefeed_recommend` | A | idx4 |
| `orientation` | ④ | `portait`（原文拼写） | A | idx4 |
| `personalization` | ④ | `1` | A | idx4 |
| `refresh_type` | ⑤ | `2`（9.54.0813 本抓包）；`1`（9.54.2 一次刷新观测）——取值语义未进一步取证 | B | idx4=2；`browse_eye`=1 |
| `trace_id` | ①/⑤ | 36 字符大写 UUID，每请求随机（如 `FE31C6E8-A99A-4C34-8CA9-303BF699BBFF`） | A | idx4 |
| `use_jpeg` | ④ | `1` | A | idx4 |
| `user_action` | ⑤ | `0` | A | idx4 |
| `unread_begin_note_id` / `unread_end_note_id` | ⑤ | 24 hex | A | 仅 `browse_eye`（9.54.2） |
| `unread_note_count` | ⑤ | `6` | A | 仅 `browse_eye` |
| **`push_note_id`** | **NA** | **真机抓包 0 条**；仅 `scripts/lead/push_note_like.py` 构造，无 App 级依据 | A（负向） | `requests.json`/`browse_eye`/`eye_hook` 三处 parse 均 0 命中 |
| `cursor_score` | ③ | **不在 query**；是响应 `data[i].cursor_score`（服务端下发，回填/翻页用） | A | `homefeed_chainC.json data[0].cursor_score`；`eye_hook` 响应 20× |

> 任务里提到的 `source` / `page` / `refresh` / `num` 中，**homefeed 只有 `num`**；`source` 属 imagefeed/metrics，`refresh` 实为 `refresh_type`。

### §3.2 imagefeed（`GET edith.xiaohongshu.com/api/sns/v1/note/imagefeed`）

两版本均 **10 参**（含 2 个空值键 `ads_track_id`/`ads_track_url`）。证据：`requests.json` idx429–432（`keep_blank_values=True` → 10）；`browse_eye`/`eye_hook` imagefeed `sign_in.url`（10，72 次命中）。

| 参数 | 类 | 取值式 | 验证 | 证据 |
|---|---|---|---|---|
| `note_id` | ③/⑤ | 24 hex（被点开的笔记） | A | idx429 |
| `source` | ①/⑤ | **两种形态**：①2 段 `explore_feed&homefeed_recommend`；②4 段 `<feed>&<page>&<page_enter_ms>+<UUID>&<note_enter_ms>+<UUID>`（真机例：`follow_feed&frequent_viewer_page&1794300354706+ADEDC5B7-7DBE-4B4B-AFF0-54E0C9244E6A&1794300354909+611036DA-CD71-4467-8818-6F6E8D6249FF`） | A | `browse_eye`（2 段）；idx429（4 段，URL 编码后 `%26`/`%2B`） |
| `source_scene` | ①/⑤ | 同构：`explore&homefeed_recommend` 或 `follow_author_feed&frequent_viewer_page&<ts>+UUID&<ts>+UUID` | A | `browse_eye`；idx429 |
| `source_note_id` | ⑤ | = `note_id` | A | idx429；`browse_eye` |
| `fetch_mode` | ④ | `1` | A | idx429 |
| `from_rec_local` | ④ | `0` | A | idx429 |
| `has_ads_tag` | ④ | `0` | A | idx429 |
| `extra_params` | ① | JSON `{longtext_collection:0,is_out_of_china:0,screen_height:<h>,screen_width:<w>}`；9.54.2 追加 `track_info:"default"` | A | idx429（414×736）；`browse_eye`（含 track_info） |
| `ads_track_id` | ③/⑤ | 9.54.0813 存在但**空串**；9.54.2 观测实值 `dssmnewuseropt_dssmnewuserimp_merge_30day@2h5lmk71dkwwcwt23c6gp` | A | idx429（空）vs `browse_eye`（实值） |
| `ads_track_url` | ⑤ | 空串（两版本一致） | A | idx429；`browse_eye` |
| **`xsec_token`** | **NA** | **imagefeed query 从未出现**；`xsec_token` 只出现在 **preload body** | A（负向） | 全量 `parse_qsl`：imagefeed query 命中 0 |
| 观察 | — | 9.54.0813 的 imagefeed 属 `follow_feed` 场景（4 段 source）；9.54.2 `browse_eye` 的 3 条都是 `explore_feed&homefeed_recommend`（2 段） | A | 同上 |

### §3.3 preload（`POST /api/sns/v1/note/detailfeed/preload`）

无 query。**body 为 form-urlencoded 的 `data=[{id, xsec_token, type}, …]`**，`xsec_token` 来自 homefeed 响应 `data[i].xsec_token`（44 字符 b64，如 `FB4NHtVcfEOov1kwtmpOYW0m-yiiX-aTbhoAtBgORBWnc=`）。

- 证据：`key_flows.json flows.detailfeed_preload.sign_in.payload_text`（`data=%5B%7B%22id%22…%22xsec_token%22…`）；`homefeed_chainC.json data[0].xsec_token`；body 长度 1554（`browse_eye` preload `CRN.init.headers.Content-Length`）。

### §3.4 metrics_report / T2

均无 query：metrics 全部信息在 JSON body；T2 在 gzip 后的 protobuf 帧里。

---

## §4 body 层

### §4.1 metrics_report 的 27 个叶子

结构：11 个对象 × 共 27 叶（`build_metrics_body` 与真机逐路径一致）。
证据：`browse_eye` `w_body(url=…metrics_report)` 9 条 648–649B 体（3 个 rt 各一 + 2 个 source 族）；`requests.json` idx435–497 共 9 条 `body_text`（3 个唯一体，751B）。

| 叶子 | rt=1 | rt=2 | rt=3 | 来源类 |
|---|---|---|---|---|
| `trace.request_id` | uuid4 | 同 | 同 | ①/⑤（同一次 view 的 1/3/2 **共用**） |
| `trace.source` | `explore_feed&homefeed_recommend` / `user_view` / `follow_feed&frequent_viewer_page&<ts>+UUID&<ts>+UUID` | 同 | 同 | ①/⑤ |
| `trace.homefeed_track_id` | `""` | `""` | `""` | ④（空占位，**18/18 体恒空**，键存在） |
| `trace.inner_track_id` | `""` | `""` | `""` | ④ |
| `trace.ads_track_id` | `""` | `""` | `""` | ④ |
| `viewer.user_id` | 24 hex 登录 uid | 同 | 同 | ②/③ |
| `viewer.followed_author` | 0 | **1**（本次 rt=2 观测） | 0 | ⑤ |
| `note_id` | 24 hex | 同 | 同 | ③/⑤ |
| `note_type` | 1 | 1 | 1 | ④ |
| `report_type` | **1** | **2** | **3** | ⑤ |
| `note.stay_seconds` | 0 | **44 / 4 / 3** | 0 | ⑤ |
| `note.report` / `note.dislike` | 0 | 0 | 0 | ⑤ |
| `author.user_id` | 24 hex | 同 | 同 | ③（=homefeed item `user.userid`） |
| `author.followed_viewer` / `author.disliked` | 0 | 0 | 0 | ⑤ |
| `interaction.like/comment/collect` | 0/0/0 | **1/0/0** | 0/0/0 | ⑤ |
| `share.encouragement` / `share.user_id` | 2 / `""` | 同 | 同 | ④ |
| `live.show_light` / `live.room_id` | false / `""` | 同 | 同 | ④ |
| `video.play_start_times/play_seconds/play_end_times/total_seconds` | 0/0/0/0 | 同 | 同 | ⑤ |

**语义**：一次完整浏览发 **rt=1（曝光）→ rt=3（进入）→ rt=2（停留/交互，带 `stay_seconds`）**，三体共用 `request_id` 与 `source`，`note_id`/`author`/`viewer` 相同，只有 `report_type`、`stay_seconds`、`interaction.*`、`viewer.followed_author` 变。

### §4.2 T2 collect 的帧结构

```
body = gzip_ios( frame_1 ‖ frame_2 ‖ … )
frame_i = varint(L_i) ‖ MAGIC(4B) ‖ payload(L_i-4)
MAGIC ∈ { 5f4cf2bb（194/196 帧）, 639fd3db（2/196 帧） }   ← 两种容器标记，均后接同构 envelope
```

- **gzip 头实测 A 级**：`chainC_232752.jsonl:6916`（ssl write，`sni=t2.xiaohongshu.com`，`alpn=h2`，1266B = 9B H2 DATA 头 + 1257B gzip）→ 偏移 9 起 `1f8b0800000000000213`，解压得 **1596B / 1 帧**，帧内 `5f4cf2bb`。`python pure/eye.GZIP_HDR_IOS` 同值。
- **帧计数**：67 份 `t2_raw_sid*.bin` 共 **196 帧**，单帧 855–1,725B，批 1/2/4/6/8/10/11/12/13/17/24 帧都出现（`t2_frames.json`）。
- **信封（TOP f1）字段**：`f1=1`、`f2="discovery-9.54"`（9.54.2 为 `discovery-9.54.2`）、`f3="0.5.1"`、`f4="<UUID>-000"`（36）、`f5="Jailbroken"`（设备越狱态）、`f13/f1001="9540813"`、`f1004="XYTracker"`、`f1007=epoch_ms`、`f1024="HKG"`。
- **TOP 层其它消息**：`f2`（OS 15.8.8 / iPhone 7 Plus / Apple Inc. / US/Pacific / 414×736 / zh-Hans-US）、`f3`（设备：did/零 UUID/会话 UUID/13×16B 槽/did32）、`f4`（账号：uid/user_token/zh_cn/CN）、`f6`（场景：`explore_feed`）、`f7`（会话时序）、`f8`（推荐：`homefeed_recommend` + ubtsecret）、`f11`（笔记事件）、`f164/f165/f220/f221`。

### §4.3 T2 的 9 个等长槽（字段号已解出）

以 `t2_raw_sid59.bin`（1,596B，单帧，chainC item0 命中）为标本：

| # | 槽 | 长度 | 位置（TOP → 子字段） | 绝对偏移 | 值示例 |
|---|---|---|---|---|---|
| 1 | `note_id` | 24 | `f11.f1` | 821 | `6add468b000000002a028a51` |
| 2 | `track_id` | 21 | `f11.f157` | 968 | `2h51l71wq9rgqzdzsdmil` |
| 3 | `ubtsecret` | 98 | `f8.f11`（JSON 包裹，wrapper 114B，`{"ubtsecret":"` 开头） | — | `RBCrLIWLh+76ecoPAku7F9…` |
| 4 | `track_info` | 172 或 **256** | `f11.f188` | 846 | `/lMJdt4XdXJO6jU+xEWHq…` |
| 5 | `author_id` | 24 | `f11.f4` | 892 | `6a31f4c70000000010000802` |
| 6 | `did` | 36 | `f3.f1` | — | `F4B9EDB1-7DE7-4683-B16D-607747007197` |
| 7 | `did32` | 32 | `f3.f19` | — | `be0943146005d8b0c35ba44998690bbb` |
| 8 | `viewer_user_id` | 24 | `f4.f1` | — | `6af0e97c000000000e03b400` |
| 9 | `user_token` | 32 | `f4.f2` | — | `54087d7c1dcac3c291e7b55bbb304232` |

其它有用字段：`f11.f3 = "es_DSSM_NEWUSER_OPT@<track_id>"`（41B）、`f11.f108 = homefeed 请求 trace_id`（36，`ECAB2EE5-D008-48B2-A51C-2BC1E1B708E8`）。

**等长门提醒**：`track_info` 存在 172B（9/10）与 256B（chainC item4）两种；`pure/eye.replace_slots` 默认等长强校验，遇到 256B 目标必须走 256 分支，否则整帧替换会失败/错位。

---

## §5 加密链：材料构成（一句话一条）

1. **P1 = `{method}\n{path}\n{query}\n{sha256(body).hexdigest()}\n{x-mini-mua}`** —— 含 query 原文（保留百分号编码）、含 body 哈希、含**整条 mua**；不含 shield、不含 xy-ter-str、不含任何 `xy-*` 头。
   复算：P1 长度 **2756** 与 `key_flows flows.homefeed.hmac_chain[S5].len` 相等，`msg_hex` 与 P1 逐字节相同；`sha256(P1)[16:32] = 438e84b95f67d2b40c85f37529bbe8e7` = `x-mini-sig[32:]` ✅
2. **P2 = P1 + `"\n"` + `mua.m` + `"\n"` + `mua.n` + `"\nS2"`** —— 多带毫秒时间、nonce 与字面量 `S2`。
   复算：P2 长度 **2806** = S5 的 msg 长度；`HMAC(nk, P2)[16:32] = 164b63219f67493702bada142a0ed904` = `x-mini-nsig[32:]` ✅
3. **ek = HMAC(ROOT_KEY, "EPOC"+LE32(m//86400000))**，`ROOT_KEY=029e212a…`；S1 的 msg_hex `45504f431f510000` 即 `EPOC` + day=20767。
4. **nk = HMAC(ek, "NONC"+mua.n)**；S2 输出 `e27fee53…` 即 nk（第 2 条 HMAC 的 key）。
5. **`x-mini-sig` = `lane16(sha256(P1)[:16]) ‖ sha256(P1)[16:32]`**；**`x-mini-nsig` = `lane16(HMAC(nk,P2)[:16]) ‖ HMAC(nk,P2)[16:32]`**；`lane16` 为 16×129B GF(2) 仿射矩阵（`pure/lane16.py`，oracle 1636/1636）。
6. **`x-mini-mua` = b64url(JSON) + "." + blob**；`JSON={a:ECFAAF02, c:<计数器>, i:2, k:<X25519 公钥>, m:<ms>, n:<32hex nonce>, o:<22 字符>, p:"i", s:<32hex>, u:<install id>, v:"2.2.42"}`。`mua` 整体进 P1，所以 **mua 是签名材料的一部分**；`mua.m/n` 又单独进 P2。
7. **`x-mini-s1` = std_b64(00 ‖ LE32(ctr) ‖ 01‖pay56)**（62B → 84 字符）；staging = **P1 ‖ LE32(ctr)**，输出只由 staging+seed 决定（XVM 本地全模拟，非算法还原）。
8. **`shield` = "XY" + b64(raw162)**，218 字符；`raw162 = 8e fe ‖ BE16(len(build)) ‖ (PT160[2:] XOR KS160[2:])`；KS160 = RC4(identity KSA, 72B 中文常量)。PT160 = `app_id‖build‖did(36)‖x5(16)‖x6=SHA1(x5‖x7)[:20]‖x7=r7(4)+SHA1(key‖r7)[:20]‖sid digits‖v1(ms)‖v2`。`key_flows shield.x5_calc == x5_embed`（A）。
9. **body `d` / `vd`**：`d = urlsafe_b64(AES-128-CBC(shared[16:32], shared[:16], PKCS7(zlib(env))))`；`vd` 与 s1 同源 token gen，`staging = ascii(d_b64) ‖ LE32(vd_ctr)`。**小眼睛四端点不带 `d`/`vd`**（未观测）。
10. **`Xy-Ter-Str` / 96B token = ③ 服务端下发透传值**：keychain `svce=com.xinying.kysvc.tk, acct=xy_sc_sh_tk`，96B（b64 128 字符）；**是响应头**（406 时服务端回显），不是请求头；`browse_eye ss_token` 17 次均为 len=128。shield 与它的最终派生关系未闭合（B）。

### §5.1 「unsigned 三类」核实结论（逐条对原始 capture）

| 文档断言（`pure/exposure.py` docstring） | 原始工件核实 | 结论 |
|---|---|---|
| 「note-detail 的 **preload** 是 unsigned（17–18 头，无 shield、无 x-mini）」 | `totalcap` idx172/174 确为 17 头无 shield；但同 URL、同 `x-xray-traceid` 的 idx173/175 是 25 头带 shield+5 x-mini；`browse_eye`（9.54.2）7 条 preload 的 `CRN.initWithTask`/`CRN.init` 全部 shield+5 x-mini；`eye_hook_20261115` 2 条 preload 同构 | **不成立**（仅「dataTask 层快照」成立） |
| 「**imagefeed** 是 unsigned」 | idx429（18 头无 shield）与 idx430（26 头带 shield+5 x-mini）同 traceid；`browse_eye` 3 条 imagefeed 的 CRN 两层均 shield+5 x-mini | **不成立** |
| 「**metrics_report** 是 unsigned」 | idx435（17 头无 shield）与 idx436（24 头 shield+4 x-mini）同 traceid；`browse_eye` 9 条 metrics 的 CRN 两层均 shield+4 x-mini（**无 s1**） | **不成立** |
| （同段隐含）「T2 无签名」 | `requests.json` 70/70 条 T2：`header_count=6`、`has_shield=false`、`x_mini={}`；`eye_hook_20261115` T2 只写 7 个业务头，无 shield/x-mini；`browse_eye` T2 无 `sign_in` 事件 | **成立**（T2 是唯一 unsigned 环节） |
| 「homefeed 有签名」 | idx4 `dataTask` 层即 24 头 shield+5 x-mini | **成立** |

**结论口径**：`unsigned 三类` = **部分成立**——作为「T2 unsigned」成立；作为「preload/imagefeed/metrics unsigned」不成立。若按报文头集复现，必须采用 `CRN.init` 层（homefeed/preload/imagefeed/metrics = 27/27/27/26 头）而不是 `dataTask` 层（17–18 头）。

---

## §6 归因三件套：从 homefeed 响应到 T2 帧

| 环节 | 字段 / 位置 | 长度 | 绑定粒度 | 证据 |
|---|---|---|---|---|
| homefeed 响应 | `data[i].track_id_mix_rank` | 21 | **feed 页级**（同页 10 条完全相同，= `rec_params.hfTrackId`） | `homefeed_chainC.json`：10/10 均 `2h51l71wq9rgqzdzsdmil`；`data[0].rec_params={"isNiceNote":0,"hfTrackId":"2h51l71wq9rgqzdzsdmil"}` |
| homefeed 响应 | `data[i].pk_status_info`（JSON 字符串）→ `.ubtsecret` | 98 | **笔记级** | `homefeed_chainC.json data[0].pk_status_info`（`{"ubtsecret":"RBCrLIWLh+76…"}`） |
| homefeed 响应 | `data[i].track_info` | 172 / 256 | 笔记级 | 同上（item4 = 256B） |
| homefeed 响应 | `data[i].user.userid` | 24 | 作者级 | `data[0].user.userid=6a31f4c70000000010000802` |
| homefeed 响应 | `data[i].xsec_token` | 44 | 笔记级 → 进 **preload body** | `data[0].xsec_token=FB4NHtVc…`；`key_flows detailfeed_preload.payload_text` |
| homefeed 请求 | `trace_id`（query） | 36 | 请求级 → 进 **T2 `f11.f108`** | `chainC` homefeed `trace_id=ECAB2EE5-…`；`sid59 f11.f108` 同值 |
| T2 帧 | `f11.f157` / `f8.f11` / `f11.f188` / `f11.f4` | 21/98/172/24 | 同上 | §4.3 |
| metrics body | `trace.homefeed_track_id` | — | **恒空串** | 18/18 体（`totalcap` 9 + `browse_eye` 9） |

**为什么 `trace.homefeed_track_id` 在真机是空串**：三条可判定事实——(1) 该键在 18/18 条 metrics 体里都存在且值均为 `""`（不是缺键，是显式空串）；(2) 同一 view 的三条 metrics（rt=1/3/2）全部为空，且 `trace.source` 已承载 feed 场景串；(3) homefeed 的 track_id 实际由 **T2 帧**承载（`f11.f157` + `f8.f1="homefeed_recommend"`），并与 homefeed 请求 `trace_id`（`f11.f108`）配对。
→ 结论：**该字段在当前版本是占位；归因链走「homefeed 响应 track_id → T2 f157」而不是 metrics**。（这是字段级负证据，不推断服务端是否使用空值。）

---

## §7 判官字段（小眼睛能不能读）

| 候选 | 出现位置 | 观测值 | 能否当判官 | 证据 |
|---|---|---|---|---|
| `view_count`（imagefeed） | `GET /api/sns/v1/note/imagefeed` → `data.note_list[].view_count` | **0**（6/6） | **不能**（恒 0） | `browse_eye` imagefeed `respdata`；`artifacts/synth/imagefeed_6ae9d53c0000000003015dfe.json` |
| `pre_view_count`（imagefeed） | 同上 | **-1**（6/6） | **不能** | 同上 |
| `view_count`（user/posted） | `GET /api/sns/v4/note/user/posted` → `data.notes[].view_count` | **0**（52/52） | **待定**：本抓包 `user_id` ∈ {`60c337450000000001004ac6`, `6971e5b7000000002a03599a`} ≠ 登录 uid（`6af0e97c000000000e03b400`），属**他人主页视角**；**作者看自己主页**未取证 | `browse_eye`/`totalcap` user/posted 参数与响应 |
| `liked_count` | imagefeed / homefeed / note_detail / widgets | 非零可读（2/99/341/692/819…） | 可当「赞」判官，**不是眼** | `browse_eye` respdata；`artifacts/synth/*.json` |
| `collected_count` / `comments_count` / `share_count` | imagefeed / preload / note_detail / user/posted / homefeed `widgets_context` | 非零可读 | 同上 | `browse_eye` respdata（share_count 208 / collected_count 176 次命中） |
| `likedCount`（页面） | 笔记页 HTML `interactInfo.likedCount` | 可读（`""`=0） | 现役判官，判「赞」 | `scripts/lead/page_judge.py:23-40`；`binary_analysis/note_meta_*.json` |
| `viewCount` / `read_count` / `impression_count` / `view_num` | 全仓库 | **0 命中** | 不存在该字段 | 全项目 grep（`fields.json sections.judge`） |

**判官结论**：现有 API 面**没有任何可读的非零观看数**。唯一可能的是 `user/posted` 在**作者本人主页**视角下的 `view_count`（本仓库未取证）；在此之前的替代判官只能退到 `likedCount`/`liked_count`（赞），不得冒充「小眼睛」。

---

## §8 文档声明 vs 原始工件（本轮发现的口径修正）

| 文档主张 | 位置 | 原始工件实际 | 等级 |
|---|---|---|---|
| 「preload/imagefeed/metrics 三类 unsigned」 | `pure/exposure.py:1-11`（docstring） | 只有 `dataTask` 层快照 unsigned；wire（CRN 层）带 shield+5 x-mini | A（反例见 §5.1） |
| 「homefeed 18 个 query 参数」 | `docs/EYE_CHAIN_9_54_FILL_FROM_CAPTURES_20261113.md §2 E1` | 9.54.0813 = 18（含 3 个空值键，需 `keep_blank_values=True`）；9.54.2 = 20 | A（结论同，口径需注明） |
| 「`requests.json` idx 380/411/429/475 的 `resp.body_text` 显示 view_count 全 0」 | 同上 §2 E25 | `requests.json` **没有 response 字段**（键集：idx/src/method/url/req_cls/stream/headers/header_count/body_len/body_text/body_b64/has_shield/x_mini/xy_headers/cookie/ts）；view_count 证据实际在 `browse_eye` 的 `respdata` 与 `artifacts/synth/*.json` | A（证据路径需改） |
| 「imagefeed 可带 `xsec_token`」 | `pure/exposure.py:imagefeed_query(xsec=…)` | imagefeed query 从未出现 xsec_token；xsec_token 只在 **preload body** | A（负向） |
| 「T2 11 帧/15,818B 固定模板」 | 9.33.4 侧文档 | 9.54 侧为可变长批：1/2/4/6/8/10/11/12/13/17/24 帧均观测（196 帧统计） | A |
| 「T2 magic = 5f4cf2bb」 | 多处 | 194/196 帧是 `5f4cf2bb`，另有 2 帧是 `639fd3db`（同构 envelope） | A（补全） |
| 「gzip 头 1f8b0800000000000213」 | `pure/eye.py:GZIP_HDR_IOS` 注释 | **成立且可复算**：`chainC_232752.jsonl:6916` ssl write 偏移 9 起即为该 10B | A（本轮首次给出原始字节锚点） |

---

## §9 可增量并入的新证据（`artifacts/eye_hook_20261115/events.jsonl`）

**该文件在本轮运行中出现**（2026-11-15 20:26–20:30，设备 `424E86D8-4FD7-4314-A830-ADE6DA9916A2`，9.54.2 / 9542802；2,458 事件）。

已并入的增量：

| 项 | 新增证据 | 对本报告的作用 |
|---|---|---|
| preload 三层 | `req`/`req_full` 各 2 条：`dataTask` 17 头无 shield/0 x-mini；`CRN.initWithTask` 25 头 shield+5；`CRN.init` 27 头 shield+5 | 再次确认 §5.1 判定（9.54.2 新会话） |
| T2 头集 | `w_hdr(url=/api/v2/collect)` 7 字段 ×5 次，无 shield/x-mini | 确认 T2 unsigned（新版本） |
| homefeed 200 响应 | `respdata` 137,742B：`track_id_mix_rank` ×20、`ubtsecret` ×20、`track_info` ×20、`cursor_score` ×20；`push_note_id` ×0、`view_count` ×0 | **补上了此前「9.54.2 无成功 homefeed tracking」的缺口**（旧结论：9.54.2 只有 63B 错误体） |
| **未覆盖** | 该会话**没有** `imagefeed` 与 `metrics_report` 的 req/w_body 事件，也**没有 T2 body**（`w_body.body=null`） | imagefeed/metrics 的 9.54.2 wire 证据仍以 `browse_eye` 为准 |

审计新抓包时，若出现下列字段，逐项核对即可并入（每项都给判定式）：

1. **homefeed 请求**：`push_note_id` 是否出现（判定式：query 键出现即推翻「0 条」负证据）；`refresh_type`（1/2）与 `unread_*` 三键是否随翻页变化；query 键序是否仍字母序（改 P1）。
2. **imagefeed**：`source` 段数（2 段 vs 4 段）与 `source_scene` 首段（`explore` vs `follow_author_feed`）；`ads_track_id` 是否存在；`extra_params.track_info` 是否仍为 `"default"`。
3. **metrics**：`trace.source` 取值（`explore_feed&homefeed_recommend` / `user_view` / `follow_*`）；`trace.homefeed_track_id` 是否仍为空串；一次 view 是否仍发 rt=1/3/2 三条且 `request_id` 共用；`note.stay_seconds` 与 `interaction.like` 的量级。
4. **T2**：帧数/magic（是否出现第三种 magic）；`track_info` 是否出现 256B；`f11.f157` 是否仍等于 homefeed 的 `track_id_mix_rank`；`f11.f108` 是否仍等于 homefeed 请求 `trace_id`；gzip 10B 是否仍为 `1f8b0800000000000213`。
5. **header 层**：是否仍为三层（dataTask/CRN.initWithTask/CRN.init）；`shield` 是否仍 218 字符；`x-mini-s1` 是否仍缺于 metrics；`xy-direction` 取值。

---

## §10 未解缺口（按影响排序）

| # | 缺口 | 现状 | 判定式 / 最小实验 |
|---|---|---|---|
| 1 | **「小眼睛」判官** | `view_count` 在两处均为 0（他人视角），`pre_view_count=-1`；无任何非零观看数 | 用**作者本人账号**读 `user/posted`（`user_id` = 登录 uid）看 `view_count` 是否非零；非零即可作判官 |
| 2 | **T2 是否真的计入浏览** | 只证到 HTTP `code=0 Success`（41B 响应，见 `chainC:6917`）与 9.54.2 同构回执；无业务侧计数变化证据 | 「发 T2 / 不发 T2」两格对照 + 判官 1 |
| 3 | **metrics 的 `report_type` 语义** | 观测 1/3/2 三连，rt=2 带 `stay_seconds`/`interaction`；但三者对服务端计数的贡献未分离 | 单变量：只发 rt=3 / 只发 rt=2，各 1 次，读判官 |
| 4 | `shield` 与 `Xy-Ter-Str`(96B) 的派生关系 | 结构与 RC4 已闭合；token 只作材料候选（H2，未定） | 同会话内改 token、其余不变，单次对照 shield 前 8B |
| 5 | `x-mini-s1` 的 XVM 算法本体 | 本地全模拟可跑（`pure/s1_local.py`），非算法还原 | 若要纯算需 devirt（VMP 硬啃，长期） |
| 6 | `xsec_token` 的签发与刷新 | 只知来自 homefeed 响应、进 preload body；未见刷新/失效证据 | 旧 homefeed 响应里的 token 打 preload，看是否 4xx |
| 7 | T2 `f8.f2`（6B）/`f21`（"0.41,0.48"）/`f89`/`f90` 的语义 | 未命名 | 单字段差分：改值看服务端回执/判官变化 |

---

## 附录 · 复算

```bash
# 全量扫描（只读；输出 scan_summary.json / t2_frames.json / fields.json）
python -I scripts/lead/_lineage_scan_20261115.py
PYTHONIOENCODING=utf-8 python -I - <<'EOF'
import importlib.util
spec=importlib.util.spec_from_file_location('scan','scripts/lead/_lineage_scan_20261115.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); m.emit_fields()
EOF
```

关键断言的最小复算（均已在本轮执行）：

- `sha256(P1)[16:32] == x-mini-sig[32:]`、`HMAC(nk,P2)[16:32] == x-mini-nsig[32:]`：取 `key_flows.json flows.homefeed` 的 `request.headers` + `mua.json` + `hmac_chain[S2].out_hex`。
- `chainC:6916` gzip 头：`base64.b64decode(_b64)[9:19].hex() == '1f8b0800000000000213'`，`zlib.decompressobj(31)` 得 1596B / 1×`5f4cf2bb`。
- T2 槽位：`t2_raw_sid59.bin` 帧内 `f11.f1/f4/f157/f188` 与 `homefeed_chainC.json data[0]` 逐字节相等。
- 三层 hook：`browse_eye` 按 `(tag=req, src)` 计数（见 §1.2 表）。
