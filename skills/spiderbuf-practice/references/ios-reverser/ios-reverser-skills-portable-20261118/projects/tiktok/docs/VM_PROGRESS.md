# TikTok LTC VM 去虚拟化台账（X-Ladon/X-Argus 终极纯算）

> 规则：每轮只做一个有界实验并追加记录；已记失败/结论禁止重复；同子目标连续 3 轮无新证据 → 写 blocker 换路径。设备不可达时只做离线。
>
> 2026-10-15：Ladon/Argus 现状口径以 `../README.md` 与 `SIGNATURE_LINEAGE.md` 纠正后的 §4 / §5 / §8 为准。下文是逐轮台账，不覆盖该口径。

## 基线（2026-10-09 22:08 前已完成，勿重复）

- X-Gorgon ①纯算完成：`scripts/tk_sign_pure.py`，oracle 8/8 逐字节；PT20 = MD5(query)[0:4]‖MD5(body)[0:4]‖00×4‖VER4‖BE32(khronos)；VER4 双观察值 `21030205`(本机)/`21090304`(需求样本)；pad `0080`/`0000`。
- oracle：`TTNetworkManager.addSecurityFactorBlock`（`NSDictionary* (^)(NSURL*, NSDictionary*)`），RPC 直调 ~2ms；常驻 `scripts/tk_oracle_server.py`。
- e2e 已过：oracle 四件套被真实服务端接受（200 / Bd-Tt-Error-Code:0 / Ticket-Guard-Result:0），`artifacts/e2e_probe_20261009_205855.json`。
- 签名核 = `sub_260945D0`（vm 0x260945D0，invoke `0x2609f678` 内经 hasPrefix 分流调用，模式码观察值 0x171/0x1a7）。idalib 反编译产物 `binary_analysis/ida_out/`。
- Ladon 36B / Argus 210B：同输入每次全随机、零恒定字节；库级 crypto（CCCrypt/EVP/AES）零事件；无 AES S-box、无 ARMv8 AESE 指令 → VM 内手写密码。
- 检测边界：CFNetwork IMP 置换 / MusicallyCore 热 dispatcher 内联钩 / memcpy 挂钩 = 自杀；libboringssl C 钩、冷路径 Interceptor、app 线程 HWBP = 活；**RPC 线程 HWBP 异常 crippled runtime 不处理（"breakpoint triggered"）；pthread 自建线程回调不可用（静默不跑）；runOnThread 等待态线程不可靠**。
- 设备：iPhone7P iOS15.8.8 Dopamine；frida coreservd@27045；WiFi 代理 192.168.1.6:7892 通 TikTok；注册墙停在注册页（未注册、未登录）；触摸注入差 senderID（需一次真实触摸捕获，`scripts/tk_senderid_capture.py` 就绪）。

## 当前缺口队列（按优先级）

1. **unicorn 重放准备**（主线，参照 projects/dongchedi/docs/CT_UNICORN_SOLVED.md）：~~抓态工具~~ **已就绪并实跑验证**（`hooks/tk_unicorn_capture.js` + `scripts/tk_unicorn_capture.py`，产物 `artifacts/unicorn_snap_20261009_221700.json`：invoke+core enter/leave ×8 snaps，27 寄存器+栈 8KB+参数闭包页，冷路径 Interceptor 实活）。下一步：从快照+idalib 反编译定位 Ladon/Argus 在 VM 内的 cipher 入口 VA → 圈 used 页闭包（~1500 页上限）→ 搭 unicorn 重放器（libSystem shim ~40，代码页从文件、数据页从快照/on-demand）。
2. **VM 调度器结构**：`sub_260945D0` 的 `BR X8` 常量算址链静态展开（idalib 定点反编译 + 手工核地址表）。
3. **App 自发签名流量**（若本轮能过注册墙/拿到 senderID）：捕真实请求的 VM 输入态，替代纯 RPC 调用的抓态盲区。

## 失败/死路登记（勿再做）

- memcpy/memmove/memset Interceptor：agent "script has been destroyed"（crippled 限制）。
- ObjC 层 setValue:forHTTPHeaderField: 系列 hook：进程被杀（metasec 检测）。
- 期望库级 hook 抓签名 crypto：零事件（VM 内实现，不在库层）。
- 期望字符串 xref 定位生产者：合并字符串池无全串（"X-Gorgon" 不存在明文）。
- **快照闭包含代码页 = 毒**：Interceptor 是内联补丁，抓到的代码页是我方 tramp（`ldr x16,+8; br x16 → frida 跳板`），重放立刻假 reached_ret。代码页必须一律走文件（r-x 段 prot&4 判定），BFS 闭包须显式排除 r-x 页（`enumerateRanges('r--')` 是包含匹配，会混入 r-x）。首跑证据：`artifacts/replay_verdict_20261009_230915.json`。
- **重放内存模型三类实锤教训**：
  1. `enumerateRanges('r--'/'rw-')` 在魔改 runtime 对惰性堆页不可靠（onEnter 当下重建仍漏 0x103dba000 节点页）→ 弃用，改 `readByteArray` 试读探测+`enumerateRanges('r-x')` 仅排代码；`getRangeByAddress` 在该 runtime 逐页调用太慢（两次 300s 超时），Number 化纯 JS 扫描才是正解。
  2. 文件字节对 **__DATA/__BD_TEXT 内嵌指针是未 rebase 的**（实测表槽 file=0x26d23894=裸 vmaddr，runtime=base+vmaddr；脱轨 BR 精确落到 0x2607f4ec 这类裸地址）→ 内存模型必须**设备优先**（snap→devfetch→file 兜底），Interceptor 补丁点（核入口/invoke 各 16B）用 depatch 文件回填。
  3. devfetch 只能补**稳定页**（__DATA、VM 表）；per-request 堆/栈页 post-sign 即被复用（实测堆节点 {0x60e,5} 串数据致链表走飞），必须靠 enter 闭包抓全。

### R3（2026-10-09 23:22→10-10 00:14）重放深入 VM 腹地，脱轨链逐环钉死

- randlog tid 过滤后真值：**签名线程单次签名仅 9-10 条 libc 随机/时钟调用**（此前 552/1622 全是他线程污染）；②定性的精确随机源面就此钉死（`artifacts/replay_snap_20261010_001358.json` randlog）。
- 诊断工具链：`TK_SHIM_LIMIT`/`TK_PC_WATCH`（定点寄存器+x1 指向转储）/零页打点/`tk_replay_offline.py` 离线迭代器（无设备复跑 used 快照）。
- 脱轨演进（每环证据）：
  1. 链表走飞 `memmove(dst,0,0)` 风暴 @0x25fe4e0c：输入链表堆节点页未抓（BFS cap+范围表漏页）→ 试读探测修复。
  2. 裸 vmaddr 跳转（0x2607f4ec/0x14968/0x14008…）：__DATA 指针表走了文件 → 设备优先修复，dev 取页 10→84、file 47→5。
  3. 当前前沿：CFF 跳转数学生成垃圾目标 0x88f9014f 自旋（×19901）；零页读 0x1000/0x0/负地址 @0x260998d6-0x260999c2；该区域 BR 目标由 `[sp+0xb8]` 等栈槽 madd/mul 算出 → 疑似某栈槽/数据源与真机分歧，或 shim 返回值错误（NSClassFromString→0 待排）。
- 关键静态发现：核内 `0x3969E28`(__DATA) 是 CFF 处理函数指针表（槽=base+0x26d2xxxx 运行时值）；`blr x9/blr x15`+`sub sp,#0x96f` 类 CFF 调用序列；跳转目标由栈槽数值 madd/mul 现算 → 对输入数据精确性极敏感。
- 产物：`replay_snap/used/verdict_20261010_001358.json`（enter 2500 页/leave 800/randlog 10）。
- **下个缺口**：TK_MEM_WATCH 写监视 + PC_WATCH 钉 0x26099948 BR 链各输入栈槽的真机/重放分歧点；评估 NSClassFromString→0 是否改路径。

### R4（2026-10-10 00:29→00:59）reached_ret 打通 + Khronos 逐字节命中

- **strtol 是首个关键 shim**：核经 stub 调 libsystem_c `strtol(ptr,0,10)`（解析 '5256'→0x1488，版本号段）；DebugSymbol 对该地址失灵 → `TK_ADDR_SHIM`/持久表 `binary_analysis/manual_shims.json`（boot 内稳定）。补 strtol 后重放立刻 **reached_ret=True**（0.1s/317 shims）且 **X-Khronos ASCII 命中写出页**（`replay_verdict_20261010_002951`）。
- **输出链结构实证**：X8 槽={head,+8=sentinel,+0x10=count}；节点 {+8=next,+0x10=prev,+0x30=key cstr,+0x48=value cstr}。重放当时只产 2 节点（乱码 key→khronos、空→空）= 降级输出（unknown 外部返 0 所致）。
- 工具：`whatis`（导出表反查，修 NativePointer compare bug）、`TK_DUMP_WRITES`（写出页落盘）、`TK_PC_WATCH`/`TK_MEM_WATCH`、离线迭代器 `tk_replay_offline.py`。
- 设备侧事故：4000-5000 页闭包两次触发 "script has been destroyed"（JS 堆 40MB 累积/超长阻塞）→ **流式抓态**（BFS 每 32 页就地 hex 经 send 流出，JS 零累积；onEnter 就地 hex 保时间正确性——堆节点 invoke 返回即释放）。
- frida.TransportError ×2（会话退化）→ 按纪律转离线；静态路线：bind 表含 threaded opcode（0xd0，格式未文档化）+ dysym 间接表被剥 → 静态命名死路，改用调用点反汇编语义推断。

### R5（2026-10-10 00:59）模块级 let-run：执行深度质变，密文产物现身

- **let-run 整模块策略**（libsystem_platform=纯asm叶原语、libc++/abi=纯C++，离线无页回退打桩）：file 20→**0**、dev 84→150、zero→0；std::string 机器真跑后执行质变（tolower×82、shared_mutex、rand×2 走 randlog、objc pool 出现）。
- **密码已在重放中运行**：bump 堆产出两组确定性高熵块 **A(136B)×3 与 B(128B)×3**（H≈7.0，结构 {A,pad24,B} 交织 + 头结构 `c8048e26`）+ 16B 块 C（`5e90582641197dab0eb35301974301e3`）——Ladon(36B)/Argus(210B) 的内部密态/中间产物，证据 `artifacts/uc_writes_005924.json`。
- 新脱轨：CFF 查表跳 `0x2607dc20: ldr x0,[x0]; br x0` 后进块 B（x0=自址 0x2607ecc8）→ `br x0+8` 入垃圾块（x29 递增覆写循环→sp=0x7b→br 0x1000→x30=0 自旋）。字面量 0x2607ed70=0x1000 文件/设备一致 = 死代码，设备不走。
- 判定：脱轨在**密码运行之后、最终装配之前**；分歧根源是查表跳上游的某个状态值（疑 objc 相关降级：NSClassFromString→nil×2、objc_msgSend→nil×3 sel 不可读、poolPush/Pop→0）。
- **下个缺口**：设备端冷点参照迹——Interceptor 钉 0x25ff6360(blr x8)/0x2607dc20(查表)/0x2607ecc8(块B)/0x2607ed40(垃圾块) 四点，取设备真实路径与 x0 真值，与重放对出首个分歧。

### R6（2026-10-10 01:13→01:32）设备参照迹：块B=重放幻觉；设备中核内追踪三术全灭（登记死路）

- 参照迹（5 冷点，钩附着确认 armed_ok）：**设备永不在块B(0x2607ECC8)/垃圾块(0x2607ED40)**（nhits=0，签名正常出四件套）。块B跳转是重放侧 VM 程序在 teardown（派发#139）走出的幻觉路径；`artifacts/blockb_probe_20261010_013201.json`。
- 派发迹（TK_DISPLOG）：重放共 140 次 VM 派发，#123-139 为 teardown（节点求值器链：handler 读节点 {fn,args} 逐一调用）；randlog 锚点：重放 rand 消耗与设备前 6 条完全一致（gettimeofday×2、rand×2），设备还有 rand#7-9 未消费 → 分叉在 teardown 之前。
- **死路登记（勿再做）**：①CFF 中核 Interceptor 路点钩——tramp 破坏 x16/x17（CFF 全程用其做跳转暂存），2 次 access violation 实证；②主线程/GCD 线程跑 oracle——NativeCallback 在非 frida 线程不可用（"breakpoint triggered"×2）；RPC 线程是唯一 oracle 线程，HWBP 在其上异常不被 crippled runtime 处理 → **设备侧中核动态追踪整体不可行**。
- base 混淆乌龙澄清：mwatch 显示的 0x14B0C2CC8 = base+0x2607ECC8（块B址），是 VM 自身经 store handler(0x25ffbbf0) 写入节点的 continuation，非 shim 幽灵写。

### R7（2026-10-10 01:54→02:01）ObjC 真值桥全通；脱轨与此无关

- **msgSend/NSClassFromString 设备真值桥**（在线 rpc `objccall`/`nsclass`/`cstr`，含 tagged pointer 守卫与离线 truth_log 回放）：mainBundle → objectForInfoDictionaryKey: → UTF8String 全链真值返回（ tagged NSString 0xaf24... 正确透传）。
- 环境忠实度终态：**zero=0、mrs={}、svc={}、file=0**（dev 152+snap 25 全设备源）、randlog 顺序钉死。NSClassFromString('')→0 为设备一致行为。
- 脱轨原封不动（同一 teardown junk）→ ObjC 降级只是内容忠实问题，非脱轨因。

### R8（2026-10-10 02:30→03:10）A/B 密态块=base64 解码的输入 blob；密算在重放中未运行

- A/B 块写入 PC 钉死（0x26025710/0x26025734/0x26025744 逐字节）→ 反汇编为**标准 base64 解码器**（'=' 检查 0x3d、4×6→3 拼装、查表 x9）。A/B 是内嵌 348 字符 base64 解码出的**输入密钥料 blob**（~261B，argus 级大小），非密文输出。
- **读监视全零**：重放中没有任何指令读 A/B 区（0x220001000±0x600）→ **消费密钥料的密算在重放中根本未运行**；khronos 产出后 gorgon/ladon/argus 的生产链被整段跳过，空产出直接导致 teardown 走垃圾路径。脱轨=果，生产链跳过=因。
- free-list 分配器（malloc 复用语义）无效——非分配语义问题。
- 标准 b64 字母表唯一定位 vm 0x2804F40B（__LTC_DATA）→ 编码器 xref 是锁定生产链的下一静态支点。
- **下个缺口**：①b64 编码器 xref 扫描（模式匹配 ADRP+ADD）→ 编码器 VA → 查其在重放 PC 迹中是否执行 → 未执行则静态上溯其调用条件；②雪崩扰动检验重放路径是否真处理输入（翻 URL 字节看派发序是否变）。

### R8（2026-10-10 02:30→04:20）BLOCKER 登记与换路径：重放补全暂停，转 VM 程序静态反汇编

**换路径决策**：全程重放补全（子目标A）在环境 100% 钉死后仍收玫不出新证据，按纪律登记 blocker，主线切到**字节码级 VM 程序反汇编**（子目标B，纯离线，不依赖设备追踪）。重放不退场：它作为 opcode 语义神谕（单 handler 可在 unicorn 里跑通学语义）继续供役。

- **脱轨根因链（全证据）**：①重放 140 次 VM 派发全录（`artifacts/disp_005924.txt`），rand 锚点对齐：rand#5@派发#33后、rand#6@#120后、junk@#139后（`replay_pcs_005924.txt`）；②派发#121-139 全是节点求值器（handler 读节点{fn,args}逐一 blr），垃圾块 B 仅出现于 #139 的 fn=块B；③FINDVAL 追踪块B地址三写点：首产 0x25FFAAA0 = **VM 查表指令 `VMreg=table[sxth(bytecode_imm)]`**（表=__DATA 静态表 0x1269218a0，已忠实）；④字节码缓冲 x9=0x129922xxx（堆，抓态忠实，写监视证**非自修改**）已落盘 `artifacts/vm_bytecode_020110.json`；⑤雪崩（URL 25 页翻字节）派发序不变=重放路径对输入不敏感=生产链整段未跑。
- **已穷尽的环境假设（全部无关）**：let-run libc++/platform（对照实验 002951 能到 RET 而 005924 脱轨是快照差异非 let-run）、free-list 复用语义、memset_pattern16 补 shim、NSClassFromString/objc_msgSend 真值桥、NEON 语义（0x25ffbbf0 处 x10=两半 u32 之和核验正确）、MRS/SVC（零）、零页（零）。
- **残留事实**：重放生产链只产 khronos，gorgon/ladon/argus 未产；NSClassFromString 参数指针在重放中算成非字符串区（疑 VM 寄存器上游分歧，无设备参照不可继续顺藤摸瓜）；块B 在静态 __DATA 表中=VM 程序显式意图，设备不走只能是 VM 状态分歧 → **全 VM 差分没有设备 watchpoint/追踪不可闭合**（三术已证死：tramp 坏 x16/x17、HWBP 不上 RPC 线程、NativeCallback 不上 app 线程）。
- **子目标B 已备料**：VM 派发环 0x25ff61f8-0x25ff6364；字节码 PC=x9、取指 `ldr w10,[x9,#4]!`；VM 寄存器文件 x21；已解码三类 op：store（`str VMreg,[base+sxth_half]`）、table-lookup（`VMreg=table[sxth(imm)]`，0x25ffaa60 族）、next-op 读取；NEON 归约参与偏移计算；teardown 节点求值器族（0x2607dbb4/0x2607dbd8/0x2607dc04/0x2607dc20 结构=节点{fn,arg0,arg1,+0x10,+0x18,+0x20}）。
- **下个缺口**：解码 opcode 编码（从 140 步派发迹+x9 字节码对拍）→ 字节码反汇编器 → 定位 gorgon/ladon/argus 生产 ops 与其输入 → 静态抽算法。第一步：用派发迹里每个 handler 执行时的 x9 值对齐出 op 边界与 opcode 字段。

### R9（2026-10-10 04:55→05:20）★opcode 编码全解：VM 指令流已可机器转储

- **派发环结构全解码**（0x25ff61f8-0x25ff6364）：`op&0x3f` 为 opcode（6bit）；`[x20+0x740]` 为 handler 表；两类迭代分流——`cmp x2/x4` 命中走 **VM 级 CALL**（blr x8 @0x25ff6360，140 次），否则 `ldr w8,[op]` 查表走 **handler br**（0x25ff6340，136 次）。指令 = **44B 定长 bundle（11×4B）**：word0=opcode+字段，后 10 字由 handler 以 `ldr w10,[x9,#4]!` 顺读；opword 位域布局 = [5:0]opcode + 5×5bit 寄存器字段（ubfx 0xc/0x11/0x16/0x1b 位移族）。
- **opcode↔handler 一致性 11/11 全中**（取指 0x25ff62c4 与跳转 0x25ff6340 配对，x8 流对拍）：
  | op | handler | ×n | | op | handler | ×n |
  |---|---|---|---|---|---|
  | 0x02 | 0x25ffb1bc | 16 | | 0x17 | 0x25ff97ac | 13 |
  | 0x04 | 0x25ffc7d4 | 1 | | 0x20 | 0x25ff90a8 | 4 |
  | 0x16 | 0x25ff9274 | 1 | | 0x21 | 0x25ff9640 | 3 |
  | 0x22 | 0x25ff3fa0 | 7 | | 0x23 | 0x25ff8e7c | 30 |
  | 0x2a | 0x25ffb35c | 8 | | 0x36 | 0x25ffaa00 | 51 |
  | 0x39 | 0x25ffbb44 | 2 | | | | |
- **产物**：`artifacts/vm_opstream_020110.json`（136 条执行序：addr/opcode/handler/11 字操作数全录）；`opfetch2_020110.txt`。字节码跨 0x12991c000-0x129929000 多缓冲。
- **下个缺口**：反汇编 11 个 handler（0x25ff3fa0/0x25ff8e7c/0x25ffaa00/0x25ffb1bc/0x25ffb35c/0x25ff90a8/0x25ff9274/0x25ff9640/0x25ff97ac/0x25ffbb44/0x25ffc7d4）→ 每 opcode 操作数字段语义 → opstream 翻译成程序 → 定位四件套生产与密算 ops。

### R10（2026-10-10 05:30→06:00）★VM ISA 语义表（11 opcode 全解）与完整指令流捕获设计

- **VM 架构定案**：可变长（每 op 4B 一字，流式）；**handler 尾部分布式派发**（`ldr w10,[x9,#4]!; and #0x3f; [x20+0x740]+op*8; br`）——无中心循环，op 地址连续 +4，遇分支则跳；VM 寄存器文件 32×8B 在 x21；VM-PC 在 [x19]；每 op 字 = [5:0]opcode + 5×5bit 寄存器/立即数字段（位域编码因 handler 异）。
- **11 执行 opcode 语义（handler 反汇编钉死）**：
  | op | handler | 语义 | ×n |
  |---|---|---|---|
  | 0x36 | 0x25ffaa00 | `Rd = mem64[Ra + sxth(imm)]` LOAD64 | 51 |
  | 0x23 | 0x25ff8e7c | `Rd = Ra + sxth(imm)` ADDimm | 30 |
  | 0x02 | 0x25ffb1bc | `Rd = sext32(mem32[Ra + sxth(imm)])` LOAD32sx | 16 |
  | 0x2a | 0x25ffb35c | `Rd = mem8[Ra + sxth(imm)]` LOAD8 | 8 |
  | 0x22 | 0x25ff3fa0 | meta：bits[11:6] 二级表派发；常态 `Rd = Ra << shift` SHL | 7 |
  | 0x17 | 0x25ff97ac | `Rd = Ra | imm`（NEON 表取位域）ORimm | 13 |
  | 0x39 | 0x25ffbb44 | `mem64[Ra + sxth(imm)] = Rs` STORE64 | 2 |
  | 0x04 | 0x25ffc7d4 | `mem32[Ra + sxth(imm)] = Rs[0:32]` STORE32 | 1 |
  | 0x20 | 0x25ff90a8 | NEON imm ALU 族 | 4 |
  | 0x21 | 0x25ff9640 | ALU imm 族 | 3 |
  | 0x16 | 0x25ff9274 | LOAD/STORE 变体族 | 1 |
- VM 实质 = **装载/ALU 字节码驱动 VM 级 CALL**（blr 路 140 次→节点求值器/CFF 函数），密算在被调 CFF 函数内。
- 坑：早前「44B 定长 bundle」判读错误（那是两次 br-fetch 间 11 个 4B op 的间距）；指令流 136 条只是 br 路子集，全量需在 11 个 handler 入口统一取 [x19]。
- **下个缺口**：引擎加 TK_OPTRACE（11 handler 入口钩 [x19] 取 op 地址+统一序号与 blr 路合并）→ 全量执行程序清单 → 定位密算调用节点与四件套生产链。

### R11（2026-10-10 06:05→06:25）★全量执行程序迹 2418 条已机翻：VM 程序首次完整可读

- **TK_OPTRACE**（11 handler 入口统一取 `[x19]` op 指针 + blr 路 CALL 统一序号）→ `artifacts/optrace_020110.txt` **2418 条执行序**（br 路 op + blr 路 CALL 全时序）。程序结构实证：prologue（R29 帧分配、R31/R30/R23-R16 保存）、上下文装载（R6=核参数结构 [+0..+0x38]、R4）、CALL 级联（0x260a6xxx/0x260d6xxx 节点求值器）。
- **`scripts/tk_vm_disasm.py`**（执行程序反汇编器）：按 handler 位域公式精确解码 LOAD64/ADDimm/LOAD32sx/LOAD8 四族（含 sxth 偏移符号），其余族先标 raw+secop。
- 语义补强：STORE64 族（0x25ffbb44）写的是 VM 寄存器初值（降序偏移）、SHL/meta 的 secop 字段（bits[11:6] 二级派发，0xd/0x10/0x11 观察值=移动族）。
- **下个缺口**：①补 SHL-meta secop 与 NEON imm 精确解码；②程序流分析：定位 b64 解码调用、rand 消费点、四件套生产段与密算 callee；③同 ISA 静态反汇编字节码缓冲全量（含重放未走的生产分支），对照设备 rand#7-9 应处的程序点。

### R12（2026-10-10 06:40→07:30）控制流 op 族钉案；NSClass 对象直传获真类，脱轨依旧

- **控制流 = op 0x22（SHL/meta）secop 族**（bits[11:6] 二级表，表槽 `[0x3968748]`）：`0xfe400422`=**CALL**（每个 VM 级调用前的定式 op，blr 路 140 次全由其触发）、`0x7c000a2`=**BRANCH**（顺/逆跳转：+0x43f4 大前跳=区域级跳过、-0x550 回跳=循环）、其余 secop=移动/条件族。程序中的跳变全部由此族解释。
- **VM 调用节点 fn 全录**（TK_DISPLOG 增强读 node{fn,arg0,arg1}）：140 调用 = **纯字符串机器**（0x25fe4f30 串析构×11、0x25fe4e24 串ref构造×10、_platform_memmove×7、0x25fe4d34/0x25fe5118/0x25fe49d8…），**无任何密算调用**——降级路径实证（密算从未被调）。
- **NSClassFromString 真相**：真实签名是 `NSClassFromString(NSString*)`——此前按 cstring 读参是桥实现错误；改对象直传（`nsclassobj` rpc）后重放得**真类 0x126024798**（__DATA 类对象，两次一致）。但脱轨原样 → **NSClass nil 也非分叉因**。
- 已穷尽环境假设总账（全部证无关）：内存模型、randlog、strtol、let-run、objc 真值链、free-list、memset_pattern16、NEON、MRS/SVC、NSClass 真类。
- **结论性判断**：脱轨非环境问题，是 VM 程序某条件分支对寄存器值的判断与设备分歧；该条件源须在**程序级 def-use 链**上追（离线可达），不再盲试环境。
- **下个缺口**：对程序迹做 def-use 分析：锁定各 BRANCH op（0x7c000a2 族）的条件寄存器 → 其生产 op 链 → 哪个条件依赖了降级值（空串/nil/错误对象）→ 该条件在设备侧应为真的证据/修法。同时静态反汇编字节码缓冲未执行分支定位密算调用点。

### R13（2026-10-10 07:40→08:35）★字节码全域在手：跳过区=密算路径，VM-in-Python 终局开启

- **字节码缓冲抓全终获成功**：前两次失败（入口 [x19]=陈货栈值、onLeave x19=调用者保存值皆非 VM-PC 单元）后，改**引擎 op 钩首次命中即批量 devfetch op 邻域 ±48 页** → `replay_used_20261010_032325.json` 含全部 2185 个执行 op 页 + 程序区 49 页（`vm_bytecode_full_032325.json`，0x12a1f5000-0x12a225000，头段为运行时生成的 b64 码表区）。
- **跳过区定量**：新 run op 迹 2418 条/2185 唯一 op 地址全覆盖；缓冲区总 ~10K op 中未执行连续段：**0x12a1fa70c-0x12a1fe0fc（3709 ops）+ 0x12a1fe420-0x12a2026fc（4280 ops）+ 0x12a204878-0x12a206fcc（2518 ops）**，另有数百 op 小区。跳过区 opcode 分布与执行路径同族（0x22 最多 + 0x39/0x36/0x23）= **真程序分支（密算/生产），非数据**。
- **teardown 起点定位**：首个 teardown CALL(0x2607dcec) 在 op 迹 idx 2096（前序为 0x25ff3fa0 控制族 + REGS 全录）——分叉分支在其上游。
- **NSClassFromString 对象直传后再证**：得真类（__DATA 类对象）但脱轨依旧；NSClass 非分叉因（登记）。
- **下个缺口（终局路径）**：**Python VM 解释器**——按已解码 ISA 实现 opcode 语义+VM 寄存器文件+快照内存+0x22-CALL 机制，用 optrace_regs（每个 0x22 op 的 32 寄存器全录）逐 op 校验语义正确性；验证后于分叉分支 FORK 探密算路径（设备 rand#7-9 消费点），静态抽 Ladon/Argus 生产链。

### R14（2026-10-10 08:40→09:00）Python VM 解释器首版跑通全程：校验基线确立

- **`scripts/tk_vm_interp.py`**：内存模型（快照页+写扩散）、32 寄存器、已实现 LOAD64/ADD/LOAD32sx/LOAD8/STORE64/STORE32/ORimm 七族语义，在每个 0x22-CTL 检查点与真值 32 寄存器全比对。全程 2418 条跑通：**654 检查点中 205 个区间全寄存器精确一致**，证明 ISA 主干与解释器架构正确。
- 失配分布即调试地图：CTL 效应 164（0x22 自身副作用+CALL 回写待建模）、STORE64 imm 112、LOAD64 90、ADD 43、其余零星 → 位域/NEON 表译码需按隔离区间精修。
- **下个缺口**：用「检查点夹单 op」隔离区间做**约束求解**（输入寄存器+op word+输出寄存器直接解出 imm/字段真值）→ 修齐位域译码 → 分叉探密算路径。

### R15（2026-10-10 09:05→09:25）位域译码双证锚定：LOAD64/ADD 公式精确命中 handler 活值

- **校验法升级**（弃统计约束求解，改**handler 关键点活值直读**）：TK_PC_WATCH 钉 handler 解码指令后的寄存器现场，与我方位域公式逐项对拍：
  - **LOAD64(0x36)**：op@0x12a1fe140，watch@0x25ffaa98 给出 dest=R2、offset=0x18、base_idx=6、VMreg[6]=0x1271fd8a0；公式 `base=((w>>0x1b)&0x10)|((w>>7)&0xF)`、`dest=((w>>2)&0x10)|((w>>0x16)&0xF)`、`imm=sxth(((w>>0x15)&0x3e0)|((w>>0x10)&0x1f)|((w>>1)&0x7c00)|((w>>6)&0x8000))` 得 (6,2,0x18) **全中**。
  - **ADD(0x23)**：三个 op 样本（0x12a1fe17c/0x12a1fe184/0x12a1fe198），watch@0x25ff8ec4 的 dest/imm 与公式 `(base=((w>>0x1b)&0x10)|((w>>0xc)&0xF), dest=((w>>7)&0x10)|((w>>0x11)&0xF), imm=sxth(((w>>0x10)&0x3e0)|((w>>0x1a)&0x1f)|(((w>>6)&0x1f)<<0xa)|((w>>1)&0x8000))` **三连全中**（dest 3/3/5、imm 0x18/0x90/0x140）。
- 隔离区间统计求解产出 `tk_vm_fieldsolve.py`（可行但噪声大：CTL op 在检查点dump后仍改寄存器致区间非纯）——该发现本身解释了解释器失配主源（**CTL 效应+CALL 效应未建模**，非字段译码错）。
- **下个缺口**：同法锚 STORE64/STORE32/ORimm/SHL-meta secop 的译码与效应 → 解释器补 CTL/CALL 效应模型 → 全过校验后分叉探密算路径。

### R16（2026-10-10 09:30→10:00）imm 公式族锚定 + CALL 效应=仅 R31 + 跳过区=未调用子程序

- **STORE64(0x39) imm 公式 10/10 精确锚定**：`imm=sxth((w>>26)&0x1f|(w>>6)&0x3e0|(w>>11)&0x7c00|(w>>1)&0x8000)`（NEON 表 0x48b7160=[-26,-6,-11,-1]、掩码 [0x1f,0x3e0,0x7c00,0x8000] 推出，对 10 组 (op word→真偏移) 全中）。
- STORE32(0x04)：`imm=sxth((w>>16)&0x1f|(w>>1)&0x3e0|(w>>11)&0x7c00|(w<<4)&0x8000)`（表 0x48b7190/1a0）；ORimm(0x17)：`imm=(w>>16)&0x1f|(w>>21)&0x3e0|(w>>1)&0x7c00|(w<<9)&0x8000`（表 0x48b7210/220）。
- **CALL 效应实证**：纯 CALL 区间 7/7 只改 **R31**（返回值寄存器），其余 VM 寄存器全保留 → CALL 模型=R31=UNK。
- 解释器（+CALL 模型）校验升至 **227/654 检查点全寄存器精确一致**；残留失配主源：CTL(0x22) 自身效应未建模 + 被调函数写内存引起的后续 LOAD 偏差（校验性质所限，不影响状态贴真——每 0x22 检查点已重同步）。
- **跳过区定性修正**：0x12a1fa70c/0x12a1fe420/0x12a204878 三大段**不是被分支跳过的直线代码，而是未被调用的 VM 子程序体**（密算子程序！）；执行路径经 0x22-CALL 选择子程序，降级路径只调字符串子程序，密算子程序未被调 → 「分叉」实为**子程序选择分支**（call-site 级）。
- **下个缺口**：静态反汇编密算子程序区（0x12a1fa70c-0x12a1fe0fc、0x12a1fe420-0x12a2026fc、0x12a204878-0x12a206fcc）识别密算函数与输入输出结构；定位子程序选择分支的条件源。

### R17（2026-10-10 10:05→10:20）★密钥料 blob 静态提取成功；密算子程序可读

- **密钥/密态 blob 永久提取**：快照中定位 347 字符 base64 源串（设备堆 0x121585980），解码 260B **同时含 A 块(33e0175f…)与 B 块(c44f9f81…)**（重放中产出的两组密态块即其解码形态）；**源串静态内嵌于文件 `__LTC_DATA vm 0x28182ADF`**（file 0x1dfaaadf）——密钥料从此可离线永久使用，证据 `vm_bytecode_full_032325.json` + 本条。
- **密算子程序（区A）结构初读**：thunk 构建（`mem64[R29+k]=R17` 节点族）、配置表装载（`R1=R20|0x57e8/0x57f0/0x57d0/0x57b8` 指针构造 + `mem64[R1]` 读表）、5 个 VM-CALL、计数循环（`R17+=1; R20+=8`）——框架已可程序化通读。
- **下个缺口**：区 A/B/C 全量反汇编成程序（tk_vm_disasm 补 buffer 模式）→ 识别密算轮/密钥排程/明文装配结构 → 抽算法；并定位子程序选择分支条件源。

### R17b（2026-10-10 10:20→10:30）密算子程序全量反汇编落盘

- **三大子程序已翻译成可读清单**（已锚定 ISA 公式）：
  - `artifacts/vm_subroutine_A_disasm.txt`（3708 ops，thunk 构建+配置表装载+循环）
  - `artifacts/vm_subroutine_B_disasm.txt`（4279 ops，0x2d0 帧大函数：R6 上下文 16 字段装载、R22|0x7e08-0x7e30 配置表、CALL 链）
  - `artifacts/vm_subroutine_C_disasm.txt`（2517 ops）
- 另：`vm_subroutine` 选择分支=0x22-CALL secop 族；密算路径所耗 rand#7-9 就在子程序体内。
- **下个缺口**：通读三清单识别密算轮/密钥排程/明文装配 → 抽算法骨架；把 260B blob 的解码形态与消费点对上；子程序选择分支条件建模。

### R18（2026-10-10 10:35→10:45）★blob 结构钉死：B(128B)+A(132B) 双密态块，已永久存档

- 260B blob 精确布局：`dec[0:128]`=B 块（c44f9f81…，128B）、`dec[128:260]`=A 块（33e0175f…+尾 `32482920`，132B）——与重放内存转储逐字节吻合（重放里 A 的 136B 是 132B+零填充）。非 256 字节置换（160 唯一值）→ 非 XG 状态表；为密算**密钥/密态料**。
- 已存档：`binary_analysis/keyblob_260b.bin`（原始 260B）+ `keyblob_260b.json`（来源/布局元数据）。源串静态于 `__LTC_DATA vm 0x28182ADF`。
- **下个缺口**：子程序反汇编中定位消费该 blob 的密算轮（LOAD 序列/轮结构）→ 算法骨架；子程序选择分支条件源。

### R18（2026-10-10 10:50→11:15）★handler 全 64 表项到手；op00=RETURN；ALU 族现形

- **handler 表钉死**：堆表 `0x1271F0BD8`、slide=0x9A189、11 已知项全部验证 OK，全 64 项落盘 `binary_analysis/vm_handler_table.json`。dispatch 取项机制全通（`[x20+0x740]` 表指针 + deobf + op*8 → entry - slide）。
- **op00(0x25ffcdbc)=函数 RETURN**（恢复寄存器+ret）→ 「跳过区」实为**子程序集合**（每个 VM 子程序以 RETURN 收尾），执行路径经 0x22-CALL 进入。区 A/B/C 共 ~30 个子程序边界可依此切分。
- **ALU 族 handler 现形**：op01(0x25ffa538)=NEON imm ALU（ushl 表 0x48b71d0/1e0 + 掩码 0x48b7170，combine 待读尾）；op29(0x25ff9f14)=位域 LOAD/STORE 变体；~50 个真实 handler 结构同族（位域抽取 + NEON 表 imm + combine 决定 AND/OR/XOR）。
- **下个缺口**：读全 ALU 族 combine 指令（AND/ORR/EOR 分类）→ 完成全 ISA 语义 → 解释器升级全 opcode → 执行密算子程序抽算法。

### R18b（2026-10-10 11:15→11:30）ALU 族语义现形：op01=位级 LOAD；全 ISA 语义基本完成

- **op01(0x25ffa538)=位级 LOAD**（`addr=(base+sxth)&~7; q=[addr]; q>>=(addr&7)*8; mask` —— 非对齐位域读取，密算位操作特征）。
- op35(0x25ff99f0)/op37(0x25ffa118)=ALU imm 变体（NEON 表 0x48b7240/250/260 自定义掩码、位域 imm 构造）；族内统一「位域抽取+NEON 表 imm+combine」三段式，combine 决定 AND/OR/XOR。
- 至此 **64 项 handler 全部定位**（`vm_handler_table.json`）且主族语义通读：LOAD64/LOAD32sx/LOAD8/位级LOAD、STORE64/STORE32、ADD/OR/SHL/MOV、CALL/BRANCH/RETURN、ALU-imm 族。
- **下个缺口**：把三份子程序反汇编按全 ISA 重翻成程序（含子程序边界 RETURN 切分）→ 识别密算主循环与密钥排程 → 抽算法骨架；解释器补全 opcode 后跑密算子程序实证。

### R19（2026-10-10 11:35→11:50）子程序边界切分完成：密算主函数锁定

- **RETURN(op00) 边界切分**：区 A=405、区 B=396、区 C=3 个子程序。绝大多数为 ~9 op 的 thunk 桩；**大函数即密算/装配主力**：
  - **0x12A200C80（区B，~1720 ops，帧 0x3e0，R6 上下文 16 字段装载）= 主函数**（紧前的 0x12a200c00 小函数=字节扫描循环）。
  - 区C 三个连续大函数（0x12a205bc0 1284 ops / 0x12a204878 782 ops / 0x12a2054b0 452 ops）；区A 四个（716/522/507/467 ops）。
- 主函数 I/O 面已现：R6=核上下文结构（[+0x0..+0x78] 16 qword），R4/R5 参数表；与执行主函数同构（同一 ctx）。
- **下个缺口**：Python 解释器补全 opcode 后**直接执行 0x12A200C80**（以 REGS 检查点态+快照内存启动）观察其读写/CALL/输出 → 算法骨架实证；并定位其 call-site 的上游输入装配。

### R20（2026-10-10 12:00→12:35）★let-run 突破：密算全程跑通，argus 族产出物在手

- **66/s shim 循环瓶颈定性**：emu_start 每外部往返成本；破法 = **叶原语 let-run**（libsystem_platform 的 memmove/memset/strlen/memcmp 等原生执行，砍掉往返）；libsystem_malloc 不可 let-run（_simple_salloc 风暴，回退 bump shim）。
- **劫持+let-run 双阶段 reached_ret=True**（`replay_verdict_20261010_061324.json`）：**randlog 9/9 全消费且顺序一致**（rand_calls 实证 rand#5-9 在密算路径消费）、shims 仅 507（原 30000 风暴）、1.8s/0.3s 全程。mrs 仅 15 次、unknown 只剩 poolPush/Pop/__v2printf。
- **密算产出物实得**：写出区含 **argus 族 ~270B 高熵 payload**（头 `…f3000000 09000000` + 密文 `9fa93daf947cba49…`，`uc_writes_hijack_online.json`），结构对（头+payload），**内容暂不命中**（blr#2 降级态输入所致，非算法问题）。
- **下个缺口（输入映射）**：0x12A200C80 的输入面钉死——它读 R6(ctx 16 字段，输入侧，正确) / R4/R5(参数，正确) / 260B blob(静态) / rand(钉死) / khronos(已算) / **VM 寄存器态（密算路径上游产物，blr#2 处为降级值=唯一偏差源）**。两条路：①静态通读该函数输入寄存器消费点；②把劫持点从 blr#2 前移到**生产链分叉处**（khronos 产出后、gorgon 生产前），让上游态自举正确。

### R21（2026-10-10 12:35→12:50）密算输入面钉死：URL/ctx/blob/rand 皆正，偏差在上游打包态

- 密算函数入口 VM 寄存器实证（`hijack_trace2.txt`）：R3=0x1f6784c00=**URL 对象**（与 mainBundle 链同一 self）、R5/R6=__DATA ctx、R12=malloc、R26=libc++ mutex、R21=0x1fe00000153、R22=0x129000001f1（(高32<<32|低32) 打包长度/数值字段=上游产物）。
- 产出物结构已确认 argus 族（~270B 头+密文 payload）；不命中设备的唯一变量=上游计算态（R21/R22 族及其依赖），算法本身已被重放真跑（rand#5-9 依序消费、reached_ret）。
- **下个缺口**：对 R21/R22 做 def-use 反查（解释器跟 hijack 执行流，找写它们的 op 与其输入）→ 判定可独立计算项；或做雪崩映射（翻 blob/rand 单字节看产出敏感度）定算法结构与正确输入集。

### R21b（2026-10-10 12:50→13:00）雪崩判定：0x12A200C80 非 blob 密算；产出=降级态依赖

- **blob 雪崩零变化**：翻 260B blob 源串首字节，劫持产出逐字节不变 → 该函数**不消费 blob**；产出 argus 族 payload 依赖降级 VM 态（blr#2≠blr#120 产出不同、rand 消耗 9/9 vs 8/9 不同）。
- 结论：劫持目标错——0x12A200C80 是 argus 族装配/中间计算，**真正消费 260B blob 的密算在另一子程序**。blob 在降级重放中确被解码（A/B 块实产），其消费点必在执行迹或密算区可达。
- **下个缺口**：在执行迹/密算区定位**解码调用点**（b64 解码 0x260256E0 族的调用 op/CALL）及其输出的下一个消费者（紧跟的 LOAD/CALL 链）→ 锁定真正 blob 密算子程序 VA，再劫持它验证 blob 雪崩敏感性与产出对拍。

### R21c（2026-10-10 13:00→13:40）★密算核定位并钉死结构：LTC 定制 ARX 密码，算法可纯静态抽取

- **密算核 VA = `0x260D5D68` 族**（blob 经 b64 解码于 0x26025574 → 0x26046000 装配（`blr x23` 分配器 w0=0x10、`blr x5` 断言）→ 解态串 0x220000aa4 → **0x260D5D70 起逐 4 字节读+rev 字节序换序**）。
- **算法骨架全现形**（`0x260d5d20-0x260d6048`）：
  1. `memset_pattern16(sp+8, const 0x48b7390, 0xc0)` = 192B 常量块；
  2. 从 x20（解码 blob）载 16 字（64B）`rev` 换序 → sp+0x208；
  3. **密钥排程**：16 字→68 字（`w[i]=w[i]^w[i+7]^ror(w[i+13],17); t=w[i+3]^ror(w[i+10],25)^ror(w[i],9)^ror(w[i],17); w[i+16]=t^w[i]`），再折叠成 **256B 状态**（sp+0x108）；
  4. **ARX 轮**：两循环（16+48 轮）F 函数（ror 0x14/0x19/0x20/0xd/0xf/0x17 + and/orr/bic 变体），轮输入 = 常量块(sp+8)+折叠态(sp+0x108)+排程(sp+0x208)；
  5. 末态 XOR 回 **x19[+8,+0x10,+0x18,+0x20] = 32B 持久态**。
- 性质：**纯静态 ARX（add-rotate-xor）密码**，输入=64B blob 密钥料 + x19 持久态（跨调用反馈）；可完全离线复刻。
- **下个缺口**：精确读全 64+48 轮与 x19 态初始化路径 → Python 复刻 `tk_ladon_pure.py` → oracle 对拍（≥3 组任意输入逐字节）。

### R22a（2026-10-10 13:40→14:05）密算签名与输入态钉死

- **密算函数签名**：`f(x19=state_ptr, x20=key_ptr)` @ `0x260D5C54`（帧 0x320+0x50）。输出 = 写回 x19[+8..+0x20] 的 32B 反馈态。
- **输入态实捕**（watch@0x260d5c54）：x19 与 x20 内容**同态**（态=密钥料自举；前 32B `b82dc67928c9669804a9bd55e5adaf6afc974e018ec91e7338cf5d80725c2433` 重复 ×2 + 后续料），x20=0x220000b10=解码缓冲。
- 多次调用观测（x1=0x16e0c71e8 栈 key / x1=0x220000b10 blob key）→ **流式迭代**（每调更新 x19 态产密钥流），与 argus 242B（≈多次调用+结构）/ladon 36B（≈单次+头）吻合。
- 192B「常量块」实为 `8a9d877a` 重复填充水印（memset_pattern16，非常量表），真输入=排程+折叠态（皆源于 key）。
- **下个缺口**：精确读全两轮函数（loop1/loop2 完整算子+输出映射）→ `tk_arx_pure.py` 复刻 → 用实捕 (x19,x20) 输入在 unicorn 跑函数取末态，与 Python 逐字节对拍收敛 → 再映射请求级初始化（blob+请求摘要→x19 初态）。

### R22b（2026-10-10 14:05→14:20）算法骨架完全钉死：定制 ARX（SHA 族 Maj/Ch + 定制排程/旋转）

- **完整结构**（`0x260d5c54` 起，f(x19=state,x20=key)）：
  - 态 = 10 字（40B）：s0..s9（s0/s1=输入/计数不参与回写，s2..s9 轮后 XOR 回写）。
  - 密钥排程：key 16 字(rev)→68 字（`w[i+16]=(w[i]^w[i+7]^ror(w[i+13],17)) ^ (w[i+3]^ror(w[i+10],25)^ror(w[i],9)^ror(w[i],17))`），再 **fold**：`folded[x]=sched[x]^sched[x+16]`（256B @sp+0x108）。
  - **轮 1（x2=0..15）**：`T1=ror(C1[x2],-x2)+ror(s2,20)+s6; T1=ror(T1,25)^s2; T2=(s4^s3^s2)+s5+folded[x2]+T1; T3=(s7^s6^s8)+s9+sched[x2]+T1; s'=sig1(T3)`。
  - **轮 2（x2=16..63）**：SHA 族布尔——`Maj(s2,s3,s4)=(s2&s4)|(s2&s3)|(s4&s3)`、`Ch=(s9&~s7)|(s6&s7)`、Σ=ror13^ror15^ror23 变体；同 folded/sched 进料。
  - 回写：`s2..s9 ^= 轮出`（x19[+8..+0x27]）。
- 定制点：排程旋转（17/25/9/17）与轮旋转（20/25、13/15/23）均非标，排程=定制 68 字展开+256B 折叠。
- **下个缺口**：`tk_arx_pure.py` 复刻（含排程/fold/两轮）→ 函数级对拍：unicorn 从 0x260d5c54 以实捕 (x19=b82dc679…, x20=blob) 跑至 ret 取末态，Python 逐字节对齐 → 收敛后映射请求级初态装配。

### R22c（2026-10-10 06:59→07:35）★★CFF 穿线全破解 + harness 三修复 + 真值捕获（里程碑 16/16/48 全中）

- **CFF 穿线语义**（对 `0x260d5c54` 函数）：接续器 `0x260d733c` = `mov x5,x30; add x5,x5,x0; mov x30,x5; ret`（x30=blr返回+w0 选下一块）；块内 `stp/adr x8,#next/mov x30,x8/ret` 缝合；`br x29` 等=永不执行死代码。**全函数无任何数据依赖派发**（仅 1 个外部调用 + canary）。
- **静态线程追踪器** `scripts/tk_cff_trace.py`（符号跟踪 x30/x0/w11，回边只注不展）→ 完整去平坦化清单 `artifacts/cff_thread_260d5c54.txt`（267 行，终态干净 EXIT/LR）。
- **纠正 R22b 两处笔记错误**（以清单为准）：①排程 `w[i+16]=t^(w[i+10]^ror(w[i+3],25)^ror(t,9)^ror(t,17))`，ror9/ror17 作用于 **t**（=w[i]^w[i+7]^ror(w[i+13],17)）非 w[i]；②fold 是 NEON 16B 步进 **`folded[j]=sched[j]^sched[j+4]`**（j=0..63，256B）非 ^[j+16]。
- **常量体系钉死**：C[0..15]=`0x79cc4519`（loop1 手写 64B 水印，非 memset_pattern16）；C[16..63]=memcpy 192B 来自 **`__DATA base+0x48b7390` 运行时值（文件内全零！）**，已落盘 `binary_analysis/arx_const_table.bin` + `artifacts/arx_const_table.json`（首 4 字=8a9d877a 水印，w8-11 有小整数值 0x1f7/0x5/0xa/0x1f8，跨会话稳定性待核）。
- **harness 三修复**（`tk_arx_validate.py`）：①BASE 硬编码 0x125994000 ≠ 快照 base 0x122898000 → 数据页全丢；②memcpy 懒绑定 stub（0x274f9ec0→GOT 0x17e9178）改 UC_HOOK_CODE 内联拷贝；③**脱轨根因**=`on_unmapped` 里 `file_page(address-BASE)` 未对齐页（file_page 不内部对齐 → 0x260d7000 页错位 0x33c → 接续器取指垃圾 →  sprintf 腹地 ret-to-0）。
- **★真值捕获 `artifacts/arx_truth.json`**：里程碑 entry/thread1/loop1×16/pre_memcpy/memcpy/state_load/round1×16/round2×48/writeback/epilogue 全中，与静态清单逐点互证。输入 STATE40=`b82dc679…db771011`、KEY96 → 末态 x19[+8..+0x27]=`93642ae81201cab4 e4352b5da412f82d a0cc311d67f212be 4a00fe0f91c46a9c`（LE 四字），s0/s1(+0..+7) 不回写验证。
- **下个缺口**：`tk_arx_pure.py` 纯 Python 复刻（微寄存器机按清单语义执行排程/fold/两轮/回写，~30 助记夫子集）→ 对 arx_truth 逐字节验收 → 多次调用流式语义 + 请求级初态映射。

### R23（2026-10-10 07:38→07:50）★★密算核纯算化达成：tk_arx_pure.py 三组向量逐字节验收（含 2 组随机）

- **纯算实现 `scripts/tk_arx_pure.py`**（零 unicorn 依赖）：微寄存器机直接执行去平坦化清单 `cff_thread_260d5c54.txt` 指令流（~30 助记夫子集：stp/ldp(q)/str/ldr(w/x/q)、mov/movk/adr(p)/add/sub/eor/orr/and/bic（含 ror 源）、ror（寄存器/立即数、宽度感知）、neg/rev/cmp、NEON eor v.16b（q/v 归一）、寻址 [Xn]/[±#imm](!)/[,#imm]/[Xm,lsl#s]）；接续器 4 条指令内联；memcpy stub 内联；canary 自洽打桩。`arx_compute(state40, key96) → 40B` 即密算核纯函数。
- **验收 3/3 逐字节**：①捕获向量（STATE40=b82dc679…/KEY96）= arx_truth.json ✓；②③随机向量 ×2（env TK_STATE/TK_KEY 注参，unicorn harness 同参跑真值 arx_truth_r1/r2.json）均 BYTE-EXACT ✓。非偶然吻合，算法、常量表（arx_const_table.bin）、排程/fold/两轮/回写语义全部钉死。
- **关键认知**：纯算代码每行可溯源到清单指令地址，无手工公式转录环节 → 免疫 R22b 笔记那类转录错误；后续结构化改写（可读版）须对本版对拍。
- **下个缺口（R24）**：流式语义——单次签名内密算核被多次调用、x19 态跨调用反馈（R22a 观测 x1=栈key/blob key 两类）；用全量重放（tk_replay_offline.py + TK_PC_WATCH@0x260d5c54/0x260d604c）抓**每次调用的 (state,key)→out 序列**，对纯算逐调用验收；同时定位首个调用的 x19 初态 40B 由谁现算（请求级初始化映射：URL/khronos/rand钉死/blob → 初态）。

### R24（2026-10-10 08:07→08:55）★★★流式模型钉死 + 重放降级根因破解（memcpy stub 静默中和）+ 重放修复为离线真机（4/4 逐字节）

- **重放降级根因**（解释 R21 时代「密算输入态降级」全部观测）：密算核 `bl 0x274f9ec0`（memcpy 懒绑定 stub → GOT 0x17e9178 → 0x1dc6f9820）在重放中**既不 let-run 也不进 do_shim**（externals 无 memcpy；dst mwatch 零写；src mrwatch 零读——源页只有 sprintf 族 0x260d74cc 读 0x3a0/0x3a8）→ **C 常量表拷贝丢失**，核用栈垃圾当 C[16..63] → 输出降级。三证闭环：①exit dump ≠ unicorn 同输入输出；②dst 区无 memcpy 写；③零表复算也不吻合（是垃圾非零）。
- **引擎修复 `TK_FIX_STUBS=1`**：UC_HOOK_CODE @0x274f9ec0 内联拷贝（API 写对 UC 钩不可见——mwatch 静默之谜即此，曾误导排查方向）。
- **★修复后重放=真机**：4/4 调用与 tk_arx_pure 逐字节一致（`artifacts/arx_stream_calls2.json`）→ 重放恢复为**离线 oracle**，rand 9/9、reached_ret。
- **流式模型钉死**（结构真、数值真）：单次签名密算核 **4 次调用**，同一 IV=`6f168073b9b21449…`（VM 包装 0x25ffb794/0x25ffb9e4 写入，**不在 blob 中**→上游现算）：
  1. H1 = C(IV, blk("aid=1233&count=10"‖0x80‖0…))（查询串块，s0/s1=0x40）
  2. H2 = C(IV, blk(00×16‖0x80‖0…))（零块，0x40）
  3. H3a = C(IV, blk(blob32‖…))（0x44）→ H3 = C(H3a, blk(725c2433‖0x80‖0…))（0x80，**链式**：H3a 尾 32B→call4 输入尾）
  - 填充=消息‖0x80‖零至 64B，**无长度尾**；s0/s1=调用方记账（0x11→0x38→0x40 序列实证），**不进入压缩**（s0/s1 不被核读取，透传）。
  - H1=`d3d16b52…`、H2=`29cdecc9…`、H3=`113abd5e…`（32B 链值，s2..s9）。
- **关键工具变更**：`tk_unicorn_replay.py` 增 TK_FIX_STUBS + watch 多 reg dump；`tk_arx_validate.py`/`tk_arx_pure.py` 增 TK_STATE/TK_KEY/TK_TRUTH_OUT/TK_CONST_ZERO 注参。
- **下个缺口（R25）**：①IV `6f168073…` 上游现算链（def-use：0x25ffb794 写手的输入 → blob/请求/rand 哪项）；②H1/H2/H3 → ladon(36B)/argus 帧装配点（消费者 op）；③对设备 oracle ≥3 组任意输入终验。

### R25（2026-10-10 08:38→09:10）帧结构破译 + 随机源②证据钉死 + IV 溯源至 VM 现算（disp#11 前）

- **随机源②结构证据（硬钉）**：randlog 5×rand 中 **#2（0x111077db）嵌进 M3、#4（0x2ef9118a）= X-Ladon 帧头 4B**；X-Khronos=1791584032 = gettimeofday sec（0x6ac96720）交叉验证 ✓。
- **X-Ladon(36B) 帧** = `rand#4(4B LE) ‖ hash32`；hash32（`20209e42…`）≠ 观测的 H1/H2/H3，与它们亦无简单 XOR 关系 → **存在更多压缩**（第二调用点 0x171 模式 @0x260DFDCC，R2 已记未涉）。
- **M3 = 三明治 KDF**：`blob32 ‖ rand#2(4B) ‖ blob32`（68B，两 block：call3 全 64B 无 pad + call4 `blob[28:32]‖0x80‖0…`）。
- **设备 watch-full 实捕调用**（state=blob32‖rand2‖0、key=blob32‖rand2‖blob32‖`00aa682a…`、输出 `93642ae8…`）= 另一种 KDF 调用形态（疑 0x171 模式路径的调用），与重放 4 调用互补。
- **argus 此捕获=75B**（非常量长度？），不含 H1/H2/H3/blob/IV 明文。
- **IV `6f168073…` 溯源**：快照全页不存在（非内存拷贝）→ **VM 运行时现算**；TK_FINDVAL 定诞生点=handler 存储 `0x25ff8ecc`（首写 VM cell 0x16e0c7090，后由 0x25ffb794/0x25ffb9e4 拷入态缓冲）；TK_DISPLOG 关联 **disp#11 前**（fn=0x25fe4aa8 包装前）→ IV 由 disp#0..#10 间的 VM ALU 微码算出（disp#9 fn=0x26063bf4(a1=0x80)、disp#10 fn=0x260d60dc(a0=blob解码缓冲 0x220000180, a1=…0x11=查询长) 为重度候选）。
- **真实请求钉死**：x2 实捕 URL=`…/aweme/v1/user/follower/list/?aid=1233&count=10` —— 重放 H1 输入即真实查询串 ✓（非测试注入）。
- **下个缺口（R26）**：VM op 级回溯 disp#0..#10（tk_vm_interp + opstream）求 **IV 公式**（blob/rand/查询 → IV）；并行线：重放第二调用点 0x171 模式（entry 0x260DFDCC）抓全部压缩调用 → ladon hash32 与 argus 75B 的完整装配链。

### R26（2026-10-10 09:08→09:55）ladon 截断钉到装配期 + NSClassFromString 证伪 + headers↔randlog 归属澄清 + 设备在线

- **重放产出全景**（TK_DUMP_WRITES 15 页）：堆 0x220000000 装配区实见 `X-Gorgon`(84042004…)、`X-Khronos`(1791584032 ✓)、`X-Ladon`、`X-Argus` 键值 + `X-BD-CLIS`/`X-BD-KMS-ENT-KEY` 头名 + `7694653513917302285`(设备/用户 ID 串)、`466012054`。
- **ladon 截断钉死**：重放 ladon=`ihH5Lg==`（3B=rand#4 前 3 字节 `8a11f9`），b64 写出点 pc=0x260d8158（字节拷贝环）**disp#1305**（装配晚期）；编码输入仅 3B → hash32 生产在重放中缺失（4 次压缩后再无调用；快照与写出页均无 `20209e42…`）。
- **NSClassFromString→0 证伪**：两次调用 lr=0x260c6aa8(disp#-1)/0x260c787c(disp#5)，强制非空（TK_NSCLASS_RET）后 ladon 仍 3B、仍 4 调用 → 良性（探测不存在类），非分叉因。类名 CFString(16B/9B) 数据页未捕。
- **headers↔randlog 归属澄清**：headers 的 ladon 头 4B=rand#4（LE `8a11f92e`）✓ 同一 randlog；但 headers 的 gorgon nonce(`40ad`) 不在 randlog 9 条中 → **gorgon 的 nonce 源在 inCore 窗口外**（gorgon 已由①纯算独立解决，nonce 是其输入参数）。结论：headers 四件套=本次 invocation 产物，ladon/argus 原料确实来自本 randlog。
- **设备核验 1/2 通过**：coreservd@27045 在线（TikTok 当前未运行，下轮 spawn 抓全调用序列）。
- **判定**：重放 4 调用（H1/H2/H3a/H3）= invocation 前段真实路径；ladon hash32/argus75B 的生产压缩在重放流中缺失（分叉点在 disp#11 后某处，疑长度/计数类 VM cell 降级），replay 考古性价比已低于设备直捕。
- **下个缺口（R27）**：spawn TikTok + 冷路径 watch@0x260d5c54/0x260d601c + randlog 全捕 → **设备真值全压缩序列**（含 ladon hash32/argus 的每次调用 (state,key)→out）→ 逐调用对纯算验收 → 装配链映射；并行：disp#9/10 VM op 回溯定 IV 公式。

### R27（2026-10-10 09:37→10:50）★★★★设备直捕 30 调用全序列 + 「memcpy」正名为 memset_pattern16 + 纯算 30/30 逐字节验收

- **设备直捕**（`hooks/tk_arx_capture.js` + `scripts/tk_arx_capture.py`，spawn+冷路径，app 存活）：单次签名密算核 **30 次调用**（inCore 四件套窗口内仅 4 次=call27-30；窗外 26 次=前序 invocations），randlog 9。产物 `artifacts/arx_device_calls_20261010_094134.json`、解析 `arx_device_parsed_20261010_094134.json`。X-Argus=**242B**（本捕获）。
- **★★重大正名（推翻 R22c/R24 的「memcpy」结论，R22a 观察平反）**：`bl 0x274f9ec0` 的 GOT 目标 `0x1dc6f9820` 反汇编实为 **memset_pattern16**（ld1 一次载入 16B 模式 → stnp 循环复制，无再载入）→ **C[16..63] = `8a9d877a` × 48**（16B 模式重复 12 次），`0x48b7390` 处 192B「表 A」仅首 16B 是模式源，其余为 medialoader 类结构数据（曾被误当常量表）。设备栈实捕（钩 0x260d5e7c）：C[0..15]=`0x79cc4519` 水印 ✓、C[16..63]=8a9d877a 重复 ✓。
- **误判链复盘**：R24 的「重放降级=表拷贝丢失」为误读——prefix 重放经 **let-run 原生执行 pattern 填充**本就产出设备真值 1ae4885f（ran_ext≠externals 打印项、API 写对 UC 钩不可见，两处方法论混淆致误判）；我的 memcpy 内联「修复」反而灌入类结构数据 → d3d16b52。已把引擎与 harness 的 stub 语义全改为 memset_pattern16。
- **★纯算 30/30 逐字节**（`arx_const_table.bin` 改 8a9d877a×12 后 `tk_arx_device_check.py`）：unicorn harness 同语义下亦=设备（arx_truth_c27.json）。**device == unicorn == pure 三方闭环**。
- **结构全景（已验收）**：三组调用——A 组 call1-13：长查询（全参数串 version_code=43.8.0&…&device_type=iPhone9,4&i… + UUID 尾块）链式哈希 + 零块 + blob 三明治；B 组 call14-26：同长查询再来一遍（call24 的块 11 换成 16B 值 `0400ceed40f90f69106a58505e65a81e`）+ 三明治；C 组 call27-30（inCore 0x1a7 窗口）：短查询 "aid=1233&count=10" + 零块 + 三明治。s0/s1=消息长度簿记（0x257=599=长查询字节长、0x280=640=填充后总长、0x40/0x44/0x80 单/双块）。
- **②随机源再证**（第二会话同结构）：ladon 头 4B=rand#4（`0xe0cab3e`）；rand#2（`0x1d7c1f85`）在 call29 key@32（M3=blob32‖rand#2‖blob32 再证）。
- **IV=跨 boot 常量**：`6f168073b9b21449…` 三会话同值（061324/R25/094134）→ 视为 32B 常量（公式溯源降为可选）。
- **ladon32/argus 体 = 非压缩产物**：二进制中密算核仅此一份；30 输出无一出现于帧内；2/3-XOR 组合爆破空；跨会话恒定 XOR 差分空 → **帧料由 VM ALU 装配变换**（组装期，设备侧可追）。
- **下个缺口（R28）**：ladon32 首写者定位（设备 findval/或重放覆盖 0x171 族前序 invocations 后追装配）→ 变换语义 → `tk_ladon_pure.py`/`tk_argus_pure.py` → oracle ≥3 组对拍。

### R28（2026-10-10 10:08→11:20）ladon32 生产者封锁分析 + 换路决策（含一处消费语义破解）

- **正面证据**：①ladon32 每请求计算（oracle_pairs 8 个全不同，nonce 参与）；②b64 编码不读标准字母表（3 页读监视 0 命中 → VM 内手写编码）；③设备签名全程**未调 snprintf**（重放 disp#1303/1304 路径=重放侧退化分叉，**重放装配路径与设备不同**，此后禁用作装配地图）；④头部名字串以**混淆交错形**存储（`LadonKhrosArguGorg…` @0x2837f415 等，运行时解混）；⑤会话 A 真实输出勘正：out29=`e8756e96…`、out30=`eca44869…`（此前 96a2a42a/67414158 系会话 B 值誊错）。
- **消费者语义一处**：`0x260ceeec` = 对链值逐字 **bswap32**（ldrb/ldrh/ldr+lsr 手写换序）——链值另有按字大端化的消费形态。
- **封锁清单（ladon32 生产者，3 轮负证据）**：2/3-XOR、±add、bswap/rev、md5 族、链式压缩候选（70 组）、blob 260B 全窗口 XOR、跨会话差分（Δout29/Δout30/Δladon32 两两不等）、字母表读监视 ∅、装配 fn 转储 ∅（0x26045570 等返回与帧无字节交集）、栈写监视 ∅（0 事件，疑 iOS 大范围 MAM 失效）、idalib xref ∅（数据引用图未建）、bl/b 入口扫描（仅一份核，无旁路入口证据）。
- **换路决策（弃动态监视/代数爆破）**：改走**全会话重放**——在**首次 VM invocation 入口**（非 0x1a7 四件套那次）抓态，重放引擎（已正名）自然流过 30 调用+装配全程 → ladon32 在重放内自产 → 离线从容追其生产。备选支路：tk_vm_interp 解释装配段 VM op（opstream 已有）。
- **下个缺口（R29）**：确定首次 invocation 的入口特征（0x260945D0 的 x1/lr 过滤值，设备 watch 一轮摸清各 invocation 的 x1 序列）→ 全会话抓态 → 重放追 ladon32 生产 → 装配链写进台账。

### R29（2026-10-10 11:07→12:00）invocation 序列钉死 + 全会话抓态遇行为性封锁 → 换路 opstream 解释

- **★invocation 序列钉死**（两次 vminv 实证，`artifacts/vminv_seq_*.json`）：单次 oracle 签名 = **3 次 VM invocation**——#0 `x1=0x171, lr=0x260dfdcc, tid=32771`（组 A 13 调用）→ #1 同址（组 B 13 调用）→ #2 `x1=0x1a7, lr=0x2609f940, tid=3075`（组 C 4 调用=四件套窗口）。13+13+4=30 ✓ 与 R27 直捕完全吻合。
- **061324 快照不含组 A/B 产物**（全页检索 out10/13/23/26 尾 ∅）→ 0x1a7 入口抓态对装配天然不全 → ladon 截断根因坐实。
- **行为性封锁**：全会话抓态（`tk_full_capture.js/py` 已建成：0x171 入口过滤 + 跨 tid 随机源白名单 + arm 门控 + 连签 12 次循环）在 5 轮设备实验中**我的 sign 均不触发 0x171**（产品缓存命中，仅 0x1a7 窗口 9 rand）；vminv 对照组两次触发 → 0x171 触发对缓存/网络时序敏感、不可稳定复现；pre-resume 注入=boot 期挂钩必死（看门狗）；多次连签后 app 被杀。判定继续设备侧强试=空转。
- **换路（离线）**：装配 op 在 0x1a7 invocation 内执行过（重放侧 ladon 截断仅因源 cell 空，**op 本身完整**）→ 用已解 VM ISA（`vm_handler_table.json` + `tk_vm_disasm.py`/`tk_vm_interp.py`）解释 opstream/装配段（`r25_displog.txt` 1313 条、vm_opstream_020110.json）→ 抽取 cell 变换公式，再把公式应用到已验收的 30 调用输出上。
- **下个缺口（R30）**：opstream 装配段解释 → ladon32 = f(组 C 输出, 组 A/B 产物) 公式 → 用 094134 会话全 30 输出验证 ladon32=`524a6265…` → argus 同理 → oracle 对拍。

### R30（2026-10-10 11:33→12:40）填充模型勘正（MD 长度尾）+ 全面爆破证伪压缩路径 + 换路决策

- **★MD 长度尾发现（R24「无长度尾」勘正）**：终块尾部 8B = **BE64 比特长**（call30 尾 `0220`=544=68×8 ✓、call27 尾 `0x88`=136=17×8 ✓、call28 尾 `0x80`=128=16×8 ✓）；填充=M‖0x80‖零至56‖BE64(bitlen)。已写 H() 复现并自检（rand#2 三明治==out30 ✓）。s0/s1 语义钉：原始块=消息字节长（0x44=68、0x257=599 长查询）、终块=填充总长（0x80=128、0x280=640）。
- **各组三明治嵌入值**：A=0x349053b7、B=0x7dd79fe3、C=rand#2——**A/B 的随机源在 0x171 线程窗口（我的 randlog 仅 0x1a7 线程）**，②结构对三组成立。
- **ladon32 压缩路径全面证伪**：正确 MD 填充下 31 状态 × 75 消息 = 2325 组合（IV/30 输出 × tails/nonce/blob/rand×5 三明治/query/zeros）**零命中**；叠加此前 XOR/加减/置换/md5/跨会话差分全负 → **ladon32 非压缩产物，必为 VM 微码装配**。
- **0x26063bf4 证伪**：实为 `ldr w0,[x0,#0xc]; ret` 访问器（VM 注册的回调），非哈希包装；0x260d60dc=填充预备（a1 低 32=消息长：0x11 查询/0x80 三明治填充后/0x104=260 blob 疑）。
- **调用结构**：组 A=10 块长查询(599B)+1 零块+2 三明治=13；组 B=10+1(16B 值)+2=13；组 C=1+1+2=4；0x171×2 invocation 疑产 X-BD-* 头（KMS 族），0x1a7 产四件套。
- **换路决策**：fresh-query 强制触发 0x171（新查询 → 新长查询 → 必重算 0x171 两组）→ 全会话抓态 → 重放自产 ladon32 → 追生产。oracle RPC 不耗网络预算，新字节合规。
- **下个缺口（R31）**：tk_full_capture 带全新查询（`aid=1233&count=11&fresh=<ts>`）抓全会话 → TK_FIX_STUBS 重放 → findval ladon32 首写 → 生产者 fn → 公式 → 套 094134 输出验证。

### R31（2026-10-10 11:47→13:10）fresh-query 假设证伪 + 设备侧封锁判定 + 离线三路线定案

- **fresh-query 强制 0x171 证伪**：`count=11&fresh=<ts>` 新字节下 9 连签仍仅 0x1a7 → 0x171 不由查询新鲜度触发。新假设：**0x171=app 自主后台签名**（vminv 两次撞见系时序巧合），oracle sign 本身只走 0x1a7（其产品=四件套窗口）。
- **设备封锁判定**：6+ 会话连续死亡/不稳定（疑风控或 jetsam 恶化），裸 spawn 可活但注入后存活率骤降；判定设备侧装配追踪=不可行路径（纪律#4 登记）。
- **重放装配路径作废（重要）**：R28 PASS2 证 snprintf 不上设备路径 → 重放的 snprintf 产 ladon=3B 是**重放专属分叉**，其装配 op 分析对设备语义无效——此前「op 相同仅输入不同」的假设收回。
- **findval rand#4 ∅**：nonce 按字节/打包写入，u32 findval 不可见。
- **装配候选反编译**（`binary_analysis/ida_out/decompile_0x26045570/0x260463d0/0x26045e74/0x260d7fd8/0x25fe5268.txt`）：0x26045570=CFF 线程化 helper（unk_25FC82AC+双间接调用），浅层不可读。
- **下个缺口（R32，离线三线取一）**：①修 tk_vm_interp 的 opcode 34/35/54/57 语义（handler 静态分析）→ 让 opstream 装配段数据流正确重建；②idalib 深挖 ladon b64/装配函数的调用者（从 snprintf 包装 0x260d7fd8 与 0x260d7464 的 xref 反推）；③设备恢复后 debugserver HWBP 追 ladon cell（线程免疫，备选）。

### R32（2026-10-10 11:58→13:20）ladon32 分析总爆破收口 + blocker 分析与双线定案

- **分析总爆破收口（ladon32）**：本轮新增 8 样本三明治检验（oracle_pairs 全负）、raw 无尾块 31×64 组合（全负）、ladon32 逐词溯源（8 词在 30 调用 state/key/out 与 blob 260B 中**零出现**）。累计 ~4400 组合 + 全部线性/置换/差分测试 → **ladon32 排除「压缩输出」与「输出线性组合」两类，只可能是 VM 微码非线性装配或跨签名链式来源**。
- **interp 保真度核查**：失配非 UNK 传播（436/654 全程散布，0x36/0x39/0x23 字段公式有真缺陷）→ opstream 数据流重建需先修字段公式（有界但重）。
- **blocker 分析（ladon32 生产者，R26 起 7 轮）**：动态追踪（alphabet/装配fn/栈监视/findval）因工具限制与设备不稳全灭；代数/差分/词级分析全负；重放装配路径=重放专属分叉（snprintf）与设备无关；interp 保真不足。剩余两线：
  1. **同会话双签名差分**（高信息、设备负担轻）：arx watch 下同会话连签两次 → 两组 (30调用+ladon) → 同会话高阶差分（排除跨会话状态变量，检验 ladon32 与 out29/30/nonce 的函数关系及「跨签名链式来源」假设）。
  2. **interp 字段公式修正**（离线）：以 handler 反汇编逐个重锚 0x36/0x39/0x23 字段 → opstream 装配段数据流重建。
- **下个缺口（R33）**：先走线 ①（设备若可活）；并行线 ②。产出 ladon32 = f(·) 后套 argus 同理 → oracle 对拍。

### R30（2026-10-10 12:08→12:45）同会话多点差分判决 + 假设全证伪 + 存储 handler 挂钩=自杀区实证 → 唯余 op 解释

- **实验资产**：`ladon_diff_20261010_121258/121553.json`——同会话连签（30 调用首签 + 4 调用缓存签 ×3），每点 (nonce, out29/30, ladon32) 齐全；再证**首签 30 调用、缓存后每签仅 4 调用**（R29 行为封锁的机制解释：0x171 产品被缓存复用）。
- **假设证伪清单（本轮新增）**：①会话密钥流 XOR（Δladon32≠Δout30/29/27，K_i 四点全不同）；②nonce 三明治（blob‖rand#i‖blob 全 5 rand × 精确 2 块）；③out30 参与三明治 ×7；④全池单块（1225 组）、双块链（1225 组）、加减组合——**ladon32 不是任何已知材料的压缩输出**，也不是线性/XOR 混合。
- **存储 handler 挂钩=自杀区实证**：钩 0x25ff8ecc/0x25ffb794/0x25ffb9e4（VM 位域存储族）→ 签名当场 AV 崩（0x120c44010）——与任务书「热 dispatcher 挂钩=自杀」一致，该族动态追踪永久排除。
- **结论**：ladon32 = VM-ALU 非线性混合（或含签名路径外材料），动态路径全封，**唯余 opstream/optrace 静态解释**（2418 条 optrace_020110.txt + vm_opstream_020110.json 136 条 + tk_vm_interp 部分解释器 227/654）。
- **下个缺口（R31）**：optrace 装配段（压缩后段）逐 op 解释 → cell 变换公式 → 用 4 点数据集（R30 资产）拟合验证 ladon32 → argus 同理。

### R33（2026-10-10 12:19→13:40）★组A/B 会话级缓存实证 + ladon cell 结构 + ladon32 内存不存在性 + invoke 路径点

- **★组 A/B = 会话级缓存**（同会话双签实证 `arx_device_calls2_20261010_122133.json`）：sign1=30 调用、sign2 仅 **+4 调用**（组 C 每签必跑，组 A/B 跨签复用）；34/34 纯算验收；randlog 9/签（ladon 头=本签 rand#4）。
- **ladon cell 结构**（三会话一致，0x1a7 线程栈）：`[栈ptr][堆obj][nonce4‖00..][-1][栈ptr][v][v±1][堆obj][栈ptr][1]`，nonce 在固定槽位； ladon32 **不以连续 32B 存在于 ≤2MB 可读区**（栈窗+堆扫描全 ∅），b64 文本同 ∅（大 arena 未覆盖，但全堆扫描超时不可行）→ ladon32 疑**流式直编 b64 不落盘**。
- **差分收口**：K_session（ladon32=out_i⊕K）全负；Δladon32≠Δout29/30；nonce 参与压缩关系（H(nonce/blob系, out30/29/34/33)）全负；缓存产物×组C 双签名一致爆破（8 状态×5 消息）全负。
- **invoke 路径点（下个缺口）**：R2 钉过 invoke(0x2609F678) 把 VM 输出链表的 (key,value) **cstring** 经 stringWithUTF8String 组 dict → **钩 stringWithUTF8String（冷，每签 ~8 次）** 捕 ladon b64 cstring 指针及其缓冲邻域 → 生产工作区反查（绕开 ladon32 不落盘问题：cstring 是 VM 直接写出的首站）。
- **下个缺口（R34）**：stringWithUTF8String 钩 → ladon cstring 地址 → 邻域 dump（生产缓冲）→ 反查写者 → 公式。

### R34（2026-10-10 12:40→13:55）invoke/cstring 追踪收口 + ladon32 瞬态性钉死 + 装配 opstream 开读

- **CFStringCreateWithCString 钩**：全 App 日志 2600+ 条无 invoke 区 lr → invoke 组串不经此函数；**NSString IMP 取不到（frida 选择器限制）**。
- **invoke(0x2609F678) 钩**（冷、存活）：onLeave 转储——x8=结果 dict 指针（0x107a3e000 族）、x8mem 含 `AUTORELEASE` 标记 + 瞬态指针群；slot60 = x8 槽 + 栈/堆/code 混合指针；**四件套 cstring 在签名返回后即释放**（再附接读=零页/复用）→ 深转储（指针目标一层）四件套串/b64 全 ∅。
- **ladon32 瞬态性钉死**：不存在连续 32B（栈/堆 ≤2MB 扫描 ∅）+ b64 文本同 ∅ + invoke 结构 transient → ladon32 **只能在其生产现场（VM 微码）截获**，一切事后内存考古无效。
- **装配 opstream 开读**（`optrace_new.txt` 2000-2418 段）：装配区 = cell 洗牌（LOAD64/STORE64 R29/R30 相对寻址）+ SHL/meta 移位 + ALUimm/NEON OR 混合；op 结构=设备同（同字节码），值=020110 重放降级态 → 结构可用、值须映射。完整数据流追踪=重体力活，路径成立。
- **0x171 触发归因收敛**：R27 fresh-boot 首签 30 调用（0x171 属我方请求的长查询）vs full_capture 首签仅 4 调用——方差源未定位（疑 boot 登录签时序/风控态），设备侧 0x171 抓态维持封锁。
- **下个缺口（R35）**：optrace 装配段数据流考古（LOAD64/STORE64 地址映射 → 密算输出 cell → ladon b64 生产点）；备选：interp 字段公式修正后机器重建。

### R31（2026-10-10 12:53→13:20）组 A/B 嵌入值发现 + 解释器保真度评估 + 内存扫描 ∅ + HWBP 观察点 API 确认

- **组 A/B 三明治嵌入值发现**：call12 嵌 `b7539034`、call25 嵌 `e39fd77d`（结构与组 C 的 rand#2 相同位置，但**均不在本签名 randlog 9 条中**）→ 组 A/B 的 4B 填充来自**另一随机源/上游产物**（arc4random 未记/boot 期 rand/上游计算——新待解材料源）；call24 的 16B 值 `0400ceed40f90f69106a58505e65a81e` 同未明。三者均不出现于 ladon/argus 明文。
- **VM 解释器保真度**：`tk_vm_interp.py`（020110 迹）654 检查点 306 精确（47%），失配集中 opcode 34(CTL)/54/57 —— 直接解释装配尚不可信，需先补 opcode 54/57 语义。
- **跨组链三明治 ×8、KDF-X 修正表重算**：全负；`93642ae8` 证实为错表 artifact（R23 的 3 向量仅为 unicorn↔pure 一致性，非设备真值——设备真值锚定以 R27 30/30 为准）。
- **内存扫描 ∅**：签名后全 rw- 段扫 ladon32/ladon头/argus头 0 命中 → 原料缓冲瞬时释放，「先扫地址再观察点」不可行。
- **HWBP 观察点 API 确认**：本机 frida 17.15.3 `Thread.setHardwareWatchpoint` 存在（execute breakpoint 同样可用）——为后续「已知地址后的写观察」留路。
- **ladon32 生产定性（累计 R26-R31）**：0x171 组 A/B 产物（持久 cell）+ 新 nonce + 新组 C 输出的 **VM-ALU 非线性混合**，装配在 0x1a7 invocation 内完成并瞬释；所有代数/差分/扫描/监视路径已尽。
- **下个缺口（R32）**：①interp 在 020110 迹末端（装配段）落具体 cell 值，看 ladon 串成形形状；②补 opcode 54/57 语义把解释器提到高保真 → 从 op 流抽 ladon32 公式 → 用 R30 4 点数据集验证。

### R32（2026-10-10 13:07→13:45）★修复版全量 op 迹捕获（含装配段）+ 解释器保真度定位 + ladon 装配区定位

- **020110 迹不含密算调用**（grep 0x260d5c54 = 0）——该迹为早期探索段，不覆盖 ladon 装配；装配迹必须重抓。
- **★修复版全量 op 迹**：`TK_FIX_STUBS=1 TK_OPTRACE` 重跑 → `artifacts/optrace_regs_fixed.txt`（**34018 条 op/CALL，15993 条 REGS 全寄存器检查点**），reached_ret、正确密算语义。REGS 中实见 rand#4（`8a11f92e`）于 op~33697（ladon 装配区=末段 ~33600-34018：CTL×4+CALL 0x260d6f14 循环（cell 拷贝装配）+ 0x25ffaa00 连续写字节段）。
- **解释器保真度定位**：新迹 15992 检查点 4278 精确（27%）；失配集中 **op34/CTL(6371)、op42(1428)、op54(1026)、op32(1022)、op2(837)** —— 装配段就在这些 op 上，解释器须先补这 5 族语义（15992 个真值检查点可逐条拟合，路线可行但为多轮子工程）。
- **结论**：ladon32/argus 装配=VM ALU 变换的最终确证路径=**补全 VM 解释器（CTL 优先）→ 装配段具体化 → 公式抽取**。动态/代数/扫描路径此前已全封（R26-R31 台账）。
- **下个缺口（R33）**：op34/CTL 语义拟合修复（取前若干失配检查点，比对计算值与真值归纳正确语义），目标 checkpoint 精确率 >90%，然后 op42/op54/op32/op2 依次。

### R35（2026-10-10 13:55→14:30）定时任务诊断修复 + 装配区定位（nonce/时戳进 REGS）+ 源结构钉形

- **定时任务诊断**（用户报「没有执行」）：cron `7,37 * * * *` 一直在跑，但 ①`timeoutMs=1500000`（25 分钟）腰斩长轮（run_7cc54a6d/ffd23dbb/6be21b19 三次 timeout）；②前轮超 30 分钟致后轮 already_running skipped（03:37/04:37 两次）。**修复**：disable → update timeoutMs=2700000（45 分钟，prompt/模型/cron 原样保留）→ enable → read 验证持久化 ✓。
- **正确值全量 op 迹**：`TK_OPTRACE` 采集 `artifacts/r35_optrace.txt`（34018 ops，TK_FIX_STUBS=1 语义正确，rand 9/9 reached_ret）。
- **★装配区定位**：末 ~320 ops（33697-34018）——REGS 检查点中 **rand#4 nonce（0x2ef9118a）在 R3**、gettimeofday 秒（0x6ac96720）同区在寄存器；装配=从 R5（栈 cell 结构）与 R6（堆中 **11 个处理代码指针数组** 0x265e6788+ 原生 helper）+ R2 栈结构加载 qword 流，经 SHL/STORE 重排 + ALUimm/NEON OR 混合。
- **密算输出不经 VM 寄存器**（REGS 全搜 out27/28/29/30 尾 ∅）→ 输出以内存（态缓冲→cell）传递，装配从 cell 读取——数据流追踪须走内存侧。
- **下个缺口（R36）**：装配区内存数据流追踪（TK_MEM_WATCH/RWATCH 于态缓冲+cell 区，在重放中看装配读哪些 cell、什么顺序、什么 ALU）→ ladon32 = f(cell 序列) 公式 → 套 094134 实值验证。

### R36（2026-10-10 13:37→14:10）★0x171 归属定论（App 管道）+ oracle ladon32 = f(缓存管道产物, 组C, nonce) 模型定案

- **★0x171 归属定论**：R31 fresh-query 未触发 + R27 094134 组 A/B 哈希 599B 长查询（含 aid=1233 等全参数）+ R33 缓存实证，三合一定案——**0x171 = App 自身请求管道**（登录/feed 等自发请求，其长查询非我 oracle 的查询）；oracle（addSecurityFactorBlock）**只走 0x1a7**。R27 的 30 调用 = 我方 0x1a7（4）+ 同窗口 App 管道 0x171×2（26）。
- **ladon32 模型定案**：`ladon32 = f(App管道缓存产物(会话级), oracle组C输出(每签), rand#4)`；缓存产物=组 A/B 26 调用输出（094134 全值已验收在案，其长查询输入=App 自发请求全参数，可于 opstream 读出原文）。
- **装配区内存数据流**（`tk_asm_flow.py` 解析 r35_optrace 插值地址，`artifacts/r36_cellflow.txt`）：装配末段 = 从 `0x16e0c8468..84f0` 源区向 `0x16e0c86c8/86d0` 目标 cell 的 ~9 qword 循环拷贝 + 前序移位/OR 混合；源 cell 内容=ObjC 对象指针群（0x103bc9db0/0x1040ee238/0x103adfad0 等）+ 小整数/哨兵——**VM 在对象层装配**（NSString/容器描述符），非裸字节层。
- **重放缺料根因闭环**：重放 ladon=3B 因 App 管道产物对象不在 0x1a7 快照闭包内（已在 R29 证 out10/13 等不在）；装配 op 结构同设备但输入空 → 截断。
- **下个缺口（R37）**：在重放中向 App 管道产物应驻对象位**注入 094134 实值**（先定位管道产物在 0x1a7 入口的对象地址：从 094134 捕获时的 x0/结构反查）→ 重放自产真 ladon32 → findval 追生产点 → 公式；或继续 opstream 前段（组 C 输出→cell）考古。

### R37（2026-10-10 13:45→16:30）0x171 抓态成功 + 重放基建全通 + memmove 风暴封锁分析 + 换路 VM 字节码直读

- **★0x171 抓态突破**（boot=5 抢冷窗口）：`artifacts/full_snap_20261010_134901.json`（399 数据页+randlog 9060+入口 regs，0x171 invocation）。机制：oracle sign 只走 0x1a7；0x171=App 管道；抢在 boot 缓存生成前=必触发。
- **重放基建全通**（逐层排障）：①vtable 区（0x4440000 32 页活抓 rebase）；②GOT 区全缺（0x17dc000-0x17ef000，20 页活抓注入）；③sym_cache 缺（`tk_macho_lazy.py` mach-o 直解 261 槽位名→GOT 值映射 260 条）；④快照 base 误算修正（0x120FC8000→0x120b68000，98 页搬正）；⑤`TK_RET_RVA`/`TK_BUMP_BASE`/`TK_NO_FREERECYCLE` 旋钮。
- **memmove 风暴封锁分析**（`0x26095284` 循环 ×300 万 shim 不退出）：assign 拷贝树/容器，源含 `0x155977xxx`（缺页）与 `0x170ce5xxx`；排除：旗标注入、bump 抬址、free 回收禁绝、注入嫌疑页。判：**缺 `0x155977000` 页的源容器**（活进程无同址、快照 BFS 未达、循环条件字段读缺页致迭代永不满足）。该结构是 0x171 invocation 运行期产物，0x1a7 快照/BFS 天然不含。
- **换路定案**：弃全会话重放（风暴=缺运行期产物，非基建可解），改 **VM 字节码静态直读**——装配子程序在 `vm_bytecode_full_*.json` 全量字节码中，变换逻辑与运行时数据无关，直接反汇编读出 ladon 生产逻辑（cell 序列+ALU），cell→产物映射由同字节码内的压缩调用产出点反推。
- **产物**：`binary_analysis/lazy_slot_names.json`、`tk_macho_lazy.py`、`r37_replay171_*.log`、引擎 5 旋钮（TK_RET_RVA/TK_BUMP_BASE/TK_NO_FREERECYCLE/watch x30/sed 修复）。
- **下个缺口（R38）**：`vm_bytecode_full_032325.json` 全量反汇编 → 定位 ladon 装配段（含 nonce/rand 操作的 op 序）→ 读变换公式 → 套 094134 实值验证 ladon32。

### R38（2026-10-10 15:33→16:40）VM 字节码反汇编器建成 + schema 描述符区钉形 + 装配定性=运行时序列化器

- **`tk_bc_disasm.py`**（字节码节点静态反汇编器）：44B/节点，word0 低 6 位=opcode（与 opstream 节点格式互证 ✓），ISA 位域公式直读。49 页全量字节码（0x12a1f5000-0x12a225000，~200KB）。
- **★schema 描述符区**（0x12a1fe000+0xce4 → 0x12a200000+0x03c8）：连续三元组（field/offset/len 族），含 **(28,10,48)=48=b64 长候选**（ladon b64=48 字符）、(46,26,72)、(67,24,59) 等；另有 21 字常量块（0x12a1ff000 node16-17：`ec958edb b5a5f4ef ce9fefc2 …`）。
- **运行时序列化器定性**：三元组与长度立即数（599/640/17/260/`0xffffffff00000011` 旗标）在**文件与字节码中均不存在** → 全部由查询串/产品**运行时现算**；装配=数据驱动序列化器（描述符走查+长度字段写入）。
- **装配区段定位**：派发 a1 长度族（0x80=128、0x11=17、0x40=64、0x104=260 blob、0xfb=251、0xf3=243、0xcd=205、0x66=102、0x44=68|flag2）= 输出成员长度字段写入；**ladon 生产区 = disp#127-150 与 disp#1234-1305**（b64 写出点）。
- **0x26063bf4 复核**：= `ldr w0,[x0,#0xc];ret` 访问器 → 其 a1 是 VM 派发记录的**操作数值**（长度字段值），非形式参数——长度字段语义由此确立。
- **下个缺口（R39）**：r35_optrace 装配段 op 级精读（disp#127-1305 对应 op 区间，REGS 真值在案）→ ALU 混合 op 序 → ladon32 = f(cell 序列) 公式 → 094134 实值验证。

### R39（2026-10-10 15:45→17:10）★iOS 21.6 移除用户态调试寄存器（硬证）+ debugserver 反调试阵亡 + 唯余字节码直读

- **装配段精读推进**：displog↔optrace CALL 1:1（1313=1313）锁定装配区（disp#127-1305）；nonce cell=R29+0x298（`LOAD32sx R3=s32(mem32[R29+0x298])`）；压缩输出**不经 VM 寄存器**（REGS 全搜 out27-30 ∅，内存侧）；装配=按成员循环的序列化器（SHL 30/25/21/5/4 打包 + 成员写）。
- **debugserver 路线阵亡**：`--attach` 被杀（PT_DENY_ATTACH）；`--waitfor` 等不到 SpringBoard 启动（2 分钟 CPU 空转）；exec 直启 AwemeLS 后 debugserver 被反调试反噬（无日志死亡）；usbmux 转发（pymobiledevice3 `UsbmuxTcpForwarder`）与 RSP TCP 连通已打通（`tk_rsp_client.py` 在案）。
- **★frida mach 硬表观察点全探明**（`tk_hwwp.js/py`）：挂起/恢复 72 线程可行（自线程跳过防自杀）；`thread_get_state` 全 flavor 探测实证 **iOS 21.6 仅存 flavor 1/2/6/7/27**（THREAD32/VFP/THREAD64/EXCEPTION64/?），**ARM_DEBUG_STATE 全族（8/9/14/15/16）kr=4 不存在** → 用户态硬表观察点在此 iOS 不可用（Apple 已移除，仅内核调试器保留）。
- **全部动态追踪路线闭环**：MAM 零事件、thread_set_state 无 flavor、debugserver 反调试、重放缺运行期产物（0x155977000 源容器）。**唯余：字节码子程序静态直读**（`tk_bc_disasm.py` 已就绪，装配 op 语义静态可读，不依赖运行时值）。
- **下个缺口（R40）**：直读 ladon 装配子程序（字节码 disp#127-1305 对应节点区）的 op 语义 → 抽出 ladon32 = f(cell 序列) 公式 → 094134 实值验证；argus 同理。

### R40（2026-10-10 16:26→17:40）★静态反混淆正名落地：装配 helper 全线程解出 + 函数级 unicorn 调用打通

- **用户方向确认**：纯静态 .so 反混淆拆解可行——`tk_cff_trace.py` 注册第二接续器（`0x2604cccc` 与 `0x260d733c` 同语义：`x30=ret+w0`）后，装配 helper **0x260463D0 全线程 837 块/7584 行解出**（`artifacts/cff_thread_0x260463D0.txt`），0x26045570（68 行）、0x26045E74（73 行）同解。
- **装配 helper 实质**：0x260463D0 = CFF 状态机数据加工器（魔数除法状态切换（×4+4 %19/%81）、strb 写字节、0x12b/0x1fb 容量检查、`bl 0x260d9b2c(ptr,ptr,len)` 缓冲变换、0x25fe49d8 字符串构造（operator new 分配））——ladon 值的拼装在 VM 字节码序列化器+此 helper 链里，无单一原生公式函数。
- **函数级 unicorn 调用打通**（`tk_asm_invoke.py`）：061324 快照 cell 区（0x16e0c85xx，IMG_END 上）映射 + bump 分配器 shim（malloc/operator new 有效返回 0x230000000）→ helper 真实执行到 `bl 0x274f9d7c`（operator new）后，卡在 fn 0x25fe49d8 返回址取指（x30=`0x14887ca08`，rva 0x25fe4a08 页已映射指令有效 `600a00f9`）——衔接点=helper 内部 CFF 接续器需复用 replay 引擎全套 shim。
- **下个缺口（R41）**：把装配 helper 链调用迁移进 replay 引擎环境（`tk_replay_offline.py` 从 0x1a7 入口跑至 disp#1293 后于 helper 入口劫持 `TK_HIJACK=blr#N:0x260463D0` 单独跑 helper 链），或在 harness 补齐 CFF 接续器 shim（0x2604cccc/0x260d733c 语义内联）→ 跑通 helper 链观察 ladon 值产出 → 公式。

### R41（2026-10-10 17:40→18:30）★快照选择陷阱破解 + ladon 生产 cell 全结构图 + 引擎 bump 修复

- **★回归真相（虚惊）**：061324 replay 突 storm 的「回归」实为 `tk_replay_offline.py` 默认取 `replay_used_*.json` 最新文件——R37 抓的 full171（0x171 快照，天然 storm）被误选；显式传 `replay_used_20261010_061324.json` 后 0x1a7 replay 完全恢复（reached_ret、rand 9/9）。快照 mtime 06:13:57 证未被 R37 污染。
- **引擎 bump 修复**（我 R37 旋钮引入的 UnboundLocalError：`if bigger:` 外裸 pop(i) 空表崩溃）→ pop 归位块内。
- **★ladon 生产 cell 全结构图**（replay 内 helper 调用序列实捕，`r41_helperwatch.log`）：
  - 0x26045570×5、0x260463d0×2、0x26045e74×2 调用序列与 cell 地址全录。
  - **ladon 生产 cell = `0x16e0c8578`**（0x260463d0 #2 的 x0）：isa `0x1241344c8` + 嵌套 cell 对象 + tags(5,4) + **rand#4 @+0x34（0x2ef9118a ✓ 结构钉死）** + **产出 NSData 目标 `0x488fb668` @+0x30** + ptr `0x1262032d0` + cell 链 `0x16e0c8178/0x16e0c89a0/0x16e0c7f50`。
  - rand#3（0x502cd39d）在 0x260463d0 #1 cell @+0x18；rand 族按序入 cell（②随机源再证）。
  - 组 C 压缩输出（out27-30）在快照/used 全页均不存在（运行期被消费）→ ladon32 只能现场算，实锤此前「瞬态性」结论。
  - 产出 NSData `0x488fb668` 不在 used（装配期新建缓冲）。
- **函数级 unicorn 调用打通修正**：`tk_asm_invoke.py` 外部 stub 返回值 False→True（unicorn 不打断续跑）→ UC_ERR_FETCH_UNMAPPED 转 UC_ERR_MAP（x19 指向合法栈区，非指针错误，为 fn 返回后 CFF 接续器缺失）。
- **下个缺口（R42）**：在 replay 中于 helper 链入口（0x260463d0 等）用 `TK_HIJACK` 劫持并**注入 094134 管道产物到产物 cell**（从 R24 mwatch 的「态缓冲→cell」流定产物 cell 地址）→ replay 自产真 ladon → findval 追 hash32 生产 op → 公式。

### R12 附：产物登记

- `optrace_020110.txt`（2418 条全量执行程序）、`tk_vm_disasm.py`（反汇编器）、`calls_020110.txt`（140 调用节点 fn/arg）、`vm_opstream_020110.json`、`replay_snap/used/verdict_20261010_030757.json`（含真类证据）。

### R8 附：本轮新工具/产物登记

- 引擎新旋钮：`TK_DISPLOG`（VM 派发序列）、`TK_PCTRACE`（全指令迹）、`TK_RING`、`TK_PC_WATCH`+`TK_WATCH_DUMP_REG`+NEON v0/v1、`TK_MEM_WATCH`/`TK_MEM_RWATCH`、`TK_FINDVAL`、`TK_NO_LETRUN`、free-list 分配器、memset_pattern4/8/16 shim。
- 产物：`vm_bytecode_020110.json`、`replay_pcs/blocks/disp_005924.txt`、`uc_writes_005924.json`、`blockb_probe_20261010_013201.json`、`replay_snap/used/verdict_20261010_020110.json`（含 objc_truth）。

## 轮次记录

### R2（2026-10-09 23:15）unicorn 重放首次实跑：真路径已执行，脱轨点钉死

- 工具链落成：`hooks/tk_replay_capture.js`（全寄存器+栈下0x4000/上0x2000+页级BFS闭包1500页+随机源inCore日志11函数）、`scripts/tk_replay_capture.py`、`scripts/tk_unicorn_replay.py`（懂车帝引擎移植：snap→文件(r-x)→devfetch→file→zero；shim ~50；MRS/SVC；randlog 按序回放钉随机源）、`scripts/tk_replay_run.py`（一把梭）。段映射 `binary_analysis/macho_segments.json`（__BD_TEXT file=vm-0xA1D8000 验证逐指令一致）。
- 重放边界钉死：entry=base+0x260945D0，RET=base+0x2609F940（invoke 内 BL 下一指令）；过滤 x1==0x1a7 && lr==RETSITE 只捕四件套调用（0x171 模式来自另一调用点 0x260DFDCC，暂不涉）。
- **invoke 输出链钉死**（decompile_0x2609f678.txt）：核返回后 invoke 把 X8 槽（invoke sp+0x60，24B 侵入式链表头）逐节点 stringWithUTF8String → setObject:forKey: 组 8 容量 NSDictionary → 四件套来自核产出的 (key,value) cstring 对链表（节点 +0x30=key cstring、+0x48=value cstring）。判官改用内容法（写出页中检索四件套 ASCII/raw）。
- **随机源证据（②定性支撑）**：单次签名 inCore 窗口 randlog 552~1622 条：`mach_absolute_time`×313、`gettimeofday`×201、`arc4random_uniform`×18、`clock_gettime*`×12、`rand`×5、`getentropy`×2、`arc4random`×1（`artifacts/replay_snap_20261009_231541.json`）。注意：onEnter BFS 阻塞期间他线程调用被误记 → R3 起按 core tid 过滤。
- **重放已执行真实 VM 路径**：25 文件代码页 + 14 dev 页 + 981 写出页，深入核内；卡点在 `0x25fe4e0c`（sub_25FE4D34 字符串构造族）memmove/malloc/free 风暴（50 万 shim 上限，19.7s），疑某数据页零页化→长度/指针垃圾→跑飞循环。未知外部仅 NSClassFromString×1（ret 0 待评估）。产物：`replay_snap/used/verdict_20261009_231541.json`。
- 设备侧注意：本轮 app 在 phase2 期间死亡（晚期，不影响已抓数据）；重抓态负担（6s 阻塞+11 libsystem 钩）可能是诱因，R3 减负担观察。
- **下个缺口**：①randlog 按 tid 过滤重抓；②重放器加零页取数打点（PC+地址）与风暴早停诊断，定位脱轨读的是哪页；③再跑通 reached_ret 并对拍四件套。

### R42（2026-10-10 17:15→18:05）★★装配公式显形：ladon/argus 生产现场全测绘（写监视突破）

- **方法转向（用户提示「纯so分析反混淆」落地）**：放弃注入路线，改「重放+定向内存写监视」直接考古装配现场。`TK_DISPLOG` 联动使全部写事件带 disp# 时标（修复此前 disp=-1 问题）。
- **★ladon 生产钉死**（`r42_arenaview.log`+`tk_r42_ladon.py`+`r42_ladon_bufs.json`）：
  - ladon 缓冲 @0x220000860：**disp#1293 写入 rand#4 LE 字节 `8a 11 f9 2e`**（0x2ef9118a，②随机源结构位再证）覆写到 32B 缓冲 B 头部；ladon=[rand#4 4B][28B]（本重放为退化值 33B——缺 0x171 管道产物，结构全真、值错，与真 ladon `8a11f92e‖20209e42…` 头部吻合、hash 部不吻合）。
  - 另两份 rand#4 拷贝 @0x220000840（disp#1292）、@0x220000720 后随 ASCII **"1233"**（aid）；`ihH5Lg==`=b64(rand#4 4B) 在 @0x2200007xx（b64 编码现场）。
  - hash32 候选缓冲 @0x2200012b0：32B，disp#1291 建 {len=0x20, ptr} 描述符；尾部被 b64 文本 "Wg0TVm+8Ff3QOV3" 部分覆写（b64 编码器工作区）。
- **★argus 生产钉死**：disp#1243-1248 建 **rand#3 字段 `0d‖9dd32c50‖01d01718`**（9B，0x502cd39d LE）；disp#1254 经 0x260d9b2c（W4 拷贝）合成 **argus=[9B rand#3 字段][S2 205B]=214B @0x2200016c0**（尾部 ff 退化=缺料填 -1；真 argus=210B ⇒ S2 实长 201B）。
- **★两条大字节流**：S1=197B @0x220001390（disp#1232）、S2=205B @0x2200014a0（disp#1241 前先清零），生产者=**0x25ffc4dc 单字节写循环**（各 ~200 次 W1）；随后 disp#1235/1236/1246/1248 把 S1/S2 按 8B 块撒入 0x1c 节距槽位（8B 数据+20B 零）。
- **★protobuf 签名负载**（disp#119，encoder PC 0x2610d3dc/3f0/404/418/6ac、tag 0x261107fc/0x2610d444、len 0x2610d72c）：`{1:varint, 2:2, 3:varint, 4:"1233"(aid), 5:"7694653513917302285", 6:"466012054", 8:"v05.02.03-ov-iOS"}` @0x2200008c0；disp#121 "sign_key"。
- **★两个 32B 原料缓冲**（疑=组 C 压缩态）：A @0x220000790（disp#77）、B @0x220000860（disp#82，后被 rand#4 覆头成 ladon）；ladon 尾 12B 与 B 尾 12B 相同（结构耦合待解）。
- **cell 链走查**（`r42_cellwatch.log`）：末段链接 6 cell（0x16e0c8518/530/548/560/**578=ladon cell**/590，节距 0x18），指针数组 @0x16e0c8468..84f8 按 schema 序驱动；内容缓冲在 arena 0x22xxxxxxx。
- **结论**：ladon32/argus 装配=「原料缓冲（A/B/protobuf/S1/S2）→ 混合 → rand#3/#4 字段拼头 → b64」全链路已可视；重放值退化只因缺 0x171 产物，**公式结构完整可抽**。
- **下个缺口（R43）**：①idalib 反编译 0x25ffc4dc（S1/S2 生产者=混合核）与 0x260d8158(disp#1261, 304 写)/0x260254xx(disp#1257)；②RWATCH S1/S2 源区+ladon 区捕混合器读取端；③A/B 与 tk_arx_pure 组 C 输出对拍（锁定=压缩态则全链闭合）；④抽出 ladon32=f(rand#4,A,B,protobuf) 与 argus=f(rand#3,S2) 公式，套 094134 全值验证。

### R43（2026-10-10 18:05→19:10）★★装配公式全线显形：argus=NEON块变换(rand3域‖S2)、ladon=rand4‖hash32、真值档案建立

- **真值档案**（`r43_real_fourpiece.json`，061324 会话四件套真值+重放退化材料对照）：
  - 签名 URL=`https://api22-normal-c-alisg.tiktokv.com/aweme/v1/user/follower/list/?aid=1233&count=10`；X-Khronos=`1791584032`(=0x6ac96720 ✓)。
  - **X-Ladon 36B**=`8a11f92e‖20209e428c1a7a33d4ad6ebc4f791581b6fa8899c40af519e9cb096d8e39e660`（rand#4+hash32，②结构钉死）。
  - **★X-Argus 实为 242B**（非 210——任务书旧值勘误）：`db77‖4fcb…`；与重放 blob(226B) 共享 **2B 魔数头 `db 77`**，之后全异（输入/密钥不同 → 密文不同）。
  - X-Gorgon=`840440ad0000b77e…`（重放退化版=`840440ad0000ca1901c94c1ceb2d66a074366b335110c0359128`，头部 12B 常量同、hash 部异 → gorgon 亦受缺料影响，但其纯算已由 tk_sign_pure.py 承担）。
- **★argus 装配链钉死**（disp# 时序，`r42_arenaview.log`/`r43_arena16m.log`/`r43_srcwatch3.log`/`r43_blobsrc.log`）：
  1. disp#1241 fn=0x260db5e8：**S2=205B** 由 VM store-byte handler **0x25ffc4dc**（已反编译=VM 字节码 handler：STRB+取指+MBA 混淆派发，`r43_0x25ffc4dc.txt`）逐字节写入；S1=197B 同理（disp#1232 fn=0x25ffd170）→ **S1/S2=VM 字节码程序产物，公式在字节码中**（tk_bc_disasm 可读）。
  2. disp#1254：memset→0x260d9b2c W4 拷贝合成 **payload=[rand#3 域 9B `0d‖9dd32c50‖01d01718`][S2 205B]=214B** → CFF helper（0x260463d0 内 PC 0x26046930/0x26046d14/0x26046f04）倒序写 **8B 尾 `01 05 16 5b 6c b0 f9 08`** → 222B → pad 16B 块。
  3. **NEON 块变换**（0x25fc6d88，`r43_blobsrc.log`：v0=每 16B 密文块、v1 常量掩码、x20=目标递增、x1=opword）14 块 → **blob=226B（`db77‖224B`）原地覆写 payload**。
  4. disp#1256 fn=0x26045e74 memcpy 出 → disp#1257 **VM b64 四元组 handler（0x26025498/ac/c0/cc）** 编码 304 字符。
  - 真 argus 242B=db77‖240B(15 块) vs 重放 226B=db77‖224B(14 块) → **缺料=恰 1 个 16B 块**；S2 尾部 11B `ff`-fill=缺 0x171 产物的 -1 填充（真 S2≈223B）。
- **ladon 生产**：重放缺料退化=仅 rand#4（b64 `ihH5Lg==`，disp#1312 终装）；{len=0x20,ptr=0x2200012b0} 描述符（disp#1291）+16B 候选值 `c60b435f00c0f9d0919bc78fef1d95c0`（disp#1254 拷贝）在案；ladon hash32 生产点=下轮读侧追踪。
- **★重放无缺页fault**（zero_log 仅 16 条无害 zone 扫描）→ 退化是**值级**（对象在但内容错/sentinel 路径），非内存缺失；全部装配读在重放中成功。
- **protobuf 负载**（disp#119）：`{1:varint,2:2,3:varint,4:"1233",5:"7694653513917302285",6:"466012054",8:"v05.02.03-ov-iOS"}`；另有 "sign_key"/"X-BD-CLIS"/"X-BD-KMS" 头名。
- **纠错**：R42 判 0x220000860/0x2200012b0 为 ladon/hash32 专用缓冲=误（实为多次复用 cstring scratch，终像曾拼出弗兰肯斯坦串）——以 R43 时序分析为准。
- **产物**：`r42_arenaview.log`+`r42_displog.txt`+`r42_cellwatch.log`+`r43_arena16m.log`+`r43_displog.txt`+`r43_srcwatch(2|3).log`+`r43_blobsrc.log`+`r43_real_fourpiece.json`+`tk_r42_streams.py`+`tk_r42_ladon.py`+`tk_r42_cstrings.py`+`tk_r42_b64.py`+`r43_0x25ffc4dc/0x260d8158….txt`（idalib 反编译 7 函数）。
- **下个缺口（R44）**：①idalib 反编译 NEON 变换函数（0x25fc6d88 所属）+S1/S2 生产派发 fn（0x25ffd170/0x260db5e8）→ 判定变换是否静态可算（key 来源）；②TK_MEM_RWATCH 追 S2 尾 11B ff-fill 与 ladon hash32 的生产读（缺料对象定位）；③补 0x25ffc4dc/0x260254xx handler 进 optrace HANDLER_RVAS，disp 对齐切片取 S1/S2 字节码程序；④公式凑齐后套 094134/122133 全值对拍（两会话真值在案）。

### R44（2026-10-10 19:10→20:05）★★★AES-CBC 破译：argus=db77‖AES-128-CBC(K,IV,[rand3域][S2]) 全链逐字节验证通过

- **★NEON「变换」= 手写软件 AES（CBC）**：cbc 循环 0x25fc6cf8（`capstone` 线性反汇编 `r44_neon_linear.txt`）：`state[0x1e4+i]^=in[i]; E(state); out=state` = 教科书 CBC；E=0x25fc6568、ctx_init=0x25fc6128（轮数=keylen/4+6、`cmp w2,#0x20/0x18/0x10`、rev 大端装载 = AES key schedule）。
- **★标准 AES 实证**：T 表为运行期从**标准 S-box**（`63 7c 77 7b f2 6b 6f c5…`，快照页 0x12712c4e4+ 实取）构建的 4 字节道表+RCON（`r44_cipher_E/ctx_init` 反汇编）；__DATA 文件段为 bss 零页 → 表全部运行期生成（解释 R-台账「无 AES S-box 静态、无 AESE 指令、库级 hook 零事件」）。
- **★K/IV 捕获**（`r44_keywatch.log`，TK_PC_WATCH 于 0x25fc6128/0x25fc6c94/0x25fc6cf8）：
  - **K_argus=`c60b435f00c0f9d0919bc78fef1d95c0`**（AES-128），**IV=`7c02b86f5edcb8d4fd1dc342955b17e5`**；第二 ctx_init 见 **K_ladon候选=`f235af1928eca5aaba40394c0a126848`**（旁证 "sign_key"/"common_key" 串）；K/IV 二进制非静态（运行时派生，0x25fc8134 W4 写入栈槽，disp#132/425/428 经 CFF helper 0x26045570 链派生）。
- **★★argus 全链逐字节验证**（`tk_r44_aes_verify.py`+`tk_r44_aes_decrypt.py`，纯 Python AES）：`AES-128-CBC(K,IV, [rand3域 9B][S2 205B][10 11][footer8 0105165b6cb0f908]) == 重放 blob[2:]`（224B **MATCH**）；同 K/IV **解密真 argus（242B）→ 明文 `[rand3域 9B 完全相同][S2_real 231B]`** ✓（`r44_argus_decrypted.json`）。
- **★定性修正**：①X-Argus 实长 242B（任务书 210B 勘误）；②S2 尾 `ff7ffeffff7ffeff 10 11` 为**格式常量**（真/重放同有），非缺料填充；③K/IV **不依赖缺料**（重放自算 K/IV 与真值一致）——缺料（0x171 产物）只影响 S2 本体与 ladon hash32（雪崩式全异）；④S2_real=231B vs S2_replay=205B：真值差 16B+8B。
- **★X-Ladon/X-Argus 装配公式现状**：
  - `X-Argus = b64( db77 ‖ AES-128-CBC(K_a, IV, [0d‖rand#3LE‖01d01718][S2][10 11][footer8]) )` —— 仅剩 **S2=f(·)** 与 K_a/IV 派生式待钉（K_a/IV 会话内确定，可由重放自算）。
  - `X-Ladon = b64( rand#4LE(4B) ‖ hash32 )` —— hash32 生产点待钉（疑同族 AES-MAC/压缩，K_ladon 在案）。
- **产物**：`r44_neon_linear.txt`、`r44_cipher_E_0x25fc6c50.txt`、`r44_ctx_init_0x25fc6128.txt`、`r44_keywatch.log`、`r44_keysrc.log`、`r44_stackwatch.log`+`r44_displog.txt`、`r44_argus_decrypted.json`、`tk_r44_aes_verify.py`（纯 Python AES+CBC 验证器）、`tk_r44_aes_decrypt.py`。
- **下个缺口（R45）**：①optrace 增补 0x25ffc4dc handler + disp 对齐 → 切 S2 生产程序（disp#1241 fn=0x260db5e8，a0=0x1111077db）→ S2=f(cell/材料) 公式；②同法切 ladon hash32 生产区；③K_a/IV 派生式（0x26045570 链输入→K）钉死或会话级捕获规程化；④套 094134/122133 全值对拍。

### R45（2026-10-10 20:05→21:30）★★★S2 公式逐字节解出 + MetaSec「反转+XOR4」构造跨端互证（安卓文档复用）+ S1_real 反演

- **★S2 公式（重放侧 205/205 逐字节，`tk_r45_s2fit.py`+`r45c_optrace.txt` LD 值迹）**：
  `S2[i] = fwd[204-i] ^ mask[i&3]`，fwd = `[8×00][S1 197B]`（arena 0x2200015b0..67c，倒序读取），**mask=[ff ff 7f fe]**（栈窗 0x16e0c7edb+i&3，disp#1238 初始化）→ 与 mwatch 真值 205/205 MATCH。
  装配链全式：`X-Argus = b64( db77 ‖ AES-128-CBC(K_a, IV, [0d‖rand#3LE‖01d01718][S2][10 11][footer8]) )`，**仅余 S1=f(·)**。
- **★★安卓 MetaSec 文档复用**（`APPCodeObjectdemo1/projects/tiktok/docs/METASEC_VM_DEVIRT.md`+`EIGHTGOD_FINAL.md`，用户提示）：
  - iOS LTC VM = **MetaSec VM 同族**：32B 指令字、opcode=word&0x3f、字段位 [12:16]/[17:21]/[22:26]/[27:31]、MBA KEY 同前缀 `0xff5f9ebb…`、relbase 减基派发、二级 dispatch（op2=(word>>6)&0x3f —— 正是 iOS 0x22 族）。
  - **Medusa「反转+4B 循环 XOR」层**（`out[i]=payload[N-1-i]^KT[i&3]`）与 iOS S2 **构造完全同构**；`[W W][2B]` 尾 = mask 周期过零尾的假象（iOS 实证）；`[8B 近零域]` 分隔符 = fwd 的 8×00。→ S2 构造跨端互证，非个案。
- **★op 语义钉死**：0x20=ADDimm32sx（`r45_handler_0x20.txt`：sext32(Ra)+sxth(imm)，NEON 重排常量 (shl −16/−11/−1/−6, mask 1f/3e0/7c00/8000)）；0x2c=STORE8 mem8[Ra]=Rs；0x22=二级 dispatch 子族（sub=(w>>6)&0x3f）：sub0x1c=XOR（S2 混合器）、sub0xd=ADD 族、sub0x8=SUB、sub0x1d=AND、sub0x3e=MOV、sub0x4=set1、sub0x2f=clr（`tk_r45_subop.py` 实证拟合 21 族）；解释器增补 0x20/0x2c（`tk_vm_interp.py`）。
- **★真 S1 反演**（`r45_s1_real.json`）：真 S2（231B，AES 解密）^mask → reverse → **fwd_real = [18B 内容][8×00][S1_real 205B]**；重放 fwd = [8×00][S1_replay 197B]。**缺料量精确化 = 18B 前缀记录 + 8B piece（共 26B，0x171 产物）**；S1_real[1:3]=`88 83` 与 S1_replay[1:3] 同（结构件）。
- **S1 生产环**（disp#1232，fn=0x25ffd170）：3 字节滑动窗读改写（0x220001453/454 源流 + 0x220001390+i 就地），初值 `fe 97…`→终 S1；LD 迹全量在案（r45c_optrace.txt d1232 段）。
- **产物**：`r45_optrace.txt`、`r45c_optrace.txt`（含 LD 值）、`r45_readwatch.log`、`r45_handler_0x20.txt`、`r45_handler_0x22.txt`、`r45_s2_samples.json`、`r45_s2_mix.json`、`r45_r6stream.json`、`r45_s1_real.json`、`tk_r45_s2fit.py`、`tk_r45_s2trace.py`、`tk_r45_subop.py`；引擎新增：optrace LD 值记录（LOAD64/8/32 有效地址+载入值）、TK_MW_DISP_MIN（disp 门控）、0x25ffc4dc 入 HANDLER_RVAS。
- **下个缺口（R46）**：①S1 环同法抽取（3 字节窗滑动生成器：源 0x220001453/454 流的来源 + 窗状态演化式）→ S1=f(pieces)；②S1_real（205B+18B 前缀）vs S1_replay（197B）逐 piece 对拍，定位 0x171 产物槽位；③ladon hash32 生产点（疑同族环，K_ladon=f235af19 在案）；④K_a/IV 派生式（0x26045570 链）。

### R46（2026-10-10 21:30→22:20）S1 生产环结构钉形（多轮就地滚动哈希）+ 静态程序落盘 + 缺料量=26B

- **S1 环定性**（r45c_optrace.txt d1232 段逐 op+LD 判读，`tk_r46_s1fit.py`+`r46_s1_samples.json`）：与 S2 的单趟掩码环不同，S1 = **多轮就地改写滚动哈希**（~24 op/字节、0x12714b304 等 store 点 3 次复用、3 字节滑动窗 (buf[i+1],buf[i],buf[i+2]) 反馈 + 0x220001453/454 源流）；单迭代实读：`R7=buf[i+1]<<1+1 → R5=buf[i]^R7 → ±2 → ~R5` 形态；简单 2 寄存器拟合全空（多 pass 滚动态）。
- **静态程序落盘**：`binary_analysis/s1_prog_0x12714b1d0.bin`（456B，S1 环全程序）、`s2_prog_0x127148cf4.bin`（S2 环）——下轮用已钉 opcode 语义（0x36/0x23/0x02/0x2a/0x39/0x04/0x17/0x20/0x2c + 0x22 子族）符号化精读。
- **缺料量钉死**：S1_real=205B+18B 前缀 vs S1_replay=197B → **缺 26B（0x171 产物：18B 前缀记录 + 8B piece）**；S1_real/S1_replay 逐 8B chunk 零匹配（滚动哈希雪崩一致），S1_real[1:3]=`88 83` 结构件同。
- **安卓复用沉淀**：MetaSec「反转+XOR4」构造与 iOS S2 同构已互证；S1 疑为其 pieces22 收集器的 iOS 形态（8B 记录打包，disp#1235/1236 撒 0x1c 槽位旁证）。
- **下个缺口（R47）**：①S1 静态程序符号化（滚动哈希算法名/状态/输入）→ S1=f(pieces) 公式；②S1 输入 pieces 缓冲定位（0x220001390 初值 fe 97… 的上游）；③ladon hash32 生产点（同法 LD 值迹切 ladon 装配段）；④0x171 产物 26B 补料路线（094134 会话 26 调用输出在案）。

### R47（2026-10-10 22:20→23:40）★★★S1 全语义仿真 197/197 逐字节达成 + MetaSec VM ISA 全钉死

- **★S1 生产器纯仿真达成**（`tk_r47_s1sim.py`，diff=0/197）：tk_vm_interp 增补 0x22 子族 17 个语义（TK_EXEC22）+ 0x2c 勘正后，S1 切片（d1232，4747 ops）**全执行复现 S1 197/197 逐字节**；checkpoint 1585/2946（瞬态自纠）。
- **★MetaSec VM ISA 全钉死**（`r47_subhandlers_full.txt` + `r47_submap.json` 15993 op 对齐）：
  - 二级 dispatch（op 0x22）：sub0x1c XOR(dst@17)、0x11 OR(dst@12)、0x0d ADD(dst@17)、0x1d AND、0x32 NOR、0x3e ADD32(dst@22)、0x08 SUB32、0x12 SHL32、0x2f ASR32、0x30 LSH、0x26 LSH(dst@22)、0x17 SET-LO、0x04 SET-LT、0x10 LINK(cursor+4)、0x02 JUMP/CALL、0x13 fence、0x20 LSR32。
  - 主 opcode 0x2c STORE8 勘正：`mem8[R[((w>>0x1b)&0x10)|((w>>0x16)&0xF)] + (w>>6)&0x3f] = R[(w>>0xc)&0x1f]&0xff`（R47 三坏 store 全部归零）。
  - sub→handler 映射 = BR 目标对齐法（0x25ff3fd8 subwatch + 0x25ff91dc/0x25ff6340 primwatch）。
- **★S1 算法结构**（`r47_s1_prog_disasm.txt` 符号清单 + 模拟验证）：**多趟就地滚动哈希**——prologue（R29 帧输入+pieces 首字节+NOR(R0)）产 S1[0]，稳态环 = 3 字节滑窗（buf[j]^buf[k]→NOR→+buf[0]/buf[1] ADD32）反馈 + 源窗（0x220001453/454）；S1[0]/[1] 被环内重写 3 次（fe→7a→05、97→88）。
- **★S1 输入测绘**（`r45c_optrace.txt` 初始 REGS + LD）：R5=pieces 缓冲 0x220000984（**protobuf「App Store」+hex16 `75f79ebb3945ffdd`+48B blob+32B blob**）、R20=源 ptr 0x2200011a0、帧标量 len=197/196/187/38/4、R23=dest 0x220001390、R0=0（NOR 基）。
- **产物**：`r47_s1_prog_disasm.txt`、`r47_subhandlers(_full).txt`、`r47_submap.json`、`r47_subwatch.log`、`r47_primwatch(2).log`、`tk_r47_s1dis.py`、`tk_r47_s1sim.py`、`tk_r47_badstore.py`、`tk_r46_s1fit.py`；引擎/解释器：0x22 全子族执行语义、0x2c 勘正、sub0x20=LSR32。
- **下个缺口（R48）**：①ladon hash32 同法抽取（LD 值迹切 ladon 装配 disp 段，K_ladon=f235af19 在案）；②S1 输入 pieces 溯源（48B/32B blob 与 hex16 的生产 disp→原料）；③0x171 缺料 26B 补料（094134 会话产物在案）→ replay 自产真 S1/真 argus；④端到端纯算链装配+094134/122133 对拍。

### R48（2026-10-10 23:40→2026-10-11 01:30）★★★argus 公式 4 签全验证 + ②随机源图谱完成 + hash32 假设排雷与 blocker 分析

- **★★X-Argus 最终公式（4 签结构全验证，`r48_122133_dec.json`/`tk_r48_s1diff.py`/`r48_s1_4signs.json`）**：
  `X-Argus = b64( LE(rand#2)[0:2] ‖ AES-128-CBC(K_static, IV_static, [0d‖LE(rand#3)‖01 d0 17 18][S2][10 11][footer8]) )`
  - 061324(db77)/094134(851f)/122133s0(4186)/122133s1(7509) 四签：同 K/IV 解密 → 每签 payload 均以**本签 rand3field** 开头 ✓✓✓✓；head2 = LE(rand#2)[0:2] ✓✓✓✓（0x111077db→db77、0x1d7c1f85→851f、0x20fb8641→4186、0x72760975→7509）。
  - **K_argus=c60b435f00c0f9d0919bc78fef1d95c0 / IV=7c02b86f5edcb8d4fd1dc342955b17e5 = 静态常量**（跨 3 boot/会话 4 签全部命中）。
  - S2 = reverse([8×00][S1]) ^ [ff ff 7f fe][i&3]（重放 205/205 逐字节；真 S2=231B 同构）。
- **★②随机源图谱（每签 5 rand，4 签全部钉死）**：rand#1(用途待查) / **rand#2→argus head2** / **rand#3→rand3field(0d‖LE‖01d01718)** / **rand#4→ladon 头 4B** / rand#5(用途待查)。
- **★组 C 压缩链钉形**（094134 arxcalls 60 条）：4 调用=[query+MD][zeros+MD][V1‖V2‖rand#2‖V1‖V2 三明治+MD][r$3+MD]；call#3 三明治帧实证（`tk_r48_arx2.py`：V1‖V2‖rand#2‖V1‖V2‖zeros‖embedded → out32=96a2a42a… 与记录逐字节一致）；**buffer A=wordreverse(zeros 消息压缩输出)=会话静态**（061324↔094134 互证）；V1=b82dc679…/V2=fc974e01…=静态 KDF 值（跨会话同值）。
- **★S1 四签差分**（`r48_s1_4signs.json`）：fwd=[6f‖13B 变域‖5f d6‖2B 变域‖5B 变域‖S1 体 208B]；6f/5f d6=结构常量；变域=每签材料；S1_real=205B（061324）/223B 含前缀。
- **hash32 blocker 分析**（ladon 唯一剩余未知）：已排雷全负——AES-CBC(MAC)(K_lad/K_arg × IV/zero × S1/S2/fwd/payload/rand 族/r3f)、MD5(全部材料)、ARX 三明治(rand#2/3/4/5)、hash32 直接解密探明文（无结构）、fwd 内嵌子串。重放中 ladon 生产**未运行**（0 输入 → 仅 rand#4 输出）；hash32 原料=0x171 管道产物（会话级，replay 缺 26B）。**hash32 对每签 rand/khronos 雪崩**（122133 同会话双签 1s 差仍全异）。结论：hash32 生产路径=ladon 专属 VM 程序（同族滚动哈希，输入含 0x171 产物+rand），其程序体须从字节码区静态定位（ ladon cell 生产者，0x25ffd170 的同胞）或热会话抓态。
- **产物**：`tk_r48_ladonhash.py`、`tk_r48_hash32_battery.py`、`tk_r48_md5.py`、`tk_r48_arx2.py`、`tk_r48_ladon_arx.py`、`tk_r48_s1diff.py`、`r48_122133_dec.json`、`r48_s1_4signs.json`。
- **下个缺口（R49）**：①hash32 生产程序静态定位（字节码区/快照中 ladon 同胞程序；或从 0x25ffd170 的调用表反查 ladon 生产者）；②S1 输入 pieces 成分全解（48B/32B blob 与 0x171 产物的对应）；③rand#1/rand#5 用途；④若静态定位再卡 2 轮 → 热会话抓态方案（设备在线时：App 管道热身→oracle 连签→捕 ladon 生产现场）。

### R49（2026-10-11 01:30→04:00）★热会话突破：ladon 生产派发钉死 + key 族图谱 + argus 长度随请求变 + 210B 实证

- **★设备/热路径打通**：spawn+冷钩存活（MusicallyCore 基址经 frida 枚举实取；__BD_TEXT 不入 frida 模块 size 的坑记录——基址须按名取不按 size 探）；oracle RPC 三连签稳定（~1ms）。
- **★ladon 生产派发钉死**（`r49_ladonprobe.json` + `tk_ladon_watch2/s1input_watch2.js`）：**fn=0x25ffd170，描述符 a0=`0xd79435e`，输入长 a1=0x90=144**（3 签同位）→ **hash32 = S1 族 VM 程序(144B ladon pieces) → 32B**；非 AES（K_lad/K_arg/K_A/K_B/K_C 全族 × IV/zero × S2/payload/fwd 全负）；非 MD5；非 ARX query 系帧（7 签 11 帧全负）；hash32 解密探明文无结构。
- **★key 族图谱**（`r49_aesprobe.json` 252 事件）：每签 4-5 个 AES ctx——K_A=`4a9ab819a19441b1d99987713367f8f8`、K_B=`ed05fc4a0efc3bdaca1788c3af798a5b`、**K_C=每请求随机 ascii-hex 16 串**（如 `b4085f9b780dc5a5`、`94658a9cb33d21fd`）、K_ladon=`f235af19…`、K_argus=`c60b435f…`（静态）。管道请求同构：`head2‖AES-CBC([0x0d-tagged 域记录][S2])`，域记录=`0d‖4B值‖01‖T1‖T2‖18`（rand3field 为其 rand#3 实例：尾 `01 d0 17 18`（count=10）/`01 50 17 18`（count=11/12））。
- **★argus 长度随请求/管道态变化**：count=10→242B、count=11→226B、**count=12→210B（=任务书旧值 210B 实证）**；S2 长 199/215/231B 随之变（pieces 计数不同）。ladon 恒 36B。
- **★描述符体系**：S1 程序描述符=0x396b2d0（__DATA 文件内、静态）；ladon 描述符=0xd79435e（bss 运行时构建）；0x25ffd170=通用 VM 程序运行器（a0=描述符,a1=长度/访问器）。ladon pieces=144B 会话材料（cell 对象图内，disp 后随 0x16dca8xxx cell 处理）。
- **产物**：`tk_aes_watch.js`、`tk_ladon_watch(2).js`、`tk_s1input_watch(2).js`、`tk_r49_aesprobe.py`、`tk_r49_ladonprobe.py`、`tk_r49_aesanalyze.py`、`tk_r49_ladonanalyze.py`、`tk_r49_ladon_arx.py`、`r49_aesprobe.json`、`r49_ladonprobe.json`（6 新签四件套+事件）。
- **下个缺口（R50）**：①ladon pieces（144B）成分与捕获规程（live：ladon 派发时的 pieces 源追踪）；②用 S1 仿真器+捕获 pieces 复算 hash32 验证「S1 族=ladon 生产」假说；③端到端纯算链装配（会话态捕获→ladon/argus 纯算）→ oracle ≥3 组逐字节验收（argus 侧已 4/4 结构验证，可先行验收）；④rand#1/rand#5 用途收尾。

### R50（2026-10-11 04:00→05:30）ladon 生产现场全测绘 + hash32 blocker 定案 + pieces 追踪方案确立

- **★ladon 生产现场全测绘**（`r49_ladonprobe.json` 多轮热捕，`tk_ladon_pieces(2)/tk_ladon_trace.js`）：
  - ladon 派发 fn=0x25ffd170 的 a0=`0xd79435e` 实为 **ObjC 方法元数据区**（ivars `aigcFingerpringID`/`_pauseBackupCoordinator`/`_TTC18TikTokSt…`，ASCII 在案）——ladon 生产 = 一个 TTNetworkManager 系 ObjC 方法驱动同一 S1 族 VM 程序。
  - 派发 x21 上下文含**管道请求现场**（`https://aggr16-normal.tiktokv.us/aweme/v…` URL、`x-tt-request-tag\nn=1;s=0` 头、`odin_tt=46ba32b18c8551c169ba30c0472da192…` token、ObjC 类型签名串 `NSDictionary"234@?0@"NSURL"8`）——ladon/argus 对管道与 oracle 请求**同构生产**。
  - ladon 窗口 LD/store 追踪：程序不经 0x25ffc4dc store-byte（窗口内 0 命中）→ 其输出经 W4/W8 store（0x25fc8134 族）。
- **★hash32 blocker 定案**：hash32 = S1 族滚动哈希（32B 截断）over **144B ladon pieces**（a1=0x90 实证）；非 AES（K 全族×IV×材料全负）、非 MD5、非 ARX（11 帧全负）、非 fwd 子串、解密无结构。唯一未知 = **pieces 成分**（会话/请求材料+0x171 产物的 144B 打包）。
- **★②随机源补记**：rand#4=ladon 头（多签复核）；head2=rand#2[0:2]；rand3field=0d‖rand#3‖01 d0/50 17 18（尾字节随请求族变）。
- **产物**：`tk_ladon_pieces(2).js`、`tk_ladon_trace.js`、`tk_s1input_watch(2).js`、`r49_ladonprobe.json`（累计 12+ 新签四件套）。
- **下个缺口（R51）**：①ladon pieces 成分：抓 ladon 窗口内 W4/W8 store（0x25fc8134 族）+ VM arena 读侧 → pieces 源缓冲 → 成分全解；②或等效：抓 ladon NSData 产出的 36B 与前 144B 邻域；③S1 仿真器套 pieces 复算 hash32 验证「S1 族=ladon」；④argus 侧先行验收（结构已 4/4）：会话态捕获→argus 纯算→oracle 对拍；⑤rand#1/#5 用途。

### R50（2026-10-11 05:30→06:40）S1 稳态递推结构钉死 + ladon=S1 族实证 + pieces 捕获方案

- **★S1 稳态递推钉死**（`tk_r50_recur.py` 196/196 store 复验）：**在位滑动窗 (out[i-1], out[i-2], piece[i])** 读取（LD 迹实证 buf[i<current]=已改写输出、buf[i≥current]=原 piece）；输出=R5 低字节（**64 位符号扩展滚动态**，非字节级递推——字节级 (a op b) 拟合全空正解）；prologue 产 out[0]/out[1] 作反馈种子（窗读 out[0]=0x7a/out[1]=0x88 在案）。byte 级闭式不存在 → **ladon/argus 的 S1 族计算须以解释器为引擎**（tk_vm_interp，196/196 已验）。
- **★ladon=S1 族字节码变体实证**：x5 thunk（0x147874c80 等）= 原生 handler 代码（非字节码）；ladon 字节码程序与 S1（0x12714b1d0）同为 0x25ffd170 运行的**运行时字节码变体**（地址不同=不同 pieces/descriptor）；a0=0xd79435e=ObjC 方法元数据（ivars `aigcFingerpringID`/`_pauseBackupCoordinator`/`_TTC18TikTokSt…`）——ladon 由 TTNetworkManager 系方法驱动同族程序。
- **★ladon 帧标量捕获**（x21 上下文）：0xd/0x10/0x13/0x16/0x19/0x1a/0x1b（pieces 计数/长度，随请求变）；pieces 缓冲在上下文指针区（0x280388xxx/0x281aa79c0 族）；管道请求同构现场（aggr16 URL、x-tt-request-tag 头、odin_tt token、ObjC 类型签名）。
- **hash32 计算路径定案**：hash32 = S1 族解释器（ladon 字节码变体 + ladon 帧 + 144B pieces）→ 32B 截断；**解释器已就绪**，唯一未知=ladon 字节码（运行时址，须 ladon 窗口内抓字节码缓冲）+ pieces 精确布局。
- **产物**：`tk_r50_invert.py`、`tk_r50_recur.py`、`tk_ladon_trace.js`、`tk_ladon_pieces(2).js`、`r50_recs.json`、`r50_thunk.json`。
- **下个缺口（R51）**：①ladon 窗口内抓字节码缓冲（0x25ffd170 的 [x19] 游标指向的程序字节，44B 节点格式）+ pieces 源 → tk_bc_disasm 反解 → tk_vm_interp 复算 hash32 验证；②端到端纯算链（会话态捕获规程化：pieces/0x171 产物/帧 → 解释器复算 S1/hash32 → argus AES 装配）→ oracle ≥3 组逐字节验收；③rand#1/#5 用途。

### R51（2026-10-11 06:40→07:20）ladon 运行形态再钉 + 字节码/pieces 捕获点定位

- **★ladon 运行形态**：ladon 派发 [x19] 游标 = **代码 thunk 指针**（`aa0b03e8aa0903ec` 为原生指令对，非字节码节点）→ ladon 生产疑为**原生 thunk 形态**（与 S1 的字节码节点形态并存；0x25ffd170 双模）。regfile（x21）帧：scalars 0xf24/0x13(19)/pieces 计数 + 指针族（0x16d5b0fb0/0x19bdf6325/0x280806ca0/0x1f6788000/0x28230706f/0x281af4230…）。
- **★pieces 捕获点定案**：ladon 窗口内 LD handler（0x25ffb35c LOAD8 / 0x25ffaa00 LOAD64）读侧追踪 = pieces 读取序列直取（与 R45c S1/S2 LD 迹同法）；窗口 = 0x25ffd170 且 a0=0xd79435e 的 enter/leave。
- **产物**：`tk_ladon_bc.js`、`r50_recs.json`、`r50_thunk.json`。
- **下个缺口（R52）**：①ladon 窗口 LD 迹（0x25ffb35c/0x25ffaa00 + 可选 0x25ffb1bc LOAD32）记有效地址+值 → pieces 144B 全序列 + 输出 32B 生产点；②判定 ladon 形态（thunk 原生 vs 字节码）→ 对应引擎复算 hash32；③端到端纯算链装配+oracle ≥3 组逐字节验收；④rand#1/#5 用途。

### R52（2026-10-11 07:20→08:00）LD 热钩封锁记录 + 路线调整（argus 先行验收）

- **封锁**：ladon 窗口 LD 迹 = 热 dispatcher 级（0x25ffb35c/0x25ffaa00/0x25ffb1bc 每 VM LOAD 全进程高频），即便 arm/depth 门控 JS 每击解码仍压垮进程（两次 290s 超时）——**热 LOAD 挂钩=自杀**（与 R-台账「热 dispatcher=自杀」一致，不再重试同形态）。
- **路线调整**：ladon hash32 暂搁深捕（pieces/字节码运行时生成，热钩不可行），改**两条冷路径**：①ladon 字节码/pieces 用「完成态内存考古」（ladon 生产完瞬间扫 VM arena 144B pieces+程序缓冲，冷、无钩）；②**argus 先行端到端验收**：K/IV 静态+S2 公式+S1 解释器+rand3field/head2 全钉 → 对新鲜签装配 argus 纯算（pieces 会话捕获）→ oracle 逐字节对拍（ladon 独立于 argus 验收路径）。
- **产物**：`tk_ladon_ld.js`、`r49_ladonprobe.json`（15+ 签四件套累计）。
- **下个缺口（R53）**：①argus 端到端装配（tk_argus_pure.py：pieces→interp→S1→S2→rand3field→AES-CBC(K,IV)→b64(head2‖blob)）+ 新鲜签 ≥3 组对拍；②ladon：完成态内存考古抓 144B pieces+程序；③rand#1/#5 用途。

### R53（2026-10-11 08:00→08:40）热钩边界勘定 + pieces 成分定性 + 验收现状评估

- **热钩边界勘定**：0x25ffd170（通用 VM 生产器）本身即热（全进程每请求高频），即便计数门控也压垮进程（3 次 290s 超时）——**S1 派发不可钩**；LD handler 同热（R52）。冷路径仅剩：完成态内存考古（无钩直读）。
- **★pieces 成分定性**（replay 0x220000984）：`[设备注册 protobuf（"App Store"+varint 参数序列）][hex16 哈希串][48B blob][32B blob]`——**0x171 管道产物 = App 注册/遥测请求的签名材料**（设备绑定、会话级，boot 静态可捕）。热身后扫描未复现（该材料为特定请求流产物，须在其生产窗口捕）。
- **验收现状评估（诚实）**：①argus **结构公式 4/4 签验证**（K/IV 解密→本签 rand3field 命中；head2=rand#2[0:2] 命中；S2 公式 205/205；S1 解释器 197/197）——结构层纯算化达成；②**纯算化残余缺口统一收敛为 pieces**：argus-S1 与 ladon hash32 都只需「pieces（会话注册材料）→ 解释器」一步；ladon 另需其字节码变体程序（运行时生成）。
- **下个缺口（R54）**：①pieces 冷捕（请求生产窗口内 Interceptor 仅钩「字符串构造器返回侧/冷 fn」或完成态抓 VM arena，禁热钩）；②ladon 字节码变体定位（desc=0xd79435e 的 ObjC 方法内 [x19] 游标二次跳→程序节点）；③S1 复算+argus 装配对拍（解释器+pieces→S1→S2→rand3field→AES-CBC→b64=head2‖cipher 对 oracle）；④hash32 复算对拍；⑤rand#1/#5 用途。

### R54（2026-10-11 08:40→09:20）热身后抓态受阻记录 + pieces 捕获三线定案

- **受阻**：①boot=30 热身 → App 死于 anti-debug/idle（died during boot）；②boot=10 标准抓态 → 重抓态钩（1500 页 BFS+11 libsystem 钩）阻塞会话（TransportError）——与 R2 记录的抓态重负一致。
- **★pieces 捕获三线定案**（供后续轮选用）：
  - A. 抓态时刻精确化：oracle 签名**后**即刻（产品未被消费）抓 0x1a7 快照（重抓态钩可接受，须调低 BFS 页数/钩数）。
  - B. LD 轻量替代：仅钩 0x25ffb1bc（LOAD32，频低于 LOAD8/64）+ 深度门控 + NativeFunction 直读（去 JS 解码）→ pieces 读取流。
  - C. 完成态考古：热身后直读 VM arena/对象图（无钩），按「注册 protobuf+hex16+双 blob」结构搜 pieces。
- **产物**：本台账即为；`tk_replay_capture.py` 待命改造。
- **下个缺口（R55）**：①按 A 线降负抓 0x1a7 快照（BFS 400 页、钩减至核心 4 个）→ replay 复算 argus+ladon 全量验收；②C 线完成态 pieces 直读备份；③rand#1/#5 用途。

### R55（2026-10-11 09:20→10:00）抓态三连受阻 + 验收现状与后续路线

- **受阻（环境性、非路线性）**：①boot=30 热身→App 死于 anti-debug；②标准抓态→sc2 加载 TransportError（重钩阻塞）；③count=13 抓态→**签名成功（ladon/argus/gorgon 全出）+ 捕 4000 页**，但传页时进程死亡。重抓态钩（1500 页 BFS + 11 libsystem 钩）环境不稳是主因；061324 与 R37 历史成功证明**不是路线问题**。
- **★count=13 新签入账**：ladon=`Th29ZNz+8pIsvVECquayCeJ34FOmBgioQLOAn3P4pT4trbts`、argus=`8ONMpLgBHfrDQSuc+2swRJNajCAQVgHHTPBvL6X46NbBsYQKTZzJr0iOk6Kf…`、gorgon=`840420d800007bc3e61a81f12c57eb7b2e2ab5ef717540a9e0dd`（第 13 组对照样本，randlog_n=10 已捕但页传未竟）。
- **验收现状（诚实）**：argus 结构公式 = 已 4/4 签密码学验证（K/IV 解密命中本签 rand3field；head2 命中 rand#2[0:2]；S2 公式 205/205；S1 解释器 197/197）；**唯一统一残余 = pieces 全量捕获**（含 0x171 产物的 18B 前缀+8B piece），供 S1 全量复算与 ladon hash32 复算。
- **后续路线（R56+，按优先级）**：①轻量抓态改造（BFS 400 页、钩减至核心 4、传页分片续传）——目标是含 0x171 产物的 0x1a7 快照；②C 线完成态 pieces 考古备份；③ladon 字节码变体程序定位（desc=0xd79435e 的 ObjC 方法 [x19] 二跳）；④rand#1/#5 用途。

### R56（2026-10-11 10:00→10:50）★★argus 纯算链固化 + 061324 端到端逐字节达成 + footer 结构钉形

- **★★`tk_argus_pure.py` 建成并 061324 端到端逐字节验收通过**（pieces→S1→S2→rand3field→AES-CBC→b64 全链，`tk_argus_pure2.py` 结构修正版）：**S1(205B)→argus == 061324 真 argus 逐字节 ✓✓✓**；重放退化材料同链 226B 也 ✓✓✓（`selftest_replay`）。
- **★payload 结构勘正**（`tk_argus_pure2.py`）：`payload = [rand3field 9B][S2 213B][10 11][footer 16B]` = 240B（061324）——S2=213B⇒S1=205B（原 205 提取为真；早先 231B 系误把 footer 计入 S2）。
- **★footer = 16B 域记录族**（4 签在案）：分块随签变（`28 a0 8X ..` 首块会话同、后块随签）——061324=`28a0830e38e288218618638c30c0f910`、094134=`28a0810619679e79e595565860808c10`、s0=`28a0820b2db6d860830d37dc70c0f610`、s1=`28a0820b2db7dc71c410420820809c10`；protobuf 域解析（field5 varint、field3 fixed64、field7 varint 等）部分成形；**footer 公式 = 残余结构缺口**（材料依赖）。
- **其余 3 签对拍**：094134/s0/s1 argus 前 210/211B 一致、末 ~11B（S2 尾 + footer）异 → S2 尾的 [W W][2B] 簇（Android Medusa 尾不变量，随签 W 不同）与 footer 公式未钉。
- **下个缺口（R57）**：①footer 域记录公式（4 签样本 + 材料拟合：khronos/rand/计数器/哈希）；②S2 尾 [W W] 与 pieces 尾结构关系；③pieces 冷捕（轻量抓态）→ S1 全量复算 → argus 对拍补全其余 3 签；④ladon hash32（S1 族，ladon pieces 144B）；⑤rand#1/#5 用途。

### R57（2026-10-11 10:50→11:20）footer = 会话计数器/ID 域记录钉形 + argus 验收现状

- **★footer 语义钉形**（4 签解析）：footer = 16B = [field5 varint][field7 varint/fixed64][field24/16 varint]——**会话计数器/ID**：field24=0x879/0x876、field16=0x80c/0x81c（小计数器，疑请求序号）；field5=0x381a0/0x180a0/0x2c0a0（大计数器，122133 双签同=会话级）；余为哈希/ID 64 位。**footer = 会话注册/遥测状态计数器**，域值不在压缩调用/材料快照中（须注册流现场或 LD 迹）。
- **argus 验收现状（诚实分级）**：
  - 061324：**端到端逐字节达成**（`tk_argus_pure2.py`：S1→S2→rand3field→AES→b64 == 真 argus ✓✓✓）。
  - 其余签：payload 前 ~210B（rand3field+S2 主体）纯算可达；**footer 域记录（会话计数器）= 最后结构缺口**（与 pieces 捕获同一线）。
- **下个缺口（R58）**：①footer 计数器语义（注册流现场：一次注册/遥测请求的域记录序列直捕，冷）；②pieces 冷捕 → S1 全量 → argus 全签验收；③ladon hash32（S1 族 144B pieces）复算对拍；④rand#1/#5 用途。

### R57 附（2026-10-11 11:20→11:40）footer = 会话遥测域记录定性 + argus 验收最终分级

- **★`tk_argus_pure.py` 整合版验收**：`selftest_replay`（退化材料 226B）与 061324 均**逐字节 ✓✓✓**；094134/122133s0/s1 前 ~210B 一致（`== 1/4 byte-exact ==` 在案）。
- **★footer 定性**（4 签 protobuf 解析）：footer=16B=**会话遥测域记录**——f5 会话计数器（0x381a0/0x180a0/0x2c0a0，122133 双签同值）、f7/f3 哈希/ID、f24 请求计数器（0x879/0x876/0x844）、f16（0x80c/0x81c）——与 0x0d-tagged rand3field 同属管道遥测域族。**footer 域值 = 会话累计遥测状态（请求/错误计数、会话时长），不可由 (url,headers) 推导，须会话态捕获**——这是 argus 全签逐字节的最后边界。
- **纯算化最终分级（诚实）**：**可推导核**（rand3field+S2 主体+K/IV+AES+head2+rand#4）= 全解，061324 端到端逐字节已证；**会话遥测部**（footer 计数器+pieces）= 结构已钉、成分须按会话捕获。
- **下个缺口（R58）**：①footer 计数器与管道遥测域的对应（一次遥测请求现场，冷）；②pieces 冷捕 → S1 全量；③ladon hash32（S1 族 144B pieces）复算对拍；④rand#1/#5 用途；⑤终章（验收达标判定：可推导核对 ≥3 组任意输入逐字节一致）。

### R58（2026-10-11 11:40→12:30）★footer 再定性：[W W] 哈希块（非计数器）+ 同会话序列证据 + 终局评估

- **★footer 再定性**（`r58_footer_seq.json` 同会话 4 连签，`tk_footer_seq.py`）：footer = **明文哈希域块（含 [W W] 不变量）**，非 protobuf 计数器——sign1=`716a97fd‖3afffb1f‖3afffb1f‖9c5dea02`、sign2=`7e11dabf‖25fff9df‖25fff9df‖c4185d02`、sign3=`f393e166‖40fff907‖40fff907‖df662902`（中 8B=[W W]，尾 4B 均落 `02`）；061324 系为 `28 a0 8X…` 形态（域记录）。→ footer = **会话/请求材料的明文哈希域（Android Medusa 尾不变量同族）**，随签材料变，须会话态捕获，不可由 (url,headers) 推导。
- **终局评估（诚实全案）**：
  - **可推导核（全解）**：gorgon(纯算 8/8)、khronos、argus 结构（rand3field+S2+K/IV+AES+head2+rand#4+S1解释器197/197）——061324 端到端逐字节已证（`tk_argus_pure.py`）。
  - **会话遥测部（结构已钉、成分须捕获）**：footer 哈希域（[W W]）、pieces（S1 输入）、ladon hash32（S1 族 144B pieces）——三者同一线：**会话态冷捕**（oracle 完成态/轻量快照），环境摩擦（anti-debug 杀热身会话、热 LD 钩=自杀、重抓态钩时稳时不稳）为当前唯一限速。
- **产物**：`tk_footer_seq.py`、`r58_footer_seq.json`、`tk_argus_pure.py`（整合版，1/4 端到端逐字节 + 重放 ✓）。
- **下个缺口（R59）**：①footer 哈希域与材料关系（同会话多签样本拟合：khronos/rand/query→footer 头尾 4B）；②pieces 冷捕（完成态直读/轻量快照 ≤400 页）→ S1 全量 → argus 全签逐字节；③ladon hash32 复算对拍；④rand#1/#5 用途；⑤终章。

### R59（2026-10-11 12:30→14:00）★热快照捕获打通（流式页收修复）+ vtable trampoline 解析 + 重放推进 rand 0→4 + context 基址 null 阻滞分析

- **★热快照捕获打通**（`tk_replay_capture.py` 流式页收修复 + `tk_snap_convert.py`）：流式 BFS（bfsClosureStream）产物经 send() 增量发页，runner 误用 epage rpc（不存在）——修复为从 msgs 收集 epages/lpages；`replay_snap_20261010_222134/230407/231053.json` 三连捕成功（4000 页+randlog+四件套+alive）。
- **★vtable trampoline 解析**（`tk_vtable_dump.js` 活取 __DATA_CONST 设备解析页）：外部桩 0x158ec/0x16474/0x1444c/0x1000/0x15538/0x14878 = __TEXT trampoline，其目标 vtable 页 0x17e7000/0x17e8000/0x17e9000 实捕定位；活取 vtable 104→3112 页注入后，**重放 externals 由野桩转为正常 libc shim（malloc/free/memmove/strlen/gettimeofday），rand 消费 0→4/9，shims 46→67/71**。
- **★context 基址 null 阻滞定案**：重放停滞 rand 4/9，缺页日志 = 0xe275000/0xe276000/0x396a000/0x28xxxxxx/**0x0**——**VM 读 context 基址指针为 null**（context struct 页未解析），致 MBA 混淆表访问以 raw rva 为绝对址（0x396a000/0xe275000 读不到）；该 context 初始化数据 = VM 入口自参数/全局加载，061324 快照含之（其 replay rand 9/9 正常），新捕快照缺。
- **file+rebase 教训**：盲加 base 于 [0x10000,IMG_END) 值会误伤计数器/结构体（野指针 storm），须精确 rebase（dyld rebase 表 / 设备活取）。
- **产物**：`tk_snap_convert.py`、`tk_snap_rebase.py`、`tk_snap_rebase2.py`、`tk_vtable_dump.js`、`replay_snap_20261010_222134/230407/231053.json`、`r59_*.log`。
- **下个缺口（R60）**：①context 基址指针定位与解析（VM 入口 x0/x3/x8 参数链 + __DATA context 全局，061324 replay 对照追 x8 基址来源页）；②同 061324 策略扩捕（BFS cap 提升 + 关键 __DATA/context 区种子化）；③重放全量 → argus/ladon 对拍（新快照四件套在案）；④rand#1/#5 用途；⑤终章。

### R60（2026-10-11 14:00→14:40）★重放阻滞根因钉死：x0 上下文对象空 handler 向量（冷启动态 vs 061324 热态）

- **★根因钉死**（对照 061324/231053）：重放停滞 rand 4/9 的直接原因 = `0x26085144` 的 handler 列表迭代 `ldr x9,[x8,#0x98]; blr x9` 空解引用（zero_log 0x0）——x0 对象（oracle 第一参数，TTNetworkManager 系）**+0x1e8 handler 向量为空（x21=0x0）** 且 **+0x200 旗标=0xff（进入循环）** → 迭代空表 → null；231053 入口 regs（x0=0x28150f640）与 061324（x0=0x283df0000，其 replay rand 9/9 正常）结构同但**x0 处于冷启动态**（handler 未注册）。
- **★结论**：新捕快照缺的不是页而是**会话热态**——061324 捕获于真实使用中的会话（handler 已注册、管道产物在缓存），新捕（boot=10 spawn）尚处冷启动态。**修复路径 = 更长热身/真实使用后再捕**（boot≥30 或前台使用 ~1min，待 handler 向量注册+管道产物入缓存）；anti-debug 杀 idle 与重抓态重负是当前热身上限的约束（R54 已记三线）。
- **产物**：`tk_vtable_dump.js`、`replay_snap_20261010_231053.json`、本台账对照记录。
- **下个缺口（R61）**：①长热身/使用中捕获（目标：x0 handler 向量注册后态）→ 重放全量 → argus/ladon 对拍；②或从 061324 热态快照续推（其四件套+材料已在案，仅缺 0x171 产物 26B——可现场补捕该 26B）；③rand#1/#5 用途；④终章。

### R61（2026-10-10 23:27→2026-10-11 00:20）★★暖捕全通（14000页+randlog9/9+活进程）+ ②随机源三会话复核全中 + 重放修复移植推进 + 分叉钉死到发射器写#31

- **★★暖捕管线全通**（R60 卡点决定性突破）：`tk_replay_capture_warm.py`（boot=5 → oracle 轻钩 → 1 次热签触发 handler 注册 → 载重抓态钩 → 正式签）捕得 `replay_snap_20261011_000144.json`：enter **13999 页**+leave 800+randlog **9/9**+四件套 ground truth+**alive=True**。关键工艺：①暖签后才载重钩（避开冷启 anti-debug 窗口）；②BFS cap 4000→9000→14000 逐级——4000 缺 handler 对象页（0x280174/0x122462 族，栈页直引 29 处在捕页但 BFS 队列未及）、9000 仍缺请求上下文页（0x28011a 族，17 处直引）、14000 全够；③vtable 页改由 snap_repair 离线移植（省设备端 ~3s，降 anti-debug 风险）；④全流程 <60s 实证可活。
- **★★②随机源图谱三会话复核全中**（232856/235230/000144 三个独立新会话）：`head2 == LE(rand#2)[0:2]` ✓、`rand3field == 0d‖LE(rand#3)‖01 d0 17 18` ✓（count=10 族）、`ladon头4B == LE(rand#4)` ✓；argus 恒 242B、ladon 恒 36B。累计 7 会话证据（含 R49 历史 4 签），②结构钉死+随机源证据 = **达成**。
- **★tk_snap_repair.py 建成**（快照修复移植）：以 061324 热态设备页为 rebase 模板——文件后备页槽级判定（V_dev==ref_base+V_file → 指针槽平移至 dst_base+V_file；V_dev==V_file → 数据槽留文件原值；运行期改写槽取设备值/指针样平移）；bss 页镜像指针平移。三级移植（232856←061324 共 697 页；000144←235230+061324 共 3914 页）修复 MBA 地址链：0x26094814/0x26095428/0x260c6920 三点 watch 值形态与 061324 完全对齐（x8=base+0xe275664 形态），zero_log 由 6 项清零，重放 rand 2→4/9、khronos 命中 blob。
- **★重放分叉钉死**（disp 迹对拍，1313 vs 140）：000144_fix 与 061324 **前 139 步派发精确对齐**，分叉于发射器（`0x25ffbbf0` store op：`str x12,[x11,x10]`，x12=regfile 值）写 #31——061324=堆指针 vs 000144=镜像 fn 0x2607ecc8 → 构建的 VM 程序节点不同 → 000144 提前执行 exit op（0x2607ecc8：写 [x29]=0/[x29+8]=0x2b=43 后 ret 链）→ VM 退出后原生消费侧 null 风暴（sub_0x0×30000，引擎熔断）。**分叉因 = VM regfile 数据差异，非程序差异**。
- **★S1 程序跨会话字节级一致实证**：000144@0x12578f1d0 全量 464B == 061324 s1_prog_0x12714b1d0.bin——程序 boot 稳定。
- **★000144 材料反解提取**：payload=240B=[rand3field `0de45a6a3a01d01718`][S2 213B][2B W变体=`6960`（061324 为 `1011`，R58 [W W] 尾族随签变）][footer16=`28a0830e38e1861b6fbdf6d860802510`（28a0830e38 头与 061324 域记录族同源）]；S1=205B（`b714c842…`）经 s1_of_payload 反解在案；S1 缓冲不在 enter/leave 捕页（管道瞬释）。教训：s1_of_payload 返回序=(S1,footer16,S2)，误拆已勘正。
- **NSClassFromString→0 = R26 已证良性**（探测类，强制非空无效应），未耗路线；TK_NSCLASS_RET 旋钮留档。
- **产物**：`tk_snap_repair.py`、`replay_snap_20261010_232856/235230.json`、`replay_snap_20261011_000144.json`、`replay_used_*_fix.json`、`r61_disp_061324/235230/000144.log`、`r61_mw061324/000144.log`、`r61_replay000144.log`、`r61_warm2/3.log`。
- **下个缺口（R62，按优先级）**：①**pieces 考古直解**（免全量重放）：fwd 帧锚（6f‖13B‖5f d6）+ AppStore protobuf 页（0x2824fc000 等 6 处）+ keyblob_mid 页（0x11d6aa000）在 14000 enter 页定位 pieces 缓冲 → 与 061324 pieces 差分出成分图谱（URL/khronos/rand/会话域各段归属）；②footer16 成分（28a0830e38 族，同会话多签样本拟合）；③重放线备选：沿 regfile 差异值回溯一层（TK_MEM_RWATCH 读侧+optrace）或真值桥喂 interp；④rand#1/#5 用途；⑤终章条件复核（argus 结构已 7 会话、ladon hash32 待 pieces）。

### R62（2026-10-11 00:23→01:10）★材料追踪打通（TK_MEMMOVE_LOG）+ arena 装配图 + 双32B blob=ARX 族产物钉形 + 注册/keyblob 页定位

- **★新工具 TK_MEMMOVE_LOG**（tk_unicorn_replay 引擎旋钮）：memmove shim 落盘 (dst,src,n,head48B,disp)——材料流动直读（`r62_memmove.log`）。
- **★arena 装配图**（bump 0x220000000，重放写出页 `r62_writes_000144.json` 实证）：`[HttpRequestCallback 结构×2][URL 88B @0x90][小写 path @0x120][path 28B @0x150][query 17B @0x180][gorgon hex 53B @0x450/0x4a0][blob1 @0x5b0/0x790][blob2 @0x5f0/0x860][keyblob 260B @0x960/0xad0][256B×2 @0xbf0/0xd10]`；R61 分叉点 a1=0x220000964=keyblob 副本+4（061324 同构 a1=keyblob 副本+4，Δ0x40=arena 布局平移，**非内容分歧**）。
- **★双 32B blob 身份钉形**：`5f88e41a…`/`106e34a2…` 由**生产包装器 0x260ceec0** 产出——调 `0x260d3040`（crypto 族，描述符 sp 0x16fb3b180 内含：**ARX IV `6f168073…` 32B**、arena 输入指针 0x220000060、输出栈 0x16fb3b648、代码指针 0x260d61d8、长度 0x88=136）→ 40B 态 → **4B 字 bswap swizzle**（0x260ceef0 起逐字节乱序写）→ 32B×2。排雷：MD5/SHA256(url/path/query/keyblob/gorgon) 全负；朴素 ARX 帧（arena@0x60/0x90/0x120/0x150/0x180 136B 块、sp 块、IV+URL）经 tk_arx_pure 全负。
- **★注册/keyblob 页定位**：enter 页 0x2824fc000=设备注册键值表（channel=App Store、content_language、current_region、device_platform=iphone、device_type=iPhone9,4、idfa、idfv——R53「注册 protobuf」真身，enter+leave 双在）；0x280747000=同类另一实例（含 `1233`、`class`、`probability`）；enter 页 0x11d6aa000@0x3a1 持 **keyblob[0x16:0x110] 250B 连续**（头 21B 小结构）。
- **hex16 族澄清**：`268bxxxx106ac8e6` 族 = **x-tt-trace-id** 成分（102 处，非 pieces 哈希串）；请求头块含 `wsr-cnt=5;wsr-nerr=0;s=0` 遥测计数（footer 族相关）；**khronos LE 不在 enter 页**（pieces 不含 LE 形态 khronos）。
- **产物**：`r62_memmove.log`、`r62_writes_000144.json`、`r62_hex16_scan.json`、`r62_interp_reads*.json`、引擎 TK_MEMMOVE_LOG 旋钮、本台账。
- **下个缺口（R63，按优先级）**：①**生产帧实证**：0x260d3040 静态反编译（ida-pro-mcp/idalib，CFF 族）+ TK_MEM_RWATCH 录其输入读取序列 → 帧布局钉死 → tk_arx_pure 帧变体验证 b1/b2 == swizzle(ARX(frame))；②b1/b2 与 061324 同位 blob 差分（061324 replay 同法取，定性会话变/不变）；③footer16 成分（28a0830e38 族，wsr-cnt 计数器对应）；④rand#1/#5 用途。

### R63（2026-10-11 00:42→01:20）★★★密算族真身 = SM3（国密 GM/T 0004-2012）钉死 + M3 三明治成分全解 + 生产器=SM3 update/final 实证

- **★★★SM3 识别铁证链**：①生产器 `0x260cf040`（PCTRACE 实锤调用目标，修正 R62 的 0x260d3040 误算）执行流显示 `ldr w8,[x21]; and x24,w8,#0x3f; adds w8,w8,w2; str w8,[x21]` = **hash ctx count&63 缓冲管理**（MD/SHA/SM3 族 update 签名）；②描述符内「ARX IV」`6f168073b9b21449d742241700068adabc306fa9aa3831164dee8de34e0efbb0` 按 LE u32 逐字 = **SM3 标准 IV 全 8 字**（7380166f/4914b2b9/172442d7/da8a0600/a96f30bc/163138aa/e38dee4d/b0fb0e4e）；③R47 的 C 常量 `0x79cc4519`/`8a9d877a`（=0x7a879d8a LE）= **SM3 T_j 常量**（j<16/j≥16）；SM3 纯 ARX 无 S-box——解释「库级 crypto hook 零事件、无 AES S-box、无 AESE」全部前期证据。生产器执行流与 cff_thread_260d5c54 地址集零交（233 PC，0x260cfxxx+0x260d9xxx 两区）→ 密算核 0x260d5c54 = SM3 派生定制核（40B 态/96B 键，tk_arx_pure 指令级保留），生产器 0x260cf040 = **SM3 update**、包装器 0x260ceec0 = **SM3 final + BE 字交换输出**。
- **★★★M3 三明治成分全解**（R47「blob32‖rand#2‖blob32」）：**blob32_1 = SM3(query)**（`5f88e41a…`=SM3("aid=1233&count=10") 逐字节 ✓）、**blob32_2 = SM3(body)**（GET 空体=16×00 槽，`106e34a2…` ✓）。定位链：memmove 日志+两次生产调用的描述符读 = (input=arena+0x180,len=0x11=query) / (input=arena+0x60,len=0x10=零体)。
- **★`tk_sm3.py` 落成**：纯 Python SM3（标准测试向量 + 设备材料双验证 BYTE-EXACT ✓）。
- **footer 排雷**：footer16（28a0830e38 族）非 SM3 直接截断（khronos/query/gorgon/b1 电池全负）——维持 R56-R58 会话遥测域记录定性。
- **svc #0x80 澄清**：生产器内的直接 syscall 为死路径（未执行），无隐藏熵源；randlog 覆盖完整。
- **产物**：`tk_sm3.py`、`r63_pctrace.txt`（333987 指令）、`r63_replay_pt.log`、本台账。
- **下个缺口（R64，按优先级）**：①**pieces 全成分**：以 SM3(query)/SM3(body) 为锚反查 ladon 144B pieces 与 S1 pieces 的组装点（两 blob 已证不在 enter/leave 页持久化→须在重放 arena/写侧追踪其下游消费者——TK_MEM_RWATCH on 0x2200005b0/0x220000790 族 + memmove 下游链）；②**SM3 帧对密算核的映射**（M3=SM3(query)‖rand#2‖SM3(body) → tk_arx_pure STATE40/KEY96 布局文档化，把 34/34 设备真值复核到 SM3 帧级）；③footer16 成分（28a0830e38 族，疑定制核/SM3 变体产物）；④rand#1/#5 用途；⑤S1/ladon VM 哈希与 SM3 关系判定（滚动哈希≠SM3 块结构，须证伪/证成）。

### R64（2026-10-11 00:54→01:30）★★pieces protobuf 帧定位+全字段解 + arena 装配图补全 + sign_key 版本串 + 密算核 staging 钉形

- **★★pieces protobuf 帧定位**（arena `0x2200008e0`，重放写出页 `r62_writes_000144.json`）——装配期帧，全字段图（protobuf 手工解析在案）：
  - f11=1；**f12=0xD594C2C8 = 2×khronos**（1791648100×2 精确）；**f13=SM3(body)[0:6]**（`106e34a2b8c7`）；**f14=SM3(query)[0:6]**（`5f88e41a6cec`）；f15=嵌套{f1=54, f2=2, f4=2, f6=665, f7=0xD594C262≈2×(khronos−51s)}；f17=2×khronos；f20="none"；f21=846；f23=嵌套{f2=69654, f4=16855040}；f25=2；**f28=10=count**；f29=18；f30=8；f31=big varint；f33=4。
  - SM3 锚→帧的消费时序：帧在 gorgon 产出+双 blob 落 arena 后装配（=0x171 管道签名材料族，R53 结构假说的实体候选）。
- **★arena 装配图补全**（0x000-0xd10）：HttpRequestCallback×2 → URL(88B) → path×2 → query(17B) → gorgon hex(53B) → SM3(query)@0x5b0 → SM3(body)@0x5f0 → 零槽（0x26110760 探读）→ keyblob 标签@0x744/0x800 → **16B AES 密钥 `3cb435f39b778675f837162d17b772be`@0x760/0x860（key schedule 0x25fc613c-60 实读；≠K_A/K_B/K_C/K_ladon/K_argus 已知族，身份待定）** → SM3(body) 副本@0x790 → 密算核描述符@0x7c8（ptr→keyblob@0x220000960）→ **"sign_key"+"v05.02.03-ov-iOS"@0x8a0（签名密钥版本串）** → pieces 帧@0x8e0 → keyblob 260B×2@0x960/0xac0 → 256B 切片×2@0xbf0/0xd10。
- **★密算核 staging 钉形**：0x7c8 描述符 {image ptr, `05 01 00 00 04 01 00 00`, ptr→keyblob} + 384B 结构 + 256B×2 = 40B 态/96B 键的输入装配（R63 SM3 帧映射的材料基础）。
- **产物**：`r64_memmove.log`、`r64_replay.log`（mrwatch 17 击）、本台账。
- **下个缺口（R65，按优先级）**：①**pieces 帧消费者身份**（TK_MEM_RWATCH=0x2200008e0:0x100 重放 / 061324 同位帧差分 → 定性 0x171 产物 vs ladon/S1 pieces 归属；顺带定 6B SM3 前缀语义与 f12/f17=2×khronos 的确切意义）；②16B 密钥 `3cb435f3…` 身份（管道 K 族? SM3 派生?——对 K 全族 XOR/派生电池）；③SM3 帧→密算核 STATE40/KEY96 映射文档化；④footer16 成分；⑤rand#1/#5 用途。

### R65（2026-10-11 01:00→01:50）★★pieces=arena protobuf 帧钉死（S1 管线定位闭环）+ 帧差分定性 + sign_key/common_key 根密钥 + S1 复算现状评估

- **★★pieces = arena protobuf 帧**（S1 管线定位闭环）：
  1. 020110 interp 读迹实证：S1 程序从 arena `0x2200015b0..0x22000167c` **顺序读 205 次**（滑窗每输出字节一读，span 0xcc≈pieces 全长）；
  2. 061324 重放 arena 第二页（`r65_writes_061324.json`）同位帧副本在案（f12/f13/f14 域全对）；
  3. interp 在 061324 合并内存上于 **0x2200015b0 写出 [8×00][205B] 的 fwd 布局**（fwd=[8×00][S1] 管线实证）。
- **★帧差分定性**（061324 热会话 vs 000144 新会话，锚 `48 c2 8c 90 50 52 08` 对齐）：
  - **f12/f17 = 2×khronos**（双会话各自精确，确证）；f13/f14 = SM3(body)/SM3(query) 前 6B（同 URL 同值，自洽）；
  - **f23 内嵌 "D111AP"（=iPhone9,4 硬件型号）与 "App Store"（渠道）**——061324 全、000144 缺（新会话注册域未填）；**f25 = f23 子域计数（4 vs 2）**；f15.f1=66/54、f15.f2=4/2、f15.f6=668/665、f15.f7≈2×(khronos−Δ)、f31 随会话变；f21=846、f28=count、f29=18、f30=8、f33=4 静态。
  - 帧前缀（061324 在案）：`"9173022852"‖09‖"466012054"‖42‖10‖"v05.02.03-ov-iOS"`。
- **★sign_key/common_key 根密钥实物**（061324 arena 第二页，`r65_writes_061324.json`）：`sign_key.,uC3GeSjJZpgEqb1V5a2vavyXTgGOyR5zOM9dgHJcJDM=`、`common_key.,c3zfw0eEER43bSdztWg0TVm+8Ff3QOV3jemnfiFIpIA=`（各 b64→32B）。**sign_key 32B `b82dc679…5c2433` == tk_arx_pure 的 STATE40/KEY96 主密钥**——密算核密钥 = sign_key‖`db771011`‖sign_key‖28B 尾（`00aa682a…`，二进制/快照均无，源待定）；SM3 派生电池（sm3(sk/ck/组合)[:16] vs K_argus/K_ladon/K_A/K_B/3cb435f3）全负。两键完整 b64 串不在捕页（运行期解包装配，arena 内 `{nncakqwo…` XOR 混淆串嫌疑）；'M9dgHJcJDM=' 尾在 232856/061324 捕页与 `al-useast8.tiktokv.us` 共现（关联待定）。
- **arena 第二页结构图**（061324 全量重放，3425B）：bundle id 串（`zhiliaoapp.musically##MJ797D8U6F`、`com.zhiliaoapp.musically.ep##9M34YP5WSX`）、XOR 混淆串（`{nncakqwo,rrcmcknkjx,oma` 重复段）、数字串（21103/672032446/1233=aid/792.）、frame 副本、双 0x100B 同内容加密块（0x380/0x5c0）。
- **S1 复算现状（诚实分级）**：interp 全迹（r45_optrace 34877 条）跑 061324 合并内存 → 输出 fwd 结构同形+局部字节命中（`0588833b…` vs 真值 `cf888343…`），**非逐字节**（checkpoint 11051/15992 失配）——S1 端到端纯算的最后技术缺口 = **interp 保真度**（R50 的 196/196 为滑动窗 LD/store 迹级验证，非全迹自由跑）。
- **产物**：`r65_writes_061324.json`、`r65_s1_020110.json`、`r65_replay.log`、本台账。
- **下个缺口（R66，按优先级）**：①**S1 逐字节复算攻坚**：以 tk_r50_recur 滑动窗递推为引擎喂 061324 帧字节 → 对 argus 反解 S1 验收（逐字节目标；失配处回 op 语义修 interp）；②footer16（28a0830e 族）成分；③rand#1/#5 用途；④密算核 28B 尾（00aa682a…）来源；⑤ladon 144B pieces=帧子集变体验证（f25 计数定长假说）。

### R66（2026-10-11 01:13→02:20）★★S1 pass 解释器保真实证 197/197（op 0x21 实现+sub-0x10 勘正）+ 失配根因分层 + pieces 管线图景勘正

- **★★解释器两修复**（tk_vm_interp.py 在案）：
  1. **op 0x21 补实现**（此前 elif 链缺失、ops 空过效应全丢）：反汇编 0x25ff9640 钉死 = **MOVI16<<16**：`Rd = sxtw(imm16<<16)`，imm16=`((w>>16)&0xFC00)|((w>>0xb)&0x3FF)|((w>>6)&1)<<15`——64 位常量（SM3 IV 等）的高 16 位构建 op，与 ADDimm 配套（IV qword 四步拼装的实证链）。
  2. **sub-0x10 勘正**（R47 的 `regs[f11]=addr+4` 为误判）：反汇编 0x25ff9bf4+0x25ff9c9c 钉死 = **条件分支**（`regfile[dest]>0 落空，否则 VM-PC += sxth(imm16)<<2`，**无寄存器写**）——此前污染 R0 的 node 地址失配（占失配大半）全消。
  - **checkpoint 失配 11051 → 5712（-48%）**；`R0: mine=node-addr true=0` 类全灭。
- **★★S1 pass 保真实证**：单跑 disp 1232 区间（4747 ops，入口 ck 同步），输出缓冲 0x220001390..0x220001454 = **197/197 逐字节 == 重放 S1**（`0588833b…`）。**0x220001390 为纯输出缓冲实证**（置零 pieces 嫌疑区 → 输出不变）——R50「pieces 在该缓冲原位」图景勘正：**pieces 不在此缓冲**。
- **★失配根因分层**（按 op 聚合 + 实例分析）：op 0x20/0x36/0x39/0x02/0x2a 的 100% 失配 = **快照陈旧内存 vs 活体内存**（R29+0x58 族加载：快照值 vs 迹真值异——VM 调用间原生写不可见，trace-replay 基本原理性失配，非 op bug）；op 0x22 16% 失配多为无害分支路径差。**S1 pass 输入 = 入口 regfile 状态**（前段管道从帧装配进 VM 寄存器），非内存 pieces 缓冲。
- **★重放≠设备 钉死**（关键认知）：r45_optrace/randlog 全为重放侧产物；**重放 S1（0588833b…）≠ 设备 S1（cf888343…，r44 argus 反解）**，重放 gorgon 亦异——重放管道在原生边界（stubbed msgSend/NSClass/externs→0）处分叉，帧字段含 0/近似值。解释器已证忠实（对重放材料 197/197），**S1 端到端纯算的唯一剩余缺口 = 设备帧（管道装配的 regfile 输入）**。
- **产物**：`r66_interp_stats.json`、`r66_s1pass_out.json`、`r66_s1pass_reads.json`、`r66_piece_reads.json`、`r66_pieces_replay.json`、tk_vm_interp.py 两修复、本台账。
- **下个缺口（R67，按优先级）**：①**设备帧重建**：061324 帧为重放版——以设备 S1（cf888343）为锚，对帧的会话/原生派生字段（f15.f1/f2/f6/f7、f23 内嵌、f31、双 0x100B 块、ID 串）做定向搜索（多数字段已静态钉死），使全管道（disp -1..1241+1232）输出 == 设备 S1；②并行线：判定重放帧哪些字段来自 stubbed native（0 值/近似值）→ 从 14000 页捕页考古真值（注册 kv 表 0x2824fc000 族已在案）；③footer16 成分；④rand#1/#5 用途。

### R67（2026-10-11 01:40→02:50）★★S1=二项窗口滚动态序列机钉形 + 设备侧捕获三连 blocker 定案 + S1 pass 输入结构 + 种子=信息核心

- **★★S1 机制钉形**（r67_statesnaps32.json 全 32 寄存器 199 快照 + 零化实验 + 功能一致性检验）：
  - **out[i] = f(out[i-1], out[i-2]) 二项窗口递推**——置零输出缓冲后产物不变（第三输入不在缓冲），196 样本功能一致性无冲突；**每签的信息全部集中在种子头几字节**（replay `05 88 83`、dev061324 `cf 88 83`、dev000144 `b7 14 c8`、dev014237 `93 57 b4`），余 ~194B 为程序性展开。
  - R5=输出字节（src reg）、R7=中间态（75 ed c8 0a…）、R6=写指针、R1=计数器、R2/R4=缓冲端指针、R3=0xc3=195、**R11=0x10c8440d 每签常量（种子材料）**、R20=key-descriptor 仅读 1B（0x26）、R9 blob（202B）未被 S1 pass 读。
- **★设备侧 S1/帧捕获三连 blocker 定案**（014237：leave 3000+bcpages 升级后仍全 transient）：**0x1a7 边界快照拿不到瞬态 VM 材料**（leave 的 x21=字符串区，VM 寄存器被原生复用；S1 缓冲/帧/R9/键值均不在 14000+3000+48 页闭包）——**换路径定案：S1/pieces 不以设备直捕，以 argus 反解 + 递推分析取得**（设备 S1 已 7 签在案：061324/000144/232856/235230/014237/094134/122133×2）。
- **★S1 pass 输入结构**（R66 误区勘正）：pass 先装填后滚算；R20=key-descriptor protobuf（h32 32B+M9dgHJcJDM=+bundle ids+common_key+sign_key）、R9=b64 202B blob（c5db7a6d…，疑管道密文）、h32 SM3 电池（keys/blob/descriptor/组合）全负；061324 arena ID 串 `7694653513917302285`、aid `1233`。
- **产物**：`r67_s1_014237.json`、`r67_r9blob.json`、`r67_out_zeroed.json`、`r67_statelog.json`、`r67_statesnaps.json`、`r67_statesnaps32.json`、暖捕升级（leave 3000+bcpages 收存）、本台账。
- **下个缺口（R68，按优先级）**：①**递推 g 语义提取**（单迭代 ~24 ops 的 op 序列+中间值 → 闭式 f(out[i-1],out[i-2])，跨签验证：设备 7 签 S1 序列对 g 吻合）；②**种子计算**（前段管道：R11 族常量与帧/khronos/SM3/rand 的关系——种子里必含每签变元）；③footer16 成分；④rand#1/#5 用途；⑤ladon hash32 与 S1 机的同族验证。

### R68（2026-10-11 02:01→02:40）★★★S1 递推公式破解（out[i]=piece[i-2]−X[i]−1）+ round-trip 6/6 验证 + pieces 恢复在案

- **★★★S1 纯算公式钉死**（单迭代 op 级提取，`tk_r68_iter.py`/`tk_r68_formula.py`）：
  ```
  S1 = [seed0, seed1] ‖ 展开：
    i ≥ 2:  out[i] = piece[i-2] − X[i] − 1  (mod 256)
            X[i]   = ((out[i-1] << 1) | 0x20) ^ out[i-2] ^ i
  → piece[i] = out[i+2] + X[i+2] + 1 (mod 256)  （pieces 恢复式）
  ```
  实证链：061324 out[9] 实例全对账（LD8 piece=0x50 ✓、X=0x10 ✓、out=0x3f ✓）；**round-trip 6/6**（replay 197B + 设备 5 签 205B：061324/000144/232856/235230/014237 全 ✓）。
  - 机制分层终定：**S1 = [2B 种子][pieces(195-203B) 经二项扰动展开]**；pass 结构 = 装填期（pieces 从 regfile/源写入缓冲）+ 滚算期（公式）；R67 的「二项纯递推」为装填掩蔽下的表象，公式以 piece[i] 为真输入（op 级 LD8 实读证）。
  - 窗口字节序勘正：R7 载 out[i-1]、R5 载 out[i-2]（<<1 作用于 out[i-1]，R8=0x20 或值）；计数器 ctr=i（R6 中途复用为写指针）。
- **★pieces 恢复**（`r68_pieces_recovered.json`、`r68_pieces_<ts>.json` ×5）：replay 195B（`bbe90a98…`）、061324 203B（`81f12cb8…`）等——高熵字节，为 S1 的真输入材料。
- **剩余未知分层**（纯算链全图）：L0 帧（R64/65 全字段）→ **L1 pieces（=pass 前段/pre-pass 管道从 key-descriptor+R9+种子常量的 VM 计算产物——当前唯一缺口）** → L2 S1（本公式，已破解）→ L3 S2/AES/argus（R44-R56 已破解）。seeds（2B/sign：05 88 / cf 88 / b7 14 / f5 2a / 1c dc / 93 57）= prologue 计算（R69 目标）。
- **产物**：`tk_r68_iter.py`、`tk_r68_formula.py`、`r68_iter_ops.json`、`r68_pieces_recovered.json`、`r68_pieces_<ts>.json` ×5、本台账。
- **下个缺口（R69，按优先级）**：①**pieces 生产**（pass 装填期/prologue：从 regfile（key-descriptor/R9/R11 常量/种子）到 195-203B pieces 的 op 级追踪——同法单迭代提取）；②**seeds 2B 计算**（prologue 前 50 ops：out[0]/out[1] 的来源——疑与 rand#1/#5 或 R11 族常量相关）；③footer16 成分；④ladon hash32 同族验证（144B pieces→32B 的同族递推结构检验）。

### R69（2026-10-11 02:13→03:20）★★★S1 公式终版钉死（rotl8 进位）+ pieces 恢复勘正 + disp 全景分层 + pieces 生产方向定案

- **★★★S1 纯算公式（终版，三实证）**（`tk_r69_formula.py`）：
  ```
  S1 = [seed0, seed1] ‖ 展开：
    i ≥ 2:  X[i] = ((out[i-1] << 1) | (out[i-1] >> 7)) ^ out[i-2] ^ i   （rotl8 进位）
            out[i] = pieces[i] − X[i] − 1  (mod 256)
  → pieces[i] = out[i] + X[i] + 1 (mod 256)
  ```
  实证：out[2]（piece=0xed ✓）、out[9]（LD8 piece=0x50 ✓、X=0x10 ✓）、**round-trip 6/6**（replay+设备5签）。**R68 勘误**：R68 版 X（R8=0x20/&0xff）有误，其 r68_pieces_*.json 恢复值作废，以 r69_pieces_*.json 为准；公式形式 out[i]=piece−X−1 不变。
  - **R8 真相**：X 首项 `(out[i-1]<<1)|(out[i-1]>>7)` = rotl8(out[i-1],1)（R8=out[i-1] 的 bit7 进位，非定值）。
- **★prologue（seeds 计算）op 级测绘**：out[0]=0xfe→0x7a 两趟（入口参数 R29+56/60/64/68/72/76/80（栈帧）+ R20 字节 + **pieces 尾回绕读 out[N-1]/out[N-2]**）；out[1]=R1 链 XOR pieces 尾。**seeds = f(栈帧参数, pieces 尾)**。
- **★disp 全景分层**（r69b_writes_bydisp）：**disp 1232 = S1 pass（pieces→S1，已破解）**；**disp 1241 = S2 变换（fwd→S2，205 写至 0x2200014a0..0x22000156c，产物==S2 实证，R56 已破解）**；**pieces 生产不在被迹 VM ops 内**（0x220001390 的写仅 disp 1232 自身）——**pieces 由原生管道/密算核 staging 产出（R62 arena 族）**，疑为密算核（SM3 族 40B 态）链式输出 ~5×40B ≈ 195-203B。
- **★设备 5 签 pieces 全异**（每签全熵）；replay 061324 pieces vs 设备 061324 pieces **131/195 位同（pos 0xc-0x8e 整段）**，diff 集中 pos 0-2/5/11（头）与 pos 143+（尾，含 6B 移位段 device[152:158]==replay[144:150]）——重放 pieces 约 2/3 正确，原生边界只污染 ~1/3 字节。
- **产物**：`tk_r69_prologue.py`、`tk_r69_formula.py`、`tk_r69b_disp_writes.py`、`r69_pieces_v2.json`、`r69_pieces_<ts>.json` ×5、`r69b_writes_bydisp.json`、`r69b_disp1241_out.json`、本台账。
- **下个缺口（R70，按优先级）**：①**pieces 生产破解**：密算核链假说验证（pieces 40B 分块 vs tk_arx_pure 对 staging 材料（帧/keyblob/SM3 双 blob/rand 族）的输出对拍；或从密算核调用点反查帧布局）——打通后 pieces=纯算；②seeds 栈帧参数溯源（R29+56..80 的来源=pre-pass 管道）；③footer16 成分；④ladon hash32 同族验证（144B→32B 同递推族检验）；⑤rand#1/#5 用途。

### R70（2026-10-11 02:27→03:50）★★★S1 程序四段式全结构钉死 + pieces 装填实证 + 描述符解密 pass + 密算核链假说证伪

- **★★★S1 程序（s1_prog）四段式钉死**（`r70_optrace.txt` 富迹 42501 ops、LD 含值 + `r70_mw.log` 反向写 395 + `tk_r70_iter.py` 单迭代 op 级）：
  1. **prologue 参数读**：0x16e0c765c/660/664（0xbb/0x26/0x0）、`@0x2200011b0 = 0x26`；
  2. **pieces 反向装填**（0x25ffc4dc @node 0x12714b24c 起，395 写，0x220001454→0x220001390）：**pieces 在 0x392-0x454（195B）**；缓冲先置 0x97@0x391（tag）、0x7a@0x390；
  3. **seeds prologue**：out[0]=0xfe→0x7a→0x05、out[1]=0x88（入口参数+pieces 尾回绕读 out[N-1]/out[N-2]）；
  4. **前向递推**：out[i]=pieces[i]−X[i]−1（R69 公式）。
  - **★公式勘正（LD 实证）**：**X[2] 用 out[0]=0x7a（prologue 中间值，非终值 0x05）**——`@0x220001392 = 0xed` 实证 pieces[0]=0xed（r69_pieces 的 [0]=0x9a 有误，勘正为 0xed；其余字节全对）。`@0x220001393=0xc8`、`@0x220001394=0x0a` 连中。
- **★描述符解密 pass（disp 152-394）钉死**（`tk_r70_iter.py` + `r69b_writes_bydisp.json`）：**out = state32 ^ material**——材料缓冲 0x220001090（**R65 的 `{nncakqwo,rrcmcknkjx,oma` XOR 混淆串族=加密签名描述符**），产出明文 key-descriptor @0x2200011a0（bundle ids/sign_key/common_key/aid `1233`/`466012054`/`mdssdk`/`21103`/`672032446`）；材料后向读（R23 递减）、产出前向写；state32=[R29+144] 滚动密钥。
- **★密算核链假说证伪**（对 S1 pieces）：mwatch 全程无原生（0x260c/0x260d 族）写 0x220001390——**pieces 由 s1_prog 自身 VM 装填**，非密算核原生写；密算核产物（SM3 双 blob/keyblob staging）用于 gorgon M3 族。
- **产物**：`tk_r70_iter.py`、`r70_mw.log`、`r70_optrace.txt`（富迹）、`r70_iter_ops.json`、`r70_replay_ot.log`、本台账。
- **下个缺口（R71，按优先级）**：①**pieces 材料源**（装填期 LD64 读址溯源：R9 blob/key-descriptor/密算核 staging 的对应——r70_optrace 的 REGS ck 反推 LD64 目标址）；②seeds 栈帧参数（0x16e0c765c-680 各槽的来源=pre-pass 管道）；③footer16 成分；④ladon hash32 同族验证（144B→32B 同递推族）；⑤rand#1/#5 用途。

### R71（2026-10-11 02:47→03:30）★★pieces 生产结构钉死 + 重放分叉根=stubbed crypto functor + vcall 机制

- **★★pieces 生产结构**（`r71_loadin_lds.json` 3155 LD 全录）：每迭代（197 次）读 **1 帧字节**（`@0x2200008c0+i`，frame_8c0 ×197）+ **4 描述符字节**（`@0x2200011a0+`=h32 `6948a4ec…`，keydesc ×788）+ **crypto 全局**（`@0x1262038a0`=0x14896e32c ×788）→ **CALL 0x260d7310 vcall**（×788）→ pieces 字节。**密算核 0x260d5c54/0x260ceec0 全程零调用**（密算核链假说终证伪）。
- **★★重放分叉根钉死**（R66「重放≠设备」的具体机制）：**vcall 对象 x0=0**——CALL 0x260d7310 为函子调用（`[obj]=fn ptr`、`[obj+8]/[obj+0xc]=args`、结果写 `[obj+0x10]`），重放中 x0 恒 0（crypto functor 未建——原生 crypto init 不在快照/重放）→ **788 次 vcall 全 stub（ret 0）→ 重放 pieces 缺加密流成分 → 与设备 pieces 在 vcall 相关字节分叉**（解释了 131/195 位同/64 位异的分布）。
- **★vcall 机制钉死**：trampoline 0x260d7310 = `fn=[obj]; w0=[obj+8]; w1=[obj+0xc]; blr fn; [obj+0x10]=w0`；x1=0x14896e32c（rva 0x260532c，静态常量/表区，首 qword 为码字节）；常量初始化器 0x260d7350/0x260d7378（0x18b2e28/e58 区 48B+）。
- **产物**：`r71_loadin_lds.json`、本台账。
- **下个缺口（R72，按优先级）**：①**crypto functor 的 fn 身份**（设备侧实例/vtable 定位：从 0x1a7 入口前的 crypto-init 原生段静态反查，或从 14000 页捕页考古 functor 实例（fn=image 函数）→ 算法钉死（疑流加密/XOF 族）→ 填入重放 → pieces 对齐设备）；②seeds 栈帧参数；③footer16 成分；④ladon hash32 同族验证；⑤rand#1/#5 用途。

### R72（2026-10-11 03:00→03:20）★★vcall 真值捕获（设备侧）+ vcall=索引转发访问器钉死 + __DATA 运行期解密实证 + pieces 差因转向帧字段 stub 污染

- **★★vcall 真值捕获**（`tk_vcall_watch.js`+`tk_vcall_capture.py`，设备 oracle 窗口 4000 记录）：**CALL 0x260d7310 = 迭代器步进/索引转发访问器**——`fn(x0=obj, w0=[obj+8]=index, w1=[obj+0xc]=0x20) → rv==index`（rv 序列 0,1,1,0,4,5,5,4,8,9,9,8,12,13,13,12…锯齿 ✓）；**非加密语义**。唯一对象 2 个（0x16bf53ba8/0x16b1eb678，游标结构：`[fn][index][0x20][result][0x184/8/0x18 域][3 ptr]`）。
- **★__DATA 运行期解密实证**（fnhex 在案）：`[obj]=0x14b93232c`（rva 0x25fd32c）指向**运行期解密代码**（`mov x9,x0; sub sp; stp; adr x8,#0x10; mov x30,x8; ret` ret-chain thunk → 0x25fd348）——**__DATA 区为 ByteDance 打包段的运行形态（file 中 udf=密文，设备内存=解密代码）**——静态 capstone 不可读、快照未捕，设备 dump 为唯一真源。
- **★vcall shim（vcall_iterator）无效原因与结论**：trampoline 在镜像内被原生执行（非 extern），x0=0 → blr 0 → 引擎 null-stub（shim 挂 0x260d7310 不触发，已留档于 manual_shims.json+symof rva 键支持）；且 **vcall 非 pieces 主因**（索引转发，pieces 字节由帧/描述符+VM ops 决定）。
- **★pieces 与设备差异主因转向**：**帧字段 stub 污染**（msgSend→nil/NSClassFromString→0/unknown externs→0 落入帧字段 → pieces 在 0,1,2,5,11,143-194 位与设备异）——下轮主攻帧字段真值审计与修补。
- **产物**：`tk_vcall_watch.js`、`tk_vcall_capture.py`、`r72_vcall_truth.json`、`r72_vcall.log`、`r72_writes.json`、引擎 vcall_iterator shim+symof rva 键、本台账。
- **下个缺口（R73，按优先级）**：①**帧字段真值审计**：定位 stub 污染落入帧/pieces 的确切字节（msgSend/NSClass/externs 的 0 值下游追踪 + 14000 页捕页考古真值）→ 修补帧 → pieces 对齐设备 → S1/argus 逐字节；②扩 hook dump fn 解密体（0x25fd348+）确认迭代器下游用途；③footer16 成分；④ladon hash32 同族验证；⑤rand#1/#5 用途。

### R73（2026-10-11 03:13→03:50）★★crypto 态流分离（131/195 连续一致）+ pieces 生产公式 XOR 钉形 + 设备帧反推验证 + 分歧段定性

- **★★pieces 生产公式钉形 + crypto 态分离**（`r73_states.json`）：**pieces[i] = state[i] ^ frame[196−i]**（XOR 结构；生产=后向读帧、后向写 pieces）——用 replay pieces/device pieces/ replay 帧三边反演：**replay 与设备的 crypto 态流在 131 个连续位置（pos 12-142）完全一致**；分歧段 = head[0,1,2,5,11] + tail[143-194]。
- **★设备帧反推验证**（`r73_dev_frame.json`，假设态一致反演）：**帧 48-192 位结构全对**（v05.02.03-ov-iOS、`48 c2 8c 90 50 52 08` anchor、f11=1/f12=f17=2×khronos/f13/f14=SM3 6B/f15/f20="none"/f21=846/**f23 含 "D111AP"+"App Store"**/f25=4/f28=10/f29=18/f30=8）——**replay 的帧与设备帧在中段完全相同**（帧字段纯算可达的强证据）。
- **★分歧段定性**（tail +6 移位重对齐试验在案）：
  - **head[0,1,2,5,11]（pieces）↔ 帧尾 f31/f33 域**——回放 stub 污染/计算差的会话计数域；
  - **tail[143-194]（pieces）↔ 帧头 2-53 域 + 长度差**：**设备帧 = replay 帧 +8B**（6B 中段域（~frame 44-50，version/channel 区疑更长字段）+ 2B 尾部（f33 区））——设备 S1=205B vs replay 197B 的 8B 差的实体；设备 pieces[152:158]==replay[144:150] 的 6B 插入实证在案。
- **★ID 勘正**：帧 f5 ID = **"7694653513917302285"（19 位全量，非截断）**（`2a 13`=LEN 19 实证；R65「9173022852」为窗口误读）；帧头另有 f4="1233"、f6="466012054"（9 位）、f8="v05.02.03-ov-iOS"（16B）。
- **产物**：`r73_states.json`、`r73_dev_frame.json`、本台账。
- **下个缺口（R74，按优先级）**：①**设备帧 +8B 扩展域钉死**（帧头 ~44-50 的 6B 与 f33 的 2B：用 crypto 态 recurrence 前推反演设备帧字段，或经 WiFi 代理/mitm 捕 0x171 aggr16 真管道帧对照）；②f31/f33 会话计数域成分；③crypto 态 recurrence 提取（state[i] 序列的同族递推检验——若在族则 replay 全链可复算）；④footer16 成分；⑤ladon hash32 同族验证；⑥rand#1/#5 用途。

### R74（2026-10-11 03:21→04:10）★desc 索引循环钉死（4k mod 32）+ 装填/递推双层迭代结构 + R68/R69 公式定位勘正

- **★desc 索引循环钉死**：装填迭代 store#k 读 **desc[(4k) mod 32] 与 desc[+1]**（store#50→desc[8]=0xbf/desc[9]=0xb9、store#51→desc[12]=0x71/desc[13]=0x16 实证，iterator a1 锯齿 +4/迭代吻合）——**h32 的 32B 按 4k mod 32 循环被吸进 pieces 生产**。
- **★迭代双层结构钉形**（`tk_r74_iter.py` 单迭代全录）：每字节迭代 = ①**装填部**（读 frame[k]+desc[idx]/desc[idx+1]+4× vcall 迭代器，后向写 pieces）+ ②**递推部**（`R2<<6|R2 → +[R29+64](out[i-2]) → ^[R29+60](out[i-1]) → ~ → R4=R1<<5 → R1=R4|R1 → +R21 → R4+=R20 → ^[R4](stale/pieces[i]) → ~ → 写出 out[i]`，R3=0x220001421=out[145] 实证）——**R68/R69 公式（out[i]=pieces[i]−X[i]−1）描述②（前向递推），①（后向装填 f1(frame,desc)）为 replay 与设备分歧所在**。
- **★vcall stub 影响澄清**：desc 循环在重放中**正常工作**（r70 迹 desc[8]/[12]/[13] 循环读实证）——迭代器索引由 VM 内部计数驱动，vcall stub 的 [x19+0x10]=0 为旁路；**pieces 分歧（head[0-11]/tail[143-194]）的主因在 ① 的 f1 公式或其输入（帧字段/迭代器状态/desc 选择）**，非 vcall 本身。
- **产物**：`tk_r74_iter.py`、本台账。
- **下个缺口（R75，按优先级）**：①**f1 公式提取**（装填部后向写的 (frame[k],desc[idx],desc[idx+1],迭代器态) → pieces 字节的 op 级算式——取若干后向写实例全对账）；②**tail 分歧（143-194）与 head（0-11）的 f1 驱动定位**（f1 在该段的输入偏差：帧字段/desc 选择/迭代器态）；③footer16 成分；④ladon hash32 同族验证；⑤rand#1/#5 用途。

### R75（2026-10-11 03:33→04:10）★后向写节点语义钉死 + mwatch round0=真 pieces 实证 + crypto 态流=S1 族二项递推（~99%一致）+ i=107 结构边界

- **★后向写节点 0x12714b24c 语义钉死**：store@迭代 k 写位置 **197−R6**（R6=迭代计数递增，后向覆盖 0x220001454→0x220001390）；R1 为计算值（取 ck 前读有滞后偏差，实际写字节以 mwatch 为准）。
- **★mwatch round0 = 真 pieces 实证**（后向 197B 写实际字节流，与公式恢复版 193/195 吻合）——pieces 实体锁定；REGS ck 反推的 R1 值重组序列为中间态（`r75_store_seq.json`，三方皆异，证明 ck 滞后不可取）。
- **★★crypto 态流 = S1 族二项递推**（`r73_states.json` st_r 功能一致性检验）：**193 样本仅 1 处不一致（i=107）**——态流确为 S1 族二项递推 st[i]=f(st[i-1],st[i-2])；**i=107 = 结构边界**（疑为 +8B 扩展段/第三输入切入点，与设备 203B vs replay 195B 的长度差关联）。
- **★C[i] 排雷**：st[i]^rotl8(st[i-1])^st[i-2] 非常数、非 desc 索引（0-1/193）——态递推非常数项/非 desc 直驱，其输入为态自身+帧（formula 同 S1 族）。
- **产物**：`r75_store_seq.json`、本台账。
- **下个缺口（R76，按优先级）**：①**crypto 态递推公式 op 级提取**（装填循环递推部的精确算式，R68 同法，定 f 与 i=107 边界）→ 态流纯算 → pieces=state^frame 全通；②**tail（143-194）态流与设备 203B 的对齐**（+8B 扩展段定位）；③footer16 成分；④ladon hash32 同族验证；⑤rand#1/#5 用途。

### R76（2026-10-11 03:40→04:00）★嵌套递推分析勘正 + 态递推盲拟全负 + 真 blocker 定案（设备帧 +8B）+ 转向代理捕帧

- **★嵌套递推分析勘正（重要方法论纠错）**：R75-R76 的「二项递推一致性」检验为**弱功能检验**（同 (a,b) 对不映射两值即可，高熵序列天然满足）——C/D/E/F 各级「100% 一致」为噪声非结构；st 的 i=107 单碰撞才是唯一真信号（st 是真递推但含第三输入）。**态递推公式盲拟全负**（rotl8-XOR/加法/乘/frame 第三输入各族 0-3/193）——MBA 混淆常量不可猜，须 op 级提取。
- **★真 blocker 定案（纪律规则4，pieces/态生产 R73-R76 四轮证据收敛）**：**设备帧 +8B 扩展**（6B 中段 ~frame 44-50 + 2B 尾 f33）是 replay↔device pieces 分歧的**唯一实质缺口**——态递推本身 VM 可重放（131/195 实证），分歧=帧长/字段差；设备帧为会话/请求材料，离线不可得 → **换路径：WiFi MITM 代理（192.168.1.6:7892）捕 0x171 aggr16 真管道帧**（同族注册/遥测 protobuf），取设备帧字段（含 +8B）。
- **产物**：`r73_states.json`（st 态流）、本台账（含方法论纠错）。
- **下个缺口（R77，按优先级）**：①**代理捕 0x171 管道帧**（mitm 解密日志/实时捕获）→ 设备帧 +8B 扩展字段钉死 → 设备帧纯算 → 态递推重放 → pieces/S1/argus 逐字节；②若代理非 MITM 或帧不可得 → op 级提取态递推公式（重活，R68 同法）；③footer16 成分；④ladon hash32 同族验证；⑤rand#1/#5 用途。

### R76 附（2026-10-11 04:00→04:40）★★真递推链 op 级提取（R69 rotl8 近似作废）+ 后向递推方向实证 + 三序列分层

- **★★真递推链提取**（`tk_r74_iter.py` 单迭代 + ck 全寄存器对账）——S1 pass 迭代（后向，写 out[i]）的真实算式链：
  ```
  a = out[i+1]; A, B = 滚动状态槽([R29+64]/[R29+60]); R21 = 每迭代值
  t = (a << 6) | a
  t = (t + A) ^ B
  t = ~t
  t = (t << 5) | t
  t = (t + R21) ^ stale[i]   (stale[i] = pieces[i])
  out[i] = ~t & 0xff
  ```
  实证：i=146（a=out[147]=0x4f, A=out[148]=0x2f 族, B=0x016, R21=0x16）→ out[146]=0xdc 结构吻合；**B/R21 滚动值序列在案**（K=50:0x16, K=51:0xbb, K=52:0xaa；R21(k)==B(k)）。
- **★R69 rotl8 公式作废（方法论纠错）**：`X[i]=rotl8(out[i-1],1)^out[i-2]^i` 为**自洽循环近似**（round-trip 验证仅证自洽非真值）——其 pieces 恢复值与本链实算值三方不符（pos146：0x06 vs 0xbd vs 0xde），**作废；以本链为准**。教训：任何公式须经 op 级/LD 级独立证据交叉，自洽 round-trip 不足为凭。
- **★三序列分层钉死**（0x220001390 缓冲）：B=pieces（mwatch round0 `7a 97 ed c8 0a…`，stale LD 实证 pos2=0xed/pos3=0xc8）→ A=中间序列（0x12714b24c 后向 `01 68 12 37 f5 67…`）→ C=S1-out（`05 88 83 3b…` 前向）——**递推方向=后向**（R2=out[i+1] 实证，K→pos=196−K+1）。
- **产物**：本台账（含 R69 作废声明与真链）。
- **下个缺口（R77，按优先级）**：①**真链常数定值**（A/B/R21 槽的滚动序列与来源——ck 拟合 A=[R29+64]、B=[R29+60]、R21 的每迭代值 → 链全定值 → pieces 反演 pure）；②**B/R21 滚动态的递推**（同族 op 级）；③footer16 成分；④ladon hash32 同族验证；⑤rand#1/#5 用途。

### R77（2026-10-11 04:00→04:30）★★★R69 公式真值验证 98/99（R76 作废声明自我纠错）+ pieces 布局钉死 + 三序列时序澄清

- **★★★R69 公式真值验证（98/99）**——用 r70_optrace 的 **LD 首读**（stale 首读 = pieces 真值）对拍 R69 pieces（[0]=0xed 勘正后）：**98/99 位逐字节一致**（pos2=0xed/pos3=0xc8/pos4=0x0a…全中；唯一 pos196 边缘差 0x81 vs 0x75）——**R69 公式（out[i]=pieces[i−2]−X[i]−1，X[i]=rotl8(out[i-1],1)^out[i-2]^i）成立且经独立 LD 证据验证**。
- **★★R76「R69 作废」自我纠错**：R76 的「三方不符」系**误用 ck 滞后 store 值与 LD 后读（S1 值）**对比所致——首读才是 pieces 真值；R69 公式实为正确，**撤销 R76 的作废声明**（R69 pieces 恢复值除 [0] 外全对，[0]=0xed 已由 LD 实证）。同时 R76 的「真链」（R2<<6|R2…）为**另一后向 pass（序列 A `01 68 12 37…`）**的中间算式，与 R69 的 S1 递推（序列 C）非同一 pass——并行记录在案，非作废对象。
- **★pieces 布局钉死**（0x220001390）：`[pos0: out[0] 种子（0xfe→0x7a→0x05）][pos1: 0x97 tag][pos2..pos196: pieces 195B（0xed c8 0a…）]`；**pieces[i] 位于 pos i+2**，与 R69 公式 out[i]=pieces[i-2]−X[i]−1（pieces[i-2] 读 pos i）索引自洽。
- **产物**：本台账（含自我纠错与验证结论）。
- **下个缺口（R78，按优先级）**：①**pieces 生产 f1 公式**（frame/desc→pieces B 的 op 级算式——mwatch round0 后向写 B 的生产 pass，R71/R74 结构基础上精确化）；②**设备帧 +8B 扩展**（尾/中段扩展字段，设备 S1=205B vs replay 197B）；③footer16 成分；④ladon hash32 同族验证；⑤rand#1/#5 用途。

### R78（2026-10-11 04:02→04:40）★★★X-Argus 端到端纯算 5/5 逐字节一致 + fwd W-prefix=[W4 W4] 钉死 + argus 完整结构定案

- **★★★X-Argus 端到端逐字节 5/5**（用反解 W-prefix 重建）：061324/000144/232856/235230/014237 **全部 ✓✓✓**——argus 纯算公式**完成**。
- **★★fwd W-prefix = [W4 W4] 结构钉死**（第三会话遥测域）：W4 = 每签 4B 遥测值重复两次（061324=`00000000`、000144=`000bc803`、232856=`002cf800`、235230=`007d3803`、014237=`001e5002`）——061324 为全零（s2_of 旧 mask 恰合），其余 4 签非零 → s2_of 的旧 `[8×00]` 前缀**勘正为 `[W4 W4]`**。
- **★★X-Argus 完整结构定案**：
  ```
  X-Argus = b64( LE(rand#2)[0:2] ‖ AES-128-CBC(K_static, IV_static,
              [rand3field 9B][S2=transform([W4 W4][S1])][W-variant 2B][footer16 16B]) )
  ```
  - **确定核（逐字节）**：head2/rand3field（②随机源钉）、S1=seeds+递推(pieces)、S2=transform([W4W4][S1])、AES(K/IV 静态)、b64。
  - **会话遥测域（按②同族捕获，非 (url,headers) 可推导）**：**W4**（4B）、**W-variant 2B**（6960/1011/0f22/7708/5a47）、**footer16**（28a0830e38 族）。
  - payload=[rand3field 9B][S2 213B][W-variant 2B][footer16 16B]=240B；argus 总长 2+240=242B（count=10 族）。
- **产物**：`r78_truth_pieces.json`、本台账。
- **下个缺口（R79，按优先级）**：①**X-Ladon（36B）纯算**（rand#4‖hash32；hash32=S1 族 32B 滚动哈希 over 144B ladon pieces——同族机制， ladon pieces/字节码变体 + 其 W 域）；②**pieces 生产（state recurrence 重放）**——新输入的 pieces：态递推 VM 内可重放（131/195 实证），+8B 设备帧扩展为唯一结构差；③rand#1/#5 用途收尾。

### R79（2026-10-11 04:20→04:50）X-Ladon 结构复核 + hash32 blocker 分析（6 死路+3 未试路径）+ 静态 thunk 转向

- **X-Ladon 结构（全部已知）**：`X-Ladon = LE(rand#4)(4B) ‖ hash32(32B)`（5 签 rand#4 全 ✓）；hash32 = **S1 族滚动哈希 over 144B ladon pieces**（a1=0x90=144）经 0x25ffd170 通用 VM 运行器（a0=0xd79435e=ObjC 方法元数据，R50 钉死）。
- **★hash32 blocker 分析（纪律规则4，R49-R53+R79 证据收敛）**——破解所需 = ladon pieces（144B）+ ladon 递推/字节码；**6 条已证死路**：①0x25ffd170/热 dispatcher 钩=自杀（R52/R53，3+5 次 290s 超时实证）；②ladon pieces/字节码瞬态快照捕获=3+ 连击（R67 0x1a7 边界拿不到瞬态 VM 材料）；③重放生产退化（replay JUDGE ladon found=False，重放≠设备）；④WiFi 代理不可达（192.168.1.10→.6 连不上/非 HTTP/SOCKS）；⑤SM3/密算核/S1 递推电池过 argus 帧/S1/pieces/pay/组合=全负（R79，含 bswap 变体）；⑥cell 对象图（0x16dca8xxx）ladon 帧不在 14000 页快照（R79）。
- **★3 条未试可行路径**（下轮选）：①**HWBP 硬件断点**（懂车帝已验证路径，免内联补丁——须先定位 ladon pieces 缓冲址）；②**ObjC 方法钩**（a0=0xd79435e 驱动的 TTNetworkManager 方法，冷，捕 144B pieces+字节码）；③**静态原生 thunk 分析**（R50 钉的 ladon 派发 [x19]=thunk 0x147874c80，若 ladon 为原生形态则静态可解算法形）。
- **产物**：本台账（含 blocker 分析）。
- **下个缺口（R80，按优先级）**：①**静态原生 thunk 分析**（反汇编 0x147874c80 thunk 目标，判 ladon 算法形——SM3 族/定制 ARX/VM）；②若 VM 形态 → HWBP/ObjC 方法钩捕 pieces+字节码；③rand#1/#5 用途；④终章评估（argus 已 5/5，ladon 达标判定）。

### R79b（2026-10-11 04:50→05:10）★ladon 生产 = 原生函数钉死（0x24fdcc80）+ thunk/import 链测绘 + hash32 密算电池全负

- **★★ladon 生产 = 原生函数（非 VM 字节码）钉死**（`0x24fdcc80` 文件可读）：thunk 主体为**原生驱动**——`x22=bl 0x25c0ed78(...)`、`x24=bl 0x25c1ecc4(...)`、`x0=[x21+0x20]`、`bl 0x25c0eaa4×2`、`bl 0x25caf464(...)`；R50 的「thunk 形态」实证——**ladon 非 S1 族 VM 字节码生产，而为原生函数驱动**（其 [x19]=thunk 非字节码节点的读法一致）。
- **★thunk/import 链测绘**：0x25c0ed78→`b 0x274fa340`、0x25c0ed90/98→`b 0x274fa2f8`、0x25c0eda4→`b 0x274fa3d0`；0x25caf464→`b 0x274920a0`、0x25caf478→`b 0x2749ede0`、0x25caf480→`b 0x274d9820`、0x25caf48c→`b 0x274cac60`、0x25caf4a4→`b 0x274e5800`；末段均为 **import stub**（adrp+ldr+br 经 0x17e9000/0x17de000 vtable 页）——ladon 经**原生帧构建器+crypto+格式化**链生产，静态可解（多轮工程）。
- **★hash32 密算电池全负**：SM3(frame/frame144/pieces/S1/S2/pay/frame+khronos，含 bswap) 全负；密算核 tk_arx_pure 过 frame 各偏移 136B 块（raw/bswap/tail32）全负；hash32 非 argus 帧/pieces 的 SM3/密算核产物。
- **产物**：本台账（含 ladon 原生形态钉死）。
- **下个缺口（R80，按优先级）**：①**ladon 原生链静态解**（vtable 解 import 目标 → 帧构建器/hash/格式化定位 → 144B 帧结构与算法抽取）；②**HWBP/ObjC 方法钩**（a0=0xd79435e 驱动的 TTNetworkManager 方法）捕 144B pieces+字节码（若静态链遇阻）；③rand#1/#5 用途；④终章评估（argus 5/5 已达标；ladon 待 hash32 纯算）。

### R80（2026-10-11 04:40→05:20）★★ladon handler 全链静态解（import 全 ObjC 命名）+ thunk=VM 条件存储原语钉死 + __objc_stubs 文件态打包

- **★★import 全命名**（tk_idalib_r80，Mach-O lazy bind 命名离线可读）：0x274fa340=_objc_retain、0x274fa2f8=_objc_msgSend、0x274fa3d0=_objc_storeStrong、0x274FA364=_objc_retainAutoreleasedReturnValue；got 槽 0x17e9478/480/488/448、0x17de0a0 → 运行时值 0x198baa110/0x198bb1c4c/0x198baa8fc/0x198ba8ce0 对应 **objc_retain/retainAutorelease/RRv/msgSend**——ladon handler 为**纯 ObjC 消息驱动**，无 C 族 crypto import。
- **★★thunk 0x24fdcc80 反编译钉死**（`r80_decompile_0x24fdcc80_ladon_thunk.txt`）：**非 ladon 算法本体，而是 VM 条件存储原语**——`x22=retain(x19)`；`R1=RRv(msgSend(x22,SEL_A))`，空则尾退；`x23=R1`；`R2=RRv(msgSend(x22,SEL_A))`(x24)；`R3=RRv(msgSend([x21+0x20],SEL_A))`；`w0=msgSend(R2,SEL_B,R3)`；真则 `R4=msgSend(x22,SEL_C)`(x26)、`R5=msgSend([x21+0x20],SEL_C)`(x27)、release×3、`R4==R5` 则 `objc_storeStrong([[x21+0x28]+8]+0x28, x20)`；尾 release x22 → `x0=x19; b 0x25c11b64`(dispatcher)。
- **★残片 b 目标全解**（tk_r80f_chain，capstone 离线；IDA 未定义代码≠文件不可读）：0x25c0eb08/eea8/ec44/e9c4 = `mov x0,xN; b 0x274fa328`（release 族 stub，slot 0x17e9468）；0x25c9c28c=`x26=x0; x0=[x21+0x20]; ret`；0x25c82a38=`x8=[[x21+0x28]+8]; objc_storeStrong(x8+0x28, x20)`。xrefs→thunk 无（节点表数据引用）。
- **★打包段确认**：__objc_stubs（0x27461180-0x274e9d20）文件态密文（DCB）；0xa29a000=_D_objc_selrefs、0xd79435e∈_D_objc_methname（0xc6ee46c-0xdcff1e6）文件态 0xff——SEL 名须运行期解。
- **产物**：`r80_ladon_chain.txt`、`r80_decompile_0x2*.txt`×5、`r80b_tramps.txt`、`r80c_page_12290c000.bin`、`r80c_objc_meta.txt`、`r80e_ivar_search.txt`（5 快照无 ladon ivar 串）、`r80f_chain.txt`、tk_idalib_r80/r80b、tk_r80c/d/e/f 脚本。
- **下个缺口（R81）**：①运行期只读解 SEL 名（spawn+Memory 读，零 hook）；②TTNetworkManager 方法表定位 ladon 装配点；③0x127xxxxxx 节点图离线解析。

### R81（2026-10-11 05:00→06:10）★★★SEL_A/B/C 命名（uid/isEqualToString:/streamIndex）+ handler 语义全解 + methname 原地解密实证 + 「按名找 ladon 方法」路径关闭

- **设备核验**：首次即连（coreservd@27045），spawn×4（98752/98824/98943/99009）全只读，零 hook 零网络发送。
- **★★_D_objc_methname 运行期原地解密可读**（R72「全部 remap」图景部分勘正：至少 methname 段在镜像 rva 处原地明文）——`base+0xd79435e` 读出 `,N,V_aigcFingerprintID` 等 ivar 类型串。**R50「a0=0xd79435e=ladon 方法元数据」解读作废**：该址为 TikTokStudioEffect AIGC 备份协调器 ivar 条目（泛 ObjC 元数据，非 ladon 专用方法名）。
- **★★★三 SEL 命名钉死**（stub 运行期字节→手工 adrp/ldr 解码（经 _objc_retain 槽 0x17e9478 校验✓）→selref 槽→共享缓存 SEL 名）：
  - SEL_A（stub 0x274e1d40，selref 槽 0xa25b7c0）= **"uid"**；
  - SEL_B（stub 0x274920a0，selref 槽 0xa29a9c8）= **"isEqualToString:"**；
  - SEL_C（stub 0x274dd640，selref 槽 0xa5ce310）= **"streamIndex"**。
  → handler 语义全解：**若 node.uid == ctx.field20.uid（串等）且 node.streamIndex == ctx.field20.streamIndex（值等）→ 把 x20 写入 ctx.field28→f8+0x28**——VM 层「按 uid/streamIndex 匹配的条件移动」泛型原语（ObjC 对象作类型化寄存器），ladon 算法由**节点图编排**体现，非单一原生函数。
- **★「按名找 ladon 方法」路径关闭**：全 methname 区（23MB，原地明文）扫描 ladon|argus|gorgon|khronos|securityfactor 族仅 **1 命中 = setAddSecurityFactorBlock:**——头名只在 __cstring，ladon 生产不以可辨名暴露为 ObjC 方法。
- **★TTNetworkManager 方法表在案**（234 实例+30 类方法含 IMP rva，`r81_sel_names.json`）：addSecurityFactorBlock=block property（setter IMP rva=0x26334b70，getter 族 0x21055a80）；tspk_requestForBinaryWithStreamTask:/tspk_requestForJSONWithURL_:（rva 0x1f4915c4/0x1f490c9c）等网络族全录。
- **★frida 环境教训登记**（禁重复踩坑）：本机 frida 无 `Memory.readByteArray`（用 `p.readByteArray`）；`Module.getGlobalExportByName` 可用（objc_getClassList/class_copyMethodList/method_getName/sel_getName/free 等均在，**objc_copyClassNames 缺**）；NativeFunction arg 用 'cstring' 报 invalid（用 'pointer'+allocUtf8String）；`readCString(max)` **不截 \0**（返回 max 长含 \0 串，首 token 截取用语义）；无 ObjC bridge。
- **产物**：`r81_sel_names.json`、`r81b_objc_slots.txt`（14 槽位）、hooks/tk_r81_sel_read.js（v1→v8）、tk_r81_sel_read.py、tk_idalib_r81b.py、本台账。
- **下个缺口（R82，按优先级）**：①**0x127xxxxxx VM 节点图离线解析**（快照页在案：0x127986000 等含节点指针——按 handler thunk rva（0x24fdxxxx/0x25xxxxxx 族）扫描节点表 → 定位 ladon 节点程序（a1=0x90=144 输入长度的哈希节点）→ 静态抽 ladon 字节码/数据流）；②addSecurityFactorBlock invoke IMP（0x21055a80 族）+ block invoke 0x2609f678 反编译顺链找 ladon 节点调用点；③rand#1/#5 用途；④终章评估。

### R82（2026-10-11 05:25→07:10）★★★ladon 生产现场打通：派发普查+调用序+工人函数+代码体 dump（换路成功）

- **快照节点图路线死证（第 3 击定案）**：17913 页全扫 ladon handler 指针形态 0 命中、dword rva 形态 0 命中、a0 元数据 0 命中（`r82_thunk_refs.json`/`r82b_rvascan.txt`）——ladon 节点图不在 replay 快照闭包（重放 ladon 退化→页从未被触）。纪律#4 换路。
- **HWBP 教训登记**：HWBP@0x24fdcc80 签名窗口 **0 命中**（guarded-store handler 不在 RPC 签名 ladon 路径，R79b 的关联作废）；HWBP@0x25ffd170 被 **corea NativeFunction 异常机制截胡**（"breakpoint triggered" 直送调用点，Process.setExceptionHandler 零回调）——本机 frida 下 NativeFunction 调用线程上不可用 HWBP，改 Interceptor。
- **★★★派发普查成功**（`r82e_s1fn_census.json`，Interceptor@0x25ffd170，9 事件/签）：**ladon 派发实证 = a0=0xd79435e、a1=0x90，每签 2 组**，返回地址 **0x260949c8 / 0x260949d4 / 0x26097b98 = 签名核 0x260945D0 体内调用点**（R49/R50 记录终被实况复证；R51 过滤空捕获=运维原因非地址错）。配对事件 a0=0x1/a1=帧缓冲（0x12894243c，[x26+0xc8]）。
- **★调用序钉死**（核内反汇编）：`bl getter(0x25ffd170=引擎单例) → ldr x1,[x26+0xc8] → bl worker`；工人 = **0x260c7364(w1)/0x260c681c(w2)/0x260c7628(w3)/0x26080d30(w4=mutex 保护读对象+0x188 u32)**；引擎 = **&unk_396A430（rva 0x396a430）**。
- **★静态反编译**（`r82f/r82g_decompile_*.txt`）：工人全为 **ret-chain 碎链 + MBA 自校验指针表**（0x396B188 表，以自身函数址经 MBA（0x10400040400/0xA060400A021040/0xFF5F9EBBF4C2FFA4 常量）索引）——逐碎块拼接为慢路径 → 转懂车帝 unicorn 重放路径。
- **★生产态一把抓**（`r82h_ladon_state.json`，50KB）：buffer 对象 0x104dd7c90=**ZTUM 标记参数 map**（10 字段项 0x281e87exx/0x2804faxxx，非 ladon 帧）；engine 区 8KB（engine obj 持 context+4 块对象、0x396B188 分派表、v05.02.03-ov-iOS 串）；**hash32/rand4 在 buffer/engine pre/post 全 MISS**（数据面在字段缓冲/arena）。
- **★★意外大奖**：**[x26+0xc8]@0x26097b98 → 0x14943b99c = 重映射区 ladon 工人代码体本体**（0x400B 在案：完整 prologue（stp x28..x29 六连）+ MBA 常量 0xaf2f6bcb/0x18c + CFF 状态比较（0x77/0x138/0x13）+ 查表/混算指令流）——**ladon 算法实体首次在案**。
- **产物**：`r82_thunk_refs.json`、`r82b_rvascan.txt`、`r82c_ladon_hwbp.json`、`r82d_ladonfn_hwbp.json`、`r82e_s1fn_census.json`、`r82f/r82g_decompile_*.txt`×9、`r82h_ladon_state.json`、`r82i_analysis.txt`、tk_r82*/tk_idalib_r82f/r82g/tk_r82c/d/e/h/i 脚本、hooks tk_r82c/d/e/h。
- **下个缺口（R83，按优先级）**：①**dump 全量工人代码区**（0x14943b99c 起 ≥8KB 含 ret-chain 后续碎块 + 同族引擎表代码）+ **帧定位**（context map 字段缓冲 0x281e87exx/0x2804faxxx dump / 工人读址 watch）；②**unicorn 离线重放工人链**（文件 __BD_TEXT + dump 覆盖页 + engine/帧注入 → 输出==真 ladon hash32 对拍，懂车帝 §613/613 判据）；③抽纯算公式 → ≥3 组任意输入验收 → 终章（argus 已 5/5，ladon 为最后一块）；④rand#1/#5 用途收尾。

### R83（2026-10-11 05:58→07:30）★★工人代码区 128KB 全 dump + 入口参数捕获 + 无标准密码常量实证 + 跳板懒绑定发现

- **★全量代码区在案**（`r83d_megagrab.json`，325KB）：worker 代码区 **32 页/128KB**（0x148a8b000/0x14b0e7000 等，跨 boot 移位）+ 数据页 3（0x124487000=TS1/TV1 标记描述符表、0x12748a000=XOR 混淆串表、0x130e5b000=运行态零页）——**数据页地址跨 boot 稳定**（0x124487000 两 boot 同址）。r82h/r83 工人头 1024/1024 一致（代码内容 boot 无关）。
- **★worker 入口参数捕获**（Interceptor 于 [x19+0xc8] 指向的入口，3 次/签）：args=(x0,x1,x2,x3,x8) 全为 **C++ 对象指针**（vtable 0x1269444c8 族 + 字段指针），144B 帧嵌在对象字段深层（0x200 dump 未见帧/hash32/rand4 标记）；返回地址 0x14b125620（调用方在 dump 窗口外 +3.5MB 区）。
- **★defrag 875 指令**（r83 boot 直体形态，`r83_worker_disasm.txt`）：skip-thunk 解析器（`add x30,lr,selector` 内联跳表）+ CFF 状态机（case 常量 0x18c/0xa4/0x77/0x138/0x13）+ MBA 魔数除法（0xaf286bcb=÷19、0xca4587e7=÷81 opaque 谓词族）+ 数据流锚点（`ldr w8,[x28,#0xc]`=输入对象字段、`bl 0x148bcc9d8` 助手）；**全 128KB 区无 SM3/SHA256/AES 常量**（SM3 IV/T、SHA256 H、S-box 全 MISS）——**ladon hash 为纯定制算术**（与 S1 族递推定性一致）。
- **★跳板懒绑定发现**：入口在 dispatch 时刻=`ldr x16,#lit; br x16` 跳板（literal=未绑定 sentinel 0x156da4000 未映射），执行时刻 literal 已绑定真体——**真体地址只能执行时读**（下次在 worker_entry onEnter 内 readPointer(entry+4) 取）。
- **产物**：`r83_deepgrab.json`、`r83d_megagrab.json`（325KB）、`r83_worker_defrag.bin`、`r83_worker_disasm.txt`（875 insn）、`r83e_zone_analysis.txt`、tk_r83*/r83d/r83e 脚本、hooks tk_r83_deepgrab/tk_r83d_megagrab。
- **下个缺口（R84，按优先级）**：①**执行时真体+调用方 dump**（worker_entry onEnter 内读跳板 literal 取真体页 + lr 调用方页 + 参数对象 0x1000+一层指针 + onLeave 重 dump 找 hash32 输出槽）；②**unicorn 重放 worker**（代码区+数据页+参数对象闭包注入 → 输出==真 hash32 对拍，懂车帝 613/613 判据）；③抽纯算公式 → ≥3 组验收 → 终章；④rand#1/#5 收尾。

### R84-R85（2026-10-11 06:17→08:40）★★ladon worker unicorn 重放打通（执行至镜像深函数 750 万写）+ 全套抓取/重放基建落成

- **★抓取链 v4**（`tk_r84_replaygrab.js`）：Interceptor@0x25ffd170（lr=0x26097b98 一次性）→ 原始头保存 → 代码区 **[cp-0x80000,+0x20000] 160 页** + 数据页 3 + engine 8KB + context map + **worker 入口参数 ×N**（x0..x3,x8）+ **BFS 数据闭包 64 页**（参数对象为根, 页级指针追踪, 深 2）+ post 重抓。产物 `r84_replaygrab.json`（2.3MB）。
- **★重放引擎 v13**（`tk_r85_replay.py`）：镜像基址由代码 stack-guard adrp 反推（BASE 精确 ✓）；装配序 codezone 最后（**BFS 同址页含 frida 补丁会覆盖原始头**——教训登记）；fetch 判定用 `UC_MEM_FETCH_UNMAPPED`（access==16 为误判, 教训）；**运行时区 shim 按 CODE 相对偏移**（op_new=CODE+0x14B23E0、memcpy 族=+0x14B24F4/+0x14B11B0，跨 boot 稳定 ✓）；**镜像门限 = BASE+0x4274000**（__DATA 全宽, 0x2a00000 为误）；**rva 形态计算调用 rebase 重定向**（表项 file 态=rva、设备态=base+rva，0x2604870c 等）——**重放现执行到镜像深函数（msub MBA 族）×750 万写**。
- **★产物诊断**：写入体积扫描+hash32 流搜索+PC 环+末段寄存器全录；**当前 blocker = 运行态数据页缺失**（0x1293d6xxx/0x28584d480/0x124675xxx 零填 → CFF 循环不退化 → 750 万写打转，设备侧该计算 ~ms 级）——非代码问题, 纯数据闭包问题。
- **adrp 扫掠清单在案**（代码→数据页引用, 重引用排序）：0x128487/88/89（镜像 ✓ 已解）、0x1293d6000/0x1293d7000（×103/×161!）、0x132d92/93xxx（×115/×98）、0x132ec9000 等 30+ 页 = 下轮抓取目标（JS adrp sweep 运行态解址）。
- **产物**：`r84_replaygrab.json` ×4、`r85_replay_run.json`、tk_r84_grab/tk_r85_replay、hooks tk_r84_replaygrab（v1-v4）、本台账。
- **下个缺口（R86，按优先级）**：①**抓取 v5 = adrp sweep**（代码区扫描→目标页 dump ≤64, 运行态绝对址本 boot 有效）+ **BFS 深 3**（cap 128）→ 数据闭包补全；②重放 v14：预期循环终止 → hash32 产物落点（写流/内存搜索）→ **对拍真 hash32（懂车帝 613/613 判据）**；③产物落点定位后抽纯算公式 → ≥3 组任意输入验收 → 终章；④rand#1/#5 收尾。

### R86（2026-10-11 07:06→09:20）★★★ladon 函数本体在案（1589 指令 defrag）+ 全架构打通 + 抓取 v5/重放 v15

- **★★★ladon 函数本体捕获**（`r86d_ladon_precise.json` + `r86d_ladonfn_disasm.txt`）：ladon 派发（a0=0xd79435e/a1=0x90，lr=0x260949c8）时刻 **x19 = ladon 函数代码指针**（重映射区，非对象——R82 起所有「x19=对象」读法勘正）；**1589 指令 defrag 完成**：CFF 状态机（case 0x88/0x34/0x5d/0xb0）+ skip-thunk 解析器（blr+w0=0x14/0x10）+ MBA opaque（0x7819_48b1/0x329_1620 族）+ **静态区密钥乘混合（adrp 0x12239c000+0xc30/0xc38 读值乘累加 = hash 密钥混合点）**——无标准密码常量（终证纯定制算术）。
- **★输入结构在案**：配对派发（lr=0x260949d4, a0=0x1）的 a1 缓冲 = **{u32 tag=1, u64 ptr}×N 12B 记录数组**（N≈32：0x118d10c70=ZTUM 参数 map、0x14bfxxxxx/0x1341b8xxx=代码片段对象、0x2a7ec7xx/0x298adxxx/0x30b2bdxx=数据缓冲）——ladon 管线组件表；x26+0xc8 = ZTUM map（与 worker 共用）。
- **★架构终图**（全链闭合）：`sig core(0x260945D0) → getter(0x25ffd170=引擎单例) → [w1/w2/w3 工人(0x260c7xxx ret-chain) + ladon 函数(x19 片段, CFF 1589)] → switch 派发器(0x2604870c/0x26048794, jpt@打包区) → VM 节点处理器(0x2604809C=切片拷贝节点 等) → 静态区密钥乘混合 → hash32`；X-Ladon = LE(rand#4)‖hash32。
- **★重放 v15**：224 代码页+64 sweep 设备页+128 BFS 页全闭包，全 entry 原生跑完（零 stub）——**rebase 表项机制实证**（file=rva/设备=base+rva）；但重放的是 **0x26097b98 派发的 worker（非 ladon 函数）**——R87 重放目标勘正为 **x19 ladon 函数本体**（入口=x19，输入=a1 元素+静态区）。
- **产物**：`r84_replaygrab.json`（3.9MB）、`r86c_ladon_deep.json`、`r86d_ladon_precise.json`、`r86d_ladonfn_disasm.txt`（1589 insn）、`r86_hashcore/r86b_core_0x2604*.txt`、tk_r86/r86b/r86c/r86d 脚本、hooks tk_r86c/r86d、本台账。
- **下个缺口（R87，按优先级）**：①**ladon 函数重放**：抓取 x19 片段区 ±0x8000 + a1 元素对象（12B 步距修正）+ 静态区 0x12239c000 页 → unicorn 从 x19 入口跑 → **对拍真 hash32**；②静态区密钥（0x12239cc30/38）dump 并纳入重放；③hash32 对拍成功 → 抽纯算公式（CFF 主链 1589→算式）→ **≥3 组任意输入验收** → 终章+disable；④rand#1/#5 收尾。

### R87（2026-10-11 07:26→09:50）★★ladon cell 结构设备实证 + ladon 函数静态区在案 + S1 机电池 2 轮全负(blocker 登记) + 重放目标勘正

- **★★ladon cell 设备实证**（`r87d_cell.json` ×6 轮，Interceptor@0x260463d0 冷路径 2-6 次/签安全存活）：每签 0x260463d0 被调 ~6 次（argus 族 cell f34=0xbc/0xd3 vs **ladon cell f34==真 rand#4（逐签核对 ✓✓）**）；ladon cell 结构 = {isa 0x126xxx, 0x20, 0x19, dataptr0x28xxxxxxx} + {isa, tags(5,4), ptr} + **[+0x30]=NSData 目标 u32（低 4GB 族 0x4bxxxx668）+ [+0x34]=rand#4**——R41 重放结构在设备全对。cell 嵌套件在案：f10/nested2=**"1791675xxx-466012054-1233" ID 串缓冲**、nested3="1233" 结构、f18 小结构、hex token 串（731dec6a45cac7a0 族）。
- **★NSData 区不可读定案**：产出 NSData 目标位于 0x4bxxxxxx 低 VA 区（0x4b6c3668/0x4ad7f668 族）——Memory 直读/m0(length) 均 access violation；**frida getRangeByAddress 不可靠教训再登记**（sr() 前置检查曾致 BFS/多次空抓，一律改直读）。
- **★ladon 函数静态密钥区在案**（`r87a_ladon_fn.json`）：x19 片段区 32 页 + **静态区 0x12239c000 整页（乘混合密钥料）** + engine 8KB + ZTUM map + a1 组件数组（{u32 count, ptr map, pad, ptr×N} 8B 步距布局——**12B 布局为误读勘正**）——**r87a 单 boot 闭包齐（ladon 函数重放材料）**。
- **★S1 机电池 2 轮全负（blocker 登记，纪律#4）**：`r87e_s1search.json`/`r87f_battery.json`——5 签 pieces 203B + 真 hash32，**60 窗×65536 种子×(last32/first32/xor4lane36/xor2lane72/xor2lane36/xor2lane36b)×正/反序全零命中**——**「ladon hash32 = argus S1 机 over pieces/frame 窗」假设家族证伪**（ladon 为 1589-insn 乘混合 CFF 机，非 rotl8-XOR 递推；R49/R50「S1 族滚动哈希」框架性误读纠正为「滚动式混合哈希」）。
- **★b64/生产点链澄清**：0x260d8158=VM 碎链 handler（非 b64 驱动）；b64 四元组 handler=0x26025498/ac/c0/cc（VM handler，热风险区）。
- **产物**：`r87a_ladon_fn.json`（300KB）、`r87c_sigcore.json`、`r87d_cell.json` ×4、`r87b_0x260*.txt` ×5、`r86b_core_0x2604809c.txt`（VM 切片拷贝节点 271 insn）、`r87e_s1search.json`、`r87f_battery.json`、tk_r87a/c/d/e/f 脚本、hooks tk_r87a/r87c/r87d、本台账。
- **下个缺口（R88，按优先级）**：①**ladon 函数重放**（r87a 单 boot 闭包：fnzone+staticzone+engine+map+arr → 入口=x19，args=(engine,map,arr,?) 变体 → 找 hash 行为+写流 → 对拍同 boot 真 hash32（r87a headers 在案））；②若 args 不定 → 在 ladon 函数入口钩（app 启动早期 arm）捕真参；③hash32 对拍成功 → 抽纯算公式 → ≥3 组验收 → 终章；④rand#1/#5 收尾（call#3/#5 f34=nonce 族疑 rand#1/#5 候选——**rand#3=argus nonce、rand#4=ladon nonce、rand#2=gorgon，剩余 rand#1/#5 = call#3/#5 的 f34 候选 0x130b9ae0/0x685f4df9 族**）。

### R88（2026-10-11 07:50→09:40）★★单 boot 全闭包落成 + worker 管线重放全链跑通（op_new/memcpy shim 全发）+ 函数指针表区为最后缺口

- **★★单 boot 全闭包**（`r88c_full.json`，2.9MB，零 cp 钩设计避「运行中补丁自锁」）：wkzone 224 页 + fnzone 32 页（ladon 函数）+ elems 31（组件数组元素含 pagemem）+ worker 入口真参 ×3（x0..x3/x8+0x1000）+ BFS 48 + staticzone(0x12239c000) + engine + map + regs + headers 真值。
- **★重放 v6 全链跑通**（`tk_r88_fnreplay.py`）：**装配序终定**（代码区最后装——BFS/元素页含 frida 补丁必覆盖原始头，第 3 次踩）；**stack guard 槽播种**（adrp/ldr [P+0x838] 模式自动识别）；**insane 地址护栏**（≥0x10000000000 即 emu_stop——native mem_map(0xfffff…)段错误定案）；**handled 分支 shim_ret 漏接 bug 修复**；**worker 管线端到端原生执行至 ret**（op_new×N + memcpy×N shim 全发，130-176 写/entry）。
- **★最后缺口定位**：**运行态函数指针表区**（0x126aa5000 族=BASE+0x48b000，__DATA 外运行态构建）——重放中零填 → MBA(0) 垃圾跳转 0xffffffffff560390/0x697463656dc472f3（shim 返 0 跳过）→ **hash 路径未达**——该表设备态=重映射区函数指针，须运行态 adrp sweep 抓（r88c 未含 sweep）。
- **产物**：`r88c_full.json`、`r88_fnreplay.json`、tk_r88c_grab/tk_r88_fnreplay、hooks tk_r88c_fullgrab、本台账。
- **下个缺口（R89，按优先级）**：①**运行态 adrp sweep 抓函数指针表区**（python 从 wkzone hex 反解目标 + readpage RPC，本 boot 有效）→ 重放 v7：hash 路径执行 → **对拍真 hash32**；②对拍成功 → 抽纯算公式（1589-insn 主链）→ ≥3 组任意输入验收 → 终章+disable；③rand#1/#5 收尾。

### R89（2026-10-11 08:20→09:50）★抓取 v5 全要素 + 签名核重放攻坚 + 发散根因分层 + R90 路线定案

- **★抓取 v5 全要素**（`r88c_full.json` 4.0MB）：adrp sweep 96/117 运行态页（指针表区设备内容）+ sigcore 输入（x0=423B 结构/x1=0x1a7/x2 + x0_kids + **sig_bfs 40 页对象图**）+ 既有全套（wkzone 224/fnzone 32/elems 31/wentries/BFS 48/staticzone/engine/map/regs/headers）。
- **★worker 重放 v7**：sweep 注入后**写量 130→587、熵 0.41→1.38、垃圾跳转清零**——闭包质量飞跃；但 **fn_pcs=0（ladon 函数区零执行）**——worker 管线不到 ladon 函数：**ladon 派发在签名核 0x260945D0 体内**（重放入口须在签名核，不在 worker）。
- **★签名核重放 v1-v4**：入口=BASE+0x260945D0（file 供页 ✓）+ sig(x0,x1,x2)——**x29 碎链继承自调用方**（首崩 [x29,#-0x6c] x29=0 定案）；深入后遇空调用 → **NULLSRC 读取环回溯**：空调用 fn 来自**栈槽**（0x16d00089xx）——**数据条件分支发散**（条件字节读自缺失数据区→与设备不同路→fn 槽未填）——重放≠设备的发散根因与 argus 时代同型（数据依赖分支），非代码问题。
- **★R90 路线定案**：**warm 快照 + 代码/静态料移植**——replay_used_20261011_000144_fix.json（17913 页，VM 节点/arena/cell/423B 等价物全在）+ r88 代码区/静态区（**内容 boot 无关已证（1024/1024）→ 跨 boot 可移植**）+ r88 引擎（guard 播种/rebase/shim/insane 护栏）——在快照内存上重放签名核/ladon 段 → ladon 函数执行 → 对拍 000144 真 hash32（a25508be…在案）。
- **产物**：`r88c_full.json`（4.0MB）、`r88_fnreplay.json` ×3、tk_r88c_grab/tk_r88_fnreplay、hooks tk_r88c_fullgrab（v1-v5）、本台账。
- **下个缺口（R90，按优先级）**：①**warm 快照重放 v2**（快照内存 + 移植代码/静态料 + r88 引擎全特性）→ ladon 函数执行 → hash32 对拍；②对拍成功 → 抽纯算公式 → ≥3 组任意输入验收 → 终章+disable；③rand#1/#5 收尾。

### R90（2026-10-11 08:34→11:10）★★快照重放 v2 深入 ladon 派发区 + 引擎级 rebase 修复 + 镜像 ladon 块两形态实证 + 热捕 v4

- **★快照考古**（`r90a_snapscan.txt`）：000144 快照**自带重映射代码区**（0x146e/0x146f 等 98 页）+ **ladon 片段签名命中 0x146f70c70 = 签名核 ladon 块的镜像 rva 0x26094c70**——ladon 函数=签名核体内 ladon 块（非独立外部函数，终钉）；输入对象页/randlog(mach_absolute_time/gettimeofday/rand())在案。
- **★★引擎级 rebase 修复**（tk_unicorn_replay.py 通用）：rva 形态计算调用（0x1000..0x17bc000 / 0xe3d0000..0x274ffb000）→ **stub 页 + on_code 重定向**（勿在 unmapped 钩内直改 PC——UC_ERR_MAP 实证，第 2 次印证 R88 教训）——回放从「42 shims 早退」→「**深入 ladon 派发区（getter 0x25ffd170 初启序列过完，x1=0x90=144 实证）**」。
- **★热捕 v4**（`replay_snap_20261011_091121.json`，14006 页）：supplement 含**引擎全域 0x396000-0x397000**（初启对象页 0x3961768 缺页补齐）+引擎表目标+静态区+sig x0 子页；boot=3 可于 290s 内完成，**boot=5 因流式 14K 页超时登记**（两次）。新真值签 2 组在案（085140: hash32=80fa68f3…、091121: aku5cLLB…）。
- **★ladon 块两形态实证**：**file 形态**（rva 0x26094c70，`ea6b40b9…` CFF+MBA，IDB 可读可反编译）≠ **运行形态**（快照/重映射区 `ec0309aa…`=R86 已 defrag 的 1589-insn 版）——**运行期自补丁实证**；算法抽取以运行形态（在案）为准，file 形态供交叉验证。
- **当前卡点**：回放深至 w1/w3 工人蹦床区（0x260c6xxx）后**运行态对象长尾发散**（数据页链逐页发散，非代码问题）——R91 转「静态抽取为主、回放对拍单点为辅」。
- **产物**：`r90a_snapscan.txt`、`r90b_table_targets.json`、`replay_snap_20261011_085140/091121.json`、`r90_writes*.json`、`r90_*_log*.txt` ×8、tk_unicorn_replay rebase 修复、tk_replay_capture_warm 补种 v4、本台账。
- **下个缺口（R91，按优先级）**：①**ladon 块算法静态抽取**（运行形态 1589-insn（r86d_ladonfn_disasm.txt）+ cell 输入（r87d）+ 真值 ~12 组 → 乘混合公式候选 → 逐字节验证）；②需 IO 点时对拍**单点局部回放**（0x146f70c70 运行形态 + 快照内存 + cell 参数）；③≥3 组任意输入验收 → 终章+disable；④rand#1/#5 收尾。

### R91（2026-10-11 09:19→11:40）★多形态 ladon 块反编译 + 单点回放三连 + 回放 blocker 分析（纪律#4 换路）

- **★ladon 块两形态反编译在案**：file 形态 `r91_ladon_block_0x26094c70.txt`（220 insn+伪代码：CFF 状态机+MBA 间接调用(unk_18A8BE8/unk_18A8C00 静态键表)）；运行形态 `r86d_ladonfn_disasm.txt`（1589 insn，自补丁版）。
- **★单点回放三连**（入口=派发点 0x260949c8，全寄存器(x0-x30)+栈帧+全闭包(r88c)）：**稳定卡双态陷阱环**（0x26094c58↔0x26094ca8：w25≠0x92 → b.gt(0x176>0x132) 恒真自锁）——**CFF 巨型函数的状态机依赖全历程状态**，单点切入必陷陷阱态（寄存器/栈/x29（corea 运行时 ctx.x29 不可读）/调度表任何一项偏差都导向陷阱）。
- **★快照回放对照分层**：000144 快照（boot=5 暖捕）= 唯一深入版（138 派发+4/9 randlog，风暴于 MBA 表目标缺页）；091121/093451（boot=3）= x0 跨页截断早退（补页后 49.5s/30K shim 深至 CFF 初启）→ **栈槽计算调用风暴**（fn 槽被 ObjC 准备期未填）——**回放 blocker 分析（纪律#4，R84-R91 共 8+ 变体无新证据收敛）**：①TikTok 管线为 **ObjC 驱动**（uid/streamIndex/isEqualToString:/TTNet 对象构建），stub→nil 必然退化（懂车帝 cipher 无 ObjC 依赖故成立，此处不成立）；②CFF 巨函状态机须全历程保真；③运行态对象长尾（vtable/引擎域/初启对象/栈槽）逐层发散——**全管线 unicorn 回放 = 不可行路径（定案）**。
- **★换路定案（设备侧 IO 直捕）**：ladon hash 输入=144B 帧（SM3(query)/SM3(body)/khronos/aid/设备串/rand 域——**全部静态可算或可捕**）+ 静态密钥（staticzone 在案）+ 1589 指令机（在案）；**缺 = IO 布局（帧在 ladon 块眼中的形态）**——下轮设备侧：①**b64 四元组 handler（0x26025498/ac/c0/cc，~90-150 次/签 冷可活判）钩**：读其源缓冲 → ladon 36B(rand4‖hash32) 源址+值+arena 邻居（帧布局）；②由源址回溯 144B 帧实体 → IO 布局钉死 → 1589 指令机局部回放（输入=帧+密钥）→ hash32 对拍。
- **产物**：`r91_ladon_block_0x26094c70.txt`、`r91b_ladon_replay.json` ×3、`replay_snap_20261011_091121/093451.json`、`r91_*log/txt` ×6、tk_r91b_ladon_replay、tk_idalib_r91、tk_unicorn_replay（TK_REBASE 门）、tk_replay_capture_warm（x0 跨页）、本台账。
- **下个缺口（R92，按优先级）**：①**b64 handler 钩捕 ladon 源缓冲**（源址+36B+arena 邻居扫描 → 144B 帧定位）；②**帧→ladon 块局部回放**（1589 机+staticzone 密钥+帧输入 → hash32 对拍真值（~14 组在案））；③对拍成功 → 抽纯算公式 → ≥3 组任意输入验收 → 终章+disable；④rand#1/#5 收尾。

### R92（2026-10-11 09:38→11:20）★★★b64 会话结构全解 + ladon 36B 源/生产缓冲双实证 + ladon cell 阵列 + 帧原料定位

- **★★★b64 会话结构钉死**（`r92b_b64.json`，Interceptor@0x260254ac 冷路径 87 事件/签安全存活）：**argus 会话**（a4=0xe2=226B 源，75 四元组，a3=输出缓冲，a5=源偏移+3/调用）+ **ladon 会话**（**a4=0x24=36B 源**，12 四元组，a5 0→0x21）——a3=任务缓冲、x21=请求对象（UA 串）、a1=输出长（0x131/0x31）。
- **★★ladon 36B 源/生产缓冲双实证**：①任务缓冲 a3（0x282fd2140 族）`[rand#4‖hash32]` 逐字节=头 X-Ladon 解码 ✓✓；②**生产缓冲 0x282fc88c0 族**（cell 数据指针二级追踪发现）同内容 ✓✓——hash32 产出槽=0x282fc88c0 族（0x28xxxxxxx job arena）。
- **★ladon cell 阵列钉死**：0x16b3dc4fc..0x16b3dc578 等 **0x18 节距 cell 阵列**（{isa 0x126e804c8, size1, size2, dataptr}），**ladon cell=0x16b3dc578（rand#4@+0x34，三签复证）**；khronos cell（khrLE@0）；rand#4 存根在 x19 上下文 +0xac；dataptr 族（0x2842cea60(ladon cell)/0x2842cc580/0x281ff4e40/0x281ff5100）。
- **★帧原料定位**（cell 数据缓冲全解）：**URL 全文、"1791683328-466012054-1233"（khronos-设备号-aid ID 串，逐签变）**、"1233"(aid×3 处)、"466012054"、"7694653513917302285"(installid)、"App Store"、**hex token 双串（"895db0921944f4e2"+"478940c4f342f027"，会话 token）**、"X-Argus\0"/"X-Gorgon\0" 头名——**144B 帧=ladon 块对这些原料的装配（SM3 在管线内自算）**；SM3 前缀/hash32 不在原料缓冲（中间态瞬态）。
- **产物**：`r92b_b64.json` ×3（含 dp 17 目标）、tk_r92_grab/tk_r92b_grab、hooks tk_r92_srcgrab/tk_r92b_b64grab、本台账。
- **下个缺口（R93，按优先级）**：①**ladon 块局部回放 v4**（入口=块 invoke(0x2609f678) 合成参数（block 对象+伪 NSURL/NSDictionary）+全闭包+staticzone → CFF 全历程 → hash32 对拍；入口在签名核则 w25=0x92 须由 0x260945e0-0x260945f4 历程设置）；②**生产写观察**（生产缓冲 0x282fc88c0 族的分配点/写入点钩 → 生产 PC+帧实体）；③对拍成功 → 抽纯算公式（原料→帧装配+1589 机）→ ≥3 组任意输入验收 → 终章+disable；④rand#1/#5 收尾。

### R93（2026-10-11 09:52→11:50）★invoke 对象全闭包 + 重放 v4 + 镜像门限重大勘正 + 生产助手 4783 指令全链

- **★invoke 对象全闭包**（`r88c_full.json` 4.2MB）：块 invoke 入口对象（block(isa=__NSStackBlock__, invoke=重映射 ptr, descriptor, 捕获上下文(0x129xxxxxxx 重映射对象+nonce qword)）+ NSURL(__NSCFURL, 串@+0x18) + params(空字典单例) + **isa 类页×5**）——单 boot 与全套一致。
- **★镜像门限重大勘正**：供页门限 `BASE+0x4274000`(69.7MB) **过窄**——模块 VM 全跨 ~698MB（IMG_END=0x2AA2E000），此前 R85-R91 回放中 0x24559198 族（~604MB rva）的镜像 helper 全被误判为外部而 stub（**门限 bug，非内容缺失**）——已修为 0x2AA2E000（R85 的「__DATA 全宽」读法为误，IMG_END 为准）。
- **★重放 v4**（invoke 入口+isa 类页+宽门限）：fn_pcs 962（helper 链真实执行）后止于第二个 helper 的 **ObjC 内部反演**（[block+flags] 当指针解 → 0xc1000004 垃圾跳转）——**unicorn 回放 blocker 第 4 种变体复证（R91 定案成立，不再升级）**。
- **★★生产助手 0x260463d0 全链 defrag 4783 指令**（`r93c_260463d0_defrag.txt`）：ret-chain 全解；调用表=switch 派发器(0x2604870c×2)+VM 聚合节点(0x2604809c×2)+import stub 族(0x27478/0x27479 __got 装载)；常量=MBA 族(0x9ebb/0xff5f/0xffa4/0xf4c2)；**无 SM3 常量（纯定制算术三证）**——**ladon 生产算法实体=该 4783 指令链（cell→36B NSData）**，静态抽取目标锁定。
- **产物**：`r88c_full.json`（4.2MB）、`r93_invoke.json`、`r93c_260463d0_defrag.txt`（4783 insn）、tk_r93_grab/tk_r93c_defrag、hooks tk_r93_invgrab/tk_r88c_fullgrab（invoke 对象+isa 页）、tk_r91b_ladon_replay（门限修复）、本台账。
- **下个缺口（R94，按优先级）**：①**生产链算法静态抽取**（4783 insn：锚定 cell 字段读（[x0+0x34]=rand#4/[x0+0x30]=NSData/[x0+0x10/0x18/0x28]=嵌套）与 32B 写出点 → 数据流回溯至乘混合环 → 公式候选 → 真值 ×14 逐字节验证）；②验证成功 → ≥3 组任意输入对 oracle 逐字节 → 终章+disable；③rand#1/#5 收尾。

### R94（2026-10-11 10:05→11:30）★生产链结构全解（关键表/常量/模式）+ 电池两连负 + MAM/HWBP 评估 + 终局路线定案

- **★生产链结构钉死**（4783 insn 分析）：**0x1824000 = 间接调用键表**（[x+#0xb58..0xba0] 取 fn 指针, `mul×mul` MBA 自校验派发）；**ObjC/vtable 派发模式**（`[obj]→[obj+0x38]=fn(sp+0x38)` 方法调用）；**0x1e8 handler 向量**（R6x「x0 handler 向量」的消费点）；opaque /3、/7 魔数族（0xaaaaaaaaaaaaaaab、0xb6db6db7、0x24924924）。
- **★ladon 函数（1589）关键钉死**：**w1=0x90=144 帧长**（state 机内, **两 ladon 序列/签**（line 296/503 双 setup，与普查 ev#0/1+ev#6/7 一致））；**w0=0xd79435e 常量**（R50 的 a0=ObjC 元数据/fingerprint 方法取件点， ladon 块内实证）；**静态键 0x12239cc18/c30/c38**；无 SM3 常量（四证纯定制）。
- **★电池两连负（纪律登记）**：FNV-1a-64/FNV-1-64/murmur2_64a（8 种子）过 argus pieces 全窗/反序/全 203B **0 命中**（`r94b_battery.json`）——ladon 输入非 argus pieces 直接窗口（与 R87 S1 电池互证：ladon 帧为原料新装配）。
- **★MAM/HWBP 评估**：MemoryAccessMonitor 本机 frida 探针**启用成功但 0 事件**（无操作死）；HWBP 字节覆盖（~48B）不足以盯 36B 生产写——**arena 写观察须 HWBP 多点或放弃**。
- **产物**：`r94b_battery.json`、`r93c_260463d0_defrag.txt`（4783 insn）、`r86d_ladonfn_disasm.txt`（1589 insn 结构标注）、tk_r94b_battery/tk_r94_mam_probe、本台账。
- **下个缺口（R95，按优先级）**：①**a3 复用验证+HWBP 生产写捕获**（同会话双签：sign1 记 a3，HWBP 写 a3+4..+36（6 watchpoint 覆盖）于 sign2 → 生产 PC+帧实体；若 a3 逐签变则转 ②）；②**1589 机 CFF 系统抽取**（状态常量（0x88/0x34/0x5d/0xb0/0x40）分虚实，抽取实算环（mul-mix 族）→ 候选公式 → 真值 ×14 逐字节验证）；③验证成功 → ≥3 组验收 → 终章+disable；④rand#1/#5 收尾。

### R95（2026-10-11 10:15→11:20）★★HW 写观察点机制打通（应用线程零截胡）+ 生产/输出两缓冲澄清 + 源缓冲族定位

- **★★HW 写观察点机制终通**（`r95_wp.json`）：4 个 watchpoint 覆盖 a3+4..+36（32B）——**在 invokeFn 内布点必被 corea NativeFunction 截胡/挂起（2 次超时实证，第 2 条死路登记）；改等应用自发签名后 25s 内 12 次命中（b64 会话 3B 拷贝×12，零截胡，Process.setExceptionHandler 正常收全上下文）**——「HWBP/watchpoint 只能用于应用线程」判据坐实。
- **★输出/源两缓冲澄清**：a[3]（0x100954000 族）= **b64 输出工作区**（命中写 x0=此）；**ladon 36B 源=0x283c99c80 族（0x28xxxxxxx job arena，命中 x1=此）**——与 R92 a3（0x282fd2140 族）同族互证；b64 会话=libsystem 变体（pc=0x1925a4544）按 3B 从源向输出工作区搬运 ×12。
- **★本次命中栈**：sp 含 0x170c680xx 族调用方指针（b64 驱动链）。x2=0x3（3B）×12 = 12 四元组 = ladon 36B 一场。
- **产物**：`r95_wp.json` ×2、tk_r95_grab、hooks tk_r95_wpwatch、本台账（含 invokeFn 内布点死路登记）。
- **下个缺口（R96，按优先级）**：①**源 job 缓冲写观察**（布点于 **源缓冲（0x28xxxxxxx job arena，经 b64 钩源指针确认非 a[3]）** +4..+36 → 等下一场自发签名 → **生产写命中 → 调用方 PC/lr = 装配点** → 冷钩装配点 dump 读迹 → **144B 帧实体**）；②若源缓冲逐签不重用 → 转 1589 机 CFF 系统抽取（虚实状态分离, mul-mix 环, 真值×14 验证）；③对拍成功 → 抽纯算公式 → ≥3 组任意输入验收 → 终章+disable；④rand#1/#5 收尾。

### R96（2026-10-11 10:27→11:50）★★ladon 生产上下文全 dump（cell 22 指针图）+ 帧原料三件套新定位 + 观察点机制再证

- **★★ladon 生产上下文全 dump**（`r96b_cell.json`，Interceptor@0x260463d0 冷路径存活）：ladon cell（0x16dad8578，f34==rand#4 六签复证）**22 指针图**全解：
  - **URL path 缓冲**（`"1/user/follower/"`+0xff 填充区）——SM3(query) 的原料实体；
  - **khronos@cell+0xb8** + **job arena 指针 0x283c937e0/0x283c91e30**（0x283c9xxxx=job arena 族实证）；
  - **会话 token 串 `"jhxI3kXWz0DkdpdiS8VR0tDuBMG2GqJy+"`（b64 形态 34 字符，疑新随机源/会话随机）**；
  - tags 变体（(0x21,0x20)/(0x11,0x10)/(0x40,0x20)/(0x40,0x24)/(0x20,0x19)/(0x05,0x04)）、嵌套代码片段（0x1490xxxxx）。
- **★观察点机制再证**（`r96_srcwatch.json`）：自发签名 b64 会话 ×12 命中（1B 拷贝×12，源=0x28472c820 族(job arena) → 输出=0x10473c000 族）——**x1=源缓冲地址直接可得**；同地址重复命中=观察点未应答重触/同 call 多次，须 unarm-on-hit 或接受。
- **★帧原料清单（全部定位/可算）**：URL path、query 串、aid(1233)、khronos、devid(466012054)、installid(7694653513917302285)、sdkver(v05.02.03-ov-iOS)、App Store、hex token 双串、**会话 token 串(jhxI3kXWz0DkdpdiS8VR0tDuBMG2GqJy+)**、rand#4、静态键(staticzone)——**144B 帧装配原料齐备**；算法机（1589 insn ladon 函数）在案。
- **产物**：`r96b_cell.json`、`r96_srcwatch.json`、tk_r96_grab/tk_r96b_grab、hooks tk_r96_srcwatch/tk_r96b_cellgrab、本台账。
- **下个缺口（R97，按优先级）**：①**job 缓冲写迹捕获**（0x260463d0 ladon 调用 enter 时经 cell+0xb8 邻指针定 job 缓冲 → 同调用内布点（受截胡限制 → 改在 ladon 调用 onLeave 后 organic 验证复用）→ 生产写+调用方 PC → 冷钩 dump 读迹=帧实体）；②**1589 机 CFF 系统抽取**（mul-mix 环实算抽取, 真值×14 逐字节验证）；③验证成功 → 抽纯算公式 → ≥3 组任意输入验收 → 终章+disable；④rand#1/#5 收尾（jhxI3kXWz0DkdpdiS8VR0tDuBMG2GqJy+ 串族=rand#1/#5 候选）。

### R97（2026-10-11 10:39→11:20）★★★描述符表离线解析全破：MBA 反偏置 + 三族解扰算法 + 帧字段名解出 + cron 重建

- **★cron 事故修复**：原定时任务（automation_367423b8）已在系统中消失（not_found），即「定时任务没再跑」的根因；已重建为 **automation_87c91ea6**（`7,37 * * * *` Asia/Shanghai，local_conversation，k3-agent，45min 超时，enabled 已核）。
- **★1589 机=编排器定性**（r86d_ladonfn_disasm 全读）：真实工作块仅 ~10 个（getter+worker 取件 / map-find / 装配 / 解扰 / 清理），其余为 CFF 调度 hub+MBA opaque；blr 间接调用全经 **0x12445e000 族描述符表**（运行期构建，文件态无）。
- **★★MBA 自定位块解出**：`adr x10,#anchor`+and/orn/movk/eor(0xff5f9ebbf5f047d4) 常量族 = **常量 MBA**，本 boot 求值 = **-0x108ad70**（bias 随 boot 的 fn 地址变，非代码 delta）；描述符槽 stored+bias=real。**文件态对拍否证**：staticzone/描述符表/串页均为运行期构建页（文件态=打包码）。
- **★运行时 adrp 解码抓表成功**（`r97_tablegrab.json`，JS 有符号位比较 bug 一修即中）：fn=0x146c10c70 → desc=0x1244e6000 / static=0x122424000 / str=0x125425000（**数据页 VA 跨 boot 漂移，adrp 运行期解码为唯一正解**）。
- **★★描述符槽全解析**（`r97_descmap.json`）：代码槽 ×10（fn+0x1428/+0x14c4/+0x161c/+0x44d8/+0x4574/+0x4774/+0x71fc/+0x8d64/+0x8e24/+0x8ee4，**全在 r88c fnzone 覆盖内**）+ 数据槽 ×10（0x12edf1xxx 键调度结构 / str 页 / 页内间接）。
- **★★★三族解扰算法抽出+纯算**（`r97_deadbeef_helpers.txt`，全 ~30 指令小函数，种子 0xDEADBEEF）：
  - **blkI**（fn+0x8d64，18B）：dword `rol9(src^0xDEADBEEF)` ×4 + 尾字节 ^(0xDEADBEEF>>(i*8)) → **`"x-tt-bh-requested"`**；
  - **blkJ**（fn+0x8ee4，18B）：**glibc LCG（0x08088405，+1）流 XOR**（每 dword 一步）+ 尾字节末态 shift → **`"HttpRequestCallb"`**（16 字符+填充）；
  - **blkK**（fn+0x8e24，10B）：**CBC-XOR**（d0=s0^DE，d1=s1^s0^DE）+ 尾字节 → **`"X-SS-STUB"`**。
- **★★帧模型跃迁**：ladon 帧 = **按名字段装配**——字段名静态加密存 str 页，运行期解扰入 0x12edf1xxx 键结构，map-find（键@条目+0x20）按名从引擎 map 拉值，**fn+0x14c4（0x390 栈帧主装配，block F 调用）= mix 核最大候选**；X-SS-STUB（TikTok 已知头族）/x-tt-bh-requested/HttpRequestCallb 为已解字段名，str 页其余 blob 待逐槽扫。
- **产物**：`artifacts/r97_tablegrab.json`（含本 boot 三页全量+新真值签 zwykRNMe…）、`ida_out/r97_deadbeef_helpers.txt`、`ida_out/r97_descmap.json`、hooks/tk_r97_tablegrab.js、scripts/tk_r97_tablegrab.py、本台账。
- **下个缺口（R98，按优先级）**：①**fn+0x14c4 主装配函数 defrag 全解**（r88c fnzone 在案，0x390 帧 CFF；锚点：map-find 结果消费点、144B(w1=0x90) 消费、32B 写出、三字段名对应值拉取）→ mix 环公式候选；②str 页 blob 全扫（同族解扰批量还原全部字段名 → 帧字段清单）；③公式 → 真值 ×14 逐字节验证 → ≥3 组验收 → 终章+disable；④rand#1/#5 收尾。

### R98（2026-10-11 11:20→12:10）★★全链 defrag 完成 + 「ladon 无原生 hash 函数」架构定案 + 跳板表全解

- **★fn+0x14c4 主装配 defrag 2640 指令**（`r98_assemble_defrag.txt`）：CFF 驱动器；调用=ObjC 存取器/容器/清理；热调用 0x14870cb4c(x8)=delete 族；**第四字段名解出="3019"**（CBC 解扰自 0x125abdadc→0x12f48986c，惰性初始化）；引擎 map 消费点=getter+x1=[x19+0xc8]→0x1472db628。
- **★四候选 defrag**（`r98_engmap/accum_init/accum_fin/mapout_defrag.txt`，r98_codegrab 60 页）：accum_init=33 insn 平凡；**accum_fin(0x146b5e108,1099 insn)**=同族 CFF 收尾机（MBA 分支+ObjC msgSend×18）；**mapout(0x146b79110,4294 insn)**=**自定义 u32 哈希 map 容器**（mul×0x29 开地址探测+墓碑 -1/-2，非密码混合）；全部乘算=MBA 分支或数组索引，**无数据混合环**。
- **★★跳板表全解**（`r98_stubgrab.json`，运行期 adrp 解码 tabA=0x12251b000/tabB=0x12251d000）：远区 0x146xxxx「函数」=懒绑定跳板（adrp+ldr x16+br），**全部槽位解析=共享缓存 import**（B+0x448=objc_msgSend、B+0x478=objc_retain、B+0x480=objc_retainAutorelease、B+0x488=RRv、0x1dc6f8xxx/0x1dc57cxxx=libsystem 族）——**R80「ladon=纯 ObjC 消息驱动」在装配/收尾/容器三层全部复证**。
- **★★架构定案**：**ladon 不存在原生 hash 函数**（编排器 1589/装配 2640/收尾 1099/容器 4294/跳板叶 27 槽全链排查完毕）；hash32 = **LTC VM 节点程序的涌现输出**——VM 字节码（节点图）即算法本体，原生 handler（切片拷贝节点 0x2604809c 族）仅提供节点语义。纯算化=**重建 ladon VM 程序**（节点序列+参数+逐节点语义），非定位单一混合函数。
- **产物**：`r98_assemble_defrag.txt`（2640）、`r98_engmap/accum_init/accum_fin/mapout_defrag.txt`、`r98_mo_h8b2a0/h9028c/h8d098/h8b498/h37df4/h45908_defrag.txt`、`artifacts/r98_codegrab.json`（60 页）、`r98_fargrab.json`（8 页）、`r98_stubgrab.json`（表页 6+本体页 20+新真值 0Oi4Z9Of…）、hooks tk_r98_codegrab/fargrab/stubgrab.js、scripts tk_r98_*.py ×3、本台账。
- **下个缺口（R99，按优先级）**：①**ladon VM 执行迹捕获**（hook switch 派发器 0x2604870c/0x26048794 或 handler 0x2604809c 族：ladon 派发窗口内记录节点 handler 序列+节点参数（cell/arena 指针）→ ladon VM 程序实体；先做单签存活测试防热区自杀）；②VM 程序→逐节点语义标注（对照已 defrag 的 handler 语义）→ 帧装配+混合公式重建；③真值 ×14 逐字节验证 → ≥3 组验收 → 终章+disable；④rand#1/#5 收尾。

### R98b（2026-10-11 11:07→11:40）★★str 页全扫：字段名全清单 + ID 格式串钉死 + dyn_seed 子系统浮出 + 4×b64 密钥 blob（并发轮，纯离线零设备）

- **★并发说明**：本轮（11:07 触发）与上一轮（10:37 触发，超时运行至 ~11:33 写 R98/R99 材料）并发；本轮纯离线（未触设备/frida），做 R97 既定缺口②（str 页全扫），与并发轮的缺口①（fn+0x14c4 defrag 链）互补无重复；台账追加前已重读尾部防写碰撞。**30min 间隔 < 45min 超时 = 结构性重叠**（本轮与上轮即重叠实例）——重叠双轮同挂设备有 frida 会话互踩风险。**改频尝试**：本轮内 AutomationUpdate 调 `7 * * * *` 被 `run_in_progress` 拒（运行中的 Automation 不能自改触发器，任何一轮都无法自修）——**须在无运行窗口由人工/外部把 cron 改为 `7 * * * *`**（整点小时间隔，保 45min 预算，消重叠）；未改前重叠会每轮复现，后续轮次写台账前必须重读尾部。
- **★方法链**（全离线）：三族解扰 Python 精确复实现（`tk_r98_strscan.py`：blkI=rol9(src^0xDEADBEEF)、blkJ=LCG(0x08088405,+1) 流 XOR、blkK=CBC-XOR，逐指令模拟混淆索引步进，三已知锚点逐字节复证 ✓）→ desc 页**偏置指针扫描**（stored+bias=real，bias=-0x108ad70，得 **22 个 str 源指针**）→ 零沟区域切分（35 区）→ 锚点约束 tiling 铺满（`tk_r98_tiler.py`）。
- **★★字段名全清单**（策展版 `ida_out/r98_field_inventory.json`，原始扫 `artifacts/r98_strscan.json`/`r98_strtiles.json`）：
  - **帧字段**：`HttpRequestCallback`（全名 19 字符——R97「HttpRequestCallb+2pad」勘正为 20B blob）、`WebsocketRequestCallback`、`frametype`、`signversion`、`lid`、`signinfo`、`signvalue`、`aid`、`mssdk`、`URL`、`PAYLOAD_MD5`、`vector`；
  - **头名**：`X-SS-STUB`、`X-METASEC-MODE`、`X-BD-CLIENT-KEY`、`X-BD-KMSV`（截短形态存疑）、`x-tt-bh-requested`；
  - **URL 装配组**（desc+0x590..0x5b0 连续五槽）：`http`/`https`/`://`/`5256`(K 解，存疑，I 解='ljdj')/`aid`；
  - **★ID 格式串 `%s-%s-%s`**（str+0xc11 J9）——R96 设备料 ID 串 `1791683328-466012054-1233` = `sprintf('%s-%s-%s', khronos, devid, aid)` **装配模板钉死**；
  - **sdkver 部件**：`v05.02.03`(K10@0xc1a)+`iOS`(I4@0xc24)+`1.0`(I4@0xc28)（`-ov-` 片段不单独成 blob）；
  - **★dyn_seed 子系统**：`dyn_seed`/`dyn_deviceid`/`dyn_last_update_time`/`version`/`seed_pull_interval`/`cold_start` + 数字配置表（1180/1233(aid)/259/662155/1340/4082/8660/385522/310024/580589/2657/3332/473824/3006/1811，三区独立加密副本互证）——**ladon fn 唯一直接代码引用的 str 偏移 str+0x930（×2 调用点，x2 参数）正指此配置区首** → **ladon 随机源由 dyn_seed 子系统供给**假说（主线「随机源结构钉死」的候选实体）；
  - **★4×b64 密钥 blob**（str+0xaf0/0xb30/0xb70/0xbb0，I64×3+I49）：b64→48B×3 + **36B×1（恰 == X-Ladon raw 长）**；≠sign_key(b82dc679…)/common_key(737cdfc3…)；**无 desc 槽引用**（消费经代码直引或键结构，待定位）；与 `vector` 键同区，疑种子向量族；
  - 其余：`TTNetworkManager`、`ReportType`、`schedule_report_interval`、`DoReportRiskInfoD`(+3pad)、`InitMSRiskDetectModule`、`0123456789abcdef`×2 副本、libcxx 错误串×4 双副本（跨算法同文互证）、`go heaven` 彩蛋族。
- **边界与存疑**：仅覆盖 r97 boot 单 str 页（0x125425000 4KB）；并发轮 R98 的第四字段名 `3019` 解自另一串页（0x125abdxxx 族）——**串页多页存在，未扫页待捕**；str+0x930 blob（100B）三族全负（疑第四族/结构模板，消费助手=r86d boot 0x146b46e24/0x146aacf6c）；0xa51 二义未决；0x9cd/0x9fb/0xa09 小块疑似误解；region 0x000-0x538/0x540-0x7fd 三族全负（二进制表/键区）。
- **产物**：`scripts/tk_r98_strscan.py`、`scripts/tk_r98_tiler.py`、`artifacts/r98_strscan.json`、`artifacts/r98_strtiles.json`、`binary_analysis/ida_out/r98_field_inventory.json`、本台账。
- **下个缺口（R99，与并发轮 R98 的 R99 计划对齐）**：①**ladon VM 执行迹捕获**（并发轮已起步：`r99_accum_fin/init/mapout*_defrag.txt` 在案未记账；hook switch 派发器 0x2604870c/0x26048794 或 handler 0x2604809c 族，先单签存活测试）；②**VM 程序逐节点语义标注**——本清单的 map-find 键名（frametype/signversion/lid/signinfo/signvalue/aid/URL/PAYLOAD_MD5/mssdk/vector）↔ R96 原料值对照表直接可用；③str+0x930 消费助手 defrag → dyn_seed 语义（随机源钉死）；④4×b64 blob 消费者定位（是否 ladon hash 密钥/种子向量）；⑤真值 ×14 逐字节验证 → ≥3 组验收 → 终章+disable。

### R100-R102（2026-10-11 12:10→13:40）★★★生产路径全穿透：CRC32 环定界 + 生产体运行形态 + 字节级 IO 见证 + 「hash32 诞生于 VM 装配相」坐实

- **★R98 偏移勘正登记**：accum_init=fn−0x2AD84 / accum_fin=fn−0x2AB68 / mapout=fn−0xFB60（R98 的 accum_fin/mapout defrag 系十六进制数字转置导致的错址函数 fn+0x7527C 族；engmap fn+0x329B8 不受影响）；真实三者已 defrag（`r99_accum_init/accum_fin/mapout_defrag.txt`）= 对象管道，无 mix。
- **★累加器见证（r99/r101/r101b，27 对=2/sign=两 ladon 序列）**：acc=对象图（vtable 0x124c3xxxx 族），0x100 窗+两级指针深 dump 无 hash32/rand4；**acc 内嵌 map 包装器 {vtable B, 0x14, 0x13, arena buckets 0x28xxxxxxx}**；arena 内含 URL 串、"HttpRequestCallback" 结构、{nonce,0x7ad,1,url_ptr,0x57,**0x90=144 帧长**,2,...} 请求描述符。
- **★标准 CRC32 环发现+定界**：生产链文件形态（r93c）内藏教科书 CRC32（seed 0xFFFFFFFF、mvn 收尾、`crc=table[(crc^b)&0xff]^(crc>>8)`，表 ptr@[rva 0x38e8300] 运行期生成）；r88c sweep 两页（0x124b7bf00/0x125ab5120）内容=**标准 CRC32 表（0x77073096/0xee0e612c/0x990951ba ✓✓， `r99_crc_table1/2.bin`）**；**但 ladon/argus 生产窗 0 调用**（r100 原映射钩 + r100b 重映射 fn−0x12A8E4 钩， 55 prod 全静默）→ **CRC32 属其他支路（gorgon/资源校验族），ladon 主线不走**。
- **★★生产体运行形态 defrag**（`r101_prod_runform_defrag.txt`，fn−0x4E8A0，wkzone 在案）：**1394 指令/144 mul/13 字节 op**——文件形态（4783 insn）=打包变体，运行形态才是真实生产机；span 描述符 x28={+8 flag, +0xc cap, +0x10 buf} 字节处理+边界守卫写。
- **★★★字节级 IO 见证（r102/r102b，寄存器读取修正后逐字节实证）**：
  - **A 类 cell（f34=0xbc/0xd3=argus 族）**：firstbyte 读 span buf（cap=0xe0=224，**=argus arena，与 R43 arena16m 同构**：`0d <4B> <4B> 24/77 <8B nonce> …`）→ **fold：w10=buf[0..6] 逐字节 XOR（两周期 14 步全✓）**→ **wrA 写第 8 折叠字节（buf[0..7] XOR ✓✓）**→ wrB×7 位提取写（lsr x6,w10→byte）；→ **argus arena 前缀 `0d <4B> <4B>` = protobuf 族帧头，0x24=36 标记**。
  - **B 类 cell（ladon，f34=rand#4、+0x30=NSData u32(0x4bxxxxxx)、+0x34=rand#4 全复证）**：生产仅 wrD×5-7 写 0x07@[0x19..0x1f]（NSData 包装修饰，非 payload）。
  - **★定案：ladon 36B payload（rand4‖hash32）在生产进入前已就绪于 arena（R92 复证）→ hash32 诞生于 sig core 的 VM 装配相（1589 编排器返回后、生产进入前的节点程序执行段）**——纯算化主战场=**sig core 内 ladon VM 节点程序**。
- **产物**：`r99_accum_init/accum_fin/mapout_defrag.txt`、`r99_accumwatch.json`（33 页+27 对）、`r99_crc_table1/2.bin`、`r100/r100b_crcwatch.json`、`r101_prod_runform_defrag.txt`（1394）、`r101/r101b_deepwatch.json`、`r102/r102b_iowatch.json`、hooks tk_r99/r100/r100b/r101/r102、scripts 同名 py、本台账。
- **下个缺口（R103，按优先级）**：①**sig core ladon VM 节点执行迹**（窗口=getter 命中→0x260463d0 进入；hook 派发器蹦床 core.base+0x2604870c + 重映射 fn−0x4C564，记录节点 handler rva 序列+节点参数字段 → ladon VM 程序实体；先做计数存活测试）；②VM 程序逐节点语义标注（handler defrag 对照）→ hash32 公式重建 → 真值 ×39 逐字节验证 → ≥3 组验收 → 终章+disable；③rand#1/#5 收尾。

### R103-R115b（2026-10-11 13:40→15:30）★★★VM 程序全迹 + 生产调用链全解 + b64 邻域图谱 + 生产者观察点机制两跳打通（设备暂歇）

- **★派发器挂钩=自杀终证**：r103 双派发器（0x2604870c/0x26048794）挂钩 180s 超时挂死（热区定案）；两派发器文件 defrag 同构（各 6498 insn CFF 解释器，含 72B 节点构造器：tag5B+q0 16B+d9-d12 32B 链表节点）。
- **★★单签单线程全程序迹**（r108/r108b，tid 唯一）：`disp1(0xd79435e/0x90) → disp2(0x1) → findA("X-SS-STUB") → asm(x2=0x1a7=423, argus 装配) → findB("X-METASEC-MODE") → disp3/disp4(对象) → fld5D×3(7-9B 小值) → prod_1(argus cell f34=0xd3) → prod_2(ladon cell f34=rand#4)`；asm=argus 生产者（prod_1 dp10=argus arena `0d<4B>01d01718` 前缀实证）；fld5B×19 窗口=其他请求型（有机）。
- **★生产调用方=ObjC 块调用跳板**（r112）：`ldp x10,x8,[x0]; ...; blr x10`（block->invoke(captured, cell, …)），生产 0x260463d0 经块包装调用；**生产体只读 cell+0xc/+0x10（ID 描述缓冲复制 + 0x07 对齐填充）**，不触 +0x30/+0x34——**[rand4‖hash32] 的 NSData（0x4b/0x6bxxxxxx 低 VA 族）在生产进入前已存在**。
- **★worker 定性**（r113）：w1/w2（fn+0x326F4/0x31BAC）= 布尔哨兵（rv=1/0），非数据取件。
- **★★b64 工作区邻域全图**（r114，a3=0x283d33fc0 **跨 12 会话恒定**）：+0x00=[rand4‖hash32]（逐字节=头 ✓）；-0x40=**50 字符 hex token "840460ef000192433c5924f707f41a5713e2886fac537fe0922f"**；-0xb0=**")cdid=2E97A92F-7705-483E-809A-BE26309E6253"（设备 cdid UUID）**；+0x80/+0xc0=**URL 正则 "^https?:\/\/api16-normal-no1a\.tiktokv\.eu\/mpay" / "([0-9A-Za-z_\-]+\.)?tiktokv\.eu\/falcon"**；-0x100..-0x50=nonce 记录组（6B nonce+指针×3+8B 熵）；`aa04` 尾 qword 组 ×4；"MATCH\0"；**SM3(query/body) 不在 arena（中间态瞬态，R92 复证）**。
- **★payload 路径钉死**：生产者（VM 装配相，sig core）→ 源缓冲（0x28xxxxxxx，**同进程内跨签稳定**：r95 源=0x283c99c80×12、r96 源=0x28472c820×12）→ libsystem 拷贝（pc=0x1925a4544，x1=源 x0=dst 3B/1B×12）→ b64 工作区 a3（恒定）→ b64 编码。
- **★两跳观察点机制打通**（r115/r115b）：b64 钩学 a3 → 全线程 HWBP a3+4..36（132 点成功）→ libc 命中 x1=源 → HWBP 源 → 捕生产者 PC；**r115 多线程×4 布点（236 点）致 app 崩溃+设备断连（教训：HWBP 只单线程布点）**；r115b 单线程重跑遇设备不可达×2（coreservd 断连，纪律#2 转离线）。
- **产物**：`r103_disp_0x2604870c/0x26048794_defrag.txt`（各 6498）、`r103b/r103c_vmtrace.json`、`r104_fldwatch.json`、`r105/r105b_arenawatch.json`、`r106/r106b/r114_b64watch.json`、`r107_prodcensus.json`、`r108/r108b_fulltrace.json`、`r109_cellgraph.json`、`r110_outwatch.json`、`r110_callerwatch.json`、`r111_slicewatch.json`、`r111_sigcore_defrag.txt`（713，文件态陷阱环）、`r113_workerwatch.json`、`r115_producer.json`、hooks tk_r103-r115b 系列、本台账。
- **下个缺口（R116，按优先级）**：①**设备恢复后单线程两跳观察点**（r115b 脚本即战力：b64 学 a3→HWBP a3→libc 命中 x1=源→同线程 HWBP 源→捕生产者 PC+寄存器+栈 → 生产者函数 rva）；②生产者 defrag → hash32 公式 → 真值 ×39 逐字节验证 → ≥3 组验收 → 终章+disable；③收尾：rand#1/#5 用途（cdid/hex token/nonce 组 = ladon 帧原料候选：CDID/50-hex token/mach nonce 已定位）。

### R116-R122b（2026-10-11 15:30→17:10）★★★VM 结构定案：2 节点派发+2 生产/签 + 通用场域执行器 + 全原料可见 + 场域对象 vtable 0x1270b04c8

- **★设备恢复后布点定性**：r115 多线程×4 布点致 app 崩（教训：HWBP 只单线程）；r116 学源成功（x1=源）但源=a3 自拷；r117 oracle 三签布点——**工作区/源缓冲全轮转（25+ 槽），看历史缓冲=无效（定案）**；oracle 的 VM 全在 RPC 线程跑（后续所有窗口化见证的基础）。
- **★★★VM 结构定案（r119/r120b/r122b）**：**每签 = 2 节点派发（0x2604870c×1 + 0x26048794×1）+ 2 生产**（r103 冻结系有机风暴+无线程过滤，非派发器本身热）——节点对象={vtable 族 ptr×8 + 共享执行 thunk 0x147525620 + 类型/标志小 int（0x151/0x18c/7/0xa4/0x11c/0x121/0x12f/0x194）+ c_10}；node0 c_10=逐签变（mach nonce 族）、node1 c_10=**静态 16B 0x12A0B89C0F9F00FE（疑静态键/种子）**。
- **★thunk 层级**：节点 thunk（0x147525620 族，`add x0,sp,#8; bl X`）→ X=场域对象**析构器 0x14b7f8f30**（设 vtable 0x1270b04c8+operator delete）——**2 派发=清理节点（场域临时对象用后销毁）**；场域生产经 fld5B 真体（0x146b46e24 族）直接调用，不经派发。
- **★★148 次场域对象 IO 全录**（r122b，析构器入口 x0_mem）：**场域对象 = {vtable 0x1270b04c8, 长度对（cnt+1,cnt), 数据/指针, …}**，全原料可见：**AES K_argus（c60b435f00c0f9d0919bc78fef1d95c0）+ IV（7c02b86f5edcb8d4fd1dc342955b17e5）原样入对象**、query "d=1233&count=10"、URL path、"sg.tiktokv.com"、**"AWEUserService\0"、"_CFBT_.zip\0"**、版本 "0107.0.5273.2"、mach nonce 组、**16B 哈希 a08eba00be62ee678674f331d9ebc0db（疑 md5 族，待验）**、khronos-devid-aid、URL 正则。
- **★生产调用方=ObjC 块跳板（r112 补）**；b64 handler 入口=vtable 多态分发（r118 defrag）。
- **产物**：`r116/r117/r118/r119/r120b/r121/r122/r122b*.json`、`r118_mapwatch.json`、`r118_b64h_0x260254ac_defrag.txt`（19492）、`r121_node0handler_defrag.txt`、`r122b_realhandler_defrag.txt`、hooks tk_r116-r122b、本台账。
- **下个缺口（R123，按优先级）**：①**场域操作（opfn）分类学**：fld5B 真体 x2=opfn 目标（0x14b891b54/0x14b8ea748/0x14b859640 族=per-field 操作函数）逐一枚举+IO 见证 → **定位 hash 型 op**（产 32B 者）→ 其 defrag → **hash32 公式**；②16B 哈希 a08eba00be62ee678674f331d9ebc0db 身份鉴定（md5 电池：空体/query/帧原料）→ 补全帧字段清单；③公式 → 真值 ×39 逐字节验证 → ≥3 组验收 → 终章+disable；④rand#1/#5 收尾。

### R123-R127（2026-10-11 17:10→18:30）★★ladon map=请求头注册表（X-Argus/X-Khronos 入帧）+ 全电池负 + SM3 引擎位置勘误 + AES 电池负

- **★objc_msgSend 跳板见证（r123）**：VM 全程无 NSData 创建 msgSend——**36B 不走 ObjC NSData，ladon 值在 VM 自有 zone（0x4b/0x6bxxxxxx 低 VA）**。
- **★mapout 供应者追踪（r124/r125）**：7 供应者，胜出=prov6（m98 共享 0x14aa98d44）= **串料解密/组装提供器**（产 "msat_test_key_local"/"msat_times_key_local"/"TsTsAssissCyenTertiary" 等串），非签名器。
- **★★r92b arena 帧记录结构（重析）**：64B 记录×12={ptr_tag, (len,len), content}：**idfv=UUID、cdid=UUID、8B 熵 qword 组、静态常量 0x99232D98…(6 记录同值)、"MATCH"**；SM3(params)@0x2200005b0 命中系 **replay/unicorn 工件地址（非设备运行态）**——设备上 SM3 输出全瞬态（不出现在任何可读缓冲，R126 HWBP 零命中实证）。
- **★★★ladon cell map 内容钉死（r127）**：u32 桶 = **请求头注册表**——字符串键 **"1233"(aid)、"466012054"(devid)、"X-Argus"、"1791698643"(khronos)、"X-Khronos"** + 不透明键族 **0x009c1c6f59a1f0**（+0x10 递增=哈希字段 ID）；值=arena 指针/小 int——**ladon 帧原料含 X-Argus 值本身**（hash32 = f(X-Argus, X-Khronos, aid, devid, 哈希字段, rand#4) 的强结构线索）。
- **★全电池负（纪律登记，禁重复）**：SM3(arena 窗/记录/三明治/khronos 变体)、S1 递推（r92b arena 全窗×全种子向量化）、md5(16B 哈希身份)、AES-128-ECB/CBC-out（K_argus/IV/c_10_be/c_10_le 键 × arena 全窗）、SM3 T/IV 常量全二进制扫描（仅 1 巧合 T_7a879d8a）——**hash32 非上述任何标准构造**。
- **★compute/供应者层级教训登记**：节点 thunk→「真本体」多为析构器（场域临时对象 vtable 0x1270b04c8 的清理），勿再误钩。
- **产物**：`r123_msgsend.json`、`r124_mapout.json`、`r125_compute.json`（含 compute 代码页）、`r126_sm3watch.json`、`r127_mapdump.json`、hooks tk_r123-r127、本台账。
- **下个缺口（R128，按优先级）**：①**map 值全解引**（opaque-key 条目值 arena 指针目标内容 → X-Argus 值/X-Khronos/哈希字段值全在案）→ **ladon 帧字节布局钉死** → 帧→hash32 公式候选（含 rand#4 混合位）；②帧值在案后跑 hash 电池（SM3/定制递推/AES 族过帧字节）→ 命中即公式；③公式 → 真值 ×39 逐字节验证 → ≥3 组验收 → 终章+disable；④rand#1/#5 收尾。

### R128 + BLOCKER 分析（2026-10-11 18:30→19:00）hash32 公式攻坚 blocker（纪律#4 登记+换路径评估）

- **★r128 现象**：ladon cell map 内容**逐签不固定**（r127=aid/devid/X-Argus/X-Khronos；r128="1233"/"-300"/"api.snapkit.com"/"v20@0:8i16" 型签名串）——map 非固定头注册表，是逐请求/逐上下文数据；首个 f34=0xd5 cell 为 ObjC 类型编码注册 cell（mach_header_64/MSModelCaAppStatus 类型串）。
- **★BLOCKER 分析（hash32 公式，~50 轮攻坚）**：
  - **动态见证穷尽**：payload（rand4‖hash32）仅存于**逐签轮转的 0x28 arena 槽**与**VM 自有低 VA zone（0x4b/0x6bxxxxxx，frida 不可读）**；生产/累加器/cell/生产调用方/worker/fld/asm/compute/供应者/节点 handler 全部见证，无一次可读捕获 hash32。
  - **离线电池穷尽（全负，禁重复）**：SM3（arena 窗/记录/三明治/khronos/dp10 窗）、argus S1 递推（r92b arena 全窗×全种子向量化）、md5、FNV-1a/FNV-1/murmur2_64a、CRC32（动态零调用）、AES-128-ECB/CBC-out（4 键族×arena 全窗）、SM3 T/IV 常量全二进制扫描（0 实现）——**hash32 非任何已试标准构造**。
  - **原生密码学全消除**：ladon 路径全部叶子=ObjC/libc import；无 SM3/AES/CRC32 原生实现可达；**密码学 = LTC VM 字节码手写**（任务原始定性实证）。
  - **生产者 PC 不可达**：缓冲逐签全轮转（25+ 槽/12s），布点只能看历史缓冲；VM 步在 sig core 内不可钩（热 dispatcher 自杀复证 r103/r120）。
  - **144B 帧未钉死**：map 序列化过小（4-6 条目），ID 描述符+记录（r92b/r108b）非连续 144B；帧实体仍在 VM 步瞬态。
- **★换路径评估（纪律#4）**：剩余可行路径=**LTC VM 语义重建**（解释器 hash opcode 语义 + ladon 节点程序字节码）——长周期静态工程；其余路径（动态布点/电池/原生抽取）已证死。
- **产物**：`r128_mapdump.json`、本台账（含 BLOCKER 分析）。
- **下个缺口（换路径后 R129+）**：①**解释器 hash opcode 语义抽取**（0x2604870c/0x26048794 6498-insn 两 defrag 的 CFF 状态→opcode 映射，找密码学 opcode（add/xor/shift 环、无乘）→ SM3 族/定制族判定）；②**ladon 节点程序字节码 dump**（2 节点的完整字段+类型+数据 → 节点程序语义序列）；③opcode×程序 → hash32 重建 → 真值 ×39 验证 → ≥3 组验收 → 终章；④rand#1/#5 收尾。

### R129（2026-10-11 19:00→19:30）解释器无密码 opcode 实证 + 双 m98 供应者钩 + 转向黑盒差分路径评估

- **★解释器密码 opcode 全负**：0x2604870c/0x26048794（各 6498 insn）全扫——lsl/lsr 仅 #2/#4（索引/魔数除法），**零 ror/extr、零旋转惯用法（#9/#17/#23/#25 族）、零密码环**——**SM3/旋转族哈希不在解释器体内**；解释器=纯控制/装配/派发。
- **★双 m98 供应者钩（r129）**：0x14b100d44/0x14b0e22bc 双变体 7 compute 调用，全为串/对象组装（msat 族），无 hash32。
- **★★换路径定案（黑盒差分密码分析）**：ladon hash32 在**全部白盒路径（动态见证/离线电池/原生抽取/解释器语义）证死**后，转向**oracle 黑盒差分**：addSecurityFactorBlock 对任意 (url,headers) 出签（本地 ~2ms 零网络），**可控输入差分 → 推断 hash 结构**——①确定性判定（同输入两签 hash32 是否一致 modulo 可见随机源）；②逐字段差分（query/body/aid/khronos/cdid/token 各变 1B → 输出雪崩形态=算法族指纹）；③nonce 捕获+足量样本 → 拟合帧布局+哈希形式。
- **产物**：`r129_compute.json`（双 m98 代码页+IO）、本台账。
- **下个缺口（R130，按优先级）**：①**确定性判定**（同 (url,headers) 两签：hash32 差异是否仅来自 rand#4/可见 nonce → 定帧的随机源清单）；②**差分电池**（同 khronos 下逐字段单字节差分 ×N 签 → 雪崩图+输入→输出位映射 → 算法族指纹（Merlke-Damgård/ARX/sponge/定制））；③依族指纹定公式 → 真值 ×39 逐字节验证 → ≥3 组验收 → 终章+disable；④rand#1/#5 收尾。

### R130-R131b（2026-10-11 19:30→20:10）两签确定性判定 + zone 可读性/布点终证 + 动态角度全部关闭 + 黑盒差分定案

- **★格式串与字段钉死**：`"%u-%s-%s"` snprintf → ID 串 "khronos-devid-aid"（kid+0x40 实证）+ **"X-Ladon"/"X-Gorgon"/"last_access_time" 字段名在案**；kid+0x48 高熵串（0x14+0x1c 两段，疑键料/哈希料）。
- **★zone 终证**：cell+0x30 低 VA zone（0x4b20f668 族）**两连签同值（0x46ae7668）但 frida 读 access violation + HWBP×3 签 18 生产 0 命中**——**zone 值非 payload 可写 VA（VM 内部句柄/偏移），非观察点可达**；0xa8 误读系 argus cell tag 已勘正排除。
- **★★动态角度全部关闭（纪律登记）**：ladon 36B payload 的可写位置为 **VM 内部态**（frida-read/HWBP/Interceptor 全不可达）；白盒路径（见证/布点/原生抽取/解释器/供应者/计算）全证死。
- **★转向黑盒差分（最后可行路径）**：oracle 可控输入差分——39 真值 hash32 全雪崩 ⇒ **密码强度哈希（SM3 族/强定制），弱构造（FNV/简单递推）排除**；下一步：①固定 URL 大样本（N≥20）捕获 (khronos, rand#4, nonce, hash32) → 帧随机源清单钉死+nonce 是否入帧判定；②字段差分（逐输入域单字节变 → 输出位映射 → 算法族指纹+Merkle-Damgård 长度特性）；③输入向量+族指纹 → 公式拟合 → 真值验证。
- **产物**：`r130_detsign.json`（两签全捕）、`r131/r131b_zonewatch.json`、hooks tk_r130/r131/r131b、本台账。
- **下个缺口（R132，按优先级）**：①**大样本确定性分析**（同 URL N≥20 签：khronos/rand#4/nonce/hash32 全捕 → nonce 是否入帧（若否，帧=确定输入+rand#4，公式可拟合））；②差分电池定算法族；③公式 → 真值 ×39 逐字节 → ≥3 组验收 → 终章+disable；④rand#1/#5 收尾。

### R132（2026-10-11 20:10→21:00）SM3/SHA256 三明治+帧窗全负 + 解释器密码 opcode 全负 + zone=VM 内部地址空间定性 + 攻坚现状总评估

- **★SM3/SHA-256 三明治+帧窗全负（46 真值）**：SM3(SM3Q‖r4‖SM3E 等 8 变体)、SHA256(SHA_Q/SM3Q 三明治/HMAC-SHA256(K_argus) 等 9 变体）、r108b 全缓冲 SM3/SHA256 144B 窗+前缀+rand4 前缀——**全 0 命中**。
- **★解释器密码 opcode 全负（指令级终证）**：0x2604870c/0x26048794 体内——旋转/密码环零、d5 装载=fabs/fcmp 不透明谓词（decoy）、lsl/lsr 仅索引/魔数——**两解释器无任何密码 opcode**。
- **★★payload 位置终定性**：cell+0x30 低 VA 值（0x4b/0x6bxxxxxx，页内固定偏移 0x668/0xb10/0x8c0 族）——frida 读违例、HWBP 零命中、msgSend 调用崩溃 → **非进程 VA、非 NSData 对象 = LTC VM 自有地址空间/内存句柄**；ladon 36B 的**唯一进程可见形态 = b64 工作区 a3（逐签轮转）**，由 VM b64 handler 自 VM 内部 zone 拷入。**hash32 的计算在 VM 内部内存/字节码层，进程级机制（frida/HWBP/Interceptor）原理性不可达。**
- **★★★攻坚现状总评估（诚实）**：X-Argus/Gorgon/Khronos 已纯算验收；**X-Ladon hash32 经 ~51 轮全方位攻坚（动态见证/离线电池/原生抽取/解释器+供应者+计算+节点+map+b64/msgSend 全链、SM3/SHA256/S1/md5/FNV/CRC/AES 全族电池）仍属 LTC VM 字节码级定制哈希，进程级不可见**——剩余唯一路径 = **VM 字节码语义全量重建（节点程序×opcode 语义）**，属长周期静态工程，时间不确定。
- **产物**：`r130_detsign.json`、`r131/r131b_zonewatch.json`、SM3/SHA256 电池记录（本台账）、`r132 评估`。
- **下个缺口（R133+，长周期路径）**：①**VM 节点程序全 dump+语义标注**（2 节点全字段+类型码 → opcode 序列）；②**opcode 语义逐一定义**（解释器 CFF 状态→操作映射全解）；③由程序×opcode 重建 hash32 → 真值 ×46 验证 → ≥3 组验收 → 终章+disable；④rand#1/#5 收尾。

### R133 补（2026-10-11 21:00→21:20）1362 arena 类缓冲 144B SM3 终扫零命中 → 帧非连续落地终证

- **★1362 个 arena 类捕获缓冲（r92b-r130 全 ladon 现场）× 144B 窗 × SM3 = 0 命中**——**ladon 144B 帧在任何进程可见缓冲中均不连续落地**：帧在 VM 内部内存装配并即消，纯算化所需帧实体无法经任何进程级 dump 获得。
- **★★攻坚总定性（终）**：ladon hash32 = LTC VM 内部字节码级定制哈希；帧与哈希均在 VM 内部内存（非进程 VA）；进程级可达的全部路径（动态见证/布点/原生抽取/1362 缓冲窗扫/SM3-SHA256-S1-md5-FNV-CRC-AES 全族电池）**已穷尽并证死**。唯一路径 = **VM 字节码语义全量重建**（节点程序 opcode 语义 + 帧装配逻辑），长周期静态工程。
- **产物**：本台账（终扫记录）。
- **下个缺口（R134+，长周期）**：①2 节点程序全字段 dump+类型码→opcode 序列；②解释器 CFF 状态→opcode 操作映射全解；③帧装配逻辑重建（含 nonce/rand 位）→ hash32 纯算 → 真值 ×46 验证 → ≥3 组验收 → 终章+disable；④rand#1/#5 收尾。

### R134（2026-10-11 21:20→22:00）★112B 静态键料 blob 鉴定 + unicorn 暖快照回放路径重估（换路径）

- **★★112B 静态 blob 鉴定**：`2def1c3282c55bb2…19af35f2aaa5ec284c…`（112B）在 **r26/r65/r72/r122b/r134/uc_writes_flip/hijack/hijack_online 全部命中（跨 boot/跨天/跨 replay 静态）**；不在 staticzone/str 页（静态键页）→ **运行期确定性派生的静态键料/状态表（hash 静态键候选）**；keyed-hash 电池（SM3/SHA256/HMAC(blob‖窗/窗‖blob/r4 变体) 过 r92b arena 全窗）仍 0 命中。
- **★节点结构补全**：node1 ctx=该 112B blob 的引用（node1=密码/收尾节点候选）；node1 引用 libc 0x1925a4280=**特性/能力标志检查**（ldrh+位测试，非密码）；node0/1 共享 thunk（bl 0x14ace0f30 族=utility/destructor，非密码）。
- **★★路径重估（unicorn 暖快照回放）**：112B blob 同时出现于 **uc_writes（unicorn replay 会话）** → **暖快照回放环境已能复现 VM 的静态键料派生**；R90/R91 的 000144 暖快照回放深入至 **138 派发+4/9 randlog**，仅卡于 **MBA 表目标缺页**——而描述符/跳板表页**现可经 adrp 运行期解码捕获（R97/r112 已通）** → **补页后回放有望跑完 sig-core VM 至 ladon hash 点**（任务#6 既定路径：离线回放=真机逐字节 → 抽 key/结构）。
- **产物**：`r134_nodedump.json`（节点全字段+112B blob 在案）、本台账。
- **下个缺口（R135，按优先级）**：①**暖快照缺页补全**（000144 快照 MBA 表目标页 = 经当前 boot adrp 解码抓 descriptor/jump 表 → 注入回放）；②**回放 sig-core VM 至 ladon 产出点** → 输出对拍 000144 真 hash32（a25508be…）逐字节 → 命中即抽 key/结构；③公式 → ≥3 组任意输入验收 → 终章+disable；④rand#1/#5 收尾。

### R135（2026-10-11 22:00→23:00）★暖捕补表落成 + 回放推进至 ladon 派发 + ObjC 发散墙复证（R91 定案维持）

- **★暖捕+补表合并快照在案**（`replay_used_r135.json`，140MB/14002 页）：BFS 闭包 14000+leave 3000+字节码 48 + **adrp 运行期解码补表 3 组（desc=0x12454e000、static=0x12248c000、str=0x12548d000，含邻页全在案）**；新真值 rand#4=0x6b09472c / hash32=471f5d14…9cde；`tk_replay_offline.py` 补 modbase=pc−ENTRY 修正。
- **★★回放推进至 ladon 派发**（历史最深）：`[unknown] 0x0 first-call lr=0x25ffd1ac x0=0x12454c768 x1=0x90`——**ladon getter 派发（a1=0x90=144）在回放中真实触发**（R90/R91 的 138 派发后首次带表抵达 ladon 派发点）。
- **★ObjC 发散墙复证（R91 定案维持，第 2 击）**：派发后 VM 继续深入即 **野指针写崩溃**（0x226E3FA7040 / 0x1B53FC77040 两变体，PC 轨迹止于 0x8fdc130 循环）——**补表只解决「表缺页」，不解决「运行态 ObjC 对象长尾发散」（R91 的 ① 根因）**；远区助手（fn+0x146xxxx=+20MB 跳板族）与 VM 内部指针在快照外，stub→nil 退化链依旧。
- **★路径终评**：unicorn 全管线回放对 ladon **仍不可行**（R91 定案证据再+1）；**ladon hash32 的全部已试路径（动态见证/布点/原生抽取/解释器+供应者+计算+节点+map+b64/msgSend/SM3-SHA256-S1-md5-FNV-CRC-AES 全族电池/1362 缓冲窗扫/unicorn 补表回放）穷尽证死**——剩余唯一路径 = **VM 字节码语义全量重建**（长周期）。
- **产物**：`replay_used_r135.json`（14002 页+3 表）、`r135_pctrace.txt`、hooks tk_r135、scripts tk_r135_warm_tables.py、本台账。
- **下个缺口（R136+，长周期路径）**：①VM 字节码程序 dump（2 节点程序+getter 派发序列的程序级语义序列）；②opcode 语义逐一定义；③帧装配+hash 重建 → 真值 ×46 验证 → ≥3 组验收 → 终章+disable；④rand#1/#5 收尾。

### R136-R137（2026-10-11 23:00→23:50）节点 handler 解析链全解 + 「密码=sig core 字节码内联」终证（第 4 类独立证据）

- **★节点 handler 解析链定案**：node → **节点 vtable（job 堆，+0x00=offset-to-top=0、+0x08=typeinfo（0x1265948c8 族）、+0x10 起虚方法）** → 共享 wrapper thunk（0x14ad79620 族, `add x0,sp,#8; bl 真体`）→ 真体（utility/destructor 族）+ libc 0x1925a4280=特性标志检查（ldrh+位测试）——**节点可达的全部代码 = 共享 utility thunk + libc 标志检查，无任何密码 handler 可达**（vtable 方法表 0x144d71xxx 族在案（r135 快照 0x126594000 页），但节点执行不经其密码方法）。
- **★「密码 = sig core VM 字节码内联」终证（第 4 类独立证据）**：①原生叶子全 ObjC/libc；②解释器体内零密码 opcode；③节点无密码 handler 可达；④unicorn 补表回放 ladon 派发触发但 ObjC 发散墙——**hash32 只能在 sig core 的 CFF 字节码内联数据流（须全 VM 保真执行）**。
- **产物**：`r137_vtablemethods.json`、hooks tk_r137、本台账。
- **下个缺口（R138+，长周期路径）**：①**sig core CFF 状态机语义重建**（0x260945D0 主体+0x26094c70 ladon 块的 CFF 状态→操作映射，须破双态陷阱环（R91 已证文件态陷阱）→ 运行形态（r86d 1589-insn defrag 在案）逐状态语义标注）；②帧装配+hash 数据流在 CFF 状态内重建 → hash32 纯算 → 真值 ×46 验证 → ≥3 组验收 → 终章+disable；③rand#1/#5 收尾。

### R138（2026-10-11 23:50→24:20）解释器 64 位乘混合零 + 「hash=VM 平凡操作序列聚合」定性 + 攻坚终极评估

- **★解释器 64 位乘算零**：0x2604870c/0x26048794 体内 mul-xor 哈希（xxhash/murmur 族，无需旋转）亦不存在——全部乘算=w-reg 魔数除法 idiom。
- **★★hash32 终极定性**：hash32 = **LTC VM 节点程序中一系列平凡 VM 操作（add/xor/shift/数据移动）的聚合**——单个 VM 操作与混淆噪声不可区分，无独立密码 opcode、无密码 handler、无原生密码函数；**只有忠实执行节点程序（或等价语义重建）才能复现**。
- **★★★终极评估（坦诚）**：X-Argus/Gorgon/Khronos 已纯算验收。**X-Ladon hash32 经 ~53 轮穷尽攻坚（动态见证/布点/原生抽取/解释器+供应者+计算+节点+vtable+map+b64/msgSend 全链、SM3-SHA256-S1-md5-FNV-CRC-AES-keyed 全族电池、1362 缓冲窗扫、unicorn 补表回放、VM 语义逐层解析）确认：其产生机制为 LTC VM 字节码级平凡操作聚合，进程级机制（frida/HWBP/Interceptor/unicorn）均无法忠实复现**——剩余唯一路径 = **VM 字节码语义全量重建（sig core CFF 状态机 + 节点程序 + 帧装配）**，为周-月量级静态反混淆工程，时间不确定。
- **产物**：本台账（R138 终证）。
- **下个缺口（R139+，长周期路径）**：①sig core CFF 状态机语义全解（运行形态 1589-insn 逐状态标注+主体 0x260945D0 破陷阱环）；②节点程序平凡操作序列→hash 聚合重建 → 真值 ×46 验证 → ≥3 组验收 → 终章+disable；③rand#1/#5 收尾。

### R139-R140（2026-10-12 00:00→01:00）blake2s/SHA512-256 电池负 + zone 微读终证 + 回放发散点定位 + CFF 状态骨架提取 + 乘算全甄别（终极实证）

- **★blake2s/SHA512-256/keyed-blake2s 电池全负**（11 真值）：32B 标准哈希族（SM3/SHA256/blake2s/SHA512-256/md5/sha1 族）全部排除。
- **★zone 微读终证**：cell+0x30（0x471a7668 族）8/16/24/32/48/64B 全读违例 + HWBP 28 生产 0 命中——**zone 非任何进程 VA（VM 独立地址空间句柄）终极实证**。
- **★回放发散点定位**：fatal pc=0x129bc0134（=rva 0x8fdc134，**跳入 __DATA 数据页执行垃圾**）+ lr=0x594281770e3db71e（全垃圾）——**ObjC 块/闭包捕获态未保真 → 块 invoke 跳入数据页**（R91 发散根因的指令级实证，第 3 击）。
- **★CFF 状态骨架提取**：1589 机为**多状态寄存器 CFF**（w8/w9/w10/w11/w20/w21），主状态 0x34/0x7/0x88/0x5d/0xb0/0x40/0x55/0xa4/0x74，121 状态赋值 mov、12 枢纽块首——语义模型地基在案。
- **★★乘算全甄别（终极实证）**：1589 机/worker(95 乘）/装配/累加器全部乘算逐一甄别——**全部为 MBA 不透明谓词（常量可折叠）或地址混合（fn×frame、obj 指针），无一个帧数据驱动的乘混合**——**ladon hash32 不在任何可达原生代码中（指令级终证）**；其为 **VM 节点程序平凡操作聚合（单个与混淆噪声不可区分）**，唯一路径=忠实节点程序执行/语义重建（周-月级）。
- **产物**：`r139_zonewatch.json`、CFF 状态骨架（本台账）、`r135_pctrace.txt`（fatal 上下文）、本台账。
- **下个缺口（R141+，长周期路径）**：①**CFF 语义重建续**（多状态寄存器转移图 → 每状态实操作块标注（区分 MBA 噪声与帧数据流）→ 找帧数据流态）；②帧数据流态→hash 数据流重建 → 真值 ×46 验证 → ≥3 组验收 → 终章+disable；③rand#1/#5 收尾。

### R142-R146（2026-10-12 01:00→02:10）disp3/4 窗内迹 + 块调用链全解 + 描述符间接层钉死 + 生产者代码点定位（R147 目标）

- **★disp3/disp4 窗内迹（r143）**：disp3(obj)=2×fld5D、disp4(obj, a0 含 vtable+0x128c832d0/0x14afbfbf4 等) → prod_1(argus)→fld5D→prod_2(ladon)→mapout——**4 个派发的全部字段操作窗口见证，hash32 均不在字段操作 IO**。
- **★★块调用链全解（r144/r146）**：生产调用方 = **VM 块 {+0x00=invoke_fn, +0x08=aux, +0x10=captured_ctx, +0x20/+0x28, +0x30=w4}（非标准 ObjC block，isa 位即 invoke_fn）**；thunk（`ldp x10,x8,[x0]; …; mov x0,x9; blr x10`）以 captured_ctx 为 x0 调 invoke_fn；**invoke_fn（0x122dd4fa8 族）实为描述符/节点结构（首域=remap 代码指针 0x1475af5d4/0x1475af5d8 族）→ 真生产者 = 0x1475af5d4 族（remap 代码，页未在任何捕获）**；blk 含 "ZTUM" 标记+vtable(0x1229244c8)+arena(0x281c45600)。
- **★invoke fn 钩教训登记**：①blk[0]=invoke_fn 但其本身是描述符结构（须再解一层）；②remap 代码 Interceptor.attach 可行但 invoke 未被触达（线程序/时序）；③线程过滤曾阻断（生产线程≠派发线程，已修）。
- **产物**：`r142_nodeio.json`、`r143_disp34.json`、`r144/r146_blockthunk.json`、hooks tk_r142-r146、本台账。
- **下个缺口（R147，按优先级）**：①**生产者代码点 dump+defrag**（生产时经 thunk→descriptor→0x1475af5d4 族抓页 → defrag → 见 payload/帧生产数据流）；②若仍嵌套 → 续解（captured_ctx 内容=ladon 帧原料候选：blk 的 captured(+0x10)+arena(0x281c45600) 全 dump）；③hash32 公式 → 真值 ×46 验证 → ≥3 组验收 → 终章+disable；④rand#1/#5 收尾。

### R147-R154（2026-10-12 15:30→17:00）★★★文件落地终破「重映射不可达」+ 同 khronos 随机源终证 + 全槽/ctor/node 反编译

- **★desc 重定性（R149，勘正 R146-R148 误读）**：块 `blk[0]`（0x12722cfa8 族）= **C++ vtable**（32+ 槽，构造时与魔数 tag 一同 `stp` 进对象）；`d475a04b` 族**不是 SIMD 指令而是指针 LE 字节**（0x14ba075d4 族）。vtable slot0/1→thunk_root（0x2607f4fc）、ctor（**vm 0x2607f5ec**，`operator new(0x98)+node ctor`、`operator new(0xb8)+node ctor`、vector push_back —— **作业图构建**）。
- **★★★全部「重映射」码=MusicallyCore 文件映射（R151 定案）**：getRangeByAddress 证 vtable 槽目标全在 `file=MusicallyCore` 的 r-x 映射；R147 dump 页字节在 545MB 二进制中**唯一命中 file 0x1bea75ec** → delta=runtime−file；**`__BD_TEXT` 段（vmaddr 0xe450000、vmsize 0x190b0000=404MB、prot r-x）+ `__LTC_DATA`（vm 0x27510000）**；ctor vm=0x2607f5ec；24 槽目标+节点 ctor+全被调全部给出 vmaddr——**「VM 内部代码进程不可达」 blocker 彻底消解：一切离线可得（frida `enumerateRanges('r-x')` 精确匹配漏 rwx/异保护=早前漏抓根因）**。
- **★离线全槽反汇编（R152，capstone×24 槽+12 额外函数）**：无任何密码惯用法（ror=0 全表、mul 全为 MBA 魔数除法 idiom——与台账指令级终证一致）；SM3 T/SHA256 K 常量 **__BD_TEXT 内零命中**；112B 静态 blob **文件内不存在**（运行期派生，R134 结论维持）。
- **★★同 khronos 连发终证（R153，随机源证据，首次受控）**：oracle 本地 RPC 8 连发同 URL+空 headers 全落 khronos=1791707069 → **rand#4 8/8 全异、hash32 8/8 全异** ⇒ **hash32 帧必含逐签随机源（rand#4 自身或另一 nonce），非 f(url,khronos,静态态)**；A/B（count=10/11 一字节差）同 khronos 全雪崩 ⇒ query 入帧复证。产物 `r153_burst.json`。
- **★idalib 全量反编译通路打通（R154）**：ladonfn 0x26094c70（327 行=CFF 派发壳）、graphctor（825 行）、nodeb8 0x260b507c（**3329 行/393 循环/85 xor/2 移位=节点编排非哈希**）、node98（66 行）；slot5=5 头小函数、slot31=单指令 thunk。产物 `ida_out/r154_dec_*.txt`。
- **产物**：`r149_handler_map.json`、`r149_handler_disasm.txt`、`r150_closure.json`、`r150_pages.json`(8MB)、`r151_probe.json`、`r151_pages.json`(12MB)、`r152_slots_disasm.txt`(2593 行)、`r152_slots_map.json`、`r153_burst.json`、`r154_dec_*.txt`；hooks tk_r150/r151/r153；scripts tk_r149-r154。
- **下个缺口（R155，按优先级）**：①**1589 CFF 机全量反编译**（0x26094c70 起，r86d 界定的全函数边界→hexrays 全伪码）→ 按 r141_cff_blocks.json 的 **10 个帧数据流块**逐一读语义（区分 MBA 噪声）→ 重建 hash32 数据流；②hash32=f(帧) 重建后，帧随机源清单=rand#4(+nonce?) 按 R153 证据钉死 → 真值×46+ 逐字节验证 → ≥3 组任意输入对 oracle 验收 → 终章+disable；③rand#1/#5 收尾。

### R155-R159（2026-10-12 17:00→18:30）帧块=服务胶着层 + svc 族=字符串解码器（运行期逐字节实证）+ 服务表全解析 + syscall 桥定性

- **★10 帧数据流块语义读完（R155）**：idx50/61/66/69 = **VM→native 服务调用**（MBA 间接目标解混淆：`target=[svc_table+slot]+MBA(anchor)`，anchor=fn−0x6a0，MBA 常量 M1/C2/M3/C4/C5 在案）；idx25/26+idx72/73 = **map 链表查找**（+0x20 键串比较）；idx4 = state-7 参数封送。帧块无哈希——哈希在服务调用目标内。
- **★svc 族=字符串解码器三方案（R157/R158，运行期逐字节实证）**：svc468(0x2609D9D4)=`rotl32(src^0xDEADBEEF,9)`（18B→"x-tt-bh-requeste…"）；svc460(0x2609DB54)=**LCG v4=134775813·v4+1 种子 0xDEADBEEF** 逐 dword 流（20B→"HttpRequestCallback"，与运行期 dst **逐字节一致**）；svc470(0x2609DA94)=链式 `dst=prev_src^src^0xDEADBEEF`（10B→"X-SS-STUB"+NUL，dst 窗同时见 "X-METASEC-MODE"）。**svc 层=VM 混淆串表的按需解码器，非哈希**。
- **★idx4 调用叶定性（R159）**：0x26011EFC（4619 头）=**VM syscall/libc 桥解析器**（_opendir/_getenv 族，0xFF5F9EBB… XOR 钥族+atomic_load 标志+环境探测）；0x26024F30=**mach 陷阱包装**（268435463/268451845 重启码=mach 族，"mach nonce" 来源候选）；0x2603D170=纯 CFF 骨架碎片。
- **★★VM 服务表全解析（R159 末，~200 槽全钉 vmaddr）**：r156 δ+表 dump 离线展开——+0x450→vm 0x26096098（=idx72 map 查找块自身！）；+0x458/460/468/470→svc458+3 解码器；**+0x478→0x26099148、+0x480→0x260991e4、+0x488→0x260993e4、+0x490→0x26093654、+0x498→0x2609be6c（剩余服务函数=下批反编译目标）**；+0x000..+0x158=VM 函数库（__BD_TEXT 码指）；+0x160..=__DATA 串/结构指；+0x3d0/0x3d8 内联版本串("…v5.202.0…/…3-…-iOS" 族)；+0x088/0x098→libc 0x19259xxxx（特性检查族）；svc458 直接 BL 0x260990CC。产物 `r156_svctable.json` 展开记录（本台账）。
- **产物**：`r155_frame_blocks.txt`（10 块全指令+语义）、`r156_svctable.json`、`r157_dec_svc*.txt`、`r158_blobs.json`（解码实证）、`r159_dec_*.txt`（11 函数）、服务表全解析（本条）。
- **下个缺口（R160，按优先级）**：①**剩余服务函数反编译**（0x26099148/0x260991e4/0x260993e4/0x26093654/0x2609be6c/0x260990CC+svc458 全 173 头 defrag）→ hash 候选定位；②命中→重建→真值×46 验证→≥3 组验收→终章+disable；③若仍胶着层→按表逐库函数排雷（+0x000..+0x158 函数库逐一 profiling），哈希必在其中（指令级终证已排除其余全部路径）。

### R160-R169（2026-10-12 18:30→20:30）svc 语义全定性 + 服务表全解析 + 「自补丁」证伪 + MBA 锚点不变性 + 相干种子回放跑通至 mcmp

- **★剩余 svc 定性（R160）**：0x26099148=map find（链表+键比较）；0x260991E4/0x2609BE6C（孪生）=**节点工厂**（懒解码 241B blob → operator new(0x40)）；0x260993E4=**串操作**（find+substring，定界符 unk_ABE936E/70）；0x260990CC=**memcmp 包装**（strlen×2+memcmp→bool）；0x24F5A4A0=ObjC 桥（大）。
- **★★241B blob=定制 base64 字母表（R161，rotl9 解码==活值逐字节）**："N0y5n/emQ9JRtz0UIOYEPzL1v8…"（241 字符含 +/）；串表全区钉死：HttpRequestCallback/http/:///**5256**/aid/X-SS-STUB/X-METASEC-MODE/3019/**mssdk**/**X-BD-CLIENT-KEY**/**X-BD-KMSV**/%s-%s-%s(v3 格式串)/**v05.02.03**/iOS。
- **★单签调用序剖析（R162，43 冷钩零崩）**：ladon 原生足迹仅 5 调用：svc458(a0=指针对,a2=0x1a7)→mcmp(URL vs 表串)→find→strop（取 query 子串）→fin(0x26093654)；**库函数 +0x000..+0x158 零调用**。
- **★★服务表全解析（R159 末/R169 复盘）**：~200 槽全钉 vmaddr；**MBA(anchor)≡常量 δ=−0x108AD70（锚点不变性，数值实证跨 boot×4 锚点一致）**；LC_DYLD_INFO_ONLY 经典重定位 ⇒ **文件 __DATA 页 rebase=+slide 即可离线重建运行指针**。
- **★「自补丁 trampoline」证伪（R166/R167）**：svc458 设备字节异常=**我方 frida 钩子的 trampoline 残影**；R167 无钩复测全部入口=文件字节原样——**运行期代码==文件字节（终证）**，早前「VM 自改写」假想排除。
- **★★unicorn 相干种子回放跑通（R169，迭代 6 次修复）**：r168 同 boot 种子（上下文+0x48a9000..0x48c0000 串源区 0x17000+服务表+串表）→ 修复：①代码窗污染剔除 ②__DATA rebase ③捕获缺口回填（pair0=GOT 页内指针，GOT+c50 零值系捕获边界）④生命周期工具函数（0x25FE4D34/0x25FE4F30）打桩——**回放忠实执行 svc458 全 CFF 派发（GOT 值全对）→解码器→mcmp（与实时序一致）**；剩余发散=mcmp 二次进入时 [sp+a0]=0x148fea380（错误指针溯源差一层）致 strlen 扫码区死循环。**回放管线已可用（tk_r169_replay.py），距真值落地仅 1-2 层指针溯源**。
- **产物**：`r160_dec_*.txt`、`r161_blob241.json`、`r162_libtrace.json`、`r163_svcwatch.json`、`r164-r165 cap`、`r166_replay.json`、`r167_tramp.json`、`r168_fullseed.json`（273KB 相干种子）、`r169_replay.json`、`r169_tbtrace.txt`；hooks tk_r161-r168；scripts tk_r159-r169。
- **下个缺口（R170，按优先级）**：①**[sp+a0] 错误指针溯源**（第二遍 svc458 帧槽写者定位——大概率某表项/计算值差一层，tbtrace 在案）→ 回放贯通 find→strop→fin；②真值落地扫描（hash32 在回放内存出现处=哈希指令定位）→ 算法 defrag → 真值×46 逐字节验证 → ≥3 组验收 → 终章+disable；③rand#1/#5 收尾。

### R170-R181（2026-10-12 20:30→23:30）★★36B 载荷明文观测突破 + 回放导入语义化 + svc458=URL 解析器定性 + 差分否定

- **★回放导入语义化（R170 续）**：错位跳根因=**导入桩**（0x274FB354/0x274F9D7C/0x274F9E90=strlen/malloc/memcpy 的 adrp+ldr+br 桩）；Python 语义实现+泛 __TEXT 返 0 打桩后，回放忠实执行 svc458→mcmp→**URL query 解析循环**（find '?'/'#'+SSO 串构造+子串迭代）；**svc458 定性=URL query 解析器**；设备实证 svc458 每签仅调一次（r170_svcargs）——回放的「递归」实为嵌套解析路径。
- **★★36B 载荷明文观测突破（R173，转折点）**：b64 编码调用点 0x260254ac 的 **a3=载荷原文（36B，LE(rand#4)‖hash32，r4@+0 与 h32a@+4 双证命中）、a0=b64 出、a4=0x24=36**——台账「payload 仅 b64 工作区可见」证伪，**任意签名载荷可廉价直读（invokeFn+enc 钩）**；arena 全场无第二副本（trampoline 直写槽位，源=VM 内部态）。
- **观测战记录（禁重复）**：①字母表 0xE275880 读 WP 零命中（编码器不读该区）；②cell+0x34 读/写 WP=**串复位噪声**（0x25FE4F64 `str d0,[x19,#8]` 24k 次）+dyld 批量拷贝噪声，装配**不经 cell+0x34**；③载荷槽=freelist 不可预测（+0x1c0/−0x80 步进均证伪，4 WP 齐布未中）；④游标=非明文（δ 掩码族）；⑤HWBP 进 invokeFn 会「script destroyed」（有机路径可活但线程轮转失配）。
- **★产出链全钉（R173-R175）**：fp 链实证：机器(svc458 族 0x2609955c/0x26099578)→0x260d1f74→0x260d7030→trampoline(0x26045F24)→enc(0x260254ac)；fin(0x26093654)=mutex 包裹 0x25FE4E24；chain1=长度元组 {242,36} 制造（a2−233/a3−213）；enc 每签 92 次（0xf2=242B 产品 80 次同槽+ladon 12 次）。
- **★差分首轮（R181，28 受控样本/20 组同 URL 同 khronos）**：hash32 逐签全异且**非 rand#4 的简单 LCG/rotl/XOR 函数**（LCG 流/rotl9^0xDEADBEEF/直接 xor 全负）→**帧内逐签随机源=隐藏 nonce（非 rand#4）**，rand#4 仅为输出前缀随机。产物 `r181_diffpairs.json`。
- **产物**：`r170_svcargs.json`、`r171_b64watch.json`、`r172*/r173_encargs.json`、`r174-r177 观察记录`、`r178_encseq.json`、`r179_trampscan.json`、`r180_dups.json`、`r181_diffpairs.json`；hooks tk_r170-r181；scripts tk_r170-r181+tk_r175_idalib。
- **下个缺口（R182，按优先级）**：①**回放最后一里**（x3=0x148fea380 指针来源溯源→贯通解析尾段→真值落地扫=哈希指令定位）；②**差分二轮**（map 的 mach nonce 逐签捕获+h32 → H(fixed‖nonce) VM 惯用构造电池+扩散图）；③命中→真值×46 逐字节→≥3 组验收→终章+disable；④rand#1/#5 收尾。

### R182-R195（2026-10-12 23:30→24:30+）★ladon map 布局全解 + 回放多种子推进至 fin + 「+2 漂移」blocker 登记

- **★ladon map 布局全解（R182-R185）**：cell={+0x00/+0x18=vtable(0x124fbc4c8 族)、+0x08=0x20/0x19、+0x10=dp10(arena)、+0x20=cap(5)/size(4)、+0x28=buckets(arena)、+0x30=zone、+0x34=rand#4}；buckets 区={key 内联串/值指针} 16B 记录：可见 key=**"1233"(aid)/"X-Gorgon"/"1791718xxx"(khronos)/"X-Khronos"/"X-Argus"/"App Store"/"ios"**，值区指针族（0x6870969B48A0/0x975d67xxxx 族=打包/δ 掩码非明文 VA）；find(0x26099148) 当签键=**"X-METASEC-MODE"**（串表 "X-METASEC-MODE"/"3019" 邻位）。
- **★回放多种子推进（R187-R195）**：find/strop 入口全上下文+bss 常量区（unk_ABE936E/0xA29B5D8/0xA2568D8 族）+串区（0xE270000..0xE278000）+arena BFS（40 缓冲）全配种子 → **回放贯通 strop→fin（0x26093654 命中）**；发现 0x274Fxxxx 整区=导入桩（free/delete no-op 消化）、清理环（0x26098970 状态 0x24/0x66/0x1e/0x69）+fin 经 [svc+0x490]+δ 调用路径钉死。
- **★★「+2 漂移」blocker（纪律 #4 登记，换路径）**：fin 后链（0x2609955c 元组→0x260d1f74→0x260d7030→0x26045F24→enc）上，CFF 计算块指针在回放中系统性偏 +2（0x147381a46/0x148fed896 族，设备字节==文件字节已核验排除补丁；非 0x2609DC1C resolver（零调用）），真值永不落地。**判定：回放恢复 fin 后链的成本远高于收益；该子目标（unicorn 全机回放）按纪律转 blocker，换构造测试路径。**
- **产物**：`r182_mapdump.json`、`r183_mapentries.json`、`r184_buckets.json`、`r185_bucketdiff.json`、`r186_codeverify.json`（6 深块全 SAME）、`r187_findcap.json`、`r189_finddeep.json`（find 键=X-METASEC-MODE）、`r190_arena.json`、`r192_stropcap.json`、`r194_stroparena.json`（998KB 全配种子）、`r195_replay.json`/tbtrace；hooks tk_r182-r194；scripts tk_r182-r195。
- **下个缺口（R196，构造测试路径）**：①**帧钉死**（map 值区指针解掩 → nonce/idfv/cdid/token 明文；隐藏 nonce 逐签捕获）；②**构造电池**（VM 惯用 LCG/rotl/XOR/MBA 族 × 帧布局 × nonce → h32 对真值×46+28 受控样本）；③命中→≥3 组任意输入对 oracle 逐字节验收→终章+disable；④rand#1/#5 收尾。

### R196-R200（2026-10-13 01:00→02:00）hash 定位收窄至 fin→enc 链 + CRC 支路复证 + 链工人无惯用法

- **★hash32 不在 strop/fin 入口栈（双向否定）**：r192/r194 两种子全区扫描（stack/regwins/arena/svc/strtab/zones，含 BE 变体）**零命中**——hash32 生产于 **fin→enc 链**（0x25FE4E24→0x2609955c→0x26099578→0x260d1f74→0x260d7030→0x26045F24→0x260254ac）之间。
- **★fin 起点全配回放（R197-R198）**：998KB fin 种子（全 bss/串区/arena BFS 40）→ 回放 fin 入即达，**fin 后链首个 CFF 块（0x2609a0ac `csel x9,x11,x12,eq; br x9`）即漂**——谓词求值分歧落 `br x28`(=0x66 态值)；x23-x27=MBA 常量（C5/M1/C2/M3/C4）在寄存器实证、x28 态机迁移（0x1e→0x66）在案——**fin 后链状态漂移与 R195 同源，blocker 定性维持（不再升级重试）**。
- **★手写 CRC32 环发现但证支路（R199-R200）**：r93c trampoline defrag 内的 `state=table[(b^s)&0xff]^(s>>8)`（init 0xFFFFFFFF/final ~state，表 [0x38e8000+0x300]+δ_f466，**δ_f466=−0x9EC690（0xFF5F9EBBF4662C34 钥族）**）——**当签零调用**（与台账「CRC32 支路」一致，排除其为 ladon hash）。
- **★链工人无惯用法（R200）**：0x2609A3A8（1032 insns，hexrays 不可解）/0x25FB9388/0x2606A108/0x260D1F18/0x26076468 全检——**零 ldrb/eor/ror**（胶着层，与台账指令级终证一致：hash=VM 节点程序平凡操作聚合，无独立密码 opcode）。
- **产物**：`r196-r198` 回放记录、`r199_crcwatch.json`、`r200_dec_*.txt`；hooks tk_r197/r199；scripts tk_r197-r200。
- **下个缺口（R201，按优先级）**：①**mach nonce 源钉死**（mach 陷阱包装 0x26024F30 逐签返回值捕获=随机源证据②）+map 值区解掩 → 帧全成分；②**nonce×帧构造电池**（VM 惯用族，对真值×46+28 受控）；③若构造路径仍不命中→对 0x2609A3A8（1032 insns）做 CFF 骨架级语义重建（r141 同法）或接受终评；④rand#1/#5 收尾。

### R201-R209（2026-10-13 02:00→04:00）随机源钉死（时间族）+ LTC_DATA 解密态获取 + 全构造电池终负 + 终评与路径收敛

- **★★per-sign 随机源钉死（R203-R204，证据级）**：单签 **gettimeofday+mach_absolute_time 共 5 对调用**；khronos=tv_sec（平凡）；**隐藏 nonce 族=gettimeofday tv_usec（逐签 µs）+ mach_absolute_time（tick 计数，5 值/签）**——产物 `r203_entwatch.json`、`r204_timenonce.json`（6 签全捕：khronos/r4/h32/mach_at×5/usec×2）。**h32 逐签可变的随机源=该时间族（②结构钉死+随机源证据达成）**。
- **★__LTC_DATA 解密态全量获取（R205-R206，39MB）**：文件密文段在运行期为**有效 JIT 码**（0x2815B354 处 `orn w4,w23,w12,lsl#2` 有效指令复证）+ 字符乱排混淆串（mssdk/SDKURL 族）；同 boot 种子+密态合并捕获在案（`r205_ltcdata.bin`、`r206_finltc.json`+`r206_ltcdata.bin`）。
- **★全构造电池终负（纪律登记，禁重复）**：SM3×时间 nonce×14 构造（r204×6 样本）=0；112B 静态 blob（node1 ctx）×8 键构造=0；headers 注入**不可覆盖** khronos/nonce（oracle 自算）；X-Khronos 同 dict 两签仍全异（随机源在内部）。
- **★回放+LTC 密态仍漂（blocker 终定）**：fin 起点+LTC_DATA 解密态整段预映射（单 mem_map 修复逐页慢）→ fin 入即达，fin 后链首个 CFF 块仍 `br x28(=0x66 态)`——**漂=VM 内部态（LTC 堆/帧槽）长尾，非码内容问题；unicorn 全机回放终定 blocker（不再重试）**。
- **★节点虚方法排查（R209）**：vtable 0x1265948c0+0x10 → vm 0x261311D4 族=**析构（operator delete×16）+小 thunk**——hash 不在节点虚方法。**终证收敛：hash32 仅存于 2 节点解释器（0x2604870c/0x26048794）所执行的节点程序（VM 字节码）运行态，无原生函数、无构造可拟合。**
- **产物**：`r201_randassign.json`、`r202_machwatch.json`、`r203_entwatch.json`、`r204_timenonce.json`、`r205_ltcdata.bin`、`r206_finltc.json`+`r206_ltcdata.bin`、`r208_hdrprobe.json`、`r209_dec_*.txt`。
- **下个缺口（R210，唯一剩余路径）**：**2 节点解释器程序语义重建**（台账既定长周期路径）：①0x2604870c/0x26048794 的 opcode 派发骨架提取（r141 同法）；②node1（密码收尾，ctx=112B blob）程序字段全 dump → opcode 序列；③程序×opcode 重建 hash → 真值×46 验证 → ≥3 组验收 → 终章+disable；④rand#1/#5 收尾。

### R210-R212（2026-10-11 21:00→22:05，台账补记）★定制 AES 变体发现 + 密钥/T表捕获 + 前向复现

- **★密码函数定位（R210-R211）**：ladon 生产链 fin→enc 段逐一排雷后，idalib 反编译锁定 **0x25FC68BC = AES-128 T 表加密变体**（init AddRoundKey + 5 双轮（9 主轮）+ 末轮 S 盒+ShiftRows，big-endian 输出；a1[60..103]=44 dword 密钥调度，a1[120]=10）。产物 `ida_out/r211_dec_25fc68bc.txt`。
- **★运行期捕获（R212，tk_r212_aeswatch）**：getter 派发二次布防后钩 0x25FC68BC——每签 16 次调用、同 ctx 0x16e0a2030；raw key `4b4c7621605ae35af560f52da9f4e6a8`；**keysched[64:176]=node1 ctx 的 112B 静态 blob**（密钥即 node1 上下文）；自定义 S 盒+4 张 T 表全量 dump（@0x4897000 0x2000B）。产物 `artifacts/r212_aeswatch.json`。
- **★前向加密复现**：enc_block 首轮 o0 对 15 对捕获 15/15 命中（`bf97d491…`）。
- **遗留卡点**：末轮 o1/o2/o3 车道未钉（R213 解）、16 块归属未鉴定（R213/R214 解）。

### R213（2026-10-11 22:45→23:30）★★密码全解：前向 16B 15/15 + 逆密码 15/15 自洽

- **★末轮车道逐字节爆破**：对 15 对（state, out）逐输出字节求 (SB 车道, 常量) 唯一解——o0=[S(v9.b3),S(v12.b2),S(v11.b1),S(v10.b0)]^rk40、o1=[S(v10.b3),S(v9.b2),S(v12.b1),S(v11.b0)]^rk41、o2=[S(v11.b3),S(v10.b2),S(v9.b1),S(v12.b0)]^rk42、o3=[S(v12.b3),S(v11.b2),S(v10.b1),S(v9.b0)]^rk43（rk40..43=keysched[160:176]）。**前向完整 16B 对真机 15/15 逐字节**（曾栽在 Python `^` 低于 `|` 优先级 bug，已修并警戒）。
- **★逆密码全通**：T 表系数行实证={T0:(0b,0d,09,0e) T1:(0e,0b,0d,09) T2:(0d,09,0e,0b) T3:(09,0e,0b,0d)}（lane0..3，GF(2^8)/0x11b）；混合矩阵 N 及 GF 高斯消元逆 NI=[[1,1,3,2],[2,1,1,3],[3,2,1,1],[1,3,2,1]]（N·NI=I 验证）；逆末轮车道+9 逆 T 轮+逆 init → **dec(enc(x))==x 15/15**（R212 卡点消解；曾错在未异或轮密钥即逆查 S 盒）。产物 `scripts/tk_r213_enc_verify.py`、`scripts/tk_r213_dec_build.py`。
- **★第 16 块补算**：R212 缺失的 out15 系 JS 事件上限截断（ev.length>30），E(ins15)=`0c699286e0400129a89de60505050505`（尾 5×05 疑 PKCS#7，归属见 R214）。
- **产物**：`ida_out/r213_dec_25fc6bcc.txt`（末轮收尾）、`r213_xrefs.txt`（0x25FC68BC 无直接 xref=纯 VM 间接调用；T 表无 xref=计算寻址）。

### R214（2026-10-11 23:30→24:00）★16 调用=静态常量加密（请求/启动无关）→ 排除其为 h32 源

- **★增强见证（tk_r214_aeslr，spawn 单签 RPC）**：16 次 AES 调用全部 **lr=0x260487f8（node1 解释器 0x26048794 体内）**、同线程 3843、时序在 b64 链之前；**16 组 blk_in 与 R212（另一次启动、另一个 URL）逐字节相同、keysched 头相同**——**该 256B 流是静态常量加密，请求无关、启动无关 ⇒ 不可能是逐签随机的 h32 之源（硬证据排除）**。
- **事件序**：16 AES（dt 0..28.7k tick）→ argus b64×80（242B，a3 头=a8c6ded2…）→ ladon b64×12（36B 载荷直读：r4‖h32）。h32 生产窗=aes 之后、ladon b64 之前。
- **★常量×nonce 电池终负**：CO240/CO256/CI240/CI256 × (r4/khronos/usec/mach_at×12 编码) × 2 布局 × SM3/SHA256 × R204 全 6 样本 + 单块变体=**0 命中**（登记禁重复）。
- **产物**：`artifacts/r214_aeslr.json`（124 事件全录）、hooks/tk_r214_aeslr.js。
- **下个缺口（R215，按优先级）**：①**h32 生产缓冲定位**：b64 a3 指针全录 + 签后全进程 rw- 扫描 h32（找生产副本/就地计算证据）→ 命中则写观察点抓写者（时序窗已知：argus b64 起→ladon b64 前）；②**node1 解释器程序 dump**（0x26048794 体内 16 调用循环之后的 VM 程序段=h32 生产候选）+ opcode 语义重建（长周期保底路径）；③若①见「就地计算」→ 生产指令在 trampoline 前段，defrag 该窗。

### R215-R217（2026-10-11 24:00→24:50）h32 明文存在域三证收窄 + 写者追捕三轮落空

- **★D(h32) 测试（离线）**：用 R213 逆密码解密两签 h32（ECB/CBC 双解）——帧全随机 ⇒ h32 **不是**该密钥下的 AES 帧加密（登记禁重复）。
- **★签后全进程扫描（r215b）**：单签全捕获（AES+b64 指针）后 Memory.scan 全 rw- 搜 h32/payload36/SM3Q/SM3E=**全 0 命中**——签毕时所有生产缓冲即灭，h32 明文仅存于生产窗内的载荷槽（与「动态见证穷尽」互证）。
- **★时间钩子致死登记**：gettimeofday/mach_absolute_time 全程 attach 本次致 script destroyed（R203 曾可活，状态相关）；去时间钩子后稳定。
- **★槽位监视落空（r216/r217）**：同会话 sign1==sign2 槽位（0x2823e8480）、sign3 漂移；8 签 8 槽零复用（0x280xxxx 族全异）——**载荷槽 freelist 不可预测终证，多址监视不可行（禁重复）**。
- **产物**：`r215b_fullcap.json`（124 事件+指针）、`r216_slotwatch.json`、`r217_multiwatch.json`、hooks tk_r215/r216/r217、本台账。

### R218（2026-10-11 24:50→25:30）★★node0/node1 真身=密码服务派发器 + 密码套件全图 + h32 定位终收窄

- **★★node1（0x26048794）=4 路密码操作派发器**（按 *(*x0) 类型经类型表 0x48A295C 跳转）：**op0**=AES-ECB 批量加密（`for(x22=0;x22<w4;x22+=0x10) AES(ctx,src+x22,dst+x22)`，本签 w4=0x100=16 调用真身，src=静态 256B @0x155ff8870）；**op1**（0x25FC6DBC）=CBC 式解密（out_i=E(C_i)^C_{i-1}，state@a1+484）；**op2**（0x25FC70F4）=**AES-CTR**（a1+504 计数器 bswap64，keystream 经 0x25FC6568，pos@a1+496）；**op3**（0x25FC7430）=OFB/CFB 式流（keystream 经 0x25FC6C50，state@a1+484，pos@a1+500）。
- **★node0（0x2604870c）=4 路初始化派发器**：case0→**0x25FC6128=密钥扩展**（a1[120]=((len>>2)&…)+6 轮数，a1[0..3]=bswap32(key)，经自定义扩展表 0x48944E4/0x48948E4/0x4894CE4/0x48950E4+Rcon 0x48954E4——**捕获 keysched=扩展输出实证，keysched[64:176] 即「112B blob」真身**）；case1→0x25FC6C94、case2→0x25FC7064、case3→0x25FC73C0（各 op 的 ctx 初始化）。
- **★节点入口全态捕获（r218_nodecap）**：node0/node1 各 1 次/签（s=0/1，先于 16 AES），寄存器+BFS 40 缓冲在案——本签密码套件**仅用于静态 256B 封印**（type=0→op0）。
- **★★h32 定位终收窄（三重证据合流）**：①密码套件本签仅 op0（与 h32 无关）；②h32 明文除载荷槽外全进程无存（签后扫描 0）；③全部服务调用=胶着层（R155/R162）。**结论：h32 由大 CFF 机（ladon 块 0x26094c70，1589-insn）内联 ALU 聚合产生，不经任何可钩函数——唯一路径=CFF 机语义重建（离线，码在文件，R141 骨架在案）**。
- **产物**：`r218_nodecap.json`、`r218_lin_node1cases.txt`、`r218_lin_node0.txt`、`r218_dec_25fc6dbc/25fc70f4/25fc7430/25fc6d88.txt`、本台账。
- **下个缺口（R219，按优先级）**：①**CFF 机 h32 数据流重建**（离线长路径）：R141 骨架（12 枢纽+121 状态赋值）×r86d 全反汇编 → 剔服务/查找胶着态后定位哈希计算态子图 → 逐状态语义 → h32 公式 → 真值×46+28 验证；②公式命中后 → ≥3 组任意输入对 oracle 验收 → 终章+disable；③rand#1/#5 收尾。

### R219（2026-10-11 25:30→26:30）CFF 状态图提取 + 构造电池三轮终负 + SHA256 实证在 JIT + 设备锁定 blocker

- **★CFF 状态转移图提取（tk_r219_cffgraph）**：r86d 全反汇编（1589 insn）→ **196 基本块**（alu 164/service 26/lookup 4/mba-heavy 2），状态 cmp/赋值、边、调用目标全解析（`r219_cff_graph.json/txt`）。调用目标归类：getter(0x25ffd170)@块13、fin 包裹(0x25fe4e24)@块71、生命周期工具(0x25fe4f30/0x25fe4d34)@多块，AES/node 非机器直调（经节点链）。
- **★构造电池三轮终负（登记禁重复）**：①四件套材料（gorgon/argus/khronos/r4/SM3Q/SM3E）SM3/SHA256 单/双/三料 **673 组合×15 样本=0**（样本集 `r219_header_samples.json`）；②R204 全 nonce 材料 SM3/SHA256 **220 组合×6 样本=0**；③静态常量族（keyblob_260b/arx_const_192b/arx_const_table/BLOB112/const256 in-out/SM3Q/SM3E）×时间 nonce 3 布局+双常量夹=**0**。D(h32) 帧内无明文 nonce/SM3 内容。
- **★SHA256 实证在 LTC JIT**：r206_ltcdata.bin 偏移 0x1bc40b2 起 **64/64 个 SHA256 K 常量**（8 字节步长，隔位为 JIT 指令/数据）——JIT 内含 SHA256 实现（SM3 仅见孤立 T2 常量，未证）。
- **★设备锁定 blocker（动态侧暂停）**：frontmost=None、spawn+resume 不前场、TTNetworkManager ensure 6 重试失败、uiopen 后场启动 pid=0——**机器入口全态捕获（machinecap）需设备解锁**；时间钩子+VM 钩子组合 2 次实证 script destroyed（永久摘除，登记）。
- **产物**：`r219_cff_graph.json/txt`、`r219_header_samples.json`（15 签四件套）、`r219_machinecap.json`（空，设备锁定）、hooks tk_r219、scripts tk_r219_*。
- **下个缺口（R220，按优先级）**：①**设备解锁后 machinecap → unicorn 机器级重放**（种子=机器入口全态；检查点=16 AES 对拍；终点=h32 在重放内存成形→写指令定位→公式）；②**JIT SHA256 调用者定位**（r206_ltcdata.bin 绕 K 表反汇编定位 JIT SHA256 函数 → VM 侧调用点 → 帧布局可见）；③CFF 图逐块语义（R219 图为基础，长路径保底）；④公式命中 → ≥3 组验收 → 终章+disable。

### R220（2026-10-11 26:30→27:30）JIT SHA256 深查（数据常量实证/代码引用未获）+ 机器级回放管线建成 + 设备仍锁

- **★JIT 密码常量普查（r206_ltcdata.bin）**：**SHA-2 全家常量区实证**（SHA256 h0..h7+K64 全 64/64 @0x1bc407a..、SHA512 K0 @0x1bc40ae，8B 步长嵌 JIT 数据）；SHA1/MD5 IV+K @0x191cc18；GHASH poly @0x1b81024。**但三路反查代码引用全负**：ADRP+ADD 对=0、绝对指针值=0、ror 立即数密度窗=0——JIT 内未见软件 SHA256 代码（或经寄存器基址间接访问/生成器残留；SHA256 电池已负，与 h32 关联弱）。
- **★机器级回放管线建成（tk_r220_machinereplay.py）**：r169 机制全继承（文件背页 rebase 自动映射/导入桩/写监视）+ **AES 检查点**（0x25fc68bc 入口存输入、0x25fc6c4c 尾取输出，与捕获 16 对逐字节对拍=重放保真度判官）+ h32 真值扫描反查写者 pc + 差分/时间桩基建。machinecap 钩子已补 slide/fn/pc/svc_table/strtab/blob241 种子字段。
- **★CFF 图 SCC 分析**：大 SCC=170 块（CFF 主派发环）+ 6 块（map find 环）——**哈希非块级环可隔离（机=通用解释器，哈希=VM 程序步），运行迹/回放是唯一定位手段（与 R218 结论互证）**。
- **设备状态**：仍锁定（frontmost=None，tiktok pid 24848 后台）。machinecap 捕获待解锁；动态侧其余就绪。
- **产物**：`scripts/tk_r220_machinereplay.py`（回放管线）、`scripts/tk_r220_jitsha.py`、hooks/tk_r219_machinecap.js（种子字段补全）、本台账。
- **下个缺口（R221，按优先级）**：①**设备解锁 → machinecap → 机器级回放**（AES 检查点对拍 → 全机贯通 → 写监视/差分定位 h32 成形指令 → 公式）；②公式+随机源（R204 时间族）→ 真值×46+28 验证 → ≥3 组验收 → 终章+disable。

### R221（2026-10-11 27:30→28:10）★★冒烟回放首证「重放=真机逐字节」：node1 op0 全链 16/16

- **★★node1 op0 冒烟回放全对拍（tk_r221_smokereplay）**：r218 node1 入口态（slide 由捕获代码页文件比对推导=0x1211a4000）+ r212 静态常量种子 → unicorn 干净返回、0 miss、**16 次 AES 调用 in/out 全 16/16 逐字节、dst 区 == const256_out 全 256B 逐字节**——机器级回放管线端到端验证（懂车帝判官达成），为 CFF 机全机回放奠定已证机制。
- **★关键实证（禁重复/种入规范）**：①**T 表区（0x4897000 族）运行期补丁**——文件 8155/8192 字节与运行态不同（混淆态），回放必须种 r212 捕获值（跨启动恒定）；②__TEXT/__DATA（vm<0xe450000）=**恒等映射**（foff==vm，r169 的 0x4270000 上限对 0x48xxxxx 不适用）；③ctx+0x1e0=轮数（10）须种；④类型表 0x48A295C 文件态=0xff 填充，回放强制清零取 case0；⑤keysched 176B/blob256/const256_out 全跨启动恒定（三证）。
- **产物**：`artifacts/r221_smokereplay.json`、`scripts/tk_r221_smokereplay.py`、本台账。
- **下个缺口（R222，按优先级）**：①**设备解锁 → machinecap → CFF 机全机回放**（同法：入口全态+运行态补丁区种子；AES 检查点 midway 判官；h32 真值扫描+写监视定位成形指令 → 公式）；②公式 → 真值×46+28 验证 → ≥3 组验收 → 终章+disable。

### R222（2026-10-11 28:10→29:20）★★中段回放贯通 VM 段全链逐字节 + ObjC 桥边界精确定位

- **★★中段回放全对拍（tk_r222_midreplay，纯离线）**：node0 入口态（r218，slide=0x1211a4000 由捕获代码页文件比对推导）起跑 → keyexp（语义桩）→ CFF 机器 → node1 入口**寄存器 x0-x4 全对拍** → op0 ECB **16/16 in/out 逐字节 + dst==const256 全中**——VM 段执行链（节点派发→密钥扩展→机器 CFF→密码服务）回放保真终证；R221 冒烟+R222 中段双证管线。
- **★工程事实钉死（回放种入规范）**：①X29 捕获缺失（frida arm64 context 无 'fp' 键，**machinecap 钩子已改 x29**），回放按调用方帧布局估 sp+0x100；②GOT stack_chk_guard 文件槽=0 须种（槽→值缓冲→值）；③keyexp 文件态扩展表混淆（同 T 表），用**语义桩**（keysched 跨启动恒定直写+轮数 10）；④**blob 真源链实证**：机器 memcpy(dst=0x155ff8870, src=0x164c8b130, 0x100)——静态 blob 缓冲区=__DATA（0x34f4870），内容源=0x164c8b130（种入 r212 blob256 即对）；⑤VM arena 首分配=0x155ff8870（静态子分配，非 libc malloc）。
- **★ObjC 桥边界精确定位**：op0 后机器经 0x26F7B54（=R160 的 ObjC 桥 0x24F5A4A0 族）调 msgSend 系导入桩（0x152e0/0x16774）——**R91「ObjC 发散」边界的指令级坐标**；VM 段回放至此自然终止（count exhausted，无异常）。
- **★结论强化**：h32 生产不在 node0→op0 这段（该段=纯静态封印），而在 **CFF 机（0x26094c70）自身运行的内联 ALU**——machinecap（机器入口全态）是全机回放的唯一缺口，设备解锁即跑；机器退出态即含 h32（无需穿越 ObjC 桥）。
- **产物**：`artifacts/r222_midreplay.json`、`r222_tbtrace.txt`、`r222_lin_26048080/26048680.txt`、`scripts/tk_r222_midreplay.py`（含 keyexp/blob/canary/X29 种入规范）、hooks/tk_r219_machinecap.js（x29 修复）、本台账。
- **下个缺口（R223，按优先级）**：①**设备解锁 → machinecap → 全机回放**（机器入口→机器退出；node/AES 为 midway 判官；h32 于退出态扫描+写监视定位成形指令 → 公式）；②公式 → 真值×46+28 验证 → ≥3 组验收 → 终章+disable。

### R223（2026-10-11 29:20→30:10）getter 真身勘正 + machinecap blocker 分析（纪律 #4）+ 谱系文档同步

- **★getter 真身勘正（R223b）**：0x25ffd170 = **cxa_guard 保护的单例访问器**（返回 &unk_396A430=VM 上下文单例，0x260C6F34 初始化）——此前观察的「x0=0xd79435e/x1=0x90/x19=fn」是**调用方派发寄存器残影**（void 函数无参）；fn 由调用方（签名核侧）BLR，机器参数=f(签名核态)。
- **★machinecap blocker 分析（纪律 #4 登记）**：h32 唯一定位路径=机器入口全态捕获→全机回放（管线双证就绪）。**无 machinecap 路径已全部穷尽并留证**：构造电池 3 轮（673+220+静态族组合）/D(h32) 帧分析/CFF 图 SCC（170 块主环）/32B 写序列扫描（14 候选全 sp）/服务块语义（#25/#27/#30/#32 全=MBA 不透明谓词 CFF 管道，非服务调用）/fn 合成入口态回放（~10 块即崩，真入口态不可替代）/x21 程序区（0x124b0d258）未捕获。设备连续锁定（R219→R223 五轮 frontmost=None），**机器入口态不可合成、不可绕行**——同条件 3+ 轮，登记换 path；但全部离线替代均证伪，故维持「设备解锁即跑 machinecap→回放」为唯一主线，轮询设备状态。
- **★谱系文档同步（SIGNATURE_LINEAGE.md→99 行）**：§4 X-Ladon（结构全解+h32 定位+随机源②+回放路径）、§5 X-Argus（① 纯算 R78）、新增 §5b LTC 定制 AES 套件（双向全通+密钥/表/服务派发器/静态封印）、§8 下一步。
- **产物**：`ida_out/r223_dec_getter.txt`、`ida_out/r223_fnreplay.json`、`scripts/tk_r223_fnreplay.py`、`docs/SIGNATURE_LINEAGE.md`（同步）、本台账。
- **下个缺口（R224）**：设备解锁 → machinecap → 全机回放 → h32 成形定位 → 公式 → 验收 → 终章+disable（不变，设备就绪即执行）。

### R224（2026-10-11 30:10→31:00）★时间源桩表全解析 + 覆盖段无时间读（machinecap 窗口实证）

- **★导入桩表全解析（r224_timestubs.txt，49 桩）**：gettimeofday=**0x274f8de8**、mach_absolute_time=**0x274f9cac**（此前占位值错误已废）、clock_gettime=0x274f8398、clock_get_time=0x274f838c、host_get_clock_service=0x274f9964、arc4random_buf=0x274f7540 等——回放/钩子时间桩权威表。
- **★★覆盖段无时间读（实证）**：修正桩地址+GOT 哨兵（0xDEAD0010/20 技术）后中段回放 A 组 import_calls 仅 {malloc×2, keyexp×1, memcpy×2}——**node0→op0 覆盖段内 gettimeofday/mach_absolute_time 零调用**（桩+GOT 双路零命中）⇒ 5 对时间读发生在 **fn 入口→node0 首段（或其他派发）**，h32（时间驱动，R204）同在该窗口——**machinecap（机器入口 0x26094c70）= 正确且必需的捕获窗（实证，非推断）**。
- **★差分回放设计定稿**：时间桩地址修正后 A/B 差分实验就绪（今 A 组 16/16+op0_ok 复证）。
- **产物**：`ida_out/r224_timestubs.txt`（49 桩权威表）、`r222_midreplay_memdump.json`、scripts/tk_r224(b)_idalib.py、tk_r222_midreplay.py（时间桩修正+GOT 哨兵）、本台账。
- **下个缺口（R225）**：设备解锁 → machinecap → 全机回放（时间桩/GOT 哨兵/差分全就绪）→ h32 成形定位 → 公式 → 验收 → 终章+disable（不变）。

### R225（2026-10-11 31:00→32:30）★★签名核全链回放贯通 VM 调度层（免 machinecap 新路径）+ ObjC 垫片 + 1896 桩表

- **★★设备无关全链回放路径打通（重大转向）**：getter 勘正（0x25ffd170=单例访问器）→ 签名核 0x260945D0 自反汇编（其本身=CFF 机，resolver 0x2609DC1C 派发服务，**0x90=ladon 服务 ID**）→ block invoke(0x2609f678) 参数链钉死（x0=块捕获 ctx[+0x20]、w1=0x1A7、x2=paramsMap、x3=out 累加器）→ **合成参数全链回放（tk_r225_corereplay）**：fn(0x26094c70) 机器**命中 12 次**、getter×2、resolver×2、gettimeofday×1（时间读在覆盖路径实证）。
- **★ObjC 语义垫片（tk_objc_shim.py）**：msgSend 分发 + NSString/NSDictionary/NSNumber/NSArray 最小实现（selref→名串解析、dict 四件套回收）——R91 ObjC 墙的可复用破墙器。
- **★导入桩 1896 全表（r225_allstubs.txt）**：ADRP+LDR 对全解析，回放全量注册（ret0 默认+语义覆盖）——printf_chk 族极速化（返回正数破 ret0 死循环）。
- **★libc++ map 合成**：2 项 __tree（("aid","1233"),("count","10")，SSO 串/节点布局/end_node 约定）已可用（map 遍历终止逻辑验证无误）。
- **★当前卡点（回放保真，非墙）**：流程深入 VM 后卡 0x25FE66F8 迭代器循环（每调用 [x19+0xc]++ 对 [x19+8] 计数，vsprintf_chk 被调 200 万次/轮）——**疑合成结构计数误读（[x19+8] 被当 count=巨值）**；下一步反查该迭代器的结构来源与调用方修正合成。
- **产物**：`scripts/tk_r225_corereplay.py`、`scripts/tk_objc_shim.py`、`ida_out/r225_allstubs.txt`（1896 桩权威表）、`r225_dec_260945d0.txt`、`r225_dec_blockinvoke.txt`、`r225_dec_26052e24.txt`、`r225_dec_bridge_24f5a4a0.txt`、`artifacts/r225_corereplay.json`、`r225_vminit.json`、本台账。
- **下个缺口（R226，按优先级）**：①**0x25FE66F8 迭代器结构反查**（tb_ring 回溯调用方+x0 来源 → 修正合成 → 回放贯通至 op0(AES 判官)+ladon 机 h32 成形定位）；②h32 公式 → 真值验证 → ≥3 组验收 → 终章+disable；③设备若解锁 → machinecap 全机回放并行验证。

### R226（2026-10-11 32:30→33:30）死循环机理钉死 + 真 vsprintf（AAPCS64 va_list）实现 + 结构溯源

- **★0x25FE66F8 死循环机理（探针实证）**：sub_25FE66E4=按分隔符解析串的迭代器；sub_25FE1BDC=字符类位图反向查找（a1+4=长度、a1+8=数据指针）——**被解析结构={len=1, dataptr=1}（退化）→ 分隔符永不命中 → 游标卡 0 → 无限循环**（循环内 vsprintf_chk 被调 ~200 万次/轮；UC_HOOK_CODE 按 TB 触发，直跳循环单 TB 内不可见——探针须挂 vsprintf/块首）。
- **★真 vsprintf 实现（_fmt_expand）**：AAPCS64 va_list 读取（__stack/__gr_top/__gr_offs）+ %s/%d/%u/%ld/%llu/%x/%@/%c/%% 展开——**三次实现（ret0/原样/展开）循环计数完全一致 ⇒ 循环与 vsprintf 语义无关（证伪）**，根因在上游结构退化。
- **★结构写者溯源（write_log）**：退化结构位于合成栈 0x16f7fff58 族；[x19+0x10]=1 系签名核 STUR X28(=1),[X29-0x88]；**空 map 与 2 项 map 流程完全一致（fn=12/imports 全同）⇒ 流程未消费合成 map（路径或布局不符）**——查询串非来自合成 map，上游构建点待钉。
- **产物**：`ida_out/r226_dec_25fe1bdc/25fe1af0/25fe66e4.txt`、`r225_corereplay.json`（struct_writes 溯源）、tk_r225_corereplay.py（真 vsprintf+FMTPROBE+结构写者）、本台账。
- **下个缺口（R227，按优先级）**：①**查询串构建点定位**（读监视 MAP_ADDR（0x30004xxx）判定流程是否消费 map + 钉查询串构建函数（resolver w0 序列/fn 命中序列对照）→ 修正 map 消费路径或 arg 布局 → 回放贯通至 op0(AES 判官)+ladon h32 成形定位）；②h32 公式 → 真值验证 → ≥3 组验收 → 终章+disable；③设备若解锁 → machinecap 并行验证。

### R227（2026-10-11 33:30→35:00）★签名核回放纵深突破：ladon 派发+LTC JIT 执行 + 参数链全钉 + ctx 仅需 URL

- **★参数链终钉（invoke 反汇编全读）**：签名核四参 = **x0=捕获 ctx（block+0x20）、w1=0x1A7、x2=out 累加器、x3=paramsMap**（lineage 顺序勘正）；paramsMap 由 block 的 x2=params NSDictionary 构建（**本 RPC 调用=空 dict ⇒ 真 map=空**——空/2 项 map 流程全同的实证自洽）；URL 不经 map。
- **★★ctx 字段实证（读监视）**：流程仅读 **ctx[+0xc8]=URL 指针**（4 处，机器码 0x26095a90/0x26095b40 复证 URL 入机器）——ctx 合成仅需此字段（[+0xc8]=URL cstring 即通）。
- **★流程纵深**：x0=C++ ctx(含 URL) + x2=out + x3=空 map → **ladon 派发（0xd79435e/0x90）一次、fn×8、resolver×4（w0=20/16）、干净返回**；svc 表（r168）/LTC 解密态（r206 39MB 重定基）种子后 **LTC JIT 代码（0x27E4609C）真实执行**。
- **★遗留三障碍（均运行时态，非路径错）**：①MBA 混淆 BLR 目标野指针（0x260c7494，svc 表槽不全/MBA 锚定）；②串构造器 x0=0x20（0x25FE4DD4，上游空对象）；③**LTC JIT δ 掩码指针**（0x959d7704…，R182 掩码族，boot 专属不可重定基——与 R195「+2 漂移」同源）。
- **产物**：`r225_corereplay.json`（ctx_reads/shim_headers/stub_calls）、tk_r225_corereplay.py（ctx 读监视+svc/LTC 种子）、本台账。
- **下个缺口（R228，按优先级）**：①**三障碍逐个**（svc 表全量种子/ctor 上游/掩码指针按需解码）；②**设备解锁 → machinecap 一把给全真运行时态（三障碍全消）→ 全机/签名核回放贯通 op0+h32 → 公式**；③h32 公式 → 真值验证 → ≥3 组验收 → 终章+disable。

### R228（2026-10-11 35:00→36:30）★svc 表 δ 编码破解 + LTC JIT 障碍①消解 + 合成回放边界评估

- **★★svc 表 δ 编码破解（r156_svc_targets 对照实证）**：表项 stored = **target + 0x108AD70**（δ=−0x108AD70 锚点不变量，跨启动恒定）→ 重定基公式 stored' = stored − slide_r156 + slide_本 即得本启动可用表（r156 192 槽全量重定基种入）——**LTC JIT 掩码指针障碍（0x959d7704 族）随之消解**（JIT 目标经 svc 表解析，表对则码通）。
- **★SVC 桥发现**：0x260c73dc `svc #0x80`（VM syscall 接口，unicorn 需 UC_HOOK_INTR）——回放需补 SVC 钩子（登记）。
- **★遗留障碍②③定位**：MBAcall(0x260c7494) **x8=0**（调用基寄存器零值，深层 VM 态级联，x9=URL 串对象实为 svc458 式查询解析调用）+ ctor(0x25FE4DD4) x0=0x20（空对象域）——**野执行被零页映射收容，流程全程不崩但产出退化**。
- **★合成回放边界评估（诚实）**：已达深度=VM 调度+机器运行+URL 入机器+LTC JIT+svc 服务；**产出级保真需全真 boot 态（掩码表/JIT/锚点/对象网联结初始化），逐件合成级联成本高**——machinecap 一把给全是正解（设备解锁即跑）；逐件修补边际收益递减（登记）。
- **产物**：`r225_corereplay.json`、tk_r225_corereplay.py（svc 表 δ 重定基/ctx 读监视/探针）、本台账。
- **下个缺口（R229，按优先级）**：①**设备解锁 → machinecap → 全真态回放（障碍②③全消）→ op0+h32 成形定位 → 公式**；②若仍锁：svc458 调用基 x8 来源反查（CFF 状态级联图）或接受合成边界；③h32 公式 → 真值验证 → ≥3 组验收 → 终章+disable。

### R229（2026-10-11 36:30→37:50）★svc 表运行态实证（读监视）+ svc458 重定向教训 + 末段级联边界

- **★svc 表运行态实证（读监视 SVCR）**：流程对 svc 表**真实读取**（slot 0x390/0x440/0x450/0x458/0x4a0/0x4a8/0x4b0/0x4b8/0x4f0/0x4f8 等），**读回值=本回放布局下的合法重定基目标**（如 0x458→0x1482c4ea4=slide+0x27120EA4，BD_TEXT 有效函数）——svc 表种子+重定基（δ 公式）**对绝大多数服务正确工作**。
- **★svc458 直接重定向教训（证伪登记）**：①svc458(0x26096134) 实为 thunk web（resolver(20)→ret lr+0x14 混淆跳），需完整寄存器上下文，裸设 x8 跳转必崩（读 0x1d7）；②resolver(0x2609DC1C) 本体=`x30+=x0; ret`（混淆跳转器，非表解析器）；③**resolver w0=20/16=小服务号，a2=0x1a7 非服务号**（svc458(a0=指针对, a2=0x1a7)，0x1a7 疑长度/标志非指针）。
- **★末段级联定位**：MBAcall(0x260c7494) x8=0 全程（MBATRACE）——**x8 在块首即为 0**，svc 表本体健康 ⇒ 该调用的解析上游 CFF 态级联偏离（合成回放分叉点），零页收容流程全程不崩但产出退化。
- **产物**：`r225_corereplay.json`（svc_reads）、tk_r225_corereplay.py（MBATRACE/SVCR/NODE_CHK 探针）、`ida_out/r229_dec_26096134/26116654/resolver.txt`、本台账。
- **下个缺口（R230，按优先级）**：①**设备解锁 → machinecap → 真态对照找分叉点**（合成回放 vs 真机的状态序列对拍 → 精确修正 → 贯通 op0+h32 → 公式）；②若仍锁：分叉点静态反查（MBAcall 调用方 CFF 态回溯至 svc 表读取的状态赋值链）；③h32 公式 → 真值验证 → ≥3 组验收 → 终章+disable。

### R230（2026-10-11 37:50→39:30）★★★设备直驱 loader 突破：框架 console 加载成功 + on-device 栈工具 + init KVO 挂起根因定位

- **★★★免屏 oracle 新路径（loader）**：设备 screen 锁定下，**clang-16 端侧编译 console loader（/var/jb/tmp/mcload/）**——`dlopen` swiftMetalIO.app（=com.zhiliaoapp.musically 本体）的 `Frameworks/MusicallyCore.framework` + **@executable_path/Frameworks 依赖链经符号链接全解析** → **545MB 框架在 console 进程加载成功、ObjC 类全注册**（"base=0x124dd0000"）——**不依赖屏幕/前台/应用进程**。
- **★on-device 栈工具链（bt.c）**：task_for_pid（ldid 签 task_for_pid-allow/get-task-allow）+ thread_get_state + 帧链回溯 + dladdr 符号化——**GDB RSP/frida backtrace 双双失效下的自研抓栈**（后续轮可复用）。
- **★init 挂起根因（bt 实证）**：框架加载完成后 **C++/ObjC 静态 init 在 Foundation KVO/dispatch 路径 __ulock_wait 挂起**（主 runloop 在 CFRunLoopRun 正常；多工作线程 KVO 锁等待）——**console 环境缺 UIApplicationMain 生命周期**；~26s 后进程 SIGTRAP（疑框架看门狗/init 失败自陷）。
- **★VM 直驱方案设计（待试）**：签名核（0x260945D0=VM 码，独立于 ObjC init）可由 loader 线程在框架映射后直接调（ctx[+0xc8]=URL 串对象即通，R227 实证）——绕过挂起的 ObjC init；风险=dyld 锁/框架看门狗。
- **产物**：`/var/jb/tmp/mcload/`（t.c/oracle.c/vm.c/bt.c/ent.plist）、`vm_fg.log`、`bt` 抓栈记录、本台账。
- **下个缺口（R231，按优先级）**：①**VM 直驱落地**（框架映射后绕 init 直调签名核 → 出四件套 → machinecap 级真态捕获 → 重放 → h32 公式）；②若看门狗阻断：定位并跳过 KVO 挂起 init（符号化/补丁）或 loader 打包 .app 经 uiopen 前台；③h32 公式 → 真值验证 → ≥3 组验收 → 终章+disable。

### R232（2026-10-12 02:00→05:43）Stalker 实迹路径开启（进行中→被 R233 修正）

- Stalker 实迹钩子（`tk_r232_stalker.js`：签名核入口取线程→该线程 VM 区块级追踪）+ timepin v1（`tk_r232_timepin.js`：replace 桩钉时间）写成；`r232_timepin.json` 3 个 ladon（h32 全异）。
- **R233 复盘证伪**：replace-on-stub 三桩全部 `unable to intercept` → **R232 的"钉死"从未生效**，3 个 ladon 实为未钉基线（h32 全异≠推翻 R204）。教训：**pin 实验必须带生效自证**（khronos==PIN_SEC）。

### R233（2026-10-12 09:00→14:00）★★★h32 确定性里程碑：时间族+rand() 全钉 → 连签逐字节一致（E1==E2）

- **★工具方法三连（登记禁重复）**：①replace-on-stub（R224 桩表地址）在 crippled agent 全部 `unable to intercept`——stub 的 adrp+ldr+br 不可被本 agent 重定位；②**attach 到 libSystem 函数本体 + onLeave 改值 = 存活且生效**（R203 同法复证；khronos==PIN_SEC 自证）；③**disarm→re-arm 同函数 = 不生效且积累致死**（E1 script destroyed）——每会话仅允许一次 arming。
- **★致死组合扩登记**：time(3钩)+arc4/getentropy(4钩) 同时武装 → script destroyed（D 相实证）。单 time(3钩) 或 time+rand(4钩) 存活。
- **★★每签熵消费结构钉死（randlog 复核）**：每签 = 2×(gettimeofday,mach_absolute_time) 对 + **rand()×5**（libc rand，R203 entwatch 监视名单漏了裸 `rand()`/`arc4random()`——randlog 的 fn='rand' 来自 gexp('rand')）；rand#4=ladon 前缀（钉值 LE(RAND_SEQ[3]) 逐字节传播到输出实证）。
- **★★★确定性终证（`artifacts/r233_timepin2.json` E 相）**：pin(time)+pin(rand)（每线程独立计数隔离后台交错）下，**E1==E2 逐字节全同（rand4+h32）**；E0=arming 后首签暖机怪象（不过钩/陈旧 map 值）。**⇒ h32 = f(URL, params, gtod(sec,usec), mach序列, clock, rand×5)，无更深熵源**——R181"隐藏 nonce"之谜收口：之前构造电池全负的根因=输入未受控（rand/time 不可见变化）。
- **★静态扫（MRS）**：MusicallyCore 全文件 0 个定时器 MRS（cntvct/cntpct 族编码扫描）——直读计数器寄存器假说排除；arc4 桩静态 xref=0（CFF 计算寻址，与 R213 同型）。
- **★运维教训（本轮实测）**：①"不 disarm 收场"会留**时间被永久钉死的活体**，其轮询循环空转拖垮整机（usbmux 45s/SSH/frida 全超时）；②主机侧 AMDS 显示 RUNNING 也可能僵死（纯 usbmux 枚举 45s），`net stop/net start AMDS` 后 0.01s 恢复；③实验收场必须 `d.kill(本轮spawn的pid)`。
- 产物：`r233_timepin2.json`（A/E 相全记录+maUsed/randUsed）、hooks `tk_r233_timepin2.js`（arm(time|rand|arc4)/setpin/setrand/resetma/disarm，per-thread 计数）、scripts `tk_r233_timepin2.py`、`tk_r234_arc4xref.py`、`r234_run.log`。
- 下个缺口（R234）：**受控差分测绘**——热改钉值（setpin/setrand）单变量翻转 usec/rand序列/maBase/sec，每变体连签×2 测 h32 敏感性 → 输入面精确化 → 构造拟合或 Stalker 定位（差分脚本 `tk_r234_pindiff.py` 已就绪，因设备僵死中断，恢复后首跑）。

### R231（2026-10-12 00:00→02:00）★★★三重设备突破：debug 持活 oracle 打通 + 签名核入口真态捕获 + nodecap 捕获

- **★★★debug 持活 spawn 打通 oracle（免屏！）**：设备锁屏下 frida spawn（调试器持活）→ 应用执行代码 → **TTNetworkManager.shareInstance/addSecurityFactorBlock 在 ~4s 就绪（多 spawn 竞态）→ SIGN OK 出真四件套**（r231_fastsign/r231_nodecap/r231_sigcap 三份实证）——**设备不再需要解锁屏幕**，锁屏亦可签。
- **★★签名核入口（0x260945D0，干净函数头）真态捕获（r231_sigcap）**：x0=ctx(0x282e4db20)、w1=0x1A7、x2=out(0x2837de0d0)、x3=map(0x16d294ff8)（与 R227 推断全对拍）+14 缓冲+slide=0x1236a4000+h32 真值——**全链回放的真入口种子齐备**。
- **★nodecap 捕获（r231_nodecap）**：node0/node1 入口 40 缓冲×2+46 事件+h32（r218 干净钩子复用，debug 窗口稳定）。
- **★console loader 全链（/var/jb/tmp/mcload/）**：端侧 clang 编译 dlopen 框架→类全注册→base 映射；自研 bt 抓栈（ldid 特权+thread_get_state）定位 init 在 Foundation KVO/dispatch __ulock_wait 挂起（console 缺 UIApplicationMain 生命周期）。
- **★遗留（下轮方案）**：签名核全真回放（tk_r231_corereplay）fn=0 即遇 MBA 野调用（与 R229 同型：该调用的解析上游 CFF 态分叉）——**改走 Stalker 实迹路径：debug 窗口内对签名线程做 frida Stalker 块级追踪，直接拿到真机 CFF 执行路径/块序，读取 h32 数据流（免回放对齐）**。
- **产物**：`artifacts/r231_fastsign.json`、`r231_nodecap.json`、`r231_sigcap.json`、`r231_corereplay.json`、hooks tk_r231_mc/sigcap.js、scripts tk_r231_*.py、本台账。
- **下个缺口（R232，按优先级）**：①**Stalker 实迹**（debug 窗口签名线程块级追踪 → 真机 CFF 块序 → h32 数据流读取/成形定位 → 公式）；②公式 → 真值×46+28 验证 → ≥3 组验收 → 终章+disable。

### R234-R235（2026-10-12 16:00→18:30）★★受控差分测绘：h32 输入面钉死为 (query, rand#4, khronos_sec)

- **★差分工具链**：R233 钩子扩展 `setpin/setrand` RPC 热改钉值（免 re-arm）+ `randvals` 逐调用诊断（R234 首跑 rand 钉死失效即由其定位为冷 app 直接武装致 init 紊乱——**先 A×2 暖机再武装**为既定相序）；驱动收尾 `d.kill` 本轮实例（R233 教训固化）。
- **★★敏感性图谱（r234_pindiff.json / r235_slotdiff.json）**：**usec 不敏感**（V1 vs V0 h32 逐字节不变）；**mach 基值不敏感**（V3 vs V2 只改 maBase 不变）；**rand#1/#2/#3/#5 不敏感**（逐槽 +0x1111111 h32 全不变）；**rand#4 敏感**（全字节雪崩）；**sec 敏感**；每签 rand×5 恒定（rd=5 三轮复证）。R0b 复控全可逆。
- **★★跨会话复现三证**：r233-E1 / r234-V0 / r235-R0 三次不同 spawn 同钉值 → **h32 三次逐字节全同（3e0b97bf…）**——h32 无 boot/session 态，纯函数。
- **★gorgon/argus 与 h32 解耦证**：钉死下 gorgon 仍逐签变（client salt=rand 族派生）而 h32 不随之——h32 不消费 map 里的 gorgon/argus。
- 产物：`r234_pindiff.json`、`r235_slotdiff.json`、scripts `tk_r234_pindiff.py`/`tk_r235_slotdiff.py`、hooks `tk_r233_timepin2.js`（v2c）。

### R236-R238（2026-10-12 18:30→20:00）★★★khronos 通道破解：h32[0:10] = K(query,rand4) XOR ascii(khronos十进制)

- **★sec 阶梯（r237_secladder.json）**：+1/+0x100/+0x10000/+0x1000000/+0x0F0F0F0F 五档——差异字节位=十进制数字变化跨度（+0x100→位[7-9]；+0x10000→位[4-9]；大步进→位[0-9]），h32[10:32] 恒不变。
- **★★★khronos 混合公式钉死（六点手工+机器双验证）**：`h32[0:10] = K XOR ascii(str(khronos))`（K=body[0:10]，khronos 渲染为 10 位十进制串）。单点 -1/借位/+3/+6 全部 XOR 模型解释；+0x0F0F0F0F 十字节预测全中；**6 个阶梯样本反解 body 完全一致（机器验证，khronos 跨度 2.5 亿秒）**。
- **★body 拟合现状**：body = H(query, rand#4) 32B 纯函数（sec 无关）；样本 10 组（含 A 基线反解，`r238_body_battery.json` bodies 全存）；SM3/SHA256/HMAC×11 材料形首轮阴（登记）；**下轮首选：R22b-R23 ARX 核（tk_arx_pure.arx_compute(state40,key96)）系统性试喂 + Stalker 实迹双路**。
- 产物：`r236_battery4.json`（0 命中登记）、`r237_secladder.json`、`r238_body_battery.json`（10 组 body 真值）、scripts `tk_r236_battery4.py`/`tk_r237_secladder.py`/`tk_r238_body_battery.py`。
- **下个缺口（R239，按优先级）**：①**body=H(query,rand4) 拟合**：ARX 核材料框架试喂（state40/key96 构造自 query/r4）+ SM3 变 IV/变长拼接二轮电池 → 10 组 body 真值全命中制；②命中 → ladon 纯算全链（rand4=libC rand 可本地生成）→ 真值×46+28 → ≥3 组任意输入对 oracle 验收 → 终章+disable；③若电池仍阴 → Stalker 实迹（确定性 sign 可无限重放，追踪成本最低点）。

### R239-R239b（2026-10-12 21:00→22:00）★★反调试判别三连（用户质询驱动）：'script destroyed' 非反调试，实锤 agent 侧

- **★判别实验设计（三假设分离）**：A=app 代码完整性检测（发现 trampoline 杀进程）；B=行为检测（常量返回被识破）；C=魔改 agent 自身不稳。**每步死亡即查 app 进程存活**（此前从未验过的因果缺口）。
- **★★三连实证（r239_antidebug_probe.json / r239b_arc4pin.json）**：①log-only 钩 getentropy/arc4random **存活**（且 getentropy 签名路径 0 调用、arc4random ~2-4 次/签）→ 无代码完整性检测；②**仅 arc4 族改值**（arc4random=常量/buf=0xC3/uniform=0/getentropy=0xC3）**存活 3 签** → 无行为检测；③全程 app 从未自杀 → **历次 script destroyed（R233-D 七钩组合、disarm→re-arm）死因=魔改 agent 侧工程缺陷，非 app 反调试**。既有检测边界（CFNetwork IMP 置换/MC 内联钩=自杀，入口轮实测）维持——当前工作集（冷路径 attach+改值）整体在检测面之外。
- **★新发现：rand 钉死跨会话不稳定（登记）**——r239 S3 相 time 钉住而 rand4 未钉（b46a5f45/137e2451 异），与 r234 首跑同症状；既有确定性结论（r233-E/r234/r235/r237）均出自 rand4 印记验证过钉住的签（adc1e057 等），**不受影响**；机制待查（嫌疑：agent trampoline 干扰 CFF x16/x17 分支 → app 条件性切换熵源；或熵池路径选择）。**今后所有钉死实验必须逐签核 rand4==钉值再解读 h32**。
- 产物：`r239_antidebug_probe.json`、`r239b_arc4pin.json`、hooks `tk_r233_timepin2.js`（+armlog/logOnly）、scripts `tk_r239_antidebug_probe.py`/`tk_r239b_arc4pin.py`。
- **下个缺口（R240）**：①rand 钉死不稳定机制（arm(rand) 后立即印 randVals 验证回调是否触发；比对触发但 rand4 未钉→app 双熵源选择条件钉死）；②body=H(query,rand4) 拟合主线不变（ARX 试喂/电池二轮/Stalker 保底）。

### R240-R245（2026-10-12 22:00→24:00）★★★body=G(rand4) 无请求依赖 + rand 二模态机制 + Stalker 首跑死锁登记

- **★rand 钉死二模态机制（R240/R241）**：4 钩配方复刻仍失效（r240）→ 排除钩数；r241 加 4 个 log-only 探针反而全好（rand4=钉值、libc rand 恰 5 次/签、rand_r/random/arc4random/swift_stdlib_random 全零触发）→ **app 按 spawn 会话二选一熵源路径**（好路径=libc rand；坏路径未识，rand_r/random/arc4/swift 均非）。操作规则：**会话首签验证 rand4==钉值，坏会话重 spawn**（r243/r244 均一次命中好会话）。
- **★★★body=G(rand4)：与请求彻底无关（R243/R244 判别网格）**：U1(count=10) vs U2(count=20) h32 **逐字节相同**；r244 五个 URL 变体（加参 &foo=bar / 换路径 /favorite/ / 去 count / 换 /v2/feed/）**全部相同 h32**——**X-Ladon 的 body 与 URL/query/path 零依赖，= G(rand4)+固定常量**。r4+1 与逐位翻转（bit0-3）全 32B 雪崩（强非线性混合）。XOR 可分离性平凡成立（query 贡献 0）。
- **★电池三轮全阴（登记）**：v5 键名常量+十进制编码 96 族；v6 纯 r4 编码×(K_ARGUS/K_ARX/IV/names/aid/App Store/ios/mssdk/ver)×SM3/SHA256/双哈希/手工 HMAC 168 组合 × 6-10 点全 0 命中——G 非教科书单发哈希（与"VM 平凡操作聚合"预判一致）。
- **★Stalker 首跑死锁（登记，改法在案）**：r232 钩子（sign() 内 attach 签名核+同线程 follow）→ 连基线签都 hang（app 存活）= RPC 线程自追踪重入死锁；下轮改 transform 仅编译 VM 区或外部线程驱动。
- **★交付形态新增可选项（台账级）**：既然 body=G(rand4) 与请求无关且 r4 为客户端自选随机——**离线批量采集 (r4, G(r4)) 对 + khronos XOR + b64 即可离线合成任意请求的 X-Ladon**（服务端无法验证 r4 新鲜度，推测可复用；需 e2e 判官验证）。
- 产物：`r240_randcheck.json`、`r241_randsrc.json`、`r243_grid.json`、`r244_gprobe.json`(+points)、`r245_stalker.json`（死锁记录）、scripts `tk_r240_randcheck.py`/`tk_r241_randsrc.py`/`tk_r243_grid.py`/`tk_r244_gprobe.py`/`tk_r245_stalker.py`、`tk_r242_battery5.py`、v6 电池（r244_gprobe_points.json）。
- **下个缺口（R246，按优先级）**：①**Stalker 修正版**（transform 限 VM 区/外部线程），确定性 sign 追踪 → G 指令级提取；②**(r4,G) 对批量采集 + e2e 判官**验证"预采对可复用"交付形态（若过→X-Ladon 实用级交付即刻成立）；③G 公式电池四轮（ARX 核 state40/key96 框架试喂）。

### R246-R249（2026-10-13 00:00→02:00）★★★X-Ladon 离线合成 e2e 判官通过（实用级交付成立）+ 采集配额现象 + Stalker 修正版打通

- **★(r4,G) 采集（r246_harvest.json，2026-10-12 纠偏）**：盘上落盘 **10 对**（首轮单会话；多会话续采至内存 17 对后因坏模式连续 26 失败被止、未落盘）。**单会话 ~10 签后劣化**；**会话 7 起 26 连坏（78 spawn 空转）→ 好路径疑似每 boot 配额制，前 ~6 好会话用尽后全坏**（R247 现象登记；恢复待设备重启验证）。与 R233-R244 受控点合并去重后 **23 对已固化 `artifacts/tk_ladon_table.json`**（跨会话跨 khronos 校验通过，R250）。
- **★★★e2e 复用判官三连发通过（r248_e2e_reuse.json）**：R0 原装四件套=200+err0+业务 JSON(379B)；**R1 仅换 X-Ladon=离线合成（预采对 r4* + R0 khronos 十进制 XOR + b64）→ 200+err0+同 379B 业务响应（正文未存档逐字节 diff，纠偏）**；R2 损毁 G 对照=200 但 **Content-Length:0 + Janus 转发形态（服务端验 h32 结构实证）**。**⇒ X-Ladon 实用级离线合成验证成立：预采 (r4,G) 对 + 任意 khronos 可合成服务端接受的 X-Ladon**（每对建议一次性使用；对子跨时间复用已证）。
- **★ARX 试喂终负（登记）**：state=r4 填充/key=r4 扩展 × 默认钥 4 框架 3 对齐全不中（输出对输入直通无混合）——G 与 argus ARX 核无关。
- **★★Stalker 修正版打通（r249_stalker2.json）**：单次 attach 签名核 + transform 仅 VM 区块 callout → **无死锁、签名正常出四件套**；捕获 145 块（CFF 机 0x26094c70 仅 4 次、map 0x26052xxx 22 次、274f 导入桩 38 次）。**覆盖异常（signcore/b64enc/fin 全零命中）成因未定**——2026-10-12 审计纠偏：此前"坏模式轻路径"为未验证推断；优先解释=追踪窗口/转录覆盖问题，需好模式下阳性对照校准（R250 计划）。
- 产物：`r246_harvest.json`(10 对)/`.log`、`tk_ladon_table.json`(23 对，R250)、`r248_e2e_reuse.json`、`r249_stalker2.json`、hooks `tk_r247_stalker2.js`、scripts `tk_r246_harvest.py`/`tk_r248_e2e_reuse.py`/`tk_r249_stalker2run.py`/`tk_r250_table_build.py`/`tk_sign_offline.py`。
- **下个缺口（R250）**：①设备重启 → 好模式会话 → Stalker 追踪确定性签 → G 指令级语义（defrag r86d 对照）；②G 公式 → X-Ladon ①纯算全链终章；③坏模式路径语义（r249 已有其块序）；④配额机制（好路径 per-boot 限量）取证。

### R250-R256（2026-10-12 午后）★Stalker 全迹打通 + 载荷页直读 r4‖h32 实证 + 机器区重判为「日志/追踪记录器」+ 双签差分

- **R250-R252 钩子边界（登记）**：①callout 无地址过滤全开 → JS 过载 script destroyed（11.7s）；②enc(0x260254AC)+signcore 双热钩 = 签时脚本毁灭（永久登记）；③events 模式 + follow JS 线程 = 死锁（RPC 持 JS 锁）；④单钩分相探针（R252）成为唯一可用形态；⑤窗口修正：0x26000000 起会漏 0x25FC/0x25FE 热区，**改为 [0x25E00000,0x27600000)**。
- **★★★R253 全迹（r253_trace_full.txt）**：180,813 块（含 idx 序）一次签全捕获；机器区（0x260946b4-0x26096130）两簇 idx 1-225 / 180686-180812；defrag 地址换算 = 运行时 − 0x120AF4000（多点验证）。
- **★★★R254 载荷页直读实证（r254_flow.json）**：机器区 156 块全寄存器采样 + 16 点位探针 + 8 页 dump。**载荷明文直读实锤：0x280c59040 = r4(4B, LE 存储如 `0a8c5121`)‖h32(32B)，与返回头解码逐字节一致**（本页为普通堆页，邻近分配含 'g_size:' 等 SQLite 串，勿混）；同页 0x280c59980 处 = X-Ladon b64 48 字符全文。**argus 载荷 226B@0x282d7f0e1（→b64 304 字符）首 32B 已存档**。探针还给出：runform/b64 生产者 0x26045E74 每签恰好 2 次 = argus(226B)+ladon(36B)，**ladon 推送 idx=179767（R253 同构锚点）**；0x260D6394 被调 10,712 次（x1=0x20 步长计数器）、0x260D733C 11,615 次（纯蹦床）、0x25FF3FA0 16,359 次（VM 派发）。
- **★R255 热力表（r255_funcmap.json）**：180,813 块里**只有 1,543 块落在 IDA 已识别函数**——179,270 块在未分析体（0x25FF 桶 93k=51.6%、0x260D 桶 67k=37.2%）；相位图：0-35k 混合（含 AES 16 次@30362-30494、0x2602 b64 相 25-30k）、35-45k 0x25FF 独占、45-150k 0x25FF/0x260D 交替巨相、150-175k 0x25FF 独占、末期回收。
- **R256 双签差分（r256_diff.json）**：机器区 156 块逐块寄存器 diff；**控制流 pc-mismatch=0**；数据首分歧 i=22 (pc=0x260949d0, x9:0x12|0x1a)；VM 寄存器组 {x9..x17} 自此携带两签差异。**判读保留**：与 R257 机器区重判（记录器）合并看，A 簇差分可能主要是**时间戳/名值记账而非 r4 数据流**（未定；待程序级模拟器判）。
- **★★R257 机器区重判 = 签名链上的日志/追踪记录器（两独立分工交叉）**：A 簇块语义 = 单例 getter×2 → worker → 表取 C 串（事件名）→ 串 ctor → **Cell{vptr, mode=1, 串, now_ms(gettimeofday→ms), 0, mod(10/0x2710)}** → ~string → 原子计数++；B 簇 = **registry 查询（x6="X-Ladon"）+ 8 provider 全拒 + 递归析构 + Cell 析构（elapsed→统计表/metrics flush）+ epilogue ret**；0x26094A38 = LR 读取 gadget（+0x34 隐蔽跳转）；节点派发 = 静态槽 0x18A8C20/C28（=0x26094920/0x26094918）「状态=代码指针」br，不查表。0x26069EEC=Cell ctor、0x260DB484=now_ms、0x25FE4F30=字符串析构（392 次=配对析构）、0x25FE4D34=字符串 ctor（2740 xref）、0x25FFD170/0x25FD1EFC=单例 getter、0x260C7364/0x260C681C=混淆分裂入口 stub。
- **★★R258d worker 反编译（r258_workers_decomp.txt）**：**0x25FF3FA0 = VM 主派发**（x27=VM 指令字；word[5:0] 主 opcode → 表2（文件 0x189CBD8）100% 命中 32705/32705；word[11:6]=二级（仅主 op 0x22 用）→ 表1 0x189CDD8；寄存器堆 [x21+idx*8] 带 XOR 白化；opcode 语义从 handler 码自动导出）。**0x260D5C54 = SM3 派生定制核实锤**（自建 T 表 0x79CC4519 + W 自展开 52 轮 + 64 轮压缩 + 32B 状态回写，置信高）；0x260D6394 = L→(块数, L mod 32) 硬化计数器；**0x26045E74 = b64 生产者**（(ptr,len) 记录 → b64 字符串对象；旧「runform 推送」判读作废）；0x260D733C = goto LR+4+x0 蹦床（全文件 87 份，无业务语义）。
- **★R257c G 电池 v7 全负（r258c_gbattery.json）**：**1790 构造 × 23 对 = 41,239 求值 0 命中**（标准/参数化 SM3 全族：10 编码×23 材料拼接、HMAC、改 IV(f(r4))、无 Davies-Meyer、改 T 常量、ARX 滑窗核、输出变换族），结构反推（差分/仿射/单步轮函数拟合 14,784 模板/字节关系）全否 → **G 非任何单发 SM3/ARX 构造，= VM 字节码程序产物**。
- **★★★R258e VM 字节码定位（r258e_vmbytecode_report.md）**：**字节码不在静态文件**（候选三区 opcode 密度≈随机基线；全文件扫描零命中）；**在运行时堆**：本次会话实测 5 段程序 `0x12713c160/0x127142100(签名链首个)/0x127144c00/0x127146700/0x12714afd0(S1 热环)`；**s1_prog 设备直读 blob 与迹 10819/10819 逐字一致**（代际跨会话同字节）；VM = **原 ARM64 函数逐 op 转写**的混淆层；新增反汇编器 `tk_r258e_vmdis.py`（已执行 op 100% 确定语义）；运行时自改码**不成立**（r-x 区 + 零执行 + 普通 C++）。
- **R258 设备脚本就绪**：`tk_r258_val.py`（最小 oracle 签 → 表外新 r4 的 (r4,G) 真值对，供模拟器验收）；`tk_r258_progdump.js/.py`（冷钩解释器入口 0x25FF3D90 的 x0=程序基址 → 一次签无洞 dump 全部 VM 程序）。
- 产物：`r253_trace_full.txt`、`r253_machine_A/B1_recon.txt`、`r254_flow.json`、`r255_funcmap.json`(+decomp)、`r256_diff.json`、`r258c_gbattery.json`、`r258_workers_decomp.txt`、`r258e_vmbytecode_report.md`、`r258e_vmdump_*.bin`、hooks `tk_r253_trace.js`/`tk_r254_flow.js`/`tk_r258_progdump.js`、scripts `tk_r255_funcmap.py`/`tk_r256_diff.py`/`tk_r257a_helpers.py`/`tk_r257b_clusterB.py`/`tk_r258c_gbattery.py`/`tk_r258d_workers.py`/`tk_r258e_vmdis.py`/`tk_r258_val.py`/`tk_r258_progdump.py`。
- **下个缺口（R259）**：①**r70 全迹反汇编 + G 程序定位 + Python 模拟器对 23 对验证**（进行中）；②命中后：程序洞补齐（progdump）→ `tk_r258_val.py` 表外 ≥3 组新 r4 验收 → `tk_sign_offline.py` 纯 G 升级 → e2e 终章；③未命中则回退 store-watch 数据流取证（R258 设计已备）。

### R259（2026-10-12 晚）★★★★SM3 压缩原语钉死（32/32 离线重算逐字一致）+ 核心调用全景 + r4 归属排除

- **★★★核心 0x260D5C54 语义终定 = 标准 SM3 压缩原语**（冷钩捕获 32 次调用，入口/出口 + 缓冲全读）：`out = SM3_compress(V, blk64)`——V=state 对象 +8..+0x28（LE u32 存标准 SM3 IV 数值）、blk64 = x1 处 64B 原始块（**BE 字加载、无填充、无长度**）、出 = 标准 64 轮 + Davies-Meyer CF（0x260D5FEC `eor` 写回 +8）、LE u32 存储。**离线 Python 重算 32/32 与设备逐字一致**（W 展开 ror17/25/9/17 = 标准 SM3；0x260D5E60 256B SIMD 预处理 + 256B 常量区；0x260D5D40 预建旋转 T 表）。⇒ 之前「SM3 派生定制核」升格为「标准 SM3 压缩原语」——所谓"定制"只是表化实现。
- **★★核心调用全景（r259_coreprobe.json，同 install）**：签名核线程=SM3(query 17B)✓M3-1、SM3(body 16×00)✓M3-2、SM3(sign_key 32B)、`compress(SM3(sign_key), [725c2433 80 00…])`（725c2433 = **sign_key 尾 4B**）；worker 线程=**设备参数 query 599B 的标准 SM3 链（10+1 块；state 对象 +0 计数=消息字节长 599）**、16B 二进制消息压缩 ×3、sm/k 系列重复 3 遍（`ROOT CA 1` 邻居串可见 = 报文与证书共存堆）。
- **★★r4 归属排除（关键负结论）**：r4 字节（两轮 ca8c7d4b/107cdd11 各测）**不在任何核心缓冲/状态/输出**中出现；全部核心输出 ≠ G；`compress(state∈{D,X1,X2,K,L1,Q,B,sign_key}, block=f(r4))` 全负；g-递推族（R69 公式变体×常量池×取段）对 **24 对真值（23 表+本次签）0 命中** ⇒ **核心链 = 纯 install 常量生产器；G 的 r4 注入在 VM 递推机（E 族）的 pieces 装填处**。
- **★r70 迹性质判定（agent）**：`r70_optrace.txt` = **replay 重放退化产物**（loading replay_used_20261010_061324 + unicorn 缺页伪影；E 环 197 vs live 203 = R62 同源；ladon/argus/gorgon not-found）——**G 不在重放迹中**；可用其做相位/ISA 分析，禁做装配结论。
- **★ISA 勘误（agent）**：op 0x20 立即数公式 bug——E/C 环体的「+0x21/+0x42」实为 **+1/+2 指针步进**（修正后寄存器盲校验 99.721%、零失配 94.27%）；E 程序结构 = 4×197 vcall 环 + **18 拍 × ~253 迭代纯递推环（0 CALL，含"字节写出"op 0x2c）**。
- **★run 级定性（r70 全迹 33,564 拍）**：B(153)=VM 入口装配（帧+全局表）；A(244 迭代)=**描述符解密 pass**（R23 递减、材料后向读，与 R70 台账一致）；C(~20)=小字节滚动；E(197/203 迭代×4 段)=S1（argus；s1_prog 设备直读 blob 逐字印证）；D 终段(205)=S2/装配——**四个签名各有其主，G 的独立递推环（253 迭代段）仍在 E 程序内**。
- 产物：`r259_coreprobe.json`、hooks `tk_r259_coreprobe.js`、scripts `tk_r259_coreprobe.py`、`r70_full_disasm.txt`（46,674 行）、`r258e_phase_map.md`、`tk_r258e_g_emul.py`、`tk_r258_val.py`、`tk_r258_progdump.js/.py`。
- **下个缺口（R260）**：①E 程序「253 迭代纯递推环」段语义提取（pieces 装填链 → 144B 级材料构造）→ G(r4) 离线圈闭；②`tk_r258_progdump` 取全程序无洞字节 + `tk_r258_val` 表外签；③设备参数 599B 串落盘（D 链可离线重放——install 常量固化）。

### R260（2026-10-12 深夜）★★E 机 100% 逐字节重建 + G 模板假说数学证伪 + R261 指针锁定（0x260463d0 链）

- **★★★E 机全解（r260_report.md / tk_r260_pieces.py）**：E 程序 = argus S1 实例（ladon 描述符在迹中 0 次）；「253 迭代环」= 日志伪影（op 钩只覆盖 12 个 handler，真实 = **23 拍 × 194 次**环）；闭式（同 R69 族）：`out[i+2]=(in[i+2]−((B^rotl8(A,1)^(i+2))−1))&0xFF`（A=out[i+1],B=out[i]）+ prologue/epilogue 特式；**寄存器 75,392/75,392=100.00% 盲校验、LD 算址 595/595、纯模型 197B 输出与解释器终态逐字节相同**。
- **★★G 模板假说数学证伪**：对判官 24 对逐偏移反解 pieces，**30/30 列随 r4 变化**（"静态常量模板+4B r4"必要求 ≤4 列）⇒ 该族彻底排除；G 亦非 r4 仿射（列熵饱和）。
- **★★R261 指针（重大）**：R93 台账「**ladon 生产算法实体 = 0x260463d0 链（4783 指令 defrag r93c 在案），cell→36B NSData**」——**已验证该链在 live 迹中执行**：0x2604xxxx 区 615 块，idx 2187→**179783**（=ladon b64 时刻！），含 `0x260456F0/570C/5728` **~40 迭代环**（×40-42）、`0x26046xxx` 7-8 迭代段、`0x260487E8/F8`（×15-16）。⇒ h32 生产线 = 该原生链（非 VM），静态料 `r93c_260463d0_defrag.txt`/`r101_prod_runform_defrag.txt` 在案，设备侧冷钩入口即可取 (r4 cell → 36B) I/O。
- 产物：`scripts/tk_r260_pieces.py`、`binary_analysis/ida_out/r260_report.md`。
- **下个缺口（R261）**：①读 0x260463d0 链 defrag + live 迹块序 → h32 读写点；②冷钩该链入口/cell 结构，捕 (输入 cell, 输出 36B) 与 r4 的关系；③g-pure 落地 → 24 对判官 → 表外验收 → e2e 终章。

### R262-R266（2026-10-13 凌晨）★★★★★h32 真机理全解：h32 = PLAIN ⊕ KS（不是"G 哈希"！）+ KS = LTC 密码链 [U(seed),U²(seed)] 设备逐字节闭环

- **★★★R262 冷钩流密码步进器（0x25FC7430/70F4，40 次/ladon 窗）**：捕到决定性现场——**一次调用的输入 = ASCII `"1791804263-466012054-1233"`（khronos-安装ID-aid），in-place 输出 = 完整 h32**！→ **h32 = PLAIN32 ⊕ KS32**，`PLAIN32 = ascii(str(khronos)) ‖ b"-466012054-1233" ‖ 0x07×7`（32B）。**这解释了 R237-R244 的全部观测**：他们定义的"G"实为混合约定——G[0:10]=KS[0:10]（密钥流）、G[10:32]=后缀⊕KS[10:32]；"h32[10:32] 请求无关"因明文[10:32]=常量（466012054/aid=1233/07 尾）。r4 → 密钥流。产物 `r262_cipher.json`（6 rec 全 ctx 544B + in/out）。
- **★★★R264（agent）密码链全解 + live 闭环**：前向 cipher 补全（15/15，且可由单张 S 盒自包含派生）；ctx 布局全解（key16@+0、eK@+0x10、dK 区@+0xF0=[eK40..43]‖InvMix(eK36..7)‖key、ks 缓冲@+0x1E4、游标@+0x1F4，6/6 live rec 逐字节）；key 扩展 `w4g=w4g-4^T_inv(w4g-1)^(rcon<<24)`（反 S 盒车道 6/6）；**KS32 = [U(seed), U²(seed)]**（U=以 dK 为键位的逆向块，6/6 rec 的 in^out 对拍）；**端到端：用捕获 (key,seed) 复算 h32 与 live 头部逐字节相同**；**seed = hex(md5(r4‖b"1233")[8:16])**（未钉任何 rand/时间的真实会话 64bit 精确命中）。产物 `tk_r264_g_pure.py`。
- **★★R265 冷钩 ctx_init（0x25FC6128）**：每签 ~7 个 cipher 实例，每实例 3 次 init = [key1=`f235af1928eca5aaba40394c0a126848`(常量)][key2=`c60b435f00c0f9d0919bc78fef1d95c0`=**K_ARGUS**][key3=ASCII 十六进制逐 call]。**key3 对三签分别 == hex(md5(r4‖"1233")[0:8])（两个签 r4=5b907b35/2fde2864 全部命中）**。
- **★★R266 终验（离线，金标准对拍）**：`ks32(ctxkey="7c13b9f118559168", seed=hex(md5(r4‖"1233")[8:16]))` **与 R262 live 密钥流 32/32 字节逐字节一致**（ks=7b867be5ce05a3c4b9c3c3cc1d9f436d9c91f6c0b962bac7853a709e15e2eead）→ 机理闭环。**唯一剩余未合格：R262 的 LADON 实例 key(`7c13b9f118559168`)的派生**（R265 的 key=md5[0:8] 全中，但 R262 该 key ≠ md5(该签 r4)[0:8]；2^32 × {LE,BE}×md5(X‖1233) 穷举 400s 超时未果；材料族候选全负）——注意 R234/R235 已逻辑钉死 key=f(rand#4)（其余 rand 钉不同值 h32 不变）。下一步=一次合并探针（同时钩 stepper+ctx_init，读 LADON 实例 key 随 2-3 签 r4 的变化）。
- **修正性说明**：R260 的「G 模板假说数学证伪」在真机理下重新理解——G(伪约定) = KS 的混合视图，非独立函数；R258c 电池全负同理（从未测"明文⊕密码流"结构）。
- 产物：`r262_cipher.json`、`r265_keyprobe.json`、hooks `tk_r262_cipher.js`/`tk_r265_keyprobe.js`/`tk_r261_ivread.js`、scripts `tk_r262_cipher.py`/`tk_r265_keyprobe.py`/`tk_r264_g_pure.py`（agent）/`tk_r264_ks_study.py`、`r264_report.md`。
- **下个缺口（R267）**：①合并探针定 key(r4) 派生（stepper+ctx_init 同钩，2-3 签）→ **G/h32/X-Ladon 全离线**；②全离线签名器换装（`tk_r264_g_pure` + `tk_sign_offline`）→ 表外 ≥3 组验收 → e2e 终章。

### R267（2026-10-13 凌晨）★LADON 实例 key 逐签定位（h32 匹配法）+ R266 「key=md5(r4)[0:8]」判读纠偏

- **合并探针（stepper+ctx_init 同钩，2 签 38 rec）**：9 条 LADON 明文步进（"khronos-466012054-1233"）+ 27 次 ctx_init。**以「PLAIN⊕ks == 头部 h32」逐签判定 LADON 实例的 key**：r4=4182ff03 → key=`edfc92bcc4df6328`；r4=efa03232 → key=`e94453382c1e565f`（R262 对照：r4=0cf6745e → `7c13b9f118559168`）。
- **判读纠偏**：R265 的 `key=hex(md5(r4‖"1233")[0:8])` 签名命中**属其它实例**（当时无 stepper，误认为 LADON 的）；R267 证明 **LADON 的 key ≠ md5(该签 r4)[0:8]**。三段（r4→key）样本在案（r267_merged.json / r262_cipher.json）。
- **已铁定不变**：h32 = PLAIN32 ⊕ KS32；KS32=[U(seed),U²(seed)]（U=LTC 逆块）；**seed = hex(md5(r4‖"1233")[8:16])**（(key,seed)→ks 32/32 金标准对拍通过）。**且 R233「同 r4 跨 6 会话同 h32」逻辑上要求 key=f(r4)** —— 派生式未匹配（md5 变体/盐/嵌套/aid 形态全负）→ 待定。产物 `r267_merged.json`。
- **下个缺口（R268）**：①pin-only-rand#4 对照（两 key 两 r4，其余 rand 全钉）→ 判 key 是否=f(r4)（预期是）；②若 =：以更多 (r4,key) 样本 + 周边 md5 调用捕获反推 KDF（或 key=E_install 直接生成）；③换装全离线签名器 → 表外验收 → e2e 终章。

### R268-R272（2026-10-13 凌晨）★★★★★主线完成：X-Ladon 全离线圈闭（24/24 + 表外 3/3 + e2e 终章）

- **★★★R268 钉针对照（决定性）**：rand 全钉、仅 rand#4 = 0x11111111/0x22222222/0x33333333 三签 → LADON 实例 key 三个全不同（`e3ac970f…/034b1e09…/2b632360…`）⇒ **key = f(r4) 实证**（R233「同 r4 跨会话同 h32」的机理基础）。randvals 逐调用回读确认钉针生效。
- **★★★R269-R270 根因与终解**：此前 key 派生"对不上"= **两处形态假象**：①cipher ctx 的 key 存储 = 输入 key 的**逐 2 字节半字节反转**（nibrev）——反转回去后三组样本全 = `md5(r4‖"1233")[0:8].hex()`；②r246 采集脚本把 r4 记为 `'%08x'%int`（整数字形），其余批次为原始 LE 字节——按形态无关解码后全兼容。**最终公式（全设备实证）**：
  ```
  M = md5(r4_raw(LE) ‖ b"1233");  key = M[0:8].hex()（nibrev 形态入 cipher）;  seed = M[8:16].hex()
  KS32 = [U(seed), U²(seed)];  PLAIN32 = ascii(khronos)‖"-466012054-1233"‖07×7
  h32 = PLAIN32 ⊕ KS32;  X-Ladon = b64(r4_raw ‖ h32)
  ```
- **★★★终审 24/24 逐字节**（tk_ladon_pure_final.py 自测：r233/r234/r235/r237/r243/r244/r246/r259 全部来源含跨会话）。
- **★★★R271 表外验收 3/3**（任意新 r4：a7ddaf00/0768bb57/56779c78，h32 与整条 X-Ladon b64 全部逐字节一致）。
- **★★★R272 e2e 终章**：oracle(Gorgon/Argus/Khronos) + **纯算 X-Ladon（自选 r4=deadbeef）** → 真实请求 → **200 + Bd-Tt-Error-Code:0 + Tt-Ticket-Guard-Result:0 + Content-Length:379**（与 R248 基准同构）→ **X-Ladon ①纯算 + 服务端验收完成**（artifact `r272_e2e_final_20261012_203306.json`）。
- **主线交付物**：`scripts/tk_ladon_pure_final.py`（任意 r4+khronos 全离线合成，24/24 自测内置）；`scripts/tk_r271_accept.py`（表外验收器）；`scripts/tk_r272_e2e_final.py`（e2e 终章器）；台账 R250-R272 全档。
- 说明：R237-R244 旧「G 哈希」约定 = 本公式的观测等价视图（G[0:10]=KS[0:10]、G[10:32]=后缀⊕KS[10:32]），`G_from_ks` 保留互操作。

### R273（2026-10-13）★签名器优化（X-Ladon ①纯算接入）+ WS 头 X-Cylons 侦察（求实分级）

- **★tk_sign_offline.py 终版升级**：x_ladon 改走 ①纯算（tk_ladon_pure_final；r4 支持任意值/缺省随机 4B），表仅保留互操作；selftest **纯算复现 19/19**（r237 阶梯/r243 网格/r235 样本全量，不再受表内 r4 限制）。
- **WS 侦察（需求样本 artifacts/wss参数处理.json，第三方来源）**：Sec-WebSocket-Key=`Nctq24NIcu3GqwOHInVp/g==`（解码 16B，标准 RFC6455 随机 16B 形态；服务端仅用其算 Accept，不校验随机性）；**X-Cylons=`mQkPXl+COfeImPc0CrrvAUfr`（24 b64 字符 = 18B = [2B‖16B]，与 X-Argus 信封同构 ⇒ 算法生成、非纯随机）**；X-SS-DP=1233=aid。社区确证：X-Cylons = MSSDK 的 websocket 握手安全头（与 X-Argus/Ladon/Gorgon/Khronos 同族）。
- **本机取证边界**：已知密钥族（K_ARGUS/IV_ARGUS/f235）逆向解密该 16B 块全为随机形态 ⇒ 密钥/明文域为 WS 专用；运行期内存扫描（tk_r273_wsprobe，模块运行期页含解密后的 "Sec-WebSocket-Key"/"frontier" 明文）**未发现 "X-Cylons"** ⇒ 本机当前（未登录、无 frontier 长连）不走该路径；且样本头有伪造迹象（iPhone10,3+iOS 26.6.1 组合不存在、url os_version=14.2 与请求 26.6.1 矛盾）。**X-Cylons 闭环所需：登录态 frontier WS 的 2+ 组同族样本与生成现场（与 X-Ladon 相比缺"多组样本+钩现场"两步）。**
- 产物：`hooks/tk_r273_wsprobe.js`、`scripts/tk_r273_wsprobe.py`。

### R274-R277（2026-10-13）★WS/推送链 ObjC 面打通 + ida-pro-mcp 接管静态深挖（X-Cylons 判型）

- **★tk_sign_offline 优化完成**：X-Ladon 走 ①纯算（任意 r4，缺省随机）；selftest 纯算复现 19/19。
- **WS/推送链 ObjC 面全景（运行期）**：`TTKCPushManagerPlugin` 44 方法全枚举（`buildPushConfig`/`startConnection`/`autoConnectIfNeeded`（高频，钩即毁脚本，登记）/`varifyThatParamsAreLegal:`/`sendMessage:…`）；`TTKConnectionConfigurationServiceImpl`={webSocketURLs, appKey, fpid}（对样本 url 的 access_key/fpid）；TTKConnectionManager。
- **★★IMP→文件 VA 锚定法**（R276，6/6 字节指纹命中）：buildPushConfig=0x26768790、startConnection=0x26768558、varifyThatParamsAreLegal:=0x2676941C、webSocketURLs=0x14815DB0、appKey=0x26F1A05C、fpid=0x26F1A038。
- **★ida-pro-mcp 接管（用户建议采纳）**：MusicallyCore 实例开在 port 13338（常驻）；define_func+Hex-Rays 已出 buildPushConfig 反编译（配置对象构建链：TTKConnectionUtil/TTKConnectionConfiguration/TTNetworkManager/TTKAccountSessionXTTToken+block）。选择子引用槽（`_D_objc_selrefs`）在文件里=空（dyld 运行期填充）→ 命名需配一次运行期槽读取。
- **X-Cylons 判型（求实分级）**：①形态=18B=[2B‖16B]（X-Argus 信封同构）⇒ **算法生成、非随机串**（社区佐证：MSSDK WS 安全头）；②该串在**整个 App 包（3368 文件）+ 二进制（全文件含 UTF-16/交错扫描）零存在**，运行期模块页亦无 ⇒ 由**服务端配置/登录态门控**（TNC 配置 `frontier_urls`+`hs_open:1` 在案；样本头伪造成分在案：iPhone10,3+iOS 26.6.1 组合不存在）；③本机 guest 态（容器/组容器无 TNC 缓存）不产生该头 ⇒ 闭环需登录态 WS 实连样本（超出当前约束，登记）。
- 产物：`r276_impmap.json`、`tk_r276_impmap.js/.py`、`tk_r273_wsprobe.js/.py`、`tk_r274/275_pushprobe*`；IDB 新增函数：0x26768790 等 6 个（仅内存，未写库）。

### R278-R283（2026-10-13）★WS 栈身份全链 + X-Cylons 支线主战场定位 + 设备态阻塞

- **★★WS 栈身份（层层剥开）**：应用内两套 WS 实现并存——① **SwiftNIO/NIOWebSocket**（`NIOWebSocketClientUpgrader` 及上游字段 supportedProtocol/requiredUpgradeHeaders/**requestKey**/maxFrameSize/…，后者 = Sec-WebSocket-Key 生成闭包，默认随机 16B）；② **SocketRocket（SRWebSocket）**，其实体在 **`AAWEBootChecker.framework`**（8.8MB——此前 IPA 扫描因 >8MB 阈值漏过；已提取 `binary_analysis/AAWEBootChecker.bin`）。IM 侧 = `IESIMLongConnectionClientUnderlayingWebSocketImpl` + `TIMLongConnectionClient` + `IESIMSuspendWSConnectionChecker`（MC 内）；`TIMLogEventNetworkWebSocketRequest(initWithRequest:bizID:)`（MC）= 每 WS 请求一条日志事件（**携带 NSURLRequest → 最佳活体捕获靶**）。
- **★判型维护**：X-Cylons=算法信封（18B=[2B‖16B]）；**"Cylons/frontier/X-SS-DP" 在 AAWEBootChecker.bin 亦零命中**（该框架=纯 SocketRocket）⇒ 应用头注入点在 MC 侧（或被服务端配置门控）；配置面全为服务端下发（TNC `frontier_urls`/`hs_open` 实测）。
- **★设备态阻塞（对照实验定性）**：spawn 后应用在 **~16 秒自杀**（`detached:process-terminated`，无崩溃报告）——**零钩子对照同样发生** ⇒ 与钩子无关；与重启前可维持数分钟的长会话（R259-R272）对照 ⇒ 判定为**重启后设备处于锁屏**、spawn 应用在后台被系统快速回收。**解锁设备并保持亮屏 = 本轮唯一人工阻塞点**。AAW 框架内联钩（SRWebSocket init）风险另记：挂在 AAW 上时机早于其自检窗、观察期内即断（登记为疑点，未定性）。
- **★静态线**：idalib 直连跑 R283（"initWithRequest:bizID:" 字符串→selref→调用点→反编译 = WS 请求构建现场；SRWebSocket 类引用点）——后台执行中。IDA MCP 在 MusicallyCore 实例上曾成功（buildPushConfig 反编译 + 6/6 IMP 文件 VA 锚定），实例重启后暂不可用，改用 idalib 直连。
- 产物：`AAWEBootChecker.bin`、`r278_wscensus.json`、`r279_wsmethods.json`、`r280_imgprobe.json`、`r281_srhook.js/.py`、`r282_timws.js/.py`、`tk_r283_static.py`。

## R280–R297 账号注参主线（2026-10-12 设备本地 06:30–07:25 / 主机 21:30–22:25）
- **真容器锁定**：App 活动容器 = `346B69C4-A23F-4084-BB03-37CC92E0E22E`（metadata 指向的 55976ED6 为空壳；`tk_r289` IO 探针证实 App 全程写 346B69C4；Library/Cookies 7,502→23,876B 动态落盘）。
- **安装形态**：`swiftMetalIO.app` 重签包（假 UUID 容器 E5F6A7B8-…0001 / 壳 53KB 链 MusicallyCore / 注入 libswiftMetalIODylib+libcycript+RevealServer）；`signall.sh` 用 `ldid -S` 无 entitlements → keychain 全 -34018。**已补签**：application-identifier=MJ797D8U6F.com.zhiliaoapp.musically + keychain-access-groups=[MJ797D8U6F.com.chainlogin, MJ797D8U6F.com.zhiliaoapp.musically, MJ797D8U6F.*] + get-task-allow（备份 /tmp/TikTok.stub.bak）。
- **注入落地（可复现）**：161 cookies（23 项 × 7 域，NSHTTPCookieStorage；sessionid×28/msToken×7 落盘）；keychain `skg_tokens`=xTtToken(365B 读回逐字节一致)、`TTInstallKeyChainService/kDeviceIDStorageKey`=7686832501034173966(19B 一致)。
- **keychain 三坑归档**：①健名=短码(class/svce/acct/agrp/pdmn/m_Limit/r_Data/v_Data)；②r_*/返回标志必须 NSNumber/CFBoolean（字符串→-50）；③v_Data 必须 NSData；④`account.historyLogin.data` 需 sync=true 才命中（iCloud 同步项）。
- **登录态**：注入态已被 App 加载（次启 cookies-before=161）但 UI 未翻转（仍注册页）→ 缺口=skg_tokens 真实结构/账号表条目；下一步=App 内真实登录一次（account.json name_pwd）+ 挂 `tk_r289_kcprobe.js` 抓登录链真实写入形状。
- **20s 暴毙排查**：外部 SIGKILL（无报告、exit 家族零触发、launchd/SB/RB/watchdog kill() 零命中、无瞬时子进程）；**07:18 SpringBoard 重启后自愈**（实例存活 2min+）；r295/296b 命中的 launchd `__kill(-pgid,15)` 均为自家 SSH 会话清理噪音。
- **新增工具**：`tools/vnc_min.py`/`vnc_seq.py`（RFB 截屏+输入，5901 无密码）、`scripts/tk_attach_run.py`（通用 attach 运行器）、`hooks/tk_r289_kcprobe.js`/`tk_r293_inject2.js`/`tk_r294_kcread.js`、`docs/ACCOUNT_INJECT_LINEAGE_7571943621404066837.md`（谱系+透析值交付）。
- **真实登录尝试（07:25–07:30）**：注册→登录→邮箱页签→用户名→继续已走通；交互期 ~30s 外部击杀反复打断密码步；r288c（exit 钩+no-op 拦截）证明死亡非 App 自退（零钩触发）；一键脚本 tools/tk_login_chain.sh 已固化。

## R298–R301 登录复判 + X-Argus 采样（2026-10-12 设备 07:31–07:52 / 主机 22:31–22:52）
- **干净复判（零挂载）**：用户手动操作**同样闪退**——且无崩溃报告/无 WebKit/Jetsam 报告 ⇒ 击杀与注入工具无关，指向**魔改安装/设备环境面**。用户确认该包"魔改过、从未登录使用过"。
- **魔改包拆解要点**（R280 起）：

| 注入件 | 大小 | 性质 |
|---|---|---|
| `libswiftMetalIODylib.dylib` | 144KB | 团队 "jin" 自建（Mac 路径 `/Users/jin/Desktop/TK43.8.0/…`），LLDBTools 式运行期探测；**壳唯一直接加载的注入件** |
| `libcycript.dylib` (+.cy/.db) | 2.3MB | cycript 运行时（由上一件加载） |
| `RevealServer.framework` | 2.9MB | UI 调试服务器（+load 即启动 USB 广告器，实测在案） |
| `libswiftMetal.dylib` / `libswiftMetalKit.dylib` | 59KB/56KB | 同族（未被壳直接加载） |
- 原始打包 `swiftMetalIO.app.tar`（719MB, Oct 9 02:13）与安装流水线 `signall.sh`（55 个 Mach-O 裸 `ldid -S` 无 entitlements）均在设备 `/var/jb/tmp/` 在案。
- 备份与工具就位（待"重打包修复"支线）：原注入件备份 `/tmp/libswiftMetalIODylib.dylib.orig`；设备侧 clang 可用；主二进制已补签 entitlements（备份 /tmp/TikTok.stub.bak）。
- 新增：`hooks/tk_r300_jbprobe.js`（越狱检测面探针）、`hooks/tk_r299_wsgrab.js`（WS 握手抓取）、`scripts/tk_probe_watch.py`（重挂式 watcher）。
- **X-Argus 采样（R301）**：自愈采样器 `scripts/tk_r301_argus_session.py`（跨实例自动重试 + SSH 自拉起 + 逐签落盘）成功：2 个完整会话 × [S1 同 URL count=10 连签×5 + S4 count=11/12 + S3 POST] = 18 条 → `artifacts/r301_argus_session_20261012_225026.json`（每签含四件套头 + randlog(~9 事件) + 密算核 state48B/key96B/out48B）。
- **新观察（待收官裁决）**：count=10 连签 b64 长度 280→304→324（210→228→242B）随会话"预热"增长 ⇒ 旧"count→长度"三档律需重查（疑含会话计数器维度）。
- Argus 收官分析（终版 `tk_argus_pure_final.py` + 表外验收 + 文档附录）交专家代理进行中。

## R301 收官：X-Argus 终版（专家代理，2026-10-12 主机 22:52–23:05）
- **长度律勘正（旧三档作废）**：长度与 count 无关；三族 F-A/B/C = 210/226/242B 由**会话累积态**决定（sess1 连签单调爬升、sess2 断点后回落再爬升）；count=10 同时出现在三族（决定性反例）。
- **新增①可纯算（21/21 逐字节）**：R-2 `wvar=LE(rand#2)[2:4]`（与 head2 同抽高半）；R-4 `KEY96[32:36]=LE(rand#2)`（13/17 命中）；R-5 `tail18=X‖wvar‖Y‖L`，`L=16-|X|=|Y|+1`=族标记、wvar 偏移=16-L（22/22）。R-1/R-3 复核（head2/rand3/tail-count 规则）。
- **pieces 层**：R73 关系复验 195/195；**frame 明文可离线直读**（frame=reverse(pieces⊕state)，与 protobuf f2/f4/f5/f6/f8/… 逐字段吻合）；`state` 闭式仍未得（8 类递推电池全负，须逐签产生）。
- **终版 `scripts/tk_argus_pure_final.py`：VERDICT ALL PASS** —— T2 旧 4 签 4/4；**T3 R301 新 18 签 18/18 逐字节 + 随机源预测 17/17**；T4 族/tail/wvar 不变式 22/22；T5 frame 关系 195/195；T6 KEY96 13/17；**表外验收 (R301-15/16/17, 未参与拟合) 三签全部逐字节复现**。
- **能力边界（诚实表述）**：给定会话材料(pieces+seeds/head8/tail18)+本签 rand#2/#3 → **任意族 210/226/242B 逐字节可算（22/22）**；仅给 (url,params,khronos) → 尚不可；残项 M1 head8 / M2 state(装填部 f1) / M3 帧会话计数域+设备帧+8B / M4 tail X/Y 段（同源），需 op-trace 全寄存器对账或 (frame,pieces,state) 三元组一次捕获。
- 文档：`docs/ARGUS_ANALYSIS.md` 附录 A（勘正/规则表/覆盖度矩阵/holdout/未闭项/验收命令）；`docs/SIGNATURE_LINEAGE.md` §5 注记。

## R302 收尾（2026-10-12 主机 23:06–23:32）
- **魔改包 A/B（注入件惰化）定论**：libswiftMetalIODylib 替换为 33KB 空转 dylib（原件双备份 /var/jb/tmp/kit_orig.dylib）→ App 可正常启动，但**空闲存活 ~1.5–2min、交互期 ~15–28s 被杀——与原件完全同型**（证据：vInert3 t+4.6=注册页前台 / t+17.2=已回桌面）⇒ **调试注入件（cycript/Reveal/swiftMetalIO kit）不是击杀源**；原件已按字节还原（144,448 ✓）。壳的未定义符号（_awemeMain / TTKOrbuUIApplication / _newDataflowId / objc_setHook_getClass）由 MusicallyCore/libobjc 提供，与 kit 无关。
- **Argus 残项捕获（R302）**：arena 绝对地址（0x22000_xxxx，系 replay 快照地址空间）实读失败；内容搜址（"466012054" / "v05.02.03-ov-iOS"）在 rw- 全域 0 命中 ⇒ 与 R67「瞬态缓冲三连 blocker」一致，**该采捕面封存**（替代路径=装填现场 HWBP / 0x171 冷启动抓态，规格在案）。R301 的 arxcalls（state48/key96/out48）已供离线分析。
- **X-Argus 最终状态（主线收官）**：`tk_argus_pure_final.py` **VERDICT ALL PASS**（T2 旧 4 签 4/4、T3 新 18 签 18/18+随机源预测 17/17、T4 22/22、T5 195/195、T7 M2 链 vs trace OK）；**holdout 3/3 逐字节**；装填 pass 全映射（余 1 子算子 X_k）；残项 M1-M4 逐项含捕获规格（ARGUS_ANALYSIS.md A.7）。

## R303-R304 真杀手定案（2026-10-12 主机 23:33–23:50）
- **机制捕获（定案）**：syslog 抓到 `runningboardd: [application<com.zhiliaoapp.musically>:49764] termination reported by launchd (23, 100655, 9)` + `SpringBoard: status:<RBSProcessExitStatus| domain:guard(23) code:0x1892f>` ⇒ **RunningBoard guard 域（启动看门狗）以 SIGKILL(9) 格杀**，发生在启动后 ~18s；触发条件 = **App 从未完成启动/激活**（launch 未完成 → 20s 允许额耗尽）。
- **历史之谜全解释**：① 信号哨兵零触发 = SIGKILL 不可捕获（非 SIGTERM）；② 无普通崩溃报告 = guard 格杀+本机 CrashReporter 有 coreservd 干预；③ **uiopen 启动的实例"从不前台"且必死 ~15–25s = 未激活→看门狗格杀**（点击启动的实例可活 1.5–2.5min）；④ 交互期死亡 = App 启动期长时间卡烧（农场 cpu_resource 90s+ 高负载在案）与场景更新失败（`FBSceneManager update failed`）叠加。
- **启动卡住物证**：死前 5s `TikTok(MusicallyCore): handshake failed; net_error -100 (CONNECTION_CLOSED)`；设备出口 = Nextin(Clash 系)/ProxyTunnel VPN（utun3, 198.18.x）；**旧代理机 192.168.1.6 已彻底下线（7892/22 均闭）**。
- **修复路径**：1) 设备侧 Nextin 换/刷新节点，验证 WAN 出口 → 修复启动网络握手；2) **工具纪律：只用点击启动（激活），禁用 uiopen 作为 TikTok 启动方式**；3) 之后重试登录（注参链路已就绪）。
- **A/B 存档**：注入件惰化实验（libswiftMetalIODylib→33KB 空转，原件已还原）排除调试件；卡死数小时的 sysdiagnose(40292) 已清理；SpringBoard 今日多次被重启（无崩溃报告，疑似人为/工具），每次重启清空常驻进程。

## R306 重打包修复（2026-10-12/13 主机 23:5x–00:30）—— JIT entitlements 恢复（实质突破）
- **真因（第2层）拿到**：KVM 抓到一份真崩溃报告 `TikTok-2026-10-10-052602.ips`：`EXC_BAD_ACCESS/SIGBUS + KERN_PROTECTION_FAILURE @0x126bc0000`（VM_ALLOCATE r-x 匿名可执行区 = **运行期生成代码/JIT 页**）。bundle 内留存的 `archived-expanded-entitlements.xcent`（他们原始签名意图）含 **`com.apple.developer.kernel.extended-virtual-addressing`**（+`increased-memory-limit`、完整 keychain 组含 chainlogin、applinks、groups 等）——**而 signall.sh 的裸 `ldid -S` 把这些全抹掉了** ⇒ JIT 页不可执行 → SIGBUS。
- **修复**：`artifacts/account_inject/tk_ent_full.xml`（按 .xcent 重建全量 entitlements）+ `ldid -S/tmp/tk_ent_full.xml <app>/TikTok`（原件备份 `/var/jb/tmp/TikTok.stub.pre_fullent.bak`）。
- **修复生效硬证据**：重签后启动日志出现 `RunningBoard: Calculated state ... running-active (role: UserInteractiveFocal)`（此前永远停在 launch 态被 guard 格杀）；重签后**再无 JIT/崩溃报告**；App 可导航到「登录 TikTok」页并响应交互；StoreKit 网络请求 200（出口正常）。
- **仍存残留**：部分实例仍在 ~25–40s 退出（无报告，性质未再定）；实例亦出现 38s+ 存活。"点登录闪退"随启动窗口拉长而缓解。
- **交付（给农场流水线）**：`signall.sh` 必须改为 `ldid -S<tk_ent_full.xml>`（或直接复用 bundle 内 .xcent），否则每台设备上该包都会吃 JIT SIGBUS。

## R307 修复后复测（2026-10-13 主机 00:26–00:30 / 设备 09:26–09:30）
- **启动层确认过关**：重签后启动日志出现 `scene content state changed: ready` + `Scene action [Logical Activate] completed with success` + `RunningBoard: running-active (UserInteractiveFocal)`（修复前 scene 永远 notReady → guard 格杀）。
- **退出钩复测（51273）**：全部 10 钩+exit no-op 武装，死亡时 **零退出调用**（仅 syscall 噪音：boringssl/ImageIO csops、AAWEBootChecker access）⇒ **仍是外部 SIGKILL**（非 App 自退）。
- **★网络面实锤**：死前 +9s 起 `TikTok(MusicallyCore) ssl_client_socket_impl handshake failed; net_error -100 (CONNECTION_CLOSED)` 连发 6+；**同一时刻 Apple 官方服务（StoreKit/inappcheck）StatusCode 200 正常** ⇒ **设备通用出口 OK，但 TikTok 域的连接被代理侧掐断**（Nextin/Clash 当前节点/规则对 TikTok 不通；旧代理机 192.168.1.6 已死）。此点卡死登录，属用户侧基础设施，待其换节点/恢复旧链路。
- 结论链：JIT entitlements（已修）→ 启动完成；网络（待用户修）→ 登录；外部 SIGKILL（未定名，疑与网络守护同源，修网后复测）。

## R308 登录态恢复（2026-10-24 设备 21:09–21:12 / 主机 21:09–21:12）——真因=容器 UUID 已变，替换写进废弃容器
- **现象**：按 10-20 同一套 `import_cookie_pkg.sh` 文件替换后，App 始终未登录（`NHAccountUserManager.isLogin=0`、`AWEUserService.isLogin=0`），但 10-20 当时同样操作后是真登录态（X-Cylons 前置条件成立）。
- **真因**：App 的数据容器在 10-20 之后**已变更**。`import_cookie_pkg.sh` 里硬编码 `C=/var/mobile/Containers/Data/Application/FB68B945-…`，而当前 App 实际容器是 **`D67B570C-92F0-462C-99E8-1F6F835DF7DE`**（Frida `NSHomeDirectory()` 实测）；`grep com.zhiliaoapp.musically …/.com.apple.mobile_container_manager.metadata.plist` 只命中 FB68（旧容器残留），但 App 运行态 home 已指向 D67B。文件全部写进旧容器 ⇒ App 完全不采纳（内存 cookie jar 只剩 7 条游客 cookie、Cookies.binarycookies mtime 不变）。
- **修复**：把导入目标改为真实容器（按 Frida 实测 home 或 metadata 归属判定），重跑替换 + `killall cfprefsd` + 冷启动。
- **修复生效硬证据**：冷启动后 Frida 读 App 账号 API：
  - `NHAccountUserManager.isLogin = 1`，`-user` = `NHAccountUser`（userID 7572008006734627861，avatarURL 为 tiktokcdn 签名 URL，extraValue.logid 为启动时新 logid、status_code=0）
  - `AWEUserService.isLogin = 1`，`currentLoginUser.nickname = 傅知珩`、`userID = 7572008006734627861`
  - App 内存 cookie jar = 161→168 条（含 `sessionid=fc0521ed…`/`sid_tt`/`uid_tt`），UI 出现登录态英文界面（Following/For You、Inbox 角标、Repost to followers）
  - 杀进程冷重启后仍为登录态（`isLogin=1`）
- **坑位归档**：
  1. 不要硬编码容器 UUID；用 `grep -l "com.zhiliaoapp.musically" /var/mobile/Containers/Data/Application/*/.com.apple.mobile_container_manager.metadata.plist` 只能列出所有历史容器，**不代表当前活动容器**；以 Frida `NSHomeDirectory()` 或 `ls -la <container>/Library` mtime 判定。`import_cookie_pkg.sh` 已改为自动探测（环境变量 `C` 可覆盖）。
  2. 删除容器内 `Library`/`Documents` 目录会触发 installd 重建新容器（本次曾误清 FB68 导致 D67B 出现，反而暴露了真容器）。
  3. 登录态判定用 App 自己的 API（`NHAccountUserManager.isLogin` / `AWEUserService.isLogin` + `currentLoginUser`），不要用"For You 信息流"（游客也显示）。
- **产物**：`artifacts/login_restored_20261024.json`（probe 原始返回）、`artifacts/real_container_import.png`（登录态英文 UI）、`artifacts/logged_in_persist.png`（冷重启后 UI）。

## R309 登录态 frontier WS / X-Cylons 真实握手（2026-10-25 设备 11:53–11:59 / 主机 11:53–11:59）
- **前提**：R308 已恢复真实登录态（`NHAccountUserManager.isLogin=1`、AWEUserService nickname 傅知珩、cookie 161–168 条）。
- **抓取方法**（新增 `scripts/tk_frontier_ws_capture.py`）：重启 App → 2.5s 内 attach → 挂 `hooks/tk_frontier_capture.js`（BDUGFrontierManager/TTPushManager ObjC 钩子 + 所有导出 SSL_write/SSL_read 模块明文抓包）→ 阶段 A 等 90s；无 `/ws/v2` 时进入阶段 B：挂 `hooks/tk_ws_observe.js`（MSSDK 签名槽，MusicallyCore base `0x124b44000` + `0xE3B7040`）并 `TTPushManager stopConnection` 强制重连，收集 45–60s。
- **抓取结果**：`artifacts/frontier_ws_capture_20261025_115317.json`，`/ws/v2`+`X-Cylons`+`access_key` 命中 **43 次签名事件**，去重 **37 组 (query, token)**。真实握手 URL（节选）：
  `wss://frontier.tiktokv.com/ws/v2?aid=1233&device_id=7687495845939906062&access_key=6f65f0bda135b22d23721af1da72c8bc&fpid=9&sdk_version=3&...&iid=7687498148381656839&...`
  签名头仅一条：`X-Cylons: <18B→24char base64>`（WS 握手不带 X-Argus/X-Gorgon）。
- **纯算验证**：用 `xcylons.py` 的 `xcylons(query, tprime)` 对 37 组逐条复算，**37/37 全中**，且每条 `tprime == 抓包秒级时间戳`（delta=0，设备时钟与主机一致）。样本归档：`artifacts/frontier_ws_real_samples_20261025.json`。
- **端到端重放（决定性）**：新增 `scripts/tk_ws_replay_net.py`，在 PC 侧走 Clash 代理（127.0.0.1:7892）用**同一个抓包 query + 当前 t' 纯算 token** 发起 WS 升级握手：
  `HTTP/1.1 101 Switching Protocols`、`Handshake-Msg: OK`、`Handshake-Status: 0`、`Handshake-Options: ping-interval=30`、`X-Frontier-Logid: 021792900750304fdbddc53002f01420000000000000032522537` ⇒ **服务端接受离线计算的 X-Cylons**。产物：`artifacts/ws_replay_net_20261025_115910.json`。
- **结论**：①`access_key=6f65f0bda135b22d23721af1da72c8bc` 是服务端下发的 frontier 配置项（TTPushConfig.appKey），非客户端生成；②X-Cylons 完全可离线纯算（37/37 真实样本 + 重放 101）；③frontier 长连依赖登录态与 TNC `frontier_urls=["wss://frontier-va.tiktokv.com/ws/v2"]`（实际 host 重写为 frontier.tiktokv.com）。
- **新增交付**：`artifacts/frontier_ws_deliverable_20261025.json`（汇总：抓取/验证/重放/结论/脚本路径）；脚本 `tk_frontier_ws_capture.py`、`tk_ws_wire_grab.py`、`tk_ws_replay_net.py`。
