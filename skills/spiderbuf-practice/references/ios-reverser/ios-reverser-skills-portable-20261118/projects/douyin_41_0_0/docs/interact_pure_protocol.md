# 抖音 41.0.0 点赞 / 收藏 / 分享 —— 纯协议端点测绘与游客态可行性判定

- 目标：`Aweme`（bundle `com.ss.iphone.ugc.Aweme`），`CFBundleShortVersionString` = 41.0.0（`build_number=410017`）
- 项目：`projects/douyin_41_0_0/`
- 证据来源：① `artifacts/flows_*.json` 抓包（12 份、2,098 条 h2 记录）② `artifacts/flows_fresh*_selected.json` 内 App 自带 settings 配置 ③ `ipa/app_bundle/AwemeCore`（1,036,201,232 B）字符串与字面量 ④ `headers/objc_methods.txt`（131,570,236 B）ObjC 方法表 ⑤ 本次 6 次线上点探测（`artifacts/interact_probe_*.json`）
- 工具：`scripts/interact_map.py`（证据汇总）、`scripts/interact_probe.py`（游客态点探测）
- 汇总产物：`artifacts/interact_map_20261116_173542.json`（0.40 MB：flows 端点聚合 / settings 安全配置 / 二进制字面量命中偏移 / ObjC 类方法 / cookie 清单）

---

## 0. 结论摘要（TL;DR）

| 动作 | 服务端端点（证据锚） | 请求体编码 | 游客态（无 sessionid）判定 |
|---|---|---|---|
| 点赞 | `POST /aweme/v1/commit/item/digg/` | TLB（protobuf 线格式） | **不可用**：HTTP 200 + `status_code=8` + `status_msg="用户未登录"`（`bd-tt-error-code: 8`） |
| 收藏 | `POST /aweme/v1/aweme/collect/` | TLB（同族校验，form 编码被 454 拒） | **不可用**：同 `status_code=8 用户未登录` |
| 关注 | `POST /aweme/v1/commit/follow/user/` | TLB（推断） | **不可用**：ObjC `AWEConcernRelation requireLogin` / `requireLoginWithLoginContext:` 显式登录门（未单独发包） |
| 分享 | **无独立服务端 API**（`/aweme/v1/share*` 在 1 GB 二进制 0 命中、settings 配置 0 命中） | — | **分享短链不需要账号**：短链/落地页字段由 feed/detail 响应 `aweme.share_info.share_link|short_share_link|system_share_link` 服务端下发；H5 落地页 `GET https://www.iesdouyin.com/share/video/<id>/` 游客 **HTTP 200**（32,569 B HTML） |

一句话：**点赞/收藏在被服务端校验签名与公共参数之后，第一道业务门就是登录态（`status_code=8`）；分享没有可调用的视频分享 API，短链是 feed 响应的服务端下发值。**

---

## 1. 抓包现状（为什么必须转静态 + 点探测）

`interact_map.py` 对 12 份 flows（`flows_fresh1/2/3`、`flows_full`、`flows_tgprobe/2`、`flows_tgaddr2`、`flows_postreg/2`、`flows_kcboot`、`flows_fresh3_selected`）做全量端点 census：

- 分类命中计数：`like: 0`、`collect: 53`、`share: 18`、`follow: 9`（后三者均为 `monitor/collect`、`stats_collect`、CDN 资源名等**误报**）。
- **抓包里没有任何点赞/收藏/分享动作请求样本**；抓包覆盖的是冷启动面：`/service/settings/v2|v3`、`/aweme/v2/feed`、`/aweme/v2/player/settings`、`/aweme/homepage/combine`、`/aweme/v1/aweme/stats/`、passport、`device_register`、mssdk、app_log、webcast、开屏、CDN 等。
- cookie 全量统计：`sessionid` / `sessionid_ss` 出现记录数 = **0**（`interact_map` 实测；设备为「已注册未登录」：`device_id=234668571821418`、`iid=2803134721164048`、`cdid=CAA05B32-9A9C-4D65-A070-3E116435DFAD`）；`bd-ticket-guard-static-sign` 记录 1,100 条（设备侧风控头，未登录也存在）。
- 唯一接近动作类的抓包样本 = `POST /aweme/v1/aweme/stats/`（全量在 `artifact.interact_map` 的 `stats_endpoint_samples`）。它给出「动作类请求」的完整头部形状：`x-common-params-v2`、`x-tt-dt`、`x-medusa`、6 个 `bd-ticket-guard-*`、`x-ss-stub`、签名六头，body 为 `application/x-www-form-urlencoded`；响应 200/`content-length: 0`。

结论：动作端点的 body 协议**不能靠抓包观测**，必须由二进制/settings 证据定端点，再由点探测定语义。

---

## 2. 端点表（每条都带证据锚）

### 2.1 App 自带 settings 配置（服务端下发 + 客户端内置默认值，双重可证）

「用户动作路径」白名单 —— `flows_fresh3_selected.json` 第 18/23 条 `GET api3-normal.amemv.com /service/settings/v2` 响应：

```
resp_body.data.app.sdk_key_accountSDK.badger_config.badger_user_action_paths =
  /aweme/v2/feed/
  /aweme/v1/user/profile/other/
  /aweme/v1/user/profile/self/
  /aweme/v1/commit/item/digg/     ← 点赞
  /aweme/v1/comment/publish/
  /aweme/v1/aweme/collect/        ← 收藏
  /aweme/v1/commit/follow/user/   ← 关注
  /webcast/room/enter/  /webcast/room/leave/  /webcast/room/chat/  /webcast/room/like/
  /ecom/product/detail/stream/
```

同响应 `sdk_key_accountSDK.token_guard_config`：

- `network_layer_refresh_sign_tee_list = ['/passport/token/beat/v2/', '/passport/account/info/v2/', '/aweme/v1/commit/item/digg/', '/passport/open/auth/', '/aweme/v1/create/aweme/', '/passport/safe/get_token/']` → **点赞路径被 App 标记为需要 TEE 静态签（ticket-guard）刷新**。
- `token_guard_paths` / `tee_token_guard_paths` 各 130 条（passport + luna + aweme 动作路径）。

同族配置在 `GET api3-normal.amemv.com /service/settings/v3`（5,161,162 字符响应）：

- `enable_tee_static_sign=true`、`static_sign_expire_time_seconds=86400`、`static_sign_refresh_threshold_seconds=600`、`skip_token_check=true`、`enable_sec_ts_pre_request=true`、`tee_static_sign_path_prefix=["/"]`、`network_layer_refresh_sign_enable=true`、`config_version="2026081001_ios_aweme"`、`https_list=["aweme/v1/commit/item/digg/","aweme/v1/commit/follow/user/"]`。

### 2.2 AwemeCore 二进制字面量（`interact_map` 内 `binary_hits`）

| 端点 | 偏移 | 上下文 |
|---|---|---|
| `/aweme/v1/commit/item/digg/` | 724957901（settings 默认白名单字串） | `badger_user_action_paths` 客户端内置默认值 |
| `/aweme/v1/commit/item/digg/` | 735399568 / 735399577 | `%@/aweme/v1/commit/item/digg/`，IESECCommentReplyServiceImpl 区（EC 评论区点赞同端点） |
| `/aweme/v1/commit/item/digg/` | 738785887 | `com.bytedance.ies.NetworkPreprocess` 调试日志路径表 |
| `/aweme/v1/commit/item/digg/` | 863004347 | Swift DCFeed `BlackUri` 区完整 URL `https://aweme.snssdk.com/aweme/v1/commit/item/digg/` |
| `/aweme/v1/commit/dislike/item/` | 863004300 区 | 同表 `BlackUris`；另有 `%@/aweme/v1/commit/dislike/item/?aweme_id=%@`（735882960）→ 同族 commit 用 query 带 `aweme_id` 的参数风格证据 |
| `/aweme/v1/aweme/collect/` | 724957965（白名单）/ 742294577 | favorite 模块格式串：`%@/aweme/v1/poi/collect/`、`%@/aweme/v1/aweme/collect/`、`%@/aweme/v1/challenge/collect/`、`%@/aweme/v1/mix/collect/`、`%@/aweme/v1/knowledge/column/collect/` |
| `/aweme/v1/commit/follow/user/` | 724957980 / 734913661 | AWEConcernRelation 区：`%@/aweme/v1/remove/follower/`、`%@/aweme/v1/commit/follow/user/`、`%@/aweme/v1/following/list/top/` |
| `/aweme/v1/aweme/cancel/item/digg/multi/` | 742334828、742416522 | AWEUserLikesDataManager 区（批量取消点赞） |
| `/aweme/v1/aweme/cancel/collect/multi/` | 742285836、742334790 | 批量取消收藏 |
| `/aweme/v1/aweme/favorite/` | 737897457 | 收藏列表/操作族 |
| `/aweme/v1/comment/digg/` | 725007787 | 评论点赞（邻 `/aweme/v1/minor/item/like/`、`/aweme/v1/poi/ugc_item/digg/` 739329317） |
| `/aweme/v1/commit/cf/user/` | 734910939 | 邻 `cf_type`/`cf_source`/`AWECloseFriendsResponseModel` |
| **`/aweme/v1/share*`** | **0 命中** | 视频分享动作**没有**服务端 API 字面量 |
| `/room/share/link/` | 747288981 | 仅直播分享 IESLiveShareApi（`/room/share/link/`、`/room/share/list/`、`/room/poster/`） |
| `share_info.share_link` / `short_share_link` / `system_share_link` | 720362352 / 720362608 / 720362448 | aweme 模型字段（服务端下发短链） |
| `https://www.iesdouyin.com/share/video/` | 深链区 735633448 | 分享落地页 URL 模板（客户端拼装） |

### 2.3 ObjC 请求入口（方法表证据，函数签名级）

- 点赞：`AWEAwemeManager requestLikeVideo:referString:enterMethod:completion:`（主 feed 点赞入口）；UI 链 `AWEPlayInteractionLikeElementViewModel handleDiggActionWithResponse:error:`、`AWEPlayInteraction*Controller performLikeAction`；青少年：`AWETeenLikeActionManager diggVideoWithModel:channelType:beginRequest:completion:`。
- 收藏：`AWEFavoriteManager requestFavoriteItemWithID:type:action:completion:`；参数组合 `p_getParamsWithID:extraID:type:action:enterFrom:extraParams:model:` → 参数键来源为 `id / extraID / type / action / enterFrom / extraParams`。
- 关注：`AWEConcernRelation follow:completion:`、`commitFollowWithContext:followType:`、`uploadfollowParams:isDebug:`，并**显式带 `requireLogin` / `requireLoginWithLoginContext:`**。
- 分享：`AFDShareToStoryService`（故事分享，客户端侧）、`AWEECShareManager requesetSafeTokenWithSchema:` / `verifyShareSecretWithSchema:...`（仅电商分享前置校验）、`AWECodeGenShareBtnDataV2Model`（分享面板展示数据）→ **无「视频分享到站外」的服务端动作 API**。

---

## 3. 请求构造结构（已用线上点探测校准）

### 3.1 URL / 公共 query

抓包中动作类接口的公共 query 复用 feed 的公共参数集合（`scripts/feed_fetch.py:FEED_QUERY`）：
`location_permission=false&feed_style=0&...&app_version=41.0.0&aid=1128&screen_width=1242&os_api=18&ac=wifi&os_version=15.8.8&package=com.ss.iphone.ugc.Aweme&appTheme=light&device_platform=iphone&build_number=410017&is_vcd=1&device_type=iPhone9,4`
点探测时追加设备态：`&device_id=234668571821418&iid=2803134721164048&cdid=CAA05B32-9A9C-4D65-A070-3E116435DFAD`。

host：`aweme.snssdk.com`（二进制字面量同族域，`api3-*.amemv.com` 为同族泛域名，客户端按路由表切换）。

### 3.2 请求体编码：**TLB（protobuf 线格式），不是 form/JSON**

实测（`artifacts/interact_probe_like_20261116_173707.json`）：

```
POST /aweme/v1/commit/item/digg/?<公共query>
content-type: application/x-www-form-urlencoded
body: aweme_id=7701671893619551610&type=1
→ HTTP 454, content-type: application/octet-stream
  body = "TLB decode request body failed, decode_failed"
```

改成 protobuf 线格式 body（field1=aweme_id varint，field2=1）后服务端成功解码并进入业务层：

```
body = 08 fa da b6 9e 83 b9 f5 f0 6a 10 01   (12 B)
→ HTTP 200 application/json
  {"status_code":8,"status_msg":"用户未登录","log_pb":{"impr_id":"20261116173750C1242857F67664F2A0E3"}}
  resp header: bd-tt-error-code: 8, tt_stable: 1
```

TLB body 字段编号在游客态只能验证到「服务端可解码 + 登录门」这一层（登录检查先于字段语义校验），字段级 schema 见 §8 未解清单。

### 3.3 头部集合（纯算六签名 + 公共头）

`scripts/g23_sign.py sign_headers(url, method="GET", body=b"", kh=None, pad=0x0148)` 产出：
`x-khronos`、`x-argus`、`x-ladon`、`x-helios`、`x-gorgon`，body 非空时另附 `x-ss-stub`（UPPER MD5(body)）。

点探测使用的完整头部（与 feed e2e 一致 + 动作类抓包头部形状）：

```
content-type: application/octet-stream（TLB 变体）/ application/x-www-form-urlencoded（form 变体）
x-ss-dp: 1128            sdk-version: 2          passport-sdk-version: 7.2.20-rc.1
ttzip-version: 32785      x-tt-request-tag: n=0;s=0   x-tt-store-region: cn-hn
x-tt-store-region-src: did   accept-encoding: gzip, deflate, br
user-agent: Aweme 41.0.0 rv:410017 (iPhone; iOS 15.8.8; zh-Hans_US) Cronet
x-common-params-v2: ac=wifi&aid=1128&...&device_id=...&iid=...&is_guest_mode=0&minor_status=0&...
tt-request-time: <kh*1000>   x-tt-trace-id: 00-<16B>-<16B>-01
cookie: store-region-src=did        （无 sessionid / 无 ttwid / 无 odin_tt）
+ 六签名头（x-khronos/x-argus/x-ladon/x-helios/x-gorgon[/x-ss-stub]）
```

**未带**（游客探测刻意省略、抓包动作类请求有）：`bd-ticket-guard-version/-iteration-version/-static-sign/-sec-ts/-client-data/-ree-public-key`（TEE 静态签，设备态、不可离线合成）、`x-tt-dt`、`x-medusa`。服务端仍返回 `status_code=8` 而非签名/风控错误 → 这些头不是登录门之前的首关；但登录后是否强校验需实测（见 §8）。

---

## 4. 参数谱系表（字段级：来源 ①纯算 / ②设备态 / ③服务端下发或会话）

| 字段 | 来源 | 生成算法 / 来源 | 生命周期与绑定 | 单变量验证（证据） |
|---|---|---|---|---|
| `x-khronos` | ① 纯算 | `str(int(unix_secs))` | 单次请求新鲜度；服务端接受窗口宽松 | feed e2e 200；本次 6 次动作探测均未因时间被拒 |
| `x-argus` | ① 纯算 | `base64(LE32(kh))`（`g23_sign.x_argus`） | 随 kh 变化，单次 | 同上 |
| `x-ladon` | ① 纯算 | 常量 `"AAAAAA=="`（游客/低风控路径） | 固定 | feed e2e + 动作探测通过 |
| `x-helios` | ① 纯算 | `base64(r4 || KS32 ^ PKCS7(f"{kh}-712198790-1128"))`；`M=MD5(r4||b"1128")`，key16=nibrev(M[0:8]), seed16=M[8:16] | 单次（内嵌 kh） | feed e2e 逐字节对拍 |
| `x-gorgon` | ① 纯算 | `"8404" + CE0[7]CE0[3]CE0[1]CE0[6] + CT20`，`PT20 = MD5(query)[:4] || MD5(body)[:4] || 00000000 || 01050a04 || BE32(kh)` | 单次（绑定 query 与 body） | feed e2e；body/query 改动后服务端仍通过（无签名类错误） |
| `x-ss-stub` | ① 纯算 | `UPPER(MD5(body_bytes))`，仅 body 非空时携带 | 单次，绑定 body | form 变体(454) 与 TLB 变体(200) 都带且未触发签名错 |
| `x-tt-trace-id` | ① 本地随机 | `00-<8B hex>-<8B hex>-01` | 单次，仅链路追踪 | 服务端接受（无校验要求） |
| `tt-request-time` | ① 纯算 | `kh * 1000` | 单次 | 同上 |
| `content-length` | ① 纯算 | `len(body)` | 单次 | form 变体 454 说明长度正确传到服务端（拿到了 body 解码错误而非截断错误） |
| `x-common-params-v2` | ② 设备态（③ 无） | 客户端从设备注册态拼：`device_id/iid/cdid/channel/os_version/version_code/...`，值与设备注册响应一致 | 设备生命周期内稳定；被服务端用于设备维度风控 | 本次用抓包同设备值，服务端返回业务错误而非参数错误 |
| `device_id` / `iid` / `cdid` | ② 设备态 | `POST klink.amemv.com /service/2/device_register` 响应下发（`flows_fresh3_selected.json` 第 27 条，resp 2,057 B） | 设备级长期；重装/改机会变 | 抓包值为已注册未登录设备；探测复用后不被判非法 |
| `cookie: store-region-src` | ① 客户端常量 | 字面量 `did` | 长期 | 抓包全量存在（276 条） |
| `cookie: odin_tt` | ③ 服务端下发 | 设备注册/风控链路下发 cookie | 设备级（抓包 181 条） | 游客探测未带仍可到登录门 → 非首关 |
| `cookie: ttwid` | ③ 服务端下发 | web/风控链路下发（抓包中**未出现**；H5 分享页会种） | 设备级 | 未在探测中使用 |
| `sessionid` / `sessionid_ss` | ③ 登录会话 | 登录（passport）下发；`sessionid` 是用户态主键 | 账号+设备绑定；可被服务端踢下线 | **抓包 0 条**；动作探测缺它 → `status_code=8 用户未登录` |
| `sid_guard` / `uid_tt` / `sid_tt` / `passport_auth_status` / `d_ticket` | ③ 登录会话 | passport 登录链路下发 | 账号会话；`sid_guard` 含过期时间 | 同上（抓包 0 条，登录后才出现） |
| `bd-ticket-guard-static-sign` 等 6 头 | ② 设备态（TEE 签名） | 设备 Secure Enclave/TEE 内静态签，`static_sign_expire_time_seconds=86400`；`network_layer_refresh_sign_tee_list` 含 digg | 设备+时间窗口绑定；**不可离线合成、跨设备不可迁移** | 抓包 1,100 条（设备侧）；游客探测未带仍到登录门 |
| `x-tt-dt` / `x-medusa` | ② 设备态风控（部分 ③） | 设备指纹/风控 SDK 生成（抓包动作类可见） | 设备+请求绑定 | 游客探测未带仍到登录门 → 非首关；登录后是否需要见 §8 |
| `aweme_id` | ① 业务入参 | 视频 ID（feed 响应 `aweme.aweme_id`） | 每次动作 | 本探测用 `artifacts/feed_f1_items.json` 第一条 `7701671893619551610` |
| `type` / `action`（收藏） | ① 业务入参 | ObjC `AWEFavoriteManager p_getParamsWithID:extraID:type:action:enterFrom:extraParams:model:` 的 type/action 键 | 每次动作 | 游客态只能验证到入参被接收（登录先拒） |
| 分享短链 `share_info.share_link` / `short_share_link` / `system_share_link` | ③ 服务端下发（透传） | 随 feed/detail 响应的 aweme 模型返回；客户端拼 `https://www.iesdouyin.com/share/video/<id>/` 或 `v.douyin.com` 短链 | 单条视频级；服务端生成 | 二进制仅模型字段与 URL 模板，无生成 API；游客 H5 落地页 200 |

> 说明：`scripts/g23_sign.py` 的签名链已在前序任务对 feed 做过 e2e（`docs/feed_pure_protocol.md`，HTTP 200 + 484,158 B protobuf 10 条 aweme）。本次动作探测沿用同一条签名链，服务端未返回任何签名类错误，因此六头「纯算正确」在动作端点上得到**弱验证**（未被签名层拒绝），强验证需要登录态 e2e。

---

## 5. 游客态探测记录（共 6 次发送，预算内、单 IP、无账号）

规则：每 `(action, variant)` ≤3 次，同字节不重放，失败即停；每次重新取 kh + 随机 trace-id（字节天然不同）；`--dry` 记录不计预算。
产物：`artifacts/interact_probe_*.json`（含每次的签名头、URL、HTTP 状态、响应头、响应体解析、guest_verdict）。

| 时间（+08:00） | 动作 / variant | 请求形状 | HTTP | 响应关键字段 | 判定 |
|---|---|---|---|---|---|
| 17:37:07 | like / post-form | `POST .../commit/item/digg/`，form body | **454** | `TLB decode request body failed, decode_failed` | 体编码错误（服务端要求 TLB） |
| 17:37:17 | collect / post-form | `POST .../aweme/collect/`，form body | **454** | 同上 | 同上 |
| 17:37:26 | share / h5-get | `GET https://www.iesdouyin.com/share/video/7701671893619551610/` | **200** | `text/html`，32,569 B | 游客可打开分享落地页 |
| 17:37:49 | like / tlb | `POST .../commit/item/digg/`，TLB body 12 B | **200** | `{"status_code":8,"status_msg":"用户未登录"}`，`bd-tt-error-code: 8` | **必须登录** |
| 17:37:54 | collect / tlb | `POST .../aweme/collect/`，TLB body 14 B | **200** | `{"status_code":8,"status_msg":"用户未登录"}` | **必须登录** |
| 17:38:00 | like / get-query | `GET .../commit/item/digg/?<query + aweme_id&type>` | **200** | `{"status_code":8,"status_msg":"用户未登录"}` | 空 body 时登录检查先于体解码；仍然必须登录 |

预算消耗：like/tlb 1/3、like/post-form 1/3、like/get-query 1/3、collect/tlb 1/3、collect/post-form 1/3、share/h5-get 1/3。**无重放、无批量、探测后即停**。

服务端错误码语义：`status_code=8` = `用户未登录`（响应头 `bd-tt-error-code: 8` 与 body 一致）。这不是风控码，是**明确的登录态缺失码**。

---

## 6. 游客可用性结论

1. **点赞**：游客态**不可执行**。请求能穿过签名/公共参数层到达业务层，被登录态校验拒绝（`status_code=8`）。不实现登录就无法完成点赞。
2. **收藏**：同上，`status_code=8 用户未登录`。
3. **关注**：客户端代码显式 `requireLogin`（`AWEConcernRelation requireLoginWithLoginContext:`），且路径出现在 `https_list`；未单独发包（与点赞/收藏同一登录门，证据足够，省预算）。
4. **分享**：**不存在**「视频分享到站外」的服务端动作 API（1 GB 主二进制 `/aweme/v1/share*` 0 命中，settings 配置 0 命中；仅直播 `/room/share/link/` 与电商分享前置）。实际分享 = 客户端 UI 行为 + `# 分享` 埋点；**短链来自 feed/detail 响应的 `aweme.share_info`，游客可直接 GET 使用**（落地页 200）。因此「分享」维度游客可用，但可复现的是「读取/拼装短链」，不是「服务端生成短链」。
5. 结论形态：解析型（纯算签名链）+ 绕过型（游客可直接读分享短链）混合；点赞/收藏/关注属**登录依赖型**，交付「登录后最小材料清单 + 骨架」，不实现登录流程。

---

## 7. 登录后最小材料清单 + 请求构造骨架（不实现账号登录）

### 7.1 登录后最小材料清单

必需（与账号会话绑定，必须来自真实登录，禁止自造）：

- cookies：`sessionid`（主）、`sessionid_ss`、`sid_guard`、`uid_tt`、`uid_tt_ss`、`sid_tt`、`passport_auth_status`、`d_ticket`；建议同时带 `ttwid`、`odin_tt`（设备/风控链路）。
- 设备态（同设备更稳，换设备需重新注册）：`device_id`、`iid`（install_id）、`cdid`、`openudid`、`x-common-params-v2` 的其余字段（`channel`、`os_version`、`version_code` 等）。
- 风控头能力（**不可离线合成**）：`bd-ticket-guard-static-sign`（TEE 静态签，`static_sign_expire_time_seconds=86400`，digg 在 `network_layer_refresh_sign_tee_list` 中）、`bd-ticket-guard-sec-ts`、`bd-ticket-guard-client-data`、`bd-ticket-guard-ree-public-key`、`bd-ticket-guard-version/-iteration-version`；以及 `x-tt-dt`、`x-medusa`（设备风险头，抓包动作类请求可见）。
- 会话活性：登录态可能被服务端踢下线；`skip_token_check=true` 表示普通请求不强制 token 刷新，但登录态本身有 TTL，需按真实 App 的刷新链路维护。

不必需（可在游客请求中省略、且非登录门之前首关）：`ttwid`/`odin_tt`（可选）、`x-tt-dt`/`x-medusa`（游客探测中省略仍到达登录门；登录后是否强校验未验证）。

### 7.2 请求构造骨架（函数签名级，Python）

```python
# ---- 登录材料载体：必须由外部（真机抓包/已授权环境）提供，本仓库不实现登录 ----
class LoginSession:
    cookies: dict[str, str]        # sessionid, sessionid_ss, sid_guard, uid_tt, sid_tt, passport_auth_status, d_ticket, ttwid, odin_tt
    def cookie_header(self) -> str: ...

class DeviceProfile:
    device_id: str                 # 设备注册下发
    iid: str                       # install_id
    cdid: str
    common_params_v2: str          # 设备态拼串（ac/aid/app_name/channel/device_platform/iid/version_code/...）
    ticket_guard_provider: "TicketGuardProvider"   # TEE 静态签能力，真机/已授权环境内生

class TicketGuardProvider(Protocol):
    def headers(self, url: str, body: bytes, ts_ms: int) -> dict[str, str]: ...
    # 返回 bd-ticket-guard-version/-iteration-version/-static-sign/-sec-ts/-client-data/-ree-public-key

def pb_varint(n: int) -> bytes: ...
def pb_field_varint(field: int, value: int) -> bytes: ...

def encode_digg_tlb(aweme_id: int, digg_type: int = 1) -> bytes:
    """field1=aweme_id(varint), field2=digg_type(候选 schema，需登录后 e2e 校准)"""

def encode_collect_tlb(aweme_id: int, item_type: int = 1, action: int = 1) -> bytes:
    """field1=aweme_id, field2=item_type, field3=action(候选 schema)"""

def build_action_url(path: str, common_query: str, device: DeviceProfile) -> str:
    """GET/POST 公共 query = FEED_QUERY + &device_id&iid&cdid"""

def build_action_headers(url: str, method: str, body: bytes, kh: int,
                         session: LoginSession, device: DeviceProfile) -> dict[str, str]:
    """纯算六头(g23_sign.sign_headers) + cookie(会话) + x-common-params-v2(设备态)
       + tt-request-time/x-tt-trace-id + content-type: application/octet-stream
       + bd-ticket-guard-*(ticket_guard_provider) [+ x-tt-dt/x-medusa 若具备]"""

def send_action(action: Literal["like", "collect", "follow"], aweme_id: str,
                session: LoginSession, device: DeviceProfile) -> dict:
    """返回 {http_status, status_code, status_msg}；status_code==0 才算动作成功。"""
```

约束：本仓库**不实现账号登录流程**（passport 登录、验证码、短信、设备注册链路均不在范围内）；登录材料必须由使用者以已授权方式提供，脚本只消费材料构造请求。

---

## 8. 未解清单 / 证据强度 / 边界

未解（字段粒度）：

1. TLB body 的完整字段 schema：目前只验证到 `field1=aweme_id` 可被服务端解码且登录检查先于字段语义校验；`type`/`action`/`channel_id`/`enter_from` 等字段编号**未经对拍**。字段级 schema 需登录态 e2e 才能校准（游客态被登录门挡住）。
2. 登录态下 `bd-ticket-guard-*`（TEE 静态签）与 `x-tt-dt`/`x-medusa` 是否强校验：游客态省略仍到登录门，说明不是首关；登录后是否必需未验证（需要真实登录材料，超出本任务授权范围）。
3. `/aweme/v1/commit/follow/user/` 的 body 字段与响应：仅 ObjC 证据（`requireLogin` + `uploadfollowParams:`），未发包（与点赞同门，省预算）。
4. 分享的「服务端生成短链」能力：全部证据指向「短链由 feed/detail 下发 + 客户端拼装」，但未排除某些分享渠道（模板/H5）走独立接口（settings 未见、二进制未见）；标记为未解但方向明确。
5. 响应码字典：`status_code=8`→用户未登录已实测；`454`→TLB 解码失败（Tengine 层）已实测；其他动作错误码（限流/风控/参数）未收集（未登录无法进入）。

证据强度：

- 端点存在性：**强**（settings 下发配置 + 1 GB 二进制字面量偏移 + ObjC 方法表三源一致）。
- 游客态登录门：**强**（3 次不同请求形状、2 个端点均返回 `status_code=8 用户未登录`，响应头 `bd-tt-error-code: 8` 一致）。
- 请求体编码 = TLB：**强**（form → 454 TLB decode failed；protobuf 线格式 → 200/JSON）。
- 六签名头纯算正确性：**中**（feed e2e 已证；动作端点只证明「未被签名层拒绝」）。
- 分享无服务端 API：**中强**（1 GB 二进制 `/aweme/v1/share` 0 命中 + settings 0 命中 + 只有直播/电商分享旁证）；不排除未加载的独立动态库路径。

边界：

- 未连接设备/模拟器、未使用任何账号；共 6 次线上请求（单 IP、单 endpoint、每变体 ≤3 次、失败即停、无重放、无批量）。
- host 采用抓包同族域 `aweme.snssdk.com`（二进制字面量），未对多 host 做路由枚举。
- 本文件不包含登录流程实现；登录后 e2e 校准属于后续任务（需要真实登录材料与新的请求预算）。
