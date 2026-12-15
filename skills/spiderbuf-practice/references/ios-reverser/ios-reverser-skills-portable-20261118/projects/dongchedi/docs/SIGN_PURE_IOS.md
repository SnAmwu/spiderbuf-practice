# 懂车帝 iOS — 纯算签名离线复现

日期: 2026-07-15  
目标: `com.ss.ios.auto` / AutoMobile v9.1.6 · `aid=36` · `app_name=automobile`  
业务域: `api5-normal-sinfonlinec.dcarapi.com` `/motor/...`

## 0. 结论速览（①真公式 / ②结构合法随机已 e2e / ③透传）

> **分类纪律（本项目）**  
> - **① 真公式**：主机可确定性复现设备同字节变换（或明文拼接/标准密码学）。  
> - **② 结构合法随机已 e2e**：线缆形态钉死，随机填合法字段后首页 **http200 status:0**；**不**声称与设备 VM 字节对拍。  
> - **③ 透传/配置**：上游下发或常量 aid 等。

| 头 | 类 | 状态 | 公式 / 说明 |
|---|---|---|---|
| `x-khronos` | ① | ✅ | epoch 秒 |
| `x-argus` | ① | ✅ 88/88 + oracle | `base64(LE_u32(khronos))` |
| `x-ladon` | ① | ✅ 88/88 + oracle | `base64(BE_u32(khronos))`（**≠安卓 Ladon**） |
| `x-ss-stub` | ① | ✅ 空 body | `UPPER(hex(MD5(body)))`；非空待带 body 短采 |
| `x-ss-dp` | ③/配置 | ✅ | `"36"` = aid |
| `x-gorgon` | ①（+客户端 nonce） | ✅ | PT20 + classic XG（`gorgon_pure`）；pad/nonce 可默认 `0000` |
| `x-helios` | ① + ② | ✅ | **digest32=AES-128-OFB ①**；**seed4/hex32=②**；seed4=LE32(时基)（§0.34）；hex32=预填 builder+clone（§0.36）；离线均 urandom；仍非① |
| `x-medusa` | ① + ② | ✅ 首页 | **hdr20/布局/f14/pkcs7+21/T21 帧 ①**；**key20/report ②**；**CT/var2/tag3=②**；CT 首见`ea55844`（§0.37，写出叶仍开）；var2@`ea556e0` |
| `x-perseus` | — | 忽略 | 抓包 0/88 |

**「完成」定义（本项目）**

| 档位 | 判据 | 现状 |
|---|---|---|
| A. 首页全离线头 | 发出头均主机生成；http200 + `status:0`；可缺省 Medusa | ✅ `e2e_full_offline_success.json` |
| B. Helios 可发 | digest① + seed/hex② 随机合法 e2e | ✅ seed4/hex 设备熵已钉、**非**请求导出① |
| C. Medusa 可发 | 结构① + CT② 随机合法 e2e | ✅ **非** leaf→CT 真公式；`medusa_pure_complete.json` |
| D. 含自造 Medusa e2e | 单次首页 Medusa+Helios → success | ✅ `e2e_full_with_medusa_success.json` |
| E. 设备字节对拍 | seed4/hex32/CT 与真机同输入逐字节一致 | ❌ blocker：`helios_seed4_true_formula_blocker_*.json` / `medusa_ct_true_formula_blocker_*.json` |

**首页全离线 e2e**:
- ✅ 短头+Gorgon（无长令牌）→ `artifacts/e2e_home_omit_medusa_success.json`
- ✅ 短头+Gorgon+**自造 Helios**（缺省 Medusa）→ `artifacts/e2e_full_offline_success.json`
- ✅ 短头+Gorgon+Helios+**自造 Medusa** → `artifacts/e2e_full_with_medusa_success.json`
- 对照（oracle 长令牌）：`artifacts/e2e_home_success.json`

细则：[MEDUSA_HELIOS.md](MEDUSA_HELIOS.md)。  
Frida：仅 `systemagentd:27045`；库存已 `.DISABLED` → `scripts/ensure_modded_frida.py` / [FRIDA_MODDED.md](FRIDA_MODDED.md)。

## 1. 离线复现步骤（已通短令牌）

```powershell
cd e:\PythonCodeObject1\ios_reverser_opus
.\.venv\Scripts\python.exe projects\dongchedi\scripts\verify_sign_formulas.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_ios.py
```

```python
import sys
sys.path.insert(0, r"projects\dongchedi\scripts")
from sign_ios import sign_with_gorgon, sign_offline_home
# 首页全离线：短头 + Gorgon（无需 Medusa/Helios）
print(sign_with_gorgon("aid=36&device_platform=iphone&…"))
```

| 路径 | 作用 |
|---|---|
| `scripts/sign_ios.py` | 短令牌 + `gorgon_pure` / `sign_with_gorgon` / `sign_offline_home` |
| `scripts/eightgod_ios.py` | 同模块入口别名 |
| `scripts/verify_sign_formulas.py` | 对拍 `artifacts/h2_apis.json` |
| `scripts/verify_gorgon_oracle_e2e.py` | 真机对拍 Gorgon +（可选）带长令牌首页 |
| `scripts/e2e_home_omit_medusa.py` | **单次**首页：纯短头+Gorgon、故意无长令牌 |
| `scripts/e2e_helios_random.py` | **单次**首页：短头+Gorgon+随机 Helios（无 Medusa） |
| `artifacts/dynamic_formula_verify.json` | 对拍统计 |
| `artifacts/e2e_home_omit_medusa_success.json` | 短头+Gorgon 全离线判据 |
| `artifacts/e2e_full_offline_success.json` | 短头+Gorgon+Helios 全离线头判据（缺省 Medusa） |
| `artifacts/e2e_home_success.json` | 带 Medusa/Helios oracle 的对照成功 |
| `artifacts/medusa_helios_struct_20260715.json` | 长令牌形态摘要 |

## 2. Gorgon 定位与本轮进展

### 2.1 调用链（确认）

```
getFeatureHash:Body:  @ VA 0x10ea7c7dc / RVA 0xea7c7dc
    → native_sign       @ VA 0x10ea81374 / RVA 0xea81374   ※ CFF 状态机
         →（内部）产头 map
    → NSDictionary { X-Gorgon, X-Argus, X-Ladon, X-Khronos, X-Helios, X-Medusa }
```

### 2.2 设备 oracle（稳定）

```powershell
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_oracle_pairs.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_gorgon_io.py
```

| 产物 | 内容 |
|---|---|
| `artifacts/oracle_pairs_20260715_151426.json` | 可控 URL/body → 完整头 |
| `artifacts/gorgon_io_20260715_151727.json` | 签名窗口 memcpy/ascii52 |
| `artifacts/gorgon_fit_result.json` | 明文×密钥格点：0 full-match |
| `artifacts/gorgon_decrypt_score.json` | 先解密打分：max=0 |
| `artifacts/gorgon_ptscan_20260715_154009.json` | memmove/memcpy≤512：**无 kBE 明文** |
| `artifacts/gorgon_crypto_20260715_153723.json` | 窗口内无 URL-MD5；有报告 JSON-MD5 |
| `artifacts/gorgon_stalk_20260715_160458.json` | **ok:true** Interceptor 写采样（见 §2.6） |
| `artifacts/gorgon_ascii52_up_20260715_160946.json` | ascii52 字符串构造 backtrace |
| `artifacts/gorgon_hex_leaf_20260715_162012.json` | **bin26 + PT20**（见 §2.7） |
| `docs/GORGON_CFF.md` | 离线 CFF/ADRP 摘要（Hex-Rays 仍不可用） |
| `docs/GORGON_ASCII52_UPSTREAM.md` | ascii52→hex→builder→PT20 |

### 2.3 安卓家族 / 扩展格点

- 安卓 R115 RC4 key + 经典明文：**0 命中**（既有 `probe_gorgon_rc4.py`）
- 本轮扩大 URL 切片 / 密钥变体 / nibble：`gorgon_fit.py` 仍 **0 full-match**
- 先解密再找 `kBE@16|stub|pt12`：`gorgon_decrypt_score.py` **max score 0**

### 2.4 明文猎取

签名窗口内 hook memcpy+memmove（4–512B），在全部 dumps 搜 `X-Khronos` 的 BE 四字节 → **0 hits**（约 2.3 万次拷贝）。  
⇒ 经典「含 khronos BE 的 20B PT」**不经 libc 拷贝出现**；要么 PT 不含 khronos，要么只在 CFF 内寄存器/逐字节写。详见 [GORGON_ORACLE_FIT.md](GORGON_ORACLE_FIT.md)。

### 2.5 pad

`0000`/`0801` **不能**单靠 URL 确定性预测（同 base URL 两轮可分别出现）。  
对应 Gorgon `CE0[1]||CE0[6]` ← builder `w1`（客户端可选盐）。生成默认 `0000`（首页 e2e 已接受）。

### 2.6 `script has been destroyed` — 根因与修法

| | |
|---|---|
| **现象** | `gorgon_stalk_20260715_154600`…`160005` 共 7 份：`ok:false` / `err:"script has been destroyed"`，events 仅 `ready` |
| **根因** | `hooks/sign_gorgon_write_sample.js` 在 `native_sign` 上用 **Stalker.transform + putCallout**（对 STR/EOR 逐条插桩并扫 SP/寄存器）。CFF 热路径上 callout 过重 → agent 脚本被销毁；RPC `signStalk` 随之 `InvalidOperationError`。轻量 `onCallSummary`（`152005`）可活，重 transform 必崩。 |
| **修法** | **禁用 Stalker**。改为与已通的 `sign_gorgon_io` 同路：`Interceptor.attach(memcpy/memmove)` + `Interceptor.attach(native_sign)` enter/leave 扫栈；驱动保持 `_SESSION`/`_SCRIPT` 强引用，kill 前不 unload。 |
| **验证** | `artifacts/gorgon_stalk_20260715_160458.json`：`ok:true`，`write_count=486`，`b20_candidates=62`，`ascii52` 命中完整 Gorgon，`stack_hits=48` |
| **对 ct20（当时）** | 写采样仍无 bin26；ascii52 在 `0xeaaaaf4`（实为拷贝后 `strb NUL`）。 |

```powershell
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_gorgon_stalk.py
```

### 2.7 ascii52 上游 → bin26 + PT20（本轮）

详见 [GORGON_ASCII52_UPSTREAM.md](GORGON_ASCII52_UPSTREAM.md)。

| 里程碑 | 证据 |
|---|---|
| `0xeaaaaf4` 只是 NUL | Capstone：`bl memcpy` 后 `strb wzr` |
| bin26 ≡ X-Gorgon | `artifacts/gorgon_hex_leaf_20260715_162012.json`：builder/hex 叶均抓到 |
| hex 叶 | `0xeadf364` → `0xeae0810`（nibble LUT） |
| bin26 组装 | `0xea4aa3c`（`blr x9` @ `0xea4b520` 去混淆目标） |
| **PT20** | `MD5(query)[0:4] \|\| 00×8 \|\| 01060904 \|\| BE(khronos)` |
| pad | builder `w1` → `CE0[1]\|\|CE0[6]`（`0x0108` → `08 01`） |
| **ct20** | classic XG（`hex_CE0`→BA8→initial→calculate）；**非**安卓 R115 RC4 key |
| `sign_ios` | ✅ `gorgon_pure` / `x_gorgon` |
| IDA `:13338` | 仍不可用（未再阻塞 Gorgon） |

```powershell
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_ios.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\verify_gorgon_oracle_e2e.py
```

## 3. Gorgon 形态

- 长度恒 26B / 52 hex；magic 恒 `8404`
- `[2:4]` = `CE0[7]\|\|CE0[3]`（nonce）；`[4:6]` = `CE0[1]\|\|CE0[6]`（pad）
- **PT20** = `MD5(query)[0:4] || 0×8 || 01060904 || BE(khronos)`
- **ct20** = XG(PT20, `CE0=[05,pad_lo,50,nonce_lo,47,1e,pad_hi,nonce_hi]`)
- 实现：`sign_ios.gorgon_pure(query, khronos, pad=…, nonce=…)`

## 4. 首页 e2e

### 4.1 全离线短头（无长令牌）

**单次** GET → `artifacts/e2e_home_omit_medusa_success.json`  
头：短头 + `X-Gorgon`；**无** Medusa/Helios。`sign_with_gorgon`。

```powershell
.\.venv\Scripts\python.exe projects\dongchedi\scripts\e2e_home_omit_medusa.py
```

### 4.2 全离线头含 Helios（推荐）

**已通** → `artifacts/e2e_full_offline_success.json`（`mode=full_offline_headers_omit_medusa`）  
头：短头 + Gorgon + **自造** `X-Helios`（随机 seed4/hex32 + AES-OFB dig）；**无** Medusa、**无** Frida oracle。  
实现：`sign_ios.sign_with_helios`；探针脚本 `e2e_helios_random.py`（已单次打通，**勿再刷**）。

### 4.3 对照（长令牌 oracle）

`artifacts/e2e_home_success.json` — Gorgon 离线 + 设备 oracle 透传 Medusa/Helios。  
首页不强制长令牌；其它 `/motor/...` 外推前须单独单次验证。

## 5. Medusa / Helios

详见 [MEDUSA_HELIOS.md](MEDUSA_HELIOS.md)。

| | Helios | Medusa |
|---|---|---|
| 长度 | 恒 36B raw（48 b64） | 589–717B raw（长度族变） |
| 同次 RPC | 每次不同 | 每次不同（同 khronos 亦变） |
| **① 真公式** | digest32=AES-OFB；布局 `seed4\|\|dig` | hdr20；`var2\|\|0102\|\|payload`；f14=SM3(q)[:6]；pkcs7+21；T21=`body11‖ff‖tag3‖ff‖tag3‖tail2` |
| **② 随机合法 e2e** | seed4=LE32(时基) 设备侧（§0.34）/ hex32=prefill builder+clone（§0.35–§0.36）；离线均 urandom（§0.19 e2e） | CT 首见`ea55844`（§0.37，写出叶仍开）/ var2/tag3（§0.22）；key20/report ② |
| **未钉真变换** | dig BC 写窗 `eac1670→gen_a`；cursor@pc186（§0.31）；TEXT 无 imm | leaf→wire CT；ME 非 pre-wrap setbin |
| 首页 | **可自造或缺省** ✅ | **可自造或缺省** ✅（勿把 ② 写成 ①） |

```python
from sign_ios import medusa_hdr20, medusa_body_parse, medusa_sm3_query6, MEDUSA_KEY20
assert len(medusa_hdr20(1784103520)) == 20
assert medusa_sm3_query6("aid=36&…").hex()  # == report field14
```

```powershell
.\.venv\Scripts\python.exe projects\dongchedi\scripts\verify_medusa_hdr20.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\verify_medusa_body_layout.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\_probe_medusa_stream_offline.py  # 离线证伪
# 设备在线时（需 Apple Mobile Device Service）：
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_medusa_sm3.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_medusa_setbin_all.py
```

生成链：`native_sign` → CFF → tramp `ea56b28`/`ea55844`（target 恒为 `eaca6b4`）→ MSSDK b64 `eaa67f8`。  
Tramp 入参已是**密文** bufobj；setbin `@eaaa7c4` 可见 **report 明文** 与稳定 **key20**。  
证据：`artifacts/medusa_tramp_*.json`、`medusa_setbin_*.json`、`medusa_report_protobuf_full.json`、`medusa_stream_offline_probe.json`。

> 其它 `/motor/...` 是否强制长令牌**未验**；外推前须单独单次验证。

## 6. Blocker

| # | Blocker | 状态 |
|---|---|---|
| B1 | PT20→ct20 | **已解除**（classic XG） |
| B2 | Frida 冷启动拿不到 MSManagerML | 有网时曾通；**无网冷启动 120s 无实例**（B5c） |
| B3 | AutoMobile IDA MCP | 分析中（巨大 id0）；MCP 未挂 AutoMobile；已开 `isecgm.i64` |
| B4 | 明文/bin26 不经 memcpy | **已绕过** |
| B5 | Medusa/Helios **真公式①** | Helios dig **①** + seed/hex **② e2e**；Medusa CT **② e2e**，leaf→CT 真变换仍开 |
| B5b | 离线缺 leaf→CT 可对拍公式 | CT 首见`ea55844`（§0.37）；wrap body≠CT；AES@key20 已证伪；下一刀 outer STR |
| B5c | 设备无网 / MSM 不 init | spawn 120s 无实例 → **停空转**；有网再采 |
| B6 | 风控：禁止残缺签名刷 e2e | 遵守；业务 e2e 已通勿再刷 |
| B7 | 重 Stalker → `script destroyed` | **已修**；勿再跑 transform 版 |
| B8 | usbmux / AMD Service | 视环境；Frida **仅 27045**；库存 `.DISABLED` |
| B9 | dig BC seed4 生成器 | NATIVE_INDIRECT 需 x21 表+回调图；桥接注入≠①（§0.23） |

## 7. 下一步（按优先级）

1. ~~首页全离线 / Helios② / Medusa② e2e~~ ✅  
2. ~~库存 frida 永久禁用~~ ✅ `ensure_modded_frida.py` / `.DISABLED`  
3. ~~dig BC 尾 op0x3a=RET 别名~~ ✅ §0.23  
4. ~~Capstone 钉叶 / blocker~~ ✅ §0.24：`eaa70c0`≠密文叶；NATIVE blr@`eac166c`  
5. ~~下一刀 VA 实采~~ ✅ §0.25：`blr` 不可钩；Helios x21[32]+代理 `eac1670`；Medusa wrap@`eaaad50`（ret≠CT）；仍 ②  
6. ~~Helios `0x1110a46bc` / Medusa `eaaad50`~~ ✅ §0.26：XOR 叶语义钉死（非 seed 生成器）；`eaaad50`=copy 证伪 CT  
7. ~~Helios `ea4ca2c`/真 fn + Medusa slot10~~ ✅ §0.27：本轮真 fn=`eaea758` 时基（via `ea56668`，禁钩）；slot10=616 中间体≠wire CT、无 setbin 叶；**不升 ①**  
8. ~~digOutbuf+0x460 / wire CT vs slot18~~ ✅ §0.28：leave seed≡HE；gen/setbin n=4；slot18≡slot10≠CT；**不升 ①**  
9. ~~gen vt `eaaa840` / ME 时序~~ ✅ §0.29：`eaaa840`=B 跳板；gen src@+0x48c≡HE；var2 gen@`ea556e0`≠ME 拼接；**不升 ①**  
10. ~~双槽写窗 / ME pre-wrap~~ ✅ §0.30：写窗 `eac1670→gen_a`；TEXT 0 imm；pre-wrap 无 hdr/CT/T21 setbin；**不升 ①**  
11. **可选真算法①**：dig BC post-NATIVE 离线写双槽；Medusa wrap→`ea55844` 对象图组装；禁 `ea56668`/eabf0a0/eacbe90/Stalker  
12. f13 来源（候选 setbin 32B @ `ea54690` BT）  
13. **勿**刷业务 e2e

细则：[MEDUSA_HELIOS.md](MEDUSA_HELIOS.md) §0.22–§0.30。

## 8. 相关文档

- [MEDUSA_HELIOS.md](MEDUSA_HELIOS.md) — Medusa/Helios 公式与生成链  
- [FRIDA_CRASH_ROOTCAUSE.md](FRIDA_CRASH_ROOTCAUSE.md) / [FRIDA_MODDED.md](FRIDA_MODDED.md) — 魔改 27045  
- [GORGON_ASCII52_UPSTREAM.md](GORGON_ASCII52_UPSTREAM.md) — ascii52→bin26→PT20  
- [GORGON_ORACLE_FIT.md](GORGON_ORACLE_FIT.md) — 拟合与明文猎取  
- [GORGON_CFF.md](GORGON_CFF.md) — `native_sign` 离线 CFF 摘要  
- [SIGN_STATIC_ENTRY.md](SIGN_STATIC_ENTRY.md) — VA / 白名单 vs 真入口  
- [SIGN_DYNAMIC.md](SIGN_DYNAMIC.md) — 动态钩子纪要  
- [TIKTOK_ANDROID_VS_DONGCHEDI_IOS.md](TIKTOK_ANDROID_VS_DONGCHEDI_IOS.md) — 跨端边界  
