# 零态重采尝试（第 1、2 项）——2026-11-12 晚

目标：重采一次真机首启，在同一 launch 内拿到 MUA env 明文/priv（第 1 项）和 update_device/activate 的完整 Cronet 请求头（第 2 项）。

## 已完成

- 备份：`artifacts/recapture_backup_20261112/`（data/group tar、keychain DB/WAL、consent plist、group plist、manifest sha256）。
- 原生 keychain 清零：`scripts/dyn/keychain_native_wipe.py` + `hooks/_kc_native_del_all.js`，spawn 后不 resume，只删 `6E5E8VY4L7.app.share`；4 类 normal/sync 均执行，genp status=0。
- 数据/Group 清零：两次 `find ... ! metadata -exec rm -rf`；App 仍安装，容器 metadata 保留。
- 组合 hook：`hooks/xhs954_zero_plaintext2_capture.js` = totalcap 类全链 + `_reqhdr_writes.js` + `_env_cc790.js`。
  - `_reqhdr_writes.js` 已实测：`NSMutableURLRequest setValue:forHTTPHeaderField:` / `setAllHTTPHeaderFields:` / `setHTTPBody:` 能拿到完整头/体（UA、xy-platform-info、xy-common-params、x-mini-*、Cookie 等）。
  - `_env_cc790.js` 已挂上 0x1035cc790；`_mua_env_attach` 的 0x1035ca664 也在。
  - MUA init globals 在新 launch 成功读到（salt/priv/k/shared 非零）。
- gate bypass：`hooks/_gate_bypass_static.js` 直接 attach `XYRootVCLaunchItem +hasNotAgreedPrivacy`（VA 0x1000f4234，off 0xf4234）并在 leave 返回 0；实测 `gate_static before=1 -> after=0`，弹窗路由被绕开。
- 记录产物：
  - `artifacts/zero_plaintext_20261112_run2/`（gate bypass + header hooks；guest 请求，无 as.rnote）
  - `artifacts/zero_plaintext_20261112_autotap3/`（组合 hook；gate 未加载）
  - `artifacts/tap3_first/`（tap3 首次找到 4/10/16 个 UIButton）
  - `artifacts/consent_main_test*/`、`artifacts/consent_main_test4/`（主线程 consent 尝试）

## 未完成的真实卡点：首启没有被触发到 as.rnote

所有重采 launch 都只看到 guest 请求（routing/redconfig/nike/teenager 等），没有 `as.rnote.com/api/v1/cfg|register|profile`，因此：
- 第 1 项：env hook 没有输入（不是 hook 未装；MUA init globals 已证明 hook 正常）。
- 第 2 项：`_reqhdr_writes` 已能抓全头，但 update_device/activate 根本没被发出，没有可抓样本。

已排除/尝试：
1. `com.xy.consent.plist` 单文件恢复（429B，FIRST_BOOT_PRIVACY_POLICY GRANTED）→ 仍弹窗/不进注册。
2. 恢复 golden `XYStorageDefaultCenter/.../90cd...` KV（alert/version）→ 仍 guest 请求。
3. `+[XYAuthFlowKit.XYConsentBridge updateFirstBootPrivacyPolicy]` 直接调用成功，但写出的 `com.xy.consent.plist` 是 `consentItems:{}`（空），不是 GRANTED。
4. `XYAuthPrivacyAgent confirmAgreementFrom:andPageName:` 直接调用 abort（非主线程）；主线程 dispatch 尝试未执行/未写入。
5. UIButton 查找成功（tap3 找到 4/10/16 个），但 `sendActionsForControlEvents:64` 从 Frida 线程调用无效果；target/action 枚举在 v1 卡住；`pushToNext` 未在 nextResponder 链命中。
6. 用户手动点同意在不同 launch 中未与采集窗口同 launch 对齐；有一次注册发生在采集结束后（Current_XYAUUser 06:47），所以采集不到首启请求。

## 可复用的工具

- `scripts/dyn/zero_capture.py`：spawn + 单/组合 hook + JSONL。
- `scripts/dyn/attach_capture.py`：attach 已运行 PID（本机 app 挂起时 attach 可能 hang，需先确认前台）。
- `hooks/xhs954_zero_plaintext2_capture.js`：MUA env + Cronet/reqwrites + CRN response。
- `hooks/_gate_bypass_static.js`：无条件绕 gate（不写 consent）。
- `hooks/_tap_consent_objc3.js`：UIButton 查找 + sendActions（未证明主线程生效）。
- `scripts/pure_ops/parse_zero_plaintext.py`：新 hook 的解析器（已用旧 capture 验证）。
- `scripts/dyn/verify_mua_env.py`：活体 envelope 4/4 复算。

## 下一步（按优先级）

1. **主线程 NSInvocation**：构造 `NSInvocation` 调 `XYAuthPrivacyAgent confirmAgreementFrom:andPageName:`，用 `performSelectorOnMainThread:@selector(invoke)`；或对真正 hitTest 的 UIButton 用 `sendActionsForControlEvents:` on main queue（需要 main queue 可用，当前 `_dispatch_main_q` 方案未成功）。
2. **同一次首启内人工点同意**：清空后 spawn `xhs954_zero_plaintext2_capture.js`，在 0–10 秒内物理点红色同意；只看 as.rnote 是否出现，不重启 App。
3. 如果 gate bypass 后仍不注册，检查 `xy_consent_data.consentItems` 与 `XYAuthPrivacyAgent_AlignedKey` 的写入路径；当前 bridge 只写空 consent，说明 accept 逻辑还没走对。
4. 一旦出现 as.rnote：用 `parse_zero_plaintext.py` 直接抽 env/MUA globals 与 update/activate 的 `rq_all` 头，再写入 `GOLDEN_ZERO_CHAIN_20261112.md`。

## 2026-11-12 23:5x 突破（人工解锁 + 安全 hook）

用户手动解锁并在同一次首启内点“同意”后，两个卡点都定位了：

- `_env_cc790.js` 是杀 App 的元凶：单独加载即被 `coreservd` SIGKILL（07:39 crash，`termination by coreservd`）。已从所有采集 hook 移除。
- `_mua_env_attach.js` 的 env hook 在首启 env 构建时会停住（只出 `env_in len=61`，无 `env_out`）；已改为 **只读 globals，不 hook env**。
- 稳定组合：`hooks/_mua_globals_only.js` + `_reqhdr_writes.js`（`hooks/_safe_capture2.js`）。App 不再卡启动，`mua_globals` 非零，且首启全链请求全部出现。

已捕获（`artifacts/final_firstlaunch_20261112/`，等待 events.jsonl 落盘后解析）：

- cfg / update_device / register / activate / gch / profile / prb 的 URL、方法、请求体；
- update_device 与 activate 的 **24 个 NSMutableURLRequest 头**（含 `xy-common-params`、`xy-platform-info`、`user-agent`、`x-mini-*`、`x-legacy-*`、`X-Net-Core`、`Mode`、`X-raw-ptr` 等）；
- 与 09-09 fixture 对比：仅缺 `Content-Length` 和 **`shield`**（shield 由更低层注入，不在 NSMutableURLRequest 上）；activate 另缺 `x-mini-gid`（本次 activate 与 register 并发，gid 尚未返回）。
- 同时捕获 launch MUA globals（salt/priv/k/shared），可用 `scripts/pure_ops/decrypt_firstlaunch_mua.py` 解密同一 launch 的 `x-mini-mua` blob，得到本次首启 env 明文（第 1 项）。

结论更新（events 已落盘并解析）：

- 第 1 项已闭合：MUA env c=27/29/31/37（13 键/blob235）与 c=66（34 键/blob598）全部解密并逐字节重加密回原 blob；body `d` register 29 键/683、profile 99 键/7104 也逐字节重加密一致。详见 `docs/FIRST_LAUNCH_PLAINTEXT_20261113.md`。
- 第 2 项 wire 头闭合：`artifacts/final_full_20261113/` 的 update_device/activate 各 25 个 wire 头（含 122 字符 `shield`）+ body；`_shield_hook.js` 从 `XYSSHandle reqAuthorityWithHeaders:request:bodyData:` 返回值直抓。与 fixture 只差 `Content-Length`（可由 body 补）和 activate 的并发时序 `x-mini-gid`。



