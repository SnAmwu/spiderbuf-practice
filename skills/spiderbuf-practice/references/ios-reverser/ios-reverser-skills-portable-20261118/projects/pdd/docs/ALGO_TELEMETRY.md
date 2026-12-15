# ALGO_TELEMETRY —— 埋点纯算化：t.gif sctk / APM pmm protobuf / te.gif 事件 schema

> 目标（task-10）：把三类埋点从 replay 升级为**纯算 / schema 化生成**，并用本地真机抓包做字节级验证。
> 边界：只读本地抓包与二进制；不连设备、不注入 frida；不改 `run_homepage_e2e.py`（属 transport-client），
> 本轮只交付生成器 + 验证 + 接入点说明。
> 时间：2026-10-21；样本版本：PDD iOS 8.28.0（build 202610181455），RVA 基准 `__TEXT` vmaddr `0x100000000`。

## 0. 结论总表

| # | 项 | 判定 | 验证数字 | 主要文件 |
|---|---|---|---|---|
| 1 | **APM pmm protobuf** | **① 纯算**（wire 结构完全解析，可重新编码/新画像生成） | **58/58 组 decode→re-encode 逐字节相等**（3.1KB–32.9KB，含 `/api/pmm/defined` 与 `/api/pmm/front_err`；转 gzip 前后一致） | `tools/proto_client/pmm_proto.py` |
| 2 | **te.gif 事件 form** | **① 纯算**（29 字段固定 schema；事件生成 → gzip → AES-GCM 全纯算） | **55/55 解密 + 55/55 form 重建逐字节 + 55/55 重加密整串逐字节**（含 gzip 层） | `tools/proto_client/telemetry_pure.py`（`te_*`） |
| 3a | **t.gif form/事件块** | **① schema 化**（body = N 个事件 form 串直接拼接；每块以 sctk 结尾） | **21/21 body 事件块重建逐字节**；480 个事件块 / 48 种事件模板 | `telemetry_pure.py`（`tgif_*`） |
| 3b | **t.gif sctk 拼装/公式** | **① 已还原**（静态链 + 480/480 实测结构可解析；sig=b64(sha256(rctk_str))） | 480/480 事件块 sctk 结构解析；base45 常量 480/480 一致 | 本文 §2 |
| 3c | **t.gif sctk（生成 + 输入）** | **① 纯算成立**：公式 `sig=base64(pdd_hash2(rctk_str,mode=0))` + `sctk=sig+0+nonce+00#+st[:45]`；输入 `st`=③ 复用、`post/ts/ver/nonce`=①；dfp 非输入 | **v3 真机 37/38 full_match、命中样本 125/125 逐字符（§2.5）**；1 例冷启动首调用异常已登记 | `telemetry_pure.sctk_generate`、`sctk_trace_fit.py`、`hook_sctk_inputs_v3.js` |
| 3d | **t.gif 设备态字段画像化** | **② 方案化**（默认取模板常量 / 画像值，见 §2.6） | `tgif_generate` 可生成；字段分类表见 §2.6 | `telemetry_pure.py` |
| 4 | 白盒 / Proxima | **不需要**（本三项均为标准 native 实现：protobuf/gzip/AES-GCM/SHA256，无 VM/白盒） | 静态 + 逐字节验证 | — |

**验证命令（仓库根）**

```powershell
Set-Location E:\PythonCodeObject1\ios_reverser_opus
$env:PYTHONIOENCODING='utf-8'
# 统一判官（pmm/te.gif/t.gif 全跑，产出 artifacts/algo_telemetry/**）
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_telemetry_pure.py
# 分项
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\pmm_proto.py verify
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\telemetry_pure.py --all
# sctk hook v2 本地 dry-run（Node 假 Frida，无需设备）
node projects\pdd\artifacts\algo_telemetry\_dryrun_sctk_v2.cjs
# 生成 demo（新画像 pmm / te.gif / t.gif / sctk）
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\telemetry_pure.py --schema projects\pdd\artifacts\algo_telemetry --demo projects\pdd\artifacts\algo_telemetry\demo
```

---

## 1. te.gif 事件 form（① 纯算）

### 1.1 实测结构

`POST th-b.pinduoduo.com/te.gif`（以及 `th.pinduoduo.com/te.gif`）：HTTP 头 `nonce`/`sver`/`Content-Type`/`t-len`/`tk-ext`，
body = `AES-128-GCM(固定 key, iv=nonce) over gzip(form)`（密码层见 `docs/ALGO_RISK.md` §1，55/55 已闭环）。
解出明文后是**单个事件**的 form：

| 属性 | 实测值 |
|---|---|
| 字段数 | **29**（55/55 样本完全一致） |
| 顺序 | **固定**（55 个样本只有 1 种顺序，见 `artifacts/algo_telemetry/te_schema.json`） |
| 值编码 | `application/x-www-form-urlencoded`；本实现保留**原始百分号编码字节**（`te_parse_form`） |
| 字段集 | `tlp, idfa, source, op, time, user_id, internal_version, app_version, pdd_id, log_id, install_token, local_port, orient, local_ip, _sr, platform, idfv, acc, network, gravity, data_type, sub_op, uin, model, _ck_sequ, seq, sensor_time, czx, sctk` |

字段分类（①②③ 只对"生成是否需要设备外材料"分层；证据类型均为**实测抓包 + 逐字节验证**）：

| 类别 | 字段 | 生成方式（纯算） |
|---|---|---|
| ① 现算/常量 | `op, time, seq, sensor_time, log_id, _ck_sequ, data_type, sub_op, tlp, app_version, platform, czx` | 时间取 `now_ms`；`log_id`=16B hex 随机；`seq`=模板+Δ；`tlp="n,<float>,n"` 采样时延随机；`_ck_sequ/_sr/data_type/sub_op/czx` 取常量/配置 |
| ② 设备/账号态 | `pdd_id, user_id, uin, install_token, idfv, idfa, model, internal_version, local_port, local_ip, orient/acc/gravity` | 由**画像 profile**给出（`new_identity_profile()` 生成新 pdd_id/install_token/idfv；传感器值=随机浮点三元组；local_port=随机高端口） |
| ②③ 签名 | `sctk` | 与 t.gif 同族（见 §2）；te.gif 的 sctk 若 profile 提供 `st` 可现算，否则 replay |
| ③ 配置 | `source, _sr, czx` | 远程配置/常量（当前取模板值） |

### 1.2 生成器

```python
import telemetry_pure as T
prof = T.new_identity_profile()                 # 新画像
form = T.te_generate(prof, template_plain, now_ms=...)   # 29 字段、原顺序、原编码风格
enc  = T.risk_te.encrypt_events(form, iv)       # gzip(Apple) + AES-128-GCM，headers: nonce/sver/t-len
# 或：T.te_encrypt(form, iv)
```

- 密码层复用 `docs/ALGO_RISK.md` §1 的 `risk_te`（固定 key `4f34203af4e3f6a16a6aa64ba198dc21`，iv 随机 16B，tag 追加 16B）；
- gzip 用 `risk_te.gzip_like_apple()`（`mtime=0, XFL=0, OS=0x13(Darwin)`；本机 zlib 参数与真机一致 → 重加密可逐字节相等）；
- 新画像的 `sctk`：`st` 未提供时 replay 模板值（文档明确标注，不冒充纯算）。

### 1.3 验证（`scripts/verify_telemetry_pure.py`）

| 判据 | 结果 |
|---|---|
| 解密 + gunzip | **55/55** |
| form 解析→原样重建 == 明文 | **55/55**（逐字节） |
| 同 iv 重加密整串 == 真机 body | **55/55**（逐字节，含 gzip 层） |
| 新画像生成自检 | 29 字段 / 顺序保持 / 自解密回环通过 / `t-len` 与 body 长度一致 |

### 1.4 接入点（transport-client 后续做）

> **task-13 更新（replay 清除）**：`te_generate` 已改为**纯算**——模板只取字段顺序，值全部由
> `profile/(now_ms,rng)/config/st` 重算；设备态字段必须由 profile 显式提供；`sctk` 需显式协议 token `st`
> （task-12 接口），**不再 replay 模板值**。签名：`te_generate(profile, template_plain=None, now_ms=None,
> seq_delta=1, st=None, config=None, rng=None)`。逐字段审计见 `docs/ALGO_TELEMETRY_PURE_AUDIT.md` §1。

`run_homepage_e2e.py --telemetry te` 的 builder 可替换为：

```python
# 伪代码：在 run_homepage_e2e.py（属 transport-client，勿由本任务改）
import telemetry_pure as TP
prof = TP.DEFAULT_PROFILE | {"pdd_id": dev.pdd_id, ...}     # 或合成画像
form = TP.te_generate(prof, template_plain)                # 模板来自 proto_templates
enc  = TP.risk_te.encrypt_events(form, iv=os.urandom(16))
headers.update({"nonce": enc["headers"]["nonce"], "sver": enc["headers"]["sver"],
                "t-len": enc["headers"]["t-len"], "Content-Type": "application/octet-stream"})
body = enc["body"]   # → tls/h2 发送；HTTP 层 content-encoding: gzip 由 TLS 栈/Ans 层处理（真机 body 已是 gzip 后再加密）
```

---

## 2. t.gif（form/事件块 ①；sctk 公式 ①、输入 ②③ 冻结）

### 2.1 实测结构：body = N 个事件 form 串**直接拼接**

- 21 个真机 `/t.gif` 明文 body（846B–35.9KB），每个 body 由 1–38 个事件块组成（共 **480 个事件块**，48 种字段模板）；
- 每个事件块 = 一段 `k=v&...`，**最后一个是 `sctk=`**；块与块之间没有额外分隔符（整体仍是合法 form 串）；
- 事件块字段：公共字段（`page/op/time/pdd_id/install_token/log_id/model/network/_ck_sequ/uin/sctk` 等）
  + 事件特有字段（`page_el_sn/rec_goods_id/page_type/czx/is_gif/…`），完整表见 `artifacts/algo_telemetry/tgif_schema.json`；
- 解析/重建：`tgif_split_events()` / `tgif_join_events()`，**21/21 body 重建逐字节相等**；
- 生成：`tgif_generate(profile, template, ...)` 逐事件替换身份/设备态/时间，每块单独处理 sctk。

### 2.2 sctk 结构（实测 480/480 可解析，`artifacts/algo_telemetry/sctk_taxonomy.json`）

```
sctk = sig(43b64 + '=')                     # 32B 摘要 → base64
     + flag(1 位数字, 观测均为 '0')
     + nonce(32 位大写 hex, 随机 UUID 去横线)
     + "00#"
     + base45                                # 固定 45 字符 = st[:45]（设备 token 前缀）
     + ("$" + k + "=" + v)*                  # 逐事件注解（0..n 段）
     + ("#" + e1 + ["#" + e2])*              # 可选扩展段（e2 也可带 $k=v）
```

实测统计（480 事件块）：

| 项 | 值 |
|---|---|
| `base45` | **480/480 相同**：`00G476ZEekDUqe1g_YkX40_Gm8spX0vtL1H65Z0VnZ9Ht` |
| 注解 `$k=v` | **416/480** 有；key 计数：`log_id`134、`page_type`96、`czx`56、`op`35、`page_goods_list_last_request_time`32、`time`30、`rec_goods_id`16、`carrier_name`7、`boot_time`7、`enlarged_view`3 |
| 扩展段 `#e1[#e2]` | **44/480**；`e1` 恒为 `b5c206826e33c7db`，`e2` 前缀恒为 `3sx9KrmzAeE=`（e2 后也可再带 `$k=v`） |
| 长度 | 125–195 字符（依注解/扩展段数量变化） |

产物：`telemetry_pure.sctk_parse(value)` → `{sig, flag, nonce, tail(base45), e1, e2}`。

### 2.3 静态生成链（① 已还原）

| RVA | 符号/地址 | 作用 | 证据 |
|---|---|---|---|
| `0x7662c0` | `-[PDDAnalyseImplementation eventCenter:signatureWithParams:]` | analytics 签名入口：取 `PDDAnalyseTokenManager.getToken`（st）/ `AMAnsSignatureParams.time`（ts）/`appVersion`/`body`（post）/ `TMPddId signInfo`（dfp）→ 调 V2 | 注解反汇编（`artifacts/algo_telemetry/probe_signature_callers.json`） |
| `0x1ab9388` | `-[PDDSignatureGenerator generateSignatureV2WithTimestamp:version:post:st:dfp:]` | 门控 `isHitNewV2` → 调 PddSignature V2；返回 `@{@"sctk": value}` | 同上（调用表：`PddSignature` 0x102b94） |
| `0x102b94` | `-[PddSignature generateSignatureV2WithTimestamp:version:post:st:dfp:]` | 参数重排后调本地 `0x102c3c`，并把返回值放进 `sctk` 键 | 反汇编（`probe_telemetry_fn.json`） |
| **`0x102c3c`** | sctk 拼装实现（832B） | 生成 nonce（`[NSUUID UUID]` 去横线）、`srand(time)/rand()` 采样、按 `%@%@%@%@#%@` 拼 sctk；`#%@#%@` 追加扩展段 | 反汇编（`probe_sctk_sub.json`）；字符串 `rctk_plat=iOS&rctk_ver=%@&rctk_ts=%@&rctk_nonce=%@&rctk_rpkg=%@&rctk_post=%@&rctk_token=%@`、`%@%@%@%@#%@`、`00`、`1`、`0` |
| `0x102a38` | sig 计算 helper | `UTF8 bytes → 0x1027dc(32B) → NSData base64 → NSString`，即 **sig = base64(pdd_hash2(rctk_str, mode=0))** —— **PDD 定制两阶段 hash，不是标准 SHA-256**（0x1027dc 以 mode=0 调用；同族实现见 `sign_rctk.pdd_hash2`，已 105/105 验证） | 反汇编（`probe_sctk_hash.json`）+ 真机逐字符验证（37/38） |
| `0x8da98` | `-[PDDAnalyseTokenManager getToken]` | **st 来源**（缓存 token 的 getter；内置默认串见下） | objc 方法表 + 反汇编 |
| `0x1a27a9c` | `+[TMPddId signInfo]` | **dfp 来源**（classref `TMInformation`，dispatch_once 缓存） | 反汇编（`probe_token_signinfo.json`） |
| `0x1a2c52c` | `+[TMSignSDKInfo signInfo]` | 同族：`TMJailbreakInfo`/`TMRockInfo` 设备风险信息（备用 dfp 候选） | 同上 |

**公式（由 `0x102c3c` 反汇编 + 实测结构推得，证据门：静态实测 + 动态形态）**

```
rctk_str = "rctk_plat=iOS&rctk_ver=<version>&rctk_ts=<ts>&rctk_nonce=<nonce_hex>"
           "&rctk_rpkg=0&rctk_post=<post>&rctk_token=<st[45:]>"
sig      = base64(pdd_hash2(utf8(rctk_str), mode=0))   # 定制两阶段 hash（0x1027dc），非 SHA-256
sctk     = sig + "0" + nonce_hex + "00#" + st[:45]     # + 可选逐事件 $注解 / #扩展段（见 §2.2）
```
> **真机验证（v3 trace `risk_trace_20261021_184109`，2026-10-21）**：38 次 V2 调用中
> **37 次 sig+nonce+tail 整串 125/125 逐字符相等（37/38 full_match）**，逐字符相等率 **1.0000**；
> 仅冷启动首个调用 1 例不匹配（见 §2.5 的异常分析）。

- `st`：`-[PDDAnalyseTokenManager getToken]` 缓存值（**③ 服务端下发/内置可复用材料**）。内置默认串（二进制 cstring，RVA 0x1027bd301）：
  `005C2sy10hknDE7gVW68ztdyQn-HGdIccfOP0jHUK2EtVG67awhBLbHVBh08B5dOPG4oP`；
  **v3 hook 实取值（本机，69 字符）**：`00G476ZEekDUqe1g_YkX40_Gm8spX0vtL1H65Z0VnZ9Ht` + `DAgJb3mVGDLDqu2nYd-dkMkd`；
  即 `st[:45]` 恒为 `00G476…Z9Ht`（sctk tail），`st[45:]` = `DAgJb3mVGDLDqu2nYd-dkMkd`（rctk_token）。可作为**设备级可复用材料**（同 install_token 用法）；
- `dfp`：`+[TMPddId signInfo]`（② TMInformation 设备信息）——**注意：dfp 不是 sctk 公式输入**（不在 rctk_str 内）；
  v3 run 的 38 个 sctk 全部无扩展段，dfp 只在旧抓包的可选 `#e2` 扩展段出现（`3sx9KrmzAeE=`，即 dfp 值）；
- `post`：`-[AMAnsSignatureParams body]`（签名体；真机 = **t.gif 事件 form 去掉 sctk 字段后的串**，v3 已对齐）；
- `ts`：`-[AMAnsSignatureParams time]`；`version`：`appVersion`（8.28.0）；`nonce`：每次随机 UUID hex；
- **`$k=v` 注解**：416/480 事件块带，key 集合见 §2.2；与事件 form 字段**部分同值、部分不同/缺失**
  （40 同值 / 51 异值 / 325 事件里无该字段）→ 选择规则属 ③ 配置或上报层逻辑，未取证；
- **`#e1#e2` 扩展段**：44/480，`e1` 常量 `b5c206826e33c7db`、`e2` 常量前缀 `3sx9KrmzAeE=`，触发条件未取证（`0x102c3c` 中由
  `srand(time)/rand()` 采样 + `tv_sec-缓存<=600s` + `rand()%100/20` 等门控决定追加）。

### 2.4 判定

- **t.gif form/事件块：① schema 化**（21/21 逐字节重建；生成器可替换身份/设备态/时间）；
- **sctk 拼装 + 公式：① 已还原并真机验证**（480/480 结构实测 + 静态调用链/格式串/定制 hash 落地 +
  **v3 trace 37/38 full_match、命中样本 125/125 逐字符**）；
- **sctk 输入字段级**：`st` = **③ 可复用 token**（v3 实取 69 字符，复用即可）；`post/ts/ver/nonce` = **① 纯算**；
  `dfp` **不是 sctk 输入**（不参与 sig，仅在可选扩展段出现）→ **sctk 已可纯算生成**（仅需复用 st）。
  唯一遗留：1/38 冷启动首调用异常（§2.5）+ `$` 注解选择规则（③ 配置，见 §2.6 末）。

### 2.5 真机验证定稿（v3） + hook 实验记录

**v3 真机结果（`risk_trace_20261021_184109.jsonl`，冷启动 150s，404 events，js_errors=0，pid=61866）**

| 判据 | 结果 |
|---|---|
| V2 调用/返回 | **38 次 enter / 38 次 leave**，返回 dict 全部可读 |
| 字段可读性 | `timestamp` 38/38、`post` 38/38、`st` 38/38、`dfp` 38/38；`version` **0/38**（NSTaggedPointerString 读空 → 用真机常量 8.28.0 兜底）；token 38/38、signInfo 39/39 |
| **sig+nonce+tail 整串对拍** | **37/38 full_match，命中样本 125/125 逐字符相等（char_eq_ratio=1.0000）** |
| tail 段 | 命中样本 `tail = st[:45]` 完全一致（`00G476…Z9Ht`） |
| flag / 扩展段 | 38/38 均为 `flag=0`、无 `#e1#e2` 扩展段（v3 本机 run 未触发该分支） |
| 唯一 mismatch | **冷启动首个 V2 调用（leave[0]）**：st/post/ts 已捕获但 sig 不匹配；已穷举验证：① 与其他 37 个 enter 交叉组合均不命中；② 内置默认 token / st[:45] / post 编码变体 / version 候选 / plat/rpkg 变体 / mode 0-1 / 时间±15s 全扫均不命中 → **非配对问题，属该次调用的 hash 输入变体**（最可能是 `0x102c3c` 的 flag 分支在 hash 前追加 `&rctk_stack=…&rctk_env=…`，该分支值未捕获；或首调用历史缓存材料不同）。结论：**不影响稳态路径**（后续 37 次全部逐字符一致），登记为已知边界 |

**对拍器修复（`tools/proto_client/sctk_trace_fit.py`，已写入文件注释）**
- `SCTK_RE` 命名组用 **`tail`**（此前误写 `rest` → IndexError）；
- `version` 读不到时按真机常量 **8.28.0** 兜底（`DEFAULT_VERSION`）；
- V2 事件统计只取 `tag=enter/leave`（排除 attach hook 事件，避免 leave 列表污染）；
- sig 计算改用 **`sign_rctk.pdd_hash2(..., mode=0)`**（此前误用标准 SHA-256）；
- 配对支持「同索引优先 + 全量交叉匹配兜底」，未命中列入 `unmatched_leave_indexes`；
- 一键：`.venv/Scripts/python.exe projects/pdd/tools/proto_client/sctk_trace_fit.py --trace <jsonl>` → `artifacts/algo_telemetry/sctk_fit_report.json`。

**结论**：`sctk = f(st ③, post ①, ts ①, ver=8.28.0, nonce ①)` **纯算成立**（真机 37/38 逐字符）；
t.gif 生成器只需**复用一次采集的 st**（69 字符，设备级材料）+ 现算 post/ts/nonce。

---

**（历史）v2 hook 失败记录与 v3 修复过程**

**v2 真机结果（`risk_trace_20261021_183516.jsonl`，422 events，pid=61693，js_errors=0）**

| 观测 | 结论 |
|---|---|
| 6 点 attach 全 ok、`all_done points:6`、App 存活 | v2 装载/attach 问题已解决（v1 的 0 events 不再复现） |
| `PDDSignatureGenerator_generateSignatureV2` **43 次**调用、返回 dict 均 `count=1` | 采集点全部命中，签名路径是 cold start 常驻的 |
| **但所有 NSString 值读空**：enter 的 timestamp/version/post/st/dfp 只有 `{cls:...}`，getToken 的 token、signInfo 的 sign_info、返回 dict 的 value 全为 null | **v2 的 readStr 在真机上全部失败**（0/43 可用于对拍）→ `sctk_trace_fit.py` 判定 `inputs_unreadable` |
| 根因（对照证据） | 同一 agent 内 `-object_getClassName` + **无参 `readUtf8String()` 可用**（类名能读出来：`__NSCFString`/`__NSSingleEntryDictionaryI`…），而 **带长度参数的 `readUtf8String(n)` 一律失败**；`readByteArray(n)` 在 run⑤ 可用（NSData 字节能读）。v2 的 readStr 恰好用了带长度形式。 |

**v3 修正（`hook_sctk_inputs_v3.js`，推荐）**：
- `readStr` 改为 **无参 `p.readUtf8String()`** → `substring(0, STR_MAX)`，失败再试 `readCString()`；
- 仍失败则走 **`-[NSString dataUsingEncoding:4]` → NSData → hex** 兜底（用 `readByteArray`，已被 run⑤ 证明可用）；
- 新增第 7 点 `+[TMSignSDKInfo signInfo]` RVA `0x1a2c52c`（dfp 的真实生产者，双保险）；
- 其余与 v2 相同（ES5/QuickJS、顶部立即 ready、逐点 try/catch、80 次/点、8KB）。

本地 dry-run（Node 假 Frida，**模拟真机 quirk：readUtf8String(n) 返回 null**；全部断言通过）：

```powershell
node projects\pdd\artifacts\algo_telemetry\_dryrun_sctk_v3.cjs
# 静态检查 ES5 ok / 装载无异常 / 首条 ready-load / 7 点全 ok / all_done points=7 /
# 模拟回调：V2 入参 st+dfp+version、返回 dict.sctk、getToken、signInfo、TMSignSDKInfo、params.* 全可读
```

设备运行（**用 v3 重跑同一次预注册实验**）：

```powershell
Set-Location E:\PythonCodeObject1\ios_reverser_opus
$env:IOS_DEVICE_UDID = "CHANGE_ME_REQUIRED"
.\.venv\Scripts\python.exe projects\pdd\scripts\run_risk_trace.py --spawn --kill-first --hook projects\pdd\artifacts\algo_telemetry\hook_sctk_inputs_v3.js --seconds 150
# 产物：projects/pdd/artifacts/proto_trace/risk_trace_<ts>.jsonl
```

拿到 JSONL 后一键对拍：

```powershell
.\.venv\Scripts\python.exe projects\pdd\tools\proto_client\sctk_trace_fit.py --trace projects\pdd\artifacts\proto_trace\risk_trace_<ts>.jsonl
# 输出：V2 调用数 / 读到 sctk 数 / 命中数 / stages（full_match | sig_and_tail_prefix_match | sig_mismatch | ...）
# 报告：artifacts/algo_telemetry/sctk_fit_report.json
```

**要采的 7 个点**（一次 run 足够；全部只读参数/返回值）：

| # | 目标 | hook 方式 | 采集内容 |
|---|---|---|---|
| 1 | `-[PDDSignatureGenerator generateSignatureV2WithTimestamp:version:post:st:dfp:]` RVA `0x1ab9388` | 原生 Interceptor（objc_msgSend 入口 hook 同一 IMP） | 入参 5 个（timestamp/version/post/st/dfp，全为 NSString）+ 返回 dict（`sctk` 值） |
| 2 | `-[PDDAnalyseTokenManager getToken]` RVA `0x8da98` | 同上 | 返回 NSString（= `st` 全量，含 `$` 注解） |
| 3 | `+[TMPddId signInfo]` RVA `0x1a27a9c` | 同上 | 返回 NSString（= `dfp`；内部 dispatch_once 缓存） |
| 4 | `+[TMSignSDKInfo signInfo]` RVA `0x1a2c52c` | 同上 | 返回 NSString（= `dfp` 真实生产者，v3 新增双保险） |
| 5 | `-[AMAnsSignatureParams body]` / `.time` / `.appVersion` RVA `0x8dad8/0x8dac0/0x8dac8` | 同上 | 返回对象（body 可能是 NSData/NSString；time 为数值/字符串） |

**dfp 的静态构成（`+[TMSignSDKInfo signInfo]` 0x1a2c52c，900B；证据：静态反汇编 `probe_tmsignsdk_signinfo.json`）**

```
dfp = base64( dataWithBytes:length: )        # 组装后一次 base64，不是 JSON
输入字段（全部来自 TM SDK 的运行时状态）：
  [TMJailbreakInfo jailbreakStatus]      # 越狱状态（NSString，与 "1" 比较）
  [TMJailbreakInfo jailPlugin]           # 越狱插件清单（取 length）
  [TMJailbreakInfo eraseDevicePlugins]   # 抹机插件残留（取 length）
  [TMRockInfo injectCheck]               # 注入检测结果
```

→ **dfp 属 ② 设备态**：由「越狱/插件/注入」四个运行时状态打包后 base64。
对**合成画像**可按"干净设备"默认值生成（未越狱/无插件/无残留/无注入），但**精确字节布局需一次真值
（hook 采到的 dfp）才能对齐**；其余字段（st 之外的 form 字段）见 §2.6。

**预注册判据**：用采集到的 `(st, dfp, post, ver, ts, nonce)` 调
`telemetry_pure.sctk_generate(st=…, post=…, ver=…, ts=…, nonce=…, flag='0')`，
若输出与同请求真机 sctk **逐字符相等** → sctk 纯算确认（`st`/`dfp` 作为画像输入）；
若不等，按首差位置定位（sig 段 / tail 段 / `$` 注解段 / `#` 扩展段），再决定是补 `post` 语义还是冻结。
未跑 hook 之前，t.gif 的 sctk 仍按 **②③ 未验证** 处理，不外推。

### 2.6 设备态字段画像化方案（② 字段）

| 字段（t.gif form） | 来源（静态/实测） | 生成策略 |
|---|---|---|
| `internal_version` | `+[PDDUserTraceParams getParams]` 0x21454（`device_launch_time` 派生） | 画像给 13 位 ms（安装/启动时间基） |
| `install_time_tmp`、`file_time1/2/3` | 同上（`NSFileCreationDate`/`stat`） | 画像给时间戳（秒/纳秒小数） |
| `memory_size`、`disk_size` | 同上（`NSFileSystemSize`/`statfs`） | 画像常量（如 3144810496 / 127968497664） |
| `kern_version` | 同上（uname） | 画像常量（如 `19H422`，与系统版本绑定） |
| `local_ipv6` | 同上（getifaddrs） | 画像给出 JSON 形态 `{"en0":[...]}`（可合成私有 v6） |
| `model`、`os_version`、`platform` | `PDDUserTraceParams`/系统 | 画像给（iPhone9,4 / 15.8.8 / iOS） |
| `local_ip`、`local_port` | 网络栈/statfs | 画像/随机（198.18.x.x / 高端口） |
| `pdd_id`/`install_token`/`uuid`/`idfv`/`vender_id` | 设备/账号（Keychain/IDFV） | 画像给（`new_identity_profile()`） |

> 这些字段均为 **② 设备/安装态**，可"从合成画像生成"但**不能从模板反推真实设备**；实现里默认取模板值，
> 画像有值则替换（`tgif_generate` 的 `TG_DEVICE_FIELDS`）。

**sctk 输入的字段级分类（v3 真机定稿：sctk 已可纯算，仅 st 复用 ③）**

| sctk 输入 | 分类 | 说明 / 画像方案 | 状态 |
|---|---|---|---|
| `st` | **③ 设备级可复用 token** | `-[PDDAnalyseTokenManager getToken]` 返回值；**v3 实取 69 字符**：`00G476ZEekDUqe1g_YkX40_Gm8spX0vtL1H65Z0VnZ9Ht`（st[:45]，sctk tail）+ `DAgJb3mVGDLDqu2nYd-dkMkd`（st[45:]，rctk_token）。**不可由画像推导，但可像 install_token 一样采集一次、按设备复用** | ✅ 已取证（复用） |
| `post` | **① 纯算** | `-[AMAnsSignatureParams body]` = **t.gif 事件 form 去掉 sctk 字段后的串**（v3 与事件 form 精确对齐） | ✅ 38/38 可读 |
| `version` | **① 常量** | appVersion = `8.28.0`（hook 侧读不到 NSTaggedPointerString，按真机常量兜底） | ✅ 常量 |
| `ts` | **① 现算** | V2 timestamp（13 位毫秒 epoch 字符串，= 事件 time） | ✅ 38/38 可读 |
| `nonce` | **① 随机** | 32 hex（UUID 去横线），每次随机；可从输出反解 | ✅ 已实证 |
| `dfp` | **② 设备态，但非 sctk 输入** | `+[TMSignSDKInfo signInfo]` = base64( jailbreakStatus + jailPlugin + eraseDevicePlugins + injectCheck )（v3 实取 `3sx9KrmzAeE=`）；**不参与 sig 计算**，只在旧抓包可选 `#e2` 扩展段出现 | ✅ 已取证，非必需 |
| `flag` / `$k=v` 注解 / `#e1#e2` | **③ 配置/上报层** | v3 本机 run：flag 恒 `0`、无扩展段；旧抓包注解 416/480（单条 `$k=v`，key: log_id/page_type/czx/op/…），扩展段 44/480（e2=dfp）。不参与 sig 公式 | ③ 选择规则未取证（不阻塞 sctk 生成；form 层可按模板 replay） |

> **结论（v3 定稿）**：sctk 公式只依赖 `st`（③ 复用）、`post`（①）、`ver`（① 常量）、`ts`（①）、`nonce`（①）；
> **dfp 不需要作为 sctk 输入**（v3 38/38 sctk 的 sig 均不含 dfp 材料，且无扩展段）。
> 因此 t.gif 可升级为「**纯算 sctk + 纯生成 body**」：st 复用一次采集值，其余全现算。
> **task-13**：`tgif_generate` 已清除全部模板 replay（125 字段名逐一归类，模板只取块结构，值由
> profile/config/时间/rng 重算；`sctk` 逐事件用显式 `st` 现算），逐字段表见 `docs/ALGO_TELEMETRY_PURE_AUDIT.md` §2。

### 2.7 `tk-ext`

真机值：`_ch=0&raw_host=th-b.pinduoduo.com`。
静态：`-[AMAnsDomainUploader uploadEventModelsListData:completion:]` 0x4b3b74 写 `tk-ext`（格式 `_ch=%ld`，
`_ch` 来自 `AMAnsConfigManager` 渠道号 ③）；`-[PDDAnalyseRequestRewriter willSendRequest:extraInfo:]` 0x767824
追加 `&raw_host=<host>`。
实现：`telemetry_pure.tk_ext_generate(ch=0, raw_host=...)`。

---

## 3. APM pmm（① 纯算）

### 3.1 实测结构

`POST apm-a.pinduoduo.com/api/pmm/defined`、`/api/pmm/front_err`：
HTTP 层 `content-encoding: gzip`、`content-type: application/octet-stream`；**gunzip 后是纯 protobuf wire**
（例如 10723B / 32927B；gzip 后 3288B / 7621B）。真机样本由 `artifacts/flows_*.json` 的 `req_body._b64`
（已解压 protobuf）+ `artifacts/proto_templates/templates_20261021_171507.json` 提供；去重合并 **58 组**。

顶层字段（`pmm_proto.py explore` 可完整打印，全部样本一致）：

| 字段号 | wire | 语义（实测/推断） |
|---|---|---|
| 1 | varint | 上报间隔/配置（82800） |
| 2 | varint | 上报时间戳 ms |
| 3/4 | varint | 区间/序号类数值 |
| 5 | string | `pinduoduo`（app 名） |
| 6 | string | `5`（版本标） |
| **7** | repeated map<string,string> | **设备/账号属性**：`pid` `uid` `did` `osV` `p` `d` `m` `channel` `internalNo` `reportStrategy` `releaseOsVersion`（map entry = {1:key,2:value}） |
| **8** | repeated message | **APM 事件列表**：每个事件 `#1=4`(type) `#2=400`(指标基) `#3="90300"` `#4=ts_ms` `#5=map(页面/业务属性: custom_*、ab_tag、network、errorMsg…)` `#6=map(请求上下文: page_url/resource_url/logId/internal_no/biz_svr_timestamp/request_method/isForeground/is_vpn…)` `#7=map(key→嵌套消息, 如 biz_svr_timestamp)` `#9=varint` |
| 9 | varint | 结束/计数 |

### 3.2 自实现 wire 编解码（`pmm_proto.py`，无 protobuf 依赖）

- 读取：varint / fixed64 / length-delimited / fixed32（不支持 group，PDD 样本未出现）；
- 递归：length-delimited payload 启发式判定 `string / bytes / message / map_entry`（map entry = `{1:string, 2:any}`）；
- **无损**：树节点保留 `map` 为 `[[key, value_node], ...]`（保留顺序/重复键/缺失 value）；
- 编码：由树重新编码，**长度/varint 全部重算**；
- 工具：`parse_tree / encode_tree / flatten / replace_values / PmmSchema / pmm_generate`；
- CLI：`pmm_proto.py samples|explore --index N|schema|verify`。

### 3.3 验证

- `pmm_proto.py verify`：**11/11**（templates 内 11 组）decode→re-encode 逐字节相等；
- `scripts/verify_telemetry_pure.py`：合并 flows 去重后 **58/58 逐字节相等**（含 3148B/3867B/4311B/7785B/10723B/10796B/13019B/14510B/14845B/32927B 等全尺寸）；
- 结构统计：17 条 schema 路径、`#7` 11 个 map 键、事件字段 18–172（单事件）。

### 3.4 生成器（新画像）

```python
import telemetry_pure as T
prof = T.new_identity_profile()
raw  = T.pmm_generate_new(prof)                 # 以真机样本为骨架：替换 pid/did/uid/m/internalNo/releaseOsVersion
                                                # + 事件内 custom_m/internal_no + #2/#8.#4 时间戳
wire = T.apple_gzip(raw)                        # HTTP 层 gzip（mtime=0/OS=Darwin）
# headers: content-type=application/octet-stream, content-encoding=gzip, content-length=len(wire)
# rctk-sign 由 transport-client 的 sign_rctk.py 对 wire gzip bytes 现算（已结案，接入点见 §5）
```

- 生成后自检：`parse_tree(raw)` → `encode_tree` 逐字节一致；身份/设备字段已替换（`7[pid]/7[did]/7[m]/7[internalNo]`）；
- 长度可变（3183B vs 3148B 模板）→ 合法 wire，服务端是否消费属线上问题（未验证，不冒充）。

---

## 4. 验证汇总（一次跑完）

```powershell
Set-Location E:\PythonCodeObject1\ios_reverser_opus
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe projects\pdd\scripts\verify_telemetry_pure.py
```

实测输出（2026-10-21）：

```text
[1] APM pmm protobuf: 58/58 组 decode→re-encode 逐字节相等
    顶层字段: 11 个 #7 map 键 / schema 路径 17 条 / 事件字段数 {'min':18,'max':172,'n':602}
[2] te.gif form: 55/55 解密, 55/55 form 重建逐字节, 55/55 重加密整串逐字节相等
    字段: 29 列 × 固定顺序（1 种不同顺序）
[3] t.gif: 21/21 body 事件块重建逐字节, 480/480 事件块 sctk 结构可解析
    每 body 事件数 [1,22,23,37,38] / 事件模板 48 种
    sctk base45=480/480 同值 / 注解 416/480 / #extras 44/480
PASS  report -> artifacts/algo_telemetry/verify_report.json
```

产物（`projects/pdd/artifacts/algo_telemetry/`）：
`verify_report.json`、`pmm_schema.json`、`te_schema.json`、`tgif_schema.json`、`sctk_taxonomy.json`、
`demo_pmm.json`、`demo_te.json`、`demo_tgif.form`、`demo_sctk.json`，
以及静态探针 `probe_*.json`（`probe_signature_callers`/`probe_sctk_sub`/`probe_sctk_hash`/`probe_token_signinfo`/`probe_telemetry_fn`）。

---

## 5. 接入点（`run_homepage_e2e.py` 由 transport-client 接入）

> **状态（2026-10-21 晚）**：`run_homepage_e2e.py` 的 `--telemetry` 接入**由 transport-client 负责并已完成对接**
> （本任务不修改该文件）；本节只描述"生成器怎么接"，供其复核/继续扩展。三类埋点都是
> "先算 body(raw) → 再交 TLS 栈发送"；不要改签名/headers 逻辑，只替换 body builder。

| 埋点 | 接入方式（建议） | 依赖 |
|---|---|---|
| te.gif | builder 用 `telemetry_pure.te_generate(profile, template)` + `risk_te.encrypt_events(form, iv)`；headers 用返回值 `nonce/sver/t-len` | 模板从 `proto_templates/templates_20261021_171507.json` 的 te.gif 样本解出明文后缓存 |
| t.gif | builder 用 `telemetry_pure.tgif_generate(profile, template)`（按事件块生成）；headers 用 `tk_ext_generate(_ch, raw_host)`；`sctk` 需 profile 带 `st`（hook 采到后）或 replay | 同上；`st/dfp` 未取证 → replay 模式 |
| pmm | builder 用 `telemetry_pure.pmm_generate_new(profile)` + `apple_gzip()`；headers `content-type/octet-stream`、`content-encoding: gzip`；**rctk/rctk-sign** 用 `sign_rctk.py`（post=wire gzip bytes）现算 | `pmm_proto.py` + `sign_rctk.py`（已存在） |
| 通用 | 三类生成器均可独立 import（`from telemetry_pure import te_generate, tgif_generate, pmm_generate_new, apple_gzip`），无设备/无网络依赖 | — |
| **接口变化（task-13）** | `te_generate(..., st=必需)`、`tgif_generate(..., st=必需)`（协议 token 显式参数；禁 replay）；`pmm_generate_new(profile, sample_index=6, now_ms=None, config=None, rng=None)` 签名不变但样本只取结构。`telemetry.py` 结构不改，只需透传 `st` 并补齐 profile 必需键；详见 `docs/ALGO_TELEMETRY_PURE_AUDIT.md` §5 | — |

---

## 6. 未解项 / 止损

1. **t.gif sctk：已定稿 ①**（v3 trace 37/38 full_match、125/125 逐字符；`st` ③ 复用 69 字符，`post/ts/ver/nonce` ① 现算，dfp 非输入）。
   **遗留**：① 冷启动首个 V2 调用（1/38）sig 不匹配 —— 已穷举输入/交叉组合排除配对问题，最可能是 flag 分支在 hash 前追加
   `&rctk_stack=…&rctk_env=…`（值未捕获）或首调用历史材料；不影响稳态路径；② `$k=v` 注解选择规则属 ③ 配置（下述第 2 条），
   t.gif form 可按模板 replay 该段。
2. **sctk `$k=v` 注解选择规则（416/480）**：key 集合已统计；选择来源（配置 ③ / 上报层逻辑）未取证，
   需与 §2.5 的同一次 hook 一起看 `st` 全量（注解位于 tail 之后，可能直接来自 `st`）。
3. **`#e1#e2` 扩展段（44/480）**：`e1`/`e2` 常量已提取，触发条件未取证（`0x102c3c` 内部随机/时间门控）。
4. **pmm 字段语义命名（推断）**：`#1/#3/#4/#9` 与事件 `#5/#6` 的 `custom_*` 只按取值形态推断，未做「改动→服务端行为」验证。
5. **服务端消费未验证**：三类都是"客户端生成+字节级验证"；服务端是否接受/入库/计分属线上单变量，未测（不冒充）。

---

## 7. 文件与 RVA 附录

| 文件/RVA | 说明 |
|---|---|
| `tools/proto_client/pmm_proto.py` | 自实现 protobuf wire 解析/编码 + schema + 新画像生成（无第三方依赖） |
| `tools/proto_client/telemetry_pure.py` | te.gif / t.gif / pmm 生成器 + sctk 解析/生成 + schema 导出 |
| `tools/proto_client/sctk_trace_fit.py` | **sctk 预注册对拍器（已修复 tail 组名 + ver 兜底 + hook 事件过滤 + 定制 hash）**：读 hook JSONL → `sctk_signature(st,post,ver,ts,nonce)` → 逐字符/分段对拍 → `artifacts/algo_telemetry/sctk_fit_report.json`（v3：37/38 full_match、125/125） |
| `scripts/verify_telemetry_pure.py` | 统一判官（58/58、55/55、21/21、480/480） |
| `artifacts/algo_telemetry/hook_sctk_inputs_v3.js` | **t.gif sctk 输入取证 hook（v3，推荐）**：7 点、ES5/QuickJS、无参 `readUtf8String()` 修复 + `dataUsingEncoding:` 兜底 + 直挂 `TMSignSDKInfo` |
| `artifacts/algo_telemetry/_dryrun_sctk_v3.cjs` | v3 hook 的 Node 假 Frida dry-run（**模拟真机 `readUtf8String(n)` 失败 quirk**；装载/7 点/回调读值全通过） |
| `artifacts/algo_telemetry/hook_sctk_inputs_v2.js` | v2 hook（真机 422 events/6 点 ok，但 NSString 值读空 → 已被 v3 取代，留档） |
| `artifacts/algo_telemetry/_dryrun_sctk_v2.cjs` | v2 hook dry-run（留档） |
| `artifacts/algo_telemetry/hook_sctk_inputs.js` | v1 hook（真机装载期 0 events，**已废弃**，留档） |
| `artifacts/algo_telemetry/probe_tmsignsdk_signinfo.json` / `probe_signinfo_block.json` | dfp 静态证据：`TMPddId signInfo` → block → `+[TMSignSDKInfo signInfo]`（TMJailbreakInfo/TMRockInfo → base64） |
| `artifacts/algo_telemetry/sctk_fit_report.json` | sctk 对拍报告（当前 v2 trace：`inputs_unreadable`，0/43） |
| `artifacts/algo_telemetry/**` | 验证报告 / schema / demo / 静态探针（其余文件） |
| RVA `0x7662c0` / `0x1ab9388` / `0x102b94` / `0x102c3c` / `0x102a38` / `0x8da98` / `0x1a27a9c` / `0x1a2c52c` | t.gif sctk 生成链（§2.3） |
| RVA `0x21454` | `+[PDDUserTraceParams getParams]`（设备态字段来源，§2.6） |
| RVA `0x4b3b74` / `0x767824` | `tk-ext` 写入/追加（§2.7） |
| RVA `0x430e4` / `0x4b3b74` / `0x7668a4` / `0x1f89090` | te.gif 链路（详见 `docs/ALGO_RISK.md` §1） |
