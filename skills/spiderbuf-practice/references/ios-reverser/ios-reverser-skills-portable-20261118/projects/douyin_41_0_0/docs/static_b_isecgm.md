# static_b_isecgm.md — isecgm / nativeserver 静态全貌（抖音 41.0.0 B 线）

- 目标: `com.ss.iphone.ugc.Aweme` 41.0.0 主 App 的 `isecgm`（445792B）与 `nativeserver`（221184B）两个 Mach-O dylib
- 输入路径: `projects/douyin_41_0_0/ipa/app_bundle/{isecgm,nativeserver}`
- 版本锚点（本文件结论仅对这些 hash 负责）:
  - `isecgm` sha256 = `fd288d904d1086d622e639570ac8cc6dffb2ca6f93d10ec4cb053227ca242d15`，uuid `d70df627-06db-38f8-baac-dd3d766f8abb`，cryptid=0
  - `nativeserver` sha256 = `e8c484857f9801a0cd41f59a60adb0aab461e32064727d4593aec860a2584e5a`，uuid `fecc835b-564f-3554-b65b-b7ffe78af713`，cryptid=0
- 证据分级: **强** = 反汇编/常量字节/导出表直接可见；**中** = 交叉引用/字符串邻域；**弱/UNVERIFIED** = 语义推断
- 复跑脚本: `scripts/static_b_macho_overview.py`（段表/导表/字符串分桶）、`scripts/static_b_isecgm.py`（密码学指纹三连）、`scripts/static_b_isecgm_tables.py` / `_aes.py` / `_aes_ctx.py` / `_bss.py`、`scripts/static_b_objc.py`（ObjC 元数据）、`scripts/static_b_disasm.py`（注解反汇编）
- 产物: `binary_analysis/static_b_overview.json`、`static_b_symbols.json`、`static_b_isecgm.json`、`static_b_nativeserver.json`、`static_b_isecgm_objc.json`、`static_b_isecgm_perm_tables.json`、`static_b_isecgm_strings.json`、`static_b_nativeserver_strings.json`

---

## 0. 结论先行（B 线 isecgm 相关）

1. **isecgm 不是签名壳，也不是 VM/白盒**：它是字节 Infosec 的 **IsecGM 通用密码学库**（mbedTLS 2.1.12 的国密 fork + 自有 IsecGM C API + 同一套源码编出 Android JNI 导出）。**强证据**：533 导出符号全为 mbedtls_*/isec_gm_*/JNI/OBJC IsecGM；代码段熵 6.79、无可执行段外加密；SVC 0 条；无 handler 表（见 §4）。
2. **isecgm 里没有任何完整性/反调试代码**：import 表 59 项只有 Objective-C 运行时（NSData/NSString/NSMutableDictionary/NSCharacterSet/NSNull/NSObject）、libc、libc++；**没有 sysctl / ptrace / dlopen / dyld_* / _dyld_image_count / _sysctl / sysctlby name**；也没有 frida 相关字符串。**强证据**（import 表 + 全串扫描 907 条）。
3. **isecgm 的 AES 表是运行时在 __bss 生成的**（静态提取拿不到 AES S-box/T-table）：`_mbedtls_aes_setkey_enc` 首次调用时用 GF(2^8) 循环 + `__TEXT,__const 0x48720` 的 41 字节种子，在 `__bss 0x574f0/0x57618/0x57718/0x58318/0x58718/0x58f18` 生成表；**全文件搜不到 AES S-box、AES T-table、SHA-256 K、SHA-512 K、SM3 IV**。这是本库唯一的 anti-static 手法（不是白盒，算法仍是标准 AES）。
4. **静态可见的密码学常量表**：SM4 S-box @`__TEXT,__const 0x4ee14`、SM4 CK @`0x4ed94`、Camellia SBOX1-4 @`0x4a338/0x4a438/0x4a538/0x4a638`、恒等 256 表 @`0x48b30`。**SM2/SM3 常量未以标准形式出现在文件里**（SM3 IV/SM3 常量 0 命中 → SM3 相关常量可能在别处或按 32 位 word 形式存放，见 §5 UNVERIFIED）。
5. **AwemeCore 通过 IsecGM 类 + 选择器调用 isecgm**（不是 C 符号直链）：`_OBJC_CLASS_$_IsecGM` 在 AwemeCore 符号表为 **import（t=1, value=0）**，`@rpath/isecgm.framework/isecgm` 在 LC_LOAD_DYLIB 列表；AwemeCore `__objc_methname` 含全套 IsecGM 选择器（sm2/sm3/sm4/encryptMessage/decryptMessage/randomGenerate/getVersion）；代码侧有 CJPayISecEngimaImpl 等 60 处 selref 装载点（见 `static_b_awemecore_xrefs2.json`）。
6. **nativeserver 与签名无关**：22 个导出全是 `LocalServer` 类方法（RTMP/FLV/HTTP 本地服务、录制/推流），无密码学表、无 SVC、无网络签名头字符串。**强证据**：导出表 + 字符串（RtmpServer/RtmpPlayer/RtmpDemuxPlayer/avStuckCheck/keyframes）+ import 表（libc++ std + libc）。

**与主线签名头的关系（重要）**：`x-argus / x-gorgon / x-ladon / x-khronos / x-tt-dt / X-SS-STUB` **在 isecgm 与 nativeserver 里 0 命中**（全串扫描 + `static_b_*_header_needles.json` 均为空）。真正的签名头生成逻辑在 **AwemeCore**，见 `docs/static_b_signature_core.md`；isecgm 在本 App 里扮演的是「给上层提供 SM2/SM3/SM4/AES/RSA 原语」的角色（证据强度：中—选择器引用为强，具体调用链语义为 UNVERIFIED）。

---

## 1. isecgm Mach-O 结构

`lief`/stdlib 解析结果（`binary_analysis/static_b_overview.json`）：

| 段 | vmaddr | vmsize | file_size |
|---|---|---|---|
| __TEXT | 0x0 | 0x54000 | 0x54000 |
| __DATA | 0x54000 | 0x8000 | 0x4000 |
| __LINKEDIT | 0x5C000 | 0x18000 | 0x14D60 |

关键 section（fileoff==VA 因 __TEXT 从 0 开始）:

| section | VA | size |
|---|---|---|
| __text | 0x7E10 | 263088 |
| __stubs | 0x481C0 | 528 |
| __stub_helper | 0x483D0 | 528 |
| __objc_stubs | 0x485E0 | 320 |
| __const | 0x48720 | 26816 |
| __cstring | 0x4EFE0 | 17177 |
| __objc_methname | 0x5334C | 769 |
| __objc_classname | 0x53344 | 7 |
| __objc_methtype | 0x5364D | 163 |
| __unwind_info | 0x536F0 | 2064 |
| __DATA.__const | 0x54198 | 12288 |
| __objc_const | 0x571E8 | 520 |
| __objc_selrefs | 0x573F0 | 80 |
| __objc_data | 0x57468 | 80 |
| __bss | 0x574E0 | 9696 |
| __common | 0x59AC0 | 300 |

- 依赖库: `@rpath/isecgm.framework/isecgm`、Foundation、libobjc、libc++、libSystem、CoreFoundation；rpath `@executable_path/Frameworks`、`@loader_path/Frameworks`。→ 自身是 framework 二进制的 dylib 主体（install name 指向 isecgm.framework）。
- exports 533（本地符号 1145），imports 59，function starts 737，`__mod_init_func` 单条 = **0x2E5FC**。
- `LC_UUID`=d70df627-06db-38f8-baac-dd3d766f8abb，`cryptid=0`（未加密）。

## 2. 导出符号表（533，按族归类）

### 2.1 mbedTLS 2.1.12 国密 fork（几乎全模块可见）

- **AES**：`_mbedtls_aes_init 0x7E10`、`_mbedtls_aes_free 0x7E3C`、`_mbedtls_aes_setkey_enc 0x7E58`、`_mbedtls_aes_setkey_dec 0x8724`、`_mbedtls_aes_encrypt 0x8974`、`_mbedtls_aes_decrypt 0x8D94`；`_mbedtls_aes_self_test`；CFB/CTR/CBC/ECB 模式函数（`_mbedtls_aes_crypt_*`，含 `_mbedtls_aes_crypt_cfb128/ctr/cbc/ecb`）
- **SM2**：`_mbedtls_sm2_init/free/genkey/read_verify/write_sign/read_sign/write_verify/sign/verify/signature_to_der/der_to_signature/encrypt/decrypt/cipher_bin_to_der/der_to_bin/hash_z/hash_e/self_test`（0x41FA4…0x44434 区间）；SM2 曲线名串 `sm2p256r1/sm2p256t1`、签名算法名 `sm2-with-sm3/sha1/sha256/sha512`
- **SM3**：`_mbedtls_sm3 0x45500`、`_mbedtls_sm3_hmac 0x45868`、`_mbedtls_sm3_starts/process/finish/clone/free/init/self_test`（0x44D90…0x45960）
- **SM4**：`_mbedtls_sm4_init/free/setkey_enc 0x46258/setkey_dec 0x46348/crypt_ecb 0x463CC/crypt_cbc 0x46518/self_test`（0x46038…0x46818）
- **RSA**：`_mbedtls_rsa_*` 全套（0x37B8C…0x3CA98）、`_mbedtls_pk_*`、`_mbedtls_pkcs5_*`、`_mbedtls_pkcs12_*`
- **ECC**：`_mbedtls_ecp_*`、`_mbedtls_ecdsa_*`、`_mbedtls_ecdh_*`（含 Curve25519：`_mbedtls_ecdh_gen_public` 等）
- **哈希/HMAC**：md5/sha1/sha256/sha512/ripemd160、`_mbedtls_md_*`、`_mbedtls_hmac_drbg_*`、`_mbedtls_md_info_from_type`
- **其他**：base64、asn1（`_mbedtls_asn1_*`）、oid、pem、x509 相关、cipher、ctr_drbg、entropy、gcm、ccm、camellia（全部 4 张 SBOX 表静态可见）、blowfish、des/des3、arc4、xtea、timing、version、strerror、dhm、pkcs5
- 版本串：**`mbed TLS 2.1.12` @`__cstring 0x52A33`**（强证据；feature 串含 `MBEDTLS_ECP_DP_SM2P256R1_ENABLED`、`MBEDTLS_KEY_EXCHANGE_SM2_ENABLED`、`MBEDTLS_SM2_C`、`MBEDTLS_SM3_C`、`MBEDTLS_SM4_C`、`MBEDTLS_DEBUG_C`、`MBEDTLS_CIPHER_MODE_*`）

### 2.2 IsecGM 自有 C API（ObjC/JNI 的底层）

| 符号 | VA |
|---|---|
| `_isec_gm_version` | 0x29D2C |
| `_isec_gm_random` | 0x29DC8 |
| `_isec_gm_base64_encode` / `_decode` | 0x29ED0 / 0x29FD4 |
| `_isec_gm_sm2_context_free` | 0x2A1D8 |
| `_isec_gm_sm2_genkey` | 0x2A0B8 |
| `_isec_gm_sm2_read_key` / `_write_key` | 0x2A214 / 0x2A4B4 |
| `_isec_gm_sm2_encrypt` / `_decrypt` | 0x2A758 / 0x2A91C |
| `_isec_gm_sm2_sign` / `_verify` | 0x2AB44 / 0x2AD70 |
| `_isec_gm_sm3` / `_isec_gm_sm3_hmac` | 0x2AF24 / 0x2AF8C |
| `_isec_gm_sm4_genkey` / `_encrypt` / `_decrypt` | 0x2AFFC / 0x2B14C / 0x2B428 |
| `_isec_gm_message_encrypt` / `_decrypt` | 0x2B474 / 0x2B830 |

### 2.3 Android JNI 导出（同源码跨平台编译的强证据）

`_JNI_OnLoad 0x3000C`、`_JNI_OnUnload 0x30254`，以及 Java 类映射：
`cn/com/infosec/mobile/isec/` 下 `IsecBase`（createContextNative 0x2DA00 / destroyContextNative 0x2DCE8 / resetNative 0x2DED8）、`IsecCipher`（genKeyNative 0x2E628 / encryptNative 0x2E6D0 / decryptNative 0x2E89C）、`IsecCrypto`（genRandomNative 0x2EA68 / base64EncodeNative 0x2EB20 / base64DecodeNative 0x2ECD8 / messageEncryptNative 0x2EE30 / messageDecryptNative 0x2EFD0）、`IsecHash.HMACHash…`、`IsecHMAC.HMACNative 0x2F274`、`IsecHash.HashNative 0x2F13C`、`IsecKeyPair`（genKeyNative 0x2F41C / importKeyNative 0x2F514 / exportKeyNative 0x2F720 / encryptNative 0x2F908 / decryptNative 0x2FAC8 / signNative 0x2FC88 / verifyNative 0x2FE34）、`Isec.getVersionNative 0x2F0FC`。
→ 说明 IsecGM 是字节内部 **iOS/Android 共用** 的密码学中间层，不是抖音专属签名模块。

### 2.4 iOS ObjC 面（`__objc_classlist 0x571D8` → `__objc_data 0x57468/0x57490`）

**类 IsecGM**（实例方法 14 + 类方法 1，IMP 全部落在 `__text`；types 取自 `__objc_methtype`）：

| 选择器 | IMP | type encoding |
|---|---|---|
| `isNullNSString:` | 0x346D8 | `B24@0:8@16` |
| `encryptMessage:withPublicKey:withError:` | 0x347B0 | `@40@0:8@16@24^q32` |
| `decryptMessage:withError:` | 0x348D4 | `@32@0:8@16^q24` |
| `randomGenerateWithLength:withError:` | 0x349B0 | `@28@0:8i16^q20` |
| `sm2GenerateKeyWithDerEncode:withError:` | 0x34A60 | — |
| `sm2EncryptMessage:withPublicKey:withDerEncode:withError:` | 0x34BFC | — |
| `sm2DecryptMessage:withPrivateKey:withError:` | 0x34DA4 | — |
| `sm2SignMessage:withPrivateKey:withDerEncode:withError:` | 0x34F88 | — |
| `sm2VerifyMessage:withPublicKey:withSign:withError:` | 0x35130 | — |
| `sm3DigestMessage:withError:` | 0x352C8 | — |
| `sm3HMACMessage:withKey:withError:` | 0x353C0 | — |
| `sm4GenerateKeyWithError:` | 0x35504 | — |
| `sm4EncryptMessage:withKey:withIV:withMode:withPadding:withError:` | 0x355BC | `@56@0:8@16@24@32i40i44^q48` |
| `sm4DecryptMessage:withKey:withIV:withMode:withPadding:withError:` | 0x35760 | — |
| `+getVersion` | 0x34784 | `@16@0:8` |

`+getVersion 0x34784`：`bl _isec_gm_version(0x29D2C)` → `objc_msgSend$stringWithUTF8String:`；`_isec_gm_version 0x29D2C` 懒初始化版本串到 `__bss 0x598A0`（`mov w8,#0xa; mov w10,#9; mov w9,#0x7e7`，具体拼接未逐字节还原 → UNVERIFIED）。

### 2.5 反射/辅助层（导出但非公开 API）

`_get_object_{int,long,string,boolean,byte_array,field,string_array}`、`_set_object_{...}`、`_object_set_new/add/to_array`、`_object_get_{object_array,set_array}`、`_get_isec_context_handle`、`_crypto_cipher_config_object_get`、`_get_isec_enum_object_ordinal`、`_jni_catch_exception`、`_jni_string_transform_utf8_to_gbk`、`_printHexData`、`_get/_set_byte_array_output_stream`、`_pk_parse_key_pkcs8_encrypted_der`；全局 `_g_spSetKeyPair 0x59AC0`、`_g_mutexKeyPair 0x59AD8`、`_g_classKeyPair 0x59B18`。
→ 说明 JNI/ObjC 包装层用「通用对象反射 + ByteArrayOutputStream」模式传参（与 Android 侧 Java 对象桥接设计一致）。

## 3. 初始化/入口

- **`__mod_init_func` 唯一一条 = 0x2E5FC**（构造函数）：
  ```
  0x2e5fc  adr  x1, #0x59ac0        ; g_spSetKeyPair 附近
  0x2e600  nop
  0x2e604  str  xzr, [x1, #0x10]    ; 0x59ad0 (g_mutexKeyPair 区)
  0x2e608  mov  x8, x1
  0x2e60c  str  xzr, [x8, #8]!
  0x2e610  adr  x0, #0x2d9d8
  0x2e614  nop
  0x2e618  str  x8, [x1]            ; *(0x59ac0) = &0x59ac8
  0x2e61c  adr  x2, #0
  0x2e620  nop
  0x2e624  b    #0x481e4            ; __stubs[?] -> 通常 __cxa_atexit
  ```
  语义：注册全局单例的析构（`__cxa_atexit`），并初始化 `g_spSetKeyPair` 链表/空指针。**强证据**（指令序列），atexit 目标符号名未解析（UNVERIFIED，`__stubs` index 需 dyld bind 表）。
- 没有 `LC_MAIN`（是 dylib）；加载即完成静态初始化，无额外延迟初始化表。

## 4. 密码学实现细节与「非 VM / 非白盒」证据

### 4.1 AES：表在 __bss 运行时生成（唯一 anti-static 手法）

`_mbedtls_aes_setkey_enc 0x7E58`（反汇编）：
- `adrp 0x57000; ldrb w9,[x8,#0x4e0]` → 检查 `__bss 0x574E0` 一次性标志
- 未初始化则进入 0x7ED4 起：在栈上构建 GF(2^8) 的 log/exp 表（256 轮、多项式 **0x1b**）
- 从 **`__TEXT,__const 0x48720` 拷贝 41 字节种子** 到 `__bss 0x574F0`（指令：`ldr q0,#0x48720; ldr q1,#0x48730; ldr d0,#0x48760; stp…; strb #0x63,[x9,#0x28]`）
- 种子字节（0x48720..0x48770）:
  ```
  01000000 02000000 04000000 08000000 10000000 20000000 40000000 80000000
  04ffffff 05ffffff 06ffffff 07ffffff 00ffffff 01ffffff 02ffffff 03ffffff
  1b000000 36000000 44416ac2 d1f53c58
  ```
  → 即 GF(2^8) exp 表基准 + 0x1b 多项式 + 一个 64 位种子（0xd1f53c58c26a4144 形式，可能是表扰动/排序种子 → UNVERIFIED）
- 生成表落点 `__bss 0x57618 / 0x57718 / 0x58318 / 0x58718 / 0x58F18`（对应 AES S-box/T-table/逆表；具体用途见反汇编）：
  - `_mbedtls_aes_encrypt 0x8974`：`adr x10,#0x58718; adr x9,#0x58F18; ldr w4,[x9, w4,uxtw #2]`（查表）
  - `_mbedtls_aes_decrypt 0x8D94`：`adr x9,#0x58318; adr x15,#0x57718`
  - `_mbedtls_aes_setkey_dec 0x8724`：引用 `0x574F0/0x57518/0x58318`
  - `_mbedtls_aes_init 0x7E10`：`memset(ctx,0,0x120)`（AES ctx=0x120=288B）
- **静态文件里搜不到 AES S-box / AES T-table / SHA256 K / SHA512 K / SM3 IV**（`static_b_isecgm.py` 指纹，0 命中）→ 只有运行时 dump 才能取到 AES 表；这是**抗静态提取**，但 AES 仍是标准算法（mbedtls 2.1.12 代码结构、RoundKey 行为与 T-table 查表方式未变动）。
- 无 ARMv8 密码扩展指令（AESE/AESD/AESMC/AESIMC/PMULL/SHA256H/SM3/SM4 计数全 0）；无 `MBEDTLS_AESCE_C`/`AESNI`/`PADLOCK` 特性串。

### 4.2 静态常量表（256 字节置换表扫描 `static_b_isecgm.py` + `static_b_isecgm_perm_tables.json`）

| VA | 内容 | 证据 |
|---|---|---|
| 0x48B30 | 恒等表 00 01 02 … ff | strong |
| 0x4A338 | Camellia SBOX1（head `70 82 2c ec b3 27 c0 e5`） | strong（与 Camellia 标准 SBOX1 一致） |
| 0x4A438 / 0x4A538 / 0x4A638 | Camellia SBOX2/3/4 | strong |
| 0x4EE14 | **SM4 S-box**（head `d6 90 e9 fe …`） | strong（SM4 标准 S-box 完全匹配） |
| 0x4ED94 | **SM4 CK[0..]**（`00070e15…` 前 4 字节匹配） | strong |

### 4.3 「无 dispatcher / 无 VM / 无 handler 表」的可证伪证据

| 判据 | 结果 | 证据 |
|---|---|---|
| 大 handler 表（如 64/256 项指针表） | **无** | `static_b_isecgm.json → text_pointer_tables` 仅 10 处，全部为 8–10 项小表（如 `__TEXT,__const 0x4CF28` count=8 first=0xE100；`__DATA,__const 0x557A0…0x55A08` 各 count=8；`0x56DB8` count=10）→ 均为 mbedtls 的 `md_info`/`cipher_info` 静态结构表 |
| 间接跳转 dispatcher（`br x` 到寄存器表） | **看不到字节码解释器** | 反汇编 __text 未见 `ldrh + br` 类调用表模式；__text 是 mbedtls 常规代码 |
| SVC 系统调用 | **0 条** | 全 __text 扫描（`static_b_isecgm.json → svc`） |
| 高熵白盒数据段 | **无** | 段熵 __text 6.79、__const 6.66；无 >0x10000 的高熵 blob |
| 输入字符串解密/字节码 | 无 | 无 `vm_*`/`interp` 类符号；无自修改代码段（无 `__TEXT_EXEC` 权限异常；段权限见 overview） |

→ **结论（强）**：isecgm 内部不存在 OLLVM 字节码 VM（与 awemels-tc-vm-anatomy.md 中 JS 侧 tc VM 不同源），也不存在白盒 AES/SM4 查表（SM4/Camellia 是标准表，AES 表运行时生成）。

## 5. 完整性/反调试检测面（本库内）

- **无**：import 表不含 `sysctl`/`ptrace`/`dlopen`/`dyld_*`/`_dyld_image_count`/`task_info`/`vm_region`/`sysctlby name`/`proc_pidpath`；无 `frida`/`cycript`/`substrate`/`/usr/sbin/frida-server` 等字符串；无 `__RESTRICT`/`__restrict` 段。
- 仅有的「运行环境相关」代码：`alarm()`/`signal()`（mbedtls timing 模块的 `mbedtls_timing_set_delay` 实现，`_mbedtls_timing_alarmed` 全局 0x59B20）、`gettimeofday`、`pthread_mutex_*`、`fopen/fread/fclose`（`/dev/urandom` 熵源 @`0x4FB1B`；mbedtls entropy 的 `mbedtls_platform_entropy_poll`）。
- 若线上观察「hook IsecGM 后 App 退出」，静态层面的可能来源**不在 isecgm 内**，需在 AwemeCore/设备侧定位（本节记录：isecgm 自身无自检代码，**强证据**）。注意：这不等于「无风险」——检测可能在调用方（AwemeCore）或服务端。

## 6. 与 AwemeCore 的交互面（只读引用，证据来自 `static_b_awemecore_*` 产物）

1. **动态链接**：AwemeCore 的 LC_LOAD_DYLIB 含 `@rpath/isecgm.framework/isecgm`（文件偏移 0x452F 附近的 load-command 字符串）；同簇还有 `vc1enc.framework/bytevc1enc`、`@rpath/libvcn.framework/libvcn`。
2. **类引用**：`_OBJC_CLASS_$_IsecGM` 在 AwemeCore symtab 为 import（t=1, value=0, symstr off 0x3BB3B17E）。
3. **选择器引用**：AwemeCore `__objc_methname 0x2EEFD3xx–0x2EEFD5xx` 出现 IsecGM 全套选择器（`sm2EncryptMessage:…`、`sm2SignMessage:…`、`sm4EncryptMessage:withKey:withIV:withMode:withPadding:withError:`、`sm3DigestMessage:withError:`、`encryptMessage:withPublicKey:withError:`、`decryptMessage:withError:`、`getVersion` 等 11+）；`static_b_awemecore_xrefs2.json` 记录 59 条 selref 装载点。
4. **高价值调用方（强，来自 ObjC 方法表 + selref xref）**：
   - `CJPayISecEngimaImpl`（收银台）：property `engimaEngine T@"IsecGM",&,N,V_engimaEngine`（原拼写 enigma→engima）；方法 `encryptWith:errorCode: 0x1EC3D818`、`decryptWith: 0x1EC3DCC4`、`encryptDataToBinary: 0x1EC3EE3C`、`generateSM4KeyDataWithError: 0x1EC3FD04`、`sm4Encrypt:key:errorCode: 0x1EC3FD80`、`sm4Decrypt:key:errorCode: 0x1EC40190`、`p_customEncryptWith: 0x1EC3E264`、`p_customDecryptWith: 0x1EC3F948`；类方法 `+getEngimaProtocolBy: 0x1EC3D28C`、`+getEngimaProtocolBy:useCert: 0x1EC3D290`、`+oneKeyAssemble 0x1EC3D2F8`、`+shouldOneKeyAssemble 0x1EC3D3BC`、`+globalSM4KeyData 0x1EC3D484`、`+sharedMutexLock 0x1EC3D538`、`+disableEncryptLock 0x1EC3D410`。selref 装载点密集（0x1EC3D4FC/0x1EC3D938/0x1EC3DDB8/0x1EC3E3xx/0x1EC3EFxx/0x1EC3Fxxx/0x1EC40xxx），槽：sm4GenerateKey 0x39407218、sm4EncryptMessage 0x39407210、sm4DecryptMessage 0x39407200、sm3DigestMessage 0x394071E8、sm3HMACMessage 0x394071F0、sm2SignMessage 0x394071D8、sm2VerifyMessage 0x394071E0、sm2EncryptMessage 0x394071D0。
   - 其它：`encryptPWD:` 槽 0x38F47BB0（site 0x1E7B57A0/0x1E7B9D0C/0x1EC91A6C/0x1ED098E0/0x1ED0F6C8）、`encryptMoodSwing:` 槽 0x38F47BA8、`encryptMediaDataToBinary:iSecCert:enigmaVersion:` 槽 0x38F47B98、`decryptLivePhotoVideo:` 槽 0x38EEF350、`+getVersion` 槽 0x38FB5010（14 处 site）。
   - 另有属性类型 `T@"IsecGM",&,N,V_sec`（属性名 `_sec`）的宿主类未定位（`static_b_isecgm_prop_hosts.py` 在 `static_a_objc_all.json` 中 "IsecGM" 0 命中，说明 static_a dump 未保留 property 字符串或字段在别处）→ **UNVERIFIED**。
5. **isecgm 未被 AwemeCore 以 C 符号直链**：AwemeCore imports 10728 项里没有 `_isec_gm_*`（它是 dylib 的 ObjC 类）；因此动态 hook 选 IsecGM ObjC 方法（或 hook isecgm 内部导出函数）两条路都可。

## 7. nativeserver（221184B）——不是签名模块

- Mach-O：arm64 DYLIB，imagebase 0，ncmds 少；段 `__TEXT 0x28000(vmsize 0x28000 fs 0x28000)`、`__DATA 0x28000(vmsize 0x4000 fs 0x4000)`、`__LINKEDIT 0x2C000(fs 0xA000)`；`__text 0x4000(125820)`、`__stubs 0x22B7C`、`__cstring 0x24398(5874)`、`__const 0x25A90(1140)`、`__DATA.__const 0x284B8(1256)`、`__bss 0x28A78(10744)`。
- exports **22 个，全部为 C++ `LocalServer` 类方法**（无 C/ObjC 导出）：

| 方法 | VA |
|---|---|
| `LocalServer::getHttpUrl()` | 0x73C0 |
| `LocalServer::getRtmpUrl()` | 0x6CE8 |
| `LocalServer::getFlvUrl()` | 0x71C8 |
| `LocalServer::getVersion()` | 0x8A50 |
| `LocalServer::startServer()` / `stopServer()` | 0x7764 / 0x7AE4 |
| `LocalServer::closeSession(char const*)` | 0x7E58 |
| `LocalServer::setServerType(int)` / `setDefaultPort(int)` | 0x86D8 / 0x6AF4 |
| `LocalServer::setServiceName(char const*)` | 0x852C |
| `LocalServer::setAudioProfile(int×5)` / `setVideoProfile(int×5)` | 0x8320 / 0x8124 |
| `LocalServer::setHttpServerDir(char const*)` | 0x75B8 |
| `LocalServer::setRecorderStatus(int)` | 0x7F58 |
| `LocalServer::setServerListener(ILocalServerListener*)` | 0x68FC |
| `LocalServer::setAuthorizationState(bool)` | 0x88A4 |
| `LocalServer::sendData(int,char const*,long×4)` | 0x851C |
| `LocalServer::LocalServer()` / `~LocalServer()` | 0x6730 / 0x641C |
| `CallBack::setListener(ILocalServerListener*)` | 0x40B8 |

- imports 168：libc++（std::string/ostream/mutex/condition_variable/chrono/random_device/__next_prime/to_string）+ libc（socket/线程/内存）；无 Security/CryptoKit/CommonCrypto/boringssl 依赖。
- 字符串（358 条）：`RtmpServer`、`RtmpPlayer`、`RtmpDemuxPlayer` 类型名；`video stuck detected, delay ` @0x249B0、`audio stuck detected, delay ` @0x24A78、`avStuckCheck` @0x249A3、`keyframes` @0x25556、`/dev/urandom` @0x24E77、`DEBUG`、`milliSeconds`；**无** x-argus/x-gorgon/x-ss-* 等签名串。
- 密码学指纹：无 S-box、SVC 0、text 指针表仅 1 处（`__const 0x285F0` count=9 first 0xE2DC）、__text 熵 6.47。
- `__mod_init_func` 单条 = 0x12A00。
- **结论（强）**：nativeserver = 本地 RTMP/FLV/HTTP 服务（录制/直播推流/播放），与请求签名无关；B 线不需要继续深挖（若要研究录屏推流可另开线）。

## 8. 复跑与产物对照

| 结论 | 复跑命令 | 产物 |
|---|---|---|
| 段表/导出/字符串分桶 | `.venv\Scripts\python.exe projects/douyin_41_0_0/scripts/static_b_macho_overview.py` | `binary_analysis/static_b_overview.json`、`static_b_symbols.json`、`*_strings.json` |
| 密码学指纹/SVC/指针表/熵 | `.venv\Scripts\python.exe projects/douyin_41_0_0/scripts/static_b_isecgm.py` | `static_b_isecgm.json`、`static_b_nativeserver.json` |
| AES 表生成/__bss 引用 | `… static_b_isecgm_aes.py`、`static_b_isecgm_aes_ctx.py`、`static_b_isecgm_bss.py` | 控制台（关键地址记录于本文） |
| IsecGM ObjC 方法表 | `… static_b_objc.py projects/douyin_41_0_0/ipa/app_bundle/isecgm --out …` | `static_b_isecgm_objc.json` |
| 任意地址注解反汇编 | `… static_b_disasm.py --binary projects/douyin_41_0_0/ipa/app_bundle/isecgm --start 0x7E58 --len 0x200` | 控制台 |

## 9. 未解 / UNVERIFIED（字段级）

1. `__mod_init_func 0x2E5FC` 的 atexit 目标符号名（`__stubs 0x481E4` 的 dyld bind 未解析）——不影响语义判断。
2. `_isec_gm_version 0x29D2C` 返回的版本字符串具体值（`__bss 0x598A0` 运行期拼接，静态只看到数值常量 0x0A/0x09/0x7E7）；推断为 `x.y.z` 形式。
3. `__bss` 表生成的「种子 0xd1f53c58c26a4144」用途（表扰动/排序）未逐指令还原；AES 算法本身判定为标准 mbedtls AES（T-table）——若需逐字节对拍，动态 dump `__bss 0x57618..0x58F18`。
4. 属性类型 `T@"IsecGM",&,N,V_sec` 的宿主类（AwemeCore ObjC property 全量 dump 未含该串；可能来自 static_a dump 的截断/其它二进制）。
5. 是否所有 AwemeCore 的 SM2/SM3/SM4 调用都走 IsecGM（还是也有自实现，如 tc 容器用 AES/SHA-512 自实现）→ 静态看 tc 容器**不经过 isecgm**（AwemeCore 自有 AES T-table + SHA-512 常量表），见 `docs/static_b_signature_core.md` §tc。
