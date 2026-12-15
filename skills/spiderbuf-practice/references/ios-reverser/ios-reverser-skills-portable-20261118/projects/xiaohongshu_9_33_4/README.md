# 小红书 9.33.4 xhsProject_PY —— 发现页归因/首页推荐「小眼睛」链路（导入项目）

> 迁移时间：2026-11-10 17:40（Asia/Shanghai）
> 源目录：`D:\xwechat_files\wxid_5pld0jc8873l22_ad6e\msg\file\2026-11\SG发现页 (2)\SG发现页\xhsProject_PY`
> 迁移清单：`artifacts/MIGRATION_MANIFEST.md` / `.json`（37 文件、9,784,838 B、sha256 全一致；仅排除 `__pycache__`/`*.pyc`）

## 1. 版本与渠道锚点

| 项 | 值 | 依据 |
|---|---|---|
| App | 小红书 iOS `discover` | `xhs_request.py` / `eye_service.py` |
| 版本 / Build | **9.33.4 / 9334802** | `xhs_request.DEFAULT_VERSION/DEFAULT_BUILD`、`项目分析文档.md` |
| 渠道 | **overseas（`rnote.com`）** | `eye_service.HOMEFEED_HOST/METRICS_REPORT_HOST/COLLECT_URL` |
| Bundle | `com.xingin.discover` | `_xy_platform_info` |
| 设备 UA（T2） | `discover/9.33.4 (iPhone; iOS 15.8.7; Scale/2.00) ... iPhone9,1` | `eye_service._COLLECT_HEADERS` |
| 注册 host | overseas `as.rnote.com` / 国内 `as.xiaohongshu.com`；edith 同理 | `device_generator.register_assets_base_url/edith_base_url` |
| 签名 SDK 版本 | `v=2.2.13`（mua）、`LOCAL_IOS_REGISTER_VERSION=2.2.13` | `mini_mua.MiniMuaEngine`、`device_generator.py` |

> 这是**另一个版本**的纯 Python/Go 移植工程；签名算法与 `projects/xiaohongshu_9_54` 的 9.54 lane16/engine64/218 shield **不同族**，禁止直接混用签名代码。可复用的是**业务链路语义**（homefeed `push_note_id` → tracking → `metrics_report` → T2 collect）与字段模型。

## 2. 目录

```text
projects/xiaohongshu_9_33_4/
├── README.md                      # 本文件
├── xhsProject_PY/                 # 收到的原始包（未改源码；保留原结构）
│   ├── eye_service.py             # ★ 小眼睛：homefeed / metrics_report / T2 collect
│   ├── run_note.py                # ★ 编排：homefeed 检查 → metrics → T2
│   ├── xhs_request.py             # 链式请求构建 + 五头签名 + 公共参数
│   ├── mini_mua.py / mini_sig.py / mini_s1.py / shield.py   # 四种签名
│   ├── device_generator.py / device_fp.py / defaults.py     # 六步注册 + 指纹
│   ├── remote_api.py              # 远程注册/签名服务客户端
│   ├── enrich_accounts.py / upload_batch.py / models.py / http_client.py
│   ├── tests/                     # 9 个 mock 测试（不访问真实接口）
│   ├── key_tables.bin             # shield 查表（zlib）
│   └── 数据.json / 数据_补全.json / data_ctrySG.txt / expired_accounts.jsonl
├── xxx_python/__init__.py         # 迁移兼容 shim（原 tests/docs 导入名）
├── docs/
│   ├── EYE_CHAIN_9_33_4.md        # ★ 方法/链路深度梳理（本迁移的核心产出）
│   └── SOURCE_ANALYSIS.md         # 源项目自带分析文档（原文保留）
├── scripts/build_migration_manifest.py
└── artifacts/MIGRATION_MANIFEST.{md,json}
```

## 3. 快速使用（不执行真实请求）

依赖：`pycryptodome>=3.20,<4`、`requests[socks]>=2.31,<3`（见 `xhsProject_PY/requirements.txt`）。

原始源码的包名是 `xxx_python`（tests/docs 均如此），收到的目录名为 `xhsProject_PY`。根目录 `xxx_python/` 是兼容 shim，使：

```python
from xxx_python import eye_service, run_note
```

可用；CLI 建议直接用真实包名（在 `projects/xiaohongshu_9_33_4/` 下执行）：

```powershell
python -B -m xhsProject_PY.run_note <24位note_id> --devices .\xhsProject_PY\数据_补全.json --limit 1
# 完整链路（homefeed + metrics + T2），必须给代理：
python -B -m xhsProject_PY.run_note <note_id> --devices ... --limit 1 --full-flow --metrics-per-device 1 --proxy "user:pass@host:port"
```

> 本仓库本轮**只做静态迁移与代码梳理，没有执行任何真实请求，也没有运行第三方源码**。`tests/` 是 mock 测试，可作为语义参考。

## 4. 敏感材料警告

`xhsProject_PY/数据.json`、`数据_补全.json`、`data_ctrySG.txt`、`expired_accounts.jsonl` 含**账号、设备、session/token、手机号与取码 API token**；`key_tables.bin` 是签名查表。它们只应留在本机受控目录，不得提交到公共仓库、粘贴到聊天或对外发送。迁移清单只记录 size/hash，不复制内容。

## 5. 与当前 9.54 项目的关系

- 本项目的**业务链路**（发现页 push_note_id → 首页推荐第一条 → tracking 字段 → metrics_report(report_type=3) → T2 collect）是 9.54 项目目前没有的“归因/小眼睛”支线；可作为协议语义参考。
- 本项目的**签名/盾/注册**属于 9.33.4 海外 `rnote.com` 体系，不能直接用于 9.54；9.54 已有自己的 lane16/engine64/218 shield 纯算与真机全量取证（`projects/xiaohongshu_9_54/docs/TOTALCAP_9_54_20261110.md`）。
- 两者的 P1 结构同形（`method\npath\nparams\nbodyhash\nmua`），`KEY1` 也相同（`029e212a…`），但 lane 变换、nsig 前像、mua/s1/shield 算法不同；详见 `docs/EYE_CHAIN_9_33_4.md` §6。
- `xhsProject_PY/demo.py` 是 100 线程、`TARGET=10000` 的放量脚本，硬编码 note/author/proxy，只做 homefeed+metrics，**不校验 data[0]、不发 T2**；本轮未执行。`run_note --full-flow` 才是 homefeed→tracking→metrics→T2 的完整链路。

## 6. 状态

| 项 | 状态 |
|---|---|
| 文件迁移 | ✅ 37/37 文件，hash 全一致 |
| 源码静态梳理 | ✅ `docs/EYE_CHAIN_9_33_4.md` |
| 真实请求/端到端验证 | ⛔ 未执行（无授权动作；本仓库无计数回读，无法证明公开“小眼睛”计数变化） |
| 与 9.54 对照 | ✅ 已列出可复用点与禁止混用点 |
