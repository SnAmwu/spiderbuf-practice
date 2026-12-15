# 最终状态 2026-10-22（round 30）

## 结论
纯协议纯算点赞 e2e **未交付**（B1 三头生成算法未定位）；判官未运行；未发任何真实点赞请求。
其余链路均已闭环或已在 21.3.0 复核。

## 2026-10-22 20:25 状态更新（round 31，继续路线 A）
- 设备状态：曾有 SpringBoard 弹窗（"在汽水音乐中打开?"）挡住 UI，已 `killall -9 SpringBoard` respring 清除；respring 后 App 冷启动正常、抓包正常（np91check：157 flows、123 条含 x-gorgon）。
- **SSL 明文 oracle 稳定可用**：dyn_probe90_sslonly.js 每会话可捕获 1–2 条 trio（np93 t=2549ms gorgon `84040067…`；np94 t=2480ms gorgon `84044098…`）。
- **关键负结果**：trio 生成 **不经过 CommonCrypto/boringssl 的 SHA1/SHA256/MD5 导出函数**：
  - probe91（CC_SHA1/CC_SHA256 + trio）：trio 前 3s 内仅 2 次哈希（设备 UUID 的 SHA256、Cookies 路径 SHA1），无不匹配；
  - probe92（全部模块 SHA1/SHA256/SHA512/MD5 导出 + trio）：三头前 51ms 内有 SHA256×4、MD5×2（x-tt-token 相关）等，均不匹配 trio；MD5 为 `x-ss-stub` 类 body 摘要；
  - 21.3.0 binary 内**无 SHA1 常量表**（有 SHA256/MD5/AES S-box 常量），trio 的 20B 后缀不是标准 SHA1 表实现。
- **静态头名新证据**：三头名 `x-khronos/x-gorgon/x-ladon/x-tython/x-argus` 及 `x-ss-*` 在 0x10F517FCD–0x10F518011 **明文**存在（TTNet/Chromium-net 字符串区）；但全 binary 无 adrp/add 直接引用、无 8/4 字节指针/偏移表 → 头名可能由基址+索引动态消费，或仅用于日志/解析；`x-metasec-`/`smbyttnet` 出现在 `__DATA_CONST` 0x11240E0D0 的 {ptr,len} 表中（表尾 0x11240E1D8 起为函数指针 0x10D3F50A8/AC、0x10D3F5100）。
- 设备/App 状态：21.3.0 已登录；未发真实点赞请求；respring 未影响 keychain/登录。

## 下一步（round 32+）
1. 动态：hook `http_reqsign` 返回后 dump 配置对象（x0）+ 一级子对象，解析 __TEXT 指针 → 找 signv5 模块 handler 表（含 trio 生成指针）；
2. 静态：反汇编 0x10D3F50A8/0x10D3F50AC/0x10D3F5100 与 0x11240E0D0 表的消费者，检查是否 MetaSec/TTNet 安全头注入入口；
3. 经验格式分析：用 capture 中 100+ 三头样本做结构/相关性反推（gorgon 26B=2B magic+4B+20B；helios 36B；medusa 4B ts+938/954B 加密体），结合时间戳/请求字段寻找可复现关系；
4. 若 handler 表定位成功 → 还原纯算算法。

## 2026-10-22 20:27 突破（round 32）：sign 生成调用链首次抓到
- 方法：hook MSSDK 遥测格式化函数 0x10CDCBCBC，按其 x0=cstring 过滤 `http_sign_gen_all`，抓 Thread.backtrace。np99 命中 10 次，调用链（module 偏移 → 静态 VA）：
  - 0x10CDCF82C / 0x10CDCF690（遥测）
  - **0x10CD7B388**（MSSDK 签名生成核心候选）
  - **0x10CDF52F8**（紧邻 X-Neptune 0x10CDF5328 的生成函数）
  - 0x10CEC2D10 / 0x10CEC3FF0 / 0x10CEC2780（0x10CEC 区，MetaSec 中间层）
  - 0x10D46B3C0、0x10D29A6A0、0x10D3F071C、0x10D3F2324（TTNet 请求管线）
  - 0x10D647A4C/0x10D645CF8/0x10D648250/0x10D64AA90（Chromium net 请求管线）、0x10D23FB94
- 遥测事件成对出现：`http_sign_gen_all` / `{"x0":0}` / **`sdk_framework`** / `http_sign_gen_error`；三头写前 13–16ms 命中 gen_all → 三头正是这条链路生成。
- 已排除：MSSDK 事件格式化函数 0x10CDCBCBC 本身（4 个 cstring 参数，返回 event 结构）；CommonCrypto/boringssl SHA1/SHA256/MD5 均非三头来源；binary 内无 SHA1 数据常量（MSSDK 用 movz/movk 即时构造 SHA1 轮常量）。
- np100（hook genX/genY/genZ 重探针）被 watchdog 终止，未捕获调用；下轮改用轻量单点 hook。

## 下一步（round 33）
1. 轻量 hook **0x10CD7B388**（单点，dump x0..x5 与返回，2–3 层跟随）→ 抓 gorgon/helios/medusa 输入输出；
2. hook **0x10CDF52F8** 与 0x10CEC2D10，确认三者调用顺序与数据流；
3. 静态反汇编 0x10CD7B388/0x10CDF52F8（含 SHA1 内联实现 0x10CD465BC/0x10CD46618 的调用关系），还原算法结构；
4. 用 SSL oracle 对拍 capture 真值，若 SHA1 输入的拼接规则可还原 → 纯算实现。

## 21.3.0 复核通过（今天实测）
| 项 | 结果 | 证据 |
|---|---|---|
| 传输层 G0（JA3/ALPN/扩展序） | 68 ClientHello，JA3 与 pure_client 完全一致 | `artifacts/pure_client/clienthello_frida/20261022_184014` |
| X-Argus == base64(LE32 X-Khronos) | **125/125** | `artifacts/parse_20261022_171134/flows_full.json` |
| X-Ladon == AAAAAA== | **125/125** | 同上 |
| x-ss-dp == 8478 | **66/66** | 同上 |
| x-bd-kmsv == 1 | **158/158** | 同上 |
| X-SS-STUB == MD5(body) | 解析器 body 序列化差异导致 0/68（未证伪；需按原始 body 字节重算） | 同上 |
| B2'/B3 服务端流程 | `/passport/*`、`device_register` 全 200，TicketGuard 头完整 | 同上 |
| TicketGuard client-data 结构 | `req_content: ticket,path,timestamp`、req_sign_ree、ts_sign_ree、ree_opt_ab_group=ios_release_4010 | 同上 |

## 21.1.0 已闭环（证据在 capture/ + artifacts/）
- 传输层 TLS/HTTP2/头顺序（G0 7/7）、点赞链（card→collection→media_v2）与判官定义、前置埋点模板 169 条；
- req_sign（3/3）、req_sign_ree=HMAC-SHA256(K,content)（3/3）、K=HKDF(ECDH(serverCert,REE priv),nil,nil,32)；
- TicketGuard 注册流（get_client_cert/verify_pub_key、pub 头格式）；
- B3 设备/会话链（device_register 字段、会话复用条件、B4 前置集）；
- pure_client 包（transport/body/signatures/telemetry/ticketguard/e2e_like dry-run）。

## B1 三头未解（x-gorgon 26B/52hex、x-helios 36B/48b64、x-medusa 942B）
排除清单（21.3.0 实测/静态）：
- ObjC headers（52 头实测无三头）；
- B1 invoke 0x10CE9E218（AppLog/TicketGuard 加解密工具，probe72）；
- signv5 配置链（http_reqsign 0x10CD980B0 = 配置注册/URL 构造；cand60b0 0x10CEB60B0 = MSSDK 上报 URL builder，17 串为 query 参数键）；
- cff_a 0x10CE61958 / cff_b 0x10CE2A11C（VM 常量层产物为错误串/分隔符）；
- 21.3.0 XOR 731 条解密串（无三头明文）、36 头名表假设（0x10D3F1514 实为代码）。
剩余候选：MSSDK VM 其它函数（x22 已证 PC 派生、可静态解表）；TTNet-lite 内嵌网络库区 0x10E2A…–0x10E2D…（header 工具、安全插件注册）。

## 下一步（需用户决策）
1. **A 续**：继续 VM/TTNet-lite 专项——TTNet-lite 区安全头写入点 + MSSDK VM 剩余表链；周期长。
2. **B 混合交付**：设备侧轻量签名（三头）+ PC 纯协议主链（其余已纯算）；与"不依赖真机"口径冲突，需明确接受。
3. **C 稳态动态**：需要 App 会话/流量稳定 + 允许触发操作的窗口，配合 hook 捕获生成现场。

## 关键文档
`docs/STATUS_20261022_EVE.md`、`docs/B1_DYN_2130_20261022.md`、`docs/VM_2130_20261022.md`、`docs/SV5_PIPELINE_2130_20261022.md`、`docs/RECON_2130_20261021.md`、`docs/VM_PLAN_20261022.md`、`devirt/vm_2130/`、`devirt/sign_core/`。
