# 小红书（com.xingin.discover）iOS 逆向

> **当前入口**：本文件 → [`docs/INDEX.md`](docs/INDEX.md) → [`docs/AUDIT_20261021.md`](docs/AUDIT_20261021.md)
> 最后整理：2026-10-21（清理归档见 [`archive/2026-10-21-cleanup/`](archive/2026-10-21-cleanup/README.md)）
> **注意**：`docs/` 里 9 月以前的文档大多已归档；旧 README 里的命令/账号/设备已失效。

## 现在是什么状态

技术纵深很深、收尾很浅：算法与设备链路的核心已打通，但「合成设备发码」始终没闭环，9/24 之后停更。
完整证据与卡点见 [`docs/AUDIT_20261021.md`](docs/AUDIT_20261021.md)。

| 能力 | 状态 | 关键证据 |
|---|---|---|
| x-mini sig/nsig/s1/mua 纯算 | ✅ 离线自检通过 | `scripts/xhs_sign.py` `__main__` |
| shield 纯算 | ✅ 61/61 抓包逐字节对拍 | `scripts/shield_crypto.py` `__main__` |
| 设备注册/激活/bootstrap | ✅ 200/code=0（9/6 全链判官） | `artifacts/e2e_fullenv_20260906.json` |
| 大陆短信登录 | ✅ login code=0 | `capture/oneshot_login_19173105770.json` |
| 资料修改 | ✅ pre_save/save + me 回读 | `artifacts/login_retest_20260906.json` |
| 纯协议自登录 | 🟡 9/23 单次，下游未验证 | `capture/selflogin_session_6517587562.json` |
| 点赞/关注 | 🟡 9/23 单次 code=0（无原始抓包） | `artifacts/LIKE_FOLLOW_SUCCESS_20260923.json` |
| App Attest/DeviceCheck | 🟡 生成+自验，服务端未过 | `scripts/app_attest.py`、`artifacts/dvf_*` |
| 合成设备发码 | ❌ 未闭环（-13002/-14006/216） | `capture/proto_6517.log` |

## 目录

```text
projects/xiaohongshu/
├── README.md                  # 本文件（当前入口）
├── docs/                      # 20 篇：INDEX.md 总索引 + AUDIT + 技术文档
├── ipa/                       # 33 个文件 / 25.3 GB：版本与角色见 ipa/README.md
├── scripts/                   # 39 个 py：核心库 + 证据采集 runner（见 scripts/README.md）
├── hooks/                     # 25 个活跃 Frida hook + agent/ 源码
├── capture/                   # 429 文件 / 130 MB：原始抓包/转储/Keychain
├── artifacts/                 # 585 文件 / 45 MB：按实验点整理的结果
├── webapp/                    # v2 slot 控制台（实验脚手架，见 webapp/README.md）
├── binary_analysis/           # GF DAG / SM3 / XVM S1 字节码
├── downloads/                 # rednote_shield SDK Python 移植
└── archive/                   # 2026-07-27 旧脚本 + 2026-10-21 清理归档（可还原）
```

## 快速验证（离线，不连设备）

```powershell
# 算法自检
.venv\Scripts\python.exe projects\xiaohongshu\scripts\xhs_sign.py
.venv\Scripts\python.exe projects\xiaohongshu\scripts\shield_crypto.py
.venv\Scripts\python.exe projects\xiaohongshu\scripts\xhs_device.py

# 控制台（v2，实验性；当前已知不稳定）
.venv\Scripts\python.exe projects\xiaohongshu\webapp\server.py --port 8787
```

## 硬约束（保留）

- 设备：iPhone X / iOS 16.7.15 / palera1n rootless；Frida 只走项目 `.venv` + 魔改 agent，详见根 `CLAUDE.md`。
- 版本三件套必须一致：`9.45.2 / 9452801 / 14502…`（出网层 Version/Build 与 xy build 不一致会 -100）。
- 线上写端点：同端点 ≤3 枪、写操作只在全链离线对齐后打；本项目历史脚本里的一次性探针已归档，不要直接批量重放。
- `capture/`、`artifacts/`、`ipa/`、`webapp/data/` 含账号/会话/私钥材料，不要外传。

## 2026-10-28 瘦身

删除 9.38 `.i64`(6.4G)、注入中间件 1.47G、`.raw`/9.45 旧 dump/IDA 日志；`ipa/` 25.9G→17.5G。9.45.2 主库 `discover.9452.proper.bin.i64`、9.38 unpacked IDB、`r*.bin` 原始 dump、`discover_app_9452.tar` 全部保留。`ipa/README.md` 的“还可继续回收”表已按执行结果更新。
明细：`artifacts/_cleanup_20261028/manifest.tsv`；重建方式：`artifacts/_cleanup_20261028/README.md`。
