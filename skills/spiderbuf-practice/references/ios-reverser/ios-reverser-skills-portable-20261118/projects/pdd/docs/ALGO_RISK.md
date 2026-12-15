# ALGO_RISK — PDD 8.28.0 风控材料生成算法还原（第一版）

- 样本：`projects/pdd/binary_analysis/pinduoduo.1a7428ea6d3d2141.raw`
  - 68,003,696 B / arm64 / LC_UUID `a54c3a9e-fc1e-3483-9dbd-0da1ed6a7c67` / sha256 前缀 `1a7428ea6d3d2141`
  - Build `202610181455`，AppVersion `8.28.0`，Bundle `com.xunmeng.pinduoduo`
- **RVA 基准**：`__TEXT` vmaddr `0x100000000`；运行期地址 = `pinduoduo` 主二进制 module base + RVA。
  **所有 RVA 仅对上述 build 有效**，换包必须重跑 `static_deep_*` + 本文件的 `risk_static_probe.py`。
- 执行者：teammate `algo-risk`（task-6 第一阶段），2026-10-21。
- 分析性质：**纯本地只读**。未连接设备、未注入 Frida、未重放任何请求。
  真机 hook 由 Lead 执行（脚本/规格在本文件 §6）。

## 0. 证据门与裁定速览

| 等级 | 含义（本文件用法） |
|---|---|
| **实测静态** | 本轮从二进制直接读出：函数入口（LC_FUNCTION_STARTS）、带注解反汇编、thunk 归约、常量表逐字节比对。可复核。 |
| **动态互证** | 与 `artifacts/flows_*.json`（`parse_flows.py` 解析结果）的抓包字段相互印证。 |
| **离线逐字节** | 用本仓 Python 复算出的字节与抓包字节**逐字节相等**（不是"能解密"）。 |
| **候选/推断** | 结构/字符串/调用形态推出的合理归属，未经运行期证实；**不得写成已还原**。 |
| **未验证** | 只有存在性证据，算法/语义未定。 |

| 目标 | 结论 | 证据 | 交付物 |
|---|---|---|---|
| **te.gif 应用层加密** | **① 已完整还原（含加密方向逐字节）**：`AES-128-GCM(key=固定16B, iv=nonce头, tag=16)` over `gzip(form-urlencoded 事件串)`；`nonce=hex(iv)`、`sver=0.0.1`、`Content-Type: application/octet-stream`、`t-len` | 静态实测（入口/常量/调用）+ 动态互证 + **离线逐字节 55/55**（7 份抓包） | `tools/proto_client/risk_te.py`、`scripts/verify_risk.py --te` |
| **anti-token（`1ac…`）** | **② 未还原（编码层未定）→ run⑤ 收官冻结；但已证"对首页 GET 非必要条件"**：`'1ac'` + 64 个标准 base64 字符 = 67（57/57 抓包样本）；`getHeadMarkData` 的 4B `03 02 7b 00` 与 `getAnitTokenWithData` 的 `head‖LE16(len)‖data` 已静态还原。**run⑤ 收官证据**：short NSData = **34B**（`08 f0`+`imjn1yym`+5B 递增计数+`01 00 00`+8B 变+8B 固定）→ b64 仅 **48 字符** ≠ wire 的 **64 字符** → **候选 A/B 无法对齐**；`AMMCmtAdaptor headersForURL:data:` 返回空 dict（无 token 键）；long/encode 路径冷启动 0 命中；trace 内无 `1ac` 字符串 → **冻结为未知（不再刷设备）**。**非必需证据**：纯协议探针 E2 以新合成设备 + 新 install_token、**不带 anti-token/etag/cookie**、仅现算 rctk/rctk-sign，`GET /api/alexa/homepage/hub` → 200，Lead 独立复跑 PASS（§2.6） | 静态实测（强入口/骨架）+ 动态形态统计（57/57）+ **5 次真机 trace（run⑤ 已取 short NSData 34B）** + 单变量 e2e（E2） | `tools/proto_client/risk_antitoken.py`（含拟合器） |
| **TMPddId `{"key","data"}`（meta_info / phantom encryptInfo）** | **`data` = ① 已完整还原（两次真机 trace 逐字节）**：`data = base64(AES-128-CBC(K, IV=0, PKCS#7(plain)))`，`K = rand32[0:16]`，`rand32` 由 `srand(time(NULL))`+`rand()` 前 32 次采样得到（Darwin Park–Miller）；**`key` 编码层 = ① 已闭合**（`key = base64(key_src)`，run④ 实测 `b64(b64_src_128B) == json.key` 逐字符相等），**`key_src` 的生成算法 = ② 未解**（128B 强变换；run④ 已取到编码前明文，逐字节 oracle 已备）。`0x1a208a8` 原生 C、非 VM/非白盒，入参布局 `(x0=ptr, x1=len, x2=out)` 已由 trace 证实 | 静态实测（强）+ 动态互证 + **真机 trace 逐字节（重加密 = 抓包，run①/run④ 两次）** + 跨 run 抓包 seed 扫描命中 | `risk_meta_cipher.build_data()`、`risk_key_resolve.py`、`risk_trace_fit.py` |
| **`/t.gif`（明文埋点）** | **① 结构已还原（无加密）**：body = `application/x-www-form-urlencoded` 事件串明文直发（`op=`/`page_el_sn=`/`sctk=`…），无 `nonce`、无 `t-len` 加密头；与 `/te.gif` 同一 `AMAns*` 管线，仅在 `encrypt_level`(③ 配置)+`isGzippedData` 门控打开时才走 AES-GCM | 静态链路（同 te.gif 上游）+ 抓包直读（明文 form 串） | 见 §1.5 |
| 是否需 Proxima/白盒 | **不需要（对本链）**：`0x1a208a8` 全程 native 指令、标准 S-box、无 VM 派发；真机 trace 里 `Proxima evalData:` 只被调用 1 次且发生在任何 meta/phantom 之前，`whiteDecrypt:`/`firmDecrypt:` 0 命中 | 静态实测 (强) + 真机 trace（0 命中） | `hooks/proto_trace_risk.js` A3 组 |

**真机 trace 汇总（5 次上机，JSONL 全部保留在 `artifacts/proto_trace/`）**

| run | 文件 | 结果 |
|---|---|---|
| ① 冷启动 150s（hook v1，26 点） | `risk_trace_20261021_173840.jsonl`（1565 events，js_errors=0） | **builder/meta/phantom 结案**（详见下表）；anti-token 只走 short 路径且字节因 class 正则漏抓；te.gif 运行期部分取证 |
| ② 空闲 attach 90s（hook v2，39 点） | `risk_trace_20261021_174849.jsonl`（340 events） | **te.gif 三点全 OK**（`te_encrypt_in`/`amaes_iv`/`amaes_gcm_out` + `amaes_gcm_key/iv/out` 均抓到了）→ te.gif 运行期互证完成；anti-token/key/builder 无请求（空闲期无 api），符合预期 |
| ③ 冷启动 150s（hook v2，39 点） | `risk_trace_20261021_175029.jsonl`（136 events） | **App 约 1s 死亡**（alive=None），39 点 attach 全 ok、js_errors=0；死亡前唯一业务命中 = `-[AMHTTPRequest headers]` 80 次（dict=null/`NSTaggedPointerString`/`__NSFrozenDictionaryM` 走 description）→ 崩溃归因见 §6.4；已交付 min hook（v2.1，16 点）等下一次冷启动 |
| ④ **冷启动 150s（min v2.1，16 点）** | **`risk_trace_20261021_175701.jsonl`（686 events，js_errors=0，App 存活 pid=60644）** | **不再崩溃**（min 收敛成功）；builder 链 + **`b64_src` 128B/496B + `b64_out` 全 captured** → `key` 编码层闭合、`data` 第二次逐字节验证；但 v2.1 的 `respondsToSelector:` 门控在真机上**对所有对象返回 false** → `short_data_out_data`/`pdd_encrypt_in`/`head_mark` 等字节全 MISS（读取 bug，非算法问题）；anti-token 的 long/encode 路径冷启动**未触发**（只有 short 路径 29 次） |
| ⑤ **冷启动 150s（min2 v2.2，17 点）收官** | **`risk_trace_20261021_180438.jsonl`（724 events，js_errors=0，App 存活 pid=60855）** | **读取 bug 修复生效**：`buf:short_data_out_data`（26×34B）、`buf:pdd_encrypt_in`（489B）、`leave:AMMCmtAdaptor_headersForURL_data`（9 次）全 captured；`data`/`key` **第三次**逐字节复核（seed=1792577093）✔；**anti-token 判定**：short NSData=**34B**（结构 `08 f0 + "imjn1yym" + 5B 递增计数 + 01 00 00 + 8B 变 + 8B 固定`）→ base64 仅 **48 字符** ≠ wire 的 **64 字符**（`1ac`+64b64=67）→ **候选 A/B 无法对齐**；`AMMCmtAdaptor` 返回 **空 header dict**（无 token 键）；long/encode 路径仍 **0 命中**；全 trace **无 `1ac` 字符串** → **按预注册规则冻结** |

**冷启动 ① 的关键结果**（`risk_trace_20261021_173840`）

| 项 | 结果 |
|---|---|
| builder 链 | `gzip_in(1068B JSON) → gzip_out(489B) == pdd_encrypt_in == json_builder_in`；`x1=0x1e9=489` → 入参布局证实；`leave ret=856` = `{"key":…,"data":…}` 字节数 |
| rand 模型 | `srand` seed = `1792575524`；125 个 `rand()` 与 Darwin Park–Miller 复现 **125/125**；`rand[0]==rand[32]` 证明两次 `srand(time)` |
| **data** | plain=489B(gzip) → data=496B；`K=5b815e90c52a8f90a4b78255ba2473a0`；解密 == plain（pad=7）；**重加密整串逐字节相等** |
| 跨 run | 3 个历史抓包 phantom 样本在未知 seed 下被 ±180s 扫描唯一命中（模型不依赖本次 run） |
| phantom 明文 | `{"pdd_id":"imjn1yym","app_name":"pdd","injmo":"…/systemhook.dylib…","uid":"","scene":"","platform":"ios"}`（`injmo` = 注入模块清单） |
| **key 字段** | 128B；run① 时与 `table`/`table_rev` 直出、AES-CBC(K,IV=0) 加/解、反转、子串、5 样本 XOR 掩码全部未命中 → **run④ 后：编码层 ① 闭合（`b64(key_src)==json.key`）、`key_src` 生成 ② 冻结**（§3.3b） |
| anti-token | 只走 `shortDataWithParams:cost:`（29 次，返回 `_NSInlineData`）；hook v1 class 正则未覆盖 `_NSInlineData` → 字节未抓到；`rewrite_httpRequest` 的 `description` 为空串 → wire token 未取得。**min hook 已修**（见 §6.4） |
| te.gif（运行期） | 6 次 `eventCenter_encryptedDataWithData` + `amaes_gcm_in`（gzip 明文）；iv/out 因同一 class bug 漏抓 → 已在 run ② 补齐 |

> 未还原的部分一律在 §2/§3 里按"候选 + 判别实验"写，不冒充结论。

---

## 1. te.gif 应用层加密 —— ① 已完整还原

### 1.1 静态证据链（实测静态，强）

| 环节 | RVA / 证据 |
|---|---|
| URL 串 | cstr VA `0x10282d30b` = `th.pinduoduo.com/te.gif`；CFString 引用函数 **RVA `0x430e4`**（同函数内还有 `ta/th.pinduoduo.com/t.gif`、`gzip_enabled`、`encrypt_level`、`domain_config`、`analytics` → 域名/加密档配置） |
| 上传编排 | `-[AMAnsDomainUploader uploadEventModelsListData:completion:]` **`0x4b3b74`**：`Content-Encoding: gzip` → 回调 `domainUploader:encryptedDataWithData:headers:` |
| **加密主体** | `-[PDDAnalyseImplementation eventCenter:encryptedDataWithData:headers:]` **`0x7668a4`**（348B）：`gzippedData` → `isGzippedData` 门控 → `[AMAES random128BitKey]` → `[AMAES encryptDataGCM:key:iv:tagLength:]`（`tagLength=0x10`）→ `headers['nonce']=hex(key)`、`['sver']='0.0.1'`、`['Content-Type']='application/octet-stream'` |
| 固定 key | `dataWithBytes:(0x103e069a0) length:16` → **RVA `0x3e069a0` = `4f34203af4e3f6a16a6aa64ba198dc21`**（`__data`，文件字节即运行值 → 已由离线解密证明） |
| IV | `+[AMAES random128BitKey]` **`0x1f88ddc`**：`[NSMutableData dataWithLength:16]` + `SecRandomCopyBytes(kSecRandomDefault, 16, mutableBytes)` → 16B 随机 |
| GCM 实现 | `+[AMAES encryptDataGCM:key:iv:tagLength:]` **`0x1f89090`**：按 key 长度 16/24/32 选 `EVP_aes_128/192/256_gcm`（二进制内静态链接 BoringSSL/OpenSSL 1.1.1 的 EVP 封装），`malloc(len+tagLen)`→`bzero`→EVP 加密→取 tag；输出 = **密文 ‖ tag(16)** |
| 头写入 | `-[AMAnsUploadManager sendMutableRequest:extraInfo:completion:]` **`0x4b61ec`**（`t-len`、`User-Agent`、`_ch=%ld`）；`-[PDDAnalyseRequestRewriter willSendRequest:extraInfo:]` **`0x767824`**（`tk-ext`、`raw_host` 改写，**不碰 nonce**） |

### 1.2 算法（参数谱系已闭合）

```text
plaintext  = gzip( form-urlencoded 事件串 )          # 头部 1f8b 08 00 00000000 00 13  (mtime=0, XFL=0, OS=0x13)
key        = 4f34203af4e3f6a16a6aa64ba198dc21       # 固定常量，RVA 0x3e069a0
iv         = 16 随机字节                             # = header nonce 的 hex 解码
body       = AES-128-GCM(key, iv, plaintext) ‖ tag16
headers    = {nonce: hex(iv), sver: "0.0.1", Content-Type: "application/octet-stream",
              t-len: <body 长度>, tk-ext: "_ch=0"}
```

**验证（离线逐字节，判官明确）**：7 份抓包 55/55 —— 每条都能 (1) 用 `nonce` 当 IV、固定 key 解出 GCM 明文；(2) 解出 gzip；(3) 解出 `op=event` 事件串；(4) **用 Python 重新 gzip + GCM 加密出来的 body 与抓包 body 整串逐字节相等**（说明 gzip 参数（level 6 / mtime=0 / OS=0x13）也与真机一致）。见 `risk_te.verify()` 输出：

```
[te.gif] 55/55 解密+gunzip 成功；55/55 重加密整串逐字节相等
```

复现：

```powershell
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_te.py --verify
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_risk.py --te
```

### 1.3 边界（不夸大）

- `encrypt_level` 是 **③ 远程配置**（`0x430e4` 里的配置键）：关闭时同族链路只发 gzip 明文 —— 观测到
  `/t.gif`（无 `nonce`、body 是明文 form 串）与 `/te.gif`（加密）并存，与该门控一致。
- `/t.gif`、`/mmr.gif`、`/api/pmm/defined` 等其它埋点**未在本任务范围内闭合**（它们是明文/另一套编码），
  不要用 te.gif 结论外推。
- 结论只覆盖 build `202610181455`；`key` 是静态常量，换版本必须重新核 `0x3e069a0` 等效位置。

### 1.4 下一步（原计划"te.gif 加密定位"已闭环，保留延伸项）

1. ~~从 `nonce`/`t-len`/`sver` 头反查消费者~~ → 已闭环到 `PDDAnalyseImplementation`（见上表）。
2. ~~追 `CCCrypt`/白盒调用点~~ → 实际走 **BoringSSL EVP GCM**，`CCCrypt` 属于 `PDDDataCrypt`（业务 AES-128-CBC+HMAC），
   与本链路无关（反误判点，见 §8）。
3. 延伸（未做，按需）：`/t.gif` 明文分片规则、`/mmr.gif`（NWReportManager）、`/api/pmm/*` 的 gzip/编码层；
   以及 `0x430e4` 的 `encrypt_level` 取值域（需配置回包样本，属 ③）。

### 1.5 生成器状态（te.gif / t.gif）

| 链路 | 状态 | 生成器 | 判官 |
|---|---|---|---|
| **`/te.gif`（加密埋点）** | **① 完整还原** | `risk_te.encrypt_events(plain_form, iv, key=固定常量)` → body；头 `nonce/sver/Content-Type/t-len` 同步生成 | **逐字节**：55/55 抓包重加密整串相等（gzip 层也一致）；运行期 run② 抓到 `amaes_gcm_key/iv/in/out` 互证 |
| **`/t.gif`（明文埋点）** | **① 结构还原（无密码层）** | body = 事件串明文直发（`application/x-www-form-urlencoded`，`op=`/`page_el_sn=`/`sctk=`/`seq=`…）；无 `nonce`、无 `t-len` 密文头 | 抓包直读明文（`flows_cold3` 里 `/t.gif` body 可直接 urlencoded 解析，无 gzip/无加密） |
| `/mmr.gif`、`/api/pmm/*` | 未做（task 外） | — | — |

> 两者共用 `AMAnsDomainUploader/AMAnsUploadManager` 上游：`gzip → (encrypt_level 门控) → AMAES GCM`。
> `encrypt_level` 关闭时 `te.gif` 也会退化为明文形态（本样本未观测到，属 ③ 配置）。

---

## 2. anti-token（`1ac…`） —— 骨架强、编码层待定

### 2.1 静态证据（实测静态，强）

| 环节 | RVA | 还原内容 |
|---|---|---|
| header 消费 | `0x73e64` `-[AMHTTPRequest rewrite_httpRequest]`；`0x75e8c` `AMTitanRequest`；`0x37b0bc` `AMUploadNetSessionManager…` | 写入请求头 `anti-token` |
| 取值/时长策略 | `0xb63814` `getRiskToken` / `0xb63a90` `riskTokenForUrl:force:` / `0xb64dbc` `longRiskTokenWithUrl:antiIndex:` / `0xb65684` `shortRiskTokenWithUrl:antiIndex:` / `0xb642a4` `lessRiskTokenForUrl:` | long→`genTokenWithDictionary:cost:`；short→`shortDataWithParams:cost:`；less→`encodeTokenWithDictionary:` |
| **head mark** | **`0x1a21fe0`** `getHeadMarkData` | `NSMutableData` 依次 append 三段 `dataWithBytes:length:`：`{0x03}`、`{0x02}`、`{0x7b,0x00}` → **4B `03 02 7b 00`**（段值来自栈槽 `mov w8,#3/#2/#0x7b`；真实长度由 thunk `0x102351ca4 w3=1`、`0x10233f090 w3=1`、`0x10233e338 w3=2` 决定 —— **不是** 3/2/123） |
| **组装** | **`0x1a21d7c`** `getAnitTokenWithData:` | `NSMutableData.Append(headMark)` → `.Append(LE16(data.length))` → `.Append(data)`（3 次 `appendData:`；2B 长度用 `dataWithBytes:&len length:2`） |
| **字段 buffer** | **`0x1a21468`** `encodeTokenWithDictionary:` | `arc4random_buf(sp+0xa8,8)`→`'%llu'`→`random_number`；遍历 `dict.allKeys`→`getKeyMapValue`；`uuid/idfv/idfa` 去 `-`；`uuid` 额外 `TMKeychainHelper enGeDRUD:keyPrefix:'__TM_SECURITY_DEVICE__'`；`user_phone_name` 去百分号编码；`kernel_version` = `checkKernelVersion:`；`operate_time`→`appendDoubleData:`；`server_time`/`random_number`→`appendLongData:`；其余→`appendStringData:`；每步后 append 1B 标记/长度；末尾 `[self getAnitTokenWithData:]` |
| 同族 | `0x1a2186c` `genTokenWithDictionary:cost:` | 同上 + `CACurrentMediaTime` 计时，写 `encode_%@`/`encode_1`/`encode_3` 等耗时键；`arc4random_buf` 取 8B `random_number` |
| 模板 | `0x1a2972c` `shortDataWithParams:cost:` | `__TM_SECURITY_DEVICE__` 模板 + `encode_pdd_id/encode_server_time/encode_random_number/encode_device_id1/encode_device_id2/encode_end`；值是 `CACurrentMediaTime` 差值 × 常数（**耗时侧信道**，天然每次不同） |
| 随机源 | `arc4random_buf`（`0x1a21468`/`0x1a2186c` 内） | 8B → `%llu` 十进制串 |

### 2.2 抓包形态（动态互证，强）

- 57/57 条 `anti-token`：**67 字符 = `1ac` + 64 个标准 base64 字符**，`charset ⊆ [A-Za-z0-9+/]`。
- 64 base64 字符 ⇔ **48 字节**；把 payload 按标准表解码，**前 4 字节不是 `03 02 7b 00`**，
  且 57 条里 `03 02 7b 00` 在 48B 内的出现位置为 -1（不存在）。

**新增静态证据（实测静态，强；本轮补充）**：二进制内有现成的前缀格式串

| 字面串 | VA | 邻接串（同一 `__cstring` 表块） |
|---|---|---|
| **`1ac%@`** | `0x10286ab0d` | `token`、`1ab%@`(0x10286aa54)、`suffix`(0x10286ab00)、`anti_token_valid_url`、`anti_token_matching_url`、`short_anti_token_blacklist_54700`、`ab_risk_all_long_cut_collect_8_4_0`、`ab_risk_metric_force_long_8_4_0`、`force_long`、`force_url`、`v_exp_ss_anti_l_1_0/2_1/3_2` |
| `1ac\x05\x07%@`（含控制字节的变体） | `0x1028cd34e` | `live_talk_notice_data` 等（另一模块） |

- 结论：`anti-token = "1ac" + sprintf/stringWithFormat("%@", <字符串>)` —— **`1ac` 是常量前缀**，
  且 `%@` 说明拼接对象是 **NSString**（不是 NSData）。同族还存在 `1ab%@` 变体（版本/AB 开关）。
- 局限：`1ac%@` 的 CFString（`0x1031ac268`）在本轮 xref 索引里**没有直接代码引用**
  （PDD 的字符串访问大量走运行期计算/表索引，`ADRP+ADD/LDR` 配对被绕过），
  所以"哪个函数做拼接"仍未闭合 —— 交给 trace 的 `encodeTokenWithDictionary`/`getAnitTokenWithData` 出参判定。
- 副作用：`v_exp_ss_anti_l_1_0/2_1/3_2` 是 AB 实验键 → **token 形态可能受实验分组影响**（判据要按同一 run 的 AB 值解释）。

### 2.3 2–3 个可区分候选

| # | 候选 | 支持 | 反证/风险 | 判别实验（一次 hook 即定） |
|---|---|---|---|---|
| **A** | `token = '1ac' + base64(getAnitTokenWithData 返回 NSData)`，NSData=48B（head‖len‖data，但 head 在别处/被后置/被变换） | 3+64 结构、48B 整除；head/len 组装链实测；`1ac%@` 字面串（前缀常量强） | 48B 首 4 字节不是 head → 若成立必须解释 head 的位置/变换 | hook `0x1a21d7c` 返回值：`b64(nsdata) == wire_token`? `nsdata[:4] == 03 02 7b 00`? |
| **B** | 同上但 base64 用**运行期置换字母表**（与 `0x1a208a8` 里那张 128B 随机表同族 / `getKeyMapValue` 的键映射） | 观测字符集仍是 base64 集合（置换表=base64 字符集的排列即可解释）；`getKeyMapValue` 存在 | 内置 base64 编码器 `0x1a1fd0c` 的字母表**实测是标准表** → 若走它则 B 不成立 | hook `getKeyMapValue` 返回 + `0x1a1d…` 编码器入参/出参；或 `b64(nsdata)` 与 wire 的首差位置 |
| ~~C~~ | ~~`'1ac'` 不是常量前缀~~ | — | **已排除**：二进制内有 `1ac%@` 常量格式串（§2.2），且 57/57 都是 `1ac` | — |

**当前倾向**：`token = "1ac" + <字符串>` 里的前缀已被二进制 `1ac%@` 字面串锁定（强），
拼接对象是 `%@`（NSString）。未定的只有：那个 64 字符字符串是**标准 base64(48B)** 还是**置换编码**，
以及 48B 与 `head‖LE16(len)‖data` 的对应关系 -- 这正是 hook 要一次性回答的问题。

### 2.2b 真机 trace 结果（第一次冷启动 run 2026-10-21 17:38）——未判定，原因已定位

| 观测 | 说明 |
|---|---|
| 本次 run 的 token 路径 | 只有 `shortDataWithParams:cost:` 被调用 **29 次**（`params` dict + `cost=0`，返回 `cls=_NSInlineData`）；`getAnitTokenWithData:`/`encodeTokenWithDictionary:`/`genTokenWithDictionary:cost:`/`getHeadMarkData` **0 命中**（冷启动 150s 内没走 long/encode 分支） |
| 为什么没拿到字节 | hook v1 的 `readNSData` class 正则是 `/NSData\|NSMutableData\|NSConcreteData\|NSConcreteMutableData/`，而真机返回的具体类是 **`_NSInlineData`** → 未匹配 → 只记录了 `cls`，没记 length/bytes |
| 为什么没拿到 wire token | `-[AMHTTPRequest rewrite_httpRequest]` 的 `description` 实测是**空串**（`len(desc)=0`）→ 想从 description 抓 header 的路子不成立 |
| 已修 | hook v2：class 判定改子串匹配（`/Data/i`、`/String/i`）；新增 `-[AMHTTPRequest headers]`(0x73848)/`getOriginHeaders`(0x5aaa24)、`AMMCmtAdaptor headersForURL:data:`(0x21157e0)、5 个 token manager 返回点、`0x1a1fd0c` base64 编码器、`TMAntiToken append*` 原语（详见 §6.1b） |
| 下一次判定 | 只要 `shortRiskTokenWithUrl:antiIndex:` 或 `-headers` 命中，就能拿到 `1ac…` wire 值；再用 `head_mark`+`anit_token_*` 字节判 A/B |

> 说明：`shortDataWithParams:cost:` 返回的 `_NSInlineData` 是 **base64 之前的 NSData**（候选 A 的输入），
> 因此下一次 run 的 `b64` 对照是：`'1ac' + base64(nsdata)` 是否等于 wire 值。

### 2.4 需要 hook 的 (输入,输出) 对

| # | hook 点 | 入参 | 出参 | 用途 |
|---|---|---|---|---|
| 1 | `getHeadMarkData` `0x1a21fe0` | — | NSMutableData | 确认 4B `03 02 7b 00` |
| 2 | `getAnitTokenWithData:` `0x1a21d7c` | `x2` = 字段 buffer NSData | 返回 NSData | **决定候选 A/B**：`len`、前 4 字节、`b64()` 与 wire 比对 |
| 3 | `encodeTokenWithDictionary:` `0x1a21468` | `x2` = 字段字典 | 返回对象（NSData/NSString） | 判定有无二次编码/前缀 |
| 4 | `genTokenWithDictionary:cost:` `0x1a2186c` | `x2`=dict, `d0`=cost | 返回对象 | 同上（long token 路径） |
| 5 | `shortDataWithParams:cost:` `0x1a2972c` | `x2`=params, `d0`=cost | 返回对象 | short token 路径的耗时键 |
| 6 | `rewrite_httpRequest` `0x73e64` | `self`（dump description） | — | 取**同一次运行**的 wire token 做逐字节对照 |
| 7 | `arc4random_buf` | n | buffer | 复现 `random_number` |

> hook 侧不带网络抓包也能判：`rewrite_httpRequest` 的 description 里有 anti-token 明文。
> **注**：v2 实测该 description 为空串（取不到），故 min hook 改为 `TMAntiToken appendStringData:` 单点（§6.4）。

### 2.5 当前判定 / 未解原因 / 复现实验设计（收尾轮）

**判定：② 未还原**（骨架 = 实测静态强；编码层 = 未定）。已确定的部分：

- `head mark = 03 02 7b 00`（4B，静态反汇编 + thunk 归约）；
- `getAnitTokenWithData:` = `headMark ‖ LE16(len) ‖ data`（静态）；
- `anti-token = "1ac" + <字符串>`（二进制 `1ac%@"` 字面串 + 57/57 抓包前缀一致）；
- 抓包形态固定：67 字符 = `1ac` + 64 个标准 base64 字符（48B payload），57/57；但 48B 前 4B ≠ `03 02 7b 00`。

**未解原因（按可能性排序）**

1. **运行期未捕获到关键一步**：冷启动 150s（两次）只走 `shortDataWithParams:cost:` 路径（short token），
   `getAnitTokenWithData:`/`encodeTokenWithDictionary:`/`getHeadMarkData` 0 命中；而 short 路径返回的
   `_NSInlineData` 又因 hook v1 的 class 正则没匹配上而未取到字节。→ 是**采集缺口**，不是算法障碍。
2. **wire 值来源未确认**：`1ac` 前缀的拼接点在 caller（`PDDRiskTokenManager shortRiskTokenWithUrl:antiIndex:` /
   `longRiskTokenWithUrl:` 等），v2 的 `-headers`/`description` 路线失败（description 空、headers 返回可疑对象），
   min hook 改用 `appendStringData:` 单点观察拼接内容。
3. **短 token 的 48B 与 head(4)+len(2)+data(42) 的对应关系未证实**：标准 b64 解码的前 4B 不是 head，
   存在"（a）short 路径的 NSData 结构不同（不含 head，head 只用于 long/encode 路径）"或
   "（b）base64 前后还有一次变换"两种解释，需要 short 路径 NSData 字节 + 一次 wire 字符串同时在场才能分开。

**run④（min v2.1 冷启动）后的更新**

| 观测 | 结论 |
|---|---|
| App 存活、16 点全 attach、686 events、js_errors=0 | min 收敛策略**成功**（崩溃不是 hook 点数问题，已排除） |
| 只命中 `shortDataWithParams:cost:` 29 次；`getHeadMarkData`/`getAnitTokenWithData:`/`encodeTokenWithDictionary:`/`genTokenWithDictionary:cost:`/`appendStringData:` **0 命中** | **冷启动 150s 不触发 long/encode 路径**（short 路径是常驻的）→ 依赖 `getAnitTokenWithData` 的候选 A（`b64(head‖len‖data)`）在本轮无法直接验证 |
| 29 条 `leave:short_data_out` 都是 `cls=_NSInlineData`，但**无字节**（无 `buf:short_data_out_data`） | 原因已定位：**v2.1 的 `respondsToSelector:` 门控在真机上对所有对象返回 false**（同一个 bug 也让 `pdd_encrypt_in`/dict 内容/`head_mark` 全 MISS）。这是 v2.1 的 bug，**不是算法缺口** |
| `AMMCmtAdaptor headersForURL:data:` 未挂（min v2.1 排除） | 但 idle run② 里它命中 3 次 → 冷启动大概率也触发，是拿 wire header 的最佳单点 |

**run⑤（min2 v2.2 收官，`risk_trace_20261021_180438`）结果与最终判定**

| 观测（run⑤，724 events，App 存活 pid=60855，js_errors=0） | 值/结论 |
|---|---|
| `buf:short_data_out_data` | **26/26 条，全部 34B**（读取 bug 已修复生效）；结构：`08 f0` + ASCII `imjn1yym`(pdd_id 8B) + 5B **递增计数**（u40: 693065452007→693065454226）+ `01 00 00` + 8B 变化段 + 8B **固定尾**（`484d985c7632aebf`，按 double 解为 -0.05897874718，26 样本恒定） |
| wire 形态对照 | wire = `1ac` + 64 b64 字符（payload **48B**）；34B 直接 b64 只有 **48 字符（46 payload）** → **长度链就对不上**，候选 A（`b64(nsdata)` 直通）与候选 B（置换字母表，长度不变）**都无法对齐** |
| `leave:AMMCmtAdaptor_headersForURL_data` | 9 次，返回 **`__NSFrozenDictionaryM` 空 dict `{}`**（无任何 token 键）→ `wire_token_header` MISS 属**正确负结果**：该适配器路径不是 api anti-token 的组装点 |
| long/encode 路径 | `getHeadMarkData`/`getAnitTokenWithData:`/`encodeTokenWithDictionary:`/`genTokenWithDictionary:cost:`/`appendStringData:` **仍 0 命中** |
| 全 trace `1ac` 字符串 | **0 条** |
| 附带复核（第三次） | seed=1792577093，rand **125/125**；`b64(key_src)==json.key` ✔；`b64(data_src)==json.data` ✔；解密==plain、**重加密逐字节相等**（K=`5ee2e92faeb55fb37540394c846255ba`，pad=7）；`pdd_encrypt_in == json_builder_in`(489B) ✔ |

**最终判定（anti-token 线收官，2026-10-21）**

> **更正（2026-10-21 晚，后续任务 task-7）：本小节的旧冻结结论 SUPERSEDED → 以 [`docs/ALGO_ANTITOKEN.md`](ALGO_ANTITOKEN.md) 为准。**
> 该文已把 wire 封装层还原为 `"1ac" + base64( AES-128-CBC(key="_pdd_anti_token_", IV=0, PKCS#7)(34B) )`（35/35 wire 样本、57/57 历史 flows 逐字节），并给出生成链；本节"② 未还原/冻结"不再作为最终结论。

- **anti-token = ② 未还原**，冻结描述：
  > 「冷启动 150s 不触发 long/encode 路径（run①④⑤ 均 0 命中；常驻的只有 `shortDataWithParams:cost:`）；
  >  short NSData 已取证（34B，结构见上），但其 b64 只有 48 字符，与 wire 的 64 字符不匹配 → 无法用已有证据对齐候选 A/B；
  >  `AMMCmtAdaptor` 不承载 api anti-token；全 trace 无 `1ac` 字符串 → 生成链的最后一步（wire 字符串组装 + 67 字符形态的来源）仍未取证。」
- **未验证的候选（只登记，不冒充结论）**：wire payload 48B = 一个 34B→48B 的变换（例如 34B 明文经 PKCS#7 补到 48B 再 AES/白盒加密后 b64）。该候选需要"同一 run 的 wire 值与 short NSData 同时在场"才能验证；本任务**不再为此刷设备**。
- **不影响 e2e**：E2 首页 GET 不带 anti-token 也 200（§2.6，Lead 复跑 PASS）。
- **可继续的离线工作（无需设备）**：① 静态调用图：从 `PDDRiskTokenManager` 入口（0xb63814/0xb63a90/0xb64dbc/0xb65684/0xb642a4）反查谁在哪些 API 前触发 long/encode 路径；② 把 run⑤ 的 34B 结构（`08 f0`/pdd_id/5B 计数/固定尾 double）与 `TMRiskManagement shortDataWithParams:cost:` 的模板（`__TM_SECURITY_DEVICE__` + `encode_*`）做逐字段对位；③ 若后续有 UI 交互场景的抓包（带 anti-token 的请求 + 同 run 的 trace），可直接按预注册判据 A/B 判定。

### 2.6 非必要条件证据（单变量，来自 Lead 的纯协议探针）

| 项 | 内容 |
|---|---|
| 实验 | 纯协议首页探针 **E2**（transport-client，主机侧） |
| 自变量 | 新合成设备 + 新 `install_token`；**不带** `anti-token` / `etag` / `cookie` |
| 仅保留 | `rctk` / `rctk-sign`（现算） |
| 结果 | `GET /api/alexa/homepage/hub` → **200 success**（Lead 独立复跑 PASS：hub 200；cells 200 `goods_count=20`、`first_goods_id=994355881560`、441ms） |
| 结论 | **anti-token 不是该 GET 首页接口的必要条件**（单变量证据，强；两份独立复跑一致） |
| 边界（不夸大） | ① 只证明该接口/该路径；`meta_info`、phantom、下单类写接口、部分风控接口**未测**，不能外推到全 App；② `rctk/rctk-sign` 仍然必需（本次仍现算），二者不可混淆；③ 200 success 不等于"风险分不受影响"，只是**不是硬门**；④ 该证据来自 Lead 侧纯协议探针（transport-client 交付 + Lead 独立复跑 PASS），非本文件复核；本文件的角色是提供"anti-token/TMPddId/te.gif 的谱系与算法还原状态" |

> 谱系价值仍保留：anti-token 是 `TMAntiToken/TMRiskManagement` 体系的产物，**哪些接口消费、是否影响分值**属后续
> 单变量问题；本任务只负责"生成算法是否还原"的诚实结论（② 未还原）。

---

## 3. TMPddId `{"key","data"}`（`/project/meta_info` 与 `/api/phantom/gbdbpdv/extra` 的 `encryptInfo`）

### 3.1 静态证据（实测静态，强）

调用链：

```text
meta_info:
  -[PDDMeta loadMetaInfoWithURL:…]                  0xb4db14
    → -[PDDRiskManagement dictForPddIdWithInfo:]    0xb61c2c   (含 objc_getClass("TMNGPDFP") 设备指纹)
      → +[TMPddId dictForPddIdWithParam:]           0x1a28984
        → +[TMPddId rawPddIdInfoWithParam:]         0x1a27b28  (返回 JSON 串)
          → **安全 JSON 构造器 0x1a208a8**            ← {"key","data"} 在这里产生
    → -[PDDBaseService post:parameters:formBody:onJsonResponse:] 0x5dda08
phantom:
  -[PDDMeta reportExtraInfo:config:]                0xb4e868
    → -[TMAsyncReport asyncDataWithParams:turnOn:]  0x1a22cb0
      → -[TMRiskManagement encryptDictionary:]      0x1a2af6c   (JSON→gzip)
        → +[TMPddId pdd_encrypt:]                   0x1a28a78
          → **0x1a208a8** → NSString
    → POST /api/phantom/gbdbpdv/extra  body {"encryptInfo": "{\"key\":…}"}
```

`0x1a208a8` 内部（带注解反汇编 `artifacts/static_deep/disasm_22_*.txt` + `artifacts/algo_risk/static_probe.json`）：

| 步 | 实测 | 说明 |
|---|---|---|
| 1 | `bl _time(NULL)` → `bl _srand` | 种子 = `time(NULL)`（秒）→ **可离线复现 rand 序列** |
| 2 | 32B：`trunc(rand()/2^31 × 255.0)` | 存 `sp+0x80`；后复制进 128B 结构尾部 |
| 3 | `malloc(0xb0)` + S-box `0x27811bb` + 44 word 循环 + `gf_mul 0x1a1fc54`(poly `0x1b`) + 10 轮 | **AES-128 key schedule + 轮函数**（S-box 与标准表逐字节相等 → 不是白盒自定义 S-box） |
| 4 | `total = round_up(len+1,16)`；`pad = total-len`（1..16 恒加） | **PKCS#7** |
| 5 | 每块先与"上一块密文"xor（初值 16B 全 0，`stp xzr,xzr,[x29,#-0x90]`） | **CBC 形态，IV=0** |
| 6 | 128B 结构：`[0x00,0x02]` + 93B(`trunc(rand/2^31×254)+1`) + `[0x00]` + 32B 随机 → **逐字节反转**到第二个 128B 缓冲 | 运行期随机表（候选：编码表/密钥材料；语义未定） |
| 7 | `0x1a1fd0c` = 标准 base64 编码器（字母表 `0x29f6dfc` 实测 `A–Za–z0–9+/`） | key/data 是标准 base64 |
| 8 | `sprintf(out, "{\"key\":\"%s\",\"data\":\"%s\"}", …)`（格式串 RVA `0x2967466`） | 与抓包内层 JSON 完全一致 |
| 9 | `memcpy(调用者 buffer, out, len)`，返回 `int` 长度（失败 -1） | 入参布局 **已由真机 trace 证实**：`x0=明文 ptr, x1=明文 len, x2=out buffer`（trace: x1=0x1e9=489 = gzip 长度；返回 856 = 输出 JSON 字节数） |

### 3.2 `data` 字段 —— **① 已完整还原（真机 trace 逐字节）**

```
plain = 待加密明文（phantom 链：gzip(JSON)，489B；meta 链：JSON）
seed  = builder 执行时刻的 time(NULL)（秒）                       # srand(seed) 两次，同一值
rand32 = bytes( trunc(darwin_rand(seed)[i] / 2^31 * 255.0) for i in 0..31 )   # 第 1 段 32 次采样
K      = rand32[0:16]                                            # AES-128 key
data   = base64( AES-128-CBC(K, IV=0, PKCS#7(plain)) )
```

真机 trace（`risk_trace_20261021_173840.jsonl`，seed=1792575524）：

| 校验 | 结果 |
|---|---|
| 125 个 `rand()` 值 vs Darwin Park–Miller 复现 | **125/125**；`rand[0]==rand[32]`（两次 srand 同 seed） |
| builder 入参布局 | `x1=0x1e9=489` == gzip 明文长度 ✔ |
| `data` 解密 | plain=489B → data=496B（`496 = 489 + 7`），解密 == plain，pad=7，gzip 头 `1f8b08` ✔ |
| **重加密** | `AES-CBC(K,0,PKCS7(plain))` 与 trace 中的 `data` **整串逐字节相等** ✔ |
| 跨 run（历史抓包） | 3 个 phantom 样本 + meta 样本在**未知 seed** 下用 ±180s 扫描：phantom 全部唯一命中 ✔ |
| 链路互证 | `gzip_out == pdd_encrypt_in == json_builder_in`（489B）✔；`gzip_in`=1068B 原始 JSON ✔ |

实现：`tools/proto_client/risk_meta_cipher.build_data(plain, seed)`（已定稿，逐字节）；
拟合/复核：`tools/proto_client/risk_trace_fit.py`（`--trace`）、`scripts/verify_risk.py --trace`。

**phantom 明文（本次 trace，字段谱系）**：
`{"pdd_id":"imjn1yym","app_name":"pdd","injmo":"</private/preboot/…/systemhook.dylib:…;…/pinduoduo:A54C3A9E-…>","uid":"","scene":"","platform":"ios"}`
（`injmo` = 已加载镜像/注入检测清单，本次设备是 dopamine rootless 环境 → 内容会带出注入模块）

### 3.3 `key` 字段（128B）—— **② 未解**（候选与判别实验）

> **更正（2026-10-21 晚，后续任务 task-9）：本小节旧"`key_src` ② 未解/冻结"结论 SUPERSEDED → 以 [`docs/ALGO_KEYSRC.md`](ALGO_KEYSRC.md) 为准。**
> 该文已给出 `key_src` 128B 的**纯算还原**（AES-128-CBC 包裹 + 表构造/RSA-1024 结论，纯离线逐字节验证）；本节候选 A/B/C 仅保留为历史推理过程。

观测：`key` = 128B、标准 base64（172 字符）；同一次 run 里不同请求可相同（同 `time(NULL)` 秒 →
同样 rand 材料），不同秒不同 → **不是会话缓存，而是按秒确定性材料**（修正第一阶段"缓存"推断）。

builder 第二阶段（反汇编 0x1a20e50–0x1a21260）实测要点：
- `malloc(0x80)` ×2；128B 表 = `[00,02] + 93B + [00] + rand32`，另一个缓冲是它的**逐字节反转**；
- 随后一轮"比较全局缓存"（`0x101a1ffd0` 比较 + 0x103e2600+0xb38 全局）+ 生成/回写；
- 末尾**两次** `0x1a1fd0c`（标准 base64）→ `sprintf('{"key":"%s","data":"%s"}')`；
- 关键：**key 字段是某 128B 缓冲的 base64**，但该缓冲 ≠ table / table_rev（已逐字节排除）。

| # | 候选 | 现状 | 判别实验 |
|---|---|---|---|
| A | `key = base64(AES-CBC-static-key(table))` （静态 key 包裹 128B 表；服务器解出表→取 `table[0x60:0x70]`=K） | **未命中**：用 5 个 (seed,key) 样本 × {table,table_rev,rand32,tab93} × 16B 窗口 key/IV 做 AES-CBC 加/解全扫 → 0 命中；builder 内**没有**第二次 AES key schedule（静态 key 只可能来自 helper/常量） | hook v2 的 **`b64_src`**（`0x1a1fd0c` 入参）→ 直接拿到编码前 128B；若它 == 某表变体即闭环，否则再找包裹算法 |
| B | `key = base64(128B 自定义编码(table))`（字节级置换/异或固定掩码/流密码） | **已排除"纯置换"与"固定 XOR 掩码"**：`sorted(key)` 与 `sorted(table)` 多重集交集 40/128（≈随机期望），逐位相等 0/128；5 个样本的 `table XOR key` 掩码**互不相同** → 掩码是按样本变化的（keystream/密钥相关）或更强变换 | 5 个样本对已存 `artifacts/algo_risk/key_field_samples.json`；下一次 `b64_src` 直接给明文 |
| C | `key = base64(RSA-1024(K))` | `0x1a208a8` 内无 BN/RSA/SecKey 调用（同第一阶段结论），且 key 随秒级 rand 变（5 样本各自不同） | hook `SecKeyCreateEncryptedData`（导出）是否命中；若 0 命中即可排除 |

**结论（本轮）**：`key` 是 `f(128B 随机材料, 固定秘密)` 的强变换，**用 5 个已知样本仍不能反推**；
唯一低成本闭合路径就是拿 `0x1a1fd0c` 的编码前输入（min hook 已挂）。

**收尾实验设计（不阻塞 e2e；每条都可在主机侧完成或复用 1 次设备 run）**

| 实验 | 目的 | 做法 |
|---|---|---|
| **K1（优先，随 min hook 一次 run）** | 直接读 `key` 明文 | `buf:b64_src` 里长度 128 的那条 → 与 `builder_materials(seed).table/table_rev` 逐字节比；再与 5 个已知 (seed,key) 样本的关系表对拍 → A/B/C 判定 |
| **K2（K1 失败时，纯离线）** | 拿 builder 第二阶段中间态 | **arm64 unicorn 回放 `0x1a208a8`**：输入用 run①已录的 (plain 489B, x0/x1/x2) 与已知 seed；数据段只需 `0x1a208a8` 自身 + 其局部 helper（`0x1a1fd0c`/`0x1a1fc54`/`0x1a1fc84`/`0x101a1fxxx`）与常量表；在 `0x1a1fd0c` 入口下断点 dump `x0/x1` → 等价于 K1，且**不需要设备**。边界：需 shim `malloc/memcpy/srand/rand/time`（可用真实 Darwin 序列喂入），不跑 objc。 |
| **K3（纯静态兜底）** | 找 128B 变换实现 | 反汇编 builder 第二阶段未被解析的 helper：`0x101a1fff4`、`0x101a2004c`、`0x101a20098`、`0x101a20274`、`0x102396d00`（循环体 thunk）与 4 个 0x20/0x14 缓冲对象（`0x101a1ff38/0x101a1ff74`）；判断是流密码/静态 AES/白盒，还是仅做缓存比较与错误日志 |
| 排除项（已做） | — | table/table_rev 直出、AES-CBC(K,0) 加/解、纯置换、固定 XOR 掩码、RSA 迹象、AES key schedule 直出 —— 均未命中 |

### 3.3b run④ 定稿：`key` 编码层闭合、生成层冻结为 ②（带逐字节 oracle）

run④（`risk_trace_20261021_175701`，min v2.1）拿到 **`b64_src` 两条**：

| 观测 | 值 |
|---|---|
| `buf:b64_src` #1 | 496B → `b64_out` 664 字符 = `json.data`（**逐字符相等**）→ 即 `data` 密文 |
| `buf:b64_src` #2 | **128B → `b64_out` 172 字符 = `json.key`（逐字符相等）** |
| `data` 复核 | `K=5da4d820ad6dd3c757299467ee8dd820`；解密 == `json_builder_in`（gzip 489B，pad=7）；**重加密 == b64_src(496B)**；`b64(data_src)==json.data` ✔ |
| `key` | `key = base64(key_src)`，`key_src` = builder 第二阶段某 128B 缓冲的**编码前字节**（run④ 精确值已存 `key_resolve_report.json`） |

**结论**
- **`key` 的“编码/容器”层 = ① 闭合**：标准 base64（字母表已实测）、172 字符、`b64(key_src)` 与 JSON 字段逐字符相等；
- **`key_src` 生成算法 = ② 未解**：对 run④ 的 (seed, rand 材料, table/table_rev/rand32/tab93, key_src) 做了
  穷举关系检验 —— 直出/反转/纯置换/固定 XOR 掩码/AES-CBC(候选K,IV) 加解/ECB/CTR/CFB/OFB/AES key schedule/
  子串包含 **全部未命中**；跨 5 个历史样本的“输入字节→输出字节”映射冲突 170/128 位置 → 排除位置无关字节替换。
  即 `key_src = F(128B 随机材料, 固定秘密)`，`F` 仍需静态/模拟闭合。
- **逐字节 oracle 已备（run④ + run⑤ 两份）**：
  - run④：`(plain 489B gzip, seed=1792576635, data 496B, key_src 128B=0f62f2c0…)`
  - run⑤：`(plain 489B gzip, seed=1792577093, data 496B, key_src 128B=3117bfcc…)`，且 run⑤ 复核：
    `b64(key_src)==json.key`、`b64(data_src)==json.data`、data 解密==plain、重加密逐字节相等（第三次独立验证）
  这是 K2（unicorn 回放 `0x1a208a8`）的完美校验输入 —— 回放必须同时复现 `data` 与 `key_src`。
- 补充排除（run⑤ 后修正实现再测）：**AES-128 key schedule（176B，含 `[0:128]` / `[48:176]` 两种取窗）**
  对候选 K（rand32[:16]、rand32[16:]、tab93[:16]、table 片段）**均不等于 key_src**（此前该测试因 rcon 未 &0xFF 而报错，
  已在本轮修正并实测排除）。

**剩余实验（K2，主机侧、不再刷设备）**
1. arm64 unicorn 载入 `0x1a208a8` + 其局部 helper（`0x1a1fd0c`/`0x1a1fc54`/`0x1a1fc84`/`0x101a1fxxx`）与常量表；
2. shim `malloc/memcpy/bzero/free/srand/rand/time`（`rand` 用 Park–Miller 真实序列喂入，已 125/125 验证）；
3. 输入 run④ 的 plain 489B 与 `x0/x1/x2`，在 `0x1a1fd0c` 入口下断点 dump `src` → 与 `key_src`(128B) 对拍；
4. 若命中：`key_src` 视为**可复现**（模拟器级），并可据此把 `F` 的边界缩到具体 helper → 转写纯 Python；
5. 若模拟器跑不起来：保留 `key = base64(key_src)` 的编码结论 + run④ oracle，标注 `key_src` 生成 OPEN。

### 3.4 需要 hook 的 (输入,输出) 对

| # | hook 点 | 入参 | 出参 | 用途 |
|---|---|---|---|---|
| 1 | **`0x1a208a8`**（C） | `x0/x1/x2`（明文 ptr/len/out buffer） | 返回长度 + out buffer JSON | **核心**：明文↔`{"key","data"}` 直接对拍 |
| 2 | **`0x1a1fd0c`**（builder 内 base64 编码器） | `x0/x1` = 编码前 src/len | 返回长度 + `x2` dst 文本 | **run④ 已闭合 `key` 编码层**（128B key_src / 496B data） |
| 2 | `+[TMPddId pdd_encrypt:]` `0x1a28a78` | `x2` = 明文 NSData | NSString | phantom 链的明文（gzip 后） |
| 3 | `-[TMRiskManagement encryptDictionary:]` `0x1a2af6c` | `x2` = dict | encryptInfo 字符串 | phantom 明文来源 |
| 4 | `-[TMRiskManagement gzippedDataWithData:]` `0x1a2b03c` | `x2` = NSData | NSData | gzip 阶段 |
| 5 | `+[TMPddId dictForPddIdWithParam:]` `0x1a28984` / `rawPddIdInfoWithParam:` `0x1a27b28` | param dict | dict / JSON 串 | meta 明文来源与字段谱系 |
| 6 | `-[PDDRiskManagement dictForPddIdWithInfo:]` `0xb61c2c` | info dict | dict | PDFP 指纹并入点 |
| 7 | `-[PDDMeta loadMetaInfoWithURL:…]` `0xb4db14` | 参数 dict | — | meta_info 全量参数（`data2/aid/dcheck/ip/innerFirmInfo`） |
| 8 | `-[PDDMeta reportExtraInfo:config:]` `0xb4e868` | info/config | — | phantom body 组装 |
| 9 | `srand` / `rand` / `time` | seed / 值 | — | **复现 rand 序列**（关键，`time(NULL)` 可枚举） |
| 10 | `SecKeyCreateEncryptedData`（导出） | — | — | 证伪候选 C（RSA） |

---

## 4. 字段谱系表（生产者 → 存储 → 消费者 → 强度）

| 字段 | 分类 | 生产者 | 存储/生命周期 | 消费者 | 强度 |
|---|---|---|---|---|---|
| `te.gif` body | **① 本地** | `PDDAnalyseImplementation eventCenter:encryptedDataWithData:headers:`（AES-GCM） | 一次性（每请求新 IV） | `th.pinduoduo.com/te.gif` | **离线逐字节 55/55** |
| `te.gif` `nonce` | ① 本地随机 | `AMAES random128BitKey`（`SecRandomCopyBytes` 16B） | 随请求 | 服务端解密用 IV | 强（解密成功即证） |
| `te.gif` 固定 key | ① 静态常量 | `__data` RVA `0x3e069a0` | 编译期 | 同上 | 逐字节验证 |
| `te.gif` 明文 | ① 本地生成 | `AMAns*` 事件队列（gzip 后加密） | 一次性 | 服务端埋点 | 明文可读（gzip 后 form 串） |
| `anti-token` 骨架 | ① 本地 | `TMAntiToken`（head mark 4B + LE16 + 字段 buffer） | 每请求 | `AMHTTPRequest rewrite_httpRequest` | 骨架强；**编码层未定** |
| `anti-token` `random_number` | ① 本地随机 | `arc4random_buf(8)` → `%llu` | 每请求 | 字段 buffer | 强（随机源实测） |
| `anti-token` `encode_*` 耗时 | ① 本地（侧信道） | `CACurrentMediaTime` 差值 × 常数 | 每请求 | 字段 buffer | 强（结构实测；值不可复现也不需复现） |
| `meta_info.key` | ① 本地（按秒确定） | `0x1a208a8` 第二阶段：128B 材料 →（未知变换）→ base64 | 同一 `time(NULL)` 秒内相同（trace/抓包一致），跨秒不同 | 服务端取 AES key | **② 未解**（候选 A/B/C，见 §3.3） |
| `meta_info.data` | ① 本地 | `0x1a208a8`：AES-128-CBC(K=rand32[:16], IV=0, PKCS#7) + 标准 base64 | 每请求（依赖明文与 seed） | 服务端 | **① 逐字节验证**（trace 重加密=抓包） |
| `meta_info.data2` | ① 常量 | `'1'`（版本/通道） | — | 服务端 | 抓包直读 |
| `meta_info.aid/dcheck/ip/pdd_id/innerFirmInfo` | ②/③ 混合 | `PDDMeta loadMetaInfoWithURL:` 组参；`innerFirmInfo` 来自 `PDDRiskManagement` | 每请求 | 加密前明文 | 需 trace（本次 hook 覆盖） |
| `phantom.encryptInfo` | ① 本地 | `encryptDictionary` → `pdd_encrypt:` → `0x1a208a8` | 每请求 | 服务端 | 同 meta |
| `risk_token` | ③ 服务端/配置 | 内置常量 `pdd_builtin_risk_token`（`0x1027bd2ea`）+ App Group `risk_token` + `/api/rctk/token/public` | 配置/缓存 | anti-token 族 | 候选（不在本任务范围） |

---

## 5. 需要 hook 的 (输入,输出) 对（按 run 的完成度）

**第一次冷启动 run（2026-10-21 17:38）已拿到 ✅**
`srand/rand(125)`、`0x1a208a8` 入参+明文+输出、`pdd_encrypt:` 明文、`encryptDictionary` dict、`gzip_in/out`、
`loadMetaInfoWithURL`/`dictForPddIdWithInfo`/`reportExtraInfo`、`eventCenter:encryptedDataWithData:` + `amaes_gcm_in`、
`Proxima evalData:`（1 次，早于 meta 链，不参与）。

**第二次（短 attach run，hook v2）需要的 P0 对**

| # | hook 点 | 入参 | 出参 | 用途 |
|---|---|---|---|---|
| 1 | `0x1a1fd0c`（builder 内 base64 编码器） | `b64_src` = 编码前字节 | `b64_out` 文本 | **`key` 字段 128B 明文 → §3.3 候选 A/B/C 一次判死** |
| 2 | `0xb63814 getRiskToken` / `0xb65684 shortRiskTokenWithUrl:antiIndex:` / `0xb64dbc longRiskTokenWithUrl:antiIndex:` / `0xb642a4 lessRiskTokenForUrl:force:` / `0x8c238 getShortRiskToken` | url / antiIndex | token 对象（bytes + ascii） | **wire anti-token 直取**（`1ac…`） |
| 3 | `0x73848 -[AMHTTPRequest headers]` / `0x5aaa24 getOriginHeaders` | — | header dict | wire `anti-token`/`rctk` 明文 |
| 4 | `0x21157e0 -[AMMCmtAdaptor headersForURL:data:]` | url / data | header dict | rctk/anti-token 组装出口 |
| 5 | `0x1a21d7c getAnitTokenWithData:` / `0x1a21fe0 getHeadMarkData` / `0x1a21468 encodeTokenWithDictionary:` / `0x1a2186c genTokenWithDictionary:cost:` | 见 §6.1 | NSData / 对象 | anti-token 骨架逐字节（本次未跑到 long/encode 路径） |
| 6 | `0x1f88ddc AMAES random128BitKey` / `0x1f89090 encryptDataGCM:…` / `0x7668a4 eventCenter…` | 见 §6.1 | NSData | te.gif 运行期互证（离线已闭环，可选） |

P1（补谱系/证伪白盒）仍与第一阶段相同：`0x1a28a78`/`0x1a2af6c`/`0x1a2b03c`/`0x1a28984`/`0x1a27b28`/`0xb61c2c`/
`0xb4db14`/`0xb4e868`/`0x4add44`/`0x4ad9b8`/`0x10c6e4`/`0x10bad4`。第一次 run 已证明 `whiteDecrypt:`/`firmDecrypt:` 0 命中。

---

## 6. Hook 规格与运行方法

### 6.1 脚本

- `projects/pdd/hooks/proto_trace_risk.js` —— 纯原生 Interceptor（无 ObjC bridge）：
  - 主二进制定位：`Process.getModuleByName('pinduoduo')` → `Process.mainModule` → 路径兜底；
  - 全部按 **IMP/函数 RVA attach**（`base + RVA`），attach 前用 `Process.findModuleByAddress` 校验归属，
    并记录函数序言 16B 指纹（验版本，防错包）；
  - NSString/NSData/NSDictionary 读取一律走 `objc_msgSend` + `object_getClassName` 判定类型，
    **未知类型不调 `-description`**（避免触发业务代码）；
  - 随机源：`arc4random_buf`、`srand`、`rand`（只在 `0x1a208a8` 执行窗口内采样，≤400 次）、`time`、`SecRandomCopyBytes`；
  - 限次：单点 80 次、全局 6000 事件、NSData 预览 64KB、字符串 4KB、dict 展开 48 键/深度 3；
  - 只读：不修改参数/寄存器/返回值；每处 try/catch；异常走 `tag:"err"`。
  - 事件协议与各点参数布局写在文件头（A1–A4 段），可直接当规格审阅。
- `projects/pdd/scripts/run_risk_trace.py` —— runner（`connect._laohe_call_with_timeout` 兜底所有 Frida 调用）：
  - `--spawn --kill-first --seconds 150`（冷启动，一次性）或 `--attach --seconds 90`；
  - 落盘 `projects/pdd/artifacts/proto_trace/risk_trace_<ts>.jsonl` + `.meta.json`；
  - 结束时打印 **accept 表**（缺哪项证据），并给 non-zero 退出码。
- `projects/pdd/tools/proto_client/risk_hook_dryrun.js` —— **上真机前的逻辑 dry-run**：
  用 Node + 假 Frida API 装载 hook 脚本，断言「39 个 attach 点全部 ok / 各 hook 的参数布局 /
  NSData→`buf` 事件带二进制 / **`_NSInlineData` 类名兼容** / dict 展开 / base64 编码器 src+dst /
  token manager 返回 / 限次生效 / nil 返回不崩」。
  已跑通；历史收益：抓出 2 个真实 bug（`mPtrx` 丢第三参数、class 正则漏 `_NSInlineData`）。改 hook 后先跑它。

### 6.1b hook v2 相对 v1 的变更（依据第一次真机 trace 的 MISS 项）

| 变更 | 原因 | 效果 |
|---|---|---|
| `isDataCls`/`isStrCls` 改为子串匹配（`/Data/i`、`/String/i`） | 真机返回值是 `_NSInlineData`、`__NSCFConstantString`，v1 正则不匹配 → `buf:head_mark`/`anit_token_*`/`amaes_iv`/`amaes_gcm_out` 全 MISS | 所有 NSData/NSString 返回值可抓 |
| 新增 `0x1a1fd0c`（builder 内 base64 编码器）| `key` 字段 128B 的编码前字节是唯一缺口 | `b64_src`（≤8192B）+ `b64_out` 文本 |
| 新增 `0x73848 -[AMHTTPRequest headers]`、`0x5aaa24 getOriginHeaders` | v1 的 `description` 实测为空串 → 取不到 wire header | wire `anti-token` 直取 |
| 新增 token manager 5 点（`getRiskToken`/`getShortRiskToken`/`riskTokenForUrl:force:`/`shortRiskTokenWithUrl:antiIndex:`/`longRiskTokenWithUrl:antiIndex:`/`lessRiskTokenForUrl:force:`） | 冷启动只走 short 路径，`getAnitTokenWithData:` 未命中 | wire token 与 NSData 直接对拍 |
| 新增 `0x21157e0 -[AMMCmtAdaptor headersForURL:data:]` | rctk/anti-token 组装出口 | header dict 明文 |
| 新增 `TMAntiToken appendStringData:`/`appendLongData:`/`appendDoubleData:` | 定性 head/长度前缀的拼装顺序 | 字段 buffer 逐段可见 |
| `rewrite_httpRequest` 增加多 selector header 探测 | `description` 为空 | 兜底取 header |

### 6.2 运行（给 Lead）

第一次（已完成 ✅，2026-10-21 17:38）：冷启动 150s → `risk_trace_20261021_173840.jsonl`。
meta/phantom 已结案（§3.2）；**第二次只需 short attach run**（不重启、不动 session），拿 anti-token 与 `key` 字段：

```powershell
Set-Location E:\PythonCodeObject1\ios_reverser_opus
$env:IOS_DEVICE_UDID = "CHANGE_ME_REQUIRED"
# hook v2（已修 _NSInlineData + 新增 13 个点）；保持 App 在前台运行，attach 60~90s
.\.venv\Scripts\python.exe projects\pdd\scripts\run_risk_trace.py --attach --seconds 90
```

期望新 JSONL 里出现：`buf:head_mark`(4B `03 02 7b 00`)、`buf:anit_token_out`/`..._data`、
`leave:AMHTTPRequest_headers`(含 `anti-token`)、`leave:shortRiskTokenWithUrl_antiIndex`、
`enter:tm_base64_encoder`+`buf:b64_src`(两个：128B=key 明文 / 496B=密文)、`leave:b64_out`。

拿到新 JSONL 后：

```powershell
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_risk.py --trace projects\pdd\artifacts\proto_trace\risk_trace_<ts>.jsonl
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_trace_fit.py --trace projects\pdd\artifacts\proto_trace\risk_trace_<ts>.jsonl
```

### 6.3 验收（JSONL 里必须出现的证据）

| key | 期望 | 第一次 run |
|---|---|---|
| `rand:srand` + `rand:rand` | 种子与序列（复现 rand） | ✅ 125/125 |
| `enter:json_builder` + `buf:json_builder_in` / `buf:json_builder_out` | 明文 ↔ `{"key","data"}` 对 | ✅ |
| `buf:pdd_encrypt_in` / `leave:encryptDictionary` / `buf:gzip_in`/`gzip_out` | phantom 明文链 | ✅ |
| `buf:head_mark` | 4B = `03 02 7b 00` | ❌（class 正则 bug，v2 已修） |
| `buf:anit_token_in_data` / `buf:anit_token_out` | 字段 buffer 与 token 原始字节 | ❌（本次未走该路径） |
| `leave:AMHTTPRequest_headers` / `leave:shortRiskTokenWithUrl_antiIndex` | wire anti-token 明文 | ❌（v2 新增点） |
| `buf:b64_src` / `leave:b64_out` | key 编码前 128B / data 编码前 496B | ❌（v2 新增点） |
| `buf:te_encrypt_in` / `buf:amaes_iv` / `buf:amaes_gcm_out` | te.gif 运行期互证 | 部分（`te_encrypt_in` ✅，iv/out 因 class bug ❌；离线已闭环，非必需） |

> 若某项 MISS：先判断是"业务没跑到"（冷启动窗口/事件不足/限次）还是"hook 点错"（`hook` 事件里 `ok:false`）。

### 6.4 v2 冷启动崩溃分析 + 最小 hook（`proto_trace_risk_min.js` v2.1）

**现场（两次上机，JSONL 均保留）**

| run | 结果 |
|---|---|
| attach 90s（App 空闲）`risk_trace_20261021_174849.jsonl` | 340 events：te.gif 三点（`te_encrypt_in`/`amaes_iv`/`amaes_gcm_out`）✅ 全 OK；anti-token/key/builder MISS（空闲期无 api 请求，符合预期）；`leave:AMHTTPRequest_headers` 79（封顶点）+ `getOriginHeaders` 71 |
| 冷启动 spawn 150s `risk_trace_20261021_175029.jsonl` | **136 events 后 App 约 1s 死亡**（`alive: None`）；39 点全部 attach ok、ready ok；期间只有 **`leave:AMHTTPRequest_headers` 79 条（dict=null / `NSTaggedPointerString` / 少量 `__NSFrozenDictionaryM` 且走 `-description`）**、`arc4random_buf` 8、`time` 2，之后无任何业务函数；`js_errors=0`（无 JS 异常 → 静默 native 崩溃/被杀） |

**crash 假设（按证据强度）**

1. **最强候选：`-[AMHTTPRequest headers]`(0x73848) hook + `describeObj` 的 `-description` 兜底**
   - 死亡前唯一命中的业务函数就是它，且 80 次/1s 说明它是**热 getter**；
   - v2 的 `describeObj` 对 `__NSFrozenDictionaryM` / `__NSCFDictionary` / `__NSCFConstantString` 等
     **不匹配 dict/string 正则** → 落到 `-description`；trace 里能看到 `"desc": "{ ks = { 9k9_... }"`（AB 配置字典）；
   - 在冷启动早期线程上对**运行时内部冻结集合**做 description（40 次/秒级）→ 触发 AB 管理器 KVO/懒实现，
     形成 **handler 内再入** 或栈膨胀；配合 v2 无 respondsToSelector 门控、无重入保护 → 崩溃。
2. **次强：早期 msgSend 递归**：handler 内调 `-allKeys/-objectForKey:`/`-UTF8String` 时，若对象是
   正在被其它线程 realize/释放的临时对象（`dict=null` 那 79 条说明返回值本身很可疑），可能踩到
   `NSTaggedPointerString`/已释放对象。
3. 排除项：不是"无流量"（idle run 能跑满 90s）；也不是 39 点安装本身（v1 26 点冷启动可跑 150s）；
   `getKeyMapValue` 在两次 run 中 **0 命中**，不是崩溃原因；`AMAES/whitebox/Proxima` 在崩溃前 0 命中。

**v2.1 最小 hook（已交付 `hooks/proto_trace_risk_min.js`）**

- 保留 16 点：`getHeadMarkData` / `getAnitTokenWithData:` / `encodeTokenWithDictionary:` /
  `genTokenWithDictionary:cost:` / `shortDataWithParams:cost:` / **`getKeyMapValue`** /
  **`TMAntiToken appendStringData:`（wire token 单点）** / `tm_base64_encoder` /
  `json_builder` / `pdd_encrypt:` / `encryptDictionary:` / `srand` / `rand` / `time` / `arc4random_buf`
- **删除**：`rewrite_httpRequest` / `AMHTTPRequest headers` / `getOriginHeaders` / `AMAES*` /
  `whiteDecrypt` / `Proxima` / `AMAns*` / token manager 5 点（即崩溃嫌疑点全移除）
- 加固：`object_getClassName` → 类族判定 → **`respondsToSelector:` 门控** → 才 msgSend；
  **永不调 `-description`**；未知类只报类名；每点 **80 次**；NSData 预览 **4KB**；
  `tm_base64_encoder` 只在 builder 窗口内工作；每点 **重入保护**；全部 try/catch。
- dry-run：`node projects/pdd/tools/proto_client/risk_hook_dryrun.js`（v2 39 点）
  与 `HOOK_JS=projects/pdd/hooks/proto_trace_risk_min.js node ...`（min 15 点）**均全绿**；
  min 断言覆盖 `_NSInlineData` / `__NSFrozenDictionaryM`（不调 description）/ 未知类零 msgSend /
  base64 窗口 gate / rand 窗口 gate。

**min 版冷启动预期 accept 表**（`run_risk_trace.py --hook .../proto_trace_risk_min.js --spawn --kill-first --seconds 150`）

| key | 预期 | 说明 |
|---|---|---|
| `ready` / 15+ `hook` ok | ✅ | 全部 attach 成功、序言指纹可核版本 |
| `rand:srand` / `rand:rand` | ✅ | 125 个 rand()（builder 两次 srand 同 seed） |
| `enter:json_builder` / `buf:json_builder_in` / `buf:json_builder_out` | ✅ | x1=明文长度；out=`{"key","data"}` |
| `enter:tm_base64_encoder` / `buf:b64_src` / `leave:b64_out` | ✅（2 组） | **`b64_src` 128B = key 明文；496B = data 密文** ← 判定 key |
| `buf:pdd_encrypt_in` / `enter:encryptDictionary` | ✅ | phantom 链 |
| `leave:short_data_out` + `buf:short_data_out_data` | ✅（大概率） | 冷启动只走 short 路径（v1 已见 29 次） |
| `buf:head_mark` / `buf:anit_token_in_data` / `leave:encode_token_out_data` | 可能 MISS | 取决于是否走 long/encode 分支（v1 冷启动未走） |
| `enter:TMAntiToken_appendStringData` | 可能 MISS | 同属 long/encode 路径；若 MISS 则下一轮换 `AMMCmtAdaptor headersForURL:data:` 单点 |
| te.gif 三点 | 不要求 | min 版不挂 AMAES（离线已闭环） |

判定规则（拿到新 JSONL 立即跑）：
- `b64_src` 中长度 128 的那条 → 与 `builder_materials(seed).table/table_rev` 比较 → **key 明文直接判定**；
- `short_data_out_data` + `head_mark` + 任何 `*_wire`/`1ac…` 字符串 → anti-token A/B 判定
  （`b64(nsdata) == wire[3:]` ？ nsdata 长 48B ？ 前 4B == `03 02 7b 00` ？）。

**run⑤（min2 v2.2）实跑结果 —— 收官**

- App 存活 pid=60855、724 events、js_errors=0；`buf:short_data_out_data`（26×34B）、`buf:pdd_encrypt_in`（489B）、
  `leave:AMMCmtAdaptor_headersForURL_data`（9 次）全部 captured → **读取修复生效**；
- `b64_src` 128B/496B 再次 captured → `b64(key_src)==json.key`、`b64(data_src)==json.data`、
  `data` 解密==plain、重加密逐字节相等（第三次，seed=1792577093）；
- anti-token：short NSData 恒定 **34B** → b64 **48 字符** ≠ wire **64 字符** → **候选 A/B 无法对齐**；
  `AMMCmtAdaptor` 返回空 header dict、long/encode 路径 0 命中、全 trace 无 `1ac` → **冻结为未知**（§2.5）。

---

## 7. 未解项 / 风险 / 止损

1. **anti-token 编码层未定（② 未还原；run⑤ 收官冻结）**：run①（v1）/run④（min v2.1）/run⑤（min2 v2.2）
   都只命中 `shortDataWithParams:cost:`（29/29/26 次，short token 路径）；`getAnitTokenWithData:`/
   `encodeTokenWithDictionary:`/`getHeadMarkData` **冷启动 0 命中** → **long/encode 路径冷启动 150s 不触发**。
   **run⑤ 收官证据**：short NSData = 34B（`08 f0`+`imjn1yym`+5B 递增计数+`01 00 00`+8B 变+8B 固定）→
   b64 仅 **48 字符** ≠ wire 的 **64 字符** → 候选 A/B **无法对齐**；`AMMCmtAdaptor headersForURL:data:`
   9 次均返回**空 dict**（无 token 键）；全 trace 无 `1ac` 字符串。**结论：冻结未知，不再刷设备**。
   已排除"标准 base64(head‖len‖data)"的朴素形态（57/57 反证），并确认 `1ac` 是常量前缀（`1ac%@"` 字面串）。
   **不阻塞 e2e**：E2 已证明首页 GET 不带 anti-token 也 200（§2.6）。
2. **`key` 字段（128B）**：**编码层 ① 已闭合**（run④/run⑤：`b64(key_src)==json.key`，172 字符逐字符相等）；
   **`key_src` 生成算法 ② 冻结**：已取到 128B 明文；排除 table/table_rev 直出、反转、纯置换、固定 XOR 掩码、
   AES-CBC(候选K,IV)/ECB/CTR/CFB/OFB 加解、AES key schedule、子串包含、跨 5 样本位置无关字节替换。
   剩余 K2（arm64 unicorn 回放 `0x1a208a8`，主机侧，run④/run⑤ 四元组作 oracle）/K3（静态第二阶段 helper）。
3. **`0x1a208a8` 入参布局**：已由 trace 证实（`x0=ptr,x1=len,x2=out`），不再是推断。
4. **meta_info 的 `data` 未单独复核**：run① builder 只被 phantom 链调用 1 次；meta_info 走
   `dictForPddIdWithInfo:` 后没有触发 builder（可能"按秒缓存/复用"）。旧抓包 meta 样本 seed 扫描未命中
   JSON/gzip → meta 的 `data` 可能来自另一条产生路径或更早的秒。min hook 已保留 `dictForPddIdWithParam:`
   **之外的** `getKeyMapValue`/builder 观察点，但不再强求。
5. **hook v2 冷启动崩溃（已定位嫌疑、已收敛）**：见 §6.4；min hook 移除了全部嫌疑点（headers/rewrite 等）。
   若 min hook 仍崩 → 记录为"注入对冷启动敏感"，不再尝试第三种 hook。
6. **4KB cryptid 区间**（`__text` 最前 `0x4000..0x5000`，熵 7.9565）：本任务全部 RVA 都不在其中。
7. **版本绑定**：te.gif 静态 key `0x3e069a0`、S-box/base64 表位置、全部 RVA 仅对 build `202610181455` 成立。
8. **不批量重放**：本任务未发任何请求；验证只用 hook 输出 + 已有抓包 + Lead 的纯协议探针证据。
9. 风险边界：hook 会让 `TMRockInfo.fridaCheck` 看到注入（`0x1a2bb78`）；本脚本**不做任何对抗/清洗**。
   若 App 行为改变，属观察副作用，需在结论里标注。

---

## 8. 反误判点（避免把别的东西当结论）

- `CCCrypt` + `CCHmac` 调用点（`0x10bad4/0x10bf30` `PDDDataCrypt`、`0x35416c` 面容 AES 等）**不是** te.gif / meta_info 的算法：
  te.gif 走 BoringSSL EVP AES-GCM；meta_info 走 `0x1a208a8` 自带 AES 实现。Pods/OpenSSL 的 S-box 不能当白盒证据。
- `ALWhiteDecryptHelper` / `Proxima`（TACM 字节码 VM）服务于 **Almighty 容器插件资产**（`model.bin`/`js` 解包），
  与 meta_info/phantom 的 `0x1a208a8` 无调用关系（静态调用点 + 本任务 hook 会证伪）。
- `__TM_SECURITY_DEVICE__` 模板里的 `encode_*` 是**耗时侧信道**，不是密钥派生 —— 不要试图"复现"其数值。
- `x_d1`（`/video/config/<rand>`）与 anti-token/te.gif 无关，主二进制内 0 字面串，仍属未解（task 外）。
- **`anti-token` 缺失仍 200 成功 ≠ anti-token 无用**：200 只是"不是硬门"，风险分/灰度/其它接口消费未测（§2.6 边界）。
  同理，`te.gif` 的 `t-len`/`nonce` 头存在也不代表服务器强校验（本任务不测服务端校验强度）。
- "抓包 HTTP 200 / 结构能解析"不是算法还原判官；本文件的判官是**固定完整输入后的逐字节相等**（te.gif/meta data 已过）。

---

## 9. 附录

### 9.1 RVA 速查（build 202610181455；VA = 0x100000000 + RVA）

| 用途 | RVA |
|---|---|
| 安全 JSON 构造器（`{"key","data"}`） | `0x1a208a8` |
| `pdd_encrypt:` / `dictForPddIdWithParam:` / `rawPddIdInfoWithParam:` | `0x1a28a78` / `0x1a28984` / `0x1a27b28` |
| `encryptDictionary:` / `gzippedDataWithData:` | `0x1a2af6c` / `0x1a2b03c` |
| `dictForPddIdWithInfo:` / `loadMetaInfoWithURL:` / `reportExtraInfo:config:` | `0xb61c2c` / `0xb4db14` / `0xb4e868` |
| `getHeadMarkData` / `getAnitTokenWithData:` / `encodeTokenWithDictionary:` / `genTokenWithDictionary:cost:` | `0x1a21fe0` / `0x1a21d7c` / `0x1a21468` / `0x1a2186c` |
| `shortDataWithParams:cost:` / `getKeyMapValue` | `0x1a2972c` / `0x1a22098` |
| `rewrite_httpRequest` | `0x73e64` |
| `eventCenter:encryptedDataWithData:headers:` / `AMAES random128BitKey` / `AMAES encryptDataGCM:key:iv:tagLength:` | `0x7668a4` / `0x1f88ddc` / `0x1f89090` |
| `AMAES encryptData:key:iv:` / `base64EncodeData:` | `0x1f88f10` / `0x1f88e38` |
| `AMAnsDomainUploader uploadEventModelsListData:` / `AMAnsUploadManager sendMutableRequest:` / `willSendRequest:extraInfo:` | `0x4b3b74` / `0x4b61ec` / `0x767824` |
| `whiteDecrypt:` / `firmDecrypt:func:` / `Proxima evalData:` / `PDDDataCrypt` | `0x4add44` / `0x4ad9b8` / `0x10c6e4` / `0x10bad4` |
| **wire header / token（v2 新增）**：`-[AMHTTPRequest headers]` / `getOriginHeaders` / `-[AMMCmtAdaptor headersForURL:data:]` | `0x73848` / `0x5aaa24` / `0x21157e0` |
| **token manager（v2）**：`getRiskToken` / `getShortRiskToken` / `riskTokenForUrl:force:` / `shortRiskTokenWithUrl:antiIndex:` / `longRiskTokenWithUrl:antiIndex:` / `lessRiskTokenForUrl:force:` | `0xb63814` / `0x8c238` / `0xb63a90` / `0xb65684` / `0xb64dbc` / `0xb642a4` |
| 常量：AES S-box / 逆 S-box / base64 字母表 / te.gif key / JSON 格式串 / `1ac%@` 前缀串 | `0x27811bb` / `0x26ae1c0` / `0x29f6dfc` / `0x3e069a0` / `0x2967466` / VA `0x10286ab0d` |
| AES gf_mul / CBC xor helper / **builder 内 base64 编码器** / `firmDecrypt` 内层 | `0x1a1fc54` / `0x1a1fc84` / **`0x1a1fd0c`** / `0x1a1ff38`… |

### 9.2 方法与可复现工件

| 工件 | 内容 |
|---|---|
| `tools/proto_client/risk_static_probe.py` | 静态探针：thunk 归约（把 `bl 0x10233e338` 还原成 `w3=2` 这类寄存器搬运）、批量注解反汇编、常量表与标准算法逐字节比对；本次产出 `artifacts/algo_risk/static_probe*.json` |
| `artifacts/algo_risk/static_probe.json` | 30 个目标函数的注解反汇编 + thunk 表 + 常量表校验（`equals_aes_sbox: true` 等） |
| `artifacts/algo_risk/probe_te.json` / `probe_amaes.json` / `probe_keyfield.json` | te.gif 链、AMAES、builder 第二阶段 helper 的注解反汇编 |
| `tools/proto_client/risk_te.py` | te.gif 全实现 + 逐字节校验（**55/55**） |
| `tools/proto_client/risk_meta_cipher.py` | **`build_data()`：`data` 字段 ① 已定稿实现**；`key` 字段候选 A/B/C + `fit_from_trace` + 抓包结构分析 |
| `tools/proto_client/risk_key_resolve.py` | **`key` 定稿器**：从 trace 取 `b64_src` 128B/496B → 验证 `b64(key_src)==json.key`；对 key_src 做穷举关系检验 → `artifacts/algo_risk/key_resolve_report.json` |
| `tools/proto_client/risk_trace_fit.py` | **真机 trace 拟合器**：rand 模型自检 / builder 逐字节 / 链路互证 / 跨 run seed 扫描 → `artifacts/algo_risk/trace_fit_report*.json` |
| `tools/proto_client/risk_antitoken.py` | anti-token 形态分析 + 候选组装 + trace 拟合判定（兼容 v1 / min v2.1 / min2 事件名与 wire 字符串收集） |
| `tools/proto_client/risk_common.py` | Darwin Park–Miller `rand()`（125/125 验证）、`builder_materials()`、标准表常量、抓包样本加载 |
| `tools/proto_client/risk_hook_dryrun.js` | Node 假 Frida 的 hook 逻辑 dry-run（v2 39 点 / min 16 点 / **min2 17 点**；含 `_NSInlineData`、无 description、base64/rand 窗口 gate、AMMCmt wire 断言） |
| `scripts/verify_risk.py` | 统一校验器（L1 布局 / L2 密码 / **key 编码层** / L3 语义 + trace 拟合） |
| `scripts/run_risk_trace.py` | 真机 trace runner（`--hook`；min/min2 自动切换 accept 表） |
| `hooks/proto_trace_risk.js` / `_min.js` / **`_min2.js`** | v2 全量（39 点）/ v2.1 最小（16 点）/ **v2.2 推荐（17 点：修复读取 + AMMCmt wire 单点）** |
| `artifacts/proto_trace/risk_trace_20261021_17{3840,4849,5029,5701,0438}.jsonl` | **5 次真机 trace 全部保留**（①②③④⑤）；`trace_meta.json` 是 run① 的 builder 明文/key/data 抽取 |
| `artifacts/algo_risk/trace_fit_report.json` / `trace_fit_report_run4.json` / `key_resolve_report.json` | run① / run④ 拟合报告 + key 定稿报告（含 `b64(key_src)==json.key` 与穷举关系结论） |

### 9.3 复现命令

```powershell
Set-Location E:\PythonCodeObject1\ios_reverser_opus
$env:PYTHONIOENCODING='utf-8'

# 1) 静态探针（重算 thunk/常量/反汇编）
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_static_probe.py `
    --out projects\pdd\artifacts\algo_risk\static_probe.json

# 2) te.gif 逐字节校验（55/55）
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_te.py --verify

# 3) 真机 trace 拟合（rand 模型 / data 逐字节 / 链路 / 跨 run）
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\risk_trace_fit.py `
    --trace projects\pdd\artifacts\proto_trace\risk_trace_20261021_173840.jsonl `
    --out projects\pdd\artifacts\algo_risk\trace_fit_report.json

# 4) hook 逻辑 dry-run（改 hook 后必跑）
node projects\pdd\tools\proto_client\risk_hook_dryrun.js

# 5) 统一判官（含 trace 拟合）
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_risk.py --trace projects\pdd\artifacts\proto_trace\risk_trace_20261021_173840.jsonl
```

### 9.4 状态（最终，含 run⑤ 收官）

| 目标 | 状态 | 判官/证据 |
|---|---|---|
| **te.gif 应用层加密** | **① 结案** | 55/55 抓包重加密逐字节相等（含 gzip 层）；run② 运行期 `amaes_gcm_key/iv/in/out` 互证 |
| **/t.gif 明文埋点** | **① 结案（无密码层）** | 抓包直读明文 form 串；与 te.gif 同管线，仅 `encrypt_level` 门控 |
| **TMPddId `data`** | **① 结案（三次真机 trace）** | run①（seed 1792575524）/ run④（1792576635）/ **run⑤（1792577093）** 均：解密==plain、**重加密逐字节相等**、`b64(data_src)==json.data`；`build_data()` 可生成 |
| **TMPddId `key` 编码层** | **① 结案（run④+run⑤ 复验）** | `b64(key_src 128B)==json.key`（172 字符）逐字符相等；标准 base64 字母表实测 |
| **TMPddId `key_src` 生成** | **② 冻结（带逐字节 oracle）** | 已取到 128B 明文（3 个 run）；穷举 6 类变换 + 5 历史样本全部未命中；剩余 K2（unicorn 回放，主机侧）已预注册（§3.3b） |
| **anti-token** | **② 未还原（编码层）；run⑤ 收官冻结** | 骨架/前缀强定；57/57 抓包形态。**run⑤ 证据**：short NSData 26/26 = **34B**（`08 f0`+pdd_id+5B 递增计数+`01 00 00`+8B 变+8B 固定），b64 仅 **48 字符** ≠ wire 的 **64 字符** → 候选 A/B **无法对齐**；`AMMCmtAdaptor headersForURL:data:` 9 次均返回**空 dict**（无 token 键）；long/encode 路径 0 命中、全 trace 无 `1ac` → **冻结未知，不再刷设备**。**E2 无 token 200（§2.6，Lead 独立复跑 PASS）→ 不阻塞 e2e** |
| hook 交付 | **min2 v2.2 已就绪并上机成功** | `proto_trace_risk_min2.js`：17 点（16 + AMMCmt 单点）、无 responds 门控（读取修复在 run⑤ 生效：short_data/pdd_encrypt_in/AMMCmt 全 captured）、类名白名单+指针守卫、无 description、4KB、80/点、重入保护；dry-run **v2/min/min2 三版全绿** |
| 收官状态 | **设备侧结束** | 5 次 run 的 JSONL 全部保留；不再刷设备。剩余为**主机侧**离线工作：anti-token 静态调用图/34B 结构对位（§2.5）、`key_src` K2 unicorn 回放（§3.3b） |

### 9.5 交付清单（最终）

| 文件 | 说明 |
|---|---|
| `projects/pdd/docs/ALGO_RISK.md` | 本文件（结论/证据门/候选/谱系/hook 规格/复现实验设计） |
| `projects/pdd/hooks/proto_trace_risk.js` | v2 全量（39 点；冷启动会崩，仅 attach 空闲期用） |
| `projects/pdd/hooks/proto_trace_risk_min.js` | v2.1 最小冷启动（16 点，已验证不崩；有 responds 读取 bug） |
| `projects/pdd/hooks/proto_trace_risk_min2.js` | **v2.2 推荐**（17 点；修复读取 + AMMCmt wire 单点；dry-run 全绿） |
| `projects/pdd/scripts/run_risk_trace.py` | runner（`--hook` 别名；min/min2 自动切换 accept 表） |
| `projects/pdd/scripts/verify_risk.py` | 统一判官（L1 布局/L2 密码/L3 语义 + trace 拟合） |
| `projects/pdd/tools/proto_client/risk_te.py` | te.gif 全实现（55/55 逐字节） |
| `projects/pdd/tools/proto_client/risk_meta_cipher.py` | `build_data()`（data ① 定稿）+ key 候选/拟合 |
| `projects/pdd/tools/proto_client/risk_key_resolve.py` | **key 编码层/生成层定稿器**（run④：`b64(key_src)==json.key`；关系穷举） |
| `projects/pdd/tools/proto_client/risk_trace_fit.py` | trace 拟合（rand 125/125、builder 逐字节、链路、跨 run） |
| `projects/pdd/tools/proto_client/risk_antitoken.py` | anti-token 形态/候选/拟合（兼容 min/min2 事件名） |
| `projects/pdd/tools/proto_client/risk_common.py` | Darwin Park–Miller rand、`builder_materials()`、常量、样本加载 |
| `projects/pdd/tools/proto_client/risk_static_probe.py` | 静态探针（thunk 归约/注解反汇编/常量比对） |
| `projects/pdd/tools/proto_client/risk_hook_dryrun.js` | 三版 hook 的 Node dry-run（全绿） |
| `projects/pdd/artifacts/algo_risk/` | static_probe*.json / probe_*.json / te_gif_verify.json / trace_fit_report.json / **key_resolve_report.json** / key_field_samples.json / trace_meta.json |
| `projects/pdd/artifacts/proto_trace/` | **5 份真机 JSONL（①②③④⑤，全部保留）** + meta；run⑤ = `risk_trace_20261021_180438.jsonl`（min2 收官） |
