# AwemeLS（抖查查）设备注册全链路解剖报告

> 目标：`com.ss.iphone.ugc.lifeservices`（AwemeLS / 抖音生活服务 38.1.2, rv:381201, aid=905678）
> 设备：iPhone 7 Plus / iOS 15.8.8 / Dopamine rootless（UDID RETIRED_DEVICE_UDID…）
> 日期：2026-08-28 · 方法：魔改 frida spawn + libboringssl 双栈 SSL hook + HPACK 离线解码 + 跨样本对拍
> 规范：逆则 v2（谱×物×证×界四件套）；同族先验：dongchedi（字节 TTNet XG 族已破）

## 0. 结论速览

设备注册链路（`POST log.snssdk.com /service/2/device_register/`）的**全部 6 个动态头参数已定案**：5 个①纯算（其中 gorgon 95.4% 对拍）、1 个③服务器透传（x-tt-dt=device_token 滚动链）。**首装态响应为 gzip 明文 JSON**（无需解密）。**did 服务器归因机制实锤**：本地 keychain/容器全空 + 客户端新生成 cdid 的条件下，服务器仍返回原 did/iid（new_user=0）——归因载体在加密下发票据 / body 指纹密文 / IP 三者之中，单变量实验设计已备（见 §5）。

## 1. 注册链路全时序（第5轮 = 真·双清后首装）

```
T+0s    spawn, App 冷启动（keychain SharedLogin=0 行[SecItemDelete 验证], 容器仅映射 plist）
T+~5s   弹窗期: App 向 zlink.ugsdk.cn/gecko/… 发 settings 请求(响应 tt-data 加密)
        → 服务器下发同构票据 16 行写入 keychain(3JTPEA4UU7.SharedLogin)
        [cdid=EA34A9DB-… 客户端新生成; 全部业务请求 query 的 device_id/iid 为空]
T+用户点同意
T+0s    立即批量请求(life init_combine/homepage/…), 已带 x-tt-dt=AAAWTH7…(弹窗期票据)
T+0.1s  POST log.snssdk.com /service/2/device_register/?device_id=1694798498520547&is_activated=0
        &aid=905678&tt_data=a&cdid=EA34A9DB-6E46-40BB-855C-190F5850A076&…
        body: 6B头 746305100000 + 密文(1574~1686B)
        → 200 resp(gzip 明文 JSON): {device_id:1694798498520547(旧!), install_id:1694798498524643(旧!),
           new_user:0, ssid:704443b9-…(旧!), device_token:AAA…(新), caid1/caid2}
T+10s   ×4 device_register(act=0×3 + act=1×1), x-tt-dt 逐次=上一次响应 device_token
T+全程  mssdk.bytedance.com: /dc/rnd → /ri/report×8 → /sdi/get_token → /pilvinen/v1/sseelfk/haku
```

## 2. 参数谱系表（核心交付）

| 字段 | 来源 | 生成算法/取值 | 生命周期与绑定 | 单变量验证 |
|---|---|---|---|---|
| **x-khronos** | ①本地 | unix 秒级时间戳明文 | 单次 | 全样本与请求时刻一致 |
| **x-argus** | ①本地 | `f(khronos)` 6B b64（dongchedi sign_ios.x_argus 跨 App 复用） | 单次 | **328/328 对拍** |
| **x-ladon** | 占位 | 恒 `AAAAAA==`（此 App 未启用 ladon） | — | 全样本恒空 |
| **x-ss-stub** | ①本地 | `MD5(body)` 大写 hex（空body→D41D8C98…） | 单次 | **211/211 对拍** |
| **x-gorgon** | ①本地 | `hex26B = 8404 ‖ CE0[7],CE0[3](nonce随机2B) ‖ CE0[1],CE0[6](pad=0801) ‖ XG(PT20,CE0)`；`PT20 = MD5(query原始序)[0:4] ‖ MD5(body)[0:4](空body→00000000) ‖ 00000000 ‖ 01090904 ‖ BE32(khronos)`；XG=RC4-like S-box+nibble/RBIT 混淆（dongchedi 同族实现直接复用，常量段 0106→0109 已改） | 单次；nonce 随机、服务器只验自洽 | **313/328 对拍**（15 边缘样本未逆，见§5） |
| **x-tt-dt** | ③服务器透传 | = **上一次 device_register 响应的 `device_token`**（AAA 开头 base32, 94B）；链式滚动；**首个注册请求可缺失且服务器接受(200)** | 注册会话滚动；持久于 keychain | 链式 3/3 验证（请求N tt-dt ≡ 响应N-1 device_token） |
| **x-ss-dp** | ③静态 | 恒 `905678`（=aid） | — | 全样本 |
| **query cdid** | ②设备态 | 客户端新生成 UUIDv4（第5轮铁证：双清后 cdid=EA34A9DB≠旧22E54571，**非还原**） | 安装生命周期 | 第4轮(空)+第5轮(新)对比 |
| **query device_id** | ③服务器 | 首请求带恢复值（弹窗期票据）；`new_user=0` 时恒旧 did；**真正铸造需归因失败** | 设备绑定 | 第5轮：本地全空仍返回 1694798498520547 |
| **query is_activated** | ②状态 | 0（未激活）×3 → 1（激活）×1 | 注册会话 | 时序观察 |
| **响应 device_id/install_id/ssid** | ③服务器 | gzip 明文 JSON 下发；`new_user` 标识归因结果 | 设备绑定 | 第5轮 |
| **响应 device_token** | ③服务器 | 每次注册下发新 token → 供下一请求 x-tt-dt | 单次滚动 | 3/3 |
| **mssdk body** | ②指纹 | 明文 protobuf 外壳：`#1=0x40400844(魔数) #2=2 #3=子类型(10=dc/rnd,2=get_token,4=sseelfk) #4=指纹密文(96~4976B) #5=时钟(非unix)` | 会话 | 外壳钉死；#4 密文未逆 |
| **注册 body（tc-data）** | ②指纹 | `746305100000` 6B 固定头 + 密文（1574~1686B, 流密码全扩散：跨样本 93% 字节差异） | 单次 | 头钉死；明文未逆（见§5） |
| **响应加密** | 环境依赖 | **首装态=gzip 明文**（`1f8b`）；存量态=tt-data 加密（`21540700` "!T\x07\x00"） | 票据状态决定 | 两轮对照 |

## 3. 已钉死机制

### 3.1 did 服务器归因（本链路最重要的对抗面）

三次递进实验：
1. 伪首装（DB直删失败，票据仍在）：旧 did 返回 —— 无效实验（操作竞态）
2. SecItemDelete 半清（11/17）：旧 did 返回
3. **真双清（0 行+空容器，v4 验证）：cdid 新生成，仍返回旧 did/iid/ssid + new_user=0** ✅

→ 归因不依赖 cdid/keychain/容器/query。**弹窗期通道全面清点（第4轮）后进一步收敛**：

| 通道 | 排查结果 |
|---|---|
| h2 明文响应（br/gzip 解压全文搜旧 did/cdid/ssid/device_token） | ✗ 无 |
| h1 响应（zlink=deeplink 配置、其余 CDN） | ✗ 无 |
| tt-data 加密响应（`2154` 头） | 第4轮弹窗期不存在 |
| frontier WebSocket 长连接 | 第4轮不存在 |
| ticket_guard `/passport/ticket_guard/get_client_cert/` | PKI 凭据签发（ECDSA-256 新密钥对、CN=bd-ticket-guard 固定、响应=cert+server_cert+server_sn）——**无归因信息**，证书持久 keychain（第5轮不再调用） |

→ **弹窗期 keychain 16 行 = 本地 SDK 初始条目**（非服务器下发）；第5轮首请求 x-tt-dt=AAAWTH7 亦本地生成。
→ **归因载体最终二选一：① device_register 的 tc-data 密文 body 设备画像（applog/UGSDK 采集）+ mssdk /ri/report 指纹（点同意后与注册同秒并行）——高置信主假设（字节公开行为模式：服务器按设备指纹库特征匹配归还 did）；② 出口 IP（辅助因子）。** 正式牌照：tc-data 明文解密（看画像字段）或换 IP 单变量。

### 3.2 x-tt-dt 不需要算

首注册请求缺失该头被服务器接受（200）；之后逐请求携带上次响应的 `device_token`。协议复刻时它是**纯状态机字段**。

### 3.3 与 dongchedi 的同族差异（迁移要点）

| 项 | dongchedi 9.1.6 | AwemeLS 38.1.2 |
|---|---|---|
| PT20 常量段 | `01060904` | `01090904` |
| x-ladon | 有值 | 恒空占位 |
| x-gorgon pad | 0x0108→`08 01` | 同 `08 01` |
| 业务签名头 | + x-medusa/x-helios | 无 medusa/helios |

## 4. 交付物清单

| 文件 | 说明 |
|---|---|
| `scripts/awemels_sign.py` | 签名套件纯算实体化（stub/argus/ladon/khronos/gorgon + 全量对拍判官） |
| `scripts/ssl_capture.js` | SSL+CCCrypt/EVP 双 hook 采集器（字节系防双钩/延迟补钩/反检测清洗） |
| `scripts/capture.py` / `parse_flows.py` | 采集驱动 / h2+h1 离线解码 |
| `scripts/clean_kc.py` | **race-free keychain 清除**（spawn→resume 即删→秒杀，SecItemDelete 带 tombstone；DB 直改 cp/mv 均被 securityd 写回击败——见 §6 坑表） |
| `scripts/pb_anatomy.py` | 通用 protobuf 无 schema 解剖器 |
| `scripts/extract_register.py` | 注册链路 flows 提取 |
| `artifacts/flows_round{1,3,4,5}.json` | 四轮二进制 flows 存档（存量/半清/弹窗期/真首装） |
| `artifacts/kc_backup/` | keychain 全程快照（keychain-2.db 原件+mod+v3/v4/v5） |

## 5. 未逆清单（字段粒度）+ 下一步实验

1. **x-gorgon 15/328 边缘样本**（qs 488~1655B 混合、app_log 54966B body、user_profile 空 query 等）：query/body 截断与 cookie 段假设已证伪；怀疑特定 SDK 模块 PT20 变体。实验：hook PT20 组装点（dongchedi ea4aa3c 同族 RVA 需在 AwemeLS 重定位）。
2. **tc-data body 明文**（注册请求体 1574~1686B）：系统 CCCrypt 未命中（applog 内置加密）。实验：App 内静态符号扫描 EVP/自研 ttcrypt 入口（IDA 定位后 hook）。
3. **mssdk #4 指纹密文**（96~4976B）：火山 MobiSec 白盒。实验：同上静态定位。
4. **did 归因载体终局判别**（三选一）：
   - **换 IP 单变量**（成本最低）：手机切蜂窝 → clean_kc+清容器 → 注册 → 新 did⇒IP 参与归因 / 旧 did⇒纯指纹。⚠️ 蜂窝下 App 全量启动耗流量（CDN ~30MB）。
   - 阻断弹窗期票据下发（hook 断 zlink/gecko 加密响应）→ 看归因是否仍发生。
   - tc-data 明文拿到后直接找指纹字段（成本最高）。
5. **第4轮→第5轮 token 断链**：AAAWTH7 的确切下发源在加密响应内（zlink settings 类）。

## 6. 坑表（新增，可回写技能）

| 编码 | 现象 → 原因/规则 |
|---|---|
| KC-01 | `cp` 覆盖 keychain-2.db 后旧行复活 → killall(SIGTERM) 后 launchd 秒重启 securityd，退出时把内存行写回**同一 inode**。`mv`（换 inode）+ rm wal 亦失败（respawn 进程缓存/恢复）。**唯一有效：App 身份 SecItemDelete**（tombstone 语义），配 resume 即删+秒杀进程防重写 |
| KC-02 | keychain DB 的 svce/acct 列是密文（iOS 13+），agrp 明文 → 清理按 agrp 定位；agrp 从 entitlements keychain-access-groups 读（本 App=3JTPEA4UU7.SharedLogin，设备唯一字节 App） |
| RG-01 | "did 还原=服务器归因"结论需先排除删除失败 → rowid+cdat 对比是判别器（复活行 rowid/cdat 原样；新写入行不同） |
| RG-02 | 隐私弹窗期 App 并非静默：UGSDK/ttinstall 已做归因下发（加密响应），点同意前票据已入库 → 抓"真首装"必须把弹窗期流量一并采集分析 |
| H2-01 | 原始 jsonl 搜不到 x-tt-dt 等头值 → HPACK 霍夫曼；必须在 decode 层搜 |

## 8. 纯协议 e2e 战报（2026-08-28 深度轮）

### 8.1 实验矩阵（全部纯 Python 零设备，log.snssdk.com 直发）

| 实验 | 构造 | 响应 | 结论 |
|---|---|---|---|
| E1 全重放 | 旧头+旧body | 200 旧did | 无一次性校验 |
| E2 新签名 | 新时间戳五件套+旧body | 200 旧did | **头↔body 无绑定**（签名头可自由生成） |
| E3 | did=0+新cdid+**旧body** | 200 **旧did**+new_user=0 | **归因=body 画像** |
| E4 | did=0+新cdid+空body | 200 **did=0** | IP 不参与归因；空 body 不铸造 |
| E5 | JSON 明文 body | 200 did=0 | 明文直发证伪（服务器只走密文解析路径） |
| E6a/b/c | tc头+垃圾/全随机/截断 | 200 did=0 | **服务器解密验证 body** |

### 8.2 e2e 交付定级（准则三级）

1. **解析型（头部层面还原完成）**：签名六件套纯算（`awemels_sign.py`，stub 211/211、argus 328/328、gorgon 313/328）+ x-tt-dt 透传链——**注册请求的每一个头可离线生成**。
2. **绕过型（已通）**：`pure_protocol.py` E3——持有合法 body 时纯 Python 拿 200+did。依赖条件：合法 body 样本（含时效炸弹：画像内时间字段）。可用于"设备画像→did 归因查询"。
3. **止损型（完整新设备注册）**：缺口 = ① tc-data 加密（ttnet C++ 层，`74 63 05 10 00 00` 头构造点未定位——MOV #0x7463 搜索 37 命中均为日志字符串非协议头）② params 字典→protobuf 映射。**攻破后 = 任意画像批量注册新设备**。

### 8.3 DeviceRegister 明文字段表（本轮新交付，来自 hook `URLRequestWithURL:params:` 的 3395 字符完整 desc）

**header 域**：access/aid/app_language/app_name/app_region/app_version/auth_status=2/**boot_time**（系统启动时间，归因主特征之一）/cdid/channel/cpu_num=2/device_model/device_token/disk_total=127968497664/display_name/hardware_model=D111AP/idfa（全0）/ipv6_list（4 个 link-local，硬件特征）/is_jailbroken=0（level2 魔改下报 0，检测被绕过）/language/local_tz_name/mb_time/mem_total=3144810496/os/os_version/package/phone_name（sha 化）/region/resolution/sdk_version=265/timezone/tz_name/tz_offset/user_agent/**vendor_id=IDFV**
**custom 域**：app_language/build_number=381201/earphone_status=off/enterprise_user_type/filter_warn=0/**libra_client_experiments_info**（AB 实验层 14 条）/loc_switch/user_mode/user_period/web_ua
**magic_tag = ss_app_log**

**归因稳定特征**（双清不掉）：boot_time、IDFV、ipv6_list、disk/mem/cpu/hardware_model、phone_name。服务器以 body 画像匹配指纹库 → 归还旧 did（E3/E4/E6 四组对照排除 IP/cdid/query/签名头）。

### 8.4 GF 画像 SDK（TTInstallGFManager）解剖

- 采集维度：collectDB0:/DC0:path:/DM1:/DO0:path:/DR2:（五域）
- `swordData:` 输入 427B 明文 JSON（`{"app_name":"dou...:905678}`）→ 输出 base64 密文（Sword 加密）
- `encryptGFStringWithData:duration:errorMsg:key:` = JSON 组装器（`{"data","duration","errorMsg"}`），非加密本体
- dtrait：getHighRiskSecDtrait/getLowRiskSecDtrait → 注册请求 `encrypted_dtrait`
- hook 修复记录：objc_msgSend 为 variadic——isKindOfClass: 需三参独立 NativeFunction 声明（tc_plaintext_hook.js 已修）

## 7. 边界声明

- 版本锚点：AwemeLS 38.1.2 (rv 381201)；字节 TTNet XG 族（与 dongchedi 9.1.6 同源不同版本常量）
- 工作条件：本报告对拍样本来自单设备 4 轮采集（含 1 轮真双清首装）；换设备/IP 未覆盖
- 失效表现：App 升级（TTNet 版本变更）→ PT20 常量段可能再变（`01090904` → 检查法：本报告 gorgon 对拍器直接重跑即知）
- 声明：x-gorgon 95.4%、15 边缘样本与全部密文载荷明文未解——**不宣称全链还原完成**；当前形态=签名头解析型 + 载荷黑盒标注
