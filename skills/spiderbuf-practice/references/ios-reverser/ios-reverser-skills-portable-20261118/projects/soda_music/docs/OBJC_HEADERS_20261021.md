# 三头写入 ObjC request headers 的上游 setter（task-95）

> 材料：main binary ObjC 方法表、selref 引用扫描、0x109671708 header 路径。
> 产出：`devirt/sign_core/objc_headers/oh_scan.json`；脚本 `scripts/vm_oh_scan.py`。纯离线。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **task request 的类 = TTHttpRequestChromium（appnet 0x109668xxx）**：其方法表实现 `setAllHTTPHeaderFields:`（IMP **0x109668d24**）、`setValue:forHTTPHeaderField:`（IMP **0x109668fd0**）、`addValue:forHTTPHeaderField:`（IMP **0x1096690a0**）；另有 `TTHttpRequest`（0x109667de0）的 `setAllHTTPHeaderFields:` |
| 2 | **IMP 全部经 objc_msgSend 动态调用（BL callers=0）** → 静态无法用 BL 找调用者；改用 **selref 引用扫描**，在 App 网络层筛出 **31 个 setter 调用点**（函数 0x10964e544…0x1096a5e50） |
| 3 | **关键上游候选（在 B1 invoke 调用栈中的函数）**：**0x1096736f4**（栈 +0x9673a90）在 0x109673b10 处、**0x109688f3c**（栈 +0x9689978）在 0x109689374 处调用 setter 相关 objective-C 方法；属 request 组装/header 注入路径 → 三头写入上游最强候选 |
| 4 | **App filter 引擎已证实会写 headers**：0x10964e544 = `+[QueryFilterEngine handleQueryBodyEncryptIfNeed:queryMap:withFilterResult:]`（QueryFilterEngine.m），内部对 `x-tt-cipher-version` 等调用 setValue:forHTTPHeaderField: → **App 网络层 filter 引擎直接经 setter 写 header**；三头很可能由同类 filter（B1/security filter）写入 |
| 5 | `x-bd-content-encoding` 特殊分支：0x109671d90 处 `caseInsensitiveCompare:"x-bd-content-encoding"`，匹配则 **跳过**（cbz → 0x109671e34），即**不复制进 C++ map**；且该名**不在 0x10d30c508 的 36 头名表** → TTNet 对该头特殊处理（自行生成/过滤） |
| 6 | probe31 的 NSMutableURLRequest setValue IMP=0x1b4f50b4c totalSet=0 → 三头不是用**该类的该 IMP**写入；本任务证明 task 用的是 **TTHttpRequestChromium 的 setter（0x109668fd0/0x109668d24/0x1096690a0）**，应 hook 这些 IMP |
| 7 | 最可靠的动态方案：**hook TTHttpRequestChromium 的 `allHTTPHeaderFields` getter**（在 0x109671ce4 返回的 dict 里直接看三头）或 hook 三个 setter IMP 抓 (name,value) |

## 1. 实现类清单（selref/方法表枚举）

| selector | 实现类（节选） |
|---|---|
| setValue:forHTTPHeaderField: | IESLiveHTTPClientWrapper(0x104d85624)、**TTHttpRequestChromium(0x109668fd0)**、AFHTTPRequestSerializer(0x109a85b18)、BDTGHttpRequest(0x109f051f0) |
| addValue:forHTTPHeaderField: | **TTHttpRequestChromium(0x1096690a0)** |
| setAllHTTPHeaderFields: | IESForestRequest(0x100373f54)、IESForestRequestParameters、PIANetworkRequestParam、BDP*、**TTHttpRequest(0x109667de0)**、**TTHttpRequestChromium(0x109668d24)**、TTReqAuditParams(0x1096af228) |
| setHeaderField: | BDTTNetPreloadOperation、BDWebViewPreloadOperation、BytedCertNetInfo、BDTemplateDetailRequestBuilder、IESIMSaaSNetworkRequest、**PreRequestFilterModel(0x10967ee90)**、**TTNetworkManagerApiParameters(0x10968182c)**、HMD*/TTAccountHttpRequest 等 |
| setHTTPHeaderFields:/setValue:forHeaderField: | main binary 无实现（0） |

- 结论：**TTHttpRequestChromium 是 task request 的实际 ObjC 类**（setAll/setValue/addValue 三件套齐全，位于 appnet 请求区）。
- TTHttpRequestChromium setter 内部通过 objc_msgSend 调用 `validateHTTPHeaders`、`enableCaseInsensitiveHeader`、`caseInsensitiveAllHTTPHeaders`、`setCaseInsensitiveAllHTTPHeaders:` 等（内部字典存储，支持大小写不敏感）→ 说明其 headers 存于该对象的字典；allHTTPHeaderFields 由其返回。

## 2. 上游 setter 调用点（App 网络层，selref xref）

- 扫描到 31 个 appnet 调用点，函数分布：
  - **0x10964e544**（QueryFilterEngine，`+handleQueryBodyEncryptIfNeed:queryMap:withFilterResult:`）：对 `x-tt-cipher-version` 用 setValue:forHTTPHeaderField: → 已确证 App filter 引擎写 header；
  - 0x10964e544、0x109650860、0x10965374c、0x109654180、0x10965d4ec、0x109661dd8、0x1096678a4(setAll)、0x10966b2d0、0x10966b4f4、0x10966c134、0x10966f0c8(setAll+setValue)、**0x1096736f4(setAll@0x109673b10)**、0x109681208(setHeaderField:)、0x109686710、0x109686c40、**0x109688f3c(setValue@0x109689374)**、0x10968b708、0x10968e730、0x1096912e0、0x109692bc0、0x109694080、0x109695cec、0x109699f78、0x10969be68(setAll)、0x10969c108、0x1096a5e50。
- **重点**：0x1096736f4 与 0x109688f3c 正是 B1 invoke（0x10cdb9218）调用栈中的帧（task-72/92：栈 +0x9673a90/+0x9689978）→ **它们把 headers 写入 request，最可能包含三头**。

## 3. x-bd-content-encoding 特殊分支

```
0x109671d90 mov x0,key; x1=sel caseInsensitiveCompare:; x2="x-bd-content-encoding"
0x109671da0 bl objc_msgSend
0x109671da4 cbz x0, 0x109671e34        ; 匹配 → 跳过（不写入 C++ map）
0x109671da8 ... 继续正常复制
```
- 该头**不在 0x10d30c508 的 36 头名表**（任务列表里无 x-bd-content-encoding）→ 属于 TTNet 内部特殊头，不走通用复制路径。

## 4. 三头注入链（当前最佳模型）

```
B1 filter（0x10cdb9218，或 App 安全 filter 引擎如 QueryFilterEngine 家族）
  → [TTHttpRequestChromium setValue:forHTTPHeaderField: / setAllHTTPHeaderFields:]（0x109668fd0/0x109668d24）
  → TTHttpRequestChromium 内部 header 字典（大小写不敏感）
  → 0x109671708: allHTTPHeaderFields → 逐项 NSString→std::string
  → request(task+0x28) vtable[0x68] setHeader → TTNet C++ header map
  → 网络发送
```
- 三头文本**最可能由 0x1096736f4 / 0x109688f3c 这类请求组装函数在 setter 调用点写入**（或由 filter engine 家族在更早阶段）。

## 5. dynamic 精确 hook 清单（设备恢复后）

| # | 目标 | 动作/期望 |
|---|---|---|
| 1 | **TTHttpRequestChromium setValue:forHTTPHeaderField: IMP 0x109668fd0** | onEnter dump x2=name NSString、x3=value NSString（objc_msgSend 后 x2/x3 为参数）；过滤 name 含 gorgon/helios/medusa/ss-stub 或 value 长度 26/36/48/52/942 |
| 2 | **setAllHTTPHeaderFields: IMP 0x109668d24** | onEnter dump x2=NSDictionary（三头可能整批写入；遍历 dict 打印） |
| 3 | **addValue:forHTTPHeaderField: IMP 0x1096690a0** | 同上 |
| 4 | **allHTTPHeaderFields getter**（TTHttpRequestChromium；在 0x109671ce4 的返回值） | 直接 dump NSDictionary：三头文本到此阶段应已存在（最直观） |
| 5 | **0x109673b10 / 0x109689374**（B1 栈函数内 setter 调用点） | dump 寄存器/栈参数（name/value）确认是否三头 |
| 6 | QueryFilterEngine 0x10964e544 | 确认 filter engine 写哪些 header（x-tt-cipher-version 等），是否同类写三头 |
| 7 | 过滤/对拍 | value 符合 52hex(26B)/48b64(36B)/长b64(942B) 或 name 命中三头，即与 probe22/23 真值对拍 |
| 8 | PAC/类注意 | ObjC 对象指针无需 PAC strip（普通指针）；NSString 用 `NSString`/`UTF8String` dump；dict 用 frida `ObjC` 不可用（魔改 agent）→ 用 runtime C API `object_getClass/class_getMethodImplementation` + `objc_msgSend` 手动遍历 |

## 6. 未解/边界
- 三头具体由哪个 filter/组装函数写入仍未 100% 定位（0x1096736f4、0x109688f3c、QueryFilterEngine 家族为最强候选）。
- probe31 totalSet=0 说明之前 hook 的类/IMP 不对 → 本次给出正确类 TTHttpRequestChromium 与 IMP。
- 设备恢复后按 §5 的 1/2/3/4 顺序 hook 即可直接看到三头 name/value。

## 7. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_oh_scan.py
# 输出 devirt/sign_core/objc_headers/oh_scan.json
#   含实现类清单/selref slot/IMP 反汇编/调用者/x-bd 分支/36 名单
```
