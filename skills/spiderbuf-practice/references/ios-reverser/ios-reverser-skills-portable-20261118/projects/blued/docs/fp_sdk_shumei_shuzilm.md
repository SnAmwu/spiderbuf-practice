# 数美 / 数盟：谁在做用户画像（2026-08-19）

证据：冷启动抓包 `capture/blued_20260819_151722.jsonl` + 主二进制 `Blued` 字符串/选择子（IPA 7.48.8）。

## 结论（先看这个）

| SDK | 厂商 | 本 App 角色 | 冷启动是否把画像送到自家云 |
|---|---|---|---|
| **数美 `SmAntiFraud`** | ishumei / fengkongcloud | **主设备指纹 / 欺诈画像**：产出 `smid` + `devDna`，注入 Blued 业务头和启动埋点 | **否**（只 DNS `fp-it.fengkongcloud.com`，无 TLS、无 HTTP 连接） |
| **数盟** | shuzilm | **广告可信 ID / IDFA 还原**：`duDeviceId` / `duIDFA`，key=`blued_shuzilm_cn` | **否**（只 DNS `idfa2.shuzilm.cn`） |
| IUNI CamCheck | host 运行时拼 `%@://%@/i/idcc\|idaa/report` | **环境风险特征**（`device_risk_feature`） | **是**（h2 POST，`err=0`） |
| 腾讯 Turing/优图 | `TuringDeviceFingerprint_YOUTU108138v20064` | 另一套设备指纹；可被 `useTuringSDK_iOS` / `iosBanTuringVerison` 关掉 | 本轮未见其独立域名 |

**用户画像（风控侧）看数美，不看数盟。** 数盟是投放/归因用的「这台机历史上的 IDFA / 可信 ID」。  
本轮越狱机上数美/数盟都在解析域名后停掉，没把 box 送到自家云；业务注册仍走 `POST argo.blued.cn/passport/device` 的 `_`。

## 1. 数美：画像主体

官方默认上报：`http(s)://fp-it.fengkongcloud.com/deviceprofile/v4` + 云配 `/v3/cloudconf`。  
主二进制里 **没有明文 `fp-it…` / `deviceprofile`**（主机名运行时拼），但冷启动 `getaddrinfo` 打出了 `fp-it.fengkongcloud.com` → SDK 已 `create`。

静态锚点（主二进制）：

- 类：`SmAntiFraud` / `SmOption` / `SmAntiContext` / `SmEventItem` / `ServerSmidProtocol`
- 选项：`organization`、`confUrl`、`cloudConf`、`notCollect`、`usingShortBoxData`（与数美文档一一对应）
- 队列：`com.shumei.netQueue`
- 业务封装：`BDSMeiIDManager`（`setup` / `getShumeiDeviceId:` / `smOnSuccess:`）包一层再给 `BDFingerprintManager getShumeiDeviceId`；组织号 `qRLrIEyYwqE1vOhOACQy`。缓存空才回落 `SmAntiFraud getDeviceId`。另有 `setSmid:` / `updateSmid:devDna:` / `dealWithDataAfterSmid`
- **灌进 Blued 公共头**：`setupHeaderWithNetwork:…:smid:devDna:vipType:`
- 启动埋点字段序：`net_op / memory / disk / system_update_time / timezone / device_init_time / smid / app_version_code`
- DAS 设备维：`appleIdfa` / `bdDeviceId` / `caid` / `oaid` 旁有 `devDna`

另有一套 **数美验证码**（不是首启画像）：`https://captcha.fengkongcloud.com/ca/v1/{conf,register,fverify}`、`com.ishumei.captcha`。

分类：`smid`/`devDna` = ② 指纹令牌；与服务器同步后的 server smid = ③。HTTP 头无自定义 sign，画像在 SDK 通道里。

本轮：DNS 5 次，`svc` 空，无 SNI、无 `connect` 到该 host → **云配/上报在建连前停了**（越狱/检测项/HTTPS 策略都可能；不能当成「没集成」）。

## 2. 数盟：不是风控画像

- 接入 key：`blued_shuzilm_cn`（同类 App 是 `zhihu_shuzilm_cn`）
- 选择子：`getDuDeviceId` / `getDuIDFA` / `p_updateDuDeviceId` / `encryptDeviceID` / `getMasterDeviceId:` / `getUndergroundDeviceId:`
- 推送 appex 里也有同一套 → 通知扩展也会拿数盟 ID
- 中介：`BDMediator_DuIDFA`；落地：`bd_idfa_stored`
- `_underground`：越狱机读「地下」IDFA 文件的典型路径

官方形态是 `idfa2.shuzilm.cn/q?did=&pkg=`，回 `cdd`（可信设备 ID）+ `qid`（还原 IDFA）。  
主机名同样不在明文里，运行时解析。本轮只有 DNS，无 TLS。

用途：广告归因、补 IDFA=0000、打通历史设备。 **不是** `smid/devDna` 那条风控头。

## 3. 本轮真正送到云上的「风险画像」

`global-iuni.checktrustworthiness.com`：

- `POST /i/idcc/report?v=1.0&t=cfg`
- `POST /i/idaa/report?v=1.0&t=iaa&p=…&r=…`
- body 密文，响应 `{"err":0}`
- 二进制模板：`%@://%@/i/idcc/report?v=1.0&t=cfg`（scheme/host 运行时解）
- 邻接符号：`CamCheck_CSCheckRisk.device_risk_feature`、`CamCheck_SCCheckRisk.serviceResult`

这是环境/风险特征上报，和数美 box 不是同一家。旁边还有腾讯优图 Turing，带开关 `useTuringSDK_iOS`。

## 3.1 数美 97 字段（a1…a133 抽档）

业务给的采集键（点名 98 个编号，缺号不在本版清单里）：

`a1–a21` 缺 `a22/a23`；`a24–a30` 缺 `a31–a33`；`a34–a37` 缺 `a38–a40`；  
`a41–a50` 缺 `a51/a52`；`a53–a58` 缺 `a59`；`a60–a70` 缺 `a71–a73`；  
`a74–a76` 缺 `a77/a78`；`a79/a80` 缺 `a81`；`a82–a84` 缺 `a85/a86`；  
`a87–a93` 缺 `a94`；`a95/a96` 缺 `a97`；`a98–a101` 缺 `a102`；  
`a103` 缺 `a104/a105`；`a106` 缺 `a107`；`a108` 缺 `a109`；  
`a110–a116` 缺 `a117–a120`；`a121` 缺 `a122`；`a123` 缺 `a124`；  
`a125/a126` 缺 `a127/a128`；`a129` 缺 `a130`；`a131–a133`。

这些键：

- **不是** `_` JSON 里的字段名。`/passport/device` 明文没有 `a1`…`a133`。
- 是数美 SDK **box 内部**采集项（`notCollect` 可屏蔽的那张表）。压进 `getDeviceId` 的 box 后，Blued 只把整段 `smId` 塞进 `data.extra`。
- 本机 live `smId` = `Box/…==`（约 88B），形态是 **boxId**，不是 8KB 的 `boxData`。97 项明文不在这条 `_` 里。
- 本轮 `fp-it.fengkongcloud.com` **只有 DNS、无 TLS**，97 项没有打到数美云，抓包里也没有 a* 明文。
- 主二进制里 `\0a1\0`…`\0a13\0` **不是数美键**：`0x5f53b03` 一段是 Bugly `numberDataDict` 旁的短串，`a9` 在选择子碎片里。数美短键多半运行时拼 `"a"+n`，或在 SDK 表里，**不要**用独立 C 串当集成证据。

和 DL 9 类是**同一类物理事实、两套键**：机型/系统/IDFV/网络/传感器，数美用 a*，Blued 用 `hardware`/`system`/`application`…。  
要还原这 97 项 = 撕数美 box（A4 OPEN），不是再扫 `_` 字段表。

## 3.2 SDK 拆到哪了（2026-08-19）

**没拆干净。** 之前只闭合了宿主包装 `BDSMeiIDManager`，没有进 `SmAntiFraud` 本体。

已抠出的静态面（主二进制静态链接，不在独立 `.a`）：

| 层 | 类 / IMP | 状态 |
|---|---|---|
| 宿主包装 | `BDSMeiIDManager` `setup` `0x18e0928` | **已读**：`setOrganization:qRLrIEyYwqE1vOhOACQy`；RSA `setPublicKey:`（PEM 如下）；`bd_currentID==2` → `appId=2` + `setArea:1`，否则 `appId=1`；`setDelegate:self`。**没设** `usingShortBoxData` / `notCollect` / 自定义 url |
| 宿主读缓存 | `getShumeiDeviceId:` `0x18e0af0` | **已读**：ivar+0x28 有值就回；空才 `SmAntiFraud shareInstance` + `create:` |
| 宿主写缓存 | `smOnSuccess:` `0x18e0c30` | **已读**：写 ivar+0x28 |
| SDK 入口 | `SmAntiFraud create:` `0x4bbfa58` / `getDeviceId` `0x4bc0c24` | **CFF**：`ldr/br` 调度 + 状态魔数；`getDeviceId` 开头还 XOR 解密串。函数体未语义化 |
| 配置 | `SmOption` 36 个选择子 | getter 部分干净（`notCollect` 读 `+0x60`）；setter 多数 CFF |
| 采集调度 | `SmDetectorManager` `NExTDaTaSpoutUtil:emergency:option:` `0x4a7c16c` / `wrapUpload:opt:smid:` `0x4a7db24` / `startVDetector:opt:` | 类表在，CFF，**未对上 a\*** |
| 采集器化名 | `NEXTDATAStudyUtil` / `NeXtdAtAJumboUtil` / `NeXtDaTADevilUtil` / `NEXTDAtAPearlUtil` / `NeXtdATABaconUtil` / `NExTdATADiverUtil` / `NextDaTAHotelUtil` / `SmGpsCollect` | 数美典型大小写搅名；**未逐个对字段** |
| 验证码（另一套） | `SmCaptcha*` / `SmCaUtils` AES-256 / `SmCaRSAEncrypter` | **不要**和指纹 box 混 |

RSA 公钥（`setup` 写入，1024-bit）：

```
MIGfMA0GCSqGSIb3DQEBAQUAA4GNADCBiQKBgQCYVG5aAzjOMxkp8BCTQNwJpqFHx2z7ab/ziA0S0Vj8wKQdfwUDsfcLJwlv96PW6V1qtgwJ7c0W9jWIRYsabRd6xpEMXgFzRQzZrk5rFIQmtj7bgjzBk+KRdp8CxCmxYbo69E8OF6Rd2N0cZL9gFlirs4Dk4Wa+ohOU0mNqb8hUPwIDAQAB
```

仍 OPEN：

1. `create:` / `getDeviceId` CFF 语义（box 怎么组、`Box/` 前缀怎么来）
2. 98 个 `a*` ↔ 采集器对照
3. box 加密（RSA 公钥在，对称层未对拍；`SmCaUtils` 是验证码，先当干扰项）
4. 为何本轮只有 DNS、不上 `fp-it`

清单：`artifacts/shumei_objc.json`。

## 4. 和 `/passport/device` 的关系

`POST argo.blued.cn/passport/device` 只有密文字段 `_`（约 14KB），头上 **没有** `smid`/`devDna`。  
`updateSmid:devDna:` / `setupHeaderWithNetwork:…smid:…` 说明数美结果会进 **后续业务请求头或 `_` 明文再加密**。本轮数美没回包，`_` 里多半是空 smid 或本地未同步 ID。

时间线（相对 spawn 后秒级）：数美 DNS → IUNI 上报成功 → 数盟 DNS → `passport/device` 200。

## 5. ①②③

| 值 | 类 | 说明 |
|---|---|---|
| 数美 `smid` / `devDna` | ②（同步后带 ③） | 客户端采盒，服务端归并出设备档案和风险标签 |
| 数盟 `cdd` / `qid` | ③（先上报再下发） | 可信 ID / 还原 IDFA，广告侧 |
| IUNI `p`/`r` + 密文 body | ② | 本轮唯一完整上报的风险特征 |
| `/passport/device` 的 `_` | ① 封装 + ② 明文输入 | 业务设备注册，不是数美云 |
