# 懂车帝 iOS — Medusa / Helios 进展

日期: 2026-07-16  
目标: 纯算 `x-medusa` / `x-helios`（不依赖设备 oracle）

## 0. 现状（①真公式 / ②结构合法随机已 e2e）

| 项 | 类 | 状态 |
|---|---|---|
| Medusa **hdr20** | ① | ✅ `(LE(kh)×5)⊕KS20` · 73/73 |
| Medusa **body 布局 / 长度** | ① | ✅ `var2\|\|0102\|\|payload`；`len=pkcs7(report)+21` |
| Medusa **f14** | ① | ✅ `SM3(query)[0:6]` |
| Medusa **T21 帧** | ① 结构 | ✅ `body11‖ff‖tag3‖ff‖tag3‖tail2`；tag3 每签变 |
| Medusa **key20 / report 字段** | ② 一次采集 | ✅ 跨请求稳 key20；report protobuf 已解析 |
| Medusa **CT / var2 / tag3** | ② 随机合法 e2e | ✅ §0.22；slot≠CT；var2@`ea556e0`；**CT 首见于 `ea55844` data***（§0.37）；wrap→ME 间无 CT copy/setbin |
| Helios **布局** | ① | ✅ `seed4\|\|digest32` |
| Helios **digest32** | ① | ✅ AES-128-OFB(hex32_ascii, PKCS7(kh-did-aid)) |
| Helios **seed4** | ② 随机合法 e2e | ✅ §0.19；设备公式 **LE32(eaea758 时基)**（§0.34）；离线 `urandom(4)`；仍非① |
| Helios **hex32** | ② 随机合法 e2e | ✅ §0.19；clone@pc492（§0.35）；prefill=`eaea450→eaea304`（§0.36）；离线 `urandom(16).hex()`；仍非① |
| 首页 e2e（缺省/自造长令牌） | — | ✅ `e2e_full_offline_success` / `e2e_full_with_medusa_success` / `medusa_pure_complete` |

**诚实结论**：首页签发已通。Helios dig 与 Medusa 帧/hdr 是 **①**；seed4/hex32 与 Medusa CT/var2/tag3 是 **② e2e**，勿写成「VM 真公式已还原」。§0.34：**`seed4=LE32(eaea758())`**（时基熵）→ 离线 `urandom(4)`。§0.35–§0.36：hex32 **clone 叶 + prefill builder 已钉**（`eaea450→eaea304` pre-clone；libc RNG 不对拍）→ 离线 `urandom(16).hex()`。§0.37：CT **首见**于 `ea55844` 完整 ME；`eaaad50` wrap body≠CT；写出叶仍开。Frida **仅** `systemagentd:27045`。

### 0.0b ME 组装① / CT② / fn 植表（iter76–77 交付）

| 层 | 类 | 说明 |
|---|---|---|
| ME 组装 | ① 帧 | `hdr20\|\|var2\|\|0102\|\|CT\|\|T21`；`sign_with_medusa` / `x_medusa_from_bands` |
| CT | ② | 随机合法；**不是①** |
| fn@meCS+0 | 植表（非 STR①） | DCQ `@0x118e01038`=`eaca6b4`；`medusa_mecs_plant_fn()`；iter77–78：`BC_INDIRECT_NO_TEXT_ADRP`；iter78 BC 有 `LDR64+0x38` 形但 pagebase 未证 → **ACCEPT OPEN** |

路B 日志：`artifacts/medusa_vm_loop_log.md`；静态/交付：`medusa_cipher_iter78_*.json`。禁再钩 nest BR；CT 勿升①。

## 0.11 本轮：report→outer 间 CT 写出点（2026-07-16 ~15:36）

| 动作 | 结果 | 产物 |
|---|---|---|
| 轻钩 report→outer（无 libc / 无 deepScan） | ✅ 稳定；**勿深读 report.self.slot8**（会 destroy script） | `sign_outer_ct_write_20260716_153613.json` |
| 时序 | ✅ `outer_enter`→`report_setbin`(636@`ea546c4`)→**`post_report_setbin`(916@`eaca7bc`)**→`outer_bc_after` | 同上 |
| post_report setbin | ✅ n=916 head≡**X-Medusa b64 前缀**（`6olYasLC…`）；BT `ea5585c→ea4b96c` | 同上 |
| orig_x0.slot8 @ bc_after | ✅ head128 已采；**无 payload head16 命中** | 同上 |
| outbuf sp+0x58 | ❌ `payload_in_outbuf=false` | 同上 |
| `x_medusa_pure` | ❌ 仍 `NotImplementedError` | — |
| `e2e_full_offline_success.json` | ❌ **拒写** | — |

**CT 写出点（定稿）**：可见 setbin 叶 = **assembled b64 MEDUSA**（`eaca7bc`），不是 raw CT。流密在 report 明文 setbin 之后、b64 之前，于 outer BC 对象图内；下一刀追 **orig_x0.slot8 子图**（例 `0x281d5d500`）或 VM native STR。禁 libc memmove / `eaf1f5c` intercept。

## 0.10 本轮：Helios compress blr → AES-OFB digest32（2026-07-16 ~15:30）

| 动作 | 结果 | 产物 |
|---|---|---|
| 解析 `eacbb90`/`eacbe6c` blr | ✅ opaque GOT+`0xffffffffff6bf968` → **`eacc000`** / **`eacc0d4`** | `sign_helios_compress_*.json` |
| 轻钩 `eacc000`/`eacc0d4`（禁 `eacbe90`） | ✅ type=3；enter 抓 hex32 两半 + PKCS7(pt)；leave `out`≡dig32≡`he[4:]` | 同上 + `sign_helios_compress_blr.js` |
| 静态线索 | ✅ AES Sbox/Rcon KS@`eaa2b44`；块@`eaa2f84`；OFB 流 XOR | compress artifact `static.algo_hint` |
| `helios_digest32` 纯算 | ✅ **AES-128-OFB**；key/iv=hex32 ascii 各 16B（**非** unhex）；pt=`PKCS7("{kh}-{did}-{aid}")` | `sign_ios.py` |
| 离线对拍 | ✅ **2/2**（compress_151709 + dig_inputs_141601） | `verify_helios_digest32.py` / `.json` |
| `helios_seed4` / 完整 `x_helios_pure`（无 seed） | ❌ seed4 仍 `NotImplementedError` | — |
| `e2e_full_offline_success.json` | ❌ **拒写**（缺 seed4） | — |

**公式（① 纯算）**：

```
hex32 = ascii16_a || ascii16_b          # 各 16 字符 hex-ascii，例 f8e7…||5d0e…
key   = hex32[0:16]                     # 16B ASCII，不是 bytes.fromhex
iv    = hex32[16:32]
pt    = PKCS7("{khronos}-{deviceId}-{aid}", 16)   # 24→32 垫 0x08（eacbc30）
digest32 = AES-128-OFB(key, iv, pt)
he = seed4 || digest32                  # seed4 未钉
```

**调用链**：`ea56a54` → `eacb6d8` CFF → `eacbb90 blr eacc000`(type3 KS+IV) → PKCS7 垫 → `eacbe6c blr eacc0d4`(OFB) → setbin@`eaaa7c4`（LR≈`eacbe90`，禁钩该点）。

**下一步**：钉 seed4 来源；Medusa 追 outer 内 report 后 CT 写出点（任务 B）。勿再空转标准哈希→Helios。

## 0.9 本轮：外层 BC `0x11167c880` + Helios CFF 骨架（2026-07-16 ~14:55）

| 动作 | 结果 | 产物 |
|---|---|---|
| Capstone `ea5a248` | ✅ 帧完整：`[x8,x0,x1,x2,x3,w4,x5,helper@ea60e38,out_end,0]`；outbuf=`sp+0x58` 长 **0x1598**；BC/x2/x3=`0x11167c880`/`0x11465bfe0`/`0x11465c320` | `sign_outer_outer_disasm.json` |
| 轻钩 `ea5a248`/`ea5a2bc`（gFH） | ✅ **hit**；序：`outer_enter`→dig/key/report→`outer_bc_after`；**w4=377** | `sign_outer_bc_ctx_*.json` |
| outbuf vs payload | ❌ outbuf nonzero≈3023 但是 **指针/VM 栈**；**无** medusa payload | 同上 |
| 解释器喂外层 BC+帧 | ✅ 1076 steps；`match16=false`；`role=outer_orchestrator` | `sign_vm_interpreter_cipher_run.json` |
| Helios 跳板 | ✅ `eace7ac→ea706f8`：`x30+=x0; ret`（`w0=0x14` 跳过垃圾）；真入口 **`eacb798`** | `sign_helios_cff_deep.json` / `sign_helios_cff_blocks.json` |
| CFF 分发 | ✅ 表 `@0x114671400`；主分发 `eacb850`（`w8` 状态）；≥32 块 | `sign_helios_cff_blocks.json` |
| 轻钩 `eacbc30` strb | ⚠️ 8×写 **常数 8** @ idx24..31（PKCS7 24→32）；**非** dig 内容叶；BT 含 `ea56a74→ea4bda0→ea5a2bc` | `sign_helios_strb_*.json` |
| dig 内容路径 | ✅ 已由 §0.10 解开（`eacc000`/`eacc0d4`） | `sign_helios_compress_*.json` |
| `helios_digest32` | ✅ §0.10 AES-OFB | `sign_ios.py` |
| `x_medusa_pure` / `helios_seed4` | ❌ 仍缺 | — |
| `e2e_full_offline_success.json` | ❌ **拒写** | — |

**外层帧（`ea5a248` → VM `x1=sp+8`）**：

| off | 内容 |
|---|---|
| `+0x00` | x8 |
| `+0x08` | x0（大对象图，非单纯 report） |
| `+0x10`..`+0x20` | x1, x2, x3 |
| `+0x28` | w4（观测 **377**） |
| `+0x30` | x5 |
| `+0x38` | helper `0xea60e38` |
| `+0x40` | outbuf_end（=`sp+0x58+0x1598`） |
| `+0x48` | 0 |

**gFH VM 角色（§0.9 定稿）**：

| bl site / LR | BC | 角色 |
|---|---|---|
| `ea5a2b8` / `ea5a2bc` | `0x11167c880` | **外层调度**（整段 gFH 期间栈上常驻） |
| `ea4b968` / `ea4b96c` | `0x111662060` | vt-init / report 组装（非流密） |
| `ea4bd9c` / `ea4bda0` | `0x11167b500` | dig 前 |
| `ea4b8d8` / `ea4b8dc` | `0x11165f380` | 运行时冷（§0.8） |
| `ea5afbc` | `0x111682490` | 非 gFH |

**下一步（已被 §0.10 接替 Helios 侧）**：流密在 outer 内、report setbin **之后**写 CT；Helios seed4。

## 0.8 本轮：喂 BC `0x11165f380` + 运行时证伪 + Helios CFF 扫（2026-07-16 ~14:30）

| 动作 | 结果 | 产物 |
|---|---|---|
| 轻钩 `ea4b880`/`ea4b8dc`（gFH 过滤） | ❌ **0-hit**；同次 gFH 仅 `report`/`dig`/`key20`/`dig_tramp` | `sign_gfh_bc_ctx_*.json` |
| 复核历史 setbin BT | ✅ 仅 `ea4b96c` / `ea4bda0` / `ea5a2bc`（**无 `ea4b8dc`**） | `medusa_setbin_all_*` / `sign_vm_io_*` |
| Capstone `ea4b880` 帧 | ✅ `[orig_x0, cont@ea4e780, outbuf_end, 0]`；carve **2528**；x2/x3=`0x1146590d0/160` | — |
| 解释器改喂 `0x11165f380` | ✅ 帧对齐；补 op27 `EOR/LSL/SET_LT/SET_LO`；STRB SIMD 部分修正 | `sign_vm_interpreter_cipher_run.json` |
| report→payload 对拍 | ❌ match16=false（STRB 仍有野指针；且该 BC 运行时未上签名路径） | 同上 |
| Helios `eacb6d8` 静态 | ⚠️ 区间内 **0×直 `bl`**，纯 `br/blr` CFF；禁钩 `eacbe90` | `sign_helios_cff_scan.json` |
| `x_medusa_pure` / `helios_digest32` | ❌ 仍 `NotImplementedError` | — |
| `e2e_full_offline_success.json` | ❌ **拒写** | — |

**gFH 运行时 VM（setbin BT，纠正后）**：

| bl site / LR | BC | 角色 |
|---|---|---|
| `ea4b968` / `ea4b96c` | `0x111662060` | vt-init（已证伪为流密） |
| `ea4bd9c` / `ea4bda0` | `0x11167b500` | dig 前 |
| `ea5a2b8` / `ea5a2bc` | `0x11167c880` | 外层 |
| `ea4b8d8` / `ea4b8dc` | `0x11165f380` | **静态曾标 sign_path；运行时 0-hit** |
| `ea5afbc` | `0x111682490` | **非 gFH** |

**下一步**：流密改追 **外层 BC `0x11167c880`** / vt 后 `blr` 续体（勿再假定 `0x11165f380`）；Helios 继续啃 `eacb6d8` CFF 状态机（入参已齐，勿空转标准哈希）。

## 0.7 本轮：密文 BC 命中证明 + Helios dig 入参（2026-07-16 ~14:16）

| 动作 | 结果 | 产物 |
|---|---|---|
| 静态映射 40×`bl eabf0a0` | ✅ `0x111682490` **仅** `ea5afbc`；gFH 相关 LR→`0x11165f380`/`0x111662060`/`0x11167b500`/`0x11167c880` | `sign_vm_callsites_map.json` |
| 轻钩 `ea5af50`（arming 窗） | ⚠️ 有 hit，但 BT=`ea5870c…` **无 `ea7c914`** → 旁路 SDK，非 gFH | `sign_helios_dig_tramp_*.json` |
| 轻钩 `ea56a54` dig tramp | ✅ `blr`→**`eacb6d8`**（非直接 eacbe90）；setbin 仍在其内 @`eacbe90` | 同上 + `sign_helios_dig_inputs_*.json` |
| dig 入参（gFH 过滤） | ✅ 见下表；dig≡`he[4:]`；SM3/SHA/HMAC 拼接 0 命中 | `sign_helios_dig_inputs_20260716_141601.json` |
| 解释器 / e2e | ❌ 仍 match16=false；**拒写** `e2e_full_offline_success.json` | — |

**Helios dig 入参（`x0` 描述符链，setbin 前）**：

| # | len | 内容 | 备注 |
|---|---|---|---|
| 0 | 24 | ``{khronos}-{deviceId}-{aid}`` | ascii，例 `1784182563-1295362364-36` |
| 1 | 32 | 32 字符 hex ascii | 每请求变（候选与 hex8 链相关） |
| 2 | 4 | **seed4 原样** | ≡ `he[0:4]`；先于 dig 生成再喂入 |
| 3 | 16 | 32-hex 的前半 | 与 #1 重叠 |

调用：`ea56a54` 解包 → `blr` **`0xeacb6d8`** →（内部）`eacbe90` setbin dig32。  
**勿钩** `eacbe90`；**可钩** `ea56a54`。

**gFH 签名路径 VM（按 LR；§0.8 已用运行时纠正）**：

| bl site | BC | 角色 |
|---|---|---|
| `ea4b968` | `0x111662060` | vtable-init（已证伪为流密） |
| `ea4bd9c` | `0x11167b500` | dig 前（BT 含 `ea4bda0`） |
| `ea5a2b8` | `0x11167c880` | 外层（几乎所有 setbin BT） |
| `ea4b8d8` | `0x11165f380` | ~~候选~~ → **运行时 0-hit**（§0.8） |
| `ea5afbc` | `0x111682490` | **非 gFH**；旁路/SDK 容器 |

**下一步（已由 §0.8 接替）**：外层 BC `0x11167c880`；Helios 啃 `eacb6d8` CFF。

## 0.6 本轮 orig_x0 旁路 + Helios sp+0x88 溯源（2026-07-16 ~14:00）

| 动作 | 结果 | 产物 |
|---|---|---|
| 轻钩 `ea5afbc`/`ea5af50` | ❌ 签名路径 0-hit；深扫/旁路扫描易死锁 | — |
| setbin 旁路采 self | ✅ report self.slot0 → 文件内 vtable **`0x114664a40`**（`__DATA_CONST`） | `sign_orig_x0_helios_*.json` |
| dig@setbin 探 sp+0x88 | ✅ setbin 自身 SP 的 `#0x88` **≠** dig_buf（槽在父 CFF 帧） | 同上 |
| Helios helper `ea6c5b8` | ✅ dig setbin **之后** @`eacbf38` 重建对象 | 同上 |
| Capstone sp+0x88 stores | ✅ `eacc320/364/384/4bc/524` 写小立即数（opaque CFF state） | `helios_sp88_write_locus.json` |
| 解释器喂 DATA_CONST vt | ✅ 可跑；仍 **match16=false**（对象≠cipher orig_x0） | `sign_vm_interpreter_cipher_run.json` |
| `x_medusa_pure` / `helios_digest32` | ❌ 仍 `NotImplementedError` | — |
| `e2e_full_offline_success.json` | ❌ 拒写 | — |

**下一步**：在 `ea4b908` 体内经 `blr`/间接调用钉真正流密叶（或另找 `0x111682490` 加载点的运行时命中）；Helios 追 dig_buf **分配/填充**（setbin 之前，勿钩 `eacbe90`）。

## 0.5 本轮 VM 帧钉死 + Helios 写入位点（2026-07-16 ~13:40）

| 动作 | 结果 | 产物 |
|---|---|---|
| Capstone `ea5af50` | ✅ 帧构造完整可读；`bl eabf0a0` @`ea5afbc` | `sign_cipher_ea5af50_disasm.json` |
| VM 帧布局 | ✅ 见下表；BC@pc1424 `LDRSW[R4+24]=w2` 等与静态一致 | `sign_cipher_frame_run.json` |
| `w2` | ✅ 观测 **369**（`0x171`），**≠** report_len | `sign_cipher_helios_key_findings.json` |
| `ea5af50` Interceptor | ⚠️ 深扫→getFeatureHash 死锁；轻钩常 0 hit（偶发，见 131451） | `sign_cipher_ctx_layout_*` |
| 解释器改帧 | ✅ `R4=frame R29=outbuf_end`；仍 **match16=false**（假 vtable） | `sign_vm_interpreter_cipher_run.json` |
| Helios dig 位点 | ✅ `eacbed0: ldr x0,[sp,#0x88]; bl 11241c24` = **delete[]**；dig 已在 sp+0x88 | Capstone + key_findings |
| `e2e_full_offline_success.json` | ❌ 拒写（cipher/digest 未字节对拍） | — |

**VM 帧（`ea5af50` → VM `x1 = sp+8`）**：

| off | 内容 |
|---|---|
| `+0x00` | x8 junk |
| `+0x08` | orig `x0` |
| `+0x10` | orig `x1` |
| `+0x18` | `w2`（u32，观测 369） |
| `+0x20` | orig `x3` |
| `+0x28` | helper `0xea60e38` |
| `+0x30` | `outbuf_end`（=`entry_sp-0x30`，缓冲长 `0x2008`） |
| `+0x38` | 0 |

**eabf0a0 寄存器文件**（`@ outbuf_end-0x118`）：`R[0]=0`，`R[4]=frame`，`R[5]=x2`，`R[6]=x3`，`R[7]=helper`；`R[29]` 初值=`outbuf_end`。

**orig_x0 对象（BC 用法）**：`[0]`→vtable-ish，`[8]`→data；vtable VA 落在 `__DATA` BSS（静态文件无）。

**下一步**：采真实 orig_x0 对象字节（轻钩/不深扫，或 setbin 时序旁路）→ 喂解释器对拍；Helios 对 `[sp,#0x88]` 缓冲溯源写入（unicorn/CFF），勿再钩 `11241c24`。

> §0.6 已部分完成：setbin-self vtable 已喂；签名路径确认跳过 ea5af50；Helios sp+0x88 stores 已定性为 opaque state。

## 0.1 本轮设备采集（2026-07-16 ~12:25）

| 动作 | 结果 | 产物 |
|---|---|---|
| 修复 usbmux | AMD Running + PnP 重置 → UDID 在线 | — |
| `sign_medusa_setbin_all.py` | ✅ 17/16 events；Helios dig/report/key20 | `medusa_setbin_all_20260716_121741.json` |
| setbin+b64 三组 | ✅ PKCS7+21 3/3；dig≡he[4:] 3/3 | `medusa_b64_setbin_*.json` / `medusa_helios_layout_verify.json` |
| 延迟轻量 tramp `eaca6b4` | ✅ 入参已是完整 Helios36 / Medusa raw；leave 不变 | `medusa_tramp_io_*.json` |
| 钩 `eacbe90` | ❌ CFF 入口 → getFeatureHash 死锁 | 勿再 attach |
| `sign_medusa_sm3.py` | 签名 OK；SM3 符号钩 API 已修（待重跑） | `medusa_sm3_*.json`（n_ev=0） |

**勿再证伪**：AES/SM4/RC4@key20；标准 SM3/SHA(report)→Helios。

## 0.2 本轮 memcpy 猎叶（2026-07-16 ~12:36）

| 动作 | 结果 | 产物 |
|---|---|---|
| `sign_medusa_memcpy_cipher.py` | ✅ 三组；case b/c 有 `report_setbin` + cipher_gap | `medusa_memcpy_cipher_20260716_123634.json` |
| 时序分析 | Helios 先于 Medusa；report setbin 后立刻完整 ME（无 CT 中间 setbin） | `medusa_report_to_payload_timeline.json` |
| PKCS7 长 memcpy | cipher_gap 见 n=pkcs7，LR=`eaa70c0` BT含`ea54a08`→`ea4b96c`；**≠** pad(report) **≠** 最终 CT | `medusa_pkcs7_memcpy_compare.json` |
| needle hunt | **payload/CT/H21 从未出现在 libc memcpy**；dig/he 仅走 setbin/b64 | `medusa_memcpy_needle_hunt.json` |
| Capstone | 大帧 `ea4b910` → `bl eabf0a0`（sign-VM 解释器）；`eaca6b4` 仍是 b64 包装 | `helios_helpers_disasm.*` / `medusa_pkcs7_leaf_disasm.json` |
| 纯算对拍 | hdr/layout/len/dig/assemble/wire **3/3**；cipher/digest NotImplemented | `medusa_helios_pure_verify.json` |

**禁用（续）**：Stalker.transform；Interceptor `0xeacbe90`；热路径 `0xea6c5b8`；中段伪入口 `0xea54690`。

## 0.3 本轮 sign-VM 语义化（2026-07-16 ~13:00）

| 动作 | 结果 | 产物 |
|---|---|---|
| 跳转表解码 | bias=`f(adr)^K`；64 opcode → 48 unique handler；`opcode=*(pc)&0x3f` | `sign_vm_eabf0a0_opcodes.*` |
| Frida 钩 `eabf0a0`/`ea4b908` | ❌ 软死锁（即使用 LR 过滤） | 禁用 |
| setbin-only 三组 | ✅ dig≡he[4:]；hex8×2；report/ME | `sign_vm_io_20260716_125819.json` |
| 字节码 `0x111662060` | 仅 LDR/STR/MOV/RET 拷贝函数指针表，**不碰 ctx** → vtable init | `sign_vm_medusa_bytecode.*` |
| 解释器骨架 | R[4]=x1,R[5]=x2,R[6]=x3,R[7]=helper,R[29]=align_sp；ADD/LDR64/STR64/MOV 可跑 | `sign_vm_interpreter.py` |
| **真密文字节码** | BT `ea5afc0` → caller **`0xea5afbc`** → BC **`0x111682490`**（17 opcode） | `sign_vm_medusa_cipher_bytecode.*` |
| Helios 离线差分 | SM3/SHA(hex8/report/seed/key20) 仍 0 命中 | — |
| `bl eabf0a0` 全量 | 40 处，各绑不同固定字节码 | — |

**基 opcode 语义（已钉）**：

| op | 含义 |
|---|---|
| `01` | `R[d] = R[s] + sext16(imm)` |
| `00` | `R[d] = *(u64*)(R[b] + sext16(imm))` |
| `12` | `*(u64*)(R[b] + sext16(imm)) = R[s]` |
| `26` | `R[d] = sext32(imm16 << 16)` |
| `3f`/`06` | RET（退出解释器） |

密文程序另用 `0x27/0x1d/0x3c/0x0c/0x30/...` — 下一刀逐 handler 语义化后接入解释器。

## 0.4 本轮 opcode 扩语义 + Helios 旁路证伪（2026-07-16 ~13:20）

| 动作 | 结果 | 产物 |
|---|---|---|
| 密文 BC op 深拆 | ✅ 新增 LDRSW/LDRB/STRB/STR32/ADDW/AND/ORR/MOV_REG/Bcc/JMP | `sign_vm_cipher_opcode_deep.*` |
| op27 副表 `bd8` | ✅ `3a`=ADD_REG · `2e`=ORR_REG · `13`=ADR · `37`=FENCE | `sign_vm_op27_subops.json` |
| 解释器扩跑 | ✅ ~2k steps 无 UNKNOWN；**match16=false**（ctx 猜的） | `sign_vm_interpreter_cipher.py` / `*_cipher_run.json` |
| 容器 fn `ea5af50` | ✅ 入口；`bl`@`ea5afbc`；x2=`0x11465d500` x3=`0x11465d8f0`；w2=369 | `sign_cipher_helios_bypass_*.json` |
| Helios `11241c24` | ✅ LR=`eacbed8` 时 **x0 已是 dig32**；GOT→`__ZdaPv` → **delete[] 清理，非 dig 叶** | `sign_cipher_helios_key_findings.json` |
| Helios SM3/SHA(a\|\|b) | ❌ 仍 0 命中 | — |
| `e2e_full_offline_success.json` | ❌ 拒写（cipher/digest 未字节对拍） | — |

**新增 ISA（密文路径）**：

| op / sub | 含义 |
|---|---|
| `1d` | LDRSW |
| `2a` | LDRB |
| `17` | STRB |
| `3c` | STR32 |
| `30` | ADDW（sext32 + imm） |
| `31` | AND_IMM |
| `38` | MOV_REG |
| `3f` | ORR_IMM（主路径；≠ RET） |
| `0c` / `11` | B.EQ / B.NE |
| `34` | JMP（SIMD 抽 12-bit PC） |
| `27/3a` | ADD_REG |
| `27/2e` | ORR_REG |
| `06` | RET（真退出；`3f` 不是） |

**下一步**：钉 `ea5af50` 的 x0/x1/w2 对象布局（report/out 指针）→ 解释器对拍；Helios 改追 CFF 内 dig **写入点**（勿再当 `11241c24` 是算法）。



## 1. Medusa ①-header（已落地）

```
me[0:20] = (LE_u32(khronos) × 5) XOR MEDUSA_KS20
MEDUSA_KS20 = 05 00 00 00 2d 4b 4f ca 49 75 0d 43 3f b5 ae 2c 22 6d cc 56
```

- 实现：`sign_ios.medusa_hdr20(khronos)`  
- 对拍：`scripts/verify_medusa_hdr20.py` → `artifacts/medusa_hdr20_verify.json`

分类：① 纯算。

## 2. Body 线缆布局（已钉死）

```
me = hdr20(20) || var2(2) || 01 02 || payload
len(body)=len(me)-20 ≡ 9 (mod 16)
len(payload) ≡ 5 (mod 16)
```

| 字段 | 稳定性 | 说明 |
|---|---|---|
| `var2` | 每次变 | 客户端盐/ seed 低 2B（≠ khronos[:2]） |
| `01 02` | **恒定** | flags（129/129）；对应安卓族 `00 01` 的 iOS 变体 |
| `payload` | 全变 | 流密输出；雪崩（两样本稳定字节极少） |

实现：`sign_ios.medusa_body_parse` / `medusa_assemble` / `x_medusa`（组装，不加密）  
对拍：`scripts/verify_medusa_body_layout.py` / `verify_medusa_helios_pure.py`

## 3. Report 明文 protobuf（setbin 已抓）

签名过程中 `setbin` 写入 **明文 report**（len≈609–635），**不是**最终 body 密文。

| field | 内容 | 分类 |
|---|---|---|
| 1 | `KS20[4:20]`（16B 静态） | ① |
| 2 | varint `10` | ① |
| 3 | seed/rand varint | ① 每请求 |
| 4 | aid `"36"` | ①/配置 |
| 5 | `device_id` | ② 一次采集 |
| 6 | `iid` | ② |
| 7 | app ver `"9.1.6"` | ①/配置 |
| 8 | sdk `"v04.09.06-ml-iOS"` | ①/配置 |
| 13 | 20B hash（来源未钉） | ? |
| **14** | **`SM3(query)[0:6]`** | **①** |
| 16 | license/token ascii（25B） | ② 一次采集 |
| 23 | 大嵌套环境（大量 `!notset!`） | ② |
| 24 | JSON `{"kd","fkd","pd","dyn","do","tk"}` | ② |

`MEDUSA_KEY20` 已嵌入 `sign_ios`（② 一次采集，非硬件 attestation）。

证据：`artifacts/medusa_report_protobuf_full.json`、`medusa_setbin_*.json`  
`medusa_sm3_query6(query)` 已落地。

## 4. 生成链路（动态钉死）

```
getFeatureHash @ ea7c7dc / LR ea7c914
  → native_sign @ ea81374
       → dispatcher @ eac1670
            → Helios：
                 hex8@ea56a10/ea56a44
                 → 组 dig 入参（khronos-did-aid || 32hex || seed4 …）
                 → tramp ea56a54 → eacb6d8（CFF）→ setbin@eacbe90
                 → he36=seed4||dig32 → tramp eaca6b4 → b64
            → Medusa：report setbin@ea546c4（BT 含 ea4b96c）
                 → 大帧 ea4b908：VM 0x11165f380 / vt-init 0x111662060 / …
                 → **不经** ea5af50 / 0x111682490（该 BC 仅旁路 SDK）
                 → 组装 me → tramp eaca6b4 → b64 @ eaa67f8
```

setbin `@ eaaa7c4`：写入 key20 / report 明文 / dig32 /（偶发）b64 串。

## 5. pad `0000` / `0801`

与 URL **无**确定性映射。Gorgon：`pad = CE0[1]||CE0[6]` ← builder `w1`。  
生成默认 `0000`；首页 e2e 已接受。

## 6. Helios 36B（布局已钉；digest32 已纯算 · §0.10）

```
he = seed4(4) || digest32(32)
digest32 == AES-128-OFB(key=hex32[:16]_ascii, iv=hex32[16:32]_ascii,
                        PKCS7("{kh}-{did}-{aid}"))
digest32 == setbin(n=32, bt0≈0xeacbe90)   # 运行时 3/3；纯算 2/2
b64(he) == X-Helios
```

生成链（Helios）：

```
… → ascii-hex8 @ ea56a10 / ea56a44（各 16B ASCII）→ hex32
  → 组入参：`{kh}-{did}-{aid}` + hex32 + seed4(+半段)
  → tramp ea56a54 → blr eacb6d8（CFF）
  → eacbb90→eacc000(type3) / eacbe6c→eacc0d4(OFB) → dig32
  → setbin@eaaa7c4（LR≈eacbe90，禁钩）→ 组装 seed4||dig32 → b64
```

- seed4：每请求变；**作为 dig 入参之一**（≡`he[0:4]`）；生成叶未钉  
- digest：**已纯算 AES-OFB**；标准 SM3/SHA/HMAC 拼接已证伪（勿再空转）  
- **`0x11241c24`**：delete[]，不是计算叶  
- `sign_ios.helios_digest32` / `helios_parse` / `helios_assemble` / `x_helios` 已落地  
- `helios_seed4` → `NotImplementedError`；`x_helios_pure` 需调用方自备 seed4  
- 对拍：`verify_helios_digest32.json`、`sign_helios_compress_*.json`、`sign_helios_dig_inputs_*.json`


## 7. 设备 / usbmux（已恢复）

历史 blocker：AMD Stopped → ListDevices 空。本轮已用管理员启服务 + PnP 重置恢复；`sign_medusa_setbin_all` / tramp I/O / memcpy 已跑通。

```powershell
# 若再丢设备：管理员
net start "Apple Mobile Device Service"
.\.venv\Scripts\tidevice.exe list
# 期望 UDID RETIRED_DEVICE_UDID
```

禁止：Stalker.transform；禁止 Interceptor `0xeacbe90`；禁止钩热路径 `0xea6c5b8` / 中段 `0xea54690`。

## 8. 离线证伪

| 假设 | 结果 | 产物 |
|---|---|---|
| RC4 / XOR / SM3-KDF / SM4 / AES@key20 | ❌ | 既有 probe JSON |
| Helios = 标准 digest(report/hex8) | ❌ | `helios_seed_digest_probe.json` |
| PKCS7 memcpy src == pad(report) / 最终 CT | ❌ xor0≈噪声 | `medusa_pkcs7_memcpy_compare.json` |

`isecgm` 含 SM3/SM4；f14 用 SM3；**body 流密 = MSSDK sign-VM `eabf0a0`**，不是库内 SM4。

### 长度公式

```
pkcs7_len(n) = n + (16 - n%16)   # n%16==0 时 +16
len(payload) == pkcs7_len(len(report)) + 21
```

`sign_ios.medusa_pkcs7_len` / `medusa_pkcs7_pad` / `medusa_payload_len` 已落地。

## 9. 残留 blocker（下一步）

| # | 内容 | 动作 | 可否离线 |
|---|---|---|---|
| M1 | body CT 真变换 | **② e2e**；首见`ea55844`（§0.37）；wrap body≠CT；禁 AES@key20 / 禁扩钩 abort | ②✅ / ①❌ |
| M2 | Helios digest/seed/hex | dig **①**；seed4=LE32(时基)（§0.34）；hex32=prefill builder+clone（§0.35–§0.36）；二者 **②** urandom | ①+② |
| M3 | f13 20B | setbin `ea54690` BT 的 32B 每请求变（候选） | 部分 |
| M4 | 首页可发 `x_medusa_pure` | ✅ §0.22（② CT）；勿称 leaf 对拍 | ✅ |

**可用钩**：`eaaa7c4` setbin、`ea56a54` dig tramp、`ea5a248`/`ea5a2bc` outer、`eacbc30`（仅 PKCS7 垫）。  
**禁用**：`eacbe90`；`eabf0a0` / `ea4b908`；Stalker.transform；`ea6c5b8`；`ea54690` 中段；`ea5af50` 深扫；**勿把 `11241c24` 当 dig 算法**；**勿再空转标准哈希→Helios**；**勿再喂 `0x11165f380` 当 gFH 流密**。

```powershell
.\.venv\Scripts\python.exe projects\dongchedi\scripts\verify_helios_digest32.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_helios_compress_capture.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\sign_outer_ct_write_capture.py
.\.venv\Scripts\python.exe projects\dongchedi\scripts\verify_medusa_helios_pure.py
```

## 10. 相关产物

| 文件 | 内容 |
|---|---|
| `artifacts/verify_helios_digest32.json` | AES-OFB dig 2/2 对拍 |
| `artifacts/sign_helios_compress_*.json` | eacc000/eacc0d4 压缩轮运行时 |
| `hooks/sign_helios_compress_blr.js` | 轻钩（禁 eacbe90） |
| `artifacts/sign_outer_ct_write_*.json` | report→post_report b64 setbin + orig_x0.slot8 |
| `artifacts/sign_helios_compress_verify.json` | helios_digest32 离线 2/2 |
| `artifacts/sign_helios_compress_*.json` | eacc000/eacc0d4 压缩轮 |
| `artifacts/sign_helios_cff_blocks.json` | CFF 分发表 + 块 |
| `artifacts/sign_helios_strb_*.json` | eacbc30 PKCS7 垫 8×0x08 |
| `artifacts/sign_vm_callsites_map.json` | 40×`bl eabf0a0`→BC（含 `0x111682490` 唯一加载点） |
| `artifacts/sign_vm_signpath_bc_summary.json` | gFH 相关 BC opcode 频率 |
| `artifacts/sign_helios_dig_inputs_*.json` | dig 入参 + dig≡he[4:] |
| `artifacts/sign_helios_dig_tramp_*.json` | tramp→eacb6d8；ea5af50 旁路 hit |
| `artifacts/sign_gfh_bc_ctx_*.json` | ea4b880 运行时 0-hit 证伪 |
| `artifacts/sign_helios_cff_scan.json` | eacb6d8 区间 0×直 bl |
| `artifacts/medusa_helios_progress_20260716_outer.json` | §0.9 进度摘要 |
| `artifacts/medusa_helios_progress_20260716_bc380.json` | §0.8 进度摘要 |
| `artifacts/sign_vm_medusa_cipher_bytecode.*` | BC @ 0x111682490（旁路路径） |
| `scripts/sign_ios.py` | `x_medusa` / `x_helios` / pkcs7 / NotImplemented 纯算入口 |
| `artifacts/helios_bc_io_pairs.json` | §0.17 seed4@+0x460 + hex32 gen_c‖d I/O 对拍 |
| `artifacts/helios_bc_seed_medusa_ct_*.json` | dig BC outbuf + ea55844 data*≡wire ME |
| `hooks/helios_bc_seed_medusa_ct.js` | 轻钩（禁 eacbe90/eabf0a0） |
| `artifacts/helios_bc_11167b500_run.json` | 解释器 dig BC（halt op27/0x11） |

## 0.12 Helios seed4 离线钉公式（2026-07-16 ~16:12）

| 项 | 结果 | 产物 |
|---|---|---|
| 样本汇总 | 25 条（oracle_pairs / sign_helios_* / sign_seed4_* / helios_*） | `verify_helios_seed4.json` |
| digest32 | **4/4** AES-128-OFB（扩 compress_153425、dig_141508） | 同上 + `verify_helios_digest32.json` |
| seed4 公式 | **未钉**；0/25 命中 kh/md5/crc/hex32 等 | `seed_hypotheses` in json |
| 写入落点 | setbin4 ≡ `he[:4]` @ **bt0≈`0xea56858`/`0xea569dc`**（2/20 钩到） | `sign_seed4_rng_cipher` / `sign_ct_setbin_window` |
| 静态 | **`0xea56854` blr** → `str x0` @ `0xea56858`（w2=4） | `_disasm_seed4_locus.py` |

**差分**：同 URL `empty_a`→`empty_b`（kh+1）seed4 与 digest32 均全变；`empty_altq` 改 query 亦独立变化；**同 kh 两次签可不同 seed**（1784175949：`4a24e364` vs `dabf647d`）。与 Medusa 字节无切片/XOR 关系（`helios_oracle_diff`）。

**半纯算**：`x_helios_pure(khronos_did_aid=, hex32_ascii=, seed4=)` — digest 可算，**seed4 须外部 4B**（不透明 nonce，非 kh 导出）。

**已排除**：见 `verify_helios_seed4.json` → `excluded`。

**下一刀**：见 §0.13（已完成短采）；跟 `0xeaaa840` 内层 callee。

## 0.13 动态 seed4 / hex32 I/O 钉点（2026-07-16 ~16:22）

| 动作 | 结果 | 产物 |
|---|---|---|
| 轻钩 entry@ea56834 族 + setbin4 + dig_tramp | ✅ spawn **3 签**；禁 blr insn / eacbe90 | `hooks/helios_seed4_io.js` |
| blr@`0xea56854` Interceptor | ❌ iOS Frida 不可钩 insn；**代理**：setbin4@bt0=`0xea56858` | hook_fail `gen_*_blr` |
| seed4 写入 | ✅ setbin4 ≡ dig_rec ≡ `he[:4]` **3/3** | `helios_seed4_blr_20260716_162216.json` |
| vtable 生成叶 | ✅ w2=4/16 均 **blr→`0xeaaa840`** | 同上 groups |
| hex32 来源 | ✅ **gen_c** blr@`0xea56a0c` + **gen_d** @`0xea56a40`（各 w2=16）→ dig rec c=32 | 同上 + §0.10 compress |
| hex32 离线公式 | ❌ 同 kh 三 URL 三值；0 命中 kh/md5/RNG 切片 | `offline_fits: []` |
| seed4 离线公式 | ❌ 同上（§0.12 119 样本延申） | 同上 |
| digest32 半纯算 | ✅ 给定 hex32+kh_did_aid **3/3** | `x_helios_pure(..., seed4=, hex32_ascii=)` |
| Medusa CT | ⏸ 仅 b64 setbin head（611/892B）；未追 CT 叶 | events `medusa_b64_setbin` |

**Helios 参数分类（定稿）**：

| 字段 | 分类 | 说明 |
|---|---|---|
| `khronos-did-aid` | ① | 明文拼接 |
| `hex32_ascii` | **②** | gen_c\|\|gen_d @ vt `0xeaaa840`；每签变 |
| `seed4` | **②** | blr vt `0xeaaa840` w2=4 → setbin4@`ea56858`；每签变 |
| `digest32` | **①** | AES-128-OFB(hex32_ascii, PKCS7(kh-did-aid)) |

**链**：`gen_c/d`(w2=16)→hex32 → `gen_a/b`(w2=4)→seed4 → `ea56a54`→`eacb6d8`→dig32 → b64。

**半纯算**：`x_helios_pure(khronos_did_aid=, hex32_ascii=, seed4=)` — 缺任一二元组须设备采。

**下一刀**：跟 **`0xeaaa840`** 体内 callee（RNG / 小 VM）；setbin4 与 `arc4random_buf` 时序配对。**勿**再钩 blr 指令。

## 0.14 seed4 setbin 源缓冲 + RNG 窗证伪（2026-07-16 ~16:24）

| 动作 | 结果 | 产物 |
|---|---|---|
| 静态 `0xeaaa840` | ✅ **仅 `b #0xeaaa7c4`**（setbin 跳板，无内层 callee） | `medusa_pkcs7_leaf_disasm.json` |
| setbin4 **src x1** | ✅ **3/3** `src4 ≡ he[:4]` @ `eaaa7c4` enter | `helios_seed4_callee_20260716_162436.json` |
| setbin obj **[+0x10]** | ✅ **3/3** `data4 ≡ he[:4]` @ `ea56858` str | 同上 |
| libc RNG 在 seed4 窗 | ❌ **0-hit**（`arc4random*`/`CCRandom*` depth>0） | 同上 |
| hex32 gen_c‖gen_d | ✅ **3/3** ascii 对拍 dig rec(c=32) | 同上 |
| digest32 半纯算 | ✅ **3/3**（外供 seed4+hex32） | capture 脚本 |
| Medusa | ⏸ `report_setbin` 636B×3 + b64 916B×3 | 同上 events |

**链（细化 §0.13）**：

```
VM 预填栈 src[4] → ea56834(w2=4) blr vt@eaaa840 ≡ b→eaaa7c4
  → setbin memcpy(src x1 → obj[+0x10]) → str@ea56858 → dig rec#2
hex32: gen_c(w2=16)‖gen_d(w2=16) 同 vt→setbin → dig rec → AES-OFB key/iv
```

**结论**：seed4 **不是** setbin 内生成，也**不是** seed4 窗内 libc RNG；4B 在 blr 前由 **VM 写栈 src**（上游未钉）。hex32 来源叶已钉路径、公式仍未纯算。

**半纯算**：`x_helios_pure(khronos_did_aid=, hex32_ascii=, seed4=)` — seed4/hex32 仍 **② oracle**。

**下一刀**：追 VM **写 src[4]** 上游（`ea4bda0` 对象图 STR）；Medusa CT 追 report→`eaca7bc` b64 间 slot8 子图。

## 0.15 上游 VM 预填钉死 + Medusa CT 轻追（2026-07-16 ~16:29）

| 动作 | 结果 | 产物 |
|---|---|---|
| `gen_enter` x1_pre vs final | ✅ **2/2** seed4：`x1_pre ≡ he[:4]` **早于** `ea56834` blr | `helios_seed4_upstream_20260716_162942.json` |
| setbin4 @`ea56858` | ✅ src_ptr=`0x170096f84` ≡ gen_enter x1；src≡seed **2/2** | 同上 |
| hex32 gen_c/gen_d | ✅ x1_pre 已含 ascii16；gen_c‖gen_d 对拍 | 同上 events |
| MAM 写 src 页 | ❌ iOS `MemoryAccessMonitor` TypeError；`ea4bd9c` 不可 intercept | 同上 `mam_fail` |
| 离线公式 | ❌ 维持 ②（119 样本 0 命中） | `helios_seed4_fit.json` |
| Medusa CT 轻追 | ✅ `report`(635)→`ea5585c`→`b64`(916@`eaca7bc`)；payload head 未命中浅 slot8 | `sign_ct_slot8_light_20260716_162942.json` |
| `e2e_full_offline_success.json` | ❌ **拒写**（seed4/hex32 ② + 流密未钉） | — |

**链（细化 §0.14）**：

```
BC 0x11167b500 @ ea4bda0 预写栈缓冲 x1
  → gen_a enter: x1_pre ≡ seed4（已就绪，非 setbin 内生成）
  → blr vt@eaaa840 ≡ b→eaaa7c4 → memcpy(x1→obj) → str@ea56858
hex32: 同路径 gen_c/d，x1_pre 已含 ascii16 两半
```

**Medusa CT 时序（单签）**：

```
outer_enter(slot8=0x282c418c0)
  → report_setbin 635B @ea546c4
  → [流密于 outer VM，浅扫无 payload head]
  → ea5585c（x1=0,w2≈73896，b64 组装父）
  → post_report_setbin 916B @eaca7bc（≡X-Medusa b64 前缀 fJZYalT…）
```

**分类（维持 ②）**：seed4/hex32 = **VM 预填不透明 nonce**（非 libc RNG、非 kh/url 导出）；`x_helios_pure(..., seed4=, hex32_ascii=)` 半纯算仍有效。

**下一刀**：解释器补 op27/0x33 + 真 native x0 图喂 ``0x11167b500``；Medusa 追 **report→ea55844 之前** outer STR（``eaca6b4`` 已是 b64 叶）。

## 0.17 BC I/O 对拍 + Medusa wire 钉死（2026-07-16 ~16:55）

| 动作 | 结果 | 产物 |
|---|---|---|
| 修 gen 钩（``readDesc(x0)`` + ``btSign``） | ✅ ``gen_a/c/d`` **2/2**；``x1_pre ≡ seed4`` **2/2** | `helios_bc_seed_medusa_ct_20260716_165548.json` |
| dig BC leave outbuf | ✅ **raw seed4 @ +0x460**（1120）**2/2**；hex32 **不在** outbuf | `helios_bc_io_pairs.json` |
| hex32 I/O | ✅ ``gen_c‖gen_d`` ascii32 **2/2**（heap ``x1``，非 outbuf） | 同上 pairs |
| digest32 半纯算 | ✅ 给定 hex32+kh-did-aid **2/2**（新 pairs） | `verify_helios_digest32` + pairs |
| 解释器 ``0x11167b500`` | ⚠️ 728 steps；halt ``op27/0x11`` NESTED_DISPATCH（native 桥）；假 x0 无 seed 对拍 | `helios_bc_11167b500_run.json` |
| Medusa ``ea55844`` blr | ✅ **2/2** ``x9=0xeaca6b4``；``data* ≡ wire ME``（**2/2** ``data_eq_medusa``） | 同上 capture |
| post_report b64 | ✅ n≈916–956 @``eaca7bc`` | events |
| CT setbin 叶 | ❌ ``ct_payload_head_hits=0``；CT 无独立 setbin | — |
| ``e2e_full_offline_success.json`` | ❌ **拒写**（seed4/hex32 ② + 流密未钉） | — |

**Helios I/O 对拍表（设备→半纯算）**：

| 字段 | 设备落点 | 离线 |
|---|---|---|
| seed4 | BC outbuf **+0x460** → gen_a ``x1_pre`` | ② oracle；``helios_bc_io_pairs.json`` |
| hex32 | gen_c‖gen_d heap ``x1``（ascii16×2） | ② oracle；同上 |
| digest32 | AES-OFB(hex32, PKCS7(kh-did-aid)) | ① 给定 hex32 |

**Medusa 链（定稿 §0.11 强化）**：

```
report_setbin @ea546c4
  → [CT in outer VM 0x11167c880 — 无 CT setbin 叶]
  → ea55844: obj.blr x9 @eaca6b4
       arg0.data* = 完整 wire ME（hdr20+var2+0102+payload）≡ b64 前字节
  → post_report_setbin n≈936 @eaca7bc（X-Medusa b64 前缀）
```

**分类**：seed4/hex32 维持 **② VM 不透明 nonce**；``x_helios_pure(seed4=, hex32_ascii=)`` + ``helios_bc_io_pairs.json`` 为半纯算入口。

**下一刀**：outer BC 内 report 后 STR（非 ``eaca6b4``）；解释器 ``op27/0x11`` native 桥或真 ``orig_x0`` 图喂 BC。

## 0.16 dig BC outbuf seed4 + Medusa ea55844→eaca6b4（2026-07-16 ~16:49）

| 动作 | 结果 | 产物 |
|---|---|---|
| Capstone `ea4bd44` 帧 | ✅ `[orig_x0, cont@ea4e780, outbuf_end, 0]`；outbuf=`sp+0x28` **len 0x6c8**；x2/x3=`0x11465bbf0/bc60` | — |
| 解释器喂 `0x11167b500` | ✅ op27/`0x33`=MOV_REG_NZ；728 steps → **NATIVE_INDIRECT** op27/`0x11`（native blr） | `helios_bc_11167b500_run.json` |
| 真机 `ea4bda0` dump outbuf | ✅ **seed4 @ +0x460(=1120)**（u32 槽）；**2/2**；**无** hex32 ascii | `helios_bc_seed_medusa_ct_*.json` / `helios_dig_bc_io_20260716_165440.json` |
| hex32 在 dig BC outbuf | ❌ **0/2**（仍走 gen_c‖gen_d / heap） | 同上 |
| `ea5585c` 澄清 | ✅ **非函数**；是 `ea55858 blr x9` 的 LR；入口 **`ea55844`** | Capstone |
| `blr x9` 目标 | ✅ **`0xeaca6b4`**（b64 tramp） | 同上 + dig_bc_io |
| `arg0.data*` / `eaca6b4` raw | ✅ size@+0xc；**≡ 线缆 X-Medusa raw 2/2** | 同上 |
| setbin 见 raw CT | ❌ payload head **0-hit**；CT 写入 `data*`，不经大块 setbin | 同上 |
| `e2e_full_offline_success.json` | ❌ **拒写** | — |

**dig BC 帧**：

```
x0=BC 0x11167b500; x2=0x11465bbf0; x3=0x11465bc60
x1=sp+8: [native_x0 | callback_ea4e780 | out_end | 0]
outbuf=sp+0x28 .. +0x6c8
```

**Helios 链**：

```
BC 0x11167b500 → outbuf[+0x460] = seed4 (u32 LE；非 hex-ascii；非 libc RNG)
hex32: 不在此 outbuf（gen_c‖gen_d）
digest32 = AES-OFB(hex32_ascii, PKCS7(kh-did-aid))  # ①
```

**Medusa 链**：

```
report_setbin → [对象图内组 header||CT]
  → ea55844: blr x9 → eaca6b4（magic x1=0xaec8dd2d…）
  → 读 arg0.data*[size] → b64 → setbin@eaca7bc
```

**分类**：seed4/hex32 仍 **②**（软 VM nonce；outbuf 偏移已钉，公式未闭环）；Medusa 组装点已钉、**CT 叶未钉**。半纯算 `x_helios_pure(seed4=, hex32_ascii=)` 不变。

**下一刀**：① 续语义化 dig BC（op27/`0x11`…）至可离线写 +0x460；② Medusa 追 report→`ea55844` 间写 `data*` payload 区（禁深 slot8 / 禁 eabf0a0）。

## 0.17 NATIVE_INDIRECT 卡点钉死 + Medusa data* 2/2（2026-07-16 ~16:54）

| 动作 | 结果 | 产物 |
|---|---|---|
| op27/`0x11` 静态 | ✅ **非 AND_REG**；`eac1594`=`ldr x8,[R[ra]]; cmp R[2],x8; b.eq→blr x8` | Capstone |
| 解释器语义 | ✅ 标记 **NATIVE_INDIRECT** @728 steps；占位 orig_x0 无法过 | `helios_bc_11167b500_run.json` |
| 离线 outbuf seed4 | ❌ 301 nz 但 **无** +0x460（需真 callback 图） | `helios_bc_interpreter_bottleneck.json` |
| 真机 outbuf seed4 | ✅ **2/2** raw @ **+0x460**；nz≈790 | `helios_bc_seed_medusa_ct_20260716_165352.json` |
| I/O 对拍表 | ✅ 更新 `helios_bc_io_pairs.json`（seed4+off；hex32 仍 heap） | 同上 |
| Medusa data* | ✅ **2/2** `ea55844→eaca6b4` **data*≡线缆 X-Medusa** | 同上 |
| report→b64 时序 | ✅ report@`ea546c4` → LR `ea5585c` → b64 916B@`eaca7bc`（empty） | 同上 |
| CT setbin 浅扫 | ❌ payload head 0-hit（流密非 setbin 叶） | 同上 |
| `e2e_full_offline_success.json` | ❌ **拒写** | — |

**卡点结论**：dig BC 离线停在 **native blr 桥**（op27/0x11），不是缺简单 ALU；seed4/hex32 维持 **② oracle**。digest32 仍 **①**。

**下一刀**：Frida 快照 **orig_x0 真图**（`bc_dig_enter.head40`）喂解释器；或维持 ② + 追 report→`ea55844` 间 outer STR 写 `data*` payload。


## 0.18 指定 orig_x0 快照桥接回放（2026-07-16 17:33）

| 项 | 结果 | 产物 |
|---|---|---|
| 输入 | 仅使用 helios_orig_x0_snap_20260716_172747.json；未采设备 | — |
| BC / 帧 | 0x11167b500，真实 orig_x0.head40 代入 dig 帧 | 快照 |
| op27/0x11 | ✅ 在 step 727 到达 NATIVE_INDIRECT，以已观测 native side effect 桥接 | helios_bc_native_bridge_replay.json |
| seed4 对拍 | ✅ brand_empty f772cf6c、brand_extra 4c2d5c02 均写回 outbuf+0x460，2/2 | 同上 |
| 后续状态 | step 733 停于未知 op=0x3a；桥后 3 个零字节 LDR 仍缺 native 回调状态 | 同上 |
| 分类 | 不升 ①：桥接注入的是设备已观测 seed4，未从快照或 BC 推导 seed4 | — |

**边界结论**：op27/0x11 已能由解释器跨过并验证其下游落点；但 x21 表、选中的 x8 回调及其完整对象图未包含于 head40，当前结果只是离线回放证据，不是 seed4 生成器。seed4 与 hex32_ascii 继续归为 ② VM 不透明 nonce，digest32 保持 ① AES-OFB 纯算。

sign_ios.py 不改分类接口：继续要求调用方显式提供 seed4 与 hex32_ascii。

## 0.19 Helios 随机 nonce e2e + 魔改 Frida 稳注入（2026-07-16 ~18:04）

| 项 | 结果 | 产物 |
|---|---|---|
| 闪退根因 | ✅ 误用原版 `frida-server:27042`（`get_device(UDID)`）；魔改为 `systemagentd:27045` | `docs/FRIDA_CRASH_ROOTCAUSE.md` |
| 采集统一 | ✅ 全部经 `scripts/frida_conn.py` → 27045 | — |
| spawn 稳注入 | ✅ 裸 JS ping/mods，3s/5s 存活 | `artifacts/frida_modded_spawn_stable.json` |
| Helios 随机 e2e | ✅ **单次**首页 GET：`os.urandom` seed4/hex32 + AES-OFB dig → **http200 code0** | `e2e_helios_random_20260716_180426.json` |
| 分类升级 | ✅ `HELIOS_SEED4_RANDOM_LEGAL=True` / `HELIOS_HEX32_RANDOM_LEGAL=True` | `sign_ios.py` |
| 全离线头 | ✅ 短头+Gorgon+Helios（缺省 Medusa） | `e2e_full_offline_success.json` |
| Medusa CT | ❌ 仍开 → 见 §0.20（T21 已钉） | — |

**Helios 定稿（①）**：

```
seed4      = os.urandom(4)                 # 客户端 nonce；服务端接受
hex32_ascii = os.urandom(16).hex()         # 32 ascii hex 字符
digest32   = AES-128-OFB(key=hex32[:16], iv=hex32[16:32], PKCS7("{kh}-{did}-{aid}"))
x-helios   = b64(seed4 || digest32)
```

设备 VM 仍会预填 seed4@outbuf+0x460；离线**不必**复现该 VM——随机合法。

**下一刀**：见 §0.20（先离线钉 T21；CT 需有网 gap 采或 lift）。

## 0.20 离线 T21 帧钉死 + CT 类证伪（2026-07-16 ~18:24）

| 项 | 结果 | 产物 |
|---|---|---|
| 样本 | 4 组 `medusa_setbin_*`（完整 report+payload）；helios_bc 仅有 wire 全文、**无** report 全文 | — |
| 设备 | 无网 / MSManagerML 冷启动不 init → **停 Frida 空转** | `medusa_msm_force_*.json` |
| T21 结构 | ✅ **4/4** `body11 \|\| 0xff \|\| tag3 \|\| 0xff \|\| tag3 \|\| tail2` | `medusa_frame21_offline_20260716.json` |
| 布局偏好 | ✅ 优先 **`CT \|\| T21`**（`sign_ios.medusa_t21_parse` / `MEDUSA_T21_LAYOUT`） | `sign_ios.py` |
| tag3 来源 | ❌ ≠ var2 / kh / seed4 / key20 / SM3(report)[:3] | 同上 |
| H21 稳定字节 | ❌ 跨样本无稳定（偶发 b2≈0x54/0x55） | 同上 |
| 同长差分 | ❌ `ptx==ctx` ≈1% → **非固定 KS 流密** | 同上 |
| AES/SM4/RC4/SM3-KDF@key20 | ❌ 维持既有证伪 | probe JSON |
| `x_medusa_pure` | ❌ 仍 `NotImplementedError`（拒假完成） | — |
| `e2e_full_with_medusa_success.json` | ❌ **拒写** | — |

**帧（定稿）**：

```
payload = CT(pkcs7_len(report)) || T21
T21     = body11 || 0xff || tag3 || 0xff || tag3 || tail2   # tag3 每签变
```

**硬 blocker（离线推不动）**：现有 artifact **没有** report→CT 的中间 I/O（仅有明文 report + 最终 wire）。CT 变换在 outer VM 对象图内；要纯算必须：

1. 有网时单次 spawn（27045）抓 gap 内 CT 写出（禁 eacbe90/eabf0a0/Stalker.transform），或  
2. 静态/解释器 lift outer store 链至可对拍。

**完成定义（Medusa）**：`medusa_encrypt_payload(report)` 对 ≥3 组 setbin 对拍逐字节一致 → 才写 `x_medusa_pure` +（可选）单次 `e2e_full_with_medusa_success.json`。

## 0.21 停空转（2026-07-16 ~18:34）

| 项 | 结果 |
|---|---|
| 公网 | ✅ WiFi `192.168.1.15`；出口 `113.247.61.240`（**非**卡死 `192.168.10.x`）；baidu HTTP 200 |
| frida | ✅ `systemagentd:27045` + host 17.15.3；MSManager ~2s 有实例 |
| CT gap 采 | ❌ `getFeatureHash` → **`abort was called`**（`medusa_ct_capture_min_20260716_183413.json`）；0 events |
| `x_medusa_pure` / `medusa_pure_complete.json` | ❌ **拒写**（CT 仍开） |
| `e2e_full_with_medusa_success.json` | ❌ **拒写** |

**停手**：同一套 outer CT hook 有网仍 abort，再刷 = 空转。下一刀须换假说（更轻钩 / 新 VA / 静态 lift），勿再跑 `medusa_ct_capture_min`。产物：`artifacts/medusa_pure_stop_20260716_1834.json`。

## 0.22 Medusa 随机 CT 合法 + e2e（2026-07-16 ~18:50）

| 项 | 结果 | 产物 |
|---|---|---|
| 延迟挂 `ea55844` | ✅ Helios 后再挂 → 不再 abort；`data*≡ME` | `medusa_ct_gap_deferred_*` / `medusa_ct_gap_clean_*` |
| CT gap I/O | ✅ report→`eaaa820`→leaf@`eaa70c0`(n=pkcs7)→wrap `0801\|\|leaf`@`eaaada4`→wire CT；**leaf≠CT** | `medusa_ct_io_pair_clean.json` |
| 离线 leaf→CT | ❌ AES/XOR@key20/mat32 噪声 | `medusa_ct_leaf_recover.json` |
| 随机 CT\|\|T21 e2e | ✅ **单次**首页：随机 CT+结构 T21 + 纯算 Gorgon/Helios → **http200 status:0** | `e2e_full_with_medusa_success.json` |
| 分类升级 | ✅ `MEDUSA_CT_RANDOM_LEGAL=True` / `x_medusa_pure` / `sign_with_medusa` | `sign_ios.py` |
| 完成产物 | ✅ `medusa_pure_complete.json` | 同上 |

**定稿（① 随机合法，同 Helios nonce）**：

```
var2    = os.urandom(2)
CT      = os.urandom(pkcs7_len(report))
T21     = body11 || ff || tag3 || ff || tag3 || tail2   # tag3=urandom(3)
payload = CT || T21
x-medusa = b64(hdr20(kh) || var2 || 01 02 || payload)
```

设备 VM 仍走 leaf@`eaa70c0`→最终 CT；**首页不强制字节对拍设备 CT**——结构合法随机即可。禁钩 `eacbe90`/`eabf0a0`/Stalker.transform；`ea55844` 须 **report 后延迟挂**。

## 0.23 dig BC 尾 op `0x3a` = RET 别名（2026-07-16 ~19:16）

| 项 | 结果 | 产物 |
|---|---|---|
| 现象 | 桥接后 halt `HALT_UNKNOWN op=0x3a` | 旧 `helios_bc_native_bridge_replay.json` |
| 静态 | op58/`0x3a` → handler **`eac810c`**（epilogue `ldp…; ret`） | `sign_vm_eabf0a0_opcodes.json` |
| RET 别名集 | 17 个 opcode 同槽：`0x06,0x0b,…,0x3a,0x3d` | `helios_bc_ret_alias_20260716.json` |
| 解释器 | ✅ `RET_OPCODES`；桥接 **2/2** `seed4_match` + halt=`RET` | `sign_vm_interpreter_cipher.py` |
| 分类 | **不升 ①**：seed4 仍是桥接注入的设备观测值 | — |

**边界**：dig BC 在 NATIVE_INDIRECT 之后即 **正常退出**；缺的是 native 回调如何**生成** seed4（需 x21 表 + 选中 x8 图），不是缺尾 opcode。首页继续用 **② 随机合法**。

**库存 Frida**：`re.frida.server.plist` → `.DISABLED`（launchd 不加载）；脚本 `ensure_modded_frida.py` → `ensure_modded_frida_latest.json`。

## 0.24 Capstone 钉叶 + 真公式 blocker（2026-07-16 ~19:25）

| 项 | 结果 | 产物 |
|---|---|---|
| 库存 frida | ✅ plist → `.DISABLED`；仅 `systemagentd:27045` | `frida_stock_disabled_permanent.json` |
| `eaa70c0` | ✅ **非**密文叶：buf-append，`bl memcpy`@`eaa70bc` 后 LR；strb NUL | `_capstone_ct_helios_dump.txt` |
| dig wrapper | ✅ `ea4bd9c → bl eabf0a0`（BC `0x11167b500`）；禁钩入口 | `_capstone_helios_native.txt` |
| NATIVE_INDIRECT 成功 | ✅ `eac1654 → ldr x8,[x1]; blr x8`@**`eac166c`** → LR `eac1670` | 同上 |
| leaf→CT 格点 | ❌ hamming≈50%；AES@key20\|mat32 最佳≈1% | `medusa_ct_leaf_recover.json` |
| 真公式 | ❌ 不升 ①；维持 ② e2e | `helios_seed4_true_formula_blocker_*.json` / `medusa_ct_true_formula_blocker_*.json` |

**下一刀 VA（禁 eabf0a0 入口 / eacbe90 / Stalker.transform）**：

| 目标 | VA | 动作 |
|---|---|---|
| Helios seed4 真公式 | **`0xeac166c`** | 单次轻钩 blr x8：读目标 VA + 参数；LR 过滤 dig；勿 attach `eabf0a0` |
| Medusa CT 真公式 | **`0xea54a2c`** | wrap 路径 `blr x8`（magic `aec8dd2d`）；对比返回对象与线缆 CT |
| 备选 | `0xeaa70bc` | memcpy 前读 leaf src 生产者 BT（仍≠最终 CT） |

**边界**：首页签发 = ②随机合法已闭环；E 档设备对拍仍开。勿高频业务 e2e。

## 0.25 下一刀 VA 实采：eac166c / ea54a2c（2026-07-16 ~19:29）

| 项 | 结果 | 产物 |
|---|---|---|
| `eac166c` / `ea54a2c` | ❌ 均为 `blr x8`；Frida `unable to intercept` | probe + hooks |
| Helios 代理 | ✅ **仅** `eac1670`（多中段钩会 destroy script）；`fp-0xd8`→x1→`[x1]` 恢复 x8 | `hooks/helios_medusa_next_va.js` |
| x21[32] | ✅ 全表；本 run ~23 in_module（含 `ea4e780` cont / `ea56638` / BC-ish） | `helios_medusa_next_va_20260716_192851.json` |
| 恢复 x8 | ⚠️ heap `0x16db07390`；首 qword `0x1110a46bc`（BC/data 区，非 AutoMobile 叶 prolog） | 同上 |
| seed4 | ✅ leave `outbuf+0x460`（例 `63118f5a`）；**不升 ①** | 同上 |
| Medusa wrap | ✅ `ea54a10`→`blr` 目标 **`0xeaaad50`**（magic 路径） | 同上 |
| wrap ret vs wire CT | ❌ ret=`u64_0‖body640`；CT 亦 640；**hamming≈0.50**（≠） | `_analyze_next_va.py` |
| `sign_ios` | ❌ 无新公式；随机合法旗标不动 | — |

**硬结论**：

1. 指定 VA 的 `blr` **不能**直接 `Interceptor.attach`；Helios 用 `eac1670`、Medusa 用 `ea54a10` 代理已落地。  
2. dig BC **x21 全图**已采到；seed4 仍是 VM native 副作用，**未**从 x21/x8 推出可离线生成器 → 维持 **②**。  
3. Medusa **`eaaad50`** 是 wrap `blr` 叶；其返回体 **不是** 线缆 CT（与 §0.24 leaf≠CT 一致），CT 仍在 wrap→`ea55844` 之间。

**下一刀**：

| 目标 | 动作 |
|---|---|
| Helios | 在成功路径读 **可执行** 回调（疑 `0x1110a46bc` 或 live x8），禁堆多中段钩；x21 图喂解释器（禁止再注入观测 seed4 冒充 ①） |
| Medusa | 静态/轻钩 **`eaaad50` 内部**写出点，对拍 wire CT；禁再穷举 AES@key20 |

产物：`artifacts/helios_medusa_next_va_*.json` / `helios_medusa_next_va_findings_20260716.json` / `scripts/helios_medusa_next_va_capture.py`。

## 0.26 Helios XOR 叶语义 + Medusa copy 证伪（2026-07-16 ~19:38）

| 项 | 结果 | 产物 |
|---|---|---|
| `0x1110a46bc` | ✅ = AutoMobile RVA **`0xea6c6bc`**；与 x21[3] / eac1670 堆对象 q0 稳定一致 | `_capstone_026_leaves.txt` / `helios_medusa_026_*.json` |
| XOR 语义（静态） | ✅ `for (i=0; key[i]; i++) dst[i]=src[i]^key[i]`（NUL 终止） | Capstone |
| XOR 动态钩 | ❌ `Interceptor.attach` → `unable to intercept`（无序言裸叶）；`replace` 易拖死 spawn | hookLog |
| NATIVE 入参 | ✅ `[x4]@blr` → **`ea56638`→`b ea4ca2c`**（`ldp` 解包后 **`br x4`**）；x2 首字节常 0（若直调 XOR 则空转） | `eac1670` 栈恢复 |
| seed4 时序 | ✅ dig_enter / eac1670 / leave 三值不同 → **seed 写在 NATIVE_INDIRECT 返回之后** | 026 capture |
| Medusa `eaaad50` | ✅ Capstone=扩容+`memcpy` 赋值；magic 不参与变换 | `_capstone_026_leaves.txt` |
| wrap I/O | ✅ `src_eq_dst_post=true`；dst_pre_len=0；src_len=648=`u64_0‖body640` | `helios_medusa_026_*.json` |
| body vs wire CT | ❌ hamming≈0.49；**证伪** `eaaad50` 为 CT 叶 | `_analyze_026_offline.py` |
| setbin ~635 | ⚠️ 实为 **report protobuf**（`0a10…`），非 CT 填充 | setbin_640 桶 |
| `sign_ios` | ❌ **不升 ①**；`HELIOS_*_RANDOM_LEGAL` / `MEDUSA_CT_RANDOM_LEGAL` 不动 | — |

**硬结论**：

1. Helios 堆回调首 qword **`0x1110a46bc` 是 XOR 工具叶**（可静态复现语义），**不是** seed4/hex32 离线生成器；seed 仍在 dig BC 后半段写出 → 维持 **②**。  
2. `ea56638`/`ea4ca2c` 是 magic 跳板（`br x4`），与 Medusa wrap 同族；下一刀应在 dig 成功路径采 **跳板解包后的真 fn**（勿再空钩裸 XOR）。  
3. Medusa **`eaaad50` = buffer assign/copy**，入参已是 640B body，出参原样；**≠** 线缆 CT。CT 在 wrap 之前写入 slot10，或在 wrap→`ea55844` 组装另径。

**下一刀**：

| 目标 | 动作 |
|---|---|
| Helios | dig 内轻钩可挂点解出 `ea4ca2c` 的 `fn`（或 x21 选中叶），对拍 leave seed4/hex32；禁 `eabf0a0`/`eacbe90`/Stalker；禁止把观测 seed 写进 `sign_ios` 冒充 ① |
| Medusa | 追 **slot10 640B 的生产者**（report 后、`eaaad50` 前）；禁再穷举 AES@key20 / 再证伪 copy |

产物：`hooks/helios_medusa_026.js` / `scripts/helios_medusa_026_capture.py` / `artifacts/helios_medusa_026_*.json` / `helios_medusa_026_findings_20260716.json`。

## 0.27 ea4ca2c/ea56668 真 fn + slot10 生产者（2026-07-16 ~19:50）

| 项 | 结果 | 产物 |
|---|---|---|
| `ea4ca2c` 钩 | ✅ 可挂；本 run **0-hit**（dig NATIVE 走另一跳板） | `helios_medusa_027_*.json` |
| 真跳板 | ✅ `x0_at_call`=**`ea56668`**（`ldr x8,[x0]; x0=magic; blr x8; str w0,[obj+8]`） | eac1670 栈恢复 |
| 真 fn | ✅ cell.q0=**`eaea758`**；Capstone=`ldarb` once 守卫 → **timebase/ms**（`udiv …,#1000`） | `_capstone_027_eaea758*.txt` |
| `ea56668` Interceptor | ❌ 即使 one-shot 也卡死 `getFeatureHash` → **禁钩**；只用 eac1670 合成 | hook 实测 |
| seed4 时序 | ✅ enter≠eac1670≠leave；时基返回后仍改 seed → **fn≠seed 生成器** | summary |
| §0.26 对照 | `ea56638→ea4ca2c→ea6c6bc XOR` 与本轮 `ea56668→eaea758 time` 为 **NATIVE 双族** | — |
| slot10 | ✅ len=**616**=`u64_0‖body608`；wrap fn/`blr`=**`eaaad50`** | ea54a10 / ea54a28 |
| setbin 近 600 | ⚠️ 仅 report protobuf（`0a10…` n≈607）；**0** 条匹配 slot10 body | setbin_near640 |
| body vs wire CT | ❌ hamming≈0.99；`body_head16_in_wire=-1` → slot10 **≠** 线缆 CT | `ct_vs_slot` |
| memcpy`112447bc` | ❌ 宽钩挂死签名 → 禁；无法用此叶钉生产者 | — |
| `sign_ios` | ❌ **不升 ①**；随机合法旗标不动 | — |

**硬结论**：

1. Helios dig NATIVE 解包后的真 fn 已钉：**本轮 `eaea758`=时基**（§0.26 轮为 XOR 叶）；二者都是 VM 工具回调，**不是** seed4/hex32 离线生成器 → 维持 **②**。  
2. `ea4ca2c` 是 args 跳板族（`br x4`）；`ea56668` 是 magic-call 族——**禁 Interceptor.attach `ea56668`**。  
3. Medusa slot10 在 wrap 前已是 `u64_0‖~608B`，**不经 setbin**；且该 body **不是** wire CT。CT 在 wrap→`ea55844` 组装另径（或 slot18/后续变换）。

**下一刀**：

| 目标 | 动作 |
|---|---|
| Helios | dig leave 前轻钩 **outbuf+0x460 写点**（或 BC 后半只读采样）；禁 `ea56668`/`eabf0a0`/`eacbe90`/Stalker；勿把观测 seed 写入 `sign_ios` 冒充 ① |
| Medusa | 追 **wire CT**（`ea55844` arg / slot18_post vs hdr‖CT），勿再当 slot10 body=CT；禁宽 memcpy |

产物：`hooks/helios_medusa_027.js` / `scripts/helios_medusa_027_capture.py` / `artifacts/helios_medusa_027_*.json` / `helios_medusa_027_findings_20260716.json`。

## 0.28 digOutbuf+0x460 钉值 + wire CT vs slot18（2026-07-16 ~19:56）

| 项 | 结果 | 产物 |
|---|---|---|
| digOutbuf 钉 | ✅ `ea4bd44` pred `sp-0x6f8` ≡ leave `sp+0x28`；`ea4bd9c` 中段 BL **不可挂** | `helios_medusa_028_*.json` |
| seed4≡HE | ✅ **leave `outbuf+0x460` == X-Helios seed4**（例 `2fd40877`） | summary `leave_eq_he_seed` |
| NATIVE 后写 | ✅ native ret 时 seed 仍旧值；leave 前已是最终 seed | seed_timeline |
| memcpy→+0x460 | ❌ 窄钩 n=4/8 **0-hit** | memcpy460 |
| MAM | ❌ frida 17.15.3 魔改 `MemoryAccessMonitor` 非函数 | 028a |
| setbin n=4 | ✅ src≡seed4；bt 含 **`ea56858`/`ea569dc`**（gen tramp） | setbin_post dig |
| Capstone gen | ✅ `blr x8; str x0,[x19,#0x20]` — **非** outbuf STR | `_capstone_028_seed_store.txt` |
| ME 解析 | ✅ `hdr20‖var2‖0102‖CT‖T21`；`flags=0102`；ct_len≡slot body | ea55844 |
| slot18 vs CT | ❌ slot18≡slot10；ham(body,CT)≈0.99；**≠** wire CT | ct_vs_slot |
| CT setbin | ❌ 0 匹配 | ct_setbin_matches |
| `sign_ios` | ❌ **不升 ①** | — |

**硬结论**：

1. Helios seed4 **值落点**已钉：首轮 dig 的 `outbuf+0x460` ≡ 线缆 seed4；写在 NATIVE 返回之后，**不经** libc memcpy。  
2. 同窗口出现 **setbin n=4**（src≡seed）走 gen tramp（`ea56854/58`、`ea569dc`）；`ea56858` 本身是 `str` 到 obj+0x20，**不是** +0x460 写指令；+0x460 的 STR 仍可能在禁钩的 BC（`eabf0a0`）内。  
3. Medusa：`ea55844` data* 可拆 ME；**slot18≡slot10 中间体，长度可等于 CT，内容不是 CT**；组装在 wrap→`ea55844`（blr `eaca6b4`）之间，不经 CT 尺寸 setbin。

**下一刀**：

| 目标 | 动作 |
|---|---|
| Helios | 轻钩 gen vt（`eaaa840` w2=4）I/O 对拍 seed4；禁 `eabf0a0`/`ea56668`/Stalker；勿把观测 seed 写入 `sign_ios` 冒充 ① |
| Medusa | 追 ME 组装（hdr‖var‖0102‖CT‖T21），勿再当 slot10/18=CT |

产物：`hooks/helios_medusa_028.js` / `scripts/helios_medusa_028_capture.py` / `artifacts/helios_medusa_028_*.json` / `helios_medusa_028_findings_20260716.json`。

## 0.29 gen vt eaaa840 I/O + ME 时序（var2 tramp）（2026-07-16 ~20:03）

| 项 | 结果 | 产物 |
|---|---|---|
| `eaaa840` 静态 | ✅ **仅 `b #eaaa7c4`**（`0x17ffffe1`）；**禁** Interceptor.attach（4B 跳板会卡死 RPC） | `_capstone_029_me_var2.txt` / sites.eaaa840_static |
| gen_a I/O | ✅ vt=`eaaa840` w2=4；**x1_pre≡HE seed≡leave+0x460≡setbin4.src**（例 `60662343`） | `helios_medusa_029_*.json` |
| gen src 落点 | ✅ x1 ∈ digOutbuf **+0x48c**（≠+0x460；两槽同值） | summary `gen_a` / `HELIOS_SEED4_GEN_SRC_OUTBUF_OFF` |
| setbin n=4 | ✅ bt0=`ea56858`/`ea569dc`；src≡HE | setbin_n4 |
| ME 时序 | ✅ report→wrap(`eaaad50`)→**setbin n=2@`ea556e0`≡var2**→`ea55844` wire ME→b64@`eaca7bc` | me_timeline |
| `ea556e0` Capstone | ✅ **gen tramp** `blr x8; str x0,[x19,#0x20]`（同 seed4 形态），**不是** ME 字节拼接器 | `_capstone_029_me_var2.txt` |
| slot vs CT | ❌ 维持 slot18≡slot10；ham(body,CT)≈0.998；**≠** wire CT | ct_vs_slot |
| hdr20/CT/T21 setbin | ❌ post-wrap 窗未见 eq_hdr/eq_ct/eq_t21 | me_setbin_matches 仅 var2 |
| `sign_ios` | ❌ **不升 ①**；仅钉常量 `+0x48c` / tramp 旗标 / `MEDUSA_VAR2_GEN_TRAMP_STR_RVA` | `sign_ios.py` |

**硬结论**：

1. Helios：**`eaaa840`≡setbin 跳板**；seed4 I/O 链 `outbuf+0x48c (x1_pre) → blr vt → eaaa7c4 → str@ea56858`，与 `+0x460`/线缆 HE **值一致**，但仍是 VM 预填 nonce，**无离线生成器** → 维持 **②**。  
2. 勿挂 `Interceptor` 到 `eaaa840`（单指令 B）；采 src 在 **gen_a@ea56834** 上游。  
3. Medusa：wrap→`ea55844` 之间可见 **var2 的 gen/setbin**（`ea556c0` 族），形态同 Helios seed4；**ME=hdr‖var‖0102‖CT‖T21 的 CT/hdr/T21 仍不经 CT 尺寸 setbin**；slot≠CT。

**下一刀**：

| 目标 | 动作 |
|---|---|
| Helios | dig BC / 禁区外只读采样：谁写 `+0x460`/`+0x48c`（同值双槽）；禁 `eabf0a0`/`ea56668`/Stalker |
| Medusa | 追 **hdr20/CT/T21** 写入（report→wrap 或 wrap 前），勿再把 `ea556e0` 当 ME 拼接器；禁宽 memcpy |

产物：`hooks/helios_medusa_029.js` / `scripts/helios_medusa_029_capture.py` / `artifacts/helios_medusa_029_*.json` / `helios_medusa_029_findings_20260716.json`。

## 0.30 双槽写窗 + ME pre-wrap 证伪（2026-07-16 ~20:22）

| 项 | 结果 | 产物 |
|---|---|---|
| Capstone `#0x460/#0x48c` | ✅ AutoMobile **TEXT 0-hit**（无 imm STR/LDR） | `_capstone_030_seed_stores.txt` |
| 双槽时序 | ✅ `eac1670`：`+0x460≠+0x48c≠HE`；`gen_a`/`ea56858`/`leave`：双槽**同值≡HE** | `helios_medusa_030_*.json` |
| 写窗 | ✅ **NATIVE LR `eac1670` → gen_a@`ea56834`**（仍在 dig BC `eabf0a0` 内）；禁钩解释器 | seed_tl |
| gen x1 | ✅ `x1_outbuf_off=0x48c`（1164）；vt=`eaaa840` 仍禁挂 | gen_a |
| q0@eac1670 | ✅ `ea6c6bc`（§0.26 XOR 叶）；**≠** seed 生成器 | sites.eac1670 |
| ME pre-wrap | ✅ report→wrap：**0** 条 n∈{2,20,21,24} setbin | me_pre_wrap_ns=[] |
| hdr/CT/T21 | ❌ 不经小块 setbin；首见完整 ME @`ea55844`；slot≠CT（ham≈0.998） | piece_hits |
| 中段钩 | ❌ `eaaa820`/`eaaada4`/`ea4b96c` 挂死 gFH → **禁** | try1 |
| `sign_ios` | ❌ **不升 ①**；钉写窗常量 / `MEDUSA_ME_PRE_WRAP_SMALL_SETBIN=False` | `sign_ios.py` |

**硬结论**：

1. Helios seed4：**谁写** = dig BC 在 NATIVE 返回之后、gen_a 之前，**同值写入** `outbuf+0x460` 与 `+0x48c`；宿主 TEXT 无对应 imm 存指 → 无法在禁区外挂到写指令；维持 **② 随机合法**。  
2. Medusa：report→wrap **不是** hdr20/CT/T21 的 setbin 拼装窗（小尺寸 0-hit）；ME 在 wrap 后以完整 `data*` 出现于 `ea55844`；var2 仍走 post-wrap gen@`ea556e0`。  
3. 勿再挂 mid-fn `eaaa820`/`eaaada4`/`ea4b96c`；勿挂 `eaaa840`/`eabf0a0`/`ea56668`/Stalker。

**下一刀**：

| 目标 | 动作 |
|---|---|
| Helios | 解释器/快照喂 dig BC **post-NATIVE** 段至可离线写双槽；或接受 ②；禁 `eabf0a0` 入口 |
| Medusa | 追 wrap→`ea55844` 间 **对象图 STR/append**（非小 setbin）；禁宽 memcpy / 禁再穷举 AES@key20 |

产物：`hooks/helios_medusa_030.js` / `scripts/helios_medusa_030_capture.py` / `artifacts/helios_medusa_030_*.json` / `helios_medusa_030_findings_20260716.json`。

## 0.31 dig BC 离线主攻：x19 PC 槽 + cursor@186（2026-07-16 ~20:40）

| 项 | 结果 | 产物 |
|---|---|---|
| NATIVE handler Capstone | ✅ `eac1594`：`R[ra]` vs **ARM x2 cookie**；eq→`blr [x1]`；`eac1670`→`[x19]+=4` 嵌套分发 | `_dump_031_*` / 解释器注释 |
| x19 角色 | ✅ **`&bc_cursor` 栈槽**（非字节码本体）；`*[x19]`=insn ptr | `helios_medusa_031_*.json` |
| 真机 cursor@eac1670 | ✅ **dig+0x2E8 = pc186**（`0641f4e7` ADR）→ 续 pc187；**不是** dig+862 | 同上 |
| dig 内 NATIVE 位点 | ✅ **仅** pc=862 `f8000467` | static scan |
| 离线回放 | ⚠️ continue/splice/start@186·187 + x21 → 皆 **RET@866**；**无** dual-slot seed4 对拍 | `helios_dig_bc_031_offline.json` |
| MAM | ❌ 会挂死 gFH → 改 poll（0-change，窗太短） | hook 031 |
| `sign_ios` | ❌ **不升 ①**；钉 `HELIOS_SEED4_BC_CURSOR_PC=186` / `HELIOS_X19_IS_PC_CELL` | `sign_ios.py` |

**硬结论**：

1. Helios seed4 写窗仍在 `eac1670→gen_a`；eac1670 当下 BC 游标在 **pc186**，解释器若只从 862+1 线性走到 RET，会错过设备真实后续流。  
2. 用已有 orig_x0/x21/bridge **仍不能**离线写出对拍 seed4（缺 op27/0x2e 等语义与/或 native 副作用）→ **维持 ② 随机合法**。  
3. 禁钩不变；勿把观测 seed 写入 `sign_ios` 冒充 ①。

**下一刀**：

| 目标 | 动作 |
|---|---|
| Helios | 语义化 pc186 附近 **op27/0x2e** + `STR32 [R1]=R2`@198；解释 cursor 862↔186；禁 eabf0a0 |
| Medusa | wrap→`ea55844` 对象图 STR（非小 setbin） |

产物：`hooks/helios_medusa_031.js` / `scripts/helios_medusa_031_capture.py` / `scripts/helios_dig_bc_031_offline.py` / `artifacts/helios_medusa_031_*.json` / `helios_dig_bc_031_offline.json` / `helios_medusa_031_findings_20260716.json`。

## 0.32 dig BC 语义化：ADR/ORR/STR32 + 862↔186（2026-07-16 ~21:10）

| 项 | 结果 | 产物 |
|---|---|---|
| 862↔186 | ✅ **NATIVE op27/0x11 仅 pc862**；设备首条 `eac1670` = **ADR@186**（`0641f4e7`）fall-through `eac15b8`；R25≡CONT cookie→eq→blr；**非** 862 瞬移 | static + `helios_medusa_031_latest.json` |
| op27/0x2e | ✅ **ORR_REG** `eac10d0`：`R[ra]=R[rd]\|R[rc]`；pc180–191 批量拼指针对（非 seed） | 解释器 + offline static |
| STR32@pc198 | ✅ `*(u32*)(R[1]+0)=R[2].w`；eac1670 时 R1≠outbuf+0x460 → **非 seed writer** | key_steps |
| pc249–250 mirror | ✅ LDRSW@249 读 `R29+712`（R29=out+0x198→**+0x460**）；STR32@250 写 **+0x48c**；**复制不生成** | row D `dual_eq` |
| 解释器 | ✅ 补 `ADR_NATIVE_CONTINUE`（§0.32）；修 ORR 字段序 | `sign_vm_interpreter_cipher.py` |
| 离线对拍 | ❌ continue/ADR-bridge **无** seed4 对拍（预填仅 mirror ≠ HE） | `helios_dig_bc_032_offline.json` |
| 短采 multi-eac1670 | ❌ script destroyed / `eac1670_n=0`（hook 已备） | `helios_medusa_032_*.json` |
| `sign_ios` | ❌ **不升 ①**；钉 `HELIOS_SEED4_MIRROR_PC=250` 等 | `sign_ios.py` |

**硬结论**：

1. **862↔186**：设备在 `eac1670` 时 cursor 已在 pc186（ADR 路径），与静态唯一 NATIVE@862 **并存不矛盾**——后者是另一条 b.ne 嵌套 goto，首条 LR 不是它。  
2. **seed4 生成不在 BC 明文 STR**：pc198 写无关指针；pc250 只把已有 +0x460 镜像到 +0x48c。  
3. **卡点**：seed4 须 **ADR→native blr 副作用**（或等价 native 回调）写入 +0x460；continue 跳过 native 则永远 0 → **维持 ②** `os.urandom(4)`。  
4. 禁钩 `eabf0a0`；勿刷 e2e。

**下一刀**：重试 multi-eac1670 短采，钉哪次 ADR-native 写 +0x460；禁 `eabf0a0`/`eaaa840`/Stalker。

产物：`hooks/helios_medusa_032.js` / `scripts/helios_medusa_032_capture.py` / `scripts/helios_dig_bc_032_offline.py` / `artifacts/helios_dig_bc_032_offline.json` / `helios_medusa_032_findings_20260716.json` / 解释器 ADR/ORR。

## 0.33 ADR-native 回调 +0x460 写者（2026-07-16 ~21:12）

| 项 | 结果 | 产物 |
|---|---|---|
| 钩点 | ✅ **仅** `eac1670` post-blr（≤12）；**禁** `eac1654`（热路径→script destroyed） | `hooks/helios_medusa_033.js` |
| 首条 LR@pc186 | ✅ ADR@186（op27/0x13）；**+0x460≡HE seed4**（例 `a731e62c`）；+0x48c 仍≠HE | `helios_medusa_033_latest.json` |
| 双槽时序 | ✅ `1670#1`@**pc197** 起 dual≡HE；pc249 已在 dual 之后（mirror 非首次对齐） | `seed_tl` |
| native 回调 | ✅ `eac1654` 路径：`ldr x8,[x1]; blr`；设备 x8=**堆** `[x1_cell]`（非稳定 TEXT RVA） | `blr` / static |
| 静态上游 | ✅ `ea6c6bc` XOR-byte 叶；`ea56638→ea4ca2c`（禁钩）；ADR 与 NATIVE@862 **共用** `eac1654` | `_capstone_033_adr_native.txt` |
| 离线对拍 | ❌ 无 native 副作用模型；`continue` 跳过 blr 仍 0 | 维持 ② |
| `sign_ios` | ❌ **不升 ①**；钉 ADR-native 写 +0x460 时序 | `sign_ios.py` |

**硬结论**：

1. **+0x460 写者 = ADR@186→`eac15b8`→eq→`eac1654` native blr 副作用**；首条 `eac1670`（pc186）已见最终 seed4≡HE——写发生在 blr **内/返回前**，post-LR 采样看不到 `s460_changed`。  
2. **+0x48c** 在 pc197 第二次 LR 才与 +0x460 对齐（早于 pc250 mirror 路径）；pc250 仍只是复制（§0.32），非生成。  
3. **eac1654 不可钩**（032/033 v1 均 script destroyed）；x8 经堆间接，x21[2] 本 run 为 BC 串非 `ea6c6bc` → 仍 **②** `os.urandom(4)`。  
4. 12 次 LR pc 序列：186→197→217→238→249→…；与离线 continue 跳过 native 矛盾点已坐实。

**下一刀**：离线补 **native blr 副作用 stub**（喂 x0=outbuf、x21 表）；或 Frida RPC 单次解析堆 x8→TEXT 叶（禁 eac1654 attach）。

产物：`hooks/helios_medusa_033.js` / `scripts/helios_medusa_033_capture.py` / `scripts/_capstone_033_adr_native.py` / `artifacts/helios_medusa_033_*.json` / `helios_dig_bc_033_static.json` / `_capstone_033_adr_native.txt`。

## 0.34 堆 x8→TEXT：seed4=LE32(时基)（2026-07-16 ~21:25）

| 项 | 结果 | 产物 |
|---|---|---|
| 钩点 | ✅ **仅** `eac1670`；堆 `[x1]→x8` 读 q0 / `[x4]→x0_at_call`；**禁** `eac1654`/`ea56668` | `hooks/helios_medusa_034.js` |
| 首条 LR@pc186 | ✅ +0x460≡HE（`bdb1a86a`）；q0=**`eaea758`**；链 **`ea56668`** | `helios_medusa_034_latest.json` |
| obj 布局 | ✅ **outbuf+0x458**：`[0]=eaea758_ptr`，`[8]=seed4`（`x8_head16`） | 同上 |
| 值关系 | ✅ **seed4 = LE32(ret_w0)**（`6aa8b1bd`↔`bdb1a86a`）；≡ `ea56668` `str w0,[obj+8]` | findings |
| 时基叶 | ✅ `eaea758`：once-flag + **bl 出 TEXT**（系统库时钟）；非 kh/url | `_capstone_034_timebase.txt` |
| 离线 stub | ✅ continue→0；inject 设备 seed→对拍；**无**派生对拍 | `helios_dig_bc_034_offline.json` |
| `sign_ios` | ❌ **不升 ①**；钉公式注释；默认仍 `os.urandom(4)` | `sign_ios.py` |

**硬结论**：

1. **设备公式已钉**：ADR@186 native blr → tramp `ea56668` → `eaea758()` → `str w0` 写入 **outbuf+0x460**；`seed4=LE32(时基返回)`。  
2. **仍是 ②**：时基是客户端时钟熵（与 `urandom` 同级），不是请求字段导出的确定性纯算；离线无法复现当拍 tick → **不升 ①**。  
3. 解释器 ADR `inject_seed` stub 可回放落点；`continue` 跳过 blr 则 +0x460 恒 0（坐实副作用位点）。

**下一刀**：hex32 叶 / Medusa CT；seed4 侧停止空转（公式已明、分类不变）。

产物：`hooks/helios_medusa_034.js` / `scripts/helios_medusa_034_capture.py` / `scripts/helios_dig_bc_034_offline.py` / `scripts/_capstone_034_timebase.py` / `artifacts/helios_medusa_034_*.json` / `helios_dig_bc_034_*.json` / `_capstone_034_timebase.txt`。

## 0.35 hex32 contig 克隆叶（2026-07-16 ~21:35）

| 项 | 结果 | 产物 |
|---|---|---|
| 钩点 | ✅ gen_c/d + eac1670 + setbin16 + 轻 RNG/memcpy；**禁** eaaa840 attach | `hooks/helios_medusa_035.js` |
| hex32 I/O | ✅ gen_c‖gen_d 各 ascii16；**d = c+0x10** contig；≡ setbin n=16 | `helios_medusa_035_latest.json` |
| 首见 32B ascii | ✅ memcpy32 @ **pc492**：`ea568b4→eaaaaa0`（BT `eaaaaf4`）从已填 src 克隆到 gen 缓冲 | summary `memcpy_match` |
| gen 位点 | ✅ gen_a@pc456 / gen_c@pc592 / gen_d@pc603；叶 vt=`eaaa840`（只读解析） | `gen_site_hits` |
| libc RNG | ❌ 窗内 `arc4random_buf(16)` **3 次均 ≠** hex32 | rng_hits |
| digOutbuf | ❌ hex32 **不在** dig outbuf（仅 heap） | x1_out_off=null |
| `sign_ios` | ❌ **不升 ①**；钉 clone 常量；默认仍 `os.urandom(16).hex()` | `sign_ios.py` |
| 分类表 | ✅ SIGN_PURE_IOS / 本表 seed4∥hex32 分行；seed4 维持 §0.34 | 本文件 + `SIGN_PURE_IOS.md` |

**硬结论**：

1. **I/O 链已钉**：预填 ascii32 → ADR@pc492 缓冲克隆（`ea568b4`/`eaaaaa0`）→ contig heap → gen_c/d setbin → AES-OFB key‖iv。  
2. **仍是 ②**：克隆叶只搬运用；预填源在观测窗内 **不是** 对拍的 libc RNG；形态≡客户端 nonce → 离线 **`os.urandom(16).hex()`**（e2e 已接受），**不升 ①**。  
3. seed4 侧维持 §0.34：`LE32(eaea758)` 设备公式 + 离线 urandom；本轮文档收口完成。

**下一刀**：hex32 **预填源**（clone 的 src 谁写的——VM 字节写 / 自定义 hex 编码）；或 Medusa CT；勿再空转 seed4。

产物：`hooks/helios_medusa_035.js` / `scripts/helios_medusa_035_capture.py` / `scripts/_capstone_035_hex32.py` / `artifacts/helios_medusa_035_*.json` / `helios_hex32_035_static.json` / `_capstone_035_hex32.txt`。

## 0.36 hex32 预填源：eaea450→eaea304（2026-07-16 ~21:45）

| 项 | 结果 | 产物 |
|---|---|---|
| 钩点 | ✅ §0.35 基线 + `prefill_leaf_hits` / `clone_memcpy32`；**禁** 禁区 VA | `hooks/helios_medusa_036.js` |
| 预填 ptr | ✅ clone memcpy32 **src** 已填 ascii32（例 `0x2801958c0`） | `helios_medusa_036_latest.json` |
| 写者叶 | ✅ **pre-clone** `eaea450`@pc278/362 + `eaea4a8`@pc299/420 → core `eaea304` | `prefill_leaf_hits` |
| clone | ✅ pc492 `ea568b4→eaaaaa0` 仅搬运；src 克隆前已就绪 | `clone_memcpy32` |
| libc RNG | ❌ 本轮窗内 **0-hit**（§0.35 亦不对拍） | rng_hits |
| 静态 | ✅ `eaea304` table idx + alloc；`eaea450` lazy init | `_capstone_036_prefill.txt` |
| `sign_ios` | ❌ **不升 ①**；钉 prefill 叶常量；默认仍 `urandom(16).hex()` | `sign_ios.py` |

**硬结论**：

1. **预填源已钉**：hex32 ascii32 在 **pc492 克隆前** 由 `eaea450→eaea304` builder 写入 heap；clone 叶只做 memcpy32 搬运（§0.35 链补全）。  
2. **仍是 ②**：builder 走 VM 表索引 + 堆分配（Capstone 可见 `ubfx` + `bl` alloc），非 kh/url 导出；离线无法复现当拍堆内容 → **`os.urandom(16).hex()`**，**不升 ①**。  
3. seed4 维持 §0.34 收口；本轮停止 hex32/seed4 空转。

**下一刀**：Medusa CT 写出点；或 dig BC 离线 builder（长周期）；勿刷业务 e2e。

产物：`hooks/helios_medusa_036.js` / `scripts/helios_medusa_036_capture.py` / `scripts/_capstone_036_prefill.py` / `scripts/helios_hex32_036_offline.py` / `artifacts/helios_medusa_036_*.json` / `helios_hex32_036_static.json` / `_capstone_036_prefill.txt`。

## 0.36 hex32 预填源：eaea450→eaea304（2026-07-16 ~21:45）

| 项 | 结果 | 产物 |
|---|---|---|
| 钩点 | ✅ §0.35 基线 + `prefill_leaf_hits` / `clone_memcpy32`；**禁** 禁区 VA | `hooks/helios_medusa_036.js` |
| 预填 ptr | ✅ clone memcpy32 **src** 已含完整 ascii32（例 `7b870369…`） | `helios_medusa_036_latest.json` |
| 写者叶 | ✅ **pre-clone** `eaea450`@pc278/362 + `eaea4a8`@pc299/420（→`eaea304` core） | `prefill_leaf_hits` |
| clone | ✅ pc492 `ea568b4→eaaaaa0` 仅搬运；src 在 clone 前已就绪 | `clone_memcpy32` |
| libc RNG | ❌ 本轮窗内 **0** 次 8/16B 采样（§0.35 亦不对拍） | rng_hits |
| 静态 | ✅ `eaea304` table idx+alloc；`eaea450` lazy init | `_capstone_036_prefill.txt` |
| `sign_ios` | ❌ **不升 ①**；钉预填叶常量；默认仍 `os.urandom(16).hex()` | `sign_ios.py` |

**硬结论**：

1. **预填源已钉**：ascii32 由 **pre-clone** VM builder 叶 `eaea450→eaea304` 写入 heap；pc492 克隆叶只 copy，不生成。  
2. **仍是 ②**：builder 走 VM 表索引 + 堆分配（客户端熵），非 kh/url/请求字段导出；离线无法复现当拍字节 → **`os.urandom(16).hex()`**，**不升 ①**。  
3. seed4 维持 §0.34 收口；勿再空转 hex32/seed4。

**下一刀**：Medusa CT 写出点；或 dig BC 离线 builder（长周期）；勿刷业务 e2e。

产物：`hooks/helios_medusa_036.js` / `scripts/helios_medusa_036_capture.py` / `scripts/_capstone_036_prefill.py` / `scripts/helios_hex32_036_offline.py` / `artifacts/helios_medusa_036_*.json` / `helios_hex32_036_*.json` / `_capstone_036_prefill.txt`。

## 0.37 Medusa CT：首见 `ea55844` + 叶 `eaa70c0`（2026-07-16 ~23:05）

| 项 | 结果 | 产物 |
|---|---|---|
| 钩点 | ✅ report 后 **sync** 挂 `eaaad50`/`ea54a10`/`ea556c0`/`ea55844`；禁 libc memcpy / concat / `eaaadcc`（destroy） | `hooks/helios_medusa_037.js` |
| 时序 | ✅ `report→wrap(eaaad50)→var2@ea556e0→ea55844 ME→b64@eaca7bc` | `helios_medusa_037_20260716_230506.json` |
| wrap vs CT | ❌ `eaaad50` body len≈CT；**≠** wire CT（ham≈0.998） | 同上 |
| CT 首见 | ✅ **`0xea55844` data\*** = 完整 ME；此前 setbin/copy **0** CT head | 同上 |
| 中间叶 | ✅ §0.22：`eaa70c0` = pkcs7 append；**leaf≠wire CT**；禁再挂 memcpy | `medusa_ct_io_pair_clean.json` |
| 离线 | ❌ report↔CT 非固定 XOR / AES@key20 已证伪 | `medusa_ct_037_offline_diff.json` |
| `sign_ios` | ❌ **不升 ①**；钉 `MEDUSA_CT_FIRST_SIGHT_RVA`；维持 `urandom` | `sign_ios.py` |

**硬结论**：

1. **首见 VA=`0xea55844`**：enter 时已是 `hdr‖var‖0102‖CT‖T21`（blr→`eaca6b4` 只消费）。  
2. **叶 VA=`0xeaa70c0`**：pkcs7 中间体，**不是**线缆 CT；真变换在 leaf→ME 的 outer VM BC 内。  
3. **`eaaad50`=copy**：slot10→18；body≠CT。  
4. **② 收口**：无 leaf→CT 可复现公式 → `x_medusa_pure` 继续 `os.urandom(pkcs7_len(report))`；**停 CT VA 空转**。

**下一刀**：outer BC lift（长周期）或停；禁宽 memcpy / AES@key20 / 业务 e2e。

产物：`hooks/helios_medusa_037.js` / `scripts/helios_medusa_037_capture.py` / `artifacts/helios_medusa_037_20260716_230506.json` / `helios_medusa_037_findings_20260716.json` / `_capstone_037_ct_window.txt`。


## 0.38 短采验证：字段清单部分补齐（未升 ①）2026-07-16 ~22:58）

| 项 | 结果 | 产物 |
|---|---|---|
| 钩点 | ✅ §0.37 基线（`eaaad50`/`ea54a10`/`ea556c0`/`ea55844` + concat 族）原样复用，仅补 `ea556c0` 的 `fn_rva` + 补齐 3 个缺挂 concat 兄弟（`ea55784`/`ea557b4`/`ea557e4`）；禁 `eaaa840`/`eabf0a0`/`eacbe90`/`ea56668`/`eac1654`/Stalker | `hooks/medusa_ct_038_short_capture.js` |
| 连接 | ✅ 单 spawn 经 `systemagentd:27045`（`frida_conn.get_device`，未走 USB 27042） | `scripts/medusa_ct_038_short_capture.py` |
| 会话 | ✅ 单 spawn + 单 `sign_once`，全程 `elapsed=4.96s`（≤30s），头 e2e headers 正常（X-Ladon/X-Helios/X-Khronos/X-Medusa/X-Argus/X-Gorgon 均在） | `artifacts/medusa_ct_038_short_capture.json` |
| 字1 report | ✅ 已补齐：`len=533` + `head32` | `summary.1_report` |
| 字2 wrap_leave(ea54a10) | ❌ 本轮为空 | `summary.2_wrap_leave_ea54a10` |
| 字3 ea55844 data*/len/ME | ❌ 本轮为空 | `summary.3_ea55844_me` |
| 字4 窗内唯一 magic/native blr | ❌ 0 行（`hookLog` 仅 `eaaa7c4`，`sites={}`） | `summary.4_window_magic_blr` |
| 根因 | ✅ 定位：`attachGapHooks()` 经 `setImmediate` 延迟挂钩，但 `signOnce` RPC handler 在同一 GumJS loop 上同步阻塞到 objc 调用返回才会让出 loop；本轮 wrap/ea55844 均在钩安装前已执行完毕 | 已写入 `conclusion_zh` |
| `sign_ios` | ❌ **不动**；未证确定性复现 | `sign_ios.py` |

**硬结论**：

1. 本轮是合法的单 spawn/单签名短采，**非连接/注入失败**（故不是 blocker）；但因 `setImmediate` 延迟挂钩与 RPC 同步阻塞的时序冲突，短采字段清单 4 项中只补齐了字1（report）。
2. 这与 §0.37 hook 自带注释“`setTimeout(0)`避免 onEnter 死锁”自约束一致——同步挂钩有已知死锁风险，故本轮遵守单 spawn 约束，**不在本轮会话内重跑/改策略**。
3. **仍是 ②**：`x_medusa_pure` 未升级；`sign_ios.py` 保持 `os.urandom(pkcs7_len(report))` 随机合法实现不变。

**下一刀**（若后续回合）：把 `attachGapHooks()` 需要的钩改为在 `report_setbin` onEnter 内**同步** `Interceptor.attach`（代替 `setImmediate`），先离线/小样本验证无死锁后再单次上机短采（仍遵守单 spawn/≤30s/禁钩列表）。禁再用 `setImmediate` 延迟方案重试。

产物：`hooks/medusa_ct_038_short_capture.js` / `scripts/medusa_ct_038_short_capture.py` / `artifacts/medusa_ct_038_short_capture.json`。

---

## SECTION 0.47 — cipher BC 0x111682490 完整 I/O 结构(iter7,纯静态,无设备)

**收回历史误判**:x-medusa CT 可离线纯算(签名原则§3:客户端能生成⇒可逆)。此前"深指针图不可能"是把**外层 orig_x0(ea7c914 入口)**当成 cipher 输入了;真正的 cipher 输入是扁平结构体。

**关键 gap**:`sign_vm_interpreter_cipher.py` main() 加载 `BC_VA=0x11167C880`(外层编排 BC)而非 `BC_VA_CIPHER_SDK=0x111682490`(真 cipher BC)→ 故 role=outer_orchestrator、match16=false。

**cipher BC 0x111682490 静态结构**(probe_cipher_bc.py 解出,3072 words):
- 序言:`R29-=7488`(栈帧)+存 11 callee-saved 寄存器 → 编译后原生函数被 VM 化。
- opcode 直方图:LDR64×1217 / STR64×1094 / NESTED(op27)×469 / STR32×31 / LDRSW×28 / B.EQ×28 / ADDW×25 / ADD×109 …(17 种类型)。
- **输入上下文 = x5(R5)**:扁平结构体,读偏移 0..992(124 个 qword,8 字节对齐连续)。持有输入数据指针 + 输出槽指针。
- **R6 = *(R5+40)**:~5KB **只读**数据缓冲(payload/report 被加密体),586 次顺序读 offset 0..5016。
- **输出**:frame R29 内构建(1070 stores,帧 7488B),经 R5 上下文里的输出槽指针(R5+992/+392/… → R1/R2 store-base)写回。

**最小可捕获输入**(iter8 执行,替代递归图,单发不挂起):cipher 入口(0xea5afbc)读 `R5[0..1024]` + deref `*(R5+40)[0..5120]` + 帧返回输出 + 设备 x-medusa payload → 字节对拍。产物:`artifacts/cipher_io_map.json` / `probe_cipher_bc_CIPHER_SDK.json`。

**离线复现两条路**(择稳):(A) 改 interpreter 加载 BC_VA_CIPHER_SDK + 置 x5=captured R5 缓冲 → run → 读输出槽; (B) unicorn 2.1.4 map 解密二进制,x5=captured R5,PC=cipher 原生入口,让真 ARM64 handler 跑(免重写 469 nested)。

---

## SECTION 0.48 — x-medusa 离线复现 完整解法 + e2e 配方(iter7-20 合并交接)

### 结论:CT 可逆(签名原则§3),离线机器全就绪,gating=一次真实 report 捕获

### 1. wire 结构(实证)
`x-medusa = base64( hdr20 ‖ var2(2) ‖ 0102 ‖ CT ‖ T21 )`
- `hdr20 = LE32(khronos)×5 XOR MEDUSA_KS20` —— **rep_ok=True 实证**(brand_empty kh=1784191914 等)。
- payload = wire[24:];CT 从 wire[24] 起。

### 2. cipher = VMed 原生函数(BC 0x111682490,3072 words,17种opcode)
- VM 分派器 `eabf0a0`;wrapper `0xea5af60`(getFeatureHash 路)。
- **寄存器映射**(反汇编 eabf0a0 prologue):R4=x1(dispatcher arg,运行时帧)、R5=x2=**0x11465D500 静态表**、R6=x3=**0x11465D8F0 静态表**。
- **运行时输入 = R4 只读 4 偏移**:R4+0/+8/+16 = LDR64(3指针→report/key/nonce)、R4+24 = LDRSW(int32 len)。
- R5/R6 = 静态 schema+白盒常量表(field names"stream_count…" + 高熵密钥材料),**在二进制里,解释器 map_binary_slice 加载**。

### 3. 三个运行时输入的归属
- **key20 = `49ad6ace507947afc696cbb7b2f58b90437451fe`**:② 稳定,**运行时白盒KDF物化**(不在二进制,已采到,直接用)。
- **nonce**:每签 RNG,**我生成**。
- **report(~660B)**:设备②字段+khronos+params 序列化,**唯一需捕获/重建的 runtime buffer**。

### 4. 离线解释器(就绪,已验证)
- `sign_vm_interpreter_cipher.py`:cipher BC 零未知opcode(修了 op0c SIMD imm/op2b/op27-sub24)。
- `repro_model_test.py`:正确静态R5/R6+合成R4 → 1796步零未知,唯一发散=合成report不真实(真实report→R[1]≠0→跑到底出CT)。
- `repro_cipher_from_capture.py`:读捕获帧→重建mem→跑cipher→读输出。

### 5. e2e 配方(路A,~5分钟,需设备1次medusa签名)
1. attach warm app,双hook:`eabf0a0`过滤x0==(base+0x11682490)抓 **R4[0/8/16/24]+2级deref**(report/key/nonce/len);`0xeaca6b4`(b64,app自然路caller 0xea56b40)抓 **wire(=CT输出)**。
2. **用户做1次关注/点赞**(medusa只在敏感写签;普通浏览/idle不签;主动getFeatureHash会挂勿用)→ 拿配对 (R4真实输入, CT wire)。
3. 喂 repro_cipher_from_capture.py:R5=map(0x11465D500)/R6=map(0x11465D8F0)/R4=捕获值 → 跑 cipher BC → 输出 vs 捕获CT **字节对拍**。
4. 对拍通过后离线生成:重建report(②字段固定+khronos=当前时间+nonce=os.urandom)+key20② → 跑cipher出CT → 组wire(hdr20公式+var2+0102+CT+T21)→ base64 → x-medusa。
5. 单发一次真实请求带离线x-medusa验 response(**守§7:单发/间隔久/失败即停**)。

### 6. 僵尸提醒
早先1800s触发的getFeatureHash卡死,可能留僵尸线程空转重发cipher(caller恒0xea5afc0/onLeave不返回)。捕获前 kill app 冷启动清干净,或确认捕获的是用户动作触发的新鲜签名(caller可能在0xea56xxx app自然路)。
