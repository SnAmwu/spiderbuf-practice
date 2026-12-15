# SHIELD_SESSION_9_54 — shield 会话材料派生链（KS160 / v1 / v2 / trailer）

> 归属：projects/xiaohongshu_9_54（小红书 iOS 9.54 / build 9540813；主二进制 sha256 d50f4fe6…）
> 任务：Lead m04323（A–E）。离线静态 + unicorn；本文件不含设备动作。
> 结论一句话：**A 已闭合**（KS160 是静态 key 的 RC4 keystream，可纯算，跨会话/跨设备恒定）；**B 已闭合语义**（v1=请求毫秒时间戳、v2=每 launch 常量、trailer 由其拼装）；**D 已交付** pure/shield.py（36/36 逐字节）；**E 未解**仅 v2 的真实来源（LIVE 406 的剩余变量）。

## 0. 判级

| 项 | 结论 | 等级 |
|---|---|---|
| Δ KS160 来源 | 静态 72B UTF-8 key 的标准 RC4 keystream（identity KSA + PRGA），160/160 与真机一致 | A（静态+emu 双向+36/36 样本） |
| Δ raw 构造 | `raw = 8efe + BE16(len(build)) + PT160[2:160] XOR KS160[2:160]` | A |
| Δ PT160 布局 | 见 §1 | A（36/36 复算） |
| Δ v1 | 请求毫秒时间戳（LE64 @PT[142:150]），f2=low2(v1) | A（86+41 样本与 capture ts 吻合） |
| Δ v2 | 每 launch 常量（02:26 窗=1074，03:01 窗=1197），注入 PT[152:160] LE64 | B+（跨 launch 不同、来源未定） |
| Δ trailer | `v1[2:8] ‖ 08 08 ‖ v2(8B LE)` | A（按布局 36/36 复算） |
| Δ D 交付 | pure/shield.py + verify_shield_live.py，36/36 raw 对拍、shield=218/"XY" | A（本地） |
| Δ LIVE 406 | KS 已排除；剩余变量 = v2 或 x-mini/sid 组合 | 未解（等 Lead live 验收） |

## 1. 公式总览

```
KS160  = RC4_keystream(key = 72B UTF-8 静态 key, 160)      # 见 §2
PT160  = 布局见下表
raw162 = b"\x8e\xfe" + BE16(len(build)) + (PT160[2:160] XOR KS160[2:160])
shield = "XY" + base64_std_nopad(raw162)                   # 218 字符
```

PT160 布局（A 级，36/36 复算一致；字段偏移为 PT 内绝对偏移）：

| 偏移 | 内容 |
|---|---|
| 0..5 | `02 af fa ec 01`（appid 0xECFAAF02 LE32 + x3=1） |
| 5 | `0a` |
| 6 | len(build)=7 |
| 7..14 | build `9540813`（7B ASCII） |
| 14 | `24` |
| 15..51 | device_id（36B ASCII，含 UUID 连字符） |
| 51 | `10` |
| 52..68 | x5（16B，随机/设备材料） |
| 68,69 | `04`,`14` |
| 70..90 | x6（PT 内仅存 20B 切片）= SHA1(x5‖x7) 完整 40 字符 hexdigest 的前 20B（校验恒等式用完整 40 hex，非 [:20]） |
| 90,91 | `05`,`18` |
| 92..116 | x7 = r7(4B) ‖ SHA1(const44_ascii ‖ r7)[:20] |
| 116,117 | `06`,`16` |
| 118..140 | sid（22B 十进制 digits） |
| 140,141 | `07`,`08` |
| 142..150 | v1 LE64（请求毫秒时间戳） |
| 150,151 | `08`,`08` |
| 152..160 | v2 LE64（每 launch 常量） |

trailer（raw[146:162]）即 `v1[2:8] ‖ 08 08 ‖ v2`，f2（raw[144:146]）= low2(v1)；两者均由 v1/v2 决定，故 raw 尾部唯一依赖 v1（时间）与 v2（launch）。

## 2. A：KS160 派生链（A 级）

### 2.1 调用链（静态）

- core RC4 状态初始化：`0x10d799798 bl 0x10d796570`
  - x0 = ctx+0xe8（RC4 state 缓冲：i/j + S[256] 以 u32 存）
  - w1 = 0x48（key 长 72）
  - x2 = 0x114d1e770（key 缓冲，调用前已被 0x101b2fb78 原地解密）
- RC4 PRGA：`0x10d7997e4 bl 0x10d79612c`
  - x0 = 同 state、w1 = 0xa0（160）、x2 = 0x7e0000001180（PT160 buffer）、x3 = 0x7e0000001240（输出 160B）
- 0x10d796570 从 `__const`（0x115b9b5a0/b0、0x1155b1990/9a0、0x1156813d0/e0、0x115a6b3d0…）拷贝 256 项初始模板，再用 key 跑 identity KSA。
- 0x10d79612c 为 PRGA（8 次展开，swap + k=S[(S[i]+S[j])&0xff]，XOR 输出）。
- key 解密：0x101b2fb78（flag 0x114d1e378==1 守护，解密后置 0），16B 段字节 XOR（helper 0x101b2fa40 为逐字节变体）。

### 2.2 key 与会话无关（A 级）

- 解密后 key = 72B：`"逆向违法，即刻停止！Reverse engineering is illegal. Cease now!"`
  - hex：`e98086e59091e8bf9de6b395efbc8ce58db3e588bbe5819ce6ada2efbc815265766572736520656e67696e656572696e6720697320696c6c6567616c2e204365617365206e6f7721`
- 标准 RC4（identity KSA）用该 key 生成 keystream = 真机 KS160 **160/160** 全等（`_dbg_kc12.py`）。
- core hook 实测：pre_prga 入=PT160、post_prga 出=raw 流、ks=in^out，与隔离 KSA/PRGA 与标准 RC4 三方一致（`xyter_rc4_probe2.json`、`xyter_rc4_keystream_actual.json`）。
- 由此 KS160 不依赖 token / as.rnote 注册 / cfg blob；c12 41 条（36 好）跨样本恒定得解释。

### 2.3 raw 公式验证

36 条好配对：`raw[0:2]=8efe`、`raw[2:4]=BE16(len(build))`、`raw[4:162]=PT[2:160]^KS[2:160]`，逐字节 36/36（`xyter_ks160_formula_verify.json`、`_dbg_kc13/kc15.py`）。

## 3. B：v1/v2/trailer 语义

- **v1 = 请求毫秒时间戳**：02:26 窗 86 条 v1 ∈ {1794162282113…1794162298510}，与同窗 capture ts 吻合（差 <3s）；03:01 窗 c12 41 条 v1 ∈ {1794164478417…1794164522650}。f2 = low2(v1)。
- **v2 = 每 launch 常量**：02:26 窗全部=1074、03:01 窗全部=1197；跨 launch 不同 → 会话/launch 材料；在 emu 直跑 core 时该值由上下文/VM 状态给出（非 6 输入决定，task-31 已证）。
- trailer = `v1[2:8] ‖ 08 08 ‖ v2`，纯由 v1/v2 拼装（A 级公式；对象 36/36 复算）。

### 3.1 v1 静态来源链（B+，补充 2026-11-09 静态）

- core 内：`0x10d79b8b0` 写 `[x19+0x6a0] = 0x114d1e370`（全局缓存地址）；随后 `0x10d799f8c ldr x8,[x19,#0x6a0]; ldr x8,[x8]; str x8,[x19,#0x6a8]` → slot 0x6a8 = 全局值 = v1；两处 append（0x10d79a064 / 0x10d79a0b0，`w1=8, x2=[x19,#0x6a8], helper=[x19,#0x6c0]`）把 8B 写入 PT。
- 全局 0x114d1e370：setter `0x10d797514`、getter `0x10d797520`；全二进制 BL 扫描仅 4 个调用点：setter 0x10d779eac、0x10d77a398；getter 0x10d77a324、0x10d77a384。
- setter 0x10d77a398 位于 +reqAuthority 0x10d77a288 内：`bl 0x10d797520` 读缓存，与 sentinel `0x8000000000000000` 比较；为空时从全局 0x114d184b8 取对象、经 `0x1100e94a0` 转出 x0（毫秒时间量级），再 `bl 0x10d797514` 写入缓存。⇒ v1 = Swift 侧时间缓存（毫秒时间戳，B+；与 86+41 样本实测一致）。
- v2 未定位写点：PT[150:160] 在 append 处同样读 slot 0x6a8，静态未能解释 [142:150] 与 [152:160] 取值不同（可能中间被 VM/helper 改写 slot 或另一处写 PT）；待 dynamic 最小 oracle（hook 0x10d799f8c–0x10d79a0c4、slot 0x6a0/0x6a8 写点）或 live 变量试错。

## 4. C：as.rnote 注册管线（按需）

A 已证 KS 不依赖 as.rnote 响应；若 v2 被证实来自注册/启动响应，需要的是：
1. as.rnote register/cfg/profile/prb 纯算链（cfg 响应 10,464B 可解明文 config、register→gid、profile→u；见 docs/CFG_BLOB_9_54.md、artifacts/asrnote_corpus.jsonl）。
2. 从 launch 材料中定位 v2（候选：launch 计数、uptime 秒、启动随机数）。
3. 最小 dynamic oracle（若设备侧允许）：hook `0x10d799f8c–0x10d79a0c4`（v1/v2 序列化写点）与 `ctx+0x6a0/0x6a8` 写点，dump v1/v2 每 launch 值 + 来源寄存器/全局。

## 5. D：交付（pure/shield.py）

`pure/shield.py`（自包含：标准 Python 的 hashlib/hmac + struct，无 emu 依赖）：

```
RC4_KEY                 # 72B UTF-8 常量
rc4_keystream(n=160)    # 标准 RC4(identity KSA)
KS160                   # = rc4_keystream(160)
build_pt(device_id, build=b"9540813", x5=None, x6=None, x7=None, r7=None,
         sid_digits=None, v1_ms=None, v2=None) -> bytes(160)
build_raw(...) -> bytes(162)
build_shield(**kw) -> str(218)      # "XY"+b64(raw)
decode_shield(value) -> dict        # 反解 raw/PT/KS/字段
self_test()                          # 本地自检
```

- 验收：`_dbg_kc15.py` 用 c12 41 条（36 好）真机 v1/v2 重建 → **PURE SHIELD RAW MATCH 36/36**，shield len=218 且 `XY` 前缀；产物 `artifacts/devirt954/xyter_pure_shield_verify.json`。
- Live 验收脚本：`scripts/lane/verify_shield_live.py`
  - `python scripts\lane\verify_shield_live.py --dry-run`（默认；只构造打印，不发请求）
  - `python scripts\lane\verify_shield_live.py --send --variant 0`（pure shield v2=1197 + 合成 x-mini）
  - `--variant 1`（pure + zeros sid）、`--variant 2`（旧 xyter 实现对照）
  - 已知：variant 0/1 在退出阶段可能返回 exit code 1（合成 x-mini 的 emu 现场清理期打印 guest printf），**请求与 HTTP 结果在退出前完成**；以打印的 HTTP/xy-ter-str 为准。
  - 纪律：同请求同字节最多 3 次；默认只发 1 条。

## 6. E：未解/风险

1. **v2 来源**（唯一阻塞 LIVE 的未知）：每 launch 常量，静态常量表/6 输入都排除；候选 launch 计数/uptime/随机。需 dynamic 最小 oracle 或 live 试错变量（1074/1197/0/随机 组合）。
2. **LIVE 406 剩余假设**：若 v2 不是服务端可复算量，则服务端只校验结构/时间或交给风控；406 可能来自 x-mini 合成与旧 sid 的组合（而非 shield）。lead 的 live 验收 + x-mini/sid 矩阵可区分。
3. 跨会话/跨设备：KS 与 key 静态 → 跨设备通用；v1 逐请求；v2 每 launch，需采集或推导。
4. 已做：v1 静态来源链（§3.1，reqAuthority 时间缓存 + setter/getter + core slot 写入）；未做：v2 写点追踪（slot 0x6a0/0x6a8 或 PT 写点值级 hook，脚本 `_dbg_kc17.py` 可扩展）。

## 7. 产物与哈希

| 文件 | 说明 |
|---|---|
| `pure/shield.py` | D 交付（纯算 218） |
| `scripts/lane/verify_shield_live.py` | D 验收脚本（dry-run/--send） |
| `scripts/devirt/_dbg_kc1..kc15.py` | A 证据链脚本（容器/PRGA/调用链/解密/校验） |
| `artifacts/devirt954/xyter_ks160_exact.json` | key/KS160/公式/std_rc4_match |
| `artifacts/devirt954/xyter_pure_shield_verify.json` | 36/36 逐字节 |
| `artifacts/devirt954/xyter_rc4_probe2.json` | core hook 现场（pre_init/pre_prga/post_prga） |
| `artifacts/devirt954/xyter_rc4_keystream_actual.json` | 隔离 KSA/PRGA 输出 |
| `artifacts/devirt954/xyter_ks160_formula_verify.json` | 41 条公式验证（36 好） |

## 8. 复现命令

```powershell
$py = "F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe"
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\xiaohongshu_9_54
& $py -X utf8 scripts\devirt\_dbg_kc12.py     # KS160 与标准 RC4 160/160
& $py -X utf8 scripts\devirt\_dbg_kc15.py     # pure shield 36/36 + 218
& $py -X utf8 scripts\lane\verify_shield_live.py --dry-run
```

## 9. x7 tail 两变体（2026-11-09 18:30 Lead m04597，A/B 级）

### 9.1 现场问题（A 级数据）
- `x7 = r7(4B) || tail(20B)`；旧式 `tail = sha1(CONST44_ASCII || r7)[:20]`，其中 `CONST44_ASCII = b"RCQFjxiJjREgJtkZaFhBtMAUZe9mZlRB5XelAoxHE9Y="`（44 字符 ASCII，base64 decode = 32B `4424058f18898d112026d919685841b4c01465ef66665441e577a5028c4713d6`）。
- 全 artifacts 扫描（`scripts/devirt/verify_shield_variants.py`，5394 文件）：**1510 条 shield**。
  - `x6 == sha1(x5||x7)[:20]` 命中 **1510/1510** ⇒ PT 切分/decode 铁证。
  - C44 旧式命中 **404/1510**，且严格二分组（文件级 0 或 100%）：
    - 成立组（404 条，全部 02:26–14:41 早期捕获；同一 app 进程）：`ops10/hdr_140605` 93/93、`xyter/ra218_0226` 86/86、`urlproto_143604` 67/67、`urlproto2_143706` 61/61、`xyter/analysis_c9_0244` 48/48、`ops10/likecap` 30/30、`xyter/ra218_session2` 8/8、`mua954/t30_session2` 8/8、`ops10/replay_captured_result` 1、`devirt954/xyter_pure_shield_verify` 1、`login_gold/vfc_pure` 1。
    - 不成立组（0 命中，全部 15:34+ 新 launch 与 18:26 gold）：`addacct3_154243` 84、`addacct2_153745` 80、`addacct3_154148` 79、`tapacc_154712` 79、`addacct2_153614` 79、`addacct2_153926` 78、`addacct3_154955` 78、`authapi_154503` 78、`addacct2_154036` 77、`addacct_153418` 77、`addacct_153512` 77、`addcall_154550` 77、`swacc_session_153320` 77、`swacc_session_153219` 72、`curstate_150720` 11、`urlproto_after_login` 1、`login_gold/login_chain` 2。
- 跨组材料：device_id 全同 `A4A86D77-FD4E-42AA-B450-E286166ABF79`；v2（PT[152:160] LE64）逐 launch 不同（hdr14=-2050、ra218=1074、addacct3=-1782、gold=-218）；r7 非纯随机（同文件末字节近常量、组间不同、≠v1 高低 32b）。
- 候选式否定（A 级）：kc33/kc40/kc42/kc44 —— gold 与 late 组对 {r7,x5,x6,sid,v1,v2,dev,build,C44a,C44b,f2} 1–4 段全排列 sha1/sha256[:20]/hmac-sha1 全部 0 命中；旧式在 early 组 93/93 复现（kc44 sanity）。

### 9.2 静态定位（A/B 级）
- **core 只做拼接，不算 hash**：core 0x10d79752c dummy 全程无 SHA1 IV/K 表读命中；BL 仅 libc++ 系 + RC4 init/PRGA + base64 编码器 0x10d78f294。
- x5/x6/x7 由 +reqAuthority（Swift 实现体 0x10d77a288）生成并作为 std::string 输入传入 core：
  - core 唯一调用点 **0x10d77ad8c `bl 0x10d79752c`**；ABI：w0=2；x1=[x29-0xe0]；x2=w26←[0x114d18000+0x508]；x3=w27←[sp+0xc0] tag；x4=sp+0x10；x5=sp+0x30；x6=sp+0xa0；x7=sp+0x120；x8=sp+0x150(sret)；[sp]=sp+0x80、[sp+8]=[sp+0x2c](-1)。
  - 输入组装：0x10d77aad4–0x10d77ad88 内 Swift→std::string 拷贝（0x10d77ab7c `cmp x8,#0x14` 20B、0x10d77ab94 w3=0x10 16B 等）。
- **app 内置 SHA1 实现**：K 表 0x1155c6b00（唯一 ADRP 引用 = 0x1014c80c0 NEON transform：ld1 载 4×4 K + sha1h/sha1c/sha1su0；另有标量实现 0x1014c7e00–0x1014c80b4）；IV 表 0x115a6b3c0 经 `ldr q0,[x14,#0x3c0]` 在 0x10d792d94 拷入，随后经 [0x1119cd000+0xed8] 间接调用 → app SHA1 init 包装。
- **SHA1 封装函数**：0x10d793158=ctx new（分配 0x138B）；0x10d7933d0=update（保存 w3/x2/w1；x2=data、w1=len、w3=0x40；ctx 缓冲在 ctx+0x40）；0x10d7933a8=final（x0=ctx，收尾后 free）；辅助 0x10d794434/0x10d7945c8。
- **reqAuthority 内 SHA1 站点**（0x10d77a5b4/0x10d77a5d4/0x10d77a62c/0x10d77a72c/0x10d77a78c）：先 `bl 0x10d793158` 建 ctx，`bl 0x10d7933d0(w1=[sp+0xc0], x2=sp+0xc4, w3=0x40)` update，再 0x10d794434/0x10d7945c8 + 0x10d7933a8 final；比较结果（w27==1）决定成功/错误路径。**该 SHA1 输入是 sp+0xc4 起、长度 [sp+0xc0] 的字节串**（B+：与 x6=sha1(x5||x7) 恒等式一致，疑似 x6 生成/校验；但具体是哪一项需动态确认）。
- **shield material 生成器**：0x10d77a4b0 `bl 0x10d781ad4`（x0=global ctx、x1=sp+0xc0 输出 union、x2=&std::string(sp+0x48) 输入）；输出 tag `[sp+0xc0]` 随后 switch（<6 走 SHA1 块，6/7/8 走 0x10d796d68/0x10d796e60/0x107c0a034 等），tag/module 语义未完全还原（B）。
- CONST44_ASCII 在 397MB 主二进制中 **0 命中**（不是静态常量，运行时生成/解密）——变体疑点实锤。

### 9.3 结论（B+）与字段级判定
- 两变体的差异不在 x5/x6 关系（恒 1510/1510），而在 **x7 tail 的 keyed-hash 钥匙 K**：早期进程 K = CONST44_ASCII（其本身=base64(32B)）；15:34+ 每次新 launch 与 gold 的 K 不同（每进程/每 launch 生成，非静态常量、非纯 device 字段派生——已用例式空间否定）。
- 可纯算部分：x5(random16,可本地生成)、x6=sha1(x5||x7)[:20]（100% 可复算）、x7 前缀 r7（4B 来自运行时，语义未定）、tail=sha1(K||r7)[:20]（K 未知）。
- **必须动态取的字段**：K（per-launch，一次 hook 即可拿到，之后 pure 可算）；v2（每 launch 常量）；r7 的生成源（若是弱随机/时间派生可纯算）。
- 纯算交付已就绪：`pure/shield.py` 新增 `derive_x7(r7, key=None)` 与 `build_pt(..., x7_key=None)`/`build_raw`/`build_shield` 透传。给定 K 后 late/gold 变体与 early 变体一样可 100% 纯算（结构 1510/1510 证明）。

### 9.4 最小动态 hook 方案（字段级，Lead 安排窗口）
目标：一次请求内抓全 (x5,x6,x7,K,v2,sid)，之后本机纯算任意新请求。

1. **hook core 0x10d79752c onEnter**（最稳，直接拿输入）：
   - 读 x1..x7 = 7 个 std::string（libc++ 布局：`b0&1` → long: `[ptr]=data,[ptr+8]=size`；短串 data=ptr+1、size=b0>>1，注意 x1 是 [x29-0xe0] 的临时对象）。
   - 记录 x2/w3、x8(sret std::string 后续 onLeave 取输出)、[sp]、[sp+8]。
   - 输出 hex → 直接得到 x5/x6/x7(含 tail)/sid 等，用于确认字段。
2. **hook SHA1 update 0x10d7933d0 onEnter**：x1=len、x2=data、x3=ctx；dump `[*x2, x1]`。若 len=48 且前 44B 为可打印 ASCII → **K 即该 44B**（与 CONST44 同类）；记录每次调用。
3. **hook SHA1 final 0x10d7933a8 onEnter/onLeave**：必要时 dump 20B 比较结果。
4. **hook shieldgen 0x10d77a4b0 onEnter/onLeave**（原函数 0x10d781ad4）：x1=输出 union、x2=&std::string 输入；onLeave dump tag 与 union 区域。
5. 辅助：hook `arc4random_buf`/`SecRandomCopyBytes`（K 若是 32B 随机生成）；hook reqAuthority 入口 0x10d77a288 记录 headers dict（可用 objc 字典序列化）以关联 session 状态。
- 采样纪律：单请求 1 次、同字节 ≤3 次；hook 只读内存不改状态。
- 拿到 K 后：`pure/shield.py` 传 `x7_key=K`（ASCII/bytes），配合与真机相同的 v1/v2/r7/sid 生成 shield → live check_code 验证 200。

### 9.5 复现命令
```powershell
$py = "F:\ProBlemObjectSet\ios_reverser_opus\.venv\Scripts\python.exe"
cd F:\ProBlemObjectSet\ios_reverser_opus\projects\xiaohongshu_9_54
& $py -X utf8 scripts\devirt\verify_shield_variants.py              # 1510 条分组：C44 404 / x6 1510
& $py -X utf8 scripts\devirt\verify_shield_variants.py --key-hex 4424058f18898d112026d919685841b4c01465ef66665441e577a5028c4713d6
& $py -X utf8 pure\shield.py                                       # self_test
```

### 9.6 产物
- `pure/shield.py`（`derive_x7(r7,key)`、`build_*` 的 `x7_key`）
- `scripts/devirt/verify_shield_variants.py`（分组/候选 key 验证）
- `scripts/devirt/_dbg_kc41/42/43/44/45/46.py`（分组统计、材料对比、广搜、SHA1 段与 core 调用点反汇编）
- `artifacts/devirt954/kc45_sha1seg.txt`、`kc46_corecall.txt`（反汇编证据）


## 9.7 K 来源静态溯源（Lead m04933，2026-11-09 19:2x，B 级收口）

结论（字段级，四选一）：**K 来源 = 本地生成**。x7 = material[44:48] || sha1(material[0:48])[:20]，其中 material 由 shieldgen `0x10d781ad4` 依据「headers 序列化字符串 + 惰性单例状态」产出；early 进程的 material[0:44] 恰为 `CONST44_ASCII`（即 404 条成立组），late/gold launch 的 material 不同（K 不同）。不是静态常量（二进制查无 CONST44 原文）、不是 token96 派生（Lead 已否证）、不是服务端下发透传（late/gold 抓包子串 0/1110）。

### A 级新增否定
| 实验 | 结果 | 产物 |
|---|---|---|
| 布局反转（tail 在前 20B、r7 在后 4B） | late 0/84、gold 0/2；early 93/93 仅 std 式 | `_dbg_kc51.py` |
| late/gold 抓包 44 字符 base64 候选当 K | 1110 候选 × 34 样本：sha1(K_ascii/K_bytes‖r7) 全 0 | `_dbg_kc53.py` |
| 随机 API 全链（符号→GOT 槽→stub→BL） | shield 路径内无 SecRandomCopyBytes/arc4random_buf；app 区唯一 _arc4random 调用 0x10d7728f4 为随机挑选元素 | `_dbg_kc49/50/50b.py` |
| shieldgen 入口段 BL | 0x10d781ad4 前 0x6000 仅 operator new/memcpy 类 | `_dbg_kc48.py` |

### 生成链锚点（反汇编）
1. core 调用点 **0x10d77ad8c `bl 0x10d79752c`**：w0=2；x1=[x29-0xe0]；x2=w26=[0x114d18000+0x508] 解引用 int；x3=w27（SHA1 校验 0/1）；x4=sp+0x10、x5=sp+0x30、x6=sp+0xa0、x7=sp+0x120（std::string 栈对象）；x8=sp+0x150（sret）；[sp]=sp+0x80；[sp+8]=[sp+0x2c]。
2. material 生成器 **0x10d781ad4**（全库唯一 caller 0x10d77a4b0）：x0=惰性单例（0x10d77a490 `adrp 0x114d18000; ldr x8,[x8,#0x4d0]`、x9=0xF9AE5580 负偏移、`ldr x0,[x8,x9]`）；x1=sp+0xc0（输出 union，tag@sp+0xc0）；x2=sp+0x48（输入 std::string，来源 0x10d77a464 拷贝构造自 sp+0x60，sp+0x60 由 0x10d77a408 `bl 0x101b1bb88` 从 x20=headers 序列化生成）。
3. tag<6 校验路径（0x10d77a598）：SHA1 update 输入 sp+0xc4、长度 [sp+0xc0]、w3=0x40（PC 0x10d77a5d0）；final 0x10d7933a8；0x10d794434/0x10d7945c8 判定 w27；成功后 0x10d77a778 `ldr q0,[sp,#0x150]; str q0,[sp,#0x30]`（material 内容→x5 槽）→ 0x10d77ad8c 调 core。
4. 推论：x7 = material[44:48]（r7）‖ sha1(material[0:48])，early material[0:44]=CONST44_ASCII；x5=material 的 16B 区（与实测 x5 一致）。K 差异 = 不同 launch 的 material 差异。

### 最小动态 hook（Lead 安排窗口后可 5 分钟内闭合）
1. hook **0x10d77ad8c**：dump x4/x5/x6/x7 std::string（SSO ptr@+0、len@+8）与返回后 x8=sp+0x150、[sp]、[sp+8] → 直接得 K 与 r7。
2. hook **0x10d77a4b0**：dump 输入 x2=sp+0x48 string 字节、输出 union（tag@sp+0xc0、payload@sp+0xc4，长度=tag）→ material 前 44B 即 K。
3. hook **0x10d7933d0**（SHA1 update）dump w1/x2 字节；**0x10d7933a8**（final）dump ctx+0x40 20B 结果。
4. 两次不同 launch 抓 K + 输入串：若 K=f(headers-string)，即可离线纯算，不必再动态。

### 验收口径
- 拿到 K 后：`pure/shield.py derive_x7(r7, key=K)` + `scripts/devirt/verify_shield_variants.py --key-ascii/--key-b64` 对 late 84 + gold 2 逐字节 100%；随后 Lead live check_code 200。
- 未拿 K 前：静态算法=shieldgen 0x10d781ad4 解包（>0x6000 体量，入口无哈希/随机 BL，疑数据驱动解包+间接调用）——继续静态啃；若时间盒内无果，本 §9.7 即字段级收口。

## 9.8 合成设备 token96 新证据与 K=f(token) 判别（2026-11-09 19:20）

### 9.8.1 新现场证据（Lead m05104，A 级）

1) 合成设备（as.rnote `cfg/register/profile` 全 200，gid/u 新）打 `POST /api/sns/v1/user/activate`（无 shield）→ **HTTP 406 + 响应头 `xy-ter-str` = 128 字符 base64 = 96B token**（与真机 token `tEuHBxpz…` 同族）。完整 token 落 `artifacts/asrnote/devA_mint.json`（含 device_id/idfv/gid/u）。
2) 待验证假设：**K = f(96B token)**。动机：服务端要能校验 `tail == sha1(K‖r7)[:20]`，K 若为纯本地随机值服务端无法复现；token 是服务端下发、双方共享的材料。
3) 与既有静态证据一致：K=C44 在 02:26/14:06 两窗口（跨 ≥11.5h）一致 ⇒ K 绑定**长生命周期会话材料**而非每进程随机；15:34+ 与 gold 换会话材料 ⇒ 与 token 下发/换发同步。

### 9.8.2 K 的静态落点（A/B 级，地址可复核）

| 项 | 地址/证据 | 级别 |
|---|---|---|
| material 单例持有槽 | `0x115326220`（`ldr x27,[x26,#0x220]` @0x10d7798b8；清零点 `str xzr,[x26,#0x220]` @0x10d7798c8；并见 0x115326218 锁、0x1153261e0/0x115326208/0x115326238） | A |
| 单例读取（reqAuthority） | 0x10d77a490 `adrp x8,#0x114d18000; ldr x8,[x8,#0x4d0]`；x9=0xFFFFFFFFF9AF5580(-0x650AA80)；0x10d77a4a0 `ldr x0,[x8,x9]`；x0==0 → 跳过 shieldgen | A |
| material 生成器 | `0x10d781ad4(x0=单例, x1=sp+0xc0 输出 union, x2=sp+0x48 输入 std::string)`，全库唯一 caller = 0x10d77a4b0 | A |
| 生成器输入串来源 | 0x10d77a404 `add x8,sp,#0x60; bl 0x107c749b4`(→0x101b1bb88)；0x10d77a464 `add x0,sp,#0x48; add x1,sp,#0x60; bl 0x10fbab74c`（std::string 拷贝构造）；0x101b1bb88 = Swift/ObjC 对象→字符串序列化（内部 `bl 0x10323f9d8`、错误常量 0x115bb2af0），**输入串不是直接取自 headers 原名值，而是某对象的 JSON 序列化** | A |
| 生成器返回值 | emu 下保护：0x10d781ad4 前 0x6000 仅 operator new/memcpy 类 BL；singleton==0 时 22 块即返回 0 | B+ |
| 二进制字符串面 | `xy_sc_sh_tk` / `xy-ter-str` 在 __TEXT/__RODATA **0 命中**（kc66：只有 xy_scroll_guide_* 等干扰、x-mini 头名表 @0x11633b9f4）；keychain 字符串散在 TMSBeacon 等 SDK 区，非 shield 路径 | A |

### 9.8.3 已排除的 K 形态（A 级 falsification）

| 假设 | 实验 | 结果 |
|---|---|---|
| K=token96 的直接哈希/切片/HMAC/PBKDF2/拼接 | solve_K_from_pair.py 988 候选（见 9.8.4）；kc61/kc62 对 720 个抓包 128 字符串全变体 | 0 hit（且当前无 (token,shield) 同会话配对） |
| K 在 late/gold 抓包字符串中 | kc53：29 文件 1110 个 44 字符候选 × 34 样本 | 0 hit |
| K 是二进制静态 32B 常量 | kc60b：按 manifest 实段全扫 8B 对齐 | 0 hit |
| x7 是布局反转（tail 前置） | kc51：84 late + 2 gold 的 7 种反转组合 | 0 hit |
| K 由随机 API 在 shield 路径生成 | kc49/kc50：全部随机 API BL 点定位（shield 路径内 0 个；app 区唯一 _arc4random @0x10d7728f4 是随机选取索引） | 排除 |

### 9.8.4 已备工具：`scripts/devirt/solve_K_from_pair.py`

输入一条 `(token128, shield218)` 同会话配对，自动 decode 得 r7/tail/did/sid，测试 **988 个 f 候选**：
- `sha256/sha1/sha512/sha384(TB/A)` 的 raw/hex/b64/b64u/nopad；
- TB（token b64 解码 96B）32B 逐字节滑窗 raw/b64/hex；A（token ASCII）32 字符窗；
- `HMAC(key∈{TB,A,C44,did,sid}, msg∈{TB,A,r7,shield,x-mini,xy-ter-str,空})` sha1/sha256；
- `PBKDF2(TB, salt∈{空,C44,did,sid}, iters 1/2/1000)`；
- `TB+r7 / r7+TB / A+r7 / did±TB / C44+TB` 等拼接哈希。

判定：`sha1(Kb‖r7)==tail` 或 `hmac(Kb,r7)==tail`。无命中打印扩展提示（AES/RC4/白盒/服务端私钥派生）。
用法：`python scripts/devirt/solve_K_from_pair.py --token <128 chars> --shield <218 chars>`。已用「合成 token + gold shield（错配）」冒烟：988 候选 0 hit（预期）。

### 9.8.5 判别实验（live，供 Lead 执行；每次只动一项，gold 22 头重放）

- E1（基线）：gold x5/x6/x7 原样，仅刷新 v1 → 已知 200。
- **E2**：gold x5 原样，x7 换「随机 r7 + sha1(C44_ASCII‖r7)[:20]」，x6=sha1(x5‖x7)，v1 刷新：
  - 200 ⇒ 服务端**不校验 tail**，只校验 x6 自洽 + x5 绑定 ⇒ 406 主因是 x5（pure 随机 x5 被服务端绑定）。
  - 406 ⇒ tail 被服务端校验 ⇒ K 必须服务端可算 ⇒ 强支持 K=f(token)，用 9.8.4 工具配配对求解。
- E3：gold x7/tail 原样，x5 换随机 16B、x6 重算 → 406 则 x5 绑定成立；200 则不校验 x5。
- E4（E2=200 分支）：枚举 token→x5 候选（b64 解码 96B 的 16B 滑窗、sha256 切片、device_id/sid 派生），命中即闭环。
- E5（E2=406 分支）：用 406 响应 token + 同会话 shield 配对喂 9.8.4；不命中再扩展 AES/RC4/白盒/服务端私钥派生。

已落地为可执行变体（自测通过）：python scripts\lane\verify_shield_live.py --send --variant 3（E2）、--variant 4（E3）、--variant 5（E4）；--dry-run 先看 shield 字符串。构造自检：E2 = gold x5 + 随机 r7 + sha1(C44||r7) tail（x6 重算），E3 = gold x7 原样 + 随机 x5，E4 = gold x5 + 全随机 x7；三者 x6 自洽 100%（decode 验证）。
### 9.8.6 动态最小 hook 方案（若静态不可闭合）

优先级从高到低：
1) **对 0x115326220 下写监视**（谁写这个 material 单例句柄，谁就是材料源头；Swift 全局赋值，可能经 `objc_storeStrong`/`swift_assign` 帮助函数，watchpoint 一次即可抓到）；
2) `0x10d77ad8c`（core 调用点）断点，dump `x1..x7` 指向的 std::string（含 x5/x6/x7 原始字节）+ `x3` tag；
3) `0x10d77a4b0` 断点，dump 输入 `x2` 指向的 std::string（shieldgen 输入 JSON）与输出 union（`[x1]` tag、payload）。**2026-11-09 实测修正**：直接 hook `0x10d781ad4` 头 82 次调用，输入 `x2`=URL path（67 种），输出 union `tag_u32=1`、payload 恒 1B `'t'`，x0 单例 0x282555aa0 → 该函数是 per-URL material 选择器（返回类型 `'t'`），**不是 44B K 载体**；K 疑由其他调用/缓存路径生成（见 9.8.7 备注）。
4) `0x10d793158/0x10d7933d0/0x10d7933a8`：dump SHA1 ctx、update 输入字节、final 20B 输出（若 tail 是 reqAuthority 内算的）；
5) 同步抓一条同会话 406 响应 token96（xy-ter-str）→ 直接喂 9.8.4。

### 9.8.7 小结（字段级）

- **x5**：16B，来源=reqAuthority 运行时生成/传入（core 只拼接，core 内不调随机/哈希）；服务端是否绑定待 E2/E3。
- **x6**：`sha1(x5‖x7)` 完整 40 字符 hexdigest（PT 内只存其前 20B 切片），1510/1510 恒等（与 K 无关）。
- **x7**：`r7(4B)‖tail(20B)`；tail=sha1(K‖r7)[:20]（keyed-SHA1，early K=CONST44 44 字符，late K 未知）。
- **K**：A 级证据=绑长生命周期会话材料（≥11.5h 不变，换 launch/token 变）；已排除静态常量/token96 直接派生/抓包透传/随机 API 现场生成；**2026-11-09 19:21 真机实捕成功**：K=`8qPmfU8VyZsAxYuucon0Gx/m7c9ZhCQLB0bsiQIYssc=`（44 字符，14/14 `sha1(K‖r7)[:20]==x7[4:24]`；产物 artifacts/kcap/K_verified_20261109_192112.json sha dfdc2706…）。生成点曾被假定为 `0x10d781ad4`（单例 + 输入 JSON 串），但 2026-11-09 19:26 实测该函数是 per-URL material 选择器（输出 tag=1/'t'，非 K）→ **K 生成点待复核**（下一步：K 为 44B base64，疑先由某函数产 32B 再 b64；需 hook b64 encoder 32B 输入或 K 的首次写入点）。


## §10 K 构造定位（Lead m05262，2026-11-09 20:0x）

### §10.1 动态证据（Lead kcap6，已复核）
- 运行时 slide=0x29F0000（k6_ready base=0x1029F0000）；k6_hooked 四函数映射回 binary VA：
  SHA1 init 0x110170108→0x10D780108、update 0x110170438→0x10D780438、final 0x110170DFC→0x10D780DFC、core 0x11018752C→0x10D79752C。
- k6_kcand 的 `lr=0x11016aa3c` → **binary VA 0x10D77AA3C**（与 reqAuthority 内部 tail 计算的第一次 SHA1 update 返回点完全吻合，见 §10.2）。
- 同次 SHA1 第二次 update（lr 0x11016aa4c→0x10D77AA4C）输入 4B = r7（如 c6cc406d）；final 输出 20B digest；随后 x7 = r7(4B)||sha1(K||r7)[:20]。
- `artifacts/kcap/K_verified_20261109_192112.json`：14 对 (x5/x6/x7/K/r7)，`sha1_ok=true` 全部成立 → tail=sha1(K_ascii‖r7) 公式 14/14 复核。
- kcap6 当前 K = `8qPmfU8VyZsAxYuucon0Gx/m7c9ZhCQLB0bsiQIYssc=`（len 44，ptr 0x2825ce100）；早期 K = `RCQFjxiJjREgJtkZaFhBtMAUZe9mZlRB5XelAoxHE9Y=`。

### §10.2 K 字符串的静态构造链（A 级，反汇编锚点）
reqAuthority 0x10D77A288 内，tail 计算前（0x10D77A988–0x10D77A99C）：
- `0x10D77A988 ldr w8,[sp,#0xc0]; cmp w8,#1; b.lt 0x10D77ACC4` —— 仅当 shieldgen 输出 union（tag 在 sp+0xc0）tag≥1 才进入 K 分支。
- `0x10D77A994 add x8,sp,#0x150; mov x0,x25; bl 0x107C749B4`（trampoline → **0x101B1BB88**，x8=sret）——把 NSString 对象 x25 转成 std::string 写入 sp+0x150（libc++ long：ptr@[sp+0x150]、len@[sp+0x158]、flag@[sp+0x167]）；该 std::string 就是 K ascii（44 字节）。
- 0x101B1BB88 语义（A 级，伪代码）：`guard x0 isKindOfClass:NSString` → `nsdata = [x0 dataUsingEncoding:4]`（4=NSUTF8StringEncoding）→ `guard nsdata isKindOfClass:NSData` → `len=[nsdata length]`、`ptr=[nsdata bytes]` → `std::string(ptr,len)`（0x10323F9D8）。失败走 Swift fatal error 0x102641628（常量串 0x115BB2AF0）。
  - 证据（选择器/类全部解析）：`0x113597188`（bind）= `_OBJC_CLASS_$_NSString`；`0x113597178` = `_OBJC_CLASS_$_NSData`；选择器字符串：`class`@0x116B78D40、`bytes`@0x116B44C61、`dataUsingEncoding:`@0x116BDAA7B、`isKindOfClass:`@0x116D7AD10、`length`@0x116DB5F38。
  - helper 解析：0x107D9CCD8=_objc_retain、0x107D9CCDC=_objc_retainAutorelease、0x107D9CCE4=_objc_retainAutoreleasedReturnValue、0x107D9CCD0=_objc_release；0x10323F9D8=std::string(ptr,len) 构造（len≤0x16 SSO，否则 malloc+memcpy，尾部 NUL）。
- **结论：K 是 NSString（44 字符 base64 文本）**，不是 reqAuthority 内部算出的 hash/随机数；K32 = base64_decode(K_ascii)。

### §10.3 K 对象来源（B+，与 shieldgen 同源）
- 分支门槛是 shieldgen 输出 union tag≥1（0x10D77A988），说明 K 由 material engine 0x10D781AD4 的返回材料驱动。
- x25 的来源：0x10D77A90C `bl 0x107C74A20`（trampoline → 0x101B1DFB8，Swift lazy-global accessor：`swift_once` 风格，x0=全局 0x114D184D0 解引用，x1=&栈上 key 描述符 sp+0x120）；随后 0x10D77A910/0x10D77A920 两次 `ldr x0,[x8,#0x28]; objc_retain` 取出对象（x24/x25）。
- lazy 全局状态区：0x1153261C8–0x115326240（含 0x115326220 单例槽；0x11532623C ready flag、0x115326240 计数器），与 §9.7 的 0x115326220 一致。
- 全二进制随机 API 调用点（kc49/kc50 已全扫）：_SecRandomCopyBytes 仅 0x10AAA2A44、_arc4random_buf 仅 0x10CC917D8、app 区 _arc4random 仅 0x10D7728F4（取模随机索引）——**reqAuthority/shieldgen/K 链内没有任何随机 API 调用**。
- Lead 已否证 K = f(token96) 常见派生（b64/sha 切片/HMAC/PBKDF2 等 988 候选 0 命中，见 solve_K_from_pair.py）；且同一 token96 跨 launch 的 K 不同 ⇒ K 是 launch 会话材料（随 launch 刷新）。
- 结合「15:34+ 与早期 K 不同、同一进程内恒定」「服务端仍能校验 x7 tail（live 200/406 对照，E2 待判）」⇒ K 来自服务端可复算的 launch 材料（server 下发/可推导），而非纯本地随机；最可能由 engine 从 server 材料（cfg/register/activate 下发）派生后以 base64 NSString 暴露。

### §10.4 判定（字段级）
| 项 | 判定 | 证据等级 |
|---|---|---|
| K 表示形态 | 44 字符 base64 文本（NSString→std::string UTF-8） | A |
| K32（b64 解码） | f2a3e67d4f15c99b00c58bae7289f41b1fe6edcf5984240b0746ec890218b2c7（当前 launch）；早期 4424058f18898d112026d919685841b4c01465ef66665441e577a5028c4713d6 | A |
| K 生成点 | reqAuthority 0x10D77A994（0x101B1BB88 序列化）；对象 x25 来自 engine 材料路径 0x10D77A90C | A/B+ |
| 是否本地随机 | 否（路径内无随机 API；跨 launch 由 server 材料驱动） | B+ |
| 是否 token96 直接派生 | 否（988 候选 0 命中；同 token 跨 launch K 不同） | A（Lead）|
| 是否静态常量/抓包透传 | 否（K32 全 artifacts 0 命中；二进制静态 32B 段扫 0 命中） | A |
| 离线纯算条件 | 需要 engine 材料（shieldgen 输入链）或一次动态 K 抓取 | 未解 |

### §10.5 下一步（最小动态 hook，一次窗口即可闭环）
1) **最优**：hook `0x101B1BB88` 入口（x0=NSString K，x8=sret）——读 x0 的 UTF8String/长度即得 K ascii（一行命令级）。
2) 备选：hook `0x10D77A994`（x0=x25）；或 hook `0x10D77A90C` 看 engine lazy 全局返回对象；或 hook `0x10D781AD4` 返回 union。
3) 拿到 K ascii 后：`K32=base64decode(K)`；用 `scripts/devirt/solve_K_from_pair.py --token <128> --shield <218>` 或直接 `tail==sha1(K_ascii||r7)[:20]` 逐字节验证；pure/shield.py 已支持 `build_shield(..., x7_key=K)`（derive_x7(r7,key)）。
4) 若 K 与 token96 绑定（拿到配对后 solve 工具 5 分钟出公式）；若 K 只与 launch 材料绑定，则把 K 作为「会话材料输入项」标注，服务端可复算路径 = as.rnote 材料→engine→K。

### §10.6 产物
- `artifacts/devirt954/kc71_serializer.txt`（0x101B1BB88 + 0x10323F9D8 + reqAuthority tail 反汇编）
- `artifacts/devirt954/kc73_helpers.txt`（helper stub 表）
- `artifacts/devirt954/kc74_stubs.txt`（stub → 选择器解析）
- `artifacts/devirt954/kc76_getter.txt`（0x101B1DFB8 lazy accessor 反汇编）
- 脚本：`scripts/devirt/_dbg_kc71.py`、`_dbg_kc72.py`、`_dbg_kc73.py`、`_dbg_kc74.py`、`_dbg_kc75.py`、`_dbg_kc76.py`、`_dbg_kc77.py`

### §10.7 追加（Lead m05463 追问，2026-11-09 20:0x）

**Q1：engine 0x10D781AD4 的 x2 输入是什么？** = **请求 URL path 字符串（std::string）**。
- 动态（shieldgen_w2_20261109_192641.jsonl，82 次 sg_call）：sg_call.x2 内容为 path，如 `/api/sns/v`(len10)、`/api/httpdns/v1/domains`(len23)、`/growth/cny`(len11)，82 次共 67 个不同 path。
- 静态：reqAuthority 0x10D77A4B0 `bl 0x10D781AD4`，x2=sp+0x48 std::string（由 0x10D77A464 `bl 0x10FBAB74C` 从 sp+0x60 拷贝构造；sp+0x60 由 0x10D77A404 `bl 0x107C749B4`→0x101B1BB88 序列化请求上下文对象生成）。⇒ engine 以 **请求 path 为 key** 取/生成本次请求的 shield 材料（路线表语义）。

**Q2：engine 全局单例 0x115326220 初始化灌入什么？**（B 级，未闭合）
- 单例读取：0x10D77A490 `adrp x8,#0x114D18000; ldr x8,[x8,#0x4D0]`；`ldr x0,[x8,-0x650AA80]` → 槽 **0x115326220**（emu 下为 0；app 中非 0）。
- lazy 化状态/写点：0x115326218（os_unfair_lock，0x10FBAE338/0x10FBAE350）、0x11532623C（ready flag）、0x115326240（计数器）、0x1153261C8/1D0/1D8（setter 释放/写入用）；setter 代码 0x101B1E080–0x101B1E0B8（`ldr x9,[x19+0x20]; ldr x8,[x9+0x28]; str x0,[x9+0x28]` 型），teardown 0x101B1E014–0x101B1E064；init 现场 0x10D7797E4–0x10D779A10（锁 + trampoline 0x101B1BCA0 + objc_msgSend stub 0x10FDEF8A0）。
- 尚未静态证明 token96/sid/g/u 被注入：init 区反汇编尚未发现读 Keychain/网络字段的直接锚点。**但 K 不在 engine 单例里**：K 的 lazy 全局是另一处（0x114D184E8 → 槽 0x115326238 区，见 Q3），与 engine 0x115326220 相邻但不同槽。

**Q3：0x101B1BB88 的 x0 是哪个对象？**
- 0x10D77A920 `ldr x8,[sp,#0x158]; ldr x0,[x8,#0x28]; bl 0x10FBAC7D8(objc_retain)`：x0 = 某 Swift lazy-global 返回结构 +0x28 处的对象（NSString K）。
- 该结构/描述符在 0x10D77A8B8–0x10D77A8F0 构造：`{0, self_ptr, 常量 0x115B950C90, fn 0x101B1E068, fn 0x101B1E078, 0}` + sp+0x120 描述符；随后 0x10D77A90C `bl 0x107C74A20`(trampoline→**0x101B1DFB8**，Swift lazy-global accessor：retain(closure)→swift_once→调用闭包→release)；0x101B1DFB8 反汇编见 artifacts/devirt954/kc76_getter.txt。
- 结论（B+）：K 对象是**另一个 launch 级 lazy 全局**（与 engine 单例不同槽）里的 NSString 属性；由某次 launch 初始化写入，但静态暂未定位由哪个接口/请求下发 → 需要一次动态 hook 直接取 K ascii（0x101B1BB88 入口最优）。

**x5 是否 = f(K, 请求上下文)？**（离线否证部分候选）
- kcap6 的 14 条 k6_core 提供 (path,x5,x7,r7) + K：md5/sha1/sha256/hmac-md5/sha1/sha256 对 {path,K32,Kasc,K32hex,r7,r7hex,x7,did,build} 1–3 段全排列 + 7 分隔符共 **61,425 组合 0 命中**（scripts/devirt/_dbg_kc80.py）。
- 同 path `/api/data` 出现 4 次，x5 四条全不同、r7 低字节递增（c6cc406d/c7cc406d/d0cc406d/d3cc406d，高 3 字节 6d40cc 恒定）⇒ x5 是**每请求材料**（非 path 常量、非 r7 简单函数）；表明 x5 由 engine 的 per-request 输出派生（或其内部状态参与），不含/不只含 K+r7+path。
- 下一步动态 hook（建议一次窗口全挂）：①0x101B1BB88 入口（x0=K NSString，读 UTF8String）②0x10D77AD8C（core 调用点，dump x1..x7 std::string + 栈参）③0x10D781AD4 入口/返回（x2=path 输入、x1=输出 union）④0x10D77A90C（K lazy global accessor）。拿到 (K, path/query, x5, x6, x7) 后即可解 x5=f(K,上下文) 或确认 x5 为 engine 材料。

**产物**：scripts/devirt/_dbg_kc78.py（selector refs 扫描）、_dbg_kc79.py/_dbg_kc80.py（x5 暴力）、artifacts/devirt954/k_construction_verdict.json。

## 9.9 x5 生成路径静态 ABI（Lead m05511 A/B 答复，2026-11-09 20:2x）

### 9.9.1 A：engine 0x10D781AD4 输出 struct（A 级，动态+静态互证）

- 输出 union 在 reqAuthority 栈 **sp+0xc0**（x1 入参）；布局 = `{u32 tag; bytes payload...}`（48B 缓冲）：`tag_u32=1`、之后 44B payload = `74 05 77 2d 81 ef 60 27 e8 37 dd b5 ee 1a 63 38 d2 aa 41 4b b8 92 22 75 40 9a ad b8 98 30 1c db a2 ad b7 89 1c fe aa 6d c5 7a 32 98`。
- 动态证（`shieldgen_w2_20261109_192641.jsonl`，82 次 shieldgen 调用）：`tag_u32` 恒=1、`payload` 恒定，与输入的请求 path（x2 = "/api/sns/v"、"/api/httpdns/v1/domains"、"/growth/cny" 等 82 个）无关；engine 对象 x0 512B 内同样内嵌该材料（`01000000 04000000 00000000 50000000 7405772d...`）⇒ **engine 输出是 launch 级常量材料**，请求只作为 path 查询 key，不参与 payload 生成。
- tag 由 engine 内部状态决定（静态未闭合）；reqAuthority 侧按 `ldr w8,[sp,#0xc0]; cmp w8,#6` 分派：tag<6 → 0x10D77A598 通用路径（本机实测 tag=1 走此路）；tag==6 → 0x10D796D68（sp+0xc4,sp+0xa0,0x14,sp+0x150，疑 base64）；tag==7 → 0x10D796E60/0x10D7969E4；tag==8 → 0x10D797038（5 参）。见 kc83_x5path.txt / kc84_x24x26.txt。
- **payload 首字节 0x74 的用法**：tag<6 路径 `0x10D77A5B4 bl 0x10D793158`(SHA1 new) 后 `0x10D77A5C0 ldr w1,[sp,#0xc0] (=tag=1); x2=sp+0xc4 (=payload 首字节); w3=0x40; bl 0x10D7933D0` → SHA1 update 只吃 **1 字节 payload[0]=0x74**（tag 值同时用作长度，仅 tag∈[1,5] 且 payload 前 tag 字节有意义）。

### 9.9.2 B：0x10D794434 的第二个 update 输入（A 级，stub 已解析）

- 调用链（reqAuthority tag<6 分支，0x10D77A598–0x10D77A630）：
  `x0=x22; bl _objc_retain` → x24（x22 = 0x10D77A304 `bl 0x107C74A10`→**0x101B1D590**(self,headers,request) 的返回对象）；`bl 0x10D793158` 建 SHA1 ctx(x25)；update1 = payload[0]；`x0=x24; bl _objc_retainAutorelease` → x26；`x0=x26; bl 0x10FC53460` → x27；`x0=x26; bl 0x10FE26800` → x2；`x0=x25; x1=x27; x2=x2; bl 0x10D794434`。
- **stub→selector 解析**（kc86，用 macholib954.FIX 槽值）：x16=GOT `_objc_msgSend`(0x111f2fe60)；**0x10FC53460 = objc_msgSend(x26, @selector(bytes))**（sel 串 0x116B44C61）；**0x10FE26800 = objc_msgSend(x26, @selector(length))**（sel 串 0x116DB5F38）⇒ x26 是 **NSData**，x27=bytes 指针、x2=length。
- **0x10D794434(ctx, x1=ptr, x2=len) = SHA1 update 包装**：内部 x20=ptr、x19=len，`x8=ctx+0x48`，调 **0x10D78F8D4 = SHA1 ctx 虚表 update**（`ldr x8,[x0]; cbz; ldr x0,[x0,#8]; ldr x3,[x0,#0x18]; br x3`）。
- 之后 `0x10D7945C8(ctx, sp+0x120, sp+0xa0)` 取返回 w27；`bl 0x10D7933A8`(final/free)；`cmp w27,#1`；0x10D77A684 `ldr w8,[sp,#0xa0]`（初值 0x10）→ `csel w2=16`；`x0=sp+0x150; x1=sp+0x120; bl 0x107C0A034`（std::string(digest,16)）→ 0x10D77A760 写入 **sp+0x30 = core x5 入参**。
- **结论（A 级判定）**：`x5 = SHA1( 0x74 || D )[:16]`，D = x22 的 **NSData bytes**（x22=0x101B1D590(self, headers, request) 返回的 NSData；请求派生、每请求不同）。**K 不在 x5 路径**（K 仅出现在 x7 路径 0x10D77A910–0x10D77A994）；x22 也不是 K、不是 NSString。
- x22 的内容仍未静态确定：0x101B1D590 内部做 Swift/ObjC 字符串→`dataUsingEncoding:4` 类加工（0x107C8C8DC/0x107CBF15C/0x107CC2C60/dataUsingEncoding:/bytes/length 族），疑为「请求 URL/参数规范化后的 NSData」。离线否证：18 对 (core.x5, hreq) 上 `sha1(prefix||S)[:16]`（prefix∈{空,0x74,7405 772d}；S∈url/path/path?query/host+path/method+url/headers 捕获序或排序的 kv,nl,amp,json/x-mini-mua/x-xray-traceid/xy-scene/xy-direction/UA/x-mini-sig）**0 命中**（kc85，scripts/devirt/_dbg_kc85.py）。

### 9.9.3 动态 hook 请求（一次窗口即可闭合 x5）

1. **0x10D794434 入口**（最优）：dump `x2`(len) + `x1`(ptr, len≤16KB hex) → 直接得到 D 原文；18 条即可离线验证 `x5==sha1(b'\x74'+D)[:16]`。
2. 0x101B1D590 入口（x0/x1/x2）与返回（x0 class 名 + NSString/NSData 内容）→ 确定 D 语义（URL? body? params 规范化）。
3. 0x10D781AD4 输出 union（x1 buffer 8+44B）交叉验证 tag/payload 恒定。
4. 备选：hook objc_msgSend @selector(bytes)/(length) 于 0x10FC53460/0x10FE26800 之后（同 D）。

### 9.9.4 产物

- `scripts/devirt/_dbg_kc83.py`（x5 路径+helper 反汇编→kc83_x5path.txt）、`_dbg_kc84.py`（x24/x26 来源→kc84_x24x26.txt）、`_dbg_kc85.py`（D 候选否证）、`_dbg_kc86.py`（stub→selector/FIX 槽解析）。
- docs 本节；上一节 §9.8（K/engine 单例）不变。

### §9.9.1 追加（kc90/kc91）：D 生成函数 0x101B1D590 结构 = 请求头材料 NSData 序列化器

**静态证据（A/B 级，capstone 实测，脚本 scripts/devirt/_dbg_kc90.py / _dbg_kc91.py）**

- `0x101B1D590(x0,x1,x2)` 由 reqAuthority 以 `bl 0x107C74A10`（trampoline→0x101B1D590）调用，x20=x1(headers NSDictionary)、x21=x2(request)、x19=x0(self)；返回对象 x22 在 reqAuthority 中被 retian 后作为 `x5` 第二段 SHA1 输入（`bytes`/`length` selector 已解析）。
- 函数体关键点：
  - `0x101B1D5BC-0x101B1D5F0`：对 x19/x20/x21 逐个 `_objc_retain`（0x107D9CCD8），并把 x1/x2 存入 sp+8/sp+0x20；
  - `0x101B1D5FC-0x101B1D6A4`：对 headers 中若干对象取 `dataUsingEncoding:4`（NSUTF8，selector 0x107C9D304 已由 stub→symbol 解析）生成两份 NSData 暂存 [sp+0x18]/[sp+0x10]；
  - `0x101B1D6AC-0x101B1D6C8`：`length` 相加后 `_calloc(1, n)`（0x107D9C48C→0x10FBAC5B0）得到 NSMutableData x22；
  - `0x101B1D6D0-0x101B1D6F4`：`0x101B206C0(sp+0xc0, sp+0xb8, [sp+0x18])` 与 `0x101B206C0(sp+0xc0, sp+0xb8, [sp+0x10])` = 两次 append（疑 appendData:），把两段 NSData 拼进 x22；
  - `0x101B1D700-0x101B1D730`：`0x107C9B620` 取数组（headers keys？）→ `0x107C8B880` 构造 Swift Array；`0x113597200`=NSDictionary? 类引用；`isKindOfClass:`（0x107CB2078）判类型；
  - `0x101B1D740-0x101B1D7B8`：对数组逐个元素 `0x101B1BB88`（对象→std::string，与 K 序列化同一函数）得到 UTF-8 字节（SSO 判定 ldrb [sp+0x5f]/sxtb/csel），长度 `min(len,3)`（0x101B1D7D8-0x101B1D7E4）；
  - `0x101B1D7F0-0x101B1D88C`：在小写 `x`(0x78) 标记上做子串匹配：表基址 = `[0x114D18510] + 0xF0F29621`（mov -0x96df + movk 0xf0f2<<16）；内层逐字节比较 `x24 = table + i` 与 `x27+i+1`，命中则 `x23 = x27`（记录匹配起点）；等价于查找以 'x' 开头的标记（如 "x-mini"/"x-"/"xray"）；
  - `0x101B1D8A4-0x101B1D958`：同样在大写 `X`(0x58) 上再匹配一次（表基址 `[0x114D18518] + 0xF0F29621`）；命中且位置==起始 → 0x101B1D958 把该字符串 append 到 Swift 数组（`0x107D9C040` 追加 / `0x1029B4714` 新建数组）；
  - `0x101B1D970-0x101B1DA14`：遍历该数组（步长 0x18=String 大小），`0x107C74A34` 取最终字符串（trampoline→0x101B20...），再 `0x107D9CC28`=objc_alloc、`0x107CAE06C` 构造（w4=4 编码）、`0x107CBC5F8` append 到 `[sp+0x28]`（=x0 self 的一个属性/NSMutableData）；
  - `0x101B1DA18-0x101B1DA80`：对结果再 `isKindOfClass:NSData` 判定，失败走 0x101B1DAE4。
- **结论（B+）**：`D = 0x101B1D590(...)` 返回值是**由请求 headers 中筛选出的 'x'/'X' 前缀相关值序列化后拼成的一或多个 NSData**（与 URL/path 无关或弱相关）；其精确字节（分隔符、顺序、是否含 URL）在静态层难以 100% 还原，但**结构上 = NSMutableData(append 头值串)**。→ 只要动态 hook 0x101B1D590 返回对象或 0x10D794434 的 x1/x2 即可拿到 D 原文，验证 `x5=sha1(0x74||D)[:16]`（verify_x5_from_D.py）。
- **新增脚本**：scripts/devirt/_dbg_kc90.py（x22 producer 反汇编+字符串引用扫描）、_dbg_kc91.py（0x101B1D7F0-0x101B1DA80 循环体+helper stub 解析）。

## 11. x5 自定义 hash 识别（Lead m05715，离线静态+emu）

### 11.1 ABI 修正（A 级，动态 15 组 + emu 对照）
reqAuthority 0x10D77A288 的 x5 路径实际是:
- `0x10D77A598 bl 0x10D793158` → ctx = init()（0x138B）
- `0x10D77A5D4 bl 0x10D7933D0` (ctx, w1=1, x2=engine64_ptr, w3=0x40) —— **update1 吸收的是 64B engine launch 材料**（不是 1 字节 0x74；此前 hook 把 a1=1 当长度只读了 1B 属误读；x5cap2d 的 a2_64 字段=64B 全部有效）
- `0x10D77A5F8 bl 0x10D794434` (ctx, x1=D bytes, x2=len(D)) —— update2 吸收请求材料 D（url path + params，来自 0x101B1D590）
- `0x10D77A62C bl 0x10D7945C8` (ctx, out=sp+0x120, aux=sp+0xa0) + `0x10D77A6xx bl 0x10D7933A8`(ctx) —— final 输出 16B digest
- 0x10D77A684 取 16B → std::string → 拷入 **sp+0x30 = core x5 入参**。

### 11.2 ctx 结构（x5cap2d 真机 dump，A 级）
- 0x00..0x1F: 32B `0x55`（本会话未初始化/poison 区；emu 用 calloc 清 0，不影响 digest —— 已对照验证）
- 0x20..0x5F: 64B engine launch 材料（update1 后出现；真实值=`74 05 77 2d 81 ef … aa bc ba a1`）
- 0x60: u64 tag=1
- 0x68: tagged pointer（真机 0x0000000281FEA9F0 类；emu 为自身堆指针，按内部一致性等效）
- 其余 0；emu 布局相对真机整体 -0x20 偏移（同一对象语义，绝对偏移不同）。

### 11.3 emu 复现（A 级，15/15 逐字节）
`scripts/devirt/hashx5_emu.py --self-test`（离线 unicorn，无设备）:
```
sid= 2 len=1920 MATCH a60e6f727421555e26393767ab80fea2
sid= 4 len=1917 MATCH 85da4627253c3a9beec77b0935715a8a
...
sid=30 len= 886 MATCH 4f142b2b94100b28b03db67f745870fb
self_test: 15/15 MATCH
```
等价 API: `x5_digest(engine64_64B, D_bytes) -> bytes(16)`（`pure/hashx5.py` 同一实现）。
**结论：x5 = H(engine64, D)，算法可离线复现。**

### 11.4 算法族否证（A 级）
- 标准 sha1/md5/sha224/sha256/sha384/sha512/sha3-256/sha3-512/blake2b-16/blake2s-16/ripemd160/sm3/sha512_256 × {D, 0x74||D, D||0x74, engine64||D, engine64||0x74||D, D||engine64} → 0/15
- HMAC(md5/sha1/sha256/sm3, key∈{0x74, engine64, engine64[:32], 空}) → 0/15
- 自定义 IV SHA-1/SHA-256（IV=engine64 各切片/字节序/异或 IV）→ 0/15
- xor/嵌套（sha256(e||D) 与 e/sha256(D) 异或、sha256(sha256(e||D)) 前/后 16、sm3(e||D) 等）→ 0/15
- 核心实现 0x10D78F408–0x10D792AF8（1 万+ 指令，CFF 混淆；Ch/Maj 型 and/eor + ror 10/17/22/25 与 9/12/16/18/21/23/26/27/28 混合）⇒ **自定义/加固分块 hash（128-bit 输出）**，非标准算法简单变形。

### 11.5 交付
- `scripts/devirt/hashx5_emu.py`：`x5_digest(engine64, D)` + `--self-test`（15/15）；`scripts/devirt/_dbg_kc94..kc107.py` 实验脚本。
- `pure/hashx5.py`：对外 API（同上）+ 5 组快速自检；离线（unicorn 仿真），不依赖设备。
- 产物：`artifacts/devirt954/`（本任务无新增大文件；数据源用 `artifacts/x5cap2/` 与 `artifacts/x5cap2d/`）。

### 11.6 未解 / 下一步
- 纯算术还原（把 0x10D78F408–0x10D792AF8 CFF 语义化为 Python 分块 hash）尚未完成；当前以 emu 离线参考实现交付（判官：15/15 逐字节 + x5 全链可生成）。
- engine64 来源在 launch 期 engine（0x10D781AD4）输出，已静态定位链，本次不需要动。


### 11.7 同窗配对验证（dynamic-hook, 2026-11-09 20:39 CST）

- 窗口：attach pid 25095（未 kill、未改 App 状态），hold 45.4s，crash=false；capture `artifacts/x5hash/x5hash5_20261109_2039.jsonl` 106,173B sha256=b87703b31f07daa90ede94ea1a6ceabd6714dcb7414105de540530056cb330d8。
- 同窗 8 组链：每条 hreq（CRNHTTPProtocolHandler init 抓全头）+ currentToken + init 输入缓冲/upd1 64B/upd2 全量/fin 20B。
- 验证：8 条 hreq 的完整 218 字符 shield 经 `scripts/dyn/shield_tool.py decode` 解出 x5，与同窗 fin 的 `md20[:16]` 逐条比较：**8/8 相等**（pairs 落 `artifacts/x5hash/x5hash5_pairs.json` 6,359B sha256=2e5d980c5099e2495f35a910876658c04bc91831f3061f8609c667fafd4c044f）。→ 同窗闭合 `x5 == digest16`，进一步印证 §11.3 的 `x5 = H(engine64, D)` 离线复现。
- 输入/输出实值（chain0，apm-fe /api/data）：init 输入缓冲 = 16B descriptor `19788ff6a1 61 00 00 80 07 00 00 00 00 00 00`（magic + flags=0x61 + offset8 u64 LE len）+ data（`/api/data` + `preferred_content_language=zh_cnSUE=1&app_id=ECFAAF02&…` + JSON 尾巴，len=1920）；upd1 64B = 8B engine payload `7405772d81ef6027` + 56B context（8 条恒同）；fin md32 = `777661ebd9f3695b8bd323852bb6dfde 0020f713 01000000 4f57d498 01000000`（前 16B = x5）。
- 对照：CC_SHA256_* 另有调用（159/315/159 次，与 x5 无关，输入无 engine payload）；CC_SHA1_*/CC_MD5_*/CCHmac* 全程 0 次调用 → 再次确认 x5 非系统 CommonCrypto。
- 离线复算语料：`artifacts/x5hash/x5hash5_corpus.json` 51,800B sha256=a0d57102f9d577a93bff93c2249e4775769ad2144f7f1137a86bb6d22d4293fe（8 条 url/shield/token/init_in/upd1/upd2/digest20 全量），供 devirt954/静态侧对拍 emu 输出。

---

## §12 首启匿名 shield（90B raw / 122 字符）——格式闭合与 slot16 未解

### §12.1 格式（A 级，17/17 真机样本逐字节复现）
- `shield = "XY" + std_base64(raw90)`；`raw90 = 8e fe + BE16(len(build)) + (PT88[2:] XOR KS160[2:90])`。
- 匿名与注册后 218 shield **共用同一 RC4 keystream KS160**（key="逆向违法，即刻停止！Reverse engineering is illegal. Cease now!"）；17/17 raw90 用该 KS 重建成功（`scripts/devirt/_dbg_anon1.py`）。
- **PT88 精确布局**：`[0:2]=02 af`；`[2:7]=fa ec 01 0a 07`；`[7:14]="9540813"`；`[14]=0x24`；`[15:51]=device_id(36B ASCII UUID)`；`[51]=0x10`；`[52:68]=slot16(16B)`；`[68:70]=07 08`；`[70:78]=v1 LE64`；`[78:80]=08 08`；`[80:88]=v2 LE64`。
- **f2 = low16(v1)**（v1=生成时毫秒时间戳；Lead 报告中的尾部 `87 c0 a1 01 00 00` 是 v1 高 6B 而非模板常量）；17 条 f2 序列与各 generation ms 低 16 位一致（生成早于抓包 0–1.4s）。
- **v2 = 0x8000000000000000**（未初始化 Swift 缓存 sentinel；注册后 PT160 的 v2 为 per-launch 小整数，说明匿名时该全局未被写入）。
- 结论：PT88 = PT160 的匿名截断变体（同 header/build/device_id/10/16B 布局），只缺 x6/x7/sid 段，v1/v2 换为时间缓存。⇒ 同一个 PT 构造器家族在无会话态走"匿名分支"。

### §12.2 slot16 生成式——已做否定实验（A 级否定）
1. 模板常量静态搜索：`02affaec010a07`、`faec010a`、尾部模板在 397MB 镜像 **0 命中**（常量为运行时生成/混淆，不是数据常量池）；movz/movk 立即数扫描命中均为 CFF 混淆常量噪声（0x1035BF8B8 的 movz #0x2af、0x10D78364C 的 movk #0xfaec 均处于 opaque dispatcher，非模板）。
2. 16 种标准/常见算法（md5/sha1/sha224/sha256/sha384/sha512/sha3_256/sha3_512/blake2b/blake2s/sm3 等）对 121 种请求材料形式（url/path/query/headers 全值/键值对/JSON/场景/device_id/ms/v1/…）及 HMAC(key∈{device_id, C44, RC4key, engine64, appid, launch_id})、前后缀拼接，**sample0 起全 0 命中**（`_dbg_anon4.py`）。
3. `hashx5(engine64, D)` 假设：D 取 218 反推的构建规则（`path+biz+common+direction+platform+scene+body`）及 16 种变体 × engine 候选 {64B 已知 engine、zeros、KS 切片、C44 变体} × 17 样本，**0 命中**（`_dbg_anon5/_dbg_anon7.py`）。
4. `engine64`（`7405772d…aabcbaa1` 64B）在二进制中 0 命中、XOR KS160 各偏移后 0 命中 ⇒ engine 材料为运行时工程（TITiny/wasm 引擎初始化产物），匿名首启的 engine 材料可能不同。
5. 静态线索：常量 `8e fe`（raw90 前缀 XOR 结果）在 0x105499B14 附近为一次大 switch 的立即数（非专用 builder）；"XY" 字面 0x5958 命中 727 处、0x5859 4 处（0x104CBA270 等）均为无关逻辑/数据。

### §12.3 判定（B+）与下一步
- 匿名 shield 与 218 shield 同 RC4 KS、同 PT 模板家族 ⇒ 由同一 PT builder 的匿名变体产出；16B slot 与 218 的 x5 同位（device_id 后的 `10`+16B），极可能是同族"请求材料 keyed hash"（hashx5 家族）在**首启 engine 材料**下的输出，或由首启会话材料（SSK/X25519/SID 体系，见字符串 `com.xingin.shield.account-ssk`、`com.xingin.shield.x25519`）派生。
- 静态无法给出 slot 公式（engine 材料非静态、D 原文未定）；**最小动态 hook 窗口**（一次首启）：
  1. hook `0x10D794434`（SHA1/hash update 包装）入口 dump x1/x2 → 直接拿 slot 计算输入；
  2. hook `0x10D7945C8` final 输出 → slot 原文；
  3. hook `0x10D793158/0x10D7933D0`（hash init/update1）→ 拿 engine 材料（首启版本）；
  4. hook `0x10D79752C`（218 PT builder/core）入口 x1..x7 与返回 sret → 若匿名也走 core，可直接拿 PT88 全部输入；
  5. hook `0x10D78F294`（base64 编码器）入口 buffer/len → 90B 原文。
  任一处拿到 (engine 材料, D, slot) 三元组即可离线反推公式并接 `pure/anon_shield.py`。

### §12.4 交付（本轮）
- `pure/anon_shield.py`：`build_anon_shield(device_id, slot16, v1_ms, v2=0x8000000000000000)` → 122 字符、`build_raw90`、`decode_anon_shield`；17/17 样本 roundtrip 通过（slot 作为输入，等公式闭合后替换为自动派生）。
- `scripts/devirt/_dbg_anon1.py`（原始字节模板搜索）、`_dbg_anon2.py`（movz/movk 扫描）、`_dbg_anon3.py`（同 2 全表）、`_dbg_anon4.py`（标准 hash 广扫）、`_dbg_anon5.py`（hashx5 engine/D 假设）、`_dbg_anon6.py/_dbg_anon6b.py`（0x101B1D590 D 序列化器反汇编 + stub→selector 解析）、`_dbg_anon7.py`（218 D 规则迁移假设）。
- 未解（字段级）：slot16（16B）生成式；v2 sentinel 是否恒为 0x8000000000000000（17/17 是）；f2 语义已解。

## 12.5 verify_anon_slot.py：匿名 slot 验证器（Lead m06074 指定交付）

脚本：`scripts/devirt/verify_anon_slot.py`。

**输入**：`--jsonl <path>`（默认 `artifacts/anonshield/anon_hash.jsonl`，dynamic 窗口产物；不存在时 exit 2 并提示等待）。容错字段别名：

| 语义 | 接受的字段 |
|---|---|
| url | url / hreq.url / req_url |
| ms | ms / ts_ms / timestamp |
| slot16 | slot16_hex / slot16 / slot_hex / slot |
| D | D_hex / upd2_hex / d_hex / data_hex / upd_data_hex |
| engine64 | engine_hex / engine64_hex / init_x1_hex / upd1_64_hex / x1_hex / engine64 |
| final20 | final20_hex / md20_hex / out_hex / digest_hex / d1_hex / sha1_fin_out_hex / fin_out_hex |

行内含 events/rows/groups 列表时逐事件归一化。

**判定链**（短路，命中即 PASS）：
1. final20[:16]==slot16（或 [16:32]==slot16，md20 形态）；
2. hashx5(engine64, D)[:16]==slot16：engine 依次取 `--engine-hex` → 行内 → zeros64 → 已知首发 engine64 常量 → KS160[0:64] → KS160[2:66]（复用 `hashx5_emu.x5_digest`）；
3. 标准哈希：md5/sha1/sha224/sha256/sha384/sha512/sha3_256/sha3_512/blake2b/blake2s/sm3 × 数据形式 {D, D+eng, eng+D, D+KS2, KS2+D}（无 D 时退化为 url 形式），以及 HMAC(sha1/md5/sha256/sha512; key∈{空,eng,known_eng,KS160,C44,RC4key}) 与 K‖D、D‖K 前缀拼接。

**输出**：`# / slot / Dlen / engine / final20 / verdict / detail` 表 + `SUMMARY: n/N PASS`；全 PASS 且非空时 exit 0。

**自检**：
- 合成冒烟 `artifacts/devirt954/_synthetic_anon_hash.jsonl` 4 行 → 3/4 PASS（hashx5(zeros,D)、sha1(D)[:16]、final20==slot 各自命中；随机 slot 行 FAIL），脚本行为符合预期。
- 真实样本降级（`--jsonl artifacts/anon_shield/anon_samples.json`，无 D/engine）→ 0/17，表格与容错解析正常。

**用法**：
```
python scripts/devirt/verify_anon_slot.py --jsonl artifacts/anonshield/anon_hash.jsonl
python scripts/devirt/verify_anon_slot.py --jsonl <dump> --engine-hex <64B hex>
python scripts/devirt/verify_anon_slot.py --jsonl <dump> --no-hashx5 --limit 10
```

## 12.6 新增静态候选：SSK/X25519 派生链（B 级线索，未与 slot 建立因果）

在找 slot16 生成式时新发现的独立派生链，结构与「两段 NSData → 32B 输出 + 缓存到全局」相符，可能和 K / 首启会话材料相关，建议 dynamic 顺带 hook：

- Swift helper **0x101B1C078**：`_objc_retain` → `0x107C9429C(x2=0)` → `0x107D9CCE4`；取 lazy-global 锁 **0x115326218**（`0x107D9CD68`/`0x107D9CD70`）、对象来自 **0x101B1EA18**；随后对两个对象取 `bytes`（`0x107C95CBC`）与 `length`（`0x107CB5728`），调用 trampoline **0x107C74A48**（= **0x10D795810**），ABI = (x0=bytes1, x1=len1, x2=bytes2, x3=len2, x4=&out)。
- 调用点指令：`0x101B1C114 sxtw x1,w26; 0x101B1C118 sxtw x3,w0; 0x101B1C11C add x4,sp,#0x58; 0x101B1C120 mov x0,x24; 0x101B1C124 mov x2,x27; 0x101B1C128 bl 0x107C74A48`。
- **0x10D795810** 独立函数（0x10D795810 `stp x28,x27,[sp,#-0x60]!` 序言，保存 x0..x4 于 [x29-0x78..-0x58]）：内部调用 **0x10D796024**（engine container 解析：len≥0x50、section 表 +0x50、两次 calloc 0x138、PRGA 0x10D79612C）与 `0x10FBACD30`(=free)；大量 CFF 不透明跳转。返回后 0x101B1C134 `cmp w24,#1`、`cbz x0` 判定成功，并把 out 写入全局 `[0x114D18000+0x448]` + 负偏移槽位（并清旧值）。
- 字符串证据（__RODATA，VA 已按段重映射，早期误按 fileoff+0x100000000 记的地址作废）：`com.xingin.shield.x25519`@**0x1160AC965**、`com.xingin.shield.account-ssk`@**0x1160AC793**、`decrypt SSK failed`@**0x1160AC8E5**、`ssk must be 32 bytes`@**0x1160AC8F8**、`sid is required; SSK-only responses are no longer accepted`@**0x1160AC7FA**。
- 判定：**B 级线索**——尚不能证明 SSK 链与匿名 slot16/K 存在输入输出关系；但 SSK 解密/派生 + 全局缓存形态与「首启会话材料」吻合，是本轮除动态 hook 外最有价值的静态入口。
- 建议 dynamic 追加 hook（低开销，可与其他点同窗）：①0x101B1C11C-0x101B1C128（dump 两段 bytes+len、out 24/32B）②0x10D795810 入口 x0..x4 与返回 w0/out ③0x10D796024 入参（container ptr/len）。若 out 与 K（44 字符 base64）或 anon slot16 有可验证变换，即可把 SSK 链接入。

## §12.7 anon slot 独立复算与 D 含 body 规则（2026-11-09 23:0x）

### §12.7.1 verify_anon_slot.py 独立结果
- 脚本：`scripts/devirt/verify_anon_slot.py`（`--mode chains|requests|records`，输出 PASS/FAIL 表 + SUMMARY）。
- `artifacts/anonshield/anon_hash.jsonl` chains 模式：**159/159 PASS**（final20[:16]==slot16 值配对全成立）。其中
  **127/159 可直接 `hashx5(ENGINE64_ANON, D_upd2)[:16]` 复现**；余 32 链为捕获不完整/融合链：
  - 12 链 D_len>捕获字节（D_len 1232/2577/3151 vs bytes 1008，init 缓冲 1024 上限截断）；
  - 10 链 init bytes 为空（其中 4 条 D_len=256）；
  - 其余 D_len==bytes 但 hash 不符（疑多 update/ctx 复用，字节流不全）。
- `artifacts/anonshield/anon_requests.jsonl` requests 模式：直接用 `forge.build_D(url,headers,body)` 仅 **12/22 PASS**
  （该文件 body 字段大量为空）。逐条与链 D 对比后实证 **Dtrue = D(url+headers) + body 全文**（9 条 body 长度与
  Content-Length 完全一致：384B JSON / 13B / 389B / 83B / 664B / 8B / 264B / 1862B / 413B）⇒ **D 规则含 body，
  GET/POST 同规则**（capture 的 method 字段全误记 GET，不可信）。
- 复原文件 `artifacts/anonshield/anon_requests_body_filled.json`（body 从链 D 切片），重算 **18/22 PASS**；
  剩 3 条 body 捕获截断：ads/apple/record 440/664、device_params_info 293/1862、redconfig batch 297/413；
  1 条 req#0 零槽 406（链缺失，slot16=0）。

### §12.7.2 update_device 真实 body（A 级）
- 从链#9 的 D 切片 + fullcap sign 事件 payload 交叉确认：
  `idfa=00000000-0000-0000-0000-000000000000&idfv=2144B83C-AF94-482A-BE04-145921A6FBC0`
  83B；Content-Type `application/x-www-form-urlencoded; charset=utf-8`；Content-Length 83。
- 与 Lead 猜测结构一致，但 idfv 必须是真实 36 字符值（该零态设备 2144B83C-AF94-482A-BE04-145921A6FBC0）；
  合成设备需用自身 idfv 且与头内身份一致，idfa 保持全 0 UUID。
- 其它 body 模板（cross-window fullcap sign payload）：activate 262B 字典序
  `after_register=0&client_public_key_base64=…&did_cur_value=&extra_data={"systemFontSize":17}&idfa=00000000-…&idfv=<idfv>&install_first_open=1&source=0`；
  ads/apple/record 660B（idfa/idfv+token）；device_params_info `device_info_json=<urlencoded JSON>` 1862B；redconfig batch JSON 413B。

### §12.7.3 406 语义观察（A 级）
真实 anon 窗口 22 条请求时间序：req#0 redconfig batch（shield slot16 全 0）→ 406；154ms 后 req#1 同接口
同 URL（slot 正常）→ 200；之后各接口 200/460。⇒ 首启首个请求的 406 很可能是**正常「零槽挑战」引导流程**
（服务端下发 xy-ter-str token，app 以正常 slot 重试即 200），不是公式/身份错误。合成设备更新流程建议：
先发一条零槽 anon shield 的引导请求拿 406+xy-ter-str，再发 update_device；或复刻 req#0→req#1 的同请求重试。

### §12.7.4 未解/待补
- 3 条 body 截断（ads/apple/record、device_params_info、redconfig batch）需重抓或从 h2 明文补全；
- 32 条融合/截断链的 D 完整字节需更宽的 init 缓冲（>1024B）抓取；
- SSK/X25519 链（§12.6）仍为 B 级线索，未与 slot/K 建立因果。
