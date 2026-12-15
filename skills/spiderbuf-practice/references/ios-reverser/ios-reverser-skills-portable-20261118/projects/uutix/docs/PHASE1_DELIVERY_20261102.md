# UUTIX 第一阶段交付：四头离线核心修复与验收

日期：2026-11-02（Asia/Shanghai）。版本锚点：com.maoyan.uutix 1.6.6 / build164。

## 结论

**第一阶段已完成：修复已知代码与验收门禁缺陷，明确完整输入和历史样例边界，形成包含依赖与真实历史向量的离线ZIP，并通过源码回归、同机隔离目录和ZIP实际解包验收。**

这只完成G1–G4离线转换核心的工程交付，不代表完整新设备画像、当前注册/业务e2e、全部mtgsig/VM纯算完成。本轮没有连接、启动、重启或修改真机，没有发送真实业务请求，也未新增真机oracle样本。

## 1. 实际交付

- [离线ZIP](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/deliveries/uutix-fourcore-offline-20261102_180928.zip)
- [ZIP SHA-256](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/deliveries/uutix-fourcore-offline-20261102_180928.zip.sha256)
- [包内README](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/deliveries/uutix-fourcore-offline-20261102_180928/README.md)
- [完整输入契约](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/deliveries/uutix-fourcore-offline-20261102_180928/INPUT_CONTRACT.md)
- [逐字段契约](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/deliveries/uutix-fourcore-offline-20261102_180928/FIELD_CONTRACT.md)
- [边界与未逆清单](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/deliveries/uutix-fourcore-offline-20261102_180928/BOUNDARIES.md)

ZIP：1,534,562 bytes，313个文件；CRC及每个解包成员与封版目录逐字节核验通过。
SHA-256：`eeddc594298162e07547c6bb6cd0a7e7ffe4ba37d539bc5a08dd993418a8d0de`。
包清单SHA-256：`61981901a3a3f32076695c999df3bae31db34b4dd968f551f0de0746cf75f205`，与最终隔离验收使用的包一致。

包包含白名单离线实现、结构资源、历史向量及来源、样例请求、unittest、PyCryptodome3.23.0及许可。不包含Python解释器；不包含发送器、Frida、IPA/Mach-O、Keychain、登录凭证、完整capture或VM采样脚本。受控历史标识只供离线回归，不应在线重放。

## 2. 已修复内容

| 问题 | 实际修复 |
|---|---|
| I16非空数组被清空 | 结构化list递归保真/深复制；不能可靠解析的非空NSArray描述文本明确拒绝，要求JSON |
| XID同长度误判 | verify_pair改为完整密文比较；同长度篡改不再通过 |
| 时间隐式读取/回绕 | 严格入口要求显式0..4294967295整数，允许0、拒bool/负数/超范围；不取当前时间 |
| identity自检失败仍0 | 失败返回非零；保留纯内存坏样例负对照 |
| 注册/业务失败仍0 | mock覆盖HTTP失败、错误code/缺ID/timeout等；失败非零并停止后续注册 |
| 显式参数被忽略 | e2e的IDFV/a8等显式覆盖与来源记录一致；补冲突/一致性检查 |
| 隐式历史画像回落 | 严格入口要求显式profile/完整字段；历史演示必须--demo-sample，禁止演示混用/联网 |
| 输出覆盖原件 | 新CLI只创建不存在的输出；编排器拒绝已存在输出目录 |
| 0/0缺组假绿 | legacy verify强制四组各自非空且全部通过；不能靠剩余组凑TOTAL |
| API结果与输入别名 | I45输出使用独立canonical深副本，调用方后续修改不使fields与密文自相矛盾 |
| 离线guard盲区 | 覆盖socket审计事件（含DNS）、进程启动和设备SDK导入；在核心/Crypto导入前安装 |
| 外部测试材料冒充封版 | packaged模式只允许包内已登记fixtures/tests；完整性检查先于实现/资源加载 |

原有低层legacy helpers为了历史兼容仍保留，生产使用严格API/CLI，不应绕开契约直接调用宽松入口。

## 3. 输入与样例边界

### G1
必填IDFV、localId、sessionId、requestId和完整15字段profile；其余固定缺省/派生项逐条写入契约。UUID、50hex、头注入、字段缺失/多余、内嵌JSON均明确校验。完整头顺序/大小写、UTF-8、斜杠转义和真实字节Content-Length保留。

### G2
明确输入a8与时间；a8不是注册localId。仅实现已知a8/时间→XID，不宣称a8上游生成、刷新/绑定或服务端消费全部落定。

### G3
完整71字段字符串字典，按该版本观测到的固定键序规范化；输入dict的插入顺序不影响严格输出。缺键、多键、非法类型不回落到样例。

### G4
完整45键corpse或完整I字典二选一。类型、数值、数组、有限JSON与结构映射明确验证；非空gyro工程保真不等于新增真实gyro oracle。

统一JSON请求可显式标注historical_replay或synthetic_local_test；未声明时标caller_supplied_origin_unverified。该标签只是调用方声明，不认证设备真实性。严格计算无默认历史文件读取、时钟、随机源、设备或网络依赖。

## 4. 实际测试结果

| 检查 | 真实结果 | 证据含义 |
|---|---|---|
| 源项目unittest | **101/101，0失败/错误/跳过** | 本地行为、门禁负向、HTTP全mock；不是101组真机向量 |
| 历史selfcheck | **15项/82断言通过** | 旧样本与旧响应复算，不是当前联网 |
| legacy client verify | **15/15** | 含新增缺组失败门禁；旧正向仍兼容 |
| identity selftest | **27/27** | 原样例＋本地行为；不升级oracle数量 |
| MApi历史selftest | **7个正样本＋3负对照通过** | 仍限已观测游客GET/空Token范围，非四头包扩大能力 |
| 主scripts AST | **46文件通过** | 语法检查 |
| 封版包历史字节向量 | **11/11：G1=3，G2=6，G3=1，G4=1** | expected取原始历史字节，不由新encoder生成 |
| 封版包本地行为 | **55/55，0失败/错误/跳过** | 上述101项中的便携核心子集，不应相加当独立实验 |
| CLI/故障/完整性矩阵 | **15/15** | 5个正向场景＋10个预期失败场景，失败应非零 |
| ZIP实际解包再运行 | **历史11/11＋本地55/55** | 从交付ZIP解出后重新运行，不只是目录拷贝 |
| 原始样本保护 | **23,177文件、359,868,122 bytes全部hash不变** | 覆盖整个IPA与capture目录 |

隔离验收使用本机base CPython3.13.5，`-B -I -S`，空工作目录，不加载site-packages/项目.venv。Crypto实际来自包内vendor。额外审计hook拒绝读取原F盘仓库；验收过程中原仓库读取尝试为0。不是第二台机器或OS级网络防火墙验证。

Python离线guard的7条记录均是刻意的负控：socket、进程启动、设备SDK导入及4种DNS审计事件被拒绝；未执行真实DNS查询或业务请求。

最终矩阵包括：四组CLI成功、封版验收成功；缺输入、send选项、重复JSON键、非法时间、已存在输出、外部fixtures、外部tests、篡改fixture、缺资源和未登记代码均按预期失败。

首轮矩阵曾有14/15：缺资源已非零退出，但导入期异常只在stderr，未形成结构化验收记录。已将实现加载移至完整性验证之后；保留首轮记录，不把它包装成首次全绿。最终sealed矩阵及ZIP解包验收均重新通过。

## 5. 可直接复跑

在已安装兼容Python的当前Windows x64环境：

```powershell
python -B -I -S "F:\ProBlemObjectSet\ios_reverser_opus\projects\uutix\deliveries\uutix-fourcore-offline-20261102_180928\acceptance.py"
python -B -I -S "F:\ProBlemObjectSet\ios_reverser_opus\projects\uutix\deliveries\uutix-fourcore-offline-20261102_180928\uutix_offline.py" --input "F:\ProBlemObjectSet\ios_reverser_opus\projects\uutix\deliveries\uutix-fourcore-offline-20261102_180928\examples\g1-register-1.request.json"
```

第二条只输出历史输入对应的JSON结果，不发请求。若指定--output/--json-output必须使用不存在的新文件，重复运行不能覆盖旧证据。Python解释器为前置条件；包未承诺所有Python版本、OS或CPU通用。

## 6. 保留与回滚

本轮修改14个既有源码/入口文件；新增严格API、资源和测试。每个原件修改前已备份，代码写回使用同目录临时文件＋原子替换。未改根MCP、Skills、Rules、全局/项目记忆；未继续VM采样，也未清理其他项目/会话。

- [源码差异](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase1_20261102_180928/CHANGES.patch)
- [回滚清单](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase1_20261102_180928/rollback_manifest.json)
- [回滚工具](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase1_20261102_180928/rollback.py)

回滚工具默认dry-run，已核14文件与原备份hash均一致。只有显式--apply才恢复修改过的原件；当前文件若有后续修改会拒绝覆盖。新增包/样例/测试/报告不自动删除。逐文件回滚不是跨文件事务；本轮没有执行实际回滚。

原始样本保护只证明文件未变；本轮没有为了“验证保态”而连接真机，因此没有新增关于当前进程状态的运行期宣称。

## 7. 剩余缺口

1. **样本覆盖**：便携包G3/G4各有1个历史实例，未新增3组任意输入真机oracle；本地合成变化测试不补足该证据门。
2. **上游与身份**：71/45字段完整真实性、生命周期和跨字段/账号/服务端绑定未全部解析；不是完整独立新设备生成器。
3. **业务判官**：未做当前新注册、SDK上传后消费或指定业务e2e；历史签发/200不能替代。
4. **研究支线**：a2完整byte-exact、a5产生式、a9 key派生、latte两key关系、VM内层、非空siua/Medusa、登录态与POST/body签名均未因本阶段而结案。
5. **可移植性**：只做当前Windows x64/Python3.13.5的同机隔离与ZIP解包验证；未做第二台机器、其他Python或其他系统。
6. **防护范围**：Python审计guard不是针对恶意native代码的安全沙箱或OS级断网证明。

下一阶段应另选确实消费相关身份/签名的业务判官，再按必要依赖补证；不从四头通过外推全主线完成，也不默认换机/清状态/继续盲采VM。

## 8. 原始测试证据

- [最终源码测试](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase1_20261102_180928/project_validation_sealed.json)
- [便携包验收明细](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase1_20261102_180928/portable_acceptance_sealed.json)
- [15场景隔离矩阵](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase1_20261102_180928/sealed_isolation_matrix.json)
- [ZIP解包实际运行](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase1_20261102_180928/zip_execution.json)
- [原始样本保护后验](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase1_20261102_180928/protected_samples_after.json)
- [归档逐成员核验](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase1_20261102_180928/archive_validation.json)

当前:UUTIX四头第一阶段 / 离线修复与自包含验收包已完成，原始样本不变、真机零操作 / 下一阶段另定身份消费判官，不把未逆项当已完成
