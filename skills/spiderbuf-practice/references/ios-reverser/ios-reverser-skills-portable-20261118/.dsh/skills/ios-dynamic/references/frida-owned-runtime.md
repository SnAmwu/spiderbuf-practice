# 受控 Hook、二进制接收与取消

源码真源：`mcp/ios-device-mcp/server.py` 的 `ios_frida`、固定worker `frida_worker.py` 及 `tools/ios_{frida_runtime,hook_lifecycle,native_worker,binary_receiver}.py`。本轮已用独立新MCP验证初始化/工具发现及有限真机控制夹具，见[验收记录](../../../../artifacts/mcp_livecheck_20261025_134609/REPORT.md)；现有会话MCP未重载，不能据此声称当前IDE已刷新或自动选用。

## 按当前范围选择动作

原 `target/js/spawn=True/wait=0.8` 参数前缀保留，追加 `action/handle/ttl/capture_dir/after/limit`；仍16个公开工具。**行为变化**：run也走独立owned worker，不再在MCP主进程attach；不自动新建relay、不重连、不恢复服务、不kill任何目标App。调用前须已有本轮核完整UDID及监听归属的loopback relay→设备27045，子进程再枚举完整UDID相等；监听owner自动认证仍未实现。

| action | 作用与证据边界 |
|---|---|
| run（默认） | 等ready后观察wait，再收尾；TTL含启动，窗口未完成为明确失败，不能用旧wait当整个调用上限。返回handle仍需读取/ACK释放 |
| start | 显式请求持续Hook，返回opaque handle；starting不等于ready。1–300秒TTL包含启动；到期自动stop，不靠后续poll才能清理 |
| poll | 非消费分页，after为上次next_cursor，limit 1–100；空页、has_more、丢弃/错误/输出预算均保留，不能只取第一页就称完整 |
| status | 只查本MCP实例的已知handle，不连接设备 |
| stop | 只收尾该handle的owned host worker；重复stop允许重新核未收尾项，禁止按PID或目标名扩大终止 |
| forget | 仅closed、reader结束、业务事件冻结且已ACK**精确最终cursor**才释放记录；不删除任何capture文件 |

控制动作 `target="",js=""`，不携带新脚本/capture_dir。handle是本实例bearer capability，不是跨用户鉴权；客户端丢失handle也受TTL约束。最多4个未确认收尾session/16条保留记录，满额明确拒绝，不暗中淘汰未读结果。未知或其它实例handle不能控制已有会话。

以下只示意**当前已允许attach的任务**，不能在纯本地维护中执行：

```python
ios_frida(target="<已核PID数字字符串>", js="<已审原生脚本>", spawn=False,
          action="start", ttl=30, capture_dir="projects/<target>/capture/<不存在的新目录>")
ios_frida(target="", js="", action="poll", handle="<本次handle>", after=0, limit=20)
ios_frida(target="", js="", action="stop", handle="<本次handle>")
# 再poll到最终cursor且确认closed，再forget；不要把示例handle当真实句柄。
```

## binary不是字符串，也不是收到meta就已落盘

- 默认第二参数只记录present/length/SHA256，**不落盘、不回传原字节**；None与空b''分开。需要字节证据时显式capture_dir，必须是项目内不存在的新目录，父目录已存在；首binary才创建。拒URL/UNC/ADS、symlink/reparse和已有目录，不信任payload里的路径。
- blob文件独占创建，写入后flush/fsync并读回长度/hash核验才报persisted。失败或预算拒绝不能报告已保存；强杀写入时可能留无已提交记录的孤立/部分文件，**只按已返回记录的path+长度+hash验收**，不能扫描目录把孤立文件算完整。
- message为全tagged树（dict也tagged，防标签碰撞），metadata中的bytes显式base64/type/length；不再用default=str或UTF8 replacement。旧messages形状仍有兼容键，但内容schema已变，旧消费者须按typed record迁移。
- 有界消息、每blob/总binary、深度/节点/metadata/存储/页面预算；单记录按最终ASCII JSON表示最多60KiB，**在落盘前**检查，防控制字符转义膨胀后丢索引。worker事件页最多64KiB，MCP响应128KiB；超限明确错误/has_more，不静默截断为成功。
- close后拒绝迟到写入，保留late/drop计数。非原子文件系统/路径竞争不是安全快照保证。文件只保存在本地受控目录，不自动上传。

## 收尾与“强取消”的确切含义

1. 协作层：private stdin stop，worker使用Cancellable上下文请求取消，冻结receiver并尝试本次script.unload/session.detach；重复stop或清理中的detached回调不再cancel fresh cleanup token。console日志经handler变成受控消息，不打印到协议stdout。
2. 隔离层：超过grace，仅对保存的本次Popen对象terminate→kill→wait，确认reaped；没有进程名扫描、taskkill树杀、relay清理或MCP重启。stdout/stderr用私有pipe，字节/队列有硬界；stderr只计数/hash，不把可能含凭证的原文回传。
3. reaped只证明host子进程已回收，不证明目标Hook撤销、挂起spawn恢复或服务端副作用消除。强杀时cleanup_event可以不存在；存在也仅API返回证据，remote_cleanup_verified仍false。失败spawn不kill App，可能仍挂起，明确报告/保留未知，不自动恢复。
4. 进程退出但reader未结束为draining；未reap/未冻结为quarantined并占容量，不能称closed。freeze后拒业务迟到消息，仅单独保存有界cleanup控制帧，不改变业务cursor。协议错误/自然非零退出必须ok:false；确认收尾与任务成功是两件事。

此边界只覆盖新的ios_frida owned-worker路径。`connect.py`旧thread watchdog、其它MCP设备/SSH调用不因此变成强可取消；没有将任意Python线程强杀伪装为能力。离线阶段只做fixture/stub与本机原生Sleep验证；后续已增加真实MCP加载及iPhone X有限sleep夹具，修后取得unload/detach API成功返回。**这不代表任意App/ABI兼容、所有远端副作用撤销或当前IDE缓存已更新**，细分证据与未知以验收记录为准。
