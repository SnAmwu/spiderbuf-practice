# UUTIX 设备注册谱系（冷启动实测）

> 判官：`/unionid/ios/register` 的请求/响应全字节 + 本地持久化 + 下游消费者。
> 设备：iPhone 7 Plus / iOS 15.8.8 / UDID `RETIRED_DEVICE_UDID…`；App 1.6.6(164)。
> 证据类型：运行期 TLS 明文（系统 libboringssl）+ Frida 原生 hook + keychain API 观察 + 离线算法对拍。

## 1. 结论摘要

1. **注册发生在隐私同意之前**：请求体 `appInfo.privacy = "0"`，说明 ONI 设备登记不等待隐私弹窗。
2. **两个 ID 两套语义**：同一次冷启动里 ONI 对同一端点发两次 register，用 `idtype`/`markkey` 区分：
   - `idtype=4, markkey=uuid` → 服务端 `"extend from unionid"`，返回 **64 位设备 uuid**（13 个 0 前缀）。
   - `idtype=1, markkey=union_id` → 服务端 `"find_by_idfv"`，返回 **51 位 unionId**。
3. **绑定键是 IDFV，不是本地缓存**：清空 data 容器 + 删除 App keychain 全部 23 项后重启，
   服务端仍按 idfv 找回同一 uuid（`extend from unionid`），并重新签发了一个新 unionId（时间戳更新）。
   → 本地清理**不能**换设备身份；换身份只取决于 IDFV。
4. `localId` 在清空 keychain/data 后**保持不变**（两次独立注册均为
   `c7690be5582544236e8ea3a266a5696a879a41fd6b9af01e1d`），说明它由 IDFV 确定性派生，
   不是随机值，也不可作为"新设备"依据。
5. `deviceInfo.secondaryDeviceInfo.signature = md5(idfv)`，已用两份抓包离线逐字节验证。
6. App **不含 App Attest**（`DCAppAttestService`/`attestKey`/`generateAssertion` 零命中）；
   DeviceCheck 有符号（`DCDeviceToken`、`SAKGuardDCDeviceInfo`、1 处 `generateToken`），
   但冷启动未观察到 token 请求。**注册请求与业务网关均不带 mtgsig/siua**；
   mtgsig v2 只在 `perf/crash` 上报出现（样本见 `SIGNATURE_MTGSIG_SAMPLE.md`）。

## 2. 注册请求（完整字段）

抓包目录：`capture/coldstart_20261028_205501`（清身份后首次冷启动）

```
POST https://api-unionid.meituan.com/unionid/ios/register
newactivity: 1
markkey: uuid                 # 第 2 次为 union_id
idtype: 4                     # 第 2 次为 1
uuidrequestid: 4d6fa45491434a06e69646be2d5b01791871dc80d931eda863
uuidsessionid: 2c41b6888ffd473511af025829502a8957131f6b77fc95467a
content-type: application/json; charset=utf-8
user-agent: UUTIX/164 CFNetwork/1335.0.3.4 Darwin/21.6.0
rcount: 0
```

请求体（明文 JSON，六块）：

```json
{
 "appInfo": {"app":"com.maoyan.uutix","appName":"","privacy":"0","sdkVersion":"1.10.68","version":"1.6.6"},
 "communicationInfo": {},
 "environmentInfo": {"osName":"iOS","timeZone":"US/Pacific","osVersion":"15.8.8","clientType":"iphone",
   "model":"D111AP","platform":"iOS","machine":"iPhone9,4","languageCode":"zh",
   "diskSize":"127968497664","countryCode":"US","calendarIdentifier":"gregorian"},
 "deviceInfo": {"secondaryDeviceInfo":{"signature":"c2b1f298051564a6aab3d873f83aa94c"},
   "deviceModel":"iPhone 7 Plus","keyDeviceInfo":{"idfv":"C7690BE5-5825-446E-8EA3-A266A5696A87"},
   "isJailBreak":false},
 "idInfo": {"localId":"c7690be5582544236e8ea3a266a5696a879a41fd6b9af01e1d",
   "requiredId":4,"sessionId":"2c41b6888ffd473511af025829502a8957131f6b77fc95467a"},
 "extension": "{\"source\":\"\"}"
}
```

响应：

```json
// idtype=4
{"code":0,"message":"extend from unionid",
 "data":{"unionId":"0000000000000FB97091ED5D243B2A1E38234E1E4629DA179315956280661930"},"serviceStatus":0}

// idtype=1（同会话第二次）
{"code":0,"message":"find_by_idfv",
 "data":{"unionId":"aa2dc5c4b5294edd9457421244a6194fa179315957597821060"},"serviceStatus":0}
```

> 注意：`data.unionId` 字段在两次响应中放的是不同 ID；`idtype=4` 返回的是**设备 uuid**（64 位），
> `idtype=1` 返回的是 **unionId**（51 位）。字段名复用，语义不同。

ID 形态（实测）：

| ID | 长度 | 结构 |
|---|---|---|
| uuid | 64 | `13×"0"` + 32 hex + 1 字符 + 13 位毫秒时戳 + 5 位 |
| unionId | 51 | 32 hex + 1 字符 + 13 位毫秒时戳 + 5 位 |
| localId | 50 | idfv 十六进制派生（见 §5） |
| sessionId | 52 | 每会话随机（两次运行不同） |

时戳字段解析为 `2026-10-28T03:52:42.806Z` / `03:52:55.978Z`，比同请求 `Date` 头（`12:55:05 GMT`）
早约 9 小时。同轮 crash 上报的 mtgsig `a4=1793192244` 解出 `2026-10-28T12:57:24Z`，与其 body `uploadTime`
（05:57:24 PDT）完全一致 → **设备时钟本身正确**，所以该 9 小时差不是抓包/设备时钟误差。
结论：uuid/unionId 里的 13 位字段不是"请求时刻的 UTC 毫秒"，其时间基准**未闭合**；
可确认的只有它与请求时刻同步递增（两次相差 12.8s，与两次调用间隔一致）。

## 3. 持久化与 keychain 谱系

spawn 后 resume 前枚举（`artifacts/keychain_inventory_pre_reset.txt`，只读属性，不读 secret）：

- 通用密码 20 项，access group 全为 **`7463M7C6JB.com.maoyan.uutix`**（App 自身组；无共享组 entitlement）：
  - ONI：`com.meituan.unionID` / `com.meituan.uuid` / `com.mtdp.dpid` / `com.meituan.localID`
    （service `FSS9ANCQ68.com.meituan.access`，注意**服务名**是美团组名，实际 agrp 是本 App 组）
  - ONI 私有副本：`com.meituan.kONIPrivateKeychainValue{UnionID,UUID,DPID}`
  - 带 T 变体：`oni.meituan.{unionID,uuid,dpid}T`；`FSS9ANCQ68.com.meituan.ONIID` 下 `oni.meituan.*`
  - 风控/网络：`com.sakguard.device.identify`、`com.sakguard.outidinfo`、
    `com.maoyan.uutix` 下 `sharkV2` / `PKTunnel` / `TNSecureKeyInfo_com.maoyan.uutix`
  - 其他：`bundleSeedID`
- 密钥类 3 项（SecKey；用途未逐项解析）
- 删除实验：`SecItemDelete(kSecClassGenericPassword)` → status 0（20 项全删）；
  `kSecClassKey` → status 0（3 项）；`kSecClassInternetPassword` → -25300（无此项）。

磁盘侧：`Documents/mmkv/mmkv.default`、`Documents/com.cipstorage.archiver/public/oneid_shared_oneid/ONIIOSystem`、
`Library/Preferences/com.maoyan.uutix.plist` 等；清理后重启会重建。

`extension` 字段在清身份后的**第二次**启动（`coldstart_..._205724`）变为
`{"source2":{"value":"","errCode":-34018,...},"source1":{"value":"","errCode":-34018,...},"source":""}`
（-34018 = errSecMissingEntitlement）；同一 App 的首次注册（`_205501`）该字段只有 `{"source":""}`。
可确定的是：ONI 的 keychain 读取路径在第二次启动时报权限缺失并回落本地存储，注册仍 code=0；
**不能**据此推断共享 keychain 组一定不可用（清单里确实存在 service 为 `FSS9ANCQ68.com.meituan.access`
的条目，但其 agrp 是本 App 组）。该差异的触发条件未闭合。

## 4. 生命周期矩阵（实测）

| 事件 | uuid | unionId | localId | keychain 项 | 证据 |
|---|---|---|---|---|---|
| 进程重启（不清数据） | 不变 | 不变 | 不变 | 不变；注册请求不再发出 | `coldstart_..._204542`、`_205724` |
| 清 data + 删全部 keychain 后重启 | **不变**（服务端 `extend from unionid` 返回） | **重新签发**（`find_by_idfv`，时戳更新） | **不变** | 重建（同 service 名） | `coldstart_..._205501` |
| 换 IDFV（未测，需卸载 Vendors 全部 App） | 预计变 | 预计新 | 预计变 | — | 未执行 |

结论：**服务端以 idfv 为设备主键**；本地 keychain/MMKV 只是缓存与 journal。删除本地状态不改变设备身份，
只触发一次 `find_by_idfv` 重新下发。

## 5. 离线算法对拍（①类，已验证）

| 字段 | 规则 | 验证 |
|---|---|---|
| `secondaryDeviceInfo.signature` | `md5(idfv)`（大写带连字符的 IDFV 字符串） | `md5("C7690BE5-5825-446E-8EA3-A266A5696A87") = c2b1f298051564a6aab3d873f83aa94c` ✅ 与请求体一致 |
| SAKGuard 设备指纹 | `sha1(idfv 的 32 字节 ‖ "iPhone9,4" ‖ "D111AP" ‖ "arm64" ‖ bundle)` | 运行期 CC_SHA1 输入/输出对拍：`357deb08d47187fcf908108a4bdd9464d9bddbde` ✅ |
| 时间戳盐串 | `sha1("<unix秒>-com.maoyan.uutix-uutix123456")` | `sha1("1793192103-com.maoyan.uutix-uutix123456") = 1506e618e464114ec276f0a76e6a994027800eae` ✅ |
| Cookies 指纹 | `sha1(<容器路径>/Library/Cookies/Cookies.binary + "cookies")` | 运行期对拍 ✅ |
| `localId` | 与 idfv 十六进制高度相关：50 位 = idfv_hex 前 14 位 + 2 位 + idfv_hex 后 18 位 + 16 位；两次清身份注册**完全相同** | 派生细节（插入的 2 位、尾部 16 位算法）**未闭合** |

注：`localId` 确定性意味着它不能作为"新设备"的随机种子；伪造新设备必须改 idfv 或走服务端新记录。

## 6. 下游消费者（注册后的实际使用）

注册后首页业务 API（`capture/coldstart_20261028_205724`）：

```
GET https://app.uutix.com/api/oversea/project/list/hotsTab?...
  uuid: 0000000000000FB97091ED5D243B2A1E38234E1E4629DA179315956280661930
  m-shark-traceid: 52120000000000000FB97091ED…nD9zdq<ts>.<rand>XjFHPs
  pragma-os: MApi 1.1 (mtscope 1.6.6 appstore; iPhone 15.8.8 iPhone9,4; a0d0)
  sakmodelsdkversionkey: 4.0.90
  cityid: 118 / language: zh-HK / nvt: 1 / sellchannel: 32 / clientplatform: 2
```

- 统计/配置通道把同一 64 位 ID 作为 `unionId` 查询参数：
  `catdot.dianping.com/broker-service/{commandbatch,metrictag}?…&unionId=0000…1930`
- `portal-portm.meituan.com/horn_ios/mergeRequest?…&id=0000…`（horn 配置拉取）
- **51 位 unionId 也进入下游**：`_205724` 的 horn 请求体（缓存条目列表）中，
  `lx_ios_sdk_env_force_online` 的查询串为
  `lx_app_name=uutix&lx_sdk_ver=4.40.2&lx_app_ver=1.6.6&lx_union_id=aa2dc5c4…821060&lx_os=ios`；
  同一 body 内其他 LX 条目（module_disappear / touch_event_track）的 `lx_union_id` 为空，
  `_205501`（注册当次）该字段也全为空 → 疑似写入后要到下一会话才被 LX SDK 读取。
  → 64 位 uuid 走 `uuid` 头 / `unionId=` / `id=`，51 位 unionId 走 `lx_union_id=`。
  （此前写"零命中"是只 grep 事件元数据、未解码 blob 的误判，已更正。）
- crash 上报 `fe_perf_crash.dreport.meituan.net/perf/crash` 带 **mtgsig v2** 头（见签名样本文档）。

## 7. 观察覆盖与盲区

已覆盖：DNS（含 NTP）、BSD socket、nw_connection、系统 libboringssl 的 TLS 明文（ALPN http/1.1 / h2）、
CommonCrypto（CCCrypt/CCCryptorUpdate/CCHmac/MD5/SHA1/SHA256）、SecItem 读取观察。

未覆盖/未触发：
- mtgsig v2 的 **算法**：已抓到 1 条头样本（crash 上报），未还原 a5/a7/a8/a9。
  `/mtgsig/v2/ext_api/*` 在冷启动未触发。
- siua：未作为请求头出现；horn 响应仅下发 `sakguard_dynamic_siua_keys` 加密配置。
- Medusa `sdk/report`：仅有静态端点，本轮未观察到上报。
- QUIC / shark 隧道：未观察到 QUIC 包；`m-shark-traceid` 只证明 shark 网络库参与。
- App 内静态链接 Cronet 的 TLS（若有）不可见；本轮所有明文均来自系统 libboringssl。
- 字段级加密：本轮 `extension` 为明文；`mHeDq0uu6wFT1RIF`（AES-128-ECB）未被使用。

## 8. 实验预算与失败记录（同字节请求未重放）

| 实验 | 动作 | 结果 |
|---|---|---|
| v1 hook（含不安全 ObjC wrap + CC 参数错位） | spawn 抓包 | 0.68s EXC_BAD_ACCESS（帧落在 Interceptor 蹦床）；已修 |
| 无 hook 对照 | spawn + resume | 存活 ≥36s → 崩溃来自 hook，不是越狱自退 |
| 修后抓包（已注册态） | spawn 120s | 117 flows，App 到首页 |
| 清 data+keychain 注册抓包 | spawn 165s | register ×2（200），App 21s 被 watchdog 0x8BADF00D 杀（scene-create 17.28s，首启重建重负载 + hook 开销；非内存错误） |
| 暖启动复抓 | spawn 120s | 116 flows，register ×1，首页业务 API 正常 |

同一注册请求未重复发送超过 3 次；本轮 register 共 3 次（2 次清身份后 + 1 次暖启动），未做同字节重放。
