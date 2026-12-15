# Vinted iOS 逆向项目

二手交易平台 Vinted 的设备注册 / 风控 / 签名 / 白盒谱系拆解。

## 样本锚点

| 项 | 值 |
|---|---|
| App | Vinted (FR 变体) |
| Bundle ID | `lt.manodrabuziai.fr` |
| 版本 | 26.42.0 (build 30260) |
| MinOS | 15.8.5 |
| IPA | `ipa/Vinted_26.42.0.ipa` (227,157,088 B) |
| IPA SHA256 | `20e132535e1eb8234e0e3fb21d24f435589d00def63b6b611197ce95a90d0a45` |
| 原始来源 | `D:\下载\Vinted 26.42.0.ipa`（2026-11-04 采集） |
| 主二进制 | `Vinted` thin arm64 97,734,544 B, UUID `403731c7b8a136aabd889422882ec671` |
| 加密 | **cryptid=1**, cryptoff=32768, cryptsize=79,872,000（FairPlay，App Store 渠道，SC_Info 在位） |
| tar 传输件 | `ipa/vinted_app.tar` SHA256 `bb55c4ef72f5db4ed69bc61961b5cf5600fcbc72fb1e41d4039e4f5adc43d5cb`（仅传输用） |

## 设备锚点（2026-11-04 本轮）

- iPhone 7 Plus / iOS 15.8.8 (19H422) / arm64 / UDID `RETIRED_DEVICE_UDID`
- rootless 越狱 `/var/jb`（Dopamine 系）；AppSync Unified 116.0 在位
- 魔改 frida：`coreservd`@27045（daemon `re.coreload.svc2`），原版 17.23.3@27042 未动
- 安装方式：主机解包 → tar 推送 → `/var/containers/Bundle/Application/7B6F1E2A-9C3D-4E5F-8A0B-1C2D3E4F5A6B/Vinted.app` → `uicache -p` + respring
- 项目记录的主设备 iPhone X（d40b43a0…）本轮不在线；用户拍板用 7 Plus

## 风控/设备指纹 SDK 家族（初查，静态复核见 docs/STATIC_RECON.md）

DataDomeSDK / FingerprintPro / Incognia (CoreWrapper+TrialWrapper+Wrapper) / BotSignalsSDKContract / ATOM / AdjustSigSdk / AppHarbrSDK / SecurityContract / FaceTecSDK / OndatoSDK

## 目录

```
ipa/               原始 IPA + extracted/ 解包 + 传输 tar
headers/           jtool2/IDA 结果（待砸壳后）
hooks/             目标专属 Frida 脚本（coldstart_v1.js = 冷启动全链捕获）
scripts/           签名/分析脚本（static/ = 静态分析用）
binary_analysis/   Mach-O 及 IDA 数据库（待）
capture/           流量与日志（coldstart1/ = 首轮冷启动）
artifacts/         取证/测试产物（static/ = 静态中间产物）
docs/              分析、进度与交接（STATIC_RECON.md 等）
```

## 用法

- 冷启动全链捕获：`ios-device` MCP `ios_frida(action="run", target="lt.manodrabuziai.fr", spawn=True, ttl=180, capture_dir=projects/vinted/capture/<新目录>)`，脚本 `hooks/coldstart_v1.js`
- 静态分析中间产物：`artifacts/static/`，综合报告：`docs/STATIC_RECON.md`

## 边界与未知

- 主二进制 FairPlay 加密 → 主程序代码/字符串静态不可读（R-03）；frameworks dylib 静态可读（cryptid 逐文件核验见 artifacts/static/macho_inventory.json）
- 设备注册链谱系表待动态捕获与静态交叉后填写（docs/GENEALOGY.md，待建）
- 检测对抗只做最小中和（ptrace/sysctl/jb 路径/线程名/getenv），未做完整性伪造；DataDome payload 可能携带越狱信号（动态观察确认）
