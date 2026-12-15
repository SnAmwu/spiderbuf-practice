# ALGO_KEYSRC —— TMPddId `key_src`（128B）生成算法纯算还原

- 任务：task-9（resume）「TMPddId key_src 128B 生成算法纯算化」
- 执行者：teammate `static-deep`，2026-10-21
- 样本：`projects/pdd/binary_analysis/pinduoduo.1a7428ea6d3d2141.raw`
  （68,003,696 B，arm64，build `202610181455`，sha256 前缀 `1a7428ea6d3d2141`，LC_UUID `a54c3a9e-…`）
- 依赖：**零外部依赖纯算**（`key_src.py` 仅用 Python 标准库；AES 亦为纯 Python 实现）
- 交付：
  - `tools/proto_client/key_src.py` —— 纯算实现（含 selftest / CLI）
  - `scripts/verify_key_src.py` —— oracle 逐字节验证器（可选 `--unicorn` 回放）
  - `artifacts/algo_keysrc/` —— 常量、向量、unicorn 回放、验证报告、反汇编摘录

## 0. 结论（先看这里）

**`key_src` 已 ① 纯算还原，纯离线逐字节验证通过，不再需要设备 oracle。**

```
t1 = time(NULL)                                   # builder 内第 1 次 time()
srand(t1); rand[0..31]                            # Darwin libc Park–Miller
mat32[i] = trunc32( f32( f32(rand[i] / 2^31) * 255.0 ) )          i=0..31
K = mat32[0:16]
data = base64( AES-128-CBC(K, IV=0, PKCS#7(plain)) )

t2 = time(NULL)                                   # builder 内第 2 次 time()（通常 == t1；跨秒时 == t1+1）
srand(t2); rand[0..92]
ps93[i] = trunc32( f32( f32(rand[i] / 2^31) * 254.0 + 1.0 ) )     i=0..92（1..254，非零）
EM = 00 || 02 || ps93[0:93] || 00 || mat32[0:32]                  # 128B，PKCS#1 v1.5 type-2
key_src = RSA-1024( EM ) = EM^65537 mod n                         # 128B big-endian
key     = base64(key_src)                                         # 172 字符
JSON    = {"key":"<key>","data":"<data>"}
```

- **`key_src` 只依赖 (t1, t2) 两个 time(NULL) 秒值，与 plain 内容/长度无关**（unicorn 实测同 seed 不同 plain → key 相同、data 不同）。
- `n` = 二进制 `__TEXT/__const` RVA `0x275dd98` 处固定 128B 大端整数（sha256 `57453e3e…`），`e = 65537`。
- 验证命中：真机全量 oracle **2/2**（key_src/key/data/json 全字节相等）+ 历史 key-only 样本 **5/5**（其中 1 组为 `(t1,t2) = (s, s+1)` 跨秒）+ arm64 unicorn 回放 **2/2** + modulus 来源复核 **1/1 ⇒ `verify_key_src.py` 11/11 全过**。

### 0.1 对既有结论的重要更正

| 既有结论（ALGO_RISK §3.3 等） | 本轮实测 | 说明 |
|---|---|---|
| “已排除 RSA 迹象：builder 内无 BN/RSA/SecKey 调用” | **误判（假阴性）** | builder 自带**内联 bignum 库**（`0x101a201e8` bn_cmp、`0x101a20274` bn_div 等，纯 C 实现，无任何导入符号），并做 1024-bit modexp。`key_src` 就是 **RSA-1024 密文**。 |
| “key_src 与 table/table_rev 无简单关系、属未知强变换 F” | 已解释 | `table` = `EM`（PKCS#1 v1.5 结构）就是 RSA 明文；`key_src = RSA(EM)`，所以直出/反转/AES/XOR 全部不可能命中。 |
| “key 字段 128B 疑似 RSA-1024 密文（未验证）” | **证实** | 见上；此前因“无 RSA 导入”被排除。 |
| 二进制里 DER RSA-1024 公钥（`__data` VA `0x103df003e`） | **与 builder 无关** | builder 用的是 `__const` RVA `0x275dd98` 的裸 128B modulus；DER 公钥未参与 key_src（用途未解，勿混淆）。 |

## 1. 算法参数谱系

| 参数 | 值 / 来源 | 分类 | 证据 |
|---|---|---|---|
| `n`（RSA-1024 modulus） | 128B big-endian，`__TEXT/__const` RVA `0x275dd98`（VA `0x10275dd98`，file offset 同值），sha256 `57453e3ec857643729e2496574341a79617de28aa8a5103d38793f0f43ee0f6a` | ① 静态常量 | 反汇编 `0x101a20e88-0x101a20f10`（把该表反转后装入 bignum）+ `modulus.json` |
| `e` | 65537 = `0x010001`；3B 常量 `01 00 01` @ RVA `0x275de18`，反转成小端 bignum | ① 静态常量 | 反汇编 `0x101a20ecc-0x101a20f04` + `modulus.json` |
| `t1` | 第 1 次 `time(NULL)`（`0x1001d6e24` = `mov x0,#0; b _time`），`srand(t1)` | ① 本地（秒级） | 反汇编 `0x101a208d4-0x101a208d8`；真机 rand 125/125 验证 |
| `t2` | 第 2 次 `time(NULL)` + `srand(t2)` | ① 本地（秒级；可 = t1 或 t1+1） | 反汇编 `0x101a20f24-0x101a20f28`；真机样本 1/7 为跨秒 |
| `mat32` | 32B，`trunc32(f32(f32(rand/2^31)*255.0))`；`K = mat32[0:16]` | ① 本地随机（Park–Miller） | 反汇编 `0x101a208e0-0x101a2090c`（`w22=0x437f0000`=255.0f，`scvtf/fmul/fcvtzs`） |
| `ps93` | 93B，`trunc32(f32(f32(rand/2^31)*254.0+1.0))` | ① 本地随机 | 反汇编 `0x101a20f2c-0x101a20f68`（`w20=0x437e0000`=254.0f，`fmadd` +1.0f） |
| `EM` 结构 | `00 02 || PS[93] || 00 || mat32[32]` | ① 本地 | `strh #0x200`→`00 02`；`x28[2..94]`=rand；`[95]=0`；`ldp q0,q1,[sp,#0x80]`→`stp q0,q1,[x0,#0x60]` |
| `data` | `base64(AES-128-CBC(K, IV=0, PKCS#7(plain)))` | ① 本地 | 反汇编阶段 1（内联 AES + 标准 S 盒 @ RVA `0x27811bb`）；此前已 125/125 验证 |
| `key` | `base64(key_src)`，标准字母表（RVA `0x29f6dfc`） | ① 编码层 | b64 helper `0x101a1fd0c` |
| JSON 容器 | `{"key":"%s","data":"%s"}`（格式化串 RVA `0x2967466`） | ① 固定 | `sprintf` @ `0x101a211fc` |

## 2. 静态证据链（RVA 映射）

全部位于主二进制可读区（4KB cryptid 区间之外；见 `docs/STATIC_DEEP_DIVE.md` §3）。

### 2.1 函数级数据流（`0x1a208a8` 内）

| RVA | 作用 |
|---|---|
| `0x1a208a8` | 函数入口（x0=plain ptr、x1=len、x2=out buffer、x3 未用；返回值=JSON 长度） |
| `0x1a208d4–0x1a208d8` | `time(NULL)` → `srand`（t1） |
| `0x1a208e0–0x1a2090c` | 32 次 `rand()`，按 `f32(rand/2^31)*255.0` 截断写 32B `mat32` |
| `0x1a20910–0x1a20958` | padded_len = 16 对齐 + 16（PKCS#7） |
| `0x1a2095c–0x1a20988` | 分配 padded plain（malloc via `0x10238fed4`）、memcpy plain、写 PKCS#7 填充 |
| `0x1a2098c–0x1a20a10` | 逐块取 16B 明文，与 IV（初始为 0，`stp xzr,xzr,[x29,#-0x90]`）异或 |
| `0x1a20a14–0x1a20a68` | malloc(0xb0=176B) key schedule；`mat32[0:16]` 复制为首轮 key |
| `0x1a20a70–0x1a20b58` | 内联 AES-128 key schedule（S 盒表 VA `0x1027811bb`；Rcon 由 `0x101a1fc54` 生成） |
| `0x1a20b5c–0x1a20db0` | SubBytes/ShiftRows/MixColumns 轮函数（AddRoundKey helper `0x101a1fc84`） |
| `0x1a20db4–0x1a20e44` | 每块输出到 `data_src` 缓冲并 +16；释放 key schedule |
| `0x1a20e50–0x1a21000` | **阶段 2 装配**：malloc(128)×2（`0x10237dfa0` = `malloc(0x80)`）；4 个 bignum（`0x101a1ff38`：`malloc(0x10)` 对象 + `calloc(0x20,4)`=32 字）；把 RVA `0x275dd98` 的 128B 常量**反序**装入 bignum（= modulus n）；从 3B 常量 `01 00 01`（RVA `0x275de18`）装入 bignum（= e=65537） |
| `0x1a20f08–0x1a20f68` | `malloc(0x80)` = EM 缓冲；写 `00 02`、93B `ps93`、`00`、末尾 32B `mat32` |
| `0x1a20f70–0x1a20f94` | EM 反序 → 小端 bignum 输入缓冲（`0x102396d00` 为 outlined 循环体） |
| `0x1a2100c–0x1a210dc` | **modexp 主循环**：bn_cmp/奇偶判断 → bn_mul/bn_mod（`0x101a20098`/`0x101a20860`/`0x101a20274`）→ 平方/移位 |
| `0x1a210e0–0x1a21198` | 释放 bignum、把结果 128B 拷回输出缓冲 |
| `0x1a21198–0x1a211f0` | `0x101a1fd0c` base64 两次：先 `data_src(496B)` 后 `key_src(128B)` |
| `0x1a211f0–0x1a21224` | `sprintf(out, "{\"key\":\"%s\",\"data\":\"%s\"}", key_b64, data_b64)` + memcpy 到 x2 输出缓冲 |
| `0x1a21258–0x1a21284` | 栈保护校验 + 返回 |

### 2.2 内联 bignum 库（确认 `key_src` 是 RSA，而不是别的变换）

| RVA | 语义（由反汇编确认/高置信候选） |
|---|---|
| `0x101a1ff38` | bignum 新建（cap 32 word：`calloc(0x20,4)`）；对象布局 `{u32 len; u32 cap; u32 *data; u32 ref/flags}` 变体 |
| `0x101a1ff74` | bignum 新建（cap 5 word：`calloc(0x14,4)`） |
| `0x101a1ffb0` | bignum 释放（`free(data)` + operator delete） |
| `0x101a1ffd0` | 零/长度判定 |
| `0x101a1fff4` | bignum 复制/扩容（realloc + memcpy） |
| `0x101a2004c` | 单 limb 赋值 |
| `0x101a201e8` | **bn_cmp**（逐 limb 比较，返回 -1/0/1；反汇编实测） |
| `0x101a20274` | **bn_div/mod**（Knuth 算法 D 形态：`udiv`/`msub`/逐 limb 商，反汇编实测） |
| `0x101a20860` | 模乘包装（内部调用 bn_div） |
| `0x10238a730` / `0x1023a23ec` | `malloc(16)` / `calloc(n,4)` 的编译器 outlined 包装 |

`0x1a2100c–0x1a210dc` 的循环 = 平方-乘法 modexp；输入 bignum 为 EM 的小端表示，指数 65537，模数 = 固定 `n`。

### 2.3 常量

| 常量 | 位置 | 说明 |
|---|---|---|
| RSA modulus（128B） | `__TEXT/__const` RVA `0x275dd98`（VA `0x10275dd98`） | 反序装入 bignum；sha256 `57453e3e…` |
| 指数 3B `01 00 01` | RVA `0x275de18` | 反序得 `0x010001` = 65537 |
| AES S 盒 | RVA `0x27811bb`（VA `0x1027811bb`） | 阶段 1 内联 AES 使用（标准 FIPS-197 表） |
| base64 字母表 | RVA `0x29f6dfc` | `ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/` |
| JSON 格式串 | RVA `0x2967466` | `{"key":"%s","data":"%s"}` |

> 注：`__data` VA `0x103df003e` 处另有一把完整 DER 编码 RSA-1024 公钥（modulus 以 `0x904332b0…` 开头，e=65537）。本轮用真机 oracle 验证证明 **builder 不使用它**（用它做 pow 无法得到 key_src）；其用途未解。

## 3. unicorn 回放（独立于纯算实现的第二个证据源）

`artifacts/algo_keysrc/unicorn_replay.py` 用 `unicorn` 直接执行主二进制中的 `0x1a208a8`：

- 映射 `__TEXT/__DATA_CONST/__DATA` 全段（代码/常量/字符串原样可读）；
- `__got` 的 `___stack_chk_guard` 槽在文件里为 0（dyld 绑定），回放补指向自建 guard 单元；
- `__stubs` 上的 libc 调用用 Python 语义 shim：`_srand/_rand`（Darwin Park–Miller）、`_malloc/_calloc/_realloc/_free`、`_memcpy/_memmove/_memset`、`_sprintf`、`_time`、`_strlen/_bzero`、`___stack_chk_fail`；
- in-binary helper（bignum、AES、base64、`__chkstk` 等）直接执行；
- 在 `0x101a1fd0c`（base64 编码器）入口截获“编码前字节”，即 `data_src`(496B)/`key_src`(128B)。

回放结果（`artifacts/algo_keysrc/unicorn_replay_results.json`）：

| 样本 | seed 对 | key_src 128B | data_src | JSON 全文 | rand 计数 |
|---|---|---|---|---|---|
| `risk_trace_20261021_175701.jsonl`（run④） | (1792576635, 1792576635) | ✅ 逐字节 | ✅ | ✅ 856B 逐字节 | 125 |
| `risk_trace_20261021_180438.jsonl`（run⑤） | (1792577093, 1792577093) | ✅ | ✅ | ✅ | 125 |
| `flows_final.json:phantom`（分裂 seed） | (1792572587, 1792572588) | ✅ key 与真机一致 | —（plain 未知，仅验 key） | — | — |
| plain 无关性 | (1792576635, 1792576635) 喂不同 plain | ✅ 相同 | ✅ 不同（符合定义） | — | — |

> 回放中的一个已知静态缺口：`sprintf` 调用点前反汇编只有 `stp x21,x19,[sp]`（两个 b64 缓冲指针暂存），**没有显式装载 x2/x3**（outlined/复用寄存器风格的代码）；回放按数据流把第二个 `%s` 校正为已捕获的 `data` b64 缓冲。该修正只影响 JSON 文本拼接，不影响 `key_src`/`data_src` 字节（二者在 `sprintf` 之前的 base64 入口已捕获并与真机 oracle 逐字节对拍）。

## 4. 纯算实现与验证矩阵

### 4.1 实现（`tools/proto_client/key_src.py`，仅标准库）

```python
from key_src import build, key_src, seed_candidates

out = build(plain, seed1=1792576635, seed2=None)   # seed2 默认=seed1
out["key"], out["data"], out["key_src"], out["data_src"], out["json_text"]

# 只算 key（与 plain 无关）
ks = key_src(seed1=1792576635, seed2=1792576635)    # 128B

# 复现抓包时若两次 time() 跨秒：
for s1, s2 in seed_candidates(int(t)):              # [(t,t), (t,t+1)]
    ...
```

- `key_src.py --selftest`：内嵌 2 组真机全量向量（不依赖外部文件）→ key_src + data_src 逐字节 PASS。
- AES-128-CBC / PKCS#7 为纯 Python 实现（无 cryptography 依赖），S 盒为 FIPS-197 标准表，与二进制内联 AES 行为一致（用 oracle data 验证）。

### 4.2 逐字节验证（`scripts/verify_key_src.py`）

| 检查项 | 结果 |
|---|---|
| 内嵌 selftest（2 组全量：key_src + data_src） | 2/2 |
| modulus 常量 vs 二进制 RVA `0x275dd98` 字节 sha256 | 1/1 |
| oracle run④：key_src_hex / key_b64 / data_b64 / data_src_b64 / json 全文 / 长度（6 项） | 全 PASS |
| oracle run⑤：同上 6 项 | 全 PASS |
| key-only 历史样本 ×5：`key_src` 逐字节 | 5/5（其中 flows_final 为 `(t1,t2)=(1792572587,1792572588)`） |
| unicorn 回放（`--unicorn`，2 组：key_src/data_src/key/data/JSON/rand） | 2/2 |
| **合计** | **11/11 全 PASS** |

历史 key-only 样本的 seed 对（`artifacts/algo_keysrc/keysrc_vectors.json`）：

| 样本 | t1 (mat seed) | t2 (PS seed) | 备注 |
|---|---|---|---|
| `trace_phantom_20261021_173840` | 1792575524 | 1792575524 | 同秒 |
| `flows_cold3.json:phantom` | 1792574110 | 1792574110 | 同秒 |
| `flows_cold3.json:phantom` | 1792574109 | 1792574109 | 同秒 |
| `flows_final.json:phantom` | **1792572587** | **1792572588** | **跨秒（t2=t1+1）** |
| `flows_full1.json:phantom` | 1792571768 | 1792571768 | 同秒 |

## 5. 客户端/复现使用说明

1. **纯算生成 key/data**：按 §0 伪代码；`t1,t2 = int(time.time())` 即可（builder 两次 `time(NULL)`）。
2. **线上兼容策略**：正常请求 `t2 == t1`；若担心秒边界，服务端侧若报错可依次尝试 `(t1,t1)` 与 `(t1,t1+1)`（`seed_candidates`）。抓包复现时以抓包时间秒对齐，跨秒样本已实测存在。
3. **plain 内容**：meta_info/phantom 链的 plain = gzip 后 JSON（本样本 489B）；`data` 依赖 plain，`key_src` 不依赖 plain——因此 **key 可脱离 plain 预先计算**（如按当前秒预热）。
4. **换版本**：modulus 与 RVA 是 build 相关常量；新 build 需重新跑本流程（可用 `verify_key_src.py` 的 modulus 复核作为快速锚点，脚本会读二进制 RVA `0x275dd98` 校验 sha256）。
5. 若服务端更换 RSA 密钥（发布新包），`key` 会变；这不是随机化，是固定 modulus。

## 6. 未解项 / 边界

1. **跨秒行为概率**：`t2∈{t1,t1+1}` 已实测（1/7 样本）。为什么该样本阶段 1→阶段 2 跨越秒边界（CPU 调度/冷缓存）未定量；不影响算法正确性（两种组合均可枚举）。
2. **`__data` DER RSA-1024 公钥（VA `0x103df003e`）与 builder 无关**，其真实用途（另一业务签名/证书链？）未解；明确不要与 key_src 混淆。
3. **EM 载荷 32B 中 `mat32[16:32]` 在 AES 加密里未使用**（AES key 只取 `[0:16]`）；服务端为何收 32B（备用 key/nonce/其他用途）未解。
4. **`sprintf` 第二 `%s` 指针未在反汇编显式装载**（见 §3 注）：不影响 key_src/data_src 字节结论，但属该 outlined 代码风格的静态可读性缺口。
5. **服务端侧**：RSA 私钥在服务端，客户端只能加密；服务端如何消费 32B 载荷、是否校验 PKCS 结构，不在本地静态范围。
6. 4KB cryptid 区间仍未解（`docs/STATIC_DEEP_DIVE.md` §3），但 builder `0x1a208a8` 及其全部 helper 均在可读区，与本结论无关。

## 7. 复现命令

```powershell
$env:PYTHONIOENCODING='utf-8'
Set-Location E:\PythonCodeObject1\ios_reverser_opus

# 1) 纯算自检（内嵌两组真机向量）
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\key_src.py --selftest

# 2) 用 seed 直接算 key/data（plain-hex 可省略，key 与 plain 无关）
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\key_src.py --seed 1792576635 --json

# 3) oracle 逐字节验证（2 组全量 + 5 组 key-only）
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_key_src.py

# 4) 附加 arm64 unicorn 回放验证（需要 unicorn，已在本仓 .venv）
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_key_src.py --unicorn

# 5) 单独跑 unicorn 回放矩阵（两组 oracle + 分裂 seed + plain 无关性）
.\.venv\Scripts\python.exe projects\pdd\artifacts\algo_keysrc\unicorn_matrix.py
```

## 8. 工件清单（`projects/pdd/artifacts/algo_keysrc/`）

| 文件 | 内容 |
|---|---|
| `modulus.json` | modulus 128B / e=65537 / RVA / 段 / sha256（可在二进制复核） |
| `keysrc_vectors.json` | 7 组向量（2 全量 oracle + 5 key-only，含分裂 seed 与逐项 checks） |
| `verification_report.json` | `verify_key_src.py` 输出（11/11 全 PASS 的逐项明细，含 unicorn 段） |
| `unicorn_replay.py` | arm64 unicorn 回放器（产出 key_src/data_src/JSON） |
| `unicorn_matrix.py` + `unicorn_replay_results.json` | 回放矩阵结果（含 plain 无关性、分裂 seed） |
| `disasm_phase1_aes.txt` / `disasm_phase2_rsa.txt` | 关键区段带注解反汇编摘录 |
| `helpers_disasm.txt` | builder 调用的全部 helper（bignum/AES/base64/libc 包装）反汇编 |
| `extract_vectors.py` / `disasm_helpers.py` | 生成上述工件的开发期脚本（可复核） |

> 证据分级：本文件 §0 为「已验证」结论（纯算 11/11 + unicorn 2/2 逐字节）；§6 为未解/边界；所有 RVA 只对 build `202610181455` 有效。
