# APPCodeObjectdemo1 — Codex runtime shim

本仓库的唯一项目规则真源是 [CLAUDE.md](CLAUDE.md)。开始任务时完整读取并按其中的 Android-only 范围、默认本地授权、4 个任务 Skill、MCP、设备恢复、证据门和目录约束执行。

- Skill 真源：`.claude/skills/`；`.agents/skills/` 是 Codex/ZCode/Qoder/Pi 的唯一同步镜像。不得创建 `.codex/.cursor/.grok/.qoder/.zcode/skills`；只改真源，再运行 `python .claude/scripts/sync_shared_skills.py`。
- MCP 真源：根 `.mcp.inventory.json`（完整库存/默认策略）；根 `.mcp.json` 与客户端入口为生成物。sync默认只暂存，发布走`activate_mcp_defaults.py`空闲检查，不热重载现存会话。
- IDA按目标入口：`.claude/scripts/ida93_agent.py`；Agent按`CLAUDE.md`自动准备/调用，不让用户选MCP配置；现有会话不热重载。
- 证据准则：`.zcode/memory/reverse_principles.md`。相关任务再读 `.zcode/memory/MEMORY.md`；只有用户明确要求时才更新记忆。
- 维护手册与按时区更新记录：`docs/SKILLS_MCP_RULES_MAINTENANCE.md`。
- 仓库内 Android 样本、指定真机与测试账号默认已获本地授权，不重复询问；范围扩展到仓库外目标/第三方系统时才重新确认。

本 shim 不复制设备版本、工具数或测试结果；这些事实以 `CLAUDE.md`、实现和当前测试为准。
