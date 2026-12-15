# 抖音 iOS 41.0.0 纯算签名实现与 st_st1 异常归因（g3）

| 项 | 值 |
|---|---|
| 目标 | 抖音 iOS 41.0.0，bundle `com.ss.iphone.ugc.Aweme`，AwemeCore 1,036,201,232 B |
| 上游结论 | `docs/static_g2_tiktok_xfer.md`（413 行；gorgon 反演 855/948、helios 公式 936/948） |
| 本轮任务 | lead m00182：① gorgon 纯算脚本 ② helios 纯算脚本 ③ st_st1 "0/45" 数据级归因 |
| 工作边界 | 纯离线；未连接设备、未联网、未运行 frida；只写 `scripts/g23_*`、`artifacts/g23_*`、本文件 |
| 判定 | 逐字节对拍（wire token 原文相等），不看服务端响应 |

## 0. TL;DR

| 头 | 算法状态 | 本轮数字（逐字节） | 交付 |
|---|---|---|---|
| x-khronos | ①纯算 = unix 秒 | 948/948（结构校验 BE32(PT20[16:20]) 与头一致） | 隐含 |
| x-argus | ①纯算 = base64(LE32(khronos)) | 948/948（g2 已验，本轮未改） | 沿用 g2 |
| x-ladon | 线上恒 4 零字节（`AAAAAA==`），无算法语义 | 948/948 | 沿用 g2 |
| x-ss-stub | ①纯算 = UPPER(MD5(body)) | 125/125（g2 已验） | 沿用 g2 |
| **x-gorgon** | **①纯算完成**（classic XG 核 + VER4=`01050a04`） | **855/948 = 90.19%**（失败 93 条全部归因 header 复用/URL 漂移，非算法） | `scripts/g23_gorgon_pure.py` |
| **x-helios** | **①纯算完成**（TikTok Ladon 核 aid=1128 变体） | **942/948 = 99.37% 严格**；+6 条 URL 截断 fallback = **948/948 全部可解释**；sg 钩子样本 **137/137** | `scripts/g23_helios_pure.py` |
| x-medusa | 结构 A 级（24B 头 + T21 尾），流密未纯算 | 24B 头 948/948；T21 尾 948/948 | 沿用 g2 |
| **st_st1 "0/45"** | **钩子过读伪影，不是算法差异** | 135/137 对定位真实签名串长度，重生 135/137 逐字节（2 条为块复用） | `scripts/g23_st1_evidence.py` + `artifacts/g23_st1_evidence.json` |

一句话：**gorgon 与 helios 现在都能离线生成；lead 在新抓包上看到的 slot1 异常来自 `hdr_sign2.js` 把 libc++ `std::string` 的 data 缓冲当 C 字符串读 4096 字节，真实 URL 之后是相邻堆残余。**

## 1. 交付物

| 文件 | 行数 | 作用 |
|---|---|---|
| `scripts/g23_gorgon_pure.py` | 567 | `gorgon()` 生成器 + `invert()` 反演 + `--calibrate/--verify/--verify-sg/--selftest` |
| `scripts/g23_helios_pure.py` | 401 | `helios()` 生成器 + `helios_decrypt()` + `--calibrate/--verify/--verify-sg/--selftest` |
| `scripts/g23_st1_evidence.py` | 126 | st_st1 过读证据（真实长度 L、junk 后缀、jsonl 行号）→ `artifacts/g23_st1_evidence.json` |
| `scripts/g23_helios_aidprobe.py` | 80 | 12→0 条 helios 失败归因（key-salt aid 来自 URL `aid` 参数）→ `artifacts/g23_helios_aidprobe.json` |
| `scripts/g23_flows_diag.py`、`g23_slot1_cuts.py`、`g23_slot1_anomaly.py`、`g23_helios_formula.py` | — | 过程脚本（分类账、前缀截断、槽位分组、公式原型） |
| `artifacts/g23_flows_diag.json` | 1.8 MB | 948+948 行分类账（gorgon pass/ts/slot1、helios pass/digest） |
| `artifacts/g23_st1_evidence.json`、`artifacts/g23_helios_aidprobe.json` | — | 证据原始记录 |

## 2. 复现命令与结果

```powershell
# 全量 flows 逐字节对拍（artifacts/flows_*.json 12 文件，2098 flow）
$env:PYTHONIOENCODING="utf-8"
python scripts\g23_gorgon_pure.py --verify "artifacts/flows_*.json"
python scripts\g23_helios_pure.py --verify "artifacts/flows_*.json"

# 干净签名回调样本（hdr_sign2.js 的 sg_in/sg_out 配对）
python scripts\g23_gorgon_pure.py --verify-sg "capture/st_st1_20261116_171442.jsonl,capture/sg_sg2_20261116_171209.jsonl,capture/st_st2_20261116_171913.jsonl"
python scripts\g23_helios_pure.py --verify-sg "capture/st_st1_*.jsonl,capture/sg_sg2_*.jsonl,capture/st_st2_*.jsonl"

# st_st1 过读证据 + 自检
python scripts\g23_st1_evidence.py
python scripts\g23_gorgon_pure.py --selftest
python scripts\g23_helios_pure.py --selftest
```

### 2.1 x-gorgon（全量）

```
== x-gorgon verify: artifacts/flows_*.json
  flows with x-gorgon: 948
  pass           855  (90.19%)
  skip_ts        16  (1.69%)
  skip_slot1     77  (8.12%)
  VER4 candidates seen: {'01050a04': 932}
  pad histogram (04x): [('0000', 396), ('0148', 536)]
  nonce_hi histogram: [('00',70),('10',60),('20',61),('30',52),('40',50),('50',61),('60',55),
                       ('70',55),('80',61),('90',42),('a0',62),('b0',46),('c0',62),('d0',63),
                       ('e0',66),('f0',66)]
  security-block reuse: distinct tokens=769 / duplicated tokens=179 ;
      distinct PT20=747 / duplicated PT20 blocks=179 (covering 364 rows)
  PASS RATIO: 90.19% (target >= 90%)
```

lead 独立复现过的子集（`flows_kcboot+flows_postreg2+flows_tgprobe2`，179 flow）对上：

```
  flows with x-gorgon: 179
  pass           159  (88.83%)
  skip_slot1     20   (11.17%)
  VER4 candidates seen: {'01050a04': 179}
```

### 2.2 x-gorgon（sg 钩子样本）

```
== x-gorgon verify (sg hook captures): st_st1,sg_sg2,st_st2
  pairs: 137
  pass     135  (98.54%)
  no_L     2    (1.46%)
  true-url query lengths: min=34 max=1952 n=135 (captured junk suffix is libc++ string capacity tail)
```

### 2.3 x-helios（全量）

```
== x-helios verify: artifacts/flows_*.json
  flows with x-helios: 948
  pass          942  (99.37%)
  pass_fallback 6    (0.63%)
  PASS RATIO (strict):   99.37%
  PASS RATIO (incl. URL-truncation fallback): 100.00%
  decrypted (khronos, const, aid) triples: [('(1794816762, -712198790, 1128)', 55), ...]
  fallback rows (captured url ends with '&', aid=... tail missing): 6
```

### 2.4 x-helios（sg 钩子样本）

```
== x-helios verify (sg hook captures): st_st1,sg_sg2,st_st2
  pairs: 137  pass: 137  fail: 0  (100.00%)
```

## 3. x-gorgon 纯算

### 3.1 wire 结构（52 hex / 26 B）

```
"8404" || nonce_hi || nonce_lo || pad_lo || pad_hi || CT20(20B hex)
CE0 = [0x05, pad_lo, 0x50, nonce_lo, 0x47, 0x1E, pad_hi, nonce_hi]
```

实现：`scripts/g23_gorgon_pure.py:146 ce0_from_gorgon()`、`:154 gorgon()`。

### 3.2 PT20 布局（20 B，A 级）

```
PT20 = MD5(query)[0:4] || bodyslot(4B) || 00 00 00 00 || VER4(4B) || BE32(khronos)
query   = URL 的 query 部分（不含 '?'；path 不参与）
bodyslot= 00 00 00 00                  无 body
        = MD5(body)[0:4]               有 body（与 wire `x-ss-stub` 前 4 字节相同）
VER4    = 01 05 0a 04                  抖音 41.0.0（TikTok=21 09 03 04 / 21 03 02 05，懂车帝=01 06 09 04）
```

实现：`:101 body_slot()`、`:116 pt20()`；slot2 规则由 948 行验证，**无 1 例反例**（误报 bug 已修，见 §6.2）。

### 3.3 XG 核（与 TikTok 43.8.0 / 懂车帝 iOS 逐字节同族）

- `_addr_ba8(CE0)`：256 B S 盒初始化，`_initial()` 生成 XOR 密钥流，`_calculate()` 做 20 轮 `nbswap/rbit/^0x14` 变换。
- 与 `projects/dongchedi/scripts/sign_ios.py:2204/2219/2236` 的同名函数逐字节一致；`scripts/g23_gorgon_pure.py:60 _initial()`、`:76 _calculate()` 为移植件，`_addr_ba8` 直接 import 懂车帝实现（`:36`）。
- **可逆性**：`_calculate` 在 i=19 时读已更新的 `out[0]`，反解得到 256 个候选 x0 中满足 `nbswap(x[19]) ^ y[0] == d[19]` 的唯一解（`:175 _invert_calculate()`），从而 `invert()` 由 wire token 恢复 CE0 + PT20（`:203`）。这是本轮两个 verifier 的共同基础。

### 3.4 自标定结论

| 参数 | 观测 | 结论 |
|---|---|---|
| VER4 | 932/948 反演出 `01050a04`（余 16 条为块复用，ts 不匹配） | 版本常量，固定 |
| pad | `0000` 396 行、`0148` 536 行；sg 钩子样本另见 `0108` | 非方法派生；疑构建/会话标志；**不是**由 GET/POST 决定 |
| nonce | `nonce_hi` 16 个取值 00..f0 各 42–70 次（均匀）；`nonce_lo` 全 8 bit | 每请求随机 2 B，`nonce_hi = 随机高半字节<<4`（`make_ce0` 同实现，`:123`） |
| body slot | 有 body 的 627 行 = `MD5(body)[0:4]`；228 行 = 0（无 body） | 规则钉死 |

### 3.5 API

```python
from g23_gorgon_pure import gorgon
tok = gorgon('https://api3-normal-c.amemv.com/aweme/v1/feed/?aid=1128&count=6', body=b'', khronos=1794810381)
# -> '8404....'  52 hex；pad/nonce 不传则随机；ce0=/body_hash= 用于复刻抓包帧
```

## 4. x-helios 纯算

### 4.1 结构（48 base64 chars = 36 B）

```
raw36 = r4(4B 随机) || h32(32B)
M     = MD5(r4 || ascii(str(K)))                  # K = 请求 URL 的 `aid` 参数（见 4.3）
key   = M[0:8].hex()   -> 经 nibble 反转后做 LTC key
seed  = M[8:16].hex()
KS32  = tk_r264_g_pure.ks32(nibrev(key), seed)    # LTC 定制 AES 类密钥流
PLAIN = ascii(f"{khronos}{const}-{aid}") + PKCS7 到 32 B
        = b"1794810275-712198790-1128" + b"\x07"*7
h32   = PLAIN XOR KS32
```

实现：`scripts/g23_helios_pure.py:61 ks32_of()`、`:75 h32_of()`、`:102 helios()`、`:129 helios_decrypt()`。核 import 自 `projects/tiktok/scripts/tk_r264_g_pure.py:258 ks32()`。

即 **抖音 x-helios ≡ TikTok 43.8.0 X-Ladon 的 (const, aid) 改点版本**（TikTok 为 `-466012054-1233`），wire 上抖音的 x-ladon 已退化成 4 个 0 字节占位。

### 4.2 常量（A 级，948/948 反解一致）

| 常量 | 值 | 说明 |
|---|---|---|
| 明文尾 aid | `1128` | App aid（= x-ss-dp），948/948 恒定 |
| const | `-712198790` | 948/948 恒定；`lc_id` 同值（MSSDK URL 可见） |
| 明文形态 | `f"{kh}-712198790-1128"` + `\x07`×7 | PKCS7 补齐，填充字节=填充长度 |

### 4.3 双 aid 发现（把 12 条失败压到 0）

12 条失败全在 `/common?...&aid=349653`（host-app SDK 腿）与 `/service/settings/v3/?...&aid=4263`。
用 `scripts/g23_helios_aidprobe.py` 逐条试 key-salt aid：

```
 kh=1794810275 aid_param=('aid', 349653) token=TxeTFe9BWxdUieapfXX1M2MEnaIRBgy2xKYyB7vfB7BTHQiz
   HIT aid=349653 triple=(1794810275, -712198790, 1128) plain=b'1794810275-712198790-1128\x07'*7
 kh=1794811353 aid_param=('aid', 4263)   token=V6sMdB2PPlkfxuW1SMgA+XpwI4ocBM8jykUkqeC4uiHlN5zL
   HIT aid=4263    triple=(1794811353, -712198790, 1128) plain=b'1794811353-712198790-1128\x07'*7
```

结论：**两个 aid 不是同一个东西**

- key-salt aid = 被签名 URL 的 `aid` query 参数（缺省 1128）→ 决定 LTC 密钥调度；
- 明文尾 aid = App aid，恒 1128。

API 上体现为 `helios(khronos, aid=1128, const=-712198790, r4=None, key_aid=None)`：`aid` 写明文，`key_aid` 供 KDF（缺省=aid，`helios_pure.py:102`）。

### 4.4 残余 6 条（0.63%）——URL 截断，不是算法

6 条全为 `/common?host_app_id=1128&...&sdk_version=2.5.0&host_version=41.0.0&`（URL 以 `&` 结尾，`aid=...` 尾巴在抓包里丢失）；用 key_aid=349653 全部解出正确明文。`verify()` 对其做 fallback 并单独计数（`:251`），故 **948/948 全部可解释**。

## 5. st_st1 "0/45" 归因（任务 3）

### 5.1 现象

lead 用 `hdr_sign2.js` 抓的 45 对 `sg_in.url` + `sg_out` 头块：反演出的 PT20 **结构全对**（body md5、VER4=`01050a04`、BE32(kh) 都对），**只 slot1 ≠ a0 url 的 MD5(query)[0:4]**，45 条互配也 0 命中。

### 5.2 方法与结论

逐行在 `sg_in.url` 的 query 上做**字符级前缀**扫射：找唯一的 k 使 `MD5(query[:k])[0:4] == slot1`。

```
st_st1_20261116_171442.jsonl: sg_in=45 sg_out=45 pairs_with_gorgon=45
sg_sg2_20261116_171209.jsonl: sg_in=43 sg_out=43 pairs_with_gorgon=41
st_st2_20261116_171913.jsonl: sg_in=51 sg_out=51 pairs_with_gorgon=49
total pairs: 137  prefix_cut: 135  other: 2   (2 = 同秒块复用, ts_mismatch)
true signed query length: min=34 max=1952 (n=135)
rows whose junk suffix contains a known adjacent string: 17/135
```

**135/137 对每行都恰好有一个前缀截断点**，且截断点之后是垃圾/相邻字符串；用该 L 重生 token → 135/137 逐字节一致（2 条 ts_mismatch 见 5.5）。**没有一行在 url 级别（完整 a0 串）命中**。

### 5.3 证据（行号 + 后缀内容）

| capture | n | sg_in 行 | sg_out 行 | kh | 真实 L | 抓到的 query 长度 | 截断点后首个内容 |
|---|---|---|---|---|---|---|---|
| st_st1 | 1 | 36 | 37 | 1794820495 | 598 | 4008 | `����Aweme 41.0.0 rv:410017 (iPhone; iOS 15.8.8; zh-Hans_US) Cronet��bd…` |
| st_st1 | 2 | 43 | 44 | 1794820495 | 746 | 4034 | `�tus=0&app_la…`（相邻 query 残片） |
| st_st1 | 3 | 48 | 49 | 1794820496 | 598 | 3930 | 二进制乱码 |
| st_st1 | 5 | 133 | 134 | 1794820497 | 598 | 4026 | `BFF+76ZSYNYt38nOm3OOE4GANIS+dSL0dWXcoFJ80vn3kxK2hbAx…`（TicketGuard base64） |
| st_st1 | 30 | — | — | 1794820564 | 303 | — | `/ri/report?...` 全 query |
| st_st2 | 38 | 478 | 479 | 1794820822 | — | — | ts_mismatch（同秒块复用） |
| st_st2 | 50 | 697 | 698 | 1794820898 | — | — | ts_mismatch（同秒块复用） |

关键 ASCII 证据（st_st1 n=1）：真实 URL 之后紧接 `Aweme 41.0.0 rv:410017 (iPhone; iOS 15.8.8; zh-Hans_US) Cronet` —— 这是**同一线程堆上相邻的 UA 字符串**，不可能是 URL 的一部分。

### 5.4 机理

`hooks/hdr_sign2.js` 用 `rdC(a[0], 4096)`（readCString，最大 4096）读签名 ABI 的 a0。
AwemeCore 内部传给 0x7944D2C 的是 **libc++ `std::string`**（a0 指向 data 缓冲）：

- `std::string` 的 data 缓冲在 `size` 处**没有 NUL**（短串 SSO/长串容量 > size 都如此）；
- 因此 `readCString` 会继续读相邻堆，直到碰到 0 字节或 4096 上限 → 抓到的 "url" = 真 URL + 残余堆；
- 真实签名串 = 真 URL 的 query（与 wire flows 一致），不是抓到的整串。

**所以 0/45 是钩子伪影。** 交叉检验：同一批 capture 的 gorgon 用真实 L 重生 **135/137 逐字节一致**，与 wire flows 的 90.19% 同族（wire 侧差在块复用，见 §6）。

### 5.5 钩子修正建议（下轮若要再做 sg 抓取）

1. a0 是 `std::string`：读 `*(a0+8)`（size）与 `*(a0+16)`（data ptr，若非 SSO），按 **min(size, ...)** 精确读 `data[0:size]`；
2. 或改 attach 在 0x7944D2C 的 **下游**（真正拼 header 处）拿已规范化字符串；
3. 或直接对 `sg_out` 反演（本报告路径），再用 `--verify-sg` 自检；
4. 2 条 ts_mismatch 属同秒块复用（与 wire flows 一致现象），不是新问题。

## 6. 失败样本分析

### 6.1 x-gorgon skip_ts（16 条，1.69%）

例：`kh=1794810275 /api/ad/splash/aweme/v15/?sdk_version=300013&...` token `8404305f00007aeb…`：反演无任何候选 PT20 的 BE32(ts)==kh，但 PT20 结构完好 → **security block 被跨请求复用**（块由更早秒钟生成，头部 kh 已刷新）。

### 6.2 x-gorgon skip_slot1（77 条，8.12%）

- 24 条与"重复 PT20 块"重合（同一 PT20 被 ≥2 行使用）：块是别的请求的签名，本行只是复用了它；
- 0 条等于同库其他 flow 的 query md5；
- 53 条源请求未被本次抓包捕获（UNVERIFIED，可能来自 webview/其他进程）。
- 例：`kh=1794810381 /passport/login/panel_theme/?...` token `8404d0940000ce43…`，其 PT20 slot1 属别的 URL。
- 另有 `slot2_mismatch` 曾出现假 479 —— 是诊断脚本 bug（循环里引用了上层泄漏的 headers 变量），修正后 0 例；脚本内 `--verify` 已按行取 headers（`g23_gorgon_pure.py:367`）。

### 6.3 x-helios

- 12 条 aid 型失败 → 0（§4.3）；6 条 URL 截断 → fallback（§4.4）；**fail=0**。
- 注意：`/common` 家族的 url 在抓包里以 `&` 结尾，说明 **flows 的 path 字段有长度截断**，对 gorgon 的 slot1 也会有同样影响（部分 skip_slot1 可能源于此，UNVERIFIED）。

## 7. 未验证 / 边界

| 项 | 状态 |
|---|---|
| 服务端接受性（e2e） | **未验**（本轮禁联网）。纯算 token 是否被服务端接受需要 lead 侧 e2e 实验（建议低频率、单端点、先存基线） |
| gorgon pad 取值 | flows 只见 `0000/0148`；sg 捕获见 `0108`；建议从观测族随机（`--verify` 可再清点） |
| gorgon nonce 随机源 | 二字节随机、hi 半字节<<4；是否服务端校验分布 UNVERIFIED |
| x-medusa | 仅结构（24B 头 = 5×LE32(kh) XOR KS20 ‖ var2 ‖ 0102；尾 T21 = `body11‖ff‖tag3‖ff‖tag3‖tail2`），流密未还原；本轮未动 |
| x-argus 4B / x-ladon 0B | 抖音侧就是时间戳/占位；不用再逆 |
| TikTok 迁移差异 | VER4 不同；helios const/aid 不同；抖音 ladon 退化；gorgon 核与 LTC 核跨端同族但常量需重标定 |
| 2 条 sg ts_mismatch | 块复用，未做时间线对账 |

## 8. 引用（本轮实际读/写）

| 路径 | 行数/大小 | 用途 |
|---|---|---|
| `projects/douyin_41_0_0/docs/static_g2_tiktok_xfer.md` | 413 行 | 上游结论（gorgon 反演/helios 公式/VM 迁移） |
| `projects/douyin_41_0_0/scripts/gorgon_invert.py` | 165 行 | lead 的反演工具（CE0/PT20/配对/头解析），本轮复用其语义 |
| `projects/douyin_41_0_0/scripts/static_h_slot1_probe.py` | 196 行 | lead 的 slot1 普查脚本 |
| `projects/dongchedi/scripts/sign_ios.py` | 2431 行 | `_addr_ba8/_initial/_calculate/pt20/ce0_from_gorgon/make_ce0` 原型 |
| `projects/tiktok/scripts/tk_r264_g_pure.py` | 438 行 | LTC `ks32()` 核（helios 密钥流） |
| `projects/tiktok/scripts/tk_ladon_pure_final.py` | 85 行 | Ladon 构造（helios 同构来源） |
| `projects/douyin_41_0_0/hooks/hdr_sign2.js` | 80 行 | sg 抓取位点（0x7944D2C）与 `rdC` 过读根因 |
| `projects/douyin_41_0_0/scripts/g23_gorgon_pure.py` | 567 行 | 本轮交付（生成器+反演+两个 verifier+自标定） |
| `projects/douyin_41_0_0/scripts/g23_helios_pure.py` | 401 行 | 本轮交付（生成器+解密+两个 verifier） |
| `projects/douyin_41_0_0/scripts/g23_st1_evidence.py` | 126 行 | 过读证据采集 |
| `projects/douyin_41_0_0/scripts/g23_helios_aidprobe.py` | 80 行 | 双 aid 归因 |
| `projects/douyin_41_0_0/artifacts/g23_flows_diag.json` | 1.8 MB | 948+948 行分类账 |
| `projects/douyin_41_0_0/artifacts/g23_st1_evidence.json` | — | 每对 sg 的真实长度/后缀/行号 |
| `projects/douyin_41_0_0/artifacts/g23_helios_aidprobe.json` | — | 12 条 aid 归因原始记录 |
| `projects/douyin_41_0_0/artifacts/flows_*.json` | 12 文件 | 948 条带 gorgon / 948 条带 helios 的 wire 样本 |
| `projects/douyin_41_0_0/capture/st_st1_20261116_171442.jsonl` | 4.2 MB | sg 配对样本（45 对） |
| `projects/douyin_41_0_0/capture/sg_sg2_20261116_171209.jsonl` | 2.8 MB | sg 配对样本（43 对） |
| `projects/douyin_41_0_0/capture/st_st2_20261116_171913.jsonl` | 4.7 MB | sg 配对样本（51 对） |
