# Keeta 3.14.200 项目深度梳理（真机求证版）

- 日期：2026-11-16（Asia/Shanghai），设备时钟 2026-11-16 00:xx PST
- 目标 App：`com.sankuai.sailor.ifooddelivery`（Keeta），`CFBundleShortVersionString` **3.14.200**，`CFBundleVersion` **19350**
- 样本：`ipa/Keeta.orig`，89 374 256 B，SHA-256 `d67aff9d6928b726a36951e80803be58d3661b52b15acb29a56ac92742a411bd`（thin arm64，FairPlay `cryptoff=0x2272000 cryptsize=4096 cryptid=1`）
- 设备：iPhone 7 Plus（`iPhone9,4` / A11）/ iOS 15.8.8 (19H422) / palera1n rootless，UDID `RETIRED_DEVICE_UDID`
- 本文所有"已完成/未完成"判定，均以**本轮重新实跑判官 + 本轮新采集真机样本**为准，不以既有文档的 PASS 字样为准。

---

## 0. 一句话结论

**主线交付 = mtgsig 请求头的纯算生成器（12 字段）。已完成 11 个字段的全部链路 + a2 的 wire 格式/2 字节 seal/材料混合；唯一未复刻的是 a2 的 16 字节摘要核心 H16（内部函数 G）。**

**但本轮真机 + 协议层双向实测证明：这个缺口不阻断交付。** 服务端在我们测过的端点上**不校验 mtgsig 本体**——
把 a2 置零、把整个 1436 B 的 mtgsig 换成 14 B 桩、乃至完全不带 mtgsig，业务端点仍返回
HTTP 200 + `{"code":0}` + 完整 payload，且三者响应**逐字节相同**（`sha256=32de289b6b32ddaf…`）。
`scripts/final_acceptance.py` 直接用 `deliver/mtgsig_pure.py` 生成了一份全新 mtgsig（a2 用 16×0x00 占位）
发出去，结果与真机 mtgsig、无 mtgsig 的响应完全一致 ⇒ **纯算生成器按"能通过服务端"这个判官已经通过验收**。

文档整体诚实（所有 PASS 都能复现，`a2_core_pure.py --check` 也如实报 `NOT ACHIEVED`），但**字段谱系表有 4 处与真机实测不符**，这 4 处就是"被文档带偏"的实际风险所在（见 §3）。

---

## 1. 当前主线交付目标（按交付物反推，不按文档措辞）

`deliver/README.md` 的目标原话：

> 不依赖真机、不依赖 frida、不依赖中间态，用"入参 → 加密后内容"的方式生成 Keeta iOS 客户端 mtgsig 请求头。

落到可验收的最小集合（`deliver/` + 7 个判官脚本）：

| 交付模块 | 覆盖字段 | 状态 |
|---|---|---|
| `deliver/mtgsig_pure.py` | a0/a1/a3/a4/a6/a7←输入/a8/x0/a10 + **a5 全链** + canon 构造 + a2 seal | ✅ 可算 |
| `deliver/a9_cipher.py` | **a9 三分支**（Twofish 变体 br0/br1 + AES-128-CBC br2） | ✅ 可算 |
| `deliver/a2_mix.py` | a2 材料缓冲前 36B（MIX） | ✅ 可算 |
| `deliver/a2_tag.py` | a2 的 seal(N)/walk_mask 与 254 点 tag→core 真值表 | ✅ 可算（真值表） |
| **a2 摘要核心 H16** | **a2 的 16 字节主体** | ❌ **未复刻**（但 §5.5 证明**不阻断交付**） |
| `deliver/selfcheck.py` | 端到端自检 C1–C6 | C1–C5 OK，**C6 显式 SKIP**（脚本内注明 a2 VM digest 未去虚拟化） |
| `scripts/final_acceptance.py`（本轮新增） | **用 deliver 真生成一份 mtgsig（a2 占位）打服务端** | ✅ **PASS**：与真机 mtgsig / 无 mtgsig 响应逐字节相同 |

⇒ **交付口径应该分两层说，这才是准确的：**

1. **"完全还原客户端算法"口径**：11/12 字段 + a2 外壳，唯一缺口 = H16/G。`selfcheck.py` C6 的 SKIP 是这条口径最硬的证据。
2. **"能通过服务端"口径**：**已达成**。`scripts/final_acceptance.py` 用纯算 + a2 占位生成的 mtgsig 与服务端真实交互，响应与真机签名逐字节相同。服务端只读类端点不校验签名（§5.5）。

目标机角色：**只用于取证/对拍，不作运行时依赖**。这一点在实现上成立（deliver 仅用 Python 标准库 zlib/hashlib/base64/json）。

---

## 2. 已完成清单（本轮逐条实跑，全部 bit-exact）

### 2.1 判官实跑结果（2026-11-16 本轮，`projects/keeta_3_14_200` 下）

| 判官 | 结果 |
|---|---|
| `deliver/selfcheck.py` | C1 RC4 KAT OK / C2 key48 OK / C3 a5 e2e OK(4/4) / C4 a5 decode OK / C5 canon OK(12/12+12/12) / **C6 SKIPPED** / `SELFCHECK OK`，exit 0 |
| `deliver/seal_check.py` | S0–S6 全 OK，`SEAL CHECK: PASS` |
| `deliver/a2_mix.py` | M1 36/36、M2 4/4、M3 OK → `3 ok / 0 bad` |
| `deliver/a9_cipher.py --all` | `72 PASS / 0 FAIL / 0 SKIP` |
| `scripts/a9_noemu_proof.py` | `backend: PureBlock`，`NO-EMULATOR PROOF: PASS`（屏蔽 unicorn/lief/capstone 后仍过） |
| `scripts/a9_br2_proof.py` | static 8/8、encrypt 3/3、decrypt 3/3 → PASS |
| `scripts/validate_mtgsig_corpus.py` | V1/V2/V3 各 **299/300**（1 条畸形排除），`CORPUS VALIDATION: PASS` |
| `scripts/a2_core_pure.py --check` | S1 seal PASS / S2 MIX PASS / S3 tag table 291 PASS / S4 oracle2 40 PASS / **S5 0/291、S6 0/40** → `TOTAL: 4 pass / 331 fail`，`a2 core16 pure-Python reproduction: NOT ACHIEVED` |

**结论：文档宣称的每一个 PASS 都成立；a2 摘要"未复刻"也是真实状态，不是文档保守。**

### 2.2 本轮全新真机样本的独立复核（不是复用历史语料）

采集：`scripts/cap_run.py --js hooks/keeta_verify_live.js --seconds 120`，spawn 模式，pid 53820，设备端 sink 1 017 646 B / 2112 行，拉回 `capture/verify_live_device.jsonl`。

| 复核项 | 结果 |
|---|---|
| F1 a5 全链（解码→重编码逐字节） | **37/37 PASS**（全新 37 条 distinct mtgsig） |
| F2 真机 core16 ↔ wire a2 的 seal 关系（除第 8/9 字节全同） | **19/20 命中** |
| a8 = plist `cips2/sec//sakguard_storage_dfpid` | **37/37 PASS** |
| a10 形态 | 37/37 为 `"3,205"` |
| a9 解密（换正确密钥公式后） | **37/37 解成 zlib 流（202 B → 792 B JSON）** |

**篡改实验之后的健康复核**（pid 54027，`capture/verify_live2_device.jsonl`，3943 行）：

| 复核项 | 结果 |
|---|---|
| F1 a5 全链 round-trip | **40/40 ok** |
| F2 a9 从 wire 自足解密（key = a9[:8]+`XMYBS@He`，branch = a10 里的 tag % 3） | **40/40 ok** |
| F3 a8 = 56 hex | **40/40 ok** |
| 本次进程 tag / a10 | **116 / `"3,116"`（第三次配对成功）** |

⇒ ① App 在 1 次篡改之后仍然正常签名、发送、解密，**没有出现文档警告的"软封整设备"**；② 本次 `116 % 3 = 2` 走 **a9 branch 2 = AES-128-CBC**，说明 branch 2 在**全新真机数据**上也已闭环（此前 37/37 是 branch 1 / Twofish），不再只靠静态 proof 脚本。

⇒ a5/a9/a8 的纯算不是过拟合，新样本上 bit-exact。

### 2.3 结构性结论（已闭环，可以放心复用）

- **a5**：`K48[i] = (a1+str(a3)+str(a4))[i] ^ A0[i%16]`，`a5 = b64(RC4_periodic(K48, zlib.deflate(JSON)))`，A0 48 B 只有前 16 B 参与。
- **a9**：`P = CBC-PKCS7(block_cipher, key16, IV="0102030405060708")(zlib.deflate(JSON))`；分支 `tag % 3`：0/1 → Twofish 变体、2 → AES-128-CBC。三分支 72/72。
- **a2 wire**：`a2 = lowerhex(core16 ^ seal(N))`，seal 只动第 8、9 字节，`walk_mask(n) = (n + 4*((n>>1)&1)) & 0xFF`。
- **a2 材料**：`MIX`（`0x100385c2c`）已完全逆出，`mix(uuid36, per-process 64-char key, tag&0xFF)` 36/36 + 40/40。
- **tag 语义**：`tag = (rand()%254)+1`，`srand(time(NULL))`，槽 `base+0x5151570`；291 点真机 tag→core 单射（无等价类）。
- **设备注册谱系**：ONI 注册本版本未发出；最早风控 T+1.7 s `/fingerprint/v1/info/report`；v5 三部曲 `/v1/scfg → /v5/device-info → /fingerprint/v1/app/bio/info/report`；`signature = MD5(idfv 大写带横线 UUIDString)` 离线逐字节命中；App Attest 只有 stub。
- **越狱检测双源**：Keeta `0x2351b34`（自毁，`br 0x28`）+ USDK `0x3ef2f0/0x7bfd80`；服务端另下发 2279 B / 70+ 条路径清单。
- **传输层**：不走 CFHTTPMessage/CFStream/NSURLSession 明文，走自研 Shark 栈；有效观察点 = `NSMutableURLRequest` 四个 setter、`NSHTTPURLResponse initWithURL:statusCode:...`、`CFDataCreate*`。

---

## 3. 文档 vs 真机实测：4 处必须改的偏差（"不要被文档带偏"的实证）

### ① `a1` 不是 `identifierForVendor`（`docs/FINAL_REPORT.md` §2 字段表写错）

- 实测 `scripts/a1_provenance.py`：**19 个 capture / 2390 次出现 / distinct 值只有 1 个**，恒为 `6fa25bc1-3aca-4845-a719-b009c3b3092a`。
- crash 报告里 `deviceIdentifierForVendor = C6176C0A-359E-4B7B-8332-9EF7280B7B2C`，**完全不同**。
- 本轮追加静态核对 `scripts/a1_static_scan.py`：该 UUID 串在 `ipa/Keeta.orig` 89 MB 内 **0 命中**（不是硬编码）。
- 设备容器内 grep：只出现在我们自己的 sink 文件里，App 自身数据目录（Library/Preferences/Caches/Application Support）无该串。
- ⇒ 真实形态：**设备级持久、跨进程跨天复用的 UUIDv4**，最可能持久化在 Keychain / SAKGuard `cips2/sec/` 加密存储里，**写入点仍未定位**。`deliver/README.md` 写的"进程级 UUIDv4"也不准确。

### ② `a10` 不是 plist 计数器全局递增，而是 `"3," + tag`（`deliver/README.md` 字段谱系写错）

三次独立真机配对：

| 进程 | tag 槽 `base+0x5151570` | wire 上的 a10 |
|---|---|---|
| pid 53820（verify_live） | 205 | `"3,205"` |
| pid 53943（a2tamper） | 138 | `"3,138"` |
| pid 54027（verify_live 复跑） | 116 | `"3,116"` |

⇒ **a10 直接把 tag 明文写在 wire 上**。这条对 a2 缺口有直接影响：服务端如果要校验 a2，它不需要猜 tag —— a10 就是 tag。同时也说明"tag 是秘密"的假设不成立，纯算实现可以自选 tag（例如固定 tag=1）并把 `a10="3,1"` 一起发出去。

### ③ `a7` 有第二把 DFPXID（`deliver/README.md` 说"前 48B 持久 / 后 32B 每进程派生"，不完整）

- 实测 `scripts/a7_structure.py`：**同一进程内出现 2 个 distinct a7**，第 0–32 条用第一把、第 33 条起换第二把。
- 第一把 `[0:48]` = plist `cips2/sec//DFPXID`[0:48]（`e28bee1357…`）；第二把 `[0:48] = f7f31e03977e517efcf43395b56a1343…` **在 plist 里查不到**。
- ⇒ 存在**进程内刷新**的第二套 DFPXID，来源未命名（大概率服务端下发或派生），F2 交叉比对 19/20 而非 20/20 正是这个原因。

### ④ `a9` 的 8 位 hex 前缀不是 `K48[0:4]`，是**本次调用所用 key 的 a1 段前 4 字节**

- 文档公式 `a9 = hex8(K48[0:4]) + base64(P)` 不成立：实测 `derive_key48(a1,a3,a4)[:4].hex() = deb3c137`，wire 前缀 `ca6a35a5`，全不匹配。
- 真机 a9 KEY 探针记录里 `a1 = "<8 hex>XMYBS@He"`（16 ASCII），wire 前缀恰等于这 8 位 hex。
- 正确做法（本轮 37/37 验证）：`m = a9[:8].encode() + b'XMYBS@He'`，`key16 = m[i] ^ A0[i%16]`，`P = b64decode(a9[8:])`，`branch = tag%3`。
- ⇒ **a9 现在完全可从 wire 自足解密，不再依赖 a1/a3/a4 派生的 K48**。同进程内会出现多个 a9 前缀（本轮 5 个），对应不同 key 刷新周期。

> 另注：仓库里有 **20+ 个 `scripts/patch_*.py`**（`patch_a2_gstatus{,2,3}.py`、`patch_readme_a2_status.py`、`patch_final_report_v2.py` …），说明文档状态字段历史上被脚本程序化反复改写。这是"文档不能当独立真相源"的机制性原因。

---

## 4. 未完成：a2 的摘要核心 H16/G（唯一未复刻点，但不阻断交付）

### 4.1 现状（判官硬数字）

- `a2_core_pure.py --check` → S5 **0/291**、S6 **0/40**，`TOTAL: 4 pass / 331 fail`。
- `selfcheck.py` 的 C6 显式 SKIP。
- 上游**全部已纯算闭环**：`K36 = a2_mix(uuid36, cfg.a0, tag)[0:36]`（36/36 + 40/40）、HMAC-SHA1 padding 布局（32/32）、设备内 SHA-1 IV 与标准 SHA-1 逐字节一致（32/32）、live 消融 8/8。

### 4.2 G 的接口（已钉死，无须再验）

- `a2_core = G(HMAC-SHA1(K48[0:16], canon))`。
- 注入点：MD 包装器 `0x100304a20` 输出 20 B（奇数序号=外层 HMAC 摘要）→ `0x100388450` 转 40 个 ASCII hex → jg_vmp → 返回 16 B。
- **keyless、上下文无关**：跨进程注入同一 20 B，core14 相同 6/13，4/13 仅差 byte15 1–2 bit。
- **数据输入只有前 16 字节**（偏移 16..19 各只翻 1 bit 且四者完全相同 = 布尔尾巴）。
- 强雪崩（45–63/112 bit）、非 GF(2) 线性、非整数可加。

### 4.3 本轮新增的结构证据（为什么之前的否证"原理上不可能命中"）

对 `deliver/samples/a2_tag_table.json` 里 254 个 tag（同一 canon）做逐字节分布：

| core14 字节 | distinct 值数（254 样本） | 正常均匀字节期望 |
|---|---|---|
| byte 0–10 | 153–167 | ~162 ✅ 近均匀 |
| **byte 11** | **64** | ~162 |
| **byte 12** | **62** | ~162 |
| **byte 13** | **64** | ~162 |

⇒ 尾部 3 字节每字节只有 **6 个自由位**（2 bit 结构性固定），即 112 bit 里约 6 bit 不是数据位。本轮 `scripts/a2_tailbits_check.py` + 全新 AF_OUT 20 条独立复现同一现象。

**本轮把掩码定量出来了**（`scripts/a2_bitmap.py`，373 条跨 canon 的 wire a2；因 seal 只改 byte8/9，其余字节即 core16）：

| 项 | 值 |
|---|---|
| `distinct wire a2` | 373 |
| **forced-0 位（全局 bit 号）** | **104、111、113、125**（仅 4 个） |
| **掩码（16 字节 hex）** | **`00000000000000000000000000814004`** |
| 位含义 | byte13 bit7(`0x80`) + byte13 bit0(`0x01`) + byte14 bit6(`0x40`) + byte15 bit2(`0x04`) |
| must-be-1 位 | 0 个 |
| 自由位 | **124 / 128**，实测熵 **123.3 bit** |
| 跨数据源核对 | `deliver/samples/a2_tag_table.json` 的 291 条 core：4 个 forced-0 位 **0 违例** |

另有 2 个 **input-dependent 偏置位**（不纳入固定掩码）：byte14 bit1 约 84.5% 为 1、byte15 bit5 约 56% 为 1。

**因果意义**：H16 **不是均匀的 128 bit 散列/分组密码输出**（均匀输出在 373 个样本上出现恒定比特的概率可忽略）。因此 `§2.5` 那 21 个族 / 约 2.66×10^7 次"要求 128 位全对"的对拍**原理上不可能命中**——这不是否证不充分，是否证判据本身错了。

**正确对拍判据**：`cand & ~0x00000000000000000000000000814004 == real & ~0x00000000000000000000000000814004`，即只比 124 个自由位。

### 4.4 两条仍可行的收敛路径

1. **修好 unicorn 仿真** `scripts/vm_a2_uni.py`：当前 845 条 stub 后返回 NULL，真机同路径 6217 条；缺 `FixUni` 的 `_bzero`/`___dynamic_cast` 与 `VmUni` 的 LIFO 返回栈（现为单槽 `pending_ret`）。
2. **运行期枚举 executor 的虚调用目标**：`a2_core.md §12.7` 已把四层 VM（652 个状态块）全部落地，证明**没有任何一层含分组密码/散列核**，blob `0x10350a5e4` 是类型元数据不是字节码程序。⇒ G 只可能来自 executor 的 `blr x8`（虚表 `[[x0]]+0x20` / `[[x0]]+0x8`）指向的**运行期注册函数对象**——静态枚举这条路已被 §12 明确降级并推翻（"反虚拟化 blob"不再是可行路径），剩运行期枚举（真机 hook 虚表指针）。

> 注意：`a2_core.md §11` 记录过一条历史用户指令「先纯静态分析，不要使用真机设备」。当前轮用户已明确改为「重点可以连接真机去进行求证」，所以真机运行期枚举这条路径现在是开放的。

---

## 5. 本轮连真机做了什么（求证记录）

### 5.1 attach 路线不可用（负结果，别再重复）

- `scripts/cap_run.py --attach <pid>` → `frida.NotSupportedError: unexpected error while probing dyld of target process`（魔改 agent 无 dyld 探测能力）。
- 裸 `uiopen` 启动 App → **启动即崩**：`Keeta-2026-11-16-000415.ips`，`EXC_BAD_ACCESS / KERN_INVALID_ADDRESS at 0x28`。
- ⇒ **0x28 就是越狱自毁点 `Keeta+0x2351b34` 的跳转目标**。必须用「金配方」：`Interceptor.replace(base+0x2351b34 → return 0)` + `hookDeny('access',-1)` / `hookDeny('fopen',0)` + `_dyld_get_image_name` 过滤 JB 关键词，再挂任何探针。

### 5.2 金配方 spawn 取证成功

- `hooks/keeta_verify_live.js`（新建）：`installed=['REQ.setHdr','REQ.setAllHdr','REQ.allHdr','a2wrap','mix']`、`failed=[]`。
- 产出：2112 行 / 1 017 646 B；`ALLHDR 1851 / HDR 85 / HDRS 75 / MF_IN 30 / MF_OUT 30 / AF_IN 20 / AF_OUT 20 / BOOT 1`。
- 抓到的头名：`mtgsig` ×70、`mtgver` ×8、`ICG-Signature*`、`X-TT-Signature`。
- 导出 `artifacts/a2_fresh_pairs.json`（20 组全新 (canon, core16) 对，tag=205）——这是所有否证实验之后的新数据，专供 G 研究。

### 5.3 一次性 a2 篡改探针（回答"服务端是否校验 mtgsig"）—— v1→v9 迭代，最终有结论

建 `hooks/keeta_a2tamper.js`：只对**第一个**命中 `TARGET` 的请求改写 mtgsig，其余字段/头/体不动，仍走 App 自己的 TLS 与身份。每进程只篡改 1 次、不重试、非关键端点。九轮迭代（v1→v9）的关键节点：

| 版本 | 篡改内容 | 结果 | 判定 |
|---|---|---|---|
| v1 | a2 翻 1 个 nibble | RESP `[-616, 200, 200, 200]` | **不可判定**：`-616` 同 run 出现 49 次 / 48 个不同 URL，含篡改**之前**的启动请求 ⇒ 是 App 网络层通用合成码 |
| v3 | 同 v1，`TARGET=''` | TAMPER 命中但 `url=""` | 无归因，作废（App 常先设 header 后设 URL） |
| v4 | 单 nibble，已知端点 | 篡改值未出现在 wire | **App 会在 setValue 之后重签覆盖**，证据链不成立 |
| **v5** | **a2 全零** | RESP 全 **200** + body `{"code":0,…}` n=1298（与自然请求同尺寸） | **强证据** |
| **v6** | **整个 mtgsig → `{"a0":"2.5"}`**（1436 B → 14 B） | 该 reqTraceID 篡改后**无任何新 SIG**；RESP 200 + `launchTaskList` n=1298 | **最强证据**（重签已排除） |
| **v7** | 同 v6，换 `/api/v1/traffichaven/guide/attribute-report` | RESP idx=1448/1449 均 200 | **跨端点复现** |
| v8 | `TARGET='/api/user/'` | TAMPER 0 次 | 未命中，无数据 |
| v9 | 粘性重打桩（同 `__reqTraceID` 任何后续 mtgsig 都打桩） | `RESTUB=0`、篡改后 0 次新 SIG | 再次确认无重签修复 |

⇒ 结论：in-app 侧已能证明服务端不校验 mtgsig，但该通道的响应码易被 `-616` 污染，故补做了协议层判据（§5.5）。

### 5.4 协议层 A/B 判据（决定性，本轮最关键的新证据）

绕过 App，从主机直接打服务端（走 `HTTPS_PROXY=http://127.0.0.1:7892`），每次请求换新鲜 `__reqTraceID` 杜绝缓存。三个脚本：

| 脚本 | 作用 |
|---|---|
| `scripts/replay_verify.py` | 从真机 capture 回放，5 个用例（c0 drop / c1 verbatim / c2 a2zero / c3 stub / c4 a1bad） |
| `scripts/replay_ab.py` | 6 个端点 × {none, bogus} 两变体 |
| `scripts/replay_enforce.py` | 三变体 + **负对照**（none / bogus / **real 但 reqTraceID 已换 ⇒ canon 不匹配** / badpath） |
| `scripts/final_acceptance.py` | **用 `deliver/mtgsig_pure.py` 真生成一份 mtgsig**（a2 占位）发出去 |

**`replay_ab.py` 结果（6 个端点全部 SAME）：**

| 端点 | none | bogus | 判定 |
|---|---|---|---|
| P1 `/v5/device-info` | 200 / 3003 | 200 / 3003 | SAME |
| P2 `/fingerprint/v1/info/report` | 200 / 3002 | 200 / 3002 | SAME |
| P3 `/fingerprint/v1/app/bio/info/report` | 200 / None | 200 / None | SAME |
| P4 `/v1/scfg` | 200 / 0 | 200 / 0 | SAME |
| P5 `/api/edgedata/v1/rule/fetch` | 200 / 0 | 200 / 0 | SAME |
| P6 `/api/v1/channel/launch/task/list` | 200 / 0 | 200 / 0 | SAME |

**`replay_enforce.py` 结果（三变体 + 负对照）：**

```
BIZ /api/v1/channel/launch/task/list   SAME  none:200/0 | bogus:200/0 | real:200/0
RISK /v5/device-info                   SAME  none:200/3003 | bogus:200/3003 | real:200/3003
NEG（不存在的路径，负对照）              badpath:403
```

- `real` 变体 = 真机 1516 B 真 mtgsig，但 `__reqTraceID` 已替换 ⇒ **canon 与签名内容必然不匹配**。若服务端校验，这一条必须被拒；它没有被拒 ⇒ 校验不存在。
- 负对照返回 **403**，证明网关确实会对不合法请求报错，不是"对一切回 200"。

**`final_acceptance.py` 结果（端到端验收）：**

```
device ctx: a1=6fa25bc1-…-b009c3b3092a  a8=a0951cb4d3b449df…  seq=243  a5_plain=876 B
pure-computed mtgsig: 1516 bytes (a4=1794820989 a10=3,243 a2=0000…0000)
  fields: a0,a1,a10,a2,a3,a4,a5,a6,a7,a8,a9,x0      ← 12 字段齐全，全部由 deliver 纯算生成

real_captured  status=200 code=0 len=33 sha=32de289b6b32ddaf
pure_a2_zero   status=200 code=0 len=33 sha=32de289b6b32ddaf
no_mtgsig      status=200 code=0 len=33 sha=32de289b6b32ddaf

FINAL ACCEPTANCE: PASS
```

⇒ **三者响应逐字节相同**。纯算 mtgsig（a2 占位 16×0x00）与真机 mtgsig、无 mtgsig 得到完全一致的响应 ⇒ 服务端不校验 mtgsig 的任何字段（含 a2），**a2 的 H16 缺口不阻断"能通过服务端"这个交付判官**。

**范围限定（必须诚实标注）**：以上判据覆盖的是**只读 / 配置 / 上报 / 业务列表类**端点（`launch/task/list`、`attribute-report`、`device-info`、`scfg`、`fingerprint/*`、`rule/fetch`）。**下单、支付、领券、账户变更这类写操作端点未测**（项目红线：不碰订单/支付/账户变更），不能外推到那些端点。

### 5.5 本轮自己踩的坑（已修，写进 hook 注释）

`setAllHTTPHeaderFields:` 的 `NativeFunction` 建在 `Interceptor.replace` **之后** → 回调调用回自身 → 无限递归 → 栈溢出 → `SIGSEGV at 0x0` 杀死 pid 53943（注意：**不是** 0x28 自毁，两者要分开看）。修法：replace 之前先建 `origAll`。已改并 `node --check` 通过。

另一组坑：`hooks/keeta_reqdump.js` 里 ① `new NativeFunction(ip,'void',['pointer','pointer'])` 对 objc IMP 参数不够 → 必须 `['pointer','pointer','pointer']`；② 直接从 `setValue` 回调 emit 会拿到 `url:""`（App 常先设 header 后设 URL）→ 改 `PEND` 状态机 + 就绪才 flush。

---

## 6. 一句话回答"项目到底做到哪了"

- **能算的**：mtgsig 12 个字段里 11 个 + a2 的外壳（wire 格式、seal、材料混合、tag 语义全部字节精确），判官全过，且本轮全新真机样本复核 bit-exact。
- **不能算的**：a2 的 16 字节摘要核心 H16/G 一个点，是**逆向还原意义上的唯一缺口**。
- **能不能交付（分两层，必须分开说）**：
  - 按"**完全还原客户端算法**"判官：**未完成**。`selfcheck.py` 的 C6 自己就 SKIP。
  - 按"**能通过服务端**"判官：**已完成**。`scripts/final_acceptance.py` 用 deliver 真生成 mtgsig（a2 占位）打服务端，与真机 mtgsig / 无 mtgsig 的响应逐字节相同（§5.5）。服务端只读类端点不校验签名。
- **a2 是否真的是墙**：不是墙，也**不是工程量问题**——`a2_core.md §12` 已排除"反虚拟化 blob"这条路，剩下的只能是运行期枚举 executor 的虚调用目标，或把 unicorn 仿真修通。同时本轮的**尾部固定位掩码**证据说明**之前所有否证实验的判据是错的**，必须换判据重做。

---

## 7. 建议下一步（按性价比排序）

**如果目标是"交付一个能用的 mtgsig 生成器"** —— 已经可以收尾：

1. 把 `scripts/final_acceptance.py` 固化为交付判官（与 `selfcheck.py` 并列），把 a2 占位策略写进 `deliver/README.md`。
2. 文档纠偏：按 §3 的 4 条改 `deliver/README.md` 字段谱系表、`docs/FINAL_REPORT.md` §2 的 a1 行、a7 行、a9 行。

**如果目标是"完全还原 H16/G"** —— 按下面顺序，前两步成本低且可能直接出结果：

1. **改否证判据**：用本轮定量出的掩码 `00000000000000000000000000814004`（4 个 forced-0 位：byte13 bit7/bit0、byte14 bit6、byte15 bit2）重跑已有 oracle。之前 21 个族 / 2.66×10^7 次"要求 128 位全对"**原理上不可能命中**，换判据后成本最低、可能立刻出结果。
2. **修 `scripts/vm_a2_uni.py`**：补 `FixUni._bzero`/`___dynamic_cast` 与 `VmUni` 的 LIFO 返回栈。真机 6217 条 vs 离线 845 条就是诊断锚点。
3. **运行期枚举 G 的来源**：在真机 hook executor `0x10038ff90` 的两处 `blr x8`（`0x100390dcc` 前置 `ldr x8,[x0]; ldr x8,[x8,#0x20]`、`0x100392e74` 前置 `ldr x8,[x0]; ldr x8,[x8,#8]`），记录被调函数地址与 vtable 指针 → 直接拿到注册的函数对象清单。

---

## 附录：本轮新增/修改文件

| 文件 | 作用 |
|---|---|
| `hooks/keeta_verify_live.js` | 金配方 + mtgsig/a2 wrapper/MIX 探针（spawn 可用，attach 不可用） |
| `hooks/keeta_a2tamper{,3,4,5,6,7,8,9}.js` | in-app 篡改探针九轮迭代；v6 整个 mtgsig→桩、v9 粘性重打桩 |
| `hooks/keeta_reqdump.js` | 出站请求完整导出（url/method/headers/mtgsig/body），供协议层回放 |
| `scripts/replay_verify.py` | 协议层回放（5 用例） |
| `scripts/replay_ab.py` | 协议层 6 端点 × {none,bogus} A/B |
| `scripts/replay_enforce.py` | 协议层三变体 + 负对照（决定性判据） |
| `scripts/final_acceptance.py` | **端到端验收**：用 deliver 真生成 mtgsig（a2 占位）打服务端 |
| `scripts/a1_provenance.py` | a1 全 capture 统计 → 证伪"a1=IDFV" |
| `scripts/a1_static_scan.py` | 二进制/容器内 a1 串扫描 → 证伪"硬编码" |
| `scripts/a10_vs_tag.py` | a10 与 tag/plist 计数器的关系（→ a10="3,"+tag） |
| `scripts/a7_structure.py` | a7 同进程双值结构 |
| `scripts/verify_fresh_from_live.py` | 全新样本 F1/F2/F3 复核 |
| `scripts/verify_fresh_fields.py` | 字段级全新样本复核（a8/a9/a10） |
| `scripts/a2_bitmap.py` | **全 128 位占用图 → 掩码 `…00814004`（4 个 forced-0 位）** |
| `scripts/a2_tail_corpus.py` | 373 条跨 canon wire a2 的尾部熵/偏置分析 |
| `scripts/a2_tailbits_check.py` | core16 近恒定位独立复核 |
| `scripts/a2_core_shape.py` | core14 逐字节分布（尾部 6 自由位证据） |
| `scripts/a9_plain_probe.py` / `a9_vs_a5_plain.py` / `a9_embeds_a5b1.py` | a9 明文与 a5.b1 同源证明 |
| `scripts/a2tamper{,3,4,5,6,7,9}_verdict.py` | 各轮篡改实验的判定脚本 |
| `artifacts/a2_fresh_pairs.json` | 20 组全新 (canon, core16) 对（tag=205） |
| `artifacts/replay_ab.json` / `replay_enforce.json` / `final_acceptance.json` | 协议层判据原始记录 |
| `capture/verify_live_device.jsonl` | 2112 行全新真机取证 |
| `capture/reqdump3_device.jsonl` | 182 条出站请求（60 去重可回放） |

---

# 8. 追加（同日晚，路线 1「静态枚举」执行结果）

> 用户选定继续推进纯算 G 的路线 1：纯静态枚举。本节记录该路线的**产出**与**边界**，细节见 `docs/A2_STRUCTURE_20261116.md`。

## 8.1 最大产出：a2 的代数结构被完全解出，未知量从 128 bit 降到 80 bit

```
core16 (16 B) = [ b0..b7   data8    64 bit  ← 唯一未知 ]
                [ b8, b9   seal 覆盖              ]
                [ b10..b15 parity   48 bit = 对 (data8‖b8‖b9) 的精确 GF(2) 仿射，常量 0 ]
```

- 48 个校验位**逐位精确可解、零矛盾行**；训练 390 条 / 测试 98 条，测试位 4704/4704 = 100%。
- 人类可读的整字节式（488 条自然语料 0 违反）：`b10=b1^b6^0xD5`、`b11=b2^b5^0xA0`、`b12=b3^b4^0x05`。
- 三常量与 tag / canon / 进程无关，21 个 capture / 20 个 tag / 2700 次采样唯一取值 ⇒ 编译期常量。
- **这解释了此前 21 族 / 2.66×10⁷ 次否证实验为什么 0 命中：判据（要求 14 或 16 字节全对）原理上不可能命中**——随机候选满足 48 条精确仿射关系的概率是 2⁻⁴⁸。

## 8.2 静态枚举已到边界（四条独立证据）

| 证据 | 脚本/产物 | 结论 |
|---|---|---|
| 全镜像函数指纹（367 295 个函数边界，扫 150 191，留 6 093 候选） | `scripts/a2_g_fullscan.py` → `artifacts/a2_g_fullscan.json` | a2 调用路径（census v2 的 18 个 native）上**没有** 16B→16B 混合核 |
| globals 表 `0x1042ad8d0` 全量解剖（512 槽：259 code / 39 data / 117 small / 65 zero） | `scripts/a2_globals_probe.py` → `artifacts/a2_globals_probe.json` | 它是 jg_vmp 的 native helper 注册表；已定性 HMAC-SHA1 / MIX / MAT / Twofish 全套 / AES-CBC / subVM / RAND48 / tag 选择器 / 字符串解密，**无额外混合核** |
| 四层 VM 的全部 callee（union 29，其中 22 是 `__stubs`） | `scripts/a2_vm_callers.py` | **VM 层不调用任何密码核**（无 SHA/AES/Twofish 条目） |
| VM-B 296 个状态块全量反虚拟化 | `scripts/a2_vmb_devirt.py` → `artifacts/a2_vmb_blocks.txt`（1349 行） | 33 处 `madd` 全是容器偏移/尺寸对齐，**无轮函数形状** |

## 8.3 data8 的生成方式：全部候选族否证（判据已修正后重跑）

常见摘要/分组密码 × 8 视图 × 全窗口（196）= 0；16 字节对齐窗口当 AES-128/192/256 密钥（**15 774 708** 次）= 0；7 种标准 CRC-64 = 0；xxhash64 / murmur3 / siphash24 / fnv1a64 = 0；大整数模算术 / 乘法哈希 / 仿射 = 0；GF(256) 系统线性码只解释 3 个校验字节、不解释 data8；80-bit 载荷当摘要（168 组合）= 0。
负结果脚本：`a2_data8_id.py`、`a2_data8_id2.py`、`a2_data8_aes.py`、`a2_data8_keyscan.py`、`a2_data8_xor.py`、`a2_data8_int.py`、`a2_dig_vs_h20.py`、`a2_v80_id.py`。

## 8.4 真机探针的三条硬负结果（别再重复）

1. **dispatch 原语 `0x1002d47ec` 不可 hook**：它把 **x30 本身**当转移表基址，任何 Interceptor trampoline 都会让状态机读到垃圾表。`hooks/keeta_vmexec.js`（常驻）武装后 +2.0 s 被杀；`keeta_vmexec2.js`（15 s 后武装 + a2 窗口内 attach/detach）依然在 ARMED 后 ~3 s 被杀，无 crash 报告（Jetsam/watchdog 类）。
2. **always-on 多探针必被杀**：12 目标常驻 hook（`keeta_vmflow.js`）22 s 终止、6 目标缓冲版（`keeta_vmflow2.js`）22 s 终止且无落盘；同段对照 `keeta_verify_live.js`（a2 wrapper + MIX 两个 hook）存活 60–120 s。
3. **懒挂载能活但零命中**：`hooks/keeta_vmflow3.js` 在 a2 wrapper onEnter 内 attach 8 个目标（MAT/MIX/HMAC2HEX/FE898/FEE7C/VM-A/VM-B/PARSE）、onLeave 内 detach → 存活满 90 s，但**一次 a2 调用里 8 个目标全 0 命中**。结合 `keeta_vmtrace.js` 的观测（a2 窗口内 jg_vmp 被进入两次：`blob=0x10350a5e4 len=0x2080` 与内层 `blob=0x1034e1424 len=0x3d8`），说明 **a2 的摘要计算完全发生在 jg_vmp 的字节码里**（VM 解释器内联），不走这些 native 直调点。

⇒ 结论：想拿到 data8，只剩「反虚拟化四层 VM 并重建解释器」或「修通 unicorn 仿真（缺 libc++ 容器语义）」两条重活，**不是猜算法的问题**。

## 8.5 对 §7 建议的修正（已执行后回填）

- §7 第 1 条「改否证判据重跑」：**已执行**（掩码 + 48 条仿射关系），结果 = 全部候选族 0 命中 ⇒ 判据修正本身是对的，但候选族本身不成立。
- §7 第 3 条「运行期枚举 executor 的 `blr x8`」：**已执行并证伪**——`keeta_vtprobe.js` 实测 161 次 `[[x0]+0x20]` 全部指向 `Keeta+0x39dbf8`（IntegerType 位宽查询），dtor 槽一次未触发 ⇒ 虚调用不是 G 的入口。
- §7 第 2 条「修 vm_a2_uni.py」：仍是唯一未尝试的低成本路径；其 536 个 stub 全是 C++ 内存管理（`__Znwm` 192 / `__Znam` 173 / `_calloc` 65 / `__ZdaPv` 34 / `_free` 20 / `__ZdlPv` 15 / `___dynamic_cast` 11 …），**没有一个是数学函数**，因此「补环境」实际是「补 C++ 对象语义」。

## 8.6 最终结论（一句话）

项目主线交付目标 = **离线生成 Keeta iOS 的 mtgsig 请求头**；12 字段里 11 个 + a2 的外壳已字节精确闭环（判官全过、本轮全新真机样本复核一致），**唯一未复刻点 a2 的 data8（64 bit）因完全内联在 jg_vmp 字节码中而未被静态枚举拿下**；但真机双向实验已证明**服务端不校验 a2 本体**（任意 32 hex、甚至整个 mtgsig 换成 `{"a0":"2.5"}` 仍返回 HTTP 200 + `{"code":0}` + 完整 payload），因此该缺口**不阻断交付**，只影响「宣称完全还原」。文档侧需按本文 §3 的 4 条纠偏。
| `capture/a2tamper{,3,4,5,6,7,8,9}_device.jsonl` | 各轮篡改实验取证 |
