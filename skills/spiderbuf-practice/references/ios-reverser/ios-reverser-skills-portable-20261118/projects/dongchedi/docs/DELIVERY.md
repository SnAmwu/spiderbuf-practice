# 懂车帝首页 — 纯主机交付说明

日期: 2026-07-17  
范围: `GET /motor/brand_go/v8/brand/`（`aid=36`）

## 交付结论

**首页签名已可纯主机生成并 e2e 成功，运行时不依赖设备 / Frida。**

| 判据 | 状态 |
|------|------|
| 主机生成短头 + Gorgon + Helios + Medusa | ✅ `sign_ios.sign_full_offline` |
| 首页 http200 + `status:0` | ✅ `e2e_full_with_medusa_success.json`；复验 ✅ `e2e_pure_offline_home_success.json`（2026-07-17，`sign_full_offline` 零设备） |
| 运行时无 Frida / 无真机 | ✅ 纯 Python（`.venv`） |

分类纪律（勿把 ② 写成 ①）：

- **① 真公式**：短头、Gorgon、Helios digest32（AES-OFB）、Medusa hdr20/布局/T21 帧结构  
- **② 结构合法随机（首页已接受）**：Helios seed4/hex32、Medusa CT/var2/tag3 → `os.urandom`  
- **③ 配置透传**：`x-ss-dp=36`；Helios 明文里的 `deviceId` 常量（`HELIOS_DEVICE_ID`，一次采集嵌入，非运行时读设备）

设备字节级对拍（档位 E）**不是本交付必要条件**；细节见 `HANDOFF.md` / `MEDUSA_HELIOS.md` §0.37。

## 怎么用（零设备）

```powershell
cd e:\PythonCodeObject1\ios_reverser_opus
.\.venv\Scripts\python.exe -c "import sys; sys.path.insert(0,r'projects/dongchedi/scripts'); from sign_ios import sign_full_offline; print(sign_full_offline('aid=36&device_platform=iphone&…'))"

# 单次首页 e2e（最多 1 次 HTTP，失败即停，无设备回退）
.\.venv\Scripts\python.exe projects\dongchedi\scripts\e2e_pure_offline_home.py
```

Cookie：脚本会从既有 `artifacts/e2e_*_success.json` 的 `Set-Cookie` 里取 `odin_tt`（透传，非签名算法）。

## 关键产物

| 路径 | 含义 |
|------|------|
| `scripts/sign_ios.py` | 纯算主库 |
| `scripts/e2e_pure_offline_home.py` | 纯主机 e2e（推荐复验入口） |
| `artifacts/e2e_full_with_medusa_success.json` | 首次全离线含 Medusa 成功 |
| `artifacts/e2e_pure_offline_home_success.json` | 纯主机复验成功（若已跑过） |
| `docs/HANDOFF.md` | 完整交接 / 禁钩 / 勿刷 e2e |
| `docs/SIGN_PURE_IOS.md` | 算法总表 |

## 风控

已通判据勿高频重刷首页。复验最多 **1 次**；连续失败立即停手。
