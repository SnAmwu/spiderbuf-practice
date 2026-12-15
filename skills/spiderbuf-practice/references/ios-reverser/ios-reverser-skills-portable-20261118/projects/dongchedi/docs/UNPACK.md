# 砸壳记录 — AutoMobile（懂车帝）

日期: 2026-07-15

## 1. cryptid 确认（设备端 otool）

路径: `/var/containers/Bundle/Application/76AB6AD3-CDAD-4053-A343-4EC7E0CD8FFE/AutoMobile.app/AutoMobile`

| 字段 | 值 |
|------|-----|
| LC | `LC_ENCRYPTION_INFO_64` |
| cryptoff | **159744** (0x27000) |
| cryptsize | **4096**（仅 1 页） |
| cryptid（砸前） | **1** |
| 文件大小 | **434412704** (~414 MB) |

## 2. 方案尝试

### A. bfdecrypt（未成功产出）
- dylib: `/var/jb/Library/MobileSubstrate/DynamicLibraries/bfdecrypt.dylib`（Filter=`com.apple.UIKit`）
- 已写 prefs: `/var/mobile/Library/Preferences/com.level3tjg.bfdecrypt.plist` → `com.ss.ios.auto=true`
- `uiopen --bundleid com.ss.ios.auto` 可拉起进程
- 数据容器 Documents（`.../C6E49F9B-.../Documents`）**未出现** `decrypted-app.ipa` / `ipa/`（等待 ~90s）
- 可能原因: ElleKit 未注入 / prefs 域未读到 / App 加固干扰。未再纠缠。

### B. Frida 内存 dump（成功）
参考 `projects/kuaikan/scripts/decrypt_dump.py`：

1. `scripts/pull_encrypted.py` — usbmux+SFTP 拉加密主二进制 → `ipa/AutoMobile.encrypted`
2. `scripts/decrypt_dump.py` — spawn `com.ss.ios.auto` → 读 `base+cryptoff` 共 4096 字节 → 覆写加密段 → **cryptid=0** → `ipa/AutoMobile.decrypted`

校验:
- cryptid=0
- 明文页熵 ≈ 6.43（非密文）
- head: `2821082a082900510600001408044039...`（arm64 指令形态）

## 3. Frameworks / PlugIns

### Frameworks（全部 cryptid=0，无需再砸）
ByteRTCNICOExtension, DCDFrameworkTester, RealX, RealXAudio, RealXBase, TTFFmpeg, VolcEngineRTC, boringssl, byteaudio, bytevc1enc, **isecgm**, libvcn

已额外拉回: `ipa/Frameworks/isecgm`（445792 bytes, cryptid=0）

### PlugIns（均 cryptid=1，签名主路径可暂缓）
| appex | cryptoff | cryptsize | cryptid |
|-------|----------|-----------|---------|
| AMNotificationServiceExtension | 118784 | 4096 | 1 |
| DCDIntentHandler | 32768 | 4096 | 1 |
| DCDWidgetExtension | 983040 | 4096 | 1 |

MetaSec / MSSDK / TTNet / gorgon 等**静态链进主二进制**，不在独立 encrypted framework。

## 4. 静态线索（已抽）

| 文件 | 内容 |
|------|------|
| `headers/SIGN_STATIC_HINTS.md` | 签名栈入口建议 |
| `headers/key_sign_classes.txt` | 设备 strings 过滤 |
| `artifacts/sign_related_strings.txt` | 主机全量相关字符串 |
| `artifacts/device_strings_sign.txt` | 设备侧 ObjC 片段 |

关键字面量: `x-gorgon` / `x-argus` / `x-khronos` / `x-ladon`；类 `MSManagerML`、`initMSSdk`、`TTNetworkManager`、`BDMetaSecInterface`。

## 5. 反编译入口

IDA 已对 `AutoMobile.decrypted` 启动分析（大文件，`.i64` 可能需较久）。  
静态入口（含离线 ADRP xref，不依赖等 IDA 完成）见:

- `docs/SIGN_STATIC_ENTRY.md`
- `docs/SIGN_REUSE_VS_DY.md`

要点: `x-gorgon` xref → TTNet 白名单 `0x10f117ef4`；真路径 `initMSSdk`=`0x110d76924` + `MSManagerML`。

勿对业务接口高频重试无效签名（风控软封设备）。
