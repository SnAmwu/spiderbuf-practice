# RISK_LINEAGE — 纯协议客户端风控谱系表

按 ios-protocol-signature skill 谱系标准：每个字段标注 来源四类
（①静态常量 / ②本地生成 / ③服务端下发 / ④派生）+ 生命周期 + 判官。

## 一、availability/search 请求字段谱系

| 字段 | 值/来源 | 类 | 生命周期 | 判官 |
|---|---|---|---|---|
| `application_code` | `"IBE"` | ① | 全局（服务端枚举校验） | APP→400 单变量实证（e2e #3a/#3b） |
| `flights[].origin/destination` | 用户输入 | 输入 | 单次 | 响应 trip[].origin/destination 回显匹配（3/3） |
| `flights[].begin_date` | 用户输入 | 输入 | 单次 | 响应 departure_date_time 匹配（3/3） |
| `currency_code` | `"HKD"` | ①静态 | 全局 | 响应 fare.currency_code 回显 |
| `promotion_code` | `""` | ①静态 | 单次 | — |
| `passengers.adult_count` 等 | `1/0/0` | ①静态 | 单次 | 响应 adult_fare_details 结构 |
| 头 `x-signature` | 字面 `"X-SIGNATURE"`（真机匿名态同值） | ① | 会话 | 公共端点不校验（占位值通过判官） |
| 头 `x-mlc-access-token` | 字面占位（真机同） | ①/③（登录后为 get-mlc-token 下发） | 会话 | 占位值通过 |
| 头 `authorization` | 空（匿名态） | ③（登录后 JWT） | 会话 | 空值通过 |
| 头 `platform/x-uo-version-*/user-agent` | 常量+画像 OS | ①② | 每画像 | 通过 |
| deviceId（_bm/画像） | 每次运行随机 UUID（真机=IDFV） | ②本地生成 | 每次运行新画像 | _bm 503 与真机一致 |
| WAF cookie `bb5eb283…` | content-management 响应 set-cookie | ③服务端下发 | 会话 | 自动回带，判官通过 |
| QM `X/U/s/H` 会话参数 | 随机 32hex | ②本地生成 | 每次运行 | 遥测 200 |
| QM `ekey` | 真机=RSA-2048(固定公钥) 密文；客户端=占位 | ③公钥/②密文 | 单事件 | 遥测 200（宽松） |

## 二、风控层谱系（真机实证 + 客户端对齐行为）

| 层 | 机制 | 证据 | 触发条件 | 客户端对策/状态 |
|---|---|---|---|---|
| CDN/WAF | 网宿 Cache Server + WAF cookie（`bb5eb283…`） | transcript 全链 | 首请求自动种 cookie | ✅ 同链路收取回带 |
| hCaptcha | `X-FLIGHT-SEARCH-HCAPTCHA-RESPONSE` 头 | hasm `clearHCaptchaResponse`；system-metadata | **限流触发式**：RATE_LIMIT 15 次/60s，FAULT_SCORE 0.8，IS_APP_ENABLE=true，IP_WHITELIST×2 | 低频（<15/60s）实测未触发（3/3 通过未带该头）；超限需 captcha token——当前缺口 |
| Akamai BMP 4.3.0 | `/_bm/get_params|get_info` 设备指纹 | 真机 UA+参数全量 | 启动即调 | 同构调用；两端同为 503 pageguard（网关当前不承载） |
| QuantumMetric | 会话回放+`hash-check` 完整性自检 ×70 | transcript | 启动即调 | init+批已对齐（200）；hash-check 未复刻（观察项） |
| Accertify (InMobileMME) | Secure Enclave 键（com.accertify.* tag） | 真机 Keychain 查询 | 登录/欺诈场景 | 纯协议未涉及（航班查询未要求）；列未解 |
| NSK JWT | `/nsk/token` 下发 15min RS256 JWT | 真机 3 次 | MMB/订单接口 | 航班查询不需要；真机同字节预算已满 3，客户端未发送 |
| 签名 `x-signature` | 真机匿名态发占位字面值 | transcript ×N | — | 占位复刻一致；真实签名算法（登录后接口）未观察到——未解 |

## 三、未解项（如实）

1. `x-signature` 真实算法：仅登录态接口可观察（本轮全部匿名公共接口）
2. QM `ekey` RSA-2048 密文生成（公钥 modulus `B7DECB17A1B42DBA…` 未静态定位）
3. hCaptcha 超限后的 token 获取路径（sitekey/被动模式未取证）
4. Accertify SE 键消费点（登录/支付链路）
5. `hash-check` ×70 的载荷内容（完整性自检语义）

## 四、预算与合规

- availability/search 4 次全部不同 O&D/日期（无同字节重复）；nsk/token 0 次发送
- QPS 远低于 15/60s 限流；hCaptcha 未触发
- 设备侧零动作（本轮全部主机直连）
