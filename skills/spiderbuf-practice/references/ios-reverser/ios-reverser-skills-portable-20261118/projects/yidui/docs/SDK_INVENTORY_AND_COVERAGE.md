# 伊对 8.6.700 — SDK 清单与注册/埋点/上报覆盖核对

## 1. SDK 清单

来源：`PodsDummy_*` 类名（99 个 CocoaPods 依赖）+ `Frameworks/`（23 个动态库）+ 资源 bundle + 运行时类清单 + UserDefaults/文件痕迹。

### 1.1 自研业务层（ML* / YD*）

| 模块 | 说明 |
|---|---|
| **MLRequestSignature** | 请求签名 SDK（本轮核心：`RcSign` / `X-Sign-*`） |
| MLEncryption / MLKeyVault / MLDeviceToken | 加密、密钥库、设备令牌 |
| MLIM | IM 适配（对接网易云信） |
| MLLive / MLRTCAdapter / MLAllInOneRTCEngine | 直播 / RTC |
| MLPurchase | IAP 内购 |
| MLModuleKit / MLFoundation / MLUIKit / MLWebView / MLUserPrivacyInfo | 基础模块 / 隐私 |
| YDAccountService | 账号服务 |
| YDApi / YDTCBasicFunctions | API 层、基础函数（含 `SignManager`） |
| YDAuthor / YDBeautyPhoto / YDBox / YDGift / YDIMModule / YDJVerification / YDMe / YDPurchase | 业务模块 |
| YDTCBindDate / YDTCMoments / YDTCVideoLive / YDVoiceConvert / YDWCDB | 业务子模块 / 存储 |
| **Pods_YDMedusa** | Medusa 保护框架（控制流/VM 类混淆，需单独评估） |

### 1.2 签名 / 安全 / 设备身份

- `MLRequestSignature`（Swift，含 `KeyRepository` / `HedgedState` / `UnfairLock` / `OnceFlag`）
- `CryptoSwift`（AES/HMAC/MD5/SHA/ChaCha20/GCM/CMAC/Scrypt 全套，静态链接）
- `SwiftyRSA`、`UICKeyChainStore`、`FCUUID`、`MLKeyVault`
- `MLUserPrivacyInfo`、`RPSDK`（阿里云实人认证）

### 1.3 风控 / 反作弊（运行时证据）

| SDK | 证据 |
|---|---|
| 腾讯 TuringShield（灵盾） | `105788.com.tencent.TuringShield.*`、`HistoryTicket`、`fpmarker` |
| 字节 RangersAPM / Heimdallr | `Library/Heimdallr/*`、`RangersAPMDeviceIDKey_244941/642548` |
| 字节 BDASignalSDK | `BDASignalManager` 等类 |
| 神策 SensorsAnalyticsSDK + SensorsFocus | `sc-sa.miliantech.com/sa` 实发 |
| 阿里 FlyVerify（号码认证） | `FlyVerifyCM_APP_INSTALLDATE_TEST`、`FlyVerifySDKDataList.sqlite` |
| 腾讯 Bugly | `BuglySDKInfos = {'e936a4c5f2':'2.1.4'}` |
| 隐私合规 SDK（zztfly） | `upc/cfgc/cdn-api-auth/log-auth.zztfly.com`，appkey `3c463b8387a34` |

### 1.4 统计 / APM / 广告归因

- 火山 APMPlus（`apmplus.volces.com`，aid 244941 / 642548）
- 阿里 EMAS APMInsight（`APMInsightCore/Crash/HybridPro.bundle`）
- 神策（`sc-sa.miliantech.com` / `sc-sfo.520yidui.com`）
- 腾讯灯塔（`mazu.m.qq.com`）
- 广点通 GDT（`a.gdt.qq.com/sdk`，AES-256-ECB + RSA 封装）
- 巨量引擎（`analytics.oceanengine.com/sdk/app`）
- 百度统计（`dig.bdurl.net/q`）
- Apple Search Ads（`api-adservices.apple.com/api/v1/`、`market.520yidui.com/clicks/feedback/ASA`）
- 阿里日志（`yidui-android.cn-hangzhou.log.aliyuncs.com`，HTTP:80）
- GrowingIO（URL scheme `growing.dc14ae827865d8d6`）
- 听云（URL scheme `tingyun.101246` / `tingyun.103712`）

### 1.5 音视频 / IM / 人脸

- **IME**：`NIMSDK` / `NIMNOS` / `NIMQuic` / `NIMSocketRocket` / `NMCBasicModuleFramework`（网易云信）
- RTC：`AgoraRtcKit` + `AgoraAudioBeautyExtension` / `AgoraComponetLog` / `AgoraMccExService` / `AgoraSoundTouch` / `Agoraffmpeg`
- `ZegoConnection` / `ZegoMiniGameEngine`
- `NELivePlayerFramework` / `NERtd` / `NELPGslb`（网易）
- **`TXLiteAVSDK_TRTC`**（腾讯 TRTC，bundle 存在，静态链接）
- `effect-sdk` / `FURenderKit` / `face-tracker-v001` / `face_beautification` / `ai_face_processor`（相芯美颜 & 人脸）
- `TencentCloudHuiyanSDKFace`（腾讯云慧眼人脸核身）
- `WClientSDK`（微信 OpenSDK）、`PlayLinkGMSDK` / `SudMGP` / `SudMGPWrapper_Lite`（小游戏）
- `mapapi`（百度地图）

### 1.5b 第三方凭据（配置表 `0x104e9c730`，XOR 解码）

| idx | 值 | 归属 |
|---|---|---|
| 6 | `b1544df87d694ad3bff3065c9342f36f` | Agora AppID（生产） |
| 7 | `e9b3d2d58e674238a78ea631a12d74b8` | Agora AppID（test1） |
| 8 | `4fb272b22e546b28cb7d80ffe329b526` | 网易云信 NIM AppKey（生产） |
| 9 | `c52036715da23be3ecec293c05efc241` | 网易云信 NIM AppKey（test1） |
| 10 | `1400332936` | 腾讯 TRTC SDKAppID（生产，Int32） |
| 11 | `1600102917` | 腾讯 TRTC SDKAppID（test1，Int32） |

调用点：Agora → `sharedEngineWithAppId:`；NIM → `registerWithAppID:cerName:`；TRTC → `AIORTCEngineManager sharedEngineWithAppId:delegate:useTRTC:`。
双环境开关：`YDDomainFailoverManager.currentDomain.contains("test1")`（测试域 `https://test1-api.520yidui.com`）。

### 1.6 基础库
`Alamofire`、`AFNetworking`、`RxSwift/RxCocoa/RxRelay`、`SnapKit`、`Masonry`、`Kingfisher`、`KingfisherWebP`、`libwebp`、`SwiftyJSON`、`CleanJSON`、`MJExtension`、`MJRefresh`、`MMKV`、`FMDB`、`WCDBSwift`、`Protobuf`、`SwiftProtobuf`、`ZIPFoundation`、`SSZipArchive`、`lottie_ios`、`SVGAPlayer`、`YYEVA`、`YYText`、`ZFPlayer`、`KTVHTTPCache`、`CocoaAsyncSocket`、`CocoaLumberjack`、`XCGLogger`、`QMUIKit`、`FSPagerView`、`IQKeyboardManagerSwift`、`TZImagePickerController`、`NVActivityIndicatorView`、`SwiftEntryKit`、`SwiftEventBus`、`URLNavigator`、`YTKNetwork` 风格封装。

---

## 2. 注册链覆盖

| 环节 | 端点 / 载体 | 状态 |
|---|---|---|
| 设备 ID 生成 | `UserDefaults fc_uuidForDevice`（32 hex，本地生成） | ✅ 抓包 + plist 双向确认 |
| 密钥协商 | `POST /api/v1/signature/key`（`public_key: ENC:…` 735B） | ✅ 请求 + 响应全（key v2 / 866B JSON / 17 域名 / exempt_paths） |
| 设备注册 | `POST /v2/devices`（body `device_id=0000…`） | ✅ 全头（`RcSign` + 5 个 `X-Sign-*`） |
| STS 下发 | `GET /v3/aliyun/sts?device_id=…&sign=…` | ✅ 全参数 + 响应（明文落 UserDefaults） |
| DeviceToken 回填 | 请求头 `DeviceToken` | ⚠️ 首启为空；未登录，未见非空值 |
| 服务端入库/消费 | — | ❌ 不可见（无服务端日志） |

结论：**客户端侧注册链闭合**；服务端入库与后续消费无法从客户端证明。

---

## 3. 埋点 / 上报覆盖（清缓存首启 150s 窗口）

| 通道 | 端点 | 状态 |
|---|---|---|
| 自有埋点 | `data.520yidui.com/stats/events`（74B JSON） | ✅ 明文 |
| 自有推荐上报 | `data.520yidui.com/recom/report/simple`（630B / 545B） | ✅ 明文 |
| 神策服务端埋点 | `sc-sa.miliantech.com/sa?project=yd_production` ×4 | ✅ `data_list` gzip+base64 解出（AppInstall / $AppStart / $AppRemoteConfigChanged / $AppViewScreen） |
| 神策配置 | `sc-sa.miliantech.com/config/iOS.conf` | ✅ h2 明文 |
| 神策弹窗配置 | `sc-sfo.520yidui.com/api/v2/sfo/user_popup_configs` | ✅ h2 明文 |
| 火山 APM | `apmplus.volces.com/apm/device_register` ×2、`/monitor/collect/c/session` ×2、`/settings/get`、`/monitor/collect/c/cloudcontrol/get`、`/monitor/collect/c/performance/` | ⚠️ 请求行/头明文；body 为自定义二进制帧（`tc\x05\x10…`），仅到帧头 |
| 腾讯灯塔 | `mazu.m.qq.com` ×3 | ✅ 请求明文 |
| 广点通 | `a.gdt.qq.com/sdk` ×2 | ✅ AES-256-ECB(gzip(json)) + RSA 封装（动态 hook 已见 key/密文） |
| 巨量引擎 | `analytics.oceanengine.com/sdk/app` | ✅ h2 DATA 明文 |
| 百度统计 | `dig.bdurl.net/q` | ✅ h2 明文 |
| Apple ASA | `api-adservices.apple.com/api/v1/`、`market.520yidui.com/clicks/feedback/ASA` | ✅ 明文 |
| 阿里日志 | `yidui-android.cn-hangzhou.log.aliyuncs.com`（HTTP:80） | ⚠️ 仅 tcpio 1024B 预览 |
| 隐私合规 | `upc/cfgc/cdn-api-auth/log-auth.zztfly.com` | ✅ 明文 |
| 自有业务埋点 | `GET /v3/config/*`、`/v3/ab_test/*`、`/v3/page_config/*` | ✅ 明文 |

### 3.1 已知盲区（未闭合）

1. **QUIC / NIM 长连接**：`gslb.live.126.net` + `NIMQuic`，272 个 UDP 包只有密文包头。IM 消息与可能的上报未解。
2. **WKWebView 内 H5 埋点**：GrowingIO 等 H5 上报运行在 WebKit 独立进程，不经过 App 的 `libboringssl` hook。
3. **HTTP:80 明文**：只用 `read/write` 预览 1024B，超长 body 截断。
4. **APM 自定义帧**：`tc\x05\x10` 头的 protobuf/自定义编码未解内部字段。
5. **本地队列未 flush**：150s 窗口内神策只发了 4 批；冷启动后更晚的事件/失败重试未覆盖。

---

## 4. 一句话回答

- **SDK**：有，而且是重集成——99 个 Pod + 23 个动态库，覆盖签名（MLRequestSignature + CryptoSwift）、三套风控（TuringShield / RangersAPM / 神策+FlyVerify）、六路广告归因、四家音视频、两家 IM。
- **注册**：客户端侧全链闭合（密钥协商 → 设备注册 → STS），服务端入库不可见。
- **埋点/上报**：HTTP/TLS 层全覆盖且可读；**QUIC 与 WebView 是明确盲区**，APM 二进制帧只到帧头。
