# post/optimized filter 路径与 MSSDK filter block 定位（task-102）

> 材料：TTReqFilterManager 方法表/IMP、0x1096b129c 反汇编、selref 全 xref、MSSDK 注册函数与 block literal 解析。
> 产出：`devirt/sign_core/post_filter/pf_scan.json`；脚本 `scripts/vm_pf_scan.py`。纯离线。

## 0. 核心结论（找到 MSSDK filter block！）

| # | 结论 |
|---|---|
| 1 | **runRequestFilter: 0x1096b1888 → runOptimizedRequestFilter: IMP = 0x1096b129c（112B）**：`pthread_rwlock_rdlock(manager+0x88)` → 复制 `[manager+0x28]`（requestFilterObjects 数组）与 `[manager+0x8]`（requestFilters 数组）→ 调 **`runRequestFilterWithoutLock:requestFilters:requestFilterObjects:`**（sel 0x114a45870）→ 解锁/清理 |
| 2 | **runPostRequestFilter: 0x1096afd94（612B）**：`getPostRequestFilterObjects`（IMP 0x1096b3868）取数组 → NSFastEnumeration 遍历 → 每项取 `requestFilterName`/`requestFilterBlock` → 用 `date`/`timeIntervalSinceNow` 计时并写 `filterObjectsTimeInfo`（setValue:forKey:）→ **只调度/计时，不写 header** |
| 3 | **MSSDK 注册点找到**：函数 **0x10cdbfd7c**（MSSDK 0x10cd 区）在 0x10cdbfe94 调 **addRequestFilterBlock:**（selref 0x11492bfd0）注册**全局 block @0x1122ca038**；在 0x10cdbfea8 调 **addResponseFilterBlock:**（selref 0x11492c080）注册 block @0x1122ca058 |
| 4 | **请求 filter block invoke = 0x10cdbff90**（2956B，MSSDK）：block literal @0x1122ca038 = `{isa, flags=0x50000000, invoke=0x10cdbff90, descriptor=0x1122c9da0}`；行为：取 HTTPMethod（比较 post/POST/GET）→ URL absoluteString → HTTPBody → allHTTPHeaderFields → `valueForKey:"Content-Type"` → `[sharedInstance isUrlMatched:]` → CFF 辅助（0x10cc–0x10cd 函数）→ **按 URL/方法决定添加安全头**（三头桥候选） |
| 5 | **响应 filter block invoke = 0x10cdc0b1c**（1380B）：读 `allHeaderFields`/`x-bdms-dy`/`parseDynContent:` → 响应侧 dyn content，不写请求三头 |
| 6 | **addRequestFilterBlock: 实现**：TTNetworkManager 0x10967f664（88B）→ `[TTReqFilterManager shareInstance]` 后转发；TTReqFilterManager 0x1096b01a4（84B）→ 选 **addObject:** 存入 NSMutableArray（requestFilters@0x8，对象另存 requestFilterObjects@0x28） |
| 7 | **0x10969be68（672B）** = TTNetworkManagerChromium 请求构建方法（initWithURL:method:multipartForm:、pickCommonParams、setAllHTTPHeaderFields:）：setAll dict 来源 = **另一 request 对象的 allHTTPHeaderFields 复制**（非 engine 返回） |
| 8 | **0x1096736f4 setAll dict 来源**（结合 task-97/102）：filter 循环（runRequestFilter:/runPostRequestFilter:）后取 engine/请求对象的 header 汇总再 setAll；**三头最可能由 MSSDK filter block 0x10cdbff90 内部经 CFF/C++ 或私有 header 写接口写入 request**（该 block 无 ObjC setValue/setAll selref，不排除直接 C++ map 写入） |

## 1. runOptimizedRequestFilter: 0x1096b129c（112B）反汇编要点

```
0x1096b12ac bl objc_msgSend/…               ; [manager ...]
0x1096b12b4 add x0, x19, #0x88; bl pthread_rwlock_rdlock
0x1096b12bc x0=[x19+0x28]; copy             ; requestFilterObjects（NSArray）
0x1096b12d4 x0=[x19+8];   copy              ; requestFilters（NSMutableArray）
0x1096b12e4 bl 0x108943b28
0x1096b12ec x1=sel runRequestFilterWithoutLock:requestFilters:requestFilterObjects:
0x1096b12f0 bl objc_msgSend                ; ← 真正 filter 循环
0x1096b1300.. 释放/解锁返回
```
- filter 顺序：先 requestFilters（TTRequestFilterObject 列表）再 requestFilterObjects（对象列表，post/其他阶段）。
- env 0x1096b130c（B1 invoke 循环）在 **runRequestFilterWithoutLock:…** 内被调用（env 的 block 枚举/`[obj+0x10]` 调用），B1 invoke 0x10cdb9218 在其 filter 对象回调里。

## 2. MSSDK 注册与 block 结构

```
MSSDK 0x10cdbfd7c:
  0x1122ca038 block literal: flags=0x50000000, invoke=0x10cdbff90, descriptor=0x1122c9da0
  x1 = sel 'addRequestFilterBlock:' (0x11492bfd0)
  → bl 0x10cdc1308(…)                      ; 注册请求 filter block
  0x1122ca058 block literal: invoke=0x10cdc0b1c, descriptor=0x1122c9de0
  x1 = sel 'addResponseFilterBlock:' (0x11492c080)
  → bl 0x10cdc1308(…)                      ; 注册响应 filter block
```

- block literal 布局解析（静态）：`isa@0, flags@8(4B), reserved@12, invoke@16, descriptor@24`。
- 请求 block invoke 0x10cdbff90 关键常量/selector：`post`、`POST`、`GET`、`Content-Type`、`allHTTPHeaderFields`、`valueForKey:`、`isUrlMatched:`、`dictionaryWithDictionary:`、`setObject:forKey:`、`setHTTPBody:`、CFF 调用（0x10cc5ea00/60958/60ad4/60c08/6f3fc/6f488/7a6d4/930a8/a00d0/a0150/a032c/a041c/a0758/a0de8/a197c、0x10ccef968/f970、0x10cd44de8/4511c/4b0d0/7c20c/7c958 等）。
- 响应 block invoke 0x10cdc0b1c：`allHeaderFields`、`x-bdms-dy`、`parseDynContent:`、base64/字符串处理（响应 dyn，不是三头）。

## 3. 三头写入路径判定（更新）

- **MSSDK filter block 0x10cdbff90 是 B1/三头与 request 之间的桥**：
  - 它在 MSE 区（0x10cd）内运行，可访问 CFF/私有接口，直接改 request（ObjC header dict 或 C++ map）；
  - 该 block 内**没有 ObjC setValue:forHTTPHeaderField:/setAllHTTPHeaderFields: selref** → 写 header 很可能经 **CFF 辅助函数或 request 的私有 C++/结构访问**（本任务把「三头直写 C++ map」的桥缩小到该 block 内的 CFF 子调用）。
- 引擎只是调度：runOptimizedRequestFilter: → runRequestFilterWithoutLock:… → block(0x10cdbff90)。
- `runRequestFiltersAndStart` 的 setAll（0x109673b10）是 filter 后汇总写回，block 内的写入已生效。

## 4. dynamic 精确 hook 清单

| # | 目标 | 动作/过滤 |
|---|---|---|
| 1 | **block invoke 0x10cdbff90（base+0xcdbff90）** | onEnter dump x0=block、x1=request（ObjC）、x2/x3；onLeave dump request 的 allHTTPHeaderFields（三头是否在此出现） |
| 2 | **MSSDK 注册 0x10cdbfd7c / 注册调用点 0x10cdbfe94/0x10cdbfea8** | dump block literal 地址、invoke、selector（确认注册时机/name） |
| 3 | **addRequestFilterBlock: IMP 0x10967f664 / TTReqFilterManager 0x1096b01a4** | onEnter dump x0 对象、x2=block；onLeave dump manager.requestFilters/requestFilterObjects 数组 |
| 4 | **runOptimizedRequestFilter: 0x1096b129c** + selector **runRequestFilterWithoutLock:requestFilters:requestFilterObjects:** 的 IMP | dump arrays；逐 block 记录调用时间/request |
| 5 | **runPostRequestFilter: 0x1096afd94** | dump post filter 对象/name；确认不写 header |
| 6 | **B1 invoke 0x10cdb9218** | 与 block 1 时间对齐；onLeave dump request headers（验证 block→B1→header） |
| 7 | block 1 内 CFF 子调用 | 对 0x10cd7c20c/0x10cd7c958/0x10cd44de8 等 hook（候选写 header/生成入口），看是否出现 26/36/942B 或 52hex/48b64 |
| 8 | 过滤/对拍 | 三头名/值长度；与 probe22/23 真值对拍；同时对比 C++ `_form` map（task-100 hook 0x109671e24）确认直写旁路 |

## 5. 未解/边界
- 0x10cdbff90 内具体哪些 CFF 子函数写 header/调 B1 仍需动态或继续静态深挖（函数很大，含 URL 匹配/加密模式分支）。
- runRequestFilterWithoutLock:requestFilters:requestFilterObjects: 的 IMP 未在本次定位（下一静态目标；用 selector 0x114a45870 的 selref 加载点即可找到）。
- MSSDK 注册的 block name 由谁提供（addRequestFilterBlock: 只有 block 参数；TTRequestFilterObject 另存 name）——注册时可能无 name，动态从 manager.requestFilters 数组对象取。

## 6. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_pf_scan.py
# 输出 devirt/sign_core/post_filter/pf_scan.json
#   含 runPost/runRequest/addRequestFilterBlock/0x10969be68 反汇编、selref xref、metasec/mssdk 字符串线索
```
