# iOS MCP 观察与返回契约

适用于用现有 `ios-device` / IDA 工具取证及解释返回值。接口事实以项目 `mcp/ios-device-mcp/server.py` 为准；本契约不增加工具、不改变默认参数，也不授权设备或业务动作。

## 纯host动作与启动边界

`ios_diagnostics`新增`host_toolchain`、`macho_inspect`、`macho_compare`三个action，沿用16个公开工具；仅补可选`input_path`/`compare_path`，旧设备参数默认不变。host动作在`_udid`前返回，无SSH/Frida/端口/子进程fallback；不写`output_path`，MCP输入限制项目内普通本地路径，128KiB超限报错而非静默截断。完整server仍在启动时import第三方依赖，host分支不新增设备操作≠缺Frida时MCP也能启动；真正独立入口是标准库CLI。

| host返回 | 证据范围 | 不证明 |
|---|---|---|
| host_toolchain的distribution/module/script/scan/requirements | 静态metadata、源码locator和声明；截断/重复/未知保留 | native可导入、ABI兼容、命令可执行、设备工具存在；不是自动安装 |
| macho_inspect的slice/LC/segment/crypt/UUID/签名版本范围 | 读取文件的声明结构；vmaddr不含运行slide；hash按实际请求范围标注 | 解密完成、签名有效、当前进程/IDB身份 |
| macho_compare的permitted differences与hash | 稳定输入前提下观察到的字节流差异；运行来源/完整解密等verified字段仍false | 原子/不可变快照；快速同尺寸改写可漏检，更不证明运行明文或业务 |

host失败为JSON `ok:false/error.code`，扫描成功的`ok:true`也不表示全部能力可用。实例与CLI边界只维护在[离线工具入口](../../ios-recon/references/offline-tooling.md)，不复制第二份工具矩阵。

## MCP外层与工具内层

本机mcp1.28.1对str返回提供`structuredContent.result`及`content[].text`；ios_frida内部JSON须再解析，先核RPC error/MCP isError，再核内层ok/error。真实负测已出现外层isError=false而内层ok=false，不能合并为任务成功。schema基础类型/默认不等于已表达全部运行期范围。

`no_device_checks`等组件字段只约束所属receiver/host分支，不覆盖外部worker；receiver只做host表示不等于整次ios_frida没连设备。真实协议/控制夹具证据见[本轮验收](../../../../artifacts/mcp_livecheck_20261025_134609/REPORT.md)，不外推当前IDE自动加载。

## 先记录观察覆盖

每次调用保存工具/参数摘要、目标 UDID 或 IDB、bundle/build/PID/启动身份、时间窗口、过滤条件、触发事件、原始返回与产物 hash。区分主 App、extension、后台 URLSession、WKWebView、Network.framework、自带网络库与观察盲区。绑定事件/批次/请求 ID，不能仅凭时间近关联异步回调。

| 当前工具返回 | 能证明什么 | 不能据此推断 |
|---|---|---|
| `ios_diagnostics(action="syslog")` 的 `count/lines/stop_reason/truncated` | 指定 UDID、过滤与有限窗口内返回的日志；`limit`/截断保留为覆盖限制 | 空列表不证明目标未执行或无检测；到时结束不是目标失败，非正常错误文本不能包装成空成功 |
| `crash_list` 的 `items/count/truncated` | 过滤后报告名清单；只列名，未读取报告正文 | 无条目不证明没有崩溃/看门狗；有文件名不证明反注入原因 |
| `pcap` 的 `path/bytes/sha256/packet_count` | 工具完成并保存的非空文件，`packet_count` 为请求的采集上限 | 不代表已解析包数、完整业务流、HTTP 成功或服务端消费；超时/错误不当成有效空抓包 |
| `ios_frida` 的 `handle/state/worker/pid/messages` | 新源码owned worker的lease、非消费事件页、typed消息与binary摘要/显式路径，ready仅脚本加载阶段 | starting不等于ready；host reaped不等于远端Hook撤销；空页/摘要不证明字节留存、异步回调或业务成功 |
| `ios_ssh` 合并 stdout/stderr 文本 | 远程命令返回的文本或工具失败提示 | 当前接口不提供结构化 exit status，文本为空不证明命令成功；需要退出码时在当前允许的命令内显式取证，不能编造返回字段 |
| IDA `server_health` / 查询 | 本次 IDB 与查询结果 | 健康响应不证明选中了目标；先核路径/版本地标，空交叉引用不证明代码永不存在 |

`ios_diagnostics` 的失败可能是 `[设备失败]`、`[syslog失败]`、`[crash_list失败]`、`[pcap失败]` 或参数 `[错误]` 文本；保留原文分类。正常 syslog 输出不公开底层 `returncode/stderr`，不能替它填 0；失败文本含 code 时保存该 code，不把子进程退出码当 HTTP 或 SDK verdict。实时动作 1–15 秒、PCAP 1–100 包及不存在的绝对输出路径边界保持不变。

## 动作、恢复和业务判官

`ios_frida` 原4参数前缀及默认spawn=True/wait=0.8保留；run也改为owned worker。新增action=run/start/poll/status/stop/forget及handle/ttl/capture_dir/after/limit，具体状态、分页、最终ACK、binary预算、grace与强取消边界只维护在[受控Hook契约](frida-owned-runtime.md)。当前已运行旧MCP没有重载，不能从新源码推断本会话已发现或采用。

需要保留进程/注册/密钥/session时显式spawn=False+已核PID；新实现要求已有本轮核完整UDID/监听归属的loopback relay，子进程再次枚举完整UDID相等，不自动建relay、重连、spawn兜底或kill目标。run窗口含启动受TTL约束；start显式TTL，stop仅本次owned host worker；控制动作不连接设备。force-stop确认host reap/pipe结束也不保证远端撤销或spawn挂起状态恢复。

send(meta,binaryData)现在由worker receiver记录：默认只长度/hash，显式项目内新capture_dir才写文件并核读回长度/hash；None和空binary分开。typed消息不是旧default=str结果。硬取消期间可能留未提交索引的孤立/部分文件，只有已返回record路径+长度/hash能验收；不扫描目录补成完整抓包。失败/超限/late丢弃、未读页及unreaped quarantine明确保留，不把协议错误、非零退出或空消息包装成业务成功。

MCP 调用成功只说明该操作边界内成功。SDK 事件产生、入队、上传触发、实际发送、批次与条目 ACK、回执本地落库、账号关联和业务消费分别留证；没有 token 返回也不能排除服务端状态依赖，缺少服务端证据时保留未知。热会话、正常进程冷启动、自然刷新和新身份分别验收。

恢复只处理当前证据证实且当前范围允许的缺口，遵循 Skill 的完整 UDID、监听归属和本轮进程条件；空结果/超时不自动变成设备故障或风险拒绝。离线 checker、mock 单测和 stdio 工具发现不证明真实设备、SDK、服务器或客户端自动选择此 Skill。
