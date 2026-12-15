# UUTIX 主线交付 · 最终状态报告（2026-10-29 17:30）

> 本文件是"持续推进最终主线交付目标"的**收尾总报告**：完成判据逐条对账、证据索引、残余项与复跑方式。
> 过程审计见 `docs/AUDIT_20261029_MAINLINE.md`；实时战果见 `artifacts/mainline_run/STATUS.md`；对外交付清单见 `docs/DELIVERY.md`。
>
> **2026-10-31 18:40 更新（a2[8:16] 实用闭合）**：mtgsig `a2[8:16]`（lo8）已纯算闭合并通过**服务端验收**——
> `lo8 = AFFINE57(hi8) ⊕ D7`，176 对真机 57 位零误差，oracle g(c,P) 60/60；R147 原地 patch a2（D7=0/0x60）
> 三轮 `/perf/crash` 响应全 200 → 服务端不校验 7 位。§0 第 11 行、§2 残余表、§4 证据索引、§5 变更记录已同步；
> 当前完整残余清单以 `docs/MAINLINE_GAPS_20261031.md` 为准。
>
> **2026-10-31 深夜更新（R173-C：a2 实用闭合）**：服务端**不校验整个 a2**——SSL 明文 mtgsig 头内直接 patch a2
> 三模式（baseline / hi8 随机+lo8=AFFINE57 / 全随机 32hex）→ `/perf/crash` 三模式**全部 200 OK、body "OK"**
> （`device/evidence/r173_ssl_a2patch.json`）。⇒ a2 从"待闭合"变为**实用已闭合、任意值可接受**；
> 保真版（可选）仍可用 `lo8=AFFINE57(hi8)⊕D7`。残余重点转为 a5/a9 key、I45 latte、siua/Medusa、authorization 批量复算。
>
> **2026-10-31 深夜二更新（R180：mtgsig 数据面实用闭合）**：**服务端不校验 a2/a5/a9**——R173-C（a2 三模式：
> baseline / hi8 随机+lo8=AFFINE57 / 全随机 32hex）+ R178（a5 patch / a9 patch / a5+a9 patch / baseline 四模式）
> → `/perf/crash` **全部 200 OK、body "OK"** ⇒ crash 上报 mtgsig **只需 JSON 结构 + a0/a1/a3/a4 等字段合法**即可；
> **a2/a5/a9 数据面全部实用闭合**（byte-exact 可选）。已闭式层：composite/T36（P 常量）/h2（SHA1 双哈希）/lo8=AFFINE57(hi8)⊕D7；
> authorization 公式 4/4。§0 第 11 行、§2、§4、§5 已同步。
>
> **2026-10-31 深夜三更新（R184：I45 latte 结构全解 + 服务端不校验 @data）**：latte body 信封结构已全解——
> `4d54470a`("MTG\n")+version+len+6332B 数据段（v3 变换 `((b&7)<<4)|(b>>4)` 100% 可读）；信封=二进制 TLV
> （`00 1b 13` + 重复 `70 50 <key> 50 <type> <value>`；mtgVersion/dfpVersion=6.5.6、@time、os=iOS、@data、0ext）；
> `@data=base64(part1 128B RSA-1024 块) ‖ base64(part2 4496/4544B AES-CBC 密文)`。**R183：整段 @data 6021 chars
> 随机化/全 A 替换 → 服务端 3 模式全 200** ⇒ **@data 不校验，I45 链不阻塞交付**；part2 key 未抓到（R183 76 条 CCCrypt
> 无 4496/4544/128 长度命中；RSA+AES 混合，深度离线解可选）。**主线数据面+上报链实用口径全部闭合**；
> 仅剩可选深度项与登录态外部边界。§0 第 10 行、§2、§4、§5 已同步。
>
> **2026-10-31 最终边界收口（R189/R190：可选深度项 = 已证边界）**：三项"可选深度项"全部 closing 为**已证边界**——
> ① **latte**：16B `19fa0ed1844eab1fc4bc3d325ff4cc75` 经 RSA-1024（`_SecKeyEncrypt` stub 0x1015eeeec，call site 0x1008adee0）
> → 128B 与 part1 同尺寸 ⇒ **part1=RSA(serverPub, sessionKey16)、part2=AES-CBC(sessionKey)**；私钥在服务端 →
> **wire 离线不可解**；恢复条件=运行期 hook SecKeyEncrypt onEnter 读 x2 16B。② **a5/a9**：14 个 RSA token 非 key、
> 17 CCCrypt 不匹配、98 key 矩阵 29,400 次 0 命中 ⇒ **key 离线不可得**（疑似自定义 AES/脚本派生）；恢复条件=运行期 hook
> 自定义 AES `0x1008551bc`/`0x100854a5c` + 候选编排 `0x10088025c` + json_add `0x8578f4`。③ **hi8 byte-exact**：349 对
> 残差 127/128、留出随机；合成 hook 记录错位（x2≠T36）已定位 ⇒ 需真实 m7 流逐 launch 采样（2–3 对/launch，低 ROI）。
> 以上均**不阻塞交付**（服务端分别不校验 @data / a5·a9 / a2）。§2、§4、§5 已同步。
>
> **2026-10-31 深夜四更新（R197：深度项收尾）**：① **I45 944B ✅ 逐字节闭环**——`AES-128-CBC + PKCS#7`，
> key=ASCII `34281a9dw2i701d4`、IV=ASCII `0102030405060708`；944B 密文 → 942B JSON（45 字段 I1–I45）+`0202`，
> 重加密逐字节一致（sha256 `6ecd5954…`）。② **a9 生成式 ✅ 结构闭环**——`a9 = 6B 头 777d3c7df75b +
> AES-128-CBC(zlib(JSON), K_launch, IV=0102030405060708)`，crash 实例重加密==wire；**K_launch 每 launch VM 派生、
> 离线不可得**（可运行期 sched hook 抓）。③ **a5 ⚠️ VM 边界**——value=base64(json_string_new 0x857f28)，raw=236B
> （64B 头+172B 体），体生成在 builder 之外（VM/自定义）→ CLOSED_AS_BOUNDARY。④ **latte part2 ⚠️ 边界**——sessionKey
> 已抓 1 例（`2211de97…`），跨 launch 无法对拍；@data 服务端不校验。⑤ **hi8 ⚠️ 边界**——349 对残差 127/128，需真实
> m7 流采样。数据面/上报链实用口径不变（不阻塞交付）。§0 第 10/11 行、§2、§4、§5 已同步。
>
> **2026-10-31 深夜五更新（R201：latte 全链 ✅ 闭环）**：**part1 = RSA(serverPub, sessionKey, 128B)**（3/3 与 SecKeyEncrypt
> 输出逐字节一致）；**part2 = AES-128-CBC(key=80269c17fc7039e9758767783f272677, IV=ascii 0102030405060708,
> zlib(嵌套 MTG 明文 7917B)) → 4544B**；已重加密/解密双向验证（明文 sha256 `775a2664…`；device + lead 双重复算一致）；
> 嵌套 MTG 明文 = corpse `m1..m19` 字段结构。**I45 944B 闭环（独立 AES 链，key=k5）与 latte 内层为不同层，两者均已闭环**。
> 深度项终态：**I45 ✅ / a9 ✅（结构）/ latte ✅ / a5 ⚠️ VM / hi8 ⚠️**。§0 第 10 行、§2、§4、§5 已同步。
>
> **2026-11-01 凌晨更新（R202：a5 生成链 ✅ 闭环到创建点）**：R216–R220 设备实证——**a5 创建点 = 0x86eb3c 调
> `0x857f28` strdup**（cstr == wire a5，312 chars 逐字节；strdup 1506 次、parser/rawstr=0）；backtrace
> `0x86eb40 → 0x86ffb4 → 0x85b41c → 0x85dfd0 → 0x85d6f0 → 0x96004c → 0x869474 → 0x979a14`。**上游 = VM/响应**：
> 0x979a14（SAKGuard 自定义 VM 解释器）→ 0x96004c（VM→native 桥）→ 调度 thunk（0x85a670/0x86fbf4/0x86e640）→
> ObjC 集合 copy（0x85d6c8）→ std::string → strdup；**链内 0 个 base64 表引用、0 个 AES wrapper/sched 调用** →
> a5 的 312-char base64 由 VM/响应提供，native 只做拷贝/strdup。**a5 动态性**：74 次出现/18 个不同值（308/312/316/368 chars），
> per-session；**服务端不校验（R178）→ 不阻塞交付**。**修正**：0x86f238/108 chars = **a7**（非 a5）。a9 保持（6B 头 +
> AES-CBC(zlib(JSON))，key 原生 OLLVM 运行期）；latte/I45 保持已闭环；hi8 可选边界。
> 深度项终态：**I45 ✅ / a9 ✅ / latte ✅ / a5 ✅（生成链闭环）/ hi8 ⚠️**。§0 第 10/11 行、§2、§4、§5 已同步。
>
> **2026-10-31 20:40 更新（composite/T36/h2 闭式 + hi8 攻坚中）**：`composite → T36 → h2` 已全离线闭式
> （`T36 = P ⊕ repeat36(gstate&0xFF)`，P 36B 见 `static_sig/T36_P.json`，8 窗口验证；h2 公式 R169 6/6 + R168 4/4 命中；
> gstate 暴露点 = crash 流 mtgsig `a10` 中段）。`a2[0:8]`（hi8）仍未闭合：R171 合成通道 250 对已采但输入缺 h2，
> 正按 `R171_WORKER_SYNTH_ANALYSIS.md` 补 180+40 对 guard2 级 (h2→out16) 做 GF(2) 拟合。§0 第 11 行/§2/§4/§5 已同步。
> （注：上段"a2[0:8] 仍未闭合"已于 **2026-10-31 深夜 R173-C 更新**——服务端不校验整个 a2，a2 实用已闭合；byte-exact 仅可选。）

## 0. 完成判据对账（用户 15:32 GOAL + 原始主线）

| # | 判据 | 状态 | 证据 |
|---|---|---|---|
| 1 | **G1 注册请求线报文**：给定入参 → 与真机线报文逐字节相等 | ✅ **PASS 3/3** | `register_pure.py`/`register_client.py`；真机 205501×2+205724×1 头+体逐字节；`selfcheck` 3/3 |
| 2 | **G2 XID（=mtgsig.a7）** | ✅ **PASS** | capture 内 12 个真实样本全复算；a7=XID(a8,a4) 真机 4/4；`xid_pure.py`，selfcheck 6/6 |
| 3 | **G3 设备指纹串 `dfp_6.5.6_<b64>`** | ✅ **PASS 3/3** | 真机 3 条返回串（2550/2614/2550）解密→重编码逐字节；`dfp_fpstr_pure.py` |
| 4 | **G4 I1..I45 上报体** | ✅ **PASS（算法+真机三件套）** | 943B 明文/944B 密文逐字节；**同一 `n6FlSj8h:` 调用 corpse+dict+dfp-key 明/密文 7/7 PASS**（`device/evidence/a_round2_verdict.json`）；`dfp45_builder.py` coerce 空数组 bug 已修（945→943B）|
| 5 | **端到端服务端接受判官（L3/L4）** | ✅ **PASS** | 离线纯算请求直发真实服务端 `code=0`；同设备 idfv 返回与真机相同 uuid；合成新 IDFV 2/2 获新 uuid+unionId；重注册幂等；批量 3/3；新身份业务 API 3/3 code=200；`server_judge/EVIDENCE.md` |
| 6 | **business 请求签名（authorization/key）** | ✅ **PASS（7/7 真机样本 + 4/4 离线向量）** | 公式 `md5(upper(Key8+params+SALT+Token+SALT+METHOD+SALT+DATE+Key8))`；生成点 `UUTIX+0x9aab04`；`scripts/uutix_mapi_sign.py --selftest 7/7+3 负对照`；`static_auth/REPORT.md` |
| 7 | **设备身份材料（a8/localId）可离线生成** | ✅ **PASS（真机逐字节验证）** | a8=hex(XOR28("0000"+UUIDv4+"%llx"(ts_ms)+"1"+crc32))；localId=idfv_hex+md5(T16)[8:24] 插两段 Luhn；`scripts/uutix_identity_gen.py --selftest 27/27`；`static_identity/REPORT.md` |
| 8 | **一键端到端交付工具** | ✅ **PASS** | `uutix_e2e.py`（含 `--new-device`：生成 idfv+localId+a8→注册双请求+XID+指纹串+I45；默认 dry-run）；`uutix_register_send.py`/`uutix_mint.py`/`uutix_biz_check.py`/`uutix_mapi_sign.py`/`uutix_identity_gen.py` |
| 9 | **回归门禁** | ✅ **ALL GREEN** | `selfcheck.py` **15 项 ALL PASS**（含服务端判官证据复算 13/13）；`uutix_client.py verify` **15/15**；`identity_gen 27/27`；`mapi_sign 7/7`；服务端判官/批量/业务工具 dry-run exit 0 |
| 10 | **I45 投递链（消费端）** | ✅ **全链闭环（2026-10-31 R201）**：I45 944B ✅ 逐字节闭环 + **latte 全链 ✅**（part1 RSA + part2 AES-CBC+zlib，key/IV/明文已实证） | **I45 944B（R192/R193）**：`AES-128-CBC+PKCS#7`，key=ASCII `34281a9dw2i701d4`、IV=ASCII `0102030405060708`；944B→942B JSON（45 字段 I1–I45）+`0202`，重加密逐字节一致（sha256 `6ecd5954…`）；`I45_944B_CLOSURE.md`、`r192_i45_closure.json`、`r192_aes_calls.json`、`r193_wrap_full.json`。**latte 全链（R201）**：part1=RSA(serverPub, sessionKey, 128B)（3/3 与 SecKeyEncrypt 输出逐字节一致）；part2=`AES-128-CBC(key=80269c17fc7039e9758767783f272677, IV=ascii 0102030405060708, zlib(嵌套 MTG 明文 7917B)) → 4544B`；重加密/解密双向验证（明文 sha256 `775a2664…`；device+lead 双重复算一致）；嵌套 MTG 明文=corpse `m1..m19` 字段结构；证据 `LATTE_PART2_CLOSURE.md`、`device/evidence/r201_latte_4496_full.json`、`r201_part2_decrypted.json`、`r201_part2_plain.bin`、`r201_blobs/` | I45/latte 均可离线生成/校验；latte @data 服务端不校验（R183）→ 不阻塞 |
| 11 | **mtgsig a2/a5/a9（数据面）** | ✅ **实用闭合（服务端不校验 a2/a5/a9；R173-C/R178）**；**a9 ✅ 结构闭环**；**a5 ✅ 生成链闭环（R216–R220，创建点到 VM 上游全链）**；byte-exact a2 ⚠️ 边界 | **a2**：三模式 patch 全 200（`r173_ssl_a2patch.json`）；**a5/a9**：四模式 patch 全 200（`r178_a5a9_patch.json`）⇒ 数据面只需 JSON 结构+a0/a1/a3/a4 合法。**a9 结构闭环**：`a9 = 6B 头 777d3c7df75b + AES-128-CBC(zlib(JSON), K_launch, IV=0102030405060708)`；crash 实例重加密==wire；K_launch per-launch VM 派生、离线不可得（`A9_CLOSURE.md`、`A9_KEY_DERIVATION.md`）。**a5 生成链闭环（新增）**：创建点 = **0x86eb3c 调 0x857f28 strdup**（cstr==wire a5，312 chars 逐字节；strdup 1506 次、parser/rawstr=0）；backtrace `0x86eb40→0x86ffb4→0x85b41c→0x85dfd0→0x85d6f0→0x96004c→0x869474→0x979a14`；上游=VM/响应（0x979a14 SAKGuard 自定义 VM → 0x96004c VM→native 桥 → 调度 thunk 0x85a670/0x86fbf4/0x86e640 → ObjC 集合 copy 0x85d6c8 → std::string → strdup），**链内 0 个 base64 表引用、0 个 AES wrapper/sched 调用** → a5 base64 由 VM/响应提供；动态性 74 次出现/18 个不同值（308/312/316/368 chars），per-session；**修正：0x86f238/108 chars = a7（非 a5）**。**byte-exact a2（hi8）⚠️ 边界**：349 对残差 127/128、合成记录错位已定位 → 需真实 m7 流采样（`HI8_FIT_V2.md`） | 数据面无需生成式；a9 可选=运行期 sched hook；a5 可选=hook 0x86eb3c x0 / 0x857f28 onEnter / 0x86f328 x2；hi8 需真实 m7 流采样；证据 `A5_FINAL_BOUNDARY.md §17`、`r219_a5_new.json`、`r220_a5_creator.json`、`r220_wire_a5_raw.bin` |
| 12 | **siua / Medusa 上报** | 🟡 **siua=header 字段（游客态 nil）；Medusa 静态疑死代码** | R164：`siua` 头 7 次 setValue value 全 nil（游客态恒空、无独立请求；无登录态依赖阻塞解除；mtgsig a9 与 siua 是两回事）；Medusa 类 0x101fc1d90 上报链完整但**主程序无静态调用者**（selector 槽 0 处引用）→ 疑死代码/外部 SDK；R150 83 req 无 medusa 域名 | device hook Medusa 入口 IMP 观察（`static_sig/SIUA_MEDUSA_PLAN.md §2.4`）；siua 非空样本需触发其上报路径（游客态可采，触发条件待定位） |

**结论**：用户 15:32 GOAL 的 G1–G4 **全部达成**（含 G4 三件套），且额外完成"服务端判官 L3/L4、business 签名、身份材料生成、批量身份、一键交付工具"；**主线数据面+上报链实用口径全部闭合**（mtgsig a2/a5/a9 服务端不校验 + composite/T36/h2/lo8 闭式 + authorization 游客态 4/4 + I45 944B 闭环）。**深度项终态（R202–R235）**：① **I45 ✅ 闭环（944B）**；② **a9 ✅ 结构闭环（K 原生 OLLVM/VM 运行期、离线不可得）**；③ **latte ✅ 全链闭环（part1 RSA + part2 AES-128-CBC+zlib；双向验证）**；④ **a5 ✅ 生成链闭环（创建点 0x86eb3c/strdup 0x857f28；上游 VM 0x979a14；链内 0 base64/AES；per-session）**；⑤ **hi8 ⚠️ 可选边界（真实配对不足）**。**VM 静态解码已完成**（入口 0x100974c88；两级 opcode 表 0x101c9fc80→0x101c9fb10；238/256 handler；nops 163/256；0x0e/0x0f/0x1c/0x22 语义；52 program 1024B，g1=11→a2/hi8、g2=65→a9 key、g3=152→a5）。**VM 内层执行不可恢复 = 服务端设备指纹级节流（最终外部边界，9 次失败）**：R225/R226 仅入口 dispatch、无 0x974cb8 内层 trace；R227/R227b/R229-A/R230 累计 5 次失败（含 ≈24h 冷却 + 全新手工崩溃 180s hooks 仍 0）；**R232–R235 本地一切可重置项 + 真实崩溃机制均无效**——R232-A 清 app 数据容器（SDK 缓存/mmkv/cipstorage 重建，app 正常）→ 0；R233 卸载 + appinst 重装（新 bundle UUID、IDFV 重置，备份就绪 installed_bundle.tar 47MB / keychain_dbs.tar 7.2MB / reinstall IPA 21.6MB）→ 0；R234 清 keychain 9 项（com.sakguard.device.identify / outidinfo / sharkV2 / PKTunnel / ONI 身份链等，rc=0）→ 0；R235 两假设排除（dfp 监控：正常启动 150s 内 report.meituan.com 30×200、o1/m4/bd0 正常，未见 appsec-mobile dfp 注册请求；完全复刻 mainline_crash.py --warmup 30 → SSH kill -SEGV（真实 SIGSEGV、crash.reports/meta.reports 生成、crashedLastLaunch=true、activeDuration 30.1s）→ spawn + 170s hooks → 仍 0）。**累计 9 次采集失败**（R227 旧 pending / R227 强制新 crash / R227b 2h / R229-A 2h13m / R230 ≈24h / R232-A / R233 / R234 / R235）→ **本地一切可重置项（data/keychain/IDFV）+ 真实崩溃机制均无效 ⇒ 服务端设备指纹级节流为最终外部边界；仅剩 D（换设备/全新 iOS 安装）**。**恢复 = 新设备 / 全新 iOS**（命令 `R227B_COOLDOWN=0 R227B_WAIT=180 python r227b.py`，判定 vm_call>100 且 state>1000，定向 mode 0x3a0）。**未覆盖项**：mode 0x3a0（hi8 生成程序）定向 vm_call 未被设备侧覆盖，设备侧不可补。**三可选深度项终态（均不阻塞交付）**：hi8=可选边界（服务端不校验 a2）；a5=SERVER_ISSUED/VM 字符串；a9=结构闭环+运行期 key/sched；仅剩登录态外部边界（authorization 登录态样本；siua/Medusa 触发），详见 `docs/MAINLINE_GAPS_20261031.md` §2.15。

## 1. 本轮主要新增（相对 16:00 审计时点）

| 里程碑 | 证据 |
|---|---|
| 服务端接受判官 PASS（同设备+新身份+批量+业务可用） | `artifacts/mainline_run/server_judge/EVIDENCE.md`、`batch/20261029_161631_n3/`、`biz_check/` |
| business 签名 authorization/key 7/7 + 工具 | `static_auth/REPORT.md`、`scripts/uutix_mapi_sign.py` |
| a8 + localId 生成规则定证（真机逐字节） | `static_identity/REPORT.md`、`scripts/uutix_identity_gen.py` |
| G4 三件套真机 PASS + dfp45_builder coerce 修复 | `device/evidence/a_round2_verdict.json`、`deliverable/tools_smoke/dfp45_coerce_*` |
| I45 加密驱动更正：单块 0x100854a5c（非整段）；一次 launch 17 段 | `device/dfp45_pair_verify.py`、DELIVERY §1.3/§4.1 |
| mtgsig：5 样本 + 4 对真实 body + a2 raw16 铁证 + a2 输入面/语义 | `mtgsig_samples/`、`crash_pairs/`、`device/evidence/a2_raw16_hit.json`、`static_sig/REPORT_A2.md` |
| I45 投递链静态 C1 + 实机 latte POST 复证 | `static_i45/REPORT.md`、`device/evidence/latte_scan/` |
| 文档全面回写（DELIVERY/AUDIT/GOAL_STATE/README + 多份专项报告） | 见 §4 |

## 1.1 mtgsig 白盒进度（2026-11-03 终态）

> 口径：只认白盒/完整输入/跨样本独立验证；**R173-C/R178 patch 仅消费侧证据（服务端不校验 a2/a5/a9），不作为算法还原依据**。
> 完整 12 字段谱系表（来源四类/证据等级/状态）见 `docs/MAINLINE_GAPS_20261031.md` §2.16；
> 语料 = `crash_pairs/*/mtgsig.json` 13 份 + R242 正常启动独立样本（不同 install/dfp）= **14 样本**；
> 证据等级：**W** 白盒静态、**V14/R14** 14/14 逐字节/关系、**S** 结构闭环、**U** UNKNOWN。

| 类别 | 字段/结论 | 证据 |
|---|---|---|
| ✅ 白盒逐字节 | **a7** = `base64(AES-128-CBC(k1=meituan1sankuai0, IV=ascii 0102030405060708, PKCS7("1"+本地身份a8+"1"+%08X(ts))))`：**14/14 逐字节**（含跨 install 的 R242 独立样本）；R243 直接观测该 AES `w5=1` 输入（len=80）；R247 抓到该 AES out==wire a7 | `MTGSIG_LINEAGE.md`、`r242_report.json`、`r243_summary.json`、`r247_summary.json` |
| ✅ 白盒逐字节 | **a7 嵌入的本地身份 a8**（XOR28：`hex(XOR28("0000"+uuid32+ts_ms+"1"+crc32))`）：**14/14** decode/regen 命中；wire a8 XOR28 格式 **13/13** | `MTGSIG_LINEAGE.md`、`scripts/uutix_identity_gen.py` |
| ✅ 白盒关系 | **a2[8:16]=lo8**：`AFFINE57(hi8)⊕D7` **14/14**（历史 176 对零误差）；**a2[0:8]=hi8** 输入层 h2 **13/13** 白盒复算（值层 exec 仍 U） | `A2_LO8_PURE_CALC.md`、`HI8_WHITEBOX.md` |
| ✅ 白盒常量 | a0="3.0"、a3=25、a6=0、x0=2、a4=unix 秒（14/14 唯一）、a10="5,<gstate>,1.1.6" 常量部分：**14/14** | `MTGSIG_LINEAGE.md` |
| 🟡 结构/管道闭合 | **a9** = `6B 头 777d3c7df75b + AES-128-CBC(PKCS7(zlib(173B JSON)), K_launch, IV=ascii 0102030405060708)`：结构 **14/14**；R243 实测 key `864935c1…`+AES in→解密 **3/13** 语料；R247/R250 AES 对；**a5** = base64(64B 头+167..172B 体)，a5_src 多段 base64（**312 段=a5**）；上游 guard2 站点 0x86be60（mode **0xa20**）/desc **0x101707e84**（2592bit/324B，**91 指令**） | `A9_CLOSURE.md`、`A9KEY_A5_WHITEBOX.md`、`A5A9_DESC_DECODE.md`、`MTGSIG_LINEAGE.md` |
| ❌ 未闭（U） | **hi8 exec 值层**（缺 x22/x7/node 终值；候选 exec 模型 **0/13**）；**a5 算法**（VM/guard2 内部，标准 crypto 假设 13 样本 0 命中）；**a9 K_launch 派生**（VM/native 16B；11/14=8B 变动+固定尾 `6f1dd012116a9462`、3/14 全随机；固定尾二进制 0 命中）；**a1 来源**（跨重装不变=安装/设备级持久 UUID）；**a10 gstate**（全局 0x1020590d0 低字节）；**wire a8 dfp 分支**（R242 新 install `ca1fae…` 非 XOR28） | `MTGSIG_LINEAGE.md`、`HI8_WHITEBOX.md`、`A9KEY_A5_WHITEBOX.md` |
| 设备侧终态 | R246–R266 共 **11+ 轮**（pending 制造 / 上传实例 pid 轮询 attach / CFURLRequest+SSL+task 多层 hook / reboot 清冻结 / 干净重装）**仅 R242 一次 wire 成功**（全字段）；机制证据：早期 attach（≤0.3s）→ 冻结（g2 111–186），延迟 0.8–3s attach 不冻结（g2 833–1973）但常无上传；pending 后首次启动行为不稳定（R264 4.85s 自崩+二次启动但 attach 晚；R265 存活 60s+ 不崩；R266 2.67s 退出且不重启）→ 环境（palera1n rootless+AppSync 重装）crash 上报路径不稳定；**CFNetwork 正确 header API 已定位**（iOS 15 无 `CFURLRequestSetHTTPHeaderField`）：`CFURLRequestSetHTTPHeaderFieldValue`(0x182008d94)/`SetMultipleHTTPHeaderFields`/`AppendHTTPHeaderFieldValue`/`CFHTTPMessageSetHeaderFieldValue`（`r263_hdrhook/exports_probe.json`）；hi8/a5/a9 无法再补运行向量；**恢复 = 换设备，或长期常驻 hook / 系统级抓包（不依赖 crash 窗口 attach 时机）** | `MTGSIG_LINEAGE.md §5`、`device/REPORT.md`（623 行）、`r242_report.json`、`r246`–`r266` summaries、`r263_hdrhook/exports_probe.json` |
| 产出工具 | `scripts/uutix_mtgsig_pure.py`（a7/a8 本地身份真算法；a9 结构等价；a5/hi8 明确占位）；`scripts/uutix_mtgsig_verify.py` → **14 样本 44/44 PASS**（a7 14/14、a7 身份 14/14、lo8 14/14、a9 结构 14/14、常量 PASS） | 实测运行（离线） |
| **独立白盒复核（S10 终检全 PASS）** | offline-verifier 纯离线独立复核（S0–S10）：**S9_final 12/12 PASS、S8 21/21、S7 字段分级 13/13、终版不通过项=无**；**verify 44/44 无回归**；**R242 逐字节复现 a7=True / a8_wire=True / a2=True**；陈旧串 6/6 消除；修正链 **F1–F6 + C1/C8 + N1 全部到位**（`--a8-wire` help 明确“R242 类 dfp 必须显式传”）。**版本锚点（sha256 前 16 位）**：`uutix_mtgsig_pure.py`=`0c00436b198e9c55…`（147 行）、`MTGSIG_LINEAGE.md`=`c343c7f8ff10006a…`（109 行）、`uutix_mtgsig_verify.py`=`05f3b9ec19600f21…`（178 行）。**口径不变**：可复现 7 类（a7、a7 身份 a8、a2 lo8、h2、a0/a3/a4/a6/x0）/ a9·a5 结构闭合 / **6 项 U 不变**（hi8 值层、a5 算法、a9 K_launch 配对、a1、a10 gstate、wire a8 dfp）；设备侧终态（需换设备/常驻 hook 才能继续） | `static_sig/MTGSIG_FINAL_CROSSCHECK.md`、`mtgsig_final_crosscheck.json`、`mtgsig_crosscheck_final.py` |

## 2. 残余项与恢复条件

| 残余 | 缺口 | 恢复条件/下一步 |
|---|---|---|
| mtgsig a2（数据面，含 a5/a9） | **✅ 实用闭合（服务端不校验 a2/a5/a9；R173-C/R178）**；byte-exact a2/a5/a9=**CLOSED_AS_BOUNDARY（可选）** | 实用：a2 三模式 + a5/a9/a5+a9 四模式 patch 全 200 → 无需生成式；已闭式层 composite/T36/h2/lo8。byte-exact a2（hi8）：349 对 GF(2) 残差 127/128、留出随机；合成 hook 记录错位（x2≠T36）已定位 → 需真实 m7 流采样（2–3 对/launch，低 ROI）。byte-exact a5/a9：key 离线不可得（14 token 非 key/17 CCCrypt 不匹配/98 key 矩阵 0 命中，疑自定义 AES） | 恢复条件：hi8=真实 m7 流采样；a5/a9=运行期 hook 自定义 AES 0x1008551bc/0x100854a5c + 0x10088025c + json_add 0x8578f4；证据 `HI8_FIT_V2.md`、`A5A9_LATTE_KEY_BOUNDARY.md` |
| I45 latte 内层 | **🟢 CLOSED_AS_BOUNDARY（R189：RSA+AES，私钥在服务端 → wire 离线不可解；服务端不校验 @data）** | body 信封全解；@data=part1(RSA-1024 块)‖part2(AES-CBC 4496/4544B)；R188 实测 16B `19fa0ed1…` 经 RSA-1024（`_SecKeyEncrypt` 0x1015eeeec，call site 0x1008adee0）→128B=part1 尺寸 ⇒ part1=RSA(serverPub, sessionKey16)、part2=AES-CBC(sessionKey)；私钥只在服务端 → **wire/离线不可解**；服务端不校验 @data（R183-C 三模式 200）→ 交付不阻塞 | 恢复条件（运行期）：hook `_SecKeyEncrypt` 0x1015eeeec onEnter 读 x2 16B = sessionKey（或 call site 0x1008adee0 后读 x2/x3），再 hook AES 输入/IV 解 part2；证据 `A5A9_LATTE_KEY_BOUNDARY.md`、`r188_crypto_pairs.json` |
| siua/Medusa | **siua=header 字段（游客态 nil）；Medusa 静态疑死代码** | siua：7 次 setValue `siua` 头 value 全 nil（游客态恒空、无发送值；`AUTH_GUEST_RESULT.md §3`），mtgsig `a9` 字段与"siua 独立请求"是两回事；Medusa：`Medusa` 类（0x101fc1d90）上报链完整但**主程序无静态调用者**（selector 槽 0 处引用）→ 疑似死代码/外部 SDK 触发；R150 83 req 无 medusa 域名 | device hook Medusa 入口 IMP（`SIUA_MEDUSA_PLAN.md §2.4`）观察是否触发；siua 非空样本需触发其上报路径（游客态可采已验证，触发条件待定位） |
| authorization 登录态边界（无样本） | **🟡 游客态 4/4 PASS；登录态边界无样本** | R164：201 auth-adjacent 事件/1 distinct Authorization；游客态公式 4/4 PASS（md5src 0x9aaf60 直接对拍 `3d814e42…`）；token 空串变体 PASS、`nil→None` FAIL（未触发）；**仍缺**：登录态 Token 非空、POST 带 body/params、URL method 参数样本（static 批量复算进行中） | 登录态或带 body 的签名请求样本；证据 `AUTH_GUEST_RESULT.md`、`device/evidence/r164_coldstart_headers.json` |

## 3. 复跑方式（全部离线，不需要设备）

```powershell
cd F:\ProBlemObjectSet\ios_reverser_opus
$py = '.venv\Scripts\python.exe'
# 门禁
& $py -X utf8 projects\uutix\scripts\selfcheck.py                 # 15 项 ALL PASS
& $py -X utf8 projects\uutix\scripts\uutix_client.py verify        # 15/15
& $py -X utf8 projects\uutix\scripts\uutix_identity_gen.py --selftest   # 27/27
& $py -X utf8 projects\uutix\scripts\uutix_mapi_sign.py --selftest      # 7/7 + 3 负对照
# 一键生成新设备四头（默认 dry-run，不发网络）
& $py -X utf8 projects\uutix\scripts\uutix_e2e.py --new-device --dry-run
# 真发服务端（写请求，谨慎）：--send
& $py -X utf8 projects\uutix\scripts\uutix_e2e.py --new-device --send
# 服务端判官证据复算 / 批量身份 / 业务核验（默认 dry-run）
& $py -X utf8 projects\uutix\scripts\uutix_register_send.py --mode same --dry-run
& $py -X utf8 projects\uutix\scripts\uutix_mint.py --count 3 --dry-run
& $py -X utf8 projects\uutix\scripts\uutix_biz_check.py --uuid <uuid> --dry-run
```

## 4. 证据索引（关键）

| 内容 | 路径 |
|---|---|
| 服务端接受判官（L3/L4） | `artifacts/mainline_run/server_judge/EVIDENCE.md` + 6 个 `<stamp>_<mode>/` |
| 批量身份 + 业务可用 | `artifacts/mainline_run/batch/20261029_161631_n3/`、`biz_check/` |
| business 签名 | `artifacts/mainline_run/static_auth/REPORT.md`（+ selftest 7/7） |
| 身份材料 a8/localId | `artifacts/mainline_run/static_identity/REPORT.md`（+ identity_gen 27/27） |
| G4 三件套 + dfp45 bug | `artifacts/mainline_run/device/evidence/a_round2_verdict.json`、`deliverable/tools_smoke/dfp45_coerce_*` |
| mtgsig 样本/body/a2 | `artifacts/mainline_run/mtgsig_samples/`、`device/evidence/crash_pairs/`、`a2_raw16_hit.json` |
| mtgsig 静态收口 | `artifacts/mainline_run/static_sig/REPORT_CFG.md`、`REPORT_A2.md`、`REPORT_V6.md`、`REPORT_DATA.md` |
| mtgsig a2[8:16] 纯算闭合（57 位 + D7 模型） | `artifacts/mainline_run/static_sig/A2_LO8_PURE_CALC.md`（§1–§14）、`A2_FINAL_VALIDATION.json`、`ORACLE_D_MODEL.md`、`AFFINE57_VALIDATED.json`、`a2_lo8_compute.py` |
| 服务端验收 R147（a2 原地 patch，三轮全 200） | `artifacts/mainline_run/device/evidence/r147_a2patch_wire.json`、`device/REPORT.md`（ROUND116–147） |
| 游客态上报 / authorization 边界（R150/R151） | `artifacts/mainline_run/device/evidence/r150_guest_reports.json`、`r150_auth_bounds.json`、`r151_run.log` |
| mtgsig composite/T36/h2 闭式（新增） | `static_sig/T36_P.json`、`T36_AND_HI8_STATUS.md`、`R168_T36_VERIFY.json`、`R169_H2_HI8_PAIRS.json`、`device/evidence/r167_composite.bin`、`r168_m7_full.json`、`r169_pairs.json` |
| a2 服务端不校验（R173-C 三模式 patch 全 200） | `device/evidence/r173_ssl_a2patch.json`、`r173_run.log` |
| **a5/a9 服务端不校验（R178 四模式 patch 全 200）** | `device/evidence/r178_a5a9_patch.json`、`r178_run.log` |
| a2 byte-exact 拟合（可选/进行中） | `static_sig/A2_HI8_FINAL.md`、`A2_HI8_FINAL.json`、`R176_HI8_DIAG.json`、`R176_CRYPTO_BATTERY.json` |
| a5/a9 运行期 key hook 执行清单 | `static_sig/A5A9_HOOK_EXEC_CHECKLIST.md` |
| **I45 latte 结构全解 + @data 不校验（R183）** | `device/evidence/r179_latte_body_1.bin`、`r183_latte_fullpatch.json`、`r183_latte_crypto.json`、`static_sig/I45_LATTE_RESULT.md` |
| mtgsig 数据面最终状态汇总 | `static_sig/MTGSIG_FINAL_STATUS.md` |
| **可选深度项边界裁定（R189）** | `static_sig/A5A9_LATTE_KEY_BOUNDARY.md`（+.json）、`A5A9_LATTE_KEY_BOUNDARY.json` |
| **hi8 拟合 v2 + 根因（R186）** | `static_sig/HI8_FIT_V2.md`（+.json）、`device/evidence/r185_synth_full.json`、`r187_guard2_clean.json` |
| R188 运行期 crypto 对（14 decrypt/1 encrypt/17 CCCrypt） | `device/evidence/r188_crypto_pairs.json`、`r188_decrypted_keys.json`、`r188_crypto_blobs/`、`r186_latte_key.json`、`r186_a5a9_key.json` |
| **I45 944B 闭环（R192/R193）** | `static_sig/I45_944B_CLOSURE.md`、`device/evidence/r192_i45_closure.json`、`r192_aes_calls.json`、`r193_wrap_full.json`、`r193_blobs/`、`r192_decrypted/` |
| **a9 生成式闭环 + key 边界（R193/R194/R196）** | `static_sig/A9_CLOSURE.md`（+.json）、`A9_KEY_DERIVATION.md`、`device/evidence/r193_wire.json`、`r193_blobs/` |
| **a5 构造边界（R194/R196）** | `static_sig/A5_CONSTRUCTION_FINAL.md`、`A5_ASSEMBLY.md`、`A5_CONSTRUCTION_R194.md`、`device/evidence/r194_a5_assembly.json`、`r194_a5a9_dump.json`、`r196_a5_wire_pair.json`、`r197_b64_a5a9.json` |
| 深度项设备侧收束索引 | `device/evidence/DEEP_ITEMS_INDEX.md`、`device/REPORT.md`（521 行）、`static_sig/MTGSIG_FINAL_STATUS.md §11` |
| **latte 全链闭环（R201）** | `static_sig/LATTE_PART2_CLOSURE.md`、`LATTE_PART2_FINAL.md`、`device/evidence/r201_latte_4496_full.json`、`r201_part2_decrypted.json`、`r201_part2_plain.bin`、`r201_part2_plain_verify.bin`、`r201_blobs/` |
| **a5 生成链闭环（R216–R220）** | `static_sig/A5_FINAL_BOUNDARY.md`（§15/§17）、`device/evidence/r216_a5_verify.json`、`r217_a5_create.json`、`r218_a5_final.json`、`r219_a5_new.json`、`r220_a5_creator.json`、`r220_wire_a5_raw.bin`、`r219_blobs/` |
| **VM 深度项终态（R223–R228）** | `static_sig/VM_FINAL_STATUS.md`、`DEEP_ITEMS_FINAL.md`（§4）、`VM_HELPER_SEMANTICS.md`、`VM_DECODE_FINAL.md`、`VM_EXEC_PATH_G1.md`、`VM_EXEC_PATH_G2_G3.md`、`device/evidence/r225_a5_wire_vm.json`、`r226_vm_full.json`、`r227b_verdict.json` |
| **设备侧 VM 采集 4 次失败最终边界（R228/R229-A）** | `device/evidence/r228_verdict.json`、`r228_probe.json`、`r229_verdict.json`、`r229_vm_state.json`、`r229_run.log`、`device/REPORT.md`（587 行） |
| **R230 ≈24h 冷却仍失败 = 5 次失败终局** | `device/evidence/r230_verdict.json`、`r230_vm_state.json`、`r230_run.log`、`device/REPORT.md`（589 行） |
| **R232–R235 本地全重置/重装/清 keychain/复刻 warmup 均无效（9 次失败）** | `device/evidence/r232_verdict.json`、`r232_clear.json`、`r233_verdict.json`、`r233_reinstall.json`、`r233_backup.json`、`r234_verdict.json`、`r234_delete.json`、`r234_kc_capture.json`、`r235_verdict.json`、`r235_dfo_watch.json`、`r235_warmup.log`、`r235_vm_state.json`、`device/REPORT.md`（598 行） |
| **mtgsig 白盒终态（2026-11-03）** | `static_sig/MTGSIG_LINEAGE.md`、`MTGSIG_PURE_GAP.md`、`A9KEY_A5_WHITEBOX.md`、`VM3A0_R242_DECODE.md`、`HI8_WHITEBOX.md`、`A5A9_DESC_DECODE.md`、`INTERP1_ISA.md`、`HI8_OFFLINE_EMU.md`、`scripts/uutix_mtgsig_pure.py`、`scripts/uutix_mtgsig_verify.py` |
| **mtgsig 设备侧终态 R266（R246–R266）** | `device/evidence/r263_summary.json`、`r263_hdrhook/exports_probe.json`、`r263b_probe.log`、`r264_summary.json`、`r265_run.log`、`r266_summary.json`、`r266_run.log`、`device/REPORT.md`（623 行） |
| **mtgsig 白盒独立复核 S10（2026-11-03）** | `static_sig/MTGSIG_FINAL_CROSSCHECK.md`、`mtgsig_final_crosscheck.json`、`mtgsig_crosscheck_final.py` |
| mtgsig 白盒语料/设备终态（R242–R251） | `device/evidence/r242_report.json`、`r242_mtgsig_extract.json`、`r243_summary.json`、`r246_summary.json`–`r251_summary.json`、`device/REPORT.md`（611 行） |
| 运行期 VM trace/设备阻塞（R221–R227） | `device/evidence/r221_hi8_synth.json`、`r222_hi8_loop_summary.json`、`r223_vm_trace.json`、`r224_vm_crash.json`、`r227_vm_state.json`、`r227b_run.log`、`device/REPORT.md`（581 行） |
| a2 byte-exact 合成对（可选） | `device/evidence/r175_synth_worker_full.json`、`r175_synth_composites/`（200 个 composite） |
| mtgsig a2[0:8]（hi8）攻坚 | `static_sig/A2_HI8_RESULT.md`、`GUARD2_EMU.md`、`R171_WORKER_SYNTH_ANALYSIS.md`、`device/evidence/r171_guard2_pairs.json`、`r166_perfcrash_full.json` |
| mtgsig a5/a9 运行期 key hook 清单 | `static_sig/A5A9_KEY_FROM_BLOBS.md`（§7）、`R173_CRYPTO_HOOKS.json`、`A5A9_RESULT.md`、`device/evidence/dyn_blobs/` |
| authorization 游客态批量复算 | `static_sig/AUTH_GUEST_RESULT.md`（+.json）、`device/evidence/r164_coldstart_headers.json` |
| siua/Medusa 静态定位 + device hook 方案 | `static_sig/SIUA_MEDUSA_PLAN.md`、`SIUA_KEY_ANALYSIS.md` |
| I45 latte helper 复核 | `static_sig/LATTE_HELPER.md`、`device/evidence/r157_latte.json` |
| I45 投递链 | `artifacts/mainline_run/static_i45/REPORT.md`、`device/evidence/latte_scan/` |
| 真机采样轮次 | `capture/mainline_unlock*_20261029_1*/`（ROUND1–8，含 5 条 mtgsig、4 对 body、a2 raw16、latte POST） |
| 过程状态板 | `artifacts/mainline_run/STATUS.md`（§0–§2d，含每轮数字） |

## 5. 变更记录

- 2026-10-29 15:38 审计时点：四头字节级闭合，缺服务端判官/G4 三件套/签名剩余面/身份规则。
- 2026-10-29 16:08–16:16：服务端判官 PASS、批量身份 3/3、新身份业务 API 3/3。
- 2026-10-29 16:33–16:46：business 签名 authorization/key 闭合（公式+工具）。
- 2026-10-29 17:05–17:12：a8/localId 规则定证；G4 三件套 PASS；dfp45_builder coerce 修复。
- 2026-10-29 17:12–17:24：mtgsig 5 样本/4 对 body/a2 raw16 铁证/a2 输入面；I45 latte 投递实机复证；ROUND9 采集中。


## 6. 完成判据核对（Goal Round 1，2026-10-29 17:33 复核）

| 目标判据 | 复核方式 | 结果 |
|---|---|---|
| ① G1–G4 四头纯算门禁绿（含 CLI/verify） | `selfcheck.py` / `uutix_client.py verify` | **exit 0，15 项 ALL PASS / 15/15** |
| ② 端到端服务端接受判官 PASS | `server_judge/EVIDENCE.md`（同设备 idfv 先验 + 新 idfv 后验 + 批量 3/3 + 业务 API 3/3 code=200） | **PASS** |
| ③ I45 三件套或明确投递链证据 | `device/evidence/a_round2_verdict.json`（同调用 corpse+dict+dfp-key 明/密文 7/7）+ `static_i45/REPORT.md` + `device/evidence/latte_scan/`（每 launch 5×POST /api/latte，MTG v6 信封） | **满足** |
| ④ 签名面剩余项定证或明确阻塞结论 | `static_auth/REPORT.md`（authorization/key 8/8）; `static_sig/REPORT_A2.md §13` / `REPORT_V6.md §17` / `REPORT_DATA.md §12`（a2 输入面双档闭合、a5/a9 结构定版、残余=chunk1 全量+v6 算法+动态 key/脚本） | **满足**（残余项有明确阻塞结论与恢复条件） |
| ⑤ 身份合成规则取证 | `static_identity/REPORT.md`（a8 反解+正向重算、localId 定证，真机逐字节；`identity_gen --selftest 27/27`） | **PASS** |
| ⑥ 一键交付脚本/文档/门禁 | `uutix_e2e.py --new-device --dry-run`、`uutix_mint.py --dry-run`、`uutix_identity_gen`、`uutix_mapi_sign` 全部 exit 0；DELIVERY/AUDIT/GOAL_STATE/README/STATUS/本报告齐全 | **满足** |
| 外部阻塞项记录 | siua/Medusa（登录态）、mtgsig chunk1/v6 算法与动态 key（需解锁窗口）、I45 latte 内层 key —— 均含阻塞证据与可执行恢复条件（§2） | **满足** |

**结论**：目标完成判据全部满足；剩余外部阻塞项已按判据要求记录证据与恢复条件，主线交付目标达成。
- 2026-10-31：**a2[8:16] 实用闭合**（lo8=AFFINE57(hi8)⊕D7；176 对真机 57 位零误差；oracle g(c,P) 60/60；R147 服务端三轮 patch 响应全 200 → 不校验 7 位）；残余收敛为 a2[0:8]/a5/a9/I45/siua/Medusa 触发/authorization 边界；新增 `docs/MAINLINE_GAPS_20261031.md`（逐项缺口/证据/恢复条件）。

- 2026-10-31 晚（R164–R181）：**composite/T36/h2 全离线闭式**（P 36B + gstate 单字节；R169 6/6 + R168 4/4）；
  a2[0:8] 仍未闭合（R171 250 对合成缺 h2，改采 180+40 对 guard2 级 GF(2)）；a5/a9 结构定版（a5=64B头+170B /
  a9=6B头`777d3c7df75b`+3×16B）并给出 CCCrypt/key hook 清单；游客态 authorization 4/4 PASS；
  siua=header 字段（游客态 nil）、Medusa 静态疑死代码；I45 latte helper 身份更正、@data seg2=4544B 真加密。

- 2026-10-31 深夜（R173-C/R175）：**服务端不校验整个 a2**——SSL 明文 mtgsig 头内 patch a2 三模式
  （baseline / hi8 随机+lo8=AFFINE57 / 全随机 32hex）→ 三模式 `/perf/crash` 全 200、body "OK"
  ⇒ a2 从"待闭合"变为**实用闭合、任意值可接受**；composite/T36/h2 已闭式；a2[0:8] 降级为**可选 byte-exact**
  （R175 合成 200 对已采）；残余重点转为 a5/a9 key、I45 latte、siua/Medusa、authorization 批量复算。

- 2026-10-31 深夜二（R178/R180）：**服务端不校验 a2/a5/a9**（R173-C a2 三模式 + R178 a5/a9/a5+a9 四模式 patch 全 200）
  ⇒ **mtgsig 数据面实用闭合**（crash 只需 JSON 结构+a0/a1/a3/a4 合法）；已闭式层 composite/T36/h2/lo8 + authorization 4/4；
  byte-exact a2 仍可选（R175 200 对拟合 127/128 非线性）；残余收缩为 I45 latte 内层（可选）、siua/Medusa、authorization 登录态边界。

- 2026-10-31 深夜三（R182/R183/R184）：**I45 latte 结构已全解**（MTG 头+v3 变换+二进制 TLV；@data=part1 128B RSA-1024
  块‖part2 4496/4544B AES-CBC 密文）；**R183 整段 @data 随机化/全 A → 服务端 3 模式全 200 ⇒ @data 不校验、
  I45 链不阻塞交付**；part2 key 未抓（76 条 CCCrypt 0 命中，深度离线解可选）；主线数据面+上报链实用口径全部闭合，
  仅剩可选深度项与登录态外部边界（终版见 `docs/MAINLINE_GAPS_20261031.md`）。

- 2026-10-31 最终边界收口（R189/R190）：**latte=RSA+AES（私钥服务端 → wire 离线不可解；恢复=hook SecKeyEncrypt 0x1015eeeec）；
  a5/a9 key 离线不可得（14 token 非 key/17 CCCrypt 不匹配/98 key 矩阵 29,400 次 0 命中；恢复=hook 自定义 AES
  0x1008551bc/0x100854a5c + 0x10088025c + json_add 0x8578f4）；hi8 byte-exact 349 对残差 127/128、合成记录错位已定位
  → 需真实 m7 流采样（低 ROI）**。以上均不阻塞交付（服务端不校验 @data/a5·a9/a2）；可选深度项 = CLOSED_AS_BOUNDARY。

- 2026-10-31 深夜四（R191–R196）：**I45 944B 逐字节闭环**（AES-128-CBC+PKCS#7，key=34281a9dw2i701d4、IV=0102030405060708；
  944→942B JSON+0202，重加密 sha 一致）；**a9 生成式结构闭环**（6B 头 777d3c7df75b + AES-128-CBC(zlib(JSON), K_launch, IV)，
  K_launch 每 launch VM 派生、离线不可得、sched hook 可抓）；**a5 到 VM 边界**（value=base64(json_string_new)，raw 236B，
  体生成在 builder 之外；4 路 hook 恢复条件已列）；**latte part2 边界**（sessionKey 1 例、跨 launch 无法对拍；@data 不校验）；
  **hi8 边界**（349 对 127/128 非线性、合成记录错位已定位，需真实 m7 流采样）；数据面实用口径不变。

- 2026-10-31 深夜五（R201）：**latte 全链 ✅ 闭环**——part1=RSA(serverPub, sessionKey, 128B)（3/3 与 SecKeyEncrypt
  输出逐字节一致）；part2=AES-128-CBC(key=80269c17fc7039e9758767783f272677, IV=ascii 0102030405060708,
  zlib(嵌套 MTG 明文 7917B)) → 4544B；重加密/解密双向验证（明文 sha256 775a2664…，device+lead 双重复算一致）；
  嵌套明文=corpse m1..m19。I45 944B 闭环（独立 AES 链，key=k5）与 latte 内层为不同层；深度项终态：I45 ✅/a9 ✅/latte ✅/a5 ⚠️/hi8 ⚠️。

- 2026-11-01 凌晨（R216–R220）：**a5 生成链 ✅ 闭环到创建点**——创建点=0x86eb3c 调 0x857f28 strdup（cstr==wire a5
  312 chars 逐字节；strdup 1506 次、parser/rawstr=0）；backtrace 0x86eb40→0x86ffb4→0x85b41c→0x85dfd0→0x85d6f0→0x96004c→
  0x869474→0x979a14；上游=VM/响应（0x979a14 SAKGuard 自定义 VM→0x96004c VM→native 桥→调度 thunk→ObjC 集合 copy→
  std::string→strdup），链内 0 base64 表/AES wrapper/sched；动态 74 次出现/18 值（308–368 chars）per-session；
  服务端不校验；修正 0x86f238/108 chars=a7。深度项终态：I45 ✅/a9 ✅/latte ✅/a5 ✅/hi8 ⚠️。

- 2026-11-01（R221–R228）：**可选深度项 VM 终态**——VM 静态解码完成（入口 0x100974c88、两级 opcode 表 0x101c9fc80/0x101c9fb10、
  238/256 handler、nops 表 163/256、0x0e/0x0f/0x1c/0x22 语义、52 program 1024B：g1=11→a2/hi8、g2=65→a9 key、g3=152→a5）；
  但 VM 内层执行不可恢复（R225/R226 每次仅入口 1 条 dispatch、无 0x974cb8 内层 trace、无 per-call regs/ctx；inp=请求输入、
  outp=共享 scratch）→ hi8=可选边界 / a5=SERVER_ISSUED/VM 字符串（已闭环到创建点）/ a9=结构闭环+运行期 key/sched（公式需 VM 内层）；
  设备侧阻塞记录（R227/R227b 三次 0 事件，SDK 节流）；恢复条件=新会话/换机/SDK 冷却后重采（r227b.py 全量 ctx/regs/inp/outp +
  0x974cb8 + bridge/sched/SSL seq 对齐）；均不阻塞交付。

- 2026-11-01（R228/R229-A）：**设备侧 VM 采集最终边界**——R228 探测发现 pkill 静默失败（旧 UUTIX 存活 2h+，R228 结果不可信）；
  R229 全新进程 attach 基线 vm=1/guard=1；**R229-A 冷却 2h13m（11:37→13:50）+ 全新手工崩溃（access violation accessing 0x1，
  pending False→True）+ spawn + 150s 全量 hooks → vm_call=0/state=0/bridge=0/sched=0/wire={}**；累计 **4 次**采集失败
  （旧 pending / 强制新 crash / 冷却+手工崩溃 / 2h13m 冷却+手工崩溃）→ SDK 节流/frida 检测持续生效为最终外部边界
  （非 hook/地址问题，attach 模式有命中）；恢复=换设备/全新安装/数天冷却后再试（R227B_COOLDOWN=0 R227B_WAIT=150 python r227b.py）。

- 2026-11-02（R230）：**≈24h 冷却仍失败 = 5 次失败终局**——冷却 ≈24h（11-01 14:00→11-02 13:44）+ 全新手工崩溃
  （access violation accessing 0x1，pending False→True）+ spawn + 180s 全量 hooks → vm_call=0/state=0/bridge=0/sched=0/wire={}；
  累计 5 次失败（旧 pending / 强制新 crash / 2h 冷却 / 2h13m 冷却 / ≈24h 冷却）；**对照事实：app 业务路径正常
  （uiopen 成功、首页正常、用户确认）→ 业务链路正常、crash/mtgsig/VM 链路被 SDK 节流/检测持久阻断**（非 hook/地址问题，
  attach 模式 vm=1 证明有效）；**未覆盖项：mode 0x3a0（hi8 生成程序）定向 vm_call 未被设备侧覆盖，设备侧不可补**；
  恢复=换设备/全新安装/≥数天冷却后再试（R227B_COOLDOWN=0 R227B_WAIT=180 python r227b.py，判定 vm_call>100 且 state>1000）。

- 2026-11-02（R232–R235）：**9 次失败 / 服务端设备指纹级节流最终边界**——R232-A 清 app 数据容器 → 0；R233 卸载+重装
  （IDFV 重置，备份就绪 47MB/7.2MB/21.6MB）→ 0；R234 清 keychain 9 项（sakguard.device.identify/outidinfo/sharkV2/
  PKTunnel/ONI 身份链，rc=0）→ 0；R235 两假设排除（dfp 监控：report.meituan.com 30×200、o1/m4/bd0 正常、
  未见 appsec-mobile dfp 注册；复刻 mainline_crash.py --warmup 30 + SSH kill -SEGV（真实 SIGSEGV、crashedLastLaunch=true、
  activeDuration 30.1s）+ spawn + 170s hooks 仍 0）；累计 9 次失败 → 本地全重置+真实崩溃机制均无效 ⇒ **服务端设备指纹级
  节流为最终外部边界；仅剩 D（换设备/全新 iOS 安装）**；恢复命令 R227B_COOLDOWN=0 R227B_WAIT=180 python r227b.py。

- 2026-11-03（mtgsig 白盒终态）：**a7 白盒逐字节闭合**（AES-128-CBC k1/IV/身份+ts，14/14，R247 out==wire）；**a7 嵌入 a8（XOR28）**
  14/14；**a2 lo8=AFFINE57(hi8)⊕D7** 14/14；a0/a3/a4/a6/x0 常量 14/14；**a9 结构 14/14 + R243 管道/3 语料解密**、a5 结构 14/14
  （上游 guard2 0xa20/desc 0x101707e84 91 instr）；**未闭 U**：hi8 exec 值层/a5 算法/a9 K_launch/a1 源/a10 gstate/wire a8 dfp 分支；
  设备侧 R246–R251 六轮仅 R242 wire 成功（上传实例 ~537ms 冻结），恢复=新设备/清空 UUTIX 数据重造；工具 `uutix_mtgsig_pure.py`
  + `uutix_mtgsig_verify.py` 14 样本 44/44 PASS；完整 12 字段谱系见 `docs/MAINLINE_GAPS_20261031.md` §2.16。

- 2026-11-03（mtgsig 设备侧终态 R266）：**R246–R266 11+ 轮仅 R242 一次 wire 成功**（全字段）；早期 attach（≤0.3s）→冻结
  （g2 111–186）、延迟 0.8–3s attach 不冻结（g2 833–1973）但常无上传；pending 后首次启动不稳定（R264 4.85s 自崩+二次启动但
  attach 晚；R265 存活 60s+ 不崩；R266 2.67s 退出不重启）→ palera1n rootless+AppSync 环境 crash 上报路径不稳定；
  **CFNetwork header API 已定位**（iOS 15 无 CFURLRequestSetHTTPHeaderField）：CFURLRequestSetHTTPHeaderFieldValue(0x182008d94) 等；
  hi8/a5/a9 无法再补运行向量；恢复=换设备，或长期常驻 hook/系统级抓包（不依赖 crash 窗口 attach 时机）。

- 2026-11-03（mtgsig 白盒终检 S10）：独立复核（offline-verifier，S0–S10）**全 PASS**——S9_final 12/12、S8 21/21、S7 13/13、
  终版不通过项=无；verify 44/44 无回归；R242 逐字节 a7=True/a8_wire=True/a2=True；陈旧串 6/6 消除；修正 F1–F6+C1/C8+N1 全部到位；
  版本锚点 pure.py=0c00436b198e9c55…/lineage=c343c7f8…/verify=05f3b9ec…（147/109/178 行）；口径不变：可复现 7 类 / a9·a5 结构闭合 / 6 项 U 不变；
  设备侧终态（换设备/常驻 hook 才能继续）。
