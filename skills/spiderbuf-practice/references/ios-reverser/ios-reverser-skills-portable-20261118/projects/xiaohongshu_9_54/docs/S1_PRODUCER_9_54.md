# 9.54 s1 producer 静态第二意见（独立于 xvm954）— task-12

- 任务：task-12「b64/门面链收口」独立静态互证（Lead m01319 最终口径）。
- 目标问题：x-mini-s1 的 62B raw（`00 | LE32(ctr) | out57(57B)`）在哪组装、能否纯算；并对 xvm954 的结论做逐条独立复核（一致/不一致/无证据）。
- 版本锚点：小红书 iOS **9.54 / build 9540813**；主二进制 `projects/xiaohongshu_9_54/binary_analysis/discover.954.bin`，sha256 `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89`。
- 证据类型：纯静态（capstone 反汇编 + 抽象解释 + 常量/调用者扫描），无设备。判官：xvm954 的 `token_chain_9_54.json` / `vm_func0_scan.json` / `engine_object_layout.json` 与本文件「差异表」互证。
- 机读产物：`projects/xiaohongshu_9_54/artifacts/lane954/vm_ctx_field_reads.json`（flat 25 行；sha256 见 §10）。

## 1. TL;DR

1. s1 的 62B raw 不在 sign core 内组装，而是在 **token generator 0x101a7322c**（native CFF，0x101a7322c–0x101a74db4，约 7KB）内组装：staging=`msg||LE32(ctr)` → VM 调用 0x101a1d988 → out57 缓冲（`01 || pay56`）→ **wrapper62 0x101a73368–0x101a733c8** 拼出 62B → **in-app base64 编码器 0x101a02d90** 编码成字符串（标准字母表 0x1156b9de0）。
2. 62B 布局精确为 **`[0]=0x00 | [1..4]=LE32(ctr) | [5..61]=out57`**（out57 首字节恒 0x01）。语料上「6B 外壳 00<ctr>00000001」是字节视图巧合：`[0..1]` 读成 BE16 恰为 ctr 低 16 位、`[2..5]` 恰为 `00 00 00 01`，实际是 `00 + LE32(ctr) + 01`。
3. `x-mini-s1 = base64(62B)`，编码器为 App 内自有函数 0x101a02d90（非系统 NSData API），标准字母表 + '=' padding，62B → 84 字符。
4. 对 xvm 结论：**A 级链条逐条一致**（staging 布局、ctr 全局、57/120 常量、invoke 五参数与返回、62B 壳逐字节、b64 在链内）；**2 处 xvm 标注与指令不符**（`ctx_fields.json` 的字段标签把全局页/栈帧访问混入 arg0/arg3，见 §5）；**b64 具体实现与 4 个调用点、ctx 一级字段清单由本工作首次给出**。
5. 引擎侧（payload57 计算体 0x101a27b60，ctx=arg0）真实一级字段读取只有两个：**`ctx+0x10`（8B，多态对象指针，12 次作 helper 首参）与 `ctx+0x18`（8B，作 0x101a7162c 首参）**；rest 均为 frame slot、全局页（adrp 0x11473F000 / canary 页 0x111F28000）、dispatch 表（0x1113D7000）访问。devirt 若 0x45F 是字段缺失，应优先核这两个偏移（及其二级对象）。

## 2. s1 62B 数据事实（oracle 语料）

- `oracle/sign_corpus.jsonl`：`s1` = 标准 base64（带 '=' padding）84 字符，raw 62B。
- 实例：`s1_ctr=174` → raw shell `00ae00000001…`；`s1_ctr=1` → `000100000001…`；`s1_ctr=2` → `000200000001…`。
- 解析规则（本工作修正）：`ctr = LE32(raw[1:5])`；`raw[0] == 0x00`；`raw[5:] = out57` 且 `out57[0] == 0x01`；`pay56 = out57[1:]`。
- 与 mua.c 不同步（174 vs 333 / 1 vs 1 / 2 vs 3），是独立全局原子计数。

## 3. 62B 组装点与 b64（指令级）

### 3.1 token generator 0x101a7322c 内（0x101a7322c–0x101a74db4）

- staging 组装（与 xvm 一致，逐条实证）：
  - 0x101a74bc0 `memcpy(staging=[x19+0xf0], msg=[x19+8], len=[x19+0x28])`（0x107d9cb1c=memcpy）。
  - 0x101a74be0 `staging[len+0] = ctr&0xff`；0x101a74bf4 `staging[len+1] = ctr>>8`；0x101a74c0c `staging[len+2] = ctr>>16`；0x101a74c18 `frame[0x107] = ctr>>24`，随后 0x101a73e80 `staging[len+3] = frame[0x107]`。
  - 0x101a74c1c `in_len = len+4 → [x19+0x108]`。
- VM 调用（唯一站点 0x101a73ea0）：`x0=[x19+0xb0]`（=engine instance [0x114F11460]）、`x1=0`、`x2=staging`、`x3=in_len&0xffffffff`、`x4=out57=[x19+0xc8]`、`x5=[x19+0xbc]=57`；返回 buffer=[x19+0x60]、len w0→[x19+0x68]。
- 长度常量：0x101a778c0 `mov w0,#0x39; ret`（=57）、0x101a778c8 `mov w0,#0x78; ret`（=120）；调用点 0x101a746b4 / 0x101a74994。
- 62B 壳（0x101a73368–0x101a733c8，逐字节）：
  ```
  out[0] = 0x00                                  (0x101a7336c strb wzr,[x8])
  out[1] = u8  [x19+0x117] (= ctr&0xff 侧载)      (0x101a73370 ldrb / 0x101a73378 strb [x9])
  out[2] = ctr>>8; out[3] = ctr>>16; out[4] = ctr>>24   (0x101a73388/0x101a73398/0x101a733a8)
  out[5..61] = memcpy(out57, [x19+0xbc]=57B)      (0x101a733b0 add x0,x8,#5; 0x101a733bc bl memcpy)
  len = 57+5 = 62 → [x29-0xac]                    (0x101a733c4 add w8,w8,#5; 0x101a733c8)
  ```
- **base64 编码器 0x101a02d90（本工作新定位）**：
  - ABI：(x0=dst_ptr, x1=dst_cap, x2=&out_len, x3=src_ptr, x4=src_len)；`x0==0 && x1==0` 时只算长度（写 *x2，返回 0）；否则编码、写 NUL 结尾、*x2=产出字符数；错误返回 -0x2a。
  - 证据：0x101a02db4 `cbz x4`；0x101a02dbc `mov w8,#3; udiv x8,x4,#3`；0x101a02dc0/0x101a02dcc `add/cinc` 计算 ceil(4/3·len)；0x101a02e20–0x101a02e78 每 3 字节 → 4 字符主循环（`lsr x2,x28,#2`、`lsl/and #0x30`、`lsl/and #0x3c`、`and x2,x22,#0x3f`，每个都 `bl 0x101a031dc` 后 `strb`）；尾部空位写 `mov w0,#0x3d`（'='）（0x101a02ee8-0x101a02f10）；成功 `mov w0,#0`、0x101a02f28 `strb wzr,[x24]`。
  - 字母表：`0x1156b9de0` = `ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/`（标准 b64，非 url-safe）；反向表 0x1156b9e20（0x7f 填充）/0x1156b9e60。
  - token gen 内 4 个调用点（全部 62B）：
    | 调用点 | 形态 | 参数 |
    |---|---|---|
    | 0x101a737fc | 长度查询 | x0=0,x1=0,x2=[x19+0x50],x3=[x19+0xd8],x4=[x29-0x98] |
    | 0x101a73d74 | 编码 | x0=[x19+0x10],x1=[x29-0xa8],x2=[x19+0x48],x3=[x19+0xd8],x4=[x29-0x98]=62 |
    | 0x101a74328 | 长度查询 | x0=0,x1=0,x2=x19+0x38,x3=[x19+0xd8],x4=0x3e(62) |
    | 0x101a74764 | 编码 | x0=[x19+0x10],x1=[x29-0xc8],x2=x19+0x40,x3=[x19+0xd8],x4=0x3e(62) |
  - 即 token gen 对同一个 62B 缓冲（[x19+0xd8]）做**两组** b64（各自先查长度再编码）；两组输出槽 ([x19+0x48/0x40] 长度 + [x19+0x10] 缓冲) 说明生成器同时产出两个 62B 派生字符串。xvm 链证明 s1（0x1035b9660）与 vd（0x10359d2bc）调用同一 generator ⇒ 两个字符串分别对应 s1/vd 两个 header；具体哪个槽喂给哪个 header 属**无证据**（见 §6）。
- 调用方复核：s1 侧 0x1035b9650–0x1035b9660 `ldp x1,x0,[sp,#0x18]; add x2,sp,#0x68; add x4,sp,#0x60; mov w3,#0x78; bl 0x101a7322c` → 0x10323f9d8 构造 std::string；vd 侧 0x10359d290–0x10359d2bc `x20=Swift 字符串指针（small-string 判别 csel）、bl 0x107d9d108 取长→x1、x2=x29-0xd8、x4=sp+0x648、w3=0x78、bl 0x101a7322c`。两端一致。

## 4. 引擎字段读取清单（0x101a27b60，ctx=arg0，按偏移升序）

`0x101a27b60` 是 payload57 的实际计算体（native CFF，size 0x6b18；xvm 已给 117 br）。抽象解释（taint = (参数序号, 偏移路径)，frame slot 持久化，5 趟 fixpoint，CFF 边界仅清 caller-saved）结果：

| ctx 偏移 | 宽度 | 指令 | 用途 | 二级 |
|---|---|---|---|---|
| +0x10 | 8B | 0x101a29974 `ldr x8,[x8,#0x10]`（ctx 由 [x19+8] 取出） | 存入 frame slot 0xa8，随后作 x0 传给 12 个 helper：0x101a697dc×6、0x101a697ec×2、0x101a6982c×2、0x101a6981c×2（0x101a27d1c/0x101a27f2c/0x101a280f0/0x101a28364/0x101a287c0/0x101a2899c/0x101a28ac4/0x101a28d50/0x101a28df0/0x101a2905c/0x101a290e8/0x101a2982c） | helper 是 u32 类型标签薄分派（`ldr w8,[x0]; cbz w8,→impl; b impl2`；impls 0x101a63ad8/0x101a63ba0/0x101a63c80/0x101a63d54/0x101a63dd8/0x101a720b4/0x101a72020）⇒ 指向多态对象；其 impl 内部字段未展开（无证据） |
| +0x18 | 8B | 0x101a27da0 `ldr x24,[x8]`（x8=ctx+0x18，地址由 0x101a284b8 `ldr x8,[x19,#0xa0]; add x8,x8,#0x18` 构造） | 作 x0 调 0x101a7162c（x1=静态数据 0x11473e4e3、w2=3、x3=&局部字节）@0x101a27dd4 | 0x101a7162c 内部未展开（无证据） |

其它实参（同函数内，非 ctx 字段）：
- arg1（x1）：staging 目标缓冲——0x101a28f7c `ldur x2,[x29,#-0xc0]; ldur x1,[x29,#-0xb0]; ldr x0,[x19,#0x10]; bl 0x107d9cb1c`（memcpy）。
- arg2（x3）：输出结构指针——0x101a2970c `ldur x9,[x29,#-0xa8]; ldr x10,[x19,#0x18]; str x9,[x10]`（8B 写）。
- arg3（x2）：长度/计数——0x101a29c28 `add x1,x8,#1` 后 `bl 0x107d9c488`（bzero 长度）；0x101a2997c `str w8,[x19,#0xb4]`（低 32 位存 frame）；0x101a27e94 `cmp x8,x9`。
- entry 的 x20–x28 全部是 adrp 全局页基址（0x11473F000 业务全局页、0x111F28000+0x7b8 栈 canary、0x1113D7000+… dispatch 表），**不是 ctx**。

## 5. ctx 构造与字段写入清单（Lead 指定四函数）

| 函数 | 写入/行为 | 证据 |
|---|---|---|
| 0x101a1ec18（size 0xfb4） | 纯透传：prologue `mov x19,x3; mov x20,x2; mov x21,x1; mov x22,x0`；0x101a1eef0 `mov x0,x22; mov x1,x21; mov x2,x20; mov x3,x19; bl 0x101a27b60`；对 arg0 无字段写（仅 call-arg） | 0x101a1ef00 唯一 BL=0x101a27b60；全函数 7 个 bl（0x107d9c48c×2、0x107d9c6d4×2、0x101a1fbb8、0x101a27b60、0x101a1fbcc） |
| 0x101a1e5fc（size 0x61c） | arg1+0 写 4B（0x101a1e690、0x101a1eb64）；arg0 作 call-arg（0x101a1e940 `bl 0x101a254e0`） | 由 t_vmctx 输出 |
| 0x101a1cb74（size 0x640） | arg0+0 写 4B（0x101a1ce94、0x101a1d140）；只调 0x101a1fbb8 / 0x101a1c4ec | 由 t_vmctx 输出；与 xvm builder stores（`str w8,[x19]` off 0）一致 |
| 0x101a74db4（上游 stage2） | 0x101a75ef0 `ldur x3,[x29,#-0x100]; ldur x0,[x29,#-0xd0]; ldur x1,[x29,#-0xc0]; mov x2,x20; bl 0x101a1ec18`，返回 w0 存 [x29-0xb0] 与 0 比较 | 链上唯一方式 |

> 注：这四个不是「engine 对象字段填充器」，而是把四参数透传给 compute 的包装层。真正的 engine 对象由运行时构造（xvm：instance 0x114F11460 为 __DATA_BSS，writer 0x101A730AC stage-1）；本工作在该函数尾部区域还找到一个**与 ctx+0x10 语义吻合的构造函数** 0x101a2e4a8（`cmn w1,#0xd02; bl 0x101a59f3c` malloc；bzero；子对象构造 0x101a14944(+0x48)/0x101a14a38(+0x88)；成功时 `str x0,[obj+0x10]`、`str w1,[obj+0xce8]`、`[obj+0xcf0]=obj+0xd00+size`、`[obj+0xcf8]=obj+0xd00`，返回 obj），**obj+0x10 = 构造入参指针**，与 compute 读 ctx+0x10 的用途一致；但该 obj 是否就是 0x114F11460 实例无静态证据（无证据，见 §6）。

## 6. 差异表（vs `artifacts/xvm954/engine_object_layout.json` + `ctx_fields.json` + `token_chain_9_54.json`）

共 **14** 条：一致 7 / 不符 3 / 无证据 4。

### 一致（7）
1. s1/vd 生产者 = 0x101a7322c；caller 0x1035b9660(s1) / 0x10359d2bc(vd)。
2. VM 调用点 0x101a73ea0，五参数（x0=instance、x1=0、x2=staging、x3=in_len、x4=out57、x5=57）与返回写回（buffer→[x19+0x60]、len w0→[x19+0x68]）逐条一致。
3. staging = msg||LE32(ctr)：0x101a74bc0 memcpy + 0x101a74be0/bf4/c0c/c18 + 0x101a73e80 + 0x101a74c1c in_len=len+4。
4. ctr 全局原子 0x114741EE0：0x101a74a14 `adrp x8,#0x114741000; add x8,x8,#0xee0; ldar w8,[x8]`。
5. 长度常量 57 / 120：0x101a778c0 / 0x101a778c8（`mov w0,#0x39/#0x78; ret`）。
6. 62B 壳逐字节：0x101a73368–0x101a733c8（00 | ctr[7:0] | ctr[15:8] | ctr[23:16] | ctr[31:24] | out57）。
7. b64 在链内且标准：**本工作补全实现 = 0x101a02d90，字母表 0x1156b9de0（A-Za-z0-9+/），'=' padding；token gen 内 4 个调用点**。
   附：`vm_func0_scan` 的 in_frame（[x19+8]=in、[x19+0x10]=in_len、[x19+0x18]=out_cap、[x19+0x20]=out）与本工作 compute 的 arg 角色一致。

### 不符（3）—— xvm `ctx_fields.json` 的字段标签不可作为 engine 布局
1. `fields`/`accesses` 把 `[x24,#0x150]`（sites 0x101a27f48/0x101a27fc0/0x101a2820c/0x101a286a8/0x101a28970）标为 **"arg0+0x150"**；实际 `x24` 在 entry 由 0x101a27be4 `adrp x24,#0x11473f000` 置为**全局页基址**，`ldr x10,[x24,#0x150]` = 读 0x11473F150 全局数据，非 ctx+0x150。
2. `accesses` 把 0x101a27b84 `ldr x8,[x8,#0x7b8]` 标为 "arg3+0x7b8"；实际 x8 来自 0x101a27b80 `adrp x8,#0x111f28000` + ldr（canary 页 __stack_chk_guard），非 arg3。
3. `fields` 把 0x101a27ba8 `strb w8,[x19,#0x45]` 标为 arg3 写；实际 x19=sp（本函数 frame 基址），`[x19+0x45]` 是栈内 flag 字节（arg0 空检查结果），非 arg3 字段。
   ⇒ 其 "arg0/arg3" 是材料桶（frame slot/全局页/实参混桶），据此抄布局会造出不存在的偏移；本工作的一级清单只有 ctx+0x10/+0x18。

### 无证据（4）
1. `ctx+0x18` 值语义：只作为 0x101a7162c 首参（x1=静态数据区 0x11473e4e3、w2=3、x3=&out）；0x101a7162c 为大 CFF（0x70 帧、引 0x114741000 页），内部未展开。
2. `ctx+0x10` 指向对象的二级字段：helper 依 tag（对象 +0 的 u32）分派到 0x101a63xxx/0x101a720x4，impl 内部字段未展开。
3. guest function 0 实体 / `x8@vm_fn=0x11924e070`（Mach-O 之外，xvm 结论），本工作未独立复核。
4. token gen 内两组 b64 输出与 header（`x-mini-s1` / vd）的对应归属；两个 62B 缓冲是否同一缓冲（[x19+0xd8]）两次编码前内容是否变化。

## 7. 对 0x45F / devirt 的影响（判据级）

- 0x45F 是 VM 内部错误返回。从本工作读出的 compute 契约看：compute 只读 **ctx+0x10（多态对象指针）与 ctx+0x18（第二指针）**，并依赖 x1=staging、x3=out_cap、x2=len 三个实参；frame 内 in/out 槽由 wrapper 写。
- 因此 devirt 重建 engine 对象时必须保证 +0x10 / +0x18 两个字段存在且指向它自己的等价对象（+0x10 对象需具备 tag 与 tag 对应 impl 行为，+0x18 供 0x101a7162c 消费）；`ctx_fields.json` 里 "arg0+0x150 等" 不是必需字段，不要据此扩对象。
- 若 devirt 的 0x45F 出现在 compute 入口前（VM invoke 层），则优先核 `engine instance [0x114F11460]` 的 stage-1 writer 0x101A730AC 与 `engine_holder_qa=128`/`module_holder_qa=64` 两段（xvm 已列）。

## 8. 一次性修正记录（供 xvm/文档口径）

- s1 62B 结构：`00 | LE32(ctr) | out57`；out57 首字节 0x01 属于 **out57（VM 输出）**，不是外壳常量；「6B 外壳 BE16(ctr)+BE32(1)」应废弃。
- b64 编码器 = 0x101a02d90（标准字母表 0x1156b9de0），不是系统 API、不是 0x10358f0c8（后者属 sign core 内 encrypt 门面链）。
- xvm `ctx_fields.json` 的 "argN+off" 标签是材料桶，不是结构体偏移。

## 9. 复现

- 脚本（均在 `projects/xiaohongshu_9_54/binary_analysis/lane954/`）：
  - `t_vmctx.py`：prologue 扫描 + taint 抽象解释（5 趟 fixpoint）；`python t_vmctx.py`（compute+builders）→ 写 `artifacts/lane954/vm_ctx_field_reads.json`。
  - `_verify_chain.py`：本文件 §3 的逐条反汇编复核（57/120、ctr、invoke、wrapper62、s1/vd 调用点）。
  - `t_b64_find.py`：base64 字母表定位（本轮用于 0x101a02d90/0x1156b9de0 的确认，扫描框架保留）。
- 依赖：`.venv`（capstone）、`scripts/sig/x54.py`（段表/va2off）。

## 10. 产物 hash

| 文件 | 大小 | sha256 |
|---|---|---|
| `artifacts/lane954/vm_ctx_field_reads.json` | 14,863 B | `0533b37266de7168f64048fc0cfcffc3eb74db6296a3c057e853b61ce2db3090` |
| `binary_analysis/lane954/t_vmctx.py` | — | 生成器（可复跑） |

> 本文档自身 sha256 在交付汇报中给出（写盘后计算，避免自引用）。

## 11. 变更历史 / 状态

- 2026-11-08：首版（task-12 收口）。静态链：token gen → staging → VM invoke → out57 → wrapper62 → b64；ctx 一级字段 = +0x10/+0x18；差异表 14 条（一致 7 / 不符 3 / 无证据 4）。
- 未解（承接 xvm）：guest function 0 实体、ctx+0x10 二级对象 impl、ctx+0x18 消费函数内部、两组 b64 输出归属。
