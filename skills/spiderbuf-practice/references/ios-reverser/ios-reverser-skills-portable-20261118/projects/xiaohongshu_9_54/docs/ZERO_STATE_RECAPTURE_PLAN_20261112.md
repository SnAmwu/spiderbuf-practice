# XHS 9.54 零态重采与“同意保留”计划（2026-11-12）

状态：**只读调查 + 计划文档。本文所有删除/写入命令均未执行。**
目标：在 iPhone 7 Plus / iOS 15.8.8 / `com.xingin.discover` 9.54（build 9540813）上，得到一次可复现的“真零态首启动”，并在 **spawn 阶段**同步抓 MUA init/envelope + 全链路；尽量保留隐私同意状态，减少人工点击。
判官：服务端业务语义（`register/activate/profile` 的 `result=0/code=0` 与真源字段），不是 HTTP 200。
版本锚点：App 9.54 / build 9540813；Data 容器 `2DF9DD49-EAEC-4982-BDC1-A123173823A0`；AppGroup `238441BF-D16E-481C-8533-8B19CA87961A`（`group.com.xingin.discover`）；keychain agrp `6E5E8VY4L7.app.share`。

> 相关历史：`docs/GOLDEN_ZERO_CHAIN_20261112.md`（2142 零态全链）、`docs/DYNAMIC_CHAIN_9_54.md` §14（隐私门实测矩阵）、`docs/FINAL_DELIVERY_9_54.md` §11（真零态/恢复）。

---

## 0. 先看结论

1. **只恢复 `com.xy.consent.plist` 不能保留同意**。本次调查期间（06:32 PST）该文件被恢复为旧的 GRANTED 记录，06:33 冷启动后 App 仍停在 `XYAuthPrivacyViewController`，KV 中 `XYAuthPrivacyAgent_AlignedKey=false`。这是现场 A 级反例，与 2026-11-07 H3 试验（弹窗仍在、plist 不被重写）一致。
2. **真正的启动门是 KV 门控状态**：`XYStorageCoreRoot` 内的 `XYAuthPrivacyAgent_AlignedKey` / `XYAuthPrivacyAgent_AlertShowedKey` / `XYLocalPrivacyVersion`；对外入口是 `XYRootVCLaunchItem +hasNotAgreedPrivacy`，内部判定是 `XYAuthPrivacyAgent +stillNeedShowPrivacyAlert`（见 §3 静态锚点）。`com.xy.consent.plist` 是 ConsentSDK 的同意记录，不是启动门。
3. **Keychain 组删除不会伤到同意**：现有 dump 的 15 项里没有 consent/privacy service；`com.xy.consent.plist` 是普通 plist。按 agrp `6E5E8VY4L7.app.share` 删除只影响 XHS 家族条目，不影响其它 App。
4. **当前设备已经是“新一次零态”**：06:33:18 PST 首启，容器 82 文件、Group 2 文件、keychain 组 3 项（cdat 全部 06:33），新 uuid `77998142-80F5-47C7-9B7B-83B31820E02E`；prefs 无 `ti.store.gid` / `uniform_id` / `ragnarok.com.user`，`Current_XYAUUser` 不存在。App pid 67482 处于 `Ts`（挂起），停在隐私弹窗。
5. **现在不要点“同意”**：当前没有 capture hook 在跑，点了会白白消耗这次新设备身份。要么按 §7 起 capture 后再点，要么按 §5 重新 wipe 后起 spawn capture 再点。
6. **已证实的同意通过方式只有“人工点一次红色同意按钮”**（详见 §6/§10）；自动点按、ConsentSDK `acceptAll`、只写 consent plist 在 9.54 上均已实测失败或无效。

---

## 1. 当前实况（只读观测，时间均为设备本地 PST）

| 项 | 值 |
|---|---|
| App | `com.xingin.discover`，bundle 路径 `/var/containers/Bundle/Application/AFFE974C-F539-44E3-89A7-A6AF0A96D6B4/discover.app` |
| pid / 状态 | 67482 / `Ts`（挂起；调查开始时曾为 64977，App 在 06:30 左右重启过） |
| 首启时间 | `KAppFirstLaunchTime = 2026-11-12 14:33:18 UTC`（06:33:18 PST）；`ti.store.first_launch_time=1794493998418` |
| 当前 VC | `kXYLaunchSafeMode_lastViewController = XYAlertController`；`ragnarok.com.extra = {"__ragnarok_transaction":"XYAuthPrivacyViewController"}` → **隐私弹窗** |
| 当前身份 | 仅 KV 中 uuid `77998142-80F5-47C7-9B7B-83B31820E02E`；无 gid/u/sid/did/Current_XYAUUser |
| 文件计数 | Data 容器 82 files；AppGroup 2 files（metadata + `group.com.xingin.discover.plist` 122B） |
| Keychain | agrp 组 3 项 genp，`cdat/mdat` 均 ≈ 1794493998（06:33）；无 inet/cert/key；sync=0 |
| 同意 | `com.xy.consent.plist` 429B，mtime 06:32，内容为**旧**记录（timestamp 1794491089822，anonymousId `5017F533-40B9-478B-8CAD-CA1FFDEFA88F`）；`AlignedKey=false` → 未过门 |

当前关键文件（现态）：

```
$C/Library/Preferences/com.xingin.discover.plist                 1791B  06:33
$C/Library/Preferences/com.xy.consent.plist                      429B   06:32（旧内容被恢复）
$C/Documents/XYStorageCoreRoot/Common/storage.common.kv.important/KVPairs/specialCharacter/240c3302b7afe2029287c3b62c84a88d
                                                                 16384B 06:33（uuid=77998142…，AlignedKey=false）
$C/Documents/XYStorageCoreRoot/Common/XYStorageDefaultCenter/KVPairs/specialCharacter/90cd51cc306fbe42744f71dca135e71e
                                                                 16384B 06:33（AlertShowedKey=true；无 XYLocalPrivacyVersion）
$G/Library/Preferences/group.com.xingin.discover.plist           122B   06:33
```

> 注意：调查期间设备状态发生了两次变化（06:25 → 06:33），本文件中的“旧态尺寸”是 05:44–06:27 快照，现态以 06:33 后为准。所有本地留证在 `artifacts/zero_state_inventory_20261112/`。

---

## 2. 身份承载文件清单（旧态快照 05:44–06:27，现已被 06:33 重置）

| 路径 | 旧态（size / mtime） | 身份字段（实测） | 现态 |
|---|---|---|---|
| `Documents/Current_XYAUUser` | 3920B / 06:25 | `userid=6af5c2d10000000005005404`；`sessionid=session.1794491089865036833491`；`user_token=3e4ac6e439d17d1e30540390abbf703e`；guest=true | 已删除 |
| `Library/Preferences/com.xingin.discover.plist` | 13496B / 06:25 | `ti.store.gid=7f72e10f…4b03`；`ti.store.uniform_id=0000000080d0f505023463df0290d07a2fd8ae1a`；`ti.store.local_id=761113fd…`；`ragnarok.com.user={id,device:0DAAC7DE-42CA-410F-AE99-0399FEA49FB1}`；`com.apple.DC.AppAttestAppUUID=33E469DD-7653-4F81-907C-BE1297C632DA`；`com.tinysdk.store.tiny_app_attest_key_id=Yd1XkDh2yLV8BSer86ymI85ycTcGsuzbi6Jjlki9Gtg=`；`com.xhs.XYJavaScriptKit.activation.installationUUID.v1=4911240E-…`；`hasLoggedInBefore=True` | 1791B，身份字段全无 |
| `Library/Preferences/com.xy.consent.plist` | 429B / 05:44 | `xy_consent_data` / `xy_consent_pending`（见 §3） | 429B / 06:32（旧内容被恢复） |
| `Documents/XYCK_DEFAULT_KV` (+`-wal`,`-shm`) | 4096B / `-wal` 370832B / 06:25 | SQLite `kv_store` 10 行；`kPersonalizationStatusKey6af5c2d1…`、`kAdsPersonalizationStatusKey6af5c2d1…` 等；未见 did/gid | 4096B / `-wal` 12392B |
| `Documents/XYStorageCoreRoot/Common/storage.common.kv.important/KVPairs/specialCharacter/240c3302…` (+`.crc`) | 16384B / 05:30 | `com.xywareinfo.uuid.keychain.servicename=0DAAC7DE-…`；`XYAuthPrivacyAgent_AlignedKey` false→true 两条；`com.xywareinfo.cur.xyoneidentity.keychain.servicename` 归档含 `source=1, create_time, did=87c4d05aac60f0e5ccb13b6448813bad` | 16384B；uuid=`77998142-…`；AlignedKey=false；无 xyoneidentity |
| `Documents/XYStorageCoreRoot/Common/XYStorageDefaultCenter/KVPairs/specialCharacter/90cd51cc…` (+`.crc`) | 65536B / 05:30 | `XYAuthPrivacyAgent_AlertShowedKey=1`；`XYLocalPrivacyVersion="20261112"`；`infra.configCenter.appVersionKey=9.54`；`XYSessionManager-firstTime`；计数器 | 16384B；仅 AlertShowedKey=true |
| `Documents/mmkv/rb_persist` (+`.crc`) | 16384B / 05:44 | MMKV 类 KV；未完全解析，随容器整删 | 目录已重建 |
| `Library/Cookies/Cookies.binarycookies` | 1831B / 06:26 | `acw_tc`（xhscdn/edith/fe 等）；另有 kuaishou/douyin 域 cookie；无 XHS session cookie | 已删除/重建 |
| `Library/HTTPStorages/com.xingin.discover/httpstorages.sqlite` (+`-wal` 70072B) | 4096B / 05:30 | URL/cookie 元数据 | 已删除 |
| `Library/Caches/com.xingin.discover/Cache.db` (+`-wal` 2.8MB) | 53248B / 05:30 | 网络响应缓存（可能含 auth 响应） | 已删除 |
| `Library/Caches/com.xingin.emitter/*.db` | 282624B 等 / 06:31 | 埋点队列，身份密度高 | 已删除 |
| `Library/Application Support/setting.document.cache/manifest.sqlite` (+`-wal`) | 4096B / 05:44 | 配置文档缓存 | 已删除 |
| `Library/TYRZSDK/SDKCONFIG` | 538B / 05:44 | CMCC 一键登录 SDK 配置（quick_login_iOS_9.6.5；CLOSE_CERT_VERIFY=1） | 已删除 |
| `Library/WorldSnakeDownloads/3B67E4CA-A6DD-46FC-A9F9-916CACD4C542/…` | 7.96MB / 06:15 | 下载资源，目录名含 UUID；按整容器删除 | 已删除 |
| `Documents/XYAvoidCrashCache/lastSessionIdFileName` | 32B | `C51CDCF29F3F470182E16D7736162E70`（session id） | 已删除 |
| `Library/ric_gray/guard.json` | 79B | `{"launch":"4231725627-3974092234",...}`（本地 guard） | 已删除 |
| `Library/Preferences/com.cmcc.unique.id.plist` | 366B / 05:44 | NSKeyedArchiver 字符串 `1bb06be6db37d34070a2fe96234035ce`（运营商 ID，非 XHS did） | 已删除 |
| `Library/Preferences/com.apple.AdSupport.plist` | 110B / 06:25 | IDFA（全零，未授权 ATT） | 已删除 |
| `Library/Preferences/XYGuestGeoBootstrap.plist` | 148B / 05:44 | `guest_region_record`（hasProbedEver=true） | 已删除/重建 |
| `Documents/httpdns.sqlite` | 16384B | HttpDNS IP 缓存，无身份 | 已删除 |
| `Documents/redmp/default_xhsa_db_name.sqlite` | 12288B | `mp_metainfo` 0 行 | 已删除 |
| `Documents/ship_root_v2/ship_v2.plist` | 182B | 空数组 | 已删除 |
| `Documents/mars/server_pub_key/defaultserver_key.pub` | 95B | 静态公钥 | 已删除 |
| `Documents/logFileV2/*.log` | 1MB ×2 | 运行日志（身份密度高） | 已删除 |
| `Library/Preferences/XYLaunchManager_Experiments.plist` | 14707B / 06:15 | 实验配置（含通用 privacy 字符串，非同意状态） | 509B |
| Group `LiveShopping/refresh.json` | 315B / 05:44 | `account_revision` UUID、`reason=accountChanged`；身份邻接 | 已删除 |

Keychain（2026-11-07 全量 dump，15 项，agrp 均为 `6E5E8VY4L7.app.share`）：

| service | account | 值/含义 |
|---|---|---|
| `com.xywareinfo.uuid.keychain.servicename` | — | NSKeyedArchiver UUID（旧 `0F516E41-…`；本次旧态 `0DAAC7DE-…`；现态 `77998142-…`） |
| `com.xywareinfo.growthInfo.keychain.servicename` | `device_id` / `gid` / `user_id` / `idfv` / `idfa` / `ip` | 各项 `{lastId,lastTs}` JSON；gid 即 56hex |
| `com.tiny.info` | `com.tiny.info` | 归档 dict `{"com.xingin.discover": <gid 56hex>}` |
| `com.xinying.kysvc.tk` | `xy_sc_sh_tk_k` / `xy_sc_sh_tk` / `xy_sc_sh_ssk` | shield kid / session token / SSK |
| `com.xywareinfo.cur.xyoneidentity.keychain.servicename` | 同名 | 归档 dict `{source, create_time, did}`（did 32hex） |
| `group.com.xingin.discover.appsflyer.keychain` | `KCAppsFlyerRICounter` | 计数器 |
| `com.XYAuthFlowKit.recover.keychain.servicename` | — | 账号恢复 `{userId,name,avatarUrl,refreshToken}`（登录态才有） |
| `[key]` 类 1 项 | — | 疑似 App Attest/设备密钥（pdmn=ak；原始 DB 中 agrp 未显示为 XHS 组） |
| App Attest | — | prefs `com.apple.DC.AppAttestAppUUID` + `com.tinysdk.store.tiny_app_attest_key_id`；SE 私钥不可导出、可能位于组外，组删除不保证清除 |

现态 keychain：只有 3 项 genp（cdat/mdat 均 06:33，`pdmn` 为 `ck`/`ak`），其余旧项已随 06:32–06:33 的 wipe 消失。**这证明上一轮 wipe 已覆盖 keychain 组。**

---

## 3. 同意状态文件、键名与门证据

### 3.1 发现的同意文件/键

| 位置 | 键 | 值（旧态/现态） | 作用 |
|---|---|---|---|
| `$C/Library/Preferences/com.xy.consent.plist` | `xy_consent_data` | JSON bytes：`{"anonymousId":"5017F533-…","privacyFramework":"","consentItems":{"FIRST_BOOT_PRIVACY_POLICY":{"status":"GRANTED","consentVersion":"","timestamp":1794491089822}}}` | ConsentSDK 同意记录（首启目的） |
| 同上 | `xy_consent_pending` | JSON bytes：`[{"status":"GRANTED","timestamp":1794491089826,"anonymousId":"5017F533-…","purposeId":"FIRST_BOOT_PRIVACY_POLICY"}]` | 待上传队列 |
| `$C/Documents/XYStorageCoreRoot/Common/storage.common.kv.important/KVPairs/specialCharacter/240c3302…` | `XYAuthPrivacyAgent_AlignedKey` | 旧态：false→true 两代；现态：false | **启动门真实状态** |
| `$C/Documents/XYStorageCoreRoot/Common/storage.common.kv.important/KVPairs/specialCharacter/240c3302…` | `com.xywareinfo.uuid.keychain.servicename` | 旧 `0DAAC7DE-…`；现 `77998142-…` | 设备 uuid（身份，不能保留） |
| `$C/Documents/XYStorageCoreRoot/Common/storage.common.kv.important/KVPairs/specialCharacter/240c3302…` | `com.xywareinfo.cur.xyoneidentity.keychain.servicename` | 旧态归档含 `did=87c4d05aac60f0e5ccb13b6448813bad` | did 缓存（身份，不能保留） |
| `$C/Documents/XYStorageCoreRoot/Common/XYStorageDefaultCenter/KVPairs/specialCharacter/90cd51cc…` | `XYAuthPrivacyAgent_AlertShowedKey` | 旧态=1；现态=1 | 弹窗已展示标志 |
| 同上 | `XYLocalPrivacyVersion` | 旧态字符串 `"20261112"`；现态不存在 | 本地隐私版本（决定是否需要重新同意） |
| 同上 | `infra.configCenter.appVersionKey` | `"9.54"` | 版本 |
| Group `group.com.xingin.discover.plist` | — | 无 consent/privacy 键（旧态仅 widget/shield/session 键） | 不含同意状态 |
| Keychain agrp 组 | — | 15 项 dump 中无 consent/privacy service | 同意不在 keychain |

### 3.2 静态锚点（`headers/objc_methods.tsv` / `headers/objc_classes_full.txt`）

- `XYAuthPrivacyAgent +stillNeedShowPrivacyAlert`（imp `0x1000f42b0`）——是否仍需弹窗。
- `XYAuthPrivacyAgent +alignedStatus`（`0x100049cdc`）/ `+pureAlignedStatus`（`0x10441412c`）/ `+setAlignedStatus:`（`0x104413b48`）。
- `XYAuthPrivacyAgent +alertShowed`（`0x1000f42ec`）/ `+setAlertShowed:`（`0x1044141b8`）。
- `XYAuthPrivacyAgent +confirmAgreementFrom:andPageName:`（`0x104411dc0`）；`+secondReducedConfirmFrom:firstAlert:pageName:needRefresh:configPrivacyVersion:`（`0x104412f10`）；`+runBlockOnPrivacyConfirmed:`（`0x10004ee90`）。
- `XYRootVCLaunchItem +hasNotAgreedPrivacy`（va `0x1137305a0`，imp `0x1000f4234`）；`XYPrivacyMonitorLaunchItem +hasNotAgreedPrivacy`（`0x1042ca440`）。
- `PMFilePath +agreementRecordFilePath`（imp `0x1026ca7fc`）——门内部读取的“同意记录文件”路径，具体文件名尚未解析（§12）。
- `XHSPGPrivacyAgreementHolder +state/+setAgreed:/+isRejected`；`XHSPGPrivacyAgreementPersistence +defaults/+initStateWithSeed:`。

### 3.3 现场 A/B（为什么“只保留 consent plist”不成立）

- 06:32：`com.xy.consent.plist` 被恢复为 05:44 的旧 GRANTED 记录（mtime 06:32，内容 timestamp 仍 1794491089822）。
- 06:33:18：App 冷启动（新 uuid、新 prefs）。
- 结果：`ragnarok.com.extra=XYAuthPrivacyViewController`，`AlignedKey=false` → 弹窗仍在。
- 历史对照（2026-11-07）：预置 H3 consent plist → 弹窗仍在、plist 不被重写；`acceptAll`/`pushToNext` 均不写 consentItems。
- 结论：**consent plist 不是门；KV 门控状态被容器 wipe 掉，必须另行处理。**

---

## 4. 备份（执行前，先读后写）

设备端临时目录：`/var/jb/tmp/xhs_zero_<TS>/`；主机落点：`F:/ProBlemObjectSet/ios_reverser_opus/projects/xiaohongshu_9_54/artifacts/zero_state_backup_<TS>/`。
以下命令只读/打包，不改 App 状态：

```sh
C=/private/var/mobile/Containers/Data/Application/2DF9DD49-EAEC-4982-BDC1-A123173823A0
G=/private/var/mobile/Containers/Shared/AppGroup/238441BF-D16E-481C-8533-8B19CA87961A
TS=$(date +%Y%m%d_%H%M%S)
BD=/var/jb/tmp/xhs_zero_$TS
mkdir -p "$BD" || exit 1
tar -cf "$BD/data.tar"  -C /private/var/mobile/Containers/Data/Application 2DF9DD49-EAEC-4982-BDC1-A123173823A0
tar -cf "$BD/group.tar" -C /private/var/mobile/Containers/Shared/AppGroup   238441BF-D16E-481C-8533-8B19CA87961A
cp -p "$C/Library/Preferences/com.xy.consent.plist"                  "$BD/consent.plist"
cp -p "$C/Library/Preferences/com.xingin.discover.plist"             "$BD/com.xingin.discover.plist"
cp -p "$G/Library/Preferences/group.com.xingin.discover.plist"       "$BD/group.com.xingin.discover.plist"
cp -p /var/Keychains/keychain-2.db     "$BD/keychain-2.db"
cp -p /var/Keychains/keychain-2.db-wal "$BD/keychain-2.db-wal" 2>/dev/null || true
cp -p /var/Keychains/keychain-2.db-shm "$BD/keychain-2.db-shm" 2>/dev/null || true
ls -l "$BD"
echo "TS=$TS"
```

主机拉取（用上一步 echo 的 TS）：

```text
ios_pull /var/jb/tmp/xhs_zero_<TS>/data.tar            -> .../artifacts/zero_state_backup_<TS>/data.tar
ios_pull /var/jb/tmp/xhs_zero_<TS>/group.tar           -> .../artifacts/zero_state_backup_<TS>/group.tar
ios_pull /var/jb/tmp/xhs_zero_<TS>/consent.plist       -> .../artifacts/zero_state_backup_<TS>/consent.plist
ios_pull /var/jb/tmp/xhs_zero_<TS>/com.xingin.discover.plist -> ...
ios_pull /var/jb/tmp/xhs_zero_<TS>/group.com.xingin.discover.plist -> ...
ios_pull /var/jb/tmp/xhs_zero_<TS>/keychain-2.db*      -> ...
```

Keychain 运行时 dump（可回放备份；**raw keychain-2.db 仅供取证，不能直接 restore**）：
- 方法：复制 `hooks/xhs954_state_wipe.js` 到本地临时 hook，把 `PHASE='delete'` 改为 `PHASE='dump'`（只改本地文件，不写设备），然后：
```sh
IOS_DEVICE_UDID=<设备UDID> .venv/Scripts/python.exe \
  projects/xiaohongshu_9_54/scripts/dyn/xhs954_capture.py \
  --mode spawn --bundle com.xingin.discover \
  --js <本地 dump hook>.js --hold 30 \
  --out projects/xiaohongshu_9_54/capture/kc_dump_before_zero_<TS>.jsonl
```
- 回放：`hooks/xhs954_restore.js`（2026-11-07 实测 15/15 成功，见 `DYNAMIC_CHAIN_9_54.md` §14.6）。

---

## 5. 抹除（执行前必须获得用户对“终止 App”的明确同意；本文未执行）

### 5.1 终止 App（用户批准后）

```sh
# 先确认进程；正常做法是从多任务界面划掉 App。
ps -A -o pid,etime,stat,comm | grep 'discover.app/discover' || true
# 如获批准，可用：
# kill <pid>            # 或 launchctl kill SIGKILL system/<label>（本项目未验证 label）
```

### 5.2 数据容器 + App Group（保留 metadata plist）

```sh
C=/private/var/mobile/Containers/Data/Application/2DF9DD49-EAEC-4982-BDC1-A123173823A0
G=/private/var/mobile/Containers/Shared/AppGroup/238441BF-D16E-481C-8533-8B19CA87961A
find "$C" -mindepth 1 -maxdepth 1 ! -name '.com.apple.mobile_container_manager.metadata.plist' -exec rm -rf {} +
find "$G" -mindepth 1 -maxdepth 1 ! -name '.com.apple.mobile_container_manager.metadata.plist' -exec rm -rf {} +
# 只修复内容的所有者；不要动 metadata plist（root:mobile）
find "$C" -mindepth 1 -maxdepth 1 ! -name '.com.apple.mobile_container_manager.metadata.plist' -exec chown -R mobile:mobile {} +
find "$G" -mindepth 1 -maxdepth 1 ! -name '.com.apple.mobile_container_manager.metadata.plist' -exec chown -R mobile:mobile {} +
ls -ld "$C" "$G"
find "$C" -type f | wc -l     # 期望 0
find "$G" -type f | wc -l     # 期望 1（metadata）
```

### 5.3 系统级缓存/快照（App 沙箱外，谨慎但可逆性低；均为可再生缓存）

```sh
rm -rf /var/mobile/Library/Caches/com.xingin.discover*
rm -f  /var/mobile/Library/Preferences/com.xingin.discover.plist
rm -rf "/var/mobile/Library/SplashBoard/Snapshots/com.xingin.discover - {DEFAULT GROUP}"
```

### 5.4 Keychain 组（normal + synchronizable）

现态实测：agrp 组 3 项 genp、sync=0；inet/cert/key 0 项。推荐用**spawn 后不 resume** 的删除，避免 App 初始化后重建条目：

```sh
# 方案 A（首选，未在本机验证 SecItemDelete 在 suspend 态是否可用）：
IOS_DEVICE_UDID=<设备UDID> .venv/Scripts/python.exe - <<'PY'
import sys, time, json
sys.path.insert(0, r"F:\ProBlemObjectSet\ios_reverser_opus")
from connect import get_modded_device
dev = get_modded_device()
pid = dev.spawn(["com.xingin.discover"])
sess = dev.attach(pid)
src = open(r"F:/ProBlemObjectSet/ios_reverser_opus/projects/xiaohongshu_9_54/hooks/_kc_del_all_exit.js", encoding="utf-8").read()
sc = sess.create_script(src)
sc.on("message", lambda m, d: print(json.dumps(m, ensure_ascii=False)))
sc.load()
time.sleep(2)          # hook 内部 delete 后 300ms exit(0)；不要 dev.resume
try: sess.detach()
except Exception: pass
PY
```

```sh
# 方案 B（回退，已验证可跑）：spawn → resume → 1.5s → load 删除 hook → 1s → 结束
# 风险：App 在 1.5s 内可能重建条目；删除后 300ms 内也可能重建。需在删除后再拉一次 DB 确认。
IOS_DEVICE_UDID=<设备UDID> .venv/Scripts/python.exe \
  projects/xiaohongshu_9_54/scripts/dyn/keychain_identity_wipe.py --seconds 4
# 注意：该脚本用 _kc_del_identity_sources.js，只删 uuid/growthInfo/tiny/xyoneidentity，
# 不删 kysvc.tk（ssk/token）。全类删除请用 _kc_del_all_exit.js。
```

`_kc_del_all_exit.js` 覆盖：`kSecClassGenericPassword / InternetPassword / Key / Certificate` ×（不带 sync / 带 `kSecAttrSynchronizable=true`），全部 Query 都带 `kSecAttrAccessGroup=6E5E8VY4L7.app.share`。**不要做无 group 过滤的 SecItemDelete**。

### 5.5 抹除后验证（不启动 App）

```sh
# 主机侧只读快照（securityd 的 WAL 必须一起拉）
ios_pull /var/Keychains/keychain-2.db     -> .../keychain-2.postwipe.db
ios_pull /var/Keychains/keychain-2.db-wal -> .../keychain-2.postwipe.db-wal
ios_pull /var/Keychains/keychain-2.db-shm -> .../keychain-2.postwipe.db-shm
# 本地 sqlite（mode=ro）：
#   select agrp,sync,count(*) from genp  where agrp='6E5E8VY4L7.app.share' group by agrp,sync;  -- 期望 0
#   select agrp,sync,count(*) from inet  where agrp='6E5E8VY4L7.app.share' group by agrp,sync;  -- 期望 0
#   select agrp,sync,count(*) from keys  where agrp='6E5E8VY4L7.app.share' group by agrp,sync;  -- 期望 0
#   select agrp,sync,count(*) from cert  where agrp='6E5E8VY4L7.app.share' group by agrp,sync;  -- 期望 0
```

---

## 6. 同意保留选项（按可行性排序）

### 选项 A（唯一已证实）：人工点一次红色“同意”

- 截图证据：`artifacts/fullzero_screen1.png`（1242×2208 = 414×736 pt @3x）——“个人信息保护提示”，红色“同意”按钮中心约 **(207, 488) pt**；下方灰色“不同意”。界面无勾选框。
- 操作：capture 已启动后，弹窗出现时点红色“同意”一次；若出现“第二层简化确认”再点一次同意。
- 证据链：点击后 `com.xy.consent.plist` 时间戳更新为本次首启时间，KV `AlignedKey=true`，弹窗消失，随后 cfg/update/register/activate/gch/profile/prb 出现。
- 2142 golden 即此路径（同意 timestamp 1794491089822，随后全链）。

### 选项 B（实验，不建议用于关键一轮）：KV 预置

现状：`AlignedKey=false` → 弹窗。若要在首启前保留同意，需要让 KV 在 App 读取前即为：
- `storage.common.kv.important/.../240c3302…`：`XYAuthPrivacyAgent_AlignedKey=true`；可另给一个**新随机** uuid（或让 App 缺失时自生成）。
- `XYStorageDefaultCenter/.../90cd51cc…`：`XYAuthPrivacyAgent_AlertShowedKey=true`、`XYLocalPrivacyVersion="20261112"`。
- 同时放 `com.xy.consent.plist`（FIRST_BOOT_PRIVACY_POLICY GRANTED）。

KV 文件格式（已从 golden `artifacts/firstlaunch_20261112/device_state/kv_240c3302.bin` 解析）：
- 8 字节头（首 4 字节随 store 不同，后 4 字节 `ff ff ff 07`）；
- 记录 = `[keyLen u8][key utf8][type u8][value]`；`type 0x01` = bool(1B)；`type 0x25` = string(1B len)；`XYLocalPrivacyVersion` 观测为 `type 0x09` + 1B len + 8 字节 `"20261112"`；
- 同目录有 16KB `.crc` 伴生文件，格式未解析。

**风险**：头/CRC 不匹配时引擎可能整库重置（同意再次丢失，浪费一次首启）；这是未验证路径。建议只在非关键轮做单变量 A/B，不要用于正式重采。

### 选项 C（实验）：直接调用 App 自己的同意 API

在 spawn hook 的主线程锚点（如 `viewDidLayoutSubviews` onEnter）调用：
- `+[XYAuthPrivacyAgent confirmAgreementFrom:andPageName:]`（首选；App 自己的确认路径），或
- `+[XYAuthPrivacyAgent setAlignedStatus:1]` + `+[XYAuthPrivacyAgent setAlertShowed:YES]`（门状态直写）。

验证：调用后 `+alignedStatus` 为真、`+alertShowed` 为真、`+stillNeedShowPrivacyAlert` 为假、`com.xy.consent.plist` 出现新的 FIRST_BOOT_PRIVACY_POLICY 时间戳。**未实测**；注意本机魔改 agent 无 ObjC bridge，需用 runtime C API + `class_getClassMethod`/IMP（参见 `DYNAMIC_CHAIN_9_54.md` §14.3 教训：UI 操作只能主线程、bool 传 int、勿在 `Ts` 态枚举 UIKit）。

### 选项 D（已失败）：合成 IOKit 触摸

2026-11-07 在 (207,485) pt 的 IOKit 合成触摸无效果（`xhs954_touch_test.js`、`artifacts/touch_after.png`）；`_tap_consent_954.js` 同样坐标仅是待验证脚本。不要依赖。

### 选项 E（已证伪）：只恢复 `com.xy.consent.plist`

本次 06:32 恢复 + 06:33 启动 → 弹窗仍在（§3.3）。该文件可以备份/回放用于数据谱系，但**不能当作门状态**。

---

## 7. 首启 spawn 抓取序列（推荐正式流程）

### 7.1 前置检查

- 无 `discover.app/discover` 进程；否则先按 §5.1 获准终止。
- relay：设备端 `coreservd@27045` 在线，主机端口由 `connect.get_modded_device()` 选择；项目 `.venv` Frida 17.15.3；不用 27042。
- 输出目录：`projects/xiaohongshu_9_54/capture/xhs954_spawn_<TS>.jsonl` 必须是新文件。
- 预算：本轮只做一次真实首启；同一请求同字节最多 3 次（含首次）；失败先停手归因，不重试。

### 7.2 抹除

按 §5 执行；执行后跑 §5.5 断言（容器 0 文件、Group 1 文件、keychain 组 0 项、无进程）。

### 7.3 起 capture（spawn，hook 在 resume 前加载）

```sh
cd F:/ProBlemObjectSet/ios_reverser_opus
IOS_DEVICE_UDID=<设备UDID> .venv/Scripts/python.exe \
  projects/xiaohongshu_9_54/scripts/dyn/xhs954_capture.py \
  --mode spawn --bundle com.xingin.discover \
  --js       projects/xiaohongshu_9_54/hooks/xhs954_zero_fullcap.js \
  --js-extra projects/xiaohongshu_9_54/hooks/_mua_env_attach.js \
  --hold 180
```

说明：`xhs954_capture.py` 的 spawn 分支是 `dev.spawn → attach → 逐个 create_script+load → dev.resume`，因此 MUA init/envelope 与网络层 hook 都在 App main 之前就位；这正是 2142 缺口（首启同 launch MUA 明文）所需。
若用 MCP 版：`mcp__ios-device__ios_frida`（`target="com.xingin.discover"`、`spawn=true`、`js=<两个 hook 拼接>`、`capture_dir` 指向不存在的项目内新目录、`ttl=180`），但项目内已验证路径是上面的 python runner。

### 7.4 人工同意

弹窗出现后（通常 5–15s 内），用户点一次红色“同意”（约 207,488 pt）。记录点击宿主时间，便于与 `_mua_env_attach`/网络事件对齐。

### 7.5 观察与收尾

- 期望序列：`cfg → update_device → register ∥ activate → dvf/gch → profile → prb`；MUA env 4 个 envelope（1/31/4/101 键）。
- `--hold 180` 到点自动收尾；进程保持运行，**不 kill**。
- 保存：jsonl、MUA events、设备侧关键文件（`Current_XYAUUser`、`com.xingin.discover.plist`、`group plist`、KV 两份、keychain DB 快照）到 `artifacts/zero_recap_<TS>/`。

---

## 8. 验证检查点

### 8.1 同意

- `com.xy.consent.plist` 的 `FIRST_BOOT_PRIVACY_POLICY.timestamp` > 本次首启时间（不是旧的 1794491089822）。
- KV `240c3302…` 中 `XYAuthPrivacyAgent_AlignedKey=true`；必要时 `90cd51cc…` 出现 `XYLocalPrivacyVersion`。
- 弹窗消失，App 进入 auth/guest 欢迎页。

### 8.2 身份（必须全部是新的）

- keychain `com.xywareinfo.uuid.keychain.servicename` 值 = KV uuid = `ragnarok.com.user.device`（新 UUID，≠ `0DAAC7DE-…`、≠ 现态 `77998142-…` 若再次 wipe）。
- `ti.store.gid` 56hex、`ti.store.uniform_id` 40hex、`ti.store.local_id` 32hex；`Current_XYAUUser.userid/sessionid/user_token` 非空。
- keychain agrp 组所有项 `cdat >= 本次首启时间`；无旧 `cdat`。
- 旧值黑名单（出现即失败）：`0DAAC7DE-42CA-410F-AE99-0399FEA49FB1`、`7f72e10faca1575821248cf78601bf4f54cf4df847359a0477feada1`、`0000000080d0f505023463df0290d07a2fd8ae1a`、`6af5c2d10000000005005404`、`session.1794491089865036833491`、`3e4ac6e439d17d1e30540390abbf703e`、`87c4d05aac60f0e5ccb13b6448813bad`、`be0943146005d8b0c35ba44998690bbb`、`C51CDCF29F3F470182E16D7736162E70`。

### 8.3 抓包

- `register/activate/profile` 业务 200（`result=0/code=0`）且字段完整；`x-mini-sig/nsig/s1/vd` 按 golden 工具对拍。
- MUA envelope：`python scripts/dyn/verify_mua_env.py` → `VERDICT 4/4 envelope round-trips byte-exact`。
- 不把 HTTP 200 当验收；不把 hook 成功当业务消费。

---

## 9. 回滚与备份位置

| 内容 | 设备 | 主机 |
|---|---|---|
| 容器/Group tar | `/var/jb/tmp/xhs_zero_<TS>/data.tar`、`group.tar` | `projects/xiaohongshu_9_54/artifacts/zero_state_backup_<TS>/` |
| 偏好/同意三件套 | 同上目录 `consent.plist`、`com.xingin.discover.plist`、`group.com.xingin.discover.plist` | 同上 |
| keychain 取证 DB | 同上 `keychain-2.db*` | 同上（只作证据） |
| keychain 可回放 dump | — | `capture/kc_dump_before_zero_<TS>.jsonl` |
| 历史 golden 设备态 | — | `artifacts/firstlaunch_20261112/device_state/` |

回滚命令（仅在用户批准且 App 已终止时）：

```sh
C=/private/var/mobile/Containers/Data/Application/2DF9DD49-EAEC-4982-BDC1-A123173823A0
G=/private/var/mobile/Containers/Shared/AppGroup/238441BF-D16E-481C-8533-8B19CA87961A
BD=/var/jb/tmp/xhs_zero_<TS>
find "$C" -mindepth 1 -maxdepth 1 ! -name '.com.apple.mobile_container_manager.metadata.plist' -exec rm -rf {} +
find "$G" -mindepth 1 -maxdepth 1 ! -name '.com.apple.mobile_container_manager.metadata.plist' -exec rm -rf {} +
tar -xf "$BD/data.tar"  -C /private/var/mobile/Containers/Data/Application
tar -xf "$BD/group.tar" -C /private/var/mobile/Containers/Shared/AppGroup
find "$C" -mindepth 1 -maxdepth 1 ! -name '.com.apple.mobile_container_manager.metadata.plist' -exec chown -R mobile:mobile {} +
find "$G" -mindepth 1 -maxdepth 1 ! -name '.com.apple.mobile_container_manager.metadata.plist' -exec chown -R mobile:mobile {} +
```

Keychain 回滚用 `hooks/xhs954_restore.js` spawn 回放 dump（15/15 proven）；**不要**直接把 `keychain-2.db` 覆盖回 `/var/Keychains`。
**边界**：一旦本轮真实首启完成服务端注册，服务端身份不可回滚；本地回滚只能恢复文件/密钥材料。历史旧 session 可能已被新登录取代/吊销。

---

## 10. 需要用户手动完成（不可由本计划自动执行）

1. **批准终止 App**（wipe 前必须无 `discover` 进程）。
2. **在 capture 窗口内点一次红色“同意”**（约 207,488 pt / 414×736 pt）。若出现第二层简化确认，再点一次同意。
3. 若被“安全限制”页拦截：点“知道了”（历史脚本 `_tap_consent_954.js` 注释坐标不可靠，需现场看）；不要连续盲点。
4. 若出现登录/一键登录页：**零态重采不要登录**（登录会改变链路，属于另一条线）。
5. 若 App 处于 `Ts`（挂起）：先手动切到前台；不要用 `kill -CONT` 或 Frida 枚举 UIKit（2026-11-07 已测会卡死/watchdog）。
6. 失败重试前先确认“已穷尽假设”；同一请求同字节 ≤3 次。

---

## 11. 风险与边界

- **IDFV 不变**：只要 App 未卸载，`identifierForVendor` 仍是设备/vendor 级值（旧 `96D94815-F5F3-44B4-A46C-CF4E27394A4D`）；容器/keychain wipe 不会换 IDFV。若零态要求新 IDFV，必须卸载 App（且 vendor 下无其它 App），属于更大动作，另需批准。
- **App Attest/SE 私钥**：组删除只覆盖 `6E5E8VY4L7.app.share`；若 attest key 在组外，无法删除。prefs 的 `com.apple.DC.AppAttestAppUUID` / `tiny_app_attest_key_id` 会随容器删除，可能造成 UUID 与 SE key 不一致；需在首启后观察 attest 行为。
- **服务端 did 复用**：golden §6.3 已记录独立安装复用 `578aecdc…/be094314…`，来源可能是服务端 one-id/long-link，本地 wipe 无法保证全新 did。did 必须在验证时单独检查。
- **Keychain sync**：当前 XHS 组 sync=0；`_kc_del_all_exit.js` 仍带 sync 分支。若 iCloud Keychain 状态异常，sync 删除可能报错，需看返回 status。
- **App 稳定性**：本次调查观察到 App 在 06:30 左右重启、以及 2142 收尾后崩溃历史（`UIResponder doesNotRecognizeSelector`）；spawn hook 过重/UI 枚举会触发 watchdog 或 CPU resource kill。保持 hook 轻量。
- **状态易变**：XYStorage 的 16KB 文件是 mmap/追加式，App 运行时会重写（本次 06:25→06:33 已发生）。任何“wipe 前快照”必须带时间和 hash；不要拿旧快照当现态。
- **禁止**：无 group 过滤的 keychain 删除；对运行中的 App 做 keychain 删除；批量无效签名重试；在同一轮反复 wipe + 首启超过 3 次。

---

## 12. 未解项（下一轮优先）

1. **`PMFilePath +agreementRecordFilePath` 返回的真实路径/文件**：决定“同意记录”到底落在哪（可能不是 `com.xy.consent.plist`，也可能不是 KV）。建议在一次性/可丢弃状态上做**只读** Frida 调用（`+[PMFilePath agreementRecordFilePath]`，主线程，无写入），拿到路径后立刻 `ls/stat`；这可以一举确认最小保留集合。
2. **最小门键集合**：对 `XYAuthPrivacyAgent_AlignedKey` / `AlertShowedKey` / `XYLocalPrivacyVersion` 做单变量实验（KV 预置 vs 不预置），确认 `stillNeedShowPrivacyAlert` 到底读哪几个键。
3. **spawn 未 resume 状态下 `SecItemDelete` 是否可用**：本计划的首选 keychain 方案依赖此行为；需一次空跑验证（不消耗服务端身份）。
4. **`XYAuthPrivacyAgent +confirmAgreementFrom:andPageName:` 是否等价人工同意**：若可用，可替代人工点按并天然持久化。
5. 当前 06:33 这次首启是否已在 06:33 前发出 cfg/update/register（无 capture 覆盖）：检查 `logFileV2` 或网络侧缓存；若已注册，现态 uuid `77998142…` 可能已消耗，应直接进入下一轮 wipe（不要复用）。

---

## 13. 证据锚点

- 现场快照/拉取物：`artifacts/zero_state_inventory_20261112/`（含 `com.xy.consent.plist`、`com.xingin.discover.plist`、group plist、KV live、`keychain-2.current.db*`）。
- 历史 golden 设备态：`artifacts/firstlaunch_20261112/device_state/`（`com.xingin.discover.plist`、`keychain-2.db*`、`kv_240c3302.bin`）。
- 历史零态链：`docs/GOLDEN_ZERO_CHAIN_20261112.md`（2142 全链、字段谱系、未解项）。
- 隐私门矩阵：`docs/DYNAMIC_CHAIN_9_54.md` §14.2–§14.4（门实现、失败对照表、watchdog 教训）。
- 抓包/恢复：`docs/FINAL_DELIVERY_9_54.md` §11（真零态补测、恢复 15/15）。
- 静态方法表：`headers/objc_methods.tsv`（`XYAuthPrivacyAgent`、`PMFilePath`、`XHSPGPrivacyAgreement*`）。
