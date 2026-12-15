# TITiny / as.rnote.com 注册链控制流图（9.54）

> 目标：`com.xingin.discover` 9.54 (9540813)，主二进制 `ipa/discover.app/discover`
> sha256 `D50F4FE6AC6D4F5B26E4BC686CFAD124799D8FF3E22BB75E9424528083CF1F89`
> 地址约定：`va` 为文件声明的 preferred VM 地址；运行时地址 = `va + slide`，`slide = 运行时 __TEXT 基址 - 0x100000000`；文件偏移 = `va - 0x100000000`（__TEXT 全段恒等，__DATA/__DATA_CONST 按段换算）。
> 证据级别：**A**=反汇编直读/CFString 常量可证；**B**=调用关系明确但语义需动态确认；**C**=推断。
> 关联文档：[ENDPOINT_MAP_9_54.md](ENDPOINT_MAP_9_54.md)（端点归属）、[ANCHORS_FOR_DYNAMIC.md](ANCHORS_FOR_DYNAMIC.md)（hook 面）、[STATIC_ENTRY_9_54.md](STATIC_ENTRY_9_54.md)（结构总览）。

## 1. 结论摘要（TL;DR）

1. **as.rnote.com 的 8 个 TITiny 端点全部经由单一请求分发函数 `0x10359e310` 发出**（A）。`w3` 是 method 枚举：**1=GET，2=POST**；`x1`=URL CFString；`x2`=body 指针；`d0`=timeout（cfg 为 2.0s，其余 0）；`x4`=请求头值（`verifyRequestHeader`）；`x5`=completion block。（A）
2. 8 个调用点（4 个业务端点 + 4 个 dvf 挑战端点）见 §2 表。
3. **body 由 ctx builder `0x10359cc74` 构造**，头部数据由 `0x1035b1fd4` 生成，随后 `0x1032708d4` 序列化成 0x20 字节请求结构再交给 dispatcher（A 级控制流；字段语义 B）。抓包观测到的 `a/d/e/g/k/p/s/u/v/vd` 字段与 `0x10359cc74` 的构造上下文一致，但 key 名未在该函数内以 CFString 直引（`0x10359cc74` 内无 CFString 引用命中）→ **key 名疑似在写缓冲区时以短字符串/立即数拼出，需动态 hook 该函数取最终 body 结构**（B/C）。
4. **注册/配置/画像端点自带 `verifyRequestHeader` 读取**：`[[arg2 objectForKeyedSubscript:@"verifyRequestHeader"] UTF8String]` → 写入 ctx（key 为单字符，见 §4），并作为 dispatcher 的 `x4` 传入（A 级 selectors：`objectForKeyedSubscript:`/`UTF8String`/`options` 已解析）。
5. **响应处理**：dvf/gch 的 completion block `0x10359e820` 是整条注册链的状态机（A）：
   - `statusCode == 200`（`cmp x0,#0xc8`，selector `statusCode` 在 stub `0x107ce4404`）才继续；
   - 响应 data → `NSString initWithData:encoding:4` → `UTF8String` → C++ JSON 解析（`0x10359f100`，rapidjson 风格）；
   - 按 **状态字符串 '402'/'405'/'406'/'407'** 分派到 `triggerChallenge:source:isSync:groupKey:handler:`（selector 精确解析，stub `0x107ce91e0`）：
     | 状态 | challenge 类型 (CFString) | 后续子流程 |
     |---|---|---|
     | 402 | `Assertion` | tail-call 到 `0x10359f2d0` = `/api/v1/dvf/vas/ios`（GET） |
     | 405 | `Attest` | tail-call 到 `0x10359f928` = `/api/v1/dvf/vat/ios`（GET） |
     | 406 | `GID` | `0x10359ff58`（GID 子流程，调 helper `0x1035dce80/0x1035dcfb8/0x1035dd098/0x1035dd184`） |
     | 407 | `Profile` | `0x1035a3b8c`（Profile 子流程，调 `0x10359a7bc`、`0x1035b4404`、`0x1035dc9fc`、`0x1035cad6c`） |
   - 同时解析 response JSON 的 `data` 字段（key cstr `@0x1162e8828 = "data"`）与类型值（与 `'3'`/`'1'` 比较，见 §5）。
6. **SSK/SID keychain 写入点在 XYSS 区（A）**：
   - `'xy_sc_sh_sid_ssk_v3'`（CFString struct `0x111bb7940`，cstr `0x1160ac46c`）xref = `0x101b1c4f0`（func **`0x101b1c310`** +0x1e0，off 0x1b1c310）与 `0x101b1fc6c`（func **`0x101b1fbec`** +0x80，off 0x1b1fbec）；
   - `'com.xingin.shield.account-ssk'`（struct `0x111bb7d00`）xref = `0x101b224f4` ∈ **`XYSSAccountSskClient +createRequestWithError:`**（imp `0x101b2221c` +0x268）；
   - `'SID and SSK must be stored together'`（struct `0x111bb7960`）→ `0x10d77a018`（func `0x10d779fe4`，ObjC 归属不可靠，B）。
   即：**TITiny 服务端 406/407 下发 → XYSS 层落盘** 的边界在 `XYSSAccountSskClient` / `XYSSSidSskPair` 区，TITiny 本身不写 keychain。

## 2. 请求分发函数 `0x10359e310`（A）

- 函数体：`off 0x359e310`；8 个 BL 调用点（`headers/call_sites_10359e310.txt`）。
- 参数约定（由 8 个调用点的寄存器使用反推，A/B）：

| 参数 | 含义 | 证据 |
|---|---|---|
| `x0` | 请求上下文/序列化 body 结构（`0x1032708d4` 的输出）；cfg/prb 传 0 | register/profile 传 `x23`（=0x1032708d4 输出），cfg/prb 传 0 |
| `x1` | URL（CFString 路径） | 每次调用前 `adrp+add` 到 CFString |
| `x2` | body/ctx 指针 | 各调用点均指向栈上 std::string/0x20 结构 |
| `d0` | timeout（秒，double） | cfg `fmov d0,#2.0`，其余 `d0=0` |
| `w3` | method 枚举：1=GET，2=POST | dvf 族全 1，业务族全 2 |
| `x4` | `verifyRequestHeader` 值（NSString/UTF8String） | register/profile 传 `x21`=`objectForKeyedSubscript:@"verifyRequestHeader"` 结果 |
| `x5` | completion block（栈上 `__NSConcreteStackBlock`） | 各调用点结构与 invoke 地址 |

### 调用点表（A）

| # | 调用点 | 所在函数（off） | URL（CFString cstr） | w3 | timeout | completion block invoke | 备注 |
|---|---|---|---|---|---|---|---|
| 1 | `0x10359c828` | `0x10359c224`（0x359c224，+0x604） | `/api/v1/dvf/gch/ios` @0x115cf565b | 1 | 0 | 0x10359e820（本页状态机） | 注册总入口（dvf/gch）|
| 2 | `0x10359f73c` | `0x10359f2d0`（0x359f2d0，+0x46c） | `/api/v1/dvf/vas/ios` @0x115cf5798 | 1 | 0 | 0x1035cb4ac（capture 0x1113d44a0） | 402 Assertion |
| 3 | `0x10359fd6c` | `0x10359f928`（0x359f928，+0x444） | `/api/v1/dvf/vat/ios` @0x115cf57b1 | 1 | 0 | 0x1035cb6dc | 405 Attest |
| 4 | `0x1035b198c` | `0x1035b178c`（0x35b178c，+0x200） | `/api/v1/dvf/vac/ios` @0x115cf57c5 | 1 | 0 | 0x1035cb90c | 406/407 后续校验 |
| 5 | `0x1035b1f0c` | `0x1035b1d80`（0x35b1d80，+0x18c） | `/api/v1/register/ios` @0x115cf568a | **2** | 0 | 0x1035b20ec | 注册 |
| 6 | `0x1035b298c` | `0x1035b2638`（0x35b2638，+0x354） | `/api/v1/cfg/ios` @0x115cf56d0 | 2 | **2.0** | 0x1035b2b40 | 配置 |
| 7 | `0x1035b3894` | `0x1035b3704`（0x35b3704，+0x190） | `/api/v1/profile/ios` @0x115cf56e0 | 2 | 0 | 0x1035b39d0 | 画像 |
| 8 | `0x1035cc27c` | `0x1035cc100`（0x35cc100，+0x17c） | `/api/v1/prb/ios` @0x115cf582b | 2 | 0 | 0x1035cc404 | 探针 |

> 全量反汇编：`headers/call_sites_10359e310.txt`；4 个业务函数全文：`headers/titiny_reg_funcs.txt`；completion blocks：`headers/titiny_completion_blocks.txt`；状态机：`headers/titiny_response_parser.txt`。

## 3. 控制流：注册总入口 → 子流程

```
App / TITiny 高层
   │  (调用者见 §6)
   ▼
0x10359c224  (dvf/gch 流程)
   ├─ ctx builder 0x10359cc74 / 0x1035b1fd4
   └─ dispatcher 0x10359e310(GET /api/v1/dvf/gch/ios, block=0x10359e820)
          │ 服务器 200 + JSON
          ▼
0x10359e820 (状态机 block)
   ├─ '402' → triggerChallenge:@"Assertion" → 0x10359f2c8 ─► 0x10359f2d0 ─► dispatcher(GET /api/v1/dvf/vas/ios)
   ├─ '405' → triggerChallenge:@"Attest"    → 0x10359f920 ─► 0x10359f928 ─► dispatcher(GET /api/v1/dvf/vat/ios)
   ├─ '406' → triggerChallenge:@"GID"       → 0x10359ff50 ─► 0x10359ff58 (GID 子流程)
   └─ '407' → triggerChallenge:@"Profile"   → 0x1035a3b84 ─► 0x1035a3b8c (Profile 子流程)
```

- `triggerChallenge:source:isSync:groupKey:handler:` 的接收者：`[<TISafeTaskManager> sharedInstance]`（class_va **0x113680cd8** = `TISafeTaskManager`，`headers/objc_class_index.tsv:2214`；`+sharedInstance` imp **0x10358b950**，stub `0x107ce08ac`；状态机内调用点 `0x10359ebc4`/`0x10359ec84`/…）。**A 级：`-[TISafeTaskManager triggerChallenge:source:isSync:groupKey:handler:]` imp = `0x10358c534`（off 0x358c534，类型 `v52@0:8@16@24B32@36@?44`）**。
- `TISafeTaskManager` 状态 ivar：`profileRunning`（0x10358d1f8）、`gidRunning`（0x10358d208）、`attestRunning`（0x10358d218）、`assertionRunning`（0x10358d228）、`attest407Running`（0x10358d238）、`taskGroups`/`activeGroups`/`pendingGroups`/`finishedGroups`/`timers`/`orchestratorQueue` + `-makeTaskID:source:` 0x10358bbd0、`-registerPeriodicTask:intervalSec:handler:` 0x10358c0a4、`-scheduleNextTaskIfNeeded` 0x10358be84、`-notifyTaskFinished:source:groupKey:` 0x10358ccc0、`-cleanupFinishedGroups` 0x10358bc80（A，objc_methods.tsv）。
  ⇒ 302/405/406/407 的「挑战编排」全在 `TISafeTaskManager` 单例内，`triggerChallenge:` 是**唯一入口**（动态侧首选 hook 点之一）。
- `isSync` 取自 `ctx+0x40`（`ldrb w28,[x23,#0x40]`）；`groupKey`/`handler` 为 ctx 内对象。
- 子流程 block 首地址均为 `ldr x0,[x0,#0x20]; b <子函数>`（block trampoline 取捕获 ctx 后尾调），A 级。
- 402/405 子流程即「App Attest assertion / attest」类挑战 → 对应 `TITiny +TinyDeviceChallenge:WithMsg:WithSouce:WithSync:`（imp `0x103591f78`）与 `DCAppAttestService`（系统类）——**把 challenge 类型交给 TITiny 框架自身的 challenge 调度器**（B，待动态对拍 selector 命中）。

## 4. 请求体构造（body）与 `verifyRequestHeader`

### 4.1 register（0x1035b1d80，A 级控制流）

1. `std::string` 初始化（`0x1032517ec` ×2）→ **ctx builder `0x10359cc74(out, x22=self, x21=arg1, w3=1)`**；
2. `0x1035b1fd4(x19=arg2, 0)` → 生成请求头结构（栈 `x29-0x70`，0x28B；由 `x8` 传入输出地址）；
3. `[arg2 objectForKeyedSubscript:@"verifyRequestHeader"]`（stub `0x107cbc614`）→ 若存在：
   - `[[…] UTF8String]`（stub `0x107c8ca10`）→ `0x1035cd374` 包成 std::string → `0x10324f134(ctx, key 0x116313168)` + `0x10325697c(value)` 写回 ctx（key 为单字符 ASCII，值=verify 头字符串）；
4. `0x1032708d4(ctx, -1, 0x20, 0, 1)` → 序列化成 0x20 字节请求结构（`x23`）；
5. 栈 block：isa `__NSConcreteStackBlock`、flags 0x3254779904、invoke `0x1035b20ec`、desc `0x1113d4208`，捕获 `x20=arg3`（retain）+ 头结构（q0/q1）；
6. `dispatcher(url='/api/v1/register/ios', x2=&body, d0=0, w3=2, x4=verifyHeader, x5=block)`（A 级：`0x1035b1f0c`）。

### 4.2 cfg（0x1035b2638，A/B）

- 无入参复用；连续 `0x10324f134(key) + 0x10325697c(value)` 填 ctx，key 常量序列：
  `0x1160b10d0`='1'、`0x11630e1a0`='ext'、`0x11632ba0c`='sdk_version'、`0x116346db4`='ios'、`0x11638cd44`='os'、`0x1164a6dd0`='did'、`0x115cf56b8`='kernel_os_version'、`0x116370fc8`='channel'、`0x115cf56ca`='magic'（A）。
- `bl 0x1019f7fd8`（取设备/包装值）、`0x1035cd684` 写入；`0x1035996c8` 分支；`0x1035cad6c` + `bl 0x1019f6e44`（时间/随机）；
- **`magic`：`add x0,sp,#0x5c; mov w1,#4; bl _arc4random_buf` → `ldrsw x1,[sp,#0x5c]` → `0x1032596d0`（int→string）→ 写入 key 'magic'**（A 级指令序列；与抓包 `"magic":-1881735837` 一致）；
- dispatcher(cfg, **d0=2.0**, w3=2, x0=0, x4=0, block invoke `0x1035b2b40`)。

### 4.3 profile（0x1035b3704，A/B）

- 与 register 同构：`0x1035b1fd4` → `objectForKeyedSubscript:@"verifyRequestHeader"` → `0x10359cc74(out, x23, x22, 1)` → `0x1032708d4` → dispatcher(profile, w3=2, x4=verifyHeader, block `0x1035b39d0`)；
- dispatcher 之后：`[TITiny(<0x113680da0>) …]` + CFString 比较（`0x111ca3ba0`，疑埋点开关）→ 计数写全局 `0x114f0ec28+1` → `0x10359a1b0(class=TITiny, count, CFString 0x111ca39e0, block 0x1113d42b8)`（B，埋点/上报）。

### 4.4 prb（0x1035cc100，A/B）

- 从 `0x1113d44e0` 指针表取 4 个对象（循环 `x20=0..0x20 step 8`），每个经 `0x102641628` 转换后 `0x1035cbdb0` 写入 ctx；`0x1032708d4` 序列化；dispatcher(prb, w3=2, x0=0, x4=0, block `0x1035cc404`)。

### 4.5 body 字段观测 vs 静态

抓包明文（A 级动态证据）：
- cfg：`appid=E... / channel / did / ext=1 / g / kernel_os_version / magic / os=ios / sdk_version`
- register：`a / d(b64url 大 blob) / e{device_id,sid} / g / k(64hex) / p / s / u / v / vd(b64)`
- profile：`a / d(b64url 大 blob)`

静态可见 key：`ext/sdk_version/ios/os/did/kernel_os_version/channel/magic`（cfg 内，A）；`verifyRequestHeader` 读入方式的 key 为单字符（A 级写入，B 级语义）。**`a/d/e/g/k/p/s/u/v/vd` 未在 register 函数体内以 CFString 直引**（register 只调 ctx builder）→ 这些字段的 key 名与加密发生在 `0x10359cc74` 内部（0x169c 字节，含白盒/XXTEA 家族调用），需动态 hook 该函数入口与返回取最终 ctx（**B/C，下一步最佳 hook 点**）。

## 5. 响应解析（`0x10359e820`，A）

- 入口先 `_objc_retain` 3 个参数；`x22=x3`（ctx）为 nil 直接退出。
- `x0 = x20`（response）；stub `0x107ce4404` = selector **`statusCode`**（A，selref `0x11356c3a0`），`cmp x0,#0xc8`（200，A 级 STATUS 标注）→ 非 200 退出（无错误分支，交给外层/上层 TITiny）。
- `x19`（data）→ `0x107cb5728` 判空 → `[[NSString alloc] initWithData:data encoding:4]`（`0x107cae3e8`）→ `UTF8String`（`0x107c8ca10`）→ `0x10359f100(std::string*, ...)` 解析 JSON（A 级调用序列；函数 `0x10359f100` = JSON DOM，供后续 `0x10324f134` 取 member）。
- 取 `data` 字段（cstr `0x1162e8828="data"`）；与 `'3'`（`0x111bf63a0`）比较 → 走 402 分支组；否则读响应第三段（`x24`=状态字符串）与 `'402'/'405'/'406'/'407'` 逐一比较（A）。
- 每个分支构造 `__NSConcreteStackBlock`（invoke 分别 `0x10359f2c8/0x10359f920/0x10359ff50/0x1035a3b84`，flags 0x3254779904，desc `0x111b1b3e0`），再 `[[TISafeTaskManager sharedInstance] triggerChallenge:<type> source: isSync: groupKey: handler:]`（**selector 精确名 A；IMP 0x10358c534，类型 v52@0:8@16@24B32@36@?44**）：
  - `0x111b939a0`="Assertion"、`0x111b93980`="Attest"、`0x111b93960`="GID"、`0x111bd7340`="Profile"（A，CFString 直读）。
- 402/405 block 为 trampoline：`ldr x0,[x0,#0x20]; b 0x10359f2d0 / 0x10359f928` → 直接续跑 dvf/vas、dvf/vat 请求（A）。
- 406 block（`0x10359ff58`）与 407 block（`0x1035a3b8c`）不再直接发请求，而是走 GID/Profile 本地子流程（见 §3 表；helper 地址已列，语义 B）。
- 结尾统一 `_objc_release`/`__ZdlPv`/std::string 析构，`___stack_chk_guard` 校验。

## 6. 谁调用了这些业务函数（B，静态）

| 函数 | 唯一调用者（BL） | 说明 |
|---|---|---|
| `0x1035b1d80` register | `0x1035b24e0`（site 0x1035b251c） | 轻量 wrapper：把 `x20+0x28` 的 std::string（长度/指针 SSO 判定）与 `[x20+0x20]` 传入 register |
| `0x1035b2638` cfg | 函数开头 site `0x1035b9020`（含 `0x1035b900c` 等） | 无参调用，`x0=sp+8` |
| `0x1035b3704` profile | 函数内 site `0x1035cbfc8`（`x2=[x20+0x20]`） | wrapper 形态同 register |
| `0x1035cc100` prb | **0 个直接 BL** | 通过函数指针/block 间接调用（C） |

- 更上层 ObjC/Swift 入口（TITiny 的 `+startPollingTask`/`+go`/`+initializeWithOptions:` 或 AppDelegate 启动项）尚未闭合 → 需要从 `0x1035b24e0` 再向上找 caller（下一步）。
- 观察：`0x113680da0` = TITiny 类对象（`objc_class_index.tsv`），profile 收尾对 TITiny 发消息做埋点，说明 TITiny 是这四类请求的持有者（B）。

## 7. 动态侧建议（可与 static-sig / dynamic-hook 共享）

**首选单点 hook（A 级收益）**
1. `0x10359e310`（dispatcher）：拦截 8 个端点全部请求，参数见 §2；`x1`=URL（CFString→CFStringGetCString/UTF8String）、`w3`=method、`x2`=body 指针、`x4`=verifyHeader、`x5`=block。**一个 hook 覆盖 as.rnote.com 全链**。
2. `0x1035b1d80` / `0x1035b2638` / `0x1035b3704` / `0x1035cc100`：在业务函数入口打断点，可在 dispatcher 之前拿到 ctx builder 输出（body 明文/密文前的结构）。
3. `0x10359cc74`（ctx builder 入口/返回）：捕获 register/profile 的 `d/vd` 加密前输入与加密后输出对（**最适合 static-sig 做白盒对拍**）。
4. `0x10359e820`（状态机 block）：可直接观察 402/405/406/407 与 `triggerChallenge:` 的 4 种类型、以及响应 JSON `data` 结构；也可 hook **`-[TISafeTaskManager triggerChallenge:source:isSync:groupKey:handler:]`（IMP `0x10358c534`，selector A 级）**——该单例同时持有 `profileRunning/gidRunning/attestRunning/assertionRunning/attest407Running` 状态，是挑战编排唯一入口（推荐与 dispatcher 二选一或都下）。
5. keychain 侧：`0x101b1c310` / `0x101b1fbec`（`xy_sc_sh_sid_ssk_v3` 读写）、`XYSSAccountSskClient +createRequestWithError:`（`com.xingin.shield.account-ssk`）。

**风险/禁忌**
- region `0x103595b70–0x1035d7e34` 是 TIDylibCheck/TIDeviceMonitor 实现区，含 `checkdylibWithrule:`、`recordMethodCalledWithKey:`、/Library/MobileSubstrate 检测；在区内下 hook 有被记录/上报风险 → 优先 hook 本表地址（业务函数）而非扫描型检测函数。
- `0x10359e310`/`0x10359e820` 为 C++/block 函数，hook 需保存 x0-x8/d0 现场；block 回调在子线程执行（`dispatch` 上下文），不要在 hook 里做重活。

## 8. 未解 / 待补

| # | 问题 | 现状 | 建议 |
|---|---|---|---|
| 1 | body 字段 `a/d/e/g/k/p/s/u/v/vd` 的构造点与 `d` 加密算法 | register 只调 `0x10359cc74`，字段名不在函数内直引（B/C） | hook `0x10359cc74` 入/出，或静态展开其 0x169c 字节 |
| 2 | `0x10359cc74` 是否即 shield 白盒加密入口 | 与 `XYSS` 区相距远，未见 CFString 交叉 | static-sig 重点；结合旧项目 `shield_crypto.py` 语义 |
| 3 | 406 GID 子流程完整调用链（`0x10359ff58` → 0x1035dce80/0x1035dcfb8/0x1035dd098/0x1035dd184） | 已列地址，语义未展开 | 逐个 dump 这 4 个 helper |
| 4 | 407 Profile 子流程（`0x1035a3b8c` → 0x10359a7bc/0x1035b4404/0x1035dc9fc/0x1035cad6c） | 同上 | 同上 |
| 5 | ~~`0x113680cd8` 的类名~~ **已解** | = `TISafeTaskManager`（class_va 0x113680cd8；`+sharedInstance` 0x10358b950；`-triggerChallenge:source:isSync:groupKey:handler:` 0x10358c534） | 完成后可由动态侧 hook 该 IMP 直接观察 402/405/406/407 编排 |
| 6 | register 中 ctx 写入 key `0x116313168`（单字符）确切语义 | `0x10324f134` 取 member + `0x10325697c` 写值 | 动态在 register 入口 dump ctx 快照 |
| 7 | `0x10359f100`（JSON 解析）与 `0x10324f134/0x10325697c`（rapidjson get/set）确认 | 调用模式高度一致（B） | 对照 rapidjson API 符号无导出，可忽略 |

## 9. 工件索引

| 文件 | 内容 |
|---|---|
| `headers/call_sites_10359e310.txt` | dispatcher 8 个调用点注解反汇编（URL/方法/timeout/block） |
| `headers/call_sites_10359e820.txt` | 状态机 block 直接 BL 调用者（0 命中，经 block invoke 指针调用） |
| `headers/callers_register.txt` / `callers_cfg.txt` / `callers_profile.txt` / `callers_prb.txt` | 4 个业务函数调用者 |
| `headers/titiny_reg_funcs.txt` | register/cfg/profile/prb + build helpers 全文注解 |
| `headers/titiny_completion_blocks.txt` | 4 个业务 completion block + `0x1035b1fd4`/`0x10359cc74` |
| `headers/titiny_response_parser.txt` | 状态机 `0x10359e820` 全文（含 402/405/406/407 分支） |
| `headers/titiny_challenge_blocks.txt` / `titiny_c406_c407.txt` | 4 个 challenge 子流程 block（406/407 更长） |
| `headers/cfstring_xref.txt` | 全量 CFString→xref→函数→ObjC 归属（定向提取用） |
| `scripts/static_entry/{dump_funcs,call_sites,probe_addrs,cfstring_xref,status_scan}.py` | 本文件全部证据的生产脚本 |
