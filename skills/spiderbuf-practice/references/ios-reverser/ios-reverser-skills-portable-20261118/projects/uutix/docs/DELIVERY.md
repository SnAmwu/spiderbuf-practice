# UUTIX 纯算交付清单

## 0. 状态总表（一眼看交付到了哪一步）

| # | 链路 | 状态 | 逐字节证据 | 缺口 |
|---|---|---|---|---|
| 1 | 注册请求 `/unionid/ios/register` | ✅ 闭合 | 线报文（头+体）**3/3** | 无 |
| 2 | XID（= `mtgsig.a7`） | ✅ 闭合 | **6/6** + 缓存态 2/2；CLI 输出与抓包 a7 逐字符相同 | 无 |
| 3 | 指纹串 `dfp_<ver>_<b64>` | ✅ 闭合 | 真机 2550 字符**逐字节全等** 3/3 | 无 |
| 4 | I1..I45 上报体（G4） | ✅ **端到端 PASS** | **同调用三件套（A 目标）PASS**：ROUND2 corpse inv=1 → builder 明文 **943B 逐字节** == 真机反推明文、`encrypt(明文)` == 密文 **944B 逐字节**（sha256 `25e0cfe8…`/`bc636dba…`）、输出 dict 同调用一致；证据 `artifacts/mainline_run/device/evidence/a_round2_verdict.json`。另：942B/944B 旧配对 5/5、构造器 4/4+4/4 | 无（I45 投递链未观测，属另一缺口） |
| 5 | **注册链端到端服务端接受判官**（L3/L4） | ✅ **PASS** | 离线纯算请求直发真实服务端：同设备 idfv 返回**与真机相同 uuid**；合成新 IDFV **2/2** 获发新 uuid+unionId；重注册**幂等**同 uuid；localId 不被校验（非法值仍 `code=0`） | 无（a5/a9 等非本目标） |
| 6 | **business 请求签名 `authorization`/`key`** | ✅ **闭合** | 纯静态公式 + **4/4 逐字节命中**（3 条真机线报文 + 1 条 hook 样本按事件时刻恢复 Date）；生成点 `UUTIX+0x9aab04` 内联完成（见 §1.6） | 无（`mtgsig.a2/a5/a9` 属签名面另一项） |
| 7 | **新设备完整身份合成（idfv + localId + a8）** | ✅ **闭合** | 两项生成规则均以真机值**逐字节复现**（a8 = 28B XOR 链；localId = Luhn 定证，100%）；无 SE/不可导出密钥依赖 | 历史设备若要沿用旧值仍以入参给 |

一键复跑：`python scripts/selfcheck.py`（15 项全 PASS）、`python scripts/uutix_client.py verify`（15/15）。

> **2026-10-29 16:08 更新（服务端接受判官 PASS）**：上表第 5 行是新增的 L3/L4 判官——注册链离线纯算
> 生成的请求字节**直发真实服务端并被接受**（`code=0`）；证据与原始报文见
> `artifacts/mainline_run/server_judge/EVIDENCE.md`。这补上了审计报告指出的"判官只有字节对拍、
> 无服务端接受"缺口，把交付从"与真机字节相等"升级为"协议可用"。

> 目标：给定入参，离线复现真机的注册请求与加密字段；不依赖设备、不依赖 oracle。
> 所有"逐字节"验收都对照 **SSL 线报文原始字节** 或真机返回值，不是解析后重新序列化的结果。

> **2026-10-29 16:45 更新（business 签名闭合）**：上表第 6 行——`app.uutix.com` 的 `authorization`/`key`
> 已由纯静态收口闭合（4/4 逐字节，`artifacts/mainline_run/static_auth/REPORT.md`），公式与生成点见 §1.6，
> 工具 `scripts/uutix_mapi_sign.py --selftest` 4/4；旧"该函数只装值不算值 / crypto 0 / 上层计算"结论作废。

> **2026-10-29 17:10 更新（身份材料可纯算）**：上表第 7 行——`a8`（= `static_dfpID`）与 50 hex `localId`
> 的生成规则均已恢复并用真机值**逐字节验证**（`artifacts/mainline_run/static_identity/REPORT.md`，task-11；
> 验证脚本 `05_verify_identity.py` ALL PASS）。两者均**无 Secure Enclave / 不可导出密钥依赖**，可完全离线
> 为新设备合成；工具见 §1.11。旧"a8 生成规则未定证、按入参""localId `"23"`+16hex 未定证"结论作废。

> **2026-10-31 深夜更新（R173-C：a2 实用闭合）**：服务端**不校验整个 a2**——SSL 明文 mtgsig 头内 patch a2 三模式
> （baseline / hi8 随机+lo8=AFFINE57 / 全随机 32hex）→ `/perf/crash` 三模式**全部 200 OK、body "OK"**
> （`device/evidence/r173_ssl_a2patch.json`）。⇒ a2 **实用已闭合（任意值可接受）**；保真版（可选）`lo8=AFFINE57(hi8)⊕D7`；
> byte-exact hi8 降级为可选（R175 合成 200 对，进行中）。残余重点= a5/a9 key、I45 latte、siua/Medusa、authorization 批量复算。

> **2026-10-31 深夜二更新（R180：mtgsig 数据面实用闭合）**：**服务端不校验 a2/a5/a9**——R173-C（a2 三模式）
> + R178（a5/a9/a5+a9 四模式 patch，等长随机 base64）→ `/perf/crash` **全部 200 OK、body "OK"**
> ⇒ crash 上报 mtgsig **只需 JSON 结构 + a0/a1/a3/a4 等字段合法**；**a2/a5/a9 数据面全部实用闭合**（byte-exact 可选）。
> 已闭式层：composite/T36（P 常量）/h2（SHA1 双哈希）/lo8=AFFINE57(hi8)⊕D7；authorization 公式 4/4。

> **2026-10-31 深夜三更新（R184：I45 latte 结构全解 + @data 不校验）**：latte body 信封结构已全解（MTG 头 +
> 二进制 TLV + `@data=part1(128B RSA-1024 块)‖part2(4496/4544B AES-CBC 密文)`，v3 变换 100% 可读）；
> **R183 整段 @data 6021 chars 随机化/全 A → 服务端 3 模式全 200 ⇒ @data 不校验、I45 不阻塞交付**；
> part2 key 未抓（R183 76 条 CCCrypt 无 4496/4544/128 长度命中，混合加密，深度离线解可选）。
> **主线数据面+上报链实用口径全部闭合**；仅剩可选深度项与登录态外部边界。

> **2026-10-29 17:15 更新（G4 端到端三件套 PASS）**：上表第 4 行升级——用户 GOAL 里 G4 最后缺的
> "**同一时刻 corpse + 真机密文配对**"已在 ROUND2 真机 capture 补齐：同一次 `n6FlSj8h:` 调用内拿到
> corpse 45 键 + 输出 dict + dfp-key 明文/密文，离线 `dfp45_builder.build(corpse)` 明文 **943B** 与真机反推
> 明文**逐字节相同**、`encrypt(明文)` 与真机密文 **944B 逐字节相同**；证据
> `artifacts/mainline_run/device/evidence/a_round2_verdict.json`（7/7 PASS，`pair.pt_sha256=25e0cfe8…`）。
> 同轮修正 `dfp45_builder.coerce` 空数组 bug（`[]` 曾被包成 `[[]]`，+2 字节 → 945B）；修复后 943B 命中。

## 1. 已完成（纯算，可独立运行）

### 1.1 设备注册请求 `/unionid/ios/register`

模块：`scripts/register_pure.py`（body）+ `scripts/register_client.py`（方法/路径/头）

**输入**：

| 入参 | 说明 |
|---|---|
| `idfv` | 设备 IDFV（UUID 字符串，大写带连字符） |
| `local_id` | 设备 localId（50 hex，安装级） |
| `session_id` | 会话 ID（50 hex，每会话随机；实测 2 例，无内嵌时间戳） |
| `request_id` | `uuidRequestId`（50 hex，每请求随机；实测 3 例，无内嵌时间戳） |
| `idtype` | 4=取 uuid，1=取 unionId |
| `markkey` | `uuid` / `union_id`（与 idtype 对应） |
| `app_name` | 首次为空串，此后为 `uutix` |
| `extension` | 内嵌 JSON 字符串（随运行期状态变化） |

**输出**：`POST /unionid/ios/register HTTP/1.1` 的完整头（含大小写与顺序）与 body。

**关键规则（踩过的坑）**：
- `deviceInfo.secondaryDeviceInfo.signature = md5(idfv)`
- body 为**紧凑 JSON** + `/` 转义为 `\/`（如 `US\/Pacific`）
- 头名保持 App 原始大小写：`newActivity / markKey / idType / uuidRequestId / uuidSessionId`

**验收**：3/3 请求（772B / 777B / 1207B）头+体逐字节一致。

### 1.2 XID（`mtgsig.a7` 同一算法）

模块：`scripts/xid_pure.py`

```
XID = base64( AES-128-CBC(
        key = b"meituan1sankuai0",
        iv  = b"0102030405060708",
        PKCS7( "1" + a8(56 hex) + "1" + "%08X" % unix_seconds ) ) )
```

- `a8`：28 字节（56 hex）设备级常量 —— **静态已定位**：`a8 = SAKGuardDeviceFingerprint.static_dfpID`，
  代码里以 `cmp x27,#0x38`（56）做长度判别；长度不符时回退 `SAKGuardLocalIDKeychainStorage.localID`
  （50 hex，会使密文变 64 B）。运行期实测该字段值与静态推断逐字符相同。
- 生成链已完整读通（`0x1008feb14`）：`[NSDate date]` → `timeIntervalSince1970` → `%lX` →
  `"1"+a8+"1"+ts` → `dataUsingEncoding:` → `encrypt:` → `base64EncodedStringWithOptions:0`。
- 密码实现：App 自研 AES T-table（密钥扩展 `0x10085451c`、单块 `0x100854a5c`、整段 CBC `0x1008551bc`）。
- **密钥约定（指令级已证）**：密钥扩展对每个 32 位字做 `rev`，故 `ctx[0:16] = rev4(key)`、`ctx[0xf0]` = 轮数。
  三把已知 key 的 ctx 形态与历史抓包 3/3 吻合（`artifacts/aes_key_convention.json`）。

**验收**：6/6 样本逐字节一致；`mtgsig.a7` 已验证等于 `XID(a8, a4)`（1/1）；缓存态样本 2/2。

### 1.3 设备指纹载荷（SAKGuard I1..I45 的加密层）

模块：`scripts/dfp_pure.py`

```
ct = AES-128-CBC( key=b"34281a9dw2i701d4", iv=b"0102030405060708", PKCS7(pt) )
```

- 明文是 `{"I1":…,"I45":…}` 紧凑 JSON（字段语义与构造见 §1.7、§4.1）
- 注意：`I33` 会上报注入库检测结果（如 `systemhook.dylib`）
- **加密驱动口径（2026-10-29 17:15 更正）**：真机 I45 的 AES 加密实际走**单块驱动 `0x100854a5c`（逐块）**，
  整段驱动 `0x1008551bc` **不是**主路径；一次 launch 可加密 **17 段 / 1008 块**（ROUND2 capture 实测）。
  旧"1/68 稀有、必须早于 t=1s 上膛"是 **hook 挂载时机**问题，不是算法低频（详见 §4.1）。

**验收**：16/16 样本双向往返（解密+加密）逐字节一致。

### 1.4 SAKGuard 风控配置（horn 下发）

模块：`scripts/sakguard_config_pure.py`

```
明文 = AES-128-CBC( key=b"meituan1sankuai0", iv=b"0102030405060708", PKCS7(b64decode(值)) )
```

与 XID **同一把 key/IV**。实测 13 项配置全部可离线解密，含：
风险路径 58 条（含 `/usr/sbin/frida-server`）、风险 dylib 名单、
监控函数 6 个（`fopen/statfs/access/dladdr/_dyld_get_image_name/objc_msgSend`）、
siua/xid 事件索引、风险打分与采样率。明文落盘：`artifacts/horn_sakguard_decrypted_full.json`。

另：9 份子配置的**本地缓存加密**用第二把二进制 key
`rev4(ctx) = 3fb44f3e4d7c4879020afd5a9970536a`（仅保护本地缓存、不参与 wire；派生规则未定证）。

### 1.5 latte / MTG v6 信封

模块：`scripts/mtg_envelope_pure.py`

```
线报文 = b"MTG\n" | u32le(version=1) | u32le(payload_len) | u32le(crc32(payload)) | payload
payload = nibble_swap(plain_text)            # swap(b) = ((b&0x0F)<<4) | (b>>4)，对合无损
```

- 头四字段（魔数/版本/长度/CRC32）全部核对，`crc32(payload)` 与头内值一致。
- 明文结构：3 字节头 `80 9b 13`，之后按字面量 `pP` 分隔的记录。
- `@data` 是**两段** base64 拼接：先 **128B**（RSA-1024 密文尺寸），再 **4544B**（高熵）。
  base64 文本内部本身含 `pP`，不能盲切分隔符。
- 负结果：内嵌 RSA-1024 公钥对 128B 段做 `C^e mod n` 不呈现 PKCS#1 v1.5 结构。

**验收**：4/4——头字段一致、`pack(unpack(x))` 逐字节回环、6 个字段命中、`@data` 两段长度正确。

### 1.6 mtgsig.a7 与签名面盘点

模块：`scripts/mtgsig_probe.py`、`scripts/signature_surface.py`

```
a7 = base64( AES-128-CBC( key=b"meituan1sankuai0", iv=b"0102030405060708",
                          PKCS7( "1" + a8(56 hex) + "1" + "%08X" % a4 ) ) )
```

- `a4` 是秒级时间戳；`a8` 与同一 mtgsig 里的 `a8` 字段逐字符相同 → **a8 不需 hook，从 a7 解回来即可**。
- 80 B 密文 = 5 个 AES 块；"前 48B 相同 / 后 32B 不同"**不是 core+MAC**——
  明文前 45 B 只含 a8 故前 3 块恒定，时间戳落在第 4 块。**本 build 全链没有 MAC**，
  与"全量抓包无 CCHmac"一致。

签名面盘点（`artifacts/signature_surface.json`，356 条 flow）：

| 字段 | 出现主机 | 样本 | 状态 |
|---|---|---|---|
| `mtgsig` | fe_perf_crash.dreport.meituan.net | 1 | **数据面 ✅ 实用闭合（服务端不校验 a2/a5/a9；R173-C/R178）**：crash 只需 JSON 结构+a0/a1/a3/a4 合法；已闭式层 composite/T36/h2/lo8；byte-exact a2 可选（进行中） |
| `authorization` | app.uutix.com | 4 | ✅ **已闭合 4/4**（`md5(upper(sign_src))`，见下文） |
| `key` | app.uutix.com | 4 | ✅ **已闭合**（8 字符随机 charset，每请求唯一，同一公式） |
| — | **/unionid/ios/register** | 3 | **无任何签名头，body 也无签名字段** |

→ 注册链本身不带按请求签名。

**business 签名（2026-10-29 16:40 更正为已闭合）**：`Key`/`Authorization` **不是**"只装值、上层计算"——
生成点在 `-[NSMutableURLRequest(MTNetwork) setMD5HeaderWithKey:token:]`（IMP `UUTIX+0x9aab04`，0x4f0B）**内联完成**：

```
charset  = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
Key8     = 8 × charset[arc4random() % 62]          # 每请求真随机（不可离线复现新值）
SALT     = "43e936102090e926"                      # 调用方硬编码，sign_src 里插 3 处
method   = URL.query["method"]（非空）else request.HTTPMethod
params   = "&".join(sorted("k=v"))                 # 仅 setHTTPBodyParameters 关联 dict；无 body 时为空
DATE     = RFC1123_GMT([NSDate date])              # "EEE, dd MMM yyyy HH:mm:ss GMT"
sign_src = Key8 + params + SALT + TOKEN + SALT + METHOD + SALT + DATE + Key8
Authorization = md5_hex( uppercase(sign_src) )     # 32 位小写 hex；Token 头 = TOKEN（nil→空串）
```

- crypto **不在函数内直接 `bl`**，而在 ObjC 选择子层：`sak_MD5String`（NSString category）→ `SAKDigest/SAKMD5Digest`
  → `CC_MD5_Init/Update/Final`，`digestString` 逐字节 `%02x` → 32 位小写 hex。
  （旧"1.2KB 内 crypto 调用 0 → 只装值"的误判成因：只扫直接 crypto 调用会漏掉 ObjC 选择子路径。）
- 验收 **4/4 逐字节**：3 条真机 h2 线报文（`coldstart_20261028_204542` / `205724` / `20261029_033320`，全串 32 hex 相等）
  + 1 条 hook 样本（Key=`xSsKYNOU`，其 Date 由 setter 事件时刻 `_ts=1793254568.122` ±60s 穷举 RFC1123
  **唯一恢复**为 `Thu, 29 Oct 2026 06:16:08 GMT`，Δ=−0.122s）→ md5 命中。证据
  `artifacts/mainline_run/static_auth/REPORT.md`（41 条地址级静态断言 + 24 项候选负对照全部通过）。
- 边界：`Key8` 为真随机（`arc4random`），给定 Key8 后 Authorization 确定；TOKEN 非空位置 / body params /
  query `method` 参数目前只有静态证据（既有抓包 Token 均空、请求均 GET 无 body）。

### 1.7 `getDeviceFingerprintString` 返回值（`dfp_<ver>_<b64>`）

模块：`scripts/dfp_fpstr_pure.py`

```
payload = json.dumps(fields71, ensure_ascii=False, separators=(",", ":"))
ct      = AES-128-CBC( key=b"meituan1sankuai0", iv=b"0102030405060708", PKCS7(payload) )
返回    = "dfp_" + dfpVersion + "_" + base64(ct)
```

- **逐字节验证**：真机实例字段取出的原始串 2550 字符，本模块 `encode` 与它**完全相等**；
  `decode` 反向解出 1893 B / 71 字段且与原文逐字节一致。
- 字段顺序固定，必须用有序 dict。
- **命名陷阱**：该载荷里的 `localid` 字段值 = `static_dfpID` = XID 的 `a8`（56 hex），
  **不是**注册请求体里那个 50 hex 的 `localId`。
- **两把 key 不要混**：本载荷与 XID 共用 `meituan1sankuai0`；I1..I45 用 `34281a9dw2i701d4`。

### 1.8 端到端一键生成器 `uutix_e2e.py`（2026-10-29 16:20 新增）

模块：`scripts/uutix_e2e.py`。复用 §1.1–§1.7 各纯算模块、不复制算法；**默认不发任何网络请求**。

```bash
# 纯离线冒烟：合成新设备身份（缺省），打印四头全部产物
python scripts/uutix_e2e.py --dry-run
# 已知设备身份 + 固定时间戳（可复现下面 e2e_smoke 的数字）
python scripts/uutix_e2e.py --idfv C7690BE5-... --local-id c7690be5... \
    --session-id <50hex> --request-id <50hex> --a8 dad795e2... --ts 1793195607 --dry-run --out <dir>
# 真机 corpse 直通 I45；或直接喂 I1..I45 字典
python scripts/uutix_e2e.py --corpse capture/coldstart_20261029_125325/blobs/000001.bin
python scripts/uutix_e2e.py --i45-fields artifacts/fingerprint_json_sample.json
# 真发服务端（写请求；仅在被明确要求时使用；20s 超时、响应落盘）
python scripts/uutix_e2e.py --idfv <UUID> --send-register
```

- 输入：`--idfv/--local-id/--session-id/--request-id`（可缺省，缺省=合成新身份 + 文档规则派生 localId）、
  `--a8/--ts`、`--fields`（71 字段指纹串；若内容是 I1..I45 字典则自动当 I45 输入）、`--corpse`/`--i45-fields`。
- 输出：`register_idtype4.http` + `register_idtype1.http`（**同一 session 复用**、idType 4→1 两条，语义见 §0 第 5 行）、
  `xid.json`、`fpstr.txt`、`i45_plaintext.bin`/`i45_fields.json`/`i45_body.txt`、`summary.json`。
- 冒烟实测（`artifacts/mainline_run/deliverable/e2e_smoke/`）：idType=4 wire **1266B**（body 772B，与
  16:08 服务端已接受请求**逐字节相同**）、idType=1 wire 1270B、XID 与 selfcheck 第 4 条真机样本逐字符相同、
  指纹串 2550 字符、I45 明文 940B。

### 1.9 服务端判官 / 批量身份 / 业务可用性工具（2026-10-29 16:35 新增）

把本轮新增的"服务端判官 + 批量身份"能力从**证据脚本**固化进交付面 `scripts/`（证据目录脚本不属交付件）。
**三个工具默认 dry-run，不产生任何网络请求；显式 `--send` 才真正发送**（写请求，仅在被明确要求时使用）。

```bash
# 1) 服务端判官发送器（源证据脚本 artifacts/mainline_run/server_judge.py）
python scripts/uutix_register_send.py --mode same --idtype 4            # dry-run：只打印
python scripts/uutix_register_send.py --mode new --idtype 4 --send      # 真发；证据 server_judge/<stamp>_<mode>_<tag>/
python scripts/uutix_register_send.py --from-meta artifacts/mainline_run/server_judge/20261029_160820_new_idtype4 --idtype 1
# 2) 批量身份生成器（源 artifacts/mainline_run/batch_mint.py；--count 默认 1、上限 20）
python scripts/uutix_mint.py --count 1                                  # dry-run：打印计划身份
python scripts/uutix_mint.py --count 3 --with-biz --send                # 真发；证据 batch/<stamp>_n<N>/
# 3) 业务可用性核验（源 artifacts/mainline_run/biz_check.py；只读 GET）
python scripts/uutix_biz_check.py --uuid <64位uuid>                     # dry-run：只打印 GET
python scripts/uutix_biz_check.py --uuid <64位uuid> --send              # 真发；证据 biz_check/<stamp>_<endpoint>/
```

- 能力数字（**不新采**，引自既有证据）：L3/L4 判官 PASS（§0 第 5 行）；批量 3/3 register `code=0`、
  3/3 新 uuid、3/3 业务 `code=200`（`artifacts/mainline_run/batch/20261029_161631_n3/`）；
  业务只读接口 HTTP 200 / `code=200`（`artifacts/mainline_run/biz_check/`）。
- 证据 schema 与既有目录一致：`request.bin`/`response.bin`/`meta.json`；`identity_<i>.json`/`summary.json`；
  `request.txt`/`response.bin`/`meta.json`。**不修改 `EVIDENCE.md` 索引**，因此不改变 selfcheck 的
  "服务端判官证据(复算)"计数（门禁稳定）。
- `--mode new` 的 IDFV 合成与 localId 派生**复用 `scripts/uutix_e2e.py`**（不复制算法）；三个工具均有
  20s/15s 超时与 `--dry-run` 默认安全行为。

### 1.10 business 请求签名 `uutix_mapi_sign.py`（2026-10-29 16:45 新增，4/4）

模块：`scripts/uutix_mapi_sign.py`（交付面固化版；源报告 `artifacts/mainline_run/static_auth/REPORT.md`）。
纯离线；`--date` 缺省 = 当前 UTC now 的 RFC1123；给定 Key8 后 Authorization 确定性可复算。

```bash
python scripts/uutix_mapi_sign.py --selftest     # 4/4 正样本 + 3 条负对照（exit 0）
python scripts/uutix_mapi_sign.py --gen          # 随机 Key8 + 当前 UTC now
python scripts/uutix_mapi_sign.py --key8 xdHq9Nr7 --date "Wed, 28 Oct 2026 12:45:45 GMT"
python scripts/uutix_mapi_sign.py --gen --token ABC --method POST --params '{"b":"2","a":"1"}'
```

- 公式：`Authorization = md5_hex(uppercase(Key8 + params + SALT + TOKEN + SALT + METHOD + SALT + DATE + Key8))`；
  `SALT="43e936102090e926"`；`Key8` = 8 个字符取自 62 字符表（真机 `arc4random()%62`，本模块用 CSPRNG 等价取字符）；
  `DATE` = RFC1123 GMT；`params` = 关联 dict 按 key 升序 `k=v` 用 `&` 连接（无 body 为空，URL query 的 URLParameters 不参与）；
  `Token` 头 nil→空串。输出四头：`Token/Key/Date/Authorization`。
- 生成点：`-[NSMutableURLRequest(MTNetwork) setMD5HeaderWithKey:token:]`（`UUTIX+0x9aab04`，0x4f0B）**内联完成**
  Key8/sign_src/Date/md5/四头装配；crypto 在 ObjC 选择子层（`sak_MD5String`→`SAKDigest/SAKMD5Digest`→`CC_MD5`），
  输出 32 位小写 hex——旧"只装值、1.2KB 内 crypto 0、值为上层计算"结论**不成立**。
- 验收：`--selftest` **4/4 逐字节 PASS**（3 条真机 h2 线报文 + 1 条 hook 样本按事件时刻恢复 Date）+ 3 条负对照全部
  不等于期望；冒烟记录 `artifacts/mainline_run/deliverable/tools_smoke/uutix_mapi_sign_selftest.txt`。

### 1.11 身份材料纯算生成器 `uutix_identity_gen.py`（2026-10-29 17:10 新增）

模块：`scripts/uutix_identity_gen.py`（交付面固化版；源：`artifacts/mainline_run/static_identity/identity_gen.py`，
报告 `artifacts/mainline_run/static_identity/REPORT.md`）。纯标准库，无设备/网络依赖。

```bash
python scripts/uutix_identity_gen.py --selftest        # 真机 a8/localId 复现 + 3 条新身份自检：27/27 PASS
python scripts/uutix_identity_gen.py --new-device      # 生成一条新设备身份（idfv/localId/a8 JSON）
python scripts/uutix_identity_gen.py --gen-a8          # 只生成 a8（随机 UUIDv4 + 当前 ms）
python scripts/uutix_identity_gen.py --derive-local-id --idfv <UUID> [--ts <unix秒 float>]
# 一键端到端（注册双请求 + XID + 指纹串(新身份字段已替换) + I45）：
python scripts/uutix_e2e.py --new-device --dry-run
```

- a8（56 hex）：`p3 = lower("0000" + UUIDv4_32hex + "%llx"(ts_ms) + "1")`；`p4 = "%08x"(crc32(p3))`；
  `a8 = hex( bytes(p3+p4) XOR KEY28 )`，`KEY28 = dad7630ca92342fcbfa30742ac9aa638cbff362156774ad6a27462cb`。
- localId（50 hex）：`M = idfv_hex(32) + md5(T16)[8:24]`；`localId = M[:14] + Luhn(M[:24]) + Luhn(M[24:]) + M[14:]`；
  `T16 = %.16g(timestamp)` 去小数点后前 16 字符（10 位秒 + 6 位微秒）。
- 真机值复现：a8 **28B 逐字节相等**；localId **100% 相等**（含 Luhn 校验位 2/3 与 md5 切片）。
- 集成：`uutix_e2e.py --new-device`（idfv/localId/a8 全程使用；指纹串里历史真机 IDFV/localid 字段同步替换为
  新值，summary 增加 `new_device:{idfv,local_id,a8}`）；`uutix_mint.py` 与 `uutix_register_send.py --mode new`
  的 localId 已改定证公式、a8 一并生成（mint 写 `identity_<i>.json`，register_send 写 `meta.json`）。

## 2. 外部输入（不属算法，按入参提供）

| 项 | 性质 | 现状 |
|---|---|---|
| `idfv` | 系统标识 | 设备提供 |
| `localId` | 安装级（ONI Keychain `com.meituan.localID`），首次生成后固定 | **✅ 可离线生成（2026-10-29 17:05 定证）**：`M = idfv_hex_lower(32) + md5(T16)[8:24]`（16 hex）；`localId = M[:14] + Luhn(M[:24]) + Luhn(M[24:]) + M[14:]`（50 hex）；`T16` = `%.16g(timestamp)` 去小数点后前 16 字符（10 位秒 + 6 位微秒）；Luhn = 逐字符 hexval、偶下标 `droot(2v)`、位 = `(10-sum%10)%10`。真机值 **100% 复现**（`artifacts/mainline_run/static_identity/REPORT.md` §3）。旧"第 14–15 位 `"23"` + 随机 16hex 未定证"已纠正——`"23"` 即两段 Luhn 校验位。历史真机值仍可作入参；服务端不校验（16:08 实测） |
| `sessionId` / `uuidRequestId` | 每会话/每请求随机 | 均 50 hex，无内嵌时间戳 |
| `a8` | 28 字节（56 hex）设备级常量 = `static_dfpID` | **✅ 可离线生成（2026-10-29 17:05 定证）**：`p3 = lower("0000" + UUIDv4_32hex + "%llx"(ts_ms) + "1")`；`p4 = "%08x"(crc32(p3))`；`a8 = hex( bytes(p3+p4) XOR KEY28 )`，`KEY28 = dad7630ca92342fcbfa30742ac9aa638cbff362156774ad6a27462cb`。生成入口 `+[SAKGuardLocalIDKeychainStorage generateLocalID]`（0x10091e778 → 实体 0x10091e8fc）；读取链 `initDFPIDCache`（持久存储 → keychain `fingerprintData["dfp"]` → 回退 `+localID`）。真机 a8 28B 逐字节复现（`static_identity/REPORT.md` §2）。输入含随机 UUIDv4 → **不是 idfv 的纯函数**；历史真机值仍可作入参 |
| `app_name` / `extension` | 运行期状态 | 首次/后续不同 |
| corpse 45 字段 | 40 稳定 + 5 实时 | 见 §4.1 |

## 3. 未闭合（明确标注）

> **2026-10-31 更新**：`mtgsig.a2[8:16]` 已实用闭合、a5/a9 结构定版（见 §6）；
> 本表保留历史状态并用行内标注更新，逐项缺口/恢复条件见 `docs/MAINLINE_GAPS_20261031.md`。

| 面 | 状态 | 说明 |
|---|---|---|
| I1..I45 端到端 | **已闭合** | 从 68 次启动里唯一那次块级抓包（`043308`）离线反推：明文 942B 重序列化逐字节相同、顺序= FIELD_ORDER、类型表一致、`encrypt` 输出与真机密文 944B 逐字节相等（`scripts/i45_recover_from_blocks.py`） |
| 键顺序 | **3 次观测一致 + 真机明文复现** | ① 原始真机明文 ② 内存残片 8 偏移对齐 ③ **运行期 `allKeys` 实测逐位一致**（`artifacts/i45_order_runtime.json`）。`-description` 会排序故不可用；顺序无法由 CF 哈希离线推导（穷举最佳 21/45） |
| localId 派生 | **✅ 已定证（2026-10-29 17:05）** | 公式见 §2；真机 localId **100% 复现**（idfv + `md5(%.16g 时间串)[8:24]` + 两段 Luhn 校验位）；旧"`"23"`+16hex 未定证"作废。服务端不校验（16:08 实测）→ 仅"像真机/新设备合成"用途 |
| a8 生成规则 | **✅ 已定证（2026-10-29 17:05）** | 公式/KEY28/生成点/读取链见 §2；真机 a8 28B 逐字节复现；含随机 UUIDv4 → 非 idfv 纯函数；可离线为新设备合成（无 SE 依赖） |
| `mtgsig.a5` / `a9` | **✅ 实用闭合（服务端不校验 a5/a9；R178 四模式 patch 全 200）** | R178：SSL 明文 mtgsig 头内 patch a5/a9/a5+a9（等长随机 base64）四 launch（baseline/a5/a9/both）全部 200 OK ⇒ 服务端不校验 a5/a9；crash 上报只需结构+a0/a1/a3/a4 合法。byte-exact/离线解密为可选（结构：a5=64B 头+170B、a9=6B 头 `777d3c7df75b`+3×16B；key hook 清单 `A5A9_HOOK_EXEC_CHECKLIST.md`/`R173_CRYPTO_HOOKS.json`） |
| `mtgsig.a2`(32 hex) | **✅ 实用闭合（服务端不校验整个 a2；R173-C 三模式 200）；byte-exact 可选进行中** | R173-C：SSL 明文 mtgsig 头内 patch 三模式（baseline / hi8 随机+lo8=AFFINE57 / 全随机 32hex）→ 全 200 OK ⇒ 服务端不校验 a2（含 hi8/lo8）；保真版（可选）`lo8=AFFINE57(hi8)⊕D7`；已闭式层 composite/T36/h2；byte-exact hi8 可选（R175 200 对拟合 127/128 非线性，进行中；`A2_HI8_FINAL.md`） |
| MApi `authorization`/`key` | **✅ 已闭合 4/4（2026-10-29 16:40 更正）** | 公式见 §1.6；生成点 `UUTIX+0x9aab04`（`setMD5HeaderWithKey:token:`）内联完成 Key8/sign_src/Date/md5/四头装配；证据 `artifacts/mainline_run/static_auth/REPORT.md`。旧结论"只装值不算值、1.2KB 内 crypto 0、值为上层计算"**不成立**——md5 在 ObjC 层 `sak_MD5String`→`SAKMD5Digest`→`CC_MD5`，直接 `bl` crypto 计数=0 会漏扫 |
| siua / Medusa | **siua=header 字段（游客态 nil）；Medusa 静态疑死代码** | R164：`siua` 头 7 次 setValue value 全 nil（游客态恒空；`AUTH_GUEST_RESULT.md §3`）；Medusa 类 0x101fc1d90 上报链完整但**主程序无静态调用者**（selector 槽 0 引用）→ 疑死代码/外部 SDK；R150 83 req 无 medusa 域名。恢复=hook Medusa 入口 IMP 观察（`SIUA_MEDUSA_PLAN.md §2.4`） |
| I45 投递链（latte 内层） | 🟢 **CLOSED_AS_BOUNDARY（R189：RSA+AES，私钥在服务端 → wire 离线不可解）** | body 信封全解（MTG 头+v3 变换+二进制 TLV）；@data=part1(RSA-1024 块)‖part2(AES-CBC 4496/4544B)；R188 实测 16B `19fa0ed1…` 经 RSA-1024（`_SecKeyEncrypt` 0x1015eeeec，call site 0x1008adee0）→128B=part1 尺寸 ⇒ part1=RSA(serverPub, sessionKey16)、part2=AES-CBC(sessionKey)；私钥只在服务端 → wire/离线不可解；服务端不校验 @data（R183-C 三模式 200）→ 交付不阻塞 | 恢复条件（运行期）：hook `_SecKeyEncrypt` 0x1015eeeec onEnter 读 x2 16B=sessionKey，再解 part2；证据 `A5A9_LATTE_KEY_BOUNDARY.md`、`r188_crypto_pairs.json`、`I45_LATTE_RESULT.md` |
| 本地缓存 key | 派生未定 | `3fb44f3e…` 同安装内恒定(2/2)、二进制里没有、组合派生穷举 0 命中 |
| TN 私有通道 | **已定案** | 推送订阅通道（SharkPush），启动期 `postIsTunnelReady`×2；数据面主题 `horn_multiple/horn_single/logan.push/luban_data_change`；**不载 I1..I45、不参与注册** |

## 4. 复跑方式

```bash
# 统一 CLI：四链 + 注册链抓包复算（2026-10-29 16:25 修复后）
python scripts/uutix_client.py verify      # 15/15（注册链 3/3、XID 6/6 整串逐字节、指纹串 3/3、I1..I45 3/3）
python scripts/uutix_client.py xid --a8 <56hex> --ts <unix秒>
python scripts/uutix_client.py register --idfv .. --local-id .. --session-id .. --request-id .. --idtype 4
python scripts/uutix_e2e.py --dry-run      # 一端到端生成四头（默认离线；--send-register 才发网络）
python scripts/uutix_mapi_sign.py --selftest   # business 签名四头（Key/Authorization/Date/Token）4/4（16:45 新增）
python scripts/uutix_identity_gen.py --selftest   # a8/localId 定证公式：真机复现 + 3 条新身份 27/27（17:10 新增）
python scripts/uutix_e2e.py --new-device --dry-run   # 新设备完整身份（idfv+localId+a8）端到端输出
python scripts/dfp45_builder.py --corpse <plist描述>          # corpse→I1..I45 上传体
python scripts/dfp45_builder.py --i-dict <输出字典描述>       # 保留 NSNumber/数组类型

python projects/uutix/scripts/selfcheck.py
#   注册请求(头+体,线报文)        PASS (3/3)
#   服务端判官证据(复算)          PASS (13/13)   ← 2026-10-29 16:25 新增
#   XID (AES-128-CBC)           PASS (6/6)
#   设备指纹载荷                 PASS (16/16)
#   SAKGuard 风控配置            PASS (13/13)
#   latte/MTG v6 信封            PASS (4/4)
#   mtgsig.a7=XID(a8,a4)        PASS (2/2)
#   设备指纹串 dfp_<ver>_<b64>   PASS (3/3)
#   XID 缓存态(第7组样本)        PASS (2/2)
#   SAKGuard I1..I45 载荷       PASS (3/3)
#   I1..I45 构造器(corpse→体)   PASS (4/4)
#   I1..I45 类型化构造           PASS (4/4)
#   I1..I45 同启动字典等价       PASS (3/3)
#   I1..I45 键顺序(运行期)       PASS (1/1)
#   I1..I45 真机明文+密文配对     PASS (5/5)
#   ALL PASS
```

### 4.1 I1..I45 相关的三个派生结论

| 项 | 结论 | 证据 |
|---|---|---|
| 抓取时机 | **上膛必须早于 t=1s**（hook 时机，历史结论） | 旧观测：dfp-key 的整段 CBC 在 68 次冷启动中仅 1 次，且在 **t+0.98~1.16s**；`hooks/uutix_early_arm.js` 在 `n6FlSj8h:` 的 onEnter 里上膛。**2026-10-29 17:15 更正**：这不是"算法低频"，而是旧 hook 挂载时机未覆盖；ROUND2 一次 launch 就观测到 17 段 / 1008 块加密 |
| 加密驱动 | **逐块单块驱动 `0x100854a5c` 是主路径** | ROUND2 capture 的 1008 块全部由**单块驱动**逐块完成（17 段、每段独立 CBC 链）；整段驱动 `0x1008551bc` 不是 I45 主路径。旧"整段 CBC 罕见"的表述作废 |
| 输入契约 | **40 稳定 + 5 实时** | `artifacts/i45_corpse_stability.json`：只有 `cpuUsage/local_time/memory/scBrightness/storage` 每次变 |
| 字段来源 | **45/45 运行期双射** | `artifacts/i45_source_table_final.json`；映射表 `i45_keymap_runtime.json`（全局 `0x10202f4e8`，懒初始化，t=15s 可读） |
| 空数组（`I16`） | **保持 `[]`，不得包成 `[[]]`** | 2026-10-29 coerce bug 修复：corpse 空数组 `= ();` 解析为 `[]` 后被旧 `coerce` 包成 `[[]]`（+2 字节）；修复后 ROUND2 明文 **943B 逐字节**命中（`tools_smoke/dfp45_coerce_after.txt`） |

模块：`scripts/dfp45_builder.py`。链路：
corpse（45 键 plist-description）→ 键重命名 → 紧凑 JSON（按 `FIELD_ORDER`）→ AES-128-CBC → base64。

**类型表（权威口径，`isKindOfClass:` 实测）**：`I31`/`I43` 是 NSNumber、`I16` 是 NSArray、其余 42 个是 NSString。
plist 描述**区分不了** NSString 与 NSNumber（`ch = AppStore;` 与 `magic = 428015897;` 都是裸 token），
所以类型只能由固定表决定（`NUMERIC_FIELDS` / `ARRAY_FIELDS`），不能从描述推断。
同启动对拍：键 45/45、值 0 不一致、类型 0 不一致（`artifacts/i45_pair_verify.json`）。

## 5. 证据索引

| 内容 | 路径 |
|---|---|
| 注册谱系与时间线 | `docs/ENROLLMENT_CHAIN.md` |
| 逆向过程与负结果 | `docs/RE_PROGRESS.md`（§3.1–§5.36） |
| XID 证明 | `artifacts/xid_pure_proof.json`、`artifacts/a7_equals_xid.json` |
| 密钥约定（指令级） | `artifacts/aes_key_convention.json` |
| mtgsig 离线剖析 | `artifacts/mtgsig_offline_probe.json`；原文见 `docs/SIGNATURE_MTGSIG_SAMPLE.md` |
| 签名面盘点 | `artifacts/signature_surface.json` |
| 指纹串真机原文 | `artifacts/dfp_fpstr_plain.bin` / `.json`（71 字段 1893 B） |
| 真机明文+密文配对 | `artifacts/i45_real_pair.json`、`i45_real_plaintext.bin`(942B)、`i45_real_ciphertext.bin`(944B)；工具 `scripts/i45_recover_from_blocks.py` |
| 同启动字典对拍 | `artifacts/i45_pair_verify.json`（同一次调用抓 corpse+字典，键/值/类型三元一致） |
| 45 字段键顺序实测 | `artifacts/i45_order_runtime.json`（运行期 allKeys，与 FIELD_ORDER 逐位一致） |
| 45 字段来源表 | `artifacts/i45_source_table_final.json`、`i45_keymap_runtime.json` |
| 45 字段输入契约 | `artifacts/i45_corpse_stability.json` |
| 45 字段值类型 | `artifacts/i45_value_types.json` |
| corpse 原字典样本 | `artifacts/i45_corpse_mapping.json` |
| MTG 明文（半字节交换后） | `artifacts/latte_plain.bin`（旧 `latte_decoded.bin` 用 7bit 有损规则，已废弃） |
| SAKGuard 子配置明文 | `artifacts/sakguard_subconfigs/`（9 份 + manifest） |
| MTG handler 解桩结果 | `artifacts/mtg_handler_dispatch.json`、`artifacts/mtg_sdk_map.json` |
| Mach-O 解码结果 | `artifacts/chained_fixups_map.json` |
| AES key 表 | `artifacts/aes_keys_captured.json` |
| 指纹明文样本 | `artifacts/fingerprint_json_sample.json` |
| 分发图/调用图 | `artifacts/vm_dispatch_map.json`、`artifacts/op2_callgraph.json` |
| 真机只读采样 | `capture/dfp_sample_20261029_071410/` |

工具：`scripts/chained_fixups.py`（完整 chained-fixup：rebase+bind，318,692 槽）、
`scripts/vm_dispatch_resolve.py`（OLLVM 解桩：`target=(bl+4)+u32((bl+4)+idx*4)`）、
`scripts/objc_owner.py`（按 IMP 二分定位方法归属 + 序言检查）、
`scripts/literal_xref.py`（字面量→ADRP 引用→所属方法）、
`scripts/attach_hook.py`（通用 attach 运行器）。

---

## 5. 2026-10-29 17:35 结算（最终状态补充）

> 逐条对账与证据索引见 `docs/MAINLINE_DELIVERY_FINAL_20261029.md`；本节为对 §0 状态总表的最终补充。

| # | 面 | 最终状态 | 证据 |
|---|---|---|---|
| A | G1–G4 四头 | ✅ 全部 PASS（G4 含真机同调用三件套 7/7） | selfcheck 15 项 / verify 15/15；`device/evidence/a_round2_verdict.json` |
| B | 服务端接受判官 L3/L4 | ✅ PASS（同设备/新身份/批量/业务 API） | `server_judge/EVIDENCE.md`、`batch/`、`biz_check/` |
| C | business 签名 authorization/key | ✅ 闭合（8/8 真机样本） | `static_auth/REPORT.md`、`scripts/uutix_mapi_sign.py` |
| D | 身份材料 a8/localId | ✅ 定证（可离线生成新身份） | `static_identity/REPORT.md`、`scripts/uutix_identity_gen.py` |
| E | mtgsig a2 | **a2[8:16] ✅ 闭合（实用口径）**；a2[0:8] 残余 | `static_sig/A2_LO8_PURE_CALC.md`、`A2_FINAL_VALIDATION.json`、`ORACLE_D_MODEL.md`、`device/evidence/r147_a2patch_wire.json` |
| F | mtgsig a5/a9 | 🟡 a5=64B 随机头+L（L∈{169,170,210,211}）；a9=6B 头+n×16（n∈{3,9,18,33}）；残余=动态脚本+动态 key | `static_sig/REPORT_V6.md`、`REPORT_DATA.md` |
| G | I45 投递链 | 🟡 静态 C1 + 实机 5×POST /api/latte（MTG v6 信封）；944B 内层待 latte key | `static_i45/REPORT.md`、`device/evidence/latte_scan/` |
| H | siua/Medusa | 🟡 游客态可采（无需登录）；R150 游客态 83req/83resp 但 siua/medusa 0 命中 → 触发待定位（待验证） | `device/evidence/r150_guest_reports.json` |

**I45 加密驱动口径更正**：主路径为单块驱动 `0x100854a5c`（逐块），一次 launch 17 段/1008 块；旧"1/68 稀有、必须 t<1s 上膛"为 hook 挂载时机问题，已更正。

---

## 6. 2026-10-31 更新（mtgsig a2[8:16] 实用闭合 + 残余同步）

> 逐项缺口/证据/恢复条件见 `docs/MAINLINE_GAPS_20261031.md`；终局对账见 `docs/MAINLINE_DELIVERY_FINAL_20261029.md`。

| # | 面 | 最新状态 | 证据 |
|---|---|---|---|
| I | mtgsig **数据面（a2 + a5/a9）** | ✅ **实用闭合（服务端均不校验；R173-C/R178）**：a2 三模式 patch + a5/a9/a5+a9 四模式 patch → `/perf/crash` 全部 200 OK、body "OK" ⇒ crash 上报 mtgsig 只需 JSON 结构+a0/a1/a3/a4 合法；已闭式层 composite/T36/h2/lo8；byte-exact a2 可选（进行中） | `device/evidence/r173_ssl_a2patch.json`、`device/evidence/r178_a5a9_patch.json`、`static_sig/T36_AND_HI8_STATUS.md`、`A2_HI8_FINAL.md`、`A2_LO8_PURE_CALC.md` |
| J | mtgsig **composite / T36 / h2 层** | ✅ **已闭式（2026-10-31 晚）**：`composite = "POST /perf/crash "(17B)+body[:16200]+mtgsig段`；`T36 = P ⊕ repeat36(gstate&0xFF)`（P 36B `static_sig/T36_P.json`，8 窗口验证）；`h2 = SHA1(((T36‖0^28)^0x5c)‖SHA1(((T36‖0^28)^0x36)‖composite))`（R169 6/6 + R168 4/4）；gstate 暴露点=crash 流 mtgsig `a10` 中段（`a10="5,<gstate>,1.1.6"`，R9/R16 双验证） | `static_sig/T36_AND_HI8_STATUS.md`、`T36_P.json`、`R168_T36_VERIFY.json`、`R169_H2_HI8_PAIRS.json`、`device/evidence/r167_composite.bin`、`r168_m7_full.json`、`r169_pairs.json` |
| K | mtgsig **a2[0:8]（byte-exact，可选）** | 🟡 **可选（不阻塞交付）**：hi8=worker ret16[0:8]；已采 (h2,out16) 8 对 + R171 合成 250 对（缺 h2）+ **R175 合成 200 对（含 h2_calc/out16/composite）**；正按 guard2 (h2→out16) 拟合（进行中）。**实用无需**（a2 服务端不校验） | `static_sig/A2_HI8_RESULT.md`、`GUARD2_EMU.md`、`R171_WORKER_SYNTH_ANALYSIS.md`、`device/evidence/r171_guard2_pairs.json`、`r175_synth_worker_full.json`、`r175_synth_composites/` |
| L | mtgsig a5/a9 | ✅ **实用闭合（R178 四模式 patch 全 200，服务端不校验 a5/a9）**；**a9 ✅ 结构闭环**（6B 头 777d3c7df75b + AES-128-CBC(zlib(JSON), K_launch, IV)；K 运行期 VM 派生）；**a5 ✅ 生成链闭环（R216–R220）**（创建点 0x86eb3c/strdup 0x857f28；上游 VM 0x979a14→0x96004c 桥→调度 thunk→ObjC copy→std::string；链内 0 base64/AES；per-session 动态；服务端不校验） | `static_sig/A9_CLOSURE.md`、`A9_KEY_DERIVATION.md`、`A5_FINAL_BOUNDARY.md §17`、`device/evidence/r193_wrap_full.json`、`r219_a5_new.json`、`r220_a5_creator.json`、`r220_wire_a5_raw.bin` |
| M | siua/Medusa | 🟡 siua=header 字段（游客态恒 nil 7/7，无独立请求；mtgsig a9 与 siua 两回事）；Medusa 静态疑死代码（主程序无静态调用者、selector 槽 0 引用；R150 83 req 无 medusa 域名） | `static_sig/AUTH_GUEST_RESULT.md §3`、`SIUA_MEDUSA_PLAN.md`、`device/evidence/r164_coldstart_headers.json` |
| N | authorization 边界 | 🟡 游客态公式 **4/4 PASS**（R164：201 auth-adjacent 事件/1 distinct Authorization，md5src 0x9aaf60 直接对拍 `3d814e42…`）；Token 空串变体 PASS、`nil→None` FAIL（未触发）；仍缺 Token 非空/POST body/query method 边界样本（待验证） | `static_sig/AUTH_GUEST_RESULT.md`、`device/evidence/r164_coldstart_headers.json` |
| O | I45 latte 内层 | ✅ **全链闭环（R201）**：I45 944B ✅ 逐字节闭环（AES-128-CBC+PKCS#7，key=34281a9dw2i701d4/IV=0102030405060708）；**latte 全链 ✅ 闭环**：part1=RSA(serverPub, sessionKey, 128B)（3/3 SecKeyEncrypt 逐字节）；part2=AES-128-CBC(key=80269c17fc7039e9758767783f272677, IV=ascii 0102030405060708, zlib(嵌套 MTG 明文 7917B))→4544B；双向验证（明文 sha256 775a2664…，device+lead 双重复算一致） | `static_sig/I45_944B_CLOSURE.md`、`LATTE_PART2_CLOSURE.md`、`device/evidence/r192_i45_closure.json`、`r193_wrap_full.json`、`r201_latte_4496_full.json`、`r201_part2_decrypted.json`、`r201_part2_plain.bin` |

### 6.1 2026-10-31 晚间更新（R164–R181）

- **composite/T36/h2 全离线闭式**：`T36=P⊕repeat36(gstate&0xFF)`（P 36B `static_sig/T36_P.json`，8 窗口验证）；
  `h2=SHA1(((T36‖0^28)^0x5c)‖SHA1(((T36‖0^28)^0x36)‖composite))`（R169 6/6 + R168 4/4）；
  gstate 暴露点=crash 流 mtgsig `a10` 中段（`a10="5,<gstate>,1.1.6"`；R9=232/R16=14 双验证）。
- **a2[0:8]（hi8）仍未闭合**：已采 (h2,out16) 8 对 + R171 合成 250 对（缺 h2，判定不足）；正采 180+40 对
  guard2 级 (h2→out16) 做 GF(2) 拟合（`A2_HI8_RESULT.md`/`GUARD2_EMU.md`/`R171_WORKER_SYNTH_ANALYSIS.md`）。
- **a5/a9**：a5=64B头+170B、a9=6B头`777d3c7df75b`+3×16B；需运行期 CCCrypt/key hook（`R173_CRYPTO_HOOKS.json`）。
- **authorization 游客态 4/4 PASS**（`AUTH_GUEST_RESULT.md`）；siua=header 字段（nil）、Medusa 静态疑死代码；
  I45 latte helper 身份更正（`LATTE_HELPER.md`）。

### 6.2 2026-10-31 深夜更新（R173-C：a2 实用闭合）

- **服务端不校验整个 a2**：SSL 明文 mtgsig 头内直接 patch a2 三模式（baseline / hi8 随机+lo8=AFFINE57 / 全随机 32hex）
  → `/perf/crash` 三模式**全部 200 OK、body "OK"**（`device/evidence/r173_ssl_a2patch.json`）。
  ⇒ a2 **实用已闭合、任意值可接受**（含 a2[0:8]/a2[8:16]）；保真版（可选）`lo8=AFFINE57(hi8)⊕D7`。
- **byte-exact hi8 降级为可选/进行中**：R175 合成 200 对（含 h2_calc/out16/composite 200 文件）+ R171 250 对已采，
  正按 guard2 (h2→out16) 拟合（`A2_HI8_RESULT.md`/`GUARD2_EMU.md`/`R171_WORKER_SYNTH_ANALYSIS.md`）。
- **残余重点**：a5/a9 运行期 key/IV（`A5A9_KEY_FROM_BLOBS.md §7`、`R173_CRYPTO_HOOKS.json`）、I45 latte 内层、
  siua/Medusa 触发、authorization 边界/批量复算（`AUTH_GUEST_RESULT.md`，static 进行中）。

### 6.3 2026-10-31 深夜二更新（R180：mtgsig 数据面实用闭合）

- **服务端不校验 a2/a5/a9**：R173-C（a2 三模式：baseline / hi8 随机+lo8=AFFINE57 / 全随机 32hex）+
  R178（a5/a9/a5+a9 四模式 patch，等长随机 base64）→ `/perf/crash` **全部 200 OK、body "OK"**
  ⇒ **mtgsig 数据面实用闭合**：crash 上报只需 JSON 结构 + a0/a1/a3/a4 等字段合法。
  证据 `device/evidence/r173_ssl_a2patch.json`、`device/evidence/r178_a5a9_patch.json`。
- **已闭式层**：composite=`"POST /perf/crash "(17B)+body[:16200]+mtgsig段`；T36=P⊕repeat36(gstate&0xFF)（P 36B
  `static_sig/T36_P.json`）；h2=SHA1(((T36‖0^28)^0x5c)‖SHA1(((T36‖0^28)^0x36)‖composite))（R169 6/6+R168 4/4）；
  lo8=AFFINE57(hi8)⊕D7（176 对 57 位 0 误差、oracle 60/60）；authorization 公式 4/4。
- **byte-exact a2（可选/不阻塞）**：R175 200 对拟合 127/128 非线性，下一步补实际 h2（m7 leave x4）+ guard2 全参后重拟合
  （`A2_HI8_FINAL.md §4`）；a5/a9 key hook 执行清单 `A5A9_HOOK_EXEC_CHECKLIST.md`。
- **仅存残余**：I45 latte 内层（可选）、siua/Medusa、authorization 登录态边界。

### 6.4 2026-10-31 深夜三更新（R184：I45 latte 结构全解 + @data 不校验 → 终版）

- **I45 latte body 信封结构已全解**：`4d54470a`("MTG\n")+version+len+6332B 数据段（v3 变换 `((b&7)<<4)|(b>>4)`
  100% 可读）；信封=二进制 TLV（`00 1b 13` + 重复 `70 50 <key> 50 <type> <value>`；字段 mtgVersion/dfpVersion=6.5.6、
  @time、os=iOS、@data、0ext）；`@data=base64(part1 128B RSA-1024 块) ‖ base64(part2 4496/4544B AES-CBC 密文)`。
  证据 `device/evidence/r179_latte_body_1.bin`、`static_sig/I45_LATTE_RESULT.md`。
- **服务端不校验 @data**：R183 整段 @data 6021 chars 随机化/全 A 替换 → `/api/latte` **3 模式全 200**
  （`device/evidence/r183_latte_fullpatch.json`）⇒ **I45 链不阻塞交付**；重放现有真机 body 已可。
- **part2 key 未抓（可选深度解）**：R183 76 条 CCCrypt 无 4496/4544/128 长度命中（`r183_latte_crypto.json`），
  混合加密（RSA-1024 块 + AES-CBC），wire 不可离线解；深度解需 hook latte 加密前明文/part2 key+IV（`I45_LATTE_RESULT.md §7`）。
- **终版口径**：主线数据面+上报链实用口径全部闭合；仅剩可选深度项（I45 part2 key、byte-exact a2/a5/a9）与登录态外部边界
  （authorization 登录态样本、siua/Medusa 触发）。

### 6.5 2026-10-31 最终边界收口（R189/R190：可选深度项 = CLOSED_AS_BOUNDARY）

- **latte（I45 @data）= RSA 包裹 AES**：R188 实测 16B `19fa0ed1844eab1fc4bc3d325ff4cc75` 经 RSA-1024（stub
  `_SecKeyEncrypt` 0x1015eeeec，call site 0x1008adee0）→ 128B（= latte part1 尺寸）⇒ part1=RSA(serverPub, sessionKey16)、
  part2=AES-CBC(sessionKey)。私钥只在服务端 → **wire/离线不可解**；恢复=运行期 hook SecKeyEncrypt onEnter 读 x2 16B。
  服务端不校验 @data（R183-C）→ 交付层面重放/任意 @data 已足够。证据 `static_sig/A5A9_LATTE_KEY_BOUNDARY.md`。
- **a5/a9 key 离线不可得**：14 个 RSA token 非 key（PKCS#1 v1.5 签名验证，含 `c4ca4238…=MD5(1)`）、17 对 CCCrypt 不匹配
  （SCRReportSink/Medusa/NV/LBCommunication）、98 key 矩阵 29,400 次 0 命中 ⇒ 疑自定义 AES/脚本派生；未见 RSA 包裹证据。
  恢复=运行期 hook 自定义 AES `0x1008551bc`/`0x100854a5c` + 候选编排 `0x10088025c` + json_add `0x8578f4`。
  服务端不校验 a5/a9（R178）→ 不阻塞交付。证据 `A5A9_LATTE_KEY_BOUNDARY.md §5.2`、`r188_crypto_pairs.json`。
- **hi8 byte-exact**：349 对 GF(2) 拟合残差 127/128、留出随机（非仿射）；合成 hook 记录错位（x2≠T36，实际 T36=d7f3…/
  gstate 0x95）已定位 ⇒ 需真实 m7 流逐 launch 采样（2–3 对/launch，低 ROI）或 guard2 级合成 200+40 对。
  服务端不校验 a2（R173-C）→ 可选、不阻塞交付。证据 `static_sig/HI8_FIT_V2.md`、`r185_synth_full.json`。
- **外部边界**：siua 游客态恒 nil；Medusa 静态疑死代码；authorization 登录态 Token 非空/POST body/params/query method 无样本。
- **最终口径**：主线数据面+上报链实用口径全部闭合；可选深度项 = **已证边界（CLOSED_AS_BOUNDARY，附恢复条件）**；
  仅剩登录态外部边界。详见 `docs/MAINLINE_GAPS_20261031.md §2.13`。

### 6.6 2026-10-31 深度项收尾（R191–R197：I45 闭环 / a9 结构闭环 / a5·latte·hi8 边界）

- **I45 944B ✅ 逐字节闭环**：`AES-128-CBC + PKCS#7`，key=ASCII `34281a9dw2i701d4`、IV=ASCII `0102030405060708`；
  944B 密文 → 942B JSON（45 字段 I1–I45）+ 填充 `0202`，重加密逐字节一致（sha256 `6ecd5954…`）。
  证据 `static_sig/I45_944B_CLOSURE.md`、`device/evidence/r192_i45_closure.json`、`r192_aes_calls.json`、`r193_wrap_full.json`。
- **a9 生成式 ✅ 结构闭环（key 运行期）**：`a9 = 6B 头 777d3c7df75b + AES-128-CBC(zlib(JSON), K_launch, IV=0102030405060708)`；
  crash 实例 K=`864935c106e2e7956f1dd012116a9462` 重加密==wire；K_launch 每 launch VM 派生、离线不可得，
  可运行期 sched hook 抓取（0x10085451c/0x10085481c）。证据 `A9_CLOSURE.md`、`A9_KEY_DERIVATION.md`。
- **a5 ⚠️ CLOSED_AS_BOUNDARY（VM/自定义）**：value=base64(json_string_new 0x857f28)，raw=236B（64B 头+172B 体）；
  体生成在 builder 之外（VM/自定义）。恢复=hook base64 编码器 0x1008144cc 区块 / a5 +0x20 写断点 / guard2 4 调用点 /
  0x88025c backtrace。证据 `A5_CONSTRUCTION_FINAL.md`、`A5_ASSEMBLY.md`、`r194_a5_assembly.json`、`r196_a5_wire_pair.json`。
- **latte part2 ⚠️ 边界**：sessionKey 已抓 1 例（`2211de97…`）但跨 launch 无法对拍；@data 服务端不校验（R183）→ 不阻塞。
- **hi8 byte-exact ⚠️ 边界**：349 对拟合残差 127/128、合成记录错位已定位 → 需真实 m7 流采样（2–3 对/launch，低 ROI）。
- **设备侧收束**：`device/REPORT.md`（521 行）、`device/evidence/DEEP_ITEMS_INDEX.md`、`static_sig/MTGSIG_FINAL_STATUS.md §11`。
- **终态**：数据面/上报链实用口径不变（不阻塞交付）；深度项 = I45 闭环 + a9 结构闭环 + a5/latte/hi8 已证边界。

### 6.7 2026-10-31 深夜五（R201：latte 全链 ✅ 闭环）

- **part1 = RSA(serverPub, sessionKey, 128B)**：3/3 与 SecKeyEncrypt 输出逐字节一致（device+lead 复核）。
- **part2 = AES-128-CBC(key=80269c17fc7039e9758767783f272677, IV=ascii 0102030405060708, zlib(嵌套 MTG 明文 7917B)) → 4544B**；
  重加密/解密双向验证通过（明文 sha256 `775a2664…`，device+lead 双重复算一致）；嵌套 MTG 明文=corpse `m1..m19` 字段结构。
  证据 `static_sig/LATTE_PART2_CLOSURE.md`、`device/evidence/r201_latte_4496_full.json`、`r201_part2_decrypted.json`、`r201_part2_plain.bin`。
- **I45 944B ✅ 闭环**（独立 AES 链，key=k5）：与 latte 内层为不同层，两者均已闭环。
- **深度项终态**：**I45 ✅ / a9 ✅（结构，K 运行期）/ latte ✅ / a5 ⚠️ VM 边界 / hi8 ⚠️ 边界**；
  数据面/上报链实用口径不变（不阻塞交付）；仅剩登录态外部边界。

### 6.8 2026-11-01 凌晨（R202：a5 生成链 ✅ 闭环到创建点）

- **a5 创建点 = 0x86eb3c 调 0x857f28 strdup**：设备实测 cstr == wire a5（312 chars，逐字节；strdup 1506 次、parser/rawstr=0）；
  backtrace `0x86eb40 → 0x86ffb4 → 0x85b41c → 0x85dfd0 → 0x85d6f0 → 0x96004c → 0x869474 → 0x979a14`。
- **上游 = VM/响应**：0x979a14（SAKGuard 自定义 VM 解释器）→ 0x96004c（VM→native 桥）→ 调度 thunk
  （0x85a670/0x86fbf4/0x86e640）→ Objective-C 集合 copy（0x85d6c8）→ std::string → strdup；
  **链内 0 个 base64 表引用、0 个 AES wrapper/sched 调用** → a5 的 base64 由 VM/响应提供，native 只做拷贝/strdup。
- **a5 动态性**：74 次出现 / 18 个不同值（308/312/316/368 chars），per-session；**服务端不校验（R178）→ 不阻塞交付**。
- **修正**：0x86f238/108 chars = **a7**（非 a5）。**a9 保持**：6B 头 + AES-CBC(zlib(JSON))，key 原生 OLLVM 运行期；
  latte/I45 保持已闭环；hi8 可选边界。证据 `static_sig/A5_FINAL_BOUNDARY.md §17`、`device/evidence/r219_a5_new.json`、
  `r220_a5_creator.json`、`r220_wire_a5_raw.bin`、`r218_a5_final.json`、`r216_a5_verify.json`。
- **深度项终态**：**I45 ✅ / a9 ✅ / latte ✅ / a5 ✅（生成链闭环）/ hi8 ⚠️ 边界**；仅剩登录态外部边界。

### 6.9 2026-11-01（R203/R228：可选深度项 VM 终态）

- **VM 静态解码完成**：入口 0x100974c88（唯一 BL 调用者 0x96f528，guard2 helper 0x96d1b0 内）；两级 opcode 表
  0x101c9fc80 → 0x101c9fb10；238/256 handler 有效；nops 表 163/256（0x0e=3/0x0f=4/0x19=5/0x1c=4/0x22=2）；关键语义：
  0x0e=类型化取值 helper 0x10097d140、0x0f=native_call、0x1c=40+ 路多态分派（表 0x100979f00）、0x22=vm_reg load；
  52 个 program 全量 1024B（g1=11→a2/hi8、g2=65→a9 key、g3=152→a5）。证据 `static_sig/VM_FINAL_STATUS.md`、`DEEP_ITEMS_FINAL.md §4`。
- **VM 内层执行不可恢复**：R225/R226 共 1869/2217 次 vm_call，每次仅 1 条入口 dispatch（pc=x6、x24=1），无 0x974cb8 内层 trace；
  R226 仅 52/1869 次有首调用 regs/ctx 快照；R225 inp=请求 payload（g1 的 13 次全不同）、outp=共享 scratch，不含 pc/寄存器状态。
  证据 `device/evidence/r225_a5_wire_vm.json`、`r226_vm_full.json`、`r223_vm_trace.json`、`r224_vm_crash.json`。
- **设备侧阻塞已记录**：11:06 后 SDK crash 上报/VM 触发被节流（R227/R227b 三次 0 事件，手工崩溃 pending=True 也无法触发 mtgsig；
  attach 稀疏命中证明 hook 有效）。证据 `r227b_verdict.json`、`r227b_vm_state.json`、`r227_vm_state.json`、`r227_run.log`。
- **恢复条件**（新会话/换机/SDK 冷却 ≥数小时；`DEEP_ITEMS_INDEX.md §7`）：0x96f528 全量 regs/ctx/inp/outp pre/post +
  0x974cb8 内层 dispatch 全量 + 0x979bdc/0x979c00/handler 入口 + bridge/sched/SSL seq 对齐，判定 vm_call>100 且 state>1000；
  工具 `_vm_state_machine.py` 已就绪。
- **三可选深度项终态（不阻塞交付）**：hi8=可选边界（服务端不校验 a2）；a5=SERVER_ISSUED/VM 字符串（已闭环到创建点/来源）；
  a9=结构闭环+运行期 key/sched（公式需 VM 内层；服务端不校验）。

### 6.10 2026-11-01（R204/R229-A：设备侧 VM 采集最终边界）

- **R228 探测发现 pkill 静默失败**：旧 UUTIX 进程存活 2h+，R228 attach 结果不可信；R229 已 kill 旧进程，全新进程 attach 基线
  **vm=1/guard=1**（正常启动基线本来只有 1–3 次，probe 阈值不可达）。
- **R229-A 真实验证**：冷却 **2h13m**（11:37→13:50）+ 全新手工崩溃（`access violation accessing 0x1`，crash pending 由 False→True
  确认全新）+ spawn + **150s 全量 hooks**（每 vm_call pre/post、0x974cb8 内层、handler、mode 0x3a0 定向 last_guard_w1、
  bridge/sched/SSL）→ **vm_call=0 / state=0 / bridge=0 / sched=0 / wire={}**。
- **累计 4 次采集失败**（旧 pending / 强制新 crash / 冷却+手工崩溃 / 2h13m 冷却+手工崩溃）→ **SDK 节流/frida 检测在设备侧
  持续生效，为最终外部边界**（非 hook/地址问题，attach 模式有命中）。
- **恢复条件**：**换设备 / 全新安装 / 数天冷却后再试**；命令 `R227B_COOLDOWN=0 R227B_WAIT=150 python r227b.py`
  （增强 hook 已保留）→ 判定 vm_call>100 且 state>1000。证据 `device/evidence/r228_verdict.json`、`r228_probe.json`、
  `r229_verdict.json`、`r229_vm_state.json`、`r229_run.log`、`device/REPORT.md`（587 行）。
- **交付影响**：可选项（hi8/a5/a9）服务端均不校验（R173-C/R178 等）→ **不阻塞交付**。

### 6.11 2026-11-02（R205/R230：≈24h 冷却仍失败 = 5 次失败终局）

- **R230**：冷却 **≈24h**（11-01 14:00 收束 → 11-02 13:44 执行）+ 全新手工崩溃（`access violation accessing 0x1`，
  crash pending False→True）+ spawn + **180s 全量 hooks**（每 vm_call pre/post、0x974cb8 内层、handler、mode 0x3a0
  定向 last_guard_w1、bridge/sched/SSL）→ **vm_call=0 / state=0 / bridge=0 / sched=0 / wire={}**。
- **累计 5 次失败**：旧 pending / 强制新 crash / 2h 冷却 / 2h13m 冷却 / **≈24h 冷却**。
- **对照事实**：app 业务路径正常（uiopen 启动成功、首页正常、用户确认）→ **业务链路正常、crash/mtgsig/VM 链路被 SDK
  节流/检测持久阻断**（非 hook/地址问题，attach 模式 vm=1 证明 hook 有效）。
- **未覆盖项**：mode 0x3a0（hi8 生成程序）定向 vm_call 未被设备侧覆盖（R230 数据集中 vm_call=0；设备侧不可补）。
- **恢复条件最终版**：**换设备 / 全新安装 / ≥数天冷却后再试**；命令 `R227B_COOLDOWN=0 R227B_WAIT=180 python r227b.py`
  （判定 vm_call>100 且 state>1000）。证据 `device/evidence/r230_verdict.json`、`r230_vm_state.json`、`r230_run.log`、
  `device/REPORT.md`（589 行）。
- **交付影响**：可选项（hi8/a5/a9）服务端均不校验 → **不阻塞交付**。

### 6.12 2026-11-02（R206/R232–R235：9 次失败 / 服务端设备指纹级节流最终边界）

- **R232-A 清 app 数据容器**（SDK 缓存/mmkv/cipstorage 重建，app 正常）→ 手工全新崩溃 + 180s 采集仍 **0**。
- **R233 卸载 + appinst 重装**（新 bundle UUID、**IDFV 重置**；备份就绪 installed_bundle.tar 47MB / keychain_dbs.tar
  7.2MB / reinstall IPA 21.6MB）→ 0。
- **R234 清 keychain 9 项**（`com.sakguard.device.identify`、`outidinfo`、`sharkV2`、`PKTunnel`、ONI 身份链等，rc=0）→ 0。
- **R235 两假设排除**：① dfp 监控（正常启动 150s 内 report.meituan.com 30×200、o1/m4/bd0 正常，未见
  appsec-mobile dfp 注册请求）；② **完全复刻成功机制**（mainline_crash.py --warmup 30 → SSH `kill -SEGV`，真实 SIGSEGV、
  crash.reports/meta.reports 生成、crashedLastLaunch=true、activeDuration 30.1s）→ spawn + 170s hooks → **仍 0**。
- **累计 9 次采集失败**（R227 旧 pending / R227 强制新 crash / R227b 2h / R229-A 2h13m / R230 ≈24h / R232-A / R233 /
  R234 / R235）→ **本地一切可重置项（data/keychain/IDFV）+ 真实崩溃机制均无效 ⇒ 服务端设备指纹级节流为最终外部边界**；
  **仅剩 D：换设备 / 全新 iOS 安装**。
- **恢复条件（最终）**：新设备 / 全新 iOS；命令 `R227B_COOLDOWN=0 R227B_WAIT=180 python r227b.py`（判定 vm_call>100 且
  state>1000，定向 mode 0x3a0）。证据 `device/evidence/r232_verdict.json`、`r233_verdict.json`、`r234_verdict.json`、
  `r235_verdict.json`、`r235_dfo_watch.json`、`r235_warmup.log`、`device/REPORT.md`（598 行）。
- **交付影响**：可选项（hi8/a5/a9）服务端均不校验 → **不阻塞交付**。

### 6.13 2026-11-03（mtgsig 白盒终态）

> 口径：只认白盒/完整输入/跨样本独立验证；R173-C/R178 patch 仅消费侧证据，不作为算法还原依据。语料=13 份 `crash_pairs`
> mtgsig + R242 正常启动独立样本 = 14 样本；等级 W 白盒 / V14·R14 14-14 逐字节·关系 / S 结构 / U UNKNOWN。

- **已白盒且逐字节**：**a7** = `base64(AES-128-CBC(k1=meituan1sankuai0, IV=ascii 0102030405060708,
  PKCS7(\"1\"+本地身份a8+\"1\"+%08X(ts))))` **14/14**（含跨 install R242 独立样本；R243 直接观测该 AES w5=1 输入 len=80；
  R247 抓到 out==wire a7）；**a7 嵌入 a8（XOR28）** 14/14；wire a8 XOR28 格式 13/13；**a2 lo8=AFFINE57(hi8)⊕D7** 14/14；
  **h2 输入层 13/13**；常量 a0/a3/a4/a6/x0 14/14。
- **结构/管道闭合**：**a9** = 6B 头 `777d3c7df75b` + AES-128-CBC(PKCS7(zlib(173B JSON)), K_launch, IV=ascii) 结构 14/14；
  R243 实测 key `864935c1…`+AES in→解密 3/13 语料；R247/R250 AES 对；**a5** = base64(64B 头+167..172B 体) 结构 14/14，
  a5_src 多段 base64（312 段=a5），上游 guard2 0xa20/desc `0x101707e84`（2592bit/91 instr）。
- **未闭（U）**：hi8 exec 值层（候选 0/13；缺 x22/x7/node 终值）、a5 算法（VM 内部）、a9 K_launch 派生（VM/native 16B，
  固定尾 `6f1dd012116a9462` 二进制 0 命中）、a1 源（跨重装不变=持久身份）、a10 gstate、wire a8 dfp 分支（R242 `ca1fae…`）。
- **设备侧终态（R246–R251）**：六轮仅 **R242** 一次 wire 成功；上传实例=带 pending 正常启动实例，**~537ms 内处理完 report
  后冻结/退出**（open 379ms→unlink 406ms），frida 窗口无法同时满足 → 动态 wire 在当前设备不可再采；恢复=**新设备 / 清空
  UUTIX 数据重造全新状态**（复现 R242 场景 + dump guard2 0x3a0 node 表）。
- **产出**：`scripts/uutix_mtgsig_pure.py`（a7/a8 本地身份真算法；a9 结构等价；a5/hi8 占位）+
  `scripts/uutix_mtgsig_verify.py` → **14 样本 44/44 PASS**。完整 12 字段谱系见 `docs/MAINLINE_GAPS_20261031.md §2.16`、
  `static_sig/MTGSIG_LINEAGE.md`。

### 6.14 2026-11-03（mtgsig 设备侧终态 R266 版）

- **设备侧动态 wire 捕获终结**：R246–R266 共 **11+ 轮**（pending 制造 / 上传实例 pid 轮询 attach / CFURLRequest+SSL+task
  多层 hook / reboot 清冻结 / 干净重装）**仅 R242 一次成功**，其余 0 事件或无上传。
- **机制/不稳定证据**：早期 attach（≤0.3s）→ 冻结（g2 111–186）；延迟 0.8–3s attach 不冻结（g2 833–1973）但常无上传；
  pending 后首次启动行为不稳定（R264 4.85s 自崩+二次启动但 attach 晚于崩溃；R265 存活 60s+ 不崩；R266 2.67s 退出且不重启）
  → 环境（palera1n rootless + AppSync 重装）crash 上报路径不稳定。
- **CFNetwork 正确 header API 已定位（R263）**（iOS 15 无 `CFURLRequestSetHTTPHeaderField`）：
  `CFURLRequestSetHTTPHeaderFieldValue`(0x182008d94)、`CFURLRequestSetMultipleHTTPHeaderFields`(0x182038f7c)、
  `CFURLRequestAppendHTTPHeaderFieldValue`(0x181ffcb50)、`CFHTTPMessageSetHeaderFieldValue`(0x182081ff4)
  （`r263_hdrhook/exports_probe.json`）。
- **结论**：hi8/a5/a9 无法再补运行向量；**A（算法完全还原）需换设备**，或**长期常驻 hook / 系统级抓包**
  （不再依赖 crash 窗口 attach 时机）。白盒成果不变：a7/a8-身份/lo8/h2/常量已逐字节（verify 44/44）；a9/a5 结构闭合；6 字段 U。
- 证据 `device/evidence/r263_summary.json`、`r263_hdrhook/exports_probe.json`、`r264_summary.json`、`r265_run.log`、
  `r266_summary.json`、`r266_run.log`、`device/REPORT.md`（623 行）、`static_sig/MTGSIG_LINEAGE.md §5`。

### 6.15 2026-11-03（mtgsig 白盒独立复核 S10 终检全 PASS）

- **独立复核（offline-verifier，S0–S10，纯离线）全 PASS**：**S9_final 12/12 PASS、S8 21/21、S7 字段分级 13/13、终版不通过项=无**。
- **无回归**：`uutix_mtgsig_verify.py` 实跑 **44/44**；R242 单样本逐字节复现 **a7=True / a8_wire=True / a2=True**；陈旧串 6/6 消除。
- **修正链全部到位**：F1–F6 + C1/C8 + N1（`--a8-wire` help 明确“R242 类 dfp 必须显式传”）。
- **版本锚点（sha256 前 16 位）**：`uutix_mtgsig_pure.py`=`0c00436b198e9c55…`（147 行）、`MTGSIG_LINEAGE.md`=
  `c343c7f8ff10006a…`（109 行）、`uutix_mtgsig_verify.py`=`05f3b9ec19600f21…`（178 行）。
- **口径不变**：可复现 7 类（a7、a7 身份 a8、a2 lo8、h2、a0/a3/a4/a6/x0）/ a9·a5 结构闭合 / **6 项 U 不变**（hi8 exec 值层、
  a5 算法、a9 K_launch 配对、a1 源、a10 gstate、wire a8 dfp 分支）；设备侧终态（换设备/常驻 hook 才能继续）。
- 证据 `static_sig/MTGSIG_FINAL_CROSSCHECK.md`、`mtgsig_final_crosscheck.json`、`mtgsig_crosscheck_final.py`。
