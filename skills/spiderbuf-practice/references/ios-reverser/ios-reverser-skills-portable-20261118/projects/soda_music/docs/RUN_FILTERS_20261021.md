# runRequestFiltersAndStart：filter→setAll 字典来源链（task-97）

> 注：Lead 消息称 task-98，但本内容对应清单中的 **task-97**（task-98 是 probe47 脚本任务），已按内容执行 task-97。
> 材料：main Mach-O、0x1096736f4 全函数反汇编（实际 size 5180B/1295 insns）、selref xref 结果（task-96）。
> 产出：`devirt/sign_core/run_filters/rf_scan.json`；脚本 `scripts/vm_rf_scan.py`。纯离线。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **0x1096736f4 = `-[TTHttpTaskChromium runRequestFiltersAndStart]`**（5180B，常量含 TTHttpTaskChromium.mm）；函数内**无单条 BL 到 env 0x1096b130c**（env 经 ObjC engine 的 `runRequestFilter:` 动态调用） |
| 2 | filter 执行区（0x109673a10–0x109673b1c）顺序：**保存原始 headers 副本 → `runRequestFilter:` → `runPostRequestFilter:` →（条件）→ `setAllHTTPHeaderFields:`**；setAll 调用点确认为 **0x109673b10**（sel 已正确解析） |
| 3 | **App 层不做三头编码/拼接**：函数内无 hex/base64 常量、无 FarmHash/MSSDK 调用、无 x-gorgon/x-helios/x-medusa 字符串常量；header 值被视为**不透明 NSDictionary/NSString 直接复制** → 若三头在 dict 中，App 收到时已是**最终文本**（生成必在 filter/MSSDK 侧） |
| 4 | dict 结构：**NSDictionary**（allHTTPHeaderFields copy / engine 返回字典），键含 filter 结果键（如 x-metasec-bypass-api-log / x-metasec-bypass-ttnet-features 由本函数直接写；x-tt-cipher-version 等由 QueryFilterEngine 写，不同路径） |
| 5 | context 关系：task-92 的 env ctx（x23）在 **engine 内部**构造；本函数用 ObjC headers dict 作为 filter 输入/输出载体，二者不是同一对象；filter 结果通过 engine/request headers 回写，再由 setAll 写回 request |
| 6 | 三头产出方仍是 filter（B1/MSSDK）；App 只是 header 承载层。动态需 hook `runRequestFilter:`/`runPostRequestFilter:` 的前后 headers dict 与 setAll 参数 |

## 1. 关键区段反汇编（0x109673a00–0x109673b60）

```
0x109673a10  x24 = #0
0x109673a14..a38  obj = [task request]; hdrs=[obj allHTTPHeaderFields]
0x109673a40  sel 'copy' → x24 = [hdrs copy]           ; 保存原始 headers 副本（或 nil）
0x109673a5c  x0=[x27+0xd68]（class/engine 持有者）; x1=[sp+0x38]; msgSend → x22
0x109673a88  x1=sel 'runRequestFilter:' ; bl objc_msgSend(engine, runRequestFilter:)
0x109673a90..a98  重新取 [x27+0xd68] / [sp+0x38]
0x109673ac4  x1=sel 'runPostRequestFilter:' ; bl objc_msgSend(engine, runPostRequestFilter:)
0x109673ad4..ae4  取对象 → x19；0x109673ae8 objc_msgSend → w22 判断
0x109673afc..b0c  再取对象 → x19
0x109673b10  x1 = sel 'setAllHTTPHeaderFields:'
0x109673b18  bl trampoline(0x107c435d0)                 ; = [x19 setAllHTTPHeaderFields:x2]
0x109673b20  continue（后续 runReqAuditFilter: 等）
```
- setAll 的 **x2（dict）来自 0x109673ad4–0x109673b0c 段取回的对象**（engine/请求对象的 headers 汇总），而非本函数内新建字典；本函数只做 `copy`/`objectForKeyedSubscript:` 等 ObjC 容器操作。
- 原始 headers 副本（x24）用于后续可能恢复/比较。

## 2. filter→context→dict 伪代码

```objc
- (void)runRequestFiltersAndStart {
    Request* req = [self request];
    NSDictionary* hdrs = [req allHTTPHeaderFields];
    NSDictionary* saved = (flag) ? [hdrs copy] : nil;         // x24
    [self adjustRequestThreadQoSIfNeeded:...];

    // 读取 metasec bypass 标志（在本函数前段，直接 setValue 写入）
    if ([[hdrs objectForKeyedSubscript:@"x-metasec-bypass-ttnet-features"] isEqual:@"1"]) {
        [req setPureRequest:...];                              // 0x1096737xx
    }
    ...
    id engine = [x27 valueForKey:...];                        // 0x109673a5c
    [engine runRequestFilter:req];                            // ← filter 运行（B1 invoke 等）
    [engine runPostRequestFilter:req];                        // ← 后置 filter
    ...
    id result = ...;                                          // 0x109673ad4..b0c
    [result setAllHTTPHeaderFields:<filter 汇总 dict>];       // 0x109673b10（x2=dict）
    [engine runReqAuditFilter:req];
}
```
- **filter 运行入口 = ObjC engine 的 `runRequestFilter:` / `runPostRequestFilter:`**（不是直接 BL env）；env 0x1096b130c 在 engine 内部被回调。
- 三头若由 B1 filter 产出，路径为：`engine runRequestFilter: → env 0x1096b130c 循环 → B1 invoke 0x10cdb9218 → 结果写入 request headers/engine context → 本函数 setAll 写回`。

## 3. App 层是否编码/解析三头

- 本函数内常量只有：`x-metasec-bypass-api-log`、`x-metasec-bypass-ttnet-features`、`query_filter_time`、错误串、类名等；**无三头名/无 hex/base64 表/无 hash/MSSDK 调用**。
- 容器操作仅：`allHTTPHeaderFields`、`copy`、`objectForKeyedSubscript:`、`setAllHTTPHeaderFields:`、`runRequestFilter:`、`runPostRequestFilter:`、`runReqAuditFilter:`。
- ⇒ **App 层只传递字典/字符串，不做编码或拼接**；三头文本（若存在）为最终 NSString 值。
- 若未来需要找解析逻辑：在 filter 侧（engine/MSSDK）而非本函数。

## 4. dict 结构与其它 filter 键对照

| 键 | 来源 |
|---|---|
| x-metasec-bypass-api-log | 本函数（前段直接 setValue，0x109673850 附近） |
| x-metasec-bypass-ttnet-features | 本函数（前段 0x1096737c0 附近） |
| x-tt-cipher-version / x-tt-encrypt-info / x-tt-encrypt-queries | QueryFilterEngine 0x10964e544（加密类型分支，不同调用路径） |
| x-ttnet-request-api-type | TTNetworkManagerChromium 其它请求构建函数 |
| 三头 x-gorgon/x-helios/x-medusa | 若在 setAll dict 中 → 由 filter（B1/MSSDK）产出，本函数仅透传 |

- dict 类型 = **NSDictionary**（copy 后可能为 NSMutableDictionary；setAllHTTPHeaderFields: 接受 NSDictionary）；无数组结构迹象。

## 5. dynamic hook 精确清单（设备恢复后）

| # | hook 点 | 动作/过滤 |
|---|---|---|
| 1 | **runRequestFiltersAndStart 入口 base+0x96736f4** | dump self/request；记录时间（与 B1 invoke 对齐） |
| 2 | **0x109673a44（copy 后）** | dump 原始 headers dict（三头此时是否已存在？决定生成在 filter 前/后） |
| 3 | **0x109673a88（runRequestFilter: 调用）** | dump engine 指针、request；onLeave dump headers dict（filter 前后 diff） |
| 4 | **0x109673ac4（runPostRequestFilter:）** | 同上 |
| 5 | **0x109673b10（setAll 调用）** | dump x0=receiver、x2=dict（**最关键**：直接看三头是否为 dict 键/最终文本） |
| 6 | **0x109671ce4（allHTTPHeaderFields getter）** | dump 返回 dict（三头文本应在此可见） |
| 7 | B1 invoke 0x10cdb9218 | 与 1/3/5 时间对齐，确认 filter→dict 链路 |
| 8 | 过滤/对拍 | 三头名或 52hex/48b64/长 b64 值 → 与 probe22/23 真值对拍；dict 遍历需 runtime C API（无 ObjC bridge） |
| 9 | PAC/偏移 | 本函数为 ObjC 层（普通指针）；std::string 读取用于下游 0x109671708（ptr@0/size@8/cap@16） |

## 6. 未解/边界
- setAll 的 x2 dict 精确来源（0x109673ad4–0x109673b0c 段的对象）需动态打印确认；静态寄存器流被多条 objc_msgSend 打断（x0/x2 在调用间复用），无法 100% 静态定型。
- 三头是否出现在该 dict 取决于 filter 阶段；App 层无生成/编码逻辑已证。
- engine 的 runRequestFilter: 实现（调 env 0x1096b130c 的具体类/方法）可进一步静态定位（按 selector 'runRequestFilter:' IMP）。

## 7. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_rf_scan.py
# 输出 devirt/sign_core/run_filters/rf_scan.json
#   含全函数调用/selector/字符串常量/setAll ±0x400 窗口/filter 区窗口
```
