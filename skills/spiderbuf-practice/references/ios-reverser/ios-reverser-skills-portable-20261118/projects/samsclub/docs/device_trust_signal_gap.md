# 设备「非信任」根因：配套信号缺口（不是只差 QIMEI/同盾壳）

- **日期**: 2026-08-04
- **前提**: 用户判断正确——当前纯协议「注册」被业务侧标成**非信任/低质设备**；`profile.json code=000` 只证明同盾**收了包**，不证明**设备画像可信**。
- **对照**:
  - live 可 commit 设备：`device-id=9dc03dd0…a70c` + 真机 longbox + 完整头（`device-token`/`X-UNIQ`/geo…）
  - 本地 bootstrap 样本：`artifacts/forged_device_session.json`（**短 box、空 auth、无 device-token、extra={}**）
  - 同盾字节差：[`tongdun_forge_vs_live_gap.md`](tongdun_forge_vs_live_gap.md)
  - 注册协议对齐：[`device_reg_qimei_tongdun_align.md`](device_reg_qimei_tongdun_align.md)

---

## 0. 一句话

```
可信设备 ≠ QIMEI + 同盾 tokenId
可信设备 = 一整张「身份星座」在多通道自洽 + 同盾 plain 是真 collect 质量 + 会话/推送/绑定有履历
```

我们现在的 `bootstrap_new_device` **只点亮了星座里 2～3 颗星**，其余要么空、要么随机、要么与 live 真机信号**串台**（拿真机 `device-token`/`auth` 配 forge box）。

---

## 1. 实证：本地 bootstrap 实际产出了什么

`artifacts/forged_device_session.json`：

| 字段 | 值 | 问题 |
|------|-----|------|
| `device_id` | 新 QIMEI `31f21d59…` | ✅ 唯一真正新注册的 |
| `blackbox` | **`5IPV…` 短 box** | ❌ 连 longbox 都不是 |
| `tongdun_param.UUID` | = 新 QIMEI | ✅ 成对，但 box 弱 |
| `auth_token` | `""` | ❌ 无登录/无会员绑定 |
| `fc_uuid` | 随机 32 hex | ⚠️ 与 OpenUDID/友盟无关联 |
| `idfv` | 新 UUID | ⚠️ 未写入同盾 plain 全槽以外的其它 SDK |
| `device-token` | **缺失** | ❌ live commit 必带 |
| `X-UNIQ` | **缺失** | ❌ live commit 必带 |
| `extra` | `{}` | ❌ 无 geo / bind / umeng / pns |
| sbt | 有种子 | ✅ 仅网关签名 |

`SamSession.bootstrap_new_device` 代码路径同样**只做**：

1. `register_qimei`
2. `build_tongdun_param_long(forge=True)`（或 short）
3. 可选 seed sbt  

**不做**：device-token、X-UNIQ、fc_uuid 与 OpenUDID 对齐、会员 bind、友盟/灯塔/PNS 上报、同盾 plain 环境位、登录换票。

---

## 2. Live 可信设备「身份星座」（必须自洽的一套）

真机冷启动 + 登录 + 下单，服务端能交叉看到的标识（同一物理机应同源）：

```
                    ┌──────────── IDFV (UUID) ────────────┐
                    │  QIMEI body.idfv                    │
                    │  同盾 plain idfv×N 槽                │
                    │  友盟 #h / #itr idfv                 │
                    └───────────────┬─────────────────────┘
                                    │
┌──────── QIMEI q36 ────────────────┼──────── device-id header ──┐
│  snowflake 下发                    │  tongDunReportData.UUID    │
│  st 预像                           │  SCReportTool getIMEI      │
└───────────────────────────────────┼────────────────────────────┘
                                    │
┌──────── OpenUDID ─────────────────┼── 友盟 #dd / 本地 prefs ───┐
│  0fbc9404…a6136f（本机 live）      │  与 fc_uuid **不同族**      │
└───────────────────────────────────┼────────────────────────────┘
                                    │
┌──────── fc_uuid ──────────────────┼── treq-id 前缀 ────────────┐
│  cfedb573…a5445dd2（本机 live）    │  会话级稳定，非每请求随机    │
└───────────────────────────────────┼────────────────────────────┘
                                    │
┌──────── X-UNIQ ───────────────────┼── 16B b64，会话稳定 ───────┐
│  ivH+KShpIajva4TlbYah/g==（live） │  不进 st，但 commit 头有    │
└───────────────────────────────────┼────────────────────────────┘
                                    │
┌──────── device-token v2 ──────────┼── TPNS 密封 ~231B ─────────┐
│  v2:UKoB…（live 必带）            │  结构未拆；与推送注册绑定    │
└───────────────────────────────────┼────────────────────────────┘
                                    │
┌──────── 同盾 tokenId ─────────────┼── plain 真 collect ────────┐
│  4IPV/5IPV… profile 下发          │  seed/blob/81 字段/环境位   │
│  publicParams.blackbox            │  JB=NO、ram、传感器、安装表  │
└───────────────────────────────────┼────────────────────────────┘
                                    │
┌──────── 会员 bind.deviceId ───────┼── AES 后 64-hex digest ────┐
│  ≠ 明文 QIMEI                     │  key=tencent_smmember       │
│  服务端用 session device-id 认 current │  列表 isCurrentDevice   │
└───────────────────────────────────┼────────────────────────────┘
                                    │
┌──────── auth-token / uid ─────────┼── 登录会话 ────────────────┐
│  与地址履历、绑设备、支付强绑定    │  空 auth = 游客，无信任分   │
└───────────────────────────────────┼────────────────────────────┘
                                    │
┌──────── 并行 SDK 指纹 ────────────┼────────────────────────────┐
│  友盟 unify_logs #h（jail/mod/umid/mc）                         │
│  友盟 utoken updateZdata（仍密）                                │
│  阿里 PNS uniqueId + TerminalInfo                               │
│  Bugly / 灯塔 beacon（加密上报）                                │
│  geo：lat/lng ↔ cityCode ↔ bind IP 城 ↔ 地址                   │
└─────────────────────────────────────────────────────────────────┘
```

### 2.1 Live 本机锚点（采样）

| 信号 | Live 值（本机） | 本地 forge 现状 |
|------|-----------------|-----------------|
| device-id / QIMEI | `9dc03dd0235974c37183588c00001bf1a70c` | 可新注册 ✅ |
| IDFV | `BC380FD9-E402-4813-9C8A-1F6F9E16E2DC` | 可新造，但**未灌进除 QIMEI/TD 外通道** |
| OpenUDID | `0fbc9404535c6edf87f57279d3e11b6729a6136f` | **未建模** |
| fc_uuid / treq 前缀 | `cfedb5736fcc4d3e8d472aa5a5445dd2` | 随机新 hex，**与 OpenUDID/友盟无链** |
| X-UNIQ | `ivH+KShpIajva4TlbYah/g==` | bootstrap **不生成** |
| device-token | `v2:UKoB…` ~231B | **STRUCTURE_OPEN，未伪造** |
| 同盾 box | 真 collect → tokenId | 浅 XOR template → 000 但**低质** |
| bind deviceId plain | `c7daf45a…0e2aea`（64 hex） | 算法/输入 **未还原**（只解了列表密文） |
| auth-token | 登录种子 | forge 会话常空 / 或**盗用真机会话**造成串台 |
| 友盟 #jail | `"NO"` | 真机 JB 采集曾要 hook；template 含 JB 机痕迹风险 |
| geo | 头/地址/bind IP 可能不一致 | 乱配加重 ADDR_PROXY |

---

## 3. 同盾 plain：为什么「000 仍非信任」

详见 [`tongdun_forge_vs_live_gap.md`](tongdun_forge_vs_live_gap.md)。要点：

| 项 | 含义 |
|----|------|
| live vs template body | 语义可同，**seed/blob/XOR key 每 collect 全变**；byte-diff≈90% 正常 |
| 当前 forge | 只改 UUID/model/ts；**seed/blob/目录/环境字段原样 replay** |
| profile 000 | 服务端能 decrypt + 粗结构/partner 校验通过 |
| 业务信任分 | commit 读的是 tokenId 背后**画像/行为分**，不是 code 字符串 |
| 未补字段（高嫌疑） | JB 位、ram/sysctl、传感器、安装列表、boot/磁盘、WiFi BSSID、更多 hex id、**seed/blob 与 payload 的密码学绑定** |

> 用 **JB 真机 collect 当 template** 再只换 UUID，等于向同盾声明「这台越狱机换了皮」——profile 仍可能 000，**信任分更差**。

两次 live collect 互比：seed/blob **必变**；我们却冻结一枚 blob 重放 → 服务端侧像「同一采集会话复印件」。

---

## 4. 配套通道缺口（按对「设备信任」嫌疑排序）

### P0 — 已证实或强相关

| # | 信号 | 状态 | 缺口 |
|---|------|------|------|
| 1 | **同盾 plain 真 collect 质量** | 浅 forge | 81 字段 encoder / 环境位 / 新鲜 seed-blob |
| 2 | **tongDunReportData.UUID≡device-id** | 代码已成对 | 若手搓仍可能拆对 |
| 3 | **auth-token 与 device-id 同生** | 常串台 | 新设备应走登录/绑卡，而不是「新 QIMEI + 旧 auth」 |
| 4 | **device-token v2** | 未还原 | live commit 头必有；bootstrap 全无 |
| 5 | **禁止短 box 进结算** | forge 样本用过短 box | 结算至少 longbox tokenId |

### P1 — 高嫌疑配套身份

| # | 信号 | 状态 | 缺口 |
|---|------|------|------|
| 6 | **X-UNIQ** | 16B 随机已理解 | 需**会话稳定**写入所有业务头 |
| 7 | **fc_uuid ↔ treq-id** | 随机 | 应与设备稳定 id 派生或持久化，避免每 bootstrap 漂 |
| 8 | **会员 bind deviceId** | 密文已解 | plain=64hex **digest 输入未知**（是否 SHA256(qimei\|idfv\|…) 待证）；新设备是否要 `device/refresh` 或登录触发 bind |
| 9 | **IDFV 跨 SDK 一致** | 仅 QIMEI/TD | 友盟 #h、PNS、Keychain 应用同一 IDFV |
| 10 | **geo / IP / bind 城** | 乱 | bind 显示长沙、头曾上海/天津 → 代下单/异常加权 |

### P2 — 并行指纹（冷启动会发，信任加权未知）

| # | 信号 | 状态 |
|---|------|------|
| 11 | 友盟 unify_logs #h | 明文已解；**未在 bootstrap 重放且 id 对齐** |
| 12 | 友盟 utoken updateZdata | 二进制未解 |
| 13 | 阿里 PNS TerminalInfo | 设备 JSON 明文 OK；k/c 密封 |
| 14 | Bugly / 灯塔 | 加密未解 |
| 15 | OpenUDID / umid / ana_open_udid | 本地有值，协议侧未统一建模 |

### P3 — 非根因（已排除或弱）

| 信号 | 结论 |
|------|------|
| st/sbt | ✅ 已还原；网关过 |
| settle/check 字段 | ✅ forge box 也能过 |
| 会员未 bind current | 本号 live QIMEI 已是 isCurrent；**新 QIMEI 另说** |
| gray phone | 空串，非门 |

---

## 5. 典型错误形态（我们正在踩的）

### 形态 A — 「只有身份证号」

```
新 QIMEI + (短 box | 浅 longbox) + 空 auth + 无 device-token
→ 注册协议成功，业务侧：陌生游客设备，信任分≈0
```

### 形态 B — 「身份证贴在别人脸上」（串台）

```
新/forge box + 真机 auth-token + 真机 device-token + 真机 device-id
或 新 device-id + 真机 auth + 真机 device-token
→ 头像与证件不一致；风控直接非信任 / 代下单
```

S0 成功是 **整包真机星座**（同一次 spawn 的 id/token/box/geo）。  
F1 forge box 失败是 **只换了星座里的 box**。  
本号后期 ADDR_PROXY 是 **账号地址闸**，会盖住 box 实验——但**不能**反过来说「注册已经可信」。

### 形态 C — 「复印件换皮」

```
冻结 live plain template + XOR UUID/model/ts + 同一 seed/blob
→ profile 000，同盾侧像同一 collect 会话的改名复制
```

---

## 6. 完整设备信号 Checklist（bootstrap 目标态）

每台逻辑设备出厂应具备（纯协议方向）：

```
[ ] idfv                 新 UUID，全局唯一本源
[ ] open_udid            派生/新 40 hex，写入友盟 #dd 等
[ ] fc_uuid              稳定 32 hex（可 = 派生自 idfv，持久化）
[ ] x_uniq               16B b64，会话内不变
[ ] qimei q36            snowflake 注册，body.idfv=上
[ ] td_plain             真 collect 或等价全字段；seed/blob 当次新鲜
[ ] td_tokenId           profile 000 → longbox
[ ] tongDunReportData    UUID=q36, blackbox=tokenId, userId=登录后填
[ ] device_token_v2      TPNS 注册还原或设备 oracle
[ ] sbt 种子             任意业务响应头
[ ] auth_token + uid     登录链路（与 q36 同生）
[ ] bind                 登录后 device 列表出现 current；deviceId digest 对齐
[ ] geo                  lat/lng/cityCode 与地址/IP 策略一致
[ ] umeng #h             同 idfv/dm/ov/jail=NO/umid 派生
[ ] （可选）PNS/bugly/beacon 对齐上报
```

`bootstrap_new_device` 当前覆盖：`idfv, q36, td浅, sbt?` → **约 4/15**。

---

## 7. 补齐优先级（ROI）

| 序 | 动作 | 目的 | 纯本地 |
|----|------|------|--------|
| 1 | **停串台**：禁止「真机 auth/token + forge box/device-id」混打验收 | 实验可解释 | ✅ |
| 2 | bootstrap 强制 **longbox + X-UNIQ + 稳定 fc_uuid + 持久 idfv** | 补齐业务头最低配套 | ✅ |
| 3 | **device-token v2** 还原或 TPNS 注册协议 | commit 头对齐 live | ⚠️ 待逆 |
| 4 | **同盾 Path B**：全字段 plain / 真 seed-blob（或 JB 中和后的干净 collect 模板） | box 信任分 | 长周期 |
| 5 | **登录链路**与新 q36 绑定（auth 同生） | 会员信任 | 半协议 |
| 6 | bind.deviceId **64hex 预像**还原 + 登录后 refresh | 绑设备一致 | 待逆 |
| 7 | 友盟 #h 对齐重放 | 并行指纹 | 部分 ✅ |
| 8 | 干净账号 + 地址履历 | 去掉 ADDR_PROXY 盖子后才能用 commit 验信任 | 账号 |

**不要**再在本号 uid `1818195466828` 上用 commit 验证「注册是否可信」（地址闸已盖住）。

---

## 8. 和「注册对齐文档」的关系

| 文档 | 回答的问题 |
|------|------------|
| [`device_reg_qimei_tongdun_align.md`](device_reg_qimei_tongdun_align.md) | QIMEI/同盾**协议能否本地算** |
| [`tongdun_forge_vs_live_gap.md`](tongdun_forge_vs_live_gap.md) | 同盾 plain **字节/字段**差在哪 |
| **本文** | 为什么算出来了仍是**非信任设备**；还缺哪些**配套信号** |

协议对齐是必要非充分；**星座自洽 + plain 质量 + 登录绑定** 才是信任。

---

## 9. 代码入口（2026-08-04 工程修复后）

| 模块 | 现状 |
|------|------|
| [`sams_device_identity.py`](../scripts/sams_device_identity.py) | ✅ `DeviceIdentity.mint`：idfv→fc_uuid/open_udid/ana/pns/umid 同源；**X-UNIQ=AES(uid)** KAT；**bind.deviceId=SHA256(qimei)** KAT |
| [`sams_device_token.py`](../scripts/sams_device_token.py) | ⚠️ 槽位+capture/oracle attach；**禁伪造**；来源=图灵盾 `fetchCachedDeviceRiskMessage`（非 TPNS） |
| `sams_client.bootstrap_new_device` | ✅ 星座+QIMEI+**强制 longbox**（`require_long_box=True`/`fallback_short=False`）；写 X-UNIQ/geo/bind/fc_uuid；device-token 仅 attach |
| `SamSession.build_public_headers` | ✅ 自动带 X-UNIQ / device-token / geo codes（extra 有则写） |
| `sams_trade.TradeSession` | ✅ uid→自动 X-UNIQ；`from_sam_session` / `attach_identity` / `attach_device_token` |
| `forged_device_session.json` | ❌ 历史脏样本（短 box），**勿当合格模板** |
| `td_plain_forge.forge_plain` | ⚠️ 仍 UUID/model/ts only（形态 C 复印件换皮） |
| auth 同生 | ⚠️ `sams_login` body 齐；bootstrap 不默认发短信；需显式 login 后 `bind_uid`+auth |

### 9.1 bootstrap 后 checklist 覆盖（工程侧）

```
[x] idfv                 DeviceIdentity.mint
[x] open_udid            派生 40 hex
[x] fc_uuid              派生 32 hex，treq 稳定
[x] x_uniq               AES(uid) 或空（游客）
[x] qimei q36            register_qimei
[x] td_tokenId           longbox 强制；短 box 默认拒
[x] tongDunReportData    UUID=q36 成对
[x] bind digest          SHA256(qimei) 本地可算
[x] geo                  默认上海静安族，可覆写
[x] sbt 种子             可选 seed_sbt
[ ] td_plain 真 collect  仍浅 forge（形态 C）
[ ] device_token_v2      仅 oracle/capture 槽
[ ] auth_token + uid     登录同生（半协议，默认停 send_code）
[ ] umeng #h 重放        skeleton 已出，未发线
[ ] PNS/bugly/beacon     未做
```

本地可点亮槽 ≈ **10/15**；完整「业务可信」仍差真 collect + Turing token + auth 同生。

### 9.2 关键算法 KAT（本轮锁死）

| 信号 | 公式 | Live |
|------|------|------|
| X-UNIQ | `Base64(AES-CBC-PKCS7(uid, key=tencent_smmember, iv=tencent_memberiv))` | `1818195466828`→`ivH+KShpIajva4TlbYah/g==` |
| bind.deviceId | `SHA256(utf8(qimei))` | `9dc03dd0…a70c`→`c7daf45a…0e2aea` |
| device-token | TuringShield 密封 `v2:`+~227B | **不可本地造** |

### 9.3 用法

```python
from sams_client import SamSession
from sams_device_token import load_token_from_path, attach_to_extra

# 可信路径 bootstrap（会打 snowflake + profile，低频！）
s = SamSession.bootstrap_new_device(
    uid="YOUR_UID",           # → X-UNIQ
    seed_sbt={...},           # 可选
    require_long_box=True,    # 默认
    # device_token=tok,       # 仅同源 oracle/capture
)
# 登录后：s.auth_token = ...; s.bind_uid(uid)
# Turing token：s.attach_device_token(tok, source="oracle")
```

**禁止**：真机 device-token/auth + 新 forge q36/box 混打（形态 B 串台）。

---

## 10. 结论

1. 用户判断成立：旧注册态 = **非信任/残缺设备信号**。
2. **工程修复（本轮）**：身份星座本地项 + bootstrap 强制 longbox + 头自动带 X-UNIQ/geo/token 槽 + bind digest 已锁；不再是「只点了 QIMEI」。
3. **仍非 commit 可信**：浅 plain（形态 C）、Turing device-token 未离线、auth 同生未默认跑、本号 ADDR_PROXY。下一步：Turing 协议 / 真 collect encoder / 干净号登录同生后，再用 commit 验（**勿用 uid 1818195466828**）。
