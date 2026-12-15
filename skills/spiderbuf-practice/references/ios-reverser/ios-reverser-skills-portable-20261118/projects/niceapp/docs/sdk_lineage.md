# 数美 / 友盟纯协议谱系（nice 5.9.64.20）

判官：
- 数美：`POST http://fp-it.fengkongcloud.com/v3/cloudconf` → HTTP 200、JSON `code != 9101`
- 友盟：`POST https://ulogs.umeng.com/unify_logs` → HTTP 200 且 body 含 `succeed`

离线对拍：`scripts/test_sdk_protocol.py`。  
e2e：`scripts/sdk_register.py`（各端 **1 次**，失败即停）。  
**不跑 VM / 不补环境 / 运行时不连真机。**  
身份全部独立生成，禁复用实验室 did / smid / IDFV / UTDID / `2af29857…`。

S-08：cloudconf 接受上报 ≠ 风控过闸。  
S-11：unify_logs `succeed` 可能是软校验（`checksum` 输入仍 OPEN）。  
不打 `profile/ios`、`updateZdata/v4`、`apm_logs`、nice 首页。

## 数美 smsdk 2.6.4

| 字段 | ①②③ | 来源 | 算法 / 生命周期 | 单变量 |
|---|---|---|---|---|
| `organization` | ① | 静态 | `7Mrt2DSqQzifi7amsNj0` | 抓包常量 |
| `sdkver` / `os` / `enc` | ① | 静态 | `2.6.4` / `ios` / `1` | 同上 |
| `smid` | ① | 本地 mint | `YYYYMMDDHHMMSS` + 32hex + `00` + 14hex（62 位）；落 keychain + `Documents/FP_IP.txt` | B/C 清 keychain 后换新；与公开 Android 样本同构 |
| `sid` | ① | 本地 | `{unix_ms}-{5digit}` | 每请求新 |
| `data.md5` | ② | 粘滞硬件摘要 | 公式 **OPEN**。B/C 不同 smid 仍是 `2af29857356912ab5fa8bae9b4e28938`；IDFV/OpenUDID/oid/org 都对不上。协议侧用独立 seed 的 MD5，禁复用真机值 | 沙盒+App keychain 都清了还不变 |
| cloudconf 请求 | ① | 本地 | `{"organization","data":{smid,sdkver,os,enc,sid,md5}}`；`Content-Type: application/octet-stream`；HTTP:80 | 与 B/C 字节级字段对齐 |
| `sm_dt`（nice query） | ②/③ | 透传 smid | 首页链可空（已有 listTabBody e2e） | 不是本判官 |
| `profile.pri` / `tn` | ① 形态 | 本地 RSA | 各 128B（RSA-1024 密文），retry 不变 | C 轮截断包前缀对拍 |
| `profile.sessionId` | ① | 本地 | unix 毫秒 | 与 sid 前缀同一时钟 |
| `profile.fpEncode` | ① | 静态 | `10` | — |
| `profile.fingerprint` | OPEN | AES 类 | 超长 base64；抓包 cap=8192 截断；明文 schema 未锁 | 不声称 ① |
| RSA 公钥 | ③ | cloudconf 预期下发 | 未抓到响应体（`nw_recv=0`）；e2e 看 JSON 是否带钥 | 无钥不打 profile |

## 友盟 commonsdk 7.3.6

| 字段 | ①②③ | 来源 | 算法 / 生命周期 | 单变量 |
|---|---|---|---|---|
| `appkey` | ① | 静态 | `5199b8ea56240b4fea0497ab`（信封用这串；prefs `UMAPPKEY` 是另一密文） | — |
| `x-umeng-sdk` 尾 | ① | 本地 | `MD5(appkey).upper()` = `9845C35A1D5B05962E106C1C6C494E1B` | 抓包逐字节 |
| `x-umeng-sdk` 前 | ① | 静态 | `i/7.3.6 5.9.64/iOS/nice/<model>/<osv>`；`i/`=identity，`ta/`=analytics | — |
| `kid` | ① | 本地 | `MD5(oid)` | A 轮 `7e205bc8…` → `bc501a03…` |
| `#itr.hostname` | ① | 本地 | `MD5("iPhone").upper()` = `867E57BD062C7169995DC03CC0541C19` | A 轮逐字节 |
| `#ak` | ① | 静态 | 同 appkey | — |
| `#h` 设备头 | ① | 本地 | `#mod=czaoi`、`#rl=2208*1242`、`#dm=iPhone9,4`、`#jail=NO`（越狱机也报 NO） | A 轮 |
| `oid` / `#dd` | ② | 本地 | 40 hex；清沙盒前 prefs `umOidStr`，清后改写成 OpenUDID | 协议侧独立 40 hex |
| `UTDID` | ② | 本地 | 18B：`6a95` + 6B + `0300` + 8B，标准 base64 24 字符。清 App keychain 后换新 | A/C 形态对拍；官方 HMAC 输入 OPEN |
| `idfv` / `zid` | ② | 合成 UUID | 禁复用真机 `3B0E18FB-…` / `BFDC3F68-…` | vendor 粘 |
| 信封 f1–f7 / f10 | ① | 本地 | TBinary `V1.1` / appkey / identity / serial / ts_sec / **ulen=解压后** / zlib / codex=0 | A 轮 2 条 ulen 对拍 |
| 信封 serial | ① | 本地 | 递增（11→12） | — |
| 信封 identity f3 | ② | 粘滞 64 hex | 两条 payload 相同；SHA256 形态，输入 **OPEN** | 协议侧独立 SHA256 |
| 信封 guid f8 | ① 形态 | 本地 | 32B hex 奇偶交错：奇数位两条相同（模板末 `00`），偶数位首 `1d` 末 `00` | A 轮 2 条奇数位逐字节相同 |
| 信封 checksum f9 | OPEN | 每请求 32 hex | 已试 MD5/SHA/HMAC(z\|dec\|appkey\|f3\|f8\|ts) 全未中 | 实现填 `MD5(zlib)`，不标 ① |
| `content-type` | ① | 静态 | `ut/i5.9.64`；`msg-type: envelope/json`；`sm-imp: 1` | — |
| `updateZdata/v4` | OPEN | 497B | 非 thrift，头 `28cf4931…`；prefs `UMZDATA` 三轮不变 | 本交付不打 |
| `wpk-header sign` | OPEN | APM | 排序 k=v / 拼 value 的 MD5 未中 | 本交付不打 |

## e2e（2026-08-31 20:05，各 1 次，不重试）

产物 `artifacts/sdk_e2e_20260831_200519.json`。

| 端 | 请求 | 结果 | 含义 |
|---|---|---|---|
| 数美 | cloudconf，独立 smid/md5，body 225B 与抓包同构 | HTTP 200 `code=9101` invalid organization | 协议字段对上；服务端拒了这个来源/组织（不是 JSON 解析失败）。**≠ 公式错就连打** |
| 友盟 | unify_logs，独立身份 | HTTP 200 thrift `Unexpected Exception:null` | 信封被认成 TBinary；业务层 NPE/校验未过。checksum 与 `#imp` 仍 OPEN |

S-08 / S-11 成立：两边都回了 200，语义都不是成功。禁止再打。

## 注册序（SDK 自身，不是 nice 首页）

1. 本地 mint smid / md5(seed) / sid → `POST /v3/cloudconf`
2. 本地 mint oid / idfv / UTDID / identity / guid 模板 → `POST /unify_logs`
3. 停。不打 profile（缺指纹明文 + RSA 钥）。不重试 9101 / Unexpected Exception。

## 未声称

- 数美 profile 加密还原 / 风控过闸
- 友盟 f3/f9 公式、zdata v4、APM sign
- UTDID 官方 HMAC 原文
- 登录态或 nice 写接口
