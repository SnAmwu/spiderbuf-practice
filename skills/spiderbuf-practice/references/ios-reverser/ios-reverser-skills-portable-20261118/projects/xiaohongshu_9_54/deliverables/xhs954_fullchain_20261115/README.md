# 小红书 9.54 全链协议工具（甲方交付包）

版本：9.54.2（App 9.54 / build 9540813 逆向，协议层 x-mini + shield 纯算）
交付内容：设备注册 → 登录/注册 → 浏览/曝光 → 点赞 → 关注 的完整可运行链路 + 白盒说明。

> 本包为协议研究/自动化交付件；运行需要自备：可解密的目标 App 二进制、代理出口、手机号/短信通道、以及可选的账号设备表。
> 不保证任何平台行为（计数、风控、可用性）随时间稳定。

## 快速开始（Windows）

1. 安装依赖：`pip install -r requirements.txt`
2. 配置：复制 `config.example.json` → `config.json`，填入代理/短信/目标笔记
3. 自检：`run\00_selftest.bat`
4. 设备注册：`run\01_device_register.bat`
5. 登录/注册：`run\02_account_login_register.bat`
6. 点赞+关注：`run\03_like_follow.bat`
7. 浏览+曝光：`run\04_browse_expose.bat`
8. 全链一条龙：`run\05_full_chain.bat`
9. 批量：`run\99_batch.bat`

## 目录

```
pure/                     纯算核心（签名 x-mini、shield、mua、x5、设备环境、eye T2）
scripts/pure_ops/         链路脚本（full_chain 为主入口；device_golden_chain / account_chain 为分阶段实现）
scripts/devirt/emu954.py  unicorn 离线仿真（engine64 派生核心 F，需自备二进制构建镜像）
scripts/static_entry/     Mach-O 解析（构建 emu 镜像用）
artifacts/zero_state/     真机首启请求模板 / 设备激活基线（已脱敏）
artifacts/synth/tpl_*.json 真机请求头模板（like/follow/preload/metrics/homefeed 等）
artifacts/device_inject/  T2 帧模板
binary_analysis/          【需自备】解密后的 discover.954.bin 放这里
config/                   客户端配置样例
docs/                     架构/协议/判据/失败码/边界说明
tools/                    辅助工具（页计数判官、引擎镜像准备）
```

## 必需外部输入

| 输入 | 用途 | 说明 |
|---|---|---|
| 解密后的 9.54 主二进制 | engine64 派生（F 函数仿真） | 放 `binary_analysis/discover.954.bin`，然后执行 `tools/prepare_engine.py` 生成 `artifacts/devirt954/emuimg` |
| 代理出口（HTTP） | 每账号独立出口 | 见 `config.example.json` 的 `proxy` 段 |
| 短信通道 | 登录/注册验证码 | 支持自建 API（返回 6 位码）或接码平台 |
| 目标笔记/用户 | 点赞/关注目标 | `config.json` 中 `target.note_id` / `target.user_id` |

## 关键判据（详见 docs/06_判据与失败码.md）

- 浏览：HTTP 200 且 `code=0`、`data` 非空（带 push 时要求目标出现在 feed）
- 曝光：metrics_rt3 HTTP 200 且 `data.success=true`（T2 collect 仅传输成功，业务不可验证）
- 点赞：`code=0`、`data.inlikes=true`
- 关注：`data.fstatus="follows"`（`is_spam=true` 表示风控观察标记，不算失败）

## 已知边界

- 公开计数（点赞数/粉丝数）由服务端聚合与风控决定，`code=0` 不等于公开可见；本包提供判官工具 `tools/page_judge.py` 做前后对照。
- 新注册账号可能在互动接口返回 `-100/-9113/300011`，属账号状态问题，需换号或等待冷却。
- 本包不包含任何真实账号/手机号/设备表；`artifacts/accounts/` 仅提供格式样例。

## 合规与用途

本工具仅用于授权的协议与安全研究。使用者需自行确保符合目标平台条款与当地法律。
