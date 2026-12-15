# 数美 / 数盟：采集面与上报去向（活页）

判官见 `docs/sm_szlm_sdk_goal.md`。本页只写**已见证据**，猜测标「待对」。

## 0.1 live spawn 2026-08-19 23:04（`hooks/sdk_fp.js`）

数美时间线：

| ms | 事件 |
|---|---|
| 193 | `SmAntiFraud create:`；Tiger / Eager / Hotel |
| 195 | `setBoxIdInMem:` 无 `B` 前缀；`getDeviceId`=`B`+同串 |
| 230 | DNS `fp-it.fengkongcloud.com` ×5 |
| 1098–1123 | 又换两次 box；`smOnSuccess:` 两次 |
| — | **`wrapUpload` / `initWithEvent` / `NExTDaTaSpout` / `uploadEvent` 全 0** |

`getDeviceId` = `B` + b64（官方 boxId）。进 `_` 的 `smId` = `Box/` + 同一段 b64（`B` 后面插 `ox/`）。  
本轮 97 个 `a*` **没有组上报包**。采集器跑了，停在本地换 box。

数盟时间线：

| ms | 事件 |
|---|---|
| 195 | `p_updateDuDeviceId` + `DUEntry run`；当时 `duId` 空 |
| 208 | `duIDFA`=`FB63A67B-1CC9-4E32-A42D-143A704332F2` |
| 256 | `setCustomerId:blued_shuzilm_cn`；`getQueryID:dublock:` |
| 870 | en0=`192.168.1.6`；`realSimIP` 空 |
| 3468 | DNS `idfa2.shuzilm.cn` ×3，无 TLS |
| 4381 | `setDuDeviceId:D2ki6WVt87KXF6oi5Cpq1rBGmL0Kpeq04uZOmSL0/UTnI21a`（稳定旧值） |

`getMasterDeviceId:` 是 **b64→NSData 解码原语**（347 个不同常量，1665 次），不是「取设备 ID」。地下 ID 稳定 b64：`WD9N9tcVb+yqtJUH…JwwBvw==`。

## 0. 本轮冷启动实际报到哪

| 通道 | 发了没有 | 画像形态 |
|---|---|---|
| 数美云 `fp-it.fengkongcloud.com` | **否**（只 DNS） | 98 个 `a*` 没出网 |
| 数盟云 `idfa2.shuzilm.cn` | **否**（只 DNS） | `cdd`/`qid` 未见 |
| Blued `POST /passport/device` `_` | **是** | 只带令牌：`extra.smId`=`Box/…`，`extra.duId`=`D2ki6WVt…` |
| IUNI（旁路，非本目标） | **是** | 抄了 `duId`（`Pm4`）+ key 名 `kU4=blued_shuzilm_cn` |

结论：**两家 SDK 本轮都在本地采完、停在建连前**；业务侧只拿到盒/ID，看不到 `a*` 明文。

## 1. 数盟采集面（SZ，广告 ID）

宿主 `BDSMei` 对家：`BDSMengIDManager`。

### 1.1 接入（已读）

`setup` `0x18e1068`：

1. **`DUEntry` `sharedInstance`**（classref `0x10802a058`）
2. `setCustomerId:@"blued_shuzilm_cn"` → 内层 `setCustomized_id:`
3. `getQueryID:dublock:`（异步拿 query / 还原 ID）

`getDuDeviceId`：读 ivar **+0x10**；空才 `p_updateDuDeviceId` → `DUEntry run` → `sharedInstanceAndRun`。  
`duIDFA` 在 ivar **+0x18**。

`DUEntry` 对外画像口（`0x5957ca0` 起，本体多间接 `br`）：

| 选择子 | 含义 |
|---|---|
| `getQueryID:` / `getQueryID:dublock:` | 查数盟、拿还原 ID（官方 `qid`） |
| `getAdsID:` | 广告 ID |
| `getDeviceLabel:labelType:` | 设备标签（画像维） |
| `getSupplementalID:dublock:` | 补充 ID |
| `getDUSecVerification` | 安全校验串 |
| `getTraceInfo` | 追踪信息 |
| `getNetCode:` | 网络码 |
| `onEvent:eventCode:optMsg:` / `optReport:` | 事件/可选上报 |
| `setChannel:` / `setDomainName:` / `setConfig:value:` | 渠道/域名/配置 |

### 1.2 SDK 里能看到的采集器（类表，语义待对拍）

| 类 | 选择子/职责 | 画像维（待对） |
|---|---|---|
| `DUUAID` | 自建 socket + `exIxlxXWujxxtx:postData:carierType:` | UAID / 运营商通道上报 |
| `DUMobileIP` | `startSocket` / `realSimIP` / `localPdpInterface` | **蜂窝真实 IP**（绕 Wi-Fi） |
| `DUWIFIIP` | `localEn0Interface` | **en0 Wi-Fi IP** |
| `DUBaseSecretCollector` | `getMasterDeviceId:` / `getUndergroundDeviceId:` / `encodeString:withSalt:` | 主 ID / 越狱「地下」ID；`yang123` 解 `PdnuLKiM` 同路 |
| `DUGCDAsyncSocket*` | 传输 | 不是画像 |

`idfa2.shuzilm.cn` / `yang123` / `PdnuLKiM` **不在主二进制明文**（运行时拼或在 IUNI 配置里）。

官方回包维（文档，本轮未见）：`cdd` 可信设备 ID、`qid` 还原 IDFA。

进 `_` 的只有 **`duId` 一条**。`duIDFA` 本机是 `0000…`，不进 `_`。

## 2. 数美采集面（SM，风控指纹）

宿主已读见 `fp_sdk_shumei_shuzilm.md` §3.2。

### 2.1 盒与调度

| 类 | 角色 |
|---|---|
| `nEXTDatAMoneyUtil` | **box 内存**：`setBoxIdInMem:` / `boxIdInMem`；一串 `NextDaTA*Util` 采集入口 |
| `SmDetectorManager` | `NExTDaTaSpoutUtil:emergency:option:` 开工；`wrapUpload:opt:smid:` 组上报（栈 0x320，XOR 串表） |
| `SmEventItem` | `eventDic` = 单条事件字典（画像载体，待 hook） |
| `NEXTDATAStudyUtil` | `key` / `packageName` / `uri`（HTTP 描述，不是字段） |
| `NeXtdAtAJumboUtil` | `class` / `method` / `type`（反射钩子描述） |
| `SmGpsCollect` | GPS；`nEXTdatASpoutUtil` / `NeXtDaTADevilUtil` 皆 CFF |

`nEXTDatAMoneyUtil` 采集入口（搅名，**尚未对 a\***）：

`neXTDATAEagerUtil` / `neXtdATaTigerUtil` / `neXTdAtaDiverUtil:` / `NExTdATaQuirkUtil:` / `NextDaTAHotelUtil` / `NexTDAtAFlairUtil:` / `nExtDaTaBaconUtil`

### 2.2 用户给的 98 个 `a*`

键表在 `fp_sdk_shumei_shuzilm.md` §3.1。  
**语义表空**。去向：压进 box → `getDeviceId` → 宿主缓存 → `_`.smId。本轮不上数美云。

## 3. 还没拆的（无预算继续）

1. 数盟 `sharedInstance` 真类名 + `run` / `getQueryID` 组包字段
2. `DUUAID` 搅名方法还原（postData 明文）
3. 数美 `eventDic` / `wrapUpload` 明文键（对上 a1…）
4. `Box/` 信封 + `create:` CFF
5. 为何两家都只 DNS
