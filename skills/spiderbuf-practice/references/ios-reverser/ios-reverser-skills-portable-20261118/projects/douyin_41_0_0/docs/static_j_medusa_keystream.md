# x-medusa keystream 逆向（动态 J）— 进行中记录

> 目标：抖音 iOS 41.0.0 `X-Medusa` 头的密文段（CT），目标是脱离抓包重放的纯算复现。
> 版本锚点：Aweme 41.0.0（CFBundleShortVersionString），AwemeCore 1,036,201,232 B，
> vaddr == fileoff（运行时 base 0x280000000）；设备 iPhone 7 Plus / iOS 15.8.8 /
> UDID `RETIRED_DEVICE_UDID…`，魔改 frida 127.0.0.1:27045。
> 本文所有「已验证」结论都来自本轮采集（capture/ml_ml1_*、mt1/mt2/mt4、r6a），
> 脚本：`scripts/medusa_pure.py`、`scripts/medusa_analyze.py`、`scripts/medusa_probe.py`、
> `scripts/medusa_timeline.py`、`scripts/medusa_keysites.py`、`scripts/medusa_ptrs.py`、
> `hooks/medusa_light.js`、`hooks/medusa_r6.js`。

## 0. 结论摘要（TASK AS OF THIS BLOCK）

| 项 | 状态 | 证据 |
|---|---|---|
| 报文布局 raw = hdr20‖var2‖0102‖CT‖T21 | **已还原 100%** | 458 样本布局自检全过（`medusa_pure.py --verify`） |
| hdr20 = 5×LE32(kh) XOR KS20 | **已还原 100%** | 458/458；与同块 X-Khronos 数值 136/136 一致 |
| KS20 常量 | **已取得** | 05000000 2d4b4fca 49750d43 3fb5ae2c 226dcc56，文件内唯一 @0x2A2E30E0 |
| T21 结构（11+1+3+1+3+2，tag3B=[A0,A1-1,A2^8]） | **已还原**（97.8% 样本成立；其余 10 条为 h2 事件值截断伪影） | 458 样本 |
| CT 长度族 608/624/992（16B 对齐） | 已确认 | 448/458 严格对齐，其余为采样/解析伪影 |
| CT 的生成式（keystream / key / 明文来源） | **未还原** ← 本任务核心未解 | 见 §4、§5 |
| 同请求重签 CT 复用 | 已确认是流式位置对齐（非 CBC/ECB） | 608B 中 425B 同、T21 完全相同、var2 相同、kh 差 1 |

一句话：**medusa 的「信封」已 100% 纯算；CT 段是设备域密钥 + 请求级 nonce 驱动的流式密文，
生成点被证实位于 MSSDK 的 VM 解释器（0x791xxxx）字节码流水线内，native 只暴露 b64/回调 thunk；
CT 明文报告与密钥尚未落网。**

## 1. 报文布局（已还原，来自 458 样本 + 静态常量页）

```
raw  = b64decode(X-Medusa)                     # 长度 653/669/…，恒 ≡ 45 mod 16
       hdr20      : 20B = 5 × LE32(kh) XOR KS20
       var2       : 2B  ，同请求重签复用（例 n=19/22 均为 758a），跨请求变
       flags      : 2B  = 01 02 恒等
       CT         : 608 / 624 / 992 B（16B 对齐；= PKCS7(report) 的长度的候选）
       T21        : 21B = body11 ‖ 0xFF ‖ tag3A(3) ‖ 0xFF ‖ tag3B(3) ‖ tail2(2)
KS20 = 05 00 00 00 | 2d 4b 4f ca | 49 75 0d 43 | 3f b5 ae 2c | 22 6d cc 56
kh   = X-Khronos 的整数值 = sign 进入时的 Unix 秒（例 1794823357 / 1794823739 / 1794824684）
```

- `hdr20` 反解验证：5 个 LE32 word XOR 后完全相同 → kh（458/458）。
- `T21`：tag3B = `[tag3A[0], tag3A[1]-1, tag3A[2]^8]`；本轮 458 样本中 448 个严格成立
  （例：tag3A=ff6fb5 → tag3B=ff6ebd；mt4：fffd5f → fffd5e）。不成立的样本全部来自
  `h2` 事件（值被日志截断/拼接）或含 `062a` 类非常规长度，属采集伪影而非规则反例。
- `raw_len` 恰好 = 45 + CT；CT = 608 对应 b64 892 字符（含 padding），与线上一致。

### 与既有结论的一致性
- KS20 在文件中唯一命中 fileoff 0x2A2E30E0（常量页），且该页同时存放 XXH3 kSecret
  (0x2A2E3000)、SHA-256 IV (0x2A2E3060)、LTC nibble-reverse 表 (0x2A2E3120) → 共享密码学常量池。
- 早前「hdr20 = 5×LE32(khronos) XOR KS20」「T21 版式 126/126」在本轮 458 样本上再次成立。

## 2. 动态链路（谁生成 X-Medusa）

### 2.1 sign 入口
```
fnp = *(AwemeCore + 0x3BE72E60) = base + 0x7944D2C
char* sign(const char* url, const char* extra_headers)     // ABI: x0,x1，返回 CRLF 块
返回块格式（实测）："X-Argus\r\n<value>\r\nX-Gorgon\r\n<value>\r\n…X-Medusa\r\n<value>\r\n"
（名字、值各占一行，不是 "Name: value"）
```
hdr_sign2/medusa_light 都验证能稳定拿到 6 头（X-Argus/X-Gorgon/X-Helios/X-Khronos/X-Ladon/X-Medusa）。

### 2.2 头部槽位与 provider 表
- 容器的通用 slot 访问器（已静态确认 ABI）：
  - `0x7a0e068`: `get(container=x0, key=w1) → value`（`add x8,x0,w1,uxtw #3; ldr x0,[x8,#0x6070]`）
  - `0x7a0e074`: `set(container=x0, key=w1, value=x2)`（`str x2,[x8,#0x6070]`）
  - 槽位语义：6=最终头值、8=b64 文本、9=raw bytes、0xa=aux。
- **medusa 发布函数 `0x7947e38`**（sign 内，唯一静态 xref ← 0x79f9e34）：
  `dispatch_once(&0x3b8d0e98+8, 0x79476c0)` → `set(container,8,x8=b64文本)` →
  `set(container,9,x0=raw)` → `0x7a0dd50([0x3b8d0e98], container)`（写入 sign 全局上下文）。
- wrapper `0x79f9e0c`：`get(local,8)→x20; get(local,9)→x0; x8=x20; bl 0x7947e38`；
  同簇兄弟（0x79f9c80/…/0x79f9eb4）= 其它头（argus/gorgon/…）的 provider，末尾都 `set(container,6,结果)`。
- `0x3161ad60–0x3161aef0`（fileoff）是一张 **chained-pointer 函数表**，target 全是指向
  `0x79ea5xx–0x79ea9xx` 的 lambda invoker thunk（0x79ea79c = medusa thunk 在 0x3161ae28 被引用）
  → 疑 header provider 注册表。这批 thunk 无直接 `bl` 调用者（全部经 vtable/表间接）。

### 2.3 值编码 = b64 家族（捕获点，已实证）
- `0x7a05024`：C 风格 base64 **encode**，ABI `x0=dst, x1=dstcap, x2=size_t* outlen, x3=src, x4=srclen`，
  返回 0/-EINVAL；字母表 @0x2A2DDD39；`0x7a05184` 是第二个 b64 函数（decode/变体，ABI 同）。
- `0x78cb4d4`（F1）：b64 通用包装，`x0=struct{len@+0xc,data@+0x10}`, `x8=sret`；
  先 `bl 0x78d0780`（尺寸查询，尾调 0x7a05024，dst=0/cap=0）再分配+编码。
- `0x78cbc38`：b64 **decode**（分配 3×len → 0x7a05184 → 字符串化）；
  `0x78cbcc0` 先把 base64url 的 `-`/`_` 映射成 `+`/`/` 再调它。
- **实证**：hook 0x7a05024 捕获到 len=653/669 的 medusa raw（前 20B 反解 kh 与同块
  X-Khronos 一致），且线上 X-Medusa b64 解码后与该 raw **逐字节相同** → 0x7a05024 就是
  medusa 值的编码点，medusa raw 本体在编码前已经生成。

### 2.4 生成发生在 MSSDK 解释器（VM）内
- 干净基线（medusa_light.js，只挂冷路径）实测 **sign 耗时 ~99ms**，100s 内完成 52 次签名
  → 之前 100s+ 的「慢」是热路径 hook 开销（容器 get/set、alloc、malloc、ObjC dump 常驻），
  不是 App 固有行为。这一点对后续所有实验都关键：**热 hook 必须在 sign 窗口内 attach、
  signLeave 立即 detach**。
- 用窗口式探针（medusa_r6.js）在 sign 内捕获到 medusa/helios 的 lambda invoker：
  thunk `0x79ea79c`/`0x79ea9c8` 的调用者 LR = **0x791d38c**（MSSDK 内部），frame 链
  `0x79e8e88/0x79e9430 → 0x791d38c → 0x7918c9c → 0x79457e8 → 0x7946928 → 0x7944e84`
  （后三者都在 sign 0x7944D2C 内）；thunk 参数 x2 = 被执行的回调 fn 指针
  （实测 medusa 链上出现 0x78cbc38=b64decode、0x78cb4d4=F1 编码）。
- `0x791d38c` 区反汇编：`ldr x8,[sp+0x30]; ldr x8,[x8]; blr x8`（vtable 调用）、返回后
  materialize 常量（x30=0xff5f9ebbf5eaa124）、`adr x6,#0x791abb4`、`br x15` 计算跳转、
  PAC 风格掩码 → **该区是 MSSDK 的字节码状态机/解释器**，头部值（含 medusa）由
  字节码驱动、native 只做回调 → **CT 的 key/明文/加密循环都在 VM 内或由其调度**。
- 容器槽位序列（r6 结果见 §4.3）：sign 内 set(key=9, len≈669) 的 return-address
  即 raw 写回点，是定位 CT 生产者的最短路径。

## 3. 验证：medusa_pure.py --verify（结构回归）

```
python projects\douyin_41_0_0\scripts\medusa_pure.py --verify
# 输入样本: capture/st_st1_*, st_st2_*, sg_sg2_*, h2_h2b_*, ml_ml1_*, mt_mt1/2/4_*,
#           r6_r6a_*, r7_r7a_*, r8_r8a_*, r9_r9a_*, r10_r10a_*
# 样本数 458（来自 11 个 capture 文件）
layout_ok                    458/458   1.0000
hdr20_kh_5words_equal        458/458   1.0000
flags_0102                   458/458   1.0000
ct_len_16aligned             448/458   0.9782
t21_tag3B_rule_ok            448/458   0.9782
kh_matches_X_Khronos_header  136/136（凡成对样本）
same_request_pairs_checked   23
keystream_status             UNRESOLVED
report -> projects/douyin_41_0_0/artifacts/medusa_pure_verify.json
```

- 97.8% 的两项差异（10 条）全部来自 `h2_h2b` 事件的日志截断样本（值被 hook 截断/拼接），
  不是规则反例；严格结构自检在完整 medusa raw 样本上 100%（458/458 的 layout/hdr20/flags）。
- **CT 段没有进入任何自动「通过」分支**：脚本不把 keystream 当成已还原；`--keystream`
  需要真实明文才能反推（见 §5 第 1 步），当前无明文样本，因此不产出伪造公式。

## 4. 关键实验记录

### 4.1 同请求重签（st1 n=19 vs n=22，同 URL、同 tid、同 var2=758a）
- kh 1794820502 / 1794820503（差 1s），T21 **完全相同**，CT 608B 中 **425B 相同**、
  183B 不同（353 diff bits），16B 块 17/38 完全相同。
- 结论：keystream 与 T21/var2 一起被**请求对象缓存复用**、位置对齐；CT 差异=明文差异。
  → 非 CBC/ECB（否则任何一处变化会扩散整块），是**流式位置对齐 XOR**。
- 跨请求（mt1/mt2/mt4）CT 608/608 中 604-605B 不同（~2450 bits）→ 每请求明文 report 不同
  或 nonce 不同；单凭 CT 无法分离两者，故必须有明文/密钥样本。

### 4.2 b64 捕获到的 raw 样本（CT 可离线复算结构）
| 样本 | 来源 URL | raw | kh | var2 | CT | T21 头 |
|---|---|---|---|---|---|---|
| mt1 | ecombdapi commerce/order/counter | 653 | 1794823357 | 93d4 | 608 | 1db7c6bf… |
| mt2 | passport ticket_guard | 669 | 1794823739 | f74c | 624 | c056239c… |
| mt4 | passport dtrait/sinr | 653 | 1794824684 | 5258 | 608 | d5dfa9ce… |
| ml1 | 52 次自然签名（全部 raw_len=669） | 669 | 见 jsonl | — | 624 | — |

### 4.3 窗口式重探针（medusa_r6.js）
- 冷 hook 常驻（sign/b64/F1/publish/thunk），热 hook（alloc 0x7c67684、malloc/calloc、
  容器 get 0x7a0e068/set 0x7a0e074）只在 sign 窗口 attach、signLeave detach；
  alloc 命中 590..700B 时记录 lr/frames（MemoryAccessMonitor 默认关闭，Frida 的 MAC
  回调不带 PC，无法直接给写入者 PC，故只作为「写入发生」证据保留开关）。
- 目的与产出：`r6_alloc.lr` → raw 分配者（builder）；`r6_set(key,len,head).ret` →
  raw 写回点；`r6_pub` → provider 槽位实际内容；`r6_thunk` → 头部组装调用点。
  结果见 artifacts / 本文 §5 的下一步。

## 5. 未解与下一步

**核心未解**：CT = keystream ? plaintext 的生成式。已排除的假设（历史工作）：
AES/CBC/ECB 5 key×2 IV（0/24 命中）、1880 次分组试解、38 种流式生成式（LTC 链 g23/tk/bare、
AES-CTR 4 类 key 派生 × 4 类 nonce × 计数器起点 0/kh）全 0 命中。当前正面证据：
- keystream 是「请求对象级缓存 + 位置对齐」的流式 XOR；
- 生成流水线在 MSSDK VM 解释器内（thunk LR=0x791d38c，frame 链见 §2.4）；
- 静态：MSSDK/VM 区 0x7880000–0x7A10000 内 **0 条 ARMv8 AES/SHA 指令、0 处
  CommonCrypto/boringssl 调用、无 AES S 盒** → 加密在 VM 字节码内或运行期生表；
- 常量页只有 XXH3 kSecret / SHA-256 IV / LTC nibble 表 / KS20，**没有 AES 轮常量**。

**下一步实验清单（按性价比排序）**
1. **拿明文 report**（最高价值）：本轮 r6 的 `r6_b64d` 已捕获 b64decode 输入的完整字节
   （≤2048B）与 `r6_set(key=9,len≈669)` 的写回值；若其中任何一条 == CT，则明文即
   b64decode 的输入或 set 前的 value → 直接 `medusa_pure.py --keystream` 反推 keystream，
   再判断 keystream 是设备常量还是请求派生。
2. **定位 raw 分配者**：`r6_alloc.lr`（590..700B 的调用者）→ 静态反汇编该 builder；
   若 builder 在 0x79exxxx/0x78dxxx（native），加密循环就在其内，直接读 key/明文输入。
3. **VM 反虚拟化（范围已圈定）**：字节码基址 `[AwemeCore+0x3AA29440]`（运行时实测
   r6/mt2：0x2bc137130）、dispatcher `0x792E204`、解释器 `0x7918c40/0x791d370`、
   lambda invoker 表 `0x3161ad60`、thunk 实现 `0x79eac00–0x79eae80`。
   路线：Frida Stalker(仅 sign 线程、sign 窗口内) 收 native↔bytecode 边界 → 对
   `[0x3AA29440]` 的字节码做 handler 表语义化 → 还原 medusa 字节码程序。
4. **明文来源**：`MSManagerML getReportRaw:customInfo:mode:`(0x7960360) 在本路径从未触发；
   改枚举 MSConfigML/MSManagerML 全 selector（objc runtime C API）+ hook 返回 string/NSData
   的方法，找 report_key / iv_aeskey / report 明文（MSSDK 配置由服务端下发，属 ③ 透传值）。
5. **可接受的工程替代**（若纯算受阻）：dongchedi 已验证「结构合法随机 CT‖T21 + 正确
   hdr20/var2/0102」可拿到 HTTP200/code=0（MEDUSA_CT_RANDOM_LEGAL=True）；抖音侧需一次
   单发 e2e 验证该性质（本任务未做，因设备纪律限制与 feed 不强制 medusa）。

## 8. 追加动态证据（r7 / r8 / r10，2026-11-16 18:38–18:53）

### 8.1 F1 的调用者不在 dyld 模块里（JIT provider stub 表）
- r7/r8 全量记录 F1(0x78cb4d4) 的 `returnAddress`：**medusa raw 653B 的调用者恒为
  `0x2be598044`（绝对地址，21/21）；helios raw 36B 为 `0x2be599044`（21/21）**；
  其余调用者在 AwemeCore 内（0x2879df308 → 6098B protobuf、0x2878e0668/0x2878de718 等）。
- `modOf(0x2be598044) = null`：不属于 869 个 dyld 模块中的任何一个。AwemeCore 运行时
  base=0x280000000、模块 size=0x31DF0000（本地文件 0x3DC32D10）→ 0x2be598044 在
  AwemeCore 映射之外，但确实可读可执行。
- r8 直接读该地址成功，字节解出 **provider 调用 stub 表**：
  `0x2be599038: stp x29,x30,[sp,#-0x10]!` / `0x2be59903c: ldr x30,#+0x10`
  （字面量 = `0x2879eac6c`）/ `0x2be599040: blr x30` → LR=0x2be599044；
  medusa 的 stub 同形在 `0x2be598034–0x2be598044`。
  `0x79eac6c` 本体 = `ldp x9,x8,[x0]; ldr x0,[x0,#0x10]; br x9`
  → 取 lambda 对象 [0] 的函数指针 + [obj+8]/[obj+0x10] 两个捕获值后尾跳执行。
- 该 stub 表区间**不被任何 Frida 可枚举 region 覆盖**（5 种保护枚举 hit 全 null，
  findRangeByAddress 返回 null）；盲扫该区间会让目标进程挂死（r9 事故，job 已 kill）。
  后续只能读已验证可读地址周边的小窗口。

### 8.2 每次签名的 VM→native 回调全集（r10，396 条 = 44 签名 × 9）
- hook invoker `0x79eac6c` 实测：每次签名稳定 9 个回调，fn 依序为
  `0x78cb4d4`(F1 b64 encode)、`0x79782a8`、`0x79dc338`、`0x797904c`、
  `0x79a3fe0`、`0x7979330`、`0x78cbc38`(b64 decode)、`0x79e9f70`、`0x78cb4d4`。
- 其中 6 个（0x79782a8/0x79dc338/0x797904c/0x79a3fe0/0x7979330/0x79e9f70）静态看是
  **header provider 构造/取值 lambda**：0x797904c 分配 0x10B 闭包并把
  `[x0]=0x3235d340` 静态 vtable/模板写入；0x79dc338 = `add x1,x0,#0x18; mov x0,x8;
  b 0x78d05a4`（把捕获的 std::string 拷进 sret）；0x79a3fe0 初始化 sret 后调
  0x7c6a2fc(x8,0x80)；0x7979330 调 0x7979708/0x78fe120/0x7979738，并引用静态串
  0x2b342212（`__DATA` 内 `{}`/`id`/`at`/`rl`/`ct`/`cs`/`ap`/`\r\n` 邻域）。
- b64decode(`0x78cbc38`) 的输入 = 会话内恒定的 ASCII base64url 串（197/348/44 字符），
  解码输出（r7_b64dec 实测）：44→32B `9cfc1a85…c671`（**会话级 key 候选，每次冷启不同**）、
  197→146B、348→260B。
- 结论：medusa 的 CT 不是某个 native 函数直接吐出的；签名流水线 =
  「VM 字节码编排 + 6 个 provider lambda + F1 编码」，与 §5「MSSDK/VM 区内无 AES/SHA」
  的静态结论一致 → **cipher 在 VM 字节码内**。

### 8.3 新增负面结论（可省重复实验）
- `getReportRaw:customInfo:mode:`(0x7960360)、`report:toHost:` 在本路径从未触发
  （round2 后每轮确认）→ 明文报告不经该 ObjC 方法返回。
- 未枚举映射区间的大 window `readByteArray` 会挂死目标（r9 已证），禁止。
- `publish 0x7947e38` / 容器 get·set(0x7a0e068/0x7a0e074) 在干净窗口 0 命中
  → 该路径不走早期假设的容器发布链。

### 8.4 修正后的下一步（替代 §5 清单）
1. **hook 6 个 provider lambda 的 onEnter/onLeave**（fn 见 8.2，仅 sign 窗口内）：
   dump x0/x8 与 sret 内容 → 找出哪个产出 653/669B raw；其 sret/中间 buffer 就是
   **明文/密文边界**，再对其内部调用（含 VM 回调）做一层展平。
2. **VM 反虚拟化（范围收敛）**：字节码基址 `[AwemeCore+0x3AA29440]`（实测
   0x2bc137130）、dispatcher `0x792E204`、解释器 `0x7918c40/0x791d370`、
   JIT stub 表 `0x2be59xxxx`（只读小窗口采集）、provider lambda 对象
   （堆，如 0x1706b0118）与静态模板 `0x3235d340`。
3. 用 51+ 份同设备 raw 做「keystream 与 32B 会话 key / kh / var2」的相关性实验；
   若拿到明文，直接 `medusa_pure.py --keystream` 反推并验证 608/624/992 三种长度。
4. 工程替代：dongchedi 已证「随机 CT‖T21 + 正确 hdr20/var2/0102」可得 HTTP200/code=0；
   抖音侧需一次单发 e2e 验证（未做）。

## 6. 脚本与产物索引
- `hooks/medusa_light.js`：干净基线（sign+b64+F1+publish），实测 sign ~99ms/次；
- `hooks/medusa_r6.js`：窗口式热 hook + 冷 hook + self-call + 全量 raw blob；
- `hooks/medusa_trace.js`：第一/二轮重探针（Stalker/alloc/malloc/chase/objc dump 全家桶，慢）；
- `scripts/medusa_pure.py`：结构回归 + keystream 提取（`--verify` / `--keystream`）；
- `scripts/medusa_analyze.py`、`medusa_probe.py`、`medusa_timeline.py`、`medusa_keysites.py`、
  `medusa_ptrs.py`、`medusa_static.py`、`medusa_static2.py`、`medusa_disasm.py`、`medusa_xref.py`；
- 产物：`artifacts/medusa_pure_verify.json`、`artifacts/medusa_static_scan.json`、
  `artifacts/medusa_keysites_*.txt`、capture 目录（ml_ml1_*、r6_*、mt*、st*/sg*/h2*）。

## 7. 设备预算
- 本会话 spawn 次数：mt1(100s)/mt2(170s)/mt3(140s)/mt4(200s)/ml1(100s)/r6a(120s)/
  r7a(110s)/r8a(95s)/r9a(hang→kill)/r10a(100s) = **10 次冷启**；
  均为自家魔改 frida 27045 + probe2 spawn，隐私弹窗自动点过；未重放线上请求、
  未改 keychain/容器；自调用 selfSign 只构造合法请求对象进本地 sign 函数（不联网）。

## 9. task-16 进展（2026-11-16 19:0x–19:5x）：运行时明文报告取证 + keystream 提取 + 结构指纹

### 9.1 结论摘要（本段新增）
| 项 | 状态 |
|---|---|
| 运行时明文（MSSDK 设备/环境报告 protobuf） | **已捕获并解析**（r17 两个副本逐字节相同，序列化 END=607/608） |
| (PT, CT) 逐字节配对 | **已建立 3 组**（r17 kh=1794828528、r18 kh=1794829011、r19 kh=1794829296） |
| keystream = CT xor PT | **已提取**（熵 7.626–7.669，39 个 16B 块全唯一）→ `medusa_keystream.py --verify` |
| keystream 生成算法 | **仍未识别**（见 9.4 否证矩阵） |
| 服务端是否接受随机 CT | **否**（lead 实测：随机 CT 注册返回 200+`{"device_id":0,...}` 零响应指纹，logid 2026111618565949F827A128C4122BE797）→ 「工程替代」路线作废 |
| CT 结构指纹 | **仅 5 个字节受约束**（raw 偏移 26/30/31/33/34，即 CT[2],CT[6],CT[7],CT[9],CT[10]），在 608/624 两个长度族**位置完全一致**，其余 603 字节均匀随机 |

### 9.2 运行时明文 = MSSDK 报告 protobuf（r17 反照）
r17 windowed free-capture（`capture/r17_r17a_20261116_192829/`）里释放的 1024 容量 buffer
（两个副本 `000135_buf1024.bin` / `000168_buf1024.bin` 逐字节相同）完整解析为：

- f1 len16 = KS20 tail16 `2d4b4fca49750d433fb5ae2c226dcc56`
- f2=10, f3=3785389230(0xE1A074AE), f4=`"1128"`, f5=`"234668571821418"`(device_id),
  f6=`"712198790"`, f7=`"41.0.0"`, f8=`"v04.10.05-ml-iOS"`,
  f9=135531010(0x8140A02), f10=`0801000000000000`, f11=1, f12=3589657056(0xD5F5D1E0),
  f13 len20 `c02c9db0…`, f14 len6 `a05cb031821a`, f15 len14 `083c100418bee15428feeffaae0e`,
  f16 len1 `c5`, 之后 len102/len197 base64url 常量、`"none"`、埋点 JSON
  `{"sts":32219,"kd":0,"fkd":3977919499,"pd":-1054760161,…}`、`"App Store"` 等
- 实际序列化 END ≈ **607/608**（与 CT 长度 608 一致）；1024 是 std::vector 容量
  （扩容函数 `0x799e688`，malloc 返回点 0x799e714 / realloc 0x799e740）。
- 结论：**medusa 明文就是 MSSDK 报告 protobuf**（PKCS7 补到 16 对齐后长度 = CT 长度）。

### 9.3 (PT, CT) → ks 提取（可复现）
`scripts/medusa_keystream.py --verify`（本段新增 `--pair/--fingerprint/--verify`）：
```
samples=214 layout_ok=214/214
r17 kh=1794828528 ks_head=c7e3be4d16856f64 ent=7.626
r18 kh=1794829011 ks_head=b76bbe8870b00264 ent=7.669
r19 kh=1794829296 ks_head=b265bee852070464 ent=7.666
```
三组 ks 互不相同（per-request 流），但 **ks[2] 恒 0xbe、ks[7] 恒 0x64**（三组独立会话一致）。

### 9.4 否证矩阵（本段 + 前段全部实验）
| 假设 | 做法 | 结果 |
|---|---|---|
| AES-128/256 ECB/CBC/CTR（key=KS20 f1 / s8 / dec32/146/260 / sha256(report)；IV=0/var2/kh/t21） | 全排列精确等式 | 0 命中 |
| LTC（tk_r264）U/enc 链 | 2562 个 key16 候选（report/raw/CT/dec/KS20/var2/kh 的 hex8/raw16/md5/sha 窗口）× enc/dec 块关系 | 0 命中 |
| SHA256 计数器链 | seed 组合 × ctr 1/4/8B × LE/BE × 起点 0/1 | 0 命中 |
| 同会话明文相似度 oracle | 684 个候选（LTC chain/ctr、AES-CTR、SHA256 链、repeat 映射），r12/r13 共 11 对样本 | 最高 0.0125（随机基线≈0.004）→ 全否证（弱否证：若报告绑定请求参数则该 oracle 不适用） |
| 608/609B 释放 buffer 即 keystream | CT xor buffer → 熵/结构判定 | 熵 7.48、无 protobuf/PKCS7 结构 → 否 |
| 654 buffer == raw+NUL、628 = raw[26:654]、873 == b64(raw) | 逐字节比对 | 成立（仅证明 raw 在本地被多次窗口拷贝，非密钥材料） |

### 9.5 CT 结构指纹（**关键未解线索**）
对 608 族 117 个唯一 CT、624 族 78 个唯一 CT：
- 受约束 bit **完全一致** 且只有 26 个，集中在 CT 位置 **2,6,7,9,10**（raw 偏移 26/30/31/33/34）；
  992 族（n=19，样本少）除同样前 6 个位置外多出 35 个随机假阳性。
- 逐字节取值（608 族）：CT[2]∈{0x92:56,0x93:61}、CT[6]<0x80（77 值）、CT[7]∈{0x01:57,0x11:60}、
  CT[9]∈0x10..0x1f（16 值）、CT[10]∈{0x18:55,0x19:62}；其余 603 字节 distinct 83–117（均匀）。
- 跨 19 次冷启（不同 session）指纹不变 → 该结构是**设备级**的。
- 与 var2/kh 的互信息 ≈0.8 bits，低于 256 类随机基线 1.57 bits → **无依赖**；按 kh 排序无计数/时间规律 → 不是时钟/计数器。
- 解读（未证）：CT 起始 11 字节（raw[24:35]）更像**结构化头部/位域**而非纯随机流密文；
  与 dongchedi `pack8`（每个 LE64 word 稀疏写 8 个 KS bit、`mid[240:]` 不动）同族但位置不匹配，
  更像「少数位置被固定结构覆盖」的**位打包/稀疏覆盖**构造。这是下一步的主攻方向。

### 9.6 同请求重签（同 var2）相似度（新增定量证据）
按 var2 分组（var2 = 请求对象标识；同请求重签时 var2 相同、kh 差 1s、T21 相同）：
```
var2=26fc ctlen=624 identical=485/624   var2=5c6a ctlen=624 identical=510/624
var2=7007 ctlen=608 identical=344/608   var2=35e4 ctlen=608 identical=418/608
var2=cbee ctlen=624 identical=447/624   var2=d32a ctlen=608 identical=423/608
```
→ **同 var2 的两次签名，CT 大部分字节相同**（差异=报告内容变化，如 `at` 时间戳），
即 **keystream 按请求对象缓存复用**，与 st1 n=19/n=22（425/608 相同、183 差、115 单 bit 差）一致。

### 9.7 动态链路证据补全（本段）
- 每签固定 **9 个 VM→native 回调**（invoker `0x79eac6c`，lr=0x791d38c）：
  `0x78cb4d4`(F1/helios encode) → `0x79782a8` → `0x79dc338` → `0x797904c` → `0x79a3fe0`
  → `0x7979330` → `0x78cbc38`(b64 decode) → `0x79e9f70`(32B s8, per-sign, identity)
  → `0x78cb4d4`(F1/medusa raw encode)。
- F1 的 lr 落在 **JIT provider stub 表**（`0x2be598044`/`0x2be599044`，非 dyld 模块、
  Frida range 枚举不可见但可读：stub = `stp x29,x30; ldr x30,#+0x10(=0x79eac6c); blr x30`）。
- b64decode 会话值（跨签恒定）：32B `9cfc1a85dade9e5fd5f44107ec5742cad642880b60a184c34bbf72585948c671`
  （r12/r13/r19 三次冷启相同 → device 级候选）、146B、260B 每会话变；decode 输出里出现
  `pair(size=16, data=KS20 tail16)`（解释器邻近读常量页）。
- 报告 protobuf 与 raw 的关系：raw[0:654]、raw[26:654] 均在释放缓冲里出现（组装拷贝）；
  873B base64 文本解码 == raw（b64 编码点 0x7a05024 捕获有效）。

### 9.8 修正后的下一步实验清单（按成本排序）
1. **CT 头部 11 字节定位**（离线，0 设备）：把 raw[24:35] 与「报告 PT 同位置」的差分做位级对齐；
   检验 5 个约束字节是否是**结构化头部**（⇒ 真正密文区从 raw[35] 起，长度 597/613/981）还是
   稀疏位覆盖的产物；对 992 族（n 少）暂不结论。
2. **pack8 同族搜索**（离线）：按 dongchedi `MEDUSA_ALU_PACK8_BIT_SRC` 的位位置族，搜索 iOS 端
   「mid 随机 + 稀疏 KS 位」构造；若成立，则 keystream 由 30×8=240 bit 的**小状态**生成，可在
   VM 回调（`0x797904c`/`0x79a3fe0`/`0x79e9f70` 的 sret）里定位其来源。
3. **窗口化重探针 r20**（1 次冷启，~120s）：r18 的窗（signEnter attach / signLeave detach）+
   只挂 F1 与 invoker，dump `0x79e9f70` 的 s8 与 0x797904c/0x79a3fe0 的 sret 全部内容 +
   signLeave 后 80ms live 扫描 → 拿每签 (s8, provider 输出, PT 报告, CT) 全组合做精确等式。
4. **VM 反虚拟化**（长周期）：字节码基址 `[AwemeCore+0x3AA29440]`（实测 0x2bc137130）、
   dispatcher `0x792E204`、解释器 `0x7918c40/0x791d370`、JIT stub 表 `0x2be59xxxx`（只读小窗）、
   provider lambda 对象（堆 0x1706b0118 等）与静态模板 `0x3235d340`。
5. 若仍不成立：按 §9.4 全表 + §9.5 指纹作**字段级阻断证据**交付（本文件即交付物）。

### 9.9 本段设备预算
- 新增 spawn：r17a(100s)/r18a(120s)/r19a(150s, 末尾 kill) = 3 次；累计 **19 次**。
- 全程：自家魔改 frida 27045 + probe2（spawn→resume→8s 点隐私→装 hook），未重放线上请求、
  未改 keychain/容器；未做线上单发（随机 CT e2e 由 lead 执行，1 次单发）。
- 失败教训（重要）：① 绝不在脚本 load 时同步 attach 全局 allocator（r14b load 超时、r15 挂死）；
  ② hot hook 只在 signEnter attach / signLeave detach（r6/r17/r18 安全）；③ 对未映射/不可枚举地址
  批量 readByteArray 会挂死目标（r9），只读已证实可读地址小窗口。

## 10. 字段级阻断与已排除假设更新（task-17，2026-11-16 20:10）

### 10.1 本轮新增证据（r20 设备窗口）

- 授权 1 次冷启；**首启落到 App「多次闪退」恢复弹窗且 Frida agent 无响应（零数据）**，二次启动加入 UI 弹窗消解脚本后成功：同一窗口 **4 次签名、0 重放**。设备累计 **20 次 spawn 尝试**。
- 每次签名仍是 **9 个 VM→native 回调**，且 sret 尺寸固定可复用：

| callback rel | sret len | 内容判读 |
|---|---|---|
| `0x78cb4d4` (F1) | 16 B ×2 | base64 目标/尺寸槽，非明文 |
| `0x79782a8` | 256 B | 结构/字符串 |
| `0x79dc338` | 320 B | 结构/字符串 |
| `0x797904c` | 64 B | 7 个指针的数组 |
| `0x79a3fe0` | 32 B | `0\|0\|…\|0` + `0x13` 配置串 |
| `0x7979330` | 256 B | 配置/字符串 |
| `0x78cbc38` (b64dec) | 256 B | 解码输出槽 |
| `0x79e9f70` | 32 B | **结构体，非密钥** |

- `0x79e9f70` 输出 32B 实测为结构体：`{0x2b2371f38(const), 0x2000000021(=33,32), heap_ptr(每签变), 1, 1, 0}` → **不可能是 key/seed**。
- b64decode 的会话常量 146 B / 260 B / 32 B 跨签复用（`32B = 9cfc1a85dade9e5fd5f44107ec5742cad642880b60a184c34bbf72585948c671`），但用途未证。
- **keystream 从未以独立缓冲出现**：对全部捕获缓冲（r20: 900 free + 301 live）做 `CT^report` 的 8B 滑窗搜索 → **0 命中**；608/609「mid」buffer 与 CT 的 Hamming 距离 = **2504/4864 bit（≈50%）** → 不是 pre-transform 状态。

### 10.2 结构指纹补充

- 608 族 n=121、624 族 n=78：**约束位完全一致（26 bit，positions 2/6/7/9/10）**；992 族 n=19 仅 41 位（前 6 位同族 + 随机假阳性）。
- 以 report 为 PT 的 ks 约束集中在 **CT[0:11]**；body 的 603 个位置均匀随机、16B 块全唯一。
- **同 var2 重签** identical 344–510 / ~610 字节（请求对象级 keystream 缓存）。

### 10.3 已排除假设（字段级，全部 0 命中）

| 假设 | 检验方式 | 结果 |
|---|---|---|
| AES-128/256 ECB/CBC/CFB/OFB/CTR | 39 组 key 材料 × 6 组 IV，加密+解密双向 | 0 命中 |
| LTC(tk_r264) enc/dec 链、CTR | 2562 个 key16 候选 × 块链关系 | 0 命中 |
| SHA-256 计数器链 / shachain | seed 组合 × ctr 1/4/8B × LE/BE | 0 命中 |
| 同会话明文相似度 oracle | 684 候选 | 最高 0.0125 ≈ 随机噪声 |
| 608/609 B buffer 作 keystream/中间态 | 熵 7.48；与 CT Hamming 50% | 否 |
| s8(32B) 作 key/seed | 实测为结构体（见 10.1） | 否 |
| 随机 CT 工程替代 | lead 单发服务端（注册） | 被拒（`device_id=0` 零响应，logid 2026111618565949F827A128C4122BE797） |
| 「report 即 PT」假设 | ks 前 11 字节出现 26 位刚性约束 | 真流密码不应出现 → CT[0:11] 更可能是独立结构化头部（真密文从 raw[35] 起，597/613/981） |

### 10.4 字段级阻断结论

| 字段 | 状态 | 说明 |
|---|---|---|
| 布局 hdr20 / var2 / 0102 / CT / T21 | ✅ 还原 100%（218/218） | 长度族 608/624/992 |
| hdr20 = 5×LE32(kh) XOR KS20 | ✅ 还原（218/218） | kh = 秒级时间 |
| T21 结构 | ✅ 规则还原（tag3B=[A0,A1−1,A2^8]） | 其余 11 B 随机 |
| var2 | ❌ 未还原 | 与 kh / md5(CT) 无关联 |
| **CT body** | ❌ **阻断** | 由 MSSDK VM 字节码生成；native 只暴露 9 个回调 |
| CT[0:11] 结构头 | ⚠ 部分刻画（26 约束位） | 语义未知 |
| 会话 key 候选（dec32/146/260） | ⚠ 已捕获，用途未证 | 跨签/跨会话常量 |
| report_key / iv_aeskey | ❌ 未定位 | 明文键名在二进制 0 命中（疑服务端下发） |

### 10.5 需要静态反虚拟化的范围（下一阶段入口）

- 字节码根：`[0x3AA29440]` → 运行期 `0x2bc137130`（r19 `mt_env` 实测）
- dispatcher：`0x792E204`；解释器主循环：`0x7918c40` / `0x791d370` / `0x791d38c`
- JIT provider stub 表：不可枚举映射 `0x2be598044` / `0x2be599044`（只能对已证可读地址做小窗读）
- lambda 对象堆（`0x16cc66xxx` 类，每签变化）+ 模板/常量 `0x3235d340`
- 常量池 `0x2A2E2FF0–0x2A2E3120`（XXH3 secret / SHA-256 IV / KS20 / nibrev）
- 报告 protobuf f12–f16 语义未解；dec146/260/32 用途未证。

### 10.6 工程折中（明确非纯算）

- 同 var2 缓存重签可复用 55–84% CT 字节，但仍需一个已知 CT 对，不构成纯算。

### 10.7 设备与纪律

- 本轮授权 1 次冷启实际用了 2 次进程启动（首启因 App 崩溃恢复弹窗零数据）；未重放任何线上真实请求；同字节 ≤3 纪律未触发。
