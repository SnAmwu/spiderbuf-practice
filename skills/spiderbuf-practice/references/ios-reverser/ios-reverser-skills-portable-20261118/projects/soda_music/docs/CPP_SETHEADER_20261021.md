# request C++ vtable slot 0x68（setHeader）解析（task-100）

> 材料：main Mach-O、__objc_classlist 解析（TTHttpRequestChromium/TTHttpTaskChromium/TTReqFilterManager 的 ivar 表）、全 __text 的 `ldr xN,[xM,#0x68]; blr` 扫描、0x109671df0–e24 反汇编。
> 产出：`devirt/sign_core/cpp_setheader/cs_scan.json`；脚本 `scripts/vm_cs_scan.py`。纯离线。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **vtable 所有者 = TTHttpRequestChromium 的 `_form` 字段**（ivar 偏移 **0x28**）：写点 `x8=[sp+0x70](arg0)` → `x20=[x8+0x28]`（= `_form`，C++ 对象指针）→ `x8=[x20]`（vtable）→ `x8=[x8+0x68]`（slot 0x68）→ `blr x8` |
| 2 | 0x109671708 的 arg0 是 **TTHttpRequestChromium 实例**（其 ivar 0x28 = `_form`）；TTHttpTaskChromium 的 0x28 是 `_delayTimeMills`（标量），故非 task self |
| 3 | **TTHttpRequestChromium ivar 布局**（静态解析，38/17 项节选）：`_form@0x28`、`_urlString@0x30`、`_params@0x38`、`_requestQueryPriority@0x40`、`_method@0x50`、`_body@0x58`、`_allHTTPHeaders@0x60`、`_caseInsensitiveAllHTTPHeaders@0x68`、`_timeout@0x70` 等 |
| 4 | slot 0x68 = **`_form` 对象的 C++ 虚方法**（参数 `(this, std::string* name, std::string* value)`，由 0x109671df8/0x109671e04 的 0x10d193f98 转换结果准备）；静态无法直接得函数 VA（vtable 运行期构造/需运行期 dump `[_form]`） |
| 5 | **除 0x109671708 外未找到其它 `ldr [xN,#0x68]; blr` 静态调用者**（全 __text 扫描 0 命中；已排除 filter/MSSDK 直写该 slot 的静态路径）→ filter block 若直写 C++ map 需运行期确认，当前证据倾向 **三头先经 ObjC headers，再由本路径复制进 C++ map** |
| 6 | 若 filter/MSSDK 直接写 C++ map，动态可立即抓到：hook **0x109671e10 onLeave** 读 x8（slot 函数指针）；或 hook **0x109671e24** 的 x8；再用「前 32B 字节匹配」仲裁静态 VA |

## 1. 关键对象链（0x109671708 内）

```
0x1096717a8  str x21,[sp,#0x70]              ; arg0（TTHttpRequestChromium）
0x109671ce4  [arg0 allHTTPHeaderFields]       ; ObjC headers 字典（_allHTTPHeaders@0x60）
0x109671df0  x8 = [sp,#0x70]                  ; arg0
0x109671df4  x20 = [x8,#0x28]                 ; **TTHttpRequestChromium._form（C++ 对象）**
0x109671df8  name  = 0x10d193f98(key)         ; NSString→std::string（sp+0xc8）
0x109671e04  value = 0x10d193f98(value_str)   ; NSString→std::string（sp+0xb0）
0x109671e10  x8 = [x20]                       ; vtable
0x109671e14  x8 = [x8,#0x68]                  ; slot 0x68 = setHeader(this, name, value)
0x109671e18  x1=&name; x2=&value
0x109671e24  blr x8
```
- slot 公式：`target = *(u64*)(*(u64*)(*(u64*)(arg0+0x28)) + 0x68)`；`_form` 是 vtable 根。

## 2. TTHttpRequestChromium ivar 表（静态解析，class_va=0x115155a28）

| offset | name | 推断类型 |
|---|---|---|
| 0x08 | _pureRequest | BOOL/int |
| 0x09 | _enableCaseInsensitiveHeader | BOOL |
| 0x10 | _retryTimes | int |
| 0x18 | _retryHostPathCount | int |
| 0x20 | _lastRetryUrl | object |
| **0x28** | **_form** | **C++ 对象（vtable 拥有者）** |
| 0x30 | _urlString | NSString |
| 0x38 | _params | NSDictionary/NSData |
| 0x40 | _requestQueryPriority | int |
| 0x48 | _redirectRetryObjects | NSArray |
| 0x50 | _method | NSString |
| 0x58 | _body | NSData |
| 0x60 | _allHTTPHeaders | NSDictionary |
| 0x68 | _caseInsensitiveAllHTTPHeaders | NSMutableDictionary |
| 0x70 | _timeout | double |
| 0x78 | _retryHostList | NSArray |
| 0x80 | _retryPathList | NSArray |

- `_form` 是 C++ form/request 对象（含 vtable；slot 0x68 = setHeader）；`_allHTTPHeaders/_caseInsensitiveAllHTTPHeaders` 是 ObjC 层 header 字典（0x109671708 的复制源）。

## 3. setHeader 实现（静态推断，未直接定位 VA）

- 参数约定（由 0x109671df8–e18 准备）：`x0 = this(_form)`、`x1 = std::string* name`、`x2 = std::string* value`（libc++ std::string：ptr@0/size@8/cap@16，或 SSO）。
- 行为推断：`_form` 的 header map 插入（std::map/自定义 map，name/value 两个 std::string 键值）；返回值未用。
- 语义边界：这是 **ObjC headers → C++ map 的复制终点**，不是生成点（生成/编码已在 filter/MSSDK 侧，task-97 已证 App 无编码）。

## 4. 调用者扫描结果

| 扫描 | 方法 | 结果 |
|---|---|---|
| 全 __text `ldr xN,[xM,#0x68]` → 数条内 `blr xN` | capstone 线性 | 除 0x109671708 的 0x109671e10/e24 外 **无其它命中**（v2 修正掩码）；v1 粗扫命中为误码/非 0x68 指令，已弃用 |
| App 网络层/filter 区/MSSDK 区 | region 过滤 | **0**（MSSDK 0x10cc–0x10cf 无） |

- 结论：静态未发现 filter block/MSSDK 直接经该 C++ slot 写三头的路径；现有链路证据仍为 ObjC headers → C++ map 复制。运行期若存在，动态 hook 可直接验证（§5）。

## 5. dynamic 精确 hook 清单（设备恢复后）

| # | 目标 | 动作/过滤 |
|---|---|---|
| 1 | **0x109671e10（base+0x9671e10）onLeave** | 读 `x8` = slot 0x68 真实 target；同时读 `x20 = _form`；记录 target 是否落 main __TEXT |
| 2 | **0x109671e24（base+0x9671e24）onEnter** | 读 `x0=_form`、`x8=target`、`x1=&name`、`x2=&value`；按 std::string 布局 dump name/value（ptr@0/size@8/cap@16；SSO 时 ptr 指向自身内部缓冲，先读 ptr+size 再安全读取） |
| 3 | target 仲裁 | 对 1 读到的 target：strip PAC（`p & 0x0000FFFFFFFFFFFF`）→ 读前 32B → 在 main binary 唯一字节匹配 → 静态 VA；与 slide 换算交叉验证（slide=base−0x100000000） |
| 4 | `_form` 对象 dump | 读 `[arg0+0x28]` 指向对象 +0x00..+0x100（vtable 指针 + map 头/节点） |
| 5 | 旁证路径 | 同时 hook ObjC setAll/setValue IMP（0x109668d24/0x109668fd0）与 0x109671ce4 的 allHTTPHeaderFields 返回 dict；若三头只在 C++ slot 出现而 ObjC dict 无 → 证明存在 filter 直写 C++ map 的旁路 |
| 6 | 过滤/对拍 | name 命中 x-gorgon/x-helios/x-medusa/x-argus/x-ss-stub 或 value 长度 26/36/48/52/942–1182；与 probe22/23 真值对拍 |

## 6. 未解/边界
- slot 0x68 的静态函数 VA：`_form` 的 vtable 在运行期构造（或经由 C++ 全局构造器注册），静态未直接定位；动态读 `[[arg0+0x28]]+0x68` 即可得 target，再做字节仲裁。
- 其它 `ldr [xN,#0x68]; blr` 扫描为 0 命中（静态掩码扫描可能漏掉加载后经 mov 中转的写法，动态可覆盖）。
- filter block 是否直写 C++ map：静态证据倾向否（MSSDK/TTNet 无 slot 调用），但保留动态验证项（§5 第 5 项）。

## 7. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_cs_scan.py
# 输出 devirt/sign_core/cpp_setheader/cs_scan.json
#   含 __objc_classlist 类/ivar 表、slot68 调用者扫描（v1/v2）、C++ 名称线索、写点上下文
```
