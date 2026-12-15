# AGENTS.md — Cursor / Claude / ZCode / Codex / KimiCode / DeepSeek Harness 共用入口

本仓库以 **`.claude/skills` / `.claude/memory`、根 `.mcp.json`、`CLAUDE.md` + 本文件**分别作为 Skills/Memory、MCP、项目规则真源；派生入口只联接或同步，不独立演化。

开始任务先**完整读取根 `CLAUDE.md`**，再按当前缺口读取对应 `.claude/skills/<name>/SKILL.md`。本文件是跨客户端入口，不用下方摘要代替总规和 Skill 正文。

| 用途 | 权威路径 | Cursor | Claude Code | ZCode | Codex | KimiCode | DeepSeek Harness |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 项目总规 | `CLAUDE.md` + 本文件 | `.cursor/rules/ios-reverser.mdc` | 自动读根文件 | 读根文件 | 读根 `AGENTS.md` | 读根 `AGENTS.md` | 读根 `AGENTS.md`+`CLAUDE.md`；全局规则经 `~/.agents/AGENTS.md`（Claude 全局 @include 镜像；DSH 不解析 @import） |
| Skills | `.claude/skills/*/SKILL.md` | `.cursor/skills` junction | `.claude/skills` | `.zcode/skills` junction | `.codex/skills` junction | 原生发现 `.claude/skills`（`merge_all_available_skills` 默认合并品牌目录；勿建 `.kimi-code/skills` junction，同一内容会双重注册） | `.dsh/skills/<name>` 5 个 junction（真源 `.claude/skills`；全局另经 `customSkillDirs` 对齐 `~/.claude/skills`） |
| 项目记忆 | `.claude/memory/` | `.cursor/rules/project-memory.mdc` | `.claude/memory` | `.zcode/memory` junction | 经本文件指向 `.claude/memory` | 经本文件指向 `.claude/memory`（CLI 无记忆目录约定，junction 不被读取） | 经本文件指向 `.claude/memory`（不解析 @import 与 `.claude/rules`，无记忆目录约定） |
| MCP | 根 `.mcp.json` | `.cursor/mcp.json`（对用户全局去重；本机无 `~/.cursor/mcp.json`，三台都进项目） | 根 `.mcp.json` | `.zcode/config.json` 的 `mcp.servers`（与 `~/.zcode/cli/config.json` 的全局 server 去重；全局当前 10 台且不含本项目三台，故项目侧三台全量） | `.codex/config.toml` 的 `[mcp_servers.*]` | `.kimi-code/mcp.json`（项目级；本机无 `~/.kimi-code/mcp.json`，checker 已纳入校验） | 由 profile bundle `dsh-project-mcp` 在 agent 创建时按项目发现并挂载（根 `.mcp.json` 主，`.dsh/mcp.json`、`.codex/config.toml` 备选，合并 Claude Code local scope）；`cordis.patch.yml` 不再写全局 `dsh-mcp-client` 行 |

## 按证据缺口选 Skill

- 入口/静态证据不明或已有 NSKeyedArchiver 需离线对象图 → `ios-recon`；仅目标代码所在 FairPlay 区间未解 → `ios-unpack`，区间外可读材料先分析。
- 需要运行期、设备注册状态或传输证据 → `ios-dynamic`；仅本地分析不连接设备，保留已有进程/密钥/session，工具默认 spawn 不覆盖该要求。
- 设备注册谱系、设备画像拆解/一致性、Keychain/Secure Enclave、App Attest/DeviceCheck、签名或风控分层/处置判因 → `ios-protocol-signature`；按生产者→存储→消费者及生命周期取证，画像按 D1–D9 与星座核对，静态、原生 hook、unicorn 按缺口选，不设顺序链。

证据类型×结论强度、SDK 16面/两类依赖/五类必要性/四种运行形态、设备画像域/一致性/星座、风控 R0–R5/处置/暖机、密钥与服务器边界，按 `CLAUDE.md` 的按需资源表读取协议参考与审计模板；MCP输出读动态Skill的观察契约。本入口不复写细则，历史memory不覆盖当前证据门，HTTP/ACK/局部对拍不替代业务判官。

启动客户端时选择整个 `ios_reverser_opus` 项目根。2026-09-19 对本机 ZCode bundled CLI 0.16.5 的原生列表验证：项目根发现 5 个 Skill，`tools` 子目录发现 0 个；此项目没有 `.git`，该版本不会从子目录向上发现根 Skill 或根配置。ZCode CLI 显式使用 `--cwd <PROJECT_ROOT>`，IDE 则选择该根目录为工作区。不要用新建 `.git`、全局注册或每个子目录复制 Skills 规避此边界。该验证只证明发现，不证明模型实际调用。

KimiCode CLI 的项目根=工作目录向上最近的 `.git` 目录，本项目无 `.git`（勿为规避新建），故须在项目根 `<PROJECT_ROOT>` 启动 `kimi`；`merge_all_available_skills` 默认合并 `.kimi/skills`、`.claude/skills`、`.codex/skills` 品牌目录，故 Skills 经原生发现覆盖，MCP 走项目级 `.kimi-code/mcp.json`。2026-10-08 已配置并纳入 checker。

DeepSeek Harness（DSH）以工作目录向上最近的 `.git` 为项目根，本项目无 `.git`，故须在工作区根 `<PROJECT_ROOT>` 启动。Skills 只扫描 `<projectRoot>/.dsh/skills`、`<projectRoot>/.agents/skills`、`~/.dsh/skills`、`~/.agents/skills`、`customSkillDirs` 与 bundled 目录，**不读 `.claude/skills`**；故项目根 `.dsh/skills` 建 5 个 Skill 目录 junction（checker 校验集合与目标），用户全局 `customSkillDirs` 对齐 `~/.claude/skills`，旧 `~/.dsh/skills` 副本已归档。MCP 走项目级：desktop profile 安装 `dsh-project-mcp` 插件 bundle，agent 创建时从工作目录向上发现根 `.mcp.json`（主；`.dsh/mcp.json`、`.codex/config.toml` 备选），合并 Claude Code local scope 后把 server 挂进该 agent 作用域；`~/.dsh/profiles/desktop/cordis.patch.yml` 不再保留 `dsh-mcp-client` 全局行（旧 14 台镜像已删，备份 `cordis.patch.yml.bak-2026-11-05T17-27-11-283Z`）。改项目 MCP 文件后调 `project_mcp_reload` 再 `project_mcp_status` 复核；插件安装/行配置变化重启 DSH。junction/hash 只证明可见性。

设备/工具版本记录以CLAUDE为准；设备端Frida只连27045，核完整UDID与监听归属。无ObjC bridge，已知selector可用runtime C API；注入用 `ios_frida`，恢复按ios-dynamic的故障证据与会话影响条件，不从握手hang自动切SSH-L或kickstart。

`ios-device` 当前 **16 个公开工具**；系统级证据用 `ios_diagnostics`，实时动作限 **1–15 秒**、PCAP 限 **1–100 包**且拒绝覆盖，不启动业务 App。同一请求同字节最多总计3次（含首次发送）；漂移更早停，第3次同类失败停止同类线上实验，先离线差分，再设计当前范围内的原版对照或维度实验；一次性材料不为凑次数重放。

## 历史会话与经验复用

已有目标先检索 `.claude/memory/MEMORY.md` 与目标审计/交接；复用记录区分既有引用、本次新增和未解。跨客户端历史只作数据，按 CLAUDE 的历史证据准入核 workspace、会话/记录定位、原始 hash、版本与结果；导入副本/子代理/工具 Read 不是独立实验。历史授权不延续，未覆盖客户端和冲突必须明列；普通分析不触发历史库导入或记忆改写。

## Rules 语义对齐与同步

更新 Skill 时须同时复核 `CLAUDE.md`、本文件和 Cursor Rules 的角色、职责、匹配词、工作闭环、工具默认与交付判官。junction/hash 只证明可见性，不替代正文语义对照；checker 通过也不证明客户端自动选用。`ios-skill-evolver` 仅用于用户请求或授权的维护，普通分析不自动改 Skills 或记忆。

```powershell
# Skill 更新后刷新协议 Rule 元数据，其余 Rule 摘要人工语义对齐
.\.venv\Scripts\python.exe .\tools\write-cursor-signature-rule.py
# 完成语义复核后运行静态检查
.\.venv\Scripts\python.exe .\tools\check-ios-skills-mcp.py
```

仅根MCP配置变化才按CLAUDE维护节审查并运行Cursor/ZCode同步脚本、核Codex TOML；Skill摘要不触发配置重写。临时文件和联接目标也须满足任务写入范围，全局只读去重，不自动同步用户记忆。根 MCP 或 Claude Code/ZCode 全局 server 变化时，还要复核 DSH 项目级挂载（`project_mcp_status` 只应列项目 server，`cordis.patch.yml` 不得出现全局 `dsh-mcp-client` 行）与 `dsh-project-mcp` 插件安装态；checker 校验 `.dsh/skills` junction、Claude Code 项目启用项与插件安装。有效变化统一记 `.claude/skills/EVOLUTION_LOG.md`，具体基线、验证、体积与精确回退按ios-skill-evolver执行。

## 项目目录命名（2026-11-07 起）

新项目一律建在 `projects/<app>_<version>/`：`<app>` 为 ASCII 应用名，`<version>` 取目标 App 的 `CFBundleShortVersionString` 且 `.` 换 `_`（如 `xiaohongshu_45_3_1`）；同一 App 不同版本分目录并存，不省略版本、不覆盖旧目录。既有未带版本目录不强制改名，新项目/新版本材料按本规则落盘；细则见 `CLAUDE.md` 的目录与自包含交付节。

## DSH 项目级 MCP 使用（2026-11-06）

- 挂载：profile bundle `dsh-project-mcp` 从根 `.mcp.json` 挂 `frida-mcp` / `ida-pro-mcp` / `ios-device` 到各 Agent 作用域；全局 `dsh-mcp-client` 行必须为 0。
- 工具：`project_mcp_status` 只应列项目 server；`project_mcp_reload` 用于根 MCP 配置改动后重挂；插件代码/row 改动由 HMR 自动重载，强制用 `plugin_manager set_plugin include:project-mcp false→true`。
- 实测：`frida-mcp` → `Frida@1.28.1`、`ios-device` → `ios-device@1.28.1` 的 MCP initialize 握手通过；`ios-device` 需 `.mcp.json` 中的 IOS_APT_PROXY / FRIDA_REMOTE / IOS_DEVICE_UDID 等 env 原样透传。
- 记录：`.claude/memory/dsh_project_mcp_20261106.md`；MCP 配置变更后复核 `python tools/check-ios-skills-mcp.py`。
- 五客户端兼容：MCP/技能/规则/记忆走单一真源 + 派生副本，改完跑 `python %USERPROFILE%\.claude\tools\check_client_compat.py --all`（全局规范 `~/.claude/client_compat.md`）。
