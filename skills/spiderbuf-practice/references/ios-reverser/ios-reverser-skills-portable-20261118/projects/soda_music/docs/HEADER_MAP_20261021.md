# TTNet header map 真实写入点（task-94）

> 材料：main Mach-O、task-93 的 helper 链、header 路径 0x109671708 全反汇编。
> 产出：`devirt/sign_core/header_map/hm_scan.json`；脚本 `scripts/vm_hm_scan.py`。纯离线。

## 0. 核心结论（找到真实写入点）

| # | 结论 |
|---|---|
| 1 | **真实 header map 写入点 = 0x109671e10–0x109671e24（0x109671708 内）**：迭代 `[request allHTTPHeaderFields]` 的 NSDictionary，对每个 (key,value) 用 0x10d193f98 转成两个 `std::string`（sp+0xc8/sp+0xb0），再经 **request 对象 vtable 槽 +0x68 的虚方法**写入 C++ header map：`x20 = *(u64*)(*(u64*)(sp+0x70)+0x28); fn=[x20][0x68]; fn(x20, &name, &value)` |
| 2 | name/value 来源：**request 的 allHTTPHeaderFields（NSDictionary）**；key=NSString（x21），value=`[dict valueForKey:key]` 经 `stringWithFormat:"%@"`（x25）；0x109671d9c 处对 `x-bd-content-encoding` 有特殊过滤 |
| 3 | request/map 对象偏移：`sp+0x70` = 函数入参 x21（self/task），**对象 = task+0x28**；其 vtable 槽 0x68 = **setHeader(name,value)** 虚方法 |
| 4 | 0x10d4e70b4（24B）= **对象初始化/清零**（stp q0,q0 @obj+0/0x20；strb wzr @0x40；str xzr @0x48；写 x0/x8）→ 不是 setter；它由 0x10d4e5788 以 `obj+0x20` 调用（初始化子对象 0x50B） |
| 5 | 0x10d4e47dc（252B）/0x10d4e4a70（160B）= **生命周期 wrappers**（调用 0x10d4e4b10、0x10d4e55cc 析构、0x10d4e7198 等；写 `[obj+0x18]` 标志字节）；0x10d4e55c8 = 4B thunk（`b 0x10a3da200` 运行时 helper）；均非 header setter |
| 6 | 三头注入链最终形态：**B1 filter/headerBlock 先把三头写入 request 的 ObjC headers（allHTTPHeaderFields）→ 0x109671708 循环逐项转 std::string → request 对象 vtable[0x68] setHeader → C++ header map**；本任务给出最终写入调用点 |

## 1. header 路径关键代码（0x109671708 内）

```
0x109671ce4  ldr x1,=sel 'allHTTPHeaderFields'
0x109671cf0  bl objc_msgSend([request allHTTPHeaderFields])   ; NSDictionary
0x109671d0c  sel 'countByEnumeratingWithState:objects:count:' ; NSFastEnumeration loop
  0x109671d74  key = dict_obj[i]                              ; NSString
  0x109671d94  if (key == 'x-bd-content-encoding' 特殊分支) ...
  0x109671db4  value = [dict valueForKey:key]
  0x109671ddc  value_str = [NSString stringWithFormat:@"%@", value]
  0x109671df0  x20 = *(u64*)(*(u64*)(sp+0x70) + 0x28)         ; request/map 对象（task+0x28）
  0x109671df8  std::string name  = convert(key)                ; 0x10d193f98 → sp+0xc8
  0x109671e04  std::string value = convert(value_str)          ; 0x10d193f98 → sp+0xb0
  0x109671e10  x8 = [x20]                                      ; vtable
  0x109671e14  x8 = [x8 + 0x68]                                ; slot 0x68 = setHeader
  0x109671e18  x1 = &name; x2 = &value
  0x109671e24  blr x8                                          ; ← 真实 header map 写入调用
```
- 0x10d193f98：NSString→std::string 转换（key/value 各调一次；结果在栈 sp+0xc8/sp+0xb0，std::string 24B 布局含 SSO）。
- task+0x28 = TTNet request（header map 持有者）；vtable 偏移 0x68。

## 2. 0x10d4e70b4 / 生命周期链判定

| VA | 大小 | 判定 |
|---|---|---|
| 0x10d4e70b4 | 24B | **对象初始化/清零**：`stp q0,q0,[x0]; stp q0,q0,[x0,#0x20]; strb wzr,[x0,#0x40]; str xzr,[x0,#0x48]; str x8,[x0]; str x8,[x0,#8]`（0x50B 结构） |
| 0x10d4e5788 | 32B | 包装：`0x10a3da200(obj,a1,a2)`（运行时 helper）+ `init(obj+0x20)`（0x10d4e70b4） |
| 0x10d4e47b4 | 40B | 调 0x10d4e5788/0x10d4e5770/0x10d4e47dc，尾 `b 0x107c79b18`（生命周期/注册） |
| 0x10d4e47dc | 252B | 生命周期 wrapper（alloc/release 类 0x10d4e49a8/49e0、0x10d4e55cc 析构、0x10d4e7280/ebc08…） |
| 0x10d4e4a70 | 160B | 生命周期 wrapper（0x10d4e46ec、0x10d4e55cc、0x10d4e7198、0x10e9964a8） |
| 0x10d4e55c8 | 4B | thunk `b 0x10a3da200`（运行时 helper） |

→ 这些是 **request 对象的创建/初始化/析构**，不是 name/value 写入。

## 3. 调用链（最终）

```
B1 filter / headerBlock（0x1096b130c 循环 / 0x109663814 block）
   → 把三头值写入 request 的 ObjC headers（NSMutableURLRequest）
   → 0x109671708: allHTTPHeaderFields 枚举
       → 0x10d193f98(key)→std::string, 0x10d193f98(value)→std::string
       → **request(task+0x28) vtable[0x68] = setHeader(name,value)**  ← C++ header map 写入
   → TTNet 发出请求时读取该 map
```
- **三头文本在 ObjC headers 阶段**（allHTTPHeaderFields 中可见）；本函数只做 ObjC→C++ 复制。
- 三头具体值来源仍是 filter/headerBlock 写入 ObjC request 的环节（静态未定位，需 dynamic hook）。

## 4. dynamic 精确 hook 清单（设备恢复后）

| # | 地址 | 动作/期望 |
|---|---|---|
| 1 | **0x109671e24**（blr x8） | onEnter dump `x0=x20(request 对象)`、`x8=setHeader target`、`x1=&name std::string`、`x2=&value std::string`；**std::string SSO 布局**：前 8B 为 ptr 或内联；读 len@+8、size@+16（LLVM libc++ 布局：ptr@0,size@8,cap/flags@16；SSO 时数据内联）。过滤 value 长度 26/36/48/52/942 或前缀 8404/3zt/b64 |
| 2 | 0x109671e10/0x109671df0 | dump x20 来源：确认 x20=*(u64*)(*(u64*)(sp+0x70)+0x28)、sp+0x70=task |
| 3 | 0x109671ce4（allHTTPHeaderFields 调用后） | dump NSDictionary（含三头 key/value 的 NSString 对象）；直接看三头文本是否已存在 |
| 4 | 0x10d193f98 | dump 输入 NSString 与输出 std::string（确认转换） |
| 5 | setHeader target（vtable[0x68]，运行时取） | hook 该真实函数：dump map 对象、name/value；即 C++ header map 写入点 |
| 6 | 上游 filter/headerBlock（task-92 清单） | 定位三头写入 ObjC headers 的调用（allHTTPHeaderFields 之前的 set 调用） |

## 5. 与三头的关系判定
- **最终 map 写入点已找到**（request vtable[0x68] setHeader），但三头文本在**更早的 ObjC headers 阶段**已存在（由 filter/headerBlock 写入）。
- 三头值来源仍指向 filter/headerBlock 路径（B1 invoke 0x10cdb9218 + headerBlock 0x109663814/0x109671708 之前的部分），需 dynamic 在 0x109671ce4 后 dump dict + 在 setValue:forHTTPHeaderField: 类调用处抓三头。

## 6. 未解/边界
- setHeader 虚方法真实 VA（vtable 0x68 槽，运行期）；需动态 dump [x20] vtable 再静态反汇编。
- 三头写入 ObjC headers 的上游调用点（filter→headerBlock）仍需 dynamic。
- x-bd-content-encoding 特殊分支（0x109671d9c）行为未展开（可能过滤/特殊处理该 header）。

## 7. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_hm_scan.py
# 输出 devirt/sign_core/header_map/hm_scan.json
#   含 0x10d4e70b4/生命周期函数/header 路径 hot 区域/callee 图
```
