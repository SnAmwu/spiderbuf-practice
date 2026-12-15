# QUIC/HTTP3 响应明文分发点 — 静态定位与 Hook 计划（2026-09-22）

> 对象：discover.9452.decrypted.bin（391,110,432 B，arm64，image base 0x100000000，__TEXT fileoff=0）。
> **本文所有 RVA = 模块偏移（Module.base + RVA）**，与 VFC_CHAIN_WHITEBOX_20260903.md 的 0x62AD94/0x65BF58 同一坐标系，已用 capstone 直接反汇编复核发送侧锚点（0x62AD90 `blr x8` / 0x65BF54 `blr x8`）一致。
> 方法：numpy 全量 ADRP+ADD/LDR 交叉引用索引（__text 0x8000-0xFA3D104）、BL/B 调用图、Mach-O stub/veneer 解析（dysymtab 间接符号表）、ObjC class_ro_t/相对方法表解析。纯只读静态分析。

---

## 0. 结论速览

| # | 候选 | RVA | 层级 | 置信度 |
|---|---|---|---|---|
| A | **QuicSession::OnStreamFrame 流帧分发**（解密后 STREAM 帧交给 stream/sequencer） | **0x7A49CC**（fn start） | QUIC 帧→流 | 高（身份）/中（字段偏移需运行时核对） |
| B | **CRNHTTPProtocolHandlerProxyWithClientThread 响应 delegate**（ObjC，已解析+HTTP 解析后的 NSData） | didLoadData: **0x860430**；didReceiveResponse: **0x860510**；didFinishLoading **0x86077C** | Cronet ObjC 桥 | 高（元数据实证）/中（业务流量是否走此通道需运行时验证） |
| C | **recvmsg UDP 读包装**（响应密文入口，与实证 write 0x6C6C78 对称） | **0x6CA858**（fn start；bl 于 0x6CA8E8） | socket | 高（syscall 级实证）；密文非明文，用于锚定/回栈 |
| D | qpack 头解码完成区（QuicSpdyStream header 处理） | fn **0x745088**（DCHECK 引用点 0x745168/0x745204） | HTTP/3 header | 中 |

like/follow（任务 B）：`/api/sns/v1/note/like` 引用 **0x4103F18**；`/api/sns/v1/user/follow` 引用 **0x4E0341C / 0x5074528 / 0x5884958 / 0x65030AC**（§3）。

---

## 1.【既有结论引用】（本次未重复推导）

- 发送侧 16 帧调用栈（write() 时刻实证，全部主模块内）：0x6C6C78 write 包装 → 0x6C6BF4 → 0x6C7F98 → 0x638540 socket 写入口 → **0x62AD94 明文帧缓冲消费**（[x22,#0x68]+len） → 0x62AC04 → 0x4013D8 虚函数写出 → 0x4842D4 → 0x4813C8 → 0x481100 → 0x48A450 QUIC 流发送调度 → 0x631710 会话发送 → 0x63165C → **0x65BF58 协议分发** → 0x65BC1C 请求状态机 → 0x65BB7C。（VFC_CHAIN_WHITEBOX_20260903.md §2）
- 传输实证：发码走 QUIC/UDP write()（fd 45/46）；SSL_write 对业务域零命中（§4/§5）。
- API 层全 Swift 化；请求侧已在 TITiny/CronetNetworkDelegator 层钩获（任务背景）。
- 9.45 vfc 路径字符串走 __DATA_CONST 路由表（dyld 阶段消费，运行时零代码访问）——同构结论适用于本文 §3 的 Swift 字面量引用（在代码内，非路由表）。
- 既有失败尝试（hooks/ 目录实证，避免重复）：`nw_frame_*` 导出钩（capture_quic_frames.js）、enableQuic 选择器替换降级（_disable_quic.js / _find_quic_cls.js）、UDP:443 拦截降级（quic_downgrade_probe.js）、zlib inflate 响应钩（resp_inflate_hook.js，仅 gzip 层）。

## 2.【本次新增】响应明文分发点候选

### 引擎区域判定（先给坐标系）

主二进制内 quiche 系字符串（'QuicStreamSequencer...'、quic_*.cc 路径等，字符串区 RVA 0x155F4000-0x15609000）的**有效代码引用**集中于一个连续引擎区：

| 代码区（RVA） | 语义（由所引字符串+函数特征判定） |
|---|---|
| 0x3D6FA4 | 'Trying to access non-existent flow controller.'（quiche 流控） |
| 0x733000-0x740000 | quic_spdy_session / QuicSpdyStream（'QuicSpdyStream use after free.'@0x73432c） |
| 0x760000-0x76F000 | quic_connection（'Processing CRYPTO frame when connection is closed...'@0x760244） |
| 0x780000-0x78A000 | **quic_framer**（大量 quic_framer.cc 路径引用） |
| 0x7A0000-0x7A5000 | **quic_session**（fn 0x7A49CC 即此区） |
| 0x7AB000+ | sequencer（'QuicStreamSequencer:  bytes buffered: '@0x7AB67C 所在 fn 0x7AB644） |
| 0x7C0000-0x7C1000 | spdy/http2 帧解码适配 |
| 0x85F000-0x861000 | CRN ObjC 桥（§2-B） |

发送侧实证栈（0x4013D8..0x6C6C78，§1）与上述 0x3D-0x7E 区连续衔接，构成**单一 cronet 静态链接引擎**（0x30xxxx-0x86xxxx）：socket 层 0x62-0x6C、流层 0x40-0x48、quiche 核心 0x70-0x7E、ObjC 桥 0x85F-0x861。另存在**碎片级重复编译体**（0x1E3-0x1EE quic_unacked_packet_map、0x22D-0x22E uber_received_packet_manager/http2 适配），判定为第二份部分链接，主接收语义在 0x70-0x7E 区。

> 注意：字符串区 0x155F4xxx-0x15601xxx 中的 `quic_*.cc` 完整路径串本身**无任何代码引用**（孤儿 DCHECK 数据，编译裁剪产物）；接收路径定位依据的是**内容级 DCHECK/日志短串**（下述）。

### 候选 A（首选）：fn 0x7A49CC — QUIC STREAM 帧分发（解密后、交付 sequencer 前）

**证据链**：
1. 0x7A4CD0 引用 `'OnStreamFrame called on stream without flow control'`（字符串 RVA 0x156009E5）——该 DCHECK 属 quiche 流帧接收路径（quic_session/quic_stream）。
2. 函数内 0x7A4B14 调用 fn 0x7AB644，后者在 0x7AB67C 引用 `'QuicStreamSequencer:  bytes buffered: '`（0x156014D7）并拼接 `'\n  bytes consumed: '`——即**sequencer 状态 dump，仅在流数据入队路径触发**。
3. 0x7A4AA4-0x7A4BC0：读 `[x1+2]`(u16) 与 `[x1+0x10]`(u64) 求和与 0x3FFFFFFFFFFFFFFF 及 `[x0+0x60]`（流最大字节位）比较——**STREAM 帧 offset+length 溢出/越界检查**特征。
4. 0x7A4C64：`ldr x9,[x20,#0x10]; add x1,x9,x8; bl 0x7A4DF8`——数据指针 = 帧内 buffer 基址+增量，传入 0x7A4DF8（数据投递门：读 `[x0+0xD0]`/`[x0+0x110]` 期望 offset、调 0x77BC28 判定可收）。
5. 唯一 BL 调用者 0x7793D4（fn 0x779370，连接级 visitor，虚调用入口——framer 解帧后的分发层）。

**参数布局（静态推断，运行时核对）**：`x0`=stream/session 对象（关键字段 +0x60 最高字节位、+0x78 id、+0xA8 已收累计、+0xD0/+0x110 状态/期望 offset、+0x208/+0x218/+0x228 标志）；`x1`=帧描述符：`u8@[x1+1]`=fin/标志、`u16@[x1+2]`=长度、`u64/x64@[x1+0x10]`=数据基址（0x7A4BA8：`ldr x8,[x20,#0x10]; ldrh w9,[x20,#2]; add x1,x8,x9` 亦按 基址+u16 组合）。

**定位即响应明文点的原因**：framer 在此之前已完成包解密（0x780000 区 quic_framer），本函数是解密后 STREAM 帧进入流缓冲（sequencer→HTTP/3 解析）前的唯一分发口。

### 候选 B：CRNHTTPProtocolHandlerProxyWithClientThread — Cronet ObjC 响应 delegate

**类元数据实证**（__objc_classlist 解析，cls RVA 0x1306CA38，22 个实例方法）：

| selector | IMP RVA |
|---|---|
| initWithProtocol:clientThread:runLoopMode: | 0x85FE3C |
| didFailWithNSErrorCode:netErrorCode: | 0x860310 |
| didFailWithNSErrorCode:netErrorCode:quicErrorCode:isQuicBroken: | 0x860324 |
| **didLoadData:**（响应体分片，NSData） | **0x860430** |
| **didReceiveResponse:** | **0x860510** |
| wasRedirectedToRequest:nativeRequest:redirectResponse: | 0x8605F0 |
| **didFinishLoading** | **0x86077C** |
| didFailWithErrorOnClientThread: | 0x860988 |
| **didLoadDataOnClientThread:** | **0x860A60** |
| **didReceiveResponseOnClientThread:** | **0x860B30** |
| didFinishLoadingOnClientThread | 0x860D00 |

**C++ 侧调用点**（selref 加载实证）：fn 0x858BB0 内 0x858F38 加载 `didLoadData:`（读完成→组 NSData→msgSend），0x85900C 加载 `didFinishLoading`——即 CronetURLRequestAdapter::OnReadCompleted/OnResponseCompleted 等价物。响应链：引擎(0x70-0x7E) → adapter 0x858BB0 → didLoadData:(0x860430) → 客户端线程 → 0x860A60 → URLProtocol client。
**边界**：这是 NSURLProtocol 集成通道（CRNHTTPProtocolHandler 系）。edith 业务请求若经此注册的 protocol 走，则全量响应可在此截获；XHS 自有 TITiny/CronetNetworkDelegator 通道（请求侧 glue 在 0x2F04E0/0x2F0BDC 加载 `urlRequest:url:method:startWithInfo:useQueue:`）是否共用此响应出口，需运行时验证（见 §4-B 步骤 2）。

### 候选 C：fn 0x6CA858 — recvmsg UDP 读包装（与实证 write 0x6C6C78 对称的接收入口）

**证据链**：0x6CA8E8 `bl 0x7C9EF14`（veneer）→ `b 0xFA48F84`（stub）→ `adrp x16,0x111a37000; ldr x16,[x16,#0xea8]`（__la_symbol_ptr）→ **_recvmsg**（dysymtab 间接符号表解析实证，全二进制唯一 recvmsg 调用点）。栈上组 msghdr（iov 于 sp+8/sp+0x38），EINTR 重试（0x6CA8EC-0x6CA904），对端地址写出至 x3。fd 取自 `[x0+8]`。
**上层**：0x6C99A8 分派器（标志 [x0+0x211]/[x0+0x14]/[x0+0x38] 决定走 0x6CA720 读循环或直入 0x6CA858）；读后 0x6C99C8 → 0x646B54 事件投递（this+0x180 子对象，码 0x53/0x55，闭包经 0x5CAEB4 异步 post）——解密在异步任务中完成（解密本体在 0x780000 framer 区，未逐层追入虚调用链）。
**用途**：此点数据为**密文**，不能直接看响应；价值=确认 QUIC 读活动、取 fd、`Thread.backtrace` 锚定接收线程栈，对称复用发送侧 write()+backtrace 方法论。

### 候选 D：fn 0x745088 — HTTP/3 头解码完成区

0x745168/0x745204 引用 `'qpack_decoded_headers_accumulator_ is nullptr'`（0x155F560D）——QuicSpdyStream 头部解码完成/投递 OnHeaderList 的区域（quic_spdy_stream.cc 语义）。可作响应头截获点；置信度中（该 DCHECK 属错误分支，主路径无串）。

### 已排除/伪关联（诚实记录）

- **0xE6C020 非网络函数**：其引用串实为 `'[id @ %.4d][%s][%s] [audio-effect] ...'`（音频模块日志）。早前把它关联到 `didReceiveResponse resp dicResp:%@` 是 ADRP 索引 pc 基址偏差(-0x8000)造成的错位伪命中，已在修正索引后排除。
- `didReceiveResponse resp dicResp:%@`（0x155901F1）/`didReceiveData data length:%ld`（0x15590214）字符串簇在修正索引下**零代码引用**（疑经寄存器间接/查表引用或孤儿数据）。
- quiche .cc 完整路径字符串（0x155F4xxx-0x15601xxx）零引用（孤儿 DCHECK 数据）。
- `OnStreamData` 三条 DCHECK 串（0x1560169A/0x1560171C/0x1560175C）零直接引用（该检查被优化/合并入候选 A 的越界检查形态）。
- UPNetworkOperation/APURLConnectionOperation 等 `connection:didReceiveData:`（IMP 0xE1CF7C/0x1283270 等）属 NSURLConnection 老栈/三方 SDK，与 cronet QUIC 无关。

## 3.【本次新增】like/follow 字符串引用 RVA（任务 B，按缩减范围）

| 字符串 | 字符串 RVA | 代码引用 RVA | 形态 |
|---|---|---|---|
| `/api/sns/v1/note/like`（len 21） | 0x158BD740 | **0x4103F18** | Swift 大字符串字面量访问器（`sub #0x20; orr 0x8000...; count=0x15, flags 0xd000`，经 0x4103F10 跳表分派） |
| `/api/sns/v1/user/follow`（len 23） | 0x159A1A90 | **0x4E0341C** | 传给 0x2A52C44（URL/路径构造链：→0x3C3ABAC→0x2A875BC） |
| 同上 | 同上 | **0x5074528** | 同族构造点 |
| 同上 | 同上 | **0x5884958** | Swift 字面量（count 0x17/0xd000）→ `bl 0x28CE308` |
| 同上 | 同上 | **0x65030AC** | Swift 字面量（count 0x17/0xd000）→ `bl 0x28CE308` |

- 0x28CE308 为两处 follow 引用共享的接收函数（Swift String 入参的构造/拼接，回溯签名链的起点）。
- 另有 follow 重复副本串 0x161E10EB/0x161E1127/0x162CC46D/0x162E0357 与 like 副本 0x161E0EB5（__cstring 重复字面量/键名，无独立代码引用价值）。
- 签名族既有结论（nsig 四半段、preimage+KDF、TITiny signWithMethod:url:payload: 运行期入口等）不重复；上述 RVA 即"端点→请求构造"静态锚点，可与既有 setValue:forHTTPHeaderField: backtrace 方法论（hooks/agent/bt2.js）拼接。

## 4. Frida Hook 方案（魔改 agent：纯原生 Interceptor + ObjC runtime C API，无 ObjC bridge）

> 统一：`base = Process.findModuleByName('discover').base`；偏移=本文 RVA。注入用 ios-device 的 ios_frida。

### A. 0x7A49CC 流帧分发（首选验证）
```js
Interceptor.attach(base.add(0x7a49cc), {  // fn start
  onEnter(a) {
    // a[0]=x0 stream对象, a[1]=x1 帧描述符
    const frame = a[1];
    const fin   = frame.add(1).readU8();
    const len16 = frame.add(2).readU16();
    const data  = frame.add(0x10).readPointer();
    send({t:'h3frame', fin, len16, data: data.toString(),
          head: data.readByteArray(Math.min(len16, 64))});
    // 帧内数据若为 HTTP/3 DATA 帧，首字节应为 0x00(类型)+varint len
  }
});
```
- **onEnter** 即可（数据在调用前已就位于帧描述符）；无需 onLeave。
- 字段偏移为中置信（§2-A 推断）：验证时同时 dump `frame` 前 0x20 字节 hex，按 基址+u16/直接指针 两种解释试读，取能解出可读 JSON/H3 帧头者。
- **验证步骤**：1) 触发一次 feed 刷新（edith QUIC 响应）；2) 确认命中且 `Thread.backtrace(this.context, ACCURATE)` 出现 0x7xxxxx/0x6Cxxxx 系（与发送栈同族）；3) 与既有发送侧钩（同 stream/请求对象）对拍数据方向；4) 长度核对：len16 累计 ≈ Content-Length/响应体大小。

### B. CRN 响应 delegate（ObjC 层，最省事）
```js
const objcGetClass = new NativeFunction(Module.getGlobalExportByName('objc_getClass'),'pointer',['pointer']);
const selRegister = new NativeFunction(Module.getGlobalExportByName('sel_registerName'),'pointer',['pointer']);
const cls = objcGetClass(Memory.allocUtf8String('CRNHTTPProtocolHandlerProxyWithClientThread'));
// 方式1：IMP 直挂（本文 RVA）
Interceptor.attach(base.add(0x860430), { onEnter(a){ /* a[2]=NSData* */ dumpNSData(a[2]); } });
// 方式2：method_getImplementation(class_getInstanceMethod(cls, sel_registerName("didLoadData:")))
```
- NSData 读取（无 bridge）：`objc_msgSend(data, @selector(bytes))`/`length` 用 NativeFunction 组合。
- 同时挂 0x860510（didReceiveResponse:，a[2]=NSHTTPURLResponse*）取状态码/头。
- **验证步骤**：1) 先只挂 0x860430 观察业务请求（如 feed、note 详情）是否命中——若命中则此通道即 edith 响应出口，直接收工；2) 若零命中，说明业务走 TITiny 自有通道，回到候选 A；3) 命中时与请求侧 TITiny 钩对拍 URL↔响应配对。

### C. 0x6CA858 recvmsg 包装（锚定/排障）
```js
Interceptor.attach(base.add(0x6ca858), {
  onEnter(a){ this.fd = a[0].add(8).readPointer(); },
  onLeave(rv){ if (rv.toInt32() > 0) send({t:'udpRead', fd:this.fd.toInt32(), n:rv.toInt32(),
      bt: Thread.backtrace(this.context, Backtracer.ACCURATE)
            .map(x=>x.sub(base)) }); }
});
```
- 用途：确认 QUIC 读循环线程、fd 与发送侧 fd 45/46 一致；backtrace 顺藤向上补齐接收栈（异步 post 断点在 0x646B54，可在其 onEnter 记录闭包 fnptr 追解密任务）。

### D. 0x745088 qpack 头区（补充）
- onEnter 挂 fn start；此函数属头解码错误分支可达点，主路径验证：触发响应后观察是否路过 0x745168 附近；若需响应头，优先 B 的 didReceiveResponse:。

### like/follow 静态锚点使用
- 挂 0x4103F18/0x5884958/0x65030AC 的 onLeave（Swift String 返回于 x0：低 48 位|0xd000 高 16 位=flag，指针部分 & ~0x8000_0000_0000_0000 + 0x20 校正后读 UTF-8）——或直接复用既有 bt2.js 的 setValue:forHTTPHeaderField: backtrace（运行期签名入口），本文 RVA 用于静态回溯 0x28CE308/0x2A52C44 的构造链。

## 5. 边界与后续

- 静态无法闭环的两点（已如实标注）：A 的帧字段精确偏移、B 是否承载 edith 业务流量——均给出运行时验证步骤。
- 接收路径的解密本体（framer DecryptPayload→boringssl AEAD）未逐层追入（虚调用+异步任务边界），如需密钥级证据可从 0x780000 framer 区向下走 boringssl `EVP_AEAD_CTX_open` 路线；对"拿响应明文"目标非必需。
- 本文档为唯一新增文件；分析脚本均在系统临时目录（%TEMP%\xhs_quic\），未写入仓库。
