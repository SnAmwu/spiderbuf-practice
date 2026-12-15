# iOS 设备注册、密钥与证明谱系

用于 App 首启设备入库、登录后绑定、风险凭证及敏感请求分析。静态入口交 ios-recon，运行期证据交 ios-dynamic；这里负责全链谱系、生命周期与交付边界。只吸收当前样本能证明的节点，不套固定注册流水线。

## 对象先拆开

| 对象 | 常见材料 | 作用域与限制 |
|---|---|---|
| 安装实例 | App 自建 UUID、首次启动标记 | 生命周期依保存/备份策略；不是物理设备或账号身份 |
| Vendor 关联 | `identifierForVendor` / IDFV | 同设备同 Vendor 关联；删除该 Vendor 全部 App 后重装可变，单 App 重装样本不能证明永久不变 |
| 广告标识 | IDFA / ATT 状态 | 受授权及平台规则约束；全零/不可用不等于设备异常，不能作为必需的通用设备注册主键 |
| 本地凭据/状态 | Keychain item、UserDefaults、App Group 文件 | 不同访问组/容器/同步与可访问策略，不能只按键名或值相同合并 |
| 密钥身份 | SecKey 引用、tag、App Attest key identifier、公钥 | key ID 只是索引；保留字符串不证明底层密钥仍有效 |
| 平台证明 | App Attest attestation/assertion、DeviceCheck token | 各自用途与信任链不同，不是普通自定义签名或永久设备号 |
| 服务端设备记录 | register 返回 device/enrollment ID | 服务器分配的关系对象；值不变不证明底层设备或安装没变 |
| 风险/设备凭证 | SDK blob、token、Cookie | 先找签发与消费点；TTL、账号/设备/请求绑定未知就留空 |
| 账号与会话 | account ID、access/refresh token、session | 与设备登记分开验收；服务端下发不自动等于客户端不变透传 |
| 推送寻址 | APNs device token | App/环境相关推送材料，可变化；字段叫 device_token 不足以确定含义 |

①②③ 是粗分；正式谱系仍用来源四类：静态常量、本地生成、服务端下发、由已知字段派生。不确定时填待定和已知 API/响应锚点。身份类型、来源、运行依赖分列，不能用“设备态”掩盖生成缺口。

## 画像拆解与跨 SDK 星座

注册谱系回答“对象与状态如何流转”，[设备画像谱系](ios-device-profile-taxonomy.md)回答“设备侧观测面如何拆解、哪些字段能同时成立”。首启/注册/风控分析先按该参考建立三层视图（采集面→封装面→消费面）、D1–D9 信号域、字段五属性（来源/稳定性/唯一性/采集条件/可篡改）、注册阶段快照（S0–S9）与一致性矩阵；本文件只保留对象级结论。

- 单字段/单 SDK ID 不当唯一设备身份；同一逻辑设备的多通道标识按星座矩阵核对，真机凭证与伪造 ID 不混用。
- 画像冲突（机型/容量/OS build/boottime/语言/运营商/UA/版本三件套/沙盒生日/风险标志）先列允许例外，再设计单变量或原版对照；服务端是否消费这些约束不可见时只写“客户端画像冲突”。
- 服务端可能用稳定字段把新安装归并到旧设备档案，也可能拆分；双清后 `device_id` 不变只支持归并候选，不证明永久硬件 ID。详细表见画像谱系。

## 重建实际注册状态图

待查节点包括安装/首次启动、配置与 Challenge、密钥生成、平台证明、公钥/设备登记、凭证保存、账号绑定、遥测、业务请求、刷新、过期、解绑/撤销和重新登记。顺序、并行和缺省以实际证据为准。

每条边写：触发事件 → ObjC/Swift/C 实际调用 → 请求/响应 → 本地写入/读取 → 下一消费者。记录 bundle ID、Team/App ID、Mach-O UUID/hash、相对地址、版本和签名/entitlements。只有静态引用时标“代码支持未运行”；字符串、时间相邻和相同 token 外观都不能填成已证因果。

对异步 completion handler、delegate、Swift task 和后台 URLSession，用可验证的 task/request/key ID、回调关联与单调时钟交叉定位。只靠日志时间近不能确定哪次 Challenge 对应哪次证明。

## SDK 初始化、画像与事件的全链审计

先建 SDK 清单：名称/版本、静态链接或 framework/extension、初始化调用方、进程/队列、启动条件、配置来源、存储命名空间、提交域名/网络栈。字符串或 SDK 文档只能标候选；以调用、读取或网络关联证明当前路径。多个 SDK 不默认共享安装 ID、缓存、账号标签或初始化完成条件。

按实际证据连接下列 **16 个检查面**，每项填已观察、静态支持未执行、官方文档能力、未知或有依据不适用；不适用须给当前版本/配置/路径依据。编号用于覆盖核对，不要求按顺序执行，也不要求所有 App 都具有这些节点：

| 节点 | iOS 取证锚点与需要回答的问题 |
|---|---|
| 01 SDK 清单与版本 | 二进制/hash、适配层、framework/extension、进程与动态启用条件，不只看主程序 |
| 02 初始化入口与顺序 | App/Scene delegate、自动初始化/swizzling、completion/ready、首次/重复初始化与线程队列；晚 Hook 可能漏已完成阶段 |
| 03 本地已有状态 | 默认值、旧安装/SDK ID、Keychain/密钥、数据库、内存缓存、恢复状态与上次回执；不把旧值当本轮生成 |
| 04 远程配置 | 默认、下载、缓存、已生效版本及灰度/TTL/开关；收到配置不等于生效 |
| 05 采集条件 | 系统/权限/同意、前后台/首次解锁、API 支持和错误分支；不把缺失补成虚构值 |
| 06 画像采集 | 每字段具体系统 API/SDK getter、取值/错误、采样时间、缓存与变化条件 |
| 07 特征加工 | 原始输入、缺省语义、规范化/聚合/摘要/编码/压缩/加密的先后关系与输出消费者 |
| 08 身份和密钥建立 | 安装/SDK ID、Keychain 项、key ID/公钥及证明、服务端设备记录与映射；同形字符串不直接合并 |
| 09 事件产生 | 自动/手动触发、事件 schema、时钟/序号、身份/session 与配置快照 |
| 10 队列与批次 | 入队/持久化、批次 ID、采样/去重、阈值/flush、重试与失败保留；队列清除是否仅由上传 ACK 触发 |
| 11 实际传输 | URLSession/后台任务/Network.framework/WKWebView/自带库覆盖、请求摘要、域名、重试与连接关联 |
| 12 回执语义 | HTTP、批次/条目 ACK、错误和服务器时间、返回 ID/token/配置；部分成功不能视为全批完成 |
| 13 回执本地落库 | 解析、UserDefaults/Keychain/数据库/内存写入、原子替换与读者可见性；回包新 token 不等于下游已使用 |
| 14 账号/会话关联 | 匿名→登录、退出/用户切换、SDK 标签、本地绑定与服务端关系分别取证 |
| 15 业务前置消费 | 实际读取状态、ready 控制条件、降级与失败分支、设备记录被指定业务接受的判官 |
| 16 更新与恢复 | 自然到期/刷新、断网补发、正常重启、升级/迁移、撤销与失败恢复；缺样本时仅设计实验 |

**已有 SDK 身份、设备登记请求/回执、客户端持久化、服务端设备记录入库及业务采用是独立状态。** 13 专指回执在客户端的保存/读取；不能用它证明服务器写入数据库。服务端入库/映射需要可关联日志或指定下游判官，内部不可见就明确未知；客户端 ready 或 SDK 注册成功也不能替代业务设备登记。

### 目标实际使用相应 SDK 时的初始化盲区

仅发现对应库/版本和适配证据后再检查，以下不是默认集成要求：

- FCM Apple 平台的 swizzling 可承担 APNs token 到 FID/FCM 登记的映射及下行回调的 Analytics 采集；核 Info.plist、AppDelegate/SwiftUI adaptor、实际 delegate、swizzling 开关与显式映射路径，不能因业务代码没有 `sendRegistration` 就断言未登记。
- `FirebaseMessagingAutoInitEnabled` 和运行时自动初始化设置分别核对；官方资料说明运行时设置可跨 App 重启保留。仅查看本轮 Info.plist 或只抓点击注册后的短窗口不足以排除之前建立的状态，不通过删缓存或重装来省略这条谱系。
- 当前官方资料同时描述 FID 登记和 legacy token 路径；按目标 SDK/API 版本追 APNs 回调、FID/FCM 映射、登记刷新及业务服务端上传。不把 FID 与推送路由标识断言为所有版本必定不同，也不把它们合并成业务账号或永久硬件身份。
- 推送登记、Analytics 可见、业务设备入库可能共享时序或标识，但服务器与判官不同。配置跨启动激活、事件延迟批量上传与调试模式改变上传时序都是需按目标实现取证的候选，不能用公开能力替代当前调用或必要性证据。

画像字段逐项登记：**API/生产者 → 采集条件及失败缺省 → 原始值/变换 → 缓存/更新 → 入队字段 → 请求/消费者**，附权限、配置、时间与证据锚点。域、稳定性/唯一性、一致性与星座按[设备画像谱系](ios-device-profile-taxonomy.md)登记；本表只保留字段链。缺省值、不可访问、未评估与空结果必须分开，不能一概当作设备异常。

事件账本至少串起 **产生 → 入队 → 触发上传 → 实际发出 → 接收端 ACK → 本地提交/清队列 → 后续消费者**，用事件/批次/请求 ID 和字节摘要关联。`logEvent`、`flush`、HTTP 200、批次 ACK、条目成功、落库与最终业务消费分别验收；ACK 只按观察到的协议语义解释，不能补造画像计算、异步传播或评分完成。

## 前置依赖的两类证据与必要性

- **直接材料依赖**：响应 ID/token/配置/时间 → 保存与读取 → 后续请求字段/运算。保留实际字节或变换关系，不能因回包出现 token 就填“透传”。
- **服务端状态依赖**：后续请求不直接携带新材料，但可能使用先前已关联状态。需要实现、关联验证/决策日志或控制混杂的对照支持；记录关联键、处理状态、请求时间及消费证据。没有返回 token 不能排除，也不能据此虚构后端画像表。

每条依赖标为：**已证实必要、已证实参与但必要性待定、候选必要、当前范围可独立、未知**。字段进入签名/请求证明参与；当前代码必须等待 ready 证明该代码路径的控制依赖；服务端强制要求仍须单独取证。缺省/降级路径未知时不得直接升级成必要；代理缺包也不能把全部埋点认成注册前置。恢复一处仍失败时比较最后到达层和新失败分支，不以最终错误码相同否定局部修复。

## 能力验收分开记录

**已有会话热启动、正常进程冷启动、自然到期/刷新、新安装或新身份建立**分别填写判官、前置状态、实际执行和未知项。正常冷启动不意味着清 Keychain、换设备或重装。原版先运行后重构请求才能成功时，披露原版生成材料或服务端状态的依赖并继续查出生/刷新链；不得把一次热会话成功交付成可独立建立新身份。破坏性状态变更不属于默认采样方式。

## 字段与存储谱系

每个相关 header/query/body/嵌套字段及必要本地状态一行：

| 列 | 需要留下的证据 |
|---|---|
| 字段路径 / 身份类型 | 接口与方向、JSONPath/二进制偏移；安装、密钥、证明、设备记录、账号/会话分别列 |
| 来源 / 生产者 | 四类之一或待定；具体 API、响应位置、生成函数与版本 |
| 生成 / 封装输入 | method/path/query、容器/顺序/编码、压缩、摘要/签名/密文依赖分别追踪 |
| 存储 / 读取 | SecItem 查询属性、UserDefaults suite、数据库/文件或内存；写入与读取锚点 |
| 消费者 / 验证方 | 请求构建或本地校验点；服务端验证不可见则明确未知 |
| 生命周期 / 绑定 | TTL、刷新、撤销；安装、Vendor、密钥、账号/session、请求绑定分别标状态 |
| 对照 / 复现边界 | 单变量与原始证据；可本地计算、系统/硬件/平台服务/上游依赖及未解部分 |

从上游响应拿到 token，只能证明签发来源；需要闭合响应值→读取→消费才能断言透传，途中也可能派生或再次封装。原始敏感材料留在目标受控证据目录，报告只用摘要/稳定脱敏标签和文件锚点，不把可用凭证或私钥粘进 Skill。

## 服务端设备档案的合并与拆分

客户端清 Keychain/容器后服务端仍可能保留设备档；双清后 `device_id` 不变只支持“稳定字段归并”候选，不证明永久硬件 ID。判据、候选机制与反证表见[画像谱系](ios-device-profile-taxonomy.md)的“服务端设备档案的合并与拆分”。本文件只要求：安装、IDFV、Keychain、密钥/证明、服务端记录、账号会话分别登记，不用一次重装结果外推生命周期。

## Keychain、App Group 与生命周期

- `keychain-access-groups` 管 Keychain 共享权限；`com.apple.security.application-groups` 管 App Group 共享容器等能力。名字相似不证明二者相同，也不证明数据必然跨 App/扩展共享。
- 检查 `kSecClass`、service/account/tag、access group、`kSecAttrAccessible`、`kSecAttrSynchronizable` 与实际读写条件；不要为盘点把整个 Keychain 值导出。
- `ThisDeviceOnly` 影响向其他设备迁移；可访问级别、同步与备份各有条件。Keychain 不等于永久设备 ID，也不能统一断言卸载即清空或永远保留。
- Secure Enclave 私钥保护与普通 Keychain 数据不同。`SecKey`/`SecItem` API 出现不证明硬件级别；检查实际生成属性与使用路径。不能把不可导出的私钥当普通字节缓存读取。
- Face ID/Touch ID、用户在场或口令可约束密钥使用；本地验证成功不直接证明服务器业务账号真实身份。

生命周期矩阵优先填已有样本：进程重启、正常升级、凭证到期/刷新、退出/重新登录、卸载重装、备份恢复/设备迁移、Vendor 全部 App 移除、密钥撤销。每种事件分别观察安装 ID、IDFV、Keychain 项、key ID/公钥、服务端设备 ID、风险 token 和 session。

重装、删除 Keychain、恢复设备可能破坏不可恢复密钥或会话。本地梳理只设计实验；新动作先核当前授权、影响和恢复条件，已有授权不重复询问。不要把“新安装”默认实现成清空全设备状态。

## App Attest：首次证明与后续 assertion

1. 核对 `DCAppAttestService.isSupported`、环境及实际错误；不能仅凭系统版本或机型宣称可用。
2. 追踪 `generateKey` 返回的 key identifier 与保存位置。公钥/私钥关系和业务账号绑定分别记录，不能把 key ID 当可导出私钥或永久物理设备号。
3. 初次 `attestKey`：服务端 Challenge 与 `clientDataHash` 关联；服务端按 Apple 协议验证链、nonce、App ID / `rpIdHash`、key identifier/公钥关系、环境等，再登记可信公钥。
4. 后续 `generateAssertion`：用已建立的密钥关系保护所选请求数据；不是每个业务请求都重新向 Apple 申请 attestation。
5. 服务端核验 assertion 签名、请求数据摘要、App ID、Challenge/新鲜度及 counter。并发、乱序、重试和业务幂等需要专门状态设计；不能一概放宽计数，也不能机械按接收时间推定生成顺序。

`clientDataHash` 具体包含什么必须追实际序列化。单独签 Challenge 不自动覆盖 method/path/body/账号上下文；CBOR 可解析、证书字段同形、SDK 回调成功都不能替代服务器完整验证与业务结果。

App Attest key 可以跨正常升级保留，但不跨卸载重装、设备迁移或备份恢复；Keychain 里剩下旧 key ID 不改变这一点。不得为采样批量新建 key 或重复消费 attestation/Challenge。

App Attest 不能确定性识别全部受损系统，也不证明真人或正常业务意图。Fraud Risk Metric 是与 attested keys 数量有关的辅助估计，需记录 receipt 生命周期和查询语义；不是完整设备历史或固定封禁结论。

## DeviceCheck：少量设备状态，独立于 App Attest

- `DCDevice.generateToken` 返回临时 token；业务服务端用它和开发者鉴权材料向 Apple 查询/更新两个 bit。开发者的服务端 JWT 与设备 token 是不同凭据。
- 两个 bit 只有四种组合，可记业务标记；不是无限设备画像、UDID 或账号实名证明。
- 记录业务方给 bit 的实际含义、更新者、修改时间和状态清理策略。App 重装不等于服务端状态自然清空；也不能把 DeviceCheck token 当稳定设备主键。
- 没有服务端日志时，看到 token 调用不证明查询/更新已经发生；不要为“确认”自行写 bit 或触发权益流程。

## 硬件密钥与受管设备边界

一机一密可能指 App 实例、公钥登记或账号设备关系，按字段说明。**硬件保护、不可导出、当前可调用、平台证明、服务端强制要求**分别列证；任何一项都不自动证明其余项。记录具体 key 的创建属性/来源、调用与返回、请求参与、登记公钥及当前验证/策略关联。导出失败也可能来自 API/权限/格式错误，不能单凭失败确认硬件保护。硬件私钥不可导出，不排除受控进程请求它签名；能调用不代表私钥已纯算还原。自行创建 Secure Enclave key 也不自动得到 Apple 远程证明。其余原因没找到不构成硬件依赖的正面证据。

Managed Device Attestation 属于 MDM/ACME 等受管场景，需要对应系统、硬件及管理条件；不能作为任意消费 App 的通用设备身份 API。仓库记录的旧设备基线不证明支持这项能力，不为引入它升级/擦除或注册管理配置。

请求保护仍区分摘要、HMAC、数字签名、AEAD 的 key/nonce/tag/AAD、密钥派生、序列化和上游透传。TLS 服务端校验、mTLS 客户端凭证、应用签名和平台证明互不替代。

## 隐私与平台能力边界

设备风险信号、IDFV 关联、广告跟踪及通过信号派生唯一设备身份是不同用途。Apple 对设备 fingerprinting 有独立限制；特定反欺诈用途的 ATT 例外不等于无限采集或跨域识别许可。厂商宣称“稳定设备 ID”不能证明当前 iOS 版本获取了永久硬件标识。

## 交付与官方来源

用 [报告模板](../assets/device-enrollment-audit.md) 分开设备登记、密钥登记、账号绑定与业务效果。已解析本地算法可以单独交付；外部证明/签发依赖列到字段级，不能从某字段依赖平台直接终止整条本地分析，也不提前安排 oracle 兜底。画像域/一致性/星座细化见[设备画像谱系](ios-device-profile-taxonomy.md)，处置与错误码判因见[风控谱系](ios-risk-control-lineage.md)；本文件的 16 面与对象谱系仍是注册审计入口。

以下公开说明于 2026-09-17 核对；仅定义平台能力，具体 App 调用、支持情况与服务端消费需当前样本验证：

- [IDFV](https://developer.apple.com/documentation/uikit/uidevice/identifierforvendor)、[IDFA](https://developer.apple.com/documentation/adsupport/asidentifiermanager/advertisingidentifier)、[用户隐私与数据使用](https://developer.apple.com/app-store/user-privacy-and-data-use/)。
- [App Attest 建立完整性](https://developer.apple.com/documentation/devicecheck/establishing-your-app-s-integrity)、[服务端验证](https://developer.apple.com/documentation/devicecheck/validating-apps-that-connect-to-your-server)、[Fraud Risk Metric](https://developer.apple.com/documentation/devicecheck/assessing-fraud-risk)。
- [DeviceCheck 设备状态](https://developer.apple.com/documentation/devicecheck/accessing-and-modifying-per-device-data)、[Secure Enclave 密钥](https://developer.apple.com/documentation/security/protecting-keys-with-the-secure-enclave)、[Keychain 可访问属性](https://developer.apple.com/documentation/security/ksecattraccessiblewhenpasscodesetthisdeviceonly)。
- [Managed Device Attestation](https://support.apple.com/guide/deployment/managed-device-attestation-dep28afbde6a/web)。

2026-09-23 增补依据为本会话已获取的官方资料及 `sdk_research.md`/`sdk_sources.json` 取证记录；本次项目维护没有重新联网或测试目标。公开资料锚点：[FCM Apple 平台初始化](https://firebase.google.com/docs/cloud-messaging/ios/get-started)（swizzling、APNs 映射、自动初始化及运行时开关跨重启）、[FCM 登记管理](https://firebase.google.com/docs/cloud-messaging/manage-tokens)（FID 与 legacy 路径及版本范围）、[Firebase 安装身份](https://firebase.google.com/docs/projects/manage-installations)（安装身份与账号凭证区别）、[配置加载策略](https://firebase.google.com/docs/remote-config/loading)（跨启动激活）、[Analytics DebugView](https://firebase.google.com/docs/analytics/debugview)（采集/上传/可见性与调试模式）。这些只证明 SDK 能力，不证明目标采用或缺某埋点导致注册拒绝；会话来源 hash 存本轮维护 artifact 的 input-sources.json。
