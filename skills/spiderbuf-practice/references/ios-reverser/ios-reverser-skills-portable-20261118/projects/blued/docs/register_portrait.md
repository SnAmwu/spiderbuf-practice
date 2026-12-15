# 设备注册全链路：上报了哪些画像 + 动态参数谱系

日期：2026-08-19  
目标：`com.danlan.xiaolan` 7.48.8 / iPhone 7 Plus / iOS 15.8.8  
判官：画像字段无空洞；封装入口+信封+SK 角色说清；「已还原」= ≥3 组字节级对拍。  
**本页没有标「已还原」的项，都还不能离线造。**  
纯协议客户端：`scripts/register_offline.py`。设备链 **first→reuse→token** 已对上服务端；**不要再打这三个口、不要批量。**

## 一句话

冷启动真正交给 **Blued 业务** 的设备画像，几乎全在 `POST argo.blued.cn/passport/device` 的 `_` 里：  
`DLDeviceFingerprint 0.6.0` 采集一整棵 JSON → Bangcle 自研 AES 封成 `rH…`。  
数美/数盟**没有**打到自家云；它们只把 `smId` / `duId` 塞进这棵 JSON。  
另外还有几条**旁路**（UMeng AAID、IUNI 风险、个推、百度 sofire），不进 Blued 注册接口。

## 1. 业务注册画像（主通道）

接口：`POST https://argo.blued.cn/passport/device`（系统 boringssl / h2 / 200）  
HTTP 头**没有**自定义 sign、没有 `smid`/`devDna`。Body 只有 `_`。

明文样本：`artifacts/underscore_plain_full.json`（hook `bangcleAESEncryptStringWithBase64:ak:sk:`）。

### 1.1 顶层

| 字段 | 本机值 | ①②③ | 来源 |
|---|---|---|---|
| `user_agent` | 见下式。冷启动 121ms 是 `iOS/080847_…`，462ms 起变成 `iOS/180847_…`；进 `_` 的是后者 | ① | `+[BDUserAgent getCustomUaWithAppId:]`（`appId=7`） |
| `channel` | `a0001i` | ① | `p_requestParams` 问宿主 `getChannel`（`BDFingerprintManager` → `sharedBDLibsHook.channel`）。`+[BDChannelManager chinaChannel]` 写死 `a0001i`，`channel` 写死 `e0001i`。init 默认空串，被宿主覆盖 |
| `event_time` | 客户端毫秒时间 | ① | `NSDate timeIntervalSince1970` × 1000 |
| `server_domain` | `https://argo.blued.cn/` | ① | `+[BDHostConfig bd_httpHost]` → `urlForKey:httpHostKey`（本机 online / 中国区）。二进制备胎：`argo.irisgw.com` / `sgargo.irisgw.com` / 迪拜 `ogra.iecohhiughi.com` |
| `platform` | `ios` | ① | 写死 |
| `package_name` / `app_name` | `Blued` / `blued` | ① | `package_name`=`CFBundleName`；`app_name` 由 `setDomain:…` 传入 `"blued"` |
| `sdk_version` | `0.6.0` | ① | `DLFingerRequestConfig` 写死 |
| `device_id` | 嵌套 `rH…`（本机稳定 `rH3YUOAh8iVh…C82`） | ③ | 服务端下发后 keychain 缓存，见 §3 A3 |

**UA 公式**（`getCustomUaWithAppId:` `0x266c7c` + `common` `0x7548` + `getNormalVersionCode` `0x7720`；live 2/2，`scripts/verify_ua.py`）：

```
getNormalVersionCode(ver, release):
  各段 len==1 则补 "0"（7.48.8 → 07,48,08）
  join + release          → 0748080 / 0748081
  去掉开头的 0            → 748080  / 748081     // live 121ms / 173ms
  release = delegate bd_getReleaseCode，否则 "0"（本机冷启动先 0 后 1）

common = "iOS/" + reverse("{w}px_{h}px_{ver}_{packed}") + " ({tz})"
  1242_2208_7.48.8_748080 → iOS/080847_8.84.7_8022_2421 (US/Pacific)
  1242_2208_7.48.8_748081 → iOS/180847_8.84.7_8022_2421 (US/Pacific)

base = NSUserDefaults["MyStandardUserAgent"]
    或写死 "Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148"
在 "(iPhone;" 后插入 " iOS {UIDevice.systemVersion}; Scale/{UIScreen.scale};"
结果 = prefix到"AppleWebKit" + common + "AppleWebKit/…" + " ibb/1.0.0 app/{appId}"
```

`16_5` 是写死底稿。进 `_` 的是 `180847`（release 已翻成 1）。

### 1.2 `data.extra`（第三方 ID 灌进来）

| 字段 | 本机值 | ①②③ | 入口 |
|---|---|---|---|
| `userId` | `""`（未登录） | ① | 空 |
| `smId` | 数美 box，**每次 spawn 会变**（`Box/…==`，约 88B b64） | ②（云同步后才带 ③） | `BDSMeiIDManager` 缓存（`smOnSuccess:` 写入 ivar+0x28）。同步 getter 在缓存空时才回落到 `SmAntiFraud getDeviceId`，所以两处返回值可以不同。进 `_` 的是宿主 `getShumeiDeviceId` → 这家缓存 |
| `duId` | `D2ki6WVt87KXF6oi5Cpq1rBGmL0Kpeq04uZOmSL0/UTnI21a` | ② | `BDSMengIDManager getDuDeviceId`（`p_updateDuDeviceId` 冷启动会跑），跨次稳定 |
| `channel` | `AppStore` | ① | **不是**宿主 `getChannel`。`+[DLExtraInfo channel]`：先 `p_parseMobileProvisionApsEvironment`（读 `embedded.mobileprovision` plist）；空则看 `appStoreReceiptURL.lastPathComponent==sandboxReceipt` → `testFlight`，否则 **`AppStore`** |
| `action` | `0` | ① | 冷启动走 `configDeviceFingerprintCompletion:`（`NSNumber(0)`）。注册页才是 `2`，登录页才是 `1` |

数美本地另有 `Documents/.PID4SM.txt` = `5C822352C5F3425894B269FB37EF998B`（32 hex，稳定）。  
本轮 `fp-it.fengkongcloud.com` **只有 DNS**，box 没上传数美云。

### 1.3 `data.*` 采集维（全部 ②）

`p_deviceInfo`（`0x1a29cec`）对 `infoClsArray` 里每个类调 `+mapInfo`，`addEntriesFromDictionary`。  
默认 9 类写在 `-[DLDeviceFingerprint init]`（`arrayWithObjects:count:9`），顺序如下。`cpu` / `display` / `battery` / `kern` **没有**独立类，都在 `DLHardwareInfo.mapInfo` 里。

| 子树 | 采集类 / `mapInfo` | 字段入口（选择子 / API） | 本机上报 |
|---|---|---|---|
| `application` | `DLAppInfo` `0x1a2661c` | `appName` / `appVersion` / `appProjectName` / `appBundleVersion` / `appBundleID` / `fileCreateDate:`→`appInstallDate`/`appUpdateDate` / `idfv` / `idfv2` / `buildUUID` / `appSymolUUID` / `openUdid` / `cfUuid` / `appBundlePath` / `appStoreReceiptPath` | bundle `com.danlan.xiaolan` 7.48.8；IDFV；OpenUDID；`cfUuid`；Mach-O UUID；安装路径 / 容器 |
| `hardware` | `DLHardwareInfo` `0x1a2c9ec` | `deviceBrand`/`Manufacturer`/`SettingName`/`Model`/`Code`/`Name`/`LocalizedModel` / `systemBootTime`→`deviceTurnOnTime` / `devBootTimes:`→`deviceBootTimes` / `deviceSIMCount` | `iPhone9,4` / iPhone 7 Plus (A1784)；开机 `1786450381` |
| `cpu` | 同上 | `cpuArch` / `cpuCount` | `ARM64` / 2 核 |
| `display` | 同上 | `screenWidth`/`Height`/`Density`/`Brigtness` | 1080×1920 @3x |
| `battery` | 同上 | `batteryQuantity` / `batteryState` | `Full` / 1.0 |
| `kern` | 同上 | `getKernelInfo:` → `osversion`/`ostype`/`hostname`/`osrelease`/`version` | `19H422` / Darwin 21.6.0 / `T8010` |
| `sim` | `DLSIMCardInfo` `0x1a3461c` | `allowsVOIP` / `carrierName` / `isoCountryCode` / `mobileCountryCode` / `mobileNetworkCode`（空则省略） | 只有 `allowsVOIP=true` |
| `system` | `DLSystemInfo` `0x1a35020` | `systemName`/`Version` / `timeZone` / `languageCode` / `systemFileXXXCreateDate` / `sandBoxDirCreateDate` / `systermKernelUUid` / `sysUpdateTime` / `sandBoxDirDeviceId` / `deviceInitTimeNsec` / `systemSandBoxDirInfo`（`stat` 一批系统路径） / `getSystemBaseFileProp` / `systemFileXXXName` / `isICloudAvailable`；**`s0`/`s1` 见下** | iOS 15.8.8；内核 UUID；OTA 根；`s0=s1=1` |
| `memory` | `DLMemoryInfo` `0x1a30604` | `deviceTotalMemory`→`memorySpace` / `appTakeUpMemory`→`appMemorySpace` / `deviceTotalDisk`/`Free`/`Used` | 2999 MB；磁盘总量/已用/剩余 |
| `network` | `DLNetworkInfo` `0x1a30bf8` | `deviceIsUseProxy` / `networkType` / `getIPAddresses` / `localIPAddress:addresses:` / `isWifiOpen` / `isVpnOpen` / `RSSI`→`signalStrength` | IPv4 `192.168.1.6`；Wi-Fi；proxy/VPN false |
| `risk` | `DLRiskInfo` `0x1a33488` | `systemIsJailbreak` / `systemIsSimulator` / `isAppEncrypted` / `AmIbeingDebugged` / `isHooked` / `isStartUsedSecureKernel` / `isFalsifyMachO` / `isAppStoreInstalled`（取反成 `isNonAppStoreInstalled`） / `hasRiskApp` | **`isJailbreak=true`**、**`isNonAppStoreInstalled=true`** |
| `extra` | `DLExtraInfo` `0x1a2a208` | 宿主 `getShumeiDeviceId`/`getDuDeviceId`/`getUserId`；`channel` 走自己的 receipt/provision，**不问** `getChannel` | `smId` / `duId` / `userId=""` / `channel=AppStore` / `action`（extra 合并） |
| `sensor` | `DLSensorInfo` `0x1a33f4c` | `CMMotionManager` 加速计 + attitude，各 2 帧 | 重力 + attitude |

**`s0` / `s1`**（`mapInfo` 尾 `0x1a353c0`，已静态闭合）：

```
keychain acct=svce=com.fingerprint.systeminfo
  JSON { systemFileName: MD5(当前OTA根名), sandboxDirCreateDate: MD5(当前沙盒创建日) }
s0 = (MD5(当前 sandboxDirCreateDate) == 缓存.sandboxDirCreateDate)
s1 = (MD5(当前 systemFileName)      == 缓存.systemFileName)
随后 p_saveSysFileName:sandboxCreateDate: 把这对 MD5 写回 keychain
```

`s0|s1==1` 才允许带顶层 `device_id`。本机都是 1 = 和上次采集的系统根/沙盒生日一致（不是越狱位）。  
`com.fingerprint.systeminfo` 里存的是 **MD5 hex**，不是明文日期。

类在、默认数组**没有**的：`DLLocationInfo` / `DLConnectInfo`（本轮 JSON 也没有定位/连接子树）。

这就是 Blued 服务端做设备档案的主体。不是数盟，也不是 AAID。

### 1.4 响应

`data[0]._` 同样是 Bangcle 信封。客户端用**解密 SK** 解开：

```json
{"check":1,"device_id":"rH…"}
```

外层已可离线解开（`scripts/bangcle_block.py` `decrypt_b64` + SK_DEC，live 3/3 + 旧抓包 1 条，见 `artifacts/a2_plain.json`）。  
内层 `rH` **每次请求都换** → ③ 服务端校验包，不是稳定硬件 ID。4 条 SK + 解密表再剥 **miss**（和请求里那条稳定 `rH3YUOAh…` 一样）。

`requestCompleteFilter`（`0x1a28634`）收尾已静态闭合：

```
bangcleAESDecryptObj:ak:sk: → JSON
check.integerValue == 1  → 直接 return（不写 keychain）
否则取 device_id，length>0 才 saveFigerprint:
```

`check==1` 时 completion 只做 config 栈上的 `setFingerprint:` / `p_configCrashSdk:` / `updateBDDeviceId:` / `setCookies`，**不再改** `com.danlan.fingerprint`。

### 1.5 伴随接口

`POST /blued/device_token`：`_` = `encryptToken("apple:<apns>")`，旁边明文 `device_token`。本机 APNs = `8f946d407a0bc1679d7111cca5064bea533e5ca096d4a06b16b0d8eb7ad20b77`。401（`Authorization: Basic Og==`）。

### 1.6 宿主编排（冷启动谁把 `_` 发出去）

证据：`scripts/scan_reg_remain.py` / `scan_reg_fields.py` + spawn `hooks/bangcle_reg3.js`（`artifacts/bangcle_20260819_195407.json`）。  
**不要**再钩 getter / 对 completion block 做 `nsdesc`。

冷启动 **不走** `uploadDeviceInfoByRegister`（那是注册页，`extra.action=2`）。日常 A1：

```
启动函数 fileoff 0x6648（清 badge → 拉 ID）
  [BDSMeiIDManager getShumeiDeviceId:]          ~241ms   完成 block = 0x67d5c
  [BDSMengIDManager p_updateDuDeviceId]         ~173ms   先开始更数盟
  smOnSuccess:                                  ~794ms
  block 0x67d5c                                 ~806ms
    → [BDSMengIDManager getDuDeviceId:]         ~807ms   完成 block = 0x4239c
  block 0x4239c                                 ~2427ms  等 duId 回调（~1.6s）
    → [BDStatistics updateSmid:devDna:]
    → dealWithDataAfterSmid
    → +[BDFingerprintManager configDeviceFingerprintCompletion:]   ~2475ms
       domain = [BDHostConfig bd_httpHost]     // live https://argo.blued.cn/
       ua     = [BDUserAgent getCustomUaWithAppId:7]
       url    = "/passport/device"
       app    = "blued"
       extra  = {action:0, userId}
       setupDeviceFingerExtra: → p_requestParams → p_uploadRequest:
              Bangcle 封 10.6KB JSON
              DLFingerRequestManager addRequest:                 ~4174ms
                buildUrlRequest:error:
                  URL = baseUrl + requestUrl
                  NSMutableURLRequest + setHTTPMethod:POST
                  requestHeaders ivar（本请求空，无 sign / Authorization）
                NSURLSession dataTaskWithRequest:completionHandler:
                resume
handleResponse:task:data:error: → JSON → requestCompleteFilter
config 的 completion block（0x42420）：
  fingerprint → setFingerprint: / p_configCrashSdk: / updateBDDeviceId: / setCookies
BDBaseEncrypt AESBase64Encrypt("apple:<apns>")  → POST /blued/device_token
```

`extra.action` 三档：

| 入口 | action | 谁调用 |
|---|---|---|
| `configDeviceFingerprintCompletion:` | **0** | 冷启动；BL 在 `0x4240c`（block `0x4239c` 内） |
| `uploadDeviceInfoByLogin` | **1** | 登录页 `0x8d4458` / `0x8d541c` |
| `uploadDeviceInfoByRegister` | **2** | 注册页 `0x8d4450` / `0x8d5410`（`w22!=0`） |

`p_checkParams`（`0x1a29e68`）只拦 `appName` / `baseUrl` / `requestUrl` 非空，不碰密钥。

`p_retryUploadDeviceInfoCompletion:`（`0x1a296b4`）：`retryCount<=4` 时 `dispatch_after` **3s** 再 `p_uploadRequest:lastOutSideExtra`。本轮冷启动 **没走**（一次成功）。

顶层 `device_id` 门闩：

```
data.system.s0==1 或 s1==1
  → [delegate getDeviceFingerprint] → keychain com.danlan.fingerprint
  → length>0 才写入；空则整键省略，不本地造
```

首登空 keychain → 请求无此键 → 响应 `check≠1` 才 `saveFigerprint:`。之后 `check==1` 只读不覆盖。

HTTP 面：系统 `NSURLSession` / boringssl h2；头只有 `accept` / `content-type: application/json` / `user-agent` / `accept-language`；**无** sign、`smid`、`devDna`、`Authorization`。Body 只有 `_`。

数美组织号：`qRLrIEyYwqE1vOhOACQy`。box 算法仍是数美私有（②），不对拍。

---

## 2. 旁路通道（会上报设备维，但不进 `/passport/device`）

| 通道 | 送到谁 | 本轮 | 画像要点 |
|---|---|---|---|
| **UMeng AAID** `aaid.uyunad.com/v1/getaaid` | 友盟 | TLS 200 | 见 §2.1，**明文** |
| **IUNI** `global-iuni.checktrustworthiness.com` `/i/idcc\|idaa/report` | CamCheck 4.0.6 | TLS `err=0` | 风险特征；**body 已还原** 见 §2.3 |
| 数美 `fp-it.fengkongcloud.com` | 数美云 | **仅 DNS** | `smId` 只进 `_` |
| 数盟 `idfa2.shuzilm.cn` | 数盟云 | **仅 DNS** | `duId` 只进 `_`；prefs `bd_idfa_stored`=`FB63A67B-1CC9-4E32-A42D-143A704332F2` |
| 个推 `ido.gepush.com` | 推送 | 密文 | prefs 里已有 bind 画像（§2.2）；HTTP body 不是注册主路径 |
| 个验 `sdk-open-phone.getui.com` | 一键登录 | 有 | 非注册 |
| 百度 sofire `/ios/6/{m,s,r,ck,cl}` | 百度指纹 | 密文 | 缓存目录 `Documents/ehcacerifos`（sofire 倒写）；**非 Blued 注册** |
| 腾讯 Turing | 优图设备指纹 | 类在、本轮无独立域名 | 开关 `useTuringSDK_iOS` |
| 神策 | 行为上报 | SHA256 带 `$user_type` | 冷启动后期，不是 passport |
| Bugly / QQ / 有赞 / 百度地图 / `social.irisgw.cn/users/tags` | — | — | **不当中画像**（tags 是社交选项词表） |

### 2.1 AAID（明文画像，已见）

`POST /v1/getaaid?sign=…`  body 617B JSON：

| 字段 | 值 | 类 |
|---|---|---|
| `aaid` | `BFDC3F68-C325-AA87-FCA8-86B6D6342022` | ② 友盟匿名设备 ID（prefs `UMAAID`） |
| `kid` | `DA101D38-FB8A-4BBE-BDBE-66E8375CE16D` | ② |
| `media_id` | `RX9i3OwD2IrvSCxy` | ① 写死（二进制邻接 `%@?sign=%@`） |
| `bundle_id` / `model` / `os_version` | `com.danlan.xiaolan` / `iPhone9,4` / `15.8.8` | ② |
| `boot_time` / `update_time` / `t2` `t3` `t8` | 开机/系统更新/沙盒时间戳 | ② |
| `storage` | `114873147392` | ② |
| `timezone` | `-7` | ② |
| `method` | `remap` | ① |
| `uabc` | `{"kid","model","zts"}` | ② 本地缓存（prefs `UMUABC`） |

`sign` **① 已还原**（3/3）：`MD5(media_id || compact_json || secret)`，
`media_id=RX9i3OwD2IrvSCxy`，
`secret=7mBWp-rW4G6wk04Xrb4Z5CRFWXMX4RPl9-ixHRaSFDjCa9ld`。
首包 URL `93958a93…` = `media||617B wire||secret`；另两组 live `CC_MD5` 全文自洽。脚本 `scripts/verify_aaid_sign.py`。漏掉 secret 会得到假阳性 `e97b31ea…`。

### 2.2 个推（prefs 里的 bind 画像，不是 `_`）

`kGCNSUserdefaultsKey16`：

`pkg=com.danlan.xiaolan` `os=ios` `phoneModel=iPhone9,4` `appid=ssGZ8TbBEQ6RmTUkyXpbA`  
`gtcid=gtc_7a30e03fcc21cd6db7bfd28baf78948838` `idfa=0000…` `sdkVersion=IOS-GSIDO-2.0.9.0,IOS-3.0.7.0`

CCCrypt DES key `wyND6x>T` 解开的是 **SDK 配置/域名**，不是这张表。HTTP `/sdk/v2/*` body 仍是另一套信封。

### 2.3 IUNI（body 已还原，5/5）

二进制邻接的 b64「key」其实是 `AES-ECB("keyxx\\0…")` 包着的**配置串**，不是会话 AES key：

| 解开 | 含义 |
|---|---|
| `dafqw4k1` | IUNI appid |
| `619242F5` | **body AES-ECB key**（ASCII 8B + 8 个 0） |
| `A7FCEB8D` / `psgS79lU` / `pO2jR08Z` / `3IwU6iuk` | 其它通道/host 密钥 |
| `iuni.telecome.cn` / `iuni.unioncom.cc` | 备用 host |
| `yang123` | 数盟本地文件 `PdnuLKiM` / `come2` 的 AES key（解开就是 `duId`） |

**body ① 已还原（5/5）**：`AES-ECB(key=619242F5\\0×8) → zlib → JSON`。脚本 `scripts/verify_iuni.py`。样本：`artifacts/iuni_plain.json`。

**`p` ①**：`MD5("com.danlan.xiaolan" + "." + "dafqw4k1" + "." + "4.0.6")` = `d6df9aeba39aad4c29053f93962245b6`。hook `CC_MD5` 预像与 URL 一致（live 只有这一组 bundle/appid/ver）。

**`r` ①**：客户端先生成 32 hex，写入 URL **和** idaa JSON 的 `Pq2.hm1`（本机 `329f34e93a4f31db5a755c79efcbd966`）。不是 `CC_MD5`；按请求变，当 session nonce。

idcc / idaa **明文画像**（混淆短字段未做词典，能读的如下）：

| 字段 | 值 | 含义 |
|---|---|---|
| `Pm4` / `tf8.se1` | `D2ki6WVt87KXF6oi5Cpq1rBGmL0Kpeq04uZOmSL0/UTnI21a` | 数盟 `duId` |
| `Ke6` | `com.danlan.xiaolan` | bundle |
| `OW5` / `bj9` / `Ls7` | `7.48.8` / `6` / `Blued极速版` | 版本/展示名 |
| `Ih2` | `4.0.6` | IUNI sdkver |
| `tP9` / `Gl1` / `ny4` | `15.8.8` / `iOS` / `D111AP` | 系统 / 机型板号 |
| `Zy4` | `34206121-158A-46B0-9157-5A386406BC2B` | IUNI 自己的 UUID（不是 Blued `device_id`） |
| `kU4` | `blued_shuzilm_cn` | 数盟 key 名 |
| `ZY9` | `WIFI` | 网络 |
| `Gd9` | `true` | 越狱（与 `_`.risk 一致） |
| `KK6` / `zv7` / `Ef1` | `false` | 其它风险开关 |
| `TV5` / `tJ3` / `th1` | 开机 / 微秒开机 / 当前 unix | 时间 |
| `bk6.qA4` | `114873159680` | 磁盘（与 AAID `storage` 同量级） |
| `gq9` | Darwin `21.6.0` `T8010` | 内核串 |
| `Pq2.hm1` | = URL `r` | session |
| `js2` / `gy8` 等 | 每包字符 +1 的混淆串 | 未做词典 |

---

## 3. 动态 / 加密参数谱系

| # | 参数 | ①②③ | 封装 | 状态 |
|---|---|---|---|---|
| A1 | `/passport/device` 请求 `_` | ① 封 + ② 明文 | 信封 + unwrap(`sk[4+i]^sk[(4+i)%3]`) + PKCS7 + CBC + 本包 T 表 | **加密已还原** 块 3/3、整包 CBC 3/3。解密表不是加密表的逆，请求密文不能用客户端解密路径解开 |
| A2 | 响应 `data[0]._` | ① 封 + ③ 语义 | 同信封；SK_DEC + 解密表 `din_span.bin` | **外层已还原** 3/3；`decrypt_b64` → `{check,device_id:rH}`。内层每次换 = ③ |
| A3 | 请求 JSON 里的 `device_id` | ③ 服务端令牌 | 读：`fingerprint` → `DLKeychainWrapper` / `com.danlan.fingerprint`。写：全包唯一 `saveFigerprint:` ← `requestCompleteFilter` 解 `data[0]._` 取 `device_id`（`check==1` 不覆盖） | 不是本地 ID。已知硬件/广告 ID × Bangcle 4 SK 加密 **0/148**；token AES-128 解不开。不要再当 ① |
| A4 | `smId` | ② | `BDSMeiIDManager`：`setup` → `getShumeiDeviceId:` → `smOnSuccess:` 写缓存；空缓存才 `SmAntiFraud getDeviceId`。组织号 `qRLrIEyYwqE1vOhOACQy` | 入口已闭合；box 算法未对拍；本轮无数字美 TLS |
| A5 | `duId` | ② | 数盟 | 稳定，入口已钩 |
| A6 | `encryptToken("0")` / `apple:…` | ① | AES-128-CBC + ac7d 信封 | **已还原** 5/5。`BDBaseEncrypt.sk` = `hTFBGbJ1w2kD9W3S9a6QAA==`（16B）。**不是** A1 白盒表 |
| A7 | `encryptID("")` | — | 空串 → null | 本轮不参与 |
| B1 | IUNI `p`/`r` + body | ① 封 + ② 明文 | body：`AES-ECB("619242F5"\|\|0×8) → zlib → JSON`（5/5）；`p=MD5(bundle.dafqw4k1.4.0.6)`；`r`=idaa.`Pq2.hm1` | **body 已还原** ≥5；`p` 公式已对拍（1 组 live）；`r` 是 nonce |
| B2 | AAID `sign` | ① | `MD5(media_id\|\|json\|\|secret)` | **已还原** ≥3 |
| B3 | sofire `skey`+body | ② 百度 | 独立通道 | 非注册，不啃 |
| B4 | 个推 HTTP body | ① SDK | 与 DES `wyND6x>T` 配置通道不是同一把 | 非注册主路径 |
| C | 神策 SHA256 / 有赞 HMAC-MD5 | ① | 冷启动后期行为/支付 SDK | 不当设备注册 |

请求 SK / 解密 SK 全文见 `scripts/decrypt_underscore.py`。

---

## 4. 本机稳定 ID 对照（沙盒 + hook）

| ID | 值 | 谁用 |
|---|---|---|
| OpenUDID | `6955bd61444df995e772f9a7fbeb7ed559442c81` | `_`.application + prefs |
| IDFV | `E3EBAEEB-4E28-470F-90EC-7DC3994B7069` | `_`.application |
| UMeng AAID | `BFDC3F68-C325-AA87-FCA8-86B6D6342022` | AAID 通道 + prefs `UMAAID` |
| 数盟/广告 IDFA | `FB63A67B-1CC9-4E32-A42D-143A704332F2` | prefs `idfa` / `bd_idfa_stored`（系统 IDFA 为 0000 时的还原值） |
| 数盟 `duId` | `D2ki6WVt87KXF6oi5Cpq1rBGmL0Kpeq04uZOmSL0/UTnI21a` | `_`.extra |
| 数美 PID | `5C822352C5F3425894B269FB37EF998B` | `.PID4SM.txt` |
| APNs | `8f946d40…d20b77` | device_token |
| 内核 UUID | `0A195474-8AEA-494D-9110-E3786D64C6DA` | `_`.system |
| Mach-O UUID | `83A65D64-CA3C-3565-818F-943378609CF1` | `_`.application |
| 请求 `device_id` 信封 | `rH3YUOAh8iVh…C82` | `_` 顶层 = keychain 缓存的服务端 `device_id`（③）；不是本机 UUID |
| keychain OpenUDID | `6955bd61…59442c81` | `com.danlan.openudid`（与 `_` 一致） |
| keychain IDFV | `E3EBAEEB-4E28-470F-90EC-7DC3994B7069` | `com.danlan.idfvdata` |
| keychain CFUUID | `1C2D1443-E373-45D0-9FB1-F265BFB4AE55` | `com.danlan.cfuuid`（未进 `_` 顶层） |
| IUNI UUID `Zy4` | `34206121-158A-46B0-9157-5A386406BC2B` | 只在 IUNI JSON |

---

## 5. 还没闭合（禁止写成已还原）

1. ~~请求 `_` 加密 / 响应 `_` 外层解密~~ — 已还原。  
2. ~~嵌套 `device_id` 当 ①~~ — **③**。  
3. **响应内层 `rH`** — 同一套 ③，每次换；`check==1` 不写 keychain，`check==0` 才 `saveFigerprint:`。  
4. ~~IUNI / AAID / encryptToken / 宿主调用图 / 空 device_id / 9 类采集~~ — 已闭合。  
5. ~~UA / 两个 channel / `bd_httpHost` / NSURLSession 出网 / retry / `s0``s1`~~ — 已闭合，见 §1.1–1.6。  
6. `smId` box 算法仍不对拍（数美 ②）。**首登可省略**，服务端仍 200。  
7. ~~`0x67d5c` 身份~~ — 不是方法，是 `getShumeiDeviceId:` 的完成 block；再挂 `getDuDeviceId:`，其完成 block 才是 `0x4239c`。启动点 fileoff `0x6648`（AppDelegate 方法表本机解析为空，选择子未标）。  
8. ~~纯协议设备链~~ — first `check=0` → reuse `check=1` → token 401。见 §6。  
9. **账号登录** — uid/token 未拿；`/passport/sms` 等未打（不开号）。

复现（离线对拍，不联网）：

```text
.venv\Scripts\python.exe projects\blued\scripts\bangcle_block.py
.venv\Scripts\python.exe projects\blued\scripts\verify_encrypt_token.py
.venv\Scripts\python.exe projects\blued\scripts\verify_iuni.py
.venv\Scripts\python.exe projects\blued\scripts\verify_aaid_sign.py
.venv\Scripts\python.exe projects\blued\scripts\register_offline.py
```

## 6. 纯协议设备注册（不依赖真机 / 浏览器）

脚本：`scripts/register_offline.py`。  
「纯协议」= 运行时不 hook、不 spawn、不浏览器：① 本地算 `_`，② 合成指纹，③ 打本接口拿 `device_id` 再回传。

```
first: 合成首登（无 device_id，s0=s1=0）
  → Bangcle `_` → POST /passport/device → check=0 + 稳定 device_id

reuse: 同一份 profile + 顶层 device_id + s0=s1=1
  → 再 POST /passport/device → check=1（内层 rH 换新，不写 session）

token: AES-128-CBC encryptToken("apple:<apns>") + ac7d
  → POST /blued/device_token + Authorization: Basic Og==
  → 未登录 nginx 401（与真机冷启动相同）
```

| 步 | 证据 |
|---|---|
| A1 自测 | 3 组 capture `pthex+iv` 复加密 == `cthex` |
| UA | `build_ua()` == live `180847` 串 |
| 首登 20:21 | `HTTP/2 200` **`check=0`** + 新 `rH`（会 `saveFigerprint:`） |
| 回传 20:26 | **同一** OpenUDID/IDFV + session `device_id` + `s0=s1=1` → **`check=1`** |
| token 20:26 | 纯协议 `401 Authorization Required`，与 `register_apis.json` 真机 HTML 一致 |
| probe | `GET /blued/city_code` 也是 401。业务口要 `Basic uid:token` |
| 身份文件 | `artifacts/register_offline_profile.json` + `register_offline_session.json` |
| ② 纪律 | 生成器已改成独立伪造（`iPhone10,2` + 随机 inode/OTA/时区），不再抄真机 7 Plus。已发出的 session 不动、不再打网 |

`--step first|reuse|token|probe`；`--send` 每次只打 1 个 HTTP。已有 session 时拒绝再 first。  
**不要再打** `/passport/device` / `device_token` / `city_code`。禁止循环、禁止农场。

### 6.1 设备链之后（账号，未打）

nginx 把 `/passport/device` 当唯一免登录设备口。后面要 `Authorization: Basic base64(uid:token)`。  
uid/token 来自登录/注册，静态入口：

| 接口 | 用途 |
|---|---|
| `/passport/sms` | 短信 |
| `/passport/noauth/login-multi-by-mobile` | 手机号登录（`BDCLBindPhoneViewController`） |
| `/passport/auth` | 账密 / token（邻接 `login_token`） |
| `/passport/activelogin/create` + `/verify` | 活跃登录（邻接 `active_login_token`） |
| `/passport/3rd/oneclick/auth_tencent` | 一键登录 |

**不打短信、不开号。** 字段加密多半走已还原的 `encryptToken` / `encryptID`（同一把 AES），还没对拍登录包。
