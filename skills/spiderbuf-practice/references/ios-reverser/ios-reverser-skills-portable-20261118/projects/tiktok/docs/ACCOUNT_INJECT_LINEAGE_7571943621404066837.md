# 账号参数注入与谱系分析 — uid 7571943621404066837

> TikTok iOS 43.8.0 (438034) @ iPhone9,4 / iOS 15.8.8 / Dopamine rootless
> 设备容器：`346B69C4-A23F-4084-BB03-37CC92C0E22E`（**真实活动容器**，非 metadata 指向的 55976ED6 空壳）
> 通道：frida 17.15.3 ← 127.0.0.1:27045 (coreservd 魔改) ← 主机 SSH 直连 PROXY_HOST:2222
> 时间：2026-10-12 (设备本地 PDT)
> 证据目录：`projects/tiktok/artifacts/r29x_*.json`、`account_inject/`、VNC 截图 `v*_*.png`

---

## 0. 结论速览

1. **注入已落地（可复现、已持久化）**：
   - **Cookies**：23 项 × 7 个域 = **161 条**写入 App 的 `NSHTTPCookieStorage`，App 自行落盘
     （`Library/Cookies/Cookies.binarycookies` 7,502→23,876 B，`sessionid` 出现 28 次、`msToken` 7 次，
     次轮启动 `cookies-before=161` 证明 App 已加载）。
   - **Keychain**：`MJ797D8U6F.com.chainlogin` 组 `svce=KeychainShareLogin`：
     `skg_tokens` ← **xTtToken 全文（365 B，读回逐字节一致）**；
     `TTInstallKeyChainService/kDeviceIDStorageKey` ← **`7686832501034173966`（读回一致）**。
2. **登录态 UI 尚未翻转**：App 冷启仍显示"注册 TikTok"页（读到了注入态但账号系统未采纳）。
   缺口研判：`skg_tokens` 的**真实结构**（从"裸串可读"推断应有封装）与/或一次真实登录生成的
   `account.historyLogin.data`（iCloud 同步项，`sync=true`）条目。**最稳补齐路径 = 用 account.json 凭据
   在 App 内走一次真实登录**（登录流会自行写入全部正确存储，同时产出黄金谱系证据）。
3. **安装形态**：第三方重签（fake-UUID 容器 `E5F6A7B8-…0001`、bundle 目录改名 `swiftMetalIO.app`、
   壳二进制 53 KB `TikTok` 链 `MusicallyCore.framework` + 注入 `libswiftMetalIODylib.dylib`(自家调试载荷,
   作者 Mac 路径 `/Users/jin/Desktop/TK43.8.0/…`) + `libcycript` + `RevealServer`）。
   **原装 entitlements = 全空**（`/var/jb/tmp/signall.sh` 用 `ldid -S` 重签 55 个 Mach-O，无 entitlements 文件）
   → keychain 全部 `-34018`。本任务已补签：`application-identifier=MJ797D8U6F.com.zhiliaoapp.musically`、
   `keychain-access-groups=[MJ797D8U6F.com.chainlogin, MJ797D8U6F.com.zhiliaoapp.musically, MJ797D8U6F.*]`、
   `get-task-allow`（主二进制本地备份 `/tmp/TikTok.stub.bak` + 还原副本）。
   **AppAttest 口径（2026-10-15）**：已保存的 entitlement XML 没有 `com.apple.developer.devicecheck.appattest-environment`。
   核对过 `artifacts/account_inject/tk_ent_full.xml` 与 `docs/archived-expanded-entitlements.xcent`，两份都无该键。
   该键只在 Info.plist：`artifacts/farm_info.plist` 与 `artifacts/stage/swiftMetalIO.app/Info.plist`，值为 `production`。
   它是 Info.plist 键，不是已保存的签名 entitlement。不要把旧叙述「补签加了 AppAttest=production」当成 entitlement 事实。
4. **"20 秒暴毙"现象**：多次外部 SIGKILL（无崩溃报告、libc exit 家族零触发、launchd/SB/RB/watchdog kill() 零命中），
   **07:18 设备侧环境变化（SpringBoard 重启后）自愈**：实例可存活 2 分钟+。据此判断该现象与"App 自杀"无关，
   属设备/环境侧状态（保留观察）。

---

## 1. 参数谱系（生产者 → 存储 → 消费者）

### 1.1 设备身份族
| 参数 | 生产者 | 存储（真机实测） | 消费者 |
|---|---|---|---|
| `device_id` 7686832501034173966 | 设备注册流程；农场由外部注入 | **Keychain** `svce=TTInstallKeyChainService / acct=kDeviceIDStorageKey`（回退服务同名）；文件面：`group.com.zhiliaoapp.shared.plist`、`Documents/mmkv/mmkv.default` | 全部请求参数 `device_id=`、X-Argus 载荷、注册/风控 |
| `iid/install_id` 7686833814371305223 | 同上 | cookies `install_id`（7 域）+ 同上文件面（本地旧值 7694653582310131469 即存于此） | 请求参数 `iid=`、签名载荷、x-tt-token 前缀无关 |
| `openudid` a7b4d26f… | 客户端生成 | 文件面（mmkv/plist）+ 请求参数 | 签名载荷 |
| `cdid` 7139EF48-… | 客户端生成（UUID） | 文件面 + keychain（kDeviceIDStorageKey 族） | 签名载荷 |
| `idfv` 9CA83401-… | 注入材料里的 device JSON（完整值在 `account.json`） | 与 cstr_watch URL 里的另一套 IDFV 不要合并 | 设备画像叙述 |

本表的 `7686832501034173966` 只是注入读回。注入读回 ≠ 服务端入库。登录 UI 仍未采纳（见 §0）。不要把它和 e2e URL、Argus 帧里的另外两套 `device_id` 合成一条。

### 1.1b 身份锚点不要合并（2026-10-15）

| 值 | 出现文件 | 来源 |
|---|---|---|
| `7691981895026853384` | `artifacts/r272_e2e_final_20261012_203306.json`；`artifacts/e2e_probe_20261009_205855.json`；`artifacts/e2e_probe_20261009_205757.json`；`artifacts/e2e_probe_20261009_205718.json`；`artifacts/fans_url.json` | URL（follower/list 的 `device_id=`） |
| `7686832501034173966` | `account.json`；本文；`docs/VM_PROGRESS.md` | 注入（account.json 的 device JSON；本文写 keychain 读回） |
| `7694653513917302285` | `docs/VM_PROGRESS.md`；`docs/ARGUS_ANALYSIS.md`；`scripts/tk_argus_pure_final.py`；`artifacts/cstr_watch_20261010_124136.json` | 帧字段（前三处是 protobuf/帧叙述或脚本常量）。cstr_watch 里该串也出现在 URL query |
| `F295BDA5-B2B5-4177-9AE5-A522072620B4` | `artifacts/cstr_watch_20261010_124136.json`（URL query `idfv=`）。`artifacts/tk_ssl_full_20261009_183548.json` 与 `artifacts/tk_ssl_full_20261009_190515.json`：未见 | URL |
| `9CA83401-A2E6-409A-8BF4-0BAFFF75F56B` | `account.json`。本文只写截断 `9CA83401-…` | 注入材料 |

同表亦见 `docs/SIGNATURE_LINEAGE.md` §7b。

设备身份读取顺序（实测）：`keychain(TTInstallKeyChainService/kDeviceIDStorageKey) → keychain(同名 svce 回退) → 文件面`。
注：原装安装两块 keychain 均为空（-25300），证明**当前身份走文件面**；本次注入已补 keychain 主位。

### 1.2 会话/凭据族（cookies，7 域 × 23 项）
域矩阵（App 自建共享域，写入其一 App 自行复制其余）：
`.tiktok.com / .tiktokv.com / .tiktokv.us / .tiktokv.eu / .tiktokw.us / .tiktokw.eu / .ttapis.com`

关键项谱系（生产者 → 存储 → 消费者）：
| cookie | 值（本次注入） | 角色 |
|---|---|---|
| `sessionid` / `sessionid_ss` / `sid_tt` | `210d0e11a5d19d4f4cdbcec9158524cb` | Passport 会话主凭据（SS/非 SS 双形态）；服务端鉴权 |
| `sid_guard` | `…%7C1789730483%7C15551999%7C…2027-03-17` | 会话有效期签名（签发时间+时长+到期） |
| `uid_tt` / `uid_tt_ss` | `0d4fb111…a0df` | 会话内 uid 摘要 |
| `msToken` | `ljOtNRED…qw==`（88B b64） | 风控签名令牌（TikTok 前端系）；**签名头消费者** |
| `passport_csrf_token(_default)` | `fe9d99b5…` | Passport CSRF |
| `d_ticket` | `205dd72b…` | 设备票据 |
| `odin_tt` | `6bbba374…1805`（128 hex） | 设备级匿名令牌 |
| `tt_session_tlb_tag` | `sttt%7C2%7CIQ0O…%3D` | 会话链 TLB 标记 |
| `multi_sids` | `7571943621404066837%3A210d…` | 多 SID 表（uid:sessionid） |
| `user_oec_info` | `0a530553…` | OEC 用户信息（hex 编码） |
| `cmpl_token` / `xTtCmplToken` | `AgQYAPOH…` | 合规令牌（同值双名） |
| `xTtToken` | `03210d0e…-3.0.1`（365B） | **X-Tt-Token 主令牌**（与 keychain `skg_tokens` 同源格式） |
| `tt_ticket_guard_has_set_public_key` | `1` | TicketGuard 公钥已置位（私钥缓存于 `Documents/mmkv/mmkv.default` 的 `kBDTGCachedReePrivateKey`） |
| `store-country-code(-src)` / `store-idc` / `tt-target-idc` | `tw / uid / alisg / alisg` | 区域/机房路由（账号=TW 农场侧） |

### 1.3 Keychain 服务全谱（实测访问矩阵）
| 服务 | 账号 | 组/属性 | 状态 | 含义 |
|---|---|---|---|---|
| `KeychainShareLogin` | `skg_tokens` | `MJ797D8U6F.com.chainlogin`, sync | **本次注入 ✅（365B 读回）** | **共享登录链令牌（X-Tt-Token）** |
| `KeychainShareLogin` | `skg_tt_version` | 同上 | 存在="43.8.0" | 链版本水位 |
| `KeychainShareLogin` | `skg_lemon8_version` | 同上 | 空 | Lemon8 同链预留 |
| `account.historyLogin.data` | `tiktok.account` | `pdmn=ck`, **`sync=true`（iCloud 同步项！）** | 存在 237B plist（读需带 sync） | **账号历史/登录账号表** |
| `TTInstallKeyChainService` | `kDeviceIDStorageKey` | pdmn=ck | **本次注入 ✅** | 设备 ID 主存储 |
| （同名回退）`kDeviceIDStorageKey` | 同名 | — | **本次注入 ✅** | 设备 ID 回退 |
| `kTikTok…`(截断) | `kSavedReinstall…dQueryKey` | pdmn=ak, gena=acct(29B) | 存在 436B plist | 重装检测 |
| `Security keys` | `TTKCrypto2_app_key_common/last_/0` | atag, kcls=2 | 空→App 自建 | 文件/DB 加密密钥 |
| `genp` | `bundleSeedID` | svce="" | 探测性删除(-25300) | 旧版种子 ID |
| `com.firebase.FIRInstallations.installations` | … | nleg=1 | 存在 1084B | Firebase 安装 |
| `com.tanmai.server.ly.v2` | 同名 | pdmn=ck | 空 | 探针类 SDK |

### 1.4 文件面（容器 346B69C4，205 文件/17 MB，持续活动）
- `Library/Cookies/Cookies.binarycookies`（本次注入落点，**App 自写**）
- `Library/Preferences/`：`group.com.zhiliaoapp.shared.plist`(身份)、`apm.Heimdallr.userdefaults.plist`、
  `com.hts.newBoot.stability.storage.plist`、`com.tanmai.server.ly.v2.plist`、AdSupport、FIRInstallations…
- `Documents/`：`Aweme.db(+wal)`、`_bdticketguard_document/`(空目录→TicketGuard 实存于 mmkv)、
  `_ttinstall_document/`(空目录)、`mmkv/mmkv.default`(`kBDTGCachedReePrivateKey`)、
  `TMP_ACCOUNT_LIST/CUSTOM_UUID`(32B hex)、`hasEnterHome.txt`、`server.json`、`tt_net_config.config`、`alog`、`pns`、`search_history`
- `Library/`：`Heimdallr`(APM)、`Jato`、`TouchPoint`、`TTMStrategyPlatform`、`TTKImitatorDB`、
  `.iphonems/mssdk/ov/`(阿里 mssdk 指纹)、`Saved Application State/`、`HTTPStorages/`

### 1.5 请求签名头（前序工作沉淀，本设备已 live 验证）
`X-Gorgon / X-Khronos / X-Argus / X-Ladon`：生产者=`MusicallyCore`（TTNetworkManager
`addSecurityFactorBlock`，本会话 oracle 可离线复用）；消费者=全部 `tiktokv.*` API；
载荷内嵌 `device_id/iid/openudid/cdid`+`khronos`。`X-Ladon` 已纯算落库
（`tk_ladon_pure_final.py`，h32=PLAIN⊕KS，24/24+表外 3/3）。`X-Cylons`：18B=[2B‖16B] 信封、服务端配置门控。

---

## 2. 透析值对照（注入值 ⇄ 设备读回）

| 参数 | account.json 注入值（截断） | 设备读回（实测） | 判定 |
|---|---|---|---|
| sessionid | `210d0e11…524cb` | binarycookies ×28 命中 | ✅ |
| msToken | `ljOtNRED…qw==` | ×7 域命中 | ✅ |
| install_id | `7686833814371305223` | cookie 已换（原 7694653…） | ✅ |
| xTtToken | `03210d0e…-3.0.1` | keychain `skg_tokens` 365B 逐字节一致 | ✅ |
| device_id | `7686832501034173966` | keychain `kDeviceIDStorageKey`=19B 原文一致 | ✅ |
| odin_tt | `6bbba374…` | cookie 已换 | ✅ |
| 区域 | tw/alisg/alisg | cookie 已换（原 us/useast5/8） | ✅ |
| 其余 15 项 | （表 1.2） | 落入 7 域 | ✅ |

**注入方法学（可复现）**：
- 前提修复：`ldid -S` 补签 MJ797D8U6F 组系 entitlements（否则 keychain 全 -34018）。
- cookies：attach 后 `NSHTTPCookieStorage.setCookie:`（`cookieWithProperties:`，含 Expires≈2030、Version=0）。
- keychain：`SecItemAdd/Update`。**三个坑**：①查询键=短码（`class/svce/acct/agrp/pdmn/m_Limit/r_Data/v_Data`）；
  ②`r_Data`/`r_Attributes` 必须 **NSNumber/CFBoolean**（传字符串→`-50`）；
  ③`v_Data` 必须 **NSData**（`dataWithBytes:length:`）；④读取 `account.historyLogin.data` 需带 `sync=true`。
- 脚本：`hooks/tk_r293_inject2.js`（注入）、`scripts/tk_attach_run.py`（通用 attach 运行器）、
  `hooks/tk_r289_kcprobe.js`（keychain 观察）、`hooks/tk_r294_kcread.js`（读法矩阵）。

---

## 3. 未决项与建议

1. **登录态采纳**：Ad ② 缺 `skg_tokens` 真实结构 / 账号表条目。
   建议顺序：a) 在 App 内用 `user6672635828549 / IHSgej308*`（account.json `name_pwd`）走一次**邮箱/用户名+密码登录**
   （VNC 已可精确点击/输入；风险=可能触发人机校验）；b) 登录瞬间挂 `tk_r289_kcprobe.js` 抓
   `skg_tokens`/`account.historyLogin.data` 的**真实写入形状**（谱系黄金证据）；c) 按形状构造注入器固化。
2. **"20s 暴毙"监测**：07:18 后未复现（存活 2min+）。若再现，优先核对：SpringBoard 会话状态、
   非 Apple 常驻进程（AwemeLS/discover/TrollVNC 家族）、launchd `__kill(-pgid,15)` 会话清理日志。
3. **农场流水线建议**：`signall.sh` 升级为携带 entitlements 的 `ldid -S<ent>`（至少
   `application-identifier + keychain-access-groups(MJ797D8U6F.chainlogin + MJ797D8U6F.*)`），
   否则每台设备 keychain 全废、登录链无法落地。
4. **容器指向**：安装后 metadata 指向的容器（55976ED6）与实际活动容器（346B69C4）错位，
   注入/取证必须以**运行时 `NSHomeDirectory`/IO 探针**为准（本次已用 `tk_r289` IO 探针定位）。

---

## 4. 证据索引
- 注入：`artifacts/r290_*.json`（首注 161 cookies + -50 归因）、`r293_*.json`（**全绿：3 项 keychain st=0**）、
  `r297_*.json`（读回 365B/19B 一致）
- 谱系：`r289_kcprobe_*.json`（keychain 访问矩阵 + IO 路径）、`r294_*.json`（读法矩阵；skg_tt_version=43.8.0）
- 容器：`Cookies.binarycookies.baseline`（注入前基线与解析）、`kcpeek_0831.db`/`kcwork_v5.db`（旧 keychain 工作副本）
- 视觉：`vT/vF/vW/vX/vY/vZ_*.png`（注册页、生日页、FB 授权弹窗、桌面态）;`vO_*.png` 等
- 设备形态：`binary_analysis/swiftMetalIO_TikTok_stub`（壳 Mach-O 解析）、`libswiftMetalIODylib.dylib`（注入载荷）
- 击杀排查：`r285/r288/r296/r296b_*.json` + 设备侧 `/var/jb/tmp/mcload/`（自建 oracle 遗迹，已清）
- 复现入口：`scripts/tk_attach_run.py`、`tools/vnc_min.py`、`tools/vnc_seq.py`

---

## 附录A：App 内真实登录尝试记录（2026-10-12 07:25–07:30 PDT）

- **已走过的步骤**（VNC 精确坐标）：注册页 →「已有账号？登录」(732,2104) → 邮箱/用户名页签(905,247)
  → 输入行(619,573) → 键入用户名（**数字键位验证通过**；手机页签数字符被输入框过滤，切页签后可入）
  →「继续」(619,1405)。
- **每次窗口在 25–36 秒处被外部击杀打断**（进程消失回桌面），未能到达密码页提交。
  最后一次（r288c 实验）**已武装全部 10 个退出钩 + exit/_exit/abort no-op 拦截**：
  交互期捕获的全是 `syscall` 噪音（csops/csops_audittoken/`access`，来自 systemhook/ImageIO/RevealServer/AAWEBootChecker 的正常调用），
  **无任何 exit/kill/abort/task_terminate 触发、无 EXIT-BLOCKED** ⇒ **死亡=外部信号，非 App 自杀**（排除反欺诈自退假说）。
- **待命名杀手画像**（供后续排查）：仅在大交互/活动窗口出现（空闲态可活 2min+）；
  不经 launchd/SB/RB/watchdog 的 kill()；无瞬时子进程；无崩溃报告；交互相关性 vs 空闲存活差 = 判定关键。
- **一键脚本**：`tools/tk_login_chain.sh [用户名] [密码]`（默认 account.json 的 name_pwd 组合）。
  设备进入"长窗口"状态（参见主文档 §3.2）时直接跑；窗口足够时 35 秒内闭环。
- **登录成功后要抓的证据**（下一轮）：`hooks/tk_r298_chainwrite.js`（已含 SecItemUpdate attrs 的 v_Data base64 提取）
  将给出 `skg_tokens`/`account.historyLogin.data` 的**真实写入形状**，据此回填注入器即可免登录取态。
