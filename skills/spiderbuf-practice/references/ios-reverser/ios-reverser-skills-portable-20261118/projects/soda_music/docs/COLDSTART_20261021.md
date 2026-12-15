# 冷启动抓取（task-35）：清纯缓存保登录后冷启动 —— **登录态完好 + 4 个 B1 头块 + REE 签名运行正常**

- 时间：2026-10-21 23:28:26–23:29:29（**62.2s 完整跑完，125 事件，无崩溃/无 watchdog** ✅；`detached: application-requested` 正常结束）
- 授权：用户已授权「清缓存但保登录 + 冷启动」；Lead 已完成备份，本机复核备份并推送到设备。
- 设备/通道：iPhone X / iOS 16.7.15 / 魔改 Frida 17.15.3 → 27045；SSH relay 2222；未点业务按钮/未点赞、未动 tunnel/代理、未重装
- 脚本/证据：`scripts/dyn_cs_probe1.js`、`scripts/cache_clear.sh`；`dynamic/coldstart/{cs1.events.jsonl, cs1.meta.json, cs1_console.log, header_blocks.txt（4 块完整 ascii/hex + 条目）}`；运行目录 `dynamic/runs/20261021_232826_cs1`

---

## 0. 结论速览

| 编号 | 结论 | 置信度 |
| --- | --- | --- |
| **CS-01** | **备份有效并已落到设备**：PC `artifacts/cache_reset/soda_state_backup.tar` = **50,022,400B / 425 条目**，含 `Documents/ttaccountSDKUserInfo.archiver`、`ttaccount_token_guard_data.archiver`、`mmkv/com.ttaccount.custom_mmkv`、`mmkv/mmkv.default`、`Library/Cookies/Cookies.binarycookies`、`Library/Preferences/com.soda.music.plist`、`Library/Keva`、`Library/.iphonems`、`Library/HTTPStorages`；已 scp 至设备 `/tmp/soda_state_backup.tar`（50,022,400B）。设备原 `/tmp/soda_state_backup.tgz` 为 **0B**（未完成，弃用）。 | **高** |
| **CS-02** | **纯缓存已清**：kill 67448 后删除 `Library/Caches`、`tmp`、`IESWebCache`、`Heimdallr`、`applog.bdtracker`、`WebKit`、`cronet`、`bizCache`、`.libra`、`Jato`、`chatAgent`、`Pitaya`、`AWEStorage`、`STAdLaunch`、`playing.cache`、`SplashBoard`；清理后 Caches/tmp = **0B**；**保留** Documents、Library/Preferences、Cookies、HTTPStorages、Documents/mmkv、Library/Keva、Library/.iphonems；token 文件仍在（`ttaccountSDKUserInfo.archiver` 1966B、`ttaccount_token_guard_data.archiver` 728B）。 | **高** |
| **CS-03** | **登录态完好（运行期证据）**：①`-ecdhKey:` 返回 32B == **K（`5ff80761…8577d`）**（isK=true，6 次）→ TicketGuard 缓存有效；②`SecKeyCreateSignature` **3 次**（DER 签名 71/72B）→ REE-only 签名链路正常；③heap 命中 `x-tt-token`/`session-tlb-tag` 等串（`"ticket_guard_iteration_version":"3"`、`sttt\\|8\\|cgC1…` 等）→ **登录 token 在内存中存在**；④`saveCertInResponseIfNeeded` 4 次、`handleGetTicketResponse` 4 次（t≈2.6–2.9s）→ TicketGuard 初始化路径走通。 | **高**（间接）/ 未抓 account/info HTTP 200 |
| **CS-04** | **4 个 B1 头块已抓**（清缓存后新请求）：X-Argus 短值内联（**`KdrYag==`**, **`JdrYag==`**），X-Khronos 内联 **1792596520/1792596521**（本次冷启动时间戳），X-Ladon `AAAAAA==`，X-Medusa 长度字段 **1468/1492**（ptr 指向二进制负载），X-Gorgon 长度字段 52，X-Helios 长度字段 48。完整块 ascii/hex+条目已落 `header_blocks.txt`。 | **高**（块/结构）/ 待解析（长值裸 buffer） |
| **CS-05** | **清缓存未触发 device_register 重注册**：0x109dfd03c/0x109dfd844/0x109e01498 **0 次调用**（mmkv/Keva/.iphonems 保留 → device_id/install_id 未丢，仅纯缓存清除不触发注册）；TTNet `runPreRequestFilter`/`URLRequestWithURL` 各 2 次（t≈7.3s/19.7s，入参 C++ 对象 NULL-CF）。 | 高 |
| **CS-06** | **B1 头名消费与 flag**：`0x10d30c508` 15 次（a1=0x16, a2→"X-Medusa", a3=8）；`getFeatureHash` 0 次；flag `0x115F2EE10` 三次采样（t=2.5s/34s/48s）**bit9=0**（8B 全 0）。 | 高 |
| **CS-07** | **hook 摘除按计划**：t≈34s `Interceptor.detachAll()` 成功（`detached_all`），启动窗口未触发 watchdog；App 存活到 run 结束（62s）。 | 高 |

---

## 1. 执行流程（可复现）

1) **备份校验**：PC tar 50MB/425 条目（含全部 token/登录文件）→ scp 到设备 `/tmp/soda_state_backup.tar`（50,022,400B）；设备原 tgz 0B 弃用。
2) **kill + 清缓存**：`cache_clear.sh`（只删纯缓存路径，保留 Documents/Preferences/Cookies/HTTPStorages/mmkv/Keva/.iphonems）；清理后 Caches/tmp=0B，token 文件完好。
3) **冷启动**：`.venv` frida 17.15.3 → `127.0.0.1:27045` spawn（新 pid 68067）；t≈2.5s 挂必要 hook；t≈34s detachAll；duration 62s。
4) **登录态验证**（运行期）：见 CS-03；未发现登录失效迹象，**未触发备份恢复**。

## 2. 关键运行期证据

### 2.1 登录/TicketGuard（CS-03）

- `-ecdhKey:` 6 次返回 `{len:32, hex:5ff8076116373bc88372273c686915b7ef882a686aa688a4f96a214d88e8577d, isK:true}`；
- `SecKeyCreateSignature` 3 次，签名长度 71/72B（REE P-256 DER）；
- `saveCertInResponseIfNeeded`(t≈2.70s)、`handleGetTicketResponse`(t≈2.65/2.88s) 各 4 次，a2 为 PAC 化对象（hex16 `35a23919a1010100…`/`35a23919a1e1…`）；
- heap 命中 `x-tt-token`/`session-tlb-tag` 串（tok_done），说明登录 token 存在于内存。

### 2.2 B1 头块（CS-04，4 块）

| 头 | 观测 |
| --- | --- |
| X-Argus | 短值内联：`KdrYag==` / `JdrYag==`（base64 5B 形态，与历轮 `XtTYag==`/`adTYag==` 同族） |
| X-Khronos | 内联 `1792596520` / `1792596521`（本次冷启动 unix 秒） |
| X-Ladon | `AAAAAA==`（常值） |
| X-Gorgon | 条目长度字段 52（26B→52hex 与 task-33 一致） |
| X-Helios | 条目长度字段 48（36B→48ch） |
| X-Medusa | 条目长度字段 1468 / 1492（ptr→二进制负载，protobuf 形状） |

> 条目结构（48B/项）与 probe15 一致；长值裸 buffer 仍需按对象布局解析（ptr 指向对象而非裸串）。

### 2.3 其它（CS-05/06/07）

- device_register 构造链 0 次；TTNet pre/url 各 2 次（t≈7.3s/19.7s）；
- `0x10d30c508` 15 次（X-Medusa 头名流经）；`getFeatureHash` 0 次；
- flag bit9=0（3 次）；
- t≈34s detachAll，无 watchdog；App 62s 完整。

## 3. 未解 + 下一步最小动作

| 编号 | 未解 | 下一步 |
| --- | --- | --- |
| C-CS-01 | account/info 或 token/beat 的 HTTP 200 未直接抓 | 下轮 hook TTNet response（0x109f04fb8/0x96b1ec8）按 URL 记录 status；或 hook CFDataCreate body 找 `"status_code":0` |
| C-CS-02 | X-Gorgon/X-Helios/X-Medusa 裸值（长值字段长度已得） | 按 48B 条目 q3/q4 + 对象布局（ptr 且各偏移）解析；或对 value ptr 做小窗 scan 找 base64/二进制起点 |
| C-CS-03 | device_register 未触发（cache 清后） | 若需注册链路明文，仍需更彻底状态变更/重装（未授权本轮）；当前仅记录 0 触发 |
| C-CS-04 | B1 头块生成写入点 | 静态 xref 0x10d30c508 调用者 + 48B 条目构造者 |

## 4. 边界

- 仅本任务使用设备；未点业务按钮/未点赞、未动 tunnel/代理、未重装、未删除登录文件；备份已就位（若需恢复：`tar xf /tmp/soda_state_backup.tar -C $D`）。
- 未直接验证 HTTP 200（观测盲区）；device_register 未触发；长值裸 buffer 未解。
