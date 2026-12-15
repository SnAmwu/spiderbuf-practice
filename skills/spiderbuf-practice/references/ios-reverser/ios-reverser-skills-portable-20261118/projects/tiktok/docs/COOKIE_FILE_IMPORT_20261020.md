# Cookie 快照「文件替换登录」验证记录（2026-10-20）

## 0. 结论

**可以，直接文件替换就能登录，已实测成功并持久化。**

- 输入：`7572008006734627861_cookie.zip`（微信转来的登录后快照，18 个文件）；
- 目标：iPhone X（`d40b43a0…`）/ iOS 16.7.15 / 重打包 `swiftMetalIO.app`（TikTok 43.8.0 / 438034）；
- 结果：替换后冷启动直接进入 **For You 主信息流**（已登录），杀进程重启后**仍保持登录**。

## 1. 快照身份（来自包内文件）

| 项 | 值 |
|---|---|
| 账号 uid | `7572008006734627861` |
| 昵称 / unique_id | 傅知珩 / user7843453629360 |
| 邮箱（archiver 内脱敏） | `d***3@outlook.com` |
| 源设备 | iPhone XS MAX（`iPhone11,4`，`data.config` 内） |
| device_id / iid | `7687495845939906062` / `7687498148381656839` |
| cdid | `30F8D84E-6B86-40BC-AC9B-F09B1E802327` |
| App 版本 | 43.8.0 / 438034 |

> 注意：该账号与之前尝试登录的 `JeffreyGiles4797@outlook.com` **不是同一个账号**。

## 2. 目标容器

```
/var/mobile/Containers/Data/Application/FB68B945-74CD-460C-9CA9-82DECA711A00
```

## 3. 文件映射（实际使用并验证通过）

| zip 内文件 | 设备目标路径（相对容器） | 说明 |
|---|---|---|
| `Cookies.binarycookies` | `Library/Cookies/Cookies.binarycookies` | 会话主凭据 |
| `data.config` | `Library/data.config` | 设备画像（源设备 iPhone11,4） |
| `UnifyStorage.sqlite` | `Library/AWEStorage/UnifyStorage.sqlite` | 同时删除旧的 `-wal/-shm` |
| `manifest.sqlite` (+`-shm/-wal`) | `Library/passportStorage/manifest.sqlite*` | Passport 账号存储 |
| `ttinstall_ids.plist` | `Documents/_ttinstall_document/ttinstall_ids.plist` | device_id/iid/cdid |
| `ttaccountSDKUserInfo.archiver` | `Library/passportStorage/data/`（并冗余放到 `passportStorage/`、`Documents/`） | 账号实体（uid/昵称/sec_uid/头像） |
| `com.zhiliaoapp.musically.plist` | `Library/Preferences/com.zhiliaoapp.musically.224B357WK5.plist` | **改名**为当前重打包 Bundle ID |
| `group.com.zhiliaoapp.shared.plist` | `Library/Preferences/group.com.zhiliaoapp.shared.plist` | |
| `group.com.zhiliaoapp.musically.appsflyer.remotecontrol.plist` | `Library/Preferences/group.com.zhiliaoapp.musically.224B357WK5.appsflyer.remotecontrol.plist` | **改名** |
| `de_sdk_0.plist`、`de_sdk_common.plist`、`de_sdk_7572008006734627861.plist`、`com.apple.AppAttest.client.plist`、`TUX.plist`、`ttk.stability.userdefaults.plist`、`com.ttk.stability.storage.plist` | `Library/Preferences/` | 同名覆盖 |
| 整包 zip | `Documents/cookies.zip`、`Documents/cookies_b.zip`、`tmp/cookies.zip`（可选） | 供 mod 内置 CookieLogin/恢复入口识别 |

## 4. 操作步骤（可复现）

1. `tidevice app_stop com.zhiliaoapp.musically.224B357WK5`（或 SSH kill）；
2. 上传文件到设备暂存目录，按上表 `cp` 覆盖；
3. `chown -R mobile:mobile` + `chmod 644`；
4. `killall -9 cfprefsd`（让偏好设置缓存失效）；
5. `tidevice app_start …`，等待 10–20s。

脚本：`scripts/import_cookie_pkg.sh`（本次执行版本）。

## 5. 验证证据

| 证据 | 结果 |
|---|---|
| 冷启动界面 | For You 信息流（已登录），见 `artifacts/import_ui_163749_1.png` |
| 杀进程重启 | 仍为主信息流，见 `artifacts/import_persist_163857.png` |
| App 采纳导入身份 | `Documents/_ttinstall_document/ttinstall_ids.plist`：did=`7687495845939906062`、iid=`7687498148381656839` |
| App 采纳导入会话 | `Library/Cookies/Cookies.binarycookies` 被 App 重写，`sessionid/sid_tt` 前缀 `fc0521ed`（与 zip 一致） |
| 服务端校验 | 用该 Cookie + device_info 纯算四头请求 `/aweme/v1/user/profile/self/`：HTTP 200 / status_code=0，uid=7572008006734627861、昵称=傅知珩（`artifacts/cookie_session_check_20261020_162328.json`） |

## 6. 备份与回滚

- 导入后工作态备份（PC）：`artifacts/import_backup_working/`（33 文件，约 46 MB；含 Cookies/Preferences/AWEStorage/passportStorage/ttinstall_ids/data.config）；
- 回滚：把上述目录内容 scp 回容器对应路径，`chown mobile:mobile`、`killall cfprefsd`，重启 App；
- 说明：导入前的空状态 tar 备份失败（0 B），但替换前状态为未登录，无有效数据损失。

## 7. 注意事项

1. 本机 App 的设备身份已变为快照里的 **iPhone11,4 / device_id 7687495845939906062 / iid 7687498148381656839**；
   以后若用四神纯算客户端为该账号发请求，query 里应使用这组 device_id/iid；
2. mod 包内置 `CookieLogin-v2` / `AwemeAccountManager` 恢复机制（strings 可见），本次未调用其函数，仅文件替换即成功；
3. `Documents/`、`tmp/` 里的触发 zip 副本可删（约 43 MB），删除不影响已登录状态；
4. 该快照来源设备型号与目标机不同（iPhone XS MAX vs iPhone X），当前 Server 未因此拒绝；如后续遇到风控，可再用同源设备快照或调 device_info 字段；
5. 若要恢复原来的 `JeffreyGiles4797` 账号，仍需走登录流程（当前账号/设备维度限流未解）。
