# UUTIX 主线残余缺口清单（2026-10-31）

> 本文件是**当前剩余项的唯一入口**：逐项写「缺口 / 已有证据 / 恢复条件 / 证据等级」。
> 历史终局对账见 `docs/MAINLINE_DELIVERY_FINAL_20261029.md`；过程审计见 `docs/AUDIT_20261029_MAINLINE.md`；
> 实时战果见 `artifacts/mainline_run/STATUS.md`；本次更新（2026-10-31）核心战果：**mtgsig a2[8:16] 实用口径闭合**。
>
> 口径：只写有落盘证据的内容；不确定项一律标「**待验证**」；不把"待验证"表述为结论。

## 1. 残余总表（2026-10-31 18:40）

| # | 残余项 | 状态 | 缺口（一句话） | 恢复条件 |
|---|---|---|---|---|
| 1 | **I45 载荷 + latte 内层** | ✅ **均闭环（R201）**：I45 944B ✅ 逐字节；latte 全链 ✅（part1 RSA + part2 AES-CBC+zlib） | I45：AES-128-CBC+PKCS#7，key=`34281a9dw2i701d4`、IV=`0102030405060708`，944B→942B JSON+0202、重加密 sha 一致；latte：part1=RSA(serverPub, sessionKey, 128B)（3/3 SecKeyEncrypt 逐字节）；part2=AES-128-CBC(key=80269c17…, IV=ascii, zlib(嵌套 MTG 7917B))→4544B，双向验证（明文 sha256 775a2664…）；证据 `I45_944B_CLOSURE.md`、`LATTE_PART2_CLOSURE.md`、`r201_latte_4496_full.json`、`r201_part2_decrypted.json`、`r201_part2_plain.bin` | 无需（均已闭环） |
| 2 | **siua / Medusa** | 🟡 游客态 nil / 静态疑死代码 | siua=header 字段（7/7 nil、无独立请求）；Medusa 主程序无静态调用者（selector 槽 0 引用；R150 无 medusa 域名） | hook Medusa 入口 IMP 观察；siua 非空需触发上报路径（游客态，待定位） |
| 3 | **authorization 登录态边界** | 🟡 **登录态无样本**（游客态已闭合 4/4） | 游客态 4/4 PASS（201 auth-adjacent）；仍缺登录态 Token 非空/POST body/params/query method 边界样本 | 登录态或带 body 的签名请求样本（`AUTH_GUEST_RESULT.md`，static 批量复算进行中） |
| 4 | **mtgsig 数据面 a2/a5/a9** | ✅ **实用已闭合（服务端均不校验；R173-C/R178）**；a9 ✅ 结构闭环；a5 ✅ 生成链闭环 | a2 三模式 + a5/a9 四模式 patch → 全 200；a9=`6B头 777d3c7df75b + AES-128-CBC(zlib(JSON), K_launch, IV)`（K 运行期 VM 派生）；a5 创建点 0x86eb3c/strdup 0x857f28、上游 VM 0x979a14（链内 0 base64/AES） | 数据面无需（实用闭合）；a9 可选=sched hook；a5 可选=hook 0x86eb3c x0/0x857f28 onEnter/0x86f328 x2 |
| 5 | **composite/T36/h2/lo8** | ✅ **已闭式** | composite=17B+body[:16200]+mtgsig段；T36=P⊕repeat36(gstate&0xFF)（P 36B `T36_P.json`）；h2=SHA1 双哈希（R169 6/6+R168 4/4）；lo8=AFFINE57(hi8)⊕D7（176 对 57 位 0 误差、oracle 60/60） | 无需 |
| 6 | **文档回写** | ✅ 完成（R197 深度项收尾版） | 主线 6 份文档同步 R191–R196（I45 闭环、a9 结构闭环、a5/latte/hi8 边界） | — |

## 2. 逐项详情

### 2.1 mtgsig a2[0:8]（hi8）——byte-exact（可选；实用已闭合，见 §2.10 首行）

> **2026-10-31 深夜更新（R173-C）**：本项已**从"交付残余"降级为"可选 byte-exact"**——服务端不校验整个 a2
> （三模式 patch 全 200，`device/evidence/r173_ssl_a2patch.json`），实用交付无需 a2 生成式；以下内容保留为
> byte-exact 复刻（保真版）的进行中记录，不再阻塞主线交付。

**已闭合（证据充分）**

- 数据面分解：`a2 = hex(hi8 ‖ lo8)`；`lo8 = AFFINE57(hi8) ⊕ D7` 已实用闭合（见 §2.6），**hi8 = a2[0:8] 仍为残余**。
- **hi8 来源 = native v6 worker 输出缓冲首 8B**：R12/R15/R16 三次同 launch 命中，归档 **10/10 档规则成立**
  （`device/REPORT.md` ROUND12/15/16；`static_sig/REPORT_DATA.md` §12 各轮）。
- **输入面四档全定（R11c/R12 实测）**：`composite = "POST /perf/crash "(17B) + pair.body_wire[:16200] + mtgsig_JSON−a2`；
  composite 总长 = 16217 + |JSON|：

  | 档 | \|JSON\| | composite 总长 | 同 launch a2 |
  |---|---|---|---|
  | ROUND8 | 694 | 16911 | `bf53d20a…` |
  | ROUND11c | 822 | 17039 | `929d6079…` |
  | ROUND12 | 689 | 16906 | `c2f3eedd…`（与 pair6 逐字节重建 PASS） |
  | ROUND9 | 1390 | 17607 | `12df316f…` |

- **m7 = SHA-1 双哈希（R14 真机实测逐字节 PASS）**：
  - `T = x19[:36] ‖ 00×28`（36B 有效 + 补零；同 launch x19 头恒定）
  - `P36 = T ^ 0x36`、`P5c = T ^ 0x5c`（`P5c = P36 ^ 0x6A` 逐字节）
  - `h1 = SHA1(P36 ‖ composite)`、`h2 = SHA1(P5c ‖ h1)`
  - 16910 档实测：`h1 = 6a6a98a7…`、`h2 = e480881302fa18132c0423f846bd6fe9476abac6`；h2 == `r14_m7_x4_in16910_4096.bin` 头 20B
  - x4 缓冲 = h2 输出缓冲；x19 = 模板 T 缓冲；length = in+64 验证（3172→3236 等）
- **worker 链**：`0x10095b884` → `0x95b93c` → 实体 `0x95ba54`；worker 返回内存前 8B == 同 launch a2 前 8B
  （R12/R15/R16 多次一致）；R17b 显示 `[ret]=a2[0:8]`、`[ret+8]` 为预写值，a2[8:16] 由 worker 返回后写。
- **worker 返回结构线索**：`[ret+16:] = "com.maoyan.uutix"`（bundle 串）→ buf 为混合结构，hex 只取前 16B
  （`REPORT_DATA.md` §12 各轮）。

**缺口（待验证）**

1. `composite → hi8` 的**闭式**：m7 的 h1/h2 是 20B SHA-1 输出，hi8 是 8B；二者对齐关系（取 h2 前 8B？
   某偏移/字节序/位混合？）尚未用干净样本判定——现有归档里 h2 头 20B 与 hi8 未做全量对账。
2. `chunk1 全量字节`：composite 首段（`"POST /perf/crash "` + gzip body[:16200]）可离线重建，但 worker 实际
   读取的 **chunk1 全量**（及 x8 sret 返回结构、x19 模板）尚未整体落盘 → 精确输入面仍缺运行期量。
3. x19 模板 `T` 的 36B 有效内容来源（R14 五路头恒定，但生成规则未定）。

**恢复条件/下一步**：device R150 采 **chunk1 全量 + worker x8 sret + x19**（Lead 已排期，**采集中**）→
按 `static_sig/A2_HI8_PLAN.md` §3 流程：重建 composite → 复算 h1/h2 → 与 hi8 做位/字节偏移对齐 →
用归档 10 档验证。若 R150 数据到前无法闭环，则该项保持"已知来源、闭式待验证"。

### 2.2 mtgsig a5 / a9

> **2026-10-31 深夜二更新（R178）**：a5/a9 **已实用闭合**——SSL 明文 mtgsig 头内 patch a5/a9/a5+a9（等长随机 base64）
> 四 launch 全部 200 OK（`device/evidence/r178_a5a9_patch.json`）⇒ 服务端不校验 a5/a9，crash 只需结构合法；
> 以下内容保留为 byte-exact/离线解密（可选）记录，不再阻塞交付。

- **a5 = 64B（每样本随机头）+ L**，L∈{169,170,210,211}（非固定 234B）；64B 头非静态模板。
- **a9 = 6B 头 + n×16 块**：n∈{3,9,18,33} → 54/150/294/534B；头随模式变（54B 头 `777d3c7df75b`、
  534B 头 `7f9ebde1be9a`/`7b6f77efde3c`、294B N=18 见 R20）；AES 类块密文候选。
- **a10 中段 = 全局 gstate u32@0x1020590d0**（ROUND9=232 精确相等）。
- 长度随请求内容变化，且大模式样本也是 `/perf/crash` 本体（旧"crash 恒 234/54"已更正）。
- **缺口**：动态脚本 `sakguard_dyna_crash_sig` + 动态配置 key（k3 等）——**外部材料**（触发脚本加载的 launch 才能采）。
- **恢复条件**：H20 脚本 blob + 动态配置全量 → 对 a5/a9 的 AES 类结构做 key/IV 判定；证据
  `static_sig/REPORT_V6.md`、`REPORT_DATA.md`。

### 2.3 I45 投递链（latte 内层）

- 静态 C1：`n6FlSj8h` 装配 → 分发 block `0x1008e9b2c`(type 8/9) → NativeBridge op=2 @`0x1008ea460` → 944B
  → base64 1260 → `SAKDataUtil handle:...` `0x1008b5da0` → `dataHandle:code:sr:` `0x1008b841c` → NSURLSession POST
  （octet-stream + `mtgver 6.0`；host∈{dynamicf/appsec-mobile/msp}，7 个咖啡端点）。
- 实机：每次 launch **5×`POST /api/latte`**（MTG v6 信封 6284–6368B）→ 投递通道实锤；
  I45 944B 密文**未**在 envelope 内层逐字节命中。
- 加密驱动口径更正：主路径 = 单块驱动 `0x100854a5c`（逐块；整段 `0x1008551bc` 不是主路径），
  一次 launch 17 段/1008 块（旧"1/68 稀有"为 hook 挂载时机问题）。
- **恢复条件**：抓 latte seg2 生成点/内层 key（可 hook，需解锁窗口）；证据 `static_i45/REPORT.md`、
  `device/evidence/latte_scan/`。

### 2.4 siua / Medusa

- **旧结论"需登录态"已更正为"游客态可采（无需登录）"**（Lead 2026-10-31 更新）。
- 证据：R150 游客态采样 **83 req / 83 resp 成功**（`device/evidence/r150_guest_reports.json`，note="游客态"），
  host 覆盖 uutix-p0/report.meituan/appsec-mobile/o1.d.meituan 等；**但 `keyword_hits=[]`、`siua_hits=[]`、
  `medusa_hits=[]`** → 本会话未触发对应上报。
- **缺口**：siua/Medusa 的**触发条件**（游客态下哪条路径会发）；**待验证**。
- **恢复条件**：游客态下触发对应上报路径后采样本（无需账号）；触发面可沿
  `docs/RISK_SURFACE.md` / `RE_PROGRESS §3.32–3.39` 已梳理入口做定向 hook。

### 2.5 authorization 边界（token 非空 / 带 body / query method）

- 公式与生成点已闭合（`static_auth/REPORT.md`：4/4 真机线报文 + hook；`uutix_mapi_sign.py --selftest 7/7`）；
  但三个**边界分支**只有静态证据：TOKEN 非空位置、body params 参与签名、query `method` 优先级。
- 证据：R150 游客态 83 请求中 `authorization`/`key`/`mtgsig` 均 **0 命中**
  （`device/evidence/r150_auth_bounds.json`，note="游客态 authorization 边界"）→ 边界样本仍未采到。
- **缺口**：边界场景真实样本（token 非空/带 body/query method）；**待验证**。
- **恢复条件**：触发带签名的 appVersion/业务请求后采样本（可能需登录/特定页面）。

### 2.6 附：a2[8:16] 实用口径闭合（2026-10-31，已交付部分）

- `lo8 = AFFINE57(hi8) ⊕ D7`；**176 对真机 57 位零误差**（`A2_FINAL_VALIDATION.json → real_a2_validation`）；
  oracle g(c,P) **60/60**（R133/R134/R135 各 20/20，`oracle_validation`）。
- **服务端验收 R147**：`/perf/crash` 的 mtgsig a2 原地 patch（D7=0 / D7=0x60）→ **三轮响应全 200**（baseline 亦 200），
  patch 已传播到 wire（sent_a2==after_a2 逐字节）；→ **服务端不校验 7 位**，实用纯算 a2 成立。
- byte-exact 需运行时 D7（96 状态族，`D7 = lo8 ⊕ AFFINE57(hi8)`）。
- 证据：`static_sig/A2_LO8_PURE_CALC.md`（§1–§14）、`A2_FINAL_VALIDATION.json`、`ORACLE_D_MODEL.md`、
  `device/evidence/r147_a2patch_wire.json`、`device/REPORT.md`（ROUND116–147）；工具 `static_sig/a2_lo8_compute.py`。

## 2.10 2026-10-31 晚间更新（R164–R181，最新状态）

| 项 | 新结论（均为落盘证据） |
|---|---|
| a2（整体） | **✅ 实用已闭合（2026-10-31 深夜，R173-C）**：SSL 明文 mtgsig 头内 patch a2 三模式（baseline / hi8 随机+lo8=AFFINE57 / 全随机 32hex）→ `/perf/crash` 三模式**全 200 OK、body "OK"** ⇒ **服务端不校验 a2（含 hi8/lo8）**，任意 32hex 可接受；保真版 lo8=AFFINE57(hi8)⊕D7（hi8 可任意）；byte-exact 仅可选（R175 合成 200 对）。证据 `device/evidence/r173_ssl_a2patch.json`、`r175_synth_worker_full.json`、`r175_synth_composites/` |
| composite / T36 / h2 | **✅ 已闭式**：`composite = "POST /perf/crash "(17B)+body[:16200]+mtgsig段`；`T36 = P ⊕ repeat36(gstate&0xFF)`（P 36B `static_sig/T36_P.json`，8 窗口验证：R169 3 launch 完整 36B + R166/R167/R168/R9）；`h2 = SHA1(((T36‖0^28)^0x5c)‖SHA1(((T36‖0^28)^0x36)‖composite))`（R169 6/6 + R168 4/4；R16/R14 历史窗口）。gstate 暴露点 = crash 流 mtgsig `a10` 中段（`a10="5,<gstate>,1.1.6"`；R9=232、R16=14 双验证）。**正常流 composite 不含 gstate**（R169 6 个 composite 全扫无该字段）→ 正常流离线需 gstate 另一来源（hook getter `0x10086bf98`，写点未定位 → 待验证）。证据 `T36_AND_HI8_STATUS.md`、`R168_T36_VERIFY.json`、`r169_pairs.json`、`r167_composite.bin`、`r168_m7_full.json` |
| a2[0:8]（hi8，byte-exact 可选） | **🟡 可选/进行中（不阻塞交付）**：实用上服务端不校验 a2（见上首行 R173-C）；byte-exact hi8=worker ret16[0:8]；已采 (h2,out16) 8 对 + R171 250 对（缺 h2）+ R175 200 对（含 h2_calc/out16/composite）；正按 guard2 (h2→out16) 拟合（`A2_HI8_RESULT.md`/`GUARD2_EMU.md`/`R171_WORKER_SYNTH_ANALYSIS.md`/`r175_synth_worker_full.json`） |
| a5 / a9 | **🟡 结构定版 + 运行期 key 缺口**：a5=64B 头 + **170B**（小档）；a9=6B 头 `777d3c7df75b` + **3×16B**（小档；历史 n∈{3,9,18,33}）；AES 直解 10 key 变体×ECB/CBC×IV/切片 **0 命中**（`A5A9_RESULT.md`）；R166 采 56 个 dyn blob（`device/evidence/dyn_blobs/`，无 `sakguard_dyna_crash_sig` 名）。**恢复条件**：按 `A5A9_KEY_FROM_BLOBS.md §7` + `R173_CRYPTO_HOOKS.json` 在下一次 `/perf/crash` 窗口 hook CCCrypt/CCCryptor/CCHmac/SecItemCopyMatching/SecRandomCopyBytes/LBCommunication.aesCbc → key/IV/明文 |
| authorization | **🟡 游客态公式 4/4 PASS**（R164：201 auth-adjacent 事件；md5src 0x9aaf60 直接对拍 `3d814e42…`）；Token 空串变体 PASS、`nil→None` 变体 FAIL（未触发）；**仍缺** Token 非空/POST body/params/query method 边界样本（`AUTH_GUEST_RESULT.md`） |
| siua / Medusa | **siua=header 字段**（7 次 setValue `siua` value 全 nil → 游客态恒空、无独立请求；mtgsig a9 与 siua 是两回事，`AUTH_GUEST_RESULT.md §3`）；**Medusa 静态疑死代码**：类 0x101fc1d90 上报链完整但主程序无静态调用者（selector 槽 0 处引用），R150 83 req 无 medusa 域名 → 需 device hook 入口 IMP 观察（`SIUA_MEDUSA_PLAN.md §2.4`） |
| I45 投递链 | **🟡 helper 身份更正**：0x1008b5da0=`SAKDataUtil handle:data:rCount:sr:reGetHandler:completion:`（URL 下载/重试路径，**不是** latte 信封 helper）；latte 信封字段名静态 raw.find=-1（运行时构造/解密）；latte body=首启生成缓存静态签名 blob（逐字节 `plain=((b&7)<<4)|(b>>4)`）；`@data` seg2=4544B 真加密；生成时刻早于常规 hook 窗口（`LATTE_HELPER.md`） |

## 2.11 2026-10-31 深夜二更新（R178/R180：数据面实用闭合）

| 项 | 新结论（落盘证据） |
|---|---|
| a2 | **✅ 实用闭合**：R173-C SSL 明文 mtgsig 头内 patch 三模式（baseline / hi8 随机+lo8=AFFINE57 / 全随机 32hex）→ `/perf/crash` 全 200 OK、body "OK" ⇒ 服务端不校验整个 a2（含 hi8/lo8）。证据 `r173_ssl_a2patch.json` |
| a5/a9 | **✅ 实用闭合**：R178 SSL 明文 mtgsig 头内 patch a5/a9/a5+a9（等长随机 base64）四 launch（baseline/a5/a9/both）→ 全部 200 OK ⇒ 服务端不校验 a5/a9。证据 `device/evidence/r178_a5a9_patch.json`、`r178_run.log` |
| mtgsig 数据面 | **实用闭合**：crash 上报 mtgsig 只需 JSON 结构 + a0/a1/a3/a4 等字段合法；已闭式层 composite/T36/h2/lo8 全部落盘（T36_P/双哈希/57 位仿射） |
| byte-exact a2 | **可选/进行中（不阻塞）**：R175 200 对拟合 127/128 输出位不一致（非线性/缺输入）；下一步补实际 h2（m7 leave x4）+ guard2 全参（x22/personality）后重拟合（`A2_HI8_FINAL.md §4`）；a5/a9 key hook 清单 `A5A9_HOOK_EXEC_CHECKLIST.md` |
| 仅存残余 | **I45 latte 内层（可选）、siua/Medusa、authorization 登录态边界**；不再是 mtgsig 数据面 |

## 2.12 最终残余清单（2026-10-31 终版）

**结论：主线数据面 + 上报链实用口径全部闭合；仅剩「可选深度项」与「登录态外部边界」两类，均不阻塞交付。**

| 类别 | 项 | 状态/说明 | 证据 |
|---|---|---|---|
| 可选深度项 | I45 latte part2 明文/key | 结构全解；服务端不校验 @data（R183 三模式 200）；part2=AES-CBC 密文、part1=RSA-1024 块；76 条 CCCrypt 无 4496/4544/128 长度命中 → key 未抓（RSA+AES 混合，wire 不可离线解） | `I45_LATTE_RESULT.md`、`r183_latte_fullpatch.json`、`r183_latte_crypto.json` |
| 可选深度项 | byte-exact a2（hi8） | 服务端不校验 a2（R173-C 三模式 200）；R175 200 对拟合 127/128 输出位非线性 → 未闭式；仅影响复刻历史/未知检测面 | `A2_HI8_FINAL.md`、`A2_HI8_FINAL.json` |
| 可选深度项 | a5/a9 byte-exact/离线解密 | 服务端不校验 a5/a9（R178 四模式 200）；结构定版（a5=64B头+170B、a9=6B头`777d3c7df75b`+3×16B）；key hook 清单已备 | `A5A9_HOOK_EXEC_CHECKLIST.md`、`r178_a5a9_patch.json` |
| 登录态外部边界 | authorization 登录态边界 | 游客态公式 4/4 PASS；登录态 Token 非空/POST body/params/query method 无样本 | `AUTH_GUEST_RESULT.md`、`r164_coldstart_headers.json` |
| 登录态外部边界 | siua/Medusa 触发 | siua=header 字段（游客态恒 nil）；Medusa 主程序无静态调用者（疑死代码/外部 SDK） | `SIUA_MEDUSA_PLAN.md`、`AUTH_GUEST_RESULT.md §3` |

**已闭合/可交付**：四头 G1–G4（含服务端判官 L3/L4、business 签名、身份材料）；mtgsig 数据面（a2/a5/a9 不校验 + composite/T36/h2/lo8 闭式）；I45 latte 结构全解 + 重放可行；authorization 游客态 4/4。

## 2.13 最终边界表（2026-10-31 R189/R190，可选深度项 = CLOSED_AS_BOUNDARY）

| # | 项 | 边界结论（已证） | 证据 | 恢复条件 |
|---|---|---|---|---|
| 1 | **latte（I45 投递 @data）** | **CLOSED_AS_BOUNDARY**：可判定 = RSA 包裹 AES——part1=RSA-1024(serverPubKey, sessionKey16)、part2=AES-CBC(sessionKey)；私钥在服务端 → **wire 离线不可解** | R188 实测 16B `19fa0ed1…` 经 RSA-1024 →128B（call site 0x1008adee0，stub `_SecKeyEncrypt` 0x1015eeeec=same stub as SecKeyDecrypt/Encrypt 导入口）；part1=128B/part2=281/284 AES 块；`A5A9_LATTE_KEY_BOUNDARY.md §2/§5.1`、`r188_crypto_pairs.json` | 运行期 hook `_SecKeyEncrypt` 0x1015eeeec onEnter（x2=plaintext 16B=sessionKey；或 call site 0x1008adee0 后读 x2/x3）→ 再 hook AES 输入/IV 解 part2；服务端不校验 @data（R183-C）→ 交付层面重放/任意 @data 已足够 |
| 2 | **a5/a9（/perf/crash mtgsig）** | **CLOSED_AS_BOUNDARY**：key 离线不可得（14 个 RSA token 非 key、17 对 CCCrypt 不匹配、98 key 矩阵 29,400 次 0 命中）；疑似自定义 AES/脚本派生；**未见 RSA 包裹证据** | R188：14 对 SecKeyDecrypt=PKCS#1 v1.5 type-1 **签名验证**（payload 32-hex token，含 `c4ca4238…=MD5(1)`）；17 CCCrypt 归属 SCRReportSink/Medusa/NV/LBCommunication，dataIn 长度无 170/48/234/54；`A5A9_LATTE_KEY_BOUNDARY.md §1/§3/§4`、`r188_crypto_pairs.json`、`r188_decrypted_keys.json` | 运行期 hook 自定义 AES `0x1008551bc`（整段 wrapper）→ `0x100854a5c`（单块驱动）onEnter dump key/IV/输入/输出；候选编排 `0x10088025c`（guard 0x96cf90 ×8 + AES wrapper ×1）；或 json_add `0x8578f4` / a5/a9 明文 buffer dump；服务端不校验 a5/a9（R178）→ 不阻塞交付 |
| 3 | **hi8 byte-exact（a2[0:8]）** | **CLOSED_AS_BOUNDARY（可选）**：349 对 GF(2) 拟合残差 127/128、留出随机 → 非仿射；合成 hook 记录错位（x2≠T36，实际 T36=d7f3…/gstate 0x95）已定位；需真实 m7 流逐 launch 采样（2–3 对/launch，低 ROI） | `HI8_FIT_V2.md`（350 对去重 349；h2_16 rank129/残差127；h1/T36/composite 摘要/len 全残差 127；R185 实际 T36 重算仍 127）；`r185_synth_full.json`、`r187_guard2_clean.json`、`HI8_FIT_V2.json` | 真实 m7 流逐 launch 采样（2–3 对/launch，记录 actual h2+T36+x19/composite）再拟合；或 guard2 级合成 200+40 对（控制 20B h2、x22/args 固定）；服务端不校验 a2（R173-C）→ 可选、不阻塞 |
| 4 | **其余外部边界** | **外部边界（非本机可闭合）**：siua 游客态恒 nil；Medusa 静态疑死代码（主程序无静态调用者）；authorization 登录态 Token 非空/POST body/params/query method 无样本 | `AUTH_GUEST_RESULT.md §3`、`SIUA_MEDUSA_PLAN.md §2.4`、`r164_coldstart_headers.json` | 登录态样本/触发路径（外部账号或定向触发）；游客态可采但本会话未触发 |

## 2.14 深度项终态表（2026-10-31 R191–R196 收尾）

| # | 深度项 | 终态 | 证据 | 恢复条件 |
|---|---|---|---|---|
| 1 | **I45 944B 载荷** | ✅ **CLOSED（逐字节闭环）**：`AES-128-CBC+PKCS#7`，key=ASCII `34281a9dw2i701d4`、IV=ASCII `0102030405060708`；944B 密文→942B JSON（45 字段 I1–I45）+`0202`，重加密逐字节一致（sha256 `6ecd5954…`） | `static_sig/I45_944B_CLOSURE.md`、`device/evidence/r192_i45_closure.json`、`r192_aes_calls.json`、`r193_wrap_full.json`、`r193_blobs/` | 无需（已闭环；可离线生成/校验） |
| 2 | **a9 生成式** | ✅ **结构闭环（key 运行期）**：`a9 = 6B 头 777d3c7df75b + AES-128-CBC(zlib(JSON), K_launch, IV=0102030405060708)`；crash 实例 K=`864935c106e2e7956f1dd012116a9462` 重加密==wire a9[6:]；K_launch 每 launch VM 派生、**离线不可得** | `static_sig/A9_CLOSURE.md`（+.json）、`A9_KEY_DERIVATION.md`、`device/evidence/r193_wire.json`、`r193_wrap_full.json`、`r193_blobs/` | 运行期 hook sched `0x10085451c`/`0x10085481c` onEnter 读 x0（已可用）；要公式需 backtrace/硬件写断点定位 8B seed |
| 3 | **a5 生成链** | ✅ **CLOSED（R216–R220：VM/native 链）**：创建点 = **0x86eb3c 调 0x857f28 strdup**（cstr==wire a5，312 chars 逐字节；strdup 1506 次、parser/rawstr=0）；上游 = VM/响应（0x979a14 SAKGuard 自定义 VM → 0x96004c VM→native 桥 → 调度 thunk 0x85a670/0x86fbf4/0x86e640 → ObjC 集合 copy 0x85d6c8 → std::string → strdup）；链内 **0 个 base64 表引用、0 个 AES wrapper/sched 调用** → a5 base64 由 VM/响应提供；74 次出现/18 个不同值（308/312/316/368 chars）per-session；修正 0x86f238/108 chars=a7（非 a5） | `static_sig/A5_FINAL_BOUNDARY.md §17`、`device/evidence/r219_a5_new.json`、`r220_a5_creator.json`、`r220_wire_a5_raw.bin`、`r218_a5_final.json`、`r216_a5_verify.json`、`r217_a5_create.json` | 无需（已闭环；可选 hook 0x86eb3c x0 / 0x857f28 onEnter / 0x86f328 x2 已可对 wire a5） |
| 4 | **latte part2** | ✅ **CLOSED（R201）**：`part2 = AES-128-CBC(key=80269c17fc7039e9758767783f272677, IV=ascii 0102030405060708, zlib(嵌套 MTG 明文 7917B)) → 4544B`；重加密/解密双向验证通过（明文 sha256 `775a2664…`，device+lead 双重复算一致）；嵌套 MTG 明文=corpse `m1..m19` 字段结构 | `static_sig/LATTE_PART2_CLOSURE.md`、`LATTE_PART2_FINAL.md`、`device/evidence/r201_latte_4496_full.json`、`r201_part2_decrypted.json`、`r201_part2_plain.bin`、`r201_blobs/` | 无需（已闭环；可离线解密/重加密） |
| 5 | **hi8 byte-exact** | ⚠️ **CLOSED_AS_BOUNDARY（可选）**：349 对 GF(2) 拟合残差 127/128、留出随机；合成 hook 记录错位（x2≠T36，实际 T36=d7f3…/gstate 0x95）已定位 | `static_sig/HI8_FIT_V2.md`（+.json）、`device/evidence/r185_synth_full.json`、`r187_guard2_clean.json` | 真实 m7 流逐 launch 采样（2–3 对/launch，记录 actual h2/T36/x19/composite）或 guard2 级合成 200+40 对 |
| 6 | **设备侧收束** | ✅ 收束 | `device/REPORT.md`（521 行）、`device/evidence/DEEP_ITEMS_INDEX.md`、`static_sig/MTGSIG_FINAL_STATUS.md §11` | — |

**结论**：I45 ✅ 闭环、a9 ✅ 结构闭环（key 运行期）；a5/latte part2/hi8 均为已证边界（恢复条件已列）；数据面/上报链实用口径不变（不阻塞交付）。

## 2.15 VM 深度项终态（2026-11-01 R228：静态解码完成 / 内层执行不可恢复）

**结论：VM 静态结构已解；VM 内层执行不可从现有 R225/R226 数据恢复（无 0x974cb8 内层 trace、无 per-call regs/ctx）；设备侧触发已阻塞（R227/R227b）。三可选深度项终态均不阻塞交付。**

| 类别 | 内容 | 证据 |
|---|---|---|
| **VM 静态解码 ✅** | 入口 **0x100974c88**（唯一 BL 调用者 0x96f528，guard2 helper 0x96d1b0 内）；两级 opcode 表 **0x101c9fc80 → 0x101c9fb10**；238/256 handler 有效；nops 表 163/256（0x0e=3/0x0f=4/0x19=5/0x1c=4/0x22=2）；关键 handler：**0x0e=类型化取值 helper 0x10097d140**（type 1/2/4/8 → 8/16/32/64 位加载）、**0x0f=native_call**（vtable+0x20）、**0x1c=40+ 路多态分派**（跳转表 0x100979f00）、**0x22=vm_reg load**；**52 个 distinct program 全量 1024B**（g1=11→a2/hi8、g2=65→a9 key、g3=152→a5）；g2/g3 伪代码草案 | `static_sig/VM_FINAL_STATUS.md` §1/§3、`DEEP_ITEMS_FINAL.md §4.1`、`VM_HELPER_SEMANTICS.md`、`VM_DECODE_FINAL.md`、`VM_EXEC_PATH_G1.md`、`VM_EXEC_PATH_G2_G3.md` |
| **VM 内层 ❌ 不可恢复** | R225/R226 共 1869/2217 次 vm_call，**每次仅 1 条入口 dispatch**（pc=x6、x24=1），无 0x974cb8 内层 trace；R226 仅 52/1869 次有首调用 regs/ctx 快照；R225 inp=请求 payload（g1 的 13 次全不同）、outp=共享 scratch，不含 pc/寄存器状态 → **hi8/a5/a9 的 VM 内层执行无法重建** | `VM_FINAL_STATUS.md §2/§4/§5`、`device/evidence/r225_a5_wire_vm.json`、`r226_vm_full.json`、`r223_vm_trace.json`、`r224_vm_crash.json` |
| **设备侧阻塞** | 11:06 后 SDK crash 上报/VM 触发被节流：R227/R227b 三次 0 事件，手工崩溃 pending=True 也无法触发 mtgsig；attach 稀疏命中证明 hook 有效 | `device/evidence/r227b_verdict.json`、`r227b_vm_state.json`、`r227_vm_state.json`、`r227_run.log`、`r227b_run.log` |
| **设备侧最终边界（R229-A）** | 累计 **4 次**采集失败（旧 pending / 强制新 crash / 冷却+手工崩溃 / **2h13m 冷却+全新手工崩溃**）；R229-A：cooldown 2h13m（11:37→13:50）+ 手工崩溃 `access violation accessing 0x1`（pending False→True，全新）+ spawn + 150s 全量 hooks（每 vm_call pre/post、0x974cb8 内层、handler、mode 0x3a0 定向 last_guard_w1、bridge/sched/SSL）→ **vm_call=0 / state=0 / bridge=0 / sched=0 / wire={}**；R228 探测发现 pkill 静默失败（旧 UUTIX 存活 2h+，R228 结果不可信），R229 全新进程 attach 基线 **vm=1/guard=1**（正常启动基线 1–3 次，probe 阈值不可达）→ **SDK 节流/frida 检测在设备侧持续生效，为最终外部边界（非 hook/地址问题，attach 模式有命中）** | `device/evidence/r228_verdict.json`、`r228_probe.json`、`r229_verdict.json`、`r229_vm_state.json`、`r229_run.log`、`device/REPORT.md`（587 行） |
| **R230 ≈24h 冷却仍失败（5 次失败终局）** | 冷却 **≈24h**（11-01 14:00→11-02 13:44）+ 全新手工崩溃（`access violation accessing 0x1`，pending False→True）+ spawn + **180s 全量 hooks** → **vm_call=0 / state=0 / bridge=0 / sched=0 / wire={}**；累计 **5 次**失败（旧 pending / 强制新 crash / 2h 冷却 / 2h13m 冷却 / ≈24h 冷却）；**对照事实：app 业务路径正常（uiopen 启动成功、首页正常、用户确认）→ 业务链路正常、crash/mtgsig/VM 链路被 SDK 节流/检测持久阻断（非 hook/地址问题，attach 模式 vm=1 证明有效）** | `device/evidence/r230_verdict.json`、`r230_vm_state.json`、`r230_run.log`、`device/REPORT.md`（589 行） |
| **R232-A 清 app 数据容器** | 只清 data 容器（保留安装；bundle/数据容器 UUID 记录），SDK 缓存/mmkv/cipstorage 重建，app 正常（pid=64271，12s 后 data 重建 20M、CrashState 新生成）→ 手工全新崩溃 + 180s crash 窗口仍 **vm_call=0/state=0/wire={}** → 节流状态不在 data 容器内 | `device/evidence/r232_verdict.json`、`r232_clear.json`、`r232_clear.log` |
| **R233 卸载+重装（IDFV 重置）** | 备份（installed_bundle.tar 47MB / keychain_dbs.tar 7.2MB / reinstall IPA 21.6MB，sha256 已记录）→ pymobiledevice3 uninstall（rc=0）→ appinst 重装同 bundle（新 bundle UUID）→ 启动 + 180s 采集仍 **0 vm_call** → 节流不依赖 IDFV/数据容器 | `device/evidence/r233_verdict.json`、`r233_reinstall.json`、`r233_backup.json` |
| **R234 清 keychain 9 项** | 运行时抓明文 service：com.sakguard.device.identify / com.sakguard.outidinfo / sharkV2 / PKTunnel / TNSecureKeyInfo / ONI 身份链（kONIPrivateKeychainValue{DPID,UUID,UnionID}）/ com.google.iid.checkin / 55088537447:*；删除 10 项中 9 项 rc=0（1 项 notfound）→ 重启 + 180s 采集仍 **0 vm_call** → 清 keychain 仍节流 | `device/evidence/r234_verdict.json`、`r234_delete.json`、`r234_kc_capture.json`、`r234_capture.log` |
| **R235 两假设排除** | ① dfp 监控：正常启动 150s 内 report.meituan.com 30×200（CL=14）、o1/m4/bd0 正常，**未见 appsec-mobile dfp 注册请求**（不阻塞但未证明注册）；② **完全复刻成功机制**：mainline_crash.py --warmup 30 → SSH `kill -SEGV`（真实 SIGSEGV、crash.reports/meta.reports 生成、crashedLastLaunch=true、activeDuration 30.1s）→ spawn + 170s hooks → **仍 0** | `device/evidence/r235_verdict.json`、`r235_dfo_watch.json`、`r235_warmup.log`、`r235_vm_state.json` |
| **判定（R232–R235，最终）** | 本地一切可重置项（data 容器/keychain/IDFV）+ 真实崩溃机制（复刻 warmup SIGSEGV）均无效 ⇒ **服务端设备指纹级节流为最终外部边界**；仅剩 D：**换设备 / 全新 iOS 安装**；累计 **9 次**采集失败（R227 旧 pending / R227 强制新 crash / R227b 2h / R229-A 2h13m / R230 ≈24h / R232-A / R233 / R234 / R235） | `r232_verdict.json`、`r233_verdict.json`、`r234_verdict.json`、`r235_verdict.json`、`device/REPORT.md`（598 行） |
| **恢复（最终版 D）** | **新设备 / 全新 iOS**；命令 `R227B_COOLDOWN=0 R227B_WAIT=180 python r227b.py`（判定 vm_call>100 且 state>1000，定向 mode 0x3a0） | `r235_verdict.json`、`r227b.py`、`DEEP_ITEMS_INDEX.md §7` |
| **恢复（最终版）** | **换设备 / 全新安装 / ≥数天冷却后再试**；命令 `R227B_COOLDOWN=0 R227B_WAIT=180 python r227b.py`（增强 hook：每调用 pre/post + 0x974cb8 内层 + mode 0x3a0 定向 last_guard_w1 + bridge/sched/SSL）→ 判定 vm_call>100 且 state>1000 | `r230_verdict.json`（restore_condition）、`r227b.py`、`DEEP_ITEMS_INDEX.md §7` |
| **恢复（最终/换设备）** | **换设备 / 全新安装 / 数天冷却后再试**：命令 `R227B_COOLDOWN=0 R227B_WAIT=150 python r227b.py`（增强 hook 已保留：每调用 pre/post + 0x974cb8 内层 + mode 0x3a0 定向 last_guard_w1）→ 判定 vm_call>100 且 state>1000 | `r227b.py`、`r229_verdict.json`（restore_condition）、`DEEP_ITEMS_INDEX.md §7` |
| **恢复条件（新会话/换机/SDK 冷却 ≥数小时）** | ① 0x96f528 enter/leave **所有调用**的 regs 0x400B+ctx 0x200B+inp/outp 0x100B pre/post；② **0x974cb8 内层 dispatch 全量**（x21/[x21]/x24/x8）；③ 0x979bdc/0x979c00 全量+handler 入口；④ bridge（x2/x2_mod/arg_block/返回）与 sched（raw_key/sched_out）按 seq 对齐；⑤ wire a2/a9/a5 与调用 seq 对齐；判定 vm_call>100 且 state>1000；工具 `_vm_state_machine.py` 已就绪 | `DEEP_ITEMS_INDEX.md §7`、`VM_FINAL_STATUS.md §5`、`r227b.py` |

**三可选深度项终态（均不阻塞交付）**：
- **hi8**：可选边界（服务端不校验 a2；真实配对不足 + VM 内层不可恢复）。
- **a5**：SERVER_ISSUED/VM 字符串（已闭环到创建点 0x86eb3c/strdup；VM 内层生成细节不恢复）。
- **a9**：结构闭环 + 运行期 key/sched（公式需 VM 内层；服务端不校验）。
- **未覆盖项**：mode 0x3a0（hi8 生成程序）定向 vm_call 未被设备侧覆盖（R230 数据集中 vm_call=0；设备侧不可补）。

**服务端级判定（R232–R235 终局）**：本地一切可重置项（app 数据容器 / keychain 9 项 / IDFV 重装重置）+ 真实崩溃机制（复刻 mainline_crash warmup SIGSEGV）均无效 → **服务端设备指纹级节流为最终外部边界**；仅剩 D：换设备/全新 iOS 安装。累计 **9 次**采集失败（R227 旧 pending / R227 强制新 crash / R227b 2h / R229-A 2h13m / R230 ≈24h / R232-A / R233 / R234 / R235）。

## 2.16 mtgsig 白盒谱系终态（2026-11-03，12 字段表；a2/a8 拆分展开 15 行）

> 语料 = `device/evidence/crash_pairs/*/mtgsig.json`（13）+ `r242_report.json`（R242 正常启动独立样本，不同 install/dfp）= **14 样本**。
> 证据等级：**W** 白盒静态、**V14/R14** 14/14 逐字节/关系、**S14** 结构 14/14、**U** UNKNOWN。
> **禁用口径**：不使用重放样本/中间态/patch 结果作为算法证据；**R173-C/R178 patch 只证明服务端不校验（消费侧行为）**。

| 字段 | 来源四类 | 算法/生成式 | 证据等级/验证 | 状态 |
|---|---|---|---|---|
| **a0** | 静态常量 | `"3.0"` | 14/14 | ✅ W |
| **a1** | ② 安装/设备级持久 UUID | 36-char UUID（`463a0fba-0102-4738-a30c-f05c5665d78e`）；旧 install（10-28/29）与新 install（R242，11-03，已重装+清 keychain）**相同** → 非每请求随机、跨重装保持 | 14/14 同值（跨 install） | 🟡 **U（源未定位）**；候选 keychain `meituan.access` 持久项/设备派生 |
| **a2[0:8]=hi8** | ④ 派生（guard2/interp1 exec 输出） | hi8 = exec(desc2/interp1) 8 节点 dword0 低字节；输入 I=h2(20B)‖x22 内容‖x7 string‖标量(0,1,0)；**非 h2 切片/XOR/hash**（9 假设 0/13） | h2 输入层 **13/13** 白盒复算；exec 8 类候选 **0/13**（bit≈50%）；缺 x22/x7/node 终值 | 🟡 输入层 W+V13；**值层 U** |
| **a2[8:16]=lo8** | ④ 派生 | `lo8 = AFFINE57(hi8) ⊕ D7`（57 位仿射，NL 位 {0,1,5,8,9,49,61}） | **14/14 关系**；历史 176 对零误差 | ✅ **W+R14**（D7 运行期状态） |
| **a3** | 静态常量 | builder `mov w2,#0x19` @0x86ceb8 / `mov x0,#0x19` @0x86eeb4；json_add @0x86f2f8 | 14/14=25 | ✅ W |
| **a4** | 本地生成（时钟） | unix 秒 | 14/14 唯一 | ✅ W |
| **a5** | ④ 派生（VM/native 上游字符串） | raw=base64(64B 头 + 167..172B 体)；创建点 **0x86eb3c→strdup 0x857f28**；R242 实测 0x86eb3c onEnter x0 cstr 前 316 字符 == wire a5（逐字节）；R245 结构：a5_src 多段 base64（round1=4092B：**312+a5 段+307 段**；round2=4044B 单 312 段）→ **a5=第一段（312 chars）**；上游 guard2 站点 0x86be60（mode **0xa20**）→ desc **0x101707e84**（2592bit/324B，**91 指令**），a20 为通用模式（x22 为 app 字符串），a5 专用输入待定位 | 结构 14/14；a5_src 段结构已定 | 🟡 **S14+部分；算法 U** |
| **a6** | 静态常量 | `0` | 14/14 | ✅ W |
| **a7** | ③/④ 派生（静态 key + 本地身份 + 时间） | `base64(AES-128-CBC(k1="meituan1sankuai0", IV=ASCII "0102030405060708", PKCS7("1"+本地身份a8+"1"+%08X(ts))))`；R242 实测解密得嵌入身份（XOR28 格式，decode/regen 命中）+ ts；ts=a4（R242）或 a4-1（边界）；R243 正常启动直接观测该 AES `w5=1` 输入（len=80，明文=`"1"+dad75c70…+"1"+%08X(ts)`+PKCS7） | **V14：14/14 逐字节**（含跨 install 的 R242 独立样本）；R243 事件再证；**R247 抓到 out==wire a7 逐字节** | ✅ **W+V14** |
| **a8（wire）** | ②/③ 派生：dfp ID | wire a8 = `getFingerprintID` 的 dfp ID（R242 实测同值）；两格式：① XOR28 格式（prefix `0000`，uuid32+ts_ms+crc，identity_gen 复算；13 份语料全命中）；② 其他格式（R242 新 install `ca1fae…`，decode 不符 XOR28） | ① **13/13** regen；② 格式/来源 U | 🟡 ① ✅W+V13；② **U** |
| **a8（a7 嵌入的本地身份）** | 本地生成（XOR28） | `hex(XOR28("0000"+uuid32+hex(ts_ms)+"1"+crc32))`（identity_gen） | **14/14**：从 a7 明文取出→decode→gen_a8 逐字节命中 | ✅ **W+V14** |
| **a9** | ③/静态派生（结构闭；key 未闭） | `6B 头 + AES-128-CBC(PKCS7(zlib(173B JSON {"0":11,"1":["-"]*16,"2":["-"]*20,"3":"{}"})), K_launch, IV=ASCII "0102030405060708")`；zlib=43B→pad=48B；**sched 0x10085481c=AES key schedule**（唯一调用 0x10088023c 编排块 0x880220–0x88025c）；0x10085451c 仅内部调用；K_launch 写入者=VM native-call 链（bt 公共帧 0x96004c→0x869474→0x979a14→0x96f52c→0x96d130；变化帧含 fingerprint 链/0x86be64）；11/14=8B 变动+固定尾 `6f1dd012116a9462`、3/14 全随机；固定尾二进制 0 命中；R243 实测 seq641 sched key=`864935c106e2e7956f1dd012116a9462`→seq642 AES len=48 w5=1 输入=zlib(JSON)+PKCS7→该 key 可解 **3/13** 语料 a9 body→173B JSON；R166/R242/R245 三次采集 a9 wire 值逐字节相同（跨 install/跨天）→ 强证据为静态/缓存值；R247/R250 AES 对（每 launch key 不同→需上传实例配对） | 结构 **14/14**；key 管道/3 样本解密命中；wire 值三采集相同 | 🟡 **S14+部分 W；K_launch 派生/值来源 U** |
| **a10** | ④ 派生 | `"5,%d,1.1.6"`：5/1.1.6 常量；%d=gstate=全局 `0x1020590d0` 低字节 | 常量部分 **14/14**；gstate 14/14 不同（14..229） | 🟡 常量 ✅W；**gstate U** |
| **x0** | 静态常量 | `2` | 14/14 | ✅ W |

**已闭/未闭结论**：
- **已白盒且逐字节**：a7（V14）、a7 嵌入 a8/XOR28（V14）、a8 XOR28 格式（13/13）；a2 lo8（R14）、h2 输入层（13/13）、a9 结构（S14）、a5 结构（S14）、常量 a0/a3/a4/a6/x0。
- **未闭（U，白盒缺）**：hi8 exec 值层（缺 x22/x7/node 终值）、a5 算法（VM 内部）、a9 K_launch 派生/值来源、a1 源、a10 gstate、wire a8 dfp 分支。**不能声称 mtgsig 已还原**（仍有 6 个字段来源/算法空洞）。
- **消费侧口径**：R173-C/R178 只证明服务端不校验 a2/a5/a9，不作为算法还原依据。

**设备侧终态（R246–R266，终）**：动态 wire 捕获在**当前设备状态**不可达——R246–R266 共 **11+ 轮**（pending 制造 / 上传实例 pid 轮询 attach / CFURLRequest+SSL+task 多层 hook / reboot 清冻结 / 干净重装）**仅 R242 一次成功**，其余 0 事件或无上传。机制与不稳定证据：早期 attach（≤0.3s）→ 冻结（g2 111–186）；延迟 0.8–3s attach 不冻结（g2 833–1973）但常无上传；pending 后首次启动行为不稳定（R264 4.85s 自崩并二次启动但 attach 晚于崩溃；R265 存活 60s+ 不崩；R266 2.67s 退出且不重启）→ 该环境（palera1n rootless + AppSync 重装）crash 上报路径不稳定。**CFNetwork 正确 header API 已定位（R263）**（iOS 15 无 `CFURLRequestSetHTTPHeaderField`）：`CFURLRequestSetHTTPHeaderFieldValue`(0x182008d94)、`CFURLRequestSetMultipleHTTPHeaderFields`(0x182038f7c)、`CFURLRequestAppendHTTPHeaderFieldValue`(0x181ffcb50)、`CFHTTPMessageSetHeaderFieldValue`(0x182081ff4)（`r263_hdrhook/exports_probe.json`）。唯一成功 wire 样本=**R242**（正常启动期、全字段）；R247/R250 提供 a7/a9 的 AES 输入配对。
**恢复条件（R266 终版）**：**A（算法完全还原）需换设备**（复现 R242 场景 + dump guard2 0x3a0 node 表），或**长期常驻 hook / 系统级抓包**（不再依赖 crash 窗口 attach 时机；CFNetwork 正确 header API 已定位）；旧条件（清空 UUTIX 数据重造）已被 R253 干净重装 + R264–R266 证明无法稳定复现上传窗口。

**产出工具**：`scripts/uutix_mtgsig_pure.py`（a7/a8 本地身份真算法；a9 结构等价；a5/hi8 明确占位）+ `scripts/uutix_mtgsig_verify.py` → **14 样本 44/44 PASS**（a7 14/14、a7 身份 14/14、lo8 14/14、a9 结构 14/14、常量 PASS）。

**独立白盒复核（S10 终版，2026-11-03 19:24–20:00，offline-verifier 纯离线）**：**S9_final 12/12 PASS、S8 21/21、S7 字段分级 13/13、终版不通过项=无**；**verify 44/44 无回归**；**R242 逐字节复现 a7=True / a8_wire=True / a2=True**；陈旧串 6/6 消除；修正链 **F1–F6 + C1/C8 + N1 全部到位**（`--a8-wire` help 明确“R242 类 dfp 必须显式传”）。**版本锚点（sha256 前 16 位）**：`uutix_mtgsig_pure.py`=`0c00436b198e9c55…`（147 行）、`MTGSIG_LINEAGE.md`=`c343c7f8ff10006a…`（109 行）、`uutix_mtgsig_verify.py`=`05f3b9ec19600f21…`（178 行）。
**口径不变**：可复现 7 类（a7、a7 身份 a8、a2 lo8、h2、a0/a3/a4/a6/x0）、a9/a5 结构闭合、**6 项 U 不变**（hi8 exec 值层、a5 算法、a9 K_launch 配对、a1 源、a10 gstate、wire a8 dfp 分支）；设备侧终态（换设备/常驻 hook 才能继续）。证据 `MTGSIG_FINAL_CROSSCHECK.md`（+.json）。

## 3. 恢复条件优先级（建议）

1. **I45**：已闭环（AES-128-CBC+PKCS#7，key=34281a9dw2i701d4/IV=0102030405060708）；无需恢复。
2. **a9（可选）**：运行期 hook sched `0x10085451c`/`0x10085481c` 抓 K_launch（结构已闭环；要公式需 backtrace/写断点）。
3. **a5（可选）**：hook base64 编码器 `0x1008144cc` 区块 / a5 value `+0x20` 写断点 / guard2 0x96cf90 4 调用点 / 0x88025c backtrace。
4. **latte part2 / hi8（可选）**：hook SecKeyEncrypt 0x1015eeeec 读 sessionKey；真实 m7 流逐 launch 采样（2–3 对/launch，低 ROI）。

## 4. 证据索引（本轮直接相关）

| 内容 | 路径 |
|---|---|
| a2[8:16] 纯算闭合（57 位 + D7 + oracle） | `artifacts/mainline_run/static_sig/A2_LO8_PURE_CALC.md`（§1–§14）、`A2_FINAL_VALIDATION.json`、`ORACLE_D_MODEL.md`、`AFFINE57_VALIDATED.json`、`a2_lo8_compute.py` |
| 服务端验收 R147（a2 patch 三轮全 200） | `artifacts/mainline_run/device/evidence/r147_a2patch_wire.json`、`device/REPORT.md`（ROUND116–147）、`hooks/uutix_perfcrash2.js` |
| **a2 服务端不校验（R173-C 三模式 patch 全 200）** | `device/evidence/r173_ssl_a2patch.json`、`r173_run.log` |
| a2 byte-exact 合成对（可选） | `device/evidence/r175_synth_worker_full.json`、`r175_synth_composites/`（200 个 composite） |
| **a5/a9 服务端不校验（R178 四模式 patch 全 200）** | `device/evidence/r178_a5a9_patch.json`、`r178_run.log` |
| a2 byte-exact 拟合（可选/进行中） | `static_sig/A2_HI8_FINAL.md`、`A2_HI8_FINAL.json`、`R176_HI8_DIAG.json`、`R176_CRYPTO_BATTERY.json` |
| a5/a9 key hook 执行清单 | `static_sig/A5A9_HOOK_EXEC_CHECKLIST.md` |
| **I45 latte 结构全解 + @data 不校验（R183）** | `device/evidence/r179_latte_body_1.bin`、`r183_latte_fullpatch.json`、`r183_latte_crypto.json`、`static_sig/I45_LATTE_RESULT.md` |
| mtgsig 数据面最终汇总 | `static_sig/MTGSIG_FINAL_STATUS.md` |
| **可选深度项边界裁定（R189）** | `static_sig/A5A9_LATTE_KEY_BOUNDARY.md`（+.json） |
| **hi8 拟合 v2 + 根因（R186）** | `static_sig/HI8_FIT_V2.md`（+.json）、`device/evidence/r185_synth_full.json`、`r187_guard2_clean.json` |
| R188 运行期 crypto 对（14 decrypt/1 encrypt/17 CCCrypt） | `device/evidence/r188_crypto_pairs.json`、`r188_decrypted_keys.json`、`r188_crypto_blobs/`、`r186_latte_key.json`、`r186_a5a9_key.json` |
| **I45 944B 闭环（R192/R193）** | `static_sig/I45_944B_CLOSURE.md`、`device/evidence/r192_i45_closure.json`、`r192_aes_calls.json`、`r193_wrap_full.json`、`r193_blobs/` |
| **a9 生成式闭环 + key 边界（R193/R196）** | `static_sig/A9_CLOSURE.md`（+.json）、`A9_KEY_DERIVATION.md`、`device/evidence/r193_wire.json` |
| **a5 构造边界（R194/R196）** | `static_sig/A5_CONSTRUCTION_FINAL.md`、`A5_ASSEMBLY.md`、`device/evidence/r194_a5_assembly.json`、`r196_a5_wire_pair.json`、`r197_b64_a5a9.json` |
| 深度项设备侧收束索引 | `device/evidence/DEEP_ITEMS_INDEX.md`、`device/REPORT.md`（521 行）、`static_sig/MTGSIG_FINAL_STATUS.md §11` |
| **latte 全链闭环（R201）** | `static_sig/LATTE_PART2_CLOSURE.md`、`LATTE_PART2_FINAL.md`、`device/evidence/r201_latte_4496_full.json`、`r201_part2_decrypted.json`、`r201_part2_plain.bin`、`r201_blobs/` |
| **a5 生成链闭环（R216–R220）** | `static_sig/A5_FINAL_BOUNDARY.md`（§15/§17）、`device/evidence/r216_a5_verify.json`、`r217_a5_create.json`、`r218_a5_final.json`、`r219_a5_new.json`、`r220_a5_creator.json`、`r220_wire_a5_raw.bin`、`r219_blobs/` |
| **VM 深度项终态（R223–R228）** | `static_sig/VM_FINAL_STATUS.md`、`DEEP_ITEMS_FINAL.md`（§4）、`device/evidence/r225_a5_wire_vm.json`、`r226_vm_full.json`、`r227b_verdict.json` |
| **设备侧 VM 采集 4 次失败最终边界（R228/R229-A）** | `device/evidence/r228_verdict.json`、`r228_probe.json`、`r229_verdict.json`、`r229_vm_state.json`、`r229_run.log`、`device/REPORT.md`（587 行） |
| **R230 ≈24h 冷却仍失败 = 5 次失败终局** | `device/evidence/r230_verdict.json`、`r230_vm_state.json`、`r230_run.log`、`device/REPORT.md`（589 行） |
| **R232–R235 本地全重置/重装/清 keychain/复刻 warmup 均无效（9 次失败）** | `device/evidence/r232_verdict.json`、`r233_verdict.json`、`r234_verdict.json`、`r235_verdict.json`、`r235_dfo_watch.json`、`r235_warmup.log`、`device/REPORT.md`（598 行） |
| **mtgsig 白盒终态（2026-11-03）** | `static_sig/MTGSIG_LINEAGE.md`、`MTGSIG_PURE_GAP.md`、`A9KEY_A5_WHITEBOX.md`、`VM3A0_R242_DECODE.md`、`HI8_WHITEBOX.md`、`A5A9_DESC_DECODE.md`、`INTERP1_ISA.md`、`HI8_OFFLINE_EMU.md`、`scripts/uutix_mtgsig_pure.py`、`scripts/uutix_mtgsig_verify.py` |
| **mtgsig 设备侧终态 R266（R246–R266）** | `device/evidence/r263_summary.json`、`r263_hdrhook/exports_probe.json`、`r263b_probe.log`、`r264_summary.json`、`r265_run.log`、`r266_summary.json`、`r266_run.log`、`device/REPORT.md`（623 行） |
| **mtgsig 白盒独立复核 S10（2026-11-03）** | `static_sig/MTGSIG_FINAL_CROSSCHECK.md`、`mtgsig_final_crosscheck.json`、`mtgsig_crosscheck_final.py` |
| mtgsig 白盒语料/设备终态（R242–R251） | `device/evidence/r242_report.json`、`r242_mtgsig_extract.json`、`r243_summary.json`、`r246_summary.json`–`r251_summary.json`、`device/REPORT.md`（611 行） |
| 运行期 VM trace/设备阻塞（R221–R227） | `device/evidence/r221_hi8_synth.json`、`r222_hi8_loop_summary.json`、`r223_vm_trace.json`、`r224_vm_crash.json`、`r227_vm_state.json`、`r227b_run.log`、`device/REPORT.md`（581 行） |
| 游客态上报/authorization 边界（R150/R151） | `device/evidence/r150_guest_reports.json`、`r150_auth_bounds.json`、`r151_run.log` |
| a2 已知碎片（m7 h1/h2、x4/x19、worker 输入面） | `static_sig/REPORT_A2.md`、`REPORT_DATA.md`（§12）、`REPORT_V6.md`、`device/REPORT.md`（ROUND13–17）、`device/evidence/r14_payloads/` |
| a2[0:8] 闭式计划 | `static_sig/A2_HI8_PLAN.md` |
| T36/h2 闭式 + gstate | `static_sig/T36_AND_HI8_STATUS.md`、`T36_P.json`、`R168_T36_VERIFY.json`、`R169_H2_HI8_PAIRS.json`、`device/evidence/r167_composite.bin`、`r168_m7_full.json`、`r169_pairs.json` |
| hi8/guard2 仿真 | `static_sig/A2_HI8_RESULT.md`、`GUARD2_EMU.md`、`R171_WORKER_SYNTH_ANALYSIS.md`、`device/evidence/r171_guard2_pairs.json`、`r166_perfcrash_full.json` |
| a5/a9 key/hook | `static_sig/A5A9_KEY_FROM_BLOBS.md`（§7）、`R173_CRYPTO_HOOKS.json`、`A5A9_RESULT.md`、`device/evidence/dyn_blobs/` |
| authorization 游客态 | `static_sig/AUTH_GUEST_RESULT.md`、`device/evidence/r164_coldstart_headers.json` |
| siua/Medusa | `static_sig/SIUA_MEDUSA_PLAN.md`、`SIUA_KEY_ANALYSIS.md` |
| I45 latte helper | `static_sig/LATTE_HELPER.md`、`device/evidence/r157_latte.json` |
| a5/a9 结构 | `static_sig/REPORT_V6.md`、`REPORT_DATA.md` |
| I45 投递链 | `static_i45/REPORT.md`、`device/evidence/latte_scan/` |
| 终局对账/变更记录 | `docs/MAINLINE_DELIVERY_FINAL_20261029.md`（§0/§2/§4/§5） |

## 5. 变更记录

- 2026-10-31 18:40：新建本文件。同步更新 `docs/MAINLINE_DELIVERY_FINAL_20261029.md`（§0 第 11 行/§2/§4/§5）、
  `docs/DELIVERY.md`（§1.6/§3/§5/新增 §6）、`docs/GOAL_STATE.md`（+3 行）、`README.md`（docs 清单/残余提醒/新增节）、
  `artifacts/mainline_run/STATUS.md`（M7–M9/§4/新增 §6）。全部为加法/最小更正；`docs/RE_PROGRESS.md` 未动。

- 2026-10-31 晚（R164–R181）：新增 §2.10 晚间更新（composite/T36/h2 闭式、hi8 攻坚中、a5/a9 hook 清单、auth 4/4、
  siua/Medusa 新结论、I45 helper 更正）；§1 残余总表 6 行同步；§4 证据索引补 6 行。只增不删。

- 2026-10-31 深夜（R173-C/R175）：a2 整体改为**实用已闭合**（服务端不校验 a2，三模式 200）；
  §1 第 1 行、§2.1 更新块、§2.10 表首行、§3 优先级、§4 证据索引同步；byte-exact 降级为可选（不阻塞交付）。

- 2026-10-31 深夜二（R178/R180）：**数据面全部实用闭合**（a2 三模式 + a5/a9 四模式 patch 全 200 → 服务端均不校验）；
  §1 残余总表重排为「仅存残余 I45/siua·Medusa/auth 边界 + 数据面（已闭合/可选）」；新增 §2.11；§3 优先级、§4 证据、§5 记录同步。

- 2026-10-31 深夜三（R182/R183/R184）：**终版**——I45 latte 结构全解 + R183 @data 不校验（3 模式全 200）→ I45 降级为
  可选深度项；§1 残余总表、§2.12 终版清单、§3 优先级、§4 证据、§5 记录同步；主线实用口径全部闭合。

- 2026-10-31 最终边界收口（R189/R190）：新增 **§2.13 最终边界表**（latte RSA+AES / a5/a9 key 离线不可得 / hi8 需真实流采样 /
  外部边界），可选深度项统一标 **CLOSED_AS_BOUNDARY**；§1 第 1/6 行、§3 恢复条件、§4 证据、§5 记录同步。

- 2026-10-31 深度项收尾（R191–R197）：新增 **§2.14 深度项终态表**（I45 ✅ 闭环 / a9 ✅ 结构闭环+K 运行期 / a5 ⚠️ VM 边界 /
  latte part2 ⚠️ 边界 / hi8 ⚠️ 边界 / 设备侧收束）；§1 第 1/4/6 行、§3 恢复条件、§4 证据、§5 记录同步。

- 2026-10-31 深夜五（R201）：**latte 全链 ✅ 闭环**（part1 RSA + part2 AES-128-CBC+zlib，key/IV/明文已实证）；
  §1 第 1 行、§2.14 latte 行（→CLOSED）、§4 证据、§5 记录同步；深度项终态=I45 ✅/a9 ✅/latte ✅/a5 ⚠️/hi8 ⚠️。

- 2026-11-01 凌晨（R216–R220）：**a5 生成链 ✅ CLOSED**（创建点 0x86eb3c/strdup 0x857f28、上游 VM 0x979a14、链内 0 base64/AES、
  per-session 动态、服务端不校验；修正 0x86f238/108 chars=a7）；§1 第 4 行、§2.14 a5 行、§4 证据、§5 记录同步；
  深度项终态=I45 ✅/a9 ✅/latte ✅/a5 ✅/hi8 ⚠️。

- 2026-11-01（R221–R228）：新增 **§2.15 VM 深度项终态**（静态解码完成/内层执行不可恢复/设备侧阻塞/恢复条件；
  三可选深度项终态：hi8 可选边界、a5 SERVER_ISSUED/VM、a9 结构闭环+运行期 key）；§4 证据、§5 记录同步；均不阻塞交付。

- 2026-11-01（R228/R229-A）：→ **VM 深度项最终状态**——R228 pkill 静默失败（R228 结果不可信）+ R229 全新进程基线；
  R229-A 冷却 2h13m+全新手工崩溃→150s 全量 hooks 仍 0 事件（vm_call=0/state=0/bridge=0/sched=0/wire={}）；
  累计 4 次失败 → SDK 节流/frida 检测持续生效为最终外部边界；恢复=换设备/全新安装/数天冷却后再试；§2.15 补 2 行、§4 证据、§5 记录同步。

- 2026-11-02（R230）：**≈24h 冷却仍失败 = 5 次失败终局**——180s 全量 hooks 仍 0 事件；对照 app 业务路径正常
  → crash/mtgsig/VM 链路被 SDK 节流/检测持久阻断（非 hook/地址问题）；**未覆盖项：mode 0x3a0 定向 vm_call 设备侧不可补**；
  §2.15 补 R230 行 + 恢复（最终版）行 + 未覆盖项、§4 证据、§5 记录同步。

- 2026-11-02（R232–R235）：**9 次失败 / 服务端设备指纹级节流最终边界**——本地全重置（data/keychain/IDFV）+ 真实崩溃机制
  （复刻 warmup SIGSEGV）均无效 ⇒ 服务端级判定；§2.15 补 5 行（R232-A/R233/R234/R235/判定）+ 恢复最终版 D + 服务端级判定段；
  §4 证据、§5 记录同步；仅剩 D（换设备/全新 iOS 安装）。

- 2026-11-03（mtgsig 白盒终态）：新增 **§2.16 mtgsig 白盒谱系终态（12 字段表）**——a7/V14、a7 嵌入 a8/V14、lo8/R14、h2 输入层 13/13、
  a9 结构 S14+管道、a5 结构 S14；未闭 U：hi8 exec 值层/a5 算法/a9 K_launch/a1 源/a10 gstate/wire a8 dfp 分支；设备侧 R246–R251 终态
  （仅 R242 wire 成功，上传实例 ~537ms 冻结，恢复=新设备/清空 UUTIX 数据重造）；工具 44/44 PASS；§4 证据、§5 记录同步。

- 2026-11-03（R263–R266 设备侧终态）：**R246–R266 11+ 轮仅 R242 一次 wire 成功**；早期 attach 冻结/延迟不冻结但无上传；
  pending 后首次启动行为不稳定（R264 4.85s 自崩+重启但 attach 晚、R265 不崩、R266 2.67s 退出不重启）→ 环境 crash 上报路径不稳定；
  **CFNetwork header API 已定位**（R263）；hi8/a5/a9 无法再补运行向量；**恢复=A 需换设备 / 长期常驻 hook 或系统级抓包**；
  §2.16 设备侧终态段与恢复条件更新、§4 证据、§5 记录同步。

- 2026-11-03（白盒终检 S10）：新增独立复核结论——S9_final 12/12、S8 21/21、S7 13/13、终版无 FAIL；verify 44/44；R242 逐字节
  a7/a8_wire/a2 全 True；陈旧串 6/6 消除；F1–F6+C1/C8+N1 全修；版本锚点 pure/lineage/verify（0c00436b…/c343c7f8…/05f3b9ec…）；
  6 项 U 不变；§4 证据、§5 记录同步。
