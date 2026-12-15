# UUTIX（com.maoyan.uutix 1.6.6 / build 164）逆向工程入口

## 当前生效入口：2026-11-02 第一阶段离线交付

- **当前能力**：G1注册报文、G2 XID、G3 71字段指纹串、G4 corpse/I45的显式完整输入→离线输出；不是完整新设备画像、完整mtgsig/VM或业务登记证明。
- **便携包**：[离线验收包目录](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/deliveries/uutix-fourcore-offline-20261102_180928/README.md)。内含依赖、输入契约、逐字段表、历史真实向量及来源hash；不含发送器、Frida、IPA或Keychain。
- **严格生产入口**：[uutix_offline.py](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/scripts/uutix_offline.py) 只接显式JSON；无时钟/随机/网络/设备采样或历史材料回落。
- **修复范围**：I16非空数组保真、XID完整对拍、失败退出码、参数优先级、历史样例显式隔离、输出防覆盖。旧低层legacy接口仅为历史兼容。
- **当前报告**：[第一阶段交付与实际测试](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/docs/PHASE1_DELIVERY_20261102.md)。
- **此前审计**：[深度审计](F:/ProBlemObjectSet/ios_reverser_opus/projects/uutix/artifacts/deep_audit_20261102_175144/REPORT.md)。

> 以下为保留的历史过程记录，其中“全主线闭合”“服务端不校验”“只能换机”等旧口径不作为当前结论；旧CLI默认值/命令也可能已被严格输入模式替代。以本节链接的当前契约与实际测试为准。

## 历史记录（原文保留）

目标：猫眼海外票务 App **UUTIX**。本目录记录 2026-10-28 的静态取证、冷启动设备注册全链、
传输/网络层抓包与 4KB FairPlay 区间砸壳。设备为 iPhone 7 Plus / iOS 15.8.8（UDID `RETIRED_DEVICE_UDID…`）。

## 目录与产物

| 路径 | 内容 |
|---|---|
| `ipa/UUTIX.encrypted` | 设备原样拉取的 Mach-O（thin arm64，35,342,528 B，sha256 `73ce90a4…c5c78`，cryptid=1） |
| `ipa/UUTIX.decrypted` | 仅替换 [110592, 114688) 的 4KB 明文 + cryptid→0（sha256 `6174a580…2f112`） |
| `ipa/Info.plist` | bundle 元数据 |
| `artifacts/dump_meta.json` | 砸壳区间、运行期地址、源/产物 hash、PID |
| `artifacts/strings_all.txt` | 全量可读字符串（已排除加密区间） |
| `artifacts/keychain_inventory_pre_reset.txt` | 清身份前的 keychain 清单（service/account/agrp） |
| `capture/coldstart_20261028_204542/` | 已注册态冷启动抓包（117 flows，120s） |
| `capture/coldstart_20261028_205501/` | **清 data+keychain 后的注册冷启动**（register 全链，14 flows） |
| `capture/coldstart_20261028_205724/` | 注册后暖启动 + 首页业务 API（116 flows，732 SSL 事件） |
| `capture/coldstart_20261028_204322/` | v1 hook 崩溃对照（EXC_BAD_ACCESS，已定位参数错位） |
| `capture/crash_20261028_205521.ips` | 清数据后首启 watchdog 0x8BADF00D |
| `hooks/uutix_coldstart.js` | 五层纯原生 hook（DNS / BSD / nw / TLS / Crypto / SecItem） |
| `hooks/uutix_kc_reset.js` | keychain 清单 + 分类删除（spawn 后 resume 前执行） |
| `hooks/uutix_coldstart_v1_crash.js.bak` | 崩溃版留档，勿再使用 |
| `docs/DELIVERY.md` | **纯算交付清单**（四链 + 服务端接受判官 + 入参契约 + 未闭合项） |
| `docs/AUDIT_20261029_MAINLINE.md` | **主线审计**（G1–G4 定义 vs 原始主线、判官强度 L0–L4、文档漂移、未闭合项） |
| `docs/MAINLINE_GAPS_20261031.md` | **当前剩余缺口清单**（a2 已实用闭合/byte-exact 可选；a5/a9、I45 latte、siua·Medusa、authorization 边界；逐项缺口/证据/恢复条件） |
| `docs/SIGNATURE_MTGSIG_SAMPLE.md` | mtgsig v2 实测样本与字段形态（含 CrashReporter Key=SHA1 指纹旁证） |
| `scripts/coldstart_capture.py` | spawn→可选删 keychain→载 hook→resume→落 JSONL/blobs |
| `scripts/dump_crypt.py` | 按 LC_ENCRYPTION_INFO_64 读运行期明文并回写 |
| `scripts/selfcheck.py` | 一键总自检（15 项：注册/XID/指纹/I45/风控/信封 + **服务端判官证据复算**） |
| `scripts/uutix_e2e.py` | **一键端到端纯算生成器**（注册双请求 + XID + 指纹串 + I45；默认离线，`--send-register` 才发网络） |
| `scripts/uutix_register_send.py` | 服务端判官发送器（`--mode same/new`、`--from-meta`；**默认 dry-run**，`--send` 才联网；证据落 `mainline_run/server_judge/`） |
| `scripts/uutix_mint.py` | 批量纯协议身份生成（`--count` 默认 1/上限 20、`--with-biz`、`--delay`；**默认 dry-run**；证据落 `mainline_run/batch/`） |
| `scripts/uutix_biz_check.py` | 业务可用性核验（只读 GET：hotsTab/hotsByRegion/`--raw-path`；**默认 dry-run**；证据落 `mainline_run/biz_check/`） |
| `scripts/uutix_mapi_sign.py` | business 请求签名四头纯算（Key/Authorization/Date/Token；`--selftest` **4/4**，`--date` 默认 UTC now，纯离线；证据 `mainline_run/static_auth/REPORT.md`） |
| `scripts/uutix_identity_gen.py` | **身份材料纯算生成器**（a8=static_dfpID + 50hex localId；`--selftest` **27/27**；`--new-device` 生成完整新身份；证据 `mainline_run/static_identity/REPORT.md`） |
| `scripts/register_pure.py` | 注册请求体纯算重建（3/3 逐字节一致） |
| `scripts/xid_pure.py` | XID 纯算（AES-128-CBC，6/6 逐字节一致） |
| `scripts/dfp_pure.py` | 设备指纹载荷纯算（16/16 逐字节一致） |
| `scripts/parse_flows.py` | h1/h2(HPACK) 重组，输出 `flows_full.json` |
| `scripts/control_spawn.py` / `run_js.py` | 无注入对照 / 通用 attach 执行 |

## 复现要点

```bash
# 冷启动抓包（relay 归属需先核：tidevice -u <UDID> relay 27045 27045）
IOS_DEVICE_UDID=RETIRED_DEVICE_UDID \
  .venv/Scripts/python.exe projects/uutix/scripts/coldstart_capture.py 120
# 清身份 + 注册冷启动
IOS_DEVICE_UDID=... .venv/Scripts/python.exe projects/uutix/scripts/coldstart_capture.py --kc-delete 165
# 解析
.venv/Scripts/python.exe projects/uutix/scripts/parse_flows.py projects/uutix/capture/<dir>
```

## 边界

- 明文来自系统 `libboringssl.dylib` 的 SSL_write/SSL_read；**未覆盖** App 内静态链接 Cronet/QUIC 与 shark 隧道
  的密文（本轮未观察到 QUIC 流量）。HTTP/1.1 与 h2 均已重组。
- 注册体为明文 JSON（本轮未触发字段级加密），`extension` 内含 keychain 读取错误码。
- 清 data+keychain 属显式状态变更；重置前后 keychain 清单与 unionId/uuid 变化已留证。
- 最后一次抓包宿主进程被回收，但 App(pid 57188) 内 hook 仍驻留；重新启动 App 即清除。

## 2026-10-29 16:25 更新（四头闭合 + 服务端接受判官 PASS）

- **四头（G1–G4）已闭合**：注册线报文 / XID / 指纹串 / I1..I45 均可离线纯算生成；一键入口
  `scripts/uutix_e2e.py`（默认离线，`--send-register` 才发网络；`--dry-run` 打印全部产物）。
- **服务端接受判官 PASS（L3/L4，2026-10-29 16:08）**：离线纯算注册请求字节直发真实服务端获 `code=0`；
  同设备 idfv 返回与真机相同 uuid；合成新 IDFV 2/2 获发新 uuid+unionId；重注册幂等；localId 不被校验。
  证据与原始报文：`artifacts/mainline_run/server_judge/EVIDENCE.md`（6 组 request/response/meta）。
- **门禁**：`scripts/selfcheck.py` **15 项全 PASS**（新增"服务端判官证据(复算) 13/13"）；
  `scripts/uutix_client.py verify` **15/15**（新增注册链抓包复算、XID 改整串逐字节、指纹串计数修正，
  `register` 的 `--ua/--extension` 缺省已改为真机值：body 772B / wire 1266B）。
- **交付报告**：`artifacts/mainline_run/deliverable/REPORT.md`。
- **判官/批量工具已固化进交付面（2026-10-29 16:35）**：`scripts/uutix_register_send.py`（判官发送，
  `--mode same/new`、`--from-meta`）、`scripts/uutix_mint.py`（批量身份，`--count` 上限 20、`--with-biz`）、
  `scripts/uutix_biz_check.py`（只读 GET 业务核验）；三者均**默认 dry-run**、`--send` 才联网，
  证据 schema 与既有 `artifacts/mainline_run/` 一致。
- **business 请求签名已闭合（2026-10-29 16:40，4/4）**：`authorization`/`key` 纯静态公式 + 3 条真机 h2 线报文
  + 1 条 hook 样本（Date 由事件时刻恢复）逐字节命中；生成点 `UUTIX+0x9aab04` 内联完成，crypto 走 ObjC
  `sak_MD5String`→`CC_MD5`（旧"只装值/crypto 0"结论不成立）。工具 `scripts/uutix_mapi_sign.py --selftest`（4/4），
  证据 `artifacts/mainline_run/static_auth/REPORT.md`。
- **G4 端到端三件套 PASS（A 目标，2026-10-29 17:0x）**：ROUND2 真机 capture 在同一 `n6FlSj8h:` 调用内拿到
  corpse 45 键 + 输出 dict + dfp-key 明文/密文；`dfp45_builder.build(corpse)` 明文 **943B 逐字节** == 真机反推明文、
  `encrypt(明文)` == 密文 **944B 逐字节**（`device/evidence/a_round2_verdict.json`，7/7 PASS）。同轮修正
  `dfp45_builder.coerce` 空数组 bug（`[]` 曾被包成 `[[]]`，945B→943B）。
- **身份材料可纯算（2026-10-29 17:10）**：`a8`（=static_dfpID）与 50hex `localId` 生成规则均定证并用真机值
  逐字节复现（无 SE 依赖）：`scripts/uutix_identity_gen.py --selftest`（27/27）、`uutix_e2e.py --new-device`
  一键新设备（idfv+localId+a8 全程使用，指纹串字段同步替换）；`uutix_mint.py`/`uutix_register_send.py --mode new`
  的 localId 改用定证公式、a8 一并生成。证据 `artifacts/mainline_run/static_identity/REPORT.md`。
- **I45 加密驱动口径更正（2026-10-29 17:15）**：实际走**逐块单块驱动 `0x100854a5c`**（整段驱动 `0x1008551bc`
  不是主路径）；一次 launch 可加密 **17 段 / 1008 块**，旧"1/68 稀有/必须 t<1s 上膛"是 hook 挂载时机问题。
- **主线范围提醒**：四头 ⊂ 原始主线；完整主线完成度见 `docs/AUDIT_20261029_MAINLINE.md`，**2026-10-31 最新残余**（a5/a9 key、I45 latte 内层、siua·Medusa 触发、authorization 边界；a2 已实用闭合/byte-exact 可选）见 `docs/MAINLINE_GAPS_20261031.md`；不把"四头闭合"外推为"主线全闭"。

## 2026-10-29 17:35 最终状态（主线收尾）

- **四头 G1–G4 全部达成**（G4 三件套真机 7/7 PASS）；门禁 `selfcheck` 15 项 / `verify` 15/15 全绿。
- **服务端接受判官 PASS**：纯算请求直发真实服务端 `code=0`，同设备 idfv 返回真机同 uuid、合成新 IDFV 2/2 获新身份、批量 3/3、新身份业务 API 3/3；证据 `artifacts/mainline_run/server_judge/EVIDENCE.md`。
- **business 请求签名 authorization/key 闭合（8/8 真机样本）**：`scripts/uutix_mapi_sign.py --selftest 7/7`。
- **身份材料 a8/localId 定证**（真机逐字节，无 SE 依赖）：`scripts/uutix_identity_gen.py --selftest 27/27`；`uutix_e2e.py --new-device` 一键生成新设备四头。
- **mtgsig**：a2 全链闭合 + 3 次 raw16 实机铁证 + composite 结构；a5=64B 随机头+L、a9=6B 头+n×16 块（n∈{3,33}）、a10 中段=gstate；残余=动态脚本+动态 key（外部材料），详见 `docs/MAINLINE_DELIVERY_FINAL_20261029.md`。
- **I45 投递链**：静态 C1 + 实机每次 launch 5×`POST /api/latte`（MTG v6 信封）实锤；944B 内层待 latte key。
- 终局报告：`docs/MAINLINE_DELIVERY_FINAL_20261029.md`；过程状态：`artifacts/mainline_run/STATUS.md`。

## 2026-10-31 更新（mtgsig a2[8:16] 实用闭合）

- **a2[8:16]（lo8）✅ 已闭合（实用口径）**：`lo8 = AFFINE57(hi8) ⊕ D7`；**176 对真机 57 位零误差**；
  oracle g(c,P) **60/60**（R133/R134/R135 各 20/20）；**服务端验收 R147**：`/perf/crash` 的 mtgsig a2 原地
  patch（D7=0/0x60）**三轮响应全 200 → 服务端不校验 7 位**；byte-exact 需运行时 D7（96 状态族，
  `D7 = lo8 ⊕ AFFINE57(hi8)`）。证据 `artifacts/mainline_run/static_sig/A2_LO8_PURE_CALC.md`（§1–§14）、
  `A2_FINAL_VALIDATION.json`、`ORACLE_D_MODEL.md`、`device/evidence/r147_a2patch_wire.json`；
  工具 `static_sig/a2_lo8_compute.py`。
- **残余同步**：a2[0:8]（v6/composite→hi8；R150 采 chunk1/worker x8 sret/x19，待验证）、a5/a9（动态脚本+key）、
  I45 latte 内层 key、siua/Medusa（游客态可采，触发待定位）、authorization 边界（游客态 0 命中）→
  逐项见 `docs/MAINLINE_GAPS_20261031.md`；终局对账见 `docs/MAINLINE_DELIVERY_FINAL_20261029.md`。
- **2026-10-31 晚间（R164–R181）**：**composite→T36→h2 已全离线闭式**（`T36=P⊕repeat36(gstate&0xFF)`，P 36B
  `static_sig/T36_P.json`，8 窗口验证；h2 公式 R169 6/6 + R168 4/4；gstate 暴露=crash 流 mtgsig `a10` 中段）；
  **a2[0:8]（hi8）byte-exact 为可选（a2 实用已闭合）**（(h2,out16) 8 对 + R171 合成 250 对缺 h2 + R175 200 对，正拟合）；
  **a5/a9 结构定版**（a5=64B头+170B、a9=6B头`777d3c7df75b`+3×16B）并给出 CCCrypt/key hook 清单；
  **authorization 游客态 4/4 PASS**（201 auth-adjacent 事件）；**siua=header 字段（游客态 nil）、Medusa 静态疑死代码**；
  **I45 latte helper 身份更正**（0x8b5da0=SAKDataUtil 下载/重试，非信封 helper）。详见 `docs/MAINLINE_GAPS_20261031.md`。

## 2026-10-31 深夜更新（服务端不校验整个 a2 → a2 实用闭合）

- **R173-C（device）**：SSL 明文 mtgsig 头内直接 patch a2 三模式（baseline / hi8 随机+lo8=AFFINE57 / 全随机 32hex）
  → `/perf/crash` 三模式**全部 200 OK、body "OK"** ⇒ **服务端不校验整个 a2（含 a2[0:8] 与 a2[8:16]）**，
  **a2 从"待闭合"变为"实用已闭合、任意值可接受"**；保真版（可选）仍可用 `lo8=AFFINE57(hi8)⊕D7`。
  证据 `artifacts/mainline_run/device/evidence/r173_ssl_a2patch.json`。
- **composite/T36/h2 已闭式**（T36=P⊕repeat36(gstate&0xFF)，P 36B `static_sig/T36_P.json`；h2 公式 R169 6/6+R168 4/4）。
- **a2 byte-exact 降级为可选/进行中**：R175 合成 200 对（`device/evidence/r175_synth_worker_full.json`、
  `r175_synth_composites/`）+ R171 250 对，正按 guard2 (h2→out16) 拟合。
- **残余重点**：a5/a9 运行期 key/IV（`A5A9_KEY_FROM_BLOBS.md §7`、`R173_CRYPTO_HOOKS.json`）、I45 latte 内层、
  siua/Medusa 触发、authorization 边界/批量复算（`AUTH_GUEST_RESULT.md`）。详见 `docs/MAINLINE_GAPS_20261031.md`。

## 2026-10-31 深夜二更新（mtgsig 数据面实用闭合：a2/a5/a9 服务端均不校验）

- **R173-C + R178（device）**：SSL 明文 mtgsig 头内直接 patch——a2 三模式（baseline / hi8 随机+lo8=AFFINE57 / 全随机 32hex）
  与 a5/a9/a5+a9 四模式（等长随机 base64）→ `/perf/crash` **全部 200 OK、body "OK"** ⇒ **服务端不校验 a2/a5/a9**，
  crash 上报只需 JSON 结构 + a0/a1/a3/a4 等字段合法。**mtgsig 数据面实用闭合**。
  证据 `artifacts/mainline_run/device/evidence/r173_ssl_a2patch.json`、`r178_a5a9_patch.json`。
- **已闭式层**：composite=`"POST /perf/crash "(17B)+body[:16200]+mtgsig段`；T36=P⊕repeat36(gstate&0xFF)（P 36B
  `static_sig/T36_P.json`）；h2=SHA1 双哈希（R169 6/6+R168 4/4）；lo8=AFFINE57(hi8)⊕D7（176 对 57 位 0 误差）；
  authorization 公式 4/4。
- **byte-exact a2 仍可选/进行中**（R175 200 对拟合 127/128 非线性；`static_sig/A2_HI8_FINAL.md`）；
  a5/a9 key hook 执行清单 `static_sig/A5A9_HOOK_EXEC_CHECKLIST.md`。
- **仅存残余**：I45 latte 内层（可选）、siua/Medusa（游客态 nil/疑死代码）、authorization 登录态边界（无样本）。
  详见 `docs/MAINLINE_GAPS_20261031.md`。

## 2026-10-31 深夜三更新（I45 latte 结构全解 + @data 不校验 → 终版）

- **I45 latte body 信封结构已全解**：`4d54470a`("MTG\n")+version+len+6332B 数据段（v3 变换 `((b&7)<<4)|(b>>4)`
  100% 可读）；信封=二进制 TLV（mtgVersion/dfpVersion=6.5.6、@time、os、@data、0ext）；
  `@data=base64(part1 128B RSA-1024 块) ‖ base64(part2 4496/4544B AES-CBC 密文)`。
  证据 `artifacts/mainline_run/device/evidence/r179_latte_body_1.bin`、`static_sig/I45_LATTE_RESULT.md`。
- **服务端不校验 @data（R183）**：整段 @data 6021 chars 随机化/全 A 替换 → `/api/latte` **3 模式全 200**
  ⇒ **I45 链不阻塞交付**；重放现有真机 body 已可（`r183_latte_fullpatch.json`）。
- **part2 key 未抓（可选深度解）**：76 条 CCCrypt 无 4496/4544/128 长度命中（`r183_latte_crypto.json`），
  RSA+AES 混合、wire 不可离线解；深度解需 hook latte 加密前明文/part2 key+IV（`I45_LATTE_RESULT.md §7`）。
- **终版口径**：主线数据面+上报链**实用口径全部闭合**；仅剩可选深度项（I45 part2 key、byte-exact a2/a5/a9）与
  登录态外部边界（authorization 登录态样本、siua/Medusa 触发）。详见 `docs/MAINLINE_GAPS_20261031.md` §2.12。

## 2026-10-31 最终边界收口（可选深度项 = CLOSED_AS_BOUNDARY）

- **latte（I45 @data）= RSA 包裹 AES**：R188 实测 16B `19fa0ed1844eab1fc4bc3d325ff4cc75` 经 RSA-1024
  （stub `_SecKeyEncrypt` 0x1015eeeec，call site 0x1008adee0）→ 128B（= part1 尺寸）⇒ part1=RSA(serverPub, sessionKey16)、
  part2=AES-CBC(sessionKey)；私钥只在服务端 → **wire 离线不可解**；恢复=运行期 hook SecKeyEncrypt onEnter 读 x2 16B。
  证据 `static_sig/A5A9_LATTE_KEY_BOUNDARY.md`。服务端不校验 @data（R183-C）→ 交付不阻塞。
- **a5/a9 key 离线不可得**：14 个 RSA token 非 key（签名验证，含 `c4ca4238…=MD5(1)`）、17 对 CCCrypt 不匹配、
  98 key 矩阵 29,400 次 0 命中 ⇒ 疑自定义 AES/脚本派生；恢复=运行期 hook 自定义 AES `0x1008551bc`/`0x100854a5c` +
  编排 `0x10088025c` + json_add `0x8578f4`。服务端不校验 a5/a9（R178）→ 不阻塞交付。
- **hi8 byte-exact**：349 对 GF(2) 拟合残差 127/128、留出随机；合成 hook 记录错位（x2≠T36）已定位 ⇒ 需真实 m7 流
  逐 launch 采样（2–3 对/launch，低 ROI）；服务端不校验 a2（R173-C）→ 可选。证据 `static_sig/HI8_FIT_V2.md`。
- **外部边界**：siua 游客态 nil / Medusa 疑死代码 / authorization 登录态无样本。
- **最终口径**：主线数据面+上报链实用口径全部闭合；可选深度项=已证边界（CLOSED_AS_BOUNDARY，附恢复条件）；
  仅剩登录态外部边界。详见 `docs/MAINLINE_GAPS_20261031.md §2.13`。

## 2026-10-31 深度项收尾（I45 闭环 / a9 结构闭环 / a5·latte·hi8 边界）

- **I45 944B ✅ 逐字节闭环**：`AES-128-CBC + PKCS#7`，key=ASCII `34281a9dw2i701d4`、IV=ASCII `0102030405060708`；
  944B 密文 → 942B JSON（45 字段 I1–I45）+ 填充 `0202`，重加密逐字节一致（sha256 `6ecd5954…`）。
  证据 `static_sig/I45_944B_CLOSURE.md`、`device/evidence/r192_i45_closure.json`、`r192_aes_calls.json`、`r193_wrap_full.json`。
- **a9 生成式 ✅ 结构闭环（key 运行期）**：`a9 = 6B 头 777d3c7df75b + AES-128-CBC(zlib(JSON), K_launch, IV=0102030405060708)`；
  crash 实例重加密==wire；K_launch 每 launch VM 派生、离线不可得，可运行期 sched hook 抓取。证据 `A9_CLOSURE.md`、`A9_KEY_DERIVATION.md`。
- **a5 ⚠️ CLOSED_AS_BOUNDARY（VM/自定义）**：value=base64(json_string_new 0x857f28)，raw=236B（64B 头+172B 体），
  体生成在 builder 之外；恢复=hook base64 编码器 0x1008144cc 区块 / a5+0x20 写断点 / guard2 4 调用点 / 0x88025c backtrace。
  证据 `A5_CONSTRUCTION_FINAL.md`、`r194_a5_assembly.json`、`r196_a5_wire_pair.json`。
- **latte part2 ⚠️ 边界**：sessionKey 已抓 1 例（`2211de97…`）但跨 launch 无法对拍；@data 服务端不校验（R183）→ 不阻塞交付。
- **hi8 byte-exact ⚠️ 边界**：349 对拟合残差 127/128、合成记录错位已定位 → 需真实 m7 流采样（2–3 对/launch，低 ROI）。
- **设备侧收束**：`device/REPORT.md`（521 行）、`device/evidence/DEEP_ITEMS_INDEX.md`、`static_sig/MTGSIG_FINAL_STATUS.md §11`。
- **终态**：数据面/上报链实用口径不变（不阻塞交付）；深度项 = I45 闭环 + a9 结构闭环 + a5/latte/hi8 已证边界；
  详见 `docs/MAINLINE_GAPS_20261031.md` §2.14。

## 2026-10-31 深夜五更新（latte 全链 ✅ 闭环）

- **part1 = RSA(serverPub, sessionKey, 128B)**：3/3 与 SecKeyEncrypt 输出逐字节一致（device+lead 复核）。
- **part2 = AES-128-CBC(key=80269c17fc7039e9758767783f272677, IV=ascii 0102030405060708,
  zlib(嵌套 MTG 明文 7917B)) → 4544B**；重加密/解密双向验证通过（明文 sha256 `775a2664…`，device+lead 双重复算一致）；
  嵌套 MTG 明文 = corpse `m1..m19` 字段结构。证据 `static_sig/LATTE_PART2_CLOSURE.md`、
  `device/evidence/r201_latte_4496_full.json`、`r201_part2_decrypted.json`、`r201_part2_plain.bin`。
- **I45 944B ✅ 闭环**（独立 AES 链，key=k5）与 latte 内层为不同层，两者均已闭环。
- **深度项终态**：**I45 ✅ / a9 ✅（结构，K 运行期）/ latte ✅ / a5 ⚠️ VM 边界 / hi8 ⚠️ 边界**；
  数据面/上报链实用口径不变（不阻塞交付）；仅剩登录态外部边界。详见 `docs/MAINLINE_GAPS_20261031.md` §2.14。

## 2026-11-01 凌晨更新（a5 生成链 ✅ 闭环到创建点）

- **a5 创建点 = 0x86eb3c 调 0x857f28 strdup**：设备实测 cstr == wire a5（312 chars，逐字节；strdup 1506 次、parser/rawstr=0）；
  backtrace `0x86eb40 → 0x86ffb4 → 0x85b41c → 0x85dfd0 → 0x85d6f0 → 0x96004c → 0x869474 → 0x979a14`。
- **上游 = VM/响应**：0x979a14（SAKGuard 自定义 VM）→ 0x96004c（VM→native 桥）→ 调度 thunk（0x85a670/0x86fbf4/0x86e640）→
  Objective-C 集合 copy（0x85d6c8）→ std::string → strdup；**链内 0 个 base64 表引用、0 个 AES wrapper/sched 调用** ⇒
  a5 的 base64 由 VM/响应提供，native 只做拷贝/strdup。
- **a5 动态性**：74 次出现 / 18 个不同值（308/312/316/368 chars），per-session；**服务端不校验（R178）→ 不阻塞交付**。
- **修正**：0x86f238/108 chars = **a7**（非 a5）。**a9 保持**（6B 头 + AES-CBC(zlib(JSON))，key 原生 OLLVM 运行期）；
  latte/I45 保持已闭环；hi8 可选边界。证据 `static_sig/A5_FINAL_BOUNDARY.md §17`、`device/evidence/r219_a5_new.json`、
  `r220_a5_creator.json`、`r220_wire_a5_raw.bin`。
- **深度项终态**：**I45 ✅ / a9 ✅ / latte ✅ / a5 ✅（生成链闭环）/ hi8 ⚠️ 边界**；仅剩登录态外部边界。

## 2026-11-01 更新（可选深度项 VM 终态）

- **VM 静态解码完成**：入口 0x100974c88（唯一 BL 调用者 0x96f528）；两级 opcode 表 0x101c9fc80 → 0x101c9fb10；
  238/256 handler 有效；nops 表 163/256（0x0e=3/0x0f=4/0x19=5/0x1c=4/0x22=2）；关键语义 0x0e=类型化取值 helper
  0x10097d140、0x0f=native_call、0x1c=40+ 路多态分派（表 0x100979f00）、0x22=vm_reg load；52 个 program 全量 1024B
  （g1=11→a2/hi8、g2=65→a9 key、g3=152→a5）。证据 `static_sig/VM_FINAL_STATUS.md`、`DEEP_ITEMS_FINAL.md §4`。
- **VM 内层执行不可恢复**：R225/R226 每次 vm_call 仅入口 1 条 dispatch（pc=x6、x24=1），无 0x974cb8 内层 trace；
  R226 仅 52/1869 次有首调用 regs/ctx 快照；R225 inp=请求 payload、outp=共享 scratch，不含 pc/寄存器状态。
  证据 `device/evidence/r225_a5_wire_vm.json`、`r226_vm_full.json`。
- **设备侧阻塞**：11:06 后 SDK crash 上报/VM 触发被节流（R227/R227b 三次 0 事件；attach 稀疏命中证明 hook 有效）。
- **恢复条件**（新会话/换机/SDK 冷却 ≥数小时）：`_vm_state_machine.py` + `r227b.py` 全量 regs/ctx/inp/outp、0x974cb8 内层 dispatch、
  bridge/sched/SSL seq 对齐（判定 vm_call>100 且 state>1000）；详见 `docs/MAINLINE_GAPS_20261031.md` §2.15。
- **三可选深度项终态**：hi8=可选边界（服务端不校验 a2）；a5=SERVER_ISSUED/VM 字符串（已闭环到创建点）；
  a9=结构闭环+运行期 key/sched（公式需 VM 内层）。均不阻塞交付。

## 2026-11-01 更新（设备侧 VM 采集最终边界：4 次失败 / 2h13m 冷却仍节流）

- **R228 探测发现 pkill 静默失败**：旧 UUTIX 进程存活 2h+，R228 attach 结果不可信；R229 已 kill 旧进程，
  全新进程 attach 基线 **vm=1/guard=1**（正常启动基线 1–3 次，probe 阈值不可达）。
- **R229-A 真实验证**：冷却 **2h13m**（11:37→13:50）+ 全新手工崩溃（`access violation accessing 0x1`，pending False→True）
  + spawn + 150s 全量 hooks（每 vm_call pre/post、0x974cb8 内层、handler、mode 0x3a0 定向 last_guard_w1、bridge/sched/SSL）
  → **vm_call=0 / state=0 / bridge=0 / sched=0 / wire={}**。
- **累计 4 次采集失败**（旧 pending / 强制新 crash / 冷却+手工崩溃 / 2h13m 冷却+手工崩溃）→ **SDK 节流/frida 检测
  在设备侧持续生效，为最终外部边界**（非 hook/地址问题，attach 模式有命中）。
- **恢复条件**：**换设备 / 全新安装 / 数天冷却后再试**；命令 `R227B_COOLDOWN=0 R227B_WAIT=150 python r227b.py`
  （增强 hook 已保留；判定 vm_call>100 且 state>1000）。证据 `device/evidence/r228_verdict.json`、`r228_probe.json`、
  `r229_verdict.json`、`r229_vm_state.json`、`r229_run.log`、`device/REPORT.md`（587 行）。
- **交付影响**：可选项（hi8/a5/a9）服务端均不校验 → **不阻塞交付**。

## 2026-11-02 更新（设备侧最终边界：R230 ≈24h 冷却仍失败 = 5 次失败终局）

- **R230**：冷却 **≈24h**（11-01 14:00→11-02 13:44）+ 全新手工崩溃（`access violation accessing 0x1`，pending False→True）
  + spawn + 180s 全量 hooks → **vm_call=0 / state=0 / bridge=0 / sched=0 / wire={}**。
- **累计 5 次失败**：旧 pending / 强制新 crash / 2h 冷却 / 2h13m 冷却 / **≈24h 冷却**。
- **对照事实**：app 业务路径正常（uiopen 启动成功、首页正常、用户确认）→ 业务链路正常、crash/mtgsig/VM 链路被
  SDK 节流/检测持久阻断（非 hook/地址问题，attach 模式 vm=1 证明有效）。
- **未覆盖项**：mode 0x3a0（hi8 生成程序）定向 vm_call 未被设备侧覆盖（设备侧不可补）。
- **恢复条件最终版**：**换设备 / 全新安装 / ≥数天冷却后再试**；命令 `R227B_COOLDOWN=0 R227B_WAIT=180 python r227b.py`
  （判定 vm_call>100 且 state>1000）。证据 `device/evidence/r230_verdict.json`、`r230_run.log`、`device/REPORT.md`（589 行）。
- **交付影响**：可选项（hi8/a5/a9）服务端均不校验 → 不阻塞交付。

## 2026-11-02 更新 v2（9 次失败 / 服务端设备指纹级节流 = 最终外部边界）

- **R232-A 清 app 数据容器**（SDK 缓存/mmkv/cipstorage 重建，app 正常）→ 0；
- **R233 卸载 + appinst 重装**（新 bundle UUID、IDFV 重置；备份就绪 47MB/7.2MB/21.6MB）→ 0；
- **R234 清 keychain 9 项**（`com.sakguard.device.identify`、`outidinfo`、`sharkV2`、`PKTunnel`、ONI 身份链等，rc=0）→ 0；
- **R235 两假设排除**：dfp 监控（正常启动 150s 内 report.meituan.com 30×200、o1/m4/bd0 正常，未见 appsec-mobile
  dfp 注册请求）；**完全复刻成功机制**（mainline_crash.py --warmup 30 → SSH `kill -SEGV`，真实 SIGSEGV、
  crash.reports/meta.reports 生成、crashedLastLaunch=true、activeDuration 30.1s）→ spawn + 170s hooks → **仍 0**。
- **累计 9 次失败**（R227 旧 pending / R227 强制新 crash / R227b 2h / R229-A 2h13m / R230 ≈24h / R232-A / R233 / R234 / R235）
  → **本地一切可重置项（data/keychain/IDFV）+ 真实崩溃机制均无效 ⇒ 服务端设备指纹级节流为最终外部边界**；
  **仅剩 D：换设备 / 全新 iOS 安装**（恢复命令 `R227B_COOLDOWN=0 R227B_WAIT=180 python r227b.py`）。
- **交付影响**：可选项（hi8/a5/a9）服务端均不校验 → 不阻塞交付。

## 2026-11-03 更新（mtgsig 白盒终态）

> 口径：只认白盒/完整输入/跨样本独立验证；R173-C/R178 patch 仅消费侧证据，不作为算法还原依据。语料=13 份 `crash_pairs`
> mtgsig + R242 正常启动独立样本 = 14 样本。完整 12 字段谱系见 `docs/MAINLINE_GAPS_20261031.md §2.16`、
> `static_sig/MTGSIG_LINEAGE.md`。

- **已白盒且逐字节**：**a7** = base64(AES-128-CBC(k1=meituan1sankuai0, IV=ascii 0102030405060708,
  PKCS7("1"+本地身份a8+"1"+%08X(ts)))) **14/14**（含跨 install R242 独立样本；R243 直接观测该 AES 输入；R247 out==wire）；
  **a7 嵌入 a8（XOR28）** 14/14；wire a8 XOR28 16 份语料 13/13；**a2 lo8=AFFINE57(hi8)⊕D7** 14/14；**h2 输入层 13/13**；
  常量 a0/a3/a4/a6/x0 14/14。
- **结构/管道闭合**：**a9** = 6B 头 `777d3c7df75b` + AES-128-CBC(PKCS7(zlib(173B JSON)), K_launch, IV=ascii) 结构 14/14
  （R243 实测 key `864935c1…`+AES in→解密 3/13 语料；R247/R250 AES 对）；**a5** = base64(64B 头+167..172B 体) 结构 14/14，
  a5_src 多段 base64（312 段=a5），上游 guard2 0xa20/desc `0x101707e84`（2592bit/91 instr）。
- **未闭（U）**：hi8 exec 值层（候选 0/13）、a5 算法（VM 内部）、a9 K_launch 派生（VM/native 16B）、a1 源（跨重装不变=持久身份）、
  a10 gstate、wire a8 dfp 分支（R242 `ca1fae…` 非 XOR28）。
- **设备侧终态（R246–R251）**：六轮仅 **R242** 一次 wire 成功；上传实例=带 pending 正常启动实例，**~537ms 内处理完 report
  后冻结/退出**，frida 窗口无法同时满足 → 动态 wire 在当前设备不可再采；恢复=**新设备 / 清空 UUTIX 数据重造全新状态**。
- **产出**：`scripts/uutix_mtgsig_pure.py` + `scripts/uutix_mtgsig_verify.py` → **14 样本 44/44 PASS**。

## 2026-11-03 更新（mtgsig 设备侧终态 R266 版）

- **设备侧动态 wire 捕获终结**：R246–R266 共 **11+ 轮**（pending 制造 / 上传实例 pid 轮询 attach / CFURLRequest+SSL+task 多层
  hook / reboot 清冻结 / 干净重装）**仅 R242 一次成功**，其余 0 事件或无上传。
- **机制/不稳定证据**：早期 attach（≤0.3s）→ 冻结（g2 111–186）；延迟 0.8–3s attach 不冻结（g2 833–1973）但常无上传；
  pending 后首次启动不稳定（R264 4.85s 自崩+二次启动但 attach 晚；R265 存活 60s+ 不崩；R266 2.67s 退出不重启）
  → palera1n rootless + AppSync 环境 crash 上报路径不稳定。
- **CFNetwork 正确 header API 已定位（R263）**（iOS 15 无 `CFURLRequestSetHTTPHeaderField`）：
  `CFURLRequestSetHTTPHeaderFieldValue`(0x182008d94)/`SetMultipleHTTPHeaderFields`/`AppendHTTPHeaderFieldValue`/
  `CFHTTPMessageSetHeaderFieldValue`（`r263_hdrhook/exports_probe.json`）。
- **结论**：hi8/a5/a9 无法再补运行向量；**A（算法完全还原）需换设备**，或**长期常驻 hook / 系统级抓包**（不依赖 crash 窗口
  attach 时机）。白盒成果不变：a7/a8-身份/lo8/h2/常量已逐字节（verify 44/44）；a9/a5 结构闭合；6 字段 U。
- 证据 `device/evidence/r263_summary.json`、`r263_hdrhook/exports_probe.json`、`r264_summary.json`、`r265_run.log`、
  `r266_summary.json`、`r266_run.log`、`device/REPORT.md`（623 行）、`static_sig/MTGSIG_LINEAGE.md §5`。

## 2026-11-03 更新（mtgsig 白盒独立复核 S10 终检全 PASS）

- **独立复核（offline-verifier，S0–S10，纯离线）全 PASS**：**S9_final 12/12 PASS、S8 21/21、S7 字段分级 13/13、
  终版不通过项=无**。
- **无回归**：`uutix_mtgsig_verify.py` 实跑 **44/44**；R242 单样本逐字节复现 **a7=True / a8_wire=True / a2=True**；
  陈旧串 6/6 消除。
- **修正链全部到位**：F1–F6 + C1/C8 + N1（`--a8-wire` help 明确“R242 类 dfp 必须显式传”）。
- **版本锚点（sha256 前 16 位）**：`uutix_mtgsig_pure.py`=`0c00436b198e9c55…`（147 行）、`MTGSIG_LINEAGE.md`=
  `c343c7f8ff10006a…`（109 行）、`uutix_mtgsig_verify.py`=`05f3b9ec19600f21…`（178 行）。
- **口径不变**：可复现 7 类（a7、a7 身份 a8、a2 lo8、h2、a0/a3/a4/a6/x0）/ a9·a5 结构闭合 / **6 项 U 不变**
  （hi8 exec 值层、a5 算法、a9 K_launch 配对、a1 源、a10 gstate、wire a8 dfp 分支）；设备侧终态（换设备/常驻 hook 才能继续）。
- 证据 `static_sig/MTGSIG_FINAL_CROSSCHECK.md`、`mtgsig_final_crosscheck.json`、`mtgsig_crosscheck_final.py`。
