# X 12.39 纯协议客户端 — 阶段记录 (冷链已闭, onboarding 门控待破)

交付物: `scripts/x_proto_client.py` (画像+OAuth1+冷链+TLS对齐) / `scripts/ja3parse.py` / `scripts/tee_proxy.py`
判官设定: 纯算客户端 e2e 建号成功 (服务端语义); 当前推进到 guest 激活全通, onboarding flow 起步被服务端门控。

## 1. 已闭合 (纯算, 零真机依赖)
| 步骤 | 结果 | 备注 |
|---|---|---|
| TLS 指纹 | **五面全等** (ciphers/ext/curves/formats/ALPN, GREASE 盲化) | selftest `x_proto_client.py tls`; curl_cffi safari15_5+ja3 覆写; 真机基准=17 份 ClientHello (tee_proxy 抓, artifacts/clienthello/) |
| 设备 JA3 | `b76d503360ae441d410a85a7f8d648ab` | 与 yidui 真机相同 (同设备同栈), yidui 的 JA3 配置整体复用 |
| 新画像生成 | 每次运行全新 x-client-uuid 等 | 注册前 deviceid 全零 (真机观测口径) |
| POST /oauth2/token | **200** (Basic ck:CS) | 头序=真机线序 |
| POST /1.1/guest/activate.json | **200 → guest_token** | 例: 2117270141960679484, 纯客户端所得 |
| OAuth 1.0a 签名器 | 真机样本逐字节对拍 ✓ | consumer-only, 无 body hash |
| h2 | ALPN h2 | nghttp2 SETTINGS 与 CFNetwork(2MB 窗口+100 流+WU 40960) 有差 — 对齐 TODO |

## 2. onboarding 探针 (A–G, 每发唯一请求一次)
端点: `POST /1.1/onboarding/task.json?api_version=5&known_device_token=…&sim_country_code=…&subtask_versions=…&component_versions=…` (query 族由静态钉死), body `{"flow_name":…}` + 后续 `flow_token/subtask_inputs`。

| 发 | 内容 | 响应 |
|---|---|---|
| A | body 顶层 flow_name=welcome_flow | 400 `366 no flow by name welcome_flow` |
| B | input_flow_data 包裹 | 400 `357 flow_name/token need to be defined` + `input_flow_data 只许首发` → 形状指路 |
| C | flow_name=signup | 400 `366 signup:no_employee is currently not accessible` |
| D | flow_name=welcome | 同 C (`:no_employee`) |
| E | + 全 query 族 | 同 C |
| F | flow_name=login | 400 `366 login is currently not accessible` (**无** :no_employee) |
| G | known_device_token=run8 integrity JWT + uuid 对齐 | 同 C — **token 不开闸** |

**结论**: 366 的名字校验能分辨真名/假名 → 请求形状正确; signup/welcome/login 三个真 flow 全部 "not accessible" → **会话级/门控级拦截**, 与请求形状、integrity JWT 无关。领先假设=**出口 IP 声誉** (clash 机房节点的 guest 禁入注册流); 次候选=前置埋点 (jot) 缺席计数。

## 3. 待破缺口与区分实验 (按优先级)
1. **IP 门判别**: 同 clash 出口下真机点一次"创建账号"(钩在) —
   - 真机能开 flow → 缺的是埋点/token 上下文 (从参照抓包直接抄序列);
   - 真机也被拦 → IP 门坐实 → 需住宅出口节点 (用户提供 clash 节点或直连代理)。
2. **参照注册全链抓包** (虚拟号走完) → onboarding subtask 序列 / known_device_token 真值 / jot 埋点节奏 / 建号请求体 — 一次抓包解全部剩余未知。
3. 埋点面已知锚点: `POST /1.1/jot/client_event` (X 自有), firelog (Firebase batchlog, run8 有样本), scribe.2.sqlite 本地队列; scribe 前置事件清单待参照抓包。
4. h2 SETTINGS 精确对齐 (必要时自管 h2 栈)。

## 5. 附: attestation 链静态补强 (XServiceLibraries 0x3615180-0x3615300)
`attest_payload_signing` / `device_token_request` / `appAttestation-token-` / `attest_token_exchange` / `attest_exchange_nonce_generation` / `untrusted_device` / `appAttestation-lock3-`(Keychain 服务名) — App Attest→设备 token 交换链 + `untrusted_device` 状态值; 邻近有 XOR 混淆常量串 (03615320+)。若 IP 门排除后 flow 仍要求 known_device_token, 该链为硬依赖 (需 Apple SE 出证) — 届时按风控谱系披露为设备依赖项。

## 4. 真机空白登录页判别 (2026-11-02 深夜, 等待出口切换)
| 实验 | 结果 |
|---|---|
| spawn+hook (run9/12) | 登录页空白; 冷链 200 (oauth2/guest/settings/firelog), **无 attestation, 无 task.json** |
| 正常拉起+hook (run10) | 同空白 |
| **无 frida 干净拉起 (screen_clean.png)** | **同空白** → 排除 hook 因素 |
| pf 阻 UDP443 (run11) | 无变化 → **排除 QUIC 传输假设**; pf 已撤 |
| attestation 跨 run | 仅 run8 (装机首启) 出现, 之后全部缺席 — 与 JWT(1h) 过期+刷新链未再成功的时线吻合 |
| firelog 埋点结构 | gzip+protobuf batchlog: client_info{os 15.8.8, app_ver "20", country **US**(出口侧证), device iPhone9,4, lang zh-Hans, app_id}, 每批≥2 log_event, event_time_ms |

**结论**: 登录页内容=服务端 onboarding flow; 该 flow 对本出口会话 366 拒绝, 真机与纯客户端同拦 → 等待 Clash 出口切换后纯客户端复测 signup (30s 出结果)。
