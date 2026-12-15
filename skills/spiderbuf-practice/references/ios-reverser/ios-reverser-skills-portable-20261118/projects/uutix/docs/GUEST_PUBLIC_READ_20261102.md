# UUTIX 游客链路：实际读取、离线复核与独立交付

日期：2026-11-02，Asia/Shanghai。范围：继续游客公开只读链路；不登录、发码、注册、下单或支付，不连接或改动真机，不继续采VM。

## 一、实际结果

**游客公开内容两步闭环在本次主机上下文通过；不是完整新身份业务或全部签名还原完成。**

实际发送时间为20:18:20–20:18:21。固定同一host，每步独立TLS连接和一次GET；两次预算已用完并停止，没有翻页、重试、地址failover、redirect或身份签名补发。

| 步骤 | 实际接口 | 结果 | 保存HTTP wire / entity |
| --- | --- | --- | --- |
| tabs | /api/oversea/project/list/hotsTab | HTTP200，整数code200、success=true；showRegionTab=true；1/2/4启用，按预承诺选择最小值1 | 752 / 161字节 |
| catalog | /api/oversea/project/list/hotsByRegion，regionType=1，pageNo=1，pageSize=18 | HTTP200，code200、success=true；18项全部满足对象/正整数projectId/非空name；18个不同projectId | 14,796 / 14,202字节 |

两响应是application/json、单一Content-Length，entity与decoded字节相同；完整响应已由手工CRLF/长度检查和独立内存HTTPResponse解析交叉复核。TLSv1.3；冻结代码开启证书链和hostname验证，已有事件和receipt记录验证过程；离线复核不等于第二次TLS握手或外部认证。

两次请求只携带封闭的5个header和公开格式query。**没有发送UUID、utm_content、trace、Key、Date、Token、Authorization、mtgsig、XID或Cookie，不创建/复用Cookie jar，不复用连接。** app_version等是沿用历史1.6.6格式常量，不是本轮核验真机安装版本的结果；User-Agent明确标识本工具，不冒充原版App。

这证明的是：本次主机/TLS/网络/CDN上下文下，不带这些显式应用层身份、签名和会话材料也取得了指定公开内容。IP、TLS特征、CDN缓存和潜在服务器状态没有隔离。不能外推“服务器不识别身份”“签名永不校验”“所有接口通用”“目录已取全”。

## 二、发送前修复与门禁

本轮新增游客工具，不修改已封版的第一阶段四头包。执行前检查发现并修复了以下问题；均先留备份、通过负控后才创建网络lease：

1. worker直接重复调用可能在发现输出存在前已发请求：改成每stage联网前O_EXCL消费标记，失败/未知也消耗槽位；主run另有一次性lease。
2. 标准HTTP解析器对不完整chunked trailer过宽容：增加实际wire严格复解析，拒缺终止CRLF、歧义/重复Content-Length、TE+CL和错误分帧。
3. tabs的show=false、非规范region以及混入坏catalog项可能被误判：对齐预承诺，show必须true、key必须规范正数字符串、catalog全项符合。空目录有效但不算取得内容。
4. 默认connect helper可能轮询多个DNS地址：改为只选首个TCP地址、只connect一次，失败立即停。
5. Content-Type/challenge、JSON重复key和非有限数值门：明确拒绝未知表示、依赖挑战及1e400等非有限float；不扫描演出名称造成关键词误伤。

请求/响应上限：15秒owned-worker硬限制；累计header/chunk/trailer行64KiB；entity和解压后各1MiB；实际保存wire最多1MiB+64KiB。大小、传输、schema或首步业务门失败均不自动重试或回退。sender对region额外保守限制不超过6位，超出即停。

预承诺SHA256：53e75b629d31dc82b5275a1fddccf4e747569e3e7ce6088a3274bd7c340192dc。
发送器冻结SHA256：1a21f2b47866e43aa0b30709883f19f2f3bee46a8e33fe0516b0b49195a869b9。
合同冻结SHA256：bb0d8b3ebb7e6da6598788c5d7c10881e7dc45f31cc6b95815ad40543450e59d。

## 三、实际验收

| 验收 | 实际结果 | 证据层级 |
| --- | --- | --- |
| 发请求前全项目测试 | 194/194，0失败/错误/跳过 | 离线合成/mocked，不是服务端实验 |
| 新增证据核验器后全项目 | **220/220，0失败/错误/跳过** | 144既有+23合同+27发送器+26核验器，非相加成新实验次数 |
| 两次当前真实GET | **2/2通过预承诺的公开内容判官** | 本次限定区域/页的真实读取 |
| 独立原wire复解析 | 两份wire、entity、JSON、请求闭集和region绑定均一致 | 同两次证据的独立离线审查，不是第二组业务实验 |
| 可复跑verify_run | 原run重算通过；从新解压包、无关cwd复核也退出0 | 已有记录一致性，不是在线可用性重测 |
| 自包含游客包 | **76/76测试 + 2份真实公开entity离线回放通过** | 无网络/设备；不依赖旧capture或仓库外样本 |
| ZIP实际解压、无关cwd冷启动 | **76/76及fixture回放再次通过，16个payload hash一致** | 可移交工程基线，不是换机器在线业务验收 |
| 原始材料保护 | 23,177文件、359,868,122字节hash不变；原四头ZIP/payload及14个既有源码保持封版hash | 主机文件保护；本轮设备动作0，不宣称独立观测整机未变化 |

## 四、字段谱系与样例边界

| 字段/材料 | 实际来源 | 当前验证 | 未证边界 |
| --- | --- | --- | --- |
| host/method/path及5个header | 本轮预承诺固定公共请求格式；User-Agent是工具标识 | actual request.bin逐字节闭集核验 | 不等于原版App全量传输特征 |
| app_version/appnm/ci/language/plat/version_name | 既有样本中的公开格式常量 | 固定这些值的两GET通过 | 当前原生版本、任意格式值/其他版本未测 |
| expectSize/pageNo/pageSize | 预承诺固定18/1/18 | actual query与wire绑定 | 未自动翻页，不能称目录全量 |
| regionType | 新tabs响应/data/regionTab的exact-true规范数字key，最小值1 | tabs先完成，再保留1到第二次query；原wire复核一致 | 是服务器本次返回值，不是身份算法还原值 |
| code/success/目录字段 | 本次响应entity | 严格JSON解析、全18项判官；导出保留原字段及/data/i指针 | 公开内容schema不是身份消费判官 |
| UUID/Token/Authorization/mtgsig/XID等 | 本轮明确不生成、不发送 | 请求字节确无这些字段 | 不推断其他端点/上下文是否需要，不替代各字段未逆项 |

第一阶段11组历史向量和原真机状态继续保留，不能把这两份公开返回算作新的任意输入签名oracle。entity fixture是真实响应实体副本，不是纯算生成物、完整HTTP wire或新的业务实验。

## 五、交付与复跑入口

- [独立游客离线ZIP](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/deliveries/uutix-guest-offline-20261102_200226.zip)：17个文件、45,264字节。
- ZIP SHA256：c9514b6c2fe520ddc45671e8824fe29db0ffcdb81e23f2b4f704da046c4d6939。
- [包README](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/deliveries/uutix-guest-offline-20261102_200226/README.md)及[离线验收入口](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/deliveries/uutix-guest-offline-20261102_200226/verify_offline.py)。仅标准库；默认离线，不自动复做真实GET。
- [本轮run](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/guest_20261102_200226/RESULT.json)、[发送前冻结](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/guest_20261102_200226/APPROVED-SOURCES.json)、[两次预算账](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/guest_20261102_200226/ATTEMPTS.jsonl)。
- [独立原wire审查](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/guest_20261102_200226/live_evidence_review/review.json)、[可重复离线核验结果](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/guest_20261102_200226/verifier_result.json)。
- [220项测试](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/guest_20261102_200226/offline_tests_final.json)、[包验收](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/guest_20261102_200226/package_verification/RESULT.json)、[冷启动验收](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/guest_20261102_200226/cold_start/verification/RESULT.json)。
- [公开18条目录原值导出](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/guest_20261102_200226/catalog_export.json)：每条JSON pointer、源entity hash；仅region1第一页。
- [原始材料保护](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/guest_20261102_200226/PRESERVATION.json)。

完整run的只读复核命令：

```powershell
F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe -B F:\ProBlemObjectSet\ios_reverser_opus\projects\uutix\scripts\uutix_guest_verify.py --run-dir F:\ProBlemObjectSet\ios_reverser_opus\projects\uutix\artifacts\guest_20261102_200226
```

不带--output只打印，不改输入；指定输出必须是新文件。只支持这类完整两步证据，partial记录不合格不等于服务端失败。CLI退出0仅表示已有记录离线一致，identity/signature结论仍INCONCLUSIVE。

## 六、剩余缺口及继续主线

1. **游客公开读取已交付到限定目录页**。不继续对同一公开列表换UUID/重发凑次数；若后续确需分页，先定义分页终止判官和新的限额，不把这次18条外推全量。
2. **身份消费仍未证**：现有公开响应没有独立的身份相关expected。下一区别性任务是从已有App材料定位一个真正只读的游客身份消费者及其原版请求响应；若找不到这类语义，保持未知，不触发登录/注册/改设备状态制造样本。
3. **签名强制性仍未证**：本次缺签名的公开目录通过，不等于其他端点不验证。不得替代第一阶段四头字段谱系、动态输入和新oracle缺口。
4. **VM/mtgsig等未逆项保持独立列明**，本次未新增任意输入真机对拍、不采VM，不以HTTP200宣布纯算完成。
5. **长期/跨会话/跨机器在线稳定性未测**。冷解压只证明离线工程可复现；未安排后台定时重放或24–48小时请求。

当前:UUTIX游客公开只读链路 / 两次真实读取与独立离线包验收完成，身份消费及签名强制性仍未证 / 接既有材料中的只读身份消费者，继续保留原样本与真机状态
