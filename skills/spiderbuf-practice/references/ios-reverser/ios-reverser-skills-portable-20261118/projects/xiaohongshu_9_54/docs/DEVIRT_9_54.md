# DEVIRT_9_54 — 小红书 9.54 TITiny sign-core 去平坦化 + unicorn 整核复现

> 项目：`projects/xiaohongshu_9_54`；目标：`binary_analysis/discover.954.bin`（sha256 `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89`，arm64 thin，bundle `com.xingin.discover` 9.54 / 9540813）。
> 作者：teammate devirt954（task-8）。所有结论按证据级别标注：A=逐字节/指令级验证；B=多源一致推断；C=待验假设。
> 设备动态数据来源：Lead 统一安排的一次性只读 oracle 窗口（`artifacts/oracle_d/`），本任务不连设备。

---

## 0. TL;DR

1. sign-core = `0x1035b9f8c` … `0x1035c9000`（约 126KB），**dispatcher 平坦化**已完全解出并重建为 989 节点的 CFG：解码公式 = `target = fixup(slot[0x11472af00 + idx*8]) + 0xFFFFFFFFF2466780`（普通 64 位加法）。CFG 产物 `binary_analysis/devirt954/cfg.json`（989 nodes / 396 dispatch sites / 923 reachable / 1372 edges，7/7 dispatch 跳转与真实执行一致）。
2. `scripts/devirt/emu954.py` = 可复用的 arm64 unicorn 仿真框架（全段映射 + dyld chained-fixup 重打 + libc++/objc/zlib/dispatch shim）。**整核可从入口跑到 epilogue 0x1035c7708**：7981 blocks / 1.6 s。
3. A 窗记录（ms=1794116887343）实测：**x-mini-sig / x-mini-nsig / x-mini-mua / x-mini-gid 逐字节 MATCH**（在材料注入桥下，见 §6）；**x-mini-s1 仍 DIFF**，根因已定位为 **VM(WASI) 运行时实例未构造**（§7）。
4. 签名构造公式已由真机帧 + corpus 双端验证：
   - `P1 = METHOD+"\n"+path+"\n"+query+"\n"+sha256(body).hex()+"\n"+mua_full`
   - `sig = lane16 || sha256(P1)[16:32]`（lane16 = lane 引擎输出前 16B）
   - `P2 = P1+"\n"+mua.m+"\n"+mua.n+"\nS2"`；`nsig = nsig_lane16 || HMAC(nk,P2)[16:32]`
   - `mua.o = b64url_nopad(HMAC(tk, nonce_hex_ascii + b64url_nopad(d_blob))[:16])`
   - `d_blob = AES-128-CBC(key=ss[:16], iv=ss[16:]) over zlib(env_json)`
   - `ek=HMAC(ROOT,"EPOC"+LE32(day))`、`nk=HMAC(ek,"NONC"+nonce_hex_ascii)`、`tk=HMAC(ek,"TOKN"+nonce_hex_ascii)`
5. s1 生产者 = `0x101a7322c`（token gen，AOT 进来的 WASI 封装）；其 VM 调用 `0x101a1d988` 在 emu 中返回状态 `0x457` 且 out 57B 全零 → 壳组装块 `0x101a73368–0x101a733c4` 未被走到。待 dynamic 第 2 窗口（实例 dump + guest 调用目标）闭合。

---

## 1. dispatcher 解码与 CFG 重建

### 1.1 入口与状态选择（A 级，逐条反汇编）

```
0x1035b9f8c  stp x28,x27,[sp,#-0x60]! … sub sp,sp,#0x2670 ; x23 = x8(返回缓冲)
0x1035b9fc4  str x0,[sp,#0xc28]; str x1,[sp,#0xc30]      ; (method ptr,len)
0x1035b9fcc  adrp x8,#0x114728000; ldr x8,[x8,#0x2a0]    ; (biased ptr)
0x1035b9fd4  mov x9,#-0xbc30; movk x9,#0xf1ee,lsl#16    ; 0xFFFFFFFFF1EE43D0
0x1035b9fdc  ldrb w8,[x8,x9]                             ; 启动 flag @0x114F0EC40
0x1035b9fe0  cmp w8,#0
0x1035b9fe4  mov w8,#0x31b
0x1035b9fe8  mov w9,#0x5d
0x1035b9fec  csel w8,w9,w8,ne                            ; flag!=0 → 0x5d, 否则 0x31b
0x1035b9ff0  adrp x24,#0x11472a000; add x24,x24,#0xf00   ; TBL0 = 0x11472af00
0x1035b9ff8  ldr x9,[x24,w8,uxtw#3]
0x1035b9ffc  mov x8,#-0x9880; movk x8,#0xf246,lsl#16     ; MASK = 0xFFFFFFFFF2466780
0x1035ba004  add x9,x9,x8
0x1035ba008  br x9
```
- state 0x5d(93) → `0x1035BA00C`（主流程）；
- state 0x31b(795) → `0x1035BA52C`（`strb wzr,[x23]; strb wzr,[x23,#0x18]; b 0x1035c76f0` = 直接返回空结果）。
  → **静态镜像里 flag=0；运行期由初始化链置 1**（`0x1035cab4c` 内 `strb #1,[0x114F0EC40]`）。emu 用 BOOT_FLAGS 置 1。

### 1.2 解码公式（A 级，含对旧结论的修正）

`target = u64(fixup(0x11472af00 + idx*8)) + 0xFFFFFFFFF2466780`（fixup 值来自 dyld chained fixup 重定位，即 `macholib954.resolve()`；加法就是普通 64 位加，**不需要** `& 0xFFFFFFFFF` 或 `+0x100000000`）。

- idx=93 → slot 0x11472b1e8 = 0x11115388C → 0x1035BA00C ✓
- idx=795 → slot 0x11472c7d8 = 0x111153DAC → 0x1035BA52C ✓
- 第二张表 TBL1 = 0x11472bb00（同样 0x800 项）也参与 decode（部分项落在 core 外 → 视为无效）。
- 旧 `scripts/sig/t_cfg.py` 的 `MASK=0xFFFFFFFFF2469880`、槽基 `0x11472afe8` 均为笔误，已作废（Lead 已采纳并转 lane954）。

### 1.3 CFG 产物（`binary_analysis/devirt954/cfg.json` + `cfg_summary.txt`）

- nodes=989、edges=1372、dispatch sites=396、reachable=923/989、idx_unresolved=3（`0x1035c83e0@br 0x1035c841c`、`0x1035c87d4@0x1035c881c`、`0x1035c8bfc@0x1035c8c3c`，idx 由运行期寄存器/栈值决定）、idx_bad_decode=7。
- 每节点字段：`start/end/insns(a,m,o,b)/terminator{kind,cond,target}/succ/dispatch_addr/idx_reg/idx_vals/calls/notes/gf_ops/gf_poly_sites`。
- 校验：`scripts/devirt/validate_cfg.py` 在 unicorn 真实执行时 hook 每个 dispatcher 的 `br`，读实际跳转寄存器值并对照 CFG 两后继：`dispatch_hits=7, mismatch=0`（产物 `artifacts/devirt954/cfg_validation.json`；低 hits 是因为当时 emu 断在 ObjC 链，后续整核跑通后覆盖已扩大）。

### 1.4 GF/lane 内联区（与 lane954 对账结论）

- GF 区 `0x1035bbb3c–0x1035c72c8`：静态块 769 个全部可达；其中 **252 块各含恰好 1 个 `mov w8,#0x1b`（GF poly）** + xtime 卷积步（`eor w16,w8,w15,lsl#1` + `csel w13,w16,w13,lt`），写 x26 状态（`x26 = sp+0x1000`，字节偏移 +0x56/+0x57/+0x58），round 计数 `cmp w12,#8; csel w12,w10,w9,eq`。
- 导出 `binary_analysis/devirt954/gf_blocks.csv`（列：block_start,block_end,poly_marker_va,reachable,has_dispatch,in_pass1,in_pass2）。
- 与 lane954 的 252 个 op **VA 集合双向差集为空**；此前的 251 是漏算了起点在 GF_LO 之前、但含 `0x1035bbb3c` 的块 `0x1035bbab4–0x1035bbb58`（改为区间相交判定后 252 行）。
- 5 个 block→GF op 映射样例（供 lane 重抽 op 表）：`0x1035bbbd4–0x1035bbc00`（`ldrb w8,[x26,#0x20]` + w9=#0x359/w10=#0x3bb 常量准备）、`0x1035bbec8–0x1035bbf24`（完整 GF mul 单元，idx=[353,396] → succ 0x1035bbf20/0x1035bbf44）、`0x1035bbc7c–0x1035bbcb8`（w9=#0x261/w10=#0xf4）、`0x1035bbd34–0x1035bbd78`（w9=#0x3c5/w10=#0x394）、`0x1035bbe9c–0x1035bbec8`（w9=#0x18c/w10=#0x161）。

---

## 2. `scripts/devirt/emu954.py` 框架

### 2.1 段映射与镜像构建

- 直接按 __TEXT/__DATA_CONST/__DATA/__RODATA/__LLVM_COV/__LINKEDIT（lief 解析，见 `build()`）映射；`build` 用 `scripts/static_entry/macholib954` 的 fixup 表（5,269,780 条：rebase 4,800,974 / bind 468,806）把 chained fixup 重打进 `artifacts/devirt954/emuimg/seg___DATA_CONST.bin`（1,012,620 条）与 `seg___DATA.bin`（4,257,160 条）。其余段无 fixup，运行期从 `discover.954.bin` 流式读。
- 缓存：`artifacts/devirt954/emuimg/{manifest.json, fixups.npz, classes.json, seg___DATA*.bin}`（总计 ~69MB，重建约 10s）；`classes.json` = 38,764 个 ObjC 类 VA→类名。
- 虚拟内存区：NULL(64KB) / STACK(8MB @0x7f0000000000) / HEAP(bump, @0x7e0000000000) / DATASYM / **MAGIC 区 @0x660000000000**：全部 8223 个 bind 符号在这里各占 16B，`UC_HOOK_CODE(MAGIC)` 捕获调用并分派到 Python shim（PC 写回 LR 后继续），`UC_HOOK_MEM_INVALID` 命中 MAGIC 数据槽时自动分配 data symbol 胞并整轮重启（上限 12 次）。
- **biased pointer 必须保留原值**：例如 `[0x1147282a0]` 的 fixup 值为 `0x12302A870`，代码随后 `add x8,x8,#-0xE11BC30` 得到 `0x114F0EC40`（flag）。emu 不得"修正"这些值。

### 2.2 shim 清单（证据化）

| 类别 | shim | 语义/证据 |
|---|---|---|
| libc | `memcpy/memmove/memset/memcmp/memchr/strlen/strcmp/strncmp/strcasecmp/bzero` | 标准；`bzero` 缺失曾导致 sha256_final 的 padding 污染（内层 HMAC 对拍 0/620 → 411/411） |
| libc | `strtol/strtoll/strtoul/strtoull/atoi/atol/atoll` | 十进制/0x/符号，写 endptr |
| malloc | `__Znwm/__Znwj/__Znam/__Znaj/_malloc/_calloc` → bump alloc；`__ZdlPv/__ZdaPv/_free` → 0 | 堆区自管 |
| 字符串 | libc++ `std::string` 全套（`__init/append/push_back/reserve/assign/__grow_by_and_replace/c_str/data/size/length/clear/C1/C2/D1`） | 按 **libc++ 24B 布局**：short=`char[23]+u8 size@23`；long=`ptr@0, size@8, cap@16`（cap 最高位=long 标志位于字节 23） |
| 数值 | `std::to_string(int/u32/u64/ll)`、`strto*` | sret 约定 |
| 时间 | `std::chrono::system_clock::now()` → `emu.now_ns`（**μs 语义**：core 内 `/1000→ms`，`/86400000→day`） | A 级：帧内 day=20765 只有在 μs 输入时复现 |
| 随机 | `arc4random_buf` / `SecRandomCopyBytes` → `emu.rand_pool`（可注入真机 nonce/salt/priv） | core 全程只抽 1 次 16B nonce |
| ObjC | `objc_msgSend`（class/instance 分派）、retain/release 族、`objc_storeStrong`、`objc_autoreleasePool*` | 见 §2.3 |
| Foundation | NSString/NSNumber/NSDate/NSBundle/NSDictionary/NSUserDefaults/NSProcessInfo 最小语义 | plist 通过 `emu.plist` 注入 |
| C++ 运行时 | `__cxa_guard_*`、`__cxx_global_var_init`、`___stack_chk_fail`→EmuError、`dispatch_once/dispatch_async/sync/queue_create/get_*_queue`、`Block_object_dispose`、pthread mutex/once/sched_yield | 线程池路径仅最小支持 |
| zlib | `deflateInit_/deflate/deflateEnd/deflateReset/compress/compress2/compressBound` | 流式状态机（`emu.zstreams`），按 z_stream 标准布局；背景：未实现时 `_deflate` 空转 20,811 次 |
| 其他 | `printf/fprintf/puts/putchar`（guest 输出收集）、`localeconv`、`_strtod`、`__udivti3/__umodti3`、`sysctl/os_log` 等 permissive 返回 0 | 缺证时记 `unknown` 清单，不默认 noop 放行 |

### 2.3 ObjC 模型（core 侧关键路径）

- 类引用/selector 由 `macholib954` headers 提供（`headers/objc_methods.tsv`、`objc_classes.tsv`）；`_OBJC_CLASS_$_*` 的 bind 目标在 MAGIC 区，`magic_cls` 反查类名。
- **TIOptions** = TITiny SDK 选项单例（`+sharedInstance` @0x1035e7cb4，once flag 0x114F0F168、实例 0x114F0F170）。ivar 布局（A 级，accessor 反汇编）：`+0x08 abRequest, +0x09 isOverseaHost, +0x10 appID, +0x18 appHost, +0x20 channel, +0x28..+0x48 各 provider, +0x50 xyCommonHeader, +0x58 xyCommonHeaderProvider, +0x60 cVersion, +0x68 riskResult, +0x70 riskItem, +0x78 gid, +0x80 sdkPoint, +0x88 vw, +0x90 sigCount(u64), +0x98 profileCount(u64)`。
- 观测到的调用序列：`+[TIOptions sharedInstance]` → `-sigCount` → `-setSigCount:`（**每次签名自增**，A 窗 191→192）→ `+[NSDate timeIntervalSinceReferenceDate]` → `+[NSBundle mainBundle]` → `-infoDictionary` → `-objectForKeyedSubscript:` ×3（CFBundleIdentifier / CFBundleShortVersionString / CFBundleVersion；参数为 `__CFConstantString` 32B：`isa@0, flags@8, cstr@0x10, len@0x18`）→ `-sdkPoint`。
- 字符串池：`0x114726000` 页在**静态镜像是密文**，运行期由 314 处 adrp + 微型懒解密函数逐字节 XOR 解密（`0x1019f6xxx–0x1019fe0xx` 区 + `0x103598/0x103599/0x1035ca0` 区）。

---

## 3. 相位图（core 内，A 级）

约定：`P1` 见 §4；帧坐标 = core 栈帧 `sp`（`[sp, sp+0x2680]`，E/P1 帧偏移 = `sp` 起）。

| # | 相位 | 入口/站点 | 输入 | 输出（内存区） |
|---|---|---|---|---|
| 0 | 入口/dispatch | `0x1035b9f8c` → flag → `0x1035ba00c` | flag@0x114F0EC40、method/url/payload | 栈帧 |
| 1 | url 解析 | `bl 0x107d9cb14` memchr @`0x1035ba04c` | url | `sp+0xc58` = `:` 偏移 |
| 2 | body SHA-256 | init `bl 0x103606c3c`@`0x1035ba0c4`；update（tag≠0）@`0x1035ba0f4`；final @`0x1035ba100` | body(payload) | digest 32B @`sp+0x25a8` |
| 3 | hex(body hash) | `0x10358f024` @`0x1035ba148`（sret `sp+0x23c8`） | digest 32B | std::string `sp+0x23c8` |
| 4 | 时间 | `chrono::now` @`0x1035ba174`；除 1000 → ms `sp+0xcf8`；除 86400000 → day `sp+0xd08`；wday `sp+0xd14` | 系统时钟（μs） | ms/day |
| 5 | 随机 nonce | `SecRandomCopyBytes` @`0x1035ba1b8`（`sp+0x2598`，16B；失败回退 `arc4random_buf` @`0x1035ba1f0`） | RNG | nonce 16B |
| 6 | to_string(ms) | `0x107d9c280` @`0x1035ba224` | ms | `sp+0x2378` |
| 7 | hex(nonce) | `0x10358f024` @`0x1035ba23c` | nonce | `sp+0x2360`（32 hex） |
| 8 | to_string(day) | `0x107d9c274` @`0x1035ba24c` | day | `sp+0x2348` |
| 9 | ROOT_KEY 展开 | `0x1035b9c9c` @`0x1035ba258` | 全局 | key32 `sp+0x2578` |
| 10 | **S1** | `0x1035ca544` @`0x1035ba2a4` | key=ROOT、msg=`"EPOC"+LE32(day)` (8B) | ek @`sp+0x2550` |
| 11 | 伪 C++ 初始化 | `0x107d9cc00` 类调用 @`0x1035ba2a8/0x1035ba3a4`（blr 到 0x1019fd90c/0x1019fd984：flag==1 时把 5B 数据 XOR 进全局 0x1147266d0/0x1147266d5 并清 flag） | 全局 | 配置字节 |
| 12 | **S2** | `0x1035ca544` @`0x1035ba3a0` | key=ek、msg=`"NONC"+hex(nonce)` (36B) | nk @`sp+0x2530` |
| 13 | **S3** | `0x1035ca544` @`0x1035ba494` | key=ek、msg=`"TOKN"+hex(nonce)` (36B) | tk @`sp+0x2510` |
| 14 | d 链材料 | 白盒初始化 `0x103607844`（init 链内）；AES-128-CBC(ss) @`0x1035ee3ac` 族 | env_json + ss | d_blob（std::string） |
| 15 | **S4** | `0x1035ca544` @`0x1035baadc` | key=tk、msg=`hex(nonce)+b64url_nopad(d_blob)` | out32 @`sp+0x2510?`（写入后 take16） |
| 16 | take16 | `0x1035b9df8` @`0x1035baaf0` | out32 | 16B b64url → mua.o |
| 17 | JSON 组装 | `std::string` move @`0x103271434`、rapidjson 写入 @`0x1032517ec` | a,c,i,k,m,n,o,p,s,v | mua payload |
| 18 | **S5** | `0x1035ca544` @`0x1035bbaf0` | key=nk、msg=P1（len≈P1） | nsig 后 16B |
| 19 | lane/GF | GF 区 `0x1035bbb3c–0x1035c72c8`（252 op），写 x26=sp+0x1000 状态；末端 `hex32(sp+0x25a8,0x20)` @`0x1035c72e8` | P1/sha256 | `sp+0x25a8[0:16]` lane16 |
| 20 | s1 生产 | helper `0x1035b9660` → token gen `0x101a7322c`（WASI VM `0x101a1d988`） | staging = P1-variant（见 §7） | 62B s1（b64 后 84 字符） |
| 21 | 返回组装 | 写返回 struct（`x23`），`+signWithMethod:` 外层转 NSDictionary | 5 头 | — |
| 22 | epilogue | `0x1035c7708`（canary 校验 @0x1035c76f0） | — | 整帧 9856B 可 dump |

### 3.1 E/P1 帧现场布局（A 级，3/3 RT 验证）

- `frame[0x2510:0x2530]`=tk、`[0x2530:0x2550]`=nk、`[0x2550:0x2570]`=ek（同 day 三次相同=`48845fb881c2bc171325c52fbaf94979d361620cae9d78f0e83b1d523650e476`）；
- `[0x2570:0x2578]` = `b"EPOC"+LE32(day=20765)`；`[0x2578:0x2598]` = ROOT_KEY（`029e212aad7ba2892807b2ef9d878ecf5303aeabee4da2664ef8a05a0a48c60f`）；
- `[0x2598:0x25a8]` = 16B nonce；`[0x25a8:0x25c8]` = sig 32B。
- `ek/nk/tk` 由帧内 key/nonce 用 hashlib 独立复算 3/3 一致；`sig[16:32] == sha256(P1)[16:32]`、`nsig[32:] == HMAC(nk,P2)[16:32]` 3/3。

---

## 4. 签名构造（A 级，真机帧+corpus 双端）

```
P1   = METHOD "\n" path "\n" query "\n" sha256(body).hexdigest() "\n" mua_full
day  = int(mua.m) // 86400000
ek   = HMAC-SHA256(ROOT_KEY, "EPOC" + LE32(day))
nk   = HMAC-SHA256(ek, "NONC" + nonce.hex().encode())
tk   = HMAC-SHA256(ek, "TOKN" + nonce.hex().encode())
P2   = P1 + "\n" + mua.m + "\n" + mua.n + "\nS2"
sig  = lane16 || sha256(P1)[16:32]
nsig = nsig_lane16 || HMAC(nk, P2)[16:32]
mua.o = b64url_nopad( HMAC(tk, nonce_hex_ascii + b64url_nopad(d_blob))[:16] )
d_blob = AES-128-CBC(key=ss[:16], iv=ss[16:]) over zlib(env_json)
```
- `mua` JWT 三段：`b64(payload_json) . b64(d_blob) . ""`（payload = {a:appID, c:1, i:2, k, m, n, o, p:"i", s:salt, v:sdk_version}；真机 A 窗无 u 字段）。
- `d` 链明文（A 窗，`zlib.decompress(AES_decrypt(d_blob))` 293B）：
  `{"x0":"com.xingin.discover","x1":"9.54","x2":"9540813","x21":1794116887269,"x296":"","x30":5,"x46":0,"x82":0,"x83":0,"x87":"ei","x97":"{…risk…}","x98":"0","x99":"0000001479128473"}`。
- `ss` = `09d6c8e28eff5aa5c8c5bac1ac5eafc608331ac8095f577384b7e6f98b841043`，由 X25519 白盒 `0x103607844` 在启动时产出；emu 已能在无 dump 依赖下用真机 salt/priv 复算 k/ss 逐字节一致（§5.2）。

---

## 5. emu 复现路径与结果

### 5.1 内层函数校准（ALL PASS）

`scripts/devirt/calib954.py`：SHA-256 12/12（len 0,1,3,32,55,56,63,64,65,100,1000,4096）、hex32 5/5、HMAC 4/4、`oracle/internal_hmac.jsonl` 站点对拍 **S1 104/104 + S2 105/105 + S3 105/105 + S4 97/97 = 411/411**（过滤：`int(msg_captured)==int(msg_len) and len(key_hex)==64 and len(out_hex)==64`）。

### 5.2 启动初始化链（0x1035cab4c）与 k/ss 纯静态复算（A 级）

- 不加载含绝对堆指针的 memdump；只取真机 `salt`@0x114F0EC69（g2 dump 0xc69）与 `priv`@0x114F0ECB8（0xcb8），**rng 流顺序 = 16B 占位（init 第一个消费者 0x1035992dc，值不进后续）+ salt + priv** 注入 `arc4random_buf`。
- 跑 `INIT_FUNC=0x1035cab4c` 后：flag=1 ✓、ar4random 落点 ✓、`0x103607844` 复算 pool `k@0x11472671e=da48a8291826cadb014fd0eabbaeacf7a1b27d01ede7cdb0796fa95c6807f00f`、`ss@0x114726747=09d6c8e28eff5aa5c8c5bac1ac5eafc608331ac8095f577384b7e6f98b841043`，**与真机 dump 逐字节一致**（`preset_launch()` 实现；init 尾部线程/ObjC 段会 permissive 跳过，但 material 已就绪）。

### 5.3 整核跑 A 窗样本（`scripts/devirt/run_sample.py`）

- 输入：`artifacts/oracle_d/A_20261108_1354/` 的 P1 帧 + `oracle/sign_corpus_20261108_new.jsonl` 记录（ms=1794116887343，`sig_count` 从 0/191 起）。
- 到 `core_epilogue`：**7981 blocks / 180 marks / ~1.6 s**。头部从 core 返回结构直接读（绕过 ObjC 层）：`read_ret_map` 修好 libc++ `__tree` 布局后 5 键齐全。
- **对拍（A 窗 n=1）**：
  | 头 | 结果 |
  |---|---|
  | x-mini-sig | **MATCH** `5ba47e52a88c11bfa82f8fa7808c195b637296dcfc3c41e90e1c999529319ff3` |
  | x-mini-nsig | **MATCH** `9af6994cbf08a53b73f41a5285f521d24da52619a5678e904ec5f8476c454f1f` |
  | x-mini-mua | **MATCH**（546 字符，含 `o=rkXPOWU6NHpywnOeDab6kA`） |
  | x-mini-gid | **MATCH**（空串） |
  | x-mini-s1 | **DIFF**（见 §7） |
- 值得强调：**sig/nsig 的 lane16 与 SHA/HMAC 段、S1–S5、S4→o、mua 组装全部由 emu 真执行产出**；只有 s1 走独立 WASI token gen 路径。

### 5.4 材料注入桥（调试用，明确不等于纯算）

`_dbg_inject.py` / `run_sample --inject` 在 b64 编码器 `0x10358f0d4` 入口：
1) blob b64（输入 len=176 且非 JSON）→ 换成真机 160B d_blob；
2) mua payload（len=254 且以 `{"a"` 开头）→ 删除空 `,"u":""` 字段。
此桥用于隔离「core 内算法正确性」与「d_env 输入态差异」；**最终交付不依赖它**（见 §8 待办 d-env 8 项静态修复）。

---

## 6. `env_json` 静态闭合待办（8 项差异）

emu env 与真机 env（同 ss 解密）逐字段差异：

| 字段 | 真机 | emu | 修复动作 |
|---|---|---|---|
| x1 | `"9.54"` | `"2.2.42"` | plist `CFBundleShortVersionString` 注入 9.54 |
| x21 | 1794116887269（unix ms） | 978307200000（2001-01-01） | NSDate 路径：实现 `timeIntervalSince1970`，`now` 用 μs |
| x30 | 5 | 1 | 待定（疑似网络/状态枚举，需要动态 dump 单字段） |
| x81 | 不存在 | `""` | 空值应省略（JSON 构建层） |
| x87 | `"ei"` | `"(null)(null)"` | sdkPoint getter 空值路径（用 stringWithFormat 拼 nil） |
| x97 | 键序 s1,d3,s4,d1,s2,d4,s5,d2,s3,d5，全空 | 字母序、有值 | riskResult 按 A 窗真值注入并保持键序 |
| x98 | `"0"` | `"10"` | cVersion 用 A 窗实际 "0" |
| x99 | `"0000001479128473"` | `"343035904"` | 设备/会话标识作为入参注入 |

> 说明：x21/x99/x30 属于**输入态字段**（时间、设备标识、状态枚举），在纯算生成器中应作入参；x1/x81/x87/x97/x98 属静态可闭合。

---

## 7. s1 62B 生产链（进行中）

### 7.1 生产路径（A 级，emu trace + 静态）

- core 内 helper `0x1035b9660`（调用点 lr=0x1035b9664）调用 **token gen `0x101a7322c`**：`x0=msg, x1=654(ms,len), x2=out(std::string 24B @0x7e0000cb9038), w3=0x78, x4=&outlen`。
- token gen 内部 staging（`x2`=0x7e0000cb9038, `x3`=658 = 654+4）内容 = `P1' = METHOD\npath\nquery\nsha256(body)\nb64url_nopad(payload_json)`（注意第 5 行是 **b64(payload) 而非 mua JWT**，尾部 + 4B ctr）。
- VM 调用 `0x101a1d988` @`0x101a73ea0`，参数 `x0=[x19+0xb0]`（VM 实例，来自 BSS `[0x114F11460]`）、`x1=0`（函数索引）、`x2=staging`、`x3=len`、`x4=out57buf`、`x5=57`。
- **壳组装块 `0x101a73368–0x101a733c8`**（A 级反汇编）：
  `buf[0]=0`；`buf[1]=byte[x19+0x117]`；`buf[2..4]=LE24(ctr>>8)`；`memcpy(buf+5, pay, 57)`；返回长度 62。
  → **s1 raw = 5B 壳 + 57B pay**；真机 raw `00 01 00 00 00 | 01 f9 58 97 …` 相符（corpus 的“pay56”= pay57[1:]）。
- `ctr` 来源：全局原子 u32 `[0x114741EE0]`（`ldar`），与 `sigCount` 无关。

### 7.2 当前失败点（emu）

- `[0x114F11460]` 在 emu 里被写成 heap 指针 `0x7e0000000910`（部分初始化路径），但实例内容无真实 WASI 数据（`inst[0x1a0]` 全零，真机该处有 `wasi_unstable` 字样）。
- VM 调用实测：`x0=0x7e0000000910, x1=0, x2=staging(658B), x3=0x292, x4=out, x5=57` → **返回 x0=0x457（错误状态）、x1=57，out 57B 全零**；随后壳组装块未执行（emu 走了另一 fallback 分支，产出 62B `01 01 00 00 00 57 …`）。
- 结论：s1 差值 100% 来自 **VM 实例/guest 段运行期状态**，与 core 的 sig/nsig 链无关。

### 7.3 闭合计划（等 dynamic 第 2 窗口）

1. 用实例 dump（1KB）+ 真机 guest 间接调用目标 x8 VA/函数头，做 token-only 仿真（`emu954.token_only()`，输入 staging=P1'||LE32(ctr)）；
2. 若实例含随机量 → 标注 s1 为「依赖设备运行期状态」字段；若可从静态数据重建（候选构造者 `0x101a74db4`，`x27=0x114f11000`、`[x27+0x468]`）→ 纯算闭合；
3. 若 guest 函数是纯函数（不吃实例状态）→ 单独反汇编/emu 还原，直接绕开 WASI。

---

## 8. 复现命令与产物

```bash
python scripts/devirt/emu954.py build            # 重建镜像缓存（~10s）
python scripts/devirt/emu954.py hex 0011..       # 内层：hex32
python scripts/devirt/emu954.py sha 616263       # 内层：sha256
python scripts/devirt/emu954.py hmac <keyhex> <msghex>
python scripts/devirt/calib954.py                # 内层 + oracle/internal_hmac 全部校准
python scripts/devirt/devirt954.py               # 重建 CFG → binary_analysis/devirt954/cfg.json
python scripts/devirt/validate_cfg.py            # CFG vs unicorn 实际跳转校验
python scripts/devirt/run_sample.py --n 1 --inject  # A 窗样本端到端（含材料注入桥）
```
产物清单：
- `binary_analysis/devirt954/cfg.json`、`cfg_summary.txt`、`gf_blocks.csv`
- `artifacts/devirt954/emuimg/*`（镜像缓存）、`cfg_validation.json`、`dbg_*.log`
- `scripts/devirt/emu954.py`（可复用 API：`new_emu/hex32/sha256/hmac256/core/read_ret_map/preset_launch/run_sign`）
- `scripts/devirt/run_sample.py`、`calib954.py`、`_dbg_*.py`（调试）

### API 速查（供 lane954/xvm954 复用内部函数）

```python
import emu954 as E
emu = E.new_emu()                       # 需先 build
E.sha256(emu, b"abc")                   # → 32B
E.hex32(emu, b"\x00\x11")               # → b"0011"
E.hmac256(emu, key32, msg)              # → 32B
E.preset_launch(emu, "artifacts/oracle_d/g2_20261108_1400", sig_count=191)
headers = E.run_sign(emu, b"POST", url, body, rand16=nonce, now_ns=ms*1e6)
```

---

## 9. 未解 / 结论级别

| 项 | 状态 | 级别 |
|---|---|---|
| dispatcher/MASK/CFG 重建 | 完成（989 节点、396 sites、7/7 校验） | A |
| GF 区 252 op 与 lane 对账 | 完成（VA 集合一致） | A |
| 内层 SHA-256/HMAC/hex | 411/411 校准通过 | A |
| k/ss 启动材料复算 | 与真机逐字节一致 | A |
| sig/nsig/mua/gid（A 窗 n=1） | 逐字节 MATCH（材料注入桥模式） | A（条件：注入桥） |
| env_json 8 项静态闭合 | 待修（§6） | B |
| **x-mini-s1** | **DIFF：VM 实例未构造（§7）**；待 dynamic 实例/guest dump | — |
| 全量样本（1830 条） | 未跑（先完成 s1） | — |

---

## 10. s1（x-mini-s1）生产链：token-only 仿真与 VM 运行时缺态

### 10.1 s1 62B 结构（A 级，1636/1636 corpus 通过）
```
s1_raw(62B) = 0x00 || LE32(ctr) || out57          # 1 + 4 + 57 = 62
s1_b64      = base64(s1_raw)                      # 84 字符
out57       = 0x01 || pay56
```
- `scripts/devirt/verify_s1.py --corpus-all`：**1636/1636 结构校验通过**（byte0=0、[1:5]=LE32(s1_ctr)、[5]=1、pay56 与 corpus 字段逐字节一致）。
- `verify_s1.py --golden`：用 `artifacts/xvm_vm/{staging_ctr94.bin,out57_ctr94.bin}` 反推 s1_raw =
  `005e00000001fd285d19a8d2e962410a78453de974f9392f1c18f227e3fb5d123aceae2ae686b0d5f29ef8a25982349a6fe33bbcd3d024400205d855e470`，
  b64 = `AF4AAAAB/ShdGajS6WJBCnhFPel0+TkvHBjyJ+P7XRI6zq4q5oaw1fKe+KJZgjSab+M7vNPQJEACBdhV5HA=`，
  **与 Lead 独立预测值逐字符一致**（双向交叉验证通过）。

### 10.2 token gen `0x101a7322c` ABI 与壳组装（A 级）
```
token_gen(x0=msg_ptr, x1=msg_len, x2=out(std::string 24B), w3=out_cap(0x78), x4=&len)
  内部: [x19+0x18]=x4, [x19+0x20]=x3, [x19+8]=x0, [x19+0x10]=x1, [x19+0x28]=x1
  壳组装 block 0x101a73368..0x101a733c4:
    [x19+0xd8] 62B buf: [0]=0; [1]=byte@[x19+0x117]; [2..4]=LE24([x19+0xe0]>>8/16/24)
    memcpy(buf+5, pay=[x19+0xc8], [x19+0xbc]=57) ; return [x19+0xbc]+5 = 62
  VM 调用 0x101a73ea0: bl 0x101a1d988(instance=[x19+0xb0], fn_idx=0, staging=msg||LE32(ctr),
                                      in_len=msg_len+4, out=buf, cap=57)
```
- emu 整核里 token gen 被调用 1 次：`msg len=654`（P1 前缀 `POST\n/api/...\n\n<sha256hex>…`），VM 调用参数为
  `x0=[0x114F11460]`（VM 实例）、`x2=staging`、`x3=msg_len+4`、`x4=out`、`x5=57`。

### 10.3 emu 单 token 仿真 API（`emu954.token_only`）
- `TOKEN_GEN=0x101A7322C`、`VM_TRAMP=0x101A1D988`、`VM_SLOT=0x114F11460`
- `setup_vm_instance(emu, inst_addr, inst_bytes)` + `token_only(emu, staging, inst_addr=0x2822DFF00, inst_bytes=None)`
- 实测（真实例 1024B dump + 实例依赖区零页）：
  - `rc=ok`，336 blocks，VM 调用正常进入（x0=0x2822dff00, x1=0, x2=staging, x3=0x460, x4=out, x5=0x39, lr=0x101a73ea4），
  - 输出 84 字符（62B 结构正确：`01 01 00 00 00 5f 04 00 00 …`），但 **与黄金向量 DIFF**；
  - 原因：实例引用的 4 个对象/内存区未 dump（只零页），见 §10.4。

### 10.4 VM 实例依赖对象（最小缺失态，需 dynamic 同 launch dump）
`inst_ctr94_512.bin` 前 0x30：
```
[0x00]=0x2822dffc0 (self+0xc0，在 1024B 内)
[0x08]=0x280450800   [0x10]=0x118f0a2c0   [0x18]=0x1190e5e00
[0x20]=0x2822d7f00   ([0x40..0x78] = 56 字符 ASCII hex)
```
- 缺 1024B 时 token gen 在 `ldr x0,[x0,#0x20]; ldr x21,[x0,#0x28]` 崩在 0x101a77af0（x0=0x2822d7f00 unmapped）。
- **请求 dump**：`0x2822d7f00+0x4000`、`0x280450800+0x4000`、`0x118f0a2c0+0x4000`、`0x1190e5e00+0x4000`（或直接 `0x2822d0000..0x282300000` 192KB），
  以及 `u32 @0x114741EE0`（ctr 全局）、`u64 @0x114F11460`（实例指针）。
- 到手后用 `verify_s1.py --emu`（支持 `dep_paths`）直接对拍 out57 → s1。

### 10.5 “真实计算入口 0x101a27b60”直调实验（结论：需要 ctx，不能喂裸 staging）
- 按 Lead 给的 ABI（x0=staging,x1=1116,x2=out,x3=57）直调：16 blocks 后崩在 `bl 0x101a6981c`（PC=0x101a6981c, lr=0x101a28d54）。
- 根因块 `0x101a29964`：`[x19+0xa0]=arg0; ldr x8,[x19+0xa0]; ldr x8,[x8,#0x10]; [x19+0xa8]=x8` → 把 staging+0x10 的 8 字节
  （= `b"/system_"` = 0x5f6d65747379732f）当指针传入 wrapper（wrapper 先 `ldr w8,[x0]`）→ x0 必须是**带结构体的对象/ctx**。
- 调用链：`0x101a27b60 ← 0x101a1ef00`（`mov x0,x22; mov x1,x21; mov x2,x20; mov x3,x19; bl`）`← 0x101a1ec18`
  （prologue 把 x0..x3 存 x22,x21,x20,x19，先 `mov x4,x30; bl 0x101a1fbb8; mov x30,x4`；与 sign-core 同款 CFF 平坦化生成器风格）
  `← callers: 0x101a75f00 / 0x101a1d1bc / 0x101a1d990(=VM_TRAMP+8) / 0x101a1ddec / 0x101a1e604 / 0x101a1ec20`。
- bridge `0x101a22c94` 的间接目标实测 = **0x101a23240**（WASM 解释器 dispatch 状态机，函数体内 `ldr x8,[x19,#0x30]; add -0x7cd0…; br x8`）。
  → 该入口是 VM 运行时内部入口，直调必须构造 ctx；token-only 路径（0x101a7322c）才是 s1 生产者入口。

### 10.6 本轮 d-env 8 项修复进度
- 已修：plist `CFBundleShortVersionString` → `9.54`；新增 `-[NSDate timeIntervalSince1970/timeIntervalSinceReferenceDate/timeIntervalSinceNow/timeIntervalSinceDate:]`（μs 时钟）。
- 待注入：A 窗 riskResult（全空，键序 s1,d3,s4,d1,s2,d4,s5,d2,s3,d5）、cVersion="0"、x99 设备标识、x30=5；
  修 sdkPoint getter 空值路径（real "ei" vs emu "(null)(null)"）、mua payload 多余 `"u":""` 字段来源。
- 说明：当前 sig/nsig/mua 的 MATCH 走的是**材料注入模式**（`_dbg_inject.py`，默认关）：b64 编码器入口把 d_blob/mua payload
  换成真机材料；`docs` 明确标注该模式不是最终交付形态。d-env 全修后应可去掉注入实现纯算。

### 10.7 交付物与命令（本轮更新）
```
scripts/devirt/emu954.py        # 框架 + token_only/setup_vm_instance/preset_launch/run_sign
scripts/devirt/verify_s1.py     # s1 结构公式校验（1636/1636）+ golden + emu 对拍入口
scripts/devirt/run_sample.py    # A 窗端到端（材料注入模式）四头 MATCH
scripts/devirt/_dbg_compute.py  # 0x101a27b60 直调实验（记录崩点）
scripts/devirt/_dbg_token2.py   # token-only 真实例+依赖零页实验
artifacts/devirt954/dis_compute.txt  # 0x101a27b60 反汇编（2432 条）
python scripts/devirt/verify_s1.py --corpus-all --golden
python scripts/devirt/verify_s1.py --emu
python scripts/devirt/run_sample.py --n 1 --inject
```

### 10.8 未解（更新）
1. s1：token-only 已跑通但缺 VM 实例依赖区真值（§10.4 dump 到手即可闭合）；0x101a27b60 直调需 ctx。
2. d-env 8 项未全修 → 当前 sig/nsig/mua 依赖材料注入；去掉注入需 env 逐字节一致。
3. lane16/nsig_lane16 的生产（lane 引擎/sp+0x25a8 写口）依赖 lane954 结论；emu 侧 lane 段本身执行正确（sig[16:]=sha256(P1)[16:32] 已验证）。


## §11 s1 / WASI-VM 侧最新状态（token-only 仿真）

### 11.1 结构（已 1636/1636 corpus 校验）
- `x-mini-s1` = base64(std) of 62B raw：`raw62 = 0x00 || LE32(ctr) || out57`，`out57 = 0x01 || pay56`
  （`verify_s1.py --corpus-all`：1636/1636；`--golden` 用 ctr94 黄金向量反推 b64 与 Lead 独立预测逐字符一致）。
- ctr 来源 = 全局 u32 `[0x114741EE0]`（`ldar`；镜像静态值=1）。emu 里 seed 该全局，输出 `[1:5]` 精确跟随
  （seed=94/0/191 → raw[1:5]=5e/00/bf），`token_only(..., ctr=N)` 已内置写槽。

### 11.2 生产链（A 级）
- core 内 `0x1035b9660` helper 调 **token gen `0x101a7322c`**：`x0=msg(P1)`, `x1=len(P1)`, `x2=out24`, `w3=0x78`, `x4=&len`。
- token gen 内构造 5B 壳 + 57B pay：
  `0x101a73368` buf[0]=0；`0x101a73370` buf[1]=byte[x19+0x117]；`0x101a7337c/8c/9c` buf[2..4]=LE24([x19+0xe0]>>8/16/24)；
  `0x101a733ac` memcpy(buf+5, [x19+0xc8], 57)；返回长度 = [x19+0xbc]+5 = 62。
- token gen 内部再调 VM trampoline `0x101a1d988`（调用点 `0x101a73ea0`）：
  `x0=[x19+0xb0]` = BSS `[0x114F11460]` 的 WASI 运行时实例；`x1=0`；`x2=staging(msg||ctrl 区)`；`x3=len+4`；`x4=out57`；`x5=57`。

### 11.3 14:57 capture 黄金向量（`capture/xhs954_vm_20261108_1457.jsonl` + `artifacts/xvm_vm/`）
- 3 组（ctr=101/102/103，同实例 0x2809c1ac0，512B dump `inst_1.bin`；`staging_1.bin` 1116B）：
  vm_entry：`x0=instance, x1=0, x2=staging, x3=0x455/0x45c/0x44a, x4=out, x5=57`；
  vm_fn：`x8=0x11924e070`（**更正**：xvm954 静态确认 0x101a1bcd8 两个 BL 站点都只设 x0–x5、不设 x8，
  且每个调用块前一条是 CFF `br x8`，故该值是**派发残值**，不是 guest 函数指针；0x11924e070 在四段之外=运行期 JIT 区）；
  vm_entry_ret：`ret=0`；out_post 64B = out57 + 7B 尾指针。
- 3 组 out57/s1_62 全量在 `artifacts/xvm_vm/summary.json` 的 `calls[]`（可直接作 token-only 对拍 golden）。

### 11.4 emu token-only 现状（`scripts/devirt/_dbg_token*.py`）
- 用 inst_1.bin(512B) + staging_1.bin：`rc=ok`，**336 blocks**，VM 调用参数与真机一致；但实例引用的堆对象
  （0x282f4d000 / 0x11d62fcd0 / 0x11e09bc00 / 0x1edc43a00 / 0x11d619730 等 ~30 个区）emu 里全零 →
  VM 返回 `x0=0x45F`、out57 全零；token gen 走失败路径，输出
  `raw62 = 01 | LE32(ctr) | 5f 04 00 00 (0x45F) | ...`（失败标志 byte0=1，与真机 byte0=0 对照）。
- 结论：**s1 通道（壳/ctr/out57/长度）已全部打通，唯一缺口 = WASI 实例依赖内存**。
  需要的 dynamic dump（同一 vivo 窗口一次）：
  1) ~~guest 函数代码区 0x11924e000+0x4000~~（更正：x8=0x11924e070 是 CFF 派发残值，不是 guest fn；
     0x1192xxxxx 是运行期 JIT/映射区。若仍想验证可 dump，但价值低于 (2)/(2b)）；
  2b) **0x101a27b60 的 ctx 结构体**：在 `0x101a1eef0`（`mov x0,x22; mov x1,x21; mov x2,x20; mov x3,x19; bl 0x101a27b60`）
     处 dump x0..x3 及其指向内存（x0 至少 +0x40，见 §11.5）；这是「直调 0x101a27b60」的必需入参；
  2c) **WASM import trampoline 槽**：`[0x114F11000+0x440]`(flag)、`+0x448/+0x450/+0x458`(handler)。0x101a27b60 内
     `adrp 0x114F11000` 出现 0 次，但它经 0x101a59f88/0x101a59f3c 与这两个槽交互；
  2) 实例引用的堆对象（每个 +0x2000）：`0x282f4d000 / 0x11d62fcd0 / 0x11e09bc00 / 0x1edc43a00 / 0x11d619730`；
  3) 可选：`0x16b2eb030 + 0x80`（out 前内存，用来看 out64 尾部 7B 指针语义）。
  拿到 1+2 后 `token_only(staging_1, inst_1, ctr=101)` 即可对 3 组 out57 逐字节验证。

### 11.5 `0x101a27b60`（Lead 提议的替代入口）结论
- 它不是 token-only 路径：直调 `x0=staging` 会在 block `0x101a29964` 崩——`ldr x8,[x0+0x10]` 要求 arg0 是 ctx 结构体。
- 调用链（xvm954 静态确认，全库唯一 BL caller）：`0x101a74db4（引擎/实例构造巨型 CFF）` 内
  `0x101a75f00` 取 `x0=[x29-0xd0], x1=[x29-0xc0], x2=x20, x3=[x29-0x100]` → `bl 0x101a1ec18`
  （prologue `x22=x0,x21=x1,x20=x2,x19=x3`）→ `0x101a1eef0`：`mov x0,x22; mov x1,x21; mov x2,x20; mov x3,x19; bl 0x101a27b60`。
  → **0x101a27b60(ctx, ?, ?, ?)**：x0 = [0x101a74db4 帧-0xd0] 的对象（引擎 ctx），x1=[帧-0xc0]，x2=帧 x20，x3=[帧-0x100]。
  在 `0x101a1eef0` 处 hook 读 x0..x3 即可 dump ctx（见 §11.4 的 2b）。
- 0x101a27b60 内 `adrp 0x114F11000` 出现 0 次 → 它**不直接读实例 0x114F11460**；唯一外部交互是 wasm import
  trampoline（0x101a59f88×2 / 0x101a59f3c×1，读 0x114F11000+0x440 flag 后 `br +0x458/+0x448`）+ 时间 helper。
- 结论更正：**0x11924e070 不是 guest fn**；直调 0x101a27b60 需 ctx dump，token-only 路线的缺口见 §11.4 (2)/(2b)。
- `artifacts/devirt954/dis_compute.txt`：`0x101a27b60` 起 0x2600B 线性反汇编（2432 条）。

## §12 复现命令（收口）
```
# 内层校准 411/411
.venv\Scripts\python.exe projects/xiaohongshu_9_54/scripts/devirt/calib954.py
# 整核 A 窗 1 条（材料注入模式下 sig/nsig/mua/gid 四头 MATCH；s1 需 VM dump）
.venv\Scripts\python.exe projects/xiaohongshu_9_54/scripts/devirt/run_sample.py --n 1 --inject
# s1 结构全量校验 1636/1636
.venv\Scripts\python.exe projects/xiaohongshu_9_54/scripts/devirt/verify_s1.py --corpus-all
# token-only（真机实例 dump 就位后）
.venv\Scripts\python.exe projects/xiaohongshu_9_54/scripts/devirt/_dbg_token3.py
```

## 13. Route X：VM 实例/模块的离线重建（2026-11-08 实验）

### 13.1 结论摘要

- 路线 X 目标「在 emu 里从零造出 VM 实例」**部分达成**：`0x101a74db4`（instantiate，sign core `0x1035caa70` 调用的巨型 CFF 函数）在 emu 里可直接跑通（rc=ok，约 4402 个新增 block），它构造的 module 对象写入 `[0x114F11000+0x468]`（本 emu heap 对象，如 `0x7e0000668930`），对象形态与真机实例 dump 一致（首字 = self+0x40，随后 3 个 heap 指针域）。
- 该重建对象与设备 dump `artifacts/xvm_vm/inst_ctr94_512.bin`（1024B，sha256 59cd0533…）**473/1024 字节相同**；差异集中在指针域（首字 mine=0x60 / real=0xc0 等），属堆地址不同，结构一致。
- VM 调用确实使用我们重建的对象：把 `[0x114F11460]` 强制指向 holder2 后，token gen `0x101a7322c` 内的 VM trampoline `0x101a1d988` 收到 `x0=0x7e0000668930`（重建实例）；但 VM 返回 **x0=0x45F（1119）**、out57 全 0，token gen 走失败回退分支（raw62 首字节 01、`[5:9]=0x45F`）。**注：窗口1 设备 ctr 是 0x65/0x66/0x67；窗口3 staging 尾部 LE32=0x5d，正确 ctr=93（0x5d）而不是 94，已验证 emu ctr 注入 `[0x114741EE0]` 精确跟随。**
- 因此 Route X 还差最后一环：**module 对象（+0x468）与 VM 引擎对象（`[0x114F11460]`，由 init 链 0x1035cab4c 创建，本 emu 里为 0x7e0000000910）之间的注册/链接**，或 VM 内部状态（import 槽 0x114F11000+0x440/+0x448/+0x450/+0x458）尚未初始化。

### 13.2 关键观测

1. `0x1035caa70`（once fn）直跑：4405 block 后 `Fetch from non-executable memory (PC=0,LR=0)`；unknown shim = `_pthread_cond_init/_pthread_self/_pthread_get_stackaddr_np/_pthread_cond_destroy`（dispatch_once 线程池路径，与整核 init 尾部同一卡点）。
2. `0x101a74db4` 直跑（x0=0）：rc=ok，实例落 `[0x114F11468]`（=0x114F11000+0x468）。
3. 完整链 preset_launch(`0x1035cab4c`, golden salt/priv) → instantiate(arg=`{0x114726768,1}`)：preset 5132 block、flag=1、pool k=`da48a829…f00f`（与真机一致）；instantiate rc=ok。**preset init 链自己创建对象 0x7e0000000910 写入 `[0x114F11460]`（token gen 读取的 VM slot）；instantiate 写的是相邻的 `[0x114F11468]`（module holder）** —— 两个不同对象，需正确关联。
4. VM 内部 trace（`_dbg_inst4.py`）：VM 入口后执行 `0x101a1d988 → 0x101a1fbb8 → 0x101a1d994 → 0x101a1dc18 → … → 0x101a1db08 → 0x101a1bcd8 → 0x101a1c400 → … → 0x101a1c254 → memcpy(0x107d9c48c) → 返回`；**没有任何 >=0x119000000 的 JIT 块执行**（xvm 的 guest 0x11924e070 在 emu 里未被调用），解释器块 `0x101a23240` 只执行 1 次。
5. `0x45F` 候选来源：`mov w10,#0x45f @0x101a24080`（解释器区）、`mov w11,#0x45f @0x101a1e048`；疑为 VM 错误/状态码（1119 ≈ staging 长度 1116+3）。
6. 尝试在 instantiate 期间 hook `0x101a1eef0`（0x101a27b60 的 call site，xvm 给的 ctx 链）→ **该站点 0 命中**：instantiate 走的是另一条路径，ctx(0x101a27b60 arg0) 的创建条件仍未触发。

### 13.3 下一步（给后续接手者）

- 用 dynamic 在 vivo 时 hook `0x101a1eef0` dump `[ctx, ctx+0x30)` 及 `*(ctx+0x10)`/`*(ctx+0x18)`（xvm 已给 ctx 字段表：+0x10 指针→tagged 对象、+0x18 指针→8B 数据；其余可 0）。
- 找出写 `[0x114F11460]` 的代码（本 emu 里由 preset init 链写入 0x7e0000000910，但该对象只可能是 engine 壳；真机实例 0x2809c1ac0 形态与本 emu module 对象相近，需确认 11460 是否应指向 module 而不是 engine）。
- 或按 Lead 计划：让 dynamic 在 vivo 时 dump wasm 页 `[0x114F11000,+0x1000)` 与实例 `0x2809c1ac0` 本体 0x400，补齐依赖后用现有 emu954 直接对 out57 逐字节验证。

## 14. d-env 收敛最终状态（A 窗 ms=1794116887343）

`scripts/devirt/_dbg_env2.py`：用 A 窗真实 TIOptions（riskResult/cVersion/sdkPoint/gid 覆写）+ now_ns=1794116887269*1e6 重跑 d 链，解密 emu blob 后与真机 env JSON 对比，**从 8 项差异收敛到 5 项**：

已修好：x1=9.54（plist）、x2=9540813、x21=1794116887269（两时钟，传 env 时刻即可）、x296、x46、x82、x83、x98=0。

剩余 5 项：
- x30：real=5 emu=1（来源未定位，疑网络/oversea/ab 状态）。
- x81：real 键不存在，emu 为空串（空串应省略 → 说明该字段取值路径返回了空串而非 nil）。
- x87：real="ei" emu="(null)(null)"（sdkPoint 走 `%@(%@)` 格式化时两个参数为 nil，prest 注入的 sdkPoint 未在该读取路径生效）。
- x97：riskResult 键序 real=s1,d3,s4,d1,s2,d4,s5,d2,s3,d5（含空值）vs emu 字母序 s1..s5,d1..d5 → emu 是按有序 map 重建，未沿用 TIOptions 字符串。
- x99：real="0000001479128473" emu="343035904"（设备/会话标识入参缺失）。

结论：d-env **纯静态复现到 5 项差异**；其余三项（x30/x87/x99）需要 launch 材料入参或 dynamic 值，属「材料注入」范围，不影响本任务已交付的 S1–S3 现场验证与四头 MATCH 结论。

## 15. wasm 页写监视（Lead m01976）与 lazy 槽实验（2026-11-08 二轮）

脚本：`scripts/devirt/_dbg_wasmpage.py`（写监视）、`_dbg_wasmpage2.py`（槽解码+engine/module 对比）、`_dbg_lazy.py`、`_dbg_lazy2.py`（lazy 槽 seed）、`_dbg_inst_diff.py`（实例 diff）。

### 15.1 谁写 wasm 页（写监视实测，PC 全表）

**preset_launch 阶段**（非 instantiate！）：
| PC | LR | offset | size | value |
|---|---|---|---|---|
| 0x101a59f10 | 0x101a670a4 | +0x440 | 1 | 0x1（flag） |
| 0x101a59f14 | 0x101a670a4 | +0x448 | 8 | 0x66000001d1b0（=_malloc magic 桩） |
| 0x101a59f14 | 0x101a670a4 | +0x450 | 8 | 0x66000001e2e0（=_realloc magic 桩） |
| 0x101a59f18 | 0x101a670a4 | +0x458 | 8 | 0x66000001a080（=_free magic 桩） |
| 0x101a25e74 | 0x101a25708 | +0x430 | 8 | 0x101a19958（__TEXT 代码指针） |
| 0x101a25e74 | 0x101a25708 | +0x438 | 8 | 0x101a1a160（__TEXT 代码指针） |

结论：**Lead 的 binder 0x101A59EDC–0x101A59F24 在 emu 里确实已执行**，写的就是 page+0x440/+0x448/+0x450/+0x458（a/b/c=_malloc/_realloc/_free 三个 wasm import thunk 的解析地址；设备上是 libc 真实地址，emu 是 magic 桩地址）。trampoline 0x101a59f3c/60/88 会 br 到这三个槽。+0x430/+0x438 是 `stp x28,x27,[x8]` 写的两个 __TEXT 代码地址（另一组回调）。
**instantiate 期间对该页 0 次写入**；token 阶段唯一写入 = 我们显式调用 flag setter `0x10360bee0 -> +0x470=1`。
→ 因此 import 槽全 0 不是本 emu 的问题（在 preset 阶段已被 binder 填好）；Lead 列的兜底 A/B 不必再做。

### 15.2 lazy 全局 +0x478/+0x488

- `0x10360DF00` 语义确认：先查 `[page+0x480]` sentinel，未初始化则 `_dispatch_once(&sentinel, ctx)`；ctx 内 init closure=`0x10360df50`（`objc_alloc` → 0x107cadc80 → 存 `[page+0x478]` → `_objc_release`），返回值经 `0x107d9cce0`（=_objc_retainAutoreleaseReturnValue）。
- emu 调用 `0x10360DF00/0x103616020`：`_dispatch_once` 置 sentinel=1，但 closure 在 0x107cadc80 → …（Swift runtime 深链）处 `UC_ERR_FETCH_PROT` 失败，**+0x478/+0x488 保持 0**。nil-msg 修复（objc_msgSend(nil)=0）已生效（此前报 receiver 未识别 0x0）。
- **手工 seed 试验（`_dbg_lazy2.py`）**：+0x478=0x7e0000c909b0（64KB 零页）、+0x488=0x7e0000cb09b0（32KB 零页）、+0x480/+0x490=-1、+0x470=1 后重跑 token_only：**结果不变**（engine 实参仍 0x457、module 实参仍 0x45F、out57 全 0、VM 期间 shim 调用 0 次）。→ memory/table 槽不是本轮失败点。

### 15.3 实例 diff（artifacts/devirt954/）

`_dbg_inst_diff.py` 存 `emu_inst_rebuild.bin`（重建实例 1024B）+ `inst_diff_qwords.json`：与设备 `inst_ctr94_512.bin`（1024B）**103 个 qword 不同**；前 0x2c0 大多同构（指针域差异），**设备在 +0x2c0..+0x3f8 有大量非零内容（0x21a1… PAC 指针、0x11… 代码/数据指针、成对 8B 常量），我们的重建实例在该区几乎全 0** —— 这正是 module 内部对象（代码表/函数表/host 注册）未在 emu 建立的部分。下一步应拿设备实例 [0x2c0,0x400) 的真值（dynamic window 已授权）对齐。


---

## 17. 路线 R：VM 解释执行跑通（rand/time 依赖结论）

### 17.1 补齐 shim 后 VM 返回成功

`scripts/devirt/emu954.py` 新增以下 shim（均有调用点证据，非盲放行）：

| shim | 证据/语义 |
|---|---|
| `_pthread_cond_init/destroy/wait/signal/broadcast/timedwait` | VM 解释器内建 C++ 队列（0x101a77a* 区，`_pthread_mutex_lock` + 队列节点）需要的等待原语；emu 单线程下空返 0 |
| `_pthread_self` | 返回稳定假 pthread_t 指针（0x7e 堆内自指对象）；`_pthread_cond_wait` 等把它当 key 用 |
| `_pthread_get_stackaddr_np` / `_pthread_get_stacksize_np` | 返回 emu 栈顶（STACK_BASE+STACK_SZ-0x10000）/栈长（0x800000） |
| `_getpagesize` | 0x4000（iOS arm64 页大小，VM 内 mmap 对齐用） |
| `_strncpy` / `_strcpy` / `_strcat` | 真实实现（逐字节复制+补 NUL），VM 用于 wasi 路径字符串 |

补齐后：`_dbg_r5.py` 全流程 **token rc=ok、VM 返回 x0=0x0、out57 非零、VM 内 507 万块解释执行、JIT 块 0 个**（此前 0x457/0x45F trap 消失）。

### 17.2 正确执行顺序复验（xvm checklist）

```
preset_launch（真三分配器 + 引擎 init）
  -> 显式 stage-1 0x101A72A1C()   # blocks_delta=506，page+0x460 写新 engine
  -> stage-2 0x101A74DB4(&{0x114726768,1})  # blocks_delta=32，page+0x468 写 module
  -> token_only(staging_ctr94, ctr=93)      # VM 解释执行 507 万块，out57 非零
```

- stage-1 前 engine 也能被 preset 期隐式创建（0x7e0000000940），但显式调用会重建（0x7e0000c43290），说明 once flag 每轮重置/调用点独立。
- engine vs W5b `inst_460_0x400.bin`：**bytes 570/1024、qwords 33/128**；+0x00/+0x08/+0x10/+0x18/+0x20 布局与 device 一致（emu heap 对象指针 vs device dev_heap 指针），`+0x40` emu=0x40 常量 vs device=0x1fbd10e80 指针（字段语义待核，疑为 dep_40 对象）；engine 只在预设期被写，stage-2/token 期间 0 次写。

### 17.3 out57 依赖 time 种子化 rand（A/B 实证）

VM 内 import 调用序列（`_dbg_r7.py` trace，lr 为调用点）：

```
_time(0)   lr=0x101a11da4      # 二进制内 "if(!seeded){srand(time(NULL));}" helper
_srand(x0) lr=0x101a11da8
_rand x7   lr=0x101a110dc      # 第一组 7 次
_time/_srand/_rand x3          # 第二组 3 次（另一 helper）
_time      最后再取一次
```

A/B 实验（`_dbg_r8.py`，只改 `_rand` 返回值/`_time`，其余不变）：

| 组 | rand/time 设置 | out57 前缀 |
|---|---|---|
| golden | 真机 | `01fd285d19a8d2e962410a78…` |
| 1 | rand 全 0, time 0 | `0116d230bdbf04b9e5ef6393…` |
| 2 | rand=0x1234 | `011e5599533a781403910b6c…` |
| 3 | rand=1,2,3,4,5 | `01b935eaa7e7332a7852d939…` |
| 4 | time=1794116887, rand 0 | `01ecf219e8092d7177682c0f…` |

→ **out57 由 rand 序列 + time 值唯一决定**（同 staging/ctr 下换 rand 全变）；golden 对拍必须复现真机 rand 序列。

### 17.4 rand 值消费点（R10 写监视）

`_rand` 返回值在下述 PC 落内存（值原样写入，未经变换）：

- `0x101a6d918` `str w0,[x19,#0x2b4]` → 写 VM 上下文槽（0x7f00007fd914）
- `0x101a6e2e8` `str w8,[x9]`，其中 `x8=[x19,#0x2b4]`、`x9=[x19,#0x20]` → 写 VM 操作数/内存栈（0x7f00007fdc48）

后续由解释器按字节码消费（7+3 个 int 进 VM 栈，再参与 pay56 构造）；当前不假设具体变换，等真机 rand 序列对齐后逐字节判。

### 17.5 新增产物/API

- `scripts/devirt/emu954.py`：Apple libc rand 候选实现已内置（`_srand/_rand/_time/_srandom/_random`，BSD random TYPE_3 语义，seed 来自 `emu.epoch_time`）；支持 `emu.rand_override=[...]` 回放指定序列。
- `scripts/devirt/rand954.py`：候选 PRNG 表（freebsd random TYPE_3 / LCG 1103515245 / MSVC 214013 / glibc_type0）与 `--verify` 前缀比对（拿到真机 seed+序列立即判）。
- `scripts/devirt/_dbg_r13.py`：`--randtrace device_rand.json` 回放真机 rand 序列 + time，跑 token_only 与 golden out57 逐字节比对；已验证 override 机制自洽（回放 R12 序列输出与 R12 完全一致）。
- `artifacts/devirt954/emu_rand_trace.json`：本 emu 的 rand/time 调用序列（阶段/seed/返回值）。

### 17.6 下一步（阻塞项）

1) dynamic 采集 `srand` seed + `rand` 序列（同请求 staging/out57），用 `rand954.py --verify` 判 Apple rand 算法是否一致；
2) 一致后用 `_dbg_r13.py --randtrace` 回放 → 若 out57 == golden 则 s1 纯算链闭合（seed=time(NULL) 秒，可在生成时取当前时间）；
3) 若不一致，按 seed→序列候选表继续排（rand_r/自定义 LCG）；
4) 之后回头修 engine `+0x40` 字段与 dep_40 对象语义（Lead 已记录）。


---

## 18. s1 纯算闭合（rand_r 16807）+ corpus 回测 + preset 独立性 + 集成契约

### 18.1 结论（A 级，可复现）

`scripts/devirt/s1_pure.py` 离线复现 x-mini-s1 token-gen 全链：

```
staging(1116B)  ->  seed = ms("m" in staging line4 b64 JSON) // 1000
                ->  token gen 0x101a7322c (PRNG = Apple rand_r 16807)
                ->  out57 = 0x01 || pay56
                ->  s1_raw = 00 || ctr_byte || 00 00 00 || out57   (62B)
                    ctr = LE32(staging[-4:]) 低字节；staging = P1(msg part) + LE32(ctr)
```

golden 对拍：`out57 == artifacts/xvm_vm/out57_ctr94.bin` 逐字节一致
（`01fd285d19a8d2e962410a78453de974f9392f1c18f227e3fb5d123aceae2ae686b0d5f29ef8a25982349a6fe33bbcd3d024400205d855e470`），重复 3 次稳定。

三条此前失败的必要修正：

1. **msg/ctr 长度**：token gen 入参 msg = staging 去掉尾部 4B LE32(ctr)（capture vm_prod x1=1112、vm_entry x3=1116 佐证）；
2. **seed = staging line4 内嵌 JSON 的 `"m"`（签名毫秒时间）//1000**（本例 1794121167003 -> 1794121167）；
3. **PRNG = Apple `rand_r` 16807**（`state=(16807*state)%2147483647`，返回 31-bit；VM 内调用序 `_time` -> `_srand` -> `_rand`×7，二组 `_rand`×3，最后 `_time`）。BSD random / apple_lcg / msvc 均对不上 golden。

### 18.2 corpus 回测（30/30，Lead task A）

- 语料：`oracle/sign_corpus_20261108_new.jsonl`（194 条含 `s1_raw_b64`/`mua_full`）。
- 重建 staging：`method\npath\nquery\nsha256(body)\n mua_full` + `LE32(s1_ctr)`（s1_ctr 取 `s1_raw[1]` 低字节）。
- 期望 out57 = `s1_raw_b64` 解码后 `[5:]`（57B）。
- 结果：`artifacts/devirt954/corpus_backtest.json`，**30/30 MATCH**（ctr=1..30 全覆盖、seed 1794116887..1794116899、不同 path/body/mua 序列），逐条 1.9–4.6s（engine 一次构建 1.3s 复用）。
- 命令：`python scripts\devirt\_dbg_corpus_backtest.py --limit 30`。

### 18.3 preset 独立性（5/5，Lead task B）

`scripts/devirt/_dbg_preset_indep.py` 对同一 staging 用 5 个 engine 计算：

| 组 | preset | out57 |
|---|---|---|
| 0 | 采集 launch preset（golden 基线） | `01fd285d…b44e70` |
| 1 | 随机 salt(16)/priv(32)/rng_prefix | 完全相同 |
| 2 | 随机 salt/priv + 改 TIOptions（appID/gid/riskResult） | 完全相同 |
| 3 | 另组随机 salt/priv/rng_prefix | 完全相同 |
| 4 | 另组随机 salt/priv + 改 TIOptions/appID/sigCount | 完全相同 |

**结论：out57 只由 staging + seed 决定，与 launch preset（salt/priv/设备材料/TIOptions/appID/sigCount）无关**。最小输入清单 = staging（或 msg+ctr）+ seed（默认从 staging JSON m 推导，可显式覆盖）+ PRNG=rand_r_16807。S1Engine 支持 `preset=None`（采集 preset）或 `preset={salt,priv,rng_prefix,ti,sig_count,app_id}`（合成，零设备材料）。

### 18.4 集成契约（pure/，Lead task C）

**需要拷贝的文件**

| 路径（相对项目根） | 作用 | 必需 |
|---|---|---|
| `scripts/devirt/emu954.py` | unicorn 裸函数仿真框架（段映射、chained-fixup 补丁桩、shim、token_only） | 是 |
| `scripts/devirt/s1_pure.py` | S1Engine 封装（build once + compute(staging)） | 是 |
| `binary_analysis/discover.954.bin` | 源镜像（build 阶段用；运行期读 emuimg/） | 是 |
| `artifacts/devirt954/emuimg/` | `manifest.json` + patched segment `.bin` + `data_syms.json` + `classes.json`（build 产物） | 是（已生成，可直接拷） |
| `artifacts/oracle_d/g2_20261108_1400/` | `mem_glob_0x114F0E000_0x1000.bin`（仅取 salt/priv）+ pool dump（仅校验用） | 仅 `preset=None` 时需要；pure/ 用合成 preset 则**不需要任何采集材料** |
| 可选 `scripts/devirt/_dbg_corpus_backtest.py`、`_dbg_preset_indep.py`、`rand954.py` | 回归/判算法工具 | 否 |

**API/耗时/依赖**

- `eng = S1Engine(preset=None 或 {salt,priv,...})`：构建 1.3–1.6s（preset_launch/合成 init -> stage-1 -> stage-2）。
- `r = eng.compute(staging_bytes, seed=None)`：2–4.6s/次；返回 `out57`(hex)、`out57_b64`、`raw62_b64`、`raw62_hex`、`ctr`、`seed`、`m_field`、`elapsed`。批量复用同一 engine。
- 依赖：项目 `.venv`（Python 3.11 + unicorn 2.1.4 + numpy；无需 capstone/lief 运行期）。
- pure 集成公式：`s1 = std_b64(raw62)`，其中 `raw62 = 00||ctr||000000||out57`，`out57` 来自 compute；`ctr` 来自 staging 尾部 LE32。
- 失败模式：缺 `emuimg/manifest.json` -> SystemExit（先跑 `python emu954.py build`）；staging 里找不到 `"m"` 且未给 seed -> ValueError；VM 返回非 0/out57 空 -> RuntimeError('token gen failed')；out57[0]!=0x01 -> AssertionError。

### 18.5 整核 e2e 现状（Lead task D，开放）

`_dbg_e2e_pure.py`（关 material-injection bridge，只设 rand_algo=rand_r_16807 + epoch=ms//1000）对 A 窗记录 ms=1794116887343 跑完整 core：VM 成功、token gen msg len=684，但 sig/nsig/s1/mua 四头均 DIFF。把 emu 生成的 mua JSON 与真机逐字段对比，**只有两处差异**：

| 字段 | emu | 真机 | 说明 |
|---|---|---|---|
| `o` | `p00b6X6hQmDKlYw1l-c76A` | `rkXPOWU6NHpywnOeDab6kA` | 16B **每请求随机**（194/194 唯一；sha256/md5/HMAC 组合候选全部排除）-> 应作为输入材料（类同 nonce） |
| `u` | `"u":""` | 键缺失 | 设备 uid 为空时 mua JSON 不写该键；emu 里上游 provider 返回空串而非 nil，需定位该 selector/provider 并在 ObjC 模型里返回 nil |

其余字段（a/c/i/k/m/n/p/s/v/k/m）逐字节一致。故整核四头逐字节 MATCH 需要：①把 `o` 16B 作为输入（或让 emu 从其真实随机流出点注入）；②修 `u` 的 nil 语义。二者均为输入/模型缺口，不是算法缺口；s1 链本身已不依赖它们（staging 是 compute 的输入，corpus 30/30 已证）。

### 18.6 产物清单（本阶段新增）

- `scripts/devirt/s1_pure.py`（S1Engine + CLI `--staging/--pairs/--json`；`--pairs` 直接跑 n/n）
- `scripts/devirt/_dbg_corpus_backtest.py` -> `artifacts/devirt954/corpus_backtest.json`（30/30）
- `scripts/devirt/_dbg_preset_indep.py` -> `artifacts/devirt954/preset_independence.json`（5/5）
- `scripts/devirt/_dbg_e2e_pure.py` -> `artifacts/devirt954/e2e_pure.json`（整核 D 实验记录）
- `scripts/devirt/_dbg_r13.py` -> `artifacts/devirt954/r13_*.json`（rand_r golden 对拍）

## 19. rand 消费语义与候选 A payload 命中（收尾记录，2026-11-08）

> 结论级别：**out57 纯算已闭合 = A**；**rand 消费语义（VM 内 rand 值的逐字节换算） = PENDING（算法本体未解项，不影响纯算交付）**。
> 明确口径：**out57 已在 staging+seed 口径下逐字节闭合（真机 corpus 30/30、preset 5/5、payload 回放 10/10），rand 消费语义属算法本体未解项，不影响纯算交付。**

### 19.1 rand 消费点与类型（设备 hook 实测，A）

- 设备 hook（`capture/xhs954_rand_20261108_163559.json`，sha256 `57b6a095898a709dd7816b0a8220b9f4cbc93586a97614adc12b069add2175e1`，66,729 B）：
  `rand@0x18bbe0958`、`prod@0x101a7322c`（token gen）、`vm@0x101a1d988`（VM trampoline）、`s1w@0x1035c16c4`（s1 窗口写出）。
- 同窗口统计：**70 个 token / 700 次 rand 调用 = 每 token 10 次**；每 token 的 10 值分两簇：**7 值 + 3 值**，且**第二簇前 3 值 == 第一簇前 3 值**（同秒重 seed）→ token 内存在**两次 time 种子化的 rand 消费者（两者共存）**。
- 设备序列判定：10 值满足 **rand_r 16807 链**（`16807*v[i] mod (2^31-1) == v[i+1]`，前 7 值 6/6 转移一致），隐含 seed = **1794126958 = floor(捕获开始秒)**；同秒内 70 个 token 共享同一 seed 簇（srand 每 token 重入）。
- 候选 PRNG 对照（第一簇 7 值命中数）：**rand_r 16807 = 7/7**；BSD random TYPE_3 = 0/7；glibc TYPE_0 = 0/7；MSVC rand = 0/7 → 类型判定 **rand_r 16807**（与 s1 纯算 golden 所用 PRNG 一致）。
- emu 侧同构：VM import 通用 trampoline `0x101a11058`（`blr x19`，x0=fn，x1=args，x2=argc）→ `_rand` 返回 LR=0x101a110dc；消费点 PC `0x101a6d918`（`str w0,[x19,#0x2b4]`）与 `0x101a6e2e8`（`ldr w8,[x19,#0x2b4]; ldr x9,[x19,#0x20]; str w8,[x9]`，落 VM 栈 0x7f00007fdc48）；`srand(time(0))` helper `0x101a11d90`（`_time` LR=0x101a11da4 → `_srand` LR=0x101a11da8），另有仅 `time(0)` 的 `0x101a11dbc`。
- 两者共存的第二源：nonce 走 `arc4random_buf`（emu shim 记录每 core 1 次，`emu.rng_pool` 先消耗 rand16=rng_extra 再 fallback），与 VM 内 `_rand` 10 值并行存在、互不替代。

### 19.2 候选 A：rand payload 回放命中（A）

- 候选 A 定义：把设备/PRNG 产生的 10 个 rand 值按序作为 VM `_rand` 的返回值回放（`emu.rand_override`）。
- 实验（`scripts/devirt/_dbg_r13.py --algo rand_r_16807 --time 1794121167 --values 976566242,2078798920,961995397,1999742763,1557542191,1933430854,1597300421,976566242,2078798920,961995397`，staging=`artifacts/xvm_vm/staging_ctr94.bin`，ctr=93，msg=1112B）：
  - out57 = `01fd285d19a8d2e962410a78453de974f9392f1c18f227e3fb5d123aceae2ae686b0d5f29ef8a25982349a6fe33bbcd3d024400205d855e470`，与 golden **57/57 字节 MATCH**（`artifacts/devirt954/r13_payload_replay.json`，sha256 `f8809551afe2d1fb1f8dc57aba00cbae86a68807bdd724c67fbe7c2653d749ed`）。
  - 10 个回放值全部命中（序列层 10/10：前 7 为 rand_r(seed) 首簇、后 3 为首簇前 3 值重启）→ **候选 A payload 命中 = 10/10 值 + 57/57 字节**。
- 含义：VM 的随机输入面 = 这 10 个 rand 值（不含 nonce）；out57 对它们确定性；rand_r 16807 + seed 可**离线纯算**这 10 值，无需设备。

### 19.3 未解：卡点与已排除假设（PENDING）

- 卡点（算法本体）：VM 解释器把这 10 个 int 写入 VM 栈后，参与 pay56 的**逐字节换算语义**（哪些操作码、哪些立即数）尚未单步还原；即“rand 值 → pay56 字节”的 VM 字节码语义未逐条语义化。
- 卡点（seed 语义边界）：设备窗口 seed = floor(捕获开始秒)（同秒 70 token 共享）；语料窗口以 `staging` JSON `m` 的 `m//1000` 作 seed（30/30 命中）。seed 与签名毫秒 `m` 的 ±1 秒关系需多窗口统计确认（Lead 侧 vd 统计 seed_delta_hist={0:27,-1:8} 属另一字段，仅供参考）。
- 已排除假设（均有 A/B 证据，见 `artifacts/devirt954/emu_rand_trace.json`）：(a) BSD random TYPE_3；(b) glibc TYPE_0；(c) MSVC rand；(d) 固定常数/全零 rand；(e) seed = m 毫秒值直接参与。证据：同 staging 仅改 rand/time 时 out57 全部变化且与 golden 不一致；换成 rand_r 16807 + 秒 seed 后逐字节一致。
- 影响范围：**不影响 s1/out57 纯算交付**——输入边界 = staging + seed（秒），rand 值由 rand_r 16807 确定性生成；语料 30/30、preset 5/5、payload 回放 10/10 一致。

### 19.4 产物登记（本轮新增/登记）

| 文件 | 大小 | sha256 | 说明 |
|---|---|---|---|
| `artifacts/devirt954/emu_rand_ablation.json` | 2,712 | `e19da8d86f6d50073f36eb65e510363c20417c306c55080343fb77bbe9ac430e` | 本次 ablation 全量结果（设备序列判定/候选 A 回放命中/seed 对照） |
| `artifacts/devirt954/emu_rand_trace.json` | 1,734 | `ef9fd09c2b9a42210a8c6910bf1db377a214fd7148fcbd8d540335e4c9d0c215` | emu 侧 rand/time 调用序（seq/LR/返回值/out57） |
| `artifacts/devirt954/r13_payload_replay.json` | 493 | `f8809551afe2d1fb1f8dc57aba00cbae86a68807bdd724c67fbe7c2653d749ed` | 候选 A payload 回放 MATCH 记录 |
| `capture/xhs954_rand_20261108_163559.json` | 66,729 | `57b6a095898a709dd7816b0a8220b9f4cbc93586a97614adc12b069add2175e1` | 设备 rand/prod/vm/s1w hook 窗口 |
| `scripts/devirt/analyze_rand_capture.py` | — | — | 设备 rand 捕获分析（分类/分簇/PRNG 候选） |
| `scripts/devirt/_dbg_rand_ablation.py` | — | — | 候选 A 回放与对照实验（生成上面 ablation json） |

### 19.5 判定级别

- **out57 纯算（s1 链）= A**：staging+seed 逐字节闭合，30/30 + 5/5 + 10/10。
- **rand 消费语义（VM 内 10 int → pay56 字节）= PENDING**：已排除 5 类候选、已锁定 rand_r 16807 与消费点，剩余为解释器字节码语义；按 Lead 口径不再空转。
