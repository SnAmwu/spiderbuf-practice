# iOS 逆向 Skills 便携包（2026-11-18）

面向 Windows + Claude Code 的纯 iOS 自包含发行版：5 个 Skill、项目记忆、规则、
3 个 MCP 服务端源码与配置、离线 wheel 缓存、设备侧脚本，以及可离线安装的
Python 3.13.5 安装器。目标是换一台电脑解压后不再从网上找依赖或配置。

> 这是一个**快照**。参考机型、系统版本、UDID、代理、端口都只是来源机器的历史
> 基线，不代表接收方设备。首次使用必须重新探测设备，并重新授权 SSH 公钥。

## 1. 包内有什么

| 内容 | 说明 |
|---|---|
| `.claude/skills/` | 5 个 Skill 真源：`ios-recon` / `ios-unpack` / `ios-dynamic` / `ios-protocol-signature` / `ios-skill-evolver` |
| `.claude/memory/` | 191 个项目记忆文件与 `MEMORY.md` 索引 |
| `CLAUDE.md` / `AGENTS.md` | 项目总规与跨客户端入口 |
| `.cursor/rules/` | Cursor 规则 |
| `mcp/ios-device-mcp/` | 自建 `ios-device` MCP（16 个公开工具）及 owned Frida worker |
| `mcp/frida-mcp/` | `frida-mcp` 0.1.1 源码快照（通用 27042 兼容入口） |
| `mcp/ida-pro-mcp/` | `ida-pro-mcp` 2.0.0 源码（IDA 深度静态，可选） |
| `tools/` | `ios-device` 运行时模块 + 技能维护/同步脚本 |
| `projects/` | 899 个文本文件：各项目 `README.md`、`docs/**/*.md`，以及 Skill 直接引用的 3 个非文档文件（约 10 MB） |
| `frida-mod/` | 魔改 Frida 的构建/部署脚本文档、canary、svc-bypass；**不含**设备二进制与私钥 |
| `wheels/` | 145 个 cp313/win_amd64 wheel + `frida-tools`/`hexdump` sdist，约 143 MB |
| `runtime/` | Python 3.13.5 amd64 安装器（PSF 签名，离线安装用） |
| `.mcp.json` | 3 台 MCP 的占位配置；`setup.ps1` 写入本机绝对路径与 UDID |
| `.agents` / `.dsh` / `.cursor` / `.zcode` | 技能/记忆/客户端 MCP 的派生快照 |

## 2. 快速开始

解压后进入顶层目录（不要直接在 zip 里运行）：

```powershell
Expand-Archive .\ios-reverser-skills-portable-20261118.zip -DestinationPath C:\ios-rev
cd C:\ios-rev\ios-reverser-skills-portable-20261118

# 如果本机没有 Python 3.13，先离线安装（勾选 Add Python to PATH）：
# .\runtime\python-3.13.5-amd64.exe

# 安装依赖、生成 SSH 密钥、写入 .mcp.json 与客户端镜像
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -DeviceUdid <你的完整UDID>
```

多设备可传候选列表（逗号分隔，首项优先）：

```powershell
.\setup.ps1 -DeviceUdid "UDID1,UDID2"
```

需要 apt 代理时再加 `-AptProxy http://PROXY_HOST:PORT`。Frida 端口默认
`127.0.0.1:27045`，可用 `-FridaRemote` / `-FridaDevicePort` 改。

然后：

1. 用 Claude Code 打开这个目录，`/mcp` 应看到 `ios-device`、`frida-mcp`、
   `ida-pro-mcp` 三台。
2. 先跑 `ios_info`，确认设备、越狱、SSH、Frida 端口实际状态。
3. 用 `ios_setup_auth`（mobile + sudo）或手动把 `frida-mod/keys/id_ios.pub`
   写进设备 `authorized_keys`。
4. 读 `.claude/skills/ios-recon/SKILL.md`，按证据缺口选 Skill。

`setup.ps1` 默认离线安装：它只从 `wheels/` 取包，不访问 PyPI。首次会创建
`.venv`、安装 3 台 MCP 的 Python 依赖、生成 Ed25519 密钥，并写出：

- `.mcp.json`
- `.cursor/mcp.json`
- `.agents/mcp.json`
- `.kimi-code/mcp.json`
- `.zcode/config.json`
- `.codex/config.toml`
- `.claude/settings.local.json`（启用三台项目 MCP）

## 3. 环境要求

- Windows 10/11，PowerShell 5.1+。
- **Python 3.13.x**（wheel 是 cp313；包内 `runtime/` 带 3.13.5 安装器）。
- `ssh-keygen` 在 PATH 中（Windows OpenSSH Client 自带）。
- Claude Code（或其他 MCP 客户端）；Cursor/ZCode/KimiCode/Codex/DSH 的配置
  已一并生成，可按需使用。
- 一台已越狱、可 SSH 的 iPhone；设备端 Frida 27045 需接收方自行构建/部署
  （见第 7 节）。
- IDA Pro + `idapro` 包仅在用 `ida-pro-mcp` 时需要；不装不影响 3 个 Skill 和
  `ios-device`。

## 4. 验证

静态/导入级验证（setup 之后、不连设备）：

```powershell
.\.venv\Scripts\python.exe .\verify_bundle.py
```

刚解压、尚未运行 setup、没有 `.venv` 时，用系统 Python 3.13 只核全部 SHA-256：

```powershell
py -3.13 .\verify_bundle.py --manifest-only
```

> `MANIFEST.sha256` 是打包时的快照。`setup.ps1` 会改写 `.mcp.json` 并生成
> 新密钥，所以 setup 之后不要再用 `--manifest` 判失败；改用默认验证。

通过后会打印 `PASS` 和 `ios-device tools: 16`。若 `IOS_DEVICE_UDID` 仍是
`CHANGE_ME_REQUIRED`，只给 WARN，不会 FAIL。

## 5. MCP 边界

| MCP | 用途 | 边界 |
|---|---|---|
| `ios-device` | SSH/usbmux、应用/文件、有界诊断、owned Frida worker（27045） | `ios_diagnostics` 实时动作 1–15 秒、PCAP 1–100 包，拒绝覆盖；不自动启动业务 App |
| `frida-mcp` | 通用 Frida 编排 | USB 默认 27042；抗检测目标不要用 |
| `ida-pro-mcp` | Mach-O/arm64 深度静态 | 需 IDA + IDA 端插件；多实例禁并行 decompile；busy/超时不自动结束 GUI |

`ios-device` 的 SSH 私钥固定读 `frida-mod/keys/id_ios`；`setup.ps1` 生成新钥，
**不会**沿用来源机器的私钥。包内没有真实 UDID、代理、私钥、账号或 Cookie。

## 6. 目录结构

```text
ios-reverser-skills-portable-20261118/
├── .claude/              # skills / memory / settings.local.json
├── .agents/skills/       # 技能派生快照（ZCode/KimiCode）
├── .dsh/skills/          # 技能派生快照（DSH）
├── .cursor/rules/        # Cursor 规则
├── .cursor/mcp.json      # setup 生成
├── .zcode/config.json    # setup 生成
├── .codex/config.toml    # setup 生成
├── mcp/                  # 3 台 MCP 源码
├── tools/                # 运行时模块 + 维护/同步脚本
├── projects/             # 899 个项目文档/README/3 个被引用文件
├── frida-mod/            # 脚本、canary、svc-bypass、keys 占位
├── wheels/               # 离线依赖
├── runtime/              # Python 3.13.5 安装器
├── setup.ps1
├── verify_bundle.py
├── MANIFEST.sha256
└── README.md
```

修改 Skill 只改 `.claude/skills/`，然后同步派生快照：

```powershell
powershell -ExecutionPolicy Bypass -File .\tools\sync-skills.ps1
```

（本包用真实目录快照而不是 junction，避免换机后绝对路径失效。）

## 7. 设备端 Frida 27045（未随包提供）

包内 `frida-mod/` 只有构建/部署脚本与 canary，不含约 700 MB 的设备二进制。
接收方必须自己构建、重签、部署并验证：

- `frida-mod/README.md` 是构建/部署说明的入口。
- 参考部署入口是 `coreservd@27045` / `svc-bypass`，不是 27042。
- 设备二进制、`.deb`、`.dylib`、`.orig` 备份都在来源机器的 `frida-mod/`；
  需要时按 `OPTIONAL_BINARIES.md` 单独复制。
- 没有设备端 Frida 时，`ios_info`、`ios_ssh`、`ios_apps` 等 SSH 工具仍可用；
  `ios_frida` 会失败。

## 8. 没有包含什么（避免“静默缺失”）

| 未包含 | 原因 | 怎么补 |
|---|---|---|
| `projects/**/ipa`、`binary_analysis`、`capture`、`artifacts` 二进制 | 来源 `projects` 约 101 GB | 只复制需要的目标目录 |
| `.venv/` | 1 GB，且路径绑定来源机器 | `setup.ps1` 从 `wheels/` 重建 |
| `tools/lldb-win`、`ffmpeg`、`cloudflared`、`rcodesign` 等大件 | 约 4 GB | 按需从来源 `tools/` 复制，或单独安装 |
| `frida-mod` 设备二进制/备份 | 约 700 MB，且含设备特定签名 | 见 `OPTIONAL_BINARIES.md` |
| `downloads/` 第三方安装包 | 约 516 MB | 按需复制 |
| SSH 私钥、真实 UDID、代理、账号、Cookie | 安全与可移植性 | `setup.ps1` 生成新钥；UDID 由你传入 |
| IDA 安装与 `idapro` wheel | 商业软件 | 用你自己的 IDA；`ida-pro-mcp` 可后装 |

## 9. 安全与隐私

- 打包时已把来源机器的真实 UDID、退役 UDID、设备序列号、局域网代理替换为
  `CHANGE_ME_REQUIRED` / `RETIRED_DEVICE_UDID` / `<DEVICE_SERIAL>` /
  `PROXY_HOST`；`CLAUDE.md` 与 `ios-recon` 中的参考设备记录也做了同样处理。
- 包内**没有** `frida-mod/keys/id_ios` 私钥；只有占位 README。setup 生成新钥。
- `projects/` 只收文本，但仍可能含业务字段、请求样例、历史抓包摘要。对外转发
  前请自行评估；不要把它当“无业务数据”的公开包。
- `.mcp.json` 中的 UDID 是你自己的；不要把填好的 `.mcp.json` 再分发。

## 10. 常见问题

**`Python 3.13.x is required`**
运行 `runtime\python-3.13.5-amd64.exe`，勾选 Add Python to PATH；或安装任意
3.13.x，然后重跑 setup。不要用 3.11/3.12，wheel 不匹配。

**`No matching distribution found` / 一直访问 PyPI**
setup 使用了 `--no-index --find-links wheels`。确认 `wheels/` 完整（145 个
文件）；不要在 setup 里加 `--index-url`。

**`/mcp` 看不到服务**
先看 `.mcp.json` 是否是绝对路径（setup 会写）；重启客户端；确认
`.venv\Scripts\python.exe`、`frida-mcp.exe`、`ida-pro-mcp.exe` 都存在。

**`ios_info` 连不上**
`tidevice list` 看设备；确认 UDID 完整、SSH 公钥已授权、27045 relay 在跑。
空枚举或握手 hang 不是自动恢复指令，先分别定位 AMDS / relay / 设备服务。

**`ida-pro-mcp` 启动报 `idapro` 缺失**
标准 MCP 传输不 import `idapro`，可先不管；要用 IDA 工具时，在 IDA 安装环境
装 `idapro`，并运行 `setup.ps1 -InstallIdaPlugin`。

**改了 Skill，其他客户端没变**
运行 `tools\sync-skills.ps1`；本包用真实目录快照，不会自动 junction。

## 11. 版本锚点

- Skills：2026-11-18 更新（设备画像谱系 + 风控谱系）。
- Python：3.13.5（安装器 SHA-256 `C1CB40978B28F696B111C36034A1BDEDA17D25E35C74A08EF5E5FF405A63FC20`）。
- frida `17.15.3`、frida-tools `14.10.4`、frida-mcp `0.1.1`。
- tidevice `0.12.11`、pymobiledevice3 `9.33.1`。
- mcp `1.28.1`、paramiko `5.0.0`、psutil `7.2.2`、tomli-w `1.2.0`。
- ida-pro-mcp `2.0.0`。
- `ios-device` 16 个公开工具。

## 12. 回滚

- 解压目录整体删除即可；`setup.ps1` 只写包内文件，不写全局 profile。
- 若要回到未配置状态：删除 `.venv/`、`frida-mod/keys/id_ios*`，恢复
  `.mcp.json` 为包内占位版本（zip 里有原始 `.mcp.json`）。
- `MANIFEST.sha256` 可核对解压后的原始文件；setup 之后 `.mcp.json` 会变，
  这是预期行为。
