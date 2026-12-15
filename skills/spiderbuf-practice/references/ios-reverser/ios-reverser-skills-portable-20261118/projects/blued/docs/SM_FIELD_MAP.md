# 数美 iOS inner 字段白盒定性表

> 来源：真机冷启动实录 `artifacts/shumei_ios_inner.json`（98 字段，19,070B）
> 定性依据仅为**实测结构**（值形态 / 是否随请求变化 / 是否与其它字段绑定），语义不确定一律标 UNKNOWN。

## 统计

- CONST: 7
- TIME: 2
- RANDOM: 3
- DERIVED: 15
- OPAQUE: 0
- UNKNOWN: 71

## 明细

| 字段 | 定性 | 结构 | 样本值 | 说明 |
|---|---|---|---|---|
| a70 | UNKNOWN | str(21) | `1|feedfacf|feedfacf:1` | 值为短串/小整数，语义未定 |
| a55 | CONST | str(29) | `Version 15.8.8 (Build 19H422)` | 内核版本串 Version 15.8.8 (Build 19H422) |
| a47 | UNKNOWN | str(1) | `1` | 值为短串/小整数，语义未定 |
| a4 | CONST | str(3) | `ios` | 平台标识，iOS="ios"，安卓是 a6="android" |
| a63 | UNKNOWN | int(1位) | `2` | 值为短串/小整数，语义未定 |
| a48 | RANDOM | ms-rand | `1793895234561-85873` | 毫秒时间-随机后缀，每次请求新 |
| a5 | CONST | str(6) | `3.13.1` | SDK 版本 3.13.1 |
| a113 | DERIVED | dict(2) | `{'t': 127968497664, 'f': 80840065024}` | 内存 {总,可用}，取值有限、需内部一致 |
| a56 | DERIVED | str(9) | `1080,1920` | 屏幕逻辑分辨率 "宽,高" |
| a6 | TIME | int(13位) | `1793895234898` | 请求时刻；跨请求必须刷新，否则服务端可能判过期 |
| a64 | DERIVED | int(8位) | `16777228` | 小整数（16777228 等），疑似页/块计数，语义 UNKNOWN |
| a49 | UNKNOWN | int(1位) | `3` | 值为短串/小整数，语义未定 |
| a7 | CONST | str(6) | `15.8.8` | 系统版本号 15.8.8 |
| a125 | DERIVED | dict(1) | `{'/usr/lib': 'd08f8d96899e8b9ad08f8d9a9d90908bd0` | 已破译：目录符号链接目标，编码=~x(按位取反)+hex。真机值=/usr/lib→/private/preboot/<UUID>/dopamine-*/procursus/basebin/.fakelib（越狱指纹）；纯算客户端应填非越狱正常值 |
| a80 | UNKNOWN | str(19) | `65536|65536|3145728` | 值为短串/小整数，语义未定 |
| a57 | CONST | b64like(20) | `qRLrIEyYwqE1vOhOACQy` | = organization（qRLrIEyYwqE1vOhOACQy），与 cloudconf 请求体的 organization 相同 |
| a65 | UNKNOWN | str(5) | `false` | 值为短串/小整数，语义未定 |
| a8 | DERIVED | str(9) | `iPhone9,4` | 机型 iPhone9,4，与 a67 同源（机型池） |
| a114 | DERIVED | path | `file:///private/var/mobile/Containers/Data/Appli` | 应用数据容器路径，含容器 UUID |
| a9 | RANDOM | uuid | `2FB81698-6521-4177-86D0-3777D8083DEA` | 设备标识类（a9 为 IDFV 形态 uuid），换设备即变 |
| a58 | DERIVED | b64like(88) | `DgYNuU3I8S3e41jbrJHhM2Z4Eidb2yRr99smWseuh4EDvk9L` | 已破译：64B 随机 = cloudconf 请求的 bb（跨接口同源，R2 实测逐字节相等） |
| a66 | UNKNOWN | path | `/private/preboot/E45F362A4CAE7D0C573412A83999252` |  |
| a103 | DERIVED | dict(2) | `{'n2': 24784896, 'n1': 256159744}` | 内存 {总,可用}，取值有限、需内部一致 |
| a74 | CONST | str(6) | `222222` | 固定字面量 222222，语义 UNKNOWN |
| a126 | RANDOM | hex(32) | `F5C0534E56D94BE2A818CE3A03C533D6` | 设备标识类（a9 为 IDFV 形态 uuid），换设备即变 |
| a82 | DERIVED | hex(20) | `8a8cd3cccecfd3cdcbcf` | 已破译：~x+hex，解码="us,310,240"（数值三元组，具体量纲 UNKNOWN） |
| a90 | CONST | str(57) | `8|0x18b79dd84|0xd10303ff|0xa90a4ff4|0xa90b7bfd|0` | 已定性：8|0x18b79dd84|0xd10303ff|0xa90a4ff4|0xa90b7bfd|0x9102c3fd，跨冷启动完全不变；0xa90a4ff4 等为 ARM64 指令/代码签名特征值（完整性检测探针），纯算可按系统版本填固定值 |
| a67 | UNKNOWN | str(6) | `iPhone` |  |
| a75 | UNKNOWN | str(57) | `8|0x180da81c0|0xaa0103e2|0xaa0003e1|0xf03ab868|0` |  |
| a115 | UNKNOWN | dict(11) | `{'rmn': 'A1784', 'arc': 'arm64', 'pv': '15.8.8',` |  |
| a83 | UNKNOWN | str(0) | `` |  |
| a68 | UNKNOWN | str(102) | `Darwin Kernel Version 21.6.0: Fri Mar  6 20:59:0` |  |
| a91 | UNKNOWN | str(57) | `8|0x1bb9af088|0xd28009d0|0xd4001001|0x540000e3|0` |  |
| a76 | UNKNOWN | str(9) | `iPhone9,4` |  |
| a84 | UNKNOWN | str(7) | `Carrier` |  |
| a69 | UNKNOWN | str(6) | `19H422` |  |
| a92 | UNKNOWN | str(0) | `` |  |
| a116 | UNKNOWN | int(1位) | `0` |  |
| a10 | UNKNOWN | uuid | `00000000-0000-0000-0000-000000000000` |  |
| a93 | UNKNOWN | str(6) | `build1` |  |
| a11 | UNKNOWN | str(5) | `false` |  |
| a79 | UNKNOWN | str(6) | `D111AP` |  |
| a12 | DERIVED | int(13位) | `1793855756762` | 开机时刻/开机时长，需与 a6 保持 a6 - uptime 的一致性 |
| a87 | UNKNOWN | int(9位) | `112910333` |  |
| a20 | UNKNOWN | str(57) | `8|0x18b7b0684|0xd102c3ff|0xa9094ff4|0xa90a7bfd|0` |  |
| a95 | UNKNOWN | hex(274) | `d08f8d96899e8b9ad08f8d9a9d90908bd0bacbcab9ccc9cd` |  |
| a106 | UNKNOWN | dict(2) | `{'cr1': '1', 'cr3': '1'}` |  |
| a129 | UNKNOWN | int(1位) | `1` |  |
| a13 | UNKNOWN | str(5) | `false` |  |
| a88 | UNKNOWN | str(57) | `8|0x18b7a4f90|0xa9bc5ff8|0xa90157f6|0xa9024ff4|0` |  |
| a21 | UNKNOWN | str(6) | `iPhone` |  |
| a96 | UNKNOWN | str(2) | `[]` |  |
| a14 | UNKNOWN | str(5) | `false` |  |
| a89 | UNKNOWN | str(57) | `8|0x18b796e14|0xd10103ff|0xa90157f6|0xa9024ff4|0` |  |
| a30 | UNKNOWN | str(4) | `WIFI` |  |
| a15 | UNKNOWN | str(18) | `com.danlan.xiaolan` |  |
| a98 | UNKNOWN | str(0) | `` |  |
| a16 | UNKNOWN | str(1) | `0` |  |
| a108 | UNKNOWN | str(2) | `[]` |  |
| a131 | UNKNOWN | dict(3) | `{'u1': '6D7D99F5-43BA-451A-A4A1-CFA228EDABE9', '` |  |
| a24 | DERIVED | int(10位) | `3144810496` | 开机时刻/开机时长，需与 a6 保持 a6 - uptime 的一致性 |
| a99 | TIME | int(10位) | `1793895225` | 请求时刻；跨请求必须刷新，否则服务端可能判过期 |
| a17 | UNKNOWN | str(6) | `7.51.1` |  |
| a25 | UNKNOWN | str(19) | `0.42801693081855774` |  |
| a132 | UNKNOWN | dict(1) | `{'v1': '42969A6E-495F-4560-BAB5-45653301C239'}` |  |
| a18 | UNKNOWN | str(57) | `8|0x1bb9aaa7c|0xd2800430|0xd4001001|0x540000e3|0` |  |
| a41 | UNKNOWN | str(0) | `` |  |
| a26 | UNKNOWN | int(1位) | `1` |  |
| a34 | UNKNOWN | str(2) | `us` |  |
| a121 | UNKNOWN | dict(15) | `{'pdp_ip1/ipv6': '2607:fc20:391a:7193:9d55:437a:` |  |
| a19 | UNKNOWN | str(57) | `8|0x1bb9a92c8|0xd2802a50|0xd4001001|0x540000e3|0` |  |
| a42 | UNKNOWN | hex(32) | `f1ee40c2e6166c04017fad6247d9fcae` |  |
| a27 | UNKNOWN | int(3位) | `414` |  |
| a50 | UNKNOWN | int(1位) | `0` |  |
| a110 | UNKNOWN | int(1位) | `0` |  |
| a35 | UNKNOWN | str(3) | `310` |  |
| a133 | UNKNOWN | dict(2) | `{'f1': 1786441991, 'f2': 1793802948}` |  |
| a43 | UNKNOWN | dict(0) | `{}` |  |
| a28 | UNKNOWN | int(3位) | `736` |  |
| a36 | UNKNOWN | str(3) | `240` |  |
| a44 | UNKNOWN | dict(0) | `{}` |  |
| a29 | UNKNOWN | int(1位) | `3` |  |
| a111 | UNKNOWN | dict(3) | `{'lan': 'zh-Hans-US,en', 'rc': 'US', 'cal': 'gre` |  |
| a37 | UNKNOWN | str(20) | `['zh-Hans-US', 'en']` |  |
| a60 | UNKNOWN | int(1位) | `2` | 值为短串/小整数，语义未定 |
| a45 | UNKNOWN | dict(26) | `{'s3': {'k4': 'cf87cec7cec8c9cf9d9d9c', 'k3': 'c` |  |
| a100 | UNKNOWN | dict(13) | `{'c7': '8|0x180da8148|0xf03ab868|0xf9406500|0xf9` |  |
| a53 | UNKNOWN | str(6) | `(null)` | 值为短串/小整数，语义未定 |
| a123 | UNKNOWN | int(1位) | `1` |  |
| a61 | UNKNOWN | uuid | `54E9CD3E-42F9-4AD4-BD1F-822D99FC1017` | 值为短串/小整数，语义未定 |
| a1 | UNKNOWN | str(0) | `` | 值为短串/小整数，语义未定 |
| a46 | UNKNOWN | str(0) | `` |  |
| a54 | DERIVED | hex(1158) | `84ddabb2afbbb6adddc5dda3d08f8d96899e8b9aa3d0899e` | 已破译（R9）：进程环境变量 environ 的 JSON 再 ~x+hex；R3 观察的动态 4 字节 = XPC_SERVICE_NAME 的 4hex 实例号（每次启动变）；纯算按设备 container_uuid 构造 HOME/TMPDIR，实例号随机 |
| a2 | UNKNOWN | str(3) | `374` | 值为短串/小整数，语义未定 |
| a112 | DERIVED | dict(2) | `{'t2': 39478170, 't1': 39478170}` | 已定性：{t2,t1} 网络/IO 累计计数器（两样本涨 4.7MB 与实验间隔吻合），每次需增 |
| a62 | DERIVED | int(10位) | `1793855824` | 开机时刻/开机时长，需与 a6 保持 a6 - uptime 的一致性 |
| a3 | UNKNOWN | str(3) | `all` | 值为短串/小整数，语义未定 |
| a101 | DERIVED | dict(1) | `{'rt': 'com.apple.os.update-E45F362A4CAE7D0C5734` | 已破译：{rt: com.apple.os.update-<preboot UUID>} = OTA 更新挂载点标识，设备级跨次不变，与 a125 的 preboot UUID 同源 |

## 未闭合（显式列出）

- OPAQUE 类（a125 / a90 / a82 / a58 / a101 / a112）编码方式未解，未进入纯算实现。
- 语义 UNKNOWN 的短字段（a1/a2/a3/a70/a47/a49/a63/a65/a80/a60/a53/a61/a74）未定性。
- 服务端到底校验哪些字段：未做逐字段单变量实验，仍是空白。
- cloudconf 响应 112B 的解密口径未闭合（112B = 109 + 3 padding，AES-CBC 特征，key 派生未定）。