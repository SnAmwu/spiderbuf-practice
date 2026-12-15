# UUTIX 静态分析（com.maoyan.uutix 1.6.6 / 164）

> 证据类型：本地文件字节 + 符号/字符串 + 运行期 dump 对比。未验证项显式标"未解"。

## 1. 样本与签名面

| 项 | 值 |
|---|---|
| bundle / 版本 / build | `com.maoyan.uutix` / 1.6.6 / 164 |
| Mach-O | thin arm64，35,342,528 B，UUID `1cd88124-93a73b78-a4cd-9682b6cf7db7` |
| sha256（原始） | `73ce90a4485c76157f64a0401912f7978490b517d87b83cbbb825005556c5c78` |
| Team ID / App ID | `7463M7C6JB` / `7463M7C6JB.com.maoyan.uutix` |
| entitlements（ldid -e） | `application-identifier`、`team-identifier`、`aps-environment=production`、`associated-domains=applinks:www.uutix.com|m.uutix.com|wwwoverseas.test.maoyan.com`；**无 keychain-access-groups**（默认组=App ID） |
| SDK | `iphoneos26.1`，MinimumOSVersion 15.0，DTXcode 2610 |
| URL schemes | `uutix` / `wxa4b445438546290e` / `uutixAlipay` / `fb1201770258116240` / `uutixUnionPay` |
| ATS 例外 | `maoyan.team`、`wxmovie.com`、`sankuai.com`、`maoyan.com`、`localhost`（允许明文） |

## 2. FairPlay 与砸壳

- `LC_ENCRYPTION_INFO_64`：cryptoff=`110592`、cryptsize=`4096`、cryptid=1（字段文件偏移 4912）。
- 运行期读取：`module.base + 0x1B000`（`__TEXT.fileoff=0` 且覆盖区间，快路径成立）。
- 砸壳产物 `ipa/UUTIX.decrypted`：区间 4096 B 中 4085 B 变为明文，`cryptid→0`；
  其余字节与原始一致（`artifacts/dump_meta.json` 记录双 hash 与 runtime 地址）。
- **区间内容判定**：反汇编为有效 arm64（1024 条，13 个 `ret`），引用常量字符串解析出
  `partnerid / prepayid / package / noncestr / timestamp / sign / wechat / pay /
  MAYCashier: wechat pay result: %@ / AppleLanguages / uutix_language / UUTLanguageChangedNotification`。
  结论：该 4KB 是 **MAYCashier 微信支付参数构建 + 语言切换**，**不承载**设备注册或签名逻辑
  （构建路径串 `/Users/jenkins/ci/workspace/Gewara/UUTIX/…` 同区间可读）。
- 工程含义：除该 4KB 外的 35.3 MB 代码静态可读，注册/签名面无需依赖砸壳即可分析。

## 3. SDK 清单（静态命中）

| SDK / 面 | 证据 |
|---|---|
| **ONIOneID / Onimaru**（unionId/uuid/dpid） | `ONIOneIDNetTask.startTaskWithCallBack:`、`ONIOneIDMaker`、`ONIOnimaruComponent`、`ONIKeychainStorageRestoreLocalIDKey`、`kONImaru*Key`、`api-unionid.meituan.com/unionid/ios/{register,update,change}` |
| **SAKGuard 4.0.90**（siua / xid / 动态配置） | `sakmodelsdkversionkey: 4.0.90`、`SAKBaseModelConfig modelSiua`、`sakguard_dynamic_siua_index_key`、`sakguard_dynamic_xid_index_key`、`sakguard_dynamic_blacklist_index_key`、`SAKGuardDeviceFingerprint getFingerprintID`、`com.sakguard.device.identify`、`com.sakguard.outidinfo` |
| **mtgsig v2** | `/mtgsig/v2/ext_api/page_data`、`/mtgsig/v2/ext_api/%@/info`、`/mtgsig/v2/ext_api/%@/verify`、`setMtgsig:` |
| **Medusa（大众点评风控）** | `kMedusaUserID/kMedusaDeviceID/kMedusaPushTokenID/kMedusaCityID`、`https://medusa.51ping.com/sdk/report`、`https://medusa.dianping.com/sdk/report`、`newtk/oldtk/newdid/olddid/newuid/olduid` |
| **CIPStorage / CIPF** | `CIPStorage.bundle`、`/com.cipstorage.archiver/public/oneid_shared_oneid/ONIIOSystem`、`cipf_isJailBreak`、`CIPFJailBreak` |
| **MRN（美团 RN）** | `MRN.bundle`、`mrn.meituan.net`、`/config/mrn/checkListV4`、`MRNEnvironment` |
| **DeviceCheck** | `DeviceCheck.framework` 动态依赖；`DCDeviceToken`、`SAKGuardDCDeviceInfo`、`generateToken`；**无** `DCAppAttestService`/`attestKey`/`generateAssertion`（未观察调用） |
| 其他 | FBSDK（4 个 framework）、Google App Measurement、Logan/NVLogger、shark 网络库（`m-shark-traceid`）、WeChat/Alipay/UnionPay SDK |

## 4. 设备注册相关静态材料

- ONI 请求 DTO 六块：`appInfo / communicationInfo / deviceInfo / environmentInfo / idInfo / extension`。
- ONI 持久化面（字符串）：`journal`、`local_storage`、`private_keychain`、`shared_keychain`；
  服务名 `com.meituan.kONIPrivateKeychainValue{UnionID,UUID,DPID}`、
  `FSS9ANCQ68.com.meituan.access`、`FSS9ANCQ68.com.meituan.ONIID`、`oni.meituan.{unionID,uuid,dpid}T`。
- 设备信息键：`keyDeviceInfo.idfv`、`secondaryDeviceInfo.signature`、`isJailBreak`、
  `machine/model/clientType`、`timeZone/languageCode/countryCode`、`diskSize`。
- 越狱检测：`isJailBreak`、`cipf_isJailBreak/readJailBreakFile`、`/private/jailbreak.txt`、
  AES 解出的路径黑名单（见 §5）。
- **未见** App Attest（`DCAppAttestService` 无调用字符串），仅 DeviceCheck 框架链接。
- `mtgsig` 仅出现在 v2 ext_api 与 `setMtgsig:`，业务网关（app.uutix.com）抓包未见该头。

## 5. 静态密钥 / 加密配置（运行期已对拍）

| 用途 | 值（hex → ASCII） | 证据 |
|---|---|---|
| SAKGuard 越狱路径黑名单 AES-128-CBC | key `6d65697475616e2e73616e6b7561692e` = `meituan.sankuai.`；IV `6d65697475616e2e636f6d0000000000` = `meituan.com\0\0\0\0` | 运行期 CCCrypt 调用 + 解密出 `["/bin/bash","/Applications/Cydia.app","/Library/MobileSubstrate/…","/usr/sbin/sshd","/etc/apt",…]` |
| IP/路由配置 AES-128-CBC | key `44374336463731413132313533454535` = ASCII `D7C6F71A12153EE5`；IV `35354339333044383237424441424644` = `55C930D827BDABFD` | 运行期解密出 `{"1":"203.76.217.243|…","2":"","4":"…|42.193.128.160|…","16":"","8":"…"}` |
| 美团系 mc/register 家族 AES-128-ECB | `mHeDq0uu6wFT1RIF` | 仅静态命中，本轮注册链**未使用**该字段加密 |
| 未归属常量 | `d1b6cd8a174a826f` | 未解 |

## 6. 端点清单（静态 + 抓包交叉）

注册/身份：
- `POST https://api-unionid.meituan.com/unionid/ios/register|update|change`

风控/签名：
- `/mtgsig/v2/ext_api/page_data`、`/mtgsig/v2/ext_api/<biz>/info|verify`
- `https://medusa.51ping.com/sdk/report`、`https://medusa.dianping.com/sdk/report`
- `https://portal-portm.meituan.com/horn_ios/mergeRequest`（horn 配置）

配置/日志：
- `catdot.dianping.com/broker-service/{api/config,commandbatch,metrictag}`
- `dd.meituan.com/config/mrn/checkListV4`、`mrn.meituan.net/v1/mss_…/mrn-diff/…`
- `report.meituan.com`、`dreport.meituan.net/met_babel_ios`、`route-stats.dreport.meituan.net`
- `data-sdk-uuid-log.d.meituan.net`、`o1/m4/m6/p6/p10/s1/bd0.d.meituan.net`（统计/日志）
- `dpmtpush.dianping.com/sdkapi/newreg`、`shark.dianping.com/api/multi/loadbalance`

业务（海外站）：
- `app.uutix.com/api/oversea/{advertisement/*,appVersion/queryMustUpdateVersion,project/list/*}`
- 静态图床 `uutix-p0.wxmovie.com`

## 7. 未解（静态）

- `mtgsig` 生成函数的定位与算法（已抓到 1 条 v2 头样本，见 `SIGNATURE_MTGSIG_SAMPLE.md`；
  `/mtgsig/v2/ext_api/*` 未在冷启动触发）。
- `siua` 头/参数的生成点（`SAKBaseModelConfig modelSiua` 仅说明开关）。
- `secondaryDeviceInfo.signature` 的生成点代码（算法已由抓包离线证明为 `md5(idfv)`，见注册链文档）。
- `localId` 的精确派生规则（已证与 idfv 十六进制高度相关，见下）。
- `d1b6cd8a174a826f` 用途。
