# provider vtable[0] target 复核：真 target = 0x10d161618（非 0x10dae1718）（task-82）

> 材料：probe41 `dynamic/nextprobe41/vtables/`（target 入口字节、32 项 vtable 目标列表）、main binary。
> 产出：`devirt/sign_core/provider_target/pt_scan.json`；脚本 `scripts/vm_pt_scan.py`。纯静态。

## 0. 核心结论（重要修正）

| # | 结论 |
|---|---|
| 1 | **0x10dae1718 不是真 target**：probe41 抓到的 `target_entry_10dae1718.hex` 前 32 字节在 main binary 中**唯一命中 0x10d161618**（512 字节逐字节匹配）→ **真实静态目标 = 0x10d161618**；0x10dae1718 是 PAC strip 结果偏差（差 0x980100） |
| 2 | 0x10d161618 属于函数/闭包区间 **0x10d16156c–0x10d16169c（304B）**，代码形态=**Swift 闭包/continuation**：`bl 0x10d16714c → add x1,sp,#8 → mov x0,x21 → bl 0x10d1614c8 → add x0,sp,#8 → bl 0x10d1671b0 → str x22,[sp] → bl 0x10d15afc0 → ... → ldr x8,[x0]; ldr x8,[x8,#8]; blr x8`（Swift retain/release/Dispatch 模式），无 26B/36B/942B 输出证据 |
| 3 | **vtable 32 项 = Swift 类/协议 witness 表**（非 C++ provider）：entries 4/5/6 引用 `$ss6HasherV8_combineyySuF`、`$sSqMa`、`$sSDyq_Sgxcig` 等 Swift 符号；9–15 指向 0x10f4/0x10f8/0x10fd/0x10f3 区（Swift 协议 witness/thunk）；26–31 全为 `0x1fec6eabc`（dyld shared cache stub，系统函数） |
| 4 | **无 MSSDK/CFF/哈希调用**：0x10d161618 闭包与 vtable 各方法均未见调 0x10cc00000–0x10cf00000（MSSDK CFF）或 0x10d10f4f8（CityHash64）→ 不是三头生成器；probe 的 "provider" 对象很可能是 **Swift Hashable/Equatable 结构**（BDPScanCode 结果类），非 B1 provider |
| 5 | vtable[0] 方法语义（按真 target）：Swift 闭包调度（异步/回调），与 header 生成链无关；三头生成 provider 需另找（不是本对象） |

## 1. 目标复核证据

### 1.1 字节匹配
- probe41 `target_entry_10dae1718.hex`（512B）头部：`cd160094 e1230091 e00315aa a9ffff97 e0230091 e1160094 f60300f9 e1030091 …`
- 在 main binary 中搜索该 32B：**唯一命中 0x10d161618**；后续 512B 完全一致（`vm_pt_scan.py` 可复现）。
- 偏移差：0x10dae1718 − 0x10d161618 = **0x980100** → probe41 的 strip 结果带偏差（PAC/修饰位处理），真 target 为 0x10d161618。

### 1.2 0x10d161618 反汇编（静态）
```
0x10d161618 bl #0x10d16714c
0x10d16161c add x1, sp, #8
0x10d161620 mov x0, x21
0x10d161624 bl #0x10d1614c8
0x10d161628 add x0, sp, #8
0x10d16162c bl #0x10d1671b0
0x10d161630 str x22, [sp]
0x10d161634 mov x1, sp
0x10d161638 mov x0, x19
0x10d16163c bl #0x10d15afc0
0x10d161640 ldr x0, [sp]; str xzr, [sp]
0x10d161648 cbz x0, ...
0x10d16164c ldr x8, [x0]; ldr x8, [x8, #8]; blr x8     ; Swift release/witness 调用
...
```
- 函数属性：Swift 闭包/continuation（调用 Swift 运行时/Dispatch，无大 buffer 写入、无 26/36/942 尺寸常量、无 hex/base64 表引用）。
- 所属区间 0x10d16156c–0x10d16169c（304B，函数起点未包含该闭包入口 → LC_FUNCTION_STARTS 不包含闭包 stub，解释了为何 0x10dae1718 反汇编"落在函数中部"）。

## 2. vtable 32 项分析（probe41 列表）

| idx | target | 类型 | 说明 |
|---|---|---|---|
| 0 | 0x10dae1718（错，真 0x10d161618） | Swift 闭包 | 见 §1.2 |
| 1 | 0x10dae1700 | thunk | 4B `b #0x10dae169c`（跳转） |
| 2 | 0x10dae1704 | method 起点 | 另一方法 prologue |
| 3 | 0x10daedad0 | method（1024B） | Swift 方法（allocObject 等） |
| 4 | 0x10dae1aac | thunk | `$ss6HasherV8_combineyySuF`（Swift Hasher） |
| 5 | 0x10dae19b0 | method | `$sSqMa`/`$sSDyq_Sgxcig`（Optional/Dictionary witness） |
| 6 | 0x10dae18a0 | method | 同上 |
| 7 | 0x10dae17d8 | method | 同区方法 |
| 8 | 0x10dae1b6c | tiny（44B） | thunk |
| 9–15 | 0x10f479650/0x10f8cfa7e/0x10fd94f1d/0x10f3709ef/0x10f4138d0/0x10f8b9618/0x10fd94f27 | Swift 协议 witness/thunk | 在 0x10f… 区（Swift 标准库/协议） |
| 18–21 | 0x10dae653c/6594/6674/66a8 | method | Swift 类方法 |
| 24–25 | 0x10dae72d0/72d4 | tiny | thunk |
| 26–31 | 0x1fec6eabc | system | dyld shared cache stub（如 memcpy/swift runtime） |

- 结论：该表是 **Swift 类/协议 vtable（Hashable/Equatable/Optional/Dictionary witness）**，不是 C++ provider vtable；**不能产出 26B/36B/942B 三头值**。

## 3. MSSDK/CFF/hash 调用检查
- 0x10d161618 闭包与 vtable 各 method：**无** 0x10cc00000–0x10cf00000（MSSDK CFF）调用、**无** 0x10d10f4f8（CityHash64）调用、无 hex/base64 表引用。
- → 该对象/表与三头生成链无静态关联；probe39/40/41 的 "provider" 对象可能被误标（实际为 Swift 结果/闭包对象，如 BDPScanCode 相关）。

## 4. 三头真值验证方案（probe23/probe22）
- 现有真值：Gorgon `8404e00c28009039fc820eaf36c06c14774ca706d536e0cacb91`（probe23）、Helios `B1u6TzSbJ2p8De42htVeSmUyLYogUHpA3kuwfkdERppUaM6M`、Medusa 1256ch→942B（probe22）。
- 验证思路：
  1. **不再从 Swift 闭包/vtable 找生成器**；回到 B1 invoke/context_register 链路（task-66/72/75/76 的 hook 清单）。
  2. 在 probe 中给 0x10d16d9f4 的 **真 target** 做字节级匹配：先 dump 目标前 32B → 在 main binary 二分命中 → 得真实 VA（本次方法可复用：0x10dae1718→0x10d161618）。
  3. 对所有 vtable 项同样做字节匹配复核（probe41 列表中的 0x10dae1718 已纠正；其余 1/2/7 等相邻值也可能偏移）。
  4. 对 0x10d16156c 区间查 **谁把 0x10d161618 作为闭包指针传入**（Swift 闭包捕获列表含 context/请求对象），可能仍有价值（闭包捕获 provider？）。
- PAC strip 正确方案：`p & 0x0000FFFFFFFFFFFF` 后若不在 __TEXT（0x100000000–0x110000000）或字节不匹配，则尝试 **减去 0x980100 类偏差/按 0x1000 对齐扫描**，并用「前 32B 在 main binary 唯一命中」作为最终仲裁。

## 5. dynamic 清单
1. 重新抓 0x10d16d9f4 的 x0/[x0] 原始 8B，用字节匹配方法求出真 target VA（不要仅信 strip 数值）。
2. 对 vtable 项逐个字节匹配（probe41 已抓 256B/项）。
3. 若真 target 仍为 Swift 闭包 → 说明 probe 的 provider 对象不是三头 provider；需重新定位（TLS 对象/TTNet filter block 的其它 vtable）。
4. 回到 task-76 的 context_register/hook 链与 probe32/33 真值对拍，寻找真正 header 文本写入点。
5. 若需验证 0x10d16156c 闭包：dump 其捕获对象（x19/x20/x21 来自 caller 帧），判断是否含请求 context；与 12 头名/三头值对拍。

## 6. 未解/边界
- 0x10dae1718 为 PAC strip 偏差值；真 target 0x10d161618（字节级确认）。
- vtable 32 项为 Swift 协议/类 witness 表（Hasher/Optional/Dictionary），非三头生成器。
- 三头生成 provider 仍未定位；probe 的 provider 对象可能误标（Swift 对象），需按 §5 重定位。
- probe23/probe22 真值可用于后续任何 hook 点对拍（52hex/48b64/1256b64）。

## 7. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_pt_scan.py
# 输出 devirt/sign_core/provider_target/pt_scan.json（目标反汇编/vtable 32 项/字节匹配结论）
# 字节匹配人工复核：target_entry_10dae1718.hex 前32B → 唯一命中 0x10d161618
```
