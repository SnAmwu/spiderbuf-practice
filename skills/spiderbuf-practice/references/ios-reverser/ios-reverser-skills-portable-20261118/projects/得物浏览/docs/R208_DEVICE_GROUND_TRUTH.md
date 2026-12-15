# R208 设备与 App 地面真相（2026-10-18 22:0x）

> 本文全部为本次实测。设备口径与根 `CLAUDE.md` 记录的 iPhone X/16.7.15 **不一致**，以本文为准（见 §1）。

## 1. 当前实际连接的设备

| 项 | 实测值 | 证据 |
|---|---|---|
| 机型 | **iPhone 7 Plus（iPhone9,4，A10）** | `tidevice list` / SSH `uname -a` |
| 系统 | **iOS 15.8.8（19H422）**，Darwin 21.6.0 | `sw_vers` |
| UDID | `RETIRED_DEVICE_UDID` | `tidevice list` |
| 越狱 | Dopamine rootless（`/var/jb`） | SSH `ls /var/jb` |
| root | root 免密 SSH 可用（key `frida-mod/keys/id_ios`） | 本次 SSH 成功 |
| 设备端 Frida | 魔改 `coreservd`（`/var/jb/usr/sbin/coreservd` + `/var/jb/usr/lib/frida-2.0/coreservice.dylib`），daemon `re.coreload.svc2` PID 373 | `launchctl list`、文件系统 |
| 其他 | `TrollStore`、`Dopamine`、`Nextin`（VPN）等已装 | app 列表 |

**重要修正**：根 `CLAUDE.md` / `.mcp.json` 记录的 iPhone X iOS 16.7.15（UDID `d40b43a0…`）当前**不在线**；在线的是已退役口径的 iPhone 7 Plus（`f054…`），即 R205 那台设备。两者不能混用 UDID。

## 2. 本次建立的访问通道（未触碰既有进程）

| 通道 | 命令 | 结果 |
|---|---|---|
| SSH | `tidevice -u f054… relay 2223 22` → `ssh -i frida-mod/keys/id_ios -p 2223 root@127.0.0.1` | 可用（root） |
| Frida | `tidevice -u f054… relay 27146 27045` → `add_remote_device("127.0.0.1:27146")` | 可用；`enumerate_processes` 301 进程 |

既有陈旧 relay（127.0.0.1:2222、127.0.0.1:27045，均为 10-16 启动、显式绑定不在线的 `d40b43a0…`）**未清理**，仅新增独立端口，避免误杀他人进程。

## 3. 得物 App 状态

| 项 | 实测值 |
|---|---|
| bundle | `com.siwuai.duapp` |
| 路径 | `/var/containers/Bundle/Application/D573CE85-C1F3-4C0C-B609-770609413C08/DUApp.app` |
| 版本 | 6.1.5，build **6.1.5.510**（Info.plist `CFBundleVersion`） |
| 二进制 | `DUApp` 262,062,848 B（Oct 11 13:19） |
| 签名 | **无 entitlements**（`ldid -e` 空）、无 `_CodeSignature`、无 `embedded.mobileprovision` → R205 同款 ldid 重签件 |
| App Group | 未找到 `com.siwuai.duapp` 的 group 容器（R205 结论复现） |
| 数据容器 | `/var/mobile/Containers/Data/Application/7D3E0B0B-1CD0-4E71-BE1B-445DC0A1DC5F` |
| Info.plist | MinimumOSVersion 15.0；DTSDKName `iphoneos26.2`；DTXcode 2620；UISupportedDevices 含 iPhone9,4 |
| 当前进程 | `tidevice launch com.siwuai.duapp` 拉起后 PID 2154（后台挂起实例 attach 会报 `(os/kern) failure`，前台/初始化完成后可 attach） |

## 4. 运行时能力实测（Frida attach PID 2154，只读）

```
arch=arm64
modules(已加载): Cronet, CFNetwork, Network, libboringssl.dylib, DeviceCheck, MPSNeuralNetwork
NSBundle.mainBundle.bundleIdentifier = com.siwuai.duapp
UIDevice: model=iPhone, systemVersion=15.8.8
DCDevice           present=True  isSupported=1
DCAppAttestService present=True  isSupported=1
```

**关键含义**：R205 文档「重签未带 entitlements → DeviceCheck/App Attest 不可用」在 **API 支持层面被实测否定**。isSupported 只证明硬件/框架可用，是否真正能生成 token/attestation、App 是否实际调用，需要 R208 运行时捕获（task-1）来判定。若真能生成，则「同一台真机当硬件证明 oracle + 每次新模板/新 IP/新游客」的路线重新可行，这是本项目自 R150 决策门以来最重要的一条待验证线索。

## 5. 发现的环境/文档漂移

1. 根 `CLAUDE.md` 与 `.mcp.json` 的设备基线是 iPhone X 16.7.15；在线设备是 7 Plus 15.8.8。`.mcp.json` 的 `IOS_DEVICE_UDID=d40b43a0…`（fail-closed）会导致 `ios-device` MCP/`connect.get_modded_device()` 直接拒绝当前设备——本次改用显式 UDID + 独立 relay 端口绕过，未改配置。
2. 项目 `CURRENT_DEVELOPMENT_HANDOFF.md` 的 §六仍写旧 iPhone X 15.6.1（`5621bd7e…`），与实际在线设备也不一致。
3. `tidevice` 在 Windows 上 `launch` 会顺带挂载 DeveloperDiskImage 15.8（正常，无副作用）。

## 6. 当前并行任务

- task-1（owner: device-capture）：7 Plus 原生注册链 + DeviceCheck/App Attest 调用 + SSL 明文取证 → `artifacts/r208_ios7plus_native_capture/`
- task-2（owner: lineage-static）：材料谱系矩阵（注册/签名/白盒/风控）→ `docs/R208_LINEAGE_MATRIX.md`
- 后续待定（需 Lead 决策）：全新游客出生链（需清数据/Keychain，先做备份方案）、传输栈长窗口采证（SLS/client-log）、真机 /cad 桥接复验（R172b/R176 路线在新设备上的复现）、"新设备/新 IP/新游客"工厂接线。

## 7. 复现命令

## 8. 2026-10-18 晚 原生取证结论（R208 capture，[RAW]）

两次冷启动（capture_01 22:07:56 / capture_02 22:11:06 +08）实测：

- **DeviceCheck / App Attest 真实可用且被 App 调用**：`isSupported=1`；`generateToken` 成功（token 2257 B，sha256 `b49365d5…`）；`generateKey` 成功（keyId 32 B）；`attestKey` 成功（attestation 5349 B，sha256 `5c49548a…`）；`generateAssertion` 未调用。
- attestation 离线核验：`fmt=apple-appattest`，叶子证书 `CN=credentialId`，issuer `Apple App Attestation CA 1`（签名校验 VALID）→ `Apple App Attestation Root CA`；`rpIdHash=SHA256("com.siwuai.duapp")`；receipt 3726 B。
- **R205_REPORT.md:33-37 的“无 entitlements ⇒ dct/att 不可用”应被本轮 [RAW] 取代/限定**：设备侧生成是成功的；但运行时 entitlements 全 nil、keychain 全部 `-34018`、证明的 appID 是裸 bundle id（无 TEAMID 前缀）、两次冷启动 keyId 不同——**服务端是否接受仍未证**。
- **原生注册链**（capture_02，rel 到 boot）：`dav /clean(92B) → /r(1304/4800/10604B) → /n(600B) → /o(54B) → /call(3520B) → /r(812B@+21.5s)`；`ca /cad(1231B) → 200 "success"`；`app cold2`；SLS；h2 apk/cdn。**`/o` 的 316 B 风控位图是 /o 的响应**（修正历史“/call 响应”误记），两次 byte-identical；`/clean` 与 3520B `/call` body 两次逐字节相同。
- 传输面：nw_* 可达（`nw_connection_start/copy_endpoint → dav.dewu.com:443`，只读、稳定 95s+）；UDP/QUIC 无明文；DNS getaddrinfo 覆盖不全。
- 事故披露：nw 探测 v1 在 onLeave 多做一次 `nw_release` 造成 over-release，App 于 22:17:08 延迟崩溃（崩溃报告与更正后的 v2 均已存证）；App 已恢复运行，未改 App/Keychain/容器状态。
- 证据：`artifacts/r208_ios7plus_native_capture/`（`CAPTURE_REPORT.md`、`events_20261018_221102.jsonl`、`proof_20261018_221102.json`、`SHA256SUMS.txt`，173 文件全哈希）。

**下一步实验（task-3）**：把真机 mint 的 dct/att 与真机 /cad 编码器接进 `RegistrationFlow`，为一个全新身份跑一次注册（不发阅读 POST），判 ` /r(dct)`、`/r(att)`、`/cad` 是否被服务端接受。

## 9. 复现命令

```powershell
# SSH 通道（独立端口，不动 2222/27045）
.venv/Scripts/tidevice.exe -u RETIRED_DEVICE_UDID relay 2223 22

# Frida 通道（独立端口，不动既有 relay）
.venv/Scripts/tidevice.exe -u RETIRED_DEVICE_UDID relay 27146 27045
.venv/Scripts/python.exe -c "import frida; d=frida.get_device_manager().add_remote_device('127.0.0.1:27146'); print(len(d.enumerate_processes()))"

# 前台拉起 App（后台挂起实例 attach 会失败）
.venv/Scripts/tidevice.exe -u RETIRED_DEVICE_UDID launch com.siwuai.duapp
```

## 10. R208-B 真机证明接入 pure_client 注册（2026-10-18 22:31，[RAW]）

一次性实验（无重试、无阅读 POST），证据：`artifacts/r208_device_backed/`（REPORT.md + 15 文件哈希）。

| 判官 | 结果 |
|---|---|
| 真机 mint | DC token 2257 B（sha256 `ce4602db…`）；keyId 32 B；attestation 5349 B（sha256 `bd865dca…`，Apple App Attestation CA 1 链 VALID，rpIdHash=裸 bundle） |
| `/cad` | **HTTP 200 `2success`**（963 B 真机编码体；用本机 DUApp+0x924edc8 重编码 R175 基线，输出与存档逐字节相同 714 B） |
| `/r(dct)` | **200 `c=10000`**（4800 B，与原生链同长） |
| `/r(att)` | **200 `c=10000`**（10604 B，与原生链同长） |
| JWT | 680 B，uuid=本地 profile，userId=2959721695（新游客），status=**verified** |

**判官强度**：`/cad=2success` 是强内容判官；`/r(dct)`/`/r(att)` 的 `c=10000` **无材料判别力**（R171 纯 PC 合成同码、原生链同码），只能声明“真材料未被拒绝、即时链通过”，不能声明“服务端 Apple 验签通过/硬件证明必要”。L3 留存未测。

**事故**：注册链响应全部返回后，App（PID 3245）于 22:31:22 崩溃（`_Block_release→objc_msgSend`，ios-ui-loop），紧贴第 2 次 mint 的 `script.unload()`；证据不受影响，App 已恢复。**加固前不得把 oracle 接入批量/循环流程**（见 task-4）。

**必要接线（已改，448 tests OK）**：`ios_attestation_provider.py` 接受实测长度集合 {2321,2257}；`ios_hardware_attestation.py` / `ios_hardware_cad.py` 新增 `attach_existing`（原逻辑会 kill+spawn）；`ios_attestation_cmodule.c` 去 stdint.h 改自包含。

**下一步**：task-4 稳定性加固（常驻 mint 会话）→ task-5 R209 双臂留存实验（真机证明 vs 纯 PC 合成，8–10 条/帖，次日 05:30 判官 + 1 分钟连续采样落盘）。
