# TTNet 安全头注册表（0x10D3F1514 / 0x10D3F0EEC）静态分析（task-131）

- 材料：`projects/soda_music/ipa/SchubertAppStore_21.3.0`
- 脚本：`projects/soda_music/scripts/sec_header_table_2130.py`（`--all`）
- 产物：`devirt/vm1_2130/sec_header_table_{names,slot_users,caller}.json`、`sec_header_table_caller.txt`、`sec_header_table_disasm/*.txt`

---

## 0. 结论摘要

| # | 结论 | 强度 |
| --- | --- | --- |
| 1 | **注册表 = 安全头名表（std::string 槽位数组）**：`0x10D3F1514` 在栈上构造 0x18 步进的 `std::string` 数组（初值全 `0xAAAAAAAAAAAAAAAA` = libc++ 未初始化标记），对每个头名调用 ctor `0x10D3F13FC(x0=&slot, x1=cstring)`（ctor 内部 `strlen` + `std::string` 赋值 + 虚/助手调用）。**共 35 个 ctor 调用 = 35 个安全头名**（完整列表见 §1） | 实证 |
| 2 | **注册函数唯一调用者 = 配置初始化函数 `0x10D3F0EEC`**（size≈0x500）：`mov x19,x0` → `add x21,x19,#0x358` → **`bl 0x10D3F1514`（x0=x19，即注册表建在配置对象上）** → 一连串 setter（`0x10D3F5EEC`=thunk→`0x10D339B48`，键 = `0x11240E0xx` 静态 cstring）→ **`bl 0x10D3F185C`（apply/builder）** → 之后处理 `x19+0x1E0` / `x19+0x518` 列表（回调 `0x10D3F1A54` / `0x10D3F48C0`） | 实证 |
| 3 | **apply/builder `0x10D3F185C`**（唯一 caller 0x10D3F0EEC+0x17C）：读 `x19+0x1E0`（容器）、`x19+0x358`（注册表）、`x19+0x7A0/0x7AC`，序列化（`0x10D48D804`）+ 写字典（`0x10D339894`=set key/value）+ 字符串追加（`0x10EA7E394`）→ **生成/更新配置值字典（header 名→值模板）**，不是 trio 数值计算 | 实证 |
| 4 | **槽位偏移 0x240/0x258/…/0x330 的全局扫描不可直接定位值填充**：全 `__text` 中约 **6508 个函数**引用了这些立即数偏移（大量为同布局结构体/栈数组的巧合），且结构布局可能是 `std::string`（0x18 三字段）→ 只用 `off==0x2e8` 不能区分；需要**锁定配置对象单例/注册表基址**再追 `ldr x,[base+0x2e8]/[+0x2f0]`（std::string 三元组）| 实证（否定/方法论） |
| 5 | **注册表本身不含 crypto**：`0x10D3F1514`/`0x10D3F13FC`/`0x10D3F0EEC`/`0x10D3F185C` 内无 SHA/AES/base64 表引用；三头值填充在**其他层**（TTNet 请求管线 / worker native 段 / VM 输出消费方）| 实证 |
| 6 | **可执行下一步（精确定位值填充）**：①找配置对象全局单例：`0x10D3F0EEC` 的调用者（BL 扫描为空 ⇒ 通过函数指针/注册调用；可扫 8B 指针引用 0x10D3F0EEC）；②拿到对象基址后，扫描 `ldr/str [Xn+0x2e8]/[+0x2f0]/[+0x2f8]`（std::string: data/size/cap 或 SSO）与 `+0x300/+0x318/+0x330`；③命中函数即 header 值写入点；④从写入值追 gorgon/helios/medusa 编码 | 方法论 |

---

## 1. 安全头名注册表（`sec_header_table_names.json`，35 项）

| # | 槽位(对象 +0x240 + 0x18k) | 头名 |
| --- | --- | --- |
| 0 | 0x240 | x-tt-request-tag |
| 1 | 0x258 | x-ss-tc |
| 2 | 0x270 | x-ss-dp |
| 3 | 0x288 | x-tt-bypass-dp |
| 4 | 0x2A0 | x-ss-req-ticket |
| 5 | 0x2B8 | x-vc-bdturing-sdk-version |
| 6 | 0x2D0 | **x-khronos** |
| 7 | **0x2E8** | **x-gorgon** |
| 8 | 0x300 | **x-ladon** |
| 9 | 0x318 | **x-tython** |
| 10 | 0x330 | **x-argus** |
| — | 其它（表前段，注册顺序） | x-bd-client-key、x-bd-lanusk、x-bd-kmsv、x-bd-lanusv、x-common-params-v2、tt-cold-start、tt-config-updated、tt-config-version、tt-tnc-etag、tt-tnc-canary、**x-ss-stub**、x-ab-id、x-tt-store-idc、x-tt-store-region、x-tt-store-region-src、x-tt-store-region-did、x-tt-store-region-uid、x-tt-local-region、x-tt-trace-id、x-tt-trace-log、x-client-ip-v4、x-tt-bp-v4、transaction-id、bypass-boe |

> 'x-gorgon' 在 21.3.0 仅此处 1 处 xref（与 lead 结论一致）⇒ 值填充按 **槽位偏移**（std::string 槽），不引用名字。

---

## 2. 关键函数反汇编要点

### 2.1 ctor `0x10D3F13FC`
```
stp x20,x19,[sp,#-0x20]! ; stp x29,x30 ; add x29,sp,#0x10
bl  0x10D218E60                  ; strlen(name)
mov x2,x0 ; mov x0,x20 ; mov x1,x19
bl  0x10EA7E370                  ; std::string 赋值/构造（name,len）
mov x0,x20 ; ... b 0x107C859E8   ; 收尾（析构/返回）
```
（注：入口处 x19/x20 的初始化在 `0x10D3F13E8` 附近，0x10D3F13FC 为 ctor 主体片段）

### 2.2 注册函数 `0x10D3F1514`
- `x19 = x0+0x358`；先 `bl 0x10D3F6028`（配置读取）、`bl 0x10D3F5F4C`、`bl 0x10D339800(x0=x19, x1=0x11240E1B8, x2=sp+0x18)`；
- `x20 = sp+0x30`（栈上 std::string 数组），**35 次**：`add x0,x20,#0x18*k` + `adrp x1,#0x10F51xxxx` + `bl 0x10D3F13FC`；
- 每 2 个头名之间 `adrp x1,#0x10F51xxxx` 的字符串地址即头名 cstring（解析结果见 JSON）。

### 2.3 配置初始化 `0x10D3F0EEC`
```
mov x19,x0 ; add x21,x19,#0x358
bl 0x10D3F5F04                    ; 取配置子对象
bl 0x10D3F1514                    ; ★ 注册表初始化（x0=x19）
bl 0x10D3F5EEC ×6                 ; setter（thunk → 0x10D339B48）
bl 0x10D33A5A8                    ; getter/查找
... 0x10D3F185C                   ; apply/builder
... x19+0x518 列表 + adr 0x10D3F1A54 / 0x10D3F48C0 回调
```

### 2.4 apply/builder `0x10D3F185C`
- `bl 0x10D5C9BE0`（取容器）、`bl 0x10D48D804`（序列化）、`bl 0x10D339894`（字典 set）、`bl 0x10EA7E394`（字符串追加）、`bl 0x10D2A1F48` + `0x10D218568`（string 迭代/比较）→ **配置值字典构建**（header 名→默认/配置值），非 trio 数值。

---

## 3. 槽位偏移扫描（`sec_header_table_slot_users.json`）

- 扫描 `ldr/str/ldrb/strb/ldrh/strh` 立即数偏移 ∈ {0x240+0x18k (k=0..11)} ∪ {0x2E8,0x300,0x318,0x330} → **6508 个函数命中**（广泛布局巧合）。
- Top 命中示例：0x1014DA524（16 命中，ldrb/strb 于 0x300/0x318/0x240 = 布尔标志结构体）、0x100B3A4A8（12，strb 步进 0x18 = 标志数组）、0x106C958B4/0x107D9CB14/0x10CDAB62C/0x10CE9A3C4/0x10CEB80E8（12，strb 步进 0x18）——典型 **"12 个布尔开关"配置结构**，与 std::string 注册表**不同**（名字在 +0x240 步长 0x18 = string；标志在别处同偏移）。
- ⇒ 偏移扫描法需与**配置对象基址**绑定，否则不可区分（见结论 #6 下一步）。

---

## 4. 与 trio / np205·np207 的关系

| 项 | 结论 |
| --- | --- |
| 注册表用途 | 安全/配置头**名字表**（35 项，含 x-khronos/x-gorgon/x-ladon/x-tython/x-argus），用于配置值字典（apply 函数）——**不是 trio 值计算** |
| trio 值来源 | 仍在 TTNet 请求管线 / worker native 段 / VM 输出消费方（task-123/125/128/129 链路） |
| VM(0x110B38A30) 输出 | np205/np207 回放显示 VM 输出在 frame/寄存器；wrapper 薄壳；native 段改 q1 缓冲（140B）——与注册表无直接引用 |
| 下一步对拍 | 需要拿到**配置对象全局单例**与「header 名→值」写入函数，再把写入值与 np205/np207 blob 的 gorgon/helios/medusa 对拍 |

---

## 5. 复现命令

```powershell
.\.venv\Scripts\python.exe projects\soda_music\scripts\sec_header_table_2130.py --all
```

产物：`devirt/vm1_2130/sec_header_table_{names,slot_users,caller}.json`、`sec_header_table_caller.txt`、`sec_header_table_disasm/*.txt`

---

## 6. 未解 / 下一步（精确）

1. **配置对象单例定位**：`0x10D3F0EEC` 无直接 BL 调用者（间接注册）：扫 8B 指针引用（`qword == 0x10D3F0EEC`）与上层 TTNet 初始化链，拿到对象基址。
2. **值填充点**：以对象基址扫描 `[base+0x2E8]/[+0x2F0]/[+0x2F8]`（std::string 三元组）与 `+0x300/+0x318/+0x330`，以及**写值调用**（setValue/append）；命中即 header 值写入。
3. **trio 编码追查**：沿写入函数找 hex/base64/AES/SHA 表引用（task-130 已列 0x115DADCE8 '8404' 数据、'x-gorgon' 单点、base64/hex 表群、AES S-box 5 处）。
4. **对拍**：np205/np207 blob gorgon 20B tail / helios 36B / medusa 942B 与写入值逐字节比对。
