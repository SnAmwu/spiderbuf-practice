# Lead 侧 9.54 反混淆/纯算 关键锚点（2026-11-08）

> 本文件只记录 Lead 独立复算/反汇编得到的可复核锚点，供 lane954/xvm954/mua954/devirt954 使用。
> 证据类型：A = capstone/字节级核验；B = 结构推断待验证。所有 VA 均为 9.54 主二进制
> `binary_analysis/discover.954.bin`（sha256 d50f4fe6…cf1f89，Base 0x100000000，__TEXT fileoff 0）。

## 1. 9.54 GF/lane 引擎：内联进 sign-core dispatcher 区（A）

- 区域：`0x1035b9f8c`（sign core 入口）– `0x1035c9000`，共 15,389 条指令（capstone 线性扫）。
- **252 处 `mov w8, #0x1b`**（GF(2^8) 多项式 0x1b；9.38 老引擎为 244 个 GF op），首 `0x1035bbb3c`、末 `0x1035c722c`；
  每 4KB 分布：bb000=7、bc000=23、bd000=22、be000=23、bf000=23、c0000=23、c1000=14、c2000=22、
  c3000=23、c4000=23、c5000=22、c6000=23、c7000=4。
- **X26 状态基址 = sp + 0x1000**：`0x1035ba8e4: add x26, sp, #1, lsl #12`；
  x26 字节读写（ldrb/strb/ldrsb/str [x26,…]）2,219 处，范围 `0x1035ba908`–`0x1035c72c8`。
- 结论：9.54 的 lane 白盒 = 同一 GF 网络的**扁平化内联版本**，不是 9.38/9.45 的独立直线函数。

## 2. 旧 9.38/9.45 GF 引擎地址对照（A，用于复核但不可直接搬）

| 版本 | 二进制 | GF 代码位置 |
|---|---|---|
| 9.38 | `projects/xiaohongshu/ipa/discover.decrypted`（396,678,512B） | VA 0x102815440 起（`mov w8,#0x1b; mov w9,#0x108…`，sig_first_half.py 注释来源） |
| 9.45.2 | `projects/xiaohongshu/ipa/discover.9452.proper.bin`（391,110,432B） | VA 0x102634290 起（9.38 0x102815578 的 24B 窗命中） |
| 9.54 | discover.954.bin | **无该 24B 字节窗** → 重新编译/内联，见 §1 |

→ `sig_first_half.py` / `gf_sig_engine.py` 的 GF 表来自 9.38；`lane_matrix_9_54.md` 用其直算 9.54 得到 0/105 属预期，
不可据此断言“材料不同”，必须从 9.54 内联代码重抽 op 序列（252 vs 244）。

## 3. 标准 SHA-256（非白盒）函数（A）

| 角色 | VA | 说明 |
|---|---|---|
| SHA256_Init | 0x103606c3c | 从 0x1156ba680 载 IV（6a09e667…5be0cd19）+ 0x1156ba6a0 载 8B |
| SHA256_Update | 0x103606c64 | ctx[0]=count、ctx+0x28=block buffer，调 Transform |
| SHA256_Transform | 0x103606d3c | 标准 SHA-256 压缩（K 表 @0x11556f3cc） |
| SHA256_Final | 0x10360764c | 0x80 padding + 长度，输出 32B |

调用点（sign core 内）：Init 0x1035ba0c8 / Update 0x1035ba0fc / Final 0x1035ba11c；
HMAC 函数 0x1035ca544 内部也会调用 Init/Update/Final。
→ 结论：此前文档把 0x103606c3c/64/74c 标为“白盒 engine_init/update/final”是误标，它们是 SHA-256。

## 4. d/crypto helper 0x103607844（A，非 lane 引擎）

- 9.45 对应起始 VA 0x102681378（0x102681374 是 4B `ret` 填充，不可当函数头）。
- 形态：stack 0x340，96 个 `bl`（主要到 0x103608240 / 0x10360845c），大循环。
- 调用者：0x101b2349c、0x1035cabe8、0x1035cac00（d/register blob 链）、0x1035ee354、0x1035ee368。
- 判定：d blob / Xy-Ter-Str 类加密 helper，B 级待 mua954 与 devirt954 确认；不是 lane 引擎。

## 5. 工具

- `scripts/lead/find_callers.py`：numpy 向量化扫 __TEXT 全部 BL/B，给任意 VA 找调用点。
- `scripts/lead/locate_gf_engine_954.py`：用旧 9.45 字节窗在 9.54 中定位（统一 delta 0xF493B0 区段是 Swift/runtime 公共代码，勿误判为 GF）。
- `scripts/lead/engine954_tables.py`：引擎函数反汇编+ADRP 目标扫描（注意 `scripts/sig/x54.py` 的 `va2off` 必须用于 __RODATA/__DATA，不能用 va−0x100000000）。
- `scripts/lead/compare_smc_tables_945_954.py`：9.45 SMC 表比对（9.45 文件 0x114ae9b60 处是字符串段，旧 SMC 地址疑似 9.38 时代，需重定位）。

## 6. 待办（Lead）

- lane954：重抽 252 个 GF op + x26 注入/抽取偏移，对拍 oracle sig_lane16_hex/nsig_lane16_hex。
- devirt954：CFG 覆盖 0x1035bbb3c–0x1035c72c8 + GF block 映射。
- xvm954：s1 pay56 每请求执行（已证 distinct_pay56==记录数，ctr 同窗严格递增）。
- mua954：asrnote_corpus（47 请求/93 响应）与 internal_hmac（S4 97/97）已可用；d/vd/cfg 分型。

## 7. S 链经验闭合（A，oracle/internal_hmac.jsonl + sign_corpus 实证）

- ROOT_KEY（32B hex）：`029e212aad7ba2892807b2ef9d878ecf5303aeabee4da2664ef8a05a0a48c60f`
- day = mua.m // 86400000；`ek = HMAC(ROOT_KEY, "EPOC" + LE32(day))`（S1 out）
- `nk = HMAC(ek, "NONC" + nonce_ascii)`（S2 out；S2 out == S5 key，d16_zero 104/104）
- `tk = HMAC(ek, "TOKN" + nonce_ascii)`（S3 out；S3 out == S4 key，105/105）
- `S4 out = HMAC(tk, msg4)`（probe6 97/97）；`S5 out = HMAC(nk, P2)`，且 nsig bytes16..31 == S5out[16:32]
- sig bytes16..31 == sha256(P1)[16:32]（A 级 1636/1636）；sig bytes0..15 = lane16（待还原）
- bankA 假设 = `S5out[:16]`（注入点 0x1035bbafc 紧接 S5 调用 0x1035bbaf0，源 x25+0x478=sp+0x2630=S5 out）
- bankB = `sha256(P1)[:16]`（源 x25+0x3f0=sp+0x25a8=第二次 SHA-256 final 输出）

## 8. 相位图（devirt954 静态复核，A/B；供 lane/xvm 对照）

| 阶段 | VA | 缓冲 |
|---|---|---|
| SHA256(body) init | 0x1035ba0c4 | state=sp-0xf8 |
| SHA256(body) update | 0x1035ba0f4 | payload=x22[0]/[8] |
| SHA256(body) final | 0x1035ba100 | out=sp+0x25a8 |
| hex32(body digest) | 0x1035ba148 | std::string sp+0x23c8 |
| HMAC-init | 0x1035ca06c | — |
| key prep | 0x1035ba258 | key32=sp+0x2578 |
| chrono now | 0x1035ba174 | ms sp+0xcf8 / day sp+0xd08 |
| SecRandomCopyBytes(16B) | 0x1035ba1b8（回退 0x1035ba1f0） | nonce=sp+0x2598 |
| hex(nonce) | 0x1035ba23c | sp+0x2360 |
| to_string(ms/day) | 0x1035ba224 / 0x1035ba24c | sp+0x2378 / sp+0x2348 |
| S1 ek | 0x1035ba2a4 | out sp+0x2550 |
| S2 nk | 0x1035ba3a0 | out sp+0x2530 |
| S3 tk | 0x1035ba494 | — |
| S4 + take16 | 0x1035baadc / 0x1035baaf0 | — |
| S5 | 0x1035bbaf0 | out x25+0x478=sp+0x2630 |
| 反篡改 flag | 0x1035ba2a8→0x1019fd90c；0x1035ba3a4→0x1019fd984 | 读 __DATA 0x114727a55/a5b，写 0x1147266d0 |

- core ABI（0x103591bc0 反汇编）：x8=&返回缓冲，x0=method cstr，x1=method len，x2=url cstr，x3=url len，x4=&payload24{ptr,len@8,tag@16}。
- libc++ std::string = 24B（short: inline23+size@23；long: ptr@0,size@8,cap@16，byte23 符号位=long）。

## 9. oracle 语料（A 级已核验）

| 文件 | 大小 | 内容 |
|---|---|---|
| oracle/sign_corpus.jsonl | 8,943,579B | 1636 条 [sign]（38 条 url 1200 截断已排除），sig/nsig 1636/1636，含 s1_raw_b64/pay56、mua 拆分、headers |
| oracle/sign_corpus_truncated.jsonl | 56,758B | 38 条截断样本（仅参考，不入分母） |
| oracle/internal_hmac.jsonl | 842,015B | 1008 条 S1–S5 site dump：S1 201/S2 202/S3 202/S4 202/S5 201（d16_zero 全 S 有 out；probe6 仅 S4 有 out 97） |
| oracle/asrnote_corpus.jsonl | 402,498B | 140 条（47 请求 cfg12/register11/profile13/prb11 + 93 h2 `_R` 响应） |

## 10. lane net / s1 / devirt / xvm 现状

- lane954：net_ops_9_54.txt 20,357B（252 gf + 64 xor2 + 32 xor3，x26 节点 383，地址序=执行序已闭合）；bankA X26 偏移 `[0x00,0xb8,0xc8,0xd5,0x10,0x160,0x170,0x17d,0x20,0x210,0x21d,0x2b0,0x2d,0x2bd,0x34d,0x3d9]`（byte0 注入时 ORR #0x80）；bankB `[0x990,0x9a0,0x9b0,0x9bd,0xa48,0xa58,0xa65,0xaf0,0xb00,0xb0d,0xba0,0xbad,0xc40,0xc4d,0xcdd,0xd69]`；额外 3 注入 X26[0xff8]=[sp+0xcd0] 低字节、X26[0xfe0]=[sp+0xcc0] 低字节、X26[0x500]=bl 0x1035b96f8 返回低字节。
- lane 出口：16 个收集器 `ldrb [x26,A/B/C] → eor → strb [sp+0x25a8+k]`（ptr 槽 sp+0x1b70+k）；已见 lane[15]=[0xe61]^[0xe5a]^[0xe62] @0x1035c72c0、lane[12]=[0xa2d]^[0xa26]^[0xa2e] @0x1035c2454。
- 252 个「3×ldrb x26[0x2e+8k],+1,+2 → eor → strb sp+0x19d..」是 GF staging（Lead 独立扫描确认，scripts/lead/lane954_readout.py）。
- s1：62B raw = `00 <ctr> 00 00 00 01` + 56B pay（vd 同壳）；同窗口 distinct pay56 == 记录数（每请求执行）；devirt 判断 mua 组装/s1 pay56 在 S4–S5 附近同区。
- devirt954：cfg 骨架 978 blocks/396 sites/962 targets，解码公式抽检 5/5；索引算术约 2/3 未解（改块内符号解释器）；unicorn 未跑通（必须有 chained fixup：4.76M rebase/469K bind；emu 需 libc++ std::string shim）。
- xvm954：import 描述符表 VA 0x114730000（32B/条，24 条，handler 0x101a11xxx）；运行时字符串簇 0x115cfb400–0x115cfb8df（emscripten/llvm/srand/get_cur_time/xvm_dycall_im_0001-0006/out of bounds memory access）；xvm_dycall_im_0005=GF(2^8) 乘法；无 `\0asm`、无 .wasm 资源 → 判断 XVM 已 AOT 编进 native；sign core 直接调 0x101a72a1c / 0x101a74db4 等巨型函数。

## 11. mua 第二段真机闭环（A，2026-11-08 oracle 窗口）

oracle 窗口 `capture/xhs954_oracle_mua_20261108_1340.jsonl`（pid 85021，spawn，150s）抓到 curve 两次调用（0x103607844）：
- priv32 = `637259650fa5b770dd64b1b1f17a6e82b87fb9f5bbd265e103db6ded421360a7`
- k32 = X25519(priv, base9) = `3ed523854976be1003ebfdfd2e51459c780702a52458f3ef622bba141ade0a64`（== 全部 x-mini-mua.k）
- shared32 = X25519(priv, PEER_PUB c9b68a…3637) = `32456705bdab728274048dfcab7ee4d017586429ab85d65a0acb1771783ca57a`
- cryptography 标准 X25519 复算两值均 match → 白盒 0x103607844 与标准 X25519 等价（纯算可用标准库）。
第二段复现：`AES-128-CBC(key=shared[:16], iv=shared[16:], PKCS7) over zlib.compress(env_json, level=6)` → **9/9 条真机 blob 逐字节相等**；level 9 → 0/9（9.54 用默认 level 6；9.45 是 9，属版本差异）。
env JSON 明文（pre-login，293B）：`{"x0":"com.xingin.discover","x1":"9.54","x2":"9540813","x21":1794116194142,"x296":"","x30":1,"x46":0,"x82":0,"x83":0,"x87":"ei","x97":"{\"s1\":\"\",\"d3\":\"\",\"s4\":\"\",\"d1\":\"\",\"s2\":\"\",\"d4\":\"\",\"s5\":\"\",\"d2\":\"\",\"s3\":\"\",\"d5\":\"\"}","x98":"0","x99":"0000001479128473"}`。
产物：`oracle/internal_mua_roundtrip.jsonl`（9 条 env/priv/k/shared/s/jwt/blob）；脚本 `scripts/lead/decode_mua_oracle.py`、`scripts/lead/verify_mua_roundtrip.py`、`scripts/lead/export_mua_roundtrip.py`。
- 该窗口是 10 键无 u 变体（未登录零态首启）；u 只在 profile 响应下发后出现（11 键变体）。
- dynamic round-2 待抓：as.rnote profile/register 的 d 明文 + key/iv + 密文（真零态+登录窗口）。

### 11.1 b64 形态纠正（A，实测 1636 条）
- sign_corpus 1636 条 mua_full 第二段字符统计：`+`=0、`/`=0、`-`=13144、`_`=12678、`=`=0 → **mua 第一/第二段均为 URL-safe b64 无填充**（先前“std b64”说法作废；当时只比对了解码后原始字节 9/9，b64 文本形态以本条为准）。
- 口径：mua 两段 = urlsafe 无 pad；d = urlsafe 无 pad；prb 的 123 字符 = 标准 b64 无 pad。

### 11.2 d 侧静态新线索（mua954，B 级待 oracle 定案）
- 新函数 `0x1035ee310`：`tmp = X25519(mua.k @0x11472671e 作为标量, K1 @0x1156b9952)`，再 `out = X25519(K2 @0x1156b9972, tmp)` → 32B 派生 key 存入对象。K1=`eb40d159b5247de3ec71ad3f287fa85114c06ecc1c843bceb82ac29e04273833`，K2=`8133ddc57881f863fe8c6f753c30b301dd83d13cd3ccf33a263ec5a1eb9e308b`。
- `0x1035ee3ac`：provider `0x1035f212c(obj,slot1,&len)`=明文、`0x1035f212c(obj,slot2,&len)`=32B key||iv（len 校验 0x20）、`0x1035f02bc(obj,slot3)`=PKCS7 开关、明文 len%16 校验、AES 后 `0x1035f0534` 输出**裸密文（不 b64）**。
- 用该派生 key（AES-128-CBC 直切）试解 asrnote 24 组 register/profile d → 24/24 失败（无 zlib 头/无合法 PKCS7）→ 该 key 不是 d 的 key，或 d 多一层（HKDF/HMAC），或明文不是 zlib(env)。
- dynamic round-2 追加采集点：0x1035ee310 出口 32B、0x1035ee3ac 的 slot1/slot2 字节、0x1035f212c 按 caller 过滤、0x10358f578 AES 的 key16/iv16 + 输入/输出。

## 12. xvm954 里程碑：s1 容器闭合 + sign core 结构（A/B）

- **s1 是标准 base64 带 '=' padding，不是 urlsafe**（实测 1636/1636 以 '=' 结尾、1493 条含 +/、pad=1、raw 全 62B）；`pure/xvm.py` + `scripts/xvm/verify_xvm.py` 已落盘，L1 解码/长度 + L2 外壳/ctr + L3 base64 往返 = **1636/1636**，L4 pay56 仍 PENDING（等待生产点）。
- sign core epilogue = **0x1035c7708**（`add sp,sp,#2,lsl#12` 之前；核心栈帧 0x2670B，扁平化代码全程 sp 不变 → 该点整帧仍完整）。
- sign core 内两片 GF 密集区：**0x1035bbb68–0x1035c1370** 与 **0x1035c1a30–0x1035c7250**（252 个 8 轮 GF mul，poly 0x1b，段 init 常量 0xc2/0xe1/0x65/0x9a/0x32/0xaa/0x98/0x42/0x2f/0xa9）；链末端 **0x1035c72e8 = hex32(sp+0x25a8, 0x20)**。
- 推论：sp+0x25a8 的 32B = lane16(前 16B 被收集器覆盖) || sha256(P1)[16:32]，整体 hex32 → sig[0:64]；bankB 材料 = 被覆盖前的 sha256(P1)[:16]。
- sign core 立即数全扫（0x1035b9f8c–0x1035d4000）：w1=0x36–0x40 唯一命中 **0x1035ba054 `mov w1,#58` → bl 0x107d9cb14**（候选 dig/pay 入口）；无 56/57/62/84 长度立即数 → s1 不是常量长度 memcpy，是逐字节/VM 内写。
- 动态 P1/P2/P3（已转 dynamic）：hook 0x1035c7708 整帧 [sp,sp+0x2680]×连续 3 次签名；hook 0x1035bbaf4（S5 后）；+signWithMethod 返回 s1 与请求对齐。
- devirt 目标：unicorn 从 core 入口 0x1035b9f8c 跑到 epilogue 0x1035c7708，整帧 dump，1–3 组语料验 pay56；候选 0x101a72a1c（←0x1035caa28）/ 0x101a74db4（←0x1035caa70）；**0x1035ba054 已证伪**（见 §13.3）。

## 13. dispatcher 公式纠正 + 运行期状态发现（devirt954 实测，A）

### 13.1 dispatcher 正确解码（推翻 §7/§8 旧公式）
core 入口实测：`0x1035b9ffc mov x8,#-0x9880`；`0x1035ba000 movk x8,#0xf246,lsl#16` → **MASK = 0xFFFFFFFFF2466780**（旧 0xFFFFFFFFF2469880 作废）；槽位 = **0x11472AF00 + idx*8**（旧 0x11472afe8 作废）；target = **fixup 后槽值 + MASK**（普通 64 位加，不再 &0xFFFFFFFFF / +0x100000000）。
实证：idx=93(0x5d) slot 0x11472B1E8 值 0x11115388C → 0x1035BA00C（主流程首块）；idx=795(0x31b) slot 0x11472C7D8 值 0x111153DAC → 0x1035BA52C（空返回块）。
入口 flag 字节 **0x114F0EC40**：flag=0 → state 795 → 0x1035BA52C（`strb wzr,[x23]; strb wzr,[x23,#0x18]; b 0x1035c76f0`，返回空）；**device 上 flag=1 → state 0x5d → 0x1035BA00C 主流程**。

### 13.2 TIOptions 运行期状态（sign core 的输入来源）
- 类 VA 0x113680ff8；字段：appID/appHost/channel/cVersion/vw/gid/sdkPoint/riskResult/riskItem/xyCommonHeader/currentXYCommonHeader/abRequest/isOverseaHost/extraInfoProvider/netInfoProvider/experimentProvider/foregroundCheck/HaloURLProvider/xyCommonHeaderProvider/sigCount(u64)/profileCount(u64)。core 直接读 sigCount（自增）与 sdkPoint。
- **字符串池 0x114726000 起是 XOR 密文**（静态盘）：懒解密微函数 0x1019f6xxx–0x1019fexxx（`ldarb flag; cmp #1; b.ne; ldrb src; eor const; strb; ...; stlrb wzr,[flag]; ret`），314 个 adrp 引用；运行期解密后池 8KB。
- init 链：`+[TITiny initializeWithOptions:] 0x1035912b0` → 0x1035caa90 → `__call_once 0x107d9c5c4` → 0x1035cab4c（写 BSS 全局、bl 0x103607844 crypto helper ×2、末尾 `strb #1,[0x114F0EC40]`）。
- infoDictionary 三键 cstr：0x11472678c len18 / 0x1147267a2 len26 / 0x1147267bd len15（=CFBundleIdentifier / CFBundleShortVersionString / CFBundleVersion）。
- 纯算口径：appID/gid/sdkPoint/sigCount 等作为**显式入参**（caller 状态），不进算法核心；字符串池解密属运行期状态，可用静态解密器或动态 dump 验证。

### 13.3 已证伪假设
- `0x1035ba054 mov w1,#0x3a`（58）→ `ldr x0=[sp+0xc50](url ptr); ldr x2=[sp+0xc38](url len); bl 0x107d9cb14` = **memchr(url, ':', url_len)**（找 scheme 冒号），不是 dig/pay 的 58B 调用。

### 13.4 unicorn 现状（devirt954）
- 已跑到 TIOptions 路径 576 blocks（sha256 init/update/final→hex32→hmac_init/update→字符串 ctor→+[TIOptions sharedInstance]/sigCount/setSigCount:/NSDate/NSBundle/infoDictionary/objectForKeyedSubscript×3/sdkPoint→`-[nil UTF8String]` 崩，属预期缺状态）。
- 内层校准 411/411：sha256 12/12、hex32 5/5、hmac 4/4、oracle/internal_hmac S1 104 / S2 105 / S3 105 / S4 97。
- 需要的预置状态：TIOptions getter 值、[0x114726000,0x114728000) 8KB、[0x114F0E000,0x114F0F000) 4KB、x26 0x60B、+signWithMethod 返回点 → 已转 dynamic 一次只读窗口采集（C/D/E 组）。
- S5 数据缺陷：msg_len 2466 但 captured 512、key_hex 仅 62 字符 → 需重抓（D16 msg 上限 4096B、key 全 64 hex）后才能用于 S5 校准。

## 14. d 链闭合（dynamic A 窗实测，A 级）

- A 窗：`capture/xhs954_oracle_d_A_20261108_1354.jsonl` 343,275,270B sha256=fba9f121879ac609877c10ee4a0590c90c9acff673377da118daf9e833c782b6，pid 85347，hold 240.6s，crash=false，20,911 events；P1 0x1035c7708 ×3 + P2 0x1035bbaf4 ×3。
- **d 解密实测**：profile/ios body d（cipher 5,008B）→ `key=ss[:16]`、`iv=ss[16:]`、AES-128-CBC、PKCS7、zlib → **明文 9,545B env JSON**；与 mua 第二段同 launch、同 shared secret。
- 形式化：`d = urlsafe_b64( AES-128-CBC(key=ss[:16], iv=ss[16:], PKCS7(zlib(env_json))) )`（urlsafe 无 pad）；register d raw 512/560/576/592、profile 4976–5280 = 不同 env 长度。
- **Lead 独立复算（A）**：从 A 窗 as.rnote profile sign 事件抽 d（raw 5,008B），用 ss=09d6c8e2…a841043 解密 → PKCS7 → zlib **level=6** → 明文 9,545B env JSON（`{"x0":"com.xingin.discover","x1":"9.54","x100":"2.608696","x101":"["mqq","weixin",…]…}`）；再用 env+ss+level6 重压重加密 == 原 d **逐字节 match**。
- 语料：`oracle/d_corpus.jsonl` 27,259B sha256=09809f52db470cf20056e6a83e1e1d84d842d680ccdfd8c5fbbde3ee8878403e（1 条 profile；字段 d_b64/d_raw_len/cipher_b64/plaintext_b64/ss_hex/key_hex/iv_hex/zlib_level/verify/mua_header）。
- provider/x25519chain/d-wrapper 三处 0 命中 → 排除「d 主链走 RSA/provider」假设；mua954 旧 24/24 失败原因为误用 generate_key 派生 key（非 ss）。
- 需固化语料 `oracle/d_corpus.jsonl`（d_b64/cipher/plaintext/ss/key/iv/同请求 mua 头），dynamic F 窗补 register d。
- 文档：docs/ORACLE_MUA_9_54.md 15,695B sha256=0f8798ada4059179b5d6976e53bb4b2215ae1d970b2a518d80935589eb997fb0。

## 15. lane16 收口（lane954，A 级：数据 + 留出 + 新 launch + 指令级）

- 结构：sig[:32]=f(sha256(P1)[:16])、nsig[:32]=f(S5out[:16])，同一 16×129B 仿射映射 f（rank 129、incons=0、f(0)=c584b98f366daa1461bb0611cc4b94a9）；sig=hex(lane16‖sha256(P1)[16:32])、nsig=hex(lane16‖S5out[16:32])；P2 用 mua.m。
- 验证：旧 1636/1636（sig/nsig 全 64 hex）；留出 818/818；**新 launch 新语料 89/89**（`oracle/sign_corpus_20261108_new.jsonl` 342,286B sha256=d4ea6cafccc1b5711198a9e90b5ac570d0ec61acda6cbfaf9ee8f09863259ae3，39 条带 u / 50 条无 u、88 个不同 mua.m、11 host）。
- 指令级静态互证：dispatch 解码公式修正后 252 个 br site 全解；A1 loop-target==物理下一条 252/252；A2 exit-target==下一 net-op 250/252（2 例外为每 pass 最后 GF op → lane15 collector，phase1 0x1035c13dc / phase2 0x1035c72bc）；252 回边全指回 GF body；收集器 phase1/phase2 16/16 三元组与 f 行 byte-exact（lane0 phase1 0x1035bc7fc → x25+0x478、phase2 0x1035c26c8 → x25+0x3f0）；静态重建 f(0) == 拟合值；两 pass 网络平移 +0x990 后算子多重集同（126 gf/32 xor2/16 xor3）；3 computed 注入不在 16 lane 依赖闭包。
- 附注：每 pass 第 17 个三源 store（phase1 0x1035bc5a8 → B0+0x11e0）是网络内部回写，随后被 lane12 收集器覆盖。

## 16. 新语料/运行期快照（dynamic C/D/E 组）

- `artifacts/oracle_d/g2_20261108_1400/mem_pool_0x114726000_0x2000.bin` 8,192B sha256=2b33a8953e7909d917d35cd0e96257801cbeaab8dc289588e435b90651725ab0（明文串池：x-mini-mua/nsig/s1/sig、UIDevice.currentDevice、CTTelephonyNetworkInfo.*、2.2.42、TIDylibCheckV1、CFBundleIdentifier…；k@0x71e=da48a8291826cadb014fd0eabbaeacf7a1b27d01ede7cdb0796fa95c6807f00f、ss@0x747=09d6c8e28eff5aa5c8c5bac1ac5eafc6…08331ac8095f577384b7e6f98b841043）。
- `mem_glob_0x114F0E000_0x1000.bin` 4,096B sha256=910dfbe20b5a4a90d3b1958a450710dd22a4d0c51a770cc7c6ddf2f87d483f18（flag@0xc40=1；salt@0xc69=a4c614064c7c6c2a03df2ac712554d75；priv@0xcb8=3bd8ba76851e1dbd93d986b68793facd1e0a78f44e7beb499aca3440a010d8bd）。
- `tioptions.jsonl` 13,467B sha256=3521fd97cfb68a11893d1f88633fcef612bf1dc62c612abcb9cb9f7ddc56ab95：appID=ECFAAF02、cVersion="10"、sdkPoint="ei"、gid=""、appHost/channel/vw/xyCommonHeader/currentXYCommonHeader=nil、riskResult={"s1":"0|0|0|0|0","d3":"","s4":"0|0|0|0","d1":"121|122","s2":"1|0",…}、riskItem 14,444 chars、abRequest=0、isOverseaHost=1、sigCount=191、profileCount=1。
- `artifacts/oracle_d/frame_dumps.jsonl` 89,425B sha256=23c4f6ba…（P1 0x1035c7708 ×3 + P2 0x1035bbaf4 ×3；每帧 9,856B b64 + x26 0x400B）。
- A 窗 capture tags：sign 90、req 947、respbody 7299、ssl 4415、od_curve_in/out 4、od_env_str 15、od_wrap_in 60、od_wrap_out 181、od_frame 6；sign hosts 以 edith.rnote.com 64、edith.xiaohongshu.com 10 为主，as.rnote.com 1。

## 17. 待办（F 窗与集成）

- dynamic F 窗（spawn 冷启动 + fullnet + oracle_f + F1–F6 Lua/d hooks）正在跑：补 S1–S5 key 64hex 全量 + register/profile d 原值 + Lua 绑定入参；结束后产出 `oracle/d_corpus.jsonl`。
- 剩余 open：xvm954 L4（s1 pay56 纯算）为签名链最后一环；devirt954 cfg 重建 + unicorn 整核对拍；mua954 d/vd 纯算验收（等 d_corpus）；Lead 集成 pure 签名生成器（入参→五头+nsig+s1）与最终文档。

## 18. F 窗（冷启动+登录）与第二批新样本（A）

- F 窗：`capture/xhs954_oracle_f_20261108_1414.jsonl` 9,072,376B sha256=361e2729da2e11403d885c8fbe1459baa363354b0f0071575fa417ee6cd6a2fd，pid 85647，hold 151.0s，crash=false，events 7,244；as.rnote 四端点全打（cfg/register/profile/prb）。同窗 dump：`artifacts/oracle_d/g_f_20261108_1426/`（mem_pool 8,192B sha256=a695ed66…、mem_glob 4,096B sha256=a45b19e0…）；`artifacts/oracle_d/F_20261108_1414/`（f_events.jsonl 1,296,456B sha256=ffff183e…、asrnote_events.jsonl 77,006B sha256=897d29a6…、d_corpus 草稿 37,157B sha256=ec409b8b…、d_plain_profile_F 10,103B sha256=33a88c61…）。
- F launch 材料（A）：ss=625f5c9249e95855c864cb44c23f4fe82eb03e47e73b12b306bd2d48bb5cab4d、k=570b8eaf86b8d33041fd181f73c0ea3ab456015122054db17fe23825348d2b09、salt=15b4dfe5459169896138db03c7a7ae29、priv=852c95632cc447d82b32498ea5821f0596e22afb7d87357ef8d4e434061804de；register body：d raw 512 → env 849B（`{"x10":"19H422","x11":"iPhone9,4","x13":"1080,1920","x23":"2…`）、e.device_id=A4A86D77…、u=00000000309b364649526ed82ba5f0026627b152、vd 62B（std b64 pad）、k/s 与 od_globs 一致。
- **Lead 独立复算（A）**：`oracle/d_corpus.jsonl` 60,527B sha256=abc7cc8607f2c890509dd74d3432adf957ff6c6f45b5d9436de1f38f27ce9043 → 3 条：A profile（9545B）、F register（849B）、F profile（10103B）；全部 level=6 + 重压重加密逐字节 match。
- F 组 hook 命中（F 窗，A）：base64_encode 0x1035ee634 nohit、aes enc 0x1035ee3ac nohit、aes_decrypt 0x1035ee4fc 2 次（布局不符，仅证调用）、rsa_make_key 0x1035ee170 nohit、generate_key 0x1035ee310 nohit、material provider 0x1035f212c 9 次（启动材料加载期，含 xhscdn .enc URL 指针）、crypt ctor 0x1035ed9e0 ×2、hybrid ctor 0x1035eec6c ×2、TA 桥 0x101a19980/9a00/9a20/9a6c 各 1–2 次（均在启动 14:14:03 前后，早于签名窗）→ d 不走这些候选点，env 组装者仍需静态追。
- **第二批新样本语料**：`oracle/sign_corpus_20261108_new.jsonl` 951,652B sha256=9810633cf6ed1047abe6725c54f4a512d491b2959de4df125f5471d174964a8f（194 条 = A 89 + F 105；sig/nsig tail 194/194 独立命中）；`oracle/sign_corpus_20261108_new_F.jsonl` 609,366B sha256=90e33336b2ac9ddc0ae0266abefdcc6c11b171d8e318f90231a978743453448a（F 批 105 条，全部登录态带 u）。
- F 窗 S1–S5 全量：107 签名 ×5；S1 key 固定 029e212a…/msg 8；S2/S3 key 固定 48845fb8…/msg 36；S4 key 107 个不同、msg {523,587,630}；S5 key 107 个不同、msg 1022–1035B（key 64hex 全量，msg 4096 上限生效）→ S1–S4 可直接用 E 帧验证，S5 可校准。
- devirt954 里程碑 1/3：`binary_analysis/devirt954/cfg.json`（nodes 989/edges 1372/reachable 923/989/dispatch 396；mask 0xFFFFFFFFF2466780、slot=table+idx*8、decode=fixup+MASK；unresolved 3、bad_decode 7）；CFG 对 unicorn 真实执行 dispatch 校验 7 hits/0 mismatch（distinct 7/396）；GF 区 0x1035bbb3c–0x1035c72c8 769 块静态全可达，251 块各含 1 个 `mov w8,#0x1b` + xtime（`eor w16,w8,w15,lsl#1`/`csel`），round idx 由 csel 选；5 个 block→GF op 样例已给。unicorn 内层校准 411/411；整核 576 blocks 断在 TIOptions 缺运行期值，正在注入 g2 mem 页 + tioptions（sigCount=191）。


## 19. 集成纯算生成器（task-10，Lead 独立验收，A 级）

- 新增 `pure/signer.py`（不读 oracle/capture、不硬编码设备值）：
  - `make_launch(priv32, salt_hex, u_hex=..., mua_n_hex=..., mua_o_b64=...)`：一组 per-launch 材料（priv/salt/u 全为显式入参）；
  - `build_headers(method,path,query,body,launch=..., env_json=..., mua_c=..., mua_m_ms=..., mua_n_hex=..., mua_o_b64=..., s1_pay56=..., s1_ctr=..., vd_pay56=..., vd_ctr=...)`：输出 `x-mini-mua`/`x-mini-sig`/`x-mini-nsig`/`x-mini-s1`/`vd`（能算的给值，未闭合给 None）；
  - 模式 A（全纯算）：launch+env_json → build_mua → P1 → lane16 sig/nsig；模式 B（已有 mua_full）：直接复算 sig/nsig；
  - `build_d(launch, env_json)` / `build_asrnote_body(kind, ...)`（键序 a,d,e,g,k,p,s,u,v,vd）。
- `scripts/lead/verify_integration.py` 集成验收（Lead 复跑）：
  - `[sign] n=1830 sig=1830 nsig=1830 s1=1830`（旧 1636 + 新 194；sig/nsig/s1 全 64 hex / 84 字符逐字节）；
  - `[mua] n=9 mua=9`（Round-1 9 条：launch+env_json → x-mini-mua 逐字节，signer 全链路）；
  - `[d] n=3 d=3`（d_corpus：ss+env → d 逐字节）。
- 结论：**签名字段链（mua → P1 → S 链 → lane16 → sig/nsig）与信封 d 已可由 `pure/signer.py` 单入口纯算产出并逐字节命中**；唯一未接入 = s1 pay56（xvm954 L4，当前 pay56 显式入参）。

## 20. L4 动态：名字 thunk 调用者 LR 与 s1/vd 生产者定位（task-11，A 级）

- dynamic-hook 只读 attach（pid 86017，hold 80.7s，crash=false，144 hits，模块 base=0x100428000，VA=runtime-base+0x100000000）；capture `capture/xhs954_l4_s1_lr4_20261108_1417.jsonl` 118,445B sha256=25602A91DD37F555527906B34B6EE50E6EC1827B7A89D821F34C859D827DCA72。
- 名字 thunk（XOR 解码 materializer）调用者 LR（VA）：
  - `x-mini-s1` thunk 0x1019fdc48 → **0x1035C1664**（3/3 同一点）
  - `vd` thunk 0x1019fdfd8 → **0x10359D308**（2/2 同一点）
  - `x-mini-sig` → 0x1035C7304；`x-mini-nsig` → 0x1035C1424；`x-mini-mua` → 0x1035BB0B8
- 旁证：O5a b64 候选 0x10358f0d4（=0x10358f0c8+0xc）命中 7 次 lens [92,201,295,448]；O4 wrapper 0x103591bc0 调用者 0x1042FA284、0x10359E560。
- 帧扫描（[sp,sp+0x400]）：**未发现 [ptr,len∈{56,57,62}] 形状**，62B raw 不在该栈窗口 → 以 LR 反汇编为准。
- 产物：`artifacts/l4_s1_lr/{summary.json 17,593B sha256=DAE79C17…, l4_hits.jsonl 55,571B sha256=C6AAE373…, s1_vd_frame_check.json 894B sha256=2CB8FE26…}`；失败/旁证窗口 lr2（86 hits, lr=None）、lr3（tidevice launch 重建空窗）、lr5（918B 主动中止）保留。

## 21. lane954 task-9：s1 第二意见（B 级静态，关键排除）

- 名字 thunk 是运行时 XOR 解码：`x-mini-s1` 0x1019fdc48 读编码字节 0x114727a7c+ → 写全局串 **0x1147266f6**；`vd` 0x1019fdfd8 → **0x11472673e**；两者无 BL 调用者（间接调用）→ L4 LR 只是 header 字典插入点，不是值产生点。
- **base64 编码器 = 0x10358f0c8**（全二进制唯一被调 b64；唯一 BL 调用点 0x1035ca860，位于 encrypt+b64 包装 0x1035ca7f4 内；0x10358f0d4 是 +0xc 内部地址）。
- 门面链（B 级）：`+securityEncrypt:` 0x103591eb8 → 0x1035ca904 分派 thunk（guard [0x114728380]-0xE05E1D0；表 0x11472d240；target 0x1035ca9b8/0x1035ca96c；单例 0x114726930 由 0x1035cc9a0 构造）→ vtable[2] 0x1035cccbc（16B 块加密，key 0x114726747/+0x10）→ idx0 0x1035cce60（输出 BE32(index)+BE32(lenA)+A+BE32(lenB)+B，疑 d，**与 s1/vd 6B 外壳形态不符**）、idx1 0x1035cd034（未展开，s1/vd 候选）。
- 上游 4 参门面 0x10359cc74（无直接 BL 调用者，间接）+ 0x1035ca664（16B 块加密 helper）。
- 排除：sign core 0x1035b9f8c 静态无 62/56B 缓冲、无 b64、无 s1 组装（与 A 窗动态一致）→ **s1/vd 在 core 外产生**，core 内 0x1035C1664/0x10359D308 只做 header 字典插入。
- 未解：62B 组装指令序列、ctr 来源、0x10359cc74 四参含义、0x1035cd034 形状。

## 22. 门面链细化：两条 b64、wrapper 与 body builder（Lead 静态，B 级）

- 两个 b64 编码器不同：`0x10358f490` = **urlsafe**（mua 第二段/d 用，调用点在 0x1035ca664 内）；`0x10358f0c8` = **标准 b64（带 '='）**，唯一 BL 调用点 0x1035ca860，位于加密+b64 包装 0x1035ca7f4 内。→ s1/vd（84 字符、末尾 '='）走标准 b64，mua/d 走 urlsafe。
- `0x1035ca664`（zlib→PKCS7→AES-128-CBC→urlsafe b64 信封）：入参 x0=ptr、x1=len，key 固定取 0x114726747 32B（=per-launch shared secret；key=ss[:16]、iv=ss[16:]），输出 b64 字符串。= mua 第二段/d 风格信封（不产 s1/vd）。
- `0x1035ca7f4`（加密+b64 包装）：x0=加密器单例（0x1035ca764 构造，单例对象 0x114726930）、x1=ptr、x2=len、x8=out；先 `bl 0x1035cd1b8(self+0x9e0,self+0x18)` 选 vtable idx → `ldr x9,[x8,#0x10]; blr x9` 调虚方法加密（输出 std::string at sp+0x28）→ 长度=x8-x0 → `bl 0x10358f0c8` 标准 b64 → 返回字符串。唯一 BL 调用点 0x10359d1b4。
- `0x10359cc74`（4 参 body/header builder，frame 0x830，块内即 vd 提交点 0x10359D308 与 s1 名字 thunk 点附近）：
  - 内部 0x10359d0ec 调 `0x1035ca664(x0=x21,x1=x20)`（信封变体 A，urlsafe b64）；
  - 内部 0x10359d1b4 调 `0x1035ca7f4(singleton,x1=x21,x2=x20)`（虚方法加密 + 标准 b64，变体 B）；
  - 两次名字 thunk（'x-mini-s1' 0x10359d22c、'vd' 0x10359d304）+ 字典插入；
  - 参数形态：x0=目标字典、x1=buf ptr、x2=len、x3=flag(0/1)；7 个调用者：0x10359c718、0x10359f668、0x10359fca0、0x1035b18c0、0x1035b1dec、0x1035b37a0、0x1035cc200。
- 假设（待 lane/xvm/dynamic 验证）：s1 与 vd 由**同一输入 (x1,x2)** 经 A/B 两个加密变体产生；62B = 6B 外壳（00 <ctr> 00 00 00 01）+ 56B 密文；ctr 在虚方法/信封内部自增。
- dynamic task-13 窗口将 dump：虚方法 0x1035cce60/0x1035cd034 入口明文 (x1,x2) 与出口 62B、b64 编码器 0x10358f0c8 输入/输出、wrapper 与 0x1035ca664 入参 —— 用于判定「s1/vd 是否同明文」「ctr 来源」「62B 结构」。

## 23. s1/vd 生产者定案：0x101a7322c token generator + VM trampoline 0x101a1d988（xvm954 静态，A 级流程 / B 级 VM 体）

- 纠正：0x10359d22c 是 **'d' thunk（0x1019F6DF8）**，0x10359d304 是 'vd' thunk（0x1019FDFD8）；名字 thunk 解码公式 target = 0x100000000 + low36(slot) − 0x34A6980（slot 0x1147283e0→'vd'、0x1147283d8→'d'）。→ ctx builder 0x10359cc74 建的是 body 的 d/vd 字段。
- **0x101a7322c（token generator，7KB CFF）**= s1/vd 的唯一 producer：payload_len 常量 `0x101a778c0: mov w0,#0x39; ret` = **57B（01||pay56）**；ctr 来源 = 全局原子 u32 **0x114741EE0**（`0x101a74a14`）；VM 输入 staging = `msg || LE32(ctr)`（staging 写 ctr&0xff / >>8 / >>16 / >>24，`0x101a74bc0–0x101a74c20`）。
- **VM 调用点 `0x101a73ea0: bl 0x101a1d988`（全库唯一调用者）**：x0=VM 实例（[x19+0xb0]）、x1=0（函数索引）、x2=staging、x3=msg_len+4、x4=payload buf（[x19+0xc8]）、x5=57。0x101a1d988 = wasm 运行时区（0x101a0c000–0x101a70000，24 import 表）的按索引调用 trampoline。
- VM 返回后组装 62B：out[0]=0、out[1]=ctr 字节、out[2..4]=counter>>8/16/24（0）、memcpy(out+5, payload57) → `00 ctr 00 00 00` + `01 pay56` = 62B → 标准 b64（0x10358f0c8）→ 84 字符带 '='。
- core 侧：0x1035c1648 `bl 0x1035b9510`（**全库唯一调用**）= P1 五段 '\n' 拼接器；其内 0x1035b9660 `bl 0x101a7322c` 产 token → String → 写入 'x-mini-s1' map（0x1035c16c4 operator=）。vd：ctx builder 0x10359d2bc 调**同一个 0x101a7322c**。
- 结论：**s1/vd = 同一 producer 两次调用（ctr 先 vd 后 s1）**；pay56 = VM 函数 0 对 P1||LE32(ctr) 的输出；逐字节可复现只差 VM 函数体（待 devirt unicorn/静态还原）。
- 待办：dynamic task-13 最小窗口 hook 0x101a1d988（dump staging/out57/ctr，3 次签名）钉死黄金向量；devirt954 emu 0x101a1d988 导出 VM 实例/函数 0 trace；lane954 独立静态互证本链；xvm954 固化 pure/xvm.py 骨架 + 找 VM 函数 0 实体（AOT native 0x101a7xxxx 族？）。
- 动态侧新增 note：devirt954 已能在 unicorn 里用 g2 dump 的 salt/priv 重建 init 链，pool k/ss 与真机逐字节一致（A 级）；core 本体已跑 2100+ block/44 marks，卡在 init 后台 dispatch_once 线程模型块（在定位空转 block）。

## §24 2026-11-08 14:55 更正与 s1 生产链数据流（Lead）

### 24.1 更正：devirt 整核仿真尚未复现签名头
- `artifacts/devirt954/sample_run_n1.json` 的 `ref` 字段是真机记录值，不是仿真输出；该次 `headers` 只有 `{"x-mini-gid": ""}`，sig/nsig/s1 的 emu 值均为 None。
- Lead 用 `scripts/devirt/run_sample.py --n 2` 复跑：`headers` 同样只有 gid，`objc_missing` 含 `(NSString,isKindOfClass:)`、`(TIOptions,vw,getter)`，marks 到 core_epilogue 但无签名头。
- 结论：整核仿真尚未产出任何签名头；此前“unicorn 已复现 s1”的说法作废。验收口径：emu headers vs record 的 x_mini_sig/x_mini_nsig/x_mini_s1 逐字节一致，空 headers 不算通过。task-8 描述已更新。

### 24.2 token generator staging 组装（A，静态）
- 调用点 0x1035b9660（P1 构造器 0x1035b9510 内）：
  - `ldp x1,x0,[sp,#0x18]` → x0=P1 字节指针、x1=P1 长度（随后 0x107d9c2a8 释放，说明 x0 是堆上 std::string 缓冲）
  - `x2=sp+0x68`（out std::string 24B）、`w3=0x78`（cap 120）、`x4=sp+0x60`（&actual_len）
  - `bl 0x101a7322c`；返回后 `x2=[sp+0x60]`、`0x10323f9d8(x0=sp+0x48, x1=sp+0x68, x2=len)` 构 Swift String，再拷贝 24B std::string 到返回结构。
- 0x101a7322c 入口保存参数：`[x19+8]=x0(msg ptr)`、`[x19+0x10]=x2(out)`、`[x19+0x18]=x4(&len)`、`[x19+0x20]=x3(cap)`、`[x19+0x28]=x1(msg len)`。
- staging 分配：`0x101a745b4: x8=[x19+0x28]; x1=x8+5; w0=1; bl 0x107d9c48c` → `[x19+0xf0]=malloc(msg_len+5)`。
- staging 填充（0x101a74bc0 起）：
  - `memcpy([x19+0xf0], [x19+8], [x19+0x28])` = P1 字节
  - `w8 = ldar [0x114741EE0]`（全局原子 u32 = ctr，存 [x19+0xe0]）
  - `buf[msg_len+0]=ctr&0xff`、`buf[msg_len+1]=ctr>>8`、`buf[msg_len+2]=ctr>>16`、`buf[msg_len+3]=ctr>>24`（byte3 先存实例字段 [x19+0x107]，在 0x101a73e74–e80 再写入 buf）
  - `[x19+0xf8]=msg_len+3`、`[x19+0x108]=msg_len+4`
  - → staging = P1_bytes || LE32(ctr)，长度 msg_len+4
- VM 调用（0x101a73e74–0x101a73ea4）：`x0=[x19+0xb0]`（VM 实例）、`x1=0`（函数索引）、`x2=staging`、`x3=staging_len`、`x4=[x19+0xc8]`（out）、`x5=[x19+0xbc]=57`；`bl 0x101a1d988`；返回后 `[[x19+0x60]]=staging ptr`、`[[x19+0x68]]=w0`。
- out 缓冲/长度：0x101a746b4 `bl 0x101a778c0`（ret 57）→ `[x19+0xbc]=57`；0x101a74994 `bl 0x101a778c8`（ret 120）→ 用于最终 std::string cap。
- 62B/s1：VM 产出 57B（01||pay56）→ 壳 `00 || ctr(1B) || 00 00 00 || payload57`（5+57=62）→ base64；base64 实现是 0x101a02d90（x4=输入 len，输出 ceil(4/3)*len；0x101a7322c 内 4 个调用点），不是 0x10358f0c8。
- VM 实例：0x101a74470–78 `adrp x8,#0x114f11000; ldr x8,[x8,#0x460]; str x8,[x19,#0xb0]` → 实例来自 BSS 全局 0x114F11460；同函数还有 [x27+0x468] 的 holder 读/写（x27=0x114f11000）。候选初始化函数 0x101a74db4（CFF，用 x27=0x114f11000）。实例本体需动态 dump（task-14）或静态重建。
- 依赖：VM 段在 0x101a1xxxx（wasm 运行时区 0x101a0c000–0x101a70000，24 import 表）；invoke 0x101a1d988 亦为 CFF，blr 点 0x101a1ded0/0x101a1dfd0/0x101a1e170/0x101a1e700/0x101a1e914/0x101a1fe28。

### 24.3 新增脚本/产物
- `scripts/lead/ctx_at.py`：capstone 按 VA 反汇编（带上下文窗口），已用于本报告全部地址核对。
- `artifacts/xvm954/dis_producer_full.txt`：0x101a7322c 全 1664 指令反汇编（Lead 生成）。


## §25 2026-11-08 15:10 s1 黄金向量、壳结构实证与 token gen 复现缺口（Lead）

### 25.1 黄金向量（A，dynamic task-14 窗口1/3）
- 窗口1 `capture/xhs954_vm_20261108_1457.jsonl`（23,143B sha256=04372bb9…）：3 次 VM 调用 ctr=101/102/103；vm_entry 参数 x0=instance、x1=0、x2=staging、x3=staging_len(msg_len+4)、x4=out、x5=57；out57 首字节全 0x01。
- 窗口3 `capture/xhs954_vm3_20261108_1459.jsonl`（19,618B）：ctr=94 组，staging 全段 1116B + out57 + 实例 1024B 全落盘：
  - `artifacts/xvm_vm/staging_ctr94.bin` 1,116B sha256=26e72c47ea45f132247be4869878456b7e93339d466131ca21da76856e8865d5
  - `artifacts/xvm_vm/out57_ctr94.bin` 57B（01fd285d19a8d2e962410a78453de974f9392f1c18f227e3fb5d123aceae2ae686b0d5f29ef8a25982349a6fe33bbcd3d024400205d855e470）
  - `artifacts/xvm_vm/inst_ctr94_512.bin` 1,024B sha256=59cd05333134cf3a6fde5efe81194394163850634c06e697aa7724cb60d8b64d
  - `artifacts/xvm_vm/golden_ctr94.json`（含 entry/fn regs、staging_sha256、out57/out64 hex）
- staging = P1（METHOD\npath\nquery\nbody_sha256hex\n mua_full）+ 尾部 LE32(ctr)：窗口3 尾 4B = `5d 00 00 00`(93)，而 vm_entry 捕获字段 ctr=94（hook 在另一次读取），故 **壳内 ctr 取 staging 尾部值**。
- 实例（0x2822dff00，1KB）字段要点：0x0=self+0xc0；0x8/0x10/0x18/0x20 堆指针；0x40–0x77 = 56 字符 ASCII hex；0x180/0x300/0x340/0x380 出现 0x21a1f6…/0x21a1f9… 形态（疑 PAC）；0x2a0 起混入相邻堆对象字符串（"Body/B2 Loose/FontWeight" 等）；无任何 __TEXT 代码指针。

### 25.2 s1 壳结构实证（A，1636/1636 全语料 + 窗口对拍）
- 对 `oracle/sign_corpus.jsonl` 1636 条 s1_raw_b64 解码：全部 62B，结构恒为 `00 || ctr_byte(1B) || 00 00 00 || 01 || pay56`，len/b0/mid/tag 四类坏例全 0。
- ctr_byte 范围 1–174，与 record 的 s1_ctr 字段 100% 一致（s1_ctr 本身即 raw[1]）。
- 窗口1 summary.json 三条 s1_62 为 `00 65/66/67 00 00 00` + out57 → 与「壳 ctr = staging 尾部 LE32 低字节」一致。
- 推论：`s1 = std_b64( 00 || ctr_byte || 00 00 00 || out57 )`，即壳不依赖设备状态，只依赖 token gen 的 out57 与 ctr；vd 同构（为同 producer 另一次调用）。

### 25.3 token gen 复现缺口（B，devirt 报告）
- token-only emu（0x101a7322c，真实例 1KB + 用零页映射实例引用的 4 个依赖区）可跑完 336 blocks、VM 调用参数全对，但 VM 返回「失败/回退路径」：输出 62B 首字节=1（真机 ret=0、首字节=0），out57 不符。
- 缺口 = 实例引用堆对象未初始化：`[inst+0x8] [inst+0x10] [inst+0x18] [inst+0x20] [inst+0x40] [inst+0x58]` 指向的运行时堆对象内容缺失。
- 窗口4（第 3 次重启 pid 87232，`capture/xhs954_vm4_20261108_1510.jsonl` 167,691B sha256=e7ba7c8a…）未交付 deps/guest dump：App 未登录态启动只有 1 条 vm4_prod(ctr=56, x5=0x15=21, msg_len=1102) 就被 iOS 挂起，且 runner detach 后再 attach 时 Frida agent wedge（create_script timeout，App 存活、无新 .ips）→ 依「本轮最后一次」不再重启。
- 结论：设备侧 dump 路线暂不可用；改为**离线重建**（devirt 在 emu 里从零跑 instantiate 0x101a74db4 造实例，与设备 1KB dump 逐字节比对；xvm954 task-16 提供静态契约）。

### 25.4 静态判级更新（xvm954 task-15，A 级）
- invoke 链 0x101a1d988 → 0x101a1bcd8：构造 ctx{instance, fn_idx=0, staging, in_len, out, cap, &ret} → desc{type=3, ctx} → 0x101a22ae8 桥；桥内 blr 解码后仍落在桥自身 CFF 块（0x101a23240 区间）→ **本层无「索引分派到 guest」的 block**，fn_idx 全程只作数据。
- 0x101a27b60：117 br 为 computed-goto 三 idiom（滚动基址 30 / canonical+state-diff 73 / indexed+diff 14），表页 0x11473F000 498 word 用函数 delta 0xFFFFFFFFFC167468 解码仅 1 条落本函数 → 逐站点静态 block 图不可得。
- arg0 不是 raw staging：真链 0x101a74db4 → 0x101a75f00 → 0x101a1ec18 → 0x101a1eef0 `bl 0x101a27b60(ctx,…)`；`bl 0x101a27b60` 全库唯一。
- 0x101a27b60 内 `adrp 0x114F11000` = 0 次 → 不直接读实例；实例内容只能动态取或离线重建。
- 建议最小动态点（备用）：hook 0x101a1eef0 读 x0..x3 + dump [x0,x0+0x40)；当前不走。

### 25.5 下一步（Lead 决策）
1. devirt：路线 X（emu 重建 instantiate → 实例 1KB 与设备 dump 比对 → token-only 对 out57），并完成 env 8 项修复/verify_s1.py。
2. xvm：task-16 instantiate 静态契约（ABI/调用图/线程 shim 规格/实例布局）。
3. Lead：待 s1 闭合后接 pure/signer.py 的 s1 生成、更新 FINAL_DELIVERY/ARTIFACT_MANIFEST/README，并按 skill 标准逐字节验收。
4. 未解登记：同请求 s1 配对（窗口4 未拿到，仅语料结构实证）、实例 deps 设备 dump（放弃，改离线重建）、0x101a27b60 的 computed-goto 静态图（用 emu trace ground truth）。

---

## 26. s1 纯算链闭合（2026-11-08 16:06–16:12，A 级）

### 26.1 闭合链
```
staging(1116B, token-gen 入参)            # = P1_bytes || LE32(ctr)
  -> msg = staging[:-4]                    # token gen 真机入参（1112B）
  -> seed = int(json["m"])//1000           # staging 内嵌 mua JWT 的 m 字段（签名毫秒）
  -> emu: token gen 0x101a7322c（VM 0x101a1d988, payload_len=57, PRNG=Apple rand_r 16807）
  -> out57 = 01 || pay56
  -> raw62 = 00 || LE32(ctr) || out57      # wrapper62 0x101a73368–0x101a733c8（lane task-12 修正）
  -> s1 = std_b64(raw62)                   # 0x101a02d90, A-Za-z0-9+/, '=' padding
```
- PRNG：Apple `rand_r` 16807，state=(16807*s)%2147483647 取 31-bit；非 BSD random、非 srand/rand LCG（devirt 逐字节对拍 r13_randr.json match=true）。
- 关键修正三连：①msg=staging[:-4]；②seed=m//1000（非设备随机）；③rand_r 16807。此前失败全部源于此三点。
- VM 在 unicorn 里执行 5,073,762 条解释器指令、JIT 块 0 条；x0 返回 0，out57 与真机 golden 逐字节一致。

### 26.2 s1 外壳口径修正（lane954 task-12，A）
- `raw62 = 00 || LE32(ctr) || out57`，out57[0]=0x01 属 VM 输出；旧「6B 壳 00||ctr||00 00 00 01 + pay56」废弃。
- b64 编码器：0x101a02d90（标准字母表 0x1156b9de0，'=' padding；ABI x0=dst/x1=cap/x2=&outlen/x3=src/x4=srclen）；token gen 内 4 调用点全 62B。`0x10358f0c8/0x10358f490` 不是 s1 编码器。
- 62B 组装点：0x101a73368–0x101a733c8；ctr 来源全局原子 u32 0x114741EE0；staging 尾部 LE32(ctr) 与 corpus s1_ctr 恒等。
- `pure/xvm.py` 已按此更新：SHELL_LEN=5、assemble_shell=00||LE32(ctr)、wrap62=shell||out57、split_s1 用 LE32 解析；docstring 的 dispatch 公式改为 MASK=0xFFFFFFFFF2466780。

### 26.3 Lead 独立 corpus 回测（A）
- 重建法：staging = P1_bytes + LE32(s1_ctr)，P1 = METHOD\npath\nquery\nsha256(body).hex\nmua_full；调 `scripts/devirt/s1_pure.py` S1Engine.compute。
- 脚本 `scripts/lead/verify_s1_lead.py`（分层抽样，不同 ctr；样本含 174/1/2）。
- 结果：**3/3 MATCH**（ctr=174 staging 1112B、ctr=1 722B、ctr=2 727B；每条 compute 约 1.9–2.1s，engine 构建 1.4s）。
- 说明：真机 (staging,out57) 直接对只有 1 组，本回测用 1830 条语料体系补强；独立样本维度=不同请求/不同 ctr/不同 capture。
- **扩样 20/20 MATCH**（2026-11-08 16:14，同一重建法，ctr=174,1..19 共 20 条不同 ctr/不同请求，staging 707–1112B，compute 1.9–3.8s/条）：RESULT 20/20。
- **扩样 50/50 MATCH**（2026-11-08 16:16）：同一重建法，ctr=174 与 1..51 共 50 条，跨多个 capture/请求，staging 706–1112B，compute 2.0–6.0s/条（引擎复用越久越慢，批量建议每 20–30 条重建引擎）。
- **signer 集成 3/3**（`scripts/lead/test_signer_s1.py`）：corpus 记录直接喂 `pure.signer.build_headers(mua_full=…, s1_engine=LocalS1Engine, s1_ctr=…)` → x-mini-sig / x-mini-nsig / x-mini-s1 全 MATCH（seed=1794116887 由 staging 内嵌 m 解析）。


### 26.3b lane 独立验证（task-17 completed，A）
- A 全量解析 **1830/1830**：raw62 len=62、raw[0]=0、raw[5]=0x01、s1_ctr==LE32(raw[1:5])、staging 长 642–1306B（=len(P1)+4）、45 capture。
- B emu 三批：B1 分层 16/16（old/new 各 8，有 u 9/无 u 7，ctr 1..174 四桶，7 capture，43.0s）、B2 扩大 44/44（old 24/new 20，has_u 28，168.2s）、B3 广覆盖 20/20（20 capture，ctr 多为 1，58.6s）→ **合计 80 次/59 样本/0 mismatch**。
- 独立性：`scripts/lane/verify_s1_pure.py` 黑盒调用 S1Engine，staging 独立重建；engine build 1.3–1.4s、单条 1.9–5.6s；全量 1830 估算 58–170 分钟。
- 产物：docs/S1_PURE_VERIFY_9_54.md 17,670B sha 437d7178…；artifacts/lane954/s1_pure_verify.json 21,152B sha 1ab0b19d…（B1）、_ext48.json 50,385B sha 22fc51f5…（B2）、_spread20.json 23,207B sha ef2e12fd…（B3）、_parse.json 2,867B sha 4503bb96…；脚本 verify_s1_pure.py 13,542B sha 37f0799c…、gen_s1_verify_doc.py 16,040B sha c03f12de…。

### 26.4 产物与任务
- devirt：`scripts/devirt/s1_pure.py`（S1Engine API + CLI --staging/--pairs）、`rand954.py`、`_dbg_r13.py`、`artifacts/devirt954/r13_*.json`；docs §18 待写（含 rand_r 结论/preset 独立性/集成契约）。
- lane：task-12 completed（docs/S1_PRODUCER_9_54.md 15,831B sha bd56db30…、vm_ctx_field_reads.json 14,863B sha 0533b372…、t_vmctx.py）。
- xvm：task-16 completed（docs/XVM_9_54.md 73,099B/875 行 sha 32db3f50…、instantiate_contract.json 10,704B sha 56d8e21d…、emu_driver_checklist.json 10,863B sha 86f731df…、engine_object_layout.json 33,805B sha 8dbf767e…）。
- 真机 W5b 引擎 dump（dynamic）：inst_460_0x400.bin 1,024B sha 4BB9782A…、module_468_0x200.bin 512B sha 9695F8B6…、page_114F11000.bin 4,096B sha 680CF3F9…、page_slots2.json 9,853B sha F8E16922…；p_engine=0x281f5d0c0、p_module=0x281fa0c00。
- 新任务：task-17（lane954）s1 纯算链独立验证（corpus 重建 staging → S1Engine → 比 62B；另全量解析 ctr 恒等）。
- 设备状态：pid 87749 存活（W5b 后冻结），relay 停；无后台 job。

## §27 vd 纯算闭合（2026-11-08 16:45，A 级）

- 公式（mua954 定案 + Lead 独立复核）：`vd = std_b64( 00 || LE32(vd_ctr) || out57 )`，
  `out57 = token_gen( staging = ascii(body["d"] 原字符串) || LE32(vd_ctr), seed = body 构建 epoch 秒 )`。
- msg 静态来源：token gen 调用点 `0x10359d2bc`，msg 为紧邻写入 body.d 的 std::string（`0x10359d1e8` json 赋值、`0x10359d28c` 取 ptr/strlen）；d 加密器 `0x1035ca664`（zlib -1→6 + PKCS7(16) + AES-128-CBC(key=0x114726747, iv=+0x10) + urlsafe b64）。
- 验证：mua954 `verify_vd.py` n=35 ok=35；Lead `scripts/lead/verify_vd_lead.py` n=35 ok=35（seed_delta_hist={0:27,-1:8}）；`pure.signer.build_vd(engine, d_b64, vd_ctr, seed)` 3/3 抽样逐字节。
- 反例（均 0/35）：空 msg、二进制帧 `BE32(id)||BE32(32)||mua.k||BE32(clen)||cipher`、P1/body/e-JSON。
- 边界：seed 需调用方给（body 构建时刻 epoch 秒；抓包 ms//1000 校准 ±1s）；vd_ctr=全局 0x114741EE0。
- 产物：docs/VD_PURE_9_54.md sha256 1b03ffb7…；scripts/mua/verify_vd.py sha 1d185eb8…；artifacts/mua954/vd_pure_verify.json sha abaa1502…；artifacts/vd_lead/verify_vd.json；pure/signer.py（build_vd / build_headers vd_engine 分支）sha 91253023…。

> 至此 as.rnote 请求体全部客户端生成字段（k/s/d/vd/magic）与五头（mua/sig/nsig/s1/gid）均有纯算/透传结论；剩余未解=cg data blob、sid 生成式、96B token、Xy-Ter-Str、s1 算法本体（全模拟形态）。

## §28 rand 消费语义闭环（2026-11-08 16:44，A 级；devirt §19）

- 动态实测（capture/xhs954_rand_2026…163559.json，device hook rand@0x18bbe0958）：70 token / 700 rand 调用 = 每 token **10 次**，7 值簇+3 值簇（第二簇前 3 值=第一簇前 3 值）；10 值满足 **rand_r 16807 链（转移 6/6）**；候选对照 rand_r **7/7** vs BSD TYPE_3 / glibc TYPE_0 / MSVC 全 0/7 → PRNG 类型确定。
- 回放验证：rand_r 10 值按序回放进 VM `_rand`（staging_ctr94 / ctr=93 / seed=1794121167）→ out57 与 golden **57/57 字节 MATCH**，值命中 10/10。→ VM 随机输入面=这 10 个 rand 值，可离线纯算。
- PENDING（不再追）：VM 内 10 int → pay56 的逐字节换算语义（解释器字节码未语义化）；已排除 BSD/glibc/msvc/固定值/seed 毫秒直接 5 类假设；seed 与 m 的 ±1s 关系留统计。
- 结论：**out57 纯算 A 级**（30/30 + 5/5 + 10/10），rand 消费语义 PENDING 不影响交付。
- 产物：docs/DEVIRT_9_54.md 61,632B sha256 1d3d4a73…；artifacts/devirt954/{emu_rand_ablation.json e19da8d8…, emu_rand_trace.json ef9fd09c…, r13_payload_replay.json f8809551…}；scripts/devirt/{analyze_rand_capture.py,_dbg_rand_ablation.py}。

## §29 最终验收与交付状态（2026-11-08 16:45）

- 一键验收 `scripts/lead/accept_all.py` → **ALL_PASS=True**（49.9s）：lane16 sig+nsig 1830/1830；signer sig+nsig+s1（synthetic preset）10/10；mua 9/9；d 3/3；vd 5/5（seed 校准 0/-1/-2）。证据：artifacts/accept/accept_20261108_164240.json。
- 纯算链多路独立验证汇总：sig/nsig 1830/1830（lane 静态 + Lead 复算）；s1 Lead 50/50、lane 80/80、devirt 30/30、signer 批量 30/30、rand 回放 57/57；vd mua954 35/35 + Lead 35/35；mua 94/94；d 3/3；preset 独立性 5/5。
- 交付文档：docs/PURE_DELIVERY_9_54.md（主文档）、FINAL_DELIVERY §12、DEVIRT_9_54（§18/§19）、XVM_9_54、LANE_9_54、MUA_D_9_54、S1_PRODUCER/S1_PURE_VERIFY、VD_PURE_9_54、README；hash 见 ARTIFACT_MANIFEST §10。
- 未解（字段级，已声明边界）：cfg 响应 data blob（服务端下发、非客户端生成）、e.sid 生成式、96B token（③透传）、Xy-Ter-Str（①但实现点静态不可达）、s1 token gen 算法本体（本地全模拟形态，非可观 Python）、h3 wire、env_json 生成式。
- 设备状态：冻结（discover pid 87749 存活、未再 kill/重启、容器/keychain 未动、relay 已停）。

### §28.1 rand 种子链动态闭环（2026-11-08 16:45，A 级；dynamic-hook 最终证据）

- 新 capture：`capture/xhs954_rand2_20261108_164031.json`（92,426B sha256 390415b1…）：**148 次 srand、740 次 rand、74 组 prod/vm、71 次 s1 map 写入**；`srand seed=1794127230 = time(NULL)`（Unix 秒），首个 rand 返回值实测 7 值：1078467083, 1034283301, 1466801089, 1561118910, 1917804971, 966089774, 2094460298。
- 类型判定更正：Apple libc `rand()` = **单状态 Lehmer/Schrage（乘子 16807，模 2³¹−1）**，`srand(seed)` 后首调用即 `state=16807*seed mod 2147483647`，返回 `state & 0x7fffffff`；**非 BSD random TYPE_3**（后者是 31-word 状态）。seed=1794127230 时 7 值逐字节 MATCH；`random()/srandom()` 31-word 版本同 capture 内可交叉核对。
- `capture/xhs954_randbytes_20261108_164234.json`（2,051B sha256 8b839a33…）：libc rand/srand/random/srandom 指令字节；`capture/xhs954_rand_20261108_163559.json`（66,729B sha256 57b6a095…）：700 rand/70 组 VM 向量（out57 首字节全 0x01、ctr 31→100 连续）。
- 与 §28 关系：PRNG 类型=rand_r/Lehmer 16807 族在两处独立验证（hook 序列 7/7 + libc rand 首值 7/7）；VM 随机输入面=每 token 10 个 rand 值、回放 57/57 out57 MATCH；seed 来源=time(NULL)/staging 内嵌 m//1000，均可离线复算。

## §30 cfg data blob 闭合（2026-11-08 17:10，A 级；mua954 task-19 + Lead 双验）

- 形态与常量：cfg/ios 响应 data（标准 b64）→ AES-128-CBC/PKCS7 → 10,454B JSON；key `0c0bda827b5bc7c6d87988f52e5a2609` @0x1156b88e0、iv `d361a1f7dbb7465618fe38865a417c24` @0x1156b88f0（file 0x14f3c8e0/f0），xref 唯一 0x1035971d4。
- 解密链与消费链：0x103597194 → 0x10358d854(b64) → 0x10358fd44(AES-CBC，表 0x114725600) → 0x10358f50c(PKCS7)；消费 0x1035b2b40 → 0x1035d649c(TIOptions riskItem/vw)、0x1035b2e2c(c8.*，全局 0x114f0e000+0xbe8)、0x1035b3528(async)。
- 三窗口密文逐字节相同 → 静态 key；明文键 version=14/blocklist/tr/x97/vw/c8.c/c8.d；x97 d.4 端口集与 JFTD 自检端口一致（交叉锚点）。
- 验证：raw sha a01c2a32bf1ad82bba36f0b022fe4558645ea571797f7d1454ad09abdecd8793 → plain sha cc034b1b1df7f5f2d55bfe83e02f68a0680316ac436e61682442d8683e78d698；pure/cfg.py + verify_cfg_pure.py OK；accept_all cfg 1/1。
- 未解：x97→TI env riskItem 消费链（B，task-21）、c8.c/c8.d/tr 语义。

## §31 e.sid 生成式闭合（2026-11-08 17:12，A 级动态 + B 级静态待补）

- 公式：`"session." + decimal(ns*1000 + r)`，ns=创建时刻 epoch ns，r=0..999 随机；样本 session.1794116898542080655725 → ns 1794116898542080655（13:48:18.542 CST）/725；…553371→/371；…567929→/929。
- 生命周期（A）：创建一次后缓存复用（A/F/17:05/17:12 四 capture 同值）；容器明文 grep 0 → keychain/shield 侧。
- 静态：`session.%@ ` @0x115d2b750 → 0x103ca68c4（函数 0x103ca67d0–0x103ca68e4）→ caller 0x103c73764；r PRNG 源待 xvm954（task-22）。
- 窗口 B 负证据：spawn 预挂时间/熵源 hook 必触 launch watchdog 0x8BADF00D（pid 89674/89728/89829，20.7/20.9/20.0s，ips 08144b1d…）；两段式 attach 亦 wedge；同 flow 只挂 fullnet 正常（pid 90005，4,784,732B sha a1b8bfcd…）。
- 纯算：pure/sid.py（make_sid/parse_sid/render_sid）+ signer.build_e；accept_all sid 3/3。
- 文档：artifacts/sidgen/SUMMARY_20261108.md sha c3037f8f9e0c00e149f7cba22d08df1911a71fef2f328df7932ffb749eda2112；ORACLE_MUA_9_54.md §10 sha ed7bde3e62320b499acdc14ee41619ba2a058a0d03d40c5db87f039b45022f77。

## §32 一键验收更新（2026-11-08 17:18）

`scripts/lead/accept_all.py --n-sign 10 --n-vd 5` → **ALL_PASS=True, 50.0s**：lane16 1830/1830、signer sig+nsig+s1 10/10、mua 9/9、d 3/3、vd 5/5、cfg 1/1、e.sid 3/3。证据 artifacts/accept/accept_20261108_171808.json sha affbca171657d272883af1b817f3b2cd5bf17817f7415ea7fd1f72444f9363e8。

## §33 hash 修订（2026-11-08 17:20）

本轮追加 §30/§31/§32 后文档 hash 已变化；此前 §25–§29 引用的文档 hash 为历史值。权威终表见 `artifacts/hashes_final_20261108.md`。

## §34 纯算 E2E register 对拍（2026-11-08 17:26，A）

- `scripts/lead/pure_e2e_register.py`：F 窗 register（ms=1794117644719，/api/v1/register/ios，s1_ctr=34）11 项检查全 PASS：P1、x-mini-sig/nsig/mua、body.d、d encrypt/decrypt、e.sid、s1 62B、vd 62B、signer 五头（sig/nsig/s1）。artifact `artifacts/pure_e2e/e2e_register_F.json`（11/11, all_pass=true）。
- 修正两处口径：①`pure.d.decrypt_d` 返回已解压明文——mua env = `decrypt_d(ss, mua_blob_b64)`（652B JSON），再配 F 窗 priv=852c9563…/salt=15b4dfe5… + c/m/n/o/u → mua 逐字节一致；②signer 五头比较必须用 `rec["sig"]/["nsig"]/["s1_raw_b64"]` 而非 header 名。
- `scripts/lead/accept_all.py` 增加第 8 项（subprocess 跑 e2e + artifact all_pass 校验）：`--n-sign 10 --n-vd 5` → **8 项 ALL_PASS，56.9s**，证据 `artifacts/accept/accept_20261108_172913.json`。
- 至此「给定入参 + 显式 launch 材料 → 逐字节一致输出」的端到端纯算闭环成立；唯一输入不含设备采集值（priv/salt 为显式入参，可由合成 preset 提供）。

## §35 task-21 x97→env 消费链收口（2026-11-08 17:29，A 到字段 / B 判因）

- mua954 交付：`docs/CFG_BLOB_9_54.md` 21,114B sha256=77a74c97f49a1c418efc25ccc705c514dc7d6c659be1ff822dd30ea528c2fa00（§10.1 谱系表/§10.2 VA 链/§10.3 时序表/§10.4 本地 vs 服务端+端口交叉/§10.5 未解/§10.6 复现）；`artifacts/mua954/cfg_blob_analysis.json` 15,012B sha256=81c4fabface097fc91dd15d6c86dd7b46cea61f84f3d3474ef9bf073a3f1ac8b（task21_verdict/consumer_chain_v2/x97_lineage/timing_evidence/local_vs_server/cross_evidence/unresolved_v2）。task-19/21 均 completed rev3。
- 结论：cfg.x97 规则表 → riskItem → s 组 6 checker / d 组 6 provider → riskResult JSON → env.x97 → 上行；判定全在 native 本地，服务端二次判定无证据。
- 时序：F 窗 cfg/register env 空 → profile 填 s 组 → prb 追加 d1/d6；A 窗 90 条全空。
- 交叉：x97.d.4 端口 10/10 == DYNAMIC_CHAIN §6 JFTD 自检端口集。
- 未解（§10.5）：s1..s5 与 x97.s.1 映射、`|` 计数语义、d5/d6 provider、c8.b/c8.c/c8.d 语义与全局 0x114f0e000+0xbe8 下游、tr=1000、env.x97 静态写入点、两写者合并逐指令。

## §36 task-22 e.sid 静态复核收口（2026-11-08 17:50，A 格式 / B r 源）

- xvm954 交付：`docs/XVM_9_54.md` 追加 §11.12（7 小节）→ 80,701B / 953 行 sha256=ef6f73a5b7d7206d52765282ae622312d737b35b16625d144b663643bd1fd1cd；`artifacts/xvm954/sidgen_contract.json` 4,274B sha256=0eae4e7422b59c810cec1aa8f06904c21288ba032a7fcacabb44e492eaaaa5f0；task-22 completed rev3。
- **否证 Lead 锚点（A）**：0x103ca68c4 → 0x115D2B750 是 'XYGSLBHTTPDNS-dualLink recovery end' 日志，非 sid 生成器；真实 "session.%@ " CFString = 0x111DD6180（ptr 0x1164A7750，len 0xa，无尾空格）。厂商消费侧 fn 0x10D7E18FC / 0x10D7EAF80；生产者不在该族。
- **格式判据（A）**：22 位十进制 > u64 → 必为 `"session." + sec + %09d nsec + %03d r` 串拼接（旧 ns*1000+r 数值模型仅无前导零时等价）。`pure/sid.py` 已改串拼接语义（render_sid_parts），3 样本 round-trip + 前导零用例通过。
- **r 源（B 未定）**：唯一 arc4random_uniform(1000)=0x10D39B2A4 组合为 (elapsed_ms<<10)|r，非 sid；已排除 clock_gettime/clock_gettime_nsec_np/gettimeofday×1000/double 秒×1e9/mach×125/3。下一步最小实验 3 条已写入 §11.12.7。
- 回归：`accept_all.py` 8 项 ALL_PASS（57.1s，e.sid 检查在拼接语义下仍 3/3）→ `artifacts/accept/accept_20261108_175204.json`。

---

## §37 shield/Xy-Ter-Str 218 全链闭合（2026-11-09 03:25，A）

- 真实头名 `shield`（旧 `Xy-Ter-Str` 为遗留名）；写入点 0x10d79d1b0 `[request addValue:<reqAuthority 返回> forHTTPHeaderField:@"shield"]`，reqAuthority 真身 0x10d77a288（thunk 0x10006eacc → 0x107c74a0c 跳转表第 0 项）。
- 输出 = `"XY"` + b64(raw162)；raw = `8efe|stream160`；stream160 = PT160 XOR KS160（161B 周期、100% 流异或）。PT160 布局：常量头5B + x1(build 7B) + x4(device_id 36B) + x5(16B) + x6(20B) + x7(24B) + sid digits(22B) + tag/len + f2(2B) + trailer(16B)。
- 派生链（A，42/42）：x5=random16；x7=r7(4B random)‖SHA1(const44_ascii‖r7)；x6=SHA1(x5‖x7)；核心调用输出写入 sp+0x150 的 std::string（此前 onEnter 把 x8 误读为 [sp] 已纠正）。
- 交付：devirt `docs/XYTER_9_54.md` 42,027B sha 148b0d67…；`artifacts/devirt954/xyter_ks160.json` b0529b70…、`xyter_pt160_layout.json` 1a2ba2e8…、`verify_xyter.json` e83d6723…；Lead `pure/xyter.py` 7,599B sha 93596db8…、`docs/XYTER_PURE_9_54.md`、`scripts/lead/verify_xyter_pure.py`；dynamic `artifacts/xyter/c12_cores_20261109_030115.jsonl` 54,517B sha 10C0AD4D…（42 条含 out216/out_raw_hex）、`c12_hash_chain_*.md` sha D7084689…。
- 验收：accept_all 9 项 ALL_PASS 56.9s（accept_20261109_032728.json）；E2E register 11/11 不变。
- 未解 follow-up（devirt，已建 task-31）：f2/trailer 写入指令（0x10d79752c 输出写点监视 142..161）、sp8 去向、writer 外层 `0007` 插入+单份裁剪静态定罪（0x10d77ac00–0x10d77aea0）。

---

## §38 task-30 shield 结构静态补证（2026-11-09 03:42，A 布局 / B+ 尾部）

- mua954 独立复核 36 条 good：raw162/PT160 布局、x6=SHA1(x5‖x7)、x7=r7‖SHA1(const44‖r7)、build_raw 36/36 与 pure 一致；盾值 out216=b64(raw162)、shield="XY"+out216。
- f2 = core 尾段 u64 v1 低 2B（VM 运行时状态）；trailer = (v1[2:8]‖08 08‖u64 v2) XOR KS（v2 运行态；跨 launch 变化位 raw[146]/raw[154]）→ pure 作为输入项正确。
- KS160 生成器定位 **0x10d796140 = RC4 PRGA 变体**（B+）：key/初始 S 未定，二进制无静态 KS 表 0 命中；pure 内嵌抽取常量，36/36 不受影响。
- 交付：`docs/XYTER_STRUCT_9_54.md` 11,442B sha256 `98DC8847BE55C83AF9649DDA72D3E3B82C4A3ACE6728C03E63703D9EF56EECEB`；`artifacts/mua954/xyter_struct.json` 14,828B sha256 `2382BD2D36058F0D8487EEED1335B5E82EC1E655E400A66518E3C05D3AF65FA8`；`xyter_struct_verify.json` 189B sha256 `96BD2385CABBADB024C6D915BB4307D9F31E54F63B84754674562A026CAA6378`；task-30 completed rev3。

### §38.1 task-30 静态锚点补充（mua954，2026-11-09 03:48）

- f2/trailer 填入点（B+）：0x10d799f8c 取 v1（VM 槽 ctx+0x6a8 ← ctx+0x6a0）；0x10d79a064 serializer 0x101b2fae8（push 点 0x101b2fb04..fb64）；0x10d79a0b0–0x10d79a0c4 序列化 v2；PT[140:150)=07 08 v1LE、PT[150:160)=08 08 v2LE；raw[144:146)=low2(v1)^KS、raw[146:162)=(v1[2:8]‖08 08‖v2)^KS。v1 高 6B 会话级/低 2B 请求级；emu 未模拟时 v1=0、v2=0x8000000000000000。
- KS160 = RC4 PRGA（0x10d796140 8x 展开；store PC 0x10d79617c/1c4/1fc/23c/284/2bc/2fc/33c；上下文函数 0x10d796024）；静态表 0 命中；key 候选穷举 0 命中 → key/初始 S 疑白盒解密（B+ 未解）。

### §39 task-31 shield 尾部收尾（devirt954，2026-11-09 03:52，A/B）

- **③ 外层裁剪+0007 = 负结果（A）**：`00 07` 是 XOR（PT[0:4]=x2 LE32=0xECFAAF02、PT[4]=x3=1）；raw[2:6]=`00 07 55 69`；raw[0:2]=`8e fe` 固定前缀。reqAuthority 尾段 0x10d77ad90–0x10d77ae30 只有 SSO 读 → stringWithCString:encoding:4(0x1100c9d60) → stringByAppendingString:(0x1100c9120) 拼前缀；无 substr/搬移 → 322B vs 162B 差异在 core 内部状态（B）。
- **② sp8（A 静态/B 行为）**：0x10d797588 ldr w8,[x29,#0x18] → 0x10d79758c str w8,[x19,#0x3c]；唯一消费点 0x10d798674（不透明谓词 0x10d798640–690 保护，GOT 0x114d1e000+0x650/0x654），满足才 append 到 ctx+0x508 std::string。emu 两次直跑未执行该点（code_pcs 13,406）→ 与 dynamic 六取值零差异一致。
- **① f2/trailer（B 未定+已排除）**：helper 0x101b2fae8 push tag 07→08→8B value ⇒ `<07><08><8B>`；真机实参 emu 该 value 全 0；已排除静态常量(0/86)、1267 组输入/摘要(0/36)、简单摘录(0/36) → core 外全局/会话材料。另 helper 0x101b2f9e8 从 __DATA 0x115a6d7b8 读 16B XOR 解密为 77833d8d00e15ecf5e34f960960fa1da（另一路常量 util，与本 trailer 不符）。
- 交付：`docs/XYTER_9_54.md` §23 47,125B sha256 `08374acc0de7ab20384072c9b272d4edac480f7231e907e41383a9f9b5bedd6a`；`artifacts/devirt954/xyter_tail_static.json` 53,300B sha256 `57309db4003a0b78aa71b6f4fcde29d41926cf0fd14d372566099fe54c83833a`；task-31 completed rev3。
- 剩余 3 条建议实验已写入 §23：core ctx dump（+0x3c/+0x618/+0x6e8/+0x508）、真机 vs emu ctx 前 0x60 对比、sp8 分支命中计数。
