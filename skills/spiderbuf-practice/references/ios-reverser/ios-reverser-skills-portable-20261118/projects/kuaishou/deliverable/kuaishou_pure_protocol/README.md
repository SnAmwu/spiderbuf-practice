# 快手 iOS 纯协议工具包（设备注册 / 登录）

纯 Python 复现快手 iOS 14.8.10 的设备注册、冷启画像上报、短信登录三签与滑块，
**零设备、零 Frida**。本包面向已授权的自有测试环境/账号体系。

## 能力（离线可验收）

| 能力 | 状态 | 自检证据 |
|---|---|---|
| 全新设备画像合成（7 Plus / iOS 15.8.8 / k1–k53） | ✅ | `ks_profile.py` |
| 设备身份注册（M4 fetch → cloud_did） | ✅ | `batch_register.py`（服务端 result=1） |
| 冷启补全（environment/kste/zt//k/a//k/t/report/speed） | ✅ | `batch_register.py --full` |
| 主 API `__NS_sig3` 48hex 全纯算 | ✅ | 47/47 结构 + crc + 整条重生成 |
| zt/env 64hex atlasSign | ✅ | 26/26 |
| 登录 `sig` / `__clientSign` | ✅ | 14/14、4/4 |
| mobile blob 自铸（任意号码） | ✅ | 24/24 断言 |
| 705 查号滑块 / 400002 提交滑块自动重放 | ✅ | 离线 mock 用例 |
| 发码 → 接码 → 提交 全链 | ✅ | `probe_sms_once.py` |

## 5 分钟上手

```bash
python -m pip install -r requirements.txt
# Node 18+ 仅滑块加密需要
node --version

# 1) 全量离线自检（不发任何请求）
python selftest_all.py

# 2) 零网络预演：看三个请求的 URL/参数/签名形态
python scripts/probe_sms_once.py 13800138000 --dry-run

# 3) 真跑（需要接码平台）
set SMS8_URL=https://your-sms-platform/api/get
python scripts/probe_sms_once.py +1XXXXXXXXXX
```

第 3 步会：合成新设备 → M4 铸 did → 冷启补全 → 只读暖机 → 查号（705 自动解）
→ 发码（type=302）→ 接码 → 提交（400002 自动解）→ 绑定账号。
产物在 `artifacts/runs/<时间>_login/`。

## 目录

```
pure_protocol/       算法与请求组装（29 个模块）
scripts/             入口脚本
assets/              白盒表 / zt 表 / 运行期表 / 测试向量
captcha_assets/      滑块 Jose 加密 JS（node 调用）
tests/               离线验收用例
docs/                交付说明 / 能力边界 / 契约 / 运维 / 变更
artifacts/           运行时生成（设备记录、每次运行的响应）
```

## 必须遵守的写类纪律

- 同一字节的写类请求（fetch / 发码 / 提交）**总计 ≤3 次**，失败先离线分析。
- 一台设备只绑一个账号；设备记录里 `bound_user` 非空时脚本会拒绝复用。
- 批量时台间隔 ≥60s；同 IP 多台是最强风控特征，上量要独立出口。

## 明确未闭合（不要当成已修）

- 登录/发码走 gfc 自研 QUIC：当前是 TCP + iOS Safari JA3，**不是真机 QUIC**。
- HTTPDNS 未复刻，走系统 DNS。
- 发码 `result=11` 的触发条件未定死，脚本会把每次响应落库供定位。
- VIMG 是服务端下发串，新设备为空；离线矩阵显示不影响 705，但无当天新设备实证。
- `realtime/collect`、`mina/log/collect`（brotli 字典体）、`/kuaishou/data/video/i` 未伪造。
- `kaw` 长表（`getAFGData` 成功路径）未还原，`/k/a` 用合法短表回落。

详见 `docs/02_能力矩阵与边界.md`。
