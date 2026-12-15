# PROTOCOL_E2E — 纯协议纯算客户端 e2e 记录

客户端：`scripts/hkx_client.py`（无真机/无浏览器运行时依赖；curl_cffi `safari15_5` TLS 伪装 + HTTP/2）
判官：响应 `trip[].journey[]` 含所请求 O&D 的 `flight_number` + `departure_date_time` + `fare.adult_fare_details`
（HTTP 200 单独不算通过；400/503/空 trip 均为失败）

## 运行记录（2026-10-28，主机直连 api.hkexpress.com）

| # | O&D | 日期 | 合成设备画像（每次全新） | 结果 | 判官 |
|---|-----|------|------------------------|------|------|
| 1 | HKG→NRT | 2026-11-20 | iPhone15,3 / iOS 15.8.8 / deviceId `32F6E7C1-5E90-4FDA-A7CA-CC227976D4CD` | **PASS** | UO854, 2026-11-20T02:00, 5 项票价（FARE/TAX/G3/I5/YRNREF） |
| 2 | HKG→HND | 2026-12-05 | （第 2 次随机画像） | **PASS** | UO622, 2026-12-05T17:55, 5 项票价 |
| 3a | HKG→ICN | 2026-11-28 | iPhone12,1 / iOS 17.7.2 / `application_code:"APP"`（单变量） | FAIL(400) | 服务器拒绝非法枚举 |
| 3b | HKG→ICN | 2026-11-28 | 同画像改回 `application_code:"IBE"` | **PASS** | UO618, 2026-11-28T07:15, 5 项票价 |

**3/3 判官通过**（3a 为单变量对照，不计入成功数）。

## 每次运行的完整请求链（与真机冷启动链对齐）

1. `GET /i/non-pss-int/public/v1/content-management/list?lang=en-HK&application_code=ALL&channel=app`
   → 200，收取 CDN WAF cookie `bb5eb283…`（真机同款）
2. `GET /_bm/get_params?type=sdk-dci&…deviceId=<新UUID>` + `GET /_bm/get_info?deviceId=<新UUID>`
   → 503（pageguard HTML）——**与真机完全一致**（真机同为 503，见 transcript `ssl=0x28316f6c8` SERVER 流）
3. QM 前置埋点：`POST ingestap.quantummetric.com/horizon/hkexpress?Q=1&…`（deflate DOM 快照）
   + 事件批 `?t=…&N=0&…&U=<新32hex>` → 200（遥测被接收）
4. `POST /i/flt-booking-query/public/v1/availability/search`
   body `{"application_code":"IBE","flights":[{"origin","destination","begin_date"}],
   "currency_code":"HKD","promotion_code":"","passengers":{"adult_count":1,"infant_count":0,"children_count":0}}`
   → 判官

## 关键单变量结论

- `application_code` ∈ {IBE(有效), APP(400 拒绝)}；真机匿名态 `x-signature` 发送字面占位值同样被接受
  （web 发 `dummy` 亦通过）→ 公共端点签名不校验，风控 gate 在限流/hCaptcha 层
- hCaptcha 未触发（<15 次/60s；`X-FLIGHT-SEARCH-HCAPTCHA-RESPONSE` 未发送，仍 PASS）
- QM `ekey` 用合成占位亦被遥测接收（真机为 RSA-2048 密文）→ QM 侧宽松，业务判官不受其影响

## 预算合规

- availability/search 4 次发送全部为不同 O&D/日期（无同字节重复）
- nsk/token 未发送（真机已用满 3 次同字节额度；公共航班查询不需要 NSK）
- 设备零动作；无浏览器运行时依赖

## 产物

- `capture/pp_HKG-NRT_20261120.json`、`pp_HKG-HND_20261205.json`、`pp_HKG-ICN_20261128.json`（设备画像+请求+判官轨迹）
