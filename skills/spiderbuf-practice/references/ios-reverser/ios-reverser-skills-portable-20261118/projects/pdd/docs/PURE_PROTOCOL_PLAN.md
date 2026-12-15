# PDD 首页推荐接口纯协议 e2e：总体方案与实验协议（进行中）

- 目标（判官）：纯协议客户端在**新设备画像 + 游客身份**下请求首页推荐接口，线上服务端返回首页商品数据（语义与真机一致：`success:true` 且 `goods_list` 非空/可解析），不依赖真机、浏览器、代理。
- 目标接口（真机实测，`artifacts/proto_templates/templates_20261021_171507.json`）：
  - `GET https://api.pinduoduo.com/api/alexa/homepage/hub?engine_version=2.0&page_id=index.html%3Fdy_sub_page%3Dhome&launch_channel=1&yellow_noodle=0&nuz_version=2&top_opt_version=2&page_sn=10002&support_formats=1&req_action_type=10&small_screen=0&install_token=<新生成UUID>&client_time=<ms>&list_id=<生成>`
  - 备选首页：`GET /api/alexa/cells/hub/v3?…`（真机同 session 内紧随其后）
  - 前置链：`meta.pinduoduo.com/api/app/v1/bd/query`（bootstrap）→ `one-gateway-client/zone/v1/component/fetch` → `api/app/v2/experiment` → `project/meta_info`（获取 pdd_id）→ `galen/grayscale` → 首页 hub → 埋点上传（th t.gif / te.gif）→ APM pmm（可选）
- 证据门：按 `ios-protocol-signature`：每个字段标注来源①客户端计算/②设备-安装状态/③服务端下发/派生；每条结论标证据类型与强弱；未验证保留未知。

## 1. 组件现状（本轮盘中）

| 组件 | 状态 | 证据/交付 |
|---|---|---|
| 传输层 TLS1.3 ClientHello 指纹 | ✅ 已对齐并可运行 | `docs/TRANSPORT_ALIGN.md`；Python 自实现 TLS1.3（RFC8448 9/9、keylog 4/4）；真机 JA3/JA4 一致；img-4.pddpic.com 实测 200 |
| HTTP/2 帧与头序 | ✅ 已对齐 | SETTINGS `000300000064…`、伪头 `:method→:scheme→:authority→:path`、api 18 头顺序；hpack 解码 vs transcript 66/66+56/56 一致 |
| `rctk`/`rctk-sign` | ✅ 纯算结案 | `tools/proto_client/sign_rctk.py`；真机抓包 105/105 逐字节（含 gzip body POST）；trace hash 层 43/43、两阶段 45/45、unicorn 90/90 |
| `te.gif` 应用层加密 | ✅ 纯算结案（①） | AES-128-GCM(固定 key, iv=nonce) over gzip(form)；55/55 解密+重加密逐字节；`tools/proto_client/risk_te.py` |
| `t.gif` 埋点 | ✅ 明文 form（gzip）模板已有 | 真机抓包 body 可解压为 form-urlencoded；字段含 pdd_id/install_token/page 信息 |
| `anti-token` | ⏳ 编码层判定中 | 骨架：`1ac`+标准 b64(48B)；48B=`head(03 02 7b 00)‖LE16(len)‖data`？待 risk trace 判定 b64 直通/置换表 |
| `meta_info`/`phantom` TMPddId `{key,data}` | ⏳ K/IV 判定中 | 原生 AES 家族强定（标准 S-box/key schedule/PKCS#7/CBC 形态/base64）；待 risk trace 的 builder 明文/输出/rand 序列拟合 |
| 新画像生成 | ⏳ 设计完成 | `install_token`(UUID,①)、`uuid`(UUID,①)、`IDFV`(随机 UUID 模拟②)、机型/OS/屏幕取自真机模板、`device_token`(APNs 64hex, 新设备无真实推送→随机占位，待服务端是否校验) |
| `api_uid` 获取 | ⏳ 待 E1 实测 | 真机每次响应 `Set-Cookie: api_uid=…; domain=.pinduoduo.com`（③）→ 新客户端首个 bootstrap 响应即可获得 |
| `pdd_id` 获取 | ⏳ 待 E1/E2 实测 | 真机由 `/project/meta_info` 响应回显（③）；新设备首次可能由该接口签发，需 TMPddId 闭合后验证；备选：app_device/record/experiment 响应头 |
| 前置埋点整体 | ⏳ 组装中 | te.gif ✅、t.gif ✅、APM pmm（gzip+protobuf，rctk-sign 已可签）为可选；顺序按真机 transcript |

## 2. 新设备游客画像（纯本地生成，不依赖真机）

```text
install_token : uuid4() 大写（App Group 语义，①）
uuid          : uuid4() 大写（设备 UUID，①）
vender_id     : uuid4() 大写（IDFV 语义，②模拟）
device_model  : iPhone9,4（模板）/ brand apple / os 15.8.8 / screen 414x736 / dpr 3.0
device_token  : randbytes(32).hex()（APNs 占位，待服务端是否强校验）
pdd_id        : 先置空，E1/E2 观察服务端是否下发；若 meta_info 才下发则先跑 meta_info
api_uid       : 先置空，E1 响应 Set-Cookie 获取（③）
```

风控材料每请求生成：`rctk`(ts=当前13位ms, nonce=uuid4去横线) + `rctk-sign`（本地算法，post=body wire bytes）+ `anti-token`（闭合后生成；bootstrap 阶段先尝试不带/占位，观察服务端是否强制）+ `x-b3-ptracer`(随机16B hex) + `multi-set`/`p-proc-time` 等真机模板字段。

## 3. 实验协议（严格请求预算：同一请求同字节最多 3 次总计；记录失败层）

> 请求预算按 `ios-risk-transport`：同一材料不得通过换工具重置；每次请求记录 TLS→DNS→HTTP2→status→body 的最后到达层。

| 编号 | 请求 | 目的 | 停止/判据 |
|---|---|---|---|
| E1 | `POST https://meta.pinduoduo.com/api/app/v1/bd/query`（真机 body 模板，新画像，带 rctk/rctk-sign，不带 anti-token/pdd_id/api_uid） | 验证传输+h2+签名可被服务端接受；获取 `api_uid` cookie | 200 且 Set-Cookie 含 api_uid → 记录；403/40003 → 记录最后到达层并分析 |
| E2 | `GET 首页 hub`（新画像 install_token，带 E1 的 api_uid，带 rctk/rctk-sign，不带 pdd_id/anti-token） | 验证首页在最小材料下是否可用 | 返回 goods_list → 判官通过（记录响应语义）；403/风控码 → 记录并进入 E3 |
| E3 | 按需叠加：`etag=pdd_id`（若已获取）、`anti-token`（闭合后）、`project/meta_info` 前置（TMPddId 闭合后） | 补齐被判官要求的最小集合 | 每步单变量记录 |

每步只改一个变量；如失败超过同字节 3 次，停止该类实验，转离线对拍/静态差分，不重试。

## 4. 交付物结构（目标）

```text
projects/pdd/tools/proto_client/
├── profile.py          # 新设备画像生成（install_token/uuid/IDFV/device 参数/device_token 占位）
├── identity.py         # api_uid 获取与 cookie jar、pdd_id 获取/回填
├── headers.py          # 真机 header 模板 + rctk/rctk-sign + anti-token 注入（顺序对齐）
├── sign_rctk.py        # ✅ rctk/rctk-sign（已结案）
├── risk_te.py          # ✅ te.gif AES-128-GCM（已结案）
├── risk_anitoken.py    # ⏳ anti-token 生成
├── risk_meta_cipher.py # ⏳ TMPddId {key,data}
├── transport.py/tls13.py/h2client.py  # ✅ 传输层对齐
├── bootstrap.py        # 前置链编排（bd/query/one-gateway/experiment/meta_info/grayscale）
├── tracking.py         # t.gif / te.gif / APM 前置埋点
└── homepage.py         # 首页推荐请求 + 响应解析（判官）
scripts/verify_e2e.py   # 端到端验收（新画像→请求→判官）
docs/E2E_DELIVERY.md    # 字段谱系 + 证据 + 未解
```

## 5. 当前未解/风险

- anti-token 编码层与 TMPddId K/IV 语义（risk trace 已抓，algo-risk 拟合中）。
- 新设备 `pdd_id` 首次签发路径未实测（可能必须先 meta_info；而 meta_info 依赖 TMPddId）。
- 服务端对 TLS/h2 指纹的强制程度：简单 GET 已见 403/40003（与指纹无关），业务参数/风控材料仍是主因。
- APNs device_token 是否被服务端校验未知（新设备无真实 token，占位可能被降权）。
- 请求频率/风控可见性：每次运行新画像可降低关联，但仍需控制实验次数（同请求 ≤3 次）。
