# yidui (伊对 iOS) — 逆向工程工作区

目标：`me.yidui` / Idui 8.6.700 (build 3) / Team `D83MP378UQ`
场景：全新安装、**从未启动**的设备注册冷启动全链取证。

## 目录

```
ipa/                原始 Idui.app.tar + 解包后的 Idui.app（含 100MB 主二进制）
hooks/              Frida 纯原生 hook（冷启动全链 / MLSign 探测 / 密码学原语）
scripts/            Mach-O 解析、TLS flow 配对、冷启动 runner
capture/coldstart_run1/
                    events.jsonl（1068 事件）+ blob_*.bin（686 块）+ flows.jsonl（49 条）
artifacts/          me.yidui.plist（首启后 UserDefaults 快照）
docs/               分析报告
```

## 快速使用

```bash
# 静态：cryptid / 段表
.venv/Scripts/python.exe projects/yidui/scripts/parse_macho.py projects/yidui/ipa/Idui.app/Idui

# 重新配对 TLS 明文 -> 请求/响应
.venv/Scripts/python.exe projects/yidui/scripts/parse_flows.py

# 冷启动抓包（会 spawn App；输出目录必须不存在）
CAPTURE_SECONDS=150 .venv/Scripts/python.exe projects/yidui/scripts/coldstart_capture.py
```

## 关键约束（本目标实测）

- 设备实际为 **iPhone 7 Plus / iOS 15.8.8 / UDID RETIRED_DEVICE_UDID…**，与 `CLAUDE.md` 记录的 iPhone X / 16.7.15 不一致；本轮按实际在线设备取证，未改动设备状态。
- 设备 Frida 入口固定 27045（魔改 coreservd），relay 命令行 UDID 已核 = RETIRED_DEVICE_UDID…。
- 魔改 agent 无 ObjC bridge；`MLSign*` 为 Swift-only 类型，`objc_getClass` 全部返回 null。
- 主二进制 `cryptid=1`，但加密区间仅 `cryptoff=0x4000` / `cryptsize=0x1000`（__text 前 4KB），其余 100MB 可静态读。
- 冷启动注入装了最小痕迹清洗（线程名 / 越狱路径 / P_TRACED / ptrace）。这是对运行环境的干预，报告中单独标注。

## 文档入口

| 文档 | 内容 |
|---|---|
| **[docs/DELIVERY_FINAL.md](docs/DELIVERY_FINAL.md)** | **签名链纯算交付 v2（当前权威）** |
| **[docs/HANDOVER.md](docs/HANDOVER.md)** | **交接与收尾手册（含唯一未闭合项的验证步骤）** |
| [docs/DEVICE_ENROLLMENT_AUDIT.md](docs/DEVICE_ENROLLMENT_AUDIT.md) | 设备注册审计（skill 模板，16 面） |
| [docs/PURE_ALGO_PROGRESS.md](docs/PURE_ALGO_PROGRESS.md) | 纯算还原进度总账 |
| [docs/ANALYSIS_20261027.md](docs/ANALYSIS_20261027.md) | 第一轮综合报告（静态+动态+谱系） |
| [docs/SIGN_AND_TRANSPORT_20261028.md](docs/SIGN_AND_TRANSPORT_20261028.md) | 传输/网络全链拆解（签名部分已被 v2 取代） |
| [docs/SDK_INVENTORY_AND_COVERAGE.md](docs/SDK_INVENTORY_AND_COVERAGE.md) | SDK 清单与上报覆盖核对 |

## 纯算脚本

统一入口 `scripts/sign_yidui.py`：

```bash
# 回归自检（28 项断言）
.venv/Scripts/python.exe projects/yidui/scripts/sign_yidui.py selftest

# RcSign：入参 -> 密文（已验证 8/8）
.venv/Scripts/python.exe projects/yidui/scripts/sign_yidui.py rcsign \
  --imei "" --idfv <IDFV> --lon 0.0 --lat 0.0 --network wifi

# X-Sign：打印规范串 / 生成签名（secret 作为入参）
.venv/Scripts/python.exe projects/yidui/scripts/sign_yidui.py spec --spec request.json
.venv/Scripts/python.exe projects/yidui/scripts/sign_yidui.py xsign --spec request.json --secret '<secret>'

# 字段级加密（captcha / 实名 / 身份证 / 地理坐标）
.venv/Scripts/python.exe projects/yidui/scripts/sign_yidui.py fieldenc --text 13800138000
```

底层模块：`pure_rcsign.py`（`--verify` 跑抓包对拍）、`pure_xsign.py`（`--verify-capture`）、
`pure_legacy_token.py`（旧版 `YiDuiToken` + STS `sign`，`--verify` 35/35）。
