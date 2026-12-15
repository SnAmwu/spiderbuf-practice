# Blued 7.51.1 冷启动：网络层 / 传输层取证与 7.48.8 对比

日期：2026-11-06 17:22–17:45（Asia/Shanghai）　设备：iPhone 7 Plus / iPhone9,4 / iOS 15.8.8 (19H422) / UDID `RETIRED_DEVICE_UDID`
真机 App：`com.danlan.xiaolan` **7.51.1**（Apple 原生签名、cryptid=1，见 `docs/REVIEW_20261106/DEVICE_VERIFY.md`）
执行者：Lead（本文件全部结论来自本轮真机实测，不是文档转述）

---

## 0. 一句话结论

**7.51.1 冷启动的「网络层 + 传输层」已实测到原生 prelude 全链**（Keychain → 友盟 aaid → 数美 cloudconf → 数美 v4 → 1100/deviceId），并且**项目纯算实现的 v4 密码学管线被真机逐字节验证通过**（deflate → AES-256-CBC → b64，重加密与线上 data 完全相同）；但**冷启动不产生任何 Blued 业务 API 请求**（止步于原生登录页 `BDCLMainLoginViewController`），因此 passport/argo/moments 的 7.51.1 L7 样本仍需用户交互（输手机号/取码）才能取得——这是本轮唯一未闭合项。

---

## 1. 执行记录（可复现）

| 步骤 | 动作 | 结果 |
|---|---|---|
| 1 | 备份活跃数据容器 `9264150D-0B61-42D9-A0FC-203E49CC3E2D` 到设备 `/var/jb/tmp/blued_backup/blued_data_20261106_012608.tar`（7,424,000 B，md5 `7a4b033ba5996eb5535cec37a4b6ff9d`） | 备份已拉回 `artifacts/backup/blued_data_20261106_012608.tar` |
| 2 | 清空容器 Documents/Library/tmp/SystemData，`killall cfprefsd` | 容器只剩 metadata plist（files=1），**Keychain 未动** |
| 3 | tcpdump `-i en0 -s 0 -U -w ... 'tcp or udp'` | 两轮 pcap 已拉回（见 §5） |
| 4 | Frida **spawn**（第 1 次）：`coldstart_capture.py` + `hooks/coldstart_7511_full.js` | ❌ App 崩溃（见 §2），脚本 A 段 4 条 `abort was called` |
| 5 | Frida **spawn**（第 2 次，最后一次）：修好的同一 hook | ✅ 抓到 69 事件、pcap 299,417 B，App 未崩溃、至今仍在运行（pid 40013） |
| 6 | attach 巡检（只读）：VC/View 树 + NSJSONSerialization | ✅ 停在原生登录页；无 Blued API 请求 |

产物目录：
- 第 2 次：`projects/blued/capture/coldstart_7511_20261106_173045/`（`events.jsonl` 69 行、`run_meta.json`、`blued_cold2_20261106_013037.pcap` 299,417 B、`pcap_summary.json`、`analysis/report.json`、`analysis/v4_inner_json.json`、`analysis/crypt_2_plain.bin`）
- 第 1 次（失败）：`projects/blued/capture/coldstart_7511_20261106_172647/`（13 事件 + `Blued_20261106_012708.ips` 18,229 B）
- UI/日志巡检：`projects/blued/capture/attach_20261106_174014/`（VC 树）、`attach_20261106_173841/`（GSIDO 遥测 JSON）、`capture/blued_ui2_20261106_1742.pcap`（120,326 B / 489 包）

---

## 2. 第一次 spawn 崩溃的根因（已判死，非反 Frida）

`scripts/parse_crash.py` 解析 `.ips`：

- `exception: EXC_CRASH / SIGKILL`，`termination: namespace=FRONTBOARD, code=2343432205`，原因串：
  `<RBSTerminateContext| domain:10 code:0x8BADF00D explanation:process-launch watchdog transgression: application<com.danlan.xiaolan>:39870 exhausted real (wall clock) time allowance of 20.00 seconds>`
- faultingThread = 主线程，帧序：`__ulock_wait` ← `_dlock_wait` ← `_dispatch_once_wait` ← **`+[UIDevice currentDevice]`** ← `Blued(3) @0x8323d0`（App 自己的 `+load`）← `load_images`
- 无 frida/gum 线程帧 → **不是反 Frida**；是我方 hook 在 spawn 挂起态就调用 `[NSBundle mainBundle]` / `[UIDevice currentDevice]` / `[NSUserDefaults standardUserDefaults]`，与 App 自身 `+load` 的 `UIDevice` `dispatch_once` 互锁，主线程卡死 20s 被 launch watchdog 杀掉。

修复（`hooks/coldstart_7511_full.js`）：A 段身份快照改为 `setTimeout(snapshotIdentity, 4000)`，Keychain 观察留在 load 阶段（纯 Interceptor 不碰 target）；第二次 spawn 起 App 存活至今，无新 crash。

---

## 3. 冷启动 L7 时间线（第 2 次，spawn 时刻 −b ≈ 1793957444431）

1. **Keychain**：`kUMIdKey_Blued` = `53237607-D3D7-47E3-9794-33E256E29D28`（rc=0 已存在；清数据未清 Keychain）。后续 `KC-READ -25300 → KC-ADD -25299 → KC-ADD 0`。
2. **友盟 aaid**：`POST https://aaid.uyunad.com/v1/getaaid?sign=4778564611c1721f4327408bc4078a21`，body 372 B（keys `boot_time,update_time,os_version,bundle_id,t3,t8,kid,t2,storage,timezone,media_id,model,os_type,method`；`model=iPhone9,4`、`os_type=IOS`、`timezone=-8`、`method=create`）→ `{"aaid":"BFDC3F68-C325-AA87-FCA8-86B6D6342022","suc":true,...}`。
3. **数美 cloudconf**：`POST http://fp-it.fengkongcloud.com/v3/cloudconf`（**80 端口明文 HTTP**），body 403 B：
   `{"organization":"qRLrIEyYwqE1vOhOACQy","data":{"sdkver":"3.13.1","os":"ios","md5":"","enc":1,"bb":<64B>,"sid":"1793957445130-41533","pri":<128B RSA>}}`。
4. **数美 v4**：`POST http://fp-it.fengkongcloud.com/deviceprofile/v4`，body 6066 B，顶层 **字段序 = `encode,os,compress,organization,data,tn,ep,appId`**，`encode=10 / os="ios" / compress=1 / appId=1(字符串) / tn,ep 各 128B / data 5504 b64 → 4128 B`。
5. 响应 1：`{"code":1100,"detail":{"code":0,"data":"<b64 152 字符=112B>","enc":1,"length":109,"ver":1},"requestId":"1106828ac262c9db6ab1784b48949e57"}`
   响应 2：`{"code":1100,"detail":{"c":0,"deviceId":"<b64 88 字符 = 64 B>","t":0},"requestId":"110679fbb623f882e6f4f5a0da7716eb"}` → **boxid = "B" + deviceId 的 88 字符**。
6. **Flutter 引擎**通道：`setInitialRoute`、`setLocale ["zh","US","Hans","","en","","",""]`、`System.initializationComplete`。
7. **APP-INFO（resume 后 4 s）**：`CFBundleDisplayName=Blued X`、`IDFV=2FB81698-6521-4177-86D0-3777D8083DEA`；DEFAULTS 1458 B。（HOME 读取报 `can't decode byte 0x9b`，hook 小缺陷、不影响结论。）
8. **此后 75 s 无任何 `passport.irisgw.cn` / `argo.blued.cn` / `moments` 请求**。

---

## 4. v4 密码学闭环（真机实跑验证，`scripts/verify_coldstart_v4.py`）

| 项 | 真机实测值 |
|---|---|
| CCCrypt op=0（加密）key | `df69ab20d6863eb6f4ca079375d61dd1`（**32 字符 ASCII = md5 hex 形态**） |
| IV | `0102030405060708`（ASCII 常量） |
| 明文 | raw-deflate 4117 B → inflate 后 **inner JSON 18,882 B** |
| 线上 data | 4128 B（5504 b64） |
| **重加密校验** | `AES-256-CBC(key=32 字符 ASCII, iv=ASCII "0102030405060708")(raw-deflate(inner)) == 线上 data` → **`enc_match=true`** |
| 反向 | AES 解密(data) == CRYPT#1 输入 → raw-inflate == inner（`a70=1\|feedfacf\|feedfacf:1` 开头） |
| cloudconf.bb | 64 B，**与 inner.a58 完全同源**（已核 True） |
| cloudconf.pri | 128 B（RSA-1024，与项目 `_rsa_oaep(pub, 32 小写字母)` 形态一致） |
| CCCrypt op=1（解密）key | `whvbdmshevrscgltejzdksgpbekynras`（32 小写字母），inLen=112 → 112 B 二进制（非 JSON、无 PKCS7；疑为 cloudconf 响应体，含义待定） |

**inner 字段对照**（live 18,882 B vs 项目模板 `artifacts/shumei_ios_inner.json`）：
- **键集合完全相同：98 keys，无增无减**
- 值不同 17 键：`a48,a113,a6,a58,a66,a103,a126,a12,a87,a99,a25,a121,a42,a54,a2,a112,a62`（时间/计数器/随机/UUID 类）
- 关键值：`a9=2FB81698-6521-4177-86D0-3777D8083DEA`（=真机 IDFV，与 IDFV 事件一致）、`a5=3.13.1`、`a7=15.8.8`、`a8=iPhone9,4`、**`a17=7.51.1`**、`a55=Version 15.8.8 (Build 19H422)`、`a56=1080,1920`、`a64=16777228`、`a114=file:///private/var/mobile/Containers/Data/Application/9264150D-…/StoreKit/receipt`、`a115.cci=6D7D99F5-43BA-451A-A4A1-CFA228EDABE9`

结论：**项目的 v4 纯算实现（encode=10、字段序、deflate、AES-256-CBC(md5hex, IV 常量)、b64、tn/ep RSA-1024）与 7.51.1 真机逐字节同构**；模板字段集合仍有效，仅需把客户端宣称的版本常量对齐到 7.51.1。

---

## 5. 传输层实测

### 5.1 冷启动窗口 pcap（299,417 B / 503 包）
- DNS：`aaid.uyunad.com`×3、`fp-it.fengkongcloud.com`×4、`inappcheck.itunes.apple.com`×4、`ioshost.qtlcdn.com`×3、`static-aaid.uyunad.com.gds.alibabadns.com`、`ocsp.digicert.cn`、`ocsp2.apple.com`、`iphone-ld.apple.com`、`k128.gslb.ksyuncdn.com`
- 主 TCP 流：`125.89.170.133:443`×195、`175.6.189.67:443`×45、`36.110.225.162:80`×42（数美明文 HTTP）、`222.246.148.202:443`×41、IPv6 若干；**无 passport/argo/moments 域名**
- TLS ClientHello：
  - `aaid.uyunad.com`：GREASE cipher + GREASE ext，legacy TLS1.2，ALPN `h2,http/1.1`
  - `inappcheck.itunes.apple.com`：Apple 栈，JA3 md5 `b56e8b84fa008e851d6d8aac7a41bc32`
  - 数美走 **80 端口明文 HTTP**（无 TLS）

### 5.2 冷启动后空闲窗口 pcap（120,326 B / 489 包，attach 期间）
- DNS：`weather-data.apple.com`、`yun.tim.qq.com`、`webtim-v2.msf.tencent-cloud.com`、**`blued.irisdt.cn`**
- TLS ClientHello（完整 JA3 已存 `capture/blued_ui2_20261106_1742_summary.json`）：

| SNI | JA3 md5 | ALPN | 备注 |
|---|---|---|---|
| `blued.irisdt.cn` | `bee422496127bd2d8b3a17facbcab635` | `h2` | Blued 自有数据上报域，BoringSSL 类栈（ciphers 4867-4865-4866-49195…，groups 仅 23） |
| `yun.tim.qq.com` | `a0b67f7f9ba43b39dd894b28e25c0ebb` | `h2,http/1.1` | 腾讯 TPNS（含 GREASE 31354/64250） |
| `weather-data.apple.com` | `37ec8f584e50b94494131cdd441cd235` | `h2,http/1.1` | Apple CFNetwork |

### 5.3 冷启动后 App 实际状态（决定性）
- attach 只读 VC 探针：`UIWindow` → `UINavigationController` → **`BDCLMainLoginViewController`**（原生登录页，含 `BDCLLoginBackgroundView`、多个 UIButton、`BDNavigationBarBaseView`；Flutter 模块已加载）
- 45 s attach 内 **0 条 NSURLSession 请求**；仅 `NSJSONSerialization` 解析出 **GSIDO 遥测 JSON**（`sdkVersion=IOS-GSIDO-2.0.9.0,IOS-3.0.7.0`、`version=7.51.1`、`channelid=appstore`、`type=8/11`、`sessionId=3627dc77…`、响应 `{"errno":0,"errcode":"success"}`）→ 遥测不经 NSURLSession（Flutter/BoringSSL 通路），与 pcap 的 `blued.irisdt.cn` 对应。
- **结论：清数据冷启动后 App 停在登录页，不注册设备、不请求业务 API；Blued API 只在用户输入手机号/取码后触发。**

---

## 6. 与 7.48.8（`artifacts/fc5.json`）的对比

| 维度 | 7.48.8（fc5，11/5 16:09–17:51） | 7.51.1（本轮） | 可比性 |
|---|---|---|---|
| App 版本常量 | GSIDO 会话体 `version="7.48.8"` 1980 次 | `a17=7.51.1`；GSIDO `version=7.51.1` | ✅ 可直接对比，**版本已升级** |
| 数美 v4 管线 | 无 prelude 记录（fc5 无 aaid/fengkongcloud 条目） | 全链实测 + 密码学闭环 | ⚠️ 7.48.8 侧仅有「1100 可用」的间接证据 |
| 业务 API L7 | 46 条有 URL（passport/auth、reg-pre、name、binding、argo/users、moments/recover_switch、social/tags、opinstallinit、bugly） | **0 条**（止步登录页） | ❌ 缺 7.51.1 侧样本 |
| 传输层 | 无 pcap、无 TLS 记录 | 3 个 JA3 + DNS + 流表 | ❌ 7.48.8 侧无对照 |
| 遥测通路 | fc5 2391/2437 条无 URL（只存响应体） | GSIDO 遥测 + `blued.irisdt.cn`（BoringSSL/H2） | ⚠️ 可对齐 SDK 版本，无法逐条对齐 |

**本轮可下的判断**：①7.51.1 的 v4 设备指纹管线与项目纯算实现同构且字段集合未变；②App 版本已从 7.48.8 升到 7.51.1（设备为 Apple 原生签名的 7.51.1，本地 `reinstall/Payload` 的 7.48.8 已过期）；③冷启动不触业务 API，所以 7.51.1 的 passport/argo Header/UA/信封差异仍未知。

---

## 7. 对主线（纯 iOS 纯协议注册）的影响

1. **G1（iOS 信封/表）**：v4 数据层已被真机逐字节证实（§4），项目实现可直接沿用；剩下的是 iOS `3w` 信封 key 仍取安卓 `libsec_cryptor.so` 表这一条（`docs/IOS_ONLY_MAINLINE.md` §1）。
2. **G8（7.51.1 适配）**：设备已是 7.51.1。项目 `reg_v2.py` 的 UA 是 7.48.8 派生串（`iOS/080847_8.84.7_8022_2421`），7.51.1 按 `verify_ua.py` 公式应派生 `iOS/010157_1.15.7_8022_2421`——**该串尚未在真机请求里验证**（本轮没触发业务请求）。
3. **新增前置依赖**：7.51.1 冷启动会先打**友盟 aaid**（`aaid.uyunad.com`）与 **Keychain kUMIdKey_Blued**；项目纯算客户端目前不发 aaid。是否被 Blued 服务端用于关联/聚类未知（登记为待验证项）。
4. **传输层**：Blued 自有域走 BoringSSL/H2（JA3 `bee42249…`）；业务域 `passport.irisgw.cn` 用什么栈未取到样本，所以「curl_cffi impersonate 选型是否匹配」仍不能定论。

---

## 8. 证据与复现

- 复现命令（本项目 venv）：
  ```
  $env:IOS_DEVICE_UDID="RETIRED_DEVICE_UDID"
  .\.venv\Scripts\python.exe projects\blued\scripts\coldstart_capture.py     # spawn 冷启动取证（一次性）
  .\.venv\Scripts\python.exe projects\blued\scripts\attach_capture.py       # attach 模式（PID/CAPTURE_SECS/HOOK_FILE）
  .\.venv\Scripts\python.exe projects\blued\scripts\parse_crash.py <ips>
  .\.venv\Scripts\python.exe projects\blued\scripts\analyze_pcap.py <pcap>
  .\.venv\Scripts\python.exe projects\blued\scripts\verify_coldstart_v4.py <capture_dir>
  ```
- 脚本：`scripts/parse_crash.py`、`scripts/analyze_pcap.py`、`scripts/verify_coldstart_v4.py`、`scripts/coldstart_capture.py`、`scripts/attach_capture.py`
- Hook：`hooks/coldstart_7511_full.js`、`hooks/inspect_ui_tap.js`、`hooks/_probe_uiview.js`、`hooks/_probe_vc.js`、`hooks/_probe_login.js`、`hooks/_probe_syms.js`

---

## 9. 未闭合 / 下一步

| # | 项 | 说明 |
|---|---|---|
| 1 | **7.51.1 业务 API L7 样本** | 需在登录页输入手机号并取码（会触发 `/passport/3rd/message/auth` identify + 后续链）。要真实号码短信码；未获用户号码前不发起。 |
| 2 | 7.51.1 真实 UA | 拿到第 1 项后即可从 REQ 头直接读取，验证 `010157_1.15.7` 派生是否成立。 |
| 3 | 业务域 TLS 指纹 | 同上，拿到 passport/argo 的 TLS 握手后取 JA3。 |
| 4 | aaid 是否被服务端消费 | 需要对照实验（带/不带 aaid 注册），受「同字节≤3 次」红线约束。 |
| 5 | cloudconf 响应 112 B 明文 | 当前只知解密 key=pri 明文、长度 112、无 PKCS7；不影响 v4 1100 链路。 |
| 6 | 设备状态 | App 仍运行（pid 40013）、容器已清（仅 metadata plist）、Keychain 未动；**备份 tar 可恢复**：`ios_ssh tar -xf /var/jb/tmp/blued_backup/blued_data_20261106_012608.tar -C <容器>`。另有一个 11/5 22:41 起的旧 tcpdump（pid 35165，抓 `fp-it.fengkongcloud.com`）仍在设备上，非本轮创建，未处理。 |

---

## 10. 边界声明

- 本轮只做「清数据 + 冷启动 + 只读 hook + 只读 UI 巡检」，未点击登录页、未发短信、未注册账号、未修改 App 行为。
- 两次 spawn 是用户授权范围内的取证动作；第 1 次崩溃根因已判死（launch watchdog，非反 Frida），第 2 次成功后未再 spawn。
- 冷启动窗口内 App 自身对 `passport.irisgw.cn` 零请求，因此**不能**用本轮数据推断 7.51.1 的业务 API 契约；相关结论仍以 7.48.8 fc5 与项目实测为准，标注为「待 7.51.1 验证」。
