# 抖音 iOS 41.0.0 × TikTok 43.8.0 签名体系迁移静态报告（G2 · 可迁移性判定）

- 目标 App：抖音 iOS 41.0.0，bundle `com.ss.iphone.ugc.Aweme`，主二进制 `AwemeCore`（1,036,201,232 B）。
- 参照系：
  1. `projects/tiktok/`（TikTok 国际版 43.8.0 iOS，`MusicallyCore`，com.zhiliaoapp.musically）——本任务主挖对象。
  2. `projects/dongchedi/`（懂车帝 iOS，同一 metasec/isecgm 家族）——**本轮新发现的"最近同构兄弟"**，见 §1.3。
  3. `E:/…/APPCodeObjectdemo1/projects/tiktok/`（**抖音 Android 39.4.0**，aid=1128，`libmetasec_ml.so`）——同一 App 的上一版本，另一仓库，见 §5.1。
- 工作方式：只读、离线；未连设备、未联网、未跑 frida。抓包重放/反演均在本机对 `artifacts/flows_*.json` 做。
- 证据等级：
  - **A** = 多请求逐字节对拍（≥3 独立样本全等且含反例控制）；**B** = 结构一致（长度/位域/常量族吻合，但无逐字节闭环）；**C** = 假设/单点观察；**UNVERIFIED** = 未验证，显式标注。
  - `[G2-EXP]` = **本子代理本轮新做的离线实验**（不是文档转述，也不是服务端 e2e）。
- 时间：2026-11-16（Asia/Shanghai）。

---

## 0. 结论速览（TL;DR）

1. **可迁移度不是"整体高/低"，而是按头分层**：抖音 41.0.0 的 7 个头里，**x-khronos / x-argus / x-ladon / x-gorgon / x-helios / x-ss-stub 六项已可在本机纯算生成**（前 5 项本轮已用 948 条真实抓包逐字节验证，见 §2），**只有 x-medusa 的密文体未闭环**（结构/头/尾 100% 命中，流密 UNVERIFIED）。
2. **TikTok 43.8.0 的 "X-Argus 大 blob" 不是抖音的 x-medusa**。两者只是"角色"相近（都是该 App 的最大变长签名体），**字节结构/密钥/封装全部不同族**；TikTok 的 **X-Cylons（18B/SM3+时间掩码）更不是**——它是 WS 握手专用、且 TikTok 侧至今未闭环。详见 §1.3。
3. **真正能"直接搬"的资产排序**：`projects/dongchedi/scripts/sign_ios.py`（同 wire 布局 + medusa 全链纯算函数，aid=36→1128 改常量即可试跑）> `projects/tiktok/scripts/tk_r264_g_pure.py`（LTC 密码核，**抖音 x-helios 用的就是它**，已实测 936/948）> `projects/tiktok/scripts/tk_sign_pure.py`（X-Gorgon 框架，抖音只差 VER4）+ `projects/dongchedi` 里的 XG 核 > TikTok 的 VM 反虚拟化工具链（方法论与 ISA 语义库可复用，**地址/表/程序全部要重做**）。
4. **TikTok 侧"已解四神"里，只有 Gorgon 与 Ladon 的算法本体对抖音有用**：Gorgon 同核、Ladon 的"PKCS7 明文 ⊕ LTC keystream"结构被抖音搬去做了 **x-helios**（aid=1128 变体）。TikTok 的 Argus 大信封（AES-128-CBC + S1/S2 VM 输出）对抖音无用——抖音 x-argus 退化为 `b64(LE32(khronos))` 8 字符。
5. **最大的"省成本"发现**：抖音 41.0.0 的所有 per-version 常量（X-Gorgon 的 VER4、helios 的 `{qid}`/aid 锚点）**都能从任意一条真实抓包反演/反解出来**，不需要设备、不需要反虚拟化；本轮已用该法自标定出 VER4=`01 05 0a 04`、helios 尾常量 `-712198790`。见 §6-A1。
6. **VM 体系**：抖音 iOS 41.0.0 的 MSSDK 区（0x7880000–0x7A10000）确有 VM 字节码分发器（`0x792E204`，分发器自地址 `adr` 常量 + `[0x3aa29440]` 字节码基址），与 TikTok iOS 的 VM、抖音 Android 39.4.0 的 MetaSec VM **同族但不同实例**。TikTok 的 64-opcode 语义库（`devirt_ops.py`）与抖音 Android 的 64-opcode 表（`metasec_vm.py`）是**同一 MetaSec VM 家族的两次独立还原**（R45 已互证），因此"ISA 语义库"是可迁移资产，"handler 表/程序 bin/地址"不是。

---

## 1. 头名映射与可迁移度

### 1.1 抖音 41.0.0 wire 观测（本轮以 948 条含签头请求复核）

数据源：`projects/douyin_41_0_0/artifacts/flows_*.json`，12 个文件共 2098 条 flow，其中**同时带 x-helios + x-medusa 的 948 条**（khronos 跨度 1794810275–1794817282，跨 11 个 capture 会话：fresh1/2/3、full、kcboot、postreg/2、tgaddr2、tgprobe/2）。

| wire header | 观测长度/编码 | 条数 | 结论 |
|---|---|---|---|
| `x-khronos` | ASCII 十进制 epoch 秒 | 948 | 纯数据，非签名 |
| `x-argus` | 8 chars base64 → 4 B | 948 | `base64(LE32(khronos))`，A |
| `x-ladon` | 8 chars base64 → 4 B，值恒 `AAAAAA==` | 948 | 全零占位，A |
| `x-gorgon` | 52 hex → 26 B，**全部以 `8404` 开头** | 948 | classic XG 帧，A（本轮解出 VER4） |
| `x-helios` | 48 chars base64 → 36 B | 948 | **算法已解**（A）；抖音文档旧记 40 chars/30 B 为错记 |
| `x-medusa` | b64 变长，raw 445/461/477/637/653/669/829/845/1037/1053（**全部 ≡13 mod 16**） | 948 | 结构 A，密文体 UNVERIFIED |
| `x-ss-stub` | 32 hex 大写 | 125（有 body 的 POST 子集） | `UPPER(MD5(body))`，A |
| `x-ss-dp` | 小整数串 | — | 未分析（**UNVERIFIED**；兄弟实现里是 aid 串） |
| `x-tt-dt` | device_token 串 | — | 服务端下发/设备态（③），非本报告重点 |

### 1.2 映射表（任务要求的主表）

> "TikTok 对应物" = TikTok 43.8.0 iOS 同名/同角色头；证据路径均相对 `projects/tiktok/`（除注明外）。

| wire header（抖音 41.0.0） | TikTok 43.8.0 对应物 | 长度/编码（TikTok → 抖音） | 抖音侧算法状态 | 证据文档路径（相对 projects/tiktok） | 可迁移度 |
|---|---|---|---|---|---|
| `x-khronos` | **X-Khronos**（同名同义） | ASCII epoch 秒 → 同 | ①纯算 A（`x_khronos = str(int(time.time()))`） | `docs/SIGNATURE_LINEAGE.md:38-52` | **高** |
| `x-argus` | **X-Argus**（**同名，完全不同物**：TikTok 是 210–482 B b64 大信封；抖音是 4 B 时间戳） | TikTok raw 210/226/242 B（旧会话）/466/482 B（新），b64 → 抖音 4 B/8 chars | ①纯算 A：`b64(LE32(khronos))`，948/948 | `docs/SIGNATURE_LINEAGE.md:64-96`；`docs/VM_PROGRESS.md:530-560`（R48 终式） | **高（但只用到"更简单的那一半"）**；TikTok argus 大信封算法对抖音**无用** |
| `x-ladon` | **X-Ladon**（同名同义，算法结构同，但抖音侧被 gate 掉） | 36 B/48 chars b64 → 4 B/8 chars 全零 | ①纯算 A：常量 `AAAAAA==`（948/948）。**不是"没解"而是"关掉了"**——同 App Android 39.4.0 文档记载 X-Ladon 全零正是 sign-time 缓冲被 NULL 会话上下文关闭（R108） | `docs/SIGNATURE_LINEAGE.md:98-140`；`scripts/tk_ladon_pure_final.py:1-85`；Android 侧 `docs/METASEC_VM_DEVIRT.md` R108 | **中**（算法闭环可用作 helios 模板；抖音线上不需要它） |
| `x-gorgon` | **X-Gorgon**（同名同义，同 classic 核） | 26 B/52 hex → 同 | ①纯算 A：classic XG；**本轮反演出抖音 VER4=`01 05 0a 04`**，855/948 反演成功且 khronos+body 双校验通过 | `docs/SIGNATURE_LINEAGE.md:54-62`；`scripts/tk_sign_pure.py:31-70`；`scripts/verify_gorgon_pure.py`；核在 `projects/dongchedi/scripts/sign_ios.py:2195-2314` | **高**（换 VER4 + 自选 nonce/pad 即生成） |
| `x-helios` | **TikTok 无同名头**（TikTok iOS 43.8.0 无 x-helios；全 `docs/` 仅 5 处旁证提及）。**算法同构于 TikTok X-Ladon** | 抖音 36 B/48 chars；TikTok 的 Ladon 也是 36 B/48 chars（**同长度同 b64，纯属算法同源**） | ①纯算 A：`b64(r4_raw ‖ KS32(r4_raw) ⊕ PKCS7_32("{khronos}-{-712198790}-1128"))`，936/948 逐字节（12 例为 khronos 漂移/头复用） | `docs/SIGNATURE_LINEAGE.md:98-140`（Ladon 结构）+ `scripts/tk_ladon_pure_final.py` + `scripts/tk_r264_g_pure.py:258-292` | **高（本报告最高性价比项）** |
| `x-medusa` | **TikTok 无对应物**。角色最近 = TikTok **X-Argus 大 blob**；结构最近 = TikTok S2/emit-loop（`VM_DEVIRT_REPORT`）与 X-Argus 的"小头 + 块密文"封装范式；**不是 X-Cylons** | TikTok 无；抖音 24 B 头 + payload（payload≡5 mod 16） | 结构 A（头/长度/T21 尾 948/948）；**密文体未解（UNVERIFIED）**；兄弟实现里"随机 CT 合法"已在懂车帝 e2e 通过 | `docs/VM_DEVIRT_REPORT.md`（发射环闭式）；`docs/VM_PROGRESS.md:560,674,694`（S2/mask 同构、[W W] 尾）；`docs/ARGUS_ANALYSIS.md` | **中**（只有"结构模板 + 方法论"可搬；主体须按 §6-A2/A4 另做） |
| `x-ss-stub` | **x-ss-stub**（同名同义） | 32 hex 大写 → 同 | ①纯算 A：`UPPER(hex(MD5(body)))`，125/125 | `docs/SIGNATURE_LINEAGE.md:142-170` | **高** |
| （TikTok 独有）`X-Cylons` | TikTok WS 握手头，18 B/24 chars b64 | 抖音无对应 | TikTok 侧 ①纯算**未闭环**（只能设备 oracle） | `docs/X_CYLONS_FINAL_20261020.md:1-84` | **否**（与抖音任何头无关） |
| （抖音独有）`x-tython`/`x-neptune` | TikTok 无 | x-neptune 338 条/2098；x-tython 仅见明文串 | 未分析 | `projects/douyin_41_0_0/docs/static_b_header_gen*.md`（本项目内） | **UNVERIFIED** |

### 1.3 关键判定：TikTok 的 ARGUS 大 blob 是不是抖音的 x-medusa？X-Cylons 呢？

**结论：都不是。** 三条独立证据：

1. **封装不同**：TikTok `X-Argus = b64(head2(2 B) ‖ AES-128-CBC(K_argus, IV_argus, payload))`，payload = `[0d‖LE(rand#3)‖01 d0 17 18]`(9 B) ‖ S2 ‖ `[10 11]`+footer(16 B)，K/IV 跨 3 个 boot 静态（`docs/VM_PROGRESS.md:530-560`，R48）。抖音 x-medusa 头是 **20 B 时间派生块 + 2 B var2 + 固定 `01 02`**，`me[0:20] = 5×LE32(khronos) XOR KS20`（KS20 = `050000002d4b4fca49750d433fb5ae2c226dcc56`，948/948 恒定，`[G2-EXP]`），**不是 AES-CBC 信封**（AES-CBC 要求 16 B 对齐，而 medusa raw 长度 ≡13 mod 16、payload ≡5 mod 16，与"头 24 B + 16k+5"框架冲突）。且懂车帝同一套头实测：`payload_len == pkcs7_len(report) + 21`、`MEDUSA_T21_LAYOUT="body11||ff||tag3||ff||tag3||tail2"`（`projects/dongchedi/scripts/sign_ios.py` 头部常量区）。
2. **密钥/材料不同**：TikTok Argus 的密钥是 `K_argus=c60b435f…95c0` / `IV=7c02b86f…17e5`（`docs/VM_PROGRESS.md:530-560`），并由 VM 发射环产出 S2；抖音 medusa 的候选密钥锚点是 `MEDUSA_KEY20=49ad6ace…51fe`（懂车帝 `sign_ios.py` 常量），KS20 掩码恒定、CT 段"跨请求变但同长度组内恒定位置只有 6 个"——**没有** VM 发射环那种逐字节闭式特征的迹象（`[G2-EXP]`）。
3. **X-Cylons 不可能是**：它是 18 B（2 B head + 16 B SM3 域+掩码），**只出现在 WebSocket 握手的 `X-Cylons` 一个头里**，且 TikTok 侧 16 B 块与 SM3 中间态/摘要全部不匹配（1488+1350 候选全灭），只能设备 oracle（`docs/X_CYLONS_FINAL_20261020.md:32-70`）；而抖音 x-medusa 是 445–1053 B 的随机外观密文体，长度量级差 30×。**长度量级 + 用途（HTTP 全业务 vs WS 握手）+ 生产者（八神统一签名入口 vs WS 专用）全不重合。**

**"最近同构兄弟"另有其人**：`projects/dongchedi/`（懂车帝 iOS）。它的 wire 布局与抖音 41.0.0 **逐项同构**：

| 项 | 懂车帝 iOS（aid=36） | 抖音 iOS 41.0.0（aid=1128） |
|---|---|---|
| x-argus | `b64(LE_u32(khronos))`（`sign_ios.py:205`） | `b64(LE32(khronos))` ✔同 |
| x-ladon | `b64(BE_u32(khronos))`（`:209`） | 4 B 全零（退化） |
| x-gorgon | classic XG，PT_VER=`01 06 09 04` | classic XG，VER4=`01 05 0a 04` ✔同核 |
| x-helios | 36 B `seed4‖digest32`，AES-128-OFB | 36 B `r4‖ct32`，LTC keystream（不同算法，**同 wire**） |
| x-medusa | 24 B 头 + T21 尾 + protobuf 报告，**KS20 常量逐字节相同**，flags `01 02` 相同，payload≡5 mod 16 相同 | 同 ✔（`[G2-EXP]` 948/948） |
| x-ss-stub | `UPPER(MD5(body))` | ✔同 |
| x-ss-dp | `"36"` | 未分析（疑 `"1128"`，UNVERIFIED） |

> 迁移结论：**TikTok 提供"算法与 VM 方法论"，懂车帝提供"同 wire 的直接实现骨架"，抖音 Android 39.4.0 提供"同一 App 的上一版本语义"**。三者拼起来才是完整的成本最低路径。

---

## 2. 算法谱系（逐头：输入 / 原语 / 封装 / 密钥 / 证据等级）

> 记号：`kh` = x-khronos 的整数值；`query` = URL 的 `?` 后部分（无 `?` 时为空串）；`body` = 原始请求体字节。

### 2.1 x-khronos —— ①纯算，A

- 输入：本机时钟（Unix 秒）。原语：无。封装：十进制 ASCII。
- 抖音 948/948 与同请求内其它头自洽（gorgon BE32、argus LE32、medusa/hdr20、helios 明文都含同一 `kh`）——即 `kh` 是"同一次签名共享的时间基准"，`[G2-EXP]` A。
- 文档锚点：TikTok `docs/SIGNATURE_LINEAGE.md:38-52`（X-Khronos ①纯算）；抓包内自洽性由 `[G2-EXP]` 948 条交叉验证。

### 2.2 x-argus —— ①纯算，A（抖音 41.0.0 已退化）

```
x-argus = base64( LE32(khronos) )        # 4 B → 8 chars，无填充
```
- 样本：`o6H6ag==` → `a3 a1 fa 6a` = `0x6afaa1a6` = 1794810275（= 同 flow 的 x-khronos）；族 `+rr6ag==` / `Ar36ag==` / `DaL6ag==` 等 948/948 全部满足 `LE32 == kh`。
- 原语：无（纯数）。密钥：无。证据：`[G2-EXP]` 948/948，A。
- 迁移注意：**TikTok 的同名头是完全不同的东西**（AES-CBC 信封 + VM 产 S2，`docs/VM_PROGRESS.md:530-560` R48；长度族 210/226/242/466/482 B，b64 后 280–644 chars，逐字节 644/644 已由 TikTok 侧闭合）。**名字相同 ≠ 算法可迁移**，这是本任务最容易被误判的一处。

### 2.3 x-ladon —— ①纯算但被 gate 掉，A（常量）

```
x-ladon = "AAAAAA==" = base64(b"\x00\x00\x00\x00")        # 948/948
```
- 抖音 41.0.0 全零不是"未实现"，而是**实现被关掉**：同一 App 的 Android 39.4.0 逆向结论明确记载 `X-Ladon AAAAAA== 是 4 B 全零 sign-time payload 缓冲、fill 被 NULL 会话上下文关掉`（`E:/…/APPCodeObjectdemo1/projects/tiktok/docs/METASEC_VM_DEVIRT.md` R108）；iOS 41 观测与之完全一致（`[G2-EXP]`）。
- TikTok 的 X-Ladon（36 B）算法本体见 §2.5——它对抖音的直接价值是**x-helios 的构造模板**，而不是 x-ladon 本身。
- 证据锚点：`projects/tiktok/docs/SIGNATURE_LINEAGE.md:98-140`；`projects/tiktok/scripts/tk_ladon_pure_final.py`（`TAIL=b'-466012054-1233'`、`nibrev`、`ks32_of`、`h32_of`、`x_ladon`）。

### 2.4 x-gorgon —— classic XG，A（本轮解出抖音 VER4）

**线缆帧（A，948/948 结构一致）**

```
x-gorgon = hex( "84 04" ‖ CE0[7] ‖ CE0[3] ‖ CE0[1] ‖ CE0[6] ‖ CT20(20 B) )      # 26 B / 52 hex
CE0 = [0x05, pad_lo, 0x50, nonce_lo, 0x47, 0x1E, pad_hi, nonce_hi]
```
- 帧前 2 字节恒 `84 04`；`pad`/`nonce` 位序与 TikTok `scripts/tk_sign_pure.py:39`（`_make_ce0`）及 `projects/dongchedi/scripts/sign_ios.py:2297`（`ce0_from_gorgon`）一致。
- **明文 PT20（A，855/948 反演 + khronos/body 双校验）**

```
PT20 = MD5(query)[0:4] ‖ MD5(body)[0:4] ‖ 00 00 00 00 ‖ VER4 ‖ BE32(khronos)
VER4(抖音 iOS 41.0.0) = 01 05 0a 04          # ← 本轮自标定结果
```
  - 对拍示例（`[G2-EXP]`，A）：`pt20 = 9c61555b23ccaf3a0000000001050a046afaa20d`，`qmd5=9c61555b`、`bodymd5=23ccaf3a`（= 该请求 `x-ss-stub` 前 4 B）、`kh=0x6afaa20d=1794810381`；另一例 `3f3696a9429b5a390000000001050a046afabd02`。
  - **VER4 来源与对照**：TikTok 43.8.0 = `21 09 03 04`（样本）/`21 03 02 05`（本机 oracle）（`projects/tiktok/scripts/tk_sign_pure.py` 顶部常量）；懂车帝 iOS = `01 06 09 04`（`projects/dongchedi/scripts/sign_ios.py` `PT_VER`）；**抖音 iOS 41.0.0 = `01 05 0a 04`（932 条票数，16 条为无原像/复用样本）**。
- **核（classic XG，可逆，A）**：`K = _initial([0]*20, _addr_ba8(CE0))`（纯 XOR 密钥流），`CT20 = _calculate(PT20 ⊕ K)`，其中
  `y[i] = ~( rbit( nswap(x[i]) ^ x[i+1] ) ^ 0x14 )`，`i=19` 时 `x[20]` 取**已更新的 `y[0]`**。
  反解：`d[i] = rbit(((~y[i]) & 0xFF) ^ 0x14)`，`x[i+1] = nswap(x[i]) ^ d[i]`，闭合约束 `nswap(x[19]) ^ y[0] == d[19]` 给出**唯一** `x[0]`（不满足即"该 token 不在像中"，概率 1−1/256）。实现锚点：`projects/dongchedi/scripts/sign_ios.py:2195`（`_rbit`）/`:2199`（`_nibble_swap`）/`:2204`（`_addr_ba8`）/`:2219`（`_initial`）/`:2236`（`_calculate`）。
- **观测分布（948 条，A）**：pad = `0x0148`（544 条：POST 411/GET 133）或 `0x0000`（404 条：POST 241/GET 163）——**与 HTTP 方法无关**，是构建/会话级标志；nonce_hi 观测 `c0/70/30/50/90…`（低半字节常 0，形态像堆地址低字节，与 Android 侧"RC4 密钥含堆地址 nonce、帧内 nonce 位"结论一致：`E:/…/docs/METASEC_VM_DEVIRT.md` R115/R117）。
- 剩余 93 条未通过：77 条 khronos/body 都对但 query 哈希不符、16 条完全不符 → 存在"不同 path 同 PT20"的实证 → **TTNet 批量复用 security block / URL 归一化差异**，属抓包口径问题，不属算法缺口。
- 迁移：`projects/tiktok/scripts/tk_sign_pure.py:31-70` 的框架 + `projects/dongchedi` 的核，只需把 VER4 换成 `01050a04`、pad/nonce 自选即可离线生成。**服务端接受性未做 e2e（UNVERIFIED，需 §6-A1）。**

### 2.5 x-helios —— ①纯算 A（本轮完全解出；= TikTok X-Ladon 的 aid=1128 变体）

**公式（A，936/948 逐字节；12 例失配 plaintext 呈乱码，见下）**

```
r4_raw   = 输出前 4 字节（随机源，TikTok 侧为 libc rand() 第 4 抽）
M        = MD5( r4_raw ‖ b"1128" )                     # 16 B
key16    = nibrev( M[0:8].hex() ).encode()             # 16 ASCII → LTC cipher key
seed16   = M[8:16].hex().encode()                      # 16 ASCII → keystream seed
KS32     = tk_r264_g_pure.ks32(key16, seed16)          # 32 B，LTC 定制 cipher 链
PLAIN32  = PKCS7_32( f"{khronos}-{-712198790}-1128" )  # 32 B（25 字符 + 0x07×7）
CT32     = PLAIN32 XOR KS32
x-helios = base64( r4_raw ‖ CT32 )                     # 36 B → 48 chars
```
- 实测明文（`[G2-EXP]` A）：`b'1794810275-712198790-1128\x07\x07\x07\x07\x07\x07\x07'`；样本 `kh=1794810275`，`r4=39 3c 02 46`，`x-helios=OTwCRiVYTmQWN2QuORpJLJqJXBwW4/4yx701X3yWrKR223vI`，`M=MD5(b'\x39\x3c\x02\x46'+b'1128')` 派生出 key/seed 后逐字节复现。
- **常量语义**：`-712198790` 在全部 948 条（跨 11 个 capture 会话）恒定 → per-app 锚点（同 TikTok Ladon 的 `-466012054`、Android 39.4 的 `IID_CONST="1588093228"` 家族），**不是 per-install**（我们的抓包含 fresh register 会话，若为 iid 必变）。aid=1128 与抖音 App ID 一致（MSSDK 侧另有 `sdk_aid=3019`）。
- **失配 12 例**：plaintext 解出为乱码，路径集中在 `/common?host_app_id=1128…`、`/service/settings/v3/`；最可能是**头重放或 khronos 与签名时刻有 ±1..2 s 偏移**（UNVERIFIED，见 §6-A5 归因项）。不影响公式本身。
- 依赖实现：`projects/tiktok/scripts/tk_r264_g_pure.py:258`（`ks32`）、`:160`（`enc_block`）、`:189`（`dec_block`）、`:218`（`key_expand`）、`:272`（`plain32`）、`:282`（`h32_from_ks`）；`projects/tiktok/scripts/tk_ladon_pure_final.py`（`nibrev`/`_md_parts`/`ks32_of`/`h32_of`）；文档 `projects/tiktok/docs/SIGNATURE_LINEAGE.md:98-140`。
- 与同名兄弟对比（同 wire、不同算法，迁移时勿混）：

| 实现 | 36 B 结构 | key 派生 | 分组算法 | 证据 |
|---|---|---|---|---|
| TikTok **X-Ladon** 43.8.0 iOS | `r4‖h32` | `MD5(r4‖"1233"?)`→hex→nibrev | LTC 定制 cipher（AES T 表变体） | `docs/SIGNATURE_LINEAGE.md:98-140`，A |
| **抖音 iOS 41.0.0 x-helios** | `r4‖ct32` | `MD5(r4‖"1128")`→hex→nibrev | **同上 LTC cipher** | `[G2-EXP]` 936/948，A |
| 懂车帝 iOS x-helios | `seed4‖digest32` | 静态 `hex32` 串切两半 | AES-128-OFB | `projects/dongchedi/scripts/sign_ios.py:694`（`helios_digest32`）/`:2141`（`x_helios_pure`） |
| 抖音 Android 39.4.0 x-helios | `head4‖cipher32` | `hex_lower(MD5(head4‖"1128"))` | 34 轮 ARX（ks280/rot61） | `E:/…/docs/XHELIOS_REVERSED_20261114.md`，3654/3654 |

### 2.6 x-medusa —— 结构 A，密文体 UNVERIFIED

**已钉死的结构（A，948/948）**

```
raw    = b64d(x-medusa)                       # 445/461/477/637/653/669/829/845/1037/1053 B
raw[0:20]  = 5×LE32(khronos) XOR KS20         # KS20 = 05 00 00 00 | 2d4b4fca | 49750d43 | 3fb5ae2c | 226dcc56
raw[20:22] = var2（每请求变；兄弟实现判"随机合法"）
raw[22:24] = 01 02                            # MEDUSA_BODY_FLAGS
raw[24:]   = payload；len(payload) = L-24 ≡ 5 (mod 16)；L ≡ 13 (mod 16)
tail21     = payload[-21:]；tail21[11]==0xFF 且 tail21[15]==0xFF  → 948/948
             T21 布局 = body11 ‖ ff ‖ tag3 ‖ ff ‖ tag3 ‖ tail2   （懂车帝 sign_ios.py 常量）
```
- 长度族（`[G2-EXP]`）：445/461/477、637/653/669、829/845、1037/1053 —— **步长 16** 的族，族内差 16 B 整块。
- **与懂车帝逐项吻合**：KS20 常量逐字节相同、flags `01 02` 相同、`payload_len == pkcs7_len(report)+21`、payload≡5 mod 16、body≡9 mod 16（`projects/dongchedi/scripts/sign_ios.py` 头部常量；`projects/dongchedi/docs/MEDUSA_HELIOS.md` §0.20 L737 / §0.22 L778 / §0.48 L1246）。
- **未解部分（UNVERIFIED）**：`payload[0:…]` 的流密/块密文与 21 B 尾之间的映射。懂车帝侧已证伪 AES/SM4/RC4@key20，但**"随机 CT 合法"**：首页 e2e 用随机 CT‖T21 + 正确 hdr20/var2/`0102` → HTTP 200 + `code=0`（`MEDUSA_CT_RANDOM_LEGAL=True`，`projects/dongchedi/scripts/sign_ios.py` 常量；`MEDUSA_HELIOS.md` §0.22）。**这条对抖音是否成立是本报告最大的成本杠杆（§6-A2）。**
- TikTok 侧可借用的方法论：`docs/VM_DEVIRT_REPORT.md` 的"发射环每输出 1 B = 21 条 VM 指令、闭式 `out[i]=B2[i mod 4]^SRC[L-1-i]`"这套"VM 输出流 → 字节闭式"手法，与 `docs/VM_PROGRESS.md:560` 记录的"Medusa 反转+4B 循环 XOR 与 iOS S2 构造完全同构"互为印证（Android 侧 R119 把 Medusa 判为"20 B ①头 + 编码后的 ②③设备报告"，与抖音/懂车帝 24 B 头的观察同型）。
- 抖音侧头值已 100% 可生成（KS20 + kh + var2 + `0102` + T21 骨架）；缺的只是"report 明文 → CT"这一段，而它**依赖一次真实 report 捕获**（Android 39.4 的结论：长令牌是 ②设备环境报告，纯算 byte-exact=NO，must-capture-hybrid，R119/R133/R140/R143）。

### 2.7 x-ss-stub / x-ss-dp / x-tt-dt

- `x-ss-stub = UPPER(hex(MD5(body)))`：125/125 str-body POST 逐字节一致（`[G2-EXP]` A；body 为 dict 的请求未计入）。TikTok 侧同义：`docs/SIGNATURE_LINEAGE.md:142-170`。抖音静态侧亦在 H9 落点表记录"task-7 已 44/44 静态匹配"（`projects/douyin_41_0_0/docs/static_f_mssdk_crypt.md` §9 H9）。
- `x-ss-dp`：未分析。兄弟实现里是 aid 十进制串（懂车帝 `"36"`，`projects/dongchedi/scripts/sign_ios.py` 常量），抖音疑 `"1128"`，**UNVERIFIED**（一条抓包即可确认）。
- `x-tt-dt`：device_token，③服务端下发/设备态；TikTok 侧同样由注册链下发（`docs/SIGNATURE_LINEAGE.md` 尾部；`projects/douyin_41_0_0/docs/static_a_register_chain.md` 本项目内）。

---

## 3. VM 体系：TikTok 资产 vs 抖音现场

### 3.1 TikTok 43.8.0 iOS（已解到"可静态去混淆 + 闭式"级）

- 二进制 `MusicallyCore`：`__BD_TEXT` vmaddr `0xE450000` / fileoff `0x4278000` / filesize `0x190B0000`；`fileoff = 0x4278000 + (RVA - 0xE450000)`。
- 双内核（Core-A/Core-B）：
  - 分发环 `0x25FF61F8–0x25FF6364`：`op & 0x3F` = 6-bit opcode；handler 表 **实例指针在堆 ctx `+0x740`（Core-A）/+0x960（Core-B）**；`[x20+0x740]` 查表 → `br x8`，另有 `cmp` 命中走 VM 级 CALL（`blr x8` @`0x25FF6360`）。
  - 指令 = **44 B 定长 bundle（11×32-bit LE word）**；`word0[5:0]` = 主 opcode → 主表 `0x189CBD8`（64×u64，值 = `handler_rva + 0x9A189`）；`op == 0x22`（META）时 `word0[11:6]` = 副 opcode → 副表 `0x189CDD8`。
  - 寄存器模型：`x19` = PC 单元、`x21` = regfile（32×u64）、`x20` = VM ctx、`x29-0x58` = slide 常量（`0x9A189`）；handler 尾直接 `br x8` 派发（无公共 dispatcher 返回）。
  - 备用分发器 `0x121494F1C`（`cmp+b.ge` 二叉链 → `csel/br` 14 槽 / 回环，21 条边；见 `docs/VM_WHITEBOX_20261018.md` 关键词区与 `docs/vm/VM_OPCODE_HANDLERS.md:222-264`）。
- **已闭式化的一段**（`docs/VM_DEVIRT_REPORT.md`）：s2/X 发射链 16 个 handler 全部静态去混淆；每输出 1 B = 21 条 VM 指令；闭式 `out[i] = B2[i mod 4] ^ SRC[L-1-i]`，`L = 181 + |X|`，`SRC = P8 ++ T`，`T[0]` 被 TC 覆盖；`s2 = out[0:181]`、`X = out[181:]`；`B2 = BE32(~(((BB0<<11)|BB1) ^ (BB0>>5) ^ BB0))`；8 签 181 B 零误差、tail X 闭式 10/10。
- 热钩禁区（**切勿照搬到抖音设备上试**）：`0x25FFD170`（通用 VM 程序运行器）热不可钩；VM LOAD handler `0x25FFB35C/0x25FFAA00/0x25FFB1BC`、存储 handler `0x25FF8ECC/0x25FFB794/0x25FFB9E4` 热钩 = 签名当场 AV 崩（`docs/VM_PROGRESS.md:382`）。

### 3.2 抖音 Android 39.4.0（另一仓库，已做到"纯 Python 解释器 + byte-exact"级）

- `libmetasec_ml.so`（5,657,800 B，sha256 `e6a4700a…d221b0`）；入口 `sub_2C7148(char* url, char* header_block)`——**与 lead 的 iOS 动态观测同构**（URL + CRLF header 串 → 八神头串）。
- VM 结构（`docs/METASEC_VM_DEVIRT.md` R92–R143）：
  - OUTER C-ABI cmd 分发 `0x2CB9E0`，provider 表 `off_4DC6F8`（2486 项 = `[0..4]` CALL_FOREIGN + `[5..]` 2481 VM handler）；cmd id：INIT `0x1000003` / REGISTER `0x4000001` / SESSION `0x4000002` / frameSign `0x200000A`。
  - INNER 线程化 VM dispatch `0x174FDC`（+108 个 epilogue 副本，`br x16` 线程链接）；寄存器：`x24` regbank 基、`x28` cursor cell、`x30` ctx（表指针 `*(x30+0x1C8)`）、`x29` frame（relbase `*(x29-8)`）。
  - 指令字 32-bit：`[5:0]` opcode、`[12:16]` a、`[17:21]` dst、`[22:26]` b、`[27:31]` aux（5-bit → 32 寄存器）。
  - 派发公式：`OFF = MBA(...) ^ 0xFF5F9EBBF5DC12E4`；`EA = tbase + OFF + opcode*8`（净化为 `module_base + 0x4C5890 + opcode*8`）；`handler = entry − relbase(0x33DC5)`；64 项 opcode 表全解；`op17` = 二级派发、`op21@0xE3B4C` = 终止 RET。
  - 解释器：`E:/…/scripts/metasec_vm.py`（267 KB；`BASE=0x12000000` L112、`class Elf` L126、`build_tables` L238、`MetasecVM` L268、`run_native_prologue` L831、`decode_long_token` L1368、`devfp_purecompute_r135` L1602、`EngineExec` L1810、`parse_eightgod` L3133）。
- 语义结论（对抖音最有用的部分）：R108 X-Ladon 全零 = gate 掉；R111 X-Argus byte-exact；R115/R117 **X-Gorgon byte-exact**（RC4 密钥含堆地址 nonce；`plaintext[12:16]` 常量 `0x00010A04`）；R118 X-Ladon byte-exact（双堆盐）；R119/R133/R140/R143 长令牌 = ②设备环境报告，纯算 byte-exact=NO；R130 缺 21×16 B 设备 fp 摘要。

### 3.3 抖音 iOS 41.0.0（本项目现状）

- MSSDK/metasec 静态链接区 `0x7880000–0x7A10000`（约 1.6 MB），**区内 0 条 ARMv8 AES/SHA 指令、0 处 CommonCrypto/boringssl 调用**（`projects/douyin_41_0_0/docs/static_f_mssdk_crypt.md` §4.2）→ 加密必在 VM 内或运行期生表。
- `0x792E204` = VM 字节码分发器（A 级反汇编）：`adr x23, 0x792E204` 自地址、`and/orr/eor` 混合常量 `0x104000400 / 0xA06040A021040 / 0xA061440A061440 / 0x8014F47E9EBBFF5F`、`adrp x24,0x3AA29000; ldr x8,[x24,#0x440]` → `[0x3AA29440]` 字节码/索引表基址、`ldrb w11,[x8,x11]`、`csel x11,…` → `br x11`；**无 BL caller**（函数指针/尾调进入）（同上 §4.3，A）。
- 动态侧（lead 提供）：签名头提供者函数指针 `AwemeCore+0x7944D2C`；输入 = URL + 已有 header 的 CRLF 串；输出 = header CRLF 串。**与 Android 39.4.0 的 `sub_2C7148(url, header_block)` 拓扑完全同构**。
- LCG 解串族（A 级反汇编，可完全复现）：`seed=0xDEADBEEF`、`state = state*0x08088405 + 1`，变体 A/B/C/D，通用 wrapper `0x793183C(dst_bss, src_pool_VA, len)`，密文池 `0x2A18F000–0x2A1A4000`（1404 命中/840 唯一，503 引用/235 函数）——**这是抖音侧"静态可用的最大工具面"**：头名/端点/常量都能用这套 LCG 解出来（§9 H1/H2 落点）。
- `isecgm`（`IsecGM` 类，mbedTLS 2.1.12 国密 fork）**不是签名链**：AES 表运行时在 `__bss` 生成，无 x-argus 等头名（`projects/douyin_41_0_0/docs/static_b_isecgm.md`，A/中）。
- 与 TikTok 差异：AwemeCore `__TEXT` 未见 OLLVM/VM 解释器迹象（`static_b_signature_core.md` 称"中—强"），但 MSSDK 区内部确有 VM 分发器 → **签名 VM 是 metasec 内嵌的"小 VM"，不是抖音外壳的 VMP**（两文档并不矛盾：范围不同）。

### 3.4 tc 容器 VM（TikTok 已做"零真机白盒"，可当模板）

- TikTok：`scripts/tc_whitebox_pure.py`（342 行）用 Unicorn 仿 r2 代码页 + 静态数据页，`tc_encrypt_pure(data, sec)`（L320）达 **148/148** 逐字节；算法链 `ENV32 = Park–Miller(sec) → SHA-512 派生 key/IV → SHA-512(input) → AES T-table`（`docs/FINAL_STATUS_20261018.md`）。
- 抖音：tc 链静态已定位（`bd_dataByDecorated 0x12D21984 → bd_dataByRandom 0x12D21994 → 核心 0x12D21A4C/0x12D21B40 → 容器头 0x12D258C4`，`projects/douyin_41_0_0/docs/static_b_signature_core.md`）；动态已确认 tc 不用 SM4、不经 isecgm，X 来源 VM 程序 `0x2A0B9370`→解释器 `0x12D22968`、KDF 后处理 `0x12D24358` 调 SHA-512（`projects/douyin_41_0_0/docs/dynamic_tc_container.md`）。
- **可迁移点**：TikTok 的"仿真代码页 + 数据页 + 先跑通 ENV→KDF→AES"的**方法论**可套；但抖音的代码页/数据页要重新 dump，且 TikTok 的 r2 区有「每次启动重排」的坑（`docs/GOAL_ARGUS_PURE.md:318`），抖音若同构必须按 boot 重定位。

### 3.5 工具链可迁移性矩阵

| 工具（TikTok / Android 39.4） | 能力 | 能否直接用于 AwemeCore 0x7880000–0x7A10000 | 改造点 |
|---|---|---|---|
| `projects/tiktok/scripts/devirt_ops.py`（`decode_word` L199、`execute_alu` L157、`op_20/23/2a/2c/36/05/29/37`） | MetaSec VM 家族 ISA 语义库（operand 解码 + ALU） | **语义可复用**（同族已由 R45 互证）；表/地址不可用 | 只需换 opcode→handler 表与程序装载 |
| `projects/tiktok/scripts/devirt_common.py`（`BIN=MusicallyCore` L15、`Image` L26、`disasm` L78、`imm_*` L119-148） | Mach-O 段加载 + RVA 反汇编 + 立即数解码 | **高**（AwemeCore 同为 Mach-O，改 `BIN`/段名即可） | 段名 `__BD_TEXT`→AwemeCore 段；slide 常量重定 |
| `projects/tiktok/scripts/devirt_emitloop.py` / `devirt_xclosed.py` | 单条 VM 程序"发射环 → 输出字节闭式"推导 | 方法论**高**；程序 bin 不通用 | 需先定位抖音侧等价程序（medusa/helios 的产出链） |
| `projects/tiktok/scripts/tk_vm_interp.py`（13 KB）/ `tk_r47_s1sim.py` | 静态程序 bin 的 VM 解释器（197/197 验证） | 中：需抖音侧程序 bin + 描述符地址 | 程序装载/描述符/寄存器初值重定 |
| `projects/tiktok/scripts/tk_vm_ctx_map.py`（32 KB）/ `tk_vm_dispatch_census.py` | VM ctx 偏移地图 + 全库分发点普查（216 点/双内核） | **方法论高**（照抄流程改常量） | 地址/常量全换 |
| `projects/tiktok/scripts/tc_whitebox_pure.py` + `tc_whitebox_oracle.js` | tc 白盒（Unicorn 代码页 + 静态页） | 中：抖音 tc 链地址已知，但代码页未 dump | 需设备 dump 代码页（或静态解出 VM 程序） |
| `E:/…/scripts/metasec_vm.py`（267 KB） | 安卓 ELF + unidbg 式全 VM 解释器（`MetasecVM` L268 / `EngineExec` L1810） | **否**（ELF 加载器 + ARM64 .so；AwemeCore 是 Mach-O，但**派发公式可拿来验证**） | 移植 Mach-O 加载 + 用其 `OFF = MBA^KEY` 假设检验 iOS 分发器 |
| `projects/tiktok/scripts/tk_oracle_block.js` + `tk_real_tokens_run.py` | 设备端 oracle（rpc `sign(url,params)`） | **否**（本任务禁设备；且抖音签名入口不同） | 需改 hook 目标到 `AwemeCore+0x7944D2C` |

**结论**：反虚拟化工具链的**"语义层"可迁移**（尤其 `devirt_ops.py` 与 `devirt_common.py`），**"数据层"必须重做**（AwemeCore 的 handler 表 RVA、程序 bin、描述符、slide 全不同；且抖音 iOS 的 VM 是 MSSDK 内嵌小 VM，尚未做 handler 表普查）。

---

## 4. 可复用代码 / 公式清单

> 路径：`T`=`projects/tiktok/`，`D`=`projects/dongchedi/`，`A`=`E:/…/APPCodeObjectdemo1/projects/tiktok/`（另一仓库）。

| 优先级 | 文件 | 关键函数（行号） | 输入 → 输出 | 迁移用法 | 需改动 |
|---|---|---|---|---|---|
| ★★★ | `D/scripts/sign_ios.py`（2437 行，懂车帝 iOS，**与抖音同 wire**） | `x_argus` L205、`x_ladon` L209、`x_ss_stub` L214、`medusa_hdr20` L218、`x_medusa_hdr20_b64` L227、`gorgon_pure` L2314、`x_gorgon` L2331、`x_helios_pure` L2141、`x_medusa` L2067、`x_medusa_pure` L2077、`sign_full_offline` L2421、XG 核 `_initial/_addr_ba8/_calculate` L2219/L2204/L2236、`ce0_from_gorgon` L2297、medusa 全链 L274–700（`medusa_payload_len`/`medusa_t21_random`/`medusa_hdr34_from_buf600`/…）、`helios_digest32` L694 | kh/query/body → 6 头 | **最省成本的骨架**：把 `AID` 改 `"1128"`、`PT_VER` 改 `01 05 0a 04`、helios 换成 §2.5 的 LTC 公式（现为 AES-OFB）、medusa 头链几乎原样可用 | aid、VER4、helios 算法、deviceId 常量 |
| ★★★ | `T/scripts/tk_r264_g_pure.py`（438 行） | `ks32(key16,seed16)` L258、`enc_block` L160、`dec_block` L189、`key_expand` L218、`seed_from_r4` L267、`plain32(kh,tail)` L272、`h32_from_ks` L282 | (key16,seed16) → 32 B keystream | **抖音 x-helios 的密码核**（已实测 936/948）；也是理解"明文⊕keystream"家族的钥匙 | **零改动可用**；只需外层换 `MD5(r4‖"1128")` 派生子、tail `-712198790-1128` |
| ★★★ | `T/scripts/tk_ladon_pure_final.py`（85 行） | `nibrev`、`_md_parts`、`ks32_of`、`h32_of`、`x_ladon`、`G_from_ks`、常量 `TAIL=b'-466012054-1233'` | (r4,kh) → 48 chars | 抖音 helios 的**外层模板**（把 TAIL 与 aid 换掉即 §2.5） | tail/aid |
| ★★ | `T/scripts/tk_sign_pure.py`（90 行） | `_pt20` L31、`_make_ce0` L39、`x_gorgon` L44 | (query,body,kh) → 52 hex | 抖音 gorgon 框架（已真机样本反演验证） | VER4 → `01050a04`；import XG 核换 `D/sign_ios.py` |
| ★★ | `D/scripts/sign_ios.py` XG 核 | `_rbit` L2195、`_nibble_swap` L2199、`_addr_ba8` L2204、`_initial` L2219、`_calculate` L2236 | CE0 + PT20 → CT20 | 抖音 gorgon 的**唯一必需核**（本轮反演即用此核） | 零改动 |
| ★ | `T/scripts/tk_argus_pure_v2.py`（154 行） | `keystream` L34、`fill_outs` L38、`build_T` L44、`s1_of` L53、`sign_v2` L62、`frame_from_hits` L78 | frame/rand → argus 信封 | 抖音 argus 用不上；但其 `S1/S2/mask/fill` 结构是 **x-medusa CT 段**的候选范式（TikTok 侧已证"Medusa 反转+4B XOR 与 S2 同构"） | 需重做材料拟合 |
| ★ | `T/scripts/tc_whitebox_pure.py`（342 行） | `park_miller` L83、`env32_rand` L92、`_TCEmulator` L97、`tc_encrypt_pure` L320 | body+秒 → tc 容器 | 抖音 tc 链已知地址，可复用"仿 r2 页"方法论 | 代码页/数据页需重 dump |
| ★ | `T/scripts/devirt_common.py` L15/L26/L78 | Mach-O 段加载/RVA/反汇编 | — | **可直接用于 AwemeCore**（Mach-O） | `BIN` 指向 AwemeCore，段名/slide 常量重定 |
| ★ | `T/scripts/devirt_ops.py` L41–199 | VM 指令 operand 解码 + ALU 语义 | VM 字 → 语义 | ISA 语义库可移植（同族已互证） | opcode 表重做 |
| — | `A/scripts/eightgod_pure.py`（48 KB） | `build_registered_engine` L391、`eightgod_sign(url,header,clock,nonce,pt12,ladon,devfp,report_map)` L407 | (url, header) → 八神头 | **架构模板**：抖音 41.0.0 的签名入口拓扑与它一致（URL+CRLF header），照此形状写 `g2_sign_pure.py` | 算法本体换 iOS 41.0.0 版 |
| — | `A/scripts/helios_pure_39_4_0.py`（8 KB） | `helios36` L123、`gen_helios48` L128、`key32_of` L101、`blk16_enc` L76 | (head4,kh) → 48 chars | Android 39.4 的 helios 是 ARX 34 轮，与 iOS 41 的 LTC 版**不同族**；仅作"明文格式/长度/KAT"参照 | 不可直接用 |
| — | `T/hooks/tk_oracle_block.js`、`T/scripts/tk_oracle_server.py` | rpc `sign(url,paramsJson)` | 设备 ✓ | 抖音侧 oracle 的 ABI 参照（本任务禁设备，仅记录） | hook 点换 `AwemeCore+0x7944D2C` |

**一句话配方**：写 `projects/douyin_41_0_0/scripts/g2_sign_pure.py`，把
`D/sign_ios.py` 的骨架 + `T/tk_r264_g_pure.py` 的 LTC 核 + `T/tk_sign_pure.py` 的 gorgon 框架 + 本报告 §2 的常量（VER4=`01050a04`、helios tail `-712198790-1128`、KS20、T21、flags）拼起来，即可产出 6/7 个头的离线值。

---

## 5. 差异风险

### 5.1 四个"同族实现"的版本/常量对照（迁移时的 per-app 锚点表）

| 项 | TikTok iOS 43.8.0 | 懂车帝 iOS | **抖音 iOS 41.0.0** | 抖音 Android 39.4.0 |
|---|---|---|---|---|
| 二进制 | `MusicallyCore` 545,603,280 B | （懂车帝主二进制） | `AwemeCore` 1,036,201,232 B | `libmetasec_ml.so` 5,657,800 B |
| aid | 1233 | 36 | **1128**（sdk_aid=3019） | 1128 |
| gorgon VER4 | `21 09 03 04` / `21 03 02 05` | `01 06 09 04` | **`01 05 0a 04`** | `0x00010A04`（字节序不同表述） |
| gorgon pad | `0000`/`0080` | `0000`/`0801` | **`0000`(404)/`0148`(544)** | — |
| argus | 大信封 210–482 B，AES-CBC | `b64(LE32(kh))` | **`b64(LE32(kh))`** | byte-exact（RC4/VM） |
| ladon | 36 B LTC 版 | `b64(BE32(kh))` | **4 B 全零（gated）** | 全零 `AAAAAA==`（R108 明确 gate） |
| helios | 无此头 | 36 B AES-OFB | **36 B LTC keystream** | 36 B ARX 34 轮 |
| medusa | 无此头 | 24 B 头+T21+protobuf 报告；KS20 同字节 | **同 wire（KS20/flags/T21/长度全同）** | 271 B = 20 B 头 + 设备报告 |
| helios/medusa 常量 | `-466012054`(ladon tail) | deviceId `1295362364` | **`-712198790`** | `IID_CONST=1588093228` |
| 签名入口 | `sub_260945D0(...,423,...)`（`TTNetworkManager.addSecurityFactorBlock` block） | （未读） | 动态：`AwemeCore+0x7944D2C`（URL+CRLF header→headers） | `sub_2C7148(url, header_block)` |

### 5.2 最可能失效的点（按风险排序）

1. **x-medusa 密文体被服务端校验**（最大风险）。懂车帝"随机 CT 合法"只在该 App 首页验证过；抖音若校验 report 内容或 CT 正确性，则必须做"设备报告捕获 + 回放"（Android 39.4 判它 must-capture-hybrid）。**缓解**：先只做"结构合法 + 随机 CT"的单次 e2e 试探（§6-A2）。
2. **VER4 / pad / nonce 的服务端合法性**。VER4=`01050a04` 是从抓包反演的**事实值**，但服务端是否接受"自选 nonce/pad"未验（兄弟实现两侧都接受过自选值，风险中）。若被拒，退回"从真 token 抄 CE0"的重放策略（但会失去纯算能力）。
3. **helios/gorgon 的 khronos 一致性**。12 条 helios 失配 + 77 条 gorgon query 失配说明真实流量里存在**头复用/时间偏移**；若我们生成时 kh 与 gorgon/gorgon 内 BE32 不一致，会直接失败。**缓解**：一次签名里所有头共用同一 `kh`（本报告配方已如此）。
4. **per-app 锚点常量**：`-712198790`、aid=1128、KS20 若在 41.0.0 的不同 build/地区包里变化 → 需自标定（§6-A1 已给方法：从任意真 token 反解）。TikTok 侧的 `-466012054` 与 Android 的 `1588093228` 证明**这个字段是 per-app/per-build 的**，绝不能硬编码跨版本。
5. **VM 段地址/表不可复用**：TikTok handler 表在堆 ctx +0x740、Android 在 ctx+0x1C8；抖音 iOS 两者都没验证。**任何跨二进制硬编码地址都会失败**；AwemeCore 的 `0x792E204`/`0x7944D2C` 只能当"锚点"，实际调用要过 dylib slide。
6. **设备侧红线**：TikTok 文档明确"热钩 dispatcher/LOAD handler = 签名当场 AV 崩"（`docs/VM_PROGRESS.md:382`），抖音若同构，lead 侧动态探针要避开热分发环，只钩**冷路径/出口**（`0x7944D2C` 入口本身就是冷路径，可安全只读参数）。
7. **注册端点门禁**：Android 39.4 记录"register 端点对带 x-helios 的腿 2×2 硬拒"（`XHELIOS_REVERSED_20261114.md` §5）。抖音 iOS 41 的 948 条里 register 请求也带 helios/medusa（`register_fresh3` 属抓包集），**说明 iOS 41 的 register 未拒 helios**——但 e2e 时仍建议对注册/登录腿单独观察，避免触发风控。
8. **isecgm 不是签名链**（`static_b_isecgm.md`）：排查时不要往它身上使劲；同理 `AwemeCore __text` 无 OLLVM 迹象 ≠ 没有 VM——**VM 在 MSSDK 区**内嵌。

---

## 6. 行动建议（按 成本×成功率 排序，给 lead）

> 标注：`[设备]`=需要真机；`[反虚拟化]`=需要 VM 去混淆；`[纯离线]`=只用静态+抓包。

**A1（最省成本，先做）· 纯离线自标定脚本 `g2_selfcalib.py`** `[纯离线]`
把本报告 §2.4/§2.5 的反演算法固化成脚本：输入任意抓包（或 `sign(url)` 的 6 头），输出该 build 的 `VER4`、`pad` 集合、`helios tail 常量`、`aid`、`KS20` 一致性校验。**成本**：0.5 天；**成功率**：≈100%（本轮已在 948 条上手工走通 855+936 条）；**产出**：任何新版本/新 App 的"常量一键标定"，也是给 lead 的动态探针提供"期望值"。

**A2（最大杠杆）· 验证"x-medusa 随机 CT 合法"** `[设备]`（仅需 1 次 e2e，低风险读端点）
用 §2.6 生成"结构完全合法、CT 随机、T21 保留、hdr20/var2/0102 正确"的 medusa，替换真请求里的 x-medusa，其余 6 头用真值/自算值，观察是否 `HTTP 200 + code=0`。**成本**：0.5 天 + 1 条请求（严格单次、间隔 ≥25 s、单设备单号）；**成功率**：中高（懂车帝已证，Android 39.4 判 must-capture-hybrid 留了疑虑）；**若通过 → medusa 不再需要反虚拟化**，整条链降到"抓一次 report 即可长期纯算"。

**A3（次大杠杆）· 组 `g2_sign_pure.py`：6/7 头离线生成 + 一次 e2e** `[设备]`（仅 e2e 阶段）
按 §4"一句话配方"拼装：kh/argus/ladon/ss-stub/gorgon/helios 纯算 + medusa 结构帧。先在本地对 948 条抓包做回归（应得 gorgon ≥90%、helios ≥98%、medusa 结构 100%、argus/stub 100%），再对 1 个低风险读端点做单次 e2e。**成本**：1–2 天（大部分代码现成）；**成功率**：中高（gorgon 的 VER4 是事实值，风险在 nonce/pad 接受性与 VT 校验）。

**A4（只在 A2 失败时需要）· 把抖音 iOS 的 medusa 生产链当 VM 程序去去混淆** `[纯离线]`（+可选 `[设备]` 冷路径快照）
用 `T/devirt_common.py` + `T/devirt_ops.py`（Mach-O 加载 + ISA 语义）套 AwemeCore，目标是找到 §3.3 中 `0x792E204` 分发器的 **handler 表实例**（TikTok 是堆 ctx+0x740；抖音 Android 是 ctx+0x1C8 —— 抖音 iOS 的偏移需实测/推）与"输出 21 B/块"的发射环，再套 `devirt_xclosed.py` 求闭式。**成本**：3–7 天；**成功率**：中（同族已两证，但抖音 iOS 无任何 VM 程序 bin 现成可喂）；**依赖**：可能需要一次"冷路径快照"（避开热钩崩点）。

**A5（低成本收尾）· 抓包归因清零** `[纯离线]`
对 93 条 gorgon 失配（77 query 哈希 + 16 结构）与 12 条 helios 失配逐条归因：验证"同 PT20 不同 path"是否 TTNet 复用、helios 是否 kh±1..2（用 §2.5 公式枚举 kh 偏移）；同时确认 `x-ss-dp` 是否 `"1128"`、`x-tython`/`x-neptune` 是否也走同一签名管线。**成本**：0.5 天；**成功率**：高；**产出**：把"90% 复现"推到"≥99% 解释率"，避免误判算法缺口。

**建议顺序**：A1 → A5（并行）→ A2（决定要不要 A4）→ A3。**A3 若 e2e 成功，本任务即达成"6/7 头纯算 + medusa 结构合法"，且全部不需要反虚拟化。**

---

## 7. 引用清单

### 7.1 实际读过的文件（路径 + 行数；`[节选]`= 只读了指定区域）

**projects/tiktok/**
- `docs/SIGNATURE_LINEAGE.md`（298 行，全文）
- `docs/FINAL_STATUS_20261018.md`（60 行，全文）
- `docs/X_CYLONS_FINAL_20261020.md`（84 行，全文）
- `docs/VM_DEVIRT_REPORT.md`（71,818 B，前 60 行 + 关键词区）`[节选]`
- `docs/VM_PROGRESS.md`（365,201 B，L530–720 + L96/L200/L382）`[节选]`
- `docs/vm/README.md`（全文）
- `docs/vm/VM_OPCODE_HANDLERS.md`（25,119 B，L222–226 / L264 区）`[节选]`
- `docs/GOAL_ARGUS_PURE.md`（82,444 B，L298 / L318 区）`[节选]`
- `docs/NEWDEV_IPHONEX.md`（23,731 B，L186 区）`[节选]`
- `scripts/tk_sign_pure.py`（90 行，全文）
- `scripts/tk_ladon_pure_final.py`（85 行，全文）
- `scripts/tk_r264_g_pure.py`（438 行；docstring + `def` 索引 + `ks32/plain32/h32` 区）
- `scripts/tk_argus_pure_v2.py`（154 行；`def` 索引）
- `scripts/tc_whitebox_pure.py`（342 行；`def` 索引）
- `scripts/devirt_common.py`（151 行；`def`/常量索引）
- `scripts/devirt_ops.py`（204 行；`def`/op 索引）

**projects/dongchedi/**
- `scripts/sign_ios.py`（2437 行；头部 docstring + 常量区 + 全部 `def` 索引 + XG 核/cep 反解实现区）
- `docs/TIKTOK_ANDROID_VS_DONGCHEDI_IOS.md`（5 KB，全文要点）
- `docs/MEDUSA_HELIOS.md`（1279 行；仅目录/小节标题与 §0.20/§0.22/§0.47/§0.48 锚点）

**抖音 Android 39.4.0（另一仓库 `E:/…/APPCodeObjectdemo1/projects/tiktok/`）**
- `docs/XHELIOS_REVERSED_20261114.md`（22 KB，要点）
- `docs/METASEC_VM_DEVIRT.md`（271 KB；R92–R143 区要点）
- `scripts/metasec_vm.py`（267 KB；类/函数索引）、`scripts/eightgod_pure.py`（48 KB；函数索引）、`scripts/helios_pure_39_4_0.py`（8 KB；函数索引）

**projects/douyin_41_0_0/**
- `artifacts/flows_*.json`（12 文件，2098 条 flow）——**本轮所有抖音头值的唯一实证来源**
- `docs/static_f_mssdk_crypt.md`（415 行；§4.2/§4.3/§5/§9 区）
- `docs/static_b_isecgm.md`（254 行，要点）
- `docs/static_b_signature_core.md`（277 行，要点）
- `docs/dynamic_tc_container.md`（100 行，要点）

### 7.2 最关键但没时间细读的文件（后续应读）

- `projects/tiktok/docs/VM_INTERPRETER_SPEC.md`（43 KB）——VM ISA 的正式规范，A4 的必读；
- `projects/tiktok/docs/vm/UNICORN_TVM.md`（18 KB）——VM 解释器实现说明；
- `projects/tiktok/docs/VM_WHITEBOX_20261018.md`（137 KB）——dispatcher 反汇编/白盒方法论；
- `projects/tiktok/docs/TC_WHITEBOX.md`（30 KB）——tc VM 的 1829→2705 指令闭包过程（抖音 tc 可套）；
- `projects/tiktok/docs/ARGUS_ANALYSIS.md`（40 KB）+ `ARGUS_LIVE_CAPTURE_20261013.md`（144 KB）——TikTok argus 大信封的完整证据链（若将来抖音 argus 回到"大 blob"形态可用）；
- `projects/tiktok/docs/H29_ENTRY_SEED_20261014.md`（171 KB）——入口种子/材料捕获工艺；
- `projects/dongchedi/docs/MEDUSA_HELIOS.md` §0.47/§0.48（L1227/L1246）——**medusa 密文体离线复现的完整解法+e2e 配方，A2/A4 的最高价值参考**；
- `E:/…/docs/SIGNATURE_PROGRESS.md`（435 KB）、`EIGHTGOD_FINAL.md`（58 KB）、`DELIVERY_PURE_CLIENT_E2E_20261113.md`（77 KB）——Android 39.4 的全量台账与 e2e 交付形态；
- `projects/douyin_41_0_0/docs/static_e_mssdk.md`（50 KB）、`static_b_header_gen3.md`（38 KB）、`dynamic_register_chain.md`（37 KB）——本项目内尚未细读的头名/生成链证据。

---

## 附录 A · 本轮实验的可复现最小公式（`[G2-EXP]`，A/B 级）

```text
# 1) x-argus（A, 948/948）
x-argus = b64(LE32(khronos))                       # 8 chars

# 2) x-ladon（A, 948/948）
x-ladon = b64(b"\x00"*4)                           # "AAAAAA=="

# 3) x-gorgon（A：帧结构 948/948；PT20 反演 855/948；VER4 票数 932/948）
CE0      = [0x05, pad_lo, 0x50, nonce_lo, 0x47, 0x1E, pad_hi, nonce_hi]
K20      = _initial([0]*20, _addr_ba8(CE0))        # dongchedi sign_ios.py:2219/:2204
PT20     = MD5(query)[:4] + MD5(body)[:4] + b"\x00"*4 + bytes.fromhex("01050a04") + BE32(khronos)
CT20     = _calculate([p ^ k for p, k in zip(PT20, K20)])       # :2236
x-gorgon = ("8404" + bytes([CE0[7],CE0[3],CE0[1],CE0[6]]) + bytes(CT20)).hex()
# 反演（用于自标定）：d[i]=rbit(((~y[i])&0xFF)^0x14); x[i+1]=nswap(x[i])^d[i];
#   闭合约束 nswap(x[19])^y[0]==d[19] → 唯一 x[0]；pt = x ^ K20

# 4) x-helios（A：936/948）
M       = MD5(r4_raw(4B) + b"1128")
key16   = nibrev(M[:8].hex()).encode()             # tk_ladon_pure_final.nibrev
seed16  = M[8:16].hex().encode()
KS32    = ks32(key16, seed16)                      # tk_r264_g_pure.py:258
PLAIN32 = pkcs7_32(f"{khronos}-{-712198790}-1128".encode())
x-helios= b64(r4_raw + bytes(a ^ b for a, b in zip(PLAIN32, KS32)))   # 48 chars

# 5) x-medusa（结构 A；CT 段 UNVERIFIED）
hdr20   = bytes(b ^ k for b, k in zip(LE32(khronos) * 5, bytes.fromhex("05000000" "2d4b4fca" "49750d43" "3fb5ae2c" "226dcc56")))
raw     = hdr20 + var2(2B, 随机) + b"\x01\x02" + payload    # len(payload) ≡ 5 (mod 16)
# payload = CT(16k+?) + T21；T21 = body11 ‖ 0xFF ‖ tag3 ‖ 0xFF ‖ tag3 ‖ tail2
# b64(raw) → x-medusa；CT 段可用随机值试服务端（懂车帝已证 random-legal，抖音待验）

# 6) x-ss-stub（A, 125/125）
x-ss-stub = MD5(body).hex().upper()
```

> 校验口径提醒：以上均为**离线对抓包的逐字节复现**，除 A2/A3 明确标注 e2e 外，**服务端接受性一律 UNVERIFIED**。
