# setter selref xref → 三头写入 filter 收敛（task-96）

> 材料：main binary selref 全 xref 扫描（36 slot/496 调用点）、focus 函数反汇编与常量表。
> 产出：`devirt/sign_core/setter_xref/sx_scan.json`；脚本 `scripts/vm_sx_scan.py`。纯离线。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **selref xref 全表：496 个调用点**（36 个 selref slot），分布 **main_text 462 / appnet 34**；**MSSDK（0x10cc–0x10cf）与 TTNet 区（0x10d2–0x10d6）加载数 = 0** → **B1/MSSDK 不直接加载 ObjC header setter**，header 写入全部发生在 App 层 ObjC 请求构建代码 |
| 2 | **最强候选 = 0x1096736f4**：从常量表确认属 **TTHttpTaskChromium.mm**，即 **`-[TTHttpTaskChromium runRequestFiltersAndStart]`**（常量："Client request is dropped by user added header"）；其 **setAll 调用点 0x109673b10** 紧邻 filter 循环（B1 invoke 栈 +0x9673a90 即本函数内）→ **filter 运行后写 header 的代码就在这里**；本函数还写 `x-metasec-bypass-api-log` / `x-metasec-bypass-ttnet-features`（Metasec/B1 相关） |
| 3 | 其它 focus 函数身份：0x109688f3c = TTNetworkManagerChromium `buildJSONHttpTask:...`（x-ttnet-request-api-type）；0x109686c40 = `requestModel_:requestSerializer:...`（x-ttnet-request-api-type）；0x109695cec = `downloadTaskByAppendIfNeed_:...`；0x10966f0c8 = x-ttnet-request-api-type；0x10966b4f4 = URL/序列化（X-SS-QUERIES/Content-Type）；0x1096a5e50 = TTPostDataHttpRequestSerializer（Accept/Content-Type/x-ttnet-trim-post-json） |
| 4 | **QueryFilterEngine 0x10964e544** = `+[QueryFilterEngine handleQueryBodyEncryptIfNeed:queryMap:withFilterResult:]`：按 **加密类型 switch(w0∈{0,1,2})** 写 `x-tt-cipher-version` / `x-tt-encrypt-info` / `x-tt-encrypt-queries`；**无通用 filterResult→setValue 循环**，不写三头；filterResult 生产者需另追（调用者扫描） |
| 5 | `x-bd-content-encoding`：特殊跳过分支（task-95），不在 36 名单；与 setter 链无关（属 0x109671708 的 C++ map 复制层过滤） |
| 6 | 三头最可能写入点收敛为：**0x1096736f4（runRequestFiltersAndStart）内 0x109673b10 setAll 调用或其前后的 header 写入**；其次是 TTNetworkManagerChromium 请求构建函数经 setAll/setValue 写入（非三头常量则排除） |

## 1. selref 映射统计（按 region×selector）

| region | setValue | addValue | setAll | setHeaderField |
|---|---|---|---|---|
| main_text | 212 | 15 | 173 | 62 |
| appnet | 28 | 0 | 4 | 2 |
| **mssdk** | **0** | **0** | **0** | **0** |
| **ttnet** | **0** | **0** | **0** | **0** |

- 调用点最多的函数（setValue 类）：0x109ef5368(6)、0x1048fc390(3)、0x106364d44(3)、**0x10964e544(3, QueryFilterEngine)**、**0x10966b4f4(3)** 等。
- 全部 496 条明细见 `sx_scan.json`（含 sel/insn/func/size/region）。

## 2. focus 函数「写入头名集合推断」

| 函数 | 身份（常量证据） | setter 调用点 | 推断写入头 |
|---|---|---|---|
| **0x1096736f4** | `TTHttpTaskChromium runRequestFiltersAndStart`（TTHttpTaskChromium.mm） | **0x109673b10 (setAll)** | **`x-metasec-bypass-api-log`、`x-metasec-bypass-ttnet-features`**；filter 运行后的 header 汇总候选（三头可能随 filter 结果写入） |
| 0x109688f3c | TTNetworkManagerChromium `buildJSONHttpTask:params:method:needCommonParams:...` | 0x109689374 (setValue) | `x-ttnet-request-api-type` |
| 0x109686c40 | TTNetworkManagerChromium `requestModel_:requestSerializer:responseSerializer:...` | 0x1096870e8 (setValue) | `x-ttnet-request-api-type` |
| 0x109695cec | `downloadTaskByAppendIfNeed_:parameters:headerField:...` | 0x109696168 (setValue) | 用户 headerField 参数透传（运行期） |
| 0x10966f0c8 | TTNetworkManagerChromium 请求构建 | 0x10966f244(setAll)/0x10966f2a0(setValue) | `x-ttnet-request-api-type` |
| 0x10966b4f4 | URL/serializer 构建 | 0x10966bb34/0x10966bd5c/0x10966be20 | `X-SS-QUERIES`、`Content-Type`（query/body 构造） |
| 0x1096a5e50 | TTPostDataHttpRequestSerializer `setRequestBody:withParameters:` | 0x1096a5e8c | `Accept`、`Content-Type`、`x-ttnet-trim-post-json` |
| 0x10969be68 | 无字符串常量（需动态确认） | 0x10969bff4 (setAll) | 未知（可能透传 dict） |
| 0x10964e544 | QueryFilterEngine `handleQueryBodyEncryptIfNeed:queryMap:withFilterResult:` | 0x10964e984/9ac/9e4 | `x-tt-cipher-version`、`x-tt-encrypt-info`、`x-tt-encrypt-queries`（加密类型 switch） |

## 3. MSSDK/B1 区检查
- **0x10cc–0x10cf 加载 setter selref：0 次**；0x10d2–0x10d6 TTNet 区亦 0。
- ⇒ **B1 filter 自身不调用 ObjC header setter**；三头只能由 **App/TTNet 请求构建层**在 filter 返回后写入（与 task-94 的 allHTTPHeaderFields 阶段一致）。
- 最符合「filter→headers」位置的是 **0x1096736f4 runRequestFiltersAndStart**：其内部先跑 filter（B1 invoke 的 LR 栈里就有 0x109673a90 = 本函数 0x1096736f4 内），随后 **0x109673b10 setAll** 写 header。

## 4. QueryFilterEngine 家族
- 0x10964e544 内 setter 调用是 **加密类型 switch（w0 0/1/2）** 的 3 个分支：
  - type=2 → x-tt-cipher-version + x-tt-encrypt-info（?-? 常量）；
  - type=1 → x-tt-cipher-version + x-tt-encrypt-queries；
  - type=0 → x-tt-cipher-version（+ info/queries 之一）。
- **无「遍历 filterResult dict 逐项 setValue」的通用循环** ⇒ 三头不由 QueryFilterEngine 写；filterResult 生产者（B1 filter 输出）需另追（callers_of 0x10964e544 上层）。

## 5. dynamic 精确 hook 清单（设备恢复后）

| # | 地址/目标 | 动作/过滤 |
|---|---|---|
| 1 | **TTHttpRequestChromium setValue IMP 0x109668fd0** | dump x2=name NSString、x3=value NSString；过滤 name 含 gorgon/helios/medusa/ss-stub 或 value 长度 26/36/48/52/942 |
| 2 | **setAll IMP 0x109668d24** | dump x2=NSDictionary（三头可能整批写入；遍历 dict） |
| 3 | **0x109673b10**（0x1096736f4 内 setAll 调用点） | dump 入参（应含 dict/header 集合）；与 0x109673a90（filter loop 后）前后 dump request headers |
| 4 | **allHTTPHeaderFields getter**（0x109671ce4 返回 dict） | 直接 dump（三头此时应已存在，最直观） |
| 5 | 0x109688f3c/0x109686c40/0x109695cec/0x10966f0c8 的 setter 调用点 | 确认仅 x-ttnet-request-api-type/用户 header，排除三头 |
| 6 | QueryFilterEngine 0x10964e544 | 确认仅 cipher/encrypt 头；filterResult 来源从 callers 追 |
| 7 | 魔改 agent 无 ObjC bridge | runtime C API + 手动 objc_msgSend（NSString UTF8String、dict 遍历） |
| 8 | 过滤/对拍 | name/value 命中三头 → 与 probe22/23 真值（52hex/48b64/长 b64）对拍 |

## 6. 未解/边界
- 三头具体在 0x1096736f4 的哪个 setter/字典中被写入：静态未见三头字符串常量（值来自 filter 运行期结果），需动态 hook 第 2/3 项确认。
- 0x10969be68 无常量、0x1096736f4 的 setAll 参数来源（dict 来自 filter context/request？）需动态。
- MSSDK/TTNet 区已排除直接 setter 加载；三头必由 App 层写入（结论收敛）。

## 7. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_sx_scan.py
# 输出 devirt/sign_core/setter_xref/sx_scan.json
#   含 36 selref slots、496 xref、函数映射表、focus 函数上下文、region 统计（mssdk/ttnet=0）
```
