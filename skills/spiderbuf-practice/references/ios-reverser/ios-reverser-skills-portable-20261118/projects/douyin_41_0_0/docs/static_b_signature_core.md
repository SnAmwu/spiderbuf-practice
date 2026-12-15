# static_b_signature_core.md — 抖音 41.0.0 签名/加密核心链（静态推断，含 tc 容器全链）

- 目标: `com.ss.iphone.ugc.Aweme` 41.0.0（`projects/douyin_41_0_0/ipa/app_bundle/`）
- 本文回答：x-argus / x-ladon / x-gorgon / x-khronos / x-tt-dt / x-ss-stub 这些头的**生成入口在哪**、入参/输出容器形态、白盒/加密位置、与服务端字段的对应关系（静态可证到什么程度）
- 证据强度：**强** = 反汇编立即数/导出符号/常量表字节直接可见；**中** = 字符串 + 数据槽/选择器交叉引用；**弱/UNVERIFIED** = 语义推断，需动态验证
- 复跑脚本：`scripts/static_b_awemecore_scan.py`（needle）、`static_b_awemecore_xref.py`/`_xref2.py`（ADRP/数据槽 xref）、`static_b_signature_scan.py`（本文补充扫描）、`static_b_tc.py`（tc 全链断言）、`static_b_disasm.py`（注解反汇编）、`static_b_objc.py`（ObjC 元数据）
- 相关产物：`binary_analysis/static_b_awemecore_hits.json`、`static_b_awemecore_sign_needles.json`、`static_b_awemecore_header_needles.json`、`static_b_awemecore_xrefs2.json`、`static_b_objc_security.json`、`static_b_signature_scan.json`、`static_b_tc.json`、`static_b_tc_disasm_evidence.txt`

---

## 0. 结论先行

1. **签名头名（x-argus 等）只在 AwemeCore 里以「HTTP 头名字符串」形式存在**，没有以它们为名的函数/符号（已 strip）；`isecgm`/`nativeserver`/`boringssl`/`Aweme_stub` 里 **0 命中**（强证据：四模块全串扫描）。
2. **唯一已定位的签名头相关代码锚点** = 函数 **0x12ecfb34**：它把 **35 个安全/签名相关 HTTP 头名**（含 x-argus/x-gorgon/x-ladon/x-khronos/x-tython/x-ss-tc/x-ss-dp/x-ss-req-ticket/x-ss-stub/x-tt-trace-id/x-vc-bdturing-sdk-version 等）建成 `std::string[35]`，交给 0x12e5ea98；**唯一 caller = 0x12ee5480**（函数起点 0x12ee5438，属 TTNet/Chromium 网络栈 TU）。语义假设 = 头名注册/过滤表（**UNVERIFIED**），**不是头值生成器**。
3. **头值生成函数未定位**（强证据的「未找到」）：全文件 `gorgon` 字面量仅 1 处（就在头名串内）；无 `gorgon`/`argus`/`metasec` 相关本地符号；`metaTag` 类函数未出现；AwemeCore 无 OLLVM/VM 签名解释器证据（与 `awemels-tc-vm-anatomy.md` 的 JS 侧 tc VM 不同源）。
4. **动态观测的两条线索与静态不一致，需动态线确认**：`x-helios`、`x-medusa` 两个头名在 AwemeCore 里 **0 命中**（`static_b_signature_scan.json`：helios/medusa 大小写共 0 处），但动态抓包有这两个头 → 头名可能是运行时拼接/来自未纳入本 bundle 的组件，或由 C++ 侧以拼接方式构造（UNVERIFIED，可被动态 hook「HTTP 头字典插入点」验证）。
5. **tc 容器（device_register body 加密）静态已完整还原链路**（强证据）：`bd_dataByDecorated 0x12d21984` → thunk → `bd_dataByRandom 0x12d21994` → 编码核心 `0x12d21a4c`/`0x12d21b40` → 容器头写 `0x12d258c4`（6B magic + 32B nonce）→ 明文 `SHA-512(明文)64B ‖ 明文` 用 **AES-128-CBC**（key=KDF(nonce)[0:16], IV=KDF(nonce)[16:32]）加密，密文接在 38B 头后。tc 不用 SM4、不调用 isecgm（AwemeCore 自有 AES T-table/SHA-512 常量表）。
6. **MetaSec/TicketGuard 是静态链接进 AwemeCore 的**（无独立 dylib，强证据：165 个依赖库只有 Security/boringssl/isecgm/CryptoKit 四个与安全相关）；`metasecClass` 选择器 + `x-metasec-*` 头 + `BDMetaSecInterface`/`BDUGSecGuardInterface` 字符串 + `ms_config.h` 构成 MetaSec SDK 面；`x-tt-token-guard`/`bd_ticket_guard` 构成 TicketGuard 面。
7. **服务端字段对应**（静态只能给到「头名 ↔ 服务端字段名」级别，强；「值算法 ↔ 字段」为 UNVERIFIED）：见 §7 表。

---

## 1. 输入与版本锚点

| 文件 | 大小 | 说明 |
|---|---|---|
| `AwemeCore` | 1036201232B | 主二进制（arm64 DYLIB，cryptid=0，165 依赖库，12005 符号已 strip） |
| `boringssl` | 1272208B | TLS/密码学（本文只作为「tc 不用它」的对照） |
| `isecgm` | 445792B | IsecGM 密码学库（见 `static_b_isecgm.md`）；AwemeCore 以 ObjC 类动态链接 |
| `nativeserver` | 221184B | 本地 RTMP/FLV 服务（与签名无关） |
| `Aweme_stub` | 276192B | 主程序 Mach-O 头（只做 needle 对照） |

- 结论只对上述文件负责；未提供 Frameworks 目录/完整 IPA（`ipa/app_bundle` 只有 5 个文件，强证据）。
- AwemeCore 段布局（后续地址直接用）：`__TEXT 0..0x31DE8000`（fileoff==vmaddr），`__DATA 0x31DE8000..`，`__LINKEDIT 0x3BEC8000` 起；`__text 0x8000 size 0x283CAA14`；`__cstring 0x2ADDD380 size 0x1DAAA14`；`__objc_methname 0x2CB87DA0`；`__objc_classname 0x2F219B00`；`__objc_selrefs 0x38DCABE8`；`__objc_classlist 0x351BCB28`；`__DATA.__const 0x31E24700`；`__data 0x3A630000`。

## 2. 签名/安全头字符串清单（强）

均位于 `__TEXT,__cstring`（fileoff==VA）：

| 头名 | VA | 同簇邻域（决定归属） |
|---|---|---|
| x-ss-tc | 0x2B68A5C6 | 同 TU 头名聚簇 0x2B68A200..0x2B68A640，前后有 `x-tt-store-idc/region`、`x-tt-bp-v4`、`bypass-boe`、`Net.Certificate.TrustAnchor.Request`、`../../net/url_request/url_request_job.cc` → **TTNet/Chromium 网络栈** |
| x-ss-dp | 0x2B68A5CE | 同上 |
| x-ss-req-ticket | 0x2B68A5D6 | 同上 |
| x-vc-bdturing-sdk-version | 0x2B68A5E6 | 同上（另有 0x2C069650 `x-vc-bdturing-parameters`） |
| x-khronos | 0x2B68A600 | 同上 |
| x-gorgon | 0x2B68A60A | 同上（`gorgon` 全文件唯一字面量） |
| x-ladon | 0x2B68A613 | 同上 |
| x-tython | 0x2B68A61B | 同上（可能为「tython」拼写，非 python） |
| x-argus | 0x2B68A624 | 同上 |
| X-SS-STUB | 0x2B379B2F | 邻 `TTHttpRequestChromium is nil! `、`!!! Threading issue: url is invalid !!!`、`OPTIONS`、`x-tt-encrypt-info` 0x2B379B39、`x-metasec-bp-body-compress` 0x2B379B4B → TTHttpRequest 请求构造点 |
| x-ss-stub | 0x2B6742A4 | 邻 `Store Region disable!`、`TTDnsResolve`、`Asked to erase non-existent PublicIPsListener`、`TTUrlD` |
| x-tt-dt | 0x2B374418 | 邻 `authorizationStatus: %@`、`idfa_auth`、`TTInstallKeyChainService`、`_ttinstall_document`、`APP_LAUNCHED%@` |
| x-security-argus | 0x2B196A9F（另有 0x2B3345B8 `x-security-argus: `） | 与 `x-argus` **不同物**：Argus 前端验证/风控引擎相关 |
| x-tt-token 9 处 / x-tt-token-guard | 0x2A5ABB78 等 / 0x2B363AA8 | TicketGuard 链（见 §6） |
| x-metasec-* 22 处 | 0x2A5AB926 起 | MetaSec SDK 面（见 §6） |

补充扫描（`static_b_signature_scan.json`）：
- `x-helios`/`X-Helios`/`helios`/`Helios` = **0 处**；`x-medusa`/`X-Medusa`/`medusa`/`Medusa` = **0 处** → 动态看到的这两个头名**不在 AwemeCore 字符串里**（见 §8 假设 H2）。
- `BaL6ag`（x-argus 动态值 `BaL6ag==` 的前 6 字符）= 0 处 → 该值不是静态常量（动态生成/服务端下发，UNVERIFIED）。
- `sign_block` 3 处（0x2BBF880F/0x2BBF8DC7/0x2CB7DA59，均在 Argus 前端验证引擎串簇内）、`signFunc` 1 处（0x2A5E2680）。
- `magic_tag` 1 处（0x2B21E9B0）、`ss_app_log` 1 处（0x2B21E9BA）——属 **app_log 上传器**（同簇 `/service/2/app_log_monitor/`、`cold_start_id`、`interval_scope`、`backoff_radio`、`max_request_frequency`），**不直接证明是 device_register body 的 magic_tag**（见 §8 H3）。

## 3. 唯一代码锚点：35 项签名头名集合构造器 0x12ECFB34（强）

地址：**0x12ECFB34**（`__text`），同 TU 相邻小函数 0x12ECFAEC / 0x12ECFAD8。调用点：`bl 0x12ecfb34` from **0x12EE5480**（所在函数起点 0x12EE5438；该函数还调 0x12EE59E4、0x12F01FEC）。

反汇编结构（`static_b_tc_disasm*.txt` 同类工具可复跑）：

```
0x12ecfb34  stp x22,x21,[sp,#-0x30]! ; ... ; sub sp,sp,#0x380
0x12ecfb..  adrp x8,#0x31e05000 ; ldr x8,[x8,#0x3c8]      ; stack guard
0x12ecfb..  add x19,x0,#0x358
0x12ecfb..  adrp x1,#0x3251a000 ; add x1,#0xfe0 ; bl 0x12bfa0f0
0x12ecfb..  bl 0x12ecfe7c
0x12ecfb..  adrp x1,#0x3251a000 ; add x1,#0xff0 ; add x2,sp,#0x18 ; mov x0,x19 ; bl 0x12dfd6d8
0x12ecfb..  adrp x1,#0x2ae39000 ; add x1,#0x90 ; add x0,sp,#0x18 ; bl 0xf9b583c
0x12ecfb..  mov x8,#0xAAAAAAAAAAAAAAAA ; str x8,[sp] ... (未初始化栈标记)
0x12ecfb..  add x20,sp,#0x30
            ; 35 次循环：add x0,x20,#k*0x18 ; adrp/add 串 ; bl 0xf9b4e44 (std::string ctor)
            ; 条目顺序（k=0..34）：
            ; 0x2b68a283, 0x2b68a4ed, 0x2b68a4f9, 0x2b68a503, 0x2b68a4da,
            ; 0x2b68a50f, 0x2b68a51d, 0x2b68a52f, 0x2b68a541, 0x2b68a54d,
            ; 0x2b6742a4 (x-ss-stub), 0x2b68a55b, 0x2b68a563,
            ; 0x2b674a37, 0x2b674a49, 0x2b68a572, 0x2b68a588, 0x2b68a59e,
            ; 0x2b21c708 (x-tt-trace-id), 0x2b24b9e5, 0x2b67eea7, 0x2b68a5b0,
            ; 0x2b378888, 0x2b68a5bb, 0x2b106580,
            ; 0x2b68a5c6 (x-ss-tc), 0x2b68a5ce (x-ss-dp), 0x2b370515,
            ; 0x2b68a5d6 (x-ss-req-ticket), 0x2b68a5e6 (x-vc-bdturing-sdk-version),
            ; 0x2b68a600 (x-khronos), 0x2b68a60a (x-gorgon), 0x2b68a613 (x-ladon),
            ; 0x2b68a61b (x-tython), 0x2b68a624 (x-argus)
0x12ecfe..  bl 0xf9b5838   ; (sp, sp+0x30, 0x23) → 容器收尾（std::vector/initializer_list）
0x12ecfe..  循环 bl 0x175e4010  ; std::string dtor
0x12ecfe..  bl 0x12e5ea98
```

- 0x12E5EA98 的 caller 很多（0xF926AF4、0x12E015B0、0x12E5EA88、0x12ECFE3C、0x12EE59E8、0x12F01CF0、0x12F01D00、0x12F01DEC、0x12F031FC、0x12F3B0B4、0x12F3B0F4、0x12FE8BE8、0x12FE8C10、0x12FE8C2C、0x12FEE0A8、0x1397FAF0、0x14E20D7C、0x14E20DC0）→ 是被多处复用的「头名集合消费函数」。
- **语义判读（UNVERIFIED，证据=字符串全为 HTTP 头名 + 35 项容器构造形态）**：该函数构造「需要特殊处理的请求头名白/黑名单」（签名头集合），供网络栈在压缩/加密/日志时识别与透传。**它不计算任何头值**。
- 结合动态观测：x-argus 4B、x-ladon 4B(全 0)、x-gorgon 40B、x-helios 40B、x-medusa ~660B —— 若这些头由该集合下游处理，则值在其它 TU 生成（见 §8 H1）。

## 4. 头值生成：未定位部分与可证伪的负面结论

| 检验 | 结果 | 证据 |
|---|---|---|
| 符号表存在 gorgon/argus 相关函数 | 否（12005 syms，已 strip；`_OBJC_CLASS_$_IsecGM` 等只剩类引用） | 强 |
| 存在名为 x-argus 的头值生成字符串（如 "argus_sign"） | 否；`gorgon` 字面量只有头名 1 处 | 强 |
| 存在 OLLVM/VM 字节码签名解释器 | 未发现（AwemeCore `__text` 无大规模 64/256 表 + `br` 解释器迹象；isecgm 也无） | 中—强（反向）+ 仍可能藏在 C++ 大 TU |
| 存在独立 secsdk/metasec dylib | 否；`AwemeCore` 165 库中只有 Security/boringssl/isecgm/CryptoKit | 强 |
| 头值来自服务器下发 | 无法静态判定；x-ladon 值为 4 个 0 字节（"AAAAAA=="）提示可能为「未启用/占位」 | 弱/UNVERIFIED |
| x-helios / x-medusa 头名在二进制里 | **0 命中** → 运行时构造/其它组件/拼写变体 | 强（负） |

**方法学说明**：静态已用 numpy 全 `__text` ADRP 扫描（0x283CAA14 字节）+ 数据槽指针扫描 + `__objc_selrefs`/`__objc_const` 交叉引用（`static_b_awemecore_xref*.json`）。未命中说明「头名在编译期不以可引用常量形式出现于这些 section」，但 **C++ 侧运行时拼接（如 5 段 `"x-"+"arg"+"us"`）不会被 ADRP 扫描捕获** → 这是静态极限，不是「不存在」。

## 5. tc 容器（device_register body 加密）完整链（强）

> 关联：动态抓到首装注册 `h2 POST klink.amemv.com/service/2/device_register/`，body 1414B，头 6B `74 63 05 10 00 00`。**静态与该 6 字节完全吻合**。

### 5.1 选择器 → IMP（来源 `headers/objc_methods.txt`）

| 选择器 | IMP | 角色 |
|---|---|---|
| `-[NSData(DataDecorator) bd_dataByDecorated]` | **0x12D21984** | **tc 加密入口（动态 hook 首选）**；3 指令 thunk → `bd_dataByRandom` |
| `-[NSData(DataDecorator) bd_dataByRandom]` | **0x12D21994** | 真实实现（长度计算/malloc/调编码核心） |
| `-[NSData(Godzippa) dataByGZipCompressingWithError:]` | 0x12CE13E0 | gzip 压缩（明文来源） |
| `-[NSData(BDESword) bd_packedData]` | 0x13ACDFFC | 另一套种子打包（与 tc 不同链，未展开） |
| `-[NSString(BDESword) bd_packedData]` | 0x13AB44B0 | 同上 |

- `bd_dataByDecorated` 反汇编（**强**）：
  ```
  0x12d21984  adrp x8,#0x38e49000
  0x12d21988  ldr  x1,[x8,#0x5d0]     ; selref 0x38e495d0 = "bd_dataByRandom"
  0x12d2198c  b    0x175def8c         ; objc_msgSend
  ```
  → **hook `bd_dataByDecorated` 与 hook `bd_dataByRandom` 等价**；建议 hook 后者（拿到 self=NSData 明文，返回 tc 密文）。

### 5.2 容器布局（强）

```
offset 0    : 6B  "tc" 0x05 0x10 0x00 0x00   ; 写点 0x12D258C4
offset 6    : 32B nonce（KDF 输入；由 0x12D221A4 填充）
offset 0x26 : AES-128-CBC 密文（= SHA-512(明文)64B ‖ 明文，16B 对齐填充）
总长 = 0x26 + ceil16(0x40 + len)   ; malloc 公式 len+0x76-(len&0xf)
```
- 头写入指令（**强**，文件字节 `88 6e 8c 52 a8 00 a2 72 08 00 00 b9 1f 08 00 79`）：
  ```
  0x12d258c4  mov  w8,#0x6374
  0x12d258c8  movk w8,#0x1005,lsl #16   ; 0x10056374 → LE 74 63 05 10
  0x12d258cc  str  w8,[x0]
  0x12d258d0  strh wzr,[x0,#4]          ; 00 00
  0x12d258d4  add  x0,x0,#6
  0x12d258dc  bl   0x175df258           ; memcpy(out+6, nonce, 0x20)
  ```

### 5.3 调用链与关键地址（强）

```
bd_dataByRandom 0x12D21994
  ├─ bufLen = len + 0x76 - (len & 0xf);  malloc(0x175e1fe4)
  └─ 0x12D21A4C  混淆包装（不透明谓词 + __data 槽计算间接跳转）
       └─ 0x12D21B40  编码主体（长度复核、容量检查）
            └─ 0x12D21C20  主流程：
                 ├─ 0x12D221A4  nonce 32B 填充（内部 stub 0x1F26379C / 0x1F2642C8）
                 ├─ 0x12D22804  KDF(nonce32) → key1(16B) + key2(16B)
                 │    └─ 0x12D22968  64 入口跳转表解释器（表 __const 0x2A0B8DF0，program 0x2A0B9370）
                 ├─ 0x12D2449C  SHA-512(plaintext) → 64B
                 ├─ 0x12D25830  写 38B 容器头（→ 0x12D258C4 magic 写点）
                 └─ 0x12D258EC  加密编排：0x12D25B60 AES key expansion
                      └─ 0x12D26468  AES-CBC 主体（0x12D26914 为单块加密）
```
- `0x12D258EC` 入参：`x0=key1(16B), w1=0x10(keybits), x2=key2(16B→IV), x3=buf(64B 摘要+明文), x4=len(buf), x5=out+0x26, x6=&outLen`。
- `0x12D25B60`（AES key expansion，**强**）：keybits ∈ {0x10,0x18,0x20}，rounds=(bits>>2 & 0x3ffffffe)+6（16B→10 轮），大端读 key → ctx；ctx 布局 `[0..0xf]=key, [0x10..0x1e3]=round keys, [0x1e0]=rounds`，schedule 0x1e4B。
- AES 常量（**强**）：S-box 4 份旋转副本 @`__const 0x2A0B4DC0/51C0/55C0/59C0`（首 word 0x63/0x7c/0x77/0x7b）；Rcon @0x2A0B5DC0；Te 表 @0x2A0B6DE8/71E8/75E8/79E8/7DE8。**tc 不使用 SM4**（SM4 S-box 的代码 xref 只在无关函数 0xCED0xx/0xD0E1xx）。
- SHA-512 常量（**强**）：IV 4×16B @`__const 0x2A0B97D0`（0x0, 0x6A09E667F3BCC908, 0xBB67AE8584CAA73B, 0x3C6EF372FE94F82B, 0xA54FF53A5F1D36F1, 0x510E527FADE682D1, 0x9B05688C2B3E6C1F, 0x1F83D9ABFB41BD6B，ctx[0x40]=0x5BE0CD19137E2179）；K 表 @`0x2A0B9550`；实现 0x12D2463C(init)/0x12D246F8(update)/0x12D24A44(final)。
- **KDF 语义 UNVERIFIED**：0x12D22804 最终进 0x12D22968 的 64 项跳转表解释器（`ldr w11,[x0]; and w8,w11,#0x3f; ldrh w5,[0x2a0b8df0 + (w11&0x3f)*2]; add x4,adr(0x12d22a8c),w5<<2; br x4`；首 word 0xE7BDF015 → op=0x15 → handler 0x12D22CC0）。是「按字节码解释的 KDF/白盒壳」，具体变换未逆；hook 0x12D22804 可直接拿到 2×16B 输出。
- `__data` 混淆派发表（0x3AA0FCF0 等）与 delta 常数 `0xFFFFFFFFFED3E060` 的解析见 `static_b_tc.py`（断言全部成立；0x12D21A4C 槽→0x12D21B40 与独立反汇编一致）。

### 5.4 动态验证建议（tc）

| hook 地址 | 时机 | 预期可见 |
|---|---|---|
| `0x12D21984` -[NSData bd_dataByDecorated] | 入口/返回 | 入：gzip 后明文 NSData；出：tc 密文 NSData（首 6B 74 63 05 10 00 00） |
| `0x12D21994` -[NSData bd_dataByRandom] | 入口/返回 | 同上（更底层） |
| `0x12D21A4C` | 进入时 | x0=明文 buf, x1=len, x2=输出 buf, x3=&cap → 可 dump 明文与最终容器 |
| `0x12D258C4` | 命中 | out 指针 + nonce 32B（能确认 nonce 是否随机） |
| `0x12D22804` | 返回 | key1/key2 各 16B |
| `0x12D26468` | 进入 | AES-CBC：in(64B 摘要+明文), len, key1/key2 |
| `0x12CE13E0` -dataByGZipCompressingWithError: | 入口 | gzip 前明文 = 注册 body 明文（**C 项最佳入口**） |

## 6. MetaSec / TicketGuard / IsecGM 三条安全副链（静态面）

### 6.1 MetaSec（静态链接进 AwemeCore，无 dylib）

- 字符串：`metasec_sdk_config` 0x2B0A9580、`metasecsdk_use_thread_pool` 0x2B0A95C4、`metasec_sdk_config_center` 0x2C18A464、`x-metasec-*` 22 处（大簇 0x2B68A15F..0x2B68A2AC）、`x-metasec-mode`/`x-metasec-bypass-common-params`（`__DATA,__const` 0x3383B1E2/0x3383B222 静态头表）、`x-metasec-bypass-api-log`（`__TEXT,__const 0x2A5ABB10` + `__DATA,__const 0x3251A9C8`）；`BDMetaSecInterface` 0x2B362F97、`BDUGSecGuardInterface` 0x2B362F81、`MetaSec` 0x2C18A3EB；`ms_config.h` + `METASEC` 邻簇 0x2B34240E（含 `%s:%d`、`HTTP_CALLBACK`/`WS_CALLBACK`）。
- 反射入口：selector `metasecClass`（`__objc_methname 0x2E4AFFE5`；selref 0x390B1808，装载点 0x12AC8FEC / 0x1DE53B90）→ 代码通过 selector 动态取 MetaSec 类。
- 相关类（`static_b_objc_security.json`）：`CJPayMetaSecManager`、`CJPayMetaSecPageCallback`（收银台），以及 MetaSec 初始化任务 `AWESecurityMSSDKInitTask`（唯一方法 `+execute 0x13013618`）与 `AWECnryphoctMSSDKCollectModeManager`（`+sharedInstance 0x13013684`、`-teenModeDidChange:isLogout: 0x18B86FA0`、`-basicModeDidChange: 0x18B87014`、`-accountPrivacyPolicyAgreeNoti: 0x1488473C`）——注意类名 `Cnryphoct` 为原样拼写（疑混淆）。
- 结论：MetaSec 是「设备风控/采集 SDK」，与 x-argus 头是否同一物 **未证明**（MetaSec 通常产 x-metasec-* 且参与风控评分；x-argus 系另一套）。**UNVERIFIED**。

### 6.2 TicketGuard（账号令牌链）

- 选择器/字符串：`x-tt-token-guard` 0x2B363AA8、`x-tt-token-supplement` 0x2B363B10、`sec-user-id-guard`、`x-uc-bypass-token`、`bd_ticket_guard_create_signature` 0x2B174C40 邻域、`bd-ticket-guard-key-sign`；`x-tt-token` 9 处。
- ObjC 类（方法/类方法/属性计数，`static_b_objc_security.json`）：`BDTicketGuard`(6/109/2)、`TTAccountTicketGuard`(50/8/5)、`TTAccountTicketGuardAttestConfig`(55/0/48)、`TTAccountTicketGuardSecUidConfig`(9/0/5)、`TTAccountTicketGuardSettings`(73/8/9)、`TTAccountTicketGuardTokenConfig`(93/0/79)。
- 结论：这是登录态令牌签名/证明链（服务端下发 token + 本地签名），与 argus 头**可能**汇合在 HTTP 层，静态未证（UNVERIFIED）。

### 6.3 IsecGM（国密/SM4 原语层）

- AwemeCore 以 ObjC 类 `IsecGM` 动态链接 isecgm.framework（import，t=1）；选择器（`__objc_methname 0x2EEFD3xx`）：`sm2EncryptMessage:withPublicKey:withDerEncode:withError:`、`sm2SignMessage:…`、`sm2VerifyMessage:…`、`sm3DigestMessage:withError:`、`sm3HMACMessage:withKey:withError:`、`sm4EncryptMessage:withKey:withIV:withMode:withPadding:withError:`、`sm4DecryptMessage:…`、`encryptMessage:withPublicKey:withError:`、`decryptMessage:withError:`、`getVersion`。
- 主要调用方：`CJPayISecEngimaImpl`（property `engimaEngine T@"IsecGM"`；IMP 见表 `static_b_isecgm.md` §6）与 `encryptPWD:`/`encryptMoodSwing:`/`encryptMediaDataToBinary:iSecCert:enigmaVersion:`/`decryptLivePhotoVideo:` 等封装（`static_b_awemecore_xrefs2.json` 59 条 selref 站点）。
- **与签名头的关系 UNVERIFIED**：tc 容器不用 isecgm；argus 头若需 SM2/SM3/SM4 才会落到 IsecGM。动态可 hook IsecGM 方法确认调用参数。

## 7. 与服务端字段的对应关系（静态推断，证据强度标注）

| 客户端侧（静态证据） | 服务端/协议字段 | 对应语义（推断） | 强度 |
|---|---|---|---|
| 头名集合 0x12ECFB34 中 35 项 | 请求头 x-argus/x-gorgon/x-ladon/x-khronos/x-tython/x-ss-*/x-tt-trace-id 等 | 请求签名/风控/追踪头 | **强**（头名字符串本身） |
| tc 容器 6B `74 63 05 10 00 00` + 38B 头 + AES-CBC 密文 | `POST /service/2/device_register/` body（1414B，动态实测） | 设备注册体加密（版本字节 0x05、flags 0x10） | **强**（静态头字节与动态头字节一致） |
| `dataByGZipCompressingWithError:` 0x12CE13E0 | 注册 body 明文（gzip 前） | 注册字段序列化 | 强（选择器明确） |
| `metasec_sdk_config*`/`x-metasec-*`/`AWESecurityMSSDKInitTask` | x-metasec-* 头 + 风控上报 | MetaSec 设备采集/配置 | 中 |
| `x-tt-token-guard`/TTAccountTicketGuard* | x-tt-token-guard / x-tt-token-supplement | 登录令牌签名/补充 | 中 |
| IsecGM SM2/SM3/SM4 | 收银/媒体/口令加密（非请求头） | 本地数据加密 | 中（调用方 IMP 强，字段未证） |
| x-helios / x-medusa 动态头 | 未知 | **二进制中头名 0 命中**，来源未知 | UNVERIFIED（重要缺口） |

## 8. 假设清单（每条标验证方式）

- **H1（头值生成器位置）**：x-argus 等值由 TTNet/Chromium 网络栈 C++ 层在「35 项头名集合」下游生成（0x12EE5438 附近），或由另一下载/未纳入 bundle 的 framework 生成。验证：hook 0x12EE5438/0x12EF 区间与 NSMutableURLRequest 的 setValue:forHTTPHeaderField:，看 x-argus 写入的调用栈。
- **H2（x-helios/x-medusa 来源）**：头名为运行时拼接或来自未包含的组件。验证：动态在 setValue:forHTTPHeaderField: 上打断点，dump 值 + backtrace 即可定位（同 H1）。
- **H3（magic_tag=ss_app_log 归属）**：`magic_tag`/`ss_app_log` 属 app_log 上传器而非 device_register body；static-net 报的 0x12CFE25C body 组装点可能拼装的是 app_log 批次。验证：hook 0x12CFE25C 区域入参/出参看是否含 device_register 字段；或 hook `-[NSData bd_dataByDecorated]` 直接 dump 明文（**最短路**）。
- **H4（KDF/白盒解释器）**：0x12D22968 是白盒/字节码化 KDF（64 项跳转表）。验证：hook 0x12D22804 出入参，喂固定 nonce 看输出是否确定；再离线用 0x2A0B9370 程序数据在 unicorn 上跑解释器复现（同 ISEC 白盒思路）。
- **H5（x-argus 4B 值的含义）**：x-argus 观测值 `BaL6ag==`（4B）与 x-ladon `AAAAAA==`（4B 全 0）疑似「小字段/占位/版本」，不是完整签名；可能是已启用与否标志。验证：动态比对多个请求/账号看是否恒值；hook 头写入点看生成源。
- **H6（isecgm 与 argus）**：argus 头若需国密原语会调用 IsecGM；验证：hook IsecGM 各 IMP 计数，看签头发请求期间是否被调用。

## 9. 未解缺口（字段级，交付时保留）

1. x-argus / x-gorgon / x-ladon / x-khronos / x-tython / x-tt-dt / x-ss-stub **头值生成函数**：未定位（静态已穷尽 ADRP/数据槽/符号扫描；C++ 运行时拼接不可静态枚举）。
2. x-helios / x-medusa：二进制 0 命中（可能来自其它组件；动态 hook 头写入即可定位）。
3. KDF 0x12D22804 → 0x12D22968 解释器的**具体变换**：未逆（UNVERIFIED；输出 2×16B 确定可测）。
4. `bd_dataByDecorated` 的**明文来源链路**（哪个类在调 gzip→decorate、字段 JSON/protobuf 结构）：未定位到具体组装函数（static-net 的 0x12CFE25C 待核）。
5. MetaSec `metasecClass` 反射取到的具体类与方法：未 dump（需动态 objc_getClass + class_copyMethodList 或静态全属性扫描）。
6. 属性 `T@"IsecGM",&,N,V_sec` 的宿主类：未定位。
7. `x-ss-stub`/`x-ss-tc`/`x-ss-dp` 等头在 35 项集合中的**消费语义**（哪一步设置/校验）：UNVERIFIED。

## 10. 复跑

```powershell
# 头名/常量补充扫描（本文 §2 数据）
.venv\Scripts\python.exe projects/douyin_41_0_0/scripts/static_b_signature_scan.py
# 35 项头名集合 / 网络栈 TU 反汇编
.venv\Scripts\python.exe projects/douyin_41_0_0/scripts/static_b_disasm.py --binary projects/douyin_41_0_0/ipa/app_bundle/AwemeCore --start 0x12ECFB34 --len 0x400
# tc 全链断言（容器/magic/表/派发表）
.venv\Scripts\python.exe projects/douyin_41_0_0/scripts/static_b_tc.py
# ObjC 安全类表
.venv\Scripts\python.exe projects/douyin_41_0_0/scripts/static_b_objc.py projects/douyin_41_0_0/ipa/app_bundle/AwemeCore --filter "Sec|Argus|Meta|Sign|Isec|Crypt|Enigma|Ticket|Cert|Token|Risk|Guard|Turing|MS|Network|Http|TTNet|Device" --out projects/douyin_41_0_0/binary_analysis/static_b_awemecore_objc_security.json
```

---

## 11. task-4 更新（2026-11-16）：tc 容器 / KDF 已离线复现（超越本文 §3 的 UNVERIFIED）

本节为 task-4 的增量结论，正式证据见 `docs/static_b_header_gen.md` 与
`binary_analysis/static_b_tc_offline.json`；实现见 `scripts/static_b_tc_offline.py`（纯 python，可复跑）。

- **容器结构（已动态+静态双证）**：
  `container = b"tc\x05\x10\x00\x00" + nonce32 + AES-128-CBC(key=KDF[0:16], iv=KDF[16:32],
   PKCS7( SHA-512(plain)64B || plain ))`，总长 `38 + 16*ceil((64+len(plain))/16)`。
- **KDF 语义已逆完（不再 UNVERIFIED）**：
  `KDF(nonce32) = SHA-512( SHA-512(nonce32) || X )[0:32]`，`key1=KDF[0:16]`、`key2=KDF[16:32]`；
  `X` = 64 字节静态常量，位于 AwemeCore `__TEXT,__const` 偏移 **0x2A61D9F0**
  （值 `4dd4c2e6b83162090e52b3c7a6733ba4…9732b62a38aadd58`），由 VM 程序 0x2A0B9370 →
  解释器 0x12D22968 产生且**与 nonce 无关**（2 个 nonce 交叉验证）。
  链路：`0x12D22804`(entry stub) → `0x12D22868`(真身) → `0x12D22968`(64 项跳转表解释器，
  表 `__const 0x2A0B8DF0`) → `0x12D24358`(续点) → SHA-512 init/update/final
  `0x12D2463C/0x12D246F8/0x12D24A44` → key1/key2。
- **逐字节对拍**：`artifacts/tc_fresh3`(1414B) 与 `artifacts/tc_postreg2`(1462B) 两个真实 hook 样本
  `byte_exact=True`（sha256 完全相同），解容器回落明文一致。
- **nonce 来源**：`0x12D221A4`：`srand(time(NULL))`（0x12D2225C/0x12D22260）后逐字节
  `bl _rand`（0x12D222E4）→ nonce=32 字节 libc `rand()`；同批 4 容器共享 8B 前缀
  （792b26abd20dec68）与该实现一致（同秒重播种 + 进程全局 rand 流），尾部差异机制 UNVERIFIED。
- **注意**：本文 §3 中「KDF 具体变换未逆」条已作废，被上面的公式取代；其余 UNVERIFIED 项保留。
