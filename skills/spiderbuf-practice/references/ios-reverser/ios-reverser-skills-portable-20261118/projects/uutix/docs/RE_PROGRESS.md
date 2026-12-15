# UUTIX 纯算化逆向进度（2026-10-28 起）

> 目标（用户约束）：注册请求构造 + mtgsig/siua/风控字段 → **纯离线 Python**：
> 给定入参（idfv/uuid/localId/sessionId/时间戳/路径/body 等）产出与真机一致的结果。
> 禁止把设备 oracle、Frida 中间态、抓包重放当作最终交付；设备只用于取样与对拍。
> 按 `ios-protocol-signature` 的证据门：hook 命中 ≠ 算法闭合；HTTP 200 ≠ 算法正确。

## 0. 当前交付状态

| 面 | 状态 | 证据 |
|---|---|---|
| 注册请求体（六块 JSON） | **① 结构 100% 复现**，字段来源已分类 | 抓包 + `ENROLLMENT_CHAIN.md` |
| `secondaryDeviceInfo.signature` | **① md5(idfv) 已逐字节验证** | 两份抓包 |
| SAKGuard 设备指纹 SHA1 | **① 已离线对拍**（idfv32B‖machine‖model‖arch‖bundle） | 运行期 CC_SHA1 输入/输出 |
| 时间戳盐串 SHA1 | **① 已对拍**（`<ts>-<bundle>-uutix123456`） | 同上 |
| `localId` | ② 确定性派生（清身份后不变），精确规则**未闭合** | 两次注册样本 |
| `mtgsig` | **③ 未还原**；已有 1 条完整头样本与字段形态 | `SIGNATURE_MTGSIG_SAMPLE.md` |
| `siua` | 未观测为请求头；仅见动态配置下发 | horn 响应 |
| Medusa 上报 | 未触发，仅静态端点 | 静态 |

## 1. 本轮新增工具链（全部离线）

| 脚本 | 作用 | 关键结论 |
|---|---|---|
| `scripts/objc_meta.py` | 自研 Mach-O ObjC 元数据解析（chained fixup 归一化、相对方法列表、selref 间接） | **3820 类**、57112 方法入库 `artifacts/objc_meta.json` |
| `scripts/symbols.py` | `__stubs`+`__got`+indirect symtab → 符号名 | **1588 个 stub** 可解析（objc_msgSend/objc_retain/…） |
| `scripts/annotate.py` | 反汇编 + BL 符号 + `objc_msgSend` 选择器注解 | 可直接读出 ObjC 调用语义 |
| `scripts/disasm.py` | 裸 disasm + 字符串引用 | 用于局部核验 |

工程坑（已修，供后续复用）：
- 类指针与 CFString 指针是 **chained fixup**：`real = 0x100000000 + (val & 0xFFFFFFFFF)`。
- 相对方法列表 `entsize=12`：name 偏移指向 **__objc_selrefs 槽位**（需二次解引用）；
  **IMP 偏移要 +8** 才是真正函数入口（实测 98% 对齐，样本见 `annotate.py`）。
- 方法名首次解码出乱码即说明落到了 selref 槽位而非字符串本体。

## 2. 静态结构（签名/风控面）

### 2.1 已定位的关键类

| 类 | 角色 | 关键方法 |
|---|---|---|
| `SAKGuardDeviceFingerprint` | **设备指纹 / XID / DFPID** | `getDeviceFingerprintString`(0x1008fd054)、`generateLocalXID`、`initXIDCache`、`initDFPIDCache`、`requestCorpse:`、`requestSyncCorpse`；属性 `dpID/pushToken/channel/magicNumber/optional/fingerprintStr/static_dfpID/static_dfpXID/currLocalXid` |
| `SAKBaseModel` | 网络请求模型 + 签名注入 | `addSignaturedRequestAndFingerPrint:`(0x100cd6048)、`prepareRequest:error:`、`pluginCanonicalRequestForRequest:error:`、`generateExtWithNetTunnelType:…` |
| `TTModelBaseAddRequestSignature` | **Titans 小程序桥签名 API** | `url` / `setUrl:` / `mtgsig` / `setMtgsig:`（ivar `_url`,`_mtgsig`） |
| `TNKeyContent` / `TNSecureKeyInfo` / `TNRequestPackage` | **密钥交换 / 信封加密** | `addSecureInfo:key:time:`、`getB2keyByB2Tid:b2:`、`decryptB2key:`、`getKeyExchangePackage`、`buildEncryptData`、`getPackageWithEncryptKey:encryptParam:`；含 RSA `publicKey/privateKey/curSecureKeyModel` |
| `TTConfigBridge` / `TTRemoteConfig` | 桥签名白名单 | `bridgeSignWhiteList`、`isBridgeInSignWhiteList:` |

`addSignaturedRequestAndFingerPrint:` 的实测语义（反汇编）：
`[[SAKGuardDeviceFingerprint sharedInstance] getDeviceFingerprintString]` → 取 host → `registHost:`。
即**该方法只做"指纹 + host 注册"，不直接产出 mtgsig 头**。

### 2.2 混淆 / VM 线索

- `jg::vmp` 类型系统符号：`N6jg_vmp4TypeE`、`IntegerType`、`StructType`、`PointerType`、`FunctionType`、`ArrayType`、`VectorType`
  → 存在 **VMP（VM Protect 风格）保护层**，需要走字节码 lifter 路线。
- 混淆类名：`JG8Of81R`、`JGIx1zLJqwciH0ndhgXOg`、`JGpCnBh`（`JG` + 随机串）。
- SAKGuard 动态配置键暗示的检测/加密面：
  `sakguard_func_instruction_key`（**函数指令级 VM/改写**）、`sakguard_dynamic_siua_index_key`、
  `sakguard_dynamic_xid_index_key`、`sakguard_dynamic_bio_key`、`sakguard_raptor_config_key`、
  `sakguard_dymic_risk_enc_str`。
- 导入 `_SecKeyRawSign`（RSA 签名）→ 与 `TNSecureKeyInfo` 的 key 交换链对应。

### 2.3 静态入口清单（下一步逐个展开）

```
0x1008fd054  -[SAKGuardDeviceFingerprint getDeviceFingerprintString]   # 指纹生成
0x100cd6048  -[SAKBaseModel addSignaturedRequestAndFingerPrint:]        # 指纹+host 注册
0x100796d40  -[SAKBaseModel pluginCanonicalRequestForRequest:error:]    # 规范化（签名输入）
0x100796b64  -[SAKBaseModel prepareRequest:error:]
0x100b2ee1c  -[TNSecureKeyInfo decryptB2key:]
0x10048285c  -[TNRequestPackage buildEncryptData]                       # 信封加密
0x1004827a4  -[TNRequestPackage getKeyExchangePackage]                  # 密钥交换包
0x100ba56c0  -[TTConfigBridge bridgeSignWhiteList]
```

## 3. mtgsig 已知事实（样本见 `SIGNATURE_MTGSIG_SAMPLE.md`）

- 仅观察于 `POST fe_perf_crash.dreport.meituan.net/perf/crash` 请求头；注册/业务网关不带。
- JSON 字段：`a0="3.0"`、`a1=<uuid>`、`a2=<32hex>`、`a3=25`、`a4=<秒级时间戳>`、
  `a5=<base64 长>`、`a6=0`、`a7=<base64>`、`a8=<48hex>`、`a9=<宽字母表字符串>`、`a10="5,143,1.1.6"`、`x0=2`。
- `a4` 与 body `uploadTime` 严格一致（UTC 秒）。
- 未解：a5/a7/a8/a9 的生成与输入规范化；是否覆盖 body 摘要。

## 3.5 动态踩坑（已固化）

| 实验 | 结果 | 结论 |
|---|---|---|
| v1 全量 hook（含 `NSMutableURLRequest setValue:forHTTPHeaderField:`） | 0.68s EXC_BAD_ACCESS，帧在 Interceptor 蹦床 + CFNetwork | 该系统方法 IMP 落在 **CFNetwork**（0x180d25xxx），swizzle 后首启路径崩 |
| 去掉系统方法、只留 App 内方法 | 待观察（本轮） | 若仍崩，逐步二分 SAKGuard 各方法 |

规则：**只 swizzle IMP 落在 App 模块内的 ObjC 方法**；系统框架方法一律不 swizzle，
需要头字段/明文时从 SSL 明文或只读 Interceptor（C 函数）取。

## 3.6 本轮突破：XID 与 mtgsig.a7 同构（`artifacts/xid_vs_mtgsig_a7.json`）

运行期抓到 `-[SAKGuardDeviceFingerprint generateLocalXID]` 返回值（base64，80 字节）：

```
core(48B) = a763daecde91a580832cb7882199defca568dfefbd495775157b10f666ba949e
            396667e58d0dd559bb585a415afee52b
xid_mac   = 2f25d0de9e3dfd1a0efa1f6a7ba641de88b271957abec84e56296adcf9048c8b
a7_mac    = 5c3fe64b4bc554d6b4300a3066078ff945719da5acf1c5b9efc0b592416b85ca
```

- **mtgsig 的 `a7` 与 XID 等长 80B，前 48B 逐字节相同，后 32B 不同**。
- 48B core 跨进程（20:57 的 a7 与 21:11 的 XID）**完全一致** → 设备级确定性材料。
- 32B 尾部随上下文变化 → 结构假设：`XID = core(48) ‖ mac(32)`，`a7 = core(48) ‖ mac'(32)`。
- **全量抓包无 CCHmac 事件** → MAC 不是 CommonCrypto HMAC，而是自研/混淆实现（与 `jg::vmp` 线索吻合）。
- `generateLocalXID` 反汇编输入面：`[NSDate date].timeIntervalSince1970 → intValue`（秒级时间）、
  另一个 `intValue`（配置/计数器）、多次 `alloc/init`、以及 `localID` 读取 → core 与 localID/时间相关。

## 3.7 设备指纹（DFP）与探针教训

`-[SAKGuardDeviceFingerprint getDeviceFingerprintString]` 返回值（运行期实测）：

```
dfp_6.5.6_<base64>   # 前缀=SDK 版本 6.5.6
base64 解码 = 142 字节，熵 6.69/8，可打印比 0.38  → 加密/打包块，非明文 JSON
```

- 该值在冷启动早期即生成（与 `initXIDCache`/`initDFPIDCache` 同批）。
- 与 XID 的 48B core 不同源（长度/熵都不同），是独立的"设备指纹"材料。

**探针教训**：在 spawn 后立刻 `[sharedInstance generateLocalXID]` 直接调用，
导致 App 崩溃（21:13:40 的新 crash）。原因：SDK 尚未完成初始化就调用。
→ 正确做法：把探针延迟到 App 空闲后（如 20–30s），或 hook 首次自然调用后再取。

## 3.8 跨样本稳定性（`artifacts/xid_dfp_stability.json`）

三份样本跨 19 分钟 / 3 个进程：

| 样本 | 48B core | 32B tail |
|---|---|---|
| XID 21:11 | **完全相同** | `2f25d0de…9048c8b` |
| XID 21:16 | **完全相同** | `e66b064e…ea306f7` |
| mtgsig.a7 20:57 | **完全相同** | `5c3fe64b…2416b85ca` |

→ **core 是设备/安装级常量，tail 每次生成都变**（在 `generateLocalXID` 内由时间/随机参与）。
推论：a7 不是"core 的固定 MAC"，而是 `core ‖ per-generation tail`；纯算化要产出 a7，
必须同时复现 tail 的输入（时间/随机源）与压缩函数。

DFP 样本也呈同样结构：`dfp_6.5.6_` + 稳定前缀（≈200 字符）+ 可变尾部。

**调用者（x30 实测）**：
- `generateLocalXID` ← `UUTIX+0x8ff100`（同函数内自调用，说明带缓存/过期分支）
- `getDeviceFingerprintString` ← `UUTIX+0x8fcdd0`
- `requestCorpse:` ← `UUTIX+0x8fe78c`

**新解出的常量**（XOR `src[i] ^ (key+3i)`）：`"DFPXID"`、`"expireXIDTimeDate"`、
`"%@%@%@%@"`、`"%2X"`、`"v6/r/x/l"`、`"1"`、`"%@"`。
→ XID 明文是"DFPXID + 若干字段 + 十六进制片段"拼成的字符串，再被压缩成 80B。

## 3.9 XID 的真实构造链（已到 NativeBridge 边界）

`-[SAKGuardCommon encrypt:]`(0x1008faccc) 的真实语义：

```
1) XOR 解码常量 -> "aesKey"            (src 0x101723f91,key 0xf2,len 6，两处解码相同)
2) qho = [NativeBridge sharedInstance]
3) [qho call:2 withParam:@[ NSData(明文), CFString("aesKey") ]]
4) 结果 base64 -> setCurrLocalXid:
```

`-[NativeBridge call:withParam:]`(0x1008a6eb0) 是薄壳：
`mov x0,x2; mov x1,x3; bl 0x10086be38` → **原生分发器 0x10086be38(op, params)**。

该分发器把参数押栈后带描述符跳入 `0x10096cf90`（后续是 `udf` 陷阱桩），
配合 `jg::vmp` 类型系统 → **AES 实现位于 VM 保护区**，不在 CommonCrypto。

XID 明文模板（常量已解）：`"DFPXID"` + `"v6/r/x/l"` + `"%@"` 等
经 `stringWithFormat:@"%@%@%@%@"` 拼成 → UTF8 NSData → `encrypt:`。

**统一解释**：XID/mtgsig 字段都是 NativeBridge 的密文 blob。
80B = 5×16B（AES 块），前缀 48B 恒定、之后变化 = 明文前 3 块固定 + 后续块含时间/随机；
`a5`(234B)、`a7`(80B)、`a9`(72B) 是不同 op 的输出。

验证：在全部抓包的 CC 事件里搜索明文以 `444650584944`("DFPXID") 开头的加密调用 → **0 命中**
（XID 不经 CCCrypt，坐实 VM 内 AES）。

## 3.10 XID 加密已定型：AES-CBC + PKCS7 + 固定 IV（oracle 实测）

**原生 API**：`NativeBridge call:2 withParam:@[ NSData(明文), NSString(@"aesKey") ]` → NSData(密文)。
`SAKGuardCommon encrypt:` 只是包一层（先 XOR 解出 "aesKey" 常量，再构造该数组）。

**明文结构（真实样本，66 字节 ASCII）**：

```
"1" + <mtgsig.a8 的 56 位十六进制串> + <9 字符可变尾部>
= 1 dad795e27fb92633fa6cbd0d90e3123f5ff62c397f378b572b8c8572 16AE1F963
```

- `a8` 与 mtgsig 头里的 `a8` **逐字符相同** → 两个字段同源（设备级常量）。
- 前 48 字节固定、之后变化的密文差异，完全由「CBC 链式 + 尾部变化」解释。

**oracle 实验**（在 App 内直接调 `0x86be38(op, params)`，非网络请求）：

| 输入 | 输出长度 | 结论 |
|---|---|---|
| `"A"` (1B) | 16B | PKCS7 填充到 1 块 |
| `"A"*16` | 32B | 16B 数据 + 16B 填充 |
| `"A"*32` | 48B | 64B→48B，纯 CBC 链式 |
| `"A"*16+"B"*16` | 48B | 首密文块与 `"A"*16` 相同 → **CBC**（首块只依赖 P1） |
| 同输入重复两次 | 完全相同 | **确定性**（无随机 IV/盐） |
| 真实 66B 明文 | 80B，与线上 XID **逐字节一致** | oracle 与真实链路同一实例 |

→ 模式判定：**AES-CBC + PKCS7 + 固定 IV**（无 IV 前缀，密文长度 = 16 的倍数）。

**因此密钥可用「IV 未知」方式验证**：对候选 K，令 `IV = D_K(C1) ^ P1`，再验
`D_K(C2) ^ C1 == P2`；两条都过即命中（`scripts/scan_aes_cbc.py`）。

**密钥搜索（负结果，已穷尽当前范围）**：

| 范围 | 大小 | 判据 | 结果 |
|---|---|---|---|
| 运行期 rw 内存（首次 op=2 时刻 dump） | 16.6 MB | CBC 一致性（16B key） | 无命中 |
| `__const` / `__cstring` / `__objc_methname` / `__ustring` | ~4.3 MB | CBC 一致性（16/32B key） | 无命中 |
| 运行期 rw 前 3MB | 3.1 MB | ECB/IV=K（16/32B） | 无命中 |

→ 密钥**不是**常量区或堆里的裸 AES key；只能是 **VM 内白盒/运行期派生**（`jg::vmp`）。
下一步：沿 `0x86be38` 的分发目标做白盒表定位（AES 若为白盒实现，通常无标准 S-box，
需按 T-box/查表结构或 bitsliced 特征找），或从 key store 的 `"aesKey"` 映射反查解密入口。

**可交付的中间形态**：由于 IV 固定、模式确定、明文结构已解，
只要把 `aesKey` 作为**入参**，`XID = AES-CBC(key_in, IV_const, PKCS7("1"+a8+tail))` 即可纯算；
其中 `a8` 为设备材料、`tail` 9 字符待定（疑似时间/计数，未闭合）。

## 3.11 XID 明文公式闭合（7/7 实测）

对同一进程内 7 次生成（含清缓存强制重算）做明文/时间对拍：

```
XID 明文(66B ASCII) = "1" + <a8 56 hex> + "1" + %08X(unix_seconds)
```

| 尾部 9 字符 | 解出 hi | 解出 lo | 采样时刻 unix 秒 | 匹配 |
|---|---|---|---|---|
| 16AE1FE44 | 1 | 1793195588 | 1793195588 | ✅ |
| 16AE1FE57 | 1 | 1793195607 | 1793195607 | ✅ |
| 16AE1FE5A | 1 | 1793195610 | 1793195610 | ✅ |
| 16AE1FE5C | 1 | 1793195612 | 1793195612 | ✅ |
| 16AE1FE91 | 1 | 1793195665 | 1793195665 | ✅ |
| 16AE1FEA5 | 1 | 1793195685 | 1793195685 | ✅ |
| 16AE1FEAF | 1 | 1793195695 | 1793195695 | ✅ |

即尾部 = `"1" + hex8(unix秒)`（32 位秒时间戳，高位固定 1）。
10 秒间隔实测 Δtail=0x0A → 精确 1 单位/秒，坐实"秒"而非毫秒。

**由此 XID 明文已可完全离线复现**（给定 a8 与时间秒）：
实现见 `scripts/xid_pure.py::xid_plaintext`。
`a8`(56 hex) 为设备级常量，与 mtgsig.a8 同源，跨进程稳定（生成规则未闭合，暂作入参）。

剩余唯一阻塞：AES key（VM 白盒）。密文验证仍可用 oracle 逐字节对拍。

**密钥扩展表扫描（负结果）**：在 16.6MB 运行内存里按 AES-128 调度递推
（`w[i]=w[i-4]^SubWord(RotWord(w[i-1]))^(Rcon)`）做向量化扫描，44 字全表 0 命中；
连同裸 key（16/32B）在 rw/常量区也 0 命中。
→ 该 AES **既没有裸 key，也没有软件 key schedule**，属白盒/无表实现；
后续只能走白盒表定位或 VM 指令级还原。

## 3.12 白盒边界：AES 在 jg::vmp 虚拟机内（已定位入口与解释器）

**硬件断点/异常取证**（trace9）：在 op=2 分发时对明文缓冲下读监视（`setHardwareWatchpoint`
在本机 Frida 上不支持，异常处理器仍捕获到 trap），得到：

```
lr = UUTIX+0x866588     ← 第一个接触明文的代码（VM 解释器内）
x1 = 明文指针
pc = libsystem_platform.dylib+0x18d0（brk/udf 陷阱）
```

`0x8664xx–0x8667xx` 是 **VM 解释器主循环**：`ldrsb w8,[x23,#0x17]` 取字节 →
`and/tst` → `mov x0,#N; b 0x100866204`（计算跳转）→ `udf #N` 陷阱桩。

`0x10088009c` 等被调目标全部是 **VM 入口桩**，形态固定：

```
sub sp,sp,#0x50 ; stp x0,x30,[sp,#8] ; bl <next insn> ; adr x0,<ret> ; mov x30,x0 ; add sp ; ret
0x…b8: ldp x0,x30,[sp,#-0x48] ; sub sp,#0x40 ; … stp 参数到栈 …
       adrp/add <descriptor> ; mov w1,#line ; bl 0x10096cf90 (陷阱入口)
```

`0x10096cf90` 是统一的 **VM 调用门**（`udf #5`），分发器 `0x86be38` 也走同一门。

→ 结论：**AES 不在原生代码里，而是 VM 字节码**；裸 key / key schedule 不存在也由此解释。
下一步只能做 VM 指令级还原（取指/解码/handler 语义/lifter），与本项目"懂车帝 Medusa CT"
同类工作。

**顺带取证（风控相关，重要）**：同一条 AES 管线加密的 940B 设备指纹 JSON 中，
`I33 = "systemhook.dylib
libobjc-trampolines.dylib
"` —— App **检测到注入的 hook 库并上报**。
该 JSON 的字段面（I1–I45）已解：含 idfv(I20)、64 位 uuid(I40)、机型/系统/时区/IPv6/电量/越狱相关等。
即：本机抓包期间存在"hook 痕迹上报"这一风控信号，后续判因必须把它当混杂变量。

## 3.13 VM 调用机制已解（选择子跳转 + 内联偏移表）

**运行期代码未被改写**：dump `0x85f000..0x883000`（147456B）与 `0x96c000..0x96e000`（8192B），
与静态文件逐字节比对 **0 差异** → 不是自修改代码，静态反汇编可信。

**调用门真身**（`0x10096cf90` → `0x1008559f0`）：

```
; 0x1008559f0 = 选择子跳转器
stp x0,x1,[sp,#-0x10]!
ldr w0, [x30, w0, uxtw #2]    ; 以返回地址为表基址，w0 为索引取 32 位相对偏移
add x30, x30, w0, uxtw
ldp x0,x1,[sp],#0x10
ret                           ; 跳转到 handler
```

- 表就放在 `bl` 之后的 "udf" 字里（`udf #0x84` = 偏移 0x84），因此**静态看起来像陷阱桩，实际是内联跳转表**。
- 例：0x10096cf90 内取索引 5 → 0x10096d0d4（真实 handler，先 `bl malloc(0x18)` 再处理三个参数）。
- 即 `0x10096cf90(arg0, arg1, arg2)` = "调用第 N 号原生操作"，N 在每个调用点内联固定。

**结论修正**：之前把 `0x880x0` 段判为"VM 入口桩"是对的，但机制不是陷阱，而是**选择子分发**；
真正语义在各 handler（0x10096d0xx 一带）与传入的数据块里。

`0x10170ba9c` 处传入的数据块熵很高（`66 50 18 89 93 69 06 c4…`），不是明文字节码，
与 `sakguard_func_instruction_key`（函数指令密钥）吻合 → 下一步要定位这块的解密与解释循环。

## 3.14 VM 探针的边界（本轮两条硬约束）

1. **pre-main 不能 hook 低层分发原语**：同时 attach `0x86be38 / 0x96cf90 / 0x8559f0` 后，
   App 在启动瞬间死亡（capture 只有 attached+ready 两条事件）。这三个地址涉及启动期热路径，
   Frida 蹦床会破坏初始化。→ 后续对这类地址一律用 **延迟 attach（≥20s）**，不要 spawn 即挂。
2. **Invoke gate 与 jump 器在 30s 窗口内未被命中**（单独 hook 0x96cf90 / 0x8559f0 时计数为 0），
   而 0x86be38 在正常脚本里能命中 op=1/op=2。说明：
   - 静态 BL 目标（0x10086be60 → 0x10096cf90）**确实存在**（原始字节 `0x9404044c` 复核过）；
   - 但该分支不是每次 call 都走，或需要更长窗口/更晚 attach 才能观察到。
   → 下一轮改用"延迟 attach + 长窗口 + 只挂 0x86be38 后再逐层下钻"的方式，避免一次性全挂。

**环境备注**：本轮会话后段 `ios-device` MCP 工具从工具表消失（`ios_apps`/`ios_diagnostics` 返回
Tool not found），但直连 Frida（27045 relay）仍可用，coldstart_capture.py 不受影响。
设备侧结论的取证后续改用直连 Frida + SSH 备用路径。

## 3.15 运行期链路实证 + VM 程序体已提取

**延迟 attach（20s）后主动触发一次 generateLocalXID**，三层计数全部命中：

```
disp(op=2) → gate(0x101707e84, 0x a20, 0x101c94270) → jump(idx=5, table=0x10096cfc4) → handler 0x10096d0d4
```

关键：三个参数是**常量**，不是明文——
- `0x101707e84` = **VM 程序数据块**，`0xa20`=2592 字节（长度），`0x101c94270` = 描述符/重定位表。
- 也就是说 op/params 不是通过参数传进 VM 的，而是走**栈/全局**（0x86be38 里 `stp x0,x1,[sp]` 就是这个用途）。

**程序块已提取**：`artifacts/vm_program_101707e84.bin`（2592 B，熵 6.83/8，219 种字节值；
头部 `38c10948a22c0c65…`，尾部 `…bca01000000`）。描述符表头部若干项：
`e6040000 00001080 | 1b070000 00001080 | ca040000 00001080 …` = 32 位偏移 + 0x80100000 标签。
→ 块内呈 16 位打包结构（`0a ab 10 0b b2 50 0b b9 b0 …`），是字节码而非随机数据。

**handler 5 结构**（0x10096d0d4）：
`operator new(0x18)` → `0x10096d1b0(obj, arg0, arg1, arg2, sp)` → 返回码 `cmp w0,#2` 判错 →
再经 `mov x0,#0xc7; bl 0x8559f0` 二次分发（其后的 `udf` 字即 200+ 项内联表）。

**分发图工具**：新增 `scripts/vm_dispatch_map.py`，全量扫 `mov x0,#idx + bl 0x8559f0`，
按返回地址解内联表 → **253 个分发点 / 156 个唯一 handler**（全部落在 0x855xxx–0x86xxxx，
即 jg 自带运行时），产物 `artifacts/vm_dispatch_map.json`。
→ 这套机制是 jg runtime 的**自建调用约定**，不是 x86 意义上的"指令虚拟化"，
但同样需要逐 handler 还原语义才能 lift。

## 3.16 第三层落地 + 程序块性质判定（本轮结论）

**分发链再下钻一层**（用 `vm_dispatch_map` 同样的内联表解析）：

```
0x96d0d4 (handler5) → 0x96d1b0 → mov x0,#0xc7; bl 0x8559f0 → 0x1009705f0
0x1009705f0: 完整序言(sub sp,#0xe0) + 调用 0x96ccc4 / 0x96cd20 / free
```

0x1009705f0 内 175 条指令只有 3 个调用，无对 0x101707e84 的引用 → 它是运行时支撑函数，
不是解码器本身。

**程序块性质（三条证据一致）**：

1. 16 位打包假设（BE16/LE16）都不成立：190/188 种"opcode"、操作数分布散（imm≤0x20 仅 37%），
   不像明文指令流。
2. 在 16.6MB 运行内存里搜该块的前 16 字节（`38c10948a22c0c65656d100774500aab`）→ **0 个副本**；
   即 VM 直接从 `__const` **原地消费**，不做拷贝/就地解密。
3. 该块熵 6.83/8（219 种字节值）——低于随机但远高于明文代码。

→ 判定：`0x101707e84` 是**加密/白盒化的数据块**（与 `sakguard_func_instruction_key` 吻合），
使用时现解现用，不落可读副本。

**由该块派生的密钥候选全部不命中**（CBC 判据，15 组）：
`blob[:16] / blob[16:32] / blob[-16:] / blob[:32] / blob[-32:] / md5(blob) / sha1(blob)[:16] /
sha256(blob)[:16] / sha256(blob)[16:32] / sha256(blob[:32])[:16] / xor-fold16 / xor-fold32 /
全零 / '0'*16 / 'uutix123456…'`。

## 3.17 op=2 的 Stalker 调用图（首个真实执行路径）

对一次真实 op=2 调用做 `Stalker.follow`（call 事件），捕获 3089/6291 个事件、
**271 条唯一调用边（198 条在 App 内）**，产物 `artifacts/op2_callgraph.json`。

主干路径（App 偏移）：

```
0x86be60 → 0x96cf90 (gate)
0x96cfc0 → 0x8559f0 (jump idx=5)
0x96d12c → 0x96d1b0 (handler 体)
0x96d1e0 → 0x8559f0 (jump idx=0xc7)
0x970628 → 0x96ccc4     0x970634 → 0x96cd20
0x96e52c → 0x15f0b54 (memcpy)
0x96dff0 → 0x97ae24     0x96f528 → 0x974c88
0x974cb8 → 0x8559f0 (再分发)   0x979c30 → 0x97ae24
0x9770e8 → 0x97b968     0x976958 → 0x97d5c8 → 0x97d5f8 → 0x8559f0 (再分发)
```

**运行时对象模型**：0x97ae24 是析构器（`operator delete[]`/`free`），
0x97b968 是虚函数驱动的处理循环：

```
ldrb w8,[x19,#0xc] ; ldr x8,[x19,#0x18] ; ldr x20,[x8,x22,lsl#3]
ldr x8,[x20] ; ldr x8,[x8,#0x10] ; blr x8     ← 逐 component 的虚调用
```

vtable 位于 `0x102013538/0x102013548/0x102013560`，条目指向
`0x97ae38 / 0x97ae8c / 0x97aee0 / 0x97af5c / 0x97b968`——即"流式编解码组件"类族。

→ 结构判定：jg runtime 把加密实现成 **C++ 组件链（vtable + blr 虚调用）**，
由选择子分发驱动。AES 应是链上的某个 component；下一步要 dump 运行期对象图，
按"每次处理 16 字节"的特征把 AES component 挑出来，再顺它的 vtable 找密钥来源。

## 3.18 关键更正：`jg::vmp` 是类型/序列化系统，不是密码 VM

在 `0x97b968` 处 dump 运行期对象图并解析 C++ typeinfo（`vtable[-8] → typeinfo+8 → name`）：

```
self  vt=…b548  typeinfo name = "N6jg_vmp10StructTypeE"   (jg::vmp::StructType)
comp  vt=…b638  typeinfo name = "N6jg_vmp9ArrayTypeE"     (jg::vmp::ArrayType)
```

两类对象的字段：`StructType` 头 `48..01 000000 0d000000 01000100 …`；
`ArrayType` 头 `… 0e000000 17000000 …`（0xe=14、0x17=23，元素类型/长度类字段）。

→ `0x97b968` 是对**类型描述符**的遍历（StructType 的成员数组），
即 jg runtime 的 **参数序列化/编组层**，不是"指令虚拟化"。
之前把 0x101707e84 的 2592 字节判为"VM 程序"的说法需要**降级**：
它更可能是 jg::vmp 的**消息/类型描述数据**，具体语义未闭合（已记录为待定）。

## 3.19 密码原语不是标准 AES/SM4（强负结果）

| 特征 | 结果 |
|---|---|
| AES `Rcon`(10B) / 逆 S-box / Te0 / MixColumns | **0 命中** |
| `__const`/`__DATA_CONST` 中 256 字节置换表（S-box 候选） | **0 命中** |
| SM4 S-box / SM4 FK / Camellia S / ARIA S1 | **0 命中** |
| 4 字节步长置换表 | 仅 1 处（0x1016ff320），未验证为 S-box |

结论：主二进制里**没有标准分组密码常量或 S-box 表**。结合"块长 16B、CBC 链式、PKCS7"的
oracle 观测，判定为**自研/白盒化分组密码**（key slot 名叫 `aesKey` 但实现不是标准 AES）。
这也解释了为什么裸 key、key schedule 在内存里都找不到。

## 3.20 ★ XID 纯算化完成（密钥已取，6/6 样本逐字节复现）

### 密码实现定位

- `0x10085451c` = **AES 密钥扩展**：`keyLen 0x80/0xc0/0x100 → rounds 10/12/14`（存 `ctx+0xf0`）；
  用 S-box 表 `0x1016ff320`（256×4，低字节=标准 AES S-box，已核 `637c777b…`）
  与 Rcon 表 `0x1016ff720`（`01000000,02000000,04000000,08000000…`）。
- `0x100854a5c` = **AES 加密轮函数**：4 张 T 表
  `0x101700748 / 0x101700b48 / 0x101700f48 / 0x101701348`（间隔 0x400，
  首项 `a563 63c6 / 6363c6a5 / 63c6a563 / c6a56363` = 标准 Te1/Te2/Te3/Te0 的大端旋转变体）。
  → 结论更正：**是标准 AES（T-table 实现）**，不是自研/白盒。

### 密钥取证

在 `0x100854a5c` 处 attach，打印 `x2`(ctx) 前 0x100 字节：

```
ctx[0:16] = 74 69 65 6d 31 6e 61 75 6b 6e 61 73 30 69 61 75
          = 按 4 字节反序 → "mei tuan1 sank uai0"  →  key = b"meituan1sankuai0"
ctx+0xf0  = 10  (AES-128)
```

由已知明文/密文反推 IV：`D_K(C1)^P1 = 30 31 30 32 30 33 30 34 30 35 30 36 30 37 30 38`
= ASCII **"0102030405060708"**（经典测试向量）。

### 最终算法（已逐字节验证）

```python
XID = base64( AES-128-CBC(
        key = b"meituan1sankuai0",
        iv  = b"0102030405060708",
        PKCS7( "1" + a8(56 hex) + "1" + "%08X" % unix_seconds ) ) )
```

**验证结果**：6 条来自不同进程/时刻的真实 XID，在 ±2000 秒窗口内**各自唯一命中一个时间戳**，
明文解密后填充恒为 `0x0e`×14（PKCS7），逐字节一致。

实现：`scripts/xid_pure.py`（已内置 key/IV）；证明数据：`artifacts/xid_pure_proof.json`。

### 剩余依赖

`a8`（56 hex）是唯一外部入参：设备级常量、跨进程稳定，生成规则未闭合
（测试过的 md5/sha 派生组合全部不符；倾向服务端下发或 keyed 派生）。

## 3.21 mtgsig 其余字段与 a8 取证（本轮负结果）

**字段编码修正**（此前误判为 base64）：

| 字段 | 真实编码 | 长度 |
|---|---|---|
| `a2` | **hex** | 16 B |
| `a8` | **hex** | 28 B |
| `a5` | base64 | 234 B |
| `a9` | base64 | 54 B |

**a5/a9 用已恢复的 `meituan1sankuai0` 解不开**：按偏移 0..15 对齐 + IV(固定/全零) 试解，
无可打印结果 → 不是同一 key 的 AES-CBC（可能走 B2 会话密钥或另一条通道）。

**AES 密钥扩展（0x85451c）无法早挂**：开进程即 attach 后 App 秒退（capture 仅 2 条事件）。
与 0x96cf90/0x8559f0 同类——启动路径敏感，只能在 ≥20s 后挂；而该函数在 init 阶段
已执行完毕（ctx 复用），故本轮未取到第二把 key。

**keychain 数据不可读**：`SecItemCopyMatching` 对 `com.sakguard.device.identify` /
`TNSecureKeyInfo` 返回 status=0 但无 `kSecReturnData` 内容（受保护），
a8 是否为其落盘值无法直接确认。

## 3.22 ★ 启动期 AES key 全量捕获（7 把）

**方法**（解决"早期挂点秒退"）：早挂 ObjC 方法（`generateLocalXID`/`getDeviceFingerprintString`/
`initXIDCache`，已验证安全），在 onEnter 里**临时**再挂 AES 加密函数 `0x100854a5c`，
之后每次调用按 ctx 去重打印前 16 字节。

捕获结果（`artifacts/aes_keys_captured.json`）：

| # | key (hex) | ASCII | 说明 |
|---|---|---|---|
| 1 | `7469656d316e61756b6e617330696175` | `tiem1nauknas0iau` → 4B 反序 **meituan1sankuai0** | **XID（已证）** |
| 2 | `38323433643961313769327734643130` | `8243d9a17i2w4d10` | 未定 |
| 3 | `9f331cd1c7b0b45912d01d6f62946a11` | — | 未定 |
| 4 | `5a49577945526236616c3765616b6949` | `ZIWyERb6al7eakiI` | 未定 |
| 5 | `b71117a590c0a7fcf0702174c1b7ffb6` | — | 未定 |
| 6 | `c9674283c6b5b65512d01d6f62946a11` | — | 未定 |
| 7 | `c1664ad191b5e05912d01d6f62946a11` | — | 未定 |

- 3/6/7 共享后缀 `12d01d6f62946a11` → 同一派生基（疑会话随机）。
- 全部 `rounds=10`（AES-128）。

**940B 设备指纹密文（944B=59 块）用这 7 把 key 在 CBC(固定/全零 IV) 与 ECB 下均解不开**
（跨进程样本，会话 key 不同）→ 该载荷用的是**会话密钥**（很可能来自 TN 的 B2 交换），
不是静态 key。

## 3.23 ★ 设备指纹载荷密钥（同进程配对破解，17/17 全长命中）

**方法**：单进程内同时 hook `0x86be38`(分发器) 与 `0x854a5c`(AES)，
一次拿到「所有 ctx key」+「所有 op=2 明文/密文对」，再离线配对。
关键坑：**ctx 里的 key 是每 4 字节反序存储**，必须 `rev4` 后才能当 AES key 用。

| 载荷 | 明文长 | key(rev4 后) | IV | 结果 |
|---|---|---|---|---|
| XID | 66 | `meituan1sankuai0` | `0102030405060708` | 6/6（此前已证） |
| **设备指纹 JSON** | 941–944 | **`34281a9dw2i701d4`** | `0102030405060708` | **16/16 全长逐字节** |

- 填充随长度自然变化（`01`/`02`/`03`/`10`），确认 CBC+PKCS7。
- 第三把 key `yWIZ6bREe7laIika` 在本轮 17 组载荷中**未出现**，用途待定。
- 之前失败原因：跨进程配对（key 与密文不是同一次运行的）。

实现/证据：`artifacts/aes_keys_captured.json`、`artifacts/xid_pure_proof.json`。

## 3.24 DFP 模块化 + 本轮两条负结果

**设备指纹载荷已模块化并全量验收**：`scripts/dfp_pure.py`
（`dfp_encrypt` / `dfp_decrypt`，key=`34281a9dw2i701d4`，IV=`0102030405060708`）
→ 16 条真实样本 **解密 16/16、加密 16/16 逐字节一致**。

负结果（写入以免重复踩）：

1. **开进程即挂 AES 加密函数 `0x854a5c` 仍必崩**（kit2：只有 hooked/ready 5 条事件）。
   唯一可行路径仍是"早挂 ObjC 方法 → 在其 onEnter 里临时挂 AES"。
2. **`SAKBaseModel.prepareRequest:error:` / `addSignaturedRequestAndFingerPrint:` 在 55s 窗口内未被调用**
   （kit3 只输出 hooked×2）→ perf/crash 上报路径不经过这两个方法，或本轮没有待上报崩溃。
   下一轮换 `scm_wrapper_requestURL:...` 与 `TNRequestPackage` 入口再试。

另：`a8` 在抓包中的唯一命中就是 `perf/crash` 请求的 mtgsig 头本身（不是独立下发字段）。

## 3.25 a8 溯源与 mtgsig 面（本轮四条证据）

**SDK 属性实读**（`SAKGuardDeviceFingerprint sharedInstance`，t=22s）：

| 属性 | 值 |
|---|---|
| `static_dfpXID` | 与 `currLocalXid` 相同，等于当前 XID 密文（base64 80B） |
| `static_dfpID` / `fingerprintStr` | **空字符串** |
| `dpID` / `magicNumber` / `channel` / `business` / `pushToken` / `optional` / `lastCorpse` | 非字符串（指针/数值） |

→ **a8 ≠ dfpID**（该属性为空）；a8 不是 SDK 这条属性链上的值。

**a8 与 DFP 明文的交叉比对**：把 16 条指纹载荷全部解密（45 字段），
对每个字段及整包做 md5/sha1/sha256 与子串比对 → **零命中**。
→ a8 仍是"不透明安装级常量"，按外部入参处理。

**分发器只有 op=1 / op=2**：55 秒全量抓取（去重后 19 条）只出现这两个 op，
mtgsig 的 `a5/a9` **不来自 NativeBridge 分发器**。

**a5/a9 用三把已知 key 均解不开**：CBC（固定/全零 IV）与 CTR 都试过，
无可打印结果；长度 234/54 也不是 16 的整数倍 → 很可能是**另一条通道**
（TN B2 会话密钥 / 私有编码），不是本进程贴出的 AES。

**静态侧**：`a0..a10/x0` 在二进制里**没有连续字面量**（`a0 a1 ` 等组合零命中）；
`TTModelBaseAddRequestSignature` **没有类方法**（只有 url/mtgsig 实例属性），
签名由 Titans 框架的通用 handler 发起，不在该 model 内。

## 3.26 a7 归因闭合 + 签名入口定位（本轮实锤）

**`mtgsig.a7` 完全解释**：a7 解密后明文的时间戳低位 **等于 a4**（1793192244）。
即 `a7 = XID(a8, a4)`，与 `scripts/xid_pure.py` 同一算法 —— 该字段**不再是不透明 blob**。
证据：`artifacts/a7_equals_xid.json`。

**签名入口（H5 通道）**：

```
-[TTWebViewJSBridge jsapi_addRequestSignature:](0x100bd007c)
  → 读取 url / method / body / header
  → [obj signaturedJavaScriptRequestForURLString:method:bodyString:headerDict:error:]
```

该方法**不在** `__objc_classlist`(3820 类) 与 `__objc_catlist`(583 分类) 里 →
实现位于 Swift / 动态类 / 运行时解析路径，需动态 hook 才能钉住类与 IMP。

**上报通道类**：`MRDReporter`（`reportToSniffer:type:extra:error:`、
`reportToBabelWithKey:value:uuid:`、`reportToRaptorWithKey:...`）与
`Logan`/`LoganDataProcess`（`encryptData:streamEnd:`、`AESKeyForPassword`、`keyForPasswordEncrypt`）——
perf/crash 与日志走这两套，mtgsig 头在该层之前由 mssdk 添加。

**a2 不是 body/url 的简单哈希**：对 157KB 请求体与 URL 做了 md5/sha1/sha256
及 method+url+body 的 7 种组合，全部不等于 `8883743caf824e0cdc67b7f36a72ab4b`。

## 3.27 签名实现未在运行时类表出现（重要范围澄清）

**运行时全类扫描**（`objc_getClassList`，53244 个类，一次）：
只找到 `-[TTWebViewJSBridge jsapi_addRequestSignature:]`，
**没有任何类实现** `signaturedJavaScriptRequestForURLString:method:bodyString:headerDict:error:`。
结合静态侧（3820 类 + 583 分类都没有）→ 该选择器要么是运行时动态添加/不经过 ObjC 方法表，
要么在 t=20s 后由 bridge 按需创建。**下一轮需在 bridge 初始化后再扫一次**，或 hook
`class_addMethod` 抓动态注册。

**范围澄清（对交付很关键）**：mtgsig 只出现在 `perf/crash` 上报；
`/unionid/ios/register` 与 `app.uutix.com` 业务请求**都不带 mtgsig**
（注册只用 `markkey/idtype/uuidrequestid/uuidsessionid` + 体内 `md5(idfv)`）。

→ 就"设备注册全链"这个原始目标而言，**mtgsig 不是必需项**；
它属于崩溃上报通道的独立签名面。

## 3.28 ★ 注册请求体纯算闭合（3/3 逐字节）

新增 `scripts/register_pure.py::build_body/build_json`，按真机字段顺序与序列化形态重建
`/unionid/ios/register` 请求体：

- `secondaryDeviceInfo.signature = md5(idfv)`
- 六块顺序：`appInfo / communicationInfo / environmentInfo / deviceInfo / idInfo / extension`
- `extension` 是**内嵌 JSON 字符串**（不是对象），且随运行期状态变化（如 keychain 读取错误码）

**验收**：三份真实请求体（idtype=4 826B、idtype=1 831B、含 source1/source2 的 1261B）
用 `(idfv, localId, sessionId, requiredId, appName, extension)` 作为输入，
**3/3 逐字节完全一致**。

→ 注册链的**请求侧已全纯算**；剩余外部输入：`idfv`、`localId`、`sessionId`、`appName`、`extension`。

## 3.29 签名实现为死代码（本轮定论）

`jsapi_addRequestSignature:` 在 0x100bd00e0 处先 `respondsToSelector:` 再调用
`signaturedJavaScriptRequestForURLString:method:bodyString:headerDict:error:`；
而该选择器：

- 静态：3820 类 + 583 分类里都没有；
- 运行时：`objc_getClassList` 53244 类，t=20s/40s/55s 三次扫描 **全部 0 命中**；
- `class_addMethod` 全程**未被调用**。

→ 本 build 里这段 H5 签名是**未实现的死代码**（有守卫，不会崩）。mtgsig 的报错通道签名
不在这里，需另找 mssdk 的请求签名插件。

## 3.30 ★★ 注册请求"线报文级"纯算闭合（头+体 3/3 逐字节）

**发现并修正了两个序列化细节**（否则永远差几字节）：

1. **紧凑 JSON**：无空格分隔（`separators=(',',':')`），不是默认的 `", " / ": "`。
2. **斜杠转义**：`US/Pacific` 在线上写作 `US\/Pacific`（JSON 可选转义），Python 默认不转义。

`scripts/register_pure.py::build_wire_body()` 已按此规则产出；
`scripts/register_client.py` 复现**真机头名大小写与顺序**：

```
Host / newActivity / Accept / markKey / Accept-Language / Accept-Encoding /
Content-Type / idType / uuidRequestId / Content-Length / uuidSessionId /
User-Agent / Connection / rcount
```

**验收（对照 SSL 原始字节流，不是解析后对象）**：
三份真实注册请求（idType=4 的 772B、idType=1 的 777B、含 source 错误码的 1207B）
**头（含顺序与大小写）+ 体全部逐字节一致，3/3**。

至此注册链的**客户端侧**（方法/路径/头/体）已完全纯算：
输入仅 `idfv`、`localId`、`sessionId`、`uuidRequestId`（每请求随机）、`appName`、`extension`。

## 3.31 ★ 发现新的签名通道：`appsec-mobile.meituan.com/api/latte`（MTG v6.0）

150 秒长窗口抓包发现此前所有短窗口都没出现的主机：

```
POST https://appsec-mobile.meituan.com/api/latte
mtgver: 6.0
content-type: application/octet-stream
content-length: 6348
sakmodelsdkversionkey: 4.0.90
body: {"_b64":"TVRHCgEAAAC8GAAAHT7iMQi5MQcF..."}
```

**上报节奏**：约每 10–12 秒一次（traceid 时间戳 1793216002 / 1793216008 / 1793216018）。

**信封结构（base64 解码后）**：

```
4d 54 47 0a | 01 00 00 00 | bc 18 00 00 | payload...
"MTG
"      version=1     payload_len=6332
```

- magic `MTG
`、u32 LE version=1、u32 LE 长度（16+6332=6348 与 Content-Length 自洽）
- payload 首字段是 varint `6329`（= payload 长度-3），后续是一段自定义二进制

**payload 性质**（已做排除）：

| 检验 | 结果 |
|---|---|
| 熵 | 6.01/8 |
| 唯一字节数 | **73**（远低于加密数据，提示半字节打包/混淆） |
| 单字节 XOR（256 键） | 最高可打印率仅 0.557 → 不是单字节 XOR |
| 当 protobuf 解析 | 第 1 字节即为 field 0 → 非标准 protobuf |

→ 这是 mtgsig v6 的实际承载通道（`mtgver: 6.0`），与请求头里的 mtgsig JSON(v3.0) 是不同格式。
样本已存 `artifacts/latte_payload.bin`。

## 3.32 horn 下发的 SAKGuard 风控配置面（107 项，已落盘）

`artifacts/horn_sakguard_config.json` 记录完整清单，含：

- 加密配置 + `_sig`：`sakguard_dynamic_siua_keys`、`sakguard_dynamic_xid_keys`、
  `sakguard_dynamic_bio_keys`、`sakguard_dynamic_risk_content`、`sakguard_func_instructions_config`、
  `sakguard_v6_raptor`、`SAKGuard_Static_Risk_Fine_Config`、`sakguard_dynamic_new_method_keys`
- **`sakguard_key_enc_salt`**（密钥加密盐，暗示密钥体系是 KEK/DEK 两层）
- `modelsiua: True`（siua 模型已启用）
- 各组都带 horn 版本号与 etag（如 `SAKGuard_Dynamic_Risk` version 1324115）

→ siua/风控的**配置素材已经全量在手**，缺的是本地解密链路（salt + 密钥体系）。

## 3.33 ★★ SAKGuard 风控配置全量离线解密（13 项，同一把 key）

**关键结论**：horn 下发的所有 `customer/` 加密配置，用的就是 **XID 那把 key 与 IV**
（`meituan1sankuai0` / `0102030405060708`，AES-128-CBC + PKCS7）。
→ 全部可离线还原，无需设备。模块：`scripts/sakguard_config_pure.py`；
明文：`artifacts/horn_sakguard_decrypted_full.json`。

### 风控检测面（`sakguard_dynamic_risk_content`，6702B）

- **风险路径 58 条**：`/usr/sbin/frida-server`、`/Developer/usr/bin/debugserver`、
  `/Library/MobileSubstrate/DynamicLibraries/*.plist`（ALS/rstweak/AXJ/fakephonelib/IGG/AWZ/iGrimace/R8/V8E/zorro…）、
  `/Applications/{NZT,AWZ,RST,WujiVPN,TouchSprite,TouchElf,igvx}.app`、`/var/mobile/awzdata` 等
- **风险 dylib 名单**：`hdfaker/quickdob/Unflod/SogouInputIPhone/MTTweak/iAcess/NZT/OTRLocation/txytweak…`
- **越狱框架路径**：`/etc/apt/sources.list.d/electra.list`、`/.bootstrapped_electra`、
  `/usr/lib/libjailbreak.dylib`、`/usr/lib/acore/*`（另一个越狱环境）

### 监控函数（`sakguard_func_instructions_config`，1481B）

```json
{"version":1,"c_funcs":[{"func":"fopen","num":20},{"func":"statfs","num":20},
 {"func":"access","num":20},{"func":"dladdr","num":20},
 {"func":"_dyld_get_image_name","num":20},{"func":"objc_msgSend","num":20}],"oc_funcs":[...]}
```

→ 检测面就是这 6 个 C 函数 + 一组 ObjC 方法。**`objc_msgSend` 在监控名单里**，这解释了
hook 后 I33 上报 `systemhook.dylib / libobjc-trampolines.dylib`。

### 其它配置

| 配置 | 内容摘要 |
|---|---|
| `sakguard_dynamic_siua_keys` | `{"0":10,"1":"230|162|15|...","2":"1|148|132|..."}` —— siua 事件索引 |
| `sakguard_dynamic_xid_keys` | 一长串事件索引（1..400+） |
| `sakguard_dynamic_new_method_keys` | 开关：`loadSignature/is_shell/env_check/location_hook/sakg_use_sakbaseModel_channel/sak_nsurl_switch` |
| `sakguard_v6_raptor` | 事件采样率 `[["s/d",1,1000],...]` |
| `SAKGuard_Static_Risk_Fine_Config` | 风险打分 `{"44":"091|092|...","gray":{"091":1000,...}}` |
| `sakguard_dynamic_bio_keys` | 生物采集策略 `valid/type/freq/start_delay/duration/interval/max_count` |
| `sakguard_key_enc_salt` | `{"a3":25,"salt":"84196261031a0c3557301d0dda77b59d"}` |

## 3.34 ★★ latte（MTG v6）信封完全解出：逐字节变换 + 文本字段 + 加密块

**载荷固定不变**：同一会话 5 次上报（间隔 ~10s，跨 50s）body **逐字节完全相同** →
说明这是**缓存复用的静态签名 blob**，不是时序数据。

**逐字节变换（已逆）**：所有字节 `bit3 恒为 0`，按

```python
plain = ((b & 0x07) << 4) | (b >> 4)
```

逐字节还原后 **100% 可打印**。产物：`artifacts/latte_decoded.bin`。

**解码后的文本结构**：

```
 
pP mtgVersion  PP 6.5.6
pP dfpVersion  PP 6.5.6
pP@time        P1 2026-10-28 12:33:22
pP os          P0 iOS
pP
@data P
 <base64 6060 字符>
```

- 字段是 2 字节 tag 的 TLV：`0x70 0x50` = key 起，`0x50 0xXX` = value 起
- 元数据：`mtgVersion=6.5.6`、`dfpVersion=6.5.6`、`time`、`os=iOS`
- `@data` 段是 **6060 字符 base64 → 4544 字节**

**数据块性质**：熵 **7.96/8**、256 种字节值 → 真加密（不是混淆）。
用三把已知 key（`meituan1sankuai0` / `34281a9dw2i701d4` / `yWIZ6bREe7laIika`）
在固定 IV 下均解不开 → 需要会话密钥或 `sakguard_key_enc_salt` 那条链。

产物：`artifacts/latte_full.bin`（原始 6348B）、`latte_decoded.bin`（反转后文本）、
`latte_data.bin`（4544B 加密块）。

## 3.35 latte 密钥取证受阻（缓存）+ 被监控 ObjC 方法清单

**latte 密钥**：60 秒内 hook AES 加密函数抓到 303 次调用、3 把 key，
但**没有任何一次的输出头等于 latte 密文头 `fa68a95d…`**。
结合"5 次上报 body 逐字节相同"，判定 latte blob 是**首启生成后缓存**的，
生成时刻早于我们的挂载窗口 → 需清缓存才能复现该次加密（属状态变更）。

**被监控的 ObjC 方法（`sakguard_func_instructions_config.oc_funcs`，14 条）**：

| 类 | 方法 |
|---|---|
| `UIDevice` | `name` / `systemName` |
| `CTCarrier` | `carrierName` / `mobileCountryCode` |
| `NSFileManager` | `fileExistsAtPath:` / `fileExistsAtPath:isDirectory:` |
| `NSFileManager` | **`whl_fileExistsAtPath:` / `whl_fileExistsAtPath:isDirectory:`** |
| `ASIdentifierManager` | `advertisingIdentifier` |
| `CLLocationManager` | `setDelegate:` / `startUpdatingLocation` |
| `NSUserDefaults` | `setObject:forKey:` |
| `NSURLSession` | `dataTaskWithRequest:completionHandler:` / `dataTaskWithURL:completionHandler:` |

`whl_` 前缀项是**hook 检测标记**：SDK 会同时调用带前缀与不带前缀的版本，
若两者行为不一致即可判定方法被替换/包装。加上 C 函数侧的
`fopen/statfs/access/dladdr/_dyld_get_image_name/objc_msgSend`，
构成完整的 20 项检测矩阵。

## 3.36 风控检测面成册 + latte 触发条件观察

**新增交付文档 `docs/RISK_SURFACE.md`**（脚本生成，非手抄）：

- 检测矩阵 20 项：C 函数 6 个（fopen/statfs/access/dladdr/_dyld_get_image_name/objc_msgSend）
  + ObjC 方法 14 个（含 `whl_` 前缀的 hook 检测对）
- 风险路径 **58 条**、风险 dylib **43 条**、越狱框架路径（electra/acore）
- 开关项（loadSignature/is_shell/env_check/location_hook/sak_use_sakbaseModel_channel/sak_nsurl_switch）
- 采样率表（sakguard_v6_raptor）、风险打分（Static_Risk_Fine_Config）、siua/xid 事件索引、生物采集策略

**latte 触发条件（重要负结果）**：700 秒长窗口内 **appsec-mobile 一次都没出现**
（03:33 那轮 150 秒内出现 15 次、5 个完整 body）。
说明该通道**不是固定周期上报**，而是按 SDK 内部条件触发（疑似事件累积/配置刷新/前台态）。
→ 复现 latte 不能靠"跑久一点"，需要抓到触发条件。

**新增工具** `scripts/latte_key_hunt.py`：从抓包重建所有 latte body → 还原信封 →
解析 @data → 与 aesop 记录配对出 ctx key（一轮抓包即可出结论，等有触发时直接跑）。

## 3.37 自检扩展到 5 项（全部 PASS）

`scripts/selfcheck.py` 现在覆盖：注册请求（3/3 线报文）、XID（6/6）、
设备指纹载荷（16/16）、**SAKGuard 风控配置（13/13）**、**latte/MTG v6 信封（3/3）**。

- 配置项检查只统计"加密形态"（base64 解码后为 16 的倍数），明文开关（如 `"1"`）自动跳过；
- latte 信封检查验证魔数 + 逐字节变换后能出现 `mtgVersion/dfpVersion/@data` 三个锚点。

同时确认 mssdk 上报器为 **C++ 实现**（ObjC 元数据 3820 类里无相关类，`mtgver` 亦无字面量），
所以 latte 的触发点只能在 C++ 侧定位，不能靠 ObjC hook。

## 3.38 mtgsig 的 ObjC 侧彻底排除（两条静态证据）

1. **`setMtgsig:` 选择器全二进制只有 1 个引用点**：`0x100bd0354`，
   位于 `-[TTWebViewJSBridge jsapi_addRequestSignature:]` 内部 —— 也就是那条
   "签名实现未实现（有 respondsToSelector 守卫）"的死代码路径。
   → ObjC 的 `TTModelBaseAddRequestSignature` 模型**从不承载 perf/crash 的 mtgsig**。

2. **`appsec-mobile.meituan.com` 字符串**只出现在一个域名白名单表里
   （`mpay.meituan.com / apihotel.meituan.com / appsec-mobile.meituan.com / ohhotelapi…`，
   前后是 CIP 的 URL 过滤正则），与 latte 上报器无关。

→ 结论：mtgsig 与 latte 的生成都在 **C++（mssdk）** 侧，ObjC/选择器层面已无可挖。
后续若继续，只能走 C++ 符号/字符串（`mtgver`、`MTG` 等均无字面量）或运行期内存取证。

## 3.39 siua 静态消费点未果 + 指纹 JSON 数值字段语义

**siua**：`sakguard_dynamic_siua_index_key`、`siuaCollectTime`、`modelSiua`、独立 `siua `
四个锚点全部 **0 引用**（既无 cstring 直引，也无 CFString 常量槽）。
→ 该配置的消费点在 C++/动态字典路径，静态追不到；需要运行期观察（且当前未登录态不产生 siua 请求）。

**指纹 JSON 数值字段语义**（用时间戳反解，样本 2026-10-28 13:53 UTC 上传）：

| 字段 | 值 | 解读 |
|---|---|---|
| `I39` | 1793195588439.6 (ms) | **本次上报时刻**（13:53:08 UTC） |
| `I19` | 1793192103038.9 (ms) | 12:55:03 UTC，比本次早 3485 s（约 58 min）→ 疑上一次排队上报的时刻 |
| `I37` | 1793191138171.49 (ms) | 12:38:58 UTC，比本次早 4450 s（约 74 min）→ 疑更早一次排队项 |
| `I14` | 1792928926 (s) | 2026-10-25 11:48 UTC → 安装/首次初始化时间（早于本次 3 天） |
| `I31` | 428015897 (ms) | **4 天 22:53** → 与设备 uptime 量级吻合（开机时长） |
| `I44` | 94.4 | 电量百分比 |
| `I12` | `1242,2208` | 屏幕分辨率 |
| `I41` | `80.421875@2999.125` / `I23` `79845.335938@122040.269531` | 浮点对（资源用量类），语义未定 |
| `I30` | `3.14159265358979323846264` | **π**（24 位）→ 占位/自检常量，非业务值 |
| `I5` `AA==` / `I11` `[{}]` / `I18` 全零 UUID / `I34` `I35` 1969 | — | 占位/未实现字段 |

→ 该指纹体里 **真正有辨识度的只有**：`I20`(idfv)、`I40`(64 位 uuid)、`I8/I10/I45`(机型/系统/架构)、
`I25`(IPv6)、`I33`(注入库清单)、时间戳组；其余为占位或低价值环境量。

## 4. 下一轮计划（按优先级，已被 §6 取代）

1. **XID 结构闭合**：在同一进程内多次调用 `generateLocalXID`（Frida 调 objc_msgSend），
   判断 48B core 是否随调用/时间变化、32B MAC 的输入是哪些字段；再展开 `generateLocalXID` 的
   完整反汇编（0x1008feb14），定位 core 的拼接与 MAC 的压缩函数（可能落在 `jg::vmp` 区）。
2. **指纹链**：`getDeviceFingerprintString` 的完整输入/输出（hook + 反汇编 0x1008fd054 调用的
   0x1008564e8×6、0x1008f98b0、0x1008f7edc、0x1008609c8、0x10094f1c4、0x10092a8b8 等），
   确认它是否包含时间/随机量，并尝试离线复现。
3. **mtgsig 定位**：用 `setValue:forHTTPHeaderField:` + fp 栈在 crash 上报路径取生成函数地址；
   然后静态展开该函数（若落在 `jg::vmp` 区，转字节码 lifter）。
4. **siua**：从 horn 的 `sakguard_dynamic_siua_keys`（AES 配置）解出 siua 模板，找消费点。
5. **Medusa**：`medusa.51ping.com/sdk/report` 的上报体构造（newtk/newdid/newuid）。
6. **TN 信封**：`getKeyExchangePackage/buildEncryptData` 的 RSA/AES 组合，判断是否用于注册链。

## 5. 2026-10-29 本轮：TN 判定 + MTG 信封闭合 + localId 结构（取代 §4 计划）

### 5.1 TN（TNPackage / TNSecureProtocolData）= 美团自研长连接隧道，不在注册链

先前的 `uutix_tn_probe.js` 证明 `TNRequestPackage buildEncryptData` 启动期调用 8 次、
`TNKeyContent getSecureKeyModel` 86 次。本轮把 `TNRequestPackage` 字段 dump 出来后
（`uutix_tn_body.js`：改为 onEnter 存 self、onLeave 再读属性，规避调用中重入崩溃）：

```
header len=98  {"i":521,"p":2,"u":"000000000000FB97091ED5D243B2A1E38234E1E4629..."}
body=null  shouldEncrypt=null  uid=null   出现时刻 = t+0.71s，两条 header 完全一致
```

`u` 与 `docs/ENROLLMENT_CHAIN.md` 记录的 64 位设备 uuid 前缀逐字符相同
（`0000000000000FB97091ED5D243B2A1E38234E1E4629…`）→ TN 包携带的是同一个设备主键。

静态定性（`artifacts/objc_meta.json`，59 个 `TN*` 类，全部静态链进主二进制）：
`TNTunnel/TNTunnelKit/TNSendManager/TNSession/TNConnection/TNConnectionKit/TNSocket/
TNTCPSocket/TNQUICSocket/TNSharkPushTunnel/TNSmartRouting/TNHorseRace/TNRacingManager/
TNNetMonitor/TNCompressManager/...` —— 这是一套**自带连接池、竞速、智能路由、压缩、
心跳、QUIC 传输**的长连接 SDK，等价于自研 Cronet/TurtleNet。

线格式（静态 ivar 表）：
- `TNPackage{_id,_version,_device,_type,_encrypt,_plainData,_cipherData}` → JSON 头 `{i,p,u}`
- `TNSecureProtocolData{_flag,_compressionType,_deviceType,_payload,_totalLength,
  _noSecureLength,_isSecure,_dataArr,_protocolVersion,_securePayload,_dataSource,
  _uid,_isNeedEncrypt,_enableCheckSum}`
- `TNSecureKeyModel{_b2,_b2Key,_timeStamp}`；`TNDataPacket.getSecureProtocolJson`
  的握手字段 `{b2,b2key,publicKey,signature,tid,timeStamp,deviceInfo}`

**判定**：抓包里 9 个 SNI 全为美团/猫眼自有域（`uutix-p0.wxmovie.com` 59 次、
`report.meituan.com` 17、`appsec-mobile.meituan.com` 5 …），**没有任何第三方域名**；
TN 的包体也没有消失到未知主机。结论：TN 是自有传输层（TLS 之外的私有 TCP/QUIC），
**不在设备注册算法链上**，但它的数据面对当前 SSL hook 是盲区——要看 TN 业务数据
必须另抓裸 TCP（本轮未做，列为已知观察边界，不作"不存在"结论）。

### 5.2 MTG v6 信封闭合（新增模块 `mtg_envelope_pure.py`，4/4）

```
线报文 = "MTG
" | u32le(1) | u32le(6332) | u32le(0x31e23e1d) | payload
payload = nibble_swap(plain)      swap(b)=((b&0x0F)<<4)|(b>>4)，对合无损
crc32(payload) == 头内值 ✅
```

**推翻旧结论**：此前 `artifacts/latte_decoded.bin` 用的是
`((b&7)<<4)|(b>>4)`（丢掉 bit3），把 5 个 ≥0x80 的**字段类型字节**弄坏了
（位置 0/1/5/25/89，例如 `a0`→`20`、`8d`→`0d`）。真明文里高位类型字节是数据的一部分。
新产物 `artifacts/latte_plain.bin`；`pack(unpack(x))==x` 逐字节回环，旧文件已标废弃。

真明文结构（字面量）：3 字节头 `80 9b 13`，之后 `pP` 分隔的记录：
`<a0>mtgVersion PP 6.5.6`、`<a0>dfpVersion PP 6.5.6`、`@time P 1 2026-10-28 12:33:22`、
` os P 0 iOS`、`@data P <8d> <两段 base64>`、`0ext P <10> 3`。

**新结构发现**：`@data` 不是一段 base64，是**两段拼接**：
第 1 段 172 字符 → **128 字节**（`74ba3e0a24cd2384b2fa757c8754f7f9…`），
第 2 段 6060 字符 → **4544 字节**（`fa68a95da18d0b81…`，与 `latte_data.bin` 逐字节相同）。
128B 恰好等于 RSA-1024 密文长度。另注意 base64 文本内部本身含 `pP` 子串（3 处），
不能拿分隔符盲切——必须按已知键名 `pP0extP` 从右侧定位尾记录。

### 5.3 128B 段 = RSA 的否证与 key 候选穷举（负结果）

内嵌唯一真实 PEM 公钥（`0x19f4c62`，RSA-1024，n 首位 `0x9631d740…`，e=65537）：
对 128B 段做 `C^e mod n`，大小端都试，均**不出现** PKCS#1 v1.5 的
`00 01 FF…00` 填充结构 → 这把公钥不是该段的封装密钥，或封装用 OAEP
（OAEP 无法只用公钥验伪，故只作负结果，不作"非 RSA"结论）。

4544B 段的 key 候选穷举（本轮新增，含 `sakguard_key_enc_salt` =
`{"a3":25,"salt":"84196261031a0c3557301d0dda77b59d"}` 派生的
raw/md5/sha1/sha256/salt-hex 五种形态 × AES-CBC/ECB/CTR × 5 个 IV × 3 把已知 key）：
**全部输出熵仍为 7.95–7.96、可打印率 0.36–0.40（随机基线）**，无命中。

### 5.4 localId / requestId / sessionId 结构（离线对齐）

```
idfv_hex(32) = c7690be55825446e8ea3a266a5696a87
localId(50)  = c7690be5 582544 |23| 6e8ea3a266a5696a87 | 9a41fd6b9af01e1d
             = idfv_hex[0:14] + "23" + idfv_hex[14:32] + 16hex 后缀
```
删掉 idx14–15 的 `23` 后，前 32 字符与 idfv 十六进制**逐字符相等**。
"23" 与 16hex 后缀的生成规则仍是单样本，未定证（Keychain 键 `com.meituan.localID`，
首次生成后固定，属安装级材料，按入参）。

`uuidRequestId` **3 例**、`uuidSessionId` **2 例**：长度均为 **50 hex**（文档旧写 52，
已订正）；逐位比对无恒定字符位置、无 6 位以上连续数字段 → 无内嵌时间戳痕迹，
形态与 `secrets.token_hex(25)` 同类；随机源未定证，按入参/随机生成皆可接受。

### 5.5 latte 通道实测结论：服务端返回 failed

把 `coldstart_20261029_033320` 的 latte 请求完整取出：

```
POST appsec-mobile.meituan.com/api/latte    content-type: application/octet-stream
content-length: 6348 (= 16B 头 + 6332B payload)
mtgver: 6.0     nvt: 1     sakmodelsdkversionkey: 4.0.90
pragma-os: MApi 1.1 (mtscope 1.6.6 appstore; iPhone 15.8.8 iPhone9,4; a0d0)
m-shark-traceid: 5212 + <设备 uuid 去前导零> + <6 位随机> + <13 位 ms>.<6 位> + <6 位随机>
响应: 200  {"code": -1, "data": null, "message": "failed"}
```

→ **该通道在真机上也没有成功**（非 code 0）。因此 @data 内层密钥即使破解，
也缺一个正的业务判官；这条线的优先级下调，先记为"信封已还原、内层未解、服务端未接受"。
另：抓包只截到 3000/6348 字节 body，重放所需的完整线报文已从 SSL 流另存
（`artifacts/latte_full.bin` 是完整 6348B，来自流重组而非该 flow 记录）。

### 5.6 内嵌 RSA 公钥清点

| 位置 | 位数 | e | n 首字节 |
|---|---|---|---|
| 0x19f4c62（PEM 文本） | 1024 | 65537 | `0x9631d740…` |
| 0x21b03ce（DER） | 2048 | 65537 | `0xc425c8b9…` |
| 0x21b07f7（DER） | 2048 | 65537 | `0xc9456a01…` |
| 0x21b0c27（DER） | 2048 | 65537 | `0xe491a909…` |

已落盘 `artifacts/rsa_pubkeys_embedded.json`。三把 2048 位密钥与 latte 128B 段
（1024 位量级）长度不符；1024 位那把已用 `C^e mod n` 否证 PKCS#1 v1.5。

### 5.7 a7 端到端解开 + 纠正"48B core + 32B MAC"误读

先把 XID 自检重跑一遍（不是引用旧结论）：`artifacts/xid_pure_proof.json` 的 6 组
(a8, ts) → 密文逐字节一致，**6/6 PASS**。

再把抓包里唯一那条 mtgsig 的 `a7` 直接解：

```
a7 (108 个 b64 字符 → 80 B) = AES-128-CBC(key=meituan1sankuai0, iv=0102030405060708,
                                          PKCS7("1"+a8+"1"+"%08X"%a4))
解密明文 = '1' + 'dad795e27fb9…b8c8572' + '1' + '6AE1F134'  + 14×0x0e
                                     a4 = 1793192244 = 0x6AE1F134 ✅
```

三个结论：

1. **a7 就是 XID**，与独立抓到的 XID 同一算法、同一 key/IV；
2. **a8 在 mtgsig 里明文自带**（56 hex = 28 B），所以 a8 不需要 hook 取，
   也不再是"疑服务端下发"的黑盒——它就是 a7 的输入之一；
3. **不存在 32B MAC**。80 B = 5 个 AES 块；明文前 45 B 只含 a8、不含时间戳，
   故前 3 块恒定；时间戳落在第 4 块，只有尾两块变化。旧工件里
   `structure_hypothesis: core(48B) ‖ mac(32B)` 已标 SUPERSEDED。
   这也解释了一直没抓到 CCHmac 的原因：**这条链本来就没有 MAC**，
   不是"自研/混淆实现躲过了 hook"。

顺带订正：`SIGNATURE_MTGSIG_SAMPLE.md` 旧表写 a8 = 48 hex，实为 **56 hex**。

复跑：`python scripts/mtgsig_probe.py`（已挂进 `selfcheck.py`，2/2 PASS）。

### 5.8 签名面盘点：注册请求本身不带任何签名

新增 `scripts/signature_surface.py`（扫全部 356 条 flow，输出
`artifacts/signature_surface.json`，不手抄）：

| 字段 | 主机 | 样本 | 形态 |
|---|---|---|---|
| `mtgsig` | fe_perf_crash.dreport.meituan.net | **1** | JSON 734 字符 |
| `authorization` | app.uutix.com | **3** | 32 hex，每请求唯一 |
| `key` | app.uutix.com（同上三条） | **3** | 8 字符，每请求唯一 |

**`/unionid/ios/register` 的 3 条请求：签名头 = 无；请求体签名键 = 无。**
注册头全集只有 host/accep* / content-* / connection / idType / markKey / newActivity /
rcount / user-agent / uuidRequestId / uuidSessionId。

新发现的两条业务侧字段已做负结果：
- `authorization`：不是 md5(任一单字段)、不是 md5(任意 2–4 字段组合，5 种分隔符)、
  不是以 a8/salt/三把 AES key/appid 为 secret 的 HMAC-MD5/SHA1/SHA256；
- `key`：三条分别为 `xdHq9Nr7` / `KIihs6ZD` / `y2ucynTc`，各自随请求变，
  与 authorization 无裸 md5 关系。两者生成规则**未定证**，但**不在注册链上**。

另一枚旁证：`m-shark-traceid` = `5212` + 设备 uuid（去前导零）+ 6 位随机 +
`<ms>.<6 位>` + 6 位随机，是 trace 标识而非签名。

### 5.9 未闭合清单（本轮后）

| 项 | 状态 | 缺什么 |
|---|---|---|
| `mtgsig.a5`(234 B) / `a9`(54 B) | 未解 | 生成算法与密钥；8 把候选 key × AES ECB/CBC/CFB/OFB/CTR 全不中 |
| `mtgsig.a2`(32 hex) | 未解 | 已排除裸 md5(单字段 / 2–3 字段拼接)；样本仅 1 条，缺单变量对拍 |
| MApi `authorization`/`key` | 未解 | 生成规则；已排除多组裸 md5/HMAC |
| siua / Medusa | 未采到 | 需登录态 |
| TN 数据面 | 盲区 | 需裸 TCP 抓包（TLS 之外） |
| latte `@data` 内层 | 已降级 | 真机响应 `failed`，缺正判官 |
| localId 规则 | 单样本 | 需换 IDFV（当前不做） |


### 5.10 `generateLocalXID`（0x1008feb14）完整解码：a8 的静态来源

按调用序把整条链读通（objc_msgSend 的选择器全部按 `adrp page + offset` 重新解引用，
这一步之前算错过一次地址：`adrp x8,#0x101f87000` + `ldr x24,[x8,#0x848]`
是 `0x101f87848` 而不是 `0x101f870848`）：

```
dispatch_once  → 4× 0x1008564e8(dst, src, len, idx)      # 字符串解密表，len=0xa1/0x3f/4/0xf5
date   = [NSDate date]                                    # sel "date"
ts     = (int64)[date timeIntervalSince1970]              # fcvtzs x21,d0
num    = [NSNumber numberWithDouble:(double)ts]
x21    = [NSString stringWithFormat:<3 字格式串@0x10200b300>, ts]     # 与 "%lX" 一致
tmp    = [x21 copy]-类操作（alloc/init），随后 release

dfpID  = [[SAKGuardDeviceFingerprint sharedInstance] static_dfpID]     # ivar _static_dfpID
if ([dfpID length] == 0x38 /* 56 */)
        a8 = dfpID                                        # 正常路径
else
        a8 = [SAKGuardLocalIDKeychainStorage localID]      # 回退（localID = 50 hex）
        [SAKGuardDeviceFingerprint.sharedInstance setStatic_dfpID:a8]  # 回写缓存

pt   = [NSString stringWithFormat:@"%@%@%@%@", @"1", a8, @"1", tsHex]   # 4 个 vararg
data = [pt dataUsingEncoding:NSUTF8StringEncoding]        # sel "dataUsingEncoding:"
ct   = [cipher encrypt:data]                              # sel "encrypt:" → AES-128-CBC
xid  = [ct base64EncodedStringWithOptions:0]              # sel "base64EncodedStringWithOptions:"
```

**结论（a8 的来源不再是黑盒）**：

- `a8 = SAKGuardDeviceFingerprint.static_dfpID`，**长度判别就是 `cmp x27,#0x38`（56）**，
  与我们实测 a8 = 56 hex 完全吻合；这也反过来验证了明文结构 `"1"+a8+"1"+%lX(ts)`。
- 取不到（长度 ≠ 56）时回退 `SAKGuardLocalIDKeychainStorage.localID`（50 hex）。
  该状态下明文只有 60 B → 密文 64 B → base64 88 字符，与正常态 80 B/108 字符**长度可区分**，
  所以"XID 长度"本身就是一个可观测的运行期状态位。
- `static_dfpID` 有 7 个写入点（0x1008fc590 / 0x1008fc938 / 0x1008fcb78 / 0x1008fd5f0 /
  0x1008fd7fc / 0x1008fda48 / 0x1008fdf1c），形态统一为
  `[[SAKGuardDeviceFingerprint sharedInstance] setStatic_dfpID:x21]`（经 selref
  `0x101f81838`，非直接 BL，所以 BL 扫描 0 命中是正常的）。
- 28 字节恰是 SHA-224 摘要长度，但对 idfv / idfv_hex / uuid / localID / appid /
  机型 / 架构 及其 2–3 元拼接做 SHA-224 全部不中（负结果）；
  `md5/sha1/sha256` 前后 28 字节截断亦不中。故 a8 = 安装级缓存材料，按入参，
  生成规则**未定证**（需要一次改 IDFV 的新安装才能单变量验证，当前不做）。
- 严格说明：那 4 个 `__cfstring` 字面量（含 3 字符格式串）的字符指针经 chained fixup
  解析后落在 `__DATA` 的零填充区（delta 2,823,169 > filesize 2,686,976），
  **文件里取不到字面量原文**；`%lX` 是由"长度 3 + 输出为大写无补零十六进制 + 只有一个
  int64 变参"三点一致性推定的，未直接读到字符串本体。


### 5.11 a8 的完整来源链（静态打通到存储层）

从 §5.10 的 `a8 = static_dfpID` 继续往下追，三个入口全部读通：

```
# 入口 A：缓存初始化（实例方法 initDFPIDCache @0x1008fc8c4）
v = 0x100929ff8(<__cfstring 0x10200b0a0>)          # 见下
if (![v isNil])  [self setStatic_dfpID:v]

# 0x100929ff8 = 持久存储读取（选择器已解析）
x20 = [SAKGuardDCDeviceInfo sharedManager]          # classref 0x101fd25a0 + sel "sharedManager"
x21 = [x20 storage]                                 # sel "storage"
x22 = [x21 stringForKey:<key> userDefaultsSuiteName:0]   # sel "stringForKey:userDefaultsSuiteName:"
return x22 ?: @""

# 入口 B：生成回写（0x1008fdea8 附近，即 §5.10 的 7 个写入点之一）
x22 = 0x1008fd3f4(...)                              # 第二参数（dic）
x21 = [SAKGuardDeviceFingerprint idWith:<x19> dic:x22]   # 类方法，sel 已解析为 "idWith:dic:"
[[SAKGuardDeviceFingerprint sharedInstance] setStatic_dfpID:x21]

# 入口 C：使用侧（generateLocalXID）
a8 = static_dfpID if len == 56 else [SAKGuardLocalIDKeychainStorage localID]
```

**结论**：a8 不是 idfv 的纯函数，而是**持久存储里的安装级材料**——
先按固定键从 `SAKGuardDCDeviceInfo.storage`（NSUserDefaults 语义，带 suiteName 参数）读，
读不到才由 `idWith:dic:` 生成并回写。因此纯算交付里 a8 只能作入参；
好在它**明文就在同一条 mtgsig 的 a8 字段里**，也能从 a7 解回来，不构成运行期依赖。

负结果与工具限制（都记下来避免下一轮重复踩）：
- `artifacts/mmkv.default`（16 KB）里搜不到 a8 的 56 hex，也搜不到 `dfp/DFP/sakguard/outid/identify`
  任何字样 → 这个键不在该 MMKV 文件里（走的是独立 suite 的 plist）。
- 该区域的 `__cfstring` 字面量（格式串、存储键名）**读不出原文**：结构体本身在
  `__DATA` 文件映射区内可读，但其字符指针解出的目标落在 `__DATA` 的零填充尾部
  （delta 2,823,169 > filesize 2,686,976）。直接按段映射读文件后确认那里的字节是
  其它段的残片而非字符串。所以 `%lX`、存储键名这些字面量仍是"形态推定"，不是读到原文。
- 选择器/类名解析这次修正了一个关键坑：`adrp page + offset` 必须做加法
  （`0x101f87000 + 0x848 = 0x101f87848`），写成拼接会得到 `0x101f870848` 这种读到空区的假地址；
  另外 relative method list 的 sel 名要 **selref 二次解引用**，直接当偏移读会解出一堆乱码。

### 5.12 DFP 上报体不在已抓的 HTTP 流量里（负结果）

拿三把已知 key（dfp / xid / 第三把）对全部 356 条 flow 的 body 做
"原文 / base64 解码后" 两种形态的 AES-128-CBC 解密，判据为解出 `{` 或 `[` 开头且含 `I1`：
**0 命中**。说明 SAKGuard 指纹载荷没有走我们已捕获的 HTTPS 明文层
（与 §7 的 TN 私有通道盲区一致，但**不足以断言**它一定走 TN——只能说明不在本批 HTTP body 里）。
因此"DFP JSON 离线逐字节重建"暂时缺真实原文作判官，本轮不做该宣称。


### 5.13 只读采样把 getDeviceFingerprintString 与 a8 一起钉死（新增模块，8/8 自检）

不 spawn、不 kill、不触发采集——只 attach 到**已在运行**的 App（pid 69224，已存活 6 h），
调一次无害的 `+sharedInstance`，然后按静态解出的 ivar 偏移直接读字段
（`_fingerprintStr @0x48`、`_static_dfpID @0x50`、`_currLocalXid @0x60`，
来自 class_ro_t ivar_list，instance_size=120）：

| 读到 | 值 | 含义 |
|---|---|---|
| `static_dfpID` | `dad795e2…b8c8572`（56 hex） | **与 §5.10 的 a8 逐字符相同** → 静态推断得到运行期交叉验证 |
| `currLocalXid` | 108 b64 字符 | 缓存的 XID；解开 = `"1"+a8+"1"+"6AE27C8E"`（ts=1793227918）→ **第 7 组独立样本** |
| `fingerprintStr` | 2550 字符，`dfp_6.5.6_<b64>` | `getDeviceFingerprintString` 的返回体 |

指纹串解出来是 **71 字段、1893 B 的紧凑 JSON**，加密用的是**XID 那把 key**：

```
指纹串 = "dfp_" + "6.5.6" + "_" + base64(AES-128-CBC(b"meituan1sankuai0", b"0102030405060708", PKCS7(json)))
```

**逐字节回环通过**：`json.dumps(fields, ensure_ascii=False, separators=(",",":"))` → AES → base64
→ 加前缀，得到的 2550 字符与真机值**完全相等**（新模块 `scripts/dfp_fpstr_pure.py`，已进 selfcheck）。
字段顺序固定，且 `localid` 字段的值就是 a8（不是注册体里那个 50 hex 的 localId）。
71 个字段里值得注意的风险面：`dylibs`（会列出 `systemhook.dylib`、`libobjc-trampolines.dylib`）、
`jailbreak/rooted/isProxy/isVPN/fork/telState/inetState` 全 `0`、`m200=1777525794`、
`magic=428015897`（与 I31 同值）、`dpid`=uuid 去前导零。

**两把 key 的分工这次彻底分清了**（之前容易混）：

| 载荷 | 序列化 | key |
|---|---|---|
| XID / mtgsig.a7 | `"1"+a8+"1"+%lX(ts)` | `meituan1sankuai0` |
| 指纹串 payload（71 字段） | 紧凑 JSON | `meituan1sankuai0` |
| SAKGuard 上报体（I1..I45，45 字段） | 紧凑 JSON | `34281a9dw2i701d4` |

顺带记录一个 hook 小坑：本次被动 hook 的地址算法写错了
（`base.add(0x8fd054 - 0x100000000)` 得到 `0x2d31054` → access violation）。
正解是 `base.add(0x8fd054)`（静态 VA `0x1008fd054` 减去镜像基址 `0x100000000` 即偏移）。
这次没影响结论（三个字段是直接读 ivar 拿到的），下次挂 IMP 要用正解。


### 5.14 自研 AES-CBC 驱动定位 + 9 条全文明文（新原语、新 key）

**静态**：`0x1008551bc` 是 App 自研的整段 AES-CBC 驱动，ABI 为

```
f(x0 = out, x1 = in(明文/密文), x2 = len, x3 = ctx(key schedule),
  x4 = iv 指针, w5 = decrypt 标志)
```

它内部按 16 字节循环、`eor` 上一块后调单块函数 `0x100854a5c`（三个调用点
0x10085526c / 0x100855378 / 0x10085544c 分别对应 CBC-enc / CBC-dec / ECB）。
单块函数 0x100854a5c 的 caller 只有这三处，key schedule 在 0x10085451c（caller 0x10085482c）。

**这条原语比之前挂 0x854a5c 好得多**：一次就能拿到 (len, key, iv, 全文明文)，
而 0x854a5c 只有 16 B 块。新工具：

| 文件 | 用途 |
|---|---|
| `hooks/uutix_cbc_plain.js` | attach 版（只读，不 spawn），仅在明文像 JSON/`1<hex>` 时上报 |
| `hooks/uutix_cbc_cold.js` | 冷启动版：**只在 ObjC 方法 onEnter 里才挂底层函数**（spawn 期直挂会秒死） |
| `scripts/attach_hook.py` | 通用 attach 运行器（js + 秒数 + `--tag`），落 JSONL/blob |

**实测**（`capture/coldstart_20261029_074208`，40 s，9 条 cbc + 9 个 blob）：
9 条明文全是 SAKGuard **子配置**，同一把 ctx / 同一 IV：

- ctx[0:16] = `3e4fb43f79487c4d5afd0a026a537099`（**新的第 4 把 key**）
- IV 读出来是 `3031303230333034…`，hex 解码即 ASCII **"0102030405060708"**，与已知 IV 一致
- 补齐一律是**标准 PKCS#7**（补齐字节值 == 补齐数，9/9 都满足：0a/02/01/08/10/0d…），
  之前我把尾部当成"残留字节"是误读，已纠正
- 归档：`artifacts/sakguard_subconfigs/`（含 `manifest.json`：长度、JSON 尾部、tail hex）

子配置内容举例：风险路径/黑名单 JSON（6640 B、6704 B）、
`{"loadSignature":"1","is_shell":"1","env_check":"1","location_hook":"1"…}`（176 B）、
`[{"version":"*","blacks":""…}]`（384 B）、
`{"a3":25,"salt":"84196261031a0c3557301d0d77b59d"}`（64 B，即 `sakguard_key_enc_salt` 本体）。

**新 key 的负结果**：`3e4fb43f…` 不等于 salt / md5(salt) / sha1|sha256(salt)[:16] /
a8[:16] / localId[:16] / md5(a8) / md5(localId) / HMAC(salt,a8) / HMAC(a8,salt) 的任何形式，
也不等于三把已知字符串的 md5。另：ctx 到底是原样 16 字节还是"按 4 字节反序"后的形态
（历史结论是后者），本调用点**未单变量验证**，标未定证。

**这一轮的两个负结果**（说明为什么还没拿到 I1..I45 原文）：

1. 只读 attach 观察 100 s，App 空闲期**没有任何** CBC 调用 → 不能被动等到。
2. 冷启动后 XID 与 dfpID **都没重算**（keychain/存储里已有缓存，命中 `initXIDCache`/`initDFPIDCache`），
   `{"I1":…,"I45":…}` 上报体也**不在启动路径**上（9 条明文里没有任何 I 字段）。
   → 该上报体由"上报时机"触发，非启动必现。它目前仍只有
   "用解析出的字段顺序重建，长度恰为 940 B（与收录记录一致）"这一层证据，
   **没有逐字节对拍**，不作"已还原"宣称。


### 5.15 key schedule 指令级定谳 + 9 条明文的真实身份（本地缓存加密）

**一、`ctx = 每 4 字节反序(key)` 不再是经验推断，有指令证据。**
密钥扩展 `0x10085451c`（x0=key, w1=key bits, x2=ctx）开头就是：

```
0x100854528  cmp w1,#0x80 / #0x100 / #0xc0     ; 只接受 128/192/256
0x10085456c  str w8,[x2,#0xf0]                 ; 轮数写在 ctx+0xf0（10/12/14）
0x100854570  ldr w8,[x0]   ; rev w8,w8   ; str w8,[x2]
0x10085457c  ldr w9,[x0,#4]; rev w9,w9   ; str w9,[x2,#4]
0x100854588  ldr w9,[x0,#8]; rev w9,w9   ; str w9,[x2,#8]
0x100854594  ldr w9,[x0,#0xc]; rev w9,w9 ; str w9,[x2,#0xc]
```

`rev w` 是**字内字节翻转**，四组依次写入 ctx[0..15] ⇒ **ctx[0:16] = rev4(key)**，
ctx[0xf0] = 轮数。这解释了历史抓包里 `meituan1sankuai0` 在 ctx 里显示成
`7469656d316e61756b6e617330696175`（ASCII `tiem1nauknas0iau`）。
→ 以后凡是读 ctx 前 16 字节当 key，必须按 4 字节反序还原。


**这条约定的 3/3 回验**（用历史抓包 `artifacts/aes_keys_captured.json` 里 ctx 的 ascii 形态对拍）：

| key（真实 ASCII） | rev4(key) = ctx[0:16] | 历史抓包里的 ctx ascii |
|---|---|---|
| `meituan1sankuai0` | `7469656d316e61756b6e617330696175` | `tiem1nauknas0iau` ✅ |
| `34281a9dw2i701d4` | `38323433643961313769327734643130` | `8243d9a17i2w4d10` ✅ |
| `yWIZ6bREe7laIika` | `5a49577945526236616c3765616b6949` | `ZIWyERb6al7eakiI` ✅ |

结论固化到 `artifacts/aes_key_convention.json`（含约定、指令证据、三把已知 key 的双形态、
以及本地缓存 key）。以后任何"从 ctx 反推 key"的地方都必须走 rev4，否则会得到一把假 key。

**二、上一轮那 9 条明文的真实身份：不是 wire 解密，是**本地缓存加密**。**
把它们与已解出的 horn 配置逐条比对，**6 条按名对上**：

| 捕获文件 | 配置项 | 长度（明文/捕获） |
|---|---|---|
| sub07_144.bin | `sakguard_dynamic_bio_keys` | 143 / 144 |
| sub02_6704.bin | `sakguard_dynamic_risk_content` | 6702 / 6704 |
| sub03_304.bin | `sakguard_dynamic_xid_keys` | 302 / 304 |
| sub04_384.bin | `SAKGuard_Static_Risk_Fine_Config` | 383 / 384 |
| sub06_176.bin | `sakguard_dynamic_new_method_keys` | 168 / 176 |
| sub08_944.bin | `sakguard_v6_raptor` | 928 / 944 |

差别只是捕获缓冲把 PKCS#7 补齐字节也带上了（143+1、6702+2、302+2、383+1、168+8、928+16）。

因为抓的是 `in`（明文侧）而不是密文侧，且该调用走 `cbz w5` 的分支，所以这 9 次是
**App 把配置明文加密写进本地缓存**，用的是与 wire 不同的**第二把 key**：

```
ctx[0:16] = 3e4fb43f79487c4d5afd0a026a537099
实际 AES key = rev4(ctx) = 3fb44f3e4d7c4879020afd5a9970536a   (二进制，非 ASCII)
```

对照：wire 侧配置解密仍是 ASCII `meituan1sankuai0`（§1.4，13/13）。
用 rev4 的二进制 key 去解 horn 原始密文 **不成立**（尝试 0 命中），进一步印证两把 key 分工，
不是同一层的两种写法。该本地缓存 key 的派生规则未定证。

**三、环境阻塞（本轮到此为止的原因）**
想被动等一次 I1..I45 上报，但 `attach` 连续两次 `frida.TransportError: timeout was reached`
（App 仍存活，pid 70994，看得到但连不上——冷启动会话 detach 后 App 退到后台被挂起，
对挂起进程 attach 会挂住）。按"同类失败最多 3 次含首次"的规则不再重试，也不做
kickstart / 重启服务之类的状态变更。要继续这条线，需要先把 App 切回前台（用户操作），
或改成"冷启动 + 定时等待"的组合采样。


### 5.16 I1..I45 不在启动/短周期路径上 + 用内存残片做量化对拍（63.8%）

**一、9.5 分钟持续会话观察 = 0 次上报。**
冷启动 `coldstart_20261029_081317`，`uutix_cbc_cold.js` 挂 `0x1008551bc`，
`spawn → attach → resume` 后**不 detach**，连续跑 574 s（App 全程 alive）：
CBC 事件只有 **9 条**，全部是启动期那 9 个 SAKGuard 配置的本地缓存加密
（长度 6640/6704/304/176/384/144/48/944/64，与 §5.14 同一批），
**没有任何含 `I` 字段的载荷**。

**二、54 次冷启动抓包里，I 字段只出现过一次，且是内存残片。**
扫 `capture/coldstart_*/blobs/*` 全量（含 9544 个 blob）：
带 `"I17" / "I36"+"I23" / "I45"` 标记的只有 `coldstart_20261029_005412/blobs/000031.bin`
（1 MB 内存转储），**从未作为被抓取的完整载荷出现过**。

→ 两条独立证据合起来：**I1..I45 上报体既不随启动必发，也不在 ~10 分钟周期内发**。
最可能是"首次安装后的首次启动"或长周期/条件触发。要拿干净第二样本就得重装（不在范围内）。

**三、退而求其次：用内存残片做逐字节对拍，量化到 63.8%。**
把 `dfp45_pure.dumps()` 重建的 940 B 候选拿去和那 1 MB 转储做偏移对齐
（用候选的 12 B 切片在转储里定位，统计 `dump_off - cand_off` 的众数）：
得到 **8 个一致性偏移**（0xb9953 命中 152 次、0xb9950 101 次、0x2c5c1/0x2c655/0x2dfe1/0x2e075
各 51–53 次、0xbd853 43 次、0xbdfa3 25 次），把这些偏移的覆盖做并集：

```
逐字节一致（union）: 600 / 940 = 63.8%
```

随机基线约 0.4%（1/256），所以这 63.8% 说明**就是同一条字符串的多份残片**，不是巧合。
未覆盖的 340 B 集中在两类位置：被后续分配覆写的空洞，以及只在一份残片里出现的数值段。

**这条证据能支持什么、不能支持什么**：
- ✅ 支持：序列化形态（紧凑、无空格、`":"` 分隔）、字段顺序 `FIELD_ORDER`、
  以及 60% 以上的字节布局 —— 与真机一致。
- ❌ 不支持：整串 940 B 逐字节全等。所以对外仍写"**重建 + 64% 字节级对拍**"，
  不写"已逐字节还原"。

**四、新模块 + 自检扩到 9 项**
`scripts/dfp45_pure.py`：`FIELD_ORDER` 固化为结构常量（顺序取自真实明文解析，
非代码书写序），值全部走入参；`dumps/encode/decode` + 自检（940 B / 顺序 / 加解密回环）。
已挂进 `selfcheck.py`（现 9 项全 PASS）。


### 5.17 本地缓存 key 的定性 + 9 份配置明文跨启动逐字节对拍 + tcpio 归属

**一、本地缓存 key：安装级派生，非硬编码（三路证据）。**

| 检查 | 结果 |
|---|---|
| 两次冷启动 ctx 是否一致 | `coldstart_20261029_074208` 与 `_081317` 都是 `3e4fb43f79487c4d5afd0a026a537099` → **2/2 恒定** |
| 二进制里有没有这 16 字节（原样 / rev4 形态 / hex 文本 / 大写） | **都没有** |
| 是否在 horn 配置里 | **不在** |
| 组合派生穷举（12 种材料：salt/salt_hex/idfv/idfv_l/idfv_hex/uuid/a8/a8_raw/localId/appid/三把 key；1–3 元全排列 × 5 种分隔符 × md5/sha1[:16]/sha256[:16]，外加两两 HMAC） | **0 命中** |

结论：它是**运行期派生/下发的安装级密钥**（同安装内恒定、换安装未测），
且只保护**本地配置缓存**、不参与 wire，因此不构成纯算交付的门槛。派生规则标未定证。

**二、9 份配置明文跨启动逐字节相同（9/9）。**
把 `074208` 与 `081317` 两次冷启动抓到的 9 份明文按长度配对逐字节比：

```
lens = [48, 64, 144, 176, 304, 384, 944, 6640, 6704]
相同 9 / 不同 0
```

→ 这批配置体**内部没有任何时间戳/随机量**，是随 build/下发的静态内容；
配合上面"ctx 恒定"，本地缓存加密对同一配置而言是**确定性纯函数**。
（这也解释了为什么两次冷启动的 9 条明文完全可复现。）

**三、`tcpio` 的归属：DNS/NTP 辅助流量，不是 TN。**
默认 hook 的 356 条 `tcpio`（fd 22）全部是 TLV 包头的 DNS/NTP 助手：

```
00 00 00 01 | 00 00 00 2d | 00 00 00 02 00 00 00 08 01 ... | "cn.pool.ntp"
```

28 B 那条是 DNS 查询包装，72 B 那批是 NTP 请求（同长度、只差序号字节）。
→ **TN 私有通道仍未被覆盖**，`tcpio` 这条 hook 只覆盖了这一个辅助 socket，
不能当作"TN 无流量"的证据；TN 仍是明确的观察盲区。

**四、siua 确认卡在登录态。**
`sakguard_dynamic_siua_keys` 解出来只是**事件索引表**（`{"0":10,"1":"230|162|15|138|…"}`），
不含模板或加密结构；没有 siua 请求就没有消费点可对拍。维持"需登录态"。

**五、工具坑（记下来省下一轮）**：`0x1008801a0–0x100880260` 一带是**内联选择器跳转表**
（`ldr w0,#imm; b <dispatch>` + `udf`），线性反汇编会把它解成一串重复的假 `stp`；
用"往回找 `ret`"来定函数起点会落在桩里而不是真函数入口。以后在这种区域要用
`vm_dispatch_map.py` 或 xref 入口发现，不要靠线性扫描。


### 5.18 TN 补盲：竞速探针可见，数据面本次启动未承载（含 fd 复用坑）

用已有 `coldstart_20261029_073659`（默认 hook）离线分析，不需要新采样。

**一、TN 的地址竞速指纹抓到了。**
`connectx` 共 26 条，分布极有特征：

```
t+0.000s → t+0.015s : 12 条，向 12 个不同 IP:443 并发（1–2 ms 一个）
t+8.046s → t+8.048s : 9 条，再来一轮
```

13 个不同的 :443 目标：
`101.50.8.64 / 103.37.152.161 / 103.37.152.162 / 103.63.160.64 / 113.45.201.218 /
119.29.48.215 / 202.90.108.69 / 202.90.110.45 / 202.90.110.8 / 203.76.217.37 /
203.76.217.241 / 203.76.217.243 / 2405:1480:1000:3::20`

这正是 `TNRacingManager` / `TNSmartRouting` / `TNHorseRace` 那套"同时连多个候选地址量 RTT、
留下最快的"行为（类族见 §7）。**这是 TN 在 BSD 层唯一可见的痕迹。**

**二、这些探针不携带 TLS，TN 数据面在本次启动没有承载业务载荷。**
同一次抓包有 **611 条 ssl 事件 / 14 个 SNI**，全部是域名：
`uutix-p0.wxmovie.com`(491)、`report.meituan.com`(36)、`app.uutix.com`(33)、
`data-sdk-uuid-log.d.meituan.net`(8)、`o1.d.meituan.net`(6)、`catdot.dianping.com`(6)、
`fe_perf_crash.dreport.meituan.net`(5)、`p6/m6/s1/m4/bd0.d.meituan.net`、
`portal-portm.meituan.com`、`route-stats.dreport.meituan.net`。

- **没有任何 IP 形态的 SNI**；
- **13 个竞速 IP 与 SNI 集合交集为空** → 这些 connectx 只做了 TCP 握手探测，没发 ClientHello；
- `nw` 的 100 条连接也全是 443 + 域名（含 `uutix-p0.wxmovie.com` 18 次），没有 TN 专属 host。

→ 结论（**该结论已被 §5.19 修正**）：当时仅凭"没有对应 TLS 会话"推断 TN 只做了竞速；
§5.19 挂上 ObjC 生命周期回调后证明**隧道确实就绪**（`postIsTunnelReady` ×2）。
正确的表述是：**TN 的传输不走标准 TLS（所以 TLS 层看不到），它的载荷走
`TNSecureProtocolData` 应用层加密**，与"隧道没建立"是两件事。
这同时回答了"I1..I45 是否走 TN"：至少在这次启动，它没有走 TN
（TN 连正经隧道都没建立）。TN 仍是"可能存在但未被观察"的通道，不能反过来说它不存在。

**三、fd 复用的坑（必须记）**：`sock`/`conn`/`udp` 都是按 **fd 号**关联的，而 fd 会被复用——
同一次抓包里 fd 22 既出现过 `connect(:0/unix)`、又出现过 85 次 DNS 查询的 send，
fd 51/52/53 在 t+0 和 t+8s 指向完全不同的 IP。
**任何"按 fd 把 socket 和 payload 对起来"的分析都是错的**，必须用 (fd, 时间窗) 或
直接按 payload 特征归类。本次分析就是靠时间窗 + IP 集合来定性的。


### 5.19 TN 定案：它是推送订阅通道，不在注册链、不承载 I1..I45

**一、隧道确实在启动期就绪。** 挂 ObjC IMP（`TNTunnel`/`TNTunnelKit`），
`coldstart_20261029_091334` 观察到严格顺序：

```
TNTunnelKit.reportTunnelReadyTime
TNTunnel.startTunnelService
TNTunnelKit.reportTunnelReadyTime
TNTunnel.startSecureService
TNTunnel.postIsTunnelReady      ← 就绪
TNTunnel.postIsTunnelReady      ← 再来一次（双通道：普通 + SharkPush）
```

→ TN 不是"没起来"，它**确实建立了安全通道并宣告 ready**（两次）。

**二、数据面抓到 8 个包，主题一目了然。** `coldstart_20261029_091458`（`uutix_tn_body.js`，
55 s）在 `TNRequestPackage buildEncryptData` 上读到 8 条，`body` 长度全 0、
`shouldEncrypt` 为 nil —— **载荷全部装在 header 里**，形态是 JSON 文本：

| uid | header 长度 | 内容 |
|---|---|---|
| — | 98 ×3 | `{"i":521,"p":2,"u":"0000000000000FB97091ED5D243B2A1E38234E1E4629…"}` 初始化（u = 设备 64 位 uuid） |
| 284 | 431 | `{"r":"2","d":"{\"lo\":\"testl\",\"u\":\"\",\"si\":\"\",\"p\":2,…}"}` |
| 286 | 138 | `{"r":"3","d":"{\"b\":\"horn_multiple\",\"t\":1,\"al\":\"0000…\"}"}` |
| 287 | 136 | `{"r":"4","d":"{\"b\":\"horn_single\",\"t\":1,\"al\":\"0000…\"}"}` |
| 290 | 135 | `{"r":"5","d":"{\"b\":\"logan.push\",\"t\":1,\"al\":\"0000…\"}"}` |
| 294 | 142 | `{"r":"6","d":"{\"b\":\"luban_data_change\",\"t\":1,\"al\":\"0000…\"}"}` |

即：`{"r":"<序号>","d":"<被 JSON 转义的子 payload>"}`，子 payload 里 `b` 是业务主题、
`t` 是类型、`al` 是一串 0 占位。

**主题全是推送类**：`horn_multiple` / `horn_single`（配置下发）、`logan.push`（日志推送）、
`luban_data_change`（数据变更）。这正是 `TNSharkPushTunnel` 的用途。

**三、结论（回答用户优先级第 5 项）**：
**TN = 美团自研的推送/长连接订阅通道（SharkPush），不是业务请求通道。**
它订阅配置与日志推送，**不在设备注册链路上，也不承载 I1..I45 指纹上报**。
配合 §5.18（13 个 IP:443 只做竞速、无 TLS ClientHello）与 §5.14（启动期 9 条 CBC 全是
配置缓存加密）三条独立证据，"I1..I45 走 TN"这个可能性可以排除。

**四、hook 覆盖的坑**：脚本 load 时只有 5/10 个目标解析成功
（`TNTunnel.startTunnelService/startSecureService/postIsTunnelReady/connect`、
`TNTunnelKit.reportTunnelReadyTime`），`TNTunnelKit.sendData:header:flag:info:`、
`TNConnectionManager.startRacingTask`、`TNTunnel.sendHttpRequest:` 等都没挂上——
原因是**类尚未 realize**，`class_getInstanceMethod` 拿不到。要挂这些必须在
`t=10s` 之后做延迟 sweep，不要在脚本加载期一次性挂完。


### 5.20 mtgsig 生产者模块定位（MTG SDK 骨架）+ a5/a9 的第四轮否证

**一、MTG 采集框架的 C++ 类型全部在二进制里，骨架清楚了。**
`strings` 里直接能看到 typeinfo 名字（说明这些类是真实编译进去的 C++ 类型）：

```
mtg::collect::BioHandler        mtg::collect::IHandler
mtg::collect::DeviceInfoHandler mtg::collect::DFPHandler
mtg::collect::FamaHandler       mtg::collect::SIUAHandler
mtg::collect::XidHandler
mtg::detect::PhoneEnv           mtg::detect::ProcessEnv
```

外加 mtgsig 的 v2 服务端接口（本 build 里只是字符串，抓包中**从未被调用**）：

```
/mtgsig/v2/ext_api/page_data
/mtgsig/v2/ext_api/%@/info
/mtgsig/v2/ext_api/%@/verify
```

→ 字段归属的**推断**（标注为推断，未证）：`a7` ← `XidHandler`（我们已证 a7 = XID，自洽）、
`a9`(54 B) ← `SIUAHandler`、`a5`(234 B) ← `DFP/Bio/DeviceInfo` 之一。
这条推断的可证伪点是 handler 虚函数表，下面是卡点。

**二、typeinfo 结构定位到了，但 vtable 反查失败（工具缺口）。**

| 类型 | typeinfo 名串 VA | typeinfo 结构 VA |
|---|---|---|
| `mtg::collect::XidHandler` | `0x1017464d0` | `0x101c9f958` |
| `mtg::collect::SIUAHandler` | `0x101744680` | `0x101c9f6e8` |
| `mtg::collect::DFPHandler` | `0x101707110` | `0x101c94198` |

按 Itanium ABI，vtable 的 `[-8]` 槽应指向 typeinfo；但在 data 段按 8 字节槽扫指针**找不到**
任何指向这些 typeinfo 的引用。原因大概率是：vtable 里的该槽是 **bind/weak 重定位**而不是
rebase，或者 chained fixup 的编码形态被我们的 `norm()` 处理错
（同类问题在 §5.11 的 `__cfstring` 字符指针上已经踩过一次）。
→ **下一步需要写一个完整的 chained-fixup 解码器**（DYLD_CHAINED_PTR_64/_ARM64E 两种格式，
含 bind 表），否则 vtable→虚函数这条路走不通。

**三、a5/a9 第四轮否证（都是负结果，记下来避免重复）。**

| 假设 | 结果 |
|---|---|
| zlib / raw-deflate / gzip / bz2 / lzma 压缩 | 全部解不开 |
| protobuf wire format（完整解析到末尾） | a5 消费 4 B 就断、a9 消费 1 B 就断 → 不是 protobuf |
| ASCII / 自定义字母表文本 | 两者都含 ≥0x80 字节，不是文本 |
| 长度前缀（u8/u16/u32，BE/LE） | 无自洽前缀 |
| AES ECB/CBC/CFB/OFB/CTR × 8 把候选 key（§5.14 的 8 把） | 全不中（早前轮已做） |

a5=234 B、a9=54 B，都不是 16 的倍数 → 不是标准分组密码直出的密文。
在没有生成函数、也没有第二样本的情况下，这两块目前**无法推进**。

**四、mtgsig 的样本稀缺性量化（这是硬约束）。**
54 次 coldstart 抓包 + 4 份 flows_full 全量扫描：**mtgsig 只出现 1 次**，
且 `fe_perf_crash.dreport.meituan.net` 下**唯一被调用过的端点就是 `/perf/crash`**。
→ mtgsig 只在崩溃上报路径产生。要第二样本只能靠真实崩溃（破坏性，不做）。
所以 a2/a5/a9 的单变量差分在当前范围内**不可达**，这一项应从"待办"降级为"受样本约束阻塞"。

**五、`mtgsig` 字面量的消费点不是生产者。**
`0x10011f6f4` 处用 `[NSString stringWithFormat:<fmt>, "mtgsig"]` 拼出头部名，
然后传给 `checkAuthAndExcute:functionDesc:paramBlock:statusBlock:`（4 参鉴权执行器，
sel VA 0x101f46740）——这处是**鉴权门**，不是签名生成。


### 5.21 chained-fixup 解码器落地 —— 同时解锁 vtable 与 I 键名表两条线

**一、解码器（`scripts/chained_fixups.py`，自检 PASS）**
这个二进制用的是 `LC_DYLD_CHAINED_FIXUPS`：

```
fixups_version=0  imports_format=1(DYLD_CHAINED_IMPORT)  symbols_format=0(未压缩)
imports_count=2644
带链段：__DATA_CONST(seg2, 75 页)  __DATA(seg3, 164 页)   page_size=0x4000
pointer_format=6  → DYLD_CHAINED_PTR_64_OFFSET（target 是相对 base 的 vm offset）
```

解出来 **318,692 个槽位**（271,900 rebase + 46,792 bind）。自检两项：
`__objc_selrefs` 前 200 槽 **200/200** 解析到可读选择器名；
`__DATA_CONST.__cfstring` 前若干项正确解出（"App 进入后台"、"App 进入前台"、"%@]用户轨迹：%@"…）。

**顺带纠正一个我写反的判定**：CFString 的编码位是 `flags & 0x10 → UTF-16`
（0x7d0 是 UTF-16、0x7c8 是 8-bit）。之前把 0x10 当成 8-bit，导致中文串全乱码。

**二、解锁 A：MTG handler 的 C++ vtable 全拿到了。**
Itanium ABI 下 typeinfo 结构 = `[vptr][name_ptr]`，所以 typeinfo 起点是 name 槽**减 8**
（上一轮我少减了 8，所以扫不到引用）。用解码器找"引用该 typeinfo 的槽"：

| handler | typeinfo | vtable 槽 | 前两个虚函数 |
|---|---|---|---|
| `mtg::collect::XidHandler` | `0x101c9f950` | `0x101c9f8f8` | `0x10096c304` / `0x10096cc68` |
| `mtg::collect::SIUAHandler` | `0x101c9f6e0` | `0x101c9f688` | `0x10095cef8` / `0x10095e5d4` |
| `mtg::collect::DFPHandler` | `0x101c94190` | `0x101c94178` | `0x100863018` / `0x1008633f0` |

→ a5/a9 的生成器现在有**具体函数地址**了（下一步直接反汇编这三个入口）。

**三、解锁 B：I1..I45 的构造函数找到了，而且顺序问题定案。**
45 个键在二进制里是 **45 个 CFString 字面量**（`0x101d15288 .. 0x101d15808`，32 B 间隔），
代码在 `0x10049a160` 这个函数里把它们逐个装进栈数组（首个引用 `0x10049a1b8`）。
写了个小符号执行把这个栈数组的装配顺序还原出来：

```
源码顺序 = I1, I2, I3, …, I44   （升序）
线上 JSON 顺序 = I17, I36, I23, I42, I10, … （无序）
```

→ **载荷的键顺序来自 NSDictionary 的枚举顺序，不是代码书写顺序。**
这是一个重要的定性：`FIELD_ORDER` 常量不能从代码推出来，只能靠"同一 key 集合的 CF 哈希序稳定"，
而 CF 的字符串哈希**不随进程随机化**。加上内存残片（另一次启动）在 8 个偏移上与候选一致，
等于**同一顺序已有 2 次独立观测**（§5.16 + 本次），顺序稳定性证据从 1 个样本升到 2 个。

**四、一个此前误判的缺口现在解释清楚了。**
`generateLocalXID` 用的那几个 CFString（`0x10200b2e0` 格式串、`0x10200b0a0` a8 存储键）
**解不出来不是我解码器的错**：它们的字符指针指向 `0x1020413ff` 一带，
而 `__DATA` 的 filesize 只有 `0x290000`（文件映射到 `0x102020000` 就结束），
目标落在 **bss 尾部** → 这批字面量的字符数据**根本不在这份文件里**。
所以 `%lX` 和存储键名只能继续按"形态推定"，标注为文件内容缺失（不是工具缺陷）。


### 5.22 MTG handler 全是分发桩 —— 解桩拿到真函数，且它们不加密

**一、六个 vtable 入口都不是函数体，是 OLLVM 选择器跳转桩。**
形态固定：

```
stp  x0,x30,[sp,#-0x10] ; stp x0,x30,[sp,#-0x50]
mov  x0, #<idx>                        ; 或 ldr w0,[pc,#..] 取字面索引
b    <next>
udf  #..                               ; 跳过
<next>: bl 0x1008559f0                 ; 共享分发器
udf  #<off0> udf #<off1> ...           ; 内联跳转表（4 B 一项）
```

分发器 `0x1008559f0` 的语义（已核到指令级）：

```
ldr w0,[x30,w0,uxtw #2]   ; 读 u32( x30 + idx*4 )   ← x30 = bl 的返回地址
add x30,x30,w0,uxtw
ret                       ; 跳到 x30 + off
```

所以 **target = (bl_addr+4) + u32((bl_addr+4) + idx*4)**。
注意基址是**返回地址**，不是表地址——我第一次手算用表地址做基址，算出了函数中间的假入口。

**二、固化成工具 `scripts/vm_dispatch_resolve.py`**（库 + CLI），解出 5/6：

| vtable 入口 | 真函数 | idx | 跳转表 |
|---|---|---|---|
| `0x10096c304` (Xid) | **`0x10096cae8`** | 22 | `0x10096c388` |
| `0x10095cef8` (SIUA0) | **`0x10095d31c`** | 6 | `0x10095cf48` |
| `0x10095e5d4` (SIUA1) | **`0x10095e724`** | 2 | `0x10095e610` |
| `0x100863018` (DFP0) | **`0x1008632e8`** | 7 | `0x100863064` |
| `0x1008633f0` (DFP1) | **`0x100863514`** | 2 | `0x100863428` |
| `0x10096cc68` (Xid1) | 未解 | — | 前 48 条内没有分发器调用，形态待查 |

**验收方法（避免再报假地址）**：真函数入口必须是完整序言
（`stp x28,x27,[sp,#-0x60]!` / `stp x29,x30` 之类的多寄存器保存）。上面五个地址全部满足，
而我先前算出的 `0x10096cb40` 落在函数中间（第一条就是 `bl 0x1008564e8`，没有序言）→ 已作废。

**三、五个真函数体里没有任何加密调用。** 各扫 300 条指令，统计 BL：

| handler | 主要被调 | 加密调用 |
|---|---|---|
| Xid0 | `0x1015ef7b0`×3、`0x1015ef7bc`×3、str-decrypt×2 | **无** |
| SIUA0 | str-decrypt×8、`0x100857f28`×3、`0x1008578c4`×3 | **无** |
| SIUA1 | `0x1015ef7b0`×2、`0x1015f0b54`×2 | **无** |
| DFP0 | str-decrypt×3、`0x100862734`（又一个分发桩） | **无** |
| DFP1 | `0x1015ef7b0`×1 | **无** |

其中两个关键小函数读懂了：
- `0x1008578c4` 是**链表追加**（`str x1,[x9]; str x9,[x1,#8]`）；
- `0x100857f28` / `0x1008580dc` 都是 `malloc(0x40)` + `memset(0,0x40)` → **64 字节定长记录**。

→ 结论：**这些 handler 只负责"采集并挂链表"，a5(234B)/a9(54B) 的加密发生在更外层
（mtg 的序列化/签名装配层），不在这里**。所以"从 handler 找加密"这条路到此为止，
下一跳应该是消费这些 64B 记录链表的那一层。

**四、I1..I45 构造函数（`0x10049a160`）只是纯字典装配。**
全函数只有 18 个 BL：6 个 `objc_msgSend`、5 个 `objc_retain`、4 个 `objc_release`、
2 个 `objc_retain2`、1 个 `___stack_chk_fail`，**没有任何取值计算**。
→ 45 个值是从调用方传进来的（`dictionaryWithObjects:forKeys:count:` 那一类），
来源表要在**它的调用方**里找，不在本函数内。


### 5.23 I1..I45 的装配主体锁定：SAKWindFingerprintGenerator

**一、纠正上一条的说法。** §5.21/§5.16 把 `0x10049a160` 当成一个独立的"构造函数"，
实际它**是 `n6FlSj8h:`（0x10049a028）方法体内部的一段**——所以它的 BL 调用者才是 0
（不是没人调，而是它根本不是函数入口）。位置关系：

```
SAKWindFingerprintGenerator
  0x100499188  init
  0x10049925c  requestSyncCorpse        ← 调用 n6FlSj8h:
  0x1004993d8  d5fB4mkd:
  0x1004995a8  requestCorpse:           ← 调用 n6FlSj8h:
  0x10049990c  y64bGjEh
  0x10049a028  n6FlSj8h:                ← 45 键装配在这里（含 0x10049a160 段）
  0x10049a76c  f4c1eTfh
```

**二、调用方定位到了。** 用 chained-fixup 解码器找到 `n6FlSj8h:` 的 selref 槽
（`0x101f628d0`），再扫代码里的 `ADRP+LDR` 引用，命中两处：

```
0x100499358  → 在 requestSyncCorpse 内
0x1004997d0  → 在 requestCorpse: 内
```

即：**`requestSyncCorpse` / `requestCorpse:` → `[self n6FlSj8h:<corpse>]` → 装配 45 字段**。

**三、装配层不做加密。** `n6FlSj8h:` 的入口逻辑是
`objc_msgSend(x2 → 某 sel)`、取一个 shared 对象、检查一个哨兵全局
（`[0x10202f4f0]` 与 -1 比较）、然后 `enumerate...UsingBlock:` 配一个 block
（block 体在 `0x10049a674`）。扫 `n6FlSj8h:`、`requestSyncCorpse`、`requestCorpse:`
三者的 BL，**AES-CBC/AES 块/密钥扩展调用数都是 0**：

| 方法 | BL 总数 | 加密调用 |
|---|---|---|
| `n6FlSj8h:` | 18 | **0** |
| `requestSyncCorpse` | 21 | **0** |
| `requestCorpse:` | 34 | **0** |

→ 结论：**I1..I45 是明文装配完成后交给外层加密的**，与 `fingerprint_json_sample.json`
的注记"经 NativeBridge op=2 aesKey 加密"以及我们实测"940 B 明文 → AES-128-CBC(key=34281a9dw2i701d4)"
完全自洽。也就是说：**加密点不在这个类里，而在 NativeBridge op=2 的出口**（§5.12 已证
该载荷不在任何 HTTP body 里）。

**四、附带线索**：这个类有 5 个混淆 ivar（`_i8uQdanO/_z1s3glzL/_y7syzDFK/_d9dgpONm/_u8VzGlTh`），
与 I 键名表附近那串混淆 C 字符串（`i8uQdanO`、`z1s3glzL`、`T@"NSObject<OS_dispatch_queue>",...,V_i8uQdanO`）
完全对得上 → 这几个槽就是会被带进载荷的"混淆字段"。


### 5.24 op2 调用图可解但不可盲信：假边与真边要分开验

**一、先把图解析成静态 VA。** `op2_callgraph.json` 有两组（3166/271 与 6359/290 events/nodes），
`base=0x100e54000` 是 UUTIX 的**运行期装载基址**，所以

```
UUTIX+0xNN            → 静态 VA = 0x100000000 + 0xNN
绝对运行期地址 0x10…  → 静态 VA = 0x100000000 + (addr - 0x100e54000)
libXXX+0xNN           → 其它模块，与本议题无关
```

解析后：290 条边、197 条 UUTIX→UUTIX、183 个唯一 src。

**二、真边（可用）**：`UUTIX+0x85526c > UUTIX+0x854a5c`。
这条和我们早前反汇编 CBC 驱动时看到的完全对应——
`0x10085526c` 就是驱动内部循环里那句 `bl 0x100854a5c`（AES 单块）。
→ 说明**在 op2 的这段 trace 窗口内，AES-CBC 驱动确实执行过**。
（配合 §5.12 的"载荷不在任何 HTTP body"与 §5.23 的"装配层不加密"，
I1..I45 走 op2 → AES-CBC 这个链路在行为层面是一致的。）

**三、假边（不能用）**：`UUTIX+0x960048 > 0x1008551bc` 与 `> 0x10085451c`。
我先以为 0x100960048 就是"既做密钥扩展又做 CBC 的加密包装"，反汇编一看：

```
0x100960048  blr x9
0x10096004c  ldp x3,x4,[x29,#0x10] ; ldr x9,[x29,#0x20] ; mov sp,x9
0x10096005c  ldp x29,x30,[x29]
0x100960060  adr x5,#0x100960070 ; add x5,x5,x4,lsl #3 ; br x5
0x100960070  b 0x100960170
0x100960078  str x0,[x3] / 0x100960080 stp x0,x1,[x3] / 0x1009600b0 st4…
```

这是 **`va_arg` 返回值编组桩**（间接调用后按类型跳到 `str/stp/st3/st4` 那一串 store），
不是函数入口，也不做加密。所以这条边是**调用图按"返回地址"归属产生的伪边**：
Stalker 记录的 caller PC 是 bl 的返回地址，落在共享的 va_arg 桩里，就被误记成了一个"调用者"。

**四、方法结论（写进规范，避免下轮再踩）**：
1. 图里的 `src` 是**返回地址**，不是函数入口——不能用"往回找序言"的方式验证；
   正确做法是看 `src-4` 处是否是一条 `bl/blr`（真调用点），若落在 va_arg/跳转表桩里则是伪边。
2. 同一个 src 一次性出现 20 个 callee（本例如 0x960048 带 20 个）是强烈伪边信号——
   真实函数很少在一条返回地址上对应 20 个不同被调。
3. 需要"谁调了加密函数"这类结论时，静态 `BL` 扫描比调用图可靠：
   `0x1008551bc` 的**唯一 BL 调用者**是 `0x10088025c`（§5.14 那个
   `memset(ctx,0,0xf4)` + 密钥扩展 + CBC 的包装），这条早就定死了。


### 5.25 a5/a9 键表不在二进制里 + 纠正"corpse 由调用方传入"

**一、mtgsig 的 `a0..a10` 键不是连续字面量（负结果）。**
按 I 键名表那次成功的路子试了所有连续形态：

```
模式（NUL 结尾的连续键名）: a0|a1, a1|a2, a5|a6, a9|a10, a10  → 全部 0 处
```

`mtgsig` 字面量本身有三处（0x1980816 / 0x1aaf686 / 0x1b56d62，后两处是 ivar 名 `_mtgsig`
与 selector 表），但**键名表不存在**。→ 这 12 个键是 C++ 层运行期拼出来的
（`"a" + n` 之类），静态"找键表再扫 ADRP"这条路对 a5/a9 **走不通**，
需要换"从 mtgsig 序列化器的写出点反推"或纯运行期手段。

**二、纠正：`requestCorpse:` 收的是完成块，不是数据字典。**
上一轮我写"`n6FlSj8h:` 的值来自调用方传进来的 corpse 字典"，不对。看调用点反汇编
（`0x1008fe778`）：

```
x0 = [SAKGuardDeviceFingerprint sharedInstance]
x1 = sel "requestCorpse:"          (selref 0x101f6d390)
x2 = 0x101c9ad40                   ← 第三个参数
bl objc_msgSend
strb w9(=1), [0x1020412a8]         ← 置"已请求"标记位
```

而 `0x101c9ad40` 是一个 **`__NSConcreteGlobalBlock`**：

```
+0  isa       = bind → __NSConcreteGlobalBlock
+8  flags     = 0x50000000
+16 invoke    = 0x1008fe7c0   ← 该地址是一串裸 ret
+24 descriptor= 0x101c9ad20
```

`invoke` 指向裸 `ret` ⇒ 这是一个**空完成块**（`^{}`）。
所以 corpse 数据**不是调用方给的**，是 `SAKWindFingerprintGenerator` 内部产生的。

**三、由此定下 45 字段的值来源结构**：
生成器自己的 15 个 ivar（`_pushToken/_magicNumber/_channel/_dpID/_business/
_fingerVersion/_platform/_lastLocation/_lastCorpse` + 5 个混淆槽
`_i8uQdanO/_z1s3glzL/_y7syzDFK/_d9dgpONm/_u8VzGlTh`）
\+ `mtg::collect::*` 那批 handler（§5.22：只采集不加密）
\+ 环境 API。**没有任何"外部传入的大字典"**。

**四、`requestCorpse:` / `requestSyncCorpse` 的调用点（供后续追链）**：

| 方法 | 调用点 |
|---|---|
| `requestCorpse:` | `0x1008e424c`、`0x1008fe778`、`0x10091f4cc` |
| `requestSyncCorpse` | `0x1008e429c` |


**五、45 字段的键名是"重命名"出来的，映射表在运行期。**
把 `n6FlSj8h:` 那个 enumerate 回调 block（`0x10049a674`）读完：

```
x22 = key（retain）   x19 = value（retain）
x21 = [<全局对象 @0x10202f4e8> objectForKeyedSubscript:x22]     ; sel 0x101f64200
if (x21)  [x20->0x20 setObject:x19 forKeyedSubscript:x21]       ; sel 0x101f7d0c0
```

两个选择器解析确认：**`objectForKeyedSubscript:`** 与 **`setObject:forKeyedSubscript:`**。
即：把输入字典（corpse）逐项枚举，用一张**全局映射表**把原来的键换成 `Ixx`，再写进输出字典。

- 映射表是 `__DATA` 里的运行期全局（`0x10202f4e8`，落在 bss，文件里读不到）；
- 因此 **I 键名与线上顺序都是这张运行期表的属性**，不是代码里写死的——
  这正好解释了 §5.21 的"源码序 I1..I45 vs 线上哈希序"：代码只是把表项装进数组，
  真正的键名/顺序由这张表 + NSDictionary 枚举决定。


### 5.26 a5/a9 继续负结果 + 统一纯算 CLI 落地

**一、a5/a9 的"头部偏移"假设也否掉了。**
新假设：a5(234B)/a9(54B) 可能是"若干字节头部 + 标准分组密文"——因为
`234-10=224=14 块`、`54-6=48=3 块` 都成立。于是穷举 `hlen=0..32`（取使剩余长度为 16 倍数的）
× 6 把 key（xid/dfp/k3/a8 前 16/rev4(a8)/md5(salt)）× 3 个 IV（固定/零/salt），
判据为解出可打印率 >0.75：**0 命中**。这把"偏移密文"这一类也关掉了。

**二、mtgsig 键名"不在二进制"再确认。**
按 JSON 形态搜 `"a0"`、`\"a0\"`、`"a5"`、`"a7"`、`"x0"` → 全部 0 处；
`a0 `/`a9 ` 的几处命中经上下文核对**都在指令字节里**
（例如 `...ü )a0 ð...` 是 `ldp/adrp` 的编码，不是字符串），
0x1c12dc1 那处是一张 4 字节偏移表。→ 与 §5.25 一致：**12 个键是运行期拼的**。

**三、mtgsig 消费区（0x10011f5xx）是 thunk 密集区。**
想从 `0x10011f6f4`（`stringWithFormat:("mtgsig")` 那处）往回定函数入口，
扫到的"起点"是一串 `mov w2,#0x18; b …` 的小 thunk，不是真函数体——
和 §5.24 记的"回找 ret 会落在桩里"是同一个坑。这一带要定入口需要 xref 而非线性扫描。

**四、统一纯算 CLI（`scripts/uutix_client.py`）。**
把已闭合的四条链收成一个工具，全部离线：

```
xid  --a8 <56hex> [--ts N]              → XID
fpstr --fields <json> [--ver 6.5.6]     → dfp_<ver>_<b64>
fp45  --fields <json>                   → base64 上传体
fp45-raw --body <b64>                   → 解出的 JSON
register --idfv/--local-id/--session-id/--request-id --idtype 4|1 → 可直接发送的 HTTP 报文
verify                                  → 四条链全部离线对拍
```

`verify` 实测 **12/12**：XID 6/6、指纹串 9/9（序列化/长度 2550/解码回环）、I1..I45 3/3。
`xid --a8 dad795e2…b8c8572 --ts 1793192244` 的输出与抓到的 `mtgsig.a7`
**逐字符相同**（`p2Pa7N6RpYCDLLeIIZne/…Frhco=`），即 CLI 直接复现了真机该字段。


### 5.27 `mtgsig` 字面量的真相：CIPPrivacy 参数过滤，不是签名路径

**一、换了定位方法：按方法 IMP 区间反查（新工具 `scripts/objc_owner.py`）。**
线性"往回找 ret"在 thunk 密集区不可靠（§5.24/§5.26 都踩过）。改成对
`objc_meta.json` 的 5.7 万个方法 IMP 排序后二分：取最大的 `IMP <= 目标` 即所属方法；
再加一步**序言检查**（首条是否为 `stp x29,x30 / stp x20,x19 / sub sp,sp,…`）区分
"函数入口"与"函数中间"。

实测两种方法的分歧：

| 地址 | 线性回扫给的"起点" | 二分+序言给的结果 |
|---|---|---|
| `0x10011f6f4` | `0x10011f530`（一串小 thunk） | 属于 `CIPURLParameterChecker.cxx_destruct` 之后的静态函数，**不是入口**（首条 `adrp`） |
| 真入口 | —— | **`0x10011f574`**（首条 `stp x22,x21,[sp,#-0x30]!`，判为入口） |

**二、六个 `mtgsig` 引用全在同一个静态函数里，而那个函数是隐私检查器。**
`0x10011f6f4 / …f948 / …faf0 / …fc60 / …fdc0 / …ff34` 全部落在
`0x10011f574` 这个函数体内。它的调用画像：

```
objc_msgSend × 23   objc_release × 25   objc_retain × 14
其它只有 3 个运行时小函数（0x1015f0e78 / 0x1015f0e84 / 0x1015f0c80）
加密调用 0，序列化调用 0
```

配合类名 `CIPURLParameterChecker` 与相邻字面量（`CIPPrivacy forbid request`、
`url_preset_config`、`notCheckURLs`）——这就是 **CIPPrivacy 的 URL 参数检查器**。
它把 `"mtgsig"` 当作**参数名**（需要过滤/上报的键）在用。

→ 结论：**二进制里唯一引用 `mtgsig` 字面量的代码是隐私过滤器，不是签名生成/装配**。
所以"顺着这个字面量找生成器"这条路是死的。这也解释了为什么
`a0..a10` 键名一个都不在文件里（§5.25/§5.26）：真正的 mtgsig 装配在 MTG 的 C++ 层，
键是运行期拼的，且不经过这个 ObjC 字面量。

**三、这条对后续的约束**：要找 a5/a9，只剩两条路——
① MTG C++ 层的序列化器（要靠 xref/虚表，而不是字符串）；
② 运行期样本（受 `/perf/crash` 约束）。


### 5.28 `authorization` 头的两条线索都不是它 —— 以及一个一键定位工具

**一、小写 `authorization`（22 处）里唯一"独立字面量"是 SAKGuard 的域判断字段。**
`0x19fccd1`（前后是 `expiretime` / `Test`）被两处代码引用：`0x100be5074`、`0x100be512c`，
都落在 `TTUploadFileInputParameter.cxx_destruct` 之后的静态函数 **`0x100be5034`** 里。
反汇编显示：

```
x0 = NSString 类；x1 = sel stringWithUTF8String:（已解）；x2 = "authorization" 字面量
→ [NSString stringWithUTF8String:"authorization"]
随后 x0 = classref SAKDomainPredicate、sel isOptional
```

即这是给 `SAKDomainPredicate` 用的**字段/域名字**，不是 HTTP 头。

**二、大写 `Authorization`（80 处）里唯一网络语境的那处是 AFNetworking 的常量表。**
`0x1972dad` 的上下文是：

```
User-Agent | HEAD | DELETE | %@:%@ | Basic %@ | Authorization | Token token="%@"
```

`Basic %@` 与 `Token token="%@"` 是 AFNetworking
`setAuthorizationHeaderFieldWithUsername:password:` / `...WithToken:` 的原样实现
（这两个方法在 objc_meta 里也有）。而且该字面量**没有 ADRP+ADD 引用**，是被数据表引用的。

**三、结论**：抓包里 `app.uutix.com` 请求上那个 **32 hex 的 `authorization`（每请求唯一）
既不来自 SAKGuard 域判断、也不来自 AFNetworking 的 Basic/Token**。
它和 mtgsig 属于同一类问题：**名字是运行期构造 / 配置驱动，不在文件里**。
（同请求上的 `key`(8 字符) 与 `date` 一起出现，形态更像 MApi 的请求签名三件套。）

**四、新增一键定位工具 `scripts/literal_xref.py`。**
这套"字面量 → ADRP+ADD 引用 → 所属方法（二分 IMP + 序言判定）"的流程本项目已经手做了五次，
现在固化：

```
python literal_xref.py authorization              # 只取独立字面量（后面紧跟 NUL）
python literal_xref.py --off 0x1972dad --ctx 6    # 指定偏移并打印引用点上下文
```

输出示例（本次实测）：`Authorization @0x101972dad → 无 ADRP+ADD 引用（数据表引用）`；
`authorization @0x1019fccd1 → ref 0x100be5074 / 0x100be512c，归属 TTUploadFileInputParameter 之后的静态函数`。


### 5.29 采样成功：拿到 corpse 原字典，反推出 45 字段来源表（45/45）

**一、装配在启动期就跑（修正 §5.16 的措辞）。**
`hooks/uutix_i45_map.js` 挂 `n6FlSj8h:`(0x10049a028)，冷启动 40 s 内它被调 **16 次**，
每次入参都是一份 **1379–1381 字符的 corpse 字典**（plist 描述形态）：

```
{ app_dection = "AA=="; app_version = "1.6.6"; batteryLevel = 100;
  batteryState = "Fully Charged"; bootTime = 1792928928; brand = Apple;
  business = unknown; cell = "[{}]"; ch = AppStore; ... uuid = 0000...; wifimac = "[]"; }
```

→ 之前 §5.16 说"I1..I45 不在启动路径上"要**精确化**：
**装配在启动期反复发生（16 次），但上传不在启动期**。这也解释了为什么抓不到上传——
载荷是随时准备好的，发不发取决于上报时机。

**二、corpse 字典 = 44 个键，全部捕获。**
`app_dection / app_version / batteryLevel / batteryState / bootTime / brand / business /
cell / ch / coreFileCreateTime / coreFileModifyTime / cpuCore / cpuStyle / cpuUsage / dm /
dpid / dtk_token / dylibs / finger_version / firstlaunchtime / idfa / idfv / installtime /
local_time / location / locstatus / magic / memory / mno / net / os / phonename /
phonenameInFile / root / sc / scBrightness / simstate / source / storage / systemVolume /
utm_medium / uuid / wifiip / wifimac`

**三、反推 45 个 I 字段的来源（值匹配 + 类型/后缀推断），覆盖 45/45：**

| 类别 | 数量 | 说明 |
|---|---|---|
| 精确（值唯一相同） | **27** | 如 `I20←idfv`、`I40←uuid`、`I8←dm`、`I10←os`、`I32←ch`、`I4←net`、`I7←batteryLevel`、`I9←batteryState`、`I12←sc`、`I26←source`、`I29←app_version`、`I30←finger_version`、`I31←magic`、`I37←installtime`、`I38←brand`、`I43←cpuCore`、`I45←cpuStyle` … |
| 推断（跨运行会变） | **7** | `I23←storage`（@后缀同，@前是磁盘剩余）、`I41←memory`（@后缀同）、`I14←bootTime`（差 2 s）、`I33←dylibs`（仅尾随换行差异）、`I39←local_time`（13 位毫秒戳）、`I42←scBrightness`（[0,1] 浮点）、`I44←cpuUsage`（90+ 浮点） |
| 同值歧义（需运行期映射表） | **11** | 5 个值都是 `unknown`（business/dpid/dtk_token/location/phonenameInFile）↔ `I17/I36/I2/I27/I28`；4 个值都是 `0`（locstatus/root/simstate/systemVolume）↔ `I3/I13/I21/I22`；2 个 `1969-12-31 16:00:00`（coreFileCreateTime/ModifyTime）↔ `I34/I35` |

完整表落盘：`artifacts/i45_source_table.json`；原始 corpse 样本：`artifacts/i45_corpse_mapping.json`。
→ **这一步把 I1..I45 从"45 个不透明数字"变成了"45 个有名有姓的设备/环境字段"**，
其中身份证（idfv/uuid/dm/os）与时变量（时间戳/CPU/内存/磁盘）分开得清清楚楚。

**四、一个需要更正的读法（本轮未定论）**：
我在脚本 load 期（App resume 之前）读了全局 `0x10202f4e8` 与 `0x10202f4f0`，两个都是 **null**。
但块里确实用 `[该全局 objectForKeyedSubscript:key]` 做键映射——说明这张表是**懒初始化**的，
t=0 读到 null 只说明"还没建"，不能推翻 §5.25 的结论。
→ 要在 `t>10s` 再读一次才能拿到内容。


### 5.30 拿到运行期键映射表 → I1..I45 来源表 **45/45 全精确（双射）**

**一、确认映射表是懒初始化，并在 t=15s 抓到。**
同一个 hook（`hooks/uutix_i45_map2.js`）在 t=0 / t=15s / t=22s 各读一次全局 `0x10202f4e8`：

| 时刻 | `0x10202f4e8` | `0x10202f4f0` |
|---|---|---|
| t=0（resume 前） | `0x0` | `0x0` |
| t=15s | `0x1060be800` | `0xffff…ffff`（-1 哨兵） |
| t=22s | `0x1060be800` | 同上 |

→ 证实 §5.29 的判断：**懒初始化**，t=0 读到 null 不代表不存在。
顺带验证了代码里 `cmn x8,#1` 那个判断——`0x10202f4f0` 就是 `-1` 哨兵。

**二、映射表 dump 出来是干净的双射。**
对 `0x1060be800` 调 `description` 得到 899 字符：

```
{ "app_dection" = I5; "app_version" = I29; batteryLevel = I7; batteryState = I9;
  bootTime = I14; brand = I38; business = I27; cell = I11; ... wifimac = I15; }
```

解析结果：**45 条，无重复指向、无遗漏 I**，且与 corpse 字典的键集合**完全相等**（双向差集都是空）。
小坑：我上一轮数成 44 键，是因为漏了 `gyro`——它的值是**多行数组** `gyro = ( );`，单行正则抓不到。

**三、来源表定稿（45/45 精确，不再是值匹配推断）。**
`I1←utm_medium, I2←dtk_token, I3←root, I4←net, I5←app_dection, I6←mno, I7←batteryLevel,
I8←dm, I9←batteryState, I10←os, I11←cell, I12←sc, I13←systemVolume, I14←bootTime,
I15←wifimac, I16←gyro, I17←location, I18←idfa, I19←firstlaunchtime, I20←idfv,
I21←locstatus, I22←simstate, I23←storage, I24←phonename, I25←wifiip, I26←source,
I27←business, I28←dpid, I29←app_version, I30←finger_version, I31←magic, I32←ch,
I33←dylibs, I34←coreFileCreateTime, I35←coreFileModifyTime, I36←phonenameInFile,
I37←installtime, I38←brand, I39←local_time, I40←uuid, I41←memory, I42←scBrightness,
I43←cpuCore, I44←cpuUsage, I45←cpuStyle`

上一轮那 7 条"推断"**全部命中**（storage/memory/bootTime/dylibs/local_time/scBrightness/cpuUsage），
11 组同值歧义也全部定死（例如 `dtk_token→I2`、`root→I3`、`location→I17`、
`phonenameInFile→I36`、`coreFileCreateTime→I34`）。
另外纠正一处：`I16` 不是 wifimac，是 **`gyro`**（两者值都是 `[]` 才撞在一起）。

落盘：`artifacts/i45_keymap_runtime.json`（映射表本体）、
`artifacts/i45_source_table_final.json`（I → corpse 键 → 本次样本值，含 bijection 断言）。

**四、一个硬约束（用一次崩溃换来的）**：`SIUA0`(0x10095d31c) **不能挂**。
第一次在 spawn 期直挂 → t=5s 进程消失；第二次改成 t=15s 延迟挂 → 撑到 t=26s，
`SIUA0` 一被调用（x0=0x6）进程就在 t=32s 消失。两次都是它。
→ 结论：MTG 的 C++ handler 里 SIUA0 属"挂即死"，后续要么完全不挂它，
要么只用 Stalker 的浅层采样，不要 Interceptor.attach。


### 5.31 I1..I45 构造器落地（`dfp45_builder.py`），自检扩到 10 项

**一、链路成型。** 新模块 `scripts/dfp45_builder.py` 把四环串起来：

```
corpse 字典（45 键，plist-description）
  → 键重命名（artifacts/i45_keymap_runtime.json，45 条双射）
  → {"I1":…,"I45":…}
  → 紧凑 JSON（ensure_ascii=False, separators=(",",":"))，按 FIELD_ORDER 排
  → AES-128-CBC(key=34281a9dw2i701d4, iv=0102030405060708, PKCS7) → base64
```

自带 plist-description 解析器（支持带引号键值、多行数组 `key = ( );` 折叠），
也能吃已解析的 JSON。值全部来自入参，模块内没有任何取值逻辑。

**二、自检结果（4 项，加进 `selfcheck.py` 后总 10 项全 PASS）：**

| 检查 | 结果 |
|---|---|
| 映射表 45 条且 I 不重复 | PASS |
| 真实明文样本序列化 = 940 B | PASS |
| 加密→解密回环 | PASS |
| 用本次真机 corpse 现场构造 → I 字段数 = 45 | PASS |

**三、一个必须记录的细节：载荷长度是数据相关的。**
用**本次**抓到的 corpse 构造，明文是 **948 B**（不是 940 B），base64 1280 字符。
原因很直白：`940` 是那一次样本的值长度；`local_time`/`firstlaunchtime`/`installtime`
这类毫秒戳、`cpuUsage`/`storage` 这类浮点串，位数会变。
→ 以后不能把 940 当恒定值来验收，只能当"某样本的长度"。这条已写进模块常量注释
（`EXPECTED_PLAINTEXT_LEN` 仅用于对拍那一份样本）。

**四、当前 I1..I45 的证据状态（分层写清楚，避免过度宣称）：**
- ✅ 字段语义：45/45 精确（运行期双射，§5.30）
- ✅ 序列化形态：紧凑 JSON（真机样本回环 940 B 一致）
- ✅ 加密：AES-128-CBC + PKCS7 + 固定 key/IV（与 §1.3 的 16/16 双向验证同源）
- ⚠️ 键顺序：按 `FIELD_ORDER`（取自真机明文）；实体是 NSDictionary 枚举序，
  已有 2 次独立观测（artifact + 内存残片 8 偏移对齐），**但没有第三份干净原文**
- ❌ 端到端对拍：本轮构造的 948 B 没有对应的真机密文可逐字节比（上传未触发）


### 5.32 抓到输出字典：`description` 排序、值带类型（两个新事实）

**一、输出字典抓到了，但它的顺序不能用来验 JSON 顺序。**
挂 enumerate 回调块 `0x10049a674`（block+0x20 即那个可变字典，直接读、不需要二次解引用），
25 s 内该块被调 **675 次**（≈15×45），字典最终到 **45 条**。在 count=40 时 dump 到 988 字符：

```
{ I1 = iphone; I10 = "iOS15.8.8"; I11 = "[{}]"; I12 = "1242,2208"; I13 = 0;
  I15 = "[]"; I16 = ( ); I17 = unknown; I18 = "0000…"; I19 = "1793192103038.9";
  I20 = "C7690BE5…"; I21 = 0; I22 = 0; I23 = "79868.246094@122040.269531"; … }
```

键顺序是 `I1, I10, I11, …, I19, I20, …, I3, I30, …` —— **实测 `keys == sorted(keys)`，
即 `-description` 对字典做了字典序排序**。→ **不能用它验证序列化顺序**；
`FIELD_ORDER`（取自真实明文）仍是唯一的 JSON 顺序证据。这条要先记下来，
否则很容易误以为"抓到了顺序"。

**二、值是有类型的，而且类型会变。**
运行期字典里：`I3/I7/I13/I21/I22/I31/I43` 是 **NSNumber**，`I16` 是**空数组** `( )`，
其余是 NSString。而历史那份明文样本里 `I3/I7/I13/I21/I22` 是**带引号的字符串**、
只有 `I31/I43` 是数字、`I16` 是 `[]`。

→ 结论：**同一字段在不同来源/时点可能是 NSNumber 也可能是 NSString**，
序列化出来一个 `100`、一个 `"100"`，字节不同。
所以"字节级还原"必须**按运行期字典的实际类型**走，不能假定全字符串。

**三、构造器补了类型化入口。**
`dfp45_builder.py` 新增 `--i-dict <输出字典描述>`：按类型解析（引号→str、纯整数→int、
`( )`→[]），再按 `FIELD_ORDER` 序列化 + 加密。两条路径实测：

| 入口 | 输入 | 明文长度 |
|---|---|---|
| `--corpse` | 45 键 corpse 字典（全字符串） | 948 B |
| `--i-dict` | 运行期输出字典（40/45 键，带类型） | 801 B |

**四、I1..I45 当前的证据状态（更新）**：
- ✅ 字段语义 45/45（运行期双射，§5.30）
- ✅ 值类型可获得（`--i-dict`，本轮）
- ✅ 序列化形态（紧凑 JSON，真机样本回环 940 B）
- ✅ 加密（AES-128-CBC + PKCS7 + 固定 key/IV）
- ⚠️ 键顺序：`FIELD_ORDER`，2 次独立观测；**description 已证明不可用作第 3 次观测**
- ❌ 端到端逐字节：仍缺"同一时刻 corpse/I 字典 + 真机密文"的配对


### 5.33 I1..I45：明文不在启动期产生 + corpse 字段稳定性（40/45 稳定）

**一、负结果：启动期只装配字典，不序列化、不加密。**
`hooks/uutix_i45_plain.js` 在 t=12s（避开启动风暴）挂 AES-CBC 驱动 `0x1008551bc`，
只保留 **600–1500 B 且首字节为 `{`** 的明文，跑 40 s：**0 条命中**。
（对照 §5.14：启动期那 9 次配置 AES 全部发生在最初几秒，本 hook 挂载时已过。）

→ 结论：`n6FlSj8h:` 只在启动期把字典**装配**好（16 次，§5.29），
**序列化与加密发生在真正上报那一刻**，不是启动期。所以"启动期抓明文"这条路是死的，
端到端配对必须等一次真实上报。

**二、正结果：corpse 的 45 个字段里 40 个跨启动稳定，只有 5 个变化。**
比对 `coldstart_20261029_125325` 与 `_135315` 两次冷启动（同一安装）的 corpse：

| 类别 | 字段 |
|---|---|
| **稳定（40）** | `app_dection, app_version, batteryLevel, batteryState, bootTime, brand, business, cell, ch, coreFileCreateTime, coreFileModifyTime, cpuCore, cpuStyle, dm, dpid, dtk_token, dylibs, finger_version, firstlaunchtime, gyro, idfa, idfv, installtime, location, locstatus, magic, mno, net, os, phonename, phonenameInFile, root, sc, simstate, source, systemVolume, utm_medium, uuid, wifiip, wifimac` |
| **变化（5）** | `cpuUsage`（89.10→100.20）、`local_time`（毫秒戳）、`memory`（77.6→78.9，@后缀恒定）、`scBrightness`（0.33010→0.48848）、`storage`（79859→79865，@后缀恒定） |

这条比想象中更有用：它把"纯算客户端需要什么"写清楚了——
**40 个安装/机型级常量 + 5 个实时测量量**。
特别地，`firstlaunchtime / installtime / bootTime` 是**稳定**的（安装级/开机级），
我之前把它们归成"时变量"是错的，这里纠正。

落盘：`artifacts/i45_corpse_stability.json`（stable / varying 两份清单）。

**三、对 builder 的含义**：`--corpse` 入口需要调用方提供全部 45 个键；
其中 5 个必须实时采样，40 个可以缓存复用。已在文档里按此标注。


### 5.34 `authorization`/`key` 定位到装配点，并确认"只装值、不算值"

**一、加载期挂系统方法**是安全的（一个重要结论）。
把 `NSMutableURLRequest setValue:forHTTPHeaderField:`（IMP 在 **CFNetwork** `0x180d25880`）
在**加载期**（t=0）挂上，App 全程存活 22 s 无异常。
→ 和"method_setImplementation 会崩"不同，**Interceptor.attach 系统方法 IMP 是可行的**，
前提是只读参数、不做替换。这条以后可以放心用。

**二、抓到了 4 次头部设置，带调用栈。**
`coldstart_20261029_141603` 在 t+1.9s（与抓包里 app.uutix.com 的时机吻合）命中：

```
Key           = xSsKYNOU                              ← 栈顶 UUTIX+0x9aaf24
Authorization = 485cad3131d0932f5eb931f5c896ae63      ← 栈顶 UUTIX+0x9aaf8c
```

**三、静态定位：装配函数按序设 Token / Key / Date / Authorization。**
这些 `bl` 的第三个参数是 CFString 字面量，用解码器读出来：

| 调用点 | 头部名 CFString | 值 |
|---|---|---|
| `UUTIX+0x9aaf08` | `0x101d0df98` = **"Token"** | x27 |
| `UUTIX+0x9aaf20` | `0x101d3f058` = **"Key"** | x23 |
| `UUTIX+0x9aaf38` | `0x101ce6058` = **"Date"** | x19 |
| `UUTIX+0x9aaf88` | （Authorization） | — |

**四、但这个函数里**没有任何加密**——它只是把算好的值装进请求头。**
扫 `0x9aab00–0x9aafa0` 这 1.2 KB：**34 个 objc_msgSend、17 个 retain、14 个 release**，
外加 4 个运行时小函数，**AES/哈希调用数为 0**。
→ 结论：**Key/Authorization 的值是作为参数传进来的**，生成点在更上层。
用"在这段里找 crypto"的思路是错的；正确做法是**挂这个装配函数的入口、dump 入参**。

**五、backtrace 的上层帧不可靠（再次验证）。**
栈里 `UUTIX+0x79aa60` 那一帧，反汇编看是 `mov x0,x21; bl objc_release` —— 是个 release 的返回地址，
不是调用者。与 §5.24 的伪边、§5.26/§5.27 的假函数入口是同一类问题：
**本二进制的 backtrace/帧归属在跳板与 tail-call 附近会错位**，只可信最内层一两帧。

**六、样本池扩到 4 组**（落盘 `artifacts/auth_key_samples.json`）：
`xdHq9Nr7/d712a3e...`、`KIihs6ZD/d1f9c94...`、`y2ucynTc/c9305ac...`（均带 `date` 头），
以及本轮的 `xSsKYNOU/485cad3...`（无 date）。4 组足以支撑后续单变量对拍/密钥恢复尝试。


### 5.35 找到"抓不到 I1..I45 明文"的真正原因：上膛太晚（t=12s vs t=0.98s）

**一、68 次冷启动的时间线：dfp key 的整段 CBC 只发生过 1 次。**
遍历全部 `coldstart_*/events.jsonl`，统计 `key == rev4('34281a9dw2i701d4')` 的 `aesop` 事件：

```
00:13 0   00:15 0   00:33 0   00:34 0   00:35 0   00:36 0   00:54 0   00:55 0
00:58 0   01:13 0   01:13 0   01:33 0   01:33 0   01:34 0   02:13 0   02:33 0
03:33 0   04:33 **135**   04:53 0   06:13 0 … 14:24 0
```

唯一一次是 `coldstart_20261029_043308`，**135 个单块事件集中在 t+0.98s → t+1.16s**。
即那一次启动确实用 dfp key 做了整段 CBC（135 块 ≈ 2160 B，可能含多个调用）。

**二、这解释了为什么最近所有观察都是空结果。**
我们最近几次观察器都是**延迟到 t=12s 才挂 AES-CBC 驱动**（因为 spawn 期直挂会秒死）。
而这条路径在 **t≈0.98s** 就跑完了 → 结构性错过。
→ 所以"t=12s 起 40s 内没有 600–1500B 明文"（§5.33）**不能推出"启动期不加密"**，
只能推出"**t≥12s 之后不再有**"。这是对 §5.33 措辞的修正。

**三、新 hook 用正确时机上膛**：`hooks/uutix_early_arm.js`
在 `n6FlSj8h:` 的**第一次 onEnter**里再挂 AES-CBC 驱动（ObjC 方法在 t≈0.5–1s 就会被调用，
正好赶在加密之前；而"在 ObjC onEnter 里挂底层函数"正是项目验证过的安全姿势），
另留 t=15s / t=40s 两个兜底。


**五、新 hook 实测确认上膛时机。** `coldstart_20261029_143344` 跑 55 s：
`armed: from-objc-onEnter`（确认是在 `n6FlSj8h:` 的 onEnter 里挂的，不是 12 s 兜底），
`corpse=17`、`all=35`（200–4000B 的 AES 操作 35 次）、`json=0` —— 这次启动没有触发载荷加密，
与"1/68"的稀有度一致。**hook 本身已经正确，剩下只是碰运气等条件满足那一次。**

**四、长窗口（590 s）第 1 分钟的心跳数据**：
`all=5, json=0, top=['1904x3','944x2']` —— 1904 B 是指纹串明文（1893+11 pad）长度、
944 B 是 `sakguard_v6_raptor` 配置长度，两者都是**缓存读（解密）**，`json=0`
（加密写才会是 `{` 开头）。→ 稳态下只有缓存解密，没有新的载荷写入。


### 5.36 修掉构造器的类型保真 bug（940→930 B），类型对拍 40/40

**一、这是个真 bug，不是细节。**
`parse_plist_description` 原来会把 plist 描述里的引号剥掉、**丢掉类型**：
corpse 里 `batteryLevel = 100;`（未加引号 = NSNumber）被当成字符串，构造出来就是 `"I7":"100"`；
而真机运行期字典实测 `I7 = 100`（NSNumber），序列化是 `100`。**字节不同**。

修法：按 plist 描述的书写形态判类型——
带引号 → NSString；裸整数 → NSNumber；`( )` → 空数组；其它裸 token（如 `AppStore`）→ NSString。

**二、修复前后长度变化就是证据**：同一份 corpse（`125325`）构造出的明文
**948 B → 930 B**（数字不再加引号，每处省 2 字节，共 9 处）。

**三、类型保真度对拍 40/40。**
拿另一份运行期输出字典（`133401`，40 个键）与"用 corpse 构造出的字典"逐字段比类型：

```
类型一致 40 / 40     不一致 []
构造侧数字字段: I7=100, I14=1792928928, I43=2, I21=0, I31=428015897, I3=0, I22=0, I13=0
构造侧数组字段: I16
```

特别注意 `I14`（bootTime）：历史明文样本里它是**字符串** `"1792928926"`
（artifact 记的），而这次运行期字典里是**数字** 1792928928。
→ 再次印证 §5.32 的结论：**同字段的类型会随运行变化**，
必须按"当次 corpse 的书写形态"判断，不能全局假定。
我们的构造器现在正是这么做的（类型从 corpse 文本形态推出），所以是逐次保真的。

**四、自检扩到 12 项**：新增 `I1..I45 类型保真度`（40/40），全 PASS。

**五、文档事故与重建（记录在案）**
本轮修 DELIVERY.md 时，我的字符串替换把锚点命中了文件头部而不是底部，
误删了 §1–§3 与 §4 的大部（230 行 → 62 行）。已按 §1.1–1.7 / §2 / §3 / §4 的既有记录
**整篇重写恢复**（现 247 行，含新增的 §0 状态总表与 §4.1），并核对章节结构完整
（1.1–1.7 / 2 / 3 / 4 / 4.1 / 5）。教训：**对长文档做整块替换前，锚点必须唯一化
（用带上下文的锚），或改成 Write 整篇重写**。



### 5.37 键顺序拿到**第三份独立观测**（运行期 allKeys，逐位完全一致）

**一、先试"从哈希推顺序"，失败（负结果，留档）。**
曾想用"CF 字符串哈希 + CFBasicHash 桶布局"把顺序算出来（那样就不需要常量了）。
`scripts/i45_order_derive.py` 穷举：哈希候选（rolling×256 / 再异或 `len<<16`）×
桶数 `{3,7,13,23,41,71,127,251,509}` × 插入序（源码序/观测序）× 遍历方向 ×
线性探测 —— 最佳只命中 **21/45**；再试"逐条插入触发扩容重哈希"模型，最好 **10/45**。
→ 这些简化模型都不能复现 CFBasicHash 的真实行为，**顺序无法离线推导**，只能按常量处理。

**二、改用 `allKeys` 直接读运行期真实枚举序，完全命中。**
`-description` 会排序（§5.32），但 **`allKeys` 不排序**——它返回字典内部顺序。
挂 enumerate 回调块，在 count 达到 45 时 dump `[dict allKeys]`：

```
n=45  keys[:12] = I17, I36, I23, I42, I10, I18, I37, I24, I43, I11, I19, I30
      与 FIELD_ORDER 逐位比较 → 完全一致 ✅
```

（同时抓到 count=44 的中间快照：前 28 位一致、第 28 位起不同 →
说明顺序随插入增长而演化，**只有 count=45 定稿后的顺序才是线上 JSON 的顺序**。）

**三、于是键顺序的证据从 2 份升到 3 份独立观测**：
① 原始真机明文 artifact（940 B）；② 内存残片 8 偏移对齐（§5.16）；
③ **本次运行期 `allKeys` 实测**（`artifacts/i45_order_runtime.json`）。
三者顺序完全一致。这意味着 `FIELD_ORDER` 不是"猜出来的常量"，
而是**字典真实枚举序的实测值**，而 NSJSONSerialization 正是按这个顺序写键的。

**四、工具踩坑两则**（记下来省时间）：
- `objc_msgSend` 的 `objectAtIndex:` 是 3 参数，`NativeFunction` 必须声明
  `['pointer','pointer','pointer']`，否则报 `bad argument count`；
- 不要手滑把 `count` 返回值再当对象发消息（我第一版这么写，675 次调用刷了 675 条 AV）。


### 5.38 同一次启动内 corpse→字典 逐字段对拍通过（并推翻 §5.36 的类型结论）

**一、做法**：`hooks/uutix_i45_pair.js` 在同一次 `n6FlSj8h:` 调用内同时抓
① 入参 corpse（plist 描述）② 该次调用的输出字典（`allKeys` + `objectForKey:` +
**`isKindOfClass:` 实测类型**）。得到 `coldstart_20261029_153346` 的配对样本。

**二、结果（对照真机字典，45 条）**：

| 维度 | 结果 |
|---|---|
| 键集合 | **45/45 完全一致**（无缺无多） |
| 值 | **0 处不一致** |
| 类型 | **0 处不一致**（`isKindOfClass:` 口径） |
| 该次明文长度 | **944 B** |

→ 即：`builder(corpse)` 能**完整复现真机的输出字典**（键+值+类型三元一致）。
流水线里"重命名 + 取值 + 类型归一"这一段被实测闭合。

**三、纠正 §5.36 的循环论证。** §5.36 里我做的"类型保真 40/40"是拿
`parse_plist_description` 的文本启发式结果，去比 `parse_typed_dict` 的文本启发式结果 ——
**两边都来自同一套 heuristic，等于自己跟自己比**。本轮用 `isKindOfClass:` 才拿到权威类型：

```
NSNumber : I31(magic), I43(cpuCore)          ← 只有两个
NSArray  : I16(gyro)
NSString : 其余 42 个
```

这与 940 B 真机明文（`"I31":428015897`、`"I43":2` 无引号；`"I16":[]`；其余带引号）**完全吻合**，
是两路独立证据。

**根本原因**：plist 描述**无法区分 NSString 与 NSNumber**——
`ch = AppStore;`（NSString）与 `magic = 428015897;`（NSNumber）都是裸 token。
所以类型不能从描述推断，必须由**固定的类型表**决定。构造器已改为 `NUMERIC_FIELDS={I31,I43}`、
`ARRAY_FIELDS={I16}`、其余一律 str（`coerce()`）。

**四、自检换项**：删除循环论证的 `I1..I45 类型保真度(40/40)`，
换成 `I1..I45 同启动字典等价(3/3)`（键集合 / 类型 / 值 三项），仍 13 项全 PASS。


### 5.39 **G4 闭合**：从块级抓包离线反推真机明文+密文，端到端逐字节通过

**一、思路：把"等稀有触发"换成"用已有抓包反推"。**
`coldstart_20261029_043308` 那次（68 次启动中唯一一次跑过 dfp-key 整段 CBC）里，
kit6 hook 记录了 **135 个单块 (in, out) 对**（每块 16 B）。CBC 内层关系是

```
in_i  = P_i XOR C_{i-1}        out_i = E_K(in_i)        C_0 = IV
⇒ P_i = in_i XOR C_{i-1}
```

所以**明文完全可逆推**——不需要再等一次上传。

**二、先验密钥，再验链路。**

| 检查 | 结果 |
|---|---|
| `out == AES_ECB(rev4(ctx), in)`（前 10 块） | **PASS**（`rev4(ctx) = 34281a9dw2i701d4`） |
| 按 IV 起链、遇可解析的 `}` 断段 | 第一段 **942 B 明文 / 59 块**，补齐 `02 02` |
| `json.dumps(还原对象)` 与原文字节 | **逐字节相同** |
| 键顺序 == `FIELD_ORDER` | **True**（首键 I17、末键 I41） |
| 类型：数字 `{I31,I43}`、数组 `{I16}` | 与类型表**完全一致** |
| `encrypt(明文) == 抓到的密文` | **True（944 == 944 B）** |

**三、G4 的定义现在逐条满足：**
- 字段语义：corpse→I 映射 45/45 运行期双射（§5.30）
- 取值与类型：同一次调用内 corpse vs 输出字典，键/值/类型 **0 不一致**（§5.38）
- 序列化与顺序：真机 942 B 明文**逐字节复现**，顺序与 `FIELD_ORDER` 一致（本节）
- 加密：`encrypt` 输出与真机 944 B 密文**逐字节相等**（本节）
→ 每一处接缝都用**真机数据**验过，链条完整。

注意载荷长度**不是固定 940**：本段 942 B（另一份历史样本 940 B、别的构造 930/944/948）——
长度随字段值变化，验收必须按"同一批输入"比，不能拿 940 当恒量。

**四、工具固化**：`scripts/i45_recover_from_blocks.py`
（块密钥校验 → 反推明文 → 重序列化对拍 → 顺序/类型对拍 → 端到端加密对拍，5 项全 PASS），
产物 `artifacts/i45_real_plaintext.bin`（942 B）、`i45_real_ciphertext.bin`（944 B）、
`i45_real_pair.json`。已挂进 `selfcheck.py`（14 项全 PASS）。


## 6. 下一轮计划（更新，当前生效）

G1–G4 全部闭合。后续只在被要求时推进：
1. a5/a9（需 /perf/crash 样本）、authorization/key（装配点已知，值为上层计算）、
   siua/Medusa（需登录态）——均非本目标范围。
2. 若要扩交付面：把 G1–G4 打包成一个端到端示例脚本（输入一组设备材料 → 输出五段报文）。

## 7. 对拍与验收标准（纯算交付）

- 确定性字段：≥3 组任意输入，逐字节相等。
- 随机/时间字段：给随机源/时钟基准 + 参数关系证据，不是"看起来一样"。
- 签名类：离线实现对同一入参复现头部；服务端接受（或用 oracle 逐字节）双判官。
- 禁止：把 hook 采样值硬编码进脚本当"算法"；禁止设备材料当运行依赖（只可作入参）。
