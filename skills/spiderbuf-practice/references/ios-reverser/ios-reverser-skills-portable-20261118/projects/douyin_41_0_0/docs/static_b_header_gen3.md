# static_b_header_gen3.md — task-9 静态G：app HTTP 安全头统一写点与值生成调用链精定位

> 样本：`projects/douyin_41_0_0/ipa/app_bundle/AwemeCore`（1,036,201,232 B，MH_DYLIB，cryptid=0，已 strip）
> 口径：**AwemeCore 的 VA == 文件偏移**（__TEXT vmaddr=0/fileoff=0；见 gen2 §1 校准），本文件所有地址可直接在 IDA/hex 里用。
> 纯静态：只读 PC 二进制与既有索引，未连设备、未联网。动态事实来自 lead（标注"动态"）。
> 工具：`scripts/static_b_hdr3_tu.py`（本轮新建，只读）、`scripts/static_b_hdrgen2.py`、`scripts/static_b_imports.py`。
> 置信度：**A** = 反汇编逐条 + 字符串/符号解析闭合；**B** = 结构清楚、语义有 1 处未定；**C** = 候选/推断（UNVERIFIED，附区分实验）。

---

## 0. 结论速览

| 头 | 值生成（静态定位） | 写入点（静态） | 算法/容器 | 置信度 |
|---|---|---|---|---|
| x-ss-stub | `+[TTNetworkUtil md5Hex:]` @`0x12E2452C` → CC_MD5 + `%02X` 大写 32 hex | TU 内 `0x12E5410C`（request->vtbl[0x68]） | MD5(body)；body=multipart `finalFormDataWithHttpRequest:`，无 form 时退 `HTTPBody` | **A**（gen2 闭合，本轮再加 body 优先级逐条证据） |
| x-ss-dp | **值提供者 `0x1290B9F0`**：返回全局对象字段 `+0x180`（fallback `+0x130`）里的 `std::string` 引用 | `0x12DFEE14`（func `0x12DFEC9C`）经 `0x12E00780(w3=0)`→`0x12E007F8` | 运行时状态字符串（非纯算）；容器=HttpRequestHeaders | **B**（值语义未定，见 §4.2） |
| x-khronos | 候选中（动态已证=unix 秒级时间）；TU 内无构造 | TU 内无；不在任何 helper 已知写点 | 时间 | **B**（动态值 A，静态生成点未定位） |
| x-argus | 动态已证 `base64(LE32(unix秒))`（695/695）；TU 内无构造 | 不在已知 helper 写点 | base64+u32 | **B**（动态 A；静态生成点未定位） |
| x-ladon | 动态已证 `base64(4×0x00)`（695/695）；TU 内无构造 | 同上 | base64 常量 | **B**（同上） |
| x-gorgon (26B) | **未定位**；候选区见 §7 | 不在 TU/33 个 helper 写点 | 未定 | **C**（UNVERIFIED） |
| x-helios (36B) | **未定位**；名字全镜像 0 命中 → 运行时拼接/解密 | 未定位 | 未定 | **C** |
| x-medusa (445–1037B) | **未定位**；名字全镜像 0 命中 | 未定位 | 未定 | **C** |

**本任务的三个硬结论（A 级）**

1. **TU `0x12E53500..0x12E55104`（TTHttpTaskChromium 的 CreateURLFetcherOnNetThread，1793 条指令）里只有 2 个请求头写入点**：
   - `0x12E53D88`：`NSURLRequest.allHTTPHeaderFields` **整体拷贝循环**（跳过 `x-bd-content-encoding`，非 NSString 值经 `stringWithFormat:@"%@"` 转换）→ 只搬运已有 ObjC 头，**不生产安全头值**；
   - `0x12E5410C`：`X-SS-STUB = uppercase MD5(body)`。
   → **不存在「一个 loop 把全部安全头写入」的统一循环**；`x-khronos/x-argus/x-ladon/x-gorgon/x-helios/x-medusa` 都不在该 TU。

2. **统一写头接口是原生 helper 族，不是 ObjC setter**：
   - `0x12E00780(owner, &std::string name, &std::string value, w3)` → `owner+0x4D8`（`HttpRequestHeaders` 容器）→ `w3==0` 走 **Add** `0x12E007F8`；`w3!=0` 走 **Set/覆盖** `0x12E566A8`；
   - std::string→string_view 规范化在 `0x12E007B4`（**libc++ 布局 A 级实证**，见 §3.2）；
   - 全 `__text` 33 个 `0x12E566A8` 调用点已逐个映射头名（§3.4）：**没有 6 个目标头中的任何一个**；`x-ss-dp` 是唯一走 `0x12E00780` 的目标头。

3. **`0x12EE59E4` 没有 provider 函数指针**：它是 8 字节 thunk `mov x0,x21; b 0x12E5EA98`，把「头名字符串视图」插入 `ctx+0x358` 的 `std::vector<std::pair<std::string,std::string>>`（元素 stride `0x30`）。35 项名单就是通过它注册的（§5）。**「35 项名单 → provider 函数地址」的静态映射不存在（A 级否定）**。

**动态回填（lead，A 级动态）**：ObjC 头 setter 路径 5 hook、90s 冷启动 **0 次触发** → 已死路；hook `0x12E53500` 入口后 `[[x0]+0]+0x68` = `0x12E213CC`，静态复核为 **holder 自身 vtable[0x68]（URL fetcher 创建方法）**，真正 setter 在 `*(holder+0x38)` 的内层 request 对象 vtable[0x68]（§6）。

---

## 1. 方法与工具

| 工具 | 作用 | 备注意义 |
|---|---|---|
| `scripts/static_b_hdr3_tu.py`（本轮新建） | `--tu LO:HI --summary/--list/--refs`（区间内全部引用/写入点/回边）、`--disasm`、`--find-str`、`--str-refs`、`--slot-funcs SLOT`、`--import-refs SYM`、`--callers TARGET`、`--func-info VA`、`--headermap TARGET`、`--json-out` | `--headermap` 是本次定位「哪些函数写什么头」的主力：对每个 BL 站点取其所在函数并 dump 函数内 cstr 引用 |
| `scripts/static_b_hdrgen2.py` | MachO 读取/cstr/函数起点/指针解析/`--strrefs`/`--resolve`/`--scan-vtbl-call` | **本轮修了 `decode_ptr`**（见 §1.1） |
| `scripts/static_b_imports.py` | `--binds/--stub/--stub-range` 解析 import stub → 真实符号（CC_MD5、std::string::assign 等） | 合并结论见 gen2 §10 |

### 1.1 修工具 bug：`decode_ptr` 把 chained fixup 的 bind 位搞错（A 级）

旧代码把 arm64e 指针 `bit0` 当 bind 标志，导致 `__objc_selrefs` 里大量奇地址指针解析失败（例如 `allHTTPHeaderFields` 槽解不出）。
正确布局（`dyld_chained_ptr_64_rebase`）：`target:36(bit0-35) | high8:8(bit36-43) | reserved:7 | next:12 | bind:1(bit63)`。

```python
if (raw >> 63) & 1: return None                       # bind（本二进制未用）
target = raw & 0xFFFFFFFFF
high8  = (raw >> 36) & 0xFF
return target | (high8 << 56)
```

修复后本轮新解出的 selref（全部 A 级）：`0x38E19C70=allHTTPHeaderFields`、`0x38EC7430=countByEnumeratingWithState:objects:count:`、`0x38E7E868=caseInsensitiveCompare:`、`0x38E93258=class`、`0x39045E70=isKindOfClass:`、`0x394CDE28=valueForKey:`、`0x3918DC38=protectTimeout`、`0x38EF4A30=delayTimeMills`、`0x39428A28=stringWithFormat:`。

---

## 2. TU `0x12E53500..0x12E55104` 全量结构（A 级）

- 函数起点 `0x12E53500`，next func start `0x12E55104`，**1793 条指令**，**404 个 BL 调用**，**2 个 `request->vtbl[0x68]` 写入点**，**5 处回边**（`0x12E53634 cbz→0x12E5353C`、`0x12E53DC0 b.ne→0x12E53C8C`、`0x12E53DE0 cbnz→0x12E53C5C`、`0x12E54D18 b→0x12E54D0C`、`0x12E54FBC b→0x12E54E38`）。
- 身份（A 级）：函数内引用 `TTHttpTaskChromium.mm`（cstr `0x2B379A15`）、`CreateURLFetcherOnNetThread`（cstr `0x2B379A81`）、错误串（`0x3444FFA8 "TTHttpRequestChromium is nil! "`、`0x3444FFC8 "!!! Threading issue: url is invalid !!!"`、`0x3444F0A8 "Info %s: %@"`、`0x3444EB28 "Error %s: %@"`）→ `TTHttpTaskChromium` 的「在 net 线程创建 C++ URLFetcher」方法。

### 2.1 逐段时序（地址 → 语义）

| 段 | 语义 | 关键锚点 |
|---|---|---|
| `0x12E53500..0x12E5361C` | 入口：`ldrb w8,[x0,#0x30]; cbz`；`+0x30 != 0` 走「is_complete_ 为真/任务已销毁」日志早退分支 | cfstr `0x3444FF88`、`0x2B379A81` |
| `0x12E5361C..0x12E53AA0` | HTTPMethod 归一与 request 初始化：`uppercaseString`/`isEqualToString:` 比较 POST/PUT/DELETE/HEAD/PATCH/OPTIONS；`bl 0x12E55104`（同 TU 下一函数，`x0=sp+0x120`, `x2=x22`） | cfstrs `0x34369908`/`0x34369928`/`0x34369968`/`0x343698E8`/`0x34369948`/`0x3444FFE8`；`0x12908D48`、`[x19]->vtbl[0x70]` |
| `0x12E53AF8..0x12E53BF4` | 弱对象（`objc_loadWeakRetained`）取 `protectTimeout`（`double`）× `1000.0`（常量 `0x29D87B68`）→ `request->vtbl[0x190](int)`；`delayTimeMills`（int）→ `request->vtbl[0x220](int)` | selrefs `0x3918DC38`、`0x38EF4A30` |
| **`0x12E53BF4..0x12E53DE0`** | **`allHTTPHeaderFields` 拷贝循环**（见 §2.2）：逐个头 `request->vtbl[0x68](name,value)` | `0x12E53D88` 写入点 |
| `0x12E53DE4..0x12E53F90` | 循环后清理 + `Content-Type` / `x-tt-encrypt-info` / `x-metasec-bp-body-compress` / `content-encoding` / `Referer` 相关分支（`objectForKey:`、`valueForHTTPHeaderField:`、`ignoreCaseValueForHTTPHeaderField:`） | cfstrs `0x3436A188`、`0x34450008`、`0x34450028`、`0x34450048`、`0x343F9508`、`0x343F9528` |
| **`0x12E53F90..0x12E54130`** | **x-ss-stub 段**：取 body（form.finalFormData 优先）→ `md5Hex:` → 大写 hex → 写 `X-SS-STUB` | `0x12E540B8`（md5Hex）、`0x12E5410C`（写头） |
| `0x12E54130..0x12E54530` | body 压缩（`TTBodyCompressInfo`、`constructCompressLog:beforeSize:afterSize:`）、上传文件参数（`uploadFilePath/Offset/Length`）、`date`/`timeIntervalSince1970` | classref `0x3951D520` + selref `0x39006E88`；`0x38EBAF98` |
| `0x12E54530..0x12E54B2C` | TTNetworkManager / 布尔配置开关（`enableHttpCache`/`enableCustomizedCookie`/`bypassProxy`/`headerBlock`/`dataBlock`/`followRedirect`/`authCredentials`/`username`/`password`/`setFetcherPriority_:` 等）→ 虚调用（slot `0x10/0x40/0x48/0x38/0x90/0xB0/0x50/0x178/0x1F0/0x1F8`）——**都不是写头** | classref `0x3950D780`（`+shareInstance` `0x393D5378`） |
| `0x12E54B2C..0x12E55104` | 剩余回调/标志/收尾（含回边 `0x12E54D0C`、`0x12E54E38`） | — |

### 2.2 `allHTTPHeaderFields` 拷贝循环（A 级，Q1 否定证据）

```
0x12E53BF4  x1 = &selref[0x38E19C70]      ; allHTTPHeaderFields
0x12E53BFC  x0 = x27                       ; ObjC request/task
0x12E53C04  objc_msgSend                   ; → NSDictionary
0x12E53C0C  objc_retainAutoreleasedReturnValue ; x20
0x12E53C24  x28 = objc_retain(...)          ; 字典
0x12E53C2C  for (key in x28) {             ; NSFastEnumeration(countByEnumerating...)
0x12E53CA8    x25 = state.itemsPtr[i]       ; NSString* 头名
0x12E53CC4    if (flag[sp+0x88] && x25)
0x12E53CC4      [x25 caseInsensitiveCompare:@"x-bd-content-encoding"] == NSOrderedSame → continue
0x12E53CE0    x20 = [x28 valueForKey:x25]
0x12E53CFC    if (![x20 isKindOfClass:[classref 0x3950C650 class]])
0x12E53D20      x20 = [NSString stringWithFormat:@"%@", x20]   ; 非 NSString 值兜底转字符串
0x12E53D54    x28b = [[sp+0x80]+0x28]      ; TTNet native request
0x12E53D5C    std::string(sp+0xC0, x25)    ; name  ← 0x12AF028C
0x12E53D74    std::string(sp+0xA8, x20)    ; value ← 0x12AF028C
0x12E53D78    x8 = [[x28b]+0x68]; x0=x28b; x1=sp+0xC0; x2=sp+0xA8
0x12E53D88    blr x8                        ; request->vtbl[0x68](name,value)
             }
```

**结论**：该循环只**搬运** ObjC 层已存在的头，值来源是 `NSURLRequest.allHTTPHeaderFields`；**它不生成任何安全头**。因此 x-gorgon/x-helios/x-medusa 的值不可能来自这里（除非某个上游 ObjC 组件已把值塞进 allHTTPHeaderFields——动态已证 ObjC setter 0 命中，见 §0 回填）。

---

## 3. 写头 ABI 与 helper 族（A 级，Q4 的基础）

### 3.1 两套 ABI

**A) C++ 虚接口（TU 内使用）**：
`request->vtbl[0x68](x0=request, x1=&std::string(name), x2=&std::string(value))`，无返回值要求。
`request` 获取：`holder`（`0x12E53500` 的 `x0`）→ `*(holder+0x38)`（TU 内 `0x12E54084 ldr x20,[x23,#0x28]`，`x23=x0+0x10`）。

**B) 原生 helper 族（TTNet 内部大量使用）**：

```
0x12E00780  setter 包装
    入口: x0=owner(context/request)  x1=&std::string(name)  x2=&std::string(value)  w3=sel
    0x12E0078C  x0 += 0x4D8                  ; → HttpRequestHeaders 容器
    0x12E00790  cbz w3 → Add 分支
    w3!=0: 0x12E00794 bl 0x12E007B4(规范化) → 0x12E00798 bl 0x12E566A8   ; Set/覆盖
    w3==0: 0x12E007A0 bl 0x12E007B4(规范化) → 0x12E007A4 bl 0x12E007F8   ; Add
```
- `0x12E566A8` ABI：`x0=HttpRequestHeaders*`，`x1=&string_view{ptr,len}(name)`，`x2=&string_view{ptr,len}(value)`（函数内 `ldp x0,x1,[x1]` 取 name view）。33 个调用点（§3.4）。
- `0x12E007F8` ABI 同 `0x12E566A8`；错误路径串 `0x2B67F152 '../../net/http/http_request_headers.cc'`、`0x2B67F179 'invalid key '`。

### 3.2 libc++ `std::string` → `string_view` 规范化 `0x12E007B4`（A 级实证）

```asm
ldrsb w8, [x1, #0x17]      ; 取第 23 字节（有符号）
cmp   w8, #0
ldp   x9, x10, [x1]        ; [0]=ptr, [8]=size
csel  x9, x9, x1, lt       ; long → ptr；short → 指向自身
and   x8, x8, #0xff
csel  x8, x10, x8, lt      ; long → size=[8]；short → 第 23 字节
stp   x9, x8, [sp, #0x10]  ; name view
... 同样对 x2 → value view
```
→ **libc++ 布局**：`byte[23]` 符号位=1（长串）时 `ptr=[0]`/`size=[8]`；否则 `ptr=self`/`size=byte[23]`。Hook 里按此读即可（gen2 §8.1 已同步修正）。

### 3.3 `0x12E5EA98` = 头对容器插入（A 级，元素布局已定）

```
0x12E5EA98  0x12E5EAA8 bl 0x12E2400C       ; key 查找（容器,x1=key）→ 位置
            0x12E5EAAC ldr x8,[x19,#8]      ; end
            0x12E5EAB4 b.eq → ret           ; 已存在则直接返回（不重复插入！）
            0x12E5EAD8 ... sub x9,x1,begin; sdiv #0x30; madd → 目标槽
            0x12E5EB04..0x12E5EB20 后移（每次 +0x30，调 0x12E5EB38）
            0x12E5EB28 bl 0x12E29B0C        ; vector 插入辅助
            0x12E5EB34 b  0x124A3E10        ; 收尾
0x12E5EB38  元素拷贝：对 [src] 与 [src+0x18] 各做一次 std::string operator= → pair<string,string>
```
→ 容器 = `std::vector<std::pair<std::string,std::string>>`（**stride 0x30**）；插入按 key 去重；**注册时只填 name，value 留空**。

### 3.4 全 `__text` 33 个 `0x12E566A8` 调用点 → 头名映射（A 级）

| 调用点 | 所在函数 | 写入的头名/值（A 级串证据） |
|---|---|---|
| `0x12E53D4`（=0x12EE53D4） | `0x12EE52F4` | **pair 表循环写头**（§5.3），表来自配置解析 |
| `0x12EE5504` | `0x12EE5438` | `smbyttnet = "1"`（配置 `[ctx+8]+0x12E8` 为真时） |
| `0x12E0164C` | `0x12E0152C` | `Referer`（+ `privacy_mode` 等配置日志） |
| `0x12E016B0`(→`0x12E007F8`) | `0x12E0152C` | `User-Agent`（有回调则取回调值，否则默认） |
| `0x12E3B6C4` | `0x12E3B3E8`（`url_fetcher_core.cc` StartURLRequest） | `POST/PATCH/HEAD/OPTIONS`、loadParams 等 |
| `0x12E7E870` | `0x12E7E71C` | http_request_headers.cc 解析（非生产头） |
| `0x12EE49EC/0x12EE4A90` | `0x12EE47D4` | `Sec-CH-Partitioned-Cookies` 等 cookie 分区头 |
| `0x12EF7C58` | `0x12EF7B9C` | `x-client-ip-v4`、keep-alive、chunked |
| `0x12F01C98` | `0x12F01AB0` | `Content-Encoding/Content-Language/Content-Location` |
| `0x12F020FC` | `0x12F02048` | `x-common-params-v2` |
| `0x12FEE024` | `0x12FED8E8` | `x-ttnet-origin-url`、`x-ttnet-bypass-sandbox`、`x-metasec-ttnet-native-drop`、`x-metasec-bypass-ttnet-features`、`x-tt-ptc-params`、`x-metasec-bypass-mssdk`、`x-metasec-mssdk-used`、`ad_fold_adaptation=1` |
| `0x13096FA0` | `0x13096DB0`（`http_dns_transaction_base.cc`） | `x-metasec-bypass-mssdk = "1"` |
| `0x1310A13C` | `0x13109E58` | （无头名串） |
| `0x135CCA7C/CCAA0` | `0x135CC9C0` | `"1"` |
| `0x136D6F2C/6F50` | `0x136D6DFC` | `"1"` |
| `0x1397E284/E2F8/E34C/E460/E4F4` | `0x1397DDE8`（`tt_encrypt_key_manager.cc`） | `x-tt-abtest`、`x-tt-ext-info`、`x-tt-request-tag`(×2) |
| `0x1397F998` | `0x1397F838` | （无） |
| `0x13983394` | `0x13983274` | （无） |
| `0x13983544` | `0x139834C4` | （无） |
| `0x13A7D12C/D1A4` | `0x13A7CF70` | PUT/DELETE/PATCH loadParams |
| `0x14177530` | `0x141773E4` | `x-tt-request-tag` |
| `0x14E20D58` | `0x14E20C70` | （无） |
| `0x157AC75C` | `0x157AC6D0` | （无） |
| `0x12BF79F4`、`0x12E00798` | 自身/包装 | — |
| `0x12CD5D70` | `0x12CD58C8` | `x-metasec-bypass-mssdk = "1"` |
| `0x12E60?`（无） | — | — |

**A 级否定**：33 点里**没有任何** x-gorgon / x-helios / x-medusa / x-khronos / x-argus / x-ladon 字面量；`x-ss-dp` 走 `0x12E00780`（6 个调用点之一），`x-ss-stub` 走 `request->vtbl[0x68]`。

另一组：`0x12E00780` 的 6 个调用点 → `0x12CCCB38`、`0x12CD1D34`、**`0x12DFEC9C`（x-ss-dp）**、`0x12DFEEE4`、`0x12E3BE80`(×2)；其中 `0x12CCCB38`/`0x12CD1D34` 位于小循环内（名字来自运行时变量，静态无字面量）。

---

## 4. 每个头值的来源映射（Q2 答案）

### 4.1 x-ss-stub（A 级，闭合）

- 生成：`0x12E53F98` `[task 'HTTPBody']` → x19；`0x12E53FB4` 另建 std::string（cstr `0x2ADF28F0`，尚未解内容）；`0x12E53FC4` `x20=[task 'form']`；`form==nil` → body = `HTTPBody`；否则 `0x12E54004` `[form 'finalFormDataWithHttpRequest:']`（selref `0x38F72858`）→ body；`0x12E54054` `[form 'getContentType']`。
- 计算：`0x12E540A8` classref `TTNetworkUtil`（`0x3950E9D8`）→ `0x12E540B8` `+[TTNetworkUtil md5Hex:]`（IMP `0x12E2452C`；内部 `CC_MD5(bytes,length,digest)` + `appendFormat:@"%02X"`（cfstring `0x3437BF08`）→ 32 大写 hex）。
- 写入：`0x12E54100/0x12E54104/0x12E5410C`：`x1=sp+0xA8`（std::string "X-SS-STUB"，cstr `0x2B379B2F`），`x2=sp+0x90`（std::string 值），`x0=request`，`blr [*(request)+0x68]`。
- **body 优先级已逐条实证**：`form` 优先（multipart finalFormData），无 form 才退 `HTTPBody`。

### 4.2 x-ss-dp（B 级）

- 写入点：`0x12DFEE14`（func `0x12DFEC9C`，TU 内另一处出现 `0x12ECFD50` 只是 35 名单构造器里的名字 adrp）：
  ```
  0x12DFEE0C  x1 = cstr "x-ss-dp" (0x2B68A5CE); x0=sp+8; bl 0xF9B4DF8(std::string ctor)
  0x12DFEE24  bl 0x1290B9F0              ; ← 返回值提供函数
  0x12DFEE1C  x2 = 0x1290B9F0 的结果（std::string*）
  0x12DFEE30  w3 = 0
  0x12DFEE38  bl 0x12E00780              ; → Add(0x12E007F8) 写 x-ss-dp
  ```
- 值提供者 `0x1290B9F0`（A 级结构）：`bl 0x12B09E34` 取全局对象 → `x19 = 对象+0x180`；若 `0x1290AE24`/`0x1290AE50` 判定通过返回 `x19`；否则 `0x1290BA38` → 对象另一路 `+0x130`。→ **x-ss-dp 值不是现场计算，而是从全局状态对象里取现成 std::string**（语义未定：候选=session/设备/网络状态串；见 §10 E8）。
- `0x1290B9F0` 有 23 个调用者（`0x1290B67C`、`0x12BBC228`、`0x12CCF640`、`0x12CD58C8`、`0x12DFDEC0`、`0x12DFEC9C` 等）→ 说明该状态字段在多处被复用（不是 x-ss-dp 专属）。

### 4.3 x-khronos / x-argus / x-ladon（B 级：动态已知算法，静态生成点未定位）

- **A 级否定**：这 3 个头名在 AwemeCore 内唯一代码引用就是 35 项名单构造器 `0x12ECFB34`（`0x12ECFD90/D0/D...`），**TU 内 0 次**、33 个 helper 调用点 0 次。
- 动态：`x-khronos`=unix 秒；`x-argus`=`base64(LE32(unix秒))`（695/695）；`x-ladon`=`base64(4×00)`（695/695）。
- 静态推断（C）：生产者很可能在 `0x12E5EA98` 容器的**消费侧**（容器 value 字段在 send 前由某 provider 填充）或 ms/bypass 层（§7）；给出 E1/E2 实验区分（§10）。

### 4.4 x-gorgon / x-helios / x-medusa

未定位。候选清单与判据见 §7；值长度如何决定：动态 26B / 36B / 445–1037B（注意 x-helios 有三处长度口径冲突：36B、30B、40 字符 b64 → 见 gen2 §7）。静态侧未找到长度常量绑定（C 级）。

---

## 5. 注册链：35 项名单如何进入请求（A 级）

### 5.1 `0x12EE5438` = `URLRequestHttpJob::StartTransactionInternal`

- 边界 `0x12EE5438..0x12EE59C0`（0x588B）。串证据：`0x2B68A2DF 'StartTransactionInternal'`、`0x2B68A100 '../../net/url_request/url_request_http_job.cc'`、`0x2B68A1?? 'MaybeStartTransactionInternal'`。
- 时序：
  1. `x21 = x19 + 0x358`（pair 容器指针）；
  2. 7 次 `bl 0x12EE59E4`（→`0x12E5EA98`）注册：`x-ttnet-bypass-sandbox`、`x-bd-client-key`、`x-tt-oec-opaque-enable`、`force_tt_hpack_optimization`、`x-ttnet-scene-type`、`x-ttnet-origin-url`、`x-tt-ptc-params`（string_view 表在 `__const 0x3251AEC0`，每项 16B `{ptr,len}`）；
  3. 2 次 `bl 0x12F01FEC` 注册前缀：`x-metasec-`、`x-ttnet-ctl-`；
  4. **`0x12EE5480 bl 0x12ECFB34`（x0=x19）**：把 **35 项头名**全部插入同一容器（gen2 §4.2 全表）；
  5. `0x12EE54E0`：若 `[[x19+8]+0x12E8] != 0` → `bl 0x12E566A8` 写 `smbyttnet = "1"`；
  6. 后续：cookie 分区头（`Sec-CH-Partitioned-Cookies`/`Cookie.PartitionedCookiesInRequest`/`SetCookieHeaderAndStart`）、`x-ttnet-httpcache-enable` 缓存开关、`Sec-CH-*`/`Expect-CT` 等；`0x12EE5990` stack-guard 校验。
- **无 provider 函数指针**：`0x12EE59E4` = `mov x0,x21; b 0x12E5EA98`（8 字节 thunk）→ 注册=插 name（value 空）。**A 级否定 lead 的「provider 映射」假设**。

### 5.2 35 项名单构建器 `0x12ECFB34`（A 级）

`0x12ECFB34..0x12ECFE7C`：先 `std::string "1"`，再按顺序构造 35 个 `std::string`（名字全表见 gen2 §4.2 / JSON `header_names_35`），循环 `0x12ECFE08..0x12ECFE44` 对每个 `bl 0x12E5EA98` 插入容器（`x0=容器`、`x1=&std::string`）。

### 5.3 `0x12EE52F4` = 「pair 表 → 逐个写头」循环（A 级，Q1 的另一半）

```
0x12EE52F4  x19=x4 容器, x20=x3, x21=x2, x22=x0(name std::string)
0x12EE531C  bl 0x12FF1CE8(x0=x3)        ; 谓词；假 → 直接跳过
0x12EE5340  bl 0xF9B5A68(x0=x22视图, x2=x21, x3=&sp+0x38, x4=&sp+0x30, x5=&sp+0x28)
            ; ↑ 解析出 3 个输出：sp+0x38 = std::vector<std::string>（flat name/value 交替表）
            ;   sp+0x30 / sp+0x28 → 存 [x20+0x1228] / [x20+0x1230]
0x12EE5364  begin=[sp+0x38], end=[sp+0x40]；stride 0x18（std::string）
0x12EE5378  循环：
              name  = begin[i]   → {ptr,len} @sp+0x18
              value = begin[i+1] → {ptr,len} @sp+8
              x0 = x19(容器)；bl 0x12E566A8  ; ← 写头！
              begin += 0x30（每轮 2 个 string）
0x12EE53E8  bl 0x12AEEC B8 释放临时 vector
```
→ **这就是「loop over name/value 表写头」的实锤**：表来自 `0xF9B5A68`（把某个配置/回调给的结构解析成 flat 字符串列表），每对 (name,value) 直接写进请求头。**该循环写哪些头取决于运行时输入**（静态看不到字面量）→ 是排查 x-gorgon 等头的候选注入点之一（实验 E3）。

---

## 6. vtbl[0x68] 候选与「真正的 per-header setter」（Q3 部分）

- 动态：hook `0x12E53500` 入口，`x0`=holder，`[[x0]+0]+0x68` = `0x12E213CC`。
- 静态：`0x12E213CC` 是 holder 的 **vtable[0x68]**（vtable base **`0x323A4B40`**，slot index 13；该 vtable 附近全是 `0x12F1792C/0x12FCD74C/0x130067B8/...` 方法）。
- `0x12E213CC` 角色（A 级）：`TTHttpTaskChromium` 请求启动方法 —— 首句 `0x12E213F0 bl 0x12E53500`，随后做 `fileDestinationURL`/`path`/`isFileAppend`/`isUserSpecifiedHeaderCallbackExist`/`recvHeaderTimeout`/`headerBlock` 处理与 vtable 调用 → **URL fetcher 创建 + 请求配置，不是 per-header setter**。
- **真正的 setter**：`req = *(holder+0x38)`（内层 TTNet request 对象）；`setter = *(*(req)+0x68)`。
  - 静态无法唯一化：`--scan-vtbl-call 0x68` 全 `__text` 14,856 命中；候选实现应满足「x0=req, x1=&std::string name, x2=&std::string value」且内部 `add x0,x0,#0x4D8` 或调 `0x12E566A8/0x12E007F8`（helper 族已全映射，但未找到该签名函数 → 可能经 `0x12E00780/0x12E566A8` 间接实现或在未扫描的 thunk 里）。
  - **运行期取法（推荐）**：在 `0x12E53500` 入口取 `req=*(x0+0x38)`，再 `setter=*(*(req)+0x68)`，用 `setImmediate`/延迟 attach（避免 hook 当前栈帧），见 §8。
- holder 对象类型：vtable `0x323A4B40`，无 RTTI（typeinfo 槽为 0，`-fno-rtti`）；从 TU 串与调用关系判为 `TTHttpTaskChromium` 内部 C++ holder（B 级）。

---

## 7. 未解头候选区与判据（Q3）

| 候选 | 地址/证据 | 为什么是候选 | 判据（区分实验） |
|---|---|---|---|
| ms(MetaSec) SDK ObjC 层 | `MSManagerML`（29 方法，IMP 全表见 gen2 §5）：`getFeatureHash:Body:` `0x796074C`、`queryMsRiskInfo` `0x795FF2C`、`getReportRaw:customInfo:mode:` `0x7960360` | 3 个未解头长度大（36B/445–1037B）像风控 SDK 产物；`+enableVmpStackTrace` 证明 ms 含 VMP | E4：hook 3 个方法，返回串与 x-helios/x-medusa 逐字节比对；命中即得生产者 |
| ms C 模块 TU | `0x78E2054..0x78E4FF4`（约 120 小函数）：`METASEC`/`ms_config.h`/`HTTP_CALLBACK`/`WS_CALLBACK`；内嵌 b64（`0x78E2C90` 68B、`0x2B3423D0` 56B）与 `__DATA` blob（`0x78E277C..`） | 名字 0 命中 → 值可能在此拼接/解密；b64 常量与 26/36B 长度可对上 | E5：对该 TU 每个函数 `--strrefs` + 熵扫描找 26/36/495 长度常量或 b64 编码调用；hook 其导出/入口 |
| encrypt key manager | `0x1397DDE8`（`./net/tt_net/encrypt/tt_encrypt_key_manager.cc`）5 处写头：`x-tt-abtest`/`x-tt-ext-info`/`x-tt-request-tag` | 与加密头同族代码，可能也写 gorgon 等（但 33 点映射已排除该函数写 6 头） | E6：hook `0x1397DDE8` 内 5 个 `0x12E566A8` 调用点，看运行时 name 是否出现目标头 |
| 加密/VM 层 | tc 容器 VM 已解（gen2 §6）；`static_b_signature_scan.json` | gorgon 26B 首 2B 恒 `84 04` 像"版本前缀+MAC" | E7：hook 通用 b64/hex 编码器输出侧，按长度筛 26/36 |
| 35 名单容器消费侧 | `ctx+0x358` 的 `vector<pair<string,string>>` | 名单里的头名注册后，value 可能在 send 前被 provider 填充 | E8：hook `0x12E5EA98` 与 `0x12E566A8`，dump 容器全部 pair 的 name/value；看 value 何时/由谁填 |
| TTNet 循环写头函数 | `0x12FED8E8`、`0x12E3B3E8`、`0x13A7CF70`、`0x14E20C70`、`0x157AC6D0` | 这些是"表驱动写头"的其它实例（Q1 的泛化） | E3：hook 它们的 `0x12E566A8` 调用点，记录运行时 name（若出现目标头→回溯表来源） |
| x-ss-dp 状态对象 | `0x12B09E34` → `+0x180`/`+0x130` | 证明 TTNet 有「运行时状态串」容器；gorgon 等可能同源 | E9：dump 该全局对象字段，看是否含 26B/36B 串 |

**A 级否定（已排除的路径）**
- ObjC `setValue:forHTTPHeaderField:` / `setAllHTTPHeaderFields:`（动态 0 命中）；
- 33 个 `0x12E566A8` helper 写头点（无目标头字面量）；
- TU `0x12E53500` 内（除 x-ss-stub 外无目标头）；
- `run --headermap`/`--strrefs` 全量：目标头名除 35 名单构造器外 0 代码引用；
- `add #0x358`（4222 处）+ slot0x68 虚调用交集 13 函数：均无 helper 引用 → 单靠偏移扫描不可定位（lesson）。

---

## 8. Frida hook 落点表（Q4，可直接抄）

> 模块名：`AwemeCore`；地址 = 文件偏移 = VA（image base 0）。所有 `name/value` 为 libc++ `std::string*`，按 §3.2 解码。

### 8.1 主通道（抓全部写头 + 生成回溯）

| # | 落点 | 时机 | 入口语义 | 取 name/value | 期望观测 |
|---|---|---|---|---|---|
| F1 | `0x12E53500` | 入口 | `x0=holder`；`flag=*(x0+0x30)`；`weak=*(x0+0x10)`；**`req=*(x0+0x38)`** | — | 每请求 1 次；`flag==0` 为正常分支；保存 `req` |
| F2 | **`setter = *(*(req)+0x68)`** | F1 内延迟 attach（`setImmediate`） | `x0=req`，`x1=&std::string name`，`x2=&std::string value` | `readStdString(x1)` / `readStdString(x2)`；`Thread.backtrace(this.context)` | **所有签名头名+值+调用栈**；x-gorgon/x-helios/x-medusa 若经此写，直接得生成函数地址（回溯第一帧非 `0x12E53500` 即生产者） |
| F3 | `0x12E5410C`（x-ss-stub 写头） | 写入点 | `x0=req`、`x1=sp+0xA8`（"X-SS-STUB"）、`x2=sp+0x90`（32 hex） | 同 F2 | 值 == 抓包 `x-ss-stub`；body 与 tc 容器对拍 |
| F4 | `0x12E540B8`（`+[TTNetworkUtil md5Hex:]` 调用点） | 调用前 | `x0=TTNetworkUtil class`、`x1=sel 'md5Hex:'`、**`x2=NSData* body`** | `ObjC.Object(x2)` → `.bytes`/`.length`（或 `[x2 bytes]`/`[x2 length]` 经 objc_msgSend） | 捕获 MD5 输入；长度应 == tc 容器长度 |
| F5 | `0x12E53D88`（allHTTPHeaderFields 拷贝写） | 写入点 | `x0=req`、`x1=sp+0xC0 name`、`x2=sp+0xA8 value`；`x25=ObjC name`、`x20=ObjC value` | `readStdString(x1/x2)`；另读 `x25`/`x20` 的 ObjC 串 | 证明安全头是否来自 ObjC 层（预期：无目标头） |
| F6 | `0x12E00780` | 入口 | `x0=owner`、`x1=&std::string name`、`x2=&std::string value`、`w3=sel` | `readStdString(x1/x2)`；`w3` | Add/Set 两条路径的所有头；**x-ss-dp 应在此出现**（w3=0） |
| F7 | `0x12E566A8` | 入口 | `x0=HttpRequestHeaders*`、`x1=&string_view{ptr,len}`、`x2=&string_view{ptr,len}` | `{name.ptr=*(u64(x1)), name.len=*(u64(x1+8))}`；value 同 | 33 个调用点运行时名字集合（验证 §3.4 静态映射） |
| F8 | `0x12E5EA98` | 入口 | `x0=pair 容器`、`x1=&string_view name` | `*(u64(x1))`/`*(u64(x1+8))` | 注册的 35 个 name（与静态表比对，H9 实验） |
| F9 | `0x12E213CC` | 入口 | `x0=holder` | 读 `*(x0+0x38)` 得 req | 证明 holder vtable[0x68]=该方法（与 F2 对照） |
| F10 | `0x12EE5438` | 入口 | `x0=ctx`；`container=*(ctx+0x358)`（begin/end 在 +0/+8） | 遍历 `pair<std::string,std::string>`（stride 0x30）dump 全表 | 观察 35 名单注册时机与顺序；`smbyttnet` 写入 |
| F11 | `0x12E5DBD0` | 入口 | `x0=ctx`；`x24=ctx+0x1349`、`x20=另一对象` | — | bypass 配置应用（作背景证据） |

### 8.2 读取辅助（可直接粘贴）

```js
const M = Process.getModuleByName("AwemeCore");
const B = M.base;
function rss(p) {                    // libc++ std::string* → JS string（A 级布局）
  const s = p.add(0x17).readS8();
  const ptr = s < 0 ? p.readPointer() : p;
  const len = s < 0 ? p.add(8).readU64().toNumber() : (s & 0xff);
  return ptr.readUtf8String(len);
}
function sv(p) {                     // string_view* → JS string
  const ptr = p.readPointer(), len = p.add(8).readU64().toNumber();
  return ptr.readUtf8String(len);
}
function bt(ctx) {
  return Thread.backtrace(ctx, Backtracer.ACCURATE)
    .map(a => { const o = a.sub(B); return o.toString(16); })   // 文件偏移=VA
    .slice(0, 12);
}
```

### 8.3 推荐脚本骨架（防重入/死锁）

```js
let setterHooked = new Set();
Interceptor.attach(B.add(0x12E53500), {
  onEnter(args) {
    const holder = args[0];
    if (holder.add(0x30).readU8() !== 0) return;          // 早退分支
    const req = holder.add(0x38).readPointer();
    if (req.isNull()) return;
    const vt = req.readPointer();
    const setter = vt.add(0x68).readPointer();
    if (setter.isNull() || setterHooked.has(setter.toString())) return;
    setterHooked.add(setter.toString());
    const off = setter.sub(B);
    setImmediate(() => {                                   // 延迟 attach，避免当前栈帧
      Interceptor.attach(setter, {
        onEnter(args) {
          try {
            const n = rss(args[1]), v = rss(args[2]);
            if (/^x-(gorgon|helios|medusa|argus|ladon|khronos|ss-stub|ss-dp)$/i.test(n)) {
              send({ h: n, v: v.length > 400 ? v.slice(0, 400) + "…" : v, off: off.toString(16), bt: bt(this.context) });
            }
          } catch (e) {}
        }
      });
    });
  }
});
```
> 若 `setter` 是 `blr` 目标（非函数起点）需 `Interceptor.attach` 失败时退化为 `Memory.patchCode` 或改用 `Stalker`；实验前先 `DebugSymbol.fromAddress(setter)`/读前 8 字节确认是合法 prologue。

---

## 9. 伪码（Q5）

### 9.1 x-ss-stub 生成（A 级）

```c
void CreateURLFetcherOnNetThread(Holder* h) {          // 0x12E53500
  if (h->byte30 != 0) { log("is_complete_ is true or the task is gone..."); return; }
  ObjC_Task* t = objc_loadWeakRetained(&h->weakSlot10);
  NSURLRequest* req = [t request];                      // 可能 nil
  NSData* body = [req HTTPBody];
  if (req != nil) {
    id<TTHttpMultipartFormDataChromium> form = [req form];
    if (form == nil) {
      body = [req HTTPBody];
    } else {
      body = [form finalFormDataWithHttpRequest:req];   // ← tc 容器 body
      /* contentType = [form getContentType]; */
    }
  }
  CppRequest* native = h->cppReq38;                     // *(h+0x38)
  /* ---- 拷贝 ObjC 头 ---- */
  NSDictionary* hdrs = [req allHTTPHeaderFields];
  for (NSString* k in hdrs) {
    if (flag && [k caseInsensitiveCompare:@"x-bd-content-encoding"] == NSOrderedSame) continue;
    id v = [hdrs valueForKey:k];
    if (![v isKindOfClass:[NSString class]]) v = [NSString stringWithFormat:@"%@", v];
    native->vtbl[0x68](std::string(k), std::string(v)); // 0x12E53D88
  }
  /* ---- X-SS-STUB ---- */
  NSString* hex = [TTNetworkUtil md5Hex:body];          // CC_MD5 + %02X 大写
  native->vtbl[0x68](std::string("X-SS-STUB"), std::string([hex UTF8String])); // 0x12E5410C
  ... /* 压缩/上传/配置/回调 */
}
```

### 9.2 原生写头 helper（A 级结构）

```c
void set_header_wrapper(Owner* o, std::string* name, std::string* value, int sel) { // 0x12E00780
  Headers* hdrs = (Headers*)((char*)o + 0x4D8);
  string_view n = to_sv(name), v = to_sv(value);   // 0x12E007B4（libc++ 布局）
  if (sel) set_header(hdrs, &n, &v);   // 0x12E566A8（覆盖/Set）
  else     add_header(hdrs, &n, &v);   // 0x12E007F8（Add）
}

void register_header(Vec* c, string_view* name) {    // 0x12E5EA98
  auto pos = lower_bound(c, name);                   // 0x12E2400C
  if (pos == c->end) return;                         // 已存在 → 不重复
  c->insert(pos, std::pair<std::string,std::string>{std::string(*name), ""}); // stride 0x30
}
```

### 9.3 注册链（A 级骨架）

```c
void StartTransactionInternal(Ctx* ctx) {            // 0x12EE5438
  auto* container = (Vec*)((char*)ctx + 0x358);
  for (auto& sv : kHeaderSvTable /*__const 0x3251AEC0*/) register_header(container, &sv); // 7 次
  register_header(container, &sv("x-metasec-"));  // 前缀注册 0x12F01FEC（2 次）
  register_header(container, &sv("x-ttnet-ctl-"));
  build_35_names(ctx);                                // 0x12ECFB34 → 插入 35 个名单
  if (*(uint8_t*)(*(Ctx**)((char*)ctx+8) + 0x12E8)) write_header(ctx+0x358, "smbyttnet", "1");
  ... /* cookie 分区、httpcache 开关、日志 */
}
```

---

## 10. 未解清单 + 区分实验

| # | 未解 | 证据状态 | 实验（判据） |
|---|---|---|---|
| U1 | x-gorgon 26B 生成函数（首 2B 恒 `84 04`） | 名字仅 35 名单；gen2 H1 | E1（F2 setter 抓名+值+回溯）→ 回溯第一帧；若为空则 E3/E4 |
| U2 | x-helios 36B 生成函数（长度口径 36B/30B/40 字符冲突） | 名字全镜像 0 命中 | E10 先复核真实字节长度（b64 解码后 26/27B？）；E2（F2 抓 name 后看值结构） |
| U3 | x-medusa 445–1037B 生成函数 | 同上 | E2；E4（ms 3 方法返回串逐字节比对） |
| U4 | x-argus / x-ladon / x-khronos 的**静态**生产者（动态算法已知） | 名字仅 35 名单 | E1：F2 抓到 name 后回溯，确认是否同函数内 base64/时间；若回溯落在某 provider，用 `--func/--strrefs/--bl-to` 静态反推 |
| U5 | 真正的 per-header setter 函数地址（`*(*(req)+0x68)`） | 静态不可唯一化（14,856 命中） | F2 运行时 `DebugSymbol.fromAddress` + 读 prologue；再 `--func-info` 反汇编 |
| U6 | `x-ss-dp` 值语义（全局对象 `+0x180`/`+0x130` 字段） | B 级 | E8：hook `0x1290B9F0` 返回对象，dump 字段名/内容；与动态 x-ss-dp 值对拍 |
| U7 | 35 名单容器 `ctx+0x358` 的消费侧（谁读 value） | B 级 | E9：watchpoint 该容器内存，或 hook `0x12E5EA98` 后对容器首地址下 `MemoryAccessMonitor` |
| U8 | `0x12EE52F4` 的表来源（`0xF9B5A68` 解析什么配置） | A 级结构、B 级语义 | E3：hook `0x12EE53D4`，打印运行时 name/value（可看到是否含目标头） |
| U9 | `0x12E5EA98` 元素布局两解（pair vs flat）已定为 pair（A） | 已闭合 | — |
| U10 | `0x2ADF28F0`（x-ss-stub 段里 cstr，std::string 构造入参）语义 | 未解 | 读该 cstr 内容 + hook 0x12E53FB4 看用途 |
| U11 | holder 对象 C++ 类名 | vtable `0x323A4B40`，无 RTTI | 从构造链/串定位（`TTHttpTaskChromium` 假设，B 级） |
| U12 | ms SDK 主体落点/VMP 范围 | gen2 H11 | E4/E5 + `0x78E2xxx` 熵/调度表扫描 |
| U13 | `0x12E5EB6C`（大元素深拷贝，`+0x548/0x5e8/0x600...`）指向的第二种容器 | 未解 | 该函数调用者回溯（`--callers 0x12e5eb6c`） |

---

## 11. 复现命令（全部只读）

```powershell
cd projects\douyin_41_0_0
$py = ..\..\.venv\Scripts\python.exe
# TU 总览（边界/写入点/回边）
& $py scripts/static_b_hdr3_tu.py --tu 0x12E53500:0x12E55104 --summary
# 全量清单（1793 行）
& $py scripts/static_b_hdr3_tu.py --tu 0x12E53500:0x12E55104 --list > $env:TEMP\tu_full.txt
# 写头 helper 的所有调用点 + 所在函数内 cstr
& $py scripts/static_b_hdr3_tu.py --headermap 0x12e566a8
& $py scripts/static_b_hdr3_tu.py --headermap 0x12e00780
# 单个函数反汇编 / 引用串 / 调用者
& $py scripts/static_b_hdr3_tu.py --disasm 0x12E53BF4:0x12E53E00
& $py scripts/static_b_hdr3_tu.py --func-info 0x12E213CC
& $py scripts/static_b_hdr3_tu.py --callers 0x1290B9F0
# 注册链
& $py scripts/static_b_hdr3_tu.py --tu 0x12EE5438:0x12EE59C0 --refs
# 结果 JSON 重建
& $py scripts/static_b_hdr3_tu.py --tu 0x12E53500:0x12E55104 --summary --json-out ..\binary_analysis\static_b_header_gen3.json
```

---

## 12. 边界声明

- 静态结论基于 41.0.0 `AwemeCore`（1,036,201,232 B）单版本；升级后地址会漂移（`x-ss-stub` 生成函数位置/头名 VA 均可能变，先跑 §11 的 `--tu/--headermap` 重校准）。
- 「算法」判定：x-ss-stub 为 **A 级纯算已闭合**；x-ss-dp 值来源为 **B 级运行时状态**；其余 5 头值生成**未定位**（C 级），本文件只给候选与区分实验，不宣称算法。
- 动态 hook 落点表基于静态 ABI 推导 + lead 已回填的动态观测（`[[holder]]+0x68=0x12E213CC`）；真实 setter 的 attach 需按 §8.3 延迟策略，未实测前标 UNVERIFIED。
- 未连接设备、未联网；未改动任务范围外文件（本轮仅 `docs/static_b_header_gen3.md`、`binary_analysis/static_b_header_gen3.json`、`scripts/static_b_hdr3_tu.py`，以及按 lead 要求在 `docs/static_b_header_gen2.md` 的 H3/H7 回填）。
