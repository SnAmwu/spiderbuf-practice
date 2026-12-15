# 同盾纯协议设备注册 — 全图(2026-08-18)

> 判官：一台**不借用 f054 真机身份**的设备，经纯协议 mint 后，在业务侧被当成真设备。
> `profile.json code=000` 只证明收包，**不是**注册成功。
> 山姆 `auth-token` **不参与**同盾注册；它只用于后续 settle/check/commit 验收。
> 本号可测，但禁频繁下单；禁真机 `device-id=9dc03` / 真 idfv / 真 `#h`。

入口：`scripts/td_batch_register.py`（代理 TCP，真机零 spawn）。

---

## 0. 范围：什么算「同盾设备注册」，什么不算

```
同盾注册(本文件)          并列但不是同盾              业务验收(少用)
----------------          --------------------        ----------------
UDP preface(#h)           QIMEI snowflake → q36       settle / check
TLS1.2 OpenSSL1.0.2       Turing v2 → device-token    commitPay  ← 禁频繁
POST /ios3_8/profile.json  山姆 auth-token / sbt/st
plain 81 字段 + SM4
→ tokenId + Set-Cookie XXID
```

三件套要同源同一个新 idfv，但**不要把 QIMEI/Turing/登录当成同盾协议本身**。
登录态 token 能用，只代表「有一个号可以偶尔问业务侧这枚 box 信不信」；
用这个号 + 真机 9dc03 去注册/下单 = 串台，禁止。

---

## 1. 通道（L1）

真机 SDK：**不走系统 boringssl**。静态 OpenSSL 1.0.2 + 私有 preface。

### 1.1 UDP preface（真机有；批量代理路径故意不发）

真机：UDP `tongdun-fingerprint.walmartmobile.cn:443` 单向，服务端不回。
家宽发 UDP = 把真机出口绑进新设备画像 → **批量路径禁用**。

TLV（gold fd=30）：

| magic | type | 内容 |
|---|---|---|
| `0b00` | 0x0100 | `V1.1` |
| `0b00` | 0x0200 | `#ak` 24hex（每设备新随机） |
| `0b00` | 0x0300 | fp32 64hex（每设备新随机，禁 gold `4a6592f2…`） |
| `0800` | 0x0400 | 容器 |
| `0800` | 0x0500 | rand4 = ClientHello.random[0:4] |
| `0800` | 0x0600 | `#h` JSON 明文长度 u32be |
| `0b00` | 0x0700 | zlib(`{"analytics":…,"#h":{…}}`) |

`#h` 设备绑定字段必须跟 plain 同源：`#ak` / `mc`(MAC) / `#dd`(open_udid←idfv) / `umid`(←idfv) / `zid` / `kid`。
App 常量可固定：`#pkg=cn.samsclub.iphone` `#av=5.0.150` `#dm=iPhone9,4` `#ov=15.7.2` `#jail=NO` `#itr=""` `#imp=""`。

实现：`_td_channel_mint.build_preface`。

### 1.2 TLS 1.2 ClientHello（无 ALPN）

与 gold 196B 对齐：无 TLS1.3、无 ALPN(0x0010)、无 session_ticket / renegotiation_info。
扩展序：SNI → 0x000a → 0x000b → 0x000d → 0x0005 → 0x0012 → 0x0017。
cipher 含 `00ff c02c c02b … 002f 000a`。
random 可控，前 4B = preface 0x0500。

**无 ALPN ⇒ 应用层走 HTTP/1.1，不要擅自改 HTTP/2。**

实现：`_tls102_client.TLS102Client`。

### 1.3 TCP 出口

批量：思页天 HTTP CONNECT，**禁止回落到家宽**。
部分代理打不了 Tencent/snowflake，QIMEI 需换口重试。

---

## 2. HTTP 请求（L2）— 字节级锁

```
POST /ios3_8/profile.json
     ?partner=sam
     &bundle=cn.samsclub.iphone_5.0.150
     &version=3.8.2.1-S
     &appName=ios
     &seqId={13位ms}{6位rand}

Host: tongdun-fingerprint.walmartmobile.cn
Content-Type: application/octet-stream
ETag: hex(sha256( body || utf8(timeMs) ))
Content-Length: {len(body)}
Connection: close

body = SM4-CBC-PKCS7( encryptDeviceInfo(plain),
                      key=b"bC2NK*ozsdrOpsam",
                      iv =b"1234567812345678" )
```

`auth-token` / `device-id` / `st` **都不在这层**。这是同盾自己的域。

### 2.1 encryptDeviceInfo（`td_fm_crypto`）

```
z   = 78 01 || raw_deflate(plain, lvl=6, wbits=-15) || adler32_BE(plain)
out[0]    = z[0] ^ 0x11
out[1]    = z[1] ^ 0x8A
out[i]    = z[i] ^ ((0x11 + 6*(i-2)) & 0xff)   i=2..len-5
out[-4:]  = z[-4:] ^ cfed00d6
```

不是 `zlib.compress(plain,1)`。

### 2.2 响应

| code | 含义 | 能不能当注册成功 |
|---|---|---|
| `000` | 解开了，给 `result.tokenId`(26 字符 `nIPV…`) + `Set-Cookie: XXID=`(~108) | **否**，只是收包 |
| `014` | dir/key 错配，解码垃圾 | 否 |
| `068` | schema 错 | 否 |

first-collect：plain 里 XXID 槽填 `A`×108 → `000` 时下发新 XXID。
二次 collect：注入该 XXID，keys 可换。sticky48 相对稳，var32 每次转。

---

## 3. plain 布局（L3）— 150 模板已锁（2026-08-18 起，生成器 `td_plain150.py`）

```
[0:4]    magic acefbcda
[4:8]    u32le field_count = 82
[8:12]   u32le payload = len-16
[12:16]  seed = MurmurHash2(plain[16:], 0)
[16:98]  keys 82B        字段 i 的 XOR key = keys[i]
[98:426] directory 82×(rel u16le | fid u8 | type u8)
[426:]   body            实测 fresh plain ~4132-4141B（patch 后）
```

样本 `artifacts/e1_plain150_01.bin`；runmap `artifacts/td_runmap_v150.json`。
`td_batch_register.py` 主路径 `generate_plain150`（149 `generate_plain` 仅作异常兜底）。
**2026-09-16 谱系判定（`artifacts/LINEAGE_VERDICT.json`）：5.0.150 新 build(+0x20600) encryptDeviceInfo@0x34784CC，fresh plain 三方一致 device(oracle 直调) == unicorn == python（2510B 完全一致）。**

字段 i 明文 = `body[rel_i : rel_{i+1}) XOR keys[i]`。
keys 可每 collect 重随机（`mint_blob_and_head` + `rekey`），旧「禁 rekey→014」是错读 dir。

---

## 4. 81 字段谱（脱离真机时怎么填）

分类：APP_CONST / MODEL_ATTR 可固定同机型；DEVICE_UNIQUE / RUNTIME / DERIVED 必须全新且自洽；SERVER_ISSUED 只能 first-collect 拿。

### APP_CONST（所有设备相同）

| role | slot | 值 | 状态 |
|---|---|---|---|
| app_type | 0 | `iOS` | 锁 |
| sdk_ver | 1 | `3.8.2.1-S` | 锁 |
| bundle | 42 | `cn.samsclub.iphone_5.0.150` | 2026-08-18 已从模板 149 对齐；URL 同长 |

### MODEL_ATTR（iPhone9,4 + iOS 15.7.2 公开规格，不带个体）

| role | 值 |
|---|---|
| model / osver / build | `iPhone9,4` / `15.7.2` / `19H218` |
| darwin | Darwin 21.6.0 … `RELEASE_ARM64_T8010` |
| arch_hw / screen_wh | `2\|ARM64\|D111AP` / `414,736` |
| locale / tz / country | `zh-Hans:en` / `Asia/Shanghai` / `CN` |
| iface / netmask / wifi | `lo0,en0` / `255.255.255.0` / `wifi` |

**机型自洽（2026-08-18 起）**：150 模板采集自当前 15.8.8 真机（`iPhone9,4` / `15.8.8` / build `19H422` / Darwin 21.6.0），`#h.#ov=15.8.8` 与 QIMEI fp `iPhone OS15.8.8(19H422)` 同源——plain / #h / QIMEI 三处一致。
原则不变：换机型必须整套同换（darwin/build/屏幕/arch 一起），半新半旧 = 自洽断裂。

### DEVICE_UNIQUE（每台必须新，禁 gold）

| role | 生成 | 备注 |
|---|---|---|
| idfv / idfv2 | UUIDv4 | 独立槽 slot5/7 **和** composite_a/b 四处都要换。旧 bug：只打 composite_a，真机 `BC380FD9` 从 b 漏出 |
| composite_a/b | `idfv\|idfv2\|ts\|ts` | 跟独立槽同一对 UUID |
| uuid_extra | UUIDv4 | 采集点未定位，形态对即可 |
| iphone_os | `iPhone OS\|UUIDv1\|UUIDv4` | UUID1 用 v1 形态+随机 node，禁 `6AFE1F3645B9` |
| fe80_a / fe80_b | 新 MAC 派生或同长随机 | `net_hex` 不是 fe80 文本，是二进制 latin1，别再「EUI-64 合法化」 |
| mac（#h.mc） | 随机 6B | 只在 preface，不在 81 字段明文 |

金标禁词（审计见 `td_leak_audit.py`）：
`BC380FD9-…` `758A2A6B-…` `3496C87A-…` `19300818-…` `219F8919-…` `6AFE1F3645B9`
`9dc03dd0…a70c` `0IOS0P4HN247MTHR`(这是 Beacon **appKey**，请求里作为常量出现 ≠ 设备 id；审计里对 kit JSON 扫到它要区分：appKey 允许，QIMEI 值不允许用真机那串当 device-id)

> 更正：`0IOS0P4HN247MTHR` 是 QIMEI appKey（全 App 相同）。真机 **QIMEI 值**是 `device-id` 头里的 q36，不是这串。泄漏名单里的 `0IOS0P4HN247MTHR` 若扫 kit 会误伤 appKey。`td_leak_audit` 目前把它当 gold token — 批量 kit 里如果带了 appKey 常量会被误杀。**device-id 真机值是 `9dc03dd0…`。** appKey 保留在 QIMEI 请求是对的。

### DERIVED（必须跟源字段自洽）

| role | 公式 | 精度 |
|---|---|---|
| md5_s1 | MD5(boot日期 + 系统进程 port 序列) | 结构锁，bit-exact 未对拍 3 组 |
| md5_a | MD5(采集日期+boot日期+小 port+…) | 同上 |
| md5_b | SM3(device_b_u32 预像) | 公式锁 |
| md5_c | SM3(CodeResources 路径含 app_bundle_uuid) | 公式锁 |
| hex64_var | SM3(boot_sec\|boot_usec\|rest8) | 公式锁 |

`proc_list`(1147B) 是 md5_s1 的源。结构是 `port-ts-ts|…`，OLLVM 未拆干净，生成器按形态拼。**随机 md5 + 留着模板 proc_list = 自洽断裂。**

### RUNTIME（每次 collect 新、且和 boot 对得上）

| role | 规则 |
|---|---|
| boot_ts_dot / ts_pair | boot 取 now−5.5h…24h；uptime ≈ 这个跨度 |
| collect_ts19 / ver2 / bin8 | 当前时间 ns / collect_ms |
| ipv4_lan / gw_ipv4 | 同 /24，长度锁 11：`192.168.D.D` |
| battery / battery_pct | ≤100，长度对齐模板 |
| dsc_addrs / dyld_addrs | 同一 ASLR slide |
| const_hex93 | 96 hex = 启动 arc4random 48B，**本质随机**，服务端不验值 |
| code_gadgets | 反 hook 探针，机型级，现随机同形态 |

### REDUNDANT

- mem_pair[0] ↔ bin9 (u64le mem_phys)
- mem_pair[1] ↔ bin10
- page_stats[1] ↔ bin11
- collect_ms ↔ ver2 / bin8

### SERVER_ISSUED

- b64_var / XXID：first-collect 空(`A`×108)，响应 cookie 回填

### CONST

- zero*/one73/echo79/gw_none=`none`：保持模板

---

## 5. 和同盾并列、必须同源的两段（不是 profile 本体）

### 5.1 QIMEI — `POST https://snowflake.qq.com/ola/ios`

- AES-128-CBC(key=iv=16B) + RSA-PKCS1 封 AES key（公钥 `QimeiO.qe`）
- sign = MD5(key\|\|params\|\|time\|\|nonce\|\|`Z8qJeMfE6OeWzqzi`)
- 明文必带**同一个新 idfv**；`appKey=0IOS0P4HN247MTHR` 是 App 常量
- 回 `q36` = 业务头 `device-id` = `tongDunReportData.UUID`
- 实现：`sams_qimei.register_qimei`。禁止填真机 q36 `9dc03…`

### 5.2 Turing v2

- 本地 mazu 8123 bootstrap，`vendor_id=同一 idfv`
- 得到 `device-token` 业务头。ret=0 只证明本地算出，**云端 GUID 档案未证**
- 实现：`sams_device_token.mint_device_token`

### 5.3 业务包装（验收才用，注册本身不用）

```
tongDunReportData = b64({ UUID: q36, blackbox: tokenId, userId, lat, lng, … })
```

山姆请求头另需 `auth-token` / `st` / `device-token` / `device-id=q36`。
**这里才用到「当前登录号的 token」。同盾 profile 用不到它。**

---

## 6. 正确批量顺序（已实现）

```
for each device:
  1. 新 idfv 根 → PureDevice + DeviceIdentity（fc/open_udid/umid 全派生）
  2. generate_plain(empty_xxid=True) + 泄漏审计（命中 gold 拒发）
  3. 代理 CONNECT → TLS102 → POST profile   # 无家宽 UDP
  4. 要 000 + tokenId + XXID，否则这台作废
  5. 同代理(失败换口) QIMEI(idfv) → q36
  6. Turing(idfv) → device-token
  7. 落 kit：idfv/q36/tokenId/XXID/#h/Turing；审计再扫一遍
  8. pace ≥ 4s；单批 ≤ 20
```

**到这里仍然只是收包层 kit。**

---

## 7. 用登录号怎么测（少、隔离、不串台）

| 可以 | 不可以 |
|---|---|
| 用当前 auth-token 问 settle/check **一枪** | 拿真机 9dc03 / 真 #h / 真 idfv 去 mint |
| header `device-id` = **kit 的新 q36** | header 留 9dc03、body 用新 box（串台） |
| 连续失败 ≥3 停 | 6 分钟内第 5 单 / 连打 commit |
| 只读对照真机 App 人工单 | spawn App 当铸币机、写 keychain |

建议验收序：先看 kit 审计 + 000；需要业务语义时 **check 一枪**（看 `isHasException`）；commit 默认不做。

---

## 8. 还没钉死的空洞（禁止写「已还原」）

1. ~~5.0.150 真 collect 82 字段 dir~~ **✅已闭**（2026-08-18 锁定 keys@16 / dir 82×4@98 / body@426；2026-09-16 三方一致见 §3）
2. md5_a / md5_s1 bit-exact（≥3 组任意输入对拍）
3. proc_list OLLVM 结构
4. `#ak` / uuid_extra / iphone_os UUID 的采集函数
5. preface 0x0007 内层、fd40 第二连接
6. PC mint 的通道身份（实验 C：真 plain 走 PC 重放，commit 仍 ABNORMAL）
7. Turing 云端档案

2–5 是协议内容缺口。6 是「纯协议在 Windows 上能不能建成可信档案」的物理缺口，单靠再填字段补不掉。

---

## 9. 入口与产物

```
.venv\Scripts\python.exe projects\samsclub\scripts\td_batch_register.py --n 1 --pace 4
→ artifacts/td_batch_kits_<ts>/device_000.json
```

2026-08-18 已验证：代理路径可批量拿到 `000+XXID+新QIMEI+Turing`，且不再漏 `BC380FD9`。
那不是可信注册完成。

风控验证入口（登录号，2026-09-24 重构后）：

```
.venv\Scripts\python.exe projects\samsclub\scripts\td_login_check_commit.py \
    --kit artifacts\td_batch_kits_<ts>\device_000.json \
    --uid <login_uid> --auth <fresh auth-token> [--commit]
```

默认只跑到 check（§7 纪律）；commit 必须显式 `--commit`。TD token 时效几十分钟~几小时，隔天补测先重铸 kit。

## 10. 业务错误码语义表（实测锚定）

> 归因先查这张表，不要每次靠线上实验重新学。锚点日期 = 实测日。

| 形态 | 含义 | 处置 | 锚点 |
|---|---|---|---|
| `INTERNAL_ERROR` + `rt=0` 秒拒 +「服务器异常」 | **auth-token 过期/无效**（36 天旧 token 与全零伪 token 同形；settle/getUserCart/getHomeAddress 全端点一致） | 停止重试，换新 token；不要再打同类请求 | 2026-09-24 实测 |
| `code=None` + `post_json.error` 有值 | **传输失败**（死代理/隧道断），不是业务拒绝 | 轮换代理再归因；别烧候选 spu | 2026-09-24 实测（siyetian 4 取 2 死） |
| `AUTH_FAIL` | 旧端点（8/13 时代）的过期签名 | 仅历史参考，**不要**当 v3/v1 接口的过期判据 | 2026-08-13 |
| `GOODS_IS_EXISTENCE` | spu 不存在 | 换候选 spu | 2026-08-13 |
| settle `Success` 但 `popUpInfoList type=4` | 商品失效 | 换在售 spu | 2026-08-13 |
| check `isHasException=True` | 风控打标 | 停，走判因（禁 commit） | — |
| check `isHasTongDunWindow=True` | 同盾弹窗 | 停，box 可信度不足 | — |
| commit `ORDER_ABNORMAL_POPUP` | 交易风控打标 | 连续同类 ≥3 必停，走归因程序 | 8/12-8/13 |
| commit `Success` / `OUT_OF_STOCK` | 过同盾闸 | 判官达成（对当时账号/星座） | 8/6、8/15、8/19 |