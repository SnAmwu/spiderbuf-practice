# header 写入调用者静态分析（task-60）

> 材料：main Mach-O（VA=fileoff+0x100000000）+ probe29 定位（0x1096782ec 230 次、0x10d30c508 43 次、栈帧列表）。
> 产出：`devirt/sign_core/header_write2/{hw2_analysis.json, hw2_disasm.txt}`；脚本 `scripts/vm_hw2_static.py`。纯静态。

## 0. 结论摘要

| # | 结论 |
|---|---|
| 1 | **0x1096782ec = `-[TTHttpTaskChromium headerBlock]` getter**（12B，直接返回 ivar/block）。无静态 BL caller → 230 次调用全部经 objc_msgSend 动态派发；它是**请求创建/头回调路径上取 block 的入口**，本身不是写入循环 |
| 2 | 两个"caller"实为 **block/回调所在函数内的返回地址**：`0x1096725c0 ∈ 0x109671708`（5980B，TTHttpTaskChromium.mm / `CreateURLFetcherOnNetThread` 路径），`0x1096639f8 / 0x109663838 ∈ 0x109663814`（1200B，头回调路径：先 `[a0 headerBlock]`，再 `isUserSpecifiedHeaderCallbackExist`/`recvHeaderTimeout`，随后应用 block）。a0 对象 = **TTHttpTaskChromium 实例**（具备 request/headerBlock/isUserSpecifiedHeaderCallbackExist 等 selector） |
| 3 | **0x10d30c508 是 TTNet 头名列表构建器**（840B）：通过 0x10d30c3f0 依次 push 36 个字符串到 list（`x-bd-client-key/x-bd-kmsv/x-common-params-v2/x-ss-stub/x-tt-trace-id…`，末尾为 **`x-khronos → x-gorgon → x-ladon → x-tython → x-argus`**），0x10d30c41c 收尾。与 probe29 a0 内小写头名列表一致 → 该 list 被存入 TTHttpTaskChromium，headerBlock 按名单从运行时 map 取/写头值 |
| 4 | 0x10d30c508 被 43 次调用的 caller：`0x10d30bf18 ∈ 0x10d30bed0`（1312B），其上级 caller 为 `0x10d30b640`；函数内还调 0x10d2555a8/0x10d310ee0 → 典型的「构建头名集合 + 遍历/组装」流程 |
| 5 | **值来源**：x-gorgon/X-Medusa/X-Helios 的**值不在 TTNet main binary 的静态实现中**——TTNet 侧只有「头名列表 + headerBlock 框架」；具体值由 headerBlock 回调从**运行时 map/配置表**注入（生成算法在 MSSDK CFF/运行期表，静态无 hash/编码实现） |

## 1. 结构/偏移与伪代码

### 1.1 a0 对象布局（TTHttpTaskChromium）
静态无法直接给 C 结构体偏移，但由 selector 访问可确认字段：
| 字段 | 访问方式 | 证据 |
|---|---|---|
| request | `[a0 request]` sel `request` | 0x109671764、0x109663… |
| headerBlock | `[a0 headerBlock]` sel `headerBlock`（IMP 0x1096782ec） | 0x1096639f0-0x1096639fc |
| isUserSpecifiedHeaderCallbackExist | `[a0 isUserSpecifiedHeaderCallbackExist]` | 0x109663a14 |
| recvHeaderTimeout | `[a0 recvHeaderTimeout]` | 0x109663a2c |
| header 名列表 | ivar（probe29 观测到小写名列表） | 0x10d30c508 构建 → 存入 task |

### 1.2 伪代码（头写入路径）
```c
// block 应用点（0x109663814 内，0x1096639f0 附近）
id block = [task headerBlock];                    // 0x1096782ec getter
if (block && [task isUserSpecifiedHeaderCallbackExist]) {
    id req = [task request];                      // TTHttpRequestChromium
    // headerBlock 从 task 内的 name-list（0x10d30c508 构建）遍历：
    //   for (name in nameList) { value = runtimeMap[name]; [req setValue:value forHTTPHeaderField:name]; }
    block(req);                                   // 或 block(req, nameList, runtimeMap)
}
```
- 写入循环的**名单**来自 0x10d30c508 生成的小写 list（36 项，含 x-gorgon/x-khronos/x-ladon/x-tython/x-argus），**值**来自运行时 map（B1/MSSDK 提供），TTNet 只负责复制。

### 1.3 TTNet 头名列表构建（0x10d30c508）
```c
list = new std::list<std::string>();
for (const char* n : { "x-bd-client-key", "x-bd-lanusk", "x-bd-kmsv", "x-bd-lanusv",
                       "x-common-params-v2", "tt-cold-start", "tt-config-updated",
                       "tt-config-version", "tt-tnc-etag", "tt-tnc-canary", "x-ss-stub",
                       "x-ab-id", "x-tt-store-idc", ..., "x-tt-trace-id", "x-tt-trace-log",
                       "x-client-ip-v4", "x-tt-bp-v4", "transaction-id", "bypass-boe",
                       "x-tt-request-tag", "x-ss-tc", "x-ss-dp", "x-tt-bypass-dp",
                       "x-ss-req-ticket", "x-vc-bdturing-sdk-version",
                       "x-khronos", "x-gorgon", "x-ladon", "x-tython", "x-argus" })
    list->push_back(n);                           // 0x10d30c3f0
return list;                                      // 0x10d30c41c
```

## 2. 三头值写入/生成追查

- x-gorgon/X-Medusa/X-Helios 的**写入点**就在 headerBlock 应用路径（block 内 `[request setValue:forHTTPHeaderField:]`，值取自 runtime map）；list 中的名字用于挑选要复制的头。
- **main binary 无 TTNet 内部 hash/编码实现**：x-gorgon 值不是 TTNet 计算；列表末端 x-khronos/x-gorgon/x-ladon/x-tython/x-argus 说明这些值由外部（MSSDK B1 / 运行期表）填充。静态未找到 hash/encrypt 函数；值来源有两种可能：
  1. MSSDK B1 的 runtime 配置表（probe4/probe12/probe23 已证表结构）→ headerBlock 从 map 取；
  2. 生成函数在 MSSDK CFF/VM 中（静态不可读）→ 需动态在 headerBlock 应用前后 dump map。
- 候选 VA 表（供 hook/追溯）：
  | VA | 作用 |
  |---|---|
  | 0x1096782ec | headerBlock getter（block 入口） |
  | 0x1096725c0（func 0x109671708） | URL fetcher/请求创建路径内应用 headerBlock |
  | 0x1096639f8/0x109663838（func 0x109663814） | 头回调路径；block 应用点（0x1096639f0-0x109663a20） |
  | 0x10d30c508 / 0x10d30c3f0 / 0x10d30c41c | 头名 list 构建/添加/返回 |
  | 0x10d30bed0（0x10d30bf18）、0x10d30b640 | 列表构建调用链（43 次调用） |
  | 0x109678ec8 / 0x10967895c / 0x109678eb0 | TTHttpTaskChromium.mm 内辅助（日志/转换） |

## 3. 给 dynamic 的最小 hook 验证清单
1. hook **0x1096782ec**（headerBlock getter）：dump 返回值 block 指针 + 调用者（栈 0x1096725c0/0x1096639f8）→ 确认 block 被哪些路径应用。
2. 对返回 block 做 **invoke hook**（或 hook block invoke 入口）：dump 入参（task/request/runtime map）与 block 内部对 request 的 setValue 调用。
3. hook **0x1096639f0-0x109663a20** 区间：dump `[a0 request]` 的 allHTTPHeaderFields（应用前后差集）→ 得到最终 x-gorgon/x-medusa/x-helios 值来源。
4. hook **0x10d30c508**（或 0x10d30bed0 入口）：dump 生成的头名 list + 接收者对象；确认 list 存入 TTHttpTaskChromium 的偏移（配合 a0 dump +0x00..+0x400）。
5. 在 headerBlock 应用前后 dump runtime map（如 a0 内指针链）：定位 x-gorgon 值的生成/缓存指针 → 与 MSSDK CFF hook 对接。
6. 若需 TTNet hash 实现：对 x-gorgon 值写入时 dump 值 buffer 指针与调用栈，回溯到 MSSDK（预计 0x10cc-0x10ce/0x10cd-0x10d0 区）而非 TTNet 0x10d3 区。

## 4. 未解/边界
- a0 对象具体 C 偏移（request/headerBlock/list 的 ivar 偏移）未由静态确定（需 ObjC ivar 表或动态 dump）。
- x-gorgon/X-Medusa/X-Helios 的实际值生成函数/哈希实现不在 main binary 的可静态定位段（MSSDK CFF/VM 或运行期表），需动态。
- 36 项头名 list 的消费方未完全展开（0x10d30bed0 的后续流程 0x10d2555a8 未深挖）；但头名→写入框架已明确。

## 5. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_hw2_static.py
# 输出 devirt/sign_core/header_write2/hw2_analysis.json（目标函数/头名列表/caller 链/值来源结论/hook 清单）
# 反汇编：devirt/sign_core/header_write2/hw2_disasm.txt
```
