# 懂车帝 iOS（com.ss.ios.auto / AutoMobile）

## 目标
- Bundle: `com.ss.ios.auto`
- 名称: AutoMobile（懂车帝）
- 范围: `aid=36`，首页 `/motor/brand_go/v8/brand/` 全离线签发 e2e
- 设备: iPhone 7 Plus / iOS 15.7.2 / rootless，UDID `RETIRED_DEVICE_UDID`

## 现状（2026-07-20）

| 阶段 | 状态 |
|------|------|
| 抓包 (BoringSSL/h2) | 已有 `capture/` + `docs/NETWORK.md` |
| 砸壳 | **主二进制成功** → `ipa/AutoMobile.decrypted`（cryptid=0）；12 Frameworks cryptid=0；3 个 appex 仍 cryptid=1（暂缓） |
| 签名短头 + Gorgon | ✅ **真公式①**（`scripts/sign_ios.py::sign_with_gorgon`） |
| Helios | ✅ digest32=AES-128-OFB **①**；seed4/hex32=**② 随机合法** |
| Medusa | ✅ 帧①；CT 首页②可过 / **写路径硬校验** → CT① 仍 OPEN（iter259：`c1=S0(e_r0[0])`①，S0[256]/TE OPEN） |
| 首页全离线 e2e | ✅ 纯主机 |
| **关注 POST e2e** | ✅ **混合通**（设备 `getFeatureHash` + **NSData body** → `is_following:true`）；纯主机仍缺 CT① |
| Frida | ✅ **仅**魔改 `systemagentd:27045` |

> **① 真公式 / ② 结构合法随机已 e2e / ③ 透传**：见 [`docs/SIGN_PURE_IOS.md`](docs/SIGN_PURE_IOS.md)。首页 = ①+② 闭环；关注写 = 混合 e2e 已通，纯主机待 CT①。

## 交付入口

- **首页纯主机** → [`docs/DELIVERY.md`](docs/DELIVERY.md) / `e2e_pure_offline_home.py`
- **关注混合 e2e（已通，勿刷）** → `.\.venv\Scripts\python.exe projects\dongchedi\scripts\verify_follow_devicesign.py`
- **完整交接** → [`docs/HANDOFF.md`](docs/HANDOFF.md)

## 危险事项（务必先读）

1. **Frida 只能连魔改 `systemagentd:27045`**（`add_remote_device`），**禁止** `get_usb_device()` / `get_device(UDID)`（那是原版 27042，会被检测闪退）。见 [`docs/FRIDA_MODDED.md`](docs/FRIDA_MODDED.md) / [`docs/FRIDA_CRASH_ROOTCAUSE.md`](docs/FRIDA_CRASH_ROOTCAUSE.md)。
2. **禁用运行时钩**：`Stalker.transform`、`Interceptor.attach(0xeacbe90)`、`Interceptor.attach(0xeabf0a0)`、深读非法指针、深扫 `ea5af50`——均已实测导致 `script has been destroyed` 或 `abort was called`。
3. **spawn 优先**，勿 attach 已挂起的后台进程（固定 ~25s 超时，非检测）。
4. **勿高频重试业务 e2e**（首页请求）——已通判据均为单次验证，服务端有软封风险，实测已通过的不要再刷。
5. **勿把 ② 随机合法写成 ①**：Medusa CT / Helios seed4/hex32 仍是客户端熵或未闭环公式，禁止在文档/代码里升级分类，除非有 ≥3 组同请求输入/输出对做出确定性字节对拍。

## 入口

### 抓包
```powershell
.venv\Scripts\python.exe projects\dongchedi\scripts\capture.py 50
.venv\Scripts\python.exe projects\dongchedi\scripts\parse_h2.py
```

### 砸壳（主二进制，若已完成可跳过）
```powershell
.venv\Scripts\python.exe projects\dongchedi\scripts\pull_encrypted.py
.venv\Scripts\python.exe projects\dongchedi\scripts\decrypt_dump.py
```

### 离线纯算签名（无需设备/Frida，日常复现用这个）
```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus
.\.venv\Scripts\python.exe projects\dongchedi\scripts\verify_sign_formulas.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_ios.py
```
```python
import sys
sys.path.insert(0, r"projects\dongchedi\scripts")
from sign_ios import sign_with_gorgon, sign_with_helios, sign_with_medusa
sign_with_gorgon("aid=36&device_platform=iphone&…")           # 短头+Gorgon
sign_with_helios("...")                                        # +随机合法 Helios
sign_with_medusa("...")                                        # +随机合法 Medusa（全离线头）
```

### 反编译
用 IDA Pro 打开 `ipa/AutoMobile.decrypted`；优先搜 `MSManagerML`、`initMSSdk`、`x-gorgon`、`x-argus`、`x-khronos`、`x-ladon`。线索见 `headers/SIGN_STATIC_HINTS.md`、`docs/UNPACK.md`。

## 关键产物路径
- `ipa/AutoMobile.decrypted` — 砸壳产物（分析用）
- `ipa/Frameworks/isecgm` — 安全相关 framework（含 SM3/SM4，已 cryptid=0）
- `headers/` — 符号/静态线索
- `docs/HANDOFF.md` — **完整交接（下一会话入口）**
- `docs/SIGN_PURE_IOS.md` — 签名算法总表（Gorgon/Helios/Medusa/①②③分类）
- `docs/MEDUSA_HELIOS.md` — Medusa/Helios 逐轮进展（§0.1–§0.37）
- `docs/FRIDA_CRASH_ROOTCAUSE.md` / `docs/FRIDA_MODDED.md` — Frida 闪退根因与魔改连接方式
- `artifacts/e2e_full_with_medusa_success.json` — 首页全离线头（含 Medusa+Helios+Gorgon）成功产物
- `artifacts/medusa_pure_complete.json` — Medusa 随机合法 e2e 完成判据
- `artifacts/medusa_ct_037_offline_diff.json` — Medusa CT leaf 离线证伪结果 + 下次短采清单

## 2026-10-28 瘦身

删除唯一 IDA 库 `ipa/AutoMobile.decrypted.i64`(9.1G)；项目 11G→1.2G。`ipa/AutoMobile.encrypted` 与 `.decrypted`、`artifacts/`、`capture/` 全部保留，需要时可从解密二进制重建 IDA 库（人工标注不恢复）。
明细：`artifacts/_cleanup_20261028/manifest.tsv`；重建方式：`artifacts/_cleanup_20261028/README.md`。
