# ALGO_ANTITOKEN —— anti-token（wire `1ac` + 64 base64 = 67 字符）纯算化

## 0. SUPERSEDES 声明与结论摘要

> **本文件 SUPERSEDES `docs/ALGO_RISK.md` §2 的 anti-token 冻结结论。**
> 旧判定「② 未还原（编码层未定）→ 收官冻结」**作废**；当时缺的两块证据已补齐：
> （a）34B→48B 之间存在一步 **AES-128-CBC/zero-IV/PKCS7** 加密（旧推导只用 34B 直接 b64，故长度链对不上）；
> （b）`1ac%@"` 的 CFString 用更完整的 ADRP+ADD/LDR + CFString-holder 反查可以命中三处生产者代码。
> 结论变化不影响旧文件里的其它章节（te.gif/key_src/meta 等）。

**结论（2026-10-21，build `202610181455`）**

| 项 | 状态 |
|---|---|
| **wire 封装层** | **① 结案**：`"1ac" + base64( AES-128-CBC(key="_pdd_anti_token_", IV=0, PKCS7)(34B) )` |
| 逐字节判官 | **35/35** wire 样本解密+重加密逐字节相等；历史 flows 去重后再 **57/57** |
| 纯算复现真 token | 用抓包字段现算 == `wire_samples[0]` 逐字符相等（见 §3.1 selftest） |
| 生成链 | `rewrite_httpRequest` → `riskTokenForUrl:force:` → `shortRiskTokenWithUrl:antiIndex:` → `shortDataWithParams:cost:` → `AMAES encryptData:key:` → b64 → `"1ac%@"` → header |
| 34B 明文 | `[08][F0] + pdd_id(8) + server_time_ms(LE64) + random_number(LE64) + device_hash(8)` |
| 服务端接受性 | **未做 e2e**（首页 GET 不带 anti-token 也 200，见 ALGO_RISK §2.6）；是否其它接口硬门未知 |
| `device_hash` | **① 纯算（第二轮已解）**：`CFStringHash64(device uuid)` 8B 小端；35/35+57/57 验证 → `docs/ALGO_DEVICEHASH.md`（原「② 未解」作废，§8.1） |

> 证据类型×强度约定：`静态` = 反汇编/字符串/xref；`动态` = 真机 wire/运行期 hook；`离线` = 纯主机计算。
> 强 = 多源互证或逐字节；中 = 单源结构/语义推断；未验证 = 明确标 UNVERIFIED。

---

## 1. 判定与交付形态

| 项 | 内容 |
|---|---|
| 目标能力 | 由 `(pdd_id, server_time_ms, random_number, device_hash)` 纯离线生成 wire 同格式 anti-token（67 字符） |
| 判官 | **wire 逐字节**：35 条真机 token 解密 → 34B → 纯算重加密 == 原 token（35/35 相等） |
| 交付形态 | **纯算**（`tools/proto_client/risk_antitoken.py`）+ 校验器（`scripts/verify_antitoken.py`） |
| 依赖 | AES 库（`.venv` 的 `cryptography`，回退 `pycryptodome`）；device uuid（客户端自选/注册上报，`device_hash.py` 纯算 8B，见 `docs/ALGO_DEVICEHASH.md`） |
| 不声称 | 服务端是否接受「新合成」anti-token（未做线上 e2e；但首页 GET 不带 anti-token 也 200，见 ALGO_RISK §2.6） |

---

## 2. 真实生成点：静态调用链（实测静态，强）

`RVA` 基准 `__TEXT vmaddr 0x100000000`；运行期地址 = `module_base + RVA`。
标记工具：`artifacts/algo_antitoken/probe_calls.py`（解析 PDD 特有的 outlined objc call：`mov x0,..; b <objc_stub>`）。

### 2.1 header 写入点

```text
-[AMHTTPRequest rewrite_httpRequest]                       RVA 0x073e64
  0x100073ebc  [self headers] → mutableCopy                 ; 复制 header dict
  0x100073eac  additionalInfo castBoolForKey:default:       ; CFSTR 0x103140e58 ("pure_request")
  0x100074008  additionalInfo castBoolForKey:default:       ; CFSTR 0x103141cd8 ("force_anti_token")
  0x100074040  [PDDRiskTokenManager shareManager] riskTokenForUrl:[request.URL path] force:<force>
  0x100074054  [token length] ; 非 0 才写
  0x10007405c  [headers setObject:token forKeyedSubscript:CFSTR 0x1031119f8]   ; "anti-token"
  0x100074184  [self setHeaders:headers]

-[AMTitanRequest rewrite_titanRequest]                      RVA 0x075e8c   ; 同一 token 逻辑（titan 通道）
-[AMUploadNetSessionManager setGlobalRequestHeaderInfoWithNetConfig:url:takeAntiToken:]
                                                            RVA 0x37b0bc
    ; galerie 上传通道的另一处 "anti-token" 写入（CFSTR 0x1031119f8 同一池），
    ; takeAntiToken 由 AMGalerieConfigManager antiTokenPathes/BucketTags 配置门控
```

`"anti-token"` 的 **CFString xref**（`simple_string_xrefs`，本轮索引可解析）：
`0x100074060`(rewrite_httpRequest) / `0x1000760d8`(rewrite_titanRequest) / `0x10037b228`(setGlobalRequestHeaderInfo...)。

### 2.2 token 分发（决定 1ac / 1ab 前缀）

```text
-[PDDRiskTokenManager riskTokenForUrl:force:]               RVA 0x0b63a90
  cutCostExperiment（AB 值，@property 0xb65bf0）∈ {0,1,2,3}：
    1 → -[PDDRiskTokenManager lessRiskTokenForUrl:force:]       RVA 0x0b642a4   ; 1ab/1ac 分支混合
    2 → -[PDDRiskTokenManager riskTokenWithUrl:force:]          RVA 0x0b64d14
    3 → -[PDDRiskTokenManager shortRiskTokenWithUrl:force:]     RVA 0x0b655dc   ; → 1ac（本样本走这条）
  默认分支：
    force==1                 → -[PDDRiskTokenManager getRiskToken:]        → getRiskToken …     ; 1ab
    matchForUrl:isShort: 命中 → -[PDDRiskTokenManager getShortRiskToken]    RVA 0x08c238        ; 1ac
```

`1ac%@` 的 CFString（holder `0x1031ac258`，`__cstring "1ac%@"` VA `0x10286ab0d`）代码 xref（实测静态，强）：

| 函数 | RVA | 用途 |
|---|---|---|
| `-[PDDRiskTokenManager shortRiskTokenWithUrl:antiIndex:]` | `0x0b65684` | **wire 实际路径**（样本 AB 分支=3） |
| `-[PDDRiskTokenManager getShortRiskToken]` | `0x08c238` | `parametersWithParams:` + 同一 AES 封装的 1ac 分支 |
| `-[PDDRiskTokenManager lessRiskTokenForUrl:force:]` | `0x0b642a4` | 内部兼有 `1ab%@"`/`1ac%@"` 两分支 |

> 旧冻结说「`1ac%@` CFString 无直接代码引用」→ **不成立**：用 ADRP+ADD/LDR 配对 + CFString holder 反查即可命中上述三处。

### 2.3 1ac 短路径的 34B → 67 字符组装（核心）

`-[PDDRiskTokenManager shortRiskTokenWithUrl:antiIndex:]` RVA `0x0b65684` 反汇编（全文
`artifacts/algo_antitoken/disasm2_b65684_*.txt`）：

```text
0xb656ac  可变字典 params = [NSMutableDictionary dictionary]
0xb656d0  params["device_id"]      = [PDDDeviceUtil deviceID]
0xb65714  params["server_time"]    = [PDDTime sharedTime].localServerMillisecond 的十进制串
0xb65768  arc4random() % 0x7fffffff 两次 → NSNumber → stringWithFormat:@"%@%@" → params["random_number"]
0xb657fc  params["pdd_id"]         = [PDDMeta pddId]
0xb65830  新字典 costDict
0xb65864  NSData *shortData = [[TMRiskManagement shareInstance] shortDataWithParams:params cost:costDict]
0xb65880  if ([shortData length] == 0) → 返回 nil
0xb65898  keyData = [CFSTR "_pdd_anti_token_" dataUsingEncoding:NSUTF8StringEncoding(4)]
0xb658b4  enc = [AMAES encryptData:shortData key:keyData]
0xb658d0  b64 = [enc base64EncodedStringWithOptions:0]
0xb65b68  token = [NSString stringWithFormat:CFSTR "1ac%@", b64]
0xb65b60..  return token
```

同一函数内还把 6 个 `CACurrentMediaTime` 差值 ×1e6 写进 `costDict`（侧信道指标，**不进 token**）。

### 2.4 AMAES：AES-128-CBC / IV=0 / PKCS7（实测静态，强）

```text
+[AMAES encryptData:key:]                                   RVA 0x1f88f08
    mov x4,#0 ; b +[AMAES encryptData:key:iv:]              ; iv = nil
+[AMAES encryptData:key:iv:]                                RVA 0x1f88f10
    calloc(1, dataLen+0x10)                                 ; 输出缓冲 = 明文长+16
    ; 0x102350d14: x0=0 (kCCEncrypt), x1=0 (kCCAlgorithmAES), x2=1 (kCCOptionPKCS7Padding)
    ; 0x102314ce8: x3=key.bytes, x4=key.length, x5=iv.bytes
    ; 0x102387800: _CCCrypt(..., dataIn=data.bytes, dataInLength=dataLen, ...)
```

- options = **1** ⇒ 仅 PKCS7 padding，未置 `kCCOptionECBMode` ⇒ 默认 **CBC**；
- `encryptData:key:` 传 `iv=nil` ⇒ CCCrypt 收 NULL iv ⇒ **零 IV**（等价 IV=0^16）；
- key = `"_pdd_anti_token_"` 的 UTF8 字节 = **16B**（AES-128），与 keychain 缓存键同名；
- 输出选项 `base64EncodedStringWithOptions:` 为 0（标准 base64，无换行、无 url 变体）。

34B + PKCS7 ⇒ 48B 密文 ⇒ **标准 base64 恰好 64 字符**（无 `=`）⇒ `"1ac"`+64 = **67 字符**，与 57/57 抓包形态闭合。

---

## 3. 算法（已离线验证）

```text
shortData(34B) =
    [0x08][flags=0xF0]
    || pdd_id        (8B, ASCII)
    || server_time_ms(8B, LE u64)      ; PDDTime localServerMillisecond（与同请求 rctk_ts 同钟）
    || random_number (8B, LE i64)      ; longLongValue( str(arc4random()%RAND_MAX) + str(arc4random()%RAND_MAX) )
    || device_hash   (8B, 安装常量)

anti_token = "1ac" || base64( AES-128-CBC(key="_pdd_anti_token_", IV=0, PKCS7_pad(shortData)) )
```

实现：`tools/proto_client/risk_antitoken.py`
（`build_short_data` / `encrypt_short_data` / `decrypt_anti_token` / `make_anti_token` / `verify_token`）。

### 3.1 接口与用法（`tools/proto_client/risk_antitoken.py`，全部纯离线、无设备依赖）

| 函数 | 签名 | 说明 |
|---|---|---|
| `make_anti_token` | `make_anti_token(pdd_id: str, server_time_ms: int \| None = None, random_number: int \| None = None, device_hash: bytes \| str = DEVICE_HASH_SAMPLE_HEX) -> str` | **一步生成 wire token（67 字符）**。`server_time_ms=None` 用本地墙钟毫秒；`random_number=None` 用 CSPRNG 按真机公式现抽；`device_hash` 传 8B hex/bytes |
| `build_short_data` | `build_short_data(pdd_id, server_time_ms, random_number=None, device_hash=..., leader=0x08, flags=0xF0) -> bytes` | 34B 明文 |
| `encrypt_short_data` | `encrypt_short_data(short_data: bytes) -> str` | 34B → `"1ac"+b64(AES(...))`（封装层单测入口） |
| `decrypt_anti_token` | `decrypt_anti_token(token: str) -> bytes` | wire token → 34B（PKCS7 校验） |
| `parse_short_data` | `parse_short_data(pt: bytes) -> dict` | 34B → `{leader, flags, pdd_id, server_time_ms, random_number, device_hash, raw_hex, ...}` |
| `verify_token` | `verify_token(token, expect_pdd_id=None, expect_server_time_ms=None) -> dict` | 单条结构/重加密校验 |
| `random_number_from_draws` / `draw_random_number` | `(r1, r2) -> int` / `() -> int` | 复现 random 字段（两次 `%RAND_MAX` 十进制拼接 → strtoll 饱和） |
| `now_server_ms` | `now_server_ms() -> int` | 本地毫秒（近似 PDDTime 对时后时间） |
| `analyze_observed` / `fit_from_trace` | 旧接口 | 兼容 `scripts/verify_risk.py`（flows 形态统计 / trace 拟合） |

常量：`AES_KEY=b"_pdd_anti_token_"`、`DEVICE_HASH_SAMPLE_HEX="484d985c7632aebf"`、`PREFIX="1ac"`、
`FLAGS_ALL=0xF0`、`INT64_MAX`；RVA 表在 `RVA` dict（§2 全链）。

**一行 selftest（离线，不连设备；预期 PASS）**：

```powershell
Set-Location E:\PythonCodeObject1\ios_reverser_opus
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_antitoken.py --selftest
```

预期输出（关键行）：

```text
[selftest] token: 1aclkbKVzM8Tz8YjL4CLYJ3bGYfIOWtEg3yf+xKj3twXwrmtvusWTrGB5UAXNiupMQD len: 67
[selftest] == wire_samples[0]（真机首条）: True
[selftest] decrypt fields: {"len": 34, "leader": 8, "flags": 240, "pdd_id": "imjn1yym", "server_time_ms": 1792574109749, "random_number": 8277519012117504705, "device_hash": "484d985c7632aebf", ...}
[selftest] decrypt→re-encrypt 逐字节相等: True
[selftest] 随机字段往返: 3/3
[selftest] PASS
```

其它子命令：`--decrypt <token>`（解一条看字段）、`--make`（现算一条）、`--analyze`（flows 形态统计）、
`--fit <jsonl>`（真机 trace 拟合，配合 `hooks/proto_trace_antitoken_min.js`）。

`device_hash`（**第二轮已纯算，见 `docs/ALGO_DEVICEHASH.md`**）：输入 = 36 字符 device uuid
（`-[AMDevice deviceID]` 的 `__DEVICE_ID__`，注册 payload `user_trace_vo.ext.uuid`）；算法 =
CoreFoundation 经典字符串 hash 的 **64-bit** 口径（`CFStringHash64`），输出 8B 小端：
`device_hash = CFStringHash64(uuid).to_bytes(8,"little")`。
样安装 uuid `0C3C3726-7974-4611-8A25-A8702C447E4A` → `484d985c7632aebf`（35/35 + 57/57 验证）。
纯算入口 `tools/proto_client/device_hash.py`；`risk_antitoken.make_anti_token(uuid=...)` 已接入。

---

## 4. 34B 字段谱系（①②③）

| 偏移 | 字段 | 分类 | 证据（强/中/未验证） | 说明 |
|---|---|---|---|---|
| 0 | `0x08` | ① 结构常量 | 强：35 wire + 26 run⑤ 全一致；静态：`shortDataWithParams:cost:` 先把 `w8=8` 的 1B append 到 data | 语义未定（疑似字段数/版本）；UNVERIFIED |
| 1 | `flags=0xF0` | ① 结构位图 | 强：35 + 26 全 0xF0；静态：0x80=pdd_id、0x40=server_time、0x20=random_number、0x10=device_id | 缺字段时的组合 UNVERIFIED（只观测到全字段） |
| 2..9 | `pdd_id` | ② 设备身份 | 强：35/35 == 请求头 `etag`（`imjn1yym`）；run⑤ 26/26 同值 | 来自 `PDDMeta pddId` |
| 10..17 | `server_time_ms` | ① 本地时间（服务端对时） | 强：35/35 与同请求头 `rctk` 的 `rctk_ts` 差 **0..8ms**（13 条精确相等） | 与 rctk/rctk-sign 共用 `PDDTime` 时钟；纯算用本地 `time.time()*1000` 近似 |
| 18..25 | `random_number` | ① 本地随机 | 强：静态公式 + 35 条里 **8 条 = 0x7fffffffffffffff**（`strtoll` 溢出饱和的证据） | 两次 `arc4random()%0x7fffffff` 十进制串直接拼接 → `longLongValue`；分布见 §5 |
| 26..33 | `device_hash` | **① 纯算 (第二轮)** | 强：35/35+57/57 与 `CFStringHash64(uuid)` 逐字节相等；静态：`checkDeviceId:` 原样返回 36 字符 uuid → `[hash]` → 8B append；64-bit 口径由 upper32≠0 证明 | 输入/算法见 `docs/ALGO_DEVICEHASH.md`；纯算入口 `device_hash.py` |

**封装层常量（全 ①）**：AES key 字符串、零 IV、PKCS7、标准 base64、`1ac` 前缀格式串 —— 均为静态常量（VE 见 §2.4）。

---

## 5. 离线验证（纯主机，不连设备）

工具：`scripts/verify_antitoken.py`（默认输入 Lead 导出的 `artifacts/antitoken_wire_samples.json`）。

| 检查 | 结果 |
|---|---|
| 样本 / 形态 | 35 条；35/35 = 67 字符、`1ac` 前缀、payload 字符集 ⊆ 标准 base64 |
| **L2 解密** | 35/35 用 `AES-128-CBC(key="_pdd_anti_token_", IV=0, PKCS7)` 解密出 **34B** |
| **L2 重加密逐字节** | 35/35 `"1ac"+b64(AES(34B))` **== 原 wire token** |
| L3 结构 | 34B 全 35 条：`leader=0x08`、`flags=0xF0` |
| L3 pdd_id | 35/35 == 请求头 `etag` |
| L3 server_time | 35/35 与 `rctk_ts` 差 0..8ms（Δ=0 的 13 条） |
| L3 device_hash | 单一取值 `484d985c7632aebf`（35/35 恒定） |
| L3 random_number | 28/35 唯一；8/35 == INT64_MAX（饱和） |
| 交叉 run⑤ | `risk_trace_20261021_180438.jsonl` 里 26 条 `buf:short_data_out_data`：34B、`08 f0`、pdd_id/device_hash 与 wire 组**完全相同** |
| 全量 flows 复核 | `risk_common.anti_tokens()` 扫 `artifacts/flows_*.json` 去重后 **57/57** 条历史 token 同样「解密+重加密逐字节相等」 |
| 纯算自测 | `build_short_data → encrypt → decrypt` 往返 3/3 相等（每次随机字段） |
| **纯算复现真 token** | 用抓包样本字段 `(pdd_id=imjn1yym, server_time_ms=1792574109749, random=8277519012117504705, device_hash=484d…aebf)` 现算 → `1aclkbKVzM8Tz8YjL4CLYJ3bGYfIOWtEg3yf+xKj3twXwrmtvusWTrGB5UAXNiupMQD`，与 `antitoken_wire_samples[0]` **逐字符相等** |

报告落盘：`artifacts/algo_antitoken/verify_antitoken_report.json`、`wire_decrypt.json`、`shortdata_analysis.json`。

独立复核命令：

```powershell
Set-Location E:\PythonCodeObject1\ios_reverser_opus
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_antitoken.py            # → PASS
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_antitoken.py --decrypt <token>
# 纯算复现某条真机 token（字段来自该 token 解密）：
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_antitoken.py --make `
    --server-time-ms 1792574109749 --random-number 8277519012117504705
# → 1aclkbKVzM8Tz8YjL4CLYJ3bGYfIOWtEg3yf+xKj3twXwrmtvusWTrGB5UAXNiupMQD（== wire_samples[0]）
```

---

## 6. 单点 hook（给 Lead 在真机执行）

文件：`hooks/proto_trace_antitoken_min.js`（**2 个默认点**，纯原生、无 ObjC bridge、无 `-description`、
类名白名单 + 指针守卫、每点 60 次、全 try/catch、**不改返回值**；dry-run 已全绿）。

| # | 点 | RVA | 入参布局 | 输出事件 | 用途 |
|---|---|---|---|---|---|
| P1 | `-[PDDRiskTokenManager riskTokenForUrl:force:]` | `0x0b63a90` | x2=url(NSString, 实参 `[request.URL path]`), x3=force(BOOL) | `enter:riskTokenForUrl_force{url,force}`；`leave:riskTokenForUrl_force{str}`；`leave:riskTokenForUrl_force_wire{str,len:67}` | **wire token 最终返回点**（就是写 header 的那支） |
| P2 | `-[TMRiskManagement shortDataWithParams:cost:]` | `0x1a2972c` | x2=params(NSDictionary), x3=cost(NSMutableDictionary)；hook 不读对象 | `enter:shortDataWithParams_cost`；`buf:short_data_out_data`（34B，`_b64`） | **同一请求的 34B 明文**（run⑤ 已验证安全） |
| 可选 | `-[PDDRiskTokenManager shortRiskTokenWithUrl:antiIndex:]` | `0x0b65684` | x2=url, x3=antiIndex | enter url/antiIndex + leave token | 确认确实走 short 路径（默认关） |
| 可选 | `-[PDDRiskTokenManager getShortRiskToken]` | `0x08c238` | — | enter + leave token | 若 P1 有 token 而 P2 无 34B → 说明走这支（默认关） |
| 版本门 | 两个默认点的 16B 序言指纹 | — | — | `hook.prologue`（P1 `e1031eaa…08a9` / P2 `e0031eaa…0aa9`） | 防版本/地址漂移 |

运行（**一轮只跑这个 hook，不再挂其它点**；冷启动 spawn 或前台 attach 均可，样本请求都会触发）：

```powershell
Set-Location E:\PythonCodeObject1\ios_reverser_opus
$env:IOS_DEVICE_UDID = "CHANGE_ME_REQUIRED"
.\.venv\Scripts\python.exe projects\pdd\scripts\run_risk_trace.py `
    --hook projects/pdd/hooks/proto_trace_antitoken_min.js --spawn --kill-first --seconds 150
# 产出 artifacts/proto_trace/risk_trace_<ts>.jsonl，然后：
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_antitoken.py `
    --trace projects\pdd\artifacts\proto_trace\risk_trace_<ts>.jsonl
```

**预期 accept（本 hook 的验收表）**

| key | 期望 |
|---|---|
| `hook:riskTokenForUrl_force` / `hook:shortDataWithParams_cost` | `ok:true`，`prologue_match:true`，`all_done.points=2` |
| `leave:riskTokenForUrl_force_wire` | ≥1 条，str=67 字符 `1ac`+64 b64（冷启动 150s 通常 20~60 条，与 api 请求数一致） |
| `buf:short_data_out_data` | ≥1 条，`n=34`，`_b64` 可解出 `08 f0 …` |
| `verify_antitoken.py --trace` | **PASS**：`wire 解密明文在同一 run 的 34B 事件集合中命中 n/n`（= shortData→token 对拍） |
| 附加（可选） | 同 run 若同时开 SSL 抓包：wire header `anti-token` 应逐字节 == P1 的 `str` |

**判定分支**：P1 有 token 但 P2 无 34B ⇒ 走 `getShortRiskToken` 分支（打开 `ENABLE_GETSHORT=true` 复跑一轮）；
P2 有 34B 但 P1 无 token ⇒ 检查 `force_anti_token`/AB 分支与请求路径过滤（`matchForUrl:isShort:`）。

**风险**：两点都在每请求热路径上，但 P1 只读 NSString、P2 只读返回 NSData（run⑤ 已安全跑过 P2 点）；
已刻意避开历史崩溃嫌疑点（`AMHTTPRequest headers` 热 getter / `-description`）。

---

## 7. 是否需要 UI 交互触发

**不需要**：冷启动 150s 内 `shortDataWithParams:cost:` 实跑 26~29 次（run①④⑤），且 35 条 wire 的明文与之同构
⇒ 冷启动即可覆盖。若要扩大样本/覆盖不同 AB 分支，最小触发方案（只观察、不修改）：

1. 冷启动进入首页后，**搜索一次**（进入搜索结果页）→ 触发 `search_lego` / `cells` 等带 anti-token 的 API；
2. 打开一次商品详情（触发详情/评论类 api）；
3. 切后台 3s 再回前台（触发 experiment/grayscale 拉取）。
全程无需登录、无需清缓存；hook 只读不写。

需要采集的 (输入, 输出) 对清单（P1+P2 同 run 即可自动成对）：

| # | 输入（hook 可读） | 输出（hook 可读） | 校验 |
|---|---|---|---|
| 1 | —（P2 入参 dict 未读；34B 自含字段） | 34B shortData | 结构：`08 F0` + 8B pdd_id + 8B server_time + 8B random + 8B device_hash |
| 2 | — | 67 字符 token | `decrypt(token) == 34B` 且重加密相等 |
| 3 | url path（P1 x2）、force（x3） | token | token 与 path 无绑定关系（随机字段+时间） |
| 4 | 可选：`rctk_ts`（同 run SSL header） | 34B 的 server_time_ms | 差 0..几十 ms |

---

## 8. 未验证 / 边界 / 风险（诚实标注）

1. **服务端接受性 UNVERIFIED**：没有把「合成 anti-token」发到需要它的接口做 e2e；已证首页 GET 不带也 200
   （ALGO_RISK §2.6，单变量 + Lead 复跑）。anti-token 是否是其它接口（meta_info/phantom/下单）的硬门**未测**。
2. **`device_hash` 已在第二轮纯算解决（①）**：= `CFStringHash64(device uuid)` 8B 小端
   （输入 36 字符 uuid、算法 64-bit 口径、35/35+57/57 验证）；细节与边界见 `docs/ALGO_DEVICEHASH.md`。
   剩余边界：uuid 与注册/风控历史的服务端一致性未做 e2e；单安装样本（无第二安装独立阳性对）。
3. **AB 分支 ③**：`cutCostExperiment` 决定 1ab/1ac 与短/长路径；本样本观察值为「短路径」。其它分组下
   token 形态可能变化（`1ab…` long 路径），不在本文件断言范围。
4. **flags/字段裁剪 UNVERIFIED**：只观测到 `flags=0xF0`（四字段齐全）。缺字段（如无 pdd_id）时
   flags 位图与字段顺序未验证（正常安装不会触发）。
5. **`0x08` 首字节语义未定**（恒 0x08；疑似字段数/版本，未验证）。
6. **`server_time` 精确语义**：与 `rctk_ts` 同钟（差 0..8ms），但不是同一调用值；离线生成用本地墙钟毫秒，
   若服务端做严格时钟窗校验可能有秒级偏差（未测）。
7. **`getShortRiskToken`/`parametersWithParams:` 分支输出格式未 dump**：同族同 AES 封装，但 34B 结构是否
   完全相同未验证（P1 有/ P2 无 时需打开可选点复跑）。
8. 本文件只覆盖 build `202610181455`；换版本必须重核 §2 的 RVA/CFString 与 §3 常量。

### 8.1 `device_hash`（② → **① 已解决**，2026-10-21 第二轮）

**状态：PURE/①，SUPERSEDES 上面的「② 未解」描述。** 完整证据见 **`docs/ALGO_DEVICEHASH.md`**；摘要：

```text
device_hash = CFStringHash64(device_uuid).to_bytes(8, "little")
  device_uuid = [-[AMDevice deviceID]] 的 36 字符 UUID
              = 注册 payload /api/galen/app_device/record body user_trace_vo.ext.uuid
              = 客户端生成并持久化在 AMStorage "__DEVICE_ID__" 的值（非服务端下发/Keychain 秘密）
  CFStringHash64 = Apple CFString 经典 hash（result=len; 4 字符组 result*67503105+...；
                   final result + (result << (len&31))）但按 64-bit 不截断
  样安装: "0C3C3726-7974-4611-8A25-A8702C447E4A" → 0xbfae32765c984d48 → bytes 484d985c7632aebf ✔
```

静态链（第二轮新增证据）：`shortDataWithParams:cost:` RVA `0x1a2972c` 内 `dict["device_id"]` →
`+[TMKeychainHelper checkDeviceId:keyPrefix:"__TM_SECURITY_DEVICE__"]` RVA `0x1a26108`（非空原样返回）
→ `length==0x24` → `[hash]` → `0x1a2b69c` 写 8B；`dict["device_id"]` 来自
`+[PDDDeviceUtil deviceID] 0x41ff4` → `+[AMDevice deviceID] 0x1b630`（`__DEVICE_ID__` / IDFA / `NSUUID`）。

验证（`scripts/verify_device_hash.py` → PASS）：35/35 wire + flows 57/57 device_hash 逐字节 == 纯算；
纯算全链复现 `wire_samples[0]`；IDFV/install_token/pdd_id 区分性不命中；32-bit 口径预测≠观测。
若将来有第二台安装样本，直接 `verify_device_hash.py --uuid <该安装注册 uuid>` 复用同一公式再验。

---

## 9. 下一步（按优先级）

**A（无设备，已完成）**：封装层 + 34B 字段模型 + 35/35 逐字节验证 —— 本文件 §5。

**B（需要 Lead 一轮 hook，`hooks/proto_trace_antitoken_min.js`）**：
   拿同 run `(34B, token)` 对，把 verify 从「wire 反推」升级为「同 run 输入→输出对拍」；
   同时判定短路径/open 分支。accept 见 §6。

**C（已完成，第二轮）**：`device_hash` 已纯算 = `CFStringHash64(device uuid)` 8B 小端；
   交付 `tools/proto_client/device_hash.py` + `scripts/verify_device_hash.py` + `docs/ALGO_DEVICEHASH.md`
   （35/35 + 57/57 验证，PASS）。若将来有第二台安装样本，用 `verify_device_hash.py --uuid <uuid>` 复验即可。

**D（写完交付后可选）**：把 anti-token 接入 `tools/proto_client/headers.py` 的生成路径（当前 `anti_token=`
   仍是模板 replay），并在需要它的接口上做单变量 e2e（每次只改 anti-token，请求预算受 3 次上限约束）。

---

## 10. 工件索引

| 路径 | 内容 |
|---|---|
| `tools/proto_client/risk_antitoken.py` | 纯算实现 + 结构解析 + trace 拟合（`analyze_observed`/`fit_from_trace` 保持兼容） |
| `scripts/verify_antitoken.py` | L1/L2/L3 校验器（wire / trace / oracle-pairs 三种模式） |
| `hooks/proto_trace_antitoken_min.js` | 2 点最小 hook（+2 可选定向点） |
| `artifacts/algo_antitoken/probe_strings.py` | 字符串/xref 探针（`1ac%@"` CFString → 三函数；"anti-token" CFString → 三写入点） |
| `artifacts/algo_antitoken/probe_calls.py` | outlined-objc-call 解析 + selector 调用者表（`calls_resolved.json`） |
| `artifacts/algo_antitoken/disasm2_*.txt` | 关键函数带 selector 注解反汇编（rewrite_httpRequest / riskTokenForUrl / shortRiskToken / shortData / TMAntiToken…） |
| `artifacts/algo_antitoken/analyze_wire.py` / `decrypt_wire.py` | wire 形态统计 / 35 条解密判定（`wire_decrypt.json`） |
| `artifacts/algo_antitoken/analyze_shortdata.py` | 34B 字段拟合（`shortdata_analysis.json`） |
| `artifacts/algo_antitoken/dryrun_antitoken_hook.js` | hook 的 Node 假 Frida dry-run（全绿） |
| `artifacts/algo_antitoken/bruteforce_device_hash.py` | （第一轮预备）device_hash hash 算法离线识别 zoo；第二轮已由静态定位解决，保留备用 |
| `tools/proto_client/device_hash.py` / `scripts/verify_device_hash.py` / `docs/ALGO_DEVICEHASH.md` | **第二轮：device_hash 纯算**（`CFStringHash64(uuid)`，35/35+57/57 验证） |
| `artifacts/algo_devicehash/**` | 第二轮静态探针/反汇编/验证报告 |
| `artifacts/algo_antitoken/verify_antitoken_report.json` | 最近一次 wire 校验报告（PASS） |
| `artifacts/antitoken_wire_samples.json` | Lead 导出的 35 条 wire 样本（完整 headers + token） |
