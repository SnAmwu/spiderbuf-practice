# 目标：数美 + 数盟 SDK 拆干净（无预算）

日期：2026-08-19 起，**不设工期/预算上限**。CFF / 搅名 / 白盒都当工期，不当墙。  
设备：iPhone 7 Plus / iOS 15.8.8 / `com.danlan.xiaolan` 7.48.8  
约束：只连魔改 frida `27045`、无 ObjC bridge；**不**高频打数美/数盟云、**不**批量造 `smId`/`duId`、**不**删 keychain。

关联：注册链 `docs/register_chain_goal.md`（A4 从这里分叉）；现状备忘 `docs/fp_sdk_shumei_shuzilm.md`。

## 一句话目标（可验证）

把 **数美 `SmAntiFraud`** 和 **数盟 shuzilm** 两套 SDK 拆到：

1. 各自**采集了哪些用户画像字段**（语义表，无空洞）
2. 各自**报到了哪几条通道**（自家云 / 只进 Blued `_` / 只落本地）
3. 产出的 `smId` / `duId` / `duIDFA` / `devDna` 怎么来的（①②③ + 入口 IMP）

「拆干净」≠ 离线伪造两家云。伪造另标；没有 ≥3 组对拍不准写「已还原」。

## 判官

| 档 | 标准 |
|---|---|
| 画像 | 每个采集项：键名（`a*` 或长名）+ 语义 + 采集器 IMP + 本机是否采到 + 去向 |
| 上报 | 每条通道：host/path、何时发、明文长什么样、本轮冷启动发没发 |
| 令牌 | `smId`/`duId`/`duIDFA`/`devDna`：生成入口 + 缓存位置 + ①②③ |
| ① 已还原 | ≥3 组任意输入字节级对拍 |
| OPEN | 写清缺哪一步，禁止「风控了」搪塞 |

止损：不烧号、不对 `fp-it` / `idfa2` 循环重放。白盒/CFF = 继续啃。

## 两套 SDK 分工（先锁，避免混）

| | 数美 | 数盟 |
|---|---|---|
| 厂商 | ishumei / fengkongcloud | shuzilm |
| 宿主 | `BDSMeiIDManager` | `BDSMengIDManager` |
| 自家云 | `fp-it.fengkongcloud.com` `/deviceprofile/v4` + `/v3/cloudconf` | `idfa2.shuzilm.cn/q?did=&pkg=` |
| 进 `_` | `data.extra.smId`（`Box/…==`） | `data.extra.duId` |
| 本轮冷启动 | **只 DNS，无 TLS** | **只 DNS，无 TLS** |
| 角色 | 设备指纹 / 欺诈画像 | 广告可信 ID / IDFA 还原 |
| 验证码 | `SmCaptcha*` / `SmCaUtils` **另一套**，不进本目标 | — |

IUNI 会**抄** `duId`（`Pm4`）和 `blued_shuzilm_cn`（`kU4`），但 IUNI 不是本目标。

## 数美拆件（SM）

| # | 件 | 现状 |
|---|---|---|
| SM0 | 宿主 `setup` / 缓存 | **已读**：org / RSA 公钥 / appId / delegate；ivar+0x28 |
| SM1 | `SmAntiFraud create:` `0x4bbfa58` | CFF，未语义化 |
| SM2 | `SmAntiFraud getDeviceId` `0x4bc0c24` | CFF + XOR 串，未语义化 |
| SM3 | 98 个 `a*` ↔ 采集器 | **用户给了键表**；二进制未对照 |
| SM4 | `NEXTDATA*Util` / `SmGpsCollect` / `SmAbsDetector` | 类表在，字段未对 |
| SM5 | `wrapUpload:opt:smid:` / 上报组包 | 入口在；**本轮 spawn 未调用**（采集器跑了，没组盒上报） |
| SM6 | `Box/` 信封 | **半闭合**：live `getDeviceId`=`B`+b64；进 `_` 的 `smId`=`Box/`+b64（`B` 后插 `ox/`）。对称层仍 OPEN |
| SM7 | 为何只 DNS 不上 `fp-it` | OPEN（越狱/检测/HTTPS 都可能） |
| SM8 | `devDna` / `updateSmid:devDna:` | 选择子在，本轮未见值 |
| SM9 | `.PID4SM.txt` | 本地 32 hex，不是 box |

## 数盟拆件（SZ）

| # | 件 | 现状 |
|---|---|---|
| SZ0 | 宿主 `BDSMengIDManager` | **已读**：`setup` → `DUEntry setCustomerId:` + `getQueryID:dublock:`；空缓存 `run` |
| SZ1 | 接入 key `blued_shuzilm_cn` | 已知 |
| SZ2 | `duId` 生成 / 稳定因 | 真机稳定 `D2ki6WVt…`；公式 OPEN |
| SZ3 | 本地 `PdnuLKiM` / `come2` + `yang123` AES | 解开= `duId`；文件布局未拆 |
| SZ4 | `getMasterDeviceId:` / `getUndergroundDeviceId:` | **已见**：前者=b64 解码原语（禁再钩）；后者=NSData→b64。地下 ID 稳定 `WD9N9tcV…` |
| SZ5 | `DUBaseSecretCollector` | 类在 `0x59e4ef4` |
| SZ6 | `duIDFA` | live **`FB63A67B-1CC9-4E32-A42D-143A704332F2`**（不是系统 0000） |
| SZ7 | `idfa2.shuzilm.cn` 查询串 | 只 DNS，query 未抓到 |
| SZ9 | `DUEntry` 画像口 | 类表已抠：`getQueryID`/`getAdsID`/`getDeviceLabel`/`getSupplementalID`/`getTraceInfo`；函数体间接跳，未语义化 |
| SZ8 | 回包 `cdd` / `qid` | 未见 |

## 进度日志

| 时间 | 做了什么 | 结果 |
|---|---|---|
| 2026-08-19 22:50 | 立本目标；数美类表 | 宿主已读；SDK 本体 CFF |
| 2026-08-19 22:58 | 无预算开撕 | 数盟 `setup` 已读；采集器类表在。活页 `docs/sm_szlm_portrait.md` |
| 2026-08-19 23:04 | spawn `sdk_fp.js` 28s | 数美：Tiger/Eager/Hotel 已跑，**wrapUpload 0 次**，三次换 `B` boxId，DNS `fp-it` 无 TLS。`smId`=`Box/`+box[1:]。数盟：`duIDFA=FB63A67B-…`，en0=`192.168.1.6`，`duId` 4381ms 写回稳定值；`getMasterDeviceId:`=b64 解码（1665 次，下轮禁钩）。样本 `artifacts/sdk_fp_live_20260819_230401.json` |

下一跳：禁钩 `getMasterDeviceId:`；钩 Eager/Tiger/Hotel **返回值**；查为何 `wrapUpload` 不跑（越狱/cloudconf）。不是再扫 `_`。
