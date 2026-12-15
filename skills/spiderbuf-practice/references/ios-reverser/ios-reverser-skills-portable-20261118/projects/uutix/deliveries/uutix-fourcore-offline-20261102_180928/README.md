# UUTIX 四核离线交付包（第一阶段）

目标版本：`com.maoyan.uutix` **1.6.6 / build 164**。本包只做**给定完整输入→确定性输出**：

| 核心 | 输入 | 输出 |
|---|---|---|
| G1 | 显式注册身份、请求量、完整 profile、extension | HTTP/1.1 注册头/体及完整线字节 |
| G2 | a8（56 hex）和 Unix 秒 | XID base64 |
| G3 | 完整71字段与版本（输出按观测规范序） | `dfp_<version>_<base64>` |
| G4 | 完整 corpse 45字段 | I1–I45、明文、AES密文/base64 |

## 离线运行

前提：已有 **CPython 3.13.x Windows x64**。解释器本身不在包内；当前实测解释器为3.13.5。
Crypto依赖已随包放入 `vendor/`，无需pip、仓库、Frida、设备、浏览器、网络或site-packages。

```powershell
Set-Location '<解压后的包绝对路径>'
python -B -I -S .\uutix_offline.py --help
python -B -I -S .\uutix_offline.py --input .\examples\g2-xid-1793192244.request.json
python -B -I -S .\acceptance.py --scratch '<包外独立临时目录>' --json-output '<包外不存在的新证据文件.json>'
```

`uutix_offline.py --help` 是具体命令与参数的准入口。根入口只加载本包 `vendor/` 与 `core/`。
验收必须同时核历史expected逐字节、输入反例、资源缺失失败和离线/无外部导入条件；
不能把加解密回环、历史证据复算或synthetic测试写成新增真机实验。
套件含**11条历史向量（3/6/1/1）+本地工程行为测试**；本地测试数量和通过/失败以本次acceptance JSON为准，不是真机oracle组数。
Python审计guard用于阻止网络/子进程/设备模块；故意负控纳入验收，用来检查阻止行为。这不是OS防火墙或内核级沙箱。

## 目录

`core/`＝白名单离线实现；`resources/core_schemas.json`＝顺序/映射/类型静态规则；
`fixtures/g1..g4/`＝最小历史向量；`fixtures/provenance.json`＝原文件hash、原始行/JSON pointer、恢复方法；
`vendor/`＝本机PyCryptodome3.23.0副本和原license；`SOURCE_MANIFEST.json`＝包payload与来源hash；
`tests/`＝离线工程行为测试。验收输出与ZIP由封版者另外保存，不冒充source manifest。

## 证据范围

历史真实expected：G1 3条原wire、G2 6条（其中1条为mtgsig.a7）、G3 1条完整原输出、G4 1组同调用关联。
expected来自原capture或原始块记录，不调用新encode实现生成。
G4明文由原块input XOR前块output恢复；块事件inv=0，不能把它说成独立同inv证明，配对强度见pairing.json。
fixtures含历史设备标识及环境，仅作离线回归材料，不是新设备、登录凭证或新会话。

本阶段**不发注册或业务请求，不提供send功能，不连接真机、不清数据、不改Keychain、不重装、不制造crash**。
成功验收只说明当前机隔离条件下包可离线复跑；不等于跨平台/第二台机器/新身份业务验收。
详见 [INPUT_CONTRACT.md](INPUT_CONTRACT.md)、[FIELD_CONTRACT.md](FIELD_CONTRACT.md)、[BOUNDARIES.md](BOUNDARIES.md)、[LICENSES.md](LICENSES.md)。
