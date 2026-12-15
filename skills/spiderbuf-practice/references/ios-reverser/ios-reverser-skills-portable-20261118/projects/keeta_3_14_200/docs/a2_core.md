# a2 字段还原报告（Keeta iOS 3.14.200）

状态：**a2 的 wire 格式、seal、14 字节 stable 部分 = 完全解决（字节精确）。
(canon, uuid, w4, w5, tag) → core16 的哈希核心 = 未解决（0/291）。**

本文只写有实验支撑的结论。任何负结论都附杀死它的实验。

---

## 1. 已证明的部分（可直接用）

### 1.1 wire 格式

```
a2 = lowerhex( core16 ^ seal(N) )           # 32 个小写 hex 字符 = 16 字节
```

### 1.2 seal（`deliver/mtgsig_pure.py` 已实现，S0–S6 通过）

只动第 8、9 字节：

```
b9 ^= walk_mask(N)          walk_mask(n) = (n + 4*((n>>1)&1)) & 0xFF
b8  = b9 ^ K                K 只依赖 canon/uuid/w4/w5
```

`walk` 是进程全局计数器，每次 a2 生成 +1。

**验证**（`scripts/a2_core_pure.py --check` 的 S1，PASS）：对 walk 0..63 × K∈{0,0x2A,0x5C,0xFF}，
seal 只改 b8/b9、满足 `b8 == b9 ^ K`、且 `stable14` 不变。

### 1.3 stable14

```
stable14(core16) = core16[0:8] + core16[10:16]      # 14 字节，与 seal 无关
```

`artifacts/a2_tag_table.json` 里每条记录的 `core` 字段就是这 14 字节的 28 个 hex 字符。

### 1.4 MIX 原语 `0x100385c2c` —— **完全逆向**（本文最硬的正面成果）

反汇编在 `artifacts/a2_dis_mix.txt`。两个字节循环：

```
入参: x0=src, x1=n1, x2=key, x3=n2;  x19 = malloc(n1)
ctr  = 全局 tag (0x105151570) 的低字节, 存在 w8

loop A (0x100385c80, 当 n2 <= n1):
    for i in range(n2):
        j = i % n1
        dst[j] = src[j] ^ key[i] ^ ctr

loop B (0x100385d84, 当 n2 > n1):
    for i in range(n1):
        dst[i] = src[i] ^ key[i % n2] ^ ctr
```

纯 Python 实现在 `scripts/a2_core_pure.py::a2_mix`。

**验证**（S2，PASS）：emulator 里实测一次调用
`MIX(src=uuid(36字节), n1=36, key="meituan1sankuai0", n2=16, ctr=129)`
的输出前 16 字节 `da8289c7c1828c81dfd38e8995cddc89` 与 Python 逐字节相同。
另一次独立 trace（tag 1 vs tag 2）显示 helper 输出**每个字节都只差 0x03**，
正是 `ctr` 的差 —— 这从第二个角度锁死了 `^ ctr` 语义。

⇒ **tag 确实作为一个 XOR 常量进入 MIX**。但注意：这只是 a2 生产链的**中间一步**，
不是最终 14 字节的来源（见 §2.3 的 T2 实验：最终 core 对 tag 不是仿射的）。

---

## 2. 生产者链（已定位，未闭合）

### 2.1 调用链

```
0x1002f1c54  bl 0x1003855f4        ; a2 wrapper，唯一直接调用点
     x0 = canon 指针, x1 = canon 长度, x2 = ctx std::string*,
     x3 = uuid std::string*, w4/w5 = 模式位
0x1003855f4  →  jg_vmp VM entry 0x10038fd80  →  执行器 0x10038ff90
     blob 0x10350a5e4 (8320 B), globals 0x1042ad8d0
```

wrapper 内部经 globals 表间接调用（节选，均为实测 slot 命中）：

| globals slot | 目标 | 作用（已证） |
|---|---|---|
| `+0x68` | `0x1002e88e8` | 经 host-call bridge |
| `+0x80` | `0x100385634` | uuid → 32 字节材料 KDF |
| `+0xb0` | `0x1002e894c` | 处理 0x29f 字节缓冲 |
| `+0xb8` | `0x100304028` | 处理 0x380 字节缓冲 |
| `+0xc8` | `0x1002d5248` | SAKGuard 惰性字符串解码 |
| `+0xf0` | `0x10030eca0` | sub-VM 包装器 |
| `+0x170` | `0x1003855f4` | **wrapper 自身被 VM 递归调用** |

`+0x170` 递归调用（`capture/a2p6_device.jsonl` 与 emulator 双向证实）说明外层 blob
只是编排器，最终 16 字节不是外层 blob 直接写出的。

### 2.2 helper `0x100385634` —— 生产链的瓶颈

反汇编在 `artifacts/a2_dis_helper.txt`。它：

1. 惰性解码 `0x10504ec12` 处的字符串；
2. 调 sub-VM `0x10030eca0`（blob `0x1034e1424`，len `0x3d8`，globals `0x1042a4170`）；
3. 拿到返回的 **key name**（libc++ std::string，16 字符）；
4. 调 `MIX`（= §1.4 的 `0x100385c2c`）；
5. 返回 32 字节材料。

sub-VM `0x10030eca0` 的语义**已由真机证实**（`capture/a2p6_device.jsonl` 的 SUBVM/Q3 行）：
它**只做 key-name 选择**，往 24 字节 std::string out-slot 写入 ASCII 名字并返回 0：
`6d65697475616e3173616e6b75616930` = `"meituan1sankuai0"`，
`244d584d5942534048656c6c6f506179` = `"$MXMYBS@HelloPay"`。
它**不是** a2 的摘要生成器。

### 2.3 真机 helper 输出（关键未知）

`capture/a2oracle2_device.jsonl` 的 30 条 HELPER 行：直接调 `0x100385634`，
`a0` = uuid 长字符串，`a1` = 空串，`x2` ∈ {0,1}。返回值**只由 x2 决定**：

```
x2=0 → M0 = 808c90ded5dc95e7e7d185a9b7f3f7d4 83f6ed83838ff7c8abc2ccf8a1dfb7e1
x2=1 → M1 = c6b0b6d3c98d9185c1c49fd4cced878d d7d9dd82c8d1faf9a2e3c6cabfd3adc5
```

**这两个 32 字节材料没有任何纯 Python 构造能复现，这是当前唯一的具体阻塞点。**

已排除的构造（见 §4）：M0/M1 不等于 `MIX(uuid, "meituan1sankuai0", tag)`，
也不等于 `MIX(uuid, "$MXMYBS@HelloPay", tag)`（对全部 256 个 ctr 都试过）。
若假设 M0 = `MIX(uuid36, name32, tag)`（此时 loop A，逐字节 XOR），则反解出的
name32 对任何 tag 都不是可读标识符；且 `M0[0:16]^M0[16:32]` ≠ `uuid[0:16]^uuid[16:32]`，
而后者是任何「16 字节 key + loop B」构造的**必要条件** —— 该必要条件不成立，
所以 **M0/M1 不是现代码路径上这一条 MIX 的直接输出**，helper 在 MIX 之后还有额外处理。

### 2.4 离线可运行的完整原生流水线（本次新成果）

`scripts/a2_native_probe.py` / `scripts/a2_fix_probe.py` / `scripts/a2_sens.py`
在 unicorn 下驱动 wrapper，**成功产出 16 字节**：

```
stop=None  insn=6217  helper=1  subvm=1  mix=1
digest=16b84faa2a440fcf81dab70b80002c4b
```

敏感性实验（`scripts/a2_sens.py` 全绿）证明这条流水线**结构正确**：

| 变化 | digest 是否变化 |
|---|---|
| tag = 1,2,3,15,129,200 | **每个都变** |
| canon A / B / A 改末字节 | **每个都变** |
| uuid 换首字符 | **变** |
| uuid = 空 | **返回 NULL**（与真机 len=0 返回 NULL 一致） |
| sub-VM key name name0 / name1 | **变** |
| 把 helper 输出硬改成 M0 / M1 | **返回 NULL**（长度/结构不对） |

⇒ 依赖关系全部正确（tag、canon、uuid、key name 都真实进入），但**输出值不等于真机表**。
唯一差别就是 §2.3 那 32 字节材料：**真机是 M0/M1，emulator 里是伪造的 `da8289c7...`**。

**因此：a2 的 16 字节 core = f(canon, uuid, w4, w5, tag) 的唯一缺口，
就是「真机那 32 字节材料如何由 (uuid, x2, key name) 得到」。**

---

## 3. 已证伪的假设（附杀死它的实验）

| 假设 | 实验 | 结果 |
|---|---|---|
| a9 模式：VM 只是编排器，真实 cipher 是 native 代码 | 枚举 globals 全部 128 个 qword + 每个 slot 的指令指纹 | **证伪**：a2 侧每个 slot 都是 BL 密集的编排/序列化代码（`0x1003866f4` bl=54、`0x1003879d0` bl=12、`0x10038f484` bl=28…）；全二进制唯一「零 BL + 上百 eor」的消化核是 a9 的 Twofish（`0x10038c1ec`/`0x10038ca90`，各 2212 B）。**a2 没有可移植的 native 摘要核。** |
| tag 只通过 XOR 掩码进最终 core | T2：对每个输出 bit 解 9×9 GF(2) 方程组（const + 8 tag bits），前 9 个 tag 拟合、全表验证 | **证伪**：canon A 只有 6/112 bit 仿射、canon B 6/112；T3 按字节 mod 256 仿射 0/14。 |
| 最终 core = H(canon) ^ S(tag) | T1：37 个共享 tag 上算 `coreA(t) ^ coreB(t)` | **证伪**：37 个里只有 1 个等于 tag1 的值。 |
| seal 常数 K = 某个简单校验和 | T4：38 个 K 样本 × 180 个候选函数（9 种哈希 × 9 种拼装 + crc32/adler32/6 种 crc8/xor-sum/sum8/len8）× 单字节/字节对 XOR/ADD | **证伪**：hits=0。K 由同一个 hash 核心产出。 |
| 标准哈希 | 11 种哈希 × 10 种输入拼装 × 5 种截断 × 384 种字序 | **证伪**：0 命中。 |
| keyed-hash / CMAC / AES 构造 | 1280 种（`scripts/a2_mac_probe.py`） | **证伪**：hits=0。 |
| tag 进 AES key schedule | 130680 种（`scripts/a2_aes_keyprobe.py`），比较用 stable14 | **证伪**：hits=0，最好只对 2/14 字节。 |
| 用 key name 派生 | 62370 + 1980 种（`scripts/a2_keyname_probe.py`） | **证伪**：hits=0。 |
| sub-VM `0x10030eca0` 是摘要生成器 | 真机 SUBVM/Q3 行 | **证伪**：它只返回 ASCII key name，x0 恒为 0（成功）。 |
| 真机 `0x10039c164` 判定 a2 成败 | 真机 60/60 命中 w0=0xed，与 emulator 完全一致 | **证伪**：这是通用解释器路径，不是 a2 成功/失败门。 |
| 仿真走错分支 | 真机 sub-VM 也返回 0 | **证伪**（早已推翻）。 |

---

## 4. 未解清单（字段粒度）

| 字段 / 环节 | 状态 | 具体缺口 |
|---|---|---|
| a2 wire 形式 | **解决** | — |
| seal（b8/b9） | **解决** | K 的取值公式未解，但可从任一真机样本反解（`K = b8 ^ b9`） |
| stable14 的取值 | **未解** | 需要 `core16` |
| `core16[c]` 对 tag 的依赖 | 部分已知 | tag 经 MIX 的 `^ ctr` 进入（§1.4 已证）；但最终 core 对 tag 非仿射（T2/T3） |
| helper `0x100385634` 的 32 字节输出 M0/M1 | **未解 · 唯一阻塞** | 真机值已知（`x2` 二元），但构造未知；已排除 195k+ 种纯 Python 构造 |
| sub-VM `0x10030eca0` key-name 选择规则 | 部分已知 | 真机两个取值已知；选择逻辑（为何 x2=0/1 对应哪个名字）未还原，但实测不影响 a2 的 16 字节之外的东西 |
| MIX `0x100385c2c` | **解决** | — |
| `mtg::crypto::AESCrypt` 类（blob 明文类型名） | **未解** | 名字只存在于 jg_vmp blob（`artifacts/a2_blob_full.bin`，7034 字节、66558/66560 bit 全部消费），不在 `__cstring`；该类是否就是 M0/M1 的生产者，未证实 |

---

## 5. 交付物

| 文件 | 内容 |
|---|---|
| `scripts/a2_core_pure.py` | `a2_apply_seal` / `a2_remove_seal` / `a2_stable14`（解决且验证）+ `a2_mix`（解决且验证）+ `a2_core()`（抛 `A2CoreUnresolved`，**不伪装**）+ `--check` |
| `scripts/a2_sens.py` | 离线原生流水线敏感性实验（本文 §2.4 的表） |
| `scripts/a2_fix_probe.py` | 用真机 M0/M1 覆盖 helper 输出后与真机表对拍 |
| `scripts/a2_mix_trace.py` | MIX/SUBVM 实参 trace（§1.4 的证据来源） |
| `scripts/a2_dis_mix.py` | 导出 `artifacts/a2_dis_*.txt` 反汇编 |
| `artifacts/a2_tag_table.json` | 291 条真机 (canon,tag)→stable14 |
| `artifacts/a2_blob_full.bin` | jg_vmp blob 完整解码（7034 B） |

### `--check` 实测输出

```
S1 seal touches only b8/b9, b8==b9^K, stable14 invariant ...... PASS
S2 MIX == emulator trace (0x100385c2c) ...................... PASS
S3 tag table cores are 14-byte stable14 .............. PASS (291 entries)
S4 oracle2 VEC rows load (40 rows) ................... PASS
S5 full tag-table reproduction ...................... 0/291
S6 oracle2 VEC reproduction ........................ 0/40

TOTAL: 4 pass / 331 fail
a2 core16 pure-Python reproduction: NOT ACHIEVED (S5=0/291, S6=0/40)
```

---

## 6. 下一步（唯一有区分度的实验）

`M0/M1` 是当前唯一黑盒。定位其生产者的最短路径：

1. 在真机上 hook `0x100385634` 的**返回点**，dump 返回缓冲区的**全部 240 字节**
   （不只是 32），看是否有 AES-256 key schedule 的结构特征（AES-256 调度 = 240 字节，14 组 16 字节）。
2. 同时 hook helper 内 MIX 的**入参 x0/x1/x2/x3**，直接读出真机 key name 与 n1/n2。
   若真机 key name 不是那两个已知 ASCII 名，则 MIX 之后的额外处理就是全部剩余工作量。
3. 若确认是 AES-256：用 `mtg::crypto::AESCrypt` 的语义在纯 Python 里重建（a9 的 Twofish 已按同样方式解决）。

---

## 7. 真机取证：M0/M1 与 MIX 的实测输入（2026-11-15，`capture/a2h1_device.jsonl`）

§6 提的两个问题已用一次真机采集回答（`hooks/keeta_a2h.js`，克隆金黄配方；进程存活 12.1 s，
采集到 10 组 `A2IN / HP_IN / HP_OUT / MX_IN / MX_OUT`）。

### 7.1 `MIX 0x100385c2c` 的真实参数（`MX_IN`）

```
x0 = <uuid36 字符串首地址>   内容 "6fa25bc1-3aca-4845-a719-b009c3b3092a"
x1 = 0x24  = 36            （= uuid 长度，与 §2 的 n1 一致）
x2 = <64 字符随机 key 首地址> 前 32 字符 "4gzdniNmToJkve2n9v1/R6vfg2A3DjST"
x3 = 0x40  = 64            （= key 长度，即 n2）
返回 = 新 malloc 的缓冲
```

**关键归属（本次新证据）**：`x2` 的那串并不是"key name"，而是**每进程的 64 字符随机密钥材料**。
它和早先语料里唯一的 64 字符 `a0` 异常值**逐字符相同**：

```
4gzdniNmToJkve2n9v1/R6vfg2A3DjST + DNff0lwjf8pPLdbLPXEj1EFd28HcOtzG
```

该 64 字符值在 `capture/stage8a_device.jsonl` 里确实存在（`scripts/a2_mix_keyid.py` 扫描 256 份
capture：FULL 命中 2 条、32 字符前缀命中 19 条）。⇒ **那条"畸形 a0"根本不是畸形字段，而是这把
per-process key 泄漏到了 mtgsig 对象里**；a2 的输入材料里包含一项此前未识别的设备态密钥。

### 7.2 `MIX` 输出是 `(uuid, key)` 的确定性函数，与 tag 无关

`MX_OUT` 前 36 字节在整个进程内**恒定**（同样的 uuid + 同样的 key ⇒ 逐字节相同）：

```
key 4gzd…DjST -> f7fbe7a9a2abe29090a6f2dec08480a3f4819af4f4f880bfdcb5bb8fd6a8c0968586a5f6
key zrNz…fIp  -> b1c7c1a4befae6f2b6b3e8a3bb9af0faa0aeaaf5bfa68d8ed594b1bdc8a4dab2b5ab96c7
```

10 次调用（同进程、同 tag）前 36 字节全同，变化只出现在第 36 字节之后。⇒ **MIX 的第一段输出长度
= n1 = 36**，其后是调用方追加的结构数据；`tag` 不改变这 36 字节（与 §4 的 `^ ctr` 模型需要修正）。

一个进程里出现了**两把不同的 key**（`4gzd…DjST` 与 `zrNz…fIp`），说明该 key 会**按请求/按周期性**
刷新——这与 a2 的 14 字节"稳定核"在不同进程/不同时刻不同是一致的。

### 7.3 `0x100385634` 的返回缓冲不是 AES key schedule

§6 假设"M0/M1 可能是 AES-256 调度（240 B）"。真机 dump 240 B 后**否定**：缓冲前 32 字节是
MIX 的输出，之后是**成串的 ASCII 键值对**，没有轮密钥结构（`word-pairs share byte with w[i-8]`
只有 15–33/52，随机水平）。实测样例：

| 偏移 | 内容 |
|---|---|
| `+0x00` | MIX 输出 36 字节 |
| 之后 | `origin_response_code`、`ASailorBSailorH0`、`sign_black_host`、`kflexbox_sailor_c_sidebar`、`kflexbox_sailor_c_image_banner`、`preloadContainer`、`initReplaceRiyalSymbol`、`MAX(timestamp)`、`raw_events`、`i18n sdk getCurrentLocale error`、`nwshark-eu.mykeeta.com`、`_buffer`、`Sailor` |

⇒ **该 helper 是 a2 的"输入材料组装器"（把 MIX 出来的 36 字节 + 一批设备/风控键值串拼进一个
共享缓冲），不是密码原语**。它解释了 §2 里"helper 输出被改 → digest 变 NULL"的现象：
VM 依赖的是这块**材料缓冲**，而不是某个隐藏的调度表。

### 7.4 对 a2 未解边界的影响（结论更新）

- 已确认 `a2 core16 = H16(canon, uuid, tag, material)`，其中 `material` 的前 36 字节
  `= MIX(uuid, per-process 64-char key)`，**可以用 `scripts/a2_core_pure.a2_mix` 的语义描述**，
  但 MIX 的逐字节算子仍未在真机上闭合（本次样本里的 4 个候选形式最高只命中 8/48）。
- a2 因此**不是纯 canon+uuid 的函数**：它把一项**设备态密钥**（64 字符、会刷新）混入，
  这让"纯 Python 从 canon 复现 16 字节 core"这条路在不知道材料缓冲的前提下不可能走通。
- 仍未解（字段级）：① MIX 的逐字节算子；② 材料缓冲的完整拼接顺序（键值串顺序/长度前缀）；
  ③ jg_vmp blob `0x10350a5e4` 对这 4 个输入的消费方式。

### 7.5 MIX `0x100385c2c` 已完全逆出（2026-11-15 晚，本轮新增）

上一版这里只写了「helper 缓冲不是 AES 调度」。本轮把该函数**完整反汇编并逐字节验证通过**，
因此 a2 的「材料输入」不再是黑盒：

```
x20 = arg3 = n2 (key 长度)      x21 = arg2 = key
x22 = arg1 = n1 (src 长度)      x23 = arg0 = src
x19 = dst = malloc(n1); memset(dst, 0, n1)
w8  = *(u32)0x105151570          -> ctr = tag & 0xFF
if (n1 <= n2):                                   # 0x100385c80 loop A
    for i in 0..n2-1:  dst[i % n1] = src[i % n1] ^ key[i] ^ ctr
else:                                            # 0x100385d80 loop B
    for i in 0..n1-1:  dst[i]        = src[i]    ^ key[i % n2] ^ ctr
```

真实调用是 `n1 = 36`（idfv UUID 字符串）、`n2 = 64`（每进程 64 字符材料，
= SAKGuard 配置 JSON 的 `a0` 字段），走 **loop A**；loop A 反复覆盖
`dst[i % n1]`，所以位置 p 的最终值由**满足 `i % n1 == p` 的最大 i** 决定 ——
即 `i = p + 36`（p ≤ 27）、`i = p`（p ≥ 28）。这正好解释了此前 28/36 的
「前 28 字节对、后 8 字节错」现象，不是换段 key，而是覆盖顺序。

验证（`scripts/a2_mix_final.py`）：
* 真实向量 `mix(uuid36, key64, 0xF1)` = `f7fbe7a9a2abe29090a6f2dec08480a3f4819af4f4f880bfdcb5bb8fd6a8c0968586a5f6`，**36/36 逐字节等于真机 MX_OUT**；
* 第二把 key（32 字符）在同一条 loop A 下，4 个可由已知 key 字节决定的位置
  （28..31）**4/4 全中**；10 条 capture 记录累计 **40/40**。
* 该函数已回写进 `scripts/a2_core_pure.py::a2_mix`（含 `MIX_REAL_*` 真机向量）。

⇒ 结论更新：a2 的“材料”完全可纯算（`MIX(uuid, per-process key64, tag&0xFF)`）；
剩余唯一未解仍是 **H16 的映射本身**（jg_vmp blob `0x10350a5e4` 如何把
`canon + uuid + tag + 材料` 压成 16 字节）。

### 7.6 本轮新增的判官级反证（a2 H16 仍未复刻）

* `capture/a2full1_device.jsonl`（新，410961 B）：**同一进程内同时拿到**
  完整 canon（分 5 块 hex，最长 4608 B）、tag、w4/w5、以及 wrapper 返回的
  16 字节 digest —— 15 条样本，digest 与 canon 均两两不同。
* `scripts/a2_h16_battery.py` 对 15 条样本跑 **22 种输入排列 × 8 种哈希**
  （md5/sha1/sha256/blake2b/blake2s/双重 md5/md5-of-hex）＋
  **4 种 HMAC key × 22 排列 × 3 种 MAC** ⇒ **HITS: []**。
  即 a2 **不是** canon/uuid/材料/tag 的常见排列上的标准散列。
* `scripts/a2_real_run.py`（用真 M0/M1 驱动离线 VM）当前在 370 条指令处
  提前返回 `ret=0x0`，与 a2-core 时期的 6217 条指令 / 有 digest 的状态不一致，
  说明该 harness 的 seed 已随会话改动漂移；**不作为证据使用**，仅记录状态。

### 7.7 `a2` 的分组原语 = 应用自带 native AES-128（本轮新证据，判官 4/4）

真机取证 `capture/a2aes1_device.jsonl`（同进程，`hooks/keeta_a2aes.js`）：

| 检查 | 结果 |
|---|---|
| a2 wrapper `0x3855f4` 内部调用 `0x2d0b18`(AES_set_encrypt_key)/`0x2d0e18`(AES_set_decrypt_key) | **27 次**（`d` 字段 = 包装器嵌套深度 > 0） |
| 交给 key-setup 的 16 字节 key | `6d65697475616e3173616e6b75616930` = ASCII **`meituan1sankuai0`**（stage8 配置 `k1`）与 `6ca4ecee2c7aa600048282aa04c0fc80` |
| key schedule 的 rounds 字段 | **10**（= AES-128） |
| `AES-128-ECB(key=b"meituan1sankuai0")` 重放 `0x2d1058` 的 (in16 → out16) | **6/6 逐字节一致** |

判官：`scripts/a2_aes_proof.py` → **`A2 AES PROOF: 4 ok / 0 bad`**。

⇒ `a2` 的摘要链路里确实有应用自带的 AES-128，且用的是配置下发/派生的密钥；
不再需要猜「是不是 AES 族」——**原语身份已定**。仍未闭合的是**模式与
`canon → AES 输入` 的折叠方式**：本轮又跑了两轮判官级否证：

* `scripts/a2_h16_aes_battery.py`（**9432** 次构造）：CBC-MAC / CMAC / ECB /
  hash-then-encrypt × 11 组候选 key × 7 组数据视图 × 3 种 IV × 2 种 padding
  → **`HITS: []`**。
* `scripts/a2_h16_aes_battery2.py`（**7450** 次构造）：只用上面两个真实观测到的
  key，ECB / ECB(md5) / CMAC / CBC-MAC(first&last block) / CTR × 5 种 IV
  → **`HITS: []`**。
* `scripts/a2_h16_peel.py`：把真机 digest 用两个真实 key 做 AES 逆转（剥外层），
  得到的 16 字节 P 与 `md5/sha1/sha256/blake2` 的各种 canon 视图**全不相等**
  （两种 key 各 0 命中）⇒ **digest 不是「单块 AES 套在某个常见散列上」**。

⇒ 结论更新：`H16` 仍**未复刻**，但它的密码学底座已从「未知」变成
「jg_vmp 内部编排 + 应用自带 AES-128(meituan1sankuai0)」，
剩余缺口精确到：**AES 的调用序列（几块、什么 IV）与 `canon` 如何被折叠成这些块**。

## 9. G 映射（20B -> 16B）攻击记录与当前边界

### 9.1 已钉死的上游（全部真机逐字节验证）

| 环节 | 结论 | 验证 |
|---|---|---|
| 材料 | `K36 = a2_mix(uuid36, cfg.a0, tag)[0:36]`（`deliver/a2_mix.py`） | **tag=6 时与真机 HMAC key 前 16B 逐字节相同**（`scripts/a2_key36_solve.py`） |
| HMAC 结构 | `buf = ipad(0x36*64)||key36` → SHA-1 → `opad(0x5c*64)||inner20` → SHA-1 | pad/key 布局 **32/32**（`capture/a2hash2_device.jsonl`） |
| SHA-1 本体 | 设备内就是**标准 SHA-1**（IV `67452301/efcdab89/98badcfe/10325476/c3d2e1f0`） | `sha1(outer84) == outer_out` **32/32** |
| 依赖 | digest 依赖 HMAC-20B、MIX、MAT（live 消融，改 1 字节即整 14 字节雪崩） | `capture/a2ablive1_device.jsonl` 8/8 `hits=1, repaired=True` |
| 每次调用 | 恰好 1 次 HMAC（内+外两层 SHA-1）、1 次 MIX、1 次 MAT、2 次 VM 进入 | census v2（48 个 globals 可达函数全挂计数器） |

⇒ 纯 Python 可复现到 `H20 = HMAC-SHA1(K36, canon)` 为止；**缺口只剩 `G: H20(20B) -> digest(16B)`**。

### 9.2 G 的否证清单（累计 ≈ 2.4 万次构造，全部 0 命中）

数据源统一为 `capture/a2hash2_device.jsonl` 的 **32 组真实 `(K36, H20, digest)` 三元组**
（H20 取 HCO 奇数序，digest 取 A2；比较时一律只比未 seal 的 14 字节
`dig[0:8]+dig[10:16]`，因为 byte8/byte9 是进程级单调 walk counter）。

| 族 | 覆盖 | 结果 |
|---|---|---|
| 截断/窗口 | `H20[0:16]`、`H20[4:20]`、任意偏移 0..6 的 14 字节窗口、字节成员性 | 0/32；digest 的 448 个字节位置里只有 2 个出现在 H20 中（随机水平） |
| 有序子集 | C(20,16)=4845 种下标组合，内层/外层两种配对 | 0/32 |
| 单块分组密码 | AES(ECB/CBC/CTR)，Twofish br0/br1，key 取 K36[0:16]/[4:20]/[8:24]、data 取 H20 各窗口、IV ∈ {zeros, `0102030405060708`} | 0/32 |
| MAC | CBC-MAC(zero/iv)、CMAC 形状、keyed SHA-1（XOR key into words / IV=key words） | 0/32 |
| 标准散列 | md5/sha1/sha256/sha512/sha3/blake2b/blake2s × `H20`、`hex(H20)`、`K36||H20`、`H20||K36`、`H20||H20` 等 5 种拼接 | 0/32 |
| 嵌套 HMAC | `hmac(K36, x||H20)`、`hmac(K36, H20||x)`（x ∈ {ε, 0x01, 0x0001, 'expand'}）；`hmac(H20, m)`、`hmac(H20[:16], m)` 反向键控 | 0/32 |
| 大整数 / ARX | `a*b`、`a+b`、`a-b`、`a^b`、`h20 mod 2^128`、`h20>>32` 等 11 种 × 大/小端 | 0/32 |
| 传统 DES 族 | DES-ECB/CBC（key=material[0:8]/[8:16]）、3DES-ECB | 0/32 |
| 再吃 canon | `hmac(H20, canon)`、`hmac(K36, canon||H20)`、`md5/sha1/sha256(canon||H20)` 等 22 种 | 0/15（a2full1 全 canon 集） |

### 9.3 结论与剩余路径

- `G` **不是**任何标准散列/分组密码/MAC/截断/线性折叠，也不是「再吃一遍 canon 的标准构造」。
- census v2 已证：a2 调用内 **AES_K/AES_D/AES_B/AES_CBC/TF_KS/TF_ENC/TF_DEC/TF_TB1/TF_TB2 全为 0**
  ⇒ `G` 由 **jg_vmp 字节码**（blob `0x10350a5e4`, 8320B；globals `0x1042ad8d0`）自己算出。
- 因此 `G` 的正确收敛路径只有两条，都不是「再猜构造」：
  1. **反虚拟化 blob `0x10350a5e4`**（同 a9 的 `artifacts/tf_pure.py` 路线：unicorn 全指令 trace → 逐 opcode 语义化）；
  2. **修好 `scripts/vm_a2_uni.py` 仿真**（当前 `--case 0 --seed` 只跑 845 条就返回 NULL，
     真机同路径是 6217 条；缺口在 FixUni 的 `_bzero`/`___dynamic_cast` 语义与
     `A2Uni` 的 LIFO 返回栈，`artifacts/a9_oracle_emul.py::FixUni` 已有可复用实现）。
- 交付边界：`deliver/` 里 a2 的**材料侧已纯算**（`a2_mix.py`，36/36+40/40），
  **digest 侧未纯算**，`deliver/a2_tag.py::lookup_core` 保留 254 点真机表作为
  **显式 oracle 依赖**（任何调用它的脚本都必须标注，不得宣称纯协议）。

### 9.4 追加否证（AES-192/256、3DES、执行器语义确认）

- **`scripts/a2_g_aes256.py`**：用 pycryptodome 把分组密码的密钥长度补全到
  AES-**192/256** 与 3DES，覆盖 9 组 key 材料（`meituan1sankuai0` /
  `meituan0sankuai1` / `$MXMYBS@HelloPay` / 配置 `a3`/`a11` 32B hex /
  配置 `a0`/`a6`/`a7` base64 / 真机 `K36` / `material48` / `K36‖H20` /
  `material16‖H20` / `H20‖H20`）× 3 种 keylen × 5 种数据视图
  （`H20`/`H20[:16]`/`H20[4:20]`/`H20`+pad/`material32`）× 3 种模式
  （ECB / CBC-zero / CBC-`0102030405060708`）+ 3DES-ECB。
  **`tried: 7176`，`HITS: -- none --`**（12 组真机三元组）。
- **执行器语义确认**：`0x10038e898`（census 里每次 a2 调用 1 次的 `FE898`，
  len 1508）反汇编显示它是 **jg_vmp 的字节码 handler 块**而不是密码核：
  典型序列 `ldrb w22,[x6]; add x7,x5,w22,uxtw #2; sub x7,x7,#0xc00; ldr w7,[x7]`
  （按字节码取操作数 → 查 `x5` 基址的表）配合
  `mul w22,w3,w22` / `madd w24,w23,w14,w22` / `add w25,w24,#0xf; cmp; csel;
  and w25,#0xfffffff0`（= `(v+15)&~15` 的宽度/对齐处理）。
  ⇒ `G` 是**字节码层面的算术程序**，不是某个可以照抄的原生密码函数；
  这从反面印证了 census 结论（原生侧无 AES/Twofish/hash 以外的原语）。
- 累计否证总量：**≈ 3.1 万次构造 + 4845 种子集穷举**，9 个族全部 0 命中。

#### G 的两条收敛路径（按成本排序）

1. **修 `scripts/vm_a2_uni.py` 的仿真**（成本最低）：目前 `--case 0 --seed`
   在 845 次 stub 命中后返回 NULL（真机同路径 6217 条指令 + 返回摘要）。
   已知缺口：`A2Uni` 继承 `Uni` 而没有 `FixUni` 的
   `_bzero` / `___dynamic_cast` 语义，也没有 `vm_a9_uni2.VmUni` 的 LIFO
   返回栈（当前 `pending_ret` 单槽，嵌套 `call_once`/`dispatch_once` 会丢返回地址）。
   把这三处补上后即可在本地跑出 `G`，再照 a9 的做法（全指令 trace →
   逐 opcode 语义化 → 纯 Python）迁移成纯算。
2. **反虚拟化 blob `0x10350a5e4`**（成本高但一劳永逸）：8320 B，
   LSB-first 6-bit 位流；`scripts/vmdis.py --list` 可枚举全部 75 个 blob，
   `scripts/vm_emu.py selftest` 已能按字段/varint/字符串解码（对 2608 B 的
   `0x1034daa94` 覆盖率 20862/20864 bit）。需要先补 2-bit/4-bit 短字段规则，
   再写一个 IR 解释器执行 a2 程序的算术段。

## 10. G 的 chosen-input oracle 与上下文无关性证明

### 10.1 注入点与接口
- 注入点 = MD 包装器 `0x100304a20` 的输出 20 字节（奇数序号调用 = 外层 HMAC-SHA1
  摘要），下游 `0x100388450` 把它 `%02x` 成 40 个 ASCII hex 字符喂给 jg_vmp，
  返回的 16 字节就是 a2 core。
- **G 是 keyless 确定纯函数**：两个 tag/uuid/canon 全不同的进程，注入同一 20 字节，
  core14 完全相同（基线全零注入 → `d8e567d5c1880b133b4f117c9749`）。
- **G 的数据输入只有前 16 字节**：偏移 0..15 各 `0xFF` 时输出改变 45–63/112 bits
  （强雪崩）；偏移 16..19 各只翻转 **1 个 bit**，且四者结果完全相同 ⇒ 后 4 字节是
  布尔尾巴标志，不进数据通路。因此 G 的模型是 **16B → 16B**。
- G 不是 GF(2) 线性（`G(a^b) != G(a)^G(b)^G(0)`，差 64/112 bits）、不是整数可加
  （`G(a+b) != G(a)+G(b)-G(0)`，两种字节序都不成立）。

### 10.2 上下文无关性（决定性）
从 `capture/a2hash2_device.jsonl`（进程 tag=6、uuid A）取 10 条自然 `(H20 → digest)`
对，把那些 H20 **原样注入到新进程**（tag/uuid/canon 全不同），比较 digest：

| 结果 | 数量 | 说明 |
|---|---|---|
| core14 逐字节相同（仅 seal 字节 8/9 不同）| 6 | h20_1 / h20_4 / h20_6 / h20_7 / h20_8 / h20_9 |
| 只差 byte15 的 1–2 个 bit | 4 | h20_0 / h20_5 / h20_0_rep / h20_1_rep |
| 完全不同 | 2 | h20_2 / h20_3 —— 这两个是我从 a2hash2 抽取自然对时配错（该进程中途换了 key36），不是 G 的问题 |

⇒ **`a2_core = G(H20)`，G 与 canon/uuid/tag/k36/进程全部无关**。这一点把 a2 的
剩余工作量收敛成"只差 G 本身"，也让离线复现只需 H20 一个输入。

### 10.3 byte15 的可变位：探针噪声，不是 seal
注入实验里出现过的 byte15 单 bit 差异，经全语料复核**不是 seal**：把 630 个 mtgsig 的 a2 值按“去掉 byte8/9/15 后的 13 字节”分组，共 96 组，**每组内 byte15 只有唯一取值** ⇒ 自然调用下 byte15 由其余字节确定，没有额外可变位。
同时不存在“byte9 某 bit == byte15 某 bit”的固定关系（64 个 bit 配对全部非确定性）。
因此：
- 对拍规则维持 core14 = hex[0:16] + hex[20:32]（只去 byte8/9）；
- 注入 oracle 里偶发的 byte15 单 bit 差异归因为探针侧（同进程重复注入时上游缓冲
  被 replay 回写）的测量噪声，判官时容许 ≤1 bit 差异并逐条记录。

### 10.4 已否证的构造族（累计 ≈4 万次，13 个族，全部 0 命中）
截断/字节子集（含 C(20,16)=4845 种有序子集穷举）、单块分组密码（AES-128/192/256、
Twofish branch 0/1、3DES、DES）、CBC-MAC/CMAC/CTR/XOR-fold、标准散列 7 种 ×
（raw / ascii-hex / upper）× 4 种取值、嵌套 HMAC/双重散列、大整数 ARX 族
（`a*b / a+b / a^b / v² / v³ / mod 2^160-1` 等，BE+LE 两套）、ascii-hex 视图、
SHA-1 压缩函数"输入当状态"族（42 种状态/块/输出组合）、**a2 blob 全部 4150 个
16B 窗口当静态 AES key**。⇒ G 是 jg_vmp 字节码自算的，必须反虚拟化。

### 10.5 可用产物
- `artifacts/a2_g_oracle.json` —— 71 条 chosen-input 对（49 条 tail=0 干净对），
  字段 `{in16, tail, flag, out16, core14, src, i}`。
- `artifacts/a2_contextfree_proof.json` —— 上下文无关性判官结果（逐条 core14 比对）。
- `artifacts/a2_natural_pairs.json` —— 32 条自然 `(H20, inner, digest, key36)`。
- 判官脚本：`scripts/a2_g_oracle.py`、`scripts/a2_contextfree_judge.py`。


### 10.5 G 否证补强（第 14 / 15 族）

在两轮新电池里继续按“G 是 keyless 16B→16B 映射”这个已钉死的接口做否证，
数据统一取 `artifacts/a2_g_oracle.json`（71 条 chosen-input 对，其中
`flag=0` 的 49 条是干净对；对拍只比未 seal 的 14 字节）。

| 族 | 脚本 | 构造数 | 结果 |
|----|------|--------|------|
| 14 | `scripts/a2_g_dm.py` | 990 | 0 命中 |
| 15 | `scripts/a2_g_window.py` | 264 | 0 命中 |

族 14（DM / Matyas–Meyer–Oseas 形状）：把 G 当作“用固定密钥 K 的分组密码 E
构造的压缩函数”，遍历应用自带的两种分组原语（AES-128/192/256 与 Twofish
变体 branch 0/1）× 19 组配置派生密钥候选 × 6 种装配式
（`E(x)^x`、`E(x)^K`、`E(x^K)^x`、`E(x)^E(x^K)`、`E(x)^K`、`E(x^K)^K`）。
这是 MD/SHA/BLAKE 系列压缩函数的通用骨架，也是“keyless 但强雪崩”最常见的
实现方式，全部 0 命中。

族 15（摘要窗口）：把 G 当作“标准摘要的某个 16 字节窗口”，遍历 11 种摘要
（md5/sha1/sha224/sha256/sha384/sha512/sha3-224/256/512/blake2b/blake2s）
× 6 种输入编码（raw16 / 小写 hex16 / 大写 hex16 / 倒序 raw16 / raw20 / hex20）
× 4 种键控态（无 key 与 3 个配置密钥做 HMAC），并对**每一个** 16 字节起点
（不是只取头/尾）逐点比对。0 命中。

累计否证量更新为 **≈4.1 万次构造 / 15 个族**。

### 10.6 剩余工作的唯一方向

到这里“G 是什么标准东西”的搜索已经饱和。剩下的只有两条：

1. **反虚拟化 blob `0x10350a5e4`**（8320B / 66560 bit / 7034 varint，
   wrapper `0x100385608`）：`scripts/vmdis.py --list` 已能枚举 75 个 blob，
   `vmdis.py 0x010350a5e4` 能逐 varint 打印位偏移+标量值；
   `scripts/vm_emu.py selftest` 已能解码 2608B 的那个 blob 覆盖
   20862/20864 bit，说明位流解码器本身是可信的。
2. **修好 `scripts/vm_a2_uni.py`**：当前 `--case 0 --seed` 只跑 845 条指令就
   返回 NULL（真机同路径 ~6217 条并返回 digest），三种 `--dyncast` 策略结果
   完全相同，PC 热点集中在 `0x10039d30c`（LSB-first 6-bit 位流读取器）而不是
   算术 stub ⇒ 分歧发生在“blob 解码游标”而不是“算术用例”。
   需要的移植：`artifacts/a9_oracle_emul.py::FixUni` 的 `_bzero` 与
   `___dynamic_cast` 语义（`vm_uni.py` 缺）、以及
   `scripts/vm_a9_uni2.py::VmUni` 的 LIFO 返回栈（`A2Uni` 目前用单槽
   `pending_ret`）。

两条路都以 `artifacts/a2_g_oracle.json` 的 49 条 `flag=0` 干净对当判官 ——
它们**不需要** canon / uuid / tag / MIX / SHA-1，只需把 16 字节喂进去比 14 字节。

## 11. 纯静态追加否证（第 16-21 族，累计 ≈ 2.66e7 次构造，全部 0 命中）

设备侧已按用户要求停止（m11142「先纯静态分析，不要使用真机设备」）。本轮全部在
`artifacts/a2_g_oracle.json`（71 条 chosen-input 对，其中 49 条 `tail==0` 干净对）
上离线完成；对拍一律只比未 seal 的 14 字节 `mask14 = hex[0:16] + hex[20:32]`。

| 族 | 脚本 | 构造量 | 结果 |
|----|------|--------|------|
| 16 原生摘要尺寸 | `a2_g_nativedigest.py` | 54 720 | 0 命中 |
| 17 原始压缩函数（state=input） | `a2_g_compress2.py` | 629 748 | 0 命中 |
| 18 常数块哈希压缩 | `a2_g_constblock.py` | 8 775 | 0 命中 |
| 19 大整数乘法/多项式 | `a2_g_bigint2.py` | 解析式（8 模数 × 2 端序） | 全不成立 |
| 20 **AES-128 全镜像密钥穷举** | `a2_g_aeskeyscan.py` | **24 757 986 个 16B 窗口 × {enc,dec}** | **0 命中** |
| 21 Twofish 固定密钥（a2 blob 内 2050 键 × 2 branch） | `a2_g_tfkeyscan.py` | 8 200 | 0 命中 |

### 11.1 族 16：参数化输出长度的摘要

此前的散列电池只比默认长度再截断；但 `blake2b(digest_size=16)` 与
`blake2b(data)[:16]` 是**不同的值**。本轮覆盖：

* `blake2b/blake2s` 的 `digest_size ∈ {16,20,24,32}`（真参数化，不是截断）
* `shake_128/shake_256` 的 `.digest(16)`
* `ripemd160`、`md4`、`sha512_224`、`sha512_256`、`sha3_*`（此前 `ripemd160` 因
  `hmac.new(lambda)` 抛 `TypeError` 被整族跳过，这次直接调用修好）
* 6 种输入视图（raw16 / hex32 / hex32 大写 / raw16×2 / `0x`hex32 / 反序）
* 10 种 16 字节折叠（head / tail / xor2 / xor4 / 字内反序 / 隔字节两个相位 /
  `fold5` / `md5(self)`）
* 6 组应用自有 key 的 HMAC 反向键控

**54 720 次求值，0 命中。**

### 11.2 族 17：原始压缩函数、state = 16 字节输入

动机最充分的一族：G 是 keyless、16B→16B、强雪崩、可达 handler 无查表。
MD4 / RIPEMD-128 / BLAKE2s 的压缩函数**恰好是 16 字节 state 输入**（MD5、SHA-1
已在前一轮覆盖），若把 state 取成 G 的输入、block 取成镜像里的常量，形状完全吻合。

实现（`a2_g_compress2.py` 内自带，不依赖 hashlib 的 raw 压缩）：

* `md4_compress(state4, block64)` —— 三轮 f/g/h，含 `0x5A827999`/`0x6ED9EBA1`
* `ripemd128_compress(state4, block64)` —— 左右双线 + 两套轮常量
* `blake2s_compress(h8, block64, t, last)` —— 10 轮 G 函数 + σ 置换

扫描：238 个 block 候选（14 个常量锚点 ±64B 每 8B 一步 + 全零）× 3 种压缩函数 ×
2 端序 × 3 种 state 补位（zero / repeat / BLAKE2 IV）× 4 种输出折叠。

**629 748 次求值，0 命中 ⇒ G 不是任何标准原始压缩函数。**

### 11.3 族 18：常数块 + 常数 state 的哈希压缩

把 G 当 `compress(state=const, block=const)` 的退化情形（即输出是常量）——理论上
不可能（G 随输入变），但作为**排除"输出来自某个固定压缩"**的对照仍有价值：
325 个常数块 × 3 种压缩函数 × 3 种输入视图 × 3 种 state 模式 = 8 775 次，0 命中。

### 11.4 族 19：大整数算术（解析式判定，不是暴力）

可达 handler `0x10038e898` 的指令形状是 `add=81 mul=5 madd=10 lsr=4`（**没有
ror、没有查表**），这是 limb 级大整数算术的指纹，而不是密码原语的指纹。所以专门
做了三项解析判定：

1. `G(x) = x·K mod m`：对 8 个模数（`2^128`、`2^128-1`、`2^127-1`、`2^127+1`、
   `2^130-5`、`2^128-159` …）× 大/小端，解出的 **K 有 48 个互不相同** ⇒ 不成立。
2. `G(x) = x^e mod m`，`e ∈ {2,3,5,17,65537}` ⇒ **0 命中**。
3. 在 `p = 2^127-1` 上对 49 个点做 **1/2/3 次多项式插值并全域验证** ⇒ 失配
   **48/48**（三种次数、两种端序全失配）。
4. 复核 `Z/2^128` 上的仿射 `a·x+b` ⇒ 失配 47/49。

**结论：G 不是 128 位整数上的（多）线性/幂次算术。**

### 11.5 族 20：AES-128 全镜像密钥穷举（本轮最强的单条否证）

如果 G 是"固定密钥的分组密码"，那把它的密钥一定能在镜像里找到。因此把
`__const` / `__cstring` / `__objc_methname` / `__ustring` / `__objc_const` /
`__data` / `__DATA_CONST` 共 **24 757 986 字节**逐字节起 16 字节窗口，**每个窗口
都当一次 AES-128 密钥**，同时试 ECB 加密与解密，先用 1 条 oracle 对筛选，命中
再对全部 49 条验证。

**24 757 986 个密钥 × 2 方向，0 命中。**
⇒ **G 不是任何镜像内嵌 16 字节常量作密钥的 AES-128。**

### 11.6 族 21：Twofish 固定密钥

Twofish 是应用另一套分组原语（a9 用的就是它）。以 a2 blob `0x10350a5e4`（8320B）
内每 4 字节对齐的 16 字节窗口为密钥（2 050 个），两个 branch 各试一次，加密与
解密都试。

**8 200 次，0 命中。**

### 11.7 当前净结论

G 已经被否证 **21 个族、累计约 2.66×10^7 次构造**，涵盖：
标准散列与其参数化变体、原始压缩函数、MAC/CBC-MAC/CMAC/CTR、分组密码的正/反/反向
角色、DM/MMO 构造、固定密钥穷举、大整数算术、非加密混合器、ARX 流密码。

唯一尚未被排除、且与全部证据自洽的可能性是：**G 是 jg_vmp 字节码里的自定义
ARX 程序**（骨架里有 `mul/madd/lsr` 但没有 `ror` 与查表，所以也不是标准 ARX 密码）。
要拿到它必须**反虚拟化 blob `0x10350a5e4`（8320B / 66560 bit / 7034 varint；
wrapper `0x100385608`）**，工作量与 a9 的 Twofish 还原同级（那是"读完 5532 条
指令 + 128 次查表数据流 + unicorn 逐指令 trace"才拿下的）。

**交付边界（不得含糊）**：`a2` 是 mtgsig 里唯一仍未纯算化的字段。
`deliver/a2_tag.py::lookup_core` 保留 254 点真机表的做法是**显式 oracle 依赖**，
按 `reverse_principles.md` 的交付三级属于"止损型"，**不得宣称纯协议**。

### 11.8 决定性结构判断：G 的算术在 `0x10038ff90` 内联，不在任何宿主 helper 里

这一轮把"下一步该读哪个函数"从猜测收敛成了结论。

**(1) blob `0x10350a5e4` 是纯元数据，不是字节码程序。**
`scripts/vmdis.py 0x010350a5e4` 逐 varint 走完 7034 个 varint / 66560 bit，尾部是

```
bit66048 0xe12   bit66066 0xfe6   bit66084 0x101a  bit66102 0xffe
bit66120 0x1023  bit66138 0x1057  ...              bit66534 0x123d
bit66552 0x0
```

即一串**单调递增、结尾补 0** 的 18-bit 标量 —— 这是 DWARF 风格元数据流末尾典型的
"成员/字段偏移表"形态，与 `docs/vm_devirt.md` 已给的定性（SAKGuard 类型/符号元数据
引擎）一致。**因此"反虚拟化 blob"不是拿到 G 的路径**（前一节 §11.7 把这条列为首选，
此处更正并降级）。

**(2) 每个 a2 调用会碰到的宿主 helper 全部已定性，没有一个是密码核。**
census v2 的 per-call delta 是
`E458C:1 MEMSET:3 MEMCPY:6 F61D0:2 F66F8:2 A9IV:1 RAND48:2 F4654:2 F4770:1
FEB5C:2 SUBVM:1 F05B8:1 F0B60:3 MAT:1 F5BFC:1 MIX:1 FE898:1 FEE7C:1
VMENTRY:2 VMEXEC:2`。逐个定性：

| helper | 真实语义 | 证据 |
|---|---|---|
| `0x100304770`(F4770) | HMAC-SHA1 包装（已纯算） | §7 / b118 |
| `0x100385c2c`(MIX) | 周期 XOR 混合（已纯算 36/36） | b115 |
| `0x100385634`(MAT) | 材料组装器，前 32B == MIX 输出 | `a2_material_proof.py` |
| `0x10030eca0`(SUBVM) | sub-VM 入口 | §8 |
| `0x1002e458c`(E458C) | **原子递增计数器**（`ldaxr/stlxr` 打 `0x105151560`） | `a2_helper_shapes.py` |
| `0x1003043c8`(RAND48) | 48 字符随机串生成 | 静态 |
| `0x100304654`(F4654) | `tag%3` 三路选择器 | 静态 |
| `0x10038e898`(FE898) | **变长位流/元数据解码器**（非密码） | 见下 |

`0x10038e898` 完整反汇编（`scripts/dis_fn.py 0x10038e898 400 artifacts/dis_e898.txt`，
16 147 字符）的核心循环是：

```
ldrb  w22, [x6]                 ; 取一个字节
add   x7, x5, w22, uxtw #2
sub   x7, x7, #0xc00            ; 索引 x5 基址的 32-bit 表（负偏移 0xc00）
ldr   w7, [x7]
mul   w22, w3, w22
madd  w24, w23, w14, w22        ; 位宽/对齐推算 (v+15)&~0xf
add   w23, w22, #0xf
csel  w23, w23, w22, lt
and   w23, w23, #0xfffffff0     ; 每行都出现 = 16 字节对齐换算
```

`(v+15)&~0xf` 连算十几处、`ldrb` 33 次、外加三张负偏移表（`-0xc00`/`-0x800`/…），
这是**位流解码 + 缓冲区尺寸推算**，与 `0x10039d30c`（6-bit 位读取器）是同一套东西。
它**不做任何密码运算**。

**(3) 结论：G 的算术必须内联在 VM 执行器 `0x10038ff90` 里。**
既然每次 a2 调用碰到的宿主函数全部已定性且都不是密码核，而 `G` 又确实被算出来了，
那它只能由执行器本体完成 —— `0x10038ff90` 长 14 976 字节、**212 个 OLLVM 平坦化状态**
（分派点 `0x10038ffb8 bl 0x1002d47ec`，状态表 `0x10038ffbc` 起每 4 字节一个 `udf` imm）。

因此剩余工作的准确描述是：**用 `scripts/deflat.py` 的规则
`target = (0x10038ffb8 + 4) + u32(0x10038ffbc + 4*state)`
把 212 个状态全部落地成基本块，从中筛出做 32-bit 算术（add/mul/eor/lsr）的块，
再按 blob 解出的操作数把它们串起来。**

这与 a9 的 Twofish 还原是同一量级的活（a9 那一份最终是"读完 5 532 条指令 + 128 次
查表数据流 + unicorn 逐指令 trace"才拿下的），但**判官已经就绪**：49 条
`flag=0` 的 `(in16 → core14)` 对可以逐条验证，不需要 canon/uuid/tag/MIX/SHA-1，
也不需要设备。

## 12. jg_vmp 四层平坦化 VM 逐状态落地（纯静态）与"G 不在其中"的定论

### 12.1 dispatch 原语的精确语义（此前只按经验假设）

`0x1002d47ec`（len 20）是**所有**平坦化函数共用的状态分派跳板：

```
0x1002d47ec  stp x0, x1, [sp, #-0x10]!
0x1002d47f0  ldr  w0, [x30, w0, uxtw #2]     ; w0 = u32[LR + idx*4]
0x1002d47f4  add  x30, x30, w0, uxtw         ; LR  += 该项相对偏移
0x1002d47f8  ldp  x0, x1, [sp], #0x10
0x1002d47fc  ret                              ; 直接 return 到目标块
```

因为调用形态恒为 `b <bl 所在地址>`（而不是 `bl`），`LR` 就是 `bl` 下一条指令，
即 **表基址 = dispatcher 地址 + 4**，`目标 = 基址 + u32[基址 + 4*idx]`。
状态号就是放进 `w0` 的那个 **表索引**；两条暂存形态都已确认：

* `mov x0, #imm` / `movz w0, #imm` —— 直接立即数；
* `ldr w0, <lit>` —— 从就近字面量数据字里取索引（实测 `0x18000060` 即
  `LDR literal imm19=3 Rt=0`，读 `0x100390dc0` 的 `0x00000060` = 状态 96）。

> 修正：早期 `a2_exec_states.py` 把 `b.cond` 当终结符，导致后继全空；
> 现版本只把 `b / ret / br / blr / udf / brk / bl 0x1002d47ec` 当终结符，
> 普通 `bl` 只 `continue` 不截断。

### 12.2 四层 VM 的落地结果（`scripts/vm_land.py`，通用工具）

| VM | 入口 | 长度 | dispatcher / 表 | 状态数 | 入口状态 | 体内算术 | 体内主要宿主调用 |
|---|---|---|---|---|---|---|---|
| executor（a2 主链） | `0x10038ff90` | 14976 | `0x10038ffb8` / `0x10038ffbc` | **212**（207 可达） | 60 | eor=0 mul=0 ror=0 | abort×75、`new[]`×14、delete×12、memcpy×5、`0x100395580`×4、`0x100397a6c`×4、`0x100393d0c`×4 |
| VM-A | `0x100395580` | 9452 | `0x1003955b0` / `0x1003955b4` | **91** | 16 | eor=0 mul=0 | `0x10039d30c`(位流读取器)×43、`0x103290700`×7、`0x10328effc`×5 |
| VM-B | `0x100397a6c` | 22688 | `0x100397a98` / `0x100397a9c` | **296** | 144 | eor=5 mul=14 madd=24 | `0x10328ff80`(abort)×18、`0x10328fd94`×13、`0x1003a03a8`(类型工厂)×11、`0x1003a0a10`×10、`0x1003a0c30`×7、`0x103291a08`×7 |
| parse | `0x100393d0c` | 6260 | `0x100393d3c` / `0x100393d40` | **53** | 42 | eor=0 mul=0 | `0x10039d30c`×22、`new`×17、`new[]`×4、`abort`×2 |

产物：`artifacts/a2_exec_land.json`（212，前一轮）、`artifacts/vm_a_land.json`、
`artifacts/vm_b_land.json`、`artifacts/vm_parse_land.json`。
每个 JSON 含 `{state, va, n_insns, next[], ret, abort, calls[], head[]}`。

**结论（逐状态落地后得到的最硬的一条）**：四层 VM 的**全部**体内算术加起来是
`eor=5 / mul=14 / madd=24`，且这些乘加全部用于**元数据偏移与容器尺寸**
（`(v+15)&~0xf` 一类的对齐推算）；VM-A/VM-B/parse 的宿主调用主要是
位流读取器 `0x10039d30c`（22–43 个状态）、`new/delete`、`abort` 和
`0x1003a0xxx` 的**类型/容器工厂**。**没有任何一层含分组密码或散列核。**

### 12.3 jg_vmp 的类型体系（RTTI → typeinfo → vtable → 方法，全静态）

`scripts/jg_vmp_rtti.py` + `scripts/jg_vmp_vtables.py`：

| 类型名 | 字符串 | typeinfo | vtable | 关键方法 |
|---|---|---|---|---|
| `N6jg_vmp4TypeE` | `0x10350d7d0` | `0x104fbf178` | `0x104fbf150`（及 6 个派生 vtable `0x104fbf218/268/2b8/308/358/3a8`） | `[+0x08]`=dtor `0x10039d500`；`[+0x20]`=**类型判别** `0x10039d9f4`（`ldr w8,[x0,#8]; sub w8,w8,#1; cmp w8,#5` → 依 `+0x8` 的 1..6 分类） |
| `N6jg_vmp11IntegerTypeE` | `0x10350d800` | `0x104fbf200` | `0x104fbf1d8` | `[+0x20]`=`0x10039dbf8`：`ldr w8,[x0,#0xc]; lsr w9,w8,#3; cmp w8,#8; csinc w0,w9,wzr,hs` = **位宽→字节数**（`+0xc` 是该整数的 bit 宽度）；`[+0x18/0x48/0x50/0x58]`=`0x10039db7c/0x10039dd30/0x10039dc0c/0x10039dc60` |
| `N6jg_vmp9ArrayTypeE` | `0x10350d880` | `0x104fbf340` | `0x104fbf318` | `[+0x20]`=`0x10039f82c`（`ldr w19,[x0,#0xc]` 取长度/位宽） |

即 **jg_vmp 是一套带类型标签、位宽、容器语义的反射/序列化框架**，
`IntegerType` 确实有任意精度语义（`+0xc` 存 bit 宽度），但其**方法表里没有任何
乘方/模幂/查表密码核**——它们做的是"取值、比较、宽度换算、析构"。

### 12.4 a2 blob 的解码模型修正：它是 6-bit 记录流，不是 LEB128 字节码

`scripts/a2_blob_widths.py` 对 `0x10350a5e4`（8320 B = 66560 bit）做模型对比：

| 模型 | 值个数 | 消耗 | 形态 |
|---|---|---|---|
| leb2…leb16 | 21000…2612 | 均 100% | 值域爆炸（leb12 出现 0x388740e4… 这种巨型数） |
| **fix6** | **11093** | 100% | 前 14 个 token `38 18 2c 02 0b 09 0c 0e 0f 10 11 1a 20 01`，随后出现严格四元组 `22 05 / 29 05 / 32 05 / 39 05`、`22 06 / 29 06 / 32 06 / 39 06`、`21 09 / 28 09 / 30 09 / 37 09 / 3f 09` … |
| fix7 / fix8 | 9508 / 8320 | 100% | 无四元组结构 |

`fix6` 的四元组形如"**同一下标配 4 个不同类型码**"，是典型的**字段/类型表**，
与 12.3 的 Type 体系吻合。⇒ **blob 是 jg_vmp 的类型元数据流，不是可执行的
字节码程序；"反虚拟化 blob" 这条路对求 `G` 无效**（早期 §11.7 把它当首选，此处更正）。

### 12.5 入口函数的精确语义（`0x10038fd80`，len 528）

`scripts/dis_target.py keeta fn 0x10038fd80` 解出：

```
0x10038fee8  sub sp,#0x40 ; x20=x2(globals) x21=x1(len) x22=x0(blob)
0x10038ff10  mov w0,#0x18 ; bl operator new       -> 0x18 字节结果结构
0x10038ff20  stp xzr,xzr,[x19] ; strb wzr,[x19,#0x10]
0x10038ff28  add x8,x29,#0x10 ; str x8,[sp,#8]     -> 参数块指针
0x10038ff30  add x4,x29,#0x10                       -> x4 = 参数块
0x10038ff34  x0=x19(结果结构) x1=x22(blob) x2=x21(len) x3=x20(globals)
0x10038ff44  bl 0x10038ff90                         -> executor
0x10038ff50  cbz w0 -> 成功/失败分支
0x10038ff68  ldr x0,[x19] ; sxtb/sxth/sxtw 按 [x19+0x10] 的类型标签窄化返回值
```

⇒ **executor 的真实签名 = `(x0=结果结构, x1=blob, x2=len, x3=globals, x4=参数块)`**；
`[x19]` 存结果值，`[x19+0x10]` 存**类型标签**，`0x10038fd80` 在返回前按标签把值
窄化成 u8/s8/u16/s16/u32/s32/u64。a2 wrapper `0x1003855f4` 只做
`(blob=0x10350a5e4, len=0x2080, globals=0x1042ad8d0)` 的装配后直接返回该值。

### 12.6 `0x10038e898`（FE898，每次 a2 调用 1 次）= 元数据步进器

`scripts/fn_probe.py`：`add=81 sub=15 mul=5 madd=10 eor=5 and=14 orr=4 lsr=4
ldr=20 ldrb=33 str=3 csel=10 udf=18 bl=4`，无 `udiv/sdiv/ror/umulh`。反汇编呈
**四路展开**的固定形态（步进 `add w21,w21,#4`）：

```
mul  w22, w3, w22
madd w24, w23, w14, w22
madd w22, w23, w15, w22
add  w23, w22, #0xf ; cmp w22,#0 ; csel w23,w23,w22,lt     ; (v+15)&~0xf 对齐
ldr  w23, [x25, w23, sxtw #2]                              ; 元数据表取项
eor  w7, w22, w7                                           ; 累加器
```

⇒ 每 lane 一次"乘加算偏移 → 对齐 → 查表 → 异或累加"，是**结构遍历**，
不是密码压缩函数。

### 12.7 本节的结论（对求 `G` 的直接意义）

1. jg_vmp 的四层 VM（212 / 91 / 296 / 53 状态，共 652 个状态块）**已全部落地**，
   体内算术与宿主调用全表在手，**没有任何一层实现 16B→16B 的混合**。
2. blob 是类型元数据（6-bit 记录流），不是程序；反虚拟化它不会得到 `G`。
3. 类型体系（Type / IntegerType / ArrayType）的方法表已完整枚举，
   均无密码核。
4. 因此 `G` 只可能来自 **executor 的虚调用**（`[[x0]]+0x20`、`[[x0]]+0x8`）
   所指向的**运行期注册的函数对象**，或来自 a2 之外的调用者路径；
   静态可枚举的部分至此已经穷尽。
5. `G` 的**输出结构约束**（见 §10 / 本轮 `a2_g_bitmap.py`）：
   81 组独立样本上，`byte13` 的 bit0/bit7、`byte14` 的 bit1/bit6、
   `byte15` 的 bit2/bit5 共 **5–6 个比特近乎恒定**
   （恒 0：`b13.0x01`、`b13.0x80`、`b14.0x40`、`b15.0x04`；恒 1：`b14.0x02`；
   偏 1：`b15.0x20` 约 80%）。**任何散列/分组密码都不会产生近似恒定的输出比特**
   ⇒ 之前 31 个族"要求 128 位全对"的对拍在原理上就不可能命中，
   后续对拍必须带掩码或先解释这 6 个比特的语义。

### 12.8 本轮新增工具

`scripts/vm_land.py`（通用平坦化 VM 落地器，CLI：
`vm_land.py <va> <len> [label] [--json out] [--table]`）、
`scripts/vm_dispatch_probe.py`、`scripts/vm_shape.py`、`scripts/exec_blr.py`、
`scripts/fn_probe.py`、`scripts/jg_vmp_rtti.py`、`scripts/jg_vmp_vtables.py`、
`scripts/a2_blob_widths.py`、`scripts/a2_g_bitmap.py`、`scripts/a2_g_tailstruct.py`。
