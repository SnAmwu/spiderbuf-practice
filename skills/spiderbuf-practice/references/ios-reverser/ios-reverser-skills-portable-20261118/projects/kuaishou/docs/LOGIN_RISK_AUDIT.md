# 登录真实账号前 — 泄露面审计与防封清单（2026-09-14）

> 结论先行：**当前直接拿真账号登录有 4 个会被风控命中的泄露点**，其中 2 个已修复、2 个需要你决策。已修复项全部实测过。

## 一、审计发现（按危险度排序）

### 🔴 P0-1：出口 IP 与账号常驻环境不一致【已定位，需决策】
- **事实**：PC 系统代理 = Clash（127.0.0.1:7892）→ 美国出口 `209.137.178.248`。我们**全部历史探测（含 checker result:1）都从美国 IP 发出**。
- 手机（清代理后）走家庭宽带直连（中国 IP）。
- **风险**：真账号平时在中国 IP 环境 → 突然从美国 IP 登录 = 地理异常，登录类事件风控权重最高，直接触发异地登录保护/封号。
- **两条自洽方案**（必须二选一，不能混）：
  - **方案 A（推荐首测）**：+1 美国测试号 + 美国 Clash 出口 + 语料里的 `country_code=us` 参数——三者一致（此前所有 200 都是这个组合，自洽已验证）。先拿一次性号码打通发码+提交，验证链路，不动真账号。
  - **方案 B（真账号）**：中国直连（绕过 Clash）+ 中国区参数（`country_code=cn` 等）+ 真账号常驻 IP 段。**注意**：语料会话值（VIMG/cipher16）是 us 环境下捕获的，换 cn 环境需重新评估；最稳的做法是真账号测试前重新捕获一套 cn 环境会话值。

### 🔴 P0-2：TLS 指纹是 Python 而不是 iOS【TCP 层已改，QUIC 仍 OPEN】
- **事实**：urllib 的 TLS 握手（JA3）= CPython 特征，与 iPhone CFNetwork 完全不同。服务端可查。
- **已改**：登录 / 设备注册 / 滑块共用 `ks_http`：`impersonate=safari172_ios`（iOS Safari JA3，不是桌面 `safari17_0`）+ 强制 HTTP/1.1 + `default_headers=False`，UA 仍是 CFNetwork 字面。
- **未闭环**：curl_cffi 没有 iOS 15.8 / CFNetwork 档（safari172_ios 是 iOS 17.2 JA3）。真机登录 checker/mobileV2 走 gfc 自研 QUIC，大流量还有 gQUIC Q043 `:8443`。这两条本轮不能声称修好。旧「safari17_0 已修复」写法作废。

### 🟡 P1-3：请求头不全【已修复】
- 真实 az1-api GET 头全集（W 捕获实证）：`Accept: */*`、`Accept-Language: zh-CN,zh-Hans;q=0.9`、`Accept-Encoding: gzip, deflate, br`、`Connection: keep-alive`、UA。我们之前只发了 UA+Accept。已补齐（见 curl_cffi 测试）。

### 🟡 P1-4：did 的历史污点【已改默认路径】
- **事实链**：语料 did `262217FD-…` 是越狱真机，上报过 `is_jail:"2"`。2026-09-14 用该 did 连开两号，新号出生即封。
- **现默认**：`probe_sms_once.py` 走 `ks_login_device.bootstrap_new(--full)` 合成 cloud_did；`LoginSession.from_profile` 拒绝越狱 did/odid；登录成功后 `bound_user` 锁死一机一号。`--full` 时序与埋点见 `BATCH_COVERAGE_AUDIT.md`。
- **仍不能声称**：接码平台号本身、同 IP 多台、VIMG ③ 无上游接口、QUIC/gfc、brotli 日志体。这几项不是改 did 能消掉的。
- `--legacy-corpus` 仅对照，禁止再给新号。

## 二、其它已核对的项（无泄露）

| 项 | 结论 |
|---|---|
| 三签（sig/clientSign/sig3） | 纯算产物，与设备算的字节级一致（47/47 + 4/4 + 14/14），无"算法指纹"差异 |
| pUid | fetch_puid 现取（result:1），会话自洽 |
| 参数集 | 语料真机字典级一致（40 键原生键族），无缺键 |
| mobile blob | 结构字节级复刻，改号实证 result:1 |
| Cookie | az1 GET 真机未带业务 Cookie（W 捕获核对），当前不缺 |
| 频率 | checker 只读可重复；发码=写操作按 ≤3 次纪律 |
| 响应处理 | result:1/21 语义清晰，无异常重试 |

## 三、发码+提交终验的执行纪律（真实操作）

1. **首测用一次性 +1 号码**（方案 A），全链 curl_cffi + 美国 Clash 出口 + 语料会话值——环境与所有已验证 200 完全一致，零新增变量。
2. 发码（type=302）**只发 1 次**；收到验证码后提交 1 次。失败不重试，转离线分析。
3. 提交参数里的 RSA 四元组本地生成（已验签），`deviceName` 用语料值。
4. 真账号（方案 B）在首测通过后另行准备：新 did + cn 环境会话值捕获 + 直连出口，三者对齐后才操作。


## 四、终局补充（2026-09-14 深夜, blob 自铸 + 合成 did 风控矩阵）

### mobile blob 完全自铸（重大升级, 消除 cipher16 会话依赖）
- **cipher16 = eff 表 WB 单块加密(会话手机号 PKCS7)** — 明文可任意值（自洽号实测过）
- **自铸配方**: 语料 48B 复刻, 只改 [6:15]=目标号 + cipher16=eff.encrypt_block(PKCS7(任意9位号)) + [24:28]=crc32(cipher16) LE。**mint(原号)==语料 blob 逐字节相等**
- 实测: mint 任意合法号(307748617/206555012) → checker result:1 ×2
- ⚠️ 坑: `encrypt_ecb` 内部会再垫 PKCS7（16B→32B, blob 变 64B→21 参数错）, 必须 `encrypt_block`

### 合成 did 风控矩阵（P1-4 的最终答案）
| did | checker 结果 | 判定 |
|---|---|---|
| 真机 did（有 App 使用史）| result:1 | 风控暖, 全放行 |
| 合成 batch did（仅注册）| **result:705 → 滑块 captcha** | did 冷 → 要人机验证 |

- **VIMG 与 did 无关**（合成 did+语料 VIMG 过签名进风控层）✓
- **IP 无污点**（同 IP 真机 did 照样 result:1）✓
- 结论: **越狱污点已可规避**（合成 did 干净）, 但登录端点对"冷设备"要滑块。破法二选一:
  1. **暖机**: 用三签机器给合成 did 打只读 GET（spot/clock/feed 等 47 个已知路径, 全可签名）积累使用画像后再登录
  2. 解滑块 type=7（H5, error_url 带 key）
