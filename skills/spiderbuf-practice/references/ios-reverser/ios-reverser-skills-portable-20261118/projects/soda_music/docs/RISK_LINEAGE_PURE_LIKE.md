# 纯协议点赞风控谱系标准（RISK_LINEAGE_PURE_LIKE）

> 依据项目 `ios-protocol-signature` 谱系纪律：字段按 **生产者 → 存储 → 消费者** 追踪；结论标注 **证据类型 × 强度**；
> **参与 ≠ 必要**；客户端持久化 ≠ 服务端入库/消费；硬件保护 ≠ 不可调用。本文件是纯协议点赞（新设备/新画像/无真机）的判官与谱系标准。

## 1. 判官与证据等级

### 1.1 业务判官（唯一算数）

- **A（请求被受理）**：点赞请求 HTTP 200 且响应 `added_to_liked_playlist == true`、`collected_media` 含目标 track。
- **B（状态落地）**：紧随的 `POST /luna/media_v2`（`scene=collect_action_refetch`）响应中
  `media[0].entity.track_wrapper.track.state.is_collected == true`。
- **C（对端聚合）**：`/luna/me/collection/media` 列表接口或「我喜欢的音乐」playlist（id 7610278551736336426）`count_tracks` 增加。
- 辅助信号（不算通过）：`x-tt-logid` 返回、服务端 trace、客户端 SDK callback、HTTP 200 本身、局部签名对拍。

> 真机 3 次点赞基线（`docs/LIKE_CHAIN_20261021.md`）：A/B 均成立，C 的 count_tracks 1→2→3。
> 注意：`stats.count_collected` 是全局聚合值，非严格 +1（基线观测 +6/+3/0），**不能作为单次点赞判据**。

### 1.2 证据类型与强度（本谱系统一口径）

| 等级 | 定义 | 例子 |
| --- | --- | --- |
| E1 直接抓包（最强） | 明文层完整请求/响应 + 字段级对齐 | 点赞链 h2 明文、`x-ss-stub=MD5(body)` 3/3 |
| E2 运行期直接观测 | hook 命中/内存结构/调用栈，能证明生产者与消费者 | TTNetworkManager filter 原地改写 request；运行期头配置表 |
| E3 静态定位 | VA/offset 级函数/方法/字符串，能证明代码存在与调用关系 | TicketGuard 方法链、MSSDK 解码器、CFF 还原 |
| E4 推断（最弱） | 结构/命名/上下文推断，无直接生产/消费证据 | "x-medusa 可能来自 MSSDK dict"、"服务端配置驱动" |

规则：任何"已对齐/已必要"结论至少 E2 或 E1+E3 交叉；E4 只能写入"候选/待证"。

## 2. 字段谱系表（点赞请求）

> 全部字段须在纯协议客户端中标记：`local_compute`（客户端算出）/ `device_stored`（设备持久化状态）/ `server_issued`（服务端下发）/ `unknown`。
> 当前状态：`docs/STATIC_20261021.md` §4、`docs/DYNAMIC_20261021.md` §2、`docs/STATIC_CONFIG_20261021.md`。

| 字段/头 | 生产者 | 存储 | 消费者 | 证据 | 纯算状态 |
| --- | --- | --- | --- | --- | --- |
| `:method/:authority/:scheme/:path`（含公共 query） | 客户端请求构造 | — | TTNet | E1（头顺序/query 与真机一致） | ✅ 模板已导出（templates.json） |
| `x-common-params-v2` | 客户端（公共参数序列化） | — | TTNet | E1/E3（0x10d30c508 等引用；与 URL query 同源） | ✅ 可从模板重建 |
| body JSON（collect_action/scene/ab_param/media） | 客户端（Swift protobuf STNetProto.CollectMediaListRequest 序列化为 JSON） | — | 服务端业务 | E1（3 次原文）+ E3（proto 描述块） | ✅ body.py |
| `x-ss-stub` | 客户端 = 大写 MD5(body) | — | TTNet/服务端 | E1 3/3 字节级 | ✅ 已实现 |
| `x-khronos` / `tt-request-time` | 客户端时间 | — | TTNet/服务端 | E1（秒/毫秒） | ✅ 已实现 |
| `x-tt-token` / `x-tt-token-supplement` / `session-tlb-tag` / `token-tlb-tag` | 账号 SDK（客户端持有 session/token） | Keychain/内存 | TTNet/TicketGuard | E1/E3（TTAccountTokenManager 等） | ⚠️ 依赖账号会话（B3） |
| Cookie（sessionid/sid_guard/uid_tt/install_id 等） | 登录/注册会话 | 客户端 cookie 存储 | 服务端鉴权 | E1（x-ss-cookie 与 Set-Cookie 同源） | ⚠️ 依赖账号会话（B3） |
| `bd-ticket-guard-client-cert` | 服务端签发/设备证书链（TEE/REE） | Keychain/客户端 | TicketGuard/TTNet | E3（BDTGCertLoader/Manager）+ E2 待对拍 | ❌ B2 |
| `bd-ticket-guard-client-data`（req_sign/ts_sign/req_content/timestamp） | 客户端 TicketGuard：`reqSignContentWithPath:ticket:timestamp:` + SecKey 签名 | —（一次性） | 服务端 TicketGuard | E3（0x109ef9830/0x109ef991c）+ E1（req_content 形态） | ❌ B2 |
| `bd-ticket-guard-static-sign/ts-sign` | BDTGTeeStaticSignModule（TEE） | — | 服务端 | E3（0x109eef918） | ❌ B2（TEE 路径可能不可纯算，需确认 REE 替代） |
| `bd-ticket-guard-key-sign` | TTAccountSettingManager extraHeader | — | 服务端 | E1/E3 | ⚠️ 待对拍 |
| `bd-ticket-guard-*` 其余（version/iteration/sec-ts/ree-public-key） | 客户端/TicketGuard | — | 服务端 | E1/E3 | ⚠️ 部分可静态构造，需运行期对拍 |
| `x-argus` | 客户端安全 SDK/MSSDK（同源生成器） | — | 服务端风控 | E2（运行期 filter 注入）+ E4（算法未解） | ❌ B1 |
| `x-medusa` | 同上（前 4B == x-argus 4B） | — | 服务端风控 | E2（运行期表/头值）+ E4 | ❌ B1 |
| `x-helios` | 同上 | — | 服务端风控 | E2 + E4 | ❌ B1 |
| `x-gorgon` / `x-ladon` / `x-tython` / `x-ss-req-ticket` | TTNet 头名单函数（0x10d30c508 清理表） | — | TTNet/服务端 | E1/E3（名字）+ 生成值未证 | ❌/⚠️ |
| `user-agent`、`content-type`、`accept-encoding`、`x-luna-*`、`x-bd-kmsv`、`x-neptune`、`x-security-argus` 等 App 头 | 客户端常量/配置 | — | TTNet/服务端 | E1（模板逐字节） | ✅ 从 templates 重建 |

## 3. 前置埋点/启动链谱系（必要集待 A/B）

`artifacts/pure_client/templates.json.pre_like_chain`（169 条）候选分类：

| 类 | flow（示例） | 推测作用 | 证据 | 必要性状态 |
| --- | --- | --- | --- | --- |
| 设备注册/启动 | `/service/2/device_register/`、`/luna/launch`、`/luna/launch/device`、`/passport/token/beat/v2/` | 设备身份、会话 | E1（真机顺序） | 可能必要（B3 一并验证） |
| 配置/下发 | `/service/settings/v3/`、`/get_domains/v5/`、`/gkx/api/settings/v3`、TNC | 域名调度/配置 | E1 | 待 A/B |
| 业务上下文 | `/luna/card`（`user_action.action_type="digg"`）、`/luna/media-stats`、`/luna/comments`、`/luna/media_v2` | 点赞 UI/媒体状态 | E1 | **card 与点赞强相关（3/3 一一对应）**，疑必要 |
| 行为/埋点上报 | `/luna/action`（actions[]）、`log5-lq/.../app_log`、`mon.zijieapi.com/collect/`、`/aweme/v1/aweme/stats/` | 行为序列/风控画像 | E1/E2 | 未知（B4） |
| 广告/商业化 | `/luna/ads/*`、`/luna/commerce/*`、`/luna/advert/*` | 与点赞无直接关系 | E1 | 可裁 |

规则：裁剪实验按 E1..En 单变量，记录每次"最后到达层"与 A/B 判官；**不得把 200 当必要证据**。
前置埋点若要服务端判官接受，必须在 M4/M5 用 A/B 判官验证，不做"看起来像"的假设。

## 4. 新设备/新画像谱系

| 字段 | 生产者 | 存储 | 消费者 | 证据 | 纯算方案 |
| --- | --- | --- | --- | --- | --- |
| `device_id`/`iid`/`install_id`/`cdid` | 客户端首次启动生成 | 客户端持久化 | TTNet query/头、服务端 | E1（真机值）+ E3（生成路径待定） | 本地随机/规则生成（profile.py，先占位） |
| IDFA/IDFV/openudid 等 | 系统（真机） | 客户端 | 画像/风控 | E1（真机值） | 纯协议模拟 UUID/固定值（需 A/B 风控验证） |
| `x-tt-token`/session | 账号登录/注册服务端下发 | Keychain/cookie | 每请求鉴权 | E1 | 需 B3（新设备登录/注册） |
| ticket/证书 | 服务端 TicketGuard 下发/设备生成 | Keychain | TicketGuard 签名 | E3 | 需 B2 |
| 出口 IP | 网络出口 | — | 服务端风控 | E1（x-request-ip/抓包出口） | 出口池选择需与画像地区一致（B6） |

## 5. 验收门（G0–G4，缺一不算 e2e）

| 门 | 条件 | 证据要求 |
| --- | --- | --- |
| G0 传输/网络对齐 | TLS JA3 + h2 SETTINGS + 伪头/头顺序 + body 与模板一致 | `pure_client/validate_parity.py` 报告全绿 |
| G1 纯算材料完整 | 所有标记 ❌ 的字段闭环（B1/B2）或提供等价的纯算实现；每个生成值有同输入对拍证据 | provider 单测 + 对拍 JSON（设备值 vs 纯算值逐字节） |
| G2 新设备可用 | 新画像完成注册/会话，服务端下发可用 token；无真机参与 | 注册链 transcript + token 使用成功 |
| G3 点赞受理 | A 判官成立（200 + `added_to_liked_playlist=true`） | 完整请求/响应 + logid |
| G4 状态落地 | B 判官成立（refetch `is_collected=true`），并做一次 C 判官（playlist count） | refetch flow + playlist 查询 |

## 6. 实验纪律与止损

- 同一请求同字节 **≤3 次**（含首次）；漂移更早停；一次性材料（ticket/challenge）不重放。
- 每次请求记录：TLS→DNS→HTTP2→status→body 的**最后到达层**；空响应/200 不等于通过。
- 单变量：新设备/新画像、签名 provider、前置集、出口 IP 一次只改一个；差异必须可归因。
- 设备/账号风险信号（验证码、403/限流、点赞消失、账号异常）出现即停该臂，保留证据，不做"再试一次"式重放。
- 所有纯算 provider 必须有同输入对拍（设备运行期值 vs 本地计算值）才可进入 G1；无对拍只算 E4。

## 7. 当前谱系结论（一句话）

点赞业务链（API/body/响应语义/传输/h2/头顺序）已对齐；**风控材料中 TicketGuard（B2）与 argus/gorgon/medusa/helios（B1）是纯算 e2e 的两个硬缺口**；前置埋点与设备注册链是工程缺口（B3/B4）；其余字段可模板化。
