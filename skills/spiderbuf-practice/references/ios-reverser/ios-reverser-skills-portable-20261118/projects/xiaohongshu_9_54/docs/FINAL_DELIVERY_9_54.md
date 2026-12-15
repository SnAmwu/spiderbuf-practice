# 小红书 9.54（com.xingin.discover / build 9540813）设备注册链 —— 静态 + 动态 最终交付报告

> 生成：2026-11-07 22:25（Asia/Shanghai） · 项目：`projects/xiaohongshu_9_54/`
> 判官：as.rnote.com 五端点请求/响应明文 + 本地签名逐字节复算（s1/sig/nsig/mua） + 设备注册态字段实测
> 口径：本文所有"已确认"均标注证据等级（A=原始捕获/逐字节复算；B=反汇编/静态定位；C=推断）。

## 0. TL;DR

1. **9.54 的设备注册链 = as.rnote.com 上 shield/TITiny SDK v2.2.42 的 5 个端点**（`/api/v1/cfg|register|profile|prb|dvf/.../ios`），**不是账号注册**（账号登录走 edith）。触发与端点子集随状态变化：常规已注册启动 = `cfg → register → profile → prb`（dvf 视 challenge 触发）；**清容器后首启（登录成功）= `profile → register`（无 cfg）**；**已注册设备再登录 = 仅 `profile`**（§11）。register 响应下发新 `gid`；profile 响应下发新 `uniform_id`（= 下一启的 `did` = `mua.u`）。
2. **传输层**：as.rnote 五端点走**系统栈 TCP/TLS h2**（libboringssl 明文可抓，A）；业务 API（homefeed/system_service 等）走 **Cronet 自带传输栈（h3 preferred，Alt-Svc 证据 A）**，libboringssl 不可见，但 **Cronet ObjC 回调层（`CRNHTTPProtocolHandlerProxyWithClientThread` 的 `didReceiveResponse:`/`didLoadData:`）能拿到完整响应状态/头/明文 body（A）** —— 旧项目 9.45 的"QUIC 响应侧缺口"在 9.54 已用 ObjC 层补齐；h3 wire 本身仍未解密（限制，§8）。
3. **签名链**：`x-mini-sig`（hex 第 32:64 位）与 `x-mini-nsig`（hex 第 32:64 位）已用纯公式逐字节复算：主轮 **410/410** 有效样本（4 窗口，10 条 URL 落盘截断不可验）；真零态补测三窗再 **91/91、84/84、88/88** 全中。`mua` 结构、S1–S4 HMAC 站点、ROOT_KEY、`EPOC/NONC/TOKN` 语料全部实值落地；**S4 输出复算 97/97，但它被哪个头消费未闭合**。
4. **抹态—零态—恢复（第一轮，准零态）**：条件预授权下受控实验成功——备份（容器 849.7MB + keychain + prefs）→ 抹 keychain 15 项 + UDS 184 键 → 零态首启（launchtimes=1）抓全 5 端点请求/响应明文 → 恢复 15/15 并验证注册态（hasStoredSsk=YES、SSK 同值）。但该轮只到 keychain/UDS 层，容器内 device_id/sid/user_id 未清，register 仍是旧值（`99985CD0-…`），属"准零态"。
5. **4KB 加密页**（FairPlay 唯一加密页，`0x38000–0x39000`）已在运行态 dump 并独立复验：磁盘页熵 7.95 → 解密页熵 6.3521、1024 条指令 0 非法、16 个函数起点、4 个 ObjC IMP 全解。
6. **真·零态补测（§11，A）**：用户纠偏后，清空 App 数据容器（14,596→0 文件）+ App Group + keychain 组 + UDS，冷启动首启被**隐私同意门**挡住（`XYRootVCLaunchItem +hasNotAgreedPrivacy`=1）；hook 其返回 0 + 勾选协议 + `recoverLogin` 完成真实登录后，as.rnote 触发：**首启（登录后）profile→register（无 cfg）**，生成**全新 device_id `7D36FB45-…`、sid `session.1794059018422744553371`、u `00000000915ff26f…`**；**第二启 cfg（did==u）→register→profile（gid 轮换）→prb**。随后恢复容器/keychain 15/15（hasStoredSsk/SSK 同值），旧 session 因新登录取代被吊销（-100），**第三次清容器 + 再登录**后 message/config、me/authority、acct_group、homefeed 全部回 200，设备回到可用登录态（新 session `1794060768201702972338`）。`device_password` 谱系已闭合：recover keychain 项 `refreshToken` 透传 + 登录后轮换。

---

## 1. 版本 / 设备 / 工件锚点（A）

| 项 | 值 |
|---|---|
| Bundle ID | `com.xingin.discover` |
| CFBundleShortVersionString / Build | **9.54 / 9540813** |
| MinimumOSVersion / DTSDKName | 15.0 / iphoneos27.1 |
| 主二进制 | `ipa/discover.app/discover`，397,177,536 B，thin arm64，UUID `6c42053d5acc3f17bb0ccab9d7b71c92` |
| 主二进制 sha256 | `D50F4FE6AC6D4F5B26E4BC686CFAD124799D8FF3E22BB75E9424528083CF1F89` |
| 加密范围 | `LC_ENCRYPTION_INFO_64` cryptoff=`0x38000`，cryptsize=`0x1000`，cryptid=1（仅 1 页） |
| 磁盘解密页 sha256 / 熵 | `639387dc3dea0471521992c4ad3830f075d9367cb57b9e7847561e3aeb87ac77` / 7.95 |
| 运行态解密页 sha256 / 熵 | `c850ab9566f57ddf9442fce0211e2b0709a0e219d794d2e514b4aa8f9ba3cd3c` / 6.3521 |
| mach_header 64B sha256 | `059f6e91a312f4c9eec06e91664eeb9ddd89d4bb7dff440dbc50f0d054f45deb` |
| 设备 | iPhone 7 Plus（iPhone9,4）/ iOS 15.8.8 19H422 / palera1n rootless /var/jb |
| 设备 UDID | `RETIRED_DEVICE_UDID` |
| 注入入口 | 魔改 coreservd `-l 127.0.0.1:27045`（frida 2.0），宿主项目 `.venv` Frida 17.15.3 |
| 项目根 | `projects/xiaohongshu_9_54/`（`xiaohongshu_9_54` 由 `CFBundleShortVersionString` 9.54 得出） |

---

## 2. 交付索引

### 2.1 文档（全部在 `docs/`）

| 文档 | 大小 / 行 | sha256 | 内容 |
|---|---|---|---|
| `FINAL_DELIVERY_9_54.md` | 本文件 | — | 总报告（整合三线 + 真零态补测） |
| `STATIC_ENTRY_9_54.md` | 49,037 B | `475b37e744399dca3b8ab9e7664485bd4cdcb074d283b7f00746dce79eb55b13` | 静态总入口、注册/风控/签名地图、9.45 diff、未解 |
| `ANCHORS_FOR_DYNAMIC.md` | 35,690 B | `e036fe22ee2fe4d8b50e6b26620f6e9b57aa342e9ebd3f566f56c25b6cecc940` | 给动态侧的全部 A/B/C 类锚点（地址/类/方法） |
| `ENDPOINT_MAP_9_54.md` | 22,074 B | `cc88765eb772dc045f202ef6eb94cdbaa995e3917e2956988aeb5c9967d8641a` | 端点→ObjC owner 归属（99 main endpoints + regbase） |
| `TITINY_FLOW_9_54.md` | 19,531 B | `c82e6702bc0883305ea6125815e21a90ce85217a3014d197a7183c7eaf99a974` | TITiny/JFTD C++ 注册链控制流（dispatcher/状态机） |
| `CRONET_HOOK_CANDIDATES_9_54.md` | 19,098 B | `56650cf009cf0a46c498c91849cc4a7140c026cba4a09a89253437a6664de37d` | Cronet/QUIC ObjC+C++ hook 候选、h3 定性证据 |
| `SIG_WHITEBOX_9_54.md` | 81,141 B / 552 行 | `f555761395e8e8dd1f83ee4bfe24203cf1e89aa17f5f58e31a63a4a71ea5354e` | 签名/白盒/谱系主文档（§3.7 dispatcher DOM 化、S1–S5 站点、D 清单） |
| `LINEAGE_9_54.md` | 37,359 B / 177 行 | `7405f90f14a4d78ca0d83c5c6855e1a96994b6804b147a38c98107f74ae98b48` | 字段级谱系表（来源/算法/生命周期/验证） |
| `DYNAMIC_CHAIN_9_54.md` | 63,195 B / 504 行 | `a889499d3e60088fa7259d08823557d9ed596a53e9c421057a31840c62226987` | 动态方法、19+ 窗口、时序链、字段实值、真零态 §14、未解 |
| `DIFF_945_954_9_54.md` | 10,675 B | `48cb3006d1e84f154acfd2c42f3a14239426099d98540fedb9d144749560aae0` | 9.45.2 → 9.54 量化差异 |
| `VERIFY_SIG_NSIG_9_54.md` | 5,520 B | `7edf571ea44a56078338fff7e36baae4df0e0405910fc334b0fd75106c49d21e` | 独立复算方法与结果（203/203 + 本报告 410/410 口径） |
| `ARTIFACT_MANIFEST_9_54.md` | 见文件 | — | 全关键工件 size + sha256 清单（本报告末次生成） |

### 2.2 代码 / 脚本

- `hooks/`（89 个 Frida 脚本）：`xhs954_fullnet.js`（9 层网络 hook 主脚本）、`xhs954_zero_capture.js`/`xhs954_zero_extra.js`（零态合并版，含 D16/D1/SSK/SecItem）、`xhs954_probe5_capture.js`、`xhs954_verify_capture.js`、`xhs954_state_wipe.js`（受控抹态）、`xhs954_restore.js`（15 项回放）、`xhs954_gate_bypass.js`（hasNotAgreedPrivacy 绕过）、`xhs954_login_click_capture.js`（recoverLogin 登录驱动）。
- `scripts/static_entry/`（48 个）：`macholib954.py`、`crypt_page.py`、`titiny_flow.py`、`endpoint_owner.py`、`verify_sig_nsig_954.py`、`diff_945_954.py` 等。
- `scripts/sig/`（50+ 个）：`objc.py`/`xref.py`/`dumpstr.py`/`imports.py`/`callmap.py`/`pag_disasm.py`/`t_nsig.py`/`t_s4.py`/`t_lane_matrix.py`/`verify_sig954.py` 等。
- `scripts/dyn/`（18 个）：`xhs954_parse.py`、`xhs954_zero_extract.py`、`xhs954_h2_extract.py`、`xhs954_export_asrnote.py`、`xhs954_gen_restore.py`、`xhs954_extract_page.py` 等。
- `scripts/lead/`（本轮独立核验）：`verify_capture.py`（sig/nsig 复算 + as.rnote body 抽取 + h2 帧解析）、`find_events.py`、`list_sign_urls.py`、`scan_login_urls.py`。

### 2.3 原始证据

`capture/` **87 个 JSONL**（窗口总表 §4.2、§11.6；全部 hash 见 `ARTIFACT_MANIFEST_9_54.md`），`artifacts/` 下为转储/解析/截图/备份。

---

## 3. 静态分析结论

### 3.1 二进制与加密面（A）

- 397MB 主二进制里**只有 1 页 4KB 被 FairPlay 加密**（`0x38000–0x39000`），其余可直接静态分析 → 9.45 的"砸壳"在本版本基本退化为"1 页内存 dump + 全量静态"。
- 该页含 4 个 ObjC 方法 IMP（`AppDelegate -init 0x10003891c`、`XYAppDelegateURLRouteHandler -initWithContext: 0x100038990`、`XYSessionManager -user 0x100038d48`、`-exp_user: 0x100038e8c`），运行态 dump 后 1024 条指令、16 函数起点全部解析（§4.7）。
- 段表（preferred base `0x100000000`）：`__TEXT 0/0x112d0000`、`__DATA_CONST 0x112d0000/0x112d0000`、`__DATA 0x11f38000/0x11f38000`、`__RODATA 0x11556c000/0x14df0000`、`__LINKEDIT 0x11752c000/0x16db0000`。
- 静态产物：ObjC **38,764 类 / 564,968 方法 / 434,801 selector**、Swift 反射串 159,213 条（`headers/`）。

### 3.2 设备注册入口（B）

- **as.rnote.com 五端点没有 ObjC 类**：全部位于 TITiny/JFTD C++ 层，host/path 在 CFString 常量结构体（**结构体起点**：`https://as. 0x111b94240`、`dvf/gch 0x111b94400`、`register 0x111b944e0`、`cfg 0x111b94560`、`profile 0x111b94580`、`prb 0x111b94ce0`、`xy_sc_sh… 0x111bb7940`；cstr 字段 = 结构体 + 0x10）。
- 单一 dispatcher **`0x10359e310`** 覆盖 8 个 TITiny 端点，参数形状：`x1`=URL CFString、`w3`=method（1=GET / 2=POST）、`x2`=body、`x4`=verifyRequestHeader、`d0`=timeout、`x5`=completion block；8 个 `bl` 调用点：`dvf/gch 0x10359c828`、`dvf/vas 0x10359f73c`、`dvf/vat 0x10359fd6c`、`dvf/vac 0x1035b198c`、`register 0x1035b1f0c`、`cfg 0x1035b298c`、`profile 0x1035b3894`、`prb 0x1035cc27c`。
- 业务函数：`register 0x1035b1d80`、`cfg 0x1035b2638`、`profile 0x1035b3704`、`prb 0x1035cc100`；body ctx builder `0x10359cc74`、头结构 `0x1035b1fd4`、序列化 `0x1032708d4`；`register/profile` 先读 `verifyRequestHeader`。
- 响应状态机 **`0x10359e820`**（B）：200 → JSON；**402/405/406/407 → `triggerChallenge:source:isSync:groupKey:handler:`** → 402→`dvf/vas 0x10359f2d0`、405→`dvf/vat 0x10359f928`、406→GID `0x10359ff58`、407→Profile `0x1035a3b8c`。这是 9.54 新增的"设备级 challenge"通道（9.45 只有 register/profile 两段）。
- 9.54 新增 dvf 族：`/api/v1/dvf/{gch,vas,vat,vac}/ios`——`gch` 走设备证据上报（x297/x106/x/r 等 json 键），`vas/vat/vac` 是 challenge 应答。
- app id 表 `0x1113d4430`：`ECFAAF02 / 2263C712 / 55D73002 / 3E9571E3 / F98AF402 / GANU7T2 / 4BFEF600 / 4488626C`；服务端状态码 402/405/406/407。

### 3.3 风控 / 设备指纹面（B）

- **TITiny/JFTD 自检**：每窗口扫描 `127.0.0.1:{22,4444,6000,6100,8100,10080,10081,18500,18924,27042}` 各 3 次（**不探 27045**，本机魔改入口未被枚举）；相关类 `[JFTD]` 扫描器族、`TIDylibCheck`、`TITiny +startPollingTask/+startTimer` 周期自检。**hook 禁忌区 `0x103595b70–0x1035d7e34`**（TIDylibCheck/TIDeviceMonitor）。
- **TI env v2**（9.54 大扩）：新增 `isoCountryCode/carrierName/mobileCountryCode/simCardCount/urlSchemePlist/TIAccessoriesV2/TI_wifi_cache/tz`、无障碍、一致性、`localeSig`、传感器校准 `sensor{...}`、容量池 `1T/512G/256G/128G`、`general.log`；旧 97 字段键名动态 `@"x%ld"`。dvf 静态字面量 x106/x107/x109/x110/x111/x297、Lua 区 x300/x321/x322/x331–x336。
- **内嵌 Lua 5.4 证据引擎**：`__ti_collect__/__ti_evidence__/TILuaEvidenceV1`，字段 x300/x321/x322/x331–x336 由它产生（脚本体未提取，未解 #9）。
- **App Attest**：`DCAppAttestService` + `attestKey:clientDataHash:completionHandler:` / `generateAssertion:...` 全链存在，`tiny_app_attest_key_id`/`tiny_public_key_JF`/`verifyRequestHeader` 串在包内；但**运行期未观察到 attest 调用**（D20 securityEncrypt 0 次、attest hook 0 次），服务端是否强制未验证。
- **did**：`XYOneIDManager`（MMKV + Keychain `com.xywareinfo.cur.xyoneidentity` cur/last 双写），来源枚举 `LOCAL_GEN / update interface / LONG_LINK_SDK`；开关 `ios_oneid_did_enable`/`is_turn_on_did`/`ios_growth_refine_update_did_switch`。
- **反注入/反调试**：9.54 未新增 ptrace/sysctl 反调试分支（与 9.45 同），但 JFTD 端口扫描 + KSCrash 常驻；本任务全部 attach 成功，唯一崩溃均为我方 hook 缺陷（§4.6、§11）。

### 3.4 9.45.2 → 9.54 差异（B，`DIFF_945_954_9_54.md`）

| 维度 | 9.45.2 | 9.54 |
|---|---|---|
| 主二进制 | 391,110,432 B | 397,177,536 B |
| SDK | iphoneos26.0 | iphoneos27.1 |
| Frameworks | 6 | 9（+TencentCloudHuiyanSDKFace/XYMediaFfmpeg/XYUniCore） |
| PlugIns | 6 | 5（-TodayExtension） |
| URL 数 | 1,245 | 1,381（+314/-450） |
| host | — | +60/-32（rnote.com 并列、google/facebook OAuth 新增；xhslink/kyc tencentcloudapi 删除） |
| 注册端点 | device/regist 为主 | **as.rnote.com cfg/register/profile/prb + 新 dvf 族** |
| 签名 | x-mini sig/nsig 旧版 | 同 5 头，mua 增 `o` 字段；`ROOT_KEY`/PEER_PUB 未换代 |
| 安全串（9.54-only） | — | `xy_sc_sh_sid_ssk_v3`、`com.xingin.shield.account-ssk`、`account-ssk.pending`、`TILuaEvidenceV1`、`x-mini-sig` |
| passkey / attest 串 | 13 / 6 | 43 / 10 |
| XYOneIDManager | 1 | 5（did 逻辑扩展） |
| 类族 | XYSS 15 | XYSS 18（+XYSSSidSskPair/XYSSStorageProvider/XYSSTimeOffsetProvider） |
| Cronet ObjC 壳 | 有 CronetNetworkDelegator | 该壳类不存在，改由 CRN protocol handler 承接 |
| 风控骨架 | — | 盾/风控/注册骨架未改版；TIDAacCm/TIProfileOverseaSwitchV2 消失 |

---

## 4. 动态分析结论（魔改 Frida，27045）

### 4.1 方法：9 层 hook（`hooks/xhs954_fullnet.js`）

L0 线程名 → L1 `getaddrinfo` → L2 `socket/connect/sendto/recvfrom` + L2.5 `nw_connection_create/start` → L3 libboringssl `SSL_write`(onEnter)/`SSL_read`(onLeave) 明文 → L4 Cronet 三委派 + `CRNHTTPProtocolHandlerProxyWithClientThread` 的 `didReceiveResponse:`/`didLoadData:`/`didFailWithNSErrorCode:netErrorCode:quicErrorCode:isQuicBroken:` + `TITiny +signWithMethod:url:payload:`/`+getGid`/`+securityEncrypt:` + `CCCrypt`。事件 tag：`req/reqhdr/resp/respbody/respend/ssl/gid/sign/conn/udp/dns/nw/ccrypt`，零态扩展 `d16_hmac/ks_item/uds_kv/z_*`。

### 4.2 窗口总表（主要 20 个）

| capture | 场景 | size | 关键事件 |
|---|---|---|---|
| `xhs954_attach_20261107_185233.jsonl` | 晚 attach 只读 | 499,150 B | 9 hook 生效、idle 无注册请求 |
| `xhs954_spawn_20261107_190018.jsonl` | 注册态冷启动 | 4,828,522 B | 5,568 events、as.rnote 4 端点、业务响应 |
| `xhs954_spawn_regbase_20261107.jsonl` | 抹态前基线 | 2,300,871 B | 24 req、as.rnote 4 sign |
| `xhs954_zero_20261107_1922.jsonl` | 准零态首启 | 6,251,509 B | 5,568 events、D16 五站点 525、SSK 1 |
| `xhs954_second_plain_20261107.jsonl` | 准零态第二启 | 2,535,138 B | cfg did==u、gid 轮换 |
| `xhs954_probe5_20261107.jsonl` | 抹态后只读探针 | 9,952,150 B | as.rnote h2 SNI 36、四请求/响应全明文 |
| `xhs954_probe6_20261107.jsonl` | 修正探针（D22 修复） | 6,334,125 B | 5 站点×97、S4 全量 |
| `xhs954_restored_verify_20261107.jsonl` | 恢复态验证 | 2,216,874 B | hasStoredSsk=YES、SSK 同值 |
| `xhs954_gate_recover_20261107_2148.jsonl` | **真零态首启（登录后）** | 364,344,280 B | profile→register、新 device_id/sid/u、五头 |
| `xhs954_zero_relaunch_20261107_2152.jsonl` | **真零态第二启** | 3,150,428 B | cfg(did==u)→register→profile(gid 轮换)→prb |
| `xhs954_restore_final_20261107_2156.jsonl` | 容器/keychain 恢复回放 | 3,983 B | added=15 / failed=0 |
| `xhs954_restore_verify_final_20261107_2157.jsonl` | 恢复后启动 | 1,863,791 B | hasStoredSsk=YES；旧 session -100 |
| `xhs954_relogin3_20261107_2216.jsonl` | **第三次清容器 + 再登录** | 370,195,710 B | 21,476 events、登录 200、as.rnote 仅 profile |
| `xhs954_secitem_attrs_20261107_2207.jsonl` | SecItem 全组属性 dump | 20,174 B | 唯一 agrp=6E5E8VY4L7.app.share |

其余窗口（fullzero、gate_*、login_*、bypass*、consent*、c_accept、c4_relaunch 等）见 `ARTIFACT_MANIFEST_9_54.md`。

### 4.3 注册态冷启动时序链（A）

`as.rnote.com`：cfg → register → profile → prb →（必要时）dvf。
Cronet 业务链：`/api/sns/v1/system_service/device_params_info` ×7 → `/system_service/config?launchtimes=N` → `/system_service/launch?build=9540813` → `/system_service/update_device` → `/api/sns/v1/system/switch_config?api_level=15.8.8` → `/system/cold_start_config` → `/system/migration_config` → `/system_service/flag_exp` → `/sns/celestial/connect/config?device_id=…` → `/api/sns/v1/user/me/authority` → `/sns/v6/message/detect?sid=…` → homefeed 等业务。

### 4.4 as.rnote 五端点（A）

| 端点 | 方法 | 请求要点 | 响应要点 |
|---|---|---|---|
| `/api/v1/cfg/ios` | POST | `{"appid":"ECFAAF02","channel":"","ext":"1","kernel_os_version":"19H422","magic":<int>,"os":"ios","sdk_version":"2.2.42"}`（注册态额外带 `did`/`g`） | `{"result":0,"success":true,"data":"<≈10.4KB base64 加密 blob>"}` |
| `/api/v1/register/ios` | POST | `{"a","d":"<≈900B base64>","e":{"device_id","sid"},g,k,p:"i",s,u,v:"2.2.42",vd}` | `{"result":0,"success":true,"data":{"g":"<新 gid>","v":false}}` |
| `/api/v1/profile/ios` | POST | 同族；`d` 更大（5–7KB） | `{"data":{"u":"<新 uniform_id>","v":false}}` |
| `/api/v1/prb/ios` | POST | 608B/536B；`d`=32B 随机或 92B TLV | `{"c":"","d":"","s":"0","k":"0","r":"<uuid>","t":"-1"}` |
| `/api/v1/dvf/{gch,vas,vat,vac}/ios` | POST | challenge 应答（x297/x106/x107/x109/x110/x111/r） | 见状态机 402/405/406/407 |

**签名头（每请求 5 个）**：`x-mini-sig`(64hex)、`x-mini-nsig`(64hex)、`x-mini-gid`(56hex)、`x-mini-s1`(base64 62B)、`x-mini-mua`(base64 JWT 两段)。mua payload 键：`a=ECFAAF02,c=计数器,i=2,k=32hex,m=ms,n=32hex,o=…,p=i,s=32hex,u=…,v=2.2.42`。

### 4.5 传输层结论（A）

- as.rnote 五端点：**系统栈 TCP/TLS h2**，libboringssl `SSL_write`/`SSL_read` 明文可得（SNI `as.rnote.com`），h2 HEADERS 未解但 DATA 帧 body 全明文。
- 业务 API：**Cronet（h3 preferred）**，libboringssl 完全不可见；响应明文从 `CRNHTTPProtocolHandlerProxyWithClientThread` 的 `didReceiveResponse:`/`didLoadData:` 取（status/headers/body 全，gzip 自动解压）；h3 wire 未解密（限制）。
- Alt-Svc `h3/h3-29/quic` 全量证据；Cronet QUIC 开关：`XYCronet +turnQuicEnabled: 0x1012f02f4`、`+setQuicConf: 0x1012eff5c`、`+addQuicHint:port:altPort: 0x1012f0014`、`+isHostQuicBroken 0x1012f03bc`、`+setH2SSLResumeEnabled: 0x1012efab0`、`+setTLSEarlyDataEnabled: 0x1012efa80`；h3 失败首现场 `-didFailWithNSErrorCode:netErrorCode:quicErrorCode:isQuicBroken: 0x1018814b8`。

### 4.6 受控抹态 / 恢复（A）

- 备份（第一轮）：容器 tar 849,715,200 B（sha `fcae6c54…05f2`）、keychain-2.db 4,165,632 B、wal/shm、prefs、identity；恢复回放 15/15，`hasStoredSsk=YES`、`storedSsk=u/VDHl5MBM2+YT6+WYYkFZhpI5L/Q0n78FXecZ5zzsY=` 同值。
- 第一轮抹态只清 keychain 组（15 项）+ UDS（184 键）+ cookies/HTTPStorages/WebKit；容器内 device_id/sid/user_id 未清 → 准零态。
- 第二轮（真零态）：新备份 `artifacts/backup_20261107_2025/`（container_full 837,386,240 B sha `869D7626…2733`、identity、prefs、group、kc.db 三件、keychain_items_dump.json 15,816 B、MANIFEST）；抹态：keychain 15 项 ks_left=0、容器 14,596→0 文件、App Group 4→1（metadata）、系统缓存无 xingin；UDS/cookies 清理在空容器下 abort（预期）。
- 崩溃与修复：第二启 spawn 后 SIGABRT（`__abort ← __stack_chk_fail`，发现于 main-thread；初版 `handle_setToken` hook 挂在 `+currentToken` 偏移 +4B 中段破坏 getter）→ 改为运行时解析真实 IMP 后不再崩；后续唯一崩溃为 restore 首跑 Frida.version ReferenceError 与一次 KSCrash 栈破坏（均复现归因我方脚本，非 App 检测）。

### 4.7 4KB 加密页（A）

运行态 `Memory.readByteArray(base+0x38000, 4096)`（base=`0x104f3c000`, slide=`0x4f3c000`, prot=r-x），落 `artifacts/xhs954_decrypted_page_0x38000.bin`（sha `c850ab95…cd3c`, entropy 6.3521, 1024 指令/0 非法/16 函数），磁盘同偏移 sha `639387dc…ac77`、entropy 7.95 → fairplayd 运行时解密已证。4 IMP 语义：`AppDelegate -init` 存 URL handler ivar；`-initWithContext:` weak 存 context + `ios_url_dp_appear_opt` + 5 个通知监听；`XYSessionManager -user` 用户缓存 ivar 0xe8 + `ios_growth_info_call_api` 控制 GrowthInfoUploader；`-exp_user:` nil→FetchingGuestAccount、否则 readUserFromFile/isKindOfClass/`isSessionValid` 假时 `ios_user_lock_fix`→后台刷 user/me。

---

## 5. 签名链（A/B）

### 5.1 五个头

| 头 | 结构 | 生成方 |
|---|---|---|
| `x-mini-sig` | 64 hex；**hex[32:64] = sha256(P1)[32:64]**；hex[0:32] = 16B lane 混合（旧 GF 白盒，未闭合） | TITiny `+signWithMethod:url:payload:` → 核心 `0x1035b9f8c`；hex 编码器 `0x10358f024` |
| `x-mini-nsig` | 64 hex；**hex[32:64] = HMAC(nk,P2).hex()[32:64]**；hex[0:32] = 16B lane（0/410） | 同上，S1–S3 + P2 |
| `x-mini-gid` | 56 hex，= `TITiny +getGid` / keychain `ti.store.gid` | register 响应 gid / 本地存储 |
| `x-mini-s1` | base64 84 字符 → raw 62B：`LE_u16(ctr*256?)`… 实测 `00 XX 00 00 00 01` + 56B pay56（ctr 每请求 +1） | sign core 外补丁（候选 s1/vd 包装层，D13b 未做） |
| `x-mini-mua` | b64(JSON) + "." + b64(416B blob)；JSON 键 a/c/i/k/m/n/o/p/s/u/v | mua init `0x1035caa90`（k=arc4random 32B X25519 私钥、s=arc4random 16B、u=uniform_id）；第二段由 sign core 组装 |

### 5.2 sig 公式（A，410/410 + 263/263）

```
P1 = METHOD + "\n" + path + "\n" + raw_query + "\n" + sha256(body).hexdigest() + "\n" + mua_full
sig[32:64] == sha256(P1).hexdigest()[32:64]
```

- `mua_full` 必须是**原始 x-mini-mua 头值**（两段 b64），任何解码/取一段都 0 命中。
- `raw_query` 必须原始百分号编码（unquote 后 6/106 失配 → D15 关闭）。

### 5.3 nsig 公式（A，410/410 + 263/263）

```
day = mua.m // 86400000
ek  = HMAC_SHA256(ROOT_KEY, "EPOC" + LE32(day))          # ROOT_KEY = 029e212a…a48c60f（hex 字节）
nk  = HMAC_SHA256(ek, "NONC" + nonce_ascii)              # nonce = mua.n 的 ASCII hex
P2  = P1 + "\n" + mua.m + "\n" + nonce_ascii + "\n" + "S2"
nsig[32:64] == HMAC_SHA256(nk, P2).hexdigest()[32:64]
```

### 5.4 HMAC 站点（B，`0x1035ca544` 标准 HMAC-SHA256：x0=key[32], x1=msg, x2=len, x3=out）

| 站点 | 地址（LR） | key | msg | 输出 |
|---|---|---|---|---|
| S1 | `0x1035ba2a8` | `sp+0x2578`（ROOT_KEY） | `"EPOC"+LE32(day)` | **ek** |
| S2 | `0x1035ba3a4` | ek | `"NONC"+nonce` | **nk** |
| S3 | `0x1035ba498` | ek | `"TOKN"+nonce` | **tk** |
| S4 | `0x1035baae0` | tk | P1 规范化原像（523–630B，随窗口） | 32B out（复算 97/97，**消费头未闭合**） |
| S5 | `0x1035bbbf4` | `aa1954c9…`（probe6） | `METHOD.path.query.` + sha256 + mua（1086–2857B） | out 未捕获（D22b） |

### 5.5 shield v4 / SSK 链（A API + B 时序）

- 类族：`XYSSHandle`(+`reqAuthorityWithHeaders:request:bodyData:` `0x10006eacc` 产 Xy-Ter-Str、`+setup:build:key:`、`+setToken:`、`+setSsk:`、`+currentToken`)、`XYSSHandleWrapper`、`XYSSAccountSskClient`(+`createRequestWithError: 0x101b2221c`、`+acceptResponseAndStoreWithClientPublicKeyBase64:encryptedSskBase64:completion: 0x101b22598`、sid 变体 `0x101b226a4`)、`XYSSX25519KeyExchange`(+`sharedSecretWithServer:error: 0x101b2370c`、`+decryptSskWithPrivateKey:encryptedSsk:error: 0x101b237bc`)、`XYSSSidSskPair`、`XYSSStorageProvider`、`XYSSTimeOffsetProvider`。
- keychain：`com.xinying.kysvc.tk`（xy_sc_sh_tk 96B token / xy_sc_sh_tk_k 36B / xy_sc_sh_ssk 44B）、`com.xingin.shield.x25519[.pending]`、`xy_sc_sh_sid_ssk_v3`。
- 运行时状态（注册态）：`hasStoredSsk=YES`、`storedSsk=u/VDHl5MBM2+YT6+WYYkFZhpI5L/Q0n78FXecZ5zzsY=`（32B）、`storedSidSskPair=null`、`currentToken` 96B、`getGid`=56hex。

### 5.6 d / vd / cfg blob / Xy-Ter-Str（分层）

- `d`（register/profile）：旧模型 `AES-128-CBC(PKCS7(zlib(env)))` 成立（16 倍数、熵 7.6/7.96；register d=512–592B、profile d=5,248B/7,147B；真零态 profile d=6,977B）；加密实现点 `+securityEncrypt: → 0x1035ca904` 是 Swift witness 派发（`br x8`，静态不可得实现体）→ 只能动态 oracle（D20 未触发）。
- `prb d`=32B 随机（probe5 92B TLV 为 dvf；两处归属已校正），`dvf d`=92B TLV 内嵌 `mua.k`。
- `vd`：base64；`vd.ctr + 1 == s1.ctr` 全样本成立（register 36/37、profile 54/55、prb 104/105）；s1.ctr 每请求 +1。
- `cfg` 响应 `data`≈10.4KB 高熵 blob（无 zlib/gzip 头，未解 #15）。
- `Xy-Ter-Str`：`+reqAuthorityWithHeaders:request:bodyData:` 产出，9.54 复算未做（未解 #5）。

### 5.7 离线能力边界（重要）

- 已闭合并可离线复算：`x-mini-sig`、`x-mini-nsig` 的**后 32 hex**，`mua` 结构（除第二段 cipher 由 sign core 组装外全部字段），`s1` 外壳、`vd/s1` 计数器规则。
- 未闭合：`sig/nsig` 前 16B lane（旧 GF 白盒 0/410）、`s1` 生产点（D13b）、`d` 加密实现（D20）、96B token 铸发上游。→ **不能宣称"完全离线生成整套 x-mini-* 头"**，只能宣称"后 32 hex + 头结构 + 计数器关系已逐字节复算"。

---

## 6. 字段谱系表（A/B/C）

| 字段 | 来源 | 生成算法 | 生命周期与绑定 | 单变量/证据 |
|---|---|---|---|---|
| `did` | 服务端下发（profile→本地缓存） | 首启无 did；profile 响应下发 `u`；下启 `did=u` | 设备绑定，profile 轮换 | 三窗口 did==uniform_id==mua.u（A） |
| `uniform_id`（u） | profile 响应 | 32hex（`00000000…`） | 设备/安装级 | 首启下发 → 第二启 cfg did（A） |
| `gid` | register 响应 / keychain `ti.store.gid` | 56hex | 每启动轮换 | cfg/register 用旧 gid，响应下发新 gid（A） |
| `device_id`（e.device_id） | 本地 UUID（容器缓存/本地生成） | UUIDv4 | 设备+安装级；清容器后重新生成 | 99985CD0→7D36FB45→A4A86D77（A） |
| `sid`（e.sid） | 本地 `session.<ms><ns>` | 时间戳派生 | 每次清容器/再登录新建 | session.1790089…→1794059018…→1794060768…（A） |
| `mua.k` | 本地随机 | arc4random 32B（X25519 私钥） | per-launch 恒定 | 多窗口实值（A） |
| `mua.s` / `mua.n` | 本地随机 | arc4random 16B / 32hex | per-launch（s）每请求（n） | S2/S3 输入实值（A） |
| `mua.m` | 本地时间 | chrono::now ms | 每请求 | nsig day 输入（A） |
| `mua.c` | 本地计数 | 每请求 +1 | 请求级 | 窗口内 7/71/105/202（A） |
| `mua.u` | profile 下发的 uniform_id | 透传 | 首启 login 后 | zero 无 u → 第二启有（A） |
| `x-mini-*` 五头 | 本地生成 | §5 公式 | 每请求 | 673 样本全中（A） |
| `x-s`/`Xy-Ter-Str` | 本地生成（XYSSHandle） | `+reqAuthorityWithHeaders:request:bodyData:` | 每请求 | 未复算（未解 #5） |
| `d` | 本地生成 | AES-128-CBC(zlib(env)) 候选 | 每请求 | 密文结构 A；实现点未闭合 |
| `vd` | 本地生成 | 计数器 + 加密体 | 每请求，vd.ctr+1=s1.ctr | 全样本 A |
| `device_password` | **透传**（keychain recover item `refreshToken`） | — | 登录后轮换（响应下发新值写回） | E 闭合（A） |
| `ssk`（32B） | 服务端 X25519 握手下发 | `decryptSskWithPrivateKey` AES-GCM | 持久 keychain | storedSsk 同值（A） |
| `sid_ssk` | 新 SSK v3 链 | XYSSSidSskPair | null（legacy 模式） | A |
| `token`（96B） | SSK bootstrap / 服务端 | XYSSHandle | 持久 keychain | 抹态后重建（A） |

---

## 7. 风控 / 服务端语义（B）

- 设备级 challenge：402→dvf/vas、405→dvf/vat、406→GID、407→Profile；9.54 新增 dvf 族即该通道的落地。
- Attest：类/串全在，但**运行期零调用**（D20 0 次、attest hook 0 次），是否为服务端强制未验证；不把"有类"当"已过"。
- 风控面静态齐全：TI env v2、无障碍/时区/SIM/传感器校准、Lua 证据引擎、端口扫描、KSCrash。
- 本次实验 150–300s 窗口内未观察到 captcha/403 类拦截；未做签名错误与 403 的因果实验（限制）。

---

## 8. 未解清单（15 项，终稿口径）与下一步实验

> 第 1–13 项为 20:20 版口径；第 14–15 项来自 §11 真·零态补测。

| # | 未解 | 现状 | 下一步 |
|---|---|---|---|
| 1 | `sig/nsig` 前 16B lane | 旧 GF 白盒 0/410、12 类候选 0 命中；`binary_analysis/lane_matrix_9_54.md` | D23（sign core 出口/0x10358f024 入参 32B lane） |
| 2 | `s1` 生产点 / pay56 XVM | sign core 内 base64 `0x10358f0d4` 0 直接调用；候选包装层或间接派发 | D13b（hook 0x103591bc0 返回点 + 0x10358f0d4 入口） |
| 3 | `d` 的 AES 实现点 | `+securityEncrypt: → 0x1035ca904` Swift witness `br`，静态不可得 | D20（hook 0x103591eb8 明文/密文对） |
| 4 | 96B token 铸发上游 | 写路径在 shield 内部（+setToken Swift `0x10d779acc`、legacy `0x101b1e61c`），上游喂入未定 | 组合 hook XYSSHandle + SSK bootstrap |
| 5 | `Xy-Ter-Str` 9.54 复算 | 生产者已知，算法未复算 | hook `0x10006eacc` 入参/出参 |
| 6 | env97 / TI31 键集 | 键名动态 `@"x%ld"`，Lua 字段映射未全解 | 动态 dump dvf body + Lua 脚本提取 |
| 7 | 内嵌 Lua 证据脚本 | 存在但未提取 | 容器/内存搜 Lua 字节码 |
| 8 | `lng` 新帧 | 未分析 | 对比 9.45 lng 样本 |
| 9 | `launch_id` | 未定位 | 抓包 diff |
| 10 | prb d 32B / dvf TLV 48B 段语义 | 结构已知（内嵌 mua.k/随机），语义未定 | 服务端回显实验 |
| 11 | `cfg` 响应 data 10.4KB blob | 高熵、无压缩头 | 动态 hook 解密消费点 |
| 12 | `0x114726170` 运行时键名 | __DATA 可写 128B 高熵块、nlohmann json 使用 | D25b 在 0x1035b22d4 读 32B |
| 13 | S4 消费点 / S5 语义 | S4 97/97 但不匹配任何头；S5 out 未捕获 | D22（S4）、D22b（S5）|
| 14 | ~~device_password 存储位置~~ **已闭合（A）** | keychain 唯一 group `6E5E8VY4L7.app.share`；宿主 `svce=com.XYAuthFlowKit.recover.keychain.servicename`（621B NSKeyedArchiver）`refreshToken`；登录后轮换 | — |
| 15 | 第二启/relogin3 的 as.rnote 响应加密 R 流 | 首启窗口 h2 `_R` 帧已解 822B JSON；第二启/再登录响应为加密 R 流 | 修 CRN `didLoadData` 前解密点 / libquic keylog |

---

## 9. 复现

1. 设备：iPhone 7 Plus（iOS 15.8.8 palera1n），确认 `coreservd -l 127.0.0.1:27045` 运行；宿主项目 `.venv`（Frida 17.15.3）。
2. 静态：`python scripts/static_entry/macholib954.py`、`crypt_page.py`、`endpoint_owner.py`；签名复算 `python scripts/static_entry/verify_sig_nsig_954.py`（对 capture 内 `[sign]` 事件逐条复算）。
3. 动态：`frida -H 127.0.0.1:27045 -f com.xingin.discover -l hooks/xhs954_fullnet.js`（App 必须前台；启动后 hold ≥150s）。
4. 独立核验：`python scripts/lead/verify_capture.py <capture.jsonl>`（sig/nsig 复算 + as.rnote body 抽取 + h2 帧解析）。
5. 真零态复现：按 §11.1 备份 → 清容器/keychain/group → spawn `xhs954_zero_*` → hook `hasNotAgreedPrivacy`→0 + 勾选 → `recoverLogin` → 抓 as.rnote；结束后按 §11.6b 恢复。

---

## 10. 边界声明

- **版本锚点**：App 9.54 / build 9540813；主二进制 sha256 `D50F4FE6…CF1F89`；页面/头文件 hash 见 §1。
- **工作条件**：单设备单账号；App 前台注入；同请求同字节 ≤3 次；未做线上重放验证与批量实验。
- **失效表现**：App 升级后地址/偏移全部可能变化（本报告地址仅对 9.54 有效）；服务端 challenge 策略变化会导致 dvf 触发条件不同。
- **未逆清单（字段粒度）**：`sig/nsig` 前 16B lane、`s1` pay56、`d`/`vd` 加密实现、96B token 铸发、`Xy-Ter-Str`、env97/TI31、Lua 脚本、lng 帧、launch_id、prb/dvf TLV 语义、cfg data blob、0x114726170 键名、S4/S5 消费。
- **真零态边界（§11）**：清容器后首启必须先过隐私同意门（本次用 hook `hasNotAgreedPrivacy`→0 绕过，非真实点按）；登录用既有账号（one-tap recoverLogin）；as.rnote 的触发被登录态 gate（G1 成立）；首启/第二启/再登录三窗的 as.rnote 端点子集不同，不能外推为"每次启动固定 5 端点"。

---

## 11. 真·零态补测（用户纠偏后，A 级）

### 11.1 备份与抹态

- 新备份 `artifacts/backup_20261107_2025/`：container_full.tar 837,386,240 B sha `869D7626…2733`、container_identity.tar 33,034,240 B `6C5F410E…1DB47`、prefs.tar 81,920 B `5AACA030…23FD6`、group.tar 10,240 B `D85C66A6…0EDE3E`、kc.db 4,165,632 B `AF4AD70A…33096`、wal 2,142,432 B `F176F75F…45E5F`、shm 32,768 B `52D6565D…5897`、keychain_items_dump.json 15,816 B `129969D0…8BE1`、MANIFEST.md；Lead 用 Get-FileHash 全部复核一致。
- 抹态（`artifacts/zero_prelaunch_verify_20261107_2025.json`）：kill App → keychain 组 15 项删除（ks_left=0）→ 数据容器 14,596→0 文件（目录/权限保留）→ App Group 4→1（metadata）→ 系统缓存/Preferences 无 xingin 命中。

### 11.2 隐私同意门（关键发现）

- 真零态首启 capture `xhs954_fullzero_20261107_2025.jsonl`（1,857,024 B）：仅 10 sign/14 req，全 edith（redconfig/config?launchtimes=1/flag_exp/usergrowth/push/teenager/gslb），**as.rnote=0**；截图 `fullzero_screen1.png`：App 停在"个人信息保护提示"（同意/不同意）。
- 结论：**清容器首启被隐私同意门挡住，shield/TITiny 设备注册链在同意/登录之后才启动**（链上关键一环）。

### 11.3 门定位与绕过

- 写 consent plist（423B GRANTED 结构）、`ConsentSDK acceptAll`、`isEnabled`/purpose hook **均无效**（覆写后重启仍弹；`cb_call=0` 说明启动期不询问 ConsentSDK）。
- 真 gate = **`XYRootVCLaunchItem +hasNotAgreedPrivacy`**（imp `0x1000f4234`；同族 `+initRootViewControllerInPrivacy 0x1042d7750`、`+initRootViewControllerInAuthFlowOnLaunch 0x1042d6214`、`+initRootViewControllerInAuthFlowNotAfter: 0x1042d6528`、`+initRootViewControllerInLoginFlow:sceneOverride: 0x1042d67f0`；`PMFilePath +agreementRecordFilePath 0x1026ca7fc`；反汇编确认 `cmp x0,#1; b.ne` 门判定）。
- 绕过（A）：hook 两个 `hasNotAgreedPrivacy` 返回 0（`gb_ret before=1→0`）→ 弹窗消失、进入 auth flow 登录页。`XYPrivacyMonitorLaunchItem` 版未被调用。
- 登录页 VC 链：`XYPHNavigationViewController → XYAuthSplashViewController →（≈10s）XYAuthWelcomeEntranceViewController → XYAuthWelcomeViewController`；真实登录入口 `-recoverLogin`（**本版本无 `XYAuthOneTapNewViewController`**）；协议复选框 `XYAuthFlowKit.XYACProtocolCheckBox` 用 `checkBoxAction` 置位（`setIsSelected:` 因 Frida bool 传参报 expected an integer）。

### 11.4 登录链 + 真零态新身份 + device_password 谱系

- `POST /api/sns/v1/user/login/validate/device-password` → 200 `{"passed":true}`（device_password=`1790089477632745074681`、user_id=`6aa8007d…`、client_public_key_base64）；
- `POST /api/sns/v4/user/login/device_password` → 200：nickname 温桃的碎片、red_id 94584161075、**新 session `1794059018422744553371`**、user_exists true、bind_phone true；
- 真零态新身份：**device_id `7D36FB45-5EAF-4F60-B590-5A77D36A564C`**（≠旧 `99985CD0-…`）、sid 新 session、u=`00000000915ff26fb83c2850ae5b4fbd4ef4ecc6`。
- device_password 谱系（E，A）：宿主 = keychain `svce=com.XYAuthFlowKit.recover.keychain.servicename`（621B NSKeyedArchiver）的 `refreshToken`；**③透传值 + 登录后轮换**：首启用旧值 `1790089477632745074681`，登录响应下发新值写回 recover，再登录用 `1794059018427363453343`。
- SecItem 全组（E，A）：唯一 agrp `6E5E8VY4L7.app.share`（genp 14 + key 1；inet/cert 0）；kysvc `tk_k=99985CD0…`/`tk 96B`/`ssk 45B` 不变（shield 状态在 keychain，故第三窗不发 register/cfg）。

### 11.5 首启 as.rnote（登录后，A）

`xhs954_gate_recover_20261107_2148.jsonl`（364,344,280 B sha `1236816a…d4706`）：
- 顺序 **profile（7,147B，e={device_id,sid,uid} + 长 d）→ register（536B：`e={device_id,sid,uid}`,g=7f7480dd…,k=4e24cf14…,s=cb41c64b…,vd=AFAAAAAB…,x:"2"`）**，**无 cfg/dvf**；
- profile 响应 `{"data":{"u":"00000000915ff26f…","v":false}}`、register 响应 `{"data":{"c":"","d":"","s":"0","k":"0","r":"a16818a7-00bb-49c8-aa90-2ee203f0e11d","t":"-1"}}`（822B JSON，h2 `_R` 帧已解）；
- 五头齐；Lead 独立复算 sig **91/91**、nsig **91/91**（92 sign，1 条 URL 截断）。

### 11.6 第二启对照（A）

`xhs954_zero_relaunch_20261107_2152.jsonl`（3,150,428 B sha `bd381a71…b6182`，held 240.2s/crash=false/req 73/sign 86）：
- 顺序 **cfg（`did=00000000915ff26f…` **==u**、g=`7f7480dd…`、magic=-1513955982）→ register（e 只含 device_id/sid **无 uid**、k=ffb17f36…、s=3c6db917…）→ profile（gid 轮换 `7f74848e993f5778…`）→ prb（575B，vd=…）**，无 dvf；
- launchtimes=24（累计值，非 2）；gid 在 register 后、profile 前轮换；Lead 复算 sig 84/84、nsig 84/84。

### 11.6b 恢复 + 第三次清容器 + 再登录（A）

- 恢复：容器 9,262→13,593 文件（Preferences 22 plist，com.xingin.discover.plist 44,123 B、com.xy.consent.plist 423 B 与备份一致）、group 4 文件；keychain 回放 15/15（`xhs954_restore_final_20261107_2156.jsonl` 3,983 B sha `4487fe57…5030`）。
- 恢复后（`xhs954_restore_verify_final_20261107_2157.jsonl` 1,863,791 B sha `a790ced5…653d`）：hasStoredSsk=YES、storedSsk 同值、getGid=7f74846af848…、as.rnote cfg did=`00000000b53ffcdd…`（=备份 uniform_id）→ **本地身份+SSK 恢复成立**；旧 session 因新登录取代被吊销（message/config、me/authority 200 但 body code=-100）。
- 再登录（`xhs954_relogin3_20261107_2216.jsonl` 370,195,710 B sha `e64ec05d…b413`，21,476 events、req 960、sign 89）：登录 200 新 session `1794060768201702972338`；message/config 200 code=0、me/authority scene=1/3 200、acct_group/list 200、homefeed 200；**as.rnote 仅 1 条 profile**（6,977B，e.device_id=`A4A86D77-FD4E-42AA-B450-E286166ABF79`、k=6d8c0db9…）→ 第三次清容器后 device_id 重新生成、keychain shield 状态仍在 → 只发 profile。
- Lead 复算 sig 88/88、nsig 88/88。

### 11.7 独立复算汇总

| 窗口 | sign | 有效 | sig 命中 | nsig 命中 |
|---|---|---|---|---|
| spawn（业务启动） | 105 | 105 | 103/105* | — |
| zero（准零态） | 105 | 101 | 101/101 | 101/101 |
| second_plain | 110 | 108 | 108/108 | 108/108 |
| probe5 | 108 | 106 | 106/106 | 106/106 |
| probe6 | 97 | 97 | 97/97 | 97/97 |
| gate_recover | 92 | 91 | 91/91 | 91/91 |
| zero_relaunch | 86 | 84 | 84/84 | 84/84 |
| relogin3 | 89 | 88 | 88/88 | 88/88 |

\* spawn 窗口 103/105 的 2 条失配均为 query 含 `%7B/%22/%5B` 的 URL 落盘截断/规范化问题（D15 关闭后由 static-entry 独立复算 203/203 覆盖）。全部命中率必须写分母与排除规则。

### 11.8 未解 / 限制（§11）

- 第二启/relogin3 的 as.rnote 响应为加密 R 流（首启已解 822B）→ 需 CRN `didLoadData` 前解密点或 libquic keylog。
- cfg 响应 data blob、h3 wire、message/config gzip 分帧、隐私门内部判定输入未闭合。
- 本轮为"清 App 缓存 + 冷启动"实验；登录用既有账号（非新注册），新设备注册链的审计结论仅覆盖 shield 设备级注册，不含账号注册/风控评分。

### 11.9 证据文件（§11）

`capture/xhs954_fullzero_20261107_2025.jsonl`、`xhs954_gate_bypass2_20261107_2136.jsonl`、`xhs954_gate_click_20261107_2144.jsonl`、`xhs954_gate_recover_20261107_2148.jsonl`、`xhs954_zero_relaunch_20261107_2152.jsonl`、`xhs954_restore_final_20261107_2156.jsonl`、`xhs954_restore_verify_final_20261107_2157.jsonl`、`xhs954_relogin3_20261107_2216.jsonl`、`xhs954_secitem_attrs_20261107_2207.jsonl`；`artifacts/asrnote_zero_login_h2.txt`、`artifacts/relaunch2/*`、`artifacts/relogin3/*`、`artifacts/secitem_dump_20261107_2207.json`、`artifacts/zero_prelaunch_verify_20261107_2025.json`、`artifacts/backup_20261107_2025/*`、`artifacts/verify_gate_recover.txt`、`artifacts/verify_zero_relaunch.txt`、`artifacts/verify_relogin3_final.txt`。

---

## 12. 纯算化阶段追加交付（2026-11-08，承接 §11 未解清单）

### 12.1 结论

签名链与设备注册字段已从「可观测/中间态」推进到**纯算生成**（给定入参 → 逐字节输出，不依赖真机/中间态/设备材料采集）：

| 字段 | 纯算状态 | 验证 |
|---|---|---|
| x-mini-sig / x-mini-nsig | **闭合**（lane16=同源 16×129B 仿射映射 f；尾部 sha256/HMAC 拼接） | 1830/1830（corpus 全量）+ 留出 818/818 + 指令级静态互证 |
| x-mini-s1 | **闭合**（staging=P1‖LE32(ctr) → seed=staging 内嵌 m//1000 → 局部全模拟 token gen（PRNG=rand_r 16807，devirt §19 动态实证 ramp 序列回放 57/57）→ out57 → 00‖LE32(ctr)‖out57 → std_b64） | Lead 50/50、lane 80/80、devirt 30/30、signer 批量 30/30；合成 preset 独立性 5/5；rand 候选 7/7 |
| x-mini-mua（两段） | **闭合**（k/s/u/m/c/o/n 由 launch 与 env_json 决定；第二段 AES-128-CBC+PKCS7+zlib(6)+urlsafe b64） | 94/94 真机 blob 逐字节 |
| x-mini-gid | 服务端下发透传（register 响应 data.g） | A 级 |
| as.rnote d（register/profile） | **闭合**（AES-128-CBC+PKCS7+zlib+urlsafe b64，key/iv=shared[:16]/[16:]） | Lead 3/3 真机 d 重加密逐字节 |
| as.rnote prb/dvf d | 92B TLV 结构（[u32 tag][u32 len]…） | 静态+动态双证 |
| vd | **闭合**（`staging=ascii(body.d 原字符串)‖LE32(vd_ctr)`，`seed=body 构建 epoch 秒`，同源 token gen；`vd=std_b64(00‖LE32(ctr)‖out57)`） | mua954 35/35 + Lead 独立 35/35（seed 校准 {0:27,-1:8}） |
| cfg 响应 data blob | 未解（B 级） | 见 §11 与 PURE_DELIVERY §6 |

### 12.2 交付物（详见 docs/PURE_DELIVERY_9_54.md）

- 纯算模块：`pure/{lane16,xvm,s1_local,mua,d,signer}.py`（`pure/signer.py` 为统一入口：`build_headers()` / `build_asrnote_body()` / `build_d()`）。
- 本地全模拟后端：`scripts/devirt/{emu954.py,s1_pure.py}` + 静态工件 `binary_analysis/discover.954.bin`、`artifacts/devirt954/emuimg/`（自带 manifest/segments/data_syms/classes）。
- 验证：`oracle/sign_corpus.jsonl`（1636）+ `oracle/sign_corpus_20261108_new.jsonl`（194）+ `oracle/d_corpus.jsonl`（3）+ `oracle/internal_mua_roundtrip.jsonl`（9）+ 各 verify 脚本。
- 边界（必须随交付声明）：s1 token gen 为「本地全模拟」形态（算法本体仍是 VM 字节码，未降为可观 Python 重写）；`o`（16B 每请求随机）与 env_json 明文为显式入参；cfg data blob、vd msg 构造、96B token/Xy-Ter-Str 生成式、h3 wire 仍为未解（PURE_DELIVERY §6 字段级清单）。

### 12.3 关键证据文件

- `docs/PURE_DELIVERY_9_54.md`（18,321B sha256 1381e8b8f3823419…）：交付形态/谱系/契约/验证矩阵/未逆清单。
- `docs/LEAD_FINDINGS_9_54.md` §25–§29+§28.1（52,815B sha256 2bc8a78dfade8aa5…）。
- `artifacts/devirt954/{corpus_backtest.json,preset_independence.json}`；`artifacts/lane954/s1_pure_verify.json`；`artifacts/l4_s1_lr/*`；`artifacts/xvm_vm/*`。
- 模块哈希：lane16 b1168910…、xvm 8d8f3189…、s1_local 5e7e5f88…、mua e9473edb…、d 8a765e40…、signer 91253023…、s1_pure 8ec3de3a…、emu954 dc155443…。

---

## 附录 A：跨文档交叉核对（C1–C5，已订正）

- C1 register `bl` 站点 = `0x1035b1f0c`（`0x1035b1eec` 是 adrp URL 槽）；
- C2 prb 装配入口 = `0x1035cc100`（`0x1035cc1c0` 是函数内 +0xc0）；
- C3 CFString 一律"结构体起点"（cstr = 结构体 + 0x10），与早期少 0x10 的写法区分；
- C4 S4 msg 长度随窗口：zero 523、probe6 {566:8, 587:39, 630:50}（cipher 400/416/448B）；
- C5 S5 语义"未闭合"（仅 key/msg；out 未捕获；候选并列）。

## 附录 B：证据文件（主轮）

`capture/xhs954_spawn_20261107_190018.jsonl`、`xhs954_spawn_regbase_20261107.jsonl`、`xhs954_zero_20261107_1922.jsonl`、`xhs954_second_plain_20261107.jsonl`、`xhs954_probe5_20261107.jsonl`、`xhs954_probe6_20261107.jsonl`、`xhs954_restored_verify_20261107.jsonl`、`xhs954_restore_apply3_20261107.jsonl`；`artifacts/xhs954_decrypted_page_0x38000.bin`、`xhs954_machheader_64.bin`、`crypt_page_report.txt`、`asrnote_bodies_20261107.jsonl`、`probe6_probe_records.jsonl`、`d16_hmac_sites_zero.jsonl`、`backup_20261107_1930/*`、`backup_20261107_2025/*`。

> 本文与 `DYNAMIC_CHAIN_9_54.md`、`SIG_WHITEBOX_9_54.md`、`LINEAGE_9_54.md` 共同构成 9.54 交付；如三处数字冲突，以本文 §5/§11 与 `ARTIFACT_MANIFEST_9_54.md` 的实算值为准。

### 12.4 cfg data blob / e.sid 补完（2026-11-08 17:18，A 级；详见 docs/PURE_DELIVERY_9_54.md §10 与 docs/CFG_BLOB_9_54.md）

- **cfg data blob（已闭合）**：data 标准 b64 → AES-128-CBC/PKCS7（key 0c0bda827b5bc7c6d87988f52e5a2609、iv d361a1f7dbb7465618fe38865a417c24，VA 0x1156b88e0/f0）→ 10,454B JSON；解密链 0x103597194→0x10358d854→0x10358fd44→0x10358f50c；消费链 0x1035b2b40→TIOptions.setRiskItem/setVw、c8.* 缓存、async。三窗口密文相同 → 静态 key。明文含 x97 反越狱/反注入规则表（d.4 端口集与 JFTD 自检一致）、vw host 白名单、c8.c/c8.d。raw sha a01c2a32bf1ad82bba36f0b022fe4558645ea571797f7d1454ad09abdecd8793：plain sha cc034b1b1df7f5f2d55bfe83e02f68a0680316ac436e61682442d8683e78d698。
- **e.sid（已闭合）**：`"session." + decimal(ns*1000 + r)`（ns=创建时刻 epoch ns，r=0..999）；创建一次后 shield 缓存复用（4 个 capture 同值，13:48:18.542 CST 创建）。静态线索 0x115d2b750→0x103ca68c4→0x103ca67d0；r 源 B 级待 xvm 静态确认。窗口 B 的 spawn 时间源 hook 触 watchdog（0x8BADF00D，3 次 .ips），改静态路线。
- 纯算实现：pure/cfg.py（解密 + 回归脚本 verify_cfg_pure.py）、pure/sid.py（make/parse/render）+ pure/signer.py::build_e。
- 一键验收（17:18）：**ALL_PASS=True, 50.0s**，7 项：lane16 1830/1830、signer 10/10、mua 9/9、d 3/3、vd 5/5、cfg 1/1、sid 3/3（artifacts/accept/accept_20261108_171808.json sha affbca171657d272883af1b817f3b2cd5bf17817f7415ea7fd1f72444f9363e8）。
- 仍未解（更新后）：96B token（③透传）、Xy-Ter-Str（①不可达）、s1 算法本体（全模拟）、h3 wire、env_json 生成式、o/u 输入项、x97→TI env 消费链（B）、c8.c/c8.d/tr 语义。

### 12.5 hash 修订

本轮（2026-11-08 17:18–17:20）向 PURE_DELIVERY/FINAL/LEAD_FINDINGS/ARTIFACT_MANIFEST 追加 cfg/e.sid 节后，
上述文档 hash 已刷新；§12.3 与更早内嵌 hash 为历史值。**权威终表见 `artifacts/hashes_final_20261108.md`**（2026-11-08 17:20 生成）。

### 12.6 纯算 E2E register 对拍（2026-11-08 17:26，A）

- `scripts/lead/pure_e2e_register.py`：对 F 窗 register 记录（ms=1794117644719）离线重建 11 项并逐字节对拍全 PASS（P1、x-mini-sig/nsig/mua、body.d、d encrypt/decrypt、e.sid、s1、vd、五头）。
- 一键验收 `accept_all.py` 扩为 8 项：8 项 ALL_PASS（56.9s），证据 `artifacts/accept/accept_20261108_172913.json`。
- 说明：E2E 输入 = 请求材料 + 显式 launch 材料（priv/salt/env 明文）；不含设备采集值；mua env 由 `decrypt_d(ss, mua_blob)` 直接取得（decrypt_d 返回已解压明文）。
- 仍未解：Xy-Ter-Str 算法本体（静态不可达）、96B token（③透传）、h3 wire、cfg c8.c/c8.d/tr 语义、e.sid 尾 3 位 r 随机源（B 级待静态确认）。

---

### 12.7 shield / Xy-Ter-Str 218 闭合并入纯算（2026-11-09 03:25，A）

- **旧结论作废**：§12.6「Xy-Ter-Str 算法本体静态不可达」已被推翻。9.54 真实头名 `shield`，值 = `"XY" + base64(raw162)`，raw = `8efe|stream160`，stream160 = PT160 XOR KS160；PT160/KS160 已逐字节定稿，输入为 build/device_id/x5/x6/x7/e.sid digits/f2/trailer（x5=random16、x7=r7‖SHA1(const44‖r7)、x6=SHA1(x5‖x7)）。
- 纯算实现 `pure/xyter.py`：`build_shield()` → 218 字符；Lead 独立对拍 36/41（5 条为已知错配对行），devirt 独立复核 **36/36 raw 逐字节 MATCH**。
- task-23（devirt 算法/纯算）completed rev3；task-24（dynamic oracle 窗口）completed rev3；task-25（s1 VM 语义化）completed；task-27（e.sid r 源）completed（B 级边界）；task-30（mua954 结构静态）in_progress。
- 一键验收：`python scripts/lead/accept_all.py --n-sign 10 --n-vd 5` → **ALL_PASS=True，9 项，56.9s**（lane16 1830/1830；signer 10/10；mua 9/9；d 3/3；vd 5/5；cfg 1/1；e.sid 3/3；pure E2E 11/11；shield xyter 36/36）→ `artifacts/accept/accept_20261109_032728.json`。
- **剩余边界**：96B token（③透传）、h3 wire（Cronet QUIC 帧）、cfg tr/evd-sc 语义（c8 已 A）、f2/trailer 写入点（输入项，不阻塞）、e.sid r 源（B 级：候选+排除清单）。

- 补（2026-11-09 03:42，task-30，B+）：f2 = core 尾段 u64 v1 低 2B（VM 运行时状态）；trailer = (v1[2:8]‖08 08‖u64 v2) XOR KS（v2 亦运行态；跨 launch 变化位 raw[146]/raw[154]）；KS160 生成器定位为 RC4 PRGA 变体 0x10d796140（key/初始 S 未定，静态表 0 命中）。pure 作为显式输入项处理，36/36 不受影响。交付 `docs/XYTER_STRUCT_9_54.md` + `artifacts/mua954/xyter_struct.json`。

- 补（2026-11-09 03:52，task-31，A 负结果/B 行为）：writer 外层无裁剪/插入——`00 07` 是 XOR 结果（PT[0:4]=x2 LE32=0xECFAAF02、PT[4]=x3=1），322B vs 162B 差异在 core 内部状态；sp8 存 ctx+0x3c 后在 0x10d798674 不透明谓词下消费（emu 未执行，与 dynamic 零差异一致）；f2/trailer 由 core 外全局/会话材料写入（helper 0x101b2fae8 序列化，真机实参 emu 值全 0），已排除静态常量/1267 组摘要/简单摘录。交付 `docs/XYTER_9_54.md` §23 + `artifacts/devirt954/xyter_tail_static.json`。
