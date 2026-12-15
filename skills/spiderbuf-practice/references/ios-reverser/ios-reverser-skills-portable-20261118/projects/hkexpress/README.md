# HKExpress iOS 逆向项目

HK Express（香港快运）App `com.hkexpress.ios` v4.28.0 (739)，App Store 渠道。
分析目标：冷启动设备注册全链（传输层+网络层）、风控/签名/白盒谱系、iOS 15 真机无法启动问题。

## 设备与环境

- iPhone 7 Plus (iPhone9,4) / iOS 15.8.8 (19H422) / rootless 越狱 (Dopamine) / UDID `RETIRED_DEVICE_UDID`
- 魔改 frida：`coreservd@27045`（`re.coreload.svc2`），主机用项目 `.venv` frida 17.15.3
- 连接：`connect.get_modded_device()`（`IOS_DEVICE_UDID` 指定完整 UDID）

## 目录

- `ipa/` — 设备拉取的 app bundle（`app.tar` 72MB；`extracted/` 解包）
  - 主二进制 HKExpress SHA256 `d8c7fd41ab20c9b84f1e418eab409ae263331b17041af88c2577484a2bf038a1`，cryptid=1 但 cryptsize 仅 4096B（53248..57344），其余 __TEXT 明文可析
  - main.jsbundle（Hermes v96，17MB，明文）SHA256 `e6363b46934249de1b35be2bda3950c75a8ef152bc2ea8436e2ebe8fcb3eed47`
- `binary_analysis/main.hasm` — Hermes 反编译（hbc-decompiler，80MB）
- `hooks/coldstart_fullchain.js` — 冷启动全链 hook（TLS 双栈/NW/DNS/CCCrypt/SecItem/SecKey）
- `scripts/run_coldstart.py` — spawn+采集器；`parse_capture.py` — h2/HPACK 离线解码；`sbd_stub.c` — SelfBagDropFramework stub 源码
- `capture/cold_*` — 三次冷启动采集（events.jsonl + transcript.txt）
- `docs/AUDIT_20261028.md` — 审计与谱系交付（入口文档）

## 启动修复（关键）

App 声明 MinimumOSVersion=15.6 但内嵌 `SelfBagDropFramework` minos=16.2，引用 iOS 15 缺失的
Foundation/libobjc/libswift 符号（`_$s10Foundation10URLRequestV19_bridgeToObjectiveC...`、
`_objc_retain_xN` 等），dyld 在 main 前 abort（10/10 崩溃一致）。
修复：该框架仅被主程序导入 12 个 Swift 符号（行李自助托运功能，与注册链无关），
替换为设备上 clang-16 编译的 stub（`scripts/sbd_stub.c`，导出同名 12 符号），ldid 重签。
原框架备份：设备 `/var/jb/tmp/hkx/backup/SelfBagDropFramework.orig`
（SHA256 `80ed5d4254279244c102c435d618ebf252895d5cb1bb6cf88a41105476801371`），
恢复 = 拷回 + `ldid -S`。

## 纯协议客户端（阶段 2 交付）

- `scripts/hkx_client.py` —— 纯协议纯算航班查询客户端（无真机/浏览器依赖）
  - 每次运行合成全新设备画像（机型池/OS 池/新 UUID deviceId/QM 会话参数）
  - 请求链：暖 cookie(content-management) → Akamai `_bm` → QM 前置埋点 → `POST /i/flt-booking-query/public/v1/availability/search`
  - 判官：响应含所请求 O&D 的真实航班（flight_number+时刻+票价）；e2e 3/3 通过（UO854/UO622/UO618）
  - 用法：`.venv/Scripts/python.exe projects/hkexpress/scripts/hkx_client.py HKG NRT 2026-11-20 [--trip DEST2 DATE2]`
- `docs/PROTOCOL_E2E.md` —— e2e 记录与单变量结论（application_code 枚举）
- `docs/ALIGNMENT.md` —— 传输/网络层与真机 transcript 对齐报告（_bm 503 与真机逐字节一致）
- `docs/RISK_LINEAGE.md` —— 风控谱系表（来源四类+生命周期+判官；hCaptcha 限流策略 15/60s）
- `docs/PROGRESS.md` —— 增量进度（每 20 分钟自动化任务维护）

## 复现

```powershell
$env:IOS_DEVICE_UDID='RETIRED_DEVICE_UDID'
.venv/Scripts/python.exe projects/hkexpress/scripts/run_coldstart.py 100   # 采集
.venv/Scripts/python.exe projects/hkexpress/scripts/parse_capture.py projects/hkexpress/capture/<dir>
```
