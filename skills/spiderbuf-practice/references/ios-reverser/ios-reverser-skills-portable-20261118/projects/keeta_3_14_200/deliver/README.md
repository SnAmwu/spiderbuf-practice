# Keeta `mtgsig` 纯算化交付（iOS 3.14.200）

目标：**不依赖真机、不依赖 frida、不依赖中间态**，用"入参 → 加密后内容"的方式生成 Keeta iOS 客户端
`mtgsig` 请求头。

- App：Keeta（`com.sankuai.sailor.ifooddelivery`）
- `CFBundleShortVersionString` = 3.14.200 / `CFBundleVersion` = 19350
- 主二进制：`ipa/Keeta.orig`，sha256 `d67aff9d6928b726a36951e80803be58d3661b52b15acb29a56ac92742a411bd`
- 目标机（取证用，不作为运行依赖）：iPhone 7 Plus / iPhone9,4 / iOS 15.8.8 (19H422) / rootless

---

## 1. 目录

```
deliver/
├── mtgsig_pure.py     # 纯算主体：a5 全链 + canon 构造 + a2 seal + 头部组装
├── a9_cipher.py       # a9 三分支纯算（Twofish 变体 / AES-128-CBC），72/72
├── a9cipher_pure.py   # 上一版 a9 纯算实现（保留作对照）
├── a2_mix.py          # a2 输入材料侧：MIX(uuid, 64B key, tag&0xFF)，36/36
├── a2_tag.py          # a2 的 seal + 254 点 tag→core 真值表
├── selfcheck.py       # 离线自检：用真机抓包逐字节对拍（C1–C5 通过，C6 待 a2 core）
├── seal_check.py      # a2 seal 模型自检（S0–S6 全通过）
├── samples/           # 自检语料（真机采集，见各文件 note 字段）
└── README.md          # 本文件：谱系表 / 用法 / 边界
```

依赖：Python 3 标准库（`zlib`/`hashlib`/`base64`/`json`）。a5/a6/a7/a8/a9 已全部纯算；
a2 的上游（材料 MIX、HMAC-SHA1）已纯算，只剩 20B→16B 的 `G` 未复刻，见 §7.3。

---

## 2. mtgsig 字段谱系表（交付核心）

`mtgsig` 是一个 **JSON 字符串**放在 HTTP 头里，字段顺序固定：
`a0,a1,a3,a4,a5,a6,a7,a8,a9,a10,x0,a2`（序列化器 `0x1002f0648`，字段名由 `0x2ef3b8`
尾部 `0x1002f037c–0x1002f04e8` 的 14 次 SAKGuard 字符串解密预热）。

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| `a0` | 静态常量 | 字面量 `"2.5"`（解密点 `0x1002f0408` → `0x10503f1bb`） | 进程/版本恒定 | 全样本恒定 |
| `a1` | 本地生成 | 进程级 UUIDv4 文本（36 字符），如 `6fa25bc1-3aca-4845-a719-b009c3b3092a`；**同时是 a5 的 RC4 key 材料** | 每进程一个，进程内恒定 | 同进程 17 条 SETSIG 全同；跨进程不同 |
| `a2` | 本地生成 | `lowerhex( H16(canon,uuid,w4,w5) ^ seal(N) )`：16 字节核心（VM wrapper `0x1003855f4` / blob `0x10350a5e4`(8320B) / globals `0x1042ad8d0`）其中**只有第 8、9 字节**被进程级 walk 计数器打上 seal（§7，闭式已验证） | **每请求唯一**（canon 含 a4/a5 等；+ 每次调用 walk+1） | 15/15 与 `0x1003884d0` 的输入 digest 逐字节一致；seal 模型 124 条样本 PASS |
| `a3` | 静态常量 | `25` | 恒定 | 全样本 25 |
| `a4` | 本地生成 | `time(NULL)` unix 秒 | 每请求刷新 | 跨秒样本递增 |
| `a5` | 本地生成 | `base64_std( RC4_periodic(K48, zlib_deflate_1_2_11(plain_json)) )`，`K48 = (a1+str(a3)+str(a4)) XOR A0[0:16]` 周期展开 | 每次签名变化（含计数器与 µs 时间） | **4/4 端到端逐字节 MATCH**（见 §4） |
| `a6` | 静态常量 | `0` | 恒定 | 全样本 0 |
| `a7` | 本地存储（派生） | 80B DFPXID 的 base64（108 字符）；前 48B = `Preferences/cips2/sec//DFPXID` 前缀（持久），后 32B 每进程重新派生 | 进程内**基本**恒定，刷新时可换值 | 17 条样本前 48B 全同、后 32B 随进程变；同进程内可出现 2 个不同值（DFPXID 刷新） |
| `a8` | 本地存储 | `Preferences/cips2/sec//sakguard_storage_dfpid`（56 位小写 hex） | 长期恒定 | 全样本相同，与 plist 逐字节一致 |
| `a9` | 本地生成 | `hex8(K48[0:4]) + base64(P)`；`P = CBC-PKCS7(Twofish 变体, key=K48[0:16], IV=b"0102030405060708")(zlib.deflate(JSON))`；Twofish 变体由 `artifacts/tf_pure.py` 纯 Python 重建（q0/q1 + W=(0,0xBC|0xB4) + RS-MDS + 16 轮）；**无仿真器依赖** | 进程内随 refresh 刷新，`i18n/HTTP 请求头` | `deliver/a9_cipher.py --all` 38/38（branch0 21 + branch1 17）；`scripts/a9_noemu_proof.py` 屏蔽 unicorn/lief/capstone 后 38/38 |
| `a10` | 本地计数器 | `"3," + str(N)`；N 来自 plist `sakguard_sequence_key`（持久自增） | 随调用递增 | 观测 `3,12` / `3,29` / `3,134` / `3,194` / `3,201` … |
| `x0` | 静态常量 | `2` | 恒定 | 全样本 2 |

### a2 的输入 `canon`（已逐字节还原）

```
canon = METHOD + " " + path + " " + query + body + json(mtgsig 去掉 a2)
```

- `METHOD` 大写；`path` 原样；`query` 为**已排序并百分号编码**的查询串（`timeZone=GMT-08%3A00` 这类）。
- `body` 为**实际发送的字节**（可为空；保留 `\/` 转义）。
- 末尾 JSON 是 mtgsig 对象**去掉 a2**（字段顺序同 §2 前 11 项），无分隔符直接拼接。
- 另一种形态（`w4=1,w5=0`）是设备指纹 KV 串：`m<id><value>` 序列拼接，用于指纹上报，与请求签名共用同一个 VM。
- 验证：12/12 条真机 canon 的 JSON 段经「解析→重新序列化」逐字节自洽；12/12 条 SETSIG 的（去掉 a2 的）JSON 逐字节出现在对应 canon 中。

---

## 3. `a5` 全链（已闭环，可独立复算）

```
plain_json = {"b1":...,"b2":...,...,"b22":...}      # SAKGuard 设备快照
comp       = zlib.deflate(plain_json, level=-1, wbits=15)      # 0x1002e6474 → zlib 1.2.11
K48[i]     = (a1 + str(a3) + str(a4))[i] ^ A0[i % 16]          # a1(36)+a3(2)+a4(10)=48
a5         = base64_std( RC4_periodic(K48, comp) )
```

- `RC4_periodic`：KSA 里 `j = (j + S[i] + key[i % klen] + i) & 0xFF`（`0x1003116dc`，`w3=1`），
  建表结束 `strh wzr,[x0,#0x100]` 把 `i=j=0`，PRGA 为标准式（`0x100311784`）。
- `base64`：标准字母表（表 `0x103844967`，仅此一处引用），带 padding。
- `A0`：48 字节设备常量，**只有前 16 字节参与**（后 32 字节是同一 16 字节秘密的 2-of-3 异或分享）。
  取证：39 次真机调用全部命中；`docs/rc4_key_devirt.md`。
- `plain_json` 字段（实测语义）：
  `b1` 嵌套 JSON 字符串（设备信息子表，进程内缓存一次，含 `33` 内层与 `55/56/57/58`）；
  `b2` 调用序号（与 `b18` 同步递增）；`b3`=1；`b4`=bundle id；`b5`=版本串；`b6`=314200；
  `b7`=`b8`=`b9`=`a4`；`b10`=`b11`=`"5.21.10"`；`b12`=`b13`=2；
  `b16`=网络类型三元组串；`b17`/`b18` 计数器；`b22`=地区表 JSON。
  条件字段（`b14/b15/b19/b20/b21`）为空时整键省略 —— **键序不是字典序，按 SAKGuard 固定序输出**。

---

## 4. 验证（可复跑）

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\keeta_3_14_200
F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe deliver\selfcheck.py
F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe deliver\seal_check.py
F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe deliver\a9_cipher.py --all
F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe deliver\a2_mix.py
F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe scripts\a9_noemu_proof.py
F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe scripts\a9_br2_proof.py
F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe scripts\a2_material_proof.py
F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe scripts\a2_aes_proof.py
F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe scripts\validate_mtgsig_corpus.py
```

当前结果：

```
C1 RC4 KAT ............ OK
C2 key48 derivation ... OK      # 与真机 KSA key 逐字节一致
C3 a5 end-to-end ...... OK  (4/4)   # 明文 -> a5 == 真机 mtgsig 里的 a5
C4 a5 decode .......... OK      # 真机 a5 -> 明文
C5 canon serialisation  OK  (round-trip 12/12, set-in-vm 12/12)
C6 full header ........ 待 a2 core 去虚拟化（seal 部分已闭环）
```

```
S0 walk_mask 位移性质 ... OK
S1 三组连发 base9 恒定 ... OK   (A=0x79 / B=0x74 / A2=0x79)
S2 三组 K 恒定 ......... OK   (0xce / 0xa4 / 0xce)
S3 A2[i] == A[i]^0x40 .. OK  (32/32)
S4 去 seal 后 core 一致  OK   core16 = d06e286e5e37e743b7795cbf3558b71a
S5 重打 seal 复现线上值 . OK
S6 独立进程 28 次 4 canon OK   (R/X→base9 0xb5, S/Y→base9 0x4f)
SEAL CHECK: PASS
```

其余判官（同一批可复跑）：

```
a9_cipher.py --all .......... SELFTEST: 72 PASS / 0 FAIL / 0 SKIP
a9_noemu_proof.py ........... NO-EMULATOR PROOF: PASS（72 PASS / 0 FAIL）
a9_br2_proof.py ............. A9 BRANCH-2 PROOF: PASS（静态 8/8 + 加解密 3/3+3/3）
a2_mix.py ................... A2 MIX CHECK: 3 ok / 0 bad（36/36 + 4/4 + helper）
a2_material_proof.py ........ A2 MATERIAL PROOF: PASS（HP_OUT 前 32B == MIX 输出 8/10，另 2 条为换 key）
a2_aes_proof.py ............. A2 AES PROOF: 4 ok / 0 bad（6/6 分组对 + rounds=10）
validate_mtgsig_corpus.py ... CORPUS VALIDATION: PASS（299 valid / 1 excluded）
```

### 4.1 线上真实流量复算（非注入样本）

用 `capture/transfer3_device.jsonl` 里 **真实抓到、真实发出** 的 4 条 `mtgsig`，
对 `a5` 做「解码 → 用同一 `a1/a3/a4` 重新编码」闭环：

```
n=0 a4=1794722548 a5len=404 plainlen=871 REENC_MATCH=True
n=1 a4=1794722549 a5len=412 plainlen=871 REENC_MATCH=True
n=2 a4=1794722549 a5len=412 plainlen=871 REENC_MATCH=True
n=3 a4=1794722549 a5len=412 plainlen=871 REENC_MATCH=True
```

即 `a5` 的 deflate + RC4_periodic + base64 三段在**生产请求**上同样逐字节成立（4/4）。

证据文件（`capture/`）：
`chain2_device.jsonl`（同进程同刻 KSA key + deflate 明文/密文 + base64 + 4 条完整 mtgsig）、
`a2dig1_device.jsonl`（17 条 canon 全文 + digest + hex + SETSIG）、
`a5probe1_device.jsonl`（21 个内层 helper 的实参与明文）、`a2wrap1_device.jsonl`（WRAP 顺序）。

---

## 5. 用法

```python
import sys; sys.path.insert(0, 'deliver')
from mtgsig_pure import DeviceCtx, build_mtgsig

ctx = DeviceCtx(
    a1='6fa25bc1-3aca-4845-a719-b009c3b3092a',   # 进程 UUID（设备/进程级输入）
    a7='4ovuE1c63so/...',                        # 80B DFPXID base64（存储输入）
    a8='a0951cb4d3b449dfce8e708dbdf8bd9afe5efcf8e611c8784ff210ee',
    a9='9110ce3b...',                            # 每进程 blob（存储输入）
    seq=134,                                     # a10 的 N
    a5_plain=open('a5_plain.json','rb').read(),  # SAKGuard 快照 JSON
)
hdr = build_mtgsig(ctx, method='POST',
                   path='/api/v1/channel/launch/task/list',
                   query='appId=517&cityId=1234567890&region=GG',
                   body=b'', now=1794688755)
```

`a1/a7/a8/a9/seq/a5_plain` 是**设备态输入**（一次取齐后可复用），不参与密码学还原；
所有密码学环节（deflate/RC4/base64/digest）都在纯 Python 内完成。

---

## 6. 边界与未逆清单（字段级）

| 项 | 状态 | 说明 |
|---|---|---|
| `a0/a3/a4/a6/x0/a8/a10` | ✅ 纯算 | 常量 / 时钟 / 本地存储值 |
| `a5` | ✅ 纯算 | 4/4 端到端逐字节；key 派生已去虚拟化 `docs/rc4_key_devirt.md` |
| `canon` 构造 | ✅ 纯算 | 12/12 逐字节自洽 |
| `a2` | 🟡 结构已定 + seal 闭环，核心未复刻 | 16 字节 = `H16(canon,uuid,tag,材料缓冲)` 的第 8、9 字节 XOR `walk_mask(N)`；seal 闭式已验证（S0–S6 PASS）。**上游已全部纯算**：材料 `MIX` 36/36 + 40/40 （`a2_mix.py`）、HMAC pad/key 布局 32/32、设备 SHA-1 与标准 SHA-1 逐字节一致 32/32；**只剩 20B→16B 的 `G`**（jg_vmp 字节码内，≈3.1 万次构造全否证，清单见 `docs/a2_core.md` §9） | 
| `a2` 的 `G`（20B→16B） | 🔴 未复刻。**接口与输入链已全部钉死**：`a2_core = G(HMAC-SHA1(K48[0:16], canon))`，G 是 keyless 上下文无关纯函数（跨进程同输入同输出，6/13 逐字节 + 4/13 仅差 byte15 可变位），数据输入 = 前 16 字节（后 4 字节是布尔尾巴标志），强雪崩、非 GF(2) 线性、非整数可加。已否证 13 个族 ≈2.66×10^7 次构造。chosen-input oracle 可用（`artifacts/a2_g_oracle.json` 71 条），剩唯一工作 = 反虚拟化 blob `0x10350a5e4`（8320B）|
| `a1`（进程 UUID） | 🟡 待定生成点 | 进程内恒定，作为输入使用；生成者未定位 |
| `a7` 后 32B | 🟡 待定派生 | 前 48B 来自持久 DFPXID；后 32B 每进程重新派生 |
| `a9` | ✅ **纯算闭环** | `hex8(K48[0:4]) + base64(P)`；`P` = CBC+PKCS#7 分组密码（branch 0/1 = Twofish 变体，branch 2 = AES-128-CBC）作用在 `zlib.deflate(JSON)` 上；`a9_cipher.py --all` **72/72 PASS / 0 FAIL / 0 SKIP**，`a9_noemu_proof.py` 去掉 unicorn/lief/capstone 后仍 PASS |
| `a5` 明文 `b1` 全字段语义 | 🟡 部分 | `b1` 内层 JSON 键 `0..16/33/44/55/56/57/58` 语义未逐项定名 |
| `App Attest` | ⚪ 未强制 | 客户端只调 DeviceCheck 且失败不阻断；目标机 A10 不支持 App Attest |

**不做的事**：不使用 frida 注入结果、不重放抓包值、不以任何"中间态"替代计算；
`a1/a7/a8/a9/seq/a5_plain` 属设备态材料，交付时以输入形式显式声明（非隐藏 oracle）。

---

## 7. `a2` 结构模型（seal 已闭环；上游纯算；只剩 `G` 未复刻）

`a2` = 16 字节 VM 摘要的**小写 hex**（`0x1003884d0` 格式化，15/15 与 hex 输入逐字节一致）。
16 字节里**只有第 8、9 字节**随调用变化，其余 14 字节只由 `(canon,uuid,w4,w5)` 决定。

### 7.1 seal 闭式（已闭环，可复算）

```
H16       = 16 字节核心（canon/uuid/w4/w5 的纯函数，未复刻 → 见 7.3）
N         = 进程级 walk 计数器，**每次 a2 VM 调用 +1**（与 canon 无关）
walk_mask(N) = (N + 4 * ((N >> 1) & 1)) & 0xFF          # 8 bit
digest[8] = H16[8] ^ walk_mask(N)
digest[9] = H16[9] ^ walk_mask(N)
digest[i] = H16[i]                                      # 其余 14 字节
a2        = lowerhex(digest)
```

- **为什么是这个式子**：同一 canon 连续 32 次调用，`digest[9] ^ walk_mask(N)` 恒定（A 组 0x79）；
  换 canon 后仍恒定但基值不同（B 组 0x74）→ 基值随 canon、步进只随 N。
- **N 与 canon 无关、每次调用 +1**：A 组跑 32 次 → B 组跑 32 次 → 再跑 A，
  `A2[i] == A[i] ^ 0x40` 逐项成立（0x40 = 中间 64 次调用，`walk_mask(N)^walk_mask(N+64)=0x40`）。
  独立进程里 4 个 canon（R/S/X/Y，X/Y 交替）同样只用一条 base9 曲线即全解释。
- `walk_mask` 移位性质仅在 `walk_mask(N) < 64` 时成立；实测所用区间（N≤95）全部满足。
- 自检：`deliver/seal_check.py`（S0–S6，**SEAL CHECK: PASS**，语料 `deliver/samples/a2_seal_vectors{,2}.json`）。

### 7.2 已获得的真值

```
core16 (canon A, 进程 #1) = d06e286e5e37e743b7795cbf3558b71a
stable14                  = d06e286e5e37e7435cbf3558b71a     (第 8、9 字节带 seal)
```

另有 `artifacts/a2_stable_pairs.json`（176 条 canon→digest 配对，跨 4 个采集文件、多个进程），
可直接作为 `H16` 去虚拟化的对拍集（比对时丢掉第 8、9 字节）。

### 7.3 剩余缺口 = `G`（20B → 16B），上游已全部纯算

- 引擎：**jg_vmp**（RTTI `N6jg_vmp4TypeE` / `N6jg_vmp11IntegerTypeE`）。
- 链：wrapper `0x1003855f4`（6 参）→ entry `0x10038fd80` → executor `0x10038ff90`
  （212 状态 OLLVM）→ blob `0x10350a5e4`（8320 B，LSB-first 6-bit 位流）→ globals `0x1042ad8d0`。

**已闭环的上游（全部真机逐字节验证）**：

| 环节 | 结论 | 判官 |
|---|---|---|
| 材料 | `K36 = a2_mix(uuid36, cfg.a0, tag)[0:36]` | `deliver/a2_mix.py` 36/36 + 40/40；`tag=6` 时与真机 HMAC key 逐字节相同 |
| HMAC 结构 | `ipad(0x36*64)‖key36` → SHA-1 → `opad(0x5c*64)‖inner20` → SHA-1 | pad/key 布局 32/32 |
| SHA-1 本体 | 设备内即**标准 SHA-1**（IV `67452301/efcdab89/98badcfe/10325476/c3d2e1f0`） | `sha1(outer84)==outer_out` 32/32 |
| 依赖关系 | digest 依赖 HMAC-20B / MIX / MAT（改任一字节 → 14 字节雪崩） | live 消融 8/8 `hits=1, repaired=True` |
| 每调用 | 恰好 1 次 HMAC、1 次 MIX、1 次 MAT、2 次 VM 进入 | census v2（48 个 globals 可达函数全挂计数器） |

⇒ 纯 Python 可复现到 `H20 = HMAC-SHA1(K36, canon)`；**缺口只剩 `G: H20(20B) → digest(16B)`**。

**`G` 的否证清单（≈3.1 万次构造 + 4845 种子集穷举，全部 0 命中）**：
截断/任意 14 字节窗口、C(20,16) 有序子集、单块分组密码（AES-128/192/256 ECB/CBC/CTR、
Twofish br0/br1）、MAC（CBC-MAC/CMAC）、标准散列 7 种 × 5 种拼接、嵌套 HMAC、
大整数 ARX、传统 DES/3DES、再吃 canon 的 22 种构造。详见 `docs/a2_core.md` §9。

**为什么猜不出来**：census v2 证明一次 a2 调用内 `AES_*/TF_*` 全为 0，
`0x10038e898`（每次调用 1 次）反汇编是 **jg_vmp 字节码 handler 块**
（`ldrb`→查表 `x5+byte*4-0xc00` 配合 `mul/madd`、`(v+15)&~0xf` 宽度处理），
⇒ `G` 是**字节码层面的算术程序**，不是某个可照抄的原生密码函数。

**两条收敛路径**：
1. 修 `scripts/vm_a2_uni.py` 的 unicorn 仿真（当前 845 次 stub 命中后返回 NULL，
   真机同路径 ≈6217 条指令）：补 `FixUni` 的 `_bzero`/`___dynamic_cast` 语义、
   把单槽 `pending_ret` 换成 LIFO 返回栈、确认 5 个 `host_miss` 槽与 `std::string` 布局。
2. 反虚拟化 blob `0x10350a5e4`（8320 B）：`scripts/vmdis.py --list` 可枚举 75 个 blob，
   `scripts/vm_emu.py selftest` 已能按字段/varint/字符串解码，需补 2-bit/4-bit 短字段规则再写 IR 解释器。

> 诚实边界：`a2` 的 **seal 半场已纯算闭环**、**上游材料/HMAC/SHA-1 全部纯算闭环**，
> **仅 `G` 未复刻**。未达到"a2 全字段可离线生成"的验收线，不得宣称 a2 已还原完成。


---

## 8. `a2` 的进程级参数 `tag`（本轮新增，已闭环部分）

### 8.1 语义（静态反汇编 + 真机双证）

`a2 = lowerhex( H16(canon, uuid=a1, w4, w5, **tag**) ^ seal(N) )`，其中：

| 量 | 语义 | 证据 |
|---|---|---|
| `tag` | `(rand() % 254) + 1`，取值 **1..254**，进程内恒定 | 写点 `0x1002e8b9c bl _time` → `0x1002e8ba4 bl _srand` → `0x1002e8ba8 bl _rand` → 魔数 `0x81020409` → `0x1002e8bd0 add w8,w8,#1` → `0x1002e8bd8 str w8,[x9,#0x570]`（槽 = `Keeta.base+0x5151518+0x58`，u32） |
| `N`（walk） | 进程级计数器，**每次 a2 VM 调用 +1** | `capture/a2oracle4_device.jsonl`：A 组 32 连发 / B 组 32 连发 / A2 组 32 连发（A2[i]=A[i]^0x40） |
| `seal` | 只改 digest 第 8/9 字节 | `deliver/seal_check.py` S0–S6 全 PASS |

### 8.2 `tag` 是 H16 的**哈希输入**，不是选择器/掩码（真机注入实验）

在同一进程内改写 `slot+0x58` 再调用 a2 wrapper（`capture/tag2.jsonl`）：

```text
tag=236 → e9e233f407a528da 8d…       tag=236(重复) → 同值（确定性）
tag=237 → 400de071fb655de73a…        tag=238 → 90358cf2560e5ca8… 
tag=108 → 1fe1cb7efc9f74ad57…        tag=253 → 5cba6092b0182ade90…
tag=254 → 1ce59f30e6dd198c14…        tag=236(改回) → 逐字节回到原值
```

- 改 tag → 全部 14 字节雪崩；改回 → 逐字节复现 ⇒ **不是 ASLR/指针派生、不是时间、不是计数器**。
- `tag % 3` 三路选择器假设已被 **否决**：4 次冷启动 `(tag,%3,core)` = `(181,1,…)`、`(69,0,…)`、`(152,2,…)`、`(196,1,…)`，两次 `%3==1` 的 core 不同。

### 8.3 254 点真机全表（`deliver/samples/a2_tag_table.json`）

`capture/tagscan_device.jsonl`（62 KB）在单进程内扫了 canon A × tag 1..254 与 canon B × tag 1..254 步长 7：

- CTRL：同 tag 两次 → core 完全相同（进程内确定性）；
- **同一 canon 的 254 个 tag → 254 个互不相同的 core14 ⇒ tag 在 H16 上单射**，不存在"少数等价类"可利用；
- 全部 14 字节都随 canon 变（头部 8 字节与尾部 6 字节均 254/254 唯一）；
- 尾部 3 字节（digest[13..15]）各只有 6 个自由位（每字节 2 位恒 0/1，254 样本仅 62–64 个取值）——待解释的结构线索。

### 8.4 `tag` **没有**被写进 a5 明文（差分实验）

同一进程内把 tag 从 `245` → `200` → `90` 分三段改写，同时抓每次 a5 的 deflate 明文（`capture/tagflip2_device.jsonl`，36 条）：

- 各阶段的 a5 明文（`b1..b22`）结构完全一致，`b7/b8/b9`（unix 秒）只随时间推进；
- 全文检索 **未出现 245 / 200 / 90** ⇒ `tag` 不经 a5 上行。

**推论（对交付有利）**：服务端要么对 254 个 `tag` 逐一重算校验，要么根本不校验摘要本体。无论哪种，**纯算实现只要固定一个自选 tag（例如 `tag=1`）并让 `H16` 在该 tag 上可算即可** —— `tag` 的 254 值空间不是墙。

### 8.5 仍未闭合的部分

`G`（H20 20B → digest 16B）仍未复刻（jg_vmp blob `0x10350a5e4`，8320 B，未去虚拟化），上游已全部纯算（见 §7.3）。已排除的构造：

- 全部标准/键控/自定义 IV 哈希（md5/sha1/sha256/sha512/sha3/blake2b-16/blake2s-16/sm3/xxh64/murmur3-x64-128，含 176 条 canon→digest 对逐字节计分，最高分属噪声）；
- 全部"字/字节乱序"模型（24 排列 × 16 反转 × 7 种哈希 = 0 命中）；
- `tag` 的 4 组旁路构造共 17152 次穷举（明文 hash × 8 种 tag 编码 × 8 种拼接位置 × 7 种 hash；keyed HMAC/blake2 以 tag 为 key；"base ⊕ tag"式掩码 22 族 × 3 算子；16 种旋转）→ **0 命中**；
- 标准轻量分组密码 S-box（PRESENT/GIFT/SKINNY/LED/Piccolo/KLEIN/LBlock/RECTANGLE/mCrypton/MANTIS + 逆）→ **0 命中**；全二进制 16 字节置换 175 个多为 identity 类。

仿真侧现状：unicorn 可完整执行该 VM（48–65 万条指令、读全 8320 B blob），但**从不读 canon 输入、返回 NULL**；已修好 `__call_once`/`_dispatch_once`/globals & 对象回填/host 符号绑定，仍不通 —— 说明还缺一块运行期状态（候选：`slot+0x40` 的 240 B jg_vmp 对象中的 18 个 `{0,1,2}` 三值表与 `+0xec=-1` 哨兵）。

`deliver/a2_tag.py` 暴露 `tag_semantics()` / `lookup_core(canon,tag)`（真值表查表，仅对拍用）与 `H16_UNRESOLVED = True`。

`deliver/a2_mix.py` 暴露 `a2_mix(src, key, ctr)` / `material(uuid, key64, tag)` ——
`a2` 的**输入材料侧已纯算闭环**：材料前 32 B = `MIX(uuid36, 每进程 64 字符 key, tag & 0xFF)`，
真机逐字节 **36/36**（全 64 B key）与 **4/4**（第二把 key 的可解位置），
`python deliver/a2_mix.py` → `A2 MIX CHECK: 3 ok / 0 bad`。剩余唯一缺口是
`H16` 本身（jg_vmp blob `0x10350a5e4` 如何把 `canon+uuid+tag+材料` 压成 16 字节）。
不过它的**密码学底座已经定死**：a2 包装器 `0x3855f4` 内部调用应用自带
native AES-128（key = ASCII `meituan1sankuai0`），`AES-128-ECB` 可逐字节
重放真机抓到的 6/6 个分组对，判官 `scripts/a2_aes_proof.py` →
`A2 AES PROOF: 4 ok / 0 bad`。仍缺的是 AES 的调用序列与 `canon` 折叠方式。

本轮新增的反证：`capture/a2full1_device.jsonl`（同进程内同时拿到完整 canon +
digest，15 条），`scripts/a2_h16_battery.py` 对其跑 22 种输入排列 × 8 种哈希 +
4 种 HMAC key × 3 种 MAC ⇒ **HITS: []**，即 `a2` 不是常见排列上的标准散列。

---


### a6 / a7 / a8 / a9 的字段级结论文档

四字段的完整证据链（含真机同刻四组件取证、`tag%3` 分支实测、P 的 16 字节对齐与 PKCS7 规则、
jg_vmp blob 归属）见 [`../docs/fields_a6789.md`](../docs/fields_a6789.md)。

- `a6` = 常量 `0`（已闭环）
- `a7` = 80B DFPXID（前 48B 全局固定 + 后 32B 每进程派生，来自 plist `cips2/sec//DFPXID`）（已闭环）
- `a8` = 56 hex 长期设备标识（plist `cips2/sec//sakguard_storage_dfpid`，服务端下发透传）（已闭环）
- `a9` = `hex8(K48[0:4]) + base64(P)`；`P` 的 16 字节分组变换 = **native 分组密码**（jg_vmp 只做编排）：`branch = tag % 3`，`0/1` → Twofish 变体（`0x10038c1ec`），`2` → **AES-128-CBC**（`0x1002d0b18`/`0x1002d0e18`/`0x1002d1058`）；IV 恒为 `b"0102030405060708"`，PKCS#7 到 `(n//16+1)*16`

## 9. 未逆清单（字段级，更新到本轮）

| 字段 | 状态 | 缺口 |
|---|---|---|
| `a0 a1 a3 a4 a6 a8 x0 a10` | ✅ 已解 | — |
| `a5` | ✅ **纯算闭环**（276/277 线上逐字节复现） | — |
| `a7` | ✅ 来源已定（本地 `cips2/sec//DFPXID`，前 48 B 持久 + 后 32 B 每进程派生；同进程可刷新 2 个值） | 后 32 B 的派生函数未命名 |
| `a9` | ✅ **纯算闭环**（`a9_cipher.py`，72/72；无仿真器复验 PASS） | — |
| `a2` 结构 + seal | ✅ **已闭环**（`seal_check.py` S0–S6 PASS，独立进程复验） | — |
| `a2` 的 `G`（20B→16B） | 🔴 未复刻。**接口与输入链已全部钉死**：`a2_core = G(HMAC-SHA1(K48[0:16], canon))`，G 是 keyless 上下文无关纯函数（跨进程同输入同输出，6/13 逐字节 + 4/13 仅差 byte15 可变位），数据输入 = 前 16 字节（后 4 字节是布尔尾巴标志），强雪崩、非 GF(2) 线性、非整数可加。已否证 13 个族 ≈2.66×10^7 次构造。chosen-input oracle 可用（`artifacts/a2_g_oracle.json` 71 条），剩唯一工作 = 反虚拟化 blob `0x10350a5e4`（8320B）|
| `mtgver` / 其余头族 | ✅ 采集完整（45 个头的出现次数/样例见 `samples/transport_report.md`） | — |
| 响应体 | ✅ 已捕获（`CFDataCreate*` tap + 线程/时间窗 provenance；269 blob / 8 条服务端载荷 / 6 组完整配对，见 `docs/transport_evidence.md`） | QUIC datagram 载荷不物化成 CFData，故覆盖非 100%；关联窗口 ±3 s，无 per-request id |
