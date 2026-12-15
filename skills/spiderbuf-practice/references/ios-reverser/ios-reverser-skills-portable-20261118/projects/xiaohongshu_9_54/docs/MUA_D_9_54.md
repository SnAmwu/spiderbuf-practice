# 小红书 iOS 9.54 — mua 第二段密文 / d / vd / cfg blob / Xy-Ter-Str·token 静态还原与分型

版本锚点：App `9.54` / build `9540813`；主二进制 `binary_analysis/discover.954.bin`
sha256 `d50f4fe6ac6d4f5b26e4bc686cfad124799d8ff3e22bb75e9424528083cf1f89`（397,318,xxx B，arm64）。
本文所有 VA 为未滑动地址；file offset = VA − 0x100000000（__TEXT 起始 VA 0x100008000 / file 0x8000）。
证据等级：**A** = 静态逐指令或全样本实测；**B** = 静态结构 + 多样本一致，缺字节级 oracle；**C** = 仅有串/类名/文档线索。

交付物：
- `pure/mua.py`（mua 第二段 + 第一段 JSON 组装，env_json 显式入参）
- `pure/d.py`（register/profile `d`、prb 92B `d`、`vd` 编解码）
- `scripts/mua/verify_mua.py`（1636 sign 语料 + 47 asrnote 请求结构回归，48577/48577）
- `scripts/mua/verify_oracle.py`（动态快照与 pure 实现逐字节对拍：priv→k/shared、解 blob、重算 mua）
- `scripts/mua/verify_roundtrip.py`（Round-1 真机 9/9 逐字节）
- `scripts/mua/verify_d.py`（d 逐字节 3/3 + `--a-window` 双窗 d+mua + `--structure` 35 条结构回归）
- `scripts/mua/try_d.py`（d key 候选穷举反证，已归档为反证脚本）
- `scripts/mua/find_callers.py` / `scan_corpus.py`（BL 调用点扫描 / 语料结构统计）

**最终状态（2026-11-08）**：mua **A 级闭合**（Round-1 9/9 + A 窗 90/90 + F 窗 4/4 = **94/94 逐字节**）；d **A 级闭合**（**3/3 逐字节**，level=6，两个 launch）；**vd A 级闭合**（**35/35 逐字节**，公式见 `docs/VD_PURE_9_54.md`，msg=body.d ASCII、seed=body 构建秒、与 s1 同一 token gen）；cfg blob 与 Xy-Ter-Str/96B token 仍为 B/C，无 pure 依赖。

---

## 1. mua 头值：结构与算法（A）

`x-mini-mua` = `base64url(JSON) + "." + base64url(blob) + "."`（**末尾还带一个分隔点**，1636/1636 语料成立）。
头名字符串 `x-mini-mua` @VA 0x11633b9ff（__RODATA），无直接 ADRP+ADD 引用（经运行期表拼接，docs ENDPOINT_MAP:135 同结论）。

### 1.1 第一段 JSON（A）

1636 条全样本回归结果：

| 项 | 实测 |
|---|---|
| 键集 | `a,c,i,k,m,n,o,p,s,u,v`（1218 条） / `a,c,i,k,m,n,o,p,s,v`（418 条，无 `u`） |
| 键序 | 严格字典序（nlohmann `std::map` 语义） |
| 类型 | `c`,`i` = int；其余全 str（`m` 是 13 位毫秒字符串） |
| `a` | 恒 `ECFAAF02`（@VA 0x115cf56f4，xref 精确两处 0x10359f9f4 / 0x1035aa810） |
| `i` | 恒 2 |
| `p` | 恒 `"i"` |
| `v` | 恒 `"2.2.42"`（二进制中无该 cstring，来源待查，见 §7） |
| `k` | 64 hex = X25519 会话公钥（per-launch） |
| `s` | 32 hex = 16B 盐（per-launch） |
| `n` | 32 hex（每请求） |
| `o` | 22 字符 b64url = 16B 随机，含 `-`/`_` |
| `m` | 13 位 ms 字符串 |
| `u` | 40 hex = 20B install/uniform id（per-launch，个别 capture 出现 2 个） |
| `c` | 每请求递增，步进 2 为众数（1281 步；4 步 124 次；其余为交错/跨 capture 噪声）；c 奇偶不守恒 |
| 编码 | **base64 无 `=` 填充**（1636/1636） |

### 1.2 第二段 blob（A）

- 编码：**URL-safe base64，无填充**（字符集仅 `A-Za-z0-9-_`；这是相对 9.45 的差异，见 §6）。
- 明文：**env JSON 字节**（由上层运行期采集，键名动态 `@"x%ld"`，见 SIG_WHITEBOX §9-9）。
- 变换链（静态定死）：`zlib.compress(env, level=-1)` → `PKCS7(16)` → `AES-128-CBC(key=ss[:16], iv=ss[16:])` → `base64url(no pad)`。
  - zlib：`0x10358eedc`，`deflateInit_(strm, -1 /*Z_DEFAULT_COMPRESSION→6*/, "1.2.12", sizeof(z_stream)=0x70)`，zlib 版本串 @VA 0x1164999e6。
  - PKCS7：`0x10358f49c`（`len % 16` 补 `16-rem` 个补长字节）。
  - AES-128-CBC：`0x10358f578`（自实现/平坦化 dispatcher，非 CommonCrypto；`_CCCrypt` 真实调用点只有 0x10a7a6274 / 0x10b3b5240，与本链无关）。
  - base64：`0x10358f490`。
- 长度：blob raw 全样本 {160:60, 176:54, 208:273, 224:59, 368:36, 400:146, 416:361, 432:14, 448:623, 464:10}，**全部 16 倍数**；b64 长度 {214,235,278,299,491,534,555,576,598,619} → raw 单射。
- 大小与启动状态强相关：zero/consent 类 → 160/176/208/224（env ≈2KB 档）；probe5/6、relogin2、restore_verify → 400/416/448/464（env ≈6.5KB 档）；relogin3 → 160/176；gate_recover → 208/224。
- 缓存语义：`0x1035cc790` 内的密文缓存（全局 `0x114f0e000+0xe40` 上次 ms、`+0xe48` 缓存 std::string，TTL 0x3e8=1000ms）只覆盖 sign core 走的路径；实测同 capture 同秒 1235 对里 910 对 blob 相同、325 对不同，且 1636 条 mua_full 全唯一 → **不能把 blob 当每秒不变量**。
- 组装点：请求/头值封装函数 `0x10359cc74`（栈 0x830，平坦化 `br x8` 经 `0x114728c40` 表）内 `hex32(0x11472671e, 0x20)`（=mua.k hex）后 `bl 0x1035ca664`（第二段加密封装）；`0x1035ca664` 的入参 x0/x1 = JSON std::string，sret x8 = b64 结果。

### 1.3 会话材料与白盒 X25519（A）

`0x1035caa90` 是 `std::call_once` 包装，真体 `0x1035cab4c`：

1. `arc4random_buf(0x114f0e000+0xc69, 0x10)` → **mua.s（16B 盐）**；
2. `arc4random_buf(0x114f0e000+0xcb8, 0x20)` → **session_priv（32B）**；
3. `0x103607844(priv, 0x1156b89d0 /*X25519 基点 09||00*31*/, 0x11472671e)` → **mua.k**；
4. `0x103607844(priv, 0x1156b89f0 /*PEER_PUB*/, 0x114726747)` → **key||iv（32B）**；
5. `strb 1 → 0x114f0e000+0xc40` 初始化标志。

- `0x103607844` = **白盒 X25519 标量乘**（A 级，clamp 指令定名：`and w8,w8,#0xf8` 清低 3 bit；`bfxil w9(=0x40),w8,#0,#6` 置 bit254/清 bit255）。调用者 5 处：0x101b2349c（XYSS sharedSecret 链）、0x1035cabe8、0x1035cac00（mua init 两次）、0x1035ee354、0x1035ee368 → **mua 与 shield 共用同一白盒 X25519**。
- PEER_PUB `c9b68adc9a607bd108c7b7bba0dd6b5a9eba716fb6027b52c861b838cae63637` @VA 0x1156b89f0（file 0x14f3c9f0），全文唯一，9.54 未换代。
- 常量：`0x1156b89c0` = 16B 置换 `1d04150e051a0b1c07180d1e01101114`；`0x1156b89d0` = `09`+31×00 基点；`0x1156b89f0` = PEER_PUB，其后紧跟 cstring `"St12length_error"`。
- `0x11472671e`（mua.k）/`0x114726747`（key||iv）在 __DATA，文件值为 0x00，纯运行期写入。

### 1.4 谱系表（mua）

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| `a` | 静态常量 | `ECFAAF02` @0x115cf56f4 | 全局 | 1636/1636 一致 |
| `i` | 静态常量 | 2 | 全局 | 1636/1636 |
| `p` | 静态常量 | `"i"` | 全局 | 1636/1636 |
| `v` | 静态常量（来源待查） | `"2.2.42"` | 随 SDK 版本 | 1636/1636 |
| `c` | 本地计数器 | 每 sign 请求 +2（少数 +1/+3 因交错） | app 进程内 | 步进 2 占 1281；纯算可任填，不作对拍字段 |
| `m` | 本地时间 | `chrono::now` ms（`0x1035dc9fc`） | 每请求 | 13 位 |
| `n` | 本地随机 | 32 hex（arc4random/SecRandom 16B） | 每请求 | 32 hex |
| `o` | 本地随机 | b64url(16B 随机)，无填充 | 每请求 | 22 字符含 `-_` |
| `k` | 派生 | X25519(priv, 基点)，priv=arc4random 32B（glob+0xcb8） | per-launch | 43 captures 各仅 1 个；与 prb d 内 32B 逐字节同（11/11） |
| `s` | 本地随机 | arc4random 16B hex（glob+0xc69） | per-launch | 43 captures 各仅 1 个 |
| `u` | 服务端下发（透传） | profile 接口 `data.u`，40 hex | per-launch | 1218/1218 形态一致；个别 capture 2 值 |
| blob | 派生（本地） | AES-128-CBC(K=X25519(priv,PEER_PUB)[:16], IV=[16:], PKCS7(zlib(env_json, level=6))) | 每请求（受 1s 缓存影响） | 结构 1636/1636 + **逐字节 94/94**（9/9 + 90/90 + 4/4，两个 launch，level 6；`verify_roundtrip.py` / `verify_d.py --a-window`） |

---

## 2. `d`（register / profile 体字段）（**A：dynamic A 窗已闭合**）

> **2026-11-08 定案（dynamic A 窗 + F 窗，A 级）**：`d = urlsafe_b64( AES-128-CBC(key=ss[:16], iv=ss[16:], PKCS7(zlib(env_json, level=6))) )`，
> `ss = X25519(session_priv, PEER_PUB)` —— **与 mua 第二段同一把 key/iv、同一封装管线**，只是明文为更大/更小的 TI env。
> **逐字节对拍 3/3 PASS**：A 窗 profile 5,008B→9,545B env；F 窗 register 512B→849B env、profile 5,312B→10,103B env（`oracle/d_corpus.jsonl` 1/1 + F 窗 2/2，均为 `reencrypt == 原 d_b64`，zlib level 全部判定为 6）。
> register d 的 512–592B 是 env 长度差异，**不是 RSA 段**。本文 §2.2 中"RSA/hybrid/provider"分支已降级为**已排除或未参与 d 主链**（详见 §2.2c）；纯算实现见 `pure/d.py::encrypt_d(shared32, env_json, level=-1)`。

### 2.1 结构（A）

| 端点 | d raw 长度（全样本） | 编码 | 熵 | mod16 |
|---|---|---|---|---|
| `/api/v1/register/ios` | 512×1, 560×5, 576×1, 592×4 | **urlsafe base64 无填充** | 7.59–7.68 | 0 |
| `/api/v1/profile/ios` | 4976, 5056, 5184×2, 5200×2, 5216, 5248, 5264×2, 5280×3 | urlsafe 无填充 | 7.96–7.97 | 0 |
| `/api/v1/prb/ios` | 恒 92 | 标准 base64 无填充（123 字符） | 5.75–6.03 | —（明文结构） |
| `/api/v1/cfg/ios` | 无 d | — | — | — |

注意：`oracle/asrnote_corpus.jsonl` 的 `d_len` 字段与解码 raw 长度不一致（例 d_len=570 而 b64 790→raw 592），**验收一律以 urlsafe 解码后的 raw 长度为准**，`d_len` 只当元数据。

### 2.2 明文与加密链（**A：dynamic 已闭合**）

- **定案**：`d` 与 mua 第二段走**完全相同的 native 管线**（`0x10358eedc` zlib → `0x10358f49c` PKCS7 → `0x10358f578` AES-128-CBC → `base64_encode(data, true, false)` = urlsafe 无填充），key/iv = 会话 `ss = X25519(priv, PEER_PUB)` 直切（`0x114726747` / `+0x10`）。差异仅在：①明文是更大的 TI env（profile 9,545B vs mua 293B）；②d 的 base64 走 Lua `base64_encode` 布尔开关（urlsafe + 去填充），与 mua 装配器 0x10358f490 等价输出。
- 明文按 9.45 同族为 **env JSON（`ti_env` / `__ti_collect__` 产物）**，9.54 env 键名运行期动态构造（`@"x%ld"`），静态无法枚举，故 `pure/d.py` 以 env_json 显式入参（与 mua 一致）。
- 加密实现点复用同一条管线：`0x10358eedc`（zlib）→ `0x10358f49c`（PKCS7）→ `0x10358f578`（AES-128-CBC）→ `0x10358f490`（b64）/ Lua `base64_encode`。
- **zlib level**：native 侧调用 `0x10358eedc` 时 w1=-1（→ 6，mua 第二段已 9/9 字节验证）；d 的 level 用 `scripts/mua/verify_d.py` 对 oracle 解出的压缩流逐 level 重压定死（level 0–9 自动判定）。
- **AES 调用点全量扫描（4 处，A）**：
  - `0x1035ca6a8`（函数 0x1035ca664，mua 第二段）key = `0x114726747`、iv = +0x10；
  - `0x1035cc850` 与 `0x1035ccce4`（同一函数 0x1035cc6fc 内两块，缓存 env 密文 / 兄弟块）key 亦 = `0x114726747`、iv = +0x10；
  - `0x1035ee490`（函数 **0x1035ee3ac**，Lua 绑定 `aes`）key 来自 **material provider**：`0x1035f212c(obj, slot1, &len)` 取明文、`0x1035f212c(obj, slot2, &len)` 取 32B key||iv（校验 ==0x20，否则 Lua error "aes key"）、`0x1035f02bc(obj, slot3)` 决定是否 PKCS7，校验明文 len%16==0（否则 "invalid aes data size"），AES 后经 `0x1035f0534` **输出裸密文 VM 字节串（不做 b64、不做 zlib）**。
  ⇒ 静态上，**除 0x1035ee3ac 外所有 AES 站点都用会话 shared_secret**；0x1035ee3ac 是 Lua 侧"外部 key32 + 裸密文"的通用封装（d 的 Lua 主线可能先 zlib 再调它再 b64，动态已证 key 就是 ss）。
- 9.45 纯算参考（`projects/xiaohongshu/scripts/xhs_device.py::_enc_d`）：`b64url(AES-128-CBC(aes_key,aes_iv,PKCS7(zlib(json.dumps(env,separators=(',',':'),ensure_ascii=False),9))))`，其中 `aes_key/aes_iv = X25519(session_priv, PEER_PUB)` 直切 → **9.54 结构完全同构**（差异：zlib level 9→6、b64 urlsafe 一致）。
- ~~d 不是 mua 第二段那条 AES 站点的直接产物~~（早期反证，已被 dynamic 修正）：`0x10358f578` 的 4 处 BL 中 3 处用会话 key，d 的实际封装点在 Lua 模块/TA 字节码内（间接调用），所以静态 BL 清单里"看不到 d"，但 key 仍是同一把 ss。
- **d 的 AES/key 假设实测排除（A 级反证，已被解释）**：以 asrnote 24 条 register/profile 为样本，`key = generate_key(k) = X25519(K2, X25519(k, K1))` 试 5 种 AES 配置 → 0/24；再按 raw[256:]、raw[:-256]、raw[128:] 切分重试 → 仍 0/24。**原因已查明**：key 是 ss 不是 generate_key(k)（m00905 实测）。
- **d key 材料穷举（A 级反证，`scripts/mua/try_d.py`）**：35 条带 d 记录 × key 候选 {generate_key, SHA256(generate_key), SHA256(mua.k), ek/nk/tk} × 切分 × IV × AES-128/256 → zlib 解压 0 命中。**原因同上**：候选集合里没有 ss（ss 需要 priv，抓包得不到，必须动态）。
- **`base64_encode`(0x1035ee634) 语义（A，恰好解释 d 的编码形态）**：arg1=数据 → `[NSData dataWithBytes:length:]` → `[data base64EncodedStringWithOptions:0]`（**标准字母表 + 填充**）→ 拷入 std::string；**arg2 为真**时逐字节把 `'+'`→`'-'`、`'/'`→`'_'`（0x1035ee710–0x760 的 0x2b/0x2f 比较与 0x2d/0x5f 赋值循环）= **urlsafe**；**arg3 为假**时进入 0x1035ee7c8–0x1035ee824 的**去填充循环**（末字节 == `'='`(0x3d) 就长度减一、写 0、回跳，直至末尾非 `'='`）= **无填充**；最后 `0x1035f0534` 压回 VM 并 `return 1`。⇒ Lua 侧 `base64_encode(data, true, false)` 正好产出 **urlsafe 无填充**（d 与 mua 第二段同形态），是"d 由 Lua 脚本产出"的 API 级直接线索。

### 2.2b 9.54 内嵌 Lua TI 证据引擎与 `__ti_lua_rsa__`（A）

- 二进制内嵌 **Lua 5.4 + 自研 VM（xvm）**：`__ti_collect__`@0x115cfa0d9（唯一代码 xref **0x1035ec678**，引擎执行点）、`TILuaEvidenceV1`@0x115cf5509（0 代码 xref，疑数据标签）、`vmp.sign`/`vmp.data.collect`/`get_ta_type`/`reader_TA_native` 的 xref 全在 **0x101a19980–0x101a19a6c**（Swift TA reader 桥）。
- **native import 表（A，chained-fixup 解析）**：地址 0x1113d4e48 起为 `{const char* name, void* fn}` luaL_Reg 数组，11 项：
  `rsa_make_key`→0x1035ee170、`generate_key`→**0x1035ee310**、`aes`→**0x1035ee3ac**、`aes_decrypt`→0x1035ee4fc、`base64_encode`→0x1035ee634、`base64_decode`→0x1035ee864、`hex_encode`→0x1035eeaac、`md5`→0x1035eeb40、`requestHttp`→0x1035eecac、`unix_million`→0x1035ef4a0、`inChina`→0x1035ef4e8（表在 __DATA_CONST，指针是 rebase fixup，故 adrp+add/BL 全不可见）。
- **Lua 模块 `__ti_lua_rsa__`（注册代码 0x1035ed180 起）**：模块表字段 = `__gc`/`__close`/`encode_public_key`/`decrypt`/`__index`/**`crypt`**→0x1035ed9e0/**`hybrid`**→0x1035eec6c；其中 `crypt()` 返回上表 8 个原生 crypto 函数的子表（`lua_createtable(0,8)`+`luaL_setfuncs`），`hybrid()` 返回 {requestHttp, unix_million, inChina} 子表。
- **`generate_key`(0x1035ee310)**：`A = X25519(clamp(mua.k@0x11472671e), K1@0x1156b9952)`；`B = X25519(clamp(K2@0x1156b9972), A)`；把 B(32B) 压入 VM。常量 K1=`eb40d159…273833`、K2=`8133ddc5…9e308b`；0x1156b9940 处为 `00 30 0d 06 09 2a864886f70d010101 05 00 00 00`（1B+DER rsaEncryption AlgorithmIdentifier），紧随 `hybrid\0`、`ios\0`。→ per-launch 确定值（输入只有 mua.k 与静态常量），**不是 d 的 key（已 0/24 反证）**，用途待定（疑与 RSA 密钥包裹/会话密钥派生有关）。
- **`aes`(0x1035ee3ac)**：见 §2.2 第 3 处调用点（data + key32 + pad → 裸密文）。
- **`rsa_make_key`(0x1035ee170) 语义（A，stub 岛链解析）**：`bl 0x1035f23ac(L,1)` 取 Lua 参数 → 构造属性字典后调 `0x107d9be04` = **`_SecKeyCreateRandomKey`**（岛 0x107d9be04→`b 0x10fbaaf00`→imports 表 `_SecKeyCreateRandomKey`）→ 成功后 `0x107d9bdf8` = **`_SecKeyCopyPublicKey`**（0x10fbaaedc）→ `malloc(0x10)` 存 `{SecKeyRef, 公钥Ref}` 返回。⇒ **每次调用现生成一对临时密钥**（不是加载内嵌 RSA 公钥）；同表另有 `_SecKeyCreateSignature`(0x10fbaaf0c)。解析法可复用：`b <__stubs 0x10fba241c..0x10fbafee0>` 岛 → `binary_analysis/imports_9_54.txt` 按 `0xADDR` 反查符号名。
- **TA 桥 = 脚本/字节码模块加载器（A 字符串 + B 推断）**：0x101a19980–0x101a19a6c 是重度平坦化（OLLVM 风格 `br x8` 状态机）函数，内部对表 `reader_TA_native`/`vmp.sign`/`vmp.data.collect`/`get_ta_type` 做 strcmp/strncmp（例 0x101a19a20 用 `0x115cfbf72="vmp.data.collect"`、len 0x10；0x101a19a6c 用 `0x115cfbf3a="vmp.sign"`、len 8）；同串池还有 `no sub module reader to load %s`、`found circular dependency on %s`、`module_destroyer_cb`、`bytecode_destroyer_cb`、`com.tiny.keys.%@`、`com.tiny.keys.bio`（Keychain 服务名，模块解密密钥候选）。VA 0x115cf67d7 处存在 **14,444 字符（10,832B、熵≈8）的 base64 blob**，紧邻 `com.tiny.keys.*`。⇒ `vmp.sign`/`vmp.data.collect` 是**运行时加载的子模块（字节码）**，env/d 的生产逻辑在模块内，静态不可见 → 只能动态 hook 加载器与 Lua native 绑定。
- **RSA-2048 材料**：二进制内 SPKI@VA 0x1155e3218（`30 82 01 22 30 0d 06 09 2a864886f70d010101 05 00 03 82 01 0f 00 …`）、PKCS#1@0x1155e3230（`30 82 01 0a 02 82 01 01 00 …`）；__LINKEDIT 另有 3 份副本（0x11823edc1/0x11823f1ea/0x11823f61a）。OAEP OID 2 处（0x1155c5c92、0x11593e1bc）。
- ~~hybrid 分布假设（B）~~ **已排除（2026-11-08 dynamic A 窗）**：曾假设 `d = RSA-2048 段(256B) + AES-CBC 段`，尺寸上确实可解释全部实测长度；但动态已证实 d 用 **ss 直切 + AES-128-CBC** 完整解密（profile 5,008B → 9,545B env），无 RSA 段。RSA 材料、`rsa_make_key`（每次现生成 SecKey）、`generate_key`、Lua `crypt`/`hybrid` 表**未参与 d 主链**，标为"候选其它用途"（疑与 shield/上报/其它接口相关），不再投入。
- 0x103591eb8（ObjC `+[TITiny securityEncrypt:]`）→ 0x1035ca904（Swift witness `br x8`）→ 惰性单例 0x1035ca764 + protocol 方法 `br x3`；probe6 实测 securityEncrypt 0 调用 → **不是 d 的热路径（已排除）**。

### 2.2c 排除表：d 的候选假设与判据（2026-11-08）

| 假设 | 判据 | 结论 |
|---|---|---|
| d = 裸 AES(generate_key(k)) 输出 | 24 条 × 5 配置 × 3 切分 → 0/24 PKCS7 合法 | **排除** |
| d = AES(ek/nk/tk 等 S 链输出) | 35 条穷举 try_d.py → zlib 0 命中 | **排除** |
| d = RSA-2048 段 + AES 段（hybrid） | 动态 ss 解密成功且长度吻合 AES 段全量 | **排除** |
| d = Lua `__ti_lua_rsa__.crypt` 产 hybrid RSA 包裹 | 同上；crypt 表函数未被 d 调用 | **排除**（候选其它用途） |
| d = TA/VMP lane collect 产物 | 动态 d 明文即 TI env（`__ti_collect__` 产物），但封装是 native 会话 AES 族 | **部分成立但非封装层**：env 生产在 TA/Lua，**封装 = native AES(ss)** |
| d = `+securityEncrypt:`（Swift witness） | probe6 实测 0 调用 | **排除** |
| d = **AES-128-CBC(key=ss[:16], iv=ss[16:], PKCS7(zlib(env,-1))) + urlsafe b64 无填充** | 动态解出 9,545B env；pure/d.py 实现同构；待 d_corpus N/N 字节对拍 | **成立（A 级）** |

### 2.3 prb 的 d：92B 二段容器（A，已纠正早期 TLV 模型）

实测 11/11（probe5/probe6/spawn/spawn_regbase/zero/zero_relaunch/gate_recover/relogin2/restore_verify_final/restored_verify/second_plain）：

```
[u32 BE tag][u32 BE len1][payload1 (len1)][u32 BE len2][payload2 (len2)]
```

- 两个 payload 固定为 {32B **mua.k**, 48B 未知材料}；第二段**只有 len 没有 tag**；总长恒 92B。
- `tag=0` → mua.k 在前（probe5 / spawn / spawn_regbase / zero_relaunch / restored_verify）；
  `tag=1` → 48B 在前（gate_recover / probe6 / relogin2 / restore_verify_final / second_plain / zero）。
- 32B 段与同 capture 的 `x-mini-mua` 头内 `k` **逐字节相同（11/11）**。
- dvf/gch 的 `d` 为同族 92B（`00000000 00000020 <mua.k 32B> 00000030 <48B>`）。
- 48B 段语义未解（疑为服务端材料或时间/证书片段，见 §7）。

### 2.4 `vd`（A）

- **vd 已纯算闭合（2026-11-08，A 级 35/35 逐字节，详见 `docs/VD_PURE_9_54.md`）**：
  `vd_b64 = std_b64_pad(00 || LE32(ctr) || token_gen(msg = body["d"] 原字符串 ASCII, ctr, seed = body 构建 epoch 秒))`；
  `token_gen` 与 `x-mini-s1` 同源（`0x101a7322c`，本地 VM 解释器 `scripts/devirt/s1_pure.py`）。
  验证脚本 `scripts/mua/verify_vd.py`，结果 `artifacts/mua954/vd_pure_verify.json`（n=35, ok=35）。
- 35/35 请求带 vd：raw 恒 **62B**；外壳 `00 <ctr 1B> 00 00 00 01` + 56B pay56；ctr 范围 3–127。
- **编码实测（asrnote corpus 35/35，逐字符扫描）**：长度为 **84 字符**、**31/35 含 `+` 或 `/`**、**0/35 含 `-`/`_`**、**35/35 末尾有 `=`** → vd 是 **标准 base64 带填充**（与 s1 头同形态），Lead 已独立复核同一语料并确认（其先前"urlsafe 无 pad"结论作废）。口径统一为：**vd/s1 = std b64 pad=1；只有 mua 两段是 urlsafe 无 pad**。代码侧 `build_vd(..., encode="std")` 默认标准+填充，`parse_vd` 两种字母表都接受（容错），并返回 `encoding` 字段。
- **vd.pay56 ≠ s1.pay56（Lead 实测 35/35 不同）** → vd 不复用 s1 的 pay；两者是**同一 producer（token gen 0x101a7322c）以不同 msg 各生成一次**（vd 的 msg = body.d ASCII，s1 的 msg = P1）。`pure/d.py` 保留外壳 pack/unpack + `build_vd(ctr, pay56)` 显式入参接口；pay56 的实际来源由 `scripts/mua/verify_vd.py` 的公式给出。
- **seed 容错**：vd 在 body 构建秒生成，抓包请求 ms 可能晚 1 秒 —— 实测 27/35 用 `ms//1000`、8/35 用 `ms//1000−1`（复现按 {0,−1} 依次尝试）。
- **计数器关系**：`vd.ctr` 全局递增、生成顺序 vd 先 s1 后；`s1.ctr − vd.ctr ∈ {1,2,4,5}`（本次复算 35/35 落在此集合；此前只报 31/35=1 的表述过窄）→ 建模为 `s1_ctr = vd_ctr + k, k∈{1,2,4,5}`，body 构建与头签名之间被其它 sign 操作推进。
- s1 头恒 84 字符标准 b64（=62B raw），与 9.45 `pack_s1_blob(ctr,pay56)` 同构（`LE_u16(ctr*256) + 00000001 + pay56`）。

### 2.5 谱系表（d / prb-d / vd）

| 字段 | 来源 | 算法/结构 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| register/profile `d` | ①纯算 | `urlsafe_b64(AES-128-CBC(ss[:16], ss[16:], PKCS7(zlib(env_json, 6))))`，`ss = X25519(session_priv, PEER_PUB)` | per-request；绑定 launch 会话私钥 + 当次 env（内容随采集变化） | **逐字节 3/3 PASS**（A 窗 profile 5,008B→9,545B；F 窗 register 512B→849B、profile 5,312B→10,103B，level 全=6）；结构 35/35 PASS |
| `d` 的 env 明文 | 本地生成（TI 采集） | `__ti_collect__`（Lua/TA 证据引擎）产出 `{"x<idx>":…}` 键值；运行期采集 | per-request（实测样本 293B / 849B / 9,545B / 10,103B 多档） | env 由 oracle 提供；pure 以显式入参，不重建 |
| `d` 的 key/iv | 派生 | `ss = X25519(clamp(session_priv), PEER_PUB)` 直切 `[:16]`/`[16:]`，与 mua 第二段同 | per-launch | priv→ss 复算命中；level 6 已在 mua 侧 9/9 |
| prb `d` | ①纯算（非加密） | `b64std_nopad([u32 tag][u32 len1][32B mua.k][u32 0x30][48B])`（tag=1 时 48B 在前，无第二个 tag） | per-request；绑定当次 mua.k | 11/11 结构 + 内嵌 mua.k 与头 k 逐字节一致（`verify_d.py --structure`） |
| prb `d` 的 48B 段 | 本地生成/未知 | 内容未解（熵高） | per-request | 未解（§7-4） |
| vd 外壳 | ①纯算 | `b64std([00][ctr 1B][00 00 00] + out57)`；raw 恒 62B；`out57=01||pay56` | per-request；ctr 全局递增（body 时刻） | **35/35 逐字节**；外壳 `00 <ctr> 00000001` |
| vd pay56 | ①纯算（token gen `0x101a7322c`） | `out57[1:57]`，`out57 = token_gen(msg=body.d ASCII, ctr, seed=body 构建秒)`；与 s1.pay56 独立（0/35 相同） | per-request | **35/35 逐字节**（`scripts/mua/verify_vd.py`）；ctr 关系 `s1.ctr − vd.ctr ∈ {1,2,4,5}` |
| `s1` 头 | 派生 | `b64std(LE_u16(ctr*256) + 00 00 00 01 + pay56)` | per-request（签名时刻 ctr） | 47/47 std b64 pad=1；与 vd 同 producer |

---

## 3. cfg blob（B，未闭合）

- cfg 请求无 d；cfg 响应 `data` 10.4KB、熵 7.98、无 zlib 头 → **不是 zlib 密文族**（9.45 的 `try_decrypt_cfg` 先试会话 AES 再裸 zlib，9.54 未验证）。
- 9.54 侧仅有响应体结构证据，无解密实现点证据 → 列入未解（需 oracle 取 `data` 明文或静态定位消费点 `0x103599bf4` 之后的解析链）。
- **2026-11-08 探测记录（B 级反证）**：F 窗 h2 明文帧手工重组后，cfg 响应 JSON `{"result":0,"success":true,"data":"<b64 13,952 字符>"}` → raw **10,464B（16 倍数）、无 zlib/gzip 头**；用 ss / ss 半段 / `generate_key(k)` / SHA256 组合 × AES-128/256-CBC/ECB/CTR/GCM **全部无合法 unpad、无 inflate** → cfg `data` **不是 mua/d 会话 AES 族**，需独立 oracle（`data` 明文或消费点动态 hook）。

---

## 4. Xy-Ter-Str / 96B token 分型（B/C）

### 4.1 证据链

| 环节 | 证据（VA / 现场） |
|---|---|
| 生产者（材料下发） | `XYSSAccountSskClient +createRequestWithError:` imp 0x101b2221c（`@24@0:8^@16`）出客户端公钥；`+acceptResponseAndStoreWithClientPublicKeyBase64:encryptedSskBase64:completion:` 0x101b22598 / 4 参变体 0x101b226a4 收 SSK |
| 解密 | `XYSSX25519KeyExchange +sharedSecretWithServer:error:` 0x101b2370c（调白盒 0x103607844）；`+decryptSskWithPrivateKey:encryptedSsk:error:` 0x101b237bc（AES-GCM 解 32B SSK；串 "ssk must be 32 bytes" / "encryptedSsk authentication failed" / "X25519 shared secret is all zero"） |
| 存储 | Keychain：`xy_sc_sh_sid_ssk_v3`、`com.xingin.sd.kc`、`com.xinying.kysvc.tk[.v16]`、`com.xingin.shield.account-ssk[.pending]`、`com.xingin.shield.x25519`；子键 `ss_handle/sec.ctx.str/sec.ctx.ky/sec.ctx.info/sec.pkg.payload` |
| 消费者（产 Xy-Ter-Str） | `XYSSHandle +reqAuthorityWithHeaders:request:bodyData:` imp 0x10006eacc；实例封装 `XYSSHandleWrapper -reqAuthority...` 0x1000d03d0 → thunk 0x107cc6c60→0x10f9e26bc→0x10ff1e0c0（静态无算法体） |
| 现场值 | currentToken **b64 128 字符 → 96B**（e23e9910…747d47）；storedSsk b64 44 → **32B**（bbf5431e…73cec6）；storedSidSskPair = **null** → 走 legacy SSK 模式 |

### 4.2 分型结论

| 字段 | 分型 | 依据 |
|---|---|---|
| 96B token | **③ 服务端下发（透传）为主**：由 XYSS `acceptResponse...` 解出并写入 `com.xinying.kysvc.tk[.v16]`，请求侧只由 `+setToken:` 设置 | 存储/读取点在 Keychain 与 XYSS 类，算法体在服务端；`currentToken` 只是读出 |
| 32B SSK | **① 本地可解封（算法可纯算）**，但**材料来源 = ③**：X25519 白盒共享 + AES-GCM 解封；客户端持私钥（`com.xingin.shield.x25519`） | 0x101b2370c/0x103607844/0x101b237bc A 级；私钥是否 SE/Keychain 可导出待定 |
| Xy-Ter-Str | **① 本地生成**（输入 headers+request+bodyData + 已存 SSK/token），但**实现点在 Swift witness/thunk 链，静态不可达** → 交付上归"**待动态的本地计算**"，不列入 pure 纯算 | 0x10006eacc 类方法 + 0x1000d03d0 thunk；无算法体字节 |

⇒ 对 pure 交付的边界：**token / Xy-Ter-Str 不进入 pure 包**；`pure/` 只覆盖 mua/d/vd 的字节变换。Xy-Ter-Str 若要纯算，须先动态拿 (headers, request, bodyData, ssk, token) → (Xy-Ter-Str) 输入输出对，再定位 witness 实体的实现类（0x10ff1e0c0 目标）。

---

## 5. 验证矩阵

| 验证项 | 方法 | 结果 |
|---|---|---|
| 密码学路径回归（9.45 向量） | `pure/mua.py::selftest`：priv2=0c13f856…9f60ff → k2=365262c8…66d823、key2=fc460c49…294e5d、iv2=e930ba9a…e9fa1f | **PASS**（nacl/X25519 与 9.45 完全一致） |
| mua 组装往返 | env→build_mua→decode_mua→decrypt 回 env；同输入逐字节一致；尾部点；键序 | **PASS 11/11** |
| d/vd 编解码 | urlsafe 无填充；raw 16 倍数；解密回明文；prb 92B 双 tag；vd 62B/外壳/ctr | **PASS 13/13**（`pure/d.py`） |
| sign 语料结构回归 | `scripts/mua/verify_mua.py`：1636 条 mua_full（尾点、3 段、两段无填充、第二段 urlsafe、键序、类型、字段长度、blob 16 倍数、b64len→raw 单射、per-capture k/s 恒定、c 步进） | **1636/1636 通过** |
| asrnote 请求结构回归 | 47 请求：d urlsafe 无填充/16 倍数/熵；prb 92B + 内嵌 mua.k 与头 k 一致；vd 62B/外壳/**std b64 pad**；`s1.ctr−vd.ctr ∈ {1,2,4,5}`；`vd.pay56≠s1.pay56` | **通过（35/35 落集合）** |
| d 结构回归 | `scripts/mua/verify_d.py --structure`：register 11 / profile 13 / prb 11，urlsafe、16 倍数、prb 92B 内嵌 mua.k 与头一致、vd std b64 | **PASS**（35/35 带 d 请求） |
| 合计断言 | verify_mua.py | **48577/48577 = 100%** |
| **d 逐字节 oracle（A 级收口）** | `scripts/mua/verify_d.py`：①`oracle/d_corpus.jsonl`（A 窗 1 条 profile）；②`artifacts/oracle_d/F_20261108_1414/d_corpus.jsonl`（F 窗 register+profile 2 条）；③`--a-window`（d+mua 一起）。每条：ss 解 d → 逐 level(0–9) 重压定 level → env → 重算 d 逐字节 | **3/3 PASS**（profile 5,008B→9,545B env、register 512B→849B env、profile 5,312B→10,103B；level 全部=6） |
| **跨 launch 同 ss 校验（F 窗，A 级）** | F 窗 launch：priv=852c9563…、k=570b8eaf86b8d333041fd10eabbaeacf7a1b27d01ede7cdb0796fa95c6807f00f、ss=625f5c92…；同窗 d 2/2 与 mua 4/4 都用同一 ss 解开并重加密逐字节 | **PASS**（d 2/2 + mua 4/4，`verify_d.py --a-window` 一条命令复跑） |
| **mua 逐字节（跨 launch）** | `verify_roundtrip.py`（Round-1 9/9）+ `verify_d.py --a-window`（A 窗 90 条 + F 窗 4 条 blob 解→重加密） | **94/94 ALL PASS**（A 窗 priv=3bd8ba76…→k=da48a829…、ss=09d6c8e2…；F 窗 k=570b8eaf…、ss=625f5c92…；均独立复算命中） |
| **mua 逐字节 oracle（A 级收口）** | `scripts/mua/verify_oracle.py` / `verify_roundtrip.py`：priv→k/shared、解真 mua blob、重算 mua | **9/9 PASS**（Round-1 A 窗） |

复现命令（项目 venv）：

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\xiaohongshu_9_54
..\..\.venv\Scripts\python.exe pure\mua.py
..\..\.venv\Scripts\python.exe pure\d.py
..\..\.venv\Scripts\python.exe scripts\mua\verify_mua.py
..\..\.venv\Scripts\python.exe scripts\mua\verify_d.py oracle\d_corpus.jsonl
..\..\.venv\Scripts\python.exe scripts\mua\verify_d.py --a-window
..\..\.venv\Scripts\python.exe scripts\mua\verify_d.py --structure
..\..\.venv\Scripts\python.exe scripts\mua\verify_roundtrip.py
..\..\.venv\Scripts\python.exe scripts\mua\verify_oracle.py oracle\<snapshot>.jsonl --verbose
```

---

## 6. 相对 9.45 的差异（实证）

| 项 | 9.45 | 9.54 | 证据 |
|---|---|---|---|
| mua 第二段编码 | 标准 b64（`+/=`） | **URL-safe base64 无填充**（仅 `-_`） | 1636/1636 字符集扫描 |
| zlib level | 9（`mua_crypto.compress_env` 写死 9） | **-1 → 6（Z_DEFAULT_COMPRESSION）** | 0x10358eedc 传 `w1=-1`、版本串 1.2.12；**oracle 已定案：level 6 → 9/9 逐字节、level 9 → 0/9；d 3/3 亦 level 6** |
| 第二段长度 | 固定 416B（env97 6577B） | 160–464B 多档，随启动状态（env ≈2KB / ≈6.5KB 两档） | sign 语料分布 |
| prb d | 旧文档视为"32B 随机" | **92B 二段容器，内嵌 mua.k** | 11/11 |
| d 编码 | 旧实现 `b64url` 无填充（同族） | urlsafe 无填充（同）；长度随状态 | asrnote 35 请求 |
| vd | 62B 外壳+56B pay；ctr 关系 | 同构；31/35 成立，4 例外差值 2/4/5 | asrnote |
| AES 实现 | Python 侧标准 AES | 二进制内**自实现/平坦化 AES 0x10358f578**（无 CCCrypt） | 静态 |
| X25519 | Python nacl `crypto_scalarmult` | **白盒 X25519 0x103607844**（mua 与 shield 共用） | 静态 clamp 指令定名 |
| mua 第二段缓存 | 无 | 1s TTL（glob+0xe40/+0xe48，仅 sign core 路径） | 0x1035cc790 反汇编 + 1s 配对实测 |
| d_len 语义 | — | corpus `d_len` ≠ 解码 raw 长度，须以解码为准 | 实测 |

---

## 7. 未解清单（字段粒度）

1. **env_json 内容（mua 第二段 / register d / profile d 的明文）**：键名运行期动态构造（`@"x%ld"`），采集值随设备/时间变化。pure 以显式入参交付；**纯算不重建 env**。已取得样本：mua 293B（pre-login）、register 849B、profile 9,545B/10,103B；zlib level=6 与序列化（紧凑 JSON、无 ensure_ascii 转义）均由重算逐字节验证。
2. ~~**d 的 key/明文归属**~~ **已闭合（2026-11-08 dynamic A 窗，A 级）**：d = `urlsafe_b64(AES-128-CBC(ss[:16], ss[16:], PKCS7(zlib(env,-1))))`，与 mua 第二段同 key/iv；profile 5,008B→9,545B env 实测解密成功。此前 `generate_key`/S 链/RSA/hybrid/securityEncrypt 假设均已排除（§2.2c）。**残留字段级未知**：d 的 env 明文字节本身（运行期采集，不可静态重建）与 d 的 zlib level（待 d_corpus 逐 level 定死，默认 -1/6 与 mua 一致）。
3. **`"2.2.42"` 的静态来源**：二进制无该 cstring，`v` 值可能由版本常量拼装/服务端下发，待查（不影响字节还原，可显式入参）。
4. **prb/dvf d 的 48B 段语义**：11/11 长度固定、熵高；是否服务端材料/时间戳/证书片段未知。
5. **cfg 响应 `data`（10.4KB）**：无 zlib 头、熵 7.98，解密/消费点未定（候选消费点 0x103599bf4 之后的解析链）。
6. **`__ti_lua_rsa__` 各 native 函数的具体调用者（与 d 主链无关）**：Lua 脚本本体未以文件/明文字节码形式存在于 App bundle，脚本/模块由 TA 桥加载器运行时加载；d 主链已由动态闭合，故此项仅作"未参与 d 主链，候选其它用途"记录，不再动态投入。
7. ~~RSA-2048 材料的用途（若 d 用 hybrid）~~ **d 已排除 RSA 段**；SPKI@0x1155e3218 / PKCS#1@0x1155e3230 与 `rsa_make_key`/`generate_key` 保留为"其它接口候选材料"，不影响 d/mua 纯算交付。
8. **`u`（uniform id）来源接口字段**：profile 响应 `data.u`（透传）已由 DYNAMIC_CHAIN 记录；刷新时机/TTL 未验证。
9. **Xy-Ter-Str witness 实体**（0x10ff1e0c0 目标类）与 96B token 的内部结构：`currentToken` 头值 b64 128 字符 → **raw 96B**（`e23e9910…747d47`），96B 内部字段/分片格式未拆。
10. **Xy-Ter-Str 的 ssk 私钥是否可导出**（Keychain `com.xingin.shield.x25519`，是否 SE 保护）——决定该链"纯算"可行性。
11. **TA 模块载荷/密钥**：VA 0x115cf67d7 的 14,444 字符 base64 blob（10,832B）与 `com.tiny.keys.*` Keychain 服务名的关系未定；模块解密 key 是否来自 Keychain 待动态确认。

---

## 8. 动态 oracle 最小清单（已交 Lead；禁自连设备）

### 8.1 Round-1（已到位，mua 已收口）
1. `0x114f0e000+0xcb8` 32B `session_priv`；2. `0x11472671e` 32B（== k）；3. `0x114726747` 32B（key||iv）；4. `0x114f0e000+0xc69` 16B（== s）；5. 同 launch register/profile d 明文 env JSON + d 原值；6. mua 头原值 + 第二段 env 明文；7. `0x103607844` 每次调用 LR。
→ 结果：mua 已 **94/94 逐字节**（Round-1 9/9 + A 窗 90/90 + F 窗 4/4，两个 launch 的 shared 解→重加密，level 6）+ 结构回归 **48577/48577**（§5）；d 已 **3/3 逐字节**（A 窗 profile + F 窗 register/profile，level 全=6）；`verify_d.py --a-window` 一条命令复跑全部窗口（A: d 1/1 + mua 90/90；F: d 2/2 + mua 4/4）。

### 8.2 Round-2（原 d 归属判定清单；2026-11-08 dynamic 已闭合，下列多数项**不再需要**）
- 已由 dynamic 直接给出 d 的 ss 解密，故 `base64_encode`/`aes`/`rsa_make_key`/`generate_key`/TA 加载器/SecKey 系的 hook 仅保留为"候选其它用途"的背景，无需再跑。
- 仍需要的唯一动态材料：**同一 launch 的 register/profile d 原值 + ss（或直接 env 明文 + level）** → 打包为 `oracle/d_corpus.jsonl`（字段建议 `d_b64/ss_hex/env_json[/plain_hex]`），跑 `verify_d.py` 报 N/N。
- 若后续要追 `__ti_lua_rsa__`/TA 模块用途（非 d），再单独开任务，不在 task-7 交付范围。
