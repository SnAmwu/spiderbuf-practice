# 全 binary 补搜：hash 常量 / 84 04 magic / header map 填充（task-64）

> 材料：main Mach-O（VA=fileoff+0x100000000）、TTNet 名单链（0x10d30c508/0x10d30bed0/0x10d30b640）。
> 产出：`devirt/sign_core/ttnet_hash/ttnet_scan.json`；脚本 `scripts/vm_ttnet_scan.py`。纯静态。

## 0. 结论摘要

| # | 结论 |
|---|---|
| 1 | **全 binary hash 常量扫描**：SHA1 轮常量 **0 命中**；MD5 常量 12 处（8 在 framework/系统库，**3 在 app-low：0x10207dde4 / 0x103512444 / 0x1054aa698（第三方库，非目标）**）；SHA1/MD5 IV 23 处、SHA256 IV 20 处、CRC32 表 8 处——**全部在 lib/system/framework**，目标 App/TTNet/MSSDK 域无标准 hash 常量 → 三头非标准 SHA1/MD5/CRC32 数据表实现 |
| 2 | **84 04 magic 构造（MOVZ/MOVK imm16=0x0484/0x8404）全 binary 16 处**：app-low 8、other 7、**MSSDK 1 处：`0x10ce5b494` MOVZ #0x0484（关键！B1 头构造候选）**；另有 `0x10cf14710` MOVK #0x8404（紧邻 MSSDK 区，0x10cf1…）；TTNet 0x10d30000-0x10d50000 内 **0 处**（`0x10d4a76a0` 属 other 但不在 TTNet 名单区）；数据区 `84 04` 序列 60 处全在 framework |
| 3 | **hex 编码候选（x-gorgon 52hex 输出转换）**：TTNet/appnet 区命中 2 个：**`0x1096e9290`（%02x 格式化调用点 0x1096e92ec）**、**`0x1096d5c58`（hex 表 0123456789abcdef 引用 0x1096d5da8）**；其余 %02x/hex 表调用者多在 app-low 第三方库/framework。→ 0x1096e9290 / 0x1096d5c58 为 App 网络层 hex 编码候选，需与三头文本值写入点对拍 |
| 4 | **header map 填充链**：0x10d30c508（名单）← 0x10d30bed0（1312B，43 次）← 0x10d30b640（280B，caller 0x10d30b73c）；0x10d30b640 callees：**0x10d181a04 / 0x10d136740 / 0x10d310f54 / 0x10d254800 / 0x10d133ea8 / 0x10d310f10 / 0x10d312350 / 0x10d310e58 / 0x10d30f4e0**（含 std::map/请求头处理 helper 候选）；0x10d30b640 无更上层 caller（导出/线程入口） |
| 5 | 静态链中**未发现 ObjC setValue:forHTTPHeaderField: 的调用注释**（headless/内联后 selref 间接）→ name→value 填充走 C++ map API（与 probe32/33 观测一致：三头值在 TTNet C++ header map，非 ObjC setter）；候选 helper 见 §4 |

## 1. hash 常量扫描（全 section，LE/BE）

| 常量组 | 命中数 | 分布 |
|---|---|---|
| SHA1 轮常量 (0x5A827999/0x6ED9EBA1/0x8F1BBCDC/0xCA62C1D6) | **0** | — |
| MD5 前 8 常量 | 12 | framework 8、**app-low 3（0x10207dde4/0x103512444/0x1054aa698，第三方）**、other 1 |
| SHA1/MD5 IV | 23 | 全部 framework |
| SHA256 IV | 20 | 全部 framework |
| CRC32 表（连续 4 值 0x77073096…） | 8 | 全部 framework |

→ App/TTNet/MSSDK 域无标准 hash 常量使用点；三头值计算不依赖标准 SHA1/MD5/CRC32 数据表。

## 2. 84 04 magic 构造（Gorgon 前缀）候选

| VA | 指令 | 区域 | 说明 |
|---|---|---|---|
| **0x10ce5b494** | MOVZ #0x0484 | **mssdk** | **B1 头构造最强候选**（0x0484 小端存储即 `84 04`；位于 MSSDK B1 区 0x10ce5bxxx） |
| 0x10cf14710 | MOVK #0x8404 | other（紧邻 MSSDK 0x10cf1…） | 0x8404 高半构造，可能与上者同函数/相邻 |
| app-low 8 处 (0x100c01eb8/0x100c02f38/0x100c04dd8/0x1043df550/0x10876af84/0x109357538/0x10943f5c4/0x109d4fc40) | MOVZ #0x0484 | app-low | 第三方/其他模块，非三头候选 |
| other 5 处（0x10ac7b088/0x10aee86a4/0x10b0cf9ec/0x10c39a32c/0x10d4a76a0/0x10e7efd50） | MOVZ #0x0484 | other | 待动态核实 |
| TTNet 0x10d30000-0x10d50000 | — | **0** | TTNet 名单区无 8404 构造 |
| TTNet/appnet hex | — | — | 0x1096e9290/0x1096d5c58 见 §3 |

## 3. hex 编码候选（52hex 输出转换）
- **0x1096e9290**（appnet；内部 0x1096e92ec 调 "%02x" 格式化）→ 逐字节 hex，可生成 52/48/… hex 字符串；**0x1096d5c58**（appnet；引用 0123456789abcdef 表 0x1096d5da8）→ 查表 hex 编码。两者在 0x1096xxxxx（App 网络层，紧邻 TTHttpTaskChromium 0x10966-0x10967），是三头文本化的强候选。
- 其余 %02x / hex 表调用者分布：app-low 第三方 5+7+6、other 若干、framework 若干；appnet 仅上述 2 处。

## 4. header map 填充链候选

| VA | 大小 | 角色 |
|---|---|---|
| 0x10d30c508 | 840B | 头名 list 构建（36 名，末 5 = x-khronos/x-gorgon/x-ladon/x-tython/x-argus） |
| 0x10d30bed0 | 1312B | list 构建调用者（43 次；0x10d30bf18 调用点） |
| 0x10d30b640 | 280B | 0x10d30bed0 的 caller（0x10d30b73c）；callees 候选 map/头 helper：0x10d181a04、0x10d136740、0x10d310f54、**0x10d254800**、0x10d133ea8、**0x10d310f10**、**0x10d312350**、**0x10d310e58**、0x10d30f4e0 |
| 0x10d2555a8 | — | 0x10d30bed0 的另一 callee（此前记录）→ 与 0x10d254800 同族（0x10d254/0x10d255 std::map/请求头处理 helper 区） |

- 未在反汇编注释中发现 `setValue:forHTTPHeaderField:`/`setObject:forKey:` 直接引用（selref 间接/被内联），与 probe32/33 的「C++ header map 写入」一致。
- **value 来源**：invoke 0x10cdb9218 的返回对象/数据 → 经 0x10cd… 链进入 map；静态未见 hash 计算，value 很可能由 invoke 内部 CFF/字符串解码产出（见 task-63）。

## 5. 给 dynamic 的验证清单
1. hook **0x10cdb9218**（B1 invoke，155 次活跃）：dump 入参（ctx/filter/request）+ **返回值 x0**（对象/数据指针）与类型（objc/NSString/char*）。
2. hook **0x10ce5b494 所在函数**（0x10ce5b400 附近）：dump 0x0484 构造后的 buffer/strb 写入点 → 确认是否生成 `84 04` 前缀的 Gorgon 值。
3. hook **0x1096e9290 / 0x1096d5c58**（hex 编码）：dump 输入字节 + 输出字符串 → 与 x-gorgon 52hex/Helios 48ch 对拍（若输出含 `8404...` 即命中生成链）。
4. hook **0x10d30bed0 / 0x10d30b640**：dump 入参、map 对象偏移、name→value 对；对 0x10d254800/0x10d2555a8/0x10d310e58/0x10d310f10/0x10d312350 逐一下断点确认 map insert。
5. dump headerBlock 应用路径（0x109671708/0x109663814）中 request/task 的 map 指针偏移 + 前后 allHTTPHeaderFields 差集。

## 6. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_ttnet_scan.py
# 输出 devirt/sign_core/ttnet_hash/ttnet_scan.json（hash 常量/8404 magic/hexconv/header 链/region 汇总）
```
