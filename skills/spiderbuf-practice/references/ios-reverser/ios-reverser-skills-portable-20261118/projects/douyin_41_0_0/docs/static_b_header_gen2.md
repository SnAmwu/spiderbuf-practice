# static_b_header_gen2 — 抖音 41.0.0 AwemeCore 签名请求头「值生成」第二轮静态取证

- 样本：`projects/douyin_41_0_0/ipa/app_bundle/AwemeCore`（1,036,201,232 B，MH_DYLIB，cryptid=0，已 strip）
- 目标：定位 `x-ss-stub / x-gorgon / x-helios / x-medusa / x-argus / x-ladon`（及 `x-khronos`）的**值生成函数 + 调用链 + 输入 + 算法/容器**；给出 TTNet 原生写头 ABI、x-ss-stub 静态调用点、加密字符串/VM 现状、动态验证计划。
- 方法：纯静态（禁止联网/连设备）。工具：`scripts/static_b_hdrgen2.py`、`scripts/static_b_disasm.py`、`scripts/static_b_imports.py`（本任务内新增/扩展，见 §10）。证据锚点全部给「文件偏移 = VA」，可直接在二进制里复核。
- 交付同日产物：`binary_analysis/static_b_header_gen2.json`（机器可读证据包）。

## 0. 结论速览

| 头 | 名字字面量位置 | 值生成函数 | 算法/容器 | 置信度 |
|---|---|---|---|---|
| **x-ss-stub** | `X-SS-STUB` cstring `0x2B379B2F`（写点 `0x12E54088`）；小写 `x-ss-stub` `0x2B6742A4`（35 项名单第 11 项 + 第二路径 `0x14C882B0`） | **`0x12E53500`**（TTNet `TTHttpTaskChromium.mm` TU）；算法叶子 **`0x12E2452C` `+[TTNetworkUtil md5Hex:]`**；第二路径 **`0x14C88250`**（自行 `_MD5`） | 大写 MD5(body) = `CC_MD5` + `%02X` 循环 16 次；body = multipart form `finalFormDataWithHttpRequest:`，无 form 退化为 `NSURLRequest.HTTPBody`；写入走 TTNet C++ `request->vtbl[0x68]` | **A** |
| x-gorgon | 仅 `0x2B68A60A`，唯一代码引用 = 35 项名单构造器 `0x12ECFDA0` | **未定位**（UNVERIFIED，候选 ms SDK 层，见 §5.4） | 26B（52 hex，首 2B 恒 `84 04`）；写入容器 = TTNet request header | **C** |
| x-helios | **全文件 0 命中**（AwemeCore/isecgm/nativeserver/boringssl/Aweme_stub 全 0） | **未定位**（UNVERIFIED） | 动态 40 字符 b64；名字必为运行时构造/解密/下发 | **C** |
| x-medusa | **全文件 0 命中** | **未定位**（UNVERIFIED） | 动态 ≈495–700B b64 | **C** |
| x-argus | 仅 `0x2B68A624`，唯一代码引用 = 名单 `0x12ECFDD0` | **未定位**（UNVERIFIED） | 动态 4B（如 `05 a2 fa 6a`），末 2B 恒 `fa 6a` → 疑似「2B 常量尾巴 + 2B 变体」，未证实 | **C** |
| x-ladon | 仅 `0x2B68A613`，唯一代码引用 = 名单 `0x12ECFDB0` | **未定位**（UNVERIFIED） | 动态 4B 全 0 → 本版本可能为占位/常量 | **C** |
| x-khronos | 仅 `0x2B68A600`，唯一代码引用 = 名单 `0x12ECFD90` | **未定位**（UNVERIFIED） | 动态 = unix 秒；取 `time()` 的代码面未闭合 | **C** |

> 关键结构性结论：**除 `X-SS-STUB` 大写写点外，其余签名头名在 AwemeCore 内没有任何字面量写点**（§5.1 用全量 adrp xref 证明）。`x-gorgon/x-argus/x-ladon/x-khronos/x-ss-tc/x-ss-dp/...` 的写入只能经过「35 项名单容器」或在别处被运行时拼接。这一条把「继续在镜像里搜头名」这条路正式关掉，后续必须转向 **ms(MetaSec) 层 + 运行时写入 ABI**（§5.4、§8）。

置信度定义：
- **A** = 指令级证据链闭合 + 与动态实测逐字节对拍一致；
- **B** = 指令级证据 + 语义高置信推断，缺一端（例如 helper 符号未解）；
- **C** = 只有字符串/内存结构线索，生成函数或算法未定位（**一律 UNVERIFIED**）。

---

## 1. 校准与基础事实（A 级，必须先读）

### 1.1 VA = 文件偏移（本文件没有 0x100000000 基址）

| segment | vmaddr | fileoff | filesize |
|---|---|---|---|
| `__TEXT` | 0x0 | 0x0 | 0x31DE8000 |
| `__DATA` | 0x31DE8000 | 0x31DE8000 | — |
| `__LYNX__DATA` | 0x3BEC4000 | 0x3B564000 | — |
| `__LINKEDIT` | 0x3BEC8000 | 0x3B568000 | — |

→ 一旦 `vmaddr == fileoff`（前两个 segment 都如此），**任何 VA 直接用 `fseek(va)` 读**。任务包里「offset = vmaddr − 0x100000000」是主 App 可执行文件口径，对 AwemeCore **不成立**；`headers/objc_methods.txt` 里的 IMP（如 `0x12E2452C`）就是可直接用的 VA。

已知节区（本次实测/复核）：`__text` 0x8000（size 0x283CAA14）、`__cstring` 0x2ADDD380、`__objc_methname` 0x2CB87DA0、`__objc_classname` 0x2F219B00、`__got` 0x31DE8000、`__objc_selrefs` 0x38DCABE8、`__objc_classrefs` 0x3950C520、`__cfstring` 0x3434D608、`__objc_data` 0x397FBB48。

LC_FUNCTION_STARTS 的 uleb128 delta 基准是 **image base（=第一 segment vmaddr = 0）**，不是 `__text` 起始 0x8000。用错会整体偏移 0x8000 —— 旧 `static_b_awemecore_xrefs.json` 的 `func_start` 字段就是这么错的（本文件所有函数起点均已用新工具重算）。

### 1.2 索引与既有材料

- `headers/objc_methods.txt`：`Class<TAB>selector<TAB>I|C<TAB>0ximp`，2,072,744 行；`headers/objc_classes.tsv` 134,865 行。
- 既有 docs：`static_b_header_gen.md`（35 项名单初版）、`static_b_signature_core.md`（签名假设清单）、`static_b_isecgm.md`（国密原语库，本任务判为**非生产者**）、`static_a_network_stack.md`、`dynamic_register_chain.md`（动态值形态）。
- 导入符号面（A 级）：`_CC_MD5/_CC_SHA1/_CC_SHA256(+Init/Update/Final)`、`_CCHmac*`、`_MD5`、`_AES_*`、`_EVP_*`、`_PKCS5_PBKDF2_HMAC_SHA1`、`_sec_protocol_options_set_verify_block`、`_OBJC_CLASS_$_IsecGM`；**没有任何 `gorgon/argus/helios/medusa/isec_gm_*` 名字的 C 符号导入**。

---

## 2. TTNet 原生写头 ABI（A 级，本任务最可复用的成果）

### 2.1 唯一实例：`0x12E540F8..0x12E5410C`

```
0x12e540f8  ldr  x8, [x20]        ; x20 = TTNet C++ request 对象
0x12e540fc  ldr  x8, [x8, #0x68]  ; vtable slot +0x68
0x12e54100  add  x1, sp, #0xa8    ; x1 = &std::string(name)   ← 名字
0x12e54104  add  x2, sp, #0x90    ; x2 = &std::string(value)  ← 值
0x12e54108  mov  x0, x20          ; x0 = request 自身
0x12e5410c  blr  x8               ; request->vtbl[0x68](x0, x1, x2)
```

**ABI（供 Frida 直接挂）**

| 寄存器 | 含义 | 说明 |
|---|---|---|
| `x0` | `TTNetRequest*`（C++ 对象） | 本例 = `[holder+0x28]`，holder 为 `0x12E53500` 的入参 |
| `x1` | `std::string*` name | 指向栈上 `std::string`，内容 UTF-8 |
| `x2` | `std::string*` value | 指向栈上 `std::string`，内容 UTF-8 |
| 返回 | 无 | 头名/头值都不经 ObjC `setValue:forHTTPHeaderField:`（与动态一致） |

**为什么不能靠静态把「写头实现函数」直接认出来**（否定结论，写进文档防止后人重做）：
- 全 `__text` 扫 `ldr xT,[xT,#0x68]` + `blr xT` 形态命中 **14,856 处**（`binary_analysis/static_b_vtbl_slot68.json`）→ slot 0x68 是通用容器槽，不构成指纹。
- 只能运行时取：在 `0x12E5410C` 断下时 `[[x0]] + 0x68` 就是真实 setter 指针（§8 H7 的取法）。

### 2.2 写头容器与上下文对象

- `0x12E53500` 的入参 holder：`+0x10` = ObjC 弱引用槽（`_objc_loadWeakRetained` @ `0x175E1E98` 加载），其 `'request'` 选择器（selref `0x391D0DA8`）给出 `NSURLRequest`；`+0x28` = TTNet C++ request；`+0x30` = bool 开关（非 0 走早退日志分支）。
- TTNet 策略/上下文中另有：`+0x358` = 35 项头名容器（`0x12EE5438` 写入，§5.2）、`+0x1349` = bypass bool（`0x12E5DBD0` 里 `w9=0x1349`）、`x19+0x1098` = bypass 配置结构（`0x12E5E940` 返回值 `x21` 即该偏移，§6.5）。

---

## 3. x-ss-stub 完整链路（A 级，已闭合）

### 3.1 生成函数身份

- 函数体 **`0x12E53500 .. 0x12E55104`**（`--func` 实测，next_func=0x12E55104）。
- TU 线索（同函数/同区字符串）：`TTHttpTaskChromium.mm` `0x2B379A15`、`CreateURLFetcherOnNetThread` `0x2B379A81`（另在 `0x12E2167C` 有第二份）→ TTNet 的 `TTHttpTaskChromium` 网络线程创建路径。
- 全函数 `--strrefs` 结果：**只引用一个头名字符串 `X-SS-STUB`**（其余为 ~90 处 cfstring/selref/classref）→ 该函数只写 x-ss-stub 一个签名头（A 级）。

### 3.2 入口与 body 输入（x-ss-stub 的值输入）

```
0x12E53500  ldrb w8,[x0,#0x30]      ; holder+0x30 != 0 → 早退日志（autoreleasePool + stringWithFormat）
0x12E535xx  x23 = x0 + 0x10         ; 弱槽
            bl 0x175E1E98            ; _objc_loadWeakRetained(holder+0x10) → x19
            [x19 'request']          ; selref 0x391D0DA8 → x27 = NSURLRequest
0x12E53F98  [x27 'HTTPBody']         ; selref 0x38DCEC58 → x19
0x12E53FC4  [x27 'form']             ; selref 0x38F83CA0 → x20
0x12E53FE8  if (form == nil) x22 = HTTPBody
0x12E54004  else x22 = [form 'finalFormDataWithHttpRequest:' x27]  ; selref 0x38F72858 → NSData
0x12E54050            [form 'getContentType']                      ; selref 0x38F99DF0 → x25
```

**输入字段**（A 级）：
1. **body 数据**：优先 multipart form 的 `-finalFormDataWithHttpRequest:` 结果；无 form 时退化为 `NSURLRequest.HTTPBody`。
2. 不依赖时间、不依赖设备指纹、不依赖其他头 → x-ss-stub 是**纯 body 强度**的完整性摘要。

> 与动态对拍：lead 5 例实测 `x-ss-stub = uppercase MD5(body)`，且 body = tc 容器。**multipart final form data 正是 tc 容器本体**，两边闭合。

### 3.3 算法叶子：`+[TTNetworkUtil md5Hex:]` @ `0x12E2452C`（A 级）

```
[data 'bytes'] → x20 ; [data 'length'] → x1
bl 0x175E1080 → slot 0x31E0B8B0 = _CC_MD5   ; CC_MD5(bytes, len, digest=sp+8)
[NSString stringWithCapacity: 0x20]         ; 32 字符输出
loop i=0..15:  appendFormat: "%02X" (cfstring 0x3437BF08, selref 0x38E253D8)
stack guard 0x31E053C8 ; 返回 autoreleased 字符串
```

- 16 字节 × `%02X` = **32 字符大写 hex**（无分隔、无前缀）。
- 调用点 `0x12E540B8`：`x0 = TTNetworkUtil`（classref `0x3950E9D8` → `0x39D5FD18`）、`x1 = selref 'md5Hex:'`、`x2 = x22`（body NSData）。
- 同名但不在此路径的第二个实现：`TTDownloadCommonTools +md5Hex:` @ `0x13AA2F00`（下载器用，与本头无关；排除依据：本路径 classref 解析为 `TTNetworkUtil`）。

### 3.4 值 → 容器 → 写入（A 级，完整指令序列）

```
0x12E54084  ldr  x20,[x23,#0x28]                 ; x20 = TTNet C++ request (= [holder+0x38]，因 x23=holder+0x10)
0x12E54088  adrp x1,#0x2B379000 ; add #0xB2F     ; x1 = "X-SS-STUB" (0x2B379B2F)
0x12E54090  add  x0,sp,#0xA8
0x12E54098  bl   0x1255158C                      ; std::string::string(char const*) → name @ sp+0xA8
0x12E540A4  classref 0x3950E9D8 = TTNetworkUtil
0x12E540AC  selref 0x390AA758 → 'md5Hex:'
0x12E540B4  mov  x2,x22                          ; body NSData
0x12E540B8  bl   0x175DEF8C                      ; objc_msgSend(+[TTNetworkUtil md5Hex:body])
0x12E540C0  bl   0x175DEF88                      ; objc_retainAutoreleasedReturnValue
0x12E540C8  selref 0x39428A28 'stringWithFormat:'
0x12E540D4  x2 = cfstring 0x3436C828 = "%@"
0x12E540E0  bl   0x175DEF8C                      ; [NSString stringWithFormat:@"%@", md5hex]（不改变内容）
0x12E540F0  add  x8,sp,#0x90 ; bl 0x12AF028C     ; NSString* → std::string（sret=x8，值 @ sp+0x90）
0x12E540F8..0x12E5410C                            ; §2.1 写头 ABI：request->vtbl[0x68](name, value)
```

- 语义补充：`stringWithFormat:@"%@"` 是**透传**，不改变字符串（A 级：cfstring 已解析为 `"%@"`）。
- 同函数内还有第二处同型虚调用 `0x12E53D78 → blr x8 (0x12E53D88)`（form 相关，未解，UNVERIFIED）。

### 3.5 上层调用链（B/A 混合）

| 层级 | 地址 | 证据 |
|---|---|---|
| 调用者 1 | `0x12E213F0`（函数 `0x12E213CC`，长 0x5B4） | `--bl-to 0x12E53500`；同函数引用 `CreateURLFetcherOnNetThread` 0x12E2167C 与 packager 路径串 → URLFetcher 创建路径 |
| 调用者 2 | `0x1534C270`（函数 `0x1534C25C`，长 0xD4） | 先 `bl 0x12E53500(x19)`；再在 `byte[x19+0x30]==0` 且弱槽非空时 `new(0x18)` 造 functor（vtable `__const 0x323A4C00`，`+0x10=holder+0x50`）→ `[[x19+0x28]]->vtbl[0xC8](&functor)` → functor `vtbl[8]` 释放 → `[[x19+0x28]]->vtbl[0x100]()`；异常表 `__Unwind_Resume` 0x175E1E90。→ **请求回调/完成通知包装**，stub 在其之前算好。 |

`0x12E53500` **没有第三个 BL 调用者**（全 `__text` 扫过）。→ 若要 hook 本头的生产点，钩 `0x12E53500` 或叶子 `0x12E2452C` 即可覆盖全部静态路径。

### 3.6 第二条独立路径 `0x14C88250`（B 级）

```
0x14C88250  x19 = x1
            x0 = x2 ; bl 0x12AD9AD4              ; → slot 0x31E0DBF0 = _MD5(a2, a3, digest @ sp+0x18)
            bl 0x12D93768 (digest)               ; 后续格式化 helper（未解）
            bl 0x157D6C44 → x20
0x14C882B0  x1 = "x-ss-stub" (0x2B6742A4) ; bl 0x157D6C58   ; 0x157D6C58 → slot 0x31E0F268 = std::string::assign(char const*)
            ldrsb [sp,#0x17] / ldr x9,[sp] / csel x1,x9,x21,lt   ; std::string SSO 取值
            bl 0x14CAEC68(x0=x20, x1=value)
            bl 0x157ABCA4(x0=x19, x1=x20)        ; 偏移 this(+0x18) 的访问器 thunk
            bl 0x157ABDB4                        ; 清理
```

- 该函数**没有 BL 调用者** → 只可能经 vtable/函数指针回调（UNVERIFIED）。
- 它用 **openssl `_MD5`**（不是 CommonCrypto），并且把值写进一个**按小写名 `x-ss-stub` 索引的容器**——与主路径（大写 `X-SS-STUB` + TTNet request）不是同一容器。**推断**：这是 TTNet 内部 header map / 元数据缓存，主路径与它可能分别对应「wire header」和「内部可观测 map」。区分实验见 §9 E4。

---

## 4. 其余签名头：静态证据面（为什么必须转运行时）

### 4.1 全量 adrp xref 的硬结论（A 级否定）

对 30 个目标串做全 `__text` ADRP+ADD/LDR 扫描（`binary_analysis/static_b_awemecore_xrefs.json` 复核 + 本轮重跑）：

| 头名 | VA | 代码引用点 | 结论 |
|---|---|---|---|
| x-ss-tc | 0x2B68A5C6 | 仅 `0x12ECFD40` | 只在 35 项名单构造器内 |
| x-ss-dp | 0x2B68A5CE | `0x12ECFD50` + **`0x12DFEE14`** | 名单 + 一处真实写入点 |
| x-tt-bypass-dp | —（未单列 VA） | 仅名单 `0x12ECFD60` | 同上 |
| x-ss-req-ticket | 0x2B68A5D6 | 仅 `0x12ECFD70` | 同上 |
| x-vc-bdturing-sdk-version | 0x2B68A5E6 | 仅 `0x12ECFD80` | 同上 |
| x-khronos | 0x2B68A600 | 仅 `0x12ECFD90` | 同上 |
| x-gorgon | 0x2B68A60A | 仅 `0x12ECFDA0` | 同上 |
| x-ladon | 0x2B68A613 | 仅 `0x12ECFDB0` | 同上 |
| x-tython | 0x2B68A61B | 仅 `0x12ECFDC0` | 同上 |
| x-argus | 0x2B68A624 | 仅 `0x12ECFDD0` | 同上 |
| X-SS-STUB（大写） | 0x2B379B2F | `0x12E54088` | **真实写点（§3）** |
| x-ss-stub（小写） | 0x2B6742A4 | `0x12ECFC50` + `0x14C882B0` | 名单 + 第二路径（§3.6） |
| x-helios / x-medusa | — | **0 命中**（5 个随包二进制 + 旧运行时 853 模块内存扫描） | 名字不在镜像 |

### 4.2 35 项头名名单（全表，A 级；构造器 `0x12ECFB34`，唯一 BL caller `0x12EE5480`）

同一函数内还有一处 `__cstring "1"` @ `0x12ECFB88`（疑似版本/初值串，UNVERIFIED）。

| # | 名称 | VA | # | 名称 | VA |
|---|---|---|---|---|---|
| 1 | x-bd-client-key | 0x12ECFBA8 | 19 | x-tt-trace-id | 0x12ECFCD0 |
| 2 | x-bd-lanusk | 0x12ECFBC0 | 20 | x-tt-trace-log | 0x12ECFCE0 |
| 3 | x-bd-kmsv | 0x12ECFBD0 | 21 | x-client-ip-v4 | 0x12ECFCF0 |
| 4 | x-bd-lanusv | 0x12ECFBE0 | 22 | x-tt-bp-v4 | 0x12ECFD00 |
| 5 | x-common-params-v2 | 0x12ECFBF0 | 23 | transaction-id | 0x12ECFD10 |
| 6 | tt-cold-start | 0x12ECFC00 | 24 | bypass-boe | 0x12ECFD20 |
| 7 | tt-config-updated | 0x12ECFC10 | 25 | x-tt-request-tag | 0x12ECFD30 |
| 8 | tt-config-version | 0x12ECFC20 | 26 | x-ss-tc | 0x12ECFD40 |
| 9 | tt-tnc-etag | 0x12ECFC30 | 27 | x-ss-dp | 0x12ECFD50 |
| 10 | tt-tnc-canary | 0x12ECFC40 | 28 | x-tt-bypass-dp | 0x12ECFD60 |
| 11 | **x-ss-stub** | 0x12ECFC50 | 29 | x-ss-req-ticket | 0x12ECFD70 |
| 12 | x-ab-id | 0x12ECFC60 | 30 | x-vc-bdturing-sdk-version | 0x12ECFD80 |
| 13 | x-tt-store-idc | 0x12ECFC70 | 31 | x-khronos | 0x12ECFD90 |
| 14 | x-tt-store-region | 0x12ECFC80 | 32 | **x-gorgon** | 0x12ECFDA0 |
| 15 | x-tt-store-region-src | 0x12ECFC90 | 33 | **x-ladon** | 0x12ECFDB0 |
| 16 | x-tt-store-region-did | 0x12ECFCA0 | 34 | x-tython | 0x12ECFDC0 |
| 17 | x-tt-store-region-uid | 0x12ECFCB0 | 35 | **x-argus** | 0x12ECFDD0 |
| 18 | x-tt-local-region | 0x12ECFCC0 | | | |

- 调用链：`0x12EE4FC0` → `bl 0x12EE5438`（请求上下文 `+0x358` 策略容器 + 8 次 `bl 0x12EE59E4` 注册 + 两处 `bl 0x12F01FEC`）→ `bl 0x12EE5480` → `bl 0x12ECFB34`（循环 0x23=35 次 `std::string` ctor）→ `bl 0x12ECFE3C` → `bl 0x12E5EA98`（容器插入；`0x12E5EA98` 有 12 个 BL caller）。
- **语义未知（H10，UNVERIFIED）**：名单里既有签名头（x-gorgon/x-argus/x-ladon/x-khronos/x-ss-*）又有配置/region/trace 头（tt-config-version、x-tt-store-region、x-tt-trace-id…），横跨两类，所以它**不是**「签名头白名单」这么简单，更像「TTNet 原生层自管头名集合」（用于去重/过滤/回填/日志标注之一）。
- 重要观察：`x-helios / x-medusa` **不在这 35 项里** → 这两个头是**名单之外的新一代签名字段**，与 gorgon 家族不是同一注册批次。这解释了为什么它们在镜像里连名字都没有。

### 4.3 名单的消费侧（UNVERIFIED）

- `0x12EE5438` 把容器塞进请求上下文 `+0x358`，本文件内没有第二处 adrp 引用这些名字 → 消费方只能通过 `+0x358` 容器读写（不重新引用字面量）。
- 因此**静态无法**把某个写头函数与这些名字对应起来；必须运行时在写头 ABI 处观察（§8）。
- 区分实验 E1/E2（§9）：hook 名单插入点 + hook 写头 ABI，比对「名单内名字是否都出现」「名单外名字（x-helios/x-medusa）是否出现」。

---

## 5. ms(MetaSec) SDK 层测绘（未解头的唯一合理候选区）

### 5.1 ObjC 包装类 `MSManagerML`（29 方法，A 级 IMP 表）

> 判定：这是 AwemeCore 内 **MetaSec(ms) SDK 的 ObjC 包装/门面**，是 x-gorgon/x-argus 类「风险签名」最可能的上层入口（C 级假设，UNVERIFIED）。

| 方法 | IMP | 备注 |
|---|---|---|
| `-initWithAppID:` | 0x795D794 | 初始化入口（走 superrefs 0x395B9988） |
| `-initWithConfig:` | 0x795D844 | |
| `-setDeviceID` / `-setBDDeviceID` / `-setInstallID` / `-setIDFA` / `-setSessionID` / `-setChannel` / `-setMode` | 0x795F360 / 0x795F498 / 0x795F564 / 0x795F630 / 0x795F724 / 0x795F7F0 / 0x795F42C | 指纹/会话输入 |
| `-setMsSettingConfig` / `-setCustomInfo` / `-setCustomInfoWithOverrideOption` | 0x795F8E4 / 0x795FB94 / 0x795FC50 | 配置/自定义信息 |
| `-queryMsRiskInfo` | 0x795FF2C | 风险查询（内部调 `shareInstance` + `setMsBundleCallback:block:`） |
| `-getFeatureHash:Body:` | **0x796074C** | **最像「按特征+body 出签名」的入口**；入参校验 `isKindOfClass:NSString` + `length >= 8` |
| `-getReportRaw:customInfo:mode:` | 0x7960360 | 原始上报数据 |
| `-reportForScene:` / `-report:toHost:` | 0x796019C / 0x79601B0 | |
| `-postEventMessage:` / `-versionInfo` / `-isGameType` / `-logWithGame` / `-whoisGame:withType:` | 0x7960078 / 0x7960008 / 0x7960A18 / 0x7960B14 / 0x7960B1C | |
| `+get:` / `+setABSwitch:` / `+getHMDCrashCallback` / `+enableVmpStackTrace` / `+safeVersionInfo` | 0x795D528 / 0x795D6DC / 0x795D6EC / **0x795D6F8** / 0x7960D80 | **`+enableVmpStackTrace` 证明 ms SDK 内含 VMP** |

### 5.2 初始化链 `AWESecurityMSSDKInitTask`（A 级）

```
+[AWESecurityMSSDKInitTask execute] @ 0x13013620 (0x40B):
  x0 = hts_get_protocol(objc_protorefs 0x394F7A50)      ; 0x12505FAC
  bl 0x175DEF88 (retainAutoreleased)
  x1 = selref 0x39204D60 → 'securityMSSDKInit'
  bl 0x175DEF8C (objc_msgSend) → [proto securityMSSDKInit] → release
```
- `-securityMSSDKInit` 由某个协议实现类提供（**实现类未定位，UNVERIFIED**）；`hts_get_protocol` 的入参是 objc_protorefs 表项，运行时读它即可拿到 protocol 名与实现类（§8 H13）。

### 5.3 反射型接口名（A 级数据引用，代码引用 0 命中）

`__cstring` 里成簇出现（`0x2B362F81` 起）：`BDUGSecGuardInterface`、`BDMetaSecInterface`、随后 `TTAccountChannelAdaptor`、`registerChannel`、`-[TTAccount tr…`。
→ 这三个名字**没有任何 ADRP 代码引用**（`--adrp-to` 全 0），但有其 cfstring/data 引用（`__cfstring 0x3443A7D8 / 0x3443A7F8`）。**推断**：通过 `NSClassFromString`/`objc_getClass` 类级反射使用（B 级），这也是为什么静态搜不到它们的「调用链」。同样情形：`metasecClass` 0x2E4AFFE5（`__objc_const 0x376D0EC8` + selref `0x390B1808`）、`MetaSec` 类名 0x2F3517A2。
`BDMetaSecInterface` 作为**协议名**存在时，`-securityMSSDKInit` 的绑定实现类极可能就是继承/实现它的类（UNVERIFIED）。

### 5.4 metasec C 模块 TU（`0x78E2054 .. 0x78E4FF4`，约 120 个小函数，A 级定位）

- 代码引用：`METASEC` `0x78E37A4`（函数 `0x78E375C`）、`ms_config.h` `0x2B34241B`、`HTTP_CALLBACK` `0x78E2F00`（函数 `0x78E2ED8`）、`WS_CALLBACK` `0x78E2F78`。
- 同族 cstring 簇 `0x2B3423D0..`：56 字符 b64 串 `CvDbZKSXznFU8upSvy7+lEAy4bz+NyTxIQXguUnO/wuYv1vS7r95PKfIhqM6N`、`METASEC`、`%s:%d`、`ms_config.h`、`HTTP_CALLBACK`、`WS_CALLBACK`、单字符/双字符键（`r/dot/a/b/c/.../ghcv/`）、`v24@?0@"NSError"16` 等 ObjC 类型串 → 典型「日志/回调/配置 key」代码簇。
- `0x78E2C18` 引用常量：`'50'`(0x78E2C48)、`'3019'`(0x78E2C68)、**68 字符 b64** `N0y5n/emQ9JRtz0UIOYEPzL1v8Bz31f7tSA39XuGTYWB2ey2VWOREcPtQ6gNVRGIORRY7`(0x78E2C90)、`'51'`、`'59'` → 像「构建 ID / 通道号 / 加密载荷」。
- `0x78E2758` 引用 `__DATA` 大 blob（起步字节 `eccc cf03 7f95 b51d d1f0 2256 5b71 43b5 7c12 aea9 37a3 0b15 3fd0 5305 db5b 0f1e e243 b2fb 57c5 7d29 f038 e600 2b…`）+ `__cstring "URL"` → 疑似内嵌密文/表。
- `0x78E45CC / 0x78E4FC0` 引用 `__TEXT,__const`：`0x82903d3e30e457422fea20b0eadfb13338211bb3f4e9c500`（另 `0x0082903d3e…`）→ 未解常量表。
- **未定位到 x-gorgon 等值的具体生成函数**（C 级）。ms SDK 主体很可能在此 TU 的 vtable/回调里，或已被 VMP（`+enableVmpStackTrace`）保护。

### 5.5 TTNet 「bypass」配置机制（A/B 级，可与 ms 头产生直接关联）

- 大函数 `0x12E5DBD0 .. 0x12E5E8F0`（0xD20B）：入口 `w9=0x1349; x24 = x0+0x1349`；反复出现「查配置 → 条件写」模板：
  `bl 0x12E5E910`（→ tailcall `0x12DFD6D8`，查 flag；入参为 `__const` 配置项 0x3251A998/0x3251A9A8/0x3251A9B8…）→ `cbz` 跳过 → `bl 0x12E5E940`（`x21 = x19+0x1098`，取 bypass 配置块）→ `bl 0x12E5E964`（→ tailcall libc++ `0xF9B5378`，std::string 相关）→ `bl 0x1358F108`（→ `0x1358F110`，构建/写入对象）。
- 同函数内引用头名/值常量：`x-ttnet-bypass-quic-broken` 0x2A5ABAC1、`x-ttnet-native-req-timeout` 0x2A5ABADC、`x-ttnet-request-api-type` 0x2A5ABAF7（`__TEXT,__const`），值 `"1"` 0x2AE39090 / `"2"` 0x2AE39092 / `"-1"` 0x2AE3908A / `"-underline"` 0x2AE39080。
- 同函数内引用 `x-metasec-bypass-api-log`（写点 `0x12E5E780`）→ **TTNet 侧确实存在「按 ms/bypass 配置决定是否加某头」的分支**。这是把 ms 层与请求头连接起来的唯一已定位静态接口（B 级）。
- 另有 `--const` 配置键表 `0x33472FC4`（entry 0x28B）：`magic 0x33BED941(4) + 0(4) + name_len(4) + name_hash(4) + flags(2) + name_inline`，实测含 `metasec-bypass-api-log`、`x-ttnet-dns-config`(hash 0xD76A39CB)、`x-ttnet-http-proto-type`(hash 0x585EEC1F) 等 → **ms/TTNet 配置键表**（不是签名头）。
- `metasec_sdk_config` 代码引用 `0x54970BC`（函数 `0x5497018`，TTNet 侧读配置）；`com.byted.secure.argus` cstring 0x2BBF9009 代码引用 `0x1525D278`（函数 `0x1525D16C`）。

### 5.6 isecgm 与本任务的关系（A 级否定）

`docs/static_b_isecgm.md` + 本轮 import/字符串复核：isecgm = mbedtls + 国密（`_isec_gm_sm2/sm3/sm4/message_*`）原语库；**x-gorgon/x-argus/x-ladon/x-khronos/x-tt-dt/X-SS-STUB 在 isecgm/nativeserver 全 0 命中**；AwemeCore 只导入 `_OBJC_CLASS_$_IsecGM` 一个类引用。→ isecgm 不是这 6 个头的生产者（最多服务于 tc 容器里的国密段）。

---

## 6. 加密字符串表 / VM 现状

### 6.1 已确认的加密/常量资产

| 资产 | 位置 | 形态 | 状态 |
|---|---|---|---|
| tc 容器 KDF+AES+VM | `0x12D22804` → VM `0x12D22968`、AES `0x12D26468`、SHA-512 `0x12D2463C/0x12D246F8/0x12D24A44` | 跳转表解释器式 VM | **已解**（`static_b_header_gen.md` §6 + `static_b_tc_offline.py --verify` 对 artifacts/tc_fresh3、tc_postreg2 逐字节对拍通过）→ 本任务复用，不重做 |
| ms 模块内嵌 b64 + __DATA blob | 0x78E2C90（68B b64）、0x2B3423D0（56B b64）、`__DATA` blob `0x78E2xxx`、`__const 0x82903D3E…` | 明文 b64 / 二进制块 | 未解（UNVERIFIED）；候选：密钥/表/下发配置 |
| VMP 存在性 | `+[MSManagerML enableVmpStackTrace]` 0x795D6F8 | — | 证明 ms SDK 含 VMP → 其核心算法可能不在常规 `__text` |
| 头名字面量 | 35 项名单 + 大写 `X-SS-STUB` + x-ss-dp 写点 | **明文** | 名字没加密；加密的是「值与部分配置」，不是头名 |

### 6.2 结论与实验设计

- 「加密字符串表 → 解出 x-helios/x-medusa 名字」这条路**证据不支持**：名字在镜像里彻底不存在，且旧运行时对 853 个已加载模块的 ascii/utf16 扫描也 0 命中。剩下三种可能，按可测性排序：
  1. **堆内运行时构造/解密后驻留**（模块扫描看不到堆）→ 实验 E5：全进程 range 扫 `x-helios`/`x-medusa`/`helios`。
  2. **服务端下发**（ms 配置/网络层配置 JSON 里带字段名）→ 实验 E6：翻 `capture/*.jsonl` 与 `artifacts/capture_summary_*.json` 找这两个名字/字段。
  3. **跨 dylib**（@rpath 未随包的库，如 TTFFmpeg/OmniStream 之外的私有安全库）→ 实验 E7：运行时 `Process.enumerateModules()` 全模块扫名。
- ms 模块内那 68/56 字符 b64 串与 `__DATA` blob 是否承载「值算法参数」：实验 E8（运行时在写头 ABI 拿到的 value 与该串做 b64 解→字节比对；或用 `0x78E2C90` 前后函数做输入对拍）。

---

## 7. 头值形态与本轮静态结论的对齐（含矛盾点）

| 头 | 动态形态（lead 实测） | 本轮静态结论 | 一致性 |
|---|---|---|---|
| x-ss-stub | 32 hex（大写） | MD5(body) 大写 32 hex（A） | ✅ 5/5 逐字节 |
| x-gorgon | 52 hex（26B），首 2B 恒 `84 04` | 生成器未定位；首 2B 恒定 → 疑似「版本/头 type 前缀 + 20B 摘要或密文」（UNVERIFIED） | ⚠ 未解 |
| x-helios | 40 字符 b64（=30B；任务描述记「36B / b64 48 字符」，`dynamic_register_chain.md` 记 40 字符，**三处记录不一致，UNVERIFIED**） | 名字不在镜像 | ⚠ 未解 |
| x-medusa | ≈495–700B b64 | 名字不在镜像 | ⚠ 未解 |
| x-argus | 4B，末 2B 恒 `fa 6a` | 未解；`fa 6a` 恒定性是**关键指纹**（E9 实验：取 3+ 样本按大端/小端拆 u16，看是否 (const, var) 或 (var, checksum)） | ⚠ 未解 |
| x-ladon | 4B 全 0 | 未解；全 0 更像占位/降级值，而非算法输出 | ⚠ 未解 |
| x-khronos | unix 秒 | 未解；值形态=时间戳，生成面大概率是 `time()`/`gettimeofday`，但写点被名单容器挡住 | ⚠ 未解 |

**矛盾点处置**：x-helios 长度（36B vs 40 字符 b64=30B）必须先用抓包字节复核（E10），再决定算法族（36B 更像 4B 头 + 32B 摘要；30B 更像纯随机/nonce 截断）。

---

## 8. 动态验证计划（hook 地址 + 期望观测 + 判据）

> 全部地址 = 文件 VA（=相对 load base 的偏移；Frida 侧用 `Module.findBaseAddress('AwemeCore').add(addr)`）。样本为 MH_DYLIB，实际 slide 需运行时加。

### 8.1 第一优先级（必做，能把 x-ss-stub 闭环 + 拿到全头写入面）

| # | Hook 目标 | 参数/读法 | 期望观测 | 判据 |
|---|---|---|---|---|
| H1 | `0x12E53500`（x-ss-stub 生成函数入口） | `x0`=holder：`[x0+0x30]`=byte 早退标志、`[x0+0x10]`=弱槽（`objc_loadWeakRetained` 得 ObjC task）、**`[x0+0x38]`=TTNet native request C++ 对象**（函数内 `x23=x0+0x10; ldr x20,[x23,#0x28]`） | 每个带 body 的请求调用 1 次；`+0x30==0` 走正常分支 | 命中次数 ≈ 签名请求数；body 请求才有 |
| H2 | `0x12E2452C`（`+[TTNetworkUtil md5Hex:]`，类方法） | `x2`=NSData（body）；返回 `x0`=大写 hex | 返回值 == 抓包里的 `x-ss-stub`；`body.length == tc 容器长度` | 逐字节一致 → A 级确认 |
| H3 | `0x12E5410C` 所在函数（在 `0x12E53500` 内取 `[[request]+0x68]` 指针后动态 hook 该 setter） | setter ABI：`x0`=request、`x1`=name*、`x2`=value*（libc++ std::string 解引用见下） | 打印 `("X-SS-STUB", md5hex)`；**同一 setter 上出现全部签名头名** | 能抓到 x-gorgon 等 → 定位到「谁写」的调用栈 |
| H4 | 同上 setter，栈回溯 | `Thread.backtrace()` | 对 x-gorgon 等未见过的头，回溯落到哪个函数 | 得到生成函数真实地址（**这是解决 H1–H6 的主通道**） |

> **H3/H7 动态证据回填（2026-11-16 16:4x，lead 提供，A 级动态；静态侧 task-9 复核后修正取法）**
> 1. **ObjC 头 setter 路径已实测死路**：按 `0x12AC4B30` / `0x7EF3530` / `0x12AC5804` / `0x12F6BD38` / `0x12AC58F4` 装 5 个 hook，90s 冷启动（含隐私点击后全量请求）**0 次触发**（`capture/douyin_hdr_hdra_20261116_163630.jsonl`）→ 本版本安全头不经 ObjC `setValue:forHTTPHeaderField:` / `setAllHTTPHeaderFields:` 族，别再投入。
> 2. **vtbl 写头对象已拿到，但先前取法取错一层**：hook `0x12E53500` 入口，`x0`=C++ holder，读 `[[x0]+0]+0x68` = `0x12E213CC`。静态复核（task-9）：`0x12E213CC` = **holder 自身**的 vtable[0x68]（vtable base `0x323A4B40`，slot 13），职责=创建 URL fetcher（函数体内 `0x12E213F0 bl 0x12E53500`，属 TTHttpTaskChromium 请求启动方法），**不是 per-header setter**。真正 setter = **内层 request 对象的 vtable[0x68]**，request = `*(holder+0x38)`（= TU 内 `0x12E54084 ldr x20,[x23,#0x28]`，`x23=x0+0x10`）。
>    → 修正后的取法：`req = *(x0+0x38)`；`setter = *(*(req)+0x68)`；`Interceptor.attach(setter, {x0=req, x1=&std::string(name), x2=&std::string(value)})`。
> 3. **`0x12EE59E4` 没有 provider 函数指针（A 级否定）**：它是 8 字节 thunk `mov x0,x21; b 0x12E5EA98`（隐含 `x0=ctx+0x358` 容器），注册动作 = 把 `std::string_view` 头名插入 `std::vector<std::pair<std::string,std::string>>`（元素 stride `0x30`，key 查找 `0x12E2400C`，插入体 `0x12E5EA98`）。因此不存在「35 项名单 → provider 函数地址」静态映射；provider 要走写头 setter 回溯或 `0x12E5EA98` 调用点回溯拿。

`std::string` 读取（libc++，**按二进制内 canonicalizer `0x12E007B4` 实测布局**：`ldrsb [p+0x17]` 为负 → 长串 `ptr=[p]`/`size=[p+8]`；否则短串 `ptr=p`/`size=byte([p+0x17])`）：

```js
function readStdString(p) {
  const s = Memory.readS8(p.add(0x17));       // 0x17=23
  const ptr = s < 0 ? Memory.readPointer(p) : p;
  const len = s < 0 ? Memory.readU64(p.add(8)).toNumber() : (s & 0xff);
  return Memory.readCString(ptr, len);
}
// 校验：先对已知 name "X-SS-STUB" 跑通，再用于 value。
```

### 8.2 第二优先级（ms 层与未解头）

| # | Hook 目标 | 期望观测 | 判据 |
|---|---|---|---|
| H5 | `0x13013620`（`+[AWESecurityMSSDKInitTask execute]`）+ `0x12505FAC`（`hts_get_protocol`） | 取 protocol 对象 → `protocol_getName` 得协议名；再 hook 该协议的 `-securityMSSDKInit` 实现 | 拿到 ms SDK 初始化时序与实例 |
| H6 | `0x796074C`（`-[MSManagerML getFeatureHash:Body:]`） | `x2`=NSString feature、`x3`=NSData body；返回串 | 返回串与某头值逐字节一致 → 该头生产者确定；否则排除 |
| H7 | `0x795D794` / `0x795FF2C` / `0x7960360` | 初始化/风险查询/原始上报的入参出参；**另：写头 setter 真实地址用 `req=*(holder+0x38)` → `setter=*(*(req)+0x68)` 动态取（不要取 `[[holder]]+0x68`，那是 `0x12E213CC` URL-fetcher 方法）** | 建立 ms 调用与请求的时间关联；拿到 setter 后在此统一抓名+值+栈 |
| H8 | 写头 setter 上「名字不在已知表」的那些调用 | 对每个未知头记录 `(name, value, bt)` | 若抓到 `x-helios`/`x-medusa` → 直接得到生成函数（回溯） |
| H9 | `0x12ECFB34`（35 项名单构造）与 `0x12E5EA98`（插入） | 运行时收集 35 个名字（与 §4.2 静态表比对） | 静态表=运行时表 → 名单语义确认 |
| H10 | `0x12E5DBD0`（bypass 配置应用，入参含上下文） | 入参/被写字段 | 与 `x-metasec-bypass-api-log` 等关系 |
| H11 | `objc_getClass`/`objc_lookUpClass`/`NSClassFromString` | 过滤 `BDMetaSecInterface`/`BDUGSecGuardInterface`/`metasecClass`/`MetaSec` | 抓到即得到 ms 接口类（静态 adrp 0 命中，只能运行时） |

### 8.3 未解头的取证闭环顺序（建议）

1. H3/H4（写头 setter + 回溯）→ 拿到所有未知头的写入点与生成函数地址。
2. H6/H5（ms 层）→ 若 H4 回溯落到 `0x78E2xxx` 或 `0x795xxxx` 区，则与 ms 表对齐。
3. 对每个拿到的新函数：`--func` 取边界、`--strrefs` 取引用串、`--bl-to` 取调用者，回溯输入（body/时间/设备字段），再判算法（MD5/SHA/AES/sm3/自定义前缀）。
4. 若回溯停在无符号密集区（如 ms TU）：用 `--scan-vtbl-call`/`--find-bytes` 找常量指纹；仍不行则按「VMP/白盒」处理（用户已授权硬啃则继续）。

---

## 9. 未解清单（字段级，含区分实验）

| ID | 未解项 | 现状 | 区分实验 |
|---|---|---|---|
| H1 | x-gorgon 生成函数/算法（26B，首 2B `84 04`） | 生成器未定位；名字仅名单 | E1：写头 setter 抓名+值+回溯；得到函数后查 `84 04` 常量（`0x0484` 立即数/`\x84\x04` 字节） |
| H2 | x-helios 生成函数（值长 36B vs 30B 存疑） | 名字 0 命中 | E10 先复核长度；E5 堆扫描；E8 b64 常量比对 |
| H3 | x-medusa 生成函数（≈495–700B） | 名字 0 命中 | E5/E6/E7 |
| H4 | x-argus 生成器（4B，末 2B `fa 6a`） | 未解 | E9：≥5 样本按 u16 拆位，判 (const,var)/(var,const)/varint |
| H5 | x-ladon 4B 全 0 的来源 | 未解 | E2：写头 setter 是否见到 ladon；若值为空/`AAAAAA==` 则确认降级 |
| H6 | x-khronos 写入点（unix 秒） | 名字仅名单 | E1 抓到后回溯 `time` |
| H7 | TTNet request setter 实现函数地址 | 静态不可唯一化（14,856 命中）；**动态取法须修正**：`req=*(holder+0x38)` → `setter=*(*(req)+0x68)`；`[[holder]]+0x68`=0x12E213CC 是 holder 自身 vtable[0x68]（URL fetcher 创建），非 setter | 反证观察：holder 自身 slot0x68=0x12E213CC（vtable base 0x323A4B40），且 0x12E213CC 函数体先 `bl 0x12E53500` |
| H8 | `0x12E53D78`（同函数第二处虚调用）语义 | 未解 | 该点入参/回溯 |
| H9 | `0x14C88250` 第二路径归属（无 BL caller） | 只有 vtable/函数指针可能 | 在容器地址上写 watchpoint，或 hook `0x157D6C44` 看谁调 |
| H10 | 35 项名单语义（去重/过滤/回填/日志） | UNVERIFIED | H9 静态表 + 运行时比对 + 名单外头是否仍写入 |
| H11 | ms SDK 主体落点与 VMP 保护范围 | 有 TU 区与字符串，未闭合 | H5/H6 + `0x78E2xxx` 熵/调度表扫描 |
| H12 | 4 个 helper 语义：`0x12D93768`、`0x157D6C44`、`0x14CAEC68`、`0x157ABCA4` | 未解（后两者为 this 偏移 thunk） | 逐个 `--func` + 入参观测 |
| H13 | `-securityMSSDKInit` 实现类 | 未定位（反射名 0 代码引用） | H11（hook objc_getClass / 协议解析） |

---

## 10. 工具与复现命令

新增/扩展（全部只读，路径 `projects/douyin_41_0_0/scripts/`）：

```powershell
$py = 'F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe'

# 函数边界（LC_FUNCTION_STARTS，image base=0 校正）
& $py scripts\static_b_hdrgen2.py --func 0x12E53500

# 全 __text 找 BL 调用者
& $py scripts\static_b_hdrgen2.py --bl-to 0x12E53500 --span 0x40

# ADRP+ADD/LDR 引用（头名/常量；可指定区间做 strrefs）
& $py scripts\static_b_hdrgen2.py --adrp-to 0x2B379B2F
& $py scripts\static_b_hdrgen2.py --strrefs 0x12ECFB34:0x12ECFE80

# 解析字符串/选择器/类引用/cfstring（objc 名字解引用）
& $py scripts\static_b_hdrgen2.py --resolve 0x3437BF08

# 反汇编
& $py scripts\static_b_disasm.py --start 0x12E53500 --len 0x400

# import stub → 符号名（LC_DYLD_INFO bind 解析 + b 岛链）
& $py scripts\static_b_imports.py --macho ipa\app_bundle\AwemeCore --stub 0x175E1080
& $py scripts\static_b_imports.py --macho ipa\app_bundle\AwemeCore --binds --grep MD5

# 字节/字符串扫描、虚调用形态扫描
& $py scripts\static_b_hdrgen2.py --find-bytes 78a46ad756b7c7e8
& $py scripts\static_b_hdrgen2.py --scan-vtbl-call 0x68
```

关键符号解析结果（本任务，A 级）：
`0x175E1080`→`_CC_MD5`(slot 0x31E0B8B0)；`0x12AD9AD4`→`_MD5`(0x31E0DBF0)；`0x175E20D4`→`std::string::assign(char const*)`(0x31E0F268)；`0x175E1E98`→`_objc_loadWeakRetained`(0x31E11EB8)；`0x175E1E90`→`__Unwind_Resume`(0x31E0EAB0)；`0x175DEFF0`→`_objc_autoreleasePoolPush`；`0x175DEF84`→`_objc_release`；`0x175DEF88`→`_objc_retainAutoreleasedReturnValue`；`0x175DEF8C`→`_objc_msgSend`。

---

## 11. 与既有文档的关系 / 更正

1. 旧 `static_b_header_gen.md` 判 35 项构造器为「TTNet 头策略注册」——本文件保留该判定但降级为 UNVERIFIED 的 H10，并补出完整名单与真实写点分离（§4）。
2. 旧 `static_b_awemecore_xrefs.json` 的 `func_start` 字段因 LC_FUNCTION_STARTS 基准误差（少了 image base 校正）不可用；本文件函数起点全部重算（例如 X-SS-STUB 写点真实函数起点是 `0x12E53500`，不是 `0x12E53FC8`）。
3. `x-ss-stub` 由「动态已知」升级为**静态闭环（A 级）**：算法、body 来源、写头 ABI、唯一调用者、第二条独立路径全部落址。
4. `docs/static_b_signature_core.md` 的 H1/H2/H5 假设：本文件给出可执行的区分实验（§9）与候选区（ms TU / MSManagerML），但**未闭合，保持未解**。

## 12. 边界声明

- 本文件所有「值」结论均为**静态**；未连设备、未联网、未运行 App。
- 版本锚点：AwemeCore 41.0.0（1,036,201,232 B）及其 bundle 内 5 个文件；地址仅对本次样本有效（升级即失效，重新跑 §10 命令）。
- 未解字段已在 §9 逐项列出；标注 UNVERIFIED 的推断不得当作已还原交付。
