# iOS 设备注册与风控证据报告 —— 美团 com.meituan.imeituan 12.66.201

> 生成：2026-09-19（campaign 实测）。只记录已观察节点与有依据的不适用；未知写缺证，未执行写实验设计。无任何可用 token/私钥/账号秘密进入本报告。

## 范围与判官

- 目标：**设备登记**（unionid/uuid/dpid 三件套发放并被服务端识别）为本轮判官；密钥登记、账号绑定未涉及（无账号操作）。
- 允许动作：冷启动 spawn 抓包、只读运行时探测、端点契约探测（低频）、真操作=纯协议注册重放（环境三因子后低频）。停止条件：09:00 campaign 截止；同字节请求 ≤3。
- 本轮实际执行：静态（解密二进制+IDA+capstone+元数据解析）/ 离线（算法对拍）/ 真机（9 次 spawn 全层抓包+运行时钩）/ 线上（unionid register ~16 次、mc/register ~12 次，均低频）。

## 版本与证据锚点

| App/bundle/版本 | Team/entitlements | Mach-O hash/架构 | 设备标签 | 账号/session | 网络库/观察点 | 证据目录 |
|---|---|---|---|---|---|---|
| 美团 12.66.201 / com.meituan.imeituan / build 349883 | 前缀 FSS9ANCQ68（keychain access group 实证）；entitlements 未全量提取 | sha256 前16=c03b8e2ca78a65f0，arm64，cryptsize=4096（部分加密），解密件 imeituan.decrypted 212MB | iPhone 7 Plus / iOS 15.8.8（UDID 前缀 f054f9…） | 无账号；设备态见下 | CFNetwork/NSURLSession + 内嵌 Cronet+BoringSSL+QUIC + ff01 明文长连接；观察点=libboringssl SSL_read/write + BSD tcpio + CommonCrypto + ObjC 请求层 | projects/meituan/capture/*（9 份）、CAMPAIGN_REPORT.md |

## 注册状态图（已观测）

| 事件/状态 | 前置条件 | 代码/接口锚点 | 输入 | 回调/响应/错误 | 状态写入与下一消费者 | 证据等级 |
|---|---|---|---|---|---|---|
| 首装隐私闸门 | 首启/部分启动 | ACCPrivacyAgreementAlertView（initAlertWithConfig:agreeBlock:…）、CIPPSPrivacyMonitorService privacyMode | 用户同意（本轮合成触发未成，弹窗类不定） | 弹窗构造完成即挡业务网络 | 同意态多处存储（未全定位） | 运行时方法表+7 启动行为模型 |
| unionid register | 本地 localId/sessionId 铸造 | ONIOneIDNetTask.startTaskWithCallBack: → NSURLSession | IosNativeDTO 六块 JSON（extension 必须字符串） | code=0 "generated"+unionId；code=-1 "输入不合法"（字段向导） | 服务端发放 unionId（32hex+18位时戳序列）；idfv=绑定键 | 线上实测+静态双证 |
| mc/register（uuid/dpid/CAID） | 本地 20 字段指纹；uuid 空或已登记 | ONIOnimaruComponent.requestTokenFromRemote: → NSURLSession | AES-128-ECB(key=mHeDq0uu6wFT1RIF) 加密的 pretty JSON | code=0 "OK,cache"（CAID 列表）/"OK,external"；invalid_input+加密"[]" | 返回 CAID；uuid/dpid 发放语义未直接观测到新发放 | TLS 明文抓包+静态+线上实测 |
| 令牌本地缓存 | mc/register 成功后 | ONIOneIdStorage checkOneIdWithDeviceInfo: | deviceInfo 字典 | 非空 NSString=本地令牌（不发网络） | ONIOnimaruModelAPI.onimaruString | 运行时钩（返 nil 强制走网络已验证） |
| ff01 长连接鉴权 | 业务触发（非每次启动） | METLongLinkChannel（静态深挖进行中） | 0x50 connect(union_id+RSA 公钥)→0x3c/0x3d 挑战→0x66 鉴权(1592B+HMAC) | 0x46 {"s":1} | 长连接会话 | 抓包帧格式 100% 还原；HMAC 覆盖已证 |
| NTP 反回拨 | 每次启动 | UDP:123 多服务器 + TCP 兜底 | — | Transmit 与墙钟一致 | 令牌墙时间基准 | 抓包+复算 |

未观测：卸载重装后 IDFV 变化、unionid/dpid 的 TTL 与刷新周期、App Attest 实际调用（attestMode 开关仅静态字符串）、DeviceCheck regDCDeviceToken: 实际触发。

## 字段谱系（关键身份字段）

| 字段 | 身份类型 | 来源 | 算法/依赖 | 持久化 | 消费者 | 生命周期 | 可本地复现 |
|---|---|---|---|---|---|---|---|
| unionId | 服务器设备 ID | 服务端发放（register） | 服务端生成：32hex+18位时戳序列 | keychain `oni.meituan.unionID`(FSS9ANCQ68.com.meituan.access) | ff01 握手 u 字段、业务 API | 一次发放长期绑定 idfv | ✅ 纯协议可获新发 |
| uuid（0000000000000B+48hex） | 服务器设备 ID | 服务端（设备首登时） | 形态=13零前缀+hex | keychain `oni.meituan.uuid` | Cookie uuid=、风控 | 长期 | ✅ 已登记身份可认领（fedpid）；新发放链路经 mc/register 未直接观测 |
| localid（52hex） | 本地生成 | 客户端（idfv hex 派生+随机 20hex 形态） | 本地 | keychain com.meituan.localID | register/mc 请求 | 每安装 | ✅ 可伪造 |
| sessionid（52hex） | 本地生成 | 客户端每次启动/会话 | 本地随机 | 内存/请求 | register idInfo.sessionId、mc sessionid | 每会话 | ✅ 可伪造 |
| idfv | IDFV | iOS（per-vendor） | 系统 | 系统管理 | register idInfo、mc 指纹、**服务端绑定键** | 卸载同 Vendor 全部 App 才变 | 伪造任意值可注册（服务端不验真伪） |
| idfa | IDFA | 系统（ATT 未授权=全零） | 系统 | — | register keyDeviceInfo | ATT 态 | ✅ 全零形态实测接受 |
| horn token（16hex） | 风险凭证 | 服务端（horn_ios，launch_protect） | 未知（CFNetwork 可抓点） | cookie/参数 | horn 配置请求 | 未测 TTL | ✅ 可抓取复用（重放未测） |
| de（32hex） | 设备指纹派生 | 本地（算法未解） | 未知 | 内存（mc 请求） | mc/register | 每请求 | ⚠ 随机值实测接受（OK,external） |
| mtgsig | 风险签名 | mtgsdk（/mtgsig/v2/...） | 未知 | 内存 | mapi 业务请求 | — | ❌ 未攻（不在判官范围） |
| siua | 传输签名 | NativeBridge call:4（mssdk 侧） | 静态不可见 | 内存 | SAK 层请求 | — | ❌ 未攻；**unionid/mc 两通道实测不需要** |

## 存储、身份与密钥边界

- IDFV：Vendor=Meituan 团队（FSS9ANCQ68）；同 Vendor 其他 App 未装。生命周期=卸载该 Vendor 全部 App。
- Keychain：access group `FSS9ANCQ68.com.meituan.access` 共享组，项目 com.meituan.unionID/uuid/localID、com.mtdp.dpid、oni.meituan.*（+T 变体）；未读取任何秘密值。
- App Group：group.com.meituan.imeituan(-beta)（静态字符串）；与 keychain 组分开。
- 本轮未触碰任何 SecItemAdd/Delete；nil-forcer 为进程内存级。

## 平台证明

- App Attest：仅静态证据（sakguard attestMode 开关字符串、`B09D965E` 灌注痕迹引用），未观察实际 generateKey/attestKey 调用。
- DeviceCheck：`regDCDeviceToken:` selector 存在（字符串级），未观察触发与消费。
- 结论：两判官通道均**不依赖**平台证明。

## 生命周期矩阵

| 事件 | installation/localid | IDFV | keychain 项 | 服务器记录 | 证据 |
|---|---|---|---|---|---|
| 进程重启 | 不变 | 不变 | 不变 | 不变（uuid 复用，"OK,cache"） | 实测（9 启动） |
| 到期/刷新 | 未知 | — | 未知 | register "generated"每次新发 unionid；mc sessionid 每会话换 | 部分实测 |
| 卸载重装 | 未测试（红线） | 预计变 | 预计 keychain 存留（keychain 不随卸载删除，除非删 Vendor 全部 App） | idfv 变→新身份 | 未测试 |
| 备份恢复 | 未测试 | — | — | — | 未测试 |

## 分层结果与捕获盲区

| 层 | 观察/覆盖 | 事实 | 无法推出 |
|---|---|---|---|
| DNS/TLS/边缘 | DNS+NTP+BSD+nw+ssl 钩全层 | api-unionid 经 HTTPDNS（无普通 DNS）；CFNetwork TLS 可抓；cronet 栈不可见；ff01=TCP:443 明文 | cronet 内嵌栈的 TLS 明文（未攻，非必需） |
| 签名/加密 | CC 全钩（key/in/out 16KB 预览） | HMAC/AES/令牌墙/防二次打包全复现；密钥 ASCII-hex 形态规律 | mtgsig、siua 算法 |
| 设备登记 | 双通道契约+重放 | unionid register/mc register 全通；idfv=绑定键 | uuid 新发放的响应字段形态（"OK,external" data=[]） |
| 业务效果 | homefeed 未测 | — | 已发放身份的业务级下游消费 |

## 预算与区分实验

| 请求 | 尝试总数 | 对象 | 响应 | 停止 |
|---|---|---|---|---|
| unionid/ios/register | ~16（含 9 探测+demo） | 全新伪造设备 | code=0 15/16（1 次字段向导） | 主动控量 |
| mc/register | ~12 | 真机身份/伪造 | 9 拒（字段不全期）→3 成（741B 后） | 已停（课题关闭） |
| 同字节最大 | 2 次（real-body 重放） | — | 第 2 次与第 1 次同响应 | 未触 3 |

关键区分实验记录：①body 逐字节=真机仍拒 → 假设"字段不全"→ 动态抓真机完整 body 证实（20 字段 vs 5 字段抽样）；②idfv 认领实验（fedpid）→ 证实服务端真实登记。

## 交付边界

- 已证：双通道纯协议注册全通（判官）；idfv 绑定键；AES key 三证；ff01 帧格式+HMAC。
- 依赖：无硬件/平台依赖；纯 Python（.venv cryptography+hmac+json）。
- 未解：uuid 新发放响应形态、mtgsig、siua 算法、ff01 0x66 体装配（子 Agent 进行中）、AES 注册包 key 派生。
- 失效条件：服务端策略收紧（如启用签名强制/TLS 指纹）；SDK 版本升级。
- 状态恢复：设备无持久改动；服务端多约 20 个测试身份。
