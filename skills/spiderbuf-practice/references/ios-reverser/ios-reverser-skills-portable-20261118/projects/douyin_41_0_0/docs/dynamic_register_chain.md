# 抖音 41.0.0 冷启动设备注册全链（动态取证 / 传输层+网络层+协议层）

> 目标 App：`com.ss.iphone.ugc.Aweme` 41.0.0（CFBundleVersion 410017，CFBundleShortVersionString 41.0.0）
> 设备：iPhone 7 Plus `iPhone9,4` / iOS 15.8.8 (19H422) / UDID `RETIRED_DEVICE_UDID`，palera1n rootless 越狱
> 证据来源：本目录 `capture/`、`artifacts/` 下的三次首装抓包（prewipe/fresh1/fresh2/fresh3）+ 静态队友报告（`docs/static_a_*`、`docs/static_b_*`、`docs/static_c_*`）
> 日期：2026-11-16（Asia/Shanghai）

## 1. 结论摘要（按证据强度）

| # | 结论 | 证据 | 强度 |
|---|---|---|---|
| 1 | 冷启动首装注册链 = 隐私同意后 → privacy-policy-statistics → privacy/setting/change → log.snssdk device_sdk/stats_collect → **`POST klink.amemv.com/service/2/device_register/`（body tc 加密、device_id 空、is_activated=0）** → app_alert_check → settings/v3 → MSSDK 指纹链 | fresh1/fresh3 时间轴（`artifacts/flows_fresh1*.json` / `flows_fresh3_selected.json`） | 强（双样本一致） |
| 2 | 注册 body 明文体 = 顶层 `magic_tag`+`header`（45 字段）→ JSON → gzip → tc 加密；明文已取到 | fresh3 body hook（`artifacts/register_body_fresh3`、`artifacts/tc_fresh3/*`） | 强（gzip 长度自洽+静态函数链一致） |
| 3 | tc 容器 = 6B `74 63 05 10 00 00` + 32B nonce + AES-128-CBC(PKCS7)(SHA-512(plain)64B‖plain)，总长 = 38+ceil16(64+len) | 27 个容器长度校验 25 精确命中 + 静态函数级还原（task-2） | 强（动态+静态双向） |
| 4 | 双清后 device_id/install_id 不重置，`new_user=0`；而 client_did/egdi/AWEClientDeviceID 每次新 → 服务端设备身份由稳定指纹映射（疑 IDFV/MSSDK 指纹），不依赖 App keychain | prewipe vs fresh1/2/3 keychain+响应对比 | 中强（行为学一致，服务端映射机制未直证） |
| 5 | 登录引导前 guest feed 已通；隐私同意是注册链的分界点，但静态上注册触发与隐私门控解耦（`TTInstallIDManager -init` 即触发） | fresh1 +83154ms 前后、static_c ⑦ | 中强 |
| 6 | 签名头全部为协议级 header 注入，非 TLS 层：`x-gorgon`/`x-helios`/`x-medusa`/`x-khronos`/`x-ss-stub` 等；`x-argus`(4B)/`x-ladon`(4B 全0) 本次为小值/占位；BD Ticket Guard 为 HMAC(32B) 内容签名 + 双向证书 | fresh1/3 headers + HMAC hook 77 条 | 中（值谱系有；生成函数待静态收口） |

## 2. 观察方法（覆盖与盲区）

Hook 清单（`hooks/`）：

| 脚本 | 观察点 | 覆盖 |
|---|---|---|
| `ssl_capture.js` | `SSL_write`/`SSL_read`（`libboringssl.dylib` + App 内 `boringssl`）、`SSL_get0_alpn_selected` | TLS 明文（h1/h2 帧）、ALPN、连接/证书 |
| `ssl_capture.js` | `_ZN15TnetQuicRequest10AddHeadersEPKcS1_b`、`_ZN15TnetQuicRequest11SendRequestEPKcib` | TQUIC 兜底（本次三次首装 QUIC 均为 0 条） |
| `ssl_capture.js` | `connect`/`getaddrinfo`/`CCCrypt`/`CCCryptorCreate`/`CCHmac` 等 | DNS/连接、Crypto 旁证（tc 不走 CCCrypt，见 §8） |
| `body_capture.js` | `-[NSData(DataDecorator) bd_dataByDecorated]`、`-[NSData(Godzippa) dataByGZipCompressingWithError:]`、`-[NSData/NSString(BDESword) bd_packedData]`、`-[NSMutableURLRequest setValue:forHTTPHeaderField:]`、`setHTTPBody:` | **body 明文前象**（tc 入/出、gzip 入/出、header 写入 + URL 关联） |
| `kc_dump.js` / `scripts/kc_snap.py` | 进程内 `SecItemCopyMatching`（继承 App entitlements，securityd 给明文） | keychain 明文（genp/inet/keys × 4 个 access group） |
| `scripts/tap.py` + `hooks/tap_probe.js` | ObjC runtime C API 遍历 `UIApplication.windows`，`sendActionsForControlEvents:` 点「同意」 | 首装隐私弹窗自动化 |

盲区（诚实标注）：
- **TQUIC/QUIC 未覆盖到实际流量**：三次首装 ALPN 只有 h1/h2，QUIC 计数为 0；若某些请求走 QUIC 会漏（本次注册链未走）。
- WebSocket（`frontier100-aweme.amemv.com/ws/v2`、`bytelink100-ws-hl.amemv.com/bytelink/wss/v1`）走 h1 明文，能看到 URL 与帧，但长连接后续帧未做业务解码。
- `bd_dataByDecorated` 只覆盖 NSData 类别路径；若存在直接 C 实现的 tc 旁路（未见）会漏。
- 静态线：`x-helios`/`x-medusa` 在 AwemeCore 字符串扫描 0 命中（task-2），值生成函数未定位（task-4 跟进中）。

## 3. 清态与首装实验（三次双清）

清态配方（每轮，全部由 root SSH 执行，`projects/douyin_41_0_0/scripts/kc_clean.py` + 手工 rm）：

```sh
# 1) 进程内 keychain 三 class 全删（App 身份执行，securityd 明文删除；race-free）
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\kc_clean.py
# 2) 杀进程、清数据容器 + App Group（保留 metadata plist 是安全做法）
killall -9 Aweme
C=/var/mobile/Containers/Data/Application/B7B5C674-FE4C-4699-9EC7-D044BFA9CBB6
G=/var/mobile/Containers/Shared/AppGroup/712AB8AE-CDD4-4EEB-9321-7266ADD6DFD2
find "$C" -mindepth 1 ! -name '.com.apple.mobile_container_manager.metadata.plist' -exec rm -rf {} +
find "$G" -mindepth 1 ! -name '.com.apple.mobile_container_manager.metadata.plist' -exec rm -rf {} +
killall -9 cfprefsd
```

> 坑：第三轮（fresh3）用了 `rm -rf "$C"/*(N)` + `"$C"/.[!.]*(N)`，把 metadata plist 一并删了；App 仍能冷启动（系统重建容器），但**下轮必须显式排除**。回滚材料：`artifacts/aweme_container_prewipe.tar`、`artifacts/aweme_group_prewipe.tar`（含原 metadata）。

三次实验：

| 轮次 | 抓包产物 | 规格 | 关键差异 |
|---|---|---|---|
| prewipe（warm，已注册） | `capture/douyin_prewipe_20261116_141855.jsonl` 37.0MB | 120s，--kc | 第一次基线（device_id 已存在，注册请求 `is_activated=0` 但 device_id 有值） |
| fresh1（第 1 次双清） | `capture/douyin_fresh1_20261116_142430.jsonl` 62.0MB | 120s，--kc | 首次抓到空 device_id 注册；**tc 明文体未拿**（body hook 还没上） |
| fresh2（第 2 次双清） | `capture/douyin_fresh2_20261116_142746.jsonl` 35.5MB | 600s，--kc | 复现一致：did/iid 不变、new_user=0、egdi/cdid 新 |
| fresh3（第 3 次双清） | `capture/douyin_fresh3_20261116_144214.jsonl` 103.1MB + `douyin_body_fresh3_*.jsonl` 1.35MB | 420s，--kc --body | **拿到 tc 明文体**（注册 body 45 字段） |

隐私弹窗自动化：每次 spawn 后 ~32s 用 `scripts/tap.py` 点 `AWEPrivacyPaperworkView` 的「同意」（`CLICKED [{"cls":"AWEUIButton","label":"同意"}]`）。弹窗在 `UIWindow` 内，外层 `AWEMaskWindow`/`AWELoginWindow`；第二层「温馨提示」有「同意并继续」。

## 4. 首装注册时间轴（fresh3，t0 = 抓包首事件；注册请求 t_req=1794811374.85）

| 相对时刻 | 请求 | 备注 |
|---|---|---|
| +~0 | `dig.bdurl.net/q?host=<域名>&ttl=1&aid=1128...` ×29 | 字节系 DNS 预探测（security.snssdk.com / api3-*.amemv.com / 各类 CDN） |
| +0.2s | `POST security.snssdk.com/api/byte/config/v5/` | 全局配置（tc 加密，854B 容器） |
| +0.4s | `GET zlink.ugsdk.cn/service/settings/v3/` | UG SDK 设置（**隐私同意前**） |
| +0.5s | `GET is.snssdk.com/service/settings/v3/` ×4 | `is_ios_fold=0`、`app_name=aweme` |
| — | `POST api3-core-c.amemv.com/aweme/v2/feed/`（92KB） | **guest feed：隐私同意前就给**（未注册也可拉） |
| +14s（≈隐私点击后） | `POST api3-normal.amemv.com/aweme/v1/privacy-policy-statistics/report/`（22B） | 隐私同意后的第一个上报 |
| +14.67s | `POST .../service/settings/v2/`、`GET .../service/1/app_notice_status/`(1286B)、`POST .../privacy/setting/change`(32B) | |
| +14.75s | `POST log.snssdk.com/service/3/device_sdk/stats_collect/` ×2（854B/2038B） | 注册前置埋点 |
| **+14.85s** | **`POST klink.amemv.com/service/2/device_register/?...`（1414B body）** → 200 | **注册主请求** |
| +14.855s | `GET klink.amemv.com/service/2/app_alert_check/?mcc_mnc=310240&idfa=...&vid=DA67F3D8-...`（device_token 空） | 与注册同毫秒；`vid` = IDFV |
| +15.38s | `POST log0-misc-hl.amemv.com/service/2/app_log/`（22102B） | 日志上报 |
| +15.51s | `POST saveu.zijieapi.com/api/byte/config/v5/` | |
| +17.56s | `POST api3-platform-m.amemv.com/aweme/homepage/combine/?scene=agreed_privacy`（3028B） | 隐私同意后的主页请求 |
| +18.06s | `POST mssdk.zijieapi.com/sdi/get_token`(1268B)、`/ri/report`(6002B)、`/dc/rnd`(2404B) | MSSDK 指纹链起点 |
| +18s 起 | `mssdk*/ri/report` 每 ~0.8–1s 一条（6.2KB ×10） | 指纹持续上报 |
| 每 20s | `app_log`（iid=…）| |

fresh1 同一形态（注册在 +101.4s，因隐私点击更晚；同意前已有 feed/byte/config；`klink5-lq.amemv.com` 为 warm 态域名变体）。

## 5. 注册请求全量（fresh3，`artifacts/register_fresh3/register_request_meta.json`；flows_fresh3.json[198]）

```
POST https://klink.amemv.com/service/2/device_register/?device_id=&is_activated=0&aid=1128&tt_data=a
  &in_sp_time=1&need_personal_recommend=1&version_code=41.0.0
  &js_sdk_version=4.33.0.1&tma_jssdk_version=4.33.0.1&app_name=aweme&app_version=41.0.0
  &is_ios_fold=0&channel=App%20Store&mcc_mnc=310240&aid=1128&minor_status=0&screen_width=1242
  &klink_egdi=AAKD_M3W0Jvx50R7AUbVD408GriWgfHm9l8I1wBLKvWYS5Z2EW9XWwDI
  &cdid=CAA05B32-9A9C-4D65-A070-3E116435DFAD&os_api=18&ac=wifi&os_version=15.8.8&is_guest_mode=0
  &device_platform=iphone&build_number=410017&is_vcd=1&device_type=iPhone9,4
  &package=com.ss.iphone.ugc.Aweme&appTheme=light
  &cronet_version=8bda9362_2026-09-14&ttnet_version=4.2.278.16-douyin&use_store_region_cookie=1
HTTP/2.0
Content-Length: 1414
```

**关键 query**：`device_id=`（空 = 首次注册）、`is_activated=0`、`tt_data=a`（body 走 tc）、`klink_egdi`、`cdid`、`mcc_mnc=310240`（US 运营商）、`channel=App%20Store`、`os_api=18`（iOS 15？上报值）、`is_guest_mode=0`。

请求头（28 个，原样见 meta json）：

| 头 | 值（fresh3） | 说明 |
|---|---|---|
| content-type | `application/octet-stream;tt-data=a` | body 容器标记 |
| content-length | 1414 | = tc 容器长度 |
| x-tt-request-tag | `t=0;n=1;s=0` | static_c：`n=<needNewUserTag>`；`n=1` = 未注册 |
| x-argus | `7aX6ag==`（4B） | 小值；静态未定位生成器 |
| x-ladon | `AAAAAA==`（4B，全 0） | 占位/小值 |
| x-gorgon | `840400110000e8cf0138c5d2bd33def28e59488bdda254216336`（20B hex） | 静态只有头名 |
| x-helios | `XFYeWIGRq1TR++4Mu1wMgQ71y7VFUtfWeTmrGX7ISCNSp0eX`（40B b64） | AwemeCore 静态 0 命中 |
| x-medusa | ~660–700B base64 blob | AwemeCore 静态 0 命中 |
| x-khronos | `1794811373` | unix 秒，与 t_req 同期 |
| x-ss-stub | `29C749717CDEC42A44DCDCFD9BE77917`（16B hex） | 每请求不同 |
| x-ss-dp | `1128` | aid |
| x-tt-trace-id | `00-e3182ab70101bff15a0959dacde10468-e3182ab70101bff1-01` | |
| bd-ticket-guard-* | client-data / static-sign / sec-ts / ree-public-key / version / iteration-version | 见 §9 |
| cookie | `passport_csrf_token_default=0697fce4db7c6dd1c79546a6aeffa14e` | |
| tt-request-time | `1794811373705` | 毫秒时间戳 |
| user-agent | `Aweme 41.0.0 rv:410017 (iPhone; iOS 15.8.8; zh-Hans_US) Cronet` | |
| passport-sdk-version / settings | `7.2.20-rc.1` / `device_transfer_s_0,device_transfer_ab_1` | |
| sdk-version | `2` | |
| x-vc-bdturing-sdk-version | `4.2.2` | 验证码/Bot 风控 SDK 版本 |

## 6. 注册 body 明文（`artifacts/register_body_fresh3`，3313B 文件；顶层仅 `magic_tag`+`header`）

链：`header dict(45 字段)` → JSON（compact 2471B）→ gzip（1306B）→ tc（1414B）→ `setHTTPBody:`。
（gzip 长度自洽：compact 重序列化 2471B → gzip 1302B，实测 1306B，差 4B 为 gzip 头/mtime/level 差异。）

`header` 字段表（节选，完整 45 键见 artifacts 与下文谱系表）：

```json
{
 "magic_tag": "ss_app_log",
 "header": {
  "listing_region_code": "HK", "region": "US", "app_region": "US",
  "access": "WIFI", "carrier": "Carrier", "carrier_region": "us", "mcc_mnc": "310240",
  "os_version": "15.8.8", "os": "iOS", "os_api": 18,
  "device_model": "iPhone9,4", "model_display_name": "iPhone9,4", "display_name": "抖音",
  "hardware_model": "D111AP", "cpu_num": 2, "mem_total": 3144810496,
  "disk_total": 127968497664, "resolution": "1242*2208",
  "cdid": "CAA05B32-9A9C-4D65-A070-3E116435DFAD",
  "vendor_id": "DA67F3D8-3895-44D1-A2D0-795C4C0D644C",
  "phone_name": "867e57bd062c7169995dc03cc0541c19",
  "klink_egdi": "AAKD_M3W0Jvx50R7AUbVD408GriWgfHm9l8I1wBLKvWYS5Z2EW9XWwDI",
  "device_token": "", "idfa": "00000000-0000-0000-0000-000000000000",
  "auth_status": 2, "scene": 0, "sdk_version": 265, "is_jailbroken": false,
  "boot_time": "1794634994.611025", "mb_time": "1786442166.472656",
  "tz_name": "US/Pacific", "local_tz_name": "US/Pacific", "tz_offset": -28800, "timezone": -8,
  "language": "zh-Hans-US", "locale_language": "zh-Hans-US", "app_language": "zh",
  "user_agent": "Aweme 41.0.0 rv:410017 (iPhone; iOS 15.8.8; zh-Hans_US) Cronet",
  "app_name": "aweme", "app_version": "41.0.0", "channel": "App Store",
  "package": "com.ss.iphone.ugc.Aweme", "aid": 1128,
  "is_upgrade_user": false, "user_period": 0, "enterprise_user_type": 0,
  "custom": { "cold_boot": 1, "launch_mode": "main", "build_number": 410017,
              "client_ipv4": "209.137.178.243", "earphone_status": "off",
              "loc_switch": false, "app_region": "US", "app_language": "zh",
              "libra_client_experiments_info": { "layer_login_device_id_check_type": 754,
                 "layer_no_did_feed_request_server_opt_dev_t": 808, "layer_delay_did": 613,
                 "...": "共 10 条 layer_* 实验位" } },
  "ipv6_list": [{ "client_anpi": "fe80::1816:cbff:fe82:cf75" },
                { "client_tun": "fe80::2d07:6486:795c:479c" }, "...", { "198.18.0.1": true }],
  "phone_name": "867e57bd062c7169995dc03cc0541c19"
 }
}
```

要点：
- **`vendor_id` = `-[UIDevice identifierForVendor]`（IDFV）= app_alert_check 的 `vid`**；静态已定位 `vendor_id ← identifierForVendor`（body 组装 block 0x12cfe25c）。
- **`phone_name` 是 32 hex（867e57bd…）**，不是设备名 → 疑似设备指纹散列（来源未解，UNVERIFIED）。
- **`is_jailbroken=false`**：rootless 越狱未被识别（与 §11 风控关系重要）。
- **`cdid` = 本安装新生成**（fresh1/2/3 各不相同；prewipe 为 F422179D-…），与 keychain `kClientDIDStorageKey` 同源。
- **`klink_egdi` 由本地生成并随 query+body 双份发送**，服务端响应会**下发新的 egdi**（见 §7）。
- `header` 无 `device_id`/`install_id`（首装态）；`device_token` 空。

## 7. 响应全字段（200，`register_request_meta.json`）

```json
{"server_time": 1794811375,
 "device_id": 234668571821418, "install_id": 2803134721164048,
 "device_id_str": "234668571821418", "install_id_str": "2803134721164048",
 "klink_edi": "vQHxeQeT/S/e1CPFhbD2bEK52OFGwnABZeaQTaesvKDaKmjdeTdEkNCSenq8z46KBA==",
 "klink_eii": "vQEMulwx3aB6bDQJ2TX1tg75kXBffUHv7VdQ+9c19LpVxYwIs6EZoU8x6Cuxfrr5qas=",
 "klink_egdi": "AAL-uP4HasNszLKT52hatH9KaI5KuhOluYrT_I4T4BzasNRqUVje7Sjv",
 "new_user": 0,
 "device_token": "AAAZRHFRODSXFX7TAKC76OI23CE5GYURXNZ72H574ORUPKJ265LJ6SGH3D775NZMGS47EA44C3YHCR5T2KQFT43MYPLGJTFAP5EWRHJAHSRUY577XXGTQVBLWTL7I4KZ62NUUHOTMV4AA54OP56DWEA",
 "dtrait_pk1": "<b64 PEM RSA public key>", "dtrait_pk1_version": "a0",
 "dtrait_pk2": "<b64 PEM RSA public key>", "dtrait_pk2_version": "b0",
 "dtrait_version": 0,
 "dtrait_token": "v0_k2PaG+pHENZYDCW95SDlVFGT/kue8yPxhLaW6Gtgfx5IODKHmPAzoF+t0h0qPVdSIWImxjKir434ymRx3P0w8K8QmfFKiPNOTN6LvsU6Oyt1mjZOY/7ZLFJYSlJdZ+laHHXBWjeNcuTDNAQWbNRqxSy595F6q6TMH9rKgU35GACnSwQO/Q02kPvrZR9Gimu+"}
```

- 响应头另有 `bd-ticket-guard-server-cert`（base64 PEM，CN=`ticket_guard_ca_ecdsa_256`，已存 `artifacts/register_fresh3/ticket_guard_server_cert.pem`）。
- 三次首装（prewipe/fresh1/fresh2/fresh3）**device_id 恒为 234668571821418、install_id 恒为 2803134721164048、new_user 恒 0**；`klink_edi/eii/egdi`、`device_token`、`dtrait_token`、RSA 公钥每次都新 → 服务端把稳定指纹映射到同一设备档。
- 响应 egdi（`AAL-uP4…`）≠ 请求 egdi（`AAKD_M3…`）；fresh2 的 keychain 事后值 = 响应值 → **响应 egdi 会覆盖本地存储**（`kKlinkEgdiStorageKey`）。

## 8. tc 容器与加密（详见 `docs/dynamic_tc_container.md`）

- 动态 hook 点：`-[NSData(DataDecorator) bd_dataByDecorated]` 入参 = gzip 后明文体（1306B），返回值 = tc 容器（1414B）。
- 实测容器头：`74 63 05 10 00 00` + 32B nonce（`792b26abd20dec68d948da7ca1ab45367e95ea7c22cf42133ef33e24e01088d8…`）+ 密文。
- **长度公式（首装 27 个容器：25 精确命中，另 2 个差 16B 为事件跨线程配对误差；已注册态 9 个容器：9/9 全命中；累计 36 个）**：`len = 38 + ceil16(64 + len(plain))`。
- **静态+动态已闭环（task-4 收口）**：tc 明文缓冲 = `SHA-512(原文)64B ‖ 原文`（SHA-512 IV/K 常量在 `__const 0x2A0B97D0/0x2A0B9550`，实现 0x12D2463C/F8/0x12D24A44）；**KDF 已解**：`key1/key2 = SHA-512( SHA-512(nonce32) ‖ X )[0:32]`，X = 64B 静态常量 @`__TEXT,__const 0x2A61D9F0`（VM 程序 0x2A0B9370 → 解释器 0x12D22968 产出，与 nonce 无关）；**nonce 来源** = 0x12D221A4 `srand(time(NULL))` 后逐字节 32× libc `rand()`；AES-CBC(PKCS7) 主体 0x12D26468。动态 oracle 交叉验证：8/8 + 15/15 三元组与静态公式逐字节一致、15/15 容器解密成功（含本次注册 1462B → 1350B gzip 明文）。详见 `docs/dynamic_tc_container.md` §4、`docs/static_b_header_gen.md`。
- 观察：同一批 4 个容器（854/1510/1414/1286）复用同一 nonce 前缀 → nonce 生成策略（每容器随机 vs 批次/会话复用）待静态确认。

## 9. 签名 / 风控头谱系（动态证据）

### 9.1 BD Ticket Guard（request 内容签名 + 双向证书）
- 动态 hook `HMAC` 77 条：明文串 `ticket=&path=<url-path>&timestamp=<unix>`，`klen=32`、`dlen=32`，算法槽 alg=2。
  - 例：`/service/2/device_register/&timestamp=1794810372`（fresh1）、`/privacy/setting/change&timestamp=1794810380`。
- 头：`bd-ticket-guard-client-data`（b64 JSON `{"req_content":"ticket,path,timestamp","req_sign_ree":"<32B b64>","timestamp":<unix>}`）、`bd-ticket-guard-static-sign`（ECDSA P-256 签名）、`bd-ticket-guard-sec-ts`（服务端下发时间令牌）、`bd-ticket-guard-ree-public-key`、`bd-ticket-guard-version=3`、`bd-ticket-guard-iteration-version=3`。
- 服务端回 `bd-ticket-guard-server-cert`（PEM 证书链）→ 双向设备/服务互证面。
- 归因：`ticket` 值为空（首装无 ticket），签名核心在 `req_sign_ree`；生成函数待静态收口（task-4）。

### 9.2 其他头
- `x-gorgon`（20B hex，形如 `8404 0011 0000 …`）：每次不同但同族（首 4 位 8404）；静态仅定位到头名表（0x12ECFB34），生成点未定位。
- `x-helios`（40B b64）、`x-medusa`（~660B）：AwemeCore 静态字符串 0 命中 → 运行时生成/非 bundle 组件（UNVERIFIED，task-4）。**运行时扫描加证**：`str_scan.js` 扫全部 853 个非已确认模块的内存（ascii + 大小写 + utf16le 变体、正控制 Content-Length 有命中）→ `x-helios`/`x-medusa` 仍 0 命中 → 头名大概率运行时拼接/混淆或来自非字符串资源。
- `x-argus`（4B `?aL6ag==` 族）、`x-ladon`（4B 全 0）：本次首装为小值/占位；mssdk 请求同族（`DaL6ag==`）。
- `x-khronos` = unix 秒；`x-ss-stub` = 16B hex（每请求随机/哈希）；`x-vc-bdturing-sdk-version=4.2.2`。
- **`x-tt-dt` = `device_token`（动态确证）**：已注册态 register 请求的 `x-tt-dt` 与同一请求 body 明文里的 `device_token` **逐字节相等**（均 151B）。首装时 token 为空 → 注册请求无 `x-tt-dt`；注册后所有请求都带（postreg2：50/73 flows 带 x-tt-dt）。下一次冷启动（kcboot 15:03:35）的 register 请求 `x-tt-dt` = **上一轮 postreg2 响应下发的新 token（`AAA3V5QI…`，逐字节一致）** → 服务端下发 token 在下一次冷启动被回传，闭环成立。
  - 注入层：body hook 的 ObjC `setValue:forHTTPHeaderField:` 事件里**没有** `x-tt-dt` → 与 x-gorgon 族一样在 TTNet 原生层注入（static 的 `+[TTInstallIDManager addDTokenForRequest:] 0x12b8f51c` 是候选，但未见 ObjC setValue 调用 → 层级待定，UNVERIFIED）。
- `x-tt-request-tag`：首装 `t=0;n=1;s=-1`（needNewUserTag=1）→ 已注册态 `t=0;n=0;s=0`（n=!isDeviceRegistered，实测吻合）。

## 10. keychain 三态对比（明文值来自进程内 dump）

| 项 | prewipe（warm） | spawn 后 ~150ms（fresh3） | 注册后（fresh2 实测） | 归因 |
|---|---|---|---|---|
| `TTInstallKeyChainService/kDeviceIDStorageKey` | `234668571821418` | **不存在** | `234668571821418` | ③服务端下发→落地（值跨清态不变=服务端映射） |
| `TTInstallKeyChainService/kClientDIDStorageKey` | `F422179D-CD46-49A0-8F97-1D4CCE991BC7` | 不存在 | `A4735919-4FB5-40EE-A156-6F2A897B8249` | ②本安装生成（=body.cdid） |
| `TTInstallKeyChainService/kKlinkEgdiStorageKey` | `AAI4poPJhG9znwab2Ax2zEFJ2j4RDcbvNvZlfvwMjbJsEWVOI1ZfI7xN` | `AAKbiodtH5ILM6PJK8psZt6cg_OW6whLvEUl1EpqP6NzcG0E-7fv9b41`（spawn 早期，fresh2） | `AALjtX3X_EbDjJNl9ZtbuhmIV3ZhAep29wYCoqa7Xm5o-KH2k-gqNcZl` | ②本地生成→③服务端换发覆盖 |
| `BTD_KeyChainService/AWEClientDeviceIDKeychainKey` | `{"AWEClientDeviceIDKeychainWrapperKey":"1014354259"}` | 不存在 | `"1824297142"` | ②安装态 |
| `kBDTGKeychainService/*`（ree/tee 公私钥、client/server cert、SN） | 有全套 | spawn 即重建（BDTG 公钥+HasCreatePrivateKey+证书+SN） | 有 | ②设备证明（BDTG=字节 TEE/证书面） |
| `BDCommonClientABTestKeychain/*`（4 项） | 有 | spawn 即重建 | 有 | ②实验分组缓存 |
| `com.bytedance.safeguard.service` | 524B bplist | spawn 即重建 | 有 | ②风控 SDK 状态 |
| `TTAChainLoginUser`（acct=1128） | 306B bplist | spawn 即重建 | 有 | ②账号链状态 |
| `SharedJXDeviceInfo/jx_device_info`、`SharedLGDeviceInfo/lg_device_info` | 320B/277B bplist | 0（spawn 早期） | 0 | ③合作方（京东/立购?）设备 ID，注册/登录后才写 |
| `SharedCJPay`（3JTPEA4UU7.SharedCJPay） | 0 | 0 | 0 | 支付组件本安装未初始化 |
| kSecClassKey（SharedLogin） | 2 条（140B DER + 0B） | spawn 早期 2 条（140B+0B） | 2 条 | ②BDTG/TEE key 句柄 |

结论：
- **TTInstall 自身不用 keychain**（静态 task-3：ID 落 `ttinstall_ids.plist` + NSUserDefaults + iCloud；`isDisableKeychain` 只是配置位），所以 keychain 清零 ≠ did 重置（实测 did 不变，与静态一致）。
- 每次启动重建的是 BDTG/egdi/safeguard/ABTest 等 SDK 状态项；身份项（did/egdi）在注册阶段才写。
- App Group（`group.com.ss.iphone.ugc.Aweme.extension`）内容：`push_extension.plist`、`sec_uid_storage_file` 等，已随每轮清空。

## 11. MSSDK 指纹链（fresh3，注册后 18s 起）

```
POST https://mssdk.zijieapi.com/sdi/get_token?...&iid=2803134721164048&did=234668571821418
   &device_id=234668571821418&sdk_ver=v04.10.05-ml-iOS&sdk_ver_code=67765505
   &app_ver=41.0.0&version_code=410017&aid=1128&client_type=inhouse&region_type=ml&mode=2
   headers: sdk_aid=3019, UA=ByteDance-MSSDK, cookie ttreq=1$<hash>, x-ss-stub/x-argus/x-ladon/x-gorgon/x-khronos/x-medusa
   body: protobuf(08c4908082041002180222a008…) 1268B → resp 258B protobuf (br)
POST https://mssdk.zijieapi.com/ri/report   body 6002B protobuf → 每 ~1s 一条（6.2KB×10）
POST https://mssdk.zijieapi.com/dc/rnd     body 2404B protobuf → resp 60B
POST https://mssdk3-normal-lq.zijieapi.com/ri/report ×N（域名变体）
```
- MSSDK 报送设备指纹（`did`+`iid` 绑定），是服务端"双清后仍识别同一设备"的最可能来源之一（假设，未直证）。
- 与 awemels（抖音生活服务）同源先验一致（`/dc/rnd`、`/ri/report`、`/sdi/get_token`、`/pilvinen/...`）。

## 12. 参数谱系表（请求侧字段级；①②③ = 客户端纯算 / 设备·安装态 / 服务端下发透传）

| 字段 | 来源 | 生成/取值 | 生命周期与绑定 | 单变量验证状态 |
|---|---|---|---|---|
| `device_id`（query，首装空） | ③ 服务端下发 | 注册响应 `device_id` | 永久绑定设备档；双清不重置（实测 4 次一致） | 实测：空→服务端返回固定值 |
| `is_activated` | ② 本地状态 | NSUserDefaults 三键（static_c ①式结论） | 首装 0；激活后 1 | 实测首装=0；激活后态未单独实验 |
| `aid=1128` | ① 常量 | — | 固定 | — |
| `tt_data=a` | ① 常量 | — | 固定（body 走 tc 标记） | — |
| `channel=App%20Store` | ② 安装渠道 | 安装来源 | 随安装 | — |
| `mcc_mnc=310240` | ② 网络态 | 当前 SIM/网络 | 会话 | — |
| `klink_egdi`（query+body） | ② 本地生成 | 56B base64；每安装/启动变 | 注册前本地值；响应换发覆盖（fresh3 响应值 == postreg keychain 值，逐字节一致） | 实测三次值不同、响应后 keychain 更新 |
| `cdid` | ② 本安装生成 | UUID，=`kClientDIDStorageKey` | 安装级 | 实测三次新值 |
| `vendor_id`（body） | ② IDFV | `[UIDevice identifierForVendor]` | 安装级（同 vendor 不变）；=app_alert_check vid | 实测=vid；静态定位生成点 |
| `phone_name`（body） | ② 指纹散列？ | 32 hex，来源未解 | 未知 | UNVERIFIED |
| `idfa` | ② | 全 0（未授权 ATT） | — | 实测 |
| `is_jailbroken` | ② | rootless 未识别→false | — | 实测 false |
| `boot_time`/`mb_time` | ② 设备态 | 启动时间/主板时间 | 会话 | 实测 |
| `client_ipv4`（custom） | ② 网络态 | 出口 IP | 会话 | 实测 209.137.178.243 |
| `app_version`/`build_number` | ② | 41.0.0 / 410017 | 版本级 | — |
| `region`/`listing_region_code`/`app_region` | ②/③ | US/HK/US（LG 区域） | 账号/设备区域 | 实测 |
| `libra_client_experiments_info` | ③ 服务端配置 | 10 条 layer_* 实验位 | 配置级 | 实测（含 device_id 检查/layer_delay_did 等） |
| `device_token`（body 首装空） | ③ | 响应 `device_token` | 响应后存本地；后续请求带 | 实测空→响应值；已注册态 body 带上一轮旧值 |
| `device_id`（body，已注册态新增） | ③ 服务端下发 | = 响应 `device_id`；首装 body 无此字段 | 注册后每次冷启动携带 | 实测（postreg2 body，45→49 字段） |
| `install_id`（body，已注册态新增） | ③ 服务端下发 | = 响应 `install_id` | 同上 | 实测 |
| `device_init_time`（body，已注册态新增） | ② 本地状态 | `1786441991.790270749`（与 `mb_time` 同族时间值） | 安装/设备级 | 实测存在；语义 UNVERIFIED |
| `disk_mount_id`（body，已注册态新增） | ② 设备态 | `E45F362A…43580@/dev/disk0s1`（APFS 卷哈希 + 设备路径） | 设备级 | 实测存在；语义 UNVERIFIED |
| `magic_tag="ss_app_log"` | ① 常量 | — | — | 实测 |
| `x-khronos` | ① 本地时间 | unix 秒 | 单请求 | 实测与 t_req 同期 |
| `x-argus`/`x-ladon`/`x-gorgon`/`x-helios`/`x-medusa`/`x-ss-stub`/`x-tt-trace-id` | ① 客户端算（生成函数未定位） | 头值 | 单请求 | 值已抓；生成算法 UNVERIFIED（task-4） |
| `x-tt-dt`（已注册态） | ③ 服务端下发（穿透） | = body `device_token`（逐字节相等，151B）；首装为空不发 | 注册响应后写入；每次请求回传 | 实测两次冷启动轮换闭环 |
| `bd-ticket-guard-*` | ①/③ 混合 | HMAC(32B) 内容签名 + 服务端下发的 sec-ts/ticket | 单请求/短周期 | HMAC 明文已抓；签名输入结构待收口 |
| `body 容器 tc nonce`（32B） | ① 本地生成 | 0x12D221A4 `srand(time(NULL))` → 32× libc `rand()` | 单容器 | 静态定位 + 动态 KDF 探针 8/8、15/15 验证 |
| `body 容器 AES key1/key2` | ① 本地算 | `SHA-512( SHA-512(nonce32) ‖ X )[0:32]`，X=64B@`__TEXT,__const 0x2A61D9F0` | 随 nonce | 动态三元组 15/15 逐字节一致；15/15 容器解密成功；`static_b_tc_offline.py` 可离线复现 |
| `body 明文 → gzip → tc` 容器 | ① 本地算 | `6B "tc\x05\x10\x00\x00" + nonce32 + AES-128-CBC(key1, iv=key2, PKCS7(SHA-512(plain)64B‖plain))` | 单请求 | 首装 1414B/已注册 1462B 字节级复现（byte_exact=True） |

## 13. 已注册态冷启动对照 + keychain 生命周期闭环（postreg / postreg2）

三次首装（fresh1/2/3）证明"空态 → 注册"。为回答"注册后冷启动是否还注册、body 是否带身份、keychain 是否闭环"，做两次**已注册态**冷启动抓包（不清态）。

| 实验 | 命令（14:57 / 14:59） | 产物 | flows |
|---|---|---|---|
| postreg | `capture.py 90 --kc --tag=postreg` | `capture/douyin_postreg_20261116_145737.jsonl`（SSL W=257/400325B，R=1740/9142822B，ALPN h1 34/h2 1893，keychain items 40） | `artifacts/flows_postreg.json` 95（h2 88/h1 7） |
| postreg2 | `capture.py 90 --kc --body --tag=postreg2` | `capture/douyin_postreg2_20261116_145935.jsonl` + body jsonl | `artifacts/flows_postreg2.json` 73（h2 70/h1 3） |

**结论 1：每次冷启动都会调用 device_register（不是只在首装）**
- postreg flow[33] / postreg2 flow[31]：`POST klink5-lq.amemv.com/service/2/device_register/?device_id=234668571821418&is_activated=0&...` → 200。
- 与首装差异：query 里 `device_id` 出现两次（固定参数 + 业务参数），另带 `cdid=CAA05B32-…`、`iid=2803134721164048`；`is_activated` 仍 0。
- 语义：device_register = "首装注册 / 已注册续期"合一；空 did → 首装；有 did → 冷启动刷新凭证（egdi / device_token / dtrait 轮换）。

**结论 2：已注册态 body 明文**（`scripts/reg_body_scan.py`；坑：`_b64` 是 base64，不是 hex）
- 2304B JSON → gzip 1351B → tc 容器 **1462B** → 请求头 `content-length: 1462`（tc 长度公式**第三次精确命中**）。
- header 字段 45 → **49**，新增 4 个：`device_id=234668571821418`、`install_id=2803134721164048`、`device_init_time='1786441991.790270749'`、`disk_mount_id='E45F362A4CAE7D0C…43580@/dev/disk0s1'`（APFS 卷哈希 + 设备路径；语义 UNVERIFIED）。
- body 携带**上一轮服务端下发值**：`device_token=AAA5TPDW…`、`klink_egdi=AAJr6FnX…`；本次响应换发 `klink_egdi=AAL6nP3E…`、`device_token=AAA3V5QI…` → 凭证每次冷启动轮换，body 回传旧值当续期凭据（推断；单变量未做）。
- 落盘：`artifacts/register_body_postreg2.bin`（明文 2304B）、`artifacts/tc_postreg2/{gzip_in_plain_2304.bin, gzip_out_1351.bin, decor_in_1351.bin, decor_out_1462.bin}`；容器头 `746305100000 62aeb6ae49a2c33612d944e29acb98949b7b542ba7629667bac180817b5bf425`。

**结论 3：keychain 生命周期闭环**（postreg 冷启动 boot dump：`capture/douyin_kc_postreg_20261116_145737.jsonl`，genp 18 + keys 2，inet 0）

| key | 值 | 对应链路 |
|---|---|---|
| `TTInstallKeyChainService/kDeviceIDStorageKey` | `234668571821418` | = 注册响应 `device_id`（③服务端下发） |
| `TTInstallKeyChainService/kClientDIDStorageKey` | `CAA05B32-9A9C-4D65-A070-3E116435DFAD` | = fresh3 body 的 `cdid`（②本地生成，安装级） |
| `TTInstallKeyChainService/kKlinkEgdiStorageKey` | `AAL-uP4HasNszLKT52hatH9KaI5KuhOluYrT_I4T4BzasNRqUVje7Sjv` | = **fresh3 注册响应的 `klink_egdi`，逐字节一致** → ②→③ 覆盖 |
| `BTD_KeyChainService/AWEClientDeviceIDKeychainKey` | `{"AWEClientDeviceIDKeychainWrapperKey":"1838885618"}` | ② 客户端设备号（每次启动变） |

- 与 static task-3 不矛盾：TTInstall 自身不直接调 SecItem（ID 落 `ttinstall_ids.plist` + NSUserDefaults + iCloud），keychain 里的 `TTInstallKeyChainService` 是兼容/备份副本（静态未见 TTInstall 直接 SecItem 调用的结论）。

**结论 4：签名头写入层（ObjC 层观察盲区）**
- body hook 的 `hdr` 事件只覆盖 `-[NSMutableURLRequest setValue:forHTTPHeaderField:]`：fresh3 仅 3 条 `x-tt-request-tag`，postreg2 22 条。
- x-gorgon / x-helios / x-medusa / x-argus / x-ladon **从未**经该 ObjC 方法写入 → 在 TTNet 原生 C++ 层注入（与 static task-1：头名表 0x12ECFB34、唯一 caller 0x12EE5480 一致）。要动态验证这 5 个头的生成函数，必须 hook C++ 头写入/签名生成点（等 task-4 静态定位地址）。

**结论 5：is_activated 仍 0**
- 三次首装 + 两次已注册态冷启动全部 `is_activated=0`。static task-3 判定它只取决于 NSUserDefaults 三键（IsActivated 标志 / channel / appversion）→ 本机未触发激活流程。`is_activated=1`（激活态）与登录后行为**未实验**（改变设备/账号状态，需授权）。

**结论 6：凭证轮换闭环（两次冷启动实测）**
- `egdi`：fresh3 响应 `AAL-uP4…` → 15:03:35 冷启动 boot keychain `kKlinkEgdiStorageKey = AAL-uP4…`（逐字节一致）→ 该冷启动再注册响应换发 `AAL6nP3…`。
- `device_token`：postreg2 响应 `AAA3V5QI…` → 下一次冷启动（kcboot）register 请求 `x-tt-dt = AAA3V5QI…`（逐字节一致）。
- body 里的 `device_token` / `klink_egdi` = 上一轮下发值 → 注册接口既是"首装发号"也是"续期换发"。

**教训（复现注意）**
- 不要 attach 已挂起/后台 App（ps 状态 T）：`frida.TransportError: timeout was reached`；一律走 spawn。
- body hook 的 `_b64` 是 base64；`binascii.unhexlify` 会报 `Non-hexadecimal digit found`。

## 14. 未解与下一步（诚实清单）

1. ~~**tc 离线复现**：KDF（0x12D22968 解释器）语义~~ → **已闭环（task-4）**：KDF 公式 + X 常量 + nonce 来源全部落定，`static_b_tc_offline.py` 对 fresh3 1414B / postreg2 1462B 两样本 byte_exact；动态 oracle 15/15 三元组一致、15/15 容器解密（含 gzip 明文）成功。残留：同批容器共享 8B nonce 前缀的尾部差异机制（疑同秒重播种 + 进程全局 rand 流）。
2. **签名头值生成函数**：x-gorgon/x-helios/x-medusa/x-argus/x-ladon 生成点（AwemeCore 内只有头名表 0x12ECFB34 / TTNet 头策略注册 0x12EE5438，无哈希/加密调用）；`x-helios`/`x-medusa` 静态 0 命中 + 运行时 853 模块内存扫描 0 命中 → 头名疑运行时拼接/混淆、生产组件不在本 bundle；`x-tt-dt` 已证 = body `device_token`（首装空不发、注册后全带、轮换闭环），注入层在 TTNet 原生 C++ 层而非 ObjC setValue。**下一步**：hook TTNet 原生头写入 C++ 点（或 `+[TTInstallIDManager addDTokenForRequest:] 0x12b8f51c` 的 caller 链）打 backtrace 定位宿主 dylib。
3. **`phone_name` 散列算法**；**`device_init_time` / `disk_mount_id` 语义**（已注册态 body 新增字段）；**did/iid 服务端映射机制**（指纹来源：IDFV/MSSDK/设备硬件画像，需服务端侧或多设备对照才能直证）。
4. **is_activated 从 0→1 的时机**：三次首装 + 两次已注册态冷启动均停在 0（未激活）；需要"激活"实验（会改变设备状态，需用户授权）。
5. **QUIC 路径**：本目标三次首装未走 QUIC；若目标网络环境触发 TQUIC，需要补 hook 点验证。

## 15. 复现步骤（自包含）

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus
# 1) 清态（root SSH，见 §3 配方；keychain 用 kc_clean.py）
# 2) 冷启动抓包（含 body 明文 + keychain）
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\capture.py 420 --kc --body --tag=freshN
# 3) ~32s 后点隐私「同意」
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\tap.py
# 4) 解析：flows + h2/h1 重组、时间轴、body 明文、tc 容器校验
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\parse_flows.py projects\douyin_41_0_0\capture\douyin_freshN_*.jsonl projects\douyin_41_0_0\artifacts\flows_freshN.json
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\timeline.py projects\douyin_41_0_0\artifacts\flows_freshN.json --filter device_register
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\body_scan.py
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\reg_body_scan.py projects\douyin_41_0_0\capture\douyin_body_freshN_*.jsonl --dump projects\douyin_41_0_0\artifacts\register_body_freshN.bin
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\tc_verify.py projects\douyin_41_0_0\capture\douyin_body_freshN_*.jsonl
# 5) 已注册态对照（不进清态，直接冷启动）
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\capture.py 90 --kc --body --tag=postregN
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\parse_flows.py projects\douyin_41_0_0\capture\douyin_postregN_*.jsonl projects\douyin_41_0_0\artifacts\flows_postregN.json
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\reg_body_scan.py projects\douyin_41_0_0\capture\douyin_body_postregN_*.jsonl --dump projects\douyin_41_0_0\artifacts\register_body_postregN.bin
# 6) tc 全链离线校验（静态 KDF 复现 + 动态 oracle 交叉验证）
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\static_b_tc_offline.py --verify
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\kdf_probe.py 60
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\kdf_crosscheck.py
# 7) 头名生产模块定位（运行时字符串扫描；当前结果 0 命中）
.\.venv\Scripts\python.exe projects\douyin_41_0_0\scripts\str_scan.py 70
```
