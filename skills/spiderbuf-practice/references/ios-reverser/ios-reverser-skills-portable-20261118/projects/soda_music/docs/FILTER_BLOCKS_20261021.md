# 全量 filter block 注册枚举（task-105）

> 材料：selref 全 xref（17 个 selector slot/61 调用点）、注册点 block literal 解析、全局 block 扫描。
> 产出：`devirt/sign_core/filter_blocks/fb_scan.json`；脚本 `scripts/vm_fb_scan.py`。纯离线。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **selector slot：17 个**（addRequestFilterBlock:/addResponseFilterBlock:/setRequestFilterBlock:/setResponseFilterBlock:/addFilter: 等）；**注册调用点 61 个**：main_text 51、appnet 7、mssdk 3 |
| 2 | 分布：addResponseFilterBlock: 21 main + 2 appnet + 2 mssdk；**addRequestFilterBlock: 11 main + 1 appnet + 1 mssdk**；setRequestFilterBlock: 10 main + 2 appnet；setResponseFilterBlock: 3 main + 2 appnet；addFilter: 6 main |
| 3 | **已确证静态 global block literal**（注册点关联 + literal 结构校验）：<br>• **0x1122ca038 → invoke 0x10cdbff90**（MSSDK 请求 filter，x-bdms-payload）<br>• 0x1122ca058 → invoke 0x10cdc0b1c（MSSDK 响应 filter）<br>• 0x1120be9f8 → invoke 0x109f04da8<br>• 0x1120bea18 → invoke 0x109f04e18<br>• 0x1120ebed8 → invoke 0x10a69a70c<br>• 0x11210eba8 → invoke 0x10ac3a65c<br>• 0x11210ebc8 → invoke 0x10ac3a740 |
| 4 | 其余注册点多为 **stack block**（运行期在栈上构造，仅 copy/dispose/签名，静态不可枚举 invoke）；因此「全部请求 filter block 的 invoke」需 **dynamic 枚举**（见 §3） |
| 5 | 全局 block 扫描启发式（flags/descriptor 校验）在 __objc_const 数据上仍有大量误报（11241 候选），**不能作为可靠清单**；可靠清单以「注册调用点关联」为准（目前 7 个） |
| 6 | 三头写入 block：在已确证 block 中 **0x10cdbff90 是 x-bdms-payload builder**（task-103），其余 6 个（0x109f04da8/0x109f04e18/0x10a69a70c/0x10ac3a65c/0x10ac3a740）尚未反汇编定性 → **下一步优先**（其中 0x10ac3a65c/0x10ac3a740 属 TTAccountNetworkFilter addFilter: 路径，0x10a69a70c 属 main 网络模块） |

## 1. 注册点 refs（61）关键样本

| sel | insn | func | region |
|---|---|---|---|
| addFilter: | 0x1003b553c | 0x1003b54a8 | main |
| addResponseFilterBlock: | 0x100708568 | 0x100707e7c | main |
| addRequestFilterBlock: | 0x100808124 | 0x1008080f0 | main |
| addResponseFilterBlock: | 0x100808154 | 0x1008080f0 | main |
| setRequestFilterBlock: | 0x100f25e50 | 0x100f25ce8 | main |
| setResponseFilterBlock: | 0x100f25e9c | 0x100f25ce8 | main |
| addRequestFilterBlock: | 0x103b4f40c | 0x103b4f210 | main |
| addRequestFilterBlock: | 0x10440bed8 | 0x10440bad0 | main |
| **addRequestFilterBlock: (MSSDK)** | **0x10cdbfe94** | **0x10cdbfd7c** | **mssdk** |
| addResponseFilterBlock: (MSSDK) | 0x10cdbfea8 | 0x10cdbfd7c | mssdk |

- 全部 61 条见 `fb_scan.json` 的 `refs`。

## 2. 已确证 global block 清单

| literal | invoke | flags | descriptor | 来源/sel |
|---|---|---|---|---|
| **0x1122ca038** | **0x10cdbff90** | 0x50000000 | 0x1122c9da0 | MSSDK addRequestFilterBlock:（0x10cdbfe94） |
| 0x1122ca058 | 0x10cdc0b1c | 0x50000000 | 0x1122c9de0 | MSSDK addResponseFilterBlock:（0x10cdbfea8） |
| 0x1120be9f8 | 0x109f04da8 | 0x50000000 | — | main 注册点 |
| 0x1120bea18 | 0x109f04e18 | 0x50000000 | — | main 注册点 |
| 0x1120ebed8 | 0x10a69a70c | 0x50000000 | — | main（setRequestFilterBlock: 0x10a69a4a0 附近） |
| 0x11210eba8 | 0x10ac3a65c | 0x50000000 | — | TTAccountNetworkFilter addFilter:（0x10ac3a470 附近） |
| 0x11210ebc8 | 0x10ac3a740 | 0x50000000 | — | TTAccountNetworkFilter addFilter: |

- block literal 布局：isa@0（文件 0=rebase）、flags@8、reserved@12、invoke@16、descriptor@24；global block 的 descriptor_3：reserved=0、size=0x20、signature（__TEXT）@0x10、layout=0。

## 3. dynamic 枚举方案（设备恢复后，最可靠）

1. **hook withoutLock 0x1096b130c 的 3 个 blr 点**（0x1096b1484/0x1096b15b8/0x1096b178c）：onEnter dump `x0=filter 对象`、`[x0+0x10]=block`、`x1=ctx/request`；把 block 指针与 invoke（读 block+0x10）记录成表 → 得到运行期全部 filter block（含 stack block）。
2. **hook addRequestFilterBlock:/addResponseFilterBlock:/setRequestFilterBlock:/addFilter: IMP**（0x10967f664/0x1096b01a4 等）：onEnter dump x2=block（读 flags/invoke/descriptor），记注册时机与来源（谁注册）。
3. **每 block 前/后 headers diff**：在 withoutLock 三个 blr 处，blr 前后对 request 做 allHTTPHeaderFields dump（或读 C++ `_form` map，task-100 hook 0x109671e24）；diff 出新出现的 key/值 → 判定哪个 block 写三头。
4. 对已确证 6 个非 MSSDK block 的 invoke（0x109f04da8/0x109f04e18/0x10a69a70c/0x10ac3a65c/0x10ac3a740）动态 dump 入参/调用（是否调 B1 invoke 0x10cdb9218/FarmHash/写 headers）。
5. 三头候选排序：**#1 MSSDK 0x10cdbff90**（已证 x-bdms-payload，三头可能性中等）；**#2 0x109f04e18/0x109f04da8**（main 网络相关）；**#3 0x10a69a70c（request filter block 设置路径）**；**#4 0x10ac3a65c/0x10ac3a740（TTAccountNetworkFilter）**；其余 stack block 由运行期枚举补充。

## 4. 未解/边界
- 全局 block 扫描启发式误报大，未形成完整静态清单；以注册点关联为准。
- 6 个非 MSSDK 已确证 block 的 invoke 尚未逐个反汇编定性（下一步）。
- stack block 无法静态枚举 invoke → 必须 dynamic（§3 的 1/2 项）。

## 5. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_fb_scan.py
# 输出 devirt/sign_core/filter_blocks/fb_scan.json
#   含 17 selector slots、61 注册 refs、literal 解析、invoke 反汇编语义、App filter 类方法
```
