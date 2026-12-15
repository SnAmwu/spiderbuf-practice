# 小红书 9.54 `logFileV2` 加密帧格式（离线静态还原）

- 目标：`com.xingin.discover` 9.54，`Documents/logFileV2/*.log`
- 样本：本机 dump 的 45 个 `logFileV2/*.log` + 5 个 `logTmp/*.log`（各 1,048,576 B）+ 3 个 `logZip/crash-*.zip`
- 方式：纯离线静态分析（Mach-O 反汇编 + 帧统计 + 纯 Python 复算），**未连接设备、未发网络请求**
- 结论先行：
  1. **帧格式已完整还原到逐字节可复算（A 级）**；
  2. **加密管线已还原到“deflate(Z_SYNC_FLUSH) → AES-128-CBC（只加密整 16B 块）→ 尾部 <16B 明文原样拼接”**（A 级）；
  3. **每条 entry 携带一个一次性 P-256 公钥，AES key/IV 由该临时私钥与内置公钥做 ECDH 派生（B 级）**；
  4. **本离线材料无法解出日志明文**：临时私钥只存在于 App 进程内存，不落盘；内置公钥的私钥侧不在样本中。已用本地 keychain/engine/device_id 派生候选做了 8 万余次组合，全部为负。
  5. 未解项、已排除假设、需要的运行时证据见 §6–§8。

---

## 1. 样本与版本锚点

| 项 | 值 |
|---|---|
| App / bundle | 小红书 9.54（`com.xingin.discover`） |
| 主二进制 | `projects/xiaohongshu_9_54/binary_analysis/discover.954.bin`，397,177,536 B，arm64 |
| 二进制 sha256 | `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89` |
| 日志 tar | `projects/xiaohongshu_9_54/artifacts/logs/xhs954_logs.tar`，66,549,760 B |
| tar sha256 | `08ad69dbe25b4d1439cf45401724529fe4f6e3788bab13c2fc7c56a09230f21b` |
| 解包目录 | `projects/xiaohongshu_9_54/artifacts/logs/extracted/D8B62F55-C94C-41FB-9A02-048190C5A748/Documents/` |
| 解析覆盖 | 50 个 `.log`、183 条 entry、0 解析错误；172 个互异 entry key |
| 首 3 个样本 sha256 | `d1bd4f15…883c14` / `74f9bf2c…5441` / `e2528bb0…52c3`（全文见 `artifacts/logs/logv2_probe.json`） |

命名规律：`YYYY-MM-dd-HH-mm-ss.SSS.log`（字符串 `0x116408a48`），单文件固定 1 MiB，写满/切换时滚动；`logTmp/` 与 `logFileV2/` 是同一帧格式的副本（`logTmp` 5 个文件与 logV2 内容有重叠，故全局 183 entry 中只有 172 个唯一 key）。

---

## 2. 帧布局（逐字段）

### 2.1 文件级

| offset | 长度 | 字段 | 取值/含义 | 判据 |
|---|---|---|---|---|
| 0x000 | 1 | `file_type` | 观测恒为 `0x02`；写入端另有一条路径会强制写 `0x01`（未在样本中出现） | A（50/50 实测）/ B（`0x01` 语义） |
| 0x001 | 2 | `entry_count` | 大端 u16，最大观测 10；追加时原地 +1 | A |
| 0x003 | … | `entry[0..count-1]` | 见 2.2 | A |
| — | — | 零填充 | 文件预分配 1 MiB，未写区域全 0x00 | A |

说明：`0x02 0x00 0x05 …` 不是 zlib 头（zlib CMF 的 CM 字段不能为 2），是 `file_type + BE16 count`。首文件头部 `02 00 05 02 00 41 04 BF 13 77` 正好对应：`type=2, count=5, entry0(type=2, klen=0x0041=65, key=04 bf 13 77…)`。

### 2.2 entry

entry 起点记为 `E`（绝对文件偏移，首条 `E=0x003`）：

| 相对 offset | 长度 | 字段 | 取值/含义 | 判据 |
|---|---|---|---|---|
| E+0 | 1 | `entry_type` | `0x02`=加密（全部样本）；`0x01`=明文（代码可写，样本未出现） | A（观测）/ B（type=enc_flag+1） |
| E+1 | 2 | `key_len` | 大端 u16，恒 `0x0041`=65 | A |
| E+3 | `key_len` | `key` | 未压缩 P-256 点 `04 || X(32) || Y(32)`；172/172 通过曲线方程 | A |
| E+3+key_len | 4 | `data_len` | 大端 u32，密文+明文尾的总长 | A |
| E+7+key_len | `data_len` | `data` | 见 2.3 | A |
| 下一条 | — | — | `E' = E + 7 + key_len + data_len` | A |

`key_len=65` 时，entry 头部固定 72 B，`data` 在 entry 内偏移 72。

### 2.3 `data` 区（type=2）

```
ct_len  = data_len & ~0xF                 # 向下取整到 16 的倍数
data    = AES-128-CBC(ct_len 字节) || clear_tail(data_len - ct_len 字节)
```

- `clear_tail` 是**未加密的明文**，长度 0–15 B，内容为 deflate 流的尾部；
- 尾部通常以 `00 00 FF FF` 结束（zlib `Z_SYNC_FLUSH` 的空 stored block 标记）；tail 只有 1–2 B 时被截断，表现为 `ff ff` / `00 ff ff`；
- `data_len % 16 == 0` 时无 clear_tail，整个 data 都是 CBC 密文。

实测（183 entry）：

| 统计 | 值 |
|---|---|
| `data_len % 16` 分布 | 0:12, 1:8, 2:11, 3:5, 4:6, 5:11, 6:12, 7:11, 8:9, 9:16, 10:14, 11:15, 12:17, 13:14, 14:12, 15:10 |
| 非零 tail 条数 | 171 |
| 以 `ff ff` 结尾 | 163 |
| 以 `00 00 00 ff ff` 结尾 | 138 |
| 单文件 entry 数分布 | 1:9, 2:6, 3:4, 4:18, 5:8, 6:1, 7:2, 8:1, 10:1 |

首条 entry 逐字节示例（`2026-11-07-21-36-33.725.log`）：

```
0x000: 02                    file_type = 2
0x001: 00 05                 entry_count = 5
0x003: 02                    entry0.type = 2
0x004: 00 41                 entry0.key_len = 65
0x006: 04 bf 13 77 47 32 …   entry0.key = 65B P-256 point
0x047: 00 00 f8 e5           entry0.data_len = 63717
0x04b: f4 0a 02 9b …         entry0.data[0..]（CBC 密文）
…
data 末尾 5B: 00 00 00 ff ff clear_tail（63717 % 16 = 5）
```

### 2.4 空文件/未写满

文件预分配 1 MiB；解析只依据 `entry_count` 和每条 `data_len`，尾部零填充不参与。`nonzero_end`（最后一个非零字节之后的位置）与 `3 + Σ(7+65+data_len)` 完全一致，可用于校验。

---

## 3. 加密管线（代码路径）

### 3.1 总管线

```
日志文本/JSON
   → zlib deflate(..., Z_SYNC_FLUSH)        # 写入对象 [obj+0x40] == 1 时启用
   → 取整 16B 做 AES-128-CBC                 # 只加密 floor(n/16)*16 字节
   → 余下 n%16 字节明文直接拼在密文后         # clear_tail
   → entry: [type][klen][65B 临时公钥][dlen][data]
```

### 3.2 压缩：deflate + Z_SYNC_FLUSH

- 写出函数 **`0x10004b4a0`**（caller：`0x107970090`、`0x1079700ec`）。
- 开关 `[x25+0x40] == 1` 时进入压缩分支；分配 0x2800 的 `z_stream`，循环调用 **`0x107d9c550(strm, 2)`**，`w1=2` 即 `Z_SYNC_FLUSH`；输出缓冲不足时 `0x107d9cedc` 扩容（0x2800 / 0x5000 递增）。
- 对应证据：每条 entry 的 clear_tail 都以 `00 00 FF FF` 结束，正是 `Z_SYNC_FLUSH` 的空 stored block。

### 3.3 加密：AES-128-CBC，只加密整块

写出函数在 `0x10004b640` 处判断 `[x25+0x748] == 1`（加密开关）：

```
x23 = [x25+0x8a0]          # 上一次调用留下的 pending 字节数（<16）
x24 = len(new_data)
x19 = x23 + x24
tail_len = x19 & 0xF       # 存 [x25+0x8a0] 和 [x25+0x28]
ct_len   = x19 & ~0xF
buf = pending([x25+0x890], x23) || new_data
AES_CBC_encrypt(key=[x25+0x750], ivec=[x25+0x880], in=buf, len=ct_len, out=out)
out[ct_len ..] = buf[ct_len ..]     # 尾部明文原样拼接
```

- **CBC 包装函数 `0x101c066f4`**：参数序为 `(AES_KEY *key, int enc, size_t len, uint8_t *ivec, uint8_t *in, uint8_t *out)`；开头 `tst x2,#0xf`，长度非 16 倍数直接返回 `-0x22`。
  - 加密分支：逐字节 `out = in ^ ivec`，再 `AES_encrypt(0x101c05e50)`；
  - 解密分支：`AES_decrypt(0x101c06280)` 后异或 ivec；
  - 每处理完一块执行 `ldr q0,[out],#0x10; str q0,[ivec]`（`0x101c0688c` / `0x101c069b8`）——**IV 被原地更新为上一密文块**，是标准 CBC 链接；
- **`0x101c05600` = AES_set_encrypt_key**：入口自建 AES S-box（`0x1b/0x63` 常量、0x100 循环），调用点 `0x100049a18` 参数 `(x0=ctx+0x708 AES_KEY, x1=ctx+0x828 key, w2=0x80)` → **AES-128**。
- 加密开关关闭时（`0x10004b750`）只把压缩结果拷贝进 entry，不加密（对应 `entry_type=1` 的明文路径，样本未出现）。

> 注意：CBC 状态在**同一个写出对象**内是延续的（pending + ivec 更新）。但样本中每个文件的每条 entry 都有互异的临时公钥（见 3.5），说明每条 entry 写盘时都用了新的加密器对象；因此**样本中的条目彼此独立**，每条 entry 的 IV 都是该加密器新派生的 IV，而不是上一条的末密文块。文档按“每条独立”描述；若将来发现同一对象的连续写，需按 §3.6 的 pending 语义处理。

### 3.4 ECIES：每条 entry 的一次性密钥

构造函数 **`0x100049850`**（caller：`0x1079702fc` 写文件路径、`0x100040558` Segment 构造）参数为 `(this, pubkey_begin, pubkey_end)`：

1. 把 65 B 内置公钥存到 `this+0x6c8`；
2. `EC_GROUP_new_by_curve_name(NID 415 = prime256v1)` → `+0x650`（`0x101c06b20`）；
3. `EC_POINT_new` → `+0x668`（`0x101c0b334`）；初始化 BN_CTX/MONT 等（`0x101c0b368`、`0x101c0fee8`、`0x101c0a72c`、`0x101c0a8f4`）；
4. `0x101c0b274(this, +0x650, +0x668, 0x101c0b268, +0x4f8)` 是 `b 0x101c0cf88` 跳板（EC 密钥生成/点乘）；成功后把 `+0x668` 设为临时密钥对的公钥点；
5. 若 `+0x6c8` 有内置公钥：`EC_POINT_new`，`EC_POINT_oct2point`（`0x101c0b660`，检查首字节 `0x04`）解析 65 B，然后 `0x101c0b278(this, group, peer_point, +0x650, callback, +0x4f8)` 计算 ECDH；
6. 两次 `0x100049718(out, this)`：仅当状态 `[this+0x6f8]==2` 时，把 `+0x6b0` 的 BIGNUM 经 `BN_num_bytes(0x101c07740)` + `BN_bn2binpad(0x101c07e2c)` 转成 32 B；
7. 两次结果各取前 16 B → `+0x828`（key）、`+0x838`（IV）；调用 `AES_set_encrypt_key(..., 128)`，置 `[+0x700]=1`。

序列化临时公钥：**`0x101c0b51c` = EC_POINT_point2oct**（检查 point->Z、field bytes=32、form=0 时写 `04||X||Y`）；`0x100049aec(this, out_string)` 调用它，把 `+0x668` 的点序列化进 entry 的 65 B key blob。调用点：`0x100040568`（Segment 构造）、`0x1079704cc`（写文件路径，每条 entry 一次）。

内置公钥（`__cstring`，VA `0x1164083a2`，88 字符 base64）：

```
BJNgwnvpC+zya9aAHdHcEKIDxSdnqmJT16HXAknby6CgDsaf7IgoqBGiVB8LeIYfSxZg8pMmx7jKoV9EOR/gCXo=
```

解码 65 B：

```
049360c27be90becf26bd6801dd1dc10a203c52767aa6253d7a1d70249dbcba0a00ec69fec8828a811a2541f0b78861f4b1660f29326c7b8caa15f44391fe0097a
```

通过 P-256 曲线校验。代码引用：`0x10003ecac`（base64 解码 88→65 B，存全局 `std::vector` `0x115039bb8`）；使用点 `0x1079702fc`、`0x100040558`。该公钥不在任何 entry 的 65 B key 中出现（实测 0 匹配）。

### 3.5 每条 entry 一个临时公钥（实测）

- 50 个文件、183 条 entry 中 172 个唯一 key；
- **对每个文件单独统计：文件内 entry key 无任何重复（0/50 文件有重复）**；
- 重复只发生在 `logTmp` 与 `logFileV2` 的副本之间。

因此“per-entry ephemeral keypair”是 A 级观测事实；结合构造函数是一次性 ECIES 对象，判定每条 entry 都用新密钥对加密自己的 payload（B 级机制解释）。

### 3.6 pending（<16 B）语义

写出函数在对象内维护 `pending`（`+0x890` 缓冲，`+0x8a0` 长度）与 `ivec`（`+0x880`）。若同一对象连续写两次：

- 第二次会把上一次的 clear_tail 前缀到新数据前一起加密；
- 解密时必须丢弃每个 entry 解密结果开头的“上一条 tail 长度”字节（这些字节已作为上一条 clear_tail 输出过）。

样本中每条 entry 用新加密器（key 全异），`pending` 初始为 0，故不触发该路径；`logv2_decode.py --privkey` 目前按“每条独立”实现。

---

## 4. 为什么离线解不开

### 4.1 密钥链

```
entry.key (65B) = 临时 P-256 公钥 P_e
临时私钥 d_e：构造函数内 EC 密钥生成，仅存 App 内存，不写文件、不进 keychain 样本
shared = ECDH(d_e, 内置公钥 Q_s)      # 32B X
AES-128 key = shared[0:16]            # B 级
AES-128 IV  = shared[0:16]            # B 级（两次取同一个 BIGNUM）
```

解密需要 `d_e`（每条不同）或 `Q_s` 的私钥。`d_e` 在 entry 写完后即丢弃，文件中只有 `P_e`；从 `P_e` 反推 `d_e` 是 P-256 ECDLP（约 2^128 步），不可行。

### 4.2 本地材料尝试（全部为负）

| 尝试 | 规模 | 结果 | 输出 |
|---|---|---|---|
| keychain `xy_sc_sh_tk` 5 个 32B 窗口、`engine64` 两半、sha256/HKDF 变体作标量，算公钥比对 172 个 entry key + 内置公钥 | 16 候选 | **0 匹配** | `artifacts/logs/_logv2_candidates.json` |
| 上述候选 × 172 entry 做 ECDH，KDF（raw/sha256/HKDF）× AES-GCM（AAD none/header）× AES-CTR | 5,400 | **0 命中** | 同上 |
| CBC 正确管线（解整块 + 拼 clear_tail + inflate）重跑 | 70,794 | **0 命中** | `artifacts/logs/_logv2_cbc_try.json` |
| 把 entry 的 65B blob 当 shared point 直接派生 key/IV | 1,900 | **0 命中** | 探索记录 |
| 首 3 文件 × 算法族（GCM/CTR/CBC/ChaCha/direct inflate）× 16 key 组合 | 6,510 | **0 命中** | `artifacts/logs/logv2_probe.json` |

`capture/xhs954_kc_dump2b.jsonl` 里只有 2 个通用密码项（`xy_sc_sh_tk` 96 B、`xy_sc_sh_tk_k` 36 B device_id），没有其它 32 B 私钥项；因此“keychain 私钥”这一假设对该 dump 是穷尽的。

### 4.3 结论

- **能确定**：帧结构、压缩算法与参数、对称算法与模式、明文尾部位置、每条 entry 独立密钥。
- **不能确定（离线）**：每条 entry 的 AES key/IV 具体字节（依赖临时私钥）。
- **不是“算法没找到”，而是“密钥不在样本里”**：这是 ECIES 的正常性质，不是分析缺口。

---

## 5. 判据强度

项目 `CLAUDE.md` 只要求“结论同时标证据类型与强度”，未定义固定字母表；本文按以下口径标注：

- **A**：多文件/多 entry 逐字节可复现，第三方脚本可独立复算；
- **B**：反汇编/字符串锚点一致，但寄存器/结构体角色含解释，未做运行期验证；
- **C**：合理推断，缺直接证据。

| # | 结论 | 强度 | 证据 |
|---|---|---|---|
| 1 | 文件 = `[u8 type][BE16 count]` + N×entry + 零填充 | A | 50/50 文件解析 0 错误；`nonzero_end` 与长度和完全一致 |
| 2 | entry = `[type][BE16 klen][65B key][BE32 dlen][data]` | A | 183/183 解析；172/172 key 在 P-256 上 |
| 3 | `data = CBC(floor(dlen/16)*16) || clear_tail` | A | 代码 `0x10004b640` 的 pending/CBC/tail memcpy；171 条 tail 以 sync-flush 标记结尾 |
| 4 | 压缩 = zlib deflate + `Z_SYNC_FLUSH` | A | `0x107d9c550` 以 `w1=2` 循环调用；tail 标记 |
| 5 | 对称算法 = AES-128-CBC | A | `AES_set_encrypt_key(...,0x80)`；CBC 包装 `0x101c066f4` 的 XOR+AES_encrypt+IV 更新 |
| 6 | 每条 entry 携带互异 P-256 公钥 | A | 文件内 0 重复；172 唯一/183 |
| 7 | key/IV 由 ECDH(临时私钥, 内置公钥) 派生 | B | `0x100049850` 的 EC 调用链 + `0x100049718` 取 shared BIGNUM + `+0x828/+0x838` |
| 8 | key = IV = shared X 前 16 B | B | `0x100049718` 两次同一 BIGNUM；两次各取前 16 B 存 key/IV |
| 9 | 内置公钥的私钥不在 App/样本中 | C | 编译期常量、同设备多文件相同；无本地解密调用路径；负实验 |
| 10 | `entry_type=1` 为明文、`2` 为加密 | B | 写路径 `[obj+0x748]+1`；`+0x748` 是加密开关（`cmp #1`） |
| 11 | 日志核心不使用 CommonCrypto/Security | B | `SecKeyCreateEncryptedData`/`CCCryptorCreateWithMode` 等 0 个 BL 调用者；静态 BoringSSL 符号/路径串 |
| 12 | 本地无 log 解密调用路径 | B | 读路径 `0x107981b18` 只拷贝 entry 原始字节；解密分支无 log 核心 caller |

---

## 6. 已排除假设

| 假设 | 排除依据 | 强度 |
|---|---|---|
| 全文件是单一压缩容器（zlib/gzip/zstd/lz4/xz） | 文件头/entry 头无对应 magic；`02 00` 不是合法 zlib CMF；解析出的 TLV 长度链在 50 文件上闭合 | A |
| 文件开头是明文日志 | 全文件熵 ≈7.98，无 ≥12 B 的 ASCII 连续段；entry data 熵 ≈8.00 | A |
| 整文件加密（无结构） | `entry_count`、`klen=65`、`dlen` 在 183 条上全部自洽，且 65 B key 全部在曲线上 | A |
| 明文压缩后直接用固定全局 AES key（CBC/GCM/CTR） | 16 个本地候选 × 算法族 8 万余次 0 命中；无固定 key 能解出可读文本 | B（对“本地可得 key”排除；不排除未知固定 key） |
| keychain `xy_sc_sh_tk` / `xy_sc_sh_tk_k` / `engine64` / `device_id` 是该 ECIES 的私钥或种子 | 16 个标量候选算出的公钥与 172 个 entry key、内置公钥均不匹配；基于这些 key 的 ECDH 解密 0 命中 | A（对这批具体值） |
| entry 的 65 B blob 是 ECDH 共享点/已派生密钥 | 若如此可直接派生 AES key；1,900 种直接 KDF 组合 0 命中；且 blob 全部是合法 P-256 点、逐 entry 互异 | A（观测）/B（机制） |
| 同一条 key 在多条 entry 复用 | 每个文件内 entry key 无重复（0/50 文件） | A |
| `clear_tail` 是随机填充或 base64 | 171 条 tail 全部以 `00 00 FF FF`（或截断的 `ff ff`）结束，符合 deflate sync-flush；代码明确把 tail 明文拼到密文后 | A |
| AES-CBC + PKCS#7 填充（无明文尾） | `dlen%16` 在 0–15 上均匀分布；PKCS#7 会使长度恒为 16 倍数，且无法解释明文 sync-flush 标记 | A |
| `logZip/crash-*.zip` 或 `logTmp` 含明文副本 | zip 内是同名加密 `.log`（压缩比≈1.0）；logTmp 与 logV2 同帧格式 | A |
| CommonCrypto/SecKey 负责 log 加密 | 相关 API 在 log 核心 0 个 BL 调用者；AES 实现是静态链接的 BoringSSL（`crypto/fipsmodule/ec/p256.c` 等字符串） | B |

---

## 7. 复现

### 7.1 环境

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\xiaohongshu_9_54
$env:PYTHONIOENCODING='utf-8'
$py = 'F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe'
```

依赖：Python 3.13、`cryptography`（仅 `--privkey` 路径需要 AES）；解析/诊断仅标准库。

### 7.2 解码/诊断

```powershell
# 单文件诊断（首文件应打印 5 条 entry，前 5 字节为 02 00 05）
& $py scripts\lead\logv2_decode.py artifacts\logs\extracted\D8B62F55-C94C-41FB-9A02-048190C5A748\Documents\logFileV2\2026-11-07-21-36-33.725.log

# 全目录
& $py scripts\lead\logv2_decode.py --dir artifacts\logs\extracted\D8B62F55-C94C-41FB-9A02-048190C5A748\Documents\logFileV2 --all

# JSON + 明文尾
& $py scripts\lead\logv2_decode.py <file> --json --dump-tail

# 只有拿到临时私钥/服务器私钥后才可能成功
& $py scripts\lead\logv2_decode.py <file> --privkey <64hex>
```

退出码：`0`=仅诊断、`2`=解析成功但不可离线解密、`3`=解出、`1`=解析错误。无 `--privkey` 时工具**不会**宣称解出。

### 7.3 probe 复算

```powershell
& $py scripts\lead\_logv2_probe.py    # 重写 artifacts/logs/logv2_probe.json（6510 次，0 命中）
```

### 7.4 二进制锚点复现

```powershell
# x54.va2off 映射后读字符串
& $py scripts\sig\dumpstr.py 0x116407ed4
# 反汇编（__TEXT 内 VA）
& $py scripts\lead\dis_va.py 0x10004b4a0 200
& $py scripts\lead\dis_va.py 0x101c066f4 200
& $py scripts\lead\dis_va.py 0x100049850 240
```

---

## 8. 未解项与所需运行时证据

### 8.1 字段级未解

| # | 未解项 | 当前状态 | 需要的证据 |
|---|---|---|---|
| 1 | ECDH 后 KDF 的确切字节（是否直接取 X，还是先 hash/HKDF） | B：`0x100049718` 取 `+0x6b0` 的 BIGNUM 前 16 B，两次调用 | 运行期 dump `+0x828/+0x838` 与 shared X 对拍 |
| 2 | key 与 IV 是否都等于 shared X 的前 16 B（而非 key=X[:16]、IV=X[16:32]） | B：两次 `0x100049718` 传同一 `this`，各取前 16 B | 同上 |
| 3 | 内置公钥属于服务器、还是设备侧另一把密钥 | C：编译期常量、无本地私钥使用 | 服务端密钥清单或 App 端私钥存储点 |
| 4 | deflate 是 zlib 包装（78 9C）还是 raw deflate | C：首字节在密文内 | 解密后看头 2 字节（工具已同时支持） |
| 5 | `entry_type=1` 的布局（是否完全无加密） | C：样本无 type=1 | 打开 `ios_enable_adhoc_log` 或旧版本样本 |
| 6 | 同一对象连续写时的 pending 链接是否在真实路径出现 | B：样本每条新 key，未触发 | hook 写函数观察同一对象多次调用 |
| 7 | 滚动/清理策略（`maxFileCount`、`filterLogFilesWithStrategy`） | 未展开，非帧格式必需 | 配置文件/运行期 |
| 8 | 临时私钥是纯随机（RAND）还是由设备种子确定性派生 | C：样本内无种子材料；keychain dump 仅 2 项（`xy_sc_sh_tk`、`xy_sc_sh_tk_k`），已全部作为候选测试 | 完整 keychain/容器 dump，或 hook keygen 观察随机源 |

### 8.2 需要的运行时证据（任一即可解开）

1. **Hook `0x100049850` 返回后** dump `this+0x828`（16 B key）、`+0x838`（16 B IV）、`+0x6b0`（shared X）、`+0x6c8`（内置公钥），即可确认 KDF 并解全部 entry。
2. **Hook `0x101c066f4` 入口**：`x0` 指向 AES_KEY（前 16 B 即 AES-128 key），`x3` 指向 IV；dump `0x10`/`0xb0` 字节即可。
3. **Hook `0x10004b4a0`**：在压缩后/加密前 dump `x25+0x890` 起的数据（deflate 明文流），可绕过解密直接拿日志文本。
4. **服务器私钥**：若内置公钥确为服务端日志公钥，持有私钥即可用 `--privkey` 解全部 entry；这是 ECIES 的设计目的。

> 以上均需设备/进程内动作，超出本次“纯离线”范围；本次未执行。

---

## 9. 附录：关键地址与字符串锚点

### 9.1 函数

| VA | 作用 |
|---|---|
| `0x107981860` | ObjC 侧 Segment 解析入口；`0x107981900` 校验 `[type][BE16 klen][BE32 dlen]`，`0x107981b18` 拷贝 entry |
| `0x107970180`–`0x1079706a8` | 打开/追加 log 文件：拼接路径、分配 0x8f0 对象、读 1 MiB、递增 count、写 entry |
| `0x100040050` | Segment 构造（分配 0x70、保存 pubkey、写 `[type][klen][key][dlen]` 头） |
| `0x100049850` | ECIES 加密器构造：EC keygen、解析内置公钥、ECDH、派生 key/IV、AES_set_encrypt_key |
| `0x100049718` | 从 `ctx+0x6b0` 的 BIGNUM 取 32 B 到 string（KDF 提取） |
| `0x100049aec` | 把 `ctx+0x668` 的临时公钥点序列化为 65 B |
| `0x101c0b51c` | `EC_POINT_point2oct`（form 0，`04||X||Y`） |
| `0x101c0b660` | `EC_POINT_oct2point`（校验首字节 0x04） |
| `0x101c0b274` | `b 0x101c0cf88` 跳板（EC 点乘/密钥生成） |
| `0x101c06b20` | `EC_GROUP_new_by_curve_name`（NID 415） |
| `0x101c0b334` | `EC_POINT_new` |
| `0x10004b4a0` | 写出/压缩/加密函数：deflate(Z_SYNC_FLUSH) + CBC + tail |
| `0x101c066f4` | AES-CBC 包装（key, enc, len, ivec, in, out；len%16 校验；IV 原地更新） |
| `0x101c05600` | AES_set_encrypt_key（S-box 初始化；调用点 `w2=0x80`） |
| `0x101c05e50` | AES_encrypt |
| `0x101c06280` | AES_decrypt |

### 9.2 字符串/常量

| VA | 内容 |
|---|---|
| `0x116407ed4` | `Documents/logFileV2` |
| `0x116408127` | `encryptor init failed` |
| `0x11640813f` | `seg_ct=%ld, max_file_size_=%ld, mmap_tail_buffer_size_=%ld` |
| `0x11640817a` | `leagle=%d, seg_header=%u, seg_total_size=%ld, key_size=%ld, data_size=%ld` |
| `0x1164081c4` | `seg construct cur_ptr_=%p, cur_size_=%ld, data_size_=%ld, max_size_=%ld, endPoint=%p` |
| `0x1164083a2` | 内置 P-256 公钥 base64（见 §3.4） |
| `0x116408a48` | `YYYY-MM-dd-HH-mm-ss.SSS'.log'` |
| `0x116408d8a` | `Documents/logTmp/` |
| `0x11640920e` | `XYLogCollector` |
| `0x11640810c` | `log_core_xylog_version:1` |
| `0x115bc8da4` | `crypto/fipsmodule/ec/p256.c`（静态 BoringSSL） |
| `0x115bc8e5b` | `AES_set_encrypt_key`（BoringSSL 错误串表） |

### 9.3 已生成的分析产物

| 路径 | 内容 |
|---|---|
| `artifacts/logs/logv2_probe.json` | 首 3 文件逐帧字段 + 6,510 次算法尝试（0 命中） |
| `artifacts/logs/_logv2_candidates.json` | 16 个候选标量 + 5,400 次 GCM/CTR 尝试（0 命中） |
| `artifacts/logs/_logv2_cbc_try.json` | 172 entry × 多 KDF 的 CBC 正确管线（70,794 次，0 命中） |
| `scripts/lead/logv2_decode.py` | 交付解码器（解析/诊断/可选私钥解密） |
| `scripts/lead/_logv2_probe.py` | probe.json 生成器 |

---

## 10. 结论摘要（给下游）

- **格式 A 级已还原**：`[u8=2][BE16 n]` + 每 entry `[u8=2][BE16 65][04||X||Y][BE32 dlen][CBC(整块)||明文尾]`，1 MiB 预分配。
- **算法 A 级已还原**：deflate(Z_SYNC_FLUSH) → AES-128-CBC（每 16 B 一块，末块不足 16 B 不加密，明文尾拼在密文后）。
- **密钥 B 级**：每 entry 一次性 P-256 密钥对，ECDH(临时私钥, 内置公钥) → 32 B X → key=IV=X[:16]。
- **离线不可解是密钥问题，不是格式问题**：临时私钥不落盘；本地 8 万余次候选尝试 0 命中；需要运行期 hook 或服务器私钥。
- `logv2_decode.py` 对任意 `.log` 可稳定输出帧字段、P-256 校验、clear_tail 与 sync-flush 判定；`--privkey` 路径已就绪，拿到密钥即可逐字节验证。
