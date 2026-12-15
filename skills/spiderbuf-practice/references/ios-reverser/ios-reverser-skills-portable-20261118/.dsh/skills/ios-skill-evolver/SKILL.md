---
name: ios-skill-evolver
description: iOS 逆向 Skills 维护元技能。仅在用户请求或授权维护时，用于技能评估、最小修复、回归验证及 Skill/MCP 契约对齐；不参与普通 iOS 分析的自动维护。匹配请求：进化 iOS 技能、更新砸壳矩阵、评估 iOS skill、优化技能、技能进化、基于项目历史总结优化 Skills/Rules/MCP。
---

# iOS Skill Evolver

维护 ios-recon / ios-unpack / ios-dynamic / ios-protocol-signature、必要的本元技能及项目Rules/MCP契约。普通逆向任务完成不自动触发维护；Skill描述不是hooks，写记忆或同步用户目录仍须用户明确要求。

用户要求历史/记忆/实战总结并优化时，先按[历史证据准入](references/history-evidence.md)离线梳理覆盖与冲突，再把“证据 → 现行缺口 → 最小修复 → 回归”逐项落表；已覆盖的经验不再复制进常读入口。普通逆向不自动扫描客户端历史库。

## 基线与修改

1. 固定本轮问题、文件范围与判官；保存当前SHA-256、UTF-8/BOM、Unicode字符/字节/行数、完整快照和已有脏改动。上一轮最终态是本轮基线，不覆盖历史工件。
2. 先跑与修改相关的基线检查。只编辑 `.claude/skills`、根Rules和实际需要的根 `.mcp.json`；派生入口靠既有junction或生成器。核最终解析路径、hardlink与临时文件位置，任务限定项目内时将TEMP/TMP指向项目artifact。
3. 修同一决策簇；外部内容先判断iOS适用、非重复、证据范围，不整篇搬运、不默认新增Skill。共享细则归已有reference，入口保留触发条件与链接；模板保留可填写的证据列，不重复教程。
4. 比较角色/路由、默认动作、状态保护、交付判官与跨Skill引用。职责变更同步摘要；细则只需从所有相关入口可发现，不要求各入口重抄全文。

## 按改动验证

- 格式/链接/规则/MCP配置：运行下方quick_validate和项目checker。它们证明结构与部分契约，不证明客户端选用、真机行为或业务成功。
- 脚本/工具实现变化：审查受影响单测和离线工件，必要时跑mock或stdio initialize/list_tools；stdio只证明协议层。没有实现变化，不为了文档维护强跑设备或业务smoke。
- 决策变化：需要行为证据时用独立评审者、旧/新版冻结bundle、现实prompt和最少原始工件；不给expected/修复结论。标明合成输入、同会话污染及未执行范围。没有独立条件时如实写内部复核，不伪称独立评分。
- 仅去重且证据门未变时，核删合映射、引用和矛盾即可，不重复整套相同合成回答。统计常读入口总量及所有变更runtime文本净量，字符/UTF-8字节/行数并报；不能用巨长行掩盖膨胀。

风控/注册的保留检查直接对照现有资源：

| 资源 | 必须仍能找到的契约 |
|---|---|
| [风控与传输](../ios-protocol-signature/references/ios-risk-transport.md) | 两轴证据、到达/失败点、混杂/反证、有效依赖联动与停止条件 |
| [注册谱系](../ios-protocol-signature/references/ios-device-enrollment.md) | 16面、材料/服务端状态依赖、五类必要性、四种运行形态、硬件/证明/服务器独立命题 |
| [审计模板](../ios-protocol-signature/assets/device-enrollment-audit.md) | 上述边界可填证据/未知；不把ACK、本地持久化或既有身份当业务完成 |
| [MCP观察契约](../ios-dynamic/references/mcp-observation-contract.md) | 有限窗口/覆盖、错误与空结果、实际返回字段和状态保护 |

## MCP 与镜像

按当前 `.mcp.json`、`mcp/ios-device-mcp/server.py` 和CLAUDE记录核对，不能为通过检查回填错误旧句或新增虚构工具。设备端27045、完整UDID fail-closed、relay归属/stdio隔离、独立有限watchdog、默认spawn与状态保护、有界诊断仍须一致；当前daemon/运行态按已有源码和证据区分，不触设备补分。

Skill改动由现有Cursor/ZCode/Codex junction可见。协议Skill变更只需运行 `tools/write-cursor-signature-rule.py`；仅根MCP配置变化才审查并运行两份 `tools/sync-claude-to-*.ps1`，核Cursor/ZCode及Codex TOML语义。全局去重只读，不写全局配置/记忆；同步脚本临时文件也必须满足本轮路径范围。

```powershell
# 中文Windows先启用UTF-8；没有PyYAML时可用已有该依赖的Python做格式检查，不用它连设备
$env:PYTHONUTF8 = '1'
python <已安装skill-creator路径>/scripts/quick_validate.py .claude/skills/<本轮修改Skill>
.\.venv\Scripts\python.exe tools/write-cursor-signature-rule.py
.\.venv\Scripts\python.exe tools/check-ios-skills-mcp.py
```

所有文本用UTF-8无BOM，PowerShell 5.1不要用默认编码写中文。checker覆盖5个Skill名称/frontmatter、引用/失败码、junction目标、MCP镜像/路径/16个工具、Rules诊断与重试上限、协议Rule生成结果；人工语义仍需复核。

## 报告、保留与回退

报告写问题与证据、具体删改理由、契约保留/迁移位置、前后体积、实跑检查和未验证范围。仅用户明确要求评分时采用其维度，缺证标未验证；不以字符缩减、静态通过或同一AI判断宣称能力涨分。

有当前版本新证据才更新App矩阵/失败模式；推翻旧结论追加SUPERSEDED与新锚点。记忆真源 `.claude/memory` 只在明确要求时更新，历史经验不自动覆盖当前规则。

有效变化验证后统一按Asia/Shanghai精确时间追加 `.claude/skills/EVOLUTION_LOG.md`，带原因、内容/文件、同步、检查、边界和回滚。唯一历史流水账不另建；本轮审计工件可独立保存。

回退只反向本轮hunk。仅在有独立提交且相关文件干净时用git revert；快照恢复前核当前hash仍等于本轮末态，否则逐项合并保留后续改动。禁reset --hard、未核末态的整文件覆盖和静默跳过异常。
