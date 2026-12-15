# TNCryptor / TNFakerCryptor / SAKGuardCommon 静态分析报告

- 目标：`projects/keeta_3_14_200/ipa/Keeta.orig`（薄 arm64 Mach-O，imagebase `0x100000000`，89374256 字节）
- 元数据：`projects/keeta_3_14_200/headers/objc.json`（10161 类）+ 原始 `__objc_classlist` 复核 + `LC_FUNCTION_STARTS`（367295 函数边界）
- 工具：capstone 5.0.7 + LIEF 0.17.6 + numpy 向量化扫描（脚本见本文末）
- 分析日期：2026-11-15
- 性质：**纯主机侧静态分析**，未连接设备、未使用 frida、未运行任何抓包脚本

---

## 0. 一句话结论

**`TNCryptor` 不是"请求签名器"，而是美团自研长连接协议栈 TN（Tunnel/QUIC）的「会话密钥管理器」。**
它自己只做三件事：(a) 用 **OpenSSL RSA**（`NVOpenSSLRSAUtil`）与网关协商出 `b2key`（RSA 解密 + RSA 验签）；
(b) 把协商结果 `TNKeyContent` 归档后用 **OpenSSL 单 DES / DES-ECB**（`NVOpenSSLDesUtil`）加密存进 Keychain；
(c) 对外暴露 `-encryptKey` / `-decryptKeyWithTid:b2:` 给 TN 的封包层（`TNEncoderPackage` / `TNRequestPackage` / `TNResponsePackage` / `TNDecoderPackage`）取对称密钥。
它**没有任何 AES / GCM / RC4 / 白盒 / HMAC 实现**，唯一的 CommonCrypto 调用是 `-md5:` 里的 `CC_MD5`。
**与请求签名头 `mtgsig` 无关**（mtgsig 走 SAKGuard `NativeBridge -call:5`，见 `docs/mtgsig_static.md`）。

---

## 1. 三个类的完整方法表

### 1.1 TNCryptor

`vmaddr=0x104eed5f0`，`super=nil`（NSObject 直系），`flags=0x184`，46 方法 / 8 props / 11 ivars。

**ivars**

| ivar | type | offset |
|---|---|---|
| `_keychainName` | `NSString` | 8 |
| `_generateKeyStatus` | `Q` | 16 |
| `_timer` | `NSObject<OS_dispatch_source>` | 24 |
| `_delegateQueue` | `NSObject<OS_dispatch_queue>` | 32 |
| `_shouldSignB2key` | `B` | 40 |
| `_isSignB2keyBlock` | `@?` | 48 |
| `_catBlock` | `@?` | 56 |
| `_keyContent` | `TNKeyContent` | 64 (0x40) |
| `_delegate` | `<TNEncryptionDelegate>` | 72 |
| `_rsaUntil` | `NVOpenSSLRSAUtil` | 80 |
| `_status` | `Q` | 88 |

**props**

| prop | attributes |
|---|---|
| `shouldSignB2key` | `TB,N,V_shouldSignB2key` |
| `keyContent` | `T@"TNKeyContent",&,N,V_keyContent` |
| `delegate` | `T@"<TNEncryptionDelegate>",W,N,V_delegate` |
| `rsaUntil` | `T@"NVOpenSSLRSAUtil",&,N,V_rsaUntil` |
| `status` | `TQ,N,V_status` |
| `isEncryptionReady` | `TB,R,N` |
| `isSignB2keyBlock` | `T@?,C,N,V_isSignB2keyBlock` |
| `catBlock` | `T@?,C,N,V_catBlock` |

**方法表（sel / types / imp / 函数长度）**

| # | selector | types | imp | len |
|---|---|---|---|---|
| 1 | `initWithKeychainName:delegate:delegateQueue:` | `@40@0:8@16@24@32` | `0x1028835b0` | 188 |
| 2 | `encryptKey` | `@16@0:8` | `0x10288366c` | 132 |
| 3 | `decryptKeyWithTid:b2:` | `@32@0:8@16@24` | `0x1028836f0` | 80 |
| 4 | `getRequestKeyParameters` | `@16@0:8` | `0x102883740` | 276 |
| 5 | `startCreateKey` | `v16@0:8` | `0x102883854` | 324 |
| 6 | `startCreateKeyTimer` | `v16@0:8` | `0x102883998` | 152 |
| 7 | `endCreateKeyTimer` | `v16@0:8` | `0x102883a30` | 44 |
| 8 | `createKeyDone` | `v16@0:8` | `0x102883a5c` | 72 |
| 9 | `startCreateKeyRequest:tid:` | `v28@0:8i16@20` | `0x102883aa4` | 524 |
| 10 | `requestNoB2CreateKeyData:` | `v24@0:8@16` | `0x102883cb0` | 224 |
| 11 | `requestForNotifySecccess:tid:b2:` | `v36@0:8i16@20@28` | `0x102883d90` | 116 |
| 12 | `requestChangeKey` | `v16@0:8` | `0x102883e04` | 420 |
| 13 | `iskeyGeneratePackage:` | `B24@0:8q16` | `0x102883fa8` | 24 |
| 14 | `handleSecureProtocol:` | `v24@0:8@16` | `0x102883fc0` | **4（空实现）** |
| 15 | `handleKeyNegotiateResultWithType:keyData:` | `v32@0:8q16@24` | `0x102883fc4` | 100 |
| 16 | `handleKeyErrorWithType:keyInfo:` | `v32@0:8q16@24` | `0x102884028` | 120 |
| 17 | `handleKeyExchange:` | `v24@0:8@16` | `0x1028840a0` | 404 |
| 18 | `handlerCreateKeyResponse:keyData:` | `B28@0:8i16@20` | `0x102884234` | **1164（最长）** |
| 19 | `decryptB2key:` | `@24@0:8@16` | `0x1028846c0` | 148 |
| 20 | `handlerKeySoonExpireData:` | `v24@0:8@16` | `0x102884754` | 256 |
| 21 | `handleKeyExpiredWithData:` | `v24@0:8@16` | `0x102884854` | 360 |
| 22 | `handleNoTidWithData:` | `v24@0:8@16` | `0x1028849bc` | 296 |
| 23 | `readKeyFromeKeychain` | `v16@0:8` | `0x102884ae4` | 1264 |
| 24 | `cleanKeycain` | `v16@0:8` | `0x102884fd4` | 60 |
| 25 | `saveKenContent2Keychain` | `v16@0:8` | `0x102885010` | 480 |
| 26 | `cleanKeymodel` | `v16@0:8` | `0x1028851f0` | 68 |
| 27 | `setStatus:tid:b2:b2Key:` | `v48@0:8Q16@24@32@40` | `0x102885234` | 20 |
| 28 | `isEncryptionReady` | `B16@0:8` | `0x102885248` | 84 |
| 29 | `md5:` | `@24@0:8@16` | `0x10288529c` | 216 |
| 30 | `getDeviceInfo` | `@16@0:8` | `0x102885374` | 184 |
| 31 | `version` | `@16@0:8` | `0x10288542c` | 72 |
| 32 | `setStatus:` | `v24@0:8Q16` | `0x102885474` | 4 |
| 33 | `isSignB2keyBlock` | `@16@0:8` | `0x102885478` | 4 |
| 34 | `setIsSignB2keyBlock:` | `v24@0:8@?16` | `0x10288547c` | 4 |
| 35 | `catBlock` | `@16@0:8` | `0x102885480` | 4 |
| 36 | `setCatBlock:` | `v24@0:8@?16` | `0x102885484` | 4 |
| 37 | `shouldSignB2key` | `B16@0:8` | `0x102885488` | 4 |
| 38 | `setShouldSignB2key:` | `v20@0:8B16` | `0x10288548c` | 4 |
| 39 | `keyContent` | `@16@0:8` | `0x102885490` | 4 |
| 40 | `setKeyContent:` | `v24@0:8@16` | `0x102885494` | 4 |
| 41 | `delegate` | `@16@0:8` | `0x102885498` | 20 |
| 42 | `setDelegate:` | `v24@0:8@16` | `0x1028854ac` | 4 |
| 43 | `rsaUntil` | `@16@0:8` | `0x1028854b0` | 4 |
| 44 | `setRsaUntil:` | `v24@0:8@16` | `0x1028854b4` | 4 |
| 45 | `status` | `Q16@0:8` | `0x1028854b8` | 4 |
| 46 | `.cxx_destruct` | `v16@0:8` | `0x1028854bc` | 52 |

### 1.2 TNFakerCryptor（TNCryptor 的唯一子类）

`vmaddr=0x104eed578`，`super=TNCryptor`，`flags=0x184`，10 方法 / 1 prop / 2 ivars。
ivars：`_delegateQueue` off=8、`_delegate` off=16；prop：`isEncryptionReady`（`TB,R,N`）。

| selector | imp | len | 判定 |
|---|---|---|---|
| `initWithKeychainName:delegate:delegateQueue:` | `0x102886d64` | 112 | 只存 `_delegateQueue`/`_delegate`，不建密钥 |
| `iskeyGeneratePackage:` | `0x102886dd4` | 4 | **空实现** |
| `handleKeyNegotiateResultWithType:keyData:` | `0x102886dd8` | 4 | **空实现（协商结果直接丢弃）** |
| `handleKeyErrorWithType:keyInfo:` | `0x102886ddc` | 4 | **空实现** |
| `getRequestKeyParameters` | `0x102886de0` | 16 | 直接返回 **nil** |
| `encryptKey` | `0x102886df0` | 12 | 直接返回 **nil** |
| `decryptKeyWithTid:b2:` | `0x102886dfc` | 12 | 直接返回 **nil** |
| `startCreateKey` | `0x102886e08` | 76 | 仅 `dispatch_async` 到 delegateQueue |
| `isEncryptionReady` | `0x102886e54` | 4 | **恒返回 0（未实现 → 默认 NO）** |
| `.cxx_destruct` | `0x102886e58` | 48 | ARC 释放 |

**与 TNCryptor 的差异（已逐条指令确认）**：TNFakerCryptor 覆盖了父类的全部对外契约方法，但**全部退化为空/nil**——
即"假加密器"：不协商密钥、不加密、不解密、永远未就绪。父类里凡是 `[self ...]` 派发到这些 selector 的地方（如 `-startCreateKey` 会被父类流程调用）全部变成 no-op。
用途（**假设**，置信度中）：在监管/合规或特定开关（如 `TNBaseSetting -isPFSOpen`、`uesNewCodingFunc`）下被实例化，让 App 在"不允许加密"的场景照常跑通协议栈。

### 1.3 SAKGuardCommon

`vmaddr=0x104e72e90`，`super=nil`，`flags=0x80`，5 方法 / 0 props / 0 ivars。

| selector | types | imp | len |
|---|---|---|---|
| `init` | `@16@0:8` | `0x10033a89c` | 444 |
| `setUser:` | `v24@0:8@16` | `0x10033bc10` | **4（空实现）** |
| `encrypt:` | `@24@0:8@16` | `0x10033bc14` | 320 |
| `decrypt:` | `@24@0:8@16` | `0x10033bd54` | 320 |
| `userIdentification` | `@16@0:8` | `0x10033c070` | 8 |

---

## 2. TNCryptor 逐方法判定

图例：**算法** = 该函数体内实际执行的密码学运算；**置信度** = 高（指令级确认）/ 中（调用序列推断）/ 低（仅从属关系推断）。
所有"调用序列"均来自带注解反汇编（`msgSend` 目标由 `__objc_stubs` 的 selector 桩解析，`EXT` 由 `__stubs`+LIEF bindings 解析），不是从方法名猜测。

### 2.1 密钥协商（网络编排，无密码学）

| 方法 | 判定 | 算法 | 置信度 |
|---|---|---|---|
| `startCreateKeyRequest:tid:` `0x102883aa4` | 生成 **RSA 密钥对**（`NVOpenSSLRSAUtil -generateRSAKeyPairWithKeySize:`）→ 取 `-privateKeyBase64` / `-publicKeyBase64` → 组 `TNDataPacket`（`new/setType:/setHeader:/setPublicKey:/setTid:`）+ `TNRequestPackage` → `-setShouldSignB2key:` / `-getSecureProtocol` / `-nvDicToJsonString:` / `-dataUsingEncoding:` 发协商请求。CFSTR `'s'` 为 header 键。 | RSA 密钥对生成（OpenSSL） | 高 |
| `requestChangeKey` `0x102883e04` | 从 `TNKeyContent -getSecureKeyModel` 取现 key 的 `b2`/`tid`，构造"换 key 请求"`TNDataPacket`（`setType:/setShouldEncrypt:`）+ `getSecureProtocolJson` → `dataUsingEncoding:` → `setHeader:`。CFSTR `'secure_request for change key'`。 | 无 | 高 |
| `requestNoB2CreateKeyData:` `0x102883cb0` | `-allKeys` / `-containsObject:` / `-objectForKey:` 判断现有 key 模型有无 b2；`-cleanKeymodel` 后 `-startCreateKeyRequest:tid:`。 | 无 | 高 |
| `requestForNotifySecccess:tid:b2:` `0x102883d90` | 仅 `TNRequestPackage new/setType:` 上报"协商成功"。 | 无 | 高 |
| `handleKeyNegotiateResultWithType:keyData:` `0x102883fc4` | 按 `type` 分派到 `-handleKeyExchange:` 或 `-handlerCreateKeyResponse:keyData:`。 | 无 | 高 |
| `handleKeyErrorWithType:keyInfo:` `0x102884028` | 按 `type` 分派到 `-handleKeyExpiredWithData:` / `-requestNoB2CreateKeyData:` / `-handlerKeySoonExpireData:` / `-handleNoTidWithData:`。 | 无 | 高 |
| `iskeyGeneratePackage:` `0x102883fa8` | 判断 int 型 `type` 是否属于几个"密钥生成"包类型枚举。 | 无 | 中 |
| `handleNoTidWithData:` `0x1028849bc` | 判定服务端未下发 tid 时是否补发请求；CFSTR `'secure_tid不存在，判断是否发送请求'` / `'secure_tid不存在，发送请求'`。 | 无 | 高 |
| `handlerKeySoonExpireData:` `0x102884754` | `-getSecureKeyModelByB2:` → `-requestChangeKey`（提前换 key）。 | 无 | 高 |
| `handleKeyExpiredWithData:` `0x102884854` | `-removeSecureKeyModelByB2:` → `-saveKenContent2Keychain` → `-startCreateKeyRequest:tid:`。 | 无 | 高 |

### 2.2 密钥落地 / 恢复（核心）

| 方法 | 判定 | 算法 | 置信度 |
|---|---|---|---|
| `handlerCreateKeyResponse:keyData:` `0x102884234` (1164B, MSG×44) | **协商响应主处理**：`-createKeyDone` → `-nvDataToJson:` / `-parseForDataParcker:` 解析 JSON → 取 `b2`/`b2key`/`tid`/`signature` → **`NVOpenSSLRSAUtil -verifyb2keyData:Signature:`（RSA 验签服务端下发的 b2key 签名）** → `-decryptB2key:`（RSA 私钥解密 b2key）→ `TNKeyContent -addSecureInfo:key:time:` → `-saveKenContent2Keychain`（DES 加密落 Keychain）→ `-setStatus:tid:b2:b2Key:` → `-requestForNotifySecccess:tid:b2:` → `-md5:` 计算并回调 `catBlock`。CFSTR：`'tunnel_encrypt_sign'`(×3)、`'sign b2key success'`、`'sign b2key fail'`、`'sign b2key fail,signature is null'`、`'secure_ securepayload == nil'`、`'b2:%@ b2key:%@ tid:%@'`(×3)。 | **RSA 验签 + RSA 私钥解密** | 高 |
| `decryptB2key:` `0x1028846c0` | `-decodeBase64String:` → `NVOpenSSLRSAUtil -decryptCipherData:`；CFSTR `'decrypt b2key success:%@'`。 | **RSA 私钥解密（RSAES-PKCS1）** | 高 |
| `handleKeyExchange:` `0x1028840a0` | `-parseForDataParcker:` → `TNKeyContent -addSecureInfo:key:time:` → `-saveKenContent2Keychain` → `-setStatus:tid:b2:b2Key:` → `-requestForNotifySecccess:tid:b2:`。CFSTR `'secure_receive data for change key'`、`'secure_process change key data success with tid:%@, b2:,%@'`。 | 无（只分发已解出的 key） | 高 |
| `readKeyFromeKeychain` `0x102884ae4` (1264B, MSG×40) | `TNKeychainBindings -stringForKey:` → `-decodeBase64String:` → **`TNCommonCryptUtil +CommonCryptKey` 取对称密钥** → **`TNCommonCryptUtil -decryptWithData:key:`** → `-unarchivedObjectOfClass:fromData:error:`（新）/ `-unarchiveObjectWithData:`（旧）反归档成 `TNKeyContent` → 回填 `-setCurSecureKeyModel:` / `-setPrivateKey:` / `-setPublicKey:` / `-setStatus:tid:b2:b2Key:`。CFSTR `'uesNewCodingFunc'`、`'read key error:%@'`；CLS：`TNKeychainBindings`/`NVOpenSSLDesUtil`/`TNCommonCryptUtil`/`TNBaseSetting`/`TNKeyContent`/`TNLogger`。 | **对称解密（DES-ECB，见 §4）+ NSKeyedUnarchiver** | 高 |
| `saveKenContent2Keychain` `0x102885010` (480B) | `TNKeyContent -setPublicKey:`/`-setPrivateKey:`(nil) → `-archivedDataWithRootObject:requiringSecureCoding:error:`（NSKeyedArchiver）→ **`TNCommonCryptUtil +CommonCryptKey`** → **`TNCommonCryptUtil -encryptWithString:key:`** → `-base64String:` → `TNKeychainBindings -setString:forKey:`。CFSTR `'save key error:%@'`、`'uesNewCodingFunc'`。 | **对称加密（DES-ECB，见 §4）** | 高 |
| `cleanKeycain` `0x102884fd4` | `TNKeychainBindings -removeObjectForKey:`。 | 无 | 高 |
| `cleanKeymodel` `0x1028851f0` | `-removeAllSecureKeyModel` + keychain remove + `-setStatus:`。 | 无 | 高 |

### 2.3 对外加解密 API（薄取值封装，**不做密码学**）

| 方法 | 判定 | 算法 | 置信度 |
|---|---|---|---|
| `encryptKey` `0x10288366c` | MSG 序列仅：`-getSecureKeyModel` / `-keyContent` / `-tid` / `-b2` / `-getB2keyByB2Tid:b2:`。**返回现成的 b2key 字符串，不加密任何东西。** | **无** | 高 |
| `decryptKeyWithTid:b2:` `0x1028836f0` | MSG 序列仅：`-keyContent` / `-getB2keyByB2Tid:b2:`。 | **无** | 高 |
| `getRequestKeyParameters` `0x102883740` | `-mutableCopy` → 取 `keyContent/getSecureKeyModel/tid/b2/b2Key` → 组 `{"t":…, "b":…}` 字典（CFSTR `'t'`、`'b'`）供网络层用。 | 无 | 高 |

> **重要**：`encryptKey` / `decryptKeyWithTid:b2:` 这两个名字极具误导性——它们**不是**加解密函数，只是"从密钥模型里按 tid+b2 查表取 key"。真正的 DES 加解密在 `TNEncoderPackage` / `TNRequestPackage` / `TNResponsePackage` / `TNDecoderPackage` 里直接调 `NVOpenSSLDesUtil`（见 §4.3）。

### 2.4 工具 / 杂项

| 方法 | 判定 | 算法 | 置信度 |
|---|---|---|---|
| `md5:` `0x10288529c` | `-UTF8String` → **`CC_MD5` @ `0x1028852e4`** → 16×`%02x` 拼十六进制小写串。**TNCryptor 唯一的 CommonCrypto 原语**。 | MD5 | **高（指令确认）** |
| `getDeviceInfo` `0x102885374` | 组设备指纹字典：CFSTR `'ios'`/`'d'`/`'s'`/`'b'`/`'p'`，`-version` + `mainBundle -bundleIdentifier`。 | 无 | 高 |
| `version` `0x10288542c` | `mainBundle -objectForInfoDictionaryKey:'CFBundleShortVersionString'`。 | 无 | 高 |
| `isEncryptionReady` `0x102885248` | 纯 ivar 状态判断（status/时间戳比较），无运算。 | 无 | 高 |
| `setStatus:tid:b2:b2Key:` `0x102885234` | 4 个 ivar 赋值。 | 无 | 高 |
| `startCreateKey` `0x102883854` | `TNLogger -log:tags:` + `-readKeyFromeKeychain` + `delegate -respondsToSelector:` / `-createKeySuccess:` + `-startCreateKeyTimer`。CFSTR `'start create key'`。 | 无 | 高 |
| `startCreateKeyTimer` `0x102883998` | `dispatch_get_global_queue` + `dispatch_source_create/set_timer/resume`；`__const 0x1034c93e8` = `0xc2000000`（float `-32.0`，`dispatch_time` 相关）。 | 无 | 高 |
| `endCreateKeyTimer` `0x102883a30` | `dispatch_source_cancel`。 | 无 | 高 |
| `createKeyDone` `0x102883a5c` | `-endCreateKeyTimer`。 | 无 | 高 |
| `initWithKeychainName:delegate:delegateQueue:` `0x1028835b0` | 存 3 个入参；classref 引用 `NVOpenSSLRSAUtil`+`init`（建 RSA 工具）、`TNKeyContent`+`init`。 | 无 | 高 |
| `handleSecureProtocol:` `0x102883fc0` | **空实现**（len=4）。 | 无 | 高 |
| 存取器 `setStatus:`/`isSignB2keyBlock`/`setIsSignB2keyBlock:`/`catBlock`/`setCatBlock:`/`shouldSignB2key`/`setShouldSignB2key:`/`keyContent`/`setKeyContent:`/`setDelegate:`/`rsaUntil`/`setRsaUntil:`/`status` | 全部 len=4 的 objc auto-synthesize 占位（真实访问走 `__objc_data` 的 ivar 偏移，由编译器内联）。 | 无 | 高 |
| `delegate` `0x102885498` | weak 读 + `objc_autoreleaseReturnValue`。 | 无 | 高 |

---

## 3. 加密原语清单与地址

### 3.1 TNCryptor 家族自身直接调用的原语

| 原语 | 导入槽 | PLT 桩 | 调用点 | 所在函数 |
|---|---|---|---|---|
| `_CC_MD5` | `0x1045ed168`（另有 `0x1042a3530`） | `0x10328c8c0` 族 | **`0x1028852e4`** | `TNCryptor -md5:` `0x10288529c` |
| `_SecItemCopyMatching` | `0x1045ee790` | — | `0x1028872b8` | `TNKeychainBindings -valueFromKeyChain:` `0x1028871e0`（Keychain 读取，**非 TNCryptor 本体**） |

> TNCryptor 的 `0x10288xxxx` 区间**没有** `CCCrypt` / `CCCryptorCreate` / `CCCryptorUpdate` / `CCHmac` / `CC_SHA256` / `SecRandomCopyBytes` 的任何调用点。
> 全局统计（numpy 全 `__text` 扫 `bl` → 桩，2658318 条 bl 中的 841693 条桩调用）：`_CCCrypt` 15 点、`_CCHmac` 14 点、`_CC_SHA256` 19 点、`_SecRandomCopyBytes` 12 点，**全部落在其它 SDK 区间，无一在 TNCryptor 家族**。

### 3.2 被 TNCryptor 调用、但方法表被剥离的类（重点）

美团 Kylin 加固把三个类的 `class_ro_t.baseMethods` 置空（`flags=0x80`，`methods=0`），但 `method_t` 三指针条目仍残留在 `__objc_const` 里。用 `scripts/static_crypto_orphan_mlist.py` + `static_crypto_stripped_imp.py` 复原：

| 类 | selector | method_t | types | **复原 IMP** | 函数长度 |
|---|---|---|---|---|---|
| `TNCommonCryptUtil` | `encryptWithString:key:` | `0x104a9b510` | `@32@0:8@16@24` | **`0x102873bd0`** | 220 |
| `TNCommonCryptUtil` | `decryptWithData:key:` | `0x104a9b528` | `@32@0:8@16@24` | **`0x102873cac`** | 220 |
| `TNCommonCryptUtil` | `CommonCryptKey` | `0x104a9bd60` | `@16@0:8` | **`0x102874f0c`** | 84 |
| `TNCommonCryptUtil` | `deviceKey` | `0x104a9bd78` | `@16@0:8` | **`0x102874f60`** | 168 |
| `SAKRequestSignatureProcessor` | `signaturedJavaScriptRequestForV4WithURLString:method:bodyString:headerDict:error:` | `0x10465e7a8` | `@56@0:8@16@24@32@40^@48` | **`0x100365508`** | 984 |
| `SAKRequestSignatureProcessor` | `signaturedJavaScriptRequestForURLString:method:bodyString:headerDict:error:` | `0x10465e7c0` 邻项 | — | **`0x100365368`** | 416 |
| `SAKRequestSignatureProcessor` | `getRiskConfig` | `0x10465e7c0` | `@16@0:8` | **`0x1003658e0`** | 100 |

其它同法被剥离的类（`flags=0x80`, methods=0）：`NVOpenSSLDesUtil`(`0x104eedb90`)、`SAKGuardDynamicCollect`(`0x104e72fa8`)、`MTDXAESCTRUtil`(`0x104ecbb08`)、`GPEncryptUtils`(`0x104ee5bc0`)、`GPAESKeyManager`(`0x104ee7128`)、`NVNetworkMD5File`(`0x104eeca38`)、`TTESM4`。

复现命令：
```
.venv\Scripts\python.exe scripts\static_crypto_orphan_mlist.py
.venv\Scripts\python.exe scripts\static_crypto_stripped_imp.py
```

### 3.3 密钥派生链

```
NVOpenSSLDesUtil +CommonCryptKey   0x102874f0c（84B）
  └─ msgSend -deviceKey
  └─ msgSend -dataUsingEncoding:NSUTF8StringEncoding   (0x10322be90)
  └─ msgSend -md5:                                     (0x103387d20)
  → 返回 MD5 十六进制串作为 DES 密钥

NVOpenSSLDesUtil -deviceKey        0x102874f60（168B）
  └─ msgSend -GRUDID                                  (0x10329ba00)   设备唯一 ID
  └─ msgSend -keyForPasswordEncrypt                   (0x10336fac0)
  └─ -stringByAppendingString: + -dataUsingEncoding: + -md5:
  → MD5(GRUDID + keyForPasswordEncrypt)
```

> ⚠️ 具体拼接顺序（`GRUDID + key` 还是 `key + GRUDID`）在反汇编里是两条分支，**尚未逐指令确认**，列入 §6 未解项。

### 3.4 二进制里真实存在的密码学实现（与本任务相关的部分）

| 算法 | 位置 | 证据 |
|---|---|---|
| **SM4**（含 S 盒 + CK） | 实现 `0x10084e7a8`（len=328）；S 盒 `__const 0x103557e30`；CK 表 `__const 0x103557db0` | 指令里 `rev` + FK 常量 `0xa3b1bac6`/`0x56aa3350`/`0x677d9197`/`0xb27022dc` 异或、32 轮 4-word 环形寄存器；S 盒字节级匹配。**全二进制唯一的自编分组密码实现。** |
| **DES**（OpenSSL `des_encrypt1` 系） | 核心 `0x10085a168`（len=3940）；单块 `0x10085a094`（len=212）；`des_SPtrans` 8×64 u32 @ `__const 0x103721ad0`（2048 B） | `struct.pack('<4I',0x02080800,...)` 全文件唯一命中；后续 8 张子表逐项匹配（`table1[0]=0x40108010`、`table7[63]=0x820080`）；`0x103720000–0x103724000` 页有 128 个 `adrp` xref（`0x10120xxxx` DES 代码区）。 |
| **AES** | **不存在** | S 盒（`63 7c 77 7b f2 6b 6f c5`）/逆 S 盒/Te0 T 表：全 89374256 字节 **0 命中** |
| **RC4** | **不存在** | 无 RC4 S 盒初始化序列/256 字节表 |
| **Twofish** | `mtg::crypto::TwofishCrypt` 等 7 个符号在 `__common 0x105185520~` | 只有 C++ mangled 名（typeid），`adrp` xref = 0，无法确认有实现体 |
| **3DES / AES(DES-EDE3, AES-CBC 等)** | 仅字符串 | `DES-EDE3`(6 处)、`DES-CBC`(7 处)、`AES-CBC Encryption KAT`、`aes-128-cbc` 等全部在 `__cstring` 0x10388bxxx–0x10388dxxx，是 **OpenSSL 的算法名表与自检 KAT 表**，无代码级常量表支撑 |

---

## 4. TNCryptor 用什么算法？—— 明确结论与证据

### 4.1 结论

**TNCryptor 本身不含任何分组密码/AES/RC4/白盒实现。它是一条"元数据 + Keychain 保管"流水线，真正的密码学由两个被 Kylin 剥离方法表的工具类完成：**

| 环节 | 真实算法 | 实现地址 |
|---|---|---|
| 与网关协商 key：RSA 密钥对生成 / 服务端 b2key 验签 / b2key 私钥解密 | **OpenSSL RSA**（`NVOpenSSLRSAUtil`） | `-generateRSAKeyPairWithKeySize:` `0x102873dcc`、`-encryptData:` `0x102873e48`、`-decryptCipherData:` `0x102873ee8`、**`-verifyb2keyData:Signature:` `0x102873f84`**、`-verifyHostSignature:dataLen:signature:signatureLen:` `0x102874020` |
| 把 `TNKeyContent` 落 Keychain 前加密 / 读回后解密 | **OpenSSL 单 DES / DES-ECB**（`NVOpenSSLDesUtil` → `BIO_f_cipher` + `EVP_des_ecb`） | **`-encryptWithString:key:` `0x102873bd0`**、**`-decryptWithData:key:` `0x102873cac`** |
| DES 密钥派生 | **MD5**（`-md5:` → `CC_MD5`） | `+CommonCryptKey` `0x102874f0c` → `-deviceKey` `0x102874f60` → `TNCryptor -md5:` `0x10288529c` |
| 会话数据加解密（TN 协议栈封包） | 同一个 **DES-ECB**，由 `TNEncoderPackage` / `TNRequestPackage` / `TNResponsePackage` / `TNDecoderPackage` 直接调用 | 见 §4.3 |

### 4.2 DES-ECB 的证据（三层独立验证）

**证据 1：EVP_CIPHER 结构体字段**

`NVOpenSSLDesUtil -encryptWithString:key:` 走 `BIO_f_cipher` 路径，取到 `EVP_CIPHER*` @ `0x104338548`，其内存布局：

```
+0x00  int nid        = 0x1d = 29   → NID_des_ecb
+0x04  int block_size = 8
+0x08  int key_len    = 8           → 单 DES（不是 3DES 的 24）
+0x0c  int iv_len     = 0           → ECB 无 IV
+0x10  int flags      = 0x201
+0x18  init     = 0x100893d4c
+0x20  do_cipher= 0x100893dcc
+0x30  ctx_size = 0x108
```

**证据 2：`do_cipher` 无 IV 异或**

`0x100893dcc`：`ldrsw x22,[x8,#4]` 取 block_size(8)，循环逐块 `bl 0x10085a094(out,in,key_schedule,enc)`，**全函数没有任何从 ctx 读 IV 并 `eor` 到数据上的指令**——ECB 的判据。

**证据 3：DES 实现体真实存在（不是字符串残留）**

`0x10085a094` 把 8 字节按小端拼成 2 个 u32（`ldrb`/`bfi` 序列）→ 调 `0x10085a168`（len=3940，DES 16 轮 Feistel 核心）→ 拆回 8 字节；带 `___stack_chk_fail`。
`0x10085a168` 的 `constrefs` 直接指向 `__const 0x103721ad0` 的 **8×64 u32 `des_SPtrans` 表**，字节级校验：
```
table0[0..5] = 0x02080800 0x00080000 0x02000002 0x02080802 0x02000000 0x00080802
table1[0..5] = 0x40108010 0x00000000 0x00108000 0x40100000 0x40000010 0x00008010
table2[0..3] = 0x40000001 0x04040100 0x00000100 0x04000101
table7[63]   = 0x00820080
```
与 OpenSSL `crypto/des/des_locl.h` 的 `des_SPtrans[8][64]` 完全一致。**这排除了"只有 OpenSSL 算法名字符串、没有实现"的可能。**

**证据 4（补充）：** `DES-ECB` / `des-ecb` 字符串各 1 处（`__cstring 0x10388b4d0` / `0x10388b4d8`）；`DES-EDE3-ECB` **0 处**；`des_ecb.c` **0 处**（该 OpenSSL 版本源文件名是 `evp_enc.c`，已确认 `0x3891b60` 存在且被 `0x10089288c` 引用）。

### 4.3 DES-ECB 的四个调用方（会话数据通道）

| 调用方 | 地址 | 职责 |
|---|---|---|
| `TNEncoderPackage -encoderWithEncryptKey:encryptParam:` | `0x1028861a0`（776B） | `-encoderHeader` / `-createEncryptDataWithHeader:` / `-shouldEncrypt` → `NVOpenSSLDesUtil -encryptWithString:key:` → `-setCipherData:`；含 `-compressType`、`-upLoad2CatWithCommand:compressed:beforeSize:afterSize:time:` |
| `TNRequestPackage -getPackageWithEncryptKey:encryptParam:` | `0x1028915b8`（748B） | `-buildEncryptData` → DES 加密 → `-setCipherData:`；另调 **`-sha256:key:` `0x103474bc0`**、`-encodeGZip:`、`-sk_appendInt:`、`-nvDicToJson:`、`-getKeyExchangePackage` |
| `TNResponsePackage -decodeDataWithKey:` | `0x102891aec`（136B） | `-cipherData` → DES 解密 → `-decodeGzip:` |
| `TNDecoderPackage -decoderData` | `0x10288577c`（756B） | DES 解密 → `-unzipData` → `-decoderHeader` → `-sk_getInt:` → `-subdataWithRange:` |

对应 `classref` 槽位：`NVOpenSSLDesUtil` → `0x104e2e550`（指向 class_t `0x104eedb90`）；`TNCommonCryptUtil` → `0x104e2e558`（→ `0x104eed500`）。
两个槽的**全部** adrp+ldr xref 只有 6 + 2 个函数，已全部列出（`0x102884b84`/`0x102884ba0`/`0x102885148`/`0x102885150`/`0x1028857b0`/`0x10288624c`/`0x102891674`/`0x102891b2c`）。

### 4.4 为什么"没有 AES"是可信的

1. AES S 盒 / 逆 S 盒 / Te0 在 89 MB 全文件 **0 命中**；
2. 本二进制里所有 `CCCrypt` 调用点（15 处）都不在 TNCryptor 家族区间，且 TNCryptor 家族根本不调 `CCCrypt`；
3. TNCryptor 家族唯一的 CommonCrypto 符号是 `_CC_MD5`；
4. 唯一自编分组密码是 SM4（`0x10084e7a8`），而 SM4 的 S 盒 xref 只有 2 个，都在它自己的密钥扩展函数里，**与 TNCryptor 无调用关系**。

---

## 5. SAKGuardCommon 的判定

**`-encrypt:` / `-decrypt:` 是纯 OC 转发壳，本二进制内不含任何加密逻辑。**

`-encrypt:` `0x10033bc14` 的完整序列（320 B）：
```
mov x19,x2                                  ; 保留入参
adrp/ldr x8,[__got 0x104291ef0]             ; __stack_chk_guard
首次调用分支：__bss 0x105042978/0x105042979 + __const 0x1034ec2c5('a2a3ba87aaab...')
              w2=0xc3(195), w3=6 → bl 0x1002d5248   ; init_once / 字符串解密
classref NativeBridge + selref 'sharedInstance' → msgSend
__data 0x104fb8520（u64=0, +8 = 0x7c8=1992）作为常量元素
selref 'arrayWithObjects:count:' → 组 2 元素 NSArray（入参 + 上述常量）
selref 'call:withParam:'  ; w2 = 2          ; ← 动作码 2 = encrypt
objc_autoreleaseReturnValue
```
`-decrypt:` `0x10033bd54` 结构完全相同，仅三处差异：`__bss 0x105042980/0x105042981`、`__data 0x104fb8540`（同为 1992）、**`w2 = 3`（动作码 3 = decrypt）**。

**结论**：
- `SAKGuardCommon` = SAKGuard（美团 Guard/Shield 反作弊 SDK）的 ObjC 门面；
- 真实实现是 C++ `cppCore`，源码路径已在 `__cstring` 泄露：
  `/Users/sankuai/.jenkins/workspace/SAKGuard-obfuscation-v2/SAKGuard/SAKGuard/cppCore/lib/juice/conn.c`（另有 `conn_mux.c` / `conn_poll.c`）；
- `NativeBridge -call:2/3 withParam:` 就是 encrypt/decrypt 的入口（`-call:withParam:` `0x100307340`，36 B）；
- **与 `mtgsig` 无关**（mtgsig 走同一 NativeBridge 但 `call:5`，见 `docs/mtgsig_static.md`）。

`SAKGuardCommon -init` `0x10033a89c`（444 B）引用的常量：`__const 0x1034ec110` = `0xa7b2dccff0fff0fd`、`0x1034ec123` = `0x7d4e7e7b695a3789`、`0x1034ec214` = `0x4f4c47497d786874`（加密字符串表），`__const 0x1034bd948` = `0x408f400000000000`（double 1000.0，ms↔s 换算）。

---

## 6. 未知 / 未解清单（不编造，逐项写明"试过什么"）

| # | 未解项 | 已尝试 | 现状 |
|---|---|---|---|
| 1 | **DES 密钥的精确拼接顺序**（`MD5(GRUDID + keyForPasswordEncrypt)` 还是反过来，是否含分隔符） | 反汇编 `-deviceKey` `0x102874f60` 全函数，看到两条分支（nil/空 走 `-keyForPasswordEncrypt`，非空 走 `-GRUDID` + `-stringByAppendingString:`），但未逐指令标注哪一路先拼 | **部分解**。需动态 hook `-deviceKey` 打印两次 msgSend 的返回值确认 |
| 2 | `-keyForPasswordEncrypt` 的提供者类与生成规则 | grep 全 10161 类的 selector 实现者 | **未定位**。该 selector 存在于 `__objc_methname`，但在 objc.json 的方法表里找不到实现者（可能同样被 Kylin 剥离） |
| 3 | `-sha256:key:` `0x103474bc0` 的算法（是否 HMAC-SHA256） | 仅确认 `TNRequestPackage` 调用它做完整性字段 | **未解**。需反汇编其实现者（selector 可能有多个实现者） |
| 4 | `TNCommonCryptUtil` 这个名字暗示 CommonCrypto，但实测实现走 OpenSSL DES-ECB | 已在 `0x102873bd0` 逐指令确认走 `BIO_f_cipher` + `EVP_des_ecb` | **已解，但命名与实现不符，记录为风险点**（后续若有人按名字猜算法会错） |
| 5 | `mtg::crypto::TwofishCrypt` 是否有实现体 | `__common` 里只有 7 个 mangled 名；对 `0x105185520` 的 adrp xref = 0 | **未解**。C++ typeid 字符串由指针数组引用，需扫 `__const`/`__data` 里的指针数组才能找到 vtable |
| 6 | `TTESM4` 类（`__objc_classname` 存在，methods=0）的实现 | 只在 `__objc_classname` 找到类名，无方法、无 category | **未解**（同类 Kylin 剥离手法，未去找 method_t 残留） |
| 7 | `TNFakerCryptor` 的实际启用条件 | 只确认它是全空壳；未见调用方查 `isKindOfClass:TNFakerCryptor` | **未解**。建议动态检查运行时 `TNCryptor` 实例的真实类 |
| 8 | DES-ECB 的 padding 方式（PKCS#7？） | 未追 `BIO_f_cipher` 的 `BIO_CTRL_CIPHER_GET_*` 分支 | **未解**。ECB + 8 字节块，若明文非 8 倍数必有 padding |
| 9 | Keychain 里 `_keychainName` 的实际取值 | `-initWithKeychainName:` 只存 ivar，调用方在 TN 协议栈的其它类里 | **未解**。可控字符串搜 `service`/`account` 常量 |

---

## 7. 复现脚本清单（均在 `projects/keeta_3_14_200/scripts/`）

| 脚本 | 用途 |
|---|---|
| `rich_dis.py` | `class Rich`：函数边界/PLT 桩/sel 桩/字符串/CFString/selref/classref 表，`rich_dis(fstart,n)` 返回 `(lines, info)`。**注意 `info['constrefs']` 是 5 元组** `(ins_va, target_va, sec_name, imm, bytes)`，`info['strrefs']` 是 3 元组 |
| `static_crypto_extract.py` / `static_crypto_dump.py` / `static_crypto_sizes.py` | 从 objc.json 抽类、打印方法表、打印每方法函数长度 |
| `static_crypto_show.py` | 带注解反汇编任意地址：`static_crypto_show.py <hexaddr...> [--n N] [--raw]` |
| `static_crypto_analyze.py` | `--depth N --code 0/1 --only SELSUB --out FILE` 生成每方法 SUMMARY 摘要 |
| `static_crypto_xrefs.py` | numpy 全量扫 `bl`→PLT 桩，按符号分组列密码学调用点 |
| `static_crypto_xrefva.py` | 给任意 VA 找 `__text` 里的 adrp+add/ldr xref + 所属函数 + 尾窗反汇编（numpy 向量化，秒级） |
| `static_crypto_sbox.py` | 全文件 find 指纹：AES sbox/invSbox/Te0、DES SPtrans、SM4 sbox |
| `static_crypto_sm4.py` | SM4 S 盒/CK 表的 xref 扫描 |
| `static_crypto_orphan_mlist.py` | 定位"方法表被剥离但 method_t 残留"的条目（相对/绝对两种布局） |
| `static_crypto_stripped_imp.py` | 按 `[name, types, imp]` 三 u64 还原被剥离方法的 IMP |
| `static_crypto_rawclass.py` | 直接遍历 `__objc_classlist` 原始结构（验证 objc.json 无遗漏） |
| `static_crypto_categories.py` | 遍历 `__objc_catlist`（288 个）dump 所有 category 方法 |
| `static_crypto_selowners.py` | 跨 10161 类反查 selector 实现者 |
| `static_crypto_strings.py` / `static_crypto_mtg.py` | mtgsig 近邻 / 安全类 header 字符串清单 |
| `static_crypto_kylin.py` | 解析 `__objc_k_kylin`（Kylin IMP 注册表） |

**核心产物**：`artifacts/static_crypto/` 下 `dis_savekey.txt`、`dis_readkey.txt`、`dis_helpers.txt`、`methods_compact.txt`、`crypto_xrefs.txt`、`categories_all.txt`、`task4_mtgsig.txt`、`task5_headers.txt`、`task5b_headers.txt`、`dis_desblk.txt`。

---

## 8. 关键地址速查（给后续动态验证用）

| 用途 | 地址 |
|---|---|
| TNCryptor 类对象 | `0x104eed5f0` |
| TNFakerCryptor 类对象 | `0x104eed578` |
| SAKGuardCommon 类对象 | `0x104e72e90` |
| **DES-ECB 加密** | `0x102873bd0`（`-[NVOpenSSLDesUtil encryptWithString:key:]`） |
| **DES-ECB 解密** | `0x102873cac`（`-[NVOpenSSLDesUtil decryptWithData:key:]`） |
| **DES 密钥派生** | `0x102874f0c`（`+CommonCryptKey`）、`0x102874f60`（`-deviceKey`） |
| **DES 核心** | `0x10085a168`（Feistel）、`0x10085a094`（单块）、`des_SPtrans` @ `0x103721ad0` |
| **RSA 验签 b2key** | `0x102873f84`（`-verifyb2keyData:Signature:`） |
| **RSA 私钥解密 b2key** | `0x102873ee8`（`-decryptCipherData:`） |
| RSA 密钥对生成 | `0x102873dcc`（`-generateRSAKeyPairWithKeySize:`） |
| TNCryptor 唯一的 MD5 | `0x10288529c`（`-md5:`），`CC_MD5` 调用点 `0x1028852e4` |
| 协商响应主处理 | `0x102884234`（`-handlerCreateKeyResponse:keyData:`） |
| Keychain 读 | `0x102884ae4`（`-readKeyFromeKeychain`） |
| Keychain 写 | `0x102885010`（`-saveKenContent2Keychain`） |
| SAKGuardCommon encrypt/decrypt | `0x10033bc14`（call:2）/ `0x10033bd54`（call:3） |
| NativeBridge 分派 | `0x100307340`（`-call:withParam:`） |

---

## 9. 后续建议（动态验证，需另行授权，本报告未执行）

1. Hook `-[NVOpenSSLDesUtil encryptWithString:key:]` 与 `+CommonCryptKey`：打印 key 明文与输入输出，用本地 OpenSSL `des-ecb` + PKCS#7 逐字节对拍 → 一次性闭合 §6#1/#4/#8。
2. Hook `-[TNCryptor handlerCreateKeyResponse:keyData:]`：抓服务端下发的 `b2key` / `signature`，验证 RSA 验签用的公钥来源（是否就是 `-startCreateKeyRequest:tid:` 里上报的那把）。
3. 检查运行时 `TNCryptor` 实例的真实类（`object_getClass`），判定是否走了 `TNFakerCryptor` 降级路径。
4. Hook `-[NVOpenSSLDesUtil deviceKey]` 与 `-keyForPasswordEncrypt` 的返回值，确认设备绑定语义（`GRUDID` 是否等价 IDFV）。
