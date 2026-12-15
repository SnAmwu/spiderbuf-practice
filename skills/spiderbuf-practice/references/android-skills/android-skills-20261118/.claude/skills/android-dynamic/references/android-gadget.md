# Android Gadget：免 Root 插桩与运行证据

在明确需要嵌入式插桩、无 Root 设备观察或 Gadget 故障判因时读取。本参考归 `android-dynamic`；免 Root 指在加载 Gadget 的目标进程内观察，不代表系统 Root、任意进程访问或自动解除完整性检查。
普通 APK 修改、重建、split 集合、对齐、重签和封装验收统一见 [APK 重打包](../../android-recon/references/android-repack.md)，这里不复制命令链。
本参考基于 2026-10-12 已阅读的公开正文及本仓库接口源码；公开文档、静态准备和目标运行验收分别记证，未测试的设备/App/版本组合保持未验证。

## 1. 先分清入口与授权动作

- frida-server 路线在设备侧提供注入服务；Gadget 是由目标自身加载的共享库，动态链接器执行其 constructor 后才启动。
- 仅需本地方案或工件检查时，不启动设备、server、监听、连接或 App；制作插桩包不自动授权安装、卸载、清数据或改全局环境。
- 无 Root 本身即可成为评估 Embedded 模式的理由，不要求先证明反 Frida；但不能因 attach 失败就循环重包或升级侵入度。
- 固定原 APK/split/SO hash、包名/版本、实际进程 ABI、待观察边界、Gadget/客户端版本及输出目录。运行阶段再核唯一 serial、进程身份与恢复基线。
- 保留原件和已有会话；新证书不能直接继承原安装身份。遇到签名冲突，按封装参考分诊，不把卸载原 App 当作默认准备步骤。

## 2. 必须有真实加载点

| 入口 | 适用前提 | 需要保留的证据 |
|---|---|---|
| 源码或 Smali 的库加载调用 | 该代码在目标进程中实际执行，且时机覆盖待观察调用 | 文件/方法/指令位置、原后差异、进程与运行日志 |
| 已有 native 库增加 Gadget 依赖 | App 确实会加载该 ELF，依赖能被解析，载入足够早 | 原后 ELF hash、依赖项、加载链、模块映射/错误日志 |
| Objection `patchapk` | 本机相应版本及其外部工具、输入形式已核对 | 实际命令/版本、修改清单、构建日志与逐层验收 |

库被放入 APK 不等于加载成功；新增 ELF 依赖不保证宿主库必然或及时加载。LIEF 官方教程是历史样本演示，不能推广为任意 APK 都能不改 DEX。
Objection Wiki 描述的默认 patch 流程会借 ADB 判断架构；无设备时要明确架构。调用前另核当前版本是否下载 Gadget或访问设备，不能把包装器默认视为纯离线动作。
不以工具名承诺自动处理所有 split、多进程、加固、自校验或版本组合；默认入口若不覆盖当前进程/时机，应先定位加载链。

## 3. ABI、配置与可读路径

- Gadget ABI 应匹配实际目标进程；手机支持 arm64 不证明每个进程都运行 arm64。同时核依赖库、所在 split 和实际安装集合。
- 官方 Android 命名示例是在 `lib/<abi>/` 放 `libgadget.so` 与 `libgadget.config.so`；后者是 UTF-8 JSON 文本，不是另一份 ELF。
- 名称随 Gadget 基名对应。配置必须在 Gadget 可发现、App 可读取的位置；ZIP 内存在条目不证明安装后可读。提取/压缩方式与 native 布局按封装参考核验。
- Script 的脚本也必须有真实文件系统路径；APK assets 中的文件不会仅因放入 ZIP 就自动成为示例中的可读路径。需要说明由谁、何时将它置于 App 可读目录。
- 多进程分别记录是否加载、配置路径和监听端口；主进程成功不能代表后台或 `:suffix` 进程已覆盖。

## 4. interaction 决定等待与通信

### Listen：等待控制端或允许先启动

默认 interaction 为 Listen；如下是显式保留默认等待的最小配置示意，不会由读取本文自动部署：

```json
{
  "interaction": {
    "type": "listen",
    "address": "127.0.0.1",
    "port": 27042,
    "on_load": "wait"
  }
}
```

`on_load=wait` 会在载入阶段等待控制端继续执行，启动像卡住不能直接判反检测。若任务允许先运行后观察，可选择 `resume`，但需要接受错过早期调用的边界。
默认端口冲突行为为 `fail`；不要盲目启动第二份服务或改成全网监听。需要转发时沿项目规则使用唯一 serial、`--no-rebind` 和精确清理。
Listen 提供 frida-server 兼容接口，但枚举仅代表当前嵌入程序：文档中的进程名为 `Gadget`，应用标识为 `re.frida.Gadget`；这不是原包名，也不是整机进程权限。
此模式涉及 socket/相应应用权限与连接条件；控制端和实际传输必须单独验证。仅出现端口或握手不证明目标 Hook 已命中。

### Script：自主执行本地脚本

```json
{
  "interaction": {
    "type": "script",
    "path": "observe.js",
    "on_change": "ignore"
  }
}
```

这里的相对路径相对 Gadget 所在位置；必须先证明该文件实际可读，也可使用明确的 App 可读绝对路径。配置示例不负责把脚本写入设备。
Script 不要求外部控制连接；脚本本身仍可能发起网络或修改状态，需按任务范围审查。可选 `rpc.exports.init(stage, parameters)` 提供初始化生命周期；返回未完成的 Promise 可阻塞放行。
初始化成功不证明加载 Gadget 前已发生的业务调用被覆盖；按真实加载时机界定“早期”。日志输出、脚本加载、目标回调命中分别留证。
Connect 会主动连接 Portal，不能用于声明完全无连接的方案；ScriptDirectory 用于多脚本目录，本参考不为普通单脚本任务默认增加该配置层。

## 5. 版本与 Java bridge：16.5 基线和 17 分开

- 本仓库既有 server 工作流使用专用 `.venv-frida-16.5.9`；server 版本基线见根 Rules。它不自动证明任意 Gadget 二进制与该客户端兼容。
- 为 Gadget 固定具体二进制来源/hash、ABI、Frida版本、客户端/Objection及脚本工具版本；不能因为公开文档介绍新版本，就替换既有 venv、server或全局配置。
- 官方 Gadget 文档说明从 Frida 17.0.0 起语言 bridge 不再内置于 runtime。自主 Script 使用 `Java.perform()` 时需导入 `frida-java-bridge`，并经如 `frida-compile` 的 bundler 处理。
- `import Java from 'frida-java-bridge'` 是构建输入的一部分，不是把 import 文本直接塞进任意16.5脚本就完成兼容；模块解析、打包产物和目标API均需核版本。
- CLI/工具是否另行提供 bridge 属于另一层，不把“17 runtime未内置”推成所有CLI场景必然没有Java；也不把旧教程裸 `Java.perform()` 当成17自主Script通用代码。
- LIEF 旧例中的API和 Objection Wiki 的历史 Gadget版本只说明原演示；采用前核当前依赖，不给未知组合填写成功率。

## 6. 当前 MCP 能力边界

依据 `android_mcp/servers/frida_orchestrator_mcp/server.py` 与同目录 `frida_ops.py`，本参考没有新增工具或参数：

- `start_frida_hook` 接收 `target/package/script_path/serial/spawn/pid`；`frida_rpc_call` 接收 `package/script_path/method/args/serial/spawn/pid/timeout`，均没有通用 `remote`、`host` 或 `endpoint` 参数。
- 实现先选择真实 ADB serial，再通过 `frida.get_device(...)` / `get_usb_device(...)` 选择设备；`ANDROID_MCP_FRIDA_DEVICE` 是既有设备选择值，不等同于动态 `add_remote_device(host:port)` 注册。
- `adb_forward` 可建立端口转发，但转发成功不会自动让上述工具支持任意 Gadget 端点。不能把 `host:port` 填入 `serial` 或编造新的 MCP 参数。
- 两个入口的 `spawn` 默认值不同：Hook为true，RPC为false；按已核实进程/生命周期选择，不拿server包名spawn流程直接套Gadget。
- Gadget 方案不以 Root/server 健康检查为必要前置。当前 `adb_ops.py` 的 `device_health` 会调用 `adb_root_shell` 和 `patched_frida_status`，因此免 Root 路线用必要的普通 ADB 状态/属性与目标进程检查，不调用它作通用预检。若现有工具不能表达所需连接，就明确接口缺口，使用本次允许且经核对的客户端入口或交出最小适配需求，不暗改 MCP/全局配置。
- 上述是源码契约检查，不是当前Gadget连接实测。运行时仍须读实际schema，配置存在和协议相似不能写成已支持/已验收。

## 7. 分层验收与失败分诊

依次保留各层结果，任务只做哪一层就交哪一层，不强制为补结论操作设备：

1. 工件层：修改清单、原后hash、ABI、配置/脚本可达性；签名、split和两层对齐使用封装参考。
2. 安装/启动层：仅在本次包含设备验证时记录实际结果，区分安装拒绝、加载失败与正常等待；不破坏原会话补测。
3. Gadget层：库/constructor或明确错误、真实interaction、脚本初始化或控制连接及对应进程；缺少观察权限时注明未知。
4. 目标层：待查方法的输入输出/调用关联与覆盖时窗；Hook装上、RPC返回、启动正常均不代替目标功能验收。
5. 收尾层：脚本/hash、依赖与未覆盖进程、临时forward/进程/配置恢复；RPC与Gadget依赖显式保留，不称离线纯算。

| 现象 | 先区分 | 下一项证据 |
|---|---|---|
| 放了SO但无日志/连接 | 未加载、ABI/依赖错误、错误进程或配置不可读 | 加载调用链、linker/logcat、实际文件/模块与进程 |
| 启动像卡住 | Listen默认wait、端口冲突、Script初始化等待或真实崩溃 | interaction、控制/脚本日志及异常栈，不直接判反Frida |
| Java不存在或import报错 | Frida/bridge/打包器版本不配或脚本未按模式构建 | 具体版本、脚本构建产物和错误位置，不盲换server |
| 已连接但目标方法未命中 | 进程/类加载器/时机/路径不对，或目标行为未发生 | 同次会话调用链、触发条件和覆盖盲区 |
| 修改包无法覆盖或部分业务失效 | 发布签名/安装身份、封装问题、目标自校验或外部依赖 | 先回封装参考核工件；业务字段/证明转protocol，不能凭错误码定因 |

## 8. 已阅读来源

- [Frida Gadget](https://frida.re/docs/gadget/)：constructor、Android配置、Listen/Script和17语言bridge；当前目标兼容性需另验。
- [Frida Modes](https://frida.re/docs/modes/)：Injected与Embedded、自主脚本模式；[Android](https://frida.re/docs/android/)：server与非Root路线的背景。
- [Objection Android patching](https://github.com/sensepost/objection/wiki/Patching-Android-Applications)：包装器依赖、架构选择和loadLibrary流程，历史示例不充当本机版本验证。
- [LIEF non-rooted Frida](https://lief.re/doc/latest/tutorials/09_frida_lief.html)：已有ELF增加依赖的历史示例；配置拼写以Frida当前正文为准。
- [OWASP MASTG-TECH-0026](https://mas.owasp.org/MASTG/techniques/android/MASTG-TECH-0026/)：非Root设备动态分析背景；指南中的卸载动作不自动进入本项目任务。
