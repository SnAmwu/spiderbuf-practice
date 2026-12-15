# 快看漫画 (com.kuaikan.comic 8.18.0) — 砸壳与加固分析报告

> 目标: iPhone 7 Plus / iOS 15.7.2 / arm64 主可执行 `Kuaikan`(Mach-O arm64,FairPlay 加密)。
> 结论速览: **无第三方加固壳、无 OLLVM/VMP、运行时防护弱且非阻断**。签名 `app_secret_sign` 已定位到函数级并还原出算法骨架(纯客户端 MD5 + 硬编码盐)。

---

## 1. 砸壳产物与校验(cryptid 0)

| 项 | 值 |
|---|---|
| 原始(加密)主二进制 | `projects/kuaikan/ipa/Kuaikan.encrypted` (112,131,312 B) |
| 解密后主二进制 | `projects/kuaikan/ipa/Kuaikan.decrypted` (112,131,312 B) |
| 架构 / 类型 | ARM64 (cputype 0x0100000C) / MH_EXECUTE / ncmds=138 |
| 加密段(解密前) | `LC_ENCRYPTION_INFO_64`: cryptoff=49758208(0x2F74000) cryptsize=**4096** **cryptid=1** |
| 加密段(解密后) | cryptoff/cryptsize 不变,**cryptid=0** ✅ |

**砸壳方式**: frida 在线内存 dump(脚本 `scripts/decrypt_dump.py`)。按 UDID `f054...6f9f` spawn `com.kuaikan.comic` → 定位主模块 base(0x1..随机 slide)→ 读 `(base+cryptoff, cryptsize)` 运行时明文 → 覆盖回 dump 文件的加密段 → 置 `cryptid=0`。

**关键观测 — 仅 1 页(4096B)被 FairPlay 加密**:
- `__TEXT` 段 filesize ≈ 81 MB,但 `cryptsize` 只有 **4096**(一页),加密区落在 `__text` 中部(0x2F74000)。
- 熵校验佐证:加密页熵 **7.959**(接近满 8=密文),前后相邻区域熵 5.85/6.23(正常 arm64 代码,可读到标准 `stp/mov x29` 序言)。解密后该页熵降到 **6.429**(明文代码)。
- 影响:**绝大部分 `__TEXT`/`__DATA`/ObjC 元数据在砸壳前就是明文**,砸壳只需修补一页即可让 IDA 完整反编译。

**逐字节差异复核**(`Kuaikan.encrypted` vs `Kuaikan.decrypted`):仅两处变化 —
1. `cryptid` 标志位 @0x16A8:`01`→`00`;
2. 加密页 `[0x2F74000, 0x2F75000)` 4096 字节被运行时明文替换。
其余 1.12 亿字节完全一致 → dump 干净、无误改。

**各 Framework 加密状态**(全部 cryptid=0,无需砸壳,可直接静态分析):

| Framework | cryptid | 大小 | 性质 |
|---|---|---|---|
| boringssl / crypto | 0 | 572K / 1.5M | Google BoringSSL TLS 栈 |
| Tquic | 0 | 2.7M | 腾讯 TQUIC(QUIC/HTTP3) |
| **libvcn** | 0 | 196K | **字节跳动 VCN 视频云网络传输**(见 §4.5),**非安全壳** |
| MMKV / Realm | 0 | 308K / 8.8M | 本地 KV / DB |
| TTFFmpeg / ffmpeg_dashdec | 0 | 3.3M / 103K | 音视频解码 |
| GDTMobSDK / KSAdSDK | 0 | 11.8M / 16.2M | 广点通 / 快手广告 SDK |

---

## 2. 反编译入口

| 产物 | 路径 |
|---|---|
| IDA 数据库(.i64,已含 ObjC 符号 + 签名链注释) | `projects/kuaikan/binary_analysis/Kuaikan.decrypted.i64` |
| ObjC 类名清单(16,082 类,8,779 个 KK/ACK 前缀) | `projects/kuaikan/headers/objc_classnames.txt` |
| 解密二进制 | `projects/kuaikan/ipa/Kuaikan.decrypted` |
| 砸壳脚本 / 交叉引用脚本 | `scripts/decrypt_dump.py` · `scripts/find_sign_xref.py` · `scripts/find_selector_callers.py` |

> IDA imagebase = `0x100000000`(文件偏移 X 于 `__TEXT` 内 → VA = 0x100000000 + X)。
> jtool2 已 `--analyze`(274,428 符号 / 182,659 函数);但 `jtool2 --objc` 在本 107MB 二进制上因 "Too many symbols" 卡死无输出,ObjC 头改用 IDA 自动符号 + 类名清单替代。

---

## 3. 加固结论(核心)

### 3.1 是否加固 —— **否(无第三方加壳)**

主二进制是一个**普通(体量巨大)的 Swift + ObjC Mach-O**,仅有 Apple 官方 FairPlay DRM(App Store 标配),**没有任何商业加固壳 / 虚拟化 / 代码加密壳**。判据:

- **段/节布局完全正常**:`__text`(0x4241570≈69MB)/`__stubs`/`__objc_*`/`__cstring`/`__const`/`__swift5_*`/`__unwind_info`/`__eh_frame` 全是标准节,**无未知/加壳 stub 节**(无 `__shell`、无异常高熵命名节)。
- **Swift 反射元数据完整**:`__swift5_typeref/reflstr/fieldmd/types/proto/...` 齐全未被剥离或混淆 —— 加固壳通常会抹除/加密这些。
- **代码熵正常**(除 FairPlay 那 1 页外),无整体加密/压缩特征。
- **ObjC 类名/方法名明文可读**(`__objc_classname` 16082 类、`__objc_methname` ≈4MB 明文),未做符号加密。

### 3.2 特征扫描与**误报澄清**(重要)

对主二进制做壳/安全 SDK/混淆特征串扫描,命中项经上下文核实**基本都是误报**:

| 命中串 | 初判 | 核实上下文 | 结论 |
|---|---|---|---|
| `Naga` | 娜迦壳? | "Embark Studios Rust GPU Compiler Backend / gfx-rs / **Naga**" | ❌ 是 gfx-rs 着色器编译器,非壳 |
| `27042` | frida 端口? | "...270421170219Z0a1 Apple Inc iPhone..." | ❌ 是 Apple 证书日期子串 |
| `Obfuscat` | 商业混淆器? | ObjC 类名 `ACKObfuscationStrings` | ⚠️ App 自带字符串混淆辅助类(非壳) |
| `flatten` ×6 | 控制流平坦化? | `flattenMap:`/`flattenedNumberOfItems`(RAC/ObjC/Cocos 方法名) | ❌ 普通方法名,非 CFF |
| `sysctl` ×6 | 反调试 P_TRACED? | `SentrySysctl`/`initWithOptions:...sysctl:`(Sentry SDK) | ⚠️ Sentry 采设备信息,非反调试 |
| `task_threads`/`exception_port` | 反调试? | `sentrycrashmc_*`/`installExceptionHandler`(KSCrash/SentryCrash) | ⚠️ 崩溃采集,非反调试 |

**未命中(即确认不存在)**:`metasec`/字节ByteShield、`SecShell`、`bangcle`(梆梆)、`jiagu`/爱加密、`SecNeo`、`VMProtect`、`Themida`、`Virbox` —— **无任何主流商业壳签名**。

### 3.3 运行时防护清单(**实际存在**的,均属轻量)

| 机制 | 证据 | 性质 |
|---|---|---|
| 越狱检测 | `/Applications/Cydia.app`、`/Library/MobileSubstrate/MobileSubstrate.dylib`、`/private/var/lib/apt`、`/bin/bash`、`/usr/sbin/sshd`、`cydia://`(与 `JAD*`=京东广告 SDK 的 `com.jad.uuid`/`JADSession` 相邻) | 经典路径检测,**位于广告/风控 SDK 内**,偏采集/风控评分 |
| 反注入 | `DYLD_INSERT_LIBRARIES` 检查(周围是 base64 混淆串 `fs350tw==`/`QIcpU+rX...` + `libsystem_kernel.dylib`) | 检测注入 dylib,单点 |
| 镜像枚举 | `_dyld_get_image_count/name/header/vmaddr_slide`、`dlopen`/`dlsym` | 可枚举已加载库(双用途) |
| 字符串混淆 | `ACKObfuscationStrings` + 大量 base64 定长串 | App 级字符串隐藏,非壳 |
| **未见** | `PT_DENY_ATTACH` / `ptrace` / `PT_TRACE_ME` / `svc #0x80` / `AmIBeingDebugged` **字符串均未命中** | **无显式 ptrace 反调试** |

> 越狱检测/反注入这些串大量来自**内嵌第三方 SDK**(穿山甲 CSJ、Pangolin BU、京东 JAD、极光 JCORE、神策 SA、字节 BDASignal/BDAutoTrack、腾讯 WPK 等),是 **SDK 自带的风控/环境采集**,作用域限于各 SDK,**非全 App 的加固层**。

### 3.4 运行时防护强度评估 —— **弱 / 非阻断**

- **动态实证(抓包阶段)**:按 UDID `spawn` frida 注入**全程成功、无秒退**,`boringssl SSL_read/SSL_write` + `TQUIC` + 系统 `libboringssl` 大量 hook **全部生效**,完成 HTTP/2 抓包(见 `capture/`、`docs/api_inventory.md`)。
- **静态佐证**:无 `PT_DENY_ATTACH`/`ptrace`/`svc` 反调试串;越狱/反注入检查非致命(未见与主流程强绑定的 kill-switch)。
- **综合**:运行时对抗**很弱**。逆向/调试/hook 无需先绕过反调试或反 frida;越狱检测即便触发也多用于风控上报而非直接闪退(实测未闪退)。

### 3.5 libvcn 定性(任务点)—— 视频内核,**非安全壳**

`libvcn.framework`(196K,cryptid=0)字符串含 `vcn_av_gettime()`(av=音视频)、`max tls version`、`end handshake ... session reused:%d tls version:%s`、`HTTP version string` —— 是**字节跳动 VCN(Video Cloud Network)视频云网络传输库**(自带 TLS/HTTP 栈做媒体分发),**不是安全/加固壳**。

### 3.6 OLLVM / VMP —— **无**

- 无 `VMProtect`/`Themida` 特征;`flatten` 命中均为普通方法名(§3.2)。
- **在真实签名函数上验证控制流**:`+[ACKNetworking getAppSecretSign...]`、`+[ACKNetworkHelper getAppInfoField...]`、`-[NSString kk_MD5]` 反编译均为**顺序直线控制流**,无平坦化 dispatcher、无虚假控制流、无间接跳转分发、无字节码解释器。
- 满屏的 `sub_xxxx()` 小函数是 **Swift/ObjC ARC 的 retain/release thunk 与内联访问器**(编译器 codegen),**非混淆**。

### 3.7 对签名还原的影响 —— **几乎无阻碍,可纯协议离线还原**

签名路径是**纯 ObjC + 标准 `CommonCrypto CC_MD5`**,算法明文可读、控制流直白、密钥硬编码在二进制里。按《逆向签名总原则》属 **① 客户端纯算(MD5 时效签名)**,**完全可离线复现(纯协议)**。frida 可正常 hook 做 oracle/字节级校验,无对抗成本。

---

## 4. app_secret_sign 定位进展(已到函数级 + 算法骨架)

### 4.1 调用链(全部 IDA 地址,imagebase 0x100000000)

```
+[ACKNetworkHelper appInfoForHttpHeaderWithParams:needGPS:]   @0x10385306c   ← 组装参数+时间戳,发起计算
   │  getServerTimeStamp()                → kk_s_t(服务器时间戳)
   │  +[NSString kk_millisecondSince1970] → kk_c_t(客户端毫秒时间戳)
   │  getParamsWithDictionary:            → paramsString
   ├─► +[ACKNetworking getAppSecretSignWithParamsString:serverTimeStamp:localTimeStamp:] @0x1036de764  ★签名计算★
   │       appXDeviceId + 硬编码盐 "bta27GgC6VD1RNfpg5RkG3pzhrX9tgfr"
   │       getBytesString: / getBytesStringOfLongValue:  (字段→字节串编码)
   │       [NSString stringWithFormat:@"%@%@%@%@%@", ...]  (5 段拼接)
   │       → -[NSString kk_MD5]  @0x103fbc964   → app_secret_sign(32 hex 小写)
   └─► +[ACKNetworkHelper appInfoForHttpHeaderWithSign:serverTimeStamp:localTimeStamp:aegisAppId:needGPS:] @0x103852634
          → +[... getAppInfoFieldWithAppSecretSign:serverTimeStamp:localTimeStamp:aegisAppId:needGPS:] @0x103852adc
             (把 app_secret_sign/kk_c_t/kk_s_t/aegis_app_id 塞进 app-info 字典)
```

存在**两套等价实现**(`ACKNetworking` 与 `ACKNetworkHelper`,后者另有 `M9NetworkHelper` 别名):
- `+[ACKNetworking getAppSecretSign...]` @0x1036de764:盐 = **硬编码** `bta27GgC6VD1RNfpg5RkG3pzhrX9tgfr`(已确认存在于二进制 file off 0x4BF7EDC);
- `+[ACKNetworkHelper getAppSecretSign...]` @0x103853768:盐 = `+[ACKNetworkConfig shareInstance].appSecretKey`(运行时取)。

### 4.2 算法(已还原骨架)

```
app_secret_sign = kk_MD5( concat( f(paramsString), f(serverTS), f(localTS), f(appXDeviceId), f(secretKey) ) )
```
- `kk_MD5` = `-[NSString kk_MD5]` = 标准 **CC_MD5** → `%02X`×16 → `lowercaseString`(= 32 位小写 hex),已反编译确认。
- `f(...)` = `getBytesString:` / `getBytesStringOfLongValue:` 的字节串编码(具体编码语义待运行时确认)。
- 与抓包判据一致:仅 `kk_c_t`(localTS)变 → `app_secret_sign` 就变,余不变 → 时效签名,**纯客户端可算**。

### 4.3 下一步(→ ios-protocol-signature,已铺好路)
1. frida hook `-[NSString kk_MD5]`(入参)+ `getBytesString:`/`getBytesStringOfLongValue:`,抓 5 段拼接串的**真实内容与顺序**;
2. 确认 `paramsString`(getParamsWithDictionary:)的字段集合与排序规则、`secretKey` 走硬编码还是 ACKNetworkConfig;
3. 离线 Python 复现 MD5,字节级对齐抓包样本(单次/低频,勿触发风控)。

---

## 附:复现脚本
- `scripts/decrypt_dump.py` — frida 在线砸壳(补 1 页 + 置 cryptid=0)。
- `scripts/find_sign_xref.py` — 不依赖 IDA 的 arm64 ADRP+ADD/LDR 交叉引用扫描(cstring/cfstring)。
- `scripts/find_selector_callers.py` — `__objc_stubs` 直调模型下按 selector 回溯 caller(methname→selref→stub→BL)。
