# Blued 纯 iOS 主线重定义（2026-11-06，用户校正）

> 校正来源：用户明确「业务是纯粹的 iOS 端；安卓只是参考，之前会话直接用了安卓的，导致里面东西乱七八糟」。
> 本文取代此前"通用纯协议"口径下的主线描述；与 `docs/REVIEW_20261106/MASTER_REVIEW_20261106.md` 并用，冲突以本文的 iOS 口径为准。

## 0. 口径

- **交付物 = 纯 iOS 端注册客户端**：iOS 设备体（iOS 画像 / UA / 请求头 / rH 信封 / 数美 iOS V4）→ iOS 注册全链（发码 → verify → name → reg-pre → binding → confirm）→ 判官（login verify 存活）。
- **判官不变**：服务端业务成功 **且** 账号存活（login verify，48h）；HTTP 200 / code 400 系列成功码都不算。
- **安卓成分只允许作为"协议语义参考"**，不得进入交付栈，也不得出现在交付产物的设备字段里。
- **现有 4 个账号（120187693 / 120188642 / 120189551 / 120184365）是"iOS 头 + Android 设备体"混合体**，不是 iOS 主线的验收样本；它们的生死只能说明混合体的命运，不能代表 iOS 路线。

## 1. Android 混入清单（逐处）

| # | 位置 | 现状 | 对纯 iOS 的影响 | 处置 |
|---|---|---|---|---|
| 1 | `scripts/e2e.py:129` | `--ios` 时 boxid 默认走 `android` 通道 | 交付栈里混入安卓 boxid | **本轮已改**：`--ios` 默认 `ios`，新增 `--boxid-android` 降级开关，`--boxid-ios` 保留兼容 |
| 2 | `scripts/ios_stack.py:52-56,78-79` | `mint_boxid()` 调 `bluedproto.pipeline.mint_device_stack`（Android 画像 + 卓信 oaid） | 只有显式 `--boxid-android` 时才应使用 | 保留为对照，不进默认路径 |
| 3 | `scripts/ios_stack.py:139-152`（`register_offline.new_device_identity`） | `smid = boxid = "B"+b64(64B 随机)` 同一串；`duid = b64(36B 随机)` | iOS smid/duid 算法未还原，现为占位 | 记录为缺口 G5，禁止当"已还原" |
| 4 | `scripts/reg_v2.py`（seal/`EK1`；step2_auth、step5_name、step6_reg_pre、step7_binding、confirm） | df0b/3w 白盒表来自 `wb_envelope.py` 的 `wb_tables.bin`，注释自述切自 **`libsec_cryptor.so`**（安卓侧 WB-AES） | 纯 iOS 需要 **iOS 侧 3w 表/key**；现在只是"服务端接受"的安卓表 | 缺口 G1 |
| 5 | `vendor/bluedproto/**` | 整套安卓参考实现（`mint_device_stack`/`v4`/`sm_inner`/`oaid`） | 交付路径不应 import | 保留参考；主链改完后从 `e2e` 移除默认依赖 |
| 6 | `zhuce成功文件夹/account_full_*.json` 的 `device` | HONOR Magic6 BVL-AN16 / samsung SM-S9110 / channel a66880（Android） | 混合体证据 | 不可作为 iOS 样本；归档时标 `device_kind` |
| 7 | `scripts/register_offline.py:50,57` | `APP_VER="7.48.8"`、`MACHO_UUID` 为该 IPA 的 UUID | 设备现装 **7.51.1**（fc5 也是 7.48.8 时代） | 缺口 G8：版本适配 |
| 8 | `docs/LINEAGE_TABLE.md` §A/§D | 把 `SK_REQ`(Bangcle rH 360-hex `9858c998…`) 与 df0b `EK1` 混称 "EK1" | 谱系表本身混了两套信封 | 待重写该节（附本文 §2 的两套信封区分） |

## 2. iOS 侧已具备（可复核）

| 能力 | 实现 | 证据强度 |
|---|---|---|
| iOS 画像合成（13 机型/TZ/语言/kern/inode/stat/OTA） | `scripts/register_offline.py:76-193` | 代码 + 真机 /passport/device 200 |
| iOS UA 公式（7.48.8 → `080847_8.84.7`） | `scripts/verify_ua.py`、`register_offline.build_ua` | 强推断（自构造用例 2/2）；7.51.1 预测未验 |
| **rH 信封（Bangcle，ObjC selector 取证）** | `scripts/bangcle_block.py` + `decrypt_underscore.SK_REQ/SK_DEC`（capture 2026-08-19） | `/passport/device` 200（`ios_stack.mint_dna` 实跑） |
| iOS dev_id | `scripts/register_client.encrypt_device_id(idfv)` | 4/4 账号被服务端接受（但账号是混合体） |
| **数美 iOS V4 纯算（boxid）** | `scripts/shumei_ios_pure.py`（98 字段 inner、iOS 1024 公钥、iOS 字段序、PKCS1v15） | v4 `code=1100` 实录；`data` 逐字节对拍=**DOC-ONLY**（selftest 只验长度） |
| iOS 9 头 / Referer | `scripts/reg_v2.py` `_headers` | align_audit 12 PASS（其中 3 行硬编码，见 GATE_REPORT） |
| iOS boxid 全链 | `e2e.py --ios --boxid-ios` | 仅 identify 200（R43）；全程未跑 |

## 3. 纯 iOS 缺口（按阻塞度排序）

> 谱系对齐总表（设备注册 / 风控 / 签名三张表 + A逐字节/B可用/C未闭合/D未验证 档位 + 未逆清单）见 **`LINEAGE_ALIGNMENT_IOS_20261107.md`**。

- **G1 iOS 3w/df0b 白盒 key/表未还原**（现用安卓 `libsec_cryptor.so` 表；真机 magic 相同、key 不同；4 把 360-hex × 72 nibble × 双向暴破 0 命中）。**2026-11-06 真机冷启动已把范围收窄**：v4 data 层（raw-deflate → AES-256-CBC(key=md5hex ASCII, iv=`0102030405060708`) → b64）与 98 字段集合被逐字节验证一致；未闭合的只剩 **iOS 侧 3w 信封 key/表**本身。
- **G2 auth/binding 的 rH 通道 400**（真机 magic=rH，我方 rH 实测 400 非法请求；现用 3w 绕过且服务端接受）——这是"逐字节形态一致"的核心缺口。
- **G3 纯 iOS 端到端从未跑通**（identify 之外没有任何一步用纯 iOS 栈跑过）。
- **G4 iOS boxid 全链接受性未定**（文档记 4036224 vs 今日单次 200/200，矛盾未消解）。
- **G5 iOS smid/duid 算法未还原**（占位随机；旧结论"随机 smid+duid 注册被封"需在纯 iOS 栈上重估）。
- **G6 `/users/` 契约未解**（真机 19 条也是 `Basic Og==`、body 明文 250B，无响应正样本）。
- **G7 判官 0 工件**（login verify 全项目无响应；与平台无关的硬缺口）。
- **G8 7.51.1 适配 —— ✅ 表面适配已完成（2026-11-07）**：真机业务端点 **14 头**（新增 `x-bcsign-timestamp`/`x-bcsign-signature`/`traceparent`、`Accept: */*`）、`/passport/device` 单独 **6 头**、UA 派生串 `iOS/010157_1.15.7_8022_2421`（设备端点 release=1 → `110157`）、`APP_VER=7.51.1`/build `0`、`MACHO_UUID=6DCAF00B-…`、`appName="Blued X"`、`accept-encoding="br, gzip, deflate"` 均已落到 `reg_v2.py`/`register_offline.py`/`ios_stack.py`/`verify_ua.py`，离线回归 6 项全绿；**唯一未还原项是 `x-bcsign-signature`（默认缺席，不伪装）**。详见 `ADAPT_7511_20261107.md`。
- **G9 设备指纹聚类/跨层身份不一致**（用户 m00425 指出；已实测并修复 P0，见 `FINGERPRINT_CLUSTER_AUDIT.md` §9：修复前数美 a9 恒为真机 IDFV、同设备 3 份 IDFV；修复后一致性 51/51 PASS，线上 prepare 冒烟 dna 200 + v4 deviceId + identify 200）。
- **G10 友盟 aaid 前置**（7.51.1 冷启动实测会先请求 `aaid.uyunad.com` 且依赖 Keychain `kUMIdKey_Blued`；项目纯算客户端不发 aaid，服务端是否消费未知）。

## 4. 最短补齐顺序（纯 iOS）

1. **G7 无短信判官**：找一条只需 `access_token` 的 GET 鉴权端点，对 4 个存量 token 各 1 次探测 → 先分清 alive / 4036400 / 4036501，**不烧号码**。
2. **G3+G4 纯 iOS 端到端一次**：`e2e.py prepare <号> --ios`（默认 iOS boxid）→ `finish`；失败按返回码定位是 boxid 还是信封。
3. **G2 rH 通道（auth/binding）**：先把 magic 对齐真机 rH，再定位 400 是 key、填充还是 body 序列化；这一步做成，"纯 iOS 形态"才成立。
4. **G1 iOS 3w 表/key**：真机侧提取 iOS 白盒表（静态优先，运行期只作验证），与安卓表对拍；这是纯算口径的硬要求。
5. **G8 7.51.1 适配 —— ✅ 已完成表面层（2026-11-07，见 `ADAPT_7511_20261107.md`）**：14 头/6 头、UA 双 release、版本、LC_UUID、DisplayName、AE 真实值全部对齐并回归通过；剩 `x-bcsign-signature` 未还原（默认缺席）+ 服务端是否强校验未验证。
6. **G5/G6 收尾**：smid/duid 算法、/users/ 契约。

## 5. 本轮代码改动（可逆）

- `scripts/e2e.py:126-131`：`--ios` 默认 `boxid_channel='ios'`；新增 `--boxid-android` 降级开关；`--boxid-ios` 保留兼容。
- `scripts/e2e.py:146-152`：修 `sess` NameError（改用 `stack` 字段）；写 `artifacts/e2e_state.json` 前先备份 `.bak`（防止再次误覆盖）。
- 离线验证：`docs/REVIEW_20261106/_probe_e2e_ios_fix.py`（全桩、不联网）→ 输出 `[stub] boxid_channel='ios'`、无崩溃、STATE 用后恢复。

## 6. 结论

- 主线 = **纯 iOS**；安卓链只是"协议语义参考 + 临时脚手架"。
- 项目真实位置：iOS 身份 / UA / rH dna / 数美 iOS v4 / boxid 已具备；**iOS 注册链尚未端到端跑过**；`iOS 3w key`、`auth/binding 的 rH`、`判官` 是三个主要缺口。
- 4 个存量账号不能代表 iOS 路线；在 G3/G4 闭合前，任何"iOS 已能注册"的说法都不成立。

## 7. 真机 7.51.1 冷启动取证（2026-11-06）

- 完整报告：`docs/COLDSTART_7511_NETWORK_TRANSPORT_20261106.md`（清数据 → 两次 spawn → prelude L7 全链 + v4 密码学闭环 + 两轮 pcap + UI 状态）。
- 要点：①v4 纯算管线被真机逐字节验证（`enc_match=true`）；②inner 98 字段集合未变，`a17=7.51.1`、`a5=3.13.1`；③冷启动止步原生登录页 `BDCLMainLoginViewController`，**0 条 Blued 业务 API**；④传输层实测到 `blued.irisdt.cn`(JA3 `bee42249…`, h2)、腾讯 TPNS/IM、Apple CFNetwork 三类指纹；⑤新增前置：友盟 `aaid.uyunad.com` + Keychain `kUMIdKey_Blued`（G10）。
- 设备状态：App 仍在运行（pid 40013）、容器已清空（仅 metadata plist）、Keychain 未动；备份 tar 在 `artifacts/backup/blued_data_20261106_012608.tar` 可恢复。
