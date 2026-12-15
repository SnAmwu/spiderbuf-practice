# Header API 签名/布局与三头注入关系（task-93）

> 材料：main Mach-O、task-92 的 header 路径与 thunk；0x10d4e5788 / 0x10d4e55cc / 0x10d307ea8 / 0x10d254850 全函数反汇编。
> 产出：`devirt/sign_core/header_api/ha_scan.json`；脚本 `scripts/vm_ha_scan.py`。纯离线。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **这 4 个函数不是「header name→value setter」**：分别是 **callback 包装/生命周期（0x10d4e5788）、删除析构（0x10d4e55cc）、7B 模哈希（0x10d307ea8）、vector/迭代器 helper（0x10d254850）** |
| 2 | **静态调用者全在 TTNet 区（0x10d3–0x10d5），App 网络层（0x1095–0x1099）无直接 caller**；App 路径只经 thunk（0x10d4e48d8/0x10d4e4a6c/0x10d35f9d4）进入 |
| 3 | 无 CFF（0x10cc–0x10cf）/FarmHash（0x10d10f4f8）引用、无 0x407 类 ID 常量 → **三头文本值不在这 4 个函数的参数中直接构造/写入** |
| 4 | **0x10d307ea8 = 7 字节模哈希**：`h=0; for i in 0..6: h=(h*31 + sign_extend(s[i])) mod 0x0839C501; return h`（常量 0x0839C501）。**不是 CRC16/CRC32，也与 Gorgon(20B)/Medusa(942B) 校验无关**；6 个调用者均为 TTNet 统计/事件类函数（0x10d35f9e8→thunk、0x10d38de14、0x10d38e574、0x10d3e1dec、0x10d3ec4d4、0x10d54ed74） |
| 5 | **真正的三头文本写入点仍在 TTNet request build 内联路径**（非这 4 个 helper）；下一步应追 `0x10d4e70b4`（0x10d4e5788 的 tail 目标）与 `0x10d4e47b4` 的上层调用者，以及 header 路径里内联的 map 写入 |

## 1. 签名表 / 伪代码

| VA | 大小 | 参数（x0..x2） | 语义 | 返回 |
|---|---|---|---|---|
| **0x10d4e5788** | 32B | x0=obj, x1=a1, x2=a2 | `x21=obj; x20=a1; x19=a2; call 0x10d4e55c8（=b 0x10a3da200，运行时/ObjC helper）; tail 0x10d4e70cc→0x10d4e70b4(obj+0x20, a1, a2)` → **callback/对象包装调用**（非 map 写） | 0x10d4e70b4 的返回 |
| **0x10d4e55cc** | 36B | x0=obj | `x19=obj; 0x10d4e4b10(obj, 0); b 0x107c79b08` → **删除析构（dtor+free）** | void |
| **0x10d307ea8** | 160B | x0=ptr（7B 数据，ldrsb 有符号读取） | 模哈希（见 §2） | u32 |
| **0x10d254850** | 64B | x0?/x20,x21,x22（caller 已置） | 0x30 步长遍历 + `cmp x22,[x21+8]`；tail `b 0x107c77d5c` → **vector/find 或插入 helper** | x0=x20 结果 |

- `0x10d4e5788` 的 tail 目标 `0x10d4e70cc` 是 4B thunk（`b 0x10d4e70b4`）；`0x10d4e70b4` 是 **下一步关键**（obj+0x20, a1, a2 的真实处理，可能是请求回调/字段写入）。
- `0x10d4e55c8` = `b 0x10a3da200`（main 低区运行时 helper，疑似 ObjC/Swift runtime 函数）。
- 0x10d307ea8 调用链：header 路径 thunk 0x10d35f9d4 先做参数重排（x3=x2; x2=x1; x1=x0; w0=0）→ 0x10d35f9e8（104B）→ 0x10d307ea8（对 7 字节做模哈希）。

## 2. 0x10d307ea8 逐指令公式（已验证）

```
h = 0
for i in 0..6:
    h = h*31 + sign_extend_8(s[i])        // lsl w9,w8,#5; sub w8,w9,w8 → h*31
    h = h mod 0x0839C501                 // udiv/msub 序列
return h (w0)
```
- 常量：0x0839C501（w9=0xc501 | 0x839<<16）。
- 判定：**7 字节模哈希（类似 Java hashCode mod prime）**；不读大 buffer、不产生 52hex/48b64/942B，与三头校验/编码无关。用途最可能是 TTNet 统计/事件字段（6 个调用者均为统计相关大函数）。

## 3. 调用点（静态，App 网络层过滤）

| API | 调用者（region main_text 0x10d3–0x10d5） | App 网络层直接 caller |
|---|---|---|
| 0x10d4e5788 | 0x10d4e47b4（thunk 链起点） | 无（经 0x10d4e48d8 thunk ← header 路径 0x109671708/0x109663814） |
| 0x10d4e55cc | 0x10d4e4674、0x10d4e47dc、0x10d4e4a3c、0x10d4e4a70 | 无 |
| 0x10d307ea8 | 0x10d35f9e8、0x10d38de14、0x10d38e574、0x10d3e1dec、0x10d3ec4d4、0x10d54ed74 | 无（0x10d35f9e8 由 thunk 0x10d35f9d4 从 header 路径调用） |
| 0x10d254850 | 0x10d136740、0x10d254800 | 无 |

- 过滤结果：**appnet direct callers = 0**；App 层只通过 thunk 转入。
- name/value 来源：这些 helper 的 x1/x2 来自 thunk 透传（0x10d4e48d8/0x10d4e4a6c/0x10d35f9d4 的参数），需在 header 路径 0x109671708 的调用点前 dump（task-66 已给位置）。

## 4. header 名/ID/hash 引用检查
- 4 个函数内：**无** x-gorgon 等字符串常量引用、**无** 0x407 类 8B ID 常量、**无** FarmHash 0x10d10f4f8 调用。
- 7B 模哈希与 8B key/FarmHash 不同 → 三头 key/value 不在此。

## 5. 与三头注入的关系判定
- **三头文本不经过这 4 个 helper 的参数**：它们是请求对象生命周期、7B 统计哈希、vector 操作。
- 真正的 name→value header map 写入应在 **TTNet request build 的内联代码**：
  - 候选 1：`0x10d4e70b4`（0x10d4e5788 tail 真实目标，obj+0x20/a1/a2）——下一步反汇编重点；
  - 候选 2：`0x10d4e47b4` 上游（header 路径 thunk 目标）及 0x109671708 内的内联 map 写；
  - 候选 3：task-75 的 map 容器（bucket/节点）写入者（0x10d254800 系列只是 helper）。

## 6. dynamic 精确 hook 清单（设备恢复后）

| # | 目标 | 动作/过滤 |
|---|---|---|
| 1 | header 路径调用点 0x1096717d8 区域（0x109671708 内） | dump x0/x1/x2 与 `[task request] allHTTPHeaderFields`；找到传入的 map/字符串对 |
| 2 | thunk 0x10d4e48d8 / 0x10d4e4a6c / 0x10d35f9d4（及真实 0x10d4e47b4 / 0x10d4e4a3c / 0x10d35f9e8） | dump x0..x3（x1/x2 为透传参数）；过滤 value 长度 26/36/52/48/942 或 base64/hex |
| 3 | **0x10d4e70b4**（tail 真实目标） | dump (x0=obj+0x20, x1, x2)、返回；判断是否 map/字段写入 |
| 4 | 0x10d4e47b4 入口 | 保存/打印入参，回溯 0x10d4e48d8 的调用者（header 路径） |
| 5 | 7B 哈希 0x10d307ea8 | dump x0 的 7 字节（name? 前缀?）与结果，确认用途（统计 vs header） |
| 6 | context/filter 侧（task-92 已给） | env 0x1096b130c 3 个 blr / B1 invoke / context dump |
| 7 | 过滤 | 仅记录含 8404/3zt/b64 长串或长度匹配的 value；与 probe22/23 真值对拍 |

## 7. 未解/边界
- 三头文本真实写入点仍未静态定位；本任务否证这 4 个 helper 为 setter。
- 下一步：反汇编 `0x10d4e70b4` + `0x10d4e47dc`/`0x10d4e4a70`（生命周期链）与 header 路径调用点参数来源；设备恢复后按 §6 hook。

## 8. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_ha_scan.py
# 输出 devirt/sign_core/header_api/ha_scan.json（4 函数全反汇编/callees/callers/7B 哈希公式）
```
