# PDD 传输层/HTTP2 对齐档案（OpenSSL 1.1.1zg 自建栈）

> 目标：为「PDD 首页推荐接口纯协议客户端」提供**不依赖真机/浏览器**的传输层与网络层
> 对齐方案，并给出可运行 scaffold。
>
> 证据来源：`projects/pdd/capture/pdd_ssl_20261021_1628*.jsonl`（**唯一含原始 ClientHello
> 字节**的抓包）、`capture/pdd_full_20261021_171507.jsonl`（清缓存冷启动 240s，核心 h2
> 明文证据）、`capture/pdd_full_20261021_165530.jsonl`（跨抓包交叉验证）、
> `artifacts/chain/transcript_20261021_171507.json`（连接/请求成对 + 头序）。
> 产出脚本：`scripts/extract_clienthello.py`、`tools/proto_client/extract_h2_profile.py`。
>
> 证据分级：**[实测]** 抓包字节直接观测；**[派生]** 由实测字节按结构规则得到并与长度
> 观测交叉验证；**[实测·活体]** 本机对 api.pinduoduo.com 的真实 TLS/h2 观测；
> **[未验证]** 明确留白。

---

## 0. 结论摘要（TL;DR）

| 项 | 结论 | 强度 |
|---|---|---|
| TLS 栈 | 核心 API 走 App 内静态链接 **OpenSSL 1.1.1zg** 自建栈（`pddOssl`）；ALPN 客户端提供 `http/1.1,h2`，实测协商 **h2** | [实测] |
| ClientHello 记录层 | record type `0x16`、**record version `0x0301`**、handshake legacy version `0x0303`（TLS1.2）+ `supported_versions=[1.3,1.2,1.1,1.0]` | [实测] |
| cipher suites | **24 个，顺序固定**（TLS1.3 三件套在最前：`1302/1303/1301`，末尾 `00ff` SCSV）；等价 OpenSSL 默认列表去掉 DHE 套件 | [实测] |
| 扩展 | **11 个基础扩展固定顺序**：`0x0000 → 0x000b → 0x000a → 0x0023 → 0x0010 → 0x0016 → 0x0017 → 0x000d → 0x002b → 0x002d → 0x0033`；**无 GREASE** | [实测] |
| 会话恢复 | 另有**带 `pre_shared_key(0x0029)` 的 TLS1.3 resumption 变体**（ticket 256B、`ticket_age` 4B、binder 48B=SHA384）；服务端**接受恢复**（ServerHello 回 `0x0029 selected_identity=0`，本机重放实测） | [实测] |
| 指纹 | base JA3 `771,4866-…-255,0-11-10-35-16-22-23-13-43-45-51,29-23-30-25-24,0-1-2` = **`e00c56448194361fd428783c02c4a0a4`**；JA4 **`t13d2411h1_df98b6d6dfe4_13d38146474a`**；resumption 变体 JA3 `094c193a5b57a0c590075729a38be116` / JA4 `t13d2412h1_df98b6d6dfe4_9f7275f58be6` | [实测] |
| h2 客户端 SETTINGS | payload `000300000064000200000000000400200000`：`MAX_CONCURRENT_STREAMS=100`、`ENABLE_PUSH=0`、`INITIAL_WINDOW_SIZE=2097152`（**条目顺序敏感**） | [实测] |
| h2 连接窗口 | 客户端连接级 `WINDOW_UPDATE` increment `0x9f0001=10420225`（+65535 → 10MB），**无 per-stream WINDOW_UPDATE** | [实测] |
| h2 帧习惯 | 无 PRIORITY、无 PING；GET 用 `HEADERS|END_STREAM|END_HEADERS(0x05)`；POST 空 body 也是 0x05，有 body 则 `HEADERS(0x04)+DATA(END_STREAM)`；请求结束后客户端主动发 **GOAWAY(last_stream_id=0, error_code=0)** 再关连接 | [实测] |
| 伪头顺序 | pddOssl：`:method → :scheme → :authority → :path`（41/41）；系统栈 libboringssl：`:method → :scheme → :path → :authority`（25/25） | [实测] |
| 头序验证 | 原始 h2 帧 hpack 解码 vs transcript 头序 **66/66 完全一致**；第二份抓包 **56/56** | [实测] |
| 首选实现方案 | **Go `utls` + `x/net/http2`(Framer+hpack) 手工帧**（精确、可维护）；本机无 Go → 本轮用 **Python 自实现 TLS1.3** 完成同等对齐并实测打通 | [实测·活体] |
| 真机对齐实测 | 本机发给 `api.pinduoduo.com` 的 ClientHello **JA3/JA4 与真机完全一致**；TLS1.3/AES-256-GCM-SHA384/ALPN=h2、服务端 Finished 密码学校验通过 → HTTP **403** `{"error_code":40003}`（业务/风控层，预期） | [实测·活体] |
| 合成 profile 实测 | 用「模板替换 SNI」合成的 `img-4.pddpic.com` profile 对齐握手成功 → **HTTP 200**（PNG 1288B，23 响应头），证明合成 profile 结构正确 | [实测·活体] |
| 与标准 requests/curl 差异 | requests(OpenSSL) / curl 默认 **JA3、扩展顺序、ALPN 顺序、h2 SETTINGS、伪头顺序全部不同**，会被指纹层直接区分 | [对照] |

**一句话**：传输层要做到「真机 OpenSSL 1.1.1zg 的 ClientHello 逐字节同构（3 个随机区段
除外）+ 真机 h2 帧级 SETTINGS/头序」，本任务已用 Python 自实现 TLS1.3 实测打通；生产建议
用 Go utls + 手工 h2 帧，profile 从本档案直接生成。

---

## 1. 证据来源与边界（先读）

### 1.1 抓包事实（重要纠正）

任务书假设「`tlshello` 事件含原始 ClientHello 前 1024B（`_b64`）」，但**最新 full 抓包
不是这样**：

| 抓包 | tlshello 内容 | 能否取到 ClientHello 字节 |
|---|---|---|
| `pdd_ssl_20261021_162806.jsonl` / `162823.jsonl` | `{"tag":"tlshello","fd":..,"sni":..,"recLen":627,"total":632,"_b64":"<完整 record base64>"}` | ✅ **唯一来源**：App OpenSSL 写出的完整 TLS record（fd 级 rawtls 抓包） |
| `pdd_full_20261021_163606/164009/164945/165530/171507.jsonl` | `{"tag":"tlshello","ssl":"..","sni":"..","alpn":"http/1.1,h2","len":308,...}` | ❌ 只有元数据；`len` = TLS record length 字段 = `4 + ClientHello body` |
| `capture/pdd_ssl_20261021_162239/162328` | 早期探针，无有效 tlshello | ❌ |

因此本档案的**字节级** ClientHello 来自 16:28–16:32 的两份 `pdd_ssl` 抓包（17 条原始
record：api/meta/m.pinduoduo.net/img-2/ccdn-2 五个 SNI）；`pdd_full` 抓包只用来
**做长度交叉验证**（`record_length` 必须出现在同 SNI 的 `tlshello.len` 观测集合里）。
`scripts/extract_clienthello.py` 已在 17 条 raw record 上做**逐字节重建对拍 17/17 通过**。

### 1.2 变体归类：base 与 resumption

同一 SNI 出现两种 ClientHello 形态，差值为 `4 + len(pre_shared_key data)`：

* **resumption**（直接抓到字节）：带 `pre_shared_key(0x0029)` 的 TLS1.3 会话恢复尝试
  （App 持久化了 session ticket）。例：api.pinduoduo.com record_length=**627**、
  meta=**628**、ccdn-2=**579**。
* **base**（无 ticket）：真机清缓存冷启动后的形态（`pdd_full_20261021_165530/171507`
  观测到 api=**308**、meta=**309**、m.pinduoduo.net=**306**、ccdn-2=**308**）。
  对只抓到 resumption 字节的 SNI（api/meta/ccdn-2），base 变体由**删除 0x0029 扩展 + 修正
  3 个长度字段**派生——其余字节完全不变；这由「OpenSSL 无 ticket 时不发该扩展」+
  「同 SNI 的 tlshello.len 恰为 627−319=308」双向交叉验证。

| 变体 | 何时出现 | 我们是否有字节 | JA3 | JA4 |
|---|---|---|---|---|
| base | 清缓存冷启动（本轮主场景） | api/meta/ccdn-2 为 [派生]；m.net/img-2 为 [实测] | `e00c56448194361fd428783c02c4a0a4` | `t13d2411h1_df98b6d6dfe4_13d38146474a` |
| resumption | 有 ticket 缓存时 | 3 个 SNI [实测]（api/meta/ccdn-2） | `094c193a5b57a0c590075729a38be116` | `t13d2412h1_df98b6d6dfe4_9f7275f58be6` |

**服务端接受恢复的活体证据**：把抓到的 resumption ClientHello 原字节重放到
api.pinduoduo.com，ServerHello 带扩展 `0x0029 len=2 data=0000`（`selected_identity=0`）→
服务端确实完成了 PSK 恢复（该 ticket 当时仍有效）。这同时说明 **PSK 变体也是服务端允许的
合法形态**。

### 1.3 证据强度分级

| 证据 | 类型 | 说明 |
|---|---|---|
| 17 条 raw ClientHello 字节 / 扩展内容 / cipher 顺序 | [实测] | 抓包落盘原字节，可复核 sha256 |
| base 变体确定性字节 | [派生] | 删除 PSK 扩展+长度重算；长度与另一抓包 `tlshello.len` 交叉一致 |
| 其余 8 个 SNI 的 base profile | [合成] | 用模板 profile 仅替换 SNI；`record_len = 291 + len(host)` 与元数据观测全部一致；未直接抓字节 |
| 服务端 SETTINGS/响应头 | [实测] | 明文 h2 帧 |
| 本机活体 TLS/h2 结果 | [实测·活体] | 单次 GET，见 §5.3 |
| HRR/0-RTT/OCSP/ECH、h2 头序是否强制 | [未验证] | 见 §7 |

### 1.4 产物与脚本

```
scripts/extract_clienthello.py                  # 提取/解析/重建/落盘/JA3/JA4 + 自测
artifacts/transport/clienthello_<sni>.bin       # base 形态完整 TLS record（13 个 SNI）
artifacts/transport/clienthello_<sni>__resumption.bin   # PSK 形态（3 个 SNI，捕获）
artifacts/transport/clienthello_parsed.json     # 全部解析结果 + profiles + 指纹 + 交叉验证
tools/proto_client/extract_h2_profile.py        # h2 帧/头序提取
artifacts/transport/h2_profile.json             # h2 帧级档案（171507）
artifacts/transport/h2_profile_summary.txt
artifacts/transport/h2_crosscheck_165530/       # 第二份抓包交叉验证
```

---

## 2. ClientHello 精确档案

以下数值来自 `clienthello_parsed.json`（base 变体；`[实测]` 部分与抓包字节一一对应）。

### 2.1 记录层与顶层字段

| 字段 | 值 | 备注 |
|---|---|---|
| TLS record type | `0x16` (handshake) | |
| **TLS record version** | **`0x0301` (TLS1.0)** | OpenSSL 兼容写法；与 handshake 层 legacy 版本不同 |
| record length | `4 + ClientHello body`（api base = 308 → 完整 record 313B） | |
| handshake type | `0x01` (ClientHello) | |
| **legacy_version** | **`0x0303` (TLS1.2)** | 真实版本由 `supported_versions` 表达 |
| client random | 32B 随机 | 每连接随机，不属指纹 |
| legacy_session_id | **32B 随机**（TLS1.3 兼容用，非恢复） | 每连接随机 |
| cipher suites 数量 | 24 | 见 2.2 |
| compression methods | `00`（仅 null） | |

### 2.2 cipher suites（顺序固定，24 个）

```
1  0x1302 TLS_AES_256_GCM_SHA384            13 0xc027 TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA256
2  0x1303 TLS_CHACHA20_POLY1305_SHA256      14 0xc00a TLS_ECDHE_ECDSA_WITH_AES_256_CBC_SHA
3  0x1301 TLS_AES_128_GCM_SHA256            15 0xc014 TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA
4  0xc02c ECDHE-ECDSA-AES256-GCM-SHA384     16 0xc009 TLS_ECDHE_ECDSA_WITH_AES_128_CBC_SHA
5  0xc030 ECDHE-RSA-AES256-GCM-SHA384       17 0xc013 TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA
6  0xcca9 ECDHE-ECDSA-CHACHA20-POLY1305     18 0x009d TLS_RSA_WITH_AES_256_GCM_SHA384
7  0xcca8 ECDHE-RSA-CHACHA20-POLY1305       19 0x009c TLS_RSA_WITH_AES_128_GCM_SHA256
8  0xc02b ECDHE-ECDSA-AES128-GCM-SHA256     20 0x003d TLS_RSA_WITH_AES_256_CBC_SHA256
9  0xc02f ECDHE-RSA-AES128-GCM-SHA256       21 0x003c TLS_RSA_WITH_AES_128_CBC_SHA256
10 0xc024 ECDHE-ECDSA-AES256-SHA384         22 0x0035 TLS_RSA_WITH_AES_256_CBC_SHA
11 0xc028 ECDHE-RSA-AES256-SHA384           23 0x002f TLS_RSA_WITH_AES_128_CBC_SHA
12 0xc023 ECDHE-ECDSA-AES128-SHA256         24 0x00ff TLS_EMPTY_RENEGOTIATION_INFO_SCSV
```

特征：**TLS1.3 套件不是按编号排（1302/1303/1301，AES-256 优先）**；无 DHE 套件；无
CBC-SHA1 之后的 3DES；末尾 SCSV。等价于「OpenSSL 1.1.1 默认顺序去掉 DHE 家族」且
TLS1.3 三件套按 256/ChaCha/128 排列（OpenSSL 1.1.1 默认即如此）。

### 2.3 extensions（11 个，顺序固定）

| # | type | 名称 | 内容（hex / 解码） | 说明 |
|---|---|---|---|---|
| 1 | `0x0000` | server_name | `0014 00 00 11` + `api.pinduoduo.com` | SNI，仅 host_name 类型 0 |
| 2 | `0x000b` | ec_point_formats | `03 00 01 02` → **[0,1,2]** | ⚠️ 非 OpenSSL 默认（默认为 `[0]`），含压缩点格式，**强自定义指纹** |
| 3 | `0x000a` | supported_groups | `000a 001d 0017 001e 0019 0018` → **[x25519, secp256r1, x448, secp521r1, secp384r1]** | 注意 P-521 在 P-384 前 |
| 4 | `0x0023` | session_ticket | 空（len=0） | ticket 在 TLS1.3 走 PSK 扩展 |
| 5 | `0x0010` | ALPN | `000c 08 http/1.1 02 h2` → **["http/1.1","h2"]** | 顺序：http/1.1 在前 |
| 6 | `0x0016` | encrypt_then_mac | 空 | TLS1.2 遗留，仍发送 |
| 7 | `0x0017` | extended_master_secret | 空 | TLS1.2 遗留，仍发送 |
| 8 | `0x000d` | signature_algorithms | 36B / 18 项，顺序见下 | |
| 9 | `0x002b` | supported_versions | `08 0304 0303 0302 0301` → **[TLS1.3,1.2,1.1,1.0]** | |
| 10 | `0x002d` | psk_key_exchange_modes | `01 01` → **[psk_dhe_ke]** | 无 PSK 的 base 变体也发送 |
| 11 | `0x0033` | key_share | `0024 001d 0020 <32B x25519 pub>` | 单 group x25519 |
| 12（仅 resumption） | `0x0029` | pre_shared_key | 见 2.4 | **必须是最后一个扩展** |

signature_algorithms 顺序（18 项）：

```
ecdsa_secp256r1_sha256, ecdsa_secp384r1_sha384, ecdsa_secp521r1_sha512,
ed25519, ed448, rsa_pss_pss_sha256, rsa_pss_pss_sha384, rsa_pss_pss_sha512,
rsa_pss_rsae_sha256, rsa_pss_rsae_sha384, rsa_pss_rsae_sha512,
rsa_pkcs1_sha256, rsa_pkcs1_sha384, rsa_pkcs1_sha512,
ecdsa_sha224, ecdsa_sha1, rsa_pkcs1_sha224, rsa_pkcs1_sha1
```

⚠️ 该顺序与 stock OpenSSL 1.1.1 不同：**`rsa_pss_pss_*`(0x0809-0x080b) 在
`rsa_pss_rsae_*`(0x0804-0x0806) 之前**，且保留 SHA-224 项——又一处自定义指纹。

### 2.4 resumption 变体的 pre_shared_key 扩展

| 字段 | 值 | 说明 |
|---|---|---|
| identities 总长 | `0x0106 = 262` | 1 个 identity |
| identity 长度 | `0x0100 = 256` | 256B session ticket（服务端签发） |
| obfuscated_ticket_age | 4B（抓包样本 `0x7fa2877c` 等，随 ticket 时间变化） | ms 级 age |
| binders 总长 | `0x0031 = 49` | 1 个 binder |
| binder 长度 | **48B** | 与首选套件 SHA384 一致（TLS_AES_256_GCM_SHA384） |

完整 resumption record：api 627 + 5 = 632B；扩展总长 502（base 183 + 4 + 315）。

### 2.5 GREASE / 会话特性清单（全部为「无」）

| 特性 | 观测 | 结论 |
|---|---|---|
| GREASE（cipher/ext/group/sigalg/version） | 无 `0x?a?a` 值 | **完全不用 GREASE** |
| status_request / OCSP stapling | 无 `0x0005` | 客户端不请求 OCSP |
| early_data / 0-RTT | 无 `0x002a` | **无 0-RTT** |
| ECH (`0xfe0d`) / ALPS (`0x4469`) | 无 | 无 ECH |
| padding (`0x0015`) | 无 | 无填充 |
| supported_groups 里的 FFDHE | 无 | 只有 ECDHE（x25519/x448/P-256/P-384/P-521） |
| renegotiation_info | 无（用 `00ff` SCSV 代替） | 标准 OpenSSL 行为 |

### 2.6 指纹汇总

| 形态 | JA3 字符串 | JA3 md5 | JA3N md5 | JA4 |
|---|---|---|---|---|
| base | `771,4866-4867-4865-49196-49200-52393-52392-49195-49199-49188-49192-49187-49191-49162-49172-49161-49171-157-156-61-60-53-47-255,0-11-10-35-16-22-23-13-43-45-51,29-23-30-25-24,0-1-2` | `e00c56448194361fd428783c02c4a0a4` | `e4eb4d4bb5c26e9420bd938dc57e8e9c` | `t13d2411h1_df98b6d6dfe4_13d38146474a` |
| resumption | 同上 + 扩展 `-41` | `094c193a5b57a0c590075729a38be116` | — | `t13d2412h1_df98b6d6dfe4_9f7275f58be6` |

JA4_a=`t13d2411h1` 中 `h1` 来自**首个 ALPN "http/1.1" 的首/尾字符**（真机 ALPN 顺序
http/1.1 → h2）；`11`=扩展数（base），resumption 为 `12`。JA4_b/c 完全由 cipher/扩展
排序哈希得到（见 `clienthello.py: ja4()`）。

### 2.7 各 SNI profile（13 个）

| SNI | base record_len | 来源 | resumption record_len |
|---|---|---|---|
| api.pinduoduo.com | 308 | [派生] | 627 [实测] |
| meta.pinduoduo.com | 309 | [派生] | 628 [实测] |
| m.pinduoduo.net | 306 | [实测] | — |
| img-2.pddpic.com | 307 | [实测] | — |
| ccdn-2.pddpic.com | 308 | [派生] | 579 [实测] |
| ccdn-1 / img-1 / img-4 | 308 / 307 / 307 | [合成] | — |
| commimg-1 / commimg-2 | 311 / 311 | [合成] | — |
| funimg-1 / funimg-2 | 310 / 310 | [合成] | — |
| promotion-1 | 313 | [合成] | — |

规律：`base record_length = 291 + len(SNI host)`（=125 + ext_total，ext_total=166+len(host)），
全部与 `pdd_full` 抓包 `tlshello.len` 观测一致。合成 profile 的字节由模板 profile 仅替换
SNI 得到（`--no-synthetic` 可关闭）。

---

## 3. HTTP/2 层档案

来源：`pdd_full_20261021_171507.jsonl` 的 `pddOssl` 连接（24 条连接 / 41 个请求），
`artifacts/transport/h2_profile.json`；并用 `165530` 抓包交叉验证（20 条连接 / 56 请求）。

### 3.1 连接 preface

```
PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n     (24 bytes, 标准)
```

### 3.2 客户端 SETTINGS（pddOssl 23/23 条连接一致）

帧：type=4 flags=0x00 stream=0 len=18；payload（**条目顺序即发送顺序**）：

```
0003 00000064   SETTINGS_MAX_CONCURRENT_STREAMS = 100
0002 00000000   SETTINGS_ENABLE_PUSH            = 0
0004 00200000   SETTINGS_INITIAL_WINDOW_SIZE    = 2097152 (2 MiB)
```

> 注意：**没有** HEADER_TABLE_SIZE / MAX_FRAME_SIZE / MAX_HEADER_LIST_SIZE。
> 系统栈 libboringssl 的 h2 SETTINGS 是另一个变体：
> `0004 00200000 | 0003 00000064`（INITIAL_WINDOW_SIZE 在前、只有两项）→ 两套栈
> 在 h2 层也可区分。

### 3.3 WINDOW_UPDATE / ACK / GOAWAY / PRIORITY

| 帧 | 值 | 说明 |
|---|---|---|
| 连接级 WINDOW_UPDATE（首帧后） | `increment=0x009f0001=10420225` | +65535 默认 → 连接窗口 **10 MB**（pddOssl 23/23；libboringssl 用 `0x00a00000=10485760`） |
| per-stream WINDOW_UPDATE | 无 | 依赖 2MB INITIAL_WINDOW_SIZE |
| SETTINGS ACK | 有（收到服务端 SETTINGS 后） | |
| PRIORITY | **0 个** | 不用 priority 树 |
| PING | **0 个** | |
| GOAWAY | 请求完成后客户端发 `last_stream_id=0, error_code=0`（23/23） | App 显式优雅关连接的习惯，建议复刻 |

W 帧序列（pddOssl）典型：`SETTINGS → WINDOW_UPDATE → HEADERS… → SETTINGS(ACK) → GOAWAY`。
GET（无 body）：`HEADERS flags=0x05`（END_STREAM+END_HEADERS）；POST 空 body 同样用 0x05；
POST 有 body：`HEADERS flags=0x04` + `DATA`（末帧 END_STREAM）。流 id 从 1 起、步长 2。

### 3.4 伪头与普通头顺序（核心对齐项）

**伪头顺序（pddOssl，41/41）**：

```
:method → :scheme → :authority → :path
```

> 注意与常见实现不同：Go net/http、Chrome 等是 `:method, :authority, :scheme, :path`
> （authority 在 scheme 前）；PDD 是 **scheme 在 authority 前**。
> 系统栈 libboringssl 又是另一种：`:method → :scheme → :path → :authority`（25/25）。

**api.pinduoduo.com 普通头顺序（GET 与 POST 相同骨架，18 个）**：

```
accept, accept-language, [content-type], etag, pdd-config, user-agent, x-pdd-queries,
accept-encoding, anti-token, content-length, p-appname, p-proc-time, rctk, rctk-sign,
x-app-ui, x-b3-ptracer, x-client-language, x-client-region, x-pdd-info
```

* `content-type`（仅 POST JSON）插在 `accept-language` 之后；
* `cookie`（出现时，如 phantom 请求）插在 `content-type` 之后；
* 部分接口追加 `x-p-t`/`x-p1`/`x-d-t` 等（在 `x-client-region` 之后、`x-pdd-info` 之前）；
* **GET 也带 `content-length: 0`**；所有头名小写；`user-agent` 为 iOS Safari UA + App 后缀。

**pddpic CDN GET 头集（4 个）**：`accept, user-agent, accept-encoding, content-length`。

真实取值示例（动态字段脱敏；完整值见 transcript）：

| header | 值 |
|---|---|
| `:authority` | `api.pinduoduo.com` |
| `accept` | `*/*` |
| `accept-language` | `zh-Hans-US;q=1, en;q=0.9` |
| `etag` | `imjn1yym` |
| `pdd-config` | `V4:002.082800` |
| `user-agent` | `Mozilla/5.0 (iPhone; CPU iPhone OS 15_8_8 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 ===  iOS/15.8.8 Model/iPhone9,4 BundleID/com.xunmeng.pinduoduo AppVersion/8.28.0 AppBuild/202610181455 pversion/0` |
| `x-pdd-queries` | `width=1242.000000&height=2208.000000&brand=apple&model=iPhone 7 Plus&osv=15.8.8&appv=8.28.0&pl=iOS&net=1&dpr=3.000000` |
| `accept-encoding` | `gzip` |
| `anti-token` | `1ac…`（动态，TMAntiToken；见 ALGO_RISK） |
| `content-length` | `0`（GET/空 POST） |
| `p-appname` | `pinduoduo` |
| `p-proc-time` | `1589`（进程内 ms） |
| `rctk` | `rctk_plat=com.xunmeng.pinduoduo.ios&rctk_ver=8.28.0&rctk_ts=<ms>&rctk_nonce=<32hex>&rctk_rpkg=0` |
| `rctk-sign` | base64 44B（动态，见 ALGO_SIGN） |
| `x-app-ui` | `zm%3D0%26dm%3D0` |
| `x-b3-ptracer` | 32 hex（每请求随机） |
| `x-client-language` | `zh` |
| `x-client-region` | `233000000` |
| `x-pdd-info` | `tz%3DUS%2FPacific%26ccy%3DCNY%26pzvonm%3D8` |

### 3.5 服务端侧（用于判定对齐是否成功）

* 服务端 SETTINGS（pddOssl 22 条连接一致）：`MAX_CONCURRENT_STREAMS=128`、
  `INITIAL_WINDOW_SIZE=65536`、`MAX_FRAME_SIZE=16777215`；随后服务端也发连接级
  `WINDOW_UPDATE increment=0x7fff0000=2147418112` 和 SETTINGS ACK。
* 响应头顺序（示例 conn idx=1）：`:status → server → date → content-type →
  content-encoding → vary → x-yak-request-id → x-b3-trace → x-yak-origin → gw-ext →
  content-security-policy-report-only → yak-timeinfo → pdd-config → set-cookie → cip → alt-svc`。
* 响应 body 全部 `content-encoding: gzip`；状态码本轮 70/70 = 200。
* 连接复用：api.pinduoduo.com 12 连接 / 14 请求（多数 1 请求/连接，1 条连接上 2 个请求，
  流 1→3 顺序）；img-4.pddpic.com 3 连接 / 15 请求（最多 11 个流并发）；m.pinduoduo.net
  2 连接 / 6 请求。→ **服务端允许同连接多流并发，但 App 对 api 请求倾向「每请求一条新连接」**。

### 3.6 帧级验证（头序不是转写的）

把每条连接的 W/R 明文字节流按 9 字节帧头重组，用 hpack 解码 HEADERS，得到**有序 header
列表**，与 transcript 的 `req_header_pairs` 逐对比较：

* 171507：**66/66 完全一致**（0 mismatch）
* 165530：**56/56 完全一致**

→ 头序直接来自原始 h2 帧，不是 parse 层的二次推断。

---

## 4. 与 Python requests / curl 默认差异清单

| 维度 | 真机 PDD（OpenSSL 1.1.1zg 自建栈） | Python `requests`（OpenSSL 3.x） | curl（系统 TLS） | 是否暴露 |
|---|---|---|---|---|
| TLS 库/ClientHello 生成 | App 内 OpenSSL 1.1.1zg，扩展顺序自定义 | OpenSSL 默认模板 | curl 默认模板 | **JA3/JA4 直接不同** |
| record version | `0x0301` | 通常 `0x0301`（相同） | 通常 `0x0301` | 否 |
| cipher suites | 24 个自定义顺序（TLS1.3 前置 + ECDHE/RSA 全套 + SCSV） | OpenSSL 默认（含 DHE，顺序不同） | curl 默认（不同） | **是（JA3_b）** |
| 扩展顺序 | 11 个固定顺序（见 §2.3） | OpenSSL 默认顺序（不同、含更多/更少） | 不同 | **是（JA3/JA4_c）** |
| GREASE | 无 | 无 | 无（BoringSSL 栈才有） | 否 |
| `ec_point_formats` | **[0,1,2]** | [0] | [0] | **是** |
| sigalgs 顺序 | pss_pss 在 pss_rsae 前；保留 SHA224 | stock OpenSSL 顺序 | 不同 | **是（JA4 完整版可区分）** |
| ALPN | 提供 `http/1.1,h2`（http/1.1 在前，JA4_a=`h1`） | 默认不提供 | curl 提供 `h2,http/1.1`（顺序不同） | **是（JA4_a / 协商）** |
| 会话恢复 | TLS1.3 PSK（ticket 256B / binder 48B） | 默认无 ticket（新连接 full handshake） | 默认有但实现不同 | 部分 |
| HTTP/2 SETTINGS | `[MAX_CONCURRENT_STREAMS=100, ENABLE_PUSH=0, INITIAL_WINDOW_SIZE=2MB]` | httpx/requests 无 h2；aiohttp 不同 | curl 默认 `[HEADER_TABLE_SIZE, ENABLE_PUSH=0, MAX_CONCURRENT_STREAMS=100, INITIAL_WINDOW_SIZE=1MB…]` | **是（h2 指纹）** |
| 连接 WINDOW_UPDATE | `10420225` | — | curl 默认 1MB 级不同值 | **是** |
| 伪头顺序 | `:method,:scheme,:authority,:path` | — | `:method,:authority,:scheme,:path` | **是** |
| 普通头顺序/大小写 | 固定模板、全小写、GET 带 content-length:0、自定义 `pdd-config`/`x-pdd-*`/`anti-token`/`rctk*` | 头部集合完全不同 | 完全不同 | **是（业务层也能区分）** |
| 客户端 GOAWAY | 请求完成后 GOAWAY(0,0) | — | 通常直接 RST/close | 弱指纹 |
| 帧习惯 | 无 PRIORITY/PING；DATA END_STREAM 收尾 | — | curl 会发 PRIORITY(0x20) | **是** |

> 结论：`requests`/`curl`/`httpx` 在**传输层指纹 + h2 指纹 + 业务头**三处都会暴露；
> 即使只求「能连通」，与真机对齐的 ClientHello 仍应作为默认（本项目已实测服务端接受）。

---

## 5. 实现方案对比与选择

### 5.1 候选方案

| 方案 | ClientHello 精确控制 | h2 帧控制 | 成熟度 | 本机可用性 | 结论 |
|---|---|---|---|---|---|
| **A. Python 自实现 TLS1.3（本任务 `tls13.py`）+ 手工 h2（`h2client.py`）** | ✅ 逐字节（已实测 JA3/JA4 一致） | ✅ 完全可控 | 中（~600 行，TLS1.3 only；已 RFC8448+keylog 验证） | ✅ 已跑通（cryptography/hpack 在 .venv） | **本轮 scaffold 采用** |
| **B. Go `utls` + `x/net/http2` Framer+hpack（首选生产）** | ✅ 扩展/cipher 全可控 | ✅ 帧级 | 高（生产可用） | ⚠️ 本机无 Go，源码骨架见 `tools/proto_client/go/` | **生产首选** |
| C. Python `curl_cffi`（impersonate/ja3） | ❌ 只能选内置浏览器 profile；JA3 与 PDD 不同；无法自定义扩展顺序 | ❌ | 高 | ✅ 已装 0.16.3 | 仅适合「像浏览器」，不适合「像 PDD」 |
| D. Python `tls-client`（bogdanfinn，86 个 profile） | ❌ 只有预设 profile（Chrome/Safari/OkHttp…），无 PDD 命中的 OpenSSL 1.1.1zg 变体 | 部分（可设伪头顺序） | 高 | ✅ 已装 | 备选：若必须用它，JA3 仍会不同 |
| E. Rust（`rustls`/`boring`） | ✅ 可完全自定 | ✅ | 高 | ❌ 本机无 Rust | 与 Go 同等能力，生态成本高 |

### 5.2 选择结论

1. **生产首选 Go utls + 手工 h2 帧**：精确控制 + 连接池/超时/并发成熟；profile 数据源
   就是本档案的 `clienthello_parsed.json` / `h2_profile.json`（不是把常量抄进代码）。
2. **Python 自实现 TLS1.3 是本轮的「可运行真值实现」**：在没有 Go 的机器上证明了
   「逐字节 ClientHello + TLS1.3 + h2 → 服务端接受」；它同时是后续 Go 端的**活体对照**。
3. `curl_cffi`/`tls-client` 只推荐用于「浏览器化」场景；无法复制 PDD 自建栈指纹。

### 5.3 scaffold 实测结果（本机，直连 api.pinduoduo.com）

`run_get.py --path /`（native backend，2026-10-21 17:35:22）：

```
[OK] profile → dns → tcp → tls → h2
TLS : TLS1.3, TLS_AES_256_GCM_SHA384, ALPN=h2
cert: CN=*.pinduoduo.com, O=上海寻梦信息技术有限公司; SAN=[*.pinduoduo.com, pinduoduo.com]
      hostname_match=True（未做链信任校验，scaffold 边界）
     服务端 Finished 已密码学校验；客户端 Finished 已发送
指纹: JA3 e00c56448194361fd428783c02c4a0a4 == 真机 → True
      JA4 t13d2411h1_df98b6d6dfe4_13d38146474a == 真机 → True
      ClientHello 313B (record_length=308) = 真机 base 形态
H2  : SETTINGS=000300000064000200000000000400200000, WINDOW_UPDATE=10420225,
      pseudo=[:method,:scheme,:authority,:path]
HTTP: 403, body {"error_msg":"","error_code":40003}
```

* **TLS/h2 层成功**：服务端接受对齐 ClientHello，协商 h2，并正常返回 HTTP 响应（含
  `set-cookie: api_uid=…`、`pdd-config`、`alt-svc h3` 等真机同款头）。
* **403 是业务/风控层**：`error_code=40003`，原因候选 = `rctk/rctk-sign`/`anti-token`
  是占位值 + 缺业务参数（不是传输问题）。**对照**：`--backend ssl`（Python 标准 ssl，
  指纹不对齐）在同一路径也得到同样的 403/40003 → 该简单 GET 的拒绝不依赖 TLS 指纹；
  指纹对齐的价值需要更强业务接口（如首页推荐/需要 anti-token 的接口）再验证。
* **已接入结案实现 `sign_rctk.signed_header_pairs()`**（algo-sign，105/105 真机抓包逐字节
  验证）：`headers.py` 把**请求体 wire 原始字节**（JSON=明文原字节；gzip POST=压缩后字节，
  不重编码）传入，并按 rctk→rctk-sign 原位替换；离线集成对拍 **105/105 rctk + 105/105
  rctk-sign 全中**（含 43 条 gzip POST，见 `tools/proto_client/selftest_headers_integration.py`）。
  实测仍 403/40003（anti-token 仍是占位、`path=/` 无业务参数）→ 失败点已收敛到
  **anti-token + 业务参数**层。
* 日志：`artifacts/transport/logs/proto_client_api.pinduoduo.com_20261021_173522.json` /
  `..._173828.json`（含每层耗时、hello sha256/指纹、h2 帧、请求/响应头、失败层）。

**补充实测（合成 profile + CDN，成功 200）**：`run_get.py --host img-4.pddpic.com
--path /goods/2020-01-14/560c40116d73a96d1a0e92dfcc087e0c.png --cdn-headers`
（2026-10-21 17:37:58）：

```
TLS : TLS1.3, TLS_AES_256_GCM_SHA384, ALPN=h2, cert CN=*.pddpic.com, hostname_match=True
指纹: JA3/JA4 与真机一致（合成 profile，record_len=307）
H2  : SETTINGS=000300000064000200000000000400200000, WINDOW_UPDATE=10420225
HTTP: 200, 23 headers, body=1288B (image/png)
```

→ **合成 profile（模板替换 SNI）被真机 CDN 接受并返回 200**，说明「所有 PDD 自建栈 host
共用同一 ClientHello 模板（仅 SNI 不同）」的推断成立；也证明 scaffold 的 TLS+h2 全链可用。
日志：`artifacts/transport/logs/proto_client_img-4.pddpic.com_20261021_173758.json`。

### 5.4 scaffold 验证链（4 层，全部可复跑）

| # | 验证 | 命令 | 结果 |
|---|---|---|---|
| 1 | ClientHello 重建逐字节 + 随机区段外零差异 + JA3/JA4 | `tools/proto_client/verify_clienthello.py` | ✅ 8 个变体 PASS（随机区段 = random/session_id/key_share[/psk]） |
| 2 | 提取器自测（17 raw record 重建 + 长度交叉验证 + 规律） | `scripts/extract_clienthello.py --selftest` | ✅ PASS |
| 3 | TLS1.3 密码学（RFC 8448 向量 + 本地 ssl keylog ground truth） | `tools/proto_client/selftest_tls_local.py` | ✅ RFC 9/9 + keylog 4/4 traffic secret 逐字节一致 |
| 4 | 活体真机对齐（TLS/h2/HTTP + JA3/JA4 一致） | `tools/proto_client/run_get.py --path /` | ✅ HTTP 403（业务层，见上） |
| 5 | rctk/rctk-sign 集成（headers.py 传 wire body） | `tools/proto_client/selftest_headers_integration.py` | ✅ 105/105 rctk + 105/105 rctk-sign |

**验证方法（对任何新实现/新版本）**：
1. 导出的 ClientHello 字节与 `artifacts/transport/clienthello_api.pinduoduo.com.bin` 逐字节
   diff，只允许 `random[11:43]`、`session_id[44:76]`、`key_share` 三个区段不同；
2. JA3/JA4 等于 §2.6 表值；
3. h2 首帧 SETTINGS payload 等于 `000300000064000200000000000400200000`，
   WINDOW_UPDATE=10420225，首请求伪头顺序 = `:method,:scheme,:authority,:path`；
4. 服务端返回 SETTINGS（128/65536/16777215）与 HTTP 响应头。

---

## 5.5 首页推荐 e2e 客户端（最终交付，实测 PASS）

`tools/proto_client/run_homepage_e2e.py`：每次运行随机新画像 → hub + `cells/hub/v3`（判官：
hub 200 success + cells 200 且 goods_list 非空），完整请求/响应落 `artifacts/e2e/runs/<ts>/`。
实测（2026-10-21 17:56:33）：hub 200 success:true；cells 200、`data.goods_list` 20 条、
首条 `goods_id=994355881560`；总耗时 450ms；**未使用 anti-token/etag/cookie**（单变量证据）。
判官已改**硬验收**（hub success:true；cells 200 + goods_list≥1 + 每条 goods_id/goods_name + success|has_more），
e2e 请求默认纳入同字节预算 ledger（≤3/字节，`--no-ledger` 可关）；Lead 于 2026-10-21 17:59:42
独立复跑 **PASS**（hub success:true / cells goods_count=20 / first_goods_id=994355881560 / 441ms，
`artifacts/e2e/runs/20261021_175942/`）。字段谱系/判官/未解项见 [E2E_DELIVERY.md](./E2E_DELIVERY.md)；探针实验见
[experiments/README.md](../tools/proto_client/experiments/README.md)。

## 6. 未验证项 / 风险（明确留白）

| # | 未验证项 | 现状与影响 | 下一步 |
|---|---|---|---|
| 1 | **h2 头序是否服务端强制** | 只验证了「按真机顺序服务端接受」；未做乱序 A/B 对照，无法断言服务端校验头序 | 用 scaffold 发 AB 对照（伪头顺序/普通头顺序互换），看状态码/风控码是否变化；注意请求预算 |
| 2 | **HPACK 编码风格** | 语义/顺序一致；但 hpack 动态表索引策略、Huffman 选择与真机 OpenSSL/自研 h2 栈不同（HPACK 字节不是指纹项，但若服务端做帧指纹则可区分） | 可选实现：照真机首帧 hex 复刻静态/动态索引策略 |
| 3 | h2 SETTINGS 的**精确值是否被服务端校验** | 已按真机值发送并被接受；但未做「不同 SETTINGS 是否被拒」对照 | AB 对照 |
| 4 | 服务端是否**校验 ClientHello 与后续请求一致性**（如 JA3 与 UA 匹配） | 未知 | 混搭实验（对齐 hello + 浏览器 UA 等） |
| 5 | **session ticket / resumption 细节** | 已抓到 PSK 变体并验证服务端接受恢复（selected_identity=0），但 ticket 生命周期、是否 0-RTT 永远不发、恢复后的 h2 行为未测 | 需要真机长跑抓包（跨 ticket 刷新） |
| 6 | **early_data / 0-RTT** | 客户端未见 `0x002a`；服务端是否支持未知 | 需要设备侧实验 |
| 7 | **OCSP status_request** | 客户端未发 `0x0005`（不请求 OCSP） | — |
| 8 | **ECH** | 无 | — |
| 9 | record 层分片/握手分帧 | 真机 ClientHello 单 record 单 handshake；大证书/多 record 场景未观测 | 抓包扩展 |
| 10 | TLS1.2 回落 | 真机 supported_versions 含 1.2/1.1/1.0，但服务端未回落；scaffold 只实现 TLS1.3 | 若目标接口在旧 IP/灰度回落 1.2，需要补 TLS1.2 客户端 |
| 11 | 证书链信任校验 | scaffold 只解析叶子 + SAN 匹配，**不校验链**；生产应补（或做 pinning） | Go uTLS 方案自带 |
| 12 | 多 SNI/多栈的 profile 覆盖面 | 只有 5 个 SNI 抓到字节，其余 8 个为合成（长度规律验证 + img-4 活体 200 验证）；仍未直接抓到其原始 hello 字节 | 需要真机抓更多 SNI 的 raw hello（需改 hook 把 `_b64` 加回） |
| 13 | h2 连接复用/并发策略是否影响风控 | 只统计了真机行为，scaffold 单请求单连接 | 需要业务侧实验 |

### 6.1 补采更多 SNI 原始 ClientHello（hook 改动点，已备好代码）

真机 `hooks/pdd_full_capture.js` 对 `type==0x16` 目前只发元数据：

```javascript
// 现状（hooks/pdd_full_capture.js，0x2662c8 写 hook 内）
if (type === 0x16) {
    var info = parseSniFromHandshake(buf, len);
    if (info.sni) send({ tag: 'tlshello', ssl: ssl, sni: info.sni, alpn: info.alpn,
                         mod: 'pddOssl', len: len });   // ← 没有字节
    return;
}
```

**改动点（2 行）**：把上面的 `send` 换成带 payload 的版本，runner 会自动落成 `_b64`
（与早期 `pdd_ssl_20261021_1628*` 抓包格式一致，`scripts/extract_clienthello.py` 直接可读）：

```javascript
var cap = Math.min(len, 1024);          // 当前 ClientHello ≤633B，1024B 足够
send({ tag: 'tlshello', ssl: ssl, sni: info.sni, alpn: info.alpn, mod: 'pddOssl',
       len: len, cap: cap }, buf.readByteArray(cap));   // 二进制 payload → _b64
```

或者**不改现有脚本**，在同一 Frida 会话里叠加增量 hook：
`tools/proto_client/hooks/incremental_clienthello_hook.js`（20 行以内，只抓
`type==0x16 && buf[0]==0x01` 的前 1024B，事件 `tag='tlshello_raw'`；
extractor 已同时支持 `tlshello._b64` 与 `tlshello_raw._b64`，SNI 从字节解析）。
采集后重跑：

```powershell
& .\.venv\Scripts\python.exe projects\pdd\scripts\extract_clienthello.py --selftest
```

即可把新 SNI（如 `m.pinduoduo.net`/`pddpic` 家族之外的 host）补进
`clienthello_parsed.json` 与 `artifacts/transport/clienthello_<sni>.bin`。
注意该 hook 只覆盖 **pddOssl 自建栈**；系统 `libboringssl`（CFNetwork/NSURLSession）
的 ClientHello 不是 App 静态 OpenSSL 生成，本 hook 不覆盖（需要另一套观察点，见边界）。

---

## 7. 复现命令与产物清单

```powershell
$root='E:\PythonCodeObject1\ios_reverser_opus'
$env:PYTHONIOENCODING='utf-8'

# 1) ClientHello 档案（含自测 17 条 raw record 重建对拍）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\scripts\extract_clienthello.py" --selftest

# 2) h2 帧级档案（两份抓包，第二份用于交叉验证）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\extract_h2_profile.py"
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\extract_h2_profile.py" `
    --capture "$root\projects\pdd\capture\pdd_full_20261021_165530.jsonl" `
    --transcript "$root\projects\pdd\artifacts\chain\transcript_20261021_165530.json" `
    --out-dir "$root\projects\pdd\artifacts\transport\h2_crosscheck_165530"

# 3) 离线验证（重建/JA3/JA4/随机区段外零差异 + RFC8448 + 本地 keylog + rctk 集成）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\verify_clienthello.py"
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\selftest_tls_local.py"
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\selftest_headers_integration.py"

# 4) 真机对齐实测（需网络；预期 403 业务错误）
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\run_get.py" --path /
& "$root\.venv\Scripts\python.exe" "$root\projects\pdd\tools\proto_client\run_get.py" --backend ssl --path /
```

产物（均在 `projects/pdd/artifacts/transport/`）：

| 文件 | 内容 |
|---|---|
| `clienthello_<sni>.bin` | base 形态完整 TLS record（13 个 SNI；kind 见 json） |
| `clienthello_<sni>__resumption.bin` | PSK 形态完整 record（api/meta/ccdn-2） |
| `clienthello_parsed.json` | 逐事件解析 + profiles（含 ext/cipher/指纹/provenance/长度交叉验证） |
| `h2_profile.json` / `h2_profile_summary.txt` | 每条连接帧级档案、SETTINGS、头序、复用统计 |
| `h2_crosscheck_165530/` | 第二份抓包的同结构产物（交叉验证） |
| `logs/proto_client_*.json` | scaffold 运行日志（native/ssl 两份） |
| `experiments/` | 新设备游客探针计划（`plan_*.json/.md`、guest profile、受控执行器、ledger）；**本轮未执行** |

---

## 8. 参考

* RFC 8446（TLS 1.3）、RFC 8448（握手样例，key schedule 验证向量）、RFC 7540/9113（HTTP/2）、
  RFC 7541（HPACK）、FoxIO JA4 规范（JA3 为 Salesforce 公开指纹方案）。
* 本项目：`tools/proto_client/README_TRANSPORT.md`（scaffold 用法）、
  `docs/DYNAMIC_HOOKS.md`（hook/RVA/抓包格式）、`docs/REGISTRATION_CHAIN.md`（业务链）。
