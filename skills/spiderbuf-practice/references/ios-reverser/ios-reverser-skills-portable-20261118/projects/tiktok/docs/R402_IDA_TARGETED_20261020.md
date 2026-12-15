# R402：IDA 定向反编译（步骤 1/2 完成）

- 日期：2026-10-20｜输入：`binary_analysis/MusicallyCore`（545MB，base=0 Mach-O）
- 方法：IDA 9.3 `idat -a -A` + 切片 Mach-O（`slice_bd.bin`，把 `__BD_TEXT` 0x25FC0000–0x260A0600 按原 VA 映射，`file=VA-0xA1D8000`）
- 产物：`binary_analysis/ida_out/r402_*`、`r403_all_decompiled.txt`（205KB，全部目标函数 Hex-Rays）

## 1. block invoke（`sub_2609F678`）—— 步骤 1 结论

签名：`block(NSURL *a2, NSDictionary *a3)`，返回 headers 字典。

反编译关键流程：

1. `objc_retain(a2/a3)`；`v42 = *(a1+32)`（block 捕获 ctx = TTNetworkManager/签名上下文）；
2. `objc_msgSend(URL, sel@0xA29CFF8)`（absoluteString）→ 取小写、长度检查 `< 3` 直接放弃；
3. 用两个静态前缀做 `hasPrefix` 分流：
   - `&stru_18B9B40`（0x18B9B40，file-backed）
   - `&unk_61529C0`（运行期初始化前缀）
4. 构建 `std::map<string,string>`：
   - 枚举 **params 字典全部 key/value**，每个 key、value 都经 `sub_25FE4D34` 构造 std::string，`sub_26052E24` 插入 map；
   - URL 字符串以固定键（`unk_48A9CE0`，即 `"URL"`）插入；
5. 调签名核：
   - `sub_260945D0(ctx, 0x1A7, map, out)`（`0x2609F93C` 调用点，oracle/网络头主路径）
   - 另一分支 `unk_26099594`（`0x2609FA34`，同模式码 0x1A7）
   - 注：`sub_260945D0`（size=1128B）Hex-Rays 只能反出**间接调用 trampoline**
     （`unk_2609DC1C` + 函数指针调用），无法展开语义 —— 与"VM 解释器入口"一致；
     真正的 frame/key16 派生在 VM 字节码里（服务表间接调用原语）。
6. 结果经 `0x25FB9388` 收尾、组装成 NSDictionary 返回。

**结论**：device_info 的所有字段（device_id/iid/openudid/cdid/idfv…）就在 params/query 里被**原样全量**塞进 map；
这一层没有任何 device 字段过滤/派生 —— 派生全部发生在 `sub_260945D0`（VM 签名核）内部。
⇒ 我们此前抓 frame/head8/tail/key16 = 跳过 VM 内部派生，正是"中间态"。

## 2. Ladon key16 —— 步骤 2 结论

### 2.1 原生层函数结构（全部反编译成功）

| 函数 | 反编译后的语义 |
|---|---|
| `sub_25FC6128` | `ctx_init(ctx, keyPtr, keyLen)`：自研 AES key schedule 展开（keyLen ∈ {0x10,0x18,0x20}），写 ctx+0x000..0x1E0 与 dK 区 |
| `sub_25FC6C60` | copy ctx 模板（484B）+ seed16 |
| `sub_25FC6C94` | **完整初始化包装**：`sub_25FC6128(ctx, keyPtr, keyLen)` → memcpy(ctx,out,484) → seed16 写 out+484 |
| `sub_25FC7064` | 初始化包装（变体：清 +0x1F0、调用 `loc_25FC6FEC` refill） |
| `sub_25FC73C0` | 初始化包装（变体：清 cursor、调用 refill） |
| `sub_25FC6DC8` | **Ladon 主加密**：两次 `sub_25FC6C94`（keyPtr/keyLen 来自调用参数）+ `unk_25FC6CF8`/`unk_25FC6DBC` 块函数 |
| `sub_25FC72E8` | 上层 API：`sub_25FC7064(key=a1,len=a2,seed=a3)` → `unk_25FC70F4` |
| `sub_25FC757C` | 上层 API：`sub_25FC73C0(key,len,seed)` → `sub_25FC7430(ctx,data,out,len)`（流加密） |

**关键**：`keyPtr/keyLen` 是这些函数的**入参**；ctx_init 只负责把给定 key 展开，不产生 key。

### 2.2 key16 来自哪里：VM 服务表，不是原生代码

- 对 `0x25FC6DC8 / 0x25FC72E8 / 0x25FC757C / 0x25FC6128` 做全二进制 BL 扫描：**0 个 call 点**；
- 8 字节明文指针全文件搜索：**0 次**；
- ADRP/ADD 取函数指针：仅 4 处且与上述 API 无关；
- 结合既有 `r156_svctable.json`（VM 服务表：slot→stored→target→vm）：
  `0x458→0x26096134`、`0x460→0x2609DB54`、`0x468→0x2609D9D4`、`0x470→0x2609DA94` 等，
  VM 通过服务表 + MBA 锚点间接调用原生函数。

⇒ **Ladon 的原生实现只是 AES 层；key16 在 VM 字节码内生成后经服务表传入**。
静态上要拿 key16 生成式，必须解 VM 程序（runtime 生成到匿名页，旧记录 M1–M4 同源 blocker）。
这也与 X-Argus 残项一致：frame/head8/tail/state 都是 VM 内由 map（含 device_info）派生。

### 2.3 对"device_info 纯算"的定界

- 入口层（block invoke）确认：**device_info 全量以 params 形式进入 map**，未过滤；
- 原生签名层（`sub_260945D0` 以下的 AES/Ladon 原语）确认：**只消费 VM 传入的材料**；
- 因此纯算缺口收敛为唯一目标：**VM 程序（map → frame/state/key16/tail 的派生）**，
  需要（下一步）用 VM 服务表 + 既有 r156/r163/r165 服务调用记录，反推 key/frame 由哪些服务槽生成；
  或设备回归后在 `sub_25FC6DC8` 入口单点 hook，捕获 keyPtr 来源（设备侧一次最小取证）。

## 3. 备注（工具链经验，供复用）

- 全量 545MB 二进制直接 `idat` 分析会卡死在 IDA 自身分析阶段（15min+/6GB，已放弃）；
- **切片 Mach-O** 方案有效：只映射目标代码段到原 VA，IDA 秒级加载；`-a` 关闭自动分析后
  用 `ida_funcs.add_func(va)` + `ida_hexrays.decompile(va)` 逐函数反编译，速度快、结果正常（r402/r403 已验证）。
- 切片构建：`__CODE` 段 vmaddr=0x25FC0000、fileoff=0x1000、内容取原文件 `VA-0xA1D8000` 起 0xE0600 字节；
  `file=VA-0xA1D8000` 来自 `__BD_TEXT`（vmaddr 0x0E450000 / fileoff 0x04278000）。
