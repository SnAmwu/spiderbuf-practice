# UUTIX 第二阶段：身份消费证据准入与判官筛选

日期：2026-11-02（Asia/Shanghai）；目标版本1.6.6/164。
本轮只使用已有文件，不登录、不发码、不注册、不发真实网络请求、不连接或改动真机、不继续采VM。

## 一、这轮实际完成了什么

**已完成第二阶段的离线证据准入、客户端携带链审查和判官筛选子任务；“服务器识别/必要消费身份”的主命题仍为INCONCLUSIVE，未完成业务验收。**

本轮新增只读工具、明确生产者格式及响应关联限制、补自动化负控；没有用公开接口200、字段出现或签名算对冒充身份消费。

| 材料 | 实际审查结果 |
|---|---|
| 已有派生flows_full | 4份/356条flow，目标GET24条、7个path、8种请求形态；对应同一主UUID标签 |
| 原events/blob扩展审查 | 336份events文件、131,023行；29份含SSL材料，按h2 SSL组+sid有限重组得到40条目标GET，分布在5个capture、仍是7个path |
| 完整MApi头本地复算 | 5组完整Key/Date/Token/Authorization及GET空body输入，**5/5逐字节命中**；没有新oracle或服务端强制校验证据 |
| 旧业务直发 | 3份记录：hotsTab/hotsByRegion/版本查询；没有缺UUID或随机UUID的受控对照 |
| 合并判官审查 | 43条记录=40条重组观察+3份旧直发；**合格身份消费判官0个**，不是43次独立实验 |
| 全项目测试 | **144/144，0失败/错误/跳过**，其中本轮新增43项；均为离线/合成/HTTP mock行为测试 |
| 严格身份门禁 | **按预期退出3**，结果INCONCLUSIVE；分析脚本正常退出0不代表业务PASS |
| 状态保护 | 原IPA/capture共23,177文件hash全部不变；第一阶段ZIP、payload及14个既有源码均保持封版hash；真机/真实请求操作0 |

24条派生flow是扩展审查40条中的重叠材料，不能再相加。40条h2记录均看到了本解析器所记的请求/响应end标记，目标记录没有chunk截断标记；但SSL指针epoch、捕获覆盖与隐藏通道仍未独立证明。HTTP/1不做顺序猜配。复用旧HPACK解码器的限制明确写在产物中，不声称已重建全网络。

## 二、新增的关键结论

### 1. history不是已证个人浏览历史

该path的实际data项包含projectId/name/venueName/timeRange等演出目录字段，不能仅凭名字把它当“用户历史”。

判官代码已避免路径即语义：必须看到目录schema才写“演出目录”；若同path返回userId/uuid等结构，则只标身份相关键候选，既不叫公开目录，也不直接叫身份消费。

### 2. 一份旧记录的endpoint元数据错标

旧raw_noauth目录的meta写hotsTab，原请求line实际为：

`GET /api/oversea/appVersion/queryMustUpdateVersion`

本轮以实际请求为准，保留冲突，不让目录名/meta覆盖线索。该旧实验支持的是版本信息可读，不是缺Authorization后hotsTab的验收。

### 3. “response.bin”并非统一的原始HTTP wire

- 注册记录保存的是status、额外CRLF、重构headers和body；12份可恢复响应与对应meta全文一致，但不因此变成原始完整传输字节。另有1份注册目录无response。
- 业务记录只有status加entity，完整响应headers未保存；其中entity需按生产者格式识别gzip。
- batch只有3条执行日志/身份JSON，没有逐条原始请求响应，不能记作3个独立raw e2e。

所以请求响应语义、生产者格式、原始wire、解析器关联分别登记，不继续混叫“原始抓包证据”。

### 4. 客户端携带不等于服务端消费

既有静态摘录支持：
- SAKEnvironment.commonParameter读取UUID后写utm_content；
- innerUUID被写入query uuid；
- generateUUID有UUIDObtainBlock/Onimaru等来源分支。

这些是客户端组装链定位，不是本轮运行期执行或服务端识别/必要性证明。对象关联、存储刷新及下游消费未补齐。

旧直接请求的uuid header/query/utm_content共享同一签发ID标签；App捕获使用另一个历史标签。两个UUID字符串标签不等于两台设备，更不是受控身份维度实验。三条不同trace字符串也不能算三种新身份。

### 5. 公开内容/版本响应不能充当身份判官

当前7个路径属于已观察的广告、演出目录、区域列表和版本查询候选。可明确分类的schema有16条演出目录、6条区域tabs、6条版本信息；其余15条不凭路径自动认证语义。

版本接口适合本地签名对拍，hotsTab适合公共结构对照。它们都没有当前证据证明“返回内容来自这个UUID已登记的特定状态”。非空Token样本仍为0。

**这不证明服务器不使用UUID或签名，只证明当前材料不足以判定。**

## 三、判官准入与下一最小实验

| 命题 | 当前证据 | 必须补的区别性证据 |
|---|---|---|
| 请求携带某ID | 已见header/query及客户端组装 | 明确该字段生产者/生命周期，不能合并别名当更多身份 |
| 服务器识别该身份 | 未证 | 具体只读目标的身份相关语义、独立expected、可靠关联的原版请求响应 |
| ID对该业务必需 | 未证 | 控制其他上下文与合法签名依赖的允许对照；公开内容相同不外推隐藏状态 |
| 签名被强制验证 | 未证 | 同端点/有效材料/完整输入及明确拒绝对照；局部公式对拍不替代 |
| 完整独立新身份业务 | 未证 | 新材料一致性、登记/回执/存储/业务消费链各自通过 |

已经保存条件矩阵，包括保持项、变动项、签名/摘要合法联动、alias与缓存/时序混杂、正反预期、不可判定、预算和停止条件。没有选择具体身份语义与独立expected时，不自动推进在线实验。

下一步最小缺口是**一个确实返回身份相关状态的只读页面/接口，或其已有原版请求响应样本**；也可以是游客身份的真实个人化状态，不必预设一定登录。本轮已向用户留一个可选目标问题，默认仍限游客材料，不登录/发码/下单。

若没有这类材料，正确动作是继续定位相关只读消费者或补齐范围，而不是给公开列表接口反复换UUID、重装设备或盲采VM。任何新线上实验仍需核当前范围、完整材料与已有尝试；同字节最多3次是上限，不是必须发满次数。

## 四、新工具及测试

- [派生flow清单器](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/scripts/uutix_flow_inventory.py)：只读既有flows_full，按来源hash/JSON pointer留证；派生请求hash不是wire hash。
- [原TLS材料审查器](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/scripts/uutix_transport_review.py)：只读events/blob、有限h2重组，明示HPACK/epoch/截断限制，h1不猜配。
- [身份证据判官审查器](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/scripts/uutix_identity_judge.py)：v1是离线分级器，不是已通过的在线业务判官；不信上游PASS声明，不自动给执行授权。

审查器使用--require-identity-proof时，INCONCLUSIVE返回3；输入/输出错误返回2。默认0只表示离线分析完成。所有输出拒绝覆盖已有文件。

新增测试覆盖：h2响应乱序仍按sid关联、多preface拒合并、h1不配对、blob越界/长度错误、缺hpack失败、输出脱敏、MApi完整显式输入、目录schema不能靠path猜、HTTP200/携带ID不升格、trace摘要不当独立身份、严格门禁及输出防覆盖。

二次复核发现并修正：
1. code/success异常类型不能原值落报告，改为只保受限整数/bool，其余类型+摘要。
2. 响应语义不能只由路径名推断，需核实际schema。
3. 重复/非有限JSON、未审查gzip尾部等明确拒绝或保留限制。

这些是工程/表示改进，不作为新增真机实验或成功业务样本。工具依赖当前项目Python环境及本机已装hpack4.2.0，未将其塞入或重写第一阶段冻结ZIP。

## 五、证据与复跑入口

- [判官严格门禁结果](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase2_20261102_190455/identity_judge_strict_gate.json)
- [原TLS扩展审查](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase2_20261102_190455/transport_review_final.json)
- [旧业务/注册/批量生产者审计](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase2_20261102_190455/evidence_audit/REPORT.md)
- [判官DoD与条件矩阵](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase2_20261102_190455/judge_design/READONLY_JUDGE_DESIGN.md)
- [144项离线测试](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase2_20261102_190455/project_tests_sealed.json)
- [原样本及冻结交付保护](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/phase2_20261102_190455/PRESERVATION.json)

当前:UUTIX身份消费第二阶段 / 离线证据扩展与门禁完成，业务识别/必要消费仍INCONCLUSIVE / 明确身份相关只读目标及独立预期后做最小验证，不盲采VM
