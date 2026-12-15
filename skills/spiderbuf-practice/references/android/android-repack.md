# APK 修改、重打包与签名封装

只在任务要修改 Manifest/resources/smali/SO、重建或重签 APK 时读取。本参考负责本地封装；Gadget 的加载与运行归 [android-dynamic](../../android-dynamic/references/android-gadget.md)，真实运行期 DEX/SO 提取归 android-unpack。

## 先把“魔改包”落到具体改动

| 要改什么 | 最小入口 | 必须留下的证据 |
|---|---|---|
| Manifest、资源、网络安全配置 | Apktool decode/build；追资源引用和组件声明 | 原值/新值及用途、资源/framework 版本；声明改变不证明网络栈采用 |
| 某个 DEX 方法 | Apktool 的 smali 往返，必要时独立 smali/baksmali | DEX/类/方法签名、寄存器/分支/调用 diff；JADX 只辅助阅读 |
| SO、assets 或其他原始文件 | 仅改目标成员，核压缩/对齐/路径和 ABI | 原/新 hash、ELF 或资源格式、加载依赖；不必无关地重建所有资源 |
| Gadget / 免 Root 插桩 | dynamic 确定实际加载点、库/配置；本 Skill 封装 | 加载改动与封装改动分列，运行后由 dynamic 验证 |
| split APK 或 AAB/APKS | 先列完整组件和依赖；AAB 用对应 bundletool 路线 | 输入格式、版本/证书、选定设备规格和最终组件集合 |

“改包成功”不是单一结论。开工写清要交付本地可验签 APK，还是包括安装、启动或某个功能；只验到哪层就报告哪层。已有会话、账号和原版安装不为制作样本自动重置。

## 输入与工具预检

1. 留原 APK、每个 split 的 SHA-256、包名/versionCode/minSdk/targetSdk、ABI 和原签名证书摘要；有 `.idsig` 时一并记录来源，不能套用到新文件。
2. 在 `projects/<target>/apk/`、`artifacts/` 下分开原包、无改动往返、修改包与最终输出；目录非空不覆盖。列出修改字段/成员、目的、预期可观察结果和恢复材料。
3. 记录实际 Java、Apktool、framework、aapt/aapt2、签名/对齐工具版本与路径。厂商资源用来源明确的 framework 和任务专用缓存路径，不清全局缓存碰运气。
4. 看本地帮助再选参数。网上 Apktool 3.x 的参数不自动适用于项目 2.x；`--copy-original` 复制 Manifest/META-INF 不是保持有效原签名。

2026-10-12 本地只读基线（文件/metadata，不是运行验证）：

| 项目入口或工具 | 核实情况 | 使用限制 |
|---|---|---|
| `tools/apktool.bat` → 同目录 JAR | JAR properties 为 2.11.1 | 主入口；`tools/so-reverse/apktool/` 另有 2.12.1，不能混写版本 |
| `tools/jadx/bin/jadx.bat` | 对应 1.5.1 JAR | `tools/so-reverse/jadx/` 另有 1.5.5；反编译文本不是原可构建工程 |
| `tools/uber-apk-signer.jar` | manifest 为 1.3.0；含 apksigner 实现与 zipalign 33.0.2 二进制 | 包存在不等于已验目标签名方案/16 KiB 参数；先核实际帮助、所用签名身份和输出 |
| 独立 SDK `apksigner` / `zipalign` | 在项目、PATH 和已检查的常见 SDK 路径未定位 | 执行前定位已安装 Build Tools；缺工具就报告确切缺口，不编造 SDK 路径或自动联网下载 |
| APKEditor/ARSCLib、google/smali | 公开文档候选 | 未在本次验证为通用运行入口；仅当现有路径缺口需要时评估 |

wrapper 可能优先使用 `JAVA_HOME`；项目有 JDK 目录不等于实际调用它。不要借目标专属旧重包脚本或只做 4 字节对齐的 `mini_zipalign` 充当通用封装/16 KiB 校验器。

## 往返对照与最小修改

- 首次采用某工具/配置处理该样本，先在新目录 decode → 不改内容直接 build，核资源、Manifest、DEX/SO 清单和异常；需运行验收且动作在任务范围内时，再做无改动重签包对照。不要把证书变化造成的差异归给业务补丁。
- 然后另起输出，只改约定资源/方法/库。只改 smali 可考虑不解码资源，只改资源可考虑不反汇编 DEX，但参数和保真效果仍需所用版本/样本验证。
- 修改前后同时看封装成员 diff 与语义 diff；压缩、时间戳、资源重排会改变 APK hash，不要求无改动重建与原 APK 字节相等。新增/消失/重复条目、方法缺失或资源 ID 变化必须解释。
- 资源缺 framework 就补准确来源和版本；不以忽略资源错误、补占位或 ARSCLib 能生成文件证明语义正确。JADX/Apktool 报错本身不是壳证据；真实代码缺失转 android-unpack。

## apksigner 路线：先对齐，后签名

以下是有本地 Build Tools 和自有测试 keystore 后的命令模板，均未对目标 APK 实跑。先把路径变量绑定到实际文件，输出全部指向新的工作目录；密码交互输入，不写入 Skill、日志或仓库。每步非零退出即停止，不能继续拿旧输出验收。

```powershell
# 已设置：$APKTOOL、$ZIPALIGN、$APKSIGNER、$SOURCE_APK、$DECODED、
# $UNSIGNED、$ALIGNED、$SIGNED、$KEYSTORE、$KEY_ALIAS；核新输出均不存在。
& $APKTOOL d $SOURCE_APK -o $DECODED
if ($LASTEXITCODE -ne 0) { throw 'decode failed' }
# 在此执行已记录的局部修改；无改动对照跳过修改。
& $APKTOOL b $DECODED -o $UNSIGNED
if ($LASTEXITCODE -ne 0) { throw 'build failed' }
# 仅在所选 zipalign 支持 -P 16，且此为当前封装要求时使用：
& $ZIPALIGN -P 16 -v 4 $UNSIGNED $ALIGNED
if ($LASTEXITCODE -ne 0) { throw 'alignment failed' }
& $APKSIGNER sign --ks $KEYSTORE --ks-key-alias $KEY_ALIAS --out $SIGNED $ALIGNED
if ($LASTEXITCODE -ne 0) { throw 'signing failed' }
& $APKSIGNER verify --verbose --print-certs $SIGNED
if ($LASTEXITCODE -ne 0) { throw 'signature verification failed' }
& $ZIPALIGN -c -P 16 -v 4 $SIGNED
if ($LASTEXITCODE -ne 0) { throw 'alignment verification failed' }
Get-FileHash -LiteralPath $SIGNED -Algorithm SHA256
```

- 最终 APK 签后不再写入；追加 DEX/SO、改压缩或再次对齐都会要求重新验签。旧 jarsigner 的顺序规则不同，不混入上述 apksigner 流程。
- 签名方案按 minSdk/目标系统和工具能力选择并保留 verify 输出，不机械关闭 v2/v3。v4 `.idsig` 需要配套 v2/v3；旧 idsig 不是新 APK 的有效附件。
- `-P 16` 管未压缩 SO 在 ZIP 中的位置，最后的 `4` 管其他条目的 4 字节对齐；`zipalign` 不改 SO 内部 ELF LOAD 段布局。16 KiB 目标另核 ELF 段、代码/SDK 页面大小假设与真实运行，不能只看 ZIP 对齐。

## 签名身份、split 与安装状态

原证书摘要是证据，不能用新 keystore 伪造同一签名身份。正常更新核已有安装的签名关系；合法密钥轮换另核相应密钥、证明链及平台支持。上传密钥与 Play 最终 App signing key 也不一定相同。

在风控/设备注册视角，重签本身就是一次身份变化：Android 8+ 的 Android ID/SSAID 按签名密钥、系统用户与设备限定作用域，平台证明的应用识别与部分服务端设备登记关系也可能按签名/安装身份区分。重签包首启可能被目标视为新安装/新设备，原安装的注册、密钥关系和会话不自动继承；实际身份字段与后果按[注册谱系](../../protocol-signature-reverser/references/android-device-enrollment.md)核实，不为取得该结论自动触发新注册、清数据或换账号。

split 最终集合须包名、versionCode、签名证书一致，包含本次所需 base、ABI/config/feature 依赖。重签 base 后需要给最终集合中其余 split 使用同一目标签名身份，不能与原签 split 混装；只改了 base 不代表只有 base 需要签名处理。比较每个 split 的验签结果，不靠文件名判同版本。

- `.aab` 是发布输入，`.apks` 是 APK 集合容器；bundletool 可按已知 device-spec 离线生成/提取。默认 debug key 不继承发布身份，只有 splits 不代表可反向恢复原 AAB/工程。
- APKEditor 的 split merge 是候选路线；合并能生成文件不证明 feature、资源和组件语义完整，保留原集合及逐项证据。
- 只有本次范围包含安装才选择单包安装或 bundled ADB 的 `install-multiple` 并固定 serial。安装前保存现有版本/证书/组件/数据恢复条件；更新失败不自动 `uninstall`、`pm clear` 或改包名。
- 换包名会影响 Provider authorities、权限、反射字符串、回调和证书绑定；不能称“无损共存”。APK 验签通过也不证明平台证明或远端业务接受，关联分析见[注册谱系](../../protocol-signature-reverser/references/android-device-enrollment.md)。

## 分层验收与失败分诊

| 层 | 可接受证据 | 不能外推 |
|---|---|---|
| 重建 | 新产物、原/新成员与语义 diff、补丁、工具/framework 日志 | 真实业务代码完整、可安装 |
| 封装 | 最终文件 hash、验签/证书输出、只读 ZIP 对齐；有 SO 时 ELF 检查 | 运行或 16 KiB 全面兼容 |
| 安装 | 目标 serial/系统、安装结果和系统实际包/证书/split 清单 | 已启动、旧数据关系正确 |
| 启动 | PID/进程、logcat/tombstone 与原版/无改动对照 | Hook 已生效、目标业务通过 |
| 目标行为 | 约定入口、输入输出、原版对照；Gadget 则由 dynamic 核加载/脚本证据 | 任意版本/设备/业务均兼容 |

| 症状 | 下一项区分检查 |
|---|---|
| decode/build 资源报错 | 当前参数/版本与 framework 来源、资源 ID/引用；无改动往返是否也失败 |
| verify 失败 | 是否对最终文件验签、签后修改、旧输出、签名方案/密钥和工具日志 |
| 安装报签名/缺 split 错误 | 已装证书、最终集合证书/版本/依赖；保留数据并报告身份缺口 |
| 添加 SO 后 linker/启动失败 | 进程 ABI、ELF 依赖与段对齐、ZIP 存储/提取策略、加载时机；不要直接判反插桩 |
| 启动正常但行为异常 | 原版、无改动重签包、补丁包的同环境对照；区分封装/证书变化与目标补丁 |

交付附原/新 hash、补丁清单、版本/密钥身份摘要（不含秘密）、最终 split 清单、执行命令/原日志及各层结果。未做安装/启动/业务或某 ABI/系统的验证明确写未验证；对照不能执行时只交本地结果和最小后续实验。

## 工具选择与来源

来源于 2026-10-12 已收集的官方正文/仓库快照。本次吸收未联网，公开能力不等于本机或目标已验证；完整快照索引与维护证据放仓库 `artifacts/skills_repack_20261012/`。

- [Apktool CLI](https://apktool.org/docs/cli-parameters/) / [frameworks](https://apktool.org/wiki/in-depth/frameworks/)：参数按所用版本核对。
- [apksigner](https://developer.android.com/tools/apksigner)、[zipalign](https://developer.android.com/tools/zipalign)、[App signing](https://developer.android.com/studio/publish/app-signing)：顺序、验签与身份。
- [v2](https://source.android.com/docs/security/features/apksigning/v2)、[v3](https://source.android.com/docs/security/features/apksigning/v3)、[v4](https://source.android.com/docs/security/features/apksigning/v4)：签名保护范围、轮换和 idsig。
- [PackageInstaller.Session](https://developer.android.com/reference/android/content/pm/PackageInstaller.Session)、[bundletool](https://developer.android.com/tools/bundletool)、[16 KiB](https://developer.android.com/guide/practices/page-sizes)：集合/封装/运行条件。
- [google/smali](https://github.com/google/smali)、[APKEditor](https://github.com/REAndroid/APKEditor)、[ARSCLib](https://github.com/REAndroid/ARSCLib)：DEX 或资源特殊缺口的候选，构建输出仍需分层验收。
- [apk-mitm](https://github.com/niklashigi/apk-mitm)：特定 HTTPS 检查准备工具，有 native/Flutter 覆盖边界，不增加重复 MCP；实际流量取证归 dynamic。
- [LSPatch](https://github.com/LSPosed/LSPatch)：官方库在所收集快照中已归档，只作历史免 Root 方案参考，不承诺当前兼容。[LSPosed](https://github.com/LSPosed/LSPosed) 的 Root 模块路线与 Gadget/LSPatch 分开。
