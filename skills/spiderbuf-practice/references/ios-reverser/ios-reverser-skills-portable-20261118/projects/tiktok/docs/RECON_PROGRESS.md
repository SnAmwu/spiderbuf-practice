# TikTok 逆向任务进展（2026-10-09 晚）【快照存档·已过时】

> ⚠️ **本文为 2026-10-09 当日快照，仅存档**。此后 LTC VM 全解、X-Ladon 结构全解与实用级离线合成、X-Argus 信封复验等均未反映于此。
> **当前主线真源**：`VM_PROGRESS.md`（逐轮台账）+ `SIGNATURE_LINEAGE.md`（谱系）；进度勾选见 `../README.md`。
> Ladon/Argus 后续结论见 `SIGNATURE_LINEAGE.md`（纠正后的 §4 / §5 / §8）与 `../README.md`。

## 样本固定

| 项 | 值 |
|---|---|
| IPA | `projects/tiktok/ipa/tk_my.ipa`（398,312,424 B） |
| SHA-256 | `0c91da28d50dde2bdf4e778fa8069133975d21c85f08f023e628a616ad9f5e26` |
| MD5 | `18ad4fec903a38ae8228a467e20fb4b5` |
| 包 | `Payload/swiftMetalIO.app`（伪装名），BundleID `com.zhiliaoapp.musically` |
| 版本 | 43.8.0 / build 438034，aid=1233，`musical_ly` |
| 主可执行 | `TikTok`（72 KB stub，自签引导器，cryptid=0） |
| 真主体 | `Frameworks/MusicallyCore.framework/MusicallyCore`（545.6 MB，MH_DYLIB，cryptid=0 已解密，SHA-256 `5873601b…0a05`） |
| 最低系统 | MusicallyCore LC_BUILD_VERSION minos 12.0.0 / sdk 26.0.0 |

**重打包（tk-tools）特征**：ATS 明文例外 `api.tk-tools.cc`、`home.tlplay.cn`、阿里云 OSS；内嵌 `libcycript.dylib/.db`、`RevealServer.framework`、注入层 `libswiftMetalIODylib.dylib`（600 串，作者路径 `/Users/jin/Desktop/TK43.8.0/`，链接 libsubstrate/libcycript/RevealServer，只做注入不含签名服务路由）；启动即上报 `auth.wsyufu.cc/api/v2/security/pre-report`（返回 `{"code":"-1"}` 授权失败）与 `wsyufu.net` 配置。

**MusicallyCore 结构**（自定义 ByteDance LTC 布局）：
- `__TEXT` 24 MB（r-x，Swift 元数据等，`__text` size=0）
- `__BD_TEXT` 403 MB（r-x，真实代码，RET 密度正常；CFF 混淆：`adr x17,ret; b dispatcher` 跳块；ObjC 方法 IMP 指向共享 dispatcher → 方法级 hook 落到公共块上）
- `__LTC_DATA`（含合并字符串池：后缀重叠压缩，`ladon_seq`、`Tt--X-Ss-TTX-UPpLadonKhrosArguGorg-IdBy-DpDm-StubBd-KmsvneDb_dpmix` 锚点 @文件 0x1e1a7415 / vm 0x2837F415；`eilotrm.apdnsIc ufkMShjTRxgC4013bDNvwyUL2O856P-B79AFKEWV_zGJ/HYX` = Apple tagged-string 6-bit 字符表）
- 符号表 6643 项几乎全是导入符号（CC AES/MD5/SHA、EVP、boringssl 等），内部函数无符号

## 设备侧安装（已通）

- AppSync Unified 116.0（GitHub arm64 deb → `downloads/appsyncunified_116.0_arm64.deb`）绕过 installd 校验。
- **关键坑**：tidevice 装的拷贝保留原作者签名 → exec 即 SIGKILL（RC=137 无日志）。必须 **ldid -S 全量 adhoc 重签 + 删 embedded.mobileprovision + uicache -p 注册手动拷贝**。注册路径 `/var/containers/Bundle/Application/E5F6A7B8-…/swiftMetalIO.app`。
- 首次 FBS 启动曾把 SpringBoard 主线程卡死 60s 触发 watchdog（543 MB 二进制校验），respring 后正常。
- spawn 启动已验证：848 模块加载，MusicallyCore 在位。启动后停在**注册墙**（截图 `artifacts/screen_now.png`），无 ByteDance 域名流量（h2 全量捕获 + hpack 解码证实，见 `artifacts/tk_ssl_full_20261009_183548.json` → `scripts/tk_ssl_parse.py`）。

## 检测边界（实测）

| 动作 | 结果 |
|---|---|
| 纯 spawn/attach/枚举/内存扫描 | ✅ 存活 |
| Interceptor hook 系统 `libboringssl.dylib` SSL_read/write | ✅ 存活（60s+） |
| CFNetwork `NSMutableURLRequest setValue:` IMP 置换 | ❌ 3.5s 内自杀（无崩溃日志=主动杀） |
| Interceptor.attach MusicallyCore 内部 IMP（tspk swizzle 点） | ❌ 进程死亡 |
| **HWBP（Thread.setHardwareBreakpoint）MusicallyCore 内部** | ✅ 存活，可连发命中 |

## 签名面现状

- ObjC 可见签名面极少：`TTNetworkManager.setAddSecurityFactorBlock:` / `addSecurityFactorBlock`；`BDTicketGuard`（ticket+tsSign，x-tt-token 体系）；`TTTopSignature`（HMAC 风格，疑支付域）；`MSManagerOV`（海外 metasec 管理器，但**没有** getFeatureHash 类签名方法，只有 setDeviceID/setInstallID/reportForScene 等）。
- 懂车帝（同字节系）Gorgon ①公式直接对拍 TikTok 样本**不命中**（结构同为 8404+nonce+pad+ct20/26B，PT20 明文构成不同）。
- 主动 oracle 已部分打通：`hooks/tk_oracle_call.js`（objc_msgSend 链调 `+[TTNetworkManager shareInstance]` → `requestWithURL:method:params:callback:`）返回 `TTHttpTaskChromium`，内层 `TTHttpRequestChromium` 有头：`x-tt-dm-status: login=0;ct=0;rt=0`、真实 UA、`sdk-version: 2`、`x-vc-bdturing-sdk-version: 2.3.16`、`passport-sdk-version: 5.12.1`、`x-metasec-tspk-non-native: 1` —— **但无 x-gorgon/x-argus/x-ladon**：TSPK 走了 non-native 降级，疑因设备注册/配置未达（网络未通 TikTok 域名）或完整性降级。

## 待解（按序）

1. ~~**设备网络**~~：已修复（WiFi 代理 192.168.1.6:7892，preferences.plist 备份 `.bak-kimi`）。
2. ~~签名激活条件~~：**绕过 TTNet 直接调安全因子块即得完整四件套**，无需网络/注册。
3. **触摸注入**：IOHID 父子事件配方已实现（`scripts/tk_tap.py`），iOS 13+ 需 senderID（一次真实触摸捕获后可持久化）——注册墙/弹窗交互的最后手段，暂未需要。
4. ~~生产者精确定位~~：✅ `TTNetworkManager.addSecurityFactorBlock`，签名 `NSDictionary* (^)(NSURL*, NSDictionary*)`，invoke=vm0x2609f678（file 0x1bec7678）。
5. 后续：oracle I/O 对拍 → 谱系 → 纯算化（验收：≥3 组任意输入与 oracle 逐字节一致；样本 fans_url/send_message/wss 仅作参考判官）。

## 签名算法现状（2026-10-09 晚，oracle 对拍证据）

### X-Gorgon —— ① 纯算已还原并逐字节验证

```
PT20 = MD5(query)[0:4] ‖ MD5(body)[0:4] ‖ 00×4 ‖ VER4 ‖ BE32(khronos)
CT20 = classic XG（复用懂车帝已验证核：initial→BA8→calculate，可逆）
frame = "8404" ‖ CE0[7] ‖ CE0[3] ‖ CE0[1] ‖ CE0[6] ‖ CT20
CE0  = [05, pad_lo, 50, nonce_lo, 47, 1e, pad_hi, nonce_hi]
```

- GET 无 body：body 槽 00×4；POST urlencoded body：bytes[4:8]=MD5(body)[0:4]（需求文档 follow 样本验证：PT[4:8]=a28984d2=MD5(body)[:4] ✓）
- nonce 每次随机（client 盐）；pad 观察值：本机 oracle=0080，第三方样本=0000（生成默认 0000 即合法）
- **VER4（PT[12:16]）**：本机 oracle=`21030205`，第三方样本=`21090304` —— 同为 43.8.0/438034 但常量不同，疑似签名 SDK 配置/通道相关；交付须做成可配置
- 验证器：`scripts/verify_gorgon_pure.py`（本机 oracle 8/8 逐字节）

### X-Ladon —— 未解（VM 内部自实现密码）

- 36B raw / 48 base64；同输入每次不同（随机源）；oracle 调用窗口内 libcommonCrypto `CCCryptor*` 与 bundled crypto/boringssl 的 `EVP_*`/`AES_*` **均零事件** → 密码学在 LTC VM 内部手写实现。
- 字符串装箱点：`CFStringCreateWithBytes` ← Foundation+0x1a7c4（仅装箱层）；fp 链为空。
- HWBP 注入 RPC 线程失效（crippled runtime 对 RPC 线程异常直接抛错）；app 线程 HWBP 可用但 oracle 调用走 RPC 线程；runOnThread 对等待态线程调度不可靠。

### X-Argus —— 未解（同上）

- 210B / 280 base64；随机化；疑 protobuf+加密段。

### invoke 静态链（已开端）

- 块 invoke @ file 0x1bec7678（vm0x2609f678）= 真实 arm64：`url.absoluteString` → 长度/前缀检查 → `getAuthenticationInfo:withMode:` → `setObject:forKey:` 组装返回字典。
- 全量反汇编已存 `docs/invoke_disasm.txt`；selref 运行时解析表在案（absoluteString/length/lowercaseString/hasPrefix/dictionaryWithCapacity/objectForKey:/setObject:forKey:/stringWithUTF8String:/UTF8String/getAuthenticationInfo:withMode:/countByEnumerating...）。
- 下步静态：沿 `0x25fe4d34 / 0x26052e24 / 0x25fe5118 / 0x25fe4f30 / 0x2609fd28` 下钻签名核。常量扫描：文件内无 AES S-box、无 ARMv8 AESE/AESD 指令、MD5 初始链变量在 `__LTC_DATA`（0x1ec54c18、0x1f290bac）→ 密码学为 VM 内软件实现。

## 可用交付物（当前形态）

| 交付 | 形态 | 入口 |
|---|---|---|
| X-Gorgon | **①纯算**，8/8 逐字节 + 需求样本 PT 逆推一致 | `scripts/tk_sign_pure.py` 的 `x_gorgon(query, body, khronos, ...)` |
| X-Ladon / X-Argus / X-Khronos | **混合 oracle**（真机实时算，约 2ms/次） | `scripts/tk_oracle_server.py`（stdin/stdout JSON 行协议，已验证） |
| **e2e 语义判官** | ✅ **已过**：oracle 四件套 + fans_url cookies → api22 follower/list 真实返回 **200 + `Bd-Tt-Error-Code: 0` + `Tt-Ticket-Guard-Result: 0` + 业务 JSON** | `scripts/tk_e2e_probe.py` / `artifacts/e2e_probe_20261009_205855.json` |
| 判官样本 | fans_url / send_message / 需求两组 / wss | `artifacts/` |

## 文件清单

- 脚本：`scripts/ipa_recon.py`、`tk_export_scan.py`、`tk_boot_capture.py`、`tk_ssl_full.py`、`tk_ssl_parse.py`、`tk_tspk_watch.py`、`tk_tspk_spawn_watch.py`、`tk_hwbp_watch.py`、`tk_oracle_call.py`、`tk_oracle_sample.py`、`tk_oracle_server.py`、`tk_stalk_run.py`、`tk_strwatch_run.py`、`tk_disasm.py`、`tk_sign_pure.py`、`verify_gorgon_pure.py`、`tk_tap.py`
- 钩子：`hooks/tk_sign_capture.js`、`tk_ssl_full.js`、`tk_tspk_hook.js`、`tk_hwbp_capture.js`、`tk_oracle_call.js`、`tk_oracle_block.js`、`tk_oracle_block_hwbp.js`、`tk_factor_watch.js`、`tk_force_reachable.js`、`tk_cc_watch.js`、`tk_evp_watch.js`、`tk_stalk.js`、`tk_strwatch.js`
- 产物：`artifacts/`（侦察 JSON、抓包、截屏、类/方法 dump、oracle_pairs、strwatch）
