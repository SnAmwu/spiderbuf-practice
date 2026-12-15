# 快手 iOS 14.8.10 · 设备画像/指纹字段全量清单（动态取证版）

> 2026-09-06 · 采集会话 #7/#9/#10（spawn 注入 fp 探针 + 静态制导定向钩）
> 证据源：`capture/kwai_20260906_231619.jsonl`(#7)、`kwai_20260906_232912.jsonl`(#9)、`kwai_20260906_233536.jsonl`(#10)、`STATIC_MAP.md`（类/方法表）
> 方法：C 层 API 探针（sysctlbyname/sysctl-mib/uname/statfs/getifaddrs/SecItemCopyMatching）+ ObjC 已知类 selector IMP attach + NSJSONSerialization 明文层 + 静态方法表（49,790 方法）交叉。

---

## 1. 硬件层（sysctl / uname / Mach 内核信息）

| 字段 | 本机实证值 | 证据 |
|---|---|---|
| 设备型号 (hw.machine / hw.product) | `iPhone9,4` | sysctlbyname 返回值 |
| 设备模型 (hw.model) | 已查询（值未回读） | sysctlbyname 调用 |
| 物理内存 (hw.memsize) | `0xBB720000` = 3,147,096,064 (3GB) | sysctlbyname + NSProcessInfo.physicalMemory 双源 |
| 页大小 (hw.pagesize) | `16384` (16KB) | sysctlbyname |
| CPU family | `0x67CEEE93` (A10 Fusion) | sysctlbyname |
| CPU type/subtype | 12 / 1 (ARM64) | sysctlbyname |
| CPU 核数 | hw.ncpu / hw.activecpu / hw.logicalcpu_max / hw.physicalcpu_max | sysctlbyname（进程视图内=2） |
| 内核版本 | uname: Darwin 21.6.0 + 完整 version 串；kern.version | uname 结构体五元组全读 |
| OS 版本 | kern.osproductversion=`15.8.8`; kern.osversion | sysctlbyname |
| **启动时间** (kern.boottime) | 已查询（时间戳被采） | sysctlbyname |
| secure_kernel 状态 | 已查询 | sysctlbyname |
| **沙箱哨兵** (security.mac.sandbox.sentinel) | 已查询 | sysctlbyname —— 兼具反调试用途 |
| KERN_PROC 自查询 (mib 1,14,1) | 启动早期多次 | sysctl(mib) —— 自进程信息/P_TRACED 反调试自检 |
| KERN_BOOTTIME (mib 1,21) | 已查询 | sysctl(mib) |

## 2. 系统框架层（ObjC，运行期实锤调用）

| API | 用途 | 实证 |
|---|---|---|
| `-[UIDevice model/systemName/systemVersion/name]` | 型号/系统名/版本/设备名 | 全部命中 |
| `-[UIDevice identifierForVendor]` | **IDFV** | 命中 |
| `-[UIDevice userInterfaceIdiom]` | 设备形态 | 命中 |
| `-[UIDevice batteryLevel/batteryState/isBatteryMonitoringEnabled]` | **电量**（level/state/监控开关） | 命中，state=2 |
| `+[NSProcessInfo physicalMemory/processorCount/activeProcessorCount]` | 内存/核数 | 命中（0xBB720000 / 2 / 2） |
| `-[NSProcessInfo thermalState]` | **温控状态** | 命中（=2） |
| `-[NSProcessInfo isLowPowerModeEnabled/isiOSAppOnMac]` | 低电量模式/环境 | 命中 |
| `+[ATTrackingManager trackingAuthorizationStatus]` | **ATT 追踪授权态**（IDFA 前置） | 命中（=2 denied） |
| `-[CTTelephonyNetworkInfo subscriberCellularProvider]` | 运营商入口 | 命中 |
| `-[CTCarrier carrierName/mobileCountryCode/mobileNetworkCode/isoCountryCode]` | **运营商画像**（无 SIM 时 null 也是值） | 全命中 |
| `+[NSLocale currentLocale]` / `+[NSTimeZone localTimeZone/systemTimeZone]` | **地区/时区** | 命中 |
| `+[UIScreen mainScreen]` | 屏幕（配合上报字段 sw/sh） | 命中 |
| `-[NSFileManager attributesOfFileSystemForPath:]` | **磁盘容量** | 命中（容器根/Documents 等多路径） |
| `statfs/statfs64/statvfs`（容器根、Documents、KSMetrics、vadar、Caches、HTTPStorages…） | 各卷容量/剩余空间 | 全命中（12+ 路径） |
| `getifaddrs` | **网卡列表**：lo0, pdp_ip0-4(SIM 数据口), en0-2, ap1, awdl0, llw0, anpi0 | 全命中 |
| `SecItemCopyMatching` | Keychain 读取（凭据/did 位置） | 命中 |
| `[UIPasteboard generalPasteboard]` | **剪贴板访问** | 命中（1 次） |
| 注：IDFA (`ASIdentifierManager`) 本会话未命中调用（ATT=denied 下可能被跳过），但 `KSRCTDeviceInfo.deviceIdfa` 字段存在（静态） | | |

## 3. 上报载荷里的画像字段（明文实锤）

### 3.1 公共参数（33 字段，#7 #51 事件 1893B 完整解出）
```
did=262217FD-F5F1-…      oDid=F05DF5F0-…        rdid=F05DF5F0-…     ← 双did体系
did_tag=0  cdid_tag=2    did_gt=1788704483714(生成时间)              ← did 画像标记
mod=iPhone9,4            sys=ios15.8.8          ver=14.8  appver=14.8.10.9976
sw=1242  sh=2208         ← 屏幕物理分辨率(1242×2208)
net=_5                   isp=                   ← 网络类型/运营商
earphoneMode=1           ← 耳机插入状态(#7 里 0→1 动态变化,实时采集实证)
darkMode=false           deviceBit=0            kcv=1631  icaver=1
c=a(渠道)  kpf=IPHONE  kpn=KUAISHOU
cold=true  is_first_cold_start=false  cold_launch_time_ms  lastQuitPageTab  browseType
grant_browse_type=INITIALIZATION  vague=1  apiInvokeTiming=COLD_START  is_background
```

### 3.2 设备信息上报（APM/KSTE 域，#1/#72 事件 244B）
```
appver=14.8.10.9976  uid=(null)  did=262217FD-…  appkey=d7b7d042-…
platform=iOS  kpn=KUAISHOU  abi=arm64-v8a
interpreter_ver=1.7.3  shell_ver=1.3.2.153.3e775f51   ← KSTE 自研VM 解释器/壳版本
```

### 3.3 状态/环境画像（明文事件）
```
deviceStatBattery=99                     ← 电量百分比
ua=Mozilla/5.0 (iPhone; CPU iPhone OS 15_8_8 like Mac OS X) AppleW…   ← 完整 UA
privacyDisagreed=false  privacy=true     privacy:"0/1"(阶段)  has_auth  agreeTime(高德SDK授权时间戳)
guestId=auto***0630  puid=""  uid=0      ← 游客身份
authorized=false  switch=true  gps=FALSE  systemAuthStatus=2  system=FALSE  ← 定位权限画像
rebootType=9  userSceneOfLastRun  lastBootTopVCName=KSAlertController   ← 上次退出态
residentSize=707MB  KNPagesInfo(pages_dirtied/resident/swapped)  vm_size  totalWakeups  ← 进程资源画像
launchDay/totalColdLaunch/totalHotLaunch/startCount  hotStartTimes  ← 使用频度画像
isGpsAuthorized  isFeedLocationAuthorized  net=WIFI  lat/lon=0
sceneStack(页面栈时间轴)  app_session_id  server_time(对时)
bc_md5/bc_ver/isLoadVM(KXGSZTCore 安全VM字节码状态)  ← 安全组件自身画像
s_xfalcon / carryInfo(4040B, 头16hex=sign前缀绑定)      ← 加密指纹包(明文待解)
```

### 3.4 网络环境画像
```
getifaddrs 全接口列表(SIM口 pdp_ip0-4 在列)   net-detect.v4v6.kwd.inkuai.com 探测
HTTPDNS 多 provider 解析记录    IPv4/IPv6 双栈实测(/rest/n/system/speed 六路测速+服务器回显IP)
net=_5/WIFI   isp
```

## 4. 采集管线（静态类证据 × 动态调用对齐）

| 管线 | 类（静态） | 字段域（静态方法=字段清单） | 动态状态 |
|---|---|---|---|
| **KSDeviceInfoCollection** | `KSDeviceInfoCollection`(42 方法) | 音量(getCurrentVolume)/电量/可用内存/总内存/可用磁盘/总磁盘 + `shouldCollectField:inConfig:` 逐字段服务端配置门控 + `encryptDeviceInfo:`→`submitDeviceInfo:scene:` | 窗口内未触发（**120s 周期+开关门控** `isKsDeviceInfoGatherSwitchEnabled`） |
| **KWDeviceFingerPrint (gdfp)** | 85 方法 | `reportInfo`/`allFPCipherText`(→environment carryInfo)/`getLocalDfp`/`miniFingerPrint`/`majorFingerHash`/`globalId`(390 次查询,未下发)/egid/**相册权限状态**(disallowPhotoPermissions) | globalId 命中；report 路径按需触发 |
| **CSD 云 did** | `CSDSecurityMgr` + `/rest/infra/unifiedId/{fetch,repair,checkRepair}/ios` | CSDModel(`model_Info`=`iPhone9,4` 载荷类)/atlas 加解密/uEncryptWithDic(明文画像字典入口) | 注册闸门=`privacyStatus`(静态)；#7 实证 cloud_did 正常 |
| **KSTE** | 自研 bitcode 解释器壳 | interpreter_ver/shell_ver + encData 周期 report(2616B) | 每 launch 命中 |
| **EVE 设备状态** | `EvePeriodicDeviceStateTracker` | 周期 features 采集（服务端配置驱动） | 配置已下发(collectionPoints 1,2,4, interval 120s) |
| **APM** | `KSPMUploadAPMDeviceInfo/DeviceStatus` | footprint/virtual/resident/fps/netSpeed/networkStatus/score/battery/charging/thermalState | residentSize 等已明文命中 |

## 5. 敏感/隐私项专项

- **剪贴板**：`UIPasteboard generalPasteboard` 启动期访问 1 次（内容未读取到具体值）
- **ATT/IDFA**：ATT 授权态被读（=2 denied）；IDFA 字段位存在（KSRCTDeviceInfo.deviceIdfa），本态未发起读取
- **定位**：权限画像三元组（authorized/switch/systemAuthStatus）+ gps 授权 + 缓存位置文件检查（KSLocationCenter/cachePlacemark）
- **相册权限**：KWDeviceFingerPrint.disallowPhotoPermissionsState 为指纹字段之一
- **运营商/SIM**：CTCarrier 全量读取（无 SIM=null 入库）
- **越狱痕迹**：CMCC SDK 向 log2.cmpassport.com 上报 `is_jail:"2"`；App 自身 27042 端口反Frida 探测 ×8

## 6. 遗留（明说）

1. `carryInfo`(4040B) / kste `encData`(2616B) 加密包的**字段级明文**未解——采集管线（KSDeviceInfoCollection 周期任务 / KWDeviceFingerPrint.reportInfo）在观测窗口未被触发；下次抓取需等 120s+ 周期或用静态入口（`uEncryptWithDic:` IMP 0xD2958D4）主动构造调用。字段域已由静态方法表闭环（§4）。
2. IDFA 实际读取行为受 ATT 态影响，授权态设备上行为可能不同。
3. **方法论限制**：50+ 探针并发时 frida 脚本在 t+19~30s 后停摆（App 不崩、hook 回调不再回调——疑似某 hook 回调内 description 调用死锁脚本线程），120s 周期采集因此未被 #10 覆盖。后续抓周期画像应**拆分探针**（单次只挂 C 层或只挂定向钩），或改用 spawn+Stalker 单点。

## 7. 采集覆盖度自评

- **查询面（App 主动查询了哪些设备数据）**：启动窗口内完备（C 层 + ObjC 层全命中，见 §1/§2）
- **明文上报字段**：完备（33 字段公共参数 + APM/KSTE/EVE/生命周期全部明文事件，见 §3）
- **加密指纹包字段级明文**：未解（§6.1），但字段域已由静态方法表闭环（§4）
- 判定依据均可回溯至 capture/*.jsonl 原始行
