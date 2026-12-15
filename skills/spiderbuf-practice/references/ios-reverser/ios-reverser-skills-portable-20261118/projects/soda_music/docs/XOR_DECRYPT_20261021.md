# XOR 解密：MSSDK 字符串离线恢复（task-108）

> 材料：XOR 原语 0x10cc5eb1c（out=in^key, key NUL 结尾）、全 binary BL 扫描（1123 调用点）、符号化回溯解析 x0/x2、离线 XOR。
> 产出：`devirt/sign_core/xor_decrypt/xd_scan.json`（含 731 条已恢复串）；脚本 `scripts/vm_xd_scan.py`。纯离线。

## 0. 核心结论

| # | 结论 |
|---|---|
| 1 | **全 binary 找到 1123 个 `bl 0x10cc5eb1c` 调用点**（几乎都在 MSSDK 0x10cc–0x10cf 区；说明该原语是 MetaSecSDK 的通用字符串解密入口，每个函数解密自己的字面量） |
| 2 | **静态成功解析 731 个调用点的 (x0 密文, x2 key) 并离线解密**（其余 392 个因参数来自运行期/栈/寄存器传递未解析） |
| 3 | 恢复串含 **MetaSecSDK 源码路径**：`/Users/o89tsqnbofobdmou/81985/MetaSecSDK_ML/module/sdk_main/ios/MSConfig.m`（确认 MSSDK = MetaSecSDK） |
| 4 | **恢复出安全 header 名：`X-Pluto`、`X-Neptune`、`X-S`、`x-`、`X-`、`X`、`x`**（MetaSecSDK 命名体系；`x-`/`X-` 前缀串说明 header 名可能是运行期拼接） |
| 5 | **未恢复 `x-gorgon/x-helios/x-medusa` 明文**：三头名可能来自未解析的 392 个动态调用点，或由另一路径（B1/TTNet）生成；X-Pluto/X-Neptune 为 MetaSecSDK 自家安全头，不等同三头 |
| 6 | 恢复的模板/常量：`%s.msc_d5026c8c87548131832e0a6aaea7dfda`（.tmp 同）、`&cdi=%0.2f&sh=%s`、`%s_%llu`、`%02x...`（UUID 格式）、`0123456789ABCDEF...`（base64 表）、`This algorithm is customized for business product.`、`{"x1":{0}, "x2":{1}, "x3":{2}, "x4":{3}, "x5":{4}, "x6":{5}}`、base64 长串（key 候选）、TTNetworkManager.framework/路径、`MSDyn_init/MSDyn_unpacker/MSDyn_cfg_dispatch`、`SwitchManager sw: ...` |
| 7 | 粗扫指针对（153,136 候选）噪声极大（误配 key 产生可打印假串），**不作为证据**；可靠数据仅来自调用点解析的 731 条 |

## 1. 方法

1. 全 __text 扫描 BL 指令 → 目标 0x10cc5eb1c，得 **1123 调用点**（含 0x10cd7c958/0x10cd4511c 内各 4 个）。
2. 对每个调用点做**向后符号执行**（函数起点→BL）：
   - `adrp/add` 解析常量地址；`ldr` 从已知地址读 8B；`mov/movz/movk` 传播；
   - 在 BL 处取 x0（密文指针）/x2（key 指针）；`VA→fileoff = VA-0x100000000`（`__TEXT` 直接读，跨段由 MachO 段映射处理）。
3. key 从 x2 读 NUL 结尾串；`out[i]=in[i]^key[i]`；过滤可打印率 ≥95% 的 ASCII。
4. 结果写入 `xd_scan.json`（含 insn/func/x0/x2/key/明文/hex/interesting）。

## 2. 关键恢复串（节选）

| 明文 | 来源（函数/调用点） | 备注 |
|---|---|---|
| `X-Pluto` | 0x10cc6ef88 / 0x10cc6efcc | **安全头名** |
| `X-Neptune` | 0x10cd10328 / 0x10cd103e4, 0x10cd105f4, 0x10cd10728 | **安全头名（3 处）** |
| `X-S`、`x`、`x-`、`X`、`X-` | 0x10cc6ee10/0x10cceb960 | header 名前缀/拼接片段 |
| `/Users/o89tsqnbofobdmou/81985/MetaSecSDK_ML/module/sdk_main/ios/MSConfig.m` | 0x10cdbc608/0x10cdbca30 | **MetaSecSDK 源码路径** |
| `%s.msc_d5026c8c87548131832e0a6aaea7dfda` / `...tmp` | 0x10cc806a4 / 0x10cd794d4 | MSC 文件/临时文件模板 |
| `&cdi=%0.2f&sh=%s`、`%s_%llu` | **0x10cdb9218（B1 invoke！）** | B1 内部也用 XOR 解密 |
| `%02x...`（16×2 UUID 格式）、`0123456789ABCDEF...` | 0x10cd6a530 / 0x10cd6d8b8 | 编码/格式化 |
| `This algorithm is customized for business product.` | 0x10ccfe5c8 | 算法提示 |
| `{"x1":{0}, "x2":{1}, "x3":{2}, "x4":{3}, "x5":{4}, "x6":{5}}` | 0x10ccec7a0 | 请求/参数模板 |
| `MSDyn_init`、`MSDyn_unpacker`、`MSDyn_cfg_dispatch` | 0x10cc806a4 等 | MetaSec 动态模块名 |
| `SwitchManager sw: %d ...`、`version %s, versionCode %u`、`file_infos`、`results` | 多个 | 日志/配置 |
| TTNetworkManager.framework / ttnet 路径、`/var/jb/.../DynamicLibraries`、`GET / HTTP/1.1...` | 多个 | 环境/检测 |

- 731 条完整清单见 `xd_scan.json`；字段：insn/func/x0/x2/key/decrypted_ascii/decrypted_hex/interesting。

## 3. 三头线索判定

| 线索 | 判定 |
|---|---|
| `x-gorgon/x-helios/x-medusa` 明文 | **未恢复**（731 条中无） |
| `X-Pluto`/`X-Neptune`/`X-S` | MetaSecSDK 自家安全头（与三头不同体系）→ 说明 MSSDK 也生成 header，但不是三头名 |
| `x-`/`X-` 前缀串 + 动态拼接 | 三头名可能是 `x-` + 后缀 运行期拼出的；后缀解密可能落在未解析的 392 个调用点 |
| B1 invoke 0x10cdb9218 内部解密 `%s_%llu`/`&cdi=...` | B1 自身含 XOR 解密逻辑；三头生成/编码可能在 B1 内（下一步：静态/unicorn 分析 B1 内部 + dynamic hook） |
| 未解析 392 调用点 | 需 dynamic 抓 x0/x2（见 §4） |

## 4. dynamic 精确 hook 清单

| # | 目标 | 动作/过滤 |
|---|---|---|
| 1 | **XOR 原语 0x10cc5eb1c（base+0xcc5eb1c）** | onEnter dump x0=密文/x1=out/x2=key（key 读 NUL 串）；onLeave dump out；**过滤 out 含 gorgon/helios/medusa/argus/pluto/neptune/ss-stub 或长度 26/36/48/52/942**；把 (x0,x2,out) 写 jsonl 供离线对照 |
| 2 | **0x10cd7c958（base+0xcd7c958）** | onEnter dump x0/x1/x2/w3/x8；在其内部 XOR 调用后 dump 明文；onLeave dump 可能的输出 buffer |
| 3 | **B1 invoke 0x10cdb9218（base+0xcdb9218）** | onEnter/onLeave；与 1/2 时间对齐；抓 B1 内部解密串/输出 |
| 4 | **MSSDK block 0x10cdbff90** | 0x10cdc0528（headers copy）/0x10cdc0574（setObject x-bdms-payload）前后 dump headers；onLeave request headers |
| 5 | **withoutLock 0x1096b130c 的 3 个 blr** | 枚举全部 filter block（含 stack block）+ blr 前后 headers diff |
| 6 | 未解析调用点 | 对 `xd_scan.json` 中 unresolved 的 392 条：按其 func 下 hook 或对该函数入口 hook，dump XOR 参数 |
| 7 | 对拍 | 用已恢复串（X-Pluto/X-Neptune/msc_ 模板等）验证解密逻辑；三头真值（probe22/23）对拍 |

## 5. 未解/边界
- 392 个调用点参数来自运行期（栈/寄存器），静态未解析 → dynamic 补齐。
- 三头名/值仍未在静态数据中出现（要么动态拼接，要么在 B1 内另一套逻辑生成）。
- 指针对粗扫 153k 候选为噪声（误配 key），已弃用。
- `x-bdms-payload` block 与 `X-Pluto/X-Neptune` 的关系（是否 MetaSec 响应头）未定。

## 6. 复现
```powershell
.\.venv\Scripts\python.exe projects/soda_music/scripts/vm_xd_scan.py
# 输出 devirt/sign_core/xor_decrypt/xd_scan.json
#   1123 调用点表、731 条解密串（键/密文/明文/hex）、392 未解析
```
