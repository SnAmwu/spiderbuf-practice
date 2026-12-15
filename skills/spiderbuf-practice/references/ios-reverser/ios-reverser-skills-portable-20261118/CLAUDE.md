# ios_reverser_opus — iOS 逆向工程项目

本项目处理 IPA/Mach-O、设备注册与 SDK 状态、签名加密及运行期取证。先用已有样本固定版本、hash、目标能力与判官；本地分析、设计和维护不自动连接设备。

## 职责与 Skill 路由

按当前证据缺口选择并完整读取对应 Skill，简短说明选用理由；不要求逐级通关。Skill 描述用于相关性匹配，不是客户端 hooks，发现、选择和实际读取分别核验。

| 缺口 | 真源与职责 |
|---|---|
| 入口/静态证据 | [ios-recon](.claude/skills/ios-recon/SKILL.md)：已有 IPA/Mach-O/日志、ObjC/Swift、entitlements/ATS/deeplink、NSKeyedArchiver 本地对象图、设备注册/画像域及 SDK 入口；工具阉割矩阵由此维护 |
| 目标 FairPlay 区间未解 | [ios-unpack](.claude/skills/ios-unpack/SKILL.md)：逐 Mach-O/slice 核来源、映射、原加密区间字节及新静态结果；区间外材料可先分析，cryptid=0 不单独验收 |
| 运行期/传输/注册状态 | [ios-dynamic](.claude/skills/ios-dynamic/SKILL.md)：原生 Hook、异步证明/请求关联、网络覆盖及检测判因；本机无 ObjC bridge，已知类/selector 可用 runtime C API |
| 字段/身份/画像/密钥/业务链 | [ios-protocol-signature](.claude/skills/ios-protocol-signature/SKILL.md)：生产者→存储→消费者、生命周期及分型交付；设备画像一致性、风控分层、CommonCrypto/白盒、原生取证或 arm64 unicorn 按缺口选 |
| 用户请求或授权维护 | [ios-skill-evolver](.claude/skills/ios-skill-evolver/SKILL.md)：基线、精确修复、相关验证与 Rules/MCP 对齐；普通分析不自动改 Skills 或记忆 |

## 工作闭环与证据优先规则

1. 固定能力、交付形态、可证伪成功标准、样本和请求预算；缺证先完成可做的本地分析，不自行触发注册、登录或重装。
2. 根据入口、加密区间、字段或运行期缺口选 Skill；API/SDK 字符串与静态声明只生成候选。
3. 确需且当前范围允许时补最窄运行证据，保存版本、身份、请求/事件关联、输入输出与观察盲区。
4. 按声明能力验收：确定性核心固定完整输入逐字节对拍；随机方案核随机源、参数和适用验签/解密关系；完整注册/业务由指定下游语义验收。HTTP 200、SDK callback、结构解析或局部对拍均不能外推整条链；画像类另核 D1–D9 覆盖、跨字段一致性与星座/分布，字段齐全不等于服务端采用。

当前规则及下列证据门优先于历史 memory 的简化归因。结论同时标证据类型与强度，未验证保留未知；本地核心可单独交付，外部签发/设备调用依赖列到字段级。正式止损须附未解缺口、已穷尽假设与区分实验，不用框架/硬件名代替证据。

| 当前任务 | 按需读取与必须保留的边界 |
|---|---|
| 主机缺依赖/工具、已有Mach-O只读结构或候选差异 | [离线工具入口](.claude/skills/ios-recon/references/offline-tooling.md)：标准库host预检、逐slice/segment/crypt范围与字节差异；MCP host动作在设备身份前返回，不自动安装/连接/重启，metadata不等于运行可用 |
| 拒绝、挑战、抓包缺失、归因 | [风控与传输](.claude/skills/ios-protocol-signature/references/ios-risk-transport.md)：最后到达/首个失败点、证据类型×结论强度、混杂/反证。403、原版对照、轮换/冷却不直接证明封禁或计分；未捕获不等于未发送 |
| 风控分层、处置、暖机 | [风控谱系](.claude/skills/ios-protocol-signature/references/ios-risk-control-lineage.md)：R0–R5 层、七类信号族、处置/错误码、信任状态与暖机；错误码是观测不是原因，不猜权重，不把风控当单一墙 |
| 注册、SDK 前置、密钥/平台证明 | [注册谱系](.claude/skills/ios-protocol-signature/references/ios-device-enrollment.md)：16面覆盖、材料/服务端状态两类依赖、五类必要性与四种运行形态；参与不等于必要，客户端持久化不等于服务端入库/消费；硬件保护、不可导出、可调用、平台证明、服务端强制分别取证 |
| 画像拆解、一致性、星座 | [画像谱系](.claude/skills/ios-protocol-signature/references/ios-device-profile-taxonomy.md)：D1–D9 域、字段五属性、S0–S9 阶段、12+1 一致性、分布/星座/档案归并；单字段不当唯一身份，冲突先列例外 |
| 交付调查记录 | [审计模板](.claude/skills/ios-protocol-signature/assets/device-enrollment-audit.md)：填写证据/未知与实际判官，不把模板或离线 fixture 当作实测 |
| 持续Hook、binary或取消 | [owned runtime](.claude/skills/ios-dynamic/references/frida-owned-runtime.md)：新ios_frida隔离worker、显式TTL/句柄/收尾/typed记录；需已有核身份relay，未获当前明确授权的维护不注入，不把host reap当远端撤销 |
| 解释 MCP 输出 | [MCP 观察契约](.claude/skills/ios-dynamic/references/mcp-observation-contract.md)：窗口/过滤/截断/停止原因、空结果与错误分类、公开返回字段；工具成功或批次 ACK 不证明业务消费 |

## 历史复用与接续

接续已有目标先查 `.claude/memory/MEMORY.md` 和目标交接/审计，分清“既有引用 / 本次新增 / 未解缺口”，避免重复实验。历史会话与跨客户端记忆按[历史证据准入](.claude/skills/ios-skill-evolver/references/history-evidence.md)核项目归属、版本与原始结果；摘要、工具 Read 到的旧文档和助手“完成”宣称不能替代实测。历史授权/自动任务/重试额度不延续到当前任务；冲突未消解保留未知，不按最新日期或星标票选。最新综合入口为 `.claude/memory/history-lessons-20261025.md`（离线汇总，不是当前设备/业务验收）。

## 状态与操作红线

- 保留现有进程、安装/注册、Keychain/密钥和 session。失败不自动 spawn、切前台、清状态、重装、换账号或修改网络/QUIC；新动作须有具体缺口、当前授权与影响/恢复条件。`ios_frida` 默认 spawn 不覆盖该要求，需要 attach 时显式选择。
- 同一请求同字节最多总计3次（含首次发送）；合并历史尝试，漂移更早停，第三次同类失败停止同类线上实验。先做已覆盖范围离线差分，再设计范围内对照；一次性 Challenge/token 不为凑次数重放，上限不构成因果证据。
- 注入异常先排 API/ABI、地址、对象生命周期、脚本与 watchdog；工具链对照和异常可复现只是前提，检测归因还需当前目标检测分支、输入与阻断动作关联。
- 修改变量须合法联动其真实摘要/签名/证明依赖，记录保持项、混杂、相反预期和不可判定结果；不猜 TTL、绑定、隐藏服务或规则权重。
- 下载工具先 code review 和小样验证，失败核版本/实现。Frida 使用项目自建魔改版本；不可用工具与替代以 ios-recon 矩阵为准，不另建工具清单真源。

## MCP 与本机记录

项目 MCP 真源为根 `.mcp.json`，配置3台 server；DSH 由 `dsh-project-mcp` 插件在会话创建时按项目挂载，不再写 profile 全局 `dsh-mcp-client` 行；`ios-device` 当前16个公开工具。无 UI 取证优先 MCP / 项目 Frida Python API，设备动作仍受上节约束。

| MCP | 使用边界 |
|---|---|
| `ios-device` | SSH usbmux、应用/文件/Frida与有界诊断；`ios_diagnostics` 实时动作 **1–15 秒**、PCAP **1–100 包**，拒绝覆盖，不启动业务 App |
| `frida-mcp` | 通用编排走 USB 默认27042（新机在跑原版 17.23.3，只作回滚锚），日常注入不用它 |
| `ida-pro-mcp` | 深度静态；关键查询前核 `server_health` 的 IDB 与地标，多实例禁并行 decompile；busy/超时不自动结束 GUI |

以下是项目已有记录，不代替当前运行态核验：**iPhone X**（`iPhone10,3` / A11 / arm64）/ **iOS 16.7.15** / palera1n rootless；完整 UDID `CHANGE_ME_REQUIRED`。2026-10-16 起切换，换机依据与设备细节见 [NEWDEV_IPHONEX](projects/tiktok/docs/NEWDEV_IPHONEX.md)；旧 iPhone 7 Plus（15.8.8 / `RETIRED_DEVICE_UDID…`）已退役，其历史结论仍有效。

- 主机用项目 `.venv` Frida **17.15.3**，禁全局16.5.9；设备入口 **coreservd@27045**、daemon `re.coreload.svc2`，原版 `frida-server` 17.23.3 在 27042 未动。禁 `get_usb_device()`、27042 与 `--set-default`。
- 独立脚本连接用 `connect.get_modded_device()`；新 `ios_frida` 的 owned worker 只用已有核身份relay，不在MCP主进程调用此helper或自动起relay。独立 shell 显式配置 `IOS_DEVICE_UDID`，不能假定继承 MCP env。`connect.py` CLI 会 spawn/注入并 kill 设置 App，属于另行纳入范围的 smoke。`ios_frida(spawn=False)` 使用已核实的运行 PID 数字字符串，bundle→PID 先经 `ios_apps` 对照。
- `IOS_DEVICE_UDID` 是**候选列表**（逗号分隔完整 UDID，首项为主设备），支持多机轮换：按序取第一个在线命中；候选全不命中但只连一台时用该台；多台在线且全不命中才停。留空则自动检测唯一在线设备。relay 复用前核命令行归属，指向别的设备时自动换 relay；归属不可读（第三方/旧版）保持复用不擅杀。
- 每次复用/新起 relay 先核完整 UDID 命中、监听 owner、命令行和启动身份；新 relay 显式 `-u <完整UDID>`。主机端口可避冲突，设备端仍27045；启动和 Frida 握手各给独立20s窗口，只清理本轮创建且确认失效的进程。
- 空枚举或握手 hang 不是恢复指令。AMDS、relay、设备服务分别定位；SSH-L / kickstart 仅按 ios-dynamic 的身份、故障证据与会话影响条件执行，不试旧 daemon label。
- 魔改 agent 无 ObjC bridge/裸 require，禁 `ObjC.classes`；纯原生 Interceptor/HWBP 或已知 selector 的 runtime C API 可用。抓包按实际 libboringssl、Network.framework、HTTP/QUIC 路径选观察点。
- SSH 首选 `ios_ssh`；备用 `ssh -i frida-mod/keys/id_ios root@127.0.0.1 -p 2222`。root 禁密码；证实鉴权缺口且允许恢复时用 `ios_setup_auth`（mobile+sudo），不从 SSH 失败直接推断越狱或 openssh 状态。
- tidevice **0.12.11**；pymobiledevice3 **9.33.1** 仅经 `ios_diagnostics`。设备工具 `otool/nm/strings/jtool2/ldid` 使用前核实际存在；OTA 后可能变化，不自动安装或 respring。

## 目录与自包含交付

**新建项目目录必须带 App 版本**（2026-11-07 起）：`projects/<app>_<version>/`。`<app>` 用 ASCII 应用名，`<version>` 取目标 App 的 `CFBundleShortVersionString` 且 `.` 换 `_`，例如 `xiaohongshu_45_3_1`；同一 App 不同版本各占一个目录，不得省略版本或覆盖旧版本目录。既有未带版本目录不强制改名，新项目/新版本材料按本规则落盘。

目标材料只放 `projects/<app>_<version>/`，目录名用 ASCII，按需建子目录且必须有 README.md（入口、依赖、用法与边界，并记录 App 名、`CFBundleShortVersionString`、`CFBundleVersion` 与 bundle id）：

```text
projects/<app>_<version>/
├── ipa/               # 原始/解密工件；来源与hash分别保留
├── headers/           # jtool2/IDA结果
├── hooks/             # 目标专属Frida脚本
├── scripts/           # 签名/分析/RPC代码
├── binary_analysis/   # Mach-O及IDA数据库
├── capture/           # 流量与日志
├── artifacts/         # 取证/测试产物
├── docs/              # 分析、进度与交接
└── README.md
```

通用 Hook 放 `hooks/`，共享工具放 `tools/`，第三方工具包放 `downloads/`，自建 Frida 放 `frida-mod/`；不得把单目标脚本、IPA或截图散落根目录。原始、解密和重签工件分路径/hash，不能混证据。

## 项目维护

Skills 真源 `.claude/skills/`，记忆真源 `.claude/memory/`；各客户端入口与 junction 拓扑见 `AGENTS.md`。只有用户明确要求才写记忆或同步用户目录，普通 Skill 维护不扩大范围。

- 修改真源后语义复核本文件、AGENTS、Cursor摘要及按需引用；共同细则只维护一个位置，入口保持可发现的路由，不复制长规则。junction/hash和checker不证明客户端实际选择或业务行为。
- 协议 Skill 更新后运行 `tools/write-cursor-signature-rule.py`，再运行 `.venv/Scripts/python.exe tools/check-ios-skills-mcp.py`；其余检查按改动选择，未改实现不为文档重复设备/mock测试。
- 只有根 MCP 配置改变才执行 `tools/sync-claude-to-cursor.ps1`、`tools/sync-claude-to-zcode.ps1` 并核 `.codex/config.toml`。先审查输出/临时路径，项目限定任务将 TEMP/TMP 指向项目 artifact；不借同步修改全局。Skill通过既有junction可见，不为此重写配置。
- DeepSeek Harness（DSH）：项目根 `.dsh/skills` 为 5 个 Skill junction（真源 `.claude/skills`）；MCP 由 desktop profile 的 `dsh-project-mcp` 插件（bundle，`link:` 安装）在 agent 创建时从 cwd 向上发现根 `.mcp.json`（另有 `.dsh/mcp.json`、`.codex/config.toml` 备选），合并 Claude Code local scope 后挂进该会话；`cordis.patch.yml` 保持零全局 `dsh-mcp-client` 行。改项目 MCP 文件后调 `project_mcp_reload` 再 `project_mcp_status`；插件安装/行配置变化重启 DSH。checker 校验 junction、Claude 项目启用项与插件安装态。
- 基线快照、diff/hash、UTF-8无BOM、验证与体积变化按 ios-skill-evolver 记录；保护他人/后续改动。有效变化统一按 Asia/Shanghai 精确时间追加 `.claude/skills/EVOLUTION_LOG.md`，不写秘密或另建历史流水账。
