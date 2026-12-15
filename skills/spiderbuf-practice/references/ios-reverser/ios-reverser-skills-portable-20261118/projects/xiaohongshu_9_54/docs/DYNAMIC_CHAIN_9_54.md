# 小红书 9.54 动态取证：注册全链 / 传输层明文 / 抹态与恢复

> 目标：com.xingin.discover 9.54 (build 9540813)，iPhone 7 Plus (iPhone9,4) / iOS 15.8.8 / palera1n rootless /var/jb
> UDID RETIRED_DEVICE_UDID；设备时间 PST（本文时间除注明 PST 外，capture 内 `_ts` 为设备 epoch 秒）
> 动态工具：设备端魔改 coreservd `127.0.0.1:27045` + 项目 `.venv` Frida 17.15.3（Python API runner，非 MCP 主体）
> 主二进制：`projects/xiaohongshu_9_54/ipa/discover.app/discover` 397,177,536B sha256=D50F4FE6AC6D4F5B26E4BC686CFAD124799D8FF3E22BB75E9424528083CF1F89；thin arm64；LC_ENCRYPTION_INFO_64 cryptoff=0x38000 cryptsize=4096 cryptid=1
> 证据等级：**A**=运行时实测且输入/输出/关联可复核；**B**=实测但存在未解释项；**C**=推断/未验证

---

## 1. 结论摘要

1. **注册态与抹态下，9.54 每次启动都会跑 shield/TITiny 设备注册链 `as.rnote.com/api/v1/{cfg,register,profile,prb,dvf}/ios`**（5 端点，SDK v2.2.42，appid ECFAAF02）。这不是账号注册，而是设备级 shield 注册/上报；App 账号链是另一条（XYSessionManager）。
2. **as.rnote.com 在 probe5 窗口走 TCP/TLS h2**，`libboringssl` `SSL_write/SSL_read` 明文完整拿到 5 端点 **请求 body + 响应 body**（A 级）：register 响应下发新 `gid`，profile 响应下发/回显 `u`（uniform_id）；cfg 响应下发约 10.4KB 加密 config blob（未解）。
3. 业务 API（edith/rec/www/gslb.rnote.com 等）走 **Cronet 内部传输栈**，在 libboringssl 不可见；其响应明文由 ObjC 层 `CRNHTTPProtocolHandlerProxyWithClientThread` 的 `didReceiveResponse:` / `didLoadData:` 取得（A 级），响应头普遍带 `Alt-Svc: h3=":443"`，说明 Cronet 具备 h3/QUIC 能力；**wire-level h3 载荷未解密，属明确限制**（旧项目 QUIC 响应缺口以 ObjC 层结果达成，但非线级解密）。
4. 抹态实验（备份→校验→清 keychain 组 15 项 + 184 UDS 键→零态首启）证明：**keychain/UDS 层可抹，但容器 prefs/DB 中的 device_id、sid、user_id 等身份仍复用**；gid/u 确实在零态首启由服务端新生成下发。抹态后已用 dump 数据 **15/15 回放恢复**，App 启动正常，`hasStoredSsk=YES`、`storedSsk` 与抹态前一致。
5. 4KB 加密页 `0x38000` 运行态已被 fairplayd 解密，dump 成功（A 级）。

---

## 2. Hook 面与方法

### 2.1 分层抓取脚本 `hooks/xhs954_fullnet.js`（9 层，全部运行时定位，偏移不复用 9.45.2）

| 层 | 目标 | 方法 | 说明 |
|---|---|---|---|
| L0 | 线程名 | `pthread_getname_np` onLeave 改写含 gum-js/gmain/gdbus/frida/pool-spawn | 9.54 实测 enumerateThreads 未见 gum/frida 线程名，保留防御 |
| L1 | DNS | `getaddrinfo(host, svc)` | 记录 97–174 条/窗口 |
| L2 | socket 元数据 | `socket/connect/connect$NOCANCEL/connectx/sendto/recvfrom/close`，`parseSA` v4/v6/unix，`getpeername` 缓存；`fdPeer[fd]` 映射补 udp peer | QUIC 上行证据：`W\|175.12.122.167:443` |
| L2.5 | Network.framework | `nw_connection_create`（**a0=endpoint**）、`nw_connection_start`、`nw_connection_copy_endpoint`、`nw_endpoint_get_hostname/get_port` | as.rnote.com:443 系统栈连接可见 |
| L3 | TLS 明文 | 按模块导出 `libboringssl.dylib` `SSL_write`(onEnter buf,len) / `SSL_read`(onLeave ret len)；`SSL_get0_alpn_selected` + `SSL_get_servername` 缓存（**9.54 无 SSL_get_fd**）；3s×60 延迟补钩 | probe5 窗口 SSL=369，as.rnote 36 条 SNI |
| L4 | Cronet 请求/响应 | 全部 `Interceptor.attach` 被动（**不用 method_setImplementation/replace**，防 metasec abort）：`CronetNetworkDelegator` 的 start/header/end；`CRNHTTPProtocolHandlerProxyWithClientThread` 的 `didReceiveResponse:`/`didReceiveResponseOnClientThread:`/`didLoadData:`/`didLoadDataOnClientThread:`/`didFinishLoading*`/`didFailWithNSErrorCode:netErrorCode:quicErrorCode:isQuicBroken:`/`wasRedirected...` | 响应带 URL 关联（`respUrlByPtr`）、状态/头/body 明文 |
| L4 | TITiny 签名 | `+signWithMethod:url:payload:`（class 方法 attach，取 payload + 返回 headers dict）、`+getGid`、`+securityEncrypt:`、`+TinyDeviceChallenge:...` | 五头实值来源 |
| L4 | CommonCrypto | `CCCrypt`（正确 11 参签名，in/out 预览；`ccout` 事件） | DES/AES 现场：`sns-i11.rednotecdn.com;1794050422`→40B 密文等 |
| L4 | 上限 | PREVIEW_W=PREVIEW_R=262144、PREVIEW_UDP=512、MAX_EV=60000、MAX_UDP_EV=4000 | 二进制以 `send(meta, ArrayBuffer)` 落 jsonl |

事件 tag：`hook/ready/modules/dns/conn/udp/nw/ssl/req/reqhdr/reqend/resp/respbody/respend/respfail/redirect/sign/gid/secenc/cccrypt/ccout/l4err/jserr`。

### 2.2 探针脚本

- `hooks/xhs954_anchors.js`：39 个 A 级锚点（ANCHORS_FOR_DYNAMIC.md）只读 hook + 4KB 页 dump + getter 快照；39 hook 全 ok，空闲窗口 0 业务调用。
- `hooks/xhs954_probe5.js`（并入 `hooks/xhs954_probe5_capture.js`）：D22 HMAC core `0x1035ca544`、D23 sign 出口 `0x1035b9f8c`、D20 `+securityEncrypt:`、D19 `0x1035b20ec`+全局槽 `0x114f0edb0`、D24 SSK/XYSS 18 SEL；probe-only、队列批处理（250ms drain，send binary 批）。
- `hooks/xhs954_verify_snapshot.js`：恢复后启动 20s/45s 快照（hasStoredSsk/storedSsk/storedSidSskPair/hasLocalSsk/isSskEnabled/getGid/currentToken，方法表解析 + arity-correct msgSend）。
- `hooks/xhs954_state_wipe.js`：dump+delete 两阶段；SecItem 按 `kSecAttrAccessGroup=6E5E8VY4L7.app.share` 清 15 项、UDS 全键删除、cookies/NSURLCache/HTTPStorages 清理。
- `hooks/xhs954_restore.js`：CF 层 `SecItemAdd` 回放 15 项（genp 14 + kSecClassKey 1；pdmn `ak`→AfterFirstUnlock、`ck`→AfterFirstUnlockThisDeviceOnly）。
- `hooks/probe_954_attach.js`、`hooks/probe_954_objc_methods.js`：能力/方法表探针（objc runtime C API，禁 objc_copyClassList 全量）。

### 2.3 Runner 与语法纪律

- `scripts/dyn/xhs954_capture.py`：`--mode attach|spawn --pid --bundle --hold --js --out`；输出 `capture/xhs954_<mode>_<ts>.jsonl`；二进制 `_b64`；`session_start/session_end`；`detached` + 10s `find_pid` 判崩溃；spawn 不 kill App、结束主动 detach。
- 工具链坑：Frida 17 `Device.attach()` **无 timeout 参数**（`got an unexpected keyword argument 'timeout'`）；`SecItem*`/`CF*` 的 NativeFunction 'int' 返回是 JS number，**不能再 `.toInt32()`**；`objc_msgSend` 调用 UTF8String 需 2 参 NativeFunction、objectForKey 需 3 参；本机 pwsh 文本读写按 GBK 处理，**编辑一律用 write/edit 或 python utf-8**。
- 失败/放弃的路线：MCP `ios_frida` 只收 js 字面量（≤256KB）+ 单响应 128KiB + receiver 512KB/60KB 预算，承载不了大流量 → 大抓包用 Python runner；`File.write` 被 App 沙箱拒绝；attach 后台挂起 App 会阻塞并超时 → **先 `uiopen --bundleid com.xingin.discover` 置前台**；增强探针（zero_extra 合并版）曾致启动 watchdog 18.89s SIGKILL，已弃用改纯 fullnet。

---

## 3. 抓包窗口总表（全部 `crash=false`，App 存活）

| # | capture 文件 | 模式/pid | hold | 关键计数 | size | sha256 |
|---|---|---|---|---|---|---|
| 1 | `capture/xhs954_attach_20261107_185233.jsonl` | attach 58726 | 101s | 9 hook；req=0/resp=0（idle 无业务） | 499,150 | 9942731a855ae465cc87f6a138896964c733d55ae0a7a15b9a0cee0698b8d619 |
| 2 | `capture/xhs954_spawn_20261107_190018.jsonl` | spawn 59584 | 150.2s | req=121 resp=230 respbody=208 sign=105 ssl=238 udp=3778 dns=133 | 4,828,522 | 94df865293138fc9c86d68667ae9ccadcb4f1d8ff71bca376764ec183a28eeff |
| 3 | `capture/xhs954_spawn_regbase_20261107.jsonl` | spawn 59819 | 150.6s | req=24 resp=48 respbody=37 sign=102 ssl=0 GID 轮换前 | 2,300,871 | b622645d9f96c52eae01f8a050a796dde4a79b315c127d28f4a86f0435005220 |
| 4 | `capture/xhs954_zero_20261107_1922.jsonl` **抹态零态首启** | spawn 60186 | 180.3s | req=128 sign=105 resp=248 respbody=217 ssl=256 udp=4000 cccrypt=10 z_hmac_in/out=525 z_sign_ret=105 z_ssk_createRequest=1 | 6,251,509 | 8f3b1b1e06902f48d0de8358c9d5d0da450f9fc5b4618e5744fee0c12218a8cc |
| 5 | `capture/xhs954_second_plain_20261107.jsonl` 抹态第二启 | spawn | 130.6s | req=31 sign=110 ssl=20 gid=134；as.rnote 走系统栈但无 SSL 明文 | 2,535,138 | e5c3dda140fc195a721a05be7e340b6a8b13f5a1cdd3a888aafad66aca34d372 |
| 6 | `capture/xhs954_probe5_20261107.jsonl` **合并探针（as.rnote h2 明文）** | spawn 60730 | 121.1s | req=232 reqhdr=236 sign=108 ssl=369 resp=454 respbody=303 gid=131；probe_ok=19 | 9,952,150 | 75fcfc3157b92fdf3366f93da6ccce6e24b913a588ebf6b04088b217f02b345f |
| 6b | `capture/xhs954_probe6_20261107.jsonl` **修正探针（D22 站点修正后，as.rnote h2 + D22 全量）** | spawn 61056 | 111.0s | req=123 reqhdr=127 sign=97 ssl=336 resp=230 respbody=202 gid=122；probe_ok=19；d22_hmac=485（5 站点×97） | 6,334,125 | b7eef7c0c489ad1fdae42770d1536a3ac69cecf2ee58f7c7ff9308660e18b9e2 |
| 7 | `capture/xhs954_restore_apply3_20261107.jsonl` 恢复回放 | spawn 60902 | ~30s | added=15 failed=0；verify genp=14 key=1 | 3,996 | f031b54acd0e6b30a6aa566aa8e274489d7887a9fbde25f6c2d7c4e0c6ff0369 |
| 8 | `capture/xhs954_restored_verify_20261107.jsonl` 恢复后首启 | spawn 60919 | 100.9s | req=33 sign=100 ssl（edith h2） verify_snapshot=2；hasStoredSsk=YES | 2,216,874 | 6ace6aca2249064c63ff368d386db0f2cfd23ecf662dbe4bea21df79c3b3cc7b |

崩溃对照（仅记录，未再注入）：`capture/xhs954_second2_20261107.jsonl` 45 events（增强探针 watchdog 18.89s SIGKILL）；`capture/xhs954_restore_verify_20261107.jsonl` 566 events（restore 首跑 `Frida.version` ReferenceError + resume 3s 后进程终止，crash 报告 `discover-2026-11-07-034356.ips` 70,471B：EXC_BAD_ACCESS/KERN_INVALID_ADDRESS 0x16c3fe6e4，faultingThread=23 "KSCrash Exception Handler (Primary)"，地址位于两线程栈之间 GAP，疑信号/栈异常；改 spawn 回放后稳定）。

---

## 4. 启动时序链（实测顺序）

```
launch
 └─(系统栈 h2, libboringssl)
     ├─ as.rnote.com/api/v1/cfg/ios        # 设备 shield 配置/密钥材料（POST，body 含 appid/channel/did?/g?/ext/kernel_os_version/magic/os/sdk_version）
     ├─ as.rnote.com/api/v1/register/ios   # 设备注册：body a/d/e{device_id,sid}/g/k/p/s/u/v/vd
     ├─ as.rnote.com/api/v1/profile/ios    # 设备画像：body 同构 + d(~5.2KB)
     ├─ as.rnote.com/api/v1/prb/ios        # 上报：body 同构 + d + e{device_id,sid,uid} + x
     └─ as.rnote.com/api/v1/dvf/ios        # 设备校验：body 同构 + d(二进制头 AAAAAAAA...)
 └─(Cronet 栈, h2/h3，ObjC CRN 层给明文)
     ├─ /api/sns/v1/system_service/device_params_info (POST ×7)
     ├─ /api/sns/v1/system_service/config?launchtimes=N / launch?build=9540813 / update_device (POST)
     ├─ /api/sns/v1/system/switch_config?api_level=15.8.8&config_hash=...
     ├─ /api/sns/v1/system/cold_start_config?need_user_info=1 / migration_config
     ├─ /api/sns/v3/system_service/flag_exp?deviceLevel=1 / splash_config / push racing result
     ├─ /api/sns/celestial/connect/config?...&device_id=<shield kid>&user_id=<uid>
     ├─ /api/sns/v6/message/detect?sid=session.<sid> / account_info/anomalies?idfv=... / phone-binding-dialog
     ├─ /api/sns/v1/user/me/authority?scene=1   # 抹态零态窗口出现；恢复后窗口未出现（SSK 已缓存，非鉴权失败）
     └─ 业务：homefeed(rec) / categories / search placeholder / note detail preload / ads_engage / growth 等
```

关键凭证依赖：`did`、`gid`（x-mini-gid，注册响应轮换）、`k`（mua payload，白盒 X25519 私钥 hex 形态，**每会话变化**）、`s`（16B 盐 hex）、`u`（uniform_id，profile 下发/回显）、`sid`（session.*）、`device_id`（= 旧 keychain `xy_sc_sh_tk_k` 值）。

---

## 5. as.rnote.com 注册链（A 级，probe5 窗口 h2 明文）

端点/流：sid1=cfg，sid3=register，sid5=profile，sid7=prb，sid9=dvf。响应均 gzip，h2 明文由 `scripts/dyn/xhs954_h2_extract.py` 还原（`artifacts/probe5_asrnote_h2.txt`、`artifacts/asrnote_bodies_20261107.jsonl` 22 records/77,698B）。

### 5.1 请求/响应实值（probe5，抹态后、恢复前）

- **cfg/ios** 请求：`{"appid":"ECFAAF02","channel":"","did":"00000000b53ffcddfb0212512188680ce94705e7","ext":"1","g":"7f74bb16abe25758212487818601bf4f54cffbb847359ab777b39679","kernel_os_version":"19H422","magic":1356590562,"os":"ios","sdk_version":"2.2.42"}`
  响应：`{"result":0,"success":true,"data":"<10.4KB base64 加密 blob>"}`（zero 与 probe5 两次 cfg 的 response data 前缀相同 `o+MzzfJwjVdcBtrIBjRgx3Zm0KfmsrmAblIhZSk9TNXj9h0J0v4nK+P...`，疑似同一配置密文，未解）
- **register/ios** 请求：`{"a":"ECFAAF02","d":"<~900B b64 密文>","e":{"device_id":"99985CD0-8E19-4FB3-995B-D688F2C4703C","sid":"session.1790089477626406567929"},"g":"7f74bb16abe25758212487818601bf4f54cffbb847359ab777b39679","k":"3d6008ed6fc2bdbb4a88e58f9deb74a34e1c1730b1a0d00c3296faa2a87fef78","p":"i","s":"dd7cbaea05baf1cdb9dce9ea52b36e5b","u":"00000000b53ffcddfb0212512188680ce94705e7","v":"2.2.42","vd":"AAUAAAABPDupDvzwxvfO8pmahAi1fwPN3/Q4XwEeFWFigQX/7WE1Qmr69rZqNLYJUeiCe+GUTJs2Heqm4iw="}`
  响应：`{"result":0,"success":true,"data":{"g":"7f74bc32a3705758212485ca8601bf4f54cfd748473599ec770b33b2","v":false}}` → **新 gid 下发**
- **profile/ios** 请求：同构，`d` ~5248B；响应：`{"data":{"u":"00000000b53ffcddfb0212512188680ce94705e7","v":false}}`（u 与零态下发值一致，回显/复用）
- **prb/ios** 请求：`{"a":...,"d":"8nFIu...","e":{"device_id":...,"sid":...,"uid":"6aa8007d0000000001004400"},"g":...,"k":...,"p":"i","s":...,"u":...,"v":"2.2.42","vd":...,"x":"2"}`；响应：`{"data":{"c":"","d":"","s":"0","k":"0","r":"36fa2439-78eb-44b4-8aaf-38d21f302d4c","t":"-1"}}`
- **dvf/ios** 请求：`{"a":...,"d":"AAAAAAAAACA9YAjtb8K9u0qI5Y+d63SjThwXMLGg0AwylvqiqH/veAAAADAJypABMLxJU65lcFAVcAi+7g57epcGfdy/0tY8Vi50CieULX5dRoWjiw5PhRocPg4",...}`（二进制头）；响应：`{"result":0,"success":true,"data":null}`

### 5.2 三轮窗口对照

| 项 | zero 19:22（抹态首启） | probe5（抹态，恢复前） | restored_verify（恢复后） |
|---|---|---|---|
| cfg body did | **无** | `00000000b53ffcdd...`（=u） | 未取 (SSL 未走) |
| cfg body g/k | **无** | g=7f74bb16…、k=3d6008ed… | — |
| register e.device_id | 99985CD0…（沿用） | 99985CD0… | 沿用 |
| register k | 14771a480a1a9bde… | 3d6008ed6fc2bdbb…（变） | 未取 |
| register 响应 gid | 7f74bb16abe257582124878186… | 7f74bc32a3705758212485ca86… | （getGid=7f74bda2…，见 §8） |
| profile 响应 u | 00000000b53ffcddfb0212512188680ce94705e7 | 同值 | — |
| mua c（cfg/register/profile/prb） | 7 / 17 / 121 / 208（zero 为 7/71/105/202） | 5 / 17 / 121 / 208 | 未解（sign=100 条） |
| 签名五头 | x-mini-sig/nsig/gid/s1/mua 齐全 | 同 | 同 |
| SSK 状态 | z_ssk_createRequest=1（冷启动建 SSK 请求） | D24 调用 hasStoredSsk 等 | hasStoredSsk=YES、storedSsk 与抹态前一致 |
| App 状态 | launchtimes=1 首启 | 正常 | 正常，无崩溃 |

> 说明：zero 窗口的 `launchtimes=1`、UDS 清空、keychain 15 项删除均实测成立；但容器 Identity 未清，故 device_id/sid/user_id 沿用（Lead 决定：只 dump 不删）。

### 5.3 签名现场值（probe5，as.rnote 四端点）

| 端点 | x-mini-sig (64hex) | x-mini-nsig (64hex) | x-mini-gid | x-mini-s1 | mua.c |
|---|---|---|---|---|---|
| cfg/ios | dbec1c48d1cf7d1d31945b1e4cce96b07157eac9fc9f2f8bd12eda68dc00484c | 781f18d0cb99441b6fa8475cf17477315c988fa68036fe50301b2ceb9cb7846f | 7f74bb16…b39679 | AAMAAAABZmEJwrWqlRLQwWZtLVW4rJwmaeuTjk6vAl+niwyQQlP5mqyQMDlftxcot30K8LRc0kglDeG0Y74= | 5 |
| register/ios | cbad4b570e86af0f88f252d52175b2f61f20c91991e338006e4a711a7a079aa3 | fdf165e7a7458daa082fa357abab41583ec1dce2f0739a1ae5e7278e2bb794c3 | 7f74bb16…b39679 | AAoAAAABUDbe2OCBuAoOLuyV4KbIj/mQQLcvQMUQs0gQ0RCEsGxHie1wEaPRNbGJylYXPsosa8IGnRcRG3A= | 17 |
| profile/ios | 0d5e1494d2881ac526a422ba4a82d730cb46a46ed90a715ba30a8b4758227f16 | 65c0bb835036252234c6b90f62b735518075a7202b3f8f947babe6a91028aacf | 7f74bc32…b33b2 | AD8AAAABwsYX128nLUaqocatdRQ4KtiAC57/q9OoUVWxcdZcyETce/L1nKF/ybB8xavbXJ5IqI/PgoMGQ1E= | 121 |
| prb/ios | 844f223817060ea010c384cecd70e32d373953ca57e369f83a5ab23043bd3a03 | 5584a00a914545fd62324c1d69523b7bb01cb259137ff47dcc878594e4fc5023 | 7f74bc32…b33b2 | AGwAAAABbkiARGujlixeKepLdJfcmLwXNgdiT5QqNi+efs7++X7+L9HsLQrDtps7M7C/pTA9tMyT4TNR1sk= | 208 |

> **gid 轮换顺序（A 级）**：同一启动内 cfg/register 用旧 gid（7f74bb16…），register 响应下发新 gid（7f74bc32…），后续 profile/prb 即用新 gid。下次启动 register 再换。

### 5.4 x-mini-mua 结构（108 unique 实测）

`mua = base64url(JSON payload) + "." + base64url(<~128B 二进制签名>)`，payload 字段：

```json
{"a":"ECFAAF02","c":<每请求自增计数>,"i":2,"k":"3d6008ed6fc2bdbb4a88e58f9deb74a34e1c1730b1a0d00c3296faa2a87fef78","m":"<epoch ms>","n":"<32 hex nonce>","o":"<22 字符 b64>","p":"i","s":"dd7cbaea05baf1cdb9dce9ea52b36e5b","u":"00000000b53ffcddfb0212512188680ce94705e7","v":"2.2.42"}
```

- `k`：会话级参数，冷启动/每次启动变化（实测 3fbd25ab… / 61c3131c… / 63daf1d6… / 14771a48… / 3d6008ed…）。
- `s`：16B 盐 hex（全局 0x114f0ec69 经 0x10358f024 hex 化的静态提示，运行时同窗口内恒定，实测 `dd7cbaea05baf1cdb9dce9ea52b36e5b`）。
- `i`=2、`p`="i"、`v`="2.2.42" 固定。
- `o`：22 字符 base64（可能为设备指纹/环境摘要，待 static-sig 定性）。

### 5.5 D16 HMAC 五站点实值（zero capture，修正后 LR 偏移）

| 站点 | LR (return addr) | 语义（Lead/static-sig） | 实测 key | msg |
|---|---|---|---|---|
| S1 | 0x1035ba2a8 | key=sp+0x2578；msg=`"EPOC"+LE_u32(epoch_day)` → ek | 029e212aad7ba2892807b2ef9d878ecf5303aeabee4da2664ef8a05a0a48c60f | `"EPOC"`+LE32(0x511c=20764=2026-11-07) |
| S2 | 0x1035ba3a4 | key=ek；msg=`"NONC"+32hex` → nk | ek=1d991468dde387295edfa8fe195b0c657cc5673695482032cf6adb79c86860d6 | `"NONC"`+same nonce |
| S3 | 0x1035ba498 | key=ek；msg=`"TOKN"+32hex` → tk | ek | `"TOKN"`+same nonce |
| S4 | 0x1035baae0 | key=tk；msg=P1/P2 原像（523B）→ out 低 16B hex=nsig[32:64] | tk（每请求随 nonce 变） | 32hex nonce+…（zero capture 仅截 256B） |
| S5 | 0x1035bbaf4 | mua/env/s1 站点 | 见 artifact | `"GET\n/api/sns/v6/homefeed\nclient_volume=0&geo=&known_signal=…"`（2466B，截 512B） |

产出：`artifacts/d16_hmac_sites_zero.jsonl`（523 条，S1 104/S2 105/S3 105/S4 105/S5 104）。

### 5.5b probe6 修正探针（A 级，D22 全量；站点 LR 修正 +4 后）

修复：`nMsg2` 声明由 3 参改为 2 参（`objc_msgSend` 调 UTF8String 不再 `bad argument count`）、D22 站点 LR 改为函数下一条指令（0x1035ba2a8/3a4/498/ae0/bf4）。一次 spawn（pid 61056，111s，crash=false）后 D22 命中 **485 条 = 5 站点 × 97 请求**，`artifacts/probe6_probe_records.jsonl`（617 条，638,285B sha256=8b7318fd9eaf40ac87919dfb39c9897f728d821ad673e92029bc8b7cc48f696e）。

- S1/S2/S3 仍为 `EPOC`/`NONC`/`TOKN` 前缀（key 同 zero capture：ROOT_KEY 029e212a…、ek 1d991468…）。
- **S4（key=tk）：msg 587B 全量、out 32B 全量**（例：out=4554446a0d69dbe7877554d4835ea9c62b9187d2323a4e80df2855b4858c49ea；msg 结构可见 `32hex nonce + "di2hYJFbPHRnyNnw6YARNyzPMcozI1Eqiu8bc69KQ4WQ6vtUk235S3lRZ7XVChK-kOk9-cn-WNcqAnWpGJ1JhVjR03E2cTMnghW5SoJcfNuHhCychT-Sw5LeWP5IO08jmMjvViA8H7BOdK_uNdbDbUesepmcTNoWvnGzXOjR9OfQTR_tBBxl---G2GLRDOL9zyQvF6KUCYsmSu7LaDn2s5QGI5Y8aaJiu-prRsb8rui38xKUhD4ZgXSPvQzK3as2oLd5XY7UU2Md"`）。
- **S5（mua/env 站点）：msg 全量 1086–2857B**，明文即签名原像：`METHOD.url.QUERY.e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855.<jwt-json>.<...>`（空 body 时 SHA256 为 e3b0c442…；例：`GET./api/sns/v6/homefeed.client_volume=0&geo=&known_signal=…`、`POST./api/v1/cfg/ios..28eabddf…`、`GET./api/sns/v3/system_service/flag_exp.deviceLevel=1.e3b0c442…`）。
- D23（sign core 出口）：97 次命中但返回对象 class=`nil`（retval 非 ObjC 对象，疑 tail-call/非对象返回）→ 未取到 5 键 dict；签名五头实值已由 fullnet L4 TITiny hook 提供（§5.3），D23 列为可选未解。
- D20 `+securityEncrypt:`（imp 0x103591eb8，enc `@24@0:8@16`）：本窗口仍 **0 调用**（d 生成非本轮路径）。
- D19：enter args `["0x2826e8360","0x281a6ef40","0x280435f20","0x0","0x16c3725a8","0x16c3725a0"]`，全局槽 enter=0x0、leave=0x1a1b5dc7040（className null）；leave retval OS_dispatch_data。

---

## 6. 传输层结论（h2 vs h3 / 明文获取路径）

1. **as.rnote.com = 系统栈 TCP/TLS h2**（probe5 窗口 A 级）：`libboringssl` hook 得到 SNI `as.rnote.com` 36 条、ALPN=h2、gzip 响应；5 端点请求/响应明文完整。**同一 App 在 second_plain 窗口 as.rnote 未走 libboringssl**（仅 `nw_connection_create/start as.rnote.com:443`，无 SSL 事件），推断该次协商到 h3/QUIC 或走不同网络栈 → **as.rnote 的 h2/h3 选择不稳定（Alt-Svc 缓存/NQE 相关），是后续复抓要注意的变量**。
2. **业务 API（edith/rec/www/gslb.rnote.com、rednotecdn 等）= Cronet 内部传输栈**：libboringssl 完全不可见（probe5 ssl 369 条均为系统栈 edith.rnote.com/ros-upload 等）；响应明文由 ObjC `CRNHTTPProtocolHandlerProxyWithClientThread` `didReceiveResponse:` / `didLoadData:` 取得，响应 class=`CRNHTTPURLResponse`，headers 普遍 `Alt-Svc: h3=":443"; ma=2592000,h3-29=...; quic=":443"`（腾讯 EdgeOne/nginx 边缘）。
3. **QUIC 判定证据**：`libquic.dylib` 已加载；udp 事件 `W|175.12.122.167:443 bytes=47,950`（UDP:443 上行）；`conn` 中同 IP 同端口 tcp+udp 并存；Cronet Alt-Svc 宣告 h3。**h3 wire 载荷未解密**（未在 libquic 内定位明文/密钥点）——旧项目"QUIC 响应侧空白"在本次以 **ObjC CRN 层明文**闭合（A 级），但传输线级别 h3 解密列为限制。
4. 系统栈其他 TLS 站点（SSL SNI 统计，probe5）：t2.rnote.com R41/W22、as.rnote.com R36（W 若干）、crash.rnote.com、apm-native、lng、vesta、edith.xiaohongshu.com、spider-tracker、ros-upload.xiaohongshu.com(http/1.1) 等。
5. **JFTD 自检实锤**：每窗口均有 `127.0.0.1:{22,4444,6000,6100,8100,10080,10081,18500,18924,27042}` 各 3 次 connect（端口扫描式自检）；本机注入用 27045，未命中其列表。

---

## 7. 4KB 加密页（0x38000）dump

- 运行态 `base=0x104f3c000`、`slide=0x4f3c000`，`base+0x38000` prot=r-x 可读。
- `artifacts/xhs954_decrypted_page_0x38000.bin` 4096B sha256=c850ab9566f57ddf9442fce0211e2b0709a0e219d794d2e514b4aa8f9ba3cd3c；entropy 6.3521、printable 16.5%、`Instruction.parse` 600/600 条 0 错；页内 imp0 0x10003891c 解出 `sub sp, sp, #0x30`。
- 磁盘同偏移 sha256=639387dc3dea0471521992c4ad3830f075d9367cb57b9e7847561e3aeb87ac77、entropy 7.9500 → **fairplayd 运行态解密已证**。
- `artifacts/xhs954_machheader_64.bin` 64B sha256=059f6e91a312f4c9eec06e91664eeb9ddd89d4bb7dff440dbc50f0d054f45deb（magic 0xfeedfacf、ncmds 0x9a、sizeofcmds 0x4308）；报告 `artifacts/crypt_page_report.txt`。
- 页内 ObjC IMP（static-entry 清单）：AppDelegate `-init` 0x10003891c、XYAppDelegateURLRouteHandler `-initWithContext:` 0x100038990、XYSessionManager `-user` 0x100038d48 / `-exp_user` 0x100038e8c。

---

## 8. 抹态实验（备份 / 抹态 / 恢复）与回滚状态

### 8.1 备份（双重校验，Lead 复核通过）

设备 `/var/jb/tmp/bk954_20261107_1930/`（App kill -9 后静止采集）：

| 文件 | size | sha256 |
|---|---|---|
| container_full.tar（全容器，仅排除 Library/Caches，设备保留未拉） | 849,715,200 | fcae6c54099bbf65fe3f7a14739d6ae83a5d78f5c45e80e9ed9b119ead3405f2 |
| container_identity.tar（排除 Caches+rn bundle 627M+Documents 154M，4190 条目） | 40,499,200 | f3e18ef104720d9eead12be99257c4af925a88369cc37d33608efcb7f74657f5 |
| kc.db / kc.db-wal / kc.db-shm | 4,165,632 / 696,312 / 32,768 | 4c2fea44…b45997 / 5b474f8b…b09870 / — |
| prefs.tar（22 个容器 plist） | 788,480 | 7cf3e459922c6ef47807e5f46e67e9120db55002b2d01e05c608a555ba545bd9 |

主机副本 `artifacts/backup_20261107_1930/`：kc.tar 4,904,960 sha256=b4a84212add1981ffa72d9e5640d5fdf78dd30dd1682d47a6f7ca3e05b4be953、prefs.tar、container_identity.tar + MANIFEST.md（哈希/排除项/回滚步骤）。设备限制：无 gzip/plutil/python3/awk，tar 未压缩。

### 8.2 抹态内容（`capture/xhs954_wipe_20261107_1930c.jsonl`）

- keychain：dump 15 项（genp 14 + key 1，agrp=6E5E8VY4L7.app.share，含 device_id/gid/ip/user_id/idfa/idfv growthInfo×6、`com.xinying.kysvc.tk` 的 `xy_sc_sh_tk_k`=36B "99985CD0-…"、`xy_sc_sh_tk`=96B、`xy_sc_sh_ssk`=44B、`com.xywareinfo.uuid.keychain.servicename` NWKeyedArchiver uuid 0F516E41-7999-4C7B-98FE-4965968D470F、`com.tiny.info` 384B、`XYAuthFlowKit.recover` 621B、`cur.xyoneidentity` 404B、appsflyer 计数器、1 条 kSecClassKey atag=`com.tiny.keys.6a990d6c0000000013031000`）→ 全部删除；`ks_left=0`。
- UDS：184 键全清（`uds_cleared=184`）；cookies=1 清除；`/Library/{HTTPStorages,Cookies,WebKit}` 文件清理；NSURLCache 清空。
- 未清（Lead 决定只 dump 不删）：容器身份缓存。`artifacts/container_identity_dump_20261107/`（3223 文件 / 35MB + SCAN.txt 157 行 + identity_prefs.txt）实值：`com.xingin.discover.plist` device_id=99985CD0…、`xy_safe_mode.plist kSafeModeDeviceIdKey=99985CD0…`、`KAppLaunchTimes=109`、`AppsFlyerRealLaunchCounter=6`、`AppsFlyerFirstLaunchDate=2026-09-22_080439-0700`、`KAppFirstLaunchTime=2026-11-07 10:36:36`、`XYAuthFlowLastAccountSwitch.current=6aa8007d0000000001004400`、`com.apple.DC.AppAttestAppUUID=3362E962-362D-4536-BF49-DB5A9846DC45`、`com.tinysdk.store.tiny_app_attest_key_id=/9PAPXoOPeYs94TmQDxgvHySAtz9djrxZbBzpx4G/IY=`、`XY_AppleAttributionToken_key` 等；未发现 `Current_XYAUUser` / sid ASCII 明文。

### 8.3 恢复（A 级）

`hooks/xhs954_restore.js`（`scripts/dyn/xhs954_gen_restore.py` 从 wipe 的 ks_item 生成，数据 15 项 b64 完整）→ spawn 注入，`SecItemAdd` 回放：**added=15 failed=0**；`SecItemCopyMatching` 校验 genp count=14、key count=1（与原始一致）；del 阶段 -25300(errSecItemNotFound) 5 项、其余 0（正常）。`capture/xhs954_restore_apply3_20261107.jsonl`。

恢复后首启（`capture/xhs954_restored_verify_20261107.jsonl`，pid 60919，100.9s，crash=false）：`verify_snapshot`×2 → `hasStoredSsk=YES`、`storedSsk=u/VDHl5MBM2+YT6+WYYkFZhpI5L/Q0n78FXecZ5zzsY=`（与抹态前同值）、`hasLocalSsk=YES`、`isSskEnabled=YES`、`storedSidSskPair=null`（同抹态前）。未发 `/user/me/authority` —— **不是鉴权失败**：SSK 已缓存，走缓存路径；同窗口 `celestial/connect/config` 带 `user_id=6aa8007d0000000001004400`、`message/config?register_time=1789395069000` 200，登录态字段有效。
`currentToken` 本窗口 miss（`XYSSHandle.sharedInstance` 方法解析不到，待补）；`TITiny.getGid=7f74bda21e41575821248a1f8601bf4f54cfe798473594f17796b366`。

### 8.4 getGid 与 register 下发 gid 不一致

- 现象：probe5 窗口 register 响应下发 `7f74bc32…`，同窗口 cfg/register 头用旧 gid `7f74bb16…`、profile/prb 头用新 `7f74bc32…`；恢复后窗口 getGid=`7f74bda2…`。
- 解释（B 级）：**gid 每启动轮换一次，register 响应即当前 App 的 gid；getGid 读到的是本轮 register 的结果**，故与"上一窗口 probe5 的下发值"不同。恢复窗口的 register 响应 body 未在本窗口明文取得（该次 as.rnote 未走 libboringssl），故未直接对拍；待补一次 as.rnote h2 窗口即可闭合。

### 8.5 回滚状态

- 备份完好（设备 + 主机双份、sha256 双向核验）；keychain 已从 dump 原样回放；容器身份缓存**未改动**，无需容器回滚；App 现运行于恢复态（SSK 有效），未卸载、未动二进制、未换 Apple ID。
- 已知遗留：keychain 回放后 `pdmn/同步属性` 可能与原始略有差异（如 accessible 映射）；App 读到的业务值（storedSsk 等）已与原始一致。设备端临时文件保留 `/var/jb/tmp/bk954_20261107_1930/`（勿删，可回滚）。

---

## 9. 与 9.45.2 的差异（动态面）

1. **shield/TITiny 注册链仍是启动必经**（as.rnote.com /api/v1/{cfg,register,profile,prb,dvf}/ios，SDK 2.2.42），但 9.54 多出 `prb`、`dvf` 两个端点；`x-mini-mua` payload 结构增加 `o` 字段。
2. Cronet ObjC 面（`CronetNetworkDelegator` + `CRNHTTPProtocolHandlerProxyWithClientThread`）仍可用且响应 body 能取到 URL 关联明文；`CRNCronetEngine/CRNURLRequest` 等 ObjC 壳类不存在（C++/静态链接），9.45 的 QUIC 计划中"ObjC 桥 class 名"在 9.54 需按现有 3 类重新定位（本报告采用 CRN protocol handler）。
3. 9.45 的 QUIC 候选偏移全部不可复用（本次全部运行时定位/字符串+类元数据）；9.54 的 h2/h3 分布出现窗口间漂移（as.rnote 有时 h2 明文、有时非 h2）。
4. 9.54 启动资源/看门狗更敏感：增强探针（合并版）曾使启动超 18.89s 被判 `0x8BADF00D` SIGKILL；纯 fullnet 多窗口稳定。晚 attach（>45s）+ spawn 前 hook 均可工作，后台挂起 App 不可 attach。
5. 键材/身份仍沿用旧组 `6E5E8VY4L7.app.share`；`uid`/`device_id` 持久化在容器 prefs/DB（非仅 keychain），抹态只清 keychain/UDS 不清容器时身份沿用。

---

## 10. 未解清单与限制

1. **h3/QUIC wire 解密未达成**：`libquic` 内解密明文/密钥点未定位；现以 CRN ObjC 层明文替代（响应完整，但无法观察 QUIC 帧/流级细节）。
2. **cfg 响应 `data`（~10.4KB 加密 blob）未解**：疑似服务端配置/密钥材料，零态与 probe5 两次密文前缀一致。
3. `d` blob（register ~900B / profile ~5248B / prb ~608B / dvf 二进制头）明文未闭合：D20 `+securityEncrypt:` 静态不可达（witness 派发），需运行时 oracle；probe5 窗口 securityEncrypt 未被调用（d20_secenc=0）。
4. D22 HMAC 探针站点偏移差 4B（真实 LR=+4：0x1035ba2a8/3a4/498/ae0/bf4）导致 probe5 未采到 hmac 数据；zero capture 侧已有 D16 数据但 S4 523B 只截 256B、S5 2466B 只截 512B。
5. D23 sign 返回字典 5 键（sig/nsig/s1/mua/gid）因 `getStr` arity bug 未解出值（`objc_msgSend` 调 UTF8String 需 2 参 fn）——待修后一轮可闭合。
6. `/user/me/authority` 在恢复后窗口未出现，"SSK 缓存跳过"为推断（B 级），未做单变量对照。
7. `currentToken`（XYSSHandle）在 verify 快照 miss（+sharedInstance 解析问题）。
8. container 身份缓存未清（设计如此，用户/Lead 决定）；若要验证"完全新设备"注册链，需另立批准实验。
9. 150s 窗口内没有出现 captcha/短信二次验证/风控拦截；`x-mini-*` 完整性与服务端 403 的因果关系未做验证（同请求同字节≤3 红线）。
10. 设备侧 SSH 不可用（2222 拒绝），所有设备动作经 Frida；设备无 sqlite3/gzip/plutil，容器 DB 直接读取受限。

---

## 11. 产物清单（路径 / size / sha256）

### capture/
| 路径 | size | sha256 |
|---|---|---|
| `capture/xhs954_attach_20261107_185233.jsonl` | 499,150 | 9942731a855ae465cc87f6a138896964c733d55ae0a7a15b9a0cee0698b8d619 |
| `capture/xhs954_spawn_20261107_190018.jsonl` | 4,828,522 | 94df865293138fc9c86d68667ae9ccadcb4f1d8ff71bca376764ec183a28eeff |
| `capture/xhs954_spawn_regbase_20261107.jsonl` | 2,300,871 | b622645d9f96c52eae01f8a050a796dde4a79b315c127d28f4a86f0435005220 |
| `capture/xhs954_zero_20261107_1922.jsonl` | 6,251,509 | 8f3b1b1e06902f48d0de8358c9d5d0da450f9fc5b4618e5744fee0c12218a8cc |
| `capture/xhs954_second_plain_20261107.jsonl` | 2,535,138 | e5c3dda140fc195a721a05be7e340b6a8b13f5a1cdd3a888aafad66aca34d372 |
| `capture/xhs954_probe5_20261107.jsonl` | 9,952,150 | 75fcfc3157b92fdf3366f93da6ccce6e24b913a588ebf6b04088b217f02b345f |
| `capture/xhs954_restore_apply3_20261107.jsonl` | 3,996 | f031b54acd0e6b30a6aa566aa8e274489d7887a9fbde25f6c2d7c4e0c6ff0369 |
| `capture/xhs954_restored_verify_20261107.jsonl` | 2,216,874 | 6ace6aca2249064c63ff368d386db0f2cfd23ecf662dbe4bea21df79c3b3cc7b |

### artifacts/（节选，全部相对项目根）
| 路径 | size | sha256 |
|---|---|---|
| `artifacts/analysis_spawn1.txt` | 313,379 | 8b23859b529a2aeab5671bcd783a08b6f41f69196d0edb9d74709254ee65ffeb |
| `artifacts/zero_analysis.txt` | 57,330 | b411d4ee206ee6ec2ef119ce61c78be546781b7e0be9dd98d701b5840a617d4b |
| `artifacts/probe5_asrnote_h2.txt` | 15,786 | b75b3bac74e46c74b9e6aec0ce6712a11d52d645f3c635b6734a9f3b3e1a536c |
| `artifacts/asrnote_bodies_20261107.jsonl` | 77,698 | 4ca33932bbb69c4a86e884dcd9e9ca2b6161a7d21a44f1d612d94424425a6873 |
| `artifacts/d16_hmac_sites_zero.jsonl` | 373,206 | 93ce0de78a612d72972f17f9dd0934efa9b36939ae8a99ef03d50b3ae0f727e1 |
| `artifacts/probe6_probe_records.jsonl` | 638,285 | 8b7318fd9eaf40ac87919dfb39c9897f728d821ad673e92029bc8b7cc48f696e |
| `artifacts/restore_items_20261107.json` | 6,257 | 3b00bc70e8139b454942216c1061fca4cfb3852a21c82ac7e49d7530bed9134e |
| `artifacts/xhs954_decrypted_page_0x38000.bin` | 4,096 | c850ab9566f57ddf9442fce0211e2b0709a0e219d794d2e514b4aa8f9ba3cd3c |
| `artifacts/xhs954_machheader_64.bin` | 64 | 059f6e91a312f4c9eec06e91664eeb9ddd89d4bb7dff440dbc50f0d054f45deb |
| `artifacts/backup_20261107_1930/`（kc.tar/prefs.tar/container_identity.tar/MANIFEST.md） | — | 见 §8.1 |
| `artifacts/container_identity_dump_20261107/`（3223 文件/35MB + SCAN.txt + identity_prefs.txt） | — | — |
| `artifacts/crashpull_1131/`（discover-2026-11-07-032730/033121/034356 .ips） | 48,276 / 124,791 / 70,471 | EB0BF2E6… / C4C29834… / （034356 未单列 sha256） |
| `artifacts/spawn1_resp_bodies.jsonl`、`spawn1_key.txt`、`probe5_events.jsonl`、`zero_asrnote.jsonl`、`zero_hmac.jsonl` 等 | — | — |

### hooks/（脚本）
`xhs954_fullnet.js`（9 层）、`xhs954_probe5.js` + `xhs954_probe5_capture.js`（合并探针）、`xhs954_verify_snapshot.js` + `xhs954_verify_capture.js`、`xhs954_state_wipe.js`、`xhs954_restore.js`、`xhs954_anchors.js`、`probe_954_attach.js`、`probe_954_objc_methods.js`、`xhs954_zero_extra.js`、`xhs954_zero_capture.js`。

### scripts/dyn/（工具）
`xhs954_capture.py`（runner）、`xhs954_parse.py`、`xhs954_analyze_spawn.py`、`xhs954_extract_key.py`、`xhs954_quickview.py`、`xhs954_zero_extract.py`、`xhs954_h2_extract.py`、`xhs954_export_asrnote.py`、`xhs954_gen_restore.py`、`xhs954_container_scan.py`、`xhs954_extract_page.py`、`compare_page.py`、`worker_diag.py`、`spawn1_netmap.py`。

---

## 12. 复现命令（摘要）

```powershell
# 1) App 置前台（后台挂起时 attach 会阻塞）
#    ios_ssh cmd="uiopen --bundleid com.xingin.discover"
# 2) 纯 fullnet 抓包（spawn 模式，先 kill 旧进程）
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\dyn\xhs954_capture.py `
  --mode spawn --bundle com.xingin.discover --hold 150 `
  --js projects\xiaohongshu_9_54\hooks\xhs954_fullnet.js `
  --out projects\xiaohongshu_9_54\capture\xhs954_XXX.jsonl
# 3) as.rnote h2 明文
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\dyn\xhs954_h2_extract.py `
  projects\xiaohongshu_9_54\capture\xhs954_XXX.jsonl as.rnote.com artifacts\XXX_h2.txt
# 4) keychain 恢复（spawn 注入，App 内 CF 层 SecItemAdd）
.\.venv\Scripts\python.exe projects\xiaohongshu_9_54\scripts\dyn\xhs954_capture.py `
  --mode spawn --bundle com.xingin.discover --hold 30 `
  --js projects\xiaohongshu_9_54\hooks\xhs954_restore.js --out projects\xiaohongshu_9_54\capture\restore.jsonl
```

---

## 13. 收敛记录（可选补证已完成 1 次）

- 已按 Lead 指令完成 **1 次**修正探针（probe6，pid 61056，111s，crash=false）：修 `getStr` arity、D22 站点 LR +4 后，D22 五站点 485 条全量落盘（含 S4 587B msg+32B out、S5 1086–2857B 签名原像）；D23 返回对象 class=nil（未取到 dict）、D20 仍 0 调用，均记录为未解/可选。
- **未再抹态、未删任何东西**；keychain 保持恢复态；App 现运行于恢复态（probe6 spawn 出的 pid 61056）。
- 若继续：D23 建议改 hook `TITiny +signWithMethod:url:payload:` 返回（fullnet 已有）或 0x1035b9f8c 调用方；D20 建议 chase `d` 生成调用链（witness 派发）后再定 hook 点。未解主项不变：h3 wire 解密、cfg data blob 解密、`d` blob 生成、currentToken getter。

## 14. 真零态实验（2026-11-07 20:17–22:20 PST / 2026-11-08 12:17–14:20 CST）

> 本节记录 Task-4「真·零态重做」：备份 → 清缓存/抹态 → 冷启动首启 → 隐私同意门 → 登录 → as.rnote 设备注册链 → 第二启对照 → 恢复 → 再登录恢复会话。所有 capture 为设备端 epoch 秒（`_ts`，PST）。
> 授权：Lead m01164（用户全部授权清缓存，要求先备份、后恢复、全程留证）；边界：不卸载 App、不改 Apple ID、不新注册账号、不重放请求；设备端临时文件只落 `/var/jb/tmp/`。

### 14.1 清缓存范围与备份（A）

**备份（`artifacts/backup_20261107_2025/`，设备端 `/var/jb/tmp/bk954_zero_20261107_2025/`）**

| 文件 | size (B) | sha256 |
|---|---|---|
| container_full.tar | 837,386,240 | 869D76267E5D587B4429FA51F1951A14E61D2A8662D34C5B7E1C2BF24B1A2733 |
| container_identity.tar | 33,034,240 | 6C5F410E415D2A4470DCD483A35B9F3C2F3389BC3968B9F29F446FEAFAA1DB47 |
| group.tar | 10,240 | D85C66A600DC9248B0479FD105540392C18E592003F4122A33BFA5E8DF0EDE3E |
| prefs.tar | 81,920 | 5AACA0300E7A81547D9EE6835232625583B470A5D8383D7C2FA282EFB0A23FD6 |
| kc.db | 4,165,632 | AF4AD70A8052CB9D8E0CBEF4E316CE2F0A7F7A490CC313B1053E34F227C33096 |
| kc.db-wal | 2,142,432 | F176F75FF57AB6F0CB5D749D80AAA59B54E89DAE0A9D3C0A04F4ED8F54045E5F |
| kc.db-shm | 32,768 | 52D6565D178EC70A6FB6F1204A1DDE4D706A117CCEA858204321AD478F735897 |
| keychain_items_dump.json | 15,816 | 129969D02A176A30E0A804A2C3D6D6F64B2C26F6A7075CE79019EE3AB9C98BE1 |

MANIFEST.md 含路径/size/hash/回滚步骤；Lead 已独立复核全部 hash 通过（m01339）。

**抹态（B，A 级）**

- keychain 组 `6E5E8VY4L7.app.share` 15 项（genp 14 + key 1）dump 后删除：`ks_left=0`（capture `xhs954_wipe_zero_20261107_2025.jsonl` 13,989B/38 events）。
- UDS/偏好/cookies：`hooks/xhs954_state_wipe.js` + SSH `dev_zero_wipe.sh`。
- 数据容器 `/var/mobile/Containers/Data/Application/CD4EEC73-A77E-4CDF-BCB9-6F30BCDBC744`：**before 14,586 files → after 0 files**（保留目录与 drwx------ mobile:mobile）；App Group `A8DCB1D9…`：4 files → 1（仅 `.com.apple.mobile_container_manager.metadata.plist` 540B）；无 discover 进程；启动前断言落 `artifacts/zero_prelaunch_verify_20261107_2025.json`。
- 设备枚举（备份时）：容器 1.1G、14,596 files、Library/Preferences 22 plist（com.xingin.discover.plist 44KB、ep_gslb/httpdns 归档、com.cmcc.unique.id、com.apple.AdSupport、xy_safe_mode、com.xy.consent、pag_data 等）；App Group 12K/4 files（metadata+Library+LiveShopping）；系统缓存/Preferences 无 xingin 命中；/var/Keychains/keychain-2.db 4,165,632 + wal 2,142,432 + shm 32,768（另有 keychain-2.db.prewipe 1,945,600，Aug26 旧文件，未动）。

### 14.2 真零态首启：隐私同意门（关键发现，A）

- 首启窗口（`capture/xhs954_fullzero_20261107_2025.jsonl` 1.77MB / 2,767 events / held 240.1s / crash=false）：**as.rnote 事件 0 条**；req 仅 14 条（`system_service/config?launchtimes=1`、flag_exp、getflowlist、push/badge、teenager/status、edith/redconfig、sns-na-i*.xhscdn 探测、gslb domainNew）；DNS 仅 flash/edith/routing/rec/sns-cdn/www/qq/crash/mediacloud/apppush/lng/apm-native/baidu/tencent/taobao；SSL SNI 仅 apm-native/lng/edith/crash/routing。
- 截图 `artifacts/fullzero_screen1.png`（1242x2208）：App 停在「个人信息保护提示」弹窗（《用户协议》《隐私政策》、红色「同意」+「不同意」）。
- **结论**：真零态首启 = 启动 → 隐私同意门（网络注册被 gate）→ 同意后 TITiny 才启动设备注册；as.rnote 未发不是 hook/网络问题。这与注册态"每次启动都跑 5 端点"不矛盾：注册态早已过门。
- z_sec 证据（本地生成，A 级，`hooks/xhs954_zero_sec.js`）：`SecItemCopyMatching` 全部 `-25300` 未找到 → 首启本地 `SecItemAdd` 生成：uuid（296B NSKeyedArchiver，新 UUID）、`xy_sc_sh_tk_k` 36B（hex 0x37443336… → "7D36FB45-5EAF-4F…"，**即新 shield kid/device_id 本地生成**）、`xy_sc_sh_tk` 96B、`com.tiny.info`；`xyoneidentity` 未找到。
- 隐私门实现（Lead m02431 静态 + 本侧实测，A 级）：`XYRootVCLaunchItem +hasNotAgreedPrivacy`（va=0x1137305a0，静态 imp 0x1000f4234；运行时 0x102204234）返回值决定 root VC 走隐私页还是 auth flow；另有 `XYPrivacyMonitorLaunchItem +hasNotAgreedPrivacy`（va=0x11372fb28，imp 0x1042ca440）、`+initRootViewControllerInPrivacy`（0x1042d7750）。`hooks/xhs954_gate_bypass2.js` 对前者 `retval.replace(0)` → `gb_call n=1, before=1` → **弹窗消失、直达登录页**（截图 `artifacts/gateb2_screen_15s.png`）。

### 14.3 同意门失败对照表（全部实测，A/B 级；供后续复现规避）

| # | 方案 | 结果 | 证据 |
|---|---|---|---|
| 1 | keyWindow/hitTest 遍历找"同意"UIButton | 命中 UIButton 但 `currentTitle/titleLabel.text` 读到 null、`allTargets=[]` | tap v1/v2/v5/v7；`xhs954_consent_tap*.js` |
| 2 | 整树递归枚举（timer 线程） | Frida agent JS 线程卡死 → App CPU 99.5% → iOS CPU resource 杀 | `discover.cpu_resource-2026-11-07-043302.ips.forced-by-corea` |
| 3 | `setIsSelected:`/`sendActionsForControlEvents:64` on checkbox | 报 `Error: expected an integer`（bool 要传 int）；checkBoxAction 后 `isSelected 0→1` 可勾上，但不能过门 | `xhs954_gate_click_20261107_2144.jsonl` `cb2_*` |
| 4 | `performSelectorOnMainThread` 调 `XYAuthPrivacyViewController pushToNext/oldPushToNext` | **只关 UI**，consentItems 仍为空，次启弹窗重现 | `xhs954_zero2_20261107_2056.jsonl`；`com.xy.consent.plist` `{"anonymousId":"93B5ECE5-…","privacyFramework":"","consentItems":{}}` |
| 5 | 预置 `com.xy.consent.plist`（H3，从备份 423B 结构改 anonymousId/timestamp） | 弹窗仍在、plist 不被重写 | `xhs954_h3_consent_20261107_2125.jsonl`；`artifacts/h3_screen_2125.png` |
| 6 | ConsentSDK 内存态：`+isEnabled`→0（A）/ `+getPurposeStatusWithPurposeId:`、`+isPurposeCheckedWithPurposeId:`→1（B） | `cb_hooked` 成功但 `cb_call=0`（三方法启动期一次未被询问）→ privacy gate 不在 ConsentSDK 链 | `xhs954_bypassA_20261107_2130.jsonl` / `xhs954_bypassB_20261107_2133.jsonl` |
| 7 | `+acceptAll` 直调（class_getClassMethod+imp） | 返回 ok 但 consentItems 未落盘，gate 未开 | `xhs954_c_accept_20261107_2125.jsonl` `c2_call ok=true`；plist mtime 未变 |
| 8 | `dispatch_async_f` 主线程 driver 自动点按 | 崩溃：主线程 `__abort→__stack_chk_fail`（栈破坏） | `artifacts/crashpull_2116/discover-2026-11-07-051638.ips.forced-by-corea` 41,219B |
| 9 | 启动期 hook `UIView didMoveToWindow`/`viewDidAppear:`/`refreshView` 自动同意 | 启动被 FrontBoard watchdog SIGKILL：`0x8BADF00D scene-create … exhausted 19.27s`，faultingThread=0 main-thread（`__ulock_wait→lookUpImpOrForward→objc_msgSend→__handleUncaughtException→objc_exception_throw`） | `artifacts/crashpull_2110/discover-2026-11-07-050940.ips.forced-by-corea` 71,691B |
| 10 | 合成 IOKit 触摸（IOHIDEventCreateDigitizerFingerEvent 等 6 导出，client=0x11962ad70，点 (207,485)pt 等） | 无效果，弹窗仍在 | `xhs954_touch_test.js`；`artifacts/touch_after.png` |
| 11 | SIGSTOP 状态下调用 UI/Enum | 进程常处 `Ts`（iOS 挂起）时，JS 线程枚举 UIKit 永久阻塞、App 卡启动页；`kill -CONT` 后仍卡（已死锁） | `xhs954_gate_login_20261107_2137.jsonl` `lc_start` 后无后续；`artifacts/gate_login_screen_cont.png`（仅 Logo） |

**教训**：①UI 操作绝不能在 Frida JS 线程做，只能在主线程锚点（如 `-[UIViewController viewDidLayoutSubviews]` onEnter）里执行；②bool 参数传 int；③Swift 类方法 hook 用 `class_getClassMethod`+`method_getImplementation`（`objc_getClass` 拿得到 `_TtC9XYConsent10ConsentSDK`）；④`Ts`（SIGSTOP）状态下先 `kill -CONT`；⑤启动期重钩子/重枚举会触发 watchdog 或 CPU resource 杀，必须轻量。

### 14.4 登录窗口：device_password 一taptic 登录 + as.rnote 首启注册链（A，关键）

**驱动**（`hooks/xhs954_recover_click.js`）：主线程锚点（`viewDidLayoutSubviews`/`viewDidAppear:` onEnter）→ 窗口内找 `XYAuthFlowKit.XYACProtocolCheckBox` → `checkBoxAction`（isSelected 0→1）→ 找 `XYAuthWelcomeViewController` respondsToSelector 的按钮 handler → `performSelectorOnMainThread` 依次尝试 `recoverLogin → oneTapLogin → loginButtonAction`（只调一次）。实测 `rc_click(vc=XYAuthWelcomeViewController, via=recoverLogin)`。

**登录链请求/响应（A 级）**

| 请求 | 结果 |
|---|---|
| `POST /api/sns/v1/user/login/validate/device-password` body `after_register=0&device_password=1790089477632745074681&idfa=&idfv=&pasteboard=%28Function%29&ruleId=1&user_id=6aa8007d0000000001004400` | 200 `{"data":{"passed":true},"code":0,"success":true}` |
| 同接口 自动触发（17.8s） | 同上（passed:true） |
| `POST /api/sns/v4/user/login/device_password` body 含 `client_public_key_base64=cRt59KYmUU/sUJpk1elZ2G9E3Zu1o9G/Pnkkk5E9%2BTc%3D&device_password=1790089477632745074681&ruleId=1&user_id=6aa8007d0000000001004400` | 200；data.nickname="温桃的碎片"、data.session="1794059018422744553371"、user_exists=true、bind_phone=true |

登录后**: device_id 新 = `7D36FB45-5EAF-4F60-B590-5A77D36A564C`（≠ 抹态前 99985CD0-8E19-4FB3-995B-D688F2C4703C）；sid 新 = `session.1794059018422744553371`（≠ 旧 session.1790089477626406567929）。随后 `device_params_info` 200、`celestial/connect/config?device_id=7D36FB45-…` 200、`message/detect?sid=session.1794059018422744553371` 200、`/user/me/authority?scene=1/3`、`rec.rnote.com/api/sns/v6/homefeed` 200；截图 `artifacts/recover_screen_45s.png`（发现页已加载 + 「隐私和协议：您已登录 rednote 账号…【知道了】」弹窗）。

**as.rnote 首启（登录后）2 条 POST（h2 明文，`artifacts/asrnote_zero_login_h2.txt` 7,144B / `artifacts/login_window_2148/`）**

| 请求 | body / 响应 |
|---|---|
| `POST /api/v1/profile/ios` | `{"a":"ECFAAF02","d":"<7147B base64>"}` → 响应 `{"result":0,"success":true,"data":{"u":"00000000915ff26fb83c2850ae5b4fbd4ef4ecc6","v":false}}` |
| `POST /api/v1/register/ios` | `{"a":"ECFAAF02","d":"zI1Uzozgi8kb4AC5oRVcWMGEiHdEP0yPF4XQC5bUPDY","e":{"device_id":"7D36FB45-5EAF-4F60-B590-5A77D36A564C","sid":"session.1794059018422744553371","uid":"6aa8007d0000000001004400"},"g":"7f7480dd919e5758212484c58601bf4f54cff398473590047771dc1b","k":"4e24cf14b74c4b0fd67be46b62df2b40c30f4c0d38c789738254773cf539a773","p":"i","s":"cb41c64b395549bcf1b16296f29fae1e","u":"00000000915ff26fb83c2850ae5b4fbd4ef4ecc6","v":"2.2.42","vd":"AFAAAAAB4/8jVYXdpVnhn/Vs56LMCSoz8kfjQjfxGNQxHdoFNxv9pO8m2lireV7uZTpglTFHad3KpIk1nus=","x":"2"}` → 响应 `{"result":0,"success":true,"data":{"c":"","d":"","s":"0","k":"0","r":"a16818a7-00bb-49c8-aa90-2ee203f0e11d","t":"-1"}}` |

- **本轮无 cfg/ios 请求**（A 级）；五头齐：`x-mini-sig / x-mini-mua / x-mini-nsig / x-mini-gid（7f7480dd…）/ x-mini-s1（前缀 ACYAAAAB）`。
- 全窗口：`capture/xhs954_gate_recover_20261107_2148.jsonl` 364,344,280B（20,516 events / 954 req / 7,257 respbody），sha256=1236816aee51f21f98b53c8cfe3a1878eff0850bb4dff133704bff2f273d4706；Lead 独立复核 sig/nsig 91/91 通过。

### 14.5 第二启对照：cfg did==u + 四端点 + gid 轮换（A）

- 窗口：kill 后 spawn 只挂 fullnet（不挂 gate/click），hold 240s，`capture/xhs954_zero_relaunch_20261107_2152.jsonl` **3,150,428B**（5,588 events / req=73 / sign=86 / as.rnote 30 事件 / 2 流 / respfail=6），sha256=bd381a71ab718914c603bb0667f925687671a59b152d709f5b601437dbdb6182；session_end crash=false。
- 启动计数：`system_service/config?launchtimes=24`（KAppLaunchTimes 为多轮零态启动累计，非"本实验第 2 次"）。
- as.rnote h2 明文 4 条 POST（`artifacts/relaunch2/asrnote_h2_decoded.txt` 30,021B；`as_rnote_h2.jsonl` 43,522B）：

| # | 端点 | body 关键字段 | 说明 |
|---|---|---|---|
| 1 | `cfg/ios` | `did=00000000915ff26fb83c2850ae5b4fbd4ef4ecc6`（= 首启 profile 下发/register 使用的 u）、`g=7f7480dd919e5758212484c58601bf4f54cff398473590047771dc1b`、`magic=-1513955982`、`ext=1`、sdk 2.2.42 | **did==u 成立**；首启无 cfg、第二启有 cfg |
| 2 | `register/ios` 重发 | `d` 长 base64；`e={"device_id":"7D36FB45-…","sid":"session.1794059018422744553371"}`（**本启 e 不含 uid**）；`g=7f7480dd…`；`k=ffb17f3616aa486141cbfe38d1989903d51f96433eb1b2da982c215c30e5261f`（新 k）；`s=3c6db9172f1e21af500ed36005c436b6`（新 s）；`vd=ABcAAAAB…` | k/s 每次启动轮换 |
| 3 | `profile/ios` 重发 | `d=7,492B`；`e={device_id,sid}`；**`g=7f74848e993f57582124866a8601bf4f54cf6ea847359059779974e5`（gid 已轮换）**；`k=ffb17f…`；`vd=ACcAAAAB…` | gid 在 register 后、profile 前轮换 |
| 4 | `prb/ios` | `d=575B`（首字节 AAAAAAAAACD…）；`e={device_id,sid}`；`g=7f74848e…`；`k=ffb17f…`；`vd=AEsAAAAB…` | 第二启新增 prb |
| — | `dvf/ios` | 无 | 首启/第二启均未出现 |

- as.rnote 响应体：本轮 h2 R 流为加密二进制（含 gzip 段解压后仍加密），CRN `respbody` 无 as.rnote URL 映射 → **第二启响应明文未拿到**（与首启一致；首启 resp 明文来自 Lead 侧独立扫描）。
- 首启 vs 第二启差异（gate 真值表）：

| 场景 | launchtimes | 隐私弹窗 | cfg | register | profile | prb | as.rnote 条数 |
|---|---|---|---|---|---|---|---|
| 抹态首启（无 hook） | 1 | 显示 | 无 | 无 | 无 | 无 | 0 |
| 抹态首启（gate hook 过门） | ~ | 无（登录页） | 无 | 无 | 无 | 无 | 0 |
| 登录窗口（recoverLogin） | ~ | 登录页→发现页 | **无** | 有（e 含 uid，k=4e24cf14…，gid 7f7480dd…） | 有（d 7147B，u=下发 00000000915ff26f…） | 无 | 2 |
| 第二启（登录态持久） | 24 | 显示（未 hook） | 有（did==u，g=7f7480dd…） | 重发（e 无 uid，k=ffb17f…） | 重发（g=7f74848e…） | 有 | 4 |

**结论（G1/G2 判定）**：as.rnote 设备注册链 gated by **登录态**（G1 成立：登录前 0 次 / 登录后出现）；隐私同意门（`XYRootVCLaunchItem.hasNotAgreedPrivacy`）是启动路由门，不是 as.rnote 的直接开关。第二启在"已登录+（未 hook）隐私弹窗仍在"情况下仍发 cfg/register/profile/prb → 同意门仅 gate UI 路由，不 gate 网络注册（A 级观察；与 G2 失败对照一致：consentItems 不影响）。

### 14.6 恢复（C，A 级）

- 容器/Group：`dev_restore_zero.sh` 清空后解 tar：before 9,262 files → **after 13,593 files / 4,653 dirs、prefs 22 个 plist**、App Group 4 files、`RESTOREDONE`。
- keychain：`hooks/xhs954_restore.js` spawn（pid 64753，hold 30，crash=false）→ `total=15, added=15, failed=0`；`restore_verify genp count=14 / key count=1`。capture `capture/xhs954_restore_final_20261107_2156.jsonl` 3,983B sha256=4487fe57487b4220be4dc19cfc90acf0ab5a4b76ff1410a9c6766b3e8b535030。
- 恢复后验证（fullnet+verify_snapshot，`capture/xhs954_restore_verify_final_20261107_2157.jsonl` 1,863,791B sha256=a790ced56827211919b444821d14d375fc1e8109de0d434e822631d88caf653d；截图 `artifacts/restore_final_screen.png` 109,979B sha256=eee7bc7d07ca51aadabe951ba55a8a8b2fdb1196a7fadf5cf6aef069d483bdcd）：
  - `hasStoredSsk=YES`、`storedSsk=u/VDHl5MBM2+YT6+WYYkFZhpI5L/Q0n78FXecZ5zzsY=`（与备份同值）、`storedSidSskPair=0`、`hasLocalSsk=1`、`isSskEnabled=1`、`getGid=7f74846af848575821248eb78601bf4f54cf8…`。
  - as.rnote cfg 出现：`did=00000000b53ffcddfb0212512188680ce94705e7`（= 备份 `ti.store.uniform_id`）、`g=7f74846af848…`、五头齐。
  - `system_service/config?launchtimes=12` 200；`homefeed` 200（发现页加载）。
  - **`message/config?register_time=1789395069000` 与 `/user/me/authority?scene=1` HTTP 200 但 body `code=-100 "登录已过期"`**：恢复态旧 session（session.1790089477626406567929）在本轮登录（新 session.1794059018422744553371）后被服务端吊销 → 本地设备身份/SSK 恢复成功，但旧登录会话已失效（登录实验确定性侧效，非恢复失败）。

### 14.6b 再登录：恢复登录态（A 级，2026-11-07 22:10–22:20 PST）

恢复后旧 session 被首启登录吊销（`message/config` 与 `me/authority` body `code=-100 "登录已过期"`），App 走"已登录但过期"路径并弹 `XYAccountCommonAlertView`（"账号下线提示/重新登录"）。两条程序化路径均被 trap 拦截（`sendActionsForControlEvents:`、`setSelectedIndex:` 报 `Error: breakpoint triggered`），最终采用已 proven 的路线：**清空数据容器（keychain 保留 recover/device_password）→ 冷启动回 welcome 页 → gate 绕过 + checkbox + recoverLogin**。

- 清容器：`dev_rezero.sh` container_before=18,522 → after=1、group=1（metadata）；keychain 未动。
- spawn `hooks/xhs954_gate_recover_capture.js`（job pwsh-38b7fb21641245ea，pid 65248，hold 240）→ `rc_box`（before=0）→ `rc_action`（checkBoxAction）→ `rc_sel 0→1` → `rc_click vc=XYAuthWelcomeViewController via=recoverLogin`（12s）。
- capture `capture/xhs954_relogin3_20261107_2216.jsonl` 370,195,710B sha256=e64ec05db12b7f8e6f45a793d45d4fd97f4e156bb0bb950d55cbe3ed31f7b413；session_end held=240.7 / crash=false / events=21476 / data_bytes=272,433,325；tags ssl 4786 / respbody 7370 / resp 1920 / req 960 / sign 89 / udp 2891；rc_box=1 / rc_action=1 / rc_sel=1 / rc_click=1（recoverLogin）。
- 判据（全 200 + body 成功）：
  - `POST edith.xiaohongshu.com/api/sns/v4/user/login/device_password` → 200，body `code=0, success=true`，nickname=温桃的碎片、red_id=94584161075、session=1794060768201702972338，data 含 ssk/user_token/secure_session；**本窗 device_password=`1794059018427363453343`**（首启登录响应下发、App 写回 recover 项后的新值，非 2148 窗口的旧值 1790089477632745074681）。
  - `GET edith.rnote.com/api/sns/v2/message/config?register_time=1789395069000` → 200，body `code=0, success=true, msg=成功`。
  - `GET www.rnote.com/api/sns/v1/user/me/authority?scene=1` 与 `scene=3` → 200，body `result=0, success=true, msg=成功`（data 960B 密文）。
  - `GET edith.rnote.com/api/sns/v1/user/login/acct_group/list?...` → 200 `code=0`（acct_group_id=3hn31nzk9xk0rx268mw6hgp2a，items 含 current=true user_id=6aa8007d…）。
  - homefeed 200；截图 `artifacts/relogin3_screen_35s.png` 显示已登录"隐私和协议：您已登录 rednote 账号…"浮层。
- as.rnote：本窗仅 1 条 `POST /api/v1/profile/ios`（sign 层），body `e={"device_id":"A4A86D77-FD4E-42AA-B450-E286166ABF79","sid":"session.1794060768201702972338"}`、`k=6d8c0db9…`。**说明**：本轮又清了一次数据容器（保留 keychain），本地 device_id 重新生成 → `A4A86D77-…`（≠ 2148 窗口的 7D36FB45-…）；但 keychain 中 shield 状态（kysvc/recover 等）仍在、服务端已注册该设备指纹，故 as.rnote 只发 profile、不重发 register/cfg/prb/dvf（与首启窗口 profile+register、第二启窗口 cfg+register+profile+prb 形成三窗对照）。

### 14.7 device_password 谱系（E 项已完成，A 级）

- 值 `1790089477632745074681` 在登录前即随启动窗口出现（20:52 起），与备份 keychain `com.XYAuthFlowKit.recover.keychain.servicename`（621B，NSKeyedArchiver，内含 `refreshToken=1790089477632745074681`、`userId=6aa8007d…`、`name=温桃的碎片`）一致 → **来自服务端下发/本地缓存的 refresh token，经 keychain 透传，不是本轮新生成**（类别③透传值）。
- 抹态后旧值仍可用（2148 one-tap device_password 登录成功）说明服务端 refresh token 未随 session 过期而失效；**但谱系是「③透传 + 登录后轮换」而非固定值**：登录响应会下发新 device_password，App 写回 recover 项——relogin3 窗口实际用的是 `1794059018427363453343`（从该 capture 的 login payload 核到）。
- E 全组 SecItem dump（安全版：attrs + 敏感 svce 定向 data，无 Interceptor，crash=false）：genp 14 / key 1 / inet 0 / cert 0；**15 条 attr 全部 agrp=6E5E8VY4L7.app.share**（无其它 access group 存活项）：uuid（com.xywareinfo.uuid…）、appsflyer、recover（621B）、tiny.info、growthInfo×6（device_id/ip/gid/user_id/idfa/idfv）、kysvc.tk×3（tk_k 36B/tk 96B/ssk 44B）、cur.xyoneidentity、key 1（pdmn=ak）。E 时点（22:07，恢复回放后）recover 项 621B 的 refreshToken=旧值 1790089477632745074681；随后再登录将其更新为新 device_password。产物 `artifacts/secitem_dump_20261107_2207.json` 10,101B sha256=8bc9d79c5bacf0ddf7085e6eac7aea6d8a0f6ecee068515978b5c983f45b03fa。

### 14.8 产物 hash 索引（本节新增）

| 文件 | size (B) | sha256 |
|---|---|---|
| capture/xhs954_gate_recover_20261107_2148.jsonl | 364,344,280 | 1236816aee51f21f98b53c8cfe3a1878eff0850bb4dff133704bff2f273d4706 |
| capture/xhs954_zero_relaunch_20261107_2152.jsonl | 3,150,428 | bd381a71ab718914c603bb0667f925687671a59b152d709f5b601437dbdb6182 |
| capture/xhs954_restore_final_20261107_2156.jsonl | 3,983 | 4487fe57487b4220be4dc19cfc90acf0ab5a4b76ff1410a9c6766b3e8b535030 |
| capture/xhs954_restore_verify_final_20261107_2157.jsonl | 1,863,791 | a790ced56827211919b444821d14d375fc1e8109de0d434e822631d88caf653d |
| artifacts/zero_login_chain_events.jsonl | 268,259 | a5dc97e1e6f49831757f96bccc23acb6fe687605fc805928b8fac6b0c1e7dd72 |
| artifacts/asrnote_zero_login_h2.txt | 7,144 | b220321c3b1fc3433e07793fb7b082834280a6c5b60b0c1081c0dc72f672eac5 |
| artifacts/login_window_2148/login_requests.jsonl | 249,386 | b905ca5bbf6617ec822680ee14fee50f0f6064631ad3352eb7a09a72a7b422cb |
| artifacts/login_window_2148/as_rnote_h2.jsonl | 18,287 | 9d634d1d9c4780b695e23e49488562f446bfc183947b2f45f6679af07d577ba8 |
| artifacts/login_window_2148/summary.json | 19,326 | 15433430b9f9a2db4700b0d0bbbcd99a14705724621f4575842f988ce0d7357e |
| artifacts/relaunch2/as_rnote_h2.jsonl | 43,522 | 7e5f7687082decc5b5cdc83596ee94827a993ce62c160d6f4bdc12933b03fc2a |
| artifacts/relaunch2/asrnote_h2_decoded.txt | 30,021 | 3012c8f8da8ad99242931141e2880e189c0c38f1a5bc07d91f8bb5e5ee2c1e2c |
| artifacts/relaunch2/summary.json | 49,734 | e391a457285e8eb99f3680c76015a798592df704537673a599c96e835a87dca8 |
| artifacts/relaunch2/login_requests.jsonl | 197,298 | 63714ca45e74ff7940237f0612843774c13f929836f5f58d7bc67fc47554dc94 |
| artifacts/restore_final_screen.png | 109,979 | eee7bc7d07ca51aadabe951ba55a8a8b2fdb1196a7fadf5cf6aef069d483bdcd |
| capture/xhs954_relogin3_20261107_2216.jsonl | 370,195,710 | e64ec05db12b7f8e6f45a793d45d4fd97f4e156bb0bb950d55cbe3ed31f7b413 |
| artifacts/relogin3/relogin3_resp_bodies.jsonl | 36,229 | 129d110e6e0ec5f551fc8a0707149a9226432c0aa98ee5c8364dd2fc650b86a7 |
| artifacts/relogin3/relogin3_summary.json | 1,499 | 81ccd142dd88c680fd703e36e0e9866a19db549e9e679ab2f7b79687619ce112 |
| artifacts/relogin3/relogin3_events.jsonl | 269,553 | 4cc18ab6e8f59f95e337099a279e355b363ba20768f03de951421b0c99c844b8 |
| artifacts/secitem_dump_20261107_2207.json | 10,101 | 8bc9d79c5bacf0ddf7085e6eac7aea6d8a0f6ecee068515978b5c983f45b03fa |
| capture/xhs954_secitem_attrs_20261107_2207.jsonl | 20,174 | 1cdc54e7c1e4b83ac83ad9095e8b88e7dbc8de8176cfe9f8582afcee61f34a3a |
| artifacts/relogin3_screen_35s.png | — | 559c2d7738f67c978576554414b929f4c33d3fd1b406fb1dcfd86a3d00a991e8 |
| artifacts/relogin3_final_screen.png | 867,452 | 3985088778f91ec0003a0bb3cfd9b36beba2a3d037c0a11c702fb21d421a4cbf |

其余窗口：`capture/xhs954_fullzero_20261107_2025.jsonl`（1.77MB 首启 gate）、`xhs954_zero2_20261107_2056.jsonl`、`xhs954_h3_consent_20261107_2125.jsonl`、`xhs954_bypassA_20261107_2130.jsonl`、`xhs954_bypassB_20261107_2133.jsonl`、`xhs954_c4_relaunch_20261107_2122.jsonl`、`xhs954_gate_click_20261107_2144.jsonl`、`xhs954_welcome_probe_20261107_2146.jsonl`（均保留未删）。

### 14.9 未解与后续

1. **as.rnote 响应明文（分层口径）**：①首启窗口（2148 gate_recover）h2 `_R` 帧已解出 **822B JSON**：profile 响应 `{"result":0,"success":true,"data":{"u":"00000000915ff26fb83c2850ae5b4fbd4ef4ecc6","v":false}}`、register 响应 `{"result":0,"success":true,"data":{"c":"","d":"","s":"0","k":"0","r":"a16818a7-00bb-49c8-aa90-2ee203f0e11d","t":"-1"}}`（Lead 独立核验，artifacts/verify_gate_recover.txt）；②**第二启（zero_relaunch）与再登录（relogin3）窗口的 as.rnote 响应侧仍是加密 R 流、未解**（CRN respbody 无 as.rnote URL 映射）。下一步：`CRNHTTPProtocolHandlerProxyWithClientThread didLoadData` body 缓冲层解密钩，或 `libquic`/`SSL_read` keylog 离线解。
2. **cfg 响应 config blob**（~10.4KB 加密）仍未解。
3. **隐私门真实写入路径**：pushToNext/acceptAll 均不写 consentItems；H3 直写文件无效；`hasNotAgreedPrivacy` 内部判定输入（PMFilePath agreementRecordFilePath 调用 abort、Swift 状态链）未定位。
4. **h3/QUIC wire 层载荷**仍未解密（旧缺口延续）。
5. **恢复态登录会话过期**：已完成再登录（14.6b）：新 session=1794060768201702972338，message/config、me/authority 全 200；本地恢复容器与 keychain 状态正常（服务端旧 session 被首启登录吊销属实验侧效）。
6. E 项 SecItem 全组 dump 已完成（14.7）：全组仅 `6E5E8VY4L7.app.share`；device_password 宿主=recover 621B refreshToken（透传值）。
7. `message/config` 第二个 13,639B respbody 帧解码后尾部混入二进制（gzip 分段/拼接），首个 13,645B 帧可解出 `code=0`；后续可按 Content-Encoding gzip 分帧重解。
