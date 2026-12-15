# PDD 8.28.0 静态侦察报告（iPhone 7 Plus / iOS 15.8.8，只读）

- 任务：`task-1` — PDD 静态材料提取与注册/网络锚点分析（只读）
- 执行者：teammate `static-recon`
- 时间：2026-10-21（Asia/Shanghai）
- 设备：iPhone 7 Plus（`iPhone9,4`，A10 T8010），iOS 15.8.8，`Darwin iPhone 21.6.0 ... RELEASE_ARM64_T8010 arm Darwin`（`uname -a` 实测）
- 目标：拼多多 8.28.0，bundle `com.xunmeng.pinduoduo`，进程 `pinduoduo`，安装路径：
  `/var/containers/Bundle/Application/5B23F0E9-9A03-4DDE-B81E-E31D4A8998A2/pinduoduo.app/`
- 数据容器（本次定位）：`/var/mobile/Containers/Data/Application/FCD13F7E-ACB3-4805-956B-AEE621CD9FD4/`
- App Group 容器：`/var/mobile/Containers/Shared/AppGroup/A1305D49-8292-4F83-A911-7DB73195E9D1/`
- App 进程状态：`ps -ef` 实测 `501 55445 1 ... /var/containers/Bundle/Application/5B23F0E9-.../pinduoduo.app/pinduoduo`（即运行中，UID 501/mobile）

> 本报告只写实际观察到的内容。静态声明（ATS、URL Scheme、entitlement、字符串常量、候选 path）均不等价于运行期完成或服务端接收；未观察项在“未知与缺口”中列明。

## 0. 边界与只读声明

- 全程只读：仅 `ssh` 执行 `ls/find/grep/ps/du` 与 `scp` 拉取；未执行 frida 注入、未安装/卸载/重启 App、未改设备文件、未 dump Keychain 明文、未触发登录或注册。
- 本报告涉及的敏感值均脱敏：字符串只记录“前 6 字符 + 长度 + sha256 前 16 位”，二进制值只记录长度与 hash；未复制完整 token/ID。
- 所有原始件写入 `projects/pdd/binary_analysis/`（主二进制与 plist 文件名带 sha256 前缀）；未改动 `hooks/`、`capture/` 与其他 teammate 的 scripts。

## 1. 实际使用命令（摘要）

SSH 模板（PowerShell 下 ssh 可能把 host key 警告写到 stderr 并返回 exit code 1，判定以 stdout 为准，用 `2>$null`/`2>&1` 合并）：

```powershell
$key='E:\PythonCodeObject1\ios_reverser_opus\frida-mod\keys\id_ios'
ssh -i $key -p 2223 -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL root@127.0.0.1 "<cmd>"
scp -P 2223 -i $key -o StrictHostKeyChecking=no -o UserKnownHostsFile=NUL root@127.0.0.1:<remote> <local>
```

实际执行的设备侧命令（代表性，均只读）：

```bash
uname -a
ls -la /var/containers/Bundle/Application/5B23F0E9-9A03-4DDE-B81E-E31D4A8998A2/pinduoduo.app/
ls -l  <app>/pinduoduo <app>/Info.plist <app>/NetworkDetectionHostList.plist <app>/pinduoduo.entitlements
find   <app>/Frameworks -type f -exec ls -l {} \;
find   <app>/PlugIns    -type f -exec ls -l {} \;
find   <app> -type f -exec ls -l {} \;          # 315 行，落盘 binary_analysis/bundle_filelist.txt
find   /var/mobile/Containers/Data/Application -maxdepth 2 \
       -name ".com.apple.mobile_container_manager.metadata.plist" \
       -exec grep -l "com.xunmeng.pinduoduo" {} +          # -> FCD13F7E-...
find   /var/mobile/Containers/Shared/AppGroup -maxdepth 2 \
       -name ".com.apple.mobile_container_manager.metadata.plist" \
       -exec grep -l "group.com.xunmeng.pinduoduo" {} +    # -> A1305D49-...
ls -la <container>/{Library,Library/Preferences,Documents,Library/Caches,Library/PinduoduoPrivate,...}
find   <container> -type f -exec ls -l {} \;    # 1213 行，落盘 binary_analysis/container_filelist.txt
ps -ef | grep -i pinduoduo
```

拉取动作：

```powershell
# 主二进制（68,003,696 B，经 relay 约 2 秒完成；拉后改名带 sha256 前缀）
scp ... root@127.0.0.1:<app>/pinduoduo projects/pdd/binary_analysis/pinduoduo.1a7428ea6d3d2141.raw
# 整个 App bundle 资源（315 files / 75,014,172 B）
scp -r ... root@127.0.0.1:<app> projects/pdd/binary_analysis/app_bundle
# 两个 framework + 三个 appex 二进制
scp ... <app>/Frameworks/pddOpus.framework/pddOpus ...
scp ... <app>/Frameworks/PinduoduoLiveActivityBridge.framework/PinduoduoLiveActivityBridge ...
scp ... <app>/PlugIns/{NotificationService,ShareExtension,PinduoduoHomeScreenWidgets}.appex/<同名可执行>
# 容器状态文件：Preferences/*.plist、mmkv/*、Cache.db(+wal)、HTTPStorages、vita_db、PinduoduoPrivate、app group Preferences
```

本地解析（`.venv` Python 3.13.5；脚本只读本地工件、不连设备）：

```powershell
E:\PythonCodeObject1\ios_reverser_opus\.venv\Scripts\python.exe projects\pdd\scripts\pull_bundle_analyze.py
E:\PythonCodeObject1\ios_reverser_opus\.venv\Scripts\python.exe projects\pdd\scripts\pull_bundle_summary.py
```

- `pull_bundle_analyze.py`：plist 解析、Mach-O load commands、bundle 资源分类与 host/keyword grep、主二进制可读字符串扫描、容器 NSUserDefaults/MMKV（启发式）/NSKeyedArchiver/sqlite（含 WAL 本地副本）解析，产出 `binary_analysis/analysis_facts.json`。
- `pull_bundle_summary.py`：从 facts 生成 `binary_analysis/summary_tables.md`（Mach-O 表、资源清单、host 候选、hash 清单），本报告的表格数据与之同源。
- MMKV 解析为**启发式**（按“长度前缀==键长”规则恢复键名，非完整 MMKV 反序列化）；只输出键名，不输出值。NSKeyedArchiver 解析只解析 plist 对象图并解析 `NS.keys` 的 UID 引用，不执行归档类。

## 2. Info.plist 关键项

来源：`<app>/Info.plist`（13,270 B，XML plist，67 个顶层 key）
本地件：`binary_analysis/Info.78784b959e6f86e4.plist`，sha256 `78784b959e6f86e450f06711ffcb82ab1f9fa3d9692ab38cdbda8420a1127604`

| 项 | 值（实测） |
|---|---|
| CFBundleIdentifier | `com.xunmeng.pinduoduo` |
| CFBundleDisplayName / CFBundleName | `拼多多` / `pinduoduo` |
| CFBundleShortVersionString | `8.28.0` |
| CFBundleVersion（build） | `202610181455` |
| CFBundleExecutable | `pinduoduo` |
| MinimumOSVersion | `15.0` |
| CFBundleSupportedPlatforms / PackageType | `iPhoneOS` / `APPL` |
| 构建环境 | `DTSDKName=iphoneos26.1`、`DTPlatformVersion=26.1`、`DTPlatformBuild=23B77`、`DTXcode=2611`、`DTXcodeBuild=17B100`、`DTAppStoreToolsBuild=27A9275`、`BuildMachineOSBuild=24G325` |
| 分发/DRM 线索 | `ITSDRMScheme=v2`、`ITSAppUsesNonExemptEncryption=false` |
| ATS | `NSAppTransportSecurity = {NSAllowsArbitraryLoads: true}`，**无任何域名/WebContent 例外子项** |
| UIBackgroundModes | `audio`、`fetch`、`remote-notification` |
| URL Types / Schemes | 16 组 URL Type、39 个去重 scheme（见下） |
| LSApplicationQueriesSchemes | 46 个（alipay/alipays/mqq/weixin/taobao/openApp.jdMobile/cydia/temuseller/xhsdiscover/snssdk1128 …） |
| LSEnvironment | 不存在（`null`） |
| UIFileSharingEnabled | `false` |
| UIDeviceFamily / UISupportedDevices | `[1,2]` / 28 个机型，含 `iPhone9,4`（本机） |
| NSSupportsLiveActivities(FrequentUpdates) | `true` / `true` |
| UIApplicationShortcutItems | 聊天消息等快捷项（`com.xunmeng.pinduoduo.message_center` 等） |
| volantis.* | `volantis.buildMode=testflight`、`volantis.internalNo=1792306093665`、`volantis.originalId=5`、`volantis.subtype=main`、`volantis.v_commitId=a3cb8250711ac8fac647adf994af946634f0e3af` |
| 隐私描述 | 相机/相册/通讯录/定位/蓝牙/麦克风/FaceID/运动/日历等中文用途描述均存在 |
| `PrivacyInfo.xcprivacy` | 声明访问 API 类别：UserDefaults（1C8F.1/CA92.1）、ActiveKeyboards（54BD.1）、DiskSpace（E174.1/85F4.1）、FileTimestamp（C617.1）、SystemBootTime（35F9.1） |

URL Schemes（按用途摘录）：`pinduoduo`、`pddopen/pddopenpay`、`pinduoduowallet/pddwallet`、`pinduoduopay` 系、`pinduoduodcpay`、`pinduoduounionpay`、`pinduoduoqq`/`tencent1104790111`、`qqwallet1104790111`、`QQ41D9C25F`、19 个 `wx*` 微信 AppID scheme、2 个 Facebook AppID、2 个 Google OAuth client scheme、`qngaccv79cv29i`（额外自定义）、`prefs`。

子 App 的 Info.plist（已拉取）：

- `NotificationService.appex`：`com.xunmeng.pinduoduo.notificationService`，`com.apple.usernotifications.service`，支持 `INSendMessageIntent`。
- `ShareExtension.appex`：`com.xunmeng.pinduoduo.ShareExtension`，`com.apple.share-services`，仅图片 1 张。
- `PinduoduoHomeScreenWidgets.appex`：`com.xunmeng.pinduoduo.homeScreenWidgets`，`com.apple.widgetkit-extension`。

## 3. NetworkDetectionHostList.plist（全文）

来源：`<app>/NetworkDetectionHostList.plist`（1,712 B）
本地件：`binary_analysis/NetworkDetectionHostList.4836957f4ecc22c9.plist`，sha256 `4836957f4ecc22c9f2182b93bb420bf3e757ad8f15e0516ba2f157dca503e9bc`

5 条记录，每条字段一致（`execute_tcp_connect=1`、`execute_tcp_connect_port_443=1`、`execute_ping=1`、`execute_trace_route=1`）：

| domain（原文，含一处尾随空格） |
|---|
| `avatar.yangkeduo.com` |
| `omsproductionimg.yangkeduo.com` |
| `apiv4.yangkeduo.com  `（原文含两个尾随空格） |
| `ws.yangkeduo.com` |
| `t21img.yangkeduo.com` |

说明：该 plist 是网络探测目标清单（域名 + TCP443/PING/TRACEROUTE 开关），**不是**业务 API 路由表；它只提供候选 host，不证明调用。

## 4. App bundle 资源清单与未加密资源 grep

### 4.1 清单

`find <app> -type f` = **315 个文件**；远端 `du -sk` = 89,640 KB；本地完整副本 `binary_analysis/app_bundle/` 为 315 files / 75,014,172 B。其中 `*.bundle` 目录 **72 个**（顶层 70 个 + 嵌套 2 个：`PDDCommentScene.bundle/pdd_comment_effect.bundle`、`PDDVideoPageScene.bundle/PDDVideoPageScene.bundle`）；`*.jsbundle` 文件 **0 个**（本次未发现任何 `.jsbundle` 资源；Lego/H5 资源以 `*.br`、`prebundle/*.zip`、bundle 内 json 形式存在）。

按类型统计（脚本分类，`analysis_facts.json.bundle_resources.by_type`）：

| 类型 | 数量 | 说明 |
|---|---|---|
| `*.plist`（含 xcprivacy） | 80 | 主 Info.plist、NDH、各 bundle/extension 的 Info.plist、Root.plist、SC_Info/Manifest.plist 等 |
| `*.json` | 43 | WebView 桥 `JSAPIDefine.json`、滤镜配置、动画 data.json、countries.json、`config/local-config.json`（0 B）等 |
| `*.js` | 2 | `AlmightyContainer.bundle/Service.js`（27,282 B）、`Filter.js`（22,945 B） |
| `*.strings` | 8 | 各 bundle 本地化 |
| `*.br` | 6 | PDDLive 的 lego 动画 5 个 + `prebundle/com.xunmeng.pinduoduo.iosGardenHome.br` |
| bundle 目录内其余成员 | 124 | Assets.car、png/gif/m4a/ttf/otf、filter.fs/vs 等着色器 |
| 其它（顶层文件/可执行/SC_Info 等） | ~58 | 主二进制、framework/appex 二进制、CodeResources、SC_Info 二进制、PkgInfo 等 |

顶层 70 个 `*.bundle` 目录（名称，按字母序）：`AlipaySDK, AlmightyContainer, AMFaceDetectBase, AMMobileKeychain, AMNavigation, AMSecurityPolicy, APPAvAlbum, DuoduoWallet, PDDAddressScene, PDDAvAlbum, PDDAVBaseKit, PDDAVFloatWindow, PDDAVGallery, PDDAVUtil, PDDBasePhotoBrowser, PDDBizUIKit, PDDBootScene, PDDChatScene, PDDComment, PDDCommentListScene, PDDCommentScene, PDDContentBrowserScene, PDDDynamicView, PDDEffectUIKit, PDDExpressScene, PDDFavorite, PDDFavoriteScene, PDDGoodsDetail, PDDGoodsDetailScene, PDDGoodsListing, PDDGoodsSku, PDDHomeScene, PDDHybrid, PDDLego, PDDLive, PDDLivePublishScene, PDDLiveScene, PDDLiveTabScene, PDDLiveTabService, PDDMall, PDDMallScene, PDDMCEffect, PDDMediaPage, PDDMomentsScene, PDDMPEffectRender, PDDOrder, PDDOrderListScene, PDDPayBizUIKit, PDDPaymentKit, PDDPersonalScene, PDDPlayControl_iOS, PDDSafeModeScene, PDDSearch, PDDSearchKit, PDDSearchScene, PDDShareImageTemplates, PDDShareSharePages, PDDShoppingCartScene, PDDShoppingCartService, PDDSocial, PDDUser, PDDVideoPageScene, PDDVideoPageService, PDDWalletPay, PDDWalletScene, PDDWeb, PTZImagePicker, renderEngine, SGQRCode, TronPlayerMetal`（均带 `.bundle` 后缀）。注意 `prebundle/` 是普通目录（非 `*.bundle`），但内含 `configV2.json`、`web.zip`、`iosGardenHome.br`、`firm.sec/`、`commonres/` 等关键预置件。

值得单列的非普通资源（均已本地只读解析/探测）：

| 资源 | 字节 | 探测结论 |
|---|---|---|
| `prebundle/configV2.json` | 56,208 | **不是明文 JSON**（首字节 `c2 cd 37 9f …`，高熵，UTF-8 解码失败）→ 加密/混淆配置，未解，未参与 grep |
| `prebundle/com.xunmeng.pinduoduo.iosGardenHome.br` | 2,582,806 | brotli 解压出 **20,973,930 B 的 ZIP**（H5 garden 页面：assets/css、字体、模板）；其中出现的 URL 只有 `funimg/commimg/promotion/static.pddpic.com` 等图片/字体 CDN |
| `prebundle/com.xunmeng.pinduoduo.web.zip` | 904 | ZIP，条目：空文件 `web-416061da…`、`com.xunmeng.pinduoduo.web.md5checker`（JSON md5 清单）、`com.xunmeng.pinduoduo.web.manifest` |
| `prebundle/com.xunmeng.pinduoduo.firm.sec/data` | 282,582 | gzip 流，解压 817,476 B 二进制（首 `da c0 94 5b …`，非文本）；未解 |
| `prebundle/com.xunmeng.pinduoduo.firm.sec/…manifest` | 81 | 文本 `PDD_MANIFEST / VERSION: 1.0.0 / KEEP: data …` |
| `AlmightyContainer.bundle/{Service.js,Filter.js,JSAPIDefine.json}` | 27,282 / 22,945 / 4,703 | WebView JS bridge（`registerService`/abTestListener 等）；**未命中**任何 API host 或注册 path |

### 4.2 未加密资源 grep 结果

对 80 个 plist、43 个 json、2 个 js、8 个 strings、6 个 br（解压后）、各类 manifest 全文扫描（大小写不敏感）：

- **候选 API host（bundle 资源内）**：仅 `NetworkDetectionHostList.plist` 的 5 个 yangkeduo 域名（见第 3 节）；`iosGardenHome.br` 内只有 `*.pddpic.com` CDN；`renderEngine.bundle` 图片元数据里是 `ns.adobe.com`/`purl.org`/`www.w3.org`（XMP，噪声）；字体 meta 里是 `fontello.com`。**未加密 bundle 资源中没有发现业务 API host 或注册接口 path**。
- **注册/设备相关关键字（device/register/activate/token/install/pdd_id/api//attest/keychain）**：bundle 资源内命中均为 `Info.plist` 的 `UIRequiredDeviceCapabilities`/`UISupportedDevices`、各 bundle Info.plist 的 minOS 字段、UI 文案（如 “register” 出现在语言资源文本）等**噪声命中**；未在资源文件中发现注册请求路径/密钥。
- 结论：注册/设备/风控相关的**可用字符串证据集中在主二进制可读区**（第 5.3 节），而不是 bundle 资源。

## 5. Mach-O 事实与 FairPlay 判定

### 5.1 Mach-O 全表（本地 Python 解析 load commands）

本地件位于 `binary_analysis/`（文件名带 sha256 前缀）；解析脚本 `pull_bundle_analyze.py`。

| role | 文件（本地） | 大小 | arch | cryptid | cryptoff | cryptsize | LC_UUID | `__TEXT` vmsize/filesize | `__LINKEDIT` vmsize/filesize | minOS / SDK | 依赖 dylib 数 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| main | `pinduoduo.1a7428ea6d3d2141.raw` | 68,003,696 | arm64 (cpusubtype 0) | **1** | 16,384 (0x4000) | **4,096 (0x1000)** | `a54c3a9e-fc1e-3483-9dbd-0da1ed6a7c67` | 50,085,888 / 50,085,888 | 2,752,512 / 2,746,224 | 13.0.0 / 26.1.0 | 61 |
| framework | `frameworks/pddOpus.dcae7547d474ea78.raw` | 314,288 | arm64 | **0** | 16,384 | 180,224 | `56028bb7-3bec-37f8-b192-344c63ab1d4a` | 196,608 / 196,608 | 114,688 / 101,296 | 8.0.0 / — | 3 |
| framework | `frameworks/PinduoduoLiveActivityBridge.bc9516daee7b9ca5.raw` | 197,248 | arm64 | **0** | 16,384 | 81,920 | `cf6413c2-11d2-3050-8ca4-b7c2ca479636` | 98,304 / 98,304 | 81,920 / 66,176 | 13.0.0 / 26.1.0 | 4 |
| appex | `appex/NotificationService.3804804d421cae6b.raw` | 165,392 | arm64 | **1** | 57,344 | **4,096** | `45e1e984-7116-380b-af06-ba834ed05841` | 98,304 / 98,304 | 49,152 / 34,320 | 13.0.0 / 26.1.0 | 13 |
| appex | `appex/PinduoduoHomeScreenWidgets.16d8205d572b24c4.raw` | 569,472 | arm64 | **1** | 294,912 | **4,096** | `422a0def-c653-3a91-b91c-df9f5f251b71` | 425,984 / 425,984 | 81,920 / 77,952 | 14.0.0 / 26.1.0 | 15 |
| appex | `appex/ShareExtension.48bde59cf8bac133.raw` | 200,960 | arm64 | **1** | 65,536 | **4,096** | `c3418129-c41d-3ef8-9261-6ba670a4f4c4` | 114,688 / 114,688 | 49,152 / 37,120 | 13.0.0 / 26.1.0 | 13 |

主二进制另：`filetype=2 (MH_EXECUTE)`、`ncmds` 含 `LC_MAIN`、`LC_CODE_SIGNATURE {dataoff: 66,296,784, datasize: 1,706,912}`；`crypt_region_sha256=92b8ecf22afe20ea82ab67ab8aa42fb5`。

### 5.2 FairPlay / cryptid 判定（关键结论）

- 主二进制 `LC_ENCRYPTION_INFO_64`：`cryptid=1`，但 `cryptoff=16384`、`cryptsize=4096`——**只标记了 `__TEXT` 中 4 KB 一段为“加密”，不是整段 `__TEXT`（50,085,888 B）**。这与常规 App Store 全量 FairPlay（cryptsize≈整个 `__TEXT`）不同，属于**部分加密标记**。
- 该 4 KB 区间实测熵 = **7.9565**（近似密文/随机），紧随其后区间采样熵 = 6.3676（代码/字符串常见区间）；区间内容不是全 `0xFF`。→ 该 4 KB 可能仍是密文/残页，**不能用它建立调用链**。
- 其余 `__TEXT` 可读：主二进制可读字符串统计到 343 个 host 候选、899 个唯一 URL 形态串、623 个 `/api/...` path（详见 5.3）——**主体代码区处于加密区间之外，字符串/常量/metadata 可做静态分析**。
- 两个 framework（pddOpus、PinduoduoLiveActivityBridge）`cryptid=0`，可完整静态读；三个 appex 同样是 `cryptid=1` + `cryptsize=4096` 的 4 KB 标记模式。
- 配套：`SC_Info/` 存在 `pinduoduo.sinf`（1,072 B，首 8 字节 `00000430 73696e66` = FairPlay `sinf`）、`pinduoduo.supp/suppf/supx/v4.supp/v5.supf`、`Manifest.plist`（`SinfPaths=[SC_Info/pinduoduo.sinf]`，并列出 3 个 appex 的 sinf 复制路径）+ `_CodeSignature/CodeResources`。→ 该安装包带 App Store 式 FairPlay 包装；**但主二进制当前只有 4 KB 位于 cryptid=1 区间，不能据此声称“整包已解密”**，也不能据此声称“整包不可静态分析”。精确结论：**主体可读、4 KB 区间未解**。

### 5.3 主二进制可读区字符串（候选，非行为证明）

对 `pinduoduo.1a7428ea6d3d2141.raw` 全文（排除 4 KB 加密区上下文）做 host/URL/keyword 扫描，主要结果：

- **pdd 家族 host 107 个**，其中 API/业务候选（节选）：
  `api.pinduoduo.com`、`api-staging.pinduoduo.com`、`api-ipv6.pinduoduo.com`、`api.yangkeduo.com`、`api-staging.yangkeduo.com`、`api-ipv6.yangkeduo.com`、`tapi-ipv6.yangkeduo.com`、`apiv4.yangkeduo.com`、`apiv2.hutaojie.com`、`apm.pinduoduo.com`、`apm-a.pinduoduo.com`、`apm.hutaojie.com`、`meta.pinduoduo.com`、`meta.yangkeduo.com`、`m.pinduoduo.net`、`apiv2.pinduoduo.net`、`mobile.yangkeduo.com`、`app.yangkeduo.com`、`app1/app2.yangkeduo.com`、`ws.yangkeduo.com`、`log.pinduoduo.com`、`titan.pinduoduo.com`、`titan-mt.pinduoduo.com`、`pfs.pinduoduo.com`、`ims.pinduoduo.com`、`social.pinduoduo.com`、`u.pinduoduo.com`、`wxsdk.pinduoduo.com`、`qqsdk.pinduoduo.com`、`file[-b/-ipv6].pinduoduo.com`、`images[-1/-2].pinduoduo.com`、`im-emoticon.pinduoduo.com`、`mai.pinduoduo.com`、`th.pinduoduo.com`、`ac.pinduoduo.com`、`tk.hutaojie.com`、`cmta.yangkeduo.com`、`starlord.yangkeduo.com`、`cdn.pinduoduo.com`。
  CDN/图片类（略）：`*.pddpic.com`、`*.pddugc.com`、`pinduoduoimg.yangkeduo.com` 等。
- **host 角色映射（同段字符串出现，属候选配置键）**：
  `http://api.yangkeduo.com` + `app_domain`；`http://app.yangkeduo.com` + `chat_service`；
  `http://api.pinduoduo.com` + `bad_network_detect_api_host_h5_host`；
  `http://m.pinduoduo.net` + `bad_network_detect_api_host_third_host`；`http://www.qq.com`（third host 候选）。
- **`/api/` path 623 个**；其中含注册/设备/风控/账号关键字的 52 个（全部为静态字符串，未验证调用），重点：
  - 设备信息：`/api/social/device/info/report`、`/api/app/info/report/wrapper`
  - 风控 token：`/api/rctk/token/public`、`/api/aquarius/risk/report`
  - 账号/绑定/登录：`/api/sigerus/login_mobile|login_apple|login_credit_mobile|login_ticket_mobile|verify/login|verify/unbind_login|bind/weixin|force/bind/weixin|change/bind/mobile|operate/bind/mobile|update/bind/popup/status|check_change_login|account/change/login`、`/api/apollo/query/user/bind/mobile_id`、`/api/apollo/remove/bind/dot`、`/api/apollo/v3/user/account/change_login_info`、`/api/apollo/query_login_history`、`/api/boron/v5/bind/data`、`/api/boron/v5/login/data`、`/api/polemon/check_change_login_info`、`/api/galilei/valid/token`、`/api/one/userdata`
  - 其它：`/api/dunkirk/liveactivity/push/create/token/report`、`/api/winnie/message_box_seq/pdd_id_un_read`、`/api/luther/user/status/update`、`/api/barbera/user/personal/feature`、`/api/cusco/...`、`/api/zaire_biz/conv/users`。
- **TM 安全/风控 SDK 字符串（类名/模板）**：`TMDevice/TMDeviceInfo/TMPddId/TMRiskManagement/TMSecurityGuardSDK/TMKeychainUtils/TMKeychainHelper/TMJailbreakInfo/TMRockInfo/TMRockManager/TMNetworkInfo/TMCPUInfo/TMBatteryInfo/TMLocationInfo/TMSignature/TMGrayService/TMAsyncReport/TMOutputFormatter` 等；模板 `__TM_SECURITY_DEVICE__`、`encode_pdd_id`、`encode_server_time`、`encode_random_number`、`encode_device_id1`、`encode_device_id2`、`encode_end`；`anti_token_no_device_id`。
- **越狱/环境检测候选字符串（静态检测面，待动态证实）**：`/Applications/Cydia.app`、`/private/var/lib/apt/`、`cydia://`、`/Library/MobileSubstrate/DynamicLibraries/FlyBirdRemoteControl.dylib`、`…/FlyBirdRemoteControl.plist`、`/var/mobile/Documents/flybird/`、`/var/mobile/Media/TouchSprite`、`/System/Library/CoreServices/SystemVersion.plist`；另有 `Proxima` / `TACMContext` / `acfi/apcfi/acafi` 等 VM/CFI 保护字符串（反篡改候选）。
- **内置风控 token 常量**：存在硬编码 `pdd_builtin_risk_token`，值形如 base64url 63 字符（前 6=`005C2s`，sha256 前 16=`…`，此处不复制完整值）；同段还有 `volantis.internalNo=1792306093665`、`volantis.originalId=5`、`8.28.0/202610181455`、`prebundle/configV2`、`iris_cache_age` 等配置键。
- **IDFA/IDFV/安装信息字段（字符串键名）**：`install_time`、`ad_token`、`resume_time`、`pdd_id`、`user_agent`、`dev_status`、`app_mode`、`network_operator`、`idfa_source`、`new_install`、`report_idfa`、`am_device_cut_idfa_8_7_0`、`am_device_report_idfa_8_7_0`、`pdd_am_device_idfv_6_91_1`、`__DEVICE_ID__`、`__IDFA_ID__`、`__SYNC_ID__`、`__ACCESS_TOKEN__`、`__JS_SECURE__`、`keychain_key/keychain_value`、`AMMobileKeychain`、`com.xunmeng.pinduoduo.keychaincache`、`kPDDRiskManagementKeyChainIdCacheKey`、`__AM_KEYCHAIN_ID__`。
- **rctk 风控参数族**（同一字符串段）：`rctk_plat=iOS&rctk_ver=%@&rctk_ts=%@&rctk_nonce=%@&rctk_rpkg=%@&rctk_post=%@`、`sctk`、`debug_rctk`。
- **RC4/AES 等加密常量**：`RSA encrypted error`、`Loader#CanOpenReporter`、`TACMContext.m`、`BinaryStatus`/`__TEXT`/`__text`（反篡改检测候选）。
- **噪声/假阳性说明**：host 正则会把 `CDLHXX6TH8.com.xunmeng.pinduoduo` 中的 `CDLHXX6TH8.com` 命中为 host（实为 Team ID 前缀，非域名）；`pinduoduo.task.com.consume/manufacture` 为任务队列名；`.cc` 命中多为 WebRTC 源文件名（如 `jseptransportcontroller2.cc`）。以上均不作为 host 结论。

### 5.4 链接的 dylib（主二进制 61 项，实测）

`libbz2.1.0/libc++.1/libiconv.2/libresolv.9/libsqlite3/libz.1` + 系统框架：`AVFoundation, AVKit, Accelerate, AdSupport, AddressBook, AssetsLibrary, AudioToolbox, CFNetwork, CloudKit, Contacts, ContactsUI, CoreAudio, CoreBluetooth, CoreFoundation, CoreGraphics, CoreLocation, CoreMedia, CoreMotion, CoreServices, CoreSpotlight, CoreTelephony, CoreText, CoreVideo, EventKit, Foundation, GLKit, ImageIO, JavaScriptCore, LocalAuthentication, MediaPlayer, MessageUI, Metal, MetalKit, MobileCoreServices, OpenGLES, PassKit, Photos, PhotosUI, QuartzCore, QuickLook, Security, StoreKit, SystemConfiguration, UIKit, UserNotifications, VideoToolbox, WebKit, WatchConnectivity, SpriteKit, iAd, CoreImage`；自有：`@rpath/pddOpus.framework/pddOpus`。

> 注：主二进制**没有** `LC_LOAD_DYLIB .../DeviceCheck.framework/DeviceCheck`，但二进制内含 `_OBJC_CLASS_$_DCDevice` 字符串与 `/System/Library/Frameworks/DeviceCheck.framework/DeviceCheck` 路径字符串，且未发现 `DCAppAttestService`/`AppAttest`/`attestKey` 字符串。→ “是否使用 DeviceCheck/App Attest”**未确定**，仅列候选（需动态取证）。

## 6. 签名 / entitlements / SC_Info（静态解析）

### 6.1 嵌入 Code Signature（从主二进制 `LC_CODE_SIGNATURE` 解析）

`dataoff=66,296,784`, `datasize=1,706,912`，SuperBlob（`fade0cc0`）6 个 blob：

| blob | magic | 长度 | 内容 |
|---|---|---|---|
| 0x0 CodeDirectory | `fade0c02` | 647,709 | version `0x20500`，flags `0`（**非 ad-hoc、无 get-task-allow**），ident `com.xunmeng.pinduoduo`，nCodeSlots 16,186，codeLimit 66,296,784，teamID **`CDLHXX6TH8`** |
| 0x2 requirements | `fade0c01` | 104 | — |
| 0x5 entitlements | `fade7171` | 2,973 | 见 6.2 |
| 0x7 DER entitlements | `fade7172` | 1,806 | DER 版 entitlements |
| 0x1000 CodeDirectory（备用） | `fade0c02` | 1,036,257 | 同一 ident/teamID |
| 0x10000 CMS | `fade0b01` | 4,392 | 证书链字符串含 `Apple iPhone Certification Authority`、`Apple Root CA`、`Apple Inc.`、`Apple iPhone OS Application Signing`、OCSP `ocsp.apple.com` → Apple 签发链（App Store 式） |

CodeDirectory 首 blob 的 cdhashes 记录 `+fZX1a35b1r5SR3ehGTa5+KAgp8=`、`paVm6JTapxAwyK4+6nqiu8pBQf4=`（sha1/sha256 双 CD 结构）。

### 6.2 嵌入 entitlements（来自 CMS/entitlements blob，实测）

- `application-identifier = CDLHXX6TH8.com.xunmeng.pinduoduo`
- `com.apple.developer.team-identifier = CDLHXX6TH8`
- `aps-environment = production`
- `com.apple.developer.ubiquity-kvstore-identifier = CDLHXX6TH8.com.xunmeng.pinduoduo`
- `com.apple.developer.associated-domains`（21 条）：`applinks:app.yangkeduo.com, 4pn.cn, y4n.cn, social.pinduoduo.com, app1/app2.yangkeduo.com, wxsdk.pinduoduo.com, qqsdk.pinduoduo.com, m.xnfaavji.cn, www.bkhitaik.cn, www.bozhjovq.cn, www.bxbneklo.cn, m.bxcszlmm.cn, 3p4.cn, u7x.cn, 4a9.cn, u.pinduoduo.com, sdf98f.com, srgnmsrg.com, app1.3p4.cn, app1.u7x.cn`
- `com.apple.developer.icloud-container-identifiers/ubiquity = iCloud.com.xunmeng.hpref`；`icloud-container-environment = Production`；`icloud-services = CloudKit, CloudDocuments`
- `com.apple.developer.in-app-payments`：7 个 merchant（`merchant.com.xunmeng.pinduoduo`、`merchant.com.ebpphk.pinduoduo.antom[.test]`、`merchant.com.xunmeng.pinduoduo.union[.test]`、`merchant.com.xunmeng.pinduoduo.antom[.test]`）
- `com.apple.security.application-groups = group.com.xunmeng.pinduoduo`
- `com.apple.developer.networking.wifi-info = true`；`com.apple.developer.kernel.extended-virtual-addressing = true`；`com.apple.developer.kernel.increased-memory-limit = true`；`com.apple.developer.applesignin = Default`；usernotifications.communication/time-sensitive = true。

### 6.3 一致性观察（需注意的异常）

- `Info.plist` 内 `volantis.buildMode = testflight`；嵌入签名 CMS 为 Apple 链 + production aps + 无 get-task-allow。
- **但 bundle 内还有一个独立文件 `<app>/pinduoduo.entitlements`**（2,726 B，XML，sha256 `892eff7a835dda00…`），其内容与嵌入签名 entitlements **不一致**：其中 `aps-environment = development`，且**没有** `application-identifier` / `team-identifier`，其余键（icloud、associated-domains、in-app-payments、kernel.* 等）大体相同。该文件来源不明（可能为打包/重签残留），**不能作为真实签名依据**；是否影响安装/运行未验证（只读，不重签不重装）。
- 文件 mtime 观察：bundle 内容文件多为 `Oct 18 00:50/00:51`；主二进制/Info.plist/SC_Info/_CodeSignature/appex 二进制为 `Oct 18 08:49`，与 installd 安装时更新签名类文件的模式一致（仅静态 mtime，不证明具体安装渠道）。

## 7. App 数据容器与注册状态（只读）

### 7.1 容器定位

`/var/mobile/Containers/Data/Application/FCD13F7E-ACB3-4805-956B-AEE621CD9FD4/`
- `.com.apple.mobile_container_manager.metadata.plist`（536 B，sha256 `05a4794133971ac9…`）实测：`MCMMetadataIdentifier` 匹配 `com.xunmeng.pinduoduo`（长度 21，前 6=`com.xu`，sha256 `c4540725…`）、`MCMMetadataContentClass=2`、`MCMMetadataUUID`（36 字符，前 6=`9856B0`）、`MCMMetadataUserIdentity.posixUID=501`、`ContentProtectionClass=0`。
- App Group：`/var/mobile/Containers/Shared/AppGroup/A1305D49-8292-4F83-A911-7DB73195E9D1/`，metadata 标识 `group.com.xunmeng.pinduoduo`，`Library/Preferences/group.com.xunmeng.pinduoduo.plist`（366 B）。
- 容器文件总数（`find`）= 1,213（含缓存、日志、mmkv、DB 等；清单落盘 `binary_analysis/container_filelist.txt`）。

### 7.2 目录清单（实测）

- `Library/`：`AMFoundation/`（AMI18N zh、zh_hash）、`AMMConfigCenter/`（`_amm_new_config_file_.txt` 2,566,640 B、`abExperimentData.txt` 688,506 B、`newAbFeatures.txt` 99,613 B）、`Application Support/`（空）、`Caches/`、`Cookies/`（`Cookies.binarycookies` 978 B）、`HTTPStorages/com.xunmeng.pinduoduo/`、`PinduoduoPrivate/`（ElasticLayer、PINDiskCache 共享缓存）、`Preferences/`、`Saved Application State/`、`SplashBoard/`、`WebKit/`、`com.xunmeng.pinduoduo_ammcomponents/`。
- `Library/Preferences/`：`com.apple.AdSupport.plist`（110 B）、`com.xunmeng.pinduoduo.plist`（578 B，二进制 plist）。
- `Documents/`：`ChatFile/`、`MomentsAudio/`、`com.pdd.legoLibCaches/`、`mmkv/`（79 个文件，含 `.crc`）、`splashes/`、`vita_db`(+`-shm`/`-wal`)。
- `Library/Caches/`：`AMZeusReport/`、`CloudKit/`、`KSCrash/`、`Logs/`（`PDD_20261021.xlog` 511,886 B、`PDD.mmap1_10`/`mmap2_9`、`PDD.flushmark`）、`NWCaton/`、`OCClassUsagelog/`、`PNet/`、`TronCache/`、`WebKit/`、`com.amwebimage.image_metadata.db`(+wal)、`com.lego.bundle.LegoV8Bundle/`、`com.pinterest.PINDiskCache.PDDCacheShared[User]/`、`com.xunmeng.pinduoduo/`（`Cache.db` 49,152 B + `-wal` 2,336,072 B，`fsCachedData/`、`titan/`）、`default/`、`legoview/`、`sdcardId`（36 B）。
- `Library/HTTPStorages/com.xunmeng.pinduoduo/`：`httpstorages.sqlite` 4,096 B + `-wal` 20,632 B。
- `Library/PinduoduoPrivate/com.pinterest.PINDiskCache.PDDCacheShared/`：`ElasticLayer%2Ebackup_data_elasticlayer_key`、`ElasticLayer%2Epdd_version_key`、`crashStats%2E…`、`home%2Ehome_list_doubule_cache_key`（39,021 B）、`user%2ELuaLastUploadDeviceInfo`（986 B）、`user%2ELuaLastUploadDeviceInfoTime`（223 B）等。
- `tmp/`、`SystemData/`、`CloudKit/`、`StoreKit/`（空或仅系统目录）。

### 7.3 NSUserDefaults：`Library/Preferences/com.xunmeng.pinduoduo.plist`

578 B，sha256 `3e104b7e408fd8a5…`，二进制 plist，10 个顶层 key（值已脱敏）：

| key | 类型 | 实测摘要（脱敏） |
|---|---|---|
| `client_ip_info` | dict | 子 key：`country, client_ip, city, isp, province`（值未复制） |
| `kAMMAPPNewUIDVersionKey` | str | 长度 0（空串） |
| `CKPerBootTasks` | array | 1 项，字符串长度 24（前 6=`CKAccc`） |
| `__DEVICE_TOKEN__` | str | **存在**，长度 64（hex 形态，前 6=`278ed6`，sha256 `cfc45704…`） |
| `LegoV8BundleExpireTimeMMKV` | str | 长度 6，值为 `8.28.0` |
| `__JS__.kPPDDChatDiskCleanManagerLastClearTimeKey` | date | `2026-10-21T08:16:52.351`（容器本地时区） |
| `BuglySDKInfos` | dict | 1 个子 key（`fcff553585`） |
| `PddSecSDK-TMSEQ` | int | 4 |
| `CKStartupTime` | int | 10 位数字（脱敏 hash `e50b9782…`） |
| `loader_tsa` | int | 13 位数字（脱敏 hash `e2a889ee…`） |

### 7.4 App Group 共享 NSUserDefaults：`group.com.xunmeng.pinduoduo.plist`

366 B，sha256 `5ec918455f9b50e8…`，10 个 key（值已脱敏；**这是本次最直接的“安装/会话状态”证据**）：

| key | 类型 | 实测摘要（脱敏） | 判读 |
|---|---|---|---|
| `install_token` | str | **存在**，长度 36（UUID 形态，前 6=`80564A`，sha256 `2c68ef27…`） | 安装标识 token 已落盘 |
| `risk_token` | str | **存在**，长度 69（前 6=`00G476`，sha256 `929a66e0…`） | 与二进制内置 `pdd_builtin_risk_token`（`005C2s…`，63 字符）同风格但值不同 → 运行期下发/轮换候选（未验证生成方） |
| `curPddId` | str | 长度 8（前 6=`imjn1y`） | 存在 pdd_id（未登录也可能有游客 id） |
| `curUin` / `curUserId` / `curAT` / `lastAT` | str | 均为长度 0（空） | **当前未登录**（无账号 AT/UIN 落盘） |
| `curAppNameForUA` | str | 长度 13（前 6=`Mobile`） | UA 用 App 名 |
| `curAppBadge` | int | 0 | — |
| `app_notification_cid_sync_fix_7860` | bool | true | AB/修复开关 |

### 7.5 MMKV（`Documents/mmkv/`，启发式键名恢复）

共 79 个目录条目（约 76 个文件 + `hybrid/` 子目录，含 `.crc`；本次从设备拉取其中 6 个关键文件到本地）。按“长度前缀==键长”启发式恢复键名（只列键名，不解读值）：

| MMKV 文件 | 大小 | 恢复到的键（节选，启发式） |
|---|---|---|
| `com.xunmeng.pinduoduo.keychaincache` | 16,384 | **`kPDDRiskManagementKeyChainIdCacheKey`**（值形态为 36 字符 UUID，不复制） |
| `StartupMMKVID` | 524,288 | `PDD_LAST_INSTALL_VERSION`、`PDD_ICONFONT_FILE_URL_MMKV_KEY`、`PDD_MENU_TITLE_WIDTH_CACHE`、`PDD_SPLASH_CACHE_*`、`device_reboot`、`home_list_doubule_cache_key`、`cache.home.momnent.entry`、`data.dic.home.page`、`find_same_goods`、`lastPageUrlWithParams`、`lastLegoPageDomain`、`homepage_risk_cell`、`kPDDHomePreloadLegoNode`、`kPDDHomeReportLegoNode`、`app_name_for_ua`、`expireTimestamp`、`system_memory_pressure`、`launchedByPullLive`，以及 `api.pinduoduo.com`、`api.yangkeduo.com`、`commimg-1.pddpic.com`（作为字符串值/键命中，启发式可能混入值） |
| `mmkv.default` | 32,768 | `badge_message_box`、`badge_pddid_message_box`、`badge_order_un_pay`、`badge_order_un_comment`、`badge_mall_message` …（徽标类）；`kPDDLoginOverseaCacheKey`、`default_login_types`、`others_login_types`、`float_bar_login_type`、`ab_*_key_0774/0776/0777/0779`、`exp_*`、`gray*`、`config*`、`lego_push_banner_silent_time[_each_opb/_home]`、`screenshot_prevent_path`、`vita_has_migrate_schemas`、`use_oversea_bar_style` |
| `http_dns_origin_persist_mmkv_v2` | 16,384 | `AMHttpDNSOrigin`；字符串命中 `api.pinduoduo.com`、`meta.pinduoduo.com`（HTTPDNS 持久化 host 候选） |
| `hub.mmkv.personal.pdd` | 16,384 | `pdd_personal_hub_data` |
| `mmkv.user.util.pdd` | 16,384 | 未恢复（文件头 declared size=0） |

> MMKV 为启发式解析，键名列表可能含少量噪声（值内字符串/归档内部键），仅作候选；未输出任何 MMKV 值。

### 7.6 NSKeyedArchiver 私有缓存对象键（只解析对象图）

- `user%2ELuaLastUploadDeviceInfo`（986 B，sha256 `0a35eab5…`，`$archiver=NSKeyedArchiver`，对象 34）：归档 dictionary 的键（已解析 UID 引用，只列键名）：
  **`uuid`、`is_loc_enabled`、`time_sensitive`、`system_version`、`live_activity_enabled`、`lock_screen`、`is_push_enabled`、`voip_token`、`device_token`、`banner`、`push_auth_status`、`notice_center`、`is_ct_enabled`、`device_model`、`vender_id`（原文拼写）**。
  → 这是“设备/推送/定位信息上报”载荷的字段结构候选；值未解析输出。
- `user%2ELuaLastUploadDeviceInfoTime`（223 B，sha256 `30b7f6d6…`）：归档 `NSDate`，实测 `2026-10-21T16:14:08`（本地时区）——与 App 启动时间线一致的上报时间点。
- `ElasticLayer%2Ebackup_data_elasticlayer_key`、`ElasticLayer%2Epdd_version_key`：NSKeyedArchiver（140/144 B），未展开出业务键。
- `Library/com.xunmeng.pinduoduo_ammcomponents/ammcomponents.meta`：2,006 B，`bplist00` + NSKeyedArchiver（可见 `com.xunmeng.pinduoduo.fi…` 前缀对象），本次未完整展开（未知项）。

### 7.7 其它状态文件

| 文件 | 大小/sha256 | 观察 |
|---|---|---|
| `Library/Caches/sdcardId` | 36 B，sha256 `ac8ae073…`；UUID 形态（前 6=`8BB1D8`，值 hash `ac8ae073739a41f0`） | 设备/存储卡标识候选；值未复制 |
| `Library/Preferences/com.apple.AdSupport.plist` | 110 B，sha256 `f1ee84d0…` | `ShouldEnforceATP=true`；`LastRegionalEnforcementCheck` = `2026-10-21T08:20:04`（系统 ATT 区域检查状态，非 App 自己的 ATT 授权状态） |
| `Library/Caches/com.xunmeng.pinduoduo/Cache.db`（NSURLCache，含 `-wal` 本地副本解析） | db 49,152 B / wal 2,336,072 B | 81 条 response 记录；host 统计：`114.110.97.97`(48)、`101.35.204.35`(32)、`meta.pinduoduo.com`(1)。**已观察到的请求（历史缓存）**：`http://114.110.97.97/v3/d`、`http://101.35.204.35/v2/d`、`http://101.35.204.35/v3/d`、`http://meta.pinduoduo.com/api/app/v1/bd/query` |
| `Library/HTTPStorages/com.xunmeng.pinduoduo/httpstorages.sqlite`（含 wal） | 4,096 B / 20,632 B | 表 `alt_services(partition, host, alternateHost, port, alternatePort, type, creation_time, expires_time)`，当前 **0 行** |
| `Documents/vita_db`（含 wal） | 4,096 B / 49,472 B | 表：`vita_uri_table(uri,compId,path,compVersion,absolutePath,installTime,fileSize,md5)`、`vita_access_record_table(compId,compVersion,accessCount,accessTimelist,…)`（动态 bundle 管理） |

> Keychain（`/var/Keychains/keychain-2.db`）按边界**未读取/未 dump**，因此 `__ACCESS_TOKEN__`、`AM Keychain ID` 等是否真实落入 Keychain、以及 access group 实际使用情况：**未知**。

## 8. 结论区：候选注册入口 / 状态存储 / 未知

### 8.1 候选设备/安装注册链路（静态候选，未运行验证）

1. **安装标识与共享状态（已落盘，实证）**：App Group `group.com.xunmeng.pinduoduo` 的 `install_token`（36 字符 UUID 形态）、`risk_token`（69 字符）、`curPddId`（8 字符）存在；`curAT/curUin/curUserId` 为空 → 当前未登录。容器 NSUserDefaults 中 `__DEVICE_TOKEN__`（64 hex）、`client_ip_info` 存在。
2. **设备信息上报候选**：`/api/social/device/info/report`、`/api/app/info/report/wrapper`；`PinduoduoPrivate/user.LuaLastUploadDeviceInfo` 的字段（`device_token/voip_token/device_model/vender_id/system_version/…`）+ 上报时间戳已存在 → 静态与本地落盘两侧互相印证“上报载荷结构”，但**具体 host、参数签名、服务端响应未观察**。
3. **风控 token 候选**：`/api/rctk/token/public` + `rctk_*` 参数族；`/api/aquarius/risk/report`；二进制内置 `pdd_builtin_risk_token`；运行期 `risk_token`（app group）——生成/刷新链路（TM SDK）是下一个动态取证点。
4. **账号绑定/登录候选**：`/api/sigerus/*`（login/bind/verify/unbind）、`/api/apollo/*`（bind mobile_id、登录历史、改登录信息）、`/api/boron/v5/{bind,login}/data`、`/api/polemon/check_change_login_info`、`/api/galilei/valid/token`、`/api/one/userdata`。
5. **TM 安全 SDK（PddSecSDK/TM*）**：`__TM_SECURITY_DEVICE__` + `encode_pdd_id/server_time/random_number/device_id1/device_id2/end`、`TMPddId`、`TMRiskManagement`、`TMSecurityGuardSDK`、`TMKeychainUtils`、`TMJailbreakInfo` 等类名 → 设备指纹/越狱检测/Keychain 读取的静态入口集合；`PddSecSDK-TMSEQ` 在 NSUserDefaults 有状态值。
6. **Keychain 侧候选**：`kPDDRiskManagementKeyChainIdCacheKey`（MMKV 缓存 Keychain ID，值 UUID 形态）、`__AM_KEYCHAIN_ID__`、`com.xunmeng.pinduoduo.keychaincache`、`AMMobileKeychain`/`AMMobileKeychainQuery` 类名、`keychain-access-groups` 未在嵌入 entitlements 中声明（只有 app group）。
7. **IDFA/IDFV 候选**：AdSupport 框架已链接；字符串键 `idfa_cache/_idfv_cache/pdd_am_device_idfv_6_91_1/am_device_cut_idfa_8_7_0/am_device_report_idfa_8_7_0`；AdSupport 系统 plist `ShouldEnforceATP=true`（ATT 强制标志，非 App 授权结果）。
8. **Push/LiveActivity**：`device_token`、`voip_token` 上传字段 + `/api/dunkirk/liveactivity/push/create/token/report` + `PinduoduoLiveActivityBridge.framework`（cryptid=0，可静态分析）。
9. **网络锚点（候选 host）**：`api.pinduoduo.com` / `api.yangkeduo.com`（含 `app_domain` 配置键）/ `apiv4.yangkeduo.com`（NDH）/ `apiv2.hutaojie.com`（report wrapper/APM）/ `meta.pinduoduo.com`（已观察 `/api/app/v1/bd/query`）/ `m.pinduoduo.net`（`bad_network_detect_api_host_third_host`）/ `ws.yangkeduo.com`（NDH）/ `apm*.pinduoduo.com`（APM 上报）。另有明文 IP 的网络探测请求（`114.110.97.97/v3/d`、`101.35.204.35/v2/d|/v3/d`，NSURLCache 观察）。
10. **反检测候选（供动态取证参考，未验证）**：Cydia/apt/cydia:// 路径、MobileSubstrate 目录、`FlyBirdRemoteControl.dylib`、`/var/mobile/Documents/flybird/`、`/var/mobile/Media/TouchSprite`、`__TEXT/__text` 与 `BinaryStatus` 字符串、`Proxima/TACMContext` VM/CFI 保护。

### 8.2 未知项 / 未观察（不得当成已完成）

- **未动态验证**任何 API 调用、签名算法、风控参数生成；静态 `/api/*` 与 host 的对应关系仅来自同段字符串（`app_domain` 等配置键），**未证明实际请求**。
- **Keychain 明文未读**（边界禁止）：`__ACCESS_TOKEN__`/AM Keychain ID/`kPDDRiskManagementKeyChainIdCacheKey` 实际存储位置、可访问性、access group 均未知。
- **4 KB cryptid=1 区间未解**：内容未知，不能用于调用链；也不能据此推断整包 FairPlay 状态。
- **加密/未解资源**：`prebundle/configV2.json`（56,208 B，非明文）、`prebundle/com.xunmeng.pinduoduo.firm.sec/data`（gzip→817,476 B 二进制）、`ammcomponents.meta`（NSKeyedArchiver 未展开）。`iosGardenHome.br`（brotli→20.9 MB H5 ZIP）仅做了 host 抽样，未逐文件分析。
- **签名异常未解释**：bundle 内 `pinduoduo.entitlements`（aps=development、无 app-id/team-id）与嵌入 CMS entitlements（aps=production、team `CDLHXX6TH8`）不一致，来源与影响未知。
- **App Attest / DeviceCheck 用法未知**：仅发现 `_OBJC_CLASS_$_DCDevice` 字符串与 DeviceCheck 框架路径字符串；无 `DCAppAttestService`/`attestKey` 字符串，无 DeviceCheck `LC_LOAD_DYLIB`；`generateTokenWithCompletionHandler` 方法名归属未确认。
- **ATT/IDFA 实际值未知**：未读取 ATT 授权状态（`AdSupport.plist` 只有系统区域强制标志），未验证 IDFA 是否被采集/上报。
- **服务端状态未知**：是否已注册/风控是否通过、`install_token`/`risk_token` 是否被服务端消费均未观察。
- 本次未做网络抓包、未注入、未登录、未重装、未修改设备状态；`capture/`、`hooks/` 下内容属于其他 teammate，本报告未引用为证据。

## 9. 工件清单与 sha256（核心件）

完整清单（含全部容器文件）见 `binary_analysis/summary_tables.md` 末尾“file hashes of pulled originals”一节；容器/DB/mmkv 的 hash 也在 `analysis_facts.json` 与 `summary_tables.md` 中。

| 本地路径（相对 `projects/pdd/`） | 大小 | sha256 |
|---|---|---|
| `binary_analysis/pinduoduo.1a7428ea6d3d2141.raw` | 68,003,696 | `1a7428ea6d3d214161b4bdd2ce970e8fb26715a66e6fa734a0e60db8645d5a14` |
| `binary_analysis/Info.78784b959e6f86e4.plist` | 13,270 | `78784b959e6f86e450f06711ffcb82ab1f9fa3d9692ab38cdbda8420a1127604` |
| `binary_analysis/NetworkDetectionHostList.4836957f4ecc22c9.plist` | 1,712 | `4836957f4ecc22c9f2182b93bb420bf3e757ad8f15e0516ba2f157dca503e9bc` |
| `binary_analysis/pinduoduo.892eff7a835dda00.entitlements` | 2,726 | `892eff7a835dda0042b66a84fe34cdc25ae69f65845a0782ee89de2ab4fde6a0` |
| `binary_analysis/PrivacyInfo.1719a0bf86fa8381.xcprivacy` | 1,384 | `1719a0bf86fa83813a6546b87f8894346655c81ff17d00df9eb4bd88a1433be6` |
| `binary_analysis/frameworks/pddOpus.dcae7547d474ea78.raw` | 314,288 | `dcae7547d474ea7821df52a4eaaa174223e926470451995dd607e17fc48487d0` |
| `binary_analysis/frameworks/PinduoduoLiveActivityBridge.bc9516daee7b9ca5.raw` | 197,248 | `bc9516daee7b9ca5838c629458053a66dfe5cbc70d2cb3a1307867591c6613ab` |
| `binary_analysis/appex/NotificationService.3804804d421cae6b.raw` | 165,392 | `3804804d421cae6bc3cb601d00257319f0eb42c3dc4d60156886c29bfdb4570c` |
| `binary_analysis/appex/PinduoduoHomeScreenWidgets.16d8205d572b24c4.raw` | 569,472 | `16d8205d572b24c4d0b760ed97f3f7534a2ebc795bb36e9db54ae65d600ed983` |
| `binary_analysis/appex/ShareExtension.48bde59cf8bac133.raw` | 200,960 | `48bde59cf8bac133807867a13d4ffe0799a718a99a51224a0ca959325fb9940e` |
| `binary_analysis/container/Preferences/com.xunmeng.pinduoduo.3e104b7e408fd8a5.plist` | 578 | `3e104b7e408fd8a5ba27918e05f9178a550bae45459de183f061c104263d8ef4` |
| `binary_analysis/container/Preferences/com.apple.AdSupport.f1ee84d05668cb30.plist` | 110 | `f1ee84d05668cb303d7d0076fe315ba8ec47ad17aa3fa2479e80a8fa11d86987` |
| `binary_analysis/container/appgroup/group.com.xunmeng.pinduoduo.plist` | 366 | `5ec918455f9b50e81b4667a79e7ee3a1cb21b2a01bd47f63e9475dd100a38b87` |
| `binary_analysis/container/metadata.05a4794133971ac9.plist` | 536 | `05a4794133971ac9efaf35ec8076a32923985cfb4a1f7c0af61cab498e644da5` |
| `binary_analysis/app_bundle/`（完整资源副本） | 315 files / 75,014,172 B | 逐文件 hash 见 `summary_tables.md` 与 `analysis_facts.json` |
| `binary_analysis/analysis_facts.json` | 296,684 | 全部解析结果（机器可读） |
| `binary_analysis/summary_tables.md` | 22,156 | 表格汇总（Mach-O/资源/host/容器/hash） |
| `binary_analysis/bundle_filelist.txt` / `container_filelist.txt` | 57,791 / 325,886 | 设备侧文件清单原文 |

## 10. 复现方式

```powershell
cd E:\PythonCodeObject1\ios_reverser_opus
# 1) 工件已落 projects/pdd/binary_analysis/（主二进制与 plist 带 sha256 前缀）
# 2) 重新解析（只读本地，不连设备）
.venv\Scripts\python.exe projects\pdd\scripts\pull_bundle_analyze.py
.venv\Scripts\python.exe projects\pdd\scripts\pull_bundle_summary.py
# 3) 需要重拉设备文件时按下述模板（只读）
.venv\Scripts\python.exe -c "print('see §1 commands')"
```

脚本会按 `pinduoduo.*.raw`、`Info*.plist`、`NetworkDetectionHostList*.plist`、`pinduoduo*.entitlements`、`PrivacyInfo*.xcprivacy`、`container/metadata*.plist` 等 glob 兼容“带 hash 文件名”，不会因改名失效。

## 11. 交接提示（给后续动态/协议 teammate）

- 优先动态取证点：TM SDK（`__TM_SECURITY_DEVICE__`/`encode_*`）、`rctk` token 请求（`/api/rctk/token/public`）、`/api/social/device/info/report`、app group 的 `install_token`/`risk_token` 生成与刷新。
- 网络锚点：先验证 `api.pinduoduo.com` / `api.yangkeduo.com` / `apiv2.hutaojie.com` / `meta.pinduoduo.com` 与实际 `/api/*` path 的对应；NDH 的 5 个 yangkeduo 域名是探测目标而非业务 API。
- 反检测面（静态候选）：Cydia/apt/MobileSubstrate/`FlyBirdRemoteControl.dylib`/TouchSprite 路径检查、`__TEXT`/`BinaryStatus` 自检、`Proxima/TACMContext` VM/CFI；动态注入设计需考虑这些检测分支（本报告不证明其触发条件）。
- 本任务未做的：Keychain 读取、frida 注入、抓包、登录/注册触发、重装、设备状态修改。
