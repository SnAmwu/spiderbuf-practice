# mtgsig 静态定位报告（keeta 3.14.200 / Keeta.orig）

> 目标：静态回答"mtgsig 由谁生成、在哪挂到 HTTP 请求上、用什么算法"。
> 样本：`projects/keeta_3_14_200/ipa/Keeta.orig`（薄 arm64，imagebase `0x100000000`，89,374,256 B，无 FairPlay 加密）。
> 元数据：`headers/objc.json`（10161 类）+ 自建 `scripts/rich_dis.py`（capstone 5.0.7 / LIEF 0.17.6）+ LC_FUNCTION_STARTS 367295 个函数边界。
> 全部结论标注 **【已证实】**（有指令级或结构级证据）与 **【推断】**（有多条间接证据但未闭环）。

---

## 0. 结论摘要（TL;DR）

1. **mtgsig 不是 ObjC 层计算的，也不是 CommonCrypto / 白盒 OC 实现。** 本二进制内所有 SAKGuard 签名路径最终收敛到**唯一一个 native 出口**：`-[NativeBridge call:<action> withParam:NSArray]`（`NativeBridge -call:withParam:` = **0x100307340**，仅 36 字节）。真实算法体在 SAKGuard 的 C++ `cppCore`（源码路径字符串可见 `/Users/sankuai/.jenkins/workspace/SAKGuard-obfuscation-v2/SAKGuard/SAKGuard/cppCore/lib/juice/`），**不在本 Mach-O 的 ObjC 可达层内**。
2. **action code 语义表【已证实】**：`2 = encrypt`、`3 = decrypt`、`4 = sign(attachSiua)`、`5 = JS 桥 V4 签名（产 mtgsig）`、`8 = signaturedWithMutableURLRequest`。
3. **mtgsig header 的最终写入点已定位【已证实】**：
   `[[request] setValue:<sig> forHTTPHeaderField:@"mtgsig"]`
   —— 指令 **0x1002de878**，位于函数 **0x1002de144**。header 名不是明文常量，而是 **0x1002de5b4 处运行时 XOR 解密**到 `__bss 0x10503e2c5`（6 字节），再由 `__data` 的 CFConstantString **0x104fb3f80** 引用。**这就是全二进制明文 `mtgsig` 只有 4 处、且没有一处是生成逻辑的根本原因。**
4. **为什么动态侧看不到 mtgsig【已证实 + 推断】**：`SAKBaseHTTPRequest -signatureEnable` 返回 0 使 `-handleRequestSignature`（0x102a5a404）整条 SAK 拦截路径不执行；而 mtgsig 的实际挂载点在 **SAKGuard 自己的请求改造函数 0x1002de144**（C++/ObjC++ 直调 `_objc_msgSend`），入口由 NativeBridge 驱动，没有可命名的 ObjC 方法；并额外受 `mtgsig_compatible_close` 配置开关、`signBlackList` 黑名单、`isIgnoreAll` 总开关三重守卫。
5. **新能力：SAKGuard 混淆字符串可全量静态解密【已证实】**。解密函数 `0x1002d5248`：`out[i] = in[i] ^ ((seed + 3*i) & 0xff)`。用它解密出 **2038 条**字符串（`artifacts/static_crypto/sak_strs.txt`），其中包括 `mtgsig`、`v5_mtgsig_compatible`、`mtgsig_compatible_close`、`v5_mtgsig_duration`、`v5_req_sign_error`、`/v5/sign` 等。**后续任何"搜不到字符串"的 SAKGuard 静态问题，都应先过这个解密器。**
6. **【本轮新增·关键】mtgsig 的"输入侧"已静态还原**：`0x1002db83c`（len=6400）是 **RFC-3986 规范串构造器**，格式串 `%@ %@ %@` = **`"<UPPERCASE_METHOD> <path> <sorted+percent-encoded query>"`**，并附带 **`-[NativeBridge sequenceCount]`（抗重放序列号，配置 key `sakguard_sequence_key`）**、**`_arc4random` nonce**、**`SAKEnvironment.user.userID`**。→ 白盒工作可拆两半：**输入串（已得）+ 摘要/加密（NativeBridge C++ 侧，待动态）**。详见 §4.5。
7. **【本轮新增】`0x1002df548`（len=2620）产出 `@{"mtgsig": <value>}` 字典**（`-dictionaryWithObjects:forKeys:count:`，key CFString 0x104fb3fa0 也解密为 `mtgsig`），并消费 `userAgent`/`contentType`/`contentEncoding` 三个 header 值。→ mtgsig 值的**容器**已确定，值本身的编码仍待动态。详见 §4.6。

---

## 1. 方法与复现

### 1.1 新增脚本（`projects/keeta_3_14_200/scripts/`）

| 脚本 | 作用 |
|---|---|
| `static_crypto_sakstr.py` | **SAKGuard 字符串解密器**：numpy 全量扫 `bl 0x1002d5248`（2079 命中），用 capstone 抽象解释回溯 `x0/x1/w2/w3`，解出 2038 条明文 → `artifacts/static_crypto/sak_strs.txt` |
| `static_crypto_xrefva.py` | 任意 VA 的 `adrp+add/ldr` 代码 xref 扫描（numpy 向量化，秒级），输出命中指令 + 所属函数 + 函数长度 |
| `static_crypto_trace.py` | 函数体语义事件流（msgSend / EXT / selref / classref / cfstring / strref / constref，按地址排序） |
| `static_crypto_orphan_mlist.py` / `static_crypto_stripped_imp.py` | 复原"method_list 被置空但 method_t 条目残留"的 IMP（TNCryptor 报告里用到；本轮确认 SAKRequestSignatureProcessor 的"空壳"其实是**类方法**在被读 instance ro 时看不到，非剥离） |
| `rich_dis.py` | 通用反汇编/符号解析层（`rich_dis()` 返回 `(lines_str, info)`，`lines` 是 **str** 需 `.split('\n')`；`info['constrefs']` 是 5 元组） |

### 1.2 字符串解密算法（`0x1002d5248`，200 B）

标量路径即真相（向量路径是同一 keystream 的 16 字节展开）：

```
0x1002d52f4: ldrb w10,[x11],#1      ; in[i]
0x1002d52f8: eor  w10,w10,w8        ; ^= k
0x1002d52fc: strb w10,[x12],#1      ; out[i]
0x1002d5300: add  w8,w8,#3          ; k += 3
```
其中 `w8` 初值 = `seed`（= 第 3 个参数 `w2`）。即：
```
out[i] = in[i] ^ ((seed + 3*i) & 0xFF)
```
调用约定：`x0 = dst(__bss)`, `x1 = src(__const 密文)`, `w2 = seed`, `w3 = len`。
每个调用点前都有 `ldrb` 一次性守卫（`__bss` 里的 `static char` 标记），因此**同一字符串只会解密一次**。

---

## 2. 【已证实】NativeBridge 是唯一 native 出口

`selref 'call:withParam:'` 槽 = `0x104d88070`。对该槽做全量代码 xref，**恰好 10 个调用点，无一例外**（`scripts/static_crypto_xrefva.py 0x104d88070`）：

| 函数 | vmaddr | len | action（`mov w2,#N`） | NSArray count | 归属 |
|---|---|---|---|---|---|
| `+[SAKGuardCommon sign:attachSiua:]` | 0x10033b5d4 | 0x178 | **4** | 1 | SAKGuard |
| `+[SAKGuardCommon encrypt:]` | 0x10033b74c | 0x140 | **2** | 2 | SAKGuard |
| `+[SAKGuardCommon decrypt:]` | 0x10033b88c | 0x140 | **3** | 2 | SAKGuard |
| `+[SAKGuardCommon encrypt:withKey:byAlgorithm:]` | 0x10033b9cc | 0x108 | **2** | 2 | SAKGuard |
| `+[SAKGuardCommon decrypt:withKey:byAlgorithm:]` | 0x10033bad4 | 0x108 | **3** | 2 | SAKGuard |
| `-[SAKGuardCommon encrypt:]` | 0x10033bc14 | 0x140 | **2** | 2 | SAKGuard |
| `-[SAKGuardCommon decrypt:]` | 0x10033bd54 | 0x140 | **3** | 2 | SAKGuard |
| `+[SAKRequestSignatureProcessor signaturedRequestForRequest:]` | 0x1003651bc | 0x1ac | **4** | 1 | 签名 |
| `+[SAKRequestSignatureProcessor signaturedWithMutableURLRequest:]` | 0x100365368 | 0x1a0 | **8** | 1 | 签名 |
| `+[SAKRequestSignatureProcessor signaturedJavaScriptRequestForV4WithURLString:method:bodyString:headerDict:error:]` | 0x100365508 | 0x3d8 | **5** | 4 | 签名 |

被调函数本体：`NativeBridge`(class 0x104e72b70) `-call:withParam:` = **0x100307340**，len=36（纯转发到 C++ 实现）。

**判定依据（逐指令）**：每个函数尾部都是同一段骨架
```
classref NativeBridge ; selref 'sharedInstance' ; bl _objc_msgSend
const 0x104e221f0 [__objc_classrefs]   ← NSArray class
selref 'arrayWithObjects:count:' ; mov w3,#<count> ; mov x2,<栈上数组>
selref 'call:withParam:' ; mov w2,#<action> ; bl _objc_msgSend
```
例（`sign:attachSiua:` 0x10033b5d4）：
```
0x10033b6f4  classref 'NativeBridge' ; selref 'sharedInstance'
0x10033b728  selref 'arrayWithObjects:count:' ; mov w3,#1
0x10033b73c  selref 'call:withParam:' ; mov w2,#4
```

### ⚠ 一条重要的静态陷阱（会误导后续分析）
`objc.json` 只含**实例方法**。`SAKRequestSignatureProcessor` / `SAKGuardCommon` 的真实方法表在 **metaclass 的 class_ro_t** 里（`isa = cls->isa`，`ro = *(u64*)(isa+32)`）。只读 instance ro 会得出"methods=0、被 Kylin 剥离"的错误结论。**本报告全部类方法表由 metaclass ro 直读**（`__objc_classlist` → class_t → isa → ro → baseMethods → method_list_t `[u32 entsize, u32 count, entries...]`，每项 24 B `[name, types, imp]` 绝对指针）。

---

## 3. 【已证实】四条 ObjC → NativeBridge 路径

### 路径 A：Titans/Hera WebView JS 桥（产出 mtgsig 的主路径）
```
TTWebViewJSBridge -jsapi_addRequestSignature:            0x1030dfb34  (len=488)
  ├ classref TTParamBaseAddRequestSignature  → -modelWithDictionary:error:   （解析 JS 参数）
  ├ classref SAKRequestSignatureProcessor    → -respondsToSelector:'signaturedJavaScriptRequestForV4WithURLString:method:bodyString:headerDict:error:'  → w22
  ├ 取参：-url / -method / -body / -header
  ├ if (w22) → +[SAKRequestSignatureProcessor signaturedJavaScriptRequestForV4WithURLString:method:bodyString:headerDict:error:]  0x100365508 (action=5)
  │  else    → +[... signaturedJavaScriptRequestForURLString:method:bodyString:headerDict:error:]                                  0x100365368 (action=8)
  ├ 成功：classref TTModelBaseAddRequestSignature → -alloc/-init → -setUrl: → **-setMtgsig:** → -callbackId → -executeSuccessCallbackWithId:response:
  └ 失败：dictionaryWithObjects:forKeys:count: + -initWithDomain:code:userInfo: → -executeFailureCallbackWithId:errorCode:errorMsg:
```
`0x100365508` 的参数打包**逐指令确定**：
```
0x100365520  mov x22,x5  ; headerDict      0x10036552c..0x100365538  x21=bodyString, x20=method, x19=urlString
0x1003656d0  stp x19,x20,[x25] ; stp x21,x22,[x25,#0x10]      ← 4 元素数组 = @[urlString, method, bodyString, headerDict]
0x1003656e8  mov w3,#4
0x100365704  ldr x1,[call:withParam: selref] ; mov w2,#5 ; x3=array
```
→ **action 5 的入参 = `@[url, method, body, headerDict]`**（与 JS 桥 API 的 4 个入参一一对应）。

### 路径 B：SAK HTTP 拦截器
```
-[SAKBaseHTTPRequest handleRequestSignature]              0x102a5a404  (len=140)
  ├ classref QHOServiceManager → -sharedManager
  ├ __objc_protorefs 0x104e21f20（protoref 目标 0x10501cbe0）→ -optionalServiceForProtocol:
  └ -signaturedRequestForRequestFromSakg:
-[SAKGuardQHOService signaturedRequestForRequestFromSakg:]  0x10035bef4  (len=20，纯转发)
  └ classref SAKRequestSignatureProcessor → -signaturedRequestForRequest:
     +[SAKRequestSignatureProcessor signaturedRequestForRequest:]  0x1003651bc  (action=4)
```
`-[SAKBaseHTTPRequest signatureEnable]` = 0x102a5a4f4（prop `TB,N,V_signatureEnable`）。**这就是 lead 实测 `signatureEnable` 返回 0 后整条链不触发的原因。**

### 路径 C：SLKSIGlobal
```
-[SLKSIGlobal signRequest:withSign:withSiua:]   0x1025e85b8  (len=0x50)
  └ tbz w21,#0 → classref SAKGuardCommon → +shared(0x10321e1a0 msgSend thunk)
      └ -sign:attachSiua:  →  +[SAKGuardCommon sign:attachSiua:] 0x10033b5d4 (action=4)
```
`+[SAKGuardCommon sign:attachSiua:]` 完整骨架（94 条指令，已全读）：`__bss 0x105042965/66` 一次性守卫 → `__const 0x1034ec2c4` → `bl 0x1002d5248`（解密，seed=0x90,len=1）→ `classref SAKSysDeviceMonitor` + `-shareInstance` + `-funcCallLegal:loopMax:`（**反调试/合法性检查**，`__data 0x104fb84c0`，loopMax=1992）→ NativeBridge `call:4 withParam:@[obj]`。

### 路径 D：KNB（Titans 容器网络）同名桥
`-[KNBBridgeChannel signRequest:withSign:withSiua:]` = 0x102591e30（与 `__cstring 0x103a8b9c4` 的 `'mtgsig'` 同区，KNB 桥自己的 header 常量）。

### MSI（Hera/MTFlexbox 网络）侧的 `mtSecuritySign` / `mtSecuritySiua`【已证实：仅透传，非 signer】
```
-[MSIRequestContextNew __msi__v2__api__request:url:method:header:timeout:dataType:responseType:
   data:enableShark:mtSecuritySign:mtSecuritySiua:requestDataType:_mt:]   0x1026e8f04 (len=464)
  └ 仅打包 12 个入参进 innerParams 字典 → -sendRequestWithParam:innerParams:msiAPIHandler:completion:

-[MSIBaseRequestContextNew sendRequestWithParam:innerParams:msiAPIHandler:completion:]  0x1026c1964 (len=3716)
  0x1026c23ec  cfstr 'mtSecuritySign' → -objectForKeyedSubscript: → -class → -objectForKeyedSubscript:
  0x1026c244c  cfstr 'mtSecuritySiua' → -objectForKeyedSubscript: → -class → -objectForKeyedSubscript:
  ...（之后全部是 URL/query/commonParams/content-type/Referer/colorTags 组装）
```
→ 两个 BOOL 只做**取值 + 类型校验 + 透传**，函数体内**没有任何签名调用**。它们被塞进请求参数/header，由下游（SAK/Shark 拦截器或 socket 层）消费。这与 lead 观测"`__msi__v2__api__request` 未触发、header 无 mtgsig"一致。

---

## 4. 【核心】mtgsig header 挂载点：函数 0x1002de144

### 4.1 header 名的来源链（这条链解开了"只有 4 处 mtgsig"的谜）

| 步骤 | 地址 | 内容 |
|---|---|---|
| ① 密文 | `__const 0x1034d6bc4` | 6 字节 XOR 密文 |
| ② 解密 | **0x1002de5b4** | `x0=0x10503e2c5, x1=0x1034d6bc4, w2=0x2a, w3=6` → `out[i]=in[i]^((0x2a+3i)&0xff)` |
| ③ 明文落地 | `__bss 0x10503e2c5` | **`mtgsig`**（6 字节，静态解密已验证） |
| ④ CFConstantString | `__data 0x104fb3f80` | `{isa=___CFConstantStringClassReference(bind), flags=0x7c8, ptr=0x10503e2c5, length=6}` |
| ⑤ 使用点 | **0x1002de878** | `[x19 setValue:x22 forHTTPHeaderField:x3(0x104fb3f80)]` |

同函数内解密并使用的其它 CFString（`__data` → `__bss` → 明文）：

| CFConstantString | __bss | len | 明文 | 用途 |
|---|---|---|---|---|
| `0x104fb3f20` | 0x10503e270 | 23 | `mtgsig_compatible_close` | 配置开关 key（`bl 0x10034a028` 读取 bool） |
| `0x104fb3f40` | 0x10503e290 | 20 | `v5_mtgsig_compatible` | logan 上报 metric 名（code=200 + 耗时 ms） |
| `0x104fb3f60` | 0x10503e2b0 | 20 | `v5_exception_capture` | 异常路径上报 metric 名（code=1012） |
| `0x104fb3f80` | 0x10503e2c5 | 6 | **`mtgsig`** | **HTTP header 名（本函数 0x1002de878 使用）** |
| `0x104fb3fa0` | 0x10503e2cd | 6 | **`mtgsig`** | 同名第二份（由兄弟函数 0x1002df548 作为**字典 key** 使用，见 §4.6） |

（另有 `v5_mtgsig_duration` @ `0x10503e250`，length 18，由 0x1002ddfd8 解密，属相邻的耗时统计函数 0x1002ddfa4。
`userAgent` / `contentType` / `contentEncoding` 三个 CFString（`0x104fb3fc0` / `0x104fb3fe0` / `0x104fb4000`）**不属于本函数**，它们由兄弟函数 0x1002df548 解密并使用，见 §4.6。）

### 4.2 挂载点指令级证据

```
0x1002de860  adrp x8,#0x104e0d000
0x1002de864  ldr  x1,[x8,#0x418]        ; x1 = selref 'setValue:forHTTPHeaderField:'
0x1002de868  adrp x3,#0x104fb3000
0x1002de86c  add  x3,x3,#0xf80          ; x3 = CFString 0x104fb3f80  →  "mtgsig"
0x1002de870  mov  x0,x19                ; x0 = 请求对象（NSMutableURLRequest）
0x1002de874  mov  x2,x22                ; x2 = 签名值（NSString/NSData-derived）
0x1002de878  bl   _objc_msgSend         ; → [request setValue:<sig> forHTTPHeaderField:@"mtgsig"]
```

### 4.3 该函数的完整职责（0x1002de144，len=3988，已读主要路径）

| 地址 | 行为 |
|---|---|
| 0x1002de2fc | `dispatch_once(&__bss 0x10503e208, ...)` 一次性初始化 |
| 0x1002de640 | `CACurrentMediaTime()` 计时开始（`bl 0x10328c728`） |
| 0x1002de654 | `bl 0x10034a028(CFString 0x104fb3f20)` → 读配置 **`mtgsig_compatible_close`**，为真则走关闭兼容分支 |
| 0x1002de66c–0x1002de754 | `-URL` → `libURLComponents -componentsWithURL:` → `-host` → `-lowercaseString`（域名归一化） |
| 0x1002de264 | `-signBlackList` / `-containsObject:`（**域名/URL 黑名单**，命中则跳过签名） |
| **0x1002de878** | **`-setValue:forHTTPHeaderField:` 写入 `mtgsig`** |
| 0x1002de8a8–0x1002de908 | 重新组装 URL 并 `-setURL:` |
| 0x1002de96c | `-HTTPBodyStream` |
| 0x1002dea00–0x1002dea08 | `bzero(buf, 0x400)` |
| 0x1002dea6c–0x1002dea90 | `-open` / `-read:maxLength:`（0x400）/ `-appendBytes:length:` → **从 NSInputStream 读签名数据** |
| 0x1002deca8–0x1002ded1c | `bl 0x1002db83c`（len=0x1900，**已分析，见 §4.5**） |
| 0x1002dedc0–0x1002dede4 | 再次 `CACurrentMediaTime()`，差值 ×1000.0（`__const 0x1034bd948`）→ **耗时 ms** |
| 0x1002dede8 | `bl 0x10035d850(CFString 0x104fb3f40 = "v5_mtgsig_compatible", 200, ..., elapsed_ms)` → **logan 上报** |
| 0x1002de4c0–0x1002de4dc | 异常路径：`objc_begin_catch` → `bl 0x10035d850(CFString 0x104fb3f60 = "v5_exception_capture", 1012, ...)` |

`0x1002defb4–0x1002defe4` 还会取 `[NativeBridge sharedInstance]` 与 `-isIgnoreAll`（总开关），决定是否完全跳过。

### 4.4 调用者

- 直接 `bl` 调用者只有 **1 个**：`0x1002de0f8`，位于 func **0x1002de06c**（len=0xd8，仅做 `-copy`/`-mutableCopy` 后转调）。
- `0x1002de06c` 的 `bl` 调用者 = **0** → 上层是**间接调用**（函数指针表 / C++ 虚表 / block），静态链到此为止【已证实为空，非未查】。

### 4.5 【重大补充】签名规范串构造器 0x1002db83c（len=6400）——mtgsig 的**输入**就在这里

这是原先列为"未分析"的函数，本轮已完整语义化。它是 **RFC-3986 风格的请求规范化（canonicalization）**，产出的正是签名算法的输入串。

**① 解密出的 4 个字符串（函数入口处）**

| 调用点 | dst | 明文 | 用途 |
|---|---|---|---|
| 0x1002dbd2c | 0x10503e21e | `POST` | HTTP 方法常量 |
| 0x1002dbd48 | 0x10503e21a | `GET` | HTTP 方法常量 |
| 0x1002dbd64 | 0x10503e230 | `v5_addsigprocessor` | 本函数的 logan metric 名 |
| 0x1002dbd80 | 0x10503e211 | **`%@ %@ %@`** | **规范串格式：`METHOD + path + sortedQuery`** |

**② 规范化流程（按指令地址序，全部为 msgSend/FUNC 事件）**

| 地址 | 行为 |
|---|---|
| 0x1002dbdac | `CACurrentMediaTime()` 计时 |
| 0x1002dbdbc | `-uppercaseString`（**方法名大写**） |
| 0x1002dbe2c–0x1002dbe50 | `-path` / `-length` |
| **0x1002dbe8c** | **`-sortedArrayWithOptions:usingComparator:`**（**query 参数按字典序排序**） |
| 0x1002dbef8 | `selref 'cipf_mapCar:'`（逐项映射；**`cipf_mapCar:` 在 10161 个类里无实例方法实现者 → 是类方法**） |
| 0x1002dbf20 | `-componentsJoinedByString:`（拼接） |
| 0x1002dbfb4 | `-stringWithFormat:` + CFString `%@ %@ %@` |
| 0x1002dc174–0x1002dc1f0 | `libURLComponents -componentsWithURL:` → `-queryItems` → `-countByEnumeratingWithState:objects:count:` |
| 0x1002dc24c | `-contextPool` |
| **0x1002dc338 / 0x1002dc440** | **`_CFURLCreateStringByAddingPercentEscapes`**，参数见③ |
| 0x1002dc480 | `libURLQueryItem` |
| **0x1002dc56c** | **`-[NativeBridge sequenceCount]`**（**抗重放序列号**） |
| **0x1002dc890 + 0x1002dc8bc** | **`cfstr 'sakguard_sequence_key'` → `bl 0x10035d340`（读配置）→ `-[NativeBridge setSequenceCount:]`** |
| 0x1002dc784–0x1002dc9a4 | `MUNVariable` + `-stringWithCString:encoding:` / `-cStringUsingEncoding:` / `-defaultCStringEncoding`（C++ 字符串 → NSString） |
| **0x1002dca10** | **`_arc4random`**（**随机数/nonce**） |
| 0x1002dcf9c–0x1002dcfe8 | **`SAKEnvironment -environment` → `-user` → `-userID`**（**用户标识**） |
| 0x1002dc5c0 / 0x1002dc6ec–0x1002dc730 | `__ZdlPv` / `__Znwm` / `_memcpy` / `0x1002f0648`（C++ new/delete + 拷贝，说明本函数是 **ObjC++ 编译单元**） |
| 0x1002dc530 / 0x1002dc690 | `bl 0x10035d850(CFString 0x104fb3e80 = 'v5_addsigprocessor', ...)`（耗时上报，两处） |

**③ 百分号编码参数（RFC 3986，逐字节核对）**

| CFString | __bss | len | 明文 | 语义 |
|---|---|---|---|---|
| `0x104fb4020` | 0x10503e2fb | 4 | **`-._~`** | `charactersToLeaveUnescaped`（RFC3986 unreserved 集合） |
| `0x104fb4040` | 0x10503e300 | 18 | **`:/?#[]@!$&'()*+,;=`** | `legalURLCharactersToBeEscaped`（恰好是 RFC3986 reserved 全集） |

→ 即标准 `CFURLCreateStringByAddingPercentEscapes(str, CFSTR("-._~"), CFSTR(":/?#[]@!$&'()*+,;="), kCFStringEncodingUTF8)`。

**④ 调用者（修正：用 numpy 正确扫 BL imm26 得到）**

`0x1002db83c` 的 `bl` 调用者 **2 个**：`0x1002ded1c`（在 0x1002de144 内）、`0x1002df964`（在 0x1002df548 内，见 §4.6）。

**⑤ 结论（对白盒拆解的直接影响）**
- mtgsig 的签名**规范串格式 = `"<UPPERCASE_METHOD> <path> <sorted&percent-encoded query>"`**（`%@ %@ %@`），再加 `sequenceCount`（抗重放）、`arc4random`（nonce）、`userID`、`userAgent`/`contentType`/`contentEncoding`（见 §4.6）。
- 这与"HMAC/RSA 签名"的经典构造一致，**但最终摘要/加密那一步仍在 NativeBridge 的 C++ 侧**（§2）。→ 白盒工作可拆成两半：**输入串（本节，已静态还原）** + **摘要/加密（NativeBridge，需动态或 C++ 深挖）**。

### 4.6 兄弟函数 0x1002df548（len=2620）——另一条 add-signature 路径

同一"add signature processor"家族，与 0x1002de144 平行：

| 地址 | 行为 |
|---|---|
| 0x1002df550–0x1002df644 | `-signBlackList` → `-containsObject:`（黑名单） |
| 0x1002df798 | 解密 `mtgsig` → `__bss 0x10503e2cd`（**第二个 CFString `0x104fb3fa0` 也指向 `mtgsig`**） |
| 0x1002df7b4 / 0x1002df7d0 / 0x1002df7ec | 解密 **`userAgent`**(9) / **`contentType`**(11) / **`contentEncoding`**(15) |
| 0x1002df830–0x1002df890 | `-objectForKeyedSubscript:` 依次取 CFString `0x104fb3fc0`(userAgent) / `0x104fb3fe0`(contentType) / `0x104fb4000`(contentEncoding) |
| 0x1002df910–0x1002df958 | `-dataUsingEncoding:` → 转 data |
| **0x1002df964** | **`bl 0x1002db83c`（复用规范串构造器）** |
| 0x1002df9b4–0x1002df9d0 | `-dictionaryWithObjects:forKeys:count:`（CFString `0x104fb3fa0`=`mtgsig` + `__cfstring 0x10443db98`）→ **组装 `{mtgsig: …}` 字典** |
| 0x1002dfab0–0x1002dfae0 | `[NativeBridge sharedInstance]` → `-isIgnoreAll`（总开关） |
| 0x1002dfb34–0x1002dfba4 | `-lowercaseString` → `-containsObject:`（再一道黑名单） |
| 0x1002dfe04–0x1002dfe30 | `+[NSURL URLWithString:]` |

→ **0x1002df548 产出的是 `@{"mtgsig": <signature>}` 形态的字典**，与本报告 §7 未解项 #6（mtgsig 值格式）直接相关：**值的容器是 NSDictionary，键是 `mtgsig`**；值本身的编码仍待动态确认。

---

## 5. 【已证实】字符串解密解开了"mtgsig 只有 4 处明文"的谜

用户/lead 给出的 4 处明文命中，**没有任何一处是签名生成逻辑**：

| file offset | vmaddr | 段 | 内容 | 真实归属 |
|---|---|---|---|---|
| 0x3a8b9c4 | 0x103a8b9c4 | `__cstring` | `mtgsig` | KNB 桥 header 常量簇（`BApiAddRequestSignature`、`KNBApi…`） |
| 0x3d40d4c | 0x103d40d4c | `__objc_methname` | `_mtgsig` | `TTModelBaseAddRequestSignature` ivar getter |
| 0x3d6ea7a | 0x103d6ea7a | `__objc_methname` | `T@"NSString",C,N,V_mtgsig` | 同上，property 类型编码 |
| 0x3f3b0cd | 0x103f3b0cd | `__objc_methname` | `mtgsig` | 同上，property getter |
| （+1 偏移） | 0x103fe951d | `__objc_methname` | `setMtgsig:` | 同上，setter |

真正的 header 名是**加密存储**的（见 §4.1）。解密后 2038 条字符串中与 mtgsig 相关的：

```
mtgsig                      (0x1002de5b4 → __bss 0x10503e2c5)   ← HTTP header 名
mtgsig_compatible_close     (0x1002de560 → 0x10503e270)         ← 配置开关 key
v5_mtgsig_compatible        (0x1002de57c → 0x10503e290)         ← logan metric
v5_mtgsig_duration          (0x1002ddfd8 → 0x10503e250)         ← logan metric
v5_exception_capture        (0x1002de598 → 0x10503e2b0)         ← logan metric
v5_req_sign_error           (0x100316008 → 0x105040450)         ← SAK 自有上报失败码
/v5/sign                    (0x100315fb4 → 0x105040421)         ← SAK 自有 HTTP 端点
mtgver / mtgVersion / mtg_version / mtg_logan / mtg_unsupport   ← SAK 版本/日志标记
```

`b'm-tgsig'` 确认 **0 处**；`mtsi` / `siua` 均与 mtgsig 无关（`mtsi` 是 Yoda 人脸 SDK 埋点，`siua` 是 SAKGuard 采集项代号）。

---

## 6. 【已证实】SAKGuard 自建 v5 HTTP 栈（func 0x100315834，len=7004）

该函数（及相邻 0x100315xxx）是 SAKGuard 自己的网络层，解密出的常量：

| 类别 | 明文 |
|---|---|
| 域名 | `https://pikachu.mykeeta.com`（配置 key `msp.url.pikachu`，模板 `https://%@`） |
| 端点 | `/v5/sign`、`/v5/device-info`、`/v1/scfg`、`/fingerprint/v1/info/report`、`/fingerprint/v1/app/bio/info/report` |
| 请求头 | `Content-Type: application/json`、`mtgver: 5.0`、`sailor-net-flag`、`MTXA.MSP`、`POST` |
| 参数 key | `region`、`cityId`、`appId`、`keeta_use_sakbaseModel` |
| 失败埋点 | `v5_req_sign_error`、`v5_/v5/sign`、`v1_scfg_error`、`v5_req_deviceinfo_error`、`v5_req_bio_report_error`、`v5_xid_fail3`、`v5_mitm` |
| ObjC 依赖 | classref `SAKGuardCommon`；selectors 含 `-sign:attachSiua:`、`-setHTTPMethod:`、`-setValue:forHTTPHeaderField:`、`-setURL:`、`-queryItemWithName:value:`、`-getSLCompassInfoWithID:` |

→ **`/v5/sign` 是 SAKGuard 自己上报/换取风控材料的端点（其请求本身用 action=4 本地签名），不是 App 业务请求 mtgsig 的来源。** 这解释了为什么抓包在业务 URL 上看到的 mtgsig 只能由 §4 的挂载点产生。

---

## 7. 未解清单（诚实列出，未查到就写未查到）

| # | 未解项 | 已尝试 |
|---|---|---|
| 1 | **mtgsig 的生成算法本体**（哈希/加密/编码/字段拼接顺序/密钥） | 已确认全部收敛到 `NativeBridge -call:withParam:`（0x100307340，36 B 纯转发）。该函数无 `__text` 内实现体，真实实现在 SAKGuard C++ `cppCore`（`lib/juice/`），本 Mach-O 的 ObjC 可达层不可达。x86/arm64 侧无 `CCCrypt`/`CC_SHA256`/`CCHmac` 调用点与之关联（全量 xref 已扫，见 `artifacts/static_crypto/crypto_xrefs.txt`） |
| 2 | `NativeBridge -call:withParam:` 的 C++ 实现体位置 | 未能在 `__text` 找到直接目标；`-call:withParam:` 只有 36 B。**下一步可用 `__objc_k_kylin`（Kylin IMP 注册表）+ dyld bind 表继续找，或用动态 hook** |
| 3 | ~~`0x1002db83c` 职责~~ **已解**（§4.5） | 已完整语义化：RFC-3986 规范串构造器（`%@ %@ %@` = METHOD+path+sortedQuery）+ `sequenceCount` 抗重放 + `arc4random` nonce + `userID`。**剩余未解**：`cipf_mapCar:` 的具体映射规则（该 selector 在 objc.json 无实例实现者，应为类方法，尚未定位其 IMP） |
| 4 | 谁调用 `0x1002de06c` | `bl` 调用者为 0（numpy BL imm26 全量扫描，非抽样），间接调用，静态无解（需动态栈回溯） |
| 5 | action 4 / 8 的参数数组语义 | action 5 已确定为 4 元素（§3）；4/8 各为 1 元素，元素内容需逐指令标注入参寄存器，未做完 |
| 6 | mtgsig 值的最终编码格式（base64 / JSON `{"a0":…}` / hex） | 已确认**值的容器**是 `@{mtgsig: <value>}` NSDictionary（§4.6，0x1002df9b4 + CFString 0x104fb3fa0）；值本身的编码仍未取到样例，需动态 |
| 7 | `aes_gcmEncrypt/Decrypt`（0x10033c888 / 0x10033cb34）的真实 GCM 实现 | 两函数只做 NSData 准备（`-length`/`-dataWithLength:`/`-bytes`/`-mutableBytes`）后转调下一实例方法，目标未定；与 mtgsig 无直接证据关联 |
| 8 | `km_encrypt:dkData:edkToken:`（0x10033c078）密钥信封机制 | 已确认调 `aes_gcmEncrypt` + `-intData:` 长度前缀，密钥/token 来源未定 |

**明确否定的假设（有证据，不是没查）**：
- ✗ mtgsig 不是 CommonCrypto 直调（全量 `bl`→`__stubs` xref：`_CCCrypt` 15 点、`_CC_SHA256` 19 点、`_CCHmac` 14 点，**均不在** 0x1002dxxxx / 0x10030xxxx / 0x10036xxxx 签名域，且无任何 `NativeBridge` ↔ CommonCrypto 的连接）
- ✗ 不是 SM4：本二进制唯一静态编译的分组密码是 SM4（S 盒 `__const 0x103557e30`、CK 表 `0x103557db0`、实现 0x10084e7a8），但该实现与 SAKGuard 无 xref 关联
- ✗ 不是 AES/DES 白盒：全文件指纹扫描（AES sbox/inv-sbox/Te0、DES SP-box0）**全部 NOT FOUND**；仅 `NVOpenSSLDesUtil` 用 OpenSSL 单 DES-ECB（服务于 TNCryptor 的 keychain 落盘，见 `docs/tncryptor_static.md`）
- ✗ 不是 Incognia：`mthfjqtltosvy:qzgnuzudhxerb:` 属 `ICGvxgwyslznknlggmumhr`（lead 已排除，本报告未重复追）

---

## 8. 下一步验证建议

### 8.1 动态（最小侵入，按优先级）

1. **`-[NativeBridge call:withParam:]` @ 0x100307340**——单个 hook 覆盖全部 5 种 action。打印 `x2`（action）、`x3`（NSArray 元素 description/类名/长度）。**这是唯一能拿到 mtgsig 算法输入输出的入口，且不依赖 signatureEnable 开关。**
   注意：`NativeBridge` 的实例方法可正常 ObjC hook；但本机 Frida agent **无 ObjC bridge**，需用 runtime C API（`class_getInstanceMethod` + `method_setImplementation`）或纯 Interceptor 打 0x100307340（PIE 需按 `基址 + (0x100307340 - 0x100000000)` 计算）。
2. **`+[SAKRequestSignatureProcessor signaturedJavaScriptRequestForV4WithURLString:method:bodyString:headerDict:error:]` @ 0x100365508**——直接看 JS 桥入参与返回的 dict（含 mtgsig 值的形态）。
3. **`-[NSMutableURLRequest setValue:forHTTPHeaderField:]`**（拦截层）过滤 `value == @"mtgsig"`——验证 §4 的挂载点是否真的被走到；若一直不命中，说明 `mtgsig_compatible_close`/`signBlackList`/`isIgnoreAll` 三者之一在拦截。
4. `+[SAKGuardCommon sign:attachSiua:]` @ 0x10033b5d4 作为对照（action=4）；用于区分"JS 桥签名"与"HTTP 拦截签名"两条路。

### 8.2 静态（可继续，成本低→高）

1. ~~反汇编 `0x1002db83c`~~ **已完成**（见 §4.5）：它是 RFC-3986 规范串构造器 + 抗重放序列号 + nonce + userID，**不是**签名值的后处理。
2. **`0x1002df548` 之后**（§4.6）：`dictionaryWithObjects:forKeys:count:` 产出的 `@{mtgsig: …}` 字典流向哪里——`+[NSURL URLWithString:]` 之后是否回到 NativeBridge，值得再追一层。
3. `0x10035d850`（len=0x2b4，logan 上报统一入口）——可反推 SAKGuard 埋点命名规律，辅助识别未解密字符串。
4. SAKGuard 自建 HTTP 栈 `0x100315834` 全量语义化——若 `/v5/sign` 会下发 mtgsig 相关的**密钥/材料**，则该值可能是"② 服务器下发"类而非纯客户端计算，直接改变白盒拆解策略。
5. 用 `static_crypto_sakstr.py` 的同一手法解密其它 SAKGuard/Kylin 域字符串（当前已覆盖 2079 个 `bl 0x1002d5248`；若存在第二种 seed 变体需另找解密函数）。
6. **动态验证规范串格式**：hook `-sortedArrayWithOptions:usingComparator:` 与 `_CFURLCreateStringByAddingPercentEscapes`（@0x1002dc338/0x1002dc440），可直接抓到真实请求的规范串明文。

---

## 9. 地址速查表

### mtgsig 主链
| 角色 | vmaddr | 备注 |
|---|---|---|
| `NativeBridge -call:withParam:` | **0x100307340** | native 唯一出口，len=36（**动态 hook 首选**）|
| `selref 'call:withParam:'` | 0x104d88070 | 全量 10 个 xref |
| JS 桥入口 `TTWebViewJSBridge -jsapi_addRequestSignature:` | 0x1030dfb34 | len=488 |
| `+[SAKRequestSignatureProcessor signaturedJavaScriptRequestForV4…]` | **0x100365508** | action=5，入参 @[url,method,body,headerDict] |
| `+[... signaturedJavaScriptRequestForURLString:…]` | 0x100365368 | action=8 |
| `+[... signaturedRequestForRequest:]` | 0x1003651bc | action=4 |
| `+[... signaturedWithMutableURLRequest:]` | 0x100365368 | action=8 |
| `-[SAKBaseHTTPRequest handleRequestSignature]` | 0x102a5a404 | len=140 |
| `-[SAKBaseHTTPRequest signatureEnable]` | 0x102a5a4f4 | lead 实测返回 0 |
| `-[SAKGuardQHOService signaturedRequestForRequestFromSakg:]` | 0x10035bef4 | 纯转发 |
| `-[SLKSIGlobal signRequest:withSign:withSiua:]` | 0x1025e85b8 | 转发 |
| `+[SAKGuardCommon sign:attachSiua:]` | 0x10033b5d4 | action=4 |
| `+[SAKGuardCommon shared]` | 0x10033ad40 | |

### mtgsig header 挂载（核心）
| 角色 | 地址 | 备注 |
|---|---|---|
| **`setValue:forHTTPHeaderField:` 调用点** | **0x1002de878** | func 0x1002de144 |
| header 名 CFConstantString | 0x104fb3f80 | `{ptr=0x10503e2c5,len=6}` |
| header 名解密调用 | 0x1002de5b4 | src=0x1034d6bc4, seed=0x2a, len=6 |
| header 名明文缓冲 | __bss 0x10503e2c5 | `"mtgsig"` |
| 配置开关 `mtgsig_compatible_close` | CFString 0x104fb3f20 / cfg 读 0x10034a028 | 可关闭兼容模式 |
| metric `v5_mtgsig_compatible` | CFString 0x104fb3f40 / 上报 0x10035d850 | code=200 + 耗时 ms |
| metric `v5_exception_capture` | CFString 0x104fb3f60 | code=1012 |
| 包装/调用者 | 0x1002de06c（mutableCopy） | 其自身 bl 调用者=0（间接调用） |
| **规范串构造器（mtgsig 输入）** | **0x1002db83c**（len=6400） | 见 §4.5；2 个调用者：0x1002ded1c / 0x1002df964 |
| **兄弟签名函数（产出 `@{mtgsig:…}`）** | **0x1002df548**（len=2620） | 见 §4.6 |

### mtgsig 规范串（输入）关键地址（§4.5）
| 角色 | 地址 | 明文/说明 |
|---|---|---|
| `sortedArrayWithOptions:usingComparator:` | 0x1002dbe8c | query 参数排序 |
| `cipf_mapCar:`（类方法，IMP 未定位） | 0x1002dbef8 | 逐项映射 |
| `componentsJoinedByString:` | 0x1002dbf20 | 拼接 |
| **格式串 `%@ %@ %@`** | CFString 0x104fb3e20 / __bss 0x10503e211 | `METHOD path sortedQuery` |
| RFC3986 百分号编码 | `_CFURLCreateStringByAddingPercentEscapes` @ 0x1002dc338 / 0x1002dc440 | leaveUnescaped=`-._~`(0x104fb4020)、toBeEscaped=`:/?#[]@!$&'()*+,;=`(0x104fb4040) |
| **`-[NativeBridge sequenceCount]`** | 0x1002dc56c | 抗重放序列号（getter） |
| **`-[NativeBridge setSequenceCount:]`** | 0x1002dc8bc | 配置 key `sakguard_sequence_key`（`bl 0x10035d340` 读取） |
| `_arc4random` | 0x1002dca10 | nonce / 随机数 |
| `SAKEnvironment -environment`→`-user`→`-userID` | 0x1002dcf9c / 0x1002dcfc4 / 0x1002dcfe4 | 用户标识 |
| metric `v5_addsigprocessor` | CFString 0x104fb3e80 / 上报 0x10035d850 | 本构造器的 logan 名 |
| userAgent / contentType / contentEncoding | CFString 0x104fb3fc0 / 0x104fb3fe0 / 0x104fb4000 | 由 0x1002df548 消费（§4.6） |

### 字符串解密器
| 角色 | 地址 |
|---|---|
| 解密函数 | **0x1002d5248**（len=200）`out[i]=in[i]^((seed+3i)&0xff)` |
| 调用点总数 | 2079（全量 `bl` 扫描） |
| 产物 | `artifacts/static_crypto/sak_strs.txt`（2038 条明文） |

### 相关但不同源
| 角色 | 地址 | 说明 |
|---|---|---|
| `NVOpenSSLDesUtil -encryptWithString:key:` | 0x102873bd0 | OpenSSL 单 **DES-ECB**（TNCryptor keychain 落盘，见 tncryptor_static.md） |
| `+CommonCryptKey` | 0x102874f0c | MD5 派生 key |
| SM4 实现 | 0x10084e7a8 / S 盒 0x103557e30 / CK 0x103557db0 | 本二进制唯一静态编译分组密码 |
| `mtg::crypto::TwofishCrypt` | 0x105185520 | MeituanGuard C++ 命名空间（typeid 字符串），与 mtgsig 不同源 |
| SAKGuard 自建 HTTP 栈 | 0x100315834（len=7004） | `https://pikachu.mykeeta.com` + `/v5/sign` 等 |
| SAKGuard 源码路径泄露 | `__cstring` | `/Users/sankuai/.jenkins/workspace/SAKGuard-obfuscation-v2/SAKGuard/SAKGuard/cppCore/lib/juice/` |

---

*生成：静态分析（未连接设备、未使用 Frida、未执行 cap_run.py）。所有"已证实"结论均可用第 1 节脚本复现。*
