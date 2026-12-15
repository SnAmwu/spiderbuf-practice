---
name: android-recon
description: Android APK 静态侦察、修改与重打包：样本/工具预检、组件清单、jadx/apktool、资源/smali 修改、重建/对齐/重签名及 split 集合核验，网络栈/API/SDK 分诊与抓包治理。用于定位静态边界或制作修改包；Gadget 运行插桩、脱壳和协议签名还原转对应专项。
---

# Android Recon

## 任务边界

本 Skill 负责 Android 样本/设备就绪、静态证据、网络栈与抓包通路、专项分诊，以及本地 APK 修改、重建与签名封装产物。

- 空壳 DEX、VDEX、运行期解密 DEX/SO → `android-unpack`
- Frida/Gadget 运行插桩、反检测、SSL 强绕过、native 运行期 trace → `android-dynamic`
- 业务请求签名/加密判因、unidbg/Unicorn、纯算或 oracle 交付 → `protocol-signature-reverser`；APK 发布签名由本 Skill 处理。
- 不引入 iOS/IPA/Mach-O/越狱、PE 或通用 CTF 流程。

本仓库中的样本、工具和两台真机（Pixel 6 / Pixel 4 XL）默认属于用户已授权的本地 Android 环境，不重复询问授权。只有目标、设备、账号或系统扩展到仓库约定之外时，才重新确认范围。

## MCP 档位

已有本地样本的离线链优先 `static`；仅观察设备可用 `basic`，拉包/部署/代理变更等仍需 `full`。`analyze_pulled_apks` 当前属于 Frida 完整工具集，静态档可使用既有 `--archive-only` 本地脚本，不为找不到工具自行升级设备动作。档位启动与被禁用调用按根 Rules，不热切换现存会话。

需要IDA静态SO分析时，Agent按根Rules直接运行`python .claude/scripts/ida93_agent.py --target <实际仓库内绝对ELF路径> --list-tools`取schema，再用`--tool/--arguments`调用。入口自动准备/复用目标并选择内部inspect MCP，不让用户选配置或手开GUI；默认29项不变。无真实目标不猜最近IDB/13337，已有IDB需明确原ELF与关闭快照。遇in-flight/uncertain先核旧结果，不重放、删标记或换worker；声明表不是查询成功，成功输出须带目标hash/session/原始MCP结果。

## 固定事实

- 权威规则与当前证据门：仓库根 `CLAUDE.md`；历史留证准则：`.zcode/memory/reverse_principles.md`。
- ADB：`android_mcp\toolchain\bin\windows\platform-tools\adb.exe`，所有设备命令固定唯一 serial；MuMu 只作显式 fallback。
- 真机基线：Pixel 6 `21281FDF6001EV` / Android 14（主力战场机）；Pixel 4 XL `122ACS00001080` / Android 13（印度支付矩阵机，含 Tricky_Store/HookVIP）。两台均 arm64 root；多设备在线时所有命令显式 `-s <serial>`。开始动态或写设备前以当前探测结果为准，不凭文档假定在线。
- 输出必须进入 `projects/<target>/` 的 `apk/`、`decompiled/`、`capture/`、`artifacts/`、`docs/`；目录只用 ASCII，已有非空输出不覆盖。
- 优先使用自建 MCP：`frida-orchestrator-mcp`（设备/拉包/代理）、`reverse-index-mcp`（静态索引）。

## APK 修改与重打包的按需入口

要修改 Manifest/resources/smali/SO、制作“魔改包”、重建/重签名或处理 split 时，读 [APK 修改与重打包](references/android-repack.md)。先固定原包/证书/组件清单及改动范围，在新目录做无改动往返对照，再做最小修改；按构建、对齐/验签、安装、启动、目标行为分层报告。

JADX 输出不等于原构建工程，重打包不等于脱壳。使用 apksigner 时先完成修改和 zipalign 再签名；签名身份或 split 集合不匹配不能靠复制 META-INF 或自动卸载清数据修复。Gadget 的库/配置可以随本 Skill 封装，但加载点、连接和 Hook 证据由 [android-dynamic](../android-dynamic/SKILL.md)负责。

## 工作流

### 1. 锁定目标与基线

轻量问题先写可验证目标；需产物时补齐判官、形态、成功标准、止损线和已有样本。仅本地审查不启动设备；下列设备/网络项只在本次确需相应动作时核对。

记录：

- APK 路径、版本、SHA-256、包名；
- 当前 serial/state/ABI；
- jadx/apktool 版本；
- 新输出目录；
- 若将修改网络：当前 `http_proxy`、NAT 规则、CA hash 和恢复命令。

设备有多个、offline、包名不确定、恢复基线缺失或输出目录会被覆盖时，停止写操作。

### 2. 获取 APK 并区分工具故障、malformation 与壳

优先用 `pull_package_apk`，保留 base 与 split APK 清单。外部 APK 先计算 hash。

```powershell
tools\jadx\bin\jadx.bat --deobf --show-bad-code -d projects\<target>\decompiled\jadx <apk>
tools\apktool.bat d <apk> -o projects\<target>\decompiled\apktool_<timestamp>
```

- jadx 报错：用新 apktool 目录复现，并记录错误；不能直接判加固。
- 仅有 Stub/极少类：以壳特征复核后转 `android-unpack`。
- Java 可读：jadx 追调用链；需精确 Manifest/resources/smali 时再用 apktool，不要求所有任务双跑。
- ZIP 库存同时识别运行时组合：`index.android.bundle`/`.hbc`/`libhermes.so`（React Native/Hermes）、`libflutter.so`+`libapp.so`+`flutter_assets`（Flutter）、`libil2cpp.so`+`global-metadata.dat`（Unity IL2CPP）；单一文件只算候选。
- 只清点本地 APK 时用既有 `analyze_pulled_apks(root=..., output=新JSON绝对路径, archive_only=true)`，或下面的脚本；此模式不发现/启动 SDK 解析器，不访问设备，不替代 Manifest 解码。保持 base/split 各自来源，不能因文件名相似合并。

```powershell
python android_mcp\tools\analyze_device_apks.py --root projects\<target>\apk --archive-only --output projects\<target>\artifacts\apk_inventory_<timestamp>.json --pretty
```

结果 `archive_inventories` 绑定 APK SHA-256 与原 ZIP entry index/路径，保留同名及大小写不同项；逐项提供 DEX/SO/Manifest/resource-table 等候选的 hash、读取状态与预算覆盖。读取失败、加密、截断保留 partial/unknown；ABI 路径提示和 magic 不证明格式完整或 JNI 绑定，中央目录仍由 Python zipfile 整体读取。查看 hash/listing coverage 后再选择 JADX、资源解码或 SO 专项。

- 离线枚举 APK 内 `.cer/.der/.pem/.crt` 与 `network_security_config.xml`；可解析证书只记录 subject/issuer/有效期/SAN DNS。SAN 只是候选 host，不据此做网络探测或扩域。
- 记录反编译 warnings/failed methods；反编译成功不等于运行期逻辑已证实。

### 3. 先识别网络栈，再选抓包或 Hook 路径

| 静态锚点 | 判定 | 后续 |
|---|---|---|
| `okhttp3` / Retrofit | 标准 Java HTTP 栈 | 常规代理；需要 Hook 转 dynamic |
| Cronet / `libcronet` / TTNet | Chromium/native 栈 | 不继续堆 OkHttp Hook；转 dynamic/eCapture |
| ANet / `libtnet` / `libxquic` / MTOP | 阿里 native/QUIC | 在 recon 只记录栈与入口；实际 Hook 转 dynamic，签名转 protocol |
| Shark / NV / 私有隧道 | 美团系私有传输 | 保存真实流量形状；转 dynamic 或 `projects/fp_stack/` |
| `dart:io` / `libflutter` / `libapp.so` | Flutter native 网络 | 转 dynamic 的 native 边界 |

不要把某个 App 的入口或策略泛化为全局规则。网络栈结论要附字符串、类、导入符号或 maps 证据。

### 4. 建索引并闭合调用链

对 `projects/<target>/decompiled/` 使用：

1. `index_project`
2. `find_endpoint` / `find_symbol` / `search_strings`
3. `list_suspicious_sign_methods`
4. 从外部输入或 request builder 反向追到仓库层、JNI、签名器或网络 sink

API 记录至少包含 method/path、源文件与行号、参数/headers/body、调用链和未解动态字段。关键词命中、导出组件或 WebView API 只算候选；没有 source→sink 或运行证据时不能升级为结论。

### 4.1 设备注册与风控分诊

涉及首次启动、设备入库或账号设备绑定时，沿真实调用链标注：

- SDK 清单：组件/版本/角色候选、Manifest Provider/metadata、Application/手工 initializer、依赖顺序、进程与开关；不能只搜索 Activity。
- 配置与采集：默认/缓存/fetch/activate/实际读取、权限/采样条件、字段生产/合法缺失/变换；fetch 不等于生效，画像不造值。
- 事件与存储：schema/公共属性、队列、批次/重试/丢弃、ACK、落盘/读取；标多进程/native/后台观察面，未覆盖不判不存在。
- 安装 ID、系统标识、SDK 标识与服务端设备 ID 的读取/生成/回填位置，区分作用域，不按 `device_id` 字段名合并。
- Challenge 下发 → 密钥生成/alias → 公钥注册 → attestation 提交 → 设备凭证落盘；未知步骤明确留空，静态链路不证明服务端已经验证。状态图、腿序与验收以注册参考为准，此处只交静态锚点。
- 凭证刷新、轮换、过期、注销和账号/会话绑定入口，以及遥测上报与业务请求的依赖；缓存读取不自动等于本地算法。
- Java → JNI → serializer/signer → 网络提交点；标明实际网络库、TLS/HTTP/QUIC 路径、pinning/mTLS 配置证据与观察位置。
- SDK 指纹仅产生候选；静态存在、启用、实际参与和服务端强制分别取证。
- 画像字段按五层看板归类并标原始 API/单位/缺失表示；采集条件（权限/前后台/采样）与值域不靠设备常识补。

16 面覆盖、完整谱系与状态机交 `protocol-signature-reverser` 的[注册参考](../protocol-signature-reverser/references/android-device-enrollment.md)；画像字段拆解读[画像参考](../protocol-signature-reverser/references/android-device-profile.md)；拒绝归因读[判因参考](../protocol-signature-reverser/references/android-risk-transport.md)与[风控谱系](../protocol-signature-reverser/references/android-risk-lineage.md)；运行输入输出转 `android-dynamic`。此处交锚点、候选链和缺口，不为补证触发注册或重置。

### 5. 抓包治理

写代理前先确认真实监听端口和 PC 可达地址；Reqable/Charles 使用 OneLite 时，上游链为 `127.0.0.1:7892`。先保存 `http_proxy` 键是否存在及完整原值；读取失败时停止写入，不按“无代理”处理：

```powershell
android_mcp\toolchain\bin\windows\platform-tools\adb.exe -s <serial> shell settings list global
android_mcp\toolchain\bin\windows\platform-tools\adb.exe -s <serial> shell settings get global http_proxy
```

抓包结束仍通过同一 bundled ADB 和 serial 恢复：原先存在该键时，用 `settings put global http_proxy <保存的原值>` 回写（保留空值并正确引用）；原先不存在时，用 `settings delete global http_proxy` 删除本轮新增键。不能只凭 `get` 输出的 `null` 判断键不存在，也不无条件写 `:0`。恢复后重新核对键的存在状态与值均匹配基线。

- “ping/DNS 正常但 App 没网”：先查残留 `http_proxy`、NAT、`ip rule` 和死端口，不先归因为风控。
- Android 14 系统 CA 使用 Conscrypt APEX 路径；写入前备份，写后核对 hash/owner/mode，失败恢复。
- 强 pinning、代理检测、native TLS 或 QUIC 的实际绕过转 `android-dynamic`。
- WebView 只用 `webview_devtools` 发现当前设备 socket；临时 forward 必须 `--no-rebind`，结束按返回端口精确 remove。

## 失败分支

| 触发 | 一线处理 | 仍失败 |
|---|---|---|
| jadx 类残缺 | `--show-bad-code`、增加堆、核对 split APK | apktool/smali；若是空壳转 unpack |
| URL/接口搜不到 | 搜字符串拼接、Base64、解密器、request builder | 转 dynamic 捕获运行期参数 |
| 关键逻辑进入 JNI/SO | 保存 Java→JNI 边界、so hash/ABI | 转 dynamic/protocol，不在 Java 层死磕 |
| 抓不到核心包 | 复核监听端口、CA、目标网络栈 | native/QUIC 转 dynamic；传输指纹转 fp_stack |
| 原版 App 与自建请求表现不同 | 先做同环境、同流量形状与传输指纹对照 | 再交 protocol 判定签名/会话缺口 |

## 交付门

交付 `projects/<target>/README.md` 或 `docs/` 记录：样本与工具版本、组件/API/调用链证据、网络栈、抓包状态、路由决定、恢复状态和未解项。HTTP 200、JSON 可解析、索引命中或 jadx 能打开都不能单独充当业务成功。

收尾按基线恢复 proxy/NAT、forward、CA 与前台 App；未恢复项明确报告。工具、输出覆盖和专项职责限制见上述对应步骤。
