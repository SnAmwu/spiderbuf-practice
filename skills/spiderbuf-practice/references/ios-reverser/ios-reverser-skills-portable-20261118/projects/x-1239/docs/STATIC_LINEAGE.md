# X 12.39 静态谱系拆解 — 设备注册 / 风控 / 签名 / 白盒

依据: 纯净解包 `ipa/extracted/Payload/Twitter.app` (70 Mach-O 全部 cryptid=0, 砸壳件)。
工具: 自建 `scripts/cryptid_sweep.py` / `stringsx.py` / `wb_scan.py` (见 scripts/)。
所有偏移为文件内偏移, 绑定该 build (12.39/20, 主二进制 UUID 8c0d15f3-47af-30ac-8cc6-17dacb279904)。

## 1. Bundle 与架构

| 项 | 值 |
|---|---|
| Bundle | `com.atebits.Tweetie2` (X 12.39, build 20, MinimumOSVersion 15.0, Xcode 27.1) |
| 主二进制 | `Twitter` 仅 **3.2MB** — 12.x 模块化壳; 业务主体在 framework |
| 大件 | XAppLibraries 168MB / XServiceLibraries 69MB / T1Twitter 27MB / XChatLibraries 25MB / XKotlin 25MB |
| 加密 | **70 个 Mach-O 全部 cryptid=0** (含 5 个 appex、fat TWIGalaxy) — tweak 砸壳重签件, 无 FairPlay 缺口 |
| ATS | 全局 NSAllowsArbitraryLoads; api/cards/upload.twitter.com 显式关 |
| URL schemes | twitter, tweetie, com.atebits.Tweetie2…, fb2231777543, twitterauth, x-grok-oauth |

### Mod 注入面 (NFB+TWI 打包)
| 组件 | 作用 |
|---|---|
| `BHTwitter.dylib` (7.9MB) | 功能 tweak (下载/设置面板/外观) — 不碰网络层 |
| `TWIGalaxy.dylib` (fat, 2×592KB) | 设置面板 tweak |
| `zxPluginsInject.dylib` (32KB) | 插件加载器 |
| `libbhFLEX.dylib` + CydiaSubstrate.framework | FLEX 调试器 + substrate 运行时 |
| 打包缺陷 | **IOSSecuritySuite_-5B594600…SPM 产物漏签** → 原始安装 dyld 拒载 (见 DYNAMIC) |

## 2. 设备注册谱系 (锚点)

### 核心链 (XServiceLibraries / XAppLibraries / T1Twitter)
| 锚点 | 位置 (file) | 语义 |
|---|---|---|
| `TFSTwitterAPIGuestActivateCommand/Request` | XServiceLibraries 03b3d504/03b3ea07 | guest 激活命令 |
| `guest/activate.json`, `guest_token` | 0362ee40 / 03632a8f | 端点+字段 |
| `deviceRegisterWithJSONData:error:` / `deviceRegisterErrorWithJSONData:` | 03bd0745 / 03bd071e | 设备注册解析 |
| `device/unregister.json`, `TFSTwitterAPIDeviceUnregisterCommand` | 0362db2b / 03b3ce70 | 注销 |
| `TFNTwitterDeviceTokenManager` / `TFNTwitterAccountDeviceTokenStore` | XAppLibraries 09a13778 / 06b88ce0 | 设备 token 管理/存储 (TFN) |
| `device_registration_token` | XAppLibraries 06a56299 | 字段 |
| `_t1_scheduleDeviceTokenRegistration` / `_t1_tryToRegisterDeviceToken` / `deviceTokenHeartbeatForAllAccounts` | T1Twitter 01725a82 / 0172bc28 / 0175a396 | 注册调度+心跳 |
| `addKnownDeviceTokenAndAuthTimelineTokenToQueryString:knownDeviceToken:authTimelineToken:` | T1Twitter 01738c3a | 查询串注入 |
| `acquireDeviceTokenWithProvisionalAuthEnabled:completion:` | T1Twitter 01736c2f | 采集入口 |
| Onboarding 流 `TFSTwitterAPIOnboardingGetTaskCommand … knownDeviceToken:authTokenStorage:simCountryCode:…` | XServiceLibraries 0362b208 | 注册后 onboarding |

### App Attest / 平台证明 (T1TwitterSwift + XServiceLibraries)
| 锚点 | 位置 | 语义 |
|---|---|---|
| `ExchangeAppleAttestationForToken(V2)OperationResponse` | XServiceLibraries 035aecd0/035aed10 | App Attest→token 交换 (GraphQL Operation) |
| `GenerateAppleAttestationNonceForExchange` | 035aec90 | nonce 获取 |
| `VerifyAppleIntegrityAttestationV2OperationResponse` / `verifyAppleIntegrityAttestationV2` | 035aec50 / 035bbd00 | 完整性验证 |
| `T1AttestationNetworkService/TokenProviderConfigurationFactory` | T1Twitter 015a0520/015a04d0 | Swift 服务层 |
| `attestation_token` / `app_attestation` | XAppLibraries 06a55f76/06a55f86 | 字段 |
| DeviceCheck.framework 引用 | T1Twitter 00001f80 | DeviceCheck 能力面 |

### OAuth 1.0a 签名面 (XServiceLibraries)
`oauth_nonce` 035d0247 / `HMAC-SHA1` 035d0263 / `oauth_version` 035d0271 / `oauth_consumer_key` 035e6f30 / `oauth_signature_method` 035e6f50。
消费密钥**明文不在 strings** (构建期注入/运行时拼装), 动态已提 (见 DYNAMIC §3)。

## 3. 风控 SDK 清单 (16面之 01)

| Framework | 归属 | 证据 |
|---|---|---|
| `DeviceRisk` | **Socure ID+** | `com.socure.idplus.DeviceRisk` @000040ac |
| `MobileIntelligence` | **Sardine AI** | "Sardine AI - Error: SDK is not initalized" @000d9c10, `SardineSdkVersion`, `v1/events/ios-sdk` @000d74f0 |
| `CastleSDK` | **Castle** | `CastleRequestInterceptor/Encoder/Scrambler` @000ce3d0-000d0260 |
| `IOSSecuritySuite_…_PackageProduct` | 越狱/反调试检测 ( JailbreakDetection 开源库 SPM 产物) | — |
| `AppCheckCore` | Firebase App Check | — |
| IDV/活体: `SocureDocV` `Persona2` `PalmAPISaas` `XPalmLiveness` `VeryAILiveness` `AmazonFaceLiveness.bundle` `PinwheelSDK` | KYC/活体 (登录/支付期, 非冷启动) | — |
| Firebase: Analytics/Crashlytics/Installations/RemoteConfig/Sessions + GoogleAppMeasurement + BrazeKit | 埋点/配置 (FirebaseInstallations=FID 安装身份) | — |

冷启动观测 (run8): 上述风控 SDK **均未发起网络请求** (Sardine/Socure/Castle 静默) — 静态存在≠运行参与。

## 4. 白盒/密码常量扫描 (wb_scan.py)

| 模块 | AES_SBOX | AES_INVSBOX | SM4_SBOX | SHA256_K | MD5_K |
|---|---|---|---|---|---|
| PalmAPISaas | — | ✓ @0x4e35ec | ✓ @0x4f0c00 | — | — |
| XAppLibraries | — | — | — | — | ✓ @0x7160b10 |
| DeviceRisk / MobileIntelligence / CastleSDK / Persona2 / Pinwheel / 主链全部 | — | — | — | — | — |

- **主链无白盒**: 注册/签名走系统 CommonCrypto (OAuth HMAC-SHA1) + Apple App Attest (Secure Enclave 出证)。
- PalmAPISaas (掌纹活体) 内嵌 SM4+AES 双套件 — 国产密码, 属 KYC 流程, 不在注册链。
- DeviceRisk/MobileIntelligence 无标准 AES 表 → CryptoKit/CommonCrypto 调用或混淆表, 运行期 CCCrypt hook 可再定 (本轮未触发, 留 OPEN)。

## 5. 交付边界
- 静态锚点只证明"代码支持", 运行参与以 [DYNAMIC_COLDSTART.md](DYNAMIC_COLDSTART.md) 为准。
- IDA 深拆 (函数体/CFG) 未开 — 当前缺口按需再进 (串行+地标纪律)。
