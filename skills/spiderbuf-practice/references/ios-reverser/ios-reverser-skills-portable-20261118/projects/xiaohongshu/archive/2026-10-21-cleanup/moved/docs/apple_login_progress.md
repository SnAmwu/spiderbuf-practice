# Apple 登录自动化进度

> **以 [HANDOFF_2026-07-15.md](HANDOFF_2026-07-15.md) 为准。** 下文为昨夜自动尝试记录；用户已于 2026-07-15 中午**手动登录成功**。

## 昨夜状态（已过时）

- 网络：已恢复。Wi‑Fi `bobin`，系统代理关闭。
- UI 自动化：he lao → 欢迎页 → 其他登录 → Apple → AuthKit 填密 → `_signInButtonTapped:` 脚本打通。
- 自动登录结果：提交后 spinner，未进首页（疑密码/2FA）。

## 复现脚本

```text
.venv\Scripts\python.exe projects\xiaohongshu\scripts\run_helao_one_shot.py
```

关键 hook：`_login_helao.js` / `_authkit_complete.js` / `unlock_sb.js`（详见 HANDOFF）。
