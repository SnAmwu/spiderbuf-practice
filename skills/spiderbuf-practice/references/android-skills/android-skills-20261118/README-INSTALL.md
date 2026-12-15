# 安卓逆向 Skills 包（2026-11-18）

## 包含内容

| 路径 | 说明 |
|---|---|
| `.claude/skills/` | 六个 Skill 真源：android-recon / android-unpack / android-dynamic / protocol-signature-reverser / reverse-skill-evolver / darwin-skill，共 28 个文件（含 references、assets、scripts、test-prompts.json） |
| `AGENTS.md` | Codex runtime shim（指向 CLAUDE.md） |
| `CLAUDE.md` | 项目规则：Skill 拓扑、路由、MCP、设备与目录约束 |
| `.claude/scripts/sync_shared_skills.py` | Skill 同步器（真源 → `.agents/skills`） |
| `docs/安卓可信设备注册.md` | 可信设备注册工程版（设计清单、失败模式速查） |
| `MANIFEST.md` | 完整文件清单 + SHA-256，用于核对 |

## 安装步骤

1. 备份目标项目已有的 `.claude/skills`（如有），再解压本包到项目根，覆盖同名文件。
2. 生成非 Claude 客户端镜像（Codex / ZCode / Qoder / Pi 读 `.agents/skills`）：
   ```powershell
   python .claude\scripts\sync_shared_skills.py
   ```
   同步器只写 `.agents/skills`；若发现 `.codex/.cursor/.grok/.qoder/.zcode` 下的 skills 根会 fail-closed，先删除那些多余的 runtime 根。
3. DSH 使用 junction 指向真源（每个 skill 一条）：
   ```powershell
   New-Item -ItemType Directory -Force .dsh\skills | Out-Null
   New-Item -ItemType Junction -Path .dsh\skills\android-recon -Target (Resolve-Path .claude\skills\android-recon)
   ```
   其余五个同名替换即可。
4. 校验：对照 `MANIFEST.md` 中每个文件的 SHA-256。

## 依赖

- Python 3.11+（仅同步脚本需要）
- 无第三方库

## 注意

- **不要手工编辑 `.agents/skills`**，它是生成物；只改 `.claude/skills` 真源。
- 不要在 `.codex`、`.cursor`、`.grok`、`.qoder`、`.zcode`、`.kimi-code` 下创建 `skills` 目录，会造成重复发现。
- `CLAUDE.md` 包含本仓库的 MCP 库存、真机 serial、目录约定；换机器/换项目时按目标环境修改这些段落，Skill 本身不依赖它们。
- Skill 中引用的 `projects/<target>/`、`.zcode/memory/` 等路径是运行时约定，不是本包内容。
