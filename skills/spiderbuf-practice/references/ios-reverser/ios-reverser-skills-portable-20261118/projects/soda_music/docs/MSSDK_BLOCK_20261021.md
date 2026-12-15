# MSSDK filter block 0x10cdbff90 内部（task-103）

> 材料：0x10cdbff90 全函数反汇编（739 insns/2956B）、CFF 子调用入口、runRequestFilterWithoutLock IMP 解析。
> 产出：`devirt/sign_core/mssdk_block/mb_scan.json`；脚本 `scripts/vm_mb_scan.py`。纯离线。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **runRequestFilterWithoutLock:requestFilters:requestFilterObjects: 的 IMP = 0x1096b130c（1404B）** —— 即 task-92 里被称作「env filter loop」的函数！调用链完全闭合：runRequestFilter: 0x1096b1888 → runOptimizedRequestFilter: 0x1096b129c → **runRequestFilterWithoutLock: = 0x1096b130c**（3 个 blr 循环调用 filter 对象 block）→ MSSDK block 0x10cdbff90 |
| 2 | 0x10cdbff90 不是三头生成器本身，而是 **x-bdms-payload 构建 block**：读 HTTPMethod/URL/HTTPBody/allHTTPHeaderFields → 处理 mode('off'/'async'/'sync'/'json'/'form') → 用 `dataWithCapacity:/mutableBytes/appendBytes:length:/dataUsingEncoding:/initWithData:encoding:` 构造数据 → **`dictionaryWithDictionary:` 复制 headers → `setObject:forKey:` 写入 `x-bdms-payload`**（0x10cdc0528/0x10cdc0574）→ `%s&x-bdms-payload=%s`（0x10cdc0750）拼接到 body/url |
| 3 | 关键常量：`x-bdms-payload`、`%s&x-bdms-payload=%s`、`&cdi=%0.2f&sh=%s`、`report_async`、`%s_%llu`、`report_sync`、`Content-Type`、`post/POST/GET` |
| 4 | CFF 子调用：0x10cd7c20c（148B，参数 w1=0/&stack，疑似 parseDynContent）、**0x10cd7c958（4280B，x0=ctx, x1=&sp+0xc0, x2=&sp+0xb0, w3=mode@+0xd0，最大处理函数）**、0x10cd4511c（1308B，字符串处理）、0x10cd44de8（412B）、0x10cdd04d8（140B）、0x10cd4b0d0（28B）等；**这些入口均不直接调用 B1 invoke 0x10cdb9218 或 FarmHash 0x10d10f4f8**（更深层才可能） |
| 5 | block 内**无 ObjC header setter selref**（无 setValue:forHTTPHeaderField:/setAllHTTPHeaderFields:）→ header 写入只能经 **CFF（0x10cdd04d8/0x10cd7c958 等）或私有 C++/结构接口**；x25 可变 header dict 构建后传入 CFF（0x10cdc0678/078c/0790/07ac 段的 x0=x25 调用） |
| 6 | 由此更新三头链：engine → withoutLock（0x1096b130c）→ MSSDK block 0x10cdbff90（安全 header/body 处理，含 x-bdms-payload）→ CFF 深层（可能含 B1 调用/三头生成/header 直写）；**B1 invoke 0x10cdb9218 在 block 内未见直接调用**，应在 CFF 深层（0x10cd7c958/0x10cdd04d8 链）或另一 filter block 中 |

## 1. block 0x10cdbff90 主流程（伪代码）

```objc
// request filter block（MSSDK，注册于 0x10cdbfd7c）
void block_10cdbff90(id req) {
    if (![req HTTPMethod]) return;
    if ([[req HTTPMethod] caseInsensitiveCompare:@"post"] != 0) return; // 仅 POST
    urlStr = [[req URL] absoluteString];
    body = [req HTTPBody];
    headers = [req allHTTPHeaderFields];
    contentType = [headers valueForKey:@"Content-Type"];
    matched = [[MSSDK sharedInstance] isUrlMatched:urlStr];
    mode = ...; // 'off'/'async'/'sync'/'json'/'form'
    data = [NSMutableData dataWithCapacity:...];
    ... 构造 payload（appendBytes:/dataUsingEncoding:/base64 解码等）...
    NSMutableDictionary* hdrs = [[NSMutableDictionary alloc] initWithDictionary:headers]; // 0x10cdc0528
    str = [[NSString alloc] initWithData:payload encoding:4];
    [hdrs setObject:str forKey:@"x-bdms-payload"];      // 0x10cdc0574
    ... 拼接 "%s&x-bdms-payload=%s" / "&cdi=%0.2f&sh=%s" ...
    ... 调 CFF（0x10cd7c20c/0x10cd7c958/0x10cd4511c/0x10cd44de8/0x10cdd04d8）处理/写回
}
```
- 该 block 主责是 **bdms payload（安全 dyn 内容）注入**，不是三头；但同一条 request 链上，三头可能由另一个 filter block 或 CFF 深层处理。

## 2. CFF 子调用入口（已反汇编 ≥0x80B 入口段）

| VA | 大小 | 入口特征 | 语义判断 |
|---|---|---|---|
| 0x10cd7c20c | 148B | 调用 0x10a51fa9c/0x10cc93ba4；参数 w1=0、x2/x3=&栈结构 | parse/匹配类（疑似 parseDynContent / URL 匹配） |
| **0x10cd7c958** | **4280B** | x0=ctx、x1=&sp+0xc0、x2=&sp+0xb0、w3=[+0xd0]；仅调用 0x10cc5eb1c | **最大处理函数**（payload/header 处理主入口，三头候选深挖点） |
| 0x10cd4511c | 1308B | 仅调用 0x10cc5eb1c | 字符串/数据变换 |
| 0x10cd44de8 | 412B | 调 0x10cca0150/0x10ccd17d4/objc_msgSend | 拼接/写回 |
| 0x10cdd04d8 | 140B | x0=0、x1=&sp+0x80、x2=&栈 | **应用/写回候选**（最后一步） |
| 0x10cd4b0d0 | 28B | 调 0x10cdef068 | 取时间/计数（%s_%llu 用） |
| 0x10cd7c90c 系 | — | — | — |
| 0x10cc 系列 | 4–340B | 小工具（objc 包装/字符串） | 辅助 |

- **均无 B1 invoke/FarmHash 直接调用** → B1 调用在 CFF 深层或其它 filter block。

## 3. 对 request 的字段/私有 API 访问
- block 内只用 ObjC selector：HTTPMethod/URL/absoluteString/HTTPBody/allHTTPHeaderFields/valueForKey:/setObject:forKey:/setHTTPBody:/setData:/initWithData:encoding:/dictionaryWithDictionary: 等；**未出现对 TTHttpRequestChromium._form（ivar 0x28）的直接 C++ 访问**。
- header 写回：通过把可变 header dict 传给 CFF（0x10cdc0678 起 x0=x25 的调用链：0x10cdd04d8 / 0x10cd7c958），由 MSSDK 内部 C++ API 写 request。

## 4. dynamic 精确 hook 清单

| # | 目标 | 动作/过滤 |
|---|---|---|
| 1 | **block invoke base+0xcdbff90** | onEnter dump req/allHTTPHeaderFields/HTTPMethod/URL；在 0x10cdc0528（dictionaryWithDictionary:）后 dump 原 headers；在 **0x10cdc0574（setObject:forKey:）** dump key('x-bdms-payload')/value；onLeave dump req headers（看是否出现三头/新头） |
| 2 | **0x10cdd04d8 / 0x10cd7c958 入口** | dump x0..x3（含 x25=可变 headers dict）、返回；此处是写回/处理主入口 |
| 3 | **0x10cd7c20c 入口** | dump w1/x2/x3 栈结构（parse 输入） |
| 4 | **runRequestFilterWithoutLock 0x1096b130c**（=env） | 3 个 blr 处 dump filter 对象 block、x1=context/request；确认 MSSDK block 被调用 |
| 5 | **B1 invoke 0x10cdb9218** | onEnter/onLeave；与 1/2 时间对齐，判断 B1 是否在 block 内（经 CFF 间接）触发 |
| 6 | C++ `_form` map 对比（task-100 的 0x109671e24） | 若 block 后 request 的 C++ map 出现三头而 ObjC headers 无 → 直写 C++ 旁路 |
| 7 | 过滤/对拍 | x-bdms-payload 值、三头名/长度 26/36/48/52/942-1182；与 probe22/23 真值对拍 |
| 8 | 枚举其它 filter blocks | manager.requestFilters 数组逐项 dump requestFilterName/block；同链路里找三头 block（若 0x10cdbff90 只做 payload） |

## 5. 未解/边界
- 0x10cdbff90 内 x25 可变 header dict 的最终写回调用（0x10cdd04d8/0x10cd7c958 的精确参数语义）需动态确认。
- 三头生成/写入可能在另一 filter block（同数组）或 CFF 深层；下一步：hook withoutLock（0x1096b130c）的三个 blr 枚举所有 filter block 的调用顺序与 block 指针，再逐个 hook。
- B1 invoke 0x10cdb9218 在 block 内未直接出现（仅 CFF 深层可能出现）。

## 6. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_mb_scan.py
# 输出 devirt/sign_core/mssdk_block/mb_scan.json
#   含 block 739 insns/调用表/sels/常量、CFF 入口段、runWithoutLock IMP 解析（0x1096b130c）
```
