# Frida hook 污染同盾 → 设备下单「交易异常」

> 2026-08-05 实锤。用户确认：hook 期间/之后 App 下单页 ORDER_ABNORMAL；**干净重启 App 后恢复可下单**。

## 铁律

1. **对 SamClub 做 `encryptDeviceInfo` / SM4 / 重 SSL 全家桶 hook，会污染当次 FM collect**  
   → 服务端给该 blackbox（乃至会话）打上交易风险 → **App UI 与协议 commit 都会「当前交易存在异常」**。
2. **profile.json `code=000` 不等于交易可信**。污染后的 box 仍可能 000，但 commit 必 ORDER_ABNORMAL。
3. **禁止**在用户要正常点单时：
   - hook `encryptDeviceInfo` / FM packer / SM4
   - stub `exit`/`_exit`/`abort`（卡死进程）
   - 对挂起后台进程反复 attach（超时 + 状态脏）
4. **允许的轻量路径**（历史上 commit Success 用过）：
   - spawn + **只读** `+[SCTDReporterTool blackBox]`（= `FMDeviceManager.var1()`）
   - 可选：只 sniff `SSL_write` 里的 `device-token` / header（不碰 encrypt）
   - 拉完 **立刻 detach**，不要挂着 Interceptor 让用户去点单
5. 拉完 box 后若要协议 commit：用 **刚读到的 SDK blackBox**，不要用 offline 重 POST 同 plain 的 tokenId。
6. 污染恢复：**杀进程冷启动 App**（用户侧已验证有效）。不要清 mmkv/登录态。

## 证据

| 操作 | 设备 UI 下单 | 协议 commit 同 box |
|------|-------------|-------------------|
| 无 hook 冷启动 | 可下单 | — |
| 轻量 spawn 只读 blackBox（`_spawn_pull_live_td.py`） | 未破坏（当时） | **Success** `3466372274839494991` bb=`5IPV1785858445683OnCoXIr2b` |
| encrypt+SM4+SSL 全家桶 dump | **交易异常** | ORDER_ABNORMAL（含「同次 collect SDK bb」） |
| offline 重加密同一 plain → profile 000 | — | ORDER_ABNORMAL |
| 设备 NSURL 重 POST 同一 SM4 body | — | ORDER_ABNORMAL；且 **不更新** `SCTDReporterTool.blackBox` |

## IDA 结论（业务壳，非 FM 内部）

- `+[SCTDReporterTool blackBox]` → `FMDeviceManager.sharedManager` → **调用 `var1` 函数指针** 取 NSString box。
- `startConfigFMDeviceSDK`：`allowd` / `noLocation` / `noIDFA` / `noDeviceName` / `profileUrl` / `partner=sam` / `appName=ios` / `callback` / `timeLimit=15`，再调 `var0`(init config)。
- `publicParams`：blackbox + lat/lng（无定位则 0）+ gps* + `appType=ios` + `appChannel=iOS` + `UUID=getIMEI` + `localid=""` + `userId`。
- `jsonTDWithParams:`：若 `debugTongDunDataSwitch` 开则直接用 `debugCustomizeTongDunData`；否则 publicParams merge → JSON → Base64 = `tongDunReportData`。
- **业务层不校验 box 算法**；信任在同盾服务端 + 山姆 commit 风控。

## 对 Path B（纯本地 batch）含义

- offline encrypt 字节级 KAT + profile 000 **仍不够** commit。
- 缺口在 **FM 签发路径/会话信任**（及可能的 collect 环境完整性），不是 SM4/zlib。
- 批量伪装设备：身份 patch 可 profile=000；**过 commit 仍要未污染的 SDK 级 box，或完整还原 FM collect 且无 hook 指纹**。
- 调试时：**协议侧 commit 验证用轻量只读 bb**；** enc dump 与 commit 验证时间隔离**，dump 后冷启动再让设备自用。

## 脚本

| 脚本 | 用途 | 是否可在「要保设备可下单」时跑 |
|------|------|------------------------------|
| `_spawn_pull_live_td.py` | 轻量拉 bb + header | ✅ 短窗口，完事 detach |
| `_hook_live_order_full.py` / `td_*plain*dump*` / encrypt hooks | 静态/算法取证 | ❌ 会污染；用完必须冷启动 |
| offline `fetch_long_blackbox` | profile 实验 | ✅ 不碰设备进程；**token 勿当 commit 用** until 证明 |
