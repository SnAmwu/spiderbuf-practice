# 抖音 iOS 41.0.0 — 签名头 X-Helios / X-Medusa / X-Argus 离线静态分析（static_i）

> 目标工程：`projects/douyin_41_0_0/`；主二进制 `ipa/app_bundle/AwemeCore`（1,036,201,232 B，arm64，`vaddr==fileoff`，运行时 base=**0x280000000**）。
> 范围：**只读离线**（无设备、无联网），仅用既有抓包 + 二进制。复跑：`python scripts/static_i_analyze.py`（4.8 s，产物 `binary_analysis/static_i_meta_headers.json`、`static_i_stats.json`）。
> 证据等级：**A** = 全样本逐字节命中且可复跑；**B** = 强结构证据但缺一环（多假设并存）；**C/UNVERIFIED** = 无直接证据。

---

## 0. 结论速览

| 头 | 长度 | 结论 | 等级 | 离线可否复现 |
|---|---|---|---|---|
| **X-Argus** | 4B | `b64(LE32(unix 秒))` | A（本项目既有 695/695 + 本次 86/86 复核） | ✅ |
| **X-Ladon** | 4B | `b64(4×0x00)`，常量 | A（86/86） | ✅ |
| **X-Khronos** | 10B | 十进制 unix 秒，**sign 函数内部**取当前秒（与 sg_in 时间戳同秒/相邻秒：74/86 在 ±1s 内，`kh-floor(ts)∈{0:62,+1:12,-1:11}`，1 例 -6s 为 hook 线程延迟离群） | A | ✅ 生成，值不可预判（服务端容忍 ±） |
| **X-Helios** | **36B** | `seed4(4B, RNG 非时间) ‖ h32(32B) = pt ⊕ keystream`（**XOR/OFB 掩码，不是 hash**）；`pt[0:10]=ascii(khronos)`、`pt[10]='-'`；`pt` 全长 31B → PKCS7(31)→32B，与 dongchedi `HELIOS seed4‖digest32(AES-128-OFB)` 同构 | 结构 A / 具体 K·IV **UNVERIFIED** | 结构 ✅；摘要需动态 dump key/iv |
| **X-Medusa** | 445–1387B | `raw = hdr20 ‖ var2(2) ‖ 0102 ‖ CT(16 对齐) ‖ T21(21B)`；**hdr20 = 5×LE32(khronos) XOR KS20（常量已解）**；CT = device-scope 加密（同族公共 K/IV 已否证） | hdr20 A / 布局 A / CT 密钥 **UNVERIFIED** | 前 24B+长度 ✅；CT ❌ |
| **X-Gorgon**（旁证） | 26B | `PT20 = md5(query)[0:4] ‖ md5(body)[0:4] ‖ 00000000 ‖ 01050a04 ‖ BE32(khronos)` | A/B（86/86 + 23/33 body） | ✅ 结构；CE0 8B 已映射 |

**总样本**：45(st1) + 41(sg2) + 45(h2 unique) = **131 个 sign 样本**（khronos 1794820342..1794820554）；h2 中 5 个 X-Medusa 被 hook 的 `readUtf8String(max=1024)` 截断（b64=1024），已排除。所有结论均由脚本重算，非人工挑选。

---

## 1. 生产者定位（Q4 前置，已动态确认）

捕捉 `st1` 里的 `sg_hook` 给出签名入口，二进制核对如下（`static_i_stats.json → static`）：

| 项 | VA（=fileoff） | 运行时 VA | 所属节 |
|---|---|---|---|
| 函数指针槽 | `0x3BE72E60` | `0x280000000+0x3BE72E60` | `__DATA.__common`（**BSS，fileoff=0，运行时写入指针**） |
| 签名函数 | `0x7944D2C` | `0x287944D2C` | `__TEXT.__text`（`sub sp,sp,#0xa0`：`ff8302d1 fc6f04a9 fa6705a9 f85f06a9`） |
| Medusa KS mask 后 16B | `0x2A2E30E0` | — | `__TEXT.__const`（段 `0x29D808C0+0x105CAB6`） |

**ABI（已由 `hooks/hdr_sign2.js` 在真机验证）**：

```
char* sign(const char* url /*x0*/, const char* extra_headers /*x1*/);   // 返回 x0 = 头块 char*
```

- 一次调用内**同时生成 6 头**（含 X-Khronos），输出为 CRLF 拼接块：`X-Argus..X-Gorgon..X-Helios..X-Khronos..X-Ladon..X-Medusa`；
- **输入只有 url + 既有头，body 不参与**（body 由独立的 `X-SS-STUB = MD5(body).hex().upper()` 处理，在 `0x12E5410C` 附近）；
- 即：6 头是 (url, headers, 设备态, 时间) 的函数，X-Medusa 的 report protobuf 由 url/请求类型驱动（见 §3.3）。

---

## 2. X-Helios 36B（Q1）

### 2.1 结构（A）
- 131/131 恒 **36B**（b64 恒 48 字符）；`seed4 = X[0:4]`、`h32 = X[4:36]`；
- `seed4` 与 khronos/时间**无关**：8 个候选（LE32/BE32(kh)、LE32(kh-1)、floor(ts)、round(ts)、ts*1000 的 LE/BE、~LE32(kh)）命中 **NONE**；`seed4` 作为 LE32 均匀分布（min 10,644,238 / max 2,136,553,271），86 个样本 **85 个不同值**。

### 2.2 `h32 = pt ⊕ keystream`，不是 hash（A，最强证据）
st1 内同一 URL（`log0-misc-hl.amemv.com/service/2/app_log/performance/p2/...`，663 chars，同 tid）在 0.76 s 内被签两次（kh `1794820502`→`1794820503`），观测：

```
seed4 两次完全相同 = bd3a7c6b
h32A = 264cdbc932ba29e2216b5b4f76eeff3b47518fc36626c35e6e51c438d90ac10f
h32B = 264cdbc932ba29e2216a5b4f76eeff3b47518fc36626c35e6e51c438d90ac10f
                      ↑ 仅 index 9 一个字节不同 (0x6b vs 0x6a，差值 0x01)
```

- kh 末位 `'2'^'3' = 0x01` 精确传导到 h32 同一位置 → `h32 = pt ⊕ KS`，且 **`h32[0:10]=ascii(khronos)`、`h32[10]='-'` 保持**；
- 若 h32 是任何哈希，改 1 字节明文必然雪崩（32B 全变）→ **h32≠hash 被否证**；同时 keystream(=pt⊕h32) 32B 全等 → 该次重签**复用了 nonce 材料**（同 URL 重签缓存/对象复用，机制 UNVERIFIED）；
- 该样本 medusa 的 `var2(2B)` 也与之相同（86 样本中唯一重复的 var2），互相印证"同一签名上下文被复用"。

### 2.3 明文格式与长度自洽（B）
- 36B 输出 ⇒ OFB/PKCS7 前明文须为 **31B**（31→pad 1→32B 密文；若 32B 明文则 pad 16→48B，与观测矛盾）；
- URL 中 `device_id=234668571821418`（**15 位**，86/86 出现）、`aid=1128`（4 位）⇒ `"{khronos}-{device_id}-{aid}"` = 10+1+15+1+4 = **31B** ✔ 自洽；若用 16 位 `iid` 则 32B→48B，违反观测；
- 与 dongchedi 已 e2e 验证的 `HELIOS_LAYOUT="seed4||digest32"`、`digest32=AES-128-OFB(key=hex32[0:16] ASCII, iv=hex32[16:32] ASCII, PKCS7("{kh}-{did}-{aid}"))` **完全同构**（同 SDK 家族）。

### 2.4 公式候选的否证（A）
| 候选 | 结果 |
|---|---|
| TikTok X-Ladon 公式 `h32=PLAIN32⊕KS32`，`M=md5(r4‖"1233")`，`r4=seed4`（及 seed4_rev / md5(seed4)[:4] / seed4^khLE 4 变体） | **0/344 匹配 → REJECTED** |
| `h32` = md5/sha1/sha256(url / path / query / path+query / extra / url+extra / path+query+extra) | **0/86 全组合 → REJECTED** |
| `h32` 结构 = r4‖h32 同 TikTok 形（4+32） | ACCEPT（尺寸与 dongchedi HELIOS_LAYOUT 一致） |

**关于"2^32 内反解 r4"的可行性推导（任务要求的形式化回答）**：
- 若 `r4` 就是传输字段 `seed4`：直接代入 TikTok 公式，86 样本 ×4 变体 **0/344 命中 ⇒ 该具体公式否证**（不需要搜索）；
- 若 `r4` 是**隐藏量**（不传输）：`h32 = pt ⊕ KS32`，其中 `KS32=[G(M[0:8].hex()), chain_step(·)]`、`M=md5(r4‖b"1233")` —— key 与 seed **都由 r4 唯一决定**，所以对 2^32 个 r4 枚举即可逐样本反解：单样本代价 ≈ 4.3e9 ×(1×MD5 + 2×LTC 块)，C 实现估 30–60 min/核（可多核）；先解 1 样本，得到的 r4 再用其它 3 个样本验证（改 kh 单字节即可单独判真伪）；
- **但该变体优先级最低**：(i) r4 不传输 ⇒ 服务端无法复算，与 TikTok"服务端可验证"设计相悖；(ii) 与同族 dongchedi 已 e2e 验证的 AES-128-OFB 公式冲突（两者对同一 36B 给出不同生成路径）。因此列为可选实验 E6，不作为主线。

### 2.5 仍未定（UNVERIFIED）
1. keystream 的生成器：**AES-128-OFB（dongchedi 公式）** vs LTC 链（TikTok）——抖音数据上无法离线区分，因为 key/iv 不出现在 36B 中；
2. `hex32`（K/IV 来源）与 `seed4` 的生成源（RNG 状态/设备时基）——只能动态；
3. 1 例 nonce 复用的触发条件（同 URL 同秒级窗口？请求对象复用？）。

### 2.6 可验证公式假设 H1（供动态实验）
```
pt31 = ascii(str(khronos)) + b'-' + ascii(device_id_15) + b'-' + ascii(aid)      # 31B
key  = hex32[0:16].encode()   # 16 个 ASCII 字符，不是 bytes.fromhex
iv   = hex32[16:32].encode()
digest32 = AES-128-OFB-CBC? -> OFB(key, iv, PKCS7(pt31, 16))                    # 32B
X-Helios = seed4(4B, RNG/设备时基) || digest32
验证判据：动态 dump 任意 3 组 (key,iv,pt)→digest32，离线逐字节一致；且改 kh 单字节仅动 digest32 对应位置（OFB 特征，已被 §2.2 观测支持）
```

---

## 3. X-Medusa（Q2）

### 3.1 布局（A，126/126 有效样本）
```
raw = b64decode(X-Medusa)
raw[0:20]   hdr20  = 5 × LE32(khronos) XOR MEDUSA_KS20           # 已解，A
raw[20:22]  var2   = 2B 变化值（86 样本 85 个唯一，仅重签对重复）  # ②随机/B
raw[22:24]  == 01 02                                              # 126/126（同 dongchedi MEDUSA_BODY_FLAGS）
raw[24:-21] CT     = pkcs7(report)，长度 16 对齐                  # A
raw[-21:]   T21    = body11(11B) ‖ 0xff ‖ tag3A ‖ 0xff ‖ tag3B ‖ tail2(2B)
```
- `MEDUSA_KS20 = 05 00 00 00 2d4b4fca 49750d43 3fb5ae2c 226dcc56`（同 dongchedi 常量）；
- **二进制同源证明**：`MEDUSA_KS20[4:20]` 在 AwemeCore **唯一命中**于 fileoff **`0x2A2E30E0`**（`__TEXT.__const`），前后 96B：
  ```
  0x2A2E30C0: f8ff..ff  f0ff..ff  e8ff..ff  e0ff..ff        # -8/-16/-24/-32 mask 常量
  0x2A2E30E0: 2d4b4fca49750d433fb5ae2c226dcc56  60ea000000000000 e803000000000000
  0x2A2E3100: dd871667569117ec57911fe7dc8d2dea  00000000 02000000 02000000 01000000
  0x2A2E3120: 0008040c020a060e0109050d030b070f              # LTC nibble-reverse 表（同 TikTok LTC）
  ```
  即：**KS mask 与 LTC 密码学常量/表共处一页** → 抖音 Medusa/hash 体系与 dongchedi/TikTok 同一 metasec 实现族（A）。
- hdr20 全量命中：st1+sg2 **86/86**，h2 独立族 **40/40**（另有 5 个被 1024B 截断）→ 合计 **126/126**。

### 3.2 "首 16B = 4 个 LE32、word0 与 khronos 差 ±3/±5" 的解释（A）
`word0 = LE32(kh) XOR 0x05000000`（因为 `KS20[0:4]=05000000`），XOR 0x05 恰好产生 **±3/±5** 的十进制差：
- 观测差值分布：`{-5: 21, +5: 25, +3: 21, -3: 19}`（86 样本）= 与 `LE32(kh)^5 - kh` 的理论集合 **完全一致**；
- word1..word3 同理为 `LE32(kh) XOR KS20[4:8/8:12/12:16]`；word4 = `LE32(kh) XOR 0x226dcc56`。
即"±3/±5"不是独立时间偏差，而是**常量掩码 XOR 的低字节进位假象**。

### 3.3 长度族 ↔ 请求类型（A）
`raw = 45 + CT`，CT ∈ {608, 624, 992}（16 对齐 100%）；b64 ∈ {872, 892, 1384}：

| raw | b64 | CT | 出现端点（st1+sg2） |
|---|---|---|---|
| **653** | 872 | 608 | 默认族（49）：api3-normal/platform、log0 app_log performance、webcast、mon0 collect、pitaya、ecset … |
| **669** | 892 | 624 | 27：`/src/server/v2/package`、`monitor/appmonitor/v5/batch_settings`、`aweme/v1/check/in/`、`service/2/app_log(_forward)/`、`app_log/performance/p2/`、`webcast/v2/tab/` |
| **1037** | 1384 | 992 | 10：**全部** `mssdk3-normal-lq.zijieapi.com/ri/report`（metasec 上报，report protobuf +384B=24×16） |

- 与 URL 总长无单调关系；长度由 **report protobuf 内容（请求类型/路径/埋点字段）** 决定；
- h2 独立族同分布（653:32 / 669:8），未见 1037（该端点不走这条 set-header 路径）。

### 3.4 T21 尾（B+，126/126 确定关系）
```
body11  = t[0:11]   随机
t[11]   = 0xff      126/126
tag3A   = t[12:15]
t[15]   = 0xff      126/126
tag3B   = t[16:19]  满足: tag3B[0]=tag3A[0]、tag3B[1]=tag3A[1]-1、tag3B[2]=tag3A[2]±8
tail2   = t[19:21]  随机
```
观测：`d0=tag3B[0]-tag3A[0] ≡ 0`（126/126）、`d1 ≡ 0xff(-1)`（126/126）、`d2 ∈ {+8:67, -8:59}`（126/126）。dongchedi 生成器写"同 tag3 两次"，抖音实际带固定扰动 → **抖音侧 T21 生成语义与 dongchedi 不完全相同（UNVERIFIED 成因）**。

### 3.5 AES / 固定 key 假设（REJECTED，A）
以同族已知常量试解 `CT = raw[24:-21]`，判据 = 随机基线（明文随机时 `lt80≈0.5`、protobuf 前缀率 `proto≈0.02`）+ PKCS7 合法性：

| key 候选 | IV 候选 | 模式 | lt80 | proto | PKCS7 合法 |
|---|---|---|---|---|---|
| TikTok X-Argus K `c60b435f…95c0` | TikTok IV `7c02b86f…17e5` | CBC/ECB | 0.49–0.50 | 0.019–0.022 | 0/24 |
| TikTok LTC key `4b4c7621…e6a8` | 同上/zero | CBC/ECB | 0.49–0.50 | 0.02 | 0/24 |
| dongchedi `MEDUSA_KEY20[0:16]` / `[4:20]` | — | CBC/ECB | ≈0.5 | 0.02 | 0/24 |
| `MEDUSA_KS20[4:20]` | — | CBC/ECB | 0.51 | 0.022 | — |
| **原始 CT 基线** | — | — | **0.505** | **0.019** | — |

→ 全部与随机基线不可区分；**不满足** dongchedi「MEDUSA_KEY20=②一次采集、同设备跨请求稳定」的可离线试解形态。结论：抖音 Medusa 的 CT 使用 **device-scope 密钥**（或非 AES-CBC 结构），离线不可解；需 ②采集 / 动态 dump。

---

## 4. X-Argus / X-Ladon / X-Khronos（复核）

- `X-Argus = b64(LE32(unix 秒))`：st1+sg2 **86/86**、h2 独立族 **45/45**（脚本 `check_argus_ladon_khronos` + `analyze_medusa.h2`）；与既有 695/695 一致 —— **A**；
- `X-Ladon = b64(00000000)`：86/86 + h2 45/45 全零 —— **A**（注意：与 dongchedi iOS 的 `b64(BE32(kh))` 不同，抖音 iOS 为常量）；
- `X-Helios` 恒 36B：86/86 + h2 45/45 —— **A**；
- `X-Khronos`：`int` 十进制 unix 秒，由 sign 内部取当前秒（不是透传 sg_in 的毫秒）：`|ts_in - kh| ≤ 1s` 74/86，`kh - floor(ts_in)` 分布 `{0:62, +1:12, -1:11, -6:1}`（-6s 为抓包线程延迟离群）→ sign 取的是**执行时刻**的系统秒。

---

## 5. 包含关系 / 与 URL·body·头 的关系（Q3）

| 头字段 | 与 URL/body/headers 的包含关系 | 证据 |
|---|---|---|
| **X-Gorgon PT20[0:4]** | `== md5(URL query string)[0:4]` —— **完全命中 86/86**（st1+sg2） | A（本项目此前记为"不匹配"，本次修正） |
| X-Gorgon PT20[4:8] | `== md5(body)[0:4]`；空 body 时 `d41d8cd9`(md5(""))或 0；用 h2 的 `X-SS-STUB=hex(MD5(body))` 交叉验证 **23/33 命中** | B |
| X-Gorgon PT20[8:12] / [12:16] / [16:20] | `00000000` / `01050a04`(iOS 版本常量) / `BE32(khronos)` 均 86/86 | A |
| **X-Helios h32** | 与 md5/sha1/sha256(url/path/query/extra/组合) **全部 0 命中**；唯一明文包含 = `pt[0:10]=ascii(khronos)` 与 `pt[10]='-'` | A（否证 hash 类）+ A（前缀） |
| **X-Medusa** | 明文部分只有 `hdr20=khronos 派生`；CT 内**无** URL/hash 明文（熵 7.63 bit/B，无 0 区、无 CRC 结构）；dongchedi 的 report 字段 `f14=SM3(query)[0:6]` 在抖音侧**无法离线验证** | A（CT 无明文）/ UNVERIFIED（report 字段构成） |
| X-Argus / X-Ladon | 只含 khronos / 常量，无 URL 依赖 | A |

附：X-Gorgon `CE0` 8B 由密文头直接映射 `ce0=[0x05,g[4],0x50,g[3],0x47,0x1e,g[5],g[2]]`（86/86 反演唯一解，PT20 逐样本解出）。

---

## 6. 静态证据（二进制）

| 项 | 结果 |
|---|---|
| 头名字符串 | `X-Helios / X-Medusa / X-Khronos / X-Ladon / X-Argus / x-helios / X-HELIOS` 在整份 AwemeCore **0 命中** → 头名由 VM/混淆数据生成（与 `docs/static_b_header_gen.md` 一致），静态字符串链断 |
| MEDUSA_KS20[4:20] | 唯一命中 `0x2A2E30E0`（见 §3.1）；**完整 20B 不连续存在**（首 word `0x05000000` 来自指令立即数或分散常量） |
| LTC nibble-reverse 表 | `0x2A2E3120` = `00 08 04 0c 02 0a 06 0e 01 09 05 0d 03 0b 07 0f`（与 TikTok LTC `nibrev` 完全一致）→ 同族密码学实现的**静态硬证据** |
| ADRP xref | `__text`（`0x8000+0x283CAA14`）内 ADRP 总数 16,452,111，**指向 `__const` 页 `0x2A2E3000` 的 229 处**（区间 `0x79954D4` … `0x27E755B8`，集中在 VM 入口 `0x7944D2C` 之后的 handler/常量区）；但 `ADRP+ADD` 精确到 `0x2A2E30E0` 的 xref **0 处**（16B 常量用 `LDR q,[base,#imm]` 类装载）→ 常量读取点必须动态观察 |
| 签名窗口 CommonCrypto | 45 个 `[sg_in._ts, sg_out._ts]` 窗口：**41 个 0 次 CC_MD5、44 个 0 次 CCHmac**；仅 4 个窗口有 md5（1–17 次，输入全是 UI 缓存图像/applog/`MGCopyAnswer` 类字符串，无签名头名）、1 个窗口有 HMAC（applog）。→ **X-Helios/X-Medusa/X-Gorgon 不经系统 CC_MD5/CCHMAC**（自带实现或 VM 内联），故无法用 CC hook 归因（A） |

---

## 7. 动态 hook 落点与方案（Q4）

### 7.1 签名入口（首选，已知可用）
```js
// base = Module.findBaseAddress("AwemeCore")  // 真机 0x280000000
const slot = base.add(0x3BE72E60);           // __DATA.__common(BSS) 函数指针槽
const fn   = slot.readPointer();             // = base + 0x7944D2C
Interceptor.attach(fn, {
  onEnter(args) {
    this.url = args[0];                      // const char* 完整 URL
    this.hdr = args[1];                      // const char* 既有请求头(CRLF)
    Stalker.follow(Process.getCurrentThreadId(), {events:{call:true,ret:false}}); // 采 call 目标
  },
  onLeave(ret) {
    Stalker.unfollow(); Stalker.flush();
    const block = ret.readUtf8String();      // 6 头 CRLF 块：in->out 全量（离线验证器输入）
  }
});
```
- **可用性**：本仓 `hooks/hdr_sign2.js` 已在真机跑通该槽；`sg_hook` 记录 `rel=0x7944d2c`；
- **产出**：任意请求的 (url, extra, 6 头) 三元组 → 直接喂 `scripts/static_i_analyze.py` 的离线验证器扩样本，无需 body/HTTP。

### 7.2 密码学常量页（用于解出 helios digest32 / medusa CT）
`__TEXT.__const` 页 **`0x2A2E3000`**（含 KS20 tail16 @`0x2A2E30E0`、LTC nibrev @`0x2A2E3120`、LE64 60000/1000、16B 常量）：
1. `Stalker` follow sign 调用，`events:{call:true}` 收集调用目标集，按目标地址聚类出 AES/LTC 例程（预期在 `0x79xxxxx`–`0x7Axxxxx` 区，ADRP 229 处都指该页）；
2. 对命中例程 `Interceptor.attach`，入口 dump `x0..x8`（key/iv/pt/len 指针），出口 dump 输出缓冲 → 得到 helios 的 `(hex32, pt, digest32)` 与 medusa 的 `(key/iv, pt, ct)` 四元组；
3. 页级首访陷阱（可选）：`Process.setExceptionHandler` + `mprotect(0x2A2E3000, 4096, PROT_NONE)` 捕第一个读者（会大量误命中，取首批 PC 即可），再在这些 PC 定点 hook；
4. Medusa 输出缓冲：`onLeave` 后对 `ret` 附近 `Memory.scan` 搜 `01 02` / `ff` 标志，定位 var2、T21 的写入者（`raw[22:24]` 与 `t[11]/t[15]` 是稳定地标）。

### 7.3 ABI/参数备忘
- 签名函数 `x0=url const char*`、`x1=extra_headers const char*`，返回 `x0`；无 ObjC/Swift 层，纯 C 函数；
- 若走 VM 解释器内部（`0x7944D2C` 起即 VM 入口），**不要在 VM 中途 hook handler 表**（dongchedi 经验：`MEDUSA_CIPHER_RVA=0xEABF0A0` 为 sign-VM 解释器，禁钩），应在**调用边界**（入口/返回）dump，或在 VM 外的 AES 实现处 dump。

---

## 8. UNVERIFIED 清单（字段粒度）

1. **X-Helios h32 keystream 生成器**：AES-128-OFB（dongchedi 假设）vs LTC 链（TikTok）未区分；key/iv（`hex32`）来源未取到（36B 中不含）。
2. **X-Helios seed4 生成源**：无时间关系（8 候选 NONE）；1 例 nonce 复用机制未明。
3. **X-Helios pt 尾部字段**：`{device_id}-{aid}` 仅由长度自洽（31B）+ 单字节传导支持（B），未 dump 明文。
4. **X-Medusa CT 密钥材料**：同族公共 K/IV 已否证（5 key×2 IV×2 模式，PKCS7 0/24）；预期 device-scope，需 ②采集或动态。
5. **X-Medusa report protobuf 字段构成**：只有 dongchedi 旁证（f14=SM3(query)[0:6]），抖音侧未验证。
6. **X-Medusa T21**：`tag3B=[tag3A[0], tag3A[1]-1, tag3A[2]±8]` 关系确定（126/126），成因/校验语义未明。
7. **X-Gorgon PT20[4:8]**：`=md5(body)[0:4]` 在 23/33 命中，10 例不一致（事务分组错位或 body 编码差异）。
8. **X-Khronos 与服务端容忍窗口**：仅知是独立取时钟的 unix 秒，未做单变量（不可离线）。

---

## 9. 后续实验设计（可证伪）

| id | 目标 | 做法 | 成功判据 |
|---|---|---|---|
| E1 | 解出 helios digest32 | §7.2 Stalker + 定点 hook，dump `(hex32/pt/digest32)` ≥3 组 | 离线按 H1（§2.6）复算 digest32 **逐字节一致**；改 kh 单字节只动对应位（OFB 验证） |
| E2 | 解出 medusa CT | §7.2 对 medusa 输出缓冲 scan `0102/ff` 定位，dump 密钥与 16B 块链 | 离线复算 CT 前 16B + T21 **逐字节一致** |
| E3 | T21 语义 | 同 URL 两次签名 dump 21B 尾 + 对应 tag 生成入口 | 解释固定差 `(-1, ±8)` 的来源（校验位/CRC 两段？） |
| E4 | X-Gorgon PT20[4:8] | 扩带 body 的 POST 样本，或 hook 内层 PT20 生成函数 | 45/45 命中 md5(body)[0:4]（当前 23/33） |
| E5 | seed4 源 | sign 内 dump seed4 写入点调用栈（Stalker 目标 + backtrace） | 3 次冷启动复现 seed4 序列（RNG 可重放） |
| E6（可选） | 隐藏 r4 变体 | C/Rust 多核枚举 2^32 个 `r4`：`KS32=ks32(md5(r4‖"1233"))` 与观测 `h32⊕pt31` 比对，先 1 样本再验 3 样本 | 命中即该公式成立；0 命中则该变体彻底否证（当前 0/344 已否证 r4=seed4 的子情形） |

---

## 10. 复跑与产物

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\douyin_41_0_0
$env:PYTHONIOENCODING='utf-8'
python scripts/static_i_analyze.py              # 全量，4.8s（含 1GB 二进制 mmap+ADRP numpy 扫描）
python scripts/static_i_analyze.py --no-adrp    # 跳静态 ADRP 扫描
```
- `binary_analysis/static_i_meta_headers.json`：结论/证据等级/UNVERIFIED/实验设计/hook 方案（机器可读）；
- `binary_analysis/static_i_stats.json`：全部原始统计（长度族、PT20 slots、T21 分布、AES 试解、ADRP、段映射）；
- 依赖：`Crypto`（pycryptodome）、`numpy`、`capstone`（可选）；复用 `scripts/gorgon_invert.py`（未修改）、`projects/tiktok/scripts/tk_ladon_pure_final.py`（作反证）。

---

## 11. 追加：X-Helios 精确公式一致性对拍（A 级，翻案 §2.4 的"TikTok 公式否证"）

**结论：抖音 X-Helios 的 digest32 与 lead 侧 `scripts/g23_sign.py` 的 g23 公式完全一致——182/182 样本逐字节复算命中（bad=0）。**
§2.4 的 "0/344 REJECT" 否证的是 **TikTok X-Ladon 公式**（不同常量/AID/派生），不是抖音真实公式；两者只共享 `r4‖h32` 外形与 LTC KS32 掩码结构。

样本集合（182）：`st_st1` 45 + `st_st2` 51 + `sg_sg2` 41 + `h2_h2b` 45（每 src 均 100% 命中）。

### 11.1 精确公式（可复跑，`scripts/static_i_medusa_key.py` 的 `helios_calc()`）

```text
1) r4      = X-Helios[0:4]                     # 36B 的头 4 字节（seed4）
2) M       = MD5(r4 ‖ b"1128")                 # AID=1128（抖音），不是 b"1233"
3) key16   = nibrev(M[0:8].hex())              # 每 4 个 hex 字符反转后取 UTF-8/ASCII 16B
4) seed16  = M[8:16].hex()                     # ASCII 16B
5) KS32    = ks32(key16, seed16)               # tk_r264_g_pure：U(seed16)‖U²(seed16)
                                               # U = LTC 定制密码逆块，RK=build_dk_region(key16)
6) PLAIN25 = str(khronos).encode() + b"-712198790-1128"
7) PT32    = PKCS7_pad(PLAIN25, 16)            # 25B → 补 7 字节 0x07
8) h32     = PT32 ⊕ KS32 ;  X-Helios = b64(r4 ‖ h32)   (36B / base64 48 字符)
```

### 11.2 变体消融（182 样本下各项"ok 计数"）

| 变体 | ok | 说明 |
|---|---|---|
| `g23 \| g23` | **182** | 基准，全命中 |
| `g23 \| pad07` | **182** | 25B 明文的 PKCS7 恰好 = `0x07×7`，与硬补 `0x07×7` 等价（非独立证据） |
| `g23 \| tail-only` / `g23 \| zero-pad` | 0 | 明文尾必须完整含 `-712198790-1128`；补位必须是 PKCS7 |
| `g23 \| tiktok-466` | 0 | 换回 TikTok 的 `-466012054-1233` 即全 miss |
| `g23-nonibrev \| *` / `g23-nibrev8 \| *` | 0 | `key16` 必须 nibrev（按 4 hex 反转），少反转 8 字符变体也 miss |
| `g23-md5-noaid \| *` / `tiktok-1233 \| *` | 0 | MD5 输入必须含 `b"1128"`；换 `b"1233"` 全 miss |

→ 三个细节**缺一不可**：MD5 输入含 AID=`1128`、`key16` 用 nibrev、明文尾 `-712198790-1128` + PKCS7。

### 11.3 与 §2.4 差分证据自洽

同一 URL 重签对（st1 n=19 kh=1794820502 / n=22 kh=1794820503）的 h32 在 32B 中只有 index 9 一个字节不同（`0x6b→0x6a` = kh 末位 `'2'^'3'`），且两签 seed4 相同 → KS32 相同。这与 §11.1 完全吻合：
**KS32 只由 seed4 决定、与 khronos 无关；khronos 只进入 PT32 的前 10 字节（ascii 数字）** → 改 kh 末位只改 1 字节明文 → 密文同位置只差该字节 XOR 差。若 h32 是任何 hash（雪崩），32B 会全变——此前已排除。

### 11.4 复跑

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\douyin_41_0_0
python scripts/static_i_medusa_key.py --verify-helios   # -> JSON A_helios_verify: ok_total=182 bad_total=0
```
依赖 lead 侧 `scripts/g23_sign.py`（`_G23`）+ `projects/tiktok/scripts/tk_r264_g_pure.py`（`ks32/dec_block/build_dk_region`）——两者均只 import，未修改。

---

## 12. 追加：X-Medusa 密文（CT）密钥/keystream 来源定位

### 12.1 Q1：同设备不同 launch 是否同 key？（结论：**UNVERIFIED，但拿到更强替代证据**）

- **A 级差分（模式 + 复用）**：st1 `n=19`(kh 1794820502) 与 `n=22`(kh 1794820503) 是**同一请求**（同 URL 663 chars、同 tid 45315）的两次签名，两次 `var2`/`t21`/`seed4` 完全相同：
  - 608B CT 中 **425 字节完全相同（69.9%）**，183 个差异中 **115 个是单 bit XOR（62.8%）**；
  - 块级：**17/38 个 16B 块完全不变**、5 块 ≤6 字节差异、16 块高差异（明文变化段）；
  - 其余 71 对"同 URL 但不同次请求"的签名全部 **unrelated**（相同字节仅 2–10 个、单 bit 占比 3–4%）。
  → **medusa body 加密是流式/位置对齐 XOR（CTR/OFB/LTC 链类），不是 AES-CBC/ECB**（分组雪崩会把整块 16/16 字节全改，观测不到"7/16 字节变"这种形态）；且**同一请求对象重签时 nonce/keystream 被缓存复用**（与 helios 的 seed4 复用同源机制）。
- 跨 launch（h2b 17:01 / st1 17:14 / st2 17:19 / sg2 17:19）key 是否恒定：**密文侧不可判定**——key 与每签 nonce/材料混在同一条流里，无已知明文对可分；CT 首块 177 unique（无重复）、全库 16B 块重复 36 个全部来自上述同请求重签对，未提供跨 launch key 恒定/变化的证据。

### 12.2 Q2：report_key/iv_aeskey 是否来自服务端配置？（结论：**是，A 级**）

- `scripts/static_i_medusa_key.py` 独立复现 MSSDK LCG 字符串池解码器（A 变体，seed=0xDEADBEEF，尾部字节用当前 state 不逐字节推进、尾后推进一步）→ `pool_decoded_strings` **7/7 条逐字符命中**：`Step1: report_key is empty`@0x2a1a2ac0、`Step2: iv_aeskey is empty`@0x2a1a2ae0、`Step3: input2 is empty`@0x2a1a2b20、`Step5: ver is not ENCRYPTION_VERSION`@0x2a1a2b80、`20100404`@0x2a1a2a97、`20251011`@0x2a1a2aa0、`20150604`@0x2a1a2aa9（`pool_all_match=True`）。
- 明文键名检索（19 键 × ASCII/UTF-16LE，mmap 扫描）：`report_key/iv_aeskey/reportKey/aes_key/...` 在 **MSSDK 组件区 0x7880000–0x7A10000 命中 0 处**（其他区命中均为字符串池/通用词，`false_positive_notes` 有明细）→ **key/iv 不在二进制里硬编码，必须运行期从配置字典（服务端下发）取**。
- 读取点（源码位置，动态 hook 首选）：`bdms 配置读取 0x793014c`、`MSConfigML initWithSDKID:SubAppID:License:Mode: 0x797c49c` / `settingConfigBlock` / `fetchSettingByKeyBlock`、`MSManagerML getReportRaw:customInfo:mode: 0x7960360`（docs/static_f_mssdk_crypt.md §H5/H6/H11）。
- sign 函数窗口扫描（`0x7944D2C` 起 0x6000B，健壮反汇编）：6076 条指令、**175 个 __DATA 数据槽、0 个 __DATA.__common(BSS) 槽**、已知 sign 槽 `0x3BE72E60` 未被本函数直接引用（由 init 写入）→ sign 函数不直接读 key 全局，key/配置更可能经调用链参数/VM 数据段传入；动态应按"槽 + 字符串引用"双向找，不能只静态 xref。

### 12.3 Q3：本地派生候选枚举（结论：**已枚举候选全部 miss**）

- **分组假设**（AES-CBC/ECB）：188 个 key 候选（24 类可观测材料 × raw/md5/nibrev/hexascii/sha256/LTC-ks32 派生 + 6 个静态常量及 md5 变体）× 5 样本 = **1880 次试解，≥2 样本命中 0 个**（末块 PKCS7 判据，单次随机命中≈1/255，≥2 同中假阳性≈1.5e-5/候选）。
- **流式假设**（CT XOR 候选 keystream → 末块 PKCS7）：38 个生成式（LTC 链 g23/tk/bare × 起始偏移 0/2 + AES-CTR 4 类 key 派生 × 4 类 nonce(seed4/seed4+var2/hdr20[:8]/var2) × 计数器起点 0/kh）× 5 样本 = **0 命中**。
- 注意：**CBC/ECB 的"末块 PKCS7"判据已被 §12.1 的模式证据降权**（模式本就不是分组）；流式试解覆盖的 keystream 生成式也仅限"helios/tiktok 同族 LTC 链 + AES-CTR 朴素拼装"。未命中只否证已枚举生成式，不否证流式模式本身。

### 12.4 Q4：纯算可行性（阻断项与下一步）

**当前判定：纯算不可行**，阻断在 **keystream/key 来源**（不是模式、不是可离线枚举的常量）：

1. 模式已定（A 级，流式 XOR）→ 纯算需复现 per-request keystream 全部字节；
2. keystream 派生自"同请求对象内缓存的 nonce 材料"（与 helios seed4/var2/t21 同源复用，见 §12.1）→ 只要能确定 nonce→keystream 的函数，就能纯算；当前它不在已枚举的 g23/tiktok LTC 链或 AES-CTR 朴素拼装里；
3. key/iv 若走 MSSDK `report_key/iv_aeskey` 配置字典（§12.2 A 级），则属"服务端下发透传值"（③类）→ 需要一次协议抓取（common_setting 响应）或设备 hook 读取，**这一项本身不阻塞纯算，阻塞的是从 nonce 到 keystream 的算法（VM 内实现）**。

**可执行的下一步（按优先级）**：
- E2'（最强）：**同 URL 重签 ≥3 次**并保持其它字段不变 → 已知 `P_a⊕P_b⊕P_c` 关系；若能构造/观测到"明文大部分相同"的第三签，可解出 keystream 的差分并锁定 keystream 生成位置；判据：离线复算 new CT **逐字节一致**。
- E2''（动态）：在 sign 函数（`0x7944D2C`）返回前 scan 输出缓冲 `0102/ff` 定位 medusa 体，dump `(hdr20,var2,CT,T21)` 与调用链；对照 dongchedi `MEDUSA_CIPHER_RVA=0xEABF0A0`（sign-VM 解释器）/`MEDUSA_CIPHER_FN_RVA=0xEA5AF50` 的抖音同族位置（抖音 sign 函数 0x7944D2C 后的 VM handler 区 0x79954D4..0x7A1xxxx，ADRP 到 KS 常量页 0x2A2E3000 的 229 处均在此）→ dump keystream 明文。
- E12：hook MSSDK 配置读取点（0x793014c / 0x797c49c / 0x7960360）取 `report_key/iv_aeskey` 明文，判定其是否就是 medusa CT 的 key/iv（用 B3 的末块 PKCS7 判据即可离线验证）。

### 12.5 复跑与产物

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\douyin_41_0_0
python scripts/static_i_medusa_key.py --verify          # A+B 全量，~49s
python scripts/static_i_medusa_key.py --verify-helios   # 只 A（182/182）
python scripts/static_i_medusa_key.py --medusa-key      # 只 B（含静态检索+试解）
```
- 产物：`binary_analysis/static_i_medusa_key.json`（`A_helios_verify` / `B1_ct_key_invariance` / `B1b_same_request_resign` / `B2_mssdk_config` / `B2b_sign_fn_data_slots` / `B3_local_derivation` / `B3b_stream_mode_trials` / `B4_conclusion`）；
- 依赖：`Crypto`（pycryptodome）、`capstone`；只 import lead 的 `scripts/g23_sign.py` 与 `projects/tiktok/scripts/tk_r264_g_pure.py`，均未修改。

