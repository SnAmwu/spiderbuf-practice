# Douyin 41.0.0 — 签名/安全头值生成点静态取证（B 线 / task-4 验收②）

> 目标：`com.ss.iphone.ugc.Aweme` 41.0.0，输入仅 `projects/douyin_41_0_0/ipa/app_bundle/` 下 5 个 Mach-O：
> `AwemeCore`(1036201232B, 主二进制) / `Aweme_stub`(276192B) / `boringssl`(1272208B) / `isecgm`(445792B) / `nativeserver`(221184B)。
> 纯本地静态分析（未碰设备），VA = 文件偏移（`__TEXT` 段 fileoff==vmaddr==0）。
> 证据强度：**A** = 代码引用/调用链/反汇编实证；**B** = 仅字符串或仅数据槽命中；**C** = 目标二进制内无任何命中（缺失）。
> 动态侧观测值来自 lead（`m00738`），本文只把它当**外部观测**引用，不作为我的静态证据。

---

## 0. 结论先行

1. **x-argus / x-gorgon / x-ladon / x-khronos / x-tython / x-ss-tc / x-ss-dp / x-ss-req-ticket / x-vc-bdturing-sdk-version** 的头名集中存放在 AwemeCore `__TEXT,__cstring` **0x2B68A5C6..0x2B68A624**（TTNet/Chromium net 栈同一编译单元，邻串 `x-tt-store-idc`、`x-tt-bp-v4`、`bypass-boe`、`../../net/url_request/url_request_job.cc`）。**唯一静态代码消费方**是一个 35 项头名集合构造器 **0x12ECFB34**（唯一 BL caller **0x12EE5480**）。→ 这些头名在本 bundle 里**只出现在「网络层头策略/白/黑名单」注册路径**，**未发现任何值生成/编码函数**（A 级：可证明消费方只有这一处）。
2. **x-tt-dt**：`__cstring 0x2B374418`（邻 `idfa_auth`/`TTInstallKeyChainService`）+ `__cfstring 0x3444A8F8`；无 ADRP 直接代码引用（走 CFString 对象间接引用），**值生成点未定位**（B 级）。
3. **X-SS-STUB**：`__cstring 0x2B379B2F`，代码引用 **0x12E54088**（函数 0x12E53FC8 内）与 **0x14C882B0**（函数 0x14C88154 内）；邻串 `x-tt-encrypt-info 0x2B379B39`、`x-metasec-bp-body-compress 0x2B379B4B`（A 级：有代码引用，值生成未定位）。
4. **x-ss-stub**：`__cstring 0x2B6742A4`，代码引用 0x12ECFC50（35 项集合构造器内）+ 0x14C882B0（同上），并在 35 项集合里（A 级：消费方已知，生成器未定位）。
5. **x-helios / x-medusa**：5 个二进制**全文件字节扫描 0 命中**（`helios/Helios/HELIOS/medusa/Medusa/MEDUSA` 全部 0；`x-helios`/`x-medusa` 亦 0）→ **不在本 bundle 内**（C 级）。生产方大概率位于未随包提供的 framework/dylib（如网络/安全 SDK 其它 Mach-O），静态无法继续，只能动态回溯（见 §5）。
6. TicketGuard 链（`bd-ticket-guard-*` / `x-tt-token-*`）：`bd-ticket-guard` 49 处字符串、`__objc_classname`/类结构有 **BDTicketGuard**（6 实例方法/109 类方法/2 属性）、**TTAccountTicketGuard**（50/8/5）、TTAccountTicketGuardAttestConfig（55 方法/48 属性）、TTAccountTicketGuardTokenConfig（93/79 属性）、TTAccountTicketGuardSettings（73/9）→ 注册请求头里的 ticket-guard 族（A 级：类与方法清单实证；具体签名字节生成函数未定位）。
7. **注册 body 明文侧**：`magic_tag=ss_app_log`（`__cstring 0x2B21E9B0/0x2B21E9BA`）属 **DFE app-log 上传器**（同簇 `/service/2/app_log_monitor/`、`interval_scope`、`backoff_radio`、`PRAGMA incremental_vacuum(2000)`），**不能当作 device_register body 的字段**（B 级，提示 static-net 线核对）；`device_register` 串 6 处（0x2B0A90A0 / 0x2B18B38C / 0x2B37436A / 0x2BF91047 / 0x2C0906B4 / 0x2C0906D3），body 组装点未展开。

---

## 1. 头名静态清单（AwemeCore `__TEXT,__cstring`，VA=文件偏移）

| 头名 | VA | 静态命中等级 | 代码引用点（ADRP+ADD/LDR 实证） |
|---|---|---|---|
| x-argus | 0x2B68A624 | B+ | 0x12ECFDD0（35 项集合构造器） |
| x-gorgon | 0x2B68A60A | B+ | 0x12ECFDA0（同上） |
| x-ladon | 0x2B68A613 | B+ | 0x12ECFDB0（同上） |
| x-khronos | 0x2B68A600 | B+ | 0x12ECFD90（同上） |
| x-tython | 0x2B68A61B | B+ | 0x12ECFDC0（同上） |
| x-ss-tc | 0x2B68A5C6 | B+ | 0x12ECFD40（同上） |
| x-ss-dp | 0x2B68A5CE | B+ | 0x12ECFD50；另 0x12DFEE14（函数 0x12DFEDD4） |
| x-ss-req-ticket | 0x2B68A5D6 | B+ | 0x12ECFD70（同上） |
| x-vc-bdturing-sdk-version | 0x2B68A5E6 | B+ | 0x12ECFD80（同上） |
| x-vc-bdturing-parameters | 0x2C069650 | B | 无直接代码引用（`__cfstring 0x34931418`） |
| x-tt-dt | 0x2B374418 | B | 无直接代码引用（`__cfstring 0x3444A8F8`） |
| X-SS-STUB | 0x2B379B2F | A- | 0x12E54088（函数 0x12E53FC8）；0x14C882B0（函数 0x14C88154） |
| x-ss-stub | 0x2B6742A4 | A- | 0x12ECFC50（集合构造器）；0x14C882B0 |
| x-tt-encrypt-info | 0x2B379B39 | B | 仅 `__cfstring 0x34450018` |
| x-metasec-bp-body-compress | 0x2B379B4B | B | 仅 `__cfstring 0x34450038` |
| x-metasec-*（22 处） | 0x2A5AB926…0x2B37C86D | B | `x-metasec-bypass-api-log` → `__DATA,__const 0x3251A9C8`，代码 0x12E5E76C（函数 0x12E5E6A8 内） |
| x-tt-trace-id | 0x2B21C708 | B+ | 0x12ECFCD0（集合构造器）；另 0x0960DE58/0x12E5F2F0/0x12F0F2D8/0x12F0F318/0x12F513F8/0x12FF37E4；`__DATA,__const` 0x3251BBB0/0x32520CE8/0x32521468/0x32521478；`__cfstring` 0x343BBDD8 |
| x-tt-logid | 0x2B16DB5A | B+ | 0x0A43C940/0x12F19660/0x1311365C/0x1447E158/0x25DABD34/0x25DAC014；`__cfstring` 0x3438E2F8 |
| x-security-argus | 0x2B196A9F（另有 0x2B3345B8） | B | `__cfstring 0x343B0158` |
| **x-helios** | — | **C（0 命中）** | — |
| **x-medusa** | — | **C（0 命中）** | — |

扫描口径：`AwemeCore` 1GB 全文件 `bytes.count`；4 个小模块（Aweme_stub/boringssl/isecgm/nativeserver）同口径全部 0 命中。

### 1.1 同一 cstring 簇的证据意义
`0x2B68A5C6..0x2B68A624` 这一段 9 个头名在同一 `__cstring` 连续区，前后分别是 Chromium/TTNet 的 `net/url_request` 日志串与 `x-tt-store-idc`/`x-tt-bp-v4`/`bypass-boe`。**结论：这些头名登记在 TTNet 的网络层，不在这段代码里产生值**。它们被一个编译单元一次性批量构造为 `std::string` 数组（见 §2），说明 TTNet 只负责「知道这些头存在」（透传/透写/签名头白名单）。

---

## 2. 0x12ECFB34：35 项「签名/安全头名集合」构造器（A 级）

反汇编（capstone，`binary_analysis/static_b_tc_disasm_evidence.txt` 同源口径可复跑）：

```
0x12ECFB34  stp x22,x21,[sp,#-0x30]! ; sub sp,sp,#0x380
            adrp 0x31E05000; ldr [x8,#0x3C8]        ; stack guard (__got)
            adrp 0x3251A000; add x1,#0xFE0; bl 0x12BFA0F0
            bl 0x12ECFE7C
            adrp 0x3251A000; add x1,#0xFF0; add x2,sp,#0x18; mov x0,x19; bl 0x12DFD6D8
            adrp 0x2AE39000; add x1,#0x90; add x0,sp,#0x18; bl 0xF9B583C
            ; 0xAAAAAAAAAAAAAAAA 写入 sp/sp+8（未初始化栈标记）
  循环 0x23(35) 次:
            add x0, sp+0x30+k*0x18 ; adrp/add <头名字符串> ; bl 0xF9B4E44   ; std::string::string(char const*)
  0x12ECFE2C  bl 0xF9B5838(sp, sp+0x30, 0x23)    ; vector/initializer_list 收尾
            ... 循环 bl 0x175E4010               ; std::string 析构
  0x12ECFE3C  bl 0x12E5EA98                      ; 交给下游消费者
```

35 个条目顺序（地址即字符串 VA）：0x2B68A283、0x2B68A4ED、0x2B68A4F9、0x2B68A503、0x2B68A4DA、0x2B68A50F、0x2B68A51D、0x2B68A52F、0x2B68A541、0x2B68A54D、**0x2B6742A4(x-ss-stub)**、0x2B68A55B、0x2B68A563、0x2B674A37、0x2B674A49、0x2B68A572、0x2B68A588、0x2B68A59E、**0x2B21C708(x-tt-trace-id)**、0x2B24B9E5、0x2B67EEA7、0x2B68A5B0、0x2B378888、0x2B68A5BB、0x2B106580、**0x2B68A5C6(x-ss-tc)**、0x2B68A5CE(x-ss-dp)、0x2B370515、0x2B68A5D6(x-ss-req-ticket)、0x2B68A5E6、0x2B68A600(x-khronos)、0x2B68A60A(x-gorgon)、0x2B68A613(x-ladon)、0x2B68A61B(x-tython)、0x2B68A624(x-argus)。

调用链（修正 26-bit BL 解码后实测）：
```
0x12EE4FC0  bl 0x12EE5438        ; 头策略注册（0x12EE4FC0 所在函数无 BL caller → 经函数指针/vtable 调用）
0x12EE5480  bl 0x12ECFB34        ; 构造 35 项头名集合（唯一 BL caller）
0x12ECFE3C  bl 0x12E5EA98        ; 集合交给下游（0x12E5EA98 共 12 个 BL caller：0x12E015B0/0x12E5EA88/0x12ECFE3C/0x12F01DEC/0x12F031FC/0x12F3B0B4/0x12F3B0F4/0x12FE8BE8/0x12FE8C10/0x12FEE0A8/0x14E20D7C/0x14E20DC0）
```

### 2.1 宿主函数 0x12EE5438 语义（反汇编实证）
- `sub sp,#0x120`；stack guard `__got 0x31E053C8`；`bl 0x12BF9E68`；`x21 = x0 + 0x358`（请求上下文里的策略容器字段）。
- 连续 `bl 0x12EE59E4(x0=x21, x1=<__DATA.__const 0x3251AEF0/0x3251AF00/0x…F10/F40/F50/F60/F90>)` 8 次 → 向策略容器注册条目（常量键）。
- `bl 0x12ECFB34` 构造 35 项头名集合；两处 `bl 0x12F01FEC(x0=x21, x1=0x3251AF20 / 0x3251AF30)`。
- 条件读 `[x19+8][0x12E8]` 字节 → 走 `0x12E566A8(x0=x21, x1=0x3251AF70, x2=0x3251AF80)`。
- 末尾 `bl 0x129071C0` 后读 `[x0+0xB52]`；`0x2A5A8FF7` 传 `0x175E0EB8` 再 `0x12DFD6D8`。
- → **语义：TTNet 请求上下文初始化时注册「签名/安全头策略」**（哪些头存在、如何透传），属于网络层而非头值生成层。

---

## 3. 逐头分析（值结构 + 静态状态 + 证据强度）

> 「值特征」列仅记录 **lead 动态实测（m00738）** 或公开协议常识，不是本次静态结论。

| 头 | 值特征（外部观测） | 静态生产方定位 | 证据强度 | 判定 |
|---|---|---|---|---|
| x-argus | 4B base64 `BaL6ag==` | 仅头名（0x2B68A624）+ 35 项集合消费 | B+ | **值生成不在本 bundle**；长度 4B 与「服务端下发/低熵占位」一致（未证） |
| x-ladon | 4B base64 `AAAAAA==`(全 0) | 仅头名（0x2B68A613） | B+ | 全 0 值说明该头可能由上层直接给常量/占位（UNVERIFIED） |
| x-gorgon | 20B hex(40 字符) | 仅头名（0x2B68A60A） | B+ | 生产方未定位 |
| x-khronos | unix 秒(十进制) | 仅头名（0x2B68A600） | B+ | 时间戳类，生成点应在网络层/上层（未定位） |
| x-tython | 未观测 | 仅头名（0x2B68A61B） | B+ | 未定位 |
| x-tt-dt | 未观测 | `__cstring 0x2B374418` + `__cfstring 0x3444A8F8`，无代码直接引用 | B | CFString 键，值生成未定位 |
| x-ss-stub | 32 hex（动态） | 0x2B6742A4；代码 0x12ECFC50 / 0x14C882B0 | A- | 消费点已知，生成点未定位 |
| X-SS-STUB | 未观测 | 0x2B379B2F；代码 0x12E54088 / 0x14C882B0 | A- | 同上 |
| **x-helios** | 40B base64（动态） | **0 命中（5 个二进制）** | **C** | 组件不在本 bundle → 静态不可达 |
| **x-medusa** | ~660–700B（动态） | **0 命中（5 个二进制）** | **C** | 组件不在本 bundle → 静态不可达 |
| x-tt-token / bd-ticket-guard-* | 49 处字符串 + TicketGuard 类族 | BDTicketGuard(6i/109c)、TTAccountTicketGuard(50i/8c)、…AttestConfig(55i/48p)、…TokenConfig(93i/79p)、…Settings(73i/9p)；串 0x2B174C40（`bd_ticket_guard_create_signature`、`bt_ticket_guard_private_key` 邻域）、0x2B363AA8（`x-tt-token-guard`/`sec-user-id-guard`/`x-uc-bypass-token`）、0x2B363B10（`x-tt-token-supplement`/`bd-ticket-guard-key-sign`） | A | 类/方法实证；具体签名字节函数未定位 |

### 3.1 关于 x-helios / x-medusa 的强证据
```
AwemeCore   : x-helios 0 / x-medusa 0（全文件字节扫描，大小写三变体）
Aweme_stub  : 0 / 0
boringssl   : 0 / 0
isecgm      : 0 / 0
nativeserver: 0 / 0
```
因为 iOS 不允许运行期加载新可执行代码，**这两个头名只能来自「App 内另一个 Mach-O 组件」或「值/名由服务端下发」**。本轮 `app_bundle` 只有 5 个文件（无 `Frameworks/` 目录，见 `binary_analysis/static_b_overview.json`），故静态到此为止。Lead 若要证据，动态侧最直接：hook `-[NSMutableURLRequest setValue:forHTTPHeaderField:]`（本机 Foundation IMP 见 capture：`0x180E9BAA0`）并在 `x-helios`/`x-medusa` 名出现时打 backtrace，即可确定宿主 dylib/符号。

---

## 4. 0x12EE5480 TU 与「写入路径」的边界结论

- 静态可确证的「写入路径」只有一条：**TTNet 请求上下文 → 0x12EE5438 注册头策略 → 0x12ECFB34 构造 35 项头名 → 0x12E5EA98 下游消费**（A 级，call graph 已闭合到 BL 级）。
- **头值本身（x-gorgon 20B / x-helios 40B / x-medusa 660B 等）不在该 TU 内生成**：该 TU 内没有任何哈希/加密/编码调用（`0x12EE5438` 的 BL 目标只有策略注册、字符串工具、配置读取类函数），也没有引用 isecgm 的 C 符号（AwemeCore 对 isecgm 只导入 `_OBJC_CLASS_$_IsecGM` 类引用与 Sm 族选择器）。
- 因此：**值生成点未定位 = UNVERIFIED**，不能宣称 0x12EE5480 TU 是签名头生成器；它只是「头名策略注册」。

---

## 5. 可交给动态线的 hook 清单（地址 + 寄存器约定）

> 目的：用最小 hook 把「哪个函数产生头值」钉死。全部为我静态反汇编得到的真实地址，寄存器约定来自 ABI/上下文分析。

### 5.1 tc 容器（已离线复现，可用于对照）
| 函数 | 约定 | 用途 |
|---|---|---|
| `NSData(DataDecorator) -bd_dataByDecorated` `0x12D21984` | x0=self(NSData), 返回 NSData* | **tc 加密入口**（3 指令 thunk → bd_dataByRandom） |
| `-bd_dataByRandom` `0x12D21994` | x0=self(NSData), 返回 NSData* | 真实现：读 `bytes`/`length` → 0x12D21A4C → `dataWithBytesNoCopy:length:` |
| 编码核心 `0x12D21A4C` | x0=in bytes, x1=len, x2=out buf, x3=&outLen | 混淆包装，实跳 0x12D21B40 |
| nonce 生成 `0x12D221A4` | x0=buf(32B), x1=0x20 | `srand(time(NULL))`@0x12D2225C/60 后逐字节 `bl _rand`@0x12D222E4 → **nonce = libc rand() 32B** |
| KDF `0x12D22804` | x0=nonce, x1=0x20, x2=key1 out, x3=0x10, x4=key2 out, x5=0x10 | → VM 解释器 0x12D22968；**输出 2×16B** |
| 头+nonce 写入 `0x12D25830`（实路径 0x12D258C4） | x0=out buf, x1=nonce, w2=0x20 | 写 `74 63 05 10 00 00` + 32B nonce |
| AES-CBC 主体 `0x12D26468` | x0=ctx, x1=in, x2=len, x3=out | PKCS#7 块循环，块函数 0x12D26914 |
| SHA-512 init/update/final | `0x12D2463C`(x0=ctx,x1=len) / `0x12D246F8`(x0=ctx,x1=data,x2=len) / `0x12D24A44`(x0=ctx,x1=out) | 容器明文 = SHA-512(plain)‖plain |

参考：`scripts/static_b_tc_offline.py --verify` 已对 `artifacts/tc_fresh3`(1414B) 与 `artifacts/tc_postreg2`(1462B) 两个真实样本**逐字节对拍成功**（见 `binary_analysis/static_b_tc_offline.json`）。

### 5.2 头名/头值
| 目标 | 地址 | 备注 |
|---|---|---|
| 35 项头名集合构造器 | `0x12ECFB34` | 入口 x0=上下文对象；hook 此函数可看集合是否被构造/被谁调（唯一 caller 0x12EE5480） |
| 头策略注册 | `0x12EE5438` | 入口 x0=请求上下文；`+0x358` 为策略容器；hook 可看注册了哪些头名键（`__DATA.__const 0x3251AEF0..`） |
| 下游消费 | `0x12E5EA98` | 12 个 BL caller；若看「集合如何被用」，hook 这里看 x0/x1 |
| 头名→值绑定（推荐） | `-[NSMutableURLRequest setValue:forHTTPHeaderField:]` | capture 实测 IMP `0x180E9BAA0`（Foundation）；hook 点：x0=request, x2=value, x3=field(NSString)，打印 field 即知哪个头在何时被写，再 backtrace 找生产方 |
| x-tt-dt 键 | `__cfstring 0x3444A8F8` | CFString 对象；可 hook 其被 `objc_msgSend` 使用点（动态侧读内存更方便） |
| 35 个头名串 | 见 §1/§2 表 | 全部 `__cstring` 内部，可做内存断点/读引用 |

**建议 lead 的验证顺序**：① hook `setValue:forHTTPHeaderField:` 抓 `x-gorgon/x-helios/x-medusa/x-argus/x-ladon/x-tt-dt/x-khronos/x-ss-stub` 的写入与调用栈 → ② 若栈落在非 AwemeCore 模块（x-helios/x-medusa 预期如此），把那一个 dylib 发我做二次静态 → ③ tc 容器侧可用 `scripts/static_b_tc_offline.py` 做离线/在线逐字节对拍。

---

## 6. UNVERIFIED / 未解缺口（诚实清单）

1. `x-argus / x-gorgon / x-ladon / x-khronos / x-tython / x-ss-stub / x-ss-tc / x-ss-dp / x-ss-req-ticket` 的**值生成函数**未定位（本 bundle 内只有头名与头策略）。
2. `x-helios / x-medusa`：5 个二进制 0 命中，生产组件不在本轮输入内 → 无法静态判断其值结构/算法。
3. `x-tt-dt` 只有 CFString 键，无直接代码引用；值生成点未定位。
4. TicketGuard 类族确认存在，但 `bd-ticket-guard-*` 头的签名字节生成函数未定位。
5. 注册 body 明文的 `magic_tag=ss_app_log` 关联到的是 app-log 上传器（非 device_register）；body 组装的 protobuf/JSON 序列化点未定位（0x12CFE25C 等 static-net 线索未展开）。
6. 头值生成路径中是否存在「服务端下发透传」（尤其 x-argus 4B/x-ladon 4B 全 0）未验证——需要动态 hook 或抓包对照。

---

## 7. 复跑命令

```powershell
$env:PYTHONIOENCODING='utf-8'
$PY='F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe'
$S='F:\ProBlemObjectSet\ios_reverser_opus\projects\douyin_41_0_0\scripts'
# tc 容器离线复现 + 真实样本逐字节对拍
& $PY "$S\static_b_tc_offline.py" --verify --json "..\binary_analysis\static_b_tc_offline.json"
# KDF 解释器取证（unicorn 跑真实代码, 输出 key1/key2）
& $PY "$S\static_b_kdf_emu.py" --watch 0x12d2463c:sinit --watch 0x12d246f8:supd --watch 0x12d24a44:sfinal --watch-out "..\binary_analysis\static_b_kdf_watch2.json"
# 头名/头策略反汇编
& $PY "$S\static_b_disasm.py" --start 0x12ee5438 --len 0x200
& $PY "$S\static_b_disasm.py" --start 0x12ecfb34 --len 0x360
# import stub 解析（分支岛链 0x1F26xxxx -> 0x26EDxxxx -> 0x283Dxxxx）
& $PY "$S\static_b_imports.py" --name malloc
```

产物：`binary_analysis/static_b_header_gen.json`（本文表格的结构化版本）、`binary_analysis/static_b_tc_offline.json`（tc 复现证据）、`binary_analysis/static_b_awemecore_header_needles.json` / `static_b_awemecore_sign_needles.json` / `static_b_awemecore_xrefs*.json`（字符串与 xref 原始数据）。
