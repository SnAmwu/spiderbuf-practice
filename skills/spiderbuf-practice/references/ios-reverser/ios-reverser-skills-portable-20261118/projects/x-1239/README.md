# x-1239 — X (Twitter) 12.39 NFB+TWI mod IPA 静态+动态分析

样本: `X_12.39_NFB+TWI_@tkdashen.ipa` (274,844,233 B)
SHA-256: `ea0105655f78e727b383acbc941276bad07bcbe5e2129bae2cfd83867d49d757`
来源: Telegram (@tkdashen), 下载目录副本不入库; 原始件在 `ipa/`, 解包在 `ipa/extracted/`。

## 目标
1. IPA 推送安装到 iPhone 7 Plus (iOS 15.8.8, rootless, UDID RETIRED_DEVICE_UDID…36f9)
2. 静态: 设备注册 / 风控 / 签名 / 白盒 谱系拆解
3. 动态: 魔改 frida (coreservd@27045) 冷启动设备注册全链采集 (传输层+网络层, 请求+响应)

## 结论速览
- 安装: appinst ✓ (需全量 ldid -S 重签, 打包者漏签 IOSSecuritySuite SPM 产物)
- 静态: [docs/STATIC_LINEAGE.md](docs/STATIC_LINEAGE.md) — 注册=TFN DeviceTokenManager+guest/activate+App Attest; 风控=Socure/Sardine/Castle/IOSSecuritySuite; 签名=OAuth1.0a(HMAC-SHA1)+OAuth2 bearer; 白盒=PalmAPISaas(SM4+AES), 主链无白盒
- 动态: [docs/DYNAMIC_COLDSTART.md](docs/DYNAMIC_COLDSTART.md) — run8_spawn 完整注册链 (oauth2/token→guest/activate→VerifyAppleIntegrityAttestationV2), ck/CS 提取, OAuth 1.0a 签名离线逐字节对拍 ✓
- 审计: [docs/AUDIT.md](docs/AUDIT.md) — 16面覆盖 + 未知项 + 回滚记录

## 目录
```
ipa/               原始 IPA + extracted 解包 (untrusted, 只读)
hooks/             x_coldstart_fullchain.js (冷启动全链 hook)
scripts/           cryptid_sweep / stringsx / wb_scan / parse_h2_flows /
                   coldstart_capture(spawn) / coldstart_launch_capture(launch+attach) / tcp_relay
capture/           coldstart_run1..8 (run8_spawn 为最终成果; run3/6 为对照)
artifacts/         preferences.plist 备份/补丁、attestation_object.b64、relay/ssh 日志
docs/              交付文档
```

## 复跑
```powershell
# 前提: 设备代理指向可达出口 (见 DYNAMIC 文档"网络打通"), ssh -R 7894 隧道在位
CAPTURE_SECONDS=300 .venv/Scripts/python.exe -I projects/x-1239/scripts/coldstart_capture.py
.venv/Scripts/python.exe -I projects/x-1239/scripts/parse_h2_flows.py projects/x-1239/capture/<run>
```

## 网络环境注意 (国内)
设备 Wi-Fi 原代理指向 192.168.1.5:7892 (死点)。本次走: 手机 Wi-Fi 代理=127.0.0.1:7894 ← ssh -R (usbmux ssh) ← 主机 clash 127.0.0.1:7892。`twitter/google` 直连均被墙 (DNS NXDOMAIN), 必须代理。分析后已回滚 (见 AUDIT)。
