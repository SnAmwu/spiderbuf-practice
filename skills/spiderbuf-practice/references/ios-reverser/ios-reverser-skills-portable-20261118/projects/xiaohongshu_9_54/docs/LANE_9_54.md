# 9.54 x-mini-sig / x-mini-nsig 前 16B lane 白盒纯算还原（LANE_9_54）

> 结论级别：A 级（指令级静态提取 + 数据逐字节对拍 + 真留出）。本文件所有地址均在
> `binary_analysis/discover.954.bin` 的 VA 空间（imagebase 0x100000000），
> 复现脚本在 `binary_analysis/lane954/`，纯算实现在 `pure/lane16.py`，
> 对拍工具在 `scripts/lane/verify_lane.py`。

## 0. 版本锚点与判官

| 项 | 值 |
|---|---|
| App | 小红书 iOS 9.54（build 9540813，`CFBundleVersion` 9540813） |
| 主二进制 | `binary_analysis/discover.954.bin`，397,177,536 B |
| sha256 | `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89` |
| 判官 | 真机抓包 `x-mini-sig` / `x-mini-nsig` 完整 64 hex（oracle 语料，见 §5） |
| 纯算输入 | 请求材料（method/path/query/body、`x-mini-mua` 全字段）+ 会话材料（mua.m/nonce） |
| 交付形态 | 纯算（不读 capture、不连设备、不调用 oracle） |

## 1. 结论摘要（TL;DR）

```
bank_sig  = sha256(P1)[:16]
bank_nsig = S5out[:16]                                  # S5 = HMAC(nk, P2)
lane16    = f(bank)          # f: GF(2)^128 -> GF(2)^128 的仿射映射（16x129B，两个 lane 复用同一个 f）
x-mini-sig  = hex(lane16(bank_sig)  || sha256(P1)[16:32])      # 64 hex
x-mini-nsig = hex(lane16(bank_nsig) || S5out[16:32])           # 64 hex
```

- **f 是同一个 16×129B 仿射映射**：每 lane 字节 = bank 128 bit 的 GF(2) 线性组合 ^ 仿射常数；
  `f(0) = c584b98f366daa1461bb0611cc4b94a9`，rank=129、incons=0。
- f 的 129×16 系数/常数**从 9.54 sign-core 内联 GF(2^8) 网络静态提取**（252 GF mul + 64 XOR2
  + 32 XOR3，poly 0x1b，两 pass 各 16 个收集器），不是经验拟合参数；静态重建矩阵与 oracle
  数据拟合结果**逐字节相同**（`rows_equal_fitted: True`）。
- 验证：历史语料 1636/1636、留出划分 818/818、**新 launch 独立留出 89/89（A 窗）+ 105/105
  （F 窗）+ 合并 194/194**，sig/nsig 完整 64 hex 全部逐字节一致；静态互证 252/252 dispatch +
  16/16 收集器（两 pass）、GF 站点计数 252（与 devirt954 的 251 差异见 §4.1 对账段）。
- 关键修正：任务早期把 `0x103606c3c/0x103606c64/0x10360764c/0x103607844` 当作「白盒引擎」，
  实测分别是 **SHA-256 init/update/final** 与 **X25519(load)**；真正的 lane 白盒是 sign-core
  内联扁平化 GF 网络（§4）。

## 2. 参数谱系表（字段级）

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| `x-mini-sig[0:32]`（lane16） | 本地生成 | `f(sha256(P1)[:16])`（f 见 §3.2） | 每请求，绑定 P1 | 1636/1636 + 89/89 逐字节 |
| `x-mini-sig[32:64]` | 本地生成（派生） | `sha256(P1)[16:32].hex()` | 每请求，绑定 P1 | 1636/1636；改动 P1 任意字段即变（参见旧结论 §3.5 与本文回归） |
| `x-mini-nsig[0:32]`（lane16） | 本地生成 | `f(S5out[:16])`，`S5out = HMAC(nk, P2)` | 每请求，绑定 P1+mua.m+nonce | 1636/1636 + 89/89 逐字节 |
| `x-mini-nsig[32:64]` | 本地生成（派生） | `HMAC(nk,P2)[16:32].hex()` | 每请求 | 1636/1636（Lead 独立复算亦 1636/1636） |
| `P1` | 请求材料派生 | `"{method}\n{path}\n{query}\n{sha256(body).hexdigest()}\n{mua_full}"` | 每请求；query 用原始百分号编码不解码 | 见 §5 |
| `mua.k/s/u/v` | 会话（App 启动时生成） | 不参与 lane；随 `x-mini-mua` 字段原样进入 P1 | 单次 launch 恒定（k=X25519 会话公钥, s=16B salt） | mua_full 整体入 P1，逐字节对拍覆盖 |
| `mua.m` | 设备毫秒时间戳 | `day = mua.m // 86400000`；P2 中 `str(mua.m)` | 每请求 | **P2 用 mua.m（非抓包 ms）**：用抓包 ms 计算时 tail 命中 0/1636，用 mua.m 时 1636/1636 |
| `mua.n`（nonce_hex） | 设备随机数（16B hex） | `nk = HMAC(ek, "NONC"+nonce_hex)`；P2 中 `nonce_hex` | 每请求 | 纳入 P2，逐字节对拍覆盖 |
| `ROOT_KEY`（32B） | **静态常量（二进制派生）** | `0x1035b9c9c` 从 5 张静态表（0x1156b930/950..96f/970/990/9b0）3 段变换得到，输出逐字节 == `029e212aad7ba2892807b2ef9d878ecf5303aeabee4da2664ef8a05a0a48c60f`（复算 MATCH，§4.6） | 全局常量 | 派生函数独立复算 MATCH |
| `ek` | 派生 | `HMAC(ROOT_KEY, "EPOC"+LE32(day))` | 每天 | Lead 语料 S1 out=ek 一致（104/104 nk==S5 key 等，见 §5） |
| `nk` | 派生 | `HMAC(ek, "NONC"+nonce_hex)` | 每请求 | S2 out=nk；nk==S5 key 104/104 |
| `tk` | 派生 | `HMAC(ek, "TOKN"+nonce_hex)` | 每请求 | S3 out=tk；tk==S4 key 105/105（S4 不在 lane 依赖链中） |
| `S5out` | 派生 | `HMAC(nk, P2)` | 每请求 | 尾段 `[16:32]`=nsig[32:64]；前 16B 入 f |
| `f`（16×129B） | **静态常量（二进制提取）** | sign-core GF 网络的两 pass 收集器表达式（§4） | 全局常量（whitebox key extraction） | 静态重建 == 数据拟合；f(0) 双向一致 |

说明：本表所有「本地生成」行在 `pure/lane16.py` 中一一对应函数；`verify_lane.py` 不读
capture、不连设备，只用语料中的请求材料与目标字段。

## 3. 算法

### 3.1 材料与公式

```
P1  = "{METHOD}\n{path}\n{query}\n{sha256(body).hexdigest()}\n{mua_full}"
day = mua.m // 86400000
ek  = HMAC-SHA256(ROOT_KEY, "EPOC" + LE32(day))
nk  = HMAC-SHA256(ek, "NONC" + nonce_hex)             # nonce_hex = mua.n（32 hex）
tk  = HMAC-SHA256(ek, "TOKN" + nonce_hex)             # 供 S4（不在 lane 依赖链）
P2  = P1 + "\n" + str(mua.m) + "\n" + nonce_hex + "\nS2"
S5out = HMAC-SHA256(nk, P2)                           # 32B
```

- `GET`/`payload=null` 时 `body=b''`；`query` 保持原始百分号编码（不解码）。
- `P2` 的时间戳是 **mua.m（设备毫秒）**；用抓包侧 `ms` 计算时 nsig 尾段 0/1636 命中，
  用 mua.m 时 1636/1636。

### 3.2 lane 仿射映射 f（16×129B）

对 bank 的 128 bit（`x = int.from_bytes(bank,'little')`），第 j 个 lane 字节：

```
lane[j] = sum_{b=0..7} bit((x & mask_{j,b}).bit_count() & 1) << b  ^  const_j
```

其中 `row[j] = mask_{j,0} ‖ mask_{j,1} ‖ … ‖ mask_{j,7} ‖ const_j`（129 B；掩码 16B LE）。
行常量（hex，每行 258 hex 字符 = 129B）：

```
lane00 59012f0d26000000750000007a0000006a0270166b0000009f0000008f0000005504e02dd60000003e0000001e0000007208ee568a00000009000000460000003d10f2a03200000067000000f70000007b20e54164000000ce000000ef0000007640cb83c90000009d000000de0000006c809706930000003a000000bd000000c5
lane01 3983880b4546000004760000a3d900004b85981dcfcb00000d9b0000e56a0000160b303b9e9700001b370000cbd500001595e87d78690000321800003472000013a858f0b494000060470000ca3d00002750b1e168280000c08e0000947b00004ea062c2d1510000811d000028f600001c41c485a2a30000023b000051ec000084
lane02 77d13bcf9772165a494656008e1e960018734d51b8963befdbcbfb009322ba0031e79ba3702c76deb797f70026447400141e0c89772afbe72669b900c3977f005fed23dc7927e19504942500083169003eda47b9f24ec22b09284a001163d2007db48e73e59c85561251950023c7a5007b681de7cb390bad24a32b00478f4b00b9
lane03 37fa083855ba884a9be90e8e5848dd5c580e1949ffce98dfac3a1293e9d967e4301c3292fe9d30be59752426d3b3cec856c26c1da880e837290347c3fe2e40cc1b7fd00305bb5824c9ee8008a5145dc536ffa1070a77b14993dd01114b29bb8b6dfe420e15ee629226ba0323965277175bfd841c2addc4254d7407472ca4ee2e8f
lane04 4025fadf9d0976d904a90000c6c40000406f0e61a71b9b6a0dfa00004a4c000001df1cc34f3637d51bf4000095980000429bc2590264187232410000edf4000044127f6d99c0473d602a00001c2c00000824ffdb33818e7bc0550000385800001049feb767021df681aa000071b100002092fd6fce043bec02540000e362000036
lane05 43c653958d0eefda39ce0000de870000454af4be9712316e4b530000638800000a95e87d2f2463dc96a70000c710000057ed836ed24728631581000051a700006c1c55492880be1d13cc00007dc800005838aa9251017d3b27990000fb90000030715425a303fb764e330000f721000061e3a94a4607f7ed9c670000ef4300006d
lane06 6b479f9b4b7bfa067eef580014da41003dc9a1acdd8d0e0b8231e9003d6ec2007a934259ba1a1c160563d3007bdc85001e611b293f4ec22b7428fe00e2634a005684a9c934e77f5097bea500d11dd4002d08539369cfffa02f7d4b00a23ba8005a11a726d29efe415ffb96004576500035234f4da53dfd83bff72c008aeda000aa
lane07 360284bdc5c1fc75dbc54f1b48a6c8c05b068cc74e43059f6c4ed02dd9ea5841360d198f9c870a3ed89ca15bb3d4b1835a19b6a3fccee9096bfc0dad2e0eaac60330e8fb3c5c2f670d3c544114ba9c4c0660d0f778b85fce1b78a983297439980dc0a1eff170bf9d36f1530652e972301b8142dee2e07e3a6de2a70da4d3e46014
lane08 6700821b754452e5b0253e96947b21002800872d9fcdf62ed16f42babc8d620051000f5b3e9aec5ca2df8474791ac40044009dad09708b5df59b367f664ea9006e00b84167a4455e5b12536959e772005c007083ce488abcb624a7d2b2cfe4003900e0069d9114796c494fa5659ec8007300c10d3a2229f2d8929f4bca3d900061
lane09 06b5f3eacc233e4947a3f241bdc5c3000ade153e556442dbc9e517c2c74e450014bd2a7caac984b793cb2e858f9c8a002fcfa61298b036266134ae4aa3fcd700582bbfcefc42530484caafd4fb3c6c0030567e9df984a70908945ea8f778d80061adfc3af3084f121128bc50eff1b000435af975e6119f24235179a0dee26100bb
lane10 49d045f439a680f09cee483ce29326005b71cf1c4bea8111a533d94427b56b0037e39e3896d402234b67b3894e6bd60026167885150e84b70a202e2f7e458a0004fdb4ff13ba889f89ae14631e19320009fa68fe2774103e135d29c73c32640012f4d1fd4ee9207c27bb528f7864c90024e8a2fa9cd340f84e77a41ef1c9930006
lane11 6d2383b9fe94af5bc334e5bbf7a186b4376485ca03bcf1ed455d2ecc18e38adc6ec90b940779e2da8abb5c9931c614b931b09591f0666aefd7435d88942dafc70e42a89b1f597a856cb35eabdffad83b1d8450373fb2f50bd866bc57bef4b0763b08a06e7f65eb16b0cd79ae7de861ed761141dcffcad72d619af25dfbd0c3da11
lane12 26b3b262ee62b54050158499b44b9a516bd5d7a633a6dec0f03f8caadcddaef256abaf4c674cbd81e17f1954b9ba5de50ae4ecfa20facf4292eab630c73f219a327b6b96ae962bc475c1e8f93b34d96564f6d62c5d2c5688ea82d0f37669b3ca49ecac58bb58ad10d405a1e6edd2669413d959b177b15a20a80a42ccdaa5cd28cc
lane13 0d7941c7e70c24109b52558c2d80e80f178bc24828146d30acf6ff95768138102f1785915129db6059ecfe2bed02712052574ae5445e93d0298ba8daf7840b4f28d7d40c6eb002b1c9450538c288fe9051afa818dc610462938a0a718510fd21235e5031b9c309c4261415e30b20fa4346bca063738612884d292ac61640f4874b
lane14 373b52847e725cccea0c058fcec18336594df68c8296e4553e140f915343855b329bec19052cc8aa7c291f22a7870bb6520c8bb6742acc98125e3acb81ce955a132345e89727c5fcceb07018cc5ca88326478ad02f4e8bf99d61e03199b850064d8e14a15f9c17f33ac3c1633370a00d1b1d2942bf392ee6758682c767e0411b94
lane15 79b27ea03297089787014ed4192c98ab0ad782e156b819b88802d27c2b74a8fc15af05c2ad7032701004a5f856e950f953ec742568776c77a7080524b4ff38585f6b97eae379d079c810449d71d2e91a3fd62fd4c6f2a1f29020893ae3a5d3357eac5fa88ce542e521401375c64ba66a7c59bf5019cb84cb438027ea8c964cd5a9
```

- `SIG_ROWS == NSIG_ROWS`（逐字节相同）：nsig 与 sig **复用同一个 f**。
- f(0) = `c584b98f366daa1461bb0611cc4b94a9`；rank = 129（128 列 + 仿射常数）、incons = 0。
- 每列语义：列 `c<128` = bank 字节 `c//8` 的 bit `c%8`；列 128 = 仿射常数。
  完整逐列来源表（lane j 的每个 bank 位/常数对输出 bit 的贡献）见
  `binary_analysis/lane954/lane_static_proof_9_54.txt` 的
  `=== per-lane column provenance ===` 段（格式 `b<字节>.<bit>:<该列 8 个输出 bit 掩码>`，
  例 lane0: `b0.0:35, b0.1:6a, …, b12.7:f2, K:c5`）。

### 3.3 输出组装与发布口径

```
x-mini-sig  = hex( f(sha256(P1)[:16])       ‖ sha256(P1)[16:32] )
x-mini-nsig = hex( f(HMAC(nk,P2)[:16])      ‖ HMAC(nk,P2)[16:32] )
x-mini-gid  = TITiny.getGid（另行还原，不在本文件范围）
```

> f 的常数是**从 9.54 二进制 GF 网络静态提取的确定性常量（whitebox key extraction）**，
> 不是从样本拟合出来的经验参数；数据拟合只用于交叉验证（矩阵逐字节相同）。

## 4. 静态提取与指令级互证

### 4.1 网络位置与结构

- sign-core：`TITiny +signWithMethod:url:payload:` imp 0x103591bc0 → 核心 `0x1035b9f8c`
  （控制流平坦化；帧 `x29 = sp+0x26c0`，canary 等略）。
- 内联 GF 网络：`0x1035bbb3c – 0x1035c72d4`，工作区 `x26 = sp+0x1000`。
- 材料缓冲：`B0 = x29-0x90 = sp+0x2630`（pass1 目标）、`B0' = sp+0x25a8`（pass2 目标）；
  SHA-256 ctx = `x29-0xf8`；`x19=sp+0x25a8`；`x25=sp+0x21b8`。
- 网络算子统计（`binary_analysis/lane954/net_ops_9_54.json`，383 ops）：
  252 GF mul（`mov w8,#0x1b` 标记；每 op = init 块 + 8 轮 bit-serial 乘 step 块 + resume 块，
  poly 0x1b=0x11B）、64 XOR2、32 XOR3、32 bank 注入（16+16）、3 个 computed 注入。
- 两个 gf src 由 staging 槽提供（0x1035bbb3c src=`X26[0x00]`、0x1035c1a04 src=`X26[0x990]`）。
- **GF 站点计数对账（devirt954 差异）**：本工作独立统计 GF 区 `mov w8,#0x1b` poly 标记站点
  **252** 个（首 0x1035bbb3c、末 0x1035c722c）；按本工作基本块切分（`b/b.cond/br/ret/cbz` 边界）
  该 region 共 731 块，其中 252 块各恰含 1 个标记、无块含 2 个。devirt954 按其 769 块 CFG 统计为
  251 个含标记块，与本工作差 1 个站点（其口径为「2 个站点不在可达块/作它用」，待其 CSV 按 VA
  对账；块数 769 vs 731 来自块切分/边界口径差异）。本工作以 252 为准：252 站点与
  `net_ops_9_54.json` 的 252 个 gf op 一一对应，每个 op 均有唯一 dispatch 站点，A1/A2 252/252
  通过，两 pass 各用其中 126 个进入 lane 依赖闭包（即全部 252 都被两 pass 覆盖）。
- bank 注入映射（i → X26 dst）：
  bankA（源 `x25+0x478+i` = S5out[i]）：`0:0x00,1:0xb8,2:0xc8,3:0xd5,4:0x10,5:0x160,6:0x210,
  7:0x21d,8:0x20,9:0x170,10:0x2b0,11:0x34d,12:0x2d,13:0x17d,14:0x2bd,15:0x3d9`；
  bankB（源 `x25+0x3f0+i` = sha256(P1)[i]）：`0:0x990,1:0xa48,2:0xa58,3:0xa65,4:0x9a0,
  5:0xaf0,6:0xba0,7:0xbad,8:0x9b0,9:0xb00,10:0xc40,11:0xcdd,12:0x9bd,13:0xb0d,14:0xc4d,
  15:0xd69`。bank 第 0 字节注入时 `orr w8,w8,#0xffffff80`（≡ |0x80）。

### 4.2 为什么两个 lane 用同一个 f（静态依据）

1. **同一份网络代码执行两次**：pass1（nsig）在 `0x1035bbafc` 起、pass2（sig）在 `0x1035c19b4`
   起；两段代码 `dst/src` 平移 `+0x990` 后**算子多重集完全相同**（126 gf/32 xor2/16 xor3，
   `pass_structural_equal: True`），注入也一一对应（16+16，`pass_injections_equal: True`）。
2. **64 XOR2 的对称性**：两 pass 的同名 XOR2 边（`[a]^[b] -> [d]`）在 +0x990 平移下成对出现，
   静态形式完全一致，故 f 的线性部分一致。
3. **32 inj = 16+16**：pass1 注入 bankA（S5 前 16B 到 A 组槽）、pass2 注入 bankB
   （sha256(P1) 前 16B 到 B 组槽）；两 pass 的网络对"注入槽"的处理方式一致 ⇒ 仿射映射相同。
4. 运行期旁证：每 pass 的 16 个收集器表达式与**同一个**数据拟合 f 行的 16/16 逐字节相等。

### 4.3 收集器（lane 出口）表

每 pass 16 个收集器，形态：`ldrb w8,[x26,A]; ldrb w9,[x26,B]; eor; ldrb w9,[x26,C]; eor;
ldr x9,[sp,#slot]; strb w8,[x9]`（lane0 为 `strb w8,[x25,#0x478]`/`[x25,#0x3f0]` 直存）。

| lane | phase1 va | 槽 / 目标 | 源三元组 | phase2 va |
|---|---|---|---|---|
| 0 | 0x1035bc7fc | direct B0+0 | 0xe6,0xde,0xe5 | 0x1035c26c8 |
| 1 | 0x1035bd354 | 0x1268 → B0+1 | 0x196,0x18e,0x195 | 0x1035c3224 |
| 2 | 0x1035be9e8 | 0x1278 → B0+2 | 0x2d6,0x2ce,0x2d5 | 0x1035c48c0 |
| 3 | 0x1035c0064 | 0x1288 → B0+3 | 0x3f2,0x3ea,0x3f1 | 0x1035c5f44 |
| 4 | 0x1035bde9c | 0x11c0 → B0+4 | 0x236,0x22e,0x235 | 0x1035c3d70 |
| 5 | 0x1035be168 | 0x1310 → B0+5 | 0x256,0x24e,0x255 | 0x1035c403c |
| 6 | 0x1035becb4 | 0x13c0 → B0+6 | 0x2f6,0x2ee,0x2f5 | 0x1035c4b8c |
| 7 | 0x1035c0330 | 0x13d0 → B0+7 | 0x412,0x40a,0x411 | 0x1035c6210 |
| 8 | 0x1035bf524 | 0x11d0 → B0+8 | 0x366,0x35e,0x365 | 0x1035c5400 |
| 9 | 0x1035bf7f0 | 0x1320 → B0+9 | 0x386,0x37e,0x385 | 0x1035c56cc |
| 10 | 0x1035bfabc | 0x1460 → B0+0xa | 0x3a6,0x39e,0x3a5 | 0x1035c5998 |
| 11 | 0x1035c05fc | 0x1500 → B0+0xb | 0x432,0x42a,0x431 | 0x1035c64dc |
| 12 | 0x1035c0b90 | 0x11e0 → B0+0xc | 0x472,0x46a,0x471 | 0x1035c6a70 |
| 13 | 0x1035c0e5c | 0x1330 → B0+0xd | 0x492,0x48a,0x491 | 0x1035c6d3c |
| 14 | 0x1035c1128 | 0x1470 → B0+0xe | 0x4b2,0x4aa,0x4b1 | 0x1035c7008 |
| 15 | 0x1035c13f4 | 0x1590 → B0+0xf | 0x4d2,0x4ca,0x4d1 | 0x1035c72d4 |

（三元组为 X26 节点偏移；lane k 源为 `{0x196,0x18e,0x195}+0x990*k` 段式结构，两 pass 一致。）
另有每 pass 第 17 个三源 store（phase1 0x1035bc5a8 → X26[0xa8] → 槽 0x11e0 → B0+12，
phase2 0x1035c2470 同构）：网络内部回写，随后被 lane12 收集器覆盖，不影响 lane。

### 4.4 dispatch 解码与执行序（252/252）

正确解码（Lead 实测纠正 + Mach-O chained-fixup rebase）：

```
MASK      = 0xFFFFFFFFF2466780        # mov x11,#-0x9880 ; movk x11,#0xf246,lsl#16
slot base = 0x11472AF00 + idx*8
slot_raw  = 0x100000000 + (u64(slot) & 0xFFFFFFFFF)      # chained-fixup rebase
target    = (slot_raw + MASK) mod 2^64                    # 普通 64 位加法
```

校验结果（`binary_analysis/lane954/t_order_check.py`，输出存
`lane_static_order_9_54.txt`）：

- mask 常量站点 252 个、dispatch 站点 252 个（全部 csel 式，0 个 direct）。
- **A1 loop-target == br 后物理下一条指令：252/252**。
- **A2 exit-target == 线性后继块（地址序）：252/252**；其中 250 个恰为下一 net-op init 块，
  另 2 个是每个 pass 最后一个 GF op → 该 pass 的 lane15 收集器块（phase1 0x1035c13dc、
  phase2 0x1035c72bc），符合布局。
- `b` 统计：252 条回边全部落在对应 GF op 块内（8 轮 bit-serial 循环），1 条前向 b
  （0x1035c1548→0x1035c154c），0 条其它后向控制流 ⇒ **地址序 = 执行序**。
- 0x114F0EC40 flag 字节：device 上 flag=1 走主流程（0x5d 入口块 0x1035BA00C）；
  flag=0 走 795 空返回块 0x1035BA52C（不进 GF 区）。静态重排按 flag=1 主路径。

### 4.5 依赖闭包与 computed 注入

- 3 个 computed 注入：`X26[0xff8] ← [sp+0xcd0]`（0x1035bb2b0）、
  `X26[0xfe0] ← [sp+0xcc0]`（0x1035bb404）、`X26[0x500] ← bl 0x1035b96f8`（0x1035c1590，
  入参取自 sp+0xcd8/0xce8/0xce0/cd0，并写 sp+0x24d0/0x24d8）。
- 依赖分析：16 个 lane 收集器的传递闭包与上述 3 个节点**无交集**
  （`computed injections reaching the lane collectors: []`，两 pass 相同）。结论：
  **它们不参与 sig/nsig 前 16B 的 lane 数学；静态用途未解**（推测为把环境/反篡改派生值
  混入白盒网络作 decoy 或供其它输出使用），数据侧 incons=0 亦独立佐证。

### 4.6 ROOT_KEY 派生链（0x1035b9c9c，复算 MATCH）

`ROOT_KEY` 在 `discover.954.bin` 中无明文 32B/半段/hex/反转，由 `0x1035b9c9c`（sign-core
0x1035ba258 `bl 0x1035b9c9c`，出参 x0=sp+0x2578 即 S1 key）从 5 张静态表派生：

| 表 | VA | 值（hex） |
|---|---|---|
| tab930 | 0x1156b930 | `f32a916c07be4dd819a1537ec234e7508b1d629c05b64fd02ba95873c63ee154` |
| tab96f | 0x1156b950..96f（从 0x96f 反向读） | `1ac73d805e29f446b16f08d3259a710ce842b5167a0f93682ec155a439fd07d2` |
| tab970 | 0x1156b970 | `9e04b75c2d83106acf219438ed570b7248f13a9b650ed427b841962c7f05ea13` |
| tab990 | 0x1156b990 | `3355880fa2c1de17496b9024577cb2d81e30446a8da7cbef1022394b5d6e7f81` |
| tab9b0 | 0x1156b9b0 | `091603121b0c1f060f0019081302170a1d04150e051a0b1c07180d1e01101114` |

三段算法（`binary_analysis/lane954/t_prepkey.py`，逐字节复算）：

1. `buf28[i] = ((tab930[i] ^ tab96f[0x1f-i]) + tab970[(i*7+0xb)&0x1f]) & 0xff ^ tab990[i]`（i<32）
2. `buf8[i] = buf28[tab9b0[i]]`
3. 32 轮混合：`w13 = buf8[i] ^ ((i+0xd+(i<<4)) & 0xff)`；`w9 = (w13 + (w9 & 0xff))`（初值 0xa5）；
   `w13 = i + w9`；`w15 = w13 & 0xff`；`w16 = (i&0xff)*0x25`；
   `w17 = ((i - (w16>>8)) >> 1) & 0x7f`；`w16 = w17 + (w16>>8)`；`w16 = i + (w16>>2)`；
   `w17 = w16 + 1`；`w16 = 7 & ~w16`；`w13 <<= (w16&31)`；`w15 >>= (w17&7)`；
   `idx = (i+0xd) & 0x1f`；`buf8[idx] = ((w15|w13) ^ buf8[idx]) & 0xff`

输出 32B 逐字节 == `ROOT_KEY = 029e212aad7ba2892807b2ef9d878ecf5303aeabee4da2664ef8a05a0a48c60f`。
→ ROOT_KEY 的谱系闭合为「静态常量 + 提取处 0x1035b9c9c + 上述变换」。

### 4.7 引擎函数身份修正

| VA | 实际身份 | 依据 |
|---|---|---|
| 0x103606c3c / 0x103606c64 / 0x10360764c | SHA-256 init / update / final | 标准 IV（0x1156ba680）与 K256（0x1156ba6e0）；`ror 6/11/25`、`ror 2/13/22`、Ch/Maj；ctx={len u64, h[8], buf[64]} |
| 0x103606d3c | SHA-256 block transform | 大端装载 W[0..15]、64 轮展开 |
| 0x103607844 | X25519（Curve25519） | 51-bit limbs、clamp（set bit254/clear255）、2^255-19、exp 254 |

SHA-256 站点：`sha256(body)` @0x1035ba0c4（ctx=x29-0xf8，out=sp+0x25a8）→ hex32 @0x1035ba148；
`sha256(P1)` @0x1035c1840/0x1035c1998/0x1035c19a8（out=sp+0x25a8，供 pass2 bankB 与 sig 尾段）。

## 5. 验证矩阵

| 组 | 语料 | 样本 | sig lane16 | nsig lane16 | sig full64 | nsig full64 |
|---|---|---|---|---|---|---|
| G1 历史拟合集 | `oracle/sign_corpus.jsonl`（sha256 15ff23c1…） | 1636 | 1636/1636 | 1636/1636 | 1636/1636 | 1636/1636 |
| G2 留出划分（偶数拟合→奇数测试） | G1 | 818 | 818/818 | 818/818 | 818/818 | 818/818 |
| G3 A 窗独立留出 | `oracle/sign_corpus_20261108_new.jsonl` A 窗 89 条（342,286B sha256 `d4ea6caf…`；capture `xhs954_oracle_d_A_20261108_1354.jsonl`，真零态+登录态） | 89 | 89/89 | 89/89 | 89/89 | 89/89 |
| G4 F 窗独立留出（新 launch / 新 k•s•u） | `oracle/sign_corpus_20261108_new_F.jsonl` 105 条（609,366B sha256 `90e33336…`；capture `xhs954_oracle_f_20261108_1414.jsonl` 9,072,376B，冷启动+登录态，全部带 mua.u） | 105 | 105/105 | 105/105 | 105/105 | 105/105 |
| G5 合并留出 A+F | `oracle/sign_corpus_20261108_new.jsonl` 194 条（951,652B sha256 `9810633c…`；194/194 tail 由 Lead 侧独立复算命中） | 194 | 194/194 | 194/194 | 194/194 | 194/194 |
| G6 指令级静态互证 | `discover.954.bin` | — | 两 pass 16/16 收集器 byte-exact；252/252 dispatch；f(0) 静态==拟合 | 同左 | 同左 | 同左 |

- 排除规则：url ≥1200 字符的抓包截断样本（hook 截断）不参与对拍，
  `oracle/sign_corpus_truncated.jsonl` 共 38 条（历史集）；G3 的 1 条截断、G4 的 0 条由 Lead 侧排除。
- G1/G3/G4/G5 均按 capture 分组统计，全部 100%（43 组历史 capture + `xhs954_oracle_d_A_20261108_1354`
  + `xhs954_oracle_f_20261108_1414`）。
- G3/G4/G5 是**新 launch**（A 窗真零态+登录、F 窗冷启动+登录，F 窗 k=570b8eaf…、salt=15b4dfe5…、
  u=00000000309b… 等会话材料全新），与 G1/G2 拟合集完全独立。
- 复算命令：`python scripts/lane/verify_lane.py [--corpus <path>]` → 输出 `RESULT: PASS`。

## 6. 旧假设作废说明

| 旧假设 | 状态 | 原因 |
|---|---|---|
| 「lane 同时吃 bankA+bankB 两材料」 | **作废** | 联合拟合中另一 bank 系数全 0；分离实验显示 sig 只依赖 sha256(P1)[:16]、nsig 只依赖 S5[:16]，各自 rank129/incons0 |
| 「GF 网络按线性地址序仿真即得 lane」 | **作废** | 早期 `t_emu.py` 直接按 x26 偏移顺序执行 383 op，bank 语义/注入时点不对，输出无稳定对应；正确做法是按 dispatch 真实执行序（本文 §4.4）重排并对符号形式求仿射矩阵 |
| 「0x103606c3c 等四函数是白盒引擎」 | **作废** | 实为 SHA-256(init/update/final) + X25519(load)，与 9.45 同代码；lane 白盒在 sign-core 内联块（§4.7） |
| 「P2 时间戳用抓包 ms」 | **作废** | 用抓包 ms 时 nsig tail 0/1636；用 mua.m 时 1636/1636 |
| 「9.45 引擎可移植」 | **作废** | 9.54 网络常量/节点偏移与 9.45 不同；本实现全部按 9.54 重新提取 |

## 7. 未解与边界

1. **3 个 computed 注入（0xff8/0xfe0/0x500）的真实用途未解**；仅证明不参与 lane 数学
   （依赖闭包 + incons=0 双证）。可能为环境/反篡改值混入网络作 decoy 或供其它输出。
2. **f 的物理语义**：本文把 f 作为「从二进制提取的确定性 GF(2) 仿射映射」交付；其白盒密钥
   结构（等价密钥表/多项式分解）未进一步展开——不影响纯算正确性。
3. **每 pass 第 17 个三源 store**（0x1035bc5a8 / 0x1035c2470）写入 B0+12 后被 lane12 覆盖；
   其是否为残留 staging 未定性（不影响 lane 结果）。
4. **flag 分支**：0x114F0EC40==0 时整段 GF 区不执行（795 空返回）；本实现只覆盖 device
   实测的 flag=1 主流程。
5. **S4/tk 链**（0x1035baadc + take16 0x1035baaf0）不在 lane 依赖链；用途未在本文展开。
6. **s1（x-mini-s1）** 不在本文件范围（Lead 侧 xvm/devirt 负责，另一路独立报告）。
7. ROOT_KEY 派生链只验证到「函数输出 == 常量」；业务上 ROOT_KEY 的更新策略（版本升级是否
   换表）未验证。

## 8. 复现与文件清单

| 文件 | 作用 |
|---|---|
| `pure/lane16.py` | 纯算实现（f 矩阵 + P1/P2/ek/nk/S5 组装），sha256 `b1168910…` |
| `scripts/lane/verify_lane.py` | 语料逐字节对拍（`--corpus` 可换新样本），sha256 `50a35078…` |
| `binary_analysis/lane954/gen_lane_matrix.py` | 数据侧拟合 + 交叉验证 + 写 `lane_matrix_9_54.json` |
| `binary_analysis/lane954/lane_matrix_9_54.json` | f 矩阵（hex 行）+ 验证计数，sha256 `e75d3201…` |
| `binary_analysis/lane954/extract_net.py` | 从 `dis_core_full.txt` 提取 383 op → `net_ops_9_54.json` |
| `binary_analysis/lane954/t_symb3.py` | 符号执行两 pass 网络 → 16×129B 静态矩阵 + `lane_static_proof_9_54.txt` |
| `binary_analysis/lane954/t_order_check.py` | dispatch 解码/执行序校验 → `lane_static_order_9_54.txt` |
| `binary_analysis/lane954/t_prepkey.py` | ROOT_KEY 派生函数复算（MATCH） |
| `binary_analysis/lane954/emit_pure.py` | 从矩阵 JSON 生成 `pure/lane16.py`（UTF-8） |
| `binary_analysis/lane954/dis_core_full.txt` | sign-core 0x1035b9f8c–0x1035c9200 全量反汇编（15517 insns） |

复现步骤（项目 venv）：

```bat
cd projects\xiaohongshu_9_54
..\..\.venv\Scripts\python.exe scripts\lane\verify_lane.py
..\..\.venv\Scripts\python.exe scripts\lane\verify_lane.py --corpus oracle\sign_corpus_20261108_new.jsonl
```

（`gen_lane_matrix.py` 仅用于重算/复核 f；交付纯算不需要语料。）

## 9. 变更历史

- 2026-11-08：首版。数据闭合（1636/1636 + 818/818 + 89/89）+ 指令级静态互证
  （252/252 dispatch、两 pass 16/16 收集器、f(0) 双向一致、ROOT_KEY 派生复算 MATCH）。
- 2026-11-08（第二批新样本）：G4 F 窗 105/105、G5 合并 194/194（sig/nsig lane16 + full64 + tail16
  全字段）；补 GF 站点计数对账段（本工作 252 站点/252 独立基本块 vs devirt954 251 块，差 1 站点，
  待其 CSV 按 VA 定案）；验证矩阵扩为 6 组。
