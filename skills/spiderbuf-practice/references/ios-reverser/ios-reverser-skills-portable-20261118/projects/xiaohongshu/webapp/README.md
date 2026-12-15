# webapp —— xhs 纯算控制台（v2，实验脚手架）

> **状态（2026-10-21）**：能启动、页面能开，但**从未稳定跑通**：
> `data/watch.log` 历史 17,464 行中 99.86% 是 SRVDOWN，首个 full 任务即退出；`state.json` 已损坏。
> 本次清理已把 v1 遗留数据与旧前端归档，见 `archive/2026-10-21-cleanup/`。
> **不要把它当成可用产品。**

## 启动

```powershell
.venv\Scripts\python.exe projects\xiaohongshu\webapp\server.py --port 8787
# 浏览器打开 http://127.0.0.1:8787
```

依赖：`.venv` 里的 `curl_cffi` / `httpx[http2]`；脚本层 `scripts/` 已加入 `sys.path`。

## 架构

- 一号一槽：`data/slots/<tid>/` = 专属代理 + 专属设备（`device.json`）+ 日志（`log.txt`）+ `slot.json`。
- 每次动作起一个 `slot_worker.py` 子进程，进程内 patch 代理（`xhs_device._DIRECT`），天然隔离。
- 代理池：siyetian 家宽，8 分钟 TTL，活跃槽 IP 去重（token 硬编码在 `server.py`，见安全提示）。
- 路由：`GET /`、`/api/state|log|sms`；`POST /api/parse|slots|run|clear`。
- 动作：`boot | send | check | probe | sendloop | full`（`slot_worker.py --action`）。

## 已知问题（修不修另说）

1. v1 的 `data/state.json` 是非法 JSON，已归档；v2 用 `slots/` 目录，不再读它。
2. `RUNNING` 只在内存：重启丢状态，任务卡死无自愈（`s746822382_001/slot.json` 曾永久卡在 `full...`）。
3. 6/8 个槽缺 `slot.json`，控制台里看不到。
4. 无鉴权 / 无 Host 校验 / 无限流（v1 有 `XHS_WEB_KEY`，v2 移除了）。
5. 代理池 token 与 `admin1234` 口令硬编码；`data/` 内含设备私钥与账号 token。
6. 外部依赖（代理池 API、`ifconfig.me`、取码 URL）未验证。

## 数据

- `data/slots/`：8 个合成设备槽（含会话/私钥，敏感）。
- `data/devices/`、`data/state.json`、`data/watch.log`、`static/index_legacy.html`、`static/app_legacy.js`：
  已归档到 `archive/2026-10-21-cleanup/moved/webapp/`（v2 不读取）。

## v1（资料修改/头像）

`server_legacy_profile.py` 仍保留（含 XHS_WEB_KEY 门禁 + 资料/头像路由），但前端 `index_legacy.html` 引用缺失的 `/app.js`，
实际不可用；需要资料修改能力时直接用 `scripts/profile_pure.py` / `scripts/avatar_upload.py`。
