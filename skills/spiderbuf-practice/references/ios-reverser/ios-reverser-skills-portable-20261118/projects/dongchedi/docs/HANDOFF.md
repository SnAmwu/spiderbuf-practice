# 懂车帝 iOS — 交接文档（HANDOFF）

日期: 2026-07-16（首页签名收尾）· **2026-07-17 追加：抓包方法纠正 + 登录/关注接口 + 本地 e2e** · **2026-07-19 medusa CT 路B iter256** · **2026-07-20 ★关注 POST e2e 混合通（设备 NSData 真签）+ iter257–259 S0 扩表**
面向: 下一会话的 agent / 人。**先读本文件**，再按需读 `SIGN_PURE_IOS.md` / `MEDUSA_HELIOS.md` / `LOGIN_FOLLOW_APIS.md`。

## ★★★ 会话交接（2026-07-20 19:26）— 零设备关注 e2e / S0 扩表

### 目标与状态

| 项 | 状态 |
| --- | --- |
| 混合关注 e2e（设备 NSData 真签） | 已通（此前） |
| 纯主机 CT① / 零设备 follow | **OPEN**（`CT1_READY=False`） |
| S0 表 | **211/256**（缺 ≈45） |
| Sj | **[211, 216, 218, 227]** |
| 算法结构 | iter258 日程 DAG①；iter259 `c1[i]=S0[e_r0[0][i]]`①；S0≠S1≠S2≠S3 |

### 产物路径（权威）

- `artifacts/medusa_cipher_iter259_s0_expanded.json` — S0 partial
- `artifacts/medusa_cipher_iter259_sboxes_partial.json` — S0..S3
- `artifacts/loop_s0_campaign.jsonl` — batch 日志
- `artifacts/loop_s0_stdout.txt` — campaign 实时输出
- `artifacts/loop_s0_campaign.lock` — 单飞锁（pid）
- `artifacts/loop_zero_device_follow.json` — loop 状态
- `scripts/sign_ios.py` — `MEDUSA_TE_S0_PARTIAL`（随扩表 patch）

### 正在跑的 campaign

```text
脚本: projects/dongchedi/scripts/_loop_s0_pass2_until_full.py
子进程: _probe_cipher_iter259_s0_pass2_accum.py（每批 4 turn）
钩子: hooks/medusa_ct_iter253_pass2_poll.js
Frida: 仅魔改 systemagentd:27045（frida_conn.get_device）
近期 pid: 2916（lock）；Windows 下可能另见 launcher 父进程，属正常
启动: S0_TARGET=256 S0_PASS2_TURNS=4 S0_MAX_BATCHES=100 S0_STALL_LIMIT=15
```

续跑前：`Get-CimInstance` 查是否已有 `loop_s0`；有则别再起。无则清 stale lock 后：

```powershell
$env:PYTHONUNBUFFERED='1'; $env:S0_TARGET='256'; $env:S0_PASS2_TURNS='4'
$env:S0_MAX_BATCHES='100'; $env:S0_STALL_LIMIT='15'
Start-Process .\.venv\Scripts\python.exe -ArgumentList '-u','projects\dongchedi\scripts\_loop_s0_pass2_until_full.py' `
  -WorkingDirectory (Get-Location) -RedirectStandardOutput projects\dongchedi\artifacts\loop_s0_stdout.txt `
  -RedirectStandardError projects\dongchedi\artifacts\loop_s0_stderr.txt -WindowStyle Hidden
```

### 本会话钉死的坑 / 修法（必读）

1. **禁** mid-BRK 期间 `getPass2Hits` RPC → oldb 变成 `a,a,b,b`，`qs≈2`，日程提取失败  
2. **禁** disarm 一次 `send(hits[416])` → script destroyed  
3. **改用** `_sendPass2HitsChunked`（hook 内分片 40）+ 主机拼 `old30_pass2_brk_hits_chunk`  
4. **禁** wedged 时同步 `disarmAll` / 长 RPC → 改 **先 `d.kill(pid)`**  
5. **多路 campaign 会抢设备** → `loop_s0_campaign.lock`（O_EXCL）；起前杀光旧 `loop_s0|pass2_accum`  
6. relay 僵死时：杀 tidevice relay → 重开 `tidevice relay 27045 27045` → 必要时 SSH 重启 `systemagentd`  
7. `sign_once` RPC 在 `done` 后可挂 → **勿 join**；等 `done`/chunks 后 hard kill  
8. 偶发 **mute pass2**（done 无 chunks）→ 14s 超时 hard kill，算该 turn 失败  
9. 晚段增益变慢（nonce 不够）→ `make_url()` 已改多 path + 随机 query（accum 已带）

### BAN（未变）

- follow HTTP / `--send`（直到 CT1_READY）  
- `Interceptor@eac784c`  
- plain memscan 找 S0  
- 高频无效签刷 e2e  

### S0 满表后下一刀（勿提前）

1. Sj 趋近满表 + `MEDUSA_TE_GAP_EXPAND_OK`  
2. col_row_TE_keyed（日程结构①，表内容未①）  
3. walk A/B（`d8ec…` / `b28e…`）  
4. mid[:9] u32/u16 + T21.tail2  
5. 升 `MEDUSA_ALU_CT1_READY` → **单次** `e2e_follow_offline.py --send`  

### 关键脚本

| 用途 | 路径 |
| --- | --- |
| 循环满表 | `scripts/_loop_s0_pass2_until_full.py` |
| 单批累积 | `scripts/_probe_cipher_iter259_s0_pass2_accum.py` |
| 分片冒烟 | `scripts/_dbg_one_sign_chunks.py`（qs=22 ①） |
| 离线重扫样本 | accum 内 `load_sboxes`+`extract_sboxes` 扫 `medusa_cipher_iter259_s0_pass2_t*.json` |

### 进度数字轨迹（本日）

`65 → 91 → 138 → 163 → 204 → 211`（仍缺 ~45；batch 增益已降到 0–2）

---

## 进度（2026-07-20 早 — 关注混合通 + iter258/259 结构；已被上节覆盖）

- ★ **关注混合通**（device_free=False）
- ★ **iter258 日程 DAG①**；**iter259** `c1[i]=S0[e_r0[0][i]]`①
- 旧记 S0=47 已过时 → 见顶节 **211/256**

## 进度（iter256，2026-07-19 — ★★★★☆ emit① / walk16 双值① / TE 键控 OPEN / 未 follow）

- **本段 spawn=+6**（t1–t6；重钩 BRK STRB+EOR；BAN soft/nest/eac6f38）。
- ★ **emit①**：末 4 列 quartet → old16 via **LE[2,0,3,1]**（= BE word `[1,3,0,2]` 小端存）；多签对拍（i254t3/t4/t6）。
- ★ **R0 latch①**：`fw=seed⊕d0[:14]`；列 idx `base+{0,4,8,12}` latch=`fw[0,4,8,12]`；`base∈{15,16}`（stream 对齐）。
- ★ **walk16 双值①**：EOR.vb ∈ {`d8ec…`, `b28e…`} 仅二值；pass1+pass2 **同 walk**；`FOLD_WALK` 作跨签常量 **证伪**。`dump[:16]=old_p1⊕walk`；`dump[16:30]‖prefix2=old16⊕walk`。
- ★ **日程①**：≈2 轮 / 22 quartet；首波 `val=seed⊕d0`（t6 **14/14**）；TE 跨签 latch→vals **冲突**；二进制无 TE 字面量；STRB 时 rf 指针 4KB dump **不含** quartet 字。
- ⚠ OPEN：TE 表/键日程净闭式 / walk A·B 选择位 / mid[:9] / T21.tail2 → **勿升 CT①**；**未发 follow**。
- 产物：`medusa_cipher_iter256_{summary,te_schedule,old16_sparse,sample_t*,te_snap_t*}.json`；`sign_ios` walk DUAL / `medusa_pass2_emit_old16_from_quartets`。
- **下一刀唯一**：追 **TE u32 载入 rf 的 LDR**（早于 STRB@eac784c；非 STRB 时 rf 指针空扫）→ dump 键控 TE[256]×轮 → 离线日程仿真 old16 → walk∈{A,B} fold → mid[:9]/T21.tail2 → wire CT① → 1× follow。

### 前序（iter255 摘要）— 首波 idx① / TE quartet / old16 OPEN

- spawn=+1；首波 idx15①；TE quartet 形态；FOLD_WALK 当时误当常量（已被 256 纠正为双值）；old16 net OPEN。

### 前序（iter254 摘要）— pass2 fold① / prefix2①

- spawn=+3；fold/prefix2①；首波当时误记 idx17（255 纠正）；two-walk 叙述已被 256 收成 same-walk。

### 前序（iter253 摘要）— pass2 STRB replay① / XOR-old 证伪

- spawn≈+14；STRB replay①；implied⊕walk_poll 非内存态；下一刀已被 iter254 推进到 EOR fold/FOLD_WALK。

### 前序（iter252 摘要）— old30 pass1① ea5530c / pass2 OPEN

- spawn=+5；pass1①；WALK16 回收；pass2 当时按 XOR-old（已被 253 纠正为 seed+多波）。

### 前序（iter251 摘要）— WALK16 content① / old 独立 OPEN

- spawn=+6；WALK16=`*(rf29+0x25B0)` per-sign①；门控 stagingLightDone；eac784c soft→短路径 BAN。

### 前序（iter250 摘要）— WALK16 填窗时序① / 事后 SP 假阳

- spawn=+7；WALK16 仅 mutate 窗存活；事后 SP/hist FP 证伪；content 当时 OPEN（已被 251 钉①）。

### 前序（iter249 摘要）— HDR16① / P[11:]←staging① / WALK16 soft 0-hit

- spawn=+2；HDR16①；P[11:]=staging[:597]；eac6718 soft 0-hit → BAN。

### 前序（iter248 摘要）— HDR34① staging616 窗 invert

- spawn=+2；`HDR34=HDR16‖pad[16:34]`；`buf600=00×8‖HDR16‖pad[16:592]`；HDR16 当时 OPEN（已被 249 钉①）。

### 前序（iter247 摘要）— ks2 rf29+7880 无钩① / PassB XV 71/72①

- spawn=+2；`rf[4]=*(rf[29]+7880)`；PassB(report[16:])→pad[16:]；HDR34 当时 OPEN（已被 248 钉到 invert①）。

### 前序（iter246 摘要）— peek-only pad OK / malloc32+defer ks2 证伪

- spawn=+6；malloc/defer XV=0；真 ks2∉libc size-gated；下一刀已被 247 推进到 rf29+7880。

### 前序（iter245 摘要）— PassB→pad 布局结构① / ks2 采法① / 同签 XV OPEN

- spawn=+7；布局① `pad[16:]=PassB LE`；ks2 采法① nest（与 pad 填互斥）；malloc 窗外路径见 iter246。

### 前序（iter244 摘要）— ROR59/60/61→mask/rf7/ks1①

- spawn=+6；`eabf7e4` dual ROR；trip XV 31/31；pad 布局当时 OPEN（已被 245 推进到结构①）。

### 前序（iter243 摘要）— AND→rf1 init① / ORR→MOV① / schedule eor3①

- spawn=+1；AND 31/31；ORR→MOV 70/70；eor3 31/31。KS 叶当时 OPEN（已被 244 钉到 ROR59/60/61）。

### 前序（iter242 摘要）— EOR u64① / rf[5] 双源① / ROR·LSR 证伪

- spawn=+2；EOR u64①；2-pass×3；rf[5] LDR report|table；rf4=4×u64；INIT0+KS1_FIRST 跨签；eac0840 LSR 证伪（真叶为 eabf7e4 dual）。

### 前序（iter241 摘要）— pad load+EOR① / rf[5] 当时 OPEN

- spawn=+5；rf[7]←LDR report-alias①；EOR 形① 但只采低字节；rf[5]/rotate 当时 OPEN（已被 242 推进）。

### 前序（iter240 摘要）— pad val① rf[6]|rf[7]→X11 / 未 follow

- spawn=+4；oneshot val① X11≡rf[6]≡rf[7]；DROP_STAGING_BRK；report→pad 当时 OPEN（已被 241 推进到 load①）。

### 前序（iter239 摘要）— pad writer PC① eac6f38 / BRK 禁

- spawn=+5；writer PC① `eac6f38`；BRK@eac6f38 挂起禁；val 当时 OPEN（已被 240 推进）。

### 前序（iter238 摘要）— pad locus① / eac784c+libc+CS daisy 证伪

- spawn=+2；locus=`ea5481c→VM→ea54abc`；eac784c/libc/CS daisy 证伪；写手当时 OPEN（已被 239 钉到 eac6f38）。

### 前序（iter237 摘要）— walk4① / buf600↔padbuf①

- spawn=+2；walk4=`0xFF‖T21.tag3`；`buf600=00×8‖HDR34‖pad[34:]`；eac784c≠buf600 写手；eaf5610 禁钩。

### 前序（iter236 摘要）— rf[6]① reverse buf600

- spawn=+3；`rf[6]_i=buf600[599-i]`；`staging=rev(buf600)^walk4`；walk4 当时仅知每签栈表（已被 237 钉到 T21.tag3）。

### 前序（iter233–235 摘要）— staging layout/writer/val①

- spawn=+4；layout①；writer① eac784c cover600；val① EOR(6,1,1)+walk4；rf[6] 当时 OPEN（已被 236 推进）。**注**：iter235「TILE4 常量」已由 236 证伪为每签 walk4。

### 前序（iter230–232 摘要）— mid assemble① / staging locus VM in-place

- spawn=+3；staging≡mid[9:609]；fill 在 memset@ea54abc→ea54bf0 间 VM 就地写；无 CS memcpy。下一刀已被 233–234 推进。

### 前序（iter229 摘要）— match16→P|mid① / 栈 outbuf 证伪

- spawn=+3；栈 outbuf≠P/mid；locus=heap mid；report→P OPEN。下一刀已被 230–232 推进。

### 前序（iter228 摘要）— mid 布局① / pack8+wire 同签

- spawn=+8；`len(mid)=pkcs7+19`；`P=p2‖mid[:-21]`；pack8+struct_ct①；report→P OPEN。

### 前序（iter227 摘要）— pack8 dump30→CT 叶①

- spawn=+0；`final=pack8(mid,dump30)` 611/611；`CT=p2‖final[:-21]`；mid/p2/WALK 当时 OPEN。

### 前序（iter226 摘要）— DROP_BRK wire CT 全采 / dump∉CT

- spawn=+1；dump30∉CT；ct30≠dump30；CT 仍②；未 follow。下一刀已被 iter227 推进。

### 前序（iter225 摘要）— rf4① / nobrk dual-wave①

## 进度（iter225，2026-07-19 — ★★★★★ rf[4]←LDRB old① / nobrk dual-wave① / CT②）

- **本段 spawn=+1**（session 124）。长路径+AD@27045；BRK@eac784c+eac6718(dst==1|4)；**eac140c 延后到 walk16_snap 后 arm**。
- ★ **rf[4]①**：`eac6718` dst==4 → `rf[4]=(u8)*(rf[src]+imm)`；final fold **on_watch_dst**（stream dest cursor）→ **old=stream[i] pre-STRB**；EOR.va 对拍 **16/16**，corr_ok=32/32。
- ★ **nobrk dual-wave①**：`dump[0:16]=b_pass1[0:16]^WALK16`（n≈135）；`dump[16:30]=b_pass2[16:30]^WALK16[0:14]`（n≈267）；全 30B 对拍。
- ★ EOR① 继承：`(ra,rb,rd)=(4,1,1)` → `rf[1]=rf[4]^rf[1]`；dump=old⊕walk 30/30。
- ⚠ **WALK16② per-sign**：本签 `b28e4168af9460bb10a1f2f2498f2d4f` **≠** iter224 `d8ec…` → **勿当跨签常量**；栈表，无二进制字面量。
- ⚠ **勿升 CT①**；**未发 follow**。`CT1_READY=False`。
- 产物：`hooks/medusa_ct_iter225_rf4_old.js`；`_probe_cipher_iter225_frida.py`；`medusa_cipher_iter225_{rf4_formula,eor_formula,summary,...}.json`；`sign_ios.MEDUSA_ALU_RF25_RF4_*` / `NOBRK_DUAL_WAVE`。
- **下一刀唯一（已被 iter226 推进）**：见上方 iter226。

### 前序（iter224 摘要）
- EOR@eac140c①；WALK16 当时误判跨签常量；nobrk pass1 16/30；rf[4] OPEN。

### 前序（iter223 摘要）
- rf[1]←LDRB walk①；dump=old⊕walk①；EOR/walk 出处当时 OPEN。

### 前序（iter222 摘要）
- W11=rf[src]① formula_ok=284/284；final (src=1,ptr=3)；rf[1] 喂数当时 OPEN。

### 前序（iter221 摘要）
- 双 BRK；eac7948=0；idx_eff①；cover30；recon≡dump30；W11 源当时 OPEN。

### 前序（iter198–203 摘要）
- plant@ea55650①；证伪 setbin/memmove/memcpy/SHA/alloc-ring；禁 eac5dc4。

### 前序（iter196–197 摘要）
- eaaaaa0 plant 公式①；life 密集/prePlant 楔长路径；content OPEN。

### 前序（iter194 摘要）
- malloc_size=48①；arming 窗 zone/malloc 对拍 stream=0；见 `medusa_vm_loop_log.md`。

### 前序（iter188 摘要）
- eac6f38@7336=cursor writeback①；content≠eac6f38；dump30@7624≡wide；见 `medusa_vm_loop_log.md`。

### 前序（iter187 摘要）
- eac5dc4：`rf[5]=*(rf[29]+0x1CA8)`①；dump30≡wide capture；filler GEN OPEN；见 `medusa_vm_loop_log.md`。

### 前序（iter162 摘要）
- eac6eb8@2nd enter rf2=new / prev=eabf2b4；mask 不在 rf；见 `medusa_vm_loop_log.md`。

### 前序（iter157–161 摘要）
- pipeline①；alu 巢曾指 `eac2fa8`；gate/STR3074/nestBR 证伪写点在返回侧；见 `medusa_vm_loop_log.md`。

### 前序（iter156 摘要）
- 长路径恢复；veneer+仅 writer；stores XV；mask 开；见 `medusa_vm_loop_log.md`。

### 前序（iter153–155 摘要）
- 短路径叶钩禁区；rf 端点无 mask；见 `medusa_vm_loop_log.md`。

### 前序（iter141–145 摘要）
- 分派链 `eac43d0→eac2fa8→eabf2b4→eac10d0`；3×STRB≠bulk；见 `medusa_vm_loop_log.md`。


### 前序（iter109–111 摘要）
- 同签齐×3；structural 旧式 563/544 已钉；iter111 `x29` undefined；见 `medusa_vm_loop_log.md`。

## 2026-07-18 POST 关注纯主机 e2e（不通）

- **目标**: `POST …/motor/user/relation/like` → `is_following:true`，运行时 `device_free` / 零 Frida。
- **脚本**: `scripts/e2e_follow_offline.py`（离线自检 + 可选 `--send`；直连绕死代理）。
- **已修（相对旧 e2e_login_follow）**:
  - body 补空字段 `caid1/caid2/app_enter_from/selected_*`；`quote`→`%20`（非 `+`）；body `resolution=%2A`
  - POST Gorgon **H1**（`MD5(q)[:4]‖MD5(body)[:4]`）+ `x-ss-stub=MD5(body)`
  - Medusa：`x_medusa_from_bands`（帧① + **CT②** urandom；勿写成①）
- **单发结果**（§7）: `artifacts/e2e_follow_offline_20260718_201345.json` → http200 **`status:4001 SignRes-Illegal`**（host=`api.dcarapi.com` 直连；先一次 `ib` 被本机死代理 10061 未达源站，不计业务）。
- **blocker（精确）**: 线缆规范化 + Gorgon/stub/argus/ladon 已按样本对齐后仍 illegal → **写路径拒随机合法 Medusa CT②**；缺 CT 流密①（pathB：bulk563 离线复现；cipher≠wireCT 已钉 / AES·SM4·XOR 交叉验证失败，见 `medusa_vm_loop_log.md` iter104；`+0x1c70` exec 仍开但非本轮）。**不是**缺 cookie/`x-tt-token`（本发已带）。
- **下一步窄刀**: 卡点 = VM handler **`0xeac43d0`** 内 bitflip 的 mask 源（BRK 已采 PRE-GPR；mask 不在窗内）。下一刀见上方「进度 iter139」。**勿再盲发写请求**。
- **未产出**: `e2e_follow_offline_success.json`（不假装成功）。

## Medusa 交付短节（iter76–78）：ME 组装① / CT② / fn 植表

| 层 | 类 | 接口 / 事实 |
|---|---|---|
| **ME 组装①** | 帧结构 | `ME = hdr20\|\|var2\|\|0102\|\|CT\|\|T21`。`sign_with_medusa` → `x_medusa_pure` → `medusa_assemble`；显式带：`medusa_assemble_from_bands` / `x_medusa_from_bands` |
| **CT②** | 随机合法 | `MEDUSA_CT_RANDOM_LEGAL=True`；流密叶未钉。**勿把 CT 写成①** |
| **fn 植表** | 离线元数据 | `medusa_mecs_plant_fn()`：`meCS+0 ← DCQ@0x18e01038 = eaca6b4`（b64 消费 fn）。**≠ STR PC①**（iter77：无 TEXT ADRP→DCQ；iter78：nest/outer 有 `LDR64+0x38` 形但 pagebase 未证 → **ACCEPT OPEN**；`MEDUSA_MECS_FN_STR_PC_OPEN=True`） |

路B 细节与产物：`artifacts/medusa_vm_loop_log.md` iter74–78；`medusa_cipher_iter78_*.json`。

## 2026-07-17 更新（登录/关注 + 本地 e2e，最新进度)

> 本节为最新进度,覆盖旧的抓包/网络认知。下方 §1–§8 是首页签名的历史交接,仍有效。

- **抓包方法纠正(重要)**:旧 `NETWORK.md` 说「hook 系统 libboringssl」——**对核心业务 API 错**。
  懂车帝 TTNet/cronet 用**自带、静态编译进主二进制、符号剥离+多层 thunk 混淆的私有 BoringSSL**,
  且**绕系统代理**;标准 SSL hook（含 `boringssl.framework`）只抓到边角料(settings/头像/埋点),
  **抓不到 /motor 业务 + passport 登录**。可行法 = **hook ObjC 层 `TTNetworkManager` 序列化器**
  (`scripts/ttnet_capture.py` + `objc_agent/agent_capture.js`,frida-compile 打包 objc-bridge)拿明文。详见新版 `NETWORK.md`。
- **已抓接口**(完整请求+响应,`docs/LOGIN_FOLLOW_APIS.md`):
  - Apple 授权登录 `POST security.snssdk.com/passport/auth/bind_with_mobile_login/`(body `platform=apple&code=<Apple授权码>&platform_app_id=581`)→ 返回 `session_key`+用户档案。
  - 关注 `POST ib.snssdk.com/motor/user/relation/like`(body `to_user_id=<id>&new_source=6004`)→ `is_following:true`。
  - 顺带:点赞 `motor/community/digg_like`、关注列表 `motor/discuss_ugc/focus_userid_list`。
- **本地纯协议 e2e**(`scripts/e2e_login_follow.py`,运行时零设备):
  - ✅ 只读 GET(离线签名 `sign_full_offline` + 复用 binarycookies 里 session)→ `focus_userid_list status:0`,`device_free`(`artifacts/e2e_readonly_focuslist_success.json`)。**核心可行性已证**。
  - ❌ 写 POST 关注 → `status:4001 SignRes-Illegal`。**唯一卡点 = POST 版签名未还原**
    (POST 版 X-Gorgon 的 body 折入布局 + 非空 `x-ss-stub=MD5(body)` 未对拍)。
    正在 `scripts/brute_gorgon_pt.py` 用真 POST 样本离线爆破 PT20 布局;`objc_agent/agent_hdrcap.js` 抓真机签名头对拍。
  - ⏳ Phase2 登录 POST builder(`--login <code>`)已编码未跑(缺 Apple code);Phase3 headless Apple SiWA 未开始。
- **下一步**:采一组真机 POST 签名头(hdrcap)→ 定死 POST PT20 布局 + stub 公式 → 单发一次关注验 `is_following:true`(§7 单发不重试)。

## 1. 目标与范围

- Bundle: `com.ss.ios.auto`（AutoMobile / 懂车帝），版本 9.1.6，`aid=36`，`app_name=automobile`。
- 业务域: `api5-normal-sinfonlinec.dcarapi.com`，本轮范围仅 **首页** `/motor/brand_go/v8/brand/`（GET）。
- 目的：主机纯算生成首页请求头（短头 + `X-Gorgon` + `X-Helios` + `X-Medusa`），不依赖设备 Frida oracle 也能拿到 `http200 status:0`。
- **不在本轮范围**：其它 `/motor/...` 接口是否强制长令牌/Medusa **未验**；appex（3 个 cryptid=1）签名分析暂缓；设备字节级对拍（档位 E，见下）**未达成，且已判定短期内不可达**。

## 2. ①/②/③ 分类表（短头 / Gorgon / Helios / Medusa）

> 分类纪律：**① 真公式**（主机可确定性复现设备同字节变换或标准密码学）／**② 结构合法随机已 e2e**（线缆形态钉死，随机填合法字段后首页 e2e 通过；不声称与设备 VM 字节对拍）／**③ 透传/配置**（上游下发或常量）。**绝不能把 ② 写成 ①**。

| 头/字段 | 分类 | 公式 / 说明 |
|---|---|---|
| `x-khronos` | ① | epoch 秒 |
| `x-argus` | ① | `base64(LE_u32(khronos))` |
| `x-ladon` | ① | `base64(BE_u32(khronos))`（≠安卓 Ladon） |
| `x-ss-stub` | ① | 空 body → `UPPER(hex(MD5(body)))`；非空 body 未测 |
| `x-ss-dp` | ③ | `"36"` = aid，常量 |
| `x-gorgon` (26B/52hex) | ① | `PT20 = MD5(query)[0:4]‖00×8‖01060904‖BE(khronos)`；`ct20 = classic XG(PT20, CE0)`；`pad = CE0[1]‖CE0[6]`（默认 `0000`，②随机可接受） |
| `x-helios` (36B) 布局 | ① | `seed4(4) ‖ digest32(32)` |
| `x-helios` digest32 | ① | `AES-128-OFB(key=hex32[:16]_ascii, iv=hex32[16:32]_ascii, PKCS7("{kh}-{did}-{aid}"))` |
| `x-helios` seed4 | ② | 设备真实生成器**已定位**：`LE32(时基函数 eaea758() 返回值)`（§0.34）；是客户端时钟熵，非请求字段导出 → 离线用 `os.urandom(4)` |
| `x-helios` hex32_ascii | ② | 设备生成器**已定位**：VM builder `eaea450→eaea304` 预填 + `pc492` 克隆到 heap（§0.35–§0.36）；非 libc RNG 也非请求导出 → 离线用 `os.urandom(16).hex()` |
| `x-medusa` hdr20 | ① | `(LE32(khronos)×5) XOR MEDUSA_KS20` |
| `x-medusa` body 布局/长度 | ① | `var2(2)‖0102‖payload`；`len(payload)=pkcs7_len(len(report))+21` |
| `x-medusa` f14(report字段14) | ① | `SM3(query)[0:6]`（若走 report 全字段路径才需要，首页随机 CT 路径不需要） |
| `x-medusa` T21 帧结构 | ① | `body11‖0xff‖tag3‖0xff‖tag3‖tail2`（tag3 每签变） |
| `x-medusa` CT / var2 / tag3 | ② | **随机合法 e2e**：`var2=os.urandom(2)`、`CT=os.urandom(pkcs7_len(report))`、`tag3=os.urandom(3)`；设备真实 leaf→CT 变换**未钉**（§0.20–§0.37 多轮排查，见 §6） |
| `x-medusa` key20/report 明细字段 | ② | 一次设备采集嵌入 `sign_ios.MEDUSA_KEY20`；非硬件 attestation |

**完成度档位（本项目定义）**：

| 档位 | 判据 | 现状 |
|---|---|---|
| A. 首页全离线头 | 全部头主机生成，http200+status:0，可缺省 Medusa | ✅ |
| B. Helios 可发 | digest①+seed/hex②随机合法 e2e | ✅ |
| C. Medusa 可发 | 结构①+CT②随机合法 e2e | ✅ |
| D. 含自造 Medusa 的完整 e2e | 单次首页请求（短头+Gorgon+Helios+Medusa 全自造）成功 | ✅ `e2e_full_with_medusa_success.json` |
| E. 设备字节对拍 | seed4/hex32/CT 与真机同输入逐字节一致 | ❌ 判定为长周期 blocker，见 §6，**不建议继续投入**（除非用户明确要求） |

**结论：本项目目标（首页可用签名）已达成（A–D）。E 档不是完成标准，不要因为 E 未达成而认为项目"没做完"。**

## 3. 已验证 e2e 产物路径与含义

全部位于 `projects/dongchedi/artifacts/`：

| 文件 | 含义 |
|---|---|
| `e2e_home_omit_medusa_success.json` | 纯短头 + Gorgon（无 Helios/Medusa/长令牌）→ http200 |
| `e2e_full_offline_success.json` | 短头 + Gorgon + **自造 Helios**（缺省 Medusa）→ http200，`mode=full_offline_headers_omit_medusa` |
| `e2e_full_with_medusa_success.json` | 短头 + Gorgon + Helios + **自造 Medusa**（`x_medusa_pure`/`random_ct_t21`）→ http200 status:0，**这是本项目最完整的可用产物** |
| `e2e_home_success.json` | 对照组：Gorgon 离线 + 设备 oracle 透传 Medusa/Helios（非纯算） |
| `medusa_pure_complete.json` | Medusa 随机合法判据汇总：8 行（4 synthetic + 4 device_struct），`MEDUSA_CT_RANDOM_LEGAL=true` |
| `medusa_ct_037_offline_diff.json` | Medusa CT leaf 离线重放证伪结果（6 对样本，`report↔CT` 相同字节仅 0–6/635≈1%，排除固定 XOR），并给出「下次短采字段清单」（见 §6） |
| `frida_modded_spawn_stable.json` | 魔改 Frida 27045 spawn 稳定注入验证（3s/5s 存活） |
| `frida_stock_disabled_permanent.json` | 库存原版 `frida-server:27042` 永久禁用记录 |
| `ensure_modded_frida_latest.json` | 自检脚本最新一次运行结果（应显示仅 27045 在跑） |

> **e2e 文件是「已达成的事实」，不要删、不要为了"更好看"再刷一遍**（风控红线，见 §5/§7）。

## 4. 关键脚本入口

| 脚本 | 作用 |
|---|---|
| `scripts/sign_ios.py` | **主入口**。核心函数：`sign_short`（短头）、`sign_with_gorgon`（+Gorgon）、`sign_with_helios`（+随机合法 Helios）、`sign_with_medusa` / `sign_full_offline`（+随机合法 Medusa，全离线头）、`x_medusa_pure`、`x_medusa_from_bands` / `medusa_assemble_from_bands` / `medusa_mecs_plant_fn`（daisy 带 + DCQ 植 fn 元数据）、`x_helios_pure`。所有 `*_RANDOM_LEGAL` 开关见下。 |
| `scripts/frida_conn.py` | **唯一**允许的 Frida 连接入口：`get_device()` → `add_remote_device("127.0.0.1:27045")`。**禁止**在新脚本里绕开它直连 27042/USB。含 `ensure_relay()`、`spawn_safe()`。 |
| `scripts/ensure_modded_frida.py` | 自检设备端是否仍只跑魔改 27045、库存是否仍 `.DISABLED`；重启设备后先跑这个。 |
| `scripts/verify_sign_formulas.py` | 对拍 `artifacts/h2_apis.json` 抓包样本，验证 Gorgon 等①公式。 |
| `scripts/e2e_full_with_medusa.py` | 生成/发送含全离线 Medusa 的首页请求（**已用过，勿重复刷**）。 |
| `scripts/analyze_medusa_ct_037_offline.py` | 离线重放已有 `medusa_setbin*.json` 样本对拍 CT，不连设备/网络，可随时安全重跑。 |

`sign_ios.py` 里的关键开关（均为**当前定论**，改动前必须先在 `MEDUSA_HELIOS.md` / `SIGN_PURE_IOS.md` 补齐新证据）：

```python
MEDUSA_CT_RANDOM_LEGAL = True     # ② e2e_full_with_medusa_success.json 已验证
MEDUSA_VAR2_RANDOM_LEGAL = True
HELIOS_SEED4_RANDOM_LEGAL = True  # ② e2e_helios_random_20260716_180426 已验证
HELIOS_HEX32_RANDOM_LEGAL = True
```

## 5. Frida 硬约束

1. **端口/进程**：设备上并存原版 `frida-server`（27042，daemon `re.frida.server`，**已永久 `.DISABLED`**）与魔改 `systemagentd`（27045，daemon `re.coreload.svc`，**唯一允许使用**）。
2. **连接方式**：只用 `frida_conn.get_device()`（内部 `add_remote_device("127.0.0.1:27045")`）。**禁止** `frida.get_usb_device()` / `frida.get_device(UDID)`（连 27042，agent 特征被检测秒退，根因见 `FRIDA_CRASH_ROOTCAUSE.md`）。
3. **spawn 优先**：`d.spawn([BUNDLE])` 后 `attach`+`resume`；**禁止** attach 已挂起的后台进程（固定 ~25s 超时）。
4. **禁钩清单**（实测会导致 `script has been destroyed` 或 `abort was called`，见 `MEDUSA_HELIOS.md` §0.2/§0.21/§0.25/§0.33/§0.37）：
   - `Stalker.transform`（任何形式）
   - `Interceptor.attach(0xeacbe90)`（Helios digest CFF 入口）
   - `Interceptor.attach(0xeabf0a0)` / `0xea4b908`（sign-VM 解释器主入口）
   - `Interceptor.attach(0xea56668)`（Helios native magic-call 跳板）
   - `Interceptor.attach(0xeac1654)`（Helios native blr 热路径）
   - 深读非法指针 / 深扫 `0xea5af50`
   - 宽 `memcpy`/`concat` 族钩子（`0xeaaadcc`/`0xeaaaaa0` 等）叠加太多点位会一并炸
   - 主机全局 Python 的 frida（16.5.9）——只用项目 `.venv` 17.15.3
5. **重启设备风险**：重启会掉越狱（见 `.claude/memory/device-reboot-risk-jailbreak-loss.md`），且需重新 `ensure_modded_frida.py` 确认库存仍禁用。**非必要不重启**。
6. **网络前提**：Medusa/Helios 相关 VM 采集需要设备有网（MSManagerML 冷启动需要网络才能初始化，无网 spawn 会 120s 空转拿不到实例，见 §0.20/§0.21）。

## 6. Medusa CT 开放问题 · §0.37 结论 · 下次短采字段清单

**当前状态（§0.37 定稿）**：Medusa 的 `CT`（密文 payload 主体）真实生成算法**仍未破解**，判定为 ② 随机合法（首页 e2e 已接受 `os.urandom`），**不建议在没有新证据前继续攻**。

**已钉死的事实**（不要再重新验证）：
- CT **首见完整组装** 在 VA `0xea55844`（`data*` 已是 `hdr20‖var2‖0102‖CT‖T21` 完整线缆字节）——这是**消费点**，不是生成叶。
- `0xeaaad50`（wrap）只是 buffer copy：`src=u64_0‖body(与CT等长)`，`body` 与最终 CT **hamming≈0.998**（几乎完全不同）→ **证伪** `eaaad50` 是 CT 生成叶。
- `wrap_leave` → `ea55844` 之间**没有** CT 尺寸的 `setbin` 或可见 buffer-copy——CT 字节在 outer BC 对象图内部产生，路径未知。
- 离线重放 6 对真实 `medusa_setbin*.json` 样本（`analyze_medusa_ct_037_offline.py` / `medusa_ct_037_offline_diff.json`）：`report↔CT` 逐字节相同比例仅 0–6/635 ≈ 0–0.95%，**排除固定密钥流 XOR**；已有的 `AES/SM4/RC4@key20` 假设均已证伪（多轮，见 `MEDUSA_HELIOS.md` §8）。
- 现有全部 artifact **没有一对**「CT 写者的同请求输入 buffer + 输出 buffer」——只有 report 明文 + 最终线缆密文，中间写入点从未被捕获。这是纯离线分析卡住的根本原因，**不是算法太难，是缺输入输出对**。

**下次若要继续攻（仅在用户明确要求、且能接受单次≤30s 短采时）**，按 `medusa_ct_037_offline_diff.json` 的 `next_short_capture` 执行：

- 策略：**单次 spawn**，走 `systemagentd:27045`，只跑一次签名流程，硬性 ≤30s 停手。
- 安全钩点（仅这些）：`ea54a10`（wrap 代理）、`ea556c0`/`ea556e0`（var2 观测）、`ea55844`（消费入口）。
- 必须同时采到（否则本轮又是无效证据）：
  1. 同一次请求的 report 字节/长度（关联同一个 correlation id）；
  2. `wrap_leave` 的源指针 + 前 64 字节 + 完整候选长度；
  3. `ea55844` 的 `arg0.data*` 指针、长度、完整 ME 或至少 CT 切片；
  4. `wrap_leave` 到 `ea55844` 之间**唯一**的 native/magic `blr` callee 的 RVA；
  5. 仅对该 callee：输入/输出指针、长度、首尾各 32 字节。
- 禁止事项（会浪费这次机会或直接崩）：`AES@key20` 重扫、宽 `memcpy`/`concat` 钩、解释器语义化、`Stalker`、业务 e2e 重试。

**如果拿到了这组 I/O 对**：先跑 `analyze_medusa_ct_037_offline.py` 类似的纯离线差分（不再连设备），≥3 组严格字节对拍才允许把 `MEDUSA_CT_RANDOM_LEGAL` 升级为①并更新 `sign_ios.py` + 两份文档；否则继续维持②。

## 7. 明确「不要再做」清单

- ❌ 不要重连 `frida.get_usb_device()` / `get_device(UDID)`（原版 27042，会闪退，根因已查清）。
- ❌ 不要跑 `Stalker.transform` 或钩 `0xeacbe90`/`0xeabf0a0`/`0xea56668`/`0xeac1654`（实测会 destroy script 或 abort，§0.2/§0.21/§0.25/§0.33 已反复验证）。
- ❌ 不要再假设 Medusa CT = `AES/SM4/RC4@key20` 或固定密钥流 XOR（已在 §8 多轮 + §0.37 offline diff 中证伪）。
- ❌ 不要再假设 Helios seed4/hex32 有请求字段导出的确定性公式（生成器已定位为客户端时钟熵/VM 堆预填，§0.34–§0.36 已收口，继续攻不会有新结论）。
- ❌ 不要把 `0x1110a46bc`（Helios XOR 工具叶）、`eaea758`（时基）、`eaaad50`（Medusa wrap copy）误认为算法核心叶——均已证伪为工具函数。
- ❌ 不要高频重试首页 e2e 请求（已有的 `e2e_*_success.json` 是唯一凭证，别为了"再确认一次"重复打请求触发风控）。
- ❌ 不要删除/覆盖 `artifacts/` 下任何 `*_success.json` / `*_complete.json` / `*_offline_diff.json`。
- ❌ 不要恢复库存 `re.frida.server.plist` 且 `KeepAlive=true`（重启后会抢 27042，见 `FRIDA_MODDED.md`）。
- ❌ 不要在没有 ≥3 组字节对拍证据的情况下，把 `sign_ios.py` 里任何 `*_RANDOM_LEGAL = True` 改成 `False` 之外的"假①"实现（即不要编造确定性公式）。

## 8. 建议下一会话优先 1–3 步

1. **默认情况（无新目标）**：本项目首页签名已可用，**无需继续投入**。如果用户要接入其它 `/motor/...` 接口，先用 `sign_with_gorgon`/`sign_with_medusa` 单次验证该接口是否也接受省略长令牌/随机 Medusa，**单次测试，不批量重试**。
2. **若用户明确要求继续攻 Medusa CT 真公式**：严格按 §6「下次短采字段清单」执行一次 ≤30s spawn，采到「同请求 report + wrap_leave I/O + ea55844 I/O + 中间 callee I/O」这一组关键证据后再离线分析，不要重复此前任何已证伪的假设。
3. **若长时间未用（重启过设备/更新过越狱）**：先跑 `scripts/ensure_modded_frida.py` 确认魔改 27045 仍在跑且库存 27042 仍 `.DISABLED`，再进行任何 Frida 相关工作。
