# 抖音 41.0.0 纯协议设备注册 —— 构造、发送实验与判定

> 端点：`POST /service/2/device_register/`（klink 域名族）
> 版本锚点：app_version=41.0.0 / build_number=410017 / sdk_version=265 / 画像模板 iPhone9,4(D111AP) iOS 15.8.8
> 实验时间：2026-11-16 17:38–17:46（Asia/Shanghai）。单 IP、单会话、每请求单发不重试、同字节不重放。
> 交付：`scripts/register_pure.py`（构造 + 自检 + 发送）、`artifacts/register_pure_*.json`（8 份请求/响应全量快照）。
> 证据类型：真实网络发送（服务端响应是唯一判官）；离线字节级对拍（对抓包逐字节复现）。

## 0. 结论（4 条）

1. **新设备纯协议注册成功**：`newC1`（2026-11-16 17:45:52）→ HTTP/3 200，`device_id=2310553573808000`、`install_id=2310553573812096`、`new_user=1`，下发新 `device_token`/`klink_egdi`/`klink_edi`/`klink_eii`/`dtrait_pk*`，`bind_dtrait=true`。**没有使用任何 TEE 硬件签名。**
2. **服务端不强制 TEE static-sign**（高置信，两条独立证据）：`ctlR2` 把抓包重放中的 `bd-ticket-guard-static-sign`+`sec-ts` 删掉，仍 200 并下发既有 `device_id`；`newC1` 全新画像、请求里没有任何 TEE 头，同样 200 + 新 did。→ 注册端点不以 TEE static-sign 为门槛。
3. **强制的是 `x-medusa`（device-scope 风控头），且与 `x-khronos` 时间头绑定**：`ctlR3` 只删 `x-medusa` → 200 但 `device_id=0`（软拒）；`newC1` 必须沿用抓包的 `x-khronos`/`tt-request-time` 才被接受，而“新 kh + 旧 medusa”组合（`exB1`/`exB2`）全部零响应。
4. 零响应形态固定：HTTP 200 + 100B JSON `{"device_id":0,"install_id":0,"device_id_str":"0","install_id_str":"0","new_user":0}`，无 `bd-ticket-guard-server-data`、无 `set-cookie`、`x-tt-trace-tag id=03`；接受形态为 200 + 1808/2026B、带 server-data、set-cookie、`id=5`。**零响应不是 4xx，也不是错误码，是服务端“不发号”路径。**

## 1. 成功请求全量（newC1）

### 1.1 URL / query

```
POST https://klink5-lq.amemv.com/service/2/device_register/?device_id=&is_activated=0&aid=1128&tt_data=a&in_sp_time=1&need_personal_recommend=1&version_code=41.0.0&js_sdk_version=4.33.0.1&tma_jssdk_version=4.33.0.1&app_name=aweme&app_version=41.0.0&is_ios_fold=0&channel=App%20Store&mcc_mnc=310240&aid=1128&minor_status=0&screen_width=1242&cdid=F0D01721-D39B-420A-91B3-C2CBB804B796&os_api=18&ac=wifi&os_version=15.8.8&is_guest_mode=0&device_platform=iphone&build_number=410017&is_vcd=1&device_type=iPhone9,4&package=com.ss.iphone.ugc.Aweme&appTheme=light&cronet_version=8bda9362_2026-09-14&ttnet_version=4.2.278.16-douyin&use_store_region_cookie=1
```

要点：新设备 `device_id=` 为空、`is_activated=0`、无 `iid`；`cdid` 换成新 UUID4（query 与 body 必须一致）；`aid` 在 query 中出现两次（原客户端如此，保留）。`klink_egdi` 被省略（见 §5 依赖说明）。

### 1.2 请求头（25 个；content-length=1350 由 curl 按 body 补）

| header | newC1 值 | 来源分类 |
|---|---|---|
| accept | `application/json` | 常量 |
| accept-encoding | `gzip, deflate, br` | 常量（明确不含 ttzip） |
| aid | `1128` | 常量 |
| content-type | `application/octet-stream;tt-data=a` | 常量 |
| passport-sdk-settings | `device_transfer_s_2,device_transfer_ab_1` | 重放（同安装抓包） |
| passport-sdk-version | `7.2.20-rc.1` | 常量 |
| sdk-version | `2` | 常量 |
| tt-request-time | `1794817281380` | 重放（与 medusa 同时代） |
| user-agent | `Aweme 41.0.0 rv:410017 (iPhone; iOS 15.8.8; zh-Hans_US) Cronet` | 常量 |
| x-ss-dp | `1128` | 常量 |
| x-tt-request-tag | `t=0;n=1;s=0` | 常量 |
| x-vc-bdturing-sdk-version | `4.2.2` | 常量 |
| x-tt-trace-id | `00-1a824c410739b3a5-4715114b066472fe-01` | 本地随机 |
| x-khronos | `1794817282` | **重放**（须与 x-medusa 内嵌 kh 一致，见 §4） |
| x-argus | `Ar36ag==` | 纯算 = b64(LE32(kh)) |
| x-ladon | `AAAAAA==` | 纯算常量 |
| x-helios | `704lq3nepQqtlgWDDLriYfSvNlZODfQN5Yngt4AYV0v0XX9G` | 纯算（g23_sign，随机 r4） |
| x-gorgon | `84046f1000008226afc1c150c01743d7e513d0fe24531fa90832` | 纯算（query/body/kh/pad） |
| x-ss-stub | `AB171F2BDF174A0E09A32FB32E7A0663` | 纯算 = UPPER(MD5(tc 容器)) |
| bd-ticket-guard-version | `3` | 常量 |
| bd-ticket-guard-iteration-version | `3` | 常量 |
| bd-ticket-guard-ree-public-key | `BFF+76ZSYNYt38nOm3OOE4GANIS+dSL0dWXcoFJ80vn3kxK2hbAx/keBhT+iYqQswEEIYLjy4w8dQ85IcaQPEv4=` | 持久化安装的 REE 公钥（纯算/可复算） |
| bd-ticket-guard-client-data | `eyJyZXFfY29udGVudCI6InRpY2tldCxwYXRoLHRpbWVzdGFtcCIsInJlcV9zaWduX3JlZSI6InFSUE54YVM4XC9ocWwyY25IMW5BNUppcnJhUThQaTY1UVZBaXVjVURWSm5vPSIsInRpbWVzdGFtcCI6MTc5NDgxNzI4MX0=` | 纯算（REE HMAC；解码见 §1.4） |
| x-medusa | `B736ai/2taBLyPcpPQhURiDQNjxwEQECb+mSoiZnHxGP…`（约 890B，全文见 artifact） | **重放**（device-scope，未纯算） |
| cookie | `ttreq=1$a8cf648df1ea040d821acbac81024b7b9bd260b2` | 重放（同安装抓包） |

**关键：没有 `bd-ticket-guard-static-sign`、没有 `bd-ticket-guard-sec-ts`、没有 `x-tt-dt`**（新装无 device_token）。

### 1.3 body：tc 容器

明文 JSON（2402 B，sha256=`ae03a67bec94bd79b5b960092de8ac71ba762ce6aa316bc7e709650bd8fb450d`）：

```json
{"magic_tag":"ss_app_log","header":{"listing_region_code":"HK","region":"US","access":"WIFI","os_version":"15.8.8","device_model":"iPhone9,4","cdid":"F0D01721-D39B-420A-91B3-C2CBB804B796","app_name":"aweme","carrier":"Carrier","vendor_id":"A4FB5472-928A-4F72-B4D2-6965FB4D9D0A","scene":0,"sdk_version":265,"custom":{"earphone_status":"off","cold_boot":1,"build_number":"410017","launch_mode":"main","client_ipv4":"155.117.84.94","user_mode":0,"app_region":"US","is_ios_fold":0,"filter_warn":0,"loc_switch":false,"app_language":"zh","gd_label":"","libra_client_experiments_info":{"layer_login_device_id_check_type":754,"layer_enable_push_token_register_forward_dy":87,"layer_biz_points_uneven_distribution_troubleshooting_3":689,"layer_biz_points_uneven_distribution_troubleshooting_2":828,"layer_enable_push_permission_add_gif":445,"layer_biz_points_uneven_distribution_troubleshooting_1":951,"layer_no_did_feed_request_server_opt_dev_t":808,"layer_account_device_transfer_logout_local_exp_v3":44,"layer_enable_pre_push_permission_request_alert":177,"layer_delay_did":613},"user_period":0,"web_ua":"Mozilla\/5.0 (iPhone; CPU iPhone OS 15_8_8 like Mac OS X) AppleWebKit\/605.1.15 (KHTML, like Gecko) Mobile\/15E148","enterprise_user_type":0,"push_id":""},"model_display_name":"iPhone9,4","display_name":"抖音","phone_name":"867e57bd062c7169995dc03cc0541c19","device_token":"","disk_total":127968497664,"channel":"App Store","boot_time":"1794505935.983187","app_region":"US","hardware_model":"D111AP","auth_status":2,"user_agent":"Aweme 41.0.0 rv:410017 (iPhone; iOS 15.8.8; zh-Hans_US) Cronet","mem_total":3144810496,"idfa":"00000000-0000-0000-0000-000000000000","mb_time":"1788109155.558817","os":"iOS","tz_name":"US\/Pacific","cpu_num":2,"local_tz_name":"US\/Pacific","tz_offset":-28800,"carrier_region":"us","app_language":"zh","is_upgrade_user":false,"mcc_mnc":"310240","aid":"1128","package":"com.ss.iphone.ugc.Aweme","is_jailbroken":false,"language":"zh-Hans-US","ipv6_list":[{"type":"client_anpi","value":"fe80::1816:cbff:fe82:cf75"},{"type":"client_tun","value":"fe80::2d07:6486:795c:479c"},{"type":"client_tun","value":"fe80::4334:a277:c0e1:1739"},{"type":"client_tun","value":"fe80::ce81:b1c:bd2c:69e"},{"type":"client_tun","value":"fdfe:dcba:9876::1"},{"type":"client_tun","value":"198.18.0.1"}],"locale_language":"zh-Hans-US","app_version":"41.0.0","resolution":"1242*2208","timezone":-8}}
```

序列化与压缩（逐字节已验证，见 `--selftest` 23 项）：
- compact JSON（`separators=(',',':')`）+ 把 `/` 转义成 `\/` → 2476/2402 B；
- gzip：`1f 8b 08 00 00 00 00 00 00 03` + zlib level-6 raw deflate + CRC32(LE) + ISIZE(LE) → newC1 1234 B（sha256=`83313a243f06d819ca16e59082c94a487ba65c0dc60a6c0b1fa670dffd5d928b`）；
- tc 容器：`b"tc\x05\x10\x00\x00"` + nonce(32B=`67cd328c7060ab9da2348d399a784da4b1444b978e4eb01ed75111f1d20143a7`) + AES-128-CBC(`kdf(nonce)[0:16]`, iv=`kdf(nonce)[16:32]`, PKCS7(SHA-512(gzip)64B || gzip)) → 1350 B（sha256=`c02be5f98601d66201121dba8a096b32389b774c0237f2e999e2e844a5666cee`；base64 见 artifact `container_b64`）；
- `kdf(nonce) = SHA-512(SHA-512(nonce) || X)[0:32]`，X 为 AwemeCore 0x2A61D9F0 处 64B 常量（`scripts/static_b_tc_offline.py` 内置兜底值）。

### 1.4 ticket-guard client-data（纯算，非 TEE）

解码 `bd-ticket-guard-client-data`：

```json
{"req_content":"ticket,path,timestamp","req_sign_ree":"qRPNxaS8/hql2cnH1nA5JirraQ8Pi65QVAiucUDVJno=","timestamp":1794817281}
```

- key = HKDF-SHA256(salt=b"", IKM=ECDH(ree_d, server_cert_pub).x, info=b"") = `d98e94db7ae54c441b644a81ac43f089be88bdcb8faef45878989b012df37dd4`（持久化安装 REE 私钥 `0x5d12c6e5…54d3ab`，对抓包 8/8 命中）；
- `req_sign_ree = HMAC-SHA256(key, "ticket=&path=/service/2/device_register/&timestamp=1794817281")`，本地可算；
- **本请求不含 static-sign/sec-ts**（TEE 产物），服务端仍接受（见 §4.1）。

### 1.5 传输

curl_cffi `impersonate="chrome"`、`allow_redirects=False`、HTTP/3（`http_version=3`）；出口 IP（api.ipify.org 实测）`155.117.84.94`；host 用与抓包同族的 `klink5-lq.amemv.com`（首装抓包 host 为 `klink.amemv.com`）。

## 2. 成功响应全量（newC1）

- status：200；`http_version=3`；`resp_len=1808`；`x-tt-logid=20261116174553E09EF109F5C9B6400C1D`
- 关键响应头：`server: volc-dcdn`；`bd-ticket-guard-server-cert`（b64 PEM，完整值见 artifact）；`bd-ticket-guard-server-data`（b64 JSON：tickets + ts_sign_ree，完整值见 artifact）；`set-cookie: store-region=cn-hn; …; install_id=2310553573812096; …; ttreq=1$77d402c448c32f63224e1d18771e7b4bc0cb1539; …`；`x-tt-trace-tag: id=5`；`x-dsa-origin-status: 200`；`x-request-ip: 113.247.40.160`；`content-encoding: br`。
- 响应体（逐字节）：

```json
{"server_time":1794822353,"device_id":2310553573808000,"install_id":2310553573812096,"klink_edi":"vQEwp8Va0D06do2uvCi4S9g9Q6bqIChhgHfObr404JCrUAdI0XDCvN86WOOZbNgNsvM=","klink_eii":"vQE+Z4G5SkuP1d/s+qM/i9uCIdnvGEo0n+0P8LvZcEZTJ9AJa7WTtLGhWndxGcH3+/w=","klink_egdi":"AAK5P7cz6j7lNX4cFaI1d3JHn6JYd-Sbrhf3cfPdGAu1YURJIKrQfE4k","new_user":1,"device_id_str":"2310553573808000","install_id_str":"2310553573812096","device_token":"AAAV6PHICVW6QSNG5HQ4752IEGWCAVN3X7OT26KSU6777CF4GNO2FR5PNPAZYRPLGJGSIWNWHYDMVKL6RH72GVUGKVLSYC3BXLHMA4Y2PMSCOH3BFZ7AW2SII2HDU","dtrait_pk1":"LS0tLS1CRUdJTiBSU0EgUFVCTElDIEtFWS0tLS0tCk1JSUJDZ0tDQVFFQXUvOHBiWGFrZjl3bklpOG50QUQrdEc5RXUzN2J5L2JDOUdDMDE5OW9nTkE1ZUpMZU9scWUKWW1iWk9RSWxnRTErWHZjeGFUdGc2Tys0Y2JPVHhQQzdPczIxdFlUZTB3aUMzUkw5eWdJQTkwOWlKcHVNWlBvdgpqVTJtek9abWdvYUlYVCsvdFBGalJXNnV5ODlkUVBjdEh6Zi9YejY2dGU5cVhqQWZzbmtBRVJQVmt2ZDR5eE4zCllyMGRHdUtOZHhCT3FhbkZya015c3ZvOXluVCtKa1UyS0tDRThJUlpKYnFGVjhab2VmaEFqd3pPKzFrSCs0OEwKOHlENmRLMSttYllXcUV6a0M0c1FYaHlNL25LWE1ZNktvTDFJdHk2TFlmNjhWQVQ1Y3VzMnhhK0c2Nng0VE9kbQpHeUw0bnZQbmE2akpVY2RXeUVVdzRYRWtjcmg0TVNMbkt3SURBUUFCCi0tLS0tRU5EIFJTQSBQVUJMSUMgS0VZLS0tLS0K","dtrait_pk2":"LS0tLS1CRUdJTiBSU0EgUFVCTElDIEtFWS0tLS0tCk1JSUJDZ0tDQVFFQXlFQkQ0MXQzcWpqL1NOaU5rT3BBbnNGdGZKZ0F5MGF5VTZCbEJ3RS9EZVZjNkdWV0xWUk4KWjdiMWRuRHVmQk5iUm1XQjlZeWVyYm1FOFFDM2lPOXp1NVFWd2x4SGV2ZEN0ZFFyeDZpQzF3QVRoaHFjdTNIYgprZ1dsazZ1Ylk5MXRvRFhNd0k2WGdmRUoyVEJsdHVSbklXRjR5RDVEaEc2c3lSSVNmNTRMWGY0WjgzbzlGcXNvCmlsNkV3cVZCbEU3dXlIY3dJOTA5WDg4Rlc3MXFLdmJMU040OGJlQ0EwbzFmZitqbmhRakNBTDZqbUR2dUhJeWEKUk1vYm1wRFVOLzQ3L3NHbDNzNDlFOEZFSEFXUmk5d1cyc2NZUDBJTkJXUlR5RlRHcG9GUGlqekJFUndnYzdrWQozVno3ZytSMXd2RkxUSEVITEtYUWFwTHpEMWR5Uk81YUt3SURBUUFCCi0tLS0tRU5EIFJTQSBQVUJMSUMgS0VZLS0tLS0K","dtrait_pk1_version":"a0","dtrait_pk2_version":"b0","dtrait_version":0,"bind_dtrait":true}
```

## 3. 实验矩阵（共 8 次真实发送）

| # | tag | 时间 | 画像/臂 | 构造 | HTTP/len | device_id / new_user | x-tt-logid | 判定 |
|---|---|---|---|---|---|---|---|---|
| 1 | newA1 | 17:38:14 | new / A | 全新画像，纯算头，无 TEE/medusa/cookie/x-tt-dt | 200 / 100 | 0 / 0 | `20261116173815A41129299104C40E194D` | 软拒 |
| 2 | exA1 | 17:39:43 | existing / A | 49 键已注册体，纯算头，无 TEE/medusa/cookie | 200 / 100 | 0 / 0 | `2026111617394334A21ED3AD5546028CEA` | 软拒 |
| 3 | exB1 | 17:40:43 | existing / B | 49 键体 + postreg2 的 stale static-sign/sec-ts/medusa/cookie，**新 kh** | 200 / 100 | 0 / 0 | `20261116174044F0C0970CB79C5AD4857F` | 软拒 |
| 4 | ctlR1 | 17:42:10 | replay 控制 | flows_tgaddr2 idx89 **原字节重放**（28 头/1462B 容器/原 kh） | 200 / 2026 | **234668571821418** / 0 | `202611161742112B96C7F3FF63DD2091B4` | **接受**（既有 did，换发 token/egdi/dtrait） |
| 5 | exB2 | 17:43:13 | existing / B | tgaddr2 模板（新造容器/新 kh/新 client-data ts + stale TEE/medusa/cookie） | 200 / 100 | 0 / 0 | `20261116174314AAB6A48A03089D38A7B9` | 软拒 |
| 6 | ctlR2 | 17:44:33 | replay 控制 | 同 ctlR1，**只删 static-sign + sec-ts** | 200 / 2026 | **234668571821418** / 0 | `2026111617443443A4ECCF5D4198244FA2` | **接受**（→ TEE 非必需） |
| 7 | ctlR3 | 17:44:53 | replay 控制 | 同 ctlR1，**只删 x-medusa** | 200 / 100 | 0 / 0 | `2026111617445459DC888D6CA16028BCF0` | 软拒（→ medusa 必需） |
| 8 | newC1 | 17:45:52 | new / C | 全新画像 + **复用 tgaddr2 的 x-medusa/cookie/passport-sdk-settings，kh/tt-request-time 对齐抓包**，无 TEE 头 | 200 / 1808 | **2310553573808000** / **1** | `20261116174553E09EF109F5C9B6400C1D` | **接受（新设备）** |

发送计数：变体 A=2、变体 B=2、变体 C=1、replay 控制=3；合计 8。全部单发、无重试、无同字节重放、单 IP 单会话。

## 4. 判定推导

### 4.1 服务端是否强制 TEE static-sign → **不强制**
- `ctlR2`：与 ctlR1 逐字节相同，仅删除 `bd-ticket-guard-static-sign` 与 `bd-ticket-guard-sec-ts` → 200、`device_id=234668571821418`、下发新 `device_token`/`klink_egdi`/`dtrait_*` 与 `bd-ticket-guard-server-data`、`set-cookie`。
- `newC1`：全新画像请求，**从未包含 TEE 头** → 200、新 `new_user=1`、新 did。
- 相反的证据（零响应）全部可由「缺 medusa」或「medusa 与 kh 不匹配」解释（§4.2），不能归因于缺 TEE 头。
- 边界：本判定只针对 `device_register`；云控 `network_layer_refresh_sign_tee_list`（含 digg 等）表明**其它端点**可能另开 TEE 强制，未在本任务验证（§8）。

### 4.2 强制的是 x-medusa，且 x-medusa 与 x-khronos 绑定
- `ctlR3`：只删 `x-medusa` → 200 但 `device_id=0`；其余（含 TEE 头）逐字节保留。→ **x-medusa 是硬门槛**。
- `exB1`/`exB2`：带 `x-medusa`（tgaddr2/postreg2 的 stale 值）但 `x-khronos` 是**新鲜**值 → 零响应。`newC1` 保留**抓包同代**的 `x-khronos=1794817282` / `tt-request-time=1794817281380` → 接受。→ medusa 内嵌时间信息（静态侧线索：`x-medusa` 前 20B = 5×LE32(kh) XOR KS20，`KS20` 为 device-scope 密钥流），服务端校验其与 `x-khronos` 自洽。
- 其它组合：`exB2` 与成功控制 ctlR1 的字节差异仅剩「新容器 nonce / 新纯算 x-* / 新 client-data ts / 新 tt-request-time」，其余全同 → 零响应来自时间族字段与旧 medusa 的不一致，而非 TLS/IP/host/ticket 本身（ctlR1/ctlR2 证明 IP、HTTP/3、curl_cffi 指纹、约 81–84 分钟前的请求字节都被接受）。

### 4.3 ticket-guard HMAC 可纯算，但不构成注册门槛
- `bd-ticket-guard-client-data` 的 `req_sign_ree` 用持久化 REE 私钥 + 抓包服务器证书 ECDH/HKDF/HMAC 本地复算，与抓包逐字节一致（离线 8/8）。
- 但 `ctlR2` 已证明缺 TEE 签名仍通过，`newC1` 的 client-data 甚至重放了同安装抓包值；ticket-guard 不是发号与否的决定项（但保留它可降低“缺头”可疑度）。

### 4.4 重放窗口观察
ctlR1/ctlR2 使用的是抓包后约 80.7 / 83.1 分钟才发出的注册请求字节（kh=1794817282，发送 17:42–17:44），仍 200 发号且换发新凭证；`newC1` 在抓包后约 84.4 分钟发送、同样用该 kh/medusa 通过。→ 注册请求（含 medusa/kh 这一组）的过期容忍度实测 ≥84 分钟；上限未测。

## 5. 如何拿到一个新的 device_id（复现步骤）

依赖前提：**一份同 App（Aweme 41.0.0）安装的抓包**，用于取 `x-medusa`、`cookie(ttreq=…)`、`x-khronos`、`tt-request-time`、`passport-sdk-settings` 以及该安装的 REE 材料（公钥/public b64；私钥用于纯算 client-data，也可直接复用抓包 client-data）。除此之外一切本地生成。

```powershell
# 1) 离线构造并检查（不发网络；内建 23 项自检）
.\.venv\Scripts\python.exe -X utf8 projects\douyin_41_0_0\scripts\register_pure.py `
  --profile new --variant C --source projects\douyin_41_0_0\artifacts\flows_tgaddr2.json:89 --dry

# 2) 发送一次（newC1 同款；tag 自定义；reason 写清实验意图）
.\.venv\Scripts\python.exe -X utf8 projects\douyin_41_0_0\scripts\register_pure.py `
  --profile new --variant C --source projects\douyin_41_0_0\artifacts\flows_tgaddr2.json:89 `
  --send --tag=newC2 "--reason=pure-protocol fresh profile, variant C (medusa/kh replayed from capture, no TEE headers)"
```

脚本行为（`--profile new --variant C`）：
1. body 用首装 45 键模板，重造 `cdid`/`vendor_id`（UUID4 大写）、`device_init_time`(9 位小数)/`boot_time`/`mb_time`（6 位小数）、`phone_name=md5("iPhone")=867e57bd…`、`device_token=""`、`klink_egdi` 省略、`client_ipv4` 探测出口 IP；其余协议常量照抄；
2. query 用首装抓包 path 字节级复制，只替换 `cdid`（`device_id=` 空、`is_activated=0`）；
3. 序列化→gzip→tc 容器（§1.3）；
4. 纯算 `x-khronos/x-argus/x-ladon/x-helios/x-gorgon/x-ss-stub`（g23_sign）；
5. ticket-guard：ree-pub + 纯算 client-data；
6. 复用抓包 `x-medusa`/`cookie`/`passport-sdk-settings`，**并把 `x-khronos`/`tt-request-time` 对齐到该抓包**（否则 medusa 校验不过）；
7. 不带 TEE 头；curl_cffi h3 单发 1 次，落盘 `artifacts/register_pure_<tag>_<时间>.json`。

获得新设备后的自检：响应含 `device_id_str`/`install_id_str` 非 "0"、`new_user=1`、`bd-ticket-guard-server-data`、`set-cookie(install_id, ttreq)`。

## 6. 何时会失败（零响应指纹）

- `HTTP 200`，响应体固定 100 B：`{"device_id": 0, "install_id": 0, "device_id_str": "0", "install_id_str": "0", "new_user": 0}`；
- 无 `bd-ticket-guard-server-data`、无 `set-cookie`、无 `server_time`；`x-tt-trace-tag: id=03`（接受路径为 `id=5`）；`ms` 通常 <200ms。
- 已观测触发条件：缺 `x-medusa`（ctlR3）；`x-medusa` 与 `x-khronos` 不同代（exB1/exB2）；既缺 medusa 又缺 cookie（newA1/exA1）。

## 7. 边界、风险与回滚

- 实际发送 8 次（≤每变体 3 次的预算，个别类别为控制臂）；单 IP、单会话、无批量、无重试；未修改任何抓包/他人脚本/他人文档。
- x-medusa 是 **device-scope、尚未纯算**的头：本方案的“纯协议”指**除 x-medusa/cookie/时间基准外全部本地生成**（含 tc 容器、全部 x-* 签名、ticket-guard client-data、画像）；没有真机/模拟器/浏览器参与。
- 服务器可能随时调整 medusa 策略；复跑时若出现零响应，优先核对 medusa/kh 同代关系与抓包 host 族。
- 回滚：只需删除新生成的 artifacts；脚本只读抓包与只读依赖（g23_sign/static_b_tc_offline/tg_pure/tg_solve），不改服务器/设备状态。新设备记录无法“回滚”，若需清理依赖服务端机制，属于未验证范围。

## 8. 未解与下一步

1. **x-medusa 纯算**（当前仅能重放）：静态已定位候选（ms/MetaSec SDK，`MSManagerML getFeatureHash:Body:` 0x796074C 等）与 `hdr20=5×LE32(kh) XOR KS20` 线索；KS20 的 device-scope 密钥派生未解（task-13）。解决后才能真正“无抓包种子”注册新设备。
2. **medusa 时效窗口上限**：已验证抓包后约 84 分钟仍可复用（≥84 分钟）；上限、是否与 sec-ts/ticket 窗口一致未测。
3. **cookie 是否必需**：`ttreq` cookie 与 `x-medusa` 在本次实验里同时存在；两者未做单变量隔离（ctlR3 只删 medusa 已拒；单独删 cookie 未测）。
4. **新 did 的后续可用性**：newC1 下发的 `device_token`/`klink_egdi`/`dtrait_*` 尚未用于后续端点（如 feed/player）验证；`bd-ticket-guard-server-data` 里的 tickets/`ts_sign_ree` 与 `enable_tee_static_sign` 云控的关系未展开。
5. **TEE 在其它端点是否强制**：`network_layer_refresh_sign_tee_list`（含 digg 等）提示可能另开；本任务只判定 `/service/2/device_register/`。
6. **`is_activated` 语义**：新设备请求为 0，服务端未返回 activated 标志；0→1 时机未观测。

## 9. 文件清单与复跑

脚本：`scripts/register_pure.py`（CLI：`--profile new|existing` `--variant A|B|C` `--dry` `--send` `--selftest` `--replay <flows[:idx]>` `--drop-tee|--drop-client-data|--drop-medusa|--drop-ticket-all` `--source` `--egdi omit|random|reuse` `--client-ip` `--no-xttdt` `--tag` `--reason` `--host` `--timeout`）。
自检：`--selftest` 23 项（fresh3/postreg2 的明文→gzip→tc 三段逐字节、register flow 的 helios/gorgon/argus/ladon/ss_stub 对拍、REE→HKDF 常量、client-data 与抓包一致、新 REE 密钥对自洽）。

artifacts（8 份请求/响应快照）：
`register_pure_newA1_20261116_173814.json`、`register_pure_exA1_20261116_173943.json`、`register_pure_exB1_20261116_174043.json`、`register_pure_ctlR1_20261116_174210.json`、`register_pure_exB2_20261116_174313.json`、`register_pure_ctlR2_20261116_174433.json`、`register_pure_ctlR3_20261116_174453.json`、`register_pure_newC1_20261116_174552.json`。

复跑（离线）：
```powershell
.\.venv\Scripts\python.exe -X utf8 projects\douyin_41_0_0\scripts\register_pure.py --selftest
.\.venv\Scripts\python.exe -X utf8 projects\douyin_41_0_0\scripts\static_b_tc_offline.py --verify
```

## x-medusa CT 校验实锤（2026-11-16 18:57，单发 1 次，tag=med1）
- egister_pure.py --profile new --variant C --send --medusa-ct-random（保留 hdr20/var2/0102/T21，CT 换同长随机）→ **200 + 100B** {"device_id":0,...,"new_user":0}（x-tt-logid 2026111618565949F827A128C4122BE797，无 server-data/set-cookie）。
- 判定：服务端**解密/校验 x-medusa CT 内容**（随机 CT 被拒=已知零响应指纹）；工程替代「随机 CT」不可行 → x-medusa keystream 是纯算最后硬阻断（需 CT 明文或 keystream 生成算法）。
- 产物：rtifacts/register_pure_med1_20261116_185658.json。CLI 新增 --medusa-ct-random（register_pure.py）。
