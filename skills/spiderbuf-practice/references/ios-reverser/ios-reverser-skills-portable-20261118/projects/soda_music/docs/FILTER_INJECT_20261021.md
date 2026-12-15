# Filter → TTNet header map 注入链（task-92）

> 材料：main Mach-O、env 0x1096b130c（1404B）反汇编、task-66/75 的 header 路径与 thunk 数据。
> 产出：`devirt/sign_core/filter_inject/fi_scan.json`；脚本 `scripts/vm_fi_scan.py`。纯离线。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **env 0x1096b130c（1404B）= request filter 流水线**：内部有 **3 个枚举循环**（NSFastEnumeration 内部 helper 0x107c440a4/0x107c440b0/0x107c440f8），对每个 filter 对象执行 `ldr x8,[obj+0x10]; mov x1,x23(ctx); blr x8`（3 处 blr：**0x1096b1484 / 0x1096b15b8 / 0x1096b178c**） |
| 2 | **context 对象**：`x23` 在 0x1096b1344 由 `0x107c440a4` 返回值创建，随后作为 x1 传给所有 filter 回调；env 本身**不写 header map**（只调用 filter） |
| 3 | env **无静态 caller**（0）→ 通过函数指针/CoreFoundation 枚举回调注册调用（与 filter 注册机制一致）；周围 0x1096b129c 为注册/包装层 |
| 4 | filter 之后，**TTNet request 构建路径**负责把 context/request 的头写入 C++ header map：headerBlock 路径 0x109671708/0x109663814 读取 `allHTTPHeaderFields`，经 TTNet thunk（0x10d4e48d8/0x10d4e4a6c/0x10d35f9d4）调用真实 header API |
| 5 | **thunk 解析（真实函数）**：0x10d4e47b4→**0x10d4e5788**（32B，request/context 字段处理）；0x10d4e4a3c→**0x10d4e55cc**（36B，调用 0x10d4e4b10 + 析构 0x107c79b08）；0x10d35f9e8→**0x10d307ea8**（160B，算术循环 + 常量 0xc501，疑似 CRC/校验类 header 处理）；0x10d254800→**0x10d254850**（64B，0x10d2558f0/0x10d255868 字符串/hash helper） |
| 6 | 三头值来源链：**B1 invoke 0x10cdb9218（filter 回调）→ 写 context（x23，字段/子 map）→ TTNet request 构建读 context/request → header API（0x10d4e5788/0x10d4e55cc/0x10d307ea8 等）→ C++ header map**；env 只是调度器，具体 map 写入在 TTNet 侧 |

## 1. env 0x1096b130c 结构（3 个 filter 循环）

```
env(arg0..arg4):
  x20 = arg4; x23 = create_context()              ; 0x1096b1344 (0x107c440a4 返回值)
  ; --- 循环1：phase1 filter 集合 ---
  n = countByEnumerating(collection1, state)      ; 0x107c440f8
  for each obj in collection1:                    ; NSFastEnumeration
      fn = [obj+0x10]; x1 = x23; blr fn           ; ← blr 0x1096b1484（phase1）
  ; --- 循环2（主循环，LR=0x1096b15bc 的 B1 invoke 在此） ---
  for each obj in collection2:
      fn = [obj+0x10]; x1 = x23; blr fn           ; ← blr 0x1096b15b8（B1 invoke 0x10cdb9218）
  ; --- 循环3：phase3 filter 集合 ---
  for each obj in collection3:
      fn = [obj+0x10]; x1 = x23; blr fn           ; ← blr 0x1096b178c
  after loops: 收尾/清理（0x1096b15c8..0x1096b15e0）
```
- filter 对象 = C++ 对象（字段 +0x10 = 回调函数指针）；context（x23）为共享可变对象，filter 通过它传递结果。
- env 无静态 caller → 由 CF/注册回调调用；注册链在 0x1096b129c 附近的包装函数（同区）。

## 2. TTNet header 写入 API（从 thunk 解析）

| thunk（header 路径调用） | 真实函数 | 大小 | 语义线索 |
|---|---|---|---|
| 0x10d4e48d8 → 0x10d4e47b4 → | **0x10d4e5788** | 32B | `x19/x20/x21 保存，call 0x10d4e55c8，tail 0x10d4e70cc`（request/context 字段处理） |
| 0x10d4e4a6c → 0x10d4e4a3c → | **0x10d4e55cc** | 36B | `0x10d4e4b10(x0, 0)` + 析构 0x107c79b08（对象/字符串清理） |
| 0x10d35f9d4 → 0x10d35f9e8 → | **0x10d307ea8** | 160B | 算术循环（add w8,w8,w9；常量 0xc501）→ **CRC/校验类 header 处理候选** |
| 0x10d254800 → | **0x10d254850** | 64B | `0x10d2558f0/0x10d255868` + tail 0x107c77d5c（字符串/hash helper） |

- 调用链（静态）：App 网络层 headerBlock 路径（0x109671708/0x109663814 内的 0x10d4e48d8/0x10d4e4a6c/0x10d35f9d4）→ thunk → 上述真实函数 → TTNet request header map 操作（std::map/字段写入，见 task-75 的 map 布局）。
- appnet 直接调用者扫描为 0（因中间隔 thunk）；调用来自 0x109671708/0x109663814 路径，这两个函数由 TTHttpTaskChromium 请求创建/头回调触发（task-66/75）。

## 3. 注入伪代码（filter→header）

```c
// Phase A: App 层 request filters（env 0x1096b130c）
ctx = create_request_context();                 // x23 @0x1096b1344
for (phase in [filters1, filters2, filters3])   // 3 个 blr 循环
    for (f in phase) f->callback(ctx);          // [f+0x10](ctx)，B1 invoke 在 filters2 中

// Phase B: TTNet request 构建（C++）
- (void)createURLFetcherOnNetThread {           // 0x109671708（5980B）
    req = [task request];
    hdrs = [req allHTTPHeaderFields];            // 读取 request 头
    // 遍历 hdrs / context map，经 thunk 调 TTNet header API：
    //   0x10d4e5788 / 0x10d4e55cc / 0x10d307ea8 → 写入 C++ header map（std::map name→value）
}
- (void)headerCallbackPath {                     // 0x109663814（1200B）
    block = [task headerBlock];
    if ([task isUserSpecifiedHeaderCallbackExist]) block(req);   // 用户/安全 header block
}
```
- **value 来源**：B1 invoke（0x10cdb9218，filter 回调）把三头值写入 context（x23）；TTNet 构建 request 时从 context/request 读取，经 header API 写入 C++ map。
- **三头文本注入点**：Phase B 的 header API 参数（name,value）处；静态无法确定具体 name→value（值在运行期 context 中），需动态。

## 4. dynamic hook 清单（设备恢复后）

| # | 目标 | 动作/过滤 |
|---|---|---|
| 1 | **env 0x1096b130c 入口**（base+0x96b130c） | dump x0..x4、LR；记录调用来源（CF 回调注册/上层） |
| 2 | **blr 0x1096b1484/0x1096b15b8/0x1096b178c** | onEnter dump `x0=filter 对象`、`[x0+0x10]=回调`、`x1=x23=context`；过滤：x0 位于堆/镜像、[x0+0x10] 指向 __TEXT |
| 3 | **filter 回调 B1 invoke 0x10cdb9218** | onEnter/onLeave dump 入参（尤 x1=context）与返回/写入 context 的字段；PAC 处理见 task-88 |
| 4 | **循环结束后 0x1096b15c8..0x1096b15dc** | dump context(x23) 对象 +0x00..+0x200（含子 map/字符串指针）；寻找 x-gorgon/helios/medusa 文本（52hex/48b64/长 b64） |
| 5 | **header API 真实函数 0x10d4e5788 / 0x10d4e55cc / 0x10d307ea8 / 0x10d254850** | onEnter dump 参数（name/value 指针+长度、map 对象）；这些是 map 写入点，三头文本应在此出现 |
| 6 | headerBlock 路径 **0x109671708/0x109663814** | dump `[task request] allHTTPHeaderFields` 与 request/task +0x400（找 map 偏移，task-75 布局） |
| 7 | 过滤条件 | 仅记录 value 长度 26/36/52/48/942-1182 或前缀 `8404`/base64 可打印；与 probe23/probe22 真值对拍 |

## 5. 边界的说明
- env 本身不写 header map（纯 filter 调度）；map 写入在 TTNet 侧（真实 header API）。
- header API 的 name/value 参数在运行期由 request/context 提供；静态只能定位到调用框架与真实函数，值需动态抓取。
- **0x10d307ea8（CRC 常量 0xc501 循环）** 值得关注：可能是 header 校验/编码的一环，设备恢复后优先 dump 其输入输出。

## 6. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_fi_scan.py
# 输出 devirt/sign_core/filter_inject/fi_scan.json
#   含 env 全函数反汇编、3 处 blr、3 个循环上下文、thunk 解析、周边栈函数
```
