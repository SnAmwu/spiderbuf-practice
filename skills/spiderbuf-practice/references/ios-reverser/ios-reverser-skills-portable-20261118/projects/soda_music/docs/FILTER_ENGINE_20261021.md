# filter engine（TTReqFilterManager）IMP 与注册点（task-99）

> 材料：ObjC 方法表、selref/impref、0x1096736f4 的 engine 调用区反汇编。
> 产出：`devirt/sign_core/filter_engine/fe_scan.json`；脚本 `scripts/vm_fe_scan.py`。纯离线。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **engine 类 = TTReqFilterManager（appnet）**：`runRequestFilter:` IMP **0x1096b1888**（180B）；`runPostRequestFilter:` IMP **0x1096afd94**（612B）；`runReqAuditFilter:` IMP **0x1096b193c**（188B） |
| 2 | runRequestFilter: 语义：selectors `isMainThread`、`requestInfo`、**`runOptimizedRequestFilter:`**、`setValue:forKey:`；字符串 **`run_request_filters_on_mainthread`** → 按主线程/优化路径分发到 `runOptimizedRequestFilter:`（真正的 filter 执行入口） |
| 3 | runPostRequestFilter: 使用 `getPostRequestFilterObjects`、`filterObjectsTimeInfo`、`requestFilterBlock`、`requestFilterName`、计时 → **遍历 post-filter 对象并调用其 requestFilterBlock** |
| 4 | runReqAuditFilter: 使用 `shareInstance`、`copy`、`count`、**`runRequestAuditFilter:requestAuditFilterObjects:`** → 审计 filter 独立路径 |
| 5 | **注册点（TTNet 方法实现）**：TTNetworkManager：`requestFilterBlock`(0x109680dbc)、`setRequestFilterBlock:`(0x109680dc0)、`setEnableReqFilter:`(0x10967f61c)、`addRequestFilterBlock:`(0x10967f664)；TTNetworkManagerChromium：`setRequestFilterBlock:`(0x1096881b8)；TTReqFilterManager：`setEnableReqFilter:`(0x1096b38e4)、`addRequestFilterBlock:`(0x1096b01a4)；**TTRequestFilterObject**：`requestFilterBlock`(0x10967f030)、`setRequestFilterBlock:`(0x10967f034)（filter 对象 = name + block 包装）；TTAccountNetworkFilter：`addFilter:`(0x10ac5dda8) |
| 6 | engine 对象来源（0x1096736f4）：`0x1096738f8 ldr x0,[0x114b08f80]`（类/单例类引用）→ `0x109673900 ldr x1,[x21,#0x870]`（selector，保存到 sp+0x38）→ objc_msgSend 得 manager；再 `protocolManager` 取协议管理器；后续 `ldr x0,[x27+0xd68]`（x27=0x114b38000 → 0x114b38d68 的类引用）复用同一 selector 调用 engine，然后依次 `runRequestFilter:` / `runPostRequestFilter:`（x26/x28 偏移 0x868/0x828 的 selref） |
| 7 | B1 invoke 连接：env 0x1096b130c 无静态 caller（函数指针/CF 回调）→ 由 **TTReqFilterManager 的 filter 对象 block** 回调（`requestFilterBlock`）进入；B1 栈中的 0x1096b1930（runReqAuditFilter 附近）与 0x109673a90（runRequestFiltersAndStart 内）证明 filter 链在 manager 内被调度 |
| 8 | **三头写入判定**：filter 对象（TTRequestFilterObject）持有 `requestFilterBlock`，block 收到 **request 对象**（TTHttpRequestChromium），可直接 `setValue:forHTTPHeaderField:` 写 headers（App 层已证无编码，值被视为不透明字符串）；`runRequestFiltersAndStart` 在 filter 后 `setAllHTTPHeaderFields:`（0x109673b10）把 engine/请求的 header 汇总写回 → **三头最可能由 filter block 直接写入 request headers，engine 只负责调度/汇总**（最终需 dynamic diff 确认） |

## 1. engine 类与 IMP 表

| selector | 类 | IMP | 大小 | 关键 selectors/字符串 |
|---|---|---|---|---|
| runRequestFilter: | TTReqFilterManager | 0x1096b1888 | 180B | isMainThread、requestInfo、**runOptimizedRequestFilter:**、setValue:forKey:；str `run_request_filters_on_mainthread` |
| runPostRequestFilter: | TTReqFilterManager | 0x1096afd94 | 612B | getPostRequestFilterObjects、filterObjectsTimeInfo、requestFilterBlock、requestFilterName、date/timeIntervalSinceNow（计时） |
| runReqAuditFilter: | TTReqFilterManager | 0x1096b193c | 188B | shareInstance、runRequestAuditFilter:requestAuditFilterObjects:、copy/count |

- `runRequestFilter:` 主逻辑：`if ([requestInfo isMainThread] or flag)` → 主线程路径（str run_request_filters_on_mainthread + setValue:forKey: 记录）else → **`runOptimizedRequestFilter:`**（真正的 filter 对象遍历/调用入口，下一步可追其 IMP）。

## 2. filter 注册点（TTNet）

| 类 | selector | IMP |
|---|---|---|
| TTNetworkManager | requestFilterBlock | 0x109680dbc |
| TTNetworkManager | setRequestFilterBlock: | 0x109680dc0 |
| TTNetworkManager | setEnableReqFilter: | 0x10967f61c |
| TTNetworkManager | addRequestFilterBlock: | 0x10967f664 |
| TTNetworkManagerChromium | setRequestFilterBlock: | 0x1096881b8 |
| TTReqFilterManager | setEnableReqFilter: | 0x1096b38e4 |
| TTReqFilterManager | addRequestFilterBlock: | 0x1096b01a4 |
| **TTRequestFilterObject** | requestFilterBlock | 0x10967f030 |
| **TTRequestFilterObject** | setRequestFilterBlock: | 0x10967f034 |
| TTAccountNetworkFilter | addFilter: | 0x10ac5dda8 |

- **TTRequestFilterObject = filter 对象包装（name + block）**；`addRequestFilterBlock:` 把 block 注册到 manager；`getPostRequestFilterObjects` 返回对应阶段的 filter 对象列表。
- MSSDK/B1 的 filter 注册应通过 `addRequestFilterBlock:`/`setRequestFilterBlock:`（block 内部再调 C 侧 B1 invoke 0x10cdb9218）。

## 3. engine 对象来源（runRequestFiltersAndStart 内）

```
0x1096738f8  adrp x8,#0x114b08000; ldr x0,[x8,#0xf80]    ; 类引用（TTNetworkManagerChromium/TTNet manager）
0x109673900  ldr x1,[x21,#0x870]                          ; selector（类方法，如 shareInstance/getEngine）
0x109673904  str x1,[sp,#0x38]                            ; 保存 selector 供后续复用
0x109673908  bl objc_msgSend                              ; → manager(x19)
0x109673918  [manager protocolManager] → x22
0x10967392c  adrp x27,#0x114b38000                        ; classref 页
0x109673968  ldr x0,[x27,#0xd68]; ldr x1,[sp,#0x38]; bl objc_msgSend   ; 同一 selector 取 engine
0x109673994  ldr x1,[x26,#0x868]                          ; sel runRequestFilter:
0x1096739d0  ldr x1,[x28,#0x828]                          ; sel runPostRequestFilter:
0x109673a5c/98/b24  ldr x0,[x27,#0xd68]; ldr x1,[sp,#0x38]; bl objc_msgSend  ; 后续阶段再取 engine
```
- x27+0xd68 = **0x114b38d68**（classref 槽，需动态 rebase 后解析具体类）；selector 来自 [x21+0x870]（类方法名，动态可读）。

## 4. 三头写入判定（静态结论）

- filter 对象 = **TTRequestFilterObject（requestFilterBlock + requestFilterName）**；block 入参是 **request（TTHttpRequestChromium）**，block 内可直接调 `setValue:forHTTPHeaderField:` 写 ObjC headers。
- App 层（0x1096736f4）已证 **只做 header dict 的 copy/透传，无编码/解析**（task-97）→ 三头若由 filter block 写入，则值是**最终文本**。
- `runRequestFiltersAndStart` 在 filter 后调用 `setAllHTTPHeaderFields:`（0x109673b10）写回汇总 headers → 说明 filter 结果最终会汇总到 request headers。
- **结论倾向**：三头由 filter block **直接写 request headers**（MSSDK/B1 filter block 内调用 C 侧生成后 setValue），engine 负责调度/汇总；`setAll` 是汇总写回，不是生成点。需 dynamic 做 headers diff 确认。

## 5. dynamic 精确 hook 清单

| # | 目标 | 动作/过滤 |
|---|---|---|
| 1 | **TTReqFilterManager runRequestFilter: IMP base+0x96b1888** | onEnter dump x0=manager、x1=sel、x2=request；onLeave dump request headers（filter 前）；内层可 hook runOptimizedRequestFilter: |
| 2 | **runPostRequestFilter: IMP base+0x96afd94**、**runReqAuditFilter: IMP base+0x96b193c** | 同上；dump post-filter headers |
| 3 | **0x109673a44（headers copy）** | dump 原始 dict（filter 前快照） |
| 4 | **0x109673a88 / 0x109673ac4 / 0x109673b50**（run* 调用点） | 前后 headers diff（关键！确定三头在哪个阶段出现） |
| 5 | **0x109673b10 setAll** | dump x0/x2=dict（汇总结果） |
| 6 | **TTRequestFilterObject requestFilterBlock getter/setter（0x10967f030/0x10967f034）** | 枚举已注册 filter blocks（runtime C API 遍历 manager 对象列表）；dump block 指针与 requestFilterName |
| 7 | **B1 invoke 0x10cdb9218** | 与 filter 阶段时间对齐；返回后立刻 dump request headers（验证 B1 是否直接写 header） |
| 8 | **env 0x1096b130c 3 个 blr** | dump filter 对象/[obj+0x10]/context（task-92 清单） |
| 9 | 过滤/对拍 | 三头名（x-gorgon/x-helios/x-medusa/x-argus/x-ss-stub）或值长度 26/36/48/52/942–1182；与 probe22/23 真值对拍 |
| 10 | 注册枚举 | runtime C API：`class_copyMethodList(TTReqFilterManager)`/`object_getClass`+`objc_msgSend` 调 `getPostRequestFilterObjects`/`requestFilterBlock`；无 ObjC bridge 需手动 msgSend |

## 6. 未解/边界
- `runOptimizedRequestFilter:` 的 IMP 与其 filter 对象遍历代码（下一步静态目标）；
- [x27+0xd68] classref 对应具体类（需动态 rebase/class 解析，或静态读 classref 槽后按 class_ro name 解析——静态值可能为 rebase 前）；
- 三头是否 block 直接写 headers（还是写 context/engine 汇总）需 dynamic headers diff（§5 的 1–7）；
- 注册 block 的 MSSDK 侧调用点（block 内部 B1 invoke）需 dynamic 抓 block 指针/调用。

## 7. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_fe_scan.py
# 输出 devirt/sign_core/filter_engine/fe_scan.json
#   含 3 个 engine IMP 反汇编/注册方法清单/engine 来源点/字符串 xref
```
